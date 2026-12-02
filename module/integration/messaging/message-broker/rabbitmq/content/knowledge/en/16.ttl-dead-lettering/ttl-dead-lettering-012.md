# Giới hạn chiều dài queue kết hợp TTL và dead lettering

Trong đợt khuyến mại, dịch vụ gửi thông báo tạo ra 1.000 message/giây nhưng consumer chỉ xử lý 600 message/giây. RabbitMQ có thể giữ phần chênh lệch trong queue để xử lý sau. Tuy nhiên, nếu publisher duy trì tốc độ cao, queue sẽ tăng mãi, dùng thêm bộ nhớ/đĩa và khiến một số thông báo đến quá muộn. Đặt `max-length=1.000` có thể chặn queue phình to, nhưng **message nào bị loại?** Nếu message cũ bị loại thì nó có được chuyển sang DLQ? Nếu message hết TTL trước khi queue đầy, lịch sử lỗi ghi `expired` hay `maxlen`? Và điều gì xảy ra khi một queue đã đầy nhưng publisher có bật confirms?

Đây là bài toán phối hợp **ba cơ chế khác nhau**:

- **Queue length limit**: ràng buộc số lượng message hoặc tổng byte của message còn chờ trong queue.
- **Message TTL**: xác định message được phép chờ bao lâu trước khi hết hạn.
- **Dead lettering**: chuyển message rời queue do expiry, length limit hoặc reject qua một **dead-letter exchange (DLX)** khi có cấu hình thích hợp.

Chúng **không tự bảo đảm end-to-end delivery**, **không thay admission control** và **không thể tự đưa mọi message quá hạn vào một DLQ bền vững** nếu topology đích không an toàn.

Bài thuộc chương **TTL và dead lettering** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ bằng Java/Spring AMQP, hiểu exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Phạm vi ví dụ là **AMQP 0-9-1**; phần nào phụ thuộc queue type/phiên bản đều được ghi rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `max-length`, `max-length-bytes`, **message TTL** và **queue TTL**.
2. So sánh chính xác ba overflow mode: `drop-head`, `reject-publish` và `reject-publish-dlx`.
3. Giải thích **ready vs unacknowledged**, vì sao `max-length=100` không giới hạn toàn bộ số công việc đang tồn tại ở mức 100.
4. Hiểu TTL và length limit có thể kích hoạt dead-lettering với **`x-death.reason=expired`** hoặc **`maxlen`**.
5. Thiết kế exchange/binding/DLQ để tránh mất message do DLX thiếu đích, DLQ đầy, quyền sai hoặc dead-letter cycle.
6. Chọn chính sách khác nhau cho **dữ liệu có thể bỏ** và **lệnh nghiệp vụ bắt buộc giao**.
7. Áp dụng giới hạn bằng **policies/operator policies** và biết khi nào dùng x-arguments cho lab.
8. Viết và chạy ví dụ RabbitMQ Java Client/Spring AMQP có **publisher confirms, consumer manual ACK, kiểm tra `x-death`**.
9. Xây dựng bài kiểm thử overflow, expiry, partial routing, quorum queue và quy trình xử lý quá tải.

## 2. Bức tranh tổng thể: queue đầy, message hết hạn, message bị loại

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E{"Exchange chính"}
    E --> Q[("orders.work.q<br/>max-length + message TTL")]
    Q -->|"deliver"| C["Consumer<br/>manual ACK"]
    C -.->|"ACK sau commit"| Q
    Q -->|"maxlen / expired / rejected"| D{"Dead-letter exchange"}
    D --> F[("orders.failed.q<br/>giám sát + replay")]
    E -.->|"Publisher confirm ACK/NACK"| P
~~~

Trong sơ đồ, các mũi tên ACK/confirm biểu diễn **tín hiệu logic của client–broker**, không phải RPC gửi tới object queue. Publisher confirm và consumer ACK là **hai tầng xác nhận độc lập**.

Một message có thể kết thúc theo nhiều đường:

| Điều kiện | Điều có thể xảy ra | Ý nghĩa |
| --- | --- | --- |
| Còn chỗ, còn TTL | Message nằm ở ready hoặc được giao cho consumer | Đang chờ/xử lý |
| Consumer ACK sau thành công | Broker hoàn tất delivery | **Không** tự chứng minh DB đã commit, trừ khi code ACK sau commit |
| **TTL hết hạn khi còn chờ** | Message bị loại hoặc dead-letter nếu cấu hình DLX hợp lệ | `reason=expired` |
| **Queue đầy, `drop-head`** | Message ở đầu queue bị loại/dead-letter để nhận message mới | `reason=maxlen` nếu dead-letter |
| **Queue đầy, `reject-publish`** | Publish attempt mới có thể bị từ chối, publisher confirm **NACK** | Publisher phải giữ nguồn sự kiện để retry/điều tiết |
| **Queue đầy, `reject-publish-dlx`** | Message publish mới bị từ chối và được dead-letter theo cấu hình **classic queue** | Không áp dụng giống nhau cho quorum queue |
| Consumer reject/nack với `requeue=false` | Message dead-letter nếu DLX khả dụng | `reason=rejected` |

**Khi nhiều điều kiện cùng thỏa, không suy đoán một thứ tự tuyệt đối giữa “expired” và “maxlen”.** Lý do thực tế phụ thuộc thời điểm RabbitMQ xử lý message, loại TTL, trạng thái queue, queue type và scheduling. Muốn kiểm thử từng reason phải **cô lập điều kiện kích hoạt**.

## 3. Queue length limit thực sự đếm những gì?

RabbitMQ có thể đặt hai loại giới hạn, dùng riêng hoặc kết hợp:

- `max-length`: tối đa **N message** theo phạm vi áp dụng.
- `max-length-bytes`: tổng độ dài **message bodies** tính bằng byte. Không phải tổng kích thước của toàn bộ AMQP properties, indexes, objects hoặc bộ nhớ broker.

Ở **classic queue**, length limit tính **ready messages** (còn chờ giao), **không** tính message consumer đã nhận nhưng chưa ACK. Với **quorum queue**, giới hạn còn tính thêm một số trạng thái như **delayed messages** và **dead-lettered messages đang chờ xác nhận chuyển đích qua at-least-once dead lettering**. Consumer `unacknowledged` **không** tính vào length limit theo định nghĩa tài liệu.

| Trạng thái message | Classic max-length | Quorum max-length | Vẫn phải giám sát? |
| --- | --- | --- | --- |
| Ready | **Có** | **Có** | Có |
| Đã deliver, đang **unacknowledged** | Không | Không | **Có** |
| Quorum delayed retry (theo cơ chế hỗ trợ) | Không áp dụng như quorum | Có thể **được tính** | Có |
| Quorum đang chờ at-least-once DLX confirm | Không áp dụng | **Được tính** | Có |
| Đã ACK, đã xóa | Không | Không | Theo business audit |

Ví dụ **classic `max-length=3`** với consumer `prefetch=20`:

~~~text
Consumer giữ 20 message unacked.
Queue còn 3 message ready.

max-length=3 vẫn có thể thỏa,
nhưng tổng công việc chưa hoàn tất là 23 message.
~~~

**Đừng biến `max-length` thành lời hứa “trong hệ thống không bao giờ có hơn N công việc”.** Giới hạn độ dài queue không thay **prefetch, consumer concurrency, worker pool, outbox hoặc lượng công việc đang chạy ở downstream**.

## 4. Dung lượng theo số message khác dung lượng theo byte

Giả sử một queue nhận message có body rất không đều:

| Message | Body size |
| --- | ---: |
| A | 2 KiB |
| B | 2 KiB |
| C | 2 MiB |
| D | 256 KiB |

`max-length=4` cho phép xét bốn message này theo số lượng, nhưng kích thước body cộng lại khoảng **2,26 MiB**. Nếu thay một body bằng 20 MiB, queue vẫn có thể chỉ là bốn message nhưng áp lực bộ nhớ/đĩa thay đổi rất lớn.

Do đó nên đặt **cả số message và byte budget** khi workload có kích thước không đồng đều:

~~~text
max-length       = 1000 message
max-length-bytes = 10485760 bytes (10 MiB message body)
~~~

Khi một giới hạn hiệu lực bị chạm, chính sách `overflow` quyết định cách xử lý theo queue type. **Hai giới hạn này không tương đương với JVM heap limit, RabbitMQ memory alarm hay giới hạn lưu trữ trên volume**.

### Công thức ước lượng ban đầu

Nếu lưu lượng vào `λ_in` và tốc độ ACK xử lý thành công `μ` ổn định, khi `λ_in > μ` trong `T` giây:

\[
B_{\text{tăng}} \approx (\lambda_{\mathrm{in}}-\mu)T
\]

Ví dụ **600 message/giây vào**, **400 message/giây hoàn thành**, kéo dài **60 giây**:

\[
B_{\text{tăng}} \approx 200 \times 60 = 12\,000\;\text{message}
\]

Nếu đặt `max-length=1.000`, không thể kỳ vọng queue hấp thụ cả 12.000 message chênh lệch: broker sẽ **drop/dead-letter hoặc reject** theo chính sách trước khi đợt burst kết thúc. Một hệ thống muốn **không mất tác dụng nghiệp vụ** phải có **admission control, outbox và khả năng scale** tương ứng.

## 5. `drop-head`: chấp nhận message mới, loại message ở đầu

Đây là hành vi overflow mặc định khi có length limit mà không thay bằng chế độ khác: RabbitMQ loại hoặc dead-letter message **ở đầu queue** (message cũ theo cơ chế tương ứng) để nhường chỗ cho message đến sau.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as work.q, max-length=3
    participant DLX as Dead-letter exchange
    P->>Q: Publish M1
    P->>Q: Publish M2
    P->>Q: Publish M3
    P->>Q: Publish M4 (vượt limit)
    Q->>DLX: Dead-letter M1 (reason=maxlen) nếu có DLX
    Note over Q: Ready còn M2, M3, M4
    Q-->>P: Publisher confirm có thể ACK M4
~~~

**Ưu điểm:** giữ các cập nhật mới, bỏ trạng thái cũ có thể đã lỗi thời. Phù hợp với **telemetry/snapshot/best-effort notifications** khi hợp đồng cho phép loại message cũ.

**Rủi ro:** nếu M1 là **lệnh thanh toán**, việc loại M1 nhưng xác nhận M4 đã được broker nhận **không phải độ tin cậy mong muốn**. Publisher confirm ACK của một message mới **không thông báo rằng một message cũ vừa bị drop-head**.

Nếu **không có DLX hợp lệ**, message rời queue có thể **bị loại hẳn**. Nếu có DLX, đó là **một thao tác dead-lettering**: cần kiểm tra queue đích, storage, routing và độ tin cậy chuyển tiếp. `drop-head` không có nghĩa RabbitMQ luôn lưu được bản message cũ ở DLQ.

## 6. `reject-publish`: không nhận thêm, trả tín hiệu để publisher xử lý

Với `overflow=reject-publish`, khi queue chạm giới hạn, broker **từ chối publish mới** tới queue đó thay vì drop-head message cũ.

~~~mermaid
sequenceDiagram
    participant P as Publisher with confirms
    participant B as RabbitMQ
    participant Q as work.q, max-length=3
    P->>B: Publish M1, M2, M3
    B->>Q: Enqueue
    P->>B: Publish M4 khi queue đã đầy
    B-->>P: Publisher confirm NACK cho attempt bị từ chối
    Note over P: Giữ outbox M4 và backoff
~~~

**Đừng nhầm `basic.nack` của publisher confirm với `basicNack` của consumer**. Một cái báo kết quả publish attempt, cái kia quyết định delivery đã nhận có requeue/dead-letter hay không.

Ứng dụng publisher nên:

1. Bật **publisher confirms** và quản lý outstanding attempts có giới hạn.
2. Khi nhận **NACK**, ghi lý do/loại lỗi nếu có tín hiệu, giữ `eventId`/outbox.
3. Khi **timeout/mất connection**, ghi **UNKNOWN** vì broker có thể đã nhận; không khẳng định chắc chắn bị từ chối.
4. Retry có **exponential backoff + jitter**, không tạo retry storm khi queue vẫn đầy.
5. Dùng **idempotent consumer**: ACK thất lạc rồi retry cùng event có thể tạo duplicate.

### Một publish route tới nhiều queue

Một exchange có thể định tuyến **cùng message** tới queue A và B. Nếu **A từ chối** do overflow còn **B nhận được**, publisher vẫn có thể nhận **publisher confirm NACK cho lần publish**. B không nhất thiết bị rollback.

~~~text
                         /--> Queue A: reject-publish (đầy)
Publish E1 --> exchange
                         \--> Queue B: nhận E1

Publisher confirm = NACK (ít nhất một queue từ chối)
Queue B vẫn có thể có E1.
~~~

Vì thế retry E1 sau NACK **có thể tạo bản sao ở B**, dù A chưa nhận. Nếu yêu cầu fan-out đến nhiều consumer groups, cần **sổ trạng thái theo eventId, idempotency ở từng consumer group và đối soát**; một boolean `sent=false` không mô tả đủ kết quả ở tất cả queue.

## 7. `reject-publish-dlx`: từ chối publish mới và dead-letter

Trên **classic queue có hỗ trợ chế độ này**, `reject-publish-dlx` khác `reject-publish` ở chỗ message mới **bị từ chối khi queue đầy** đồng thời được **dead-letter theo DLX**.

| Chế độ | Message cũ tại source | Message mới khi đầy | Publisher confirm | DLX |
| --- | --- | --- | --- | --- |
| `drop-head` | Có thể bị loại từ đầu queue | Có thể được nhận | Message mới có thể được ACK | Message **cũ** có thể dead-letter (`maxlen`) |
| `reject-publish` | Giữ lại | Bị từ chối | NACK khi confirms enabled | Không mặc định chuyển message mới |
| `reject-publish-dlx` (**classic**) | Giữ lại | Bị từ chối và đưa qua DLX | NACK khi confirms enabled | Message **mới** đi DLX nếu cấu hình/đích hỗ trợ |

**Cảnh báo quan trọng:** **quorum queues không hỗ trợ `reject-publish-dlx`** theo tài liệu RabbitMQ hiện hành; quorum queues hỗ trợ **`drop-head` và `reject-publish`**. Không tự viết một cấu hình chung rồi kỳ vọng cả classic lẫn quorum có cùng semantics.

Ngay cả khi message từ chối được chuyển DLX, **đừng coi NACK + DLX là một transaction end-to-end đã hoàn thành**. DLX có thể không route được, target queue đầy hoặc có lỗi node. Nếu publisher cần đảm bảo business event không mất, vẫn cần nguồn sự kiện bền và chính sách xử lý terminal/reconciliation.

## 8. TTL: bảo vệ thời gian lưu, không bảo đảm xử lý đúng hạn

RabbitMQ hỗ trợ **message TTL** theo hai kiểu:

- **Per-queue message TTL**: `x-message-ttl` tại queue declaration hoặc `message-ttl` trong policy, đơn vị **mili giây**.
- **Per-message expiration**: `BasicProperties.expiration` của lần publish, kiểu **chuỗi biểu diễn mili giây**.

Khi cả hai tồn tại, broker dùng **thời hạn hiệu lực chặt hơn** theo semantics TTL. Khi TTL hết hạn trong queue, message bị loại hoặc **dead-letter với `reason=expired`** nếu DLX hợp lệ.

~~~mermaid
flowchart TD
    Q[("work.q<br/>message-ttl = 10000 ms")] --> D{"Message còn ready?"}
    D -->|"Được consumer nhận trước TTL"| C["Consumer xử lý<br/>TTL queue không tự hủy transaction"]
    D -->|"Hết TTL khi chờ"| E["Dead-letter reason=expired<br/>hoặc loại nếu không có DLX"]
    E --> X{"DLX"}
    X --> F[("expired.q")]
~~~

**TTL=10 giây không đồng nghĩa “nghiệp vụ luôn hoàn thành trong 10 giây”.** Một message được giao cho consumer ở giây thứ chín có thể mất 30 giây để xử lý; queue TTL không có trách nhiệm hủy transaction đang chạy. Nếu deadline là yêu cầu thật, consumer phải **kiểm tra mốc deadline trước side effect** và có chính sách xử lý quá hạn.

### Queue TTL là cơ chế khác

`x-expires` / policy `expires` quy định **queue không được sử dụng** bao lâu trước khi queue bị xóa. Khi **toàn bộ queue hết hạn**, các message bên trong **không tự được dead-letter**. Bài này dùng **message TTL**, không dùng queue expiration để làm “expired DLQ”.

## 9. TTL kết hợp length limit: điều gì xảy ra trước?

Giả sử queue `work.q` có:

~~~text
max-length = 3
message-ttl = 10000 ms
overflow = drop-head
DLX = failures.x
~~~

Chỉ khi **không có consumer** và ta publish năm message **nhanh hơn TTL**, mới có thể kiểm chứng riêng đường **maxlen** trước. Nếu chờ hơn TTL giữa các lần publish, message đầu có thể **expired** trước khi queue chạm length limit. Khi đó lịch sử của message phản ánh **expired**, không phải một “maxlen bị thiếu”.

| Thứ tự thí nghiệm | Điều kiện | Kết quả dự kiến trong lab tách biệt |
| --- | --- | --- |
| Gửi M1–M5 nhanh, không consume, chưa hết TTL | Vượt `max-length=3` | M1/M2 có thể dead-letter theo `maxlen` |
| Đợi hơn 10 giây sau batch, vẫn không consume | M3/M4/M5 ở queue quá TTL | Chúng có thể dead-letter theo `expired` |
| Đợi 12 giây rồi mới gửi M4/M5 | M1–M3 có thể expired trước | Không bắt buộc có hai message `maxlen` |
| Consumer nhận hết ngay khi publish | Ready thấp, unacked cao | Không đủ điều kiện kiểm thử drop-head từ ready |
| Không cấu hình DLX | Maxlen/expired làm message rời queue | Không có bằng chứng message được lưu DLQ |

**Không có ưu tiên tuyệt đối “length limit thắng TTL” hoặc ngược lại**. Trên đường đi thực, một message có thể bị dead-letter bởi **điều kiện được broker xử lý trước**. Vì vậy cần log `x-death.reason` và số đếm DLQ theo reason, không tự tính từ `publishedAt`/queue size để gán nguyên nhân.

## 10. Message hết TTL có biến mất đúng thời điểm không?

RabbitMQ **không giao message đã được xác định hết hạn** cho consumer. Tuy nhiên, việc **loại khỏi storage/dead-letter đúng thời điểm** có thể phụ thuộc vào queue type và vị trí của message:

- Với **classic queue**, message có per-message TTL có thể hết hạn **sau** một message chưa hết hạn và chờ cho đến khi có cơ hội được xử lý ở đầu queue hoặc khi một sự kiện policy phù hợp tác động.
- Với **quorum queue**, expired messages cũng có các điểm xử lý theo thứ tự trong queue; phiên bản có priority có thể quét TTL theo từng priority level.
- **TTL applied retroactively** cho queue đang chứa message có thể không làm toàn bộ message hết hạn biến khỏi thống kê ngay lập tức.
- **Requeue** không mặc định cấp một vòng TTL mới như một message mới hoàn toàn; RabbitMQ bảo toàn expiry của message trong các tình huống requeue theo semantics TTL.

Vì vậy `messages_ready` đôi khi có thể tạm bao gồm những message đã hết hạn nhưng chưa được dọn khỏi vị trí hiện tại; đừng dùng một lần đọc số liệu như bằng chứng **TTL không hoạt động** hoặc bảo đảm DLQ tăng chính xác vào mili giây thứ 10.000.

## 11. Dead-lettering: nguyên nhân và lịch sử `x-death`

Trong AMQP 0-9-1, một message được broker dead-letter do các nguyên nhân chính:

| `x-death.reason` | Kích hoạt |
| --- | --- |
| `rejected` | Consumer `basic.reject` hoặc `basic.nack` với `requeue=false` |
| `expired` | Message TTL hết hạn |
| `maxlen` | Queue length/size limit loại message |
| `delivery_limit` | Quorum queue vượt giới hạn delivery failures theo semantics phiên bản |

Header **`x-death`** gồm **array của các AMQP table**, được **nén theo cặp `(queue, reason)`**, không phải nhật ký từng delivery. Với kết hợp TTL và max-length:

~~~json
{
  "x-death": [
    {
      "queue": "lab.drop.q",
      "reason": "expired",
      "count": 1,
      "exchange": "lab.main.x",
      "routing-keys": ["drop"]
    }
  ],
  "x-first-death-queue": "lab.drop.q",
  "x-first-death-reason": "expired",
  "x-last-death-queue": "lab.drop.q",
  "x-last-death-reason": "expired"
}
~~~

Đây là **JSON hóa minh họa**, không phải raw wire format đầy đủ. `x-death` thật có thêm trường như `time`; các giá trị wire là AMQP types, không phải tất cả đều là JSON strings.

### Chú ý khi phân tích nguyên nhân

- `x-death.queue` là **queue nguồn rời đi**, không phải DLQ đích.
- `x-death.reason=expired` và `maxlen` có thể tạo **hai entry riêng** nếu cùng message đã đi qua nhiều queue/vòng.
- `x-death.count` đếm **số lần dead-letter từ cùng queue vì cùng reason**, không phải số lần publish hay consumer callback.
- `redelivered=true` do NACK requeue/consumer crash không tự chứng minh đã có dead-letter.
- `x-first-death-*` lưu lần đầu, `x-last-death-*` lưu lần gần nhất; không thay thế lịch sử nén trong `x-death`.
- Với RabbitMQ 4.0+, **đừng copy client-supplied `x-death` sang lần republish mới** rồi kỳ vọng broker tiếp tục cùng lịch sử.

## 12. Kiểm soát đúng mục tiêu: loss tolerance hay must-deliver?

Chọn chính sách từ **hợp đồng nghiệp vụ**, không từ giá trị mặc định của broker:

| Loại message | Có thể bỏ vì cũ/quá hạn? | Thiết kế tham khảo |
| --- | --- | --- |
| Ảnh chụp telemetry mỗi giây | Có, nếu chỉ cần giá trị mới nhất | `drop-head` + giới hạn byte/số lượng, DLX khi cần audit |
| Báo cáo analytics nền | Có thể trì hoãn nhưng không nhất thiết bỏ | Outbox/`reject-publish`, retry rate limit, queue riêng |
| Email quảng cáo thời điểm có hạn | Có thể expired theo hợp đồng | TTL + DLX/audit, consumer kiểm tra deadline |
| Lệnh tạo hóa đơn/thanh toán | Thường **không được drop âm thầm** | `reject-publish` + outbox + publisher confirms + idempotent consumer |
| Sự kiện pháp lý/audit | Thường cần lưu bền/đối soát | Transactional outbox, replication, retention/DR, audit riêng |

`max-length` và TTL là **guardrails**, không phải cách “đảm bảo không mất dữ liệu” mặc định. Nếu message bắt buộc được xử lý, phải định nghĩa rõ điều gì xảy ra khi broker từ chối publish, DLX lỗi, quá hạn hoặc cluster mất quorum.

## 13. DLX và DLQ phải có topology, quyền và capacity riêng

Để message bị loại tới được DLQ, cần đủ:

1. Queue nguồn có **DLX** (policy `dead-letter-exchange` hoặc queue argument `x-dead-letter-exchange`).
2. Exchange DLX **tồn tại** và định tuyến bằng routing key phù hợp.
3. Queue đích **được khai báo** và có binding chính xác.
4. Quyền của account khai báo queue nguồn đáp ứng cấu hình RabbitMQ: **read** trên source queue và **write** lên DLX, ngoài quyền configure thích hợp.
5. Queue đích còn **khả dụng và chấp nhận lưu**, không mất quorum/đĩa hoặc bị policy overflow từ chối.
6. DLQ có **capacity/TTL/retention/alert** riêng; không tạo vòng dead-letter vô hạn.

~~~mermaid
flowchart LR
    E{"main.x"} -->|"work"| Q[("work.q<br/>length+TTL")]
    Q -->|"maxlen / expired"| DLX{"dead.x"}
    DLX -->|"failed"| F[("failed.q<br/>theo dõi & replay")]
    F -.->|"Operator điều tra"| R["Quy trình xử lý terminal"]
~~~

Nếu DLX không tồn tại hoặc routing không khớp, **không thể suy luận message đã đến DLQ**. Dead-lettering mặc định trong nhiều topology có **at-most-once forwarding**; cần hiểu khả năng mất giữa source và target và cân nhắc quorum at-least-once DLX cho dữ liệu quan trọng.

## 14. Policies, x-arguments và operator policy

RabbitMQ khuyến nghị **policies** để cấu hình các giới hạn vận hành vì có thể điều chỉnh mà không cần tạo lại queue. Những key thông dụng:

| Policy key | X-argument tương ứng | Đơn vị |
| --- | --- | --- |
| `max-length` | `x-max-length` | Message |
| `max-length-bytes` | `x-max-length-bytes` | Byte của body |
| `overflow` | `x-overflow` | `drop-head` / `reject-publish` / `reject-publish-dlx` theo queue type |
| `message-ttl` | `x-message-ttl` | Mili giây |
| `dead-letter-exchange` | `x-dead-letter-exchange` | Tên exchange |
| `dead-letter-routing-key` | `x-dead-letter-routing-key` | Routing key |

### Hai cơ chế không thể thay thế nhau tùy tiện

- **Client x-arguments** được gắn lúc khai báo queue. Khi queue đã tồn tại, khai báo lại với arguments khác có thể gây **`PRECONDITION_FAILED`** và đóng channel.
- **User policy** có thể cập nhật runtime; nếu cả policy và queue args chỉ ra DLX, **queue args ưu tiên**. Với **max-length/bytes** cùng đặt từ policy và queue arguments, **giới hạn nhỏ hơn** được áp dụng theo tài liệu RabbitMQ.
- **Operator policy** có thể đặt trần quản trị, hạn chế ứng dụng tự vượt giới hạn; xác minh giá trị **effective** bằng UI/API/CLI.
- Policy **không biến chuyển đổi queue type hoặc tên queue đang dùng thành thao tác miễn rủi ro**. Backup/migration/replay cần được thiết kế riêng.

Một ví dụ policy trên **vhost lab riêng**:

~~~bash
# Cú pháp ví dụ dành cho shell kiểu Bash; PowerShell/cmd cần quoting riêng.
rabbitmqctl set_policy -p limits-lab work-bounds '^lab\.policy\.work\.q$' '{"max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish","message-ttl":30000,"dead-letter-exchange":"lab.dead.x","dead-letter-routing-key":"dead"}' --apply-to queues
~~~

Không chạy ví dụ này trên queue production. **Nếu source queue đã khai báo cùng key bằng x-arguments**, policy có thể không thay thế được từng giá trị theo cách bạn mong muốn; kiểm tra hiệu lực thật sau khi áp dụng.

## 15. Java Client: dựng topology lab để so sánh hai overflow mode

Phần thực hành dùng **Java 11+** và thư viện **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Cần broker `localhost:5672`, vhost `limits-lab` đã tồn tại và các biến môi trường `RABBITMQ_USER`, `RABBITMQ_PASSWORD`. Tài khoản lab có quyền khai báo exchange/queue, publish và consume; đừng dùng vhost production.

Ta tạo **hai queue nguồn khác nhau** để tránh kết quả chồng lấn:

| Queue | Cấu hình | Mục đích |
| --- | --- | --- |
| `lab.limit.drop.q` | Classic, durable, `max-length=3`, `message-ttl=12000ms`, `drop-head`, DLX | Quan sát `maxlen` trước và `expired` sau |
| `lab.limit.reject.q` | Classic, durable, `max-length=3`, `reject-publish` | Quan sát publisher confirm NACK |
| `lab.limit.dead.q` | Classic, durable, không TTL trong lab | Lưu message dead-letter để inspection |
| `lab.limit.main.x` | Direct exchange | Route publish theo `drop` và `reject` |
| `lab.limit.dead.x` | Direct exchange | Nhận dead-letter từ `drop.q` qua routing key `dead` |

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"lab.limit.main.x"}
    E -->|"drop"| Q1[("lab.limit.drop.q<br/>maxlen=3 TTL=12s")]
    E -->|"reject"| Q2[("lab.limit.reject.q<br/>maxlen=3 reject-publish")]
    Q1 -->|"maxlen / expired"| DX{"lab.limit.dead.x"}
    DX -->|"dead"| D[("lab.limit.dead.q")]
    Q2 -.->|"publisher confirm NACK khi đầy"| P
~~~

### Lớp `LimitTtlLabTopology.java`

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class LimitTtlLabTopology {
    static final String MAIN = "lab.limit.main.x";
    static final String DEAD = "lab.limit.dead.x";
    static final String DROP_Q = "lab.limit.drop.q";
    static final String REJECT_Q = "lab.limit.reject.q";
    static final String DEAD_Q = "lab.limit.dead.q";

    private LimitTtlLabTopology() {}

    static void declare(Channel ch) throws IOException {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DEAD, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
            DROP_Q, true, false, false,
            Map.of(
                "x-max-length", 3,
                "x-message-ttl", 12_000,
                "x-overflow", "drop-head",
                "x-dead-letter-exchange", DEAD,
                "x-dead-letter-routing-key", "dead"));

        ch.queueDeclare(
            REJECT_Q, true, false, false,
            Map.of(
                "x-max-length", 3,
                "x-overflow", "reject-publish"));

        ch.queueDeclare(DEAD_Q, true, false, false, null);
        ch.queueBind(DROP_Q, MAIN, "drop");
        ch.queueBind(REJECT_Q, MAIN, "reject");
        ch.queueBind(DEAD_Q, DEAD, "dead");
    }
}
~~~

Đây là **lab tự chứa** nên dùng x-arguments. Sau khi queue được khai báo, đừng chạy một phiên bản ứng dụng khác khai báo lại cùng tên với argument khác: RabbitMQ có thể báo **`PRECONDITION_FAILED`**. Trong production, hãy ưu tiên policy và migration có kế hoạch.

**Trước mỗi lượt lab, bảo đảm ba queue đã trống** bằng cách tạo vhost/queue test mới hoặc xử lý hết message của lần trước. Không tự xóa/purge queue có dữ liệu thật.

## 16. Java Client: publisher có confirms cho cả `drop` và `reject`

Ví dụ sau publish **năm message với messageId khác nhau**, chờ confirm **cho từng attempt** để quan sát chính xác kết quả của lần gửi.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class LimitTtlPublisherDemo {
    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "drop" : args[0];
        if (!mode.equals("drop") && !mode.equals("reject")) {
            throw new IllegalArgumentException(
                "Usage: LimitTtlPublisherDemo drop|reject");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("limits-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            LimitTtlLabTopology.declare(ch);
            AtomicInteger returned = new AtomicInteger();
            ch.addReturnListener(message -> {
                returned.incrementAndGet();
                System.err.printf(
                    "RETURN key=%s id=%s reason=%s%n",
                    message.getRoutingKey(),
                    message.getProperties().getMessageId(),
                    message.getReplyText());
            });
            ch.confirmSelect();

            String runId = UUID.randomUUID().toString();
            for (int i = 1; i <= 5; i++) {
                String eventId = runId + "-M" + i;
                var props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2) // persistent
                    .contentType("text/plain")
                    .build();

                ch.basicPublish(
                    LimitTtlLabTopology.MAIN,
                    mode,
                    true, // mandatory để nhận return nếu unroutable
                    props,
                    eventId.getBytes(StandardCharsets.UTF_8));

                boolean ack = ch.waitForConfirms(5_000L);
                System.out.printf(
                    "PUBLISH %s mode=%s confirm=%s%n",
                    eventId, mode, ack ? "ACK" : "NACK");
            }

            System.out.println("Publisher returns=" + returned.get());
        }
    }
}
~~~

### Kỳ vọng khi queue ban đầu trống, chưa có consumer

| Mode | M1 | M2 | M3 | M4 | M5 |
| --- | --- | --- | --- | --- | --- |
| `drop` | Ban đầu ACK; về sau có thể **dead-letter maxlen** | Ban đầu ACK; có thể maxlen | ACK, ở lại ready tới TTL | ACK, ở lại ready tới TTL | ACK, ở lại ready tới TTL |
| `reject` | ACK | ACK | ACK | **NACK** do đầy | **NACK** do đầy |

Các kết quả trên là **kỳ vọng của lab cô lập**: TTL của drop queue đủ dài để năm lần publish được thực hiện trước expiry, không có consumer cạnh tranh, queue không bị policy/limits khác thay đổi. Nếu broker/connection timeout, gọi `waitForConfirms` có thể ném exception và **trạng thái kết quả là chưa chắc chắn**; không được coi tất cả exception đều là một `NACK`.

**Hạn chế:** chờ confirm cho **mỗi message** phù hợp lab nhưng thường kém throughput khi production publish khối lượng lớn. Ở production dùng async confirms hoặc bounded batch/window, outbox để retry và idempotency ở consumer.

## 17. Java Client: inspector đọc nguyên nhân dead-letter từ DLQ

Ứng dụng inspector nhận message từ **`lab.limit.dead.q`** sau khi xảy ra `maxlen`/`expired` và duyệt mảng `x-death` an toàn. Trong AMQP field tables, giá trị có thể là `LongString`, `Long`, `Date`, `List`; đừng ép mọi trường thành `String`.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.List;
import java.util.Map;

public final class LimitTtlDeadLetterInspector {
    private static void printHistory(AMQP.BasicProperties props) {
        Map<String, Object> headers = props.getHeaders();
        if (headers == null) {
            System.out.println("No headers");
            return;
        }
        System.out.printf(
            "first=%s/%s last=%s/%s%n",
            headers.get("x-first-death-queue"),
            headers.get("x-first-death-reason"),
            headers.get("x-last-death-queue"),
            headers.get("x-last-death-reason"));

        Object history = headers.get("x-death");
        if (!(history instanceof List<?>)) {
            System.out.println("No x-death");
            return;
        }
        for (Object item : (List<?>) history) {
            if (!(item instanceof Map<?, ?>)) {
                continue;
            }
            Map<?, ?> entry = (Map<?, ?>) item;
            System.out.printf(
                "queue=%s reason=%s count=%s time=%s"
                + " exchange=%s routing-keys=%s%n",
                entry.get("queue"),
                entry.get("reason"),
                entry.get("count"),
                entry.get("time"),
                entry.get("exchange"),
                entry.get("routing-keys"));
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("limits-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            int inspected = 0;
            while (inspected < 10) { // Giới hạn của lab.
                GetResponse response = ch.basicGet(
                    LimitTtlLabTopology.DEAD_Q, false);
                if (response == null) {
                    break;
                }
                inspected++;
                System.out.println(
                    "DLQ messageId="
                    + response.getProps().getMessageId());
                printHistory(response.getProps());

                // Lab chủ động xóa message SAU KHI inspect.
                // Không dùng ACK như thế để tự động xóa production DLQ.
                ch.basicAck(
                    response.getEnvelope().getDeliveryTag(), false);
            }
            System.out.println("Inspected=" + inspected);
        }
    }
}
~~~

**Chạy inspector sau khi message đã vào DLQ**, không chạy consumer khác trên source queue trước khi thử length/TTL. Inspector là **thao tác consume có ACK**, nên **sẽ lấy message ra khỏi DLQ**. Nếu cần kiểm tra mà vẫn giữ dữ liệu điều tra, dùng queue lab snapshot riêng hoặc tool/process có quy trình replay/audit; đừng tự ACK hết message DLQ production.

## 18. Lab A — `drop-head` rồi `expired` trong cùng queue

### Thiết lập

1. Dùng **queue test trống**, đảm bảo không có source consumer.
2. Chạy `LimitTtlPublisherDemo drop` để gửi M1–M5 nhanh, tất cả trước TTL 12 giây.
3. Ngay sau đó kiểm tra queue length và dead queue.
4. Sau **hơn 12 giây**, kiểm tra lại DLQ, rồi chạy inspector.

~~~text
# Terminal publisher, đã biên dịch với RabbitMQ Java Client.
java LimitTtlPublisherDemo drop

# Sau khi chờ TTL, đọc DLQ đã tạo từ topology lab:
java LimitTtlDeadLetterInspector
~~~

~~~bash
rabbitmqctl list_queues -p limits-lab name messages_ready messages_unacknowledged consumers
~~~

### Dự kiến trước TTL

| Message | Diễn biến ở source `lab.limit.drop.q` | Lý do nếu dead-letter |
| --- | --- | --- |
| M1 | Bị thay thế bởi M4 khi queue vượt 3 | `maxlen` |
| M2 | Bị thay thế bởi M5 khi queue vượt 3 | `maxlen` |
| M3 | Còn ready | Chưa dead-letter |
| M4 | Còn ready | Chưa dead-letter |
| M5 | Còn ready | Chưa dead-letter |

### Dự kiến sau TTL

| Message | Điều có thể thấy ở `lab.limit.dead.q` | `x-death.reason` |
| --- | --- | --- |
| M1, M2 | Đã vào DLQ từ đợt overflow | `maxlen` |
| M3, M4, M5 | Đã hết queue TTL và được DLX chuyển | `expired` |

Nếu topology, delivery timing và DLX đều hợp lệ, inspector có thể đọc **5 message**, trong đó **2 maxlen** và **3 expired**. Kết quả **không phải số liệu đã chạy ở đây**; trên môi trường thực hãy ghi quan sát, không cố ép assertion nếu có thay đổi timing, policy hoặc queue đang có message cũ.

**Điểm học:** cùng một queue có thể tạo **hai lý do dead-letter khác nhau**. `max-length` không cản message còn lại tiếp tục hết TTL; TTL cũng không thay thế length limit trong lúc burst chưa tới expiry.

## 19. Lab B — `reject-publish` và trách nhiệm của publisher

Lặp trên queue thứ hai, bắt đầu trống:

~~~text
java LimitTtlPublisherDemo reject
~~~

### Kỳ vọng

- Publisher lần lượt nhận ACK cho các attempt đầu vào khi queue còn chỗ.
- Khi số ready đã đạt **3**, các attempt tiếp theo có thể được **confirm NACK**.
- `lab.limit.reject.q` giữ M1–M3; M4–M5 **không tự được đưa vào `lab.limit.dead.q`** chỉ vì source queue có `reject-publish`.
- Nếu publisher bỏ M4/M5 khi NACK, pipeline có thể **mất sự kiện nghiệp vụ**.

### Nâng bài lab lên ứng dụng đáng tin cậy

~~~text
DB transaction: insert order + outbox(E4)

Outbox relay:
  publish E4 with confirms
  NACK capacity exceeded:
      state=RETRYABLE
      nextAttemptAt=now + backoffWithJitter
      eventId giữ nguyên
  ACK:
      state=BROKER_CONFIRMED
  TIMEOUT:
      state=UNKNOWN, không tự kết luận thất bại

Consumer:
  processOnce(eventId) trong DB transaction
  ACK delivery sau commit
~~~

`BROKER_CONFIRMED` không chứng minh consumer đã commit; **mất confirm rồi retry** có thể tạo duplicate ở những queue từng nhận E4. Ghi nhận tình trạng bất định và giữ idempotency.

### Khi nào dùng `reject-publish`?

Với **orders, billing, inventory** hoặc các sự kiện “must deliver”, thường nên từ chối và truyền backpressure về producer hơn là âm thầm `drop-head`. Nhưng ngay cả `reject-publish` **không thay được outbox, publisher confirms, giới hạn retry và monitoring**.

## 20. Lab C — Byte limit và tác động của body size

Một queue chỉ có ba message body có thể chiếm vài kilobyte hoặc hàng chục megabyte. Hãy tạo **một queue lab khác** (không sửa queue đang chứa data) với:

~~~java
channel.queueDeclare(
    "lab.limit.bytes.q", true, false, false,
    java.util.Map.of(
        "x-max-length-bytes", 1024,
        "x-overflow", "drop-head",
        "x-dead-letter-exchange", "lab.limit.dead.x",
        "x-dead-letter-routing-key", "dead"));
~~~

Sau khi tạo binding từ `lab.limit.main.x` sang queue byte-limit với key `bytes`, publish các message body kích thước cố định **600 byte**, cùng với `messageId` và publisher confirm. Vì tổng body của hai message sẽ vượt 1.024 byte, broker cần áp dụng overflow theo semantics queue. So sánh với ba message body **100 byte**.

**Không tự kết luận mọi cấu hình byte limit luôn lưu đúng một message**: một message riêng có thể lớn hơn limit, và queue type/phiên bản/overflow/publish batching có thể cho kết quả khác. Ghi số thực, đặc biệt khi dùng quorum queue, và kiểm tra `message_bytes_ready` bên cạnh `messages_ready`.

### Đo đúng byte

~~~bash
rabbitmqctl list_queues -p limits-lab name messages_ready message_bytes_ready messages_unacknowledged
~~~

`max-length-bytes` xét **độ dài body**, không bao gồm tất cả metadata/overhead. Vì vậy nếu body 1.024 byte, RAM/đĩa thật của broker vẫn có thể lớn hơn 1.024 byte.

## 21. Spring AMQP: cấu hình confirm, returns và giới hạn listener

Với Spring Boot 3 / Spring AMQP 3.x (Java 17+), có thể dùng **`RabbitTemplate`** để phát message với **correlated publisher confirms** và **`@RabbitListener`** để xử lý message từ queue nguồn.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: limits-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
~~~

| Cấu hình | Mục đích |
| --- | --- |
| `publisher-confirm-type: correlated` | Gắn kết quả ACK/NACK với publish attempt qua `CorrelationData` |
| `publisher-returns: true` + `mandatory: true` | Phát hiện exchange không route được đến queue cuối trong trường hợp được hỗ trợ |
| `acknowledge-mode: auto` | **Spring container** ACK sau khi listener hoàn tất thành công theo cấu hình |
| `prefetch: 5` | Giới hạn delivery chưa ACK được cấp trước, giảm in-flight tại consumer |
| `concurrency/max-concurrency` | Giới hạn số consumer do container quản lý |

**Spring `AUTO` khác AMQP `autoAck=true`**: Spring AUTO thông thường gửi ACK khi listener thành công; AMQP autoAck của Java Client không chờ ACK do ứng dụng gửi sau xử lý. Đừng cấu hình manual ACK trong một listener rồi để container cũng tự ACK cùng delivery.

### Spring publisher có kết quả confirm

Ví dụ gửi vào queue `lab.limit.reject.q` đã được khai báo bởi Java topology. Đoạn này chỉ là **một publish attempt**, không phải outbox relay hoàn chỉnh:

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedSpringPublisher {
    private final RabbitTemplate template;

    public BoundedSpringPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "lab.limit.main.x", "reject", payload,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            },
            attempt);

        // Future timeout = UNKNOWN, không có nghĩa broker đã từ chối.
        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK, reason=" + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: "
                + attempt.getReturned().getReplyText());
        }
        // Chỉ chứng minh broker đã confirm attempt; chưa
        // chứng minh consumer đã commit nghiệp vụ.
    }
}
~~~

### Spring consumer: commit trước khi container ACK

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CapacityWorkListener {
    private final IdempotentWorkService service;

    public CapacityWorkListener(IdempotentWorkService service) {
        this.service = service;
    }

    @RabbitListener(queues = "lab.limit.reject.q")
    public void receive(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        // Giả định service có transaction DB + unique eventId.
        // Nếu xử lý lỗi, phải có exception/retry policy rõ ràng.
        service.applyOnce(eventId, body);
        // Spring AUTO ACK sau khi method thành công.
        // Service phải COMMIT trước khi trả về.
    }
}
~~~

`IdempotentWorkService` là **service nghiệp vụ giả định cần triển khai riêng**; ví dụ minh họa vị trí commit và ACK. Spring exception handling, retry/delayed retry, DLX và các lựa chọn ACK cần được cấu hình theo hệ thống thực, không mặc định mọi exception đều quay về queue với độ trễ phù hợp.

## 22. Spring AMQP: xem `x-death` ở DLQ một cách có chủ đích

Nếu chỉ muốn in lý do message bị dead-letter trong môi trường lab, Spring `MessageProperties` hỗ trợ đọc `x-death`:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("dlq-inspector-lab") // KHÔNG tự bật ở production.
public class SpringDeadLetterInspector {
    @RabbitListener(queues = "lab.limit.dead.q")
    public void inspect(Message message) {
        var props = message.getMessageProperties();
        List<Map<String, ?>> deaths = props.getXDeathHeader();

        System.out.println("id=" + props.getMessageId());
        if (deaths != null) {
            for (Map<String, ?> death : deaths) {
                System.out.printf(
                    "source=%s reason=%s count=%s time=%s%n",
                    death.get("queue"),
                    death.get("reason"),
                    death.get("count"),
                    death.get("time"));
            }
        }
        // Container AUTO ACK khi phương thức return thành công.
        // Dòng này sẽ làm message RỜI DLQ trong lab.
    }
}
~~~

**Đừng bật listener này không điều kiện trong production**: nó sẽ **tiêu thụ/ACK message DLQ** sau khi in log, có thể xóa bằng chứng cần điều tra. Khi cần duyệt DLQ thật, thiết kế **parking workflow + audit + phân quyền replay**.

## 23. Lab D — per-message expiration và `original-expiration`

Thay vì queue-level `x-message-ttl`, publisher có thể đặt **per-message TTL**:

~~~java
var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .messageId("event-ttl-demo")
    .deliveryMode(2)
    .expiration("3000")
    .build();
channel.basicPublish(
    "lab.limit.main.x", "drop", true,
    props,
    "ttl-demo".getBytes(java.nio.charset.StandardCharsets.UTF_8));
~~~

Trong queue `lab.limit.drop.q` có **queue TTL 12.000 ms**, message này có property **expiration 3.000 ms**, nên **thời hạn hiệu lực chặt hơn** được dùng. Nếu message **chưa được consumer nhận** và chưa bị `maxlen` loại, dự kiến nó sẽ dead-letter với:

~~~text
x-death[queue=lab.limit.drop.q, reason=expired]
original-expiration=3000  (khi property này đã được đặt)
~~~

RabbitMQ có thể **loại bỏ `expiration` gốc khi dead-letter**, tránh message vừa vào DLQ đã hết hạn ngay do mang TTL cũ. Giá trị `original-expiration` giúp quan sát property TTL ban đầu, **không phải queue policy TTL**.

**Cần cô lập điều kiện:** test per-message TTL với **queue trống** và không publish thêm đủ nhiều để chạm `max-length`; nếu không, message có thể bị loại bởi `maxlen` trước khi hết TTL.

### So sánh với `x-expires`

Khai báo một queue lab không dùng với `x-expires=3000` khiến **queue** có thể bị xóa khi không được sử dụng đủ lâu; **message trong queue bị xóa theo queue, không được dead-letter hàng loạt**. Không dùng queue TTL làm retry timer hay audit path thay thế message TTL.

## 24. Lab E — fan-out một message, một queue nhận và một queue từ chối

Để kiểm chứng **partial routing khi `reject-publish`**, tạo một **fanout exchange riêng** và hai queue:

~~~java
channel.exchangeDeclare(
    "lab.partial.fanout.x",
    com.rabbitmq.client.BuiltinExchangeType.FANOUT, true);

channel.queueDeclare(
    "lab.partial.full.q", true, false, false,
    java.util.Map.of(
        "x-max-length", 1,
        "x-overflow", "reject-publish"));

channel.queueDeclare(
    "lab.partial.ok.q", true, false, false, null);

channel.queueBind(
    "lab.partial.full.q", "lab.partial.fanout.x", "");
channel.queueBind(
    "lab.partial.ok.q", "lab.partial.fanout.x", "");
~~~

### Trình tự kiểm thử

1. Đảm bảo hai queue test trống, không có consumer.
2. Publish **M0 chỉ vào `lab.partial.full.q`** qua **default exchange** dùng queue name làm routing key; đợi confirm ACK. Lúc này full queue đạt giới hạn 1.
3. Publish **E1** tới `lab.partial.fanout.x` với publisher confirms.
4. Quan sát: full queue có thể **reject** E1; ok queue vẫn có thể **nhận** E1.
5. Publisher có thể nhận **confirm NACK** cho E1 vì ít nhất một queue từ chối.
6. Kiểm tra `messageId` của ok queue và logic idempotency, thử retry **cùng eventId** trong lab khác để thấy nguy cơ duplicate.

~~~mermaid
flowchart TB
    P["Publisher E1"] --> F{"Fanout exchange"}
    F --> A[("full.q<br/>maxlen=1 reject-publish")]
    F --> B[("ok.q<br/>còn chỗ")]
    A --> N["E1 bị từ chối"]
    B --> Y["E1 có thể được lưu"]
    N -.->|"Publisher confirm NACK"| P
~~~

**Không kết luận “NACK nghĩa là E1 chưa tồn tại ở bất kỳ queue nào”**. Đây là một lý do cần idempotent consumers độc lập theo consumer group khi fan-out events.

## 25. Quorum queue: length limit và dead lettering có thêm trạng thái

Quorum queue là queue có replication/consensus, phù hợp các luồng cần chịu lỗi node. Nhưng nó **không có semantics overflow hoàn toàn giống classic queue**:

| Đặc điểm | Classic queue | Quorum queue |
| --- | --- | --- |
| `max-length`/`max-length-bytes` | Hỗ trợ | Hỗ trợ |
| `drop-head` | Hỗ trợ | Hỗ trợ |
| `reject-publish` | Hỗ trợ | Hỗ trợ |
| `reject-publish-dlx` | **Có** với classic phù hợp | **Không hỗ trợ** |
| Consumer `unacknowledged` | Không tính length | Không tính length |
| Delayed messages / pending at-least-once DLX | Không cùng cấu trúc quorum | **Có thể tính vào length limit** |
| Strict hard limit khi publish concurrent | Phụ thuộc cơ chế và tình huống | Có thể **overshoot** limit do in-flight/publisher channel notification |
| At-least-once dead-lettering | Không cùng cơ chế quorum source | Có, khi điều kiện/policy phù hợp |

### Quorum queue đạt ngưỡng không nhất thiết có đúng N bản ghi tại mọi thời điểm

Khi quorum queue có `reject-publish`, broker cần thông báo tới các publishing channel, trong lúc đó có thể đã có message đang **in flight**. Vì vậy hạn mức có thể bị **vượt một lượng nhất định** trước khi việc từ chối có hiệu lực. Đừng dùng `max-length` quorum như **một bộ đếm giao dịch chính xác tuyệt đối** cho quota khách hàng.

### At-least-once dead lettering từ source quorum

Với một **source quorum queue** được cấu hình phù hợp, RabbitMQ có thể giữ dead-lettered messages tại source cho đến khi **publisher confirms nội bộ từ target** hoàn tất. Các điều kiện quan trọng bao gồm:

1. `dead-letter-strategy=at-least-once`.
2. `overflow=reject-publish` (không dùng `drop-head`).
3. Có `dead-letter-exchange` hợp lệ; target queue và routing hoạt động.
4. Các điều kiện feature flag/phiên bản cần thiết, chẳng hạn `stream_queue` khi chưa được bật theo tài liệu phiên bản.
5. Có memory/disk headroom, theo dõi **internal dead-letter consumer** và queue đích.

Ví dụ policy minh họa cho **source quorum** trên vhost lab, **không chạy trên production**:

~~~bash
rabbitmqctl set_policy -p limits-lab qq-dead-letter '^lab\.qq\.source$' '{"max-length":1000,"overflow":"reject-publish","dead-letter-exchange":"lab.qq.dead.x","dead-letter-routing-key":"failed","dead-letter-strategy":"at-least-once"}' --apply-to queues
~~~

Phải tạo `lab.qq.source` **quorum queue thực sự** (ví dụ khai báo với `x-queue-type=quorum`) và target topology tương ứng **trước khi kiểm thử**. `dead-letter-strategy` không tự chuyển classic thành quorum; chuyển queue type cần migration.

### Một hệ quả vận hành quan trọng

Khi target DLQ không sẵn sàng, những message đang chờ **at-least-once dead-letter confirmation** vẫn có thể chiếm capacity của source quorum queue. Source queue có thể tiếp tục từ chối publish mới theo `reject-publish` **ngay cả khi `messages_ready` trông rất thấp**. Cần theo dõi pending DLX và health của target queue, không chỉ số ready.

**At-least-once DLX không đồng nghĩa “không bao giờ có duplicate”**: nếu kết quả chuyển đã diễn ra nhưng xác nhận bị mất, hệ thống vẫn có thể gửi lại. Consumer/repair tool xử lý DLQ cần idempotency và audit.

## 26. DLQ cũng cần chính sách dung lượng, tránh vòng đẩy lỗi

Một DLQ **không có giới hạn** có thể tích lũy vô thời hạn khi source queue liên tục drop-head, TTL expire hoặc consumer reject. Nhưng đặt `max-length=100` + `drop-head` ngay trên **DLQ chứa bằng chứng quan trọng** lại có thể âm thầm xóa những sự kiện cần điều tra.

### Mẫu thiết kế theo mức độ dữ liệu

| Dữ liệu | Source queue | Target queue | Hợp đồng khi target đầy |
| --- | --- | --- | --- |
| Telemetry best-effort | `drop-head` + TTL ngắn | DLQ có retention ngắn hoặc không cần DLQ | Cho phép mất theo SLO |
| Notification có thể quá hạn | TTL + DLX | Parking queue bounded, audit summary | Ghi trạng thái expired, không cần gửi muộn |
| Lệnh nghiệp vụ phải thực thi | `reject-publish` + outbox | Durable/quorum DLQ hoặc error store bền | Backpressure, operator điều tra, không silent drop |
| Quorum source cần chuyển lỗi an toàn | `reject-publish` + at-least-once DLX | Target sẵn sàng + monitoring | Có thể block source khi target lỗi; cần runbook |

Nếu DLQ cũng khai báo DLX quay lại source một cách vô điều kiện, bạn có nguy cơ tạo **dead-letter cycle** hoặc retry storm. RabbitMQ có cơ chế phát hiện một số cycle không có consumer rejection, nhưng **không thay retry budget nghiệp vụ**. Chọn terminal parking queue, DLX có route kiểm chứng và workflow replay **có kiểm soát**.

## 27. Thiết kế theo SLO: giới hạn số lượng không bằng giới hạn thời gian chờ

Giả sử consumer có thể hoàn tất `250 message/giây` và queue ready có `2.500 message`. Ước lượng rất đơn giản cho thời gian **đến lượt** một message mới trong FIFO là:

\[
W_{\mathrm{wait}}\approx\frac{B_{\mathrm{ready}}}{\mu}
=\frac{2500}{250}=10\;\text{giây}
\]

Đó **không phải p95/p99 latency bảo đảm**: thực tế có message xử lý không đều, prefetch, nhiều consumer, ưu tiên, retry, database và network latency. Nếu SLA yêu cầu **hoàn tất trong 5 giây**, đặt `message-ttl=5000` chưa đủ, vì message được consumer nhận trước TTL có thể hoàn tất muộn.

### Ba ngân sách cần tách

| Ngân sách | Mục đích | Cách kiểm soát |
| --- | --- | --- |
| **Queue capacity budget** | Không vượt số lượng/byte đã chọn | `max-length`/`max-length-bytes`, monitoring |
| **Queue retention budget** | Không giữ message quá lâu khi còn chờ | Message TTL + DLX |
| **Business completion deadline** | Không thực hiện hoặc xác nhận nghiệp vụ sau hạn không cho phép | Timestamp/deadline đáng tin + logic consumer + SLA |

Một pipeline quan trọng thường còn cần **retry budget** và **outbox retention budget**. Khi source broker từ chối publish, công việc **chưa biến mất khỏi outbox**; tuổi event vẫn tăng trong outbox trước khi vào queue. Vì vậy đo **end-to-end age** từ lúc tạo sự kiện, không chỉ thời gian message ở queue hiện tại.

### Khi nào cần admission control?

Nếu tốc độ vào `λ_in` lớn hơn thông lượng hoàn tất `μ` trong thời gian `T`:

\[
\Delta B\approx(\lambda_{\mathrm{in}}-\mu)\,T
\]

Với `λ_in=500 msg/s`, `μ=350 msg/s` và `T=40s`, backlog tăng lý thuyết khoảng **6.000 message**. Nếu queue chỉ cho giữ 1.000 message, phải **chọn cách xử lý phần không thể hấp thụ** trước khi tình huống xảy ra: throttle/reject với trạng thái rõ, lưu outbox bền, scale có kiểm soát, tách nhóm ưu tiên hoặc chấp nhận mất dữ liệu best-effort.

**Không có bộ ba thần kỳ “max-length nhỏ + TTL ngắn + DLX” vừa nhận vô hạn, vừa không mất thông điệp, vừa xử lý mọi việc đúng hạn** khi năng lực thực tế không đáp ứng.

## 28. Thứ tự xử lý và các hiệu ứng phụ không thể bỏ qua

Queue FIFO cũng có thể xuất hiện khác biệt giữa **publish order**, **dispatch order** và **business completion order** khi:

- Một số message **expired** trong lúc chờ, tạo lỗ hổng trong chuỗi.
- `drop-head` loại message đầu để nhường chỗ.
- `reject-publish` từ chối message mới, nhưng các message khác vẫn vào queue.
- Consumer dùng prefetch lớn, xử lý song song rồi ACK khác thứ tự.
- NACK requeue hoặc consumer crash khiến broker giao lại.
- DLX chuyển qua exchange/routing mới; DLQ replay có thể làm thay đổi thứ tự.

Ví dụ event:

~~~text
Order #101:
  CREATED  -> PAYMENT_AUTHORIZED -> SHIPPED

Nếu CREATED bị drop-head/expired nhưng SHIPPED vẫn được xử lý,
projection chỉ dựa vào arrival order có thể sai.
~~~

Đối với chuỗi sự kiện nghiệp vụ cần nhất quán:

1. Dùng `aggregateId` và `version/sequence`, consumer kiểm tra version trước khi cập nhật.
2. Tách queue/workload theo SLO và failure policy; đừng để message khẩn bị mất vì snapshot ít quan trọng.
3. Áp dụng **consumer idempotency** theo `eventId` (khóa unique + transaction).
4. Có reconciliation/compensation nếu event bị loại hoặc đến muộn.
5. Không dùng `x-death.count` làm sequence business event.

Queue length/TTL giúp **kiểm soát dung lượng/lifecycle**, không thay các bất biến nghiệp vụ.

## 29. Giám sát: phải nhìn source queue, DLQ và publisher cùng lúc

| Chỉ số / sự kiện | Câu hỏi cần trả lời |
| --- | --- |
| `messages_ready` của source | Bao nhiêu message còn chờ giao? |
| `message_bytes_ready` | Dữ liệu body ready gần max-length-bytes chưa? |
| `messages_unacknowledged` | Bao nhiêu message consumer đang giữ ngoài ready quota? |
| Publish attempts, publisher confirm ACK/NACK/UNKNOWN | Broker đang từ chối hay connection có sự cố? |
| `basic.return` khi `mandatory=true` | Message không có queue đích do binding/routing sai? |
| Dead-letter events theo `queue/reason` | Bao nhiêu message `expired`/`maxlen`/`rejected`? |
| DLQ `ready`/`unacked` và oldest age | Message lỗi có đang tích tụ hoặc bị consumer khác giữ? |
| Queue TTL và message expiration age | Có message trễ dọn vì nằm sau các message chưa hết hạn? |
| ACK throughput, consumer processing p95/p99 | Downstream có đang chậm hơn lưu lượng vào? |
| Disk/memory alarms, broker flow control | RabbitMQ đang thiếu tài nguyên không? |
| Quorum leader/membership/majority health | Source/target queue còn khả dụng không? |
| Pending at-least-once DLX ở quorum | Source có bị đầy do target DLQ không chấp nhận? |
| Outbox PENDING/RETRYABLE/UNKNOWN/EXHAUSTED | Có event chưa được broker nhận trách nhiệm? |

### Đừng suy luận sai từ một phép đo

| Điều thấy | Kết luận **không được tự suy ra** |
| --- | --- |
| Ready giảm | Mọi message đã được xử lý thành công |
| DLQ có message | Source từng đảm bảo đã lưu nó ở target bền vững trong mọi trường hợp |
| Publisher confirm ACK | Không có message cũ nào vừa bị drop-head |
| Publisher confirm NACK | Event chưa vào bất kỳ queue nào |
| `x-death.reason=expired` | Consumer đã timeout hoặc nghiệp vụ hết deadline |
| `messages_ready=0` | Quorum source không còn pending at-least-once dead letters |
| `max-length=100` | Trong toàn bộ hệ thống có tối đa 100 task |

### Log có cấu trúc

~~~json
{
  "service": "notification-worker",
  "eventId": "evt-523",
  "sourceQueue": "lab.limit.drop.q",
  "deadLetterReason": "maxlen",
  "firstDeathQueue": "lab.limit.drop.q",
  "lastDeathReason": "maxlen",
  "publisherConfirm": "ACK",
  "consumerOutcome": "NOT_DELIVERED_TO_WORKER",
  "traceId": "trace-example-001"
}
~~~

Đây là **log mô phỏng do ứng dụng/inspector tổng hợp từ nhiều nguồn**, không phải một payload RabbitMQ tự sinh. `publisherConfirm=ACK` ở đây **không phải ACK từ DLQ**; nó có thể là xác nhận publish ban đầu trước lúc source drop-head vì các message mới đến.

**Không đặt `eventId`, `deliveryTag` hoặc toàn bộ `x-death` làm metric labels** theo từng message vì cardinality cao. Dùng IDs trong logs/traces, metrics tổng hợp theo queue, reason, vhost và service.

## 30. Runbook khi queue chạm length limit hoặc TTL/DLX tăng đột biến

### Giai đoạn phát hiện

1. Kiểm tra **queue type**, phiên bản RabbitMQ và effective policy/arguments.
2. Đọc `messages_ready`, `message_bytes_ready`, `messages_unacknowledged`, publish/s và consumer ACK/s.
3. Phân loại **overflow đang dùng**: drop-head, reject-publish hay reject-publish-dlx.
4. Quan sát publisher confirms: **ACK**, **NACK**, timeout/UNKNOWN; đừng gộp chúng với consumer ACK.
5. Đọc log/headers DLQ theo **`x-death.queue` + `reason`** để phân biệt `maxlen` và `expired`.
6. Kiểm tra DLX, target queue, quorum health, TTL và quyền account.

### Giai đoạn giảm áp lực

1. Nếu downstream còn headroom, tăng consumer **có giới hạn**, theo dõi CPU/DB/API và số unacked.
2. Nếu downstream đã bão hòa, **giảm admission rate**, dừng burst publisher không cần thiết, giữ outbox và retry có backoff.
3. Nếu đang `drop-head` trên dữ liệu không được phép mất, kích hoạt incident/triage, **không tự đổi policy production nóng** mà chưa xác định tác động tới queue có message tồn.
4. Nếu source quorum at-least-once DLX bị chặn, kiểm tra **đích DLQ** trước khi chỉ nhìn source ready.
5. Nếu DLQ tăng do poison/expired, tránh tự động replay toàn bộ trong khi nguyên nhân gốc chưa được xử lý.

### Giai đoạn phục hồi và đối soát

1. Xác minh sự kiện quan trọng từ **DB/outbox** chứ không chỉ queue counters.
2. Cho relay retry các NACK/UNKNOWN theo policy có backoff và giới hạn outstanding confirms.
3. Đảm bảo consumer idempotency, tránh tạo duplicate side effect khi retry hoặc failover.
4. Đối chiếu expired/maxlen/rejected/delivery_limit từng queue và từng thời điểm.
5. Theo dõi tuổi message, p95/p99 end-to-end latency, DLQ aging và quy trình replay audit.
6. Viết postmortem: peak arrival, processing capacity, policy/overflow thực tế, thời gian phát hiện, số event bị loại, sự cố DLX, biện pháp tránh lặp.

## 31. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| Queue chỉ 3 ready nhưng nhiều task còn chờ trong ứng dụng | Consumer giữ unacked, prefetch cao | `messages_unacknowledged`, worker pool |
| Publisher thấy toàn ACK, nhưng message cũ biến mất | Source dùng `drop-head` | Đọc DLQ/`x-death.reason=maxlen` |
| Publisher NACK khi ready đầy | `reject-publish` hoặc policy khác | Đọc effective overflow, outbox retry |
| NACK E1 nhưng một consumer vẫn xử lý E1 | E1 route nhiều queue, chỉ một queue reject | Kiểm tra fanout/multiple bindings, idempotency |
| DLQ chỉ có `expired`, không có `maxlen` | TTL xử lý trước khi full hoặc length limit chưa đạt | Kiểm tra timeline, consumer count, TTL |
| DLQ chỉ có `maxlen`, không có `expired` | Message đã bị loại trước TTL | Cô lập thí nghiệm, tăng TTL |
| Per-message TTL 3s nhưng `original-expiration` thiếu | TTL không đến từ property hoặc metadata khác | Kiểm tra publish properties và source |
| Queue đã hết TTL nhưng vẫn thấy message count | Lazy expiry/head-of-queue, retroactive TTL | Đọc docs theo queue type, kiểm tra sau drain |
| Đổi policy mà giá trị không đổi | Client x-arguments hoặc operator policy ưu tiên | Xem effective args/policy, không redeclare mù |
| Channel đóng `PRECONDITION_FAILED` | Queue cùng tên nhưng arguments không tương đương | So sánh x-arguments, thiết kế migration |
| Source quorum đầy nhưng ready gần 0 | Pending at-least-once DLX/delayed messages | Kiểm tra target health, pending DLX |
| Quorum không chấp nhận `reject-publish-dlx` | Mode chỉ hỗ trợ classic | Dùng reject-publish + DLX phù hợp |
| DLQ không có message dù source báo dead-letter | DLX missing/unroutable, target down, strategy lỗi | Kiểm tra DLX/bindings/permissions/log |
| DLQ tạo vòng lặp | Dead-letter cycle/replay sai | Tắt replay, giới hạn retry, parking queue |
| Memory/disk alarm | Queue/DLQ/payload quá lớn hoặc storage thiếu | Capacity, alarms, quota, scale/retention |

## 32. Bài tập thiết kế: chọn cơ chế từ yêu cầu

### Bài toán A — Snapshot giá mỗi 500 ms

Người dùng chỉ cần snapshot gần nhất; mất một số snapshot cũ được chấp nhận.

Thiết kế thử: `drop-head` với max-length nhỏ, TTL ngắn; có thể không dùng DLQ cho từng snapshot nếu chi phí lưu audit lớn và hợp đồng không yêu cầu. Cần monitor **tỷ lệ mất/tuổi snapshot** và bảo vệ broker trước burst.

### Bài toán B — Payment command phải được xử lý

Không được âm thầm mất event vì queue đầy. Thiết kế thử: `reject-publish`, outbox ghi trong transaction cùng lệnh thanh toán, publisher confirms, bounded retry + jitter, consumer idempotent, DLQ/error store có quy trình operator; không “ACK giả” khi DB lỗi.

### Bài toán C — Thông báo khuyến mại hết giá trị sau 30 giây

Thiết kế thử: `message-ttl=30000`, `max-length-bytes` theo memory budget và DLX để phân loại `expired/maxlen`; consumer **kiểm tra deadline nghiệp vụ** trước khi gửi, không gửi email trễ chỉ vì message đã được deliver lúc giây thứ 29.

### Bài toán D — Quorum queue chứa message lỗi quan trọng

Thiết kế thử: nguồn quorum có `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, DLX/target có khả năng chịu lỗi và monitor pending internal DLX. Khi target không có quorum, source có thể chặn publish mới; cần nguồn outbox và runbook khôi phục, không tăng limit vô hạn để che sự cố.

## 33. Bảo mật và nguyên tắc vận hành an toàn

- **Vhost riêng** cho ứng dụng và lab; account publisher cần write phù hợp, consumer cần read; account quản trị topology cần configure/read/write theo RabbitMQ permission model.
- Bảo vệ kết nối bằng **TLS** khi đi qua mạng không tin cậy; dùng secret manager/environment cho credentials, **không hardcode password** trong code.
- **Rate limiting, quotas** theo tenant/loại sự kiện, không cho caller không tin cậy chọn `priority`, `TTL` hoặc routing key tùy ý để phá retention.
- Kiểm tra **message size**, schema, content type và payload; tránh lưu PII/token trong DLQ không có retention/ACL.
- DLQ và backup có quyền truy cập tối thiểu; thao tác replay phải có **audit, dry-run, idempotency và giới hạn tốc độ**.
- Đảm bảo storage/RPO/RTO, quorum member placement, memory/disk alarms và failure drill được xác minh trên staging trước.
- Không purge/xóa queue production để làm sạch lab; không thử mất node, thay DLX hay giảm max-length đột ngột trên dữ liệu thật khi chưa có kế hoạch.

## 34. Checklist trước khi triển khai production

- [ ] Xác định **message có thể drop** hay **must deliver** theo từng routing key/business contract.
- [ ] Tính backlog dự kiến dưới peak và chọn count/byte limits có căn cứ.
- [ ] Phân biệt `max-length`, `max-length-bytes` và `messages_unacknowledged`.
- [ ] Chọn đúng `overflow`: `drop-head` / `reject-publish` / `reject-publish-dlx` (**classic only**).
- [ ] Kiểm tra queue type/phiên bản; quorum có khác biệt về counting và overshoot.
- [ ] Có message TTL nếu cần retention budget và **deadline check** nếu nghiệp vụ có hạn xử lý.
- [ ] Không dùng `x-expires` để thay message TTL; hiểu queue expiration không dead-letter các message bên trong.
- [ ] Có DLX/binding/target queue thật, permission phù hợp và thử từng routing key.
- [ ] Có phân loại `x-death.reason=expired` vs `maxlen` theo queue nguồn.
- [ ] Biết default dead-letter có nguy cơ at-most-once; nếu cần, đánh giá quorum at-least-once dead lettering.
- [ ] Nếu source quorum cần at-least-once DLX, dùng `overflow=reject-publish` và monitor pending DLX target.
- [ ] Publisher bật confirms, xử lý ACK/NACK/timeout **UNKNOWN** và mandatory returns độc lập.
- [ ] Trường hợp fan-out có một queue reject được xử lý bằng idempotency/reconciliation.
- [ ] Có transactional outbox hoặc nguồn event bền để retry publish không được confirm.
- [ ] Consumer manual ACK sau commit hoặc Spring AUTO theo transaction/idempotency rõ ràng.
- [ ] Retry có backoff, jitter, maxAttempts, deadline, không hot requeue vô hạn.
- [ ] DLQ có retention, size budget, cảnh báo age/ingress và operator replay workflow.
- [ ] Có dashboards ready, unacked, message_bytes_ready, publish confirm, DLX, quorum và disk/memory alarms.
- [ ] Đã test overflow trước TTL, TTL trước overflow, byte limit, DLX missing và target unavailable trong staging.
- [ ] Policies/operator policies được theo dõi về hiệu lực, không redeclare queue cũ với args khác.
- [ ] Có vhost/ACL/TLS/secrets, bảo vệ thông tin trong DLQ và bảo mật replay.

## 35. Câu hỏi và bài tập tự đánh giá

1. `max-length` và `max-length-bytes` khác nhau ở đơn vị và phạm vi tính thế nào?
2. Một classic queue có `max-length=3` nhưng có 20 message unacked và 3 ready. Điều này có vi phạm limit không?
3. Khi source có `drop-head`, publish M4 khiến M1 bị loại. Publisher của M4 có thể nhận ACK không?
4. `x-death.reason=maxlen` khác `expired` ở sự kiện kích hoạt nào?
5. Trong queue vừa có TTL 10 giây vừa max-length 3, tại sao không thể luôn khẳng định message đầu bị maxlen?
6. `reject-publish` khác `reject-publish-dlx` như thế nào? Quorum queue hỗ trợ cả hai không?
7. Tại sao publisher NACK khi fan-out có một queue đầy không có nghĩa các queue khác chưa nhận message?
8. `max-length-bytes=1024` có bảo đảm RabbitMQ dùng dưới 1.024 byte RAM cho queue không?
9. So sánh per-message `expiration="3000"` với queue policy `message-ttl=10000`.
10. Tại sao queue TTL (`x-expires`) không thể dùng thay message TTL để đưa các message còn lại sang DLQ?
11. Một message được consumer giao ở giây thứ chín, TTL mười giây. Consumer xử lý xong ở giây 20. Có tự bị broker hủy transaction không?
12. `x-death.queue` là nguồn hay đích của lần dead-letter? `count` nén theo tiêu chí nào?
13. Nếu DLX không có binding dẫn tới target queue, cần làm gì trước khi tuyên bố dead-lettering an toàn?
14. Vì sao queue chỉ có ready=0 vẫn có thể đầy trong chế độ at-least-once DLX của source quorum?
15. Khi quorum `reject-publish` vượt max-length một chút, điều đó có nhất thiết là broker bị lỗi không?
16. Tại sao `drop-head` có thể phù hợp telemetry nhưng nguy hiểm cho lệnh thanh toán?
17. Hãy viết test riêng cho **maxlen trước TTL** và **TTL trước maxlen**, dùng queue khác hoặc reset lab sạch.
18. Khi publisher confirm timeout sau publish, hệ thống có được tạo eventId mới rồi retry không?
19. Hãy thiết kế chính sách retention/ACL/replay cho một DLQ chứa thông tin hóa đơn có PII.
20. Viết một runbook ngắn khi publisher NACK tăng, source quorum ready thấp nhưng target DLQ mất quorum.

## 36. Tài liệu tham khảo chính thức

- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, ready vs quorum delayed/pending messages và các overflow mode.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue message TTL, per-message TTL, queue expiration và xử lý message quá hạn.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `maxlen`/`expired`, `x-death`, policies, routing và safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): reject/overflow, overshoot, at-least-once dead lettering và điều kiện cấu hình.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): operator limits, giới hạn queue, message size.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): chính sách runtime và precedence với x-arguments.
- [RabbitMQ — Publisher Confirms & Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): tín hiệu ACK/NACK khác tầng, timeout, delivery tags.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms, publisher blocking và giới hạn tài nguyên.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): vì sao unacknowledged/in-flight cần kiểm soát riêng.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `queueDeclare`, `basicPublish`, `waitForConfirms`, `basicGet`, `basicAck`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, `@RabbitListener`, acknowledgement, queue builders.

### Ghi nhớ

**Giới hạn chiều dài queue, TTL và dead lettering giải quyết ba câu hỏi khác nhau: bao nhiêu message được chờ, được chờ bao lâu, và message rời queue sẽ đi đâu.** Với classic queue, length limit chủ yếu tính **ready**, không tính **unacknowledged**; với quorum, còn tính một số delayed/pending-DLX messages, và `reject-publish-dlx` **không được hỗ trợ**. `drop-head` có thể làm mất message cũ trong khi publisher mới vẫn được confirm ACK; `reject-publish` trả NACK để ứng dụng có cơ hội backpressure/retry, nhưng một publish đến nhiều queue có thể được chấp nhận một phần. TTL chỉ giới hạn thời gian **chờ trong queue**, không phải deadline hoàn tất transaction. Khi có DLX, dùng `x-death.reason=expired` hoặc `maxlen` để phân biệt nguyên nhân, nhưng **không coi header là bằng chứng message đã lưu an toàn tại DLQ**. Đối với dữ liệu quan trọng, hãy ghép **outbox + confirms + consumer ACK sau commit + idempotency**, policies phù hợp, DLQ đáng tin, giới hạn tải, metrics và runbook khôi phục.


