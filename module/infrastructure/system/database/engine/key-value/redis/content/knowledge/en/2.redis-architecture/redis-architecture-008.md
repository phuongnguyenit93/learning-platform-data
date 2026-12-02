# Phân biệt chế độ độc lập, Sentinel và Redis Cluster

## 1. Vì sao Redis có nhiều mô hình triển khai?

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, lưu bền và replication. Redis thường phục vụ cache, session, bộ đếm, hàng đợi, bảng xếp hạng hoặc dữ liệu cần truy cập với độ trễ thấp. Khi ứng dụng Java tăng trưởng, cách triển khai Redis quyết định **dữ liệu được đặt ở đâu, lệnh chạy trên node nào, ứng dụng tìm địa chỉ Redis thế nào và chuyện gì xảy ra khi một node ngừng hoạt động**.

Ba mô hình cần phân biệt:

1. **Standalone (chế độ độc lập):** một Redis server sở hữu toàn bộ keyspace, phù hợp cách triển khai đơn giản. Có thể cấu hình replication riêng nhưng một instance đơn lẻ không có cơ chế tự động đổi primary.
2. **Redis với Sentinel:** một primary giữ keyspace, các replica nhận bản sao; nhiều tiến trình Sentinel theo dõi và phối hợp chuyển replica thành primary khi primary cũ bị lỗi. Mục tiêu chính là **high availability** (HA) trên *một* keyspace.
3. **Redis Cluster:** keyspace được chia thành những phần logic gọi là **hash slots**, phân bố trên nhiều master. Cluster có replication và cơ chế failover nội bộ; mục tiêu là **sharding** để tăng dung lượng, thông lượng và cải thiện khả năng phục vụ khi một số node hỏng.

**Bốn khả năng không đồng nghĩa:** replication tạo bản sao; failover chọn node thay thế; sharding phân phối các key khác nhau lên nhiều master; RDB/AOF lưu dữ liệu để phục hồi sau khởi động. Việc tăng số bản sao không tự tăng dung lượng dữ liệu khác nhau mà hệ thống chứa được. Việc bật AOF không khiến failover tự động. Sentinel cũng không biến một keyspace thành nhiều shard.

### Mục tiêu học tập

Sau bài này, bạn có thể vẽ luồng yêu cầu trong ba mô hình, phân biệt primary/replica/Sentinel/master/slot/quorum; giải thích MOVED/ASK và CROSSSLOT; chọn client Java đúng topology; nhận diện giới hạn nhất quán của failover; và thực hiện các lệnh kiểm tra kiến trúc ở môi trường lab.

## 2. Cách tổ chức node ở ba mô hình

### 2.1. Standalone: một điểm xử lý

~~~mermaid
flowchart LR
    A["Ứng dụng Java"] --> M["Redis standalone<br/>Toàn bộ keyspace"]
    M --> D["String / Hash / Set / ZSet / Stream / TTL"]
~~~

Client gửi GET, SET, INCR, XADD... tới một địa chỉ Redis. Mỗi key được quản lý trên cùng instance. Khi instance không phục vụ, không có node khác được tự động chỉ định thay thế trong cấu hình standalone tối giản.

### 2.2. Sentinel: bản sao và bộ giám sát

~~~mermaid
flowchart TB
    A["Ứng dụng / Sentinel-aware client"] -. "Hỏi primary hiện tại" .-> S["Nhóm Sentinel S1 / S2 / S3"]
    A --> M["Redis primary<br/>Toàn bộ keyspace"]
    M -- "Replication" --> R1["Redis replica 1"]
    M -- "Replication" --> R2["Redis replica 2"]
    S -. "Theo dõi và phối hợp failover" .-> M
    S -. "Theo dõi" .-> R1
    S -. "Theo dõi" .-> R2
~~~

Ứng dụng hỏi Sentinel để khám phá primary, rồi gửi **lệnh dữ liệu** tới Redis primary. Sentinel **không** là proxy xử lý GET/SET. Dữ liệu nằm trên primary và được sao chép sang replica. Trong quá trình failover, vai trò primary có thể chuyển sang replica khác.

### 2.3. Cluster: nhiều master sở hữu những nhóm slot

~~~mermaid
flowchart TB
    A["Ứng dụng / Cluster-aware client"] --> M1["Master A<br/>Một số hash slots"]
    A --> M2["Master B<br/>Một số hash slots"]
    A --> M3["Master C<br/>Một số hash slots"]
    M1 -- "Replication" --> R1["Replica A"]
    M2 -- "Replication" --> R2["Replica B"]
    M3 -- "Replication" --> R3["Replica C"]
    M1 <-. "Cluster bus" .-> M2
    M2 <-. "Cluster bus" .-> M3
~~~

Master A/B/C lưu **những key khác nhau** dựa trên hash slot. Mỗi replica sao chép dữ liệu của master tương ứng. Cluster-aware client học vị trí slot và định tuyến lệnh. Các node Cluster tự trao đổi trạng thái và phối hợp failover; không cần Sentinel để quản lý chính cluster đó.

## 3. So sánh kiến trúc và năng lực

| Tiêu chí | Standalone | Redis + Sentinel | Redis Cluster |
| --- | --- | --- | --- |
| Mục tiêu | Đơn giản, một instance | Tự chuyển primary khi lỗi | Phân mảnh dữ liệu và có thể tự failover |
| Keyspace | Một instance giữ toàn bộ | Một primary giữ toàn bộ; replica giữ bản sao | 16.384 hash slots được phân cho nhiều master |
| Khả năng mở rộng dung lượng dữ liệu | Phụ thuộc RAM một instance | Vẫn phụ thuộc một primary | Có thể bổ sung master và phân lại slots |
| Thông lượng ghi | Tập trung ở một primary | Tập trung ở một primary | Có thể phân tải qua nhiều master |
| Replication | Tùy chọn cấu hình | Thường dùng để có ứng viên failover | Replica theo shard/master |
| Failover tự động | Không trong bản một server | Sentinel phối hợp | Các node Cluster phối hợp |
| Client kết nối | Một endpoint | Khám phá primary qua Sentinel | Tìm node sở hữu slot và xử lý chuyển hướng |
| Giao dịch và lệnh nhiều key | Trong một instance | Trong một primary | Thường phải thuộc cùng một hash slot |
| Các logical database | Có thể dùng SELECT nếu được cấu hình | Theo Redis primary | Cluster thông thường chỉ hỗ trợ database 0 |
| Chi phí vận hành | Thấp | Trung bình | Cao hơn, có quản lý shard và resharding |
| Mất một node | Ứng dụng gián đoạn đến khi khôi phục | Có thể chuyển replica thành primary | Có thể thăng cấp replica của shard bị lỗi |
| Không mất dữ liệu khi failover | Không được bảo đảm | Không được bảo đảm | Không được bảo đảm |

**Điểm quyết định:** Sentinel giúp giữ khả năng phục vụ cho dữ liệu vẫn vừa một primary; Cluster giúp khi lượng dữ liệu hoặc tải ghi vượt giới hạn một instance. Nếu dữ liệu có nhiều thao tác nguyên tử trên các key không thể gom vào cùng slot, giới hạn của Cluster cần được đánh giá trước khi lựa chọn.

## 4. Standalone: đơn giản nhưng phụ thuộc một instance

Ví dụ Redis chạy ở máy học tập:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 SET cart:42 active EX 300
redis-cli -h 127.0.0.1 -p 6379 GET cart:42
~~~

SET với EX 300 đặt TTL 300 giây. Các lệnh được xử lý trong một instance, bao gồm đọc/ghi dữ liệu, TTL, giao dịch MULTI/EXEC và các thao tác Lua phù hợp. Persistence RDB/AOF có thể dùng để khôi phục trạng thái khi restart. Nếu máy hỏng, một RDB/AOF trên chính ổ đĩa máy đó có thể cũng không truy cập được; vì vậy cần chiến lược backup riêng theo mức độ quan trọng của dữ liệu.

Redis standalone **vẫn có thể dùng replica** mà không có Sentinel:

~~~text
Ứng dụng --> Primary P
                 |
                 +-----> Replica R
~~~

Replica nhận bản sao của P, nhưng chỉ có replication không có nghĩa R sẽ tự được bầu làm primary nếu P mất kết nối. Người vận hành cần promote và đổi địa chỉ client theo kế hoạch, hoặc thêm Sentinel để điều phối chuyển đổi.

**Trường hợp phù hợp:** local development, test, cache tái tạo được, hệ thống nhỏ hoặc môi trường đã có quy trình khôi phục chấp nhận thời gian dừng. **Hạn chế:** bộ nhớ/dung lượng ghi gắn với một primary; nếu cần sẵn sàng cao hơn, phải bổ sung hạ tầng và cách kết nối tương ứng.

## 5. Redis Sentinel: HA trên một keyspace

### 5.1. Vai trò của từng thành phần

Một nhóm Sentinel điển hình có primary M, các replica R1/R2 và ba Sentinel S1/S2/S3. Các tiến trình Sentinel giám sát primary/replica và trao đổi đánh giá trạng thái. Ứng dụng dùng **Sentinel-aware client** để tìm primary theo **master name** như mymaster. Client vẫn gửi lệnh đọc/ghi tới Redis instance, không gửi dữ liệu qua Sentinel.

Trong cấu hình thông dụng, Redis nghe ở cổng **6379**, Sentinel ở cổng **26379**. Đó là các giá trị thường dùng, không phải địa chỉ bắt buộc.

### 5.2. Cấu hình minh họa

Mỗi tiến trình Sentinel của nhóm có thể có cấu hình tương tự dưới đây, giả sử primary ban đầu là 10.0.0.10:6379:

~~~conf
port 26379
sentinel monitor mymaster 10.0.0.10 6379 2
sentinel down-after-milliseconds mymaster 5000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
~~~

| Tham số | Ý nghĩa |
| --- | --- |
| sentinel monitor mymaster ... 2 | Theo dõi primary theo tên mymaster; cần ít nhất **2 Sentinel** cùng đồng ý node bị lỗi để đạt điều kiện lỗi khách quan |
| down-after-milliseconds | Khoảng thời gian phục vụ việc phát hiện node không phản hồi (SDOWN), không phải thời gian failover chắc chắn |
| failover-timeout | Tham gia điều khiển các khoảng chờ/retry của failover, không phải SLA cố định |
| parallel-syncs | Giới hạn số replica có thể đồng bộ lại song song trong giai đoạn phù hợp |

**Quorum trong Sentinel đếm tiến trình Sentinel**, không đếm Redis replica. Cần phân biệt:

1. **Quorum để xác nhận ODOWN:** đủ Sentinel cùng cho rằng primary đã hỏng.
2. **Đa số để cho phép failover:** quá trình bầu chọn Sentinel lãnh đạo đòi hỏi sự ủy quyền của đa số Sentinel đã biết, đồng thời đáp ứng quorum.

Với ba Sentinel độc lập và quorum 2, thông thường cần ít nhất hai Sentinel liên lạc được để bầu chọn thành công. Một Sentinel còn sống đơn độc không thể tự quyết định thăng cấp replica sau khi bị tách khỏi hai Sentinel còn lại. Đặt cả ba Sentinel cùng một máy hoặc cùng một miền lỗi làm suy yếu chính mục tiêu HA.

### 5.3. Failover diễn ra theo trình tự nào?

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant S as Nhóm Sentinel
    participant M as Primary cũ M
    participant R as Replica R1
    A->>M: SET order:9 paid
    M-->>A: OK
    Note over M: M không còn liên lạc bình thường
    S->>M: Kiểm tra trạng thái
    Note over S: SDOWN, ODOWN, bầu chọn leader
    S->>R: Phối hợp thăng cấp R1
    A->>S: Hỏi primary của mymaster
    S-->>A: Địa chỉ R1
    A->>R: GET / SET tiếp theo
~~~

Các pha chính:

1. **SDOWN (subjectively down):** từng Sentinel riêng lẻ nghi ngờ primary lỗi vì không nhận phản hồi như mong đợi.
2. **ODOWN (objectively down):** các Sentinel đạt quorum để coi primary bị lỗi khách quan.
3. **Bầu chọn:** Sentinel được đa số ủy quyền sẽ đứng ra điều phối lần failover phù hợp.
4. **Chọn replica:** dựa trên điều kiện có thể thăng cấp, ưu tiên, tình trạng replication và độ mới dữ liệu.
5. **Promote và chuyển replication:** một replica trở thành primary; replica khác được yêu cầu theo primary mới. Khi primary cũ hồi phục, nó có thể trở thành replica.
6. **Client phục hồi kết nối:** tìm lại primary mới qua Sentinel; lệnh đang bay ở thời điểm cắt chuyển có thể gặp lỗi hoặc timeout.

Do phải phát hiện sự cố, hội ý, bầu chọn và kết nối lại, **failover không tức thời và có khoảng gián đoạn phục vụ**. Thời gian phụ thuộc tải, mạng, trạng thái replica và cấu hình; không lấy giá trị down-after-milliseconds làm cam kết RTO.

### 5.4. Lệnh kiểm tra Sentinel

~~~bash
# Các lệnh này gửi tới cổng Sentinel, không phải cổng Redis dữ liệu.
redis-cli -h 10.0.0.21 -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL master mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL replicas mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL sentinels mymaster
~~~

Kết quả get-master-addr-by-name là địa chỉ Redis primary theo quan sát của Sentinel đó. Sau failover, địa chỉ có thể đổi. Ứng dụng production nên dùng thư viện Sentinel-aware và biết cách reconnect, thay vì giữ cứng địa chỉ primary cũ.

Sentinel còn cần quyền và đường mạng để truy cập Redis node; ứng dụng phải truy cập được địa chỉ Redis mà Sentinel cung cấp. Cần cấu hình ACL/xác thực, TLS và cơ chế công bố địa chỉ theo phiên bản, mạng và quy định bảo mật thực tế. Sentinel có thể tự viết lại file cấu hình của nó khi topology thay đổi: phải cấp quyền ghi phù hợp và vận hành file cấu hình theo đặc điểm này.

### 5.5. Sentinel giải quyết và không giải quyết điều gì?

Sentinel giúp **tự tìm và chuyển primary** cho một keyspace, giảm phụ thuộc vào thao tác thủ công khi primary lỗi. Tuy nhiên, primary vẫn giữ toàn bộ tập key và xử lý các lệnh ghi; nếu mọi dữ liệu không vừa RAM một server, thêm replica + Sentinel không chia nhỏ keyspace để khắc phục. Đọc từ replica có thể tăng khả năng phục vụ một phần lưu lượng đọc, nhưng ứng dụng phải chấp nhận khả năng thấy dữ liệu cũ do replication lag.

## 6. Redis Cluster: phân mảnh bằng 16.384 hash slots

### 6.1. Hash slot quyết định nơi đặt key

Redis Cluster chia không gian khóa thành **16.384 slots** đánh số từ 0 đến 16383. Ở mức khái niệm:

~~~text
slot = CRC16(key hoặc hash tag hợp lệ) mod 16384
~~~

Ví dụ ba master có thể sở hữu các khoảng:

| Master | Các slot minh họa | Dữ liệu lưu trữ |
| --- | --- | --- |
| A | 0–5460 | Những key băm vào nhóm slot này |
| B | 5461–10922 | Những key băm vào nhóm slot này |
| C | 10923–16383 | Những key băm vào nhóm slot này |

Một master có thể sở hữu nhiều khoảng slot rời rạc. **Số 16.384 là số slot logic cố định**, không phải giới hạn số key và không tương ứng với số tiến trình Redis. Khi có thêm master, cần phân phối/di chuyển slot và dữ liệu phù hợp, còn gọi là resharding hoặc rebalancing.

### 6.2. Hash tags để giữ key liên quan cùng slot

~~~text
user:{42}:profile
user:{42}:cart
user:{42}:session
~~~

Ba key này dùng chung hash tag **42**, nên cùng hash slot và được quản lý trên cùng shard. Khóa **user:42:profile** và **user:42:cart** thì không có cơ chế đảm bảo cùng slot dù có tiền tố gần giống nhau.

Hash tag hữu ích khi cần thao tác nguyên tử trên một nhóm key của cùng user/order. Ngược lại, dùng cùng tag **{all}** cho mọi key của hệ thống sẽ dồn chúng vào một slot, vô hiệu hóa lợi ích phân tải. Thiết kế tag phải cân bằng giới hạn thao tác đa khóa và phân bố tải đều giữa các shard.

### 6.3. Máy khách tìm master sở hữu slot bằng cách nào?

Cluster-aware client kết nối một hoặc nhiều seed node ban đầu để khám phá topology và bảng slot. Khi gửi lệnh, client xác định slot của key và định tuyến đến node phù hợp. Nếu client gửi sai node hoặc slot vừa thay đổi, Redis có thể trả chuyển hướng:

~~~text
-MOVED 1234 10.0.0.32:7002
~~~

**MOVED** cho biết chủ sở hữu hiện tại của slot 1234 là node khác. Client cần chuyển lệnh tới địa chỉ này và cập nhật kiến thức về topology.

Trong quá trình di chuyển slot giữa các node, Redis có thể trả:

~~~text
-ASK 1234 10.0.0.33:7003
~~~

**ASK** là điều hướng tạm thời cho yêu cầu cụ thể; client gửi **ASKING** đến node đích trước khi thực hiện lệnh được chuyển hướng, không được tự coi slot đã chuyển vĩnh viễn. Thư viện Redis Cluster chuẩn xử lý các tình huống này và cập nhật topology khi cần.

~~~mermaid
flowchart LR
    A["Client tính hash slot"] --> B["Gửi lệnh tới node được ghi nhớ"]
    B --> C{"Đúng node?"}
    C -- "Đúng" --> D["Thực thi và trả kết quả"]
    C -- "MOVED" --> E["Đổi ánh xạ slot và gửi lại"]
    C -- "ASK" --> F["Gửi ASKING và lệnh tới đích tạm thời"]
    E --> D
    F --> D
~~~

### 6.4. Cluster topology và đường mạng

Các node Cluster trao đổi thông tin thành viên, slot, trạng thái lỗi và failover thông qua **cluster bus**. Ngoài cổng Redis client (ví dụ **7000**), cổng bus theo mặc định thường bằng cổng client cộng **10000** (ví dụ **17000**), trừ khi cấu hình khác. Mạng phải cho phép các node giao tiếp đúng cả cổng dữ liệu và bus.

Trong Docker, Kubernetes, NAT, hệ thống đa mạng, cần chú ý địa chỉ/cổng mà node công bố và địa chỉ client thực sự truy cập được. Truy cập thành công một seed node chưa chứng minh client sẽ gọi được tất cả node mà topology trả về. Cần tính cả ACL, TLS và chính sách mạng tương ứng.

Một Cluster có ba master mà **không có replica** có thể shard dữ liệu nhưng không có node dự phòng của shard khi master hỏng. Mô hình ví dụ thường dùng để minh họa cả sharding và HA là **ba master + ba replica**, phân bố qua các failure domain độc lập.

### 6.5. Failover và sự bao phủ slot

Redis Cluster có cơ chế phát hiện node lỗi và cho phép replica thăng cấp thành master mới khi đáp ứng điều kiện. Việc failover phụ thuộc quy trình trao đổi trạng thái và sự ủy quyền của **đa số master có quyền biểu quyết**. Khi mạng bị chia cắt hoặc không còn replica thích hợp, việc phục vụ một số slot có thể gián đoạn.

Thiết lập **cluster-require-full-coverage** ảnh hưởng cách cluster phản ứng khi slot thiếu chủ sở hữu sẵn sàng. Trong cấu hình yêu cầu đủ bao phủ, việc thiếu slot có thể khiến toàn cluster từ chối thao tác; nới chính sách có thể cho phép phục vụ những slot còn hoạt động, nhưng không mang lại khả năng đọc/ghi ở slot đã mất và cần đánh giá kỹ theo phiên bản. Redis Cluster không cam kết mọi key luôn truy cập được sau bất kỳ lỗi node nào.

## 7. Lệnh nhiều khóa, transaction và script trong Cluster

Ở standalone và Sentinel, các lệnh trên một primary nhìn thấy cùng một keyspace nên thao tác MGET/MSET trên nhiều key không có vấn đề phân chia slot. Trong Cluster, **lệnh đụng tới nhiều key phải thỏa các quy tắc cùng hash slot của Redis Cluster**; nếu không thường xuất hiện lỗi **CROSSSLOT**.

~~~bash
# redis-cli -c tự theo những chuyển hướng cluster phổ biến.
redis-cli -c -h 127.0.0.1 -p 7000 MGET user:{42}:name user:{42}:cart

# Dùng hash tag khác nhau có thể dẫn tới CROSSSLOT.
redis-cli -c -h 127.0.0.1 -p 7000 MGET user:{42}:name user:{43}:name
~~~

Để kiểm chứng hai tên khóa được đưa vào slot nào:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{42}:name
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{42}:cart
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{43}:name
~~~

Hai key có tag **42** chắc chắn có cùng slot; key có tag **43** thường thuộc slot khác, dù về mặt toán học các tag khác nhau vẫn có thể bị trùng số slot vì hàm băm có số kết quả hữu hạn.

| Kỹ thuật | Standalone / Sentinel | Redis Cluster |
| --- | --- | --- |
| GET/SET trên một key | Gửi tới primary phù hợp | Tính slot, gửi tới master sở hữu slot |
| MGET/MSET nhiều key | Có thể sử dụng trong một instance | Phải tuân thủ quy tắc cùng slot; thư viện có thể hỗ trợ tách một số thao tác thành nhiều lệnh, nhưng không có tính nguyên tử liên shard |
| MULTI/EXEC | Giao dịch được chạy tuần tự trên một primary | Các key thuộc giao dịch phải phù hợp các ràng buộc slot và cách định tuyến của client |
| Lua script / Redis Functions | Chạy nguyên tử trong phạm vi Redis instance | Không phải công cụ vượt ranh giới shard; key được thao tác phải đáp ứng ràng buộc của Cluster |
| SCAN / KEYS | Duyệt keyspace của instance | Chỉ quan sát dữ liệu node đang được truy vấn; muốn quét toàn cluster cần tiếp cận các master liên quan |
| XREAD trên nhiều Streams | Có thể đọc nhiều Stream trong cùng instance | Phải xét ràng buộc slot cho các key Stream trong một lệnh |

**Ví dụ thiết kế key cho ứng dụng Java:** nếu cần cập nhật giỏ hàng và phiên checkout của user 42 cùng một giao dịch, có thể đặt tên **cart:{42}** và **checkout:{42}**. Các user khác có tag khác để phân phối tải. Nếu dùng **cart:{all}**, **checkout:{all}** cho toàn ứng dụng, gần như mọi lệnh liên quan sẽ dồn về cùng slot, gây hot shard.

Lưu ý rằng **một lệnh duy nhất** trên một key vẫn có tính nguyên tử ở mức Redis, nhưng Redis Cluster không cung cấp giao dịch phân tán nguyên tử trên nhiều master. Nếu một nghiệp vụ cần thay đổi dữ liệu nằm trên nhiều shard, cần thay đổi cách phân vùng khóa hoặc thiết kế cơ chế phối hợp ở tầng ứng dụng.

## 8. Khi có failover, có mất dữ liệu không?

**Có thể.** Redis replication thông thường là **bất đồng bộ**. Primary có thể trả **OK** cho client trước khi replica kịp nhận/cập nhật dữ liệu. Nếu primary biến mất ở thời điểm đó, replica được chọn lên primary mới có thể thiếu những ghi cuối cùng.

~~~text
T0  Client -> Primary M: SET payment:9 completed
T1  Primary M -> Client: OK
T2  M bị lỗi trước khi Replica R nhận đủ dữ liệu
T3  R được promote
T4  Client -> R: GET payment:9
    Kết quả có thể không có giá trị vừa SET
~~~

Điều này áp dụng cho cả Sentinel và Cluster. Quorum trong hai cơ chế chủ yếu phục vụ **quyết định thay đổi topology/failover**, không biến mọi lệnh ghi thành một thao tác commit bền vững trên đa số bản sao. Trong phân hoạch mạng, primary cũ cũng có thể tạm phục vụ một nhóm client cô lập trước khi vai trò được điều chỉnh; đây là rủi ro cần hiểu khi lựa chọn tính nhất quán và xử lý retry.

| Biện pháp | Công dụng chính | Giới hạn |
| --- | --- | --- |
| **RDB snapshot** | Khôi phục dữ liệu theo ảnh chụp đã lưu | Có thể mất thay đổi sau snapshot |
| **AOF** | Ghi lại thao tác để dựng lại dữ liệu với chính sách fsync cấu hình được | Không bảo đảm mọi lần ghi trả OK đã bền vững khi chính sách fsync chưa đồng bộ xuống đĩa |
| **Replication** | Có bản sao, có ứng viên failover | Replica có thể trễ so với primary |
| **WAIT** | Chờ số replica được yêu cầu xác nhận đã xử lý đến offset replication phù hợp | Không biến Redis thành hệ nhất quán mạnh hay cam kết mọi bản sao đã fsync bền vững |
| **min-replicas-to-write / min-replicas-max-lag** | Có thể từ chối ghi khi không đủ replica đáp ứng điều kiện | Vẫn có cửa sổ mất ghi khi xảy ra sự cố |
| **Backup và diễn tập restore** | Phục hồi khi mất dữ liệu, xóa nhầm hoặc thảm họa | Không tự chuyển traffic sang máy khác |

Đọc từ replica có thể trả dữ liệu cũ do replication lag. Nếu cần **read-your-writes** cho một luồng nghiệp vụ, nên xem xét đọc lại từ primary và dùng cơ chế xác nhận phù hợp. Với giao dịch tiền, đơn hàng hoặc trạng thái nghiệp vụ không được phép mất, cần xác định rõ nguồn dữ liệu có thẩm quyền, RPO/RTO, kiểm tra lại trạng thái và thiết kế idempotency; không suy ra Redis Cluster tự đáp ứng yêu cầu nhất quán mạnh.

### So sánh RPO và RTO

- **RPO (Recovery Point Objective):** tối đa bao nhiêu dữ liệu đã ghi có thể bị mất khi xảy ra sự cố? Tùy chiến lược replication, persistence và ứng dụng.
- **RTO (Recovery Time Objective):** mất tối đa bao lâu để dịch vụ phục hồi đủ chức năng? Tùy phát hiện lỗi, bầu chọn, thời gian client kết nối lại, độ trễ mạng và cách triển khai.

Standalone phục hồi bằng restart/khôi phục thủ công có RTO phụ thuộc vận hành; Sentinel và Cluster có cơ chế failover tự động để giảm gián đoạn nhưng **không tự đảm bảo RPO = 0 hoặc RTO = 0**.

## 9. Java client: cấu hình đúng topology

Để ứng dụng Java tự định tuyến lệnh và phục hồi sau sự cố, cần chọn driver theo loại Redis đang chạy. Ví dụ sau sử dụng **Lettuce**, minh họa kết nối cơ bản; cần khai báo dependency tương thích, TLS, quyền truy cập, timeout, retry và địa chỉ thật khi triển khai.

### 9.1. Kết nối standalone

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set("app:ready", "yes");
    System.out.println(connection.sync().get("app:ready"));
} finally {
    client.shutdown();
}
~~~

Client dùng một endpoint đã biết. Khi primary biến mất, ứng dụng phải chờ endpoint đó hoạt động lại hoặc được cấu hình lại theo kế hoạch.

### 9.2. Kết nối qua Sentinel

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder
        .sentinel("sentinel-a.example", 26379, "mymaster")
        .withSentinel("sentinel-b.example", 26379)
        .withSentinel("sentinel-c.example", 26379)
        .build();

RedisClient client = RedisClient.create(uri);
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set("order:9", "new");
} finally {
    client.shutdown();
}
~~~

**mymaster** là tên nhóm được Sentinel theo dõi, không phải hostname. Nhiều Sentinel endpoint cung cấp các điểm khám phá dự phòng, **không phải ba endpoint nhận lệnh ghi song song**. Sau failover, driver cần xử lý discovery/reconnect tới primary mới.

### 9.3. Kết nối Redis Cluster

~~~java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

RedisClusterClient client =
        RedisClusterClient.create("redis://cluster-seed.example:7000");
try (StatefulRedisClusterConnection<String, String> connection = client.connect()) {
    connection.sync().set("cart:{42}", "active");
    System.out.println(connection.sync().get("cart:{42}"));
} finally {
    client.shutdown();
}
~~~

Trong production, nên cân nhắc nhiều seed node và tùy chọn topology refresh phù hợp để driver tìm lại node/slot sau thay đổi. Seed node không phải proxy chung chuyển tiếp mọi lệnh; máy Java phải truy cập được địa chỉ các node mà cluster công bố. Cần dùng client thực sự nhận biết Cluster, xử lý MOVED/ASK và lỗi slot.

### 9.4. Retry sau timeout hoặc failover

Giả sử ứng dụng gọi **INCR order:counter**, Redis đã tăng thành công nhưng kết nối đứt trước khi phản hồi về Java. Nếu client retry INCR vô điều kiện, bộ đếm có thể tăng **hai lần**. Bản thân timeout không cho biết chắc lệnh có được thực thi hay không.

Vì vậy, cần phân loại lỗi kết nối/topology và lỗi dữ liệu; đặt timeout và giới hạn retry; thiết kế các thao tác nghiệp vụ quan trọng để xử lý lặp lại an toàn; và đo reconnect, MOVED/ASK, timeout, lỗi CROSSSLOT cùng latency p95/p99. Với một thao tác SET cùng giá trị cố định, retry có thể an toàn hơn về mặt lặp lại; với INCR hoặc việc thanh toán, phải có chiến lược xác nhận và chống xử lý trùng phù hợp.

## 10. Thực hành trong môi trường lab

Các lệnh bên dưới dùng những địa chỉ ví dụ. Chỉ chạy mô phỏng sự cố hoặc thử cấu hình cluster trong môi trường có quyền quản lý, dành cho kiểm thử; lệnh tạo cluster giả định các Redis instance đã được chuẩn bị và chưa thuộc cluster nào.

### Bài A — Xem trạng thái standalone

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
~~~

Quan sát vai trò master/replica, số replica đã kết nối và trạng thái RDB/AOF. Nếu INFO replication cho thấy có replica, chưa thể kết luận Sentinel đang tồn tại: replication có thể được cấu hình độc lập.

### Bài B — Xem Sentinel nhận diện primary

Giả sử đã triển khai primary, một hoặc nhiều replica và ba Sentinel độc lập. Trên một Sentinel:

~~~bash
redis-cli -h sentinel-a.example -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL replicas mymaster
~~~

Ghi địa chỉ primary, mô phỏng ngắt primary trong lab có kiểm soát và so sánh địa chỉ trả về sau failover. Quan sát ứng dụng Java mất bao lâu để tìm và kết nối lại, những lệnh nào lỗi/timeout và dữ liệu ghi cuối cùng còn hay mất.

### Bài C — Kiểm tra cluster và hash slots

Giả sử sáu Redis instance đã được tạo với cấu hình **cluster-enabled yes**, cổng client từ 7000 đến 7005, cluster bus cho phép các node liên lạc, mỗi instance có địa chỉ/cổng, persistence path và file cluster-config riêng. Có thể thiết lập cluster lab ba master + ba replica bằng:

~~~bash
redis-cli --cluster create 127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 --cluster-replicas 1
~~~

Quan sát topology và kiểm tra slot:

~~~bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER KEYSLOT cart:{42}
redis-cli -c -p 7000 CLUSTER KEYSLOT checkout:{42}
~~~

Hai lệnh CLUSTER KEYSLOT cuối phải có cùng kết quả. Dùng **-c** để redis-cli theo chuyển hướng MOVED/ASK:

~~~bash
redis-cli -c -p 7000 SET cart:{42} active
redis-cli -c -p 7000 SET checkout:{42} pending
redis-cli -c -p 7000 MGET cart:{42} checkout:{42}
~~~

Thử thêm một lệnh nhiều key khác tag, đối chiếu số slot để giải thích trường hợp CROSSSLOT. **Không** gắn tag giống nhau cho mọi key của hệ thống chỉ để tránh lỗi; điều này dồn tải vào một shard.

## 11. Chọn mô hình theo nhu cầu

| Tình huống | Mô hình nên cân nhắc | Lý do |
| --- | --- | --- |
| Học Redis, dev/test, cache có thể dựng lại | **Standalone** | Dễ cài, ít node, dễ quan sát TTL và lệnh |
| Dữ liệu vừa một primary, cần tự chuyển khi primary lỗi | **Sentinel + replica** | HA nhưng không phải thiết kế lại keyspace để chia shard |
| Dữ liệu/thông lượng ghi vượt sức một máy | **Cluster** | Chia hash slots cho nhiều master |
| Ứng dụng sử dụng nhiều giao dịch đa khóa khó gom cùng slot | **Standalone/Sentinel** hoặc thiết kế lại ranh giới dữ liệu | Tránh giới hạn CROSSSLOT và nhu cầu giao dịch phân tán |
| Cần vừa HA vừa sharding | **Cluster có replica** | Các shard có ứng viên failover; bảo đảm topology và quorum |
| Dữ liệu tài chính đòi hỏi xác nhận bền vững, không mất ghi | **Bổ sung thiết kế lưu trữ có thẩm quyền và kiểm soát nhất quán** | Cả ba chế độ Redis đều không tự bảo đảm các yêu cầu này |

### Ví dụ lộ trình một ứng dụng

**Bước 1 — cache kết quả API:** ứng dụng Java lưu cache với TTL 120 giây, khi lỗi có thể đọc lại từ database nguồn. Standalone có thể đủ và tiết kiệm chi phí vận hành.

**Bước 2 — yêu cầu phục vụ cao hơn:** dữ liệu vẫn vừa một Redis primary nhưng gián đoạn khi máy chết không còn chấp nhận được. Bổ sung replica và Sentinel; dùng Sentinel-aware client, timeout và kiểm thử failover.

**Bước 3 — vượt ngưỡng dung lượng hoặc tải ghi:** thiết kế key theo user/order và hash tag hợp lý, chuyển sang Cluster, đổi sang cluster-aware client; kiểm tra giao dịch, script, thao tác đa khóa, topology refresh, rebalancing và failover.

Không bắt buộc mọi hệ thống phải trải qua đủ ba bước. Điều kiện về quy mô và nghiệp vụ mới quyết định mô hình phù hợp.

## 12. Những điểm cần kiểm tra trước production

1. **RPO/RTO:** mức mất dữ liệu và thời gian gián đoạn thực tế chấp nhận được là bao nhiêu? Kiểm tra bằng diễn tập.
2. **Failure domains:** primary/replica/Sentinel hoặc master/replica Cluster có thật sự ở các máy/miền lỗi độc lập?
3. **Mạng và địa chỉ công bố:** client truy cập được primary do Sentinel trả về và các node do Cluster quảng bá? Các node Cluster trao đổi được qua cluster bus?
4. **Driver Java:** có hỗ trợ topology, MOVED/ASK, reconnect, timeouts, idempotency và xử lý lỗi CROSSSLOT?
5. **Thiết kế key:** những key dùng chung transaction, Lua hoặc lệnh multi-key nằm ở slot phù hợp? Hash tag có gây nóng shard?
6. **Persistence/backup:** chính sách RDB/AOF, backup và quy trình restore đã được xác nhận?
7. **Đo đạc:** có chỉ số replication lag, trạng thái Sentinel/Cluster, slot coverage, CPU/RAM, network, persistence và độ trễ p95/p99?
8. **Thử sự cố:** đã diễn tập primary mất kết nối, replica bị lỗi, phân hoạch mạng, khôi phục node và resharding?

### Bảng sửa hiểu nhầm

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Ba máy Redis là Cluster.” | Cluster đòi hỏi cấu hình cluster mode, hash slots, giao tiếp node và client phù hợp. |
| “Sentinel phân phối các key lên nhiều server.” | Sentinel giúp failover; các replica sao chép cùng keyspace. |
| “Redis Cluster cần Sentinel để tự failover.” | Redis Cluster đã có cơ chế failover nội bộ. |
| “Quorum 2 nghĩa là chỉ cần hai Redis replica.” | Sentinel quorum đếm Sentinel xác nhận sự cố; failover còn cần đa số tham gia bầu chọn. |
| “Replication bảo đảm mọi ghi đã OK đều ở replica.” | Replication thường bất đồng bộ và có thể mất các ghi cuối khi failover. |
| “Cluster cho phép transaction xuyên mọi master.” | Ranh giới hash slot hạn chế thao tác nguyên tử nhiều key. |
| “Thêm seed node là xong phần Java.” | Cần client nhận biết Cluster, định tuyến slot và xử lý chuyển hướng/topology. |
| “Cho mọi key vào cùng {all} sẽ tối ưu Cluster.” | Tất cả key dồn vào một slot, có thể thành nút thắt CPU/RAM. |

Khi quyết định kiến trúc Redis, hãy xét ba câu hỏi: **Lệnh thực thi tại node nào? Dữ liệu của các key được đặt chung hay tách trên nhiều master? Nếu node đó hỏng thì ai phát hiện và chọn node thay thế?** Standalone có một server cho một keyspace; Sentinel bổ sung giám sát và failover cho keyspace đó; Cluster chia keyspace theo hash slots và có cơ chế failover theo từng shard. Những khác biệt này quyết định cách ứng dụng Java tổ chức key, kết nối, retry và giám sát độ trễ khi hệ thống phát triển.
