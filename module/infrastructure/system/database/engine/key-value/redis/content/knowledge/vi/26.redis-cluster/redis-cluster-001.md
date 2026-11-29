# Phân mảnh dữ liệu và mô hình hash slot

## 1. Bài toán: tại sao Redis Cluster không chia key trực tiếp theo số máy?

Trong mô hình Redis standalone, một Redis primary nắm toàn bộ key của một cơ sở dữ liệu logic. Khi số key, dung lượng RAM, băng thông mạng hoặc lượng lệnh mỗi giây vượt giới hạn một node, tăng cấu hình máy chỉ giúp được đến một mức. **Redis Cluster** giải quyết nhu cầu mở rộng ngang bằng cách **phân mảnh dữ liệu (sharding)** trên nhiều primary và dùng replica để tăng khả năng tiếp tục phục vụ khi node gặp sự cố.

Hãy tưởng tượng một hệ thống Java quản lý sản phẩm, giỏ hàng và lượt truy cập:

~~~text
product:1001  -> thông tin sản phẩm
product:1002  -> thông tin sản phẩm
cart:user42   -> giỏ hàng
cart:user43   -> giỏ hàng
views:1001    -> bộ đếm
~~~

Nếu ứng dụng tự chia theo công thức **hash(key) % 3** cho ba máy A/B/C thì khi thêm máy thứ tư, nhiều key đổi đích vì phép chia modulo thay đổi. Một hệ thống đang chạy sẽ phải di chuyển dữ liệu và phối hợp định tuyến đồng thời, rất dễ sai.

Redis Cluster đặt **một lớp trung gian ổn định** giữa key và node:

~~~text
Key -> Hàm hash xác định -> Hash slot (0..16383) -> Primary sở hữu slot
~~~

Thay vì lấy modulo số máy, Redis Cluster có **16.384 hash slot cố định**. Slot là đơn vị định tuyến và di chuyển dữ liệu, còn số primary có thể thay đổi theo thời gian. Khi thêm/bớt primary, cụm thường chỉ cần **chuyển quyền sở hữu một số slot**, không phải đổi thuật toán định tuyến tất cả key.

~~~mermaid
flowchart LR
    A["Key Redis"] --> B["CRC16(key hoặc hash tag)"]
    B --> C["Hash slot 0..16383"]
    C --> D["Bản đồ slot → primary"]
    D --> E["Primary A"]
    D --> F["Primary B"]
    D --> G["Primary C"]
    E --> H["Replica của A"]
    F --> I["Replica của B"]
    G --> J["Replica của C"]
~~~

**Hash slot không phải một Redis key, không phải một database logic và không phải một máy vật lý.** Một primary có thể sở hữu hàng nghìn slot; một slot có thể chứa nhiều key; một Redis key luôn thuộc đúng **một slot tại một thời điểm** theo thuật toán hash.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích lớp ánh xạ **key → hash slot → primary/replica** và lợi ích khi resharding.
2. Tính nguyên tắc **CRC16/XMODEM modulo 16384**, xác định key có **hash tag**.
3. Dùng **CLUSTER KEYSLOT, CLUSTER SHARDS, CLUSTER SLOTS, CLUSTER NODES** để quan sát topology.
4. Thiết kế tên key để **một nghiệp vụ nhiều key** có thể nằm cùng slot mà không gây hot slot quá mức.
5. Phân biệt **các lệnh một key phân tán** với **lệnh multi-key cần cùng slot**, MULTI/EXEC và Lua.
6. Hiểu luồng **MOVED, ASK**, slot migration, failover và tác động lên pipeline/Java client.
7. Khởi tạo một cụm Redis Cluster sáu node trong lab, kiểm tra redirect và cấu trúc slot.
8. Xác định giới hạn: **Cluster không chia một key lớn ra nhiều primary, không tự tạo transaction xuyên slot, không thay thế persistence/backup**.

## 2. Các thành phần của Redis Cluster

### 2.1. Primary, replica và slot

Redis Cluster thường có nhiều **primary** (tài liệu/đầu ra công cụ cũ đôi khi gọi là *master*). Mỗi primary quản lý một tập hash slot. **Replica** sao chép trạng thái của primary để có thể phục vụ tính sẵn sàng/failover; replica không nhận một phần slot độc lập khi đang làm replica của primary đó.

Ví dụ một cụm ba primary, mỗi primary có một replica:

| Node | Vai trò | Hash slot sở hữu (ví dụ) |
| --- | --- | --- |
| A | Primary | **0–5460** |
| B | Primary | **5461–10922** |
| C | Primary | **10923–16383** |
| A1 | Replica của A | Theo trạng thái A |
| B1 | Replica của B | Theo trạng thái B |
| C1 | Replica của C | Theo trạng thái C |

Các dải trên là **một cách chia minh họa phổ biến** khi tạo cụm mới. Redis Cluster không bắt buộc ba primary chia đúng ba khoảng đó mãi mãi; sau rebalancing, một primary có thể sở hữu nhiều đoạn slot không liên tiếp.

~~~mermaid
flowchart TB
    subgraph S["16.384 hash slot — một không gian logic"]
       A["Slots 0–5460"] 
       B["Slots 5461–10922"]
       C["Slots 10923–16383"]
    end
    A --> P1["Primary A"]
    B --> P2["Primary B"]
    C --> P3["Primary C"]
    P1 --> R1["Replica A1"]
    P2 --> R2["Replica B1"]
    P3 --> R3["Replica C1"]
~~~

Redis Cluster không tự nhân mọi key tới **tất cả primary**. Key ở slot do A sở hữu được lưu tại A và thông thường được nhân bản tới các replica của A, **không phải** sang primary B/C như dữ liệu chung.

### 2.2. Slot ID ổn định, chủ sở hữu thay đổi

Một key như **cart:{user42}:items** luôn ánh xạ đến cùng slot miễn tên key không đổi và thuật toán hash của Redis Cluster không đổi. Nếu slot đó chuyển từ A sang C trong quá trình resharding, **slot ID không đổi** nhưng **node được client định tuyến tới sẽ đổi**.

Đó là khác biệt lớn so với sharding bằng phép chia trực tiếp theo số primary:

~~~text
Trước reshard:
cart:{user42}:items -> slot 7854 -> Primary B

Sau reshard:
cart:{user42}:items -> slot 7854 -> Primary C
~~~

**7854 chỉ là số slot minh họa**, không phải kết quả tính CRC16 thực cho key trên. Muốn biết số thật, dùng **CLUSTER KEYSLOT** tại cluster lab.

### 2.3. Bản đồ slot không phải hệ DNS cho từng key

Ứng dụng không cần hỏi một node “key X ở đâu?” cho mỗi GET. Redis Cluster client có thể giữ **slot map** (bảng ánh xạ slot → node). Với mỗi lệnh:

1. Client tính slot từ **byte của tên key**.
2. Tìm primary hiện quản lý slot trong bảng topology.
3. Gửi lệnh tới đúng node/connection.
4. Khi topology thay đổi, nhận redirect hoặc chủ động refresh bảng.

Điều này giúp giảm round trip so với việc truy vấn một máy quản lý metadata trung tâm trước mọi thao tác.

### 2.4. Cluster bus và client port

Các node Redis Cluster trao đổi thông tin cấu trúc cụm, trạng thái node và failover qua **cluster bus**, tách khỏi cổng mà ứng dụng dùng gửi RESP command. Trong triển khai truyền thống, cluster bus port thường là **client port + 10000**, nhưng có thể được cấu hình tường minh.

Ví dụ node dùng client port **7000** thì cluster bus thường ở **17000**. Firewall/container networking phải cho phép cả client traffic và giao tiếp cluster bus tương ứng. Nếu mở cổng Redis client mà chặn cluster bus, các node có thể không hình thành cụm/không duy trì nhận biết trạng thái như mong muốn.

### 2.5. Cluster availability không đồng nghĩa durability tuyệt đối

Replica cho phép Cluster xử lý một số tình huống primary mất kết nối. Tuy nhiên replication thường **bất đồng bộ**, nên có thể mất những ghi chưa tới replica được promote. Redis Cluster không tự lưu bền mọi lệnh đã trả OK ra nhiều ổ đĩa chỉ vì có replica.

Vẫn phải thiết kế **RDB/AOF, backup, retry/idempotency, cơ chế đối soát** và chính sách RPO/RTO. Nếu Redis giữ dữ liệu tiền hoặc transaction quan trọng, cần đánh giá nguồn sự thật/transaction ngoài Redis thay vì coi slot replication như cam kết không mất dữ liệu.

## 3. Công thức ánh xạ key vào 16.384 hash slot

### 3.1. Thuật toán chuẩn

Redis Cluster sử dụng hàm **CRC16/XMODEM** với phép modulo **16384**:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{XMODEM}(key)\bmod 16384
\]

Vì \(16384=2^{14}\), có thể biểu diễn tương đương:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{XMODEM}(key)\mathbin{\&}0x3FFF
\]

Hàm CRC16/XMODEM dùng đa thức **0x1021** và giá trị khởi tạo **0x0000**. Đầu vào là **dãy byte của tên key**, không phải Java **String.hashCode()**, không phải CRC32 và không phải phép hash của đối tượng Java.

~~~text
Bytes UTF-8 hoặc bytes do codec gửi lên Redis
    -> CRC16/XMODEM
    -> lấy phần dư modulo 16384
    -> slot ID nguyên 0..16383
~~~

Số node cụ thể **không xuất hiện trong công thức**. Có 3 hay 30 primary cũng dùng cùng không gian slot 0..16383. Primary sở hữu slot được quyết định bởi metadata cụm, không được suy ra bằng **slot % số primary**.

### 3.2. Phép tính bằng byte, không bằng số ký tự

Tên key trong Redis thực chất là dữ liệu byte. Hai phần mềm cùng nhìn thấy chuỗi hiển thị “người-dùng” nhưng sử dụng **codec**, Unicode normalization hoặc encoding khác nhau có thể tạo các dãy byte khác nhau và do đó **key/slot khác nhau**.

Với Java:

- Thống nhất codec cho key (thường **UTF-8**) ở tất cả client.
- Đừng vô tình đưa thông tin phân shard bằng cách tính hash trên **Object.toString()** có định dạng không ổn định.
- Tránh dùng một triển khai CRC16 không tương thích (ví dụ CRC-CCITT với initial value khác) rồi tự tính slot sai.
- Chú ý serializer của Spring Data Redis/Lettuce khi làm việc với key có dấu ngoặc nhọn trong hash tag.

### 3.3. Kiểm tra trực tiếp trên Redis Cluster

~~~bash
# Chạy trên một node đã bật chế độ cluster.
redis-cli -p 7000 CLUSTER KEYSLOT "user:42"
redis-cli -p 7000 CLUSTER KEYSLOT "cart:{user42}:items"
redis-cli -p 7000 CLUSTER KEYSLOT "cart:{user42}:version"
~~~

Hai key có **{user42}** sẽ cho **cùng slot**. Key **user:42** có thể cho slot khác. Kết quả cụ thể phải đọc từ lệnh, không tự gán giá trị số khi chưa tính/đo thật.

Trên Redis standalone không bật Cluster, **CLUSTER KEYSLOT** có thể báo **ERR This instance has cluster support disabled**. Đây là dấu hiệu bạn chưa kết nối đúng môi trường lab, không chứng minh thuật toán slot bị lỗi.

### 3.4. Phân bố hash slot không bảo đảm phân bố RAM/CPU đều

CRC16 giúp phân tán **tên key** đủ đa dạng vào không gian slot, nhưng slot có thể rất khác nhau về:

- Số key đang tồn tại.
- Dung lượng value (một String 2 MB khác một counter vài byte).
- Số request/giây đến key đó.
- Chi phí lệnh: GET nhỏ khác ZRANGE lớn, Lua dài hoặc truy vấn module.
- Tỷ lệ key có TTL, hot key và lưu lượng replication.

Chia **số slot gần bằng nhau** chưa chắc chia **CPU/RAM/QPS** gần bằng nhau. Khi vận hành cần đo tải thực của từng node và từng nhóm key.

## 4. Hash tag: chủ động đặt nhiều key vào cùng slot

### 4.1. Quy tắc cặp dấu ngoặc nhọn

Redis Cluster có ngoại lệ quan trọng: nếu tên key có một **hash tag không rỗng** được bao bởi cặp **{...}** theo quy tắc parser của Redis, Redis chỉ tính CRC16 trên phần **bên trong cặp ngoặc**, không tính toàn bộ key.

~~~text
cart:{user42}:items     -> hash phần "user42"
cart:{user42}:version   -> hash phần "user42"
cart:{user43}:items     -> hash phần "user43"
~~~

Vì vậy:

\[
\operatorname{slot}(\text{cart:\{user42\}:items})
=\operatorname{slot}(\text{cart:\{user42\}:version})
\]

Hash tag hữu ích khi một thao tác Redis cần xử lý **nhiều key cùng lúc**. Đây là cơ chế thiết kế vị trí dữ liệu, không tự tạo giao dịch nguyên tử.

### 4.2. Redis chọn cặp ngoặc nào?

Quy tắc Redis dùng **dấu { đầu tiên**, sau đó tìm **dấu } đầu tiên ở bên phải**. Nếu hai dấu tạo thành nội dung **không rỗng**, nội dung này là hash tag. Nếu không có cặp hợp lệ hoặc tag rỗng, Redis hash **toàn bộ tên key**.

| Key | Phần được dùng để hash | Giải thích |
| --- | --- | --- |
| **user:42** | Toàn bộ **user:42** | Không có hash tag |
| **cart:{u42}:items** | **u42** | Tag không rỗng |
| **cart:{u42}:version** | **u42** | Cùng slot với dòng trên |
| **{u42}** | **u42** | Tên key chỉ gồm hash tag |
| **a{}b** | Toàn bộ **a{}b** | Cặp ngoặc đầu có nội dung rỗng |
| **a{u42** | Toàn bộ **a{u42** | Thiếu ngoặc đóng |
| **a{u42}x{u43}** | **u42** | Cặp đầu hợp lệ được sử dụng |
| **a{}{u42}** | Toàn bộ **a{}{u42}** | Cặp đầu rỗng; không tìm tiếp cặp sau |

Không nên đặt hash tag lồng nhau hoặc dùng chuỗi nhiều dấu ngoặc phức tạp: dễ gây hiểu sai parser và khó duy trì quy tắc định tuyến. Tên key có thể được Redis chấp nhận nhưng không còn cùng slot như người viết tưởng tượng.

### 4.3. Cùng slot nhưng không nhất thiết cùng dữ liệu

~~~text
stock:{concert42}:available
reservation:{concert42}:req901
reservation:{concert42}:req902
~~~

Ba key được co-locate trong một slot vì **concert42** giống nhau. Chúng vẫn là **ba Redis key độc lập**, có TTL/kiểu dữ liệu/giá trị khác nhau. Gọi **SET** từng key vẫn không làm ba thay đổi nguyên tử; cần dùng một lệnh đa key, **MULTI/EXEC** hoặc Lua/Function phù hợp nếu invariant của nghiệp vụ yêu cầu.

### 4.4. Hash tag không phải khóa phân quyền hay namespace bảo mật

Tag như **{tenant42}** có thể hữu ích để co-locate dữ liệu của tenant, nhưng **không kiểm soát quyền truy cập**. ACL/ứng dụng vẫn phải kiểm tra tenant và tránh người dùng yêu cầu key thuộc tenant khác. Không dựa vào việc “hai key có tag khác nhau nên không đọc được” — các key khác slot vẫn có thể được truy cập qua cluster-aware client nếu quyền cho phép.

## 5. Thiết kế key theo phạm vi nghiệp vụ: co-locate có chọn lọc

### 5.1. Bắt đầu từ những thao tác cần nguyên tử

Khi thiết kế ứng dụng, hãy liệt kê những **bất biến** phải được giữ trong một thao tác:

| Bài toán | Những key liên quan | Phạm vi tag có thể dùng |
| --- | --- | --- |
| Giảm tồn kho khi tạo một reservation | Stock + trạng thái/idempotency request | **{concert42}** hoặc **{sku42}** tùy bất biến |
| Giỏ hàng của một người dùng | Cart items + cart version | **{user42}** |
| Quota theo tổ chức | Remaining quota + request marker | **{org42}** |
| Trạng thái xử lý một đơn hàng | Order status + outbox/state liên quan | **{order901}** |
| Nhiều cache key đọc riêng lẻ | Product detail, category, price | Thường **không cần tag chung** |
| Toàn bộ mọi đơn hàng hệ thống | Mọi order + mọi request | **Không nên dồn vào {all}** |

Một cách làm thực tế:

1. Xác định **đơn vị bất biến**: user, order, SKU hay tenant?
2. Xác định các lệnh Redis cần chạy **cùng slot** trong một transaction/script.
3. Tạo tag ổn định theo đơn vị đó.
4. Đánh giá số key/QPS/bytes của **một tag** để tránh hot slot.
5. Xác định vòng đời, TTL, quyền sở hữu và tính nhất quán với database nguồn.

Đừng chọn tag theo “cho tiện” nếu không có thao tác multi-key thật sự cần co-location.

### 5.2. Tránh dùng tenant làm tag cho mọi dữ liệu nếu tenant quá lớn

Giả sử một nền tảng có tenant **mega-corp** với hàng triệu user:

~~~text
profile:{mega-corp}:user:1
profile:{mega-corp}:user:2
profile:{mega-corp}:user:3
...
profile:{mega-corp}:user:1000000
~~~

Tất cả key này ở **một slot duy nhất**, do **một primary** quản lý. Dù Redis Cluster có 30 primary, dữ liệu và QPS của tenant đó không tự chia đều. Nếu không có thao tác nguyên tử xuyên toàn tenant, đây có thể là một **hot-slot design**.

Thay thế:

~~~text
profile:{user:1}:main
profile:{user:1}:settings
profile:{user:2}:main
profile:{user:2}:settings
~~~

Các key của **một user** được co-locate, nhưng user khác có thể rơi vào slot khác. Nếu một user cụ thể cũng trở thành hot key, vẫn cần đánh giá mô hình vì co-location không thể vượt qua công suất một node.

### 5.3. Hash tag không giải quyết thao tác xuyên tenant

Một giao dịch chuyển điểm từ account A sang B thuộc hai tenant:

~~~text
balance:{tenantA}:account42
balance:{tenantB}:account91
~~~

Nếu hai key ở hai slot khác nhau, Redis Cluster không cung cấp một **MULTI/EXEC multi-key atomic** xuyên hai primary. Không nên đổi cả hai sang tag **{global}** chỉ để đáp ứng một tình huống hiếm gặp và làm nghẽn toàn hệ thống.

Các hướng thiết kế phù hợp hơn có thể là:

- Nguồn transaction có thẩm quyền ở database hỗ trợ các giao dịch liên quan.
- Giao thức chuyển tiền/điểm với request ID, trạng thái trung gian, outbox/inbox và bù trừ.
- Mô hình business-partition phù hợp nếu phần lớn giao dịch thực sự nằm trong cùng một đơn vị.

Hash tag là công cụ **đặt key gần nhau**, không phải giải pháp tổng quát cho giao dịch phân tán.

### 5.4. Chuẩn hóa tên key và tránh tag rỗng

Một schema gợi ý:

~~~text
app:environment:domain:{business-partition}:entity:id:field
~~~

Ví dụ:

~~~text
shop:prod:cart:{user42}:items
shop:prod:cart:{user42}:version
shop:prod:inventory:{sku991}:available
shop:prod:inventory:{sku991}:requests
~~~

Nguyên tắc:

- **Tên tag ổn định** và được chuẩn hóa trước khi ghi.
- **Không để tag rỗng** hoặc đến từ một trường có thể null.
- Nếu dùng composite tag như **{tenant42:user17}**, mọi producer/consumer phải dùng **cùng thứ tự và cách escape/encoding**.
- Không đưa credential, access token hoặc dữ liệu cá nhân nhạy cảm vào tên key hay tag nếu không cần.
- Không dùng ký tự **{**/**}** tự do trong phần tag do người dùng nhập mà không có quy tắc xử lý.

### 5.5. TTL vẫn áp dụng cho từng key, không áp dụng cho slot

~~~text
cart:{user42}:items    TTL 3600
cart:{user42}:version  TTL 7200
~~~

Hai key ở cùng slot **không** tự hết hạn cùng lúc. Nếu version key mất trước/sau cart state theo cách không lường trước, hệ thống có thể đọc bản không nhất quán. Phải thiết kế quy tắc TTL và xử lý key vắng mặt theo bất biến, không giả định co-location cũng đồng bộ vòng đời.

### 5.6. Không di chuyển một key sang slot khác bằng rename thông thường

Tên key quyết định slot. Trong Redis Cluster, các thao tác như **RENAME** có ràng buộc slot đối với nguồn/đích; không thể dùng đổi tên key khác slot như một “di chuyển xuyên shard” nguyên tử thông thường.

Khi ứng dụng thay đổi schema tag, đây thường là **migration dữ liệu** ở cấp ứng dụng: tạo key mới, chuyển giá trị/TTL, xử lý concurrent writers, rồi cutover có đối soát. Không đổi prefix/hash tag trong production rồi mong Redis tự phát hiện và di chuyển toàn bộ dữ liệu.

## 6. Lệnh một key và lệnh nhiều key: ranh giới quan trọng nhất

### 6.1. Một command một key được route đến primary của slot đó

Các ví dụ:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:counter:a" 0
redis-cli -c -p 7000 INCR "lab:cluster:counter:a"
redis-cli -c -p 7000 HSET "lab:cluster:user:42" name An
redis-cli -c -p 7000 SADD "lab:cluster:tags:article42" redis java
redis-cli -c -p 7000 ZADD "lab:cluster:rank:daily" 100 user42
~~~

Mỗi dòng thao tác **một key**, nên Redis Cluster client có thể tìm slot riêng và route tới chủ sở hữu. Các key trên không cần cùng slot chỉ để những lệnh một key chạy đúng.

Redis CLI **-c** bật hỗ trợ redirect cho lệnh đang thực thi. Tuy nhiên, khi ứng dụng Java dùng Redis Cluster, nên chọn **cluster-aware driver** để cập nhật topology và quản lý kết nối thay vì cài đặt socket tới một node cố định.

### 6.2. Một lệnh nhiều key thường phải cùng hash slot

Ví dụ hai key co-locate:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{u42}:name" An
redis-cli -c -p 7000 SET "lab:cluster:{u42}:city" Hue
redis-cli -c -p 7000 MGET "lab:cluster:{u42}:name" "lab:cluster:{u42}:city"
~~~

Lệnh **MGET** xử lý hai key **cùng slot**, nên hợp lệ ở server Redis Cluster.

Ngược lại:

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{u43}:city" HCM
redis-cli -c -p 7000 MGET "lab:cluster:{u42}:name" "lab:cluster:{u43}:city"
~~~

Nếu hai hash tag ánh xạ đến hai slot khác nhau (kiểm tra bằng **CLUSTER KEYSLOT**), Redis Cluster thường trả lỗi:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

**Hai tag khác nhau không phải bằng chứng tuyệt đối hai slot khác nhau**: vì có 16.384 slot, hai chuỗi khác nhau vẫn có thể va chạm modulo CRC16. Để tạo bài thử chắc chắn, hãy xác nhận hai key thực sự khác slot trước khi chạy.

### 6.3. Những lệnh thường gặp có ràng buộc multi-key

| Nhóm lệnh | Ví dụ | Ràng buộc khi nhiều key |
| --- | --- | --- |
| String multi-key | **MGET, MSET, MSETNX** | Các key tham gia phải cùng slot tại server |
| Di chuyển/đổi tên | **RENAME, RENAMENX, COPY** (khác key) | Kiểm tra ràng buộc slot của nguồn/đích |
| Set | **SUNION, SINTER, SDIFF, SUNIONSTORE** | Các key nguồn/đích cần cùng slot |
| Sorted Set | **ZUNION, ZINTER, ZUNIONSTORE** | Các key tham gia cần cùng slot |
| List/queue | **LMOVE, BLMOVE, BLPOP** với nhiều key | Các key trong một invocation cần đáp ứng slot rule |
| Stream | **XREAD / XREADGROUP** trên nhiều stream | Các stream cùng slot nếu server cần xử lý trong một command |
| Lua/Functions | **EVAL / EVALSHA / FCALL** nhiều key | Các key truy cập cần cùng slot; khai báo key đúng |
| Transaction | **MULTI/EXEC** với nhiều key | Phạm vi giao dịch hợp lệ trong cùng slot |

Một số client hiện đại có thể **tự chia** một thao tác bề ngoài giống MGET thành nhiều lệnh đơn key và tập hợp kết quả lại. Điều đó là **hành vi của thư viện**, không phải Redis server cung cấp một **snapshot nguyên tử xuyên slot**. Trước khi dựa vào API như vậy, kiểm tra chính xác phiên bản, fallback và ngữ nghĩa atomicity.

### 6.4. Hai key trên cùng một primary nhưng khác slot vẫn là khác slot

Điểm thường gây nhầm:

~~~text
Primary A sở hữu slot 300 và 301.
keyX thuộc slot 300.
keyY thuộc slot 301.
~~~

Cho dù **cùng node A đang sở hữu cả hai slot**, lệnh MGET/MULTI multi-key vẫn có thể bị **CROSSSLOT** vì Redis Cluster kiểm tra **slot**, không chỉ địa chỉ IP/node.

**Cùng node không đủ; phải cùng slot** khi ràng buộc multi-key áp dụng.

### 6.5. Các lệnh nhìn như một key có thể tạo nhiều key bên trong

Một Lua script:

~~~lua
local item = redis.call("GET", KEYS[1])
local counterKey = "views:" .. item
redis.call("INCR", counterKey)
~~~

Script trên tự xây key mới từ dữ liệu runtime; rất khó đảm bảo key được truy cập đã khai báo và cùng slot. Với Redis Cluster, hãy:

1. Xác định tất cả key cần truy cập từ phía caller.
2. Truyền chúng qua **KEYS**, không tự suy tên key để bỏ qua routing.
3. Kiểm tra slot từng key và bố trí hash tag hợp lý.
4. Nếu invariant xuyên slot, thay đổi kiến trúc thay vì hi vọng script được server chạy trên hai master.

Không dùng **ARGV** để giấu tên key rồi mong Redis Cluster cho phép multi-slot transaction.

### 6.6. Một batch pipeline nhiều lệnh một key vẫn có thể phân tán

~~~text
Pipeline:
    GET product:1  -> slot 1122 -> Primary A
    GET product:2  -> slot 9901 -> Primary B
    SET product:3  -> slot 15001 -> Primary C
~~~

Các số slot minh họa, **không phải CRC16 thực** của những key đó. Một **cluster-aware Java client** có thể route những lệnh đơn key tới từng primary và nhóm batch theo connection/node.

Nhưng pipeline không biến ba lệnh thành transaction. Nếu một node timeout, những lệnh ở node khác có thể đã thành công. Không retry toàn bộ batch chứa **INCR, XADD \*** hoặc thao tác không idempotent nếu chưa đối soát.

## 7. Transaction và Lua trong Redis Cluster

### 7.1. MULTI/EXEC thực thi trong phạm vi hợp lệ

Ví dụ một ticket reservation:

~~~text
stock:{concert42}:available
reservation:{concert42}:req901
~~~

Hai key cùng tag **{concert42}** nên cùng slot. Khi application cần thực thi một nhóm lệnh cùng lúc:

~~~text
MULTI
DECR stock:{concert42}:available
HSET reservation:{concert42}:req901 status accepted
EXEC
~~~

Đây là ví dụ về **phạm vi slot hợp lệ**, **chưa phải logic bán vé an toàn**. Một lệnh DECR luôn có thể làm tồn kho âm nếu không kiểm tra stock trước bằng WATCH hoặc Lua; MULTI/EXEC không tự cung cấp nhánh IF.

Với nghiệp vụ “chỉ giảm stock khi đủ và request chưa xử lý”, nên dùng:

- **WATCH + đọc + quyết định + MULTI/EXEC** trên đúng connection/slot, retry khi bị invalidated; hoặc
- **Lua/Redis Function** kiểm tra điều kiện + ghi marker trong một lượt Redis, với các key cùng slot.

### 7.2. WATCH không tự khóa slot

**WATCH** là optimistic locking: client giám sát Redis key, rồi EXEC abort nếu key đã thay đổi trước khi commit.

~~~text
WATCH stock:{concert42}:available
GET stock:{concert42}:available   -> 1
MULTI
DECR stock:{concert42}:available
EXEC
~~~

Nếu một client khác cập nhật key giữa WATCH và EXEC, EXEC của client đang WATCH có thể abort. Nhưng nếu stock từ đầu đã là **0**, việc không có conflict cũng không ngăn DECR xuống **-1**. Ứng dụng vẫn cần kiểm tra invariant trước MULTI.

Trong Cluster, transaction WATCH/MULTI/EXEC cần đi đúng primary và giữ trạng thái trên **cùng connection**. Không tách WATCH sang Redis connection A rồi EXEC trên connection B.

### 7.3. Một Lua script ngắn xử lý cả điều kiện lẫn cập nhật

~~~lua
-- KEYS[1] = stock:{concert42}:available
-- KEYS[2] = reservation:{concert42}:req901
-- ARGV[1] = quantity nguyên dương

local qty = tonumber(ARGV[1])
if not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply("ERR invalid quantity")
end

if redis.call("EXISTS", KEYS[2]) == 1 then
    return 2  -- request đã được xử lý
end

local stock = tonumber(redis.call("GET", KEYS[1]))
if not stock or stock < 0 or stock ~= math.floor(stock) then
    return redis.error_reply("ERR invalid stock")
end
if stock < qty then
    return 0  -- không đủ stock
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("HSET", KEYS[2], "status", "accepted")
return 1
~~~

Script có ý nghĩa khi **hai key thuộc cùng slot**. Nó minh họa an toàn logic check-and-update trước cạnh tranh từ client khác **trong điều kiện kiểu key và tài nguyên server hợp lệ**.

Lưu ý sản xuất:

- **Redis Lua không rollback các lệnh đã ghi nếu lỗi runtime xảy ra giữa script**. Cần validate kiểu key, input và tài nguyên trước khi ghi, rồi có quy trình đối soát lỗi.
- Để chống retry đúng, cần kiểm tra **request ID gắn với payload**, không chỉ EXISTS; tránh một request ID bị tái sử dụng với số lượng khác.
- Script ngắn vẫn dùng một key stock cực nóng nếu mọi request cùng concert, nên có giới hạn throughput của primary đó.
- Phải xét persistence, replication lag và failover để tránh mất marker sau khi đã xử lý; không tuyên bố exactly-once tuyệt đối từ một Lua script.

### 7.4. Khi nhiều slot thật sự cần chung invariant

Redis Cluster không cung cấp một transaction đa primary để debit ở slot A và credit ở slot B theo tính chất ACID toàn cục. Các cách thường dùng:

1. Đặt invariant tại **database có transaction phù hợp**, dùng Redis làm cache/index.
2. Dùng **operation ID + state machine**, outbox/inbox, retry có giới hạn và bù trừ.
3. Phân chia domain để đại đa số giao dịch chỉ cần một **business partition**.
4. Nếu cần mức nhất quán mạnh và chấp nhận độ trễ, lựa chọn hệ thống có **giao thức phân tán phù hợp** thay vì cố mô phỏng bằng nhiều MULTI/EXEC.

Không dùng “hai Lua scripts được gọi liên tiếp” làm bằng chứng **cả hai shard commit hoặc không shard nào commit**.

## 8. Quan sát slot map và trạng thái cụm

### 8.1. CLUSTER INFO: cụm có sẵn sàng phục vụ không?

~~~bash
redis-cli -p 7000 CLUSTER INFO
~~~

Những trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| **cluster_state** | Tình trạng tổng thể theo quan sát của node, ví dụ **ok** hoặc **fail** |
| **cluster_slots_assigned** | Số slot đã được chỉ định owner |
| **cluster_slots_ok** | Số slot đang ở trạng thái phục vụ được |
| **cluster_slots_pfail** | Số slot có node owner ở trạng thái nghi ngờ lỗi |
| **cluster_slots_fail** | Số slot có node owner bị xác nhận lỗi |
| **cluster_known_nodes** | Số node mà node hiện tại biết |
| **cluster_size** | Số primary đang phục vụ slot (không phải tổng primary + replica) |

Một cụm mới được cấu hình đầy đủ thường có **cluster_slots_assigned:16384**. Chỉ nhìn thấy 16384 slot được gán **chưa đủ** chứng minh mọi slot phục vụ bình thường: cần xem **cluster_state**, slots_ok, các node và tình hình đồng bộ replica.

Redis Cluster có các tùy chọn như **cluster-require-full-coverage** ảnh hưởng hành vi khi một số slot không khả dụng. Đừng mặc định cụm luôn phục vụ bình thường khi chỉ một phần slot bị lỗi; cần xem cấu hình, version và tình trạng thực.

### 8.2. CLUSTER SHARDS: bản đồ shard ở dạng cấu trúc

Trên phiên bản Redis có hỗ trợ:

~~~bash
redis-cli -p 7000 CLUSTER SHARDS
~~~

Lệnh trả thông tin các **shard**, khoảng slot và các node primary/replica thuộc shard, phù hợp để client nhận topology có cấu trúc. Một số driver/phiên bản vẫn sử dụng **CLUSTER SLOTS**:

~~~bash
redis-cli -p 7000 CLUSTER SLOTS
~~~

Hai lệnh là nguồn thông tin về ownership và endpoint, không phải bảng tổng hợp số lượng key đang sống trong mỗi slot. Các reply có cấu trúc và metadata phụ thuộc Redis version, RESP mode và cấu hình cluster, nên không hardcode số phần tử của mọi reply mà không xét version.

### 8.3. CLUSTER NODES: góc nhìn vận hành của node hiện tại

~~~bash
redis-cli -p 7000 CLUSTER NODES
~~~

Một dòng đầu ra có thể gồm:

~~~text
<node-id> <ip:port@bus-port> <flags> <master-id> <ping> <pong> <epoch> <link-state> <slots...>
~~~

Các trường giúp tìm:

- **node ID** ổn định theo danh tính node trong cụm.
- Địa chỉ **client port** và **cluster bus port**.
- Role/flags: **master**, **slave**, **myself**, **fail**, **pfail** tùy trạng thái.
- Replica thuộc primary nào.
- Epoch và trạng thái connection giữa node.
- Slot ranges, slot đang **migrating/importing** nếu có.

**CLUSTER NODES là góc nhìn của node được hỏi**, không phải transaction snapshot nhất quán tức thời của toàn cụm. Khi Cluster đang thay đổi, hai node có thể tạm thấy thông tin khác nhau. Tập hợp nhiều góc nhìn và trạng thái của client khi điều tra bất thường.

### 8.4. CLUSTER KEYSLOT: cách kiểm tra tag chính xác

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u42}:a"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u42}:b"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{u43}:a"
~~~

Hai dòng đầu phải có cùng slot vì đều hash phần **u42**. Dòng thứ ba có thể khác; kiểm tra thực tế thay vì suy từ tên. Đây là cách nhanh để debug **CROSSSLOT** khi Java/CLI xây tên key từ nhiều source.

### 8.5. CLUSTER COUNTKEYSINSLOT và GETKEYSINSLOT

Những lệnh phục vụ quản trị:

~~~text
CLUSTER COUNTKEYSINSLOT <slot>
CLUSTER GETKEYSINSLOT <slot> <count>
~~~

Chúng có thể được dùng để xem số key/key name trong slot trên **node đang được hỏi**, đặc biệt hữu ích trong resharding. Tuy nhiên:

- Kết quả là **góc nhìn node**, không phải một giao dịch quan sát toàn Cluster.
- Không nên quét tràn lan mọi slot của production trong giờ cao điểm để dựng thống kê ad hoc.
- Tên key có thể chứa dữ liệu nhạy cảm; cần kiểm soát quyền truy cập và log.
- Trong lúc migration, key có thể đang được chuyển giữa nguồn/đích nên cần hiểu trạng thái slot.

Nếu cần giám sát phân bố dữ liệu thường xuyên, dùng telemetry thích hợp hơn thay vì liên tục liệt kê toàn bộ key production.

### 8.6. Hiểu các lệnh kiểm tra trên primary và replica

Một số truy vấn topology có thể được thực hiện từ nhiều node Cluster, nhưng lệnh ghi thông thường phải route tới **primary sở hữu slot**. Kết quả **CLUSTER INFO/SHARDS/NODES** giúp xác định môi trường, còn **CLUSTER KEYSLOT** chỉ tính hash — tự nó không chứng minh node đang giữ value của key.

Không dùng **GET key** từ một node bất kỳ rồi coi null là “key không tồn tại trên toàn cụm”, nếu request thực ra đang bị MOVED/ASK/READONLY hoặc nhầm node/endpoint.

## 9. Resharding: chuyển slot mà không thay thuật toán hash

### 9.1. Vì sao phải di chuyển slot?

Một ứng dụng tăng trưởng từ ba primary lên bốn primary. Hash algorithm vẫn dùng 16.384 slot, nhưng có thể chuyển một phần slot từ A/B/C sang D:

~~~mermaid
flowchart LR
    subgraph BEFORE["Trước reshard"]
      A["A: 6000 slot"]
      B["B: 6000 slot"]
      C["C: 4384 slot"]
    end
    subgraph AFTER["Sau reshard"]
      A2["A: 4500 slot"]
      B2["B: 4500 slot"]
      C2["C: 4000 slot"]
      D2["D: 3384 slot"]
    end
    A --> A2
    B --> B2
    C --> C2
    A --> D2
    B --> D2
    C --> D2
~~~

Các con số chỉ minh họa tổng số slot trước/sau, không phải lịch di chuyển cụ thể. Một key **không thay slot ID**, nhưng được chuyển sang primary mới khi slot owner đổi.

### 9.2. Hai trạng thái trong lúc chuyển slot

Trong quy trình migration truyền thống, nguồn và đích có thể được đặt vào những trạng thái đặc biệt:

- **MIGRATING** ở node nguồn: slot đang chuyển dần sang đích.
- **IMPORTING** ở node đích: slot chuẩn bị nhận key từ nguồn.

Khi key ở slot được chuyển:

1. Node đích được chuẩn bị nhận key.
2. Node nguồn đánh dấu slot đang migrating.
3. Key được di chuyển từ nguồn sang đích theo quy trình được hỗ trợ.
4. Trong giai đoạn chuyển tiếp, một số request cần **ASK redirect**.
5. Khi hoàn tất, quyền sở hữu slot được cập nhật và client được thông báo bằng **MOVED**/refresh topology.

Không cần tắt toàn bộ Redis Cluster khi reshard nếu công cụ/topology được cấu hình đúng; nhưng các thao tác phân tán, latency và sự cố kết nối trong khi migration cần được quản lý.

### 9.3. Redis không di chuyển một slot bằng cách “đổi một biến duy nhất”

Slot là tập hợp có thể chứa hàng nghìn key với TTL/kiểu dữ liệu khác nhau. Quá trình thực tế phải chuyển dữ liệu và phối hợp routing/ownership. Một client có thể thấy:

~~~text
T0: Key k thuộc slot 500, primary A có k.
T1: Slot 500 chuyển từ A sang D; A đang migrating, D importing.
T2: Một số key đã chuyển sang D, một số vẫn ở A.
T3: Client GET key đã chuyển hoặc chưa chuyển có thể nhận redirect phù hợp.
T4: Migration hoàn tất; D trở thành owner mới.
~~~

Đó là lý do client Cluster cần hiểu redirect **ASK** và **MOVED**, thay vì cache mãi địa chỉ node đầu tiên và bỏ qua response server.

### 9.4. Chuyển slot không tự chia một key lớn

Nếu một Hash duy nhất **user:global-statistics** nặng vài GiB hoặc một Stream rất nóng thuộc một slot, chuyển slot chỉ **chuyển key đó sang node khác**. Redis Cluster không tự chia field Hash hay entry Stream của một key vào nhiều primary.

Muốn phân chia một cấu trúc cực lớn/cực nóng, có thể cần **nhiều key theo partition**:

~~~text
events:{p0}:stream
events:{p1}:stream
events:{p2}:stream
...
~~~

Nhưng lúc đó ứng dụng phải biết cách route event vào partition, đọc/aggregate nhiều partition và xử lý thứ tự/transaction phù hợp. Không có lệnh Redis tự động giữ thứ tự toàn cục/atomicity nhiều key nếu chúng ở nhiều slot.

### 9.5. Dùng công cụ reshard được hỗ trợ thay vì chỉnh tay

Trong lab hoặc đợt vận hành được phê duyệt:

~~~bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli --cluster reshard 127.0.0.1:7000
~~~

Tùy phiên bản Redis CLI, lệnh **reshard** hỏi số slot, node đích và nguồn; cần kiểm tra node ID, slot coverage và tải trước khi xác nhận. Không chạy trên production chỉ để trải nghiệm một bài học.

**Tránh chạy thủ công CLUSTER SETSLOT/MIGRATE từng bước trên cụm thật nếu không có runbook**. Sai thứ tự có thể làm key không truy cập được, owner map mâu thuẫn hoặc request lỗi trong thời gian dài.

### 9.6. Resharding là thao tác quản trị có chi phí

Các rủi ro:

- Thêm network traffic và disk/memory pressure do chuyển key.
- Latency spike cho key lớn trong quá trình migration.
- Tăng MOVED/ASK, retry và số lần refresh topology.
- Những lệnh multi-key liên quan slot đang migrating có thể gặp lỗi chuyển hướng hoặc trạng thái không thể xử lý đồng thời như lúc ổn định.
- Nếu node/network lỗi giữa chừng, cần runbook tiếp tục/khôi phục reshard.

Nên có **preflight capacity, baseline latency, rate limit/giờ thực hiện, rollback/cutover plan**, cùng metric để biết migration tiến triển hay bị mắc kẹt.

## 10. MOVED và ASK: hai kiểu redirect cần phân biệt

### 10.1. MOVED: chủ sở hữu slot đã thay đổi

Ví dụ client gửi lệnh tới A trong khi slot thuộc C:

~~~text
GET cart:{u42}:items
-MOVED <slot> <host>:<port>
~~~

**MOVED** cho biết client đang định tuyến sai so với ownership của slot. Client Cluster-aware nên:

1. Tìm node đích được trả về.
2. Gửi lại command nếu chính sách retry cho phép.
3. **Cập nhật/refresh slot map** để lần sau đi đúng node.
4. Giới hạn số redirect và xử lý failover/topology bất thường.

Địa chỉ và slot trong ví dụ là ký hiệu, không phải response của một cụm cụ thể.

### 10.2. ASK: chuyển hướng tạm thời khi migration đang diễn ra

Trong giai đoạn slot được chuyển từ A sang C, key cụ thể có thể đã nằm ở C dù quyền sở hữu slot vẫn trong quá trình cập nhật. Node nguồn có thể trả:

~~~text
-ASK <slot> <host>:<port>
~~~

Đối với redirect tạm thời này, Redis client thực hiện quy trình logic:

~~~text
Client gửi command tới node nguồn A
    -> nhận ASK
Client mở/dùng connection đến node đích C
    -> gửi ASKING trên cùng connection đó
    -> gửi lại command được chuyển hướng
    -> tiếp tục dùng slot map hiện hành cho các request sau
~~~

**ASKING phải gắn với đúng connection và lệnh tiếp theo** đến node importing; không gửi ASKING trên socket A rồi command trên socket B. Không tự cập nhật quyền sở hữu slot vĩnh viễn chỉ vì nhận **ASK**.

### 10.3. Bảng so sánh

| Thuộc tính | **MOVED** | **ASK** |
| --- | --- | --- |
| Bản chất | Redirect khi ownership/route hiện tại sai | Redirect **tạm thời** trong giai đoạn migration |
| Có nên refresh slot map? | **Có** | Không thay đổi ownership lâu dài chỉ do ASK |
| Có cần gửi **ASKING**? | Không phải quy trình thông thường của MOVED | **Có**, trên connection đích trước command |
| Tình huống phổ biến | Client stale topology, failover, reshard hoàn tất | Slot đang migrating/importing |
| Có bảo đảm retry ghi tự an toàn? | **Không** | **Không** |

### 10.4. Vì sao lỗi redirect không thể bị ép thành cache miss

Nếu GET trả MOVED/ASK và ứng dụng Java bắt mọi exception rồi trả null, ứng dụng có thể coi **key tồn tại** thành **key không tồn tại**. Điều này nguy hiểm cho authorization, tồn kho, idempotency marker và counter.

Khi thấy redirect:

- Dùng **RedisClusterClient/Jedis Cluster-aware API** để xử lý routing.
- Tạo metric số MOVED/ASK, tỷ lệ vượt retry budget.
- Phân biệt **key thực sự không tồn tại** với **không thể truy vấn vì topology/network**.
- Không bỏ qua response **READONLY, TRYAGAIN, CLUSTERDOWN** bằng cách trả giá trị mặc định nghiệp vụ.

### 10.5. Retry phải tính ngữ nghĩa lệnh

Một **GET** có thể được gửi lại tương đối an toàn, dù giá trị mới có thể thay đổi trong lúc retry. Với **INCR**, **LPUSH** hoặc **XADD \***, nếu client mất phản hồi sau khi server đã thực hiện nhưng trước khi quan sát thành công, retry mù có thể tạo **double processing**.

MOVED/ASK rõ ràng được server trả theo ngữ nghĩa redirect khác với **socket timeout không rõ lệnh đã chạy chưa**. Khi thư viện tự retry, phải đánh giá logic nào được coi chắc chắn không thực thi, số lần retry và cơ chế idempotency ở mức nghiệp vụ.

### 10.6. Một pipeline nhiều node có thể hoàn thành một phần

~~~text
Batch gửi:
  INCR keyA -> Primary A -> success
  SET keyB  -> Primary B -> success
  XADD keyC -> Primary C -> mất connection trước response
~~~

Không được giả định **một lỗi ở node C** khiến A/B rollback. Khi mất response của XADD dùng ID tự động, không chắc đã tạo event hay chưa. Hệ thống cần **operation ID/event ID, outbox/inbox và trạng thái unknown outcome** trước khi retry.

**Pipeline trên Cluster tối ưu network; không cung cấp transaction toàn cụm.**

## 11. Hot key, hot slot và cân bằng tải

### 11.1. Có nhiều slot không có nghĩa dữ liệu được chia đều tự động

Giả sử ba primary chia gần bằng nhau số slot:

~~~text
Primary A: 5.461 slot, 2 GiB RAM, 10.000 ops/s
Primary B: 5.462 slot, 4 GiB RAM, 25.000 ops/s
Primary C: 5.461 slot, 12 GiB RAM, 90.000 ops/s
~~~

Về slot count cụm có vẻ cân bằng; về RAM và QPS thì primary C quá nóng. Nguyên nhân có thể là một slot chứa nhiều key lớn, một số key thường xuyên được truy cập hoặc tập hợp dữ liệu phân bố lệch.

**Cần đo slot ownership, số key, memory, CPU, network, tỷ lệ read/write và latency**, không chỉ đếm slot.

### 11.2. Hot key và hot slot khác nhau

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Hot key** | Một Redis key nhận quá nhiều thao tác | **leaderboard:global** được ZADD/ZRANGE hàng chục nghìn lần/s |
| **Hot slot** | Tổng tải các key thuộc một slot quá lớn | Tất cả key có **{huge-tenant}** |
| **Hot node** | Một primary quá tải từ nhiều slot/key | Node C sở hữu quá nhiều slot chứa dữ liệu lớn |
| **Large key** | Một key có value/cấu trúc dữ liệu lớn | Hash hàng triệu field hoặc Stream không trim |
| **Skewed tag** | Dữ liệu business partition không đều | 1 tenant có 90% traffic |

Một hot node có thể được giảm tải bằng việc chuyển những slot độc lập sang primary khác. Nhưng **một hot key vẫn thuộc một slot và một primary**, nên chuyển slot của nó chỉ đưa điểm nóng sang máy khác.

### 11.3. Vì sao “chia theo tenant” có thể làm Cluster nghẽn?

~~~text
cart:{tenant-big}:user1
cart:{tenant-big}:user2
cart:{tenant-big}:user3
...
~~~

Vì hash tag là **tenant-big**, tất cả key thuộc một slot. Một số key có thể được truy cập ít nhưng tải cộng dồn rất lớn. Nếu không có transaction xuyên toàn tenant, hãy cân nhắc **tag theo user/order** để chia tải:

~~~text
cart:{tenant-big:user1}:items
cart:{tenant-big:user1}:version
cart:{tenant-big:user2}:items
cart:{tenant-big:user2}:version
~~~

Mỗi user vẫn co-locate những key cần thiết; nhiều user có khả năng phân tán trên các slot khác nhau.

### 11.4. Phân vùng key lớn phải đánh đổi ngữ nghĩa

Một Sorted Set **leaderboard:global** nhận nhiều cập nhật và truy vấn:

~~~text
leaderboard:{region-a}:day-2026-11-29
leaderboard:{region-b}:day-2026-11-29
leaderboard:{region-c}:day-2026-11-29
~~~

Chia thành nhiều key có thể phân tải, nhưng truy vấn **top 10 toàn cầu** khi đó phải tổng hợp dữ liệu từ nhiều partition, xử lý tie-break, consistency và thứ tự các update. Redis Cluster không tự gom kết quả ZRANGE của các shard thành một truy vấn nguyên tử.

Đừng tạo partition mà không thiết kế lại **read path**. Nếu dữ liệu quá lớn/hot đối với một Redis key và yêu cầu truy vấn toàn cục chặt chẽ, cần xem xét engine/kiến trúc khác.

### 11.5. Rebalancing theo slot không thay thế capacity planning

Khi muốn thêm primary:

1. Đo **used_memory, maxmemory, RSS, QPS, replication traffic, latency** trên từng node.
2. Tìm những key/tag có tải lệch (theo công cụ được phép, tránh liệt kê key nhạy cảm bừa bãi).
3. Xác định slot nào có thể được di chuyển mà không làm node đích quá tải.
4. Đánh giá network/disk trong lúc migration, đặc biệt key lớn.
5. Dùng công cụ reshard/rebalance đã được kiểm chứng.
6. Theo dõi **MOVED/ASK, cluster_state, latency p95/p99** và key correctness sau chuyển.

Không cố “chuyển nhiều slot nhất” nếu chỉ một slot nóng mới là nguyên nhân sự cố: di chuyển hàng nghìn slot không liên quan có thể tốn kém mà không giải quyết nút thắt.

### 11.6. Những cách giảm hot key

Tùy nghiệp vụ:

- **Read-heavy cache:** cache phía ứng dụng/client-side caching, replica reads có hiểu stale, CDN nếu phù hợp.
- **Counter chỉ cần tổng cuối:** sharded counters theo nhiều key rồi tổng hợp, chấp nhận chi phí đọc và tính nhất quán.
- **Dữ liệu phân vùng tự nhiên:** tách theo user, thời gian, region, SKU hoặc event partition.
- **Queue/Stream cực nóng:** nhiều Streams với routing partition, nhóm consumer phù hợp.
- **Operation nặng:** giảm khối lượng script/lệnh, cải thiện schema hoặc chuyển sang batch xử lý khác.

Không đọc replica rồi ra quyết định cấp hàng tồn kho mới mà bỏ qua đồng bộ với primary: **replica có thể stale**. Một cải tiến read throughput không được phá bất biến ghi.

## 12. Replication, failover và ranh giới nhất quán của slot

### 12.1. Replica theo primary, không sở hữu một nhóm slot khác

Trong kiến trúc A/A1, B/B1, C/C1:

~~~text
A(primary) -- replicates --> A1(replica)
B(primary) -- replicates --> B1(replica)
C(primary) -- replicates --> C1(replica)
~~~

A1 nhận các bản ghi/changes của primary A; A1 **không** phục vụ như shard khác chứa thêm một phần key của Cluster. Nếu A mất, cơ chế failover có thể promote A1 để nhận quyền sở hữu các slot trước đó do A quản lý theo điều kiện bầu chọn/cụm phù hợp.

### 12.2. Failover làm slot owner đổi mà key slot không đổi

~~~mermaid
sequenceDiagram
    participant J as Java Cluster client
    participant A as Primary A (slots S)
    participant R as Replica A1
    participant O as Cluster topology
    J->>A: SET k v
    A-->>J: OK
    A->>R: Replicate stream (bất đồng bộ)
    Note over A: Primary A mất kết nối
    O->>R: Promote A1 thành primary nếu đủ điều kiện
    J->>A: GET k theo slot map cũ
    O-->>J: MOVED / refresh topology
    J->>R: GET k theo owner mới
~~~

Hash slot của **k** không đổi. Tuy nhiên, nếu ghi SET đã được A trả OK nhưng chưa replicate tới A1 trước khi A mất, A1 có thể chưa có giá trị mới. Redis Cluster không hứa **linearizable writes xuyên mọi kịch bản failover**.

### 12.3. Redis Cluster cần quorum ở tầng điều phối, không phải quorum ghi đồng bộ

Các primary trong Redis Cluster trao đổi trạng thái và tham gia failover theo quy tắc riêng. Điều đó giúp tránh nhiều tình huống split-brain/ownership mâu thuẫn nhưng **không làm mọi lệnh ghi thông thường phải chờ majority replica fsync trước khi trả OK**.

Những cơ chế như **WAIT** (chờ replica nhận dữ liệu) và **WAITAOF** trên phiên bản hỗ trợ (chờ AOF fsync) có thể cung cấp thêm mức xác nhận, nhưng **không biến Redis Cluster thành hệ thống đồng thuận mạnh hoặc transaction ACID xuyên nhiều slot**.

Trong Cluster, các yêu cầu xác nhận liên quan đến **connection/primary xử lý ghi**, không có một lệnh WAITAOF duy nhất tự xác nhận mọi primary.

### 12.4. Replica reads và tính nhất quán

Một số client có thể được cấu hình đọc từ replica cho workload read-heavy. Khi đó:

- **Giảm tải primary** cho một số GET.
- Nhưng có thể thấy dữ liệu **cũ** do replication lag.
- Đọc từ các replica khác nhau không tạo snapshot nhất quán xuyên slot.
- Đọc sau ghi (read-your-writes) không được đảm bảo khi ghi primary rồi đọc một replica chưa theo kịp.

Với dữ liệu cache/analytics có thể chấp nhận stale, replica reads là một lựa chọn cần benchmark. Với bất biến nghiệp vụ như stock, quota, lock hay idempotency, cần sử dụng nguồn có tính nhất quán đủ mạnh thay vì suy ra quyền cấp tài nguyên từ bản sao trễ.

### 12.5. TTL và eviction vẫn là vấn đề riêng

Key có thể biến mất do **expiration**, **eviction**, ứng dụng DEL hoặc do dữ liệu chưa được replicate/persist đầy đủ. Khi GET trả nil sau failover, không mặc định đó là “key chưa từng tồn tại”.

Ví dụ một marker **idempotency:{order42}** có TTL 30 giây nhưng client retry sau 2 phút: marker đã hết hạn, dù Redis Cluster hoạt động hoàn hảo. Đây là lỗi thiết kế retention, không phải lỗi hash slot.

### 12.6. Cluster không thay thế backup

Nếu một lệnh DEL nhầm chạy trên primary, xóa key được propagate tới replica. Nếu các AOF/RDB/backup cùng nằm trong failure domain bị mất, Cluster không thể dựng lại trạng thái trước sự cố.

Cần:

- **RDB/AOF** theo mục tiêu RPO/RTO.
- Bản **backup độc lập** có retention và kiểm tra khôi phục.
- **Kế hoạch restore theo từng shard**, tránh chỉ restore một node rồi coi đã đủ toàn bộ key.
- Idempotency/outbox khi Redis phối hợp với SQL/API ngoài.
- Giám sát failover và replication lag, không chỉ cluster_state.

### 12.7. Không nhầm slot migration với replica promotion

| Sự kiện | Nguyên nhân | Thay đổi chính |
| --- | --- | --- |
| **Resharding** | Mở rộng/cân tải | Chuyển một số slot/key sang **primary khác** |
| **Replica promotion** | Failover một primary | Replica trở thành primary nhận **slot của primary cũ** |
| **Key expiration** | TTL hết | Key biến mất nhưng **slot mapping không đổi** |
| **Key rename sang tên khác** | Thay schema key | Slot có thể đổi; cần đáp ứng ràng buộc/di trú |
| **Thêm key mới** | Ứng dụng tạo key | Key được hash vào slot có sẵn, đến owner hiện tại |

Phân biệt những hoạt động này giúp điều tra đúng vấn đề thay vì luôn chạy reshard khi thấy MOVED hoặc khi một key biến mất.

## 13. Java Lettuce: định tuyến theo slot và sử dụng hash tag

### 13.1. Vì sao phải dùng RedisClusterClient?

Trong ứng dụng Java:

- **RedisClient** của Lettuce thường dùng cho Redis standalone/Sentinel-aware theo cấu hình và API tương ứng.
- **RedisClusterClient** hiểu topology Redis Cluster và có khả năng **định tuyến command theo hash slot**, làm mới cấu trúc cụm, xử lý một số redirect.

Một kết nối TCP chỉ tới node đầu tiên trong Cluster **không** tự biến driver standalone thành driver biết định tuyến 16.384 slot. Redis có thể trả MOVED, nhưng nếu ứng dụng không xử lý đúng, nhiều request sẽ thất bại hoặc đọc sai lớp cache fallback.

### 13.2. Ví dụ Java trên cụm lab

Ví dụ dùng Lettuce và Java hiện đại, giả định Cluster có seed node **127.0.0.1:7000**. Cấu hình không có password/TLS chỉ phù hợp môi trường lab. Đặt dependency **Lettuce** bằng hệ thống build của dự án theo phiên bản đã kiểm chứng; không tự thay đổi build/Gradle của module trong phạm vi bài học này.

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;
import java.util.List;

public final class ClusterSlotLettuceDemo {
    private static final String ITEMS = "lab:cluster:{user42}:items";
    private static final String VERSION = "lab:cluster:{user42}:version";
    private static final String OTHER = "lab:cluster:{user43}:items";

    private ClusterSlotLettuceDemo() {}

    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                    connection.sync();

            redis.set(ITEMS, "book-101,pen-3");
            redis.set(VERSION, "0");
            redis.set(OTHER, "notebook-1");

            // ITEMS và VERSION cùng hash tag {user42}.
            // MGET được gửi tới một slot hợp lệ.
            List<KeyValue<String, String>> values =
                    redis.mget(ITEMS, VERSION);
            for (KeyValue<String, String> value : values) {
                String decoded = value.hasValue()
                        ? value.getValue() : "<missing>";
                System.out.println(value.getKey() + " -> " + decoded);
            }

            Long newVersion = redis.incr(VERSION);
            System.out.println("New version: " + newVersion);

            // Lệnh đơn key trên OTHER vẫn được client route
            // theo hash slot của user43.
            System.out.println("Other user: " + redis.get(OTHER));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Kỳ vọng:** MGET với hai key tag **{user42}** đọc được dữ liệu vừa ghi; lệnh GET **OTHER** cũng chạy dù tag khác, vì đó là **một lệnh đơn key** được client tự route tới owner tương ứng.

Đừng sửa demo thành **MGET(ITEMS, OTHER)** rồi mặc định server thực hiện một truy vấn atomic xuyên slot. Một số client có API tổng hợp nhiều lệnh đơn key, nhưng điều đó không tương đương một MGET nguyên tử trên Redis server. Cần kiểm tra semantics theo đúng phiên bản Lettuce/driver.

### 13.3. Topology refresh sau MOVED/ASK

Với Lettuce, có thể cấu hình refresh topology định kỳ hoặc theo sự kiện. Một ví dụ cấu hình tại thời điểm khởi tạo:

~~~java
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import java.time.Duration;

public final class ClusterRefreshOptionsExample {
    public static RedisClusterClient createClient() {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .enableAllAdaptiveRefreshTriggers()
                        .build();

        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build());
        return client;
    }
}
~~~

Đây là mẫu API cho dòng Lettuce hỗ trợ các lớp/phương thức tương ứng; khi dùng phiên bản khác, kiểm tra JavaDoc hoặc API cấu hình phù hợp. **30 giây không phải số nên chọn cho mọi hệ thống**: thử các mức refresh và đo MOVED/ASK, memory, số kết nối, overhead discovery cùng tính ổn định khi failover.

Không bật tất cả adaptive triggers và refresh liên tục không giới hạn trên hàng nghìn ứng dụng mà chưa tính tải topology discovery. Nên quản lý cấu hình theo số client, tốc độ thay đổi slot map và yêu cầu latency.

### 13.4. Không nhầm retry ở driver với idempotency nghiệp vụ

Khi node trả MOVED/ASK, driver có thể tự gửi lại command theo redirect. Nhưng sau **socket timeout**, không có đảm bảo chung command đã hoặc chưa chạy. Ví dụ:

~~~text
Java gửi INCR "lab:cluster:counter"
Primary đã tăng counter, nhưng phản hồi bị mất
Java retry vì timeout
Counter có thể bị tăng lần nữa
~~~

Ngay cả RedisClusterClient cấu hình đúng cũng không tạo exactly-once semantics cho **INCR, LPUSH, XADD \*** hoặc một chuỗi lệnh nghiệp vụ qua nhiều shard.

Với thao tác quan trọng, dùng **request ID, marker + script/transaction cùng slot, đối soát** hoặc database nguồn để quản lý trạng thái retry.

### 13.5. Redis connection và transaction trong Cluster

**WATCH/MULTI/EXEC** sử dụng trạng thái **connection**. Trong Cluster, các thao tác đó còn phải đi tới **cùng primary đúng slot**. Không dùng hai service method độc lập mượn hai connection bất kỳ rồi giả định WATCH và EXEC vẫn gắn với nhau.

Một transaction cluster hợp lệ cần:

1. Các key tham gia thuộc cùng slot.
2. Các lệnh liên quan được route đến đúng primary sở hữu slot.
3. WATCH/MULTI/EXEC gắn với cùng connection hoặc API transaction của thư viện bảo đảm sự cô lập đó.
4. Xử lý abort/conflict, runtime errors và trạng thái kết quả không chắc chắn sau network timeout.

**Kết nối Cluster ở mức cao có thể tự multiplex nhiều kết nối vật lý tới các node**. Trước khi viết transaction thủ công trên một connection wrapper, cần dùng API được driver hỗ trợ rõ ràng và kiểm tra đúng phiên bản.

### 13.6. Serializers và tên key

Nếu hệ thống Java dùng **StringRedisSerializer**, tên key thường đi dưới dạng UTF-8 đúng chuỗi; nhưng nếu chuyển sang serializer khác hoặc thêm prefix ở nhiều tầng, phần **{...}** có thể thay đổi hoặc không còn nằm đúng vị trí mong đợi.

Nên xây unit/integration test với **CLUSTER KEYSLOT** cho những cặp key bắt buộc co-locate:

~~~text
expected:
    "cart:{user42}:items" và "cart:{user42}:version"
    -> cùng hash slot.

not required:
    "cart:{user42}:items" và "cart:{user43}:items"
    -> không cần cùng slot.
~~~

Không dùng **Java String.hashCode() % 16384** để tính slot; nó khác CRC16/XMODEM của Redis.

### 13.7. Java client-side caching, pipeline và replica đọc

Redis Cluster client có thể có pool, async, pipeline và tính năng đọc replica. Nhưng:

- Pipeline nhiều lệnh **một key** có thể fan-out tới nhiều primary; kết quả là nhiều future độc lập.
- Client-side cache với tracking/invalidation phải được cấu hình phù hợp **từng node/connection** và xử lý topology change; không coi cache local là snapshot toàn cụm.
- Replica read có thể stale; phải hiểu read consistency của API.
- Khi một node chậm, latency tổng hợp có thể bị chi phối bởi node đó; cần timeout/backpressure theo từng operation.

Không chia một connection có trạng thái blocking hoặc MULTI/EXEC cho các HTTP request khác mà không bảo đảm isolation.

## 14. Lab sáu node: tạo Redis Cluster và quan sát hash slot

### 14.1. Phạm vi và yêu cầu an toàn

Lab này yêu cầu **Redis server + redis-cli đã cài**, dùng **Bash/Linux/WSL** để khởi tạo sáu Redis process **chỉ lắng nghe trên 127.0.0.1**, cổng 7000–7005 (cluster bus mặc định 17000–17005).

**Không chạy trên Redis production** và không dùng các cổng/nơi lưu trữ đã được một dịch vụ khác sở hữu. Ví dụ dùng **/tmp/redis-cluster-lab** làm thư mục dữ liệu riêng trên máy lab. Không áp dụng nguyên xi trên Windows PowerShell 5.1 vì cú pháp Bash khác.

Không bật persistence trong lab để tránh lưu dữ liệu lâu dài; đây là **bài kiểm tra định tuyến/slot**, không phải diễn tập durability hoặc failover production.

### 14.2. Khởi động sáu Redis process độc lập

~~~bash
# Chạy trong Bash/Linux/WSL khi redis-server đã có trong PATH.
# Chỉ chạy một lần trên môi trường lab, kiểm tra các cổng trống trước.
ROOT="/tmp/redis-cluster-lab"

for port in 7000 7001 7002 7003 7004 7005; do
  NODE_DIR="$ROOT/node-$port"
  mkdir -p "$NODE_DIR"

  redis-server \
    --bind 127.0.0.1 \
    --port "$port" \
    --cluster-enabled yes \
    --cluster-config-file "$NODE_DIR/nodes.conf" \
    --cluster-node-timeout 5000 \
    --dir "$NODE_DIR" \
    --logfile "$NODE_DIR/redis.log" \
    --pidfile "$NODE_DIR/redis.pid" \
    --appendonly no \
    --save "" \
    --daemonize yes
done
~~~

Các thư mục **NODE_DIR** khác nhau giữ cluster config/node ID riêng; không chạy sáu node với cùng một **cluster-config-file**, vì mỗi Redis process cần trạng thái node độc lập.

Kiểm tra:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -p "$port" PING
done
~~~

Mỗi node cần trả **PONG**. Nếu không, xem log thuộc **đúng NODE_DIR**; đừng tạo tiếp các process khác cùng cổng mà không giải quyết xung đột.

### 14.3. Tạo cluster có 3 primary + 3 replica

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
~~~

Redis CLI thường hiển thị bản phân phối slot, phân vai primary/replica rồi **yêu cầu xác nhận**. Chỉ xác nhận khi đã chắc cả sáu endpoint thuộc lab của bạn và đang trống dữ liệu.

Kết quả mong đợi: **3 primary, 3 replica**, toàn bộ **16.384 slot** có owner, trạng thái Cluster sẵn sàng sau khi các node học được topology. Không suy ra node nào nhất định là primary chỉ từ số port nếu công cụ chọn vai trò theo topology của lần tạo.

### 14.4. Xem bản đồ slot và role

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
redis-cli --cluster check 127.0.0.1:7000
~~~

Những điều cần ghi nhận:

- **cluster_state:ok**.
- **cluster_slots_assigned:16384**.
- Ba primary đang sở hữu các khoảng slot; replica thuộc primary tương ứng.
- Không có slot bị gán trùng owner sau khi cụm ổn định.
- Địa chỉ advertised của các node tương thích với 127.0.0.1 trong lab local.

Nếu cluster_state chưa ok ngay sau create, đợi node trao đổi topology trong môi trường lab; nếu vẫn lỗi, xem network, cluster bus và log thay vì tự ép slot thủ công.

### 14.5. Kiểm tra CRC16 và hash tag

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:user:42"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user42}:cart"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user42}:version"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:{user43}:cart"
redis-cli -p 7000 CLUSTER KEYSLOT "lab:cluster:x{}y"
~~~

Ghi số slot của từng key vào bảng. Hai key có tag **{user42}** phải cùng slot. Key **{user43}** có thể khác, còn **x{}y** được hash toàn bộ vì tag rỗng.

Để đảm bảo bài thử CROSSSLOT không phụ thuộc tình cờ hai tag va chạm, hãy chọn **hai key đã kiểm chứng slot khác nhau**.

### 14.6. Dùng redis-cli -c quan sát redirect

~~~bash
# -c cho phép redis-cli theo redirect đến owner phù hợp.
redis-cli -c -p 7000 SET "lab:cluster:{user42}:cart" "itemA"
redis-cli -c -p 7000 SET "lab:cluster:{user42}:version" 1
redis-cli -c -p 7000 GET "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 MGET \
  "lab:cluster:{user42}:cart" \
  "lab:cluster:{user42}:version"
~~~

Nếu node 7000 không sở hữu slot đó, CLI cluster-aware có thể theo **MOVED** tới node sở hữu rồi trả kết quả. **MGET cùng tag** hợp lệ; kết quả lần lượt là **itemA** và **1**.

Để quan sát redirect thô, có thể chạy **redis-cli không có -c** trên một node không sở hữu slot, với cùng một lệnh GET. Khi đó server có thể trả MOVED thay vì tự follow.

### 14.7. Quan sát CROSSSLOT có kiểm soát

~~~bash
redis-cli -c -p 7000 SET "lab:cluster:{user43}:cart" "itemB"
redis-cli -c -p 7000 MGET \
  "lab:cluster:{user42}:cart" \
  "lab:cluster:{user43}:cart"
~~~

**Nếu hai slot khác nhau**, câu MGET sẽ báo CROSSSLOT. Đây là hành vi mong đợi, không phải Redis Cluster mất dữ liệu.

So sánh bằng hai lệnh đơn key:

~~~bash
redis-cli -c -p 7000 GET "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 GET "lab:cluster:{user43}:cart"
~~~

Cả hai GET riêng có thể thành công nhờ routing, nhưng **không tạo snapshot nguyên tử xuyên hai slot**.

### 14.8. Thử MULTI và Lua với key cùng slot

Trong **một phiên redis-cli tương tác có -c**, sử dụng hai key tag **{user42}**:

~~~bash
redis-cli -c -p 7000
~~~

Trong CLI:

~~~text
MULTI
INCR lab:cluster:{user42}:version
SET lab:cluster:{user42}:flag updated
EXEC
~~~

Nếu connection được chuyển hướng đến owner đúng slot trước khi bắt đầu MULTI và các lệnh được chấp nhận, transaction sẽ được thực hiện trên primary sở hữu tag **{user42}**. **Chỉ dùng cùng slot không bảo đảm redis-cli -c tự định tuyến trạng thái MULTI/EXEC cho mọi tình huống**: khi node CLI hiện tại chưa là owner, nên mở CLI trực tiếp tới node owner phù hợp trước khi thử transaction.

Một script Lua minh họa với hai key:

~~~bash
redis-cli -c -p 7000 EVAL \
  "redis.call('SET', KEYS[1], ARGV[1]); redis.call('INCR', KEYS[2]); return 1" \
  2 "lab:cluster:{user42}:flag" "lab:cluster:{user42}:version" \
  ready
~~~

Khi script được định tuyến đến primary sở hữu slot, hai key hợp lệ ở cùng slot. Đây chỉ là ví dụ cập nhật hai key để thấy ràng buộc slot; **một script production phải kiểm tra schema, kiểu dữ liệu và điều kiện nghiệp vụ trước khi ghi**.

### 14.9. Tìm slot owner và quan sát keys theo slot

Từ kết quả **CLUSTER KEYSLOT**, lấy slot thực của **lab:cluster:{user42}:cart**, rồi:

~~~text
CLUSTER COUNTKEYSINSLOT <slot>
CLUSTER GETKEYSINSLOT <slot> 10
~~~

Chạy trên **primary sở hữu slot đó** khi Cluster ổn định. Kết quả có thể chứa các key không thuộc bài lab nếu bạn dùng cluster chia sẻ, vì thế **lab nên là cụm hoàn toàn riêng**.

Không gõ nguyên văn ký hiệu **<slot>** trong CLI; thay bằng số slot đã lấy từ lệnh thực. Nếu hỏi nhầm node, con số key không phản ánh cả Cluster.

### 14.10. (Tùy chọn) Quan sát resharding, không bắt buộc

Chỉ khi có môi trường lab riêng, đủ backup không cần giữ và đã nắm vai trò node:

~~~bash
redis-cli --cluster reshard 127.0.0.1:7000
~~~

Công cụ sẽ yêu cầu chọn slot count/node ID nguồn/đích. Nếu chưa chắc hoặc node có dữ liệu không thuộc quyền sở hữu của bạn, **dừng tại phần quan sát**, không xác nhận migration.

Nếu đã thử reshard trên lab:

1. So sánh CLUSTER NODES/SHARDS trước và sau.
2. Gọi CLUSTER KEYSLOT cho key cũ: **slot ID không đổi**.
3. Dùng redis-cli -c GET key cũ: kết quả vẫn cần đọc được khi migration hoàn tất.
4. Theo dõi MOVED/ASK và việc cập nhật slot owner.
5. Kiểm tra cluster_state và slot coverage vẫn hợp lệ.

### 14.11. Dọn dữ liệu lab và tắt đúng sáu process

Trước khi tắt, có thể xóa riêng key lab:

~~~bash
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:cart"
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:version"
redis-cli -c -p 7000 DEL "lab:cluster:{user42}:flag"
redis-cli -c -p 7000 DEL "lab:cluster:{user43}:cart"
redis-cli -c -p 7000 DEL "lab:cluster:counter:a"
redis-cli -c -p 7000 DEL "lab:cluster:user:42"
redis-cli -c -p 7000 DEL "lab:cluster:tags:article42"
redis-cli -c -p 7000 DEL "lab:cluster:rank:daily"
~~~

Chỉ dùng **DEL cho các key lab đã biết**, không dùng FLUSHALL/FLUSHDB. Nếu muốn dừng các process do bài lab tạo, chạy khi chắc chắn sáu port là của riêng bạn:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -p "$port" SHUTDOWN NOSAVE
done
~~~

Vì các instance được cấu hình **appendonly no / save ""**, dữ liệu RAM không được lưu bền. Trong thực tế, Cluster config/node ID vẫn có thể được Redis lưu thành file phục vụ quản trị cluster. Sau khi xác nhận toàn bộ node đã tắt và không có dữ liệu cần giữ, bạn có thể tự dọn thư mục lab đã tạo theo chính sách máy; **không tự động xóa một đường dẫn có thể bị dùng chung**.

### 14.12. Những gì lab đã và chưa chứng minh

| Quan sát | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Cụm có 16.384 slot được gán | Metadata slot coverage đã đủ | Dữ liệu/RPO chắc chắn an toàn |
| Hai key cùng tag có cùng CLUSTER KEYSLOT | Cùng slot theo hàm hash | Mọi lệnh riêng giữa hai key đều atomic |
| MGET cùng tag chạy được | Lệnh multi-key hợp lệ trong slot đó | MGET mọi key trên Cluster đều dùng được |
| MGET khác slot báo CROSSSLOT | Server áp dụng ràng buộc multi-key | Redis không thể GET key ở shard khác |
| redis-cli -c theo MOVED | Redirect đơn giản hoạt động | Java driver đã xử lý mọi failover/timeout |
| Reshard xong mà key vẫn cùng slot | Hash slot ổn định qua migration | Không có latency spike trong production |
| Một primary được thay replica | Ownership slot có thể đổi khi failover | Không mất bất kỳ ghi đã ACK nào |

## 15. Vận hành và xử lý lỗi phân mảnh dữ liệu

### 15.1. Phân loại tín hiệu quan trọng

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| **CROSSSLOT** | Các key của một lệnh/transaction khác slot | CLUSTER KEYSLOT từng key, kiểm tra hash tag |
| **MOVED** | Slot owner đổi, client topology cũ | Cluster-aware routing, refresh slot map |
| **ASK** | Slot đang migrating/importing | Hỗ trợ ASKING trên connection đích, không ghi owner vĩnh viễn |
| **CLUSTERDOWN** | Cluster không phục vụ được theo cấu hình/trạng thái | CLUSTER INFO/NODES, slot coverage, lỗi primary |
| **TRYAGAIN** | Lệnh tạm chưa thực hiện được, thường có thể liên quan migration | Xem trạng thái slot/key, retry giới hạn |
| **READONLY** | Gửi lệnh ghi tới replica | Chọn primary đúng slot, cập nhật topology |
| **Timeout từ một node** | Hot shard, network, failover, lệnh nặng | p99, CPU, memory, client pool, redirect |
| **Key có trên primary cũ nhưng không thấy sau failover** | Replication lag/mất ghi hoặc đang hỏi sai endpoint | Kiểm tra primary mới, backup, request ID |
| **Hot key dù đã thêm node** | Một key không được Redis tự chia nhỏ | Thiết kế lại sharding của data structure/read path |
| **Hot slot sau khi thêm hash tag** | Quá nhiều key cùng business tag | Kiểm tra tag cardinality, QPS mỗi partition |
| **Cụm báo state fail khi thiếu slot** | Slot chưa được gán hoặc owner fail | CLUSTER INFO/SLOTS, cấu hình full coverage |
| **Java MGET có kết quả lạ** | Client scatter/gather, crossslot semantics khác mong đợi | Kiểm tra API/driver version và key slot |
| **Redis CLI nhìn khác Java** | CLI -c, serializer, topology cache khác nhau | So sánh tên key bytes/slot và routing |
| **Cụm có node nhưng replica lag** | Network hoặc primary quá tải | INFO replication/persistence, metric lag |

### 15.2. Quy trình chẩn đoán CROSSSLOT

1. Ghi lại **tên key thực sự đã được client gửi**, không chỉ tên entity ở Java.
2. Kiểm tra serializer có thêm prefix hoặc thay đổi escape/encoding không.
3. Tính slot từng key bằng **CLUSTER KEYSLOT** trên một node cluster.
4. Nếu khác slot, xác định **nghiệp vụ có thật sự cần atomic multi-key không**.
5. Nếu cần, sửa key schema/tag theo phạm vi nhỏ nhất hợp lệ và lập kế hoạch migration dữ liệu.
6. Nếu không cần, tách thành các lệnh đơn key và xử lý retry/consistency ở tầng ứng dụng.

**Không “sửa lỗi” bằng cách bỏ qua exception và trả về null.** Điều đó biến lỗi routing thành giá trị nghiệp vụ sai.

### 15.3. Quy trình chẩn đoán MOVED/ASK tăng đột biến

~~~text
MOVED/ASK tăng
    -> Có đang chạy reshard không?
    -> Có primary failover/topology refresh không?
    -> Client có biết đủ node/port và cluster bus không?
    -> Driver đã cập nhật slot map chưa?
    -> Có quá nhiều connection/pool mang topology cũ?
    -> Các retry có vượt ngưỡng và ảnh hưởng latency p99?
~~~

Khi chỉ một số client lỗi trong khi CLI -c vẫn GET được, chú ý **cấu hình seed, endpoint advertised, NAT/container port mapping, DNS, phiên bản client** và refresh policy. Redis có thể trả địa chỉ node nội bộ mà client ngoài VPC/container không thể kết nối — không phải lỗi của hàm CRC16.

### 15.4. Cluster networking và advertised address

Một Redis Cluster node quảng bá địa chỉ/cổng để client tìm các owner khác. Trong Docker/Kubernetes/VM, kết nối ban đầu tới seed có thể thành công nhưng MOVED dẫn đến **địa chỉ không thể truy cập từ client**.

Kiểm tra:

- Client thấy được **client port** của **mọi primary/replica mà policy sẽ kết nối tới**.
- Cluster nodes thấy được **cluster bus** của nhau.
- **cluster-announce-ip / cluster-announce-port / cluster-announce-bus-port** phù hợp môi trường nếu có NAT.
- Quy tắc DNS/load balancer không vô tình che giấu yêu cầu chọn đúng node owner.
- TLS/ACL và certificate names (nếu dùng) phù hợp mọi endpoint được redirect.

Một Cluster dùng seed hostname duy nhất không tự bảo đảm mọi command luôn được xử lý qua một proxy duy nhất; đây phụ thuộc topology routing hoặc proxy có hỗ trợ Redis Cluster.

### 15.5. Những metric nên có

| Nhóm | Metric/nguồn | Vì sao cần |
| --- | --- | --- |
| Slot coverage | **cluster_slots_assigned/ok/fail**, cluster_state | Cụm có phục vụ đủ slots không |
| Node role | **CLUSTER NODES/SHARDS**, INFO replication | Theo dõi owner và replica |
| Data balance | used_memory, key count/estimated bytes theo node/slot | Phát hiện lệch dung lượng |
| CPU/QPS | ops/s, CPU của mỗi primary | Phát hiện hot shard |
| Hot key | Lượng truy cập/key theo instrumentation phù hợp | Phát hiện một key quá nóng |
| Redirect | MOVED/ASK rate, TRYAGAIN, CROSSSLOT | Nhận biết topology change và lỗi schema |
| Latency | p50/p95/p99 theo node, command type | Định vị bottleneck |
| Replication | replica lag, sync/reconnect, failover count | Nhận biết risk mất ghi |
| Persistence | INFO persistence, disk IO, AOF/RDB errors | Dữ liệu có thể được phục hồi không |
| Java client | Pool wait, timeouts, in-flight, topology refresh | Phân biệt routing và áp lực app |

Không chỉ đo **latency trung bình của toàn Cluster**; một primary nóng có thể làm request thuộc một tenant bị chậm trong khi tổng trung bình vẫn đẹp.

### 15.6. Nguyên tắc về memory và số slot

Một slot không có một phần RAM cố định được cấp sẵn. Các key thuộc slot nằm trong dữ liệu của primary owner. Redis không lập một process/thread riêng cho từng slot; slot là cơ chế **định tuyến và chuyển dữ liệu**.

Do đó:

- **16.384 slot không có nghĩa tối đa 16.384 key.**
- **Một slot không giới hạn đúng một key.**
- **Một node không bắt buộc sở hữu dải slot liên tiếp.**
- **Chia gần đều slot không tự cân bằng used_memory hoặc QPS.**
- **16.384 slot không làm một key đơn lẻ trải trên 16.384 shard.**

### 15.7. Kiểm tra tính nhất quán khi thay đổi key schema

Khi chuyển một schema từ:

~~~text
cart:{tenant42}:user17
~~~

sang:

~~~text
cart:{tenant42:user17}:items
~~~

đừng chỉ sửa code mới rồi bỏ key cũ. Hai tên có thể thuộc hai slot khác nhau, và dữ liệu cũ không tự chuyển. Nên có kế hoạch:

1. Chụp baseline/sao lưu theo chính sách.
2. Xác định mapping cũ → mới, TTL và owner.
3. Chuyển dữ liệu theo từng partition với request ID/cơ chế chống trùng nếu có concurrent writers.
4. Cutover reader và writer theo một giao thức có khả năng rollback/đối soát.
5. Giám sát cache miss, duplicate writes và số key di trú còn lại.
6. Chỉ xóa key cũ sau khi đủ bằng chứng không còn người dùng và dữ liệu đúng.

Một thay đổi tag là **thay đổi partitioning contract**. Nó có thể ảnh hưởng toàn bộ pipeline, transaction, tính mới của cache và cách khôi phục dữ liệu.

## 16. Checklist thiết kế, câu hỏi tự kiểm tra và bài tập

### 16.1. Ma trận lựa chọn mô hình sharding

| Nhu cầu | Chiến lược thường phù hợp | Điểm cần kiểm chứng |
| --- | --- | --- |
| Nhiều cache key sản phẩm, truy cập độc lập | Hash tự nhiên theo **toàn bộ key**, không ép tag chung | Phân bố QPS/RAM qua primary |
| Giỏ hàng gồm items/version cần cập nhật cùng nhau | **Hash tag theo user** | Các key cùng slot, TTL phù hợp |
| Tồn kho và request marker cùng invariant | **Hash tag theo SKU/partition nghiệp vụ** | Hot SKU, idempotency và tính bền |
| Một tenant rất lớn, nhiều user độc lập | **Tag theo user hoặc nhóm nhỏ**, không gom cả tenant | Số lượng hot slot và thao tác xuyên user |
| Global leaderboard cực nóng | Đánh giá partition + query aggregation hoặc engine khác | Không có top-N toàn cục atomic tự động |
| Transaction xuyên hai shard | Database có transaction, saga/outbox/bù trừ | Không dựa vào MULTI/EXEC trên hai primary |
| Scale out bằng thêm primary | **Reshard/rebalance slot** | Slot/key migration, MOVED/ASK, latency |
| Cần đọc nhiều, chấp nhận stale | Replica reads/cache phía ứng dụng | Replication lag/read consistency |
| Ghi có thể retry sau timeout | Idempotency key + nguyên tử ở phạm vi thích hợp | Không double INCR/XADD |
| Cần phục hồi sau lỗi disk/logic | RDB/AOF + backup độc lập + diễn tập | Cluster replica không phải backup |

### 16.2. Checklist trước production

| Câu hỏi | Bằng chứng nên có |
| --- | --- |
| Các key có tên và serializer ổn định không? | Test tính slot giữa Java và Redis CLI |
| Có hiểu rõ **16.384 slot** không? | CLUSTER INFO/SHARDS/NODES và bản đồ owner |
| Cặp key nào phải cùng slot? | Danh sách invariant/multi-key command/script |
| Hash tag có rỗng/lồng nhau không? | Unit test edge cases **{}**, thiếu ngoặc, nhiều cặp |
| Một tag có thể rất nóng không? | QPS/bytes/key count theo business partition |
| Cluster client có route đúng không? | RedisClusterClient/Jedis Cluster, MOVED/ASK test |
| Lệnh multi-key được phép không? | CLUSTER KEYSLOT và thử cùng/khác slot |
| Transaction có dùng đúng connection không? | WATCH/MULTI/EXEC trên một primary đúng slot |
| Đang dùng Lua/Functions nhiều key? | KEYS được khai báo, không truy cập cross-slot ẩn |
| Pipeline nhiều node có xử lý partial failure? | Future/operation ID riêng từng command |
| Replica reads có được phép stale? | Hợp đồng consistency rõ ràng |
| Failover có thể mất ghi mới nhất? | RPO, replication lag, idempotency/đối soát |
| Có đủ slot coverage và replica? | cluster_state, slots_ok, node health |
| Cluster bus và advertised ports đúng? | Connectivity/ACL/TLS/DNS từ từng client |
| Reshard có runbook? | Kiểm tra trước/sau, theo dõi migration và rollback |
| Hot key/slot được quan sát? | CPU/RAM/QPS p99 theo node/partition |
| Có persistence/backup đúng scope? | Backup/restore drill theo từng shard |
| Có kế hoạch migrate schema key không? | Mapping cũ/mới, dual-write/cutover/TTL/đối soát |

### 16.3. Các ngộ nhận phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis Cluster hash key trực tiếp theo số primary.” | Hash vào **16.384 slot**, rồi tra primary owner của slot. |
| “Một slot chứa đúng một key.” | Một slot có thể chứa rất nhiều key. |
| “Thêm primary làm tất cả key đổi slot.” | Slot ID của key không đổi, **owner của slot** có thể đổi. |
| “CRC16 giống Java String.hashCode().” | Redis dùng CRC16/XMODEM trên bytes; Java hashCode khác. |
| “Hai key trên cùng node thì MGET luôn hợp lệ.” | Server kiểm tra **cùng slot**, không chỉ cùng node. |
| “Hai key khác hash tag chắc chắn khác slot.” | Có thể va chạm modulo 16384; kiểm tra slot thực. |
| “Tag rỗng {} vẫn dùng phần sau.” | Nếu cặp đầu có tag rỗng, Redis hash toàn bộ key. |
| “Mọi key của một tenant phải cùng tag.” | Dồn tenant lớn vào một slot dễ gây hot slot. |
| “Hash tag tạo giao dịch.” | Tag chỉ co-locate key; atomicity từ command/transaction/script. |
| “Một Redis key lớn được chia qua mọi shard.” | Một key thuộc **một slot** và một owner primary. |
| “MOVED và ASK đều là thay owner lâu dài.” | MOVED cập nhật route, ASK là redirect tạm khi migration. |
| “Cluster-aware GET là một read snapshot toàn cụm.” | Mỗi lệnh đọc có thời điểm/route riêng; replica có thể stale. |
| “Pipeline giúp MGET đa slot thành transaction.” | Pipeline không làm các lệnh khác slot nguyên tử. |
| “Redis Cluster có thể SELECT 1 như standalone.” | Redis Cluster chỉ sử dụng **database 0**; nên dùng prefix/key schema. |
| “Replica đã tồn tại thì mọi ghi ACK chắc chắn không mất.” | Replication thường bất đồng bộ, failover có thể mất ghi. |
| “Replica là backup.” | Xóa nhầm/corruption có thể lan sang replica; cần backup riêng. |
| “Đổi tag trong code là đã chuyển key.” | Đổi tag có thể đổi slot và cần migration dữ liệu. |
| “CROSSSLOT có nghĩa mất key.” | Đây là lỗi phạm vi lệnh, không kết luận dữ liệu biến mất. |

### 16.4. Câu hỏi tự kiểm tra

1. Vì sao Redis Cluster không dùng công thức **hash(key) % số primary**?
2. Redis Cluster có bao nhiêu hash slot? Dải slot ID là gì?
3. Một key có thể thuộc hai slot cùng lúc không?
4. Một primary có nhất thiết sở hữu một dải slot liên tiếp không?
5. CRC16/XMODEM khác Java String.hashCode() ở đâu?
6. Với key **cart:{u42}:items** và **cart:{u42}:version**, Redis hash phần nào?
7. Key **x{}{u42}** được hash trên phần nào, vì sao?
8. Hai key khác tag có chắc chắn khác slot không?
9. Muốn kiểm tra chính xác slot của key thì dùng lệnh gì?
10. Vì sao một lệnh MGET nhiều key khác slot có thể CROSSSLOT, dù tất cả key thuộc cùng một node?
11. Dùng **redis-cli -c** giúp việc gì? Nó có tạo atomicity xuyên slot không?
12. Transaction Lua có thể truy cập hai primary cùng lúc để giữ một invariant không?
13. Tại sao dùng tag **{all}** cho hàng triệu key thường là ý tưởng kém?
14. Thêm primary và resharding có làm slot ID của key cũ thay đổi không?
15. Khi nào client nhận **ASK** và cần làm gì trước command được redirect?
16. Khác biệt của **MOVED** so với **ASK** trong việc refresh topology?
17. Vì sao một key rất nóng vẫn có thể làm nghẽn một primary dù Cluster có nhiều node?
18. Replica được promote có chắc chắn giữ toàn bộ ghi primary cũ đã ACK không?
19. Vì sao GET từ replica có thể stale sau SET ở primary?
20. Sau khi đổi key từ **user:{tenant}:42** thành **user:{tenant:42}:main**, cần làm những gì ngoài thay code?
21. Trong Java Lettuce, dùng client nào cho Cluster? Vì sao RedisClient standalone chưa đủ?
22. Khi pipeline có ghi vào ba node, một node timeout thì có thể retry tất cả không?
23. Redis Cluster có dùng database 1 và SELECT như standalone không?
24. Hash slot có tự xác định quyền truy cập tenant không?
25. Khi thấy CLUSTERDOWN, bạn kiểm tra gì trước khi nghĩ đến việc đổi key schema?

### 16.5. Gợi ý trả lời

1. Vì số primary thay đổi sẽ làm nhiều key đổi đích; Redis dùng lớp slot trung gian.
2. **16.384 slot**, ID từ **0 đến 16383**.
3. **Không**, một key cụ thể ánh xạ vào một slot theo tên key.
4. **Không**, owner có thể giữ nhiều đoạn slot.
5. Redis dùng CRC16/XMODEM trên byte tên key/tag rồi modulo 16384.
6. Chỉ **u42**.
7. Hash toàn bộ tên key vì cặp ngoặc đầu rỗng.
8. Không; các giá trị CRC16 modulo có thể trùng.
9. **CLUSTER KEYSLOT key**.
10. Redis Cluster kiểm tra cùng slot, không chỉ cùng physical owner.
11. Theo redirect; không tạo transaction toàn Cluster.
12. Không; multi-key script cần cùng slot hợp lệ.
13. Dồn tải và dung lượng vào một slot/một primary.
14. Slot ID không đổi; slot owner có thể đổi.
15. Khi migration tạm thời; gửi **ASKING** trên connection tới node đích rồi gửi command.
16. MOVED báo route/owner mới, thường refresh slot map; ASK không đổi owner lâu dài.
17. Một key không được Redis chia field/value tự động qua nhiều primary.
18. Không, vì replication bất đồng bộ và failover có thể chọn replica chưa theo kịp.
19. Replica chưa nhận/áp dụng bản ghi mới.
20. Di trú dữ liệu/TTL, quản lý writer/readers, cutover, đối soát và rollback.
21. **RedisClusterClient**; nó route và quản lý topology theo slot.
22. Không retry mù các lệnh không idempotent; cần operation ID và xác minh trạng thái từng lệnh.
23. Không; Cluster chỉ dùng **DB 0**, dùng namespace trong tên key.
24. Không, quyền truy cập phải được kiểm soát bằng ACL và ứng dụng.
25. Kiểm tra slot coverage, owner, node health, cluster bus/network và failover.

### 16.6. Tự triển khai hàm tính slot trong Java để hiểu thuật toán

Ví dụ dưới đây chỉ dành cho **tên key được mã hóa UTF-8**, bao gồm hash tag. Nó giúp minh họa CRC16/XMODEM chứ không thay thế routing tích hợp của Lettuce:

~~~java
import java.nio.charset.StandardCharsets;

public final class RedisHashSlot {
    private RedisHashSlot() {}

    public static int slot(String key) {
        int open = key.indexOf('{');
        if (open >= 0) {
            int close = key.indexOf('}', open + 1);
            if (close > open + 1) {
                key = key.substring(open + 1, close);
            }
        }

        byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM: init 0x0000, poly 0x1021.
        for (byte data : bytes) {
            crc ^= (data & 0xFF) << 8;
            for (int bit = 0; bit < 8; bit++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF;
                } else {
                    crc = (crc << 1) & 0xFFFF;
                }
            }
        }
        return crc & 0x3FFF; // CRC16 modulo 16384.
    }

    public static void main(String[] args) {
        String a = "cart:{user42}:items";
        String b = "cart:{user42}:version";
        String c = "cart:{user43}:items";
        System.out.println(slot(a));
        System.out.println(slot(b)); // Giống slot(a).
        System.out.println(slot(c)); // Có thể khác.
    }
}
~~~

**Đối chiếu kết quả với CLUSTER KEYSLOT trên cùng các key.** Nếu dùng serializer key phi UTF-8 hoặc xử lý Unicode khác, kết quả có thể khác vì Redis hash theo **bytes thực được gửi**. Trong production, nên tin dùng cơ chế routing/hash slot đã được Redis client kiểm chứng thay vì duy trì một bản tự viết song song.

### 16.7. Bài tập thiết kế kiến trúc

Thiết kế Redis Cluster cho một nền tảng thương mại điện tử với:

~~~text
2 triệu user có giỏ hàng (String/Hash)
200.000 SKU có stock (String)
10.000 request đặt hàng/giây
Một số SKU được mua rất nhiều trong flash sale
Cache sản phẩm có thể dựng lại từ SQL
Giao dịch thanh toán/đơn hàng có nguồn chính xác ở PostgreSQL
~~~

Hãy trình bày:

1. Key schema và hash tag cho **cart items + cart version**.
2. Key schema cho **stock + idempotency marker** theo SKU hoặc reservation.
3. Phân tích vì sao không nên gắn mọi key vào **{shop}**.
4. Các lệnh một key có thể phân tán và các thao tác nhiều key cần cùng slot.
5. Cách xử lý **flash-sale hot SKU** khi một slot cực nóng.
6. Quy trình **reshard** khi thêm một primary: quan sát slot owner, MOVED/ASK và post-check.
7. Phương án Java Lettuce routing, timeout, retry sau partial pipeline failure.
8. Biện pháp khi Redis failover: replication lag, idempotency, outbox/SQL, backup/DR.
9. Metrics để phát hiện **hot node**, **hot key**, **replica lag** và **CROSSSLOT**.

Điều kiện đánh giá quan trọng: giải pháp phải giữ đúng **tồn kho không âm, không xử lý cùng request ID hai lần và không coi cache Redis là nguồn transaction tài chính**. Việc mọi command Redis chạy thành công trong một bài lab không đủ chứng minh những bất biến này dưới lỗi network/failover.

**Kết luận:** Redis Cluster phân mảnh dữ liệu theo mô hình **key → CRC16/XMODEM (hoặc phần hash tag) → một trong 16.384 hash slot → primary sở hữu slot**. Cơ chế này cho phép mở rộng ngang và di chuyển slot khi tái cân bằng mà không đổi slot ID của key. **Hash tag** giúp những key cần giao dịch đa key nằm cùng slot, nhưng dùng quá rộng sẽ tạo hot slot; **MOVED/ASK** hỗ trợ client theo kịp topology trong resharding, nhưng không tạo atomicity xuyên shard. Khi xây ứng dụng Java, hãy dùng client Cluster-aware, kiểm tra slot thật, đo lệch tải/hot key, xử lý retry/idempotency và tách replication/failover khỏi yêu cầu durability/backup.
