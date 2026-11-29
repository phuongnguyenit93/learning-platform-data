# PUBLISH, SUBSCRIBE và vòng đời đăng ký kênh trong Redis

## 1. Pub/Sub giải quyết vấn đề gì?

Một ứng dụng học tập Java có nhiều instance. Khi giảng viên công bố bài giảng mới hoặc dịch vụ cập nhật cache bài học, các instance đang chạy cần được **thông báo ngay** để cập nhật màn hình, làm mới cache hoặc phát tín hiệu tới WebSocket đang kết nối.

Nếu mỗi instance liên tục hỏi database “có sự kiện mới chưa?”, hệ thống tốn truy vấn và có độ trễ phụ thuộc chu kỳ polling. Mô hình **Publish/Subscribe (Pub/Sub)** cho phép:

- **Publisher** phát một thông điệp tới một **channel**.
- **Subscriber** đăng ký các channel cần theo dõi.
- Redis chuyển tiếp thông điệp tới các kết nối đang đăng ký phù hợp tại thời điểm phát.
- Publisher không cần biết địa chỉ từng subscriber, subscriber không cần biết publisher nào phát.

Đây là một bài học trong chương **Pub/Sub và thông báo** thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Module còn bao gồm Redis String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, thiết kế khóa, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Pub/Sub liên quan các chủ đề đó nhưng **không phải là hàng đợi bền vững**.

Ví dụ:

```text
Service quản trị
      |
      | PUBLISH course:published {"courseId":"redis-101", ...}
      v
  +------------------+
  |      Redis       |
  | channel routing  |
  +------------------+
     |       |       |
     v       v       v
 Browser   Cache    Analytics
 gateway  invalid.  live UI
 (đang     (đang     (đang
 đăng ký)  đăng ký)  đăng ký)

Subscriber offline lúc publish:
  không có backlog, không nhận lại khi kết nối trở lại.
```

**Ý chính:** Pub/Sub là cơ chế **phát thông báo theo thời gian thực cho những kết nối đang nghe**, không phải nơi lưu lịch sử sự kiện và không phải cơ chế xác nhận xử lý thành công.

### Sau bài này bạn cần làm được

1. Viết và chạy đúng `PUBLISH channel message`, `SUBSCRIBE channel...`.
2. Hiểu subscriber ở trạng thái nào trước, trong và sau đăng ký; đọc các bản tin xác nhận.
3. Dùng `UNSUBSCRIBE`/`PSUBSCRIBE`/`PUNSUBSCRIBE` đúng ngữ nghĩa.
4. Giải thích ý nghĩa số trả về của `PUBLISH` và vì sao nó **không phải delivery ACK** của ứng dụng.
5. Mô tả disconnect/reconnect, chuyển kênh và shutdown an toàn trong Java.
6. Chọn Pub/Sub khi phù hợp; dùng Redis Streams hoặc database khi cần lưu, replay, consumer groups và reliability.
7. Theo dõi channel/subscriber bằng lệnh `PUBSUB` và thiết kế ACL, channel naming, giới hạn tài nguyên.

## 2. Những thành phần và thuật ngữ cơ bản

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| Publisher | Bên phát tin | Service xử lý publish bài giảng |
| Subscriber | Kết nối Redis nhận tin | Gateway WebSocket hoặc worker cache |
| Channel | Tên tuyến logic mà subscriber đăng ký | `course:published` |
| Message payload | Dữ liệu được chuyển tiếp, Redis không tự giải mã JSON | `{"courseId":"redis-101"}` |
| Subscription | Quan hệ giữa **kết nối** với một channel/pattern | Connection A nghe `course:published` |
| Fan-out | Một tin được gửi tới nhiều subscriber phù hợp | Một PUBLISH, nhiều listener |
| Pattern subscription | Đăng ký một mẫu tên channel | `course:*` |
| ACK subscribe | Xác nhận Redis đã đăng ký channel trên kết nối | `["subscribe","course:published",1]` |
| Message push | Thông điệp Redis đẩy tới subscriber | `["message","course:published","hello"]` |

**Channel không phải Redis key.** Tên `course:published` có thể trùng tên một key thật, nhưng:

- `PUBLISH course:published hello` không tạo key `course:published`.
- `GET course:published` không đọc được lịch sử message.
- `EXPIRE course:published 60` không làm channel chỉ hoạt động 60 giây.
- Redis không duy trì “message backlog” theo tên channel.

Đăng ký gắn với **kết nối Redis đang sống**, không phải một bản ghi Set trong database. Khi connection đóng, đăng ký của connection đó không còn; một connection mới phải thiết lập lại subscription.

### 2.1. Fan-out khác chia việc trong queue

Giả sử có ba subscriber đang nghe một channel:

```text
PUBLISH alerts:system "maintenance"
     |
     +----> Subscriber A nhận
     +----> Subscriber B nhận
     +----> Subscriber C nhận
```

Redis cố gắng chuyển một bản tin đến **mỗi kết nối subscriber phù hợp**. Đây là broadcast. Nếu hai worker cùng nghe kênh `jobs:email`, **cả hai đều có thể nhận cùng event** và cùng gửi email nếu ứng dụng không thiết kế thêm guard.

Trong một queue/consumer group, mục tiêu có thể là **một job được một worker trong nhóm xử lý** và có khả năng retry. Pub/Sub không cung cấp sẵn hợp đồng đó.

## 3. PUBLISH: phát thông điệp tới một channel

Cú pháp:

```text
PUBLISH channel message
```

Ví dụ:

```bash
redis-cli PUBLISH lab:pubsub:news "Redis da san sang"
```

Redis trả một **integer** biểu diễn số client subscriber mà thông điệp được gửi tới theo phạm vi server. Nếu chưa có subscriber, kết quả thường là `0`. Nếu hai kết nối đang đăng ký trực tiếp, publisher có thể nhận `2`.

### 3.1. Số trả về của PUBLISH không chứng minh người dùng đã thấy tin

Phân biệt rõ những mức thành công:

| Mức | Redis PUBLISH có chứng minh được? |
|---|---|
| Command được Redis tiếp nhận và thực thi | Có, nếu có reply hợp lệ |
| Có bao nhiêu kết nối Pub/Sub được Redis phát tới | Có số đếm ở phạm vi lệnh/server |
| Message đến được listener Java trước khi mất kết nối | **Không bảo đảm** |
| Handler Java chạy xong không lỗi | **Không** |
| Event đã được ghi vào database | **Không** |
| Người dùng mở thông báo trên trình duyệt | **Không** |
| Message được lưu để người offline nhận lại | **Không** |

Kể cả `PUBLISH` trả `1`, listener có thể bị ngắt sau khi Redis đưa tin vào output buffer, trước khi ứng dụng xử lý. Nếu `PUBLISH` trả `0`, lệnh vẫn thành công; chỉ không có subscriber phù hợp được đếm ở phạm vi trả lời của lệnh.

**Trong Redis Cluster**, số trả về của `PUBLISH` chỉ đếm client kết nối tới **cùng node với publisher**, không phải tổng số subscriber toàn cụm. Vì thế không dùng số này làm business metric “đã giao cho bao nhiêu thiết bị” khi deploy Cluster.

### 3.2. Payload có cấu trúc cần được application chuẩn hóa

Redis chuyển tiếp message dạng chuỗi byte, **không tự xác thực schema JSON**. Ví dụ phát event:

```bash
redis-cli PUBLISH lab:pubsub:course '{"eventId":"ev-101","type":"COURSE_PUBLISHED","courseId":"redis-101","version":7}'
```

Đặt dấu nháy của shell quanh JSON để toàn bộ object là một tham số. Ứng dụng Java cần parse JSON, kiểm tra:

- `eventId` không rỗng.
- `type` thuộc allowlist.
- `courseId` đúng namespace và quyền đọc.
- `version` là số hợp lệ, không lùi so với phiên bản đang có nếu cần.
- Kích thước message có giới hạn.

Không gửi secret, access token hay dữ liệu người dùng nhạy cảm vô điều kiện trên channel mà nhiều subscriber có quyền đọc.

### 3.3. Độ phức tạp khi phát tới nhiều người nghe

Về nguyên tắc, chi phí phát tăng theo số kết nối subscriber trực tiếp và số đăng ký pattern cần kiểm tra. Pub/Sub không mặc định rẻ như `SET` cho mọi trường hợp khi channel có hàng chục nghìn listener hoặc hàng nghìn pattern.

Không dùng một channel quá rộng cho tất cả event nếu mỗi subscriber lại phải phân tích/bỏ đi phần lớn tin. Khi tải cao cần thiết kế channel granularity, số kết nối, pattern subscription và chiến lược sharded Pub/Sub thích hợp.

## 4. SUBSCRIBE: đăng ký một hoặc nhiều channel

Cú pháp:

```text
SUBSCRIBE channel [channel ...]
```

Trong terminal A:

```bash
redis-cli SUBSCRIBE lab:pubsub:news
```

Redis đưa kết nối terminal A vào **subscribed state** và gửi một bản tin xác nhận:

```text
1) "subscribe"
2) "lab:pubsub:news"
3) (integer) 1
```

Phản hồi này không phải một event được publisher phát. Nó là **notification về trạng thái đăng ký**:

1. Phần tử đầu: `subscribe`.
2. Phần tử thứ hai: tên channel.
3. Phần tử thứ ba: tổng số subscription hiện tại của connection, tính cả dạng pattern theo ngữ nghĩa Pub/Sub.

Đăng ký hai channel:

```bash
redis-cli SUBSCRIBE lab:pubsub:news lab:pubsub:alerts
```

Redis gửi **một bản tin subscribe confirmation cho mỗi channel**, với count tương ứng 1 rồi 2 (khi connection trước đó chưa có subscription nào).

### 4.1. SUBSCRIBE bắt đầu nghe từ khi nào?

Một subscriber chỉ nên coi subscription đã được thiết lập sau khi:

1. Socket Redis kết nối và xác thực thành công.
2. `SUBSCRIBE` được gửi.
3. Redis xác nhận `subscribe` cho channel.
4. Application chuyển readiness của subscriber sang **active**.

**Không có hồi tố:** nếu publisher phát trước khi server đăng ký thành công, message có thể đã bị bỏ qua với subscriber mới. Cũng không có cơ chế “đăng ký từ message ID số 123” trong Pub/Sub.

### 4.2. Một connection có thể nghe nhiều channel

Một subscriber connection có thể đăng ký:

```text
lab:pubsub:news
lab:pubsub:alerts
lab:pubsub:cache-invalidate
```

Mỗi message được đẩy cùng channel gốc; handler cần phân luồng đúng topic. Không cần tạo một TCP connection cho **mỗi channel** nếu dùng một subscriber có thể multiplex nhiều subscription, nhưng cần cô lập các nhóm có tốc độ/độ tin cậy rất khác để một listener quá chậm không kéo tất cả xuống.

### 4.3. SUBSCRIBE không trả danh sách tin đã phát

Giả sử:

```text
T1: PUBLISH lab:pubsub:news "first"  -> không ai nghe
T2: SUBSCRIBE lab:pubsub:news       -> subscriber vừa active
T3: PUBLISH lab:pubsub:news "second"
```

Subscriber mới nhận `second`, **không tự nhận `first`**. Đây là tính chất at-most-once/no history, không phải lỗi của listener.

## 5. Lab hai terminal: quan sát subscribe và publish

Dùng một Redis **lab riêng**, mở hai terminal kết nối cùng Redis instance.

### Bước 1 — Terminal A đăng ký

```bash
redis-cli SUBSCRIBE lab:pubsub:lesson
```

Terminal A hiện ở subscribed mode, hiển thị:

```text
1) "subscribe"
2) "lab:pubsub:lesson"
3) (integer) 1
```

### Bước 2 — Terminal B phát ba tin

```bash
redis-cli PUBLISH lab:pubsub:lesson "lesson-001 created"
redis-cli PUBLISH lab:pubsub:lesson "lesson-001 updated"
redis-cli PUBLISH lab:pubsub:another "this is another channel"
```

Nếu chỉ có A đang nghe `lab:pubsub:lesson`, hai lệnh đầu có thể trả `1`; lệnh thứ ba thường trả `0`. Terminal A nhận hai message:

```text
1) "message"
2) "lab:pubsub:lesson"
3) "lesson-001 created"

1) "message"
2) "lab:pubsub:lesson"
3) "lesson-001 updated"
```

Terminal A **không** nhận tin gửi sang `lab:pubsub:another` khi chưa đăng ký kênh đó.

### Bước 3 — Mở thêm terminal C

```bash
redis-cli SUBSCRIBE lab:pubsub:lesson
```

Trở lại terminal B:

```bash
redis-cli PUBLISH lab:pubsub:lesson "hello A and C"
```

Ở mô hình standalone cùng server, có thể thấy `PUBLISH` trả `2` và cả A/C đều nhận message. Không dùng kết quả 2 để suy luận số người dùng duy nhất: mỗi service có thể mở nhiều connection, hoặc một connection đại diện nhiều người dùng.

### Bước 4 — Thoát và kiểm tra tin đã bỏ lỡ

Trong terminal C, dùng **Ctrl+C** để dừng `redis-cli` đang subscribed. Sau đó terminal B phát:

```bash
redis-cli PUBLISH lab:pubsub:lesson "C missed this"
```

Terminal A còn online có thể nhận; C đã thoát không nhận. Khi mở lại terminal C và chạy `SUBSCRIBE`, C **không được phát bù** tin đã gửi khi offline.

**Lưu ý về redis-cli:** trong chế độ subscribed interactive, `redis-cli` thường không nhận các command khác, kể cả gõ `UNSUBSCRIBE` từ giao diện interactive. Vì vậy lab này dùng **Ctrl+C** để thoát. Ngược lại, trong một chương trình dùng Redis protocol/client library, application có thể gửi `UNSUBSCRIBE` theo đúng giao thức để thay đổi subscription mà không cần đóng kết nối.

## 6. Định dạng các bản tin Redis đẩy tới subscriber

Subscriber không nhận một kiểu payload duy nhất. Redis đẩy cả thông tin **đăng ký/hủy đăng ký** và **message**.

| Loại phản hồi | Hình thức khái niệm | Ý nghĩa |
|---|---|---|
| `subscribe` | `["subscribe",channel,count]` | Đã đăng ký trực tiếp |
| `unsubscribe` | `["unsubscribe",channel,count]` | Đã hủy đăng ký trực tiếp |
| `message` | `["message",channel,payload]` | Message do PUBLISH gửi |
| `psubscribe` | `["psubscribe",pattern,count]` | Đã đăng ký pattern |
| `punsubscribe` | `["punsubscribe",pattern,count]` | Đã hủy pattern |
| `pmessage` | `["pmessage",pattern,channel,payload]` | Message trúng pattern |
| `ssubscribe` | `["ssubscribe",shardchannel,count]` | Đã đăng ký sharded channel |
| `sunsubscribe` | `["sunsubscribe",shardchannel,count]` | Đã hủy sharded channel |
| `smessage` | `["smessage",shardchannel,payload]` | Message từ SPUBLISH |

Phần lớn ví dụ dạng mảng trên minh họa khái niệm RESP2. RESP3 sử dụng cơ chế push frame; **không tự coi mọi frame là business message**. Client Java phổ biến ánh xạ chúng thành callback riêng, như subscribe acknowledgment và message callback.

### 6.1. Subscription count phản ánh trạng thái của một connection

Khi đăng ký thêm channel, count tăng. Khi hủy một subscription, count giảm. Với đăng ký trực tiếp và pattern, count có thể bao gồm cả hai loại; vì vậy khi `UNSUBSCRIBE` toàn bộ kênh trực tiếp, count chưa chắc về 0 nếu vẫn có `PSUBSCRIBE`.

Đừng diễn giải count của ACK là số subscriber trên toàn Redis server: nó là **số subscription đang hoạt động trên connection hiện tại**.

### 6.2. Phân biệt ACK với message thật

Một service mới kết nối có thể nhận:

```text
["subscribe","lab:pubsub:news",1]
["message","lab:pubsub:news","hello"]
```

Handler chỉ nên đưa phần tử cuối của frame `message` vào business processor. Nếu nhầm ACK `subscribe` thành event ứng dụng, hệ thống có thể sinh notification giả hoặc parse JSON lỗi.

## 7. Vòng đời subscription: kết nối, đăng ký, nhận, hủy, đóng

Một subscription không phải hợp đồng tồn tại độc lập khi application restart. Nó có **vòng đời gắn với kết nối Redis**.

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connecting: open TCP/TLS, AUTH
    Connecting --> Connected: handshake OK
    Connecting --> Backoff: connect/auth error
    Connected --> Subscribing: SUBSCRIBE channels
    Subscribing --> Active: receive subscribe ACK
    Subscribing --> Backoff: disconnect/timeout
    Active --> Active: receive message, process
    Active --> Changing: add/remove channels
    Changing --> Active: ACK confirms nonzero subscriptions
    Active --> Unsubscribing: stop requested
    Unsubscribing --> Connected: last subscription removed
    Active --> Backoff: connection lost
    Changing --> Backoff: connection lost
    Backoff --> Connecting: reconnect with jitter
    Connected --> Disconnected: graceful close
    Unsubscribing --> Disconnected: close after ACK
```

### 7.1. Các trạng thái cần theo dõi

| Trạng thái | Điều xảy ra | Readiness nên báo |
|---|---|---|
| DISCONNECTED | Không có socket phục vụ Pub/Sub | Not ready |
| CONNECTING | Đang DNS/TCP/TLS/AUTH | Not ready |
| CONNECTED | Socket đã mở nhưng chưa ACK subscription | Chưa ready cho kênh |
| SUBSCRIBING | Đã yêu cầu SUBSCRIBE, đang chờ xác nhận | Chưa ready cho kênh |
| ACTIVE | Redis xác nhận subscription đúng channel | Ready ở thời điểm hiện tại |
| CHANGING | Đang thêm/hủy channel | Theo dõi từng channel, không giả định mọi channel active |
| RECONNECTING | Connection cũ lỗi, backoff rồi tạo lại | Not ready; tin trong gap bị mất |
| UNSUBSCRIBING | Đang yêu cầu bỏ subscription | Đang shutdown/cập nhật config |
| CLOSED | Connection đã đóng/stop | Not ready |

**Readiness của subscriber khác readiness kết nối Redis**: `PING` thành công trên publisher connection không chứng minh subscriber đã đăng ký đủ kênh. Cần chờ ACK hoặc callback subscribe, và nếu cần quan sát trạng thái kết nối của subscriber.

### 7.2. Khi nào subscriber bắt đầu nhận tin?

Ở góc nhìn Redis, việc đăng ký có hiệu lực khi Redis xử lý `SUBSCRIBE`; ACK thông báo cho client. Client có thể nhận message rất sát thời điểm ACK trong luồng push; hãy thiết kế listener nhận frame liên tục, không bỏ event vì còn đang chạy setup callback.

Ở góc nhìn ứng dụng, nếu chức năng quan trọng cần chắc chắn không bỏ sót sự kiện lúc khởi động, **chỉ chờ ACK vẫn không đủ**: những sự kiện trước đó đã mất, cần đồng bộ lại trạng thái từ nguồn bền vững.

### 7.3. Khi kết nối rơi

Nếu TCP bị ngắt, subscriber không còn nhận được message. Redis sẽ loại trạng thái subscription gắn với connection cũ khi xác định socket đóng, nhưng có thể có một khoảng phát hiện disconnect.

Client reconnect thường:

1. Tạo/kích hoạt connection mới.
2. Xác thực/TLS như cấu hình.
3. Đăng ký lại tất cả channel và pattern mong muốn.
4. Chờ xác nhận đăng ký.
5. Cập nhật trạng thái ready; nếu cần, **reconcile với nguồn bền vững**.

Một số phiên bản client tự thực hiện re-subscribe, nhưng cần kiểm tra đúng dependency và hành vi failover của bản client đang dùng; không giả định mọi client luôn tự khôi phục.

### 7.4. Khi thay đổi kênh

Nếu người dùng đang xem khóa học A rồi chuyển sang B:

```text
SUBSCRIBE course:A
... receive messages for A ...
SUBSCRIBE course:B
UNSUBSCRIBE course:A
... receive messages for B ...
```

Thứ tự đăng ký B trước, rồi hủy A giúp giảm khoảng trống đối với nhu cầu nhận B, nhưng có thể có giai đoạn **nghe cả hai channel**. Nếu cần semantics “chỉ nhận đúng một course”, tầng business phải filter theo trạng thái mong muốn/phiên bản session.

### 7.5. Khi shutdown

Một service Java nên:

1. Ngừng nhận đăng ký mới từ HTTP/WebSocket.
2. Đánh dấu subscriber không còn ready.
3. Yêu cầu unsubscribe/cancel listener theo API client.
4. Cho phép handler hoàn tất các công việc ngắn đang chạy trong budget.
5. Đóng Pub/Sub connection, sau đó đóng các resources liên quan.

Không dùng `CLIENT KILL` bừa bãi từ một service chỉ để unsubscribe; đây là lệnh quản trị có phạm vi lớn và rủi ro ảnh hưởng connection khác.

## 8. UNSUBSCRIBE: hủy đăng ký mà không mất dữ liệu Redis

Cú pháp:

```text
UNSUBSCRIBE [channel ...]
```

Trong một ứng dụng dùng Redis client library, subscriber connection có thể gửi:

```text
SUBSCRIBE lab:pubsub:a lab:pubsub:b
UNSUBSCRIBE lab:pubsub:a
```

Sau khi Redis xác nhận `unsubscribe` cho `a`, kết nối vẫn tiếp tục nghe `b`. Khi muốn bỏ tất cả kênh trực tiếp:

```text
UNSUBSCRIBE
```

Không đối số nghĩa là hủy **tất cả đăng ký trực tiếp** của connection, **không mặc nhiên hủy các pattern** đã đăng ký bằng `PSUBSCRIBE`. Nếu chỉ còn pattern, connection vẫn ở subscribed state.

### 8.1. Hiểu bản tin xác nhận unsubscribe

Nếu trước đó connection có hai channel và một pattern:

```text
SUBSCRIBE channel:A channel:B      -> count = 1, rồi 2
PSUBSCRIBE channel:*               -> count = 3
UNSUBSCRIBE channel:A              -> count = 2
UNSUBSCRIBE channel:B              -> count = 1
PUNSUBSCRIBE channel:*             -> count = 0
```

Sau xác nhận cuối cùng với count bằng 0, connection không còn subscription nào. Với RESP2, client có thể quay lại trạng thái dùng các command Redis thông thường theo giao thức. Một số client library có lifecycle riêng để duy trì chuyên dụng Pub/Sub connection ngay cả khi không còn subscription, nên việc **có thể dùng command** không đồng nghĩa nên trộn traffic thường trên cùng object.

### 8.2. Hủy đăng ký và đóng kết nối là hai thao tác khác nhau

| Hành động | Hậu quả |
|---|---|
| `UNSUBSCRIBE channel:A` | Bỏ A, vẫn nhận các channel/pattern khác |
| `UNSUBSCRIBE` không đối số | Bỏ các channel đăng ký trực tiếp |
| `PUNSUBSCRIBE` không đối số | Bỏ các pattern |
| `SUNSUBSCRIBE` | Bỏ các shard channel tương ứng |
| `RESET` khi giao thức hỗ trợ | Đưa connection về trạng thái protocol bình thường, xóa các subscription phù hợp |
| Đóng TCP connection | Redis loại toàn bộ subscription thuộc connection |
| Java process crash | Connection mất; không có replay sau khi ứng dụng chạy lại |

Không cần dùng `DEL channel` để “xóa đăng ký”: tên channel không phải key. Tương tự, `PUBLISH` một message đặc biệt `"unsubscribe"` không tự hủy đăng ký; nó chỉ là payload trừ khi ứng dụng tự quy định một command nội bộ.

### 8.3. redis-cli và thư viện client khác nhau

Trong ứng dụng Java, một đối tượng Pub/Sub listener có API để unsubscribe mà không phải dừng process. Nhưng terminal `redis-cli SUBSCRIBE ...` là một phiên interactive chuyên nhận push messages; tài liệu Redis lưu ý `redis-cli` không nhận lệnh `UNSUBSCRIBE` khi đang ở chế độ đó. **Dùng Ctrl+C** để thoát lab CLI, không cố gõ lệnh vào terminal A rồi cho rằng Redis bị lỗi.

Muốn trình diễn UNSUBSCRIBE có ACK, nên viết một client program nhỏ hoặc dùng client library có API phù hợp, không dựa vào command line CLI tương tác.

## 9. PSUBSCRIBE và PUNSUBSCRIBE: lắng nghe theo mẫu kênh

Khi số kênh thay đổi động theo tổ chức, chủ đề hoặc vùng, có thể dùng glob-style pattern:

```text
PSUBSCRIBE pattern [pattern ...]
PUNSUBSCRIBE [pattern ...]
```

Ví dụ trong terminal A:

```bash
redis-cli PSUBSCRIBE 'lab:pubsub:course:*'
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:course:redis "course redis updated"
redis-cli PUBLISH lab:pubsub:course:java "course java updated"
redis-cli PUBLISH lab:pubsub:user:42 "not a course event"
```

Subscriber pattern nhận hai message đầu, không nhận message cuối. Dạng phản hồi `pmessage` có **bốn phần tử**:

```text
["pmessage","lab:pubsub:course:*","lab:pubsub:course:redis","course redis updated"]
```

Trong đó, hai chuỗi giữa lần lượt là **pattern đã khớp** và **channel thực sự phát**.

### 9.1. Glob pattern không phải regular expression

Redis Pub/Sub pattern sử dụng ký hiệu glob:

| Pattern | Khớp ví dụ | Không khớp ví dụ |
|---|---|---|
| `orders:*` | `orders:new`, `orders:updated:42` | `user:orders` |
| `alert:?` | `alert:a` | `alert:ab` |
| `status:[ab]` | `status:a`, `status:b` | `status:c` |
| `course:202?` | `course:2025` | `course:2030` |

`*` khớp chuỗi ký tự có thể dài hoặc rỗng; `?` khớp một ký tự; dấu ngoặc vuông mô tả lớp ký tự. Tên kênh có thể có những ký tự đặc biệt của glob; cần escape khi muốn khớp nguyên văn.

### 9.2. Một message có thể được chuyển đến nhiều callback trên cùng connection

Giả sử cùng một connection đăng ký cả:

```text
SUBSCRIBE lab:pubsub:course:redis
PSUBSCRIBE lab:pubsub:course:*
```

Một lệnh:

```redis
PUBLISH lab:pubsub:course:redis "new"
```

có thể tạo:

- Một frame `message` vì kênh được đăng ký trực tiếp.
- Một frame `pmessage` vì pattern cũng khớp.

Nếu đăng ký nhiều pattern giao nhau, một message còn có thể khớp nhiều pattern. Vì vậy, ứng dụng **không thể coi mỗi callback là một event nghiệp vụ duy nhất**. Dùng `eventId` hoặc logic dedup nếu callback lặp gây tác động đáng kể.

Số trả về `PUBLISH` không phải một thước đo đáng tin cậy của **số lần business callback hoặc số event đã xử lý**, đặc biệt khi subscriber vừa nghe exact channel vừa nghe pattern.

### 9.3. Tránh wildcard quá rộng

```text
PSUBSCRIBE '*'
```

trên Redis có traffic cao có thể nhận **mọi message** trên nhiều kênh, tốn băng thông, CPU parse và memory subscriber. Ngoài rủi ro bảo mật, mỗi `PUBLISH` cần kiểm tra các pattern liên quan. Dùng prefix đúng nghiệp vụ, giới hạn số pattern và cân nhắc shard/namespace.

## 10. Trạng thái của subscriber trong RESP2 và RESP3

Một connection trong RESP2 đã SUBSCRIBE thường chỉ được gửi nhóm lệnh Pub/Sub/quản lý trạng thái:

```text
PING
PSUBSCRIBE / PUNSUBSCRIBE
SUBSCRIBE / UNSUBSCRIBE
SSUBSCRIBE / SUNSUBSCRIBE
QUIT
RESET
```

Không nên dùng cùng connection RESP2 để gọi `GET`, `SET` hoặc `PUBLISH` rồi kỳ vọng nó xử lý như một client Redis bình thường.

Với **RESP3** (chọn qua `HELLO 3` khi client/server hỗ trợ), Redis cho phép các command khác trong subscribed state. Tuy nhiên:

1. Thư viện client có thể vẫn hạn chế API của Pub/Sub connection.
2. Stream RESP3 có push frames xen với command replies; client cần parser đúng.
3. Dùng một connection dành riêng để subscribe vẫn giúp code rõ ràng, dễ giám sát và tránh cạnh tranh với các request bình thường.

### 10.1. Vì sao cần connection riêng cho subscriber?

```text
Java service
    |
    +--> normal connection -----> GET, SET, PUBLISH, PUBSUB NUMSUB
    |
    +--> pub/sub connection ----> SUBSCRIBE, push message, UNSUBSCRIBE
```

Lợi ích:

- Không xung đột giao thức ở RESP2.
- Dễ cấu hình reconnect và lifecycle subscriber riêng.
- Handler push không làm cản trở đồng thời các thao tác Redis thường trên cùng socket.
- Có thể đặt metric/pool/budget riêng cho subscription dài hạn.

Connection Pub/Sub thường **sống lâu**, không borrow/release như một GET ngắn. Nếu mỗi người dùng WebSocket mở một Redis subscription connection riêng trong mỗi instance, số TCP connections có thể tăng rất nhanh.

### 10.2. Multiplex nhiều client ứng dụng trên một subscriber Redis

Một gateway có 10.000 WebSocket users có thể chỉ cần **một hoặc vài connection Redis Pub/Sub** theo nhóm channel. Gateway nhận message rồi fan-out tiếp cho đúng các session WebSocket nội bộ:

```text
Redis SUBSCRIBE notifications:tenant-a
             |
             v
      Gateway instance X
       |       |       |
       v       v       v
    WS-001   WS-002   WS-003
```

Đổi lại, gateway phải tự quản lý map subscriber/session, quyền truy cập và buffer. Một message tới channel tenant không có nghĩa mọi user trong tenant được phép xem mọi event.

## 11. At-most-once: thông điệp mất ở đâu trong vòng đời?

Redis Pub/Sub có semantics **at-most-once**: server chuyển tiếp message tới kết nối đang nghe, **không lưu để phát lại**. Khi message không đến được subscriber hoặc listener xử lý thất bại, Redis Pub/Sub không có cơ chế retry/ACK/durable backlog tích hợp.

### 11.1. Bốn cửa sổ dễ mất tin

| Thời điểm | Sự cố | Redis Pub/Sub làm gì? |
|---|---|---|
| Trước SUBSCRIBE | Publisher phát sớm | Subscriber mới không nhận lịch sử |
| Giữa SUBSCRIBE và callback app ready | Application chưa nhận/đọc kịp push | Phụ thuộc client/buffer; không có replay bền vững |
| Trong lúc kết nối bị ngắt | Publisher vẫn phát | Subscriber offline mất những message đó |
| Sau Redis đã push, trước khi handler hoàn tất | Java exception/stop/queue drop | Redis không tự gửi lại |

Đây là lý do Pub/Sub thích hợp tín hiệu **có thể mất** hoặc **có thể suy ra lại từ trạng thái bền vững**, ví dụ “đã có cache mới, hãy kiểm tra version”.

### 11.2. Redis Pub/Sub không có message ID, ACK, pending list

| Tính năng | Pub/Sub | Redis Streams |
|---|---|---|
| Có channel/live fan-out | Có | Có thể broadcast bằng mỗi consumer/nhóm riêng |
| Event được lưu trong Redis để đọc sau | **Không** | **Có** |
| Subscriber offline nhận tin cũ sau reconnect | **Không** | Có thể đọc lại từ offset/ID phù hợp |
| Consumer group chia việc | **Không** | `XGROUP`, `XREADGROUP` |
| Consumer ACK xử lý xong | **Không** | `XACK` |
| Theo dõi pending/unacked | **Không** | `XPENDING` |
| Redis quản lý retry message nghiệp vụ | **Không** | Ứng dụng có thể reclaim/retry pending |
| Subscriber nhận tin ngay khi online | Có | Có, khi consumer đang đọc/đợi |

Streams cũng không tự biến side effect bên ngoài Redis thành “exactly-once”; phải kết hợp idempotency và quản lý transaction.

### 11.3. PUBLISH trả thành công không đồng nghĩa gửi email thành công

**Thiết kế không an toàn:**

```text
HTTP checkout
   -> PUBLISH email:send orderId
   -> trả "order success"

Email worker mất kết nối -> event biến mất.
```

**Thiết kế an toàn hơn:**

```text
HTTP checkout
   -> database commit order + outbox event
   -> trả kết quả giao dịch

Outbox worker
   -> XADD mail:jobs event
   -> consumer group đọc, gửi email, XACK
   -> idempotency xử lý duplicate/retry

PUBLISH notifications:order orderId (tùy chọn)
   -> các gateway cập nhật UI ngay khi còn online
```

Pub/Sub ở đây chỉ là **đường truyền thông báo nhanh**; dữ liệu và event quan trọng được giữ bền ở database/Stream.

### 11.4. Thứ tự message và những điều không được suy diễn

Redis chuyển tiếp các thông điệp tới subscriber theo thứ tự chúng được Redis xử lý/publish trong phạm vi một luồng liên quan. Nhưng ứng dụng không nên suy ra:

- Hai publisher ở các máy khác nhau đã cùng thống nhất thứ tự business theo timestamp.
- Mọi message có thứ tự toàn cục xuyên các shard/cluster nodes.
- Handler Java xử lý xong theo thứ tự callback nếu giao việc sang executor nhiều luồng.
- Một subscriber reconnect sẽ nhìn thấy một stream liên tục không khoảng trống.

Nếu tính đúng thứ tự phiên bản quan trọng, thêm `version`/`sequence` và kiểm tra lại **trạng thái nguồn** thay vì dựa hoàn toàn vào thứ tự callback Pub/Sub.

## 12. Keyspace notifications là cơ chế khác với channel do app phát

Redis có thể tạo thông báo tự động khi key thay đổi nếu tính năng **keyspace notifications** được bật và cấu hình phù hợp (ví dụ `notify-keyspace-events`). Điều này cũng dùng Pub/Sub channels nội bộ như `__keyspace@0__:somekey` hoặc `__keyevent@0__:expired`.

Nhưng bài học `PUBLISH`/`SUBSCRIBE` tập trung vào **channel do ứng dụng tự đặt và phát**. Không nhầm:

```text
PUBLISH lab:pubsub:cache-invalidate "course:42"
```

với:

```text
SET course:42 "..."  -> Redis có thể phát keyspace event nếu bật cấu hình
```

Thông báo keyspace cũng thường có ngữ nghĩa **fire-and-forget**, có thể mất khi subscriber offline và không phải CDC log bền vững. Sự kiện hết hạn key có thể phát khi Redis thực sự phát hiện/loại bỏ key, không nhất thiết đúng chính xác từng mili-giây của TTL.

**Không dùng keyspace notification làm audit log hoặc hệ thống workflow bắt buộc không mất sự kiện.** Nếu cần tính đúng, dùng luồng dữ liệu bền vững phù hợp.

## 13. Java với Lettuce: publisher và subscriber có connection riêng

Với Java, một cách phổ biến là dùng Lettuce. Ví dụ dưới đây tập trung vào lifecycle và ranh giới kết nối, không cần tạo thêm file trong bài học.

### 13.1. Tạo RedisClient và publisher connection

Giả sử project đã khai báo dependency `io.lettuce:lettuce-core` tương thích với Redis server:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class PubSubPublisher implements AutoCloseable {
    private final StatefulRedisConnection<String, String> connection;

    public PubSubPublisher(RedisClient client) {
        // client được quản lý ở cấp application, không shutdown tại đây.
        this.connection = client.connect();
    }

    public long publishCourseEvent(String jsonMessage) {
        if (jsonMessage == null || jsonMessage.length() > 16_384) {
            throw new IllegalArgumentException("invalid message size");
        }
        // Trả số client mà Redis báo đã gửi tới; không phải ACK xử lý.
        return connection.sync().publish(
                "lab:pubsub:course:published", jsonMessage);
    }

    @Override
    public void close() {
        connection.close();
    }
}
```

Điểm cần lưu ý:

- Đây là **publisher connection bình thường**, dùng lệnh Redis thường và `PUBLISH`.
- Payload đã được serialized thành JSON từ tầng domain có schema, không nối dữ liệu user tự do vào channel.
- Kết quả `long` chỉ là số kết nối Redis báo đã gửi message tới, không phải số người đã thấy hoặc lưu thành công.
- Khi publish timeout, không biết chắc command đã chạy hay chưa; gửi lại có thể tạo message trùng ở tầng ứng dụng.

### 13.2. Tạo một subscriber connection có listener

Ví dụ với API Lettuce `StatefulRedisPubSubConnection` và `RedisPubSubAdapter`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

public final class CourseNotificationSubscriber implements AutoCloseable {
    private final StatefulRedisPubSubConnection<String, String> connection;
    private final RedisPubSubAdapter<String, String> listener;

    public CourseNotificationSubscriber(RedisClient client) {
        connection = client.connectPubSub(); // connection riêng
        listener = new RedisPubSubAdapter<String, String>() {
            @Override
            public void subscribed(String channel, long count) {
                System.out.println("SUBSCRIBED " + channel + " count=" + count);
            }

            @Override
            public void unsubscribed(String channel, long count) {
                System.out.println("UNSUBSCRIBED " + channel + " count=" + count);
            }

            @Override
            public void message(String channel, String payload) {
                // Chỉ demo: production KHÔNG xử lý I/O nặng ở callback.
                System.out.println(channel + " -> " + payload);
            }

            @Override
            public void message(String pattern, String channel,
                                String payload) {
                System.out.println("PATTERN " + pattern + " " + channel);
            }
        };
        connection.addListener(listener);
    }

    public void start() {
        // subscribe đồng bộ: chờ subscription xác nhận theo hợp đồng client.
        connection.sync().subscribe("lab:pubsub:course:published");
    }

    public void alsoListenToReviews() {
        connection.sync().subscribe("lab:pubsub:course:reviewed");
    }

    public void stopListeningToReviews() {
        connection.sync().unsubscribe("lab:pubsub:course:reviewed");
    }

    @Override
    public void close() {
        try {
            connection.sync().unsubscribe(
                    "lab:pubsub:course:published",
                    "lab:pubsub:course:reviewed");
        } finally {
            connection.removeListener(listener);
            connection.close();
        }
    }
}
```

**Đây là ví dụ học tập**, không phải một component production đã xử lý đủ connection failure, shutdown timeout và reconnect:

1. `connectPubSub()` tạo connection khác publisher.
2. Listener phải được gắn **trước** khi subscribe để không bỏ callback đầu tiên.
3. Callback `subscribed` là nơi thích hợp để cập nhật trạng thái đăng ký được xác nhận.
4. Các API `sync()` có thể block gọi thread cho đến ACK hoặc timeout. Không khởi tạo subscriber trực tiếp trên request thread mà không có budget.
5. `close()` minh họa unsubscribe và đóng resource; nếu socket đã mất, unsubscribe có thể lỗi, nhưng `finally` vẫn đóng listener/connection. Production cần shutdown coordinator và logging lỗi có kiểm soát.
6. Redis client version mới có thể thay đổi cụ thể về method signatures; kiểm tra dependency thực tế.

### 13.3. Callback Lettuce chạy trên I/O event loop

Trong các thiết lập Lettuce phổ biến, callback Pub/Sub được gọi trên thread của Netty event loop. **Không** làm những việc sau trực tiếp trong `message()`:

```java
// Không nên làm trong Redis I/O callback:
database.callSlowQuery();
remoteHttpClient.blockingCall();
Thread.sleep(1000);
sendEmailWithRetry();
```

Thay vào đó, chuyển sự kiện sang một **executor/buffer có giới hạn**, không để queue tăng vô hạn. Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        1, 1, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

// Gọi bên trong listener khi nhận message:
try {
    executor.execute(() -> handleNotification(channel, payload));
} catch (RejectedExecutionException dropped) {
    metrics.increment("redis_pubsub_handler_queue_dropped");
    // Nếu event quan trọng, KHÔNG chỉ dựa vào callback này;
    // đọc lại nguồn bền vững/reconcile hoặc dùng Streams.
}
```

Đây là **đoạn ghép vào service có sẵn**, nên `channel`, `payload`, `handleNotification` và `metrics` là biến/đối tượng do application định nghĩa, không phải một class độc lập có thể biên dịch nguyên khối.

Một worker đơn luồng có thể giúp giữ thứ tự xử lý trong một queue, nhưng có thể quá chậm ở QPS cao. Một worker pool nhiều luồng tăng throughput nhưng có thể đảo thứ tự hoàn tất; khi đó cần ordering theo entity, partition, sequence hoặc thiết kế không phụ thuộc thứ tự.

### 13.4. Java main minh họa lifecycle

```java
import io.lettuce.core.RedisClient;

public class PubSubDemo {
    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (CourseNotificationSubscriber subscriber =
                     new CourseNotificationSubscriber(client);
             PubSubPublisher publisher = new PubSubPublisher(client)) {
            subscriber.start();
            long connected = publisher.publishCourseEvent(
                    "{\"eventId\":\"demo-1\",\"courseId\":\"redis-101\"}");
            System.out.println("Redis reported subscribers=" + connected);
            Thread.sleep(200); // Chỉ dành cho demo.
        } finally {
            client.shutdown();
        }
    }
}
```

Khi chạy theo thứ tự, `start()` đã gửi subscribe và chờ ACK rồi mới publish, giảm race khởi động. `Thread.sleep` chỉ dành cho demo, **không** đảm bảo handler xử lý xong; production cần lifecycle/readiness/flush theo thiết kế riêng.

### 13.5. Jedis cũng dùng connection riêng

Với Jedis, một listener `JedisPubSub` thường được chạy trên thread chuyên dụng để nghe blocking subscription:

```java
// Pseudocode cấu trúc, không phải file Java độc lập:
JedisPubSub listener = new JedisPubSub() {
    @Override
    public void onMessage(String channel, String message) {
        enqueueNotification(channel, message);
    }
};
// Chạy subscribe() trên một thread chuyên dụng và connection riêng.
// Đóng/UNSUBSCRIBE qua API client, không dùng chung socket cho GET/SET.
```

Jedis và Lettuce có API/pooling khác nhau theo phiên bản. Nguyên tắc chung không đổi: **socket subscriber sống lâu, listener không block, và reconnect không tái tạo lịch sử message đã mất.**

## 14. Reconnect và khôi phục sau mất kết nối

Trong một ứng dụng nhiều instance, mất kết nối có thể xuất phát từ restart Redis, failover, idle connection bị firewall đóng, lỗi mạng, deploy mới, hoặc chính ứng dụng. Một subscriber đã nhận ACK hôm qua không có nghĩa kết nối hiện tại vẫn đang nghe.

### 14.1. Quản lý danh sách channel mong muốn

Tách **desired subscriptions** (những kênh service muốn nghe) với **active subscriptions** (những kênh Redis đã ACK trên connection hiện hành):

```text
desiredChannels = {
  "notifications:course",
  "notifications:system"
}

activeChannels = {}

Kết nối mới:
  for each channel in desiredChannels:
      SUBSCRIBE channel
  on "subscribe" ACK:
      activeChannels.add(channel)

Mất kết nối:
  activeChannels.clear()
  readiness = false

Kết nối lại:
  gửi lại desiredChannels
  đợi ACK, rồi cập nhật readiness
```

Một số client (bao gồm Lettuce trong nhiều cấu hình) hỗ trợ auto-reconnect và duy trì subscription; **không được đồng thời đăng ký lại thủ công thiếu kiểm soát** nếu client đã tự xử lý. Kiểm tra tài liệu của **phiên bản client đang dùng** và cách library phát connection lifecycle events. Nếu code tự quản lý, cần tránh double subscribe hoặc callback/listener bị đăng ký nhiều lần sau reconnect.

### 14.2. Backoff và jitter

Khi hàng trăm instance cùng mất Redis, reconnect liên tục không giới hạn có thể tạo *thundering herd*. Dùng exponential backoff và jitter:

```text
Attempt 1: ~200 ms + jitter
Attempt 2: ~400 ms + jitter
Attempt 3: ~800 ms + jitter
...
Maximum: ví dụ 30 s
```

Các giá trị chỉ là ví dụ; xác định theo SLO và client library. Không reconnect trong vòng lặp không delay. Theo dõi số lần reconnect và thời gian subscriber ở trạng thái not ready.

### 14.3. Re-subscribe không phải replay

Giả sử:

```text
12:00:00 SUBSCRIBE ACK version=10
12:00:05 Redis connection broken
12:00:07 Publisher gửi version=11
12:00:08 Publisher gửi version=12
12:00:10 Subscriber reconnect + SUBSCRIBE ACK
12:00:11 Publisher gửi version=13
```

Subscriber có thể nhận 10 trước disconnect và 13 sau reconnect; **11 và 12 không tự được phát lại**. Vì vậy với dữ liệu quan trọng:

1. Sau reconnect/ACK, đọc trạng thái/version hiện tại từ nguồn bền vững.
2. Nếu version đã thay đổi, làm mới cache/state dù không nhận được event tương ứng.
3. Giữ logic cập nhật idempotent, không để event cũ ghi đè state mới.
4. Nếu cần xử lý **từng** event, không đủ để chỉ đọc trạng thái cuối; dùng Streams/outbox/event log.

### 14.4. Race giữa reconcile và message mới

Nếu subscriber:

```text
1) GET current state
2) SUBSCRIBE
```

thì sự kiện xảy ra giữa GET và SUBSCRIBE có thể bị mất. Một mẫu mạnh hơn cho **state notification**:

```text
1) SUBSCRIBE, chờ ACK
2) GET current version/state từ nguồn có thẩm quyền
3) Áp dụng state nếu version mới hơn
4) Khi nhận message, đọc lại version/state hoặc chỉ áp dụng nếu version cao hơn
```

Sự kiện publish gần GET vẫn có thể đến trước/sau GET; kiểm tra version và cập nhật đơn điệu giúp tránh quay về trạng thái cũ. Với giao dịch yêu cầu theo dõi *mọi event*, pattern này không thay thế event log.

## 15. Thiết kế channel naming và message envelope

Tên channel cần dễ đọc, ổn định và không trùng namespace mơ hồ. Có thể chọn:

```text
app:env:domain:event[:scope]

learning:prod:course:published
learning:prod:course:updated
learning:prod:cache:invalidate
learning:prod:tenant:42:notifications
learning:stage:course:published
```

Đây là quy ước ứng dụng, không phải cú pháp Redis bắt buộc.

### 15.1. Tránh một kênh cho mỗi user nếu không cần

```text
notifications:user:000001
notifications:user:000002
...
notifications:user:900000
```

Một subscription per user có thể tạo lượng subscription/metadata rất lớn, đặc biệt nếu mỗi gateway instance phải nghe nhiều user. Tùy workload, tốt hơn là:

- Dùng channel theo tenant/nhóm/vùng.
- Gateway nhận event, kiểm tra recipient rồi fan-out tới WebSocket users nội bộ.
- Dùng key/value state hoặc Streams nếu cần offline inbox.
- Cân nhắc sharded Pub/Sub nếu Cluster và QPS cao.

**Không có một công thức naming chung**: một channel quá rộng tăng fan-out và traffic thừa, một channel quá nhỏ tăng số subscription và chi phí quản lý. Chọn qua đo thực tế.

### 15.2. Message envelope nên có gì?

```json
{
  "eventId": "a6f3c2d0",
  "type": "COURSE_UPDATED",
  "schemaVersion": 1,
  "courseId": "redis-101",
  "courseVersion": 27,
  "occurredAt": "2026-11-29T08:00:00Z",
  "tenantId": "tenant-42"
}
```

Ý nghĩa các field:

| Field | Công dụng |
|---|---|
| `eventId` | Giúp application dedup logic nếu callback bị lặp hoặc publisher retry |
| `type` | Chọn handler phù hợp |
| `schemaVersion` | Kiểm soát compatibility khi nâng cấp |
| `courseId` | Biết entity cần refresh |
| `courseVersion` | Loại cập nhật lỗi thời, chống xử lý ngược |
| `occurredAt` | Truy vết, không thay thế thứ tự do Redis áp đặt |
| `tenantId` | Hỗ trợ routing/authorization, nhưng không đủ làm ACL |

*Payload chỉ là ví dụ; timestamp không nhằm khẳng định thời gian hiện tại.* Nên hạn chế gửi toàn bộ object lớn; gửi ID + version rồi lấy dữ liệu từ nguồn ổn định thường an toàn hơn nếu sự kiện có thể mất.

### 15.3. Không lấy eventId làm chứng cứ giao hàng đúng một lần

Một UUID trong payload **không khiến Redis Pub/Sub tự dedup**. Nếu listener callback lặp hoặc client publish lại cùng event, chỉ ứng dụng mới có thể loại trùng dựa vào state/idempotency. Nếu xử lý có side effect như gửi tiền/đổi quyền, dùng database unique constraint hoặc cơ chế giao dịch tương đương.

## 16. Pub/Sub trong Redis Cluster và sharded Pub/Sub

Redis Cluster hỗ trợ hai mô hình:

1. **Global Pub/Sub**: `PUBLISH`/`SUBSCRIBE` (và pattern subscriptions).
2. **Sharded Pub/Sub** (Redis 7.0+): `SPUBLISH`/`SSUBSCRIBE`/`SUNSUBSCRIBE`.

### 16.1. Global Pub/Sub được broadcast qua các node

Trong Cluster, subscriber có thể đăng ký ở một node, publisher phát tại một node khác; cluster chuyển thông điệp tới các node liên quan để subscriber nhận.

```text
Publisher --PUBLISH--> Node A
                           |
                           | Cluster bus global fan-out
                           v
                         Node B --> Subscriber 1
                           |
                           v
                         Node C --> Subscriber 2
```

Điều này đơn giản cho ứng dụng nhưng có thể khiến network trên cluster bus và CPU tăng khi tần suất publish rất cao.

**Lưu ý số đếm:** `PUBLISH` trong Redis Cluster chỉ trả số client nhận tin **kết nối cùng node của publisher**; không suy ra tổng client toàn Cluster từ con số này.

### 16.2. Sharded Pub/Sub từ Redis 7.0

```text
SPUBLISH shardchannel message
SSUBSCRIBE shardchannel [shardchannel ...]
SUNSUBSCRIBE [shardchannel ...]
```

Sharded channel được băm ra Redis hash slot tương tự Redis key. Tin được chuyển đến **shard sở hữu slot đó** và các node trong shard, thay vì broadcast toàn bộ cluster.

Ví dụ minh họa:

```bash
redis-cli SSUBSCRIBE lab:pubsub:{tenant-42}:updates
```

Trong terminal khác có cluster-aware client và routing hợp lệ:

```bash
redis-cli SPUBLISH lab:pubsub:{tenant-42}:updates "refresh"
```

Trên Cluster, cần gửi command tới node xử lý slot của shard channel; một client cluster-aware giúp định tuyến. Kết nối subscribe phải đến primary hoặc replica phục vụ shard đó. Nếu dùng `SSUBSCRIBE` nhiều channel trong **một command**, các channel phải cùng slot; muốn nghe các slot khác nhau, dùng những command và connection/routing phù hợp.

### 16.3. Global và sharded channel không phải một không gian tin

| Lệnh phát | Lệnh đăng ký tương ứng |
|---|---|
| `PUBLISH channel message` | `SUBSCRIBE channel` hoặc `PSUBSCRIBE pattern` |
| `SPUBLISH shardchannel message` | `SSUBSCRIBE shardchannel` |

Đừng kỳ vọng `SUBSCRIBE foo` tự nhận message gửi qua `SPUBLISH foo ...` chỉ vì trùng text channel. Chúng là hai cơ chế routing khác nhau; cần chuyển cả publisher và subscriber khi migrate.

### 16.4. Kênh và hash tag

```text
lab:pubsub:{tenant-42}:alerts
lab:pubsub:{tenant-42}:updates
lab:pubsub:{tenant-43}:alerts
```

Hai kênh có cùng tag `{tenant-42}` sẽ được băm vào cùng slot khi dùng sharded Pub/Sub; điều này có thể thuận lợi cho quản trị theo tenant, nhưng nếu tenant có lưu lượng rất lớn sẽ tạo **hot shard**. Không gom mọi channel vào tag `{global}` nếu mục tiêu là phân tải.

### 16.5. Cảnh báo về failover và routing

Sharded Pub/Sub giảm fan-out cluster-wide, nhưng **không làm message bền vững**. Khi failover/resharding, connection có thể phải reconnect/reroute/resubscribe; những message phát trong khoảng mất kết nối vẫn có nguy cơ mất. Phải kiểm thử trên cluster thật cùng phiên bản client Java, không chỉ standalone Redis.

## 17. Database number, keyspace và phạm vi channel

Redis Pub/Sub **không bị phân tách theo logical database index**:

```text
Client A: SELECT 0; SUBSCRIBE events
Client B: SELECT 1; PUBLISH events "hello"
```

Subscriber A có thể nhận message của B nếu cùng server và channel, vì tên channel không tự kèm DB index. Đây là bẫy trong Redis standalone khi ứng dụng dùng `SELECT 0/1` để chia môi trường test/prod.

**Không đặt test và production trên cùng Redis rồi chỉ dựa vào DB index để tách Pub/Sub.** Đặt prefix môi trường và ACL channel, tốt hơn là triển khai Redis riêng nếu cần cô lập nghiêm ngặt.

Ngược lại, keyspace notifications `__keyspace@0__` có số database trong channel name do thiết kế tính năng đó; đừng nhầm trường hợp này với channel app thông thường.

## 18. Quan sát subscription hiện tại bằng PUBSUB

Vì channel không phải Redis key, không thể dùng `KEYS *` hoặc `SCAN` để liệt kê “những channel có message”. Redis cung cấp nhóm lệnh đọc trạng thái **Pub/Sub hiện đang active**.

### 18.1. PUBSUB CHANNELS

```bash
redis-cli PUBSUB CHANNELS
redis-cli PUBSUB CHANNELS 'lab:pubsub:*'
```

Lệnh trả tên những channel đang có **ít nhất một direct subscriber**, có thể lọc theo pattern. Nếu một subscriber chỉ đăng ký `PSUBSCRIBE 'lab:pubsub:*'`, các channel phù hợp **không tự xuất hiện** trong danh sách CHANNELS khi không có direct subscriber.

Không dùng kết quả CHANNELS để thống kê mọi channel từng được publish: đó là tập động, có thể rỗng dù hệ thống vừa có hàng triệu PUBLISH mà không ai nghe.

### 18.2. PUBSUB NUMSUB

```bash
redis-cli PUBSUB NUMSUB lab:pubsub:news lab:pubsub:alerts
```

Phản hồi dạng cặp channel–count:

```text
lab:pubsub:news    2
lab:pubsub:alerts  0
```

Số này đếm **direct subscribers**, **không bao gồm pattern-only subscribers**. Do đó `PUBSUB NUMSUB some-channel = 0` không đủ để kết luận `PUBLISH some-channel` sẽ không được ai nghe, vì có thể có `PSUBSCRIBE some:*`.

### 18.3. PUBSUB NUMPAT

```bash
redis-cli PUBSUB NUMPAT
```

Trả số lượng **pattern subscriptions** trên server. Một client đăng ký ba pattern góp ba subscription; đây không phải số subscriber unique hoặc số channel phù hợp với những pattern đó.

### 18.4. Redis Cluster: introspection không là tổng toàn cụm

Các lệnh `PUBSUB CHANNELS`, `NUMSUB`, `NUMPAT` trong Cluster thể hiện trạng thái Pub/Sub theo **ngữ cảnh của node** đang nhận command, không phải dashboard toàn cluster. Muốn tổng hợp số connection/subscription toàn hệ, collector cần lấy dữ liệu phù hợp từ các node/shard rồi hiểu đúng các định nghĩa.

Với sharded Pub/Sub, Redis cung cấp:

```text
PUBSUB SHARDCHANNELS [pattern]
PUBSUB SHARDNUMSUB [shardchannel ...]
```

Các lệnh sharded trả thông tin liên quan shard, không nên trộn với `PUBSUB CHANNELS/NUMSUB` của global Pub/Sub khi phân tích.

### 18.5. CLIENT LIST, INFO và SLOWLOG

```bash
redis-cli CLIENT LIST
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`CLIENT LIST` có thể cho thấy connection loại Pub/Sub theo các trường/flags của phiên bản Redis. `INFO clients` giúp nhìn tổng số client và những vấn đề như client buffer, còn `INFO commandstats`/stats giúp theo dõi lượt PUBLISH.

**Giới hạn:** `SLOWLOG` chủ yếu ghi thời gian thực thi command tại Redis; nó không tự đo business handler Java có nhận và xử lý thành công không, cũng không đo toàn bộ network latency. Muốn biết số notification người dùng thấy, đo ở gateway/consumer và trình duyệt bằng metrics riêng, không dựa hoàn toàn vào Redis.

## 19. Backpressure: khi subscriber chậm hơn publisher

Pub/Sub không có hàng đợi bền vững theo từng subscriber. Tuy nhiên, TCP và Redis vẫn có **output buffer** cho client đang nhận tin. Nếu publisher gửi nhanh hơn subscriber tiêu thụ, bộ nhớ/buffer có thể tăng, server có thể chấm dứt kết nối chậm theo cấu hình.

```text
Publisher: 50.000 msg/s
      |
      v
 Redis Pub/Sub fan-out
      |
      v
Subscriber chỉ xử lý 1.000 msg/s
      |
      +--> buffer tại Redis / socket / client queue tăng
      +--> latency tăng, memory tăng
      +--> disconnect hoặc drop ở ứng dụng
      +--> các message mất, không có replay
```

### 19.1. Client output buffer limits

Redis có cấu hình như `client-output-buffer-limit pubsub` để hạn chế output buffer của Pub/Sub clients. Khi client vượt giới hạn cứng hoặc giữ buffer trên ngưỡng mềm đủ lâu, server có thể đóng connection nhằm bảo vệ memory.

**Không nên** đặt output buffer vô hạn vì muốn “không mất tin”: điều đó chỉ chuyển rủi ro sang OOM, network congestion và latency. Nếu không được mất tin, lựa chọn đúng là **durable messaging** (Streams/queue/event log), không phải tăng buffer vô hạn cho Pub/Sub.

### 19.2. Buffer tại application cũng cần giới hạn

Lettuce callback nhận message nhanh, sau đó gửi cho worker pool. Nếu worker chậm:

| Chiến lược | Phù hợp khi | Đánh đổi |
|---|---|---|
| Drop newest khi buffer đầy | Notification không quan trọng, refresh được | Bỏ lỡ tín hiệu |
| Drop oldest/coalesce theo entity | Cache invalidation, chỉ cần version mới | Không giữ mọi event |
| Bounded queue + báo overload | Quan sát tình trạng rõ ràng | Vẫn có thể bỏ tin; cần reconcile |
| Backpressure từ publisher | Chỉ khi có một protocol riêng kiểm soát tốc độ | Redis Pub/Sub không có ACK/credit built-in |
| Redis Streams | Mọi event cần lưu và retry | Thêm storage/consumer state/operational complexity |

Nếu event là “khóa học có version 27”, việc bỏ một notification version 26 có thể không sao **nếu subscriber luôn kiểm tra version mới nhất khi làm mới state**. Nếu event là “trừ 1 điểm khỏi tài khoản”, bỏ một event sẽ sai; phải dùng nguồn bền vững.

### 19.3. Chi phí fan-out

Giả sử:

- Publisher gửi `R=2.000 messages/s`.
- Mỗi message có payload trung bình `S=1 KiB`.
- Có `N=100 subscriber connections` cùng nghe.

Băng thông payload outbound lý thuyết khoảng:

\[
R\times S\times N
=2000\times1024\times100
=204800000\ \text{byte/s}
\]

tương đương **khoảng 205 MB/s** (thập phân), chưa tính overhead TCP/RESP, cluster forwarding và TLS. Một tin chỉ 1 KiB vẫn có thể tạo traffic lớn khi N cao. Lượng traffic thực phụ thuộc topology và những subscriber thật sự phù hợp.

Đó là lý do cần tránh phát toàn bộ event lớn tới mọi gateway khi chỉ một nhóm nhỏ cần biết.

### 19.4. Dấu hiệu subscriber lag hoặc overload

- `connected_clients` hoặc số Pub/Sub connections tăng bất thường.
- Memory output buffer / dropped connection tăng.
- Số message handler xử lý giảm so với số callback nhận.
- Java callback queue tiến gần capacity.
- End-to-end notification latency tăng.
- Reconnect count tăng, có nhiều khoảng thời gian not-ready.
- Trong Cluster, cluster bus traffic tăng mạnh do global Pub/Sub.

Không có Redis metric mặc định nào tự xác nhận “business notification đã được người dùng đọc”. Đo pipeline từ publisher đến callback/gateway/UI theo yêu cầu sản phẩm.

## 20. ACL, phân tách tenant và an toàn thông điệp

Redis hỗ trợ quyền Pub/Sub bằng ACL, trong đó có các quyền theo **channel pattern** (cú pháp `&pattern` trong ACL ở các phiên bản hỗ trợ). Có thể hạn chế user chỉ được subscribe/publish trên các channel phù hợp với vai trò.

### 20.1. Phân quyền publisher và subscriber

Một thiết kế hợp lý:

```text
User: course-publisher
  được PUBLISH: learning:prod:course:*
  không được SUBSCRIBE: nội dung tenant khác

User: course-gateway
  được SUBSCRIBE: learning:prod:course:published
  không được PUBLISH: admin/system/security channels
```

ACL của Redis cần được định nghĩa theo **lệnh** và **channel pattern**, không chỉ theo Redis key pattern. Vì channel không phải key, chỉ giới hạn key bằng `~key:*` không chắc đã giới hạn Pub/Sub đúng mục tiêu.

### 20.2. Ví dụ định hướng ACL

Trên bản Redis hỗ trợ channel ACL:

```text
ACL SETUSER example-reader on >a-strong-password resetkeys resetchannels &learning:prod:course:* +subscribe +psubscribe +ping
```

Đây là **cú pháp minh họa** dành cho một user thử nghiệm, không phải chính sách production đầy đủ. Cú pháp ACL, quyền Pub/Sub, authentication và lệnh introspection có khác biệt theo version; chỉ quản trị viên được phép tạo/sửa ACL và phải kiểm tra trên môi trường lab. **Không dùng password literal ví dụ** trong hệ thống thật; cấp secret bằng cơ chế quản lý phù hợp.

Những điểm cần kiểm soát thêm:

1. Tài khoản publisher chỉ có quyền phát vào channel được phép.
2. Tài khoản subscriber chỉ được nghe channel phù hợp, không dùng `PSUBSCRIBE '*'`.
3. Không cho tenant chọn channel từ raw string rồi gửi trực tiếp tới Redis mà không validate.
4. Không gửi JWT, refresh token, mật khẩu hoặc PII dưới dạng payload toàn cục.
5. Redis TLS và ACL không thay được kiểm tra quyền của user cuối ở WebSocket gateway.
6. Đặt giới hạn số lượng pattern/subscriptions và message size theo tài khoản/service.

### 20.3. Pub/Sub không có quyền đọc lịch sử vì không có lịch sử

Không phải vì Pub/Sub không lưu event mà nó an toàn trước rò rỉ: một subscriber đang online với quyền rộng có thể nhận message chứa dữ liệu nhạy cảm ngay khi publisher phát. Nên xem channel payload như dữ liệu có thể bị quan sát bởi mọi connection có quyền subscribe tương ứng.

### 20.4. Pub/Sub và bảo mật trong nhiều môi trường

Vì channel không bị scope theo logical Redis database index, prefix environment/tenant là điều kiện tối thiểu:

```text
learning:dev:course:published
learning:staging:course:published
learning:prod:course:published
```

Nếu sản phẩm có yêu cầu cách ly nghiêm ngặt, nên tách Redis deployment/credentials/ACL. Không kỳ vọng chỉ dùng `SELECT 1` sẽ cô lập thông điệp.

## 21. Ví dụ kiến trúc: cache invalidation bằng thông báo nhanh

Ứng dụng có nhiều instance giữ cache bài giảng ở memory, trong khi database hoặc Redis Hash là nguồn dữ liệu đã được commit.

### 21.1. Thiết kế sai

```text
Instance A cập nhật DB
  -> PUBLISH "invalidate-course-42"
  -> coi như cache mọi instance đều đã bị xóa

Instance B offline vài giây rồi reconnect
  -> không nhận event
  -> tiếp tục dùng cache version cũ mãi mãi
```

### 21.2. Thiết kế có nguồn trạng thái bền vững

```mermaid
flowchart TD
    A["Admin cập nhật course"] --> B["Commit DB course version 42"]
    B --> C["Publish course:updated ID + version"]
    C --> D["Gateway/cache instance A đang online"]
    C --> E["Gateway/cache instance B đang online"]
    D --> F["Invalidate / fetch version mới"]
    E --> G["Invalidate / fetch version mới"]
    B --> H["Durable state: DB course + version"]
    I["Instance C reconnect"] --> J["Reconcile version từ DB/Redis"]
    H --> J
    J --> K["Tự refresh nếu cache stale"]
```

Các nguyên tắc:

1. Ghi DB và version **trước** khi phát notification, hoặc dùng outbox để tránh “DB chưa commit mà message đã phát”.
2. Message mang entity ID và version, không cần mang full object.
3. Instance nhận được notification vẫn kiểm tra version nếu cần chống xử lý lùi.
4. Instance không nhận được notification vẫn tự phát hiện stale bằng TTL, version check, reconnect reconciliation hoặc invalidation định kỳ.
5. Không để Pub/Sub là **cơ chế duy nhất** quyết định tính đúng của cache.

### 21.3. Chống race và trùng event

Giả sử một instance nhận:

```text
version=42, rồi version=41 vì callback bị xử lý lệch thứ tự
```

Nếu apply version 41 sau version 42, cache bị lùi. Đặt:

```text
if message.version > cached.version:
    invalidateAndLoadLatest(entityId)
else:
    ignore
```

Đây chỉ là pseudocode; việc cập nhật version trong cache cũng cần atomic/lock theo kiến trúc khi nhiều thread cùng xử lý. Một cách đơn giản là notification chỉ đánh dấu “stale” và lần đọc tiếp theo tải **trạng thái mới nhất** từ nguồn.

## 22. Những lỗi thiết kế phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| PUBLISH luôn trả 0 | Không có direct/pattern subscriber phù hợp trên node, sai channel, kết nối mất | Kiểm tra ACK, channel name, client LIST, cluster scope |
| Pub/Sub không nhận tin đầu tiên | Publish trước SUBSCRIBE ACK | Chờ ACK hoặc sync subscribe; nếu cần backlog thì dùng Streams |
| Subscriber offline mất tin | At-most-once | Durable source/reconcile/Streams |
| Java listener không nhận dù PING OK | Ping chạy connection khác, subscriber chưa subscribe | Theo dõi ACK và readiness riêng |
| SUBSCRIBE làm command GET “treo” | Dùng RESP2 subscriber connection cho lệnh thường | Connection Pub/Sub riêng |
| redis-cli không chạy UNSUBSCRIBE | CLI interactive đang trong subscribe mode | Ctrl+C; dùng client library để unsubscribe |
| Một event xử lý hai lần | Exact channel và pattern cùng khớp; retry publisher | Dedup event ID và tránh subscription giao nhau |
| PUBSUB CHANNELS không thấy pattern | Lệnh chỉ liệt kê exact-match active channels | Dùng PUBSUB NUMPAT và metrics app |
| NUMSUB trả 0 nhưng có người nhận | Pattern-only subscriber hoặc Cluster node khác | Đọc đúng định nghĩa và scope |
| Phát trong Cluster nhận count nhỏ | PUBLISH count chỉ local node | Đừng xem là tổng toàn cluster |
| Queue Java tăng không giới hạn | Handler chậm, không giới hạn backpressure | Bounded queue/coalesce hoặc Streams |
| Redis ngắt subscriber chậm | Output buffer vượt giới hạn | Giảm fan-out, xử lý nhanh, giám sát; không nâng buffer vô hạn |
| Cache stale sau reconnect | Message mất trong gap | Reconcile version từ nguồn |
| Tenant thấy tin của tenant khác | ACL channel quá rộng hoặc gateway không kiểm tra recipient | Siết ACL, prefix, quyền domain |
| Pub/Sub không tách môi trường bằng SELECT | Channel global trong instance | Namespace theo môi trường/Redis riêng |
| API gộp PUBLISH với job queue | Nhầm broadcast với worker assignment | Redis Streams/queue có ACK |
| Message quá lớn | Gửi cả document thay vì ID/version | Payload nhỏ; tra dữ liệu riêng |
| Sharded message không được nhận | Dùng SUBSCRIBE với SPUBLISH hoặc routing sai slot | SSUBSCRIBE đúng shard và client cluster-aware |

### 22.1. Checklist xử lý sự cố trong thực tế

Khi không nhận được notification:

1. Xác minh publisher và subscriber đang dùng **đúng Redis deployment**, TLS/ACL và channel string.
2. Kiểm tra subscriber **đã nhận ACK** sau khi kết nối/reconnect chưa.
3. Xem Redis `PUBSUB CHANNELS`, `NUMSUB`/`NUMPAT` với đúng phạm vi node.
4. Kiểm tra callback có ném exception hoặc buffer executor bị đầy không.
5. Xem output-buffer disconnect và số reconnect trong telemetry.
6. Nếu dùng Cluster, xác định lệnh là global hay sharded Pub/Sub.
7. Nếu message đã gửi trong lúc subscriber offline, **không tìm trong Redis channel để replay**; truy nguồn bền vững.

Đừng dùng `MONITOR` trên production như công cụ chẩn đoán thường xuyên: nó có thể tăng tải, lộ payload và cần quyền quản trị. Sử dụng metrics, tracing và log có giới hạn trước.

## 23. Bài thực hành có đáp án định hướng

Các bài sau dùng namespace `lab:pubsub:` để tránh xung đột ứng dụng, yêu cầu Redis **lab**, ít nhất hai terminal. Không chạy `FLUSHALL` hoặc các lệnh quản trị trên Redis dùng chung. Ví dụ sharded Pub/Sub cần Redis 7.0+ và triển khai/định tuyến phù hợp.

### Bài 1 — PUBLISH khi không có subscriber

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex1 "first event"
```

**Yêu cầu:** giải thích vì sao kết quả thường là 0 và message `first event` có được Redis lưu để terminal A SUBSCRIBE sau 10 giây nhận lại hay không.

**Đáp án:** 0 nghĩa không có client được đếm là đã phát tới ở phạm vi command/node; Pub/Sub không lưu lịch sử, subscriber mới không được replay.

### Bài 2 — PUBLISH khi một subscriber đã ACK

Terminal A:

```bash
redis-cli SUBSCRIBE lab:pubsub:ex2
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex2 "hello"
```

**Yêu cầu:** chỉ ra ba phần tử của frame `subscribe` và `message`, xác định số trả về PUBLISH trên standalone Redis khi chỉ có một subscriber trực tiếp.

**Đáp án:** ACK `["subscribe","lab:pubsub:ex2",1]`; message `["message","lab:pubsub:ex2","hello"]`. PUBLISH thường trả 1; không bảo đảm callback xử lý hay người dùng nhìn thấy. Dùng Ctrl+C thoát terminal A.

### Bài 3 — Fan-out cho hai subscribers

Mở A và C cùng:

```bash
redis-cli SUBSCRIBE lab:pubsub:ex3
```

B phát:

```bash
redis-cli PUBLISH lab:pubsub:ex3 "broadcast"
```

**Yêu cầu:** quan sát A/C có nhận cùng message không. Có thể dùng channel này làm queue để **chỉ một** worker gửi email không?

**Đáp án:** A và C cùng nhận; đây là broadcast, không phân chia công việc theo worker. Gửi email cần job queue/Streams và idempotency.

### Bài 4 — Chênh lệch giữa publish trước và sau SUBSCRIBE

```text
T1 publisher phát "A"
T2 subscriber SUBSCRIBE và nhận ACK
T3 publisher phát "B"
```

**Yêu cầu:** subscriber nhận A, B hay cả hai? Điều gì xảy ra nếu subscriber reconnect giữa T2 và T3?

**Đáp án:** trong tình huống không lỗi, chỉ nhận B. Nếu mất kết nối đúng thời gian phát B, B cũng có thể bị bỏ lỡ. Reconnect không tự replay A hoặc B.

### Bài 5 — PSUBSCRIBE và pattern

Terminal A:

```bash
redis-cli PSUBSCRIBE 'lab:pubsub:ex5:*'
```

Terminal B:

```bash
redis-cli PUBLISH lab:pubsub:ex5:a one
redis-cli PUBLISH lab:pubsub:ex5:b two
redis-cli PUBLISH lab:pubsub:ex4:a other
```

**Yêu cầu:** xác định message nào A nhận và các thành phần của `pmessage`.

**Đáp án:** A nhận `one` và `two`, không nhận `other`. Frame pmessage gồm type, pattern, channel gốc và payload.

### Bài 6 — Một kết nối đăng ký exact và pattern cùng lúc

Giả sử code Java:

```text
SUBSCRIBE lab:pubsub:ex6:a
PSUBSCRIBE lab:pubsub:ex6:*
PUBLISH lab:pubsub:ex6:a "x"
```

**Yêu cầu:** vì sao listener có thể nhận hai callback cho một PUBLISH? Cần làm gì nếu callback kích hoạt side effect quan trọng?

**Đáp án:** một callback là `message` cho exact channel, một là `pmessage` cho pattern. Tránh subscription chồng nhau hoặc dùng event ID và nguồn idempotency để không xử lý trùng.

### Bài 7 — Hủy một kênh nhưng giữ kênh khác

Subscriber của một ứng dụng Java đã đăng ký:

```text
SUBSCRIBE channel:A channel:B
PSUBSCRIBE channel:*
```

**Yêu cầu:** sau khi gọi `UNSUBSCRIBE channel:A`, những thông điệp nào có thể tiếp tục tới listener? Nếu gọi `UNSUBSCRIBE` không đối số, subscription count đã về 0 chưa? Phải gọi thêm lệnh nào?

**Đáp án:** còn B và pattern; A vẫn có thể tới qua pattern `channel:*`. Hủy hết direct channels vẫn còn pattern, cần `PUNSUBSCRIBE`. Đừng nhầm ACK count là số subscriber server.

### Bài 8 — Dùng PUBSUB introspection

Terminal A đăng ký trực tiếp `lab:pubsub:ex8:a`; C chỉ PSUBSCRIBE `lab:pubsub:ex8:*`. B chạy:

```bash
redis-cli PUBSUB CHANNELS 'lab:pubsub:ex8:*'
redis-cli PUBSUB NUMSUB lab:pubsub:ex8:a lab:pubsub:ex8:b
redis-cli PUBSUB NUMPAT
```

**Yêu cầu:** giải thích vì sao NUMSUB của `ex8:b` bằng 0 dù C có thể nhận PUBLISH tới kênh b. Trên Cluster, kết quả có phạm vi gì?

**Đáp án:** NUMSUB chỉ đếm direct subscribers, pattern-only không tính; introspection Cluster chỉ ở phạm vi node Pub/Sub context, không tổng toàn cụm.

### Bài 9 — Reconnect và trạng thái bị bỏ lỡ

Service cập nhật course version từ 4 lên 5 rồi 6 trong khi subscriber ngắt mạng; sau reconnect nó nhận message version 7.

**Yêu cầu:** làm sao đảm bảo cache phản ánh version 7 mới nhất mà không cần nhận lại message 5 và 6?

**Đáp án:** subscriber subscribe lại, sau ACK đọc state/version từ DB hoặc Redis nguồn; chỉ áp dụng version mới hơn. Pub/Sub chỉ là trigger, nguồn dữ liệu có thẩm quyền mới trả trạng thái cuối.

### Bài 10 — Subscription lifecycle với Java

Thiết kế một Java service:

```text
start -> connectPubSub -> addListener -> SUBSCRIBE
     -> ACK -> ACTIVE
stop  -> UNSUBSCRIBE -> close connection -> CLOSED
```

**Yêu cầu:** giải thích vì sao phải lắng nghe ACK, tại sao cần publisher connection riêng, khi nào application được coi là ready, và điều gì xảy ra nếu callback chạy I/O chậm.

**Đáp án:** Redis connection mở chưa có nghĩa subscribe thành công. Tách connection tránh xung đột subscribed mode; listener blocking có thể làm chậm việc đọc socket và tràn buffer. Dùng bounded queue/executor, theo dõi overload và reconcile khi mất message.

### Bài 11 — Pub/Sub so với Redis Streams

Cho ba yêu cầu:

1. Gateway đang online cần biết “course đã cập nhật”, có thể tự fetch state mới.
2. Hệ thống gửi 100% hóa đơn/ email sau thanh toán, worker có thể offline 10 phút.
3. Dashboard live cần nhận tín hiệu presence, không cần lịch sử.

**Đáp án định hướng:** (1) Pub/Sub + state/version/TTL; (2) database outbox + Redis Streams/queue với ACK/idempotency; (3) Pub/Sub thích hợp nếu “current presence” được lấy lại từ nguồn trạng thái phù hợp.

### Bài 12 — Sharded Pub/Sub trên Redis Cluster

Trên Redis 7.0+ có Cluster, hãy mô tả:

```text
SPUBLISH lab:pubsub:{tenant-1}:updates "refresh"
SSUBSCRIBE lab:pubsub:{tenant-1}:updates
```

**Yêu cầu:** vì sao phải định tuyến đúng slot, vì sao `SUBSCRIBE` thường không nhận tin từ `SPUBLISH`, và tại sao tập trung mọi tenant vào tag `{all}` gây hot shard?

**Đáp án:** sharded Pub/Sub dùng hash slot; subscriber phải nghe đúng shard channel bằng SSUBSCRIBE. Global và sharded là hai cơ chế riêng. Tag chung làm dồn traffic vào một slot/shard.

### Bài 13 — Tính băng thông fan-out

Publisher gửi 1.500 message/s, mỗi message 2 KiB, 50 subscriber phù hợp.

\[
\text{payloadOutbound} =1500\times2048\times50
=153600000\ \mathrm{byte/s}
\]

**Yêu cầu:** đổi sang MB/s và giải thích vì sao số liệu này chưa tính overhead mạng/cluster bus.

**Đáp án:** khoảng 153,6 MB/s (thập phân); có thể cao hơn do RESP framing, TCP/TLS, cluster forwarding và application buffering.

### Bài 14 — ACL và logical database

Service A dùng `SELECT 0`, service B dùng `SELECT 1` trên cùng Redis standalone. Cả hai subscribe/publish channel `learning:course:published`.

**Yêu cầu:** có bảo đảm cô lập giữa hai DB không? Làm sao tránh service dev nghe tin prod?

**Đáp án:** không; Pub/Sub channel không scope theo SELECT. Dùng prefix môi trường, quyền channel ACL và Redis deployment riêng nếu cần cách ly thực sự.

### Bài 15 — Kiểm tra khả năng mất message khi output buffer đầy

Một subscriber xử lý được 100 message/s nhưng publisher phát 10.000 message/s, message trung bình 512 byte, nhiều pattern rộng.

**Yêu cầu:** dự đoán buffer/latency, mô tả cơ chế disconnect, đề xuất hai phương án cho notification “có thể bỏ qua” và job “không thể mất”.

**Đáp án:** output buffer/queue tăng, nguy cơ disconnect; với notification có thể coalesce và reconcile trạng thái, với job bắt buộc dùng durable stream/queue, backpressure/ACK và monitoring.

## 24. Câu hỏi tự kiểm tra

1. Vì sao publisher không cần biết subscriber có bao nhiêu instance?
2. PUBLISH tác động lên Redis key hay một channel routing riêng?
3. PUBLISH trả 0 có phải command lỗi không?
4. PUBLISH trả 1 có bảo đảm người dùng đã thấy tin không?
5. Trên Redis Cluster, số PUBLISH trả về có đếm tất cả subscriber toàn cụm không?
6. Hai worker cùng SUBSCRIBE `email:send` có cùng nhận một message không?
7. Có thể lấy lịch sử message bằng `GET channelName` không?
8. Phản hồi `subscribe` có bao nhiêu phần tử, ý nghĩa count là gì?
9. Tại sao app nên chờ subscribe ACK trước khi coi listener ready?
10. Client offline trước PUBLISH rồi online lại có được replay không?
11. Redis Pub/Sub là at-most-once, at-least-once hay exactly-once?
12. Vì sao `UNSUBSCRIBE` không đối số có thể chưa khiến connection thoát subscribed state?
13. `PUNSUBSCRIBE` có xóa exact-channel subscriptions không?
14. Redis-cli đang SUBSCRIBE thì thường thoát như thế nào?
15. Pattern `orders:*` có phải regular expression không?
16. Frame `pmessage` khác `message` ở điểm nào?
17. Vì sao một message có thể tạo hai callback trên cùng một connection?
18. RESP2 subscriber connection được gửi những loại command nào?
19. RESP3 có cho phép dùng command khác trong subscribed state không, và vì sao vẫn nên tách connection?
20. Khi một socket subscriber bị ngắt, điều gì xảy ra với subscription của nó?
21. Tự reconnect có đồng nghĩa message bị mất trong gap sẽ được gửi lại không?
22. Vì sao desired subscriptions và active subscriptions cần tách riêng?
23. Readiness của subscriber khác kết quả `PING` Redis ở đâu?
24. Vì sao callback Lettuce không nên chạy một database query blocking?
25. `PUBSUB CHANNELS` có hiện những channel chỉ có pattern subscriber không?
26. `PUBSUB NUMSUB` có bao gồm pattern-only subscribers không?
27. `PUBSUB NUMPAT` đếm unique clients hay pattern subscriptions?
28. Vì sao lệnh `PUBLISH` có thể tăng băng thông theo số subscriber?
29. Redis output-buffer limit giải quyết bảo vệ memory bằng cách nào?
30. Redis Cluster global Pub/Sub khác sharded Pub/Sub thế nào?
31. `SPUBLISH` phải ghép với `SUBSCRIBE` hay `SSUBSCRIBE`?
32. Một lệnh SSUBSCRIBE có thể đăng ký nhiều shard channels ở các slot khác nhau tùy ý không?
33. Vì sao `SELECT 0` và `SELECT 1` không cô lập Pub/Sub?
34. Redis ACL key pattern có tự thay channel ACL không?
35. Khi nào có thể dùng Pub/Sub để invalidating cache?
36. Khi nào cần Streams, consumer group và ACK?
37. Một JSON payload có `eventId` có tự được Redis dedup không?
38. Vì sao notification cần version/sequence nếu các handler chạy song song?
39. Pub/Sub có phù hợp cho audit log và giao dịch tài chính không?
40. Với client ngắt 5 giây, cách nào phát hiện và sửa cache stale mà không cần nhận lại tất cả message?

## 25. Checklist triển khai và tổng kết

| Hạng mục | Cần xác minh |
|---|---|
| **Mục đích** | Live notification/broadcast hay job bắt buộc không mất? |
| **Lệnh đúng** | PUBLISH/SUBSCRIBE, PSUBSCRIBE hoặc SPUBLISH/SSUBSCRIBE |
| **Lifecycle** | Connect, SUBSCRIBE, chờ ACK, ACTIVE, UNSUBSCRIBE, close |
| **Connection** | Publisher connection riêng subscriber connection |
| **Giao thức** | RESP2 restrictions và push frame RESP3 |
| **Channel naming** | Prefix app/environment/tenant, không nhận raw channel tùy tiện |
| **Payload** | Schema version, eventId, entity/version, giới hạn byte |
| **Ordering** | Không suy ra thứ tự hoàn tất handler khi chạy nhiều thread |
| **Delivery** | At-most-once, không replay, không handler ACK |
| **Reconnect** | Backoff, jitter, auto re-subscribe theo client version |
| **Reconcile** | State/version bền vững để sửa khoảng trống mất message |
| **Backpressure** | Bounded queues, output buffer metrics, drop/coalesce policy |
| **Security** | ACL channel, TLS, tenant checks, không log payload nhạy cảm |
| **Cluster** | Global vs sharded Pub/Sub, slot routing, count local node |
| **Monitoring** | PUBSUB CHANNELS/NUMSUB/NUMPAT, CLIENT LIST, app counters |
| **Durability** | Dùng Streams/outbox/database nếu event bắt buộc không mất |
| **Tests** | Hai terminal, nhiều subscribers, offline gap, reconnect/failover |

### Bảng lệnh ghi nhớ

| Lệnh | Tác dụng | Điểm cần nhớ |
|---|---|---|
| `PUBLISH channel msg` | Phát một message | Trả số client được Redis gửi tới, không là ACK xử lý |
| `SUBSCRIBE channel...` | Đăng ký exact channels | Nhận subscribe ACK và message push |
| `UNSUBSCRIBE channel...` | Hủy exact subscriptions | Không tự hủy patterns |
| `PSUBSCRIBE pattern...` | Đăng ký glob channels | Nhận `pmessage` và có thể callback trùng |
| `PUNSUBSCRIBE pattern...` | Hủy pattern subscriptions | Cần để về count 0 nếu còn pattern |
| `PUBSUB CHANNELS` | Xem exact channels có subscriber | Không phải lịch sử channel |
| `PUBSUB NUMSUB` | Đếm direct subscribers từng channel | Không gồm pattern-only clients |
| `PUBSUB NUMPAT` | Đếm pattern subscriptions | Không là unique users |
| `SPUBLISH` | Phát shard channel | Redis 7.0+, routing theo slot |
| `SSUBSCRIBE` | Nghe sharded channels | Không thay được bằng SUBSCRIBE |
| `SUNSUBSCRIBE` | Hủy sharded subscription | Khác UNSUBSCRIBE global |
| `XADD/XREADGROUP/XACK` | Lưu/đọc/ACK trong Streams | Dùng khi cần durability và retry |

**Kết luận:** `PUBLISH` và `SUBSCRIBE` đem lại cách **broadcast thông báo thời gian thực** đơn giản: publisher phát vào channel và mọi subscriber đang hoạt động nhận message theo luồng. Muốn dùng đúng phải nắm **vòng đời đăng ký gắn với connection**, ACK và các trạng thái chuyển kênh/hủy đăng ký; không lấy số trả về PUBLISH làm bằng chứng handler đã hoàn tất; không giả định reconnect tạo replay. Hãy kết hợp Pub/Sub với dữ liệu/version bền vững khi cần đồng bộ trạng thái, và chuyển sang Redis Streams/outbox khi từng sự kiện bắt buộc phải được xử lý.

### Tài liệu Redis chính thức

- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — ngữ nghĩa, giao thức, at-most-once, pattern và sharded Pub/Sub.
- [PUBLISH](https://redis.io/docs/latest/commands/publish/) — phát tin và ý nghĩa số reply.
- [SUBSCRIBE](https://redis.io/docs/latest/commands/subscribe/) / [UNSUBSCRIBE](https://redis.io/docs/latest/commands/unsubscribe/) — đăng ký/hủy exact channel.
- [PSUBSCRIBE](https://redis.io/docs/latest/commands/psubscribe/) / [PUNSUBSCRIBE](https://redis.io/docs/latest/commands/punsubscribe/) — glob pattern subscriptions.
- [PUBSUB CHANNELS](https://redis.io/docs/latest/commands/pubsub-channels/), [PUBSUB NUMSUB](https://redis.io/docs/latest/commands/pubsub-numsub/), [PUBSUB NUMPAT](https://redis.io/docs/latest/commands/pubsub-numpat/) — introspection.
- [Sharded Pub/Sub](https://redis.io/docs/latest/develop/pubsub/#sharded-pubsub) / [SSUBSCRIBE](https://redis.io/docs/latest/commands/ssubscribe/) / [SPUBLISH](https://redis.io/docs/latest/commands/spublish/) — routing theo shard.
- [Redis Pub/Sub with Lettuce](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-lettuce/) — ví dụ lifecycle Java publisher/subscriber.
- [Redis Pub/Sub with Jedis](https://redis.io/docs/latest/develop/use-cases/pub-sub/java-jedis/) — ví dụ Java listener.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — lưu message, consumer groups, ACK và replay.
- [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — tự phát thông báo khi key thay đổi; khác PUBLISH của ứng dụng.
