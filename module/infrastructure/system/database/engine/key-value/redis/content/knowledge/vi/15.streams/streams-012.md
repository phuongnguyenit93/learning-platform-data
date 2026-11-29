# Khôi phục máy khách tiêu thụ, xử lý lỗi và thông điệp không xử lý được trong Redis Streams

Một dịch vụ tiêu thụ sự kiện (consumer) có thể dừng đột ngột vì mất kết nối, hết bộ nhớ, deploy phiên bản mới, timeout khi gọi hệ thống bên ngoài hoặc dữ liệu đầu vào không hợp lệ. Nếu ứng dụng dùng Redis Streams làm hàng đợi, câu hỏi quan trọng không chỉ là **làm sao đọc thông điệp mới**, mà còn là: **ai đang giữ thông điệp chưa xác nhận, làm sao nhận lại, khi nào nên thử lại và phải làm gì với thông điệp không thể xử lý?**

Bài học thuộc chương **Streams** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung tập trung vào quy trình phục hồi consumer, xử lý lỗi tạm thời, thông điệp “độc” (*poison message*), hàng đợi thông điệp lỗi (*dead-letter queue/stream – DLQ*) và tính nhất quán giữa Redis với ứng dụng Java. Các nguyên tắc về TTL, retention, replication, clustering và vận hành Redis đều ảnh hưởng đến độ tin cậy của hệ thống này.

**Sau bài học, bạn có thể:**

1. Giải thích `XREADGROUP`, `XACK`, **Pending Entries List (PEL)**, `XPENDING` và sự khác nhau giữa thông điệp mới với thông điệp đã giao nhưng chưa ACK.
2. Khôi phục thông điệp thuộc **chính consumer cũ** và nhận lại thông điệp bị bỏ lại bởi **consumer khác** bằng `XAUTOCLAIM`/`XCLAIM`.
3. Xây chính sách retry với idle threshold, backoff, ngân sách thử lại và xử lý kết quả trùng lặp.
4. Phân loại lỗi tạm thời, lỗi vĩnh viễn, thông điệp không thể giải mã và dữ liệu đã bị trim.
5. Thiết kế DLQ sao cho không ACK quá sớm, hiểu giới hạn của Redis transaction và Redis Cluster.
6. Triển khai vòng xử lý Java có shutdown, logging, metric và kiểm tra thực tế bằng `redis-cli`.

## 1. Từ XADD đến XACK: vòng đời một thông điệp

Redis Stream là chuỗi entry có **ID tăng dần**, mỗi entry chứa các cặp field–value. Producer thêm entry bằng `XADD`, consumer đọc qua `XREAD` hoặc `XREADGROUP`. Khi dùng **consumer group**, Redis duy trì trạng thái giao việc riêng của từng nhóm.

```mermaid
flowchart LR
    Producer["Producer"] -->|"XADD"| Stream["Stream: dữ liệu entry"]
    Stream -->|"XREADGROUP ... >"| Worker["Consumer đang xử lý"]
    Worker -->|"Giao nhưng chưa ACK"| Pending["PEL của consumer group"]
    Worker -->|"Thành công: XACK"| Ack["Xóa trạng thái pending"]
    Pending -->|"Timeout/crash: XAUTOCLAIM"| Rescue["Consumer phục hồi"]
    Rescue -->|"Xử lý thành công: XACK"| Ack
    Rescue -->|"Không thể xử lý"| DLQ["Dead-letter Stream"]
```

Một luồng xử lý chuẩn:

1. Producer thêm `XADD events:orders * eventId ...`.
2. Consumer gọi `XREADGROUP GROUP orders-group worker-a STREAMS events:orders >`.
3. Redis giao entry cho worker, ghi nhận thông điệp vào **PEL của nhóm**, có owner là `worker-a`.
4. Worker kiểm tra dữ liệu, thực thi nghiệp vụ (ví dụ ghi vào cơ sở dữ liệu).
5. **Chỉ sau khi tác động nghiệp vụ được lưu thành công**, worker gọi `XACK events:orders orders-group <entry-id>`.
6. `XACK` xóa entry khỏi **PEL**, không mặc định xóa entry khỏi **Stream**.

**Phân biệt ba lớp trạng thái:**

| Lớp | Theo dõi điều gì? | Lệnh liên quan |
| --- | --- | --- |
| **Dữ liệu Stream** | Entry còn được lưu hay đã bị xóa/trim | `XADD`, `XRANGE`, `XLEN`, `XDEL`, `XTRIM` |
| **Trạng thái consumer group** | Entry đã giao, cursor giao việc, pending và owner | `XGROUP`, `XREADGROUP`, `XPENDING`, `XINFO` |
| **Kết quả nghiệp vụ** | Đơn hàng/sự kiện đã thực sự xử lý thành công chưa | Transaction DB, idempotency key, audit/outbox |

Không lớp nào tự thay thế hoàn toàn hai lớp còn lại. `XLEN` lớn không nhất thiết là backlog chưa xử lý; `XACK` thành công cũng không chứng minh rằng ghi cơ sở dữ liệu đã commit nếu ứng dụng ACK sai thời điểm.

## 2. Tạo consumer group và đọc thông điệp mới

Cú pháp thường gặp:

```text
XGROUP CREATE stream group 0 MKSTREAM
XREADGROUP GROUP group consumer COUNT n BLOCK milliseconds STREAMS stream >
XACK stream group id [id ...]
```

Giải thích:

- `0` trong `XGROUP CREATE ... 0` cho phép nhóm đọc những entry hiện có từ đầu Stream; `$` sẽ bắt đầu từ ID cuối hiện tại, phù hợp khi **chỉ** quan tâm entry mới trong tương lai.
- `MKSTREAM` cho phép tạo một Stream trống nếu key chưa có.
- `consumer` là định danh worker trong **group**; chọn tên có ý nghĩa và quản lý vòng đời.
- `>` trong `XREADGROUP` là yêu cầu **những entry chưa được giao cho consumer nào trong group**.
- `COUNT n` giới hạn số entry yêu cầu mỗi lần đọc, không nhất thiết đủ n.
- `BLOCK milliseconds` chờ entry mới khi chưa có; `BLOCK 0` có nghĩa chờ không giới hạn thời gian do Redis đặt ra.

Ví dụ chạy trên Redis lab:

```bash
redis-cli DEL lab:stream:recover:main
redis-cli XGROUP CREATE lab:stream:recover:main jobs 0 MKSTREAM
redis-cli XADD lab:stream:recover:main 1000-0 eventId evt-a type PAYMENT_RECEIVED orderId 42
redis-cli XADD lab:stream:recover:main 1001-0 eventId evt-b type ORDER_PACKED orderId 42
redis-cli XREADGROUP GROUP jobs worker-a COUNT 2 STREAMS lab:stream:recover:main '>'
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XLEN lab:stream:recover:main
```

Lệnh đọc trả hai entry (ID `1000-0` và `1001-0`). Cả hai đã được giao cho `worker-a` nhưng **vẫn đang pending** nếu chưa gọi `XACK`. `XLEN` vẫn trả **2**, vì đọc không xóa dữ liệu của Stream.

**Lưu ý lab:** `XGROUP CREATE` sẽ báo `BUSYGROUP` nếu nhóm đã tồn tại. Trong ứng dụng thật, bước bootstrap cần xử lý trường hợp nhóm có sẵn một cách idempotent; không tự động `DEL` Stream production mỗi lần khởi động.

## 3. Pending Entries List (PEL) là gì?

**PEL** ghi lại các ID entry **đã được giao cho consumer trong group nhưng chưa được ACK**. Mỗi entry pending liên kết với owner, thời điểm idle và số lần được giao/được yêu cầu lại theo ngữ nghĩa Redis.

Một Stream có nhiều consumer group thì **mỗi nhóm có trạng thái pending riêng**. Entry `1000-0` có thể đã ACK ở nhóm `analytics` nhưng vẫn pending ở nhóm `billing`.

| Trạng thái khái niệm | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| Chưa từng giao trong group | Entry có thể được đọc bằng `>` | `XREADGROUP ... >`, thông tin group |
| Đã giao, chưa ACK | Có một bản ghi trong PEL | `XPENDING` |
| Đã ACK | ID không còn trong PEL của group | `XPENDING` không liệt kê ID đó |
| Đã xóa/trim khỏi Stream | Payload có thể không còn, dù metadata pending còn tùy tình huống/phiên bản | `XRANGE`, `XPENDING`, `XAUTOCLAIM` |

**PEL không phải một queue thứ hai lưu bản sao đầy đủ của payload**. Nó theo dõi thông tin giao việc, tham chiếu đến entry trong Stream. Nếu entry gốc bị xóa/trim, không thể luôn khôi phục payload chỉ từ PEL.

### 3.1. XPENDING dạng tổng quan

```bash
redis-cli XPENDING lab:stream:recover:main jobs
```

Phản hồi tóm tắt thường gồm số lượng pending, ID nhỏ/lớn nhất trong PEL và số lượng pending theo consumer. Hình thức hiển thị tùy RESP/client. Nếu chưa có pending, tổng số là 0.

### 3.2. XPENDING dạng chi tiết

```bash
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

Mỗi phần tử trong kết quả chi tiết thường có:

1. **Entry ID**.
2. **Consumer owner**.
3. **Idle time** tính bằng mili giây.
4. **Delivery count** (số lần Redis ghi nhận phân phối/đọc lại theo quy tắc lệnh).

`idle` đo khoảng thời gian không có hoạt động giao/claim liên quan entry, **không phải thời gian CPU đã chạy xử lý job**. `delivery count` cũng không phải số lần nghiệp vụ thật sự đã thất bại: một consumer đọc lại pending vì muốn kiểm tra có thể làm số đếm thay đổi.

### 3.3. Lọc pending theo thời gian idle

```bash
redis-cli XPENDING lab:stream:recover:main jobs IDLE 30000 - + 10
```

Lệnh này hỗ trợ tìm các entry idle từ khoảng 30.000 ms (30 giây) trở lên theo ngữ nghĩa lệnh. Trong hệ thống lớn, nên giới hạn số entry trả và phân trang theo ID thay vì tải cả PEL lên JVM.

## 4. Khởi động lại đúng consumer cũ: đọc lại pending của chính mình

Giả sử `worker-a` đã nhận `1000-0` và `1001-0` nhưng tiến trình dừng trước khi ACK. Nếu ứng dụng khởi động lại với **cùng tên consumer `worker-a`**, nó có thể đọc lại lịch sử pending của mình:

```text
XREADGROUP GROUP jobs worker-a STREAMS lab:stream:recover:main 0
```

Phân biệt:

| Stream ID truyền cho XREADGROUP | Ngữ nghĩa |
| --- | --- |
| `>` | Nhận **entry mới chưa được giao** trong group |
| `0` hoặc `0-0` | Duyệt **entry đang pending thuộc chính consumer đó**, với ID lớn hơn mốc cung cấp |
| Một ID pending cụ thể | Đọc tiếp các pending **của chính consumer** sau ID đó |

Điều quan trọng: **chỉ gọi `XREADGROUP ... >` khi restart có thể khiến pending cũ bị bỏ quên**. Lệnh `>` không tự ưu tiên lấy lại các entry đã giao trước đó.

### 4.1. Quy trình restart khi giữ nguyên consumer name

```mermaid
flowchart TD
    S["Consumer khởi động lại: worker-a"] --> P["Đọc pending của worker-a bằng XREADGROUP ... 0"]
    P --> E{"Còn pending của chính mình?"}
    E -->|Có| H["Xử lý theo idempotency và ACK sau commit"]
    H --> P
    E -->|Không| N["Bắt đầu XREADGROUP ... > cho entry mới"]
    N --> F{"Nhận entry?"}
    F -->|Có| H
    F -->|Không| W["Chờ hoặc kiểm tra tín hiệu dừng"]
    W --> N
```

Những điểm triển khai:

- Dùng tên consumer ổn định theo **vòng đời worker** nếu chiến lược phục hồi là đọc lại pending của chính worker đó.
- Khi đọc pending theo từng batch, phải cập nhật ID bắt đầu nếu cần phân trang để không mãi đọc lại cùng một entry mà chưa có tiến triển.
- Không ACK chỉ vì đã đọc được entry ở lần khởi động mới; vẫn cần xác nhận công việc đã hoàn thành hoặc trạng thái nghiệp vụ đã được ghi.
- Nếu worker cũ và worker mới vô tình cùng dùng một tên và chạy đồng thời, PEL không bảo đảm độc quyền xử lý ở tầng ứng dụng; cần quản lý lifecycle và idempotency.

**Thực hành trên dữ liệu phần 2:**

```bash
redis-cli XREADGROUP GROUP jobs worker-a COUNT 10 STREAMS lab:stream:recover:main 0
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

Hai entry vẫn nằm trong PEL cho đến khi ACK hoặc được xử lý theo cơ chế khác. Redis có thể tăng delivery count khi pending được đọc lại.

## 5. Consumer mới nhận job bị bỏ lại: XAUTOCLAIM

Trong hệ thống autoscaling/Kubernetes, tên consumer thường thay đổi khi pod bị thay thế. Consumer mới `worker-b` **không thể chỉ đọc bằng `XREADGROUP ... 0` để lấy pending của `worker-a`**. Muốn chuyển quyền sở hữu những entry đã idle, sử dụng **`XAUTOCLAIM`** (Redis 6.2+), hoặc `XCLAIM` cho những ID xác định.

Cú pháp:

```text
XAUTOCLAIM key group consumer min-idle-time start [COUNT count] [JUSTID]
```

Ý nghĩa:

- `key` và `group`: Stream và consumer group.
- `consumer`: worker **mới** nhận quyền sở hữu entry.
- `min-idle-time`: ngưỡng idle tối thiểu **mili giây** để đủ điều kiện claim.
- `start`: cursor ID bắt đầu quét PEL; thường bắt đầu bằng `0-0`.
- `COUNT`: gợi ý giới hạn số entry được claim/trả trong lần gọi.
- `JUSTID`: chỉ trả ID, không lấy payload; có tác động khác tới cách Redis cập nhật delivery counter.

### 5.1. Ví dụ claim entry chưa ACK

Tiếp tục dữ liệu lab đã giao cho `worker-a`:

```bash
# ACK một entry giả định đã xử lý xong.
redis-cli XACK lab:stream:recover:main jobs 1000-0

# Quan sát ID còn pending trước khi claim.
redis-cli XPENDING lab:stream:recover:main jobs - + 10

# Ngưỡng 0 chỉ dùng lab: cho phép claim ngay.
redis-cli XAUTOCLAIM lab:stream:recover:main jobs worker-b 0 0-0 COUNT 10
redis-cli XPENDING lab:stream:recover:main jobs - + 10
```

`worker-b` có thể nhận entry `1001-0`; owner trong PEL chuyển từ `worker-a` sang `worker-b`. **Trong production không dùng `min-idle-time=0` như một chiến lược mặc định**: worker cũ có thể vẫn đang xử lý và hai worker cùng thực hiện tác động nghiệp vụ.

Sau khi `worker-b` xử lý thành công:

```bash
redis-cli XACK lab:stream:recover:main jobs 1001-0
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XLEN lab:stream:recover:main
```

`XPENDING` sẽ không còn hai ID trên; `XLEN` vẫn là **2**, vì ACK không xóa payload Stream.

### 5.2. Đọc kết quả và cursor của XAUTOCLAIM

`XAUTOCLAIM` không chỉ trả một danh sách entry: nó trả **cursor tiếp theo** và các entry đã claim. Trong Redis 7.0+, phản hồi còn có thể chứa danh sách ID bị loại khỏi PEL vì entry gốc không còn tồn tại.

Pseudocode:

```text
cursor = "0-0"
do:
    nextCursor, claimedEntries, missingEntryIds = XAUTOCLAIM(
        stream, group, myConsumer, minIdleMs, cursor, COUNT 100
    )
    for each entry in claimedEntries:
        processIdempotently(entry)
        XACK stream group entry.id  # chỉ khi xử lý thành công
    if missingEntryIds is not empty:
        alertAndReconcile(missingEntryIds)
    cursor = nextCursor
while cursor != "0-0"
```

Đây là mô hình minh họa; trường `missingEntryIds` phụ thuộc phiên bản Redis. Khi cursor trở về `0-0`, vòng quét hiện tại kết thúc. **Không hiểu `COUNT 100` là luôn trả đúng 100 entry**; bộ quét có thể trả ít, hoặc trả rỗng nhưng cursor vẫn chưa kết thúc.

Để chạy định kỳ, worker cần một **vòng quét mới** sau khoảng nghỉ/chu kỳ phù hợp: những entry chưa đủ idle ở lượt trước có thể đủ điều kiện trong lượt sau.

### 5.3. XAUTOCLAIM không chứng minh consumer cũ đã chết

Một entry idle lâu có thể vì:

- Worker đã crash, mất kết nối hoặc bị kill.
- Worker vẫn sống nhưng đang gọi API bên ngoài quá chậm.
- Worker bị pause dài vì GC hoặc quá tải.
- Worker đã xử lý xong bên ngoài Redis, nhưng chưa kịp gọi `XACK`.

Vì vậy, `min-idle-time` phải phản ánh **thời gian xử lý thực tế và cơ chế heartbeat/lease**. Ngưỡng quá ngắn có thể dẫn tới xử lý song song cùng job; ngưỡng quá dài làm thời gian khôi phục chậm.

Nếu công việc chạy hàng chục phút, cần thiết kế cơ chế gia hạn quyền sở hữu hoặc lưu tiến độ riêng, thay vì chỉ cài claim threshold vài giây.

## 6. XCLAIM: nhận lại ID cụ thể

Khi đã biết ID nào cần chuyển owner, có thể dùng:

```text
XCLAIM key group consumer min-idle-time id [id ...]
```

Ví dụ:

```bash
# Trên Stream/PEL đã có pending tương ứng, dùng ngưỡng idle phù hợp.
redis-cli XCLAIM lab:stream:recover:main jobs worker-c 30000 1001-0
```

Nếu entry không còn pending hoặc chưa đạt ngưỡng idle, kết quả có thể rỗng; ví dụ trên sau bài lab đã ACK `1001-0` chỉ nhằm minh họa **cú pháp**, không tạo claim thành công.

`XCLAIM` phù hợp khi một tác vụ giám sát đã liệt kê ID qua `XPENDING` và muốn chuyển một tập ID cụ thể. `XAUTOCLAIM` tiện hơn cho worker phục hồi **tự tìm và claim** các entry đủ idle theo cursor.

| Tiêu chí | `XCLAIM` | `XAUTOCLAIM` |
| --- | --- | --- |
| Đầu vào | Danh sách **ID cụ thể** | Cursor quét PEL |
| Có cần tìm pending trước không? | Thường có | Không nhất thiết |
| Chuyển owner | Có | Có |
| Dùng min idle | Có | Có |
| Phù hợp | Công cụ xử lý một số ID đã biết | Background recovery định kỳ |
| Lưu ý | Danh sách ID phải chính xác | Xử lý cursor tới `0-0`, nhiều batch |

**Cảnh báo:** `JUSTID` trên claim chỉ trả ID và có quy tắc delivery-count khác với claim trả payload. Nếu dùng delivery count làm tín hiệu thử lại, cần chuẩn hóa cách đọc/claim trong toàn bộ hệ thống để số liệu không bị hiểu sai.

## 7. Thứ tự ACK và tác động nghiệp vụ: cốt lõi của an toàn phục hồi

Giả sử một job yêu cầu cập nhật trạng thái đơn hàng trong cơ sở dữ liệu. Có hai trình tự:

### 7.1. ACK trước khi ghi DB — nguy cơ mất việc

```mermaid
sequenceDiagram
    participant R as Redis
    participant W as Worker
    participant D as Database
    R-->>W: XREADGROUP -> job:42
    W->>R: XACK job:42
    R-->>W: 1
    W-xW: Crash trước khi ghi Database
    Note over R: Entry không còn pending để tự retry
```

Nếu hệ thống chỉ dựa vào PEL để retry, job có thể **không được xử lý**, dù entry còn trong Stream.

### 7.2. Ghi DB trước, ACK sau — có thể xử lý lặp

```mermaid
sequenceDiagram
    participant R as Redis
    participant W as Worker
    participant D as Database
    R-->>W: XREADGROUP -> eventId=evt-42
    W->>D: Commit transaction + idempotency
    D-->>W: Success
    W-xW: Crash trước XACK
    Note over R: Entry còn pending
    R-->>W: Redis giao lại sau phục hồi
    W->>D: Kiểm tra evt-42 đã xử lý -> không làm lại tác động
    D-->>W: Already processed
    W->>R: XACK evt-42
```

Trình tự thứ hai thích hợp hơn cho mô hình **at-least-once processing** với idempotency: có thể nhận trùng, nhưng không lặp tác động nghiệp vụ.

### 7.3. Idempotency triển khai ở đâu?

Ví dụ bảng cơ sở dữ liệu:

```sql
-- Mô hình SQL minh họa; tên bảng/cú pháp theo hệ quản trị thực tế.
CREATE TABLE processed_event (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Khi xử lý entry:

1. Mở **transaction của cơ sở dữ liệu**.
2. Kiểm tra/ghi `event_id` dưới unique constraint hoặc cơ chế khóa phù hợp.
3. Trong **cùng transaction DB**, cập nhật trạng thái nghiệp vụ.
4. Commit thành công → gọi `XACK`. Nếu `event_id` đã xử lý, không lặp cập nhật; vẫn có thể ACK entry hiện tại.

Đừng viết hai thao tác “kiểm tra `event_id` tồn tại” rồi “cập nhật DB” ngoài transaction và coi là chống trùng. Hai worker có thể cùng kiểm tra chưa có, rồi cùng cập nhật. Unique constraint và xử lý tranh chấp tại nguồn giao dịch là điểm mấu chốt.

**Giới hạn:** Redis transaction không tự bao trùm transaction SQL. Muốn nguyên tử qua Redis và một DB khác cần kiến trúc phù hợp (transactional outbox/inbox, idempotency, saga...), không phải chỉ thêm `MULTI` quanh các lệnh Redis.

## 8. Phân loại lỗi trước khi quyết định retry

Không phải lỗi nào cũng nên gửi lại mãi. Một chính sách tốt tách những nguyên nhân có khả năng tự hết khỏi những thông điệp **không thể xử lý**.

| Loại lỗi | Ví dụ | Hướng xử lý thường hợp lý |
| --- | --- | --- |
| **Tạm thời** | DB timeout, HTTP 503, mạng ngắt thoáng qua | Retry có giới hạn, exponential backoff + jitter |
| **Giới hạn tài nguyên** | HTTP 429, DB pool bão hòa | Backoff theo `Retry-After`/cơ chế tải; giảm concurrency |
| **Dữ liệu không hợp lệ** | Thiếu field bắt buộc, JSON sai schema | Đánh dấu lỗi vĩnh viễn, chuyển DLQ hoặc cách xử lý chính sách |
| **Không hỗ trợ phiên bản** | `schemaVersion` tương lai mà consumer cũ không hiểu | Tạm ngưng/định tuyến đúng phiên bản hoặc DLQ sau đánh giá |
| **Đối tượng nghiệp vụ không tồn tại** | Đơn hàng bị xóa, trạng thái không hợp lệ | Quy tắc nghiệp vụ: bỏ qua có kiểm soát, DLQ hoặc retry nếu thiếu dữ liệu tạm thời |
| **Trùng event** | `eventId` đã commit | Không thực hiện lại tác động; ACK khi xác nhận đã xử lý |
| **Payload gốc đã bị trim** | PEL còn metadata nhưng Stream entry không còn | Báo mất dữ liệu, đối soát nguồn/outbox; không “retry” payload không tồn tại |
| **Lỗi lập trình** | NullPointerException, bug serialize | Cảnh báo và phát hành bản sửa; giới hạn retry để tránh vòng lặp vô hạn |

Phân loại lỗi cần dựa trên **mã lỗi và chính sách nghiệp vụ**, không chỉ chuỗi exception. Một `HTTP 404` có thể là lỗi vĩnh viễn trong nghiệp vụ A nhưng là lỗi tạm thời khi một hệ thống khác chưa đồng bộ dữ liệu trong nghiệp vụ B.

## 9. Retry với ngân sách, backoff và khoảng cách xử lý

Một worker không nên nhận lại cùng thông điệp liên tục theo vòng lặp không giới hạn. Chính sách cơ bản:

```text
maxAttempts = 5
baseDelay = 1 second
maxDelay  = 60 seconds
delay(k)  = min(maxDelay, baseDelay * 2^(k-1)) + randomJitter
```

Đây là **mô hình ứng dụng**, không phải thuật toán được `XAUTOCLAIM` tự áp dụng. Redis không tự “đợi 1s, 2s, 4s...” cho entry pending.

### 9.1. Hai chiến lược retry

**Chiến lược A — Giữ pending và chỉ claim sau đủ idle:**

- Worker xử lý lỗi, không ACK.
- Recovery worker chỉ `XAUTOCLAIM` khi idle đạt ngưỡng.
- Đơn giản, ít thành phần nhưng idle time chủ yếu phản ánh **thời gian từ lần giao gần nhất**, không biểu đạt lịch retry có backoff phức tạp.
- Nếu cần nhiều mức delay theo lỗi/attempt, quản lý thêm metadata hoặc scheduler.

**Chiến lược B — Lên lịch retry riêng:**

- Ghi job cần thử lại vào cấu trúc có due time (chẳng hạn Sorted Set với score deadline) hoặc một dịch vụ scheduler.
- Khi đến hạn, đưa job trở lại luồng tiêu thụ theo quy trình idempotent.
- Cần đảm bảo chuyển trạng thái từ pending sang lịch retry không gây **mất job hoặc sinh bản sao ngoài kiểm soát**; khi dùng nhiều key/cluster phải xem điều kiện same-slot và giới hạn giao dịch.

Trong cả hai chiến lược, **không dựa hoàn toàn vào delivery count của XPENDING như “số lần nghiệp vụ chạy”**. Số này chịu ảnh hưởng của thao tác đọc lại và claim, đặc biệt với `JUSTID`. Nếu quyết định DLQ khi quá N lần xử lý thật, hãy lưu attempt count và kết quả theo **eventId/entry ID** bằng cơ chế phù hợp.

### 9.2. Tránh “retry storm”

Khi Redis vừa phục hồi, hàng nghìn pending entry có thể đủ idle cùng lúc. Nếu tất cả worker claim và retry ngay, hệ thống phụ thuộc (DB/HTTP) dễ bị quá tải lần nữa. Cần:

- Giới hạn số consumer cùng claim và số job xử lý song song.
- Dùng `COUNT` hợp lý, giới hạn batch và backpressure.
- Jitter và retry budget; ngừng hoặc giảm tải khi dependency đang lỗi diện rộng.
- Giới hạn thời gian xử lý mỗi job, quan sát timeout, circuit breaker và tỷ lệ retry.

## 10. Thông điệp “độc” (poison message) và vòng lặp không thoát

**Poison message** là entry mà consumer **không thể xử lý thành công trong trạng thái hiện tại**, ví dụ payload bị hỏng, thiếu `orderId`, sai `schemaVersion` hoặc vi phạm constraint không thể tự sửa bằng retry.

```text
Stream:
  1000-0  {eventId: evt-ok,   type: ORDER_CREATED, orderId: 42}
  1001-0  {eventId: evt-bad,  type: ORDER_CREATED, orderId: ???}
  1002-0  {eventId: evt-ok-2, type: ORDER_CREATED, orderId: 43}
```

Nếu worker cứ đọc lại `1001-0`, ném exception và không quản lý số lần thử, hệ thống có thể:

- Tạo vòng retry vô hạn, lấp log và tiêu tốn CPU.
- Gây “kẹt đầu hàng” nếu logic ứng dụng cứ ưu tiên pending đầu tiên.
- Tăng idle/delivery count nhưng không tạo tiến độ nghiệp vụ.
- Kéo dài retention toàn Stream hoặc khiến nhóm consumer không bắt kịp producer.

Giải pháp thường gồm: **validate schema → phân loại lỗi → retry có giới hạn → chuyển DLQ/điều tra → ACK khi chính sách xử lý thất bại đã được ghi nhận**.

**Không mặc định ACK rồi bỏ mọi message gây lỗi.** Với dữ liệu quan trọng, hành vi đó khiến job mất khỏi quy trình phục hồi mà không có hồ sơ để đối soát.

## 11. Dead-letter Stream: nơi lưu thông điệp không xử lý được

DLQ có thể là một Redis Stream riêng, ví dụ:

```text
events:{tenant42}:orders
events:{tenant42}:orders:dlq
```

Khi một thông điệp vượt giới hạn retry hoặc gặp lỗi không thể sửa bằng thử lại, lưu thông tin cần thiết vào DLQ:

| Field đề xuất | Ý nghĩa |
| --- | --- |
| `eventId` | ID nghiệp vụ để deduplicate |
| `originalStream` | Stream nguồn |
| `originalEntryId` | Entry ID nguồn |
| `originalGroup` | Consumer group xử lý |
| `failureClass` | Mã lỗi đã chuẩn hóa (ví dụ INVALID_SCHEMA) |
| `failureReason` | Mô tả ngắn đã loại bỏ bí mật/PII |
| `attempts` | Số lần **xử lý thật** do ứng dụng ghi nhận |
| `failedAt` | Thời điểm đưa sang DLQ |
| `payload` hoặc `payloadRef` | Nội dung đã kiểm soát, hoặc tham chiếu nguồn bền vững |

Tránh đưa token, mật khẩu, dữ liệu cá nhân không cần thiết vào DLQ vì thời gian lưu/đối tượng truy cập có thể khác Stream nguồn.

### 11.1. Đúng thứ tự: lưu DLQ trước, ACK sau

Trình tự logic:

```text
1. Nhận entry đang pending.
2. Kết luận lỗi vĩnh viễn hoặc hết retry budget.
3. Ghi bản ghi DLQ có đủ dữ liệu để điều tra/khôi phục.
4. Chỉ sau khi DLQ được ghi thành công, ACK entry trong group nguồn.
```

Nếu `XACK` xảy ra trước `XADD DLQ` rồi client crash, event có thể biến mất khỏi PEL và không có thông tin lỗi được lưu lại.

### 11.2. Gộp XADD DLQ và XACK trong Redis transaction

Nếu cả hai key nằm trong cùng Redis instance/slot và không có điều kiện logic phức tạp, có thể nhóm hai thao tác trong transaction:

```text
MULTI
XADD events:{tenant42}:orders:dlq * eventId evt-bad originalEntryId 2000-0 failureClass INVALID_SCHEMA attempts 3
XACK events:{tenant42}:orders jobs 2000-0
EXEC
```

**Chạy các dòng này trên cùng một kết nối Redis** (ví dụ một phiên `redis-cli` tương tác hoặc client hỗ trợ transaction), không mở một tiến trình `redis-cli` riêng cho mỗi dòng: `MULTI`/`EXEC` chỉ có hiệu lực trong cùng kết nối.

Trong Redis Cluster, `events:{tenant42}:orders` và `events:{tenant42}:orders:dlq` dùng chung hash tag `{tenant42}` để thỏa yêu cầu **cùng hash slot** cho transaction đa-key. Khi dùng các slot khác nhau, cần quy trình chuyển dữ liệu có khả năng retry/deduplicate; không thể chỉ `MULTI` qua hai node.

**Giới hạn của MULTI/EXEC:**

- Các lệnh trong `EXEC` chạy liền nhau không bị lệnh client khác chen giữa, nhưng Redis **không rollback kiểu SQL** nếu một lệnh gặp lỗi runtime.
- `XACK` có thể trả `0` nếu ID không còn pending; `XADD DLQ` vẫn có thể đã thành công. Vì thế transaction đơn giản chưa ngăn DLQ trùng hoặc chuyển sai owner.
- Nếu client mất phản hồi `EXEC`, trạng thái commit có thể không rõ; retry mù có thể tạo thêm entry DLQ do `XADD *` sinh ID mới.
- Bảo đảm persistence/replication khi crash/failover vẫn là rủi ro riêng.

Khi yêu cầu đúng-một-bản-ghi DLQ, cần **idempotency** theo `(stream, group, originalEntryId)`, kiểm tra trạng thái pending/owner khi cần, và một cơ chế chuyển trạng thái nguyên tử phù hợp (Lua/Redis Function hoặc nguồn lưu trữ bền vững khác). Không lấy riêng transaction hai lệnh làm bằng chứng exactly-once.

## 12. Lab poison message: chuyển DLQ và ACK

Các bước này tạo một Stream riêng, không dùng key production:

```bash
redis-cli DEL lab:stream:recover:poison lab:stream:recover:dlq
redis-cli XGROUP CREATE lab:stream:recover:poison poison-group 0 MKSTREAM
redis-cli XADD lab:stream:recover:poison 2000-0 eventId evt-invalid type ORDER_CREATED orderId INVALID
redis-cli XREADGROUP GROUP poison-group worker-a COUNT 1 STREAMS lab:stream:recover:poison '>'
redis-cli XPENDING lab:stream:recover:poison poison-group
```

Giả sử ứng dụng phát hiện `orderId=INVALID` là lỗi vĩnh viễn, trên **một phiên redis-cli tương tác** hoặc client transaction:

```text
MULTI
XADD lab:stream:recover:dlq * eventId evt-invalid originalStream lab:stream:recover:poison originalEntryId 2000-0 failureClass INVALID_SCHEMA attempts 1
XACK lab:stream:recover:poison poison-group 2000-0
EXEC
```

Kiểm chứng:

```bash
redis-cli XPENDING lab:stream:recover:poison poison-group
redis-cli XRANGE lab:stream:recover:dlq - +
redis-cli XLEN lab:stream:recover:poison
```

Kỳ vọng:

- Pending của `poison-group` giảm về **0** nếu transaction thành công như dự kiến.
- DLQ có **một entry mới** ghi nguyên nhân và ID nguồn.
- `XLEN` của Stream nguồn vẫn là **1** vì `XACK` không xóa payload.

Đây là lab mô phỏng; một hệ thống production nên kiểm tra nội dung payload, mã hóa/PII, retry state, DLQ retention, cách phát hành lại sau sửa lỗi và tính idempotent khi consumer phải chạy lại.

### 12.1. Redrive từ DLQ

Việc đưa DLQ về luồng xử lý chính (*redrive*) cần một quy trình có kiểm soát:

1. Điều tra và sửa nguyên nhân gốc (schema, dữ liệu hoặc code).
2. Chọn những entry đủ điều kiện reprocess.
3. Giữ `eventId` gốc và đánh dấu lần redrive/`correlationId` để đối soát; không coi Stream ID mới là event nghiệp vụ mới.
4. Ghi lại về luồng hoặc quy trình được phép, với idempotency.
5. Ghi nhận thành công/thất bại và chỉ cập nhật trạng thái DLQ khi tác động đã được lưu chắc chắn theo kiến trúc.

Không tạo một vòng **DLQ → main → DLQ** vô hạn; mỗi lần redrive phải có giới hạn và đường chuyển tới người vận hành khi vượt số lần cho phép.

## 13. Entry đã bị XDEL hoặc XTRIM trong khi còn pending

Đây là lỗi có tính vận hành rất quan trọng. Một entry có thể vẫn có metadata trong PEL nhưng payload đã không còn trong Stream do `XDEL` hoặc chính sách `XTRIM`/`XADD MAXLEN`.

```text
T0: XADD stream entryId=3000-0
T1: XREADGROUP -> đưa 3000-0 vào PEL
T2: XTRIM/retention xóa entry 3000-0 khỏi dữ liệu Stream
T3: Worker restart, cần retry 3000-0
    -> payload có thể đã biến mất
```

Trong Redis 7.0+, `XAUTOCLAIM` khi gặp một PEL entry mà bản ghi gốc không còn trong Stream có thể dọn metadata PEL đó và trả ID trong danh sách entry bị xóa khỏi PEL. Điều này **không phục hồi payload**.

### 13.1. Cách tránh mất payload chưa xử lý

- Tính retention đủ dài cho **độ trễ lớn nhất của consumer**, thời gian dừng hệ thống và cửa sổ retry/redrive.
- Theo dõi consumer group lag, pending, idle, số entry bị trim và backlog trước khi giảm `MAXLEN`/`MINID`.
- Không dùng `XTRIM` như biện pháp xử lý lỗi pending nếu chưa xác định tác động tới các group.
- Với dữ liệu không thể mất, giữ **nguồn sự kiện bền vững** ngoài Redis hoặc cơ chế khôi phục thích hợp.
- Khi phát hiện entry orphan, ghi metric/cảnh báo và đối soát theo `eventId`/DB; không ACK “thành công” cho payload không còn mà không có quyết định nghiệp vụ.

Tính năng xóa/trim có xử lý PEL khác nhau ở các phiên bản Redis mới, nhưng người vận hành vẫn cần xác định chính sách cụ thể; **không mặc định mọi lệnh xóa đều bảo toàn khả năng phục hồi**.

## 14. Redis Cluster, ACL và quyền sở hữu consumer

Các lệnh `XREADGROUP`, `XPENDING`, `XCLAIM`, `XAUTOCLAIM` và `XACK` của bài này chủ yếu thao tác trên **một Stream key**, có thể định tuyến theo hash slot của key. Khi chuyển DLQ bằng transaction đa-key hoặc đọc nhiều Stream trong một lệnh, cần xem các ràng buộc Redis Cluster.

Ví dụ namespace có hash tag:

```text
events:{tenant42}:orders
events:{tenant42}:orders:dlq
retry:{tenant42}:orders
```

Những key cùng hash tag có thể dùng trong một giao dịch Redis đa-key trên Cluster, nhưng gom nhiều key lớn về một slot có thể gây **hot slot**. Không nên đưa tất cả tenant vào một hash tag toàn cục chỉ để tiện transaction.

### 14.1. An toàn và phân quyền

- Consumer chỉ nên có quyền đọc/ACK/claim trên những Stream và group cần thiết.
- Tách quyền của producer, consumer, recovery worker và người vận hành DLQ khi có thể.
- Không để consumer của tenant A claim thông điệp của tenant B qua tên key/consumer do client nhập tùy ý.
- Mã hóa kênh kết nối Redis, dùng ACL, bảo vệ payload chứa thông tin cá nhân và tránh in toàn bộ nội dung nhạy cảm vào log.
- Lưu audit cho thao tác **redrive**/discard DLQ, vì đây là thao tác thay đổi trạng thái xử lý.

## 15. Java/Spring Data Redis: vòng đọc và ACK an toàn

Ứng dụng Java có thể dùng Lettuce, Jedis hoặc Spring Data Redis. Ví dụ với `StringRedisTemplate` và `StreamOperations`:

```java
import java.time.Duration;
import java.util.List;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OrderStreamConsumer {
    private static final String STREAM = "events:{tenant42}:orders";
    private static final String GROUP = "order-workers";
    private final StringRedisTemplate redis;

    public OrderStreamConsumer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void pollNew(String consumerName) {
        List<MapRecord<String, Object, Object>> records =
            redis.opsForStream().read(
                Consumer.from(GROUP, consumerName),
                StreamReadOptions.empty()
                    .count(10)
                    .block(Duration.ofSeconds(3)),
                StreamOffset.create(STREAM, ReadOffset.lastConsumed())
            );

        if (records == null || records.isEmpty()) {
            return; // timeout hoặc chưa có dữ liệu mới
        }

        for (MapRecord<String, Object, Object> record : records) {
            try {
                // handleIdempotently phải commit dữ liệu nghiệp vụ
                // trước khi phương thức trả về thành công.
                handleIdempotently(record);
                redis.opsForStream().acknowledge(STREAM, GROUP, record.getId());
            } catch (Exception ex) {
                // Không ACK khi chưa xử lý/ghi DLQ thành công.
                logAndScheduleRecovery(record.getId().getValue(), ex);
            }
        }
    }

    private void handleIdempotently(MapRecord<String, Object, Object> record) {
        // Ví dụ khung: validate -> transaction DB ->
        // unique eventId -> commit, không phải implementation đầy đủ.
    }

    private void logAndScheduleRecovery(String id, Exception ex) {
        // Chỉ log metadata an toàn; quản lý retry budget/alert
        // trong implementation thực tế.
    }
}
```

**Điều cần hiểu trước khi copy code:**

- `ReadOffset.lastConsumed()` kết hợp `Consumer.from(...)` là cách đọc **entry mới** theo trạng thái group. Khi restart, **cần luồng khác để đọc pending của chính consumer hoặc claim pending người khác**, không chỉ chạy `pollNew()`.
- `acknowledge(...)` tương ứng `XACK`; phải gọi **sau khi** DB commit hoặc sau khi lỗi được ghi vào DLQ theo chính sách.
- `handleIdempotently(...)` và `logAndScheduleRecovery(...)` là **stub minh họa**, chưa phải consumer production đầy đủ.
- API, serializer và kiểu generic có thể thay đổi theo phiên bản Spring Data Redis; dùng phiên bản thư viện của dự án để kiểm tra method/overload. Trong pipeline/transaction, phản hồi có thể có cơ chế khác lời gọi đồng bộ.
- **Không dùng một kết nối blocking cho quá nhiều worker** nếu connection pool hạn chế; đặt read timeout, reconnect và graceful shutdown phù hợp.

### 15.1. Pseudocode cho vòng phục hồi riêng

```text
onStartup:
    ensureConsumerGroupExists()
    if restartingWithSameConsumerName:
        drainMyPendingWithXREADGROUP(start=0, boundedBatch)

everyRecoveryInterval:
    cursor = "0-0"
    repeat:
        nextCursor, entries, missing = XAUTOCLAIM(
            stream, group, workerName, minIdleMs, cursor, COUNT 100
        )
        for entry in entries:
            validateAndProcessIdempotently(entry)
            if success:
                XACK entry
            else:
                classifyRetryOrDLQ(entry)
        reportMissingPayload(missing)
        cursor = nextCursor
    until cursor == "0-0"

mainReadLoop:
    XREADGROUP ... BLOCK finiteTimeout ... STREAMS stream ">"
    processWithAckAfterCommit()
```

Cần phối hợp công việc quét pending và đọc mới để không khiến consumer nhận quá nhiều job mà chưa xử lý xong. Các lệnh Redis hỗ trợ “nhận lại”, nhưng **định nghĩa thế nào là xử lý thành công và khi nào được ACK** thuộc ứng dụng.

## 16. Vận hành: metric, giám sát và playbook khắc phục

Các lệnh quan sát trên Stream thực:

```bash
redis-cli XINFO STREAM lab:stream:recover:main
redis-cli XINFO GROUPS lab:stream:recover:main
redis-cli XINFO CONSUMERS lab:stream:recover:main jobs
redis-cli XPENDING lab:stream:recover:main jobs
redis-cli XPENDING lab:stream:recover:main jobs - + 20
redis-cli XLEN lab:stream:recover:main
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

| Metric / dấu hiệu | Ý nghĩa | Phản ứng khi bất thường |
| --- | --- | --- |
| **pending count** | Số entry đã giao nhưng chưa ACK | Điều tra worker chậm, lỗi phụ thuộc, missing payload |
| **oldest pending idle** | Pending đã không được giao/claim lại bao lâu | Cân nhắc reclaim khi đủ ngưỡng |
| **group lag** (nếu có) | Ước lượng entry chưa được giao trong group | Tăng capacity, kiểm tra producer throughput |
| **processing latency p95/p99** | Thời gian xử lý nghiệp vụ | Điều chỉnh timeout, concurrency và min idle |
| **retry / DLQ rate** | Tỷ lệ lỗi có thể tự phục hồi hoặc lỗi vĩnh viễn | Phân loại nguyên nhân, phát hành sửa lỗi |
| **missing payload / orphan PEL** | Entry bị trim/xóa trước khi recovery | Điều tra retention, backup/outbox và dữ liệu mất |
| **Redis memory, stream length** | Áp lực lưu dữ liệu lâu dài | Tối ưu payload, retention, số key |
| **duplicate business event rate** | Số lần nhận lặp theo `eventId` | Đánh giá timeout, failover, idempotency |

**Đừng chỉ giám sát `XLEN`**: khi consumer group đã ACK tất cả, Stream vẫn có thể dài. Ngược lại, Stream bị trim xuống ít entry không chứng minh hệ thống không còn job pending hoặc không còn job bị mất.

### 16.1. Playbook khi pending tăng đột ngột

1. Xác định lỗi Redis, mạng hay dependency bằng metric client, Redis và ứng dụng.
2. Xem `XINFO GROUPS`, `XINFO CONSUMERS`, `XPENDING` để biết group/consumer nào đang giữ job.
3. Kiểm tra thời gian xử lý trung bình và p99 trước khi chỉnh `min-idle-time`.
4. Dừng/tạm giảm producer hoặc giới hạn concurrency nếu hệ thống đang quá tải.
5. Khôi phục pending của consumer cũ; nếu consumer đã biến mất, dùng `XAUTOCLAIM` với ngưỡng idle an toàn.
6. Bảo đảm consumer idempotent, backoff phù hợp và có DLQ trước khi reprocess hàng loạt.
7. Theo dõi pending giảm, DLQ không tăng vô hạn và không phát sinh duplicate side effects.

### 16.2. Playbook khi một message không bao giờ xử lý được

1. Xác định `eventId`, `originalEntryId`, `schemaVersion` và mã lỗi.
2. Xác nhận lỗi có thể sửa bằng retry hay không; không retry vô hạn cho schema hỏng.
3. Nếu lỗi vĩnh viễn, đưa vào DLQ với metadata an toàn; chỉ ACK sau khi đã lưu quyết định.
4. Bổ sung test để tránh lỗi lặp trong những event tiếp theo.
5. Sau khi sửa producer/consumer, redrive có kiểm soát, đối soát kết quả và đánh dấu trạng thái xử lý.

## 17. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Đọc bằng XREADGROUP là message đã xong.” | Nó mới được **giao**, thường cần `XACK` |
| “XACK xóa message khỏi Stream.” | `XACK` xóa trạng thái pending của **group**, không tự xóa entry |
| “XLEN là số việc chưa xử lý.” | `XLEN` đếm entry đang lưu, không phải group backlog |
| “Restart chỉ cần XREADGROUP với >.” | `>` không tự đọc lại pending cũ |
| “Consumer mới dùng 0 sẽ nhận pending của mọi consumer.” | Đọc pending với ID khác `>` chỉ lấy **pending thuộc consumer đó** |
| “XPENDING idle lâu chứng minh worker đã chết.” | Worker có thể còn sống nhưng xử lý chậm/GC pause |
| “XAUTOCLAIM luôn giao đủ COUNT entry.” | Nó quét theo cursor, có thể trả ít hoặc rỗng |
| “XAUTOCLAIM 0 ms an toàn trong production.” | Có thể claim từ worker còn sống, dẫn tới xử lý song song |
| “Delivery count luôn là số lần xử lý nghiệp vụ.” | Đọc lại/claim có thể làm thay đổi bộ đếm |
| “Retry sau timeout không gây tác động trùng.” | Phải có **idempotency** |
| “ACK trước DB commit để giảm pending luôn an toàn.” | Có thể làm mất job khi crash |
| “MULTI/EXEC là transaction rollback như SQL.” | Không tự rollback lỗi runtime trong `EXEC` |
| “Ghi DLQ xong là chắc chắn ACK đã thành công.” | Phải kiểm tra kết quả, lỗi và khả năng retry |
| “XTRIM không ảnh hưởng pending.” | Payload có thể mất khi entry còn metadata pending |
| “XINFO GROUPS luôn có lag chính xác.” | Tùy phiên bản, trạng thái và lịch sử trim, thông số có thể không đầy đủ |
| “Một Stream có thể có nhiều group mà PEL dùng chung.” | Mỗi group có trạng thái PEL riêng |
| “Redis Streams tự bảo đảm exactly-once với DB.” | Cần transaction nguồn, idempotency và kiến trúc phối hợp |
| “DLQ chỉ cần ID lỗi, không cần payload/thông tin nguồn.” | Điều tra/redrive cần đủ metadata đã kiểm soát |

## 18. Câu hỏi ôn tập và bài tập vận dụng

1. Vì sao một entry sau `XREADGROUP` vẫn có mặt trong `XLEN`? `XACK` thay đổi phần nào của Redis?
2. Một worker nhận ba entry rồi crash. Khi khởi động lại bằng **cùng consumer name**, lệnh nào đọc lại pending của chính nó?
3. Vì sao `XREADGROUP ... >` không cứu được entry đang pending của một consumer khác đã chết?
4. `XPENDING` chi tiết cung cấp những thông tin nào và vì sao delivery count không nhất thiết là số lần nghiệp vụ thất bại?
5. Khi nào dùng `XCLAIM`, khi nào dùng `XAUTOCLAIM`? Cursor `0-0` có vai trò gì?
6. Một entry đang được xử lý trong 2 phút, nhưng recovery dùng `min-idle-time=10s`. Rủi ro là gì?
7. DB đã commit nhưng `XACK` timeout. Làm sao ngăn tác động trùng khi entry được giao lại?
8. Một event có `schemaVersion` không được hỗ trợ. Nên retry mãi hay chuyển DLQ? Những trường hợp nào cần chờ nâng cấp consumer?
9. Tại sao nên dùng backoff + jitter khi một API phụ thuộc trả 503 cho toàn bộ worker?
10. Redis transaction gồm `XADD DLQ` và `XACK` có bảo đảm exactly-once xuyên Redis và database không? Vì sao?
11. Trong Redis Cluster, khi nào transaction chuyển sang DLQ sẽ bị lỗi `CROSSSLOT`? Hãy đặt tên key với hash tag phù hợp.
12. Khi `XTRIM` xóa một entry chưa ACK, điều gì có thể xảy ra với PEL và payload? Consumer nên hành động ra sao?
13. Một group có `XLEN=1000` nhưng đã ACK hết. Nên nhìn metric nào để xác nhận backlog và pending?
14. Viết pseudocode recovery worker: đọc pending của chính mình, quét claim của consumer đã chết, xử lý idempotent và ACK sau commit.
15. Đề xuất chính sách DLQ cho một luồng đơn hàng với `eventId`, `originalEntryId`, `attemptCount`, phân loại lỗi, retention, redrive, giám sát và quyền truy cập.

**Ghi nhớ:** Redis Streams cung cấp cơ chế **giao việc có trạng thái** qua consumer group và PEL. `XREADGROUP ... >` lấy entry mới; `XREADGROUP ... 0` giúp consumer đọc lại pending **của chính mình**; `XPENDING` dùng quan sát, còn `XCLAIM`/`XAUTOCLAIM` chuyển quyền sở hữu entry đã idle. **Chỉ `XACK` sau khi nghiệp vụ commit hoặc khi quyết định xử lý lỗi đã được lưu an toàn.** Retry phải có giới hạn, backoff và idempotency; thông điệp không thể xử lý nên được đưa vào DLQ với thông tin đủ để điều tra. Việc trim, failover và lưu bền vẫn có thể làm mất payload hoặc phát sinh bản sao, nên ứng dụng Java phải phối hợp retention, monitoring và nguồn dữ liệu nghiệp vụ đáng tin cậy.
