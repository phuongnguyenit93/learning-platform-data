# Sự kiện hết hạn và giới hạn về thời điểm phát sinh

## 1. Bài toán: nhận thông báo khi một key Redis hết hạn

Redis cho phép gắn thời gian sống (*time to live* – TTL) vào nhiều loại key: String, Hash, Set, Sorted Set, Streams và nhiều kiểu dữ liệu khác. Ví dụ, một phiên đăng nhập tạm thời được lưu 30 phút:

~~~redis
SET lab:session:demo active EX 1800
~~~

Khi hết thời hạn, ứng dụng có thể muốn:

- Ghi nhận rằng một session không còn hợp lệ.
- Dọn trạng thái phụ trợ trong cache.
- Cập nhật giao diện WebSocket một cách **best-effort**.
- Cảnh báo về một resource/lease không còn được Redis giữ.
- Chạy một hành động nào đó khi deadline đã qua.

Redis có **keyspace notifications**, gồm sự kiện `expired` phát qua Pub/Sub khi key bị xóa do hết hạn. Nghe có vẻ như một hệ thống scheduler hoàn chỉnh, nhưng đó là cách hiểu nguy hiểm: **Redis không hứa phát `expired` đúng tại thời điểm TTL trở thành 0, và Pub/Sub không lưu thông báo cho client đang offline**.

Bài học này thuộc chương **Pub/Sub và thông báo** của module Redis, tập trung vào thời điểm sự kiện hết hạn thực sự phát sinh, cách cấu hình/đăng ký kênh, nguyên nhân có thể đến muộn hoặc không nhận được thông báo và cách thiết kế ứng dụng Java tránh phụ thuộc sai vào notifications.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt *expiration deadline*, key hết hạn về mặt logic và sự kiện `expired`.
2. Giải thích cơ chế **passive/lazy expiration** và **active expiration** của Redis.
3. Cấu hình `notify-keyspace-events` và đăng ký đúng `__keyevent@N__:expired` / `__keyspace@N__:<key>`.
4. Phân biệt các sự kiện `expire`, `expired`, `del` và `evicted`.
5. Hiểu tác động của TTL, `PTTL`, `PERSIST`, `SET`, Redis restart/failover và Cluster.
6. Giải thích vì sao Pub/Sub là **at-most-once/best-effort** chứ không phải một hàng đợi có ack/replay.
7. Chọn đúng cách thay thế khi cần deadline chính xác hơn, retry, audit hoặc xử lý bền vững.
8. Triển khai ví dụ người đăng ký trong Java Lettuce và checklist chẩn đoán.

## 2. Hai dòng thời gian phải được tách biệt

Giả sử một key được đặt TTL 3 giây lúc `t = 0`:

~~~text
t = 0 s     SET key value EX 3
t = 1 s     key còn hiệu lực
t = 3 s     đến deadline hết hạn theo thời gian Redis
t = 3.2 s   một lệnh truy cập key hoặc vòng active-expire xóa key
t = 3.2 s   Redis phát expired (nếu cấu hình thông báo phù hợp)
~~~

`3.2 s` trong ví dụ chỉ là **giá trị minh họa**, không phải mức trễ được Redis cam kết.

Điểm cốt lõi:

- **Deadline** là mốc thời gian mà key không còn được coi là hợp lệ.
- **Xóa key vật lý** có thể xảy ra khi Redis phát hiện nó đã quá hạn.
- **Thông báo `expired`** gắn với **thao tác Redis xóa key do expiration**, không được lập lịch phát cứng tại deadline.
- Sau đó, Pub/Sub còn có độ trễ đường mạng và thời gian xử lý ở listener Java.

Vì vậy:

\[
t_{\mathrm{event}}\ \text{có thể lớn hơn}\ t_{\mathrm{deadline}}.
\]

Trong kiến trúc, **đừng biến một quan sát trễ thường thấy thành giới hạn trên được bảo đảm**. Sự kiện có thể đến muộn đáng kể khi Redis đang có nhiều key hết hạn, server bận hoặc không có truy cập nào kích hoạt passive expiration.

## 3. Redis lưu deadline như thế nào?

Khi đặt:

~~~redis
SET lab:expire:clock value PX 2500
~~~

Redis quản lý một thời hạn hết hiệu lực của **key**; TTL được diễn giải dựa trên thời gian của server. Với Redis hiện đại, thời hạn hết hạn được quản lý theo thông tin thời gian tuyệt đối ở độ phân giải mili giây. **Không** nên hiểu rằng Redis tạo riêng một thread hoặc một timer chính xác cho **mỗi** key.

Kiểm tra:

~~~redis
TTL lab:expire:clock
PTTL lab:expire:clock
~~~

| Lệnh | Phản hồi | Ý nghĩa |
|---|---|---|
| `TTL key` | Số nguyên không âm | Thời gian sống còn lại, đơn vị giây |
| `PTTL key` | Số nguyên không âm | Thời gian sống còn lại, đơn vị mili giây |
| `TTL/PTTL key` | `-1` | Key tồn tại nhưng **không có TTL** |
| `TTL/PTTL key` | `-2` | Key **không tồn tại** đối với thao tác |

`TTL` làm việc với đơn vị giây, nên không nên suy ra chính xác thời gian còn lại đến mili giây từ nó. `PTTL` chi tiết hơn nhưng **không có nghĩa** listener notification sẽ nhận sự kiện với độ trễ chính xác mili giây.

### Thời gian máy chủ vẫn có thể tác động

Deadline của Redis liên quan đến đồng hồ thời gian của hệ thống. Những biến động clock, restart, thay đổi máy chủ hoặc failover có thể ảnh hưởng cách xác định key đã quá hạn. Với logic nghiệp vụ yêu cầu deadline được audit, cần có trường `expiresAt` ở nguồn dữ liệu có thẩm quyền thay vì chỉ dựa vào một sự kiện Pub/Sub.

## 4. Passive expiration: key bị kiểm tra khi có lệnh truy cập

Redis có cơ chế **passive/lazy expiration**: khi một lệnh truy cập key có TTL đã quá hạn, Redis có thể nhận ra key không còn hợp lệ và xóa nó.

Ví dụ:

~~~redis
SET lab:expire:passive alive PX 1500
~~~

Sau khi đã qua deadline, một client gọi:

~~~redis
GET lab:expire:passive
~~~

Redis kiểm tra tình trạng hết hạn và thường trả **nil** thay vì trả lại giá trị đã quá hạn. Quá trình kiểm tra có thể dẫn tới xóa key và phát `expired` trên node có trách nhiệm xử lý expiration, nếu notifications được bật.

**Điểm dễ nhầm:** truy cập key có thể **kích hoạt** việc phát sự kiện, nhưng không có nghĩa Redis bắt buộc phải đợi ứng dụng truy cập mới xóa. Redis còn chạy cơ chế chủ động.

### Hệ quả vận hành

Hai key đặt TTL cùng thời điểm có thể có thời điểm phát `expired` khác nhau:

~~~text
Key A: được GET liên tục -> dễ bị phát hiện ngay sau deadline
Key B: không ai truy cập -> có thể đợi vòng active expiration
~~~

Tần suất truy cập có thể ảnh hưởng thời điểm quan sát notification. Không dùng thứ tự sự kiện hết hạn của hai key để suy ra chính xác thứ tự deadline nếu nghiệp vụ cần độ chính xác cao.

## 5. Active expiration: Redis chủ động lấy mẫu và dọn key quá hạn

Redis không để mọi key quá hạn nằm mãi trong bộ nhớ chỉ vì không có client truy cập. Nó có **active expiration**, chạy theo các chu kỳ/nỗ lực chủ động để tìm và xóa những key đã quá TTL.

Một mô hình khái niệm:

~~~mermaid
flowchart LR
    A["Key có TTL"] --> B{"Đã qua deadline?"}
    B -->|"Chưa"| C["Tiếp tục giữ"]
    B -->|"Đã"| D{"Được truy cập?"}
    D -->|"Có"| E["Passive expiration"]
    D -->|"Không"| F["Active expiration phát hiện"]
    E --> G["Xóa key"]
    F --> G
    G --> H["Phát expired nếu bật notifications"]
~~~

Sơ đồ mô tả **hai con đường phát hiện** chứ không phải thứ tự xử lý nội bộ cứng của Redis.

Redis có giới hạn công việc dành cho active expiration để không dành toàn bộ thời gian server cho quét TTL. Với nhiều key hết hạn cùng lúc hoặc Redis bận, một số key có thể bị xóa **sau deadline**.

### Active expiration không phải lịch hẹn đúng giờ

Không giả định Redis đặt một job scheduler độc lập cho từng TTL với độ chính xác 1 ms. Ngay cả `PX 1000` cũng chỉ đặt ngưỡng hết hạn theo ms; nó không bảo đảm callback Java nhận `expired` đúng 1.000 ms sau khi `SET` hoàn tất.

## 6. Sự kiện expired thực sự được tạo khi nào?

Quy tắc thiết kế:

> Sự kiện `expired` được tạo khi Redis **xóa key vì key đã hết hạn**, không phải tại thời điểm số TTL theo lý thuyết vừa chạm 0.

Điều này dẫn tới vài tình huống:

1. Key có TTL 2 giây nhưng listener nhận sự kiện sau hơn 2 giây.
2. Hai key có cùng TTL nhưng nhận event không đồng thời.
3. Key không được truy cập có thể được active expiration phát hiện muộn hơn một key hay được truy cập.
4. Nếu listener mất kết nối, sự kiện đã phát trong thời gian đó **không được Pub/Sub lưu lại** để phát bù.
5. Nếu key bị xóa trước deadline bởi `DEL`, đó là thao tác xóa thông thường, không phải một sự kiện `expired` của key.

Trong code ứng dụng, hãy tách:

~~~text
business deadline  -> nguồn dữ liệu có thẩm quyền
Redis key TTL      -> cơ chế làm key hết hiệu lực/làm sạch
expired event      -> tín hiệu best-effort rằng Redis đã dọn một key
~~~

**Đừng đảo thứ tự phụ thuộc** bằng cách lấy sự kiện đã dọn key làm chứng cứ duy nhất rằng deadline đã tới.

## 7. Keyspace notifications là gì?

Redis có thể phát các sự kiện Pub/Sub khi key được sửa, xóa, hết hạn hoặc bị loại bỏ do chính sách bộ nhớ. Chức năng này gọi chung là **keyspace notifications**.

Có hai họ channel:

**Keyspace notifications** tập trung vào tên key:

~~~text
__keyspace@<db>__:<key>
~~~

Payload là **tên sự kiện**, ví dụ `expired`.

**Keyevent notifications** tập trung vào tên sự kiện:

~~~text
__keyevent@<db>__:<event>
~~~

Payload là **tên key**, ví dụ `lab:expire:sample`.

| Loại | Channel ví dụ | Payload ví dụ |
|---|---|---|
| Keyspace | `__keyspace@0__:lab:expire:sample` | `expired` |
| Keyevent | `__keyevent@0__:expired` | `lab:expire:sample` |

Chỉ số `0` là logical database index, **không phải số shard**. Trong Redis Cluster, thường chỉ có database 0; nhưng đó không có nghĩa mọi node Cluster sẽ phát mọi sự kiện lên một channel chung.

### Khi nào dùng loại nào?

- Muốn nhận **mọi key hết hạn** trong một DB: nghe `__keyevent@0__:expired`.
- Muốn biết **các loại thay đổi của một key/prefix**: nghe pattern `__keyspace@0__:prefix*` cùng cờ thông báo phù hợp.
- Muốn lọc một prefix trên **keyevent**: phải kiểm tra payload của message ở phía ứng dụng, vì channel chỉ chứa tên event.

## 8. Cấu hình notify-keyspace-events

Mặc định, Redis thường **không bật keyspace notifications** để tránh chi phí không cần thiết. Kiểm tra trên Redis lab:

~~~redis
CONFIG GET notify-keyspace-events
~~~

Ví dụ phản hồi giá trị rỗng:

~~~text
notify-keyspace-events
""
~~~

Cấu hình dùng chuỗi ký tự cờ:

| Cờ | Ý nghĩa |
|---|---|
| `K` | Phát các channel dạng **keyspace** |
| `E` | Phát các channel dạng **keyevent** |
| `x` | Bật nhóm sự kiện **expired** |
| `e` | Bật nhóm sự kiện **evicted** |
| `g` | Bật những sự kiện thao tác key chung, ví dụ expire/del theo phân loại |
| `$` | Nhóm sự kiện String |
| `h` | Nhóm sự kiện Hash |
| `l` | Nhóm sự kiện List |
| `s` | Nhóm sự kiện Set |
| `z` | Nhóm sự kiện Sorted Set |
| `A` | Bí danh cho nhóm sự kiện phổ biến theo phiên bản, **không** thay thế `K`/`E` |

Muốn nghe riêng sự kiện `expired` qua keyevent:

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

Để nghe cả hai họ channel đối với expired:

~~~redis
CONFIG SET notify-keyspace-events KEx
~~~

Thứ tự ký tự thường không phải điểm quan trọng; phải có **ít nhất một trong `K` hoặc `E`** cùng nhóm event mong muốn. Chỉ bật `x` mà thiếu `K`/`E` có thể khiến không có thông báo nào được phát.

### Không thay cấu hình production một cách tùy tiện

`CONFIG SET notify-keyspace-events Ex` **thay giá trị cấu hình hiện tại**; nếu một dịch vụ khác đang dùng các loại event khác, việc thay bằng `Ex` có thể làm mất thông báo mà họ cần. Trên Redis production/managed service, cần quy trình thay đổi cấu hình, ACL, đánh giá tải và bảo toàn những cờ đã cần thiết.

Một số managed Redis hạn chế `CONFIG GET/SET`; phải dùng bảng cấu hình của nhà cung cấp hoặc thông số deployment.

## 9. Thực hành hai terminal: SUBSCRIBE kênh expired

Trên **Redis thử nghiệm** có quyền thay đổi cấu hình:

**Terminal A – bật notifications trước:**

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

**Terminal A hoặc B – mở một Redis CLI riêng và subscribe:**

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Giữ terminal listener này mở. Trong **terminal khác** kết nối tới **cùng Redis node và database**, tạo key có TTL:

~~~redis
SET lab:expire:demo hello EX 3
TTL lab:expire:demo
~~~

Sau deadline, khi Redis xóa key vì expiration, subscriber có thể nhận cấu trúc:

~~~text
channel: __keyevent@0__:expired
message: lab:expire:demo
~~~

**Kỳ vọng đúng:** có thể xuất hiện message `lab:expire:demo`, nhưng không đòi hỏi nó đến **chính xác** 3,000 giây sau `SET`. Nếu không thấy, kiểm tra cấu hình, node/DB, thời điểm bắt đầu subscribe, TTL còn hiệu lực và kết nối Pub/Sub.

### Vì sao phải subscribe trước?

Redis Pub/Sub **không replay** sự kiện cũ. Nếu key đã hết hạn và Redis đã phát message trước khi listener kết nối, listener mới sẽ không nhận lại event đó.

### Một kết nối Pub/Sub khác kết nối gửi GET/SET

Trong chế độ subscribed của RESP2, client thường chỉ được thực hiện một tập lệnh liên quan subscription, không dùng bình thường như kết nối gửi GET/SET. Dùng **connection riêng** cho listener, còn producer dùng connection khác. Redis RESP3 có một số khả năng khác, nhưng không nên trộn lẫn cho ví dụ cơ bản.

## 10. Theo dõi keyspace thay vì keyevent

Nếu muốn nghe những sự kiện của các key có prefix `lab:expire:`, bật loại keyspace:

~~~redis
CONFIG SET notify-keyspace-events Kx
~~~

Sau đó:

~~~redis
PSUBSCRIBE __keyspace@0__:lab:expire:*
~~~

Khi `lab:expire:demo` hết hạn và Redis xóa key, message có dạng logic:

~~~text
pattern: __keyspace@0__:lab:expire:*
channel: __keyspace@0__:lab:expire:demo
message: expired
~~~

So với keyevent:

~~~text
keyevent:
  channel = __keyevent@0__:expired
  message = lab:expire:demo

keyspace:
  channel = __keyspace@0__:lab:expire:demo
  message = expired
~~~

Đây là hai cách biểu diễn **cùng loại sự kiện**, không phải hai thao tác hết hạn độc lập. Nếu bật `KEx` và subscribe cả hai, listener có thể nhận **hai notification đại diện cho cùng một lần xóa**. Không đếm chúng thành hai key đã hết hạn.

## 11. Các tên sự kiện dễ nhầm: expire, expired, del, evicted

Những tên gần giống nhau nhưng **thời điểm và nguyên nhân khác nhau**:

| Sự kiện | Khi nào phát sinh theo ngữ nghĩa Redis | Có tương đương `expired`? |
|---|---|---|
| `expire` | Khi lệnh đặt/thay TTL thành công theo nhóm sự kiện thao tác key | **Không** |
| `expired` | Khi Redis xóa key do thời hạn hết hiệu lực | **Có** |
| `del` | Khi key bị xóa bởi thao tác xóa tương ứng, ví dụ `DEL` | **Không** |
| `evicted` | Khi key bị loại do chính sách eviction dưới áp lực bộ nhớ | **Không** |

Ví dụ:

~~~redis
SET lab:expire:events value
EXPIRE lab:expire:events 10
~~~

Việc `EXPIRE` **đặt deadline** không có nghĩa key đã bị xóa. Một subscriber chỉ nghe `expired` sẽ không coi sự kiện `expire` là “key hết hạn”.

~~~redis
DEL lab:expire:events
~~~

Lệnh trên chủ động xóa key và thường tạo sự kiện `del` khi loại notification tương ứng được bật, không phải `expired`.

### EXPIRE với thời gian không dương

Khi yêu cầu expiry đã đến hoặc trong quá khứ (ví dụ TTL không dương), Redis có thể **xóa key ngay**, và theo tài liệu Redis loại thông báo tương ứng là `del` chứ không phải `expired`. Vì vậy:

~~~redis
EXPIRE lab:expire:events 0
~~~

không phải cách đáng tin để “ép Redis gửi `expired` ngay lập tức”. Các thao tác deadline trong quá khứ cần được xử lý như một trường hợp xóa tức thời có semantics riêng.

## 12. Những cách khiến key không tạo expired event

Key có thể đã từng có TTL nhưng về sau **không phát `expired`** vì:

1. `DEL` hoặc `UNLINK` đã xóa key trước deadline.
2. `PERSIST` đã gỡ TTL nên key không còn deadline.
3. `SET` ghi đè một String key mà không giữ TTL theo ngữ nghĩa tương ứng.
4. `EXPIRE`/`PEXPIRE` được gọi lại làm thay đổi deadline.
5. Redis loại key do eviction trước khi nó hết hạn.
6. Instance bị restart/failover, event đã phát khi subscriber offline, hoặc node khác sở hữu key.
7. Notifications chưa bật hoặc caller subscribe sai loại channel, DB, node.

Không nhận được `expired` **không chứng minh** rằng key vẫn còn tồn tại; cũng không chứng minh deadline chưa đến.

### Khi overwrite reset TTL

~~~redis
SET lab:expire:reset old EX 10
SET lab:expire:reset new
TTL lab:expire:reset
# -1 nếu key tồn tại mà không còn expiry
~~~

Ứng dụng cần kiểm tra contract của lệnh ghi, đặc biệt khi sử dụng `SET ... KEEPTTL` hoặc những thao tác cập nhật cấu trúc giữ lại TTL. Đừng thiết kế listener mặc định key chắc chắn sẽ hết hạn nếu luồng khác có thể gỡ hoặc gia hạn TTL.

## 13. TTL áp dụng cho key, không phải tất cả field/member độc lập

Ví dụ:

~~~redis
HSET lab:expire:hash a 1 b 2
EXPIRE lab:expire:hash 60
~~~

Đây là **TTL của cả Hash key**, nên hết hạn sẽ làm cả cấu trúc biến mất. Tương tự, Redis Streams/List/Set được gắn `EXPIRE` ở cấp key thì toàn bộ key bị hết hạn.

Một số phiên bản Redis mới hỗ trợ **expiration ở mức field của Hash** với tập lệnh riêng; không suy rằng keyspace notification `__keyevent@0__:expired` cho cả key là hợp đồng tương đương với sự kiện hết hạn của từng field. Muốn dùng field-level TTL hoặc notifications chuyên biệt, phải xác minh phiên bản và ngữ nghĩa từng lệnh.

### Trường hợp tài liệu JSON

Nếu Redis có RedisJSON và một tài liệu JSON được lưu ở key có TTL, `expired` vẫn là sự kiện hết hạn **key Redis**. Nó không chứa JSONPath của field đã mất hay bản chụp giá trị trước khi xóa.

## 14. Sự kiện expired chỉ cho biết tên key, không chứa value đã mất

Khi subscriber keyevent nhận:

~~~text
__keyevent@0__:expired
lab:session:demo
~~~

value của key có thể **đã bị xóa**:

~~~redis
GET lab:session:demo
# (nil)
~~~

Không thể suy ra:

- Chủ sở hữu phiên đăng nhập là ai, nếu thông tin đó chỉ nằm trong value đã xóa.
- Lý do nghiệp vụ hết hạn, nếu không có metadata khác.
- Thời điểm deadline chính xác của key, nếu chỉ nhìn thời gian nhận message.
- Giá trị trước khi key bị xóa, vì payload không chứa snapshot value.

Nếu ứng dụng muốn làm việc dựa trên metadata, có thể:

- Lưu dữ liệu có thẩm quyền bên ngoài key tự hết hạn.
- Ghi một record sự kiện bền vững trước deadline, kèm thông tin cần xử lý.
- Sử dụng tên key có cấu trúc **không lộ PII** để xác định loại resource, nhưng không coi đây là thay thế đầy đủ cho database.
- Dùng một mô hình scheduler/queue khác khi phải đọc payload và retry.

**Không nhét email, token, số điện thoại hoặc thông tin nhạy cảm vào tên key** chỉ để listener đọc được từ `expired`.

## 15. Pub/Sub là giao hàng best-effort, không có replay

Redis Pub/Sub truyền message tới client đang subscribe và kết nối phù hợp **tại thời điểm phát**. Với một subscriber:

~~~text
T0: key hết hạn, Redis phát expired
T1: subscriber mất mạng
T2: subscriber kết nối lại
~~~

Nếu subscriber không online lúc message được phát, Redis không giữ message đó trong Pub/Sub để giao lại như một hàng đợi bền vững.

Đặc điểm:

- Không có **consumer group**, **ack**, **pending list** hay **redelivery** mặc định.
- Không đọc lại lịch sử bằng một cursor như Redis Streams.
- Không có đảm bảo giao chính xác một lần.
- Một subscriber xử lý chậm có thể bị ảnh hưởng bởi buffers, output limits hoặc disconnect.
- Khi listener restart, khoảng thời gian bị gián đoạn có thể có event đã biến mất vĩnh viễn khỏi kênh.

Redis mô tả ngữ nghĩa truyền Pub/Sub theo hướng **at-most-once**: message đã phát không được lưu lại để gửi lại cho client. Do đó, dù TTL chính xác tuyệt đối, notification vẫn **không** thể thay thế scheduler có retry/ack trong các quy trình quan trọng.

## 16. Phân biệt “event đến muộn” và “event bị mất”

Hai hiện tượng thường bị gộp thành “Redis không hoạt động”:

**Đến muộn:**

~~~text
deadline: 10:00:00
key bị Redis xóa: 10:00:03
listener nhận: 10:00:03.010
~~~

Subscriber có thể nhìn thấy message, nhưng thời điểm event **trễ** so với deadline.

**Bị mất đối với subscriber:**

~~~text
deadline: 10:00:00
Redis xóa và phát: 10:00:01
subscriber disconnect: 09:59:59..10:00:05
subscriber reconnect: 10:00:05
~~~

Không có replay. Subscriber không thể hỏi “gửi lại mọi expired từ 10:00 đến 10:05” bằng `SUBSCRIBE`.

### Chẩn đoán phải hỏi đúng câu

- Notifications có được cấu hình **trước khi key hết hạn**?
- Key có thực sự bị Redis xóa do expiration, hay bị `DEL`/eviction?
- Subscriber có online đúng thời điểm và đúng node không?
- Redis có bị quá tải, khiến active expiration đến muộn?
- Key có bị gia hạn TTL hoặc làm mất TTL không?

Chỉ so timestamp của `SET EX` và callback Java là chưa đủ để phân loại nguyên nhân.

## 17. Sự kiện phát ra không nhất thiết theo thứ tự deadline

Ví dụ:

~~~text
Key A: deadline 10:00:00.000
Key B: deadline 10:00:00.100
~~~

Nếu Redis phát hiện B theo thao tác truy cập rồi mới phát hiện A trong active expiration, subscriber có thể quan sát **B trước A** dù A có deadline sớm hơn.

Vì thế, không dùng thứ tự `expired` để:

- Cấp số thứ tự đơn hàng.
- Kết luận A luôn hết hạn trước B trong một lịch trình có kiểm toán.
- Chứng minh một giao dịch đã phải được xử lý theo thứ tự nghiệp vụ.
- Đồng bộ trạng thái giữa hai shard theo một total order.

Nếu cần thứ tự chính xác, lưu **deadline và sequence nghiệp vụ** ở một nguồn có thẩm quyền, rồi worker quyết định theo quy tắc có thể kiểm tra.

## 18. Khi có nhiều key hết hạn cùng lúc

Ứng dụng có thể tạo nhiều key cùng TTL:

~~~text
Mỗi giây: 50.000 session keys có EX 3600
Đúng 1 giờ sau: lượng lớn key tới deadline gần nhau
~~~

Redis có thể phải xử lý lượng expiration lớn. Active expiration tiêu tốn CPU và các notification cũng làm tăng công việc Pub/Sub. Nếu hàng chục nghìn subscriber đều nghe một pattern rộng, cần tính thêm chi phí phân phát message và buffer từng client.

### Không tối ưu bằng cách nghe mọi event mặc định

~~~redis
CONFIG SET notify-keyspace-events KEA
~~~

Đây là một ví dụ cấu hình **rộng** trong những phiên bản hỗ trợ, không phải lựa chọn mặc định tốt cho production. Nếu chỉ cần expired keyevent thì `Ex` thường đủ, rẻ và rõ hơn.

Hệ thống cần đánh giá:

1. Số lượng key hết hạn/giây trong giờ cao điểm.
2. Số subscriber nghe mỗi loại event.
3. CPU, memory của Redis, output buffer và network.
4. Độ trễ callback Java và sức chứa queue xử lý.
5. Mức độ mất sự kiện chấp nhận được nếu subscriber overload.

Notification là công cụ quan sát hữu ích, nhưng bật quá rộng có thể tăng tải khi hệ thống vốn đang gặp áp lực.

## 19. Redis Cluster: notification gắn với từng node

Redis Cluster chia key theo **hash slot**. Keyspace notifications **không được phát như một luồng toàn cục được tự động gom từ mọi node** để một subscriber trên một node thấy hết.

Ví dụ:

~~~text
Redis Cluster
   node A: session:{tenant1}:...
   node B: session:{tenant2}:...
   node C: session:{tenant3}:...
~~~

Nếu listener subscribe `__keyevent@0__:expired` chỉ tại node A, nó **không thể mặc định** nhận sự kiện hết hạn xảy ra trên B và C.

### Thiết kế subscriber trong Cluster

- Xác định node primary chịu trách nhiệm các slot/keys cần quan sát.
- Thiết lập subscription phù hợp tới những node có trách nhiệm, không chỉ một endpoint tùy ý.
- Theo dõi topology, reshard và failover; xử lý reconnect và thay đổi node.
- Giữ cấu hình notify-keyspace-events tương thích trên các node cần theo dõi.
- Chấp nhận rằng **thời gian đổi topology có thể tạo khoảng trống quan sát** vì Pub/Sub không replay.

Sharded Pub/Sub trên Redis Cluster là một cơ chế Pub/Sub chuyên biệt khác; **không** được suy luận rằng các keyspace notifications thông thường tự chuyển thành một hệ thông báo hết hạn hợp nhất/chuyển tiếp theo shard để dùng như lịch toàn cụm.

## 20. Replication, primary và failover

Redis replication thường **bất đồng bộ**. Primary chịu trách nhiệm điều phối expiration của dữ liệu, và replicas có các quy tắc riêng để giữ tính nhất quán khi nhận thay đổi/expiration.

Trong một số phiên bản và cấu hình, thông báo `expired` được phát trên node thực hiện expiration; một subscriber gắn replica **không nên giả định** sẽ nhìn thấy bộ sự kiện giống primary chỉ vì replica có cùng key.

Khi failover:

~~~text
primary A        -> phát expired trước khi failover
replica B        -> được nâng thành primary
listener         -> reconnect chậm / vẫn nghe A
~~~

Kết quả có thể là mất notification quan trọng đối với subscriber, trong khi trạng thái keyspace sau failover còn phụ thuộc mức replication/persistence.

**Không hứa rằng subscriber gắn “một Redis endpoint” sẽ nhận đầy đủ mọi `expired`**. Phải kiểm tra hành vi trong deployment mục tiêu, thiết kế reconnect/topology handling và giữ một nguồn dữ liệu khác cho hành động cần bảo đảm.

## 21. Redis restart và dữ liệu đã quá hạn trong thời gian offline

Giả sử Redis được cấu hình lưu bền, có một key với deadline 10:00:00:

~~~text
09:59:00   Redis lưu key có TTL.
09:59:30   Redis dừng.
10:00:00   Deadline qua khi Redis không hoạt động.
10:02:00   Redis khởi động lại từ dữ liệu persistence.
~~~

Redis phải tái đánh giá key đã quá hạn trong quá trình khôi phục/vận hành. Nhưng một listener Pub/Sub không thể dựa vào tình huống này để chắc chắn nhận **một** sự kiện `expired` cho mỗi key từng vượt deadline khi server offline.

### Điều gì có thể xảy ra?

- Key đã quá hạn không còn hợp lệ khi Redis trở lại.
- Redis có thể loại dữ liệu quá hạn trong quá trình nạp/kiểm tra.
- Listener thường đang disconnect hoặc chưa subscribe lúc server chưa hoạt động.
- Notification Pub/Sub không được persistence như một nhật ký sự kiện để phát bù.

Vì vậy, với một workflow cần hành động sau deadline, phải có **cơ chế đối soát khi startup/reconnect** từ deadline có thẩm quyền, thay vì hỏi Redis “hãy replay các expired event đã xảy ra khi offline”.

## 22. Pub/Sub notification khác Redis Streams

Hai cơ chế đều có thể chuyển thông tin tới ứng dụng, nhưng hợp đồng rất khác:

| Tiêu chí | Keyspace notifications + Pub/Sub | Redis Streams |
|---|---|---|
| Nguồn sự kiện | Redis tự phát khi thao tác với key | Producer chủ động `XADD` một entry |
| Dữ liệu trong message expired | Chủ yếu tên key hoặc tên event | Field/value do producer lưu |
| Giữ lịch sử để đọc lại | **Không** | Có, tùy retention/persistence |
| Cursor đọc | Không | Có ID entry |
| Consumer group, pending, ack | Không | `XREADGROUP` / `XACK` và cơ chế liên quan |
| Đảm bảo phát đúng deadline | **Không** | Streams cũng không tự là scheduler |
| Thích hợp | Telemetry, invalidation best-effort | Event bền hơn, retry và backfill |
| Giới hạn | Mất event khi offline, thời điểm expiry không chính xác | Cần quản lý retention, ack, replay, idempotency |

**Điểm quan trọng:** chỉ chuyển từ Pub/Sub sang Streams **không** khiến một deadline tự biến thành job đúng giờ. Nếu không có producer đáng tin để `XADD` khi tới hạn, Streams không tự sinh entry tương ứng. Phải kết hợp với nguồn deadline và worker/scheduler phù hợp.

### Không gọi PUBLISH để phát lại expired như thể đó là thật

Nếu ứng dụng lỡ một sự kiện, việc tự `PUBLISH __keyevent@0__:expired key` sau reconnect có thể gây nhầm giữa **notification Redis phát thật** và message ứng dụng tự tạo. Nếu cần sự kiện nghiệp vụ đáng tin, hãy dùng channel/Stream và schema sự kiện **riêng** do ứng dụng sở hữu.

## 23. Đối chiếu với client-side caching và invalidation

Redis có cơ chế **client-side caching với CLIENT TRACKING**, cho phép server gửi tín hiệu invalidation tới client đang cache key. Mục đích là giảm nguy cơ dùng cache local cũ sau khi key thay đổi.

Đừng nhầm:

~~~text
Keyspace notification:
    __keyevent@0__:expired

Client tracking invalidation:
    thông báo cho những key mà client tracking quan tâm
~~~

Chúng có **mô hình đăng ký, payload, kết nối và chính sách khác nhau**. Bật `notify-keyspace-events Ex` không mặc nhiên bật tracking cho client; bật tracking cũng không biến `expired` thành một lịch sử sự kiện bền vững.

Khi ứng dụng vừa dùng local cache vừa nghe expiration, cần thiết kế:

- Invalidation của local cache theo hợp đồng tracking.
- TTL local bảo vệ khi tracking bị gián đoạn.
- Quy tắc reset/rebuild cache sau reconnect.
- Không dựa vào một expired event để chứng minh mọi cache client đã được làm sạch.

## 24. Khi nào expired notifications phù hợp?

Các use case phù hợp thường có đặc điểm **mất một vài event không làm mất tính đúng đắn của hệ thống**:

1. **Quan sát và đo lường best-effort:** dashboard thống kê key được Redis dọn, với ghi chú số liệu không đầy đủ tuyệt đối.
2. **Gợi ý làm sạch cache phụ:** một notification nhắc dịch vụ kiểm tra lại cache, nhưng còn cơ chế TTL hoặc đối soát.
3. **Thông báo giao diện không quan trọng:** cập nhật trạng thái UI sớm hơn, trong khi các request đọc trạng thái thật vẫn kiểm tra nguồn có thẩm quyền.
4. **Tối ưu hóa bổ sung:** nếu nhận event thì làm sớm, nếu không nhận vẫn có một scheduler/cleanup định kỳ khác.

Ví dụ session:

~~~text
Redis session key hết hạn
       |
       +--> Expired event -> WebSocket "session may be expired"
       |
       +--> Request API tiếp theo phải tự kiểm tra session/expiry
~~~

Không dùng thông báo này làm nguồn duy nhất để **thu hồi quyền truy cập**. Middleware xác thực phải từ chối session quá hạn khi xử lý request, ngay cả nếu không có subscriber nào online.

## 25. Khi nào không nên dùng expired event làm trigger chính?

Không nên dùng duy nhất `expired` cho những hành động có hệ quả bền vững:

- Thu tiền hoặc hoàn tiền vào một deadline.
- Chuyển trạng thái đơn hàng sang “hủy” mà hệ thống cần audit chính xác.
- Giao lại công việc cho worker khác sau lease timeout nếu bỏ lỡ một lần sẽ làm mất job.
- Thực hiện nghĩa vụ tuân thủ với thời gian xử lý nghiêm ngặt.
- Gửi email bắt buộc và yêu cầu retry/ack.
- Xóa dữ liệu khỏi nhiều hệ thống cần xác nhận hoàn tất.
- Ghi ledger hoặc quyết định ownership của tài nguyên có giá trị cao.

### Vì sao TTL không đủ?

Một key không còn hiệu lực trong Redis chỉ là **trạng thái bộ nhớ/cache**. Nó không phải một cam kết rằng:

~~~text
deadline đã xảy ra
  => subscriber đã nhận event
  => business worker xử lý thành công
  => database đã commit
  => side effect được audit
~~~

Chuỗi suy luận này **không được Redis Pub/Sub bảo đảm**.

## 26. Thiết kế deadline có thẩm quyền

Khi deadline quan trọng, lưu nó như **dữ liệu nghiệp vụ**:

~~~json
{
  "reservationId": "r-102",
  "status": "PENDING",
  "expiresAt": "2026-11-29T10:15:00Z",
  "version": 3
}
~~~

Nguồn dữ liệu có thể là một database có transaction, đồng bộ với Redis tùy mô hình ứng dụng.

Khi một API cần quyết định reservation còn hợp lệ:

~~~text
if now >= expiresAt and status == PENDING:
    từ chối hành động không còn hợp lệ
~~~

Kiểm tra này không phải hệ thống scheduler hoàn chỉnh, nhưng **không phụ thuộc listener expired đã nhận message hay chưa**.

### Dùng Redis TTL làm cache/guard

Redis vẫn có ích:

- Cache reservation đang có hiệu lực để giảm tải database.
- Tự dọn key quá hạn.
- Giữ session ngắn hoặc token tạm thời.
- Phát notification best-effort để UI phản hồi sớm.

Deadline nghiệp vụ cần được xử lý theo nguồn có thẩm quyền và chính sách consistency đã chọn.

## 27. Scheduler với Sorted Set: ZSET theo deadline

Khi muốn biết **những job đã tới hạn**, có thể dùng Sorted Set:

~~~text
Key: schedule:reservation:deadlines
Member: reservationId
Score: expiresAt theo Unix milliseconds
~~~

Thêm một job ví dụ:

~~~redis
ZADD lab:schedule:deadlines 1795947300000 r-102
~~~

Điểm mạnh: score biểu diễn deadline, nên worker có thể hỏi những entry có score **không vượt quá thời gian hiện tại**. Giá trị timestamp ở ví dụ chỉ là số minh họa; ứng dụng thực cần tính mốc Unix milliseconds từ chính deadline của job, không copy nguyên số này làm mốc hiện tại.

Pseudocode:

~~~text
nowMs = clock.nowMillis()
due = ZRANGEBYSCORE scheduleKey -inf nowMs LIMIT 0 100
for job in due:
    claim/process/ack with controlled state
~~~

### Vì sao ZSET không tự là queue bền vững?

Nếu hai worker cùng `ZRANGEBYSCORE`, chúng có thể cùng thấy một member. Nếu worker gọi `ZREM` trước khi xử lý rồi chết, job có thể mất khỏi lịch. Nếu xử lý rồi mới `ZREM` và chết giữa hai bước, job có thể bị xử lý hai lần.

Vì vậy cần:

- **Atomic claim** hoặc chuyển job sang trạng thái processing bằng script/transaction phù hợp.
- Lease có thời hạn, reclaim khi worker chết và retry có backoff.
- Idempotency khi thực hiện side effect.
- Lưu payload và deadline trong nguồn bền vững; ZSET có thể chỉ là một index nhanh.
- Chính sách persistence/replication, observability và cơ chế phục hồi.

**ZSET cung cấp cách truy vấn deadline; không tự giải quyết hoàn tất, ack và exactly-once.**

## 28. Kết hợp ZSET và Redis Streams

Một thiết kế nâng cao:

~~~mermaid
flowchart LR
    A["DB: job + expiresAt"] --> B["ZSET: deadline index"]
    B --> C["Scheduler: tìm job đến hạn"]
    C --> D["Claim có kiểm soát"]
    D --> E["XADD job event vào Stream"]
    E --> F["Consumer group"]
    F --> G["Xử lý idempotent"]
    G --> H["Commit trạng thái + ACK"]
    A --> I["Job reconciliation khi restart"]
    I --> B
~~~

Ưu điểm:

- ZSET hỗ trợ tìm job đến hạn.
- Streams hỗ trợ lưu thông điệp với ID, consumer group và cơ chế ack/pending.
- Database giữ state nghiệp vụ và deadline.
- Worker có thể retry và đối soát khi mất kết nối.

Nhưng phải thiết kế rõ **atomic boundary** khi chuyển từ ZSET sang Stream. Trong Redis Cluster, thao tác đa-key/scripting có ràng buộc cùng hash slot. Nếu database và Redis cùng tham gia, không có transaction nguyên tử xuyên hai hệ thống chỉ bằng một script Redis; cần outbox hoặc một giao thức phục hồi.

## 29. So sánh ba chiến lược theo độ tin cậy và độ chính xác

| Chiến lược | Khi nào làm công việc? | Có replay? | Thích hợp |
|---|---|---|---|
| `expired` Pub/Sub | Khi Redis thực sự xóa key và listener nhận được | **Không** | Gợi ý, cache cleanup best-effort |
| Poll deadline từ ZSET | Khi worker kiểm tra và phát hiện score <= now | Tùy thiết kế claim/retry | Scheduler nhẹ cần thiết kế cẩn thận |
| Database job table + worker/outbox | Theo deadline và chu kỳ xử lý được quản lý | Có thể, nếu lưu state/audit | Workflow quan trọng, yêu cầu phục hồi |
| Scheduled job framework chuyên dụng | Theo cơ chế scheduling/lease của framework | Tùy framework | Công việc có retry, quota, giám sát |

**Không cơ chế phân tán nào bảo đảm callback sẽ được thực thi ở chính xác một thời điểm vật lý** bất chấp downtime, network partition, scheduling pause và clock skew. Nếu yêu cầu giới hạn trễ tối đa, phải chọn kiến trúc có SLA vận hành, giám sát trễ và chiến lược xử lý vi phạm.

### Hai vai trò khác nhau của Redis TTL

**TTL như một quy tắc hợp lệ:** sau deadline, GET không còn cung cấp value như một session hợp lệ. Đây là chức năng Redis được thiết kế để hỗ trợ.

**TTL như một đồng hồ kích hoạt job:** giả định Redis sẽ phát một event đúng deadline để một worker chạy chắc chắn. Đây là điều Redis **không cam kết**.

## 30. Java Lettuce: subscriber nghe expired trên Redis standalone

Ví dụ Java 17+ dùng Lettuce. Cần một Redis lab đã bật `notify-keyspace-events Ex` và producer khác tạo các key `lab:expire:*` có TTL. Để tránh làm nặng Netty listener callback, message được đưa qua một **queue có giới hạn** rồi xử lý ở luồng demo.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class RedisExpiredListenerDemo {
    private static final String CHANNEL = "__keyevent@0__:expired";
    private static final String KEY_PREFIX = "lab:expire:";

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(1024);
        AtomicLong dropped = new AtomicLong();

        try (StatefulRedisPubSubConnection<String, String> connection =
                 client.connectPubSub()) {

            connection.addListener(new RedisPubSubAdapter<String, String>() {
                @Override
                public void message(String channel, String key) {
                    if (!CHANNEL.equals(channel) ||
                        !key.startsWith(KEY_PREFIX)) {
                        return;
                    }

                    // Callback phải nhanh, không gọi SQL/HTTP trong đây.
                    if (!queue.offer(key)) {
                        dropped.incrementAndGet(); // Truyền best-effort
                    }
                }
            });

            // Một connection Pub/Sub chuyên dụng.
            connection.sync().subscribe(CHANNEL);
            System.out.println("Listening for 30 seconds...");

            long until = System.nanoTime() +
                TimeUnit.SECONDS.toNanos(30);

            while (System.nanoTime() < until) {
                String key = queue.poll(500, TimeUnit.MILLISECONDS);
                if (key != null) {
                    // Chỉ log một key từ prefix lab.
                    System.out.println("Expired notification: " + key);
                    // Không coi đây là trigger thanh toán/job bắt buộc.
                }
            }

            System.out.println("Local queue drops: " + dropped.get());
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Cách chạy thử

1. Bật `CONFIG SET notify-keyspace-events Ex` trên Redis lab.
2. Chạy `RedisExpiredListenerDemo` để bắt đầu subscribe.
3. Trong terminal khác, gửi:

~~~redis
SET lab:expire:java-a first EX 2
SET lab:expire:java-b second PX 2500
~~~

4. Quan sát callback xuất hiện, có thể **không đúng** thời điểm 2.000 hoặc 2.500 ms.
5. Thử dừng subscriber trước khi key hết hạn, rồi chạy lại sau vài giây: **không có phát bù**.

### Những hạn chế của ví dụ

- Demo kết nối Redis **standalone**; Cluster cần quản lý subscriptions theo node/topology.
- `queue.offer` có thể trả false khi hàng đợi đầy; đếm `dropped` ở đây chỉ thấy **drop tại JVM**, không thấy sự kiện đã mất trước khi listener nhận.
- Không bảo đảm queue được drain khi hết 30 giây; nó chỉ minh họa vòng đời listener.
- Không có kết nối TLS/ACL/timeout sản xuất.
- API Lettuce cần đối chiếu với phiên bản dependency thực tế.
- Trong production cần reconnect handling, metrics, bounded worker pools và một cơ chế **reconciliation** nếu tác động quan trọng.

### Vì sao callback không thực hiện thao tác nặng?

Nếu ngay trong `message(...)` lại gọi HTTP, SQL hoặc sleep, event loop của client có thể bị chặn, gây chậm đọc/giải mã thêm message và ảnh hưởng kết nối. Queue bounded và worker là mô hình an toàn hơn, nhưng **queue trong RAM vẫn không biến Pub/Sub thành durable messaging**.

## 31. Java: xác thực thời hạn bằng nguồn nghiệp vụ, không bằng callback

Ví dụ mô hình session/lease có deadline:

~~~java
import java.time.Clock;
import java.time.Instant;

public record Reservation(String id, Instant expiresAt, String status) {
    public boolean isStillValid(Clock clock) {
        return "PENDING".equals(status) &&
               Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

Ứng dụng kiểm tra `expiresAt` ở nơi thích hợp khi quyết định có chấp nhận request hay không. Nếu Redis cache còn key, kiểm tra cache có thể giúp giảm round trip; nếu event `expired` không đến, **deadline vẫn có nghĩa nghiệp vụ**.

### Clock ở đâu mới là nguồn có thẩm quyền?

Java và Redis có thể không dùng đồng hồ hoàn toàn giống nhau. Hãy xác định:

- Ai tạo `expiresAt`?
- Sử dụng UTC/Unix milliseconds hay format ISO-8601 để tránh lệch múi giờ?
- Độ lệch đồng hồ giữa service và datastore được giám sát ra sao?
- Khi đồng hồ không tin cậy, quy tắc xử lý đúng là gì?

Không dùng `System.currentTimeMillis()` ở nhiều node chưa đồng bộ để tạo mốc thời gian cho nghiệp vụ yêu cầu độ chính xác rất cao mà thiếu chính sách clock consistency.

## 32. Quan sát độ trễ event bằng deadline độc lập

Muốn đo độ lệch thời điểm, cần biết deadline dự kiến **trước khi value mất**. Ví dụ dùng một bảng/record riêng để giữ:

~~~text
keyId:        lab:expire:trial-1
createdAt:    10:00:00.000 UTC
deadline:     10:00:02.000 UTC
receivedAt:   10:00:02.135 UTC
~~~

Chênh lệch quan sát:

\[
\Delta t=t_{\mathrm{receivedAt}}-t_{\mathrm{deadline}}=135\text{ ms}.
\]

Số `135 ms` chỉ là ví dụ, không phải cam kết từ Redis.

### Phân tích chênh lệch

\[
\Delta t\approx
\text{trễ phát hiện hết hạn}
+\text{trễ truyền notification}
+\text{trễ nhận/xử lý ở Java}
+\text{sai số clock}.
\]

Một listener không tự biết thành phần nào chiếm phần lớn trễ. Nếu cần phân tách, phải có instrumentation phù hợp ở Redis, network và client.

### Metric nên theo dõi

- `expired_notifications_received_total`: số message mà listener thực nhận.
- `expired_notification_lag_ms`: độ trễ dựa trên deadline đã ghi (khi có).
- `subscriber_reconnect_total`: số lần kết nối lại.
- `subscriber_disconnected_seconds`: khoảng offline.
- `local_notification_queue_depth`: backlog tại Java.
- `local_notification_dropped_total`: message bị bỏ vì queue đầy.
- `keys_with_deadline_overdue_total`: job/key quá hạn theo nguồn có thẩm quyền.
- `reconciliation_repairs_total`: số trường hợp được khắc phục qua đối soát.

Không coi `expired_notifications_received_total` là số key đã hết hạn thực tế. Muốn biết tỷ lệ mất event, phải có nguồn/record độc lập để so sánh, không suy ra từ listener Pub/Sub đơn độc.

## 33. Công cụ chẩn đoán trên Redis lab

Các lệnh hữu ích:

~~~redis
CONFIG GET notify-keyspace-events
TTL lab:expire:demo
PTTL lab:expire:demo
TYPE lab:expire:demo
EXISTS lab:expire:demo
INFO stats
INFO clients
PUBSUB NUMSUB __keyevent@0__:expired
CLIENT LIST
~~~

Ý nghĩa:

| Lệnh | Hỏi điều gì? |
|---|---|
| `CONFIG GET notify-keyspace-events` | Đã bật đúng cờ event và channel chưa? |
| `TTL` / `PTTL` | Key còn bao lâu, không có expiry, hay không còn tồn tại? |
| `TYPE` / `EXISTS` | Key hiện có được Redis coi là tồn tại hay không? |
| `PUBSUB NUMSUB` | Có bao nhiêu subscriber trực tiếp cho channel trên node đang hỏi? |
| `CLIENT LIST` | Kết nối subscriber có còn ở node đó không? |
| `INFO clients` | Tải kết nối/client buffers tổng quan ra sao? |
| `INFO stats` | Một số counters liên quan đến expiration/eviction/traffic |

`PUBSUB NUMSUB` không tự chứng minh mọi ứng dụng đang nhận đúng message, không tính thay một cơ chế end-to-end acknowledgement và không phản ánh một cách toàn cục mọi node Cluster chỉ qua một endpoint.

**Cảnh báo:** chỉ dùng `CONFIG`, `CLIENT LIST` và các lệnh quan sát khác khi được cấp quyền. Không bật `MONITOR` trên instance tải lớn để bắt toàn bộ request, vì có thể tạo thêm tải và lộ dữ liệu nhạy cảm.

## 34. Phân loại nguyên nhân không nhận được expired

| Hiện tượng | Khả năng | Cách kiểm tra |
|---|---|---|
| Key qua deadline nhưng chưa thấy event | Redis chưa xóa key bằng active/passive expiration | Chờ/kiểm tra TTL và cơ chế expiration; không suy từ deadline thành callback tức thời |
| Không có event dù key đã biến mất | Notifications chưa bật hoặc subscriber offline | Kiểm tra cấu hình từ trước, connection/log reconnect |
| Subscriber nghe `__keyspace@0__:*` nhưng cấu hình `Ex` | Chỉ bật keyevent, chưa bật keyspace | Chọn `Kx` hoặc `KEx` theo nhu cầu |
| `SUBSCRIBE __keyevent@0__:expired` nhưng cấu hình chỉ `Kx` | Chưa bật họ keyevent | Bổ sung `E` khi được phép |
| Message sai tên DB | Subscriber ở `@0`, key ở DB khác | Kiểm tra `SELECT`, schema và kết nối |
| Chạy Cluster nhưng chỉ nghe một node | Node khác sở hữu key | Subscribe đúng node/topology |
| `DEL` trước deadline | Key bị xóa chủ động | Quan sát loại sự kiện `del` nếu được bật, xem audit ứng dụng |
| `SET` ghi đè làm TTL mất | Key không còn expiry | Kiểm tra `TTL = -1`, write path |
| `PERSIST` loại TTL | Key không bao giờ expired theo deadline cũ | Rà lệnh thay đổi expiry |
| Event `evicted` bị hiểu nhầm `expired` | Áp lực maxmemory | Kiểm tra eviction policy và thống kê |
| Java callback chậm | Xử lý nặng trong Pub/Sub callback | Chuyển sang bounded queue/worker |
| Listener reconnect sau sự cố | Event đã phát khi offline | Đối soát nguồn deadline, không đợi replay |

Nếu key đã không tồn tại, gọi `GET`/`EXISTS` nhiều lần cũng không tái tạo notification cũ. **Không cố sửa mất event bằng polling một key đã mất và mong Redis gửi lại event.**

## 35. Bài thực hành A — xác nhận channel keyevent

Trên Redis lab:

~~~redis
CONFIG SET notify-keyspace-events Ex
~~~

Mở terminal listener:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Terminal producer:

~~~redis
SET lab:expire:exercise-a hello EX 2
~~~

**Câu hỏi:** channel và payload của sự kiện nhận được là gì?

**Đáp án:** channel `__keyevent@0__:expired`, payload là tên key `lab:expire:exercise-a`, không phải value `hello`.

**Quan sát:** ghi lại thời gian chạy `SET` và lúc subscriber nhận được event. Không kỳ vọng delta chính xác 2,000 ms.

## 36. Bài thực hành B — thử keyspace và keyevent song song

Trên Redis lab, bật:

~~~redis
CONFIG SET notify-keyspace-events KEx
~~~

Terminal A:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Terminal B:

~~~redis
PSUBSCRIBE __keyspace@0__:lab:expire:*
~~~

Terminal C:

~~~redis
SET lab:expire:exercise-b value EX 2
~~~

**Kỳ vọng:** khi Redis xóa key do expiration, hai subscriber có thể nhận **hai cách biểu diễn của cùng một expiration**. Không ghi thành hai “bản ghi hết hạn” trong cơ sở dữ liệu.

## 37. Bài thực hành C — EXPIRE khác expired

Trên Redis lab:

~~~redis
CONFIG SET notify-keyspace-events Egx
~~~

Mở hai listener:

~~~redis
SUBSCRIBE __keyevent@0__:expire
~~~

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Ở terminal producer:

~~~redis
SET lab:expire:exercise-c value
EXPIRE lab:expire:exercise-c 5
~~~

**Câu hỏi:**

1. Khi lệnh `EXPIRE` gán TTL thành công, event nào có thể phát ngay?
2. Khi key thực sự bị xóa do TTL qua hạn, event nào phát?

**Đáp án:** `expire` là sự kiện gán thời hạn (nhóm generic), còn `expired` là sự kiện xóa do expiration. Có thể có thời gian chờ giữa hai event, và listener chỉ nghe một loại sẽ không tự nhận loại kia.

## 38. Bài thực hành D — DEL và PERSIST ngăn expired

~~~redis
CONFIG SET notify-keyspace-events Egx
SET lab:expire:exercise-d value EX 10
PERSIST lab:expire:exercise-d
TTL lab:expire:exercise-d
~~~

**Kỳ vọng:** `TTL = -1`, key còn tồn tại nhưng không còn deadline; không có lý do để nhận `expired` theo TTL vừa được gỡ.

Thử key khác:

~~~redis
SET lab:expire:exercise-d2 value EX 10
DEL lab:expire:exercise-d2
~~~

**Kỳ vọng:** `DEL` chủ động xóa key và tạo loại event tương ứng `del` nếu bật, không phải `expired`.

## 39. Bài thực hành E — truy cập key sau deadline

Đảm bảo subscriber keyevent đang nghe:

~~~redis
SUBSCRIBE __keyevent@0__:expired
~~~

Ở terminal khác:

~~~redis
SET lab:expire:exercise-e value PX 1500
~~~

Sau khi đã qua khoảng thời gian lớn hơn 1,5 giây, thử:

~~~redis
GET lab:expire:exercise-e
~~~

**Câu hỏi:** nếu Redis đã chủ động dọn trước đó, GET có tạo **một event expired lần nữa** không?

**Đáp án:** không. Một key đã được xóa thì không phát expiration lặp lại chỉ vì client đọc tên key. Nếu key chưa được active-expiration dọn, truy cập có thể kích hoạt passive expiration, nhưng **không thể khẳng định chắc Redis sẽ đợi GET để phát**.

## 40. Bài thực hành F — subscriber offline

Các bước:

1. Bật `Ex` trên Redis lab.
2. Khởi động subscriber và nhận một event để kiểm tra cấu hình.
3. Ngắt subscriber.
4. Tạo `lab:expire:offline` với `EX 2` rồi đợi đủ lâu để Redis có thể xóa.
5. Kết nối subscribe lại sau vài giây.

**Câu hỏi:** Redis có phát lại notification trong thời gian listener offline không?

**Đáp án:** không; Pub/Sub không lưu lịch sử. Nếu nghiệp vụ cần xử lý sự kiện đã mất, phải lưu **deadline/job record** và đối soát, không chờ `SUBSCRIBE` phát bù.

## 41. Bài thực hành G — thiết kế luồng hết hạn session

Một hệ thống lưu:

~~~text
Redis key:
  session:{user}:token -> TTL 30 minutes

Frontend:
  muốn hiển thị "phiên đã hết hạn"

Backend:
  phải từ chối request sau deadline
~~~

**Hỏi:** backend có nên chỉ thu hồi quyền sau khi listener nhận `expired` không?

**Đáp án:** không. Backend xác thực session ở mỗi request theo trạng thái/expiry có thẩm quyền; expired notification có thể dùng để **gợi ý UI cập nhật sớm**. Nếu listener không online hoặc event đến muộn, backend vẫn từ chối phiên quá hạn.

**Nâng cao:** đề xuất cách tránh để user ID/token nhạy cảm xuất hiện trực tiếp trong channel payload.

## 42. Bài thực hành H — thiết kế hủy reservation có retry

Yêu cầu:

~~~text
Đơn hàng còn PENDING đến expiresAt
Sau deadline phải chuyển sang CANCELLED
Nếu worker chết, vẫn phải xử lý lại
Cần audit lý do và thời điểm hủy
~~~

**Câu hỏi:** chỉ dùng `SET reservation-key ... EX 300` và nghe expired có đủ không?

**Đáp án:** không. Thiết kế nên giữ `reservationId`, `status`, `expiresAt` trong nguồn bền vững; dùng worker quét deadline quá hạn, claim có kiểm soát, cập nhật trạng thái theo transaction/compare-and-set, và có idempotency/retry. Redis TTL có thể làm cache hoặc trigger gợi ý nhưng không thay thế state nghiệp vụ.

## 43. Bài thực hành I — nhiều node trong Redis Cluster

Giả sử key session thuộc ba primary node A, B, C. Một Java listener chỉ subscribe:

~~~text
__keyevent@0__:expired tại A
~~~

**Câu hỏi:** có thể khẳng định listener nhận toàn bộ event của B và C không?

**Đáp án:** không. Keyspace notifications theo node; phải xem xét subscribe các node liên quan, xử lý topology/failover và chấp nhận khoảng trống Pub/Sub. Nếu tất cả expiration là tác vụ bắt buộc, chuyển sang scheduler/event log có phục hồi thay vì cố coi các notifications là một feed toàn cục bền vững.

## 44. Bài thực hành J — phân tích độ trễ sau deadline

Một collector đo:

~~~text
Case 1:
  expiresAt = 10:00:00.000
  callback  = 10:00:00.150

Case 2:
  expiresAt = 10:00:00.000
  callback  = 10:00:08.000

Case 3:
  expiresAt = 10:00:00.000
  callback  = không có
~~~

**Câu hỏi:**

1. Case 1 có chứng minh Redis hứa thông báo trong 150 ms không?
2. Case 2 có chắc Redis xóa key trễ đúng 8 giây không?
3. Case 3 có chứng minh key vẫn tồn tại không?

**Đáp án:** cả ba đều **không**. Case 1 chỉ là quan sát một lần; case 2 gồm nhiều thành phần trễ và clock; case 3 có thể do subscriber offline, sai config/node hoặc key đã bị xóa theo đường khác. Cần deadline record và telemetry bổ sung để phân biệt.

## 45. Các hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “EX 5 nghĩa là callback chắc chắn chạy đúng 5 giây sau.” | Redis xác định TTL, nhưng `expired` phát lúc Redis **xóa key** do expiry, có thể trễ. |
| “Mỗi key có một timer chính xác chạy độc lập.” | Redis kết hợp passive và active expiration. |
| “TTL = 0 bắt buộc có ngay một notification.” | TTL không phải lịch callback; thời điểm xóa không được hứa chính xác. |
| “Hết hạn logic và phát sự kiện là cùng một thời điểm.” | Deadline và thời điểm phát hiện/xóa phải phân biệt. |
| “Bật x là đủ để nhận expired.” | Còn cần `K` và/hoặc `E`. |
| “Kx và Ex giống nhau.” | Keyspace chứa event trong payload; keyevent chứa tên key trong payload. |
| “expire và expired là cùng loại event.” | `expire` gắn với đặt TTL; `expired` gắn với xóa do hết hạn. |
| “DEL hoặc eviction cũng tạo expired.” | Chúng có loại sự kiện khác. |
| “PERSIST không ảnh hưởng lịch expired.” | PERSIST gỡ TTL, không còn deadline cũ. |
| “SUBSCRIBE sau deadline vẫn đọc lại được event.” | Pub/Sub không có replay. |
| “Từng message có ack và pending list.” | Đó không phải Redis Pub/Sub; Streams có mô hình riêng. |
| “Một subscriber trên Cluster nhận mọi expired từ mọi shard.” | Keyspace notifications mang tính node-local. |
| “Replica chắc chắn phát đúng những expired giống primary.” | Replication/expiration/failover có quy tắc riêng; không dựa vào giả định đó. |
| “Message expired có cả value đã bị xóa.” | Keyevent thường chỉ chứa **tên key**. |
| “Không nhận event nghĩa là key chưa mất.” | Có thể mất message, xóa theo đường khác hoặc sai node. |
| “EXPIRE 0 ép phát expired.” | Expiry tức thời có thể tạo `del`, không phải `expired`. |
| “Redis restart sẽ replay expired khi listener trở lại.” | Pub/Sub không lưu lịch sử để replay. |
| “Bật KEA miễn phí và an toàn trên mọi production.” | Nhiều notification/subscriber có chi phí CPU/memory/network. |
| “Redis Streams thay notification là scheduler hoàn chỉnh.” | Streams lưu event, nhưng vẫn cần nguồn tạo job khi đến hạn. |
| “ZSET score là deadline nên không cần xử lý retry.” | ZSET cần claim, ack, idempotency và khả năng phục hồi. |

## 46. Checklist triển khai và vận hành

- [ ] Đã phân biệt **deadline nghiệp vụ** với **thời điểm Redis xóa key** chưa?
- [ ] Use case có chấp nhận **best-effort và mất notification** không?
- [ ] Đã bật đúng `notify-keyspace-events` mà không làm mất cờ dịch vụ khác?
- [ ] Có đúng `K`/`E` và `x` cho loại channel đang subscribe?
- [ ] Đã phân biệt `expire`, `expired`, `del`, `evicted`?
- [ ] Subscriber có kết nối riêng, đăng ký trước lúc event phát?
- [ ] Có xử lý reconnect, timeout, Pub/Sub output buffer và bounded queue?
- [ ] Có chính sách khi local listener bỏ event vì queue đầy?
- [ ] Có chấp nhận rằng keyevent payload không chứa value đã xóa?
- [ ] Có tránh đưa token/PII vào tên key hoặc log message không?
- [ ] Khi key bị ghi đè, `PERSIST` hoặc `DEL`, hệ thống có hành vi đúng?
- [ ] Có kiểm tra `TTL`/`PTTL` và mã `-1`/`-2` trong chẩn đoán?
- [ ] Có xem xét **active/passive expiration** và tải expiration đồng thời?
- [ ] Với Redis Cluster, có theo dõi đúng primary nodes và topology change?
- [ ] Với failover, có chiến lược đối soát những việc có thể bị bỏ lỡ?
- [ ] Có đo độ trễ dựa trên deadline đã ghi, không chỉ timestamp callback?
- [ ] Những hành động quan trọng có nguồn `expiresAt`/job record **bền vững**?
- [ ] Nếu cần retry, có cơ chế claim/ack/idempotency thay Pub/Sub đơn thuần?
- [ ] Nếu dùng ZSET/Streams, đã giải quyết atomic move/claim và replay chưa?
- [ ] Có rate limit, ACL/TLS, giám sát và kế hoạch phục hồi?
- [ ] Đã thử tình huống subscriber offline, server restart và Redis Cluster failover trên lab?

## 47. Tổng kết

Redis keyspace notifications cho phép ứng dụng quan sát sự kiện `expired` thông qua Pub/Sub, nhưng **thời điểm phát sinh sự kiện không phải deadline TTL được bảo đảm**. Redis có thể phát hiện và xóa key quá hạn bằng **passive expiration** khi truy cập hoặc **active expiration** trong các chu kỳ dọn dẹp; notification được phát khi key thực sự bị xóa vì hết hạn. Vì vậy, một key đặt `EX 3` không đi kèm cam kết callback Java sẽ nhận được `expired` chính xác ba giây sau.

Để sử dụng đúng, cần bật cờ như `Ex` hoặc `Kx`, hiểu channel `__keyevent@N__:expired` khác `__keyspace@N__:<key>`, phân biệt `expire` với `expired`, và không nhầm deletion/eviction với expiration. Redis Pub/Sub **không có replay, ack hay consumer group**; listener offline, reconnect chậm, Redis Cluster nhiều node và failover đều có thể tạo khoảng trống thông báo.

**Khuyến nghị kiến trúc:** dùng expired notifications cho cache cleanup, UI hint và telemetry *best-effort*. Với deadline phải xử lý chắc chắn, lưu `expiresAt` ở nguồn có thẩm quyền và dùng scheduler có **claim, retry, idempotency, audit và reconciliation** (có thể dựa trên database, ZSET, Redis Streams hoặc một hệ thống job chuyên dụng). Đó là cách tận dụng Redis TTL để quản lý vòng đời key mà không nhầm nó với một bộ hẹn giờ công việc bền vững.

## Tài liệu tham khảo

- [Redis — Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — channel, cấu hình, cơ chế expiration, giới hạn Pub/Sub và Redis Cluster.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/) — thay TTL, ngữ nghĩa expire/del và tùy chọn điều kiện.
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/) và [PTTL](https://redis.io/docs/latest/commands/pttl/) — thời gian còn lại và mã `-1`/`-2`.
- [Redis — Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — at-most-once, subscribe và giới hạn replay.
- [Redis — Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — event log, cursor và consumer group.
- [Redis — ZRANGEBYSCORE](https://redis.io/docs/latest/commands/zrangebyscore/) — truy vấn các member theo score/deadline ở triển khai có hỗ trợ.
