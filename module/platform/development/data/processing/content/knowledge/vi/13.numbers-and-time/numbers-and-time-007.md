# Xác định thời điểm tuyệt đối, thời gian địa phương và múi giờ

> **Số và thời gian · DATA_PROCESSING** — Trong một pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp, thời gian không chỉ là một chuỗi để hiển thị. **Cùng một thời điểm tuyệt đối có thể được biểu diễn bằng nhiều giờ địa phương khác nhau**, còn một giờ địa phương chưa chắc xác định duy nhất một thời điểm. Nếu nhầm `Instant`, `LocalDateTime`, độ lệch UTC và múi giờ khu vực, báo cáo theo ngày, join theo thời gian, cửa sổ streaming và việc phát lại dữ liệu có thể cho kết quả sai. Bài này xây dựng hợp đồng thời gian và triển khai bằng Java 17 Collections/Stream API, rồi liên hệ với batch, streaming và xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thời điểm tuyệt đối** (*instant*), **ngày/giờ theo lịch địa phương** (*local date-time*), **UTC offset** và **múi giờ có quy tắc** (*time zone*).
2. Chọn đúng các kiểu `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, `ZoneId` và `Duration` trong Java.
3. Parse timestamp có offset thành một thời điểm xác định; chuyển về ngày kinh doanh theo múi giờ quy định, không dựa vào múi giờ mặc định của máy.
4. Nhận diện **giờ địa phương không tồn tại hoặc mơ hồ** do chuyển giờ mùa hè (*DST gap/overlap*) và thiết kế chính sách xử lý.
5. Nhóm, lọc, join hoặc chia cửa sổ thời gian theo đúng ranh giới; phân biệt **event time**, **ingestion time** và **processing time**.
6. Kiểm chứng kết quả với dữ liệu sát nửa đêm, timestamp có nhiều offset, dữ liệu trễ/trùng, batch, streaming và xử lý phân tán.

## 2. Ba khái niệm phải tách riêng

### 2.1. Thời điểm tuyệt đối (*Instant*)

`Instant` biểu thị **một điểm trên trục thời gian UTC**, ví dụ:

```text
2026-11-01T17:10:00Z
```

Ký hiệu `Z` cho biết biểu diễn theo offset `+00:00` (UTC). Đây là cùng một thời điểm với:

```text
2026-11-02T00:10:00+07:00
```

Cả hai chuyển về `Instant` bằng nhau. Nếu pipeline dùng chúng như hai chuỗi nguyên văn, chúng khác nhau; nếu so sánh **thời điểm**, chúng giống nhau.

**Điều quan trọng:** `Instant` không giữ lại chuỗi nguồn, offset gốc hay tên múi giờ mà người gửi sử dụng. Khi cần chứng minh biểu diễn nguồn, phải lưu raw timestamp hoặc metadata tương ứng.

### 2.2. Ngày và giờ địa phương (*local date-time*)

`LocalDateTime` mô tả **số trên đồng hồ và ngày lịch**, ví dụ:

```text
2026-11-02T00:10:00
```

Giá trị này **không có offset và không có tên múi giờ**. Nó chưa cho biết là 00:10 ở Việt Nam, New York hay một hệ thống dùng giờ riêng. Vì vậy **không thể suy ra một `Instant` duy nhất** chỉ từ `LocalDateTime`.

Ngược lại, `LocalDate` chỉ là ngày lịch (`2026-11-02`), còn `LocalTime` chỉ là giờ trên đồng hồ (`00:10`). Các kiểu này phù hợp cho **lịch, giờ mở cửa, ngày kinh doanh** khi hợp đồng quy định ý nghĩa địa phương, nhưng không tự biểu thị thời điểm tuyệt đối.

### 2.3. UTC offset khác múi giờ khu vực

**Offset** là chênh lệch so với UTC tại một thời điểm, ví dụ `+07:00` hoặc `-04:00`. **Múi giờ khu vực** là một tập quy tắc có thể thay đổi theo ngày, lịch sử và chính sách, ví dụ `Asia/Ho_Chi_Minh` hay `America/New_York`.

- `+07:00` **không xác định duy nhất** một khu vực. Nhiều nơi có thể dùng cùng offset ở một thời điểm.
- `America/New_York` có thể áp dụng `-05:00` hoặc `-04:00` tùy thời điểm và quy tắc DST.
- `Asia/Ho_Chi_Minh` là định danh vùng; đối với các thời điểm trong ví dụ năm 2026, offset là `+07:00`.
- Cố định `ZoneOffset.ofHours(7)` có thể phù hợp với dữ liệu đã tuyên bố một offset cố định; nhưng không thay thế `ZoneId` khi cần áp dụng **quy tắc lịch sử/tương lai của một khu vực**.

**Kết luận:** một offset giúp suy ra `Instant` nếu có ngày giờ; một vùng giúp suy ra **offset áp dụng tại thời điểm đó**, nhưng một giờ địa phương trong vùng có thể bị thiếu hoặc mơ hồ.

## 3. Các kiểu thời gian quan trọng trong Java

| Kiểu | Giữ thông tin gì? | Không chứa gì? | Dùng cho |
|---|---|---|---|
| `Instant` | Mốc thời gian UTC có độ chính xác tới nano giây theo mô hình API | Tên vùng, offset gốc, định dạng nguồn | Event time, thứ tự thời gian, khoảng tuyệt đối |
| `LocalDate` | Năm–tháng–ngày lịch | Giờ, offset, zone | Ngày kinh doanh, phân nhóm theo ngày |
| `LocalTime` | Giờ–phút–giây/nano | Ngày, offset, zone | Giờ mở cửa theo đồng hồ |
| `LocalDateTime` | Ngày và giờ trên đồng hồ | Offset, zone | Lịch hẹn giờ địa phương, dữ liệu nguồn chưa gắn zone |
| `OffsetDateTime` | Local date-time + offset cụ thể | Quy tắc khu vực như DST | Đọc timestamp có `Z` hoặc `+07:00` |
| `ZonedDateTime` | Date-time, zone khu vực và offset được giải theo quy tắc | Chuỗi nguồn nguyên văn | Hiển thị, lập lịch, chuyển ngày theo vùng |
| `ZoneOffset` | Độ lệch cụ thể so với UTC | Quy tắc lịch sử/tương lai của một vùng | Parse hoặc biểu diễn offset cố định |
| `ZoneId` | Định danh vùng hoặc offset zone | Một thời điểm cụ thể | Chọn vùng báo cáo, lập lịch theo địa phương |
| `Duration` | Lượng thời gian theo giây/nano | Lịch tháng hoặc ngày địa phương | Đo độ trễ, khoảng thời gian tuyệt đối |
| `Period` | Số năm/tháng/ngày theo lịch | Số giây cố định | Cộng “một tháng” hoặc “một ngày lịch” |

`java.time` đưa các ý nghĩa này thành kiểu riêng để tránh dùng một kiểu `Date`/chuỗi cho mọi câu hỏi. **Chọn kiểu theo nghiệp vụ**, không chỉ theo định dạng đầu vào.

### 3.1. Các phép chuyển đổi cơ bản

```java
import java.time.*;

Instant instant = Instant.parse("2026-11-01T17:10:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localView = instant.atZone(businessZone);
LocalDate businessDate = localView.toLocalDate();
// localView: 2026-11-02T00:10+07:00[Asia/Ho_Chi_Minh]
// businessDate: 2026-11-02

OffsetDateTime fromSource =
    OffsetDateTime.parse("2026-11-02T00:10:00+07:00");
boolean sameInstant = fromSource.toInstant().equals(instant); // true
```

`atZone(...)` không dịch chuyển sự kiện sang thời điểm khác; nó **biểu diễn cùng `Instant` bằng đồng hồ của một vùng**. `toLocalDate()` bỏ thông tin giờ; hãy chỉ dùng làm **khóa nhóm ngày** sau khi đã chọn đúng `ZoneId`.

### 3.2. `withZoneSameInstant` và `withZoneSameLocal` khác nhau

Với `ZonedDateTime`:

- `withZoneSameInstant(newZone)`: **giữ nguyên thời điểm**, đổi cách hiển thị theo zone mới.
- `withZoneSameLocal(newZone)`: cố giữ **ngày giờ địa phương** và giải lại trong zone khác; **thời điểm thường thay đổi**.

```java
ZonedDateTime hcm = ZonedDateTime.of(
    2026, 11, 2, 0, 10, 0, 0,
    ZoneId.of("Asia/Ho_Chi_Minh")
);

ZonedDateTime utcView = hcm.withZoneSameInstant(ZoneOffset.UTC);
// utcView: 2026-11-01T17:10Z

ZonedDateTime differentMoment =
    hcm.withZoneSameLocal(ZoneOffset.UTC);
// differentMoment: 2026-11-02T00:10Z (khác Instant ban đầu)
```

Khi chuyển thời điểm giao dịch giữa vùng, gần như luôn muốn **giữ nguyên Instant**, không muốn ép giờ đồng hồ vẫn bằng nhau.

## 4. Đọc và chuẩn hóa timestamp ở biên nguồn

Một pipeline có thể nhận JSON, CSV, database hoặc event broker. Hợp đồng nguồn cần ghi rõ:

| Nội dung | Câu hỏi cần quyết định |
|---|---|
| **Định dạng** | ISO-8601 có offset, số epoch, hay chuỗi địa phương theo định dạng xác định? |
| **Đơn vị** | Epoch **giây**, **mili giây** hay micro/nano giây? |
| **Múi giờ gốc** | Timestamp có `Z`/offset không? Nếu không, vùng nào được chỉ định bởi nguồn? |
| **Độ chính xác** | Làm tròn/cắt tới giây, mili giây, micro giây hay nano giây? |
| **Trường bắt buộc** | `occurredAt` được dùng cho event time, còn `receivedAt` là metadata do hệ thống nhận thêm? |
| **Dữ liệu sai** | Thiếu offset, giờ không tồn tại, chuỗi lỗi phải cách ly hay được giải theo chính sách rõ? |
| **Phiên bản** | Thay đổi định dạng, zone mặc định hoặc quy tắc parse có version hay không? |

### 4.1. Timestamp có offset xác định một thời điểm

```java
Instant a = OffsetDateTime
    .parse("2026-11-01T17:10:00Z")
    .toInstant();

Instant b = OffsetDateTime
    .parse("2026-11-02T00:10:00+07:00")
    .toInstant();

System.out.println(a.equals(b)); // true
```

`OffsetDateTime.parse` phù hợp khi nguồn cam kết một timestamp **có offset ISO-8601**. Nếu nguồn gửi `2026-11-02T00:10:00` mà không có offset, đừng gán nó thành UTC theo suy đoán. Hãy yêu cầu nguồn bổ sung thông tin hoặc sử dụng **vùng đã được quy định trong hợp đồng**, sau đó xử lý cả trường hợp giờ địa phương mơ hồ.

### 4.2. Epoch: giây khác mili giây

```java
long seconds = 0L;
long milliseconds = 0L;

Instant a = Instant.ofEpochSecond(seconds);
Instant b = Instant.ofEpochMilli(milliseconds);
// Cả hai là 1970-01-01T00:00:00Z vì giá trị nguồn đều bằng 0.
```

Với giá trị khác 0, dùng nhầm `ofEpochSecond` và `ofEpochMilli` có thể tạo ra thời điểm cách rất xa dự kiến. **Không suy đoán đơn vị epoch theo số chữ số** khi có thể dùng schema; nhiều nguồn có giá trị timestamp khác nhau về miền và độ chính xác.

Trong JSON, nên dùng trường có tên/định nghĩa như `occurredAtEpochMillis` hoặc hợp đồng schema chính thức để tránh nhập nhằng. Với số epoch lớn, phải kiểm tra giới hạn của kiểu `long` và khả năng lưu của hệ thống đích.

### 4.3. Giữ raw value nếu cần truy nguyên

Sau khi parse:

```text
Raw:    "2026-11-02T00:10:00+07:00"
Parsed: Instant("2026-11-01T17:10:00Z")
```

Dù giữ được **đúng thời điểm**, ta không thể từ `Instant` đơn lẻ biết raw từng là `+07:00`, `Z` hay chuỗi có số chữ số phần thập phân khác. Nếu việc đối soát/audit cần bằng chứng nguồn, lưu `sourceTimestampText` hoặc tham chiếu đến raw record và `schemaVersion`.

## 5. Khoảng giờ mùa hè: thời gian địa phương không luôn xác định

Một vùng có thể đổi offset vì quy tắc mùa hè hoặc thay đổi chính sách. Với `America/New_York` trong năm 2026:

- Ngày **2026-03-08**, đồng hồ nhảy từ khoảng **01:59:59** lên **03:00:00**; thời điểm địa phương `02:30` **không tồn tại** (*gap*).
- Ngày **2026-11-01**, đồng hồ lùi từ khoảng **02:00** về **01:00**; thời điểm địa phương `01:30` xuất hiện **hai lần** (*overlap*), ứng với `-04:00` và `-05:00`.

```java
import java.time.*;
import java.util.List;

ZoneId ny = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets =
    ny.getRules().getValidOffsets(gap); // []: không có giờ hợp lệ

LocalDateTime overlap = LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
    ny.getRules().getValidOffsets(overlap);
// Thường có 2 offset: -04:00 và -05:00.
```

**Đừng coi `LocalDateTime.atZone(zone)` là phép kiểm tra nghiêm ngặt:** khi gặp gap, API có thể **đẩy giờ tới thời điểm hợp lệ tiếp theo**; khi overlap, nó chọn một offset theo quy tắc mặc định. Nếu nghiệp vụ yêu cầu nhập đúng lịch hẹn, đối soát hoặc thanh toán, hãy kiểm tra `getValidOffsets`:

- `size() == 1`: giờ địa phương xác định duy nhất offset trong vùng.
- `size() == 0`: giờ **không tồn tại**; từ chối hoặc hỏi/chọn chính sách dịch giờ.
- `size() == 2`: giờ **mơ hồ**; cần offset do nguồn cung cấp hoặc chính sách chọn sớm/muộn được công bố.

Trong một vùng không có DST tại thời điểm xét, đa số giờ địa phương sẽ có một offset, nhưng không được viết logic giả định **mọi vùng, mọi năm đều như vậy**. Bộ dữ liệu múi giờ (*tzdb*) còn có thể được cập nhật khi quy định lịch sử/chính sách thay đổi; cần kiểm soát phiên bản môi trường khi đòi hỏi tính tái lập nghiêm ngặt.

### 5.1. “Hai giờ trên đồng hồ” có thể chỉ là một giờ thực

```java
Instant before = OffsetDateTime
    .parse("2026-03-08T01:30:00-05:00")
    .toInstant();

Instant after = OffsetDateTime
    .parse("2026-03-08T03:30:00-04:00")
    .toInstant();

long elapsedMinutes = Duration.between(before, after).toMinutes();
// elapsedMinutes = 60, không phải 120.
```

`Duration` đo **thời gian thực đã trôi**; khác với việc trừ hai giá trị giờ đồng hồ địa phương. Trong báo cáo SLA, latency và throughput, thường cần `Duration.between(instants)`. Khi báo cáo “mỗi ngày lịch” hoặc lịch ca làm việc, có thể cần ngữ nghĩa ngày/vùng khác.

## 6. Một ngày địa phương không mặc định bằng 24 giờ tuyệt đối

Trong một vùng có chuyển offset, khoảng từ **đầu ngày lịch này đến đầu ngày lịch tiếp theo** có thể dài 23, 24 hoặc 25 giờ, tùy ngày và quy tắc lịch sử.

Với ngày kinh doanh `d` và `ZoneId zone`, hãy tạo khoảng **nửa mở** `[start, end)`:

```java
static Instant dayStart(LocalDate date, ZoneId zone) {
    return date.atStartOfDay(zone).toInstant();
}

LocalDate day = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = dayStart(day, zone);
Instant end = dayStart(day.plusDays(1), zone);
// start = 2026-11-01T17:00:00Z
// end   = 2026-11-02T17:00:00Z

boolean inBusinessDay =
    !eventTime.isBefore(start) && eventTime.isBefore(end);
```

Khoảng nửa mở giúp tránh:

- Ghi cùng một sự kiện đúng ranh giới nửa đêm vào **cả hai ngày**.
- Dùng `23:59:59.999` và bỏ sót dữ liệu có độ chính xác micro/nano.
- Cố cộng `Duration.ofHours(24)` cho ngày địa phương ở vùng có DST.
- Dùng ngày UTC khi nghiệp vụ yêu cầu ngày theo vùng.

**Lưu ý:** trong ví dụ này `eventTime` là biến `Instant` có sẵn ở ngữ cảnh áp dụng. Với truy vấn cả tập, mỗi phần tử phải được so sánh với cùng `start` và `end` đã xác định.

### 6.1. Lọc theo khoảng thời gian tuyệt đối hay theo ngày địa phương?

Hai cách sau tương đương **nếu** đều dùng một zone và cùng ngày:

1. Chuyển mỗi `Instant` thành `LocalDate` theo zone, rồi so với ngày cần báo cáo.
2. Chuyển ranh giới ngày theo zone thành hai `Instant`, rồi lọc `start ≤ instant < end`.

Cách (2) thường thuận tiện cho database có index theo timestamp tuyệt đối. Nhưng với báo cáo theo **mỗi khách hàng ở múi giờ khác nhau**, phải chọn zone theo đúng khách/bản ghi và ghi nhận snapshot vùng, không áp một `ZoneId.systemDefault()` cho toàn hệ thống.

## 7. Event time, ingestion time và processing time

Trong hệ thống dữ liệu, ba timestamp có ý nghĩa khác nhau:

| Mốc | Nguồn tạo | Câu hỏi trả lời | Nguy cơ khi dùng nhầm |
|---|---|---|---|
| **Event time** (`occurredAt`) | Nghiệp vụ, thiết bị hoặc producer | Giao dịch xảy ra khi nào? | Nguồn có thể sai đồng hồ; dữ liệu đến muộn |
| **Ingestion time** (`receivedAt`) | Hệ thống tiếp nhận/broker | Hệ thống lần đầu nhận khi nào? | Không phải lúc giao dịch xảy ra |
| **Processing time** (`processedAt`) | Operator đang xử lý | Chương trình xử lý lúc nào? | Phụ thuộc tải, queue, retry, thời điểm chạy lại |

Ví dụ một giao dịch:

```text
occurredAt  = 2026-11-01T16:59:00Z
receivedAt  = 2026-11-01T17:02:00Z
processedAt = 2026-11-01T17:08:00Z
```

Theo `Asia/Ho_Chi_Minh`:

- Ngày **event time** là **2026-11-01** (23:59 địa phương).
- Ngày **ingestion time** là **2026-11-02** (00:02).
- Ngày **processing time** cũng là **2026-11-02** (00:08).

Nếu báo cáo doanh thu theo **ngày bán hàng**, lấy processing time sẽ phân sai đơn sang ngày tiếp theo. Nếu báo cáo tải hệ thống theo **giờ nhận sự kiện**, ingestion time có thể là lựa chọn thích hợp. **Không có timestamp “đúng cho mọi bài toán”**; phải viết định nghĩa chỉ số.

### 7.1. Độ trễ và dữ liệu sai thứ tự

Độ trễ tiếp nhận có thể tính:

\[
\mathrm{ingestLag}=\mathrm{receivedAt}-\mathrm{occurredAt}.
\]

Độ trễ xử lý:

\[
\mathrm{processingLag}=\mathrm{processedAt}-\mathrm{receivedAt}.
\]

Các phép trừ dùng `Duration.between(Instant,Instant)`. Nếu đồng hồ các hệ thống chưa được đồng bộ, độ trễ có thể âm; điều đó **không có nghĩa một giao dịch đi ngược thời gian**, mà có thể phản ánh timestamp nguồn sai, chênh lệch clock hoặc dữ liệu đã được ghi lại bằng quy tắc khác. Đặt ngưỡng giám sát và cách phân loại lỗi, đừng tự sửa ngầm.

## 8. Java 17: chuẩn hóa thời điểm rồi nhóm doanh thu theo ngày kinh doanh

Ví dụ đầy đủ sử dụng `java.time`, Collections và Stream API để tính **doanh thu đơn `PAID` theo ngày địa phương `Asia/Ho_Chi_Minh` và khu vực**. Các timestamp nguồn **phải chứa UTC offset**. Bản ghi thiếu offset bị từ chối; một `eventId` gửi lại với hai biểu diễn offset khác nhau nhưng **cùng `Instant`** được xem là bản sao nếu toàn bộ nội dung chuẩn hóa còn lại bằng nhau.

**Hợp đồng dữ liệu:**

1. `eventId`, `orderId`, `customerId` bắt buộc; mã được `strip()` và `toUpperCase(Locale.ROOT)`.
2. `amountText` là số VND nguyên, dương; trong bài dùng `BigDecimal`.
3. `status` thuộc `PAID` hoặc `CANCELLED`; đơn `CANCELLED` hợp lệ nhưng không tính doanh thu.
4. `occurredAtText` phải là timestamp ISO có offset: `Z` hoặc `±HH:MM`; dùng `OffsetDateTime.parse(...).toInstant()`.
5. Chống trùng theo `eventId` đã chuẩn hóa. Cùng ID nhưng khác `Event` sau parse là **xung đột phải chặn**, không chọn tùy tiện.
6. Inner join khách hàng → khu vực trên snapshot `C01→Bắc`, `C02→Nam`; đơn thiếu khu vực được đếm riêng, không cộng vào báo cáo.
7. Ngày kinh doanh lấy **từ `Instant` và `ZoneId.of("Asia/Ho_Chi_Minh")`**, không lấy phần ngày của chuỗi timestamp nguồn.

### 8.1. Sơ đồ pipeline

```mermaid
flowchart LR
    A["RawEvent<br/>timestamp có offset"] --> B["Parse OffsetDateTime<br/>→ Instant + validate"]
    B -->|Sai/thiếu offset| E["Rejected + mã lỗi"]
    B --> C["Dedup theo eventId<br/>so nội dung đã chuẩn hóa"]
    C -->|Gửi lại| D["Duplicate counter"]
    C -->|ID xung đột| X["Chặn/cách ly để điều tra"]
    C --> F["Lọc trạng thái PAID"]
    F --> G["Join region"]
    G -->|Thiếu tham chiếu| U["Unmatched counter"]
    G --> H["Instant.atZone(reportingZone)<br/>→ LocalDate"]
    H --> I["Group (day, region)<br/>SUM(amount), COUNT"]
    I --> J["Đối soát số dòng, doanh thu"]
```

### 8.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class TimeAwareProcessingDemo {
    record RawEvent(
        String eventId, String orderId, String customerId,
        String amountText, String statusText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String orderId, String customerId,
        BigDecimal amount, Status status, Instant occurredAt
    ) {}

    record Enriched(Event event, String region) {}
    record GroupKey(LocalDate day, String region) {}

    record Totals(long orderCount, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.orderCount(), b.orderCount()),
                a.revenue().add(b.revenue()));
        }
    }

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason) implements ParseResult {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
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
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected(id, "MISSING_AMOUNT");

        String amountText = raw.amountText().strip();
        if (!amountText.matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null ||
                raw.occurredAtText().isBlank())
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip())
                .toInstant();
            return new Accepted(new Event(
                id, orderId, customerId, amount,
                Status.valueOf(status), occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String amount, String status, String occurredAt
    ) {
        return new RawEvent(
            eventId, orderId, customerId, amount, status, occurredAt);
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            row("E01", "O101", "C01", "100000", "PAID",
                "2026-11-01T16:50:00Z"),
            row("E02", "O102", "C02", "80000", "PAID",
                "2026-11-01T17:10:00Z"),
            row("E03", "O103", "C01", "60000", "PAID",
                "2026-11-02T00:25:00+07:00"),
            row("E04", "O104", "C99", "30000", "PAID",
                "2026-11-01T18:00:00Z"),
            row("E05", "O105", "C01", "50000", "CANCELLED",
                "2026-11-01T16:40:00Z"),
            row("E06", "O106", "C02", "40000", "PAID",
                "2026-11-02T01:10:00"),
            row("E07", "O107", "C02", "20000", "PAID",
                "2026-11-01T23:45:00+07:00"),
            row(" E02 ", "O102", "C02", "80000", " paid ",
                "2026-11-02T00:10:00+07:00")
        );

        Map<String, String> regionByCustomer =
            Map.of("C01", "Bắc", "C02", "Nam");
        ZoneId reportingZone = ZoneId.of("Asia/Ho_Chi_Minh");

        List<ParseResult> parsed = input.stream()
            .map(TimeAwareProcessingDemo::parse)
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(value -> value instanceof Rejected)
            .map(value -> (Rejected) value)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(value -> value instanceof Accepted)
            .map(value -> ((Accepted) value).event())
            .toList();

        Map<String, Event> uniqueEvents = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event previous = uniqueEvents.putIfAbsent(
                event.eventId(), event);
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
            }
        }

        List<Event> paid = uniqueEvents.values().stream()
            .filter(event -> event.status() == Status.PAID)
            .toList();

        List<Event> unmatched = paid.stream()
            .filter(event ->
                !regionByCustomer.containsKey(event.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(event -> Optional.ofNullable(
                    regionByCustomer.get(event.customerId()))
                .map(region -> new Enriched(event, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = included.stream().collect(
            Collectors.toMap(
                row -> new GroupKey(
                    row.event().occurredAt()
                        .atZone(reportingZone)
                        .toLocalDate(),
                    row.region()),
                row -> new Totals(1L, row.event().amount()),
                Totals::merge
            )
        );

        System.out.printf(
            "input=%d valid=%d invalid=%d duplicates=%d " +
            "unique=%d paid=%d cancelled=%d unmatched=%d " +
            "included=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(),
            duplicates, uniqueEvents.size(), paid.size(),
            uniqueEvents.size() - paid.size(),
            unmatched.size(), included.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | orders=%d | revenue=%s%n",
                entry.getKey().day(),
                entry.getKey().region(),
                entry.getValue().orderCount(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

### 8.3. Kết quả dự kiến

```text
input=8 valid=7 invalid=1 duplicates=1 unique=6 paid=5 cancelled=1 unmatched=1 included=4 groups=4
2026-11-01 | Bắc | orders=1 | revenue=100000
2026-11-01 | Nam | orders=1 | revenue=20000
2026-11-02 | Bắc | orders=1 | revenue=60000
2026-11-02 | Nam | orders=1 | revenue=80000
REJECT E06 INVALID_OR_MISSING_OFFSET
UNMATCHED E04
```

### 8.4. Đọc kết quả theo đúng ý nghĩa thời gian

- `E01` xảy ra lúc `2026-11-01T16:50Z`, tức **23:50 ngày 01/11** tại TP.HCM → **ngày kinh doanh 2026-11-01**.
- `E02` xảy ra lúc `17:10Z ngày 01/11`, tức **00:10 ngày 02/11** tại TP.HCM → **ngày kinh doanh 2026-11-02**, không phải 01/11.
- `E03` có timestamp gốc `2026-11-02T00:25+07:00` → chính ngày **02/11** tại TP.HCM.
- `E07` ghi `2026-11-01T23:45+07:00` → **ngày 01/11** tại TP.HCM.
- Dòng `E02` cuối là **bản gửi lại**, vì `"2026-11-02T00:10+07:00"` và `"2026-11-01T17:10Z"` là cùng `Instant`. Sau chuẩn hóa `eventId` và `status`, hai đối tượng `Event` bằng nhau.
- `E06` thiếu offset trong timestamp; bài này **không suy đoán giờ nguồn là UTC hay Việt Nam** → từ chối.
- `E04` hợp lệ về thời gian nhưng `C99` không khớp bảng khu vực; không được tự gán một vùng để báo cáo có vẻ đầy đủ.
- `E05` hợp lệ nhưng `CANCELLED` nên không thuộc chỉ số doanh thu `PAID`.

Tổng theo ngày: **01/11 = 120000 VND**, **02/11 = 140000 VND**, toàn bộ **260000 VND** sau khi áp dụng hợp đồng.

### 8.5. Đối soát

```text
input = invalid + duplicates + cancelled + unmatched + included
      = 1 + 1 + 1 + 1 + 4 = 8

input = invalid + valid
      = 1 + 7 = 8

valid = duplicates + unique
      = 1 + 6 = 7

unique = cancelled + paid
       = 1 + 5 = 6

paid = unmatched + included
     = 1 + 4 = 5

SUM(report.orderCount) = included = 4
SUM(report.revenue) = 100000 + 20000 + 60000 + 80000
                    = 260000 VND

SUM(PAID trước join) = 260000 + 30000 (E04)
                     = 290000 VND
```

**Các đẳng thức phụ thuộc hợp đồng ví dụ**: không có sự kiện hợp lệ nào bị chia thành nhiều dòng sau join, bảng khách là N:1 và các nhánh lỗi/phân loại loại trừ nhau. Khi xử lý bản ghi có nhiều lỗi, join một–nhiều, hoàn tiền hoặc phiên bản cập nhật, phải viết phép đối soát phù hợp, không sao chép công thức một cách máy móc.

## 9. Cửa sổ thời gian: ranh giới nửa mở và sự kiện đến muộn

Báo cáo theo **ngày địa phương** khác với việc chia **cửa sổ năm phút theo Instant**. Với cửa sổ tumbling 5 phút theo UTC epoch và mốc chia căn theo epoch:

\[
\mathrm{windowStart}(t)
= \left\lfloor\frac{\mathrm{epochSeconds}(t)}{300}\right\rfloor\times 300.
\]

```java
static Instant fiveMinuteWindowStart(Instant time) {
    long startSeconds =
        Math.floorDiv(time.getEpochSecond(), 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}

Instant event = Instant.parse("2026-11-01T17:12:34Z");
Instant start = fiveMinuteWindowStart(event);
// start = 2026-11-01T17:10:00Z
```

Sử dụng `Math.floorDiv` thay vì chia nguyên cắt về 0 giúp xử lý đúng các thời điểm **trước epoch 1970**. Cửa sổ chứa các sự kiện trong **`[17:10,17:15)`**. Với cửa sổ theo **giờ địa phương**, kể cả khi qua DST, cần định nghĩa rõ lịch căn cửa sổ, múi giờ và cách xử lý khoảng thiếu/mơ hồ; không mặc định chia epoch tương đương mọi cửa sổ lịch.

### 9.1. Event time không trùng thứ tự nhận

Ví dụ các sự kiện đến:

```text
Nhận 09:07: eventTime=08:59
Nhận 09:08: eventTime=09:06
Nhận 09:09: eventTime=08:57 (đến muộn)
```

Nếu cần tổng hợp theo event time:

- Sự kiện `08:59` và `08:57` thuộc cửa sổ `[08:55,09:00)`.
- Sự kiện `09:06` thuộc cửa sổ `[09:05,09:10)`.
- **Watermark** là cơ chế thể hiện tiến triển ước tính của event time để xác định thời điểm đóng/công bố cửa sổ. Không có bảo đảm tuyệt đối rằng sự kiện cũ hơn sẽ không xuất hiện sau watermark.
- Chính sách late events quyết định có **bỏ với thống kê**, **đưa vào side output** hay **cập nhật/retract kết quả đã công bố**.

Một pipeline chỉ lưu `LocalDate` sau chuẩn hóa không thể phân các sự kiện này vào cửa sổ 5 phút. **Giữ `Instant` cho event time**, rồi tạo khóa cửa sổ/ngày ở đúng bước tổng hợp.

## 10. Batch: lọc theo ngày kinh doanh mà không phụ thuộc máy chạy

Trong batch, thường cần tính báo cáo từ một snapshot cố định. Quy trình nên là:

1. Chốt `sourceSnapshotId`, `contractVersion`, `reportingZone`, ngày hoặc khoảng ngày kinh doanh.
2. Parse timestamp nguồn có hợp đồng rõ (ISO offset/epoch unit/vùng nguồn), kiểm tra dữ liệu thiếu và sai định dạng.
3. Chuẩn hóa thành `Instant`; giữ raw timestamp hoặc tham chiếu nguồn nếu cần audit.
4. Dùng `LocalDate.atStartOfDay(reportingZone).toInstant()` cho **hai ranh giới nửa mở** của kỳ báo cáo.
5. Chuẩn hóa, lọc, join và tổng hợp; đối soát bản ghi bị loại, bị trùng hoặc không khớp.
6. Ghi kết quả theo khóa ngày/vùng/snapshot để chạy lại an toàn; theo dõi ảnh hưởng của sự kiện đến muộn hay sửa dữ liệu.

Nếu nguồn nằm trong SQL và lưu timestamp thể hiện thời điểm tuyệt đối, điều kiện lọc phổ biến là:

```sql
SELECT order_id, occurred_at, amount
FROM orders
WHERE occurred_at >= :utc_start
  AND occurred_at < :utc_end;
```

Ở đây `:utc_start` và `:utc_end` là **hai mốc tuyệt đối được tính từ ngày địa phương và zone báo cáo**. Dùng `WHERE DATE(occurred_at) = :day` mà không xét session timezone hoặc semantics DB có thể tạo sai lệch khi đổi môi trường và còn làm giảm khả năng tận dụng index, tùy hệ quản trị.

**Ví dụ PostgreSQL:** với cột `timestamptz`, biểu thức `(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` có thể lấy ngày lịch theo vùng đã chọn. Chi tiết kiểu timestamp, chuyển đổi vùng và lưu offset **khác nhau giữa các database**; phải kiểm tra dialect và kiểu cột thực tế. Một cột lưu “timestamp without time zone” không tự cho biết UTC hay giờ địa phương.

### Dùng timezone mặc định của JVM là một rủi ro

`ZoneId.systemDefault()` phụ thuộc cấu hình môi trường. Một job chạy trên máy developer hoặc hai container có múi giờ mặc định khác nhau có thể phân ngày khác nhau nếu không truyền zone tường minh.

Vì vậy hãy chọn zone báo cáo từ **hợp đồng và cấu hình đã được chụp thành phiên bản**, rồi truyền `ZoneId` vào hàm tính; không để logic định nghĩa doanh thu/ngày tự phụ thuộc máy chạy.

## 11. Streaming và xử lý phân tán: cùng hợp đồng thời gian

### 11.1. State theo sự kiện và cửa sổ

Streaming cần state như:

```text
Key = (region, windowStart)
State = (count, sumAmount, seenEventIds hoặc tham chiếu dedup state)
Output = (region, windowStart, windowEnd, count, sumAmount, resultVersion)
```

Khi một sự kiện hợp lệ đi qua pipeline, hệ thống:

1. Xác minh `eventId` và phiên bản, tránh phát lại bị tính trùng.
2. Đọc `occurredAt: Instant`, xác định cửa sổ bằng quy tắc đã công bố.
3. Join thông tin cần thiết và cập nhật `count/sumAmount` trong đúng state theo khóa.
4. Xử lý sự kiện đến muộn và cập nhật/retract bản công bố nếu chính sách cho phép.
5. Checkpoint state và tiến độ đọc theo khả năng engine, đồng thời ghi sink bằng khóa idempotent.

**Không dùng thời điểm xử lý để phân cửa sổ** nếu yêu cầu là doanh thu theo thời điểm giao dịch. Ngược lại, với KPI “số sự kiện được server xử lý mỗi phút”, processing time có thể là trục thời gian phù hợp.

### 11.2. Join theo thời gian hiệu lực

Ví dụ khách hàng `C01` ở Bắc trước một mốc thời gian và chuyển sang Nam sau đó. Một phép join `order.customerId → customer.region` theo **snapshot hiện tại** có thể đưa tất cả đơn lịch sử sang Nam, dù khi xảy ra giao dịch khách còn ở Bắc.

Nếu hợp đồng yêu cầu khu vực tại lúc phát sinh đơn, có thể cần **temporal/as-of join** theo cả khóa và khoảng hiệu lực:

```text
customerId = C01
version A: region=Bắc, validFrom=t0, validTo=t1
version B: region=Nam, validFrom=t1, validTo=t2

Order tại occurredAt=t:
  chọn đúng bản customer có validFrom <= t < validTo
```

Các khoảng phiên bản cho cùng khóa phải **không chồng lấn** nếu mỗi sự kiện chỉ được phép match một bản. Timestamps ở hai phía phải được chuẩn hóa về cùng ý nghĩa `Instant` trước khi so sánh; không lấy các `LocalDateTime` thuộc hai múi giờ khác nhau để so trực tiếp.

### 11.3. Tính đúng trên nhiều worker

Trong hệ thống phân tán, các worker phải cùng dùng:

- `ZoneId` và phiên bản quy tắc thời gian đã được kiểm soát.
- Cùng cách parse timestamp (offset hoặc region), độ chính xác và đơn vị epoch.
- Cùng cách căn cửa sổ và ranh giới nửa mở.
- Cùng khóa sự kiện/khóa nhóm và chính sách dedup/replay.
- Cùng quy tắc join thời gian hiệu lực, watermark, xử lý late events.
- Cùng đơn vị tiền và chính sách cộng/tổng hợp để đối soát.

**Không trộn UTC và giờ địa phương tại chỗ:** nếu worker A dùng UTC và worker B dùng `Asia/Ho_Chi_Minh` để tạo `businessDate`, cùng một sự kiện có thể đi vào hai nhóm khác nhau. `parallelStream()` trong JVM cũng không tự cung cấp watermark, checkpoint hoặc state bền vững; những bảo đảm này thuộc về engine/broker/sink.

**Backpressure:** khi đầu vào đến nhanh hơn việc parse, join, cập nhật state hoặc ghi kết quả, cần điều tiết tốc độ, giám sát consumer lag, watermark lag, state size, retry và số cửa sổ còn mở. Đừng bỏ bản ghi âm thầm hoặc thay event time bằng processing time chỉ để giảm lag.

## 12. Những lỗi thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Parse `2026-11-02T00:10` như UTC dù nguồn không nói | Dịch thời điểm 7 giờ hoặc hơn | Bắt buộc offset hoặc source zone rõ |
| Tưởng `+07:00` là tên múi giờ cụ thể | Không biết quy tắc thay đổi theo vùng | Phân biệt `ZoneOffset` và `ZoneId` |
| Dùng `LocalDateTime` làm event time tuyệt đối | Không thể xác định duy nhất Instant | Dùng `Instant` khi biết mốc thực |
| Lấy ngày từ chuỗi `Z` cho báo cáo theo Việt Nam | Lệch ngày quanh nửa đêm | `instant.atZone(reportingZone).toLocalDate()` |
| Dùng `ZoneId.systemDefault()` | Kết quả thay đổi theo máy chạy | Truyền zone từ hợp đồng |
| Cộng chính xác 24 giờ để sang ngày mới | Sai qua ngày DST | Tính `date.plusDays(1).atStartOfDay(zone)` |
| Dùng `23:59:59` làm cuối ngày | Bỏ sót nano/micro giây | Khoảng nửa mở `[start,nextStart)` |
| Xem offset là bất biến cho cả một vùng | Sai vào thời kỳ DST hoặc lịch sử | Dùng quy tắc zone theo từng Instant |
| Dùng `LocalDateTime.atZone` mà không kiểm tra DST | Âm thầm dịch giờ gap/chọn offset overlap | `getValidOffsets` và chính sách rõ |
| Nhầm epoch giây với mili giây | Ngày sai xa | Schema đơn vị và API đúng |
| Lấy processing time làm event time | Kết quả lệch cửa sổ khi lag/replay | Gắn và giữ `occurredAt` đúng |
| Chỉ giữ ngày sau parse | Không thể tái nhóm theo cửa sổ phút | Giữ `Instant` chi tiết |
| Dùng inner join với bảng lịch sử mà bỏ điều kiện thời gian | Nở dòng hoặc gắn vùng sai | Temporal join theo hiệu lực |
| Chống trùng bằng chuỗi timestamp nguyên văn | Cùng Instant nhưng offset khác bị đếm hai lần | Chuẩn hóa về Instant và khóa sự kiện |
| Bỏ late events sau watermark mà không ghi số liệu | Thiếu doanh thu không truy vết | Side output/metric và chính sách cập nhật |
| Không lưu zone/schema version khi replay | Chạy lại khó giải thích chênh lệch | Metadata phiên bản và snapshot |

## 13. Checklist kiểm chứng một pipeline thời gian

- **Định nghĩa:** chỉ số dùng event time, ingestion time hay processing time? Vì sao?
- **Schema:** trường nguồn có offset, region, epoch hay local time không? Đơn vị và precision ra sao?
- **Parse:** thiếu offset, sai ngày, ký tự lạ, timestamp không tồn tại/mơ hồ được xử lý ở đâu?
- **Đồng hồ:** đồng hồ nguồn có đủ tin cậy? Có phát hiện độ trễ âm/bất thường?
- **Zone:** `reportingZone` có được truyền tường minh và version hóa không?
- **Ngày:** tập ranh giới `[start,nextStart)` dùng zone đúng? Có test sát nửa đêm?
- **DST:** có test gap và overlap ở các vùng có chuyển offset không?
- **Khử trùng:** cùng sự kiện biểu diễn bằng `Z` và `+07:00` có được nhận diện không?
- **Join:** dữ liệu tham chiếu có đúng phiên bản có hiệu lực tại `occurredAt` không?
- **Window:** có định nghĩa tumbling/sliding/session, anchor, watermark và late-event policy?
- **State:** thời gian retention/TTL có phù hợp độ trễ và replay không?
- **Đối soát:** số đầu vào, invalid, duplicate, cancelled, unmatched và included có khép kín không?
- **Vận hành:** lag, backpressure, checkpoint, sink idempotency và cập nhật kết quả đã công bố có được kiểm tra?
- **Tái lập:** cùng snapshot, quy tắc zone/time và hợp đồng có cho cùng kết quả không?

## 14. Bài tập tự luyện tập

1. Hai chuỗi `2026-11-01T17:10:00Z` và `2026-11-02T00:10:00+07:00` mô tả cùng một `Instant` hay không? Hãy chứng minh bằng Java.
2. `LocalDateTime.of(2026,11,2,0,10)` có thể chuyển thẳng thành `Instant` mà không có thông tin nào khác không? Nếu không, cần gì?
3. Một đơn xảy ra lúc `2026-11-01T16:59Z` nhưng được xử lý lúc `2026-11-01T17:05Z`. Ngày doanh thu theo `Asia/Ho_Chi_Minh` là ngày nào?
4. Lập ranh giới `Instant` cho ngày `2026-11-02` ở Việt Nam và giải thích vì sao dùng khoảng nửa mở.
5. Vì sao ngày có DST có thể không dài đúng 24 giờ? Hãy dùng `Duration.between(start, nextStart)` cho `America/New_York` ở ngày `2026-03-08`.
6. Dùng `getValidOffsets` để kiểm tra `2026-03-08T02:30` và `2026-11-01T01:30` ở New York. Đề xuất chính sách khi nguồn chỉ chứa local time.
7. Một event payload được gửi hai lần: một lần offset `Z` và một lần `+07:00`, nhưng cùng eventId và Instant. Vì sao chống trùng theo chuỗi timestamp là chưa đủ?
8. Với code ví dụ, nếu đổi `reportingZone` thành UTC, các đơn `E01`, `E02` và `E03` thuộc ngày nào? Số tiền **toàn cục** có thay đổi không?
9. Một khách chuyển khu vực lúc `t1`. Viết điều kiện temporal join đảm bảo đơn có `occurredAt < t1` vẫn thuộc vùng cũ.
10. Giải thích sự khác nhau giữa chọn cửa sổ 5 phút theo epoch UTC và chọn ngày lịch theo zone, đặc biệt khi qua DST.
11. Thiết kế bộ chỉ số `input, invalid, duplicate, businessFiltered, unmatched, included` cho ví dụ và giải thích vì sao tổng bằng 8.
12. Một job batch được chạy lại sau khi cập nhật dữ liệu múi giờ. Những metadata và nguồn nào cần giữ để điều tra kết quả khác nhau?

**Ghi nhớ:** **`Instant`** xác định thời điểm tuyệt đối; **`LocalDateTime`** là giờ đồng hồ chưa có vùng; **offset** là độ lệch UTC; **`ZoneId`** chứa quy tắc múi giờ; **`ZonedDateTime`** gắn thời điểm với cách biểu diễn địa phương. Trong `DATA_PROCESSING`, hãy parse timestamp có hợp đồng, lưu event time đủ chính xác, chọn vùng kinh doanh tường minh và dùng khoảng thời gian nửa mở cho lọc/nhóm. Khi triển khai bằng Java Collections/Stream API, batch, streaming hay xử lý phân tán, còn phải quản lý dữ liệu đến muộn, state, cửa sổ, backpressure, lỗi, replay và đối soát để kết quả thời gian luôn có thể giải thích.
