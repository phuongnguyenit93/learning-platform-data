# PSUBSCRIBE và định tuyến bằng mẫu kênh

Trong một hệ thống có nhiều dịch vụ, thông báo có thể xuất hiện ở hàng trăm kênh: `orders:created`, `orders:paid`, `orders:cancelled`, `inventory:changed`, `notifications:user:42` hoặc các kênh theo vùng/tenant. Nếu một ứng dụng phải gọi `SUBSCRIBE` riêng cho từng tên kênh và cập nhật danh sách liên tục, việc quản lý có thể trở nên phức tạp. Redis cung cấp **`PSUBSCRIBE`**, cho phép client đăng ký **mẫu tên kênh** (*channel pattern*) và nhận các message phát trên mọi kênh khớp mẫu.

`PSUBSCRIBE` hữu ích cho một bộ định tuyến thông báo, dịch vụ theo dõi thay đổi, hệ thống cập nhật giao diện thời gian thực hoặc các consumer có cùng trách nhiệm trên nhiều kênh. Nhưng cần hiểu giới hạn: Redis Pub/Sub là cơ chế **đẩy message tới subscriber đang kết nối**, không phải hàng đợi bền vững. Nó không tự lưu message, replay, consumer group, xác nhận xử lý hay bảo đảm đúng một lần.

Bài học thuộc chương **Pub/Sub và thông báo** của mô-đun Redis. Trọng tâm là cú pháp `PSUBSCRIBE`/`PUNSUBSCRIBE`, quy tắc khớp mẫu glob, định tuyến theo namespace, định dạng message `pmessage`, subscription chồng lấn, quan sát trạng thái, thiết kế Java subscriber và lựa chọn giữa Pub/Sub với Redis Streams.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt `SUBSCRIBE` một kênh chính xác với `PSUBSCRIBE` một nhóm kênh theo mẫu.
- Sử dụng `*`, `?`, `[abc]`, dải ký tự và ký tự escape trong Redis glob.
- Thiết kế tên kênh có namespace ổn định, tránh đăng ký mẫu quá rộng và nhầm dấu phân cách.
- Dự đoán message nào được chuyển tới pattern subscriber và giải mã `pmessage`.
- Phân biệt `message`, `pmessage`, `psubscribe` và `punsubscribe` trong giao thức.
- Hiểu vì sao **một lần `PUBLISH` có thể tạo nhiều thông báo đến cùng một client** nếu nhiều subscription khớp.
- Gỡ đúng mẫu bằng `PUNSUBSCRIBE`, hiểu bộ đếm subscription và trạng thái kết nối.
- Quan sát hệ thống bằng `PUBSUB CHANNELS`, `PUBSUB NUMSUB`, `PUBSUB NUMPAT` mà không suy diễn sai.
- Viết Java subscriber dùng Jedis, xử lý route, đóng kết nối, reconnect và idempotency khi cần.
- Chọn **Redis Streams** thay vì Pub/Sub khi cần lưu bền, replay hoặc xử lý lại message.

## 2. Ôn lại mô hình Redis Pub/Sub

Redis Publish/Subscribe có ba vai trò:

1. **Publisher:** gửi một payload tới **một tên kênh cụ thể** bằng `PUBLISH channel message`.
2. **Channel:** tên logic dùng để phân phối; không phải Redis key lưu giá trị.
3. **Subscriber:** kết nối Redis đang đăng ký trực tiếp một channel hoặc một pattern để nhận message được đẩy tới.

```mermaid
flowchart LR
    P["Publisher"] -->|"PUBLISH app:orders:created payload"| R["Redis Pub/Sub"]
    R -->|"Channel khớp app:orders:*"| A["Subscriber A: PSUBSCRIBE"]
    R -->|"Đúng channel"| B["Subscriber B: SUBSCRIBE app:orders:created"]
    R -.->|"Không khớp"| C["Subscriber C: PSUBSCRIBE app:users:*"]
```

Ví dụ:

```redis
PUBLISH demo:notify:orders:created "{\"orderId\":\"O-101\"}"
```

Redis phát message tới những kết nối **đang** subscribe kênh `demo:notify:orders:created` hoặc pattern khớp với tên kênh đó. Publisher không cần biết client nào đang nghe.

### 2.1. Channel không phải Redis key

`PUBLISH demo:notify:orders:created "..."` không tạo một Redis String/Hash/Stream key cùng tên. Vì vậy:

```redis
EXISTS demo:notify:orders:created
GET demo:notify:orders:created
```

không phải cách đọc lịch sử Pub/Sub. Nếu không có một key dữ liệu do ứng dụng tạo riêng, `EXISTS` trả `0` và `GET` trả null. Một channel có thể đang có subscriber mà vẫn không có Redis key nào cùng tên.

### 2.2. Có subscriber thì nhận, không có thì bỏ

Pub/Sub có ngữ nghĩa **at-most-once delivery**: Redis đẩy message tới các client đăng ký tại thời điểm phân phối; nếu client ngắt kết nối, xử lý lỗi hoặc không nhận được message, Redis không giữ nó để phát lại sau. Do đó:

- `PUBLISH` trả thành công **không chứng minh nghiệp vụ của subscriber đã xử lý xong**.
- Subscriber được khởi động **sau** thời điểm publish không nhận lại message trước đó.
- Không có `ACK` hoặc `XPENDING` dành riêng cho Pub/Sub.
- Khi cần retry/replay, dùng Stream hoặc hệ thống message broker có lưu bền.

### 2.3. Pattern subscription khác “nhiều consumer cùng phân chia việc”

Nếu hai subscriber cùng nghe một pattern:

```redis
PSUBSCRIBE demo:notify:orders:*
```

thì **cả hai** đều nhận message khớp khi đang kết nối. Redis không tự chia message theo kiểu “một trong hai worker xử lý”. Pub/Sub là **fan-out**, không phải queue có load balancing hay consumer group.

## 3. PSUBSCRIBE: cú pháp và hành vi

Cú pháp:

```redis
PSUBSCRIBE pattern [pattern ...]
```

Lệnh có từ Redis **2.0.0**. Mỗi tham số là một mẫu glob trên **tên channel**:

```redis
PSUBSCRIBE demo:notify:orders:*
```

Subscriber nhận các message được publish tới:

```text
demo:notify:orders:created
demo:notify:orders:paid
demo:notify:orders:cancelled
demo:notify:orders:shipping:dispatched
```

Không nhận những channel:

```text
demo:notify:users:created
demo:cache:orders:changed
orders:created
```

**Quan trọng:** Redis **không** mở một kênh riêng khi subscribe. Nó đăng ký một quy tắc so khớp; khi có `PUBLISH`, Redis so tên channel với các pattern hiện đang được đăng ký.

### 3.1. Một lệnh có thể có nhiều mẫu

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:inventory:*
```

Client này nhận hai nhóm thông báo. Pattern count của kết nối là `2` khi không có subscription nào khác.

### 3.2. PUBLISH không sử dụng pattern

Publisher chỉ phát một channel cụ thể:

```redis
PUBLISH demo:notify:orders:paid "{\"orderId\":\"O-101\"}"
```

Không dùng `PUBLISH demo:notify:orders:* ...` với ý định “gửi đến tất cả kênh orders”. Trong `PUBLISH`, dấu `*` chỉ là một phần **literal của tên channel**. Redis không nở wildcard khi publish.

### 3.3. Khác với SUBSCRIBE

| Mục tiêu | Lệnh phù hợp | Phạm vi |
| --- | --- | --- |
| Nghe đúng `orders:created` | `SUBSCRIBE orders:created` | Tên channel chính xác |
| Nghe tất cả channel có tiền tố `orders:` | `PSUBSCRIBE orders:*` | Theo glob |
| Nghe các channel `orders:a1`, `orders:b1` | `PSUBSCRIBE orders:?1` | Theo một ký tự bất kỳ |
| Nghe nhóm `orders:created` và `inventory:changed` chính xác | `SUBSCRIBE orders:created inventory:changed` | Hai channel cụ thể |
| Bỏ một mẫu nhưng vẫn nghe những mẫu khác | `PUNSUBSCRIBE pattern` | Gỡ riêng pattern |

`SUBSCRIBE orders:*` **không** tương đương `PSUBSCRIBE orders:*`: với `SUBSCRIBE`, Redis xem chuỗi `orders:*` là tên channel chính xác.

## 4. Quy tắc glob của Redis

`PSUBSCRIBE` hỗ trợ các quy tắc glob trên tên channel, tương tự nhiều thao tác so khớp mẫu trong Redis. Đây **không phải regex** và không dùng ký hiệu SQL `LIKE`.

| Mẫu | Ý nghĩa | Ví dụ khớp |
| --- | --- | --- |
| `*` | Không hoặc nhiều ký tự | `h*llo` → `hllo`, `hello`, `heeeello` |
| `?` | Một ký tự bất kỳ | `h?llo` → `hello`, `hallo` |
| `[ae]` | Một ký tự trong tập | `h[ae]llo` → `hello`, `hallo` |
| `[a-c]` | Một ký tự trong dải | `event:[a-c]` → `event:a`, `event:b`, `event:c` |
| `[^ae]` | Một ký tự không thuộc tập | `h[^ae]llo` không khớp `hello` hoặc `hallo` |
| `\` | Escape metacharacter khi muốn hiểu literal | Cần bảo đảm shell/client giữ đúng byte escape |

### 4.1. Dấu * có thể khớp chuỗi rỗng

```redis
PSUBSCRIBE demo:event:*
```

Pattern này có thể khớp cả `demo:event:` (không có hậu tố) cũng như `demo:event:created`. Đừng mặc định `*` bắt buộc có ít nhất một ký tự.

### 4.2. Dấu * không bị giới hạn bởi dấu hai chấm

Xét pattern:

```redis
PSUBSCRIBE demo:notify:orders:*
```

Nó khớp:

```text
demo:notify:orders:created
demo:notify:orders:created:priority:high
demo:notify:orders:
```

Redis **không hiểu dấu `:` như ký tự phân cấp có ngữ nghĩa đặc biệt**. Vì vậy `*` có thể bao phủ nhiều “tầng” do ứng dụng tự quy ước.

Nếu nghiệp vụ chỉ muốn đúng một cấp suffix, bạn có thể:

- Đặt tên channel theo quy tắc không cho chứa thêm `:` trong đoạn event type.
- Khi nhận, **kiểm tra lại cấu trúc tên channel** bằng code router.
- Dùng những channel chính xác nếu tập sự kiện có thể liệt kê rõ ràng.

Đừng lấy pattern glob làm trình phân tích JSON hoặc bộ validator schema của tên kênh.

### 4.3. Dấu ? và dữ liệu Unicode

`?` dùng để biểu diễn một vị trí ký tự trong cơ chế so khớp glob của Redis. Với channel có Unicode nhiều byte, không nên xây logic nghiệp vụ phụ thuộc giả định “một `?` = một chữ tiếng Việt hoàn chỉnh” khi chưa kiểm thử thư viện và cách mã hóa. Tốt nhất dùng tên channel ổn định theo ASCII cho phần routing quan trọng, đặt tên hiển thị tự nhiên trong payload.

### 4.4. Escape ký tự đặc biệt

Một hệ thống có channel chứa dấu `*` literal, ví dụ `demo:literal:*`, cần escape khi đăng ký pattern khớp tên đó thay vì dùng dấu `*` như wildcard. Quy tắc backslash có thể bị shell, JSON, Java string literal hoặc Redis CLI xử lý thêm một lớp; kiểm thử byte gửi thực tế.

Ví dụ ở mức pattern (không phải lệnh shell đầy đủ):

```text
demo:literal:\*
```

Trong một chuỗi Java, muốn gửi backslash, thường phải viết `"demo:literal:\\*"` để giá trị runtime chứa một dấu backslash trước dấu sao. Để tránh nhập nhằng, khi chỉ có một số kênh với tên đặc biệt, cân nhắc `SUBSCRIBE` chính xác thay vì escape pattern.

### 4.5. Pattern nên phân biệt chữ hoa/thường

Thông thường Redis glob matching **có phân biệt chữ hoa/thường**. `demo:Orders:*` và `demo:orders:*` không nên được coi là cùng một namespace. Đặt quy ước tên channel bằng lowercase ASCII và kiểm thử đường publish/subscribe để tránh tình trạng không nhận message do viết hoa khác nhau.

## 5. Thiết kế namespace kênh cho hệ thống lớn

Giả sử nền tảng bán hàng có ba nhóm:

```text
demo:notify:orders:created
demo:notify:orders:paid
demo:notify:orders:cancelled

demo:notify:inventory:changed
demo:notify:inventory:low-stock

demo:notify:users:registered
demo:notify:users:blocked
```

Các subscriber:

| Consumer | Pattern | Mục đích |
| --- | --- | --- |
| Order notification service | `demo:notify:orders:*` | Nhận thay đổi đơn hàng |
| Inventory dashboard | `demo:notify:inventory:*` | Cập nhật tình trạng kho |
| Global monitor | `demo:notify:*` | Quan sát mọi loại thông báo |
| Exact order-created listener | `SUBSCRIBE demo:notify:orders:created` | Chỉ loại created |

```mermaid
flowchart TD
    P["PUBLISH demo:notify:orders:paid"] --> R["Redis"]
    R --> A["PSUBSCRIBE demo:notify:orders:*"]
    R --> B["PSUBSCRIBE demo:notify:*"]
    R -.->|"Không khớp"| C["PSUBSCRIBE demo:notify:inventory:*"]
    R -.->|"Không khớp"| D["SUBSCRIBE demo:notify:orders:created"]
```

### 5.1. Quy ước đặt tên

Một cấu trúc hữu ích:

```text
<environment>:<service>:<entity>:<event-type>[:<scope>]
```

Ví dụ:

```text
prod:orders:order:paid
prod:orders:order:cancelled
prod:inventory:stock:changed
```

Điểm cần xác định rõ trong hợp đồng:

- Độ ưu tiên và ý nghĩa của từng đoạn.
- Lowercase hay mixed case.
- Event name dùng dấu `-` hay dấu `_`.
- Có giới hạn số segment hay không.
- Tenant và environment có cần tách index/broker hay không.
- Ai có quyền publish/subscribe nhóm kênh nào.
- Có cần version hóa event schema hoặc channel name không.

**Namespace làm routing dễ hiểu hơn, không tự tạo cơ chế bảo mật.** Một pattern rộng có thể nghe nhiều kênh hơn ý định nếu quyền ACL cho phép.

### 5.2. Tenant cần được kiểm soát ngoài tên channel

Ví dụ:

```text
tenant:42:orders:paid
tenant:99:orders:paid
```

`PSUBSCRIBE tenant:42:*` chỉ là logic đăng ký. Nếu một client có quyền subscribe rộng và tự gửi `PSUBSCRIBE tenant:*`, việc tách tên channel không ngăn nó thấy thông báo tenant khác. Nên cấu hình **Redis ACL cho channel** và xác thực tenant trong ứng dụng; không dùng tên channel do người dùng cung cấp làm ranh giới duy nhất.

### 5.3. Một tên channel không có schema tự động

`PUBLISH` nhận payload dạng chuỗi/bytes. Redis không tự xác thực nó có đúng JSON, event type hoặc phiên bản schema. Một thiết kế tin cậy nên định nghĩa envelope:

```json
{
  "eventId": "evt-2048",
  "eventType": "order.paid",
  "version": 1,
  "occurredAt": "2026-11-29T00:00:00Z",
  "data": {
    "orderId": "O-101"
  }
}
```

Lợi ích: router biết loại sự kiện, có ID để chống tác động lặp nếu cần, và consumer có thể loại payload không hợp lệ. **eventId không khiến Pub/Sub tự lưu message hoặc bảo đảm replay**; đó chỉ là metadata ứng dụng có thể sử dụng.

## 6. Thực hành redis-cli với ba terminal

Để hiểu luồng message, dùng ba **kết nối riêng** tới cùng một Redis test. Không thực hành trên kênh production có dữ liệu nhạy cảm.

### 6.1. Terminal A: đăng ký pattern

Chạy `redis-cli` dạng tương tác:

```redis
PSUBSCRIBE demo:notify:orders:*
```

Kết quả xác nhận điển hình:

```text
1) "psubscribe"
2) "demo:notify:orders:*"
3) (integer) 1
```

Điểm cần biết: số `1` là **tổng số channel + pattern subscriptions đang hoạt động trên connection A**, không phải số người đang nghe và không phải số event Redis đã gửi.

### 6.2. Terminal B: phát các message

Trên một `redis-cli` khác:

```redis
PUBLISH demo:notify:orders:created "O-101"
PUBLISH demo:notify:orders:paid "O-101"
PUBLISH demo:notify:inventory:changed "SKU-1"
PUBLISH demo:notify:orders:created:high "O-102"
```

Terminal A nhận các message trên kênh `orders:created`, `orders:paid` và `orders:created:high`, nhưng không nhận `inventory:changed`.

Ví dụ phản hồi một message ở A:

```text
1) "pmessage"
2) "demo:notify:orders:*"
3) "demo:notify:orders:paid"
4) "O-101"
```

### 6.3. Terminal C: đăng ký chính xác

Trong một kết nối `redis-cli` thứ ba:

```redis
SUBSCRIBE demo:notify:orders:paid
```

Sau đó Terminal B lại gửi:

```redis
PUBLISH demo:notify:orders:paid "O-103"
```

Terminal A nhận dạng `pmessage` với cả pattern và channel, còn Terminal C nhận dạng `message` theo channel chính xác.

### 6.4. Tại sao cần các terminal riêng?

Khi connection dùng **RESP2** đã vào trạng thái subscribe, nó không thể chạy tùy ý `SET`, `GET`, `PUBLISH` như connection command thông thường. Các lệnh cho phép trong trạng thái đó gồm `SUBSCRIBE`, `PSUBSCRIBE`, `UNSUBSCRIBE`, `PUNSUBSCRIBE`, `PING`, `QUIT`, `RESET` (và các lệnh sharded tương ứng trên bản Redis hỗ trợ).

Với **RESP3**, Redis cho phép client gửi những lệnh khác khi đang subscribed; tuy vậy, trong ứng dụng Java, vẫn nên có **kết nối Pub/Sub riêng** để tránh lẫn vòng đọc push message với request/response thông thường và để quản lý đóng/mở rõ ràng.

## 7. Định dạng phản hồi: message, pmessage và acknowledgements

Redis Pub/Sub sử dụng các loại thông báo khác nhau:

| Loại | Các phần tử/giá trị chính | Khi xuất hiện |
| --- | --- | --- |
| `subscribe` | `subscribe, channel, count` | Xác nhận đăng ký channel trực tiếp |
| `psubscribe` | `psubscribe, pattern, count` | Xác nhận đăng ký pattern |
| `message` | `message, channel, payload` | Message qua subscription chính xác |
| `pmessage` | `pmessage, pattern, channel, payload` | Message qua pattern |
| `unsubscribe` | `unsubscribe, channel, count` | Xác nhận gỡ channel |
| `punsubscribe` | `punsubscribe, pattern, count` | Xác nhận gỡ pattern |

Sơ đồ dữ liệu:

```text
Publisher:
  PUBLISH demo:notify:orders:paid "O-101"

Exact subscriber:
  ["message", "demo:notify:orders:paid", "O-101"]

Pattern subscriber:
  ["pmessage",
   "demo:notify:orders:*",
   "demo:notify:orders:paid",
   "O-101"]
```

### 7.1. Pattern khác channel

Trong `pmessage`:

- `pattern` là **mẫu gốc đã đăng ký**, chẳng hạn `demo:notify:orders:*`.
- `channel` là **tên kênh thực sự được publisher sử dụng**, chẳng hạn `demo:notify:orders:paid`.
- `payload` là message publisher gửi, không phải giá trị của một Redis key.

Nếu dùng `pattern` làm tên sự kiện, router sẽ chỉ thấy `demo:notify:orders:*` cho mọi message, không thể phân biệt created với paid. **Định tuyến nghiệp vụ thường phải dựa trên `channel` thực tế**; `pattern` có ích để biết subscription nào gây ra lần nhận đó.

### 7.2. Count là tổng subscription của một connection

Giả sử cùng connection thực hiện:

```redis
SUBSCRIBE demo:notify:orders:paid
PSUBSCRIBE demo:notify:orders:*
PSUBSCRIBE demo:notify:inventory:*
```

Giá trị `count` trong các phản hồi xác nhận tương ứng thường tăng lên 1, 2, 3 khi đó là ba subscription mới. Nó **không** phản ánh số subscriber trong cả Redis hoặc số message đang chờ.

Chỉ khi tất cả channel và pattern subscriptions đều được gỡ thì count về `0`. Gỡ một pattern không có nghĩa connection đã hết ở trạng thái subscribed nếu còn subscription khác.

## 8. Subscription chồng lấn: một lần publish có thể nhận nhiều lần

Đây là bẫy quan trọng của `PSUBSCRIBE`.

### 8.1. Hai pattern trùng phạm vi

Trên **cùng một connection**:

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:*
```

Publisher phát một lần:

```redis
PUBLISH demo:notify:orders:paid "O-501"
```

Vì channel khớp **cả hai pattern**, connection có thể nhận hai thông báo `pmessage`:

```text
["pmessage", "demo:notify:orders:*",
 "demo:notify:orders:paid", "O-501"]

["pmessage", "demo:notify:*",
 "demo:notify:orders:paid", "O-501"]
```

Không được kết luận có hai lần `PUBLISH`. Redis phân phối theo **các subscription khớp**, nên một publish duy nhất cũng có thể tạo nhiều callback phía Java.

### 8.2. Vừa SUBSCRIBE vừa PSUBSCRIBE

```redis
SUBSCRIBE demo:notify:orders:paid
PSUBSCRIBE demo:notify:orders:*
```

Khi publisher gửi lên `demo:notify:orders:paid`, kết nối có thể nhận:

```text
["message",  "demo:notify:orders:paid", "O-502"]
["pmessage", "demo:notify:orders:*",
 "demo:notify:orders:paid", "O-502"]
```

Một callback `onMessage` và một callback `onPMessage` có thể cùng được gọi trên một message nghiệp vụ.

### 8.3. Hệ quả đối với side effect

Nếu subscriber làm việc có side effect:

```text
onMessage:  gửi email xác nhận
onPMessage: gửi email xác nhận
```

người dùng có thể nhận **hai email** dù chỉ một lần `PUBLISH`. Giải pháp:

- Thiết kế pattern subscriptions **không chồng lấn** khi có thể.
- Chỉ định rõ một handler chịu trách nhiệm side effect.
- Dùng `eventId` và kho deduplication chính xác nếu nghiệp vụ không chấp nhận lặp.
- Không xem điều kiện “chỉ một client Pub/Sub” là bảo đảm chỉ xử lý một lần.

Ngoài overlap, publisher có thể phát lặp và subscriber có thể reconnect làm thay đổi thời điểm nhận. Nếu tác động bắt buộc đúng một lần, cần cơ chế giao dịch/idempotency độc lập.

### 8.4. Không dùng PUBLISH count làm ACK xử lý

`PUBLISH` trả một số nguyên phản ánh việc phân phối message tới các subscriber theo quy tắc Redis. Nó **không** có nghĩa bao nhiêu email được gửi thành công, bao nhiêu database transaction đã commit hay bao nhiêu consumer đã xử lý xong.

Đặc biệt khi có subscription chồng lấn và Redis Cluster, không suy từ một giá trị trả về thành **số event nghiệp vụ được thực thi đúng một lần**.

## 9. PUNSUBSCRIBE: gỡ đúng mẫu

Cú pháp:

```redis
PUNSUBSCRIBE [pattern ...]
```

Trên connection đã có các pattern:

```redis
PSUBSCRIBE demo:notify:orders:* demo:notify:inventory:*
```

Để ngừng nhận nhóm orders:

```redis
PUNSUBSCRIBE demo:notify:orders:*
```

Connection vẫn nhận inventory nếu pattern `demo:notify:inventory:*` còn được đăng ký. Nếu không truyền đối số:

```redis
PUNSUBSCRIBE
```

Redis gỡ **tất cả pattern subscriptions** của connection, nhưng không tự gỡ các channel subscriptions đã đăng ký bằng `SUBSCRIBE`.

### 9.1. PUNSUBSCRIBE khác UNSUBSCRIBE

| Lệnh | Gỡ cái gì? |
| --- | --- |
| `PUNSUBSCRIBE demo:notify:orders:*` | Chỉ pattern đúng chuỗi này |
| `PUNSUBSCRIBE` | Tất cả pattern của connection |
| `UNSUBSCRIBE demo:notify:orders:paid` | Chỉ channel cụ thể |
| `UNSUBSCRIBE` | Tất cả channel subscriptions trực tiếp |

Nếu client vừa có exact-channel vừa có pattern subscription, muốn kết thúc hết phải gỡ cả hai loại. Trên Redis 6.2+, `RESET` là một cách đưa connection ra khỏi trạng thái subscribed, nhưng trên client Java cần dùng API tương ứng và quản lý resource phù hợp.

### 9.2. Gỡ pattern không dùng cú pháp “ngược phủ định”

`PUNSUBSCRIBE demo:notify:orders:*` gỡ **subscription có chuỗi pattern đó**, không có nghĩa “hãy xóa mọi subscription nào đang khớp một channel orders bất kỳ”. Nếu client từng đăng ký thêm `demo:notify:*`, pattern rộng này **vẫn tiếp tục nhận** các message orders cho tới khi nó cũng được gỡ.

Đừng xem `PUNSUBSCRIBE` là thao tác xóa Redis key hoặc thay đổi payload đã publish. Nó chỉ thay đổi danh sách subscription trên connection.

### 9.3. Giới hạn khi thử PUNSUBSCRIBE từ redis-cli

Trong chế độ subscribed tương tác, một số phiên bản `redis-cli` chỉ hiển thị luồng message và dùng **Ctrl+C để thoát**, không cho nhập tiếp `PUNSUBSCRIBE` như một command line bình thường, dù Redis server vẫn hỗ trợ lệnh đó ở trạng thái subscribed. Đó là **giới hạn giao diện CLI**, không phải hạn chế của giao thức Redis.

Nếu muốn thực hành gỡ một pattern nhưng giữ connection:

- Sử dụng một Redis client có API `punsubscribe` cho connection đang nghe.
- Trong code Java, yêu cầu listener gỡ đúng pattern khi cần.
- Dùng `redis-cli` để quan sát kết quả một cách an toàn; thoát bằng Ctrl+C khi kết thúc thử nghiệm.

Không mở một `redis-cli` mới và gọi `PUNSUBSCRIBE` với kỳ vọng gỡ subscription của kết nối cũ: danh sách subscriptions gắn với **từng connection**.

## 10. PUBSUB CHANNELS, NUMSUB và NUMPAT: kiểm tra đúng chỉ số

Redis cung cấp các lệnh introspection để quan sát Pub/Sub:

```redis
PUBSUB CHANNELS
PUBSUB CHANNELS "demo:notify:*"
PUBSUB NUMSUB demo:notify:orders:paid
PUBSUB NUMPAT
```

Các lệnh này chạy từ **connection điều khiển riêng** (không cần chính connection đang nhận push message).

| Lệnh | Thông tin trả về | Điểm dễ nhầm |
| --- | --- | --- |
| `PUBSUB CHANNELS [pattern]` | Các **channel trực tiếp** đang có ít nhất một exact subscriber, có thể lọc tên bằng glob | **Không liệt kê** channel chỉ có pattern subscriber |
| `PUBSUB NUMSUB channel...` | Số client **SUBSCRIBE trực tiếp** mỗi channel | **Không cộng** các client chỉ dùng PSUBSCRIBE |
| `PUBSUB NUMPAT` | Số **mẫu pattern khác nhau** mà client đang đăng ký | Không phải số client và không phải số message |

### 10.1. Tại sao NUMSUB có thể trả 0 mà PSUBSCRIBE vẫn hoạt động?

Giả sử hệ thống chỉ có:

```redis
PSUBSCRIBE demo:notify:orders:*
```

và không ai gọi `SUBSCRIBE demo:notify:orders:paid`. Lúc này:

```redis
PUBSUB NUMSUB demo:notify:orders:paid
```

có thể trả số `0` cho channel đó, dù pattern subscriber **vẫn nhận** message khi publish tới `demo:notify:orders:paid`. Đây là hành vi **đúng theo định nghĩa của NUMSUB**, không phải bằng chứng Redis làm mất subscription.

Tương tự, `PUBSUB CHANNELS "demo:notify:*"` có thể trả danh sách rỗng nếu chỉ có pattern subscribers.

### 10.2. NUMPAT đếm unique patterns, không đếm client

Nếu ba connection cùng đăng ký đúng pattern:

```text
demo:notify:orders:*
```

thì `PUBSUB NUMPAT` có thể là **1** do chỉ có **một pattern khác nhau** trong các subscriptions, dù cả ba client có đăng ký. Nếu một client đăng ký thêm `demo:notify:inventory:*`, số unique patterns có thể thành `2`.

Vì vậy không dùng `PUBSUB NUMPAT` làm số lượng instance đang chạy. Để theo dõi sức khỏe subscriber, mỗi application cần tự có health signal, số callback, số reconnect và tuổi message nhận gần nhất.

### 10.3. Thông tin trong Redis Cluster mang tính cục bộ theo node

Ở Redis Cluster, các lệnh `PUBSUB CHANNELS`, `PUBSUB NUMSUB` và `PUBSUB NUMPAT` báo **trạng thái Pub/Sub của node được hỏi**, không phải một bảng tổng hợp tự động toàn cluster. Cần hiểu topology và query các node liên quan khi xây dashboard vận hành.

## 11. Kiểu kết nối và trạng thái subscribed

Một Redis connection có hai dòng công việc khác nhau:

- **Request/response:** `GET`, `SET`, `PUBLISH`, kiểm tra `PUBSUB`.
- **Streaming/push:** `SUBSCRIBE` hoặc `PSUBSCRIBE` để liên tục nhận message.

Thực hành tốt trong Java:

1. Một connection riêng cho vòng `psubscribe` có thể chặn trong thời gian dài.
2. Connection/connection pool khác cho publisher và các lệnh dữ liệu.
3. Callback tránh công việc nặng kéo dài và có xử lý exception.
4. Có lifecycle rõ cho khởi động, shutdown, unsubscribe và reconnect.
5. Có health-check riêng; **TCP connected** không đồng nghĩa subscription đã được xác nhận.

### 11.1. Subscribe acknowledgment là một mốc quan trọng

Giả sử publisher gửi message trước khi subscriber nhận được phản hồi `psubscribe`. Không có lý do để giả định message ấy sẽ được phát lại sau khi đăng ký hoàn tất.

Nếu một test cần giao đúng thời điểm, hãy **đợi sự kiện xác nhận `onPSubscribe`** rồi mới publish. Cách này giúp test ổn định, nhưng **không biến Pub/Sub thành lưu bền** khi mất kết nối giữa các thời điểm.

### 11.2. Khi reconnect cần đăng ký lại

Nếu connection bị ngắt, các subscription gắn với connection đó chấm dứt. Client hoặc thư viện có thể tự reconnect tùy thiết kế, nhưng logic ứng dụng cần bảo đảm:

- Khi kết nối mới mở, **gửi lại** tất cả pattern cần nghe.
- Đợi xác nhận đăng ký và cập nhật trạng thái readiness.
- Trong thời gian offline, **không có replay** những message đã publish.
- Tránh tạo **hai subscriber connection** nghe cùng pattern khi thay thế connection cũ, nếu handler side effect không muốn nhân đôi.
- Giới hạn retry/backoff để không làm bùng kết nối khi Redis gặp sự cố.

### 11.3. Thứ tự message

Redis phân phối message tới subscriber theo thứ tự được publish trong luồng hoạt động bình thường. Tuy nhiên, không nên mở rộng thành cam kết **thứ tự toàn cục theo thời điểm sự kiện nghiệp vụ** khi nhiều publisher, kết nối và network cùng tham gia.

Nếu cần xử lý đúng thứ tự thay đổi của một entity:

- Đưa **sequence/version** trong payload.
- Kiểm tra event đến muộn hoặc bị lặp.
- Dùng luồng bền vững với cơ chế offset/ID nếu cần replay.
- Không kết luận thứ tự chỉ từ thời gian nhận callback ở nhiều thread.

## 12. Java với Jedis: PSUBSCRIBE và onPMessage

Ví dụ dùng **Jedis** với `JedisPubSub`. API `psubscribe(listener, patterns...)` chặn thread gọi cho đến khi subscription được hủy hoặc connection chấm dứt; vì vậy nên chạy trong một worker/thread chuyên dụng trong ứng dụng thực tế.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class PatternNotificationSubscriber {

    static final class RoutingListener extends JedisPubSub {
        @Override
        public void onPSubscribe(String pattern, int subscribedChannels) {
            System.out.println("Subscribed: " + pattern
                    + " (total=" + subscribedChannels + ")");
        }

        @Override
        public void onPMessage(
                String pattern, String channel, String message) {
            // Khong dung pattern de thay cho ten channel thuc.
            if ("demo:notify:orders:created".equals(channel)) {
                onOrderCreated(message);
            } else if ("demo:notify:orders:paid".equals(channel)) {
                onOrderPaid(message);
            } else {
                onUnknownOrderEvent(channel, message);
            }
        }

        @Override
        public void onPUnsubscribe(String pattern, int subscribedChannels) {
            System.out.println("Unsubscribed: " + pattern
                    + " (total=" + subscribedChannels + ")");
        }

        private void onOrderCreated(String jsonPayload) {
            System.out.println("created event received");
            // Parse/validate payload va day cong viec sang worker phu hop.
        }

        private void onOrderPaid(String jsonPayload) {
            System.out.println("paid event received");
        }

        private void onUnknownOrderEvent(String channel, String payload) {
            System.out.println("unhandled channel: " + channel);
        }
    }

    public static void main(String[] args) {
        RoutingListener listener = new RoutingListener();

        // Dung mot Redis connection rieng cho subscription dai han.
        try (Jedis subscriber = new Jedis("localhost", 6379)) {
            subscriber.psubscribe(listener, "demo:notify:orders:*");
            // Loi goi nay block cho den khi unsubscribe/disconnect.
        }
    }
}
```

Với API này:

- `onPSubscribe` là xác nhận đã đăng ký một pattern.
- `onPMessage` nhận **pattern, channel, payload**.
- `onPUnsubscribe` phản ánh việc gỡ pattern.
- `Jedis.psubscribe(...)` thường chạy dạng blocking; không gọi trên request-handling thread của web server.
- `listener.punsubscribe(...)` có thể dùng trong quy trình đóng để gỡ pattern đúng cách (kiểm tra cách client version xử lý concurrency).

Ví dụ sử dụng Redis local không có xác thực chỉ để học. Trong production cần TLS, username/password hoặc cơ chế auth, timeout, backoff và kiểm soát quyền. Không in payload khách hàng thật vào log.

### 12.1. Publisher Java dùng connection khác

```java
import redis.clients.jedis.Jedis;

public final class NotificationPublisher {
    public static void main(String[] args) {
        String channel = "demo:notify:orders:paid";
        String payload =
            "{\"eventId\":\"evt-101\",\"eventType\":\"order.paid\","
                + "\"version\":1,\"data\":{\"orderId\":\"O-101\"}}";

        try (Jedis publisher = new Jedis("localhost", 6379)) {
            long recipients = publisher.publish(channel, payload);
            System.out.println("Redis delivery count = " + recipients);
        }
    }
}
```

`recipients` là tín hiệu phân phối Redis, **không** phải số người dùng đã xem thông báo hoặc số business handler xử lý xong.

### 12.2. Không làm side effect chậm trong callback

Nếu `onPMessage` thực hiện một HTTP request kéo dài nhiều giây hoặc ghi database chậm, vòng nhận Pub/Sub có thể bị nghẽn. Cần cân nhắc:

- Giải mã nhanh và **đưa sang bounded worker queue**.
- Khi queue đầy, có policy rõ ràng về drop, cảnh báo hoặc chuyển sang nguồn bền vững.
- Theo dõi backlog và tốc độ xử lý, tránh một subscriber chiếm hàng trăm MB message chưa xử lý.
- Không giả vờ queue in-memory là kho bền vững sau crash.

Với những event **không được mất**, nên thiết kế từ đầu bằng Streams/consumer group hoặc message broker có persistence, thay vì chỉ thêm một queue in-memory sau `PSUBSCRIBE`.

### 12.3. Định tuyến từ channel hay từ eventType?

Hai lựa chọn đều có chỗ dùng:

1. **Định tuyến theo channel:** `demo:notify:orders:paid` → handler paid.
2. **Định tuyến theo envelope:** đọc `eventType="order.paid"` trong JSON.

Một thiết kế chắc chắn nên kiểm tra **sự nhất quán giữa hai thông tin**: ví dụ payload `eventType="order.cancelled"` nhưng channel là `orders:paid` có thể là bug hoặc dữ liệu không đáng tin. Không thực hiện side effect theo một thông tin đơn lẻ chưa xác thực.

### 12.4. Idempotency không được giải quyết bằng Jedis callback

Hai callback có cùng payload không thể tự xác định đó là:

- Một publish được khớp bởi hai pattern.
- Hai lần publish của publisher.
- Hai sự kiện khác nhau nhưng có cùng dữ liệu nghiệp vụ.

Đối với side effect phải tránh lặp, cần **event ID và cơ chế đánh dấu xử lý chính xác** theo hợp đồng (database unique constraint, idempotency ledger hoặc tương đương). Không lưu marker bằng thao tác kiểm tra–ghi rời rạc rồi giả định an toàn với concurrency.

## 13. Redis Cluster: global Pub/Sub và sharded Pub/Sub

Trong Redis Cluster, **global Pub/Sub** dùng `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE` có thể phân phối message qua các node. Redis chuyển message theo cơ chế cluster để các subscriber trên node khác cũng nhận được khi chúng đăng ký phù hợp.

Đánh đổi: với tải Pub/Sub cao, đặc biệt số kênh, nhiều subscriber và nhiều pattern, việc chuyển message rộng trong cluster có thể làm tăng lưu lượng inter-node.

### 13.1. Sharded Pub/Sub từ Redis 7.0

Redis 7.0 bổ sung:

```redis
SSUBSCRIBE shard-channel [shard-channel ...]
SPUBLISH shard-channel message
SUNSUBSCRIBE [shard-channel ...]
```

*Sharded Pub/Sub* định tuyến theo hash slot của **shard channel**, nhằm hạn chế phạm vi phân phối trong Cluster. Nó không phải một cách viết khác của `PSUBSCRIBE`.

| Nhu cầu | Global Pub/Sub | Sharded Pub/Sub |
| --- | --- | --- |
| Subscribe theo tên channel chính xác | `SUBSCRIBE` | `SSUBSCRIBE` |
| Publish | `PUBLISH` | `SPUBLISH` |
| Subscribe theo wildcard/glob | **`PSUBSCRIBE`** | Không có `SPSUBSCRIBE` tương đương |
| Phân phối trong Cluster | Có thể lan rộng giữa các node | Theo shard/slot liên quan |
| Lưu bền, replay | Không | Không |

**Không kỳ vọng `PSUBSCRIBE demo:*` nhận message từ `SPUBLISH demo:x ...`**: các lệnh này thuộc các cơ chế Pub/Sub khác nhau. Nếu workload muốn cả wildcard routing và sharded messaging, phải thiết kế cầu nối hoặc danh sách shard channels cụ thể, rồi kiểm tra hiệu năng/đúng đắn.

### 13.2. Count trong Cluster

Tài liệu Redis lưu ý:

- `PUBLISH` trong Cluster có thể gửi message tới subscriber trên các node khác, nhưng **số client trả về chỉ tính trên node nhận lệnh publish**, không đại diện tổng subscriber trong cluster.
- `PUBSUB CHANNELS`, `NUMSUB`, `NUMPAT` báo phạm vi **node đang được hỏi**.
- Không dùng số này để tính số worker đã xử lý event toàn hệ thống.

Với hệ thống nhiều node, telemetry ứng dụng (số message nhận/xử lý, trạng thái kết nối, lag nội bộ) cần được thu thập trên từng subscriber instance, không chỉ query một Redis node.

## 14. Chi phí xử lý khi có nhiều patterns

Redis xử lý `PUBLISH` với độ phức tạp thường được mô tả là **O(N + M)**, trong đó:

- `N` là số client subscribe trực tiếp channel được publish.
- `M` là tổng số pattern subscriptions Redis phải xem xét để tìm mẫu khớp.

`PSUBSCRIBE` có chi phí gắn với số pattern được thêm. Nếu có hàng chục nghìn mẫu hoặc quá nhiều subscriber cùng dùng nhiều pattern, mỗi publish có thể phát sinh chi phí so khớp đáng kể.

### 14.1. Ví dụ thiết kế quá nhiều pattern

Anti-pattern:

```text
PSUBSCRIBE user:000001:*
PSUBSCRIBE user:000002:*
...
PSUBSCRIBE user:999999:*
```

Một subscriber cần theo dõi hàng triệu user ID theo cách này có thể tạo overhead lớn cho Redis khi publish và khó vận hành. Cân nhắc:

- Gom nhóm theo service/tenant/type nếu quyền truy cập cho phép.
- Dùng một pattern tương đối hẹp rồi định tuyến theo **channel** trong code.
- Dùng direct subscriptions khi tập tên kênh nhỏ, rõ và ít thay đổi.
- Chuyển sang Streams hoặc message broker khác nếu số consumer, đảm bảo và traffic vượt phù hợp của Pub/Sub.

### 14.2. Tên kênh và payload có tác động đến chi phí

Tên channel và pattern quá dài làm tăng công việc so khớp, còn payload lớn làm tăng băng thông và buffer của subscriber. Một vài nguyên tắc:

- Giữ tên kênh ngắn, ổn định, có đủ namespace.
- Tránh gửi nguyên tài liệu lớn nếu chỉ cần event ID.
- Có giới hạn payload, validate JSON hoặc codec phù hợp.
- Hạn chế pattern `*` trên Redis dùng chung: nó có thể nhận mọi event thuộc phạm vi ACL cho phép, làm tăng CPU mạng và rủi ro lộ dữ liệu.

### 14.3. Khi một subscriber quá chậm

Pub/Sub không có ACK/backpressure bền vững. Nếu client đọc không theo kịp, bộ đệm đầu ra phía Redis có thể tăng và cuối cùng chạm **client output buffer limit**, khiến Redis đóng connection. Message phát trong thời gian offline sẽ mất đối với client đó.

Cần theo dõi:

- Số message/s theo kênh và theo subscriber.
- P95/P99 thời gian từ publish đến callback.
- Kích thước và độ đầy queue nội bộ.
- Số lần disconnect/reconnect.
- Tình trạng output buffer và network saturation.
- Tỷ lệ xử lý lỗi/parsing và tần suất event bị drop.

Không xử lý tình huống bằng cách tăng vô hạn mọi buffer mà không có giới hạn bộ nhớ và cơ chế kiểm soát tải.

## 15. Bảo mật Pub/Sub: ACL và phân vùng namespace

Channel là tên logic, không tự tạo hàng rào bảo mật. Redis có cơ chế **ACL cho Pub/Sub channel** để hạn chế ứng dụng được publish/subscribe kênh nào.

Ví dụ chính sách theo service:

```text
Order service:
  có quyền publish demo:notify:orders:*
  không được publish demo:notify:users:*

Order dashboard:
  có quyền subscribe demo:notify:orders:*
  không được subscribe các channel tenant khác
```

Trong Redis ACL từ các phiên bản hỗ trợ, **`&channel-pattern`** biểu diễn quyền channel phù hợp; nó khác **`~key-pattern`** dùng cho Redis keys. Hãy khai ACL theo nguyên tắc quyền tối thiểu, thử với những tài khoản riêng, và dùng TLS/auth phù hợp.

**Lưu ý riêng với `PSUBSCRIBE` và ACL:** theo quy tắc Redis ACL, `PUBLISH` và `SUBSCRIBE` kiểm tra tên channel theo pattern quyền được phép; còn `PSUBSCRIBE` yêu cầu **chuỗi pattern đăng ký khớp nguyên văn với một channel pattern đã được cấp quyền**. Vì vậy ACL `&tenant:42:*` có thể cho phép `PSUBSCRIBE tenant:42:*` nhưng không được mặc định cho phép `PSUBSCRIBE tenant:42:orders:*` chỉ vì đó là phạm vi hẹp hơn. Cần khai báo những pattern mà client thật sự cần dùng, thử bằng tài khoản quyền tối thiểu và kiểm tra trên phiên bản Redis đang triển khai.

### 15.1. Không lấy pattern do người dùng nhập làm quyền truy cập

Nếu một WebSocket client gửi:

```json
{"subscribePattern":"tenant:*"}
```

và backend dùng nguyên `PSUBSCRIBE` này trên Redis connection có quyền rộng, client có thể nhận event của tenant khác.

Thiết kế đúng hơn:

1. Xác thực người dùng và tenant ở API.
2. Backend quyết định **danh sách channel/pattern được phép** từ role/tenant.
3. Có Redis ACL tương ứng cho service account.
4. Với payload nhạy cảm, chỉ gửi thông tin tối thiểu hoặc sử dụng mã hóa/kênh riêng theo yêu cầu.
5. Không tiết lộ tên channel và eventId nhạy cảm qua log công khai.

### 15.2. Pattern chồng lấn có thể làm lộ dữ liệu theo vai trò

Ví dụ một client được cấp quyền đọc cả `tenant:42:orders:*` lẫn `tenant:*` do cấu hình sai. Pattern rộng khiến client nhận mọi tenant dù handler Java sau đó “dự kiến” chỉ xử lý tenant 42. **Dữ liệu đã tới process thì kiểm tra sau callback không còn là cô lập hoàn chỉnh.**

Phải thiết kế ranh giới truy cập ở **server ACL, kết nối và kiến trúc phân phối**, không chỉ ở câu lệnh switch/case sau khi nhận payload.

## 16. Keyspace notifications cũng dùng Pub/Sub, nhưng khác event nghiệp vụ

Redis có **keyspace/keyevent notifications**, có thể phát thông báo khi lệnh thay đổi khóa hoặc khi key hết hạn. Những sự kiện này cũng sử dụng hệ thống Pub/Sub, nên subscriber có thể dùng cả `SUBSCRIBE` và `PSUBSCRIBE` theo tên kênh quy ước.

Ví dụ sau khi cấu hình notifications có tính năng phù hợp:

```redis
PSUBSCRIBE "__keyevent@0__:*"
```

Pattern này có thể nhận nhiều loại sự kiện Redis key của database 0, **không phải thông báo nghiệp vụ “order.paid”**. Nó có thể tạo lưu lượng rất lớn trong môi trường ghi nhiều key.

### 16.1. Cần bật cấu hình notify-keyspace-events

Redis không mặc định phát tất cả loại notifications. Người vận hành phải cấu hình `notify-keyspace-events` với tổ hợp option tương ứng. Ví dụ flag `E` là keyevent, `x` cho expired events; trong môi trường thử nghiệm có thể dùng:

```redis
CONFIG SET notify-keyspace-events Ex
SUBSCRIBE "__keyevent@0__:expired"
```

Lệnh trên chỉ có thể thành công khi tài khoản có quyền quản trị cấu hình và chính sách môi trường cho phép. **Không bật cấu hình rộng trên production chỉ để thử**, và không giả định thông báo expiration xảy ra chính xác tại millisecond TTL về 0: Redis có cơ chế hết hạn chủ động/thụ động.

### 16.2. Keyspace notification không phải audit log

Sự kiện keyspace cũng đi qua Pub/Sub nên:

- Subscriber offline thì bỏ lỡ event.
- Không có replay/ACK.
- Sự kiện chỉ phản ánh thay đổi Redis key trong phạm vi cấu hình.
- Không có bảo đảm log nghiệp vụ đầy đủ cho mọi hành động bên ngoài Redis.

Nếu cần kiểm toán chính xác trạng thái hoặc lịch sử thay đổi, tạo event bền vững riêng và định nghĩa nguồn sự thật.

## 17. So sánh với Redis Streams và cơ chế thông báo khác

| Tiêu chí | Redis Pub/Sub + PSUBSCRIBE | Redis Streams |
| --- | --- | --- |
| Định tuyến bằng tên channel wildcard | **Có** với `PSUBSCRIBE` | Không theo cách subscription wildcard tương tự |
| Khi producer phát, consumer đang offline | **Message bị bỏ** đối với consumer đó | Entry có thể còn để đọc lại nếu retention cho phép |
| Lưu message trong Redis | Không | Có, theo Stream key |
| ID message và replay | Không có sẵn | Có Stream ID và `XRANGE`/`XREAD` |
| ACK và pending | Không | Có với `XREADGROUP`/`XACK` |
| Fan-out tới mọi subscriber hiện có | Có | Cần thiết kế consumer/group/stream theo mục tiêu |
| Phân chia việc giữa worker cùng group | Không | Có consumer group |
| Mô hình độ trễ | Đẩy realtime, không lưu bền | Đọc/streaming với trạng thái và lưu giữ |

### 17.1. Chọn Pub/Sub khi nào?

Phù hợp cho **tín hiệu tạm thời**:

- Cập nhật dashboard realtime mà client có thể tải lại trạng thái đầy đủ nếu lỡ message.
- Thông báo “cache vừa bị invalidate”, nhưng cache có đường tự kiểm tra/fallback an toàn.
- Live presence/typing indicator, số người online, metric không bắt buộc giữ toàn bộ.
- Trigger làm mới dữ liệu khi có thể fetch lại từ database chính.

Không phù hợp làm **nguồn sự thật duy nhất** cho yêu cầu không được mất:

- Đơn hàng đã thanh toán cần xử lý fulfillment.
- Thanh toán, hoàn tiền, khấu trừ hạn mức.
- Email/notification bắt buộc phải gửi đủ dù worker offline.
- Dữ liệu audit/compliance cần replay hoặc đối soát.

### 17.2. Kết hợp Stream và Pub/Sub

Một thiết kế thực tế:

```mermaid
flowchart TD
    A["Service ghi event"] -->|"XADD"| B["Redis Stream / nguồn bền vững"]
    B -->|"XREADGROUP + ACK"| C["Worker xử lý chính xác theo nghiệp vụ"]
    C -->|"PUBLISH signal"| D["Redis Pub/Sub"]
    D -->|"PSUBSCRIBE demo:ui:*"| E["Realtime gateway"]
    E -->|"WebSocket/SSE"| F["Trình duyệt"]
    F -->|"Reload nếu lỡ message"| G["API đọc trạng thái từ DB"]
```

Stream giữ lịch sử/khả năng xử lý lại; Pub/Sub chỉ **báo có thay đổi** để UI cập nhật nhanh. Khi gateway mất kết nối, UI có thể đọc lại trạng thái qua API thay vì mong Pub/Sub replay.

Tuy nhiên, `XADD` và `PUBLISH` rời nhau không tự tạo giao dịch xuyên database/Redis, và publisher vẫn có thể mất response. Nếu yêu cầu chặt chẽ, cần quy trình outbox/idempotency/recovery cho đường ghi.

## 18. Bộ kiểm thử định tuyến theo mẫu

Để kiểm thử, dùng Redis test, ba connection riêng (subscriber, publisher, kiểm tra trạng thái) và **đợi subscribe ACK** trước khi publish. Không giả định timing cố định theo `sleep(100)`.

### 18.1. Kiểm thử `*`

Subscriber:

```redis
PSUBSCRIBE test:psub:orders:*
```

Publisher:

```redis
PUBLISH test:psub:orders:created "evt-1"
PUBLISH test:psub:orders:paid "evt-2"
PUBLISH test:psub:inventory:changed "evt-3"
PUBLISH test:psub:orders:created:high "evt-4"
```

Kỳ vọng callback `pmessage` với các ID `evt-1`, `evt-2`, `evt-4`; không có `evt-3`.

### 18.2. Kiểm thử `?`

Subscriber:

```redis
PSUBSCRIBE test:psub:zone:?
```

Publisher:

```redis
PUBLISH test:psub:zone:a "one"
PUBLISH test:psub:zone:ab "two"
```

Kỳ vọng chỉ nhận `one` từ channel kết thúc bằng đúng một ký tự ASCII.

### 18.3. Kiểm thử tập ký tự

```redis
PSUBSCRIBE test:psub:region:[ab]
```

Publish lên `test:psub:region:a`, `test:psub:region:b` và `test:psub:region:c`. Kỳ vọng nhận hai channel đầu.

### 18.4. Kiểm thử exact và pattern

Một connection đăng ký:

```redis
SUBSCRIBE test:psub:orders:paid
PSUBSCRIBE test:psub:orders:*
```

Sau đó publish một lần lên `test:psub:orders:paid`. Kỳ vọng nhận **hai thông báo**, một `message` và một `pmessage`. Điều này quan trọng trước khi thiết kế side effect.

### 18.5. Kiểm thử hai pattern chồng lấn

```redis
PSUBSCRIBE test:psub:orders:* test:psub:*
```

Gửi một message lên `test:psub:orders:paid`. Kỳ vọng hai callback `pmessage` với **hai giá trị pattern khác nhau nhưng cùng channel/payload**.

### 18.6. Kiểm thử mất kết nối

Quy trình:

1. Subscriber A đăng ký và nhận `psubscribe` ACK.
2. Publisher phát `evt-before`, xác nhận A đã nhận.
3. Ngắt connection A.
4. Publisher phát `evt-offline`.
5. A kết nối mới và đăng ký lại.
6. Publisher phát `evt-after`.

Kỳ vọng A nhận `evt-after` nhưng **không được Pub/Sub replay `evt-offline`**. Không giả định Redis giữ một hàng đợi bí mật trong thời gian A disconnect.

### 18.7. Kiểm thử NUMSUB và NUMPAT

Khi chỉ có pattern subscriber, query:

```redis
PUBSUB NUMSUB test:psub:orders:paid
PUBSUB NUMPAT
```

Kỳ vọng `NUMSUB` của channel có thể là `0` dù A nhận message; `NUMPAT` phản ánh các unique patterns đang hoạt động trên node được hỏi. Giá trị chính xác phụ thuộc các subscriber khác đang dùng cùng Redis test.

### 18.8. Kiểm thử PUNSUBSCRIBE

Dùng Redis client hỗ trợ gỡ pattern trên **cùng connection**:

1. Đăng ký `test:psub:orders:*` và `test:psub:inventory:*`.
2. Gỡ riêng `test:psub:orders:*`.
3. Đợi callback `punsubscribe` ACK.
4. Phát `orders:paid` và `inventory:changed`.

Kỳ vọng chỉ nhận event inventory **nếu không còn pattern rộng nào khác khớp orders**.

### 18.9. Không giả định thứ tự của nhiều kết quả match khi test

Khi một channel khớp hai pattern, nên kiểm tra **tập các event được nhận** và các trường `pattern/channel/payload`, tránh cố định thứ tự hai callback nếu bài kiểm thử không cần quy tắc phụ này. Bài kiểm thử nên xác định đủ số lần nhận đúng, không phụ thuộc vào thứ tự nội bộ của pattern matching ngoài hợp đồng Redis.

## 19. Chẩn đoán: PSUBSCRIBE không nhận message

Khi subscriber không nhận thông báo, điều tra theo thứ tự:

1. **Đúng Redis instance/Cluster node không?** Publisher và subscriber có kết nối đúng môi trường và đúng topology?
2. **Đã có xác nhận `psubscribe` chưa?** Nếu publish trước ACK, message không được lưu chờ.
3. **Pattern và channel có khớp đúng ký tự?** Kiểm tra chữ hoa, dấu `:`, prefix environment, tenant.
4. **Có dùng nhầm `SUBSCRIBE` thay cho `PSUBSCRIBE`?** Với SUBSCRIBE, dấu `*` là literal.
5. **Có dùng nhầm `SPUBLISH`?** Sharded Pub/Sub khác global `PUBLISH`.
6. **Connection còn sống không?** Subscriber có bị timeout, output-buffer-limit disconnect hoặc reconnect chưa đăng ký lại?
7. **ACL cho phép kênh không?** Kiểm tra quyền subscribe/publish theo channel pattern.
8. **Callback có xử lý đúng `pmessage` không?** Handler chỉ có `onMessage` sẽ không xử lý callback pattern.
9. **Payload/parser có throw exception không?** Message có thể tới transport nhưng bị bỏ do xử lý.
10. **Có nhầm introspection không?** `PUBSUB NUMSUB = 0` không nói pattern subscriber không tồn tại.
11. **Có pattern rộng khác gây nhận trùng không?** Xem cả các subscriptions trên connection.
12. **Có mong replay không?** Pub/Sub không phát lại message đã gửi khi subscriber offline.

### 19.1. Một số triệu chứng đặc trưng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `PUBLISH` trả `0`, A không thấy message | Chưa có subscriber tại thời điểm gửi hoặc count trên node hiện tại | Đợi subscribe ACK, xem topology |
| `PSUBSCRIBE test:*` nhận được, `SUBSCRIBE test:*` không nhận | SUBSCRIBE khớp literal | Dùng PSUBSCRIBE cho glob |
| `onMessage` không được gọi | Subscriber là pattern, event có dạng `pmessage` | Dùng `onPMessage` |
| Callback xuất hiện hai lần cùng payload | Pattern overlap hoặc exact + pattern | Sửa phạm vi subscribe, dedupe side effect |
| NUMSUB = 0 dù callback nhận bình thường | NUMSUB chỉ đếm exact subscribers | Quan sát pattern qua NUMPAT và metrics app |
| Subscriber reconnect rồi mất sự kiện ở giữa | At-most-once, không replay | Streams hoặc API reload |
| Kết nối đóng dưới tải cao | Output buffer/CPU callback/network | Tối ưu handler, đo throughput, backpressure |
| Global PSUBSCRIBE không thấy SPUBLISH | Hai cơ chế Pub/Sub khác nhau | Dùng SSUBSCRIBE tương ứng |
| Chỉ một tenant thấy event tenant khác | ACL/pattern quá rộng | Khóa quyền channel, phân vùng lại |

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đăng ký `SUBSCRIBE orders:*` rồi kỳ vọng wildcard | Không nhận các channel `orders:paid` | `PSUBSCRIBE orders:*` |
| Dùng `PUBLISH orders:*` để phát ra mọi kênh | Redis chỉ publish một channel tên chứa `*` | Publish channel cụ thể hoặc nhiều lệnh có kiểm soát |
| Cho rằng `*` chỉ khớp đúng một segment sau dấu `:` | Nhận cả các kênh nhiều cấp | Validate tên channel trong router |
| Dùng `pattern` thay `channel` để xác định event type | Mọi event có cùng tên mẫu | Route theo channel thật và envelope |
| Dùng pattern rộng `*` trên Redis shared | Tốn tải và có thể lộ dữ liệu | Hạn chế phạm vi, cấu hình ACL |
| Quên pattern chồng lấn | Một publish có nhiều callback | Tránh overlap/dedupe side effect |
| Dùng `PUBSUB NUMSUB` để đếm PSUBSCRIBE | Báo không có subscriber giả | Dùng NUMPAT và app health |
| Coi `PUBLISH` result là số xử lý hoàn tất | Số liệu nghiệp vụ sai | Có ACK/idempotency ở tầng phù hợp |
| Mong message lưu khi subscriber offline | Mất sự kiện quan trọng | Streams/message broker bền vững |
| Dùng connection subscribe cho GET/SET RESP2 | Lỗi command hoặc client treo | Connection riêng cho Pub/Sub |
| Không đợi subscribe ACK trong test | Test chập chờn mất message | Đồng bộ hóa test theo event |
| Tạo callback quá chậm | Disconnect và mất message | Worker queue có giới hạn hoặc chọn Streams |
| Gỡ một pattern rồi tưởng đã hết tất cả | Pattern rộng khác vẫn nhận | Quản lý toàn bộ subscriptions |
| Dùng PSUBSCRIBE để nghe SPUBLISH | Không nhận shard message | SSUBSCRIBE cho shard channel |
| Tin namespace là security boundary | Cross-tenant data leak | Redis ACL và auth backend |

## 21. Bài tập vận dụng

### Bài 1 — Chọn lệnh đúng

Yêu cầu nhận mọi event `demo:shop:orders:...`. Chọn `SUBSCRIBE` hay `PSUBSCRIBE`?

**Đáp án:**

```redis
PSUBSCRIBE demo:shop:orders:*
```

### Bài 2 — Dấu sao

Pattern `news.*` có khớp `news.tech.redis` không?

**Đáp án:** Có. `*` khớp nhiều ký tự, kể cả dấu chấm, vì Redis không quy định ranh giới phân cấp theo dấu phân cách.

### Bài 3 — Dấu hỏi

Pattern `user:?` có khớp `user:a`, `user:ab` và `user:` không?

**Đáp án:** Chỉ `user:a` trong ba ví dụ trên.

### Bài 4 — Literal publish

`PUBLISH news.* "hi"` có phát tới mọi channel bắt đầu bằng `news.` không?

**Đáp án:** Không. Nó publish tới một channel có tên literal `news.*`.

### Bài 5 — Đọc pmessage

```text
["pmessage", "orders:*", "orders:paid", "{\"id\":\"1\"}"]
```

**Câu hỏi:** Pattern nào khớp, channel nào thực sự nhận publish?

**Đáp án:** Pattern `orders:*`; channel `orders:paid`; payload là JSON string.

### Bài 6 — Hai patterns

Một connection đăng ký `orders:*` và `*`. Publisher gửi một lần tới `orders:paid`. Client có thể nhận bao nhiêu `pmessage`?

**Đáp án:** Hai, một cho mỗi pattern khớp.

### Bài 7 — Exact và pattern

Một client vừa `SUBSCRIBE orders:paid` vừa `PSUBSCRIBE orders:*`. Một publish lên `orders:paid` tạo những loại message gì?

**Đáp án:** Một `message` và một `pmessage` trên connection đó.

### Bài 8 — Subscription count

Một connection có một exact channel và hai patterns. `count` trong `punsubscribe` sau khi gỡ một pattern thường bằng bao nhiêu?

**Đáp án:** `2`, vì còn tổng cộng một channel và một pattern subscription.

### Bài 9 — NUMSUB

Chỉ có hai client `PSUBSCRIBE orders:*`. Vì sao `PUBSUB NUMSUB orders:paid` có thể trả `0`?

**Đáp án:** NUMSUB không tính pattern subscribers.

### Bài 10 — NUMPAT

Năm connection cùng `PSUBSCRIBE orders:*`. `PUBSUB NUMPAT` là 5 hay 1 nếu không có pattern khác trên node?

**Đáp án:** `1` vì đếm **unique patterns**, không đếm kết nối.

### Bài 11 — Mất kết nối

Subscriber mất mạng trong một phút, publisher gửi 50 message. Sau reconnect, Redis có tự gửi lại 50 message không?

**Đáp án:** Không. Pub/Sub không có persistence/replay; chọn Streams nếu không được mất.

### Bài 12 — Java callback

Với `Jedis.psubscribe(listener, "orders:*")`, handler nên override `onMessage` hay `onPMessage` để nhận pattern messages?

**Đáp án:** `onPMessage(String pattern, String channel, String message)`.

### Bài 13 — Cluster

Client `PSUBSCRIBE demo:*` có tự nhận mọi `SPUBLISH demo:task ...` trong Redis Cluster không?

**Đáp án:** Không. `PSUBSCRIBE` là global pattern subscription; `SPUBLISH` thuộc sharded Pub/Sub.

### Bài 14 — Chọn hệ thống phù hợp

Một sự kiện `order.paid` phải được xử lý kể cả khi worker offline và cần retry nếu lỗi. Nên dùng Pub/Sub hay Streams?

**Đáp án:** Ưu tiên Streams có retention, consumer group và ACK phù hợp, hoặc message broker bền vững tương đương. Pub/Sub chỉ có thể hỗ trợ tín hiệu realtime bổ sung.

### Bài 15 — Security

Một tenant có quyền xem `tenant:42:*`. Vì sao không nên để client tự chọn `PSUBSCRIBE tenant:*`?

**Đáp án:** Pattern rộng có thể chuyển event của tenant khác. Phải kiểm soát backend và Redis ACL theo quyền thực.

## 22. Checklist trước khi dùng PSUBSCRIBE ở production

- [ ] Đã xác định Pub/Sub là **tín hiệu tạm thời**, không phải kho event có replay/ACK.
- [ ] Đã chọn `SUBSCRIBE` exact hay `PSUBSCRIBE` glob đúng mục tiêu.
- [ ] Đã định nghĩa namespace channel, phân cách, case, tenant và version event.
- [ ] Đã kiểm tra `*` có thể khớp chuỗi rỗng và nhiều segment qua dấu `:`.
- [ ] Đã kiểm thử `?`, `[abc]`, escape và các trường hợp Unicode cần thiết.
- [ ] Publisher sử dụng channel cụ thể, không tưởng `PUBLISH` hỗ trợ wildcard.
- [ ] Parser phân biệt `message` và `pmessage`; route theo **channel thực**.
- [ ] Đã tránh subscriptions chồng lấn hoặc có idempotency cho side effect.
- [ ] Không dùng `PUBLISH` return count làm bằng chứng xử lý nghiệp vụ thành công.
- [ ] Đã hiểu subscription count là số channel + pattern của một connection.
- [ ] Đã biết `PUBSUB NUMSUB`/`CHANNELS` không tính pattern subscribers; `NUMPAT` đếm unique patterns.
- [ ] Subscriber giữ dedicated connection và có startup readiness từ subscribe ACK.
- [ ] Có reconnect/backoff, đăng ký lại và phát hiện khoảng mất message.
- [ ] Callback gọn, tránh tác vụ blocking dài và có giới hạn queue nội bộ.
- [ ] Đã theo dõi QPS, độ trễ, disconnect, memory/output buffers và lỗi parse payload.
- [ ] Đã phân biệt global Pub/Sub với Redis 7+ sharded Pub/Sub; không trộn `PSUBSCRIBE` và `SPUBLISH`.
- [ ] Với Redis Cluster, đã hiểu các chỉ số `PUBSUB` và `PUBLISH` thường báo phạm vi node liên quan.
- [ ] Đã phân quyền Redis ACL cho channels, TLS/auth và kiểm tra tenant ở backend.
- [ ] Không dùng keyspace notifications để thay audit log bền vững.
- [ ] Với event không được mất hoặc cần xử lý lại, đã chọn Streams hoặc broker bền vững.
- [ ] Có kiểm thử độc lập cho pattern overlap, subscription ACK, PUNSUBSCRIBE, reconnect và ACL.

**Ghi nhớ:** `PSUBSCRIBE` là cách Redis cho phép một client nghe **nhiều channel theo mẫu glob**. Redis gửi `pmessage` gồm **pattern khớp, tên channel thực và payload**; `PUNSUBSCRIBE` gỡ đúng mẫu đã đăng ký. Phạm vi các pattern có thể chồng lấn, dẫn tới nhiều callback từ một lần publish. Mọi thiết kế dựa trên PSUBSCRIBE cần nhớ đặc tính **at-most-once**, quản lý connection, quyền truy cập và tải so khớp; nếu yêu cầu nghiệp vụ đòi lưu bền, retry hoặc replay, hãy dùng Redis Streams hay hệ thống message broker phù hợp.

## Tài liệu tham khảo

- [Redis — Pub/Sub: pattern subscriptions, pmessage và nhận trùng](https://redis.io/docs/latest/develop/pubsub/)
- [Redis — PSUBSCRIBE: cú pháp glob và trạng thái subscribed](https://redis.io/docs/latest/commands/psubscribe/)
- [Redis — PUNSUBSCRIBE: gỡ mẫu đã đăng ký](https://redis.io/docs/latest/commands/punsubscribe/)
- [Redis — PUBLISH: độ phức tạp, số client và Cluster](https://redis.io/docs/latest/commands/publish/)
- [Redis — PUBSUB CHANNELS: exact subscribers](https://redis.io/docs/latest/commands/pubsub-channels/)
- [Redis — PUBSUB NUMSUB: không tính pattern listeners](https://redis.io/docs/latest/commands/pubsub-numsub/)
- [Redis — PUBSUB NUMPAT: số unique patterns](https://redis.io/docs/latest/commands/pubsub-numpat/)
- [Redis — Sharded Pub/Sub: SSUBSCRIBE, SPUBLISH và Redis Cluster](https://redis.io/docs/latest/commands/ssubscribe/)
- [Redis — ACL channel patterns và PSUBSCRIBE](https://redis.io/docs/latest/management/security/acl/)
- [Redis — Java Jedis Pub/Sub use cases](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-jedis/)
- [Redis — Keyspace notifications và giới hạn Pub/Sub](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Streams: trường hợp cần retention, replay và ACK](https://redis.io/docs/latest/develop/data-types/streams/)
