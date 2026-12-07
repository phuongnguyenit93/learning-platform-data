# Gom nhóm theo khóa trong từng cửa sổ

Trong **dataflow programming**, dữ liệu thường được phân tích theo hai chiều: một chiều là **khóa (key)** xác định đối tượng hoặc nhóm nghiệp vụ, chiều còn lại là **cửa sổ thời gian (window)** xác định khoảng thời gian cần tổng hợp. Ví dụ, hệ thống IoT cần tính nhiệt độ trung bình của từng thiết bị trong mỗi phút; nền tảng thương mại điện tử cần đếm số đơn hàng của từng cửa hàng trong mỗi 5 phút; dịch vụ thanh toán cần tính tổng giao dịch của từng tài khoản theo từng giờ.

Thao tác này thường được gọi là **keyed window aggregation**: gán mỗi sự kiện vào một cửa sổ theo timestamp, xác định khóa của sự kiện, rồi duy trì trạng thái tổng hợp riêng cho từng cặp **(key, window)**.

Điểm quan trọng là trạng thái của thiết bị A trong cửa sổ 10:00–10:01 phải độc lập với trạng thái của thiết bị B trong cùng cửa sổ, và cũng độc lập với trạng thái của thiết bị A trong cửa sổ 10:01–10:02. Khi cửa sổ đủ điều kiện phát kết quả, pipeline xuất kết quả cho từng cặp khóa/cửa sổ theo chính sách đã định nghĩa.

## 1. Bài toán nhóm theo khóa trong cửa sổ

Giả sử cảm biến gửi sự kiện:

| Thiết bị | Event time | Nhiệt độ |
| --- | --- | ---: |
| sensor-A | 10:00:01 | 20°C |
| sensor-B | 10:00:02 | 30°C |
| sensor-A | 10:00:08 | 22°C |
| sensor-A | 10:00:12 | 24°C |
| sensor-B | 10:00:15 | 32°C |

Với tumbling window 10 giây, ta cần tính trung bình riêng cho từng thiết bị trong mỗi cửa sổ:

| Window | Key | Count | Sum | Average |
| --- | --- | ---: | ---: | ---: |
| 10:00:00–10:00:10 | sensor-A | 2 | 42 | 21°C |
| 10:00:00–10:00:10 | sensor-B | 1 | 30 | 30°C |
| 10:00:10–10:00:20 | sensor-A | 1 | 24 | 24°C |
| 10:00:10–10:00:20 | sensor-B | 1 | 32 | 32°C |

Nếu chỉ group theo key, hệ thống có thể gộp toàn bộ sự kiện của sensor-A từ mọi thời điểm thành một nhóm, làm mất ranh giới cửa sổ. Nếu chỉ group theo window, dữ liệu của sensor-A và sensor-B bị trộn trong cùng cửa sổ. Vì vậy, khóa tổng hợp thực tế là **cặp key và window**.

```mermaid
flowchart LR
    S["Event stream"] --> T["Assign window by event time"]
    T --> K["Extract key"]
    K --> G["Group by (key, window)"]
    G --> A["Aggregate state"]
    A --> O["Emit result per key/window"]
```

Trong nhiều streaming framework, thao tác `keyBy` và `window` được biểu diễn thành hai bước riêng. Về mặt logic, cả hai cùng xác định phạm vi state: mỗi key có state riêng, và mỗi window của key đó có một phần state tương ứng.

## 2. Khóa (key) xác định nhóm nghiệp vụ

Key là giá trị dùng để quyết định sự kiện nào thuộc cùng một nhóm. Key thường được trích từ payload:

- `deviceId` cho dữ liệu cảm biến.
- `customerId` cho hành vi khách hàng.
- `merchantId` cho giao dịch theo cửa hàng.
- `accountId` cho số dư hoặc hoạt động tài khoản.
- `productId` cho thống kê theo sản phẩm.
- `tenantId` cho hệ thống nhiều khách hàng.

Hai sự kiện có cùng key được đưa vào cùng phạm vi tổng hợp, miễn là chúng cũng thuộc cùng window và cùng phiên bản cấu hình xử lý.

### 2.1. Chọn key đúng

Key phải phản ánh câu hỏi nghiệp vụ. Ví dụ:

| Câu hỏi | Key phù hợp |
| --- | --- |
| Mỗi thiết bị có nhiệt độ trung bình bao nhiêu? | `deviceId` |
| Mỗi khách hàng tạo bao nhiêu đơn? | `customerId` |
| Mỗi cửa hàng có doanh thu bao nhiêu? | `storeId` |
| Mỗi tài khoản có bao nhiêu lần đăng nhập thất bại? | `accountId` |
| Mỗi API route có bao nhiêu request lỗi? | `routeId` |

Chọn key quá rộng làm các nhóm bị trộn; chọn key quá chi tiết có thể tạo quá nhiều nhóm, tăng cardinality và state. Ví dụ, dùng `eventId` làm key cho phép tổng hợp gần như mỗi sự kiện thành một nhóm riêng, thường không có ích cho báo cáo theo thiết bị hoặc khách hàng.

### 2.2. Key phải ổn định và có thể phân vùng

Trong hệ phân tán, key thường được dùng để quyết định partition hoặc worker sở hữu state. Cùng một key cần được định tuyến nhất quán đến nơi quản lý state tương ứng, nếu không hai worker có thể cập nhật hai bản state độc lập cho cùng một nhóm.

Key nên:

- Có kiểu dữ liệu và quy tắc chuẩn hóa rõ ràng.
- Không thay đổi tùy tiện giữa các sự kiện của cùng đối tượng.
- Có phân bố đủ tốt để tránh một partition quá nóng.
- Không chứa thông tin nhạy cảm nếu key xuất hiện trong log, metric hoặc tên state.
- Có quy tắc xử lý khi thiếu hoặc không hợp lệ.

### 2.3. Null key và dữ liệu không hợp lệ

Nếu `deviceId` bị thiếu, không nên âm thầm gom tất cả sự kiện đó vào một key chung như `null`, vì nhóm này có thể trở thành một hot key và tạo kết quả sai nghĩa. Các lựa chọn:

- Từ chối sự kiện nếu key là trường bắt buộc.
- Đưa sự kiện vào nhánh quarantine/dead-letter để kiểm tra.
- Dùng key thay thế có ý nghĩa nếu nghiệp vụ định nghĩa rõ.
- Ghi nhận missing-key metric và không đưa vào aggregate chính.

Không nên tạo key ngẫu nhiên cho mỗi sự kiện thiếu key nếu mục tiêu là tổng hợp; cách đó tránh gộp nhầm nhưng làm tăng cardinality và không cho kết quả nhóm có ý nghĩa.

## 3. Cửa sổ (window) xác định phạm vi thời gian

Window gom các sự kiện theo một khoảng thời gian. Loại window quyết định một sự kiện có thể thuộc một hay nhiều nhóm thời gian.

### 3.1. Tumbling window

Tumbling window có kích thước cố định, không chồng lấn. Ví dụ 10 giây:

```text
[10:00:00, 10:00:10)
[10:00:10, 10:00:20)
[10:00:20, 10:00:30)
```

Mỗi timestamp thuộc đúng một cửa sổ. Quy ước `[start, end)` bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc; sự kiện đúng 10:00:10 thuộc cửa sổ thứ hai.

Khi kết hợp với key, mỗi thiết bị có một aggregate riêng trong mỗi tumbling window:

```text
(sensor-A, 10:00:00–10:00:10)
(sensor-B, 10:00:00–10:00:10)
(sensor-A, 10:00:10–10:00:20)
(sensor-B, 10:00:10–10:00:20)
```

### 3.2. Sliding window

Sliding window có độ dài và bước trượt riêng. Ví dụ cửa sổ dài 10 giây, trượt mỗi 5 giây:

```text
[10:00:00, 10:00:10)
     [10:00:05, 10:00:15)
          [10:00:10, 10:00:20)
```

Một sự kiện có thể thuộc nhiều window. Vì vậy, mỗi key có thể có nhiều state window đang mở cùng lúc. Sliding window hữu ích khi cần thống kê gần đây liên tục, chẳng hạn trung bình trượt 10 giây được cập nhật mỗi 5 giây.

### 3.3. Session window

Session window nhóm sự kiện theo hoạt động của từng key. Một khoảng im lặng vượt ngưỡng gap sẽ kết thúc session.

Ví dụ với gap 5 phút:

```text
customer-A:
10:00:00 -- 10:02:00 -- 10:04:00       10:15:00
|----------- session 1 -----------|    | session 2 |
```

Session phải được xác định **theo từng key**. Hoạt động của customer-B không nên kéo dài session của customer-A. Sự kiện đến muộn có thể nối hai session hoặc làm thay đổi ranh giới session, tùy semantics và khả năng cập nhật của engine.

### 3.4. So sánh các loại window

| Loại window | Ranh giới | Một sự kiện thuộc bao nhiêu window? | Trường hợp dùng |
| --- | --- | --- | --- |
| Tumbling | Kích thước cố định, không chồng lấn | Một | Báo cáo theo phút/giờ |
| Sliding | Độ dài và bước trượt | Có thể nhiều | Trung bình trượt, giám sát gần đây |
| Session | Khoảng nghỉ giữa các sự kiện theo key | Một session tại thời điểm xác định; ranh giới có thể đổi khi late event đến | Phiên truy cập, phiên giao dịch |

Window type và key là hai chiều độc lập: cùng một loại window có thể dùng với nhiều key; cùng một key có thể có nhiều window đang hoạt động.

## 4. Định danh state bằng (key, window)

Về mặt logic, aggregate state được định danh bằng:

\[
\text{StateId}=(\text{key},\text{windowStart},\text{windowEnd})
\]

Với session window, có thể cần thêm session boundary hoặc session identifier vì thời điểm kết thúc có thể được mở rộng khi sự kiện mới đến.

Ví dụ:

```text
State(sensor-A, [10:00:00, 10:00:10))
State(sensor-B, [10:00:00, 10:00:10))
State(sensor-A, [10:00:10, 10:00:20))
```

Ba state này độc lập. Khi event `sensor-A` có event time 10:00:08 đến, chỉ state đầu tiên được cập nhật. Khi event `sensor-A` có event time 10:00:12 đến, state thứ ba được cập nhật.

### 4.1. Aggregate state cần lưu gì?

Với phép tính trung bình, không cần giữ toàn bộ sự kiện. Có thể duy trì:

\[
\text{count},\qquad \text{sum}
\]

Kết quả:

\[
\text{average}=\frac{\text{sum}}{\text{count}}
\]

Với các phép tính khác:

| Aggregate | State có thể cần |
| --- | --- |
| Count | Bộ đếm |
| Sum | Tổng tích lũy |
| Average | Count và sum (hoặc sum/count state tương đương) |
| Min/Max | Giá trị cực trị hiện tại |
| Variance | Count, sum và sum of squares hoặc thuật toán ổn định số |
| Distinct count chính xác | Tập các giá trị đã thấy, có thể tốn bộ nhớ lớn |
| Approximate distinct | Sketch như HyperLogLog |
| Top-K | Cấu trúc giữ K ứng viên và thông tin cập nhật |

State càng lớn thì chi phí memory, checkpoint và recovery càng cao. Nên ưu tiên aggregate có thể cập nhật tăng dần (incremental) thay vì giữ toàn bộ event nếu nghiệp vụ không yêu cầu truy vết từng bản ghi trong state.

### 4.2. Kết quả của mỗi key/window

Khi window được chốt theo trigger/watermark, runtime phát kết quả kèm định danh nhóm:

```json
{
  "key": "sensor-A",
  "windowStart": "2026-12-06T10:00:00Z",
  "windowEnd": "2026-12-06T10:00:10Z",
  "count": 2,
  "sum": 42.0,
  "average": 21.0
}
```

Kết quả nên chứa key và ranh giới window để downstream có thể ghi upsert, đối soát hoặc hiển thị đúng nhóm. Không nên chỉ phát mỗi giá trị average vì khi đó không còn biết nó thuộc thiết bị nào và khoảng thời gian nào.

## 5. Quy trình keyed window aggregation

Một pipeline tổng quát:

1. Nhận sự kiện và xác thực schema.
2. Đọc event timestamp theo time semantics đã chọn.
3. Trích xuất và chuẩn hóa key.
4. Gán sự kiện vào một hoặc nhiều window.
5. Tìm state tương ứng với từng cặp key/window.
6. Cập nhật aggregate state.
7. Dựa trên trigger/watermark để quyết định khi nào phát kết quả.
8. Giữ state thêm nếu cho phép late event; dọn state khi hết hạn.
9. Ghi kết quả cùng key và window boundary xuống sink.

```mermaid
flowchart TD
    E["Incoming event"] --> V["Validate / normalize"]
    V --> T["Read event timestamp"]
    T --> K["Extract key"]
    K --> W["Assign one or more windows"]
    W --> S["Lookup state by (key, window)"]
    S --> A["Update aggregate"]
    A --> R{"Trigger / watermark"}
    R -->|"Chưa phát"| S
    R -->|"Đủ điều kiện"| O["Emit keyed window result"]
    O --> L["Retain for lateness or clean state"]
```

Trong thực tế, state lookup và update phải an toàn khi có nhiều event cùng key được xử lý song song. Nhiều framework giải quyết bằng cách partition theo key và đảm bảo một key có một owner tại một thời điểm; cách cụ thể phụ thuộc runtime.

## 6. Event time, watermark và late events theo từng key

Keyed window thường cần event time nếu mục tiêu là tổng hợp theo thời điểm nghiệp vụ. Sự kiện có thể đến sai thứ tự; watermark giúp runtime ước lượng tiến độ event time.

Một chiến lược watermark đơn giản:

\[
W=\text{maxEventTimeObserved}-\text{allowedOutOfOrderness}
\]

Ví dụ max event time đã quan sát là 10:00:20 và cho phép lệch thứ tự 5 giây:

\[
W=10{:}00{:}15.
\]

Window kết thúc ở 10:00:10 có thể đủ điều kiện phát kết quả theo watermark strategy, tùy quy ước trigger của framework. Sự kiện event time 10:00:08 đến sau đó là late so với watermark.

### 6.1. Late event cập nhật đúng state nào?

Giả sử sự kiện `sensor-A` có event time 10:00:08 đến sau khi window 10:00:00–10:00:10 đã phát kết quả. Nếu state còn được giữ theo allowed lateness, runtime có thể cập nhật state của:

\[
(\text{sensor-A},[10{:}00{:}00,10{:}00{:}10))
\]

Nó không cập nhật state của sensor-B hoặc window kế tiếp. Nếu state đã bị dọn, sự kiện có thể bị drop, phát sang late-event stream hoặc được xử lý bằng cơ chế correction/recompute.

### 6.2. Allowed lateness và cleanup

Allowed lateness quy định state window được giữ thêm bao lâu sau khi watermark vượt qua ranh giới kết thúc. Thời gian giữ state là đánh đổi:

- Giữ lâu hơn: chấp nhận được nhiều sự kiện trễ hơn, nhưng tốn memory/state backend.
- Giữ ngắn hơn: giải phóng tài nguyên sớm, nhưng nhiều sự kiện trễ sẽ không thể cập nhật kết quả chính.

State cần được dọn theo **cả key lẫn window**. Nếu chỉ dọn window mà không dọn các key state của window đó, số key có thể tăng không giới hạn. Ngược lại, TTL quá ngắn có thể xóa state của key vẫn còn sự kiện hợp lệ đang đến.

### 6.3. Watermark nhiều partition

Nếu operator nhận dữ liệu từ nhiều input partition, mỗi partition có thể tiến triển event time khác nhau. Watermark tổng hợp thường bị chi phối bởi input chậm nhất còn hoạt động. Cần có idle-partition detection nếu một partition không phát dữ liệu; nhưng sự kiện cũ từ partition idle khi quay lại vẫn cần đi theo late-event policy.

## 7. Phân vùng theo key và thực thi phân tán

Để xử lý song song, hệ thống thường hash key để chọn partition:

\[
\text{partition}=\text{hash(key)}\bmod P
\]

Trong đó \(P\) là số partition logic. Mọi sự kiện cùng key được đưa đến cùng partition, nhờ vậy state của key có một owner logic và không cần đồng bộ chéo cho từng event.

```mermaid
flowchart TD
    I["Events"] --> H["Partition by hash(key)"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
    P0 --> W0["Worker 0: keyed state"]
    P1 --> W1["Worker 1: keyed state"]
    P2 --> W2["Worker 2: keyed state"]
    W0 --> O["Window results"]
    W1 --> O
    W2 --> O
```

Hash partitioning giúp giữ state theo key, nhưng không bảo đảm các partition có tải bằng nhau. Nếu một key nhận phần lớn dữ liệu, worker sở hữu key đó có thể trở thành bottleneck.

### 7.1. Key locality và state ownership

Khi key được định tuyến ổn định, worker có thể giữ aggregate state cục bộ. Điều này giảm trao đổi state giữa các máy. Khi rebalance hoặc scale out, partition có thể chuyển worker; runtime cần khôi phục state và checkpoint tương ứng trước khi tiếp tục xử lý.

Các yếu tố cần quản lý:

- Mapping key/partition/worker.
- Checkpoint state cho từng key/window.
- Offset hoặc vị trí đã xử lý của nguồn.
- Quy trình rebalance và phục hồi state.
- Tránh hai worker cùng cập nhật một state trong giai đoạn chuyển giao.

### 7.2. Hot key và data skew

Ví dụ một hệ thống theo dõi thiết bị có:

```text
sensor-A: 10.000 events/s
sensor-B:     20 events/s
sensor-C:     15 events/s
sensor-D:     10 events/s
```

Nếu hash partition đưa sensor-A vào worker 0, worker này có thể quá tải trong khi các worker khác còn rảnh. Đây là **hot key**.

Một số cách xử lý:

| Cách | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| Tăng partition | Phân phối nhiều key hơn trên nhiều worker | Không tách được một key duy nhất nếu key vẫn giữ nguyên |
| Key salting | Chia một hot key thành các sub-key | Cần bước merge partial aggregate |
| Two-stage aggregation | Tổng hợp cục bộ trước, sau đó gộp theo key gốc | Tăng stage và state trung gian |
| Separate hot-key path | Xử lý key nóng bằng tài nguyên riêng | Tăng độ phức tạp vận hành |
| Rate limit | Giới hạn tốc độ của nguồn nóng | Có thể làm trễ hoặc từ chối dữ liệu |

Nếu dùng salting, ví dụ `sensor-A#0`, `sensor-A#1`, các sub-key phải được gộp lại thành `sensor-A` cho cùng window trước khi phát kết quả cuối. Với sum/count, partial aggregate có thể gộp bằng cách cộng sum và count. Với min/max, lấy cực trị của các partial. Với distinct count hoặc percentile, cần thuật toán/sketch có phép merge phù hợp.

## 8. Cardinality và vòng đời state

Keyed window aggregation tạo state cho từng cặp key/window đang hoạt động. Số state gần đúng có thể tăng theo:

\[
\text{active state count}
\approx
\text{active keys}\times\text{active windows per key}.
\]

Với tumbling window, mỗi key thường chỉ có một vài window đang mở hoặc chờ cleanup. Với sliding window chồng lấn, một event có thể cập nhật nhiều window và số state đang hoạt động tăng lên. Với session window, số session phụ thuộc hoạt động và gap của từng key.

### 8.1. Những yếu tố làm state tăng

- Key cardinality cao, ví dụ key là user ID hoặc request ID.
- Window dài hoặc allowed lateness lớn.
- Sliding window có bước trượt nhỏ so với độ dài.
- Nhiều key chỉ xuất hiện một lần nhưng state không được dọn.
- Aggregate giữ toàn bộ event thay vì state tóm tắt.
- Session window có quá nhiều session chưa hết hạn.

### 8.2. TTL và cleanup

TTL (time-to-live) hoặc cleanup timer giúp xóa state không còn cần thiết. Cần xác định TTL dựa trên:

- Window end.
- Watermark và allowed lateness.
- Thời gian tối đa sự kiện có thể đến muộn.
- Yêu cầu replay/correction.
- Sink đã commit kết quả hay chưa.

TTL không nên được chọn chỉ dựa trên thời gian xử lý trung bình. Nếu nguồn có thể offline lâu rồi phát lại, cần quy định rõ dữ liệu vượt TTL sẽ bị drop, quarantine hay được recompute.

### 8.3. State backend và checkpoint

Trong pipeline lớn, state có thể nằm trong heap, embedded database hoặc state backend bền vững. Checkpoint thường lưu state cùng vị trí nguồn đã xử lý để phục hồi nhất quán. Khi thiết kế, cần quan tâm:

- Kích thước state theo key và window.
- Tốc độ đọc/ghi state.
- Chi phí snapshot/checkpoint.
- Thời gian restore khi worker restart.
- State schema evolution khi nâng cấp ứng dụng.
- Cơ chế cleanup và compaction.

State lớn có thể làm checkpoint chậm, tăng recovery time và ảnh hưởng thông lượng. Vì vậy, thiết kế aggregate state nhỏ gọn là một quyết định hiệu năng quan trọng.

## 9. Trigger và phát kết quả

Một window có thể phát kết quả theo nhiều thời điểm:

- **Event-time trigger:** khi watermark vượt mốc cần thiết.
- **Processing-time trigger:** phát định kỳ theo đồng hồ runtime.
- **Count trigger:** phát khi đủ số phần tử.
- **Early trigger:** phát kết quả tạm thời trước khi window hoàn tất.
- **Late trigger:** phát bản cập nhật khi late event đến.

Ví dụ dashboard có thể cần kết quả tạm mỗi 2 giây, rồi phát kết quả cuối khi watermark vượt window end. Khi late event đến trong allowed lateness, hệ thống có thể phát một bản cập nhật.

Sink cần hiểu semantics của kết quả:

| Kiểu phát | Yêu cầu sink |
| --- | --- |
| Append-only final result | Chỉ thêm một kết quả cuối cho mỗi key/window |
| Early + final | Phân biệt phiên bản tạm và phiên bản cuối |
| Update/retract | Hỗ trợ upsert hoặc xóa kết quả cũ rồi ghi kết quả mới |
| Late correction | Có khóa idempotent để tránh ghi correction trùng |

Một khóa ghi kết quả thường gồm `key + windowStart + windowEnd` và có thể thêm `revision` hoặc `triggerId`. Nếu sink chỉ hỗ trợ append, nhiều lần phát kết quả cho cùng key/window có thể tạo bản ghi trùng; downstream phải biết cách chọn phiên bản mới nhất.

## 10. Ví dụ Java: nhóm theo deviceId trong tumbling window

Ví dụ Java 17 dưới đây xử lý một danh sách sự kiện đã có timestamp. Mỗi sự kiện được gán vào tumbling window 10 giây theo event time, sau đó nhóm theo `deviceId` và window start để tính count, sum và average.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class KeyedWindowAggregationDemo {
    record SensorEvent(
            String eventId,
            String deviceId,
            Instant eventTime,
            double temperature
    ) {}

    record KeyWindow(String key, Instant windowStart) {}

    static final class Aggregate {
        private long count;
        private double sum;

        void add(double value) {
            count++;
            sum += value;
        }

        long count() {
            return count;
        }

        double sum() {
            return sum;
        }

        double average() {
            return count == 0 ? 0.0 : sum / count;
        }
    }

    static Instant tumblingWindowStart(
            Instant eventTime, long windowSeconds) {
        long start = Math.floorDiv(
                eventTime.getEpochSecond(), windowSeconds)
                * windowSeconds;
        return Instant.ofEpochSecond(start);
    }

    public static void main(String[] args) {
        List<SensorEvent> events = List.of(
                new SensorEvent("E1", "sensor-A",
                        Instant.parse("2026-12-06T10:00:01Z"), 20.0),
                new SensorEvent("E2", "sensor-B",
                        Instant.parse("2026-12-06T10:00:02Z"), 30.0),
                new SensorEvent("E3", "sensor-A",
                        Instant.parse("2026-12-06T10:00:08Z"), 22.0),
                new SensorEvent("E4", "sensor-A",
                        Instant.parse("2026-12-06T10:00:12Z"), 24.0),
                new SensorEvent("E5", "sensor-B",
                        Instant.parse("2026-12-06T10:00:15Z"), 32.0)
        );

        long windowSeconds = 10;
        Comparator<KeyWindow> order =
                Comparator.comparing(KeyWindow::windowStart)
                        .thenComparing(KeyWindow::key);
        Map<KeyWindow, Aggregate> state = new TreeMap<>(order);

        for (SensorEvent event : events) {
            if (event.deviceId() == null || event.deviceId().isBlank()) {
                throw new IllegalArgumentException(
                        "deviceId is required: " + event.eventId());
            }

            Instant windowStart = tumblingWindowStart(
                    event.eventTime(), windowSeconds);
            KeyWindow keyWindow =
                    new KeyWindow(event.deviceId(), windowStart);

            state.computeIfAbsent(keyWindow, ignored -> new Aggregate())
                    .add(event.temperature());
        }

        state.forEach((keyWindow, aggregate) -> {
            Instant windowEnd =
                    keyWindow.windowStart().plusSeconds(windowSeconds);
            System.out.printf(
                    "key=%s window=[%s,%s) count=%d sum=%.1f avg=%.1f%n",
                    keyWindow.key(),
                    keyWindow.windowStart(),
                    windowEnd,
                    aggregate.count(),
                    aggregate.sum(),
                    aggregate.average());
        });
    }
}
```

Lưu thành `KeyedWindowAggregationDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac KeyedWindowAggregationDemo.java
java KeyedWindowAggregationDemo
```

Kết quả:

```text
key=sensor-A window=[2026-12-06T10:00:00Z,2026-12-06T10:00:10Z) count=2 sum=42.0 avg=21.0
key=sensor-B window=[2026-12-06T10:00:00Z,2026-12-06T10:00:10Z) count=1 sum=30.0 avg=30.0
key=sensor-A window=[2026-12-06T10:00:10Z,2026-12-06T10:00:20Z) count=1 sum=24.0 avg=24.0
key=sensor-B window=[2026-12-06T10:00:10Z,2026-12-06T10:00:20Z) count=1 sum=32.0 avg=32.0
```

### Phân tích ví dụ

- `tumblingWindowStart` xác định cửa sổ 10 giây từ event time, không dùng thời điểm vòng lặp chạy.
- `KeyWindow` kết hợp `deviceId` và `windowStart`; đây là định danh state.
- `computeIfAbsent` tạo aggregate riêng cho từng cặp key/window.
- `Aggregate` giữ count và sum, không lưu lại toàn bộ sự kiện.
- `TreeMap` sắp xếp kết quả theo window start rồi key để đầu ra dễ kiểm tra.
- Sự kiện thiếu `deviceId` bị từ chối thay vì gom vào một nhóm null.

Ví dụ này minh họa logic nhóm trên một tập dữ liệu hữu hạn trong một JVM. Nó chưa phải streaming runtime: chưa có watermark, trigger, allowed lateness, checkpoint, state TTL hoặc xử lý đồng thời. Với stream thật, state của window phải được giữ và dọn theo lifecycle của runtime.

## 11. Hai giai đoạn tổng hợp để xử lý hot key

Nếu một key quá nóng, có thể chia tổng hợp thành hai giai đoạn:

```mermaid
flowchart LR
    E["Events for hot key"] --> S["Salt / sub-key"]
    S --> P["Partial aggregates"]
    P --> M["Merge by original key + window"]
    M --> F["Final aggregate"]
```

Ví dụ `sensor-A` được chia thành bốn sub-key:

```text
(sensor-A#0, window-1) -> partial count=100, sum=2.100
(sensor-A#1, window-1) -> partial count=120, sum=2.500
(sensor-A#2, window-1) -> partial count=90,  sum=1.900
(sensor-A#3, window-1) -> partial count=110, sum=2.300
```

Khi merge theo key gốc và cùng window:

\[
\text{count}=100+120+90+110=420
\]

\[
\text{sum}=2.100+2.500+1.900+2.300=8.800
\]

\[
\text{average}=8.800/420\approx20{,}95
\]

Phương pháp này hiệu quả với aggregate có thể kết hợp (combinable), như sum/count/min/max. Với aggregate không thể merge đơn giản, cần thuật toán phân tán phù hợp. Ví dụ median chính xác không thể lấy trung bình các median partial để có median toàn cục.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ group theo key, quên window | State tích lũy qua mọi thời điểm | Dùng định danh `(key, window)` |
| Chỉ group theo window, quên key | Dữ liệu các đối tượng bị trộn | Trích key trước aggregate |
| Dùng processing time khi cần event time | Sự kiện đến trễ vào sai cửa sổ nghiệp vụ | Dùng event time và watermark |
| Không định nghĩa null key | Dữ liệu thiếu key bị gom sai hoặc tạo state không kiểm soát | Validate/quarantine hoặc key thay thế có nghĩa |
| Chọn key có cardinality quá cao | State tăng nhanh và checkpoint nặng | Chọn key theo câu hỏi nghiệp vụ, cleanup state |
| Một key quá nóng | Một partition trở thành bottleneck | Two-stage aggregation, salting hoặc quota |
| Cleanup state quá sớm | Late event không thể cập nhật | Chọn allowed lateness và TTL theo dữ liệu |
| Không cleanup state | Memory/state backend tăng liên tục | Window cleanup timer và TTL |
| Emit nhiều lần nhưng sink append-only | Kết quả trùng cho cùng key/window | Upsert/revision hoặc chỉ emit final |
| Salt key nhưng không merge về key gốc | Kết quả bị chia thành nhiều nhóm con | Giai đoạn merge theo key gốc và window |
| Replay không cố định semantics | Aggregate có thể khác giữa các lần chạy | Giữ event timestamp, code/schema và policy |

## 13. Quan sát keyed window aggregation

Các metric hữu ích:

| Metric | Mục đích |
| --- | --- |
| `active_keys` | Số key đang có state |
| `active_windows` | Số window đang mở/chờ cleanup |
| `state_entries` | Số cặp key/window đang được giữ |
| `state_bytes` | Kích thước state theo operator/partition |
| `events_per_key` | Phân bố tải giữa các key |
| `hot_key_processing_time` | Thời gian xử lý của key nóng |
| `watermark_lag` | Độ trễ tiến độ event time |
| `late_events_total` | Số sự kiện đến muộn |
| `window_emission_total` | Số kết quả window đã phát |
| `state_cleanup_total` | Số state được dọn |
| `checkpoint_duration` | Thời gian snapshot state |
| `restore_duration` | Thời gian khôi phục state |

Không nên gắn mọi `deviceId` hoặc `customerId` vào label metrics nếu số lượng key lớn. Điều đó có thể làm cardinality của hệ thống metrics tăng rất nhanh. Dùng histogram/top-key sampling hoặc log/trace để điều tra key cụ thể; metric nên ưu tiên nhãn có tập giá trị hữu hạn như operator, partition hoặc loại nguồn.

## 14. Bài tập áp dụng

### Bài 1 — Xác định state key

Một hệ thống theo dõi số đơn hàng theo cửa hàng mỗi 5 phút. State cần được định danh bằng những trường nào?

**Gợi ý:** `(storeId, windowStart, windowEnd)`. Nếu dùng tumbling 5 phút, mỗi đơn hàng thuộc một cửa sổ theo event time.

### Bài 2 — Chọn window

Dashboard cần trung bình nhiệt độ trong 10 giây gần nhất và cập nhật mỗi 2 giây. Tumbling window 10 giây có đáp ứng đúng yêu cầu không?

**Gợi ý:** Không hoàn toàn. Sliding window dài 10 giây, bước trượt 2 giây phù hợp hơn vì các cửa sổ chồng lấn và cập nhật thường xuyên.

### Bài 3 — Late event

Kết quả của `(sensor-A, [10:00:00, 10:00:10))` đã phát. Một sự kiện sensor-A có event time 10:00:08 đến muộn. State còn được giữ trong allowed lateness. Cần cập nhật nhóm nào?

**Gợi ý:** Chỉ state của sensor-A trong cửa sổ 10:00:00–10:00:10; không thay đổi sensor-B hoặc window kế tiếp.

### Bài 4 — Hot key

Một key nhận 80% tổng sự kiện. Tăng số partition có chắc phân phối key này ra nhiều worker không?

**Gợi ý:** Không nếu vẫn hash nguyên key; mọi sự kiện cùng key tiếp tục vào cùng partition. Cần salting/two-stage aggregation hoặc đường xử lý riêng.

### Bài 5 — Cardinality

Một operator dùng request ID duy nhất làm key, window 1 giờ và giữ state sau window thêm 2 giờ. Rủi ro chính là gì?

**Gợi ý:** Số key/window rất lớn, state và checkpoint tăng nhanh. Cần xem lại key, aggregate state, TTL và yêu cầu nghiệp vụ.

### Bài 6 — Merge partial aggregate

Bốn sub-key có partial count và sum. Có thể tính average toàn cục bằng cách lấy trung bình cộng của bốn average partial không?

**Gợi ý:** Không nếu count của các partial khác nhau. Cộng toàn bộ sum và count rồi chia tổng sum cho tổng count.

## 15. Checklist thiết kế nhóm theo khóa trong cửa sổ

Trước khi triển khai, hãy xác định:

1. Câu hỏi nghiệp vụ cần nhóm theo đối tượng nào?
2. Key được trích xuất, chuẩn hóa và kiểm tra hợp lệ ra sao?
3. Timestamp nào dùng để gán window: event time, ingestion time hay processing time?
4. Window là tumbling, sliding hay session; size, slide hoặc gap là bao nhiêu?
5. State được định danh bằng key/window như thế nào?
6. Aggregate có thể cập nhật tăng dần hay phải giữ toàn bộ event?
7. Watermark, allowed lateness và late-event policy là gì?
8. Trigger phát kết quả một lần hay nhiều lần; sink hỗ trợ upsert/revision không?
9. State TTL, cleanup, checkpoint và recovery được thiết kế ra sao?
10. Key partitioning có tạo hot key hoặc data skew không?
11. Có cần two-stage aggregation hoặc salting không?
12. Metrics nào theo dõi active keys, state bytes, watermark lag và late events?

## 16. Tổng kết

**Gom nhóm theo khóa trong từng cửa sổ** là việc duy trì một aggregate độc lập cho mỗi cặp \((key, window)\). Key xác định đối tượng nghiệp vụ; window xác định khoảng thời gian; timestamp và watermark quyết định sự kiện thuộc cửa sổ nào và khi nào kết quả đủ điều kiện phát.

Khi triển khai, hãy chọn key ổn định, xác định đúng loại window và time semantics, giữ state nhỏ gọn, định nghĩa late-event policy và cleanup state đúng vòng đời. Trong hệ phân tán, partition theo key giúp giữ state locality nhưng cần chú ý hot key, cardinality, checkpoint và rebalance.

Một keyed window pipeline đáng tin cậy phải bảo đảm mỗi sự kiện cập nhật đúng **key và window**, kết quả mang đủ định danh để sink ghi chính xác, và state được phát/giữ/dọn theo một hợp đồng thời gian rõ ràng.
