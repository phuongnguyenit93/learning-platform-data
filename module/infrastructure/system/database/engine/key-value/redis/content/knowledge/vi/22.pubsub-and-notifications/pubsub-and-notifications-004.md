# Sharded Pub/Sub và điều kiện sử dụng trong Redis Cluster

Redis Pub/Sub cho phép một publisher phát thông điệp đến những client đang đăng ký nhận trên một channel. Cơ chế này phù hợp với thông báo tức thời, tín hiệu thay đổi cấu hình hoặc làm mới giao diện, nhưng **không phải hàng đợi bền vững**: một subscriber đang offline có thể bỏ lỡ thông điệp. Trong Redis Cluster, Pub/Sub truyền thống còn có một đặc điểm quan trọng: thông điệp được phổ biến ở phạm vi **toàn cluster**, tạo thêm lưu lượng giữa các node ngay cả khi phần lớn node không có subscriber liên quan.

Từ **Redis 7.0**, **Sharded Pub/Sub** đưa ra một mô hình khác: channel được ánh xạ vào **hash slot**, từ đó xác định **shard** chịu trách nhiệm truyền thông điệp. Subscriber đăng ký trên các node thuộc shard tương ứng; publisher gửi bằng `SPUBLISH` và subscriber dùng `SSUBSCRIBE`. Thay vì lan truyền tới mọi node trong cluster như global Pub/Sub, thông điệp được phân phối trong phạm vi shard phụ trách channel.

Bài thuộc chương **Pub/Sub và thông báo** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Bên cạnh cú pháp, chúng ta sẽ học cách chọn channel/hash tag, định tuyến Redis Cluster, xử lý resharding/failover, lập trình Java, ACL, đo hiệu năng và quyết định khi nào phải thay Sharded Pub/Sub bằng Redis Streams.

**Mục tiêu học tập:**

1. Giải thích Sharded Pub/Sub khác global Pub/Sub và Redis Streams như thế nào.
2. Sử dụng đúng `SSUBSCRIBE`, `SPUBLISH`, `SUNSUBSCRIBE` và các lệnh quan sát `PUBSUB SHARD*`.
3. Xác định hash slot của channel, quan hệ slot–shard và cách Redis client chọn node.
4. Thiết kế channel theo tenant/đơn hàng/partition mà không tạo hot shard.
5. Nhận diện đặc tính **at-most-once**, không lưu bền, không ACK, không replay.
6. Xây subscriber Java có reconnect/resubscribe, giám sát và phương án khôi phục khi bỏ lỡ notification.

## 1. Nhắc lại mô hình Pub/Sub truyền thống

Redis có ba nhóm vai trò:

- **Publisher** gửi message tới một channel.
- **Subscriber** đăng ký một hoặc nhiều channel để nhận message **khi đang kết nối**.
- **Redis server** phân phối thông điệp đến những subscriber đang hoạt động, không lưu mỗi thông điệp thành Redis key hay giữ backlog cho subscriber đã ngắt mạng.

Lệnh của global Pub/Sub:

```text
SUBSCRIBE channel [channel ...]
UNSUBSCRIBE [channel ...]
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern ...]
PUBLISH channel message
```

Ví dụ:

```bash
# Terminal A: để kết nối mở và chờ thông điệp.
redis-cli SUBSCRIBE lab:pubsub:004:global
```

```bash
# Terminal B: phát thông điệp.
redis-cli PUBLISH lab:pubsub:004:global "config-changed"
```

Nếu Terminal A vẫn kết nối và subscription hợp lệ, nó có thể nhận thông điệp. `PUBLISH` trả số lượng subscriber mà Redis xác định đã nhận fan-out của thông điệp tại thời điểm xử lý, **không phải số consumer đã xử lý nghiệp vụ thành công**.

### 1.1. Global Pub/Sub trong Cluster

Với cơ chế truyền thống, Redis Cluster phổ biến các thông điệp Pub/Sub ở phạm vi **toàn cluster** để các subscriber có thể nhận chúng bất kể node mà subscriber đang kết nối.

```mermaid
flowchart LR
    P["Publisher: PUBLISH updates"] --> A["Shard A"]
    A --> B["Shard B"]
    A --> C["Shard C"]
    A --> D["Shard D"]
    B --> S1["Subscriber tại B"]
    D --> S2["Subscriber tại D"]
    C --> X["Node không có subscriber"]
```

Đây là hình minh họa việc lan truyền toàn cụm, không mô tả mọi chi tiết giao thức cluster bus. Vấn đề về khả năng mở rộng là **node không cần message vẫn có thể phải tham gia việc lan truyền**, làm tăng chi phí khi số node và tốc độ phát thông báo lớn.

## 2. Sharded Pub/Sub là gì?

Sharded Pub/Sub giữ giao diện publish/subscribe theo thời gian thực nhưng **phân vùng channel** theo hash slot Redis Cluster.

```text
Sharded channel
    -> hash slot (0..16383)
        -> shard sở hữu slot
            -> node primary và các replica thuộc shard
                -> subscriber đang kết nối với shard này
```

Publisher dùng `SPUBLISH`; subscriber dùng `SSUBSCRIBE`. Redis chỉ lan truyền thông điệp sharded trong **shard sở hữu channel**, thay vì phát thông điệp tới tất cả các shard khác.

```mermaid
flowchart LR
    P["SPUBLISH orders:{tenant42:order7}:updates"] --> A["Shard A — owner của channel slot"]
    A --> SA["Subscriber tại primary A"]
    A --> RA["Subscriber tại replica của A"]
    B["Shard B"] --- NB["Không nhận broadcast này"]
    C["Shard C"] --- NC["Không nhận broadcast này"]
```

Khi ứng dụng có hàng nghìn notification channel, chia đều chúng trên nhiều shard có thể giảm lưu lượng giữa node và làm việc publish/subscribe phù hợp hơn với kiến trúc Redis Cluster. **Không có nghĩa mỗi message tự được sao chép tới mọi node hoặc được lưu lại để replay.**

### 2.1. Redis 7.0+ và điều kiện triển khai

Sharded Pub/Sub được giới thiệu trong **Redis 7.0**. Muốn dùng thực tế phải kiểm tra:

1. Redis server/bản phân phối hỗ trợ `SSUBSCRIBE`, `SPUBLISH` và `SUNSUBSCRIBE`.
2. ACL của tài khoản ứng dụng cho phép **các lệnh** và **channel** cần thiết.
3. Redis client, connector Java và proxy/managed service biết định tuyến **shard channel**; hỗ trợ global Pub/Sub **không tự bảo đảm** hỗ trợ sharded Pub/Sub.
4. Với Cluster, ứng dụng có thể xác định shard sở hữu slot, xử lý topology thay đổi và phục hồi subscription khi mất kết nối.
5. Có cơ chế giải quyết message bị bỏ lỡ nếu nghiệp vụ cần dữ liệu mới nhất hoặc không được phép mất sự kiện.

**Bằng chứng quan trọng nhất là bài kiểm thử end-to-end trên đúng môi trường/identity**, không chỉ việc nhìn thấy `redis_version` trong `INFO server`.

## 3. Ba lệnh chính: SSUBSCRIBE, SPUBLISH, SUNSUBSCRIBE

Cú pháp cơ bản:

```text
SSUBSCRIBE shardchannel [shardchannel ...]
SPUBLISH shardchannel message
SUNSUBSCRIBE [shardchannel ...]
```

| Lệnh | Vai trò | Đặc điểm |
| --- | --- | --- |
| `SSUBSCRIBE` | Đăng ký nhận message từ shard channel | Kết nối vào chế độ nhận thông điệp |
| `SPUBLISH` | Phát một message tới shard channel | Trả số subscriber nhận fan-out theo phạm vi tương ứng |
| `SUNSUBSCRIBE` | Bỏ đăng ký shard channel | Không xóa channel hay dữ liệu bền vững nào |

Các lệnh này **khác** `SUBSCRIBE`, `PUBLISH` và `UNSUBSCRIBE`. Redis phân biệt hai không gian subscription; cùng một chuỗi tên channel không biến chúng thành cùng luồng:

```text
SUBSCRIBE updates        <- nhận từ PUBLISH updates
SSUBSCRIBE updates       <- nhận từ SPUBLISH updates
```

**Không mặc định** `SPUBLISH updates` sẽ tới client chỉ gọi `SUBSCRIBE updates`. Tương tự, `PUBLISH updates` không thay thế `SPUBLISH updates` đối với subscriber sharded.

### 3.1. Không có SPSUBSCRIBE theo pattern

Global Pub/Sub có `PSUBSCRIBE pattern` để đăng ký theo mẫu tên channel. Sharded Pub/Sub không cung cấp một lệnh tương đương `SPSUBSCRIBE` để đăng ký mọi shard channel khớp pattern.

Nếu muốn nhận thông báo từ nhiều channel, ứng dụng phải **đăng ký chính xác những shard channel cần thiết** và tổ chức kết nối/routing theo shard. Không dùng `PSUBSCRIBE orders:*` rồi mong nhận message từ `SPUBLISH`.

### 3.2. Không tồn tại “tạo channel” theo kiểu CREATE

Pub/Sub channel không phải key Redis. Không cần `SET` hoặc `CREATE` để tạo channel trước khi publish:

- `SPUBLISH` có thể gửi tới một channel hiện chưa có subscriber; không có backlog tự lưu.
- `SSUBSCRIBE` đăng ký tên channel, không tạo bản ghi trong String/Hash/Stream.
- `DEL`, `EXPIRE` và `TTL` là lệnh quản lý **key**, không dùng để quản lý vòng đời từng thông điệp Pub/Sub.

## 4. Thực hành nhanh trên Redis 7+ chưa bật Cluster

Các lệnh Sharded Pub/Sub có thể được kiểm tra trên một Redis 7+ hỗ trợ chúng, kể cả khi chỉ có một server; lợi ích giảm lan truyền giữa các shard thể hiện rõ nhất trong Redis Cluster.

### 4.1. Terminal A: đăng ký shard channel

Mở một terminal và chạy:

```bash
redis-cli SSUBSCRIBE lab:spub:004:updates
```

Để terminal này mở. Khi đăng ký thành công, `redis-cli` hiển thị phản hồi xác nhận subscription, sau đó chờ message. Định dạng hiển thị phụ thuộc RESP và phiên bản client.

### 4.2. Terminal B: publish thông điệp

```bash
redis-cli SPUBLISH lab:spub:004:updates "version-2"
```

Terminal A sẽ nhận message nếu subscription còn hoạt động và thông điệp được chuyển tới node đúng. Trong môi trường lab một server và một subscriber, `SPUBLISH` thường trả số `1`.

Đọc phản hồi ví dụ:

```text
smessage
lab:spub:004:updates
version-2
```

Nội dung chỉ minh họa hình thức `smessage` mà client có thể biểu diễn. Không dùng văn bản định dạng trên làm parser cho giao thức RESP trong Java.

### 4.3. Bỏ đăng ký

Trong một phiên `redis-cli` tương tác vẫn giữ cùng kết nối:

```redis
SUNSUBSCRIBE lab:spub:004:updates
```

Nếu subscriber chạy bằng lệnh `redis-cli SSUBSCRIBE ...` độc lập và không có cách gõ thêm lệnh vào cùng phiên, có thể dừng phiên bằng Ctrl+C; việc đóng kết nối cũng kết thúc subscription.

Sau khi không còn subscriber, phát thêm thông điệp:

```bash
redis-cli SPUBLISH lab:spub:004:updates "version-3"
```

`SPUBLISH` có thể trả `0` khi không có subscriber được tính trong phạm vi shard. Điều đó **không khiến Redis lưu lại message để gửi khi subscriber trở lại**.

## 5. Shard channel được ánh xạ vào hash slot ra sao?

Redis Cluster có **16.384 hash slot**, đánh số từ `0` đến `16383`. Một Redis key được ánh xạ vào slot theo quy tắc băm của Cluster. **Sharded Pub/Sub áp dụng cùng quy tắc tính slot cho tên shard channel.**

```text
channel name -> hash slot -> owner shard
```

Ví dụ:

```text
events:{tenant42:order7}:status
events:{tenant42:order7}:payment
events:{tenant42:order8}:status
```

Hai channel đầu có cùng **hash tag** `{tenant42:order7}` nên cùng slot. Channel thứ ba có tag khác; không được mặc định cùng slot với hai channel đầu.

### 5.1. Hash tag và ngữ nghĩa phân vùng

Redis Cluster dùng nội dung trong cặp ngoặc nhọn `{...}` đầu tiên hợp lệ làm hash tag theo quy tắc key-slot. Với tên channel:

```text
orders:{tenant42:order7}:created
orders:{tenant42:order7}:updated
```

Hai tên được băm theo cùng phần `tenant42:order7`. Điều này có thể hữu ích nếu một nhóm subscriber chỉ xử lý thông báo theo một aggregate/đơn hàng và ta muốn các channel đó tập trung ở một shard.

**Không vì thế kết luận hai message trên hai channel được xử lý nguyên tử hoặc có thứ tự nghiệp vụ chung.** Hash tag chỉ xác định locality/routing; nó không tạo transaction hay thứ tự toàn cục.

### 5.2. Kiểm tra hash slot

Trong Redis Cluster được phép chạy lệnh quản trị:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order7}:created'
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order7}:updated'
redis-cli -p 7000 CLUSTER KEYSLOT 'orders:{tenant42:order8}:created'
```

Hai dòng đầu phải có cùng slot. Dòng thứ ba có thể khác; không cần biết trước số slot bằng tay.

`CLUSTER KEYSLOT` tính slot của một chuỗi tên theo thuật toán key-slot; dùng nó để **kiểm chứng hash tag**, không để chứng minh server đã có subscriber hoặc message đã được giao.

**Lưu ý:** port `7000` chỉ là ví dụ cluster lab. Trong managed Redis, cổng và quyền chạy `CLUSTER` có thể khác. Trên Redis standalone chưa bật Cluster, lệnh có thể không phù hợp.

## 6. Node nào nhận SSUBSCRIBE và SPUBLISH?

Sharded Pub/Sub không có một channel server duy nhất độc lập với topology. Với mỗi channel:

1. Client tính hash slot của tên channel.
2. Cluster xác định **shard sở hữu slot**.
3. Client mở hoặc sử dụng kết nối tới **một node thuộc shard đó** theo quy tắc được Redis/client hỗ trợ.
4. Subscription được duy trì trên kết nối đến shard, và message chỉ được lan truyền trong phạm vi shard đó.

Redis cho phép subscriber nhận shard channel bằng kết nối đến những node trong shard sở hữu slot, gồm primary và replica theo cơ chế cluster. Publisher cần định tuyến `SPUBLISH` đúng shard/slot; cluster-aware client thường có cơ chế routing/redirect, nhưng không phải mọi Redis Pub/Sub adapter đều xử lý được.

### 6.1. Sai shard không phải lỗi payload

Nếu client gửi subscription hoặc publish trên node không phù hợp, nó có thể gặp phản hồi chuyển hướng hoặc lỗi routing tùy lệnh, topology, node và client. Không nên giải quyết bằng cách **phát cùng message lên tất cả các primary**:

- Có thể gửi trùng.
- Không bảo đảm subscription nhận đúng.
- Làm mất lợi ích của Sharded Pub/Sub.

Thay vào đó, hãy sử dụng cluster-aware client hỗ trợ **sharded channel routing** hoặc tự quản lý kết nối theo slot bằng một adapter được kiểm thử.

### 6.2. Đăng ký nhiều channel có hash slot khác nhau

Không gửi `SSUBSCRIBE a b c` với ba channel ở ba shard khác nhau rồi mặc định một connection sẽ tự nhận tất cả. Redis subscriber kết nối tới một node/shard; nhiều client library cần **phân tách subscription theo shard/connection**.

Lựa chọn an toàn:

```text
Channels -> compute slots -> group by owner shard
  shard A: connection A -> SSUBSCRIBE channelA1 channelA2
  shard B: connection B -> SSUBSCRIBE channelB1
  shard C: connection C -> SSUBSCRIBE channelC1 channelC2
```

Các channel trong cùng một shard không nhất thiết có **cùng slot**, nhưng vẫn cần tuân thủ ràng buộc cú pháp/routing của phiên bản Redis và API client. Nếu client không hỗ trợ đăng ký nhiều slot trong một lệnh, đăng ký từng channel theo quy trình phù hợp. Kiểm chứng bằng smoke test, không dựa vào suy luận từ tên command.

## 7. So sánh Sharded Pub/Sub và global Pub/Sub

| Tiêu chí | Global Pub/Sub | Sharded Pub/Sub |
| --- | --- | --- |
| Redis version | Có trong Redis từ lâu | Redis **7.0+** |
| Publish | `PUBLISH` | `SPUBLISH` |
| Subscribe | `SUBSCRIBE` | `SSUBSCRIBE` |
| Unsubscribe | `UNSUBSCRIBE` | `SUNSUBSCRIBE` |
| Đăng ký theo pattern | `PSUBSCRIBE` | **Không có pattern subscribe tương đương** |
| Phân phối trong Cluster | Phạm vi toàn cluster | Trong **owner shard** của channel |
| Định tuyến theo slot | Không dựa trên slot channel để chọn subscriber | Có, băm tên channel thành slot |
| Message persistence | Không | Không |
| ACK và replay | Không | Không |
| Offline subscriber | Có thể mất message | Có thể mất message |
| Ứng dụng phù hợp | Broadcast đơn giản, hệ thống nhỏ hoặc tải thông báo thấp | Notification theo partition/shard với lưu lượng lớn |

Điểm khác biệt **không nằm ở cú pháp có thêm chữ S**. Đó là **phạm vi lan truyền thông điệp và yêu cầu routing của client**.

### 7.1. Chuyển đổi không tự động

Nếu hệ thống hiện dùng:

```text
PUBLISH updates message
SUBSCRIBE updates
```

thì không thể chỉ thay phía producer bằng `SPUBLISH` rồi giữ nguyên `SUBSCRIBE`. Cần chuyển **cả publisher và subscriber** sang `SPUBLISH`/`SSUBSCRIBE`, kiểm tra quyền ACL và kế hoạch chuyển đổi khi nhiều phiên bản ứng dụng cùng chạy.

Trong một giai đoạn migration, có thể chủ đích **dual-publish** vào cả hai cơ chế, nhưng điều này dễ tạo trùng ở subscriber đã chuyển đổi hoặc tăng gấp đôi lưu lượng. Phải có kế hoạch versioning và thời điểm cắt chuyển rõ ràng.

## 8. Đặc tính truyền tải: at-most-once và không có backlog

Cả global Pub/Sub và Sharded Pub/Sub đều là cơ chế **fire-and-forget** với phân phối theo phiên đăng ký đang hoạt động. Theo ý nghĩa ứng dụng, chúng có đặc tính **at-most-once**: Redis không có cơ chế lưu message để subscriber offline quay lại nhận, không có delivery acknowledgment nghiệp vụ và không tự phát lại khi client xử lý lỗi.

Ví dụ:

```text
T0: subscriber A SSUBSCRIBE alerts:{tenant42}
T1: publisher SPUBLISH alerts:{tenant42} "message-1"
T2: subscriber A mất kết nối
T3: publisher SPUBLISH alerts:{tenant42} "message-2"
T4: subscriber A reconnect + SSUBSCRIBE lại
```

Subscriber A có thể nhận `message-1` nhưng **không có cách dùng SSUBSCRIBE để replay `message-2`** đã phát trong lúc offline.

### 8.1. SPUBLISH trả số người nhận có phải delivery receipt?

**Không.** Integer trả về từ `SPUBLISH` phản ánh số subscriber đang được tính trong hoạt động publish/fan-out, không phải:

- Số microservice đã hoàn tất xử lý message.
- Số database transaction đã commit.
- Số message được lưu bền vào ổ đĩa.
- Xác nhận mọi client nhận và giải mã thành công payload.

Subscriber có thể bị ngắt kết nối ngay sau khi Redis đếm nó, hoặc ứng dụng có thể crash trước khi xử lý. Nếu cần xác nhận xử lý, phải **thiết kế protocol xác nhận riêng**, hoặc dùng Redis Streams/queue có trạng thái.

### 8.2. Thông điệp không phải Redis key

`SPUBLISH` không tự tạo một `events:*` key chứa thông điệp để bạn `GET` sau đó. `XLEN` của một Stream cũng không thay đổi chỉ vì có sharded message. Hai kỹ thuật có thể kết hợp trong một hệ thống, nhưng chúng **độc lập**.

## 9. Khi nào nên chọn Sharded Pub/Sub?

Một lựa chọn phù hợp nếu **tất cả** các điều kiện sau cơ bản được đáp ứng:

1. **Người nhận chỉ cần notification tức thời**, không cần lịch sử/replay.
2. **Mất một notification được chấp nhận** hoặc có cơ chế đồng bộ trạng thái bù (ví dụ đọc lại trạng thái hiện tại từ DB/Redis).
3. Hệ thống dùng Redis Cluster có lưu lượng Pub/Sub đáng kể, khiến việc broadcast toàn cluster tạo overhead.
4. Có khả năng **partition channel** theo tenant/aggregate/đơn vị phù hợp để phân tán đều trên shard.
5. Java client hỗ trợ **Redis 7+ Sharded Pub/Sub**, routing và resubscribe khi failover.
6. Hệ thống có monitoring và phương án xử lý **subscription gap**.

**Ví dụ phù hợp:** service theo dõi cấu hình chỉ gửi tín hiệu “config version đã đổi”. Nếu subscriber lỡ tín hiệu, nó có thể **định kỳ đọc version hiện tại** và phục hồi trạng thái mà không cần replay từng thông điệp.

**Ví dụ không phù hợp:** sự kiện thanh toán yêu cầu xử lý **ít nhất một lần** và phải có dấu xác nhận. Nếu subscriber offline rồi bỏ mất sự kiện, Sharded Pub/Sub không giúp phục hồi. Nên cân nhắc Redis Streams với consumer groups, một message broker bền vững hoặc transactional outbox.

## 10. Phân biệt Pub/Sub với Redis Streams và cache invalidation

| Yêu cầu | Sharded Pub/Sub | Redis Streams | Client-side caching/tracking |
| --- | --- | --- | --- |
| Gửi tín hiệu tức thời | Phù hợp | Có thể nhưng chi phí/semantics khác | Dùng cho invalidation cache |
| Lưu lịch sử message | Không | Có, theo retention | Không |
| Subscriber offline có thể đọc lại | Không | Có nếu entry vẫn được giữ | Không replay chắc chắn |
| Consumer group và PEL | Không | Có | Không |
| XACK/xử lý retry | Không | Có, do ứng dụng thiết kế | Không |
| Hash slot/shard locality | Có | Stream là key thuộc slot | Tracking gắn connection/key |
| Mục đích chính | Broadcast tín hiệu đến subscriber online | Event log/hàng đợi có định danh entry | Giữ cache JVM nhất quán hơn |

**Client tracking không tự chuyển sang SPUBLISH.** `CLIENT TRACKING` là một cơ chế invalidation riêng do Redis hỗ trợ; `SSUBSCRIBE` không thay thế việc cấu hình tracking, RESP3 push hoặc redirect.

Nếu dùng Sharded Pub/Sub để **tự phát cache invalidation** ở tầng ứng dụng, phải xác định rõ cách xử lý notification mất:

- Cache có TTL/refresh định kỳ không?
- Có version trên dữ liệu nguồn để phát hiện stale không?
- Khi subscription bị gián đoạn, có flush cache chịu ảnh hưởng trước khi nhận read traffic lại không?

## 11. Thiết kế channel name và hash tag

Tên channel nên phản ánh **phạm vi phân phối**, không chỉ mục đích nghiệp vụ:

```text
cache:{tenant42}:invalidate
orders:{tenant42:order7}:updated
device:{tenant42:device19}:telemetry-notice
config:{region-south}:version-changed
```

Các nguyên tắc:

1. Dùng **namespace** ổn định, ví dụ `cache:`, `orders:` hoặc `config:`.
2. Chọn hash tag phù hợp với **đơn vị partition**. Cùng tag → cùng slot, thuận tiện nếu các channel thực sự cần ở gần nhau.
3. **Không dồn mọi tenant** vào một hash tag chung như `{all-tenants}`; tất cả channel đó có thể tập trung vào một slot/shard.
4. Không tạo vô số channel động mà không quản lý subscription/lifecycle; số lượng channel và subscriber có overhead.
5. Không đưa token, mật khẩu hoặc PII trực tiếp vào tên channel/payload nếu không có lý do chính đáng.
6. Thiết lập version hóa schema payload, ví dụ `notificationVersion=1` hoặc format JSON có trường `type`/`version`.

### 11.1. Hash tag hẹp hay rộng?

| Cách đặt | Hệ quả có thể có | Khi cân nhắc |
| --- | --- | --- |
| `orders:{tenant42}:updated` | Tất cả đơn hàng tenant42 cùng slot | Tenant ít tải, cần locality |
| `orders:{tenant42:order7}:updated` | Mỗi đơn hàng có thể phân tán slot khác nhau | Nhiều đơn hàng, muốn chia tải |
| `orders:{tenant42:partition3}:updated` | Partition có giới hạn, quản lý subscriber dễ hơn | Consumer xử lý theo tập partition |
| `orders:all:updated` không có tag | Redis băm toàn tên, một channel thuộc một slot | Global feed nhỏ hoặc cần một channel |

Hash tag quyết định hash slot, **không** bảo đảm cân bằng tải hoàn hảo: việc phân bố channel còn phụ thuộc tốc độ gửi, số subscriber trên channel, kích thước message và phân bố key trong cluster.

### 11.2. Một channel nổi tiếng vẫn có thể là hot channel

Nếu hàng trăm nghìn client cùng subscribe một channel `notifications:all-users`, nó vẫn thuộc **một shard**, dù cluster có nhiều primary. Sharded Pub/Sub không tự chia **một channel** thành nhiều shard.

Muốn phân tán, hãy chia channel theo partition/tenant/nhóm hợp lý và để subscriber đăng ký các partition cần thiết. Tuy nhiên điều đó làm việc quản lý subscription và thứ tự tổng thể phức tạp hơn.

## 12. Thứ tự message và vấn đề multiple publisher

Pub/Sub không có **message ID tăng bền vững** như Redis Streams. Subscriber nhận message trên một kết nối theo thứ tự Redis/phương thức client giao đến, nhưng ứng dụng không nên coi đó là một **thứ tự toàn cục xuyên mọi channel, shard và connection**.

Ví dụ:

```text
Publisher A: event-1 -> channel orders:{tenant42:order7}
Publisher B: event-2 -> channel orders:{tenant42:order8}
```

Hai channel có thể ở hai shard; subscriber nhận qua hai kết nối. Thứ tự callback Java được gọi **không** phản ánh thứ tự nghiệp vụ sự kiện phát sinh ở các service.

Nếu cần kiểm tra thứ tự theo một aggregate, message nên có:

```json
{
  "type": "ORDER_STATUS_CHANGED",
  "aggregateId": "order7",
  "version": 14,
  "occurredAt": "2026-11-29T01:00:00Z"
}
```

Trong đó `version` phải do nguồn nghiệp vụ kiểm soát (ví dụ transaction DB), không phải chỉ do publisher tự tăng trong bộ nhớ. Subscriber so sánh version để tránh một notification cũ ghi đè trạng thái mới.

**Ngay cả với version, Pub/Sub không trở thành cơ chế replay.** Nếu thiếu version 13 nhưng nhận 14, subscriber có thể đọc **trạng thái mới nhất** từ nguồn thay vì cố chờ Redis tự phát lại.

## 13. Resharding: khi slot đổi owner

Redis Cluster cho phép chuyển slot giữa các primary khi scale hoặc rebalance. Vì Sharded Pub/Sub gắn channel với **slot**, việc thay owner slot ảnh hưởng tới nơi client cần kết nối.

```mermaid
flowchart TD
    A["Channel events:{tenant42:order7}"] --> S["Hash slot cố định theo tên"]
    S --> O["Trước reshard: shard A sở hữu slot"]
    S --> N["Sau reshard: shard B sở hữu slot"]
    O --> C["Subscription/route cũ cần được xem lại"]
    N --> R["Cluster-aware client cập nhật topology"]
    R --> U["Đăng ký lại đúng shard nếu cần"]
    U --> G["Đồng bộ lại trạng thái đã bỏ lỡ"]
```

**Điều bất biến:** slot được tính từ tên channel. **Điều có thể đổi:** node/shard đang sở hữu slot.

### 13.1. Trách nhiệm của Java client

- Nhận diện các sự kiện topology change/redirect từ cluster-aware driver.
- Không cache vĩnh viễn mapping `channel → node` từ lúc khởi động.
- Khôi phục connection và subscription ở shard mới theo hợp đồng client.
- Không ngầm cho rằng subscription trước reshard tiếp tục hoạt động mãi.
- Nếu cần trạng thái mới nhất, **resync** sau khoảng gián đoạn.

Một client có thể tự động hỗ trợ nhiều bước trên, nhưng cần kiểm thử **phiên bản thực tế**. “Đã hỗ trợ Redis Cluster” chưa chắc đồng nghĩa “đã xử lý được Sharded Pub/Sub sau slot migration”.

### 13.2. Không dùng reshard như cơ chế load balance từng message

Resharding chuyển **quyền sở hữu slot**, không chuyển một nửa message của cùng channel cho shard A và nửa còn lại cho shard B. Muốn phân chia tải của một channel nóng, phải đổi **thiết kế channel/partition**, không chỉ thêm primary.

## 14. Failover, reconnect và mất subscription

Một subscriber có thể mất kết nối khi:

- Primary/replica bị restart hoặc failover.
- Cluster thay đổi topology.
- Network timeout, load balancer đóng idle connection.
- Java process bị deploy/GC pause dài hoặc mất mạng.
- ACL/credential được thay đổi.

**Subscriber reconnect không được suy là đã hồi phục đầy đủ chỉ vì TCP đã mở lại.** Cần bảo đảm:

1. Client xác định shard hiện tại của channel.
2. Tạo/khôi phục connection đến node phù hợp.
3. Thực hiện lại `SSUBSCRIBE` khi subscription cũ không còn hiệu lực.
4. Chỉ đánh dấu “subscription healthy” sau khi có **xác nhận subscribe** đúng channel.
5. Đồng bộ lại trạng thái có thể đã thay đổi trong khoảng downtime.
6. Theo dõi metric cho số lần reconnect, subscription gap và lỗi handler.

### 14.1. Sơ đồ phục hồi subscriber

```mermaid
flowchart TD
    A["Phát hiện disconnect/topology change"] --> B["Đánh dấu subscription not-ready"]
    B --> C["Reconnect với backoff + jitter"]
    C --> D["Cập nhật cluster topology/slot mapping"]
    D --> E["SSUBSCRIBE lại các channel đang cần"]
    E --> F{"Được xác nhận?"}
    F -->|Không| C
    F -->|Có| G["Resync trạng thái từ nguồn"]
    G --> H["Subscription ready; xử lý message mới"]
```

Đây là thuật toán ở **tầng ứng dụng/client**, không phải tính năng replay tự động của Redis.

### 14.2. Không đảm bảo “resubscribe rồi không mất message”

Ngay cả một khoảng ngắt ngắn cũng có thể khiến notification bị mất. Nếu một sự kiện bắt buộc phải được xử lý ít nhất một lần, đừng xây guarantee đó bằng reconnect liên tục. Chuyển sang **Redis Streams**, broker bền vững hoặc một cơ chế đối soát dữ liệu nguồn.

### 14.3. Backoff để tránh reconnect storm

Khi một primary vừa failover, hàng chục nghìn subscriber reconnect cùng lúc có thể tạo áp lực lên cluster.

```text
delay(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1)) + jitter
```

Giới hạn attempts/in-flight connections, log lỗi được chuẩn hóa và đặt circuit breaker khi cần. Không để mỗi handler tự mở một connection mới vô hạn.

## 15. Bảo mật: Pub/Sub channel và ACL

Khả năng đọc/ghi Redis key **không tự đồng nghĩa** quyền phát/nhận mọi Pub/Sub channel. Redis ACL hỗ trợ phân quyền command và **mẫu tên channel** theo cú pháp phù hợp với phiên bản triển khai.

Ví dụ chính sách mong muốn:

```text
Publisher của tenant42:
  cho phép SPUBLISH trên orders:{tenant42:*} hoặc namespace được duyệt
  không cho SSUBSCRIBE kênh tenant khác nếu không cần

Subscriber của tenant42:
  cho phép SSUBSCRIBE trên tập channel được cấp
  không cho SUBSCRIBE/PUBLISH global nếu không dùng
```

Đây là **yêu cầu thiết kế**, không phải một lệnh `ACL SETUSER` có thể copy chạy trực tiếp. Khi triển khai, dùng ACL key/channel rules và command permissions theo cú pháp Redis hiện tại, hạn chế quyền ở mức tối thiểu.

### 15.1. Những điều cần kiểm tra

- ACL có cho phép `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE` và `PUBSUB SHARD*` (nếu cần metrics)?
- Channel pattern trong ACL có khớp tên/hình thức hash tag thực tế không?
- Tên channel có lấy tenant từ context đã xác thực, thay vì input do người dùng tùy ý nhập?
- Payload có chứa bí mật, token, dữ liệu người dùng hoặc thông tin tài chính không?
- Kết nối dùng TLS/authentication khi deployment yêu cầu, và không log credentials?

**Sharded không có nghĩa private.** Khả năng một channel chỉ được phân phối trong một shard là đặc điểm **routing/performance**, không phải cơ chế phân quyền tenant.

### 15.2. Không dùng Pub/Sub làm chứng cứ kiểm toán

Vì thông điệp không được lưu bền, Pub/Sub không thay thế audit log, outbox, database history hoặc hệ thống event có retention. Nếu cần chứng minh ai gửi thông báo và ai đã xử lý, phải lưu bằng một hệ thống có audit và ngữ nghĩa xác nhận riêng.

## 16. Theo dõi channel và subscriber bằng PUBSUB SHARD*

Redis 7+ cung cấp các lệnh quan sát Sharded Pub/Sub, phổ biến là:

```text
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

### 16.1. SHARDCHANNELS

```bash
redis-cli PUBSUB SHARDCHANNELS
redis-cli PUBSUB SHARDCHANNELS 'orders:*'
```

Cho phép liệt kê các shard channel đang hoạt động mà node/shard được truy vấn biết đến, có thể dùng pattern để lọc tên. **Đây là lệnh quan sát**, khác việc đăng ký theo pattern: `PUBSUB SHARDCHANNELS 'orders:*'` **không** làm client subscribe vào `orders:*`.

### 16.2. SHARDNUMSUB

```bash
redis-cli PUBSUB SHARDNUMSUB lab:spub:004:updates
```

Trả số subscriber được thống kê cho shard channel ở phạm vi tương ứng. Trong Cluster, kết quả có **phạm vi node/shard theo quy tắc lệnh và nơi truy vấn**, không nên cộng/diễn giải tùy tiện như số người dùng online duy nhất toàn hệ thống.

Một người dùng có nhiều connection/subscription hoặc một ứng dụng có nhiều instance có thể tạo nhiều subscription. Vì thế `SHARDNUMSUB` **không phải số người dùng đã đăng nhập**.

### 16.3. Phân biệt lệnh quan sát của global và sharded

| Truy vấn | Mục đích |
| --- | --- |
| `PUBSUB CHANNELS` | Channel đang hoạt động của global Pub/Sub theo ngữ nghĩa lệnh |
| `PUBSUB NUMSUB channel` | Thống kê subscriber của global channel |
| `PUBSUB SHARDCHANNELS` | Liệt kê shard channel |
| `PUBSUB SHARDNUMSUB channel` | Thống kê subscriber của shard channel |

Đừng dùng `PUBSUB NUMSUB` để xác nhận `SSUBSCRIBE` hoạt động. Hai không gian subscription là khác nhau.

## 17. Hiệu năng và giới hạn mở rộng

Sharded Pub/Sub giảm overhead truyền message qua các shard **không liên quan**. Nhưng không có nghĩa sử dụng CPU/memory/mạng luôn thấp hơn trong mọi tình huống.

Chi phí cần đo:

- Số message **mỗi giây** theo channel và theo shard.
- Kích thước payload và số subscriber nhận mỗi message.
- Số connection duy trì subscription trên primary/replica.
- Băng thông cluster bus trong giai đoạn global Pub/Sub và sau migration.
- CPU, network throughput, output buffer, p95/p99 publish latency.
- Tỷ lệ reconnect, slow subscriber và timeout ở Java.
- Hot shard/hot channel, resharding/failover và topology refresh.

### 17.1. Slow subscribers và output buffers

Nếu subscriber đọc quá chậm, dữ liệu chưa gửi hết có thể làm tăng output buffer trên kết nối. Redis có cấu hình giới hạn buffer cho client thuộc nhóm Pub/Sub; khi vượt giới hạn, kết nối có thể bị đóng theo cấu hình.

**Không thể bảo đảm message được lưu chờ vô hạn** chỉ bằng cách tăng buffer. Tăng giới hạn thiếu kiểm soát có thể đẩy áp lực RAM từ Java sang Redis.

Ứng dụng cần:

1. Handler nhận message phải nhẹ, không chặn lâu event loop.
2. Chuyển xử lý nặng sang worker queue có giới hạn, hoặc chỉ đọc trạng thái mới nhất.
3. Có chính sách backpressure/drop/coalescing phù hợp với loại notification.
4. Giám sát CPU/memory/network của cả Redis và JVM.

### 17.2. Không nhầm fan-out và throughput nghiệp vụ

Một `SPUBLISH` có thể gửi tới nhiều subscriber; đó là **fan-out**, không phải mỗi subscriber phải hoàn tất một job riêng. Nếu nghiệp vụ cần load balancing kiểu “một job chỉ tới một trong N worker”, Pub/Sub không cung cấp consumer-group semantics đó. Mọi subscriber cùng channel đều có thể nhận cùng message.

## 18. Java: mô hình publisher và subscriber

Trong Java có Lettuce, Jedis và các adapter của Spring Data Redis. API để xử lý Sharded Pub/Sub thay đổi theo **phiên bản client**; việc một client hỗ trợ `publish`/`subscribe` truyền thống không bảo đảm nó cung cấp API `spublish`/`ssubscribe` và cluster routing đúng.

Một kiến trúc đề xuất:

```mermaid
flowchart LR
    B["Business service"] --> P["NotificationPublisher"]
    P --> C["Cluster-aware Redis client"]
    C --> S["Shard sở hữu channel"]
    S --> R["ShardedSubscriber"]
    R --> Q["Bounded dispatcher"]
    Q --> H["Handler ngắn / đọc trạng thái mới"]
    R --> M["Subscription monitor + resync"]
```

### 18.1. Interface Java tách nghiệp vụ khỏi Redis command

```java
public interface ShardedNotificationPublisher {
    /**
     * Không trả delivery receipt nghiệp vụ.
     * Giá trị là số subscriber do Redis báo trong publish.
     */
    long publish(String channel, String payload);
}

public interface ShardedNotificationSubscriber {
    void subscribe(String channel, NotificationHandler handler);
    void unsubscribe(String channel);
}

@FunctionalInterface
public interface NotificationHandler {
    void onMessage(String channel, String payload);
}
```

Các interface trên là hợp đồng **do ứng dụng định nghĩa**, không phải API có sẵn của Spring Data Redis. Adapter bên dưới có thể dùng Lettuce/Jedis hỗ trợ Redis 7+ Sharded Pub/Sub với routing và callback tương ứng.

### 18.2. Ví dụ publisher với raw command Spring Data Redis

Để thấy rõ payload lệnh, ví dụ sau minh họa cách gửi `SPUBLISH` trên **một Redis endpoint phù hợp**, không giả định Redis core Pub/Sub API `convertAndSend` chính là Sharded Pub/Sub:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ShardedPublisher {
    private final StringRedisTemplate redis;

    public ShardedPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long publish(String channel, String payload) {
        if (channel == null || channel.isBlank() ||
            payload == null || payload.length() > 8192) {
            throw new IllegalArgumentException("Invalid notification");
        }
        Long count = redis.execute((RedisCallback<Long>) connection -> {
            byte[] name = channel.getBytes(StandardCharsets.UTF_8);
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            Object raw = connection.execute("SPUBLISH", name, body);
            if (!(raw instanceof Number)) {
                throw new IllegalStateException("Unexpected SPUBLISH reply");
            }
            return ((Number) raw).longValue();
        });
        if (count == null) {
            throw new IllegalStateException("No SPUBLISH result");
        }
        return count;
    }
}
```

**Phạm vi của ví dụ:** cách gọi raw `connection.execute(...)` và kiểu phản hồi có thể khác giữa phiên bản Spring Data Redis, Lettuce/Jedis và RESP decoder. Đoạn này dành cho **lab/endpoint đã định tuyến đúng shard**; một Redis Cluster cần adapter được kiểm chứng hỗ trợ **shard-aware routing**. Gửi raw command qua một proxy/kết nối bất kỳ không tự đảm bảo route đúng. `count` không được dùng làm bằng chứng subscriber đã lưu kết quả nghiệp vụ.

### 18.3. Pseudocode subscriber Java cho Cluster

```text
desiredChannels = {
  "orders:{tenant42:order7}:updated",
  "orders:{tenant42:order8}:updated"
}

onStart:
    verifyRedis7AndShardedPubSubSupport()
    for each desiredChannel:
        node = clusterTopology.ownerShardFor(channelHashSlot(desiredChannel))
        connection = subscriberConnectionFor(node)
        connection.ssubscribe(desiredChannel)
        waitForSubscriptionConfirmation(desiredChannel)

onMessage(channel, payload):
    validateEnvelopeAndTenant()
    enqueueBoundedHandlerOrCoalesce(channel, payload)

onDisconnectOrTopologyChange:
    markSubscriptionNotReady()
    reconnectWithBackoff()
    updateClusterTopology()
    ssubscribeAllRequiredChannels()
    resyncCurrentStateFromSource()
    markReady()

onShutdown:
    sunsubscribeAll()
    closeSubscriberConnections()
```

Đây là pseudocode có chủ đích để tránh ràng buộc vào API Sharded Pub/Sub chưa được xác minh trên bản Lettuce/Jedis của dự án. Trong production phải đặt rõ giới hạn queue, xác thực payload, timeout và lifecycle để không leak connection.

### 18.4. Không chặn event loop trong callback

Callback nhận message không nên gọi HTTP/SQL chậm rồi giữ thread I/O của Redis client quá lâu. Có thể:

- Chỉ gửi một tín hiệu làm mới cache hoặc phiên bản.
- Dùng hàng đợi xử lý trong JVM **có giới hạn** để chống tràn bộ nhớ.
- Coalesce các notification cùng key thành “đã thay đổi, cần refresh một lần”.
- Nếu notification quan trọng và cần durable retry, **ghi vào Streams hoặc message broker bền vững** thay vì chỉ queue trong RAM JVM.

## 19. Chọn giải pháp theo nghiệp vụ

| Tình huống | Có nên dùng Sharded Pub/Sub? | Lý do |
| --- | --- | --- |
| Gửi “config version đã đổi” tới các service đang online | **Có**, khi có resync/poll fallback | Message chỉ là tín hiệu đọc lại nguồn |
| Gửi refresh notification tới nhiều cache node | **Có thể**, nếu xử lý cache stale khi disconnect | At-most-once, cần TTL/version |
| Phát tín hiệu UI realtime có thể bỏ lỡ | **Có thể** | Không cần replay lịch sử |
| Một notification tới mọi worker trên một shard | Có | Fan-out cho tất cả subscriber trong shard |
| Một job chỉ một worker nhận và phải ACK | **Không** | Cần queue/consumer group |
| Thanh toán bắt buộc xử lý ít nhất một lần | **Không** nếu chỉ dùng Pub/Sub | Không bền, không pending/ACK |
| Audit sự kiện nhiều ngày | **Không** | Không retention/replay |
| Công việc cần thứ tự nghiệp vụ qua nhiều shard | Không đủ một mình | Không có thứ tự toàn cục |
| Hệ thống không dùng Redis Cluster và thông báo ít | Thường không cần | Global Pub/Sub có thể đơn giản hơn |
| Cluster lớn đang chịu overhead global PUBLISH | **Nên đánh giá** | Shard locality có thể giảm cluster-wide traffic |

Lựa chọn cuối cùng cần xét yêu cầu về tính sẵn có, khả năng mất message được chấp nhận và năng lực client. Không chọn Sharded Pub/Sub chỉ vì tên công nghệ mới hơn.

## 20. Triển khai migration từ global Pub/Sub sang Sharded Pub/Sub

Nếu ứng dụng hiện có `PUBLISH`/`SUBSCRIBE`, một kế hoạch chuyển đổi có thể gồm:

1. **Đo hiện trạng:** số channel, subscriber, message/s, network/CPU và tần suất disconnect.
2. **Chốt hợp đồng channel:** tên, hash tag, partition, payload version, ACL và policy khi mất notification.
3. **Xác nhận Redis 7+ và client:** thử `SSUBSCRIBE`/`SPUBLISH` trong cluster staging với role và ACL thật.
4. **Triển khai subscriber mới:** kết nối đúng shard, resubscribe và state resync hoạt động khi failover.
5. **Phát trong giai đoạn chuyển tiếp:** nếu dual-publish, đánh dấu nguồn/schema/version và tránh xử lý trùng ngoài ý muốn.
6. **Cutover publisher:** chuyển traffic sang `SPUBLISH` sau khi toàn bộ subscriber cần thiết đã sẵn sàng.
7. **Theo dõi:** delivery gap, reconnect, node traffic và hot shard; có kế hoạch quay lại cơ chế cũ nếu cần.
8. **Dọn cấu hình cũ:** gỡ `SUBSCRIBE`/`PSUBSCRIBE` dư thừa, thu hồi ACL không còn dùng.

### 20.1. Rủi ro dual-publish

Một subscriber hỗ trợ cả global và sharded có thể nhận **hai tín hiệu nghiệp vụ giống nhau** trong migration. Nếu notification chỉ có nghĩa “dữ liệu đã đổi”, xử lý lặp bằng cách đọc version hiện tại thường an toàn hơn. Nếu payload mang tác dụng phụ như “tăng bộ đếm một lần”, dual-publish có thể gây sai lệch nghiêm trọng.

**Đừng dùng dual-publish để giả vờ có exactly-once.** Nó chỉ là chiến lược chuyển tiếp/độ tương thích, vẫn cần idempotency theo event/operation ID khi có tác dụng nghiệp vụ.

## 21. Lab Redis Cluster: routing và fan-out

Lab này cần Redis **7.0+** với Cluster có ít nhất hai shard và quyền chạy `CLUSTER KEYSLOT`, `SPUBLISH`, `SSUBSCRIBE`. Không thực hiện resharding hoặc failover trên cluster production để thử bài học.

### Bài A — Tính hash slot

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order7}:a'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order7}:b'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:spub:{tenant42:order8}:a'
```

Ghi lại ba slot. Hai channel đầu cùng slot; channel thứ ba có tag khác. Dùng `CLUSTER SLOTS` hoặc `CLUSTER SHARDS` trên cluster hỗ trợ để xác định owner shard của mỗi slot.

### Bài B — Subscribe ở đúng shard

Mở kết nối subscriber đến một node thuộc shard sở hữu slot của `lab:spub:{tenant42:order7}:a`:

```text
SSUBSCRIBE lab:spub:{tenant42:order7}:a
```

Trong cửa sổ khác, dùng publisher được định tuyến đúng slot/shard:

```text
SPUBLISH lab:spub:{tenant42:order7}:a hello-from-cluster
```

Quan sát `smessage` ở subscriber và số nhận từ `SPUBLISH`. Không tự kết luận command đã được định tuyến đúng chỉ vì kết nối TCP đang mở; cần quan sát subscription acknowledgement và thông điệp thử.

### Bài C — Kết nối ở replica cùng shard

Trong Redis Cluster lab có replica, thử `SSUBSCRIBE` trên node replica thuộc shard sở hữu channel (nếu client/endpoint cho phép) và phát message từ primary/shard đúng. Theo dõi fan-out trong phạm vi shard. Đừng dùng phép thử này làm bằng chứng mọi managed service sẽ cho phép kết nối trực tiếp replica.

### Bài D — Khác biệt giữa PUBLISH và SPUBLISH

Mở hai kết nối độc lập:

```text
Connection A: SUBSCRIBE  lab:spub:004:separate
Connection B: SSUBSCRIBE lab:spub:004:separate
```

Trong lab, phát:

```text
PUBLISH  lab:spub:004:separate from-global
SPUBLISH lab:spub:004:separate from-sharded
```

Xác minh A nhận `from-global` và B nhận `from-sharded`, không tự động nhận chéo. Nếu Cluster yêu cầu route khác nhau, dùng cluster-aware publisher hoặc kết nối node phù hợp.

### Bài E — Quan sát subscriber

Trên node/shard liên quan:

```bash
redis-cli -p 7000 PUBSUB SHARDCHANNELS
redis-cli -p 7000 PUBSUB SHARDNUMSUB 'lab:spub:{tenant42:order7}:a'
```

Nếu node 7000 không thuộc shard của channel, kết quả có thể không phản ánh subscriber trên shard khác. Hãy truy vấn đúng node/shard và so sánh với `PUBSUB CHANNELS`/`PUBSUB NUMSUB` của global Pub/Sub.

### Bài F — Gián đoạn subscriber

Trong một cluster **test được phép mô phỏng mất kết nối**:

1. Subscriber nhận message `v1`.
2. Ngắt kết nối subscriber.
3. Publisher gửi `v2`.
4. Subscriber reconnect và `SSUBSCRIBE` lại.
5. Publisher gửi `v3`.

Kỳ vọng `v2` **không được replay** chỉ nhờ resubscribe. Hãy thiết kế đọc lại một `configVersion`/Hash nguồn để khôi phục trạng thái hiện tại thay vì kỳ vọng nhận lại notification cũ.

### Bài G — Phân tải bằng nhiều channel

Tạo thiết kế channel:

```text
orders:{tenant42:partition0}:updated
orders:{tenant42:partition1}:updated
orders:{tenant42:partition2}:updated
orders:{tenant42:partition3}:updated
```

Tính slot của từng channel và xem owner shard. Đánh giá liệu bốn partition đã phân đều workload chưa; lưu ý một số partition có thể nằm cùng shard hoặc có lượng message rất khác nhau.

### Bài H — Không thao tác phá hoại

Channel Pub/Sub không phải Redis key nên **không cần `DEL`** để dọn. Khi kết thúc lab, gọi `SUNSUBSCRIBE` trên chính subscriber hoặc đóng kết nối thử nghiệm. Không chạy `FLUSHDB`/`FLUSHALL`/`CLUSTER RESET` hoặc reshard node production để “xóa channel”.

## 22. Chẩn đoán sự cố trong production

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `ERR unknown command SPUBLISH` | Redis cũ/bản phân phối không hỗ trợ | Xác minh phiên bản và command |
| Global subscriber không nhận SPUBLISH | Hai hệ thống Pub/Sub riêng | Chuyển sang `SSUBSCRIBE` |
| Sharded subscriber không nhận PUBLISH | Không cùng kiểu subscription | Dùng `SPUBLISH` cho shard channel |
| Client kết nối sai node | Routing/slot mapping không đúng | Kiểm tra slot, owner shard, client routing |
| Sau reshard bị mất message | Subscription/route cũ không còn phù hợp | Refresh topology, resubscribe, state resync |
| Sau failover không nhận thông báo | Connection bị đóng, subscription mất | Reconnect đúng shard, subscribe lại |
| `SPUBLISH` trả 0 | Không có subscriber đang được tính ở phạm vi phù hợp | Kiểm tra subscription, ACL, node/shard |
| `SHARDNUMSUB` ít hơn mong đợi | Đang hỏi nhầm node/shard hoặc connection không còn | Kiểm tra phạm vi metric và subscription health |
| Một shard quá tải | Quá nhiều channel nóng/subscriber/payload | Partition lại channel, giảm fan-out |
| Redis output buffer tăng | Subscriber đọc chậm, payload lớn | Bounded dispatch, giảm payload, xem buffer limits |
| Không nhận được thông báo khi offline | Đây là semantics của Pub/Sub | Redis Streams hoặc resync nguồn |
| `NOPERM` | ACL command/channel không cho phép | Cấp quyền tối thiểu chính xác |
| Java callback chạy trễ | Event loop bị chặn, queue ứng dụng dài | Tách xử lý nặng và giới hạn hàng đợi |
| Sai thứ tự giữa hai channel | Khác shard/connection/publisher | Version theo aggregate, không suy global order |

### 22.1. Những metric quan trọng

- `spublish_requests_total`, `spublish_errors_total`, latency p50/p95/p99.
- Số lượng `ssubscribe` xác nhận thành công, số desired channels và active channels.
- `shard_subscription_disconnects_total`, reconnect attempts, thời gian gián đoạn.
- `notification_resync_total` và số lần phát hiện version mismatch.
- Messages/s, bytes/s và subscribers/channel/shard.
- Queue backlog, handler latency và các notification bị coalesce/drop ở JVM.
- Redis CPU, memory, network, client output buffer và cluster bus traffic.

Những metric ở trên là **tên metric ứng dụng gợi ý**, không phải tên metric mặc định do Redis tự xuất. Tùy bản triển khai có thể thu thập qua client instrumentation và hệ thống quan sát.

### 22.2. Lệnh quan sát Redis

```bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli PUBSUB SHARDCHANNELS
redis-cli PUBSUB SHARDNUMSUB lab:spub:004:updates
redis-cli SLOWLOG GET 10
```

Trong Cluster phải đọc ở **đúng node/shard** phù hợp. `SLOWLOG` không đo thời gian Java callback hoàn thành, network RTT hoặc khoảng thời gian subscriber offline.

## 23. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Sharded Pub/Sub chỉ là PUBLISH đổi tên.” | Khác cả **phạm vi phân phối và routing theo hash slot** |
| “Redis Cluster tự lưu lại sharded message để replay.” | Pub/Sub **không bền vững**, không backlog |
| “Có Redis 6 là dùng được SPUBLISH.” | Sharded Pub/Sub cần Redis **7.0+** và tính năng được hỗ trợ |
| “SUBSCRIBE cũng nhận được SPUBLISH cùng tên.” | Global và sharded là hai cơ chế subscription khác |
| “PSUBSCRIBE pattern nhận mọi shard channel.” | Không có sharded pattern subscribe tương đương |
| “SPUBLISH trả 3 nghĩa là 3 worker đã xử lý xong.” | Chỉ phản ánh subscriber trong fan-out, không có ACK |
| “SSUBSCRIBE tạo Redis key chứa channel.” | Channel không phải key và không có TTL riêng |
| “Mọi channel nhận cùng một thứ tự trên mọi shard.” | Không có thứ tự toàn cục xuyên các connection/shard |
| “Hash tag luôn giúp phân tải tốt hơn.” | Tag quá rộng có thể gom tải vào một slot/shard |
| “Một channel nóng tự được chia trên nhiều primary.” | Một channel gắn một slot/owner shard |
| “Client hỗ trợ Cluster nghĩa là chắc chắn hỗ trợ sharded subscriptions.” | Cần kiểm thử tính năng/routing cụ thể |
| “Sau reconnect sẽ nhận lại message bị bỏ lỡ.” | Phải resync nguồn; Redis không replay |
| “PUBSUB NUMSUB đếm sharded subscribers.” | Dùng `PUBSUB SHARDNUMSUB` đúng phạm vi |
| “ACL key pattern tự bảo vệ channel của tenant.” | Cần ACL **channel permissions** và auth tenant |
| “Sharded Pub/Sub phù hợp xử lý thanh toán không mất event.” | Nên dùng cơ chế bền vững như Streams/outbox |
| “Publish ở bất kỳ node nào cũng không cần cluster routing.” | Cần route đúng owner shard/slot theo client |
| “Sharded Pub/Sub thay thế Redis client tracking.” | Tracking là cơ chế invalidation riêng |
| “Resharding không ảnh hưởng subscriber đang mở.” | Slot owner có thể đổi, cần khả năng khôi phục |
| “Bật lại subscription là toàn bộ hệ thống đã đồng bộ.” | Có thể thiếu notification trong gap |

## 24. Câu hỏi ôn tập và tình huống thiết kế

1. Sharded Pub/Sub được giới thiệu từ phiên bản Redis nào? Khác global Pub/Sub ở phạm vi lan truyền thông điệp ra sao?
2. Nêu vai trò của `SSUBSCRIBE`, `SPUBLISH` và `SUNSUBSCRIBE`. Chúng có khác `SUBSCRIBE`/`PUBLISH` không?
3. Một client gọi `SUBSCRIBE updates`. Nó có nhận `SPUBLISH updates "v2"` không? Vì sao?
4. Có dùng `PSUBSCRIBE orders:*` để nhận mọi `SPUBLISH` vào shard channel không? Đề xuất cách tổ chức thay thế.
5. Tên channel `orders:{tenant42:order7}:status` và `orders:{tenant42:order7}:payment` có cùng slot không? Vì sao?
6. Số slot trong Redis Cluster là bao nhiêu? Tên channel có hash tag ảnh hưởng routing thế nào?
7. Vì sao một subscriber sharded cần biết owner shard của channel? Redis client có thể cần làm gì sau resharding?
8. Vì sao `SPUBLISH` trả số subscriber không phải delivery receipt hay ACK?
9. Nếu publisher gửi message khi subscriber offline, sau khi `SSUBSCRIBE` lại có nhận bù không?
10. Khi nào nên dùng Redis Streams thay Sharded Pub/Sub cho hệ thống xử lý đơn hàng?
11. Một channel `notifications:all` có 200.000 subscriber. Sharding Redis có tự phân tán message của channel đó đều lên tất cả primary không?
12. Một cluster có nhiều channel tenant, mỗi tenant có tải khác nhau. Chọn hash tag theo tenant hay theo aggregate/partition như thế nào?
13. Vì sao `PUBSUB SHARDNUMSUB` cần được hiểu trong ngữ cảnh node/shard thay vì là số người dùng duy nhất toàn cluster?
14. Một subscriber Java reconnect sau failover. Những bước nào phải làm trước khi báo subscription healthy?
15. Nêu hai lý do khiến subscriber nhận thiếu notification dù application server không crash.
16. Với ứng dụng cache invalidation, nếu mất một thông điệp `v2`, có thể dùng version và resync như thế nào?
17. Một message cập nhật trạng thái đơn hàng đến từ hai shard khác nhau. Có thể dựa vào thứ tự callback Java để suy thứ tự nghiệp vụ không?
18. Đề xuất contract payload gồm `type`, `aggregateId`, `version` và `occurredAt`. Field nào nên được phát sinh từ nguồn dữ liệu tin cậy?
19. Tại sao ACL channel và ACL key phải xem xét riêng khi làm ứng dụng nhiều tenant?
20. Một batch notification chuyển đổi từ global sang sharded bằng dual-publish. Nguy cơ duplicate là gì?
21. Với Redis Cluster có slot migration, test nào giúp xác nhận Java client vẫn định tuyến `SPUBLISH` và `SSUBSCRIBE` đúng?
22. Những metric nào cần để phát hiện hot shard, slow subscriber và subscription gaps?
23. Vì sao việc tăng output buffer không biến Pub/Sub thành một hàng đợi bền vững?
24. Thiết kế một cơ chế notification thay đổi cấu hình có thể bỏ lỡ message nhưng vẫn khôi phục đúng trạng thái từ Redis Hash/DB sau reconnect.

**Ghi nhớ:** **Sharded Pub/Sub (Redis 7.0+)** ánh xạ **tên channel vào hash slot**, từ đó chọn **shard sở hữu slot** và giới hạn phạm vi lan truyền message. Dùng `SSUBSCRIBE`/`SPUBLISH`/`SUNSUBSCRIBE`, quan sát bằng `PUBSUB SHARDCHANNELS`/`PUBSUB SHARDNUMSUB` và kiểm chứng routing của client khi Cluster reshard hoặc failover. Global `PUBLISH`/`SUBSCRIBE` là cơ chế **khác**, không tự tương thích với sharded channels. Dù phân phối hiệu quả hơn, Sharded Pub/Sub vẫn **at-most-once, không lưu bền, không ACK và không replay**: chỉ dùng cho notification có thể mất hoặc có đường **resync nguồn dữ liệu**; nếu cần xử lý sự kiện chắc chắn, hãy sử dụng Redis Streams, outbox hoặc message broker phù hợp. Trong Java, quản lý subscriber connections theo shard, reconnect với backoff, resubscribe và theo dõi subscription health thay vì coi kết nối TCP là bằng chứng hệ thống đã đồng bộ.
