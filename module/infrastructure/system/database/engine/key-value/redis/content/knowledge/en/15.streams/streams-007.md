# XACK và danh sách thông điệp chờ xác nhận trong Redis Streams

Redis Streams giúp ứng dụng ghi sự kiện có thứ tự theo **entry ID**, chia công việc cho nhiều consumer và theo dõi việc xử lý qua **consumer group**. Khi consumer đọc thông điệp bằng **XREADGROUP**, Redis có thể đánh dấu thông điệp là **đã giao nhưng chưa xác nhận**. Chỉ khi ứng dụng gọi **XACK**, trạng thái pending của thông điệp trong group mới được gỡ bỏ.

Cơ chế này rất quan trọng với hệ thống thanh toán, xử lý đơn hàng, gửi email, xử lý ảnh, cập nhật chỉ mục và ứng dụng Java chạy nhiều worker. Một worker có thể chết sau khi nhận thông điệp; một lệnh database có thể commit thành công nhưng phản hồi bị mất; hoặc thông điệp bị trim trước khi consumer ACK. Bài học thuộc chương **Streams** của module Redis, tập trung vào **XACK**, **Pending Entries List (PEL)**, **XPENDING**, **XCLAIM/XAUTOCLAIM** và cách xây dựng quy trình xử lý có khả năng phục hồi.

## 1. Phân biệt Stream, consumer group và PEL

| Thành phần | Mục đích | Điều không được nhầm |
| --- | --- | --- |
| **Stream entry** | Lưu bản ghi với ID và field–value | Entry có trong Stream không có nghĩa đã xử lý |
| **Consumer group** | Điều phối quá trình đọc giữa các consumer cùng group | Mỗi group có tiến trình giao việc và ACK riêng |
| **Pending Entries List (PEL)** | Theo dõi entry đã giao nhưng chưa XACK của một group | PEL không phải bản sao payload độc lập |
| **XREADGROUP** | Đọc và giao entry cho consumer | Đọc thành công không phải hoàn tất nghiệp vụ |
| **XACK** | Gỡ ID khỏi PEL của group | Không tự xóa entry khỏi Stream |
| **XPENDING** | Xem tổng quan hoặc chi tiết PEL | Không tự nhận lại hoặc xử lý thông điệp |
| **XCLAIM/XAUTOCLAIM** | Chuyển quyền sở hữu pending sang consumer khác | Không tự xác nhận hoặc bảo đảm exactly-once |
| **XDEL/XTRIM** | Xóa entry hoặc cắt giảm Stream | Không thay thế quy tắc xác nhận nghiệp vụ |

~~~mermaid
flowchart TD
    A["Producer XADD"] --> B["Entry trong Stream"]
    B --> C["XREADGROUP: giao cho consumer"]
    C --> D["PEL của group"]
    D --> E{"Xử lý nghiệp vụ thành công?"}
    E -->|Có| F["XACK: xóa tham chiếu PEL"]
    F --> G["Payload vẫn có thể nằm trong Stream"]
    E -->|Lỗi hoặc worker chết| H["Entry tiếp tục pending"]
    H --> I["XPENDING quan sát"]
    I --> J["XCLAIM / XAUTOCLAIM"]
    J --> K["Consumer xử lý lại"]
    K --> E
~~~

Thông điệp cốt lõi: **at-least-once** cần đầy đủ quy trình nhận lại và retry; Redis không tự bảo đảm một tác dụng phụ ngoài Redis chỉ xảy ra đúng một lần.

## 2. Tạo Stream và consumer group

Mọi ví dụ dùng Redis local hoặc staging với prefix **lab:streams:**. Không chạy trên dữ liệu production.

### 2.1. Producer ghi sự kiện

~~~bash
redis-cli DEL lab:streams:orders

redis-cli XADD lab:streams:orders '*' \
  orderId O-1001 event OrderCreated amount 120000

redis-cli XADD lab:streams:orders '*' \
  orderId O-1002 event OrderCreated amount 85000

redis-cli XRANGE lab:streams:orders - +
~~~

Redis trả các ID tương tự **1760000000000-0**. ID thật phụ thuộc server; mọi placeholder như **ID_A** trong diễn giải phải được thay bằng ID thực tế khi chạy lệnh.

**XADD** bổ sung bản ghi, không tự gửi xác nhận xử lý. Stream có thể có hàng nghìn entry mà chưa được group nào đọc.

### 2.2. Tạo group đọc từ đầu

~~~bash
redis-cli XGROUP CREATE lab:streams:orders billing 0
# "OK"
~~~

Nhóm bắt đầu từ mốc **0** có thể đọc các entry đang tồn tại trước lúc tạo group. Ngược lại:

~~~redis
XGROUP CREATE lab:streams:orders notifications $
~~~

mốc **$** làm group bắt đầu từ ID mới nhất hiện tại; khi đọc mới với **>**, thông thường chỉ nhận sự kiện được XADD sau khi tạo group. Không dùng **$** nếu muốn tiêu thụ backlog lịch sử.

Với Stream chưa tồn tại, có thể khởi tạo nhóm và Stream rỗng bằng:

~~~redis
XGROUP CREATE lab:streams:new-group workers 0 MKSTREAM
~~~

Tạo lại group đã có sẽ báo **BUSYGROUP**; không tự hủy group để thử lại vì thao tác đó làm mất trạng thái tiến trình đọc và PEL của group.

### 2.3. Mỗi group có trạng thái độc lập

~~~text
Stream: lab:streams:orders
  billing       -> worker-B1, worker-B2
  notifications -> worker-N1
  analytics     -> worker-A1
~~~

Cùng một entry có thể được xử lý trong từng group. **XACK trong billing không ACK hộ analytics hoặc notifications**.

## 3. XREADGROUP khiến entry trở thành pending khi nào?

Cú pháp thường dùng:

~~~redis
XREADGROUP GROUP group consumer
  [COUNT count] [BLOCK milliseconds]
  STREAMS key >
~~~

Ví dụ:

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 2 STREAMS lab:streams:orders '>'
~~~

Trong consumer group, **>** yêu cầu các entry **chưa được giao cho group** theo luồng đọc mới. Redis giao các entry đáp ứng điều kiện và ghi tham chiếu của chúng vào PEL.

Một phần tử pending có thể mang thông tin:

- **Entry ID** được giao.
- **Consumer name** hiện được gán ownership.
- **Idle time** tính theo trạng thái giao/đọc lại/claim.
- **Delivery count** ghi nhận các lần giao theo ngữ nghĩa Redis.

Lệnh đọc mới **không đợi ACK cũ xong mới đọc tiếp**. Vì vậy consumer có thể tích tụ nhiều pending nếu xử lý chậm hoặc bỏ qua XACK.

### 3.1. Không có entry mới chưa chắc đã hết việc

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 10 STREAMS lab:streams:orders '>'
~~~

Nếu mọi entry đều đã được giao nhưng chưa ACK, lời gọi trên có thể trả nil dù **PEL vẫn rất lớn**. Cần kết hợp **XPENDING** với tiến trình đọc mới; không xem response rỗng là bằng chứng worker hoàn tất mọi công việc.

### 3.2. Đọc lại pending của chính consumer

~~~bash
redis-cli XREADGROUP GROUP billing worker-1 \
  COUNT 10 STREAMS lab:streams:orders 0
~~~

Trong consumer group, dùng ID như **0** thay **>** có thể đọc lại lịch sử pending của **consumer được chỉ định**. Nó **không tự nhận những pending của consumer khác**.

Nếu worker-1 đã chết còn entry gắn với worker-1, worker-2 cần **claim** chúng thay vì chỉ gọi XREADGROUP với consumer name mới và ID 0.

### 3.3. NOACK thay đổi bảo đảm

Một số lệnh XREADGROUP có tùy chọn **NOACK** để đọc mà không cần theo dõi acknowledgement theo cách thông thường. Nếu mục tiêu là phục hồi công việc khi worker chết, **không bật NOACK**, vì sẽ không có PEL phù hợp để thực hiện quy trình XACK/recovery thông thường.

## 4. Pending Entries List không phải hàng đợi dữ liệu thứ hai

Giả sử:

~~~text
Stream:
  E1 = order O-1001
  E2 = order O-1002
  E3 = order O-1003

Group billing PEL:
  E1 -> worker-1
  E2 -> worker-1
  E3 -> worker-2
~~~

Nếu worker-1 ACK E1:

~~~text
Group billing PEL sau ACK:
  E2 -> worker-1
  E3 -> worker-2
~~~

**E1 vẫn có thể tồn tại trong Stream**, vì ACK chỉ gỡ tham chiếu pending.

| Tình huống entry | Trong Stream? | Trong PEL? |
| --- | --- | --- |
| Đã ghi nhưng chưa giao cho group | Có | Không |
| Đã giao, chưa ACK | Có | Có |
| Đã giao và ACK | Có thể còn | Không |
| Bị XDEL/XTRIM trước khi ACK | Không còn payload | Tham chiếu PEL có thể vẫn tồn tại tùy phiên bản/chính sách |
| Bị xóa cả Stream key | Không | Trạng thái group cũng không còn |

**XLEN** đo số entry còn trong Stream, không đo số công việc đang xử lý. **XPENDING** đo trạng thái giao chưa ACK, không đo backlog chưa được giao. **PEL không chứa bản sao payload có khả năng phục hồi độc lập**.

## 5. XACK: cú pháp, phản hồi và phạm vi xác nhận

~~~redis
XACK key group id [id ...]
~~~

Một ID thực tế được lấy từ kết quả XREADGROUP. Ví dụ cú pháp (các số ID bên dưới chỉ để minh họa):

~~~bash
redis-cli XACK lab:streams:orders billing 1760000000000-0
# (integer) 1 nếu ID đang pending trong billing

redis-cli XACK lab:streams:orders billing 1760000000000-0
# (integer) 0 nếu ID đó đã không còn trong PEL billing
~~~

Có thể xác nhận nhiều ID:

~~~redis
XACK lab:streams:orders billing 1760000000000-0 1760000000001-0
~~~

**Giá trị trả về là số tham chiếu thực sự được gỡ khỏi PEL**, không phải tổng số ID được đưa vào câu lệnh.

### 5.1. XACK không phải XDEL

~~~bash
redis-cli XPENDING lab:streams:orders billing
redis-cli XRANGE lab:streams:orders - +
~~~

Sau XACK, ID có thể biến mất khỏi XPENDING nhưng entry vẫn xuất hiện trong XRANGE. **Retention** và **ACK** là hai quyết định riêng: xác nhận nghiệp vụ có thể xảy ra sớm, còn dữ liệu Stream vẫn cần giữ để audit hoặc phục vụ group khác.

### 5.2. XACK không kiểm tra worker có thật sự hoàn tất

Cú pháp XACK **không chứa consumer name** và Redis không xác nhận database hoặc API ngoài đã commit. Một thành phần có quyền truy cập group có thể gọi XACK cho ID thuộc pending của consumer khác.

Do đó ứng dụng phải kiểm soát ai được phép ACK và chỉ ACK **sau khi xử lý nghiệp vụ thành công**. Nếu một worker XACK trước rồi chết giữa chừng, hệ thống có thể không tự nhận lại công việc qua PEL.

### 5.3. Gọi lại XACK và idempotency

Nếu XACK đã thành công rồi client timeout, lần gọi lại thường trả 0 vì ID không còn pending. Điều này không gây một ACK nghiệp vụ thứ hai, nhưng cũng không chứng minh vì sao lần trước không có phản hồi.

**XACK idempotent về mục tiêu gỡ pending**, không có nghĩa các tác dụng phụ ở database hay dịch vụ thanh toán được thực hiện exactly-once.

## 6. XPENDING: xem tổng quan PEL

~~~redis
XPENDING key group
~~~

Ví dụ:

~~~bash
redis-cli XPENDING lab:streams:orders billing
~~~

Kết quả tổng quan gồm:

1. **Số entry pending** của group.
2. **ID pending nhỏ nhất**.
3. **ID pending lớn nhất**.
4. Thống kê số pending theo từng consumer.

Ví dụ minh họa:

~~~text
pending total: 3
min ID: 1760000000000-0
max ID: 1760000000002-0
worker-1: 2
worker-2: 1
~~~

Khi PEL rỗng, trường ID min/max có thể là null hoặc thể hiện khác nhau tùy giao thức RESP/client. Không cố parse tất cả phản hồi thành một cấu trúc số cố định.

### 6.1. XPENDING dạng chi tiết

~~~redis
XPENDING key group start end count [consumer]
~~~

Ví dụ:

~~~bash
redis-cli XPENDING lab:streams:orders billing - + 10
redis-cli XPENDING lab:streams:orders billing - + 10 worker-1
~~~

Kết quả chi tiết cho từng pending thường gồm:

| Trường | Diễn giải |
| --- | --- |
| **ID** | Entry được giao |
| **Consumer** | Chủ sở hữu trong group |
| **Idle time** | Mili giây kể từ mốc giao/đọc lại/claim Redis đang theo dõi |
| **Delivery count** | Số lần giao theo ngữ nghĩa Redis |

Các ký hiệu **-** và **+** đại diện hai đầu khoảng ID. **COUNT 10** chỉ giới hạn số dòng được trả về, không phải tổng pending.

Với PEL rất lớn, xử lý tăng dần theo ID, không truy xuất tất cả vào một collection Java khổng lồ.

### 6.2. Lọc entry idle lâu

~~~bash
redis-cli XPENDING lab:streams:orders billing \
  IDLE 60000 - + 10
~~~

Trên phiên bản Redis hỗ trợ cú pháp IDLE, câu lệnh tìm những pending idle ít nhất **60.000 ms**.

**Idle lâu chưa chắc worker đã chết**. Một tác vụ tạo báo cáo có thể xử lý hợp lệ trong vài phút; nếu bị claim quá sớm, hai worker có thể cùng thực hiện tác dụng phụ.

## 7. XINFO: trạng thái group và consumer

~~~bash
redis-cli XINFO GROUPS lab:streams:orders
redis-cli XINFO CONSUMERS lab:streams:orders billing
redis-cli XINFO STREAM lab:streams:orders
~~~

Các trường hữu ích:

| Lệnh | Thông tin |
| --- | --- |
| **XINFO GROUPS** | Tên group, số consumer, pending, last-delivered-id |
| **XINFO GROUPS** | Lag/entries-read nếu phiên bản và trạng thái hỗ trợ |
| **XINFO CONSUMERS** | Consumer name, số pending, trạng thái idle/inactive tùy phiên bản |
| **XINFO STREAM** | Length, entry đầu/cuối, số group |

**Group lag** thường liên quan số entry chưa giao qua tiến trình đọc mới, **không phải số entry chưa ACK**. Một group có thể có lag bằng 0 nhưng vẫn còn hàng nghìn pending.

Các trường idle/inactive của XINFO CONSUMERS có thể thay đổi ngữ nghĩa theo phiên bản Redis; không ra quyết định xóa consumer chỉ dựa vào một giá trị không được kiểm chứng.

## 8. XCLAIM: giao lại entry pending

Khi worker cũ chết, một consumer khác có thể claim entry đã idle đủ lâu:

~~~redis
XCLAIM key group new-consumer min-idle-time id [id ...]
~~~

Ví dụ dùng ID thực tế trong hệ thống:

~~~bash
redis-cli XCLAIM lab:streams:orders billing recovery-1 \
  60000 1760000000000-0
~~~

Nếu ID đang pending và đủ ngưỡng idle, Redis có thể đổi ownership sang **recovery-1** và trả dữ liệu entry để xử lý.

- **min-idle-time** tính bằng **mili giây**.
- Claim thành công **không tự ACK**; entry vẫn nằm trong PEL tới khi được XACK.
- **Delivery count/idle** có thể thay đổi theo hành vi claim và các tùy chọn.
- Nếu payload đã bị xóa/trim, không nên giả định XCLAIM phục hồi được nội dung.

### 8.1. Rủi ro claim khi worker còn sống

~~~text
Worker A đang xử lý E1 trong 90 giây
Recovery đặt min-idle-time = 30 giây
Sau 30 giây, worker B claim E1
A và B cùng gọi API bên ngoài cho E1
~~~

Redis chỉ theo dõi trạng thái giao việc, **không tự khóa database hoặc API bên ngoài** khi ownership đổi. Nên chọn ngưỡng idle theo thời gian xử lý hợp lệ, có heartbeat/lease nếu cần và luôn thiết kế handler idempotent.

## 9. XAUTOCLAIM: quét pending và nhận lại theo đợt

Từ **Redis 6.2**, XAUTOCLAIM có thể tự duyệt PEL và claim những entry đáp ứng ngưỡng idle:

~~~redis
XAUTOCLAIM key group consumer min-idle-time start
  [COUNT count] [JUSTID]
~~~

Ví dụ:

~~~bash
redis-cli XAUTOCLAIM lab:streams:orders billing recovery-1 \
  60000 0-0 COUNT 10
~~~

Kết quả cung cấp **cursor để quét tiếp** và các entry đã claim. Trên Redis 7.0+ còn có thể có phần thông tin về **ID đã bị xóa payload và được dọn tham chiếu PEL**.

Không parse cố định đúng hai hoặc ba phần cho mọi phiên bản/client; đối chiếu định dạng server đang sử dụng.

### 9.1. Quy trình recovery worker

~~~text
cursor = "0-0"

lặp:
    response = XAUTOCLAIM stream group recovery minIdle cursor COUNT 20
    cursor = response.nextCursor

    với từng entry được claim:
        nếu xử lý nghiệp vụ idempotent thành công:
            XACK stream group entryId
        nếu thất bại:
            không XACK, ghi lỗi và áp chính sách retry

    nếu cursor == "0-0":
        kết thúc lượt quét này
~~~

Cursor trả **0-0** nghĩa là kết thúc **một lượt quét**, không đồng nghĩa PEL đã rỗng hoặc tất cả pending đã ACK. Entry chưa đủ idle vẫn còn và có thể đủ điều kiện trong lần quét sau.

### 9.2. COUNT và JUSTID

**COUNT** là tham số điều khiển quy mô quét/trả kết quả, không đảm bảo luôn claim đúng COUNT entry. Tùy chọn **JUSTID** trả ID thay vì toàn bộ payload và ảnh hưởng tới hành vi đếm số lần giao theo ngữ nghĩa Redis.

Nếu recovery cần xử lý ngay field–value của entry, nên lấy payload đầy đủ; không coi một ID đơn lẻ là đủ thông tin nghiệp vụ.

### 9.3. Không claim vô hạn với min-idle-time = 0

Nếu liên tục claim entry vừa bị claim, hệ thống có thể tự tạo một vòng lặp nóng với CPU/traffic cao và xử lý trùng. Nên dùng ngưỡng idle đủ an toàn, retry backoff, giới hạn concurrency và metric quan sát.

## 10. Thứ tự ACK và tác dụng phụ nghiệp vụ

Hai sai lầm đối lập:

**ACK quá sớm:**

~~~text
T0: XREADGROUP giao E1
T1: XACK E1
T2: Worker chết trước khi ghi database
T3: E1 không còn trong PEL, recovery không tự nhận lại
~~~

**ACK quá muộn nhưng không idempotent:**

~~~text
T0: XREADGROUP giao E2
T1: Worker ghi database và commit
T2: Worker timeout trước XACK
T3: Recovery claim E2
T4: Worker mới ghi database thêm lần nữa
~~~

Phương án thường đúng hơn là:

1. Đọc E2.
2. Xác định **event ID** và business ID.
3. Thực hiện xử lý idempotent trong database hoặc dịch vụ ngoài.
4. Commit hoặc xác nhận tác dụng phụ đã bền vững.
5. Gọi XACK.
6. Nếu mất phản hồi, đối soát theo event ID và ACK lại khi an toàn.

Cách này chấp nhận khả năng **giao lại entry** nhưng ngăn hoặc giảm tác dụng phụ bị lặp qua tầng idempotency.

## 11. Idempotency với database

Một phương án lưu dấu vết đã xử lý:

~~~sql
CREATE TABLE processed_event (
    stream_name    VARCHAR(120) NOT NULL,
    group_name     VARCHAR(80) NOT NULL,
    entry_id       VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (stream_name, group_name, entry_id)
);
~~~

Một database transaction phù hợp:

~~~text
BEGIN
  INSERT processed_event(stream, group, id)
  Nếu trùng khóa:
      xác định sự kiện đã được xử lý trước đó
  Nếu mới:
      cập nhật dữ liệu nghiệp vụ
COMMIT

XACK stream group id
~~~

Ràng buộc unique và thay đổi nghiệp vụ nên nằm trong **cùng database transaction**. Nếu commit thành công nhưng XACK thất bại, lần xử lý lại không áp dụng cùng tác dụng phụ lần nữa. **Entry ID chỉ duy nhất trong phạm vi Stream**, nên cần kèm stream name hoặc sử dụng business event ID đảm bảo tính duy nhất tương ứng.

Đối với API thanh toán, email hoặc dịch vụ bên ngoài, database transaction này **không tự mở rộng ra hệ thống khác**. Có thể cần idempotency key do nhà cung cấp hỗ trợ, transactional outbox, saga hoặc đối soát trạng thái.

**Exactly-once end-to-end** không thể đạt chỉ bằng XACK và consumer group.

## 12. XDEL, XTRIM và retention khi còn pending

**XACK** chỉ sửa PEL; **XDEL** và **XTRIM** thay đổi dữ liệu Stream:

~~~redis
XDEL key id [id ...]
XTRIM key MAXLEN [~|=] threshold
XTRIM key MINID [~|=] minid
~~~

Ví dụ:

~~~bash
redis-cli XLEN lab:streams:orders
redis-cli XTRIM lab:streams:orders MAXLEN '~' 1000
~~~

Dấu **~** cho phép trim gần đúng để giảm chi phí. Việc giữ **1000 entry mới nhất** không bảo đảm entry cũ đã được tất cả group ACK.

### 12.1. Xóa payload của entry chưa ACK

~~~text
E3 đã giao cho worker-1
E3 đang pending
XTRIM hoặc XDEL loại payload E3 khỏi Stream
PEL có thể còn tham chiếu E3
Recovery worker không còn payload hợp lệ để xử lý
~~~

Một số phiên bản có cơ chế làm sạch tham chiếu orphan trong khi đọc hoặc claim; các phiên bản mới có lựa chọn thao tác liên quan tham chiếu. Nhưng **PEL không được xem như backup dữ liệu Stream**, và không nên cắt dữ liệu dựa vào lag của một group duy nhất.

### 12.2. Nhiều group cần retention phối hợp

~~~text
billing:       đã xử lý đến E100
notifications: còn pending E70
analytics:     chưa đọc tới E85
~~~

Nếu trim mọi ID nhỏ hơn E100 theo billing, notifications và analytics có thể mất sự kiện.

Cần đặt **retention theo thời gian/độ dài đủ lớn**, quan sát pending/lag của mọi group, có quy trình DLQ/rebuild và chính sách khi một group không còn hoạt động.

**TTL trên key Stream xóa toàn bộ Stream**, không tự đặt thời hạn cho từng entry.

## 13. Quản lý consumer và quyền sở hữu

Consumer name giúp phân biệt các worker:

~~~text
billing / pod-A
billing / pod-B
billing / pod-C
~~~

Khi một pod mất kết nối, Redis **không tự xóa pending** của consumer đó. Recovery phải claim hoặc xử lý theo quy trình.

### 13.1. DELCONSUMER có thể gây mất thông tin pending

~~~redis
XGROUP DELCONSUMER key group consumer
~~~

Đây là thao tác xóa metadata của consumer khỏi group; nếu consumer còn pending, có nguy cơ làm mất khả năng truy vết/phục hồi bình thường các tham chiếu đang sở hữu.

Trình tự nên là: dừng worker, **XPENDING** đánh giá, **claim/retry/XACK** hết công việc cần xử lý, rồi mới xóa consumer cũ.

**XGROUP DESTROY** xóa toàn bộ trạng thái group; không phải cách sửa một backlog pending bị nghẽn.

### 13.2. Tên consumer theo instance

Một consumer name dễ nhận diện hỗ trợ log/metric và thu hồi ownership. Không nên tạo tên hoàn toàn mới trên mỗi vòng lặp đọc nếu không có kế hoạch dọn trạng thái, vì metadata consumer có thể tích tụ. Cũng tránh dùng cùng một consumer name cho nhiều tiến trình độc lập nếu cần phân biệt ownership và sức khỏe từng instance.

## 14. Retry, DLQ và thông điệp lỗi cố định

Một entry có payload không hợp lệ có thể bị claim/đọc lại vô hạn. Cần:

- Giới hạn số lần thử theo chính sách nghiệp vụ.
- Backoff cho lỗi tạm thời, ví dụ downstream unavailable.
- Phân biệt lỗi tạm thời với lỗi không thể xử lý.
- Đưa entry lỗi cố định sang **Dead Letter Queue (DLQ)**.
- Lưu nguồn lỗi, event ID, số lần thử và dữ liệu cần thiết để đối soát.

~~~mermaid
flowchart TD
    A["Worker nhận entry"] --> B{"Xử lý thành công?"}
    B -->|Có| C["XACK"]
    B -->|Không| D{"Còn retry?"}
    D -->|Có| E["Giữ pending và backoff"]
    E --> F["Recovery claim"]
    F --> A
    D -->|Không| G["Ghi DLQ bền vững"]
    G --> H["XACK gốc sau khi DLQ đã lưu"]
~~~

**Ghi DLQ trước khi XACK**; nếu làm ngược lại và worker chết ở giữa, có thể mất cả thông điệp gốc lẫn bản ghi lỗi.

**Delivery count trong PEL không đồng nhất với số lần handler thực sự chạy.** Redis chỉ biết thao tác giao/claim theo lệnh; một worker có thể chết ngay khi nhận mà chưa bắt đầu tác dụng phụ. Với giới hạn retry chính xác, có thể dùng bộ đếm nghiệp vụ riêng.

## 15. Java/Spring Data Redis: đọc và ACK sau commit

Ví dụ dùng **StringRedisTemplate** với consumer group đã được tạo trước đó:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.core.StreamReadOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class BillingStreamWorker {
    private static final String STREAM = "lab:streams:orders";
    private static final String GROUP = "billing";

    private final StringRedisTemplate redis;
    private final BillingHandler handler;

    public BillingStreamWorker(StringRedisTemplate redis,
                               BillingHandler handler) {
        this.redis = redis;
        this.handler = handler;
    }

    public void pollOnce(String consumerName) {
        StreamOperations<String, Object, Object> ops =
            redis.opsForStream();

        List<MapRecord<String, Object, Object>> records = ops.read(
            Consumer.from(GROUP, consumerName),
            StreamReadOptions.empty()
                .count(10)
                .block(Duration.ofSeconds(2)),
            StreamOffset.create(STREAM, ReadOffset.lastConsumed())
        );

        if (records == null || records.isEmpty()) {
            return;
        }

        for (MapRecord<String, Object, Object> record : records) {
            try {
                // Handler phải commit idempotent theo event ID.
                handler.processOnce(
                    record.getId().getValue(),
                    record.getValue()
                );

                Long acked = ops.acknowledge(
                    STREAM, GROUP, record.getId()
                );
                if (acked == null || acked != 1L) {
                    System.err.println(
                        "Unexpected XACK for " + record.getId()
                    );
                }
            } catch (RuntimeException ex) {
                // Giữ pending để recovery worker xử lý lại.
                System.err.println(
                    "Processing failed: " + record.getId()
                );
            }
        }
    }

    public interface BillingHandler {
        void processOnce(String eventId, Map<Object, Object> fields);
    }
}
~~~

**Các giả định và giới hạn của ví dụ:**

- Group **billing** phải tồn tại. Cần khởi tạo bằng XGROUP CREATE trước hoặc dùng quy trình startup riêng.
- **ReadOffset.lastConsumed()** trong ngữ cảnh group dùng để đọc entry mới tương ứng hành vi **>**; không tự claim pending của worker khác.
- **BillingHandler** là interface; phải triển khai transaction/idempotency thực sự. Mã ví dụ chỉ thể hiện vị trí XACK.
- Nếu handler lỗi, **không ACK**; nhưng phải có cơ chế recovery thực sự thì công việc mới được nhận lại.
- Nếu ACK timeout, kết quả chưa chắc chắn; XACK lại có thể trả 0. Đối soát thay vì kết luận handler cần chạy lại.
- Một số chữ ký API/serializer có thể thay đổi theo phiên bản Spring Data Redis; cần kiểm tra cấu hình Lettuce/Jedis thực tế.

### 15.1. Đọc pending của chính consumer

Một cách tạo offset để đọc lại lịch sử pending:

~~~java
StreamOffset<String> pendingOffset =
    StreamOffset.create(STREAM, ReadOffset.from("0-0"));
~~~

Offset này phù hợp với việc đọc lại pending của chính consumer trong consumer group, **không thay thế XAUTOCLAIM** cho trường hợp worker cũ đã chết.

### 15.2. BLOCK và kết nối riêng

Khi dùng **BLOCK** trong XREADGROUP, kết nối Redis có thể bị giữ chờ đến khi có entry. Đừng dùng cùng connection đó cho request HTTP cần GET/SET phản hồi ngay. Nên sử dụng connection/pool dành riêng cho consumer và đặt **command timeout** phía Java phù hợp với **BLOCK 2 giây** cộng độ dự phòng.

Ví dụ có 20 pod, mỗi pod 5 consumer BLOCK, riêng các consumer có thể giữ khoảng **100 connection** tới node tương ứng, chưa kể producer/cache/monitoring. Với Redis Cluster, phân bố theo shard phải được tính riêng.

### 15.3. Shutdown có kiểm soát

Dùng BLOCK hữu hạn cho phép vòng lặp định kỳ kiểm tra cờ dừng. Khi shutdown:

1. Ngừng nhận việc mới.
2. Đợi handler đang chạy hoàn tất trong giới hạn cho phép.
3. ACK những entry đã commit nghiệp vụ.
4. Đóng connection/pool.
5. Để pending chưa hoàn tất cho quy trình recovery, không xóa PEL tùy tiện.

## 16. Redis Cluster, replication và persistence

Một Stream key thuộc **một hash slot** trên Redis Cluster; PEL và consumer groups gắn với Stream đó. Những lệnh **XACK, XPENDING, XREADGROUP một key** được định tuyến tới node quản lý slot.

Nếu một lệnh XREADGROUP xử lý nhiều Stream key trên Cluster, phải xem ràng buộc **cùng hash slot**. Ví dụ các key:

~~~text
stream:{tenant42}:orders
stream:{tenant42}:payments
~~~

được đặt cùng slot bằng hash tag. Nhưng dồn toàn bộ tenant tải cao vào một slot có thể gây hot shard; chỉ nhóm các key thực sự cần thao tác chung.

### 16.1. Failover và trạng thái chưa chắc chắn

Redis replication thường bất đồng bộ. Một primary có thể phản hồi sau XADD, XREADGROUP hoặc XACK trước khi thay đổi được ghi bền vững/nhân bản đầy đủ. Khi failover, trạng thái Stream và PEL có thể khác những gì Java client vừa quan sát.

Độ bền thực tế phụ thuộc RDB/AOF, fsync, replication, backup và mô hình khôi phục. **Tính nguyên tử của một lệnh trên primary không tương đương exactly-once qua failover.**

### 16.2. TTL và eviction

TTL trên Stream key có thể xóa **toàn bộ Stream**. Chính sách eviction như allkeys-lru có thể loại bỏ key dưới áp lực bộ nhớ. Một hệ thống dùng Stream cho công việc quan trọng cần đánh giá **noeviction**, giới hạn dung lượng, persistence và lưu nguồn dữ liệu bền vững. Noeviction tránh loại bỏ theo eviction nhưng có thể khiến lệnh ghi trả OOM khi bộ nhớ đầy.

## 17. Quan sát và chẩn đoán

~~~bash
redis-cli XLEN lab:streams:orders
redis-cli XINFO STREAM lab:streams:orders
redis-cli XINFO GROUPS lab:streams:orders
redis-cli XINFO CONSUMERS lab:streams:orders billing
redis-cli XPENDING lab:streams:orders billing
redis-cli XPENDING lab:streams:orders billing - + 10
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO clients
~~~

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| XREADGROUP > trả rỗng, XPENDING lớn | Entry đã giao nhưng chưa ACK | Quét pending và phục hồi |
| Pending tăng liên tục | Handler chậm, ACK lỗi hoặc bỏ qua | Đo processing time, kiểm tra XACK |
| Group lag = 0 nhưng việc còn nhiều | Lag đọc mới khác pending | Theo dõi XPENDING |
| XACK trả 0 | ID đã ACK hoặc không thuộc PEL của group | Đối chiếu ID, key, group |
| Recovery claim nhiều lần | min-idle-time quá nhỏ hoặc worker lỗi | Tăng ngưỡng hợp lý, backoff, idempotency |
| Pending không còn payload | XDEL/XTRIM loại entry | Rà retention và cách đối soát |
| Consumer đã chết vẫn còn pending | Redis không tự bỏ trạng thái khi ngắt TCP | XAUTOCLAIM/XCLAIM |
| Duplicate ở database | Commit xong nhưng XACK lỗi | Dùng unique event ID và transaction |
| Entry mất khỏi pending nhưng chưa xử lý | XACK sớm hoặc xóa consumer/group | Audit luồng ACK và quản trị |
| Client timeout khi BLOCK | Command timeout/pool không phù hợp | Dùng connection riêng và ngân sách thời gian |
| CROSSSLOT khi đọc nhiều Stream | Stream key thuộc slot khác nhau | Thiết kế hash tag hoặc đọc riêng |
| Sau failover thiếu entry/ACK mới | Replication/persistence chưa đáp ứng | Đối soát nguồn sự thật và AOF/replica lag |

Metric tối thiểu: **XLEN**, throughput XADD, pending theo group, phân bố idle và delivery count, xử lý thành công/ACK, retry/claim/DLQ, latency p95/p99, reconnect, Redis memory và lag. Không chỉ dựa vào một chỉ số để suy luận trạng thái một entry cụ thể.

## 18. Bài thực hành tổng hợp

Chỉ sử dụng Redis local hoặc staging, prefix **lab:streams:**. Mọi ID minh họa phải được thay bằng kết quả thật.

### Bài 1 — Tạo Stream và pending

~~~bash
redis-cli DEL lab:streams:practice
redis-cli XADD lab:streams:practice '*' jobId A status new
redis-cli XADD lab:streams:practice '*' jobId B status new
redis-cli XGROUP CREATE lab:streams:practice workers 0

redis-cli XREADGROUP GROUP workers consumer-A \
  COUNT 1 STREAMS lab:streams:practice '>'

redis-cli XPENDING lab:streams:practice workers
~~~

Ghi lại ID của A và xác minh PEL tăng lên 1.

### Bài 2 — ACK rồi kiểm tra Stream

Thay ID dưới đây bằng ID A vừa nhận:

~~~bash
redis-cli XACK lab:streams:practice workers 1760000000000-0
redis-cli XPENDING lab:streams:practice workers
redis-cli XRANGE lab:streams:practice - +
~~~

Giải thích vì sao entry A vẫn xuất hiện trong XRANGE khi XACK đã thành công. Thử XACK lại cùng ID và xem kết quả 0.

### Bài 3 — Nhiều consumer và ownership

~~~bash
redis-cli XREADGROUP GROUP workers consumer-B \
  COUNT 1 STREAMS lab:streams:practice '>'

redis-cli XPENDING lab:streams:practice workers - + 10
redis-cli XINFO CONSUMERS lab:streams:practice workers
~~~

Thử đọc bằng **consumer-A** với offset 0. Vì sao nó không tự nhận pending đang thuộc consumer-B?

### Bài 4 — XAUTOCLAIM

Sau khi entry B đủ idle, ví dụ hơn 1000 ms trong môi trường test:

~~~bash
redis-cli XAUTOCLAIM lab:streams:practice workers recovery \
  1000 0-0 COUNT 10
~~~

Đọc cursor và payload được claim. Xử lý mô phỏng, sau đó XACK bằng ID thực tế.

### Bài 5 — Trim một entry pending

Tạo Stream test riêng, giao entry vào PEL rồi gọi XDEL hoặc XTRIM cho entry đó. So sánh **XRANGE**, **XPENDING** và kết quả recovery. Vì sao PEL không thể dùng như backup payload?

### Bài 6 — 20 pod Java và lỗi sau commit

Giả sử:

- Có 20 pod trong group billing.
- Worker ghi database bằng transaction.
- Một pod chết sau commit nhưng trước XACK.
- Recovery claim entry idle trên 2 phút.
- Có một loại payload không thể parse.

Thiết kế **idempotency key**, thời điểm ACK, ngưỡng claim, retry/backoff, DLQ, lưu trace và thời hạn retention. Giải thích vì sao không nên xóa consumer đang có pending.

### Bài 7 — So sánh group tạo từ 0 và $

Với Stream có sẵn 100 entry, tạo group A tại **0**, group B tại **$**. Gọi XREADGROUP ... > rồi thêm entry 101. Dự đoán group nào đọc backlog cũ và group nào chỉ đọc entry mới.

### Câu hỏi tự đánh giá

1. XACK sửa PEL hay xóa payload của entry khỏi Stream?
2. Điều gì khiến một entry xuất hiện trong PEL?
3. XPENDING tổng hợp khác chế độ chi tiết ở những trường nào?
4. Vì sao XREADGROUP với > có thể trả rỗng dù PEL còn nhiều ID?
5. Đọc offset 0 của consumer có thể nhận pending của consumer khác không?
6. Khi nào cần XCLAIM hoặc XAUTOCLAIM?
7. Vì sao claim quá sớm có thể tạo hai worker cùng thực hiện tác dụng phụ?
8. Cursor 0-0 của XAUTOCLAIM có nghĩa PEL rỗng không?
9. Tại sao XACK lần hai có thể trả 0?
10. Vì sao ACK trước commit database nguy hiểm?
11. Vì sao commit trước ACK đòi hỏi idempotency?
12. XTRIM có thể gây vấn đề gì khi group khác chưa ACK?
13. PEL có phải bản backup payload độc lập không?
14. XACK trong group billing có ACK hộ analytics không?
15. XGROUP DELCONSUMER khi còn pending gây nguy cơ gì?
16. Delivery count có bằng số lần handler xử lý thật không?
17. Redis Cluster ràng buộc gì khi thao tác nhiều Stream key?
18. TTL trên Stream key có expire riêng từng entry không?
19. Vì sao Streams không tự bảo đảm exactly-once xuyên database và API ngoài?
20. Worker BLOCK trong Java cần tổ chức connection và timeout ra sao?

**Điểm cần nhớ:** **XREADGROUP** giao thông điệp và tạo trạng thái **pending** trong PEL; **XACK** xác nhận và gỡ tham chiếu pending nhưng **không xóa payload khỏi Stream**. Dùng **XPENDING/XINFO** để quan sát và **XCLAIM/XAUTOCLAIM** để phục hồi công việc bị bỏ quên. Đặt **XACK sau khi commit nghiệp vụ**, thiết kế xử lý idempotent, và kiểm soát retention, failover, connection Java cùng quy trình DLQ để bảo đảm một hệ thống Streams đáng tin cậy.
