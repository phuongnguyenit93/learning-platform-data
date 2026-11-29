# Thông báo keyspace, keyevent và cấu hình sự kiện trong Redis

Redis hỗ trợ **keyspace notifications** để ứng dụng nhận tín hiệu khi dữ liệu được thay đổi: key được SET hoặc DEL, một Hash được HSET, một Stream được XADD, key hết hạn TTL hoặc bị loại khỏi bộ nhớ vì chính sách eviction. Các thông báo này được truyền qua **Redis Pub/Sub**, nên subscriber có thể theo dõi mà không cần liên tục kiểm tra toàn bộ keyspace bằng KEYS hoặc SCAN.

Hai dạng thông báo thường gặp là **keyspace** (theo dõi một key và nhận tên hành động) và **keyevent** (theo dõi một loại hành động và nhận tên key). Redis chỉ phát các sự kiện được bật qua cấu hình **notify-keyspace-events**. Nếu hiểu sai cú pháp cấu hình hoặc nhầm thời điểm TTL hết hạn với thời điểm Redis xóa key, chương trình Java có thể bỏ lỡ sự kiện hoặc xử lý sai.

Bài thuộc chương **Pub/Sub và thông báo** của module Redis. Nội dung kết nối với TTL, eviction, thiết kế khóa, Redis Cluster, Java/Spring Data Redis/Lettuce và vận hành; mục tiêu là sử dụng keyspace notifications đúng chỗ, đồng thời biết khi nào phải chuyển sang **Redis Streams hoặc một cơ chế lưu công việc bền vững**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích điểm khác biệt giữa **keyspace notification** và **keyevent notification**.
2. Đọc đúng channel **__keyspace@0__:mykey** và **__keyevent@0__:expired**.
3. Cấu hình **notify-keyspace-events** với cờ **K**, **E**, nhóm loại dữ liệu và sự kiện **g/x/e**.
4. Thực hiện lab bằng **CONFIG GET/SET**, **SUBSCRIBE/PSUBSCRIBE** và các lệnh thay đổi dữ liệu.
5. Phân biệt **expire** (đặt thời hạn), **expired** (key thực sự bị xóa do hết hạn), **del** (key bị xóa) và **evicted** (bị thu hồi vì bộ nhớ).
6. Hiểu vì sao Redis không bảo đảm phát **expired** chính xác tại thời điểm TTL bằng 0.
7. Giải thích rủi ro **mất thông báo khi subscriber offline**, không có ACK hoặc replay.
8. Áp dụng thông báo như một **tín hiệu invalidation** có thể đối soát, không phải chứng từ nghiệp vụ.
9. Thiết lập subscriber riêng cho ứng dụng Java và không chạy thao tác chậm ngay trong callback.
10. Triển khai quan sát đúng trên Redis Cluster, Sentinel và môi trường đa tenant.

## 2. Keyspace notifications dùng Pub/Sub như thế nào?

Redis phát thông báo theo cơ chế Pub/Sub nội bộ, tương đương việc có message trên những channel đặc biệt khi dữ liệu thay đổi.

~~~mermaid
flowchart LR
    A["Ứng dụng ghi SET/DEL/EXPIRE"] --> B["Redis thay đổi dữ liệu"]
    B --> C{"notify-keyspace-events"}
    C -->|"K enabled"| D["__keyspace@db__:key"]
    C -->|"E enabled"| E["__keyevent@db__:event"]
    D --> F["Subscriber theo key"]
    E --> G["Subscriber theo loại sự kiện"]
~~~

Ví dụ ở **Redis logical database 0**, một thao tác:

~~~redis
DEL lab:notify:profile:42
~~~

nếu thực sự xóa được key, có thể sinh hai notification tương ứng khi bật đúng cờ:

~~~text
Channel: __keyspace@0__:lab:notify:profile:42
Payload: del

Channel: __keyevent@0__:del
Payload: lab:notify:profile:42
~~~

**Chỉ có những channel thuộc loại K/E đã bật mới được phát.** Ví dụ bật E mà không bật K thì không nhận được bản keyspace tương ứng.

Một thay đổi dữ liệu không bắt buộc lúc nào cũng tạo notification: phụ thuộc việc command thực sự sửa key, loại sự kiện được cấu hình và hành vi của phiên bản Redis.

## 3. So sánh keyspace và keyevent

| Tiêu chí | **Keyspace** | **Keyevent** |
| --- | --- | --- |
| Dạng channel | **__keyspace@<db>__:<key>** | **__keyevent@<db>__:<event>** |
| Payload | Tên sự kiện, chẳng hạn **set** | Tên key, chẳng hạn **lab:notify:user:1** |
| Cấu hình bắt buộc | Có **K** và loại sự kiện tương ứng | Có **E** và loại sự kiện tương ứng |
| Câu hỏi phù hợp | Key này đang xảy ra những thao tác nào? | Những key nào vừa xảy ra sự kiện này? |
| Ví dụ subscribe | Theo dõi một key hoặc prefix key | Theo dõi mọi key bị expired trong một DB |
| Phân tích tại subscriber | Event lấy từ payload | Event thường lấy từ channel |

### 3.1. Theo dõi một key cụ thể

~~~bash
redis-cli SUBSCRIBE '__keyspace@0__:lab:notify:user:1'
~~~

Khi key này nhận một thay đổi được bật, subscriber nhận tên sự kiện tương ứng như **set**, **del** hoặc **expire**.

### 3.2. Theo dõi một loại sự kiện

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Subscriber nhận tên của những key bị Redis xóa do hết hạn ở **DB 0** khi bật **E** và **x**.

### 3.3. Theo dõi nhiều key bằng pattern

~~~bash
redis-cli PSUBSCRIBE '__keyspace@0__:lab:notify:user:*'
~~~

Pattern dùng cơ chế **PSUBSCRIBE** của Redis Pub/Sub. Nó có thể match nhiều channel keyspace, nhưng không phải một câu lệnh quét những key đã tồn tại trong Redis.

**SUBSCRIBE** nghe một channel chính xác; **PSUBSCRIBE** nghe những channel phù hợp pattern. Cả hai chỉ nhận notification phát ra **khi subscriber đang đăng ký và kết nối hoạt động**.

## 4. Cấu hình notify-keyspace-events

Redis điều khiển nhóm thông báo bằng tham số:

~~~redis
notify-keyspace-events
~~~

Đọc trạng thái hiện tại:

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

Mặc định, tính năng thường **bị tắt** vì phát notification có chi phí CPU/network nhất định. Giá trị chuỗi rỗng nghĩa là không bật các notification thuộc cơ chế này.

Ví dụ bật cả keyspace và keyevent cho những nhóm phổ biến:

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
~~~

**KEA chủ yếu dành cho quan sát/lab**, không phải cấu hình tối thiểu nên triển khai mặc định cho mọi production.

### 4.1. Ý nghĩa những cờ phổ biến

| Cờ | Vai trò |
| --- | --- |
| **K** | Phát thông báo dạng keyspace: **__keyspace@db__:key** |
| **E** | Phát thông báo dạng keyevent: **__keyevent@db__:event** |
| **g** | Các thao tác chung như DEL, EXPIRE, RENAME |
| **$** | Nhóm command String |
| **l** | Nhóm command List |
| **s** | Nhóm command Set |
| **h** | Nhóm command Hash |
| **z** | Nhóm command Sorted Set |
| **t** | Nhóm command Stream |
| **d** | Sự kiện kiểu key module theo khả năng hỗ trợ |
| **x** | Key bị xóa vì **hết hạn** |
| **e** | Key bị **eviction** do chính sách maxmemory |
| **m** | Sự kiện truy cập key không tồn tại |
| **n** | Sự kiện tạo key mới |
| **o** | Sự kiện ghi đè key |
| **c** | Sự kiện thay đổi kiểu dữ liệu của key |
| **A** | Bí danh cho nhóm sự kiện rộng, **không bao gồm m/n/o/c** |

Ở các phiên bản Redis mới, còn có nhóm kiểu dữ liệu như **a** (Array); tập ký tự chính xác của **A** phụ thuộc phiên bản. Trong tài liệu Redis hiện hành, A là bí danh cho các nhóm thông thường gồm kiểu dữ liệu, generic, expired và evicted, nhưng không đại diện cho mọi loại sự kiện đặc biệt.

**Ít nhất phải có K hoặc E**. Chỉ đặt **x** hay **g** mà không đặt K/E sẽ không khiến kênh tương ứng được phát.

### 4.2. Các cấu hình có chủ đích

| Giá trị | Nhận thông báo nào? | Trường hợp sử dụng |
| --- | --- | --- |
| **Ex** | Keyevent **expired** | Theo dõi key bị xóa do hết hạn |
| **Egx** | Keyevent **generic + expired** | Phân biệt đặt TTL/xóa/chạy hết hạn |
| **K$** | Keyspace của các thao tác String | Quan sát một số key String |
| **Kh** | Keyspace của các thao tác Hash | Quan sát HSET/HDEL |
| **KEgx** | Cả hai định dạng với generic và expired | Debug thao tác TTL/xóa |
| **KEA** | Cả hai định dạng cho hầu hết sự kiện phổ biến | Quan sát rộng trong lab |
| **Ege** | Keyevent generic và evicted | Phân biệt DEL với eviction |
| **Em** | Keyevent key miss khi phiên bản hỗ trợ | Phân tích cache miss có kiểm soát |

Không nên bật **KEA** rồi dùng pattern **__key*__:** trên một Redis có lưu lượng ghi cực cao nếu chỉ cần expired, vì subscriber có thể nhận một lượng notification rất lớn không phục vụ mục tiêu nghiệp vụ.

### 4.3. Cấu hình runtime và persistent configuration

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli CONFIG GET notify-keyspace-events
~~~

**CONFIG SET** thay đổi cấu hình runtime của Redis instance được gọi, nếu ACL và bản phân phối cho phép. Sau restart, giá trị có thể trở về cấu hình được quản lý bởi **redis.conf, startup args, ConfigMap hoặc dịch vụ managed Redis**.

Một số triển khai cho phép dùng CONFIG REWRITE để ghi lại config nhưng cũng có nhiều môi trường managed hạn chế hoặc không cho phép. Trong production, nên đặt giá trị bằng cách cấu hình đã được hệ thống quản lý, thay vì phụ thuộc một CONFIG SET thủ công sau mỗi lần restart.

### 4.4. Lưu ý khi thử nghiệm trên Redis dùng chung

Thay đổi notify-keyspace-events ảnh hưởng **toàn server/instance**, không chỉ một Java service đang test. Trước khi chỉnh, cần biết ai đang dùng thông báo, có quyền vận hành thích hợp và có cách khôi phục cấu hình ban đầu.

## 5. Lab nhận keyspace và keyevent

Trên **Redis local hoặc staging**, có thể thực hiện với hai terminal. Không xóa key production.

### Terminal A — bật sự kiện

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
redis-cli CONFIG GET notify-keyspace-events
~~~

### Terminal B — đăng ký kênh

~~~bash
redis-cli --csv PSUBSCRIBE '__key*__:*'
~~~

Lệnh bắt đầu chờ liên tục. **--csv** chỉ thay cách hiển thị reply của redis-cli; nó không biến Pub/Sub thành file log bền vững.

### Terminal A — tạo thay đổi

~~~bash
redis-cli SET lab:notify:user:1 Alice
redis-cli HSET lab:notify:profile:1 name Alice
redis-cli SADD lab:notify:active-users user-1
redis-cli ZADD lab:notify:scores 10 user-1
redis-cli DEL lab:notify:user:1
~~~

Các message minh họa có thể xuất hiện:

~~~text
"pmessage","__key*__:*","__keyspace@0__:lab:notify:user:1","set"
"pmessage","__key*__:*","__keyevent@0__:set","lab:notify:user:1"

"pmessage","__key*__:*","__keyspace@0__:lab:notify:profile:1","hset"
"pmessage","__key*__:*","__keyevent@0__:hset","lab:notify:profile:1"

"pmessage","__key*__:*","__keyspace@0__:lab:notify:user:1","del"
"pmessage","__key*__:*","__keyevent@0__:del","lab:notify:user:1"
~~~

Thứ tự và tổng số dòng phụ thuộc thao tác thực tế, sự tồn tại của key, loại sự kiện được bật và phiên bản. Không coi đoạn minh họa là snapshot bắt buộc phải giống từng byte.

**PSUBSCRIBE chỉ quan sát sự kiện mới**. Những thao tác đã thực hiện trước khi subscriber đăng ký không được phát lại.

## 6. Đọc đúng cấu trúc reply của PSUBSCRIBE

Một reply pattern notification thường mang thông tin:

~~~text
message type: pmessage
pattern:      __keyevent@0__:*
channel:      __keyevent@0__:set
payload:      lab:notify:user:1
~~~

Giải thích:

- **pmessage** báo một message đến từ pattern subscription.
- **pattern** là biểu thức PSUBSCRIBE đã đăng ký.
- **channel** cho biết kênh thực sự phát notification.
- **payload** là nội dung Redis gửi trên channel đó.

Trong trường hợp keyspace:

~~~text
channel = __keyspace@0__:lab:notify:user:1
payload = set
~~~

Trong trường hợp keyevent:

~~~text
channel = __keyevent@0__:set
payload = lab:notify:user:1
~~~

**Không được đảo vị trí payload và channel** khi xây Java handler.

Nếu code đăng ký cả **K** và **E**, một thay đổi có thể được quan sát dưới **hai thông báo mang cùng ý nghĩa**. Một service không nên tự coi cả hai là hai sự kiện nghiệp vụ độc lập.

## 7. TTL: expire không phải expired

Đây là điểm dễ nhầm nhất.

Khi gọi:

~~~bash
redis-cli SET lab:notify:ttl demo
redis-cli EXPIRE lab:notify:ttl 3
~~~

nếu có cờ generic **g**, Redis có thể phát sự kiện **expire** vì **EXPIRE đã đặt TTL dương**.

Khi Redis **thực sự xóa** key do quá hạn, nếu có cờ **x**, Redis phát sự kiện **expired**.

| Event | Thời điểm/ý nghĩa | Cờ quan trọng |
| --- | --- | --- |
| **expire** | Có thao tác thiết lập thời hạn hợp lệ cho key | g |
| **expired** | Redis phát hiện key quá hạn và loại khỏi keyspace | x |
| **persist** | Gỡ TTL thành công bằng PERSIST | g |
| **del** | Key bị xóa, ví dụ DEL hoặc TTL đã được đặt về trạng thái xóa ngay theo semantics command | g |
| **evicted** | Key bị thu hồi để giải phóng bộ nhớ do maxmemory policy | e |

### 7.1. Ví dụ chỉ nghe expired

Terminal subscriber:

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Terminal cấu hình và tạo key:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli SET lab:notify:expire-demo value
redis-cli EXPIRE lab:notify:expire-demo 2
~~~

Sau khi key được Redis xóa vì hết hạn, subscriber có thể nhận:

~~~text
channel = __keyevent@0__:expired
message = lab:notify:expire-demo
~~~

**Không có nghĩa event sẽ đến chính xác 2.000 ms sau EXPIRE.** Còn phụ thuộc cách Redis phát hiện và dọn key quá hạn.

### 7.2. Vì sao event expired có thể đến muộn?

Redis xử lý key hết TTL chủ yếu qua hai đường:

1. **Lazy expiration**: khi một command truy cập key đã quá hạn, Redis phát hiện rồi xóa.
2. **Active expiration**: Redis chạy các vòng dọn nền để xóa dần những key đã quá hạn, kể cả key không được truy cập.

Vì vậy:

~~~text
T0: EXPIRE key 2
T0+2s: TTL lý thuyết kết thúc
T0+2s+delta: Redis thật sự xóa key
                 -> expired event được phát
~~~

Delta không có SLA bằng 0; khi nhiều key có TTL, hệ thống đang tải hoặc thời điểm dọn nền, event có thể đến muộn đáng kể.

**Expired là tín hiệu key đã bị xóa**, không phải một bộ hẹn giờ chính xác để kích hoạt nghiệp vụ ngay tại deadline.

### 7.3. TTL âm hoặc mốc đã qua

Khi lệnh hết hạn nhận thời hạn không dương hoặc một timestamp đã qua theo ngữ nghĩa Redis, key có thể **bị xóa ngay** và tạo **del**, thay vì đợi rồi tạo **expired**. Không thiết kế logic phụ thuộc việc mọi trường hợp đặt TTL đều phát expired.

### 7.4. Khi expired đến thì value thường đã mất

Notification của keyevent expired mang **tên key**, không mang value trước khi bị xóa. Khi handler gọi GET:

~~~redis
GET lab:notify:expire-demo
~~~

nó thường nhận nil vì key đã bị loại khỏi keyspace. Không viết workflow “đợi expired, rồi GET value để biết cần làm gì” nếu không có bản lưu metadata khác.

## 8. Phân biệt DEL, expired và evicted

Ba con đường làm key biến mất nhưng nguyên nhân khác nhau:

~~~mermaid
flowchart TD
    A["Key đang tồn tại"] --> B{"Nguyên nhân biến mất"}
    B -->|"DEL / xóa chủ động"| C["del (generic)"]
    B -->|"TTL hết, Redis dọn"| D["expired"]
    B -->|"Thiếu memory, eviction policy"| E["evicted"]
~~~

Ví dụ:

~~~bash
redis-cli SET lab:notify:delete-me value
redis-cli DEL lab:notify:delete-me
~~~

Với **Eg**, keyevent **del** có thể được phát khi DEL thực sự xóa key.

Eviction xảy ra khi Redis cần giải phóng bộ nhớ theo chính sách **maxmemory** phù hợp, chẳng hạn allkeys-lru. Nó khác TTL và khác DEL.

**Không nên ép Redis vào OOM/eviction chỉ để học** trên instance có dữ liệu thật. Nếu cần test evicted, dùng một Redis instance cách ly, có thể reset và kiểm soát dung lượng.

### 8.1. Evicted event không mang lại dữ liệu đã mất

Event **evicted** cũng không chứa value cũ. Khi nhận được, key đã bị loại khỏi bộ nhớ; handler không thể dựa vào GET để phục hồi dữ liệu nếu không có nguồn khác.

Nếu Redis đóng vai trò cache, eviction thường là một trạng thái bình thường cần đo cache miss và khả năng rebuild. Nếu Redis là nguồn sự thật, cần thiết kế maxmemory, persistence và khả năng phục hồi nghiêm ngặt hơn.

### 8.2. Không xem event name là business intent

Ví dụ key bị DEL không cho biết nguyên nhân nghiệp vụ là user logout, account deleted hay cache invalidated. Keyspace notification mô tả **thay đổi cấu trúc Redis**, không chứa ngữ nghĩa đầy đủ của yêu cầu HTTP đã gây ra thay đổi đó.

## 9. Những thao tác nào sinh sự kiện?

Các ví dụ phổ biến khi cờ tương ứng được bật:

| Redis command | Event thường quan sát | Nhóm cờ liên quan |
| --- | --- | --- |
| SET | **set** | $ |
| HSET | **hset** | h |
| HDEL | **hdel** | h |
| SADD | **sadd** | s |
| ZADD | **zadd** | z |
| LPUSH | **lpush** | l |
| XADD | **xadd** | t |
| DEL | **del** | g |
| EXPIRE với thời hạn tương lai | **expire** | g |
| PERSIST gỡ TTL | **persist** | g |
| Key bị xóa vì TTL | **expired** | x |
| Key bị thu hồi vì maxmemory | **evicted** | e |

Tên event là tên do RedisTimeSeries, Redis modules hoặc các kiểu dữ liệu khác phát tùy phiên bản, không phải mặc định lấy tên command rồi đổi thành chữ thường trong mọi trường hợp.

### 9.1. Một command có thể sinh nhiều event

Ví dụ một command xử lý cấu trúc dữ liệu và khiến key trống rồi bị xóa có thể phát **sự kiện thao tác** và thêm **del**. RENAME thường liên quan hai tên key; thao tác tạo TTL có thể phát event sửa dữ liệu và event thiết lập thời hạn.

Không giả định cứ một command luôn đúng một event.

### 9.2. Không phải command không thay đổi dữ liệu đều phát event

Ví dụ SREM một member không có trong Set không thực sự thay đổi nội dung; theo ngữ nghĩa Redis, không nhất thiết có sự kiện srem.

Khi debug, hãy kiểm tra **return value của command** và xem key có thực sự thay đổi trước khi kết luận notify-keyspace-events cấu hình sai.

### 9.3. Redis mới có những loại notification bổ sung

Các phiên bản Redis có thể bổ sung cờ **m/n/o/c**, event liên quan Stream/Hash/Set hoặc kiểu dữ liệu mới. Đặc biệt, **A không bao gồm mọi cờ đặc biệt**.

Trong một số phiên bản mới còn có **subkey notifications** để mô tả field/member/path cụ thể, nhưng đó là cơ chế/channel riêng và **không nên nhầm với keyspace/keyevent tiêu chuẩn** đang học. Cần xác minh phiên bản trước khi dựa vào khả năng này.

## 10. Database index và tên channel

Hai tên channel:

~~~text
__keyevent@0__:expired
__keyevent@1__:expired
~~~

**khác nhau** vì một tên thuộc logical database 0, tên còn lại thuộc database 1.

Trong Redis standalone, có thể chọn database bằng:

~~~bash
redis-cli -n 0 SET lab:notify:db0 value
redis-cli -n 1 SET lab:notify:db1 value
~~~

Ví dụ này chỉ áp dụng nơi nhiều logical databases được hỗ trợ. **Redis Cluster thường chỉ hỗ trợ database 0**; không dựa vào SELECT 1 khi triển khai Cluster.

### 10.1. Prefix trong tên key và prefix của channel

Redis key:

~~~text
lab:notify:user:123
~~~

có channel keyspace:

~~~text
__keyspace@0__:lab:notify:user:123
~~~

Subscriber chỉ quan tâm key có prefix lab:notify:user: có thể PSUBSCRIBE pattern ở phần 3. Đừng lấy prefix ứng dụng gắn thẳng vào vị trí DB hoặc event trong channel, vì cấu trúc của Redis cố định.

### 10.2. Pub/Sub không có replay theo database

Một subscriber kết nối vào Redis DB 0 **không tự nhận các event cũ** của DB 0. Chỉ những notification được server phát trong lúc subscription đang hoạt động mới có cơ hội được nhận, bất kể logical DB nào.

## 11. Pub/Sub at-most-once và khả năng mất thông báo

Redis keyspace notifications sử dụng Pub/Sub thông thường:

- Không lưu thành một lịch sử message bền vững.
- Không có ACK hoặc Pending Entries List (PEL).
- Không có consumer group để tự động giao lại khi subscriber chết.
- Không replay sự kiện đã phát trong thời gian subscriber offline.
- Một subscriber chậm hoặc bị disconnect có thể mất event.
- Mỗi subscriber đang nhận có thể thấy event giống nhau; không có cơ chế chia tải kiểu consumer group.

~~~mermaid
flowchart TD
    A["Redis phát expired event"] --> B{"Subscriber đang kết nối?"}
    B -->|Có| C["Thử nhận Pub/Sub message"]
    B -->|Không| D["Message không được lưu để replay"]
    C --> E{"Handler xử lý thành công?"}
    E -->|Có| F["Hoàn tất callback"]
    E -->|Không / crash| G["Không có ACK để Redis giao lại"]
~~~

**Đặc tính cần nhớ:** Pub/Sub được mô tả theo ngữ nghĩa **at-most-once delivery**. Nó không phải durable event log hay hàng đợi có bảo đảm eventual delivery.

### 11.1. Không dùng notification làm chứng từ xử lý

Nếu nghiệp vụ là gửi hóa đơn, thanh toán, cấp quyền, xóa dữ liệu theo quy định hoặc bắt buộc thực thi công việc sau một thời hạn, không chỉ dựa vào expired/keyevent notifications.

Một lần Redis restart, failover, network partition hoặc Java listener crash có thể khiến công việc bị bỏ qua **mà không có cách replay qua Pub/Sub**.

### 11.2. Listener online cũng không đồng nghĩa business effect thành công

Một handler nhận được keyevent rồi gọi API ngoài có thể thất bại. Redis không biết kết quả đó và không tự gửi lại thông báo. Nếu cần retry, phải chủ động lưu công việc vào một cơ chế durable.

### 11.3. Thông báo không phải audit log

Keyspace notification không chứa đầy đủ before/after value, actor identity, request ID hoặc transaction context. Vì vậy không đủ làm nguồn dữ liệu audit và điều tra tuân thủ.

## 12. Mẫu sử dụng tốt: invalidation như một hint

Một ứng dụng có thể dùng keyevent làm **tín hiệu có dữ liệu thay đổi**, sau đó đọc lại từ nguồn sự thật:

~~~mermaid
flowchart LR
    A["Service A cập nhật dữ liệu"] --> B["Redis SET / HSET"]
    B --> C["Keyevent notification"]
    C --> D["Java subscriber"]
    D --> E["Xóa local cache entry"]
    F["Lượt đọc tiếp theo"] --> G["Cache miss"]
    G --> H["Đọc nguồn thật / Redis"]
~~~

Cần hiểu giới hạn: **mất notification có thể khiến cache cục bộ giữ giá trị cũ**. Vì vậy nếu dùng keyspace notifications để invalidation, phải có chiến lược như:

- TTL cục bộ hợp lý.
- Đối soát định kỳ hoặc versioning.
- Bỏ qua cache trên những đường đọc yêu cầu nhất quán mạnh.
- Không phụ thuộc hoàn toàn vào một Pub/Sub listener cho quyền truy cập hoặc số dư.
- Kiểm tra mối quan hệ giữa thao tác ghi ở Redis và thứ tự cập nhật cache.

### 12.1. CLIENT TRACKING là cơ chế khác

Redis có **server-assisted client-side caching** qua CLIENT TRACKING và invalidation messages. Nó được thiết kế cho nhu cầu cache ở client, không đồng nhất với việc ứng dụng tự subscribe keyspace events rồi xử lý chung chung.

Nếu bài toán chính là tối ưu client cache, cần cân nhắc CLIENT TRACKING, consistency contract và support của client trước khi dùng keyspace notifications như một giải pháp thay thế.

### 12.2. Thông báo có thể đóng vai trò trigger nhẹ

Một keyevent notification có thể dùng để:

- Kích hoạt cập nhật dashboard không yêu cầu đủ mọi event.
- Thông báo client cache cần làm mới.
- Tăng metric quan sát thay đổi của key.
- Kích hoạt một vòng kiểm tra dữ liệu, nếu có **cơ chế periodic reconciliation** dự phòng.

Đây là các trường hợp chấp nhận có thể mất một tín hiệu đơn lẻ hoặc có cơ chế phục hồi.

## 13. Bài toán deadline: vì sao expired không phải bộ lập lịch chuẩn xác?

Giả sử muốn gửi email nhắc hạn lúc **12:00:00**. Một cách tưởng đơn giản:

~~~redis
SET reminder:order-1001 payload EX 3600
~~~

rồi nghe:

~~~text
__keyevent@0__:expired
~~~

Tuy nhiên:

1. Redis không hứa sẽ phát expired đúng sát giây deadline.
2. Khi expired phát, key đã bị xóa và value không còn để đọc.
3. Java subscriber offline trong lúc sự kiện phát sẽ mất notification.
4. Listener nhận message rồi crash trước khi gửi email không có ACK.
5. Retry email có thể gửi trùng nếu không có idempotency.

**Không dùng cách này làm nguồn duy nhất cho công việc có deadline hoặc yêu cầu không được mất.**

### 13.1. Phương án tốt hơn cho công việc cần phục hồi

Một thiết kế thường dùng:

~~~text
ZADD jobs:due <dueTimestampMillis> <jobId>
HSET job:metadata:<jobId> ...

Worker định kỳ:
    tìm jobs có score <= now
    claim job an toàn, tránh nhiều worker nhận cùng lúc
    thực thi idempotent theo jobId
    lưu kết quả / retry / DLQ
~~~

Cần dùng transaction/script hoặc cơ chế claim thích hợp để tránh hai worker cùng lấy một job. Hoặc dùng database scheduler, một hệ thống message broker có delayed messages, hay kết hợp **Redis Streams** làm work queue sau khi scheduler xác định công việc đến hạn.

### 13.2. Redis Streams khác keyspace notifications

| Đặc tính | Keyspace notifications | Redis Streams + consumer group |
| --- | --- | --- |
| Nội dung | Tên key hoặc event | Payload event do ứng dụng ghi |
| Lưu lịch sử | Không | Có trong Stream theo retention |
| Consumer ACK | Không | Có XACK |
| Pending/recovery | Không | Có PEL, XPENDING, XAUTOCLAIM |
| Subscriber offline | Không được replay | Có thể xử lý backlog nếu còn dữ liệu |
| Thời gian deadline chính xác | Không bảo đảm | Streams cũng không tự là timer; cần scheduler |
| Phù hợp | Hint/observability | Công việc cần retry và ghi nhận |

## 14. Cấu hình tối thiểu trong production

Khi chỉ cần nhận các key **thực sự hết hạn** ở DB 0:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
~~~

Khi cần nhận generic events và expired dưới dạng keyevent:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egx
~~~

Không phải cứ bật nhiều cờ là tốt. Càng nhiều event type, Redis càng phải tạo thêm notification, và các subscriber pattern rộng có thể phải nhận nhiều message.

### 14.1. Ưu tiên cấu hình hẹp

Trước khi bật trong production, xác định:

- Subscriber cần **K** hay **E**, có thật sự cần cả hai không?
- Cần set/hset/xadd, hay chỉ expired/evicted?
- Những key có tần suất biến đổi lớn không?
- Có bao nhiêu subscriber, và mỗi subscriber nhận bao nhiêu message mỗi giây?
- Có giám sát listener disconnect, reconnect và trạng thái lag không?
- Có fallback nếu sự kiện bị mất không?

### 14.2. Thay đổi cấu hình cần quản trị

CONFIG SET có thể bị hạn chế trên dịch vụ Redis managed. Trong hệ thống có cấu hình qua Helm, Terraform hoặc managed parameter group, giá trị cần được khai báo và rollout bằng quy trình đó.

Cũng cần kiểm tra cấu hình sau **restart/failover** vì CONFIG SET runtime không bảo đảm được lưu bền theo mọi kiểu triển khai.

## 15. Bảo mật: ACL, channel và tên key

Notification có thể để lộ:

- Tên key chứa ID người dùng hoặc mã tài nguyên.
- Tần suất cập nhật/đăng nhập/xóa cache.
- Kiểu dữ liệu và thao tác thông qua event name.
- Mối quan hệ giữa namespaces và hoạt động của hệ thống.

Không đặt email, token hoặc thông tin riêng tư trực tiếp vào tên key khi có thể tránh.

### 15.1. Phân quyền Pub/Sub channel

Redis ACL hỗ trợ quyền command và quyền Pub/Sub channel theo khả năng phiên bản. Một subscriber chỉ cần nghe expired nên được cấp quyền tối thiểu để SUBSCRIBE/PSUBSCRIBE những channel được phép, thay vì cấp quyền quản trị CONFIG hoặc quyền đọc mọi key.

Nếu nhiều tenant dùng chung Redis, không tin một listener chỉ vì nó đang subscribe pattern. Cần kiểm soát quyền truy cập channel và cách nó xử lý tên key sau khi nhận.

### 15.2. Không xác thực nghiệp vụ chỉ từ message

Một ứng dụng có quyền PUBLISH tương ứng có thể phát dữ liệu vào các channel Pub/Sub. Vì vậy **một payload giống keyevent không tự chứng minh** một lệnh DEL/EXPIRE thật sự đã được server thực thi.

Notification thích hợp cho tín hiệu cập nhật, không phải cơ sở duy nhất để chứng minh quyền sở hữu, thanh toán hoặc xóa dữ liệu theo yêu cầu.

### 15.3. Không cấp CONFIG SET cho app worker thông thường

Cấu hình notify-keyspace-events nên được thiết lập ở tầng hạ tầng vận hành. Java subscriber không cần quyền thay đổi cấu hình Redis ở mỗi lần startup trừ khi có quyết định kiến trúc và bảo mật rõ ràng.

## 16. Spring Data Redis: đăng ký listener keyevent

Với Java/Spring, có thể dùng **RedisMessageListenerContainer** để subscribe pattern và phân phối message tới MessageListener.

Ví dụ chỉ theo dõi **expired** tại DB 0. Redis server phải được cấu hình **Ex** hoặc một tập cờ bao gồm **E** và **x**.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.stereotype.Component;

@Component
public final class ExpiredKeyListener implements MessageListener {

    @Override
    public void onMessage(Message message, byte[] pattern) {
        String channel = new String(
            message.getChannel(), StandardCharsets.UTF_8
        );

        String key = new String(
            message.getBody(), StandardCharsets.UTF_8
        );

        if (!"__keyevent@0__:expired".equals(channel)) {
            return;
        }

        if (!key.startsWith("lab:notify:")) {
            return;
        }

        // Chỉ một thao tác nhẹ; không tự gọi workflow quan trọng
        // hoặc xử lý I/O chậm trên listener thread.
        System.out.println("Expired key observed: " + key);
    }
}
~~~

Đăng ký listener qua container:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.PatternTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

@Configuration
public class RedisNotificationConfiguration {

    @Bean
    public RedisMessageListenerContainer notificationContainer(
            RedisConnectionFactory factory,
            ExpiredKeyListener listener) {

        RedisMessageListenerContainer container =
            new RedisMessageListenerContainer();

        container.setConnectionFactory(factory);
        container.addMessageListener(
            listener,
            new PatternTopic("__keyevent@0__:expired")
        );
        return container;
    }
}
~~~

### 16.1. Tại sao không đọc key sau expired?

Ở thời điểm expired được phát, Redis đã xóa key. Handler:

~~~java
String payload = redis.opsForValue().get(key);
~~~

thường nhận **null**, không phải payload trước expiration. Nếu cần context, phải lưu metadata ở một nơi bền vững khác, hoặc mang thông tin thích hợp trong một khóa/thực thể không hết hạn cùng lúc.

### 16.2. Không xử lý công việc dài trong callback

Callback chỉ nên:

- Parse channel và payload.
- Lọc namespace.
- Ghi metric/log có giới hạn.
- Kích hoạt invalidation đơn giản.
- Nếu cần, đẩy một hint vào **bounded queue**, chấp nhận nguy cơ mất và có reconciliation.

Không chặn listener trong nhiều giây để gọi HTTP, sleep hoặc truy vấn database lâu. Một callback chậm có thể gây backlog trong JVM hoặc làm mất khả năng xử lý kịp những notification tiếp theo.

### 16.3. Vòng đời container và reconnect

RedisMessageListenerContainer quản lý đăng ký listener và lifecycle kết nối theo khả năng Spring Data Redis. Nhưng **reconnect/resubscribe không làm hồi sinh event đã bị mất**. Ứng dụng cần metric về kết nối, thời điểm nhận event cuối và quy trình kiểm tra khôi phục.

## 17. Lettuce Pub/Sub: kết nối dành riêng

Lettuce hỗ trợ **StatefulRedisPubSubConnection** và listener nhận event theo channel hoặc pattern.

Ví dụ skeleton dùng một Redis local, mở kết nối riêng cho subscription:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class KeyEventSubscription
        implements AutoCloseable {

    private final RedisClient client;
    private final StatefulRedisPubSubConnection<String, String> connection;

    public KeyEventSubscription() {
        client = RedisClient.create("redis://localhost:6379");
        connection = client.connectPubSub();

        connection.addListener(new RedisPubSubAdapter<>() {
            @Override
            public void message(String channel, String message) {
                if ("__keyevent@0__:expired".equals(channel)
                        && message.startsWith("lab:notify:")) {
                    System.out.println("Expired: " + message);
                }
            }
        });

        // SUBSCRIBE là channel chính xác, không phải PSUBSCRIBE.
        connection.sync().subscribe("__keyevent@0__:expired");
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
~~~

Ví dụ minh họa subscriber có vòng đời rõ ràng. Trong Spring Boot production, nên quản lý RedisClient và connection như các singleton/shared resources thích hợp, đồng thời cấu hình TLS, ACL, reconnect và shutdown trong application lifecycle.

### 17.1. Dùng connection Pub/Sub riêng

Một subscriber RESP2 thường dùng connection có trạng thái subscribe đặc thù; không trộn connection này với nhiều command GET/SET đồng bộ nghiệp vụ. RESP3 có hỗ trợ giao tiếp linh hoạt hơn nhưng cách quản lý connection riêng vẫn giúp thiết kế dễ hiểu và tránh head-of-line blocking.

### 17.2. Callback phải có xử lý lỗi phù hợp

Nếu callback ném exception khi parse key, nó không được làm mất kiểm soát cả tiến trình subscription. Nên validate input, chặn lỗi theo event, giới hạn log và có giám sát kết nối. Nhưng không log payload nhạy cảm hoặc tạo thông tin giả rằng đã xử lý nghiệp vụ thành công.

### 17.3. Nhiều instance cùng đăng ký

Pub/Sub broadcast đến từng subscriber đang kết nối. Nếu **5 pod** cùng subscribe expired, **cả 5 có thể nhận cùng notification**. Đây không phải cơ chế chia việc một message cho đúng một worker.

Nếu chỉ một pod nên làm công việc, cần cơ chế claim/leader election/idempotency độc lập, hoặc dùng Streams consumer group thay vì coi Pub/Sub là queue.

## 18. Redis Cluster và phạm vi phát notification

Đây là khác biệt rất quan trọng so với cách một số người hình dung Pub/Sub trong Cluster.

**Keyspace notifications là node-specific.** Mỗi Redis node phát thông báo về phần keyspace do chính node đó quản lý. Những notification này **không tự được broadcast qua mọi node trong Cluster** như một số trường hợp Pub/Sub thông thường.

~~~text
Redis Cluster
  Primary A: keys thuộc slots của A -> keyevents trên node A
  Primary B: keys thuộc slots của B -> keyevents trên node B
  Primary C: keys thuộc slots của C -> keyevents trên node C

Subscriber chỉ gắn node A:
  có thể không nhận event của keys thuộc B hoặc C
~~~

Để quan sát đầy đủ Cluster, cần lập kế hoạch subscribe tới **từng node liên quan**, quản lý slot ownership và cập nhật danh sách node khi topology thay đổi.

### 18.1. Không nhầm PSUBSCRIBE rộng với toàn Cluster

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

Pattern rộng **chỉ ảnh hưởng những channel mà connection đang nhận**; nó không tự tạo một global event stream từ tất cả primary Redis trong Cluster.

### 18.2. Failover và resubscription

Khi primary thay đổi hoặc node bị restart:

- Connection cũ có thể mất.
- Client cần reconnect tới node thích hợp và subscribe lại.
- Trong khoảng mất kết nối, các notification đã phát bị mất.
- Có thể có khoảng trống observability quanh failover.
- Những chính sách cấu hình server cần được duy trì trên node mới.

Một sơ đồ subscriber production phải gồm **topology discovery, health checks và reconciliation**, không chỉ một subscribe lệnh chạy một lần lúc khởi động.

### 18.3. Redis Cluster thường chỉ có DB 0

Khi dùng Redis Cluster, tên channel thông dụng là **__keyevent@0__:...**. Không kỳ vọng SELECT 1 hoạt động giống standalone.

## 19. Hiệu năng và giới hạn subscriber

Bật notification có chi phí vì Redis cần tạo thêm message khi dữ liệu thay đổi và gửi tới các subscribers phù hợp.

Các yếu tố làm tăng tải:

1. Tần suất command sửa key mỗi giây.
2. Số nhóm event bật trong notify-keyspace-events.
3. Bật cả **K và E** cho cùng operation.
4. Số subscriber và pattern rộng.
5. Độ dài key name.
6. Redis client output buffers và tốc độ consumer đọc.
7. Số Redis nodes cần quan sát.
8. Độ phức tạp callback Java.

### 19.1. Giới hạn sự kiện ở cấu hình chứ không chỉ ở callback

Nếu Java chỉ cần expired nhưng Redis bật KEA, việc Java bỏ qua event set/hset trong callback **không loại bỏ chi phí Redis phát các event ấy**. Cần điều chỉnh notify-keyspace-events xuống **Ex** nếu chỉ có một nhu cầu này và các ứng dụng khác không cần event loại khác.

### 19.2. Không chạy CPU-heavy code trong listener

Hạn chế parse JSON lớn, gọi nhiều API đồng bộ, tạo thread vô hạn hoặc log mỗi event ở volume cực cao. Dùng bounded queue, thread pool hợp lý và metric drop/backpressure nếu xây pipeline nội bộ.

Nếu việc drop một notification không thể chấp nhận, kiến trúc Pub/Sub đã không phù hợp với yêu cầu; hãy chuyển sang work queue có storage và ACK.

### 19.3. Metric gợi ý

| Metric | Ý nghĩa |
| --- | --- |
| **keyevent_received_total** | Số notification Java đã nhận |
| **keyevent_parse_error_total** | Số event lỗi decode/parse |
| **keyevent_listener_disconnect_total** | Số lần listener mất kết nối |
| **keyevent_resubscribe_total** | Số lần đăng ký lại |
| **keyevent_processing_duration_seconds** | Thời gian xử lý callback |
| **keyevent_queue_depth** | Số hint đang chờ callback worker |
| **keyevent_queue_dropped_total** | Số hint bị bỏ do quá tải |
| **keyevent_last_received_age_seconds** | Tuổi của thông báo nhận gần nhất |
| **cache_reconciliation_total** | Số lần tự đối soát trạng thái cache |

Tên metric là **gợi ý đặt ở phía ứng dụng**, không phải Redis mặc định xuất ra những metric này.

## 20. Runbook chẩn đoán vì sao không nhận notification

### 20.1. Kiểm tra cấu hình

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

Nếu muốn expired qua keyevent, cần **E** và **x**, ví dụ **Ex**. Nếu chỉ cấu hình Kx, subscriber tại __keyevent@0__:expired sẽ không thấy thông báo.

Nếu cấu hình rỗng, phải bật trong Redis instance được phép và theo quy trình vận hành; không nên tự thay đổi cấu hình production khi chưa hiểu tác động đến ứng dụng khác.

### 20.2. Kiểm tra subscribe trước khi trigger

Terminal B:

~~~bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Terminal A:

~~~bash
redis-cli SET lab:notify:diagnose value
redis-cli EXPIRE lab:notify:diagnose 2
~~~

Nếu listener kết nối **sau** khi Redis đã xóa key, sẽ không nhận event cũ.

### 20.3. Phân biệt không có event và event chưa đến

Dùng:

~~~bash
redis-cli TTL lab:notify:diagnose
redis-cli EXISTS lab:notify:diagnose
~~~

Nếu key vẫn tồn tại, có thể chưa đến hạn. Nếu key đã hết TTL nhưng event chưa đến, cần hiểu active/lazy expiration và thời điểm subscribe. Nếu key bị DEL thì đừng tìm expired event khi không có expiration path.

### 20.4. Kiểm tra DB và node

- Subscriber nghe **@0** nhưng thao tác đang ở DB 1?
- Redis Cluster có nhiều primary và subscriber chỉ nối một node?
- Có failover/reconnect làm subscription mất hiệu lực trong một thời gian?
- Spring hoặc Lettuce có subscribe lại đúng channel sau reconnect?
- ACL có cho SUBSCRIBE/PSUBSCRIBE channel đó không?
- Managed Redis có thật sự áp notify-keyspace-events vào node đang phục vụ key không?

### 20.5. Kiểm tra subscriber đang hoạt động

~~~bash
redis-cli PUBSUB NUMPAT
redis-cli PUBSUB CHANNELS
redis-cli INFO clients
~~~

PUBSUB NUMPAT có thể giúp quan sát số pattern subscriptions theo phạm vi node, nhưng không cho biết chính xác listener Java đã xử lý event thành công. **PUBSUB NUMSUB** thống kê subscriber trực tiếp của channel được chỉ định, không phải cách đếm đầy đủ mọi PSUBSCRIBE pattern đang match channel đó.

Với Cluster, các lệnh quan sát Pub/Sub cũng phải được diễn giải theo đúng phạm vi node/topology.

### 20.6. Những lỗi phổ biến

| Triệu chứng | Nguyên nhân cần xem | Cách xử lý |
| --- | --- | --- |
| Không có event nào | notify-keyspace-events rỗng, thiếu K/E | CONFIG GET và bật đúng cờ |
| Có set nhưng không có expired | Bật $ nhưng thiếu x | Chọn Ex hoặc cấu hình có x |
| Có expire nhưng không có expired ngay | Expire là đặt TTL; expired xảy ra khi Redis dọn key | Kiểm tra thời điểm và timeout |
| Handler lấy GET được null | Key đã expired và bị xóa | Lưu metadata riêng nếu cần |
| DEL không tạo expired | DEL là xóa chủ động | Nghe generic del nếu cần |
| Eviction không xuất hiện | Thiếu e hoặc không hề xảy ra eviction | Kiểm tra policy, memory, INFO stats |
| Có channel K nhưng Java nghe E | Nhầm loại channel | Khớp K/E và tên channel |
| Chỉ nhận một phần key trong Cluster | Subscriber nối thiếu nodes | Subscribe theo topology |
| Mất event khi rolling restart | Pub/Sub không replay | Reconciliation hoặc durable stream |
| Một việc được làm 5 lần | 5 pod cùng nhận một Pub/Sub event | Dùng idempotency/work queue/leader |
| Callback quá chậm | I/O nặng hoặc queue không giới hạn | Bounded processing và metric |
| Không đủ audit metadata | Notification chỉ có key/event | Dùng event log có payload/request ID |

## 21. Bài thực hành trên Redis local hoặc staging

Mọi lệnh ghi/xóa chỉ dùng prefix **lab:notify:**. Người học không cần làm hỏng cấu hình production để hoàn thành bài.

### Bài 1 — Xác nhận K khác E

Bật:

~~~bash
redis-cli CONFIG SET notify-keyspace-events KEA
~~~

Mở hai terminal:

~~~bash
redis-cli PSUBSCRIBE '__keyspace@0__:lab:notify:*'
~~~

và:

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

Gọi SET/DEL trên một key lab. Với cùng hành động, ghi lại **channel và payload** của hai subscriber và giải thích điểm khác nhau.

### Bài 2 — Cấu hình tối thiểu để nhận expired

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ex
redis-cli SUBSCRIBE '__keyevent@0__:expired'
~~~

Trên terminal khác:

~~~bash
redis-cli SET lab:notify:ttl-1 value
redis-cli EXPIRE lab:notify:ttl-1 2
~~~

Quan sát event expired. Giải thích vì sao subscriber chỉ nghe expired không thấy event đặt TTL.

### Bài 3 — Sự khác biệt expire/expired/del

Bật **Egx**, tạo ba key lab:

1. Key A: SET rồi EXPIRE với thời hạn dương.
2. Key B: SET rồi DEL.
3. Key C: SET rồi EXPIRE với deadline đã qua theo phiên bản command hỗ trợ.

Ghi lại event name của từng thao tác; giải thích vì sao đặt thời hạn và đến hạn xóa là hai sự kiện khác nhau.

### Bài 4 — Event theo loại dữ liệu

Bật KEA và thực hiện:

~~~bash
redis-cli HSET lab:notify:h field value
redis-cli SADD lab:notify:s member
redis-cli LPUSH lab:notify:l item
redis-cli ZADD lab:notify:z 1 member
redis-cli XADD lab:notify:stream '*' field value
~~~

Quan sát event name và so sánh **h/s/l/z/t** trong cấu hình.

### Bài 5 — SREM không làm thay đổi key

Tạo Set chứa member A. Thử SREM member B không tồn tại, rồi SREM member A. Đối chiếu return value và các notification. Không giả định thao tác không thay đổi dữ liệu luôn phát event.

### Bài 6 — Chứng minh Pub/Sub không replay

1. Subscribe vào expired.
2. Ngắt subscriber.
3. Tạo key ngắn hạn rồi để Redis xóa.
4. Reconnect subscriber.
5. Quan sát rằng Redis không tự gửi lại event đã phát trong thời gian offline.

Trình bày cách đối soát khi một hint bị mất.

### Bài 7 — Mô phỏng callback Java

Dùng RedisMessageListenerContainer ở mục 16 để nhận expired của key có prefix lab:notify. Kiểm tra channel, payload, charset và việc GET sau expired thường không còn value.

### Bài 8 — Hai Java instances

Mở hai subscribers giống nhau. Tạo một expired key và xem cả hai có thể nhận notification. Vì sao không thể dùng Pub/Sub này như cơ chế phân công mỗi job cho đúng một worker?

### Bài 9 — Thiết kế cho Redis Cluster

Giả sử Redis Cluster có ba primary, mỗi primary nắm một phần hash slots. Vẽ kế hoạch subscribe/reconnect và xác định cách ứng dụng biết cần theo dõi những node nào sau failover. Giải thích vì sao một PSUBSCRIBE rộng trên một node không đủ.

### Bài 10 — Thay delayed job bằng scheduler bền vững

Một hệ thống đặt lịch gửi nhắc nhở không được bỏ lỡ dù subscriber restart. Hãy thiết kế bằng Sorted Set deadline + worker claim + Streams consumer group, hoặc database scheduler/outbox. So sánh với cách chỉ dùng EXPIRE và lắng nghe expired.

### Câu hỏi tự đánh giá

1. Keyspace notification và keyevent notification khác nhau ở channel/payload thế nào?
2. Trong __keyspace@0__:key, con số 0 có ý nghĩa gì?
3. Cờ K/E có vai trò gì?
4. Nếu chỉ cấu hình x mà không có K/E, điều gì xảy ra?
5. Egx cho phép quan sát những nhóm sự kiện nào?
6. KEA có bao gồm mọi loại sự kiện m/n/o/c không?
7. Tại sao không nên bật mọi notification trong production nếu chỉ cần expired?
8. SUBSCRIBE khác PSUBSCRIBE như thế nào?
9. Vì sao SET/EXPIRE có thể tạo nhiều event khác nhau?
10. expire khác expired ở thời điểm nào?
11. Redis có bảo đảm expired event xuất hiện chính xác lúc TTL bằng 0 không?
12. Tại sao GET sau expired thường trả nil?
13. del khác evicted như thế nào?
14. Vì sao một command không làm thay đổi key có thể không phát notification?
15. Một subscriber offline có nhận được event cũ sau reconnect không?
16. Pub/Sub có XACK, PEL hoặc consumer group không?
17. Vì sao các notification không đủ dùng làm audit log?
18. Nhiều Java pods cùng subscribe một channel có cơ chế chia tải một event cho một pod không?
19. Khi nào CLIENT TRACKING phù hợp hơn tự nghe keyspace events?
20. Redis Cluster cần subscribe tới những node nào để nhận toàn bộ keyspace notifications?
21. Vì sao phải giữ kết nối Pub/Sub riêng hoặc quản lý connection phù hợp?
22. Callback quá chậm có thể gây vấn đề gì?
23. Vì sao subscriber không nên tự có quyền CONFIG SET production?
24. Khi nào phải chuyển công việc sang Redis Streams hoặc durable scheduler?
25. Runbook nào giúp xác định nguyên nhân subscriber không nhận expired events?

## 22. Tổng kết và nguyên tắc sử dụng an toàn

Có thể tóm tắt kiến trúc thông báo trong Redis thành năm quy tắc:

1. **Bật đúng cờ**: chọn **K** hoặc **E** và loại sự kiện cần thiết trong **notify-keyspace-events**.
2. **Đọc đúng channel/payload**: keyspace trả **event name**; keyevent trả **key name**.
3. **Hiểu đúng TTL**: **expire** là thiết lập thời hạn; **expired** là lúc Redis thật sự xóa key quá hạn; **evicted** và **del** có nguyên nhân khác.
4. **Chấp nhận giới hạn Pub/Sub**: không ACK, không replay, có thể mất thông báo khi disconnect/failover; nhiều subscriber có thể cùng nhận một event.
5. **Dùng đúng mục đích**: notification tốt cho quan sát và invalidation không yêu cầu tuyệt đối; nghiệp vụ cần giao lại/đối soát phải sử dụng **Redis Streams, database/outbox, scheduler hoặc hệ thống lưu công việc bền vững**.

**Điểm cần nhớ:** **keyspace notifications** là cơ chế phát tín hiệu thay đổi của Redis qua Pub/Sub, không phải một event log đáng tin cậy theo nghĩa lưu bền. Hãy cấu hình hẹp, theo dõi đúng DB/node, tránh coi expired là bộ hẹn giờ chính xác, và thiết kế Java subscriber có reconnect, giới hạn xử lý và reconciliation. Khi có yêu cầu không được mất công việc hoặc cần chứng từ nghiệp vụ, phải chọn một cơ chế bền vững có ID, trạng thái xử lý và retry riêng.

Tài liệu tham khảo chính thức: [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) và [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).
