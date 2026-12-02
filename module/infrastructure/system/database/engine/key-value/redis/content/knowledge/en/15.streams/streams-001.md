# Mô hình nhật ký sự kiện và cấu trúc Stream ID trong Redis

## 1. Vì sao Redis Streams phù hợp với nhật ký sự kiện?

Trong một hệ thống có nhiều thành phần, một hành động như “đơn hàng được tạo”, “thanh toán thành công” hoặc “thiết bị phát cảnh báo” thường cần được nhiều dịch vụ tiếp nhận. Chúng ta muốn **ghi nhận sự kiện theo thứ tự**, đọc các sự kiện mới, và có khả năng **đọc lại** khi client bị gián đoạn.

**Redis Streams** cung cấp cấu trúc dữ liệu có thứ tự để lưu các bản ghi sự kiện (*entries*). Một Stream có thể coi như một **nhật ký sự kiện được nối thêm** (*append-oriented event log*): producer thêm entry bằng `XADD`, client đọc bằng `XRANGE` hoặc `XREAD`, và nhiều consumer có thể phối hợp bằng consumer group. Các entry được nhận diện bằng **Stream ID** tăng dần.

Đây là nền tảng của chương **Streams** trong module học Redis: sau khi đã biết String, Hash, Set, Sorted Set và TTL, ta có thể chọn Streams khi bài toán cần một chuỗi bản ghi có thứ tự, lưu lại được trong Redis và đọc tiếp từ một vị trí xác định. Bài học này tập trung vào **mô hình log** và **cấu trúc Stream ID**, trước khi đào sâu các cơ chế điều phối consumer hoặc tối ưu vận hành.

Sau khi học, bạn có thể:

1. Mô tả được quan hệ giữa Stream key, entry ID và các cặp field–value.
2. Giải thích vì sao Stream khác List và Pub/Sub.
3. Đọc và phân tích ID dạng `milliseconds-sequence`, hiểu quy tắc tăng đơn điệu trong một Stream.
4. Phân biệt ID tự sinh `*`, ID chỉ định thủ công và ý nghĩa của `0-0`, `$`, `>` trong **đúng ngữ cảnh lệnh**.
5. Đọc lịch sử theo ID với `XRANGE` và đọc tiếp theo offset với `XREAD`.
6. Nhận biết giới hạn của timestamp trong Stream ID, chính sách retention và những rủi ro khi dùng Streams làm hàng đợi sự kiện.

> **Nguyên tắc nền tảng:** Redis Stream là một cấu trúc dữ liệu **có lưu lịch sử cho đến khi bị xóa/trim hoặc key hết hạn**; nó không tự bảo đảm lưu bền tuyệt đối, “exactly once” hay thứ tự toàn cục giữa nhiều Stream khác nhau.

## 2. Mô hình nhật ký sự kiện: producer, Stream, consumer

Sơ đồ minh họa một dịch vụ thương mại điện tử:

```text
  Checkout service                     Redis
  (producer)                       Stream key
       |                   prod:shop:orders:events
       |                                  |
       | XADD event=order_created        v
       +---------------------->  +---------------------------+
                                 | 1700000000000-0          |
  Payment service                | type=order_created       |
  Notification service           | orderId=o101             |
  Analytics service              +---------------------------+
       ^                         | 1700000000001-0          |
       | XRANGE / XREAD          | type=order_paid          |
       +------------------------ | orderId=o101             |
                                 +---------------------------+
                                 | ... các entry tiếp theo  |
                                 +---------------------------+

                   Theo thứ tự Stream ID tăng dần
```

**Producer** ghi các bản ghi vào Stream. **Consumer** có thể đọc lịch sử hoặc đợi bản ghi mới. Việc đọc thông thường **không tự xóa entry**, nên một consumer khác vẫn có thể đọc lại những entry đó nếu chúng còn được giữ trong Redis.

### 2.1. Stream là log có thể chỉnh vòng đời, không phải dữ liệu bất biến tuyệt đối

Khi dùng `XADD` theo cách thông thường, mỗi bản ghi mới được **nối ở cuối**, với ID lớn hơn bản ghi đã được phát hành trước trong cùng Stream. Nhưng Redis cũng cung cấp `XDEL` để xóa entry theo ID và `XTRIM` để cắt bớt lịch sử.

Vì vậy, gọi Streams là “append-only log” là mô hình tư duy **cho đường ghi sự kiện bình thường**, không có nghĩa Redis không bao giờ xóa hoặc làm mất bản ghi. Sau khi trim, một consumer rất chậm có thể không còn đọc được các entry cũ.

### 2.2. Một key Stream khác một entry

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Stream key | `prod:shop:orders:events` | Tên key Redis, kiểu dữ liệu là `stream` |
| Entry ID | `1700000000000-0` | Định danh có thứ tự của một entry trong Stream |
| Field | `type`, `orderId` | Tên thuộc tính trong entry |
| Value | `order_created`, `o101` | Nội dung thuộc tính |
| Entry | ID + danh sách field–value | Một bản ghi sự kiện hoàn chỉnh tại vị trí trong log |
| Read offset | ID entry đã xử lý/đọc gần nhất | Điểm tiếp tục đọc lịch sử |

Không nên nhầm tên Stream key với ID: **một key chứa nhiều entry**, mỗi entry có ID riêng. ID là duy nhất **trong phạm vi một Stream**, không phải mã định danh nghiệp vụ toàn hệ thống.

## 3. Tạo và quan sát Stream đầu tiên

Trên Redis phục vụ thực hành, chạy:

```redis
DEL demo:stream:orders
XADD demo:stream:orders * type order_created orderId o101
XADD demo:stream:orders * type order_paid orderId o101 amountVnd 250000
XADD demo:stream:orders * type order_created orderId o102

TYPE demo:stream:orders
XLEN demo:stream:orders
XRANGE demo:stream:orders - +
```

Mỗi `XADD` trả về một ID, ví dụ dạng `1795900000000-0`. **Không dự đoán cứng ID cụ thể** khi dùng `*`, vì Redis quyết định ID khi xử lý lệnh. `TYPE` trả `stream`, `XLEN` trả `3` nếu không có client khác sửa hoặc cắt key. `XRANGE` trả ba bản ghi theo ID tăng dần.

### 3.1. Cú pháp cơ bản của XADD

```redis
XADD key id field value [field value ...]
```

Trong đó:

- `key` là tên Stream; nếu chưa tồn tại, Redis tạo Stream khi thêm entry hợp lệ.
- `id` có thể là `*` để Redis tự cấp ID, hoặc một ID thủ công tuân thủ quy tắc thứ tự.
- Mỗi entry có một hay nhiều **cặp field–value**.
- Giá trị của field được lưu như dữ liệu chuỗi byte; Redis **không tự kiểm tra schema JSON hoặc kiểu số nghiệp vụ**.
- Một entry có thể mang nhiều field; ví dụ `type`, `orderId`, `tenantId`, `occurredAt`, `schemaVersion`.

Lệnh `XADD` được xử lý nguyên tử như một lệnh Redis. Tuy nhiên, việc gọi `XADD` sau khi lưu đơn hàng trong cơ sở dữ liệu khác **không tự tạo giao dịch phân tán** giữa Redis và cơ sở dữ liệu đó.

### 3.2. Field–value là payload của sự kiện

Hai entry sau được Redis xem là hai bản ghi khác nhau dù có chung `orderId`:

```redis
XADD demo:stream:orders * type order_created orderId o103
XADD demo:stream:orders * type order_created orderId o103
```

Redis Stream **không tự khử trùng lặp theo payload**. Mỗi lần `XADD` thành công có thể tạo một entry mới với ID mới. Nếu cùng một yêu cầu mạng bị gửi lại sau timeout mà ứng dụng không biết lệnh trước đã thành công hay chưa, sự kiện nghiệp vụ có thể bị ghi **hai lần**.

Để xử lý retry an toàn, hãy thiết kế **event ID nghiệp vụ** hoặc idempotency key riêng, kết hợp với cơ chế kiểm tra/giao dịch phù hợp. Stream ID không thay thế event ID do nghiệp vụ quản lý.

## 4. Cấu trúc Stream ID: milliseconds-sequence

Một ID chuẩn thường được hiển thị theo định dạng:

```text
1700000000000-0
|-----------| |
milliseconds sequence
```

Mỗi ID gồm **hai thành phần số nguyên không dấu**:

1. **Milliseconds time**: phần số bên trái dấu `-`, thường biểu diễn mốc thời gian Unix tính bằng mili giây.
2. **Sequence number**: phần số bên phải, dùng để phân biệt và sắp thứ tự các entry có cùng phần milliseconds.

Redis lưu và so sánh hai phần ID như các số nguyên, không đơn giản so sánh hai chuỗi ký tự thô. Phần thời gian và phần sequence được biểu diễn dưới dạng số nguyên không dấu 64 bit trong cấu trúc ID của Redis. Vì thế một chương trình Java nên giữ ID ở dạng chuỗi nguyên vẹn hoặc kiểu chuyên dụng của client; nếu phải phân tích, cần tránh giả định mọi giá trị có thể biểu diễn bằng một `int` 32 bit.

### 4.1. Các ví dụ cùng timestamp

```text
1700000000000-0
1700000000000-1
1700000000000-2
1700000000001-0
```

Thứ tự tăng dần là như trên:

- Cùng `1700000000000` mili giây, phần sequence `0`, `1`, `2` quyết định thứ tự.
- Khi phần milliseconds tăng lên `1700000000001`, sequence có thể trở về `0`.
- Mỗi ID phải lớn hơn ID được cấp trước đó trong **cùng một Stream** đối với thao tác thêm mới thông thường.

Hãy coi ID là **tọa độ trong log**: từ ID nào, client có thể tiếp tục đọc các entry xuất hiện sau nó. Không nên coi ID tự động là định danh đơn hàng, mã nghiệp vụ hay chứng cứ tuyệt đối cho thời điểm sự kiện thực sự xảy ra.

### 4.2. Minh họa bằng ID thủ công trên key thử nghiệm

Để nhìn được thứ tự cố định, tạo một key mới hoàn toàn:

```redis
DEL demo:stream:manual-id
XADD demo:stream:manual-id 1000-0 type alpha
XADD demo:stream:manual-id 1000-1 type beta
XADD demo:stream:manual-id 1001-0 type gamma
XRANGE demo:stream:manual-id - +
```

Các ID trong ví dụ là số đơn giản để dễ học, **không đại diện cho thời gian hiện tại**. Các lệnh thành công vì ID tăng dần. Redis trả về chính ID đã được yêu cầu:

```text
1000-0   -> type=alpha
1000-1   -> type=beta
1001-0   -> type=gamma
```

Thử thêm lại một ID đã dùng:

```redis
XADD demo:stream:manual-id 1000-1 type duplicate
```

Lệnh phải **báo lỗi** vì ID không lớn hơn ID hiện tại cao nhất đã được phát hành (`1001-0`). Redis không dùng trùng một ID để thay thế entry cũ.

### 4.3. ID không phải một timestamp tin cậy cho mọi mục đích

Với `XADD key * ...`, Redis thường lấy phần milliseconds từ thời gian trên máy chủ, đồng thời giữ quy tắc ID tăng. Nhưng:

- Đồng hồ server có thể lệch hoặc bị điều chỉnh.
- Nhiều sự kiện phát sinh cùng mili giây có thể nhận các sequence khác nhau.
- Producer có thể tự chỉ định ID hợp lệ, làm phần milliseconds **khác thời điểm thực sự xảy ra sự kiện**.
- Sự kiện có thể được tạo ở hệ thống nguồn trước khi Redis nhận và ghi nó.
- Thứ tự trong **hai Stream khác nhau** không tự tạo thành một thứ tự giao dịch toàn cục.

Nếu nghiệp vụ cần phân biệt **event time** với **ingest time**, hãy lưu thêm field như `occurredAt` hoặc `sourceTimestamp` do ứng dụng cung cấp, kèm quy tắc xác thực và timezone. Không nên dựa hoàn toàn vào 13 chữ số đầu ID để lập báo cáo tài chính, SLA hay audit.

## 5. Tạo ID tự động và quy tắc tăng đơn điệu

### 5.1. Dấu * khi thêm entry

Cách phổ biến nhất là để Redis cấp ID:

```redis
XADD demo:stream:auto * type order_created orderId o201
XADD demo:stream:auto * type order_paid orderId o201
```

Khi nhận `*`, Redis xác định ID mới tuân thủ quy tắc tăng trong Stream. Ứng dụng **nên lưu lại ID mà lệnh XADD trả về** nếu cần tra cứu/đối soát. Không tự tính ID bằng `System.currentTimeMillis()` rồi giả định nó sẽ khớp với ID Redis đã cấp.

### 5.2. Một ID thủ công phải lớn hơn ID cuối

Với Stream đã có các entry tới `1001-0`, ví dụ:

```redis
XADD demo:stream:manual-id 1001-1 type delta
XADD demo:stream:manual-id 1002-0 type epsilon
```

Hai lệnh này hợp lệ nếu không có client khác chen vào với ID lớn hơn trước đó. Ngược lại, `XADD key 1000-9 ...` là không hợp lệ trên Stream đang có ID cuối lớn hơn, dù số sequence 9 trông có vẻ “lớn”.

**Quy tắc so sánh là theo cặp:** ưu tiên so phần milliseconds; nếu bằng nhau mới so phần sequence. Bởi vậy `1002-0` lớn hơn `1001-999999`.

### 5.3. ID 0-0 có vai trò đặc biệt

`0-0` là ID **tối thiểu** và được dùng phổ biến làm mốc bắt đầu lịch sử. Redis không cho thêm một entry có ID `0-0` bằng `XADD`. Nó thường xuất hiện trong lệnh đọc:

```redis
XREAD STREAMS demo:stream:manual-id 0-0
```

Lệnh này yêu cầu đọc những entry có ID **lớn hơn `0-0`**, tức mọi entry còn được lưu trong ví dụ. `0-0` ở đây là **cursor**, không phải một entry đã được ghi.

### 5.4. Chỉ định phần milliseconds và sinh sequence

Từ Redis **7.0**, `XADD` còn hỗ trợ dạng `milliseconds-*` để Redis tự chọn phần sequence hợp lệ khi ứng dụng cung cấp phần milliseconds:

```redis
DEL demo:stream:partial-auto
XADD demo:stream:partial-auto 1000-* type first
XADD demo:stream:partial-auto 1000-* type second
XRANGE demo:stream:partial-auto - +
```

Trong một Stream mới, với mốc milliseconds khác 0, kết quả minh họa thường là `1000-0` rồi `1000-1`. Không dùng tính năng này để vượt qua quy tắc tăng ID: nếu phần milliseconds đề xuất nhỏ hơn ID cuối theo thứ tự, Redis không thể tự tạo một ID hợp lệ bằng cách chỉ đổi sequence.

Nếu hệ thống chạy Redis cũ hơn 7.0, cú pháp `milliseconds-*` không khả dụng; dùng `*` hoặc ID đầy đủ tương thích với phiên bản đang triển khai.

### 5.5. Xóa entry không cho phép tùy tiện tái sử dụng ID

Ngay cả khi một entry bị `XDEL` hoặc `XTRIM` loại bỏ, Stream vẫn có metadata về tiến trình cấp ID. Việc xóa một entry không có nghĩa sau đó có thể gọi `XADD` với ID cũ để “điền lại lỗ trống” trong lịch sử. Muốn làm mới hoàn toàn một Stream key là một quyết định vận hành khác và có thể ảnh hưởng tới tất cả cursor/consumer group đang tham chiếu key.

## 6. Thứ tự: ID, entry và thời gian nghiệp vụ

Một hệ thống có ba thời điểm có thể khác nhau:

```text
12:00:00.010  Đơn hàng được tạo tại ứng dụng
12:00:00.070  Ứng dụng gửi XADD qua mạng
12:00:00.075  Redis xử lý XADD và cấp Stream ID
```

Vì vậy:

- **Thời điểm nghiệp vụ** có thể nằm trong field `occurredAt`.
- **Thời điểm ghi vào Redis** có thể tương quan với phần milliseconds của ID tự động.
- **Thứ tự Stream** dựa trên **ID**, phản ánh thứ tự entry trong log của key đó.

Đối với một Stream, Redis duy trì ID có thứ tự tăng; nhưng khi các producer đến từ nhiều máy khác nhau, việc một event phát sinh sớm hơn **không bảo đảm** nó được append sớm hơn. Độ trễ mạng, retry, backpressure và các pipeline bất đồng bộ có thể làm các event tới Redis không trùng thứ tự nghiệp vụ.

### 6.1. Đọc nhiều Stream không sinh ra một log toàn cục

Ví dụ:

```text
Stream A: 1000-0, 1002-0
Stream B: 1001-0, 1003-0
```

Mỗi Stream duy trì thứ tự riêng. Không thể chỉ ghép hai danh sách theo ID rồi khẳng định đó là **thứ tự thực sự của mọi sự kiện trong toàn hệ thống**, đặc biệt khi các Stream hoặc producer dùng đồng hồ khác nhau. Nếu cần một thứ tự tổng duy nhất, kiến trúc phải xác định một sequencer hoặc cơ chế đồng bộ có thẩm quyền.

### 6.2. Đọc ID dưới dạng chuỗi hay số?

Không sắp xếp các chuỗi ID bằng phép so sánh chuỗi thô:

```text
"9-0" và "10-0"
```

Về số, `9-0 < 10-0`; so sánh từ điển của chuỗi có thể cho kết quả ngược vì ký tự `'9'` đứng sau `'1'`. Redis xử lý ID theo cấu trúc số. Nếu ứng dụng cần so sánh ở client, hãy dùng kiểu Stream ID của thư viện hoặc tách hai thành phần và so sánh số có kiểm soát.

## 7. Đọc lịch sử bằng XRANGE và XREVRANGE

### 7.1. XRANGE theo thứ tự tăng

```redis
XRANGE key start end [COUNT count]
```

Ví dụ với Stream ID thủ công đã tạo:

```redis
XRANGE demo:stream:manual-id - +
XRANGE demo:stream:manual-id 1000-0 1001-0
XRANGE demo:stream:manual-id - + COUNT 2
```

Trong lệnh `XRANGE`:

- `-` nghĩa là cận ID nhỏ nhất có thể.
- `+` nghĩa là cận ID lớn nhất có thể.
- `start` và `end` **mặc định bao gồm** ID ở cận.
- `COUNT` giới hạn số entry trả về trong một lần gọi.

Lệnh đầu đọc toàn bộ entry **còn được giữ lại**; lệnh thứ hai đọc khoảng từ `1000-0` đến `1001-0`; lệnh thứ ba lấy tối đa hai entry đầu theo thứ tự tăng.

Vì thao tác này trả payload của từng entry, không nên gọi `XRANGE key - +` thường xuyên trên Stream lớn chỉ để đếm bản ghi. Dùng `XLEN` hoặc các truy vấn có `COUNT` khi chỉ cần số lượng hoặc một cửa sổ nhỏ.

### 7.2. Cận mở để phân trang không trùng

Với phiên bản Redis hỗ trợ cận ID mở, thêm `(` trước ID để **loại trừ** ID đó:

```redis
XRANGE demo:stream:manual-id (1000-0 + COUNT 2
```

Lệnh lấy tối đa hai entry có ID **lớn hơn `1000-0`**. Cách này hữu ích cho phân trang:

1. Lấy trang đầu bằng `XRANGE key - + COUNT n`.
2. Ghi nhớ ID của entry cuối trang.
3. Lấy trang tiếp bằng `XRANGE key (lastId + COUNT n`.

Nếu không loại trừ `lastId`, entry cuối của trang trước sẽ xuất hiện lại trong trang sau vì `XRANGE` mặc định gồm cả cận dưới.

### 7.3. XREVRANGE đọc theo chiều giảm

```redis
XREVRANGE key end start [COUNT count]
```

Ví dụ:

```redis
XREVRANGE demo:stream:manual-id + - COUNT 2
```

Lệnh trả tối đa hai entry có ID cao nhất trước. `XREVRANGE` thích hợp để xem “sự kiện mới nhất” cho một công cụ chẩn đoán, trong khi `XRANGE` thuận tiện để phát lại lịch sử từ cũ đến mới.

## 8. XREAD: đọc tiếp theo offset trong mô hình log

### 8.1. XREAD trả các entry có ID lớn hơn cursor

```redis
XREAD [COUNT count] [BLOCK milliseconds] STREAMS key id
```

Giả sử Stream chứa các entry:

```text
1000-0  alpha
1000-1  beta
1001-0  gamma
1001-1  delta
```

Khi gọi:

```redis
XREAD COUNT 2 STREAMS demo:stream:manual-id 1000-0
```

Redis trả những entry **có ID lớn hơn `1000-0`**, tối đa hai entry. Với dữ liệu trong ví dụ, hai entry kế tiếp là `1000-1` và `1001-0`.

**Khác biệt quan trọng:** `XRANGE key 1000-0 +` có thể gồm entry `1000-0`, còn `XREAD STREAMS key 1000-0` trả **những entry sau ID đó**. Cơ chế cursor này làm cho `XREAD` thuận tiện với consumer đọc tiếp tục theo từng đợt.

### 8.2. Lưu lastId để tiếp tục sau khi khởi động lại

Một consumer đơn giản có thể vận hành như sau:

```text
lastId = "0-0"

loop:
    entries = XREAD COUNT 100 STREAMS eventStream lastId
    for entry in entries theo thứ tự ID:
        xử lý entry
        nếu xử lý thành công:
            lastId = entry.id
            lưu checkpoint theo chính sách ứng dụng
```

Nếu Stream còn lịch sử, `0-0` bắt đầu từ entry cũ nhất còn được lưu. Sau khi xử lý `1000-1`, lưu `lastId = "1000-1"` và lần đọc sau chỉ lấy ID lớn hơn.

**Ranh giới lỗi:** nếu consumer xử lý thành công một entry rồi chết trước khi lưu checkpoint, khi khởi động lại nó có thể xử lý entry đó lần nữa. Nếu lưu checkpoint quá sớm (trước khi xử lý thành công), nó có thể **bỏ qua** entry chưa được xử lý. Vì vậy, checkpoint và idempotency phải được thiết kế theo yêu cầu nghiệp vụ; `XREAD` tự nó không cung cấp acknowledgement hay exactly-once.

### 8.3. BLOCK chờ sự kiện mới

`XREAD` là lệnh đọc không chặn khi không có `BLOCK`. Để chờ entry mới đến tối đa 5 giây:

```redis
XREAD BLOCK 5000 STREAMS demo:stream:orders $
```

Khi `$` được dùng với `XREAD`, Redis hiểu đó là **ID mới nhất hiện tại** để chỉ chờ những entry được thêm sau thời điểm lệnh bắt đầu. Đây là lựa chọn dành cho consumer chỉ muốn nhận **sự kiện tương lai**, không cần lịch sử đã có.

`BLOCK 0` nghĩa là **chờ vô thời hạn** cho tới khi có dữ liệu hoặc kết nối bị ngắt; khi không có entry nào đến trong khoảng `BLOCK 5000`, Redis có thể trả nil.

**Bẫy quan trọng:** không dùng lại `$` cho mọi lần polling sau khi đã có dữ liệu. Nếu một consumer lấy một loạt entry, xử lý một lúc rồi lại gửi `XREAD ... $`, nó có thể bỏ qua những entry được ghi trong lúc xử lý. Sau lần nhận đầu tiên, hãy cập nhật cursor bằng **ID cuối đã nhận/xử lý** theo chính sách thích hợp.

### 8.4. $ không có nghĩa giống 0-0

| Giá trị cursor trong `XREAD` | Ý nghĩa |
| --- | --- |
| `0-0` | Đọc từ lịch sử còn lưu, vì các entry hợp lệ có ID lớn hơn 0-0 |
| ID cụ thể, ví dụ `1000-1` | Đọc những entry có ID **lớn hơn** ID đã biết |
| `$` | Chỉ lấy entry **mới xuất hiện sau** khi thiết lập lần đọc đó |

Khi dịch vụ cần không bỏ lỡ sự kiện, nên dùng checkpoint bền và cơ chế đọc tiếp thay vì chỉ luôn đọc từ `$`.

## 9. Các ký hiệu ID đặc biệt và ngữ cảnh của lệnh

Cùng một ký hiệu có thể có ý nghĩa khác nhau giữa các lệnh. Không áp dụng máy móc một giá trị đặc biệt cho mọi API.

| Ký hiệu | Ngữ cảnh | Ý nghĩa |
| --- | --- | --- |
| `*` | `XADD key * ...` | Redis tự cấp toàn bộ ID |
| `milliseconds-*` | `XADD` trên Redis 7.0+ | Redis tự cấp sequence theo phần milliseconds được chọn |
| `0-0` | `XREAD STREAMS key 0-0` | Cursor ở đầu lịch sử |
| `-` và `+` | `XRANGE`/`XREVRANGE` | Cận ID tối thiểu/tối đa |
| `(some-id` | `XRANGE`/`XREVRANGE` hỗ trợ cận mở | Không bao gồm ID ở cận đó |
| `$` | `XREAD` | Chỉ đọc entry được thêm mới sau thời điểm lệnh bắt đầu |
| `$` | `XGROUP CREATE` | Tạo group bắt đầu tại cuối Stream hiện có |
| `>` | `XREADGROUP ... STREAMS key >` | Nhận các entry chưa từng được giao cho consumer group đó |

Ký hiệu `>` **không phải** cursor thông thường của `XREAD`. Nó có ý nghĩa riêng trong mô hình consumer group; đừng thay `lastId` bằng `>` khi dùng `XREAD` độc lập.

## 10. Consumer group và Stream ID: liên hệ nền tảng

Một điểm mạnh của Streams là nhiều worker có thể phối hợp xử lý một Stream bằng **consumer group**. Group quản lý vị trí đã giao, danh sách entry đang chờ xác nhận (*Pending Entries List*, PEL) và trạng thái consumer.

Tạo một group trên Stream mới trong môi trường thử nghiệm:

```redis
XGROUP CREATE demo:stream:group-example demo-group 0 MKSTREAM
XADD demo:stream:group-example * type order_created orderId o301
XADD demo:stream:group-example * type order_paid orderId o301
XREADGROUP GROUP demo-group worker-1 COUNT 10 STREAMS demo:stream:group-example >
```

Giải thích:

- `XGROUP CREATE key group 0 MKSTREAM` tạo group và cho phép bắt đầu từ lịch sử hiện có; `MKSTREAM` tạo một key Stream rỗng nếu chưa tồn tại.
- `XREADGROUP ... >` yêu cầu những entry **chưa được giao trước đó cho group**.
- Các entry đã được giao cho consumer có thể nằm trong **PEL** cho đến khi được xác nhận.
- `XACK key group id` đánh dấu một ID đã được xử lý xong trong group, **không xóa entry khỏi Stream log**.

Nếu tạo group bằng `$` trên một Stream đã có dữ liệu, group bắt đầu tại cuối hiện tại và bình thường chỉ nhận entry **mới** trong các lần đọc với `>`. Chọn `0` hay `$` khi tạo group là một quyết định quan trọng về việc có muốn xử lý backlog cũ hay không.

### 10.1. Lịch sử log và tiến độ của consumer là hai thứ khác nhau

```text
Stream log:
  id-A -- id-B -- id-C -- id-D -- id-E

Group "billing":
  id-A: ACK
  id-B: PENDING
  id-C: ACK

Group "analytics":
  id-A: ACK
  id-B: ACK
  id-C: PENDING

Các entry vẫn có thể tồn tại trong Stream sau ACK.
```

Một Stream có thể có nhiều consumer group với tiến độ và PEL riêng. Việc một group xác nhận `id-B` không khiến group khác tự động xem `id-B` là đã xử lý.

Khi consumer lỗi sau khi nhận nhưng trước `XACK`, entry có thể được phục hồi/nhận lại theo cơ chế pending và các lệnh hỗ trợ như `XPENDING`, `XCLAIM`, `XAUTOCLAIM`. Vì có thể xử lý lặp lại trong trường hợp retry, thiết kế nên theo hướng **at-least-once có idempotency** thay vì giả định exactly-once.

### 10.2. Retention có thể ảnh hưởng pending

Nếu một entry còn trong PEL nhưng đã bị `XDEL` hoặc `XTRIM` xóa khỏi Stream, trạng thái group và payload lưu trong log có thể không còn đồng nhất. Consumer có thể gặp entry pending không còn payload để xử lý lại.

Vì vậy, chọn chính sách xóa/trim cần xét **consumer chậm nhất**, thời hạn retry và yêu cầu đối soát, không chỉ xét lượng bộ nhớ của Stream. Consumer group không biến một log đã bị xóa payload thành dữ liệu có thể khôi phục đầy đủ.

## 11. Retention: XTRIM, XDEL và giới hạn log

### 11.1. Stream có thể tăng kích thước vô hạn nếu không được quản lý

`XADD` không tự dọn lịch sử khi không được yêu cầu. Một producer ghi hàng nghìn event mỗi giây có thể khiến Stream dùng nhiều RAM, tăng kích thước persistence và gây áp lực vận hành.

Có thể giới hạn chiều dài gần đúng khi ghi:

```redis
XADD demo:stream:bounded MAXLEN ~ 1000 * type inventory_changed productId p104
```

Hoặc chủ động cắt log:

```redis
XTRIM demo:stream:bounded MAXLEN ~ 1000
```

`MAXLEN ~ 1000` yêu cầu **trim xấp xỉ** để Redis có thể tối ưu việc loại bỏ các node/chunk nội bộ, nên không bảo đảm sau mỗi lệnh số entry chính xác bằng 1000. Khi nghiệp vụ cần giới hạn chính xác, cần hiểu tùy chọn exact tương ứng và chấp nhận chi phí thực thi có thể cao hơn.

Redis cũng hỗ trợ chiến lược trim theo **MINID** ở các phiên bản hỗ trợ, giúp giữ lại entry có ID đạt ngưỡng. Tuy nhiên, nếu ID thủ công khác thời gian thực hoặc đồng hồ lệch, `MINID` không tự tương đương một chính sách “giữ N ngày theo event time”.

### 11.2. XDEL xóa một entry theo ID

```redis
XDEL demo:stream:manual-id 1000-1
XRANGE demo:stream:manual-id - +
```

Nếu `1000-1` đang có, `XDEL` trả về số entry đã xóa. Khoảng ID sẽ có thể bị **khuyết**:

```text
1000-0
1001-0
1001-1
1002-0
```

Khi xóa entry, Redis không đánh số lại các ID còn lại. Stream vẫn có thể tồn tại dưới dạng một key Stream kể cả khi không còn entry nào (khác với nhiều cấu trúc tập hợp như List/Set thường xóa key khi hết phần tử). Khi cần xóa **toàn bộ key cùng metadata**, đó là phạm vi của `DEL key`, không phải một lời gọi `XDEL`.

### 11.3. Trim làm đứt lịch sử

Nếu một client lưu cursor `1000-0`, sau đó Stream đã bị trim hết các entry từ `1000-0` tới `1200-0`, client không thể dùng `XREAD` để lấy lại những payload đã bị xóa chỉ bằng cursor cũ. Nó chỉ đọc được những entry **còn tồn tại** với ID lớn hơn cursor.

Do đó:

- Xác định thời gian giữ dữ liệu theo yêu cầu xử lý lại, audit và vận hành.
- Theo dõi độ trễ của các consumer/group, kích thước PEL và tốc độ ghi.
- Lưu trữ dữ liệu cần giữ lâu trong hệ thống bền vững phù hợp thay vì dựa hoàn toàn vào RAM Redis.
- Kiểm soát việc xóa/trim trên môi trường production bằng quyền lệnh thích hợp.

## 12. So sánh Streams với List và Pub/Sub

| Tiêu chí | Redis Streams | Redis List | Redis Pub/Sub |
| --- | --- | --- | --- |
| Mô hình chính | Nhật ký entry có ID tăng dần | Danh sách phần tử có thứ tự vị trí | Kênh phát thông điệp trực tiếp |
| Đọc có tự xóa dữ liệu? | Thông thường **không** | `LPOP`/`RPOP` **có** xóa phần tử | Không lưu lịch sử để đọc lại |
| Đọc lại lịch sử | `XRANGE`/`XREAD` nếu entry còn lưu | Không có cursor log tương đương | Không có replay cho subscriber đã bỏ lỡ |
| Định danh bản ghi | **Stream ID** | Không có ID riêng cho từng phần tử | Không có ID log mặc định |
| Chia việc giữa consumer | Consumer group | Phải tự thiết kế nếu cần ack/retry | Subscriber đang kết nối nhận theo cơ chế pub/sub |
| Retention | `XTRIM`, `XDEL`, chính sách key | `LTRIM`, thao tác pop, TTL key | Không có log retention mặc định |
| Bảo đảm xử lý nghiệp vụ | Cần ack, retry, idempotency và thiết kế persistence | Cần cơ chế bổ sung | Không phải cơ chế lưu trữ bền tin nhắn |

Streams phù hợp khi cần **có log và cursor**, đặc biệt nếu consumer phải đọc tiếp sau gián đoạn. List có thể đơn giản hơn cho deque/FIFO nhẹ. Pub/Sub phù hợp cho thông báo thời gian thực nơi subscriber có thể chấp nhận việc bỏ lỡ thông điệp lúc offline.

Không nên mặc định Streams luôn tối ưu hơn: nó có chi phí metadata, quản lý group, retention và vận hành. Hãy chọn theo mục tiêu: phát thông báo, xử lý công việc, đọc lại lịch sử, throughput và chính sách thất bại.

## 13. Java: ghi sự kiện và xử lý Stream ID

Trong Java, cần đối xử với Stream ID như **một giá trị opaque có cấu trúc**, giữ nguyên ID Redis trả về để đọc tiếp hoặc ghi vào log/metadata. Với Jedis, một số phiên bản cung cấp `StreamEntryID` và các phương thức `xadd`/`xrange`/`xread`, nhưng tên overload có thể khác nhau giữa các bản.

Ví dụ minh họa cách thêm entry bằng **Jedis** trong môi trường thực hành:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.StreamEntryID;

public class RedisStreamProducerDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String streamKey = "demo:stream:java:orders";

            Map<String, String> event = new LinkedHashMap<>();
            event.put("type", "order_created");
            event.put("orderId", "o401");
            event.put("schemaVersion", "1");

            // Jedis: StreamEntryID.NEW_ENTRY tuong ung XADD key *
            StreamEntryID redisId =
                jedis.xadd(streamKey, StreamEntryID.NEW_ENTRY, event);

            System.out.println("Stream ID = " + redisId);
            System.out.println("Current stream length = " + jedis.xlen(streamKey));
        }
    }
}
```

Ví dụ giả định phiên bản Jedis có overload `xadd(String, StreamEntryID, Map)` và hằng `StreamEntryID.NEW_ENTRY` tương ứng; cần kiểm tra API cụ thể của dependency đang dùng trước khi biên dịch. Khi kết nối Redis production, cấu hình xác thực, TLS, pooling, timeout và retry có kiểm soát; không ghi ID do ứng dụng tự đoán thay cho ID trả về.

### 13.1. Parser/so sánh ID theo cấu trúc số

Để giải thích phần milliseconds và sequence mà không phụ thuộc một bản Jedis, có thể viết helper Java độc lập. Dùng `BigInteger` để không vô tình làm tràn `long` khi phân tích số nguyên không dấu lớn:

```java
import java.math.BigInteger;
import java.time.Instant;

public final class StreamId {
    public final BigInteger milliseconds;
    public final BigInteger sequence;

    private StreamId(BigInteger milliseconds, BigInteger sequence) {
        this.milliseconds = milliseconds;
        this.sequence = sequence;
    }

    public static StreamId parse(String id) {
        if (id == null || !id.matches("[0-9]+-[0-9]+")) {
            throw new IllegalArgumentException("Expected milliseconds-sequence ID");
        }
        String[] parts = id.split("-", 2);
        BigInteger ms = new BigInteger(parts[0]);
        BigInteger seq = new BigInteger(parts[1]);
        BigInteger max = BigInteger.ONE.shiftLeft(64).subtract(BigInteger.ONE);
        if (ms.compareTo(max) > 0 || seq.compareTo(max) > 0) {
            throw new IllegalArgumentException("Stream ID component out of range");
        }
        return new StreamId(ms, seq);
    }

    public int compareTo(StreamId other) {
        int timeOrder = milliseconds.compareTo(other.milliseconds);
        if (timeOrder != 0) {
            return timeOrder;
        }
        return sequence.compareTo(other.sequence);
    }

    public String toString() {
        return milliseconds + "-" + sequence;
    }

    public static void main(String[] args) {
        StreamId a = StreamId.parse("1000-9");
        StreamId b = StreamId.parse("1001-0");
        System.out.println(a.compareTo(b) < 0); // true

        StreamId example = StreamId.parse("1700000000000-2");
        System.out.println(Instant.ofEpochMilli(
            example.milliseconds.longValueExact()
        )); // chi minh hoa mốc milliseconds tren mien cua Instant/long
    }
}
```

Helper trên dành cho **minh họa so sánh cặp số**, không thay thế parser chính thức của Redis client. `Instant.ofEpochMilli` chỉ thích hợp khi phần milliseconds nằm trong miền thời gian Java hỗ trợ; với ID do ứng dụng chỉ định tùy ý, không bắt buộc chuyển sang `Instant`. Nếu chỉ cần lưu offset, cách đơn giản và an toàn là giữ nguyên chuỗi ID từ Redis.

### 13.2. Thiết kế payload và event ID nghiệp vụ

Trong một service Java, nên tách ít nhất ba khái niệm:

```text
streamKey = "prod:shop:orders:events"
streamId  = "1700000000000-2"      // ID do Redis cấp trong Stream
eventId   = "evt-9f3a..."          // ID nghiệp vụ để chống xử lý lặp
orderId   = "o401"                 // Định danh đơn hàng
```

`streamId` dùng làm cursor trong log; `eventId` có thể phục vụ idempotency/đối soát; `orderId` là thực thể nghiệp vụ. Không gộp ba khái niệm thành một nếu cần các cơ chế retry, replay và audit khác nhau.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Coi ID là một số mili giây đơn | Bỏ qua sequence, không biểu diễn được nhiều entry cùng ms | Lưu đủ hai thành phần `milliseconds-sequence` |
| So sánh ID bằng chuỗi thô | Sai thứ tự, ví dụ `9-0` so với `10-0` | Dùng kiểu ID của client hoặc so sánh hai phần số |
| Coi timestamp trong ID là thời điểm nghiệp vụ tuyệt đối | Báo cáo sai do retry, đồng hồ và ID thủ công | Lưu field `occurredAt` độc lập |
| Cố thêm ID nhỏ hơn/ bằng ID mới nhất | `XADD` báo lỗi | Để Redis tự cấp `*` hoặc bảo đảm ID tăng |
| Tưởng `0-0` là ID hợp lệ để ghi entry | `XADD` với ID này bị từ chối | Dùng `0-0` làm cursor lịch sử |
| Luôn dùng `$` cho mọi lần `XREAD` | Có thể bỏ qua entry phát sinh giữa các lần đọc | Dùng lastId sau lần đọc đầu |
| Nhầm `XRANGE` và `XREAD` về tính bao gồm cận | Lặp hoặc bỏ mất entry phân trang | `XRANGE` thường gồm cận, `XREAD` đọc ID lớn hơn cursor |
| Nhầm `>` của consumer group với XREAD cursor | Cú pháp/ý nghĩa không đúng | `>` chỉ có ngữ nghĩa đặc biệt trong `XREADGROUP` |
| Coi `XACK` là xóa entry log | Hiểu sai retention | `XACK` gỡ khỏi PEL; `XDEL`/`XTRIM` mới xóa lịch sử |
| Coi mỗi lần XADD là sự kiện nghiệp vụ duy nhất | Retry có thể tạo duplicate event | Dùng eventId/idempotency và xử lý lặp |
| Nghĩ XREAD tự bảo đảm exactly-once | Consumer có thể xử lý lại hoặc bỏ qua do checkpoint sai | Thiết kế checkpoint, ack và giao dịch nghiệp vụ |
| Trim log quá sớm | Consumer chậm không đọc lại được payload | Đặt retention theo backlog, retry và audit |
| Tin rằng Stream luôn bền sau restart/failover | Có thể mất entry theo cấu hình lưu bền/replication | Kiểm tra AOF/RDB, fsync, replication, failover |
| Dùng một Stream làm thứ tự duy nhất giữa mọi hệ thống | Không có tổng thứ tự xuyên nhiều Stream | Thiết kế sequencer/tọa độ nghiệp vụ khi cần |

## 15. Bài thực hành Redis CLI

Sử dụng Redis trong môi trường học tập. Mọi ví dụ chỉ thao tác trên key có prefix `demo:stream:lab:`, không đụng vào log production.

### Bài 1. Tạo Stream với ID tự sinh

```redis
DEL demo:stream:lab:auto
XADD demo:stream:lab:auto * type order_created orderId o101
XADD demo:stream:lab:auto * type order_paid orderId o101
XLEN demo:stream:lab:auto
XRANGE demo:stream:lab:auto - +
```

**Kỳ vọng:** có 2 entry; cả hai có ID khác nhau, ID sau lớn hơn ID trước. Không kiểm tra giá trị milliseconds cụ thể.

### Bài 2. ID thủ công cùng milliseconds

```redis
DEL demo:stream:lab:manual
XADD demo:stream:lab:manual 1000-0 type A
XADD demo:stream:lab:manual 1000-1 type B
XADD demo:stream:lab:manual 1001-0 type C
XRANGE demo:stream:lab:manual - +
```

**Kỳ vọng:** ba ID `1000-0`, `1000-1`, `1001-0` được giữ theo thứ tự tăng. Vì sao sequence phải tăng khi phần milliseconds không đổi?

### Bài 3. Từ chối ID không tăng

Trên key của Bài 2:

```redis
XADD demo:stream:lab:manual 1000-9 type invalid
```

**Kỳ vọng:** lỗi vì `1000-9` nhỏ hơn ID mới nhất `1001-0` dù sequence là 9. Hãy mô tả cách Redis so sánh ID.

### Bài 4. XRANGE bao gồm cận và phân trang

```redis
XRANGE demo:stream:lab:manual 1000-0 1001-0
XRANGE demo:stream:lab:manual - + COUNT 2
XRANGE demo:stream:lab:manual (1000-1 + COUNT 2
```

**Kỳ vọng:** lệnh đầu bao gồm ba ID từ `1000-0` tới `1001-0`; lệnh thứ hai cho hai ID đầu; lệnh cuối chỉ trả `1001-0` nếu chưa có entry mới. Vì sao dấu `(` tránh lặp entry khi phân trang?

### Bài 5. XREAD dùng cursor

```redis
XREAD COUNT 2 STREAMS demo:stream:lab:manual 0-0
XREAD COUNT 2 STREAMS demo:stream:lab:manual 1000-0
XREAD COUNT 2 STREAMS demo:stream:lab:manual 1000-1
```

**Kỳ vọng:** lần lượt nhận các entry có ID **lớn hơn** cursor được truyền; không lấy lại đúng cursor đó.

### Bài 6. XREAD từ hiện tại

Mở hai terminal Redis CLI trên môi trường học tập. Ở terminal A:

```redis
XREAD BLOCK 5000 STREAMS demo:stream:lab:auto $
```

Trong khoảng thời gian chờ, ở terminal B:

```redis
XADD demo:stream:lab:auto * type new_event orderId o102
```

**Kỳ vọng:** nếu sự kiện được thêm trước khi thời gian BLOCK hết, terminal A nhận entry mới. Nếu lệnh chờ hết hạn trước, A nhận nil; cần chạy lại với **cursor thích hợp** thay vì mặc định luôn dùng `$` trong một consumer cần bảo đảm không bỏ lỡ.

### Bài 7. Xóa entry và nhìn khoảng trống ID

```redis
XDEL demo:stream:lab:manual 1000-1
XRANGE demo:stream:lab:manual - +
XLEN demo:stream:lab:manual
```

**Kỳ vọng:** ID `1000-1` bị xóa, các ID còn lại không bị đánh số lại; `XLEN` giảm đi 1 nếu ID đó còn tồn tại khi xóa.

### Bài 8. Consumer group và ACK

```redis
DEL demo:stream:lab:group
XGROUP CREATE demo:stream:lab:group lab-group 0 MKSTREAM
XADD demo:stream:lab:group * type task_created taskId t100
XREADGROUP GROUP lab-group worker-a COUNT 1 STREAMS demo:stream:lab:group >
XPENDING demo:stream:lab:group lab-group
```

Ghi lại **ID thực tế** được trả về ở bước đọc, rồi thay vào câu lệnh:

```text
XACK demo:stream:lab:group lab-group <actual-entry-id>
```

**Kỳ vọng:** trước ACK, entry đã giao có thể nằm trong PEL; sau ACK, pending giảm, nhưng entry log vẫn còn cho các thao tác đọc lịch sử khi chưa bị trim/xóa. Placeholder `<actual-entry-id>` phải được thay bằng ID thực tế, không gửi nguyên dấu ngoặc nhọn vào CLI.

## 16. Tình huống thiết kế: nhật ký sự kiện đơn hàng

Một nền tảng thương mại điện tử cần phát các sự kiện:

- `order_created`: đơn hàng mới được tạo.
- `payment_authorized`: thanh toán được cấp phép.
- `order_cancelled`: đơn hàng bị hủy.

Đề xuất một Stream key theo domain:

```text
prod:shop:orders:events
```

Với mỗi entry, xác định schema tối thiểu:

| Field | Vai trò | Ví dụ |
| --- | --- | --- |
| `eventId` | ID nghiệp vụ duy nhất để hỗ trợ idempotency | `evt-4f91` |
| `type` | Loại sự kiện | `order_created` |
| `orderId` | Thực thể liên quan | `o401` |
| `occurredAt` | Thời điểm sự kiện tại nguồn | `2026-11-29T08:00:00+07:00` |
| `schemaVersion` | Version payload | `1` |
| `tenantId` | Định danh tenant nếu cần phân vùng dữ liệu | `tenant-7` |

Ví dụ ghi sự kiện:

```redis
XADD prod:shop:orders:events * eventId evt-4f91 type order_created orderId o401 schemaVersion 1
```

Để đọc lịch sử từ đầu (nếu lịch sử vẫn còn):

```redis
XREAD COUNT 100 STREAMS prod:shop:orders:events 0-0
```

Để một nhóm worker phân phối việc xử lý:

```redis
XGROUP CREATE prod:shop:orders:events order-workers 0
XREADGROUP GROUP order-workers worker-1 COUNT 10 STREAMS prod:shop:orders:events >
```

Trong trường hợp Stream đã tồn tại, `XGROUP CREATE` cần được chạy **một lần** cho mỗi group; chạy lại với cùng tên group có thể báo `BUSYGROUP`. Group được tạo tại offset `0` nếu cần xử lý backlog, hoặc `$` nếu chỉ muốn các sự kiện sau thời điểm tạo group.

### 16.1. Bốn câu hỏi bắt buộc của kiến trúc

1. **Nguồn sự thật nằm ở đâu?** Redis là log ngắn hạn hay là phần của hệ lưu trữ chính? Nếu database đơn hàng được cập nhật riêng, làm sao ngăn trạng thái DB có đơn hàng nhưng Stream chưa có event hoặc ngược lại? Cân nhắc transactional outbox nếu cần đồng bộ sự kiện với giao dịch database.
2. **Consumer có thể xử lý lại không?** Khi worker lỗi hoặc được giao lại pending, cùng một `eventId` có thể được xử lý nhiều lần. Thiết kế thao tác idempotent.
3. **Giữ lịch sử bao lâu?** Retention cần dài hơn cửa sổ retry, độ trễ của consumer chậm và yêu cầu điều tra sự cố; nếu cần audit dài hạn, lưu trữ phù hợp ngoài Redis.
4. **Sự kiện có thứ tự gì?** Stream ID cho thứ tự append trên một key, nhưng các sự kiện theo cùng `orderId` có thể đến từ nhiều dịch vụ/luồng. Khi cần chuyển trạng thái hợp lệ, phải kiểm tra version, trình tự nghiệp vụ và điều kiện cập nhật.

### 16.2. Đừng nhầm thứ tự log với đúng nghiệp vụ

Giả sử ứng dụng nhận `order_cancelled` trước `payment_authorized` do các hệ thống nguồn có độ trễ khác nhau. Redis vẫn append các entry theo thứ tự nhận được. Consumer không được mặc định sự kiện đến sau **luôn** có nghĩa trạng thái nghiệp vụ phải tiến đến một trạng thái hợp lệ. Cần có máy trạng thái (*state machine*) và quy tắc xử lý sự kiện trễ/lặp phù hợp.

## 17. Checklist trước khi dùng Redis Streams

1. **Phân biệt key và entry:** một key Stream chứa nhiều entry, mỗi entry có ID và payload field–value.
2. **Giữ nguyên Stream ID:** lưu ID dạng `milliseconds-sequence` do Redis trả về; không tự suy đoán.
3. **Đọc đúng thứ tự:** ID được so sánh theo hai phần số trong phạm vi **một Stream**, không theo chuỗi ký tự hoặc timestamp đơn giản.
4. **Chọn cursor đúng mục tiêu:** `0-0` cho lịch sử, ID đã đọc để tiếp tục, `$` chỉ khi muốn đợi sự kiện mới từ hiện tại.
5. **Phân biệt XRANGE/XREAD:** `XRANGE` mặc định gồm cận, `XREAD` trả ID lớn hơn cursor.
6. **Không nhầm ký hiệu:** `*` để tự cấp ID khi XADD; `>` là ký hiệu của XREADGROUP, không phải XREAD.
7. **Tách event time và log time:** ghi field thời gian nghiệp vụ khi cần; không dùng ID làm bằng chứng tuyệt đối về đồng hồ nguồn.
8. **Không giả định event là duy nhất:** retry có thể append trùng payload; dùng eventId/idempotency.
9. **Quản lý retention:** dùng XTRIM/XDEL theo chính sách, đồng thời kiểm tra độ trễ consumer, pending và nhu cầu replay.
10. **Chọn bảo đảm xử lý:** XREAD không có ACK; consumer group có PEL/XACK nhưng vẫn cần retry và idempotency.
11. **Xem xét persistence/failover:** RDB/AOF, replication và eviction quyết định khả năng giữ log khi sự cố; không mặc định bền vững tuyệt đối.
12. **Giới hạn dữ liệu và quyền:** đặt namespace rõ ràng, kiểm soát kích thước payload, bảo vệ quyền XADD/XDEL/XTRIM và tránh đưa thông tin nhạy cảm vào log thiếu kiểm soát.
13. **Quan sát vận hành:** đo `XLEN`, tuổi entry cũ nhất, tốc độ producer/consumer, PEL và độ trễ truy vấn.
14. **Xác định đơn vị ID khi tích hợp Java:** không coi milliseconds trong ID là seconds; nếu phải so sánh, dùng cấu trúc số hoặc kiểu ID của client.

**Kết luận:** Redis Streams cung cấp một **nhật ký sự kiện có thứ tự theo ID**, cho phép ghi nối thêm, đọc lịch sử và tiếp tục bằng cursor. Stream ID gồm **milliseconds** và **sequence**, tăng trong phạm vi từng Stream nhưng không thay thế thời điểm nghiệp vụ hay ID chống trùng. Hiểu đúng ID, cách đọc và giới hạn của retention/ACK là nền tảng để triển khai pipeline sự kiện Redis và các consumer Java có khả năng khôi phục.
