# Đặc điểm của dữ liệu đến liên tục không có điểm kết thúc cố định

> **Luồng sự kiện · DATA_PROCESSING** — Một pipeline dữ liệu theo lô thường đọc một tập đầu vào hữu hạn, xử lý và kết thúc. Ngược lại, **luồng sự kiện** (*event stream*) được thiết kế để tiếp nhận những sự kiện phát sinh liên tục: sau bản ghi vừa nhận có thể xuất hiện bản ghi khác, và không có thời điểm kết thúc cố định để khẳng định “đã nhận tất cả”. Tính chất này ảnh hưởng trực tiếp đến cách **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**. Java Collections và Stream API giúp diễn đạt phép xử lý trên dữ liệu trong một JVM, nhưng để xử lý sự kiện liên tục trong hệ thống thực tế, ta còn phải giải quyết **thời gian sự kiện, cửa sổ, state, thứ tự đến, dữ liệu trễ/trùng, checkpoint, backpressure, phục hồi và kiểm chứng kết quả**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thế nào là **luồng không bị chặn bởi một tập đầu vào hữu hạn đã biết** (*unbounded stream*) và phân biệt với một batch, file hay collection có điểm kết thúc.
2. Nhận diện các đặc điểm của luồng sự kiện: đến **không đồng đều**, có thể **không đúng thứ tự thời gian nghiệp vụ**, **gửi lại**, **đến muộn**, cập nhật hoặc bị hủy; tiến độ xử lý luôn thay đổi.
3. Phân biệt **event time**, **ingestion time**, **processing time**, offset/sequence và hiểu vì sao chúng phục vụ các mục đích khác nhau.
4. Xác định khi nào cần **window** và **watermark**, khi nào kết quả là tạm thời, đã chốt theo chính sách hoặc cần hiệu chỉnh.
5. Phân biệt phép xử lý **không trạng thái** (*stateless*) với **có trạng thái** (*stateful*); dự đoán sự tăng trưởng của state và các yêu cầu về TTL.
6. Hiểu **backpressure**, queue lag, retry, replay, idempotency, checkpoint và phạm vi của các bảo đảm giao nhận.
7. Viết ví dụ Java 17 mô phỏng hai đợt sự kiện của một luồng tiếp diễn, dùng Collections/Stream API cho chuẩn hóa, dedup, lọc, nhóm, tổng hợp theo cửa sổ và đối soát.
8. Liên hệ giữa batch, micro-batch, streaming và xử lý phân tán; chọn cách chia phạm vi dữ liệu phù hợp mà không giả định luồng đã kết thúc.

## 2. Dữ liệu hữu hạn và dữ liệu không có điểm kết thúc cố định

### 2.1. Batch có một tập đầu vào được xác định

Ví dụ job đọc đúng hai file `orders-a.jsonl` và `orders-b.jsonl` của snapshot `S1`, rồi tổng hợp doanh thu. Nếu manifest đã chốt, có thể biết:

- Những file hoặc khoảng dữ liệu nào **nằm trong lô**.
- Khi nào đã đọc đến **cuối tập nguồn**.
- Số dòng đã đọc, số dòng lỗi/trùng và số dòng đưa vào báo cáo.
- Khi nào kết quả hoàn chỉnh **đối với snapshot và hợp đồng đó**.

Điều này **không có nghĩa mọi batch đều nhỏ hoặc không có state**. Một job batch rất lớn vẫn có thể cần state, shuffle, checkpoint và xử lý phân tán. Sự khác biệt chính ở đây là **phạm vi đầu vào của lần chạy được chốt**.

### 2.2. Luồng sự kiện tiếp tục nhận dữ liệu

Ví dụ hệ thống bán hàng phát sự kiện mỗi khi đơn thay đổi:

```text
09:00:30  OrderPaid(E01, O101, 100000)
09:01:10  OrderPaid(E02, O102,  80000)
09:04:10  OrderPaid(E03, O103,  50000)
... có thể tiếp tục nhận sự kiện về sau
09:06:00  OrderPaid(E08, O108,  50000)
09:07:20  OrderPaid(E09, O109,  30000)
... không có bản ghi "cuối cùng" được biết trước
```

Luồng ở đây là **không bị chặn bởi một tập nguồn hoàn chỉnh đã định sẵn**. Consumer có thể chạy nhiều tháng và vẫn chờ sự kiện tiếp theo. Tại một thời điểm quan sát, ta có thể thấy **một đoạn hữu hạn** của luồng, nhưng đoạn đó không biến toàn bộ luồng thành batch đã hoàn tất.

**Lưu ý:** một broker không nhất thiết lưu dữ liệu mãi mãi. Log có thể có **retention hữu hạn**, partition có thể được dọn và consumer có thể dừng chủ động. “Luồng không có điểm kết thúc cố định” nói về **mô hình nhận dữ liệu**, không hứa rằng mọi sự kiện lịch sử luôn còn để đọc.

### 2.3. Đừng nhầm ba khái niệm

| Khái niệm | Ý nghĩa | Có mặc nhiên biết “đã hết dữ liệu” không? |
|---|---|---|
| `List<Order>` Java | Tập dữ liệu đã nạp trong bộ nhớ | Có, khi duyệt hết list |
| `java.util.stream.Stream<Order>` | Abstraction xử lý phần tử trong Java | **Tùy source**; có thể duyệt tập hữu hạn hoặc được tạo từ nguồn sinh liên tục |
| Event stream trong broker/engine | Chuỗi sự kiện phát sinh, được đọc theo tiến độ và có thể duy trì dài hạn | Không, nếu nguồn được thiết kế hoạt động liên tục |

`Stream API` của Java **không đồng nghĩa** hệ thống xử lý sự kiện thời gian thực. `stream().filter(...).map(...).collect(...)` mô tả thao tác trên một Java Stream; nó không tự cung cấp durable offset, event-time watermark, checkpoint liên tiến trình, state store hay transactional sink.

## 3. Một sự kiện cần mang những thông tin gì?

Một sự kiện nghiệp vụ thường nên được mô tả bằng **nội dung + danh tính + thời gian + nguồn/phiên bản**, thay vì chỉ có mỗi giá trị cần tổng hợp.

Ví dụ khái niệm:

```json
{
  "eventId": "E105",
  "eventType": "OrderPaid",
  "orderId": "O105",
  "customerId": "C02",
  "orderVersion": 3,
  "amountVnd": "120000",
  "occurredAt": "2026-11-01T09:05:20Z",
  "sourceSystem": "order-service",
  "schemaVersion": 2
}
```

Các trường thực sự cần có phụ thuộc hợp đồng nghiệp vụ, nhưng cần phân biệt:

| Thành phần | Vai trò | Sai lầm thường gặp |
|---|---|---|
| `eventId` | Chống xử lý lại cùng sự kiện logic, điều tra replay | Coi mỗi offset là một eventId nghiệp vụ |
| `orderId` | Định danh thực thể được tác động | Gộp mọi thay đổi trên một đơn thành một “bản trùng” |
| `orderVersion` | Chọn trạng thái mới hơn nếu nguồn cam kết version tăng | Chọn “bản nhận sau” thay cho version |
| `eventType`/`status` | Biết đây là tạo mới, thanh toán, cập nhật hay hủy | Cộng mọi loại event vào doanh thu |
| `occurredAt` | Thời điểm nghiệp vụ xảy ra | Dùng `processedAt` để thay khi dữ liệu đến muộn |
| `sourceSystem` và `schemaVersion` | Giải nghĩa khóa và payload đúng nguồn | Trộn ID từ nhiều nguồn có thể trùng nhau |
| `sourcePosition` | Theo dõi tiến độ đọc, hỗ trợ khôi phục | Coi vị trí là thứ tự toàn cục của mọi partition |

Ví dụ `OrderPaid` và `RefundIssued` là **hai sự kiện nghiệp vụ khác nhau**. Bản hoàn tiền có thể dùng một `refundId` độc lập để bù số tiền đã thanh toán; không thể áp dụng `distinct(orderId)` rồi xóa một trong hai.

### 3.1. Sự kiện và trạng thái hiện hành khác nhau

**Sự kiện** ghi nhận một điều đã xảy ra; **state materialized** là kết quả xây từ chuỗi sự kiện theo hợp đồng. Với mô hình snapshot phiên bản:

```text
O101 / version 1: PAID 100000
O101 / version 2: PAID 120000
O101 / version 3: CANCELLED
```

Nếu báo cáo “doanh thu các đơn hiện đang PAID”, khi version 2 đến phải **trừ đóng góp 100000 cũ rồi cộng 120000 mới**, và version 3 phải **rút đóng góp**. Không được cộng cả ba như ba đơn độc lập.

Nếu nguồn là **ledger sự kiện tăng/giảm** thì phải áp dụng bút toán riêng, không chỉ giữ version lớn nhất. Việc xác định mô hình nguồn là tiền đề của xử lý stateful.

## 4. Sáu đặc điểm quan trọng của luồng sự kiện

### 4.1. Không có tổng số phần tử cố định

Một báo cáo “số đơn từ trước tới nay” có thể tiếp tục thay đổi khi có sự kiện mới. Khi cần kết quả hữu hạn, phải định nghĩa:

- Phạm vi **đến một offset/snapshot**.
- Một **cửa sổ thời gian**.
- Một kỳ nghiệp vụ đã **đóng theo chính sách**.
- Hoặc một bản **kết quả tạm thời**, có thể hiệu chỉnh.

Không có khái niệm tự động “`collect` xong toàn bộ luồng sống vô hạn”.

### 4.2. Tốc độ đến không đồng đều

Luồng có thể vắng sự kiện trong nhiều phút rồi nhận hàng chục nghìn sự kiện cùng lúc. Tốc độ đến và tốc độ xử lý có thể khác nhau:

\[
\lambda_{\text{in}} = \text{số sự kiện/giây đến},
\qquad
\mu_{\text{out}} = \text{số sự kiện/giây xử lý được}.
\]

Nếu `λ_in` lớn hơn `μ_out` trong thời gian dài, **backlog/queue tăng** nếu hệ thống còn giữ những sự kiện chưa xử lý; mức tăng còn phụ thuộc chính sách buffering, dropping và retry. Không nên thiết kế capacity chỉ dựa trên số sự kiện trung bình theo ngày.

### 4.3. Thứ tự đến có thể khác thứ tự xảy ra

`OrderPaid` có event time `09:02` có thể **đến consumer sau** sự kiện có event time `09:06` vì mạng, retry, producer hoặc partition khác nhau. Kết quả tính theo event time không được phụ thuộc vào việc dữ liệu đến đúng giờ.

Ngay cả broker có offset tăng liên tục cũng thường chỉ đảm bảo **thứ tự trong một partition** theo semantics của hệ thống; không có thứ tự toàn cục giữa mọi partition nếu không có giao thức riêng.

### 4.4. Gửi lại và xử lý lại là bình thường

Trong mô hình **at-least-once**, một bản ghi có thể được chuyển lại sau khi consumer gặp lỗi. Cùng `eventId` có thể xuất hiện ở hai vị trí log hoặc hai lần đọc. Nếu chỉ cộng tiền mỗi lần nhận, doanh thu có thể bị nhân.

Dữ liệu gửi lại **cùng payload** và dữ liệu **cùng ID nhưng payload khác** là hai trường hợp khác nhau: trường hợp thứ hai phải được nhận diện là xung đột nguồn, không âm thầm bỏ.

### 4.5. Dữ liệu có thể đến muộn hoặc bị hiệu chỉnh

Một đơn xảy ra hôm qua nhưng mới đồng bộ hôm nay phải được xếp đúng kỳ **event time** nếu hợp đồng yêu cầu. Một cập nhật/hủy có thể làm kết quả đã công bố **giảm xuống** chứ không chỉ tăng.

Do đó một số phép tổng hợp là **có khả năng hiệu chỉnh** (*retraction/update*), khác với việc chỉ append số liệu mỗi khi có event.

### 4.6. State và tài nguyên có thể tăng không giới hạn nếu không có chính sách

Nếu giữ mọi `eventId` đã thấy trong một `HashSet` mà không dọn, bộ nhớ tăng theo số event duy nhất. Nếu gom nhóm theo tất cả `customerId` “từ trước tới nay” thì số key state tăng theo số khách. Nếu join hai luồng không có ranh giới thời gian, các bản chưa match có thể tích lũy.

Cần **window, TTL, retention, snapshot, compaction, storage backend hoặc giới hạn phạm vi** phù hợp. Dọn state cũng ảnh hưởng tính đúng khi replay hoặc sự kiện đến muộn; không phải tối ưu bộ nhớ thuần túy.

## 5. Ba trục thời gian và tiến độ xử lý

Cho một sự kiện:

```text
occurredAt  = 2026-11-01T09:02:00Z  (xảy ra)
receivedAt  = 2026-11-01T09:07:00Z  (hệ thống tiếp nhận)
processedAt = 2026-11-01T09:08:00Z  (consumer xử lý)
```

| Trường | Câu hỏi trả lời | Cách dùng |
|---|---|---|
| **Event time** (`occurredAt`) | Giao dịch thực sự xảy ra khi nào? | Group/window theo nghiệp vụ |
| **Ingestion time** (`receivedAt`) | Nguồn/broker nhận khi nào? | Đo trễ tiếp nhận, quan sát hệ thống |
| **Processing time** (`processedAt`) | Worker xử lý khi nào? | Đo throughput, SLA vận hành |
| **Source offset/sequence** | Consumer đã đọc tới vị trí nào? | Resume, checkpoint, phân phối việc |

**Không tự suy từ một trục sang trục khác.** Khi backfill dữ liệu của tuần trước, processing time là hôm nay; dùng nó để tạo ngày doanh thu sẽ phân sai kỳ.

Để đo độ trễ:

```java
Duration ingestDelay = Duration.between(
    event.occurredAt(), event.receivedAt());

Duration processingDelay = Duration.between(
    event.receivedAt(), event.processedAt());
```

Ví dụ trên giả định `event` có hai trường `Instant` tương ứng. Đồng hồ nguồn lệch có thể khiến duration âm; cần đánh dấu lỗi/metric, không tự sửa thời gian nghiệp vụ mà không có hợp đồng.

### 5.1. UTC offset và múi giờ

Với báo cáo theo ngày Việt Nam, một sự kiện xảy ra `2026-11-01T17:10:00Z` thuộc **ngày 2026-11-02** trong `Asia/Ho_Chi_Minh`. Không lấy phần ngày của chuỗi `Z` làm ngày kinh doanh.

```java
Instant occurredAt = Instant.parse("2026-11-01T17:10:00Z");
LocalDate businessDay = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate(); // 2026-11-02
```

Khi làm việc với vùng có DST, ngày địa phương có thể không dài đúng 24 giờ. Vì vậy ranh giới ngày nên tính từ `LocalDate.atStartOfDay(zone)` đến đầu ngày tiếp theo rồi đổi sang `Instant`, thay vì cộng cứng `24 giờ`.

## 6. Tạo kết quả hữu hạn từ một luồng đang tiếp diễn

**Cửa sổ** (*window*) là cách chia tập sự kiện theo điều kiện thời gian hoặc phiên làm việc để tạo kết quả có phạm vi xác định.

### 6.1. Tumbling window

Các cửa sổ liền nhau, không chồng lấp, ví dụ mỗi 5 phút:

```text
[09:00, 09:05)
[09:05, 09:10)
[09:10, 09:15)
...
```

Sự kiện đúng `09:05:00` thuộc cửa sổ **thứ hai**, không thuộc cửa sổ thứ nhất. Dùng khoảng **nửa mở `[start,end)`** để tránh đếm hai lần ở ranh giới.

### 6.2. Sliding window

Cửa sổ có độ dài 10 phút nhưng trượt mỗi 5 phút:

```text
[09:00, 09:10)
[09:05, 09:15)
[09:10, 09:20)
...
```

Một sự kiện có thể thuộc **nhiều cửa sổ**. Khi đối soát tổng số đơn trên tất cả cửa sổ sliding, không thể mặc nhiên yêu cầu tổng bằng số sự kiện duy nhất.

### 6.3. Session window

Một phiên được tách khi khoảng cách giữa các sự kiện vượt ngưỡng, ví dụ **30 phút không có hoạt động**. Cửa sổ session phụ thuộc phân bố sự kiện theo khóa; một sự kiện đến muộn có thể **nối hai session đã tưởng là riêng**. Vì vậy state và chính sách công bố phức tạp hơn tumbling window.

### 6.4. Cửa sổ không chấm dứt luồng

Cửa sổ `[09:00,09:05)` có ranh giới nhưng **toàn bộ event stream vẫn tiếp tục**. Hệ thống có thể xử lý vô số cửa sổ nối tiếp. Một cửa sổ cũng có thể cần được cập nhật sau khi phát kết quả nếu dữ liệu đến muộn được phép.

Không nên nhầm “window đã công bố” với “chắc chắn không còn bất kỳ sự kiện lịch sử nào thuộc window đó”.

## 7. Watermark, trigger và chính sách sự kiện đến muộn

Một streaming engine cần biết **đến khi nào** nên công bố hoặc dọn state của cửa sổ event time. **Watermark** là cơ chế báo tiến triển ước lượng của event time: tới mốc `W`, hệ thống **dự kiến** dữ liệu có event time cũ hơn đã đến đủ theo giả định/trễ được cấu hình.

Ví dụ giả định:

```text
Watermark hiện tại W = 09:05:00Z

Sự kiện đến:
  E08 eventTime=09:06:00Z  → đúng cửa sổ [09:05,09:10)
  E07 eventTime=09:02:00Z  → đến muộn so với W
```

**Watermark không phải bảo đảm vật lý rằng không thể còn sự kiện cũ.** Một sự kiện trễ có thể tiếp tục xuất hiện sau khi watermark đã vượt qua thời điểm của nó.

### 7.1. Trigger và trạng thái kết quả

Một hệ thống có thể:

1. **Phát tạm thời** số đếm hiện tại mỗi phút.
2. **Phát khi watermark qua cuối cửa sổ**.
3. **Phát bổ sung/hiệu chỉnh** khi nhận late event trong thời gian cho phép.
4. **Đóng và dọn state** sau mốc retention/allowed lateness.

Các trạng thái ứng dụng như `PROVISIONAL`, `FINAL`, `CORRECTED` cần được định nghĩa bởi **hợp đồng sản phẩm**. Tên `FINAL` không có nghĩa “không thể thay đổi do sửa nghiệp vụ trong tương lai”; có thể cần một phiên bản hiệu chỉnh riêng.

### 7.2. Ba chính sách xử lý late event

| Chính sách | Mô tả | Hệ quả |
|---|---|---|
| **Bỏ + ghi metric/side output** | Không sửa kết quả đã công bố | Dễ vận hành nhưng có thể thiếu dữ liệu |
| **Cho cập nhật trong thời gian cho phép** | Cập nhật window và ghi kết quả phiên bản mới | Cần state lâu hơn, sink hỗ trợ upsert/retraction |
| **Chạy bù/tái tính lịch sử** | Đưa late event vào generation mới | Có thể đảm bảo lịch sử chính xác hơn nếu nguồn đủ, tốn chi phí |

Không có lựa chọn nào đúng cho mọi bài toán: dashboard quan sát tức thời và báo cáo kế toán có yêu cầu khác nhau. Phải đo **số và giá trị** sự kiện đến muộn, không chỉ tổng số.

### 7.3. Watermark trong nhiều partition

Nếu một nguồn có nhiều partition, tốc độ event time có thể chênh lệch. Một partition ngừng phát sự kiện có thể làm watermark tổng hợp **bị giữ lại** nếu engine đợi tất cả partition; chính sách idle partition giúp tránh chờ vô hạn nhưng cần cấu hình và kiểm chứng theo engine.

Đừng lấy `max(eventTime)` của một partition rồi coi đó là watermark an toàn cho **mọi** partition. Kết quả phụ thuộc cách hợp nhất watermark và bảo đảm nguồn.

## 8. Phép biến đổi không trạng thái và có trạng thái

| Phép xử lý | Cần nhớ các bản trước? | Ví dụ |
|---|---|---|
| `map` | Thường không | Chuẩn hóa tên trường của từng event |
| `filter` | Thường không | Chỉ giữ `status=PAID` |
| Validate payload | Thường không, nếu độc lập từng bản | Kiểm tra số tiền và timestamp |
| `groupBy` + `SUM` | **Có** | Cộng doanh thu theo cửa sổ và khu vực |
| `min/max` theo nhóm | **Có** | Giữ ứng viên cực trị mỗi nhóm |
| `dedup(eventId)` | **Có** | Nhớ các ID đã xử lý trong phạm vi chống trùng |
| Stream–stream join | **Có** | Chờ thanh toán khớp đơn trong khoảng thời gian |
| Phát hiện pattern nhiều sự kiện | **Có** | Ba lần thanh toán thất bại liên tiếp |

Một pipeline thực tế thường kết hợp:

```mermaid
flowchart LR
    A["Broker / event log"] --> B["Parse + validate"]
    B -->|Sai| Q["Quarantine / error metrics"]
    B --> C["Dedup eventId / business key"]
    C --> D["Filter + normalize"]
    D --> E["Enrichment / join reference"]
    E --> F["Key by (region, window)"]
    F --> S[("Window state: count, sum")]
    S --> T["Watermark / trigger"]
    T --> O["Upsert output + version"]
```

### 8.1. State là một tài nguyên có vòng đời

Khi muốn giữ số đếm “từ lúc khởi chạy”, state có thể sống rất lâu. Khi tính “mỗi 5 phút”, state có thể dọn sau khi window được coi là hoàn tất **theo chính sách late events**.

Khác với xử lý trên một `List` hữu hạn, không thể giả định mọi map/`Set` sẽ được giải phóng ngay sau `collect`. Cần quyết định:

- State được tạo theo **key nào**, namespace/window nào.
- Dùng **heap JVM**, local disk hay state backend bền vững nào.
- Khi nào **expire/compact/evict** và sau đó xử lý replay ra sao.
- State có được **checkpoint/changelog** để khôi phục không.
- Giới hạn kích thước số key và memory footprint, đặc biệt khi khóa có cardinality cao.

### 8.2. Join trong luồng có thể cần state của cả hai phía

Ví dụ `OrderCreated` đến trước `PaymentCaptured` hoặc ngược lại. Hệ thống cần giữ các bản chưa match **đến ranh giới thời gian** do hợp đồng quy định. Nếu mỗi phía có nhiều event cùng khóa, join có thể là 1:N/N:M và làm nở số dòng. Với dữ liệu đến muộn, kết quả đã coi là unmatched có thể cần thay đổi.

Điều này không thể thay thế bằng một phép `map` độc lập trên từng event.

## 9. Java 17: mô phỏng một luồng chưa có điểm kết thúc

Mục tiêu của ví dụ là **đọc hai đợt sự kiện hữu hạn như hai lát cắt của một luồng đang tiếp tục**, không giả vờ một chương trình Java đơn lẻ đã trở thành streaming engine.

Đặc tả:

- `eventId` phân biệt sự kiện logic; sự kiện gửi lại giống payload được nhận ra bằng `Map`.
- `occurredAt` là `Instant` parse từ timestamp có offset; mã khách và trạng thái được chuẩn hóa.
- Chỉ `PAID` được tính doanh thu; `CANCELLED` hợp lệ nhưng bị lọc.
- Snapshot `customerId → region` là `C01→Bắc` và `C02→Nam`; `C99` là unmatched.
- Tập hợp theo **tumbling window 5 phút UTC**, khóa `(windowStart, region)`.
- Hai watermark được **điều khiển thủ công để minh họa**: `09:05` sau đợt 1, `09:10` sau đợt 2. Đây **không phải thuật toán watermark cho production**.
- Sự kiện có event time **nhỏ hơn watermark hiện tại** bị tính là **late và không cập nhật cửa sổ**. Đây chỉ là **chính sách demo**; thực tế có thể hiệu chỉnh.
- Mỗi `Map`/`List` nằm trong một JVM và không tự bền vững. `published` giữ output cho mục đích đối soát của dữ liệu mẫu; sản xuất cần sink có version và cleanup thay vì giữ mọi output mãi trong RAM.

### 9.1. Các đợt dữ liệu

| Đợt | Event | Status | Time (UTC) | Amount (VND) | Kết quả |
|---|---|---|---|---:|---|
| 1 | E01 / C01 | PAID | 09:00:30 | 100000 | Window 09:00 / Bắc |
| 1 | E02 / C02 | PAID | 09:01:10 | 80000 | Window 09:00 / Nam |
| 1 | E03 / C01 | PAID | 09:04:10 | 50000 | Window 09:00 / Bắc |
| 1 | E04 / C01 | CANCELLED | 09:03:10 | 30000 | Lọc nghiệp vụ |
| 1 | E05 / C02 | PAID | 09:05:20 | 120000 | Window 09:05 / Nam |
| 1 | E06 / C99 | PAID | 09:04:30 | 50000 | Unmatched |
| 2 | E02 (gửi lại) | PAID | 09:01:10 | 80000 | Duplicate, không tính |
| 2 | E07 / C01 | PAID | 09:02:00 | 70000 | Late so với watermark 09:05, không tính |
| 2 | E08 / C02 | PAID | 09:06:00 | 50000 | Window 09:05 / Nam |
| 2 | E09 / C01 | PAID | 09:07:20 | 30000 | Window 09:05 / Bắc |
| 2 | E10 / C02 | PAID | 09:06:10 | `"bad"` | Reject invalid amount |
| 2 | E11 / C02 | PAID | 09:09:50 | 40000 | Window 09:05 / Nam |
| 2 | E12 / C01 | PAID | 09:10:15 | 60000 | Window 09:10 / Bắc; còn mở |

### 9.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Stream;

public class UnboundedEventStreamDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason) implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record WindowResult(WindowKey key, Totals totals) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    static String normalize(String text) {
        return text == null ? null
            : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");
        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null)
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Event(
                id, orderId, customerId,
                Status.valueOf(status), amount, occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String status, String amount, String time
    ) {
        return new RawEvent(
            eventId, orderId, customerId, status, amount, time);
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 5 * 60;

        private final Map<String, String> regions;
        private final Map<String, Event> seenByEvent = new HashMap<>();
        private final Map<WindowKey, Totals> open = new HashMap<>();
        private final List<WindowResult> published = new ArrayList<>();
        private Instant watermark = Instant.MIN;

        long received, invalid, duplicates, late;
        long filtered, unmatched, included;

        Simulator(Map<String, String> regions) {
            this.regions = Map.copyOf(regions);
        }

        // Chia theo mốc epoch UTC; floorDiv xử lý cả timestamp âm.
        static Instant windowStart(Instant time) {
            long startSeconds =
                Math.floorDiv(time.getEpochSecond(), WINDOW_SECONDS)
                    * WINDOW_SECONDS;
            return Instant.ofEpochSecond(startSeconds);
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult result = parse(raw);
            if (result instanceof Rejected) {
                invalid++;
                return;
            }
            Event e = ((Accepted) result).event();

            Event previous = seenByEvent.putIfAbsent(e.eventId(), e);
            if (previous != null) {
                if (!previous.equals(e)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + e.eventId());
                }
                duplicates++;
                return;
            }

            // Minh họa chính sách bỏ late events và ghi metric.
            if (e.occurredAt().isBefore(watermark)) {
                late++;
                return;
            }
            if (e.status() != Status.PAID) {
                filtered++;
                return;
            }
            String region = regions.get(e.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            WindowKey key = new WindowKey(
                windowStart(e.occurredAt()), region);
            open.merge(
                key,
                new Totals(1L, e.amount()),
                Totals::merge
            );
            included++;
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MUST_NOT_MOVE_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> ready = open.keySet().stream()
                .filter(k -> !k.start()
                    .plusSeconds(WINDOW_SECONDS)
                    .isAfter(watermark))
                .sorted(Comparator
                    .comparing(WindowKey::start)
                    .thenComparing(WindowKey::region))
                .toList();

            for (WindowKey key : ready) {
                Totals totals = open.remove(key);
                published.add(new WindowResult(key, totals));
                System.out.printf(
                    "EMIT %s | %s | count=%d | revenue=%s%n",
                    key.start(), key.region(), totals.count(),
                    totals.revenue().toPlainString());
            }
        }

        void printSummary() {
            long accounted = Stream.concat(
                    published.stream().map(WindowResult::totals),
                    open.values().stream())
                .mapToLong(Totals::count)
                .sum();

            BigDecimal revenue = Stream.concat(
                    published.stream().map(WindowResult::totals),
                    open.values().stream())
                .map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            System.out.printf(
                "received=%d invalid=%d duplicates=%d late=%d " +
                "filtered=%d unmatched=%d included=%d " +
                "emittedWindows=%d openWindows=%d%n",
                received, invalid, duplicates, late,
                filtered, unmatched, included,
                published.size(), open.size());

            System.out.printf(
                "accounted=%d totalRevenue=%s%n",
                accounted, revenue.toPlainString());
        }
    }

    public static void main(String[] args) {
        Simulator simulator = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Chỉ hai lát cắt; nguồn sự kiện ngoài đời vẫn tiếp tục.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:00:30Z"),
            row("E02", "O102", "C02", "PAID", "80000",
                "2026-11-01T09:01:10Z"),
            row("E03", "O103", "C01", "PAID", "50000",
                "2026-11-01T09:04:10Z"),
            row("E04", "O104", "C01", "CANCELLED", "30000",
                "2026-11-01T09:03:10Z"),
            row("E05", "O105", "C02", "PAID", "120000",
                "2026-11-01T09:05:20Z"),
            row("E06", "O106", "C99", "PAID", "50000",
                "2026-11-01T09:04:30Z")
        );

        List<RawEvent> chunk2 = List.of(
            row(" e02 ", "O102", "C02", " paid ", "80000",
                "2026-11-01T09:01:10Z"),
            row("E07", "O107", "C01", "PAID", "70000",
                "2026-11-01T09:02:00Z"),
            row("E08", "O108", "C02", "PAID", "50000",
                "2026-11-01T09:06:00Z"),
            row("E09", "O109", "C01", "PAID", "30000",
                "2026-11-01T09:07:20Z"),
            row("E10", "O110", "C02", "PAID", "bad",
                "2026-11-01T09:06:10Z"),
            row("E11", "O111", "C02", "PAID", "40000",
                "2026-11-01T09:09:50Z"),
            row("E12", "O112", "C01", "PAID", "60000",
                "2026-11-01T09:10:15Z")
        );

        chunk1.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:05:00Z"));

        chunk2.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:10:00Z"));

        simulator.printSummary();
    }
}
```

### 9.3. Kết quả dự kiến

```text
EMIT 2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
EMIT 2026-11-01T09:00:00Z | Nam | count=1 | revenue=80000
EMIT 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
EMIT 2026-11-01T09:05:00Z | Nam | count=3 | revenue=210000
received=13 invalid=1 duplicates=1 late=1 filtered=1 unmatched=1 included=8 emittedWindows=4 openWindows=1
accounted=8 totalRevenue=530000
```

### 9.4. Vì sao kết quả này đúng?

- **Cửa sổ 09:00–09:05**: Bắc có `E01 + E03 = 150000`, Nam có `E02 = 80000`. Khi watermark tiến tới `09:05`, hai nhóm được phát.
- **Cửa sổ 09:05–09:10**: Nam có `E05 + E08 + E11 = 120000 + 50000 + 40000 = 210000`, Bắc có `E09 = 30000`. Chúng được phát khi watermark tiến tới `09:10`.
- **Cửa sổ 09:10–09:15**: Bắc có `E12 = 60000` và **còn mở**; chưa có dòng `EMIT` cho nó.
- `E02` bị gửi lại ở đợt 2, vẫn cùng nội dung chuẩn hóa và `eventId` nên **không cộng trùng**.
- `E07` xảy ra `09:02` nhưng đến sau khi watermark lên `09:05`: demo xử lý là **late**, không cộng `70000`. Một hệ thống khác có thể chấp nhận và phát hiệu chỉnh nếu chính sách yêu cầu.
- `E10` có amount không hợp lệ; `E04` là `CANCELLED`; `E06` không có khu vực tham chiếu. Cả ba **không** được cộng tiền vào báo cáo.
- `accounted=8` gồm số event đã đưa vào **4 nhóm được phát** cộng với **1 nhóm còn mở**; `totalRevenue=530000` chỉ là tổng theo chính sách dữ liệu đã chọn.

### 9.5. Đối soát

```text
received
  = invalid + duplicates + late + filtered + unmatched + included
  = 1 + 1 + 1 + 1 + 1 + 8
  = 13

included
  = SUM(closedWindow.count) + SUM(openWindow.count)
  = (2 + 1 + 1 + 3) + 1
  = 8

revenueInClosedWindows
  = 150000 + 80000 + 30000 + 210000
  = 470000

revenueInOpenWindows
  = 60000

totalRevenue
  = 470000 + 60000
  = 530000 VND
```

Phép đối soát trên đúng **13 lần nhận được mô phỏng**. Trong luồng thực tế, không có `receivedTotal` cuối cùng cho **mọi sự kiện của tương lai**; thay vào đó, đối soát theo **source position, khoảng thời gian, kỳ báo cáo, window/generation** hoặc một đoạn log/snapshot đã chốt.

### 9.6. Giới hạn cố ý của mã minh họa

- `chunk1` và `chunk2` là **hai tập hữu hạn**, chỉ mô phỏng hai lần đọc của một nguồn sống. Đừng diễn giải đây là hệ thống Kafka Streams, Flink hay một engine streaming.
- Watermark được gọi **thủ công**; mã không suy ra tiến triển event time từ partition, không xử lý watermark cho nguồn idle và không cho phép late-event update.
- `seenByEvent` giữ **mọi eventId hợp lệ**, kể cả bản đã bị late/filtered/unmatched; trong luồng dài hạn sẽ tăng bộ nhớ. Production cần state backend, TTL/phạm vi chống trùng, hoặc unique constraint bền vững phù hợp SLA.
- `published` là một `List` để đối soát; ở hệ thống thật, kết quả đóng cửa sổ được ghi vào sink theo khóa `(windowStart, region, resultVersion)` và dọn state theo hợp đồng.
- Các window chỉ có **khóa có sự kiện được nhận**. Nếu cần hiển thị các vùng/cửa sổ không có đơn với giá trị 0, phải kết hợp một danh mục vùng và lịch cửa sổ theo nghiệp vụ.
- Dữ liệu mẫu là **sự kiện thanh toán độc lập**; không có việc sửa cùng `orderId`. Nếu nguồn gửi **snapshot đơn hàng nhiều phiên bản**, việc chỉ dedup theo `eventId` là không đủ: phải quản lý trạng thái thắng, update và retraction.
- Ví dụ chạy tuần tự trong một JVM. `HashMap` ở đây không thread-safe; nó không tự khôi phục offset, state hay output sau crash.
- Không có chính sách tiền khác VND, refund, reference version hoặc event-time timezone khác; những yêu cầu ấy cần bổ sung schema, join và kiểm chứng.

## 10. Vì sao `collect`/`sorted` toàn luồng không phù hợp với nguồn vô hạn?

Một tập hữu hạn có thể dùng:

```java
List<Order> result = orders.stream()
    .filter(Order::isPaid)
    .sorted(Comparator.comparing(Order::occurredAt))
    .toList();
```

Với một nguồn thực sự tiếp tục phát sinh không có điểm kết thúc, việc cố **thu gom toàn bộ phần tử** trước khi có kết quả sẽ không thể hoàn tất trong điều kiện bình thường. Việc yêu cầu **sắp xếp toàn cục** tất cả sự kiện theo event time cũng không có “dòng cuối cùng” để kết thúc.

Các lựa chọn thường dùng:

- Xử lý từng event bằng phép `map`/`filter` độc lập.
- Gom nhóm theo **key + window**, chỉ giữ aggregate cần thiết.
- Tìm `min`/`max` lũy kế bằng state theo khóa, chấp nhận kết quả thay đổi khi có event mới.
- Giữ **Top-K** với cấu trúc hữu hạn theo khóa/window, thay vì toàn bộ event.
- Tạo **snapshot/đoạn hữu hạn** của luồng rồi chạy batch/historical analysis khi cần kết quả hoàn chỉnh đến một mốc rõ ràng.

**Không phải mọi phép Stream API đều bất khả thi trên nguồn sinh liên tục.** Các phép tiêu thụ có giới hạn như `limit(100)` có thể kết thúc sau số phần tử yêu cầu, nhưng `limit(100)` cũng **không định nghĩa 100 bản nào theo event time** nếu nguồn không có thứ tự phù hợp.

## 11. Backpressure và điều tiết tải trong luồng liên tục

Giả sử nguồn phát **5.000 sự kiện/giây**, consumer xử lý ổn định **3.000 sự kiện/giây**. Nếu không có dropping hay cơ chế giảm tốc, backlog có xu hướng tăng khoảng **2.000 sự kiện/giây** trong thời gian điều kiện này kéo dài.

Sau 10 phút, độ tăng backlog lý thuyết có thể khoảng:

\[
(5000 - 3000)\times600 = 1{,}200{,}000\ \text{sự kiện}.
\]

Đây là một **ví dụ tính toán lý tưởng hóa**, chưa xét retry, thay đổi tải, buffering và chi phí lưu trữ; nó cho thấy tại sao “đọc liên tục” cần kiểm soát tốc độ chứ không chỉ vòng lặp `while(true)`.

### 11.1. Backpressure là gì?

**Backpressure** là cơ chế để downstream báo rằng **không thể tiếp tục nhận dữ liệu ở tốc độ hiện tại**, nhờ đó upstream hoặc bộ đệm có thể giảm tốc, trì hoãn, cân bằng tải hoặc điều chỉnh hành vi theo khả năng của hệ thống.

Biện pháp vận hành có thể gồm:

1. Sử dụng broker/log có buffering và consumer có cơ chế poll/ack/offset phù hợp.
2. Giới hạn số sự kiện đang xử lý đồng thời, batch size, queue capacity và số request đến sink.
3. Tối ưu `map/filter`, pre-aggregate theo key trước khi shuffle hoặc join khi hợp đồng cho phép.
4. Tăng số worker/partition **trong giới hạn của kiến trúc khóa/state**.
5. Theo dõi `consumer lag`, độ trễ event-to-output, watermark lag, checkpoint time, memory và disk.
6. Ưu tiên bảo đảm **không làm mất sự kiện quan trọng**; nếu phải dropping/sampling, cần chính sách, số liệu và tác động nghiệp vụ minh bạch.

**Buffer không vô hạn.** Nếu nguồn liên tục nhanh hơn khả năng xử lý trong một khoảng đủ dài, tăng RAM hoặc hàng đợi chỉ trì hoãn vấn đề. Dữ liệu vẫn có thể vượt retention, làm SLA bị trễ hoặc state tăng quá mức.

### 11.2. Key skew và fan-out

Một `customerId` rất nóng có thể dồn dữ liệu vào một worker. Một join giữa hai stream có nhiều bản cùng khóa có thể tạo rất nhiều cặp kết quả. Khi đo tải, không chỉ nhìn **số event đầu vào** mà còn cả **số dòng sau join**, số key state và số bản output.

## 12. Giao nhận, checkpoint và khả năng phục hồi

### 12.1. Các mô hình thường gặp

| Mô hình | Ý nghĩa khái quát | Hệ quả cần quan tâm |
|---|---|---|
| **At-most-once** | Trong phạm vi được định nghĩa, có thể mất event nhưng không chủ động phát lại | Phải cân nhắc mức mất dữ liệu cho phép |
| **At-least-once** | Event không bị mất trong điều kiện cam kết, nhưng có thể được xử lý hơn một lần | Dedup/idempotency, kiểm tra xung đột |
| **Exactly-once** | Tác động kết quả được bảo đảm một lần **trong phạm vi triển khai cụ thể** | Phải kiểm tra source, state, checkpoint và sink cùng tham gia |

Không có một nhãn giao nhận nào tự bảo đảm rằng **mọi API HTTP hoặc hệ thống bên ngoài** được gọi đúng một lần. Chẳng hạn, một streaming engine có exactly-once cho state nội bộ vẫn có thể gọi API thanh toán bên ngoài nhiều lần nếu không dùng idempotency key hoặc transaction/outbox phù hợp.

### 12.2. Tại sao checkpoint cần gắn state với tiến độ đọc?

Một consumer đã xử lý `E01` và cộng `100000` vào state. Ngay sau đó tiến trình crash. Nếu offset chưa được lưu nhất quán với state:

- **State đã cộng, offset cũ:** replay `E01` có thể cộng lại.
- **Offset mới, state cũ:** `E01` có thể bị bỏ qua dù chưa đóng góp.
- **State và offset khôi phục nhất quán:** hệ thống có thể tiếp tục theo bảo đảm của engine.

State checkpoint và tiến độ nguồn phải được phối hợp; sink bên ngoài cũng cần bảo đảm tương thích nếu kết quả đã được ghi trước khi crash.

### 12.3. Dữ liệu trùng và xung đột

Chống trùng theo `eventId` chỉ chính xác nếu nguồn cam kết `eventId` định danh duy nhất sự kiện logic. Có ba trường hợp:

- **Cùng ID, cùng payload đã chuẩn hóa:** replay; không cộng lần hai.
- **Cùng ID, payload khác:** xung đột; cách ly/không công bố tùy hợp đồng.
- **ID khác, cùng orderId/version:** có thể trùng phiên bản nghiệp vụ; phải có chính sách ở **cấp business key**, không chỉ eventId.

TTL của dedup state quyết định phạm vi chống trùng. Một event phát lại **sau thời gian TTL** có thể bị coi là mới; nếu yêu cầu không bao giờ tính trùng, cần thêm ràng buộc bền vững hoặc cơ chế truy nguyên ngoài RAM.

## 13. Batch, micro-batch và streaming cùng giải quyết một bài toán

| Đặc điểm | Batch | Micro-batch | Streaming xử lý theo sự kiện |
|---|---|---|---|
| **Đầu vào** | Tập đã chốt theo run/snapshot | Các đoạn hữu hạn liên tục nối tiếp | Nguồn tiếp diễn, xử lý khi event đến |
| **Điểm kết thúc** | Có đối với một run | Có đối với từng micro-batch, không nhất thiết có đối với toàn nguồn | Không có mặc định cho toàn nguồn |
| **Độ trễ đầu ra** | Theo lịch và thời gian job | Phụ thuộc chu kỳ micro-batch | Có thể thấp hơn, phụ thuộc pipeline và sink |
| **State** | Theo run/chunk, có thể lưu checkpoint | Có thể giữ xuyên các micro-batch | Thường keyed/window state liên tục |
| **Xử lý late events** | Backfill/correction theo run | Chính sách window và cập nhật giữa batches | Watermark/window/side output/retraction |
| **Đối soát** | Theo manifest, snapshot, run | Theo từng batch/offset/window | Theo position, window, result version |
| **Khả năng phân tán** | Shuffle, partition, retry | Phân phối từng đợt | Phân vùng theo key, state backend, checkpoint |

**Micro-batch không có nghĩa toàn bộ nguồn trở nên hữu hạn.** Một micro-batch có thể kết thúc, nhưng sau đó có micro-batch tiếp theo. Khi đánh giá độ đúng, phải biết **state và vị trí nguồn có được giữ nhất quán giữa các đợt không**.

### 13.1. Kết hợp snapshot lịch sử với CDC/live stream

Một hệ thống thường cần:

```mermaid
flowchart TB
    A["Snapshot tại mốc nguồn H"] --> B["Batch/rebuild vào staging"]
    C["CDC / live log sau H"] --> D["Catch-up + dedup/version"]
    B --> E["State/materialized view V2"]
    D --> E
    E --> F["Đối soát nguồn + group"]
    F --> G["Atomic publish generation"]
```

Cần xác định đúng mốc nguồn `H`, đặc biệt khi có nhiều partition, và xử lý vùng chồng giữa snapshot và CDC. **High-water mark của log không phải watermark của event time**: một thay đổi nằm sau `H` có thể sửa giao dịch thuộc kỳ cũ.

Khi chạy bù, không được để bản lịch sử đến sau overwrite state mới. Với nguồn snapshot phiên bản, có thể dùng conditional upsert theo business version; với kết quả tái tính toàn bộ, nên dùng staging, catch-up và cutover có kiểm chứng.

## 14. Xử lý phân tán: nhiều partition không tạo thứ tự toàn cục

### 14.1. Khóa partition ảnh hưởng khả năng xử lý đúng

Nếu mọi sự kiện của cùng `orderId` được partition theo `orderId` một cách nhất quán, một worker có thể duy trì trạng thái theo đơn dễ hơn. Nếu cùng đơn xuất hiện ở nhiều partition hoặc nhiều nguồn, cần cơ chế tái phân vùng hoặc phối hợp state để tránh cập nhật sai thứ tự.

Trên một partition có thể có offset tăng, nhưng **không thể suy ra** mọi event trên mọi partition có một thứ tự thời gian chung.

### 14.2. Tính kết hợp của accumulator

Với doanh thu theo `(region, windowStart)`, mỗi bản ghi hợp lệ đóng góp cặp:

\[
(\mathrm{count},\mathrm{sumAmount}) = (1,\mathrm{amount}).
\]

Hai phần kết quả có thể gộp:

\[
(c_1,s_1)\oplus(c_2,s_2)=(c_1+c_2,\ s_1+s_2).
\]

Tính kết hợp này cho phép partial aggregation theo partition, sau đó merge theo key. Nhưng phải đảm bảo **mỗi event chỉ đóng góp một lần theo hợp đồng**. Nếu cùng ID tồn tại ở hai partition và cả hai đã cộng rồi mới merge, phép cộng đúng về toán học vẫn cho kết quả nghiệp vụ sai.

Với weighted average, gộp `(weightedSum, weightSum)`, không lấy trung bình cộng của các average đã làm tròn. Với exact percentile, median hoặc cập nhật/xóa, cấu trúc state phải giàu hơn một `SUM`.

### 14.3. Tính nhất quán của kết quả công bố

Khi nhiều worker tạo output, một cửa sổ có thể nhận bản **provisional**, bản **final theo watermark** và bản **correction**. Sink nên dùng khóa ổn định như `(metric, region, windowStart)` và `resultVersion`, đồng thời quản lý commit để bản cũ không ghi đè bản mới.

Nếu không có cơ chế version/upsert, dashboard có thể hiển thị nhiều dòng “doanh thu 09:00–09:05” và cộng trùng chúng.

## 15. Đối soát một luồng vẫn tiếp diễn bằng cách nào?

Không thể đợi “toàn bộ luồng” kết thúc. Thay vào đó, đối soát các **phạm vi có thể chốt**:

1. **Theo vị trí nguồn:** các offset/sequence đã xác nhận trên từng partition.
2. **Theo cửa sổ event time:** số event được nhận/chấp nhận/loại và kết quả theo `(key, window)`.
3. **Theo snapshot/version:** tập dữ liệu nguồn và tham chiếu cùng thời điểm đã chốt.
4. **Theo generation báo cáo:** kết quả đã được build, bắt kịp và publish một cách nhất quán.
5. **Theo bản ghi hợp lệ:** đếm `received, invalid, duplicate, late, filtered, unmatched, included` với các nhánh loại trừ nhau.

### 15.1. Mỗi bản ghi bị loại cần có lý do

Đối với dữ liệu tài chính, việc chỉ biết “đã xử lý 100.000 event” là chưa đủ. Cần thêm:

| Chỉ số | Điều cần kiểm chứng |
|---|---|
| `received_count` | Số lần nhận thực tế theo nguồn và mốc offset |
| `invalid_count` | Payload không parse/validate được, mã lỗi cụ thể |
| `duplicate_count` | Số lần replay cùng sự kiện logic |
| `conflict_count` | Cùng ID nhưng nội dung khác, không chọn tùy tiện |
| `late_count` / `late_amount` | Bản đến sau watermark/TTL và tác động số tiền |
| `filtered_count` | Hợp lệ nhưng không thuộc chỉ số nghiệp vụ |
| `unmatched_count` | Thiếu tham chiếu khi join, không biến mất âm thầm |
| `included_count` | Đóng góp thực sự vào state |
| `open_window_keys` / `state_bytes` | Tài nguyên và số cửa sổ còn chờ |
| `published_versions` / `correction_count` | Theo dõi các phiên bản của kết quả |
| `consumer_lag` / `watermark_lag` | Mức chậm so với nguồn và event time |
| `checkpoint_failures` / `sink_errors` | Nguy cơ sai lệch sau restart/retry |

Số event **late** có thể nhỏ nhưng mang tiền lớn. Vì vậy ngoài count cần đối soát giá trị tiền và nguồn sự kiện bị loại. Dữ liệu nhạy cảm trong luồng lỗi cần tuân thủ chính sách lưu trữ/ẩn thông tin của tổ chức.

### 15.2. Kiểm thử xác định trên một đoạn luồng hữu hạn

Để kiểm thử một pipeline streaming, có thể đưa **tập event mẫu hữu hạn** vào một hàm chuyển trạng thái rồi so sánh kết quả với tính toán độc lập. Điều này không biến hệ thống production thành batch; nó chỉ giúp logic có thể kiểm tra tái lập.

Ví dụ với bài Java:

- Đảo thứ tự hai bản **cùng cửa sổ nhưng đều đến trước watermark**: aggregate cuối phải giống nhau.
- Cho bản `09:02` đến **sau watermark 09:05**: xác minh chính sách late như đã thiết kế.
- Gửi lại `E02`: không cộng trùng.
- Dùng `eventId=E02` nhưng amount khác: phải phát hiện xung đột.
- Dùng source snapshot của khách thiếu `C99`: đếm unmatched.
- Đưa sự kiện đúng `09:05:00`: thuộc window 09:05, không vào 09:00.
- Giả lập consumer restart: kiểm tra trạng thái offset và sink giữ idempotency.
- Tăng tốc độ sự kiện: kiểm tra queue bounded, lag, checkpoint và backpressure.

### 15.3. Phân biệt đúng một phần với đúng toàn diện

Một chương trình có thể tính đúng `SUM` trên các event nó **đã nhận**, nhưng vẫn sai báo cáo vì:

- Nguồn bị mất sự kiện do retention.
- Consumer bỏ sót một partition.
- Thời gian từ nguồn sai.
- Join với bảng tham chiếu không đúng phiên bản.
- Sự kiện late bị bỏ nhưng báo cáo lại được mô tả là “đầy đủ”.
- Sink ghi chồng một phiên bản cũ lên bản mới.

Vì vậy phải kiểm chứng **source → transformation → state → output**, không chỉ riêng hàm cộng.

## 16. Những sai lầm thường gặp

- **“Luồng là một danh sách dài”**: không có phạm vi cuối xác định để `collect` toàn bộ.
- **“Java Stream là Kafka Stream”**: Stream API không tự có broker/checkpoint/watermark.
- **“Đọc tới offset mới nhất là đã có mọi giao dịch”**: dữ liệu đến muộn hoặc nguồn chưa phát vẫn có thể xuất hiện.
- **“Offset càng lớn thì eventTime càng mới”**: thứ tự trong log khác thứ tự nghiệp vụ.
- **“Không có event trong 1 phút thì luồng đã hết”**: không có thông điệp không đồng nghĩa đã kết thúc.
- **“Cửa sổ đã kết thúc nghĩa là không còn late event”**: cần watermark và chính sách trễ.
- **“Watermark là bằng chứng tất cả dữ liệu đã đến”**: watermark là tiến triển theo giả định/config.
- **“Lọc event trước khi parse/validate toàn bộ là luôn đúng”**: có thể không biết số và chất lượng dữ liệu đã bỏ.
- **“Đã `distinct` eventId là đủ cho mọi cập nhật”**: version nghiệp vụ và refund có ngữ nghĩa riêng.
- **“Giữ tất cả ID trong HashSet không có vấn đề”**: state tăng không giới hạn nếu luồng dài hạn.
- **“Hết TTL vẫn chống trùng vĩnh viễn”**: bản replay sau TTL có thể bị nhận như mới.
- **“Cộng các sum partition luôn đúng”**: sai nếu cùng event được cộng nhiều nơi.
- **“Đã có checkpoint thì API ngoài chắc chắn gọi một lần”**: exactly-once có phạm vi cụ thể.
- **“Thêm queue lớn là chữa được mọi overload”**: backlog vẫn tăng nếu tải vượt năng lực dài hạn.
- **“Late event bị bỏ thì không cần báo cáo”**: phải đo tác động và lý do.
- **“Kết quả đã publish không thay đổi”**: correction/retraction có thể cần thiết.
- **“Một micro-batch kết thúc nghĩa là cả nguồn đã kết thúc”**: micro-batch chỉ là lát cắt hữu hạn.

## 17. Câu hỏi và bài tập thực hành

1. Giải thích sự khác nhau giữa file batch đã chốt, `List<Order>` và luồng sự kiện liên tục về **khả năng biết điểm kết thúc**.
2. Một consumer không nhận event trong 10 phút. Vì sao không được suy ra toàn bộ luồng đã hoàn tất?
3. Sự kiện `A` xảy ra lúc 09:02, sự kiện `B` xảy ra lúc 09:06 nhưng `A` đến sau `B`. Bạn dùng trục thời gian nào để group doanh thu theo lúc phát sinh?
4. Với cửa sổ `[09:00,09:05)` và `[09:05,09:10)`, sự kiện đúng 09:05:00 thuộc cửa sổ nào? Vì sao cần ranh giới nửa mở?
5. Watermark hiện tại là 09:05, sau đó nhận sự kiện 09:02. Nêu ba chính sách có thể áp dụng và tác động của từng chính sách tới kết quả công bố.
6. Dữ liệu có tốc độ đến 5.000/s nhưng xử lý 3.000/s trong 10 phút. Backlog lý tưởng hóa tăng bao nhiêu? Những metric nào giúp phát hiện?
7. Một `HashSet<eventId>` giữ mãi trong RAM; điều gì xảy ra khi hệ thống nhận hàng tỷ event? TTL giải quyết và tạo ra rủi ro gì?
8. Với ví dụ Java, tính số tiền trong các cửa sổ đã `EMIT` và số tiền vẫn nằm trong cửa sổ còn mở. Vì sao tổng là `530000`?
9. Tại sao `E02` ở đợt 2 không làm tăng doanh thu? Điều gì xảy ra nếu cùng eventId nhưng amount khác?
10. Thay chính sách `late=drop` bằng chính sách **chấp nhận correction**. Cần thêm state, version kết quả và hợp đồng sink nào?
11. So sánh `OrderPaid` và `RefundIssued`. Vì sao không được khử trùng theo `orderId` rồi chỉ giữ sự kiện mới nhất?
12. Nếu hai partition chứa sự kiện của cùng order, một `Map` ở từng worker có phát hiện trùng toàn cục không? Có thể partition lại hoặc phối hợp thế nào?
13. Một job batch được chạy để tính lại ngày hôm qua từ event log. Cần chốt những gì để lần chạy khác vẫn có thể đối soát: snapshot, time scope, reference version, offset và contract?
14. Giải thích vì sao checkpoint state và source offset phải nhất quán khi consumer crash. Sink có cần cơ chế idempotency riêng không?
15. Thiết kế dashboard vận hành cho một pipeline sự kiện: ít nhất tám metric về tốc độ đến, xử lý, consumer lag, watermark lag, state size, late events, duplicates và checkpoint.
16. Hãy mô tả một phép tổng hợp **không thể tính chính xác từ `SUM/COUNT` state cũ**, ví dụ median hoặc chuyển ngày UTC sang ngày địa phương; cần lưu thêm hoặc phát lại dữ liệu nào?

**Ghi nhớ:** **Luồng sự kiện không có điểm kết thúc cố định** nghĩa là nguồn có thể tiếp tục sinh dữ liệu, không thể đợi “đọc xong tất cả” để mới xử lý. Hãy dùng phép biến đổi độc lập khi có thể; khi cần dedup, join, gom nhóm hoặc tổng hợp, thiết kế **state có khóa và vòng đời rõ**, chia phạm vi bằng **window**, dùng **watermark và chính sách late events** để công bố, đồng thời theo dõi **offset, retry, checkpoint, backpressure và nguồn dữ liệu**. Java Collections/Stream API hữu ích để viết và kiểm thử logic của từng sự kiện hoặc lát cắt, nhưng xử lý streaming/phân tán còn cần nền tảng vận hành bền vững. Trong **DATA_PROCESSING**, kết quả chỉ đáng tin khi các bước chuẩn hóa, lọc, biến đổi, join, tổng hợp và đối soát thống nhất về **thời gian, khóa, phiên bản, phạm vi và bảo đảm ghi**.
