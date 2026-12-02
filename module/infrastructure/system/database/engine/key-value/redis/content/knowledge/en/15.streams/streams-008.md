# XPENDING, XCLAIM và XAUTOCLAIM trong Redis Streams

Trong hệ thống xử lý bất đồng bộ, một consumer có thể đọc sự kiện từ **Redis Streams**, bắt đầu gửi email, ghi database hoặc gọi API, rồi bị dừng trước khi xác nhận hoàn thành. Nếu hệ thống chỉ đọc sự kiện mới, công việc đã giao nhưng chưa xác nhận có thể bị bỏ quên. Redis Streams giải quyết một phần bài toán này bằng **consumer group** và **Pending Entries List (PEL)**: ghi nhận những thông điệp đã giao cho consumer nhưng **chưa được XACK**.

Ba lệnh trọng tâm của bài là:

- **`XPENDING`**: quan sát những message còn pending, consumer đang sở hữu, thời gian idle và số lượt giao.
- **`XCLAIM`**: chuyển quyền sở hữu **những message ID đã biết** từ consumer cũ sang consumer mới, nếu đủ điều kiện idle.
- **`XAUTOCLAIM`**: quét tăng dần PEL và chuyển quyền sở hữu các message đủ điều kiện, **không cần liệt kê từng ID trước**.

Chúng hỗ trợ **khôi phục công việc sau lỗi**, nhưng **không tự bảo đảm exactly-once**. Việc claim lại có thể khiến cùng sự kiện được xử lý nhiều lần; consumer, database và dịch vụ bên ngoài phải có cơ chế idempotency, retry và kiểm soát quyền sở hữu.

Bài thuộc chương **Streams** của mô-đun Redis, nối kiến thức về cấu trúc String/Hash/Set/Sorted Set/Streams với thiết kế khóa, TTL, lưu bền, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Các ví dụ CLI chạy trên Redis dành riêng cho thực hành; khi đưa vào production, cần xác định cơ chế xử lý lỗi và tiêu chí giao nhận của ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích luồng **`XADD` → `XREADGROUP` → PEL → `XACK`** của Redis Streams consumer group.
2. Đọc đúng **hai dạng `XPENDING`**: thống kê tổng quan và danh sách message chi tiết.
3. Phân biệt **message ID**, **consumer name**, **idle time**, **delivery count** và trạng thái của dữ liệu trong Stream.
4. Dùng `XCLAIM` khi đã biết các message ID cần chuyển quyền xử lý.
5. Dùng `XAUTOCLAIM` với cursor, `COUNT` và `JUSTID`; hiểu thời điểm vòng quét hoàn thành và khác biệt phản hồi theo phiên bản Redis.
6. Khôi phục message chưa ACK mà không nhầm **claim** với **hoàn tất công việc**.
7. Thiết kế timeout, retry, dead-letter, idempotency và bảo vệ chống worker cũ xử lý trùng.
8. Quan sát PEL, chẩn đoán message kẹt, tránh trim/xóa dữ liệu đang pending và nhận biết giới hạn Cluster.

## 2. Trước khi claim: Consumer group và Pending Entries List

### 2.1. Các thành phần trong một luồng xử lý

Ví dụ hệ thống xử lý đơn hàng:

```text
Stream key: orders:events
Consumer group: shipping
Consumer A: worker-a
Consumer B: worker-b

XADD orders:events ...        -> thêm một entry vào Stream
XREADGROUP GROUP shipping
    worker-a ... >            -> giao entry mới cho worker-a
                                và ghi nhận trong PEL của shipping
XACK orders:events shipping id
                              -> bỏ entry khỏi PEL của shipping
```

**Entry của Stream** và **entry trong PEL** không phải hai bản sao message tách biệt.

- Stream giữ **nội dung entry** dưới một **Stream ID**, ví dụ `1700000000000-0`.
- PEL là cấu trúc metadata của **từng consumer group**, theo dõi những ID đã được giao nhưng chưa ACK.
- Mỗi entry pending có consumer đang sở hữu, mốc thời gian giao/claim gần nhất và số lượt giao được ghi nhận.
- Một Stream có thể có **nhiều group**; mỗi group có PEL riêng. ACK trong group `shipping` không tự ACK ở group `billing`.
- **`XACK` chỉ xác nhận trong group**, không mặc định xóa nội dung message khỏi Stream.

```mermaid
flowchart LR
    Producer["Producer"] -->|"XADD"| Stream["Redis Stream<br/>orders:events"]
    Stream -->|"XREADGROUP GROUP shipping worker-a ... >"| Pending["PEL của group shipping<br/>owner = worker-a"]
    Pending -->|"XACK"| Ack["Đã xác nhận<br/>rời khỏi PEL"]
    Pending -->|"XCLAIM / XAUTOCLAIM"| Reassign["PEL vẫn pending<br/>owner = worker-b"]
    Reassign -->|"XACK sau xử lý"| Ack
```

### 2.2. Vì sao cần PEL?

Giả sử worker-a đã nhận `1000-0` rồi gọi một API thanh toán. Trước khi gửi `XACK`, tiến trình bị crash.

- Message **không tự quay về hàng đợi “mới”** cho một lệnh `XREADGROUP ... >` khác.
- PEL vẫn giữ thông tin rằng group đã giao `1000-0` và chưa được xác nhận.
- Một worker phải **chủ động đọc lại pending của chính mình** hoặc **claim pending của consumer khác**.
- Redis không tự biết lời gọi API đã thành công hay thất bại; vì vậy khôi phục có thể dẫn đến chạy lại nghiệp vụ.

Đây là lý do cơ chế consumer group của Redis Streams thường được sử dụng với mục tiêu **at-least-once ở tầng xử lý ứng dụng**, khi ứng dụng chủ động khôi phục và chỉ ACK sau xử lý thành công. PEL đơn lẻ không mang lại bảo đảm end-to-end đó khi persistence, failover hoặc service ngoài gặp sự cố.

## 3. Phân biệt dữ liệu trong Stream, trạng thái pending và ACK

| Trạng thái | Redis lưu gì? | Thao tác thường dùng |
| --- | --- | --- |
| **Entry mới, chưa giao cho group** | Có trong Stream; group chưa giao cho consumer | `XREADGROUP ... >` |
| **Đã giao, chưa ACK** | Nội dung trong Stream; ID nằm trong PEL của group | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` |
| **Đã claim sang worker khác** | Vẫn pending; metadata owner chuyển sang consumer mới | Worker mới xử lý và gọi `XACK` |
| **Đã ACK** | ID không còn trong PEL group; nội dung có thể vẫn ở Stream | `XACK` |
| **Nội dung bị xóa/trim khi còn pending** | PEL có thể còn tham chiếu tới ID không có payload | Cần chính sách retention và xử lý tham chiếu mồ côi |
| **Consumer cũ không còn chạy** | PEL không tự suy ra chắc chắn consumer đã chết | Theo dõi health/heartbeat và áp dụng chính sách claim |

**Pending** không đồng nghĩa “đang xử lý đúng lúc này”. Redis ghi nhận message chưa được xác nhận, còn consumer có thể đang chạy chậm, đang đợi database, mất mạng hoặc đã chết. Vì thế không dùng một giá trị idle bất kỳ làm bằng chứng tuyệt đối rằng owner cũ không còn xử lý.

## 4. Dựng môi trường lab cho ba lệnh

Các lệnh dưới đây giả định Redis 7.x trở lên nếu muốn thấy phản hồi `XAUTOCLAIM` ba phần. `XAUTOCLAIM` xuất hiện từ Redis **6.2**; ở Redis 6.2 định dạng phản hồi khác một phần so với Redis 7+.

Chỉ chạy trên Redis **thực hành**, không xóa key production. Ví dụ dùng một Stream tên `demo:streams:claim`, group `shipping`, và các consumer `worker-a`, `worker-b`.

### 4.1. Tạo consumer group

```bash
redis-cli XGROUP CREATE demo:streams:claim shipping 0 MKSTREAM
```

- `0` nói group bắt đầu đọc từ đầu Stream, bao gồm các entry đã tồn tại. Cần phân biệt với `$`, vốn đặt điểm bắt đầu ở cuối hiện tại và chỉ đọc entry xuất hiện về sau.
- `MKSTREAM` cho phép tạo Stream rỗng nếu key chưa tồn tại.
- Nếu group đã có, lệnh trả lỗi `BUSYGROUP`. Không nên xóa group đang dùng chỉ để chạy lại ví dụ; hãy chọn key lab mới.

### 4.2. Tạo hai entry có ID rõ ràng

Để dễ theo dõi, ví dụ chủ động dùng hai ID nhỏ trên một Stream **mới**:

```bash
redis-cli XADD demo:streams:claim 1000-0 orderId 1001 status created
redis-cli XADD demo:streams:claim 1001-0 orderId 1002 status created
redis-cli XRANGE demo:streams:claim - +
```

Với Stream rỗng, hai ID tăng dần này hợp lệ. Trong ứng dụng thật, thường dùng `XADD key * ...` để Redis cấp ID:

```text
XADD orders:events * orderId 1001 status created
```

Không hard-code `1000-0` vào ứng dụng production. Nếu key đã chứa ID lớn hơn, thao tác `XADD` với ID nhỏ sẽ thất bại vì Stream ID phải tăng.

### 4.3. Worker A nhận message nhưng chưa ACK

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 2 STREAMS demo:streams:claim '>'
redis-cli XPENDING demo:streams:claim shipping
```

Ký hiệu `>` trong `XREADGROUP` là **chỉ những entry chưa từng được giao cho group theo luồng đọc entry mới**. Dấu nháy bảo vệ ký tự `>` khỏi bị shell diễn giải thành toán tử chuyển hướng.

Nếu chưa có client khác xử lý, worker-a nhận hai entry và `XPENDING` cho biết có **2 pending**. Không thực hiện `XACK` lúc này để tiếp tục bài học về khôi phục.

## 5. `XPENDING` — thống kê những message chưa được xác nhận

`XPENDING` không lấy quyền sở hữu, không ACK và không tự thực thi lại công việc. Nó là **lệnh quan sát PEL** của một group.

### 5.1. Dạng tổng quan: `XPENDING key group`

```bash
redis-cli XPENDING demo:streams:claim shipping
```

Một kết quả mẫu mang ý nghĩa:

```text
1) (integer) 2
2) "1000-0"
3) "1001-0"
4) 1) 1) "worker-a"
      2) "2"
```

Cấu trúc logic gồm:

1. **Tổng số pending** trong group.
2. **ID pending nhỏ nhất**, nếu có.
3. **ID pending lớn nhất**, nếu có.
4. Danh sách **consumer có pending** và số pending theo từng consumer.

Định dạng chính xác hiển thị khác nhau theo RESP/CLI. Khi PEL rỗng, có thể thấy số pending bằng `0` và các trường giới hạn ID/consumer rỗng hoặc nil theo định dạng phản hồi.

**Tổng pending** không phải số message mới chưa được group nhận. Nó là số **đã giao nhưng chưa ACK**.

### 5.2. Dạng chi tiết: ID, owner, idle, delivery count

Cú pháp cơ bản:

```text
XPENDING key group [IDLE min-idle-time] start end count [consumer]
```

Ví dụ:

```bash
redis-cli XPENDING demo:streams:claim shipping - + 10
```

Dấu `-` và `+` lần lượt chỉ ID nhỏ nhất/lớn nhất, để xem một khoảng toàn PEL. Mỗi dòng chi tiết thường có:

| Trường | Ý nghĩa | Dùng để |
| --- | --- | --- |
| **Stream ID** | Entry đang pending, ví dụ `1000-0` | Xác định message cần tra cứu/claim |
| **Consumer name** | Owner hiện được ghi trong PEL | Biết worker nào đang chịu trách nhiệm |
| **Idle time (ms)** | Khoảng thời gian kể từ lúc delivery/claim liên quan gần nhất | Chọn ứng viên xử lý kẹt |
| **Delivery count** | Số lần được giao/đọc lại theo cơ chế được Redis ghi nhận | Tín hiệu để phân tích retry, không là số lỗi nghiệp vụ chính xác |

Một đầu ra minh họa:

```text
1) 1) "1000-0"
   2) "worker-a"
   3) (integer) 25000
   4) (integer) 1
2) 1) "1001-0"
   2) "worker-a"
   3) (integer) 24000
   4) (integer) 1
```

Hai giá trị idle **chỉ minh họa**, thay đổi theo thời điểm chạy lệnh. **Idle tính theo mili giây**, không phải giây.

### 5.3. Chỉ xem pending đã đủ thời gian idle

```bash
redis-cli XPENDING demo:streams:claim shipping IDLE 60000 - + 10
```

Lệnh lọc các entry có idle **ít nhất 60.000 ms** (60 giây) trong phạm vi được hỏi. Nó vẫn chỉ **quan sát**, không claim.

Để giới hạn theo consumer:

```bash
redis-cli XPENDING demo:streams:claim shipping - + 10 worker-a
```

Bạn có thể phân trang theo khoảng ID để kiểm kê PEL lớn; không nên mặc định một lệnh sẽ trả mọi pending của group khi số lượng lên đến hàng triệu.

### 5.4. Đọc kết quả XPENDING đúng ngữ nghĩa

Một pending entry có idle cao có thể do:

- Consumer đã crash.
- Consumer vẫn sống nhưng xử lý một request **rất lâu**.
- Worker đang bị kẹt I/O/DB hoặc bị nghẽn hàng đợi nội bộ.
- Xử lý nghiệp vụ đã hoàn tất nhưng lệnh `XACK` không được gửi thành công.
- Worker không tiếp tục đọc lại pending sau restart.

**Không kết luận:** “Idle ≥ 60 giây thì chắc chắn job chết”. Cần thời gian xử lý kỳ vọng, timeout thực tế, heartbeat và chính sách lease/ownership của ứng dụng.

## 6. `XCLAIM` — chủ động chuyển owner của những ID đã biết

`XCLAIM` dùng khi ứng dụng **đã có danh sách message ID** từ `XPENDING`, log hoặc một cơ chế quản lý riêng và muốn giao lại các entry đủ idle cho consumer khác.

Cú pháp rút gọn:

```text
XCLAIM key group consumer min-idle-time id [id ...]
       [IDLE milliseconds | TIME unix-time-milliseconds]
       [RETRYCOUNT count] [FORCE] [JUSTID] [LASTID id]
```

Thành phần chính:

- `key` và `group` xác định PEL cần thao tác.
- `consumer` là **owner mới**.
- `min-idle-time` là **ngưỡng idle tối thiểu** theo milliseconds.
- `id [id ...]` là các message ID cụ thể.
- Mặc định, Redis chỉ chuyển owner của entry **đang pending** và **đủ idle**; message không đủ điều kiện có thể không xuất hiện trong kết quả.

### 6.1. Minh họa chuyển từ worker-a sang worker-b

Sau bước 4, `1000-0` đang thuộc worker-a:

```bash
redis-cli XCLAIM demo:streams:claim shipping worker-b 0 1000-0
redis-cli XPENDING demo:streams:claim shipping - + 10
```

Trong lab, `min-idle-time = 0` làm message đủ điều kiện gần như ngay lập tức. Sau `XCLAIM` thành công, owner của `1000-0` trở thành `worker-b`.

**Trong production không dùng ngưỡng 0 một cách mặc định.** Điều đó có thể cướp message từ worker đang xử lý bình thường. Ngưỡng phù hợp cần lớn hơn khoảng xử lý kỳ vọng hoặc gắn với cơ chế lease/heartbeat đã thiết kế.

### 6.2. `XCLAIM` không thực thi nghiệp vụ và không ACK

`XCLAIM` làm thay đổi metadata PEL và trả về các entry được claim (theo chế độ phản hồi). Nó **không gửi email, không ghi DB, không gọi API** và không tự gọi `XACK`.

Quy trình của worker-b sau claim:

1. Nhận entry từ kết quả `XCLAIM`.
2. Giải mã và kiểm tra payload, khóa idempotency/phiên bản nghiệp vụ.
3. Thực hiện công việc hoặc nhận biết công việc đã được thực hiện.
4. Chỉ sau khi đạt điều kiện hoàn thành, gọi `XACK`.
5. Nếu xử lý thất bại, giữ pending hoặc chuyển sang chính sách retry/dead-letter có kiểm soát.

### 6.3. Các tùy chọn cần đặc biệt thận trọng

| Tùy chọn | Ý nghĩa | Rủi ro cần biết |
| --- | --- | --- |
| `JUSTID` | Trả **ID** được claim, thay vì payload đầy đủ | Phải lấy payload theo cách khác khi cần; không cập nhật delivery counter như claim thông thường |
| `IDLE ms` | Đặt idle-time cho entry sau claim theo giá trị cung cấp | Có thể khiến logic reclaim tiếp theo đánh giá sai nếu dùng không đúng |
| `TIME unix-ms` | Chỉ định mốc thời gian delivery tương ứng | Không phải cách tùy ý sửa timestamp nghiệp vụ trong payload |
| `RETRYCOUNT n` | Ghi giá trị delivery counter theo lựa chọn | Không tương đương số lần nghiệp vụ thật sự thất bại |
| `FORCE` | Có thể tạo pending record cho entry tồn tại nhưng chưa ở PEL | Dễ phá ngữ nghĩa “entry đang được group xử lý”; hiếm khi cần |
| `LASTID id` | Điều chỉnh last-delivered ID của group trong ngữ cảnh claim | Ảnh hưởng tiến độ group, chỉ dùng khi hiểu rõ cơ chế phục hồi |

Với bài toán khôi phục thông thường, nên bắt đầu bằng **`XCLAIM key group consumer min-idle-time id`**. Không bật `FORCE` hoặc thay `LASTID` để “sửa lỗi cho chạy được” nếu chưa chứng minh mục tiêu.

### 6.4. Idle được đặt lại khi claim

Khi chuyển owner, Redis cập nhật metadata về lần giao/claim. Do đó giá trị idle của entry thường trở về rất nhỏ sau claim. Việc claim lặp lại với ngưỡng quá thấp có thể gây **giành giật message giữa nhiều worker** và dẫn tới duplicate processing.

## 7. `XAUTOCLAIM` — tìm và claim pending bằng cursor

`XAUTOCLAIM` là lựa chọn tiện lợi khi worker **không biết trước các ID đang pending**. Redis tự quét PEL theo cursor, kiểm tra idle và claim những entry thỏa điều kiện.

Cú pháp:

```text
XAUTOCLAIM key group consumer min-idle-time start
           [COUNT count] [JUSTID]
```

- `start` là **cursor là Stream ID** để bắt đầu quét PEL, thường là `0-0`.
- `COUNT count` là số lượng entry muốn claim tối đa trong một lượt (có giới hạn công việc quét bên trong).
- `JUSTID` chỉ trả ID, không trả nội dung entry.
- `min-idle-time` theo **milliseconds**, như trong `XCLAIM`.

Ví dụ:

```bash
redis-cli XAUTOCLAIM demo:streams:claim shipping worker-c 60000 0-0 COUNT 10
```

Lệnh chỉ claim những pending có idle đủ 60 giây. Nếu chưa đủ, nó có thể trả **không có entry được claim** mà không phải PEL đã rỗng.

### 7.1. Cấu trúc kết quả và phiên bản Redis

Với Redis **7.0 trở lên**, phản hồi logic có ba thành phần:

```text
1) next-cursor
2) entries-claimed (ID và field/value)
3) ids-of-deleted-stream-entries-cleaned-from-PEL
```

Ở Redis **6.2**, phiên bản đầu có `XAUTOCLAIM`, phản hồi không có danh sách thứ ba về các ID đã bị xóa khỏi Stream.

Ý nghĩa:

- **next-cursor**: vị trí tiếp tục quét PEL.
- **entries-claimed**: các message đã chuyển owner, thường kèm payload.
- **deleted IDs** (Redis 7+): những ID vẫn có metadata pending nhưng **entry gốc đã biến mất** khỏi Stream; Redis phát hiện và dọn reference khi quét.

Không nên coi danh sách ID đã xóa ở phần thứ ba là “message xử lý thất bại” cần retry. Khi payload gốc đã bị xóa/trim, Redis không còn nội dung để worker tái thực hiện theo lối thông thường.

### 7.2. Vòng lặp cursor đúng cách

```text
cursor = "0-0"

repeat:
    (nextCursor, claimed, deletedIds) =
        XAUTOCLAIM(stream, group, me, minIdleMs, cursor, COUNT 100)

    for message in claimed:
        process_idempotently(message)
        XACK(stream, group, message.id)  # sau khi hoàn thành

    record_or_alert_deleted_ids(deletedIds)
    cursor = nextCursor

until cursor == "0-0"
```

Phần `deletedIds` chỉ có trong phản hồi Redis 7+, vì vậy client phải xử lý theo phiên bản hoặc API thư viện.

**Cursor trả về `0-0` nghĩa là đã đến cuối vòng quét hiện tại**, không có nghĩa PEL sẽ mãi rỗng. Có thể còn các entry **chưa đủ idle**; một vòng quét sau, khi đã qua thời gian cần thiết, chúng có thể trở thành ứng viên claim.

Không tự tăng cursor theo phép toán số học và không dùng chỉ số vòng lặp làm ID. Hãy dùng đúng cursor Redis trả về.

### 7.3. `COUNT` không có nghĩa Redis chỉ kiểm tra đúng COUNT pending

`XAUTOCLAIM` duyệt PEL tăng dần và có giới hạn số entry được quét trong một lần; trong các phiên bản triển khai thường có ngưỡng nội bộ xấp xỉ **10 × COUNT** entry được kiểm tra để tránh quét vô hạn một lệnh. Vì thế có thể nhận **ít hơn COUNT** message dù còn nhiều pending trong group.

Các nguyên nhân:

- Phần lớn pending chưa đủ idle.
- Các entry thuộc phần khác của PEL chưa được quét tới.
- Một số pending trỏ tới payload đã bị xóa khỏi Stream.
- Nhiều worker đang đồng thời claim/ACK, làm PEL thay đổi.

**Một phản hồi không có message được claim không phải tín hiệu dừng** nếu next-cursor còn khác `0-0`. Chỉ kết thúc vòng quét khi cursor trả về `0-0`.

### 7.4. `JUSTID` và số lần giao

`XAUTOCLAIM ... JUSTID` trả danh sách ID thay vì field/value của entry. Cũng như `XCLAIM ... JUSTID`, chế độ này không tăng delivery counter theo cùng cách claim thông thường.

Nếu ứng dụng chỉ cần thống kê hoặc lưu ID trước khi tải payload, `JUSTID` có thể giảm phản hồi. Nhưng khi cần **xử lý nghiệp vụ**, chỉ có ID là chưa đủ nếu payload nằm trong Stream; có thể dùng `XRANGE stream id id` để tra entry còn tồn tại hoặc dùng chế độ trả payload thông thường.

## 8. Bảng so sánh `XPENDING`, `XCLAIM` và `XAUTOCLAIM`

| Tiêu chí | `XPENDING` | `XCLAIM` | `XAUTOCLAIM` |
| --- | --- | --- | --- |
| Mục đích | Quan sát PEL | Claim một danh sách ID đã biết | Tìm và claim nhiều entry đủ idle |
| Cần truyền Stream ID cụ thể? | Dạng range dùng khoảng start/end | **Có** | Chỉ cần **cursor bắt đầu** |
| Có thay owner? | **Không** | **Có**, khi thỏa điều kiện | **Có**, khi thỏa điều kiện |
| Có tự ACK? | Không | Không | Không |
| Có trả payload? | Không, trả metadata | Có theo mặc định | Có theo mặc định |
| Ngưỡng idle | Có thể lọc bằng `IDLE` ở dạng chi tiết | Tham số `min-idle-time` | Tham số `min-idle-time` |
| Cách lặp | Phân trang theo khoảng ID | Ứng dụng cung cấp ID muốn claim | Dùng cursor `start/nextCursor` |
| Khả năng sử dụng | Giám sát, điều tra, chọn ID | Khôi phục có chủ đích | Recovery worker định kỳ |
| Rủi ro | Đếm sai ngữ nghĩa | Claim quá sớm hoặc sai ID | Quét/claim quá dày, giành owner |

Cách lựa chọn nhanh:

- Muốn biết **bao nhiêu message đang chờ ACK**: `XPENDING key group`.
- Muốn tìm pending **đủ idle** và xem owner/delivery count: `XPENDING ... IDLE ...`.
- Đã có một số ID cần chuyển cho worker khác: `XCLAIM`.
- Muốn worker khôi phục quét PEL tự động: `XAUTOCLAIM`.
- Đã xử lý thành công và muốn rời PEL: `XACK`, **không phải** `XCLAIM`.

## 9. Lab A — khôi phục một message bằng `XCLAIM`

Sử dụng Stream `demo:streams:claim` và group `shipping` đã tạo ở mục 4. Nếu đã chạy các lệnh tương tự và ACK hết dữ liệu trước đó, hãy tạo Stream lab khác thay vì xóa group đang được dùng.

### 9.1. Kiểm tra trước khi claim

```bash
redis-cli XPENDING demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping - + 10
```

Sau khi worker-a đọc hai entry mà chưa ACK, có thể thấy:

```text
1000-0: owner = worker-a
1001-0: owner = worker-a
pending count = 2
```

### 9.2. Claim ID `1000-0` cho worker-b

```bash
# min-idle-time 0 chỉ để quan sát tức thì trong lab.
redis-cli XCLAIM demo:streams:claim shipping worker-b 0 1000-0
redis-cli XPENDING demo:streams:claim shipping - + 10
```

Kỳ vọng `1000-0` chuyển sang `worker-b`; `1001-0` vẫn thuộc `worker-a`. Số pending của group vẫn là `2` vì **claim không phải ACK**.

### 9.3. Chỉ ACK sau khi hoàn thành xử lý

```bash
redis-cli XACK demo:streams:claim shipping 1000-0
redis-cli XPENDING demo:streams:claim shipping
redis-cli XRANGE demo:streams:claim 1000-0 1000-0
```

Kỳ vọng:

- `XACK` trả `1` nếu entry vừa được ACK còn pending.
- Tổng pending giảm từ 2 xuống 1.
- `XRANGE` vẫn có thể đọc nội dung entry `1000-0`, vì **XACK không xóa nội dung Stream**.

Nếu `XACK` trả `0`, entry có thể đã được ACK trước đó hoặc không có pending record trong group tại thời điểm gọi. Đừng tự suy ra rằng message đã bị xóa khỏi Stream.

### 9.4. Cẩn trọng với worker cũ

Giả sử worker-a vẫn đang gọi API chậm trong khi worker-b đã claim và xử lý `1000-0`. Khi worker-a quay lại, **nó vẫn có thể phát ra tác động nghiệp vụ trùng lặp**, thậm chí gọi `XACK` nếu ứng dụng không có cơ chế kiểm soát.

Không dựa chỉ vào consumer name như một **distributed lock có fencing**. Tính đúng đắn phải được bảo vệ ở tầng nghiệp vụ, thông qua idempotency key, version/attempt token, điều kiện cập nhật nguyên tử hoặc thiết kế tương đương.

## 10. Lab B — quét và nhận lại pending bằng `XAUTOCLAIM`

Lab thứ hai dùng **key mới** để kết quả không bị ảnh hưởng bởi thao tác `XCLAIM` của lab A.

### 10.1. Tạo group và các entry chưa ACK

```bash
redis-cli XGROUP CREATE demo:streams:auto billing 0 MKSTREAM
redis-cli XADD demo:streams:auto 2000-0 invoiceId 501 event created
redis-cli XADD demo:streams:auto 2001-0 invoiceId 502 event created
redis-cli XADD demo:streams:auto 2002-0 invoiceId 503 event created

redis-cli XREADGROUP GROUP billing worker-old COUNT 3 STREAMS demo:streams:auto '>'
redis-cli XPENDING demo:streams:auto billing
```

Sau đó có **3 pending** do worker-old sở hữu, giả sử chưa có client khác đọc/ACK.

### 10.2. Claim tăng dần với `COUNT 2`

```bash
# min-idle-time 0 chỉ phục vụ lab; production cần ngưỡng phù hợp.
redis-cli XAUTOCLAIM demo:streams:auto billing worker-new 0 0-0 COUNT 2
```

Lệnh có thể trả tối đa hai entry đã claim và một next-cursor. **Không đoán cursor cụ thể**, vì kết quả tùy trạng thái PEL, phiên bản Redis và cách quét. Hãy lấy phần next-cursor từ output và truyền vào lệnh kế tiếp:

```text
XAUTOCLAIM demo:streams:auto billing worker-new 0 <next-cursor> COUNT 2
```

Dòng trên là **mẫu cần thay `<next-cursor>` bằng ID cursor thật**, không phải lệnh copy nguyên văn. Tiếp tục cho tới `0-0`, và xử lý những entry đã claim của **mỗi lượt**, kể cả lượt cuối.

### 10.3. Xác minh owner và ACK

```bash
redis-cli XPENDING demo:streams:auto billing - + 10
```

Những entry được claim sẽ đổi owner thành `worker-new`. Sau khi xử lý thành công từng entry, ACK theo đúng ID:

```bash
redis-cli XACK demo:streams:auto billing 2000-0 2001-0 2002-0
redis-cli XPENDING demo:streams:auto billing
```

Trong lab đơn giản, khi cả ba entry vẫn pending và chưa consumer nào khác ACK, lệnh `XACK` trả `3` và PEL trở về rỗng.

**Không dùng `XACK` hàng loạt “cho sạch PEL” trong production khi chưa xác nhận công việc thật sự đã hoàn thành**. Điều đó làm mất cơ hội khôi phục qua consumer group dù payload còn ở Stream.

## 11. Recovery worker chuẩn: nhận mới, đọc lại pending, reclaim

Một kiến trúc thực tế thường có **ba đường công việc**:

1. **Đọc entry mới** để xử lý luồng bình thường.
2. **Khôi phục pending của chính consumer** sau khi tiến trình khởi động lại với cùng consumer name.
3. **Claim pending của consumer khác** nếu chúng vượt thời gian idle cho phép.

### 11.1. Đường nhận mới: `XREADGROUP ... >`

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 10 BLOCK 2000 STREAMS demo:streams:claim '>'
```

`BLOCK 2000` chờ tối đa 2000 ms nếu chưa có message mới, không có nghĩa lệnh sẽ tự đọc lại mọi pending đã tồn tại.

### 11.2. Đọc lại pending **của chính consumer**

```bash
redis-cli XREADGROUP GROUP shipping worker-a COUNT 10 STREAMS demo:streams:claim 0
```

Khi dùng ID khác `>` (ví dụ `0`), `XREADGROUP` truy cập lịch sử pending **của consumer đó**, không phải tự chuyển pending của consumer khác về mình. Đây là kỹ thuật hữu ích khi một tiến trình khởi động lại và **giữ nguyên consumer name**.

Lưu ý các lần đọc lại có thể ảnh hưởng delivery counter/idle; đừng xem số lượt giao như bộ đếm lỗi tuyệt đối. Khi consumer name thay đổi hoặc worker cũ không thể trở lại, dùng `XCLAIM`/`XAUTOCLAIM` để chuyển ownership.

### 11.3. Thu hồi của owner khác: `XAUTOCLAIM`

Một recovery loop độc lập có thể chạy định kỳ:

```text
every recovery_interval:
    cursor = "0-0"

    do:
        result = XAUTOCLAIM(stream, group, myConsumer,
                            minIdleMs, cursor, COUNT batchSize)

        for message in result.claimed:
            process_idempotently(message)
            if success:
                XACK(stream, group, message.id)
            else:
                handle_retry_or_dead_letter(message)

        alert_if_deleted_pending_references(result.deletedIds)
        cursor = result.nextCursor
    while cursor != "0-0"
```

Cần chọn `recovery_interval` và `minIdleMs` dựa trên thực tế, **không chạy vòng quét không giới hạn và không liên tục claim lại cùng ID**.

### 11.4. Có cần một consumer riêng cho recovery?

Có thể dùng một hoặc nhiều worker phục hồi, nhưng mỗi lần claim phải được xử lý như một lần **nhận trách nhiệm**. Nếu chỉ claim sang tên `recovery-worker` rồi không tiêu thụ/ACK, PEL vẫn pending và độ trễ càng tăng.

Một phương án là worker phục hồi chỉ claim số lượng phù hợp với năng lực xử lý, đưa message vào pipeline có backpressure, hoàn thành rồi ACK. Khi recovery processor cũng có thể chết, cần cơ chế để những pending đó được claim lại sau thời gian phù hợp.

## 12. Chọn `min-idle-time`, retry và bảo vệ khỏi xử lý trùng

### 12.1. Idle threshold không phải hạn xử lý mặc định

Đặt:

- `T_p`: thời gian xử lý bình thường của một message.
- `T_n`: độ trễ do mạng, DB hoặc dịch vụ upstream.
- `T_i`: `min-idle-time` dùng để đánh giá entry cần claim.
- `T_r`: chu kỳ chạy recovery.

Một cấu hình thử nghiệm có thể đặt `T_i` **lớn hơn thời gian xử lý bình thường ở mức cao (ví dụ p99) cộng biên an toàn**. Đây chỉ là nguyên tắc thiết kế; với task chạy nhiều phút hoặc nhiều giờ phải có cơ chế lease/heartbeat và xử lý các tác vụ dài thay vì đơn giản tăng ngưỡng thật lớn.

Ví dụ một job bình thường hoàn thành trong 5–20 giây, nhưng có lúc mất 45 giây, thì claim ở 10 giây rất dễ chuyển owner trong khi job còn chạy. Claim ở 60–120 giây có thể giảm false takeover, nhưng sẽ tăng thời gian phục hồi sau worker chết. **Luôn có đánh đổi giữa tốc độ khôi phục và nguy cơ xử lý trùng**.

### 12.2. Delivery count không phải số lỗi nghiệp vụ

Một entry có delivery count cao có thể do:

- Worker đọc lại pending sau restart.
- Nhiều lần claim vì threshold quá thấp.
- Redis ghi nhận thêm lượt giao mặc dù nghiệp vụ chưa chạy tới bước thất bại.
- Consumer bị timeout liên tục.

Không mặc định `delivery count = số lần API thất bại`. Muốn giới hạn retry có cơ sở, ứng dụng nên lưu **attempt state** của nghiệp vụ hoặc có chính sách mapping rõ ràng từ delivery count sang retry.

### 12.3. Idempotency là cơ chế không thể bỏ qua

Giả sử message `1000-0` có nghĩa “tạo bản ghi thanh toán X”. Worker A thực hiện thành công trên DB nhưng crash trước `XACK`. Worker B claim và xử lý lại.

Nếu DB cứ `INSERT` một bản ghi mới không có khóa nghiệp vụ, sẽ có **hai thanh toán**. Giải pháp thường bao gồm:

- **Idempotency key** gắn với sự kiện hoặc giao dịch kinh doanh, ví dụ `paymentId`.
- Ràng buộc unique hoặc thao tác upsert/compare-and-set ở **nguồn dữ liệu đích**.
- Ghi nhận trạng thái đã xử lý và kết quả để lần retry có thể trả về kết quả cũ.
- Khi gọi API ngoài, tận dụng cơ chế idempotency của API nếu có.
- Chỉ `XACK` khi đã đạt điều kiện hoàn thành hoặc đã xác nhận rằng sự kiện từng được xử lý thành công.

**Không thể đạt exactly-once cho tác động ở hệ thống bên ngoài chỉ bằng `XCLAIM`, `XAUTOCLAIM` và `XACK`.**

### 12.4. Ownership token và worker “sống lại”

Một consumer name không ngăn worker cũ hoàn tất công việc sau khi message bị claim sang consumer mới. `XACK` cũng không mang một điều kiện “chỉ owner đang giữ lease được ACK”.

Với nghiệp vụ nhạy cảm, cần token/epoch/attempt ID tăng dần và **fencing ở hệ thống đích** hoặc một thiết kế cập nhật có điều kiện. Nếu không thể fencing side effect, ít nhất cần idempotency để đảm bảo retry không nhân đôi kết quả.

## 13. Đưa message lỗi sang dead-letter và giới hạn retry

Một số message không bao giờ xử lý thành công vì payload sai schema, dữ liệu tham chiếu không tồn tại hoặc lỗi nghiệp vụ vĩnh viễn. Nếu liên tục claim lại, chúng trở thành **poison messages** và làm tăng PEL, CPU, log và chi phí upstream.

Quy trình gợi ý:

1. Kiểm tra message có thể retry hay là lỗi vĩnh viễn.
2. Áp dụng **backoff** và số lần thử có giới hạn với lỗi tạm thời.
3. Với lỗi không thể phục hồi, ghi payload, ID gốc, consumer group, nguyên nhân và số lần xử lý vào **dead-letter stream (DLQ)**.
4. Chỉ ACK message gốc khi ứng dụng đã bảo đảm dữ liệu cần để điều tra/phát lại được lưu thành công theo yêu cầu.
5. Có quy trình theo dõi DLQ, sửa nguyên nhân, replay hoặc đóng sự cố.

Một lệnh DLQ minh họa:

```bash
redis-cli XADD demo:streams:dlq '*' \
  sourceStream demo:streams:claim \
  sourceId 1000-0 \
  error invalid_payload
```

Trong hệ thống thật, việc `XADD` DLQ và `XACK` entry nguồn là **hai bước**, có thể gặp crash ở giữa. Khi các key ở cùng node/slot, có thể gộp bằng transaction/Lua phù hợp. Nếu chúng thuộc nhiều shard hoặc nhiều hệ thống, cần cơ chế outbox/idempotency để xử lý chuyển tiếp ít nhất một lần và chống duplicate.

**Đừng tự ACK mọi message lỗi để “giảm pending”.** Hành động đó biến lỗi tạm thời thành mất công việc không thể phục hồi qua PEL.

## 14. Pending mồ côi khi Stream bị trim/xóa

Redis Streams có cơ chế giới hạn dung lượng bằng `XTRIM` hoặc tùy chọn retention trong `XADD`. Nếu payload bị xóa/trim **trước khi consumer ACK**, metadata pending có thể tồn tại trong PEL nhưng entry gốc không còn.

Ví dụ ý tưởng:

```text
1. XREADGROUP giao ID 1000-0 -> PEL có 1000-0
2. XTRIM/XDEL xóa payload ID 1000-0
3. XPENDING vẫn có thể ghi nhận 1000-0
4. Recovery không thể tải lại payload đã mất
```

### 14.1. `XAUTOCLAIM` và phần thứ ba của phản hồi

Từ Redis 7.0, khi `XAUTOCLAIM` quét gặp pending ID không còn entry trong Stream, nó có thể **xóa tham chiếu pending mồ côi khỏi PEL** và trả ID đó trong phần thứ ba của kết quả.

Điều đó giúp dọn metadata nhưng **không khôi phục payload** đã mất. Hệ thống phải kiểm tra vì sao dữ liệu bị xóa khi còn pending.

### 14.2. Thiết kế retention theo khả năng xử lý

Không đặt `XTRIM MAXLEN` cực nhỏ chỉ vì muốn giảm RAM mà bỏ qua:

- Thời gian xử lý p95/p99.
- Thời gian Stream backlog chưa được giao.
- Thời gian một worker có thể chết trước khi recovery hoạt động.
- Thời gian tối đa cho retry/backoff và điều tra DLQ.
- Tần suất producer và dung lượng bộ nhớ cho phép.

Một Stream có thể tồn tại nhiều group tiến độ khác nhau; retention phải được đánh giá theo **group chậm nhất mà bạn còn muốn bảo toàn dữ liệu** hoặc theo một cơ chế lưu dữ liệu gốc khác.

Trong các phiên bản Redis mới, chính sách trim/delete và reference pending có thể có tùy chọn bổ sung; cần xác nhận phiên bản đang triển khai thay vì giả định mọi bản Redis xử lý reference giống nhau.

### 14.3. `XGROUP DELCONSUMER` không phải “cứu hộ” pending

`XGROUP DELCONSUMER` loại consumer khỏi group và có ảnh hưởng tới pending record của consumer đó. **Không xóa consumer đang giữ pending chỉ để dọn danh sách**, vì có thể mất thông tin ownership và khiến việc reclaim khó khăn hơn.

Ưu tiên điều tra và claim/ACK hợp lệ trước, sau đó mới cân nhắc dọn consumer đã ngừng hoạt động theo quy trình quản trị.

## 15. Java Lettuce: đọc mới, xử lý và ACK đúng thời điểm

Ví dụ Java sau minh họa **đường xử lý bình thường** bằng Lettuce trên Redis standalone. Với việc `XAUTOCLAIM`/`XCLAIM`, API và kiểu đối số phụ thuộc phiên bản `lettuce-core`, nên phần recovery sẽ được mô tả bằng **thuật toán gọi lệnh** ở mục 15.2 thay vì đưa ra chữ ký API có thể sai phiên bản.

Giả định có Stream `demo:streams:java` và consumer group `orders` được tạo trước khi chạy worker. Khi chưa có group, sử dụng CLI:

```bash
redis-cli XGROUP CREATE demo:streams:java orders 0 MKSTREAM
redis-cli XADD demo:streams:java '*' orderId 1001 action created
```

### 15.1. Ví dụ Java Lettuce consumer

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.XReadArgs.StreamOffset;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;
import java.util.List;

public class StreamWorkerExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String stream = "demo:streams:java";
            String group = "orders";
            String consumerName = "worker-a";

            List<StreamMessage<String, String>> messages =
                    redis.xreadgroup(
                            Consumer.from(group, consumerName),
                            XReadArgs.Builder.count(10)
                                    .block(Duration.ofSeconds(2)),
                            StreamOffset.lastConsumed(stream)
                    );

            if (messages != null) {
                for (StreamMessage<String, String> msg : messages) {
                    try {
                        // Đọc payload; nghiệp vụ thực phải idempotent.
                        String orderId = msg.getBody().get("orderId");
                        processOrderIdempotently(orderId);

                        // Chỉ ACK khi side effect đã đạt trạng thái hoàn thành.
                        redis.xack(stream, group, msg.getId());
                    } catch (Exception error) {
                        // Giữ pending để retry/recovery có thể xử lý lại.
                        System.err.println(
                                "Message pending: " + msg.getId()
                                + "; reason=" + error.getClass().getSimpleName()
                        );
                    }
                }
            }
        } finally {
            client.shutdown();
        }
    }

    private static void processOrderIdempotently(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        // Thay bằng xử lý nghiệp vụ và ràng buộc idempotency thật.
        System.out.println("Process order " + orderId);
    }
}
```

**Lưu ý:**

- `StreamOffset.lastConsumed(stream)` tương ứng kiểu đọc message mới với `>` trong consumer group.
- Trường hợp lệnh blocking hết thời hạn, thư viện có thể trả `null` hoặc danh sách rỗng tùy API/version; ví dụ kiểm tra `null`.
- `processOrderIdempotently` là **chỗ đặt nghiệp vụ**, không phải một triển khai idempotency thực tế.
- Phải xử lý cancellation, shutdown, timeout và lỗi kết nối trên môi trường production; ví dụ trên chỉ xử lý **một batch**.
- Lệnh `xack` không tự xóa entry khỏi Stream; nó xác nhận group đã xử lý ID.
- Việc thử lại sau lỗi mạng không có nghĩa Redis chưa từng xử lý lần gọi trước.

### 15.2. Thuật toán recovery phía Java, không phụ thuộc thư viện

```text
recoveryLoop(stream, group, consumer, minIdleMs):
    cursor = "0-0"

    repeat:
        reply = redisCommand(
            "XAUTOCLAIM", stream, group, consumer,
            minIdleMs, cursor, "COUNT", 50
        )

        cursor = parseNextCursor(reply)
        entries = parseClaimedEntries(reply)
        deletedIds = parseDeletedIdsIfRedis7Plus(reply)

        for entry in entries:
            try:
                executeIdempotentBusinessOperation(entry)
                redisCommand("XACK", stream, group, entry.id)
            catch transientError:
                recordRetryAndLeavePending(entry)
            catch permanentError:
                writeDlqSafelyThenAck(entry)

        publishAlertForDeletedPendingReferences(deletedIds)
    until cursor == "0-0"
```

Đây là **pseudocode kiến trúc**, không phải lớp Java có thể biên dịch trực tiếp. Trong dự án, dùng API `XAUTOCLAIM` của thư viện/phiên bản phù hợp và ánh xạ response một cách có kiểm thử. Không gọi `XAUTOCLAIM` từ mỗi HTTP request; recovery nên là worker được điều tiết theo năng lực xử lý.

## 16. Redis Cluster, replication và quyền truy cập

### 16.1. Phạm vi một Stream key

Một Stream key thuộc **một hash slot** trên Redis Cluster. Các lệnh `XPENDING`, `XCLAIM`, `XAUTOCLAIM` và `XACK` của một Stream làm việc với **group trên key đó**, không tự tổng hợp PEL từ tất cả Stream key trong Cluster.

Nếu ứng dụng chia Stream theo tenant hoặc shard:

```text
orders:{tenant42}:events
orders:{tenant99}:events
payments:{tenant42}:events
```

Cần chạy monitor/recovery **trên từng Stream/group** tương ứng. Không thể chạy một `XPENDING` duy nhất để lấy mọi pending trên toàn Cluster.

### 16.2. Khi xử lý cần nhiều key

Nếu script/transaction cần cập nhật Stream và key idempotency hoặc DLQ trong Redis Cluster, những key đó phải thuộc **cùng hash slot** đối với thao tác nhiều key:

```text
orders:{tenant42}:events
orders:{tenant42}:dlq
orders:{tenant42}:dedup
```

Không ép mọi tenant dùng một hash tag chung như `{global}` vì dễ gây hot slot. Nếu idempotency state nằm trong một database bên ngoài Redis, cần một cơ chế phối hợp ở tầng ứng dụng; Redis transaction không cung cấp atomicity xuyên hai hệ thống.

### 16.3. Persistence và failover

Redis replication thông thường **bất đồng bộ**. Sau primary crash hoặc failover, một số thay đổi vừa ACK/claim có thể chưa được replica nhận, tùy cấu hình và thời điểm đồng bộ. AOF/RDB hỗ trợ khôi phục nhưng không tự đảm bảo exactly-once hoặc không mất dữ liệu trong mọi sự cố.

Với yêu cầu xử lý quan trọng, cần:

- Cấu hình persistence và backup có thể kiểm chứng.
- Sự kiện có **ID nghiệp vụ** để phát hiện trùng sau replay.
- Khả năng tái dựng message từ nguồn đáng tin cậy nếu Stream mất dữ liệu.
- Theo dõi consumer group sau failover và phục hồi worker theo chính sách.
- Xử lý việc thay đổi topology và reconnect ở Java Cluster client.

### 16.4. ACL và lệnh quản trị

`XCLAIM`/`XAUTOCLAIM` thay owner của pending; việc sử dụng các lệnh này nên được cấp quyền cho **worker recovery** theo nguyên tắc tối thiểu. Lỗi `NOPERM` có thể là chính sách ACL, khác với `NOGROUP` do thiếu group hoặc `WRONGTYPE` do key không phải Stream.

Không tắt ACL chỉ vì worker thiếu quyền; hãy xác minh stream/group và cấu hình quyền của user mà client đang sử dụng.

## 17. Quan sát vận hành và chẩn đoán pending kẹt

Một bộ lệnh kiểm tra tại **đúng Stream và group**:

```bash
redis-cli XINFO STREAM demo:streams:claim
redis-cli XINFO GROUPS demo:streams:claim
redis-cli XINFO CONSUMERS demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping
redis-cli XPENDING demo:streams:claim shipping - + 20
redis-cli XLEN demo:streams:claim
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

Bảng chỉ số cần quan sát:

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| **PEL size** | Số message đã giao, chưa ACK trong một group | Tăng kéo dài có thể là consumer không xử lý kịp hoặc ACK lỗi |
| **Oldest pending ID** | ID nhỏ nhất trong PEL | Không tự là message idle lâu nhất |
| **Idle của pending entry** | Thời gian từ delivery/claim liên quan gần nhất | Dùng với SLA xử lý để tìm ứng viên claim |
| **Pending theo consumer** | Tải chưa ACK được gán cho mỗi owner | Phát hiện consumer chết/kẹt hoặc mất cân bằng |
| **Delivery count** | Số lượt Redis ghi nhận đã giao | Dùng như tín hiệu retry, không đồng nhất số lỗi nghiệp vụ |
| **Stream length** | Số entry còn trong Stream | Không bằng PEL size hoặc backlog của một group |
| **Consumer group lag** | Chênh lệch giữa tiến độ group và entry mới theo cách Redis tính | Có thể khác pending, phụ thuộc trạng thái group/stream/phiên bản |
| **Thời gian xử lý p95/p99** | Độ trễ nghiệp vụ của worker | Cơ sở chọn `min-idle-time` và alarm |
| **DLQ volume** | Số sự kiện không xử lý thành công | Cần xác định lỗi schema, upstream và replay |
| **Message thiếu payload** | Pending tham chiếu tới entry đã bị trim/delete | Cần xem lại retention và quy trình xóa |

**Phân biệt backlog và pending:**

- **Backlog chưa giao**: entry mới có thể chờ consumer group đọc; chúng chưa nhất thiết nằm trong PEL.
- **Pending**: đã được giao nhưng chưa ACK.
- **Stream length**: số entry còn được lưu, gồm cả entry ACK hoặc thuộc các group khác.

`XINFO GROUPS` và `XPENDING` bổ sung cho nhau; đừng cố suy toàn bộ tiến độ từ một bộ đếm duy nhất.

### 17.1. Checklist khi một group bị kẹt

1. Xác nhận key có kiểu `stream`, group còn tồn tại và kết nối đúng node.
2. Gọi `XPENDING key group` xem tổng pending.
3. Gọi `XPENDING key group - + count` hoặc thêm `IDLE` để kiểm tra owner và thời gian idle.
4. Xem `XINFO CONSUMERS`, sức khỏe tiến trình, logs, DB latency và khả năng gửi ACK.
5. Kiểm tra Stream có còn payload của những ID đang pending không.
6. Chọn min idle đủ tránh cướp job đang xử lý; không claim bằng ngưỡng 0 trên production.
7. Claim theo batch có backpressure; xử lý idempotent rồi mới ACK.
8. Đối chiếu PEL, backlog mới, DLQ và lỗi nghiệp vụ sau recovery.
9. Điều chỉnh retention, timeout và số lượng worker nếu tình trạng lặp lại.

## 18. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `XPENDING` trả `NOGROUP` | Group chưa được tạo hoặc sai tên Stream/group | Kiểm tra `XINFO GROUPS` và quy trình `XGROUP CREATE` |
| `XPENDING` trả 0 nhưng worker không có việc mới | Không có pending không đồng nghĩa có message mới; nhóm có thể đã tới cuối | Kiểm tra `XREADGROUP ... >` và nguồn producer |
| `XREADGROUP ... >` không đọc lại pending | `>` chỉ dùng đường entry mới | Dùng lịch sử pending của cùng consumer hoặc claim |
| `XCLAIM` trả ít ID hơn yêu cầu | Một số entry chưa đủ idle, không pending hoặc không còn payload | Kiểm tra `XPENDING`, min idle và dữ liệu Stream |
| `XAUTOCLAIM` trả danh sách claimed rỗng | Chưa đủ idle, cần tiếp tục cursor hoặc PEL đang thay đổi | Kiểm tra next-cursor; đừng dừng chỉ vì trang rỗng |
| `XAUTOCLAIM` trả `0-0` nhưng pending còn | Các entry chưa đủ idle ở lượt quét hiện tại | Chạy recovery theo lịch sau khi qua ngưỡng |
| Claim rồi `XPENDING` vẫn không giảm | Claim chỉ đổi owner, không ACK | Xử lý thành công rồi gọi `XACK` |
| `XACK` trả 0 | ID không còn pending trong group ở thời điểm gọi | Kiểm tra group và ownership/state, không ACK mù |
| Delivery count tăng nhanh | Worker đọc lại/claim lặp, min idle quá thấp | Kiểm tra timeout, recovery interval và logic retry |
| Cùng job được thực hiện hai lần | Worker cũ sống lại hoặc crash sau side effect trước ACK | Idempotency, fencing/attempt token, xử lý kết quả cũ |
| PEL có ID nhưng payload không tồn tại | Entry đã bị `XDEL` hoặc trim | Xem retention, deleted IDs của `XAUTOCLAIM` trên Redis 7+ |
| `XGROUP DELCONSUMER` làm mất pending mong đợi | Xóa consumer khi chưa xử lý lại pending | Claim/ACK hợp lệ trước khi xóa owner |
| `WRONGTYPE` | Key Redis không chứa Stream | Kiểm tra `TYPE` và quy ước tên key |
| `NOPERM` | ACL không cấp quyền cần thiết | Kiểm tra user/ACL, không tắt bảo mật |
| Recovery quét quá dày làm Redis chậm | COUNT lớn, nhiều worker claim liên tục | Giới hạn batch, chu kỳ quét, đo p95/p99 |
| Redis 6.2 parser lỗi phần thứ ba | Phiên bản 6.2 chưa có deleted-IDs list trong response | Parse theo phiên bản/client đã kiểm thử |
| DLQ có message nhưng group vẫn pending | Ghi DLQ xong chưa ACK, hoặc crash giữa hai thao tác | Kiểm tra chuyển trạng thái, transaction/idempotency |

## 19. Câu hỏi vận dụng có đáp án

**Câu 1.** Worker A gọi `XREADGROUP ... >` nhận message `1000-0` rồi crash trước `XACK`. Worker B dùng `XREADGROUP ... >` có tự nhận `1000-0` không?

**Đáp án:** Không theo đường đọc entry mới. Message đã giao cho group và nằm trong PEL. Có thể cho worker cũ đọc lại pending của chính mình hoặc cho worker B claim bằng `XCLAIM`/`XAUTOCLAIM`.

**Câu 2.** `XPENDING stream group` báo tổng `120`. Có nghĩa Stream đang có đúng 120 entry chưa ai từng đọc không?

**Đáp án:** Không. Đây là số entry **đã giao nhưng chưa ACK** trong PEL của group, không phải toàn bộ backlog chưa được giao hoặc tổng độ dài Stream.

**Câu 3.** `XPENDING ... - + 10` trả idle `65000` cho một ID. Có chắc consumer cũ đã chết?

**Đáp án:** Không. Consumer có thể đang xử lý một công việc dài hoặc bị kẹt upstream. Cần so sánh với SLA/timeout, heartbeat và chính sách claim.

**Câu 4.** `XCLAIM stream group worker-b 60000 1000-0` chạy khi idle của `1000-0` mới 10 giây. Điều gì xảy ra?

**Đáp án:** Entry chưa đủ ngưỡng 60.000 ms, nên thông thường không được chuyển cho worker-b và không xuất hiện trong danh sách claimed.

**Câu 5.** Sau `XCLAIM`, tổng pending giảm từ 5 xuống 4 không?

**Đáp án:** Không chỉ vì claim. Claim thay **owner** của pending; tổng pending chỉ giảm khi ACK hoặc có thay đổi PEL hợp lệ khác.

**Câu 6.** `XAUTOCLAIM` trả `nextCursor != 0-0` và `claimed=[]`. Có nên dừng không?

**Đáp án:** Không. Có thể vừa quét qua các entry không đủ idle; phải tiếp tục với next-cursor cho đến `0-0`.

**Câu 7.** `XAUTOCLAIM` trả cursor `0-0` nhưng `XPENDING` vẫn báo 10 entry. Có phải Redis lỗi?

**Đáp án:** Chưa chắc. Các entry có thể chưa đủ idle và cần lượt quét sau. Cursor `0-0` chỉ hoàn tất **vòng quét hiện tại**.

**Câu 8.** Worker A xử lý xong một giao dịch rồi mất mạng trước ACK, worker B claim và xử lý lại. Làm sao ngăn hai tác động nghiệp vụ?

**Đáp án:** Dùng idempotency key ở hệ thống đích, unique constraint/conditional update, có thể kết hợp fencing token. ACK sau khi xác nhận trạng thái hoàn thành; không kỳ vọng Redis tự bảo đảm exactly-once qua API ngoài.

**Câu 9.** Tại sao `XACK stream group id` không làm `XLEN stream` giảm?

**Đáp án:** XACK chỉ xóa metadata pending trong **một consumer group**; nội dung Stream vẫn được giữ cho tới khi bị trim/delete theo vòng đời dữ liệu.

**Câu 10.** Redis 7+ trả một danh sách ID thứ ba từ `XAUTOCLAIM`. Những ID này có phải vừa được worker xử lý thành công không?

**Đáp án:** Không. Chúng là ID của entry gốc **đã bị xóa** khỏi Stream nhưng PEL còn tham chiếu, được Redis dọn khi quét. Phải điều tra retention và khả năng phục hồi payload.

## 20. Ghi nhớ

- **PEL theo dõi message đã giao nhưng chưa ACK**, độc lập với việc message còn được lưu trong Stream.
- **`XPENDING` chỉ quan sát**: tổng pending, owner, idle và số lượt giao. Nó không claim, ACK hay xử lý nghiệp vụ.
- **`XCLAIM` phù hợp khi biết ID**, còn **`XAUTOCLAIM` tự quét PEL bằng cursor** để nhận lại entry đủ idle. Cả hai **chuyển ownership nhưng không tự hoàn thành công việc**.
- **`min-idle-time` dùng mili giây** và là một ngưỡng đánh giá, không phải chứng cứ chắc chắn worker cũ đã chết.
- Với `XAUTOCLAIM`, **tiếp tục theo next-cursor** ngay cả khi trang không có entry, dừng vòng quét khi cursor là `0-0`. Redis 7+ bổ sung danh sách ID bị xóa khỏi Stream khi dọn dangling PEL.
- **Chỉ `XACK` sau khi nghiệp vụ đạt trạng thái hoàn thành**. ACK không xóa payload của Stream; claim không làm PEL size giảm.
- **At-least-once có thể dẫn tới xử lý trùng**. Muốn hạn chế side effect phải dùng idempotency, cơ chế retry, DLQ và khi cần thì fencing/ownership version ở tầng ứng dụng.
- **Retention phải bao phủ thời gian retry/khôi phục**; trim/delete Stream quá sớm có thể làm mất payload khi message còn pending.
- **Theo dõi từng Stream/group/consumer**, phân biệt pending, backlog chưa giao và Stream length; trong Cluster, một Stream key chỉ nằm trên một hash slot.

Nắm vững `XPENDING`, `XCLAIM` và `XAUTOCLAIM` giúp bạn xây consumer group có khả năng phục hồi khi worker chết, mạng chập chờn hoặc một message xử lý lâu bất thường. Thiết kế tốt luôn bắt đầu từ ngữ nghĩa nghiệp vụ: **được phép xử lý lại hay không, ACK ở đâu, dữ liệu gốc được lưu bao lâu, và hệ thống đích chống trùng thế nào**.

