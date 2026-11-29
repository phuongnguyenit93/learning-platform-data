# Thứ tự, thông điệp trùng lặp và ngữ nghĩa giao nhận trong Redis Streams

> **Chương:** Streams  
> **Phạm vi:** Redis Open Source Streams, ID của bản ghi, cách đọc theo thứ tự, consumer group, Pending Entries List (PEL), xác nhận, giao lại, trùng lặp và thiết kế xử lý nghiệp vụ bằng Java. Bài thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên hệ với TTL, lưu bền, Redis Cluster và chẩn đoán hiệu năng.

Redis Streams là cấu trúc dữ liệu lưu các bản ghi có thứ tự trong một luồng sự kiện. Mỗi bản ghi có một **Stream ID** và các cặp field–value. Ứng dụng có thể ghi sự kiện bằng `XADD`, đọc bằng `XREAD`, phân phối công việc cho nhiều consumer bằng `XREADGROUP`, rồi xác nhận đã xử lý bằng `XACK`.

Điểm khó không nằm ở cú pháp lệnh mà ở **cam kết của toàn bộ quy trình**. Một bản ghi xuất hiện một lần trong Stream **không có nghĩa** nghiệp vụ bên ngoài chỉ thực thi một lần. Một Stream có ID tăng dần **không có nghĩa** mọi worker hoàn tất theo thứ tự đó. Một message đã được Redis giao cho consumer **không có nghĩa** consumer xử lý thành công. Nếu không hiểu các khoảng lỗi này, hệ thống có thể bỏ sót giao dịch, tính tiền hai lần, mất sự kiện vì trim quá sớm hoặc có Pending Entries List tăng mãi.

Sau bài học, bạn có thể:

- Giải thích thứ tự trong **một Stream** theo ID và vì sao đó không phải thứ tự toàn cục của nhiều Stream hay thời gian nghiệp vụ.
- Phân biệt `XREAD` với `XREADGROUP`, ID `0`, `$` và `>` trong các ngữ cảnh đúng.
- Mô tả vòng đời message từ `XADD` → phân phối → PEL → xử lý → `XACK`.
- Phân tích at-most-once, at-least-once và giới hạn của lời hứa exactly-once.
- Nhận biết nguồn trùng lặp từ producer, consumer retry, claim, failover và timeout.
- Thiết kế idempotency key, transaction nghiệp vụ, phục hồi pending và chính sách retention.
- Hiểu ảnh hưởng của parallel consumer tới thứ tự xử lý và cách giữ thứ tự theo aggregate.
- Tổ chức key, nhóm consumer, Redis Cluster, Java Jedis, giám sát và thực hành có kiểm chứng.

## 1. Mô hình căn bản của Redis Streams

Một Stream chứa nhiều entry, mỗi entry có ID và danh sách field–value:

```text
orders:events (Redis Stream)

1720000000000-0  → {event_id: "evt-1", order_id: "101", type: "created"}
1720000000005-0  → {event_id: "evt-2", order_id: "102", type: "created"}
1720000000010-0  → {event_id: "evt-3", order_id: "101", type: "paid"}

          ID tăng dần theo thứ tự append trong cùng Stream
```

Một ví dụ trên Redis test:

```redis
XADD lab:streams:011:orders * event_id evt-1 order_id 101 type created
XADD lab:streams:011:orders * event_id evt-2 order_id 102 type created
XADD lab:streams:011:orders * event_id evt-3 order_id 101 type paid
XRANGE lab:streams:011:orders - +
XLEN lab:streams:011:orders
```

Ký hiệu `*` yêu cầu Redis tự sinh ID cho entry mới. `XRANGE key - +` trả các entry từ đầu đến cuối Stream theo thứ tự ID tăng dần; `XLEN` trả số entry còn được giữ trong Stream tại thời điểm đọc.

**Phân biệt ba định danh:**

| Định danh | Ví dụ | Chức năng |
| --- | --- | --- |
| Redis key của Stream | `orders:events` | Chọn luồng lưu dữ liệu |
| Stream entry ID | `1720000000010-0` | Định vị và sắp thứ tự entry trong một Stream |
| Business event ID | `evt-3` | Định danh sự kiện logic để chống xử lý trùng qua retry/replay |

Không được dùng thay thế chúng tùy tiện. Một `event_id` có thể bị producer ghi hai lần và nhận **hai Stream ID khác nhau**. Ngược lại, một Stream ID chỉ định một entry trong một Stream nhưng không tự mang ý nghĩa “đã xử lý nghiệp vụ”.

### 1.1. Stream khác List và Pub/Sub như thế nào?

| Khía cạnh | Redis Streams | Redis List | Redis Pub/Sub |
| --- | --- | --- | --- |
| Lưu bản ghi trong key | Có, cho tới khi trim/xóa/hết hạn | Có, theo phần tử List | Không lưu lịch sử message thông thường |
| Định danh entry | Có Stream ID | Không có entry ID tích hợp | Không có Stream ID |
| Đọc lại lịch sử | `XRANGE`/`XREAD` | Do ứng dụng tự thiết kế | Subscriber offline thường không nhận lại message cũ |
| Chia việc cho consumer | Consumer group, PEL | Worker tự dùng List/BLMOVE/ACK | Broadcast cho subscriber đang kết nối |
| Xác nhận đã xử lý | `XACK` cho consumer group | Ứng dụng tự thiết kế | Không có ACK lịch sử kiểu Streams |
| Khôi phục message chưa ack | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` | Cần processing list/lease riêng | Không có pending backlog tương đương |

Streams thường phù hợp cho xử lý sự kiện và công việc **cần đọc lại, theo dõi pending và phục hồi**. Nhưng consumer group không loại bỏ nhu cầu idempotency và nguồn dữ liệu có thẩm quyền.

## 2. Stream ID và thứ tự: bảo đảm nằm ở đâu?

ID thông dụng có dạng:

```text
<milliseconds>-<sequence>
ví dụ 1720000000000-0
```

Phần đầu thường gắn với millisecond timestamp, phần sau là sequence để phân biệt entry có cùng phần timestamp. Redis bảo đảm ID các entry được **thêm mới theo thứ tự tăng trong cùng một Stream**. Khi dùng `XADD ... *`, server cấp ID phù hợp với tiến trình tăng đó.

Một entry có ID lớn hơn là entry **được append sau** entry ID nhỏ hơn trong Stream ấy. Điều này **không chứng minh** sự kiện nghiệp vụ xảy ra sau: có thể bản ghi được tạo trên hệ thống khác trước nhưng gửi qua mạng chậm hơn.

### 2.1. Thứ tự append khác thời điểm sự kiện

```text
Nguồn thanh toán:
  event A xảy ra lúc 10:00:01
  event B xảy ra lúc 10:00:02

Mạng gửi:
  B đến Redis lúc 10:00:03  → Stream ID thấp hơn
  A đến Redis lúc 10:00:05  → Stream ID cao hơn
```

Redis chỉ phản ánh **thứ tự nhận/append vào luồng**. Nếu trạng thái nghiệp vụ yêu cầu “B mới hơn A”, phải dùng `event_time`, sequence/version từ nguồn tin cậy và quy tắc xử lý event đến sai thứ tự.

Một cách đặt field:

```redis
XADD lab:streams:011:orders * event_id evt-4 order_id 101 version 4 event_time 2026-11-29T08:00:00Z type shipped
```

Các field `version` và `event_time` là **metadata do ứng dụng quản lý**; Redis không tự kiểm chứng tính chính xác của chúng.

### 2.2. ID tăng dần không phải timestamp đáng tin cậy tuyệt đối

Redis cho phép producer cung cấp ID tường minh trong một số trường hợp, với điều kiện phù hợp quy tắc ID tăng dần; nếu ID mới không lớn hơn ID cuối đã ghi, `XADD` có thể từ chối. Khi dùng ID tự sinh, không nên dùng giá trị millisecond trong ID làm cơ sở duy nhất cho kiểm toán thời gian sự kiện, đồng hồ thiết bị hoặc thứ tự toàn cục giữa datacenter.

**Không có thứ tự tổng thể giữa hai Stream riêng**:

```text
orders:tenant42
orders:tenant43
```

Dù hai entry có phần millisecond giống nhau, Redis không đưa ra một cơ chế sắp xếp nghiệp vụ toàn cục giữa hai luồng độc lập.

### 2.3. XRANGE, XREVRANGE và XREAD

```redis
XRANGE lab:streams:011:orders - + COUNT 3
XREVRANGE lab:streams:011:orders + - COUNT 3
XREAD COUNT 3 STREAMS lab:streams:011:orders 0-0
```

- `XRANGE` quét theo thứ tự ID **tăng dần**.
- `XREVRANGE` quét theo thứ tự ID **giảm dần**.
- `XREAD ... 0-0` đọc những entry có ID **lớn hơn** `0-0`, từ đầu luồng nếu còn giữ.
- `XREAD` không tự tạo PEL hay yêu cầu `XACK`; client phải tự lưu checkpoint nếu muốn phục hồi tiến độ đọc.

Nếu consumer `XREAD` chỉ xử lý và lưu offset trong RAM, sau restart có thể không biết đã đọc đến đâu. Việc checkpoint trước hoặc sau side effect cũng tạo bài toán mất/đúp tương tự như consumer group.

## 3. XREAD và XREADGROUP có ý nghĩa khác nhau

`XREAD` thích hợp khi ứng dụng tự quản lý tiến độ đọc hoặc nhiều reader độc lập muốn đọc một Stream. `XREADGROUP` dành cho consumer group: các consumer trong cùng nhóm được phân chia việc nhận các entry mới và Redis theo dõi những entry đã giao nhưng chưa xác nhận trong **Pending Entries List (PEL)**.

| Câu hỏi | `XREAD` | `XREADGROUP` |
| --- | --- | --- |
| Cần consumer group? | Không | Có |
| Redis theo dõi pending per group? | Không | Có khi không dùng `NOACK` |
| Hỗ trợ `XACK`? | Không có PEL nhóm từ cách đọc này | Có |
| Người đọc lưu offset? | Ứng dụng tự chọn ID/checkpoint | Redis giữ trạng thái last-delivered và PEL của group |
| Thêm một reader mới | Có thể tự đọc cùng dữ liệu với reader khác | Consumer cùng group thường nhận các entry mới được phân phối |
| Hồi phục message của consumer lỗi | Ứng dụng tự xây logic | `XPENDING`, `XCLAIM`, `XAUTOCLAIM` |

Một consumer group **không** phải một bản sao riêng của Stream. Nhiều group cùng tham chiếu **cùng dữ liệu entry**, nhưng có **tiến độ giao và PEL riêng**. Một entry có thể được giao tới một consumer trong group A và một consumer khác trong group B, vì đó là hai subscription logic khác nhau.

### 3.1. Tạo group: `0` hay `$`?

Trên Redis test:

```redis
XGROUP CREATE lab:streams:011:queue workers 0 MKSTREAM
```

- `0` (hoặc `0-0`) có nghĩa group bắt đầu trước các entry đang có, nên có thể đọc lại backlog còn trong Stream.
- `$` thường chọn **chỉ entry thêm sau thời điểm tạo group**; các entry đã tồn tại được coi như đã qua mốc bắt đầu của group.
- `MKSTREAM` tạo Stream rỗng nếu key chưa có.

Nếu chạy lệnh tạo cùng group hai lần, Redis có thể trả `BUSYGROUP`; đây là tín hiệu group đã tồn tại, không phải lý do để xóa group rồi tạo lại trên production.

**Chọn mốc khởi đầu là quyết định có ảnh hưởng dữ liệu.** Với sự kiện tài chính cần xử lý từ đầu, tạo group tại `$` có thể bỏ qua backlog cũ mà service mong đợi xử lý.

## 4. Nhận entry mới bằng XREADGROUP

Cú pháp tiêu biểu:

```redis
XREADGROUP GROUP group consumer
  [COUNT count] [BLOCK milliseconds] [NOACK]
  STREAMS key >
```

Trong Redis CLI, viết trên một dòng:

```redis
XREADGROUP GROUP workers worker-a COUNT 2 BLOCK 5000 STREAMS lab:streams:011:queue >
```

Ý nghĩa các thành phần:

- `workers`: tên consumer group đã được tạo.
- `worker-a`: tên consumer trong group; dùng định danh ổn định theo vòng đời instance nếu muốn theo dõi ownership.
- `COUNT 2`: yêu cầu tối đa hai entry trong lần đọc, không phải số entry chắc chắn trả.
- `BLOCK 5000`: chờ tối đa khoảng 5000 ms nếu không có entry mới phù hợp.
- `STREAMS key >`: yêu cầu những entry **chưa từng được giao cho bất kỳ consumer nào trong group này**.

`>` là ký hiệu có ngữ nghĩa **đặc biệt khi dùng `XREADGROUP`**. Không xem nó như một Stream ID thông thường và không dùng để “đọc lại mọi entry”.

### 4.1. Nhóm nhiều consumer phân chia entry mới

Giả sử có bốn entry mới trong queue:

```text
e1, e2, e3, e4
```

Hai consumer gọi `XREADGROUP GROUP workers worker-a ... >` và `worker-b ... >`. Redis có thể giao e1/e3 cho A, e2/e4 cho B tùy thứ tự yêu cầu, `COUNT` và thời điểm lệnh. Không được **cam kết** mỗi worker luôn nhận ID chẵn hoặc lẻ.

Trong một lần đáp ứng, các entry nhận được theo trật tự ID của Stream. Nhưng các worker chạy song song nên **thời điểm hoàn thành side effect không nhất thiết theo ID**. Nếu e1 xử lý 10 giây còn e2 xử lý 100 ms, e2 có thể được xác nhận trước e1.

### 4.2. `NOACK` làm thay đổi cam kết giao nhận

`XREADGROUP ... NOACK ... >` không đưa entry được giao vào PEL để chờ `XACK`. Điều này giảm chi phí tracking nhưng từ bỏ cơ chế phục hồi thông qua pending của group cho các entry đó.

Đừng thêm `NOACK` chỉ để tăng throughput trong workload cần retry đáng tin cậy. Nó phù hợp hơn khi ứng dụng chấp nhận bỏ lỡ entry trong một số lỗi và không cần Redis giữ trạng thái pending để giao lại.

### 4.3. BLOCK là thời gian đợi message, không phải timeout nghiệp vụ

`BLOCK 5000` có đơn vị **milliseconds**, khác một số lệnh blocking List nhận timeout bằng giây. `BLOCK 0` có thể chờ vô hạn; connection đồng bộ bị giữ trong khi chờ.

Với Java Jedis, command/socket timeout phải **phù hợp với thời gian BLOCK**. Nếu Redis được yêu cầu chờ 5 giây nhưng client timeout sau 1 giây, worker có thể báo lỗi dù Redis chỉ đang chờ hợp lệ.

## 5. Pending Entries List: message đã giao nhưng chưa ACK

Khi một consumer trong group nhận entry mới bằng `XREADGROUP` (không có `NOACK`), Redis lưu trạng thái pending của entry đó trong **PEL** của group. Một entry pending có thông tin như ID, consumer đang sở hữu, thời gian idle và số lần giao.

```text
Stream:         e1  e2  e3  e4
Group workers:
  worker-a     pending: e1, e3
  worker-b     pending: e2
  chưa giao    e4
```

PEL giúp trả lời “message nào đã giao nhưng chưa được xác nhận?”, không phải “message nào chắc chắn đang được xử lý” hay “message nào chắc chắn xử lý thất bại”.

### 5.1. XPENDING kiểm tra backlog chờ xác nhận

```redis
XPENDING lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers - + 10
```

Dạng ngắn thường trả tổng số pending, min/max ID và thống kê theo consumer. Dạng chi tiết liệt kê những entry pending trong khoảng ID, cùng consumer, idle time và số lần giao.

Số pending lớn có thể có nhiều nguyên nhân:

- Worker nhận nhiều entry và đang xử lý dài.
- Worker crash sau khi nhận nhưng trước `XACK`.
- Downstream lỗi khiến worker không thể hoàn thành.
- Worker có lỗi logic quên ACK dù đã hoàn tất.
- Retention/trimming gây trạng thái tham chiếu pending không còn payload.
- Số worker quá ít hoặc xử lý chậm hơn tốc độ producer.

Chỉ quan sát `XPENDING` chưa đủ; cần cả **tuổi pending**, số lần retry, throughput xử lý và lỗi nghiệp vụ.

### 5.2. XACK chỉ là xác nhận ở phạm vi consumer group

Khi đã xử lý thành công:

```redis
XACK lab:streams:011:queue workers 1720000000000-0
```

ID ở trên **chỉ là ví dụ**. Trong bài thực hành thực tế phải dùng Stream ID do `XADD` hoặc `XREADGROUP` của chính instance trả về.

`XACK` xóa tham chiếu pending của ID thuộc **group đó**, trả số entry được ACK. Nó **không xóa bản ghi khỏi Stream**, không xác nhận cho group khác và không thay thế commit của database bên ngoài.

Một `XACK` trả `0` có thể nghĩa là ID không pending trong group tại thời điểm đó (đã ACK, chưa giao, group/key sai hoặc trạng thái đã thay đổi). Không coi `0` luôn là lỗi mạng; cần đánh giá theo trạng thái và chính sách nghiệp vụ.

### 5.3. Thứ tự ACK không nhất thiết giống thứ tự Stream

```text
Stream:              e1 < e2 < e3
worker-a nhận e1, xử lý lâu
worker-b nhận e2, xử lý nhanh → XACK e2
worker-a hoàn tất e1 sau → XACK e1
```

Redis vẫn lưu ID có thứ tự, nhưng **ACK và side effect đã diễn ra không theo thứ tự e1, e2**. Nếu nghiệp vụ cần một đơn hàng luôn chuyển trạng thái tuần tự, phải thiết kế thêm thứ tự theo `order_id` và version, hoặc tuyến xử lý một luồng cho mỗi aggregate phù hợp.

## 6. Đọc lại pending của chính consumer

Một consumer dùng `XREADGROUP ... >` để lấy entry chưa từng được giao trong group. Nó **không tự động nhận lại các entry pending cũ của chính consumer đó** sau restart.

Để đọc lịch sử pending của một consumer, có thể dùng một ID như `0`:

```redis
XREADGROUP GROUP workers worker-a COUNT 10 STREAMS lab:streams:011:queue 0
```

Trong ngữ cảnh `XREADGROUP`, ID `0` ở đây là cách đọc các entry **đang pending thuộc consumer đó** có ID lớn hơn mốc chỉ định, khác `>` là đọc entry chưa giao của group.

Mẫu phục hồi đơn giản:

1. Khi worker khởi động lại với **cùng consumer name**, đọc pending của chính mình từ ID `0` theo từng lô.
2. Xử lý/reconcile những entry này và `XACK` sau khi side effect được bảo đảm.
3. Sau đó chuyển sang đọc `>` để nhận entry mới.
4. Nếu worker cũ mất vĩnh viễn hoặc cần đổi ownership, dùng `XCLAIM`/`XAUTOCLAIM` thay vì mong một consumer name mới tự nhìn thấy pending của worker cũ.

**Không đặt `BLOCK` rồi đợi Redis treo khi đang đọc pending theo ID cũ.** Khi ID khác `>`, việc đọc lịch sử pending không có ngữ nghĩa blocking chờ entry mới như ở chế độ `>`.

## 7. Khi nào thông điệp bị giao nhiều lần?

Các nguồn trùng lặp thường gặp:

| Nguồn | Trình tự | Loại trùng |
| --- | --- | --- |
| Producer timeout sau `XADD` | Redis đã append nhưng producer không nhận ID, producer gửi lại | Hai entry khác Stream ID nhưng cùng sự kiện logic |
| Consumer crash trước `XACK` | Side effect có thể đã hoàn tất, PEL vẫn giữ entry | Cùng Stream ID có thể được giao lại |
| Consumer được claim | Worker mới nhận pending của worker cũ | Cùng Stream ID đổi owner |
| ACK bị timeout | Redis có thể đã ACK hoặc chưa, client không biết chắc | Trạng thái xác nhận không chắc từ góc nhìn client |
| Retrying bên ngoài | HTTP/Kafka gọi producer nhiều lần cho một request | Nhiều entry logic trùng |
| Replay có chủ đích | Đọc lại lịch sử hoặc tạo group khác | Một business event có thể được xử lý lại |

Do đó phải phân biệt:

- **Duplicate entry:** nhiều bản ghi Stream khác ID nhưng cùng `event_id`.
- **Duplicate delivery:** cùng Stream ID được phân phối lại trong một group sau khi chưa ACK.
- **Duplicate side effect:** nghiệp vụ bên ngoài thực thi hai lần — điều cần tránh ở billing, chuyển tiền, trừ kho, gửi email.

Một hệ thống có thể có duplicate delivery nhưng vẫn ngăn duplicate side effect bằng idempotency. Đó là mục tiêu thiết kế thực tế trong nhiều workload.

### 7.1. Producer `XADD *` không chống gửi trùng

Giả sử:

```redis
XADD lab:streams:011:ingest * event_id evt-100 type paid order_id 77
XADD lab:streams:011:ingest * event_id evt-100 type paid order_id 77
```

Hai lần gọi thành công sinh **hai Stream ID khác nhau**, mặc dù `event_id` như nhau. Redis không coi field `event_id` là unique key và không ngăn chặn payload trùng.

Đừng mặc định dùng Stream ID được sinh tự động làm idempotency key nghiệp vụ nếu producer có thể tạo hai Stream ID cho cùng một sự kiện. Dùng ID ổn định tại nguồn, ví dụ `payment_event_id`, `order_version` hoặc một request ID có thời hạn và phạm vi phù hợp.

### 7.2. ID tường minh không phải thay thế tổng quát cho dedup

`XADD key some-id ...` có thể cho phép tự chỉ định Stream ID nhưng phải tuân thủ quy tắc thứ tự tăng. Nếu producer retry một ID đã ghi, Redis có thể báo lỗi vì ID không lớn hơn ID cuối; nếu nhiều producer độc lập gửi ID không tăng, các sự kiện hợp lệ cũng có thể bị từ chối.

Vì vậy không nên dùng một `event_id` bất kỳ để tạo Stream ID và tuyên bố đó là cơ chế chống trùng cho hệ thống nhiều producer. Phần lớn bài toán cần **business ID riêng và điều kiện/idempotency theo nguồn dữ liệu nghiệp vụ**.

## 8. At-most-once, at-least-once và exactly-once

Đây là ba thuật ngữ mô tả **bảo đảm của một quy trình**, không phải ba thuộc tính tự động của mỗi lệnh.

| Ngữ nghĩa | Mục tiêu | Trade-off và ví dụ |
| --- | --- | --- |
| **At-most-once** | Một message không bị xử lý lặp trong mô hình đã chọn | Có thể mất xử lý khi lỗi trước khi hoàn tất |
| **At-least-once** | Với cơ chế retry và dữ liệu còn tồn tại, cố gắng xử lý tới khi thành công | Có thể giao lại và side effect có thể lặp nếu không idempotent |
| **Exactly-once effect** | Mỗi business event có tác dụng nghiệp vụ đúng một lần | Đòi hỏi cơ chế giao dịch/idempotency theo phạm vi, không tự đến từ Streams |

### 8.1. Ack trước khi xử lý: rủi ro at-most-once

```text
Nhận entry e1
XACK e1 thành công
Ứng dụng crash
Chưa ghi nghiệp vụ cho e1
```

Redis đã xóa e1 khỏi PEL của group; recovery pending bình thường không biết e1 cần xử lý. Nếu không có cơ chế khác, message bị **mất tác dụng nghiệp vụ**.

Một số hệ thống thống kê hoặc thông báo không quan trọng có thể chấp nhận cách này. Nhưng không được dùng cho công việc cần độ tin cậy cao mà thiếu chứng cứ xử lý thành công.

### 8.2. Ack sau khi xử lý: nền tảng at-least-once

```text
Nhận entry e1
Ghi nghiệp vụ thành công vào DB
Ứng dụng crash trước khi XACK
Recovery claim e1 và chạy lại
```

Cách ACK sau xử lý giảm nguy cơ bỏ sót nhưng mở ra rủi ro **thực hiện hai lần**. Với giao dịch tiền, nếu lần thứ hai cộng tiền lần nữa thì hệ thống sai dù Redis hoạt động đúng.

Để tiến tới at-least-once đáng tin cậy cần:
- Giữ entry đủ lâu, không trim khi còn cần retry.
- Phát hiện pending quá hạn, claim/retry có kiểm soát.
- Đánh dấu xử lý xong bằng `XACK` **sau** khi side effect an toàn.
- Giới hạn retry/backoff và dead-letter cho lỗi không thể xử lý.
- Chịu được worker mất kết nối/failover và có chính sách persistence/backup.
- Thiết kế **idempotency** để retry không làm thay đổi kết quả nghiệp vụ nhiều lần.

Không phải cứ dùng `XREADGROUP` là tự động có at-least-once. Nếu ứng dụng không bao giờ chạy recovery, pending ở consumer đã chết có thể nằm đó mãi.

### 8.3. Exactly-once delivery khác exactly-once business effect

Một câu “Redis Streams hỗ trợ exactly-once” dễ gây hiểu sai. Redis giữ PEL và lệnh ACK, nhưng không tự làm transaction cùng PostgreSQL, Kafka, thanh toán bên thứ ba hoặc email provider. Không thể suy ra từ `XACK` rằng một hành động ngoại vi đã thực hiện đúng một lần.

Một cách diễn đạt an toàn hơn:

> Streams có thể hỗ trợ **at-least-once processing** khi ứng dụng có cơ chế giao lại; **exactly-once business effect** phải được thiết kế bằng idempotency, conditional update hoặc transaction tại nơi hiệu ứng nghiệp vụ được lưu.

## 9. Thiết kế idempotency tại nguồn nghiệp vụ

Một message có thể mang:

```text
event_id = "evt-payment-981"
order_id = "981"
type = "payment_confirmed"
version = "7"
```

Giả sử consumer cập nhật một database PostgreSQL. Một hướng phổ biến là tạo bảng ghi nhận các event đã áp dụng có **ràng buộc unique**:

```sql
CREATE TABLE processed_events (
    consumer_scope TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_scope, event_id)
);
```

Khi xử lý message:

1. Mở transaction database.
2. Cố gắng thêm cặp `(consumer_scope, event_id)` vào bảng `processed_events`.
3. Nếu **đã tồn tại**, không áp lại hiệu ứng nghiệp vụ.
4. Nếu **được thêm mới**, thực hiện thay đổi nghiệp vụ trong **cùng transaction**.
5. Commit thành công.
6. Sau đó mới gọi `XACK` trên Redis.

SQL minh họa cho bước ghi dấu:

```sql
INSERT INTO processed_events (consumer_scope, event_id)
VALUES ('billing-v1', 'evt-payment-981')
ON CONFLICT DO NOTHING
RETURNING event_id;
```

Trong code thật, chỉ thực hiện side effect trong DB khi câu lệnh trả một row, và cả insert + side effect phải thuộc **cùng transaction**. Nếu rollback, cả dấu dedup và thay đổi nghiệp vụ cùng bị hủy.

### 9.1. Bảng trạng thái khi crash

| Thời điểm lỗi | Redis PEL | Database | Hành vi an toàn khi retry |
| --- | --- | --- | --- |
| Trước transaction | Vẫn pending | Chưa thay đổi | Xử lý lần đầu |
| Trong transaction, chưa commit | Vẫn pending | Rollback | Thử lại |
| Sau commit, trước `XACK` | Vẫn pending | Event ID đã ghi nhận | Bỏ qua side effect, ACK |
| Sau `XACK` | Không còn pending trong group | Event đã xử lý | Không cần retry message này theo PEL |
| Producer ghi trùng business event thành hai Stream ID | Hai entry có thể được giao | Unique key bảo vệ event ID | Một entry làm việc, entry sau bị dedup rồi ACK |

Cách này tạo **hiệu ứng đúng một lần trong phạm vi database transaction đã bảo vệ**, không bao trùm mọi dịch vụ bên ngoài một cách thần kỳ.

### 9.2. Khi side effect là HTTP/email/thanh toán ngoài DB

Không thể mặc định transaction SQL bao phủ một yêu cầu HTTP bên ngoài. Cần xem:
- Dịch vụ đích có hỗ trợ **idempotency key** hay không.
- Có thể lưu trạng thái outbound job trong DB rồi worker gửi theo outbox không.
- Trường hợp HTTP trả timeout nhưng remote đã xử lý thì API kiểm tra trạng thái/khôi phục ra sao.
- Khi xử lý thất bại vĩnh viễn, message đi đâu và ai can thiệp.
- Idempotency record tồn tại bao lâu so với khả năng message bị redelivery.

Với hệ thống thanh toán, **không** làm thao tác “gọi charge lần nữa” chỉ vì Redis chưa nhận `XACK`.

## 10. XCLAIM và XAUTOCLAIM: giao lại pending của consumer lỗi

Một consumer có thể nhận entry rồi biến mất. Redis không tự biết nghiệp vụ đã thành công hay chưa; PEL còn entry đó. Consumer khác có thể **claim** các entry đủ điều kiện idle để tiếp tục xử lý.

### 10.1. XCLAIM cho các ID đã biết

```redis
XCLAIM lab:streams:011:queue workers worker-b 60000 1720000000000-0
```

Trong đó:

- `workers` là group.
- `worker-b` là consumer nhận ownership mới.
- `60000` là ngưỡng **min-idle-time, tính bằng milliseconds**.
- ID cuối là entry đang pending muốn claim.

Chỉ khi entry phù hợp điều kiện, ownership PEL mới được chuyển theo quy tắc lệnh. Kết quả lệnh không phải dấu xác nhận nghiệp vụ. Với ID không tồn tại hoặc không đáp ứng idle threshold, kết quả có thể rỗng/không được chuyển.

`XCLAIM` phù hợp khi ứng dụng đã biết ID nào cần thu hồi, ví dụ lấy từ `XPENDING`. Nhưng nếu pending rất lớn, tự duyệt/cân nhắc từng ID có thể phức tạp.

### 10.2. XAUTOCLAIM tự duyệt và claim các entry đủ idle

Redis 6.2 bổ sung `XAUTOCLAIM`:

```redis
XAUTOCLAIM lab:streams:011:queue workers worker-b 60000 0-0 COUNT 10
```

Lệnh bắt đầu quét PEL từ `0-0`, cố gắng chuyển những entry có idle time **ít nhất 60000 ms** sang `worker-b`, tối đa số lượng theo `COUNT`. Kết quả có **cursor để tiếp tục**, danh sách entry được claim và trên các bản Redis mới hơn có thể thêm danh sách ID pending bị dọn vì payload đã mất. Cấu trúc phản hồi có khác biệt theo phiên bản, nên phải đọc đúng tài liệu và kết quả của client đang dùng.

Điểm quan trọng:

- `XAUTOCLAIM` **không phải lệnh blocking chờ message**; consumer cần lập lịch gọi và backoff phù hợp.
- Quét PEL không có nghĩa mọi entry đủ điều kiện sẽ được claim trong **một** lần gọi, đặc biệt với PEL lớn.
- Dùng cursor được trả để tiếp tục quét; sau khi quay về `0-0`, có thể bắt đầu một vòng khác sau khoảng chờ.
- Claim làm thay đổi ownership và thời gian idle; nếu worker cũ vẫn đang xử lý, **hai worker có thể gây side effect trùng**.
- Ngưỡng idle phải tính theo thời gian xử lý thật, không đặt quá thấp chỉ để pending giảm nhanh.

### 10.3. Thời gian idle không chứng minh worker đã chết

`XPENDING` cho biết khoảng thời gian từ lần giao gần nhất, không đo heartbeat nghiệp vụ tự động cho mỗi job. Một job xử lý hợp lệ mất 5 phút có thể bị claim sau 1 phút nếu recovery đặt threshold sai. Worker gốc sau đó hoàn tất, worker mới cũng hoàn tất → **xử lý lặp**.

Cần thiết kế:
- Ngưỡng idle lớn hơn thời gian xử lý bình thường hoặc lease có heartbeat.
- Số lần thử và backoff tăng dần.
- Ownership/lease có version hoặc fencing token nếu downstream hỗ trợ.
- Idempotency tại nơi lưu side effect.
- Cơ chế tách công việc chậm hợp lệ khỏi job chết thật.

`XAUTOCLAIM` giúp vận hành recovery, **không thay thế** concurrency control và idempotency.

## 11. Thứ tự khi có nhiều consumer, claim và retry

Trong một Stream, Redis lưu entry theo ID tăng. Nhưng:

```text
Stream:    e1 ---- e2 ---- e3 ---- e4
               (ID tăng)

worker-a: nhận e1 → xử lý 10 s → ACK e1
worker-b: nhận e2 → xử lý 0.1 s → ACK e2
worker-c: nhận e3 → crash → e3 pending
worker-b: nhận e4 → xử lý 0.2 s → ACK e4
recovery:  claim e3 sau 60 s → ACK e3
```

**Thứ tự hoàn tất** là e2, e4, e1, e3, không phải e1, e2, e3, e4. Với dữ liệu độc lập (mỗi message là một email gửi khác người nhận), điều này có thể chấp nhận. Với chuỗi `order_created → payment_authorized → order_shipped` của cùng một đơn hàng, xử lý sai thứ tự có thể làm vi phạm trạng thái.

### 11.1. Cách giữ thứ tự theo aggregate

Một số lựa chọn:

1. **Một consumer tuần tự cho một luồng**: đơn giản, nhưng giảm khả năng song song; phải xử lý trường hợp crash/restart.
2. **Partition theo aggregate ID**: các sự kiện của cùng `order_id` đi vào một partition/Stream ổn định, mỗi partition có người xử lý tuần tự.
3. **Version/sequence tại database**: chỉ áp dụng event nếu version tiếp theo đúng kỳ vọng; các event đến sớm có thể được giữ lại/chờ hoặc retry có kiểm soát.
4. **Actor/mailbox per entity**: bảo đảm một thời điểm có tối đa một worker thay đổi trạng thái của một aggregate trong phạm vi hệ thống quản lý.
5. **Idempotent state machine**: từ chối các chuyển trạng thái không hợp lệ, không chỉ tin thứ tự nhận message.

Khi partition, phải tính đến **hot aggregate**, số Stream key, memory/consumer group overhead và cách xử lý thay đổi số partition. Không dùng số lượng Stream vô hạn per entity nếu không có vòng đời/retention.

### 11.2. Bảo đảm tại tầng nào?

| Tầng | Thứ tự có thể có | Không tự đảm bảo |
| --- | --- | --- |
| Redis Stream key | ID tăng theo append | Trật tự event time từ nhiều hệ thống |
| Một lệnh `XRANGE` | Kết quả theo ID trong phạm vi | Ảnh chụp nhất quán với DB ngoài Redis |
| Consumer group | Giao entry mới và PEL theo group | Hoàn tất song song đúng thứ tự ID |
| Nhiều Stream trong Cluster | Mỗi Stream có thứ tự riêng | Thứ tự toàn cục xuyên node |
| Transaction database theo entity version | Có thể bảo vệ chuỗi state transition | Đảm bảo side effect ở provider ngoài DB nếu không idempotent |

**Hãy viết rõ hợp đồng nghiệp vụ:** “các event của một `order_id` phải được áp dụng theo version” chính xác hơn “hệ thống dùng Streams nên có thứ tự”.

## 12. Chọn mốc replay, nhiều group và fan-out

### 12.1. Replay để dựng lại read model

Một service có thể đọc lại Stream từ ID cũ để dựng lại read model:

```redis
XRANGE lab:streams:011:orders - + COUNT 100
```

Hoặc tạo một consumer group mới ở `0` cho mục đích xử lý backlog từ đầu:

```redis
XGROUP CREATE lab:streams:011:orders rebuild-v1 0
```

Chỉ làm vậy khi hiểu giới hạn retention: entry đã bị trim/xóa **không còn payload** để replay, dù consumer group mới bắt đầu ở `0`.

### 12.2. Mỗi consumer group có vị trí giao riêng

```text
Stream orders:events
 ├── group billing  → consumer billing-1, billing-2
 ├── group audit    → consumer audit-1
 └── group search   → consumer indexer-1, indexer-2
```

Một entry có thể được nhận và ACK độc lập bởi mỗi group. Điều này hỗ trợ fan-out theo trách nhiệm (billing, audit, index), nhưng yêu cầu kiểm soát retention phù hợp với **group chậm nhất cần giữ payload**.

Nếu xóa entry quá sớm, một group chậm có thể không bao giờ đọc được nó.

### 12.3. Không dùng group như cơ chế kiểm soát truy cập

Consumer group theo dõi tiến độ; nó không phải hệ thống authorization. Các dịch vụ cần Redis ACL, network/TLS, phân tách tenant và quản trị key phù hợp. Một client có quyền đọc toàn Stream vẫn có thể thấy thông tin nhạy cảm trong field nếu không có ràng buộc đúng.

## 13. Retention và trimming có thể phá vỡ khả năng giao lại

Redis Stream có thể được giới hạn số entry:

```redis
XADD lab:streams:011:rolling MAXLEN ~ 10000 * event_id evt-1001 type ping
XTRIM lab:streams:011:rolling MAXLEN ~ 10000
```

`MAXLEN ~` là chính sách cắt giảm **xấp xỉ**, giúp tối ưu chi phí trim nhưng không bảo đảm độ dài chính xác bằng 10.000 ngay tại mọi thời điểm. `XLEN` phản ánh số entry hiện còn được giữ.

Các yếu tố cần phân biệt:

- **ACK:** xác nhận xử lý trong consumer group, giảm PEL của group.
- **Trim:** loại payload/entry khỏi Stream để quản lý retention.
- **Delete:** xóa một hoặc nhiều entry cụ thể.
- **Expire key:** hết hạn **toàn Stream key**, mọi entry và trạng thái gắn với key có thể mất theo.

**ACK không tự xóa entry khỏi Stream**. Ngược lại, **trim/delete không đồng nghĩa mọi group đã ACK**. Tùy phiên bản Redis và tùy chọn giữ/thay đổi tham chiếu PEL, việc xóa payload khi entry còn pending có thể để lại trạng thái pending nhưng không còn dữ liệu để phục hồi. Redis 8.2+ có các tùy chọn quản lý tham chiếu nâng cao; khi dùng chúng phải đối chiếu chính xác ngữ nghĩa từng lệnh của phiên bản triển khai.

### 13.1. Retention phải lớn hơn cửa sổ retry/replay cần thiết

Ví dụ:
- Worker đôi khi chạy lâu 30 phút.
- Hệ thống có thể gián đoạn 4 giờ.
- Audit group cần bắt lại event trong 2 ngày.
- Producer phát 50.000 event/giờ.

Một giới hạn `MAXLEN 1000` chắc chắn không phù hợp nếu cần giữ lịch sử 2 ngày. Cần xác định retention dựa trên **thời gian, tốc độ ghi, số group, độ trễ cao nhất và mục tiêu replay**, không dựa vào con số tròn đẹp.

### 13.2. MINID và time-based retention

`XTRIM ... MINID ...` cho phép cắt entry theo ID, có thể hữu ích khi ID tự sinh tương ứng gần với thời gian append. Nhưng **ID không phải thời gian nghiệp vụ**; source event đến trễ vẫn nhận ID mới. Nếu cần retention theo business event time chính xác, phải tính thêm metadata và chính sách dữ liệu ngoài mô hình đơn giản này.

### 13.3. Không xóa cả Stream chỉ để reset consumer lỗi

`DEL stream-key` hoặc `UNLINK stream-key` xóa **toàn bộ luồng**, không chỉ trạng thái một consumer. Với production, không “dọn PEL” bằng xóa key khi còn nhóm khác hoặc còn backlog cần xử lý. Khi cần sửa nhóm/consumer, dùng các lệnh quản trị group đúng phạm vi và hiểu hậu quả trước.

## 14. Độ bền: ACK thành công chưa có nghĩa đã ghi an toàn lên mọi nơi

Redis có persistence bằng RDB/AOF và replication theo cơ chế cấu hình. Tình huống có thể xảy ra:

```text
Producer XADD → Redis trả ID
Primary chưa kịp ghi/đồng bộ/replicate theo cấu hình yêu cầu
Primary gặp sự cố
Entry có thể không còn trong trạng thái sau failover/restart
```

Tương tự, một `XACK` cũng là thay đổi trạng thái group cần được xem xét trong persistence. Không kết luận “đã có Redis Stream ID” đồng nghĩa dữ liệu đã tồn tại bền vững trên nhiều bản sao.

Những câu hỏi cần quyết định:
- `appendonly` có bật không? Chính sách fsync là gì?
- Có replica không, độ trễ replication và cơ chế failover thế nào?
- Dữ liệu chưa được xác nhận tới bản sao/bộ lưu trữ có thể mất bao nhiêu?
- Có cần lưu event gốc vào database/outbox bền vững trước khi publish?
- Cần backup, phục hồi thảm họa và kiểm tra replay như thế nào?

Lệnh như `WAIT` hoặc cơ chế durability khác của Redis có thể giúp tăng mức chắc chắn theo điều kiện và phiên bản, nhưng không nên mô tả chúng như một transaction phân tán tuyệt đối hoặc cam kết không thể mất dữ liệu trong mọi kiểu sự cố.

## 15. Redis Cluster: nhiều Stream và ràng buộc hash slot

Một Stream là một Redis key. Trong Redis Cluster, key thuộc một **hash slot** tại một thời điểm. Các entry trong cùng Stream không tự chia đều qua nhiều Redis node.

```text
events:orders:{tenant42}   → một slot
events:orders:{tenant43}   → slot khác có thể nằm ở node khác
events:payments:{tenant42} → cùng slot với tenant42 nếu dùng cùng hash tag
```

Dùng một hot Stream cho toàn bộ hệ thống có thể giới hạn throughput theo một node, ngay cả khi cluster nhiều node.

### 15.1. Đọc một Stream và đọc nhiều Stream

`XREADGROUP GROUP group consumer STREAMS one-stream >` chỉ truy cập một Stream, client cluster-aware định tuyến đến node của key đó. Khi gọi lệnh đọc **nhiều Stream key trong cùng một lệnh** trên Cluster chuẩn, các key thường phải ở **cùng hash slot**.

```redis
XREAD COUNT 10 STREAMS events:{tenant42}:orders events:{tenant42}:payments 0-0 0-0
```

Cặp hash tag `{tenant42}` khiến hai key cùng slot, nhưng không nên đưa mọi Stream của tenant khổng lồ vào cùng slot nếu điều đó tạo hotspot.

Nếu các key ở slot khác nhau, ứng dụng có thể gọi **nhiều lệnh riêng** và ghép kết quả, nhưng không có một thứ tự toàn cục/transaction nguyên tử khi đọc qua các node.

### 15.2. Partition theo aggregate ID

Một chiến lược là phân event theo `hash(order_id) % N`, mỗi partition dùng một Stream:

```text
events:orders:partition:0
events:orders:partition:1
events:orders:partition:2
...
```

Đảm bảo cùng một order được định tuyến nhất quán vào cùng partition trong một giai đoạn hoạt động. Nhưng **thay N** có thể đổi mapping, làm event trước/sau của cùng order đi hai partition khác nhau; cần kế hoạch migration hoặc versioned partition mapping.

Consumer group theo partition tăng khả năng chạy song song. Vẫn phải xử lý đúng thứ tự trong mỗi partition và áp dụng version per aggregate ở nơi có thẩm quyền.

## 16. Java Jedis: đọc, xử lý và ACK đúng thời điểm

Ví dụ dưới đây dùng ý tưởng với các API của Jedis hỗ trợ Streams (ví dụ các phiên bản hiện đại có `StreamEntryID`, `XReadGroupParams`, `StreamEntry`). **Tên overload/kiểu trả về có thể thay đổi theo version**, vì vậy hãy đối chiếu với dependency đang chạy; đây là ví dụ minh họa luồng xử lý trên Redis standalone test.

```java
import java.util.List;
import java.util.Map;
import java.util.Map.Entry;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.StreamEntryID;
import redis.clients.jedis.params.XReadGroupParams;
import redis.clients.jedis.resps.StreamEntry;

public final class OrdersConsumer {
    private static final String STREAM = "orders:{tenant42}:events";
    private static final String GROUP = "billing";
    private static final String CONSUMER = "billing-worker-1";

    private final JedisPool pool;
    private final BillingService billingService;

    public OrdersConsumer(JedisPool pool, BillingService billingService) {
        this.pool = pool;
        this.billingService = billingService;
    }

    public void pollOnce() {
        // Connection có thể bị giữ tối đa 2000 ms khi BLOCK.
        try (Jedis jedis = pool.getResource()) {
            XReadGroupParams params = XReadGroupParams.xReadGroupParams()
                    .count(10)
                    .block(2000);

            List<Entry<String, List<StreamEntry>>> batches = jedis.xreadGroup(
                    GROUP,
                    CONSUMER,
                    params,
                    Map.of(STREAM, StreamEntryID.UNRECEIVED_ENTRY)
            );

            if (batches == null || batches.isEmpty()) {
                return; // Không có entry mới trong khoảng chờ.
            }

            for (Entry<String, List<StreamEntry>> streamBatch : batches) {
                for (StreamEntry entry : streamBatch.getValue()) {
                    String eventId = entry.getFields().get("event_id");
                    if (eventId == null || eventId.isBlank()) {
                        // Chính sách lỗi poison message cần triển khai rõ ràng.
                        // Không ACK âm thầm dữ liệu hỏng quan trọng.
                        throw new IllegalArgumentException("Missing event_id");
                    }

                    // Phương thức này PHẢI đảm bảo idempotency tại DB nguồn.
                    billingService.applyIdempotently(eventId, entry.getFields());

                    // Chỉ ACK sau khi transaction nghiệp vụ đã commit.
                    jedis.xack(STREAM, GROUP, entry.getID());
                }
            }
        }
    }

    public interface BillingService {
        void applyIdempotently(String eventId, Map<String, String> fields);
    }
}
```

Đoạn mã giả định group đã được tạo bằng thao tác khởi tạo quản trị. Với `Map.of(STREAM, StreamEntryID.UNRECEIVED_ENTRY)`, nhiều bản Jedis dùng constant tương đương ID `>`; hãy xác minh trên bản Jedis thực tế. **Không bắt exception rồi ACK vô điều kiện.**

### 16.1. Vì sao ví dụ chưa đủ để production?

- Chưa có vòng lặp quản lý shutdown/health check và vòng đời consumer name.
- Chưa phục hồi PEL cũ hoặc gọi `XAUTOCLAIM`.
- Chưa giới hạn số lần thử, phân loại lỗi vĩnh viễn và dead-letter.
- Chưa đo latency, queue lag, lỗi duplicate và độ tươi event.
- Chưa xử lý transaction bên ngoài Redis hoặc distributed tracing.
- Chưa bàn Redis Cluster redirects, failover và timeout không chắc trạng thái.
- Nếu một entry trong batch lỗi trước ACK, những entry sau có thể chưa được xử lý; cần chiến lược tiếp tục hoặc cách ly poison message.
- Dùng cùng một Jedis connection blocking cho HTTP endpoint khác sẽ tạo contention nếu pool không đủ.

Đối với hệ thống xử lý quan trọng, xây worker theo cấu trúc rõ: **read new → validate → idempotent transaction → ACK**, cùng **recovery loop riêng** cho pending quá hạn.

### 16.2. Producer Java và rủi ro timeout

Một producer có thể viết các field:

```java
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.StreamEntryID;

public final class EventPublisher {
    private final JedisPool pool;

    public EventPublisher(JedisPool pool) {
        this.pool = pool;
    }

    public StreamEntryID publish(String eventId, String orderId, String type) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.xadd(
                "orders:{tenant42}:events",
                StreamEntryID.NEW_ENTRY,
                Map.of(
                    "event_id", eventId,
                    "order_id", orderId,
                    "type", type
                )
            );
        }
    }
}
```

Nếu client timeout sau `XADD` nhưng trước khi nhận Stream ID, producer **không biết chắc** lệnh đã append hay chưa. Retry vô điều kiện có thể tạo hai entry khác ID với cùng `event_id`. Vì vậy event ID phải ổn định, và consumer phải có cơ chế dedup/transaction phù hợp.

## 17. Giám sát thứ tự, pending, retry và backlog

Một hệ thống Streams cần quan sát cả luồng lưu dữ liệu và trạng thái xử lý của từng group.

| Câu hỏi | Lệnh/metric | Cần hiểu |
| --- | --- | --- |
| Stream còn bao nhiêu entry? | `XLEN key` | Chỉ số lượng đang lưu, không phải backlog group |
| Stream ID đầu/cuối, thông tin chung? | `XINFO STREAM key` | Metadata về Stream |
| Có những group nào, số pending/lag? | `XINFO GROUPS key` | Lag là metric ước lượng theo điều kiện; có thể không khả dụng/chính xác trong một số tình huống |
| Consumer nào đang pending? | `XINFO CONSUMERS key group` | Số pending, idle và tình trạng consumer |
| Pending cụ thể và số lần giao? | `XPENDING key group - + 20` | Số retry và tuổi pending |
| Message mới được thêm nhanh thế nào? | `INFO commandstats`, metric producer | `XLEN` có thể ổn định vì trim dù tốc độ ghi cao |
| Lệnh nào gây latency? | `SLOWLOG GET`, p95/p99 Java | Slowlog không gồm toàn bộ network |
| Có entry bị trim khi chưa xử lý? | Metrics retention/recovery, đối soát | Cần cảnh báo trước khi payload biến mất |
| Có duplicate side effect không? | Unique constraint violations / idempotency hits | Nguồn sự thật nghiệp vụ |
| Recovery có hiệu quả không? | Claimed count, idle age, dead-letter rate | Pending giảm không luôn đồng nghĩa xử lý thành công |

Ví dụ trên Redis test:

```redis
XLEN lab:streams:011:queue
XINFO STREAM lab:streams:011:queue
XINFO GROUPS lab:streams:011:queue
XINFO CONSUMERS lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers
XPENDING lab:streams:011:queue workers - + 10
INFO commandstats
SLOWLOG GET 10
```

**Không lấy `XLEN` làm độ dài queue chưa xử lý.** Một entry đã được ACK vẫn có thể còn trong Stream; một entry pending đã bị trim có thể còn tham chiếu tùy phiên bản/chính sách. Để đánh giá backlog cần kết hợp group lag, pending, retention và checkpoint nghiệp vụ.

### 17.1. Khi nào nên cảnh báo?

Một số điều kiện nên cảnh báo theo ngưỡng đã hiệu chỉnh bằng đo lường:

- Pending count tăng liên tục dù producer rate ổn định.
- Tuổi pending lớn hơn SLO xử lý tối đa.
- Số lần giao lại tăng nhanh.
- Consumer không ACK trong khi vẫn có entry được giao.
- Độ trễ từ `event_time` tới commit nghiệp vụ vượt SLO.
- Retention sắp cắt các ID chưa được nhóm chậm nhất xử lý.
- Dead-letter tăng hoặc có lỗi phiên bản schema.
- Redis memory, AOF/replication lag, network và connection pool vượt ngưỡng.

Tránh cảnh báo chỉ vì consumer đang có vài message pending khi chúng đang xử lý hợp lệ.

## 18. Bài thực hành: thứ tự, pending, claim và ACK

**Điều kiện:** Redis standalone 6.2+ dành cho học tập. Mọi key thực hành dưới namespace `lab:streams:011:`. Không dùng dữ liệu thật, không gọi lệnh xóa toàn database.

### 18.1. Tạo Stream và xem thứ tự ID

```redis
XADD lab:streams:011:lab * event_id evt-1 entity user:1 type created
XADD lab:streams:011:lab * event_id evt-2 entity user:2 type created
XADD lab:streams:011:lab * event_id evt-3 entity user:1 type updated
XRANGE lab:streams:011:lab - +
XREVRANGE lab:streams:011:lab + -
XLEN lab:streams:011:lab
```

Ghi lại ba Stream ID. Chứng minh rằng `XRANGE` đi theo ID tăng, `XREVRANGE` đi theo ID giảm, không cần giả định mọi ID có cùng timestamp.

### 18.2. Tạo group từ đầu và nhận entry mới

```redis
XGROUP CREATE lab:streams:011:lab lesson-workers 0
XREADGROUP GROUP lesson-workers worker-a COUNT 2 STREAMS lab:streams:011:lab >
XPENDING lab:streams:011:lab lesson-workers
```

Dự kiến consumer A nhận tối đa hai entry đầu tiên của group, số pending tăng. Nếu `XGROUP CREATE` báo `BUSYGROUP`, group đã tồn tại từ lần chạy trước; hãy dùng namespace thử nghiệm mới hoặc dọn **đúng group/key thuộc bài học** khi có quyền, không xóa dữ liệu người khác.

### 18.3. Consumer khác nhận entry tiếp theo

```redis
XREADGROUP GROUP lesson-workers worker-b COUNT 10 STREAMS lab:streams:011:lab >
XPENDING lab:streams:011:lab lesson-workers - + 10
```

Dự kiến worker-b có thể nhận entry thứ ba chưa được giao. Quan sát ownership: các entry đầu đang pending ở worker-a, entry sau pending ở worker-b.

### 18.4. Đọc pending của chính consumer

```redis
XREADGROUP GROUP lesson-workers worker-a COUNT 10 STREAMS lab:streams:011:lab 0
```

Lệnh này xem lại pending của worker-a; nó không biến `worker-a` thành consumer nhận mọi pending của worker-b. Phân biệt kết quả với `XREADGROUP ... >`.

### 18.5. XAUTOCLAIM cho bài lab

Trong **môi trường thử nghiệm riêng**, dùng threshold `0` để thấy cơ chế claim ngay, không chờ idle:

```redis
XAUTOCLAIM lab:streams:011:lab lesson-workers worker-recovery 0 0-0 COUNT 10
XPENDING lab:streams:011:lab lesson-workers - + 10
```

Quan sát ID đã được chuyển ownership sang `worker-recovery`. **Không dùng min-idle-time = 0 trong production**: worker cũ có thể đang xử lý hợp lệ, và claim ngay tạo điều kiện cho hai worker thực hiện side effect trùng.

Trên một số phiên bản Redis, `XAUTOCLAIM` có thêm mảng ID đã bị xóa khỏi Stream; sự khác nhau của cấu trúc phản hồi cần được hiểu theo bản Redis đang dùng.

### 18.6. ACK với đúng Stream ID thực tế

Sau khi mô phỏng xử lý thành công, lấy **ID thật** từ kết quả `XREADGROUP`/`XAUTOCLAIM` rồi dùng:

```redis
XACK lab:streams:011:lab lesson-workers <ID_THAT_WAS_RETURNED>
XPENDING lab:streams:011:lab lesson-workers
XRANGE lab:streams:011:lab - +
```

Thay `<ID_THAT_WAS_RETURNED>` bằng ID thực tế của entry đã nhận. `XACK` giảm pending tương ứng nhưng `XRANGE` vẫn có thể thấy entry vì ACK không xóa payload.

### 18.7. Tạo duplicate business event

```redis
XADD lab:streams:011:duplicate * event_id evt-same type payment
XADD lab:streams:011:duplicate * event_id evt-same type payment
XLEN lab:streams:011:duplicate
XRANGE lab:streams:011:duplicate - +
```

Hai entry có `event_id` giống nhau nhưng Stream ID khác nhau. Trình bày vì sao hệ thống billing phải dedup dựa trên ID nghiệp vụ trong transaction, không chỉ dựa vào Stream ID.

### 18.8. Kiểm tra retention theo MAXLEN

```redis
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-a
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-b
XADD lab:streams:011:retention MAXLEN ~ 5 * event_id evt-c
XLEN lab:streams:011:retention
```

Vì `~` là cắt **xấp xỉ**, `XLEN` có thể không đúng bằng 5 hoặc nhỏ hơn 5 theo cách bạn hình dung. Nếu cần kiểm thử chính xác giới hạn số entry, phải dùng biến thể chính xác và hiểu chi phí của nó; không áp đặt `~` như một toán tử `LIMIT` tuyệt đối.

### 18.9. Dọn đúng key của bài

```redis
UNLINK lab:streams:011:orders lab:streams:011:queue
UNLINK lab:streams:011:ingest lab:streams:011:rolling
UNLINK lab:streams:011:lab lab:streams:011:duplicate
UNLINK lab:streams:011:retention
```

Chỉ thực hiện trên Redis dành riêng cho thực hành. Không dùng `FLUSHDB`/`FLUSHALL` và không xóa Stream của dịch vụ đang chạy.

## 19. Các lỗi điển hình và cách phòng tránh

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Coi Stream ID như thời gian event nghiệp vụ | Đến trễ làm state update sai | Dùng version/sequence và event timestamp từ nguồn có thẩm quyền |
| Dùng `XGROUP CREATE ... $` nhưng lại muốn xử lý backlog cũ | Bỏ qua dữ liệu đã có | Chọn `0` khi cần replay từ đầu |
| Chỉ gọi `XREADGROUP ... >` sau restart | Không đọc lại pending cũ của chính consumer | Đọc pending ID `0` hoặc claim |
| ACK trước khi commit nghiệp vụ | Có thể bỏ sót side effect | ACK sau transaction thành công |
| Quên ACK sau khi đã xử lý | PEL tích tụ, recovery xử lý lặp | Kiểm soát ACK và giám sát pending |
| Chỉ nhìn Stream ID để chống producer duplicate | Event logic trùng vẫn có 2 entry ID | Dùng event ID ổn định trong nghiệp vụ |
| Retry `XADD *` vô điều kiện khi timeout | Có thể append trùng entry | Outbox/dedup ở nguồn và consumer |
| Coi claim là proof worker cũ đã chết | Xử lý đồng thời cùng một message | Lease, idempotency và kiểm soát idle |
| Dùng `XAUTOCLAIM ... 0` trong production | Claim các job còn chạy | Ngưỡng idle phù hợp và telemetry |
| Xử lý nhiều consumer mà yêu cầu hoàn tất theo ID | Sự kiện cùng entity áp dụng sai thứ tự | Partition/versioned state machine |
| Coi `XLEN` là số job chưa xử lý | Sai backlog; ACK không xóa entry | Kết hợp group lag, PEL, retention |
| Dùng `MAXLEN ~` quá nhỏ | Trim mất payload còn cần replay | Retention theo worst-case backlog và recovery |
| Dùng một Stream hot trên Cluster rồi kỳ vọng sharding member | Bottleneck một node | Partition nhiều Stream có quy tắc |
| Chạy nhiều Stream khác slot trong một `XREAD` Cluster | `CROSSSLOT` | Cùng slot hoặc đọc riêng từng key |
| Bỏ qua Redis persistence/failover | Entry/ACK có thể mất sau sự cố | Thiết kế durability/outbox/backup |
| Dùng consumer name ngẫu nhiên mỗi restart mà không recovery | Pending owner cũ tồn đọng | Stable name hoặc cơ chế claim chuẩn |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Redis Streams sắp thứ tự entry theo tiêu chí nào? Có thể từ ID chứng minh timestamp nghiệp vụ của entry A xảy ra trước B không?

**Câu 2.** Một producer gửi lại cùng sự kiện hai lần với `XADD key *`. Redis có tự coi hai entry cùng `event_id` là một bản ghi không?

**Câu 3.** Tạo group bằng `XGROUP CREATE key g $` khác `... g 0` thế nào khi Stream đã có backlog?

**Câu 4.** `XREADGROUP ... STREAMS key >` đọc dữ liệu gì? Sau restart, nó có tự động giao lại pending của consumer cũ không?

**Câu 5.** Vì sao message vẫn ở Stream sau khi `XACK` thành công? Muốn quản lý retention cần thêm thành phần nào?

**Câu 6.** Trong group có e1 và e2, worker A xử lý e1 chậm, worker B xử lý e2 nhanh. Redis có bảo đảm side effect e1 hoàn tất trước e2 không?

**Câu 7.** Một worker xử lý database thành công rồi crash trước `XACK`. Nếu message được claim thì sao? Cách tránh side effect lặp?

**Câu 8.** `XAUTOCLAIM` dùng `min-idle-time` để quyết định điều gì? Vì sao idle lâu không chứng minh worker thực sự đã chết?

**Câu 9.** Với giao dịch billing, nên ACK trước hay sau commit database? Bảng idempotency cùng transaction giúp gì?

**Câu 10.** Consumer group A đã ACK, group B chưa ACK. Có thể trim entry mà không ảnh hưởng group B không? Phải xem điều kiện gì?

**Câu 11.** Vì sao `XLEN` không bằng số message chưa xử lý của group? Cần quan sát lệnh/metric nào?

**Câu 12.** Khi dùng Redis Cluster, tại sao nhiều Streams khác slot không thể mặc định được đọc như một lệnh nguyên tử? Có thứ tự toàn cục không?

**Câu 13.** `BLOCK 5000` của `XREADGROUP` là giây hay milliseconds? Nếu client socket timeout ngắn hơn thì chuyện gì có thể xảy ra?

**Câu 14.** “At-least-once” có nghĩa consumer side effect chỉ diễn ra một lần không? Hãy mô tả đúng bảo đảm và trách nhiệm của ứng dụng.

**Gợi ý đáp án:** (1) ID tăng theo thứ tự append mỗi Stream, không đồng nghĩa event time. (2) Không, mỗi lần `XADD *` có thể tạo một ID khác. (3) `$` bắt đầu từ dữ liệu thêm mới, `0` cho phép xử lý backlog còn giữ. (4) `>` là các entry chưa giao trong group; cần xử lý pending riêng. (5) ACK xóa PEL reference chứ không xóa payload; cần trim/retention. (6) Không, xử lý song song hoàn tất có thể đảo thứ tự. (7) Có thể chạy lại; dùng idempotency theo event ID ở nơi commit. (8) Chuyển ownership pending đủ idle; worker có thể đang xử lý chậm. (9) Sau commit; dedup và side effect cùng transaction bảo vệ kết quả. (10) Có thể làm B mất payload, retention phải tính mọi group cần replay. (11) Entry ACK vẫn còn; dùng XPENDING/XINFO GROUPS và backlog metrics. (12) Key phân slot và multi-key yêu cầu cùng slot; không có total order xuyên Stream. (13) Milliseconds; timeout client giả. (14) Không; có thể giao lại, cần idempotency và recovery.

## Tài liệu tham khảo

- [Redis Streams — mô hình dữ liệu và hướng dẫn tổng quan](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis XADD — tạo Stream ID, thêm entry và trimming](https://redis.io/docs/latest/commands/xadd/)
- [Redis XREAD — đọc theo ID, blocking](https://redis.io/docs/latest/commands/xread/)
- [Redis XREADGROUP — consumer groups, ID >, pending và NOACK](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis XGROUP CREATE — mốc bắt đầu của group](https://redis.io/docs/latest/commands/xgroup-create/)
- [Redis XACK — xác nhận các entry của group](https://redis.io/docs/latest/commands/xack/)
- [Redis XPENDING — xem trạng thái giao/idle của PEL](https://redis.io/docs/latest/commands/xpending/)
- [Redis XCLAIM — claim pending theo ID](https://redis.io/docs/latest/commands/xclaim/)
- [Redis XAUTOCLAIM — duyệt và claim pending](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis XRANGE và XREVRANGE — duyệt theo Stream ID](https://redis.io/docs/latest/commands/xrange/) · [XREVRANGE](https://redis.io/docs/latest/commands/xrevrange/)
- [Redis XTRIM — quản lý retention](https://redis.io/docs/latest/commands/xtrim/)
- [Redis XINFO GROUPS — xem consumer group state](https://redis.io/docs/latest/commands/xinfo-groups/)
- [Redis XINFO CONSUMERS — xem trạng thái consumer](https://redis.io/docs/latest/commands/xinfo-consumers/)
- [Redis Cluster specification — hash slot và multi-key commands](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — RDB, AOF và trade-off durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Ghi nhớ:** Redis Streams có **thứ tự entry theo ID trong từng Stream**, không bảo đảm mọi worker hoàn tất đúng thứ tự và không cung cấp một đồng hồ nghiệp vụ toàn cục. Consumer group, PEL, `XACK` và `XAUTOCLAIM` tạo nền tảng cho giao nhận có thể phục hồi, nhưng **retry có thể tạo duplicate delivery**. Để bảo đảm hiệu ứng nghiệp vụ không lặp, cần event ID ổn định, idempotency/transaction tại nguồn sự thật, ACK sau commit, recovery và retention tương thích với cửa sổ lỗi; không được coi “đã giao” là “đã xử lý xong”.
