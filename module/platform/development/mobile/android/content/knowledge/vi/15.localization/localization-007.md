# Phân biệt dữ liệu lưu chuẩn với cách hiển thị theo ngôn ngữ

Một ứng dụng ghi chú Android có thể được dùng bằng **tiếng Việt** hôm nay và **tiếng Anh** vào ngày mai. Sau khi đổi ngôn ngữ, nhãn nút “Lưu ghi chú” có thể thành “Save note”, thời gian tạo ghi chú có thể đổi cách ghi ngày/tháng, và số tiền kèm ghi chú có thể đổi dấu phân cách. Nhưng **ID ghi chú, nội dung người dùng đã nhập, thời điểm tạo, số tiền thực tế và trạng thái đồng bộ không được tự ý thay đổi**.

Đó là khác biệt giữa:

- **Dữ liệu lưu chuẩn (canonical data):** giá trị có ngữ nghĩa ổn định để ghi vào Room, truyền qua API, so sánh, sắp xếp và đồng bộ qua WorkManager.
- **Cách hiển thị theo ngôn ngữ/vùng (localized presentation):** văn bản và định dạng thân thiện với người dùng, được tạo khi ứng dụng hiển thị dữ liệu theo `Locale`, múi giờ và quy tắc giao diện phù hợp.

Bài thuộc chương **Bản địa hóa** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức trạng thái bằng **ViewModel/Flow**, lưu dữ liệu bằng **Room**, xử lý công việc nền bằng **WorkManager**, kiểm thử trên thiết bị và phát hành qua Google Play. Trọng tâm của bài là **đừng nhầm dữ liệu nghiệp vụ với chuỗi đã được định dạng cho màn hình**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại dữ liệu nào cần lưu **ổn định**, dữ liệu nào chỉ nên tạo khi **hiển thị**.
2. Lưu thời điểm dưới dạng `Instant`/epoch milliseconds và định dạng với **Locale + ZoneId** khi xuất hiện trên UI.
3. Phân biệt **thời điểm xảy ra sự kiện** với **ngày lịch không kèm múi giờ** như hạn hoàn thành ghi chú.
4. Lưu số lượng, số tiền và mã tiền tệ đúng kiểu; dùng `NumberFormat` hoặc `DateTimeFormatter` để định dạng mà không phá dữ liệu gốc.
5. Ánh xạ mã trạng thái đồng bộ sang chuỗi tài nguyên từ `strings.xml` thay vì lưu trực tiếp “Đang đồng bộ” trong Room.
6. Giữ nguyên tiêu đề/nội dung **do người dùng nhập**, không tự dịch dữ liệu người dùng khi đổi giao diện.
7. Thiết kế luồng **Room → Repository/ViewModel → Compose** để giao diện cập nhật khi Locale thay đổi.
8. Kiểm thử hai ngôn ngữ và hai múi giờ, phát hiện lỗi parse, lưu, đồng bộ và sắp xếp.

## 2. Bắt đầu từ một lỗi điển hình

Giả sử lập trình viên lưu ngày tạo ghi chú bằng chuỗi đã định dạng:

```kotlin
val createdAtForDisplay = "15/12/2026 19:00"

// Sai thiết kế nếu Room dùng chuỗi giao diện này
// làm dữ liệu thời điểm chuẩn cho mọi người dùng.
```

Chuỗi trên có nhiều thông tin **không xác định rõ**:

- `15/12/2026` được hiểu theo ngày/tháng/năm, nhưng một quốc gia khác có thể dùng tháng/ngày/năm.
- `19:00` thuộc múi giờ nào? Có phải giờ Hà Nội, UTC hay giờ máy chủ?
- Nếu người dùng đổi cài đặt sang tiếng Anh hoặc du lịch đến múi giờ khác, chuỗi đó cần được diễn giải như thế nào?
- Nếu API cần so sánh thời điểm của hai ghi chú ở hai nơi, làm sao chắc chắn thứ tự là đúng?

Một thiết kế bền vững nên lưu **thời điểm chuẩn**:

```kotlin
// Ví dụ: một Instant xác định duy nhất trên dòng thời gian.
val createdAt = Instant.parse("2026-12-15T12:00:00Z")
val createdAtEpochMillis = createdAt.toEpochMilli()
```

Khi hiển thị, ứng dụng mới chuyển `createdAtEpochMillis` thành ngày/giờ phù hợp với vùng và múi giờ người dùng. Cùng thời điểm đó ở **Asia/Ho_Chi_Minh** là **19:00 ngày 15/12/2026**; ở **America/Los_Angeles** là **04:00 ngày 15/12/2026**, do chênh lệch múi giờ trong tháng 12. **Giá trị chuẩn không đổi**.

### Ba lớp trách nhiệm

```mermaid
flowchart LR
    A["Room / API: dữ liệu chuẩn"] --> B["Repository / ViewModel"]
    B --> C["Định dạng theo Locale + ZoneId"]
    C --> D["Jetpack Compose: chuỗi hiển thị"]
    E["Thay ngôn ngữ hoặc múi giờ"] --> C
    F["Người dùng nhập"] --> G["Phân tích/kiểm tra đầu vào"]
    G --> A
```

Chiều **đọc** thường là dữ liệu chuẩn → định dạng → UI. Chiều **ghi** là đầu vào người dùng → phân tích/kiểm tra → dữ liệu chuẩn. Không lấy chuỗi đã định dạng từ UI rồi dùng luôn làm dữ liệu chuẩn nếu chưa parse và chuẩn hóa có chủ đích.

## 3. Bảng phân loại dữ liệu thường có trong ứng dụng ghi chú

| Giá trị | Nơi lưu chuẩn đề xuất | Hiển thị theo ngôn ngữ |
| --- | --- | --- |
| ID ghi chú | `Long`, UUID hoặc ID opaque do hệ thống tạo | Thường không dịch, không chèn dấu nhóm số |
| Tiêu đề người dùng nhập | `String` nguyên nội dung người dùng | Giữ nguyên; chỉ điều chỉnh bố cục/font nếu cần |
| Nội dung ghi chú | `String` của người dùng | Giữ nguyên, không tự dịch khi đổi app locale |
| Thời điểm tạo/cập nhật | `Instant` hoặc epoch milliseconds/ISO timestamp có offset rõ | Định dạng ngày/giờ theo Locale + múi giờ |
| Ngày hạn hoàn thành, không có giờ | `LocalDate` hoặc ISO `yyyy-MM-dd` | Định dạng ngày lịch theo Locale |
| Số lượng | `Int`, `Long` hoặc `BigDecimal` tùy nghiệp vụ | Dấu ngăn cách và chữ số theo Locale |
| Số tiền | Số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` chính xác + mã tiền tệ | Ký hiệu tiền, dấu phân cách, thứ tự đơn vị theo Locale |
| Trạng thái đồng bộ | Mã như `PENDING`, `SYNCED`, `FAILED` | Nhãn “Chờ đồng bộ”, “Đã đồng bộ”, “Lỗi” từ resources |
| Cài đặt ngôn ngữ ứng dụng | Tag ngôn ngữ BCP 47 nếu cần lưu tùy chọn | Đưa vào cấu hình locale thích hợp |
| Số lần retry của WorkManager | `Int` | Có thể hiển thị “3 lần”, “3 attempts” |
| Mã API, khóa idempotency | Chuỗi định danh ổn định | Không dịch, không dùng quy tắc viết hoa theo ngôn ngữ |
| Tên trường của giao thức JSON | Tên do hợp đồng API quy định | Không dịch tên field theo thiết bị |

**Câu hỏi quyết định:** Nếu hai người ở hai vùng sử dụng cùng một tài khoản, hệ thống có cần hiểu đây là **cùng một sự kiện/bản ghi** không? Nếu có, giá trị nền tảng phải ổn định, không phụ thuộc cách giao diện đang diễn đạt nó.

## 4. `Locale` là gì, và khác múi giờ như thế nào?

`Locale` mô tả sở thích hoặc quy ước ngôn ngữ/vùng, ví dụ:

```kotlin
val viVN = Locale.forLanguageTag("vi-VN")
val enUS = Locale.forLanguageTag("en-US")
val enGB = Locale.forLanguageTag("en-GB")
```

Nó tác động đến:

- Ngôn ngữ nhãn, nếu ứng dụng có tài nguyên dịch tương ứng.
- Quy ước định dạng ngày/tháng/năm.
- Dấu thập phân và dấu phân nhóm số.
- Cách hiển thị tên tháng, thứ, ký hiệu tiền tệ, số nhiều.
- Cách so sánh/sắp xếp từ ngữ theo quy tắc từng ngôn ngữ.

**Múi giờ** là một khái niệm khác:

```kotlin
val hanoiZone = ZoneId.of("Asia/Ho_Chi_Minh")
val londonZone = ZoneId.of("Europe/London")
```

- `Locale("vi", "VN")` **không có nghĩa** thời gian phải luôn hiển thị theo múi giờ Việt Nam.
- Một người có UI tiếng Việt nhưng đang ở London vẫn có thể muốn xem giờ London.
- Hai người dùng cùng múi giờ vẫn có thể chọn ngôn ngữ giao diện khác nhau.
- Múi giờ chứa quy tắc chuyển đổi theo thời gian, gồm daylight saving tại một số nơi. Không tự trừ/cộng số giờ cố định cho mọi ngày.

### Đổi Locale không có nghĩa đổi dữ liệu Room

`Locale` nên tác động đến **lớp trình bày**. Ví dụ, một ghi chú được tạo tại một `Instant` cụ thể tiếp tục mang cùng timestamp trong Room dù màn hình đổi sang tiếng Anh.

Nếu ứng dụng cho phép đổi **ngôn ngữ riêng của ứng dụng**, cần kết nối tới cơ chế per-app language của Android/AndroidX phù hợp. Không tạo một biến toàn cục giả `currentLanguage` rồi hy vọng mọi `stringResource` và `DateTimeFormatter` tự đổi đồng bộ nếu configuration của UI thực tế chưa thay đổi.

## 5. Mô hình dữ liệu Room chỉ lưu giá trị chuẩn

Đây là một mô hình minh họa cho ứng dụng ghi chú có hạn hoàn thành, số tiền tùy chọn và trạng thái đồng bộ.

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,

    // Thời điểm tuyệt đối: không lưu chuỗi đã format theo UI.
    val createdAtEpochMillis: Long,

    // Ngày lịch, không kèm giờ và múi giờ.
    // ISO-8601, ví dụ "2027-01-03".
    val dueLocalDateIso: String?,

    // Ví dụ: 1299 + "USD" có nghĩa 12.99 USD
    // nếu hợp đồng dữ liệu quy định đơn vị nhỏ nhất.
    val amountMinorUnits: Long?,
    val currencyCode: String?,

    // Mã nghiệp vụ ổn định, không lưu "Đang đồng bộ".
    val syncStatusCode: String
)
```

### Vì sao có hai kiểu thời gian khác nhau?

`createdAtEpochMillis` trả lời câu hỏi **“Ghi chú được tạo vào thời điểm nào?”**. Nó là một vị trí trên trục thời gian.

`dueLocalDateIso` trả lời câu hỏi **“Ghi chú có hạn vào ngày lịch nào?”**. Nếu người dùng chọn hạn là ngày 03/01/2027 mà không chọn giờ, việc đổi múi giờ **không nên tự đẩy hạn sang ngày 02/01**.

Đây là khác biệt cốt lõi:

| Loại | Ví dụ | Thứ cần giữ ổn định |
| --- | --- | --- |
| Thời điểm tuyệt đối | `2026-12-15T12:00:00Z` | Chính thời điểm đó ở mọi nơi |
| Ngày lịch, không giờ | `2027-01-03` | Ngày 03/01/2027 mà người dùng đã chọn |
| Lịch nhắc “9 giờ sáng mỗi ngày” | Giờ địa phương + múi giờ + quy tắc lặp | Ý định lịch theo quy tắc đã định, không phải một timestamp cố định |

Nếu là **nhắc việc một lần vào một giờ cụ thể**, cần xác định rõ giờ đó thuộc múi giờ nào rồi chuyển thành `Instant` cho lần nhắc tương ứng. Nếu là **9:00 sáng hằng ngày**, bạn thường phải lưu thêm `LocalTime`, `ZoneId` và quy tắc lặp; một epoch timestamp duy nhất không diễn đạt toàn bộ ý định.

### Vì sao không lưu mã tiền tệ đã dịch?

`USD`, `VND` hoặc `JPY` là mã chuẩn; tên/ký hiệu tiền tệ hiển thị có thể thay đổi theo Locale. Lưu `currencyCode` tách khỏi `amountMinorUnits` để biết **đây là đồng tiền nào**. Đổi Locale chỉ đổi cách viết số tiền, **không chuyển đổi VND thành USD**. Chuyển đổi ngoại tệ là nghiệp vụ riêng cần tỷ giá, thời điểm và quy tắc làm tròn.

### Ràng buộc dữ liệu

Model trên là **ví dụ học tập**, chưa bao gồm kiểm tra tính hợp lệ toàn diện. Trong ứng dụng thực:

- `currencyCode` phải hợp lệ nếu có `amountMinorUnits`.
- `dueLocalDateIso` phải parse được thành `LocalDate` theo ISO.
- `syncStatusCode` nên được quản lý bằng enum hoặc kiểu trạng thái rõ ràng trong domain, tránh lỗi đánh máy.
- Các field ID và trạng thái phải khớp hợp đồng API và migration schema của Room.
- Giá trị số tiền lớn cần tính đến giới hạn kiểu `Long` và quy tắc tiền tệ cụ thể.

## 6. Định dạng thời điểm bằng `DateTimeFormatter`

Trong Kotlin trên Android, `java.time` cung cấp `Instant`, `ZoneId`, `LocalDate` và `DateTimeFormatter`. Cần kiểm tra hỗ trợ thư viện theo `minSdk` của dự án; khi hỗ trợ Android cũ, có thể cấu hình **core library desugaring** để sử dụng những API `java.time` phù hợp.

### Hàm định dạng riêng khỏi Room và ViewModel

```kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun formatCreatedAt(
    epochMillis: Long,
    locale: Locale,
    zoneId: ZoneId
): String {
    val instant = Instant.ofEpochMilli(epochMillis)

    return DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zoneId)
        .format(instant)
}
```

Ví dụ gọi:

```kotlin
val createdAt = Instant
    .parse("2026-12-15T12:00:00Z")
    .toEpochMilli()

val vietnameseInHanoi = formatCreatedAt(
    createdAt,
    locale = Locale.forLanguageTag("vi-VN"),
    zoneId = ZoneId.of("Asia/Ho_Chi_Minh")
)

val englishInLosAngeles = formatCreatedAt(
    createdAt,
    locale = Locale.forLanguageTag("en-US"),
    zoneId = ZoneId.of("America/Los_Angeles")
)
```

Hai chuỗi **khác về quy tắc hiển thị và giờ địa phương**, nhưng biến `createdAt` vẫn chứa cùng một số mili giây.

**Không tự cố định mẫu** như `"dd/MM/yyyy HH:mm"` cho mọi Locale nếu mục tiêu là định dạng tự nhiên. `ofLocalizedDateTime(FormatStyle.MEDIUM)` dùng quy tắc được cung cấp bởi môi trường Java/Android và dữ liệu locale của nền tảng; dấu phân cách, chữ viết tháng, định dạng 12/24 giờ và kết quả chi tiết có thể khác giữa phiên bản hệ thống.

### Không dùng cách hiển thị làm khóa sắp xếp

Sai:

```kotlin
val sorted = formattedDateStrings.sorted()
```

Hai chuỗi ngày đã định dạng có thể không sắp xếp đúng theo thứ tự thời gian, nhất là khi dùng cách hiển thị `dd/MM/yyyy` hoặc tên tháng.

Đúng:

```kotlin
val sortedNotes = notes.sortedBy { it.createdAtEpochMillis }
```

Sau khi đã sắp xếp bằng dữ liệu chuẩn, **mới định dạng** thời gian để hiển thị.

## 7. Ngày chỉ có lịch phải dùng `LocalDate`

Một lỗi bản địa hóa phổ biến là lưu hạn ghi chú `2027-01-03` dưới dạng “2027-01-03 00:00 ở UTC”, rồi hiển thị trong múi giờ người dùng. Ở một số múi giờ phía tây UTC, thời điểm đó có thể rơi vào **ngày 02/01**, dù người dùng chỉ chọn “ngày 03/01”.

Giải pháp khi dữ liệu **thực sự chỉ là ngày lịch**:

```kotlin
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun formatDueDate(
    isoDate: String,
    locale: Locale
): String {
    val date = LocalDate.parse(isoDate)

    return DateTimeFormatter
        .ofLocalizedDate(FormatStyle.MEDIUM)
        .withLocale(locale)
        .format(date)
}
```

Với cùng `isoDate = "2027-01-03"`, app có thể hiển thị theo quy tắc tiếng Việt hoặc tiếng Anh mà **không chuyển sang ngày khác** chỉ vì đổi `ZoneId`.

### Hạn nhập trên UI: parse và lưu ra sao?

Nếu dùng **DatePicker**, nên chuyển lựa chọn sang `LocalDate` theo hợp đồng của component và rồi lưu ISO date bằng `date.toString()`. Không tự diễn giải một timestamp của DatePicker thành ngày địa phương mà không xem **ngữ nghĩa API**: một số picker dùng mili giây tính theo UTC để đại diện một ngày lịch, điều này khác `Instant` của sự kiện thực sự.

Nếu cho nhập ngày bằng text, phải parse theo định dạng được người dùng nhìn thấy và validate. Không dùng `LocalDate.parse(userText)` trực tiếp cho chuỗi `"03/01/2027"` trừ khi bạn đã cung cấp formatter tương ứng. Với đầu vào tự do, tránh chấp nhận mơ hồ `"01/02/2027"` mà không có thông báo rõ quy ước ngày/tháng.

### Khi nào phải lưu thêm múi giờ?

Nếu ghi chú có lịch nhắc lúc **09:00 tại Hà Nội** kể cả khi người dùng du lịch, lưu `ZoneId.of("Asia/Ho_Chi_Minh")` hoặc khóa múi giờ có ý nghĩa tương đương. Nếu nghiệp vụ nói “09:00 theo múi giờ hiện tại của người dùng”, cần làm rõ chính sách khi người dùng di chuyển. Đừng vô tình thay đổi lịch nhắc chỉ vì đổi **ngôn ngữ hiển thị**.

## 8. Số thập phân và dấu phân cách theo Locale

Giả sử ghi chú có số lượng `1234567.5`. Ở các locale khác nhau, dấu **phân nhóm** và dấu **thập phân** có thể khác. Không lưu lại chuỗi được format như một giá trị số để dùng cho tính toán.

```kotlin
import java.text.NumberFormat
import java.util.Locale

fun formatQuantity(
    quantity: Double,
    locale: Locale
): String {
    val formatter = NumberFormat.getNumberInstance(locale).apply {
        maximumFractionDigits = 2
    }
    return formatter.format(quantity)
}
```

Đoạn trên dùng `Double` để minh họa một **số đo/số lượng thông thường**. Với giá trị yêu cầu chính xác thập phân như tiền hoặc phép đo theo quy tắc làm tròn chặt chẽ, nên dùng `BigDecimal` hoặc kiểu miền dữ liệu phù hợp thay vì phụ thuộc sai số nhị phân của `Double`.

**Không giả định** mọi locale dùng cùng chữ số, dấu phẩy, dấu chấm hoặc dấu cách. Hãy để `NumberFormat` xử lý cách trình bày và kiểm thử trên thiết bị.

### Một ID số không phải đại lượng để định dạng

Nếu ID ghi chú là `1234567`, không hiển thị nó bằng hàm `formatQuantity` trong URL hoặc API, vì có thể chèn dấu phân nhóm và biến thành chuỗi khác. **ID là định danh**, không phải số lượng. Khi cần chuyển ID sang chuỗi kỹ thuật, dùng biểu diễn chuẩn theo hợp đồng dữ liệu, không dùng formatter locale.

## 9. Tiền tệ: lưu chính xác, hiển thị đúng đồng tiền

Một trường nhập “chi phí dự kiến” trong ghi chú minh họa vấn đề:

- Giá trị gốc: **1.299 đơn vị nhỏ nhất** của `USD`.
- Quy tắc USD thông thường: 100 đơn vị nhỏ nhất = 1 USD.
- Số tiền có nghĩa là **12,99 USD**; cách hiển thị phụ thuộc Locale.
- Nếu đổi giao diện từ tiếng Anh sang tiếng Việt, **số tiền và loại tiền không đổi**.

Một cách biểu diễn là `amountMinorUnits: Long` + `currencyCode: String`.

### Hàm định dạng

```kotlin
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

fun formatMoney(
    minorUnits: Long,
    currencyCode: String,
    locale: Locale
): String {
    val currency = Currency.getInstance(currencyCode)
    val digits = currency.defaultFractionDigits

    require(digits >= 0) {
        "Currency không có số chữ số thập phân chuẩn"
    }

    val amount = BigDecimal.valueOf(minorUnits, digits)

    return NumberFormat.getCurrencyInstance(locale).apply {
        this.currency = currency
        minimumFractionDigits = digits
        maximumFractionDigits = digits
    }.format(amount)
}
```

Ví dụ:

```kotlin
val amount = formatMoney(
    minorUnits = 1299,
    currencyCode = "USD",
    locale = Locale.forLanguageTag("vi-VN")
)
```

**Các giới hạn nghiệp vụ cần hiểu:**

- `Currency.getInstance` có thể ném ngoại lệ với mã không hợp lệ; dữ liệu nhận từ API cần được validate ở ranh giới dữ liệu.
- Một số đơn vị tiền có **0 chữ số thập phân** theo metadata mặc định; không mặc định mọi loại tiền đều chia cho 100.
- Tiền tệ có quy tắc đặc biệt, tiền mã hóa, giá trị kế toán hay dữ liệu ngoài chuẩn có thể cần mô hình miền riêng.
- `defaultFractionDigits` chỉ là giá trị metadata thông dụng, không thay thế quy tắc làm tròn và precision của hệ thống thanh toán.
- Đổi `locale` không thực hiện quy đổi tiền tệ; biểu thức “số tiền từ VND thành USD” đòi hỏi **tỷ giá và nghiệp vụ riêng**.

### Đầu vào tiền tệ là một chiều dữ liệu khác

Khi người dùng nhập `"1.234,50"` theo một locale, ứng dụng không nên lưu nguyên chuỗi đó trong cột số tiền chuẩn. Phải:

1. Biết locale của trường nhập và đơn vị tiền áp dụng.
2. Phân tích chuỗi theo quy ước locale **có kiểm tra toàn bộ đầu vào**, không chỉ lấy phần prefix parse được.
3. Đảm bảo precision/scale hợp lệ và áp dụng quy tắc làm tròn đã định.
4. Lưu số chuẩn và mã tiền tệ; khi hiển thị, định dạng lại từ dữ liệu chuẩn.

`NumberFormat.parse` có thể khá **linh hoạt/lenient**; không phải trình xác minh biểu mẫu hoàn chỉnh. Với tiền và dữ liệu nhạy cảm nghiệp vụ, cần kiểm tra dấu phân cách, ký tự lạ, số âm, quá giới hạn, số chữ số thập phân và thông báo lỗi rõ ràng.

## 10. Chuỗi giao diện thuộc `strings.xml`, không thuộc database

Nhãn nút, thông báo lỗi và mô tả trạng thái cần được dịch qua Android resources.

### Tài nguyên mặc định

Ví dụ dự án chọn tiếng Anh làm ngôn ngữ mặc định dự phòng tại `res/values/strings.xml`:

```xml
<resources>
    <string name="app_name">Notes</string>
    <string name="save_note">Save note</string>
    <string name="created_at">Created: %1$s</string>
    <string name="status_pending">Waiting to sync</string>
    <string name="status_synced">Synced</string>
    <string name="status_failed">Sync failed</string>
    <plurals name="note_count">
        <item quantity="one">%d note</item>
        <item quantity="other">%d notes</item>
    </plurals>
</resources>
```

### Tài nguyên tiếng Việt

`res/values-vi/strings.xml`:

```xml
<resources>
    <string name="app_name">Ghi chú</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="created_at">Đã tạo: %1$s</string>
    <string name="status_pending">Chờ đồng bộ</string>
    <string name="status_synced">Đã đồng bộ</string>
    <string name="status_failed">Đồng bộ thất bại</string>
    <plurals name="note_count">
        <item quantity="other">%d ghi chú</item>
    </plurals>
</resources>
```

Android chọn nguồn tài nguyên phù hợp với cấu hình locale. Nếu ứng dụng không có bản dịch cho ngôn ngữ người dùng chọn, hệ thống có cơ chế fallback sang tài nguyên tương thích hoặc mặc định. **Tệp `values/strings.xml` phải chứa các key dự phòng đầy đủ**; nếu thiếu key có thể làm lỗi build hoặc runtime tùy trường hợp.

### Dùng resources trong Compose

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource

@Composable
fun NotesToolbar(
    count: Int,
    onSave: () -> Unit
) {
    Text(
        text = pluralStringResource(
            R.plurals.note_count,
            count,
            count
        )
    )

    Button(onClick = onSave) {
        Text(stringResource(R.string.save_note))
    }
}
```

`R` phải trỏ đến lớp resources của module Android đang chứa các file `strings.xml`. Với `pluralStringResource`, tham số `count` đầu tiên chọn quy tắc số nhiều, tham số tiếp theo điền vào `%d`. Một số ngôn ngữ có các dạng số nhiều khác tiếng Anh, vì vậy không tự viết quy tắc `if (count == 1) ... else ...` cho mọi locale.

### Tại sao không lưu `stringResource(...)` trong ViewModel?

`stringResource` là API `@Composable` phụ thuộc cấu hình UI. ViewModel nên phát **mã/trạng thái có ngữ nghĩa**; Compose đọc mã đó rồi chọn resource hiện tại. Điều này giúp đổi ngôn ngữ mà không cần sửa lại giá trị trong Room hoặc tái tạo dữ liệu nghiệp vụ.

## 11. Mã trạng thái đồng bộ phải giữ ổn định

Giả sử một Worker đồng bộ ghi chú với máy chủ. Thiết kế sai là lưu:

```kotlin
note.syncStatusCode = "Đang đồng bộ"
```

Một công việc nền hoặc API khác có thể kiểm tra `"SYNCING"`, trong khi người dùng đã đổi locale thành tiếng Anh. Mã trạng thái bị trộn giữa **dữ liệu nghiệp vụ** và **ngôn ngữ hiển thị**.

### Ánh xạ mã → nhãn

Trong domain có thể dùng kiểu mạnh:

```kotlin
enum class SyncStatus {
    PENDING,
    SYNCED,
    FAILED
}

fun parseSyncStatus(code: String): SyncStatus =
    SyncStatus.entries.firstOrNull {
        it.name == code
    } ?: SyncStatus.FAILED
```

**Lưu ý:** Giá trị dự phòng `FAILED` ở đây chỉ minh họa API; ứng dụng thực tế có thể cần `UNKNOWN` để không đánh đồng trạng thái lạ với một lần đồng bộ thất bại. Việc lưu/đọc enum cần quy tắc schema và migration rõ ràng.

Trong Compose:

```kotlin
@Composable
fun SyncStatusLabel(code: String) {
    val label = when (parseSyncStatus(code)) {
        SyncStatus.PENDING ->
            stringResource(R.string.status_pending)
        SyncStatus.SYNCED ->
            stringResource(R.string.status_synced)
        SyncStatus.FAILED ->
            stringResource(R.string.status_failed)
    }

    Text(label)
}
```

Cùng mã `PENDING` được hiển thị thành `“Chờ đồng bộ”` ở tiếng Việt hoặc `“Waiting to sync”` ở tiếng Anh. `WorkManager` và Room không cần biết giao diện đang dùng ngôn ngữ nào để vận hành logic đồng bộ.

### Lưu ý khi truyền API

Nếu server định nghĩa các mã `pending`, `synced`, `failed` chữ thường, tầng dữ liệu phải map đúng với hợp đồng server. Không tự ý dùng `enum.name` để thay mã server mà không có mapping hoặc quy tắc tương thích. **Định dạng/viết hoa mã kỹ thuật là quy ước giao thức**, không phụ thuộc Locale.

## 12. Không tự dịch tiêu đề và nội dung người dùng

Đây là một sự phân biệt quan trọng trong ứng dụng ghi chú.

Người dùng nhập:

```text
Tiêu đề: Họp với khách hàng Nhật
Nội dung: Send draft by Friday. 注意して確認する。
```

Khi đổi ngôn ngữ giao diện từ tiếng Việt sang tiếng Anh:

- Nhãn “Tiêu đề” có thể thành “Title”.
- Nút “Lưu ghi chú” có thể thành “Save note”.
- Thời gian cập nhật có thể đổi cách hiển thị.
- **Tiêu đề và nội dung ghi chú vẫn phải giữ nguyên** theo dữ liệu người dùng đã nhập.

Nếu sản phẩm muốn hỗ trợ **dịch nội dung ghi chú**, đó phải là một tính năng riêng với sự lựa chọn phù hợp của người dùng, thể hiện rõ đâu là bản gốc/đâu là bản dịch. Không dịch âm thầm rồi ghi đè văn bản gốc chỉ vì người dùng đổi locale.

### Chuỗi người dùng khác resource string

| Loại text | Cách xử lý |
| --- | --- |
| “Tạo ghi chú” là nhãn của ứng dụng | Resource `R.string.create_note` theo locale |
| “Mua sữa” do người dùng nhập | Lưu và hiển thị nguyên văn (trừ chỉnh sửa do người dùng yêu cầu) |
| Nội dung ghi chú trộn nhiều ngôn ngữ | Giữ nguyên Unicode; kiểm tra font và layout |
| Tin nhắn lỗi hệ thống cho người dùng | Map mã lỗi sang tài nguyên bản địa hóa |
| Tên tác giả từ API | Giữ theo dữ liệu; không tự dịch nếu không có chính sách riêng |
| Tên file xuất dữ liệu | Dùng tên ổn định/an toàn theo quy ước xuất; UI nhãn có thể dịch |

### Unicode và mã hóa

Dữ liệu văn bản của ghi chú nên được lưu và trao đổi bằng các định dạng Unicode phù hợp như UTF-8 ở API/JSON. Không ép người dùng đổi sang ASCII hoặc loại bỏ dấu tiếng Việt để “chuẩn hóa”.

Unicode có thể biểu diễn một số ký tự có dấu bằng nhiều chuỗi code point khác nhau. Chuẩn hóa `NFC` có thể hữu ích trong một số quy trình tìm kiếm, nhưng **không tùy tiện biến đổi nội dung gốc** nếu ứng dụng phải bảo toàn văn bản do người dùng nhập. Nếu tạo khóa tìm kiếm chuẩn hóa, lưu hoặc tính nó **tách biệt** khỏi nội dung gốc và có chính sách kiểm thử riêng.

## 13. Không dùng quy tắc chữ hoa/chữ thường phụ thuộc locale cho mã kỹ thuật

Một lỗi tinh vi là dùng locale của thiết bị để tạo khóa đồng bộ hoặc chuẩn hóa mã API:

```kotlin
// Tránh dùng Locale hiển thị làm quy tắc cho mã kỹ thuật.
val key = input.lowercase(Locale.getDefault())
```

Với một số ngôn ngữ, phép biến đổi chữ hoa/thường có quy tắc đặc biệt. Chẳng hạn các ký tự liên quan chữ `I` trong tiếng Thổ Nhĩ Kỳ có thể không cho kết quả giống tiếng Anh. Nếu key phải ổn định giữa các thiết bị, điều đó có thể làm phân mảnh dữ liệu.

Với một **giao thức kỹ thuật quy định chữ ASCII không phân biệt hoa/thường**, có thể dùng một quy tắc cố định, ví dụ:

```kotlin
val normalizedTechnicalKey =
    input.lowercase(Locale.ROOT)
```

Nhưng `Locale.ROOT` không phải giải pháp tổng quát cho mọi bài toán Unicode/collation. Với **mã định danh opaque** như token hoặc UUID, tốt nhất **không tự biến đổi** trừ khi hợp đồng dữ liệu yêu cầu.

### Sắp xếp danh sách hiển thị

Nếu muốn sắp xếp **tiêu đề do người dùng nhập** theo quy tắc ngôn ngữ:

```kotlin
import java.text.Collator
import java.util.Locale

fun sortedTitles(
    titles: List<String>,
    locale: Locale
): List<String> {
    val collator = Collator.getInstance(locale)
    return titles.sortedWith { a, b ->
        collator.compare(a, b)
    }
}
```

`Collator` cho phép so sánh theo quy tắc locale khi hiển thị. Không dùng kết quả so sánh đó để tạo ID hoặc khóa dữ liệu bền vững.

**Lưu ý với Room:** `ORDER BY title` trong SQLite không mặc nhiên có thứ tự giống `Collator` của Android cho mọi ngôn ngữ. Với danh sách lớn và phân trang, cần thiết kế chiến lược sắp xếp ở đúng tầng (collation/index phù hợp hoặc backend hỗ trợ) để tránh sắp xếp lại mỗi trang rồi gây sai thứ tự tổng thể. Không tự lấy một trang nhỏ từ Room rồi sort bằng `Collator` và kết luận toàn bộ cơ sở dữ liệu đã được sắp xếp đúng.

## 14. ViewModel giữ dữ liệu chuẩn, Compose chịu trách nhiệm trình bày

Một kiến trúc điển hình:

```mermaid
flowchart TD
    A["Room: NoteEntity chuẩn"] --> B["Repository"]
    B --> C["Flow<NoteEntity>"]
    C --> D["ViewModel / StateFlow"]
    D --> E["Compose UI"]
    F["Locale hiện tại"] --> E
    G["ZoneId hiện tại"] --> E
    H["Android string resources"] --> E
    E --> I["Ngày/giờ, tiền, trạng thái, nút đã bản địa hóa"]
    E --> J["Tiêu đề/body người dùng vẫn nguyên văn"]
```

Tầng ViewModel không cần lưu một chuỗi `formattedCreatedAt` được tạo duy nhất lúc app khởi động, bởi vì người dùng có thể đổi Locale hoặc múi giờ trong khi dữ liệu chuẩn không thay đổi.

### Composable chi tiết ghi chú

Đoạn ví dụ dưới đây sử dụng `NoteEntity` ở mục 5 và các hàm định dạng ở mục 6–9:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import java.time.ZoneId

@Composable
fun NoteDetails(note: NoteEntity) {
    // Locale của cấu hình UI; có thể khác Locale.getDefault()
    // trong một số thiết lập ngôn ngữ riêng cho ứng dụng.
    val locale = LocalConfiguration.current.locales[0]
    val zone = ZoneId.systemDefault()

    val createdText = formatCreatedAt(
        epochMillis = note.createdAtEpochMillis,
        locale = locale,
        zoneId = zone
    )

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = note.title,
            style = MaterialTheme.typography.titleLarge
        )
        Text(
            text = note.body,
            style = MaterialTheme.typography.bodyLarge
        )
        Text(
            text = stringResource(
                R.string.created_at,
                createdText
            ),
            style = MaterialTheme.typography.bodySmall
        )

        note.dueLocalDateIso?.let { dueIso ->
            Text(formatDueDate(dueIso, locale))
        }

        if (
            note.amountMinorUnits != null &&
            note.currencyCode != null
        ) {
            Text(
                formatMoney(
                    minorUnits = note.amountMinorUnits,
                    currencyCode = note.currencyCode,
                    locale = locale
                )
            )
        }

        SyncStatusLabel(note.syncStatusCode)
    }
}
```

Đây là một composable **minh họa**: mã gốc giả định resource `R` và các hàm được tổ chức/import đúng package trong dự án. Với dữ liệu có thể sai từ API, bạn cần validate trước khi gọi `formatMoney`, `formatDueDate` để không crash vì mã tiền tệ hoặc ISO date không hợp lệ.

**Điểm cốt lõi:** dữ liệu `note.title` và `note.body` đi thẳng từ model xuống UI; chỉ metadata cần trình bày mới qua định dạng theo Locale.

### Điều gì xảy ra khi người dùng đổi locale?

Khi cấu hình ngôn ngữ của ứng dụng/Android thực sự thay đổi, Compose có thể recomposition/recreation theo cơ chế lifecycle/configuration; `stringResource` và `LocalConfiguration.current` nhận cấu hình mới phù hợp. Những chuỗi định dạng tạo từ locale trong composable được tính lại khi phần UI đó recomposition.

Thay đổi **múi giờ hệ thống** là sự kiện riêng và không phải lúc nào cũng làm một composable bất kỳ tự recomposition ngay. Nếu ứng dụng hiển thị các mốc giờ đang chạy hoặc yêu cầu cập nhật tức thời khi người dùng đổi múi giờ, cần **theo dõi sự kiện/cấu hình phù hợp và cập nhật trạng thái** để định dạng lại. Không lưu vĩnh viễn chuỗi đã format chỉ để tránh tính toán lại.

### Khi nào ViewModel vẫn có thể format?

Không có lệnh cấm tuyệt đối format trong ViewModel. Một lớp trình bày riêng có thể nhận **Locale và ZoneId như tham số/tín hiệu trạng thái** và phát UI model đã format. Điều quan trọng là không để lớp lưu trữ hoặc domain coi các chuỗi đó là dữ liệu chuẩn, và phải **phát lại chuỗi khi locale/zone thay đổi**. Với bài học ban đầu, đặt formatter ở biên giao diện giúp trách nhiệm dễ thấy.

## 15. Đồng bộ API và WorkManager: chỉ gửi giá trị có hợp đồng ổn định

Khi app dùng Room và WorkManager để gửi ghi chú lên máy chủ, gói dữ liệu đồng bộ không nên chứa cách hiển thị theo locale của thiết bị.

Ví dụ payload JSON về mặt ý tưởng:

```json
{
  "id": "note-42",
  "title": "Mua sữa",
  "body": "Gọi trước 18 giờ",
  "createdAt": "2026-12-15T12:00:00Z",
  "dueLocalDate": "2027-01-03",
  "amountMinorUnits": 1299,
  "currencyCode": "USD",
  "syncStatusCode": "PENDING"
}
```

Đây là **ví dụ hợp đồng giả định**. Trong hệ thống thực, không nhất thiết gửi `syncStatusCode` của client nếu máy chủ quản lý trạng thái riêng; tên trường, kiểu timestamp và xử lý timezone phải khớp API cụ thể.

### Vì sao WorkManager không nên format ngôn ngữ?

Một `CoroutineWorker` có thể chạy khi:

- App không mở giao diện.
- Người dùng đã đổi ngôn ngữ hệ thống hoặc ngôn ngữ riêng của app.
- Thiết bị đang ở múi giờ khác.
- Công việc bị trì hoãn rồi thực thi lại.

Nếu worker tạo payload bằng chuỗi đã định dạng như `"15/12/2026 19:00"`, việc retry có thể gửi cùng sự kiện với **hai chuỗi khác nhau** khi locale/zone thay đổi. Điều này làm tăng nguy cơ parse sai, tạo trùng bản ghi hoặc so sánh không chính xác.

Nên:

1. Đọc dữ liệu chuẩn từ Room.
2. Serialize theo **hợp đồng API xác định** (ISO timestamp có offset/UTC hoặc epoch milliseconds theo thỏa thuận).
3. Gửi ID/mã trạng thái/đơn vị tiền giữ nguyên ý nghĩa.
4. Nếu có retry, dùng khóa idempotency ổn định và chiến lược đồng bộ riêng.
5. Chỉ format cho người dùng khi hiển thị kết quả đồng bộ.

**Không nhầm** “dùng ISO để truyền timestamp” với “người dùng phải nhìn thấy ISO trên màn hình”. Chuẩn trao đổi và định dạng trình bày là hai mục đích khác nhau.

## 16. Xử lý dữ liệu người dùng nhập từ UI bản địa hóa

Chiều đọc thường dễ hơn chiều ghi. Khi người dùng nhập theo quy tắc địa phương, ứng dụng phải **parse có kiểm tra** và đưa về kiểu chuẩn trước khi lưu.

### Ví dụ: nhập số thập phân

Người dùng tại một locale có thể gõ `"1.234,5"`, locale khác có thể gõ `"1,234.5"`. Đoạn mã sau minh họa cách parse có kiểm tra **đã tiêu thụ toàn bộ chuỗi**; chưa phải validator số tiền cuối cùng:

```kotlin
import java.math.BigDecimal
import java.text.DecimalFormat
import java.text.NumberFormat
import java.text.ParsePosition
import java.util.Locale

fun parseLocalizedDecimal(
    input: String,
    locale: Locale
): BigDecimal? {
    val trimmed = input.trim()
    if (trimmed.isEmpty()) return null

    val parser =
        NumberFormat.getNumberInstance(locale) as? DecimalFormat
            ?: return null

    parser.isParseBigDecimal = true
    val position = ParsePosition(0)
    val parsed = parser.parse(trimmed, position) as? BigDecimal

    return parsed?.takeIf {
        position.errorIndex < 0 &&
        position.index == trimmed.length
    }
}
```

Giải thích:

- Parser đọc theo quy tắc locale.
- `isParseBigDecimal = true` để ưu tiên biểu diễn thập phân chính xác.
- `ParsePosition` cho biết parser đã đi tới đâu; tránh chấp nhận chuỗi mà chỉ một phần đầu được hiểu.
- Giá trị trả về vẫn cần được kiểm tra **ngữ nghĩa nghiệp vụ**: không âm hay không, giới hạn lớn nhất, đơn vị, scale và precision.

**Cảnh báo:** `NumberFormat`/`DecimalFormat` có thể chấp nhận cách phân nhóm số tương đối linh hoạt. Việc parse hết chuỗi **không chứng minh toàn bộ cú pháp đã hợp lệ theo mọi quy định biểu mẫu**. Với tiền hoặc dữ liệu có ảnh hưởng quan trọng, nên thêm kiểm tra format, chuẩn hóa, quy tắc làm tròn và thông báo lỗi rõ ràng.

### Trường nhập “số tiền” khác “số lượng”

Với tiền, sau khi parse thành `BigDecimal`, phải chuyển thành đơn vị lưu đã quy định **mà không mất precision**. Không gọi `toDouble()` rồi nhân 100 và ép `Long` vì sai số và overflow có thể gây mất giá trị. Một hướng là `movePointRight(fractionDigits).longValueExact()` sau khi đã kiểm tra đồng tiền, scale và quy tắc làm tròn.

Nếu nghiệp vụ cho phép làm tròn, phải nêu rõ quy tắc, thay vì âm thầm cắt phần thập phân.

## 17. Kiểm thử: đổi ngôn ngữ nhưng dữ liệu không thay đổi

Một kịch bản kiểm thử cần so sánh **cùng một bản ghi** dưới nhiều cách trình bày.

### Dữ liệu chuẩn dùng chung

```kotlin
val canonicalCreatedAt = Instant
    .parse("2026-06-01T00:30:00Z")
    .toEpochMilli()

val canonicalDueDate = "2027-01-03"
val canonicalAmountMinor = 1299L
val canonicalCurrency = "USD"
val canonicalTitle = "Gặp khách hàng Nhật"
val canonicalStatus = "PENDING"
```

Kiểm tra:

| Thiết lập | Hiển thị ngày tạo | Hiển thị hạn | Giá tiền | Bản ghi trong Room |
| --- | --- | --- | --- | --- |
| `vi-VN` + `Asia/Ho_Chi_Minh` | Theo tiếng Việt, giờ Hà Nội | Ngày lịch theo tiếng Việt | USD theo quy ước trình bày tiếng Việt | Không đổi |
| `en-US` + `Asia/Ho_Chi_Minh` | Theo tiếng Anh, **cùng giờ Hà Nội** | Ngày lịch theo tiếng Anh | USD theo quy ước tiếng Anh Mỹ | Không đổi |
| `vi-VN` + `America/Los_Angeles` | Tiếng Việt, **giờ Los Angeles** | Vẫn là ngày lịch đã chọn | USD theo tiếng Việt | Không đổi |
| `en-US` + `America/Los_Angeles` | Tiếng Anh, giờ Los Angeles | Vẫn là ngày lịch đã chọn | USD theo tiếng Anh Mỹ | Không đổi |

Với thời điểm mẫu `2026-06-01T00:30:00Z`, ngày địa phương tại Hà Nội là **01/06/2026**, còn ở Los Angeles là **31/05/2026**. Đây **không phải lỗi mất dữ liệu**; đó là hai cách hiển thị một thời điểm. Ngược lại, `dueLocalDateIso = "2027-01-03"` vẫn là cùng ngày lịch ở cả hai múi giờ.

### Unit test cho ngữ nghĩa bất biến

```kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class LocalizationModelTest {

    @Test
    fun sameInstantHasDifferentCalendarDateByZone() {
        val instant = Instant.parse(
            "2026-06-01T00:30:00Z"
        )

        val hanoiDate = instant
            .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
            .toLocalDate()

        val laDate = instant
            .atZone(ZoneId.of("America/Los_Angeles"))
            .toLocalDate()

        assertEquals(LocalDate.of(2026, 6, 1), hanoiDate)
        assertEquals(LocalDate.of(2026, 5, 31), laDate)
        assertNotEquals(hanoiDate, laDate)
    }

    @Test
    fun changingLocaleDoesNotChangeStoredDueDate() {
        val storedIso = "2027-01-03"

        val viText = formatDueDate(
            storedIso,
            Locale.forLanguageTag("vi-VN")
        )
        val enText = formatDueDate(
            storedIso,
            Locale.forLanguageTag("en-US")
        )

        // Không phụ thuộc vào dấu phân cách cụ thể
        // do ICU/Android cung cấp ở phiên bản đang chạy.
        assertEquals(
            LocalDate.of(2027, 1, 3),
            LocalDate.parse(storedIso)
        )

        assert(viText.isNotBlank())
        assert(enText.isNotBlank())
        assertEquals("2027-01-03", storedIso)
    }
}
```

Kết quả định dạng tùy dữ liệu locale của runtime; không nên viết quá nhiều test so sánh **toàn bộ chuỗi** nếu không kiểm soát môi trường/phiên bản locale data. Hãy ưu tiên kiểm tra bất biến ngữ nghĩa và các trường hợp sản phẩm thật sự cần định dạng cụ thể; dùng screenshot/instrumentation test khi cần xác minh cách nhìn trên Android.

### Test bản ghi Room không bị sửa khi đổi locale

Một kiểm thử tích hợp có thể:

1. Tạo một `NoteEntity` với ID, title, timestamp, due date và status cố định.
2. Lưu Room rồi đọc lại và ghi nhận giá trị chuẩn.
3. Hiển thị màn hình bằng tiếng Việt.
4. Chuyển app language sang tiếng Anh qua cơ chế Android phù hợp.
5. Kiểm tra nhãn “Save note”, ngày/giờ định dạng tương ứng.
6. Đọc lại **chính bản ghi Room**; xác minh các field chuẩn vẫn bằng dữ liệu đầu.
7. Chạy hoặc mô phỏng đồng bộ WorkManager; đảm bảo payload không dùng chuỗi đã bản địa hóa.

## 18. Kiểm thử trên thiết bị và giao diện Compose

Đổi ngôn ngữ không chỉ thay text, nó còn ảnh hưởng bố cục:

- Một nhãn tiếng Anh có thể dài hơn hoặc ngắn hơn tiếng Việt.
- Ngày tháng bằng tên tháng có thể cần nhiều chiều rộng hơn chuỗi số.
- Quy ước chữ số hoặc dấu phân cách có thể khiến con số dài thêm.
- Người dùng có thể chọn **font scale lớn** đồng thời đổi Locale.
- Múi giờ hoặc chế độ 12/24 giờ của hệ thống có thể thay đổi riêng với ngôn ngữ.
- Nội dung người dùng có thể trộn tiếng Việt, tiếng Anh, tiếng Nhật trong cùng một ghi chú.

Vì vậy, cần thử cả **đúng dữ liệu** lẫn **đọc được trên màn hình**.

### Ma trận kiểm thử đề xuất

| Tình huống | Điều phải giữ đúng |
| --- | --- |
| `vi-VN` → `en-US`, không đổi múi giờ | Room giữ nguyên timestamp, title, due date; nhãn UI và định dạng đổi |
| `en-US` → `vi-VN`, không đổi múi giờ | Không có bước “dịch ngược” dữ liệu nhập |
| Đổi múi giờ trong khi giữ Locale | `Instant` hiển thị giờ địa phương khác; `LocalDate` không thay đổi ngày |
| Chuyển 12/24 giờ nếu app tôn trọng cài đặt đó | Thời điểm chuẩn không đổi; UI phản ánh chính sách định dạng đã chọn |
| Số tiền USD trong UI tiếng Việt | Vẫn là USD, không tự chuyển thành VND |
| Trạng thái `PENDING` từ Room | Hiển thị nhãn dịch; worker vẫn đọc mã ổn định |
| Tiêu đề trộn ký tự Unicode | Văn bản được giữ nguyên; không mất dấu hoặc thay ký tự |
| Phân trang danh sách có sắp xếp theo title | Thứ tự ổn định theo chiến lược collation đã chọn |
| Bàn phím đang mở và người dùng đổi ngôn ngữ | Input còn nguyên theo chính sách draft của app; không parse nhầm |
| Màn hình hẹp + nhãn đã dịch dài | Bố cục cuộn/xuống dòng phù hợp, không che nút chính |

Một kết luận quan trọng: **bản địa hóa đúng dữ liệu nhưng vỡ layout vẫn là một lỗi sản phẩm**. Test trên máy ảo/thiết bị thực tế, sử dụng Compose Preview để khảo sát giao diện với bản dịch và dữ liệu dài; không chỉ kiểm tra dữ liệu Room.

## 19. Những sai lầm thường gặp

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Lưu `"15/12/2026 19:00"` vào cột ngày tạo | Không rõ múi giờ/locale; khó so sánh | Lưu `Instant`/epoch hoặc hợp đồng ISO timestamp rõ ràng |
| Dùng epoch cho ngày hạn không có giờ | Dễ đổi sang ngày khác ở múi giờ khác | Dùng `LocalDate`/ISO date-only |
| Lưu `"1.234,50"` thay vì số | Parse mơ hồ ở locale khác | Parse có kiểm tra, lưu kiểu số chuẩn |
| Đổi ngôn ngữ thành đổi mã tiền tệ | Nhầm định dạng với chuyển đổi giá trị | Giữ `currencyCode` và số tiền; conversion là nghiệp vụ riêng |
| Lưu `"Đã đồng bộ"` trong Room | Logic và bản dịch bị dính chặt | Lưu mã `SYNCED`, map sang resource khi vẽ |
| Đưa `stringResource` vào tầng dữ liệu | Tầng dữ liệu phụ thuộc Compose/config | Đưa nhãn sang UI hoặc presenter có locale rõ |
| Tự dịch nội dung ghi chú khi đổi app locale | Thay dữ liệu do người dùng nhập | Giữ bản gốc; dịch nội dung là tính năng riêng |
| Dùng `lowercase(Locale.getDefault())` cho token kỹ thuật | Cùng ID có thể biến đổi khác theo locale | Tuân theo hợp đồng ID; `Locale.ROOT` chỉ khi thật sự phù hợp |
| Sắp xếp theo chuỗi ngày đã format | Sai thứ tự thời gian | Sort bằng timestamp/LocalDate trước khi hiển thị |
| Dùng dấu cách/dấu phẩy tự ghép cho mọi locale | Sai quy ước định dạng và số nhiều | `NumberFormat`, `DateTimeFormatter`, resources/plurals |
| Format một lần rồi cache mãi trong ViewModel | Locale/múi giờ đổi nhưng UI vẫn cũ | Định dạng theo cấu hình mới hoặc phát lại UI model |
| WorkManager gửi payload đã format theo UI | Retry có thể gửi cùng dữ liệu dưới chuỗi khác | Đồng bộ dữ liệu chuẩn theo API contract |
| Test một Locale duy nhất | Không phát hiện lỗi tương thích vùng | Test nhiều Locale, ZoneId và dữ liệu Unicode |

## 20. Bài thực hành

### Bài 1 — Phân loại dữ liệu

Ứng dụng ghi chú có các trường:

```text
id = "note-7"
title = "Họp nhóm chiều thứ Sáu"
createdAt = "15/12/2026 19:00"
dueDate = "03/01/2027"
amount = "1.299,00"
currency = "USD"
syncLabel = "Chờ đồng bộ"
```

Hãy chỉ ra trường nào là định danh/văn bản người dùng, trường nào đang lưu **chuỗi đã định dạng**, trường nào là mã kỹ thuật. Đề xuất một model Room thay thế, gồm kiểu của từng field quan trọng.

### Bài 2 — Hai múi giờ và một ngày hạn

Một ghi chú được tạo ở `2026-06-01T00:30:00Z` và có hạn hoàn thành ngày `2027-01-03`, không kèm giờ. Người dùng xem app ở Hà Nội rồi sang Los Angeles.

Giải thích thời điểm tạo có thể hiển thị ngày khác như thế nào, và vì sao **ngày hạn** không nên đổi. Nêu kiểu Java/Kotlin phù hợp cho mỗi trường.

### Bài 3 — Đổi ngôn ngữ nhưng không đổi tiền tệ

Ghi chú lưu `amountMinorUnits = 1299`, `currencyCode = "USD"`. Người dùng chuyển ngôn ngữ từ `en-US` sang `vi-VN`.

Hãy cho biết thuộc tính nào được phép đổi và thuộc tính nào tuyệt đối không tự đổi. Chỉ ra API formatter phù hợp.

### Bài 4 — Ngôn ngữ giao diện và trạng thái đồng bộ

Room lưu chuỗi `"Đã đồng bộ"` trong cột `syncStatusCode`. Một Worker đọc cột và gửi dữ liệu lên máy chủ.

Hãy nêu ít nhất hai hậu quả của cách lưu này. Đề xuất mô hình mã trạng thái + resources, chỉ ra chỗ áp dụng `stringResource`.

### Bài 5 — Kiểm tra hàm parse đầu vào

Một trường nhập số tiền chấp nhận cả chuỗi `"1.234,50"` và `"1,234.50"` nhưng không biết người dùng đang chọn locale nào.

Giải thích vì sao phép parse có thể cho kết quả sai. Đề xuất cách xác định locale của trường nhập, parse/validate, lưu số và báo lỗi nếu định dạng mơ hồ.

### Bài 6 — Xây dựng test bảo toàn dữ liệu

Tạo một ghi chú gồm title tiếng Việt có dấu, body trộn tiếng Anh và ký tự Nhật, timestamp, due date và status. Viết kế hoạch test đổi ngôn ngữ `vi-VN` ↔ `en-US`, đổi múi giờ và khởi động lại app. Nêu **những field Room phải giữ nguyên** và **những chuỗi UI nên thay đổi**.

### Tự đối chiếu

**Bài 1:** `id` giữ nguyên như mã định danh, `title` giữ nguyên dữ liệu người dùng. `createdAt` nên thành `Instant`/epoch milliseconds có timestamp chuẩn; `dueDate` thành ISO date-only/`LocalDate`; `amount` thành số chính xác hoặc minor units và `currencyCode`; `syncLabel` thành mã `PENDING`. Chuỗi đã format chỉ sinh ở UI.

**Bài 2:** `Instant` đại diện thời điểm duy nhất; chuyển sang `ZoneId` Hà Nội và Los Angeles cho kết quả giờ/ngày địa phương khác nhau (với ví dụ này lần lượt 01/06 và 31/05). `LocalDate.of(2027, 1, 3)` giữ nguyên ngày lịch hạn ở mọi vùng vì nó không chứa giờ/múi giờ.

**Bài 3:** Chuỗi số tiền có thể đổi dấu thập phân, vị trí ký hiệu và cách viết tên tiền theo Locale. `amountMinorUnits` và `currencyCode` vẫn là `1299` và `USD`; dùng `NumberFormat.getCurrencyInstance(locale)` và quy tắc fraction digits phù hợp.

**Bài 4:** Nhãn đã dịch làm code phụ thuộc ngôn ngữ, dễ lỗi khi UI đổi locale hoặc API mong mã kỹ thuật; còn khiến thay đổi wording làm sai logic. Lưu `PENDING/SYNCED/FAILED` theo hợp đồng, map sang `R.string.*` ở Compose với `stringResource`.

**Bài 5:** Cần biết locale/định dạng người dùng được hướng dẫn nhập; cùng dấu có thể mang nghĩa khác. Parse thành `BigDecimal` có xác minh toàn bộ chuỗi và precision, kiểm tra giới hạn rồi chuyển sang đơn vị chuẩn, không lưu string đã format và không cắt số qua `Double`.

**Bài 6:** ID, title, body, timestamp, due date, amount/currency và status code không được đổi chỉ do đổi locale. Nhãn nút, nhãn trạng thái, ngày/giờ hiển thị và dấu phân cách số có thể đổi; giờ địa phương còn thay đổi theo múi giờ. Xác minh dữ liệu bền vững sau khởi động lại và payload đồng bộ vẫn đúng schema.

## 21. Ghi nhớ

**Dữ liệu chuẩn và cách hiển thị theo ngôn ngữ là hai lớp khác nhau.** Hãy lưu thời điểm bằng `Instant`/epoch, ngày không có giờ bằng `LocalDate`, số tiền bằng biểu diễn chính xác kèm mã tiền tệ, trạng thái bằng **mã ổn định**, và giữ nguyên nội dung người dùng nhập. Chỉ chuyển sang văn bản đã bản địa hóa ở biên giao diện bằng **Android string resources, `NumberFormat`, `DateTimeFormatter` và cấu hình Locale/ZoneId**.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel + Room + WorkManager**, cách tách này giúp cùng một ghi chú tiếp tục mang đúng ý nghĩa khi người dùng đổi ngôn ngữ, đổi múi giờ, đồng bộ trên thiết bị khác hoặc khôi phục từ database. **Đổi cách nói không được làm đổi sự thật của dữ liệu.**
