# XINFO và quan sát Stream, nhóm, máy khách tiêu thụ trong Redis

## 1. Mục tiêu của bài học

Một Redis Stream có thể nhận hàng nghìn sự kiện mỗi giây, trong khi nhiều ứng dụng Java hoặc worker cùng tiêu thụ dữ liệu. Khi hệ thống vận hành, câu hỏi không chỉ là “làm sao thêm và đọc sự kiện?”, mà còn là:

- Stream hiện có bao nhiêu entry và ID đầu/cuối đang là gì?
- Có bao nhiêu **consumer group** đang theo dõi Stream?
- Group nào đang tụt lại phía sau dữ liệu được ghi?
- Bao nhiêu thông điệp đã được giao nhưng **chưa được xác nhận**?
- Consumer nào không còn hoạt động, và cần kiểm tra gì trước khi chuyển quyền xử lý?

Redis cung cấp họ lệnh **`XINFO`** để quan sát metadata của Stream, consumer group và consumer. Các lệnh trọng tâm:

```redis
XINFO STREAM key
XINFO STREAM key FULL [COUNT count]
XINFO GROUPS key
XINFO CONSUMERS key group
XINFO HELP
```

Bài thuộc chương **Streams** của module Redis, hướng đến vận hành pipeline sự kiện và tích hợp Java. Trọng tâm là **đọc đúng ý nghĩa các chỉ số**, đối chiếu với `XLEN`, `XPENDING`, `XREADGROUP`, `XACK`, tránh đánh đồng “đã giao”, “đã xử lý xong”, “đã xóa khỏi log” và “đang kết nối mạng”.

**Sau bài học**, người đọc có thể:

1. Phân biệt Stream key, entry, group, consumer và Pending Entries List (PEL).
2. Sử dụng đúng các biến thể `XINFO`; đọc các trường metadata quan trọng.
3. Giải thích `lag`, `pending`, `last-delivered-id`, `idle`, `inactive` và giới hạn của từng chỉ số.
4. Xây dựng quy trình quan sát, phát hiện backlog và kiểm tra consumer nghi bị treo.
5. Đọc metadata bằng Java, xử lý khác biệt giữa Redis và client mà không phụ thuộc vào thứ tự kết quả may rủi.
6. Lựa chọn bước xử lý an toàn khi có dữ liệu pending, Stream đã trim hoặc worker ngừng phản hồi.

> **Phạm vi:** `XINFO` là lệnh **quan sát**, không phải lệnh xác nhận xử lý, nhận lại pending hay tự khôi phục sự cố. Những thao tác khắc phục như `XACK`, `XCLAIM`, `XAUTOCLAIM`, `XTRIM` phải được quyết định riêng.

## 2. Mô hình vận hành: Stream, group và consumer

Một Stream là một key Redis chứa các entry được định danh bằng **Stream ID**. Consumer có thể đọc độc lập bằng `XREAD`, hoặc thuộc một **consumer group** và đọc bằng `XREADGROUP`.

```text
                           Redis Stream
                    key: demo:stream:orders

       +----------------+----------------+----------------+
       |  ID: ...-0     |  ID: ...-1     |  ID: ...-2     |
       | order_created  | order_paid     | order_shipped  |
       +----------------+----------------+----------------+
                          |                  |
             +------------+------------------+------------+
             |                                            |
       Group: billing                               Group: analytics
       last-delivered-id                            last-delivered-id
       PEL (đã giao/chưa ACK)                       PEL độc lập
             |                                            |
       +-----+------+                               +-----+-----+
       |            |                               |           |
    worker-a     worker-b                        worker-c    worker-d
    consumer     consumer                        consumer    consumer

   XINFO STREAM       -> metadata của toàn Stream
   XINFO GROUPS       -> metadata mỗi group trên Stream
   XINFO CONSUMERS    -> metadata consumer trong một group
```

Ba phạm vi quan sát khác nhau:

| Phạm vi | Đối tượng | Câu hỏi tiêu biểu |
| --- | --- | --- |
| **Stream** | Key và entry trong log | Có bao nhiêu entry còn được giữ, ID nào là đầu và cuối? |
| **Group** | Tiến độ giao và pending của từng group | Group đã được giao tới ID nào; còn bao nhiêu entry chưa giao/chưa ACK? |
| **Consumer** | Thành viên được ghi nhận trong một group | Consumer đó đang giữ bao nhiêu pending; gần đây có tương tác nào? |

Một **consumer** ở đây là **tên logic trong consumer group** như `worker-a`. Nó **không đồng nghĩa** với một TCP connection Redis, container Kubernetes còn sống hay process đã sẵn sàng. Redis giữ metadata consumer theo hoạt động của group; sự hiện diện của tên không chứng minh worker còn chạy.

### 2.1. Các trạng thái của một entry cần tách biệt

```text
XADD thành công
     |
     v
Entry còn trong Stream log
     |
     v
XREADGROUP giao entry cho một consumer
     |
     v
Entry nằm trong PEL (pending, chưa ACK)
     |
     +---- xử lý thất bại / worker chết ---> vẫn pending
     |
     +---- XACK thành công ----------------> không còn pending
                                                   |
                                                   v
                                       Entry vẫn có thể còn trong log
                                       cho tới XDEL/XTRIM/DEL/expiration
```

**`XACK` không xóa entry khỏi Stream** trong quy trình thông thường; nó xác nhận entry đối với một group. Vì thế số entry `XLEN` và số pending `XINFO GROUPS` đo **hai điều khác nhau**.

## 3. Chuẩn bị một Stream mẫu để thực hành

Thực hiện trên Redis phục vụ học tập. Các ví dụ chỉ dùng prefix `demo:stream:xinfo:`; lệnh `DEL` bên dưới chỉ dọn đúng key demo.

```redis
DEL demo:stream:xinfo:orders

XADD demo:stream:xinfo:orders * type order_created orderId o101
XADD demo:stream:xinfo:orders * type order_paid orderId o101
XADD demo:stream:xinfo:orders * type order_created orderId o102
XADD demo:stream:xinfo:orders * type order_cancelled orderId o102

TYPE demo:stream:xinfo:orders
XLEN demo:stream:xinfo:orders
XRANGE demo:stream:xinfo:orders - + COUNT 4
```

Mỗi `XADD` trả về một ID dạng `milliseconds-sequence`, chẳng hạn `1795900000000-0`. **Đó chỉ là ví dụ định dạng**, không phải ID phải xuất hiện trên hệ thống của bạn; Redis cấp ID theo trạng thái Stream và thời điểm thực thi.

Nếu không có client khác thay đổi key, `TYPE` trả `stream`, `XLEN` trả **4**, còn `XRANGE` hiển thị bốn entry theo ID tăng dần.

Tạo consumer group bắt đầu ở đầu log:

```redis
XGROUP CREATE demo:stream:xinfo:orders billing 0
XGROUP CREATE demo:stream:xinfo:orders analytics 0
```

Cách dùng `0` cho phép các group tiếp nhận backlog cũ khi đọc bằng `XREADGROUP ... >`. Nếu tạo group tại `$`, group bắt đầu ở cuối hiện tại, thường chỉ giao các entry mới đến sau khi tạo. Cùng tên group không thể tạo lặp lại trên một Stream; lệnh tạo lại sẽ báo `BUSYGROUP`.

### 3.1. Giao một phần dữ liệu cho consumer

```redis
XREADGROUP GROUP billing worker-a COUNT 2 STREAMS demo:stream:xinfo:orders >
```

Với group vừa tạo tại `0` và Stream mẫu bốn entry, lệnh trên giao tối đa **hai entry đầu** cho `worker-a`. Chúng trở thành **pending trong group billing** cho tới khi được ACK.

```redis
XINFO STREAM demo:stream:xinfo:orders
XINFO GROUPS demo:stream:xinfo:orders
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

Ba lời gọi cuối tạo ra ba **góc nhìn metadata** trên cùng dữ liệu. Các giá trị thời gian, ID cụ thể và một số trường có thể khác theo phiên bản Redis.

## 4. XINFO STREAM: quan sát metadata của toàn Stream

### 4.1. Cú pháp

```redis
XINFO STREAM key
```

Ví dụ:

```redis
XINFO STREAM demo:stream:xinfo:orders
```

Kết quả là một tập field–value metadata. Trong giao thức RESP2/Redis CLI, nó thường được hiển thị thành các cặp tên thuộc tính và giá trị; với RESP3 hoặc thư viện client, có thể được biểu diễn dưới dạng map hoặc cấu trúc đã chuyển đổi.

### 4.2. Các trường phổ biến

| Trường | Ý nghĩa | Đọc thế nào cho đúng |
| --- | --- | --- |
| `length` | Số entry **hiện còn** trong Stream | Tương ứng `XLEN` tại cùng thời điểm |
| `radix-tree-keys` | Số key/node lá liên quan biểu diễn radix tree nội bộ | Chỉ số cấu trúc nội bộ, **không phải số sự kiện** |
| `radix-tree-nodes` | Số node trong radix tree nội bộ | Dùng chẩn đoán, không suy thành số byte RAM |
| `last-generated-id` | ID cuối được Redis ghi nhận trong quá trình tạo entry | Có thể khác ID của entry cuối hiện còn sau xóa/trim |
| `groups` | Số consumer group gắn với Stream | Không phải số consumer/worker |
| `first-entry` | Entry đầu tiên **hiện còn**, gồm ID và payload | Có thể không có entry để hiển thị |
| `last-entry` | Entry cuối cùng **hiện còn**, gồm ID và payload | Không nhất thiết cùng `last-generated-id` sau xóa |
| `entries-added` | Tổng số entry được thêm vào Stream được theo dõi trong metadata | Không phải cardinality hiện tại; khả dụng ở phiên bản hỗ trợ |
| `recorded-first-entry-id` | Metadata về ID đầu đã được Redis ghi nhận | Không tự đồng nhất với payload đầu hiện còn |
| `max-deleted-entry-id` | ID xóa lớn nhất mà Stream ghi nhận | Hữu ích khi phân tích khoảng trống/retention; trường phụ thuộc phiên bản |

Các trường mở rộng như `entries-added`, `recorded-first-entry-id`, `max-deleted-entry-id` xuất hiện trong Redis đời mới (đặc biệt từ Redis 7.0). Không nên viết parser dựa trên **một danh sách thuộc tính cố định** mà không xét phiên bản server.

### 4.3. Length, entries-added và last-generated-id không giống nhau

Giả sử một Stream từng nhận 100 entry, sau đó 70 entry đã bị xóa/trim.

```text
entries-added      ≈ 100   (tổng số đã thêm được ghi nhận)
length             = 30    (entry còn trong log)
last-generated-id  = ID cuối đã từng được cấp
last-entry         = entry cuối hiện còn, nếu có
```

Đây là minh họa khái niệm, không phải snapshot thực tế của một phiên bản Redis cụ thể. **Không tính số sự kiện chưa xử lý** bằng cách lấy `entries-added - length`; khoảng chênh này liên quan dữ liệu đã bị xóa/trim, hoàn toàn khác PEL hoặc consumer lag.

Với một Stream chưa từng bị xóa và không có client khác can thiệp, ID cuối được cấp thường cũng là ID của entry cuối. Khi có `XDEL` hoặc `XTRIM`, hai trường này có thể tách nhau.

### 4.4. first-entry/last-entry chứa payload

`first-entry` và `last-entry` có thể trả cả field–value của bản ghi. Nếu payload chứa token, thông tin người dùng hoặc nội dung nghiệp vụ nhạy cảm, việc thu thập toàn bộ `XINFO STREAM` vào log giám sát cũng có thể làm lộ dữ liệu.

Trên dashboard, nên chỉ giữ những metric cần thiết như `length`, số group và ID/timestamp sau khi đã kiểm tra phạm vi dữ liệu cho phép.

### 4.5. XINFO không phải câu lệnh đếm pending

`XINFO STREAM` cho biết **Stream có bao nhiêu group**; nó không thay thế `XINFO GROUPS` và `XPENDING` khi cần trạng thái đã giao/chưa ACK. Một Stream có `length = 4` có thể có group với `pending = 0`, `2` hoặc `4` tùy tiến độ của group.

## 5. XINFO STREAM FULL: quan sát sâu entry và consumer group

### 5.1. Cú pháp và COUNT

```redis
XINFO STREAM key FULL [COUNT count]
```

Ví dụ:

```redis
XINFO STREAM demo:stream:xinfo:orders FULL COUNT 3
```

Chế độ `FULL` mở rộng phần quan sát, có thể gồm:

- Metadata của Stream.
- Danh sách entry (ID cùng payload) thuộc phạm vi kết quả.
- Các group và metadata tiến độ của chúng.
- Thông tin pending ở cấp group và consumer, kèm ID và dữ liệu theo cấu trúc kết quả của Redis.

Tham số `COUNT` giới hạn **số entry chi tiết** và **số phần tử pending chi tiết** được trả về trong những danh sách liên quan. Mặc định ở chế độ `FULL`, Redis sử dụng giới hạn **10** nếu không chỉ định COUNT. `COUNT 0` yêu cầu **không giới hạn** số entry chi tiết: chỉ nên dùng trên dữ liệu rất nhỏ khi có chủ đích.

### 5.2. Khi nào dùng FULL?

Chế độ này hữu ích khi điều tra một Stream nhỏ có lỗi, ví dụ:

- Entry nào đang xuất hiện trong pending?
- Một group có consumer nào đang giữ entry?
- ID cụ thể có còn payload hay đã bị trim?
- Trạng thái PEL có khớp kỳ vọng sau khi ACK/claim không?

**Không dùng `FULL COUNT 0` như truy vấn health-check định kỳ trên Stream lớn.** Kết quả có thể rất lớn, tiêu tốn CPU, bộ nhớ truyền và băng thông, đồng thời phát tán payload nhạy cảm. Trong hệ thống lớn, ưu tiên `XINFO STREAM`, `XINFO GROUPS`, `XINFO CONSUMERS` và `XPENDING` với giới hạn phù hợp.

### 5.3. FULL không phải snapshot tất cả dịch vụ

Một lệnh `XINFO STREAM ... FULL` quan sát trạng thái của **một Stream key** tại thời điểm Redis xử lý lệnh. Nó không làm đông cứng database, mạng, trạng thái ứng dụng bên ngoài hoặc các Stream key khác.

Khi so sánh kết quả `XINFO` của hai key ở hai thời điểm, cần nhớ producer/consumer có thể tiếp tục chạy giữa các phép đo.

## 6. XINFO GROUPS: tình trạng từng consumer group

### 6.1. Cú pháp

```redis
XINFO GROUPS key
```

Ví dụ:

```redis
XINFO GROUPS demo:stream:xinfo:orders
```

Lệnh trả danh sách thông tin cho **mỗi consumer group gắn với key**. Với bài lab, kỳ vọng có group `billing` và `analytics`.

### 6.2. Hiểu từng trường nhóm

| Trường | Ý nghĩa | Điểm cần chú ý |
| --- | --- | --- |
| `name` | Tên consumer group | Duy nhất trong phạm vi một Stream |
| `consumers` | Số consumer được Redis ghi nhận trong group | **Không phải số process/connection đang sống** |
| `pending` | Số entry trong PEL của group | Đã giao nhưng chưa ACK; không đồng nghĩa chưa từng xử lý |
| `last-delivered-id` | ID cuối cùng được group ghi nhận đã giao theo tiến độ group | **Không có nghĩa đã ACK** hoặc đã xử lý thành công |
| `entries-read` | Bộ đếm logic của số entry đã đọc/giao trong tiến độ group | Trường trên các phiên bản Redis hỗ trợ; có thể không xác định |
| `lag` | Số entry hiện còn chưa được group giao theo tiến độ, khi Redis có thể xác định | Không gồm những entry pending đã giao; có thể là giá trị null |

Các trường `entries-read` và `lag` được bổ sung trong **Redis 7.0**; nếu server cũ không có chúng, không nên cố suy ra lag chính xác từ hai ID bằng phép trừ số học đơn giản.

### 6.3. Phân biệt lag và pending bằng ví dụ

Giả sử Stream có **4 entry**, group `billing` được tạo từ đầu và consumer đọc hai entry nhưng chưa ACK.

```text
Stream entries:       E1      E2      E3      E4
                       |       |       |       |
billing delivered:    YES     YES      NO      NO
billing ACK:           NO      NO       -       -

pending = 2
lag     = 2   (nếu Redis xác định được lag)
```

Tiếp đó, client ACK `E1`:

```text
pending = 1
lag     = 2
```

ACK làm giảm số entry chưa xác nhận, nhưng **không làm lùi hoặc tiến thêm** vùng đã giao của group. Ngược lại, nếu consumer nhận hai entry `E3` và `E4` rồi chưa ACK, lag có thể về 0 trong khi pending tăng lên 3.

Đây là điểm rất dễ nhầm trong giám sát:

- **`lag > 0`**: có entry chưa được giao cho group theo tiến độ đang theo dõi.
- **`pending > 0`**: có entry đã giao nhưng chưa được ACK.
- **`lag = 0` không có nghĩa tất cả công việc đã hoàn tất**; cần nhìn cả PEL và trạng thái nghiệp vụ.

### 6.4. Vì sao lag có thể là null?

Redis tính lag dựa vào thông tin tiến độ logic của group và lịch sử các entry. Có những tình huống Redis **không thể xác định chính xác** bộ đếm logic, chẳng hạn:

- Group được tạo hoặc đặt lại về một ID bất kỳ không đủ dữ liệu để suy ra vị trí logic.
- Các entry liên quan tới vùng tiến độ đã bị `XDEL` hoặc `XTRIM`, tạo khoảng trống khiến phép ước lượng không đáng tin.
- Phiên bản server không cung cấp trường này.

Trong các trường hợp được Redis trả về **null**, dashboard không nên tự chuyển thành `0` hay gắn nhãn “đã bắt kịp”. Hãy hiển thị **unknown / chưa xác định**, kết hợp `XPENDING`, tốc độ ghi/đọc và kiểm tra lịch sử trim.

### 6.5. Group tạo tại 0 hay $ khác nhau

```redis
XGROUP CREATE demo:stream:xinfo:orders new-group 0
```

Group mới có mục tiêu đọc backlog cũ. Ngược lại:

```redis
XGROUP CREATE demo:stream:xinfo:orders live-group $
```

Group bắt đầu ở cuối hiện tại và không coi các entry cũ là backlog cần giao trong luồng `XREADGROUP ... >` thông thường.

Hai group có thể cùng `pending = 0` lúc vừa tạo, nhưng ý nghĩa “chưa đọc” khác nhau. Khi vận hành, cần biết **điểm bắt đầu của group**, không chỉ nhìn các metric tức thời.

### 6.6. Group không tồn tại hoặc Stream không có group

Nếu Stream tồn tại nhưng chưa có consumer group, `XINFO GROUPS key` có thể trả danh sách rỗng. Đây không phải là lỗi. Nếu key hoàn toàn không tồn tại hoặc sai kiểu, kết quả là lỗi Redis phù hợp; cần phân biệt với Stream rỗng nhưng đã được tạo.

## 7. XINFO CONSUMERS: quan sát từng consumer trong một group

### 7.1. Cú pháp

```redis
XINFO CONSUMERS key group
```

Ví dụ:

```redis
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

Lệnh quan sát các **consumer được ghi nhận** trong group `billing`. Một consumer thường xuất hiện trong metadata khi được tạo/tương tác qua các lệnh consumer-group liên quan.

### 7.2. Ý nghĩa các trường consumer

| Trường | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| `name` | Tên consumer trong group | Tên logic, không nhất thiết là process ID hay connection ID |
| `pending` | Số entry PEL thuộc consumer đó | Số message chưa ACK đang được gắn với consumer |
| `idle` | Số mili giây từ tương tác được Redis theo dõi gần đây với consumer | Không phải thời gian job đã xử lý và không phải health-check máy |
| `inactive` | Số mili giây từ tương tác **thành công** gần đây, theo ngữ nghĩa Redis mới | Chỉ có trên phiên bản hỗ trợ; cần phân biệt với idle |

**Thay đổi theo phiên bản Redis 7.2:** `idle` được xác định theo lần **tương tác gần nhất được thử thực hiện**, còn `inactive` phản ánh lần **tương tác thành công** gần nhất. Trước Redis 7.2, `idle` dùng ý nghĩa gần với thời gian từ lần tương tác thành công cuối. Vì thế, một ngưỡng cảnh báo `idle > 60000` có thể mang ý nghĩa khác khi nâng cấp phiên bản server.

Các giá trị này thường là **mili giây**, không phải giây. Không hiển thị `60000` như “60.000 giây”.

### 7.3. Idle thấp không chắc worker đang xử lý được việc

Một worker có thể gọi lệnh consumer-group theo vòng lặp nhưng liên tục không nhận được message:

```text
worker-a:
  request XREADGROUP đều đặn
  -> idle có thể thấp
  -> nhưng không có công việc mới được nhận
```

Trong khi đó worker-b có thể đang xử lý một tác vụ rất lâu mà chưa gửi tương tác mới tới Redis:

```text
worker-b:
  đang xử lý một job mất nhiều phút
  -> idle tăng
  -> nhưng process chưa chắc bị treo
```

Vì vậy **không kết luận worker chết chỉ vì idle cao**. Cần đối chiếu heartbeat ứng dụng, telemetry của process, pending job, thời gian xử lý dự kiến và `XPENDING` trước khi chuyển giao message.

### 7.4. Pending của consumer không đồng nghĩa lỗi

Một worker vừa nhận hai entry bằng `XREADGROUP` sẽ có `pending = 2` cho tới khi ACK. Nếu xử lý bình thường mất 3 giây, việc nhìn thấy pending dương trong thời gian ngắn là **bình thường**.

Ngược lại, nếu pending không đổi trong hàng giờ, `idle`/`inactive` tăng và telemetry cho thấy worker không hoạt động, đó là dấu hiệu cần điều tra. Không tự động `XACK` để “dọn dashboard xanh” vì thao tác đó có thể làm mất khả năng retry của entry chưa xử lý.

### 7.5. Consumer name không phải máy khách TCP

Hai khái niệm:

| Redis consumer-group consumer | Redis network client |
| --- | --- |
| Xem bằng `XINFO CONSUMERS key group` | Xem bằng `CLIENT LIST` hoặc công cụ giám sát kết nối |
| Được đặt tên bởi ứng dụng, ví dụ `worker-a` | Một kết nối TCP/RESP với client ID, địa chỉ mạng... |
| Có metadata PEL, idle, inactive | Có metadata kết nối, lệnh đang chạy, buffer... |
| Có thể tồn tại trong group dù worker đã dừng | Kết nối có thể đóng khi process dừng |
| Một process có thể tạo nhiều kết nối/consumer | Một tên consumer có thể được nhiều process sử dụng không đúng quy ước |

Không dùng `XINFO CONSUMERS` để đếm chính xác “bao nhiêu pod Kubernetes đang Ready”. Việc xác định liveness/readiness thuộc tầng orchestration và giám sát ứng dụng.

## 8. Phân biệt các chỉ số quan trọng trong vận hành

| Chỉ số | Đơn vị | Phạm vi | Không nên hiểu là |
| --- | --- | --- | --- |
| `length` | Entry | Stream | Số việc chưa xử lý |
| `groups` | Group | Stream | Số consumer sống |
| `consumers` | Tên consumer | Group | Số kết nối TCP |
| `pending` | Entry chưa ACK | Group/consumer | Số entry chưa từng được giao |
| `lag` | Entry chưa giao (khi xác định được) | Group | Số pending; số sự kiện chưa xử lý thành công |
| `last-delivered-id` | Stream ID | Group | ID cuối đã ACK |
| `entries-read` | Bộ đếm logic | Group | Bảo đảm số lần xử lý nghiệp vụ thành công |
| `idle` | Mili giây | Consumer | Thời gian CPU idle, hay chứng cứ worker đã chết |
| `inactive` | Mili giây | Consumer | Health check tuyệt đối |

### 8.1. Ví dụ ba trạng thái group

Giả sử Stream giữ 100 entry; không có trim hoặc xóa làm lag không xác định.

| Trạng thái | `lag` | `pending` | Diễn giải |
| --- | ---: | ---: | --- |
| Consumer chưa nhận nhiều sự kiện | 80 | 0 | Nhiều entry chưa được giao |
| Đã giao hết nhưng chưa ACK | 0 | 20 | Cần kiểm tra xử lý/ACK, không phải backlog chưa giao |
| Đã giao và ACK hết | 0 | 0 | Group đã bắt kịp ở thời điểm quan sát, nhưng không chứng minh hệ thống bên ngoài nhất quán |

Các con số là **ví dụ lý thuyết**. Thực tế `lag` có thể không xác định và metrics thay đổi liên tục.

### 8.2. Lag không phải chênh lệch hai Stream ID

Đừng tính:

```text
lag = numeric(last-generated-id) - numeric(last-delivered-id)
```

ID dạng `milliseconds-sequence` không biểu diễn số entry liên tiếp; mỗi phần tử có sequence/time khác nhau, còn deletion/trim tạo khoảng trống. Ví dụ giữa `1000-0` và `2000-0` có thể chỉ có **một** entry hoặc hàng nghìn entry.

Nếu Redis báo `lag = null`, không thể thay bằng phép trừ ID đơn giản để có số liệu đúng.

## 9. XPENDING: công cụ bổ sung khi XINFO phát hiện tồn đọng

`XINFO GROUPS` trả **tổng pending**, `XINFO CONSUMERS` cho số pending từng consumer. Khi muốn biết **entry ID cụ thể** và thời gian chờ của chúng, dùng `XPENDING`.

### 9.1. Quan sát tổng quan PEL

```redis
XPENDING demo:stream:xinfo:orders billing
```

Đây là dạng tổng quan: số entry pending, ID nhỏ nhất/lớn nhất trong PEL và số pending theo consumer tùy phản hồi Redis.

### 9.2. Xem chi tiết có giới hạn

```redis
XPENDING demo:stream:xinfo:orders billing - + 10
```

Lệnh trả tối đa 10 entry pending, thường gồm:

- Entry ID.
- Consumer đang sở hữu pending entry.
- Khoảng thời gian đã idle kể từ lần giao gần nhất (đơn vị mili giây).
- Số lần entry được giao.

**Phân biệt hai kiểu idle:**

- `XINFO CONSUMERS idle` nói về **consumer**.
- `XPENDING ... idle` nói về **một pending entry**.

Một consumer có thể có `idle` thấp nhưng một message pending rất cũ nếu nó vẫn đọc/hoạt động nhưng chưa ACK được message đó.

### 9.3. XCLAIM, XAUTOCLAIM và XACK dùng để xử lý, không phải đo lường

Khi đã xác minh một worker ngừng xử lý, ứng dụng có thể thiết kế quy trình chuyển quyền xử lý entry pending:

- `XCLAIM`: nhận lại những pending entry theo ID và điều kiện thời gian idle.
- `XAUTOCLAIM` (Redis 6.2+): quét/claim pending theo cursor với giới hạn.
- `XACK`: xác nhận entry hoàn tất theo group, đưa ID ra khỏi PEL.

Các lệnh này **thay đổi trạng thái**. Không nên gọi chỉ để “kiểm tra” nếu không có kế hoạch xử lý idempotent, retry, số lần thử tối đa và cơ chế chống hai worker cùng thực hiện side effect.

## 10. Kịch bản chẩn đoán: group đang chậm

Giả sử dịch vụ `shop` có Stream `prod:shop:orders:events`, group `billing` và hai consumer `billing-a`, `billing-b`.

### Bước 1. Kiểm tra Stream còn dữ liệu không

```redis
TYPE prod:shop:orders:events
XINFO STREAM prod:shop:orders:events
```

Xác định `length`, `first-entry`, `last-entry`, các ID và số group. Nếu key không tồn tại, cần điều tra producer, TTL, eviction hoặc thao tác xóa/trim thay vì suy rằng consumer đã xử lý hết.

### Bước 2. Xem trạng thái group

```redis
XINFO GROUPS prod:shop:orders:events
```

Quan sát `billing`:

- `lag` tăng liên tục → có thể tốc độ producer lớn hơn tốc độ giao cho group, hoặc consumer không đang đọc.
- `pending` tăng liên tục → entry được giao nhưng ACK không theo kịp.
- `lag = null` → không đưa ra kết luận “không lag”; điều tra metadata tiến độ và retention.
- `last-delivered-id` đứng yên → group có thể không nhận mới, nhưng kiểm tra xem có đang xử lý PEL cũ hay chủ động dừng.

### Bước 3. Xem phân bố pending theo consumer

```redis
XINFO CONSUMERS prod:shop:orders:events billing
```

Nếu một consumer có pending rất cao và `inactive` lớn, hãy kiểm tra log ứng dụng, tình trạng pod/VM, deadlock, timeout dịch vụ phụ thuộc và thời gian xử lý dự kiến.

### Bước 4. Kiểm tra những message cụ thể

```redis
XPENDING prod:shop:orders:events billing - + 10
```

So sánh ID pending, thời gian idle, số lần giao. Sau đó có thể kiểm tra payload bằng `XRANGE` với khoảng ID **có giới hạn**, nếu việc truy cập nội dung được cho phép và entry chưa bị trim.

### Bước 5. Quyết định hướng xử lý

| Triệu chứng | Giả thuyết cần kiểm chứng | Hướng phản ứng |
| --- | --- | --- |
| Lag lớn, pending gần 0 | Group đọc chậm/không có consumer, hoặc group vừa được tạo ở đầu log | Kiểm tra tiến trình đọc, blocking read, consumer allocation |
| Lag gần 0, pending lớn | Đã giao nhưng chưa ACK; nghiệp vụ hoặc ACK lỗi | Kiểm tra worker, side effect, retry và lỗi XACK |
| Một consumer pending cao và inactive tăng | Worker có thể dừng hoặc xử lý bị kẹt | Đối chiếu heartbeat rồi thiết kế claim có kiểm soát |
| Lag không xác định | Cursor/trim/deletion làm Redis không tính được | Quan sát PEL, tốc độ, lịch sử thao tác group |
| Length giảm mạnh sau trim | Retention đã loại nhiều entry | Kiểm tra consumer chậm và nguy cơ mất replay |
| Group không xuất hiện | Chưa tạo group, sai key hoặc bị xóa | Kiểm tra cấu hình triển khai, không tự tạo group tại `$` nếu cần backlog |

**Không thực hiện claim/ACK mù quáng.** Redis không thể tự biết công việc ngoài Redis đã hoàn tất hay chưa; ứng dụng phải quyết định dựa trên idempotency, giao dịch nghiệp vụ và chính sách retry.

## 11. Kết hợp XINFO với các lệnh quan sát khác

| Lệnh | Dùng khi | Độ sâu quan sát |
| --- | --- | --- |
| `TYPE key` | Xác nhận key là Stream | Loại dữ liệu |
| `XLEN key` | Cần số entry đang còn | Cardinality log |
| `XINFO STREAM key` | Cần metadata đầu/cuối, ID, group, cấu trúc nội bộ | Stream |
| `XINFO STREAM key FULL COUNT n` | Điều tra chi tiết entry/group/PEL giới hạn | Stream và nhóm |
| `XINFO GROUPS key` | Đánh giá group lag/pending/tiến độ | Consumer group |
| `XINFO CONSUMERS key group` | Xem tên consumer, pending, idle/inactive | Consumer |
| `XPENDING key group` | Xem tổng số pending/biên ID, consumer | PEL |
| `XPENDING key group - + n` | Xem pending entry cụ thể và tuổi | PEL chi tiết |
| `XRANGE key start end COUNT n` | Xem payload theo dải ID | Entry |
| `XREVRANGE key + - COUNT n` | Xem n entry mới nhất còn lưu | Entry |
| `CLIENT LIST` | Xem kết nối Redis (khác consumer logic) | Network/client connection |
| `INFO replication`, `INFO memory` | Kiểm tra ngữ cảnh server khi có lỗi dữ liệu/độ trễ | Server |

Mỗi lệnh có giá thành khác nhau. `XINFO STREAM ... FULL COUNT 0` và `XRANGE key - +` trên Stream lớn có nguy cơ trả lượng dữ liệu khổng lồ; không dùng làm metric scrape theo chu kỳ.

## 12. XINFO và sự khác biệt phiên bản/giao thức

### 12.1. Cú pháp lệnh nên thuộc phần hợp đồng ổn định

```redis
XINFO HELP
XINFO STREAM demo:stream:xinfo:orders
XINFO GROUPS demo:stream:xinfo:orders
XINFO CONSUMERS demo:stream:xinfo:orders billing
```

`XINFO HELP` có thể dùng để xem các nhánh cú pháp server hỗ trợ. Không nên dùng một trường vừa được bổ sung ở Redis mới như thể có sẵn trên mọi deployment.

### 12.2. Metadata qua RESP2 và RESP3

Một phản hồi metadata có thể được hiển thị như:

```text
RESP2 (mô hình minh họa):
["length", 4, "groups", 2, "last-generated-id", "179...-0", ...]

RESP3 / client đã chuyển đổi (mô hình minh họa):
{
  "length": 4,
  "groups": 2,
  "last-generated-id": "179...-0"
}
```

Đây là **biểu diễn minh họa về cấu trúc**, không phải output chính xác cố định từ mọi client. Thư viện có thể tự chuyển danh sách cặp thành map, giữ mảng thô hoặc trả một object chuyên dụng.

Khi viết parser:

- Truy cập trường **theo tên**, không suy ra “giá trị thứ 5 luôn là lag”.
- Chấp nhận field **không xuất hiện** trên server cũ.
- Phân biệt số nguyên, chuỗi Stream ID, null và danh sách lồng nhau.
- Không tự gán `0` khi `lag`/`entries-read` là null.
- Test tích hợp với **phiên bản Redis và driver thực tế** của dịch vụ.

### 12.3. Error cases

`XINFO STREAM key` thường báo lỗi nếu key không tồn tại; khác với `XLEN key` vốn trả `0` cho key không tồn tại. Với key có kiểu không phải Stream, lệnh có thể báo `WRONGTYPE` hoặc lỗi lệnh tương ứng.

`XINFO CONSUMERS key group` yêu cầu group tồn tại; nếu group không có, Redis báo lỗi. Do đó, một hệ thống giám sát cần phân biệt:

1. Key không tồn tại.
2. Key có kiểu khác Stream.
3. Stream tồn tại nhưng group chưa được tạo.
4. Group tồn tại nhưng chưa ghi nhận consumer.
5. Group có consumer nhưng các chỉ số tiến độ cần điều tra.

Không gộp tất cả những trường hợp trên thành thông điệp “không có sự kiện”.

## 13. Java: đọc XINFO qua Spring Data Redis

Trong dự án Java, có thể dùng client như Jedis hoặc Lettuce thông qua Spring Data Redis. Các phiên bản thư viện có API chuyên dụng để lấy thông tin Stream, nhưng tên class/kiểu trả về khác nhau. Ví dụ dưới đây dùng **lệnh Redis trực tiếp ở mức connection**, nhằm minh họa một cách gọi chung khi driver hỗ trợ `execute`.

Giả định dự án đã cấu hình `StringRedisTemplate`, Redis hỗ trợ `XINFO` và người dùng Redis có ACL đọc các key liên quan.

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisStreamInspector {
    private final StringRedisTemplate redis;

    public RedisStreamInspector(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private Object xinfo(String... arguments) {
        byte[][] args = Arrays.stream(arguments)
            .map(RedisStreamInspector::utf8)
            .toArray(byte[][]::new);

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute("XINFO", args)
        );
    }

    public Object stream(String key) {
        return xinfo("STREAM", key);
    }

    public Object groups(String key) {
        return xinfo("GROUPS", key);
    }

    public Object consumers(String key, String group) {
        return xinfo("CONSUMERS", key, group);
    }

    public Object streamFull(String key, int count) {
        if (count < 1 || count > 100) {
            throw new IllegalArgumentException("Use a bounded diagnostic COUNT");
        }
        return xinfo("STREAM", key, "FULL", "COUNT", Integer.toString(count));
    }
}
```

Sử dụng trong môi trường thử nghiệm:

```java
RedisStreamInspector inspector = new RedisStreamInspector(stringRedisTemplate);

Object streamInfo = inspector.stream("demo:stream:xinfo:orders");
Object groupInfo = inspector.groups("demo:stream:xinfo:orders");
Object consumerInfo = inspector.consumers("demo:stream:xinfo:orders", "billing");
Object details = inspector.streamFull("demo:stream:xinfo:orders", 3);
```

`stringRedisTemplate` ở đây là bean hoặc biến do ứng dụng Spring cấp, không phải một chương trình `main` độc lập.

**Quan trọng:** `Object` được dùng có chủ đích. Phản hồi `XINFO` có thể là cấu trúc lồng nhau (danh sách, map, byte array, số nguyên) tùy phiên bản Redis, chế độ RESP và cách driver giải mã. Trong ứng dụng thật, cần chuyển phản hồi về **DTO có tên trường** sau khi kiểm thử loại dữ liệu thực tế, thay vì ép trực tiếp thành `Map<String, Long>`.

### 13.1. DTO cho metrics nên phản ánh tính không xác định

Ví dụ một DTO quản lý trạng thái group:

```java
public record StreamGroupStatus(
    String streamKey,
    String groupName,
    long consumers,
    long pending,
    String lastDeliveredId,
    Long lag,           // null khi Redis không xác định được
    Long entriesRead,   // null khi không có hoặc không xác định được
    long observedAtEpochMillis
) {}
```

Hai trường `lag` và `entriesRead` dùng `Long` (nullable), thay vì `long`, để biểu thị rõ trường hợp không có dữ liệu. Nếu parser nhận giá trị null, phải giữ nguyên **unknown**; không biến nó thành “đã xử lý hết”.

Khi trả kết quả cho API, có thể kèm trạng thái:

```text
group = billing
pending = 18
lag = unknown
status = needs-investigation
```

Trạng thái `needs-investigation` là **kết luận của hệ thống giám sát**, không phải giá trị Redis tự trả về.

### 13.2. Không dùng XINFO thay cho health check ứng dụng

Trên Java service, hãy đo thêm:

- Thời gian xử lý message và tỷ lệ ACK thành công/thất bại.
- Số lỗi gọi downstream và số lần retry.
- Thời điểm heartbeat gần nhất của worker.
- Độ trễ nhận entry mới so với thời điểm phát event.
- Số message xử lý trùng và số lỗi idempotency.

Những dữ liệu này bổ sung cho `XINFO CONSUMERS` vì Redis không biết side effect trong database hoặc dịch vụ ngoài đã hoàn tất hay chưa.

## 14. Thiết kế dashboard và cảnh báo

### 14.1. Tần suất quan sát

`XINFO` có thể được gọi theo chu kỳ, nhưng phải cân nhắc số Stream, số group/consumer và tải Redis. Không đặt truy vấn `FULL` lớn vào đường xử lý HTTP nóng. Với hệ thống có hàng nghìn Stream/consumer, nên có collector có giới hạn concurrency, timeout và backoff khi Redis chậm.

Các metric gợi ý:

| Metric | Nguồn | Hình thức theo dõi |
| --- | --- | --- |
| Stream length | `XINFO STREAM length` hoặc `XLEN` | Đường biểu diễn entry còn giữ |
| Số group | `XINFO STREAM groups` | Thay đổi cấu hình group |
| Group pending | `XINFO GROUPS pending` | Backlog đã giao/chưa ACK |
| Group lag | `XINFO GROUPS lag` | Backlog chưa giao; giữ trạng thái unknown nếu null |
| Số consumer group | `XINFO GROUPS consumers` | Biến động tên consumer |
| Pending theo consumer | `XINFO CONSUMERS pending` | Phân bố công việc |
| Idle/inactive | `XINFO CONSUMERS` | Dấu hiệu hoạt động, kèm điều kiện ngữ cảnh |
| Độ tuổi pending lớn nhất | `XPENDING` chi tiết | Nguy cơ xử lý treo |
| Tốc độ ghi/ACK và tỷ lệ lỗi | Metrics ứng dụng | Đánh giá khả năng bắt kịp và hoàn tất |

### 14.2. Cảnh báo nên xét nhiều tín hiệu

Một cảnh báo có ích không nên chỉ dựa vào `pending > 0` hoặc `idle > 60000`. Ví dụ:

```text
Group "billing" cần điều tra khi:
  pending tăng liên tục trong một khoảng thời gian đáng kể
  AND nhiều entry có idle vượt ngưỡng xử lý dự kiến
  AND telemetry ứng dụng cho thấy ACK hoặc throughput giảm
```

Ngưỡng cảnh báo phải được hiệu chỉnh theo workload, SLO và độ dài tác vụ. Một job hợp lệ chạy 20 phút không thể dùng cùng ngưỡng với job bình thường xử lý trong 50 mili giây.

Nếu lag là null, collector nên ghi nhận `lag_known = false` (hoặc biểu diễn tương đương) thay vì xuất metric lag bằng 0. Điều này tránh dashboard báo “xanh” giả.

### 14.3. Tránh cardinality quá cao trong hệ thống metrics

Nếu xuất mỗi Stream ID hoặc mỗi message ID làm label metric, hệ thống quan sát có thể tạo hàng triệu time series. Nên giới hạn label theo service, tên group và partition được quản lý; khi cần điều tra ID cụ thể, dùng log/trace có kiểm soát thay vì đẩy tất cả ID vào nhãn metric.

## 15. Lỗi phổ biến khi diễn giải XINFO

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| `length` là số message chưa xử lý | Dashboard backlog sai | Length là entry còn lưu; xem thêm lag/pending |
| `pending = 0` nghĩa group đã nhận hết | Có thể còn lag chưa giao | Quan sát `lag` và last-delivered-id |
| `lag = 0` nghĩa mọi side effect hoàn tất | Có thể vẫn pending | Xem `pending` và ACK nghiệp vụ |
| `lag = null` bị biến thành `0` | Bỏ qua tình trạng không xác định | Giữ unknown, điều tra trim/cursor |
| `last-delivered-id` là last-ACK ID | Sai tiến độ xử lý | ID giao khác trạng thái ACK |
| `consumers` là số worker đang sống | Báo nhầm capacity | Consumer là metadata logic |
| `idle` là thời gian CPU idle | Kết luận worker bị treo sai | Đây là khoảng thời gian theo tương tác Redis |
| `idle` không đổi ngữ nghĩa khi nâng Redis | Cảnh báo thay đổi bất ngờ | Redis 7.2 đổi ngữ nghĩa; có `inactive` |
| Pending entry idle = consumer idle | Nhầm tuổi job với hoạt động worker | Dùng `XPENDING` cho tuổi entry |
| `XACK` xóa entry log | Tưởng storage tự giải phóng | ACK gỡ PEL, retention xử lý riêng |
| `XINFO STREAM FULL` an toàn ở mọi kích thước | Response lớn, độ trễ và lộ payload | Dùng COUNT nhỏ, không dùng COUNT 0 thường xuyên |
| `XINFO CONSUMERS` trả rỗng là Stream rỗng | Nhầm consumer chưa khởi tạo với không có entry | Kiểm tra `XLEN`, group tồn tại và hoạt động đọc |
| Dùng chênh lệch numeric Stream ID để tính lag | Kết quả sai do ID không liên tục | Dùng trường lag khi Redis xác định được |
| Dùng dữ liệu XINFO replica coi như trạng thái mới nhất | Có thể trễ replication | Chọn nguồn đọc theo yêu cầu nhất quán |
| Tin rằng XINFO có thể xác nhận đã giao dịch DB thành công | Sai trách nhiệm | Kết hợp idempotency và telemetry nghiệp vụ |

## 16. Thực hành Redis CLI có kết quả kỳ vọng

Chỉ thao tác trên key demo. Các ID `XADD` tự sinh **khác nhau giữa các lần chạy**; vì vậy hãy kiểm tra các chỉ số bất biến thay vì so sánh ID cứng.

### Bài 1. XINFO STREAM trước và sau ghi

```redis
DEL demo:stream:xinfo:lab:basic
XADD demo:stream:xinfo:lab:basic * type A
XADD demo:stream:xinfo:lab:basic * type B
XINFO STREAM demo:stream:xinfo:lab:basic
XLEN demo:stream:xinfo:lab:basic
```

**Kỳ vọng:** `length = 2`, `XLEN = 2`; có `first-entry` và `last-entry` với ID tăng dần. Không dự đoán ID theo thời gian hiện tại.

### Bài 2. Quan sát group chưa đọc

```redis
DEL demo:stream:xinfo:lab:group
XADD demo:stream:xinfo:lab:group * type A
XADD demo:stream:xinfo:lab:group * type B
XADD demo:stream:xinfo:lab:group * type C
XGROUP CREATE demo:stream:xinfo:lab:group lab-group 0
XINFO GROUPS demo:stream:xinfo:lab:group
```

**Kỳ vọng:** group `lab-group` có `pending = 0` và chưa được giao ba entry. Trên Redis hỗ trợ tính lag ở tình huống này, `lag` thường bằng **3**; trên phiên bản không hỗ trợ, trường có thể không xuất hiện.

### Bài 3. Giao hai entry và quan sát pending

```redis
XREADGROUP GROUP lab-group worker-a COUNT 2 STREAMS demo:stream:xinfo:lab:group >
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
XPENDING demo:stream:xinfo:lab:group lab-group
```

**Kỳ vọng:** hai entry đã giao, group có `pending = 2`, consumer `worker-a` có `pending = 2`. Nếu lag được Redis xác định, còn khoảng **1** entry chưa giao. Lưu lại ID thực tế của entry đầu tiên.

### Bài 4. ACK một entry và đối chiếu metric

Thay `<id-entry-dau>` bằng ID thực tế do `XREADGROUP` ở Bài 3 trả về:

```text
XACK demo:stream:xinfo:lab:group lab-group <id-entry-dau>
```

Sau khi chạy lệnh đã thay ID:

```redis
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
XLEN demo:stream:xinfo:lab:group
```

**Kỳ vọng:** `pending` từ 2 giảm xuống **1**; `XLEN` vẫn **3** vì ACK không xóa entry. Lag chưa giao không thay đổi chỉ vì ACK.

### Bài 5. Tạo consumer thứ hai

```redis
XREADGROUP GROUP lab-group worker-b COUNT 1 STREAMS demo:stream:xinfo:lab:group >
XINFO GROUPS demo:stream:xinfo:lab:group
XINFO CONSUMERS demo:stream:xinfo:lab:group lab-group
```

**Kỳ vọng:** group ghi nhận **hai tên consumer** là `worker-a` và `worker-b`. Nếu chưa ACK thêm, group pending là **2**: một entry còn lại ở `worker-a` và một entry mới ở `worker-b`. Lag có thể về 0 nếu ba entry đã được giao hết.

### Bài 6. FULL có giới hạn

```redis
XINFO STREAM demo:stream:xinfo:lab:group FULL COUNT 2
```

**Kỳ vọng:** dữ liệu mở rộng bao gồm metadata Stream/group và một phần entry/pending theo COUNT; cấu trúc chi tiết phụ thuộc phiên bản Redis và RESP. Tránh đổi thành `COUNT 0` trên Stream có dữ liệu thật lớn.

### Bài 7. Group tạo ở cuối

```redis
XGROUP CREATE demo:stream:xinfo:lab:group future-only $
XINFO GROUPS demo:stream:xinfo:lab:group
```

**Kỳ vọng:** group `future-only` bắt đầu ở cuối Stream đang có, không tự nhận backlog cũ qua `XREADGROUP ... >`. Số pending ban đầu bằng 0. Phân tích vì sao cùng có pending 0 nhưng không thể kết luận group `future-only` tương đương `lab-group`.

### Bài 8. Xử lý group/key không tồn tại

```redis
XINFO STREAM demo:stream:xinfo:lab:not-exist
XINFO CONSUMERS demo:stream:xinfo:lab:group missing-group
```

**Kỳ vọng:** Redis báo lỗi thích hợp cho key hoặc group không tồn tại. Không diễn giải lỗi thành `pending = 0`.

### Bài 9. So sánh metadata với entry còn lưu

Tạo Stream riêng để tránh ảnh hưởng bài lab group:

```redis
DEL demo:stream:xinfo:lab:trim
XADD demo:stream:xinfo:lab:trim * type A
XADD demo:stream:xinfo:lab:trim * type B
XADD demo:stream:xinfo:lab:trim * type C
XTRIM demo:stream:xinfo:lab:trim MAXLEN = 1
XINFO STREAM demo:stream:xinfo:lab:trim
XRANGE demo:stream:xinfo:lab:trim - +
```

**Kỳ vọng:** Stream chỉ còn một entry sau trim chính xác. `length` là **1**; trên phiên bản hỗ trợ, `entries-added` có thể vẫn phản ánh tổng số entry từng được thêm vào Stream. `last-generated-id` không phải phép đếm entry còn lại.

## 17. Bài tập tình huống: vận hành nhóm xử lý thanh toán

Một nền tảng thương mại điện tử có:

```text
Stream key: prod:shop:orders:events
Group:      payment-workers
Consumers:  pay-01, pay-02, pay-03
```

Dashboard thu được một snapshot minh họa:

| Thước đo | Giá trị |
| --- | ---: |
| Stream length | 50.000 |
| Group consumers | 3 |
| Group pending | 2.500 |
| Group lag | 0 |
| `pay-01 pending` | 2.300 |
| `pay-02 pending` | 100 |
| `pay-03 pending` | 100 |

**Phân tích:** Group đã được giao các entry mới nhất theo trạng thái mà Redis tính được (`lag = 0`), nhưng vẫn còn **2.500 entry đã giao chưa ACK**. Pending dồn vào `pay-01` cho thấy cần điều tra phân phối công việc và khả năng xử lý của consumer này. Không thể kết luận chỉ từ các con số rằng `pay-01` đã chết hay toàn bộ 2.300 message đã thất bại.

Quy trình chẩn đoán đề xuất:

1. Gọi `XINFO CONSUMERS prod:shop:orders:events payment-workers` để xem `pending`, `idle`, `inactive` theo consumer.
2. Gọi `XPENDING prod:shop:orders:events payment-workers - + 10` và có thể lọc theo consumer để xem tuổi pending.
3. Đối chiếu heartbeat/process health của `pay-01` và tỷ lệ ACK trong ứng dụng.
4. Nếu xác định worker đã ngừng và job có thể xử lý lại, áp dụng cơ chế claim/retry đã được thiết kế, không tự ACK hàng loạt.
5. Xem xét retention: payload của pending entry có còn trong log không? Nếu Stream trim quá mạnh, việc retry có thể gặp entry không còn payload.

### Câu hỏi mở rộng

- Nếu ngày hôm sau `lag = null`, có nên hiển thị `0` không? Vì sao?
- Nếu `pending = 0` nhưng `lag = 8.000`, vấn đề khác gì snapshot trên?
- Nếu một consumer có `idle` thấp nhưng `pending` rất lớn, những kịch bản nào có thể giải thích?
- Khi nâng Redis từ bản cũ lên 7.2+, cách giải thích trường `idle` thay đổi thế nào?
- Nếu group đã ACK hết nhưng `length` vẫn 50.000, Redis có tự xóa các entry đó không?

## 18. Checklist trước khi đưa XINFO vào vận hành

1. **Xác định đúng phạm vi:** Stream metadata, group metadata hay consumer metadata?
2. **Không đánh đồng chỉ số:** `length`, `lag`, `pending` và `last-delivered-id` mô tả những trạng thái khác nhau.
3. **Xử lý unknown:** `lag` hoặc `entries-read` có thể vắng mặt/null; không biến thành 0.
4. **Kiểm tra phiên bản:** Redis 7.0 bổ sung lag/entries-read; Redis 7.2 thay đổi ý nghĩa idle và có inactive.
5. **Phân biệt consumer logic và network client:** `XINFO CONSUMERS` không thay `CLIENT LIST` hoặc health check.
6. **Đọc có giới hạn:** tránh `FULL COUNT 0` và `XRANGE - +` trên Stream lớn.
7. **Bảo vệ payload:** `first-entry`, `last-entry` và chế độ FULL có thể đưa thông tin nhạy cảm ra log.
8. **Quan sát PEL chi tiết khi cần:** `XPENDING` giúp tìm ID/tuổi pending, không chỉ số tổng.
9. **Không tự ACK/claim khi chỉ điều tra:** thao tác khắc phục cần idempotency và chính sách retry rõ.
10. **Nhớ retention:** ACK không xóa log; trim có thể làm pending mất payload.
11. **Đối chiếu telemetry ứng dụng:** Redis không biết kết quả side effect ở database/API bên ngoài.
12. **Thiết kế dashboard đúng:** có trạng thái unknown, ngưỡng theo SLO, không tạo label theo từng Stream ID.
13. **Kiểm soát quyền:** dùng Redis ACL, namespace và phân quyền theo môi trường; không cho phép đọc metadata/payload nhạy cảm tùy tiện.
14. **Xác thực readback từ Java:** parser cần hỗ trợ RESP2/RESP3, field mới và dữ liệu null theo driver cụ thể.

**Kết luận:** `XINFO STREAM` giúp nhìn **log**, `XINFO GROUPS` giúp nhìn **tiến độ giao và pending của group**, còn `XINFO CONSUMERS` giúp nhìn **metadata của từng consumer logic**. Kết hợp chúng với `XPENDING`, trạng thái ứng dụng và chính sách retention cho phép chẩn đoán Redis Streams đúng trọng tâm, tránh những kết luận sai như “lag bằng 0 là đã xử lý xong” hoặc “idle cao nghĩa là worker chết”. Đây là nền tảng quan sát cần thiết trước khi tối ưu và vận hành pipeline sự kiện Redis trong hệ thống Java.
