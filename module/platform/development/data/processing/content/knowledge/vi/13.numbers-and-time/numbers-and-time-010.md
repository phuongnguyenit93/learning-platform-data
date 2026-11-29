# Giữ quy tắc tính toán ổn định để đối soát kết quả

> **Chương:** Số và thời gian  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán; quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định thế nào là **kết quả tính toán ổn định** và **đối soát được** giữa các lần chạy, các phân vùng và các phiên bản pipeline.
2. Khai báo hợp đồng cho số liệu: đơn vị, kiểu số, độ chính xác, scale, quy tắc làm tròn, tập bản ghi được tính và giá trị thiếu.
3. Phân biệt ngày lịch, thời điểm tuyệt đối, offset và timezone; đặt quy tắc event time, ngày nghiệp vụ và cửa sổ thời gian một cách tường minh.
4. Dùng Java `BigDecimal` và `java.time` để tính tổng, đếm, trung bình, nhóm theo ngày ổn định và hợp nhất kết quả từ nhiều phân vùng.
5. Phát hiện các nguyên nhân sai lệch: số thực nhị phân, làm tròn sớm, dữ liệu trùng, timezone mặc định, sự kiện đến muộn, snapshot tham chiếu không nhất quán hoặc thứ tự xử lý thay đổi.
6. Thiết kế phép đối soát đầu vào–đầu ra, bộ kiểm thử độc lập cách chia batch/partition và quy trình khôi phục khi retry/checkpoint.

## 2. “Ổn định” là một hợp đồng kết quả, không chỉ là code chạy không lỗi

Giả sử job tổng hợp doanh thu theo khách hàng và ngày. Hôm nay chạy với một file CSV, ngày mai chạy lại từ cùng snapshot, hoặc chia file thành bốn partition và chạy song song. Nếu điều kiện đầu vào tương đương, người dùng kỳ vọng cùng tổng tiền, cùng số giao dịch và cùng khóa ngày.

**Tính ổn định cần mô tả rõ những gì phải giống nhau:**

- **Giá trị nghiệp vụ:** tổng, số lượng, trung bình và bản ghi được chọn.
- **Khóa và phạm vi:** cùng khách hàng, currency, ngày nghiệp vụ, cửa sổ thời gian và trạng thái được phép.
- **Độ chính xác:** quy tắc làm tròn, precision, scale, đơn vị đo, thứ tự tính.
- **Tính đầy đủ:** không bỏ sót, nhân đôi hoặc gộp nhầm bản ghi.
- **Khả năng tái lập:** cùng dữ liệu, cùng phiên bản quy tắc và cùng dữ liệu tham chiếu phải cho cùng kết quả.
- **Tính quan sát:** kết quả có metadata và số liệu đối soát để điều tra khác biệt, không chỉ một dòng “SUCCESS”.

Trong một số hệ thống, đầu ra là **tập hợp** hoặc **bảng theo khóa**, nên thứ tự dòng khi xuất không phải một phần nghiệp vụ. Tuy vậy, để so file hoặc tạo checksum ổn định, ta vẫn cần một **thứ tự serialize chuẩn**. Nếu thứ tự bản ghi có ý nghĩa (ví dụ bảng xếp hạng), nó phải được ghi vào hợp đồng.

```mermaid
flowchart LR
    S[(Nguồn có version)] --> P["Parse / Validate"]
    P --> N["Chuẩn hóa số và thời gian"]
    N --> D["Dedup theo khóa nếu cần"]
    D --> F["Filter nghiệp vụ"]
    F --> G["Group & aggregate"]
    G --> X["Finalize / rounding"]
    X --> C["Canonical output + đối soát"]
    C --> O[(Sink)]
    P -->|Bản ghi sai| Q[(Quarantine)]
    C --> M[(Metrics và audit)]
```

Thay đổi vị trí một bước có thể làm thay đổi số liệu. Ví dụ, lọc trước khi xác thực mọi bản ghi làm mất một phần báo cáo lỗi; làm tròn trước khi cộng thay vì sau khi cộng làm đổi tổng; thay timezone trước khi xác định ngày có thể chuyển giao dịch sang nhóm khác.

## 3. Bảng hợp đồng tính toán cần chốt trước khi triển khai

Ví dụ một báo cáo doanh thu cho các khoản thanh toán có trạng thái `PAID`:

| Thuộc tính | Hợp đồng minh họa |
|---|---|
| Đơn vị số tiền | Chỉ `USD`; không tự cộng các currency khác |
| Dữ liệu thô | Chuỗi thập phân ASCII như `"100.10"`, **đúng hai chữ số sau dấu chấm** |
| Kiểu Java | `BigDecimal`; tránh `double` cho phép cộng tiền cần chính xác |
| Giới hạn | Không âm; tối đa 12 chữ số nguyên và hai chữ số thập phân; vi phạm thì reject |
| Phần tử được tính | Một giao dịch `paymentId` hợp lệ, duy nhất và trạng thái `PAID` |
| Ngày nghiệp vụ | `Instant` của sự kiện chuyển theo `Asia/Ho_Chi_Minh`, rồi lấy `LocalDate` |
| Khóa nhóm | `(businessDay, customerId)`; nếu đa currency phải thêm currency |
| Phép tổng | Cộng `BigDecimal` chính xác; không làm tròn trước mỗi lần cộng |
| Số lượng | `long` với `Math.addExact`, hoặc kiểu số đếm lớn hơn khi cần |
| Trung bình | `sum / count`, chỉ chia **sau khi hợp nhất**; scale 2, `HALF_UP` theo hợp đồng minh họa |
| Thứ tự xuất | `businessDay ASC` rồi `customerId ASC` |
| Bản ghi lỗi | Tách riêng theo mã lỗi; không âm thầm đổi giá trị lỗi thành 0 |
| Replay/snapshot | Lưu phiên bản schema, rule, timezone, nguồn và checkpoint đã dùng |

Đây là hợp đồng của **bài học**, không phải tiêu chuẩn mặc định cho mọi dự án. Chẳng hạn sản phẩm khác có thể phải áp dụng `HALF_EVEN` theo quy định tài chính, số tiền VND nguyên đơn vị đồng, hoặc sử dụng ngày báo cáo tính theo UTC.

**Một điểm thường bỏ sót:** định dạng (`"100.10"`), giá trị số (`100.10`) và ý nghĩa nghiệp vụ (100,10 USD của một khoản thanh toán thực) là ba lớp khác nhau. Parse thành công vẫn chưa bảo đảm giao dịch đó được tính đúng một lần.

## 4. Số thập phân: độ chính xác, scale và giới hạn miền giá trị

### `double` không phù hợp để đối soát tiền chính xác đến cent

`double` biểu diễn số theo dạng nhị phân dấu phẩy động. Nhiều số thập phân như `0.1` và `0.2` không thể biểu diễn chính xác tuyệt đối. Vì vậy:

```java
System.out.println(0.1 + 0.2 == 0.3); // false
System.out.println(0.1 + 0.2);        // 0.30000000000000004
```

Điều này không có nghĩa `double` luôn sai: nó phù hợp cho nhiều phép đo, thống kê và tính toán khoa học khi đã xác định dung sai. Nhưng với số tiền có hợp đồng so sánh **chính xác**, nên dùng `BigDecimal` từ chuỗi thập phân đã kiểm chứng hoặc số nguyên theo đơn vị nhỏ nhất.

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);
System.out.println(sum.toPlainString()); // 0.30

// Tránh tạo bằng new BigDecimal(0.1):
// nó ghi lại giá trị nhị phân gần 0.1, không đúng 0.1 thập phân.
```

### `precision`, `scale` và `equals`

`BigDecimal("1234.50")` có **precision = 6** và **scale = 2**. Hai giá trị `1.0` và `1.00` bằng nhau về số học (`compareTo == 0`) nhưng `equals` trả `false` vì scale khác nhau.

```java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");
System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
```

Nếu dùng `BigDecimal` làm khóa trong `HashMap` hoặc gọi `distinct()`, cần quyết định scale có thuộc ý nghĩa khóa hay không. Với một số tiền đã có đơn vị và scale cố định, nên **chuẩn hóa scale trước** rồi mới dùng trong các phép so khớp theo `equals`. Trong báo cáo tổng hợp, hãy quy định cả **giá trị số học** lẫn **biểu diễn khi xuất**.

### Kiểm tra đầu vào trước khi tính

Với hợp đồng nguồn `0.00`, `12.30`, `1234.50`, một regex tường minh có thể là:

```java
private static final Pattern MONEY =
    Pattern.compile("(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}");

static BigDecimal parseMoney(String text) {
    if (text == null || !MONEY.matcher(text).matches()) {
        throw new IllegalArgumentException("INVALID_MONEY_FORMAT");
    }
    return new BigDecimal(text);
}
```

Đoạn mã cần `import java.util.regex.Pattern;` và `import java.math.BigDecimal;`. Hợp đồng này từ chối `"1,000.00"`, `"1.2"`, `"001.00"`, `"-0.01"` và `null` thay vì tự đoán cách sửa. Khi nghiệp vụ có hoàn tiền âm, mở rộng quy tắc số **có chủ đích**, không chặn hoàn tiền bằng cách gán 0.

Với kho lưu trữ kiểu `DECIMAL(p,s)`, phải kiểm tra giá trị có vừa miền biểu diễn hay không. `BigDecimal` của Java có precision rất lớn về mặt thư viện, nhưng database và schema truyền tải có thể có giới hạn nhỏ hơn.

## 5. Làm tròn đúng thời điểm để tránh sai lệch âm thầm

Hai pipeline có thể dùng cùng `RoundingMode` nhưng vẫn cho tổng **khác nhau** nếu làm tròn ở những công đoạn khác nhau.

Giả sử hợp đồng cho phép các giá trị nguồn có **ba chữ số thập phân**, nhưng báo cáo cuối chỉ xuất hai chữ số và dùng `HALF_UP`:

| Bước | Cách A: làm tròn từng dòng trước | Cách B: cộng chính xác rồi làm tròn |
|---|---:|---:|
| Dòng 1 | `0.005 → 0.01` | `0.005` |
| Dòng 2 | `0.005 → 0.01` | `0.005` |
| Tổng báo cáo | **`0.02`** | **`0.01`** |

Hai kết quả phản ánh **hai quy tắc nghiệp vụ khác nhau**. Không thể tùy tiện đổi vị trí làm tròn chỉ để code dễ viết hoặc giảm dữ liệu trung gian.

```java
import java.math.RoundingMode;

BigDecimal p = new BigDecimal("0.005");
BigDecimal q = new BigDecimal("0.005");

BigDecimal roundEach = p.setScale(2, RoundingMode.HALF_UP)
    .add(q.setScale(2, RoundingMode.HALF_UP));
BigDecimal roundFinal = p.add(q)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(roundEach);  // 0.02
System.out.println(roundFinal); // 0.01
```

**Trong ví dụ Java đầy đủ của bài**, nguồn chỉ cho phép **đúng hai chữ số thập phân**, nên không phát sinh trường hợp `0.005`. Bảng phía trên minh họa điều gì xảy ra **nếu hợp đồng khác cho phép độ chính xác lớn hơn**; không trộn hai hợp đồng.

Các quyết định phải ghi rõ:

- Làm tròn **trên từng giao dịch**, trên tổng nhóm hay trên giá trị trung bình cuối?
- Scale đích là bao nhiêu? Với giá tiền, tiền thuế, tỷ lệ hoặc phần trăm có thể khác nhau.
- Chế độ `HALF_UP`, `HALF_EVEN`, `DOWN`... nào được chấp thuận?
- Số tiền âm/hoàn trả có sử dụng cùng quy tắc làm tròn không?
- Có chấp nhận dữ liệu phải làm tròn ở bước parse không, hay `RoundingMode.UNNECESSARY` để từ chối?

Nên đặt tên rõ cho các bước `parse → compute → finalize/round → serialize` để tránh vô tình làm tròn nhiều lần.

## 6. Tính kết hợp và thứ tự khi cộng số

Tổng hợp từng phần chỉ độc lập với cách chia dữ liệu khi phép gộp **bảo toàn ngữ nghĩa**. Với số thập phân chính xác:

\[
(a+b)+c=a+(b+c)
\]

và:

\[
a+b=b+a.
\]

Tuy nhiên, trên số dấu phẩy động nhị phân, tính kết hợp **không đúng tuyệt đối** do sai số làm tròn ở từng phép cộng:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Nếu engine thay đổi thứ tự gom theo partition hoặc số worker, kết quả `double` có thể khác ở chữ số cuối. Có hai nhóm giải pháp:

1. **Yêu cầu kết quả chính xác:** dùng biểu diễn số thích hợp như `BigDecimal`, số nguyên minor units, phép cộng có kiểm soát tràn số và chính sách rounding cố định.
2. **Cho phép sai số đo lường:** định nghĩa độ lệch tuyệt đối/tương đối, thuật toán cộng ổn định số (ví dụ compensated summation) và cách so sánh hợp lý. Dung sai chỉ có ý nghĩa nếu nghiệp vụ **cho phép**; không dùng nó để che chênh lệch doanh thu thực.

Với số nguyên `int`/`long`, phép cộng có thể tràn; Java không tự báo lỗi cho phép cộng thông thường. Nếu muốn fail-fast khi tràn, dùng `Math.addExact` và quyết định kiểu lớn hơn khi quy mô thực tế vượt giới hạn.

## 7. Ngày lịch, thời điểm tuyệt đối, timezone và offset

Java cung cấp những kiểu thời gian có ý nghĩa khác nhau:

| Kiểu | Mang ý nghĩa | Thích hợp cho |
|---|---|---|
| `Instant` | Một thời điểm tuyệt đối trên timeline UTC | Thời gian sự kiện, checkpoint theo thời điểm, so thứ tự thời gian |
| `LocalDate` | Một ngày lịch, không chứa timezone | Khóa ngày nghiệp vụ sau khi đã chọn zone |
| `LocalDateTime` | Ngày và giờ tại địa phương, không có zone/offset | Dữ liệu giao diện hoặc thời gian địa phương cần thêm quy tắc |
| `OffsetDateTime` | Ngày giờ kèm offset `+07:00`/`Z` | Parse timestamp có offset từ nguồn |
| `ZonedDateTime` | Ngày giờ theo vùng có quy tắc timezone | Quy đổi ngày/giờ theo `ZoneId`, xét DST khi có |
| `ZoneId` | Danh tính timezone và quy tắc chuyển đổi | `Asia/Ho_Chi_Minh`, `Europe/Berlin` |

Một chuỗi `"2026-11-29T00:05:00"` không tự xác định thời điểm tuyệt đối vì thiếu offset và zone. Nếu gán UTC hoặc `Asia/Ho_Chi_Minh` sẽ cho **hai Instant khác nhau**. Vì vậy không lấy timezone mặc định của máy chạy để đoán.

### Ví dụ đi qua ranh giới ngày ở Việt Nam

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant eventTime = Instant.parse("2026-11-28T17:05:00Z");
LocalDate utcDay = eventTime.atZone(ZoneId.of("UTC")).toLocalDate();
LocalDate vnDay = eventTime.atZone(businessZone).toLocalDate();

System.out.println(utcDay); // 2026-11-28
System.out.println(vnDay);  // 2026-11-29
```

Giao dịch **không thay đổi thời điểm**; chỉ thay đổi *cách ánh xạ thời điểm vào ngày lịch*. Nếu chạy báo cáo theo ngày Việt Nam mà dùng `UTC` ở một worker, dữ liệu gần nửa đêm sẽ bị gán sang ngày khác.

**Offset không thay thế hoàn toàn timezone:** `+07:00` chỉ là một độ lệch tại một thời điểm; `Asia/Ho_Chi_Minh` định danh vùng có bộ quy tắc theo lịch sử. Với các vùng có DST, cùng `LocalDateTime` có thể mơ hồ (giờ lặp) hoặc không tồn tại (giờ bị nhảy). Khi nguồn không chứa offset, chính sách giải quyết giờ mơ hồ cần được xác nhận chứ không mặc nhiên dùng quy tắc mặc định.

## 8. Parse thời gian tường minh, không dùng ngày hiện tại để bù lỗi

Khi nguồn có timestamp ISO 8601 kèm `Z` hoặc offset, nên parse thành `Instant` hoặc `OffsetDateTime` theo hợp đồng. Khi nguồn là ngày địa phương `dd/MM/uuuu`, dùng `DateTimeFormatter` với `ResolverStyle.STRICT` để từ chối ngày không có thật:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.time.format.DateTimeParseException;
import java.util.Locale;

DateTimeFormatter dateFormat = DateTimeFormatter.ofPattern(
    "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
).withResolverStyle(ResolverStyle.STRICT);

LocalDate valid = LocalDate.parse("29/02/2024", dateFormat);
// LocalDate.parse("29/02/2025", dateFormat)
// sẽ ném DateTimeParseException vì ngày không tồn tại.
```

Để bảo đảm có thể tính lại kết quả, cần quyết định:

- Chuỗi không có offset bị từ chối hay gán một `ZoneId` công bố?
- Nguồn dùng giây epoch (`Instant.ofEpochSecond`) hay mili giây (`ofEpochMilli`)?
- Có giới hạn năm cho phép, độ chính xác nanosecond hay quy tắc truncate?
- Event không parse được sẽ vào quarantine, retry hoặc dừng job?
- Timezone và phiên bản dữ liệu quy tắc giờ (tzdb) thay đổi có làm thay đổi ngày lịch lịch sử không? Nếu cần đối soát qua nhiều năm, lưu thêm metadata phiên bản và/hoặc ngày nghiệp vụ đã xác định theo quy tắc lúc chạy.

Không dùng `LocalDate.now()` hay `Instant.now()` để thay một timestamp lỗi trong số liệu cần đối soát: cùng bản ghi đọc lại ngày khác sẽ bị chuyển sang nhóm khác.

## 9. Cửa sổ thời gian và sự kiện đến muộn

Trong batch, thường có một phạm vi hữu hạn; khi đọc xong, ta tính báo cáo của kỳ đã chọn. Trong streaming, dữ liệu đến liên tục, nên cần định nghĩa **cửa sổ thời gian**:

- **Tumbling window:** các cửa sổ cố định không chồng lên nhau, ví dụ mỗi 5 phút.
- **Sliding window:** một event có thể thuộc nhiều cửa sổ, ví dụ cửa sổ 1 giờ trượt mỗi 5 phút.
- **Session window:** nhóm các event theo khoảng ngắt hoạt động với chính sách riêng.

Để định nghĩa chính xác, dùng khoảng **nửa mở** `[start, end)`: chứa thời điểm ở `start` nhưng không chứa `end`. Với hai cửa sổ liên tiếp, một event đúng ranh giới chỉ thuộc một cửa sổ:

```text
[10:00, 10:05) → chứa 10:00 và 10:04:59.999...
[10:05, 10:10) → chứa 10:05, không chứa 10:10
```

**Event time** là thời gian sự kiện thực sự diễn ra; **processing time** là thời gian worker xử lý. Một event lúc 10:03 nhưng nhận vào lúc 10:08 phải đi vào cửa sổ nào phụ thuộc hợp đồng. Nếu báo cáo theo event time, nó vẫn thuộc `[10:00, 10:05)`; hệ thống phải quyết định có nhận event đến muộn hay không.

```mermaid
flowchart TD
    A[(Event stream)] --> V["Parse thời điểm + kiểm tra trạng thái"]
    V --> W["Gán window theo eventTime"]
    W --> S["Cập nhật (sum, count) theo key/window"]
    S --> K{"Đủ điều kiện phát kết quả?"}
    K -->|Có| O[(Upsert snapshot / changelog)]
    K -->|Chưa| B["Tiếp tục giữ state"]
    V -->|Sai format| Q[(Quarantine)]
    L["Watermark + chính sách lateness"] --> K
```

Watermark mô tả tiến độ event time theo ngữ nghĩa của engine; nó không biến mọi event đến sau thành không thể xử lý. Cần một chính sách cụ thể cho late events: bỏ có đo đếm, cập nhật lại cửa sổ đã phát, đưa vào sink đối soát, hoặc chờ thêm trước khi chốt.

Để tái lập kết quả, ghi rõ **cửa sổ được định nghĩa bằng zone nào**, điều kiện phát và cập nhật kết quả, ngưỡng trễ, TTL của state và khóa phiên bản sink.

## 10. Tổng hợp từng phần: giữ trạng thái đủ thông tin để hợp nhất

Một công đoạn tổng hợp theo khóa nên giữ **trạng thái** `Stats(sum, count)` thay vì chỉ giữ trung bình đã làm tròn:

\[
(\mathrm{sum}_1,\mathrm{count}_1)\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

Phần tử đơn vị `(0,0)` không làm đổi kết quả. Với số thập phân chính xác và count không tràn, phép merge kết hợp và giao hoán nên không phụ thuộc cách chia partition.

**Không lấy trung bình của các trung bình cục bộ.** Ví dụ partition A có một giá trị 100; partition B có ba giá trị `20, 30, 40`. Trung bình A là 100, trung bình B là 30; lấy `(100+30)/2 = 65` là sai. Trung bình toàn bộ là:

\[
\frac{100+20+30+40}{4}=47.5.
\]

Để tính đúng, giữ `sum` và `count` ở từng partition rồi cộng cả hai trước khi chia. Nếu làm tròn trung bình cục bộ trước khi merge, thông tin đã mất và không thể khôi phục chỉ từ giá trị trung bình.

**Độ chính xác không giải quyết bản ghi trùng.** Với `SUM`, merge cùng một partial hai lần sẽ nhân đôi số liệu. Khi replay, cần nhận diện event, batch hoặc partial đã ghi; `BigDecimal` chỉ đảm bảo phép cộng chính xác trên **các đầu vào được cung cấp**, không bảo đảm tập đầu vào đúng.

## 11. Java 17 hoàn chỉnh: tính trực tiếp và tính theo hai partition phải trùng nhau

Ví dụ dưới đây cho hai partition chứa một số giao dịch quanh mốc **17:00 UTC**, tức 00:00 ngày hôm sau theo `Asia/Ho_Chi_Minh` ở các ngày trong ví dụ. Chúng ta tính **tổng USD, count và average theo ngày Việt Nam và customerId**.

### Dữ liệu mẫu

| Event | customerId | Status | Amount USD | eventTime UTC | Ngày Việt Nam | Tính vào báo cáo? |
|---|---|---|---:|---|---|---|
| `e-01` | `c-01` | PAID | 100.10 | `2026-11-28T16:55:00Z` | 28/11 | Có |
| `e-02` | `c-01` | PAID | 0.20 | `2026-11-28T17:05:00Z` | 29/11 | Có |
| `e-03` | `c-02` | PAID | 50.00 | `2026-11-28T18:00:00Z` | 29/11 | Có |
| `e-04` | `c-01` | PAID | 0.30 | `2026-11-28T17:10:00Z` | 29/11 | Có |
| `e-05` | `c-01` | PENDING | 999.99 | `2026-11-28T19:00:00Z` | 29/11 | Không |
| `e-06` | `c-02` | PAID | 70.10 | `2026-11-29T16:59:00Z` | 29/11 | Có |

Hợp đồng ví dụ: mọi bản ghi đều được **validate trước khi lọc theo trạng thái**, `eventId` là duy nhất trên hai partition, cùng đơn vị USD, khóa `(day, customerId)` được tính từ `Instant` theo zone cố định. Khi đầu vào sai, ví dụ ném lỗi để dừng xử lý; sản phẩm thực có thể chuyển lỗi sang quarantine tùy chính sách.

Lưu chương trình sau thành `StableNumbersAndTimeExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Stream;

public class StableNumbersAndTimeExample {
    enum Status { PAID, PENDING, FAILED }

    record RawEvent(
        String eventId,
        String customerId,
        String status,
        String amountText,
        String eventTimeText
    ) {}

    record Event(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Key(LocalDate day, String customerId)
            implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int dateOrder = day.compareTo(other.day());
            return dateOrder != 0
                ? dateOrder
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        static Stats merge(Stats a, Stats b) {
            return new Stats(
                a.sum().add(b.sum()),
                Math.addExact(a.count(), b.count())
            );
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_AVERAGE");
            }
            return sum.divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    // Đúng hai chữ số thập phân, tối đa 12 chữ số nguyên, không âm.
    private static final Pattern AMOUNT_FORMAT =
        Pattern.compile("(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}");

    static Event parse(RawEvent raw) {
        if (raw == null
                || raw.eventId() == null
                || !raw.eventId().matches("e-[0-9]{2}")
                || raw.customerId() == null
                || !raw.customerId().matches("c-[0-9]{2}")) {
            throw new IllegalArgumentException("INVALID_ID");
        }

        Status status;
        try {
            status = Status.valueOf(raw.status());
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException("INVALID_STATUS", ex);
        }

        if (raw.amountText() == null
                || !AMOUNT_FORMAT.matcher(raw.amountText()).matches()) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(raw.amountText());

        Instant eventTime;
        if (raw.eventTimeText() == null
                || !raw.eventTimeText().endsWith("Z")) {
            throw new IllegalArgumentException("TIME_MUST_HAVE_UTC_Z");
        }
        try {
            eventTime = Instant.parse(raw.eventTimeText());
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME", ex);
        }

        return new Event(
            raw.eventId(), raw.customerId(), status, amount, eventTime
        );
    }

    static Map<Key, Stats> partial(List<RawEvent> source) {
        Map<Key, Stats> result = new HashMap<>();
        for (RawEvent raw : source) {
            Event event = parse(raw); // Mọi dòng phải được kiểm tra.
            if (event.status() != Status.PAID) {
                continue; // Không thuộc doanh thu PAID.
            }
            LocalDate day = event.eventTime()
                .atZone(BUSINESS_ZONE)
                .toLocalDate();
            Key key = new Key(day, event.customerId());
            result.merge(
                key,
                new Stats(event.amountUsd(), 1),
                Stats::merge
            );
        }
        return result;
    }

    static Map<Key, Stats> merge(
            Map<Key, Stats> left, Map<Key, Stats> right) {
        Map<Key, Stats> result = new HashMap<>(left);
        right.forEach((key, value) ->
            result.merge(key, value, Stats::merge));
        return result;
    }

    static String canonical(Map<Key, Stats> result) {
        StringBuilder out = new StringBuilder();
        new TreeMap<>(result).forEach((key, stats) ->
            out.append(key.day())
                .append("|")
                .append(key.customerId())
                .append("|")
                .append(stats.sum().toPlainString())
                .append("|")
                .append(stats.count())
                .append("|")
                .append(stats.average().toPlainString())
                .append("\n")
        );
        return out.toString();
    }

    public static void main(String[] args) {
        List<RawEvent> a = List.of(
            new RawEvent("e-01", "c-01", "PAID",
                "100.10", "2026-11-28T16:55:00Z"),
            new RawEvent("e-02", "c-01", "PAID",
                "0.20", "2026-11-28T17:05:00Z"),
            new RawEvent("e-03", "c-02", "PAID",
                "50.00", "2026-11-28T18:00:00Z")
        );

        List<RawEvent> b = List.of(
            new RawEvent("e-04", "c-01", "PAID",
                "0.30", "2026-11-28T17:10:00Z"),
            new RawEvent("e-05", "c-01", "PENDING",
                "999.99", "2026-11-28T19:00:00Z"),
            new RawEvent("e-06", "c-02", "PAID",
                "70.10", "2026-11-29T16:59:00Z")
        );

        Map<Key, Stats> fromPartitions = merge(
            partial(a), partial(b)
        );
        Map<Key, Stats> fromWholeSource = partial(
            Stream.concat(a.stream(), b.stream()).toList()
        );

        String actual = canonical(fromPartitions);
        String expected = String.join("\n",
            "2026-11-28|c-01|100.10|1|100.10",
            "2026-11-29|c-01|0.50|2|0.25",
            "2026-11-29|c-02|120.10|2|60.05"
        ) + "\n";

        if (!actual.equals(canonical(fromWholeSource))
                || !actual.equals(expected)) {
            throw new AssertionError("RECONCILIATION_MISMATCH");
        }

        System.out.print(actual);
        System.out.println("Reconciled: true");
    }
}
```

Đầu ra dự kiến:

```text
2026-11-28|c-01|100.10|1|100.10
2026-11-29|c-01|0.50|2|0.25
2026-11-29|c-02|120.10|2|60.05
Reconciled: true
```

### Những điểm khiến ví dụ có thể đối soát

1. `BigDecimal` được tạo từ chuỗi đã kiểm chứng **đúng hai chữ số thập phân**, không phụ thuộc locale của máy chạy.
2. `Instant` và `ZoneId.of("Asia/Ho_Chi_Minh")` được dùng tường minh; ngày 29/11 nhận đúng giao dịch 17:05 UTC của ngày 28/11.
3. `Status` được parse trước khi lọc `PAID`. Nếu một dòng `PENDING` có amount/time lỗi, ví dụ vẫn báo lỗi thay vì bỏ qua validation.
4. `Stats(sum,count)` được hợp nhất theo khóa `(LocalDate, customerId)`; tính `AVG` và rounding **sau cùng**.
5. `Math.addExact` tránh âm thầm tràn `long` của count.
6. `TreeMap` tạo thứ tự hàng xác định; `toPlainString()` tạo biểu diễn số dạng thập phân thông thường không dùng ký pháp khoa học.
7. Kết quả partial merge được so với cả **cách tính trực tiếp** và **ba dòng kết quả mong đợi độc lập**. Chỉ so hai phiên bản của cùng một đoạn code chưa đủ để phát hiện một quy tắc sai được cả hai bên dùng chung.

**Giới hạn có chủ đích:** demo giả định sáu `eventId` là duy nhất. Nó không triển khai dedup, checkpoint, xử lý lỗi từng bản ghi hay chính sách hồ sơ khách hàng thay đổi; pipeline thực cần thêm các công đoạn đó theo hợp đồng. Không lấy `Reconciled: true` của ví dụ nhỏ để khẳng định mọi partition hoặc nguồn production đã đúng.

## 12. Đối soát số liệu theo từng ranh giới pipeline

Để kiểm chứng đầy đủ, không chỉ so `SUM` cuối; cần đối soát cả **tập bản ghi đóng góp** và **khóa nhóm**.

Một chuỗi metric có ý nghĩa:

| Ranh giới | Metric hoặc phép đối soát |
|---|---|
| Đọc nguồn | `recordsRead`, `bytesRead`, danh tính snapshot/file/offset |
| Validate | `recordsRead = recordsAccepted + recordsRejected` |
| Dedup nếu có | `recordsAccepted = recordsUnique + recordsDuplicate`, trong cùng phạm vi |
| Lọc trạng thái | `recordsUnique = recordsPaid + recordsNotPaid` nếu phân loại đầy đủ |
| Nhóm/sum | Tổng `count` qua các nhóm bằng `recordsPaid` khi mỗi payment thuộc đúng một nhóm |
| Ngày/khóa | Tổng số bản ghi và sum cho mỗi `(businessDay, customerId)` |
| Sink | Số bản ghi/changelog ghi thành công, version và checkpoint commit |

Trong ví dụ mục 11 không có lỗi/dedup: `recordsRead=6`, `recordsPaid=5`, `recordsNotPaid=1`. Tổng `count` của ba nhóm là `1+2+2=5`. Tổng USD trên mọi nhóm là `100.10 + 0.50 + 120.10 = 220.70`; **không** cộng giao dịch `PENDING=999.99`.

Nếu sau join một-nhiều, một payment có thể sinh nhiều hàng, không còn phép đối soát “mỗi record đầu vào tạo đúng một record đầu ra”. Khi đó phải đếm theo **đơn vị nghiệp vụ** (payment ID) và thiết kế lại công thức phù hợp cardinality.

### Đối soát theo khóa quan trọng hơn so tổng toàn cục

Hai nhóm có thể cùng bị sai theo chiều ngược nhau (một nhóm thừa 100, nhóm khác thiếu 100), trong khi tổng toàn bộ vẫn đúng. Do đó cần so `sum`, `count`, `currency`, `businessDay` và `customerId` của **từng nhóm**, ngoài tổng chung.

### Canonical output và checksum

Muốn đối chiếu hai file xuất, có thể chuẩn hóa:

1. Thứ tự khóa: `businessDay ASC, customerId ASC`.
2. Ngày: ISO `yyyy-MM-dd`.
3. Số: đúng scale, dấu chấm thập phân, không dấu nhóm nghìn; `BigDecimal.toPlainString()`.
4. Encoding và newline: chẳng hạn UTF-8 với `\n`.
5. Schema/rule version và cột tùy chọn: cố định đầy đủ, không dựa vào thứ tự `HashMap`.

Sau đó mới tính checksum (ví dụ SHA-256) trên **byte chuẩn** để phát hiện hai tệp có giống hệt hay không. Hash là một tín hiệu toàn vẹn tiện lợi, nhưng không thay thế phép so theo khóa để tìm nguyên nhân sai lệch và không tự chứng minh tính đúng nghiệp vụ.

## 13. Nguyên nhân làm hai lần chạy cùng dữ liệu cho kết quả khác nhau

| Nguyên nhân | Sai lệch thường thấy | Cách phòng ngừa |
|---|---|---|
| Dùng `double` để cộng tiền | Chênh lệch chữ số cuối, phụ thuộc cách nhóm phép cộng | `BigDecimal`/minor units, kiểm soát rounding |
| Làm tròn từng partial thay vì sau merge | Tổng hoặc average thay đổi theo số partition | Giữ trạng thái có đủ precision, finalize một lần |
| Dùng locale mặc định để parse | `1.234,50` có thể được hiểu khác | Cố định định dạng và locale |
| Dùng timezone mặc định | Bản ghi gần nửa đêm sang ngày khác | `ZoneId` và event time cố định |
| Dùng `now()` cho dữ liệu lỗi | Replay ngày khác tạo khóa khác | Từ chối hoặc xử lý lỗi có chủ đích |
| Dữ liệu trùng/retry | Tổng và count bị nhân đôi | Event ID, partial ID, idempotency/checkpoint |
| Join với dữ liệu tham chiếu thay đổi | Khách hàng chuyển vùng/tier | Snapshot, as-of join, version |
| Không xử lý bản ghi điều chỉnh | Tổng lịch sử khác snapshot hiện tại | Mô hình update/retraction và state |
| So `BigDecimal.equals` khác scale | Cảnh báo chênh lệch giả | Chuẩn hóa scale hoặc so `compareTo` theo hợp đồng |
| Không định nghĩa thứ tự file | Checksum khác dù tập hàng giống nhau | Canonical sort, encoding và newline |
| Chạy song song mà collector/state không an toàn | Mất cập nhật hoặc race condition | Reduction đúng tính kết hợp và quản lý state an toàn |
| Đọc snapshot khác nhau | Khác bộ giao dịch hoặc phiên bản | Ghi source snapshot/watermark/offset range |

Nếu thấy sai lệch, hãy kiểm tra từ **đầu vào, số bản ghi, khóa, time mapping, phép nhóm, phép cộng, rounding, serialization** theo thứ tự này trước khi chỉ sửa số cuối cho khớp.

## 14. Batch, streaming và phân tán: cùng một hợp đồng nhưng khác cách giữ trạng thái

| Tiêu chí | Batch hữu hạn | Streaming | Phân tán |
|---|---|---|---|
| Phạm vi đầu vào | File/kỳ báo cáo/snapshot cố định | Offset liên tục, cửa sổ event time | Nhiều partition và worker |
| Tính toán | Có thể kết thúc rồi finalize | Có thể phát kết quả tạm và cập nhật | Partial aggregation và merge |
| Trạng thái | Map theo khóa, có thể spill | Keyed/window state, watermark và TTL | State theo partition, checkpoint, rescale |
| Đối soát | So báo cáo kỳ trước/sau và nguồn gốc | So snapshot có version hoặc changelog theo watermark | So global result với oracle trên mẫu và đối soát từng partition |
| Lỗi/replay | Chạy lại file/partition | Có thể phát lại cùng event | Task retry có thể gửi lại partial |
| Rủi ro chính | Thay đổi đầu vào hoặc rule | Dữ liệu trễ, update/retract, sink append trùng | Double-count, thứ tự merge, skew, khác môi trường worker |

### Batch

Lưu định danh snapshot và khoảng dữ liệu rõ ràng. Nếu chạy lại từ cùng file nhưng một bảng tra cứu bên ngoài đã cập nhật, kết quả không còn dựa trên cùng đầu vào logic. Cần lưu phiên bản dữ liệu tham chiếu hoặc dùng as-of join.

### Streaming

Phân biệt **snapshot cuối cho cửa sổ** với **kết quả trung gian đã phát**. Ví dụ trạng thái doanh thu ngày 29/11 có thể là 120 tại 10:00 rồi 150 tại 10:05 khi event trễ được chấp nhận. Một sink append từng bản snapshot mà consumer cộng tất cả các dòng lại sẽ đếm trùng. Thiết kế upsert theo `(customerId, day, version)`, changelog/retraction hoặc sink snapshot thay thế rõ ràng.

### Phân tán

Mọi worker cần cùng hợp đồng parse/normalize, cùng timezone và cùng phiên bản logic. Partial merge chỉ đúng nếu các phạm vi dữ liệu **không chồng lặp** hoặc có cơ chế chống double-count. Khi số worker thay đổi, thứ tự cộng trên `double` có thể đổi; với `BigDecimal` và count chính xác, kết quả số học ổn định hơn.

**Backpressure:** việc tính đúng không có nghĩa hệ thống xử lý kịp. Giới hạn số bản ghi/chunk, queue, state windows và tốc độ ghi sink; theo dõi lag, watermark, GC, retry và lượng bản ghi lỗi. Không đánh đổi tính đúng bằng cách tự loại event trễ hoặc cắt bớt trạng thái mà không có chính sách dữ liệu.

## 15. Idempotency, checkpoint và phép điều chỉnh

Một phép cộng trung gian thường **không idempotent**:

\[
S+P+P\neq S+P
\]

nếu `P` là một đóng góp khác 0. Khi worker ghi partial rồi gặp timeout trước khi checkpoint, retry có thể gửi cùng `P` lần nữa; nếu sink cộng mọi delta, tổng tăng sai.

Các chiến lược cần cân nhắc:

- Định danh mỗi event/partial bằng khóa ổn định (ví dụ `eventId` hoặc `(jobId,partitionId,batchId)`) để phát hiện replay.
- Cùng một checkpoint phải phản ánh tương thích **tiến độ nguồn, trạng thái tích lũy và kết quả ghi sink**. Nếu framework hỗ trợ transaction/atomic commit, khai thác đúng khả năng đó.
- Với bảng tổng có ý nghĩa **giá trị hiện tại**, dùng upsert theo khóa và version được kiểm soát; tránh phép cộng delta lặp không có idempotency key.
- Khi có correction, xác định giá trị cũ và giá trị mới; dùng retraction hoặc tái tính dựa trên nguồn sự thật thay vì cộng đè bản mới.
- Ghi phân biệt `eventTime`, `processedAt` và `calculatedAt`: thời gian xử lý lại không được tự biến thành ngày nghiệp vụ.

Ví dụ một thanh toán `p-01` trước đây là `100.10`, sau đó được sửa thành `90.10`. Nếu state đã chứa đóng góp cũ và count của giao dịch không đổi, phép điều chỉnh cần là:

\[
\mathrm{sum}_{new}=\mathrm{sum}_{old}-100.10+90.10
\]

chứ không phải cộng thêm `90.10`. Nếu bản ghi đổi ngày hoặc khách hàng, phải trừ khỏi **khóa nhóm cũ** rồi cộng vào **khóa nhóm mới**; chỉ cập nhật một nhóm là sai. Với `MIN/MAX` hoặc percentile, việc đảo một giá trị có thể cần lưu nhiều dữ liệu hơn trạng thái tối giản.

## 16. Kiểm chứng có hệ thống: oracle, tính chất và ca biên

Không chỉ thử một dataset. Nên sử dụng ba tầng kiểm tra:

1. **Ví dụ có đáp án độc lập:** tập nhỏ tính tay như mục 11, so đúng tổng, count và ngày nghiệp vụ.
2. **So nhiều đường xử lý:** tính trực tiếp một lượt và partial+merge; thay đổi cách chia partition, thứ tự merge và số lô.
3. **Thử tình huống bất thường:** trùng event, late event, thay đổi timezone, thay đổi schema, sai định dạng, update, retry và dữ liệu tham chiếu thay đổi.

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Nguồn rỗng | Không phát sinh nhóm giả; không chia cho 0 |
| `0.10 + 0.20` | `BigDecimal` trả đúng `0.30` |
| Scale khác nhau `1.0` và `1.00` | So giá trị theo chính sách chuẩn hóa, không báo sai giả |
| Dữ liệu `0.005` cần scale 2 | Khác biệt round-each và round-final được kiểm chứng đúng theo hợp đồng |
| Số rất lớn | Không vượt giới hạn schema; phát hiện overflow count |
| 2026-11-28T16:59:59Z | Ngày Việt Nam 28/11 |
| 2026-11-28T17:00:00Z | Ngày Việt Nam 29/11 |
| Ngày 29/02 năm không nhuận | Từ chối |
| Lọc `PENDING` | Không góp doanh thu; vẫn phải qua validation nếu hợp đồng yêu cầu |
| Một `paymentId` xuất hiện hai lần | Không cộng hai lần nếu hợp đồng yêu cầu duy nhất |
| Thay đổi cách chia 1, 2, nhiều partition | Kết quả sum/count/avg giống nhau theo khóa |
| Partial bị gửi lại sau retry | Không double-count ở merge/sink |
| Event đến muộn vào cửa sổ cũ | Theo chính sách lateness: cập nhật hoặc tách đối soát rõ |
| Dữ liệu tham chiếu đổi vùng/tier | Sử dụng snapshot hoặc as-of join đã công bố |
| HashMap duyệt khác thứ tự | Canonical output vẫn giống do sort khóa |
| Worker khác locale/timezone mặc định | Không làm thay đổi parse/nhóm khi dùng hợp đồng tường minh |

### Property-based testing và metamorphic testing

Với tập bản ghi hợp lệ `R`, có thể kiểm tra:

```text
direct(R) == merge(partial(R1), partial(R2), ..., partial(Rp))
```

với nhiều cách chia `R = R1 ⊎ R2 ⊎ ... ⊎ Rp` **không chồng lặp**. Nếu phép merge được thiết kế giao hoán, đổi thứ tự các partial phải giữ kết quả. Một partial rỗng phải là phần tử đơn vị. Nếu đảo thứ tự các event hợp lệ không làm thay đổi ngữ nghĩa nghiệp vụ, tổng cuối theo khóa phải giữ nguyên.

Phải nêu ngoại lệ: **first wins**, chọn top K không có tie-break, làm tròn mỗi bước, window theo arrival order hoặc collector có side effects có thể phụ thuộc thứ tự. Khi đó không được tuyên bố tính bất biến mà không chứng minh.

### So sánh số liệu không nên dựa vào string trước khi chuẩn hóa

`BigDecimal("1.0")` và `BigDecimal("1.00")` bằng nhau về giá trị số nhưng khác chuỗi và scale. Trước khi đối soát file, chuẩn hóa theo cùng quy tắc output. Nếu hệ thống cho phép sai số số thực, so bằng ngưỡng đã thống nhất, không dùng `==` cho mọi đại lượng; cũng không đặt một tolerance lớn tùy tiện để bỏ qua lệch nghiệp vụ.

## 17. Quản trị phiên bản quy tắc và dấu vết tính toán

Để tái lập số liệu sau vài tháng, mỗi kỳ báo cáo nên có đủ metadata:

| Metadata | Tác dụng |
|---|---|
| `sourceSnapshotId`, file hash, offset range | Xác định chính xác tập đầu vào |
| `schemaVersion` | Biết cách đọc/kiểm tra trường |
| `calculationRuleVersion` | Biết công thức, filter, rounding và giới hạn |
| `businessZoneId` và timezone rules version nếu cần | Biết cách xác định ngày/cửa sổ |
| `referenceDataVersion` | Khóa snapshot hoặc as-of join với dữ liệu tham chiếu |
| `currency`, `precision`, `scale`, `roundingMode` | Phân biệt các quy ước số học |
| `jobId`, `partitionId`, `checkpointId` | Truy vết retry, hợp nhất partial và khôi phục |
| `generatedAt` | Biết thời gian tạo báo cáo, **không dùng làm business date** |
| `recordsRead`, `accepted`, `rejected`, `duplicates` | Đối soát số lượng |
| Checksum và canonical schema của output | So tính toàn vẹn giữa các lần xuất |

**Khi quy tắc thay đổi**, không chỉ sửa code rồi ghi đè báo cáo cũ: lưu phiên bản mới, quyết định có backfill hay không, và nêu rõ kết quả cũ được giữ theo quy tắc cũ hay được tính lại từ cùng nguồn. Nếu input, reference snapshot hoặc timezone rules khác, hai báo cáo có cùng tên kỳ chưa chắc có thể so trực tiếp.

## 18. Quy trình điều tra sai lệch đối soát

Khi hai pipeline cho kết quả khác nhau, có thể điều tra theo thứ tự sau:

1. **Xác nhận phạm vi:** cùng kỳ, timezone, source snapshot, schema và reference version chưa?
2. **Đối soát số lượng:** `recordsRead`, `rejected`, `duplicates`, `PAID` có khớp không?
3. **Đối soát khóa:** cùng tập `(day, customerId, currency)` và count từng khóa chưa?
4. **Đối soát số:** parse, đơn vị, precision/scale và thời điểm rounding có giống nhau không?
5. **Kiểm tra thời gian:** event time, offset, zone, ranh giới nửa mở, watermark và late events có xử lý như nhau không?
6. **Kiểm tra join/dedup:** có bản ghi nhân đôi, mất bản ghi, cập nhật cũ ghi đè mới hay khác snapshot không?
7. **Kiểm tra merge/retry:** partial có bị áp dụng hai lần, state đã checkpoint có cùng với sink không?
8. **So canonical output:** sắp khóa, chuẩn hóa số/chuỗi/encoding rồi đối chiếu chênh lệch tại từng khóa, không chỉ so tổng toàn bảng.

Ghi lại **nguyên nhân gốc**, tập bản ghi ảnh hưởng, phiên bản rule và phương án sửa; tránh “điều chỉnh tay” số cuối để che lỗi parse hoặc replay. Trạng thái pipeline báo thành công không đủ chứng minh số liệu đúng.

## 19. Bài tập vận dụng

**Bài 1 — Phân biệt các quy tắc rounding.** Cho ba giá trị `0.005`, `0.005` và `0.015`. Tính tổng khi dùng `HALF_UP` đến hai chữ số trên **từng giá trị trước khi cộng** và khi **cộng chính xác trước rồi mới làm tròn**. Giải thích vì sao hai kết quả không thể được thay thế cho nhau nếu hợp đồng đã chốt.

**Bài 2 — Ngày Việt Nam và UTC.** Với các timestamp `2026-11-28T16:59:59Z`, `2026-11-28T17:00:00Z` và `2026-11-28T17:05:00Z`, hãy xác định ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`. Thiết kế phép thử ranh giới ngày và giải thích lỗi nếu một worker dùng timezone mặc định của máy.

**Bài 3 — Java 17 và kiểm chứng.** Mở rộng `StableNumbersAndTimeExample` để tạo một bộ test 1.000 giao dịch hợp lệ, chia thành 1, 2, 5 và 20 partition khác nhau. Đối chiếu theo `Key`, `Stats.sum`, `Stats.count` và `average()`, đồng thời xác nhận canonical output giống nhau.

**Bài 4 — Dedupe và retry.** Một `paymentId` xuất hiện ở hai partition; một worker gửi partial thành công rồi retry sau lỗi checkpoint. Hãy chỉ ra hai nguy cơ double-count khác nhau, đề xuất khóa event và partial ID, và xác định metric nào phát hiện chênh lệch.

**Bài 5 — Bản ghi sửa và cửa sổ thời gian.** Thanh toán 120 USD tại 23:55 ngày 28/11 giờ Việt Nam được sửa còn 100 USD sau khi báo cáo đã phát. Hãy thiết kế retraction, cập nhật count/sum và version sink. Nếu event bị sửa sang ngày 29/11, cần điều chỉnh những nhóm nào?

**Bài 6 — Truy vết khác biệt giữa batch và streaming.** Batch cuối ngày báo cáo 220.70 USD, stream tạm báo cáo 150.60 USD. Hãy lập kế hoạch đối soát nguồn, watermark, late events, duplicate, filter và trạng thái sink. Không kết luận lỗi chỉ từ chênh lệch tổng, vì stream có thể chưa hoàn tất phạm vi thời gian.

**Bài 7 — Thiết kế chuẩn đầu ra.** Định nghĩa schema một dòng `businessDay|customerId|currency|sum|count|avg`, thứ tự khóa, scale, encoding, newline và metadata rule version. Viết test tạo cùng kết quả từ hai `HashMap` có thứ tự chèn khác nhau nhưng xuất cùng canonical bytes.

### Ghi nhớ

**Đối soát được kết quả bắt đầu từ quy tắc tính toán ổn định, không phải từ thao tác so hai tổng cuối.** Cố định kiểu số, đơn vị, precision/scale, thời điểm làm tròn, timezone, khóa nhóm, phạm vi và phiên bản dữ liệu; dùng trạng thái `(sum,count)` đủ thông tin để merge. Kiểm tra cả bản ghi đóng góp, số lượng, nhóm, bản ghi lỗi và trạng thái replay để cùng đầu vào hợp lệ cho cùng kết quả trong batch, streaming và xử lý phân tán.
