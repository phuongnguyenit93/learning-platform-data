# Ngữ nghĩa giao nhận và giới hạn lưu trữ của Pub/Sub trong Redis

## 1. Bài toán: gửi thông báo trực tiếp hay lưu sự kiện để xử lý lại?

Trong một hệ thống Java có nhiều service, sau khi một đơn hàng được cập nhật, ứng dụng có thể muốn báo cho dashboard, làm mới cache hoặc thông báo cho các instance khác rằng một trạng thái đã đổi. Nếu mọi người nhận **đang trực tuyến** và thông báo chỉ cần xuất hiện tức thời, mô hình **Publish/Subscribe (Pub/Sub)** rất tiện dụng.

Tuy nhiên, nếu consumer mất kết nối vài giây hoặc worker dừng khi đang xử lý, liệu thông điệp có được lưu lại để gửi bù? Với **Redis Pub/Sub thông thường**, câu trả lời là **không**. Redis gửi thông điệp cho những subscription phù hợp **đang hoạt động tại thời điểm publish**; nó không cung cấp nhật ký, ACK, hàng đợi chờ hay chức năng replay cho subscriber đã bỏ lỡ.

Bài thuộc chương **Pub/Sub và thông báo** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trong hành trình học Redis từ String, Hash, List, Sorted Set và Streams đến Java client, việc hiểu ngữ nghĩa giao nhận này rất quan trọng để chọn đúng công cụ.

**Mục tiêu học tập:**

1. Mô tả vai trò publisher, channel, subscriber, pattern subscription và đường đi của thông điệp.
2. Giải thích đúng **at-most-once**, phân biệt “Redis đã gửi” và “ứng dụng nhận/xử lý thành công”.
3. Chứng minh bằng Redis CLI rằng **thông điệp không được lưu** khi không có subscriber và không thể đọc lại sau reconnect.
4. Hiểu các giới hạn của `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`, `PUBSUB`, bộ đệm đầu ra và Redis Cluster.
5. Phân biệt Pub/Sub với Redis Streams, List, consumer group và hàng đợi bền vững.
6. Viết publisher/subscriber Java bằng Jedis, thiết kế reconnect, message ID và cơ chế đối soát.
7. Chọn Pub/Sub cho các **tín hiệu tạm thời**, tránh dùng như nguồn sự thật của tác vụ bắt buộc được xử lý.

> **Nguyên tắc xuyên suốt:** Redis Pub/Sub là **kênh phát trực tiếp, không có lưu trữ lịch sử**. “PUBLISH thành công” không chứng minh một nghiệp vụ đã hoàn tất ở phía subscriber.

## 2. Kiến trúc đơn giản: publisher, channel, subscriber

Mô hình Pub/Sub có ba thành phần:

- **Publisher:** client phát một thông điệp vào **channel** bằng `PUBLISH`.
- **Channel:** tên kênh logic, ví dụ `demo:pubsub:orders`; tên này không phải một Redis key chứa dữ liệu.
- **Subscriber:** client đã đăng ký nhận thông điệp trên channel bằng `SUBSCRIBE` hoặc thông qua pattern bằng `PSUBSCRIBE`.

```text
         Order service
           Publisher
               |
               | PUBLISH demo:pubsub:orders "order-42:PAID"
               v
       +-----------------------+
       |         Redis         |
       | Channel: orders       |
       | (không có event log)  |
       +-----------------------+
          |          |         |
          v          v         v
       Dashboard   Cache A    Audit UI
       đang sub    đang sub   đang sub
          |          |         |
       nhận tin   nhận tin   nhận tin

      Service D chưa SUBSCRIBE
               |
               v
     không có thông điệp đợi sẵn
```

Một lần `PUBLISH` có thể chuyển thông điệp cho **nhiều subscriber**. Redis Pub/Sub không tự chọn một subscriber để xử lý theo kiểu chia việc (*competing consumers*). Đó là **broadcast tới các subscription phù hợp**.

### 2.1. Channel không phải Redis key

So sánh:

| Thuộc tính | Redis key | Pub/Sub channel |
| --- | --- | --- |
| Tên ví dụ | `cache:user:42` | `events:user:42` |
| Có kiểu String/Hash/Stream? | Có, tùy dữ liệu | Không |
| `GET`/`HGET`? | Đọc giá trị của key đúng kiểu | Không thể dùng để đọc lịch sử channel |
| `EXPIRE`/`TTL`? | Áp dụng cho key | Không có TTL của “thông điệp trong channel” |
| `PUBLISH`? | Không dùng để cập nhật giá trị key | Phát trực tiếp vào channel |
| Lưu vào AOF/RDB? | Theo chính sách persistence | Thông điệp Pub/Sub **không được lưu như một log để replay** |

Có thể đặt **trùng chuỗi tên** giữa một Redis key và một channel, nhưng chúng thuộc hai không gian khái niệm khác nhau. Trong production, nên dùng namespace khác biệt rõ để tránh nhầm lẫn.

### 2.2. Pub/Sub không gắn với Redis database index

Thông điệp Pub/Sub **không được tách riêng theo `SELECT 0`, `SELECT 1`...** như các Redis key trong standalone. Client ở các database logic khác nhau có thể trao đổi qua cùng tên channel.

Vì vậy, nếu các ứng dụng chia sẻ một Redis instance, cần đưa môi trường/service/tenant vào tên channel, ví dụ:

```text
dev:shop:orders:changed
staging:shop:orders:changed
prod:shop:orders:changed
```

Đây là quy ước **phân loại tên**, không phải cơ chế bảo mật. Quyền thực sự cần được kiểm soát qua ACL và kiến trúc kết nối.

## 3. Thực hành đầu tiên với hai cửa sổ redis-cli

Giả định Redis đã chạy trong môi trường thử nghiệm và client có quyền dùng Pub/Sub. Mở hai terminal riêng.

**Terminal A — subscriber:**

```redis
SUBSCRIBE demo:pubsub:orders
```

Redis trả một xác nhận đăng ký, ví dụ về cấu trúc RESP:

```text
["subscribe", "demo:pubsub:orders", 1]
```

Con số cuối là **số subscription đang hoạt động đối với connection**, không phải số thông điệp đang đợi.

**Terminal B — publisher:**

```redis
PUBLISH demo:pubsub:orders "order-42:PAID"
```

**Terminal A** nhận sự kiện:

```text
["message", "demo:pubsub:orders", "order-42:PAID"]
```

Terminal B nhận một số nguyên biểu thị **số bên nhận được Redis tính khi phát**, thường là `1` trong bài lab chỉ có một subscriber trực tiếp, không có pattern hay client khác.

**Quan sát quan trọng:** nếu terminal A chưa đăng ký trước lúc B publish, A **không nhận bù** thông điệp cũ khi đăng ký sau đó.

### 3.1. Phân biệt confirm đăng ký với thông điệp

Phản hồi `SUBSCRIBE` gồm:

- Loại sự kiện `subscribe`.
- Tên channel.
- Số subscription hiện tại trên kết nối.

Phản hồi khi có dữ liệu gồm:

- Loại `message`.
- Tên channel.
- Payload do publisher gửi.

Đừng viết client coi mọi phản hồi trong trạng thái subscribed là payload nghiệp vụ. Client Java nên dùng callback đúng loại sự kiện.

### 3.2. Channel không cần tạo trước

Không có bước `CREATE CHANNEL`. Publisher có thể gọi:

```redis
PUBLISH demo:pubsub:new-channel "hello"
```

dù chưa có ai subscribe. Redis không cần tạo một key/queue cho channel và không để lại backlog để subscriber đến sau truy xuất.

## 4. Ngữ nghĩa giao nhận: “at-most-once” thực sự có nghĩa gì?

Redis mô tả Pub/Sub thông thường bằng **ngữ nghĩa giao nhận at-most-once**: một thông điệp được phát vào những subscription đang phù hợp, nhưng **không có cơ chế phát lại** nếu subscriber không nhận được do mất mạng hoặc không xử lý kịp.

Với một đường đăng ký cụ thể:

- Redis không chờ ứng dụng xác nhận đã xử lý.
- Redis không lưu bản tin vào hàng đợi để retry cho subscriber offline.
- Redis không cấp consumer offset hoặc pending entries.
- Redis không cung cấp lệnh nhận lại một thông điệp đã bỏ lỡ.

### 4.1. Không nhầm at-most-once với “mọi subscriber chắc chắn nhận một lần”

“At-most-once” **không phải** cam kết “chắc chắn đến đúng một lần” (*exactly-once*). Những tình huống sau vẫn xảy ra:

| Tình huống | Redis Pub/Sub thông thường |
| --- | --- |
| Subscriber đã đăng ký và kết nối khỏe | Redis cố gửi thông điệp theo subscription |
| Subscriber chưa đăng ký | Không có tin chờ; bỏ lỡ |
| Subscriber mất kết nối khi publish | Không có replay tự động |
| Subscriber nhận nhưng callback lỗi | Redis không nhận ACK để gửi lại |
| Subscriber reconnect sau 30 giây | Chỉ nhận thông điệp mới sau khi đăng ký lại |
| Publisher retry vì không chắc PUBLISH đã chạy | Có thể tạo **hai lần publish cùng nội dung** |
| Một subscriber đăng ký kênh và pattern cùng khớp | Có thể nhận **nhiều delivery** cho cùng lần publish |

Điểm cuối rất quan trọng: cùng một client có thể đăng ký **nhiều đường phù hợp**. Vì thế không diễn giải at-most-once thành “một payload tuyệt đối không bao giờ xuất hiện hai lần ở ứng dụng”.

### 4.2. Ba cấp độ “thành công” khác nhau

```text
1. Publisher gửi PUBLISH, Redis thực thi lệnh.
                |
                v
2. Redis đưa dữ liệu vào đường gửi của subscriber.
                |
                v
3. Ứng dụng subscriber nhận, parse, xử lý, commit DB.
```

`PUBLISH` **không xác nhận bước 3**.

Ngay cả khi server báo đã gửi cho một subscriber, subscriber có thể:

- Bị ngắt TCP ngay sau đó.
- Đang xử lý message nhưng process crash.
- Parse lỗi do schema thay đổi.
- Gọi dịch vụ ngoài thất bại.
- Ghi database thất bại.
- Bỏ qua do code lọc sai.

Nếu cần biết “một đơn hàng đã được xử lý thành công bởi billing worker”, phải dùng **protocol có ACK/trạng thái xử lý ở tầng thích hợp**, không dựa vào `PUBLISH` reply.

### 4.3. Định nghĩa “message lost” theo góc nhìn ứng dụng

Một message có thể được Redis tính là đã gửi nhưng **không tạo được side effect mong muốn**. Về mặt nghiệp vụ, nó vẫn là **thông báo đã bị bỏ lỡ hoặc xử lý thất bại**. Redis Pub/Sub không có thông tin để tự sửa kết quả đó.

Không nên viết cam kết SLA “đã publish thì subscriber chắc chắn cập nhật cache/DB” nếu không có cơ chế đối soát.

## 5. Bài lab quan trọng: Pub/Sub không lưu lịch sử

Đây là thử nghiệm giúp ghi nhớ giới hạn lưu trữ bằng quan sát trực tiếp.

### 5.1. Publish khi không có subscriber

Đảm bảo **không có client** nào đang `SUBSCRIBE` hoặc `PSUBSCRIBE` khớp với channel này trong lab.

**Terminal B:**

```redis
PUBLISH demo:pubsub:no-replay "event-before-subscribe"
```

Trong môi trường không có subscriber phù hợp, kết quả thường là:

```text
(integer) 0
```

Sau đó ở **Terminal A**:

```redis
SUBSCRIBE demo:pubsub:no-replay
```

**Kỳ vọng:** A chỉ nhận thông báo xác nhận subscribe và **không nhận lại** payload `event-before-subscribe`.

### 5.2. Publish sau khi subscriber đã sẵn sàng

Trong Terminal B:

```redis
PUBLISH demo:pubsub:no-replay "event-after-subscribe"
```

Lúc này A nhận `event-after-subscribe`. Hai message có cùng channel, nhưng chỉ message được publish **khi subscriber đang đăng ký** mới có cơ hội giao đến A.

### 5.3. Ngắt kết nối rồi đăng ký lại

1. Đóng Terminal A hoặc gửi `UNSUBSCRIBE`/ngắt connection phù hợp.
2. Ở B, publish một tin `during-disconnect`.
3. Mở A, đăng ký lại channel.
4. Ở B, publish `after-reconnect`.

**Kỳ vọng:** A không có cách dùng `SUBSCRIBE` để yêu cầu Redis phát lại `during-disconnect`; A chỉ nhận các tin xuất hiện sau khi đăng ký trở lại.

### 5.4. Không có lệnh replay

Redis Pub/Sub không có tương đương với:

- `XRANGE` của Streams để đọc lịch sử theo ID.
- `XREAD` để tiếp tục từ offset.
- `XREADGROUP` và `XACK` để giao việc, xác nhận.
- Danh sách pending (*PEL*) để nhận lại job của worker chết.

Vì vậy, **không cố làm “replay” bằng cách gửi lại `SUBSCRIBE`**. Nó chỉ tái đăng ký, không truy xuất thông điệp trước đó.

## 6. PUBLISH trả số gì và không trả số gì?

Cú pháp:

```redis
PUBLISH channel message
```

Ví dụ:

```redis
PUBLISH demo:pubsub:orders "{\"orderId\":\"o42\",\"status\":\"PAID\"}"
```

Giá trị trả về là **số subscriber mà Redis báo đã gửi thông điệp**, theo cách Redis tính đối với node/mô hình triển khai đang chạy.

Giá trị đó **không phải**:

- Số đơn hàng được cập nhật.
- Số service xử lý xong.
- Số lượt ghi thành công vào database.
- Số message được lưu cho lần sau.
- ACK nghiệp vụ từ ứng dụng.
- Bảo đảm publisher biết mọi subscriber trên toàn Redis Cluster.

### 6.1. Vì sao không lấy PUBLISH count làm ACK?

Giả sử `PUBLISH` trả `3` vì có ba subscription phù hợp. Subscriber 1 parse thành công, subscriber 2 bị lỗi database, subscriber 3 vừa nhận thì process chết. Redis vẫn không có cơ chế để báo publisher “chỉ 1/3 xử lý nghiệp vụ thành công”.

Nếu một service cần nhận ACK, hãy thiết kế **thông điệp phản hồi** ở tầng ứng dụng hoặc, phù hợp hơn với giao việc có retry, chuyển sang Redis Streams/hệ message broker có trạng thái giao nhận.

### 6.2. Trong Redis Cluster, số trả về không phải tổng toàn cục

Với **Pub/Sub thường trên Redis Cluster**, thông điệp có thể được chuyển tiếp trong cluster đến client subscribe ở những node khác nhau. Tuy nhiên, số trả về của `PUBLISH` trong cluster **chỉ tính những client subscriber kết nối tới cùng node với client phát** theo ngữ nghĩa được Redis mô tả cho cluster.

Vì vậy, ngay cả câu hỏi “có tổng cộng bao nhiêu client trong cluster thực sự nhận?” cũng **không thể trả lời chỉ từ một giá trị `PUBLISH`**.

### 6.3. Khi subscriber đăng ký chồng lấp

Một client đăng ký cùng channel trực tiếp **và** một pattern khớp channel có thể nhận hai callback logic cho cùng một lần publish. Không dùng số đếm publisher làm số client duy nhất hoặc số lượt xử lý nghiệp vụ.

## 7. SUBSCRIBE, UNSUBSCRIBE và trạng thái kết nối

Các lệnh cơ bản:

```redis
SUBSCRIBE channel1 [channel2 ...]
UNSUBSCRIBE [channel1 [channel2 ...]]
```

Ví dụ:

```redis
SUBSCRIBE demo:pubsub:orders demo:pubsub:payments
```

Redis báo xác nhận từng channel. Trong một connection, subscriber có thể giữ nhiều subscription.

### 7.1. SUBSCRIBE là trạng thái nhận message, không phải một GET

`SUBSCRIBE` không trả một payload rồi kết thúc ngay. Client có thể ở trạng thái **đợi và nhận liên tục** cho đến khi unsubscribe hoặc ngắt kết nối.

Với giao thức **RESP2**, connection ở trạng thái subscribed bị giới hạn loại lệnh có thể gửi (chẳng hạn subscription management, `PING` và một số lệnh điều khiển). Với **RESP3**, server hỗ trợ gửi thêm những loại command phù hợp trong khi subscribed, nhưng khả năng cụ thể còn phụ thuộc client.

Trong ứng dụng Java thực tế, nên dùng **connection riêng cho subscriber**, không dùng cùng connection để thực hiện request/transaction khác trong luồng nghiệp vụ thông thường.

### 7.2. UNSUBSCRIBE không xóa message đã lưu

Không có message backlog để xóa. `UNSUBSCRIBE` chỉ **hủy đăng ký**. Khi đăng ký lại, subscriber không có vị trí offset để bắt đầu từ đoạn đã bỏ lỡ.

### 7.3. Reconnect cần đăng ký lại

Khi TCP connection đứt, subscription trên connection cũ không còn hiệu lực. Tầng Java client cần:

1. Phát hiện disconnect/error.
2. Tạo lại connection theo backoff và giới hạn.
3. Thực hiện `SUBSCRIBE` hoặc `PSUBSCRIBE` lại.
4. Khởi động lại bộ đo health và phiên xử lý.
5. Nếu nghiệp vụ cần, **đối soát trạng thái** từ nguồn dữ liệu chính.

Reconnect giải quyết khả năng tiếp nhận **tin mới trong tương lai**; không hồi phục những thông báo phát khi offline.

## 8. PSUBSCRIBE: đăng ký theo mẫu và chuyện trùng thông điệp

Redis hỗ trợ pattern subscription:

```redis
PSUBSCRIBE demo:pubsub:order:*
```

Cú pháp:

```text
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern [pattern ...]]
```

Pattern có cú pháp wildcard kiểu glob như `*`, `?` và tập ký tự trong `[]`. Ví dụ `demo:pubsub:order:*` có thể khớp:

```text
demo:pubsub:order:created
demo:pubsub:order:paid
demo:pubsub:order:cancelled
```

### 8.1. Phản hồi pattern khác phản hồi channel

Khi nhận qua `PSUBSCRIBE`, Redis báo dạng logic:

```text
["pmessage", "demo:pubsub:order:*",
             "demo:pubsub:order:paid",
             "order-42"]
```

Trong đó:

- `pmessage` là loại delivery qua pattern.
- Trường thứ hai là **pattern** đã match.
- Trường thứ ba là **channel thực sự** được publish.
- Trường cuối là payload.

Khi nhận qua `SUBSCRIBE` trực tiếp, loại là `message` và không có trường pattern.

### 8.2. Một publisher, nhiều callback ở cùng subscriber

Nếu một connection đồng thời có:

```redis
SUBSCRIBE demo:pubsub:order:paid
PSUBSCRIBE demo:pubsub:order:*
```

thì khi publish vào `demo:pubsub:order:paid`, cùng connection có thể nhận:

```text
message:  channel=demo:pubsub:order:paid
pmessage: pattern=demo:pubsub:order:*,
          channel=demo:pubsub:order:paid
```

Một subscriber đăng ký **nhiều pattern chồng lấp** cũng có thể nhận nhiều `pmessage`. Đây là trường hợp **trùng delivery qua các đường subscribe**, không phải Redis lưu và retry một message.

Nếu ứng dụng yêu cầu một side effect cho một event, cần:

- Hạn chế đăng ký chồng lấp; và/hoặc
- Đưa `eventId` vào payload, xử lý idempotent ở consumer.

### 8.3. Pattern không thay đổi ngữ nghĩa lưu trữ

`PSUBSCRIBE` giúp chọn nhiều channel, **không** tạo log, backlog hoặc replay. Subscriber offline vẫn bỏ lỡ các message khớp pattern trong thời gian vắng mặt.

## 9. PUBSUB: xem trạng thái đăng ký, không phải xem lịch sử

Redis có nhóm lệnh quản trị/quan sát:

```redis
PUBSUB CHANNELS [pattern]
PUBSUB NUMSUB [channel ...]
PUBSUB NUMPAT
```

Ý nghĩa:

| Lệnh | Cung cấp | Không cung cấp |
| --- | --- | --- |
| `PUBSUB CHANNELS` | Danh sách channel đang có **đăng ký trực tiếp** phù hợp | Danh sách tất cả channel từng được publish |
| `PUBSUB NUMSUB ch1 ch2` | Số đăng ký trực tiếp theo các channel được hỏi | Tổng subscriber qua pattern; ACK |
| `PUBSUB NUMPAT` | Số pattern subscription trên server/nút được hỏi | Số ứng dụng hoặc số event đã xử lý |
| `PUBLISH` | Gửi message và nhận số do Redis tính | Lịch sử, offset, trạng thái hoàn tất |

### 9.1. CHANNELS không phải một key catalog

Nếu không có subscriber, một channel có thể không xuất hiện trong `PUBSUB CHANNELS` dù hàng nghìn lần `PUBLISH` từng gửi vào tên đó. Redis không tạo bản ghi catalog vĩnh viễn cho mỗi channel từng được sử dụng.

### 9.2. NUMSUB không tính pattern subscription

Một client chỉ đăng ký:

```redis
PSUBSCRIBE demo:pubsub:order:*
```

không nhất thiết làm `PUBSUB NUMSUB demo:pubsub:order:paid` tăng, vì `NUMSUB` **không tính subscriber qua pattern** trong số subscriber trực tiếp của channel.

Đừng dùng `NUMSUB=0` để kết luận “không ai có thể nhận message” nếu tồn tại pattern matching.

### 9.3. Chỉ số trong cluster mang phạm vi node

Trong Redis Cluster, các lệnh `PUBSUB` để introspect trạng thái subscription thông thường chủ yếu phản ánh **các client kết nối tới node** tương ứng. Không ghép một lần quan sát trên một node thành số người đăng ký trên toàn hệ thống.

Các kết nối subscribe có thể vào node khác nhau, còn khi topology thay đổi client có thể reconnect sang nơi khác. Dashboard cần nêu rõ **phạm vi thu thập**, không công bố số cluster-wide dựa trên một node.

## 10. Subscriber chậm, bộ đệm đầu ra và nguy cơ mất tin

Một Pub/Sub subscriber có thể nhận message chậm hơn tốc độ publisher phát. Redis có thể phải lưu **dữ liệu chưa gửi xong trong bộ đệm đầu ra của connection**. Nhưng đây là **bộ đệm truyền tải tạm thời**, không phải message queue bền vững có offset.

```text
             Publisher 10000 msg/s
                       |
                       v
                    Redis
                       |
           Client output buffer tăng
                       |
       Subscriber chỉ đọc 100 msg/s
                       |
              Bộ đệm chạm giới hạn
                       |
             Redis ngắt connection
                       |
      Message bị bỏ lỡ; reconnect không replay
```

Redis có cấu hình giới hạn bộ đệm client, bao gồm các chính sách dành cho loại client Pub/Sub, thường qua `client-output-buffer-limit`. Khi vượt giới hạn thích hợp, Redis có thể **ngắt kết nối subscriber** để bảo vệ tài nguyên.

### 10.1. Vì sao không tăng buffer vô hạn?

Tăng buffer có thể giảm một số lần disconnect khi traffic bùng nổ ngắn, nhưng:

- Tốn RAM của Redis.
- Không giải quyết subscriber quá chậm về lâu dài.
- Không tạo ACK hoặc persistence.
- Khi process/network fail, dữ liệu chưa giao vẫn không replay.
- Có thể làm một connection ảnh hưởng độ ổn định máy chủ.

Giải pháp chính thường là tối ưu consumer, giảm kích thước/thời lượng callback, giới hạn tốc độ publisher, chia workload hoặc chuyển sang mô hình broker có lưu trữ nếu cần.

### 10.2. Không coi “đã vào socket” là “đã hoàn thành”

Ngay cả khi Redis đã đưa message vào buffer hay hệ điều hành nhận dữ liệu, ứng dụng có thể chưa xử lý. Không có ACK Pub/Sub để xác nhận completion end-to-end.

### 10.3. Pub/Sub không tạo backpressure bền vững

Một queue bền có thể lưu backlog khi consumer chậm, để consumer xử lý tiếp trong giới hạn retention và tài nguyên. Redis Pub/Sub không tự chuyển những message chưa xử lý thành một hàng đợi an toàn. Nếu tốc độ phát vượt khả năng nhận liên tục, thiết kế phải chấp nhận **mất thông báo** hoặc đổi công nghệ.

## 11. Thứ tự thông điệp: phạm vi nào có thể dựa vào?

Với một subscription sống trên một connection, Redis xử lý các lệnh publish theo thứ tự trên server và gửi các thông điệp phù hợp theo thứ tự đó trong đường kết nối đang hoạt động.

Nhưng không nên nâng đặc tính này thành những cam kết rộng hơn:

- **Không có sequence number mặc định** trong payload Pub/Sub.
- **Không có offset** để chứng minh consumer nhận liên tục không bị mất tin.
- **Không có total order xuyên mọi channel, node, service và luồng ngoài Redis** được bảo đảm ở tầng nghiệp vụ.
- Khi nhiều publisher chạy trên các kết nối khác nhau, thứ tự được Redis xử lý có thể **khác thứ tự sự kiện phát sinh ở nguồn**.
- Khi subscriber reconnect, không có cách yêu cầu “bắt đầu từ message N+1”.
- Khi subscriber đăng ký chồng lấp pattern/direct, thứ tự và số delivery callback cần được hiểu theo những subscription thực tế.

### 11.1. Tự mang eventId, version và thời gian nghiệp vụ

Một payload JSON gợi ý:

```json
{
  "eventId": "evt-01j9abc",
  "type": "order_status_changed",
  "orderId": "o42",
  "version": 8,
  "occurredAt": "2026-11-29T10:00:00+07:00",
  "status": "PAID"
}
```

`eventId` giúp nhận diện trùng lặp do retry/pattern; `version` giúp kiểm tra dữ liệu đang nhận có còn mới so với trạng thái hiện tại; `occurredAt` là thông tin nguồn cung cấp, không tự là đồng hồ đồng bộ tuyệt đối giữa các service.

Các trường này **không biến Pub/Sub thành log**. Chúng chỉ giúp ứng dụng đối soát khi dữ liệu gốc còn tồn tại ở nơi khác.

## 12. Redis Cluster: Pub/Sub thông thường và Sharded Pub/Sub

Redis Cluster có hai mô hình cần phân biệt:

1. **Pub/Sub thông thường** với `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE`.
2. **Sharded Pub/Sub** (Redis 7.0+) với `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE`.

### 12.1. Pub/Sub thông thường trong cluster

Với Pub/Sub thường, message được phân phối trong cluster để các subscriber phù hợp có thể nhận dù kết nối vào các node khác nhau.

Tên channel thông thường **không bị ràng buộc như một Redis key nhiều slot** trong `MGET` hay Lua. Đây là mô hình giao tiếp broadcast và không nhất thiết co-locate message với data key của cùng tên.

Nhưng traffic Pub/Sub có thể tạo **chi phí truyền tin giữa các node** khi số lượng message lớn.

### 12.2. Sharded Pub/Sub đưa channel vào hash slot

Sharded Pub/Sub được giới thiệu từ Redis 7.0 nhằm **giảm phạm vi lan truyền message** trong Cluster. Tên **shard channel** được ánh xạ tới hash slot; message được phân phối trong phạm vi shard tương ứng thay vì broadcast toàn cluster theo cơ chế thường.

Ví dụ:

```redis
SSUBSCRIBE demo:shard:{tenant42}:updates
```

Ở terminal publisher, dùng:

```redis
SPUBLISH demo:shard:{tenant42}:updates "changed"
```

Các lệnh này **không thay thế trực tiếp** `PUBLISH`/`SUBSCRIBE`. Subscriber thường trên channel có cùng tên không mặc nhiên tương đương với shard subscriber.

Sharded Pub/Sub vẫn là **Pub/Sub không lưu backlog**, không có ACK hay replay sau disconnect.

### 12.3. Quy tắc slot và routing của shard channel

Sharded Pub/Sub sử dụng slot để xác định shard phục vụ channel. Client cluster-aware phải kết nối/routing theo node của shard thích hợp. Trong cluster, các node của shard liên quan có thể phục vụ subscription theo quy tắc Redis; không nên gửi `SPUBLISH` vào một node bất kỳ rồi mong kết quả tương tự ordinary `PUBLISH` nếu client không xử lý routing.

Có thêm công cụ quan sát:

```redis
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

Khi triển khai, hãy kiểm tra semantics của những chỉ số này theo phiên bản Redis và phạm vi node/shard đang quan sát; cũng không được diễn giải chúng là ACK nghiệp vụ.

### 12.4. Hash tag cho shard channel có mục đích khác hash tag cho key transaction

```text
Redis key:
  prod:shop:{order42}:status

Shard channel:
  prod:shop:notice:{order42}:changed
```

Hai tên có cùng tag `order42` sẽ hash về cùng slot, thuận tiện nếu muốn đặt notification gần vùng dữ liệu liên quan. Nhưng điều này **không tạo giao dịch nguyên tử giữa SET và SPUBLISH** theo cách một durable outbox hoạt động.

Chọn shard channel theo cách phân phối subscriber/traffic, không chỉ sao chép cấu trúc key mà chưa xem routing và hot slot.

## 13. Keyspace notifications cũng là thông báo không bền

Redis có tính năng **keyspace notifications**: phát thông báo khi một số thao tác với Redis key xảy ra, ví dụ key bị xóa, hết hạn hoặc bị sửa. Chúng thường dùng các channel dạng:

```text
__keyspace@0__:demo:key
__keyevent@0__:expired
```

Cấu hình qua `notify-keyspace-events` để bật nhóm sự kiện mong muốn. Ví dụ trong **môi trường lab standalone**:

```redis
CONFIG SET notify-keyspace-events Ex
PSUBSCRIBE "__keyevent@0__:expired"
```

Giải thích:

- `E` bật thông báo dạng **keyevent**.
- `x` bật nhóm sự kiện liên quan **expired**.
- Các nhóm sự kiện khác có ký hiệu riêng; không bật hết khi chưa đánh giá tải và yêu cầu.
- Trên hệ thống được quản lý, lệnh `CONFIG SET` có thể bị hạn chế; không thay đổi cấu hình production khi chỉ để thử học.

Ở terminal khác:

```redis
SET demo:pubsub:ttl-key "value" EX 2
```

Nếu subscriber đang hoạt động và key thực sự hết hạn, có thể nhận một sự kiện `expired`. Thời điểm phát expired **không được bảo đảm chính xác tuyệt đối ở mốc TTL bằng 0**; Redis có cơ chế phát hiện/xử lý expiration.

### 13.1. Keyspace notifications không phải change data capture bền vững

- Không lưu lịch sử khi subscriber offline.
- Không có ACK.
- Không bảo đảm sự kiện đến đúng mốc mili giây.
- Có thể làm tăng tải khi bật nhiều nhóm sự kiện.
- Trong Redis Cluster, cần hiểu phạm vi node tạo sự kiện và cách subscribe/quan sát phù hợp.
- Không thay thế database change log hay transactional outbox.

Nếu dùng keyspace event để xóa cache ở ứng dụng khác, cần có TTL, version hoặc cơ chế kiểm tra lại trạng thái nhằm giảm hậu quả khi mất thông báo.

## 14. So sánh Redis Pub/Sub, Redis Streams và List

| Tiêu chí | Redis Pub/Sub | Redis Streams | Redis List |
| --- | --- | --- | --- |
| Mục tiêu | Phát **thông báo trực tiếp** tới subscriber | Nhật ký entry có ID, đọc lại và xử lý theo group | Hàng đợi/deque đơn giản |
| Khi không có consumer | Message không được lưu để nhận sau | Entry có thể được giữ cho tới trim/xóa/TTL/eviction | Phần tử vẫn trong List nếu chưa pop/xóa |
| Đọc lại | **Không** | Có thể qua `XRANGE`/`XREAD` nếu entry còn | Không có log offset; phần tử pop đã rời List |
| ID của message | Không tự cấp ID log | Stream ID như `milliseconds-sequence` | Không có ID riêng mặc định |
| ACK xử lý | Không có | `XACK` trong consumer group | Phải tự thiết kế nếu cần |
| Pending/reclaim | Không có | PEL, `XPENDING`, `XAUTOCLAIM`/`XCLAIM` | Cần thiết kế riêng |
| Chia việc giữa worker | Broadcast, mỗi subscriber phù hợp có thể nhận | Consumer group phân phối entry trong group | Pop có thể chia việc; reliable pattern phức tạp hơn |
| Phát lại sau offline | Không | Có nếu entry chưa bị loại và đọc đúng cursor | Có thể pop phần tử còn nằm trong List |
| Độ bền | Không giữ lịch sử Pub/Sub | Tùy persistence, replication, retention và failover | Tùy persistence và retention của key |
| Tính đúng một lần | Không mặc định | Không mặc định; cần idempotency/transaction nghiệp vụ | Không mặc định |

### 14.1. Khi nào chọn Pub/Sub?

Phù hợp:

- Làm mới trang realtime khi mất một notification vẫn có polling/version fallback.
- Báo “dữ liệu đã thay đổi” để consumer **đọc trạng thái hiện hành** từ nguồn sự thật.
- Tín hiệu cache invalidation **có TTL, đối soát hoặc kiểm tra version**.
- Broadcast trạng thái liveness/ephemeral mà sự kiện cũ không còn giá trị.
- Điều khiển UI cập nhật nhanh, không phải workflow có ACK.

Không phù hợp khi:

- Mọi event thanh toán phải xử lý.
- Worker offline vẫn phải nhận job tồn đọng.
- Cần retry/ACK và lịch sử lỗi.
- Cần replay để tái tạo trạng thái.
- Cần audit hay đối soát có tính pháp lý/tài chính.
- Message chứa đơn hàng/tiền mà bỏ sót sẽ làm mất tính nhất quán.

### 14.2. Streams có giải quyết mọi thứ không?

Redis Streams thêm khả năng lưu entry, đọc theo ID và consumer group với ACK; nhưng **không tự cho exactly-once hoặc lưu bền tuyệt đối**. Cần xem:

- AOF/RDB, replication/failover.
- Retention, trim, TTL/eviction.
- Pending, claim và retry.
- Idempotency ở consumer.
- Atomicity giữa Redis và database nghiệp vụ.

Đừng chuyển sang Streams rồi mặc định rằng mọi rủi ro đã biến mất. Hãy thiết kế bảo đảm giao nhận end-to-end theo yêu cầu cụ thể.

## 15. Mô hình “notify + fetch”: dùng Pub/Sub làm tín hiệu

Một kiến trúc thực dụng là **không đưa toàn bộ sự thật vào message Pub/Sub**, mà chỉ phát “state changed”. Dữ liệu thật nằm ở database hoặc key có version.

```text
    Order service
       |
       | 1. Commit trạng thái mới ở nguồn sự thật
       v
  DB/State Store (order42 version 8)
       |
       | 2. PUBLISH hint "order42 changed v8"
       v
    Redis Pub/Sub
       |
       v
  Dashboard subscriber
       |
       | 3. Fetch bản ghi hiện tại từ API/DB/Redis
       v
  Hiển thị version mới nhất
```

### 15.1. Vì sao mô hình này chịu mất thông báo tốt hơn?

Nếu dashboard bỏ lỡ thông báo version 8:

- Lần refresh định kỳ có thể lấy version mới.
- Một request API tiếp theo có thể kiểm tra server version.
- Khi reconnect, client chủ động đồng bộ snapshot.
- Cache có TTL hoặc quy tắc kiểm tra version có thể tự hồi phục dần.

Nếu message là **nguồn dữ liệu duy nhất** chứa thay đổi không được lưu ở nơi khác, mất message sẽ khiến ứng dụng không thể khôi phục trạng thái.

### 15.2. Có thể mất tin giữa commit và publish

Vẫn còn một khoảng trống:

```text
Commit DB thành công
       |
       x  Service crash trước khi PUBLISH
       |
Không có notification
```

Nếu notification chỉ là **hint**, ứng dụng có thể chấp nhận và có đường đồng bộ khác. Nếu sự kiện **bắt buộc phải được phát** sau commit, cân nhắc **transactional outbox** lưu event cùng transaction database rồi giao cho publisher/broker có cơ chế retry.

Redis Pub/Sub không có transaction phân tán tự động với PostgreSQL hay dịch vụ thanh toán.

### 15.3. Phiên bản giúp tránh ghi đè dữ liệu cũ

Ví dụ client đang có order version 9 nhưng nhận notification version 8 từ một đường xử lý chậm. Không nên ghi đè UI/cache bằng state cũ. Hãy so sánh version, bỏ qua thông tin đã cũ hoặc fetch bản mới nhất.

Cách này xử lý **thứ tự xử lý phía ứng dụng**, không tạo replay cho những event đã mất.

## 16. Java với Jedis: subscriber và publisher

Jedis là Redis client phổ biến cho Java. Những phiên bản Jedis khác nhau có API hỗ trợ kết nối/cluster riêng, nhưng mô hình `JedisPubSub` và `subscribe` cho Pub/Sub thông thường là ví dụ phù hợp để học.

### 16.1. Subscriber chạy liên tục

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class OrderNotificationSubscriber {
    public static void main(String[] args) {
        String channel = "demo:pubsub:orders";

        JedisPubSub listener = new JedisPubSub() {
            @Override
            public void onMessage(String receivedChannel, String message) {
                System.out.println(
                    "channel=" + receivedChannel + ", data=" + message
                );

                // Demo: chỉ log, KHÔNG tự coi đây là ACK.
                // Trong app thật, parse JSON, validate schema,
                // xử lý idempotent và tách công việc chậm
                // khỏi callback nhận thông điệp.
            }

            @Override
            public void onSubscribe(String receivedChannel, int count) {
                System.out.println(
                    "subscribed=" + receivedChannel + ", total=" + count
                );
            }
        };

        // subscribe() blocks until unsubscribed or connection closes.
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.subscribe(listener, channel);
        }
    }
}
```

### 16.2. Publisher ở một process khác

```java
import redis.clients.jedis.Jedis;

public final class OrderNotificationPublisher {
    public static void main(String[] args) {
        String channel = "demo:pubsub:orders";
        String payload = """
            {"eventId":"evt-001","orderId":"o42",
             "type":"order_status_changed","version":8}
            """;

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            long sent = jedis.publish(channel, payload);
            System.out.println("Redis publish count = " + sent);
        }
    }
}
```

Mẫu `"""` là Java text block (Java 15+). Nếu dự án Java cũ hơn, dùng chuỗi đã escape hoặc JSON serializer.

**Điều kiện để tái hiện:** chạy subscriber trước, đợi xác nhận `onSubscribe`, rồi chạy publisher. Nếu chạy publisher trước, subscriber sẽ **không nhận bù** tin.

### 16.3. Vì sao phải dành connection riêng cho subscriber?

`jedis.subscribe(...)` thường **chặn thread gọi** cho tới khi unsubscribe/mất kết nối. Nếu dùng cùng connection để gọi `GET` hoặc `SET` từ các thread khác một cách không kiểm soát, bạn có thể vi phạm mô hình sử dụng connection của client.

Production nên dùng:
- Một thành phần subscriber với connection riêng.
- Một client/pool riêng cho command request/response.
- Thread lifecycle/shutdown rõ ràng.
- Reconnect/backoff có giới hạn.
- Callback không làm công việc chậm vô hạn trên luồng nhận.
- Metrics về connection, message received, decode error và thời gian xử lý.

### 16.4. Không bắt exception rồi giả vờ đã nhận dữ liệu

`onMessage` được gọi khi client nhận được một payload. Nó **không** được gọi cho những message đã mất trong lúc disconnect. Vì vậy không thể lấy số callback sau reconnect để suy chính xác “publisher đã phát tổng cộng bao nhiêu”.

Nếu callback ném exception, cách client xử lý connection phụ thuộc phiên bản/thư viện. Hãy bắt lỗi decode, log an toàn và thiết kế trạng thái lỗi của application rõ ràng.

## 17. Java: reconnect và subscriber lifecycle

Một thiết kế có thể dùng vòng kết nối riêng. Mã dưới đây chỉ là **khung minh họa** để diễn giải lifecycle; không thay thế hệ thống reconnect/phân quyền đầy đủ.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class ReconnectingSubscriber {
    private final AtomicBoolean running = new AtomicBoolean(true);

    public void runForever() {
        long backoffMillis = 500;

        while (running.get()) {
            try (Jedis jedis = new Jedis("localhost", 6379)) {
                JedisPubSub listener = new JedisPubSub() {
                    @Override
                    public void onMessage(String channel, String message) {
                        // Không thực hiện blocking I/O lâu trong callback.
                        System.out.println(channel + ": " + message);
                    }
                };

                jedis.subscribe(listener, "demo:pubsub:orders");
                backoffMillis = 500;
            } catch (Exception error) {
                if (!running.get()) {
                    break;
                }
                System.err.println("subscriber disconnected: " + error);
            }

            if (!running.get()) {
                break;
            }

            try {
                Thread.sleep(backoffMillis);
            } catch (InterruptedException interruption) {
                Thread.currentThread().interrupt();
                break;
            }
            backoffMillis = Math.min(backoffMillis * 2, 30000);
        }
    }

    public void stop() {
        running.set(false);
        // Production: đồng thời đóng connection hoặc unsubscribe
        // để thoát khỏi subscribe() đang block, không chỉ đổi flag.
    }
}
```

### 17.1. Điểm phải hoàn thiện khi dùng thật

Mẫu minh họa còn có những giới hạn cần xử lý trong ứng dụng:

- Cơ chế shutdown cần **đóng đúng connection** hoặc `unsubscribe` để giải phóng lời gọi đang chặn.
- Sau mỗi lần đăng ký lại, phải **fetch/reconcile trạng thái** nếu thông báo có liên quan tính nhất quán.
- Trường hợp connection vẫn sống nhưng không có message không tự chứng minh publisher ngừng hoạt động.
- Nên kết hợp heartbeat/health và khả năng kiểm tra state.
- Tránh tất cả instance reconnect cùng thời điểm bằng exponential backoff có jitter.
- Với Cluster, dùng topology-aware API phù hợp; kết nối đơn ở `localhost` chỉ là demo.

### 17.2. Không có điểm tiếp tục đọc khi reconnect

Redis Streams có cursor ID; Pub/Sub **không**. Vòng lặp ở trên có thể khôi phục việc nhận **message mới**, nhưng **không biết mình bỏ lỡ những event nào**. Nếu dịch vụ yêu cầu tính toán dựa trên mọi event, hãy chọn log/broker có replay thay vì cố bổ sung reconnect.

## 18. Thiết kế tải cao: tránh callback xử lý lâu

Một subscriber làm việc chậm có thể gây tích tụ message ở buffer và cuối cùng bị disconnect.

Mô hình an toàn hơn cho notification không quan trọng:

```text
Redis connection reader
         |
         v
  Queue nội bộ CÓ GIỚI HẠN
         |
         v
 Worker thread xử lý nhanh,
 log/metric lỗi rõ ràng
```

Nhưng **queue nội bộ trong RAM cũng không bền**. Nếu process crash, message đang nằm trong queue nội bộ sẽ mất. Điều đó có thể chấp nhận cho dashboard refresh; không chấp nhận cho payment event phải hoàn tất.

### 18.1. Chiến lược quá tải

Một số lựa chọn cho notification chỉ mang tính gợi ý:

- **Coalescing:** nhiều thông báo “order42 changed” được gộp thành một yêu cầu fetch bản mới.
- **Bounded queue:** giới hạn số thông báo chờ; khi đầy, tăng metric và chủ động khởi động cơ chế resync.
- **Rate limit:** giảm việc publish những sự kiện biến động quá dày, chỉ phát thay đổi quan trọng.
- **Snapshot polling:** định kỳ lấy trạng thái nguồn thay vì tin tất cả notification đều đến.

Nếu không được phép bỏ một thông báo nào, “drop khi queue đầy” không hợp lệ; cần dùng một queue/log bền và có cơ chế nhận lại.

### 18.2. Không tạo channel cho từng event không kiểm soát

Channel là tên logic; một ứng dụng có thể vô tình tạo hàng trăm nghìn subscription/channel pattern phức tạp theo user/device. Dù Redis không lưu lịch sử mỗi channel, subscription và việc match vẫn dùng tài nguyên. Nên thiết kế namespace, số lượng connection và quyền theo quy mô thực tế.

## 19. Bảo mật Pub/Sub và Redis ACL

Channel có thể chứa sự kiện nhạy cảm, dù nó không được lưu lại làm log trong Redis:

```json
{
  "orderId": "o42",
  "customerId": "u42",
  "status": "PAID"
}
```

Một client được phép subscribe có thể nghe toàn bộ message của các channel phù hợp. Cần phân quyền bằng Redis ACL, trong đó Redis hỗ trợ **channel access rules** cho Pub/Sub trên những phiên bản phù hợp. Không coi prefix `prod:` hoặc tên channel là hàng rào bảo mật tự động.

### 19.1. Không gửi secret trong payload

Tránh đưa password, token, dữ liệu thanh toán đầy đủ hoặc PII không cần thiết vào Pub/Sub. Message có thể được nhận bởi nhiều client, nằm tạm trong buffer, xuất hiện trong log application hoặc bị lộ qua cấu hình quyền không chặt.

Nếu cần thông báo, thường chỉ đưa:

- `eventId`.
- `entityId`.
- `version`.
- `type`.
- Một số metadata không nhạy cảm.

Consumer dùng API được phân quyền để tải nội dung chi tiết nếu cần.

### 19.2. Pattern subscription có thể mở rộng phạm vi nghe

`PSUBSCRIBE prod:shop:*` có thể nhận nhiều channel hơn dự kiến. Khi triển khai multi-tenant, không dùng một pattern rộng thiếu kiểm soát quyền để cho client bất kỳ nghe mọi tenant.

### 19.3. Channel naming và dữ liệu không tin cậy

Không ghép tên channel từ input người dùng không kiểm tra. Định nghĩa quy ước encode/validate tenant ID, user ID và phân vùng. Nếu dùng sharded Pub/Sub với hash tag, phải kiểm tra dấu ngoặc `{`/`}` để tránh routing ngoài ý định.

## 20. Kiểm thử giao nhận: những case phải có

Một integration test cần nhiều kết nối độc lập, kết nối mạng thật hoặc Redis lab, chứ không chỉ mock `publish()`.

| Kịch bản | Thiết lập | Kết quả phải kiểm tra |
| --- | --- | --- |
| Subscriber đăng ký trước | A subscribe, chờ ACK; B publish | A có callback cho tin mới |
| Không có subscriber | Publish trước khi subscribe | Không có backlog; subscriber sau không nhận tin cũ |
| Subscriber disconnect | A ngắt, B publish, A reconnect | Không replay message đã bỏ lỡ |
| Nhiều subscriber | A và C cùng subscribe, B publish | Mỗi subscription phù hợp đang sống có thể nhận |
| Đăng ký pattern | A `PSUBSCRIBE order:*` | Nhận `pmessage` đúng pattern/channel |
| Chồng lấp đăng ký | A subscribe trực tiếp và pattern cùng match | Có thể có nhiều delivery cùng payload |
| Publisher retry | Publish rồi giả lập mất reply/retry | Không tự có dedup theo eventId |
| Consumer callback lỗi | Callback cố ý ném lỗi trong lab | Không có server-side ACK/retry |
| Consumer xử lý chậm | Callback chậm, publish burst có kiểm soát | Quan sát buffer, disconnect, rủi ro mất tin |
| Redis restart/failover | Thử trên lab không ảnh hưởng người dùng | Subscriber reconnect, không khôi phục message cũ |
| Nhiều node Cluster | Subscriber ở các node khác nhau | Kiểm tra forwarding, không suy toàn cluster từ PUBLISH count |
| Sharded Pub/Sub | `SSUBSCRIBE`/`SPUBLISH` | Routing theo shard, vẫn không replay |

### 20.1. Quy tắc test đúng

- Chờ **ACK subscribe** trước khi publish trong case kỳ vọng nhận.
- Dùng payload có `eventId` riêng để phân biệt các lần thử.
- Đặt timeout chờ callback, nhưng không coi timeout là bằng chứng Redis luôn làm mất tin.
- Tách kết quả **Redis thực thi** với **ứng dụng hoàn tất xử lý**.
- Không dựa vào thứ tự ngẫu nhiên của các thread Java để khẳng định kết quả.
- Dọn connection/subscription sau test; tránh để subscriber cũ làm sai `PUBLISH` count.

### 20.2. Bộ test không thể chứng minh “không bao giờ mất tin”

Dù chạy một triệu message và tất cả đều đến, điều đó **không thay đổi ngữ nghĩa at-most-once** của Pub/Sub. Cần thiết kế theo những trường hợp failure được mô tả, không nâng kết quả benchmark môi trường khỏe thành cam kết xử lý bền vững.

## 21. Hướng dẫn lựa chọn kiến trúc theo SLA

Chọn theo câu hỏi **“nếu mất một tin thì sao?”**:

| Yêu cầu nghiệp vụ | Phương án phù hợp |
| --- | --- |
| Làm mới badge hoặc dashboard, mất tin có thể refresh | Pub/Sub với polling/fetch fallback |
| Báo một cache entry đã đổi, nhưng TTL/version có thể sửa sai | Pub/Sub như hint, giữ nguồn state authoritative |
| Tất cả event thanh toán cần xử lý lại sau crash | Redis Streams với retention/consumer group hoặc broker bền thích hợp |
| Task cần worker chia tải và ACK | Streams/group hoặc queue có ACK |
| Replay lịch sử để phục hồi read model | Streams/event log bền, hoặc broker chuyên dụng |
| Thống kê số lượt xem thời gian thực không cần exact | Có thể kết hợp Pub/Sub signal và hệ đếm/aggregation riêng |
| Đơn hàng phải đồng bộ với DB commit | Transactional outbox, workflow/orchestration, không chỉ PUBLISH |
| Giao tiếp nhiều service cần exactly-once business effect | Thiết kế idempotency, transaction, source of truth và reconciliation |

### 21.1. Sự khác nhau giữa “notification” và “work item”

Một **notification** thường nói “trạng thái đã đổi, hãy kiểm tra khi cần”. Mất một notification có thể chấp nhận nếu cuối cùng client vẫn fetch trạng thái.

Một **work item** nói “hãy thực hiện thao tác bắt buộc, ví dụ thu tiền/gửi hóa đơn”. Nếu worker không nhận, hậu quả có thể nghiêm trọng. Work item cần **durable queue/log** và chiến lược thất bại rõ ràng.

Không thiết kế work item bắt buộc bằng `PUBLISH` chỉ vì cú pháp đơn giản.

## 22. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| `PUBLISH` trả 1 nghĩa worker đã xử lý xong | Mất tác vụ khi callback lỗi | Chỉ là số người nhận do Redis tính, không phải ACK |
| Không có subscriber thì message được giữ | Dữ liệu không bao giờ được xử lý | Pub/Sub không lưu backlog |
| Reconnect sẽ nhận lại message cũ | Mất trạng thái không được phát hiện | Reconnect chỉ nhận tin mới |
| `SUBSCRIBE` tương đương `XREAD` | Không có offset/replay | Streams dùng cursor, Pub/Sub thì không |
| Một publisher chỉ giao cho một worker | Mỗi worker có thể cùng xử lý | Pub/Sub phát tới mọi subscriber phù hợp |
| At-most-once nghĩa payload không bao giờ trùng | Side effect bị lặp khi pattern/retry | Có thể có nhiều delivery từ subscription chồng lấp hoặc publish lại |
| `PSUBSCRIBE` làm delivery bền hơn | Bỏ lỡ message khi offline | Pattern chỉ là cách chọn channel |
| `PUBSUB CHANNELS` liệt kê mọi channel từng dùng | Kết luận sai về traffic lịch sử | Chỉ quan sát các channel có direct subscription hoạt động |
| `PUBSUB NUMSUB` tính cả pattern | Sai thống kê subscriber | NUMSUB không tính pattern |
| `PUBLISH` count trong Cluster là tổng toàn hệ thống | Sai báo cáo | Phạm vi tính có giới hạn theo node |
| Pub/Sub channel là key | Cố dùng GET/TTL để đọc queue | Channel không lưu key/value |
| Có TTL cho “message trong channel” | Thiết kế sai retention | Không có message history để đặt TTL |
| Redis persistence ghi Pub/Sub để replay | Sau restart vẫn mất tin | AOF/RDB không biến Pub/Sub thành Streams |
| Tăng buffer sẽ không bao giờ mất tin | Out-of-memory/disconnect | Buffer chỉ giúp truyền tải tạm thời |
| Script/transaction với PUBLISH bảo đảm DB bên ngoài | Sai atomicity xuyên hệ | Cần outbox/Saga/transaction phù hợp |
| Sharded Pub/Sub có ACK và replay | Đánh giá sai cơ chế Redis 7+ | Sharding giảm phạm vi truyền, không thêm lịch sử |
| Keyspace notifications là change log bền | Mất sự kiện khi offline | Cũng dựa trên thông báo tạm thời |
| Tên channel có prefix tenant là an toàn | Client thiếu ACL có thể nghe nhầm tenant | Phân quyền Redis ACL và nghiệp vụ |
| Cache invalidation chỉ phụ thuộc Pub/Sub | Cache stale sau mất tin | TTL/version và đối soát khi reconnect |

## 23. Thực hành Redis CLI tổng hợp

Mỗi bài dùng channel `demo:pubsub:lab:*` trên Redis lab. **Không thay đổi cấu hình production** khi thực hiện.

### Bài 1 — Subscriber trực tiếp

Terminal A:

```redis
SUBSCRIBE demo:pubsub:lab:orders
```

Terminal B:

```redis
PUBLISH demo:pubsub:lab:orders "order-100-created"
```

**Kỳ vọng:** A nhận `message` và payload. B có reply số subscriber được tính, không phải số xử lý nghiệp vụ.

### Bài 2 — Không có subscriber

Đóng A và đảm bảo không còn subscriber/pattern tương ứng. B:

```redis
PUBLISH demo:pubsub:lab:no-one "before"
```

Sau đó A đăng ký:

```redis
SUBSCRIBE demo:pubsub:lab:no-one
```

**Kỳ vọng:** không có tin `before` được replay.

### Bài 3 — Ngắt kết nối

A đăng ký, sau đó đóng A; B:

```redis
PUBLISH demo:pubsub:lab:no-one "during-disconnect"
```

A mở lại và subscribe; B:

```redis
PUBLISH demo:pubsub:lab:no-one "after-reconnect"
```

**Kỳ vọng:** A chỉ có cơ hội nhận `after-reconnect`.

### Bài 4 — Hai subscriber đều nhận

A và C cùng đăng ký:

```redis
SUBSCRIBE demo:pubsub:lab:broadcast
```

B:

```redis
PUBLISH demo:pubsub:lab:broadcast "refresh-ui"
```

**Kỳ vọng:** cả A và C nhận khi đang kết nối khỏe. Không có cơ chế chọn đúng một worker.

### Bài 5 — Pattern subscription

A:

```redis
PSUBSCRIBE demo:pubsub:lab:order:*
```

B:

```redis
PUBLISH demo:pubsub:lab:order:paid "o42"
PUBLISH demo:pubsub:lab:order:cancelled "o43"
```

**Kỳ vọng:** A nhận hai `pmessage`, có cả pattern và channel thực.

### Bài 6 — Chồng lấp channel và pattern

Trên **cùng một connection** A, đăng ký channel `demo:pubsub:lab:order:paid` và pattern `demo:pubsub:lab:order:*`. B publish một message vào channel paid.

**Kỳ vọng:** A có thể nhận cả `message` và `pmessage` cho cùng payload. Ứng dụng cần thiết kế tránh side effect lặp.

### Bài 7 — Xem metadata subscription

Ở terminal B (không phải connection đang bị block trong `SUBSCRIBE`):

```redis
PUBSUB CHANNELS demo:pubsub:lab:*
PUBSUB NUMSUB demo:pubsub:lab:orders demo:pubsub:lab:broadcast
PUBSUB NUMPAT
```

**Kỳ vọng:** quan sát trạng thái subscription hiện tại. Chú ý `NUMSUB` không cộng pattern subscriber và channel không được lưu vĩnh viễn.

### Bài 8 — Publisher không có replay API

Sau khi A đã ngắt kết nối và B phát ba message, thử tìm câu lệnh Pub/Sub tương đương:

```text
"read all messages since event-id=5"
```

**Kỳ vọng:** không có lệnh như vậy trong `SUBSCRIBE`. Hãy đề xuất chuyển sang `XADD` và `XREAD`/`XREADGROUP` với Stream ID khi cần replay/ACK.

### Bài 9 — Thử sharded Pub/Sub (Redis 7.0+)

Terminal A trên Cluster lab, dùng client/routing phù hợp:

```redis
SSUBSCRIBE demo:pubsub:lab:shard:{tenant42}
```

Terminal B:

```redis
SPUBLISH demo:pubsub:lab:shard:{tenant42} "hello-shard"
```

**Kỳ vọng:** subscription shard phù hợp có cơ hội nhận; không thể dùng `SUBSCRIBE` thường để thay thế một cách mù quáng, và sau reconnect không có lịch sử.

### Bài 10 — Thiết kế fallback

Giả sử dashboard nhận thông báo `order42 version 8` nhưng không nhận version 9. Hãy bổ sung **một cơ chế fetch version mới khi reconnect hoặc theo chu kỳ**, sao cho người dùng cuối cùng vẫn thấy version 9 dù không có event được replay từ Pub/Sub.

## 24. Tình huống thiết kế: đồng bộ cache giữa các instance Java

Một hệ thống API có ba instance: `api-a`, `api-b`, `api-c`. Mỗi instance có local cache sản phẩm. Khi quản trị viên đổi giá sản phẩm p101, cả ba cache nên được làm mới.

### 24.1. Thiết kế chỉ dùng PUBLISH

```text
Admin cập nhật giá
      |
      v
PUBLISH products:changed p101
      |
      +-- api-a đang online -> evict cache
      +-- api-b đang online -> evict cache
      +-- api-c đang restart -> bỏ lỡ message
```

Khi `api-c` quay lại, nó vẫn có thể giữ cache cũ nếu cache state được giữ theo cơ chế nào đó hoặc ứng dụng nạp snapshot không có kiểm soát version. Pub/Sub không thể phát lại thông báo đã mất.

### 24.2. Cải tiến dựa trên trạng thái nguồn

Thiết kế thực dụng:

1. **Nguồn sự thật** lưu giá mới cùng `version` tăng đơn điệu.
2. Publisher phát hint `product p101 changed to version 9`.
3. Consumer online evict hoặc fetch sản phẩm mới.
4. Khi reconnect, mỗi instance đối soát cache với version hiện tại hoặc làm sạch cache thích hợp.
5. Cache có TTL như một lớp bảo vệ khi bỏ lỡ hint.
6. API quan trọng có thể kiểm tra version hoặc yêu cầu consistency mạnh hơn thay vì chỉ tin cache.

Nếu yêu cầu mỗi thay đổi đều được xử lý bắt buộc, **outbox + durable event log/queue** là mô hình thích hợp hơn.

### 24.3. Câu hỏi kiến trúc

1. Nếu `PUBLISH` trả 0, cập nhật database có bị rollback không? Tại sao?
2. Nếu api-c mất 10 message, có thể dùng `SUBSCRIBE` đọc lại 10 message đó không?
3. Khi subscriber nhận cả channel và matching pattern, điều gì ngăn xử lý cùng event hai lần?
4. Nếu ba instance có ba subscription, Redis Pub/Sub có tự chia 1 message cho đúng một instance không?
5. Nếu chỉ truyền `productId` và `version` thay vì toàn bộ payload, consumer cần làm gì?
6. Khi Redis Cluster đang reshard, ordinary Pub/Sub và sharded Pub/Sub khác nhau như thế nào?
7. Khi nào cần chuyển sang Streams hoặc một message broker khác?

## 25. Checklist trước khi dùng Pub/Sub trong production

1. **Bảo đảm giao nhận:** xác nhận nghiệp vụ cho phép **mất notification**; không hứa at-least-once.
2. **Nguồn sự thật:** dữ liệu bắt buộc được lưu ở DB/Stream/log phù hợp, không chỉ trong payload Pub/Sub.
3. **Không có backlog:** chấp nhận subscriber offline không nhận message cũ.
4. **Không có ACK:** không dùng `PUBLISH` count làm số hoàn tất nghiệp vụ.
5. **Reconnect có đối soát:** đăng ký lại và fetch state/version khi cần.
6. **Xử lý trùng:** cân nhắc `eventId` và idempotency cho pattern chồng lấp hoặc publisher retry.
7. **Chọn direct/pattern:** tránh đăng ký quá rộng, hiểu `message` và `pmessage`.
8. **Redis Cluster:** phân biệt ordinary với sharded Pub/Sub, routing và giới hạn thống kê theo node.
9. **Subscriber lifecycle:** connection chuyên dụng, shutdown rõ ràng, backoff có jitter.
10. **Backpressure:** giới hạn callback, queue nội bộ, theo dõi output buffer và disconnect.
11. **Không bật keyspace events tùy tiện:** đánh giá tải, version/config, giới hạn sự kiện.
12. **Bảo mật:** ACL theo channel/key/command phù hợp, TLS và phân quyền tenant.
13. **Hạn chế payload:** nhỏ, có schema/version, không mang secret không cần thiết.
14. **Quan sát:** publisher count, subscriber connected, callback errors, reconnects, dropped/coalesced notifications.
15. **Test failure:** publish trước subscribe, offline, duplicate pattern, callback error, restart, reshard.
16. **Không coi benchmark là guarantee:** khi lab không mất tin không có nghĩa runtime “exactly-once”.
17. **SLA rõ ràng:** nếu tác vụ phải hoàn tất, chọn Streams/queue/broker có retention và ACK.
18. **Không trộn notification với transaction DB:** dùng outbox/reconciliation cho ranh giới đa hệ thống.

## 26. Tài liệu tham khảo

- Redis — [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/): ngữ nghĩa at-most-once, Pub/Sub channels, patterns và Redis Cluster.
- Redis — [PUBLISH](https://redis.io/docs/latest/commands/publish/): gửi thông điệp và ý nghĩa số trả về.
- Redis — [SUBSCRIBE](https://redis.io/docs/latest/commands/subscribe/), [PSUBSCRIBE](https://redis.io/docs/latest/commands/psubscribe/): subscription trực tiếp và theo pattern.
- Redis — [PUBSUB](https://redis.io/docs/latest/commands/pubsub/): các lệnh quan sát subscription.
- Redis — [Sharded Pub/Sub](https://redis.io/docs/latest/commands/ssubscribe/), [SPUBLISH](https://redis.io/docs/latest/commands/spublish/): Pub/Sub theo shard trong Redis Cluster.
- Redis — [Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/): thông báo thao tác key dựa trên Pub/Sub.
- Redis — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): lưu entry, cursor và consumer group để so sánh với Pub/Sub.
- Redis — [Client output buffer limits](https://redis.io/docs/latest/develop/reference/clients/): cơ chế buffer của kết nối Redis và giới hạn vận hành.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): kết nối và triển khai subscriber/publisher Java.

**Kết luận:** Redis Pub/Sub rất phù hợp với **thông báo trực tiếp, nhanh, có thể bỏ lỡ**. Nó không lưu message, không có offset, ACK, pending hay replay. Một `PUBLISH` được Redis tính là đã gửi không chứng minh consumer đã xử lý xong, còn reconnect chỉ giúp nhận thông điệp mới. Thiết kế vững chắc phải có **nguồn sự thật độc lập, idempotency khi cần, đồng bộ lại trạng thái và cơ chế xử lý sự cố**. Khi mọi message đều quan trọng, hãy chọn Redis Streams hoặc một nền tảng queue/log có khả năng lưu và xác nhận thay vì ép Pub/Sub làm nhiệm vụ mà nó không cung cấp.
