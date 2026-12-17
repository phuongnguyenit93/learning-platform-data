# Định dạng số, ngày, tiền tệ và thông tin liên hệ theo locale

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **locale**, ngôn ngữ hiển thị, quốc gia/vùng, **múi giờ**, lịch, hệ chữ số và **đơn vị tiền tệ**.
- Tách **dữ liệu chuẩn dùng để lưu và truyền** khỏi **chuỗi hiển thị/nhập liệu theo địa phương**; giải thích vì sao định dạng và phân tích chuỗi (parsing) là hai bài toán riêng.
- Hiển thị và phân tích **số thập phân, phần trăm, số lượng, đơn giá và số tiền** mà không làm sai giá trị vì dấu phân cách hoặc dùng số thực nhị phân không thích hợp.
- Phân biệt **ngày lịch (date-only)**, **thời điểm tuyệt đối (instant)** và **giờ hẹn theo một múi giờ**; tránh lỗi ngày/tháng, lệch ngày khi đổi múi giờ và DST.
- Định dạng **số điện thoại, email, tên, địa chỉ và mã bưu chính** mà không áp dụng quy tắc một quốc gia cho toàn thế giới.
- Sử dụng các API phù hợp trong **Android/Kotlin** và **iOS/Swift**, nối chúng với biểu mẫu Compose/SwiftUI có trạng thái nhập và validation rõ.
- Kiểm thử theo locale, vùng, múi giờ, chữ số, bàn phím, khả năng tiếp cận, dữ liệu ngoại tuyến và quá trình khôi phục ứng dụng.

## 1. Tình huống: cùng một phiếu nhưng người dùng ở các vùng khác nhau

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng hiện trường có thể được xây dựng cho Android và iOS, dùng SDK gốc, làm việc khi không có mạng và đồng bộ về backend. Biểu mẫu phiếu kiểm tra chứa:

1. **Số lượng vật tư:** 1.234,5 đơn vị theo cách viết mà người dùng quen đọc.
2. **Chi phí:** 1.250.000 VND hoặc 49,99 USD theo giao dịch thực tế.
3. **Ngày kiểm tra:** một ngày trên lịch, không nhất thiết gắn với giờ cụ thể.
4. **Giờ hẹn bảo trì:** 09:00 tại múi giờ của địa điểm thực hiện.
5. **Số điện thoại liên hệ:** có thể nhập dạng trong nước hoặc kèm mã quốc gia.
6. **Họ tên, địa chỉ và mã bưu chính:** cấu trúc khác nhau theo quốc gia.

Ứng dụng phải có thể hiển thị phù hợp với locale của người dùng nhưng vẫn giữ **giá trị nghiệp vụ** khi:

- Người dùng đổi ngôn ngữ hệ thống từ tiếng Việt sang tiếng Anh.
- Thiết bị di chuyển qua một múi giờ khác hoặc thay đổi vùng.
- Người dùng đang nhập dở trong một TextField rồi app chuyển nền.
- Một phiếu đang chờ đồng bộ được mở lại trên thiết bị có locale khác.
- Backend xác nhận hoặc từ chối dữ liệu với validation độc lập thiết bị.

**Nguyên tắc trung tâm:**

> **Lưu giá trị có nghĩa nghiệp vụ; định dạng chuỗi ở ranh giới hiển thị và phân tích chuỗi ở ranh giới nhập.** Không lưu chuỗi đã trang trí bởi locale rồi coi đó là dữ liệu chuẩn cho tính toán.

### 1.1. Chuỗi giống nhau có thể mang nghĩa khác nhau

| Chuỗi | Cách hiểu có thể gặp | Rủi ro khi suy luận từ ký tự |
| --- | --- | --- |
| **1,234** | Một nghìn hai trăm ba mươi tư; hoặc một phẩy hai ba bốn | Tính sai số lượng/giá |
| **1.234,56** | Số thập phân theo nhiều locale dùng dấu phẩy | Phân tích thành 1,234 hoặc 123456 nếu xóa dấu tùy tiện |
| **01/02/2026** | Ngày 1 tháng 2 hoặc ngày 2 tháng 1 | Lưu sai ngày |
| **$50** | Có thể là nhiều loại dollar | Không thể chắc chắn mã tiền tệ chỉ từ ký hiệu |
| **0912 345 678** | Số ở dạng gọi nội địa, phụ thuộc quốc gia | Không thể mặc định mã quốc gia |
| **01234** | Mã bưu chính có số 0 đầu | Mất số 0 nếu chuyển sang số nguyên |

Các ví dụ số/ngày trong bảng nhằm **minh họa tính mơ hồ**, không phải một quy tắc định dạng duy nhất bắt buộc với mọi vùng. Kết quả hiển thị cụ thể có thể khác theo dữ liệu locale của hệ điều hành, thư viện CLDR/ICU và các tùy chọn người dùng.

## 2. Tách locale, language, region, time zone, calendar và currency

Để xây biểu mẫu đúng, cần tránh dùng một thuộc tính để suy ra tất cả thuộc tính còn lại.

| Khái niệm | Ví dụ | Dùng để quyết định | Không tự quyết định |
| --- | --- | --- | --- |
| **Language** | vi, en, ja | Ngôn ngữ nhãn, thông báo, hướng đọc ở ngôn ngữ tương ứng | Múi giờ hiện hành |
| **Locale** | vi-VN, en-US, fr-FR | Quy tắc hiển thị số/ngày/tên theo dữ liệu địa phương | Tiền tệ của một giao dịch cụ thể |
| **Region/country** | VN, US, JP | Ngữ cảnh mặc định cho địa chỉ, điện thoại, thuế khi có quy định | Ngôn ngữ người dùng chọn |
| **Time zone** | Asia/Ho_Chi_Minh, Europe/Paris | Biến đổi giữa instant và giờ địa phương | Dấu phân cách số |
| **Calendar** | Gregorian và các lịch được hệ điều hành hỗ trợ | Cách biểu diễn ngày/tháng/năm theo hệ lịch | Instant hay timezone |
| **Numbering system** | Chữ số Latin hoặc chữ số thuộc các hệ khác | Ký tự chữ số hiển thị/nhập | Giá trị số của dữ liệu |
| **Currency** | VND, USD, JPY | Đơn vị tiền của một giá trị, quy tắc hiển thị tiền | Locale của người đang xem |

### 2.1. Chọn locale nào?

Ứng dụng thường cần phân biệt:

- **Locale của giao diện:** do hệ thống hoặc cài đặt trong app chọn, dùng cho thông báo và phần lớn định dạng hiển thị.
- **Locale dùng phân tích input:** phải **được xác định rõ khi người dùng nhập**, không tự đổi theo trạng thái ngẫu nhiên của hệ thống ở giữa một phiên form.
- **Quốc gia của dữ liệu liên hệ:** số điện thoại/địa chỉ có thể thuộc một nước khác nơi người dùng đang đứng.
- **Locale trong tài liệu pháp lý/xuất báo cáo:** có thể được xác định bởi hợp đồng hoặc quốc gia phát hành, không nhất thiết giống locale của thiết bị.
- **Locale cho định dạng giao thức cố định:** dữ liệu máy-máy có schema bất biến; không dùng locale tùy ý để tạo số/ngày trong API.

Ví dụ, kỹ thuật viên dùng ứng dụng tiếng Việt tại Nhật Bản, báo giá bằng **USD** cho một khách hàng ở Đức. Ngôn ngữ UI, múi giờ thiết bị, vùng địa chỉ và đơn vị tiền giao dịch đều có thể **khác nhau** mà không mâu thuẫn.

### 2.2. BCP 47, ISO code và nguồn cấu hình

Các thẻ ngôn ngữ/locale thường được biểu diễn theo quy ước **BCP 47** như **vi-VN**, **en-US**, **fr-FR**, nhưng chi tiết mở rộng lịch/hệ chữ số có thể phức tạp hơn. Mã tiền tệ phổ biến theo **ISO 4217** như **VND**, **USD**, **JPY**; mã quốc gia theo **ISO 3166** như **VN**, **US**.

Không tự tách chuỗi locale bằng cách lấy hai ký tự cuối rồi đoán rằng chúng luôn là quốc gia: một thẻ ngôn ngữ có thể thiếu region hoặc có nhiều subtag. Dùng **Locale API** của nền tảng để lấy thông tin có sẵn, kèm fallback được thiết kế.

### 2.3. Tập giá trị chuẩn và lớp hiển thị

~~~mermaid
flowchart LR
    KEY["Người dùng nhập chuỗi theo locale"] --> PARSE["Parse + validate"]
    PARSE --> DOMAIN["Giá trị domain có kiểu"]
    DOMAIN --> DB["Lưu local / Outbox"]
    DB --> API["API schema ổn định"]
    DOMAIN --> FORMAT["Format với locale hiện hành"]
    FORMAT --> UI["Text / nhãn / accessibility"]
    SETTINGS["Locale + timezone + currency context"] --> PARSE
    SETTINGS --> FORMAT
~~~

Không phải mọi giá trị domain đi cùng một kiểu. **Ngày lịch**, **timestamp**, **Decimal**, **Money(currency, amount)** và **PhoneNumber** có ngữ nghĩa khác nhau, không thể ép tất cả thành String hoặc Double.

## 3. Định dạng số thập phân và số lượng

### 3.1. Dấu thập phân và dấu nhóm

Ví dụ một giá trị số **1234.56** có thể được hiển thị:

| Locale minh họa | Cách trình bày thường gặp |
| --- | --- |
| **vi-VN** | 1.234,56 |
| **en-US** | 1,234.56 |
| **fr-FR** | 1 234,56 (dấu cách nhóm có thể là ký tự không ngắt dòng) |

Đây là **mẫu minh họa**, không phải snapshot cố định áp dụng cho tất cả máy hoặc dữ liệu CLDR trong mọi phiên bản. Ký tự nhóm chữ số có thể không phải dấu cách ASCII; không nên tự viết replace để loại bỏ đúng một ký tự rồi gọi parse.

Ngoài dấu phân cách, cần xét:

- **Chữ số:** không phải mọi người dùng nhập/đọc chỉ chữ số ASCII 0–9.
- **Dấu âm:** vị trí và ký tự có thể thay đổi theo cách biểu diễn.
- **Phần trăm:** 0,15 dưới dạng tỷ lệ có thể hiển thị là 15%, nhưng không nên tự cộng ký hiệu rồi quên nhân 100 đúng ngữ nghĩa.
- **Đơn vị đo:** 1.5 kg, 1500 g hoặc các đơn vị khác cần tách **giá trị**, **đơn vị** và **quy tắc chuyển đổi**.
- **Chữ số thập phân tối đa:** số lượng và tiền có chính sách độ chính xác riêng.

### 3.2. Không dùng phép xóa ký tự tùy tiện

Anti-pattern:

~~~text
input = "1.234,56"
remove all "." and ","
parse as number
=> 123456  (sai giá trị)
~~~

Một sai lầm khác là luôn thay dấu phẩy thành dấu chấm rồi dùng parser kiểu en-US. Cách này có thể sai với số chứa dấu nhóm hoặc ký tự đặc thù locale.

**Phải chọn parser phù hợp với locale của input** và kiểm tra **toàn bộ chuỗi** đã được nhận, thay vì parser chỉ hiểu một tiền tố rồi bỏ phần còn lại.

### 3.3. Trạng thái đang gõ chưa chắc là số hợp lệ hoàn chỉnh

Trong khi nhập, người dùng có thể tạm để:

- Chuỗi rỗng.
- Một dấu âm.
- **1,** khi đang định gõ tiếp phần thập phân.
- Một dấu nhóm ở vị trí còn chưa hoàn chỉnh.
- Một phần số đã được người dùng dán vào nhưng chưa kiểm tra.

Nếu ép chuỗi đó sang số ở **mỗi lần gõ** rồi format lại ngay, con trỏ dễ nhảy, số 0 ở cuối biến mất và người dùng khó nhập. Nên phân biệt:

1. **Raw editing text** theo locale của phiên nhập.
2. **Parsed value** hợp lệ khi đã đủ thông tin.
3. **Validation state** như Empty, Incomplete, Invalid, Valid.
4. **Formatted display value** sau khi nhập xong hoặc ở chế độ đọc.

Khi người dùng thay locale trong lúc form đang nhập, không được diễn giải lại chuỗi cũ theo locale mới mà không có chiến lược. Có thể giữ **editing locale đã chốt**, hoàn thành/khôi phục giá trị typed, rồi format theo locale mới khi phù hợp.

## 4. Số tiền: giá trị và đơn vị tiền phải đi cùng nhau

### 4.1. Tiền không chỉ là một số

Một model tốt nên biểu diễn:

~~~text
Money:
  amount: Decimal
  currencyCode: "VND" | "USD" | "JPY" | ...
~~~

Không suy ra currencyCode từ **đơn vị tiền mặc định của locale** nếu giao dịch đang dùng một loại tiền khác.

Ví dụ người dùng chọn USD khi đang đặt ngôn ngữ Việt:

~~~text
Domain amount: 49.99
Domain currency: USD
Display locale: vi-VN
=> Formatter tạo chuỗi phù hợp để hiển thị theo locale Việt
~~~

**Đổi locale không đổi bản chất 49.99 USD thành VND.** Muốn đổi sang loại tiền khác cần **phép quy đổi thực sự** với tỷ giá, nguồn tỷ giá, thời điểm, chính sách làm tròn và có thể là nghĩa vụ pháp lý.

### 4.2. Vì sao tránh Double/Float cho tiền?

Số thực nhị phân thường không biểu diễn chính xác nhiều phân số thập phân, ví dụ **0.1** hay **0.2**. Khi cộng, nhân và làm tròn nhiều lần, sự khác biệt có thể gây lỗi đối soát:

~~~text
0.1 + 0.2 trong kiểu floating point nhị phân
có thể không đúng bằng 0.3 theo so sánh bit.
~~~

Với tiền, ưu tiên:

- **Decimal/BigDecimal** và quy tắc làm tròn rõ; hoặc
- **Số nguyên đơn vị nhỏ nhất (minor units)** khi hợp đồng dữ liệu cho phép và đã biết chính sách số chữ số thập phân của loại tiền/giao dịch.

Không mặc định mọi tiền có hai chữ số lẻ. **VND và JPY** thường có **0 chữ số lẻ theo ISO 4217**, còn **USD** thường dùng **2**; hệ thống kế toán cụ thể vẫn có thể có yêu cầu độ chính xác nội bộ khác với cách **hiển thị** hoặc cách **thanh toán**. Các quy tắc tiền tệ và nghiệp vụ phải được xác định rõ.

### 4.3. Rounding là quyết định nghiệp vụ

Ví dụ:

~~~text
Đơn giá: 12.3456 USD
Số lượng: 3
Giá trị trước làm tròn: 37.0368 USD
~~~

Nếu doanh nghiệp làm tròn **đơn giá** trước khi nhân, kết quả có thể khác việc nhân trước rồi làm tròn **thành tiền**. Do đó cần xác định:

- Làm tròn tại bước nào: đơn giá, dòng hàng, tổng đơn hay lúc thanh toán.
- Sử dụng **mode** nào: HALF_UP, HALF_EVEN, DOWN, ... theo hợp đồng.
- Mức chính xác của tính toán trung gian.
- Có quy định tiền mặt/thuế khiến đơn vị làm tròn khác cách hiển thị không.

**Formatter chỉ quyết định chuỗi hiển thị; không được lén thực hiện việc thay đổi số tiền domain** vì người dùng đổi ngôn ngữ.

### 4.4. Ký hiệu tiền tệ dễ mơ hồ

Ký hiệu **$** có thể thuộc nhiều loại dollar. Trên màn hình báo giá liên quốc gia, nên có thể hiển thị **mã tiền tệ** như **USD** hoặc dùng format có ngữ cảnh đủ rõ, thay vì chỉ ký hiệu.

Thành tiền nên được lấy từ model và formatter:

~~~text
amount = 1250000
currency = "VND"
locale = "vi-VN"
=> trình bày tiền cho người dùng, tùy quy tắc ICU/CLDR
~~~

Không hardcode vị trí ký hiệu trước/sau số, không hardcode dấu nhóm và không tự nối ký hiệu tiền trước parse.

## 5. Ngày, giờ, múi giờ và lịch: ba loại dữ liệu khác nhau

### 5.1. Date-only, local date-time và instant

| Kiểu nghiệp vụ | Ví dụ | Nên lưu theo ngữ nghĩa | Vì sao |
| --- | --- | --- | --- |
| **Ngày không có giờ** | Ngày sinh, ngày kiểm tra trên phiếu | Ngày lịch như 2026-09-08 + calendar contract | Không bị dịch sang ngày hôm trước do timezone |
| **Thời điểm tuyệt đối** | Server nhận phiếu lúc nào | Instant/timestamp có quy tắc UTC/offset rõ | Cùng một thời điểm được hiển thị khác nhau theo timezone |
| **Cuộc hẹn theo giờ địa phương** | Kiểm tra lúc 09:00 ở Paris | Local date/time + time zone ID + chính sách DST | Một local time không tự chỉ ra instant duy nhất |
| **Thời lượng** | Kiểm tra mất 45 phút | Duration | Không phải một giờ trong ngày |
| **Tháng hoặc kỳ báo cáo** | Báo cáo tháng 09/2026 | YearMonth/kỳ theo calendar contract | Không nhất thiết là timestamp UTC |

### 5.2. Locale không phải time zone

Người dùng có thể dùng **vi-VN** để hiển thị chữ số và tên tháng, nhưng đang ở **Europe/Paris**. Họ cũng có thể đang ở Việt Nam mà xem lịch hẹn theo địa điểm của khách ở **America/Los_Angeles**.

Vì vậy:

- **Locale** quyết định *cách viết* ngày giờ.
- **Time zone** quyết định *múi giờ nào được dùng* khi biến đổi một instant thành thời gian địa phương.
- **Calendar** quyết định *hệ thống lịch* khi diễn giải các thành phần năm/tháng/ngày.

**Đổi locale không được làm thay đổi instant đã lưu.** Đổi time zone có thể làm thay đổi **ngày/giờ được hiển thị** của một instant nhưng không làm thay đổi instant đó.

### 5.3. Ngày mơ hồ trong input

Chuỗi **01/02/2026** không nên được tự suy ra theo một format mặc định rồi gửi backend như giá trị chuẩn. Cách tốt hơn:

- Dùng **date picker** phù hợp ngữ cảnh và hiển thị ngày đã chọn theo locale.
- Khi cho phép gõ, hiển thị mẫu nhập/ngữ cảnh rõ và **parse strict** theo locale/pattern đã xác định.
- Lưu **ngày có kiểu** hoặc chuỗi ISO định dạng cố định **YYYY-MM-DD** theo hợp đồng API khi đây là ngày lịch Gregorian.
- Không dùng **UTC midnight** làm đại diện cho mọi date-only nếu người dùng có thể mở ở múi giờ khác.

### 5.4. Daylight Saving Time (DST)

Một múi giờ có thể điều chỉnh đồng hồ theo mùa. Trong một số ngày:

- Một local time **không tồn tại** do đồng hồ nhảy tới.
- Một local time **xảy ra hai lần** khi đồng hồ lùi.

Nếu cuộc hẹn là **02:30 tại một múi giờ cụ thể**, không được mặc định nó luôn tương ứng một instant hợp lệ. Khi chuyển local date-time sang instant, cần xử lý **gap/overlap** theo chính sách sản phẩm, không để thư viện tự chọn một hướng mà người dùng không biết.

Sử dụng **time zone identifier** như **Europe/Paris** thay vì chỉ lưu offset **+01:00** cho một lịch hẹn tương lai, vì offset có thể thay đổi theo mùa và quy định địa phương.

### 5.5. Định dạng trao đổi dữ liệu khác hiển thị

Một API có thể quy định:

~~~json
{
  "inspectionDate": "2026-09-08",
  "createdAt": "2026-09-08T02:15:30Z",
  "appointment": {
    "localDate": "2026-09-10",
    "localTime": "09:00",
    "timeZone": "Asia/Ho_Chi_Minh"
  }
}
~~~

Các chuỗi trên là **biểu diễn giao thức cố định** theo hợp đồng, không phải văn bản hiển thị trên UI. Không dùng định dạng **08/09/2026** của một locale làm giá trị cho API nếu API yêu cầu date ISO.

## 6. Android/Kotlin: định dạng số và tiền theo Locale

Java/Android có các API trong **java.text**, **java.util.Currency**, **java.math.BigDecimal** và những tính năng quốc tế hóa dựa trên dữ liệu hệ thống. Với các trường hợp phức tạp, cân nhắc **ICU** và thư viện chuyên biệt phù hợp với phiên bản Android đang hỗ trợ.

### 6.1. NumberFormat để hiển thị số

~~~kotlin
import java.text.NumberFormat
import java.util.Locale

fun formatQuantity(
    amount: Number,
    locale: Locale
): String {
    val formatter = NumberFormat.getNumberInstance(locale)
    formatter.minimumFractionDigits = 0
    formatter.maximumFractionDigits = 2
    return formatter.format(amount)
}

val vi = Locale.forLanguageTag("vi-VN")
val us = Locale.forLanguageTag("en-US")

val viText = formatQuantity(1234.56, vi)
val usText = formatQuantity(1234.56, us)
~~~

Ví dụ minh họa sự khác nhau theo locale; kết quả chuỗi cụ thể phụ thuộc dữ liệu formatter trên runtime. **maximumFractionDigits=2** chỉ là quy tắc cho số lượng trong ví dụ, không mặc định đúng cho mọi đại lượng.

Với số quan trọng, ưu tiên truyền **BigDecimal** vào formatter thay vì chuyển qua Double để định dạng.

### 6.2. Currency và BigDecimal

~~~kotlin
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

data class Money(
    val amount: BigDecimal,
    val currencyCode: String
)

fun formatMoney(
    value: Money,
    displayLocale: Locale
): String {
    val formatter = NumberFormat.getCurrencyInstance(displayLocale)
    formatter.currency = Currency.getInstance(value.currencyCode)
    return formatter.format(value.amount)
}

val price = Money(
    amount = BigDecimal("49.99"),
    currencyCode = "USD"
)
val displayed = formatMoney(
    price,
    Locale.forLanguageTag("vi-VN")
)
~~~

Không xây BigDecimal từ một **Double** nếu muốn chính xác giá trị thập phân đã nhập; ví dụ sử dụng **chuỗi thập phân chuẩn**. Khi đổi **formatter.currency** trên một formatter đã được tạo với locale khác, **cần kiểm tra chính sách fraction digits phù hợp currency và nghiệp vụ**, vì việc gán đơn vị tiền tệ không được coi là bảo đảm tự động cập nhật mọi thiết lập phần lẻ ở tất cả implementation.

### 6.3. Đặt fraction digits minh bạch

~~~kotlin
fun currencyFractionDigits(
    code: String
): Int {
    val digits = Currency.getInstance(code).defaultFractionDigits
    require(digits >= 0) {
        "Currency không có số chữ số lẻ mặc định hợp lệ"
    }
    return digits
}
~~~

**defaultFractionDigits** là dữ liệu của tiền tệ mà runtime cung cấp, không phải toàn bộ quy tắc làm tròn của ngân hàng/doanh nghiệp. Nếu chính sách domain có độ chính xác nội bộ khác, không dùng giá trị này để âm thầm thay đổi amount khi lưu.

## 7. Android/Kotlin: parse số đầy đủ theo locale

Trong biểu mẫu, parser cần xử lý chuỗi đầu vào theo locale **đã chốt cho phiên nhập** và báo lỗi có thể hiểu được.

### 7.1. DecimalFormat với ParsePosition

~~~kotlin
import java.math.BigDecimal
import java.text.DecimalFormat
import java.text.NumberFormat
import java.text.ParsePosition
import java.util.Locale

sealed interface DecimalInputResult {
    data object Empty : DecimalInputResult
    data class Valid(val value: BigDecimal) : DecimalInputResult
    data class Invalid(val reason: String) : DecimalInputResult
}

fun parseDecimalInput(
    rawInput: String,
    inputLocale: Locale
): DecimalInputResult {
    val input = rawInput.trim()
    if (input.isEmpty()) return DecimalInputResult.Empty

    val formatter =
        NumberFormat.getNumberInstance(inputLocale) as? DecimalFormat
            ?: return DecimalInputResult.Invalid(
                "Không có decimal parser phù hợp"
            )

    formatter.isParseBigDecimal = true
    val position = ParsePosition(0)
    val parsed = formatter.parse(input, position)

    if (parsed !is BigDecimal ||
        position.index != input.length ||
        position.errorIndex >= 0
    ) {
        return DecimalInputResult.Invalid(
            "Số không đúng định dạng đang sử dụng"
        )
    }

    return DecimalInputResult.Valid(parsed)
}
~~~

**ParsePosition** giúp kiểm tra parser đã tiêu thụ toàn bộ chuỗi. Tuy nhiên, **toàn chuỗi được tiêu thụ chưa đồng nghĩa chuỗi tuân thủ mọi quy tắc nghiệp vụ**, ví dụ nhóm chữ số, dấu cộng/trừ, chữ số tối đa và thang đo. Cần validation riêng khi sản phẩm yêu cầu nghiêm ngặt hơn.

Kotlin snippet sử dụng **data object** nên cần phiên bản Kotlin phù hợp; dự án cũ có thể thay bằng **object** thông thường. Code cũng giả định runtime cung cấp DecimalFormat tương ứng; nếu dùng một formatter/ICU khác cần đổi parser tương ứng.

### 7.2. Không làm tròn khi parse nếu chưa có lý do

Nếu người dùng nhập số lượng **1,257** với inputLocale phù hợp, parser có thể thu được giá trị decimal tương ứng **1.257**. Không áp dụng maximumFractionDigits=2 vào model rồi coi đây là dữ liệu gốc; đó là chính sách **hiển thị**, khác **quy tắc số chữ số được phép nhập**.

Các bước nên riêng:

~~~text
Raw input
  -> kiểm tra kiểu ký tự và locale
  -> parse BigDecimal đầy đủ
  -> kiểm tra min/max, precision/scale, bước tăng
  -> nếu hợp lệ: commit domain value
  -> khi hiển thị: format theo locale + quy tắc display
~~~

### 7.3. Bàn phím decimal không phải parser

Android **KeyboardType.Decimal** giúp gợi ý loại bàn phím phù hợp, nhưng **không bảo đảm** bàn phím hiện đúng ký tự phân cách, không ngăn paste và không thay thế parser. Bàn phím vật lý và dịch vụ nhập của bên thứ ba có thể cung cấp ký tự khác.

Tránh xóa mọi ký tự không thuộc tập ASCII ngay khi gõ: như vậy có thể làm mất chữ số Unicode, dấu trừ hợp lệ hoặc khiến người dùng không thể sửa chuỗi từng bước.

## 8. Android/Kotlin: ngày lịch và thời điểm bằng java.time

**java.time** cung cấp những kiểu dữ liệu có nghĩa rõ như **LocalDate, LocalDateTime, Instant, ZoneId, ZonedDateTime** và **DateTimeFormatter**. Khi nhắm tới Android cũ, cần kiểm tra API level và cấu hình **core library desugaring**/dependency theo Gradle và phiên bản Android Gradle Plugin đang sử dụng; không giả định mọi thiết bị cũ đều có đủ API giống máy phát triển.

### 8.1. Hiển thị ngày lịch theo locale

~~~kotlin
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun displayInspectionDate(
    date: LocalDate,
    locale: Locale
): String {
    val formatter = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.MEDIUM)
        .withLocale(locale)
    return date.format(formatter)
}

val inspectionDate = LocalDate.of(2026, 9, 8)
val textVi = displayInspectionDate(
    inspectionDate,
    Locale.forLanguageTag("vi-VN")
)
val textEn = displayInspectionDate(
    inspectionDate,
    Locale.forLanguageTag("en-US")
)
~~~

Hai chuỗi có thể khác cách viết, nhưng **LocalDate(2026, 9, 8)** vẫn là cùng ngày lịch. Đừng biến nó thành **Instant** tại 00:00 UTC chỉ để hiển thị ngày; ở một múi giờ lệch âm, thao tác đó có thể hiển thị ngày trước.

### 8.2. Parse chuỗi ngày theo pattern cố định khi có hợp đồng rõ

Nếu một biểu mẫu **cố ý** yêu cầu nhập **ngày/tháng/năm** dưới dạng **dd/MM/uuuu**:

~~~kotlin
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException
import java.time.format.ResolverStyle
import java.util.Locale

fun parseDayMonthYear(raw: String): LocalDate? {
    val formatter = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.forLanguageTag("vi-VN"))
        .withResolverStyle(ResolverStyle.STRICT)

    return try {
        LocalDate.parse(raw.trim(), formatter)
    } catch (error: DateTimeParseException) {
        null
    }
}
~~~

Ví dụ này cố định một **pattern do sản phẩm công bố**, không phải parser “mọi locale”. Dùng **uuuu** với strict resolver để biểu diễn năm proleptic trong java.time đúng cách. **29/02/2025** phải bị từ chối khi hệ lịch Gregorian xác định đó không phải năm nhuận; **01/02/2026** được hiểu rõ là ngày 1 tháng 2 trong form này.

Nếu muốn nhập tự nhiên theo locale bất kỳ, không chỉ thay **Locale** trong pattern cố định. Nên ưu tiên date picker và định dạng tương ứng, hoặc dùng parser có hợp đồng chặt về locale/calendar.

### 8.3. Hiển thị instant theo time zone xác định

~~~kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun displayTimestamp(
    instant: Instant,
    locale: Locale,
    zone: ZoneId
): String {
    return DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zone)
        .format(instant)
}

val savedAt = Instant.parse("2026-09-08T02:15:30Z")
val display = displayTimestamp(
    savedAt,
    Locale.forLanguageTag("vi-VN"),
    ZoneId.of("Asia/Ho_Chi_Minh")
)
~~~

Ở đây instant được giữ nguyên; **ZoneId** được chọn cho cách trình bày. Đối với thời điểm đã xảy ra như **createdAt**, đây thường là hướng lưu/hiển thị phù hợp. Đối với **ngày sinh** hay **ngày kiểm tra không có giờ**, dùng LocalDate thay vì ép thành timestamp.

### 8.4. Kiểm tra giờ hẹn trong DST gap/overlap

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId

fun validateAppointmentTime(
    localDateTime: LocalDateTime,
    zoneId: ZoneId
): String {
    val offsets = zoneId.rules.getValidOffsets(localDateTime)

    return when (offsets.size) {
        0 -> "Giờ này không tồn tại tại địa điểm đã chọn"
        1 -> "Thời điểm địa phương không mơ hồ"
        else -> "Giờ này xuất hiện hai lần, cần chọn lần phù hợp"
    }
}
~~~

Nếu danh sách offset có hai phần tử, người dùng hoặc nghiệp vụ phải có chính sách chọn offset trước khi tạo instant. Không tự đặt **UTC+7** cho mọi địa chỉ chỉ vì người sử dụng app đặt ngôn ngữ tiếng Việt.

## 9. Compose: biểu mẫu số không nên tự format ở mỗi lần gõ

### 9.1. Tách editing state và domain value

Ví dụ một trường số lượng dùng **raw input** làm state nhập, còn hành động **Áp dụng** chỉ phát số BigDecimal khi parse thành công:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.text.input.KeyboardType
import java.math.BigDecimal
import java.util.Locale

@Composable
fun QuantityEditor(
    rawText: String,
    inputLocale: Locale,
    onTextChange: (String) -> Unit,
    onCommit: (BigDecimal) -> Unit
) {
    val result = remember(rawText, inputLocale) {
        parseDecimalInput(rawText, inputLocale)
    }

    Column {
        OutlinedTextField(
            value = rawText,
            onValueChange = onTextChange,
            label = { Text("Số lượng") },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Decimal
            ),
            isError = result is DecimalInputResult.Invalid,
            supportingText = {
                if (result is DecimalInputResult.Invalid) {
                    Text(result.reason)
                }
            }
        )
        Button(
            enabled = result is DecimalInputResult.Valid,
            onClick = {
                if (result is DecimalInputResult.Valid) {
                    onCommit(result.value)
                }
            }
        ) {
            Text("Áp dụng")
        }
    }
}
~~~

Ví dụ này dùng hàm và sealed type đã định nghĩa ở mục trước. **onCommit** chỉ chuyển kết quả parse cho state owner; nó chưa tự bảo đảm database đã ghi. Trong ứng dụng thực, cần kiểm tra **số lượng có được âm không, giới hạn min/max, số chữ số lẻ, bước tăng**, lỗi lưu và trạng thái loading.

### 9.2. Tránh cursor jump

Nếu người dùng gõ **“1,”** rồi UI lập tức parse và format thành **“1”**, dấu thập phân biến mất. Người dùng không thể nhập tiếp phần lẻ một cách tự nhiên. Các lựa chọn:

- Trong lúc **focused**, giữ raw text như đã nhập.
- Khi **blur/submit**, parse theo locale đã chốt, validate rồi format để hiển thị nếu thành công.
- Nếu invalid, giữ text để sửa, không âm thầm thay bằng 0.
- Nếu app đổi locale trong khi đang focused, trì hoãn định dạng lại hoặc chuyển đổi từ **giá trị đã parse** với xác nhận phù hợp.
- Dùng **TextFieldValue/TextFieldState** khi cần kiểm soát selection/composition của IME thay vì tái tạo chuỗi làm con trỏ nhảy.

Không coi **keyboardType=Decimal** là validation: người dùng vẫn có thể dán dữ liệu không hợp lệ và bàn phím khác có thể sinh ký tự khác.

### 9.3. Biểu mẫu và vòng đời

Mỗi trường có ít nhất ba lớp:

~~~text
Raw editing text (theo locale nhập)
    -> Parsed + validated domain value
    -> Repository commit bền vững
~~~

**rememberSaveable** và **SavedStateHandle** có thể giúp giữ một số raw text nhỏ khi Activity recreation/process restoration được hỗ trợ, nhưng không phải nơi lưu toàn bộ phiếu và ảnh. Khi người dùng bấm Lưu nháp, UI chỉ hiện **“Đã lưu trên thiết bị”** sau kết quả commit. Khi mở lại, đọc giá trị domain từ repository rồi format theo locale phù hợp.

## 10. iOS/Swift: NumberFormatter và FormatStyle

Trong hệ sinh thái iOS, **Foundation Locale**, **NumberFormatter**, **DateFormatter**, **Date.FormatStyle** và những dạng **FormatStyle** cho số/tiền giúp tách giá trị và cách hiển thị. Những API mới có điều kiện về deployment target; cần kiểm tra phiên bản SDK/iOS mà ứng dụng hỗ trợ.

### 10.1. Định dạng Decimal và currency

~~~swift
import Foundation

let locale = Locale(identifier: "vi_VN")
let amount = Decimal(
    string: "49.99",
    locale: Locale(identifier: "en_US_POSIX")
)!

let numberText = amount.formatted(
    .number.locale(locale)
)

let moneyText = amount.formatted(
    .currency(code: "USD").locale(locale)
)
~~~

**amount** vẫn là giá trị thập phân 49.99, còn **moneyText** trình bày theo locale Việt với đơn vị **USD**. **en_US_POSIX** ở đoạn tạo Decimal là ngữ cảnh **chuỗi máy cố định bằng dấu chấm**, không phải cách bắt người dùng Việt nhập tiền bằng định dạng Mỹ.

Trong code production, không force unwrap giá trị nhận từ người dùng. Ví dụ ở trên dùng chuỗi hằng đã biết hợp lệ để tập trung minh họa formatter.

### 10.2. NumberFormatter cho nền tảng/phiên bản cần API kiểu đối tượng

~~~swift
import Foundation

func localizedMoney(
    amount: Decimal,
    currencyCode: String,
    locale: Locale
) -> String? {
    let formatter = NumberFormatter()
    formatter.locale = locale
    formatter.numberStyle = .currency
    formatter.currencyCode = currencyCode
    return formatter.string(
        from: NSDecimalNumber(decimal: amount)
    )
}
~~~

**Currency code** phải được kiểm tra theo hợp đồng trước khi sử dụng. NumberFormatter hữu ích cho code có yêu cầu kiểm soát thuộc tính formatter; không chia sẻ mutable formatter toàn ứng dụng rồi thay **locale/currency** đồng thời từ nhiều thread.

### 10.3. Phân tích input từ NumberFormatter

~~~swift
import Foundation

enum MoneyParseResult {
    case empty
    case valid(Decimal)
    case invalid
}

func parseLocalizedDecimal(
    _ raw: String,
    locale: Locale
) -> MoneyParseResult {
    let input = raw.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !input.isEmpty else { return .empty }

    let formatter = NumberFormatter()
    formatter.locale = locale
    formatter.numberStyle = .decimal
    formatter.generatesDecimalNumbers = true

    guard let number = formatter.number(from: input) else {
        return .invalid
    }
    return .valid(number.decimalValue)
}
~~~

Đây là **ví dụ nhập cơ bản**, chưa phải strict parser hoàn chỉnh. **NumberFormatter có thể chấp nhận/diễn giải đầu vào theo những quy tắc mềm của implementation**. Đối với tiền hoặc dữ liệu có rủi ro cao, cần bảo đảm toàn bộ input đã được tiêu thụ, kiểm tra grouping/scale/range, và định nghĩa rõ hành vi với dấu âm, khoảng trắng, chữ số Unicode và ký tự bất thường. Không chỉ dựa vào việc NumberFormatter trả được một number để khẳng định input chắc chắn đúng hợp đồng nghiệp vụ.

### 10.4. Định dạng ngày theo locale và múi giờ

~~~swift
import Foundation

let locale = Locale(identifier: "vi_VN")
let zone = TimeZone(identifier: "Asia/Ho_Chi_Minh")!
let instant = Date(timeIntervalSince1970: 1_788_831_330)

let shown = instant.formatted(
    .dateTime
        .day()
        .month(.wide)
        .year()
        .hour()
        .minute()
        .locale(locale)
        .timeZone(zone)
)
~~~

**Date** biểu diễn một thời điểm tuyệt đối, không “là ngày 8 tháng 9” ở mọi múi giờ. Mã ví dụ sử dụng timestamp hằng để minh họa phép biến đổi theo timezone; không gán một ngày lịch vào Date rồi mặc định tất cả người dùng sẽ thấy cùng ngày.

### 10.5. Date-only và Calendar

Với ngày sinh hoặc ngày kiểm tra không có giờ, nên giữ **các thành phần ngày lịch và calendar contract** thay vì lấy một Date tuyệt đối rồi cắt giờ tùy tiện. Foundation có **Calendar**, **DateComponents**, **TimeZone** và **DateFormatter** để thực hiện chuyển đổi theo ngữ cảnh được chọn.

Nếu một API nhận **“2026-09-08”** theo lịch Gregorian, parse theo **schema cố định** đó. Nếu một UI dùng lịch khác hoặc hệ thống thay đổi timezone, không được âm thầm làm dịch ngày nghiệp vụ. DatePicker có thể mang ý nghĩa chọn ngày hoặc chọn ngày+giờ tùy cấu hình; state owner phải biết đang xử lý loại dữ liệu nào.

## 11. SwiftUI: trường nhập số và chọn ngày

### 11.1. Trạng thái raw text được giữ nguyên khi gõ

~~~swift
import SwiftUI
import Foundation

struct LocalizedQuantityField: View {
    @Environment(\.locale) private var locale
    @State private var rawText = ""
    @State private var errorMessage: String?

    let onCommit: (Decimal) -> Void

    var body: some View {
        VStack(alignment: .leading) {
            TextField("Số lượng", text: $rawText)
                .keyboardType(.decimalPad)

            if let errorMessage {
                Text(errorMessage)
                    .foregroundStyle(.red)
            }

            Button("Áp dụng") {
                switch parseLocalizedDecimal(rawText, locale: locale) {
                case .valid(let value):
                    errorMessage = nil
                    onCommit(value)
                case .empty:
                    errorMessage = "Vui lòng nhập số lượng"
                case .invalid:
                    errorMessage = "Số không đúng định dạng"
                }
            }
        }
    }
}
~~~

Ví dụ phụ thuộc **parseLocalizedDecimal** ở mục 10.3 và chỉ là bản tối giản để minh họa UI state, không chứa validation nghiêm ngặt hay persistence. Khi phát hành, dùng phong cách lỗi accessible, liên kết lỗi với trường, kiểm tra việc đọc lỗi qua VoiceOver và vẫn cho phép nhập bằng bàn phím vật lý/clipboard.

**decimalPad** chỉ gợi ý layout bàn phím trên những thiết bị hỗ trợ; không có nút Submit/Done mặc định trong mọi ngữ cảnh và không bảo đảm keyboard luôn dùng dấu phân cách mong đợi. Với form trên iPad hoặc Mac Catalyst, bàn phím và focus behavior có thể khác.

### 11.2. DatePicker giảm nhập ngày mơ hồ

~~~swift
import SwiftUI

struct InspectionDatePicker: View {
    @State private var selectedDate = Date()

    var body: some View {
        DatePicker(
            "Ngày kiểm tra",
            selection: $selectedDate,
            displayedComponents: .date
        )
    }
}
~~~

Đây là ví dụ **UI chọn ngày**, không là lời khuyên lưu **Date** tuyệt đối cho mọi date-only. Khi người dùng xác nhận, state owner phải chuyển giá trị được chọn thành **ngày lịch theo Calendar/TimeZone hợp đồng** và lưu đúng model nghiệp vụ. Nếu dùng Calendar và múi giờ thiết bị rồi người dùng đổi timezone khi đang nhập, cần kiểm tra lại cách chuyển đổi.

### 11.3. Environment có thể thay đổi khi form đang mở

SwiftUI có thể thay đổi **locale, calendar, timeZone, dynamicTypeSize** theo môi trường và cấu hình. Không nên gán rawText = formattedValue bất cứ khi nào body được đánh giá lại, vì có thể khiến:

- Con trỏ nhảy.
- Người dùng mất phần thập phân đang gõ.
- Một dấu nhóm theo locale cũ bị phân tích sai theo locale mới.
- Số lượng thay đổi dù chưa có sự kiện Commit.

Tách **rawText, inputLocale, parsedValue và displayLocale**. Khi phát hiện thay đổi cài đặt giữa phiên nhập, chọn chính sách rõ: tiếp tục theo locale cũ cho trường đang focused, yêu cầu xác nhận hoặc chuyển từ parsed domain value khi hợp lệ.

## 12. Số điện thoại: vùng, định dạng gọi và E.164

### 12.1. Không có regex ngắn nào bao phủ mọi quốc gia

Số điện thoại có nhiều quy tắc:

- **Mã quốc gia** và **mã vùng**.
- **Số 0 đầu** trong một số định dạng gọi nội địa.
- **Độ dài và prefix hợp lệ** tùy quốc gia, đôi khi thay đổi theo kế hoạch đánh số.
- **Mã máy lẻ/extension** trong môi trường doanh nghiệp.
- Dấu cách, dấu ngoặc và dấu gạch để người dùng dễ đọc.
- Số đặc biệt, tổng đài, mã ngắn hoặc dịch vụ nội bộ có thể không giống số điện thoại cá nhân thông thường.

Không kiểm tra bằng quy tắc đơn giản **“chỉ 10 chữ số”** rồi từ chối số quốc tế; cũng không xóa mọi dấu **+** hay số 0 đầu theo một công thức tự chế.

### 12.2. E.164 là biểu diễn có ngữ cảnh rõ cho số điện thoại quốc tế

Với các số phù hợp, dạng **E.164** có thể được dùng làm biểu diễn chuẩn cho hệ thống liên lạc, ví dụ:

~~~text
Input nội địa minh họa (VN): 0912 345 678
E.164 tương ứng:            +84912345678
~~~

Đây là ví dụ minh họa, không thay thế validation theo dữ liệu đánh số hiện hành. **Không tự bỏ chữ số 0 đầu** cho tất cả quốc gia: cần parser theo quy tắc của quốc gia số điện thoại đó.

E.164 không tự chứa extension hoặc mọi thông tin quay số tại tổng đài. Nếu biểu mẫu cho số doanh nghiệp, nên lưu **number** và **extension** tách biệt cùng quy tắc xử lý.

### 12.3. Android với libphonenumber

Một thư viện chuyên biệt như **libphonenumber** giúp parse/format/validate theo metadata quốc gia. Ví dụ Kotlin:

~~~kotlin
import com.google.i18n.phonenumbers.NumberParseException
import com.google.i18n.phonenumbers.PhoneNumberUtil

fun phoneToE164(
    raw: String,
    regionIso2: String
): String? {
    val util = PhoneNumberUtil.getInstance()
    return try {
        val phone = util.parse(raw, regionIso2)
        if (!util.isValidNumber(phone)) {
            null
        } else {
            util.format(
                phone,
                PhoneNumberUtil.PhoneNumberFormat.E164
            )
        }
    } catch (error: NumberParseException) {
        null
    }
}

val normalized = phoneToE164(
    "0912 345 678",
    "VN"
)
~~~

**libphonenumber là dependency bên ngoài**, không phải API có sẵn ở mọi Android project; cần thêm thư viện đúng phiên bản, cập nhật metadata và kiểm thử chính sách locale/region. Ví dụ ở trên trả **number E.164**, không giữ extension; nếu sản phẩm cần extension, phải trích xuất và quản lý riêng.

### 12.4. UI cần cho phép chọn quốc gia của số điện thoại

Không nhất thiết dùng **Locale.getDefault().country** làm region để parse mọi số nhập. Một người dùng Việt có thể nhập số khách ở Nhật Bản. Hãy cho chọn quốc gia hoặc nhận rõ mã **+country calling code** và xác định fallback khi không có mã quốc gia.

Khi hiển thị:

- Với số quốc tế, có thể format dễ đọc theo mã quốc gia.
- Với số nội địa, chỉ hiển thị định dạng quốc gia khi region thực sự được biết.
- Giữ bản chuẩn cho backend/SMS theo hợp đồng.
- Không dùng format hiển thị có khoảng trắng làm khóa so sánh định danh duy nhất.

### 12.5. Liên hệ không đồng nghĩa được phép truy cập toàn bộ Contacts

Trên Android/iOS, API chọn một liên hệ và API đọc danh bạ rộng có **quyền và phạm vi truy cập khác nhau** tùy phiên bản nền tảng. Chỉ yêu cầu dữ liệu cần cho tính năng, giải thích mục đích, dùng picker hạn chế phạm vi nếu phù hợp và tôn trọng kết quả từ chối.

Không tự động tải danh bạ lên backend chỉ vì người dùng chọn một số để điền vào phiếu. Số liên hệ là **dữ liệu cá nhân**, cần chính sách lưu trữ, logging, chia sẻ và xóa phù hợp.

## 13. Email, tên người, địa chỉ và mã bưu chính

### 13.1. Email không nên bị “chuẩn hóa” quá tay

Email có cú pháp và hành vi xác thực riêng, khác số điện thoại. Một địa chỉ có thể chứa:

- Chữ hoa, chữ thường và các ký tự hợp lệ ở phần local theo quy tắc máy chủ.
- Tên miền quốc tế (IDN) với Unicode hoặc dạng mã hóa phù hợp.
- Dấu cộng trong phần local, chẳng hạn dùng nhãn phân loại thư.
- Những cấu trúc hiếm gặp nhưng được máy chủ hỗ trợ.

**Không tự động xóa dấu cộng, dấu chấm ở local-part hoặc chuyển toàn bộ email về lowercase** rồi coi như định danh ban đầu không thay đổi. Tên miền thường được so sánh không phân biệt hoa/thường theo quy tắc DNS, nhưng **phần local** có hợp đồng khác và có thể được hệ thống nhận thư xử lý đặc thù.

Hành vi tốt hơn:

1. Giữ email người dùng đã nhập, có thể loại bỏ **khoảng trắng đầu/cuối** trong những form có quy tắc đó, với thông báo rõ khi thay đổi.
2. Dùng validator phù hợp với phạm vi sản phẩm, không từ chối tùy tiện mọi ký tự không phải ASCII.
3. Xác minh theo nghiệp vụ, ví dụ gửi email xác nhận khi người dùng cho phép.
4. Không coi việc **đúng cú pháp** là bằng chứng hộp thư tồn tại hoặc chủ sở hữu đã đồng ý nhận tin.
5. Nếu backend dùng email làm khóa định danh, có **chính sách canonicalization nhất quán ở server** và kiểm thử trùng lặp/IDN.

**Regex đơn giản chỉ dùng để phát hiện lỗi thường gặp**, không nên tự tuyên bố bao phủ toàn bộ tiêu chuẩn email. Nếu ứng dụng chỉ hỗ trợ một tập địa chỉ hẹp vì yêu cầu nghiệp vụ, cần nói rõ giới hạn đó với người dùng.

### 13.2. Tên người là dữ liệu văn bản, không phải “họ + tên” cố định

Không nên mặc định:

- Mọi người có đúng **hai thành phần họ và tên**.
- Họ luôn đứng trước hoặc sau tên.
- Tên chỉ chứa ký tự Latin không dấu.
- Ai cũng có middle name, family name hoặc hậu tố.
- Việc đổi thứ tự hiển thị có thể làm bằng cách split một chuỗi theo dấu cách.

Với biểu mẫu liên hệ, một trường **“Tên hiển thị/tên đầy đủ”** có thể phù hợp hơn. Nếu nghiệp vụ thực sự cần tách given/family name (ví dụ hệ thống vé máy bay hoặc giấy tờ), phải có hướng dẫn theo văn bản pháp lý và không tự suy ra từ thứ tự chữ.

**Không loại bỏ dấu tiếng Việt hoặc tự chuẩn hóa Unicode một cách phá hủy** chỉ để dễ tìm kiếm. Có thể tạo một **search key phụ** theo chính sách riêng, trong khi giữ nguyên tên đã xác nhận làm dữ liệu gốc.

### 13.3. Địa chỉ có cấu trúc khác nhau theo quốc gia

| Trường | Vấn đề thường gặp |
| --- | --- |
| Quốc gia | Cần ISO country code có ý nghĩa, không suy ra chỉ từ locale UI |
| Address line | Có thể chứa số nhà, đường, tòa nhà, khu vực với thứ tự khác nhau |
| Thành phố/địa phương | Có những nước có cấu trúc hành chính không giống nhau |
| Bang/tỉnh | Có nơi bắt buộc theo giao hàng, có nơi không |
| Mã bưu chính | Có thể chứa chữ, số, dấu cách, số 0 đầu; một số nơi không dùng |
| Tên người nhận | Có quy tắc thứ tự và cách viết khác nhau |

Một form tốt có thể **thay nhãn, thứ tự và quy tắc bắt buộc** theo quốc gia được người dùng chọn. Không cố ép mọi địa chỉ vào cấu trúc kiểu “State/ZIP” của Mỹ khi dùng tại Việt Nam hoặc Nhật Bản.

### 13.4. Mã bưu chính phải là String

Ví dụ mã bưu chính của một địa chỉ ở Mỹ là **02108**. Nếu parse thành số nguyên, nó trở thành **2108**, mất số 0 đầu.

~~~text
postalCode: "02108"     // đúng: chuỗi định danh
postalCode: 2108        // sai: mất thông tin
~~~

Ở những nước khác, mã có thể chứa chữ hoặc dấu cách, ví dụ cấu trúc mã bưu chính của Anh/Canada. Không dùng bàn phím **NumberPad** hoặc regex chỉ cho chữ số nếu country chưa xác định hoặc quốc gia có mã hỗn hợp.

### 13.5. Formatting địa chỉ khác validation địa chỉ

Một địa chỉ hợp lệ về mặt **đủ trường** chưa chắc giao hàng được. Nghiệp vụ có thể cần:

- Gợi ý địa chỉ từ dịch vụ được phép sử dụng.
- Cho người dùng sửa thủ công.
- Kiểm tra mã quốc gia và mã bưu chính bằng metadata cập nhật.
- Xác thực địa chỉ bằng dịch vụ ngoài khi có đồng ý và chính sách dữ liệu.
- Giữ **bản gốc** người dùng nhập để đối chiếu khi dịch vụ chuẩn hóa đưa ra kết quả khác.

Không tự dịch tên đường hoặc loại bỏ dấu địa phương chỉ để gửi API.

## 14. Unicode, chữ số địa phương, RTL và khả năng tiếp cận

### 14.1. Unicode không phải một danh sách ký tự ASCII mở rộng

Người dùng có thể nhập:

- Chữ số thuộc những hệ chữ số khác Latin.
- Dấu nhóm là **narrow no-break space** hoặc ký tự khoảng trắng đặc thù.
- Tên và địa chỉ dùng nhiều hệ chữ viết.
- Văn bản có tổ hợp dấu Unicode.
- Ký tự đi từ phải sang trái (**RTL**).

Nếu ứng dụng xóa mọi ký tự ngoài **[0-9]** hoặc **[A-Za-z]** ở mọi trường, nó có thể loại bỏ dữ liệu hợp lệ và khiến người dùng ở nhiều locale không thể sử dụng form.

**Không có một bước normalize Unicode phù hợp cho mọi loại dữ liệu.** Với number, dùng parser quốc tế hóa; với tên/địa chỉ, ưu tiên giữ nguyên dữ liệu; với định danh hệ thống, dùng quy tắc canonicalization được định nghĩa bởi schema và backend.

### 14.2. Văn bản hai chiều (bidirectional text)

Khi một giao diện RTL chứa email, mã vận đơn hoặc số điện thoại LTR, thứ tự hiển thị của dấu câu và các đoạn số có thể làm người dùng đọc nhầm.

Các nguyên tắc:

- Dùng **khả năng bidi của framework** và các cơ chế isolation/semantics phù hợp, không tự đảo chuỗi ký tự.
- Chọn hướng bố cục của **nhãn và thành phần UI** theo locale/ngôn ngữ, nhưng không bắt buộc đảo nội dung email hoặc mã máy.
- Tránh nối thủ công một câu RTL với số tiền/số điện thoại mà không xem xét bidi isolation.
- Kiểm tra thứ tự đọc bằng TalkBack/VoiceOver, đặc biệt khi có dấu **+**, **/** hoặc **-**.
- Sử dụng icon điều hướng có khả năng mirror theo platform khi phù hợp; không mirror ảnh sản phẩm hoặc biểu tượng có ý nghĩa cố định tùy tiện.

### 14.3. Hỗ trợ screen reader cho biểu mẫu

Một trường số lượng nên được screen reader đọc kèm **nhãn, đơn vị và lỗi**:

~~~text
"Số lượng vật tư"
"kilôgam"
"Giá trị đang nhập"
"Sai định dạng số, hãy kiểm tra dấu thập phân"
~~~

Không chỉ đổi viền TextField sang màu đỏ. Lỗi phải có **text và semantics** thích hợp, có thể được thông báo bằng công cụ accessibility của nền tảng.

Với tiền:

- Nhãn như **“Chi phí (USD)”** rõ hơn nhãn **“Số tiền”** nếu đơn vị quan trọng.
- Không chỉ đọc ký hiệu **$** khi có thể mơ hồ.
- Hạn chế việc screen reader đọc từng ký tự của một chuỗi tiền tự nối sai.

### 14.4. Chữ lớn và cỡ input

Khi người dùng bật font scaling/Dynamic Type lớn:

- Nhãn, lỗi và giá trị hiển thị phải có khả năng xuống dòng.
- Currency symbol/mã tiền và giá trị cần giữ mối liên hệ thị giác, tránh bị cắt mất.
- Không dùng chiều cao cố định khiến dấu âm hoặc phần lẻ biến mất.
- Nút tăng/giảm số lượng phải có nhãn accessible, vùng chạm đủ lớn.
- Bàn phím mở không được che kết quả validation hoặc nút Lưu.

Định dạng theo locale phải được kiểm thử **cùng với accessibility**, không phải hai mục độc lập.

## 15. Validation: chia thành nhiều lớp có trách nhiệm khác nhau

### 15.1. Bốn lớp kiểm tra

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Syntax/parse** | Chuỗi có thể chuyển thành giá trị typed theo locale đã chọn không? | “1.234,56” theo vi-VN |
| **Field constraint** | Giá trị có nằm trong miền cho phép không? | Số lượng phải lớn hơn 0 và tối đa 100000 |
| **Cross-field/business rule** | Các trường có nhất quán với nhau không? | Tiền tệ được hỗ trợ bởi loại hợp đồng; ngày hẹn không trước ngày kiểm tra |
| **Server/domain validation** | Backend có chấp nhận theo quyền và dữ liệu mới nhất không? | Phiếu đã khóa, số điện thoại đã được xác minh, báo giá vượt hạn mức |

Không trộn tất cả thành một thông báo **“Sai định dạng”**. Nếu số tiền hợp lệ theo locale nhưng vượt hạn mức, phải báo **“Vượt hạn mức”** thay vì gợi ý đổi dấu phẩy.

### 15.2. Trạng thái input cần phân biệt Incomplete và Invalid

Một mô hình:

~~~text
Empty
EditingIncomplete (ví dụ mới nhập dấu âm hoặc dấu thập phân)
ParsedValid(value)
ParsedInvalid(reason)
DomainInvalid(reason)
Committing
Committed
CommitFailed(reason)
~~~

Trong lúc đang gõ, không nhất thiết báo lỗi đỏ ngay mỗi lần chuỗi chưa hoàn chỉnh. Có thể validation theo:

- **On blur**: khi người dùng rời ô.
- **On submit**: khi bấm Lưu/Áp dụng.
- **Live validation nhẹ**: khi giá trị đã đủ thông tin và lỗi có thể khắc phục rõ.

Trạng thái hiển thị validation có thể khác trạng thái **đã phân tích được số**. Ví dụ parser đã tạo BigDecimal nhưng số lượng vượt max; cần báo đúng lỗi miền giá trị.

### 15.3. Backend là chốt chặn dữ liệu không tin cậy

Không tin rằng API chỉ nhận dữ liệu do TextField đã validation tạo ra. Client có thể cũ, bị chỉnh sửa, gửi request offline lâu ngày hoặc có locale khác. Backend cần validation typed theo schema và chính sách nghiệp vụ.

Nhưng **không dùng backend thay toàn bộ UX validation**. Các lỗi phổ biến như thiếu số lượng, ngày không hợp lệ, tiền không có mã currency nên được phát hiện sớm ở client để tiết kiệm thao tác và băng thông.

### 15.4. Không tạo lỗi bảo mật do format dữ liệu

Thông tin liên hệ có thể là dữ liệu nhạy cảm:

- Không log raw số điện thoại/email/địa chỉ hay token tùy tiện trong analytics hoặc error report.
- Không gửi toàn bộ danh bạ chỉ để điền một trường.
- Khi hiển thị dữ liệu liên hệ trong notification/widget, xem xét mức độ tiết lộ trên màn hình khóa.
- Không lưu trường “formatted phone” như bản duy nhất nếu chính sách yêu cầu E.164 + extension.
- Không tự động gọi/sms chỉ vì parse input thành công; hành động liên lạc cần ý định người dùng và quyền phù hợp.

## 16. Dữ liệu ngoại tuyến và khôi phục khi locale thay đổi

### 16.1. Lưu model typed, không lưu chuỗi có dấu phân cách để tính toán

Một bản ghi JSON do backend định nghĩa có thể:

~~~json
{
  "draftId": "EQ-204",
  "quantity": "1234.56",
  "quantityUnit": "kg",
  "unitPrice": {
    "amount": "49.99",
    "currency": "USD"
  },
  "inspectionDate": "2026-09-08",
  "createdAt": "2026-09-08T02:15:30Z",
  "appointment": {
    "localDate": "2026-09-10",
    "localTime": "09:00",
    "timeZone": "Asia/Ho_Chi_Minh"
  },
  "contact": {
    "displayName": "Nguyễn Minh Anh",
    "phoneE164": "+84912345678",
    "phoneExtension": null,
    "countryCode": "VN"
  }
}
~~~

**Đây là schema minh họa**, không phải chuẩn duy nhất. Các trường **quantity** và **amount** dùng chuỗi decimal chuẩn để tránh round-trip sai qua JSON number/Double trong những hệ thống yêu cầu decimal chính xác. Tùy backend và database, có thể dùng kiểu DECIMAL/NUMERIC phù hợp hoặc số nguyên minor units theo hợp đồng.

Không gửi:

~~~json
{
  "quantity": "1.234,56",
  "price": "$49,99",
  "inspectionDate": "08/09/2026"
}
~~~

vào một API **không có schema riêng cho các chuỗi locale này**. Backend không thể suy ra locale chính xác, dấu decimal và ngày/tháng từ chuỗi một cách đáng tin.

### 16.2. Outbox phải giữ giá trị ổn định qua đổi locale

Giả sử kỹ thuật viên nhập **1.234,56** theo vi-VN, lưu local và đưa phiếu vào outbox. Ngày hôm sau app hiển thị bằng en-US:

~~~text
Giá trị domain:       1234.56
Hiển thị vi-VN:       1.234,56
Hiển thị en-US:       1,234.56
Payload backend:      "1234.56"
~~~

**Locale đổi chỉ đổi cách hiển thị**, không làm outbox gửi một giá trị số khác.

Nếu form đang có rawText chưa commit khi locale đổi, không thể chỉ đổi inputLocale và parse lại chuỗi cũ như thể người dùng đã nhập bằng locale mới. Chọn một chiến lược rõ:

1. Giữ **locale của phiên nhập** cho đến khi blur/commit.
2. Nếu parse được số domain, chuyển sang chuỗi theo locale mới khi người dùng đồng ý hoặc khi không còn focused.
3. Nếu chuỗi đang Incomplete/Invalid, giữ nguyên và thông báo phù hợp, không tự diễn giải lại thành số.

### 16.3. Trạng thái lưu phải tách khỏi trạng thái đồng bộ

Một phiếu có thể:

~~~text
Editing: Dirty
Local:   PendingSave
Remote:  NotQueued
~~~

hoặc:

~~~text
Editing: Clean
Local:   Saved(revision=7)
Remote:  PendingSync(revision=7)
~~~

Đã **Saved local** không đồng nghĩa **Synced**; không vì đổi locale mà reset revision hoặc tạo yêu cầu gửi mới. Outbox giữ **operation ID ổn định** để backend nhận diện retry nếu phản hồi bị mất.

### 16.4. Quy trình reload sau process death

~~~mermaid
sequenceDiagram
    participant APP as Android/iOS App
    participant DB as Local repository
    participant LOC as Locale/Timezone hiện hành
    participant UI as Form
    participant API as Backend
    APP->>DB: Đọc draft theo ID
    DB-->>APP: Decimal + currency + date/instant + contact
    APP->>LOC: Lấy locale và timezone theo policy
    LOC-->>APP: Context định dạng
    APP->>UI: Format giá trị typed để hiển thị
    UI->>UI: Raw editing text khi người dùng sửa
    UI->>DB: Commit typed value + revision khi Lưu
    DB-->>UI: Saved hoặc SaveFailed
    Note over APP,API: Outbox xử lý riêng theo chính sách nền tảng
    DB->>API: Gửi schema độc lập locale, operation ID
    API-->>DB: Xác nhận version hoặc lỗi
    DB-->>UI: Trạng thái sync cập nhật
~~~

Sau process death, **ViewModel/@StateObject không còn bảo đảm giữ mọi raw text**. Dữ liệu mà app đã báo **“Đã lưu trên thiết bị”** phải có trong kho bền vững. Cơ chế saved state nhỏ có thể giúp khôi phục phần nhập chưa commit trong những trường hợp nền tảng hỗ trợ, nhưng không thay repository.

### 16.5. Không lưu timezone bằng tên viết tắt

Những ký hiệu như **CST/IST** có thể mơ hồ vì được dùng ở nhiều vùng. Với cuộc hẹn theo địa phương, lưu một **IANA time zone identifier** phù hợp và chính sách DST; với thời điểm đã xảy ra, lưu Instant/UTC. Không dùng offset cố định làm toàn bộ lịch hẹn tương lai nếu khu vực có quy tắc thay đổi theo thời gian.

## 17. Thử nghiệm đổi locale: phải kiểm tra cả giao diện và dữ liệu

Một checklist chỉ gồm “đổi sang tiếng Anh và nhìn màn hình” chưa đủ. Cần xác nhận:

- Giá trị domain không đổi sau mỗi lần format/parse hợp lệ.
- Con trỏ, focus và raw input không bị gián đoạn bất ngờ.
- Form có lỗi khi chuỗi thật sự sai và thông điệp đúng loại lỗi.
- Chuỗi ngày không biến thành ngày khác khi đổi timezone nếu domain là date-only.
- Những cuộc hẹn qua DST được xử lý theo chính sách.
- Mã tiền tệ không tự đổi theo locale và không có rounding ngoài quy định.
- Số liên hệ vẫn có mã quốc gia/extension phù hợp.
- Phiếu offline không đổi revision hay tạo request duplicate do re-render.

### 17.1. Ma trận test

| ID | Dữ liệu/điều kiện | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| LOC-01 | 1234.56, vi-VN | Hiển thị số | Dấu nhóm/thập phân theo runtime locale, giá trị không đổi |
| LOC-02 | 1234.56, en-US | Hiển thị số | Không dùng cứng dấu của vi-VN |
| LOC-03 | Locale dùng khoảng trắng nhóm | Copy/paste số | Parser xử lý theo policy, không chỉ xóa space ASCII |
| LOC-04 | Người dùng gõ dấu âm | Chưa hoàn tất input | Không tự sửa thành 0 hoặc giật con trỏ |
| LOC-05 | Người dùng nhập “1,” theo locale phù hợp | Gõ tiếp phần lẻ | Cho phép trạng thái Incomplete |
| LOC-06 | Input có rác sau số | Parse | Không chấp nhận một phần chuỗi là thành công |
| LOC-07 | Số lượng âm khi domain không cho phép | Submit | Domain validation báo lỗi giá trị |
| LOC-08 | 49.99 USD ở vi-VN | Hiển thị tiền | Vẫn USD, không tự chuyển VND |
| LOC-09 | VND/JPY/USD | Định dạng tiền | Fraction digits theo currency/policy, không cứng 2 |
| LOC-10 | Tính 0.1 + 0.2 trong phép tính tiền | Đối soát | Dùng decimal/minor units, không so sánh Double trực tiếp |
| LOC-11 | Ngày 01/02/2026 | Nhập bằng form dd/MM/uuuu | Hiểu là 1 tháng 2, không mơ hồ |
| LOC-12 | Ngày 29/02/2025 | Parse strict Gregorian | Từ chối ngày không tồn tại |
| LOC-13 | Date-only đã lưu | Đổi timezone | Không làm lệch ngày nghiệp vụ |
| LOC-14 | Instant đã lưu | Đổi timezone | Cùng instant, chuỗi local time đổi phù hợp |
| LOC-15 | Giờ hẹn DST gap | Chọn giờ không tồn tại | Báo cần chọn giờ hợp lệ |
| LOC-16 | Giờ hẹn DST overlap | Chọn giờ lặp | Chính sách chọn offset rõ |
| LOC-17 | Input vi-VN đang focused | Đổi app locale sang en-US | Không parse lại raw text sai ngữ nghĩa |
| LOC-18 | Số VN dạng nội địa | Chọn region VN và parse | Tạo E.164 theo metadata khi hợp lệ |
| LOC-19 | Số nước khác | Locale UI vi-VN, region liên hệ khác | Không áp mã +84 tùy tiện |
| LOC-20 | Số có extension | Save/restore | Không làm mất extension |
| LOC-21 | Email có dấu + | Nhập/submit | Không xóa dấu + hoặc chuẩn hóa local-part tùy tiện |
| LOC-22 | Tên Unicode có dấu | Lưu/đọc | Không xóa dấu tiếng Việt |
| LOC-23 | Mã bưu chính “02108” | Save/restore | Giữ số 0 đầu |
| LOC-24 | Địa chỉ quốc gia khác | Đổi country | Trường/nhãn/validation theo quy tắc đã định |
| LOC-25 | RTL + số điện thoại | VoiceOver/TalkBack | Đọc đúng thứ tự, không đảo số |
| LOC-26 | Chữ lớn, nhãn tiền dài | Mở form | Không cắt nhãn, còn bấm Lưu được |
| LOC-27 | LocalSaved/PendingSync | Đổi locale rồi mở lại | Giá trị không đổi, không tự Synced |
| LOC-28 | App bị kết thúc sau commit | Khởi chạy lại | Dữ liệu typed và mã currency còn |
| LOC-29 | Mạng mất sau server commit | Retry | Idempotency không tạo phiếu trùng |
| LOC-30 | Quyền liên hệ bị từ chối | Mở form | Có nhập thủ công, không crash |

### 17.2. Kiểm tra đa nền tảng không chỉ dựa trên screenshot

Android:

- Test Kotlin formatter/parser dưới nhiều Locale, kiểm tra phiên bản API và desugaring.
- Kiểm tra bàn phím mềm, bàn phím vật lý, paste, Unicode, font scale, TalkBack.
- Test Activity recreation và process restart với bản ghi đã commit.

iOS:

- Test FormatStyle/NumberFormatter với locale khác nhau, DatePicker và Calendar/TimeZone.
- Test Dynamic Type, VoiceOver, iPad keyboard/trackpad và thao tác trong SwiftUI sheet.
- Test app/scene background và khôi phục bản nháp từ kho local.

Backend:

- Đối soát decimal string/minor units và currency code.
- Kiểm tra date-only, instant, timezone ID và dữ liệu liên hệ sau round-trip.
- Test client cũ gửi dữ liệu không hợp lệ, retry/outbox và quyền thay đổi.

### 17.3. Kiểm thử property-based có giá trị

Với một tập số Decimal hợp lệ và locale được hỗ trợ, định nghĩa phép thử:

~~~text
value = generated domain Decimal
display = format(value, locale, displayPolicy)
parsed = parse(display, locale)

Expected:
  nếu displayPolicy làm tròn:
      parsed == expectedRounded(value)
  nếu displayPolicy giữ đủ độ chính xác:
      parsed == value
~~~

**Không đòi round-trip chính xác một số có 6 chữ số lẻ qua formatter chỉ hiển thị 2 chữ số lẻ**. Khi đó phần còn lại đã bị cố ý làm tròn trong chuỗi display; test phải so với giá trị được làm tròn kỳ vọng, không dùng sai test để kết luận parser lỗi.

Với ngày tháng, test cả **leap day**, **cuối tháng**, **đổi năm**, **DST gap/overlap** và thay đổi múi giờ. Với thông tin liên hệ, test số nước khác, IDN/email, mã bưu chính chứa chữ/số 0 đầu và dữ liệu Unicode có dấu.

## 18. Những sai lầm thường gặp

**“Locale tiếng Việt nghĩa là thời gian ở Việt Nam.”** Sai. Language/locale và timezone là những giá trị riêng.

**“Locale thiết bị quyết định loại tiền giao dịch.”** Sai. Giao dịch 49.99 USD vẫn là USD khi hiển thị bằng vi-VN.

**“Muốn parse số chỉ cần xóa dấu phẩy và dấu chấm.”** Sai. Dấu nhóm và dấu thập phân có nghĩa khác nhau theo locale.

**“Dấu cách nhóm luôn là ASCII space.”** Sai. Runtime có thể sử dụng non-breaking/narrow no-break spaces.

**“Chỉ nhận chữ số [0-9] là quốc tế hóa.”** Sai. Có các hệ chữ số khác, và mỗi trường có quy tắc riêng.

**“Bàn phím Decimal chỉ cho phép số hợp lệ.”** Sai. Nó chỉ gợi ý bàn phím, không thay parser, paste hay validation.

**“Format lại TextField sau từng phím sẽ luôn giúp input sạch.”** Sai. Con trỏ có thể nhảy và chuỗi nhập dở bị hỏng.

**“Số tiền có thể lưu bằng Double vì chỉ có hai chữ số lẻ.”** Sai. Tiền cần quy tắc decimal/minor units và làm tròn theo nghiệp vụ; không phải tiền nào cũng có hai chữ số lẻ.

**“Đổi formatter.currency tự động giải quyết mọi precision/rounding policy.”** Không nên giả định. Cần xác định chính sách và kiểm tra kết quả.

**“$ luôn có nghĩa USD.”** Sai. Ký hiệu có thể mơ hồ; mã tiền tệ mang nghĩa rõ hơn.

**“Ngày không có giờ nên lưu 00:00 UTC.”** Sai trong nhiều trường hợp; một ngày lịch và instant khác bản chất.

**“01/02/2026 chỉ có một cách hiểu.”** Sai. Phải có locale/pattern rõ hoặc dùng date picker.

**“Lưu offset +01:00 là đủ cho mọi cuộc hẹn tại Paris.”** Không phù hợp khi DST/quy tắc múi giờ có thể thay đổi; nên lưu zone ID theo hợp đồng.

**“Local date-time luôn tương ứng một instant.”** Sai tại DST gap/overlap ở những khu vực áp dụng.

**“Mọi số điện thoại nội địa đều có 10 chữ số và bắt đầu bằng 0.”** Sai. Quy tắc thuộc từng nước và thay đổi theo thời gian.

**“Đổi locale UI là biết quốc gia số điện thoại.”** Sai. Người dùng có thể nhập số của khách ở nước khác.

**“Cứ bỏ số 0 đầu là chuẩn E.164.”** Sai. Cần metadata của quốc gia; không tự cắt số.

**“Địa chỉ email nên lower-case toàn bộ.”** Không an toàn nếu chưa xác định hợp đồng local-part/server.

**“Tên người có thể bỏ dấu để lưu cho đồng nhất.”** Sai. Làm mất dữ liệu tên gốc và có thể sai với giấy tờ.

**“Mã bưu chính là một số nguyên.”** Sai. Nó là định danh dạng chuỗi, có thể có số 0 đầu hoặc chữ.

**“Đã parse được input là đã hợp lệ về nghiệp vụ.”** Sai. Parse, field constraints, cross-field rules và backend validation phải được phân biệt.

**“Đã lưu text đã format thì backend sẽ hiểu.”** Sai nếu không có schema locale rõ. Cần lưu/gửi giá trị chuẩn.

**“Đã enqueue khi online là đã Synced.”** Sai. Chỉ xác nhận backend mới chứng minh yêu cầu đã được chấp nhận.

**“Đổi locale phải parse lại mọi rawText ngay.”** Sai. Chuỗi đang nhập có thể mang cú pháp locale cũ; phải có chính sách bảo vệ.

## 19. Quy trình thiết kế một biểu mẫu đa locale

1. **Liệt kê field và ngữ nghĩa:** quantity, amount+currency, date-only, timestamp, appointment, phone+region, email, address và postal code.
2. **Chọn domain type** cho từng trường, tránh biến mọi thứ thành String hoặc Double.
3. **Xác định schema API/local database** độc lập format UI: decimal string hoặc minor units, ISO date, instant, zone ID, phone E.164 khi phù hợp.
4. **Xác định nguồn locale/timezone/currency** từ thiết bị, cài đặt người dùng, tài khoản và dữ liệu nghiệp vụ; tránh suy ra tất cả từ một locale.
5. **Tạo formatter cho màn hình đọc** theo context; dữ liệu chuẩn không đổi khi locale thay đổi.
6. **Tạo parser cho màn hình nhập**, quy định inputLocale, trạng thái chưa hoàn chỉnh, full-consumption validation và thông báo lỗi.
7. **Đặt domain constraints**: range/scale/rounding, ngày có tồn tại, lịch hẹn DST, quyền thay đổi, email/địa chỉ theo hợp đồng.
8. **Dùng SDK gốc đúng mục đích:** NumberFormat/DateTimeFormatter/BigDecimal, Foundation FormatStyle/DateFormatter/Decimal, phone library có metadata cập nhật.
9. **Thiết kế cho accessibility**: chữ lớn, screen reader, bàn phím và bidi/RTL.
10. **Lưu nháp bền vững**, tách local Saved khỏi server Synced, dùng outbox/idempotency cho offline.
11. **Kiểm thử cả vòng đời**: đổi ngôn ngữ/vùng/timezone trong phiên, app background, process restart, thiết bị thật.
12. **Đối soát dữ liệu backend** và giữ test regression cho những ví dụ gây lỗi thực tế.

### Checklist trước khi merge

- [ ] Đã phân biệt locale, region, timezone, calendar, currency và country code liên hệ.
- [ ] Dữ liệu tiền dùng Decimal/BigDecimal hoặc minor units đúng hợp đồng.
- [ ] Formatter không làm thay đổi giá trị domain khi đổi locale.
- [ ] Parser kiểm tra toàn input và domain constraints phù hợp.
- [ ] Không format lại TextField theo mỗi ký tự khiến mất con trỏ hoặc dấu thập phân đang nhập.
- [ ] Không mặc định mọi loại tiền có hai chữ số lẻ.
- [ ] Date-only không bị biến thành timestamp UTC sai nghĩa.
- [ ] Instant được hiển thị theo timezone đã chọn, không chỉ locale.
- [ ] Cuộc hẹn có zone ID và policy DST.
- [ ] Số điện thoại được parse theo region/metadata, giữ extension nếu cần.
- [ ] Email, tên Unicode và địa chỉ không bị normalize phá hủy.
- [ ] Postal code là chuỗi.
- [ ] RTL, font lớn và VoiceOver/TalkBack được thử với dữ liệu có dấu và ký hiệu.
- [ ] Dữ liệu contact không bị log/đồng bộ quá phạm vi được phép.
- [ ] Lưu offline giữ giá trị chuẩn, revision/outbox không bị ảnh hưởng bởi đổi locale.
- [ ] UI chỉ báo Saved/Synced khi có kết quả xác nhận đúng.
- [ ] Có test cho lỗi parse, DST, precision, process restart và locale change.

## 20. Bài tập thực hành

### Bài tập 1 — Số 1.234,56 được hiểu thế nào?

Người dùng đang nhập số lượng bằng locale **vi-VN**, thấy **1.234,56**. Hãy mô tả:

1. Giá trị decimal cần có trong domain.
2. Cách hiển thị tương ứng nếu chuyển sang **en-US** theo quy tắc thông dụng.
3. Vì sao không thể parse bằng cách xóa tất cả dấu chấm và dấu phẩy.
4. Cách xử lý nếu người dùng đang focused và chỉ mới nhập **“1,”**.

### Bài tập 2 — Báo giá đa tiền tệ

Một phiếu có:

~~~text
quantity = 3
unitPrice.amount = "12.3456"
unitPrice.currency = "USD"
displayLocale = "vi-VN"
~~~

Hãy nêu:

1. Vì sao không thể xác định thành tiền cuối chỉ bằng formatter.
2. Những quy tắc làm tròn nào cần backend và client thống nhất.
3. Đổi locale sang en-US có được đổi giá trị tiền hay currency không?
4. Khi nào nên hiển thị **USD** thay vì chỉ ký hiệu **$**?

### Bài tập 3 — Ngày lịch và instant

Biểu mẫu có **inspectionDate="2026-09-08"** và **createdAt="2026-09-08T02:15:30Z"**. Người dùng chuyển múi giờ.

Hãy giải thích trường nào có thể đổi cách hiển thị ngày/giờ, trường nào phải giữ nguyên ngày trên lịch và tại sao.

### Bài tập 4 — Cuộc hẹn vào ngày chuyển giờ

Một địa điểm thuộc múi giờ có DST và người dùng đặt hẹn **02:30** vào ngày đồng hồ tiến lên. API chỉ nhận localDate, localTime và timeZone. Hãy mô tả các bước validation, trường hợp giờ không tồn tại và việc backend cần lưu/đối soát thế nào.

### Bài tập 5 — Số điện thoại quốc tế

Ứng dụng tiếng Việt nhận một số dạng nội địa của khách ở nước khác, không có ký hiệu **+**. Lập trình viên luôn ghép **+84** rồi bỏ số 0 đầu.

Hãy chỉ ra lỗi và đề xuất giao diện lựa chọn quốc gia, parser và cấu trúc lưu số + extension.

### Bài tập 6 — Tên, email và mã bưu chính

Một hồ sơ liên hệ có:

~~~text
displayName = "Nguyễn Minh Anh"
email = "Minh.Anh+work@Example.COM"
postalCode = "02108"
countryCode = "US"
~~~

Chỉ ra ít nhất bốn thao tác normalize có thể làm sai dữ liệu, và đề xuất chính sách bảo tồn dữ liệu gốc.

### Bài tập 7 — Android parser

Thiết kế test cho **parseDecimalInput**: chuỗi rỗng, chuỗi hợp lệ theo vi-VN, chuỗi còn một dấu thập phân, chuỗi có ký tự lạ ở cuối và số vượt giới hạn doanh nghiệp. Kết quả nào là lỗi parse, kết quả nào là lỗi domain?

### Bài tập 8 — SwiftUI cursor jump

Một TextField SwiftUI format lại **rawText** thành chuỗi currency mỗi lần onChange. Người dùng không thể nhập phần lẻ và con trỏ liên tục nhảy về cuối. Hãy viết lại thiết kế state theo rawText, inputLocale, parsedValue và displayValue.

### Bài tập 9 — Đổi locale khi offline

Một phiếu đã lưu **quantity=1234.56**, **unitPrice=49.99 USD** và **inspectionDate=2026-09-08**, đang chờ gửi. Khi locale đổi từ vi-VN sang en-US, UI gọi API lưu lại vì chuỗi hiển thị khác.

Đây là lỗi gì? Hãy mô tả cách tránh thay đổi revision/outbox và xây một test chứng minh dữ liệu backend không đổi.

### Bài tập 10 — Thiết kế ma trận QA

Hãy chọn ít nhất tám tổ hợp kiểm thử gồm: locale vi-VN/en-US/fr-FR, timezone khác nhau, chữ số Unicode, số âm/phần trăm, USD/JPY/VND, ngày nhuận, DST, điện thoại có extension, postal code 0 đầu, RTL, VoiceOver/TalkBack, bàn phím và process restart. Với mỗi tổ hợp nêu điều kiện PASS có thể kiểm chứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Domain là decimal **1234.56**. Chuỗi en-US thường là **1,234.56**. Xóa toàn bộ dấu phân cách thành **123456** làm sai số. Chuỗi “1,” khi còn focused phải được giữ như editing text chưa hoàn chỉnh, không tự format thành 1 hoặc 0.

**Bài 2:** Nhân số lượng 3 với đơn giá 12.3456 cho giá trị trung gian **37.0368 USD** trước chính sách làm tròn. Thành tiền cuối phụ thuộc quy định làm tròn đơn giá hay dòng hàng và rounding mode. Locale không đổi amount/currency; dùng mã USD khi ký hiệu $ có thể mơ hồ.

**Bài 3:** inspectionDate là ngày lịch nên vẫn là **2026-09-08**. createdAt là instant tuyệt đối nên cùng một mốc thời gian có thể hiển thị giờ/ngày địa phương khác nhau khi timezone đổi; giá trị instant không thay.

**Bài 4:** Chọn zone ID theo địa điểm, kiểm tra valid offsets của localDateTime. Nếu giờ không tồn tại, yêu cầu chọn giờ hợp lệ; nếu trùng, cần policy chọn offset. Backend lưu ngữ nghĩa cuộc hẹn và tạo instant đúng lúc theo hợp đồng, không tự gắn offset cố định.

**Bài 5:** Locale UI không phải quốc gia số điện thoại. Cho chọn country/region, dùng parser với metadata (ví dụ libphonenumber), lưu E.164 khi phù hợp cùng extension riêng; không tự bỏ số 0 đầu.

**Bài 6:** Không bỏ dấu tên Việt, không xóa dấu + hoặc dấu chấm của email local-part tùy tiện, không lower-case toàn bộ email khi chưa có canonicalization contract, không chuyển postalCode sang Int khiến mất 0 đầu. Giữ bản gốc và search/canonical key phụ khi có quy tắc.

**Bài 7:** Chuỗi rỗng trả Empty. Chuỗi hợp lệ trả Valid(BigDecimal). Chuỗi chưa hoàn chỉnh có thể được UI phân loại Incomplete trước khi commit. Chuỗi có rác ở cuối phải bị parser đầy đủ từ chối. Số vượt max parse hợp lệ nhưng thất bại ở domain validation.

**Bài 8:** Raw text được giữ nguyên trong lúc nhập; inputLocale được chốt cho phiên nhập. Parse khi người dùng submit/blur, chỉ chuyển sang formatted display sau khi có giá trị typed hợp lệ. Trạng thái cursor/selection được quản lý theo API TextField phù hợp, không nối tiền tệ ngay mỗi lần gõ.

**Bài 9:** Lỗi trộn presentation với domain event. Locale change chỉ định dạng lại từ giá trị typed đã lưu; không đổi revision, không ghi outbox và không gửi request nghiệp vụ. Test so sánh payload trước/sau đổi locale và số request enqueue phải không tăng.

**Bài 10:** Test cả số, tiền, ngày, phone/email/address, bidi/accessibility, state và offline. PASS khi giá trị typed không đổi, validation đúng ngữ cảnh, không mất số 0 đầu/extension, không dịch ngày lịch, UI không cắt chữ và backend không nhận dữ liệu khác do đổi locale.

</details>

## Tổng kết

**Định dạng theo locale không được biến thành quy tắc lưu trữ nghiệp vụ.** Số lượng nên được quản lý bằng kiểu số thích hợp; **tiền** cần Decimal/BigDecimal hoặc minor units đi cùng mã tiền tệ và chính sách làm tròn; **date-only** khác **instant**, còn cuộc hẹn địa phương cần timezone ID và cách xử lý DST rõ ràng. Số điện thoại, email, tên và địa chỉ phải được xử lý theo **quốc gia, metadata và tiêu chuẩn của từng loại dữ liệu**, không áp quy tắc của một locale lên mọi người dùng. Trên Android và iOS, formatter/parser của nền tảng cùng state owner giúp giữ ranh giới **raw input → typed value → local commit → formatted display**; accessibility và Unicode phải được tính tới từ đầu. Khi ứng dụng làm việc ngoại tuyến, **thay đổi locale chỉ đổi cách hiển thị, không đổi giá trị đã lưu, revision hoặc trạng thái đồng bộ**. Một biểu mẫu quốc tế hóa đáng tin phải vừa dễ nhập, vừa giữ dữ liệu chính xác qua thay đổi thiết bị, vùng, ngôn ngữ và vòng đời ứng dụng.
