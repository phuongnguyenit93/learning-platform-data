# Định dạng ngày giờ, số, tiền tệ và đơn vị đo

## Mục tiêu học tập

Trong chương **Quốc tế hóa** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS cần hiển thị dữ liệu đúng với ngôn ngữ, vùng, hệ lịch, múi giờ, đơn vị và tiền tệ người dùng — **nhưng không được làm biến đổi ý nghĩa dữ liệu nghiệp vụ**. Một phiếu kiểm tra được lưu offline hôm nay ở Việt Nam phải vẫn biểu diễn cùng một thời điểm, áp suất và số tiền khi mở lại trên iPad đặt tiếng Pháp ở Canada, kể cả sau khi app bị kết thúc hoặc người dùng đổi cài đặt hệ thống.

Sau bài này, bạn có thể:

1. Phân biệt **localization/i18n**, `Locale`, language/script/region, `ZoneId`/`TimeZone`, calendar, hour cycle, numbering system, currency code và measurement preferences; không suy tất cả từ một quốc gia.
2. Chọn representation thích hợp cho **instant**, **local date**, **wall-clock time**, **recurring schedule**, timestamp API và thời gian lưu offline.
3. Dùng **`java.time`/`DateTimeFormatter`, Android ICU/`NumberFormat`** và **Swift `Foundation Date.FormatStyle`/`DateFormatter`/`Decimal.FormatStyle`/`Measurement`** để format theo locale.
4. Định dạng số nguyên, thập phân, phần trăm và tiền tệ với dấu phân cách/grouping/decimal digits/rounding phù hợp, **không** dùng binary floating point cho business money.
5. Thiết kế parser cho input theo locale, xử lý dấu phân cách mơ hồ, số âm, ký tự Unicode/không phá dữ liệu khi đổi locale.
6. Quy đổi đơn vị dài, khối lượng, nhiệt độ, vận tốc và áp suất theo **quantity + unit dimension + conversion rule**, không biến đổi số trước rồi bỏ quên đơn vị.
7. Nhận diện **DST gap/fold**, vùng múi giờ IANA, giờ 12/24, calendar phi Gregorian, RTL và các trường hợp cần nhãn múi giờ rõ.
8. Bảo toàn dữ liệu trong Room/SwiftData/Core Data/backend, form nhập, foreground/background workers và ứng dụng hoạt động ngoại tuyến.
9. Viết các ca kiểm thử tự động/manual về locale, zone, unit, currency, accessibility và khả năng nâng cấp iOS/Android.
10. Phân tích sự cố và chứng minh **formatting là bước trình bày, không phải cách mã hóa dữ liệu gốc**.

**Phạm vi:** Bài tập trung trực tiếp vào *định dạng ngày giờ, số, tiền tệ và đơn vị đo* trên Android/iOS, có bối cảnh SDK native, vòng đời, lưu offline, quyền và backend API. Ví dụ sử dụng giả lập ứng dụng **Field Inspection**; tên người dùng, mã phiếu, khoản tiền, thiết bị, thời điểm và phiên bản SDK đều là **dữ liệu minh họa**, không phải sản phẩm thật. `SPECIAL_NOTE` của nhiệm vụ rỗng. Kết quả render có thể khác chút ít theo **OS, ICU/CLDR version, cài đặt vùng của người dùng**; trong tests ưu tiên so **giá trị và tính chất phải đúng** thay vì hardcode mọi dấu cách/viết tắt.

## 1. Quốc tế hóa là bảo toàn ngữ nghĩa trước khi làm đẹp giao diện

### 1.1. Một giá trị, nhiều cách nhìn

Giả sử backend lưu áp suất `123.45 kPa`, timestamp `2026-12-15T08:30:00Z` và khoản thu `1234567 VND`. Một người Việt tại TP.HCM, một người Mỹ tại San Francisco và một người Pháp tại Paris có thể nhìn thấy:

| Dữ liệu | Quan sát theo locale/zone | Điều không thay đổi |
| --- | --- | --- |
| Instant UTC | Hiển thị giờ địa phương khác nhau | Cùng một mốc UTC |
| 123.45 kPa | Dấu thập phân, nhóm số, unit label khác | Cùng đại lượng vật lý |
| 1.234.567 VND | Ký hiệu ₫, VND, khoảng trắng, hướng đặt khác | Cùng currency code/giá trị |
| 0.125 ratio | 12,5% hoặc 12.5% | Fraction thực = 0.125 |
| Ngày 2026-12-15 | Thứ tự ngày/tháng/năm, lịch khác | Cùng ngày theo domain contract |

**Các chuỗi hiển thị chỉ là ví dụ:** cần formatter có locale chính xác trên thiết bị để biết thứ tự, spacing và kiểu số thực.

### 1.2. Ký hiệu không quyết định ý nghĩa

Chuỗi `1.234` có thể là **một nghìn hai trăm ba mươi bốn** hoặc **một phẩy hai ba bốn**, tùy locale và bối cảnh. `03/04/2026` có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3. `$100` có thể là USD, CAD, AUD…; `5 m` có thể là **5 mét**, không phải phút. Vì vậy không thể đọc giá trị nghiệp vụ từ raw display text mà không có **ngữ cảnh định dạng và canonical type**.

### 1.3. Bốn lớp phải phân tách

1. **Domain model:** `Instant`, `LocalDate`, `Money(amount, currency)`, `Quantity(value, unit)`.
2. **Storage/wire:** timestamp theo RFC 3339 với offset, ngày ISO date-only, số decimal canonical và unit/currency codes.
3. **Presentation:** formatter lấy locale, zone, calendar, unit preference và rounding policy.
4. **Input parsing:** nhận chuỗi user nhập theo locale **của control đó**, validate và chuyển về domain model; báo lỗi có thể hiểu.

### 1.4. Bản chất của lỗi quốc tế hóa

Lỗi nhỏ: ngày hiển thị “December” trên màn tiếng Việt. Lỗi nặng: `1,5` bị parse thành `15` dẫn tới sai áp suất. Lỗi nghiêm trọng: một phiên họp 01:30 tại New York bị gán sai ngày vì DST; hệ thống chuyển tiền thiếu 100 lần do decimal/currency fraction digits bị hiểu sai.

### 1.5. Điều gì không phải localization?

**Chuyển đổi tiền tệ** là tác vụ tài chính sử dụng tỷ giá, phí và thời điểm, **không** phải định dạng dấu phẩy/đơn vị. **Chuyển đổi độ C ↔ độ F** là phép đổi giá trị có thứ nguyên; **định dạng °C/°F** mới là bước trình bày. **Thay đổi timezone** có thể thay biểu diễn instant nhưng không nên thay mốc lịch sử.

### 1.6. Một luật kiến trúc

Không lưu vào cơ sở dữ liệu các chuỗi như `"15/12/2026 15:30"`, `"1.234,5"`, `"1.234.567 ₫"` hay `"68 °F"` để làm **nguồn sự thật**. Nếu cần lưu nhãn đã render cho audit/PDF, vẫn phải giữ trường canonical và metadata locale/formatter version để có thể kiểm lại.

## 2. Tình huống xuyên suốt: ứng dụng Field Inspection

### 2.1. Người dùng và bối cảnh

Ứng dụng **Field Inspection** ghi phiếu kiểm tra máy móc, chạy native Android Kotlin + Room, iOS SwiftUI + SwiftData/Core Data, có ảnh/địa điểm nếu được cấp quyền, lưu offline và đồng bộ qua API. Người dùng U7 tạo phiếu **INSP-0204** ở Việt Nam rồi một đồng nghiệp U8 mở trên máy iPad chọn tiếng Anh vùng Mỹ. Cả hai phải xem **cùng dữ liệu gốc** dù cách biểu diễn khác.

### 2.2. Bộ dữ liệu thử thống nhất

| Trường | Canonical value | Type/semantics |
| --- | --- | --- |
| `inspection_id` | INSP-0204 | ID opaque |
| `captured_at` | `2026-12-15T08:30:00Z` | Instant UTC |
| `inspection_date` | `2026-12-15` | Local date theo domain |
| `site_zone_id` | `Asia/Ho_Chi_Minh` | IANA time zone |
| `pressure` | `123.45` | Decimal kPa |
| `temperature` | `20.0` | Decimal °C, canonical |
| `distance` | `1200` | Decimal meter |
| `inspection_fee` | `1250000` | Amount in VND |
| `discount_fraction` | `0.125` | Ratio 0..1 |
| `draft_revision` | 7 | Backend version |
| `sync_status` | PENDING_SYNC | Domain state |

`captured_at` là đúng **15:30 ngày 15/12/2026** ở vùng `Asia/Ho_Chi_Minh` trong ví dụ vì offset ở ngày này là UTC+07:00; **không** nên lưu `"15:30"` như instant độc lập. Đừng cộng các con số trong các bài tập độc lập vào fixture này.

### 2.3. Các profile trình bày

| Profile | Language/region | Zone trình bày | Đồng tiền nghiệp vụ | Đơn vị muốn xem |
| --- | --- | --- | --- | --- |
| U7 Android | `vi-VN` | `Asia/Ho_Chi_Minh` | VND | °C, km, kPa |
| U8 iPad | `en-US` | `America/Los_Angeles` | VND | °F, mi, psi |
| QA France | `fr-FR` | `Europe/Paris` | VND | °C, km, kPa |
| QA Arabic | `ar-EG` | `Africa/Cairo` | VND | tùy cài đặt |

Đây là **profile kiểm thử**, không phải quy tắc “mọi người Mỹ dùng °F, mọi người Việt dùng °C”. User preference, thiết bị và domain safety có quyền ưu tiên theo product policy.

### 2.4. Bất biến phải giữ

~~~text
FMT-01: UTC instant stays 2026-12-15T08:30:00Z.
FMT-02: Canonical pressure stays 123.45 kPa.
FMT-03: Currency stays VND; locale does not auto-convert to USD.
FMT-04: Discount fraction stays 0.125.
FMT-05: User-edited units convert back to canonical correctly.
FMT-06: Changing locale does not mutate stored Room/SwiftData data.
FMT-07: Outbox retry uses canonical values, not formatted strings.
FMT-08: Account switch U7->U8 does not leak previous preferences/data.
FMT-09: Date-only does not turn into instant at UTC midnight silently.
FMT-10: Rounding/display cannot change authoritative amount silently.
~~~

### 2.5. Các lớp trong ứng dụng

~~~mermaid
flowchart LR
    API["Backend canonical data"] --> MODEL["Typed domain model"]
    DB["Room / SwiftData offline store"] <--> MODEL
    MODEL --> FMT["Locale & timezone & unit formatter"]
    PREF["App language / region / user units"] --> FMT
    FMT --> UI["Localized UI / accessibility"]
    UI --> INPUT["Locale-aware validated input"]
    INPUT --> MODEL
    MODEL --> OUT["Durable outbox / API JSON"]
~~~

**Quan trọng:** Mũi tên từ `UI` quay lại model phải qua **validated parser/converter**; đừng đọc chuỗi đã format rồi đẩy nguyên chuỗi vào API/Room.

### 2.6. Hai loại màn hình đặc biệt

Màn **phiếu kiểm tra** cho phép user nhập áp suất/chiều dài và xem thời gian; yêu cầu độ chính xác/đơn vị rõ để tránh sai máy móc. Màn **thanh toán** cho phép xem tiền và khoản giảm giá; yêu cầu currency code đúng, rounding nhất quán với backend/Store, không tự biến VND thành USD vì iPad dùng `en-US`.

## 3. Locale, ngôn ngữ, vùng, lịch, múi giờ và preference: sáu biến khác nhau

### 3.1. Locale là gì?

`Locale` diễn tả quy ước ngôn ngữ/văn hóa/region ở mức phù hợp: tên tháng, cách nhóm số, decimal separator, hệ chữ số, ngày trong tuần và nhiều defaults. BCP 47 language tags như `vi-VN`, `en-US`, `fr-CA`, `ar-EG` chứa language/region và có thể script/extensions. `en-US` **không** chính là mã múi giờ, tiền tệ giao dịch hoặc loại đơn vị một cá nhân muốn dùng.

### 3.2. Ngôn ngữ app khác region của máy

Một người dùng Android đặt **app language = tiếng Việt** trong cài đặt ứng dụng nhưng máy có **region = US** và **time zone = Los Angeles**. App labels nên theo language đã chọn, song số, tiền và đơn vị có thể theo region hoặc lựa chọn cá nhân tùy chính sách sản phẩm. **Không** lấy `Locale.getDefault()` bất kể tình huống và coi đó chắc chắn là locale mà resource app đang sử dụng.

### 3.3. Time zone là quy tắc thời gian

`Asia/Ho_Chi_Minh` hay `America/New_York` là IANA zone IDs chứa lịch sử/quy tắc offset. `+07:00` chỉ là offset cố định; không thay IANA zone trong lịch hẹn tương lai có DST/rule changes. Locale `en-US` không có nghĩa time zone `America/New_York` — Hoa Kỳ có nhiều múi giờ.

### 3.4. Calendar và numbering system

Một locale có thể chọn Gregorian, Buddhist, Islamic, Hebrew... và hệ chữ số Latin/Arabic-Indic tùy user preferences và extension. Nếu backend/business dùng ISO/Gregorian `LocalDate`, ứng dụng phải biết **ngày này được định nghĩa dưới lịch nào**; formatter có thể hiển thị lịch khác, nhưng không được lặng lẽ đổi năm và gửi nó trở lại như Gregorian.

### 3.5. Currency code là dữ liệu nghiệp vụ

Giá bán `1250000 VND` vẫn là **VND** trên máy en-US. `Locale` có thể quyết định cách hiển thị symbol/spacing, **không** quyết định currency code của giao dịch. Nếu API chỉ đưa số `1250000` mà không kèm `VND`, app không có đủ thông tin để biết đây là VND, USD hay JPY.

### 3.6. Measurement preference

Locale có thể gợi ý thói quen dùng kilomet/mile hoặc Celsius/Fahrenheit, nhưng ứng dụng thiết bị công nghiệp có thể cần **kPa hoặc bar theo tiêu chuẩn máy** bất kể region. User có thể muốn khác region mặc định; lưu preference riêng, ghi rõ unit cạnh số và đổi lại canonical khi commit.

### 3.7. Thứ tự nguồn cấu hình

Một policy minh họa: (1) yêu cầu an toàn domain, (2) lựa chọn unit/zone/currency tường minh của user, (3) app-specific locale/format preferences, (4) region/system defaults, (5) fallback an toàn. **Policy này do sản phẩm quyết định**, không là API tự động áp cho mọi user.

### 3.8. Không đoán region qua GPS

Quyền location không nên bị yêu cầu chỉ để định dạng ngày/tiền/đơn vị. Nếu user làm việc ở quốc gia khác, GPS hiện tại cũng không nhất thiết đại diện region trong tài khoản hoặc đồng tiền hợp đồng. Dùng settings/context được cho phép; không log vị trí thật vào formatter.

### 3.9. Locale động

Người dùng có thể đổi ngôn ngữ app, vùng, 12/24h, time zone, accessibility settings **khi app đang chạy hoặc resume**. Formatter cache theo locale/zone/calendar/preference cần invalidation; view recomposition/Activity recreation/SwiftUI environment update không được xóa dữ liệu form chưa lưu.

### 3.10. Bảng nhận diện bug

| Hiện tượng | Nguồn nhầm | Cách sửa |
| --- | --- | --- |
| iPad en-US hiện giá USD thay VND | Currency suy từ locale | Dùng explicit currency code |
| App tiếng Việt nhưng ngày hiện tiếng Anh | Resource locale vs formatter locale | Chọn locale app đúng |
| User Mỹ nhìn 15:30 không AM/PM | Hardcode HH:mm | Localized time style/preference |
| Lịch hẹn lệch 1h sau DST | Fixed UTC offset | IANA ZoneId + disambiguation |
| Tiền 0.1+0.2 sai | Double | Decimal/BigDecimal/minor units |
| Số 1.234 parse thành 1.234/1234 tùy máy | Ambiguous parsing | Explicit input locale + validation |

## 4. Chuẩn dữ liệu: lưu ý nghĩa, không lưu chuỗi đã format

### 4.1. Bảng canonical types

| Ý nghĩa | Storage/domain type | Display type |
| --- | --- | --- |
| Thời điểm chụp ảnh | Instant/epoch millis + offset/zone as context | Localized date/time |
| Ngày kiểm định không có giờ | ISO/Gregorian LocalDate hoặc date components | Localized calendar date |
| Cuộc họp theo giờ địa phương | local date+time + IANA zone + DST policy | Zoned date/time |
| Tiền | Decimal/minor-unit integer + ISO currency code | Currency formatter |
| Độ dài | Decimal canonical meters + dimension | User-preferred unit string |
| Nhiệt độ | Decimal canonical °C hoặc K + explicit unit | °C/°F presentation |
| Phần trăm | Decimal fraction 0..1 | Localized percent string |
| Số đếm | Integer | Localized grouped number |

### 4.2. Wire JSON minh họa

~~~json
{
  "inspectionId": "INSP-0204",
  "capturedAt": "2026-12-15T08:30:00Z",
  "siteZoneId": "Asia/Ho_Chi_Minh",
  "inspectionDate": "2026-12-15",
  "pressure": {"value": "123.45", "unit": "kPa"},
  "temperature": {"value": "20.0", "unit": "degC"},
  "distance": {"value": "1200", "unit": "m"},
  "inspectionFee": {"amount": "1250000", "currency": "VND"},
  "discountFraction": "0.125",
  "revision": 7
}
~~~

Các số `value`/`amount` được biểu diễn bằng **decimal string canonical dấu chấm**, giúp tránh mất precision trong JSON implementations dùng IEEE 754 binary floating point. Đây là **contract minh họa**, không phải chuẩn bắt buộc cho mọi backend: cũng có thể dùng integer minor units với scale/currency rõ và giới hạn overflow. API phải định nghĩa rõ `degC` và IANA zone, không chỉ ký hiệu tự do.

### 4.3. Không lưu formatted strings trong DB chính

Một cột `displayAmount="1.250.000 ₫"` khó tổng hợp, dễ sai locale/rounding và không phù hợp đổi user preference. Room và SwiftData nên lưu amount canonical + ISO code. Muốn tạo PDF/invoice snapshot, lưu **một bản render cho audit** cùng locale/zone/format policy và bản gốc để có thể kiểm lại.

### 4.4. Server không mặc định tin client locale

Header `Accept-Language` hoặc user-supplied locale dùng cho trình bày/messages, không quyết định price, currency entitlement, business cutoff hay rate conversion. Price authority là catalog/contract/store verified pricing; unit authority là schema/domain.

### 4.5. Offline retry

Outbox `op-82` được ghi với `pressure_value="123.45", pressure_unit="kPa"`. Sau khi đổi app từ vi-VN sang en-US, retry vẫn gửi **cùng canonical operation ID và value/unit**, không gửi lại chuỗi vừa hiển thị như `"123,45 kPa"` hoặc số mới do rounding.

### 4.6. Migration dữ liệu cũ

Nếu bản 1.8.0 lưu tiền thành `"1.250.000 ₫"` và 1.9.0 cần Decimal, migration **không được đoán locale** cho các bản ghi không có nguồn/metadata. Cần migration plan có mapping known locale/currency, per-row audit/exception queue, user confirmation cho ambiguous values và backup; không `replace(",", ".")` hàng loạt.

### 4.7. Timestamps và tính lặp

Để thể hiện một instant trong JSON, dùng ISO 8601/RFC 3339 có offset rõ như `2026-12-15T08:30:00Z`. Một ngày thuần lịch `2026-12-15` **không** được parse thành midnight UTC nếu nghiệp vụ không quy nó về một instant. Đối với báo cáo theo “ngày địa phương của nhà máy”, cần thêm zone/cutoff policy.

### 4.8. Tại sao integer minor units không luôn đơn giản?

`1250000 VND` có thể lưu long integer nếu contract dùng đơn vị VND; USD dùng cents, KWD dùng fils… nhưng fraction digits theo ISO/CLDR và store amounts có thể cần xử lý riêng, giới hạn giá trị/overflow. Nếu dùng integer minor units, phải gắn currency/scale metadata, không mặc định mọi loại tiền có 2 chữ số sau dấu thập phân.

## 5. Android: định dạng ngày giờ bằng `java.time` và locale đúng

### 5.1. Chọn các kiểu thời gian có ý nghĩa

| Kiểu Kotlin/Java | Ý nghĩa | Dùng khi nào |
| --- | --- | --- |
| `Instant` | Một mốc tuyệt đối UTC | `captured_at` |
| `LocalDate` | Ngày không có múi giờ | Ngày kiểm định |
| `LocalTime` | Giờ trên mặt đồng hồ | Ca bắt đầu 08:00 |
| `LocalDateTime` | Local date + time, chưa là instant | Đặt lịch trước khi chọn zone |
| `ZoneId` | IANA timezone rules | `Asia/Ho_Chi_Minh` |
| `ZonedDateTime` | Local time + zone + resolved offset | Lịch hẹn cụ thể |
| `OffsetDateTime` | Local time + offset | API timestamp có offset |
| `Duration` | Khoảng thời gian thực | Retry/backoff elapsed |
| `Period` | Chênh lệch ngày/tháng/năm lịch | Lặp mỗi tháng |

Không dùng `LocalDateTime.now()` để thay `Instant.now()` trong record đánh dấu sự kiện. Một `LocalDate` không tự là instant cho tới khi business quy định zone/cutoff.

### 5.2. Format instant Kotlin

~~~kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun displayCapturedAt(
    capturedAt: Instant,
    locale: Locale,
    displayZone: ZoneId
): String = DateTimeFormatter
    .ofLocalizedDateTime(FormatStyle.MEDIUM)
    .withLocale(locale)
    .withZone(displayZone)
    .format(capturedAt)

val at = Instant.parse("2026-12-15T08:30:00Z")
val vn = displayCapturedAt(
    at, Locale.forLanguageTag("vi-VN"), ZoneId.of("Asia/Ho_Chi_Minh")
)
val us = displayCapturedAt(
    at, Locale.forLanguageTag("en-US"), ZoneId.of("America/Los_Angeles")
)
~~~

Hai kết quả hiển thị khác, nhưng `at` và giá trị trong DB/API **không đổi**. Khi test, assert cùng instant và context locale/zone; không hardcode mọi dấu cách/abbreviation vì ICU/CLDR có thể được cập nhật.

### 5.3. Format LocalDate không tạo timezone

~~~kotlin
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

val day = LocalDate.parse("2026-12-15")
val formatted = day.format(
    DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
        .withLocale(Locale.forLanguageTag("vi-VN"))
)
~~~

Ngày thuần lịch không được đi qua `Instant.parse("2026-12-15T00:00:00Z")` rồi hiển thị ở Mỹ và bị lùi thành ngày 14. Nếu backend dùng ISO/Gregorian date-only, lưu semantic type đúng.

### 5.4. Java 8 time trên Android

`java.time` có sẵn trên Android mới (nhiều APIs từ API 26); khi minSdk thấp hơn dùng **core library desugaring** với phiên Android Gradle Plugin và supported APIs đã xác minh. Không assume mọi method mới của `java.time` tự có qua desugaring; ví dụ `DateTimeFormatter.localizedBy` trên Android có API availability khác `withLocale`. Chạy tests trên **minSdk thực**.

### 5.5. Locale của ứng dụng khác locale mặc định

Android 13+ có **per-app language preferences** (framework `LocaleManager`); AndroidX AppCompat hỗ trợ đường tương đương cho hệ cũ. Khi format UI, lấy locale từ `Context` có resources configuration đúng cho màn hiện tại, không mặc định `Locale.getDefault()` chắc chắn phản ánh app-specific choice.

~~~kotlin
import android.content.Context
import android.os.Build
import java.util.Locale

@Suppress("DEPRECATION")
fun currentUiLocale(context: Context): Locale {
    val c = context.resources.configuration
    return if (Build.VERSION.SDK_INT >= 24) {
        c.locales.get(0) ?: Locale.getDefault()
    } else {
        c.locale ?: Locale.getDefault()
    }
}
~~~

`context` trong background worker/Application có thể không mang override locale giống Activity; hãy truyền locale tường minh từ user settings khi xuất report offline. Với `AppCompatDelegate.setApplicationLocales`, Activity có thể bị recreate — giữ form raw text/parsed state qua configuration changes.

### 5.6. ISO cho API, localized formatter cho UI

~~~kotlin
import java.time.Instant
import java.time.format.DateTimeFormatter

fun sendWireTime(instant: Instant) =
    DateTimeFormatter.ISO_INSTANT.format(instant)

fun receiveWireTime(value: String) =
    Instant.parse(value)
~~~

`ISO_INSTANT` dùng cho máy; `ofLocalizedDateTime` dùng cho người đọc. User locale không quyết định wire schema. Với input strict date-only dùng `DateTimeFormatter.ISO_LOCAL_DATE` và validate range.

### 5.7. Các pattern dễ nhầm

| Ký hiệu (java.time) | Nghĩa | Rủi ro |
| --- | --- | --- |
| `yyyy` | Year-of-era | Strict parser cần era/ResolverStyle phù hợp |
| `uuuu` | Proleptic year | Phù hợp strict ISO proleptic date |
| `YYYY` | Week-based year | Có thể lệch năm gần cuối tháng 12 |
| `MM` | Tháng | `mm` lại là phút |
| `HH` | Giờ 0–23 | `hh` là 1–12 |
| `ss` | Giây | `SSS` là phần giây |

Không viết hardcoded `yyyy/MM/dd HH:mm` cho mọi user nếu chỉ cần hiển thị thời điểm; dùng formatter theo locale. Patterns của Java, ICU và Foundation có điểm tương đồng nhưng không mặc định identically supported.

### 5.8. Giờ 12/24

Android có `android.text.format.DateFormat.is24HourFormat(context)` để kiểm sở thích đồng hồ trong ngữ cảnh OS khi cần; localized formatter và ICU cũng có hour-cycle data. Nếu sản phẩm quy định 24h cho thiết bị công nghiệp, ghi rõ yêu cầu thay vì giả mọi người en-US luôn dùng 12h.

### 5.9. Khả năng đọc và sort

Không sort theo string `"2/1/2026"` hoặc `"15/12/2025"`; sort theo `Instant` hoặc `LocalDate` typed. Nếu lịch sử trải qua nhiều nhà máy/zone, giải thích đây là thứ tự theo UTC event time hay ngày tại site. Dùng local time để nhóm ngày chỉ sau khi chọn zone.

## 6. iOS: Foundation `Date.FormatStyle` và `DateFormatter`

### 6.1. Swift Date không tự chứa timezone

`Date` đại diện instant, không mang locale/time zone hay format. Một Date được render theo `vi_VN/Asia/Ho_Chi_Minh` và `en_US/America/Los_Angeles` sẽ khác text nhưng không đổi thời điểm.

### 6.2. `Date.FormatStyle`

~~~swift
import Foundation

func formatCapturedAt(
    _ instant: Date,
    locale: Locale,
    zone: TimeZone
) -> String {
    var style = Date.FormatStyle(
        date: .abbreviated,
        time: .shortened
    )
    style.locale = locale
    style.timeZone = zone
    return instant.formatted(style)
}

let parser = ISO8601DateFormatter()
parser.formatOptions = [.withInternetDateTime]
if let at = parser.date(from: "2026-12-15T08:30:00Z"),
   let zone = TimeZone(identifier: "Asia/Ho_Chi_Minh") {
    let label = formatCapturedAt(
        at, locale: Locale(identifier: "vi_VN"), zone: zone
    )
    print(label)
}
~~~

`ISO8601DateFormatter`/`Date.ISO8601FormatStyle` dùng cho máy; `Date.FormatStyle` cho UI. Nếu API có fractional seconds, phải chọn parser options/strategy phù hợp, không dùng `dateStyle=.short` parse dữ liệu wire.

### 6.3. DateFormatter truyền thống

~~~swift
import Foundation

func localizedTime(
    _ instant: Date,
    locale: Locale,
    zone: TimeZone
) -> String {
    let f = DateFormatter()
    f.locale = locale
    f.timeZone = zone
    f.dateStyle = .medium
    f.timeStyle = .short
    return f.string(from: instant)
}
~~~

Khi yêu cầu pattern theo skeleton có thể dùng `setLocalizedDateFormatFromTemplate`; tránh hardcode `"MM/dd/yyyy"` cho mọi locale. Nếu fixed RFC 3339 legacy parsing cần `en_US_POSIX` và UTC theo hướng dẫn Apple hoặc ISO8601 APIs.

### 6.4. `DateComponents` và `Calendar`

`DateComponents(year: 2026, month: 12, day: 15)` dưới calendar Gregorian là ý nghĩa date-only, **chưa là Date instant**. Khi gọi `Calendar.date(from:)` sẽ phải áp time zone/giờ mặc định; nếu UI chỉ cần ngày kiểm định, lưu các components/ISO local date string thay vì luôn biến thành UTC midnight.

### 6.5. Date format locale và calendar

~~~swift
import Foundation

var calendar = Calendar(identifier: .gregorian)
calendar.locale = Locale(identifier: "fr_FR")
calendar.timeZone =
    TimeZone(identifier: "Europe/Paris") ?? .gmt

let comps = calendar.dateComponents(
    [.year, .month, .day, .hour, .minute],
    from: Date()
)
~~~

Đừng lấy `Calendar.current` cho backend cutoff mà không biết locale/time zone/calendar của domain. Nếu user chọn Buddhist/Islamic calendar, chú thích business uses ISO Gregorian và conversion rules rõ.

### 6.6. `RelativeDateTimeFormatter` và thời gian tương đối

“Hôm qua”, “2 giờ trước” cần dựa vào instant và thời điểm tham chiếu, tự thay khi clock chạy/locale đổi; không lưu text tương đối trong DB. Với accessibility, có thể đọc kèm timestamp đầy đủ khi user cần xác minh ngày tuyệt đối.

### 6.7. SwiftUI dynamic locale

SwiftUI có environment locale/user preferences; formatter cached/hardcoded không tự nhất thiết invalidate khi app language đổi. Tách raw form input và canonical typed state, render lại từ state có domain semantics. Kiểm iPad multi-window/account switches và process termination khi user đổi system region.

### 6.8. API availability

`FormatStyle` là API hiện đại trên những iOS versions phù hợp; `DateFormatter` hoạt động trên nhiều targets cũ. Kiểm Xcode deployment target, iOS API availability và ICU/CLDR version; ví dụ là fragment học thuật, chưa chứng minh đã build trên app thực.

## 7. DST, timezone gap/fold và lịch hẹn

### 7.1. Cùng một giờ địa phương có thể có hai thời điểm

Vào ngày **2024-11-03** tại `America/New_York`, đồng hồ kết thúc daylight saving time. `01:30` xảy ra hai lần: `2024-11-03T05:30:00Z` (UTC-04:00) và `2024-11-03T06:30:00Z` (UTC-05:00). Nếu dữ liệu chỉ ghi `"2024-11-03 01:30"`, không xác định được người dùng chọn lần nào.

### 7.2. Một giờ có thể không tồn tại

Ngày **2024-03-10** tại New York, đồng hồ chuyển từ 02:00 lên 03:00. `2024-03-10 02:30` là thời điểm địa phương **không tồn tại** trong vùng đó. Lịch đặt cuộc hẹn cần chọn rule reject/shift with confirmation; không để library tự dời giờ rồi giấu user.

### 7.3. Kotlin kiểm gap/fold rõ ràng

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId

val zone = ZoneId.of("America/New_York")
val gap = LocalDateTime.of(2024, 3, 10, 2, 30)
val fold = LocalDateTime.of(2024, 11, 3, 1, 30)

val gapOffsets = zone.rules.getValidOffsets(gap)
val foldOffsets = zone.rules.getValidOffsets(fold)

check(gapOffsets.isEmpty())   // 0: nonexistent
check(foldOffsets.size == 2) // 2: ambiguous
~~~

Quy tắc chung: **0 offsets → gap**, **1 → unique**, **2 → fold** (trong DST thông thường). Lịch hẹn quan trọng phải chọn/reject theo policy, lưu resolved instant/offset/zone, không mặc định `atZone` tự biết user muốn lần nào.

### 7.4. iOS Calendar và matching policy

Foundation có `Calendar.nextDate(after:matching:matchingPolicy:repeatedTimePolicy:direction:)` để lựa chọn xử lý thời gian không tồn tại/trùng. Cần kiểm component round-trip trong zone và yêu cầu xác nhận khi mơ hồ. Gọi `Calendar.date(from:)` rồi lưu kết quả không đồng nghĩa user đã chọn đúng 01:30 thứ nhất/thứ hai.

### 7.5. Fixed offset không là IANA zone

`+07:00` chỉ là offset; `Asia/Ho_Chi_Minh` là IANA zone có historical rules. `America/Los_Angeles` thay đổi theo DST. Offset của hôm nay không đủ để dự đoán lịch hẹn tương lai ở vùng có thay đổi luật.

### 7.6. Lịch “08:00 mỗi ngày”

Lưu `LocalTime(08:00) + ZoneId + recurrence rule` rồi resolve từng ngày; không cộng `86_400 giây` liên tục vào initial instant vì giờ tường có thể trôi khi qua DST. Trái lại “sau đúng 24 giờ” là duration/elapsed time, không phải calendar recurrence.

### 7.7. Ngày lịch không luôn dài 24 giờ

Ngày gap có thể 23 giờ, ngày fold có thể 25 giờ. `LocalDate.plusDays(1)`/`Calendar.date(byAdding:.day)` là calendar arithmetic; `Instant.plusSeconds(86400)`/`Date.addingTimeInterval(86400)` là elapsed. Với business cutoff, dùng **đầu ngày kế tiếp exclusive** theo zone thay vì `23:59:59.999`.

### 7.8. Giờ nhà máy vs giờ thiết bị

Phiếu tại Site A mang `Asia/Ho_Chi_Minh`; U8 ở Paris có thể chọn “Giờ tại site” hoặc “Giờ của tôi”. Gắn nhãn zone vào UI/báo cáo khi cần, tránh viết chỉ `"15:30"` và để hai người diễn giải khác nhau. Không dùng abbreviation `CST` nếu có thể gây lẫn vùng.

### 7.9. Offline và đồng hồ người dùng

Client offline có thể bị đổi giờ. Lưu event UTC instant với nguồn clock và server receipt time riêng; dùng monotonic clock để đo duration trong process khi có thể. Không dùng local formatted timestamp làm operation ID hoặc chứng minh thời gian pháp lý khi clock chưa được kiểm.

### 7.10. Boundary tests

Kiểm gap 2024-03-10 02:30, fold 2024-11-03 01:30, leap day, year boundary, đổi zone khi background, lịch lặp qua DST, ISO date-only ở UTC− và vùng không có DST như Việt Nam.

## 8. Hệ lịch, giờ 12/24 và tuần

### 8.1. Gregorian không phải lịch duy nhất

`th-TH` có thể dùng Buddhist, `ar-SA` có thể dùng Islamic calendar tùy user/OS. Năm hiển thị khác 2026 có thể đúng theo lịch lựa chọn; nhưng backend ISO Gregorian phải có mapping rõ. Nếu văn bản pháp lý buộc lịch Gregory, nêu quy tắc trong UI.

### 8.2. BCP 47 và Unicode extensions

Locale extensions như `-u-ca-buddhist` hoặc `-u-nu-arab` có thể chỉ calendar/numbering system. Android `DateTimeFormatter.withLocale` và `localizedBy` không hoàn toàn giống nhau về extension overrides; iOS calendar cũng cần được thiết lập rõ khi domain yêu cầu. Chạy test với API/OS versions.

### 8.3. First weekday và cuối tuần

Ngày đầu tuần, số ngày tối thiểu trong tuần đầu và cuối tuần thay đổi theo vùng; calendar UI cần lấy rules từ Calendar/CLDR thay vì hardcode Monday/Saturday–Sunday. Ca làm việc trong nhà máy có thể có quy tắc khác locale.

### 8.4. Giờ 12/24 là preference riêng

Người dùng `en-US` có thể chọn 24h, `vi-VN` có thể muốn 12h. Dùng localized styles, OS hour-cycle settings hoặc explicit app preference; không hardcode `HH:mm` cho mọi user chỉ vì tiếng Việt.

### 8.5. Week-year `YYYY` vs calendar year `yyyy`

Week-year có thể lệch calendar year gần cuối năm; `YYYY-MM-dd` ghép week-year với month/day là bug điển hình. Với Java Time strict ISO parsing dùng `uuuu` hoặc `ISO_LOCAL_DATE`, với user dùng localized date formatting.

### 8.6. `inspectionDate` không tự theo `capturedAt`

`inspectionDate=2026-12-15` là ngày doanh nghiệp xác nhận, giữ nguyên khi U8 đi Mỹ; `capturedAt` là instant, local date hiển thị có thể khác. Không recompute `inspectionDate` bằng zone của device rồi overwrite server.

### 8.7. Tháng và calendar period

“Thêm một tháng” khác “thêm 30 ngày”; ngày 31 có thể phải clamp hoặc chuyển sang cuối tháng theo recurrence policy. Với lịch lặp kiểm tháng 28/29/30/31 ngày, DST và calendar selection.

### 8.8. Nhãn timezone hỗ trợ kiểm toán

Support cần biết lỗi “lúc 15:30” xảy ra theo zone nào. Lưu timestamp UTC và zone ID kỹ thuật; UI hiển thị localized label rõ. Không thu GPS/tên cá nhân chỉ để quyết định time zone.

## 9. Relative time, duration, khoảng ngày và accessibility

### 9.1. “Hôm qua” phụ thuộc vùng

Cùng instant 23:30 UTC có thể là “hôm nay” với người Mỹ và “ngày mai” với người Việt. Relative labels phải tính theo zone/calendar/context của người xem, không lưu string “hôm qua” rồi cache một tuần. Khi user đổi time zone, cập nhật lại toàn bộ relative labels.

### 9.2. Khoảng ngày không chỉ nối hai chuỗi

Khoảng từ 15–20/12/2026 nên dùng date interval formatter khi có; CLDR có quy tắc lược thông tin trùng, thứ tự và punctuation theo language. iOS `Date.IntervalFormatStyle`/`DateIntervalFormatter`, Android ICU date interval formatting hỗ trợ. Nếu nghiệp vụ cần “từ 00:00 ngày 15 đến trước 00:00 ngày 21” thì biểu diễn endpoints typed trước khi format.

### 9.3. Duration khác wall time

Thời lượng 90 phút = 1 giờ 30 phút, không nên format `Date(epoch+90m)` thành `01:30` rồi để user hiểu là thời điểm trên đồng hồ. Duration có thể >24h và không nên wrap. Dùng `Duration`/`DateComponentsFormatter`/duration styles tùy nền tảng.

### 9.4. Accessibility cần đọc cả đơn vị

VoiceOver/TalkBack phải nói rõ `1,5 km` hay `1.5 mi` theo locale, không chỉ đọc “1.5”. Với giá âm/hoàn tiền, thứ tự ký hiệu và currency code cần đủ để tránh ambiguity; accessibility label có thể diễn đạt chi tiết hơn visual compact label. Không hardcode một câu tiếng Anh khi app đổi ngôn ngữ.

### 9.5. Widget và thông báo ngắn

Không cắt mất âm/dấu thập phân/unit/time zone khi truncation. Với một phiếu “Ngày 15 tháng 12” có thể cần năm, zone và site trong push vì user xử lý ở nhiều quốc gia. Test Dynamic Type/Android font scaling, iPad split view, icon RTL và screen reader.

### 9.6. Cập nhật theo thời gian

Label “3 phút trước” cần tính lại sau một khoảng hợp lý khi màn đang mở, resume hoặc locale đổi; không cập nhật vô hạn mỗi frame gây pin/CPU. Với sự kiện lịch sử ưu tiên absolute timestamp có thể truy cập; relative label là tiện ích.

## 10. Format số: grouping, decimals, numbering system, percent

### 10.1. Không chỉ thay dấu chấm bằng dấu phẩy

Giá trị canonical `1234567.89` có thể render với dấu nhóm/dấu thập phân/khoảng trắng không ngắt/chữ số khác nhau tùy locale. Không dùng `replace(".", ",")` vì sẽ phá grouping, scientific notation, âm, currency và ký hiệu đơn vị.

### 10.2. Hiển thị hai chữ số khác làm tròn dữ liệu

`123.456` hiển thị với 2 fraction digits có thể thành `123,46`, nhưng giá trị gốc vẫn `123.456`. Nếu domain yêu cầu lượng đo precision 0,1 kPa, **quyết định quantization/rounding** trong domain layer riêng; không parse lại formatted display và lưu 123.46 rồi bỏ mất precision gốc hoặc đánh giá sai tolerance.

### 10.3. Số âm, accounting style và nonbreaking spaces

Một số locale dùng dấu trừ U+2212, tiền âm có thể hiển thị trong ngoặc, và unit label nối bằng khoảng trắng không ngắt. Đừng tự dùng `"-" + text` rồi reverse parse; hãy dùng formatter, test semantic sign và phép tính bằng typed decimal.

### 10.4. Numbering systems

User `ar-EG` có thể nhìn Arabic-Indic digits; một parser chỉ chấp nhận ASCII 0–9 có thể từ chối input từ bàn phím bản địa. Cần input locale explicit, numeric field validation, Unicode normalization có kiểm soát và canonical encoding không phụ thuộc glyph.

### 10.5. Phần trăm nhận fraction

`discountFraction=0.125` hiển thị 12,5% theo vi-VN hoặc 12.5% theo en-US tùy formatter. APIs percent thông thường nhận ratio 0..1 và nhân 100 cho presentation; nếu backend gửi percentage points `12.5` thì phải định nghĩa/convert rõ, không hiển thị 1250%.

### 10.6. Plural agreement

“1 item / 2 items” trong English khác “1 phiếu / 2 phiếu” trong Vietnamese, Arabic có nhiều plural categories. Với câu chứa số, dùng localized plural resources/ICU MessageFormat/iOS String Catalog variations, không nối English `"items"` và không parse number từ text dịch.

### 10.7. Số rất nhỏ/rất lớn

Sensor `0.0000012` có thể cần scientific notation/significant digits; số user `1.200.000` có thể compact “1,2 triệu” ở dashboard, nhưng khi cần nhập/duyệt giao dịch phải hiển thị số đầy đủ. Compact style là presentation, không làm tròn canonical value trong DB.

### 10.8. NaN, Infinity và overflow

`Double.NaN`, `Infinity` và số vượt accepted range không là đo áp suất hợp lệ để sync server. Domain validator phải reject/mark missing theo policy, không gửi “NaN” như decimal string cho API. Dùng Decimal/BigDecimal khi yêu cầu số thập phân chính xác.

## 11. Android: NumberFormat, DecimalFormat và BigDecimal

### 11.1. Localized number text

~~~kotlin
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Locale

fun formatDecimal(
    value: BigDecimal,
    locale: Locale,
    maxFractionDigits: Int
): String {
    val f = NumberFormat.getNumberInstance(locale)
    f.maximumFractionDigits = maxFractionDigits
    f.minimumFractionDigits = 0
    return f.format(value)
}

val amount = BigDecimal("1234567.89")
val vn = formatDecimal(
    amount, Locale.forLanguageTag("vi-VN"), 2
)
val fr = formatDecimal(
    amount, Locale.forLanguageTag("fr-FR"), 2
)
~~~

`maxFractionDigits` chỉ quyết định **render rounding** trong ví dụ; nguyên `BigDecimal("1234567.89")` không đổi. `NumberFormat` có khả năng clone/thread-state khác `DateTimeFormatter`; không share một instance mutable rồi đổi locale/fraction digits đồng thời giữa threads.

### 11.2. Tại sao `BigDecimal("0.1")`?

~~~kotlin
import java.math.BigDecimal

val exact = BigDecimal("0.1").add(BigDecimal("0.2"))
check(exact.compareTo(BigDecimal("0.3")) == 0)
~~~

Tạo `BigDecimal(0.1)` từ Double có thể mang sai số binary representation; dùng literal decimal string/canonical JSON hoặc `BigDecimal.valueOf` theo contract rõ. Dùng `compareTo` khi cần numeric equality bỏ qua scale (`0.10` và `0.1`).

### 11.3. Rounding theo quy tắc domain

~~~kotlin
import java.math.BigDecimal
import java.math.RoundingMode

val raw = BigDecimal("123.455")
val result = raw.setScale(2, RoundingMode.HALF_EVEN)
check(result == BigDecimal("123.46"))
~~~

Không dùng `NumberFormat` làm toán; dùng `setScale`/`MathContext` khi contract cần rounding và kiểm rounding modes cho cả số âm/half tie. `HALF_EVEN` chỉ là **ví dụ**, không đại diện mặc định pháp lý của mọi currency.

### 11.4. Percent formatting

~~~kotlin
import java.text.NumberFormat
import java.util.Locale

val ratio = BigDecimal("0.125")
val fmt = NumberFormat.getPercentInstance(
    Locale.forLanguageTag("vi-VN")
)
fmt.minimumFractionDigits = 1
fmt.maximumFractionDigits = 1
val label = fmt.format(ratio)  // fraction 0.125 -> 12.5 percent
~~~

Không giả result string luôn đúng `"12,5%"` vì locale data/space/percent symbol có thể khác, và không dùng label percent để gửi backend.

### 11.5. Parse đầy đủ với DecimalFormat

~~~kotlin
import java.math.BigDecimal
import java.text.DecimalFormat
import java.text.NumberFormat
import java.text.ParsePosition
import java.util.Locale

fun parseLocalizedDecimal(
    input: String,
    locale: Locale
): BigDecimal? {
    val f = NumberFormat.getNumberInstance(locale)
    if (f !is DecimalFormat) return null
    f.isParseBigDecimal = true
    val text = input.trim()
    if (text.isEmpty()) return null
    val pos = ParsePosition(0)
    val value = f.parse(text, pos)
    if (pos.errorIndex >= 0 || pos.index != text.length) return null
    return value as? BigDecimal
}
~~~

Kiểm `pos.index==text.length` chặn parsing một phần như `"12abc"`, nhưng **không chứng minh parser nghiêm ngặt về grouping** trên mọi locale/provider; cần validate grouped input, Unicode normalization và các case mơ hồ (ví dụ “1,234”) theo policy. Không tự strip punctuation để “parse cho được”.

### 11.6. Locale form không được đổi bất ngờ giữa phiên nhập

Nếu user bắt đầu gõ `"1,5"` dưới vi-VN rồi đổi app language en-US giữa khi form chưa submit, app phải giữ raw text + locale gốc của field, hướng dẫn review/convert, **không** parse raw string bằng en-US rồi thành 15 hoặc 1.5 sai.

### 11.7. Strict date input khác number parser

Với date typed ISO, `LocalDate.parse(input, DateTimeFormatter.ISO_LOCAL_DATE)` không giống parse localized UI calendar. Với custom strict pattern, `DateTimeFormatter.ofPattern("uuuu-MM-dd").withResolverStyle(ResolverStyle.STRICT)`; `java.text.NumberFormat` có parsing rules khác, cần tách hai parsers.

### 11.8. Xử lý lỗi UX

Input không hợp lệ nên hiển thị **ví dụ đúng locale** (ví dụ “Nhập 1,5 hoặc 1.5 theo thiết lập định dạng của ứng dụng” nếu policy hỗ trợ cả hai) và highlight field, không im lặng chuyển về 0. Nếu có nguy cơ sai số lượng thuốc/áp suất/giá, có bước review giá trị canonical trước commit.

## 12. iOS: `Decimal.FormatStyle` và `NumberFormatter`

### 12.1. Chọn `Decimal` cho số thập phân nghiệp vụ

Swift `Double`/`Float` lưu giá trị binary floating-point, không thể biểu diễn chính xác mọi số thập phân như 0.1. Đối với giá/thuế/đơn giá tiền, dùng `Decimal`/`NSDecimalNumber` hoặc integer minor units có scale/currency rõ. Đối với cảm biến vật lý, `Double` có thể phù hợp phép tính khoa học nếu error budget chấp nhận; **không mặc định áp quy tắc tiền cho mọi measurement**.

### 12.2. Swift Decimal.FormatStyle locale-aware

~~~swift
import Foundation

let sourceLocale = Locale(identifier: "en_US_POSIX")
let value = Decimal(
    string: "1234567.89",
    locale: sourceLocale
)!

let vietnam = value.formatted(
    .number.locale(Locale(identifier: "vi_VN"))
)
let france = value.formatted(
    .number.locale(Locale(identifier: "fr_FR"))
)
~~~

`en_US_POSIX` ở đây dùng **parse canonical decimal string đã biết dạng dấu chấm**, không dùng cho UI người Việt. Với input không tin cậy, không force unwrap; phải trả error có hướng dẫn và giới hạn giá trị.

### 12.3. Percent display

~~~swift
import Foundation

let ratio: Decimal = 0.125
let percent = ratio.formatted(
    .percent.locale(Locale(identifier: "vi_VN"))
)
~~~

Semantics: `0.125` là fraction, tương đương 12.5%. Nếu API gửi `12.5` như percentage points, chuyển theo contract trước khi gọi formatter; không gửi string đã format về server.

### 12.4. `NumberFormatter` cho legacy

~~~swift
import Foundation

func formatNumber(
    _ value: Decimal,
    locale: Locale,
    maxFractionDigits: Int
) -> String? {
    let f = NumberFormatter()
    f.locale = locale
    f.numberStyle = .decimal
    f.minimumFractionDigits = 0
    f.maximumFractionDigits = maxFractionDigits
    return f.string(from: NSDecimalNumber(decimal: value))
}
~~~

Giữ formatter configuration immutable theo lần gọi hoặc cache theo key `locale + fraction digits + style` và không mutate shared instance cạnh tranh. Trên OS hiện đại, Foundation `FormatStyle` có internal caching theo config; vẫn cần kiểm performance ở danh sách dài.

### 12.5. Decimal rounding tường minh

~~~swift
import Foundation

var raw = Decimal(
    string: "1.005",
    locale: Locale(identifier: "en_US_POSIX")
)!
var rounded = Decimal()
NSDecimalRound(&rounded, &raw, 2, .bankers)
// rounded is 1.00 under half-to-even.
~~~

`NSDecimalRound` giúp xác định rounding mode trong domain; `.bankers` tương đương half-even. Quy tắc thật về thuế/tiền tệ phải dựa hợp đồng/pháp lý/PSP và đối soát backend, không suy từ mặc định formatter.

### 12.6. Localized parser cho user input

`NumberFormatter.number(from:)` có thể giúp parse theo locale với `.numberStyle=.decimal`, nhưng API có thể chấp nhận input linh hoạt và không luôn bảo đảm **strict full-consumption** theo yêu cầu form. Cần validate chuỗi đầu vào, separator/grouping/minus/precision, test localized digits và kiểm raw→value→normalized display. Không coi `number(from:) != nil` là đã an toàn để chuyển tiền/áp suất.

### 12.7. Định dạng không thay domain value

`value.formatted(.number.precision(...))` chỉ tạo text. Không dùng `String` làm representation canonical trong SwiftData model cho phép toán. Nếu user cần sửa giá trị đã làm tròn, hiển thị precision đủ và cảnh báo khi dữ liệu gốc chính xác hơn.

### 12.8. Accessibility trên iOS

Kiểm VoiceOver đọc số âm, dấu phần trăm và currency ISO code; một format có narrow no-break space có thể bị engine đọc khác theo locale. Khi cần dùng `accessibilityLabel` từ localized string với proper formatter, không hardcode text tiếng Anh để đọc một giá trị VND.

## 13. Tiền tệ: `Money(amount,currency)` là một kiểu nghiệp vụ

### 13.1. Locale không quyết định đồng tiền giao dịch

Giá `1.250.000 VND` không biến thành USD khi iPad có region US. Locale chỉ ảnh hưởng biểu diễn symbol, grouping, decimals, spacing và ngữ pháp. **Currency code ISO 4217 phải được lưu/đọc từ product catalog, contract hoặc store transaction**, không đoán từ region máy.

### 13.2. Số fraction digits của currency

| Currency | Common ISO/CLDR default fraction digits (tham khảo) | Lưu ý |
| --- | ---: | --- |
| VND | 0 | Store/business có thể yêu cầu rule khác |
| JPY | 0 | Không tự hiển thị .00 mọi nơi |
| USD | 2 | Không suy mọi đồng đều 2 |
| EUR | 2 | Symbol có thể đặt sau số |
| KWD | 3 | Ví dụ currency cần 3 digits |

Cần tra metadata hiện hành theo currency code/transaction reporting rules; bảng là **ví dụ kiến thức phổ biến**, không thay tiêu chuẩn của mọi loại tiền hay quy định tính thuế từng nơi.

### 13.3. Android: explicit Currency + NumberFormat

~~~kotlin
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale

fun formatMoney(
    amount: BigDecimal,
    currencyCode: String,
    displayLocale: Locale
): String {
    val currency = Currency.getInstance(currencyCode)
    val formatter = NumberFormat.getCurrencyInstance(displayLocale)
    formatter.currency = currency
    // Override fraction digits only if an explicit business policy requires it.
    return formatter.format(amount)
}

val price = BigDecimal("1250000")
val label = formatMoney(
    price, "VND", Locale.forLanguageTag("en-US")
)
~~~

**Lưu ý QA:** Khi set `formatter.currency` sau khởi tạo, hành vi fraction digits/min/max của `NumberFormat` có thể cần thiết lập rõ theo currency policy. Không assume mọi API/CLDR version reset lại fraction digits đúng currency mới; với tiền thực, cấu hình/validate scale theo ISO/business contract và kiểm VND/JPY/USD/KWD.

### 13.4. iOS: Decimal.Currency FormatStyle

~~~swift
import Foundation

let amount = Decimal(
    string: "1250000",
    locale: Locale(identifier: "en_US_POSIX")
)!
let displayedVND = amount.formatted(
    .currency(code: "VND")
        .locale(Locale(identifier: "en_US"))
)
~~~

Nếu dùng legacy `NumberFormatter`, đặt `numberStyle=.currency`, `currencyCode="VND"`, `locale` và validate fraction digits. Currency symbol không phải ID có thể dùng để parse một cách duy nhất: ký hiệu `$` mơ hồ giữa nhiều currency.

### 13.5. Không sử dụng `Double` cho giá trị tài chính

`0.1 + 0.2` theo Double không cho exact decimal 0.3 trong representation. Dùng Decimal/BigDecimal, integer minor units/scale hoặc fixed-point logic. Giá có thể trải qua promotion, tax và refund; phải có rounding stage tường minh, không dựa visual label.

### 13.6. Đồng tiền và tỷ giá

**Format VND dưới en-US** là giữ nguyên 1.250.000 VND. **Đổi VND→USD** cần quote và thời điểm tỷ giá, fees, rounding, source và business authorization. Ví dụ tỷ giá giả `1 USD = 25.000 VND` sẽ cho 1.250.000 VND ≈ 50 USD trước fees; đây **không phải tỷ giá thị trường** và không xảy ra chỉ vì user đổi locale.

### 13.7. Giá từ StoreKit/Google Play Billing

Store APIs có localized price display và currency metadata theo storefront. Đừng tự dựng price bằng product ID rồi convert theo locale; dùng store-authoritative price/ISO currency/transaction verification, đối soát backend và hiện đúng price hợp lệ cho user. Sandbox purchases không là actual revenue.

### 13.8. Negative money và refunds

Refund `-50.00 USD` có thể display bằng dấu âm, ngoặc kế toán hoặc ký hiệu khác theo style. Ledger lưu **signed amount + currency + transaction type**; không tách âm từ parentheses bằng regex khi reconciling transactions. Màn thanh toán phải cho user phân biệt refund/credit và tiền phải trả.

### 13.9. Multiple currencies không được cộng thẳng

`100 USD + 100 EUR` không là `200` của một currency. Phải group theo currency, hoặc chuyển với tỷ giá theo policy được duyệt và lưu FX provenance. Tương tự tổng doanh thu App Store/Google Play theo quốc gia cần currency code, rounding, tax và fee metadata; display locale chỉ là bước cuối.

### 13.10. Nguyên tắc an toàn

Không parse currency từ `"1.250.000 ₫"` do user gõ rồi áp trực tiếp vào payment request nếu chưa có locale, currency, precision và user confirmation. Với input giá, giá trị nghiệp vụ đến từ catalog/backend/merchant rules, không tin client.

## 14. Precision, rounding và định lượng nhất quán

### 14.1. Rounding có thể là nhiều bước

Sensor đọc `123.456 kPa`, màn hiển thị `123,46 kPa`; backend lưu raw `123.456`; báo cáo có thể dùng bucket 0,1 kPa. Nếu validation threshold là `123.455 kPa`, so **raw canonical** trước khi hiển thị, không so label đã làm tròn thành 123,46.

### 14.2. Rounding policies thường gặp

| Quy tắc | Ý nghĩa ví dụ khi 1.005 thành 2 chữ số | Rủi ro |
| --- | --- | --- |
| HALF_EVEN | 1.00 | Cần giải thích tie/banker's rounding |
| HALF_UP | 1.01 | Quy định thanh toán có thể yêu cầu |
| DOWN (toward zero) | 1.00 | Khác FLOOR cho âm |
| FLOOR | 1.00 | Với số âm hướng −∞ |
| CEILING | 1.01 | Với âm hướng +∞ |

Quy tắc đã viết là số **dương**; test số âm, tie, carry-over và precision > digits cho production.

### 14.3. Giá từng dòng vs tổng đơn hàng

Giả sử ba dòng `0.335 USD` trước quantization, rounding HALF_UP **mỗi dòng** thành `0.34 USD` cho tổng `1.02 USD`. Nếu **cộng raw** trước thành `1.005 USD` rồi rounding HALF_UP cho `1.01 USD`. Hai kết quả chênh **0.01 USD** dù cùng rule — vì **thứ tự rounding** khác nhau. Contract kế toán phải quy định per-line/per-tax/per-invoice stage.

### 14.4. Phần trăm và discount

Fee `1.250.000 VND`, discount fraction `0.125` tương đương 12.5%; discount exact `156.250 VND`, còn `1.093.750 VND`. Đây là phép tính theo canonical decimal, không lấy text `"12,5%"` rồi nhân sai tỷ lệ. Nếu discount có max cap, currency rounding phải chạy theo thứ tự business đã định.

### 14.5. Significant digits vs fraction digits

Độ chính xác của cảm biến có thể là 3 significant figures, khác “hai chữ số thập phân”. Ví dụ `0.0012345` có 3 significant digits ≈ `0.00123`, trong khi 2 fractional digits hiển thị 0.00 (mất thông tin). Chọn formatter dựa **measurement uncertainty/tolerance**, không theo màn hình rộng.

### 14.6. So sánh bằng numeric, không bằng text

`BigDecimal("1.0")` và `BigDecimal("1.00")` bằng nhau về numeric nhưng khác scale; `compareTo` xét numeric value, `equals` trong Java xét scale. Với tiền có currency/scale semantics, compare typed Money; không dùng `"1,00" == "1.0"`.

### 14.7. Overflow và scaling

Số tiền rất lớn hoặc sensor cực nhỏ có thể vượt `Int`/`Long` scaled representation; validate trước khi nhân 100/1000 và trước khi cast `BigDecimal`→`Long`. Server phải kiểm lại; không để client formatting có thể wrap thành số âm.

### 14.8. Tăng độ chính xác không phải tăng chữ số vô hạn

Một UI hiện `123.45000000000002` chỉ vì Double drift sẽ làm mất niềm tin. Chọn rounding dựa dụng cụ/định nghĩa số đo và hiển thị đúng precision; vẫn giữ giá trị gốc chính xác nhất phù hợp contract để tính toán.

## 15. Localized input: phải parse, validate, xác nhận rồi mới commit

### 15.1. Formatting không phải phép nghịch đảo đáng tin của parsing

Hiển thị `123.456` thành `123,46` đã **mất precision**, nên parse ngược chỉ lấy 123.46 chứ không có 123.456. Thêm vào đó, formatter có thể chấp nhận input không chuẩn, grouping có thể không strict. Vì vậy không có bảo đảm `parse(format(value)) == value` với mọi value, precision và locale. Điều đúng cần test là **giá trị trong phạm vi policy hiển thị** và **parse input hợp lệ** có thể chuyển thành model canonical nhất quán.

### 15.2. Trường nhập có state riêng

| Field | Giải thích |
| --- | --- |
| `rawText` | Những gì user đang gõ, có thể dở dang `"1,"` |
| `inputLocale` | Locale áp cho parser trong phiên nhập |
| `unitSelection` | km/mi/°C/°F… do user chọn |
| `parseStatus` | VALID/INCOMPLETE/INVALID/AMBIGUOUS |
| `canonicalValue` | Chỉ được cập nhật sau validation |
| `lastCommittedValue` | Dùng Cancel/undo không mất dữ liệu |
| `dirty` | Phân biệt user edit với render mới |

Nếu locale đổi khi còn `rawText="1,5"`, không parse string đó bằng en-US mới rồi tự lưu. Giữ input locale cũ đến khi commit hoặc giải thích cần xác nhận.

### 15.3. Định dạng mơ hồ

| Chuỗi | Có thể hiểu là | Chính sách an toàn |
| --- | --- | --- |
| `1,234` | 1234 hoặc 1.234 | Yêu cầu locale/format rõ |
| `1.234` | 1234 hoặc 1.234 | Không auto-detect từ text |
| `1 234,5` | 1234.5 hoặc invalid | Chấp nhận space grouping theo locale |
| `1,5-` | Input chưa hoàn thành | Trạng thái INCOMPLETE |
| `١٢٣٫٤٥` | 123.45 bằng Arabic digits/decimal symbol | Locale-aware parse |
| `(50,00)` | -50 accounting style | Chỉ hỗ trợ nếu form policy nêu |

Màn form có thể cung cấp ví dụ sample theo locale và keyboard decimal input nhưng không assume keyboard luôn gửi dấu thập phân đúng, đặc biệt khi user copy/paste.

### 15.4. Validate toàn chuỗi

Android `DecimalFormat.parse(text, ParsePosition)` với check `pos.index == text.length` giúp không chấp nhận suffix không hợp lệ. Tuy nhiên một số `NumberFormat` có thể parse grouping sai cấu trúc một cách linh hoạt; cần strict grammar hoặc additional validation cho high-risk forms, test Unicode spaces và minus signs. Swift `NumberFormatter.number(from:)` cũng cần kiểm acceptance rule chứ không chỉ non-nil.

### 15.5. Chặn lỗi nguy hiểm do normalization

Không mặc định xóa mọi `.`/`,`/`space` rồi dựng lại số vì có thể biến `1,5` thành 15, đảo signed value hoặc làm phá scientific notation. Nếu input có cả `.` và `,`, có thể hỗ trợ theo explicit locale, nhưng không đoán khi không có agreement. Normalization phải làm dưới contract và có tests.

### 15.6. Giữ số canonical khi user thay unit

Nếu UI đang hiển thị `20.0 °C` và user đổi thành °F, biến domain canonical vẫn `20.0 °C`, display thành `68 °F`. Nếu user sửa giá trị thành `70 °F`, lúc commit mới đổi canonical ≈ `21.111... °C` với precision/rounding được phê duyệt. Không chain conversion theo số đã làm tròn khi user đổi qua lại °C↔°F 20 lần.

### 15.7. Input date/time cần disambiguation

Date picker nên trả `LocalDate` hoặc DateComponents + calendar ID; time picker phải có timezone/case DST policy. Nếu user nhập text `03/04/2026` mà locale không rõ, yêu cầu chọn pattern/locale hoặc dùng picker, không silently chọn ngày 3/4 thay 4/3.

### 15.8. Transaction review trước lưu

Với giá tiền/áp suất có nguy cơ cao, màn xác nhận có thể hiển thị **normalized canonical value kèm currency/unit** sau parse: “Bạn nhập 1.234,50 kPa; lưu 1234.50 kPa”. Không gửi raw formatted input tới backend rồi cho server đoán locale.

### 15.9. Validation đồng nhất backend

Client UX validation giúp nhập nhanh, nhưng backend phải xác minh scale, range, allowed currency/unit, quyền user, currency of product, giá catalog và effective date. User có thể gửi request custom; parser trên client không thay authZ/domain constraints.

### 15.10. Khi chưa parse được, đừng lưu 0

`null`, invalid, incomplete và zero là bốn trạng thái khác. Không default field `pressure=0` nếu user gõ lỗi “1,2,3”, vì 0 kPa có thể kích hoạt logic cảnh báo máy thật. Giữ raw text có kiểm soát cho user sửa và không đưa PII vào crash logs.

## 16. Đơn vị đo: loại đại lượng quan trọng hơn chuỗi ký hiệu

### 16.1. Mô hình `Quantity(value, unit, dimension)`

`1200 m` là độ dài; `1200 s` là thời gian; cùng một số không đồng nghĩa. Phép cộng chỉ hợp lệ khi các quantities có dimension tương thích (ví dụ m + km sau convert), không cộng 12 °C với 3 km. Domain model phải ghi unit code/dimension trước khi tính.

### 16.2. Bốn nhóm phép đổi

| Loại | Ví dụ | Công thức |
| --- | --- | --- |
| Linear | mét → km | `km = m / 1000` |
| Linear theo hằng số | mét → mile | `mi = m / 1609.344` |
| Affine | °C → °F | `F = C × 9/5 + 32` |
| Contextual/nonlinear | dB, pH, mức tiêu thụ theo điều kiện | Cần domain model riêng |

Không dùng chung helper “nhân factor” cho nhiệt độ °C↔°F vì có offset +32. Cũng không tự quy đổi tiền tệ như linear units không cần external rate.

### 16.3. Bảng các hằng số tập luyện

| Quantity | Canonical | Biểu diễn khác | Quy đổi |
| --- | --- | --- | --- |
| Length | 1 m | kilomet | 0.001 km |
| Length | 1 mile | m | 1609.344 m (international mile) |
| Length | 1 foot | m | 0.3048 m (international foot) |
| Mass | 1 lb | kg | 0.45359237 kg |
| Temperature | 20 °C | °F | 68 °F |
| Temperature | 0 °C | K | 273.15 K |
| Pressure | 1 psi | kPa | ≈6.894757293168 kPa |

Các constant cho distance/mass quốc tế đã được định nghĩa chính xác theo hệ thống đo thông dụng; pressure PSI conversion ở đây là **giá trị xấp xỉ** cho bài tập. Domain engineering cần standards/calibration, precision và error budget thực tế.

### 16.4. Từ fixture Field Inspection

`distance=1200 m` → 1.2 km hoặc xấp xỉ **0.74565 mile**; `temperature=20 °C` → **68 °F**; `pressure=123.45 kPa` → xấp xỉ **17.9 psi**. UI có thể làm tròn 2 decimals theo quality policy nhưng backend vẫn giữ canonical `1200 m`, `20 °C`, `123.45 kPa`.

### 16.5. User preference khác an toàn nghiệp vụ

Trong giao diện người dùng thông thường, ưu tiên unit theo region/preference có thể hợp lý. Với thiết bị công nghiệp, kiểm định áp suất quy định 100–200 kPa, chỉ hiển thị 14.5–29.0 psi không nhãn kPa có thể làm kỹ thuật viên đọc nhầm tolerance; nên hiện cả hai units hoặc giữ unit domain bắt buộc.

### 16.6. Unit symbol không phải ID duy nhất

`m` có thể là mét, nhưng `M` có thể là mega-prefix trong SI; `°C` khác `C` (coulomb). “ton” có thể là metric tonne, US short ton, UK long ton; không dùng free-form translated label làm API unit code. Dùng danh sách unit codes/versioned mapping được kiểm.

### 16.7. Không làm tròn sau mỗi bước convert

`1200 m → 0.75 mi → 1.21 km` nếu làm tròn trung gian 0.75 mile đã làm lệch 1.20 km ban đầu. Quy đổi từ canonical raw mỗi lần và chỉ round khi render; nếu user sửa số hiển thị, parse theo selected unit rồi convert về canonical đúng một lần.

### 16.8. Thời điểm nào quy đổi?

Đầu vào có thể được user nhập bằng °F rồi convert thành °C trong domain sau submit. Output cho báo cáo/toàn bộ recipients có thể format theo user preference/site standard. Lưu thêm `sourceUnit`/`enteredValue` cho audit nếu nghiệp vụ cần chứng minh người đo đã nhập gì; giữ canonical cũng phải tồn tại.

### 16.9. Đơn vị số nhiều/ngữ pháp

“1 meter”, “2 meters” khác “1 mét, 2 mét” và khác tiếng Arabic; `MeasureFormat`/`MeasurementFormatter` hoặc `Measurement.FormatStyle` dùng CLDR data xử lý tên/spacing/inflection. Không nối số và một unit label hardcoded bằng một space cho mọi locale.

### 16.10. Unit tests đặt trên domain

Kiểm round-trip `canonical→alternate→canonical` trong sai số/precision cho phép, kích thước đơn vị và offset nhiệt độ, overflow, negative values (dưới 0 °C), số 0 và high precision. Không dùng chuỗi render làm expected numeric result.

## 17. Quy đổi đơn vị: ví dụ Kotlin thuần domain

### 17.1. Biểu diễn value typed

~~~kotlin
import java.math.BigDecimal
import java.math.MathContext

enum class LengthUnit { METER, KILOMETER, MILE }

data class LengthQuantity(
    val meters: BigDecimal
) {
    fun asUnit(unit: LengthUnit, mc: MathContext): BigDecimal =
        when (unit) {
            LengthUnit.METER -> meters
            LengthUnit.KILOMETER ->
                meters.divide(BigDecimal("1000"), mc)
            LengthUnit.MILE ->
                meters.divide(BigDecimal("1609.344"), mc)
        }
}

val length = LengthQuantity(BigDecimal("1200"))
val miles = length.asUnit(
    LengthUnit.MILE,
    MathContext.DECIMAL64
)
~~~

`MathContext.DECIMAL64` ở đây là **precision ví dụ** cho phép chia không kết thúc; business/engineering cần quy định precision/error tolerance cụ thể. Không dùng scientific `Double` cho giá trị tiền, và không dùng `BigDecimal.divide` không rounding mode khi thương không kết thúc.

### 17.2. Temperature °C → °F

~~~kotlin
import java.math.BigDecimal

fun celsiusToFahrenheit(celsius: BigDecimal): BigDecimal =
    celsius.multiply(BigDecimal("9"))
        .divide(BigDecimal("5"))
        .add(BigDecimal("32"))

fun fahrenheitToCelsius(fahrenheit: BigDecimal): BigDecimal =
    fahrenheit.subtract(BigDecimal("32"))
        .multiply(BigDecimal("5"))
        .divide(BigDecimal("9"), 12, java.math.RoundingMode.HALF_EVEN)

check(celsiusToFahrenheit(BigDecimal("20")) == BigDecimal("68"))
~~~

Phép ngược °F→°C thường có thập phân lặp, cần target scale/tolerance. Không chain giá trị đã render làm tròn thành raw canonical.

### 17.3. Pressure kPa → psi

~~~kotlin
import java.math.BigDecimal
import java.math.MathContext

val psiInKPa = BigDecimal("6.894757293168")
val pressureKPa = BigDecimal("123.45")
val psi = pressureKPa.divide(psiInKPa, MathContext.DECIMAL64)
~~~

Value converter không tự chọn unit; layer UI đọc user/site preference và format psi bằng NumberFormat/ICU units. Với áp suất ngưỡng bảo vệ máy, áp dụng calibration standard và không so threshold trên số 17.90 đã làm tròn.

### 17.4. Unit codes trong wire format

~~~json
{
  "pressure": {"value": "123.45", "unit": "kPa"},
  "distance": {"value": "1200", "unit": "m"},
  "temperature": {"value": "20.0", "unit": "degC"}
}
~~~

`degC` là unit code trong contract minh họa; một service có thể chọn UCUM code hoặc schema riêng có quy chuẩn rõ. Không gửi unit label localized như `"độ C"` vào API rồi yêu cầu server tự hiểu ngôn ngữ.

### 17.5. Khác biệt unit hệ US customary

Người dùng en-US có thể muốn feet/miles/°F, nhưng pressure industry có thể sử dụng psi; một số domain dùng nautical miles/knots hoặc gallons US vs imperial. Không suy toàn bộ preferences từ en-US, đặc biệt user có thể theo chuẩn SI trong phòng thí nghiệm Mỹ.

### 17.6. Bộ test chuyển đổi

Kiểm `0°C→32°F`, `20°C→68°F`, `-40°C→-40°F`, `1 mile→1609.344m`, `1 foot→0.3048m` và `1200m→1.2km`; positive/negative/zero and large values. Kết quả pressure psi phải so với tolerance đã khai, không assert string đơn vị text.

## 18. Android: hiển thị đơn vị bằng ICU `MeasureFormat`

### 18.1. Định dạng đơn vị không là phép chuyển đổi

Android ICU `MeasureFormat` (API 24+) biết cách hiển thị tên đơn vị, dấu cách, thứ tự, number/locale grammar. Nó **không nên được xem là API thực hiện mọi domain conversion**. Tính quantity trong domain rồi chọn unit muốn render, để ICU trình bày.

### 18.2. Ví dụ Kotlin ICU

~~~kotlin
import android.icu.text.MeasureFormat
import android.icu.util.Measure
import android.icu.util.MeasureUnit
import android.icu.util.ULocale
import java.util.Locale

fun formatDistanceKm(
    kilometers: Double,
    locale: Locale
): String {
    val formatter = MeasureFormat.getInstance(
        ULocale.forLocale(locale),
        MeasureFormat.FormatWidth.SHORT
    )
    return formatter.format(
        Measure(kilometers, MeasureUnit.KILOMETER)
    )
}

val label = formatDistanceKm(
    1.2, Locale.forLanguageTag("fr-FR")
)
~~~

`Double` trong mẫu chỉ cấp dữ liệu **để render unit text**, không là representation tiền hoặc canonical fixed-point quantity; khi accuracy có yêu cầu cao, duy trì BigDecimal/modeled value và chỉ chuyển sang một format-compatible type ở presentation boundary đã kiểm.

### 18.3. Độ tương thích

`android.icu` xuất hiện trên Android từ API 24; nếu minSdk thấp hơn, có thể dùng thư viện ICU4J tương thích hoặc localized resources/giải pháp khác và phải kiểm bundle size, ICU data version. Các API `android.icu.number.NumberFormatter` hiện đại có khả năng format units mạnh hơn, nhưng availability theo OS/API; không giả một snippet Android 14 chạy nguyên trên Android 7.

### 18.4. Kiểu width khác nhau

`MeasureFormat.FormatWidth.WIDE` phù hợp text dài/accessibility, `SHORT` cho màn nhỏ, `NARROW` cho UI compact. Nhãn ngắn có thể gây ambiguity như `m`, `min`; chọn width theo context và không cắt thông tin safety-critical.

### 18.5. Format compound units

“km/h”, “m/s”, “L/100 km”, “kWh” cần unit type/compound rules đúng. Không dựng những nhãn bằng raw concatenation như `"km"+" / "+"hour"` rồi đòi CLDR plural/spacing đúng mọi ngôn ngữ; nếu API thiếu unit phức hợp, dùng localized resources có QA.

### 18.6. Khi user chọn unit trong settings

Change từ “distance km” sang “mi” phải đổi số bằng canonical converter (`1200 m→0.74565 mi`) và rerender mọi label, không mutate Room `distanceMeters`. Form đang nhập cần confirm/carry raw input unit cũ để tránh âm thầm đổi `1,2 km` thành `1,2 mi`.

### 18.7. Nhiệt độ và offset

`MeasureUnit.CELSIUS`/`FAHRENHEIT` chỉ định labels cho temperature. Đổi °C→°F cần phép `×9/5+32` ở domain hoặc converter typed đã kiểm. Một helper “nhân factor” chung cho tất cả units sẽ sai tại nhiệt độ 0°C (đáng lẽ 32°F).

### 18.8. Phân nhóm theo device locale

Một tablet chọn `en-US` nhưng kỹ thuật viên sử dụng chuẩn SI cần kPa/km/°C. Format theo locale cho dấu/grammar, chọn **unit theo user/site preference** để đáp an toàn. Không tự đọc GPS để đoán unit.

## 19. iOS: `Measurement`, `Measurement.FormatStyle` và `MeasurementFormatter`

### 19.1. Measurement typed

Foundation `Measurement<UnitLength>` gắn value với dimension, có thể `converted(to:)`. Swift `Measurement.FormatStyle` hiện đại hỗ trợ locale/unit usage/width; `MeasurementFormatter` là cách truyền thống. **Không dùng một Measurement không rõ unit làm number generic để gửi backend**.

### 19.2. Swift format theo unit đã cho

~~~swift
import Foundation

let distance = Measurement(
    value: 1.2,
    unit: UnitLength.kilometers
)

let frText = distance.formatted(
    .measurement(width: .abbreviated, usage: .asProvided)
        .locale(Locale(identifier: "fr_FR"))
)

let miles = distance.converted(to: .miles)
let usText = miles.formatted(
    .measurement(width: .abbreviated, usage: .asProvided)
        .locale(Locale(identifier: "en_US"))
)
~~~

`usage: .asProvided` cho phép dùng unit đã chọn thay vì dựa automatic usage conversion; theo API support của iOS. Domain vẫn lưu `distance=1200 m`. Không hardcode output text kỳ vọng vì CLDR spaces/symbols có thể đổi.

### 19.3. `MeasurementFormatter` legacy

~~~swift
import Foundation

let formatter = MeasurementFormatter()
formatter.locale = Locale(identifier: "vi_VN")
formatter.unitStyle = .medium
formatter.unitOptions = .providedUnit

let temperature = Measurement(
    value: 20.0,
    unit: UnitTemperature.celsius
)
let label = formatter.string(from: temperature)
~~~

`.providedUnit` giữ unit đầu vào; nếu cần phép chuyển sang °F phải explicit `temperature.converted(to: .fahrenheit)` trước. Hãy kiểm iOS deployment target/API versions và kiểu result trên thiết bị thật.

### 19.4. Precision và kiểu Double

Foundation `Measurement` thường lưu `Double`. Với số đo cảm biến có tolerance, có thể chấp nhận trong view; đối với monetary values không dùng Measurement. Nếu giá trị canonical pressure cần precision thập phân bất biến, giữ Decimal/NSDecimalNumber trong model và chuyển ở presentation với error bound rõ.

### 19.5. Đơn vị do hệ thống gợi ý

`Measurement.FormatStyle` có `usage` để thể hiện context (distance, person height…), giúp chọn unit theo locale; nhưng app công nghiệp vẫn có thể yêu cầu fixed kPa/°C. API có unit preference default chứ không thay business contract.

### 19.6. Định dạng thành nhiều dòng và Dynamic Type

Ở iPhone nhỏ, “1.200 m” có thể phù hợp hơn “1,2 kilomet”, nhưng VoiceOver cần đọc giá trị đầy đủ. Dynamic Type làm chuỗi tăng chiều dài; kiểm wrapping, number/units không tách không phù hợp và RTL khi có.

### 19.7. SwiftUI binding

Nếu form dùng `@State` chứa `Double` gắn `TextField(value:format:)`, hãy xác định locale parsing/formatter behavior và xử lý invalid edits; với price dùng Decimal, với engineering threshold dùng canonical quantity. State không được silently round khi view redraw.

### 19.8. Các ca negative

Kiểm 20°C thành 68°F; 1200m→1.2km/0.74565mi; temperature negative; user thay region nhưng giữ explicit kPa; `NaN` trong measurement không đi tới backend; iOS foreground locale change cập nhật label không làm mất form edits.

## 20. Precision, cảm biến và kiểm định kỹ thuật

### 20.1. Độ chính xác dữ liệu đo có nguồn

Sensor có resolution và calibration error khác formatter. Nếu thiết bị đo áp suất chính xác ±0.05 kPa, hiển thị 8 decimals không làm phép đo chính xác hơn; nếu hiển thị quá ít decimals có thể che dấu vượt ngưỡng. Product owner/engineer cần xác định **significant digits, tolerance, rounding và unit**.

### 20.2. So ngưỡng trước format

~~~text
rawPressureKPa = 123.456
limitKPa = 123.455
rawPressureKPa > limitKPa   -> TRUE (if exact decimals)
display(2 decimals)        -> "123,46 kPa"
~~~

Nếu chỉ so `"123,46"` với `"123,46"` trên màn thì sẽ không phát hiện raw value vượt limit. Domain validator phải dùng canonical precision thích hợp, không lấy output formatter.

### 20.3. Không so bằng text sau chuyển đổi

`1200 m` và xấp xỉ `0.74565 mi` cùng đại lượng; string numeric khác không là mismatch. Nếu QA so exact text, cần tính đến locale/unit/CLDR. Với phép conversion, assert difference ≤ tolerance và correct dimension.

### 20.4. Negative/zero, offset units

`-40°C = -40°F` là điểm cố định hữu ích để test converter. `0°C = 32°F`, nên test sẽ bắt ngay helper linear sai. `0 K` tương ứng −273.15°C; nếu domain giới hạn temperature không âm Kelvin, validation phải diễn đạt bằng quantity canonical.

### 20.5. User nhập đơn vị khác chuẩn backend

User U8 nhập `70°F`. Parser lấy locale en-US + unit °F, chuyển canonical °C khoảng 21.111111..., lưu theo precision policy; không để backend nhận number `70` với unit `degC`. Màn confirm có thể hiện “70°F (~21,1°C)” và nhãn rõ cho kỹ thuật viên.

### 20.6. Sai đơn vị nghiêm trọng hơn sai dấu

Lỗi áp suất 10 bar bị gửi 10 kPa tương đương lệch 100 lần; có thể gây hư thiết bị. API nên validate unit code, dimension, plausible bounds, sensor range và high-risk confirmation; không tự giả unit bị thiếu = kPa trong tất cả clients.

### 20.7. Consistency across services

Nếu Android SDK gửi kPa và iOS SDK gửi Pa, backend phải có schema typed và normalization; báo cáo dữ liệu giữa hai platform không được so raw numbers trực tiếp. Test cross-platform cùng fixture áp suất `123.45 kPa`.

### 20.8. Kỹ thuật audit

Lưu entry unit/source raw khi cần truy xuất, canonical quantity, converter version, rounding policy và server accepted revision. Không log raw GPS/ảnh chỉ vì measurement association; link bằng opaque inspection ID có phân quyền.

## 21. Unicode, RTL và ký hiệu số trong giao diện đa ngôn ngữ

### 21.1. Unicode không bằng ASCII

Dấu thập phân, grouping, minus, percent và digits có thể dùng ký tự khác dấu `.`/`,`/`-` ASCII; khoảng cách có thể là U+00A0 (NBSP) hoặc U+202F (narrow NBSP). Một regex chỉ cho `[0-9.,-]` có thể chặn người dùng hệ chữ số bản địa. Parser cần hỗ trợ theo locale/control policy và normalize có kiểm soát.

### 21.2. Bidirectional text

Trong giao diện `ar-EG`, văn bản chạy phải-sang-trái nhưng số, ID phiếu `INSP-0204`, ISO dates và currency code có thành phần trái-sang-phải. Nếu nối thô vào một sentence, dấu trừ hoặc ký hiệu currency có thể hiển thị sai vị trí. Dùng **Unicode bidi isolation** và platform text layout APIs, không đảo ngược chuỗi bằng `reversed()`.

### 21.3. Android bidi helper

AndroidX `BidiFormatter`/`TextDirectionHeuristicsCompat` hỗ trợ bọc đoạn text với Unicode direction marks/isolation theo context. Chỉ định locale/direction của container, dùng formatter tạo number/currency string trước, rồi bao đoạn LTR/RTL khi cần. Không dùng `BidiFormatter` như parser, và không chèn control characters từ user input chưa kiểm.

### 21.4. iOS bidi và attributed text

SwiftUI/UIKit text layout áp Unicode bidi algorithm; với sự kết hợp Arabic text + ISO code/time/transaction ID cần QA trên thiết bị/VoiceOver. Khi cần isolation, sử dụng text direction/attributed string capabilities phù hợp iOS version, không thêm LRM/RLM thủ công vào **canonical values** hoặc storage keys.

### 21.5. Negative number và symbol

Trong RTL context, “−123,45 kPa” có thể trông như dấu âm ở phía khác; tests phải kiểm semantic sign, speech output và thứ tự field. Không dùng screenshot pixel-only để kiểm negative sign: đọc model numeric và UI accessibility semantics.

### 21.6. Font fallback

Số Arabic-Indic, ký hiệu `₫`, `℃`, `°F`, thin spaces, superscripts và exponent có thể thiếu glyph ở một font custom. Test fallback fonts, Dynamic Type, Android font scale, italic/weight, dark mode và word wrapping; không thay ký hiệu không render được bằng chuỗi mơ hồ.

### 21.7. So sánh locale và dữ liệu

`String.lowercase()` có thể thay casing theo locale (ví dụ Turkish dotted/dotless i); **không dùng locale-aware casing để xử lý currency code, ISO time zone ID hoặc opaque operation ID**. Domain IDs cần normalization/case rules do protocol quy định; locale formatting dành cho người đọc.

### 21.8. Chống ký tự điều khiển nguy hiểm

User input có thể chứa zero-width, bidi override, nonbreaking spaces hoặc mixed-script homoglyphs. Với số tiền/áp suất cần parser allowlist Unicode numeric syntax theo locale, phát hiện các control characters không được phép và báo lỗi thay vì sanitize bất ngờ. Không copy raw untrusted string vào invoice/notification text làm rối dấu trừ.

## 22. Offline-first, vòng đời và đổi locale khi đang dùng

### 22.1. Data layer không phụ thuộc format

Room lưu `pressure.value="123.45"` và `unit="kPa"`, SwiftData lưu `Decimal`/canonical string tương ứng; ngày lưu `Instant/LocalDate` typed, tiền `amount+currency`. User đổi app language từ vi-VN sang en-US **chỉ invalidates presentation**, không migrate mọi business records.

### 22.2. Một outbox operation vẫn giống nhau

~~~json
{
  "operationId": "op-82",
  "inspectionId": "INSP-0204",
  "baseRevision": 7,
  "pressure": {"value": "123.45", "unit": "kPa"},
  "capturedAt": "2026-12-15T08:30:00Z",
  "state": "PENDING_SYNC"
}
~~~

`op-82` retry trước/sau locale change hoặc mạng reconnect vẫn gửi cùng payload canonical/idempotency key. Không xây lại operation từ `TextField.text` sau khi app restart và không gửi strings “123,45” tùy locale.

### 22.3. App update từ phiên bản cũ

Giả sử bản 1.8.0 lưu 1.000 phiếu U7, 200 pending ops, riêng một cột legacy `"1.234,50"` không có locale metadata. Migration 1.9.0 không được đoán đây là 1234.5 hay định dạng khác. Nếu có reliable source locale per record, migrate dưới test/backup; nếu ambiguous, preserve original raw, flag for review và không tự overwrite dữ liệu/clear database.

### 22.4. Process death/background

Android Activity/Compose có thể recreate khi per-app language thay; iOS SwiftUI views có thể redraw khi environment locale đổi. ViewModel/State restoration phải giữ raw incomplete edits có input locale metadata, đúng auth scope và domain canonical commit state. WorkManager/BackgroundTasks chạy ngoài UI không được phụ thuộc singleton formatter locale đã bị đổi trong process khác.

### 22.5. Timezone thay trong quá trình offline

User U7 ghi phiếu lúc `capturedAt=...Z` với zone site VN, rồi bay sang Mỹ khi máy vẫn offline. Khi mở history, có thể render theo zone mới, nhưng backend event instant và `inspectionDate` theo site không được sửa. Đặc biệt photo EXIF/OS timestamps khác timezone presentation cần policy rõ.

### 22.6. Multi-account U7/U8

User U7 chọn hiển thị psi, U8 chọn kPa trên cùng tablet. Khi đổi account, tải preference đúng phạm vi, cancel stale callbacks và không lấy raw draft của U7 để tạo preview U8. Không gắn user preference vào app-global singleton thiếu tenant/account key rồi gây leak.

### 22.7. Đồng bộ conflict

Server revision 8 thay áp suất, device offline base revision 7 có user nhập 18 psi. Trước upload chuyển canonical kPa, gửi base revision và operation ID; backend xử lý conflict theo rules. **Không** coi “18.0” raw có cùng value với “18 kPa”; source unit bắt buộc để giải quyết.

### 22.8. Tránh đổi giá trị do rounding nhiều lần

Mỗi lần user đổi kPa↔psi, UI render từ **canonical 123.45 kPa**. Nếu app serialize lại display string sau mỗi recomposition, sau nhiều lần rounding có thể drift; test 100 lần toggle units/locale rồi so DB bytes/canonical value không đổi.

### 22.9. Test upgrade-in-place

~~~text
Given 1.8.0 with U7:
  1000 inspection rows, 200 pending operation IDs,
  INSP-0204 revision=7, pressure=123.45 kPa,
  capturedAt=2026-12-15T08:30:00Z.
When update in-place to 1.9.0 without uninstall:
  change app language vi-VN -> en-US,
  change unit display kPa -> psi,
  change device timezone VN -> US,
  kill and relaunch process while offline.
Then all raw records/IDs remain intact.
  Only localized labels/converted views change.
  Reconnect sync is idempotent and auth-scoped.
  No user data is lost or leaked to U8.
~~~

### 22.10. Không hứa background sync đúng phút

WorkManager/BackgroundTasks bị OS/network/battery constraints điều phối, không bảo đảm chạy ngay khi user đổi locale/zone. UX trạng thái `Saved locally` và `Pending sync` phải localizable nhưng không được đổi thành `Synced` trước server acceptance.

## 23. Privacy, quyền và nội dung thông báo

### 23.1. Không cần GPS cho formatting

Để format đơn vị theo preference, app có thể đọc locale/region settings mà không yêu cầu precise location. Múi giờ system và zone site user chọn đủ cho nhiều use cases. Đừng dùng location permission để đoán quốc gia khi không có business reason; privacy disclosure phải phản ánh data flows thực.

### 23.2. Locale/zone là metadata cũng có thể nhạy cảm

Locale như `ar-EG` hoặc zone như `Asia/Ho_Chi_Minh` không nhất thiết nhận diện một người, nhưng khi kết hợp device/account/time có thể tăng nguy cơ profiling. Telemetry chỉ thu coarse locale/zone khi thực sự cần debug, dưới privacy/access/retention policy; không tạo user fingerprint từ locale+OS+device+location.

### 23.3. Thông báo đẩy

Backend có thể gửi payload canonical (instant, amount, currency) rồi app render theo local preference khi nhận; nhưng OS có thể hiển thị push khi app chưa chạy hoặc server đã render copy. Nếu server render, cần biết preferred language/zone/currency code **được cấp quyền lưu**, không đoán theo IP. Không gửi ảnh/tên khách/precise site location vào notification khi privacy lockscreen hạn chế.

### 23.4. Email và hóa đơn

Email/PDF có thể cần snapshot locale, legal jurisdiction, issue timestamp/zone và currency format. Không tự render lại hóa đơn đã ký theo locale mới và làm thay đổi ngữ nghĩa; lưu numeric canonical values và bản render có metadata/issue time nếu audit cần.

### 23.5. Validation server-side

Client gửi `currency="VND"`, `unit="kPa"` hoặc `timeZone="Asia/Ho_Chi_Minh"` như data, nhưng server phải xác minh currency được phép, unit dimension, time zone identifier và business cutoff independently. Never rely on user locale to authorize price or entitlement.

### 23.6. Content descriptions/accessibility

Android `contentDescription`/Compose `semantics` và SwiftUI `accessibilityLabel` cần dùng localized formatter/measurement semantics. Ngày, đơn vị, giá và dấu âm phải được screen reader đọc rõ; không thiết lập voice label luôn tiếng Anh trong màn tiếng Việt.

### 23.7. Một input sai đơn vị là sự cố an toàn

Nếu 18 psi được ghi thành 18 kPa, có thể gây sai kết quả kiểm định. Đây là domain/data integrity issue cần prevent/validate/reconcile, không là “UI cosmetic bug”. Tạo incident, preserve canonical/source values, không âm thầm sửa hàng loạt dữ liệu production mà chưa xác minh.

### 23.8. Logs không lưu raw business data

Format error logs nên ghi `error_code=INVALID_DECIMAL`, `locale=vi-VN` (nếu cần), `unit_dimension=pressure`, app build/OS/formatter version; không log toàn bộ raw phiếu, giá bí mật, GPS hoặc account identifiers. Khi cần debug bằng chứng cụ thể, dùng synthetic fixtures và access control.

## 24. Hiệu năng, caching và thay đổi CLDR/ICU theo OS

### 24.1. Không format mọi frame

Compose recompose/SwiftUI redraw có thể xảy ra thường xuyên; tạo hàng nghìn `DateFormatter`/`NumberFormatter` mỗi frame có thể tăng CPU/GC. Format theo state được memoize hoặc sử dụng `FormatStyle` value APIs, nhưng cache phải có key **locale + timezone + calendar + currency + unit + precision + policy version**.

### 24.2. Formatter mutable và thread-safety

Android `NumberFormat`/`DecimalFormat` là objects có mutable settings; không shared mutable singletons giữa coroutine workers/threads rồi đổi `currency` theo account. `DateTimeFormatter` của java.time immutable/thread-safe để share khi có đúng locale/zone context. Foundation FormatStyle value types dễ reuse theo config; DateFormatter có caching/OS guarantees riêng, tránh mutate shared instance concurrent.

### 24.3. Caching phải invalidate

Thay per-app language, region, time zone, 12/24h, calendar, currency display policy hoặc unit selection phải invalidate formatted cache. Một object `CachedTimeFormatter` được tạo lúc app `en-US`, sau user chuyển `vi-VN` mà vẫn giữ string cũ là bug quốc tế hóa dù domain data đúng.

### 24.4. CLDR/ICU version có thể thay

Apple/Android update OS có thể đổi currency symbol, spacing, timezone name hoặc preferred formats. Unit tests không nên assert string pixel-perfect cho mọi locale/OS trừ khi có snapshot pin rõ; assert semantics và dùng controlled fixtures cho visual regression. Release notes về platform versions/ICU data là phần cần cân nhắc khi phân tích bug “format đổi sau OS update”.

### 24.5. Benchmark danh sách dài

Màn 1.000 phiếu có timestamps và pressures, tạo formatter mới cho từng row có thể gây chậm scroll. Tách precomputed display model dưới cùng context key, sử dụng list virtualization/recycling, memoize theo item revision/locale/zone/unit. Không cache JSON canonical dưới display key rồi vô tình biến đổi source.

### 24.6. Locale change không làm mất draft

Android AppCompatDelegate changing app language thường recreate Activity; iOS update environment locale có thể redraw toàn bộ view. View state cần giữ `rawText`/`inputLocale`, parsed value, dirty flags, pending DB writes và account scope; không gắn form state vào formatter object chỉ tồn tại trong view instance.

### 24.7. Snapshot visual QA

Screenshot tests với `vi-VN, en-US, fr-FR, ar-EG`, light/dark, Dynamic Type/large fonts, iPhone/iPad/tablet/RTL và negative amounts. Kiểm labels/units không bị truncation; snapshot expected có thể thay theo OS CLDR, cần review intentional changes.

### 24.8. Kiểm dữ liệu sau khi đổi OS

Sau nâng Android/iOS, mở phiếu cũ để so canonical DB record và normalized output; thay đổi format hợp lý do CLDR không đồng nghĩa mất dữ liệu. Nếu client persisted display string, đây là lỗi kiến trúc cần migration/compatibility policy chứ không chỉ “fix screenshot”.

## 25. Mười hai tình huống lỗi định dạng trong ứng dụng di động

### 25.1. Case A — Khoản thu VND trên máy vùng Mỹ

**Given:** Server trả `{"amount":"1250000","currency":"VND"}`, iPad dùng `en-US`. **Sai:** App thấy region US rồi gắn currency USD, hiển thị $1,250,000. **Đúng:** Giữ VND, sử dụng currency formatter cho en-US với code `VND` và không tự đổi tiền; nếu cần convert phải dùng FX quote/consent/fee policy riêng. **Bằng chứng:** parsed Money canonical giữ 1.250.000 VND sau đổi locale và retry.

### 25.2. Case B — Ngày bị lùi khi chuyển timezone

**Given:** `inspectionDate=2026-12-15`, app parse thành `2026-12-15T00:00:00Z` rồi hiển thị ở `America/Los_Angeles`. **Sai:** UI hiện 14/12/2026 và backend overwrite ngày kiểm tra. **Đúng:** Date-only typed không bị timezone conversion; dùng `LocalDate`/DateComponents + calendar mapping; `capturedAt` mới là instant được hiển thị theo zone. **Bằng chứng:** ngày nghiệp vụ giữ 15/12 khi mở ở Mỹ.

### 25.3. Case C — Giờ 01:30 có hai nghĩa

**Given:** Khách hàng New York đặt lịch 01:30 ngày 03/11/2024. **Sai:** Gán UTC không hỏi. **Đúng:** Detect fold (hai valid offsets), user/business chọn first/second occurrence và hiển thị zone/offset để xác nhận. **Bằng chứng:** hai instants 05:30Z và 06:30Z được phân biệt, lịch lặp qua DST có policy.

### 25.4. Case D — Giờ 02:30 không tồn tại

**Given:** Lịch giao ca tại New York 10/03/2024 02:30. **Sai:** Tự tạo instant rồi thông báo user đã chọn giờ khác. **Đúng:** Detect gap (0 offsets), reject hoặc đề xuất 03:30 theo policy có xác nhận. **Bằng chứng:** validation message theo locale, không silently shift.

### 25.5. Case E — Áp suất sai 1.000 lần vì dấu phân cách

**Given:** User nhập `1.234,5` theo `vi-VN` với ý nghĩa 1234.5 kPa. Parser en-US có thể hiểu khác/parse một phần. **Sai:** Loại bỏ punctuation rồi lưu 12345 hoặc 1.2345 kPa. **Đúng:** Parse strict dưới input locale, kiểm grouping, canonical decimal `"1234.5"` và unit kPa; kiểm threshold/confirm. **Bằng chứng:** server và Room cùng value, không text localization.

### 25.6. Case F — Tính tiền bị lỗi do Double

**Given:** Discount fraction 0.125 trên fee 1.250.000 VND. **Sai:** Lấy Double render round-trip làm phép tính hoặc gọi percent formatter rồi parse `"12,5%"` thành 12.5. **Đúng:** Decimal/BigDecimal + explicit money rounding, discount 156.250 VND, còn 1.093.750 VND. **Bằng chứng:** unit tests và backend ledger đối soát.

### 25.7. Case G — Ảnh báo cáo °F nhưng API vẫn nghĩ °C

**Given:** U8 nhập `70 °F` trên iPad; code gửi `{"value":"70","unit":"degC"}`. **Sai:** Server lưu nhiệt độ vượt mức. **Đúng:** Parse °F, convert canonical °C ≈21.111..., ghi unit/precision policy, confirm UI. **Bằng chứng:** domain typed value và source unit metadata.

### 25.8. Case H — User đổi ngôn ngữ khi còn nhập số

**Given:** U7 đang gõ `"1,5"` ở vi-VN, đổi app language sang en-US giữa phiên. **Sai:** Reparse text theo en-US hoặc xóa form khi Activity recreate. **Đúng:** Lưu raw text + input locale, commit theo locale gốc hoặc yêu cầu review, giữ typed state qua lifecycle. **Bằng chứng:** cancel/submit có đúng semantics, chưa nhập xong không lưu 0.

### 25.9. Case I — Migration parse tiền legacy không có locale

**Given:** Room bản 1.8.0 lưu `"1.234"` dưới một cột tiền mà không có currency/locale. **Sai:** Script migration assume dấu chấm là decimal separator rồi chuyển thành 1.234 VND. **Đúng:** Dừng record mơ hồ, giữ raw snapshot, tìm nguồn currency/locale có chứng cứ, tạo exception/review flow. **Bằng chứng:** 1.000 records/200 pending không mất, các ambiguities không bị sửa thầm.

### 25.10. Case J — RTL làm dấu âm bị đặt sai

**Given:** Arabic locale hiển thị hoàn tiền âm `-50 USD` bên cạnh transaction ID LTR. **Sai:** Đảo ngược toàn chuỗi hoặc tự chèn dấu `-` mà không cô lập bidi. **Đúng:** Formatter tiền địa phương + Unicode bidi isolation trong UI, screen reader đọc số âm đúng, canonical ledger signed value không đổi. **Bằng chứng:** visual + accessibility tests trên ar-EG.

### 25.11. Case K — API retry gửi chuỗi localization

**Given:** Outbox ghi áp suất `123.45 kPa`, app đổi locale vi-VN sang fr-FR khi offline rồi reconnect. **Sai:** Rebuild payload từ label `"123,45 kPa"` và backend parse sai. **Đúng:** Retry canonical quantity+unit+operation ID ban đầu; locale chỉ rerender. **Bằng chứng:** backend accepted one operation, không duplicate/rounding drift.

### 25.12. Case L — ICU update thay spacing mà QA báo lỗi sai

**Given:** Sau nâng OS, iOS en-US/Android fr-FR đổi narrow no-break space trong currency label; monetary canonical values/units vẫn đúng. **Sai:** Gọi đây là “mất tiền” vì pixel snapshot khác. **Đúng:** Phân biệt intentional locale data change vs domain regression; update visual baseline có review, test semantic amount/currency/negative sign. **Bằng chứng:** numeric round-trip và accessibility pass.

### Lưu ý điều tra các tình huống

Với mỗi case ghi **raw canonical → input locale/zone/unit → formatter/parser API/version → rendered view → server accepted value**, xác định điểm gây thay đổi semantics. Nếu thiếu evidence về original locale hoặc currency, kết luận đúng là **chưa đủ dữ liệu để chuyển đổi an toàn**, không tự đoán để “qua test”.

## 26. Ma trận 80 ca kiểm thử định dạng Android/iOS

Các mã **LOC-01 đến LOC-80** là **test specifications**, chưa chạy trên thiết bị/simulator hoặc backend production. Mỗi ca chỉ được đánh **PASS** sau khi ghi platform/build, OS/API/ICU version, locale, calendar, zone, currency/unit preference, input canonical, expected **semantic outcome**, observed output/round-trip, log redacted và tester. Nếu không có thiết bị/không đủ quyền/không biết original locale, ghi **NOT_RUN/BLOCKED/AMBIGUOUS**, không bịa kết quả.

### 26.1. Locale, language, zone và calendar (LOC-01 đến LOC-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-01 | App vi-VN, region máy US | Formatter UI dùng policy locale đúng |
| LOC-02 | App đổi vi-VN→en-US khi form dirty | State không mất, reparse không sai |
| LOC-03 | iOS `Locale.current` không cùng quốc gia với zone | Hiển thị theo explicit zone |
| LOC-04 | Android AppCompat per-app locale thay | Configuration change không xóa draft |
| LOC-05 | Background worker khác Activity locale | Export dùng locale được truyền |
| LOC-06 | `ar-EG` với numbering Arabic digits | UI/input hiểu digits hợp lệ |
| LOC-07 | `th-TH` Buddhist calendar preference | Năm hiển thị có calendar ID đúng |
| LOC-08 | Backend ISO Gregorian ngày thuần lịch | Ngày không đổi khi timezone máy đổi |
| LOC-09 | Lịch tuần first day khác region | Grid dùng calendar/week rules |
| LOC-10 | User chọn 12h trên en-US/24h trên vi-VN | Hour preference được tôn trọng |
| LOC-11 | Đổi OS version có CLDR data mới | Semantics giữ, snapshot có review |
| LOC-12 | Locale/zone không hợp lệ từ API | Reject/fallback được kiểm, không crash |

### 26.2. Instant, LocalDate, DST và thời gian (LOC-13 đến LOC-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-13 | `2026-12-15T08:30:00Z` trên vi-VN/VN | Render 15:30 same instant |
| LOC-14 | Same instant ở Los Angeles | Render zone đúng, UTC không đổi |
| LOC-15 | `inspectionDate=2026-12-15` ở US UTC− | Vẫn là ngày 15/12 domain |
| LOC-16 | New York 2024-03-10 02:30 | Detect gap, không silently assign |
| LOC-17 | New York 2024-11-03 01:30 | Detect fold, chọn offset theo policy |
| LOC-18 | Recurring 08:00 qua DST | Giữ wall time theo zone |
| LOC-19 | Duration 24h qua DST | Giữ elapsed 86.400 giây |
| LOC-20 | Leap day 2024-02-29 | Accept valid, reject 2023-02-29 |
| LOC-21 | Week-year `YYYY` tại year boundary | Không dùng sai cho calendar date |
| LOC-22 | API UTC Z và fractional seconds | Round-trip exact theo precision |
| LOC-23 | User đổi timezone khi app background | Render mới, historical instant nguyên |
| LOC-24 | Calendar billing cutoff theo site zone | Exclusive next-day boundary đúng |

### 26.3. Số, phần trăm và parser (LOC-25 đến LOC-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-25 | Canonical 1234567.89 vi-VN/en-US/fr-FR | Grouping/decimal theo locale |
| LOC-26 | `1,234` nhập không rõ locale | Không auto-detect ngầm |
| LOC-27 | `1.234,5` under vi-VN | Parse canonical 1234.5 |
| LOC-28 | `1,234.5` under en-US | Parse canonical 1234.5 |
| LOC-29 | `12abc` trong ô nhập số | Full-consumption validation reject |
| LOC-30 | Numbering Arabic-Indic digits | Parser hỗ trợ theo policy |
| LOC-31 | Unicode NBSP/narrow space grouping | Parser/formatter không làm mất số |
| LOC-32 | `0.125` fraction as percent | Hiển thị 12.5%, không 0.125% |
| LOC-33 | `NaN`/`Infinity`/overflow | Không commit domain quantity |
| LOC-34 | Negative sign/accounting style | Giá trị âm đúng, bidi đọc được |
| LOC-35 | User gõ dấu decimal rồi chưa xong | INCOMPLETE, không default 0 |
| LOC-36 | Format 123.456 với 2 decimals | Domain vẫn 123.456 |

### 26.4. Tiền tệ, làm tròn và tài chính (LOC-37 đến LOC-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-37 | Price 1.250.000 VND trên en-US | Code VND giữ nguyên, không biến USD |
| LOC-38 | Currency không được gửi cùng amount | Reject/require code |
| LOC-39 | VND vs JPY vs USD vs KWD | Fraction digits theo policy đúng |
| LOC-40 | Currency `$` mơ hồ | Có ISO code/nguồn đủ để biết currency |
| LOC-41 | BigDecimal 0.1+0.2 | Exact decimal 0.3 |
| LOC-42 | Rounding 1.005 HALF_EVEN 2 digits | 1.00, không default arbitrary |
| LOC-43 | Rounding 1.005 HALF_UP 2 digits | 1.01 |
| LOC-44 | Three invoice lines 0.335 USD | Per-line vs total rounding được phân biệt |
| LOC-45 | Discount 12.5% trên 1.250.000 VND | 156.250 giảm, 1.093.750 còn |
| LOC-46 | Negative refund amount | Signed ledger + localized label đúng |
| LOC-47 | Cộng 100 USD và 100 EUR | Không sum raw 200 without FX |
| LOC-48 | App Store/Play price localized | Store-verified currency/value/scale giữ |

### 26.5. Đơn vị đo và physical quantities (LOC-49 đến LOC-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-49 | Distance 1200 m chọn km | Hiển thị 1.2 km, raw 1200 m |
| LOC-50 | Distance 1200 m chọn mile | Khoảng 0.74565 mi, tolerance đúng |
| LOC-51 | 1 mile → meters | 1609.344 m |
| LOC-52 | 1 foot → meters | 0.3048 m |
| LOC-53 | 20°C → Fahrenheit | 68°F |
| LOC-54 | 0°C → Fahrenheit | 32°F, bắt lỗi linear converter |
| LOC-55 | -40°C → Fahrenheit | -40°F |
| LOC-56 | U8 nhập 70°F | Canonical ≈21.111...°C với scale policy |
| LOC-57 | Pressure 123.45 kPa → psi | ≈17.9 psi, raw kPa giữ |
| LOC-58 | UI toggle kPa/psi 100 lần | Không drift canonical value |
| LOC-59 | User nhập 18 psi, API unit kPa | Convert và gắn unit, không gửi 18 kPa |
| LOC-60 | Unit code missing/unknown | Validate/reject, không đoán |

### 26.6. Offline, privacy, RTL và lifecycle (LOC-61 đến LOC-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-61 | Room lưu 1000 records khi đổi locale | Không rewrite canonical fields |
| LOC-62 | 200 pending U7 trước app upgrade | IDs và payload canonical giữ đủ |
| LOC-63 | Offline retry sau đổi vi→en-US | Same op ID và unit/currency |
| LOC-64 | Legacy `"1.234"` không có locale | Ambiguous quarantine, không tự đoán |
| LOC-65 | U7 logout/U8 login preference | Không leak unit/record scope |
| LOC-66 | iOS SwiftUI redraw form raw text | Không double parse/rounding drift |
| LOC-67 | Android Activity recreate do locale change | Edit state không mất |
| LOC-68 | ar-EG RTL + LTR inspection ID | Bidi isolation/semantics đúng |
| LOC-69 | VoiceOver/TalkBack đọc tiền/°F | Đọc đầy đủ sign/unit/currency |
| LOC-70 | High-contrast font thiếu glyph ₫ | Fallback glyph/label hợp lệ |
| LOC-71 | Locale formatting không cần GPS | Không xin location permission |
| LOC-72 | Error log có raw ảnh/GPS/token | Redaction/privacy gate fail |

### 26.7. API, hiệu năng, quan sát và phát hành (LOC-73 đến LOC-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| LOC-73 | API nhận localized `"123,45"` thay decimal | Contract validation reject |
| LOC-74 | Backend price/currency do client tự sửa | Server-authoritative catalog validate |
| LOC-75 | Sort danh sách ngày bằng localized strings | Chuyển typed sorting đúng |
| LOC-76 | Màn 1000 rows tạo formatter mỗi redraw | Cache/performance regression detect |
| LOC-77 | Formatter cache key thiếu zone/unit | Invalidation khi preference đổi |
| LOC-78 | OS/CLDR update làm spacing đổi | Semantic QA tách visual snapshots |
| LOC-79 | Server nhận 18 psi và 18 kPa | Hai đại lượng được phân biệt/convert |
| LOC-80 | Release QA/handover đa locale | Android/iOS matrix, owner, status, evidence |

### 26.8. Một ca Given–When–Then chi tiết

~~~text
ID: LOC-63-LOCALE-CHANGE-WITH-DURABLE-OUTBOX
Product: Field Inspection (synthetic)
Platform: Android Room + WorkManager; mirror on iOS SwiftData
Given:
  U7 has 1000 inspection rows and 200 pending operation IDs.
  INSP-0204 revision 7, pressure 123.45 kPa.
  capturedAt = 2026-12-15T08:30:00Z.
  Fee amount=1250000, currency=VND.
When:
  Disable network.
  Change app language vi-VN to en-US.
  Change unit preference kPa -> psi.
  Change timezone VN -> America/Los_Angeles.
  Kill/relaunch app and upgrade in place if testing migration.
  Reconnect and retry the durable outbox.
Then:
  Same 1000 records and 200 operation IDs remain.
  DB canonical pressure 123.45 kPa and VND amount stay exact.
  Same instant remains UTC; locale labels may differ.
  No duplicate server operations and no U7->U8 data leak.
  Work retries use canonical values, not display strings.
Evidence:
  Redacted DB counts, operation ID hashes, API contract assertions,
  device locale/zone/unit screenshot and backend accept logs.
Status: NOT_RUN until executed in authorized synthetic lab.
~~~

### 26.9. PASS nào phải ưu tiên?

Nếu `LOC-38`, `LOC-59`, `LOC-62` hay `LOC-65` fail, có thể xảy ra **sai tiền, sai đơn vị, mất offline data hoặc rò account**; cần No-Go/contain thay vì tiếp tục chỉ sửa visual screenshots. Các case chỉ là **đặc tả**, không phải bằng chứng đã chạy tests hoặc Apple/Google QA đã chấp nhận.

## 27. Checklist nghiệm thu quốc tế hóa ngày giờ, số, tiền và đơn vị

### 27.1. Data model và API

- [ ] `Instant`, `LocalDate`, `LocalTime`, `ZonedDateTime` được dùng đúng nghĩa.
- [ ] API timestamp có offset/UTC rõ, timezone IANA khi domain cần.
- [ ] Date-only không parse thành UTC midnight nếu không có rule.
- [ ] Decimal canonical có dấu chấm/scale/schema, không tự decode từ user locale.
- [ ] Money có explicit currency ISO 4217 code, không suy từ máy.
- [ ] Quantity có value+unit code+dimension và precision.
- [ ] Đơn vị/tiền được server validate theo business contract.
- [ ] Backend không tin client formatted labels làm dữ liệu gốc.
- [ ] Không dùng ID/operation key phụ thuộc locale hoặc local display timestamp.
- [ ] Có migration plan khi legacy rows lưu localized strings.

### 27.2. Android

- [ ] Dùng `java.time`/`DateTimeFormatter` cho instant/local date theo minSdk.
- [ ] Core library desugaring được bật/test nếu cần hỗ trợ API thấp.
- [ ] App-specific locale vs system locale được phân biệt.
- [ ] `AppCompatDelegate`/`LocaleManager` integration đúng phiên bản OS.
- [ ] Đổi language/region không mất Activity/ViewModel/form state.
- [ ] `NumberFormat` và `Currency` có explicit locale + currency.
- [ ] `BigDecimal` dùng cho tiền, không tính currency bằng Double.
- [ ] Parse `DecimalFormat` có full input validation, không bỏ suffix.
- [ ] `MeasureFormat`/ICU support và fallback được test theo API.
- [ ] Formatters cached đúng key, không mutate cross-coroutines.

### 27.3. iOS

- [ ] `Date` không bị hiểu là local date/date-only.
- [ ] `Date.FormatStyle`/`DateFormatter` có locale/zone/calendar rõ.
- [ ] `ISO8601DateFormatter`/wire parser xử lý timestamps hợp lệ.
- [ ] `Decimal.FormatStyle`/`NumberFormatter` dùng cho số/tiền.
- [ ] `Decimal`/`NSDecimalNumber` dùng cho money precision.
- [ ] `Measurement.FormatStyle`/`MeasurementFormatter` có unit policy.
- [ ] SwiftUI locale changes không xóa raw unfinished inputs.
- [ ] iPad multi-window/account changes không leak preference/state.
- [ ] Dùng đúng dSYM/OS SDK version khi debug khác biệt CLDR.
- [ ] StoreKit price/revenue được xử lý theo currency thật.

### 27.4. Ngày giờ, lịch và DST

- [ ] IANA zones được giữ khi lịch hẹn recurring qua DST.
- [ ] Gap `2024-03-10 02:30 NY` được reject/confirm theo policy.
- [ ] Fold `2024-11-03 01:30 NY` có two-offset resolution.
- [ ] `+07:00` không bị nhầm là `Asia/Ho_Chi_Minh`.
- [ ] 12/24 hour preference được kiểm.
- [ ] Calendar Gregorian/Buddhist/Islamic khi hỗ trợ có mapping.
- [ ] Year boundary tránh dùng `YYYY` sai mục đích.
- [ ] Week start, weekend và billing cutoff chọn context rõ.
- [ ] Relative labels được rerender khi thời gian/zone đổi.
- [ ] Date range/duration có formatter riêng, không ép vào wall time.

### 27.5. Số, currency và rounding

- [ ] Vi/US/FR/Arabic locales có grouping/decimal/numbering hợp lệ.
- [ ] Input parser không auto-detect ambiguity `1.234`.
- [ ] Validation không nhận partial parse hoặc NaN/Infinity.
- [ ] Zero, null, incomplete, invalid không bị gộp.
- [ ] Percentage fraction `0.125` hiển thị 12.5%.
- [ ] VND 0 / USD 2 / KWD 3 fraction digits theo policy đã kiểm.
- [ ] Negative currency/refund display và semantic sign đúng.
- [ ] Rounding mode/thứ tự per-line vs total được xác nhận.
- [ ] FX conversion không xảy ra chỉ vì đổi locale.
- [ ] Store price/currency là trusted provider/backend state.
- [ ] Currency/minor units/scale overflow có validation.

### 27.6. Units, accessibility và privacy

- [ ] 1200m→1.2km, 20°C→68°F, 0°C→32°F được test.
- [ ] Pressure 123.45kPa→psi đúng tolerance, không thiếu unit.
- [ ] Conversion từ canonical raw, không từ rounded text.
- [ ] User có thể chọn unit khác regional default khi an toàn.
- [ ] Sensor precision/tolerance/threshold validate trước render.
- [ ] RTL/Bidi trên `ar-EG` không làm dấu âm/ID đảo sai.
- [ ] VoiceOver/TalkBack đọc unit/currency/timezone đầy đủ.
- [ ] Font fallback, Dynamic Type, high contrast không che unit.
- [ ] Không xin GPS chỉ để đoán locale hoặc timezone.
- [ ] Logs/redaction không chứa user ảnh, địa điểm, price secrets.

### 27.7. Offline, release và handover

- [ ] 1.000 records/200 pending operations giữ nguyên qua language/zone/unit change.
- [ ] Locale app khác system region không phá canonical Room/SwiftData.
- [ ] In-place upgrade có migration tests trên dữ liệu cũ.
- [ ] Retry outbox gửi canonical values và cùng operation IDs.
- [ ] U7/U8 account switch không leak dữ liệu/preferences.
- [ ] Test min API/iOS deployment target và ICU/CLDR version.
- [ ] QA screenshots kiểm meaning, không chỉ exact whitespace.
- [ ] Release notes/hotfix plan cho sai tiền/đơn vị/ngày.
- [ ] Có owner phê duyệt currency rounding/domain unit policy.
- [ ] Mọi test chưa chạy ghi `NOT_RUN`, không giả thành PASS.

### 27.8. Definition of Done

~~~text
TYPES: instant/date-only/money/quantity meanings are explicit.
WIRE: canonical UTC/date/decimal/currency/unit contract is stable.
DISPLAY: localized style follows approved app/user preferences.
INPUT: parse is explicit, validated, non-ambiguous and safe.
TIME: IANA zones and DST gap/fold have policies.
MONEY: exact decimal math and documented rounding rules.
UNITS: physical conversions preserve dimension and precision.
OFFLINE: canonical data and operation IDs survive updates/changes.
ACCESSIBILITY: labels remain readable for locale/RTL/font scaling.
PRIVACY: no GPS/tokens/raw payloads collected just for formatting.
QA: evidence on Android/iOS with no data loss and no silent changes.
~~~

## 28. Hai mươi bài tập thực hành độc lập

**Quy ước:** Mỗi bài là **tình huống riêng**, không cộng dữ liệu từ bài khác; những giá trị không được cung cấp không nên tự bịa. Với chuỗi format, đáp án được đánh giá theo **ý nghĩa/semantic correctness**, vì khoảng trắng, ký hiệu, localized digits và month names có thể thay theo OS/CLDR. Bài tập giả định app được kiểm trên thiết bị/test data có quyền, không phải production.

### Bài tập 1 — Tách sáu bối cảnh

Một user sử dụng app language tiếng Việt, device region Mỹ, zone `Europe/Paris`, lịch Gregorian, currency của hợp đồng VND và unit preference °C. Liệt kê sáu nguồn thông tin riêng cần cấp cho formatter/domain model. Vì sao không thể chỉ dùng `Locale.US` rồi format tất cả?

### Bài tập 2 — UTC instant và giờ Việt Nam

Server trả `2026-12-15T08:30:00Z`. Hãy tính giờ tại `Asia/Ho_Chi_Minh` vào ngày này (UTC+07:00) và nêu điều gì thay đổi/không đổi khi người dùng sau đó mở phiếu ở `America/Los_Angeles`. Có nên lưu string localized “15:30” vào DB?

### Bài tập 3 — Date-only và timezone

API có `inspectionDate="2026-12-15"` (Gregorian business date). Android code biến thành UTC midnight rồi hiển thị ở California thành ngày 14. Chỉ ra lỗi type semantics và đưa ra model/wire solution cho Android và iOS.

### Bài tập 4 — DST gap/fold

Tại `America/New_York`, hãy phân loại hai local datetimes: 2024-03-10 02:30 và 2024-11-03 01:30. Có bao nhiêu valid offsets ở mỗi trường hợp, vì sao cần policy và hai UTC instants của giờ 01:30 được nêu trong bài?

### Bài tập 5 — Week-year vs calendar year

Một developer dùng pattern `YYYY-MM-dd` để format ngày gần cuối tháng 12. Vì sao có thể hiện năm không đúng? Cần dùng gì cho ISO date-only trong Kotlin, và khi nào dùng `ofLocalizedDate`?

### Bài tập 6 — Định dạng số theo locale

Canonical number `1234567.89` được hiển thị dưới vi-VN, en-US và fr-FR. Nêu các yếu tố có thể khác và vì sao không nên assert mọi chuỗi có một dấu space cố định. Đâu là số dùng để tính toán sau format?

### Bài tập 7 — Parser mơ hồ

Hai users nhập `1.234` và `1,234` trong form có input locale khác nhau. Nêu hai cách diễn giải hợp lý cho mỗi chuỗi, cách lưu locale khi form đang dirty, và vì sao không nên auto strip punctuation rồi parse.

### Bài tập 8 — Fraction và percent

API gửi `discountFraction="0.125"`; UI vi-VN cần percent. Tính giá trị phần trăm và giải thích vì sao truyền `12.5` trực tiếp vào percent formatter expecting fraction sẽ sai. Kết quả backend có đổi khi user chuyển sang en-US không?

### Bài tập 9 — BigDecimal và Double

Tại sao `0.1 + 0.2` bằng Double có thể không đúng exact 0.3? Viết cách khởi tạo Kotlin `BigDecimal` cho hai số, nêu so sánh numeric vs scale và quy tắc dùng Decimal trên Swift.

### Bài tập 10 — Money VND trên en-US

Phiếu có khoản `1250000 VND`; iPad chọn en-US. Có được tự đổi thành 1.250.000 USD không? Nếu muốn hiển thị USD thật, cần thông tin/phê duyệt nào? Viết cấu trúc canonical Money.

### Bài tập 11 — Fraction digits theo currency

Một màn thanh toán hiển thị VND, JPY, USD và KWD bằng cùng format hai chữ số sau thập phân. Vì sao nguy hiểm? Cho biết **default fraction digits tham khảo** của bốn đồng tiền trong bài và những điểm phải kiểm với Google Play/StoreKit/PSP.

### Bài tập 12 — Rounding per line vs total

Ba dòng giá trước làm tròn đều `0.335 USD`, quy tắc HALF_UP hai decimals. Tính tổng nếu làm tròn từng dòng trước, và nếu cộng raw trước rồi làm tròn một lần. Vì sao cả hai có thể khác dù dùng một rounding mode? Nếu policy half-even thay thế thì cần kiểm gì?

### Bài tập 13 — Đổi chiều dài và áp suất

Canonical distance = `1200 m`, pressure = `123.45 kPa`. Hãy đổi distance sang km và mile (1 mile = 1609.344 m), pressure sang psi (1 psi≈6.894757293168 kPa). Giải thích tại sao chỉ làm tròn **khi render** và lưu unit code trong API.

### Bài tập 14 — Nhiệt độ không phải linear factor

Tính 0°C, 20°C và −40°C sang Fahrenheit. Chỉ ra vì sao helper nhân factor không có offset sẽ sai. User U8 nhập 70°F, tính °C gần đúng và nêu rule scale/rounding ở domain.

### Bài tập 15 — Nhập áp suất psi nhưng server nhận kPa

Form áp suất U8 đang ở unit psi, user nhập `18` nhưng client gửi `{"value":"18","unit":"kPa"}`. Đây là bug gì? Giá trị kPa gần đúng lẽ ra server cần nhận là bao nhiêu và các kiểm định backend nên làm?

### Bài tập 16 — Unicode RTL, dấu âm và VoiceOver

Màn tiếng Arabic hiển thị refund −50 USD cạnh ID `INSP-0204` và ký hiệu số Latin. Vì sao đảo ngược chuỗi thủ công gây lỗi? Thiết kế QA trên Android/iOS: text bidi, negative money semantics, localization và accessibility.

### Bài tập 17 — Thay locale khi form chưa submit

U7 nhập raw `"1,5"` bằng vi-VN, chưa submit thì user đổi app language sang en-US, Android Activity bị recreate/iOS view redraw. Liệt kê state cần giữ, chiến lược validate và trường hợp nào phải yêu cầu user xác nhận thay vì auto-convert.

### Bài tập 18 — Outbox và data integrity khi offline

User U7 có 1.000 records và 200 pending operations, `INSP-0204 pressure=123.45 kPa`, capturedAt ISO UTC; U7 đổi app language vi→en, unit kPa→psi, timezone VN→Los Angeles khi offline rồi relaunch. Những byte/giá trị nghiệp vụ nào cần giữ nguyên, những label nào có thể đổi và cách test reconnect/idempotency?

### Bài tập 19 — Migration legacy thiếu locale

App 1.8.0 lưu amount trong DB như `"1.234"` nhưng không có locale/currency metadata. Bản 1.9.0 muốn chuyển thành Decimal VND. Nêu vì sao không an toàn, cách xử lý ambiguous rows, và vì sao không yêu cầu người dùng uninstall/clear data để “làm sạch”.

### Bài tập 20 — Viết 14 Given–When–Then tests Android/iOS

Lập **ít nhất 14 test cases độc lập** gồm: locale app/system khác nhau, ISO instant, date-only, DST gap/fold, number parse vi/en/Arabic, 12/24h, money VND/USD/KWD, negative/refund, rounding half-even/half-up, unit °C/°F/km/mi/kPa/psi, RTL/VoiceOver, account switch, offline Room/SwiftData, in-place upgrade, cache invalidation/CLDR change và API canonical round-trip.

Mỗi test ghi `owner, app/OS build, locale+zone+calendar+currency+unit, canonical fixture, expected semantic result, observed, tolerance/precision policy, screenshot/a11y evidence, status`. Ít nhất một negative test do **client gửi sai unit/currency**, một **DST gap**, một **ambiguous parser**, một **200 pending offline**, một **input locale changed while dirty**. Chưa có emulator/device/API chứng cứ thì ghi `NOT_RUN`.

## 29. Đáp án tham khảo và tự đối chiếu

<details>
<summary>Mở lời giải cho 20 bài tập độc lập</summary>

**Bài 1 — Sáu bối cảnh.** (1) App language/locale `vi-VN` để chọn resource/grammar, (2) device region `US` cho regional preferences khi policy dùng, (3) explicit display zone `Europe/Paris`, (4) business/UI calendar `gregorian`, (5) currency code `VND` từ contract, (6) unit preference `°C`. Có thể có bổ sung hour-cycle/numbering system. `Locale.US` không định nghĩa timezone Paris, đồng tiền VND hoặc unit °C mà user đã chọn.

**Bài 2 — Instant.** `08:30Z+07:00=15:30` cùng ngày 15/12/2026 tại `Asia/Ho_Chi_Minh`. Ở Los Angeles, hiển thị giờ/ngày địa phương có thể khác theo offset ngày đó; **Instant UTC không đổi**. Không lưu string “15:30” làm nguồn sự thật; lưu `Instant/epoch` + zone context khi cần, render theo locale.

**Bài 3 — Date-only.** `2026-12-15` là **Gregorian calendar date không có timezone**; parse như UTC midnight rồi render ở US sẽ lùi một ngày. Kotlin dùng `LocalDate.parse("2026-12-15")`; Swift dùng ISO date-only domain string/`DateComponents` với Gregorian calendar. Không gắn zone cho date-only trừ khi business có rule biến nó thành một instant tại site.

**Bài 4 — DST.** 2024-03-10 02:30 New York là **gap, 0 valid offsets**. 2024-11-03 01:30 là **fold, 2 offsets**, tương ứng 05:30Z (UTC−04) và 06:30Z (UTC−05). Product phải reject/shift hoặc chọn first/second occurrence theo policy và xác nhận; không silently chọn để user nhầm giờ.

**Bài 5 — Year patterns.** `YYYY` là **week-based year**, có thể thuộc năm tuần khác calendar year ở đầu/cuối năm; dùng `DateTimeFormatter.ISO_LOCAL_DATE` và `LocalDate` cho machine date-only (hoặc strict `uuuu-MM-dd`). Với UI theo ngôn ngữ/vùng, dùng `ofLocalizedDate`; không hardcode calendar year pattern trừ khi có yêu cầu format cố định.

**Bài 6 — Number localization.** Dấu grouping có thể `.`/`,`/NBSP, decimal separator khác, chữ số và dấu âm thay; `fr-FR` thường có narrow NBSP theo CLDR, có thể đổi giữa OS versions. Render bằng NumberFormat/Decimal.FormatStyle; **canonical numeric 1234567.89** vẫn để tính. Test semantic output/round-trip trong precision thay vì exact whitespace mọi nơi.

**Bài 7 — Ambiguity.** `1.234` có thể là 1234 (grouping) hoặc 1.234 (decimal); `1,234` cũng tương tự theo locale. Persist `rawText` và `inputLocale` của form; strict parse/validate grouping/entire input, báo ambiguous/confirm nếu locale không rõ. Strip toàn bộ punctuation có thể biến 1.234 thành 1234 hoặc làm mất fractional part, tạo sai đơn vị/tiền.

**Bài 8 — Percent.** `0.125×100=12.5%`; UI dùng localized percent formatter có thể hiển thị 12,5% ở vi-VN, 12.5% ở en-US. Input `12.5` vào formatter expecting ratio sẽ cho **1250%** (hoặc equivalent localized rendering), nên trước đó phải chuyển `12.5 percentage points→fraction 0.125`. Domain/backend canonical giữ `0.125` khi locale đổi.

**Bài 9 — Decimal.** IEEE 754 binary float không thể biểu diễn chính xác 0.1/0.2 nên cộng có rounding difference. Kotlin dùng `BigDecimal("0.1").add(BigDecimal("0.2"))` và `compareTo(BigDecimal("0.3"))==0`; `equals` phụ thuộc scale. Swift dùng `Decimal(string: "...", locale: en_US_POSIX)`/`NSDecimalNumber` cho giá trị tiền với quy tắc rounding; không tạo Decimal gián tiếp từ Double không rõ precision.

**Bài 10 — Money.** Không được thay VND thành USD do `en-US`. Cấu trúc `Money(amount=Decimal("1250000"),currency="VND")`; formatter en-US có thể hiển thị VND bằng code hoặc localized symbol. Muốn đổi sang USD phải có tỷ giá được cho phép, quote time/source, fees, rounding, settlement currency và user/business approval; không là thao tác localization.

**Bài 11 — Fraction digits.** Default tham khảo: **VND 0, JPY 0, USD 2, KWD 3**; dùng một rule hai decimal cho mọi currency có thể gây hiển thị/cash rounding không đúng. Backend/Finance/store phải xác định ISO currency metadata, checkout minor units, taxes, cash rounding, product catalog và cách provider trả localized price. Không tự force 2 decimals sau khi set currency trong NumberFormat; có QA từng currency.

**Bài 12 — Rounding order.** Mỗi line `0.335 USD` HALF_UP 2 digits → `0.34`; ba lines → **1.02 USD**. Cộng raw `0.335×3=1.005`, HALF_UP 2 digits → **1.01 USD**. Chênh 0.01 do **thứ tự rounding**; cần business rule per-line/per-order/tax. HALF_EVEN có thể cho total 1.00 vì 1.005 tie đến even cent (1.00) nhưng mỗi line 0.335 →0.34, ba dòng 1.02; test negative values/tie/scale.

**Bài 13 — Distance/pressure.** `1200 m =1.2 km` và `1200/1609.344≈0.745645 mi` (có thể render 0.75 mi theo precision UI). `123.45 kPa /6.894757293168≈17.90 psi`. Không ghi rounded 0.75 mi trở lại thành canonical 1200 m vì sẽ bị drift; API phải gửi `{"value":"1200","unit":"m"}`/`{"value":"123.45","unit":"kPa"}` và chỉ formatter/render theo selection.

**Bài 14 — Temperature.** `0°C=32°F`, `20°C=68°F`, `−40°C=−40°F`; công thức `F=C×9/5+32`, vì vậy converter chỉ nhân factor sẽ sai ở 0°C. `70°F→(70−32)×5/9≈21.111111...°C`. Domain phải chọn precision/rounding theo sensor; hiển thị ~21.1°C không có nghĩa raw canonical được phép bị thay bằng 21.1 sau mỗi toggle.

**Bài 15 — Sai unit psi/kPa.** `18 psi` không bằng `18 kPa`; `18×6.894757293168≈124.105631277 kPa`. Client phải parse theo input unit psi và convert/gắn unit code cho backend; server validate unit dimension, plausible pressure range, source/precision, account quyền, version/revision và idempotency. Đây có thể là safety-critical data integrity incident, không đơn thuần lỗi text.

**Bài 16 — Bidi/a11y.** Arabic RTL + numeric/ID LTR cần Unicode bidi isolation/renderer context, không reverse toàn chuỗi vì sẽ phá thứ tự digits/ID/sign. Tạo fixture negative refund −50 USD và `INSP-0204` trên Android/iOS; assert signed Money canonical âm, visual sign và currency đọc đúng bằng TalkBack/VoiceOver, text scales không cắt, no untrusted bidi control injection.

**Bài 17 — Locale changed while dirty.** Giữ `rawText="1,5"`, `inputLocale=vi-VN`, unit selection, lastCommittedTypedValue, dirty flag, parse status và account/session scope. Recreate Activity/SwiftUI redraw không mất raw. Commit bằng **original input locale** (nếu vẫn phù hợp) hoặc prompt user xem numeric conversion; không parse raw vi-VN text bằng en-US rồi thay thầm giá trị. Incomplete input cần remain incomplete, không đổi 0.

**Bài 18 — Offline invariants.** Giữ 1.000 rows, 200 operation IDs, `INSP-0204 revision=7`, pressure `123.45 kPa`, capturedAt `2026-12-15T08:30:00Z`, canonical amount/unit/currency nếu có và attachments/account partition. Labels có thể đổi từ kPa sang psi, ngày sang en-US/US zone nhưng **DB canonical không đổi**. Test airplane mode, process death, in-place upgrade, toggles, reconnect, backend accepted once/idempotent retries và U7/U8 isolation; không gửi localized strings.

**Bài 19 — Legacy ambiguity.** `"1.234"` có thể mang nghĩa 1.234 hoặc 1234, chưa có currency code; không có phép convert duy nhất. Preserve raw legacy snapshot, audit field/source locale/old app language/business currency history, isolate ambiguous rows for authorized review/migration exceptions, không ghi đè liệu chưa chắc. Uninstall/clear data có thể xóa 200 pending nên là workaround nguy hiểm, phải có non-destructive recovery plan và owner.

**Bài 20 — Bộ test mẫu.** Có thể lập 16 GWT cases: (1) Android per-app vi-VN/system US; (2) iOS app en-US/zone VN; (3) ISO Instant 08:30Z→15:30 VN; (4) date-only không đổi khi zone US; (5) DST gap; (6) DST fold; (7) strict vi number parse `1.234,5`; (8) ambiguous parser rejects/clarifies; (9) 12/24h; (10) explicit VND under en-US và KWD/USD fractions; (11) negative refund/half-up vs half-even; (12) 0/20/−40°C và 1.2km→mi; (13) psi→kPa API negative validation; (14) Arabic RTL + VoiceOver/TalkBack; (15) U7 1.000/200 pending across locale change and update; (16) CLDR/formatter cache invalidation and no GPS/secret logging. Mỗi case ghi platform/build/locale+zone+calendar+unit, fixture, expected semantic value, observed, status và evidence. Chưa chạy thực tế thì `NOT_RUN`.

</details>

## 30. Tài liệu chính thức và lưu ý phiên bản

Các tài liệu sau là nguồn cần đối chiếu trước khi áp dụng vào app thật. Android/iOS APIs, CLDR/ICU databases, tiền tệ, calendars, timezone rules và supported OS versions có thể đổi; không hardcode screenshot output của một bản OS làm quy chuẩn vĩnh viễn. Những link ở đây không có nghĩa ví dụ Kotlin/Swift đã chạy trên thiết bị production.

### 30.1. Android locale và ngày giờ

1. **Android — Per-app language preferences:** https://developer.android.com/guide/topics/resources/app-languages
2. **Android — Localize your app:** https://developer.android.com/guide/topics/resources/localization
3. **Android — `DateTimeFormatter` API:** https://developer.android.com/reference/java/time/format/DateTimeFormatter
4. **Android — `java.time` desugaring:** https://developer.android.com/studio/write/java8-support
5. **Android — `LocaleManager`:** https://developer.android.com/reference/android/app/LocaleManager
6. **Android — `DateFormat.is24HourFormat`:** https://developer.android.com/reference/android/text/format/DateFormat

**Áp dụng:** `java.time` hỗ trợ typed dates/instants; khi minSdk thấp hơn API có sẵn, kiểm core-library desugaring. App language và region/zone độc lập; `LocaleManager`/AppCompat chọn ngôn ngữ cho app, nhưng không tự cung cấp currency hoặc unit của một hợp đồng.

### 30.2. Android ICU, numbers và units

1. **`NumberFormat`:** https://developer.android.com/reference/java/text/NumberFormat
2. **`DecimalFormat`:** https://developer.android.com/reference/java/text/DecimalFormat
3. **`MeasureFormat`:** https://developer.android.com/reference/android/icu/text/MeasureFormat
4. **`android.icu.number.NumberFormatter`:** https://developer.android.com/reference/android/icu/number/NumberFormatter
5. **`Currency`:** https://developer.android.com/reference/java/util/Currency
6. **Android bidirectional text:** https://developer.android.com/guide/topics/resources/supporting-bidirectional-text

**Áp dụng:** `NumberFormat`/`DecimalFormat` có locale-specific grouping/decimal symbols nhưng parsing có thể linh hoạt; high-risk input cần validation. `MeasureFormat` có từ Android API 24, công cụ NumberFormatter hiện đại có API availability riêng. Khả năng thể hiện unit không có nghĩa đã xử lý conversion/engineering precision.

### 30.3. Apple Foundation formatting

1. **Foundation — Data Formatting:** https://developer.apple.com/documentation/foundation/data-formatting
2. **`Date.FormatStyle`:** https://developer.apple.com/documentation/foundation/date/formatstyle
3. **`DateFormatter`:** https://developer.apple.com/documentation/foundation/dateformatter
4. **`ISO8601DateFormatter`:** https://developer.apple.com/documentation/foundation/iso8601dateformatter
5. **`Decimal.FormatStyle`:** https://developer.apple.com/documentation/foundation/decimal/formatstyle
6. **`Decimal.FormatStyle.Currency`:** https://developer.apple.com/documentation/foundation/decimal/formatstyle/currency
7. **`Measurement.FormatStyle`:** https://developer.apple.com/documentation/foundation/measurement/formatstyle
8. **`MeasurementFormatter`:** https://developer.apple.com/documentation/foundation/measurementformatter
9. **Preparing dates, currencies, and numbers for translation:** https://developer.apple.com/documentation/xcode/preparing-dates-numbers-with-formatters

**Áp dụng:** Apple khuyến nghị dùng localized styles cho user-facing data, ISO 8601 parser/`en_US_POSIX` với fixed wire date formats khi thích hợp. Swift `Decimal` giữ số tiền precision, còn `Measurement` cung cấp typed units/conversion cho measurement với error bounds/accuracy policy do domain xác định.

### 30.4. CLDR/Unicode, BCP47, timezone và wire formats

1. **Unicode CLDR Technical Standard #35:** https://www.unicode.org/reports/tr35/
2. **CLDR Dates:** https://www.unicode.org/reports/tr35/tr35-dates.html
3. **CLDR Numbers:** https://www.unicode.org/reports/tr35/tr35-numbers.html
4. **CLDR Units:** https://www.unicode.org/reports/tr35/tr35-general.html
5. **IANA Time Zone Database:** https://www.iana.org/time-zones
6. **BCP 47 (RFC 5646):** https://www.rfc-editor.org/rfc/rfc5646
7. **RFC 3339 timestamp format:** https://www.rfc-editor.org/rfc/rfc3339
8. **ISO 4217 currency codes (ISO overview):** https://www.iso.org/iso-4217-currency-codes.html

**Áp dụng:** CLDR nêu quy tắc về regional date/number patterns, currency fraction digits và unit formats; IANA time zones cung cấp historical/future time rules có thể được sửa. Khi API/OS cập nhật locale data, user-facing string có thể đổi **mà typed data không đổi**.

### 30.5. Checklist kiểm chứng tài liệu/API

| Vấn đề | Nguồn | Phải xác minh gì |
| --- | --- | --- |
| Android locale app | Android app-languages docs | AppCompat/API33 lifecycle/minSdk |
| Android DateTimeFormatter | Android API reference | Supported level, desugaring methods |
| Android numbers/units | NumberFormat/ICU docs | Parsing/measure API support |
| Swift Date/Decimal/Measurement | Foundation docs | iOS target, typed value/policy |
| Currency fraction digits | ISO/CLDR + Store/PSP | Currency code, scale, business rules |
| Time zones and DST | IANA tzdb/OS runtime | Gap/fold/offset changes |
| Input parsing | Design + native APIs | Full-consumption, ambiguous inputs |
| Offline storage | Domain/Room/SwiftData code | Canonical invariants/upgrade tests |
| RTL/accessibility | Platform a11y docs/tests | Sign, digits, unit names, bidi |

### 30.6. Mẫu QA status trung thực

~~~yaml
# Synthetic checklist, not a record of real device execution.
lesson: "internationalization-004"
module: "MOBILE_APPLICATION_DEVELOPMENT"
android_build: "NOT_PROVIDED"
ios_build: "NOT_PROVIDED"
locale_matrix: ["vi-VN", "en-US", "fr-FR", "ar-EG"]
zone_matrix:
  - "Asia/Ho_Chi_Minh"
  - "America/New_York"
  - "Europe/Paris"
canonical_values_verified: "NOT_RUN"
dst_gap_fold_tests: "NOT_RUN"
money_rounding_tests: "NOT_RUN"
unit_conversion_tests: "NOT_RUN"
input_parser_tests: "NOT_RUN"
accessibility_rtl_tests: "NOT_RUN"
offline_outbox_integrity: "NOT_RUN"
overall_qa_status: "NOT_VERIFIED"
~~~

Không đổi trạng thái thành PASS chỉ vì code snippet “trông đúng” hoặc danh sách ca thử đã viết. Khi phát triển thật cần Android emulator/physical devices, iPhone/iPad/simulator, account/locale settings thích hợp và test backend được phân quyền.

## 31. Tổng kết

**Định dạng ngày giờ, số, tiền tệ và đơn vị đo là việc trình bày một giá trị có kiểu theo ngữ cảnh, không phải thay đổi ý nghĩa giá trị đó.** Trục dữ liệu gốc cần rõ: `Instant` khác `LocalDate`, IANA time zone khác offset, `Money(amount,currency)` khác số không kèm tiền tệ, `Quantity(value,unit,dimension)` khác chuỗi có nhãn dịch. `Locale` quyết định cách diễn đạt phù hợp nhưng không tự biết site zone, currency hợp đồng hoặc quy chuẩn đo của thiết bị.

**Android** nên ưu tiên `java.time`/`DateTimeFormatter`, NumberFormat/BigDecimal và ICU unit formatting phù hợp API/minSdk/desugaring; **iOS** có `Date.FormatStyle`/`DateFormatter`, `Decimal.FormatStyle`, `Measurement.FormatStyle` và Foundation Calendar/TimeZone. Trong cả hai, dùng locale/context đúng của app/user, không cố định ngôn ngữ theo region máy hoặc dùng DateFormatter/NumberFormatter cached với state cũ sau khi cấu hình thay đổi.

**Thời gian cần đặc biệt thận trọng:** một ngày lịch không có múi giờ, một instant render khác tại nhiều vùng, DST có giờ không tồn tại và giờ xuất hiện hai lần. Lịch lặp hằng ngày phải giữ local time+IANA zone, không cộng 86.400 giây mỗi lần; API timestamps lưu UTC/offset theo contract, UI được format theo locale/zone đã chọn. Các mốc DST và year/week boundary phải được test.

**Tiền và con số đòi precision có quy tắc.** Với tiền dùng Decimal/BigDecimal hoặc minor units có scale/currency, round theo hợp đồng/kế toán và không dùng floating-point display strings làm nguồn sự thật. `0.125` là fraction để render 12,5%; `1,234` là input mơ hồ nếu không có locale. Kiểm full parse, signs, grouped digits, Unicode, invalid/incomplete khác zero và currency code thật. Đổi locale không tự đổi VND sang USD.

**Đơn vị đo là dữ liệu vật lý:** 1200 m có thể xem 1.2 km hoặc khoảng 0.74565 mi, 20°C bằng 68°F, 123.45 kPa có thể xem psi theo tolerance. Chọn units theo domain/user preference, ghi units rõ vào API, convert từ canonical và chỉ round khi render. Nếu 18 psi bị gửi thành 18 kPa hoặc dữ liệu legacy “1.234” bị đoán sai, đó có thể là **data integrity incident**, không phải lỗi trang trí.

**Offline-first và privacy không được hy sinh.** Đổi per-app language, timezone, unit, lifecycle hoặc app version không được xóa 1.000 phiếu/200 pending của U7, đổi `INSP-0204` revision 7, tạo duplicate uploads hoặc rò dữ liệu sang U8. Không xin GPS để đoán locale, không log token/ảnh/user payload vào telemetry. RTL/Bidi, TalkBack/VoiceOver, Dynamic Type và CLDR/ICU version differences là một phần bắt buộc của QA.

**Bộ 80 ca LOC-01..LOC-80, 12 tình huống và 20 bài tập có đáp án** trong tài liệu là đặc tả luyện tập, chưa phải kiểm thử trên thiết bị thật. Khi hoàn thành sản phẩm, nghiệm thu phải đính kèm OS/build/locale/zone/unit/policy, giá trị canonical, hành vi quan sát và evidence; case chưa chạy là **NOT_RUN**.

Nguyên tắc ghi nhớ: **lưu dữ liệu có kiểu và ngữ nghĩa rõ, định dạng theo locale và sở thích có kiểm soát, parse đầu vào một cách nghiêm ngặt, tính tiền/đơn vị bằng phép toán đúng và bảo toàn dữ liệu khi người dùng đổi nơi, ngôn ngữ hoặc thiết bị.**
