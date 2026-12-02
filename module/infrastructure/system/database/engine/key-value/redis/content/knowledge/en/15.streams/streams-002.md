# XADD, XLEN và chính sách đặt ID trong Redis Streams

Redis Streams là cấu trúc dữ liệu lưu một **chuỗi bản ghi có thứ tự**, thường dùng cho nhật ký sự kiện, hàng đợi công việc, tích hợp dịch vụ và những luồng cần consumer đọc lại dữ liệu. Khác với Redis List chỉ lưu phần tử theo vị trí, mỗi bản ghi trong Stream có **ID riêng** và một tập các cặp **field–value**. Hai lệnh quan trọng nhất để bắt đầu là **`XADD`**, dùng ghi bản ghi mới, và **`XLEN`**, dùng đếm số bản ghi hiện đang được giữ trong Stream.

Bài học thuộc chương **Streams** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung gắn với thiết kế khóa, bộ nhớ, TTL, lưu bền RDB/AOF, replication, Redis Cluster và ứng dụng Java. Điểm cốt lõi là **chính sách đặt ID**: ID có thể do Redis tự sinh hoặc do ứng dụng cung cấp, nhưng dù theo cách nào cũng phải thỏa thứ tự tăng của Stream. Thiết kế ID đúng giúp consumer định vị điểm đọc; thiết kế sai dễ dẫn đến lỗi ghi, nhầm thứ tự sự kiện hoặc khó xử lý retry.

**Sau bài học, bạn cần làm được:**

1. Đọc và viết cú pháp `XADD`, nhận biết một entry gồm ID và các cặp field–value.
2. Sử dụng `XLEN` đúng nghĩa: đếm **entry đang được giữ**, không phải tổng sự kiện từng xuất hiện hay số job chưa xử lý.
3. Phân biệt ID tự sinh `*`, ID tường minh `milliseconds-sequence` và ID một phần `milliseconds-*` trên phiên bản hỗ trợ.
4. Giải thích quy tắc ID tăng, lý do Redis từ chối ID lặp/đi lùi và giới hạn khi dùng ID như timestamp nghiệp vụ.
5. Chọn chính sách retention bằng `MAXLEN`/`MINID`, hiểu sự khác nhau giữa trimming chính xác và xấp xỉ.
6. Viết ví dụ Java cơ bản, nhận biết rủi ro liên quan retry, persistence, consumer groups và Redis Cluster.

## 1. Một Redis Stream lưu những gì?

Mô hình khái niệm:

```text
Key: events:orders
  ID 1700000000000-0
     type    -> ORDER_CREATED
     orderId -> 42
     source  -> checkout

  ID 1700000000000-1
     type    -> PAYMENT_APPROVED
     orderId -> 42
     source  -> payment

  ID 1700000000042-0
     type    -> ORDER_DISPATCHED
     orderId -> 42
     source  -> warehouse
```

Mỗi **entry** có:

- Một **ID** xác định vị trí trong Stream, ví dụ `1700000000000-1`.
- Ít nhất một **cặp field–value** trong yêu cầu `XADD`; các field do ứng dụng đặt, không phải các cột cố định như bảng SQL.
- Thứ tự trong Stream dựa trên **ID tăng**, không phải thứ tự bảng chữ cái của field hay tên sự kiện.

Các cặp field–value được biểu diễn bằng chuỗi byte. `type`, `orderId` là **field bên trong bản ghi**, không phải những Redis key độc lập. Một Stream được lưu dưới **một Redis key** và có kiểu dữ liệu `stream` khi gọi `TYPE`.

### 1.1. So sánh Stream với các cấu trúc khác

| Cấu trúc Redis | Đặc trưng | Phù hợp khi |
| --- | --- | --- |
| String | Một giá trị byte hoặc bộ đếm | Cache, token, counter |
| Hash | Nhiều cặp field–value dưới một key | Trạng thái hiện tại của đối tượng |
| List | Dãy phần tử theo vị trí, push/pop hai đầu | Queue đơn giản không cần định danh entry |
| Sorted Set | Member duy nhất có score, truy vấn theo score | Leaderboard, lịch tác vụ có score |
| **Streams** | Dãy **entry có ID tăng**, field–value và cơ chế consumer group | Event log, replay, phân phối việc có pending/ack |

Streams giúp lưu **nhiều lần xuất hiện của cùng một loại sự kiện**. Ví dụ 10 lần bấm nút có thể tạo 10 entry riêng, kể cả khi các field và value giống nhau, vì mỗi entry có ID khác nhau.

## 2. XADD: thêm một entry vào cuối Stream

Cú pháp cơ bản:

```text
XADD key * field value [field value ...]
```

Ý nghĩa:

1. `key`: Stream cần ghi.
2. `*`: yêu cầu Redis **tạo ID** mới theo cơ chế server.
3. `field value`: cặp dữ liệu của entry; cần có ít nhất một cặp.
4. Mỗi lần thành công, `XADD` trả về **ID của entry mới**, không chỉ trả `OK`.

Ví dụ:

```bash
redis-cli DEL lab:streams:02:orders
redis-cli XADD lab:streams:02:orders '*' type ORDER_CREATED orderId 42 source checkout
redis-cli XADD lab:streams:02:orders '*' type PAYMENT_APPROVED orderId 42 source payment
redis-cli TYPE lab:streams:02:orders
redis-cli XRANGE lab:streams:02:orders - +
```

Hai lệnh `XADD` đầu trả hai ID **khác nhau**, ví dụ minh họa:

```text
"1795914000000-0"
"1795914000001-0"
```

Hai số ID trên chỉ để minh họa định dạng; **ID thực tế phụ thuộc đồng hồ, trạng thái Stream và thứ tự Redis xử lý lệnh**. Không sao chép các ID ví dụ làm kết quả bắt buộc của lab.

`TYPE` trả `stream`, còn `XRANGE ... - +` đọc các entry hiện có theo ID từ nhỏ đến lớn. Ở đây `-` nghĩa là ID thấp nhất và `+` là ID cao nhất theo cú pháp của `XRANGE`; không phải phép cộng/trừ.

### 2.1. XADD tự tạo Stream khi key chưa tồn tại

Nếu key không tồn tại, `XADD` thông thường tạo **Stream mới** rồi thêm entry đầu tiên. Không cần gọi lệnh tạo schema như `CREATE TABLE` trước.

```bash
redis-cli DEL lab:streams:02:first
redis-cli EXISTS lab:streams:02:first
redis-cli XADD lab:streams:02:first '*' action LOGIN userId 7
redis-cli TYPE lab:streams:02:first
redis-cli XLEN lab:streams:02:first
```

Kết quả `EXISTS` trước khi thêm là `0`, sau `XADD` key có kiểu `stream` và `XLEN` là `1`.

**Nếu key đã tồn tại với kiểu khác** như String, Hash hoặc List, `XADD` trả lỗi `WRONGTYPE`. Redis không tự ghi đè dữ liệu cũ bằng Stream:

```bash
redis-cli SET lab:streams:02:not-stream hello
redis-cli XADD lab:streams:02:not-stream '*' action LOGIN
```

Lỗi kiểu dữ liệu thường phản ánh sai namespace hoặc sai luồng tạo key; không nên xóa key đang phục vụ ứng dụng chỉ để làm lệnh ghi thành công.

### 2.2. Một entry có thể chứa nhiều field

```bash
redis-cli XADD lab:streams:02:orders '*' type ORDER_UPDATED orderId 42 status packed version 3
```

Lệnh này tạo **một entry**, không phải bốn entry. Các field lần lượt là `type`, `orderId`, `status` và `version`. Redis không tự kiểm tra kiểu số `orderId`/`version`: đó là byte/string được client gửi, còn việc parse và kiểm tra schema thuộc trách nhiệm ứng dụng.

Không nên dùng mỗi field làm một Redis key rồi kỳ vọng `XLEN` đếm chúng; `XLEN` chỉ quan tâm số **entry của chính Stream key**.

## 3. XLEN: đếm số entry hiện đang có trong Stream

Cú pháp:

```text
XLEN key
```

Ví dụ độc lập để dễ kiểm chứng:

```bash
redis-cli DEL lab:streams:02:length
redis-cli XLEN lab:streams:02:length
redis-cli XADD lab:streams:02:length '*' event A
redis-cli XADD lab:streams:02:length '*' event B
redis-cli XADD lab:streams:02:length '*' event C
redis-cli XLEN lab:streams:02:length
```

`XLEN` trả `0` với key chưa tồn tại; sau ba lần `XADD` thành công, kết quả là `3`. Lệnh có độ phức tạp **O(1)**: Redis không phải quét toàn bộ Stream để đếm.

| Trạng thái | Kết quả XLEN |
| --- | --- |
| Stream có 3 entry đang được lưu | `3` |
| Stream chưa tồn tại | `0` |
| Stream hiện có 0 entry sau xóa/trim | `0` |
| Key tồn tại nhưng kiểu là String/Hash/List/... | Lỗi `WRONGTYPE` |

**XLEN không trả số lượng message đang chờ một consumer cụ thể.** Nó cũng không có nghĩa “số message chưa ACK”. Consumer group quản lý trạng thái đọc và Pending Entries List (PEL) theo cơ chế khác:

- `XREAD` đọc entry **không tự xóa entry** khỏi Stream.
- `XREADGROUP` giao entry cho consumer và có thể đưa nó vào trạng thái pending.
- `XACK` xác nhận xử lý entry trong nhóm, **không mặc định xóa entry khỏi Stream**.
- `XDEL`, `XTRIM` hoặc trimming tích hợp trong `XADD` có thể giảm số entry được giữ, vì chúng thay đổi dữ liệu Stream.

Do vậy, `XLEN = 1000` không chứng minh backlog công việc chưa xử lý là 1000. Muốn đánh giá consumer group còn bao nhiêu pending, cần xem `XPENDING`, `XINFO GROUPS` cùng các metric xử lý/độ trễ tại consumer.

### 3.1. Không suy số message đã từng phát từ XLEN

Giả sử producer đã ghi 10.000 entry, sau đó ứng dụng xóa hoặc trim 9.000 entry cũ. `XLEN` chỉ trả khoảng **1.000 entry còn giữ**, không phải 10.000. Nếu cần **tổng số sự kiện từng được ghi**, hãy dùng bộ đếm hoặc sổ ghi nhận riêng, có cơ chế độ bền và idempotency tương ứng.

## 4. Cấu trúc Stream ID: milliseconds-sequence

ID Stream phổ biến có dạng:

```text
<millisecondsTime>-<sequenceNumber>
```

Ví dụ:

```text
1700000000000-0
1700000000000-1
1700000000000-2
1700000000001-0
```

Hai thành phần chính:

- **millisecondsTime:** phần đầu, thông thường lấy theo **Unix time mili giây** khi Redis tạo ID tự động.
- **sequenceNumber:** phần sau, dùng phân biệt các entry có cùng phần mili giây.

Trong mô hình ID của Redis, mỗi thành phần là số nguyên không dấu 64 bit; việc sắp xếp ID là sắp xếp **theo số**: ưu tiên phần mili giây, sau đó phần sequence. Ví dụ:

```text
1700000000000-9   <  1700000000000-10
1700000000000-10  <  1700000000001-0
```

**Không nên so sánh ID bằng thứ tự từ điển của chuỗi văn bản** trong Java, vì `"9"` có thể bị so sai vị trí so với `"10"`. Nếu cần so sánh ở ứng dụng, hãy dùng API/kiểu ID được hỗ trợ hoặc parse hai thành phần thành số nguyên đủ phạm vi.

### 4.1. ID không phải chỉ là timestamp

Hai entry có thể được tạo **trong cùng một mili giây** nhưng có sequence khác nhau. Nếu ứng dụng cắt bỏ phần `-sequence` và chỉ lưu milli timestamp, hai entry sẽ có nguy cơ bị coi như cùng một ID.

ID do Redis sinh phản ánh **thứ tự thêm vào Stream**, không chứng minh thứ tự thực tế một sự kiện đã xảy ra ở bên ngoài Redis. Ví dụ event A được tạo lúc 10:00 nhưng mạng bị trễ, trong khi event B phát sinh lúc 10:01 và đến Redis trước; ID auto có thể đặt B trước A.

Nếu cần **event time**, hãy gửi nó thành **field riêng**:

```bash
redis-cli XADD lab:streams:02:orders '*' type ORDER_CREATED orderId 43 eventTime 2026-11-29T08:00:00Z
```

Khi đó:

- ID: thứ tự/định danh bản ghi trong Stream.
- `eventTime`: thời điểm do producer khai báo, cần kiểm chứng độ tin cậy.
- Thời điểm consumer đọc: một thời điểm **khác**, có thể sau nhiều giây/phút.

Không nên đồng nhất ba khái niệm này.

## 5. Chính sách 1 — Dùng `*` để Redis tự tạo ID

Đây là lựa chọn **phổ biến và thường được khuyến nghị** cho ứng dụng chỉ cần ID tăng đúng quy tắc Redis.

```bash
redis-cli DEL lab:streams:02:auto
redis-cli XADD lab:streams:02:auto '*' type LOGIN userId 42
redis-cli XADD lab:streams:02:auto '*' type LOGIN userId 43
redis-cli XRANGE lab:streams:02:auto - +
```

Redis sinh ID sao cho entry mới **lớn hơn ID cao nhất đã được ghi** trong Stream. Thông thường, phần mili giây dựa trên đồng hồ server, và phần sequence tăng khi cần thêm entry trong cùng mili giây. Nếu đồng hồ server đi lùi hoặc stream có ID gần nhất lớn hơn thời gian hiện tại, Redis vẫn phải đảm bảo ID mới tăng theo quy tắc Stream.

### 5.1. Lợi ích của ID tự sinh

- Ứng dụng không cần phối hợp nhiều producer để chọn ID.
- Hạn chế lỗi ID bị trùng hoặc lùi.
- Mỗi `XADD` trả ID thực tế để lưu tại log/bảng liên kết hoặc dùng làm điểm đọc tiếp theo.
- Hữu ích cho `XREAD` và consumer groups vì Stream đã có thứ tự.

**Giới hạn:** ID tăng trong một Stream **không** biến Redis thành một đồng hồ nguyên tử chung cho tất cả hệ thống hoặc nhiều Stream khác nhau. Khi Redis Cluster có nhiều Stream ở các node khác nhau, không thể suy ra thứ tự tổng thể chỉ từ các ID đó.

### 5.2. Cách lưu ID trả về

Một producer có thể ghi:

```text
resultId = XADD events:orders * type ORDER_CREATED orderId 42
store resultId in trace/log if necessary
```

Nếu consumer cần đọc từ sau một entry cụ thể, ID vừa trả là một mốc hữu ích. Tuy nhiên, không nên coi “đã nhận ID” là xác nhận sự kiện đã được đồng bộ bền vững lên disk hoặc replica trong mọi cấu hình: độ bền còn phụ thuộc AOF/RDB, replication và failover.

## 6. Chính sách 2 — Đặt ID tường minh

Redis cho phép đưa ID cụ thể thay vì `*`:

```text
XADD key milliseconds-sequence field value ...
```

Ví dụ trên Stream **hoàn toàn mới**:

```bash
redis-cli DEL lab:streams:02:manual
redis-cli XADD lab:streams:02:manual 1000-0 type A
redis-cli XADD lab:streams:02:manual 1000-1 type B
redis-cli XADD lab:streams:02:manual 1001-0 type C
redis-cli XRANGE lab:streams:02:manual - +
```

Đây là ba ID hợp lệ theo thứ tự tăng:

```text
1000-0  <  1000-1  <  1001-0
```

Khi đặt ID tường minh, ứng dụng chịu trách nhiệm đảm bảo ID entry mới **lớn hơn ID cuối cùng được sinh trước đó**. Ví dụ cố tình sai:

```bash
# Trùng ID đã có:
redis-cli XADD lab:streams:02:manual 1000-1 type DUPLICATE

# Thấp hơn ID cuối:
redis-cli XADD lab:streams:02:manual 999-9 type OLD

# Bằng ID đặc biệt thấp nhất không hợp lệ để thêm entry:
redis-cli XADD lab:streams:02:manual 0-0 type ZERO
```

Redis từ chối những yêu cầu trên. `XADD` không phải chức năng “upsert theo ID”: cùng một ID không thể được ghi đè bằng một entry khác. Nếu cần chỉnh sửa trạng thái của một nghiệp vụ, nên lưu trạng thái ở Hash/String theo business ID, không trông đợi `XADD` sửa entry cũ.

### 6.1. Đã trim/xóa entry thì có được tái sử dụng ID cũ không?

**Không được suy như vậy.** Quy tắc thứ tự không chỉ nhìn vào các entry còn hiển thị sau `XRANGE`. Stream vẫn có metadata về **ID cuối được sinh**. Nếu một entry cao nhất đã bị `XDEL` hoặc `XTRIM` xóa khỏi dữ liệu hiện hành, không thể mặc định dùng lại ID đó chỉ vì `XRANGE` không còn thấy nó.

Ví dụ có thể quan sát metadata bằng:

```bash
redis-cli XINFO STREAM lab:streams:02:manual
```

Thông tin như `last-generated-id` giúp hiểu vì sao Redis vẫn yêu cầu một ID mới lớn hơn mốc đã ghi. Việc can thiệp metadata bằng lệnh quản trị chuyên biệt không thuộc thao tác XADD bình thường và có thể phá giả định của consumer; không nên dùng để “sửa lỗi trùng ID” một cách tùy tiện.

### 6.2. Khi nào chọn ID thủ công?

Nó có thể hữu ích khi nhập dữ liệu lịch sử hoặc cần bảo tồn một thứ tự ID do hệ thống bên ngoài kiểm soát. Nhưng chỉ phù hợp khi producer **phối hợp được thứ tự** và không có writer khác đã ghi ID lớn hơn.

Ví dụ các sự kiện lịch sử đến không theo thứ tự, trong đó event timestamp 1000 tới sau event timestamp 2000:

```text
XADD history 2000-0 ...  -> thành công
XADD history 1000-0 ...  -> bị từ chối
```

Vì vậy, nếu sự kiện có thể đến muộn, thường tốt hơn là để Redis cấp **ID mới** và ghi `originalEventTime` như một field thay vì ép event time thành Stream ID.

## 7. Chính sách 3 — ID một phần `milliseconds-*`

Từ **Redis 7.0**, `XADD` hỗ trợ chỉ định phần milli timestamp, để Redis tự chọn phần sequence:

```text
XADD key milliseconds-* field value ...
```

Ví dụ:

```bash
redis-cli DEL lab:streams:02:partial
redis-cli XADD lab:streams:02:partial '1700000000000-*' event A
redis-cli XADD lab:streams:02:partial '1700000000000-*' event B
redis-cli XRANGE lab:streams:02:partial - +
```

Trong một Stream mới và không có writer khác, Redis có thể sinh:

```text
1700000000000-0
1700000000000-1
```

Đây là lựa chọn trung gian: ứng dụng **quyết định phần thời gian**, Redis quản lý sequence. Nó giảm lỗi hai producer cùng gán sequence `0` trong một mili giây, nhưng **không giải quyết được việc dữ liệu tới sai thứ tự theo thời gian**. Nếu Stream đã có ID với phần mili giây cao hơn và ứng dụng đưa một giá trị milliseconds thấp hơn, Redis vẫn không thể thêm entry mà vi phạm quy tắc ID tăng.

| Chính sách | Ví dụ | Ai chọn thời gian? | Ai chọn sequence? | Đánh đổi |
| --- | --- | --- | --- | --- |
| Tự động hoàn toàn | `XADD k * f v` | Redis | Redis | Đơn giản, ít lỗi producer |
| Tường minh hoàn toàn | `XADD k 1000-3 f v` | Ứng dụng | Ứng dụng | Tự điều phối để bảo đảm ID tăng |
| Một phần (Redis 7+) | `XADD k 1000-* f v` | Ứng dụng | Redis | Vẫn phải bảo đảm phần thời gian không đi lùi |

**Khuyến nghị thiết kế:** chỉ dùng ID tường minh/một phần khi có lý do rõ ràng và đã định nghĩa cách xử lý sự kiện muộn, retry và writer đồng thời; còn lại ưu tiên `*`.

## 8. Những lỗi ID thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Redis từ chối ID trùng | Hai producer chọn cùng `milliseconds-sequence` | Dùng `*` hoặc phối hợp ID |
| Redis từ chối ID nhỏ hơn trước | Ghi sự kiện ngoài thứ tự vào Stream | Giữ event time trong field và để Redis cấp ID |
| Dùng `0-0` cho entry đầu | ID `0-0` không hợp lệ để thêm entry | Dùng `*` hoặc ID hợp lệ lớn hơn 0-0 |
| `XADD` tự sinh ID không đúng với giờ sự kiện | ID phản ánh lúc ghi vào Redis và tính đơn điệu | Gửi event timestamp ở field riêng |
| Producer thấy timeout rồi retry tạo entry mới | Lệnh đầu có thể đã thành công dù client mất reply | Áp dụng idempotency theo business event ID |
| So sánh ID như String | Thứ tự chuỗi không luôn trùng thứ tự số | Parse ID hoặc dùng API có hiểu Stream ID |
| Dùng `milliseconds-*` với Redis quá cũ | Tính năng cần Redis 7.0+ | Xác minh phiên bản, dùng `*` hoặc ID đầy đủ |

### 8.1. Timestamp milli và sequence có giới hạn biểu diễn

Redis dùng hai thành phần số nguyên không dấu trong mô hình ID. Với client Java, hãy tránh ép mọi thành phần ID vào `int` (32-bit) hoặc cắt bỏ sequence. Nếu một thư viện biểu diễn ID bằng String, có thể giữ nguyên chuỗi để gửi lại Redis; nếu cần tự so sánh số, dùng cấu trúc so sánh **theo từng thành phần** với phạm vi đủ lớn.

## 9. MAXLEN: đặt giới hạn số entry ngay khi XADD

Stream thường tăng theo thời gian. Nếu producer liên tục `XADD` mà không có chính sách giữ lại, bộ nhớ Redis sẽ tăng theo số entry và kích thước payload. Redis cho phép **trim** ngay trong lệnh `XADD`:

```text
XADD key MAXLEN [= | ~] maxEntries * field value ...
```

Ví dụ giới hạn chính xác:

```bash
redis-cli DEL lab:streams:02:bounded
redis-cli XADD lab:streams:02:bounded MAXLEN = 3 '*' event A
redis-cli XADD lab:streams:02:bounded MAXLEN = 3 '*' event B
redis-cli XADD lab:streams:02:bounded MAXLEN = 3 '*' event C
redis-cli XADD lab:streams:02:bounded MAXLEN = 3 '*' event D
redis-cli XLEN lab:streams:02:bounded
redis-cli XRANGE lab:streams:02:bounded - +
```

Sau bốn lần `XADD`, với `MAXLEN = 3`, Stream còn **ba entry mới nhất** theo thứ tự ID; entry `A` đã bị trim. `XLEN` trả `3`. Dấu `=` yêu cầu mức giới hạn **chính xác** theo cú pháp của lệnh.

### 9.1. Vì sao Redis có MAXLEN xấp xỉ `~`?

```bash
redis-cli XADD lab:streams:02:bounded MAXLEN ~ 3 '*' event E
redis-cli XLEN lab:streams:02:bounded
```

`MAXLEN ~ 3` là **ngưỡng xấp xỉ**, không phải cam kết ngay sau lệnh `XLEN ≤ 3`. Redis có thể giữ số entry nhiều hơn một chút vì việc trim theo những đơn vị biểu diễn nội bộ giúp giảm chi phí xử lý, nhất là Stream ghi liên tục.

| Cách viết | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `MAXLEN = N` | Duy trì giới hạn entry chính xác sau XADD | Có thể tốn thêm chi phí trim |
| `MAXLEN ~ N` | Trim xấp xỉ khi thuận lợi | Thường hiệu quả hơn; có thể vượt N |
| Không có MAXLEN | Không giới hạn bằng số entry ngay trong XADD | Cần cơ chế retention khác |

**Cảnh báo về memory:** giới hạn `N` entry **không phải** giới hạn `N` byte. Nếu một entry mang payload vài MB, Stream chỉ có vài trăm entry vẫn tiêu thụ nhiều RAM. Hãy kiểm soát kích thước field/value và số lượng key trong hệ thống.

### 9.2. Trimming và consumer group

Trimming làm entry cũ biến mất khỏi **dữ liệu Stream đang được giữ**. Consumer đọc chậm có thể **không còn truy cập được payload** của entry đã bị trim. Nếu dùng consumer group và Pending Entries List, quan hệ giữa xóa/trim entry và metadata pending phụ thuộc phiên bản/lựa chọn lệnh; **đừng mặc định trim đồng nghĩa ACK** hoặc chắc chắn pending được xử lý an toàn.

Với workflow có yêu cầu không mất job, hãy thiết kế retention dựa trên mức xử lý thực tế, theo dõi pending/lag và thử nghiệm tình huống consumer offline trước khi đặt `MAXLEN` quá nhỏ.

## 10. MINID: đặt ngưỡng giữ dữ liệu theo ID

Khác `MAXLEN` giới hạn theo **số lượng entry**, `MINID` trim những entry có ID **nhỏ hơn ngưỡng ID chỉ định**, tùy chính sách chính xác hoặc xấp xỉ:

```text
XADD key MINID [= | ~] thresholdId * field value ...
```

Ví dụ trên Redis 6.2+:

```bash
redis-cli DEL lab:streams:02:retained
redis-cli XADD lab:streams:02:retained 1000-0 event old-A
redis-cli XADD lab:streams:02:retained 2000-0 event old-B
redis-cli XADD lab:streams:02:retained 3000-0 event current
redis-cli XADD lab:streams:02:retained MINID = 2000-0 4000-0 event newest
redis-cli XRANGE lab:streams:02:retained - +
redis-cli XLEN lab:streams:02:retained
```

Theo quy tắc trim chính xác, entry ID `1000-0` bị loại vì nhỏ hơn `2000-0`; các entry `2000-0`, `3000-0` và `4000-0` vẫn được giữ. `XLEN` là **3**.

### 10.1. MINID và ngày lưu trữ

Nếu ID được Redis **tự sinh** và chủ yếu tương ứng thời gian ghi vào Redis, ứng dụng có thể tính threshold ID cho mốc retention (ví dụ đầu ngày theo Unix timestamp milli) và dùng `MINID` để bỏ entry cũ hơn mốc ID đó.

Nhưng **MINID không tự đọc field `eventTime`**. Nếu producer gửi sự kiện muộn rồi để Redis sinh ID hiện tại, entry đó có ID mới và sẽ không bị trim theo ngưỡng **thời gian xảy ra sự kiện gốc**. Muốn retention theo business event time cần cách thiết kế khác hoặc chính sách lưu trữ/biên tập dữ liệu phù hợp.

`MINID ~` là trim **xấp xỉ**, có thể giữ các entry dưới ngưỡng lâu hơn; không dùng khi điều kiện pháp lý yêu cầu xóa chính xác đến từng entry vào một mốc deadline.

### 10.2. MAXLEN và MINID là hai chiến lược khác nhau

| Mục tiêu | Hướng phù hợp |
| --- | --- |
| Chỉ giữ khoảng 100.000 entry gần nhất | `MAXLEN ~ 100000` |
| Cố gắng giới hạn chính xác 100.000 entry sau mỗi ghi | `MAXLEN = 100000` |
| Giữ các entry có ID từ mốc X trở đi | `MINID = X` |
| Trim theo ngưỡng ID với ưu tiên hiệu năng | `MINID ~ X` |
| Dọn toàn bộ Stream sau một thời hạn cố định | `EXPIRE` ở cấp **key** hoặc cơ chế xóa riêng |

Không thể mặc định `MAXLEN` và `MINID` là các điều kiện có thể dùng đồng thời trong **một** `XADD`: các biểu thức trim là những lựa chọn thay thế nhau trong cú pháp lệnh. Có thể xây quy trình vận hành riêng nếu nghiệp vụ cần cả hai giới hạn.

## 11. NOMKSTREAM: không tự tạo Stream còn thiếu

Tùy chọn `NOMKSTREAM` giúp từ chối tạo Stream mới khi key chưa tồn tại:

```text
XADD key NOMKSTREAM * field value ...
```

Ví dụ trên phiên bản hỗ trợ (Redis 6.2+):

```bash
redis-cli DEL lab:streams:02:must-exist
redis-cli XADD lab:streams:02:must-exist NOMKSTREAM '*' event ignored
redis-cli EXISTS lab:streams:02:must-exist
```

`XADD` không tạo Stream mới và trả Null Reply; `EXISTS` vẫn là `0`. Nếu key **đã là Stream**, `XADD ... NOMKSTREAM` vẫn có thể ghi entry mới.

Lựa chọn này hữu ích nếu kiến trúc yêu cầu **chỉ ghi vào những Stream đã được khởi tạo/cấu hình**. Nó tránh một lỗi chính tả tên key âm thầm tạo Stream mới, nhưng cần nhớ: key đã hết hạn/xóa thì producer dùng `NOMKSTREAM` không thể ghi lại cho đến khi Stream được tạo lại.

## 12. TTL của Stream khác retention từng entry

Redis phân biệt:

- **TTL của key Stream:** `EXPIRE events:orders 86400` làm **cả Stream key** hết hạn sau một thời gian.
- **Trimming theo entry:** `MAXLEN`/`MINID` loại entry cũ nhưng vẫn giữ các entry còn lại dưới cùng key.
- **Acknowledgment của consumer:** `XACK` tác động đến trạng thái pending của nhóm, không tự tương đương xóa entry hoặc đặt TTL.

Ví dụ:

```bash
redis-cli DEL lab:streams:02:ttl
redis-cli XADD lab:streams:02:ttl '*' type A
redis-cli EXPIRE lab:streams:02:ttl 120
redis-cli TTL lab:streams:02:ttl
redis-cli XADD lab:streams:02:ttl '*' type B
redis-cli TTL lab:streams:02:ttl
```

`XADD` vào Stream hiện có thường **giữ deadline TTL của key**, không xóa TTL như `SET` ghi đè một Redis String. Vì thế, nếu dùng `EXPIRE` để tạo Stream theo lô ngày và muốn key tự hết hạn, đừng nhầm việc thêm entry mới với việc gia hạn thời gian sống.

Nếu **mỗi entry** cần thời gian sống riêng, `EXPIRE` ở cấp key không đáp ứng được. Hãy thiết kế theo nhiều Stream theo ngày/tenant, cơ chế trimming thích hợp, hoặc hệ thống lưu trữ khác.

### 12.1. Redis không tự động dọn Stream khi consumer đọc

`XREAD` hay `XREADGROUP` **không** xóa entry sau khi đọc. Một Stream có thể tiếp tục lớn ngay cả khi tất cả consumer đã nhận và ACK xong, nếu không có chính sách trim/delete.

Vì vậy một thiết kế vận hành cần tách rõ **retention** (giữ bao lâu) và **consumer state** (đã xử lý hay chưa), không suy từ `XLEN` rằng có bao nhiêu công việc “chưa xong”.

## 13. Thứ tự ghi, producer đồng thời và retry

Một Stream có nhiều producer có thể nhận `XADD` từ các kết nối khác nhau. Redis xử lý các lệnh theo thứ tự thực thi trên primary và cấp ID tự động **tăng dần**. Tuy nhiên, đó không nhất thiết là thứ tự sự kiện được tạo ở nguồn hay thứ tự giao dịch trong cơ sở dữ liệu chính.

```mermaid
sequenceDiagram
    participant A as Producer A
    participant B as Producer B
    participant R as Redis Stream
    A->>A: Tạo event A lúc t1
    B->>B: Tạo event B lúc t2
    B->>R: XADD events * event B
    R-->>B: ID nhỏ hơn
    A->>R: XADD events * event A
    R-->>A: ID lớn hơn
    Note over R: Thứ tự Stream là B rồi A
```

Đừng dùng Stream ID tự sinh làm chứng cứ một event chắc chắn đã xảy ra trước event khác trong hệ thống phân tán. Nếu cần **ordering theo aggregate** (ví dụ cùng một order), hãy cân nhắc đặt field `version`/`sequence` theo cơ chế transaction của aggregate và kiểm tra ở consumer.

### 13.1. Retry sau timeout có thể tạo entry trùng

Tình huống:

1. Producer gửi `XADD ... * type ORDER_CREATED orderId 42`.
2. Redis **đã ghi** entry và trả ID, nhưng phản hồi bị mất trên mạng.
3. Producer timeout và gửi lại cùng sự kiện với `*`.
4. Redis tạo **entry mới có ID khác**, dù business event giống nhau.

`XADD` không có cơ chế dedup theo field `orderId` hoặc `eventId` tích hợp. Thêm một ID nghiệp vụ giúp consumer xác định trùng:

```bash
redis-cli XADD lab:streams:02:orders '*' eventId evt-42-1 type ORDER_CREATED orderId 42
```

Nhưng **chỉ đưa eventId vào field chưa tự chống trùng**; consumer hoặc producer cần có sổ idempotency/unique constraint phù hợp. Nếu kết hợp kiểm tra và ghi trên nhiều key Redis, có thể cần Lua/transaction và thiết kế same-slot trong Cluster, cùng với phân tích failover/persistence.

### 13.2. XADD nguyên tử, không phải cam kết exactly-once

Mỗi lệnh `XADD` thành công là thao tác thêm entry nguyên tử ở Redis primary. Từ đó không thể suy ra:

- Một sự kiện nghiệp vụ chỉ được phát đúng một lần trong mọi tình huống mạng.
- Entry đã được fsync lên đĩa khi Redis phản hồi.
- Mọi replica đã nhận được entry trước failover.
- Consumer đã xử lý thành công hay dữ liệu ngoại vi đã commit.

Để đạt độ tin cậy cao, cần xác định yêu cầu bền vững, cấu hình RDB/AOF/replication, chiến lược retry/idempotency và mô hình consumer group phù hợp.

## 14. Mối liên hệ giữa XADD, XREAD và consumer groups

Mặc dù bài này tập trung vào `XADD`/`XLEN`, hiểu luồng đi của ID giúp tránh các lỗi khi học chương Streams tiếp theo:

```mermaid
flowchart LR
    Producer["Producer"] -->|"XADD *"| Stream["Redis Stream: entry có ID"]
    Stream -->|"XREAD"| Reader["Reader lưu last-seen ID"]
    Stream -->|"XREADGROUP"| Group["Consumer group"]
    Group -->|"Pending/ACK"| Worker["Consumer xử lý"]
    Stream -->|"XDEL/XTRIM/retention"| Cleanup["Dữ liệu cũ bị loại"]
```

### 14.1. Đọc lại từ một mốc ID

```bash
redis-cli XRANGE lab:streams:02:orders - +
redis-cli XREAD COUNT 10 STREAMS lab:streams:02:orders 0-0
```

`XREAD ... 0-0` lấy các entry có ID **lớn hơn** `0-0`, tức thường đọc lại các entry hiện đang được giữ trong Stream. `XREAD` dùng quy tắc đọc theo mốc ID, không tạo một “vị trí offset” kiểu mảng `0,1,2,...`.

`XREAD STREAMS key $` lại mang ngữ nghĩa khác: bắt đầu từ **cuối Stream ở thời điểm gọi** để chờ/nhận dữ liệu mới theo cách dùng phù hợp; nó không phải cách yêu cầu tải toàn bộ lịch sử.

### 14.2. Tại sao XLEN không phải consumer lag?

Giả sử Stream có 100 entry:

- Consumer group A đã đọc và ACK 100 entry.
- Consumer group B mới đọc 10 entry.
- Cả hai nhìn thấy cùng key Stream với `XLEN = 100`.

Rõ ràng `XLEN` không thể đồng thời là số chưa xử lý của cả A và B. Metric tiến độ phải xét **trạng thái theo group**, số pending và ID giao cuối, kết hợp với việc một số entry có thể đã bị trim.

Một số lệnh quan sát liên quan:

```bash
redis-cli XINFO STREAM lab:streams:02:orders
redis-cli XINFO GROUPS lab:streams:02:orders
```

Nếu chưa tạo group, `XINFO GROUPS` chỉ trả danh sách rỗng. Lệnh `XPENDING` cần **tên group đã tồn tại** để xem pending; không sử dụng một tên group bịa ra rồi coi lỗi là dữ liệu backlog bằng 0.

## 15. XINFO STREAM: xem metadata, ID cuối và độ dài

`XINFO STREAM key` giúp kiểm tra một Stream đang tồn tại, ví dụ:

```bash
redis-cli XINFO STREAM lab:streams:02:orders
```

Thông tin được trả về thường gồm:

| Trường metadata | Ý nghĩa |
| --- | --- |
| `length` | Số entry hiện được giữ, tương ứng khái niệm `XLEN` |
| `first-entry` | Entry sớm nhất còn giữ (nếu có) |
| `last-entry` | Entry muộn nhất còn giữ (nếu có) |
| `last-generated-id` | ID cuối cùng đã được sinh, quan trọng với quy tắc tăng ID |
| `entries-added` | Bộ đếm entry từng thêm trên phiên bản hỗ trợ; khác với số còn giữ |
| `groups` | Số consumer group gắn với Stream |

Danh sách field chính xác có thể khác giữa các phiên bản Redis. `XINFO STREAM` **không thay thế** thiết kế tracking tổng sự kiện bền vững ở cấp nghiệp vụ; metadata có thể chịu tác động của tạo lại Stream, thao tác quản trị và vòng đời key.

### 15.1. Kiểm tra trước khi thêm ID thủ công

Nếu ứng dụng quyết định sử dụng ID tường minh, có thể đọc metadata để hỗ trợ chẩn đoán:

```text
XINFO STREAM history
  last-generated-id: 3000-0

XADD history 2000-0 type OLD   -> từ chối
XADD history 4000-0 type NEW   -> có thể thành công nếu không có writer chen giữa
```

**Không làm `XINFO` rồi `XADD` như một cơ chế đảm bảo độc quyền khi có nhiều producer.** Hai lệnh tách biệt vẫn có race condition. Để dễ vận hành, dùng `*` hoặc thiết kế phân phối ID đáng tin cậy.

## 16. Java và Spring Data Redis: ghi entry, lấy ID và XLEN

Với Java, các thư viện như Lettuce, Jedis hoặc Spring Data Redis giúp mã hóa RESP và chuyển Stream ID thành đối tượng Java. Ví dụ đơn giản với `StringRedisTemplate`:

```java
import java.util.Map;

import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class OrderEventPublisher {
    private final StringRedisTemplate redis;

    public OrderEventPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String publishCreated(String eventId, String orderId) {
        Map<String, String> fields = Map.of(
            "eventId", eventId,
            "type", "ORDER_CREATED",
            "orderId", orderId
        );

        // Thông thường Redis tự sinh ID khi dùng overload add(key, map).
        RecordId recordId = redis.opsForStream().add(
            "events:orders", fields
        );
        if (recordId == null) {
            throw new IllegalStateException("No Stream ID returned");
        }
        return recordId.getValue();
    }

    public long retainedLength() {
        Long length = redis.opsForStream().size("events:orders");
        if (length == null) {
            throw new IllegalStateException("No XLEN result");
        }
        return length;
    }
}
```

Trong các phiên bản Spring Data Redis có API này:

- `opsForStream().add(key, fields)` tương ứng ghi một entry với `XADD` và nhận `RecordId`.
- `opsForStream().size(key)` tương ứng `XLEN`.
- `recordId.getValue()` giữ chuỗi ID để dùng trong log/tracking.
- `Map.of` cần Java 9 trở lên; khi ứng dụng dùng Java thấp hơn, cần tạo Map bằng API tương ứng.

**Kiểm tra phiên bản thư viện** trước khi sao chép code vào sản phẩm: overload, kiểu generic, serializer và cách xử lý pipeline/transaction có thể khác. Khi hoạt động trong pipeline hoặc transaction, một số API có thể không trả kết quả ngay tại chỗ; code minh họa dành cho lời gọi đồng bộ thông thường.

### 16.1. Những quy tắc nên áp dụng trong publisher Java

1. **Schema có chủ đích:** dùng field `type`, `eventId`, `aggregateId`, `aggregateVersion`, `occurredAt` khi phù hợp, định nghĩa version/schema tiến hóa.
2. **Định danh nghiệp vụ:** `eventId` phải đủ ổn định để deduplicate, không nhầm nó với Stream ID.
3. **Không nhồi dữ liệu lớn:** Stream entry lưu payload theo byte; payload nhiều MB làm tăng RAM, replication, latency.
4. **Timeout và retry:** nếu không nhận phản hồi, trạng thái ghi có thể chưa chắc chắn; retry mù có thể tạo entry trùng.
5. **Mức bền dữ liệu:** lựa chọn RDB/AOF và kiến trúc publish phải theo yêu cầu mất dữ liệu cho phép.
6. **Bảo vệ thông tin:** tránh đưa token, PII hoặc bí mật vào payload/log khi không cần thiết.

### 16.2. Vì sao không dùng ID tự sinh làm primary key nghiệp vụ?

Stream ID được sinh **theo từng Stream**. Nếu ứng dụng xóa và tạo lại Stream, ID có thể thay đổi theo vòng đời key; nếu di chuyển sự kiện qua các Stream, ID cũng không phải định danh chung của cùng event. Hãy dùng **business event ID** độc lập (UUID hoặc ID có bảo đảm duy nhất) trong payload để truy vết xuyên dịch vụ.

## 17. Redis Cluster, key naming và giới hạn multi-key

`XADD`/`XLEN` thao tác trên **một Stream key**, nên có thể định tuyến tới hash slot của key đó. Một số thao tác đọc trên **nhiều Stream** có ràng buộc về hash slot trong Redis Cluster; client không tự bỏ qua điều kiện same-slot chỉ vì nó hỗ trợ cluster-aware routing.

Ví dụ namespace:

```text
events:{tenant42}:orders
events:{tenant42}:payments
events:{tenant42}:notifications
```

Hash tag `{tenant42}` đưa các key về cùng slot để hỗ trợ các thao tác đa-key nếu cần. Tuy nhiên, tập trung quá nhiều Stream của tenant lớn vào một slot có thể gây hot slot. Nếu mỗi Stream chỉ cần ghi/đọc riêng, không nhất thiết phải cố ý đưa mọi Stream vào cùng slot.

### 17.1. Một Stream là một key — đừng nhầm với phân mảnh entry

Redis Cluster phân phối **key**, không tự phân tán từng entry của một Stream duy nhất lên nhiều primary. Một Stream nhận hàng chục nghìn entry mỗi giây có thể thành hot key dù cụm có nhiều node. Có thể cân nhắc chia theo tenant/partition/aggregate, nhưng khi đó **không còn một thứ tự ID toàn cục** giữa mọi shard.

## 18. Hiệu năng, bộ nhớ và khả năng vận hành

| Thao tác | Đặc điểm chi phí | Điều cần đo |
| --- | --- | --- |
| `XADD` không trim | Thường O(1) trung bình cho thêm entry | Throughput, p95/p99 latency, kích thước entry |
| `XADD ... MAXLEN/MINID` | Có thêm chi phí trim theo số entry bị loại | CPU, tần suất trim, retained length |
| `XLEN` | O(1) | Tốc độ tăng/giảm số entry |
| `XRANGE` lấy nhiều entry | Chi phí theo số phần tử và byte trả về | Kích thước reply, network, RAM client |
| `XINFO STREAM` | Đọc metadata Stream | Thông tin phục vụ chẩn đoán |

Những nguyên tắc vận hành quan trọng:

- **Không xem XLEN là giới hạn bộ nhớ.** Cùng số entry nhưng payload lớn có thể tốn RAM hơn rất nhiều.
- **Không trim quá nhanh khi consumer chậm.** Consumer có thể mất payload trước khi xử lý lại.
- **Không dùng MAXLEN xấp xỉ nếu cần ngưỡng cứng.** `~` có thể giữ nhiều hơn số chỉ định.
- **Không chèn ID theo thời gian ngoài Redis nếu producer không phối hợp.** Sai thứ tự có thể gây lỗi XADD.
- **Không suy từ ID mà bỏ qua event-time**. Đến trễ và clock skew tạo thứ tự khác ở nguồn.
- **Không cho client tùy ý tạo key Stream không giới hạn.** Có thể phát sinh nhiều key/field với chi phí bộ nhớ và vận hành.

Một số lệnh kiểm tra:

```bash
redis-cli XLEN lab:streams:02:orders
redis-cli XINFO STREAM lab:streams:02:orders
redis-cli MEMORY USAGE lab:streams:02:orders
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`SLOWLOG` theo dõi thời gian Redis thực thi lệnh, không tính đầy đủ network RTT hoặc giải mã payload trong JVM. Cần đo thêm latency và memory phía ứng dụng.

## 19. Lab thực hành từng bước trên Redis riêng

Chạy trên một instance **lab/test**, không dùng khóa đang phục vụ ứng dụng thật. Tiền tố `lab:streams:02:` giúp tránh trùng namespace.

### Bài A — XADD tự tạo Stream và XLEN

```bash
redis-cli DEL lab:streams:02:lab
redis-cli XLEN lab:streams:02:lab

redis-cli XADD lab:streams:02:lab '*' type USER_REGISTERED userId 7
redis-cli XADD lab:streams:02:lab '*' type USER_LOGGED_IN userId 7
redis-cli XLEN lab:streams:02:lab
redis-cli XRANGE lab:streams:02:lab - +
redis-cli TYPE lab:streams:02:lab
```

Hãy ghi lại hai ID Redis trả về và giải thích vì sao `XLEN` là `2` dù cả hai entry cùng có `userId 7`.

### Bài B — ID tường minh và lỗi thứ tự

```bash
redis-cli DEL lab:streams:02:manual-lab
redis-cli XADD lab:streams:02:manual-lab 100-0 event A
redis-cli XADD lab:streams:02:manual-lab 100-1 event B
redis-cli XADD lab:streams:02:manual-lab 101-0 event C

# Cố ý lỗi:
redis-cli XADD lab:streams:02:manual-lab 100-1 event DUPLICATE
redis-cli XADD lab:streams:02:manual-lab 99-5 event TOO_OLD

redis-cli XLEN lab:streams:02:manual-lab
redis-cli XINFO STREAM lab:streams:02:manual-lab
```

Hai lệnh lỗi không tạo entry mới; `XLEN` vẫn là `3`. Hãy giải thích ý nghĩa của `last-generated-id`.

### Bài C — ID một phần (Redis 7+)

```bash
redis-cli DEL lab:streams:02:partial-lab
redis-cli XADD lab:streams:02:partial-lab '1700000000000-*' event A
redis-cli XADD lab:streams:02:partial-lab '1700000000000-*' event B
redis-cli XRANGE lab:streams:02:partial-lab - +
```

Dự đoán cách Redis chọn sequence và giải thích vì sao đây không phải cách ghi lại sự kiện đến muộn sau một entry có phần mili giây lớn hơn.

### Bài D — MAXLEN chính xác

```bash
redis-cli DEL lab:streams:02:maxlen-lab
redis-cli XADD lab:streams:02:maxlen-lab MAXLEN = 2 '*' event A
redis-cli XADD lab:streams:02:maxlen-lab MAXLEN = 2 '*' event B
redis-cli XADD lab:streams:02:maxlen-lab MAXLEN = 2 '*' event C
redis-cli XLEN lab:streams:02:maxlen-lab
redis-cli XRANGE lab:streams:02:maxlen-lab - +
```

Hãy kiểm tra lệnh cuối còn những entry nào và vì sao `XLEN` bằng 2. Thay `=` bằng `~` trong một môi trường lab lớn hơn, quan sát rằng kích thước có thể vượt ngưỡng.

### Bài E — MINID chính xác

```bash
redis-cli DEL lab:streams:02:minid-lab
redis-cli XADD lab:streams:02:minid-lab 1000-0 event A
redis-cli XADD lab:streams:02:minid-lab 2000-0 event B
redis-cli XADD lab:streams:02:minid-lab 3000-0 event C
redis-cli XADD lab:streams:02:minid-lab MINID = 2000-0 4000-0 event D
redis-cli XLEN lab:streams:02:minid-lab
redis-cli XRANGE lab:streams:02:minid-lab - +
```

Hãy giải thích vì sao ID `1000-0` bị loại nhưng `2000-0` còn được giữ.

### Bài F — NOMKSTREAM và lỗi sai kiểu

```bash
redis-cli DEL lab:streams:02:no-create
redis-cli XADD lab:streams:02:no-create NOMKSTREAM '*' event A
redis-cli EXISTS lab:streams:02:no-create

redis-cli SET lab:streams:02:wrongtype hello
redis-cli XLEN lab:streams:02:wrongtype
redis-cli XADD lab:streams:02:wrongtype '*' event B
```

Lệnh `NOMKSTREAM` trên key không tồn tại không tạo Stream; các lệnh Stream trên String trả `WRONGTYPE`.

### Bài G — XLEN không phải số entry chưa ACK

```bash
redis-cli DEL lab:streams:02:consumer-lab
redis-cli XADD lab:streams:02:consumer-lab '*' task A
redis-cli XADD lab:streams:02:consumer-lab '*' task B
redis-cli XLEN lab:streams:02:consumer-lab
redis-cli XRANGE lab:streams:02:consumer-lab - +
```

Lập luận: việc `XRANGE`/`XREAD` đọc hai entry **không làm XLEN giảm**. Thảo luận cách consumer groups, pending và `XACK` thay đổi **trạng thái giao việc** chứ không đồng nghĩa xóa entry.

## 20. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “XADD trả OK như SET.” | `XADD` trả **ID entry mới** |
| “Mỗi field–value là một entry.” | Một `XADD` có thể tạo entry chứa nhiều cặp field–value |
| “XLEN đếm số lần từng ghi kể từ lúc hệ thống chạy.” | Nó đếm entry **hiện còn giữ** |
| “XLEN là số message chưa xử lý.” | Consumer group/pending là trạng thái riêng |
| “XREAD hoặc XACK xóa entry.” | Không mặc định xóa nội dung Stream |
| “ID chỉ có một timestamp.” | ID gồm `milliseconds-sequence` |
| “ID tăng chứng minh event time tăng.” | Nó biểu thị thứ tự append vào Stream |
| “Cứ xóa entry cũ thì dùng lại được ID đó.” | Stream lưu last-generated ID, vẫn cần ID mới lớn hơn |
| “Gửi lại XADD * sau timeout chắc chắn không sinh bản ghi trùng.” | Retry có thể tạo ID mới cho cùng business event |
| “XADD với ID tường minh là upsert.” | Không thể ghi đè entry cũ theo ID |
| “MAXLEN ~ N giữ đúng N entry.” | Xấp xỉ, có thể vượt N |
| “MAXLEN N nghĩa là Stream tối đa N byte.” | Đó là **số entry**, không phải số byte |
| “MINID lọc theo field eventTime.” | MINID so theo **Stream ID** |
| “NOMKSTREAM sẽ tự tạo Stream khi key thiếu.” | Ngược lại: tránh tạo mới |
| “TTL gắn riêng cho từng entry.” | `EXPIRE` gắn cho **cả key Stream** |
| “XADD đảm bảo entry có ở mọi replica ngay.” | Cần xét replication và persistence |
| “Java có thể sắp xếp ID bằng so sánh String thường.” | Phải so sánh đúng hai thành phần số |
| “Redis Cluster tự phân tán entry của một Stream lên nhiều node.” | Một Stream là một key và thuộc một hash slot |

## 21. Câu hỏi ôn tập và tình huống thiết kế

1. Một `XADD k * type LOGIN userId 7` tạo bao nhiêu entry và bao nhiêu field? Phản hồi trả về là gì?
2. Một Stream có ba entry cùng `type=CLICK`. `XLEN` là bao nhiêu? Vì sao member giống nhau không bị khử trùng lặp như Redis Set?
3. Với các ID `1000-9`, `1000-10` và `1001-0`, hãy xếp theo thứ tự tăng chính xác. Vì sao so sánh chuỗi đơn giản có thể sai?
4. Hai producer tự gán ID `1000-0` cho cùng Stream. Điều gì xảy ra nếu cả hai `XADD`?
5. Vì sao nên dùng `*` khi mạng có thể làm sự kiện đến Redis khác thứ tự tạo ở producer?
6. Khi nào `XADD ... 1700000000000-*` hợp lệ? Tùy chọn này yêu cầu Redis phiên bản nào?
7. Một `XADD` trả timeout nhưng Redis có thể đã ghi entry. Nếu producer retry với `*`, có rủi ro gì? `eventId` trong payload hỗ trợ ra sao?
8. Stream ban đầu có 100 entry; sau trim còn 20. `XLEN` là bao nhiêu? Nó cho biết gì về số entry đã từng ghi?
9. `MAXLEN = 1000` khác `MAXLEN ~ 1000` như thế nào về giới hạn, hiệu năng và lựa chọn workload?
10. `MINID` khác `MAXLEN` ở điều kiện giữ entry nào? Vì sao eventTime trong payload có thể khác ID?
11. Một consumer group đã ACK tất cả entry nhưng `XLEN` vẫn lớn. Giải thích tại sao.
12. Producer dùng `NOMKSTREAM` nhưng Stream bị xóa do TTL. Lệnh `XADD` sau đó trả gì và key có được tạo lại không?
13. Muốn đặt TTL cho từng event độc lập trong một Stream, `EXPIRE key` có đáp ứng được không? Đề xuất một chiến lược khác.
14. Một Stream trên Redis Cluster trở thành hot key. Tại sao thêm nhiều node chưa chắc làm tốc độ ghi key đó tăng? Đánh đổi khi chia Stream thành nhiều partition là gì?
15. Thiết kế ngắn một event stream đơn hàng: tên key, bộ field gồm eventId/aggregateId/type/version/eventTime, ID policy, retention, retry và monitoring. Trình bày rõ nguồn nào bảo đảm thứ tự, độ bền và idempotency.

**Ghi nhớ:** `XADD` thêm **một entry** chứa các field–value vào Redis Stream và trả **ID** của entry đó; `XLEN` trả số entry **đang được giữ**, với chi phí O(1). ID tăng theo cặp `milliseconds-sequence`: dùng `*` để Redis tự cấp là lựa chọn an toàn cho phần lớn producer, trong khi ID tường minh hoặc `milliseconds-*` đòi hỏi kiểm soát thứ tự cẩn thận. `MAXLEN`/`MINID` quản lý retention theo số entry hoặc ID, không đo pending/ACK của consumer, và `EXPIRE` tác động lên cả key. Hãy tách Stream ID khỏi event ID nghiệp vụ và event time, thiết kế retry/idempotency, giám sát bộ nhớ/consumer lag và lựa chọn persistence/replication theo yêu cầu của ứng dụng Java.
