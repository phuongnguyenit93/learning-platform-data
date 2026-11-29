# Thời gian sự kiện (event time) và thời gian xử lý (processing time)

> **Thời gian và cửa sổ · DATA_PROCESSING** — Khi dữ liệu được xử lý theo luồng, một sự kiện **xảy ra** vào lúc này nhưng có thể được hệ thống **nhận và xử lý** nhiều giây, nhiều phút hoặc nhiều ngày sau đó. Nếu pipeline nhầm lẫn thời gian sự kiện (*event time*) với thời gian xử lý (*processing time*), báo cáo doanh thu theo ngày, cửa sổ năm phút, phép join theo thời gian và việc phát hiện sự kiện đến muộn có thể sai ngay cả khi phép `SUM` hoặc `COUNT` được lập trình chính xác. Bài học này định nghĩa hai trục thời gian, thiết kế cửa sổ và watermark, rồi minh họa bằng Java 17 Collections/Stream API trong bối cảnh chuẩn hóa, lọc, biến đổi, ghép, gom nhóm, tổng hợp, đối soát, batch, streaming và xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt rõ **event time**, **ingestion time** và **processing time**; biết chúng do thành phần nào tạo ra và phục vụ câu hỏi nào.
2. Giải thích vì sao thứ tự sự kiện đến consumer có thể khác thứ tự sự kiện xảy ra, nhất là khi có mạng chậm, queue backlog, retry, backfill hoặc nhiều partition.
3. Chọn trục thời gian phù hợp cho **báo cáo kinh doanh**, **phân tích hành vi**, **SLA xử lý** và **giám sát tải hệ thống**.
4. Chuẩn hóa timestamp sang `Instant`, phân biệt UTC offset và `ZoneId`, xây ranh giới cửa sổ và ngày kinh doanh `[start,end)`.
5. Mô tả cách **tumbling**, **sliding**, **session windows**, **watermark**, **trigger** và **allowed lateness** tác động đến kết quả.
6. Triển khai mô phỏng Java 17 trong đó **cùng các giao dịch hợp lệ** cho tổng doanh thu như nhau nhưng phân nhóm khác nhau khi chọn event time hoặc processing time.
7. Đề xuất cách xử lý sự kiện đến muộn: ghi nhận rồi loại, cập nhật/retract kết quả hoặc backfill một phiên bản báo cáo mới.
8. Kiểm chứng state, dedup, join theo thời gian, checkpoint, retry, backpressure và hành vi phân tán mà không đánh đồng Java Stream API với một streaming engine.

## 2. Một sự kiện có thể có nhiều timestamp

Xét một đơn hàng đã thanh toán:

```json
{
  "eventId": "E100",
  "orderId": "O100",
  "eventType": "OrderPaid",
  "amountVnd": "100000",
  "occurredAt": "2026-11-01T09:02:00Z",
  "receivedAt": "2026-11-01T09:07:00Z",
  "processedAt": "2026-11-01T09:08:00Z"
}
```

Ba thời điểm trên không phải ba cách viết của cùng một timestamp. Chúng biểu thị **ba mốc khác nhau** trên hành trình của sự kiện.

| Trục thời gian | Định nghĩa | Ai thường gắn? | Câu hỏi thường trả lời |
|---|---|---|---|
| **Event time** (`occurredAt`) | Thời điểm sự kiện nghiệp vụ thực sự xảy ra theo nguồn | Hệ thống nghiệp vụ/thiết bị/producer | Đơn được thanh toán lúc nào? Thuộc ngày hoặc cửa sổ kinh doanh nào? |
| **Ingestion time** (`receivedAt`) | Thời điểm tầng tiếp nhận/broker hoặc hệ thống ghi nhận sự kiện | Gateway/collector/broker | Dữ liệu đã tới hệ thống từ khi nào? |
| **Processing time** (`processedAt`) | Thời điểm operator/worker xử lý sự kiện | Consumer/stream processor | Worker đã làm việc lúc nào? Có đang bị lag không? |

Ngoài ra có thể có `producedAt`, `committedAt`, `publishedAt` hoặc `sourcePosition`. Những trường đó hữu ích, nhưng không được tự suy rằng chúng tương đương `occurredAt`.

### 2.1. Event time gắn với nghiệp vụ

Event time thường phù hợp khi câu hỏi nói về **thời điểm sự việc xảy ra**:

- Doanh thu theo **ngày bán hàng**.
- Số người truy cập trong cửa sổ 5 phút **theo lúc họ truy cập**.
- Phát hiện chuỗi hành vi: thanh toán thất bại ba lần trong 10 phút **theo thời điểm phát sinh**.
- Join một giao dịch với phiên bản khách hàng **có hiệu lực lúc giao dịch xảy ra**.
- Tính số đơn có `createdAt` thuộc một chiến dịch nhất định.

Event time **không mặc nhiên đáng tin**. Đồng hồ thiết bị có thể sai; dữ liệu nguồn có thể thiếu offset; timestamp có thể bị sửa; thiết bị offline nhiều ngày rồi mới đồng bộ. Vì vậy cần hợp đồng nguồn và kiểm tra chất lượng timestamp.

### 2.2. Processing time gắn với việc chương trình xử lý

Processing time thường phù hợp khi câu hỏi nói về **hệ thống đang hoạt động ra sao**:

- Số thông điệp worker xử lý **trong phút hiện tại**.
- Lượng request đến một endpoint hoặc tác vụ xử lý trong cửa sổ gần nhất.
- Thời gian xử lý một batch/operator.
- Tần suất thực hiện phép ghi, hoạt động của worker, hoặc queue throughput.

Processing time có thể thay đổi đáng kể giữa hai lần **replay cùng dữ liệu**. Nếu sự kiện phát sinh hôm qua được xử lý lại hôm nay, processing-time window của nó thuộc **hôm nay**. Đây là hành vi hợp lý khi giám sát worker, nhưng sai nếu người dùng cần doanh thu của **ngày hôm qua**.

### 2.3. Ingestion time là trục thứ ba, không phải trung bình của hai trục trên

Một collector nhận event lúc `09:07`, nhưng consumer xử lý lúc `09:08`. Ingestion time có thể giúp đo:

\[
\mathrm{ingestDelay} = \mathrm{receivedAt}-\mathrm{occurredAt}
\]

\[
\mathrm{queueAndProcessingDelay}
= \mathrm{processedAt}-\mathrm{receivedAt}.
\]

Hai độ trễ không được giả định luôn dương nếu đồng hồ nguồn hoặc các thành phần không đồng bộ. Ngoài ra, “ingestion time” có thể được định nghĩa là lúc broker append log, lúc gateway nhận, hoặc lúc event vào một cụm xử lý; **chọn và công bố một định nghĩa cụ thể**.

### 2.4. Source offset không phải timestamp

Offset/sequence mô tả **vị trí đọc/ghi trong một nguồn log**, đặc biệt hữu ích cho checkpoint và tiếp tục đọc sau lỗi. Nó không mặc nhiên là thời điểm xảy ra sự kiện.

Một partition có thể chứa:

```text
offset 101: eventTime=09:06
offset 102: eventTime=09:02
offset 103: eventTime=09:07
```

Offset tăng, nhưng event time có thể giảm. Trên nhiều partition, không nên giả định có một thứ tự offset toàn cục nếu hệ thống không cung cấp giao thức tương ứng.

## 3. Ví dụ trực quan: cùng sự kiện, hai cách gán cửa sổ

Xét cửa sổ năm phút theo UTC:

```text
Cửa sổ A: [09:00, 09:05)
Cửa sổ B: [09:05, 09:10)
Cửa sổ C: [09:10, 09:15)
```

| Event | Event time | Processing time | Amount | Theo event time | Theo processing time |
|---|---|---|---:|---|---|
| E01 | 09:00:30 | 09:01:00 | 100000 | A | A |
| E02 | 09:04:50 | 09:05:02 | 80000 | **A** | **B** |
| E03 | 09:05:10 | 09:05:20 | 50000 | B | B |
| E09 | 09:07:40 | 09:10:03 | 20000 | **B** | **C** |

Với cả bốn bản ghi, **tổng** là `250000 VND` dù chọn cách nhóm nào. Nhưng:

- Event time: A = `180000`, B = `70000`.
- Processing time: A = `100000`, B = `130000`, C = `20000`.

**Một tổng toàn cục giống nhau không chứng minh báo cáo thời gian đúng.** Khi đổi trục thời gian, dữ liệu bị phân phối sang những nhóm khác nhau. Nếu KPI được định nghĩa theo ngày giao dịch mà pipeline dùng processing time, sai lệch có thể không hiện ra ở tổng tiền cả tháng nhưng xuất hiện ở từng ngày.

### 3.1. Minh họa dòng thời gian

```mermaid
flowchart LR
    A["E02 xảy ra<br/>09:04:50"] --> B["Hệ thống nhận<br/>sau 09:05"]
    B --> C["Worker xử lý<br/>09:05:02"]
    A --> D["Event-time window<br/>[09:00,09:05)"]
    C --> E["Processing-time window<br/>[09:05,09:10)"]
```

Điểm khác nhau ở đây là **trục thời gian dùng gán key**, không phải thuật toán cộng. Điều này đặc biệt quan trọng khi người học dùng Java Stream API để `groupingBy` ngày hoặc cửa sổ.

## 4. Chọn trục thời gian theo hợp đồng chỉ số

| Câu hỏi | Trục thường phù hợp | Vì sao? |
|---|---|---|
| Doanh thu của ngày 01/11 ở Việt Nam | **Event time** theo `Asia/Ho_Chi_Minh` | Đơn thuộc ngày thực sự thanh toán |
| Số giao dịch xảy ra mỗi 5 phút | **Event time** | Khôi phục chuỗi thời gian nghiệp vụ |
| Số event được broker nhận mỗi phút | **Ingestion time** | Phản ánh tốc độ tiếp nhận của hệ thống |
| Số event worker xử lý mỗi phút | **Processing time** | Phản ánh throughput vận hành |
| Tỷ lệ đơn xử lý trong 30 giây sau phát sinh | **Hai timestamp** | Đo `processedAt - occurredAt` |
| Độ trễ broker → consumer | **Ingestion + processing** | Đo chờ queue và xử lý |
| Tỷ lệ sự kiện đến trễ | **Event + ingestion/processing** | Định nghĩa độ trễ và ngưỡng |
| Join một đơn với vùng khách khi đơn xảy ra | **Event time** | Chọn đúng bản tham chiếu lịch sử |
| Số API call được chạy trong phút gần nhất | **Processing time** | Đo tải tại thời điểm call thực hiện |

**Quy tắc:** câu hỏi là “sự kiện **xảy ra khi nào**?” thì ưu tiên event time; là “hệ thống **xử lý khi nào**?” thì dùng processing time. Tuy nhiên, đây là gợi ý khởi đầu, không thay thế định nghĩa chỉ số cụ thể.

## 5. Chuẩn hóa thời điểm bằng Java 17 trước khi nhóm

Dữ liệu có thể đến dưới các biểu diễn khác nhau:

```text
2026-11-01T09:00:00Z
2026-11-01T16:00:00+07:00
```

Hai chuỗi này cùng mô tả **một thời điểm tuyệt đối**. Java `OffsetDateTime` có thể parse chuỗi có offset rồi chuyển thành `Instant`:

```java
import java.time.*;

Instant a = OffsetDateTime
    .parse("2026-11-01T09:00:00Z")
    .toInstant();
Instant b = OffsetDateTime
    .parse("2026-11-01T16:00:00+07:00")
    .toInstant();

System.out.println(a.equals(b)); // true
```

### 5.1. Đừng dùng `LocalDateTime` như một `Instant` chưa ghi rõ vùng

`2026-11-01T09:00:00` không có offset/zone. Nó là một **giờ địa phương** chưa thể ánh xạ duy nhất sang trục thời gian tuyệt đối. Nếu nguồn chỉ cung cấp giá trị này, hợp đồng phải nêu vùng nguồn và chính sách xử lý thời điểm mơ hồ/không tồn tại do DST.

Không tự giả định giờ nguồn là UTC chỉ vì server đang chạy ở UTC. Không dùng `ZoneId.systemDefault()` trong quy tắc xác định ngày nghiệp vụ, vì máy developer, container và production có thể có timezone khác nhau.

### 5.2. Offset và time zone khác nhau

- `ZoneOffset.ofHours(7)` biểu diễn offset `+07:00` cố định.
- `ZoneId.of("Asia/Ho_Chi_Minh")` biểu diễn **vùng địa lý có quy tắc theo thời gian**.
- `ZoneId.of("America/New_York")` có quy tắc DST; cùng giờ địa phương có thể **không tồn tại** hoặc **mơ hồ** tại ngày chuyển đổi.

`Instant` phù hợp để lưu mốc thực; `ZonedDateTime`/`LocalDate` phù hợp để **trình bày hoặc nhóm theo lịch** sau khi chọn zone. Không gán ngày từ chuỗi timestamp nguồn nếu báo cáo dùng zone khác.

### 5.3. Ngày kinh doanh có thể cắt khác UTC

Một sự kiện xảy ra:

```text
2026-11-01T17:10:00Z
```

sẽ là `2026-11-02T00:10+07:00` tại Việt Nam:

```java
Instant occurredAt = Instant.parse("2026-11-01T17:10:00Z");
LocalDate businessDay = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate(); // 2026-11-02
```

Nếu group theo ngày UTC, bản ghi vào **01/11**. Nếu group theo ngày kinh doanh Việt Nam, nó vào **02/11**. Cả hai là phép nhóm hợp lệ về kỹ thuật, nhưng chỉ một cách phù hợp với hợp đồng cụ thể.

### 5.4. Ranh giới nửa mở cho ngày địa phương

Để lấy sự kiện thuộc một ngày kinh doanh:

```java
LocalDate day = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

boolean inDay =
    !occurredAt.isBefore(start) && occurredAt.isBefore(end);
```

Khoảng `[start,end)` bao gồm `start` và loại `end` để sự kiện đúng nửa đêm không bị đếm hai lần. Trong vùng có DST, một ngày lịch có thể dài 23, 24 hoặc 25 giờ, nên không mặc định `end = start + 24 giờ`.

## 6. Phân cửa sổ theo event time và processing time

### 6.1. Tumbling window

Cửa sổ không chồng lấp:

```text
[09:00,09:05), [09:05,09:10), [09:10,09:15), ...
```

Một sự kiện chỉ thuộc **một** cửa sổ tumbling theo trục thời gian được chọn. Cửa sổ năm phút căn theo UTC epoch có thể xác định bằng:

\[
\mathrm{windowStart}(t)
=\left\lfloor\frac{\mathrm{epochSeconds}(t)}{300}\right\rfloor\cdot300.
\]

```java
static Instant fiveMinuteStart(Instant t) {
    long startSeconds = Math.floorDiv(
        t.getEpochSecond(), 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
```

`Math.floorDiv` giúp xử lý thời điểm trước Unix epoch chính xác về hướng làm tròn. Trong demo, kích thước cửa sổ được cố định theo **300 giây tuyệt đối**, không phải “5 phút lịch” theo một lịch có quy tắc đặc biệt.

### 6.2. Sliding window

Một cửa sổ dài 10 phút, trượt mỗi 5 phút:

```text
[09:00,09:10)
[09:05,09:15)
[09:10,09:20)
```

Sự kiện `09:07` xuất hiện ở **hai cửa sổ đầu**. Vì vậy nếu cộng tổng số bản ghi trên mọi sliding window, kết quả có thể lớn hơn số sự kiện duy nhất — đây là hệ quả của cách chia, không nhất thiết là trùng dữ liệu.

### 6.3. Session window

Session được xác định bằng **khoảng không hoạt động** trên từng khóa. Với ngưỡng 30 phút, những sự kiện của cùng người dùng cách nhau dưới ngưỡng có thể cùng một session.

Một sự kiện đến muộn có thể kết nối hai nhóm đã phát trước đó, buộc hệ thống **gộp session và cập nhật/retract output**. Vì vậy session window phụ thuộc nhiều hơn vào state và chính sách late events.

### 6.4. Window là phép chia phạm vi, không phải bằng chứng đủ dữ liệu

Tại đồng hồ hệ thống `09:05`, cửa sổ event time `[09:00,09:05)` có thể **chưa nhận đủ các sự kiện đã xảy ra trong đó**. Việc processing time đã vượt `09:05` không chứng minh event-time window có thể đóng đúng.

Ngược lại, processing-time window `[09:00,09:05)` phản ánh **những event được xử lý trong khoảng đồng hồ worker đó** theo định nghĩa của engine; nó không cố xếp những sự kiện “xảy ra sớm hơn nhưng đến muộn” về cửa sổ cũ.

## 7. Watermark giải quyết điều gì?

Với event-time windows, engine cần một tín hiệu về **mức tiến triển của thời gian sự kiện** để biết khi nào có thể phát hoặc dọn kết quả một cửa sổ. **Watermark** thường biểu diễn mức tiến triển ước tính: hệ thống dự kiến các event với timestamp cũ hơn watermark đã đến đủ theo giả định độ trễ của nguồn.

Ví dụ:

```text
Event time đã quan sát:
09:00, 09:01, 09:06, 09:04, 09:08

Watermark hiện tại: 09:05
→ cửa sổ [09:00,09:05) có thể được trigger.
→ một event mới có eventTime=09:02 là late so với watermark.
```

**Watermark không phải lời hứa tuyệt đối rằng không bao giờ còn sự kiện cũ.** Event cũ vẫn có thể xuất hiện vì nguồn offline, retry, backfill, clock skew hoặc partition chậm.

### 7.1. Watermark không phải processing time

Một lỗi phổ biến là đặt:

```text
watermark = currentSystemTime
```

mà không xét event-time lag. Nếu một nguồn đồng bộ hàng giờ, watermark bám sát đồng hồ hiện tại có thể khiến rất nhiều giao dịch hợp lệ bị coi là late.

Watermark thường được thiết kế dựa trên tiến triển event time và đặc điểm nguồn; ví dụ bounded out-of-orderness, watermark do nguồn phát, mốc do connector quản lý. **Thuật toán và mức bảo đảm phụ thuộc streaming engine.**

### 7.2. Trigger, allowed lateness và giữ state

Các khái niệm cần tách:

- **Watermark:** tín hiệu tiến triển event time.
- **Trigger:** điều kiện phát kết quả, chẳng hạn khi watermark vượt cuối cửa sổ hoặc mỗi phút processing time.
- **Allowed lateness:** chính sách cho phép tiếp nhận các event muộn một khoảng sau trigger đầu, theo cơ chế của engine.
- **State retention/TTL:** thời điểm dữ liệu trạng thái được dọn.
- **Result version:** cách phân biệt một kết quả đã được hiệu chỉnh với kết quả trước đó.

Một hệ thống có thể **phát tạm** khi chưa đủ dữ liệu, **phát khi watermark qua cửa sổ** và **phát bản sửa** nếu có event trễ được chấp nhận. Không có tên trạng thái `FINAL` nào tự chứng minh kết quả vĩnh viễn không thể thay đổi do điều chỉnh nghiệp vụ.

### 7.3. Ba chính sách xử lý late events

| Cách xử lý | Cần gì? | Đánh đổi |
|---|---|---|
| **Loại khỏi tính toán, ghi metric/side output** | Định nghĩa late và lý do loại | Kết quả đơn giản, có thể thiếu giao dịch hợp lệ |
| **Nhận late và cập nhật/retract kết quả cũ** | Còn state, sink hỗ trợ upsert/version, quy tắc dọn state | Số liệu đúng hơn trong khoảng trễ cho phép, vận hành phức tạp |
| **Chạy bù/tái tính một generation lịch sử** | Raw/event log, reference snapshot, staging, đối soát và cutover | Khắc phục muộn vượt TTL, tốn tài nguyên |

Quyết định phụ thuộc SLA, độ trễ nguồn, yêu cầu kế toán, chi phí lưu state và khả năng chạy lại. Bất kỳ nhánh loại nào cũng cần đếm **số event và tổng tiền ảnh hưởng** nếu là dữ liệu kinh doanh.

### 7.4. Nhiều partition và partition không hoạt động

Một stream có nhiều partition thường có tiến triển event time khác nhau. Một partition im lặng có thể khiến watermark toàn operator **không tiến** nếu engine cần chờ nó. Một cấu hình idle partition có thể giúp tiến watermark, nhưng khi partition đó hoạt động trở lại, event cũ có thể bị coi là late.

Không lấy `max(eventTime)` trên một partition làm kết luận rằng **mọi partition** đã vượt mốc đó. Cần theo dõi watermark lag, idle detection và các chính sách hợp nhất theo engine.

## 8. Event time và processing time trong phép biến đổi dữ liệu

### 8.1. `map` và `filter` không phụ thuộc thời gian — nếu không đọc đồng hồ

Các phép biến đổi thuần túy như chuẩn hóa mã khách, parse số tiền hoặc lọc `status=PAID` có thể cho cùng kết quả khi replay cùng một tập bản ghi. Nhưng một biểu thức như:

```java
// Không còn là phép biến đổi thuần túy trên payload:
boolean withinLastFiveMinutes = event.occurredAt()
    .isAfter(Instant.now().minusSeconds(300));
```

phụ thuộc **đồng hồ tại lúc chạy**. Chạy lại cùng event ngày mai sẽ cho kết quả khác. Nếu logic cần thời gian quan sát, nên truyền `clock` hoặc `asOf: Instant` một cách rõ ràng; nếu cần event-time window, dùng **occurredAt** đã parse và ranh giới có hợp đồng, không tự dùng `Instant.now()` trong từng dòng.

### 8.2. `groupingBy` cần key có thời gian và zone cụ thể

`groupingBy(e -> e.occurredAt().atZone(zone).toLocalDate())` tạo nhóm theo **ngày xảy ra** trong vùng.

`groupingBy(e -> e.processedAt().atZone(zone).toLocalDate())` tạo nhóm theo **ngày worker xử lý**.

Cú pháp trông giống nhau, nhưng ý nghĩa khác. Chọn đúng key là một phần của **hợp đồng chỉ số**, không chỉ quyết định đặt tên trường.

### 8.3. Join theo thời gian hiệu lực

Giả sử khách hàng `C01` thuộc Bắc trước `t1` rồi chuyển sang Nam:

```text
Customer C01:
  [t0, t1) → region=Bắc
  [t1, t2) → region=Nam
```

Nếu báo cáo cần vùng khách hàng **tại lúc đơn xảy ra**, join nên dùng `order.customerId` **và** điều kiện:

\[
\mathrm{validFrom}\le\mathrm{order.occurredAt}<\mathrm{validTo}.
\]

Join bằng `customerId` mà chỉ dùng **region hiện tại lúc worker chạy** sẽ khiến một đơn lịch sử được phân vùng khác khi replay, và có thể cho kết quả không tái lập. Những khoảng hiệu lực trùng nhau còn có thể gây join 1:N và **nhân doanh thu**.

### 8.4. Event version và time không phải một

Sự kiện `OrderUpdated` xảy ra muộn trên đồng hồ nhưng có thể chứa một **version cũ** do producer gửi lại. Muốn chọn trạng thái hiện hành của đơn, ưu tiên **business version hoặc source sequence được cam kết**; không mặc nhiên dùng `max(eventTime)` hay `max(processedAt)`.

Với **event ledger** (thanh toán và hoàn tiền), không chọn chỉ một sự kiện mới nhất rồi bỏ bút toán trước. Loại event, đơn vị dòng và quy tắc đóng góp phải được xác định trước khi tổng hợp theo thời gian.

## 9. Java 17: một tập sự kiện hợp lệ, hai cách nhóm thời gian

Ví dụ sau minh họa **hai lát cắt hữu hạn của một luồng còn tiếp diễn**. Mỗi bản ghi mang cả `occurredAt` và `processedAt` — trong sản xuất `processedAt` thường do operator tự gắn bằng đồng hồ hệ thống; ở đây nó được truyền **tường minh để ví dụ chạy tái lập**, không phụ thuộc `Instant.now()`.

**Hợp đồng:**

1. `eventId` định danh sự kiện logic; gửi lại cùng nội dung sau chuẩn hóa là duplicate. Cùng ID khác nội dung là **conflict**.
2. `occurredAt`/`processedAt` là chuỗi ISO có offset. Chúng được parse bằng `OffsetDateTime` thành `Instant`.
3. `amountVnd` là số nguyên dương; `PAID` đóng góp doanh thu, `CANCELLED` hợp lệ nhưng không tính.
4. Snapshot khu vực cố định: `C01 → Bắc`, `C02 → Nam`; `C99` không match.
5. Event-time window và processing-time window đều dài **5 phút UTC**. Hai báo cáo được tính từ **cùng tập event included**, để so sánh khác biệt **chỉ do chọn trục thời gian**.
6. Watermark minh họa do chương trình chủ động tiến từ `09:05` đến `09:10`. Sự kiện có `eventTime < watermark` được tính là **late và bỏ khỏi cả hai báo cáo** theo chính sách của ví dụ. Điều này **không phải** yêu cầu chung của processing-time aggregation độc lập.
7. Bản duplicate có processing time mới hơn vẫn được nhận diện vì **processing time không nằm trong payload nghiệp vụ cần so để dedup**.
8. State là `Map` trong bộ nhớ JVM; **không có** checkpoint broker, distributed state store hoặc transaction sink trong ví dụ.

### 9.1. Dữ liệu đầu vào

| Đợt | Event | Khách | Giá trị | Event time | Processing time | Quyết định |
|---|---|---|---:|---|---|---|
| 1 | E01 | C01 | 100000 | 09:00:30 | 09:01:00 | Tính |
| 1 | E02 | C02 | 80000 | 09:04:50 | 09:05:02 | Tính; lệch cửa sổ |
| 1 | E03 | C01 | 50000 | 09:05:10 | 09:05:20 | Tính |
| 1 | E04 | C01 | 30000 | 09:02:00 | 09:05:40 | `CANCELLED` |
| 1 | E05 | C99 | 40000 | 09:03:00 | 09:06:10 | Unmatched |
| 1 | E06 | C02 | `"bad"` | 09:01:00 | 09:06:15 | Invalid |
| — | — | — | — | **Watermark → 09:05** | | |
| 2 | E02 | C02 | 80000 | 09:04:50 | 09:06:30 | Replay |
| 2 | E07 | C01 | 70000 | 09:02:30 | 09:07:00 | Late |
| 2 | E08 | C02 | 60000 | 09:06:00 | 09:07:10 | Tính |
| 2 | E09 | C01 | 20000 | 09:07:40 | 09:10:03 | Tính; lệch cửa sổ |
| 2 | E10 | C02 | 30000 | 09:10:15 | 09:10:20 | Tính |
| 2 | E11 | C01 | 40000 | 09:08:59 | 09:11:05 | Tính; lệch cửa sổ |
| 2 | E12 | C02 | 15000 | 09:04:30 | 09:11:30 | Late |
| 2 | E13 | C02 | 90000 | 09:12:20 | 09:12:25 | Tính |
| — | — | — | — | **Watermark → 09:10** | | |

Tất cả thời điểm trong bảng là **UTC ngày 01/11/2026**. Cột processing time mô tả **đồng hồ xử lý được mô phỏng**; vì tất cả sự kiện được chuẩn hóa theo cùng biểu diễn `Instant` nên việc so cửa sổ có thể kiểm chứng độc lập.

### 9.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Stream;

public class EventTimeVsProcessingTimeDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText,
        String occurredAtText, String processedAtText
    ) {}

    // Payload nghiệp vụ, KHÔNG chứa processedAt của lần nhận này.
    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event, Instant processedAt)
        implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }
    record Emitted(WindowKey key, Totals totals) {}

    static String normalize(String text) {
        return text == null ? null
            : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (eventId == null || eventId.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(eventId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(eventId, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(eventId, "INVALID_STATUS");

        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(eventId, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(eventId, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null ||
                raw.processedAtText() == null)
            return new Rejected(eventId, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();
            Instant processedAt = OffsetDateTime.parse(
                raw.processedAtText().strip()).toInstant();

            return new Accepted(new Event(
                eventId, orderId, customerId,
                Status.valueOf(status), amount, occurredAt),
                processedAt);
        } catch (DateTimeParseException ex) {
            return new Rejected(
                eventId, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String status, String amount, String occurred, String processed
    ) {
        return new RawEvent(
            eventId, orderId, customerId, status,
            amount, occurred, processed);
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 300L;

        private final Map<String, String> regionByCustomer;
        private final Map<String, Event> seenByEvent = new HashMap<>();

        private final Map<WindowKey, Totals> openEvent = new HashMap<>();
        private final Map<WindowKey, Totals> processing = new HashMap<>();
        private final List<Emitted> emittedEvent = new ArrayList<>();

        private Instant watermark = Instant.MIN;
        private long received, invalid, duplicates, late;
        private long filtered, unmatched, included;

        Simulator(Map<String, String> regionByCustomer) {
            this.regionByCustomer = Map.copyOf(regionByCustomer);
        }

        static Instant windowStart(Instant time) {
            long seconds = Math.floorDiv(
                time.getEpochSecond(), WINDOW_SECONDS)
                    * WINDOW_SECONDS;
            return Instant.ofEpochSecond(seconds);
        }

        static void add(
            Map<WindowKey, Totals> groups,
            WindowKey key, BigDecimal amount
        ) {
            groups.merge(
                key, new Totals(1L, amount), Totals::merge);
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult parsed = parse(raw);
            if (parsed instanceof Rejected) {
                invalid++;
                return;
            }

            Accepted accepted = (Accepted) parsed;
            Event event = accepted.event();

            Event old = seenByEvent.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
                return;
            }

            // Chính sách DEMO: late thì không góp vào CẢ HAI báo cáo.
            if (event.occurredAt().isBefore(watermark)) {
                late++;
                return;
            }
            if (event.status() != Status.PAID) {
                filtered++;
                return;
            }
            String region =
                regionByCustomer.get(event.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            // Cùng event included, chỉ khác trục thời gian tạo key.
            WindowKey eventKey = new WindowKey(
                windowStart(event.occurredAt()), region);
            WindowKey processingKey = new WindowKey(
                windowStart(accepted.processedAt()), region);

            add(openEvent, eventKey, event.amount());
            add(processing, processingKey, event.amount());
            included++;
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MOVED_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> ready = openEvent.keySet().stream()
                .filter(key -> !key.start()
                    .plusSeconds(WINDOW_SECONDS)
                    .isAfter(watermark))
                .sorted(Comparator
                    .comparing(WindowKey::start)
                    .thenComparing(WindowKey::region))
                .toList();

            for (WindowKey key : ready) {
                Totals totals = openEvent.remove(key);
                emittedEvent.add(new Emitted(key, totals));
                System.out.printf(
                    "EMIT EVENT %s | %s | count=%d | revenue=%s%n",
                    key.start(), key.region(),
                    totals.count(), totals.revenue().toPlainString());
            }
        }

        static long count(Stream<Totals> values) {
            return values.mapToLong(Totals::count).sum();
        }

        static BigDecimal revenue(Stream<Totals> values) {
            return values.map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        void printSummary() {
            // Các nhóm event-time đã emit + còn mở.
            long eventCount = count(Stream.concat(
                emittedEvent.stream().map(Emitted::totals),
                openEvent.values().stream()));
            BigDecimal eventRevenue = revenue(Stream.concat(
                emittedEvent.stream().map(Emitted::totals),
                openEvent.values().stream()));

            // Các nhóm processing-time trên CÙNG tập included.
            long processingCount =
                count(processing.values().stream());
            BigDecimal processingRevenue =
                revenue(processing.values().stream());

            System.out.println("PROCESSING_TIME_GROUPS");
            processing.entrySet().stream()
                .sorted(Comparator
                    .comparing(
                        (Map.Entry<WindowKey, Totals> entry) ->
                            entry.getKey().start())
                    .thenComparing(entry ->
                        entry.getKey().region()))
                .forEach(entry -> System.out.printf(
                    "PROCESS %s | %s | count=%d | revenue=%s%n",
                    entry.getKey().start(),
                    entry.getKey().region(),
                    entry.getValue().count(),
                    entry.getValue().revenue().toPlainString()));

            openEvent.entrySet().stream()
                .sorted(Comparator
                    .comparing(
                        (Map.Entry<WindowKey, Totals> entry) ->
                            entry.getKey().start())
                    .thenComparing(entry ->
                        entry.getKey().region()))
                .forEach(entry -> System.out.printf(
                    "OPEN EVENT %s | %s | count=%d | revenue=%s%n",
                    entry.getKey().start(),
                    entry.getKey().region(),
                    entry.getValue().count(),
                    entry.getValue().revenue().toPlainString()));

            System.out.printf(
                "received=%d invalid=%d duplicates=%d late=%d " +
                "filtered=%d unmatched=%d included=%d " +
                "emittedEventWindows=%d openEventWindows=%d " +
                "processingGroups=%d%n",
                received, invalid, duplicates, late,
                filtered, unmatched, included,
                emittedEvent.size(), openEvent.size(),
                processing.size());

            System.out.printf(
                "eventCount=%d processingCount=%d " +
                "eventRevenue=%s processingRevenue=%s%n",
                eventCount, processingCount,
                eventRevenue.toPlainString(),
                processingRevenue.toPlainString());

            if (eventCount != included ||
                    processingCount != included ||
                    eventRevenue.compareTo(processingRevenue) != 0) {
                throw new AssertionError(
                    "COUNT_OR_REVENUE_RECONCILIATION_FAILED");
            }
        }
    }

    public static void main(String[] args) {
        Simulator simulator = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Hai lát cắt hữu hạn của một luồng đang tiếp diễn.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:00:30Z", "2026-11-01T09:01:00Z"),
            row("E02", "O102", "C02", "PAID", "80000",
                "2026-11-01T09:04:50Z", "2026-11-01T09:05:02Z"),
            row("E03", "O103", "C01", "PAID", "50000",
                "2026-11-01T09:05:10Z", "2026-11-01T09:05:20Z"),
            row("E04", "O104", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:00Z", "2026-11-01T09:05:40Z"),
            row("E05", "O105", "C99", "PAID", "40000",
                "2026-11-01T09:03:00Z", "2026-11-01T09:06:10Z"),
            row("E06", "O106", "C02", "PAID", "bad",
                "2026-11-01T09:01:00Z", "2026-11-01T09:06:15Z")
        );

        List<RawEvent> chunk2 = List.of(
            row(" e02 ", "O102", "C02", " paid ", "80000",
                "2026-11-01T09:04:50Z", "2026-11-01T09:06:30Z"),
            row("E07", "O107", "C01", "PAID", "70000",
                "2026-11-01T09:02:30Z", "2026-11-01T09:07:00Z"),
            row("E08", "O108", "C02", "PAID", "60000",
                "2026-11-01T09:06:00Z", "2026-11-01T09:07:10Z"),
            row("E09", "O109", "C01", "PAID", "20000",
                "2026-11-01T09:07:40Z", "2026-11-01T09:10:03Z"),
            row("E10", "O110", "C02", "PAID", "30000",
                "2026-11-01T09:10:15Z", "2026-11-01T09:10:20Z"),
            row("E11", "O111", "C01", "PAID", "40000",
                "2026-11-01T09:08:59Z", "2026-11-01T09:11:05Z"),
            row("E12", "O112", "C02", "PAID", "15000",
                "2026-11-01T09:04:30Z", "2026-11-01T09:11:30Z"),
            row("E13", "O113", "C02", "PAID", "90000",
                "2026-11-01T09:12:20Z", "2026-11-01T09:12:25Z")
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
EMIT EVENT 2026-11-01T09:00:00Z | Bắc | count=1 | revenue=100000
EMIT EVENT 2026-11-01T09:00:00Z | Nam | count=1 | revenue=80000
EMIT EVENT 2026-11-01T09:05:00Z | Bắc | count=3 | revenue=110000
EMIT EVENT 2026-11-01T09:05:00Z | Nam | count=1 | revenue=60000
PROCESSING_TIME_GROUPS
PROCESS 2026-11-01T09:00:00Z | Bắc | count=1 | revenue=100000
PROCESS 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=50000
PROCESS 2026-11-01T09:05:00Z | Nam | count=2 | revenue=140000
PROCESS 2026-11-01T09:10:00Z | Bắc | count=2 | revenue=60000
PROCESS 2026-11-01T09:10:00Z | Nam | count=2 | revenue=120000
OPEN EVENT 2026-11-01T09:10:00Z | Nam | count=2 | revenue=120000
received=14 invalid=1 duplicates=1 late=2 filtered=1 unmatched=1 included=8 emittedEventWindows=4 openEventWindows=1 processingGroups=5
eventCount=8 processingCount=8 eventRevenue=470000 processingRevenue=470000
```

### 9.4. Đọc kết quả theo hai trục thời gian

**Nhóm theo event time** (nhóm `OPEN EVENT` là cửa sổ chưa đóng):

| Window start | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| 09:00 | 100000 | 80000 | 180000 |
| 09:05 | 110000 | 60000 | 170000 |
| 09:10 (chưa đóng) | 0 | 120000 | 120000 |
| **Toàn bộ included** | **210000** | **260000** | **470000** |

**Nhóm theo processing time trên đúng cùng 8 event included:**

| Window start | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| 09:00 | 100000 | 0 | 100000 |
| 09:05 | 50000 | 140000 | 190000 |
| 09:10 | 60000 | 120000 | 180000 |
| **Toàn bộ included** | **210000** | **260000** | **470000** |

Ví dụ cho thấy:

- `E02` có event time `09:04:50` nhưng processing time `09:05:02`: theo event time thuộc **09:00**, theo processing time thuộc **09:05**.
- `E09` và `E11` xảy ra trong cửa sổ event time **09:05**, nhưng được xử lý sau `09:10` nên thuộc processing-time window **09:10**.
- `E10` và `E13` thuộc event-time window **09:10**; sau watermark `09:10`, cửa sổ này **còn mở** nên không có `EMIT EVENT`.
- `E07` và `E12` có event time trước watermark `09:05` nhưng được xử lý ở đợt 2: chính sách demo loại với nhãn **late**.
- `E02` được gửi lại với `processedAt` khác lần đầu, nhưng cùng nội dung sự kiện chuẩn hóa: đếm **duplicate** chứ không cộng hai lần.
- `E04` là `CANCELLED`, `E05` không match khách, `E06` sai amount; mỗi bản được phân loại và không có đóng góp tiền.

**Điểm học thuật quan trọng:** hai báo cáo có **tổng toàn cục bằng nhau** là do demo cố ý dùng cùng tập included. Trong một processing-time pipeline độc lập, sự kiện `E07` và `E12` có thể được chấp nhận ở cửa sổ processing time mới, làm cả tập dữ liệu cũng khác. Ví dụ hiện tại cô lập **ảnh hưởng của việc gán thời gian**, không khẳng định hai loại pipeline luôn có cùng số bản ghi.

### 9.5. Đối soát

```text
received
 = invalid + duplicate + late + filtered + unmatched + included
 = 1 + 1 + 2 + 1 + 1 + 8
 = 14

included = eventCount = processingCount = 8

eventCount
 = emitted[09:00,Bắc] 1
 + emitted[09:00,Nam] 1
 + emitted[09:05,Bắc] 3
 + emitted[09:05,Nam] 1
 + open[09:10,Nam] 2
 = 8

eventRevenue
 = 100000 + 80000 + 110000 + 60000 + 120000
 = 470000 VND

processingRevenue
 = 100000 + 50000 + 140000 + 60000 + 120000
 = 470000 VND

Tổng mỗi vùng:
Bắc = 100000 + 50000 + 20000 + 40000 = 210000
Nam = 80000 + 60000 + 30000 + 90000 = 260000
```

Không lấy tổng theo **từng cửa sổ** của hai báo cáo và kỳ vọng bằng nhau, vì mỗi event có thể vào **hai cửa sổ khác nhau trên hai trục**. Bất biến kiểm chứng hợp lệ ở đây là **cùng 8 event được đóng góp đúng một lần trên mỗi báo cáo**, tổng đúng đơn vị VND, và mỗi nhóm được định nghĩa rõ.

### 9.6. Giới hạn của ví dụ

- Đây là **mô phỏng tuần tự** trên hai `List` hữu hạn, không phải một streaming engine thật.
- Watermark **được điều khiển thủ công**; trong thực tế phải căn cứ vào chiến lược phát watermark của nguồn và engine.
- `seenByEvent` giữ mọi ID hợp lệ không giới hạn; trong luồng dài hạn cần TTL và/hoặc ràng buộc dedup bền vững phù hợp thời gian replay.
- `emittedEvent` và `processing` được giữ trong RAM cho mục đích đối soát; production phải dùng sink có khóa/version, state backend và dọn retention.
- Ví dụ lọc `late` **trước** khi lọc trạng thái/tra vùng nên thống kê phản ánh một **thứ tự phân loại cụ thể**, không phải phân loại đa nhãn độc lập.
- Timestamp xử lý là dữ liệu đầu vào được dựng sẵn. Trong production, processing time có thể do clock của operator hoặc scheduler nội bộ quyết định và không nhất thiết trùng `receivedAt`.
- Dữ liệu mẫu là các sự kiện thanh toán độc lập; nếu thay bằng snapshot trạng thái đơn hàng nhiều phiên bản, cần thêm xử lý cập nhật và **rút đóng góp cũ**.
- `BigDecimal` đủ cho số tiền ví dụ nhưng các hệ thống tiền tệ nhiều đơn vị cần thêm currency, precision, rounding và chính sách lỗi.
- Toàn bộ doanh thu **470000 VND** chỉ tính các sự kiện được chính sách minh họa chấp nhận; không phải doanh thu đầy đủ của tất cả sự kiện đã phát sinh ngoài đời.

## 10. Xử lý sự kiện đến muộn mà vẫn giữ kết quả đúng

Giả sử đã phát:

```text
window [09:00,09:05), region=Bắc
count=1, revenue=100000, version=1
```

Sau đó nhận `E07` (70.000 VND) có event time `09:02:30`. Nếu chính sách cho phép cập nhật lại, kết quả đúng trở thành:

```text
window [09:00,09:05), region=Bắc
count=2, revenue=170000, version=2
```

Một sink **append-only** thiếu version có thể lưu cả `v1` và `v2`, khiến dashboard `SUM` thành `270000` nếu đọc cả hai. Cần một trong những cơ chế:

- `UPSERT` theo `(metric, region, windowStart)` với version tăng.
- Changelog có `UPDATE_BEFORE/UPDATE_AFTER` hoặc retraction theo ngữ nghĩa engine/sink.
- Kết quả theo `generation` riêng, dashboard chỉ đọc bản được công bố.
- Tái tính theo batch từ nguồn còn lưu rồi chuyển generation nguyên tử.

### 10.1. Nếu chỉ lưu tổng, khi nào đủ?

Với một sự kiện **mới** hợp lệ vào nhóm, state `(count,sum)` đủ để cộng thêm. Với **sửa/xóa một sự kiện đã tính**, cần biết **đóng góp cũ** để trừ trước khi cộng mới. Nếu chỉ giữ tổng nhóm mà không giữ eventId hoặc snapshot thực thể, có thể không tái dựng được phần phải rút.

Trong bài toán tài chính:

\[
\mathrm{sumNew}
= \mathrm{sumOld}
-\mathrm{oldContribution}
+\mathrm{newContribution}.
\]

Khi event đổi **ngày hoặc vùng**, phải rút ở **key cũ** và thêm ở **key mới**. Chỉ cập nhật ở nhóm mới sẽ đếm hai lần.

### 10.2. Event đã quá TTL

Khi state cửa sổ đã bị dọn, một event thuộc cửa sổ cũ không còn nơi để cộng hoặc sửa an toàn. Có thể:

1. Cách ly và ghi số liệu về giao dịch đến quá hạn.
2. Chạy backfill một kỳ lịch sử bằng nguồn chi tiết còn lưu.
3. Ghi bút toán điều chỉnh vào kỳ hiện tại nếu hợp đồng kế toán yêu cầu.

Không tự kéo dài TTL vô hạn chỉ để tránh thiết kế correction; state có thể tăng đến mức hệ thống mất khả năng vận hành.

## 11. Event time trong join, dedup và trạng thái hiện hành

### 11.1. Join với bảng tham chiếu lịch sử

Một khách hàng đổi vùng sau khi giao dịch xảy ra. Nếu join sự kiện theo **bảng khách hiện tại tại processing time**, báo cáo lịch sử có thể bị dịch vùng khi replay.

Nếu mục tiêu là vùng **tại thời điểm event**, điều kiện tham chiếu phải xác định trên trục event time và phiên bản có hiệu lực:

```sql
SELECT
    e.event_id, e.occurred_at, e.amount_vnd, c.region
FROM events AS e
JOIN customer_history AS c
  ON c.customer_id = e.customer_id
 AND c.valid_from <= e.occurred_at
 AND e.occurred_at < c.valid_to;
```

Đây là SQL khái niệm: cần kiểm tra kiểu timestamp, index, dữ liệu mở cuối kỳ và bảo đảm **không chồng lấn phiên bản** ở `customer_history`. Nếu một sự kiện match hai phiên bản khách, join có thể nhân đôi doanh thu. SQL/engine streaming thực tế có semantics riêng cho *temporal join* và điều kiện late data.

### 11.2. Stream–stream join

Giả sử sự kiện `OrderCreated` được phát lúc `09:00`, `PaymentCaptured` lúc `09:03` nhưng đến consumer theo thứ tự ngược. Với yêu cầu thanh toán xảy ra trong **10 phút sau khi tạo đơn**, cần so theo **event time**:

\[
\mathrm{orderTime}
\le \mathrm{paymentTime}
< \mathrm{orderTime}+10\ \mathrm{phút}.
\]

Worker phải giữ bản chưa match trong state cho phép event đối ứng đến muộn. Nếu dùng thời điểm xử lý để so khoảng, một giao dịch hợp lệ có thể bị cho là “đến quá 10 phút” chỉ vì mạng/broker chậm.

### 11.3. Dedup theo ID không đồng nghĩa chọn phiên bản mới nhất

- `eventId`: nhận diện thông điệp logic bị replay.
- `(orderId,version)`: có thể nhận diện trạng thái nghiệp vụ của một đơn nếu nguồn cung cấp version đáng tin cậy.
- `occurredAt`: thời gian nghiệp vụ, không tự thay thế business version.
- `processedAt`: thời điểm worker, càng không phải version nghiệp vụ.

Không dùng `max(processedAt)` để chọn “bản mới nhất” nếu job backfill bản lịch sử chạy sau live. Với nguồn ledger, không dùng `distinct(orderId)` để xóa các bút toán hoàn tiền có ID riêng.

## 12. Batch và replay: kết quả nào tái lập được?

Trong **batch**, đầu vào thường được chốt bằng manifest, snapshot hoặc một phạm vi offset. Một job có thể đọc dữ liệu lịch sử rồi phân nhóm theo event time cho kết quả tái lập **nếu**:

- Chốt đúng **tập nguồn, object version hoặc source snapshot**.
- Dùng cùng `ZoneId`, parsing/schema version và cách căn cửa sổ.
- Dùng cùng phiên bản bảng tham chiếu hoặc cùng điều kiện as-of.
- Dedup và xử lý cập nhật/hủy theo cùng hợp đồng.
- Kiểm soát thay đổi thuật toán và kết quả công bố theo run/generation.

Replay **không bảo toàn processing-time windows** vì worker có thể chạy vào thời điểm khác. Nếu thực sự cần báo cáo lịch sử về **lúc worker đã xử lý trước đó**, phải lưu metadata xử lý từ lần chạy ban đầu; không thể suy ra chính xác processing time cũ chỉ từ event time.

### 12.1. Replay dữ liệu hôm qua hôm nay

```text
Ngày 01/11:
  eventTime   = 2026-11-01T09:02Z
  processedAt = 2026-11-01T09:05Z

Ngày 05/11 chạy replay:
  eventTime   = 2026-11-01T09:02Z (giữ nguyên)
  processedAt = 2026-11-05T12:00Z (thời điểm mới)
```

Báo cáo **theo event time** vẫn xếp giao dịch vào 01/11; báo cáo **theo processing time của lần replay** xếp vào 05/11. Nếu cùng một dashboard cộng hai lần chỉ vì replay, cần xác định sink đang lưu **kết quả hiện hành theo key/generation**, không phải nối tất cả lần chạy rồi `SUM` bừa.

### 12.2. Dữ liệu đến muộn trong batch

Một lô theo ngày có thể công bố **provisional** khi chưa hết thời gian chờ dữ liệu. Khi nguồn cập nhật, có thể chạy **correction generation** thay vì tự thêm file mới vào manifest của run cũ. Cần ghi rõ mốc đóng tiếp nhận, dữ liệu nguồn, reference version và cách chuyển thế hệ công bố.

Watermark của streaming là một tín hiệu hữu ích để biết event-time progress, nhưng **không thay manifest hay chứng minh một batch đã đọc đủ file/partition**.

## 13. Streaming và phân tán: nhiều đồng hồ, nhiều worker

### 13.1. Processing time có thể khác giữa các worker

Hai worker có thể xử lý các partition khác nhau, có queue lag và đồng hồ hệ thống khác nhau. Khi dùng processing-time window:

- Thời điểm gán cửa sổ có thể phụ thuộc vị trí operator và cách engine lập lịch.
- Cùng sự kiện replay sau failover có thể rơi vào cửa sổ khác.
- Đồng hồ wall-clock giữa máy cần được đồng bộ đủ để metric latency có ý nghĩa.
- Để phân tích thời gian trôi trong một tiến trình, đồng hồ **monotonic** thường phù hợp hơn phép trừ wall-clock có thể bị điều chỉnh.

Không coi processing time là một đồng hồ **duy nhất và lý tưởng** trên toàn cụm khi không có cơ chế đồng bộ và định nghĩa cụ thể.

### 13.2. Event-time watermark phải được phối hợp qua partition

Một partition nhanh có `eventTime≈09:20`, partition khác mới tới `09:05`. Nếu báo cáo gom cả hai, watermark toàn cục có thể phải phản ánh partition chậm. Khi một partition idle, engine có thể đánh dấu idle để tránh toàn hệ thống chờ.

Các hành vi này phụ thuộc engine và connector. Phải kiểm tra kỹ **watermark alignment**, idle detection, state retention và partition assignment khi rescale.

### 13.3. Phân vùng theo key và fan-out

Nếu một `orderId` có nhiều sự kiện cập nhật, partition nhất quán theo `orderId` giúp giữ state theo đơn dễ hơn. Nhưng join hai luồng qua một key rất phổ biến có thể tạo fan-out lớn, vượt khả năng xử lý.

Một số phép tổng hợp như `SUM` và `COUNT` có thể chạy partial aggregation theo key/window rồi merge, nhưng **dedup phải đúng phạm vi toàn bộ nguồn**. Nếu cùng `eventId` được cộng tại hai worker, phép gộp toán học đúng vẫn cho số nghiệp vụ sai.

### 13.4. Khi sửa định nghĩa cửa sổ

Đổi từ event time sang processing time không phải chỉ thay một field. Nó có thể làm:

- Thay đổi **key** của state.
- Thay đổi ngữ nghĩa watermark, trigger và late events.
- Làm các cửa sổ lịch sử không thể khôi phục từ state cũ chỉ có `sum/count`.
- Thay đổi số liệu dashboard dù tổng toàn cục không đổi.
- Cần đổi contract version, replay từ raw dữ liệu hoặc cutover theo mốc được chấp nhận.

Không khôi phục nguyên state keyed theo event time rồi diễn giải nó như processing time chỉ vì kiểu dữ liệu của key vẫn là `Instant`.

## 14. Backpressure, độ trễ và SLA

Luồng có thể nhận dữ liệu nhanh hơn khả năng xử lý. Nếu tốc độ đến là `5000 event/s` và xử lý được `3000 event/s` trong 10 phút, backlog lý tưởng hóa có thể tăng:

\[
(5000-3000)\times600=1{,}200{,}000\ \mathrm{event}.
\]

Khi đó processing time có thể cách event time rất xa, không phải vì giao dịch xảy ra muộn mà vì hệ thống **đang xử lý chậm**. Nếu báo cáo theo processing-time window, biểu đồ thời gian nghiệp vụ có thể biến dạng nghiêm trọng khi backpressure xuất hiện.

### 14.1. Các độ trễ cần đo riêng

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| **Source-to-ingest lag** | `receivedAt - occurredAt` | Đồng hồ nguồn có thể sai |
| **Ingest-to-process lag** | `processedAt - receivedAt` | Phản ánh queue, scheduling và xử lý |
| **End-to-end lag** | `publishedAt - occurredAt` | Gắn với SLA của chỉ số event time |
| **Consumer lag** | Chênh tiến độ nguồn so với consumer | Có thể đo theo message/offset hoặc thời gian tùy hệ thống |
| **Watermark lag** | Đồng hồ quan sát trừ watermark | Không luôn đồng nghĩa độ trễ mọi bản ghi |
| **Checkpoint duration** | Thời gian lưu state/tiến độ | Có thể tăng khi state lớn |
| **Late-event ratio** | Số event late / số event theo phạm vi xác định | Phải xác định mẫu số và kỳ |
| **Correction frequency** | Số lần cập nhật lại kết quả đã công bố | Giúp đánh giá chính sách cửa sổ |

Nếu nguồn có timestamp không đáng tin hoặc wall-clock bị lệch, metric độ trễ cần đánh dấu dữ liệu bất thường thay vì âm thầm thay event time bằng processing time.

### 14.2. Backpressure không phải watermark

**Backpressure** điều tiết luồng để downstream không bị quá tải. **Watermark** hỗ trợ quyết định tiến triển của event time. Khi consumer chậm, cả backlog lẫn watermark lag có thể tăng, nhưng đây là hai cơ chế khác nhau.

Giải pháp có thể gồm: giới hạn hàng đợi, batch I/O, tối ưu state, tăng partition có kiểm soát, giảm fan-out join, cải thiện sink throughput và theo dõi tài nguyên. Không “chữa lag” bằng cách bỏ những event có timestamp cũ mà không có chính sách nghiệp vụ.

## 15. Checkpoint, replay và công bố kết quả đúng một lần

Giả sử một event đã được cộng vào `WindowState` rồi worker crash trước khi xác nhận offset. Khi khởi động lại, nguồn có thể phát lại event đó. Nếu chỉ cộng thêm lần nữa, tổng tiền bị nhân.

Cần xét **cả ba ranh giới**:

1. **Nguồn:** offset/sequence, retention, khả năng replay.
2. **State:** accumulator, `seenEventIds`, timer, watermark, metadata cửa sổ.
3. **Sink:** khóa kết quả, version, giao thức commit/upsert và side effects.

**At-least-once** thường cho phép xử lý lại; cần dedup/idempotency. **Exactly-once** trong một engine có phạm vi cụ thể; không tự bảo đảm mọi hệ thống HTTP, database hoặc external API chỉ được gọi một lần nếu thiếu cơ chế phối hợp.

Một chiến lược thực hành có thể dùng:

```text
State key:
  (metric, windowStart, region)

State value:
  count, sumAmount, seenEventIds/window metadata

Output:
  metric, windowStart, windowEnd, region,
  count, sumAmount, resultVersion, isFinalByPolicy

Sink:
  UPSERT theo key, chỉ nhận version mới hơn
```

Khi có correction, phải lưu hoặc khôi phục đóng góp cũ nếu cần retraction. Nếu sink ghi append-only, reader phải biết chọn phiên bản đúng; không cộng các output `v1, v2, v3` thành ba cửa sổ độc lập.

## 16. Kiểm chứng: bắt đầu từ những câu hỏi nào?

### 16.1. Bất biến theo từng đoạn dữ liệu đã chốt

Ví dụ 14 lần nhận trong Java:

```text
received=14
invalid=1
duplicate=1
late=2
filtered=1
unmatched=1
included=8

14 = 1 + 1 + 2 + 1 + 1 + 8
```

Các nhánh loại trừ nhau **do thứ tự xử lý trong chương trình**. Trong hệ thống thật, một event có thể vừa sai schema vừa có event time cũ; cách thống kê cần nêu rõ **ưu tiên phân loại** hoặc dùng nhiều nhãn với mẫu số khác.

Bất biến của hai báo cáo mẫu:

```text
SUM(eventWindow.count) = 8
SUM(processingWindow.count) = 8

SUM(eventWindow.revenue) = 470000
SUM(processingWindow.revenue) = 470000

Nhưng:
eventWindow[09:00] != processingWindow[09:00]
```

Với sliding window hoặc join 1:N, không được kỳ vọng số dòng cộng qua các cửa sổ/nhóm luôn bằng số event duy nhất nếu một event được phép góp nhiều lần.

### 16.2. Các bài kiểm thử ranh giới

1. **Đúng mép cửa sổ:** event `09:05:00` thuộc `[09:05,09:10)`, không thuộc `[09:00,09:05)`.
2. **Processing delay:** một event `09:04:59` được xử lý `09:05:01`; kiểm tra hai key khác nhau.
3. **Out-of-order:** event `09:02` đến sau `09:06` nhưng trước khi watermark đóng cửa sổ; có được tính đúng theo event time không?
4. **Late:** event `09:02` đến sau watermark `09:05`; thực hiện chính sách side output/correction/drop như đã định.
5. **Tái gửi:** cùng eventId, payload nghiệp vụ như cũ, processing timestamp mới; không tính trùng.
6. **Conflict:** cùng eventId nhưng amount khác; dừng/cách ly, không chọn ngẫu nhiên.
7. **Clock skew:** `processedAt < occurredAt`; không suy ra hệ thống “xử lý trước khi xảy ra” khi đồng hồ chưa chắc đồng bộ.
8. **Zone:** event `2026-11-01T17:10Z` thuộc ngày `02/11` ở Việt Nam.
9. **DST:** cửa sổ theo ngày địa phương của New York khi chuyển DST không nhất thiết dài 24 giờ.
10. **As-of join:** bản khách có hiệu lực tại event time được chọn đúng, không nhân dòng.
11. **Watermark nhiều partition:** một partition chậm/idle có ảnh hưởng tới cửa sổ không?
12. **Retry sau crash:** state, offset và sink có tái lập cùng kết quả không?
13. **Rebuild theo event time:** chạy lại cùng snapshot/contract thì nhóm event time giữ nguyên.
14. **Replay theo processing time:** tại sao không thể kỳ vọng nhóm processing time giữ nguyên nếu không phát lại metadata thời gian cũ?
15. **State TTL:** khi sự kiện đến sau TTL, chính sách có được áp dụng và ghi metric không?
16. **Backpressure:** tăng nguồn vượt năng lực; queue lag, watermark lag, state size và SLA phản ứng như thế nào?

### 16.3. Các metric nên có trong vận hành

- Số event nhận được theo partition và khoảng thời gian quan sát.
- Số và giá trị tiền của event invalid, duplicate, conflict, late, unmatched, included.
- Consumer lag và ingress rate/processing rate.
- Phân phối `processedAt - occurredAt` và `processedAt - receivedAt`.
- Watermark hiện tại, watermark lag và số partition idle.
- Số window còn mở, state size, timer pending và thời gian checkpoint.
- Số output provisional/final-by-policy/correction theo key.
- Số lần retry/restore, sink conflict và thời gian catch-up sau lỗi.
- Phiên bản schema, thuật toán, ZoneId, bảng tham chiếu và kết quả đã công bố.

**Đừng chỉ kiểm tra tổng doanh thu toàn hệ thống.** Hai báo cáo có thể cùng tổng tiền nhưng sai phân bổ theo cửa sổ, ngày, vùng hoặc khóa nghiệp vụ.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Quy tắc thay thế |
|---|---|---|
| Lấy `Instant.now()` trong từng `map` để định nghĩa ngày doanh thu | Replay thay đổi nhóm | Dùng `occurredAt`/event time theo hợp đồng |
| Coi `receivedAt` là event time | Đẩy giao dịch chậm sang ngày nhận | Tách nguồn timestamp và lựa chọn nghiệp vụ |
| Coi `processedAt` là nguồn xác thực “bản mới nhất” | Backfill cũ có thể thắng update mới | Dùng business version/sequence đáng tin |
| Lấy ngày từ chuỗi UTC cho mọi báo cáo | Sai ngày theo vùng kinh doanh | `instant.atZone(zone).toLocalDate()` |
| Coi `LocalDateTime` luôn là thời điểm tuyệt đối | Sai offset, DST, so sánh thời gian | Parse offset/zone rõ, giữ `Instant` |
| Cộng đúng 24 giờ để xác định ngày lịch | Sai ranh giới ở vùng DST | Lấy đầu ngày tiếp theo theo `ZoneId` |
| Dùng interval `[start,end]` | Đếm event đúng `end` hai lần | Dùng `[start,end)` |
| Coi processing time đã qua cuối window là đủ dữ liệu | Đóng báo cáo event-time quá sớm | Watermark và late-event policy |
| Coi watermark là bằng chứng không còn event cũ | Mất late events không truy vết | Side output, correction, backfill |
| Dùng cùng `COUNT` nhưng không công bố trục thời gian | Người đọc hiểu sai KPI | Ghi `timeBasis` và window definition |
| Lấy `max(eventTime)` của một partition làm watermark toàn cục | Partition chậm bị coi late | Chiến lược watermark nhiều partition |
| Chỉ giữ `SUM` khi cần sửa/xóa event cũ | Không biết trừ đóng góp nào | State theo event/business version hoặc replay |
| Dedup theo raw timestamp string | Cùng `Instant` với offset khác bị tính hai lần | Chuẩn hóa về `Instant` và eventId |
| Tưởng Java `Stream` tự có watermark/checkpoint | Mất phục hồi/đúng thời gian | Dùng engine phù hợp khi chạy liên tục |
| Ghép bảng khách hiện tại cho lịch sử | Phân vùng sai theo thời điểm giao dịch | Temporal/as-of join khi hợp đồng yêu cầu |
| Chỉ so tổng toàn cục | Che sai lệch giữa các cửa sổ | Đối soát theo `(key,window)` |
| Ghi cả bản kết quả cũ và mới rồi `SUM` | Cộng trùng các phiên bản output | UPSERT/resultVersion/generation |
| Giảm watermark lag bằng cách bỏ event không lý do | Số liệu thiếu nhưng khó phát hiện | Theo dõi lag, backpressure, policy minh bạch |

## 18. Bài tập vận dụng

1. Phân biệt event time, ingestion time và processing time của một giao dịch xảy ra `09:02`, tới broker `09:07` và được xử lý `09:08`. Tính hai độ trễ.
2. Cửa sổ tumbling là `[09:00,09:05)` và `[09:05,09:10)`. Một sự kiện có event time `09:04:50`, processing time `09:05:02` sẽ vào cửa sổ nào trên mỗi trục?
3. Vì sao chạy lại cùng event log ngày 05/11 có thể cho **processing-time aggregation** khác với lần chạy ngày 01/11 nhưng event-time aggregation vẫn tái lập được?
4. Watermark đang ở `09:05`, sau đó nhận sự kiện có event time `09:02`. Nêu ba chiến lược xử lý và cách công bố kết quả khi chấp nhận hiệu chỉnh.
5. Hãy thay ví dụ Java để sự kiện `E07` được nhận dù late. Cần làm gì để cập nhật cửa sổ `09:00/Bắc` đã `EMIT` và không tạo bản số liệu trùng?
6. Trong dữ liệu mẫu, vì sao `eventRevenue = processingRevenue = 470000` nhưng doanh thu cửa sổ `09:00` khác nhau?
7. Đổi mô phỏng thành processing-time aggregation độc lập, không loại sự kiện chỉ vì late theo event time. Tổng doanh thu có thể thay đổi ra sao? Phân biệt rõ **tập included** mới.
8. Một event xảy ra `2026-11-01T17:10Z`. Ngày kinh doanh theo `Asia/Ho_Chi_Minh` là ngày nào? Viết Java tương ứng.
9. Ở New York trong ngày chuyển DST, vì sao không nên lấy `start.plus(Duration.ofHours(24))` làm cuối ngày kinh doanh?
10. Một khách đổi vùng Bắc → Nam sau thời điểm thanh toán. Viết điều kiện temporal join để giữ khu vực lịch sử khi replay.
11. Với `OrderPaid` và `RefundIssued`, giải thích tại sao không thể chỉ chọn bản ghi có `processedAt` mới nhất cho một đơn.
12. Một hệ thống có 8 partition, trong đó một partition tạm ngừng phát event. Watermark tổng hợp và chính sách idle partition có thể ảnh hưởng kết quả như thế nào?
13. Một event đã cộng doanh thu rồi worker crash trước khi commit offset. Thiết kế cách checkpoint state, offset và sink idempotent để không đếm hai lần.
14. Pipeline nhận 5.000 event/s nhưng chỉ xử lý 3.000 event/s trong 10 phút. Tính backlog tăng theo mô hình đơn giản và nêu ít nhất năm metric vận hành cần theo dõi.
15. Hãy lập ma trận kiểm thử với các trường hợp: out-of-order nhưng chưa late, late sau watermark, duplicate sau retry, conflict cùng eventId, missing reference, và event đúng ranh giới cửa sổ.
16. Nếu định nghĩa chỉ số đổi từ event time sang processing time, vì sao không thể chỉ đổi nhãn trên dashboard mà giữ nguyên dữ liệu nhóm đã tổng hợp?

**Ghi nhớ:** **Event time** trả lời *sự kiện xảy ra khi nào*; **processing time** trả lời *hệ thống xử lý khi nào*. Chúng có thể cách nhau đáng kể và khác nhau giữa các lần chạy. Chọn đúng trục thời gian **trước khi tạo khóa cửa sổ**, dùng `Instant` và `ZoneId` nhất quán, nêu rõ ranh giới `[start,end)`, watermark, allowed lateness và chính sách hiệu chỉnh. Trong **DATA_PROCESSING**, từ Java Collections/Stream API đến batch, streaming và xử lý phân tán, chỉ số đáng tin đòi hỏi không chỉ cộng đúng mà còn **phân nhóm đúng thời gian, kiểm soát state/offset, chịu được replay/backpressure và đối soát đến đầu ra**.
