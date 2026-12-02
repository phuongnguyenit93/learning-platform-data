# LRU, LFU, TTL và hành vi lựa chọn khóa thu hồi trong Redis

Redis phục vụ dữ liệu chủ yếu trong RAM. Khi nhiều ứng dụng cùng dùng Redis làm cache, bộ nhớ có giới hạn và không thể giữ mọi key mãi mãi. Redis cung cấp **maxmemory** và **maxmemory-policy** để quyết định phản ứng khi cần giải phóng bộ nhớ: từ chối những thao tác làm tăng bộ nhớ hoặc chủ động **evict** (thu hồi) một số key. Các chính sách phổ biến dựa trên **LRU** (ít được truy cập gần đây), **LFU** (ít được truy cập thường xuyên), **TTL** (thời hạn còn lại) hoặc lựa chọn ngẫu nhiên.

Điểm cốt lõi là **TTL expiration và maxmemory eviction là hai cơ chế khác nhau**. Một key có TTL còn 15 phút vẫn có thể bị evict ngay nếu policy cho phép và Redis thiếu bộ nhớ. Ngược lại, key không có TTL có thể tồn tại rất lâu nhưng vẫn bị evict bởi chính sách **allkeys-**. Đặc biệt, LRU/LFU của Redis được triển khai theo cách **xấp xỉ và lấy mẫu**, không duy trì một danh sách chính xác mọi key theo thứ tự truy cập.

Bài thuộc chương **Bộ nhớ và thu hồi** của module Redis. Nội dung kết nối String/Hash/Set/Sorted Set/Streams, thiết kế TTL, cache từ Java, Redis Cluster, replication và persistence, đồng thời hướng dẫn chọn policy theo workload, quan sát **INFO memory/stats**, tránh lỗi **OOM command not allowed when used memory > 'maxmemory'** và thử nghiệm eviction an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **key expiration**, **eviction**, **deletion** và **persistence**.
2. Đọc các giá trị **maxmemory**, **maxmemory-policy** và **maxmemory-samples**.
3. Giải thích toàn bộ nhóm chính sách **allkeys-**, **volatile-** và **noeviction**.
4. Mô tả LRU dựa trên độ mới truy cập và LFU dựa trên tần suất có suy giảm.
5. Hiểu cơ chế **xấp xỉ bằng lấy mẫu**, không nhầm với LRU/LFU chính xác toàn bộ keyspace.
6. Phân tích tại sao **volatile-ttl** có thể chọn key gần hết hạn nhưng không nhất thiết là key có TTL thấp nhất toàn cục.
7. Dự đoán tác động của **EXPIRE**, **PERSIST**, **SET**, **SET KEEPTTL** tới tập key đủ điều kiện thu hồi.
8. Giải thích tại sao **volatile-\*** có thể báo OOM dù Redis đang có nhiều key không có TTL.
9. Đo eviction, expiration, cache hit ratio, miss penalty và các memory metric liên quan.
10. Thiết kế cache Java có TTL, xử lý cache miss, bảo vệ nguồn dữ liệu khi evict đột biến.
11. Hiểu giới hạn maxmemory và eviction theo từng Redis process/shard trong Cluster.
12. Thiết kế lab kiểm chứng và runbook khi bộ nhớ đầy, cache hit rate giảm hoặc Redis bị OOM.

## 2. Bốn cách một key có thể biến mất

Key có thể không còn vì nhiều nguyên nhân:

| Nguyên nhân | Điều kiện | Ví dụ | Hành vi |
| --- | --- | --- | --- |
| **Delete chủ động** | Ứng dụng xóa | DEL, UNLINK | Key bị xóa theo yêu cầu |
| **Expiration** | TTL/mốc hết hạn đã qua và Redis phát hiện key quá hạn | EXPIRE, SET EX | Redis loại key vì TTL |
| **Eviction** | Memory pressure và maxmemory-policy cho phép | allkeys-lru, volatile-lfu | Redis loại key để giải phóng RAM |
| **Thay đổi/ghi đè** | Lệnh thay value hoặc key lifecycle | SET, RENAME, RESTORE | Trạng thái/TTL có thể thay đổi |

Ba event dễ nhầm là:

~~~text
del       -> key bị xóa theo ngữ nghĩa command
expired   -> key được Redis xóa vì đã hết hạn
evicted   -> key bị Redis thu hồi theo chính sách memory
~~~

Để nhận keyevent notifications tương ứng, phải cấu hình **notify-keyspace-events** với các cờ phù hợp. Nhưng notification qua Pub/Sub **không bền vững, không có replay** và không thể làm nguồn audit duy nhất.

### 2.1. Eviction có thể xảy ra trước TTL

Giả sử:

~~~bash
redis-cli SET cache:item:42 value EX 3600
~~~

Một giờ là hạn sống tối đa do TTL; nó **không phải cam kết Redis sẽ giữ key đủ một giờ**. Khi thiếu bộ nhớ, key vẫn có thể bị eviction sau vài giây dưới những policy cho phép.

### 2.2. Expiration không phụ thuộc maxmemory

Redis vẫn có thể xóa key quá hạn ngay cả khi **maxmemory 0** (không đặt giới hạn theo Redis) hoặc dùng **noeviction**. Expiration là cơ chế quản lý thời hạn, không cần phải đạt ngưỡng maxmemory.

### 2.3. Delete không phải một quyết định thuật toán LRU/LFU

Nếu Java gọi DEL hoặc UNLINK, Redis không cần so sánh mức “nóng/lạnh” của key. Một lần xóa chủ động làm cache miss tăng nhưng **không nên đếm nó như một quyết định eviction**.

## 3. Luồng kiểm tra bộ nhớ và lựa chọn key

~~~mermaid
flowchart TD
    A["Redis nhận command có thể tăng bộ nhớ"] --> B{"maxmemory có ngưỡng không?"}
    B -->|Không| C["Xử lý theo RAM và cơ chế khác"]
    B -->|Có| D{"Đang vượt ngưỡng cần thu hồi?"}
    D -->|Không| E["Thực thi command bình thường"]
    D -->|Có| F{"maxmemory-policy"}
    F -->|noeviction| G["Có thể trả lỗi OOM cho write"]
    F -->|allkeys-*| H["Chọn ứng viên trong tất cả keys"]
    F -->|volatile-*| I["Chọn ứng viên trong keys có TTL"]
    H --> J["Lấy mẫu / xếp hạng theo policy"]
    I --> J
    J --> K{"Có ứng viên và giải phóng đủ?"}
    K -->|Có| L["Evict, rồi tiếp tục thực thi"]
    K -->|Không| G
~~~

Sơ đồ mang tính khái niệm. Redis có cơ chế kiểm tra và thu hồi cụ thể phụ thuộc phiên bản, loại command, memory accounting và tốc độ writes. Không diễn giải rằng eviction chỉ diễn ra đúng một lần trước mỗi command hay Redis bảo đảm memory sử dụng luôn nhỏ hơn maxmemory sau mọi thao tác.

### 3.1. maxmemory là ngân sách dữ liệu, không phải trần RSS tuyệt đối

Redis còn có memory overhead của allocator, buffers, replication, AOF, client connections, fragmentation và fork/copy-on-write. Một số loại buffer không được tính vào tập bộ nhớ cần eviction.

Do đó:

~~~text
maxmemory = 1 GiB
~~~

**không có nghĩa tiến trình Redis chắc chắn chỉ chiếm tối đa 1 GiB RAM vật lý**. Cần theo dõi used_memory_rss và headroom host/container.

### 3.2. Eviction giải phóng dữ liệu, nhưng có chi phí

Evict key không miễn phí: Redis phải tìm ứng viên, xóa cấu trúc dữ liệu, cập nhật metadata và có thể tạo command propagation cho replication/AOF. Dù eviction giúp tránh OOM, workload churn quá cao vẫn làm CPU, latency p99 và miss penalty tăng.

## 4. Những nhóm policy Redis hỗ trợ

Một số policy thông dụng:

| Policy | Tập key đủ điều kiện | Nguyên tắc lựa chọn |
| --- | --- | --- |
| **noeviction** | Không tự evict | Từ chối các thao tác ghi có thể tăng memory khi cần |
| **allkeys-lru** | Tất cả keys | Ưu tiên key ít được dùng gần đây |
| **allkeys-lfu** | Tất cả keys | Ưu tiên key ít được dùng thường xuyên |
| **allkeys-random** | Tất cả keys | Chọn ngẫu nhiên |
| **volatile-lru** | Chỉ keys có TTL | Ưu tiên ít dùng gần đây |
| **volatile-lfu** | Chỉ keys có TTL | Ưu tiên ít dùng thường xuyên |
| **volatile-random** | Chỉ keys có TTL | Chọn ngẫu nhiên |
| **volatile-ttl** | Chỉ keys có TTL | Ưu tiên thời hạn còn lại ngắn |

Đọc cấu hình:

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
~~~

### 4.1. allkeys khác volatile ở **candidate set**

**allkeys-** xét mọi key trong keyspace của Redis instance, kể cả key **không có TTL**.

**volatile-** chỉ xét những key đang có **expire metadata/TTL**. Tên volatile không có nghĩa Redis đo giá trị dữ liệu “dễ thay đổi”, tần suất SET, hay dữ liệu ít quan trọng.

### 4.2. volatile-ttl không phải allkeys-ttl

Redis phổ biến có **volatile-ttl**, không có policy tương ứng **allkeys-ttl**. Lý do thực tế: không có TTL thì không có mốc thời gian hết hạn để so sánh theo nguyên tắc này.

### 4.3. Không mọi ứng dụng nên dùng LRU

LRU/LFU thường phù hợp cache có khả năng nạp lại dữ liệu. Với Redis là nguồn sự thật chứa job, session quan trọng, inventory hoặc Stream chưa xử lý, việc tự evict vì cache memory pressure có thể làm mất dữ liệu nghiệp vụ.

Nếu không chấp nhận mất key, **noeviction + capacity management + persistence/backup** có thể phù hợp hơn, nhưng cần sẵn sàng xử lý write OOM và scaling trước khi đầy bộ nhớ.

## 5. LRU: Least Recently Used

**LRU** ưu tiên loại những key **lâu không được truy cập**, dựa trên giả định key vừa được dùng gần đây có khả năng tiếp tục được dùng.

Ví dụ trạng thái minh họa:

~~~text
key A: vừa GET 1 giây trước
key B: GET 10 phút trước
key C: GET 2 phút trước

Ứng viên theo LRU lý tưởng:
  B trước C trước A
~~~

### 5.1. LRU lý tưởng khác Redis LRU

Một cấu trúc LRU chính xác có thể dùng danh sách cập nhật thứ tự trên mọi truy cập, nhưng làm vậy cho rất nhiều key có chi phí memory/CPU đáng kể. Redis dùng metadata truy cập và **thuật toán eviction lấy mẫu gần đúng**, không duy trì một danh sách global chính xác mọi key.

Do vậy, trong ví dụ, Redis **có thể** chọn B nhưng không có cam kết mọi lần đều chọn B nếu mẫu không chứa B.

### 5.2. Các trường hợp LRU phù hợp

- Cache API responses có tính cục bộ theo thời gian.
- Cache object vừa được truy cập có khả năng được truy cập lại sớm.
- Workload có đợt hot keys đổi theo thời gian.
- Redis chủ yếu phục vụ dữ liệu có thể rebuild từ database.

### 5.3. Điểm yếu LRU với scan

Giả sử 100 key cực kỳ quan trọng đang nóng, sau đó một background job đọc tuần tự **một triệu key chỉ một lần**. Lượt đọc scan có thể làm nhiều key ít quan trọng trở thành “mới được truy cập”.

LRU có thể bị **cache pollution**: những key truy cập một lần đẩy key hữu ích cũ ra khỏi cache. LFU có thể chống kiểu truy cập quét tốt hơn vì nó quan tâm tần suất dài hạn, nhưng LFU cũng có trade-off khi hot keys thay đổi.

### 5.4. Recency không phải TTL

Một key vừa được GET nhưng chỉ còn TTL 1 giây vẫn có thể được LRU ưu tiên giữ vì truy cập mới. Redis vẫn sẽ xóa key khi TTL hết hạn, độc lập với điểm LRU.

## 6. LFU: Least Frequently Used

**LFU** ưu tiên loại những key có tần suất sử dụng thấp hơn, dựa trên giả định key được yêu cầu thường xuyên xứng đáng ở lại cache.

~~~text
key A: 100 lượt GET trong một cửa sổ sử dụng
key B:   2 lượt GET
key C:  40 lượt GET

Trong mô hình LFU lý tưởng:
  B là ứng viên thu hồi mạnh hơn A hoặc C
~~~

Redis không giữ một bộ đếm 64-bit chính xác cho mọi key để thực hiện LFU. Redis dùng một **bộ đếm xác suất dạng logarithmic 8-bit** cùng cơ chế **decay** nhằm tránh counters tăng mãi.

### 6.1. LFU counter không tương đương số GET

Giá trị hiển thị qua **OBJECT FREQ** khi policy LFU bật là một chỉ số độ thường xuyên dùng được mã hóa, không phải tổng số request, không phải QPS và không phải hit counter chính xác.

Nhiều truy cập có thể khiến counter tăng ít dần vì cơ chế xác suất. Không lấy OBJECT FREQ=20 rồi kết luận đã có chính xác 20 lượt GET.

### 6.2. LFU ưu tiên hot keys lâu dài

Khi workload gồm vài key rất hot và rất nhiều key chỉ đọc một lần, LFU có thể bảo vệ các key hot tốt hơn LRU.

### 6.3. LFU cần decay để thích nghi

Một key từng hot vài tuần trước nhưng nay không còn được dùng không nên được giữ mãi. Redis dùng thông tin thời gian và **lfu-decay-time** để làm độ thường xuyên suy giảm theo thời gian.

Không hiểu LFU là “bộ đếm không giảm của toàn bộ lịch sử từ lúc tạo key”.

### 6.4. LFU cũng không là thuật toán chính xác tuyệt đối

Vì vừa dùng counters xác suất vừa chọn ứng viên từ mẫu, Redis LFU là **xấp xỉ**. Hai key có cùng bộ đếm có thể có tần suất sử dụng thực khác nhau; thứ tự eviction không hoàn toàn quyết định chỉ từ OBJECT FREQ.

## 7. Redis lấy mẫu ứng viên thay vì quét mọi key

Một lệnh cấu hình quan trọng:

~~~bash
redis-cli CONFIG GET maxmemory-samples
~~~

Redis lựa chọn ứng viên LRU/LFU qua **mẫu key** và các cấu trúc hỗ trợ giữ ứng viên tốt. Cách làm giảm chi phí CPU so với việc sắp xếp chính xác toàn bộ keyspace mỗi khi thiếu bộ nhớ.

### 7.1. Mức samples và trade-off

- Số mẫu thấp: quyết định nhanh hơn, có thể chọn ứng viên kém hơn lý tưởng.
- Số mẫu cao: có thêm thông tin về các key, eviction có thể gần policy lý tưởng hơn, nhưng tốn CPU hơn.
- Không có giá trị sample nào bảo đảm thuật toán chính xác mọi lần.

Một số cấu hình/phiên bản Redis dùng giá trị **5** làm mặc định, nhưng phải kiểm tra **CONFIG GET maxmemory-samples** trên hệ thống thật.

### 7.2. Ví dụ lấy mẫu

Giả sử LRU lý tưởng muốn evict B vì B idle 600 giây, nhưng Redis chỉ lấy được mẫu gồm A, C, D và E. Nếu C idle 300 giây là ứng viên kém mới nhất trong mẫu, C có thể bị chọn thay B.

Không thể xây unit test giả định **chính xác tên key bị evict** khi Redis chịu memory pressure, kể cả khi một key có thời gian idle lớn nhất toàn bộ keyspace.

### 7.3. Không nhầm sampling với RANDOM policy

**allkeys-random/volatile-random** chủ đích chọn ngẫu nhiên trong tập đủ điều kiện. **allkeys-lru/allkeys-lfu** cũng có thành phần sampling nhưng xếp hạng theo tín hiệu recency/frequency trong mẫu.

Chúng không giống nhau về mục tiêu hoặc hành vi thống kê.

## 8. TTL: Time To Live và tập key volatile

TTL gắn thời điểm hết hạn với key. Các command thường dùng:

~~~redis
SET cache:user:42 value EX 300
TTL cache:user:42
PTTL cache:user:42
EXPIRE cache:user:42 600
PERSIST cache:user:42
~~~

Ý nghĩa:

- **SET ... EX 300**: tạo value và thời hạn khoảng 300 giây.
- **TTL**: số giây còn lại; giá trị âm thể hiện key không tồn tại hoặc không có TTL theo contract.
- **PTTL**: độ phân giải mili giây.
- **EXPIRE**: đặt hoặc thay thời hạn key đang tồn tại.
- **PERSIST**: gỡ thời hạn để key không còn trong nhóm key có TTL.

### 8.1. TTL là upper bound, không phải retention guarantee

Key có TTL 300 giây có thể bị evict ngay theo policy nếu Redis cần RAM. Việc TTL còn dương không buộc Redis giữ dữ liệu đến hết thời hạn.

### 8.2. TTL expiration là một quá trình riêng

Redis có cơ chế **lazy expiration** khi truy cập key đã quá hạn và **active expiration** để chủ động dọn các key hết hạn. Key có thể bị dọn sau thời điểm TTL lý thuyết tùy tải và cách Redis phát hiện.

Trong ứng dụng, key hết hạn được xử lý như không còn tồn tại; **expired notification** không phải một timer chính xác để chạy workflow có deadline.

### 8.3. Một key có TTL cũng có thể được evict theo allkeys-LRU/LFU

Policy allkeys không chỉ xét các key có TTL; key có TTL và key không TTL cùng nằm trong nhóm ứng viên.

Ngược lại, policy volatile chỉ xét key có TTL, ngay cả khi một key không TTL có kích thước rất lớn và ít được dùng.

## 9. volatile-ttl: chọn key gần hết hạn

**volatile-ttl** là chính sách xét những key **đang có TTL** và ưu tiên key có **thời hạn còn lại ngắn hơn**.

Ví dụ tại một thời điểm:

~~~text
cache:A  TTL còn 5 giây
cache:B  TTL còn 30 phút
cache:C  TTL còn 2 giờ
user:D   không có TTL
~~~

Khi thiếu bộ nhớ, trong mô hình lựa chọn lý tưởng, **cache:A** là ứng viên hợp lý nhất. **user:D** không đủ điều kiện cho policy volatile-ttl.

### 9.1. Tại sao không cần giữ key sắp hết hạn?

Nếu key A sẽ tự hết hạn rất sớm, evict nó trước có thể giảm tổn thất giá trị cache so với loại B vừa được làm mới và sẽ còn sống lâu.

Tuy nhiên đây không phải cách tối ưu chung cho mọi workload. Key sắp hết hạn có thể cực kỳ hot hoặc đắt để tải lại; volatile-ttl không trực tiếp đo hit rate/miss penalty.

### 9.2. Không bảo đảm chọn TTL thấp nhất toàn keyspace

Redis sử dụng cơ chế lấy mẫu/lựa chọn phù hợp policy. Vì vậy **volatile-ttl ưu tiên TTL nhỏ trong các ứng viên được xem xét**, không phải quét toàn bộ expiry dictionary để đảm bảo luôn chọn key có TTL nhỏ nhất.

### 9.3. Không có TTL thì không được chọn

Nếu mọi key đều **không có TTL**, volatile-ttl không có ứng viên để evict. Redis có thể trả OOM khi ghi cần thêm memory, dù instance có nhiều key.

Đây là khác biệt quan trọng giữa **volatile-ttl** và **allkeys-lru**.

## 10. volatile-lru và volatile-lfu: chỉ xét key có TTL

Hai policy kết hợp **cơ chế chọn LRU/LFU** với **tập ứng viên có TTL**.

~~~text
volatile-lru:
  Candidates = keys có expire metadata
  Ranking    = recency, ưu tiên key ít dùng gần đây

volatile-lfu:
  Candidates = keys có expire metadata
  Ranking    = frequency estimate, ưu tiên key ít dùng thường xuyên
~~~

| Key | TTL | Truy cập | Đủ điều kiện volatile? |
| --- | --- | --- | --- |
| **cache:hot** | 10 phút | 100 GET/phút | Có |
| **cache:cold** | 1 giờ | 1 GET/giờ | Có |
| **config:permanent** | Không TTL | Không được đọc suốt 30 ngày | **Không** |
| **user:session** | 5 phút | 5 GET/phút | Có |

Với volatile-lru, Redis có xu hướng giữ cache:hot hơn cache:cold nếu lịch sử truy cập phù hợp và cả hai xuất hiện trong quá trình xét mẫu. Nó **không được chọn config:permanent**, dù key đó rất lạnh và lớn.

### 10.1. Ưu điểm

Có thể bảo vệ key **không TTL** khỏi eviction trong cùng Redis instance, đồng thời cho phép những cache keys có TTL cạnh tranh nhau để ở lại RAM.

### 10.2. Nhược điểm

Nếu phần lớn memory bị giữ bởi key không có TTL, Redis có thể evict hết các key có TTL rồi **không còn ứng viên**. Khi đó Redis trả OOM cho những writes cần memory, dù còn nhiều key không TTL.

### 10.3. TTL không tự làm key được ưu tiên trong volatile-lru/lfu

Trong volatile-lru, key có TTL 1 giây nhưng vừa GET có thể “mới” hơn key TTL 1 giờ không được đọc suốt 30 phút. Chính sách đánh giá recency, không xếp hạng TTL.

Trong volatile-lfu, key có TTL ngắn nhưng frequency cao có thể được giữ nếu Redis ưu tiên frequency thay vì thời hạn còn lại.

### 10.4. Khi nào dùng?

Khi một Redis instance phục vụ cache có TTL và một số key quan trọng không TTL, volatile-lru/lfu có thể hữu ích. Nhưng nếu dữ liệu quan trọng không được mất, **tách cache riêng khỏi persistent state** thường dễ quản trị rủi ro hơn dùng chung một instance.

## 11. SET, EXPIRE, PERSIST và tập key đủ điều kiện

Một key có thể **ra vào** nhóm ứng viên của volatile policy vì các thao tác thông thường.

### 11.1. SET mặc định thường xóa TTL cũ

~~~redis
SET lab:eviction:user:1 value EX 60
TTL lab:eviction:user:1
SET lab:eviction:user:1 updated
TTL lab:eviction:user:1
~~~

Lệnh SET sau mặc định thay value và **loại bỏ TTL hiện tại**, nếu không chọn tùy chọn giữ TTL. TTL ở cuối thường trả **-1**, tức key tồn tại nhưng không có hạn.

Với **volatile-lru/lfu/ttl**, key đó **không còn là ứng viên eviction**.

### 11.2. SET KEEPTTL giữ TTL

~~~redis
SET lab:eviction:user:2 value EX 60
SET lab:eviction:user:2 updated KEEPTTL
TTL lab:eviction:user:2
~~~

Redis giữ thời hạn ban đầu theo semantics của KEEPTTL. Ứng dụng Java cần phân biệt cache refresh nào muốn gia hạn TTL, giữ TTL, hay xóa TTL.

### 11.3. PERSIST loại key khỏi nhóm volatile

~~~redis
SET lab:eviction:user:3 value EX 60
PERSIST lab:eviction:user:3
TTL lab:eviction:user:3
~~~

Sau PERSIST, key không có TTL nhưng vẫn có thể được allkeys-lru/lfu chọn.

### 11.4. EXPIRE đưa key trở lại nhóm volatile

~~~redis
SET lab:eviction:user:4 value
EXPIRE lab:eviction:user:4 120
~~~

Key lại đủ điều kiện trong nhóm volatile nếu tồn tại và còn expire metadata.

### 11.5. Diễn giải TTL

| TTL | Diễn giải |
| --- | --- |
| **-2** | Key không tồn tại |
| **-1** | Key có nhưng không có TTL |
| **>= 0** | Thời gian còn lại, tính bằng giây |

PTTL trả mili giây. Một lần kiểm tra TTL không tạo cam kết giữ key vì concurrent writers, expiration và eviction có thể xảy ra ngay sau đó.

## 12. noeviction: không được tự mất dữ liệu do memory pressure

Với:

~~~conf
maxmemory-policy noeviction
~~~

Redis không tự loại key chỉ để có chỗ cho writes. Khi memory được tính vượt maxmemory, những command có thể tăng memory thường gặp lỗi kiểu:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

### 12.1. OOM không đồng nghĩa Redis chết hoặc mọi command lỗi

Một số lệnh đọc vẫn có thể làm việc, và những lệnh giảm memory như DEL/UNLINK có thể giúp giải phóng RAM. Mức độ từ chối tùy command flags, server state và phiên bản, vì vậy không giả định mọi lệnh ghi đều có cùng hành vi.

### 12.2. noeviction phù hợp với dữ liệu cần kiểm soát mất mát

- Stream/queue chưa xử lý xong, không được xóa tùy ý.
- Những counters/markers có vai trò quan trọng.
- Dữ liệu phiên giao dịch hoặc tồn kho mà eviction không được phép.
- Workload muốn write errors rõ ràng thay vì mất key âm thầm.

Tuy nhiên noeviction **không bổ sung RAM**: phải có alert, capacity planning và logic xử lý lỗi ghi.

### 12.3. noeviction không có nghĩa data durability

Nếu Redis restart mà không có RDB/AOF/backup đúng, dữ liệu vẫn có thể mất. noeviction chỉ nói về memory pressure, không đảm bảo fsync, replication hay exactly-once.

## 13. Các chính sách random

Redis còn cung cấp:

~~~text
allkeys-random
volatile-random
~~~

Khác LRU/LFU, random không xếp hạng theo độ nóng, nên có thể evict cả key rất hot trong khi giữ key ít dùng. Nhưng với workload gần đồng đều hoặc ít tái sử dụng, hiệu năng tổng thể của random có thể đủ tốt.

### 13.1. Khi nào cân nhắc random?

- Xác suất truy cập tương đối đồng đều.
- Miss penalty giữa các key tương đương.
- Cache entries được thay mới thường xuyên, recency/frequency ít mang ý nghĩa.
- Đã benchmark thực nghiệm trên workload đại diện.

### 13.2. volatile-random vẫn chỉ chọn key có TTL

Tên random không làm mất chữ **volatile**. Nếu mọi key không TTL, Redis không có ứng viên để thu hồi.

### 13.3. Không thể kết luận policy tốt chỉ từ ops/sec

So sánh cả hit ratio, lượng bytes evict, CPU, database refill QPS và p95/p99 API. Chính sách không làm mất key quan trọng có thể có giá trị hơn lợi ích nhỏ về throughput.

## 14. LFU tuning: lfu-log-factor và lfu-decay-time

Đọc cấu hình:

~~~bash
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
~~~

### 14.1. lfu-log-factor

Redis sử dụng bộ đếm LFU xác suất/logarithmic. **lfu-log-factor** điều chỉnh tốc độ tăng của counter khi lượng truy cập tăng.

- Thay đổi factor làm độ nhạy tần suất khác nhau.
- Counter không tăng tuyến tính với số request.
- Không thể suy ra chính xác số GET từ OBJECT FREQ.

### 14.2. lfu-decay-time

**lfu-decay-time** điều khiển tốc độ suy giảm mức frequency theo thời gian, được mô tả bằng khoảng phút trong Redis.

Decay cho phép một key từng rất hot nhưng nay ít dùng dần mất lợi thế so với key mới thường xuyên được truy cập.

### 14.3. Tình huống cần đánh giá

| Workload | Lựa chọn cần thử | Giải thích |
| --- | --- | --- |
| Hot keys ổn định nhiều ngày | LFU | Giữ những key thường xuyên được yêu cầu |
| Hot set đổi mỗi phút | LRU hoặc LFU decay nhanh hơn | Ưu tiên phản ứng theo recency |
| Scan rất nhiều key chỉ một lần | LFU | Có thể giảm cache pollution |
| Rất ít truy cập lặp lại | Random/LRU/LFU đều cần benchmark | Frequency/recency ít có giá trị |
| Cache TTL rất ngắn | Volatile-TTL hoặc LRU/LFU tùy chi phí miss | TTL và eviction mang mục tiêu khác nhau |

### 14.4. Sau khi đổi policy

Metadata LRU/LFU có cách mã hóa và diễn giải riêng. Khi chuyển giữa policy, không giả định counter lịch sử luôn phản ánh chính xác workload mới; nên có giai đoạn warm-up và đo lại.

### 14.5. Không áp dụng một con số từ blog cũ cho mọi phiên bản

Chi tiết eviction, mặc định và memory metrics thay đổi theo Redis release. Lưu phiên bản/config cùng benchmark để biết kết quả đang đánh giá trên môi trường nào.

## 15. OBJECT IDLETIME, OBJECT FREQ và độ nóng của key

Redis cung cấp:

~~~bash
redis-cli OBJECT IDLETIME lab:eviction:sample
redis-cli OBJECT FREQ lab:eviction:sample
~~~

**Không phải cả hai đều phù hợp trong cùng một eviction policy**: Redis dùng metadata key khác nhau cho LRU và LFU.

| Lệnh | Tín hiệu | Giới hạn |
| --- | --- | --- |
| **OBJECT IDLETIME** | Key đã lâu không được truy cập đến mức nào trong policy LRU/non-LFU | Không khả dụng theo cách này khi dùng LFU |
| **OBJECT FREQ** | Tần suất sử dụng ước lượng với policy LFU | Không phải hit count chính xác |
| **TTL/PTTL** | Thời gian sống còn lại | Không đo độ nóng |
| **MEMORY USAGE** | Kích thước memory ước lượng của một key | Có sampling với composite objects |
| **TYPE** | Loại dữ liệu | Không đo recency hoặc frequency |

### 15.1. Ví dụ khi đang dùng allkeys-lru

~~~bash
redis-cli CONFIG GET maxmemory-policy
redis-cli OBJECT IDLETIME lab:eviction:sample
~~~

Đo idle time để hiểu tương đối key đã không được dùng bao lâu. Nhưng truy cập key với GET có thể thay đổi metadata recency; do đó đo trên một môi trường có traffic sẽ biến động.

### 15.2. Ví dụ khi đang dùng allkeys-lfu

~~~bash
redis-cli CONFIG GET maxmemory-policy
redis-cli OBJECT FREQ lab:eviction:sample
~~~

Không biến giá trị FREQ thành số lần GET hoặc QPS. LFU có counter xác suất và decay, phù hợp so sánh tương đối hơn đếm nghiệp vụ.

### 15.3. Đừng chạy OBJECT trên toàn bộ keyspace production

Một tập lệnh quét hàng triệu key rồi gọi OBJECT liên tục có thể làm Redis chịu tải và gây sai số quan sát. Hãy dùng sampling có kiểm soát và telemetry của ứng dụng nếu cần đo workload.

## 16. Memory accounting: vì sao maxmemory khác RSS?

Quan sát trên Redis test:

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
redis-cli INFO clients
~~~

| Metric | Góc nhìn |
| --- | --- |
| **used_memory** | Memory do allocator Redis quản lý |
| **used_memory_rss** | RAM resident mà hệ điều hành ghi nhận |
| **used_memory_peak** | Đỉnh used_memory |
| **used_memory_dataset** | Phần bộ nhớ dataset theo thống kê |
| **mem_not_counted_for_evict** | Một số buffers không đưa vào ngưỡng eviction |
| **mem_replication_backlog** | Bộ nhớ replication backlog |
| **mem_total_replication_buffers** | Tổng replication buffers, nếu phiên bản hỗ trợ |
| **mem_clients_normal** | Bộ nhớ normal client connections |
| **mem_aof_buffer** | Bộ nhớ AOF buffers, nếu có |
| **maxmemory** | Giới hạn cấu hình Redis |
| **maxmemory_policy** | Policy thu hồi |
| **mem_fragmentation_ratio** | Chỉ báo phân mảnh RSS/allocator |

### 16.1. Những buffer không được tính vào eviction vẫn ăn RAM

Một số buffer phục vụ replication/AOF có thể không được tính vào phép xét khi evict key, tránh vòng lặp eviction gây tăng replication/AOF traffic rồi lại evict.

Dù vậy, buffers vẫn **tiêu tốn RAM thật**. Đặt maxmemory sát giới hạn container dễ dẫn đến OOM-kill khi buffering, fragmentation hoặc fork/COW tăng.

### 16.2. RSS không nhất thiết giảm ngay sau eviction

Eviction có thể làm **used_memory** giảm nhưng RSS vẫn cao do allocator chưa trả các trang bộ nhớ, fragmentation hoặc bộ nhớ đã được cấp cho tiến trình. Không kết luận eviction bị lỗi chỉ vì RSS không giảm theo một tỷ lệ tức thì.

### 16.3. Dữ liệu cấu trúc có overhead

Một Hash, Sorted Set hoặc Stream có memory overhead cho metadata, encoding, pointers và index. Size value thô không phản ánh đủ tài nguyên.

~~~bash
redis-cli MEMORY USAGE lab:eviction:sample
redis-cli TYPE lab:eviction:sample
~~~

**MEMORY USAGE** giúp ước lượng memory một key; với composite objects, kết quả có thể phụ thuộc sampling các phần tử. Không quét toàn keyspace production chỉ để đo mọi key.

### 16.4. Headroom hệ thống

Ngoài dataset, phải dành RAM cho client buffers, replication backlog, AOF/RDB, fork/COW, fragmentation và tăng tải đột biến. Trong Kubernetes, cgroup/container memory limit mới là giới hạn vật lý quan trọng, không chỉ maxmemory Redis.

## 17. Quan sát eviction, expiration và cache hit rate

~~~bash
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO memory
~~~

| Counter | Ý nghĩa |
| --- | --- |
| **keyspace_hits** | Số lượt lookup key tìm thấy |
| **keyspace_misses** | Số lượt lookup key không tồn tại |
| **evicted_keys** | Tổng key đã bị evict từ khi counter bắt đầu |
| **expired_keys** | Tổng key đã được dọn vì TTL |
| **total_commands_processed** | Tổng commands xử lý |
| **instantaneous_ops_per_sec** | Tốc độ command tại thời điểm quan sát |
| **db0:keys,expires,avg_ttl** | Thống kê số key/TTL theo DB nếu khả dụng |

### 17.1. Hit ratio theo cửa sổ thời gian

\[
\mathrm{hitRatio}=
\frac{\Delta\mathrm{keyspace\_hits}}
{\Delta\mathrm{keyspace\_hits}+\Delta\mathrm{keyspace\_misses}}
\]

Nếu trong 5 phút có **90.000 hits** và **10.000 misses**, hit ratio là **90%**.

Phải dùng **delta counters** giữa hai lần đo, không lấy tỉ lệ lũy kế từ khi Redis startup để đánh giá vừa đổi eviction policy.

### 17.2. Vì sao hit ratio Redis khác hit ratio HTTP cache?

- Một Redis command có thể lookup nhiều keys.
- Java client-side cache có thể trả hit mà không gọi Redis.
- Miss có thể do key chưa bao giờ được tạo, không phải do eviction.
- TTL và DEL chủ động cũng có thể gây miss.
- Ứng dụng đổi prefix hoặc workload thì hit rate đổi dù policy không đổi.

### 17.3. Miss penalty quan trọng hơn tỉ lệ hit đơn thuần

Một key phải gọi SQL mất 500 ms để rebuild đắt hơn key có thể tính lại trong 1 ms. Do đó cần tối ưu **chi phí refill, p95/p99 latency, database QPS** và tải background.

### 17.4. Phân biệt eviction với expiration

Nếu misses tăng nhưng evicted_keys không tăng, xem TTL quá ngắn, xóa chủ động, lỗi key builder hoặc dữ liệu mới. Nếu evicted_keys tăng nhanh khi used memory sát ngưỡng, xem lại policy và capacity.

## 18. Chọn policy theo workload thực

### 18.1. Hot keys ổn định

~~~text
1% keys nhận 80% GET
99% keys được đọc ít
Hot set ổn định nhiều ngày
~~~

**allkeys-lfu** đáng benchmark vì có xu hướng giữ key thường xuyên được truy cập. LRU cũng có thể hoạt động tốt nếu hot set liên tục được đọc; không có bảo đảm LFU luôn thắng.

### 18.2. Hot keys đổi nhanh theo giờ

~~~text
Sáng: campaign A nóng
Trưa: campaign B nóng
Chiều: campaign C nóng
~~~

**allkeys-lru** có thể thích nghi nhanh theo recency. LFU có decay nhưng các key nóng cũ đôi khi vẫn giữ frequency cao một thời gian.

### 18.3. Key sắp hết hạn nhưng rất hot

~~~text
key A: TTL 3 giây, 100 GET/s
key B: TTL 1 giờ, 1 GET/phút
key C: TTL 1 ngày, rất ít dùng
~~~

**volatile-ttl** có thể ưu tiên A vì TTL sắp hết; điều này có thể làm cache miss tăng nếu A tốn công rebuild. **volatile-lfu** có thể giữ A cho tới lúc TTL thực sự hết hạn.

### 18.4. Một job scan nhiều key chỉ một lần

LRU có thể bị cache pollution khi job đọc lượng lớn key hiếm dùng, khiến nhiều key “lạnh” có recency mới. LFU thường đáng thử trong trường hợp này, nhưng có thể tốt hơn nếu tách batch workload khỏi cache interactive.

### 18.5. Chính sách phải theo yêu cầu mất dữ liệu

Khi Redis chỉ là cache tái tạo được, eviction có thể chấp nhận. Khi Redis giữ dữ liệu nghiệp vụ không được mất, việc chọn allkeys-lru/lfu chỉ vì throughput tốt hơn có thể vi phạm yêu cầu sản phẩm.

## 19. Java/Spring Data Redis: cache-aside có TTL và fallback

Ứng dụng Java phải chịu được key mất bất kỳ lúc nào nếu Redis được cấu hình eviction, kể cả TTL còn dương.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class UserProfileCache {
    private final StringRedisTemplate redis;

    public UserProfileCache(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public String getOrLoad(
            String userId,
            Supplier<String> databaseLookup) {

        if (userId == null
                || !userId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid userId");
        }

        String key = "cache:user:" + userId + ":profile";
        String cached = redis.opsForValue().get(key);

        if (cached != null) {
            return cached;
        }

        String loaded = Objects.requireNonNull(
            databaseLookup.get(), "Profile does not exist"
        );

        redis.opsForValue().set(
            key, loaded, Duration.ofMinutes(10)
        );

        return loaded;
    }
}
~~~

### 19.1. Đây là demo, chưa chống cache stampede

Nếu 500 requests cùng miss khi một hot key bị evict, có thể có 500 truy vấn database đồng thời. Production cần request coalescing, single-flight, concurrency limits hoặc cơ chế lock với deadline phù hợp.

### 19.2. SET thành công không đảm bảo key còn mãi

Ngay sau SET, Redis có thể evict key nếu thiếu bộ nhớ. GET lần sau vẫn có thể miss. Không được coi cache là nguồn sự thật nếu mất key làm mất dữ liệu nghiệp vụ.

### 19.3. TTL jitter để giảm hết hạn đồng loạt

Đặt hàng chục nghìn key cùng TTL 600 giây vào cùng một thời điểm có thể gây refill spike sau 600 giây.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

long ttlSeconds =
    540 + ThreadLocalRandom.current().nextLong(121);

redis.opsForValue().set(
    key, loaded, Duration.ofSeconds(ttlSeconds)
);
~~~

Ví dụ cho TTL trong khoảng **540–660 giây**. Chỉ dùng jitter nếu giới hạn stale dữ liệu cho phép; không tự tăng thời gian cache của dữ liệu phân quyền nhạy cảm.

## 20. Java/Lettuce: đọc thông số eviction để monitor

Ví dụ Java đọc INFO memory và INFO stats bằng Lettuce từ Redis local:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisMemoryMonitor {

    public String info(String section) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            return commands.info(section);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Gọi info("memory") và info("stats") để lấy dữ liệu cần parse. Mã chỉ minh họa, chưa cấu hình TLS/ACL và quản lý RedisClient theo vòng đời production.

### 20.1. Parse INFO theo tên field

Bỏ dòng comment/rỗng, tách dấu hai chấm đầu tiên, xử lý field không tồn tại như UNKNOWN và cảnh giác counter reset do Redis restart.

### 20.2. Không tạo RedisClient mới theo request trong production

Tái sử dụng RedisClient, thiết lập timeout phù hợp, bảo vệ credentials và theo dõi connection pool. Nếu metric collection gây tải cao, chính nó cũng có thể ảnh hưởng latency.

## 21. Redis Cluster, replication và eviction

Trong Redis Cluster, **mỗi Redis process/primary có maxmemory và memory pressure riêng**. Không có một maxmemory chung toàn Cluster tự cân bằng lượng RAM giữa các shards.

~~~mermaid
flowchart TD
    K["Redis keys → hash slots"] --> P1["Primary A: RAM riêng"]
    K --> P2["Primary B: RAM riêng"]
    K --> P3["Primary C: RAM riêng"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
~~~

### 21.1. Một shard có thể đầy khi Cluster còn dư RAM

Primary A có thể evict nhiều key trong khi primary B vẫn còn nhiều RAM. Trung bình memory utilization toàn Cluster không phản ánh tình trạng ở từng shard.

### 21.2. Hash tag quá rộng tạo hot slot

~~~text
tenant:{bigtenant}:user:1
tenant:{bigtenant}:user:2
tenant:{bigtenant}:user:3
...
~~~

Tất cả keys vào cùng một slot. Primary sở hữu slot ấy có thể nóng về RAM/CPU; thêm primary không tự chia nhỏ slot đó. Chọn hash tag theo aggregate cần atomicity, không theo toàn tenant cực lớn nếu không có lý do.

### 21.3. Replica cũng cần memory headroom

Replica thường nhận hiệu ứng xóa/eviction từ primary để giữ dataset tương ứng. Trong những Redis version/cấu hình thường gặp, replica không tự chạy eviction giống primary khi replica-ignore-maxmemory bật, nhưng vẫn có thể gặp OOM thật nếu thiếu RAM.

Không dùng maxmemory-policy trên replica như một cơ chế thay thế capacity planning. Cần theo dõi replication buffers, AOF/RDB và trường hợp replica được promote sau failover.

### 21.4. Failover có thể thay đổi hành vi nếu config không đồng nhất

Replica trở thành primary sẽ nhận writes và chịu trách nhiệm eviction theo policy của nó. Đồng bộ hóa các cấu hình memory, TTL, persistence và headroom theo những vai trò node có thể đảm nhận.

## 22. Eviction, replication và AOF/RDB: dữ liệu có thể mất như thế nào?

Eviction là một thay đổi trạng thái thật trên Redis. Khi key bị primary evict, replica cần phản ánh việc xóa để dataset đồng bộ theo cơ chế replication. Persistent state cũng có thể phản ánh việc key không còn tồn tại.

### 22.1. Eviction không chỉ làm mất cache trong một connection

~~~text
Primary:
  cache:profile:42 đang tồn tại
  Redis vượt maxmemory
  Policy chọn cache:profile:42
  Key bị evict

Replica:
  Nhận diễn biến trạng thái tương ứng từ primary
  Key không còn là bản sao có thể đọc lâu dài
~~~

Do đó **đọc từ replica không giúp tìm lại một key đã bị primary evict**. Replica không phải backup được chụp trước khi eviction.

### 22.2. AOF/RDB không phục hồi key đã bị evict theo ý muốn

Redis persistence dùng để khôi phục trạng thái server, không giữ lại mọi phiên bản cũ của từng key. Nếu key đã bị evict rồi thay đổi trạng thái được ghi vào persistence, restart không phải phương pháp “undo” eviction.

Muốn khả năng khôi phục dữ liệu bị xóa/evict sai, cần backup/snapshot có retention, nguồn sự thật hoặc event log ngoài Redis theo nghiệp vụ.

### 22.3. Dùng cùng Redis cho cache và queue quan trọng là nguy hiểm

Giả sử cùng một instance có:

~~~text
cache:page:*           (cache, có thể rebuild)
stream:orders          (work chưa XACK)
payment:dedup:*        (marker idempotency)
~~~

Nếu dùng **allkeys-lru/lfu**, ngay cả những key quan trọng cũng đủ điều kiện bị evict. Mất Stream key hoặc idempotency marker có thể tạo mất việc/trùng xử lý mà policy không phân biệt được ý nghĩa nghiệp vụ.

**Giải pháp ưu tiên là tách instance/cluster hoặc phân tầng dữ liệu**, không dựa vào quy ước tên key để ngăn allkeys policy chọn dữ liệu quan trọng.

### 22.4. volatile policy cũng không đảm bảo retention nghiệp vụ

Nếu marker idempotency có TTL 24 giờ nhưng cache share instance dùng volatile-lru, marker ấy cũng đủ điều kiện eviction **trước khi 24 giờ kết thúc**. TTL 24 giờ là thời hạn tối đa, không phải minimum retention.

Nếu marker bắt buộc giữ đủ 24 giờ để ngăn double charge, không nên đặt nó vào một cache instance có eviction không kiểm soát.

## 23. Chọn policy theo mô hình sử dụng thực tế

| Hệ thống | Policy nên đánh giá | Điều kiện trước khi chọn |
| --- | --- | --- |
| Redis chỉ lưu cache, mọi key có thể rebuild | **allkeys-lru** hoặc **allkeys-lfu** | Theo dõi hit rate, miss penalty, database load |
| Cache hot set ổn định | **allkeys-lfu** | Điều chỉnh decay, xác minh p99 và tần suất hot |
| Cache xu hướng truy cập đổi nhanh | **allkeys-lru** | Xem tác động batch scan và burst |
| Phần lớn cache entry có TTL và giá trị gần tương đương | **volatile-ttl** có thể thử | Hiểu thiếu ứng viên có thể gây OOM |
| Cache và một số key không TTL | **volatile-lru/lfu** có thể cân nhắc | Không dùng thay thế phân tách dữ liệu quan trọng |
| Counter/Stream/queue không được mất ngẫu nhiên | **noeviction** thường cần xem xét | Có capacity, persistence, failover và handling write OOM |
| Key được truy cập khá đồng đều | **allkeys-random** có thể thử | Test miss cost và dữ liệu đều quan trọng tương đương |
| Session token mang yêu cầu bảo mật nghiêm ngặt | Chọn theo freshness/security contract | Không mặc định evict hoặc kéo dài TTL tùy tiện |

Không có bảng nào tự đưa ra câu trả lời production chỉ từ tên workload. Phải kiểm thử với dữ liệu thật hoặc mô phỏng đủ gần.

### 23.1. Ba câu hỏi để quyết định

1. **Key bị evict có thể được rebuild không?** Nếu không, hãy tách khỏi cache eviction hoặc đổi kiến trúc.
2. **Key nào đáng giữ hơn?** Nếu gần đây quan trọng, xét LRU. Nếu hot lâu dài quan trọng, xét LFU. Nếu key gần hết hạn ít giá trị hơn, thử volatile-ttl.
3. **Giới hạn RAM đang nằm ở đâu?** Với Cluster, phải đo theo shard. Nếu memory nằm trong non-evictable keys, volatile policy có thể vô dụng.

### 23.2. Thí nghiệm công bằng

So sánh policies cần giữ ổn định:

- Dataset và phân phối key/value sizes.
- Workload QPS, key popularity, traffic burst.
- TTL distribution và tỷ lệ key không TTL.
- maxmemory, samples, hardware, storage và client concurrency.
- Khoảng warm-up trước khi đo.
- Cache hit/miss, evictions, CPU, RSS, database refill và latency p99.
- Chính sách retry và failure handling của ứng dụng.

Không so allkeys-lfu sau một giờ warm-up với allkeys-lru chỉ mới 10 giây rồi kết luận LFU tốt hơn.

## 24. Runbook: Redis báo OOM hoặc eviction tăng bất thường

### Bước 1 — Kiểm tra policy và ngưỡng

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli INFO memory
~~~

Xác định:

- maxmemory có được cấu hình đúng chưa?
- Memory đang dùng so với ngưỡng là bao nhiêu?
- Policy hiện tại là noeviction, allkeys hay volatile?
- mem_not_counted_for_evict và RSS có tạo headroom problem không?

### Bước 2 — Xem candidate set có đủ không

Nếu policy volatile, kiểm tra tỷ lệ keys có TTL bằng **INFO keyspace** và sampling. Một lượng lớn key không TTL có thể giữ gần hết RAM và khiến Redis không còn ứng viên.

Không dùng **KEYS \*** để quét toàn bộ keyspace production. Nếu cần điều tra, dùng SCAN có giới hạn hoặc thống kê telemetry phù hợp và tính đến overhead.

### Bước 3 — Phân biệt eviction với expiration

~~~bash
redis-cli INFO stats
redis-cli INFO keyspace
~~~

Đo delta(evicted_keys), delta(expired_keys), delta(keyspace_hits/misses). Nếu expired tăng đột biến mà evicted không tăng, xem TTL synchronization hoặc thời gian sống quá ngắn.

### Bước 4 — Phát hiện hot key, large key và leak

- Một Hash/Sorted Set/Stream có lớn bất thường?
- Key namespace mới có bỏ TTL ngoài ý muốn do SET?
- Số keys tăng nhanh hơn dự đoán?
- Có retry tạo vô hạn key hoặc sai key builder?
- Một shard nhận traffic/keys áp đảo do hash tags quá rộng?
- Buffer từ clients/replication/AOF có tăng?

Dùng **MEMORY USAGE** cho những key mẫu, không quét toàn bộ production với thao tác blocking.

### Bước 5 — Xem Redis là cache hay system of record

Nếu là cache, có thể cân nhắc tăng memory, giảm entry size, TTL tuning, đổi LRU/LFU hoặc tách workload. Nếu chứa dữ liệu không được mất, không “chữa” OOM bằng cách bật allkeys-lru một cách vội vàng.

### Bước 6 — Điều tra phía Java

- API cache misses có đẩy database QPS lên cao không?
- Có cache stampede và retry storms không?
- GET/SET đang tạo hot key không?
- Java có SET key mà vô tình xóa TTL không?
- Có client local cache với invalidation bị lỡ không?
- API latency p99 và error rate có thay đổi cùng evictions?

### Bước 7 — Thay đổi có kiểm soát

Thực hiện trên staging/canary trước:

- Policy mới hoặc maxmemory mới.
- maxmemory-samples phù hợp.
- LFU log-factor/decay khi có số liệu.
- TTL jitter hoặc thay cache key design.
- Tăng RAM/reshard/shard capacity.
- Cô lập dữ liệu quan trọng khỏi cache instance.

Cần dự trù rollback, giám sát memory p99 và kiểm thử khả năng rebuild dữ liệu khi cache rỗng.

### Bước 8 — Xác minh kết quả

Một thay đổi chỉ được coi hiệu quả khi:

- Write OOM giảm theo mục tiêu.
- Eviction rate ổn định, không tăng vô hạn.
- Cache hit rate/miss penalty và database load được cải thiện.
- RSS/container memory vẫn có headroom.
- P99 và error rate không xấu đi.
- Không có key quan trọng bị mất ngoài lifecycle mong muốn.
- Cluster shards không còn memory hotspot mới.

## 25. Case study: volatile-lru báo OOM dù Redis còn nhiều key

Giả sử một Redis instance có:

~~~text
maxmemory:                 2 GiB
Dữ liệu không TTL:         1.65 GiB
Dữ liệu cache có TTL:      0.25 GiB
Memory/buffers/overhead:   0.10 GiB (minh họa)
Policy:                    volatile-lru
Workload:                  Ghi cache keys mới liên tục
~~~

**Các số trên chỉ để minh họa**, không nhằm mô phỏng chính xác cách Redis tính mọi memory buffer.

### 25.1. Ban đầu

Redis có thể evict những cache keys có TTL. Nhưng nếu lượng key volatile còn lại rất ít, memory vẫn bị giữ chủ yếu bởi 1,65 GiB key không TTL và overhead.

### 25.2. Sau khi hết ứng viên

Một write mới cần tăng RAM có thể bị từ chối với OOM, dù vẫn có nhiều key không TTL. Đó là hành vi đúng của **volatile-lru**: không được chọn key thiếu expire metadata.

### 25.3. Ba cách xử lý có đánh đổi

**Phương án A — Tăng maxmemory/RAM:** hữu ích nếu dữ liệu không TTL có lý do nghiệp vụ cần giữ; phải đủ RAM/container headroom.

**Phương án B — Tách cache sang instance allkeys-lru/lfu:** vừa giảm xung đột giữa những lớp dữ liệu, vừa cho cache được evict toàn bộ khi thiếu RAM.

**Phương án C — Rà lại lifecycle của key không TTL:** nếu nhiều key đáng lẽ phải EXPIRE nhưng do SET mới làm rơi TTL, sửa code/key design và làm sạch có kiểm soát.

**Không chọn bừa allkeys-lru** trên instance chung nếu 1,65 GiB key không TTL chứa dữ liệu quan trọng không được mất.

## 26. Bài thực hành trên Redis độc lập

Dùng Redis local/staging **dành riêng cho lab**, không chạy trên Redis production hoặc Redis chung người khác dùng. Khi cần cấu hình maxmemory, phải biết dữ liệu trong instance test có thể bị evict.

### Bài 1 — Đọc policy hiện tại

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli INFO memory
~~~

Ghi lại giới hạn RAM, policy và memory metrics. Giải thích sự khác nhau giữa used_memory và used_memory_rss.

### Bài 2 — TTL và PERSIST

~~~bash
redis-cli SET lab:eviction:ttl value EX 120
redis-cli TTL lab:eviction:ttl
redis-cli PERSIST lab:eviction:ttl
redis-cli TTL lab:eviction:ttl
~~~

Giải thích key ra khỏi tập ứng viên volatile sau PERSIST nhưng vẫn đủ điều kiện allkeys.

### Bài 3 — SET làm mất TTL

~~~bash
redis-cli SET lab:eviction:keep value EX 120
redis-cli SET lab:eviction:keep updated
redis-cli TTL lab:eviction:keep
~~~

Sau đó:

~~~bash
redis-cli SET lab:eviction:keep value EX 120
redis-cli SET lab:eviction:keep updated KEEPTTL
redis-cli TTL lab:eviction:keep
~~~

Ghi lại khác biệt và liên hệ cache refresh code.

### Bài 4 — LRU và thời gian idle

Trên Redis lab có policy LRU và đủ key tồn tại:

~~~bash
redis-cli OBJECT IDLETIME lab:eviction:sample
redis-cli GET lab:eviction:sample
redis-cli OBJECT IDLETIME lab:eviction:sample
~~~

Quan sát recency thay đổi. Giải thích tại sao không thể dựa vào một IDLETIME để dự đoán chính xác key nào sẽ bị evict.

### Bài 5 — LFU và xác suất

Trên Redis lab **riêng** đã chọn policy allkeys-lfu:

~~~bash
redis-cli OBJECT FREQ lab:eviction:sample
redis-cli GET lab:eviction:sample
redis-cli OBJECT FREQ lab:eviction:sample
~~~

Thực hiện nhiều GET, xem counter thay đổi. Vì sao hai GET không nhất thiết làm counter tăng đúng 2 đơn vị?

### Bài 6 — Quan sát maxmemory-samples

Trên staging, so sánh kết quả benchmark dưới các sample settings khác nhau, giữ nguyên workload và RAM. Ghi lại cache hits, misses, evictions, CPU và latency p99.

Không có yêu cầu xác định tên key phải bị evict sau một lần SET cụ thể.

### Bài 7 — Volatile policy không có ứng viên

Trên instance lab có maxmemory giới hạn và volatile policy, tạo nhiều key **không TTL** rồi phát sinh write đủ gây pressure. Quan sát OOM khi không còn key có TTL đủ điều kiện.

Dừng khi đã ghi nhận kết quả; không cố chạy đến OS OOM-kill.

### Bài 8 — So allkeys-lru với volatile-lru

Dùng dataset giống nhau: một nhóm key có TTL và một nhóm không TTL. So sánh số lần evict của hai nhóm dưới cùng workload. Trình bày lý do chỉ allkeys có thể chọn key không TTL.

### Bài 9 — Volatile-ttl

Tạo ba key với TTL 5, 50 và 500 giây trên Redis test. Khi tạo pressure, quan sát key nào mất trước qua thống kê/sampling. Vì sao không thể viết assert rằng key TTL 5 giây **chắc chắn** bị evict trước mỗi lần?

### Bài 10 — Key size và memory

~~~bash
redis-cli MEMORY USAGE lab:eviction:sample
redis-cli INFO memory
~~~

So sánh key String nhỏ với Hash/Set có nhiều phần tử trên instance test. Giải thích tại sao chỉ so giá trị payload không đủ tính RAM budget.

### Bài 11 — Evicted so với expired

Trên Redis test bật keyevent notifications phù hợp nếu có quyền:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ee
redis-cli SUBSCRIBE '__keyevent@0__:evicted'
~~~

Chỉ trên instance test. Thử tạo memory pressure để nhận **evicted**, sau đó thử key hết TTL và giải thích vì sao **expired** không được phát vào channel này. Nếu cần quan sát expired, phải bật thêm cờ **x** và subscribe channel tương ứng.

### Bài 12 — Java cache miss và stampede

Dùng UserProfileCache ở mục 19. Giả lập nhiều requests đọc một key vừa expired hoặc evicted. Đo số lượt gọi databaseLookup và thiết kế coalescing/bounded refill để tránh nạp lại đồng thời.

### Bài 13 — Metrics theo cửa sổ

Lấy INFO stats cách nhau 5 phút, tính delta hits/misses/evictions/expirations. Ghi rõ có Redis restart hay không và vẽ xu hướng để phân biệt nguyên nhân cache miss.

### Bài 14 — Redis Cluster

Giả sử ba primary có mức memory lần lượt 95%, 55% và 30%. Nêu lý do trung bình Cluster có thể đánh lừa, tìm hot shard và đánh giá lại hash tag hoặc sharding theo aggregate.

### Bài 15 — Thiết kế cache production

Một service Java có 1 triệu cache keys, 5% cực hot, miss penalty SQL 200 ms và API p99 mục tiêu 50 ms. Lập đề xuất so sánh LRU, LFU và TTL, nêu maxmemory/headroom, cache stampede, fallback và cách benchmark trên dữ liệu đại diện.

## 27. Câu hỏi tự đánh giá

1. Eviction khác expiration ở điều kiện khởi phát nào?
2. Key TTL 1 giờ có thể bị evict ngay sau khi tạo không?
3. Khi noeviction, Redis có tự xóa key có TTL đã quá hạn không?
4. maxmemory có phải trần RAM RSS vật lý của process không?
5. allkeys-lru khác volatile-lru ở tập key đủ điều kiện ra sao?
6. allkeys-lfu khác volatile-lfu như thế nào?
7. Redis có allkeys-ttl không?
8. volatile-ttl ưu tiên đặc điểm gì?
9. volatile-ttl có bắt buộc chọn key có TTL thấp nhất toàn keyspace không?
10. Vì sao volatile policy có thể báo OOM khi key không TTL chiếm nhiều RAM?
11. SET KEEPTTL ảnh hưởng nhóm ứng viên volatile như thế nào?
12. PERSIST thay đổi khả năng eviction của key ra sao?
13. Redis LRU có phải danh sách global LRU chính xác không?
14. maxmemory-samples ảnh hưởng điều gì?
15. LFU counter có đo số GET chính xác không?
16. lfu-log-factor ảnh hưởng cơ chế frequency như thế nào?
17. lfu-decay-time có mục đích gì?
18. LFU có thể phù hợp hơn LRU với workload scan một lần không?
19. Khi hot keys đổi nhanh theo giờ, nên đo LRU và LFU như thế nào?
20. OBJECT IDLETIME khác OBJECT FREQ ở điểm gì?
21. Vì sao không nhất thiết dùng được cả IDLETIME và FREQ trong cùng policy?
22. MEMORY USAGE có phản ánh đủ chi phí dữ liệu composite không?
23. mem_not_counted_for_evict vì sao vẫn ảnh hưởng RAM thật?
24. Vì sao used_memory giảm nhưng RSS chưa giảm?
25. Tính cache hit ratio theo delta counter thế nào?
26. Vì sao keyspace_misses tăng không chứng minh policy eviction kém?
27. Cách phân biệt evicted_keys và expired_keys trên dashboard?
28. Eviction có thể gây cache stampede như thế nào?
29. TTL jitter giải quyết vấn đề gì và có thể làm sai freshness contract khi nào?
30. noeviction có đủ để bảo đảm message Streams không bao giờ mất không?
31. Redis primary evict key rồi replica có giữ được key ấy để đọc không?
32. Mỗi Redis Cluster shard có memory pressure riêng không?
33. Vì sao hash tag toàn tenant có thể gây hot shard?
34. Nếu memory OOM, có nên lập tức đổi sang allkeys-lru trên Redis chứa payment marker không?
35. Khi chọn eviction policy, ngoài hit ratio còn nên đo metric nào?

## 28. Tổng kết và checklist vận hành

Một Redis cache có chính sách eviction an toàn cần trả lời được bảy câu hỏi:

1. **Dữ liệu này có được phép mất không?** Nếu không, đừng để nó nằm trong nhóm candidate của policy eviction.
2. **Những key nào đủ điều kiện thu hồi?** allkeys chọn rộng, volatile chỉ chọn key có TTL, noeviction từ chối tự thu hồi.
3. **Độ nóng đo bằng gì?** LRU đo recency gần đúng; LFU dùng frequency ước lượng có decay; volatile-ttl xét thời hạn còn lại.
4. **Có đủ RAM headroom không?** maxmemory khác RSS, chưa kể replication, AOF, clients và fork/COW.
5. **Ứng dụng chịu được cache miss chưa?** Java phải có fallback, bounded refill, chống stampede và không dùng cache như nguồn sự thật.
6. **Policy đang đem lại lợi ích nào?** Đo hit/miss, eviction/expiration, p99 latency và miss penalty bằng dữ liệu thực.
7. **Cluster có cân bằng không?** Mỗi node có pressure riêng; hot slot không biến mất chỉ vì tổng RAM Cluster còn thừa.

**Điểm cần nhớ:** Redis chọn key để thu hồi theo **maxmemory-policy** và những tín hiệu được **lấy mẫu/xấp xỉ**. **LRU** ưu tiên key ít dùng gần đây, **LFU** ưu tiên key có tần suất sử dụng thấp theo counter có decay, còn **volatile-ttl** ưu tiên key có TTL ngắn trong tập keys được phép lựa chọn. **TTL expiration hoạt động độc lập**, và key có TTL vẫn có thể bị evict trước hạn. Với Redis phục vụ Java/cache, hãy chọn policy dựa trên khả năng tái tạo dữ liệu, dùng quan sát INFO và benchmark để kiểm chứng, luôn chừa headroom RAM và không để dữ liệu nghiệp vụ quan trọng bị evict ngoài ý muốn.

Tài liệu tham khảo chính thức: [Redis key eviction](https://redis.io/docs/latest/develop/reference/eviction/), [EXPIRE](https://redis.io/docs/latest/commands/expire/), [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/) và [INFO](https://redis.io/docs/latest/commands/info/).
