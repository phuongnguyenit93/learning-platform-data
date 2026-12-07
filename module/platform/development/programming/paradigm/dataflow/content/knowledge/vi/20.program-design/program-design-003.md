# Chọn hạt dữ liệu, khóa và ranh giới trạng thái

> **Ý chính:** Một chương trình dataflow cần xác định rõ đơn vị dữ liệu mà mỗi operator xử lý, khóa nào xác định các record thuộc cùng một thực thể hoặc nhóm, và state được giữ trong phạm vi nào. Hạt dữ liệu quyết định một lần xử lý có ý nghĩa gì; khóa quyết định record được ghép, phân vùng và cập nhật cùng nhau ra sao; ranh giới state quyết định dữ liệu tồn tại bao lâu, ai sở hữu nó và khi nào có thể xóa. Chọn sai một trong ba yếu tố có thể gây đếm trùng, mất thứ tự, state phình to hoặc kết quả nghiệp vụ sai.

Bài học thuộc chương **Thiết kế chương trình** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối thiết kế dữ liệu với đồ thị dataflow, pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và cách hiện thực bằng CompletableFuture hoặc Reactive Streams. Trọng tâm là phân biệt event identity với entity key và partition key, xác định grain theo nghiệp vụ, thiết kế state theo key/window, và bảo đảm vòng đời state phù hợp với ordering, replay và khả năng mở rộng.

## 1. Vì sao hạt dữ liệu, khóa và state phải được thiết kế cùng nhau?

Giả sử một hệ thống xử lý đơn hàng. Một đơn hàng có thể phát sinh nhiều sự kiện:

- `OrderCreated`: đơn hàng được tạo.
- `PaymentCaptured`: thanh toán được ghi nhận.
- `ItemPacked`: một mặt hàng được đóng gói.
- `OrderShipped`: đơn hàng được bàn giao vận chuyển.
- `OrderCancelled`: đơn hàng bị hủy.

Nếu chương trình xem mỗi message là một đơn hàng hoàn chỉnh, nó có thể đếm một đơn hàng nhiều lần. Nếu gom tất cả sự kiện theo `customerId`, state của nhiều đơn hàng khác nhau có thể bị trộn. Nếu giữ state vô thời hạn, bộ nhớ tăng theo số đơn hàng từng xuất hiện.

Một thiết kế có thể dùng các khóa khác nhau ở các bước:

~~~mermaid
flowchart LR
    S["Order events"] --> D["Deduplicate by eventId"]
    D --> O["Order lifecycle<br/>key: orderId"]
    O --> R["Revenue aggregate<br/>key: storeId + window"]
    R --> K["Sink"]
~~~

- `eventId` nhận diện một lần phát sinh để chống xử lý lặp.
- `orderId` nhận diện thực thể có vòng đời và state riêng.
- `(storeId, windowStart)` nhận diện nhóm doanh thu theo cửa hàng và cửa sổ thời gian.
- Partition key là quy tắc định tuyến các key logic tới task/worker thực thi.

Một pipeline có thể đổi khóa ở từng operator. Không có một key duy nhất phù hợp cho toàn bộ graph.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định grain phù hợp với ý nghĩa nghiệp vụ của từng record.
2. Phân biệt event ID, entity key, grouping key, join key, partition key và window key.
3. Chọn khóa ổn định, có semantics rõ và phù hợp với phân phối tải.
4. Thiết kế ranh giới state theo entity, operator hoặc window.
5. Quản lý state lifecycle, TTL, deduplication và late event.
6. Kiểm tra ordering, concurrency, cardinality và khả năng rescale trước khi triển khai.

## 2. Hạt dữ liệu (data grain) là gì?

**Data grain** là mức chi tiết mà một record đại diện. Nó trả lời câu hỏi: “Một dòng dữ liệu hoặc một event tương ứng với một đơn vị nghiệp vụ nào?”

Ví dụ trong hệ thống bán hàng:

| Grain | Một record đại diện cho | Trường nhận diện thường dùng |
| --- | --- | --- |
| Event grain | Một sự kiện xảy ra | `eventId` |
| Order grain | Một đơn hàng | `orderId` |
| Order-line grain | Một dòng hàng trong đơn | `orderId` + `lineId` |
| Payment grain | Một lần thanh toán/hoàn tiền | `paymentId` |
| Customer snapshot grain | Trạng thái khách hàng tại một thời điểm | `customerId` + snapshot version |
| Store-window grain | Tổng hợp của cửa hàng trong một window | `storeId` + `windowStart` |

Một record ở event grain không đồng nghĩa với một record ở entity grain. Một đơn hàng có thể tạo ra nhiều event; nhiều order-line có thể thuộc cùng một order.

### 2.1. Chọn grain từ câu hỏi nghiệp vụ

Hãy bắt đầu bằng câu hỏi mà downstream cần trả lời:

- Cần biết có bao nhiêu lần thanh toán thành công? Grain phù hợp là một payment event hoặc payment transaction.
- Cần biết mỗi đơn hàng đang ở trạng thái nào? Grain phù hợp là một order lifecycle.
- Cần biết mỗi cửa hàng thu được bao nhiêu tiền trong 5 phút? Grain đầu vào là payment/order event, grain đầu ra là store-window aggregate.
- Cần biết một sản phẩm được đặt bao nhiêu lần? Có thể cần order-line grain thay vì order grain.

Nếu chọn grain quá thô, có thể mất thông tin cần cho join hoặc audit. Nếu chọn grain quá mịn, số record, key và state có thể tăng mạnh.

### 2.2. Phân biệt event, command và snapshot

- **Event:** sự việc đã xảy ra, thường được biểu diễn như một fact bất biến.
- **Command:** yêu cầu hệ thống thực hiện một hành động; có thể được chấp nhận hoặc từ chối.
- **Snapshot:** trạng thái của một entity tại một thời điểm.

Ví dụ `PaymentCaptured` là event; `CapturePayment` là command; `OrderSnapshot(status=PAID)` là snapshot. Không nên coi ba loại này có cùng semantics khi deduplicate, replay hoặc cập nhật state.

### 2.3. Delta và snapshot

Một delta mô tả thay đổi, ví dụ `amount += 500`. Snapshot mô tả giá trị tại một thời điểm, ví dụ `balance = 1500`.

- Delta thường cần đúng thứ tự hoặc idempotency để không cộng hai lần.
- Snapshot có thể dùng version để bỏ qua bản cũ đến sau.
- Trộn delta với snapshot mà không có quy tắc version sẽ dễ làm state bị lùi hoặc tăng sai.

## 3. Phân biệt các loại khóa

Một hệ thống thường cần nhiều loại key. Chúng có thể trùng giá trị trong một trường hợp, nhưng không nên mặc định là một.

| Loại khóa | Câu hỏi trả lời | Ví dụ | Mục đích |
| --- | --- | --- | --- |
| **Event ID** | Đây có phải cùng một lần phát sinh không? | `evt-9001` | Deduplication, idempotency, replay |
| **Entity key** | Record thuộc về thực thể nào? | `order-42` | State machine và cập nhật entity |
| **Grouping key** | Những record nào cần tổng hợp cùng nhau? | `store-17` | Aggregate, count, sum |
| **Join key** | Hai stream ghép record theo thuộc tính nào? | `customer-8` | Join hai nguồn |
| **Partition key** | Record được định tuyến tới partition/task nào? | Hash của `orderId` | Phân phối dữ liệu |
| **Window key** | State thuộc entity và khoảng thời gian nào? | `(store-17, 10:00)` | Windowed aggregation |
| **Correlation ID** | Những thao tác nào thuộc cùng một workflow/request? | `checkout-abc` | Trace và theo dõi xuyên service |
| **Sequence/version** | Bản ghi này mới hơn hay đứng sau bản nào? | `version=12` | Ordering và loại stale update |

### 3.1. Event ID không phải entity key

Một đơn hàng có thể có nhiều event ID khác nhau:

~~~text
evt-1 -> order-42 -> OrderCreated
evt-2 -> order-42 -> PaymentCaptured
evt-3 -> order-42 -> OrderShipped
~~~

Nếu dùng `eventId` làm key cho order state, ba event sẽ đi tới ba state riêng và không thể cập nhật cùng vòng đời đơn hàng. Nếu dùng `orderId` để deduplicate event, các event hợp lệ khác nhau của cùng đơn hàng có thể bị xem nhầm là duplicate.

Cần giữ cả hai: event ID cho identity của event, entity key cho identity của state.

### 3.2. Grouping key không nhất thiết là entity key

Tổng hợp doanh thu theo `storeId` gom nhiều order khác nhau vào cùng một nhóm. Đây là grouping key, không phải identity của một order.

Một order có thể chuyển cửa hàng hoặc được phân bổ lại theo quy tắc nghiệp vụ. Nếu phép aggregate cần phản ánh điều đó, phải xác định event nào điều chỉnh group cũ và group mới.

### 3.3. Partition key không phải lúc nào cũng là business key

Partition key là lựa chọn triển khai để định tuyến. Nó thường được tạo từ entity/grouping key, nhưng có thể thêm shard hoặc salt để phân tải.

Ví dụ:
- Business key: `storeId`.
- Partition key cho aggregate thông thường: `storeId`.
- Partition key cho hot store đã salting: `(storeId, salt)`.
- Key cuối cùng để merge kết quả: `storeId`.

Khi thay đổi partition key, phải xem xét state migration, ordering và cách merge kết quả.

## 4. Tiêu chí chọn một khóa tốt

Một key nên đáp ứng các tiêu chí sau:

1. **Đúng semantics:** hai record cùng key thực sự cần chia sẻ state hoặc được xử lý cùng nhóm.
2. **Ổn định:** giá trị không thay đổi tùy cách serialize, locale hoặc thời điểm xử lý.
3. **Có tính xác định:** producer và consumer tính cùng một key từ cùng input.
4. **Đủ phân biệt:** không gộp các entity khác nhau ngoài ý muốn.
5. **Có thể chuẩn hóa:** quy tắc chữ hoa/thường, whitespace, timezone và encoding rõ ràng.
6. **Phân phối phù hợp:** tránh một key chiếm phần lớn tải nếu state có thể shard.
7. **Bảo vệ dữ liệu:** không đưa thông tin nhạy cảm trực tiếp vào log hoặc metric label.

### 4.1. Tránh key không ổn định

Không nên dùng:
- Object identity hoặc địa chỉ bộ nhớ.
- Giá trị random tạo lại ở mỗi lần retry.
- Timestamp hiện tại nếu nó không phải một phần của nghiệp vụ.
- Field có thể thay đổi như tên hiển thị hoặc địa chỉ.
- Hash mặc định của object mutable nếu hash phụ thuộc field có thể đổi.

Một key cần tái tạo được sau restart và replay. Nếu producer sinh key khác ở mỗi lần retry, hệ thống có thể coi cùng event là hai sự kiện riêng.

### 4.2. Chuẩn hóa trước khi partition

Ví dụ hai giá trị `Store-A` và `store-a` có thể là cùng một cửa hàng trong domain nhưng tạo hai partition khác nhau nếu không chuẩn hóa.

Nên xác định:
- Case sensitivity.
- Unicode normalization nếu nhận input đa ngôn ngữ.
- Whitespace và leading/trailing spaces.
- Canonical format của UUID hoặc mã định danh.
- Timezone và độ chính xác timestamp.
- Quy tắc xử lý null/empty.

Chuẩn hóa phải được thực hiện nhất quán ở tất cả producer, consumer và replay path.

## 5. Khóa ghép (composite key)

Khi một field không đủ xác định state, dùng composite key.

Ví dụ doanh thu theo cửa hàng và cửa sổ 5 phút:

~~~text
(storeId, windowStart)
~~~

Một đơn hàng có nhiều dòng hàng:

~~~text
(orderId, lineId)
~~~

Một lần thanh toán của khách hàng:

~~~text
(customerId, paymentId)
~~~

Composite key nên được biểu diễn bằng cấu trúc có field riêng, không ghép chuỗi tùy tiện.

Ví dụ chuỗi `customerId + "-" + paymentId` có thể mơ hồ nếu một thành phần chứa dấu `-`. Cấu trúc tuple/record giữ ranh giới field rõ ràng và hỗ trợ equality/hash nhất quán.

### 5.1. Chọn đúng thành phần

Mỗi thành phần phải có lý do nghiệp vụ hoặc kỹ thuật:

- Thêm `windowStart` nếu state tách theo từng cửa sổ.
- Thêm `tenantId` nếu ID chỉ duy nhất trong phạm vi tenant.
- Thêm `version` khi cần phân biệt phiên bản snapshot, nhưng không nên thêm version vào key của entity state nếu mục tiêu là cập nhật cùng entity.
- Thêm `salt` khi cần shard hot key và có bước merge sau.

Không thêm field chỉ vì nó có sẵn. Key quá chi tiết làm state bị chia nhỏ; key quá thô làm state của nhiều entity bị trộn.

## 6. Chọn grain theo phép xử lý

Mỗi operator có thể cần một grain khác nhau.

| Operator | Grain đầu vào | Grain/state đầu ra |
| --- | --- | --- |
| Parse/validate | Một message/event | Một record hợp lệ hoặc lỗi |
| Deduplicate | Một event | Một event ID đã được quan sát |
| Order lifecycle | Nhiều event của một order | Một state theo `orderId` |
| Join customer | Order và customer update | Record ghép theo `customerId` |
| Aggregate revenue | Payment/order events | Tổng theo `storeId` và window |
| Sink upsert | Snapshot/aggregate | Một bản ghi theo output key |

Đừng cố dùng cùng grain từ source đến sink. Các operator có thể đổi grain khi thực hiện map, flatMap, group, join hoặc aggregate; cần ghi rõ sự thay đổi đó trong graph.

### 6.1. Một-to-one, one-to-many và many-to-one

- **Map:** thường một input tạo một output.
- **FlatMap:** một input có thể tạo không, một hoặc nhiều output.
- **Group/Aggregate:** nhiều input tạo một kết quả theo key.
- **Join:** một input có thể ghép với nhiều record phía còn lại tùy cardinality.
- **Window:** một event có thể thuộc nhiều window nếu dùng sliding window.

Các phép này thay đổi multiplicity. Khi chọn grain, cần tính cả số output tiềm năng và cách deduplicate.

## 7. Ranh giới state là gì?

**State boundary** xác định dữ liệu nào được giữ cùng nhau, ai sở hữu state, phạm vi truy cập và điều kiện kết thúc vòng đời state.

Các phạm vi phổ biến:

| Loại state | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Record-local state** | Một lần xử lý record | Kết quả parse/validation |
| **Keyed state** | Một entity/group key | Trạng thái order theo `orderId` |
| **Window state** | Một key trong một time window | Tổng doanh thu store trong 5 phút |
| **Operator state** | Một subtask/operator | Offset phụ, cache hoặc danh sách partition |
| **Global/reference state** | Dữ liệu dùng chung trong graph hoặc service | Bảng mã quốc gia, cấu hình |
| **External state** | Hệ thống ngoài runtime | Database, object store, cache phân tán |

### 7.1. Record-local state

Dùng khi dữ liệu chỉ cần trong lúc xử lý một record và không cần tồn tại sau đó. Ví dụ parse JSON thành object rồi chuyển tiếp.

Record-local state không cần key partitioning hoặc TTL riêng, nhưng object vẫn cần bất biến hoặc không bị chia sẻ sai giữa các task.

### 7.2. Keyed state

Dùng khi các event cùng một entity/group cần cập nhật state chung. Ví dụ order lifecycle được key theo `orderId`.

Keyed state giúp runtime phân phối state theo key và khôi phục theo checkpoint. Cần bảo đảm mọi event cần cập nhật cùng state đều đến đúng owner.

### 7.3. Window state

Window state giới hạn aggregate theo cả key và khoảng thời gian. Ví dụ `(storeId, windowStart)`.

Window boundary, event time, watermark, allowed lateness và cleanup cùng quyết định state được giữ bao lâu. Nếu chỉ key theo `storeId` mà không có window hoặc quy tắc reset, state có thể tích lũy vô hạn.

### 7.4. Operator state và global state

Operator state thường gắn với một subtask, không nhất thiết chia theo entity key. Khi rescale, runtime cần phân phối lại operator state theo semantics của framework.

Global/reference state phù hợp với dữ liệu nhỏ, dùng chung và có version rõ ràng. Tránh biến một operator thành điểm nghẽn hoặc nơi mọi task tranh chấp một mutable object.

## 8. Đặt ranh giới state theo invariant nghiệp vụ

Một cách chọn state boundary tốt là xác định invariant cần bảo vệ.

Ví dụ:
- Mỗi `orderId` chỉ có một trạng thái hiện tại hợp lệ.
- Một `paymentId` chỉ được capture một lần.
- Tổng tiền của một cửa hàng trong một window bằng tổng các payment hợp lệ thuộc window đó.
- Một inventory item không được giảm dưới mức cho phép.

Sau đó hỏi: tất cả dữ liệu nào cần được phối hợp để bảo đảm invariant?

Nếu invariant là trạng thái order, state thường thuộc `orderId`. Nếu invariant là tổng doanh thu theo store-window, state thuộc `(storeId, window)`. Nếu invariant liên quan nhiều entity cùng lúc, cần transaction, coordination hoặc một mô hình consistency phù hợp; không thể chỉ chọn một key rồi mặc định mọi thứ trở nên atomic.

### 8.1. Tránh state boundary quá rộng

Một state toàn cục chứa mọi order có thể:
- Trở thành bottleneck.
- Khó scale ngang.
- Tăng lock contention.
- Làm checkpoint lớn.
- Tạo phạm vi lỗi rộng.

Hãy chia state theo key độc lập khi semantics cho phép. Tuy nhiên, không tách state nếu một invariant cần cập nhật nguyên tử qua nhiều key mà không có protocol phối hợp.

### 8.2. Tránh state boundary quá nhỏ

Nếu mỗi event ID có một state riêng nhưng nghiệp vụ cần tổng hợp theo orderId, state sẽ bị phân mảnh và không thể áp dụng chuyển trạng thái đúng.

Ranh giới state phải trùng với đơn vị mà các thao tác cần đọc/ghi cùng nhau.

## 9. State ownership và partitioning

Trong dataflow phân tán, keyed state thường có một owner logic tại một thời điểm. Partition key xác định task/subtask nhận event và sở hữu state.

~~~mermaid
flowchart LR
    E["Events"] --> P["Partition by orderId"]
    P --> A["Subtask 0<br/>orders A, D"]
    P --> B["Subtask 1<br/>orders B, E"]
    P --> C["Subtask 2<br/>orders C, F"]
    A --> SA["State for owned keys"]
    B --> SB["State for owned keys"]
    C --> SC["State for owned keys"]
~~~

Nếu một event của `order-42` được gửi đến subtask khác với state hiện tại, runtime cần route về owner hoặc chuyển state. Nếu hai worker cùng cập nhật state mà không có coordination, có thể tạo lost update hoặc race.

### 9.1. Logical key và physical partition

Logical key biểu diễn identity nghiệp vụ. Physical partition là vị trí thực thi. Runtime thường ánh xạ key sang key-group/partition rồi ánh xạ tiếp sang subtask.

Khi parallelism thay đổi, logical key vẫn giữ nguyên nhưng physical owner có thể đổi. Vì vậy:
- Không lưu worker ID như một phần của business key.
- Không giả định key luôn nằm trên cùng một máy.
- Dùng checkpoint/state migration khi rescale.
- Dùng routing version hoặc fencing khi chuyển ownership.

### 9.2. Một key có thể trở thành hot key

Key quá thô có thể gom nhiều dữ liệu vào một owner. Ví dụ `country=VN` có thể nhận gần như toàn bộ traffic của một thị trường.

Có thể dùng key ghép hoặc salting nếu phép tính có thể merge. Nhưng với state machine cần một thứ tự duy nhất cho entity, không được chia một entity thành nhiều owner tùy tiện.

## 10. Cardinality và chi phí state

Số key đang hoạt động ảnh hưởng trực tiếp đến memory và checkpoint.

Một ước lượng đơn giản:

\[
StateMemory \approx N_{\text{active keys}} \times S_{\text{average state}}
\]

Trong đó:
- \(N_{\text{active keys}}\) là số key còn state.
- \(S_{\text{average state}}\) là dung lượng state trung bình của mỗi key.

Nếu có 2 triệu customer key, mỗi state trung bình 600 bytes, phần payload state đã khoảng 1,2 GB, chưa tính index, object overhead, serialization, checkpoint buffer và bản sao.

Với window state, số tổ hợp có thể gần:

\[
N_{\text{active key-window}} \approx
N_{\text{active keys}} \times W_{\text{concurrent windows per key}}
\]

Đây là ước lượng lập kế hoạch, không phải công thức chính xác cho mọi engine. Sliding window, skew và metadata có thể làm state thực tế lớn hơn.

### 10.1. Cardinality thấp và cardinality cao

- Cardinality thấp có ít key nhưng mỗi key có thể nhận lượng lớn record, dễ hot key.
- Cardinality cao có nhiều key, có thể phân phối tải tốt hơn nhưng state metadata và checkpoint tăng.
- Key có cardinality cao nhưng chỉ xuất hiện một lần có thể không cần keyed state lâu dài.

Không nên chọn key chỉ để có nhiều partition. Hãy chọn theo invariant, sau đó đánh giá capacity.

## 11. Event ordering và cập nhật state

Cùng một entity có thể phát nhiều event. Thứ tự nhận ở consumer có thể khác thứ tự phát tại nguồn do network, retry, partition hoặc xử lý song song.

Ví dụ:
~~~text
OrderCreated(version=1)
PaymentCaptured(version=2)
OrderShipped(version=3)
~~~

Nếu `OrderShipped` đến trước `PaymentCaptured`, state machine cần quy tắc:
- Buffer event đến sớm khi thiếu dependency?
- Từ chối transition không hợp lệ?
- Dùng version/sequence để nhận biết stale event?
- Replay sau khi event còn thiếu đến?
- Cho phép trạng thái cuối cùng được tái dựng từ snapshot?

### 11.1. Sequence và version

Nếu nguồn có sequence tăng đơn điệu theo entity, dùng nó để phát hiện:
- Event trùng.
- Event đến sai thứ tự.
- Event bị thiếu.
- Snapshot cũ đến sau snapshot mới.

Không nên so sánh timestamp một cách tùy tiện nếu đồng hồ nguồn có thể lệch. Version/sequence do nguồn có thẩm quyền phát hành thường đáng tin cậy hơn cho ordering của entity.

### 11.2. Đồng bộ theo key

Một số runtime bảo đảm xử lý tuần tự các record trong một keyed partition ở một operator; một số ứng dụng có thể xử lý song song nhiều future cho cùng key. Cần hiểu guarantee của framework.

Nếu hai update cùng key chạy đồng thời, cần serialize, optimistic version check, atomic update hoặc transaction. Chỉ dùng `ConcurrentHashMap` không tự bảo đảm các chuyển trạng thái nghiệp vụ là atomic.

## 12. Event ID, idempotency và deduplication state

Event ID nên ổn định qua retry và replay. Deduplication state lưu những ID đã xử lý trong một khoảng thời gian.

Ví dụ:
- Event ID: `evt-9001`.
- Entity key: `order-42`.
- Idempotency key cho command thanh toán: `capture-order-42-attempt-1`.

Các câu hỏi cần trả lời:
- ID do producer hay consumer tạo?
- ID có duy nhất toàn hệ thống hay chỉ trong một tenant/source?
- Dedup state giữ trong bao lâu?
- Replay sau 30 ngày có thể gặp lại ID cũ không?
- Ghi dedup state và business state có được checkpoint/commit nhất quán không?

Nếu dedup TTL ngắn hơn replay horizon, event cũ có thể được áp dụng lại sau khi dedup state đã bị xóa. TTL phải phù hợp với thời gian retry, retention của log và chính sách replay.

## 13. Vòng đời state: tạo, cập nhật, hết hạn và xóa

Mỗi state cần lifecycle rõ:

1. **Create:** điều kiện nào tạo state?
2. **Update:** event nào được phép thay đổi state?
3. **Read:** operator nào được phép đọc?
4. **Expire:** điều kiện nào làm state không còn cần thiết?
5. **Cleanup:** runtime xóa state khi nào?
6. **Recover:** checkpoint/replay khôi phục state thế nào?

TTL có thể dựa trên thời gian processing, event time, inactivity hoặc quy tắc nghiệp vụ. Không phải mọi TTL đều tương đương.

### 13.1. TTL theo inactivity

Ví dụ session state được xóa sau 30 phút không có hoạt động. Cần xác định inactivity tính theo processing time hay event time, và event đến muộn có được mở lại session không.

### 13.2. TTL theo window/retention

Với window aggregate, cleanup thường gắn với watermark và allowed lateness. Với deduplication, TTL cần đủ dài để bao phủ retry/replay horizon.

TTL quá ngắn có thể làm mất state cần thiết. TTL quá dài làm tăng memory, checkpoint và chi phí recovery.

### 13.3. State cleanup không thay thế data retention

Xóa state runtime không nhất thiết xóa event log hoặc audit record. Hãy tách:
- State cần cho xử lý trực tuyến.
- Event history cần cho replay.
- Dữ liệu audit cần cho tuân thủ/nghiệp vụ.
- Cache có thể tái tạo từ nguồn khác.

## 14. Join key và ranh giới state của join

Join hai stream cần xác định:
- Join key: record nào có thể match?
- Cardinality: one-to-one, one-to-many hay many-to-many?
- Time bound: match trong khoảng thời gian nào?
- State retention: giữ record chưa match bao lâu?
- Late-data policy: event đến sau khi state đã cleanup xử lý ra sao?

Ví dụ join `PaymentCaptured` với `OrderCreated` theo `orderId`. Nếu giữ mọi order chưa có payment vô thời hạn, state tăng mãi. Có thể giới hạn join trong 24 giờ theo event time nếu nghiệp vụ cho phép, rồi chuyển unmatched record sang luồng xử lý ngoại lệ.

Join key phải phản ánh cùng identity ở cả hai stream. Không nên join theo tên hiển thị hoặc field có thể thay đổi nếu có ID ổn định.

### 14.1. Composite join key

Nếu ID chỉ duy nhất trong tenant, join key nên là `(tenantId, orderId)`. Nếu chỉ dùng `orderId`, hai tenant có cùng ID có thể bị ghép nhầm.

### 14.2. Join skew

Một key có nhiều record ở cả hai phía có thể tạo số cặp kết quả rất lớn. Cần theo dõi cardinality per key, join output/input ratio và state size; cân nhắc pre-aggregation, salting hoặc giới hạn thời gian khi semantics cho phép.

## 15. Thiết kế state cho các phép aggregate

Chọn grouping key và state theo kết quả cần tính.

| Phép tính | Key/state cần giữ | Lưu ý |
| --- | --- | --- |
| Count theo cửa hàng | `storeId` hoặc `storeId + window` | Deduplicate event nếu retry có thể lặp |
| Sum doanh thu | `storeId + window` | Xác định refund/correction |
| Average giá trị đơn | Sum + count | Không lấy trung bình các average partial không trọng số |
| Min/max | Current min/max và metadata cần thiết | Late correction có thể cần cấu trúc bổ sung |
| Distinct customer count | Set/sketch theo group | Exact set có thể rất tốn state |
| Top-K sản phẩm | Candidate structure theo group | Cần merge semantics và xử lý cập nhật |
| Inventory balance | Product/warehouse key | Cần ordering/version và invariant tồn kho |

Không phải aggregate nào cũng chỉ cần một scalar. Nếu cần retract/correction khi event cũ thay đổi, có thể cần giữ thêm contribution theo event ID hoặc dùng cấu trúc hỗ trợ xóa phần tử.

## 16. Quy trình thiết kế key và state boundary

1. **Mô tả output:** downstream cần một event, một entity snapshot hay một aggregate?
2. **Xác định grain:** mỗi record đại diện cho event, entity, line item hay window result?
3. **Chọn identity:** event ID, entity ID và correlation ID có vai trò riêng.
4. **Nêu invariant:** dữ liệu nào phải được cập nhật cùng nhau?
5. **Chọn state key:** entity key, grouping key hoặc composite window key.
6. **Chọn partition strategy:** hash/range/salt và owner logic.
7. **Định nghĩa ordering:** sequence, version, timestamp và concurrent update.
8. **Định nghĩa lifecycle:** create/update/expire/cleanup/recover.
9. **Ước lượng capacity:** active key, state size, window count và skew.
10. **Thiết kế replay/dedup:** event ID, idempotency và TTL.
11. **Kiểm thử:** duplicate, out-of-order, late event, restart và rescale.
12. **Quan sát:** key cardinality, state size, hot key, cleanup lag và checkpoint size.

Mỗi operator stateful nên ghi rõ key schema, state schema, owner, retention, update semantics và migration plan. Đây là hợp đồng giúp người khác hiểu state được quản lý thế nào.

## 17. Java: mô hình hóa key và state bằng type riêng

Ví dụ Java 17 dưới đây minh họa một luồng aggregate doanh thu theo cửa hàng và cửa sổ 5 phút. Event ID dùng cho deduplication; store ID và window start tạo aggregate key.

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record EventId(String value) {}
record OrderId(String value) {}
record StoreId(String value) {}

record OrderPaid(
    EventId eventId,
    OrderId orderId,
    StoreId storeId,
    Instant eventTime,
    long amountCents
) {}

record StoreWindowKey(StoreId storeId, Instant windowStart) {}

record RevenueState(long amountCents, long orderCount) {
    RevenueState add(long amount) {
        return new RevenueState(
            Math.addExact(amountCents, amount),
            Math.addExact(orderCount, 1)
        );
    }

    RevenueState merge(RevenueState other) {
        return new RevenueState(
            Math.addExact(amountCents, other.amountCents),
            Math.addExact(orderCount, other.orderCount)
        );
    }
}

class RevenueByStoreWindow {
    private final Set<EventId> seenEvents = new HashSet<>();
    private final Map<StoreWindowKey, RevenueState> totals =
        new HashMap<>();

    void accept(OrderPaid event) {
        if (!seenEvents.add(event.eventId())) {
            return; // duplicate event
        }

        Instant windowStart = floorToFiveMinutes(event.eventTime());
        StoreWindowKey key =
            new StoreWindowKey(event.storeId(), windowStart);

        totals.merge(
            key,
            new RevenueState(event.amountCents(), 1),
            RevenueState::merge
        );
    }

    private Instant floorToFiveMinutes(Instant time) {
        ZonedDateTime utc = time.atZone(ZoneOffset.UTC);
        int minute = (utc.getMinute() / 5) * 5;

        return utc.withMinute(minute)
            .withSecond(0)
            .withNano(0)
            .toInstant();
    }
}
~~~

Các quyết định được thể hiện trong type:
- `EventId` định danh event để deduplicate.
- `OrderId` định danh entity order.
- `StoreId` định danh nhóm aggregate.
- `StoreWindowKey` xác định state của một cửa hàng trong một window.
- `RevenueState` giữ sum và count để có thể merge partial result.

Đây là ví dụ trong một JVM để minh họa model. Production distributed runtime cần lưu dedup/state bền vững, TTL, checkpoint và source offset nhất quán; `HashSet`/`HashMap` cục bộ không tự cung cấp các bảo đảm đó. Nếu cùng event được nhận đồng thời, thao tác dedup và aggregate cần được xử lý atomic theo contract của runtime.

## 18. Các lỗi thiết kế thường gặp

### 18.1. Dùng event ID làm entity key

Mỗi event tạo state riêng, khiến các event cùng entity không cập nhật chung một lifecycle. Hãy giữ event ID cho dedup và entity ID cho keyed state.

### 18.2. Dùng entity key để deduplicate

Các event hợp lệ khác nhau của cùng entity bị loại nhầm. Dedup cần identity của lần phát sinh, không phải identity của entity.

### 18.3. Chọn key quá rộng

Dùng `country` cho state của từng customer làm nhiều customer bị trộn. Chọn key theo invariant cần bảo vệ.

### 18.4. Chọn key quá chi tiết

Thêm `eventId` vào key aggregate khiến mỗi event thành một group riêng, làm aggregate không gộp được và state tăng mạnh.

### 18.5. Dùng field có thể thay đổi

Dùng tên cửa hàng thay cho store ID khiến rename tạo key mới và state cũ bị bỏ lại. Dùng stable identifier và có migration khi business identity thực sự thay đổi.

### 18.6. Không giới hạn state lifecycle

Giữ dedup ID, session hoặc unmatched join record vô thời hạn làm state tăng liên tục. Đặt retention dựa trên retry horizon, lateness và nghiệp vụ.

### 18.7. Giả định cùng key tự bảo đảm ordering toàn cục

Partitioning có thể đưa cùng key về cùng owner, nhưng ordering còn phụ thuộc source, broker, runtime và concurrency. Cần sequence/version hoặc serialization phù hợp.

### 18.8. Dùng partition key để che vấn đề semantics

Thêm salt có thể tăng parallelism cho aggregate, nhưng nếu state machine cần một owner cho entity thì salting có thể phá vỡ invariant. Chỉ shard khi có bước merge hoặc coordination đúng.

## 19. Quan sát và kiểm thử

Các metric cần theo dõi:

- Active key count theo operator.
- State bytes/count theo subtask hoặc key-group.
- Key cardinality và top-K hot key.
- Duplicate event rate và dedup hit count.
- Out-of-order/stale version count.
- Window state count, oldest retained window và cleanup lag.
- Join unmatched count, join output/input ratio.
- Checkpoint size/duration và restore time.
- State migration bytes và rescale duration.
- Backpressure/queue depth theo operator.

Kiểm thử nên bao gồm:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Hai event khác nhau cùng entity key | Cùng state entity được cập nhật |
| Cùng event ID được gửi lại | Không áp dụng business update hai lần |
| Hai tenant có cùng local ID | Không ghép nhầm nếu composite key cần tenant |
| Event đến sai thứ tự | Version/sequence xử lý đúng |
| Event đến sau window end | Late-data policy đúng |
| Event đến sau TTL | Drop/side output/correction theo hợp đồng |
| Scale lên hoặc xuống | State được chuyển đúng owner |
| Restart từ checkpoint | State, dedup và source position nhất quán |
| Key nóng tăng đột biến | Có metric và cơ chế giảm skew |
| Schema/key normalization thay đổi | Có versioning và migration plan |

## 20. Bài thực hành: thiết kế state cho đơn hàng và doanh thu

Một hệ thống nhận các event:

~~~text
OrderCreated(orderId, customerId, storeId, eventId, eventTime)
PaymentCaptured(orderId, paymentId, amountCents, eventId, eventTime)
OrderShipped(orderId, shipmentId, eventId, eventTime)
PaymentRefunded(orderId, paymentId, refundCents, eventId, eventTime)
~~~

Yêu cầu:
- Theo dõi trạng thái vòng đời của từng order.
- Không áp dụng cùng event hai lần khi broker retry.
- Tổng hợp doanh thu thuần theo store trong cửa sổ 5 phút.
- Chấp nhận payment event đến muộn tối đa 10 phút.
- Có thể scale worker khi traffic tăng.

Hãy trả lời:

1. Grain của từng input record là gì?
2. Event ID, entity key và grouping key nên chọn thế nào?
3. State order lifecycle cần key nào?
4. Aggregate revenue cần composite key nào?
5. Refund được biểu diễn thành delta âm hay correction? Cần quy tắc gì?
6. Dedup state cần giữ trong bao lâu?
7. Cần version/sequence nào để xử lý `OrderShipped` đến trước `PaymentCaptured`?
8. Khi scale worker, state nào cần migration?
9. Metric nào phát hiện hot store và state tăng quá nhanh?

<details>
<summary>Gợi ý lời giải</summary>

Mỗi input là một domain event; event ID nhận diện lần phát sinh. Order lifecycle dùng `orderId` làm entity key. Nếu ID chỉ duy nhất trong tenant, dùng `(tenantId, orderId)`. Revenue aggregate dùng `(storeId, windowStart)`; refund cần được mô hình hóa rõ là một contribution âm hoặc một correction gắn với payment/refund ID để tránh trừ hai lần.

Dedup state cần bao phủ thời gian retry/replay mà hệ thống cam kết. Event ordering nên dùng sequence/version do nguồn phát hành; nếu không có, phải định nghĩa transition có thể chờ hoặc từ chối khi dependency chưa đến. Khi rescale, keyed order state, dedup state và window aggregate state phải được checkpoint/migrate theo semantics của runtime. Theo dõi active key count, state bytes, top store traffic, duplicate rate, late-event rate và checkpoint duration.

</details>

### Câu hỏi tự kiểm tra

1. **Grain trả lời câu hỏi gì?** Một record đại diện cho đơn vị nghiệp vụ nào.
2. **Event ID và entity key khác nhau thế nào?** Event ID nhận diện lần phát sinh; entity key nhận diện thực thể có state.
3. **Partition key có phải business key không?** Không nhất thiết; đó là quy tắc định tuyến vật lý.
4. **Khi nào cần composite key?** Khi state/group cần nhiều thành phần để định danh duy nhất, như tenant + entity hoặc entity + window.
5. **State boundary nên dựa vào đâu?** Invariant và dữ liệu cần được đọc/ghi cùng nhau.
6. **TTL cần dựa vào yếu tố nào?** Retry/replay horizon, lateness, inactivity và yêu cầu nghiệp vụ.
7. **Cùng key có bảo đảm thứ tự không?** Chỉ khi source/runtime/concurrency contract bảo đảm; cần sequence/version nếu thứ tự quan trọng.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Data grain** | Mức chi tiết mà một record đại diện |
| **Event ID** | Định danh duy nhất của một lần phát sinh |
| **Entity key** | Khóa nhận diện thực thể có state |
| **Grouping key** | Khóa gom record để aggregate |
| **Join key** | Thuộc tính dùng ghép hai luồng |
| **Partition key** | Khóa định tuyến record tới partition/task |
| **Window key** | Khóa entity kết hợp với khoảng thời gian |
| **Composite key** | Khóa gồm nhiều thành phần |
| **Keyed state** | State được quản lý theo key |
| **Operator state** | State thuộc một operator/subtask |
| **State boundary** | Phạm vi dữ liệu được quản lý cùng nhau |
| **Cardinality** | Số lượng key/giá trị phân biệt |
| **State TTL** | Chính sách hết hạn state |
| **Deduplication** | Loại bỏ lần xử lý lặp theo event identity |
| **State migration** | Chuyển state khi thay đổi owner/parallelism |
| **Sequence/version** | Thông tin xác định thứ tự hoặc phiên bản |

## 22. Kết luận

Chọn hạt dữ liệu, khóa và ranh giới state là quyết định nền tảng của thiết kế dataflow. Grain xác định record đại diện cho điều gì; event ID, entity key, grouping key, join key và partition key giải quyết các bài toán identity và routing khác nhau; state boundary xác định dữ liệu nào cần được giữ cùng nhau và trong bao lâu.

Hãy bắt đầu từ câu hỏi nghiệp vụ và invariant, sau đó chọn grain, key và state lifecycle. Đánh giá thêm cardinality, hot key, ordering, deduplication, late event, checkpoint và rescaling trước khi triển khai. Một thiết kế rõ ràng giúp pipeline giữ đúng semantics, kiểm soát chi phí state và mở rộng phân tán mà không trộn lẫn identity của event với identity của entity.
