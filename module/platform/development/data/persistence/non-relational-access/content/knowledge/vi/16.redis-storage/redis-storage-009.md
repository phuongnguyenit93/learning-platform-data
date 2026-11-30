# Redis Streams để lưu bản ghi luồng và giới hạn khác với Pub/Sub

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập các kho NoSQL dạng document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j; thiết kế thao tác đọc/ghi với driver, cùng đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Redis lưu trữ. Bài học tập trung vào **Redis Streams như một cấu trúc lưu các entry có ID để đọc lại và xử lý qua consumer group**, so sánh với **Redis Pub/Sub chỉ chuyển thông điệp cho subscriber đang lắng nghe**, đồng thời phân tích ACK, dữ liệu pending, retention, khôi phục và idempotency trong ứng dụng Java.

Một dịch vụ đặt hàng cần thông báo `OrderCreated` để dịch vụ gửi email và cập nhật projection. Nếu ứng dụng gọi `PUBLISH orders OrderCreated` lúc worker email bị ngắt kết nối, worker không có cách đọc lại thông điệp đã bỏ lỡ từ **chính Redis Pub/Sub**. Nếu thay bằng `XADD orders:events * ...` và worker dùng consumer group, entry được lưu trong Stream để đọc sau; worker có thể ACK sau khi hoàn tất và khôi phục entry pending khi crash.

Nhưng **Streams không tự biến Redis thành message broker có giao nhận exactly-once và durability tuyệt đối**. Stream có thể bị trim, Redis có thể mất ghi chưa được bảo vệ đủ khi failover, một entry có thể được giao lại nhiều lần, và một transaction ở MongoDB không tự commit cùng lệnh `XADD`. Thiết kế đúng phải chỉ ra **loại mất mát nào được chấp nhận, cách ACK, nguồn sự thật, thời hạn giữ entry và cách chống side effect lặp**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **message delivery tạm thời** của Redis Pub/Sub với **entry được lưu theo ID** trong Redis Streams.
2. Giải thích các thành phần `stream key`, entry ID, field-value pairs, cursor, consumer group, consumer, **Pending Entries List (PEL)** và ACK.
3. Dùng `XADD`, `XRANGE`, `XREVRANGE`, `XREAD`, `XGROUP CREATE`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM` và `XINFO` đúng mục đích.
4. Thiết kế ứng dụng Java với Lettuce hoặc Spring Data Redis theo mô hình **nhận → xử lý idempotent → ACK**, biết xử lý worker crash, timeout, message poison và redelivery.
5. Chọn lịch `MAXLEN`/`MINID`/`XTRIM` sao cho không xóa payload trước khi consumer cần dùng; đo backlog, lag, PEL, dung lượng và độ trễ.
6. Phân biệt atomicity của Redis command, durability của AOF/RDB, replication bất đồng bộ, thời điểm ACK và phạm vi giao dịch nhiều kho.
7. Đánh giá thời điểm nên dùng Pub/Sub, Streams, database event log hoặc broker chuyên dụng thay vì chọn theo tên công nghệ.

## 2. Redis Pub/Sub và Redis Streams giải quyết hai vấn đề khác nhau

### 2.1. Pub/Sub là chuyển tiếp tới những ai đang đăng ký

Producer gọi:

```redis
PUBLISH orders.notify "order-104-created"
```

Subscriber đang kết nối và đăng ký:

```redis
SUBSCRIBE orders.notify
```

Pub/Sub là cơ chế **phân phối trực tiếp**. Redis không tạo một bản ghi lưu giữ để subscriber khởi động lại sau vài phút rồi lấy các thông điệp đã bỏ lỡ. Nếu không có subscriber tại thời điểm publish, message không được giữ để gửi sau. `PUBLISH` có thể trả số subscriber mà server đã gửi message tới, **không** phải bằng chứng bên nhận đã xử lý thành công, ghi vào database hay gửi email.

Redis Pub/Sub thường được mô tả có semantics **at-most-once delivery** trong mô hình kênh hiện hành: nếu subscriber mất kết nối hoặc không xử lý kịp, Redis không có cơ chế replay/ACK nhóm như Stream. Hệ thống ứng dụng vẫn có thể tự publish lặp; “at-most-once của Pub/Sub” không ngăn producer gọi `PUBLISH` hai lần.

### 2.2. Stream lưu entry để đọc bằng ID

Producer gọi:

```redis
XADD orders:events * eventId evt-104 type OrderCreated orderId ord-104
```

Redis trả về một ID dạng:

```text
1795920000000-0
```

ID trên chỉ là **ví dụ minh họa**; khi dùng `*`, Redis cấp ID dựa trên thứ tự của Stream. Một consumer có thể đọc các entry trước đó bằng `XRANGE` hoặc `XREAD` với offset, kể cả lúc entry được thêm không có consumer nào đang kết nối — **miễn là entry còn trong Stream và Redis vẫn giữ được dữ liệu đó**.

Stream entry gồm:

```text
Stream key: orders:events

Entry ID:   1795920000000-0
Fields:
  eventId   = evt-104
  type      = OrderCreated
  orderId   = ord-104
  schemaVer = 1
```

Entry ID của Redis có dạng `milliseconds-sequence`, dùng để duy trì thứ tự theo ID trong Stream. Không dùng nó làm bằng chứng chắc chắn về **thời điểm sự kiện nghiệp vụ xảy ra** hoặc đồng hồ toàn cục trên nhiều dịch vụ. Nếu cần, lưu `occurredAt` riêng với ý nghĩa và nguồn thời gian rõ ràng.

### 2.3. Bảng phân biệt nhanh

| Tiêu chí | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Kiểu sử dụng | Chuyển thông điệp tới subscriber đang kết nối | Lưu các entry có ID để đọc theo offset |
| Dữ liệu khi không ai lắng nghe | Không được lưu cho replay bằng Pub/Sub | Có thể giữ lại trong Stream |
| Subscriber reconnect | Chỉ nhận thông điệp mới sau đăng ký lại | Có thể đọc lại từ ID nếu entry chưa bị xóa/mất |
| Cơ chế xác nhận xử lý | Không có `XACK`/PEL | Consumer group dùng `XACK` và PEL |
| Phân phối tới nhiều nhóm độc lập | Mỗi subscriber nhận thông điệp đang publish | Mỗi consumer group có tiến độ riêng trên Stream |
| Chia tải trong một nhóm | Không có group ACK/rebalance kiểu Stream | Consumer trong group chia sẻ các entry chưa giao mới |
| Replay lịch sử | Không có lịch sử tại Pub/Sub | Có `XRANGE`/`XREAD`, nếu còn payload |
| Quản lý retention | Không có backlog Pub/Sub để trim | `MAXLEN`, `MINID`, `XTRIM`, `XDEL` |
| Chi phí tài nguyên | Nhẹ cho fan-out trực tiếp nhưng vẫn chịu tải subscriber chậm | Tốn RAM, state nhóm, PEL và persistence theo cấu hình |
| Bảo đảm xử lý exactly-once | Không | **Không tự có**; cần idempotency và transaction boundary phù hợp |
| Khôi phục sau failover | Message đang bay có thể mất | Phụ thuộc persistence, replication, retention và consumer state |

Kết luận đúng không phải “Streams luôn tốt hơn Pub/Sub”, mà là **Streams trả thêm chi phí lưu trữ và điều phối để hỗ trợ backlog/replay/consumer group**, còn Pub/Sub phù hợp những thông báo có thể bỏ lỡ.

## 3. Nhận diện yêu cầu trước khi chọn cơ chế

Một câu “hãy gửi thông báo khi đơn hàng được tạo” còn thiếu hợp đồng. Hãy hỏi:

1. **Người nhận không online thì sao?** Có phải đọc lại mọi event đã xảy ra không?
2. **Bao nhiêu nhóm xử lý độc lập?** Email và analytics cần mỗi nhóm nhìn thấy mọi event, hay nhiều worker email chỉ chia nhau công việc?
3. **Có cho phép xử lý hai lần?** Nếu email bị gửi hai lần, nếu điểm thưởng bị cộng hai lần thì hậu quả khác nhau.
4. **Giới hạn trễ?** Chấp nhận backlog 10 giây hay không được quá 1 phút?
5. **Thời gian lưu giữ?** Bao lâu phải giữ entry để phục hồi khi worker dừng?
6. **Khả năng mất dữ liệu Redis?** Cache có thể tái dựng; dữ liệu thanh toán cần nguồn sự thật bền hơn.
7. **Cần lưu lịch sử lâu dài?** Redis Streams không mặc nhiên thay thế event store có retention dài, truy vấn phức tạp và yêu cầu tuân thủ.
8. **Ứng dụng Java lấy event ở đâu?** Có thể cập nhật MongoDB order và phát Redis Stream atomically không? **Không**, nếu không xây quy trình phối hợp.

Ví dụ quyết định:

| Use case | Lựa chọn có thể phù hợp | Điều kiện |
| --- | --- | --- |
| Báo frontend “đang có người online” | Pub/Sub | Chấp nhận bỏ lỡ khi disconnected; UI có thể tải lại trạng thái |
| Làm mới cache nhẹ theo sự kiện | Pub/Sub hoặc Stream | Nếu bỏ lỡ có thể gây stale cache lâu, cần TTL/reconciliation hoặc replay |
| Worker gửi email từ đơn đã tạo | Stream + consumer group | Cần dedupe, retry, DLQ/quarantine và retention |
| Ghi giao dịch tài chính bắt buộc phục hồi | Transactional source of truth + outbox; Stream có thể làm transport | Không coi Redis Stream là bằng chứng duy nhất của giao dịch |
| Phân tích sự kiện vài tháng/năm | Event store/broker hoặc hệ lưu trữ phù hợp; Stream có thể làm tầng trung gian | Xét dung lượng, truy vấn, replay dài hạn và khả năng audit |

## 4. Cấu trúc Redis Stream: khóa, entry ID và thứ tự

Một Stream là một key Redis có nhiều entry, mỗi entry gồm **ID duy nhất trong Stream** và một tập field-value. Một Stream có thể chứa nhiều entry cùng `eventId` nghiệp vụ nếu producer gửi lặp.

```mermaid
flowchart LR
    P["Producer Java"] -->|XADD| S["Stream orders:events"]
    S --> E1["ID 1000-0"]
    S --> E2["ID 1001-0"]
    S --> E3["ID 1001-1"]
    S --> G1["Group email"]
    S --> G2["Group analytics"]
    G1 --> C1["Worker email-1"]
    G1 --> C2["Worker email-2"]
    G2 --> C3["Worker analytics-1"]
```

### 4.1. Những lệnh đầu tiên

```redis
XADD orders:events * eventId evt-104 type OrderCreated orderId ord-104
XADD orders:events * eventId evt-105 type OrderPaid orderId ord-104

XLEN orders:events
XRANGE orders:events - +
XREVRANGE orders:events + - COUNT 2
```

- `XADD` thêm entry, thường dùng `*` để server cấp ID.
- `XLEN` trả số entry còn trong Stream, **không phải** số entry đã xử lý hay backlog riêng từng group.
- `XRANGE key - +` đọc entry theo ID tăng dần, có thể dùng `COUNT` để giới hạn.
- `XREVRANGE` đọc theo chiều ngược, hữu ích khi xem vài event mới nhất.
- Tránh `XRANGE ... - +` không giới hạn trên Stream lớn trong request HTTP; dùng COUNT/cursor.

### 4.2. Không đánh đồng ID với business identity

```text
Redis stream ID:    1795920000000-0
Business eventId:   evt-104
Order ID:           ord-104
Operation ID:       req-54
OccurredAt:         2026-11-29T10:00:00Z
```

Bốn giá trị có thể khác nhau:

- **Stream ID:** Vị trí trong Stream, dùng làm offset/read cursor.
- **eventId:** Định danh ổn định của business event, dùng cho dedupe.
- **operationId:** Một yêu cầu nghiệp vụ, giúp liên kết retry/transaction/outbox.
- **occurredAt:** Thời điểm sự kiện nguồn xảy ra, không suy ra từ ID Stream.

ID tự động của Redis được sắp xếp tăng theo Stream, nhưng không bảo đảm mọi producer ở hệ phân tán có cùng thứ tự business. Một event thanh toán phát sinh trước có thể được ghi vào Stream sau event thông báo khác vì network/retry. Nếu yêu cầu thứ tự theo một aggregate, thêm `aggregateId` và `aggregateVersion`, đồng thời thiết kế xử lý out-of-order.

### 4.3. Có thể đặt ID thủ công không?

Redis cho phép chỉ định một Stream ID hợp lệ theo quy tắc, nhưng ID được thêm mới phải lớn hơn ID lớn nhất đang tồn tại (trừ các cơ chế/phiên bản chuyên biệt). **Không** gán UUID hoặc `eventId` tùy ý vào tham số ID thay cho `*` rồi mong Redis tự chống duplicate. Dedupe của business event phải được thiết kế riêng.

## 5. Đọc Stream trực tiếp bằng XREAD

`XREAD` đọc dữ liệu từ một hoặc nhiều Stream theo vị trí ID được chỉ định, **không tạo PEL và không có XACK**. Client phải tự giữ vị trí đã xử lý.

### 5.1. Đọc lịch sử từ đầu

```redis
XREAD COUNT 10 STREAMS orders:events 0-0
```

Lệnh trả các entry có ID **lớn hơn** ID truyền vào. Với offset `0-0`, về thông thường bạn sẽ đọc các entry hiện có ở đầu Stream. Để lấy trang tiếp theo, lưu **ID entry cuối cùng đã xử lý** và gọi `XREAD` với ID đó.

### 5.2. Chỉ chờ sự kiện mới

```redis
XREAD BLOCK 2000 COUNT 10 STREAMS orders:events $
```

- `BLOCK 2000` đợi tối đa khoảng 2000 mili giây khi chưa có entry phù hợp.
- `COUNT 10` giới hạn số entry trong lần trả về.
- `$` ở chế độ `XREAD` lấy **mốc cuối hiện tại** rồi đợi entry mới; **không lấy lịch sử**.

**Bẫy mất dữ liệu logic:** Nếu mỗi vòng polling đều dùng `$`, các entry đến giữa hai lần đọc có thể bị bỏ qua. Chỉ dùng `$` khi ứng dụng **cố ý bắt đầu từ hiện tại**; sau đó phải dùng **last seen ID** để tiếp tục, hoặc dùng consumer group cho workload cần phục hồi.

### 5.3. XREAD không tạo consumer group

Hai consumer độc lập đều gọi `XREAD` từ một offset có thể đều nhìn thấy cùng entry. Redis không ghi “worker A đã xử lý xong event 104” cho mô hình này. Ứng dụng cần tự lưu/checkpoint offset, có thể bị mất vị trí khi restart và cần xử lý duplicate nếu checkpoint không cùng transaction với business effect.

Nếu yêu cầu nhiều worker chia một hàng đợi công việc với ACK và pending recovery, dùng **consumer group**, không chỉ bật `BLOCK` cho `XREAD`.

## 6. Consumer group: tiến độ độc lập và chia công việc

Một Stream có thể có nhiều consumer group. Ví dụ:

- `email-workers` xử lý email xác nhận đơn hàng.
- `analytics-workers` tính số liệu.
- Mỗi group có trạng thái tiến độ và PEL riêng.
- Trong **mỗi group**, các consumer chia nhau các entry mới được phân phối; **không** mong mỗi consumer trong cùng group nhận mọi entry.

### 6.1. Tạo group từ đầu lịch sử

```redis
XGROUP CREATE orders:events email-workers 0-0 MKSTREAM
XGROUP CREATE orders:events analytics-workers 0-0 MKSTREAM
```

`0-0` biểu thị muốn group bắt đầu từ đầu các entry có sẵn. `MKSTREAM` cho phép tạo key Stream rỗng nếu chưa tồn tại. Nếu group đã tồn tại, lệnh CREATE có thể báo `BUSYGROUP`; ứng dụng khởi tạo phải xử lý riêng lỗi này và xác minh cấu hình, không xóa rồi tạo lại group mỗi lần deploy.

Nếu tạo group bằng:

```redis
XGROUP CREATE orders:events new-only-workers $ MKSTREAM
```

`$` lấy vị trí cuối tại lúc tạo group: group **bỏ qua lịch sử đã có** và chỉ nhận entry mới về sau. Đây là quyết định nghiệp vụ lớn; không dùng `$` một cách vô thức cho một worker cần backfill/replay.

### 6.2. Worker nhận entry mới

```redis
XREADGROUP GROUP email-workers email-1 COUNT 10 BLOCK 2000 STREAMS orders:events >
```

Ý nghĩa:

- `email-workers`: tên group.
- `email-1`: định danh consumer trong group.
- `>`: yêu cầu các entry **chưa được giao như entry mới cho group**, không phải tự động lấy tất cả pending.
- Khi entry được giao theo cơ chế consumer group, nó được theo dõi là **pending** cho tới khi được ACK.
- Một entry có thể được giao lại khi worker crash hoặc bị claim, vì vậy handler không được giả định “mỗi event chỉ chạy một lần”.

Consumer name nên ổn định trong vòng đời worker và đủ phân biệt khi chạy nhiều instance, ví dụ `email-01`/`email-02` hoặc mã instance có thể quan sát. Nếu cứ sinh tên mới sau mỗi restart, pending thuộc consumer cũ vẫn tồn tại; phải có quy trình claim/recovery.

### 6.3. ACK sau khi xử lý thành công

```redis
XACK orders:events email-workers 1795920000000-0
```

`XACK` **xóa entry khỏi PEL của group**, không xóa payload khỏi Stream. Nếu có group analytics chưa xử lý, dữ liệu Stream vẫn có thể được đọc/nhận ở nhóm đó.

**Thứ tự thiết kế thường dùng:**

```text
XREADGROUP nhận entry
    -> validate schema/eventId
    -> áp dụng business effect một cách idempotent
    -> commit business effect theo DB đích
    -> XACK
```

Nếu ACK **trước** khi business effect commit, worker crash có thể làm mất cơ hội retry trong group dù side effect chưa hoàn tất. Nếu commit business effect rồi crash **trước XACK**, entry còn pending và có thể được giao lại; phải có dedupe/idempotency.

### 6.4. Sequence diagram: crash giữa commit và ACK

```mermaid
sequenceDiagram
    participant S as Redis Stream
    participant W as Email worker
    participant D as Database dedupe + effect
    W->>S: XREADGROUP ... >
    S-->>W: Event evt-104 (pending)
    W->>D: Ghi nhận evt-104 và effect
    D-->>W: Commit thành công
    Note over W: Worker crash trước XACK
    participant R as Recovery worker
    R->>S: XAUTOCLAIM pending đã idle
    S-->>R: Event evt-104
    R->>D: Kiểm tra evt-104
    D-->>R: Đã xử lý; không gửi lại effect
    R->>S: XACK evt-104
```

Sơ đồ giả định business effect và dedupe record có thể được commit cùng nhau ở nơi đích. Nếu “effect” là **gửi email bên ngoài**, không thể luôn commit email và dedupe record atomically; cần một workflow có trạng thái/provider idempotency, và có thể chỉ cam kết **best effort / at-least-once attempt** thay vì exactly-once email.

## 7. Pending Entries List (PEL): điều gì xảy ra khi worker chết?

Redis giữ metadata về entry đã giao cho group nhưng chưa ACK. Đó là **Pending Entries List**, thường gọi PEL.

```redis
XPENDING orders:events email-workers
XPENDING orders:events email-workers - + 10
XINFO GROUPS orders:events
XINFO CONSUMERS orders:events email-workers
```

`XPENDING` dạng tổng quan có thể cho biết số lượng pending, min/max ID và phân bố consumer. Dạng chi tiết cho biết owner, idle time và delivery count của các entry pending (theo khả năng/version). `XINFO` cho thông tin nhóm và consumer để quan sát backlog/lag.

### 7.1. Tại sao PEL vẫn còn sau restart?

Consumer `email-1` nhận event, bắt đầu gửi email, nhưng process chết trước khi `XACK`. Redis **không** tự coi process đã chết và xóa pending; PEL giữ ID/owner cho tới khi ACK, claim hoặc state được thay đổi theo lệnh liên quan. Worker mới chỉ đọc `>` sẽ không tự lấy lại pending cũ. Phải có **nhánh phục hồi**.

### 7.2. Đọc lại pending của chính consumer

Đối với một consumer dùng lại cùng tên, có thể đọc pending của nó bằng offset lịch sử thay vì `>`:

```redis
XREADGROUP GROUP email-workers email-1 COUNT 10 STREAMS orders:events 0-0
```

Khi dùng ID khác `>` trong `XREADGROUP`, lệnh có semantics phục vụ **đọc lại pending thuộc consumer đó**, không giống đọc entry mới; phải lặp với cursor phù hợp đến hết pending rồi chuyển sang đọc `>`. Không kết hợp `BLOCK` rồi kỳ vọng nó đợi entry mới ở chế độ đọc pending.

Cần cẩn thận khi một consumer ID được tái sử dụng bởi **hai instance sống cùng lúc**: cả hai có thể tranh logic xử lý. Thiết kế ownership/lease hoặc sử dụng ID riêng cho mỗi instance và cơ chế claim.

### 7.3. Claim pending của consumer khác bằng XAUTOCLAIM

Một recovery worker có thể yêu cầu các pending entry đã idle đủ lâu:

```redis
XAUTOCLAIM orders:events email-workers email-recovery 60000 0-0 COUNT 20
```

Lệnh minh họa:

- `email-recovery`: consumer sẽ nhận quyền sở hữu các pending được claim.
- `60000`: thời gian tối thiểu entry đã idle, đơn vị **mili giây**.
- `0-0`: vị trí bắt đầu quét PEL.
- `COUNT 20`: số lượng claim tối đa theo quy tắc lệnh.

Kết quả gồm **cursor tiếp theo** và các entry được claim; Redis phiên bản mới còn có thông tin về ID pending đã mất payload vì xóa/trim. Worker phải xử lý cursor lặp lại theo response cho tới khi hết một vòng; **không** giả định một lần gọi đã kiểm tra toàn bộ PEL.

`XAUTOCLAIM` có từ các phiên bản Redis hỗ trợ (bắt đầu từ dòng 6.2); trong triển khai thực tế phải đối chiếu phiên bản server/client. `XCLAIM` có thể dùng để claim ID đã biết; `XAUTOCLAIM` giúp quét pending đã idle mà không cần liệt kê thủ công mọi ID trước đó.

### 7.4. Idle time không chứng minh worker đã chết

Một message xử lý mất 2 phút nhưng `min-idle-time = 30 giây` có thể bị worker khác claim **trong khi worker đầu vẫn đang thực thi**. Hai worker có thể gây side effect trùng. Chọn idle threshold dựa trên duration thực tế, timeout và cơ chế heartbeat/progress nếu cần. Dedupe ở business sink vẫn là lớp bảo vệ bắt buộc.

## 8. Xử lý thông điệp hỏng, retry và dead-letter

Không phải lỗi nào cũng đáng retry vô hạn:

| Loại lỗi | Ví dụ | Xử lý gợi ý |
| --- | --- | --- |
| Lỗi transient của sink | Database tạm unavailable | Giữ pending; backoff có giới hạn, claim khi phù hợp |
| Schema/payload sai | Thiếu `orderId`, version không hỗ trợ | Ghi lỗi vào quarantine/DLQ có kiểm soát rồi ACK theo policy |
| Lỗi nghiệp vụ cuối cùng | Order đã bị hủy, không còn được gửi email | Ghi outcome terminal/idempotent và ACK |
| Timeout sau effect | Email gateway nhận request nhưng ACK mất | Tra theo operation ID/provider idempotency, không gọi lại mù |
| Worker crash | Chết giữa xử lý và XACK | Recovery đọc pending và dedupe |
| Hot poison event | Luôn fail trên cùng payload | Giới hạn delivery attempts, alert, DLQ để tránh nghẽn |
| Stream entry bị trim | Có ID pending nhưng payload không còn | Không thể tái xử lý từ Stream; cần nguồn sự thật/backup khác |

### 8.1. Dead-letter không có sẵn chỉ vì có Stream

Redis Stream không tự quyết định “sau 5 lần thất bại, chuyển vào DLQ”. Ứng dụng phải thiết kế:

```text
Source stream: orders:events
Group: email-workers
Failure policy:
  transient -> retry / pending / claim
  permanent -> XADD orders:events:dlq (eventId, reason, sourceId)
               -> XACK source entry
  monitoring -> alert số pending quá lâu, DLQ growth
```

Nếu code gọi `XADD DLQ` rồi crash trước `XACK source`, DLQ có thể nhận **hai entry** khi retry. Nếu ACK source trước khi DLQ được ghi bền, có thể mất bản ghi lỗi. Vì vậy hãy dùng `eventId` ổn định, consumer của DLQ idempotent, và cân nhắc **Lua script hoặc transaction Redis trong cùng hash slot** khi cần thực hiện hai thao tác Redis atomically về mặt interleaving. Kể cả vậy vẫn còn giới hạn persistence/failover của Redis; một script lỗi runtime sau ghi không mặc nhiên rollback.

### 8.2. Delivery count không đồng nghĩa số lần effect

PEL delivery count giúp điều tra số lần Redis giao/đọc lại một entry theo cơ chế của nó, nhưng **không luôn bằng số attempt gửi email/thanh toán đã thực hiện**. Worker có thể nhận event rồi crash trước khi gọi sink, hoặc sink xử lý thành công nhưng Redis ACK bị mất. Hệ thống nên lưu attempt/outcome ở tầng business riêng.

## 9. Retention, trimming và nguy cơ mất payload

Stream là **cấu trúc dữ liệu Redis tiêu thụ bộ nhớ**. Nếu không giới hạn, số entry tăng theo lưu lượng và retention, kéo theo RAM, chi phí persistence, replication và khởi động lại.

### 9.1. Giới hạn theo số lượng

```redis
XADD orders:events MAXLEN ~ 100000 * eventId evt-106 type OrderPaid orderId ord-104

XTRIM orders:events MAXLEN ~ 100000
```

- `MAXLEN` giữ số entry mục tiêu.
- `~` chọn trimming **xấp xỉ**, thường tối ưu hiệu năng và có thể để số entry vượt ngưỡng một khoảng theo cấu trúc nội bộ.
- Không có `~` có thể yêu cầu trimming chính xác hơn, với đánh đổi hiệu năng.
- Giới hạn 100.000 ở ví dụ **không** là số phù hợp cho mọi hệ; tính theo tốc độ sự kiện và thời gian consumer có thể ngừng.

### 9.2. Giữ theo ID/thời gian

Các phiên bản Redis hỗ trợ `MINID` cho phép trim entry có ID thấp hơn một ngưỡng:

```redis
XTRIM orders:events MINID ~ 1795900000000-0
```

Đây là retention dựa trên Stream ID, **không phải tự động bảo đảm lưu đúng N ngày theo business event time**. Stream ID thường phản ánh mốc tạo entry theo server, không phản ánh `occurredAt` của nguồn. Trước khi trim phải xét group chậm nhất, yêu cầu replay, tombstones/pending và chính sách backup.

### 9.3. XDEL và XACK khác nhau

```redis
XACK orders:events email-workers 1795920000000-0
XDEL orders:events 1795920000000-0
```

- `XACK` xác nhận xử lý của **một group**, loại ID khỏi PEL group đó; **không xóa entry** khỏi Stream.
- `XDEL` xóa payload/entry khỏi Stream; không có nghĩa tất cả groups đã hoàn tất.
- `XTRIM` có thể bỏ entry kể cả khi một group đang chậm hoặc entry còn pending, tùy semantics lệnh/phiên bản/chính sách được chọn. Không giả định PEL là “khóa bảo vệ payload vĩnh viễn”.
- Khi payload đã bị xóa, PEL có thể còn tham chiếu ID; recovery không tự tái tạo được dữ liệu đã mất. Các phiên bản Redis mới có thêm lựa chọn quản lý trimming/ACK an toàn hơn, nhưng phải kiểm tra semantics của phiên bản đang triển khai.

**Bẫy quan trọng:** `XACK` không giải phóng dung lượng Stream theo cách giống `XDEL`/`XTRIM`. Ngược lại, `XDEL` không thay thế `XACK` trong hợp đồng xử lý của consumer group.

### 9.4. Tính retention theo tốc độ và lag

Giả sử:

```text
Ingress:              500 events/giây
Max consumer outage:   2 giờ
Events trong outage:   500 x 7200 = 3.600.000 entries
Retention hiện tại:    MAXLEN ~ 100.000
```

Với tải đều, giới hạn 100.000 chỉ tương đương khoảng **200 giây** entry trước khi trimming, chưa tính phân bố burst/approximation. Consumer dừng 2 giờ sẽ có nguy cơ mất payload đáng kể. Cần tăng retention hoặc lưu nguồn sự thật ở nơi khác, thiết kế replay/backfill và đặt alert **trước khi** backlog đụng tới giới hạn.

Dung lượng không chỉ bằng tổng kích thước field-value: có overhead của Stream, metadata group/PEL, allocator, persistence/AOF và replica. Đo bằng `MEMORY USAGE`, metrics thực tế và test tốc độ nhập/xử lý; không nhân số entry với kích thước payload rồi coi đó là RAM chính xác.

## 10. Redis Streams có bền vững hơn Pub/Sub đến đâu?

**Streams lưu entry trong Redis keyspace**, nên có dữ liệu để replay khi consumer không kết nối. Nhưng khả năng sống sót qua restart/failover phụ thuộc cấu hình:

| Cơ chế | Ảnh hưởng tới Streams | Không được suy ra |
| --- | --- | --- |
| Redis chỉ dùng RAM | Có backlog khi instance còn chạy | Mất máy vẫn giữ được entry |
| RDB snapshot | Có thể phục hồi từ snapshot | Mọi entry tạo sau snapshot đều được giữ |
| AOF `appendfsync everysec` | Ghi log với chính sách sync định kỳ | Không bao giờ mất entry đã ACK trong mọi power loss |
| AOF `appendfsync always` | Tăng tính bền cục bộ, chi phí cao hơn | Bảo vệ nếu mất hẳn ổ và mọi replica |
| Primary/replica replication | Có bản sao ở node khác khi đã nhận | Replica đã nhận mọi ghi ngay lúc primary ACK |
| `WAIT`/cơ chế chờ replica phù hợp | Có thể tăng mức xác nhận đã truyền ghi tới replica theo điều kiện | Đảm bảo quorum consensus hoặc fsync tất cả replica |
| Backup riêng | Có đường khôi phục dữ liệu lịch sử ở mốc backup | Không cần thử restore hoặc không có RPO gap |
| `MAXLEN`/`XTRIM` | Giảm bộ nhớ và dữ liệu cũ | Entry chưa ACK sẽ tự được giữ lại vô hạn |

Điều này quan trọng nếu ứng dụng xem Stream là hàng đợi duy nhất cho nghiệp vụ giá trị cao. **Publisher có thể nhận ID trả về từ `XADD`, nhưng nếu Redis primary mất ngay sau đó và replica chưa nhận bản ghi, sự kiện vẫn có thể biến mất** theo failure model và cấu hình.

### 10.1. Không có transaction nguyên tử giữa MongoDB và Redis

Ứng dụng Java tạo order trong MongoDB, sau đó gọi `XADD`:

```text
MongoDB: insert order -> commit
Java:    crash trước XADD
Redis:   không hề có event
```

Nếu đảo thứ tự:

```text
Redis:   XADD event -> thành công
MongoDB: insert order -> thất bại
Worker:  nhận event cho order chưa tồn tại
```

Hai lỗi này **không được sửa chỉ bằng đổi Pub/Sub thành Streams**. Nếu MongoDB là source of truth, một phương án thường dùng:

1. Ghi order và **outbox record** trong cùng MongoDB transaction khi cần atomicity nhiều document.
2. Worker đọc outbox, gửi `XADD` với `eventId` ổn định.
3. Nếu timeout sau `XADD`, worker có thể gửi lại; Stream có thể có **hai entry** cùng `eventId`.
4. Consumer lưu dedupe theo `eventId` cùng business effect tại sink khi có thể.
5. Chỉ đánh dấu outbox đã gửi theo chính sách; có thể retry khi outcome chưa rõ.

Đây là mô hình **at-least-once transport + idempotent processing**, không phải exactly-once qua toàn bộ MongoDB–Redis–consumer.

### 10.2. Timeout sau XADD có nguy cơ ghi trùng

```text
Producer -> XADD orders:events * eventId evt-104 ...
Redis    -> đã thêm entry 1795920000000-0
Network  -> mất response
Producer -> timeout, không biết ID
Producer -> retry XADD * với cùng eventId evt-104
Redis    -> có thể thêm entry ID khác 1795920000100-0
```

`XADD *` không tự nhận diện `eventId` trùng; stream ID mới là một bản ghi mới. Cần có semantic dedupe/operation ledger ở producer nếu có thể, hoặc consumer dedupe. Một SETNX marker rời lẻ khỏi `XADD` có cửa sổ mất dữ liệu nếu crash giữa hai lệnh; nếu thiết kế Lua cho hai key trong Redis Cluster cần cùng hash slot, và vẫn phải xét durability khi failover.

## 11. Java với Lettuce: producer và consumer group

Ví dụ dùng **Lettuce sync API** trong ứng dụng Java. Các loại/overload có thể khác theo version Lettuce; mã là mẫu logic để triển khai cùng dependency/version phù hợp. Không hardcode Redis password; connection, TLS, timeout và pool cần thiết kế theo môi trường.

### 11.1. Producer: tạo entry với eventId ổn định

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.util.Map;

// connection: StatefulRedisConnection<String, String>
// đã được quản lý và kết nối tới Redis phù hợp.
RedisCommands<String, String> redis = connection.sync();

String stream = "orders:events";
String eventId = "evt-104";

String streamId = redis.xadd(stream, Map.of(
    "eventId", eventId,
    "type", "OrderCreated",
    "orderId", "ord-104",
    "schemaVer", "1",
    "occurredAt", Instant.now().toString()
));

System.out.println("Redis stream ID = " + streamId);
```

`eventId` là định danh nghiệp vụ, không nhất thiết trùng ID Redis trả về. Chỉ gọi `xadd` xong không có nghĩa event đã được email worker xử lý hoặc đã bền qua mọi failover. Nếu `xadd` timeout, không tạo `eventId` mới; phải dùng cùng ID cho attempt tiếp theo để consumer có thể dedupe.

### 11.2. Khởi tạo group bằng redis-cli trước khi deploy worker

```redis
XGROUP CREATE orders:events email-workers 0-0 MKSTREAM
```

Trong sản phẩm thật, bước này thuộc deployment/migration. Worker không nên tự `XGROUP DESTROY` rồi tạo mới khi startup vì làm mất trạng thái tiến độ và PEL cũ. Nếu đã tồn tại group, xử lý riêng `BUSYGROUP` theo kế hoạch thay vì bỏ qua mọi lỗi.

### 11.3. Worker: đọc, commit business effect, ACK

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.List;
import java.util.Map;

String stream = "orders:events";
String group = "email-workers";
String consumerName = "email-01";

// Nên dùng dedicated connection cho blocking read,
// không chia sẻ tùy tiện với các lệnh latency-sensitive.
RedisCommands<String, String> redis = connection.sync();

List<StreamMessage<String, String>> batch = redis.xreadgroup(
    Consumer.from(group, consumerName),
    XReadArgs.Builder.count(10).block(Duration.ofSeconds(2)),
    StreamOffset.lastConsumed(stream)
);

if (batch != null) {
    for (StreamMessage<String, String> entry : batch) {
        Map<String, String> fields = entry.getBody();
        String eventId = fields.get("eventId");

        try {
            // Helper ứng dụng: validate schema, tenant và id.
            validateEvent(fields);

            // Phải idempotent theo eventId; commit trước XACK.
            // Nếu sink nằm ngoài Redis, dedupe + effect
            // nên thuộc cùng transaction boundary của sink.
            processingService.applyIdempotently(eventId, fields);

            Long acked = redis.xack(
                stream, group, entry.getId()
            );
            if (acked == null || acked != 1L) {
                recordUnexpectedAck(entry.getId(), acked);
            }
        } catch (Exception error) {
            // Không ACK khi chưa biết effect thành công.
            // Ghi metric/log đã khử dữ liệu nhạy cảm;
            // recovery sẽ đọc lại pending phù hợp.
            recordProcessingFailure(entry.getId(), error);
        }
    }
}
```

`connection`, `processingService`, `validateEvent`, `recordUnexpectedAck` và `recordProcessingFailure` là thành phần ứng dụng/metric helper, không phải API có sẵn. Mã này trình bày **một lần poll**; ứng dụng thực tế cần vòng đời worker, shutdown, backoff, kiểm soát concurrency và xử lý riêng message poison.

**Bẫy timeout ở XACK:** Nếu effect đã commit và `xack` timeout, đừng gọi lại business effect chỉ để “chắc ăn”. Khi message được giao lại, `applyIdempotently` nhận ra `eventId` đã xử lý, rồi worker ACK lại; không coi timeout là bằng chứng ACK chưa chạy.

### 11.4. Mô hình idempotent sink

Ví dụ conceptual pseudo-code cho sink MongoDB:

```java
void applyIdempotently(String eventId, Map<String, String> event) {
    // Pseudocode: MongoDB transaction hoặc thiết kế
    // atomic ở cùng một document/aggregate.
    repository.inTransaction(() -> {
        if (repository.processedEvents().exists(eventId)) {
            return; // Event đã áp dụng -> no-op.
        }
        repository.applyBusinessEffect(event);
        repository.processedEvents().insertUnique(eventId);
    });
}
```

Đây là **pseudocode**, không phải method của Spring Data. **Đọc exists rồi ghi marker riêng lẻ không an toàn** nếu nhiều worker cùng xử lý một event; phải có unique constraint, transaction/CAS phù hợp và xử lý duplicate race. Nếu sink là API thanh toán bên ngoài, cần idempotency key của provider hoặc quy trình tra cứu/đối soát, không thể bao mọi side effect trong MongoDB transaction.

### 11.5. Spring Data Redis: những khái niệm tương đương

Nếu dùng Spring Data Redis thay Lettuce trực tiếp, các khái niệm tương đương gồm `RedisTemplate.opsForStream()`, `StreamRecords`, `ReadOffset`, `Consumer`, `StreamReadOptions`, `acknowledge` và `StreamMessageListenerContainer`. Cần chọn cấu hình serializer và container phù hợp. Không giả định `StreamMessageListenerContainer` tự cung cấp exactly-once effect, dedupe, hay transaction giữa MongoDB và Redis; những cam kết này vẫn thuộc thiết kế nghiệp vụ.

## 12. Thu hồi pending và cân bằng lại consumer: quy trình vận hành

Một hệ worker production cần **hai luồng**:

- **Normal path:** đọc entry mới bằng `XREADGROUP ... >`.
- **Recovery path:** định kỳ kiểm tra `XPENDING`, đọc pending của consumer cũ hoặc `XAUTOCLAIM` khi entry idle quá lâu.

```mermaid
flowchart TD
    A["Worker start"] --> B["Kiểm tra group + kết nối"]
    B --> C{"Có pending cần thu hồi?"}
    C -->|Có| D["XAUTOCLAIM với min-idle-time"]
    D --> E["Validate + process idempotent"]
    C -->|Không| F["XREADGROUP ... >"]
    F --> E
    E --> G{"Business effect đã commit?"}
    G -->|Có| H["XACK"]
    G -->|Chưa/không rõ| I["Giữ pending, retry/backoff/quarantine"]
    H --> C
    I --> C
```

### 12.1. Những điều phải kiểm soát khi reclaim

- Chọn `min-idle-time` không quá thấp để tránh hai worker đồng thời xử lý effect của cùng event.
- Chọn batch `COUNT` và giới hạn số message đang xử lý để tránh tạo thêm backlog trong chính worker.
- Theo dõi delivery attempts, phân biệt lỗi transient với poison.
- Không chỉ “claim hết pending” rồi mặc định mỗi entry còn nguyên payload; `XTRIM`/`XDEL` có thể làm mất payload.
- Nếu consumer tự đọc pending cũ và new events, chọn thứ tự recovery hợp lý để không starvation; một worker chỉ đọc lịch sử có thể không bao giờ nhận new entry khi backlog tăng liên tục.
- Với workload cần thứ tự **nghiêm ngặt theo một aggregate**, concurrent consumers trong một group có thể làm thay đổi thứ tự hoàn tất; cần partition theo key hoặc điều phối tại sink.

### 12.2. Thứ tự nhận, thứ tự xử lý và thứ tự ACK

Stream IDs tăng không có nghĩa **side effects hoàn tất theo thứ tự tăng**. Worker A có thể nhận entry 1000-0 rồi chậm; worker B nhận 1001-0 và hoàn tất trước. Nếu business invariant đòi `OrderCreated` trước `OrderPaid`, consumer phải kiểm tra `aggregateVersion`/trạng thái, defer event đến sau hoặc thiết kế routing/serialization theo aggregate. Không để một event đến trước vô tình ghi lùi trạng thái.

## 13. Giám sát: backlog, PEL, lag, memory và failure

Các lệnh vận hành:

```redis
XLEN orders:events
XINFO STREAM orders:events
XINFO GROUPS orders:events
XINFO CONSUMERS orders:events email-workers
XPENDING orders:events email-workers
MEMORY USAGE orders:events
INFO memory
INFO persistence
```

### 13.1. Không dùng XLEN để suy ra group đã xử lý bao nhiêu

`XLEN` là số entry hiện còn trong Stream. Một Stream có thể có 100.000 entry và email group đã ACK tất cả; `XLEN` vẫn cao nếu chưa trim. Ngược lại, một Stream có thể chỉ còn 100 entry do trim nhưng email group vẫn còn hàng nghìn pending IDs cũ không có payload. Cần đọc **XINFO GROUPS**, **XPENDING**, retention và consumer metrics cùng nhau.

`lag`/`entries-read` trong `XINFO GROUPS` (ở phiên bản hỗ trợ) có ý nghĩa theo trạng thái group và tracking của Redis; có thể không xác định hoặc bị ảnh hưởng khi history bị xóa, thay ID nhóm hoặc trim. Không biến chúng thành “exact count of unprocessed business events” mà không kiểm chứng semantics.

### 13.2. Những metrics hữu ích ở tầng Java

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `producer_xadd_latency_p95/p99` | Client mất bao lâu để ghi entry | Không chứng minh worker đã xử lý |
| `consumer_end_to_end_lag` | Khoảng từ event time/ingest tới effect | Cần thống nhất nguồn thời gian, tránh clock skew |
| `pending_count`/`pending_oldest_idle` | Backlog chưa ACK | Không đồng nghĩa mỗi pending đều còn payload |
| `group_lag` | Khoảng cách tiến độ group theo Redis | Có thể thay đổi semantics khi trim/delete |
| `processing_attempts` | Số lần worker cố xử lý | Không đồng nhất với delivery count của PEL |
| `dedupe_hits` | Message đã có effect trước đó | Tăng đột biến có thể do crash/reclaim/replay |
| `poison_events`/`dlq_size` | Event không thể xử lý theo policy | Cần alert và quy trình xử lý thủ công |
| `trimmed_unprocessed_risk` | Số entry có nguy cơ bị trim trước khi xử lý | Dựa trên retention và tốc độ group |
| `redis_memory_used`/`evictions` | Áp lực RAM và policy eviction | Stream là nguồn dữ liệu quan trọng thì phải đánh giá eviction |
| `persistence_failures`/`replication_lag` | Khả năng phục hồi/failover | Không được bỏ qua khi cam kết không mất event |

Không đưa raw `eventId`, `userId`, key Redis có dữ liệu cá nhân hoặc payload vào metric labels độ phân giải cao. Logs cho phép tra cứu theo operation ID nhưng phải giới hạn truy cập và ẩn PII/credentials.

## 14. Redis Cluster, keys và tính nguyên tử

### 14.1. Stream trên Redis Cluster

Một Stream là một Redis key, đặt tại **một hash slot**. Lệnh thao tác với một key Stream có thể route tới node sở hữu slot đó; Redis Cluster không tự phân tán **một Stream key duy nhất** trên toàn cụm để tăng throughput vô hạn.

Muốn phân tán workload, có thể dùng nhiều Stream keys:

```text
orders:events:0
orders:events:1
orders:events:2
...
orders:events:15
```

Partition theo `orderId`/`tenantId` một cách xác định để giữ cùng aggregate vào cùng stream khi cần. Nhưng nhiều Stream keys cần nhóm, consumer coordination và monitoring riêng; không có global order tự nhiên xuyên 16 keys.

### 14.2. Multi-key transaction và hash tag

Nếu cần Lua script hoặc transaction Redis thao tác nhiều key, trong Cluster các key phải tuân thủ **cùng hash slot** đối với lệnh dạng multi-key:

```text
orders:{tenant-a}:events
orders:{tenant-a}:dlq
orders:{tenant-a}:dedupe
```

Hash tag trong ngoặc nhọn có thể đặt các key liên quan vào cùng slot. Tuy nhiên dồn mọi sự kiện của tenant lớn vào một slot có thể gây hotspot; đừng dùng hash tag để né hạn chế cross-slot mà không đánh giá phân phối tải.

**Atomicity của một Redis script không tương đương atomicity MongoDB + Redis + Cassandra + Neo4j**. Cũng không tự tạo rollback toàn bộ nếu một lệnh bên trong script lỗi runtime sau các ghi trước đó. Phải chọn transaction boundary theo business invariant.

## 15. Bảo mật, schema và vòng đời event

Mỗi entry không chỉ có payload; nó có **hợp đồng dữ liệu**:

```json
{
  "eventId": "evt-104",
  "type": "OrderPaid",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "aggregateId": "ord-104",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T10:00:00Z",
  "correlationId": "req-54"
}
```

Một số quy tắc:

1. **Version hóa schema:** Consumer biết cách đọc `schemaVersion` và phân biệt optional/missing field, string/number/time.
2. **Không tin nội dung message là đã authorized:** Nếu event được đưa vào bởi thành phần không đáng tin cậy, validate tenant, quyền, signature/nguồn và miền giá trị trước business effect.
3. **Tránh PII/secret trong Stream:** Stream có thể tồn tại lâu, bị đọc lại bởi nhiều group, nằm trong RDB/AOF/backup và logs.
4. **Không gửi message quá lớn:** XADD payload lớn tăng memory, network, replication và chi phí recovery; có thể lưu payload trong source of truth và chỉ gửi ID/reference.
5. **ACL phân quyền:** Producer chỉ có quyền thêm ở keys thích hợp; consumer được đọc/ACK group theo phạm vi; admin operations `XTRIM`/`XGROUP DESTROY` cần kiểm soát.
6. **Retention theo nhóm chậm nhất:** Không xóa lịch sử sớm hơn nhu cầu backfill hoặc window phục hồi được thỏa thuận.
7. **Dữ liệu cá nhân cần xóa:** Không chỉ xóa MongoDB record rồi quên Stream, AOF, replica, backup và DLQ; cần chính sách retention/erasure theo hệ thống.
8. **Source of truth rõ ràng:** Đừng để event payload trở thành nguồn sự thật duy nhất của số dư/đơn hàng nếu retention và durability Redis không đáp ứng.

## 16. Kiểm thử hành vi với Redis thật

Không thể chứng minh delivery guarantee chỉ bằng mock `RedisCommands`. Cần test với Redis test instance/cluster được phép và fault injection có kiểm soát.

| Kịch bản | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Pub/Sub khi subscriber offline | `PUBLISH` trước khi `SUBSCRIBE` | Subscriber không tự đọc được event cũ |
| Stream khi consumer offline | `XADD` trước khi start worker | Có thể đọc entry từ lịch sử khi còn retention |
| Tạo group `0-0` | Stream đã có 10 entry | Group nhận lịch sử theo phạm vi được giữ |
| Tạo group `$` | Stream đã có 10 entry rồi tạo group | Group không nhận 10 entry cũ như new message |
| Hai consumer cùng group | Gửi 100 entry | Entry mới được chia cho consumer, không kỳ vọng broadcast tới mỗi consumer |
| Hai group độc lập | `email-workers` và `analytics-workers` | Mỗi group có tiến độ/PEL riêng |
| Crash trước business commit | Worker nhận nhưng chết | Message còn pending để recover, effect chưa xác nhận |
| Crash sau business commit, trước ACK | Cố ý tắt worker ngay trước XACK | Redelivery + dedupe không áp effect lần hai |
| XACK trước business commit | Test phản ví dụ | Có thể mất xử lý; không dùng pattern này |
| Reclaim chậm | Worker A chạy lâu hơn min idle | Có thể xử lý song song; idempotency bảo vệ |
| Message hỏng | Thiếu `eventId`/schema | Quarantine/DLQ, không retry vô hạn |
| XADD timeout sau commit | Chặn response ở proxy | Hai entry có thể cùng eventId; consumer dedupe |
| XACK timeout | ACK thực sự chạy nhưng client timeout | Không nhân đôi effect khi eventual redelivery |
| Trim khi group lag | Tạo backlog, XTRIM trước khi nhận | Nhận diện payload bị mất; không coi PEL cứu được |
| PEL có ID mất payload | XDEL/XTRIM entry pending rồi recover | Handler biết thiếu payload và có chiến lược backfill |
| Redis primary failover | Ghi rồi gây lỗi trong staging | Đo mất entry/PEL/ACK theo AOF, replica lag và setup |
| TTL/eviction | Cấu hình keyspace theo policy | Không mất Stream cần thiết ngoài hợp đồng |
| Nhiều keys trong Cluster | Thử multi-key khác slot | Nhận diện CROSSSLOT, điều chỉnh topology |
| Throughput và latency | Tăng ingress, chậm sink, nhiều groups | PEL/memory/lag nằm dưới ngân sách SLO |

### 16.1. Kịch bản fault injection điển hình

```text
Given:
  stream = orders:events
  group = email-workers
  eventId = evt-104
  source DB có đúng một OrderCreated evt-104

When:
  Worker A XREADGROUP nhận entry E1
  Worker A commit business effect
  Proxy chặn response của XACK hoặc kill worker trước XACK
  Worker B reclaim E1 sau min-idle-time
  Worker B gọi applyIdempotently(evt-104)

Then:
  businessEffectCount(evt-104) == 1
  dedupeRecord(evt-104) tồn tại
  E1 cuối cùng được ACK hoặc báo lỗi rõ ràng
  không có pending vô hạn không được phát hiện
  không phụ thuộc vào entryId để định danh event nghiệp vụ
```

Nếu effect là gửi email qua một nhà cung cấp không hỗ trợ idempotency/reconciliation, đừng khẳng định kết quả “đúng một email” chắc chắn có thể được bảo đảm. Test cần phản ánh failure contract thực tế.

## 17. Bài tập thực hành: hệ thống OrderCreated và OrderPaid

**Bối cảnh:** Một hệ Java ghi đơn hàng trong MongoDB, cập nhật Redis cache, lưu sự kiện analytics và graph quan hệ bằng Cassandra/Neo4j. Hai worker cần xử lý mọi order event:

- `email-workers` gồm ba instance chia nhau gửi email.
- `analytics-workers` gồm hai instance chia nhau ghi thống kê.
- MongoDB là nguồn sự thật của trạng thái đơn và outbox.
- Redis Stream là tầng vận chuyển có retention mục tiêu; ứng dụng phải sống sót khi một worker dừng.

### Bài tập A — Chọn Pub/Sub hay Stream

Với các tình huống “thông báo badge người dùng đang online”, “gửi email xác nhận đơn”, “cập nhật cache có thể tái dựng”, “tạo financial ledger”, hãy chọn Pub/Sub, Stream hoặc nguồn sự thật/outbox khác. Giải thích **tại sao subscriber offline thay đổi lựa chọn** và điều kiện nào khiến Stream vẫn chưa đủ.

### Bài tập B — Cấu hình Stream và group

Viết lệnh:

1. `XADD` hai event có `eventId` và `schemaVersion`.
2. `XRANGE` lấy lịch sử và `XREVRANGE` lấy ba event mới nhất.
3. `XGROUP CREATE` cho hai group từ `0-0`, rồi giải thích điều gì khác nếu dùng `$`.
4. `XREADGROUP ... >` cho hai consumer trong `email-workers`; quan sát các entry nhận được.
5. `XPENDING` trước/sau `XACK`, phân biệt XACK và XDEL.
6. `XAUTOCLAIM` khi một consumer đã chết, và xử lý cursor kết quả.

### Bài tập C — Java Lettuce và idempotency

Viết producer/worker từ ví dụ:

- Producer giữ `eventId` ổn định nếu `XADD` timeout.
- Consumer kiểm tra payload schema, tenant và ID.
- Sink dùng unique marker/CAS/transaction phù hợp để effect không chạy hai lần.
- Worker ACK **sau** khi business effect đã được xác nhận.
- Thêm recovery job, retry budget, message poison và DLQ.
- Giải thích vì sao multi-key Lua/`MULTI` không giúp MongoDB order và Redis Stream commit cùng nhau.

### Bài tập D — Dung lượng và giữ lịch sử

Giả định ingress đạt 800 event/giây, worker có thể mất kết nối 90 phút. Tính **tối thiểu số entry có thể phát sinh trong cửa sổ đó**, rồi đánh giá vì sao `MAXLEN ~ 100000` là không đủ. Bổ sung burst factor, các group chạy chậm, overhead của PEL, giới hạn RAM, chính sách failover/backup và cảnh báo trước khi payload bị trim.

### Bài tập E — Kiểm thử mất ACK và failover

Thiết kế test: worker commit effect rồi crash trước XACK; producer XADD thành công nhưng mất response; group chậm bị trim; Redis failover xảy ra sau khi producer nhận ACK. Với mỗi test, nêu **trạng thái dữ liệu hợp lệ**, điều không thể cam kết tuyệt đối và phép đối soát từ MongoDB source of truth.

**Tiêu chí chấm:** Lời giải không chỉ gọi được `XADD`/`XREADGROUP`, mà phải xác định **ngữ nghĩa phát lại, group progress, retention, pending recovery, idempotency, durability/failover và cách giữ invariant của business effect**.

## 18. Checklist đưa Redis Streams vào production

- [ ] Đã phân biệt Pub/Sub chuyển tiếp trực tiếp và Streams lưu entry theo ID.
- [ ] Đã xác định nhu cầu replay khi consumer offline, số nhóm độc lập và cách chia tải giữa consumer.
- [ ] Stream fields có `eventId`, schemaVersion, aggregateId và metadata cần thiết; không phụ thuộc vào Stream ID như business event ID.
- [ ] Consumer group được tạo với `0-0` hoặc `$` theo chủ đích; không reset group tùy tiện khi deploy.
- [ ] Worker dùng `XREADGROUP ... >` để nhận entry mới và có nhánh xử lý pending/reclaim.
- [ ] Business effect được commit hoặc xác minh trước `XACK`; redelivery không tạo duplicate effect.
- [ ] Có idempotency tại sink, xử lý timeout sau XADD/XACK, conflict và kết quả chưa xác định.
- [ ] Có `XPENDING`/`XINFO` và `XAUTOCLAIM` theo threshold hợp lý; không nhầm idle với worker chết.
- [ ] Có DLQ/quarantine, retry có giới hạn, schema validation và alert poison message.
- [ ] `XACK` được phân biệt với `XDEL`/`XTRIM`; không trim payload chưa được xử lý theo retention policy.
- [ ] Retention đủ cho mức ingress, burst, outage window, nhóm chậm và backfill.
- [ ] Redis persistence/AOF/RDB, replica placement, failover, backup/RPO được kiểm chứng; không đồng nhất ACK với không mất dữ liệu.
- [ ] Multi-key trong Redis Cluster tuân thủ hash slot; tránh hot key/slot khi shard nhiều Streams.
- [ ] Không giả định transaction MongoDB/Cassandra/Neo4j commit atomically với Redis XADD.
- [ ] Outbox/source of truth và eventId ổn định khi xử lý sự kiện giá trị cao hoặc cần phục hồi.
- [ ] Theo dõi publish/processing latency, group lag, PEL, dedupe hits, DLQ, memory, persistence và replica lag.
- [ ] Không đưa dữ liệu nhạy cảm vào payload/log/metrics thiếu kiểm soát; có ACL và retention rõ.
- [ ] Đã test worker crash, ACK mất, publisher timeout, reclaim quá sớm, entry trim và failover trên staging.
- [ ] Thứ tự xử lý trên nhiều consumer không được coi là thứ tự business trừ khi đã thiết kế/kiểm chứng.

**Tiêu chí hoàn thành:** Redis Pub/Sub thích hợp khi message chỉ cần tới những subscriber đang hoạt động và **bỏ lỡ có thể chấp nhận**. Redis Streams thích hợp khi cần **lưu entry, đọc lại, group progress, ACK và khôi phục pending** trong phạm vi Redis còn giữ dữ liệu. Nhưng hệ thống chỉ thật sự đáng tin khi ứng dụng Java định nghĩa rõ **nguồn sự thật, retention, mức durability, idempotency, ranh giới ACK và cách phục hồi sau mất kết nối/failover**. Streams giúp xử lý message có trạng thái; nó **không tự tạo exactly-once business effect hoặc transaction xuyên nhiều kho dữ liệu**.

