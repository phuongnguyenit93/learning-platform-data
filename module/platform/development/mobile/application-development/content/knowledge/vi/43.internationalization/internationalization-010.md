# Kiểm thử thay đổi ngôn ngữ, locale và lịch trong ứng dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ngôn ngữ hiển thị**, **locale định dạng**, **calendar system**, **time zone**, **numbering system**, **hour cycle** và **quy tắc tuần**; không gộp chúng thành một chuỗi ngôn ngữ duy nhất.
2. Đọc và thiết kế test cho BCP 47 locale tags, Unicode extensions như `u-ca`, `u-nu`, `u-hc`, và lựa chọn ưu tiên app/device.
3. Kiểm tra Android app-language/configuration, locale resources, calendar APIs, iOS `Locale`/`Calendar`/`TimeZone` và các thay đổi settings trong vòng đời ứng dụng.
4. Phân biệt **Instant**, **LocalDate**, **LocalTime**, **LocalDateTime**, **ZonedDateTime**, **all-day date** và **recurrence rule** để không làm sai thời điểm khi đổi locale hoặc time zone.
5. Thiết kế test cho DST gap/fold, leap year, cuối tháng, alternate calendar/era, leap month và thay đổi tz database.
6. Kiểm tra first day of week, minimum days in first week, ISO week-year và ranh giới cuối năm.
7. Test định dạng 12/24 giờ, chữ số địa phương, thứ tự ngày/tháng, calendar picker, collation/search và nhập liệu theo locale.
8. Dùng clock/timezone/calendar có thể inject để tạo test deterministic; không phụ thuộc đồng hồ và cài đặt của máy chạy CI.
9. Kiểm tra app khi người dùng đổi ngôn ngữ, vùng, lịch hoặc time zone trong khi app foreground/background, khi có draft và tác vụ nền.
10. Phân biệt **thời lượng 24 giờ** với **ngày lịch kế tiếp**, đặc biệt trong lịch hẹn lặp lại qua DST.
11. Thiết kế storage/API canonical, tránh lưu chuỗi ngày đã localize làm dữ liệu nghiệp vụ.
12. Kiểm tra thông báo, widget, background job, date picker, báo cáo và export cùng một chính sách locale/calendar/time zone.
13. Xây dựng ma trận **64 ca kiểm thử**, **16 tiêu chí nghiệm thu**, **24 phản mẫu** và runbook cho lỗi lịch/ngôn ngữ.
14. Đưa ra quyết định GO/NO GO dựa trên tính đúng thời gian, dữ liệu, quyền truy cập và trải nghiệm, không chỉ dựa trên screenshot.

Bài thuộc chương **Quốc tế hóa** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến và background work. Trọng tâm ở đây là kiểm thử **các cấu hình thời gian/ngôn ngữ có thể thay đổi khi app đang hoạt động**. Một ứng dụng có thể dịch đúng mọi nút nhưng vẫn tạo lịch hẹn sai một giờ, chuyển ngày sinh sang ngày hôm trước, hoặc gửi thông báo nhầm ngày khi user đi qua time zone khác.

> **Nguyên tắc:** Ngôn ngữ quyết định cách diễn đạt; locale định dạng quyết định cách trình bày; calendar quyết định cách biểu diễn ngày; time zone quy đổi giờ địa phương thành instant. Mỗi lớp phải có dữ liệu, API, policy và test riêng.

**Giả định:** ví dụ API phụ thuộc Android/iOS deployment target, SDK/toolchain, ICU/CLDR và dữ liệu time zone đang được cài. Các sản phẩm, IDs, ngày giờ, con số, câu chữ và kết quả trong tình huống đều là **fixture giả lập để học**; không đại diện build, thiết bị, Store hoặc người dùng production đã được kiểm thử. `SPECIAL_NOTE` được cung cấp rỗng; bài không thêm ràng buộc riêng ngoài phạm vi module.

## 1. Tình huống xuyên suốt: FieldClock Mobile và lịch khảo sát

### 1.1. Ứng dụng phải xử lý nhiều khái niệm cùng lúc

**FieldClock Mobile** giúp kỹ thuật viên lập lịch khảo sát công trình, ghi nhận giờ đến, tạo deadline, nhắc việc và chụp ảnh khi offline. Người dùng có thể đổi ngôn ngữ app, vùng định dạng, lịch hiển thị hoặc time zone của thiết bị. Một lịch hẹn được tạo ở Berlin có thể được xem từ TP. Hồ Chí Minh; một ngày deadline có thể phải giữ nguyên ngày địa phương dù điện thoại đổi time zone.

Đội sản phẩm cần phân biệt:

- Ngôn ngữ giao diện: `vi-VN`, `en-GB`, `ar-SA`, ...
- Calendar system: Gregorian, Buddhist, Japanese, Umm al-Qura nếu platform/runtime hỗ trợ.
- Time zone của sự kiện: `Europe/Berlin`, `Asia/Ho_Chi_Minh`, ...
- Time zone hiển thị: theo thiết bị hoặc theo business policy.
- Numbering system: Latin digits, Thai digits, Arabic digits.
- Hour cycle: 12 giờ, 24 giờ; có thể do user preference điều khiển.
- Week rules: thứ đầu tuần và số ngày tối thiểu để tính tuần đầu năm.

### 1.2. Bộ locale cấu hình giả lập

| Locale tag | Ngôn ngữ/vùng | Unicode extension minh họa | Điều cần kiểm |
| --- | --- | --- | --- |
| `vi-VN-u-ca-gregory-hc-h23-nu-latn` | Việt Nam | Gregorian, 24h, Latin digits | Ngày/tháng, giờ 24h |
| `en-US-u-ca-gregory-hc-h12-nu-latn` | Mỹ | Gregorian, 12h, Latin digits | AM/PM, week start |
| `en-GB-u-ca-gregory-hc-h23-nu-latn` | Anh | Gregorian, 24h, Latin digits | Day-first, ISO-like week policy |
| `th-TH-u-ca-buddhist-nu-thai` | Thái Lan | Buddhist, Thai digits | Năm Phật lịch, chữ số |
| `ja-JP-u-ca-japanese` | Nhật Bản | Japanese era calendar | Era/year, chuyển era |
| `ar-SA-u-ca-islamic-umalqura-nu-arab` | Saudi Arabia | Umm al-Qura, Arabic digits | Lịch Hijri, RTL |

Đây là **các preference tags để test**, không khẳng định mọi OS version đều hỗ trợ chính xác tất cả extension. App cần xác định tag nào được platform nhận, extension nào bị bỏ qua, calendar nào được runtime hỗ trợ và fallback ra sao. Người dùng có thể chọn ngôn ngữ Arabic nhưng vẫn muốn Gregorian; không suy calendar từ ngôn ngữ hay nationality.

### 1.3. Dữ liệu lịch của fixture

| Dữ liệu | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Case ID | `fieldclock-locale-calendar-2026r1` | Synthetic test plan |
| Android applicationId | `com.example.fieldclock` | ID minh họa |
| iOS Bundle ID | `com.example.fieldclock` | ID minh họa |
| Candidate Android | `4.2.0 (420000)` | versionName/versionCode |
| Candidate iOS | `4.2.0 (320)` | marketing/build number |
| Target locale configs | **6** | Bảng 1.2 |
| UI message keys | **96** | Text thường và labels |
| Calendar/time test fixtures | **48** | Dates, events, recurrence, timezone |
| Scheduled inspections | **36** | Có event one-time và recurring |
| Recurring rules | **4** | Weekly/monthly/yearly |
| All-day deadlines | **9** | Ngày lịch, không phải instant UTC |
| DST edge fixtures | **2 nhóm** | Gap và fold tại Berlin |
| Critical keys | **18** | Deadline, consent, data-loss, confirmation |
| Critical locale cells | **108** | 18 × 6 |
| Missing/invalid locale-key cells | **4** | 3 noncritical, 1 critical |
| Local records | **32** | Có thể xem offline |
| Pending original photos | **6** | Giữ tới canonical ACK |
| Record | `FC-042`, revision **3** | Synthetic survey |
| Operation ID | `OP-FC-042-1` | Idempotent upload |
| Owner | `TECH-N / REGION-NORTH` | Data scope |
| Other account | `TECH-S / REGION-SOUTH` | Negative authorization |

### 1.4. Hai ngày giờ DST cần kiểm

Fixture dùng `Europe/Berlin`:

- **Gap:** `2026-03-29 02:30` là local wall time không tồn tại trong lần chuyển sang giờ mùa hè; đồng hồ nhảy từ 02:00 lên 03:00.
- **Fold:** `2026-10-25 02:30` xuất hiện hai lần khi quay về giờ mùa đông; cần phân biệt offset/instant thứ nhất và thứ hai.

Các ngày trên là **test vectors cho năm 2026** trong time zone Europe/Berlin; khi chạy phải kiểm tz database của runtime/device. Không giả mọi quốc gia có DST, hoặc quy tắc DST không thay đổi theo luật địa phương.

### 1.5. Hành vi sản phẩm cần bảo toàn

- Lịch hẹn theo giờ địa phương của công trình vẫn giữ đúng policy khi kỹ thuật viên đi nơi khác.
- Deadline all-day giữ nguyên **LocalDate** đã cam kết.
- Một instant lịch sử không đổi chỉ vì đổi language/calendar.
- Calendar display có thể đổi era/năm, nhưng ngày canonical không tự dịch sang ngày khác.
- Đổi locale/calendar/time zone không xóa 32 records hay 6 original photos.
- Notification/background task không được dựa vào một cached formatter hoặc timezone cũ.
- TECH-S không thể đọc record của TECH-N chỉ vì cùng locale/time zone.

## 2. Phân biệt language, locale, calendar, time zone và preferences

### 2.1. Language là lựa chọn ngôn ngữ nội dung

Language tag xác định ngôn ngữ/cấu hình script-region mà app dùng để chọn copy. `en-GB` và `en-US` cùng language `en` nhưng có thể có chính tả, từ vựng, ngày tháng, dấu câu khác. `zh-Hans` và `zh-Hant` khác script. Ngôn ngữ **không tự xác định** calendar, time zone hoặc currency.

### 2.2. Locale là tập quy tắc định dạng

Locale có thể điều khiển:

- Decimal/grouping separators, grouping sizes.
- Ngày/tháng/năm và thứ tự các thành phần.
- Month/weekday names và date patterns.
- Hour cycle, AM/PM và chữ số.
- Currency/measurement presentation theo formatter.
- Sorting/collation và text search behavior.

Locale hiện đại có thể chứa Unicode extensions. Một app cũng có thể dùng language locale cho strings nhưng một formatting locale khác theo cài đặt user/product; phải ghi rõ chính sách thay vì ngầm lấy `Locale.current` ở mọi nơi.

### 2.3. Calendar system định nghĩa cách biểu diễn ngày

Calendar quy định:

- Era/year, month và day.
- Số tháng, tháng nhuận hoặc quy tắc nhuận.
- Week-of-year và weekday.
- Cách cộng tháng/ngày/năm.
- Quan hệ giữa ngày lịch và instant.

Gregorian, Buddhist, Japanese và Islamic/Umm al-Qura có hệ năm/tháng/era khác nhau. **Cùng một ngày thực tế** có thể hiện năm khác nhau trên lịch khác; thay calendar preference không được thay event instant hoặc business due date.

### 2.4. Time zone ánh xạ wall time với instant

Time zone như `Europe/Berlin` chứa lịch sử/quy tắc offset theo ngày và daylight saving changes. Nó không phải locale `de-DE`; ngược lại, locale `de-DE` không đảm bảo user đang ở Berlin. Một timezone có thể có nhiều vùng dùng chung, và một nước có thể có nhiều timezone.

### 2.5. Calendar preference có thể độc lập ngôn ngữ

Ví dụ:

| UI language | Calendar | Có thể hợp lệ? | Điều cần hỏi/test |
| --- | --- | --- | --- |
| Arabic | Gregorian | Có | User chọn lịch nào? |
| English | Islamic | Có | Product có hỗ trợ calendar đó không? |
| Thai | Gregorian | Có | Có ép Buddhist không? |
| Japanese | Gregorian | Có | User có chọn Japanese era calendar không? |
| Vietnamese | Buddhist | Có thể theo product/user setting | Runtime có hỗ trợ? |

Không suy tôn giáo, dân tộc hoặc quốc tịch từ calendar/locale. Calendar preference là lựa chọn cá nhân; không dùng làm authorization/jurisdiction.

### 2.6. Numbering system và hour cycle

Unicode extensions `nu` và `hc` có thể biểu diễn numbering system/hour cycle preferences. Ví dụ `nu=arab` có thể yêu cầu Arabic-Indic digits; `hc=h12` yêu cầu chu kỳ 12 giờ. Runtime có thể bỏ qua unsupported preferences hoặc OS setting ưu tiên cao hơn. Test **actual rendered value**, không chỉ assert locale tag được lưu.

### 2.7. Week rules không chỉ là Monday/Sunday

Tính week-of-year cần ít nhất:

- First day of week.
- Minimum days in first week.
- Calendar/week-year system.

ISO week-date thường dùng Monday và ít nhất 4 ngày trong tuần đầu; các locale khác có thể dùng Sunday và một quy tắc khác. Nếu app báo “tuần 1” ở cuối tháng 12, cần xác định **calendar year hay week-based year**.

### 2.8. Một cấu hình không nên được gọi chung là “locale”

Lưu tách:

~~~text
ui_language_tag = "en-GB"
formatting_locale = "en-GB-u-nu-latn-hc-h23"
calendar_id = "gregorian"
event_time_zone = "Europe/Berlin"
display_time_zone_policy = "device_current"
week_rules_policy = "locale_default"
~~~

Đây là **cấu trúc cấu hình minh họa**, không là schema cố định. Sản phẩm có thể cho user chọn calendar/time zone khác, nhưng các chiều cần được lưu và test riêng.

## 3. BCP 47 và Unicode locale extensions trong kiểm thử

### 3.1. Đọc language-script-region

Một tag có thể có:

~~~text
language[-Script][-REGION][-variants][-extensions]
en-GB
zh-Hant-TW
sr-Latn-RS
ar-SA
~~~

Các subtags có casing convention và canonicalization; so sánh locale bằng API/normalized identifiers phù hợp, không dùng raw string equality để suy mọi preference. `en-GB` không phải một country code độc lập, `Hant` là script và `TW` là region.

### 3.2. Unicode `u` extension

Ví dụ:

~~~text
th-TH-u-ca-buddhist-nu-thai
en-US-u-ca-gregory-hc-h12-nu-latn
ar-SA-u-ca-islamic-umalqura-nu-arab
~~~

Trong extension `u`, keys như `ca` (calendar), `nu` (numbering system), `hc` (hour cycle) chọn preference. Cú pháp đúng không có nghĩa runtime thực thi tất cả. Test:

1. Parse tag/canonicalize.
2. Đọc extension qua API hỗ trợ.
3. Xác định extension được hỗ trợ/ignored.
4. Kiểm actual calendar, digits, hour cycle được render.
5. Ghi fallback/resolution trong test evidence.

### 3.3. Locale list và fallback

Android/iOS có thể có preferred language list. Nếu app không có exact match, resolver có thể chọn language/script/region fallback theo platform rules. Nhưng **calendar/hour-cycle extension** có thể cần xử lý riêng; không khẳng định fallback `en-GB-u-ca-gregory-hc-h23` luôn giữ mọi extension nếu runtime chỉ tìm `en`. Hãy ghi `requested`, `resolved` và **effective preferences**.

### 3.4. Không parse tag bằng substring thủ công

Phản mẫu:

~~~kotlin
// Fragile: "contains th" is not a locale/calendar resolver.
if (languageTag.contains("th")) {
    showBuddhistYear()
}
~~~

Một user có thể dùng Thai language nhưng Gregorian calendar; một tag region/script khác cũng có thể bị match nhầm. Parse bằng `Locale.forLanguageTag`, kiểm extension/calendar preference thật và policy explicit; không suy từ hai ký tự đầu.

### 3.5. Không biến calendar preference thành jurisdiction

`th-TH-u-ca-buddhist` không chứng minh hợp đồng chịu luật Thái; `ar-SA-u-ca-islamic-umalqura` không chứng minh user ở Saudi Arabia. Legal/business jurisdiction lấy từ account/service configuration hoặc trusted source. Không dùng locale/calendar để định giá, thuế, quyền, eligibility hay compliance.

### 3.6. Test tag hợp lệ, malformed và unsupported

Tập test nên gồm:

- Tag chuẩn: `en-GB`, `zh-Hant-TW`, `th-TH-u-ca-buddhist`.
- Extension hợp lệ nhưng runtime không hỗ trợ.
- Tag malformed hoặc quá dài.
- Empty/null preference, follow-system.
- Unsupported locale, multiple preferred locales.
- Duplicate/contradictory extension nếu parser cho phép input.

Đừng crash hoặc lưu raw user-provided locale tag vô hạn vào settings; validate/normalize và giới hạn độ dài theo contract.

## 4. Android: app language, Configuration, Calendar và time APIs

### 4.1. App language không đồng nghĩa device locale

Android có cơ chế per-app language (Android 13 trở lên ở hệ thống, cùng hỗ trợ tương thích AndroidX/AppCompat theo cấu hình/version). Một app có thể theo system language hoặc dùng explicit app locale. Test trên các API levels supported; không chỉ đổi emulator system language rồi kết luận app-specific setting hoạt động.

### 4.2. AppCompat per-app locale

~~~kotlin
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.os.LocaleListCompat

fun selectAppLanguage(tag: String) {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.forLanguageTags(tag)
    )
}

fun followSystemLanguages() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.getEmptyLocaleList()
    )
}
~~~

Đây là mẫu cho app có AppCompat dependency/manifest/toolchain phù hợp; Compose-only hoặc app không dùng AppCompat có thể có cơ chế khác. Xác minh app locale config/supported locales, persistence, Activity recreation và OS settings integration theo tài liệu version thực tế.

### 4.3. Configuration và LocaleList

Android resource resolution dựa trên `Configuration`, resource qualifiers và danh sách locale hiệu lực. Khi user đổi app language, cần:

- Recreate/update resources theo cơ chế platform.
- Dùng Context/Resources có configuration mới.
- Không giữ Activity Context cũ trong singleton.
- Không tự thay toàn process `Locale.setDefault` để đổi mọi API.
- Recompute formatters và date/calendar views.
- Giữ business state trong ViewModel/DB/file storage bền.

### 4.4. Java Locale và Unicode extensions

~~~kotlin
import java.util.Locale

fun parseLocale(tag: String): Locale {
    require(tag.length in 2..128)
    val locale = Locale.forLanguageTag(tag)
    require(locale.language.isNotEmpty())
    return locale
}
~~~

`forLanguageTag` có canonicalization/parsing behavior riêng; kiểm input invalid/truncated và effective extension. Không giả parse thành công đồng nghĩa calendar runtime đã nhận `ca=buddhist`. Kiểm `locale.getUnicodeLocaleType("ca")` khi API/target hỗ trợ, rồi kiểm Calendar/formatter thực.

### 4.5. java.time cho instant, zone và local date

~~~kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

val receivedAt: Instant = Instant.parse("2026-07-15T07:00:00Z")
val businessZone: ZoneId = ZoneId.of("Europe/Berlin")
val businessDateTime: ZonedDateTime = receivedAt.atZone(businessZone)
val dueDate: LocalDate = LocalDate.parse("2026-07-16")
val openingTime: LocalTime = LocalTime.of(9, 0)
val wallTime: LocalDateTime = LocalDateTime.of(dueDate, openingTime)
~~~

Các types có meaning khác nhau: `Instant` là điểm trên timeline, `LocalDate` không có time zone, `LocalTime` là giờ trên đồng hồ, `LocalDateTime` chưa xác định instant cho tới khi gắn zone/resolve DST, `ZonedDateTime` chứa zone rules/offset. Không dùng một `Date`/epoch cho mọi business fields.

### 4.6. Calendar và chronology trên Android/JVM

Các lựa chọn có thể gồm `java.util.Calendar`, `android.icu.util.Calendar`, `java.time.chrono` hoặc thư viện phù hợp. Khả năng/availability khác nhau theo Android API và desugaring. `ThaiBuddhistDate`, `JapaneseDate`, `HijrahDate` có semantics riêng; Hijrah data/variant không nhất thiết giống Umm al-Qura ở mọi runtime. Nếu sản phẩm yêu cầu lịch chính xác theo vùng, chọn implementation/data source có chủ đích và test với expected calendar fixtures.

### 4.7. WeekFields và week-year

~~~kotlin
import java.time.LocalDate
import java.time.temporal.WeekFields
import java.util.Locale

fun weekOfYear(date: LocalDate, locale: Locale): Int {
    val rules = WeekFields.of(locale)
    return date.get(rules.weekOfWeekBasedYear())
}

fun weekBasedYear(date: LocalDate, locale: Locale): Int {
    val rules = WeekFields.of(locale)
    return date.get(rules.weekBasedYear())
}
~~~

Không kết hợp `weekOfYear` với Gregorian calendar year một cách mặc định. ISO week-date và locale week rules có thể đưa một ngày đầu tháng 1 vào week-year trước. Test cả hai kết quả.

### 4.8. DateTimeFormatter theo locale/zone

~~~kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun formatInstant(
    instant: Instant,
    locale: Locale,
    zone: ZoneId
): String =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zone)
        .format(instant)
~~~

Formatter cần tạo/refresh theo **effective locale + calendar + zone policy**. Nếu dùng explicit pattern `dd/MM/yyyy`, app đã bỏ qua nhiều quy tắc locale/calendar. Kiểm formatter có chronology/numbering support theo target; không giả pattern localized là universal.

### 4.9. Android system change events và lifecycle

Time zone/time/date/locale có thể đổi khi app background. Tùy API/lifecycle, app cần quan sát các system signals phù hợp (ví dụ time-zone/locale/date/time change broadcasts) hoặc refresh khi foreground/resume. Không đăng ký receiver rộng không cần thiết, không giữ Activity, và không chỉ dựa một broadcast vì process có thể bị kill. Khi quay lại app, tính lại **display state** từ canonical data/current configuration.

### 4.10. Background WorkManager/alarms và exact-time behavior

WorkManager phù hợp công việc bền nhưng **không đảm bảo chạy đúng từng giây**. Alarm/notification scheduling có hạn chế quyền/API/battery. Khi timezone/calendar/locale thay:

- Xác định trigger là instant cố định hay wall-clock local.
- Recompute/reschedule khi policy yêu cầu.
- Dedupe theo stable reminder ID.
- Không gửi notification trùng vì Activity recreate.
- Không chuyển ngày deadline all-day thành instant UTC midnight.
- Test background restrictions/doze và OS permission.

## 5. iOS: Locale, Calendar, TimeZone và app lifecycle

### 5.1. Foundation Date là instant

Trong Foundation, `Date` đại diện một instant trên timeline; `Calendar` và `TimeZone` diễn giải instant thành components. Một `Date` không tự mang "ngày địa phương" hay "lịch Phật". Vì vậy, nếu lưu due date cả ngày dưới dạng Date lúc midnight UTC, khi mở ở timezone khác user có thể thấy ngày hôm trước.

### 5.2. Locale.current và Calendar.current

Foundation có `Locale.current`, `Locale.autoupdatingCurrent`, `Calendar.current`, `Calendar.autoupdatingCurrent`, `TimeZone.current` và `TimeZone.autoupdatingCurrent` (availability/semantics cần kiểm target). `current` thường là snapshot của setting hiện tại; `autoupdatingCurrent` có thể theo thay đổi hệ thống. Với business-critical formatting, **inject explicit values** để test deterministic; không rải global current calls khắp domain logic.

### 5.3. Tạo Calendar theo identifier

~~~swift
import Foundation

let gregorian = Calendar(identifier: .gregorian)
let buddhist = Calendar(identifier: .buddhist)
let japanese = Calendar(identifier: .japanese)
let islamicUmmAlQura = Calendar(identifier: .islamicUmmAlQura)
~~~

Calendar identifiers/availability và dữ liệu từng calendar phải được kiểm trên deployment target. Không giả một enum có mặt trên mọi iOS version, hoặc `islamicUmmAlQura` luôn có đúng dữ liệu ngày theo business contract. Chọn calendar/locale/time zone một cách explicit.

### 5.4. SwiftUI environment values

~~~swift
import SwiftUI

struct CalendarPreview: View {
    var body: some View {
        Text(Date.now, style: .date)
            .environment(\.locale, Locale(identifier: "th-TH"))
            .environment(\.calendar, Calendar(identifier: .buddhist))
            .environment(\.timeZone, TimeZone(identifier: "Asia/Bangkok")!)
    }
}
~~~

Đây là preview/subtree injection để kiểm rendering. Nó không tự thay storage, server timezone, background scheduling, InfoPlist prompts hay mọi UIKit/extension. Trong production, tránh force unwrap zone từ dữ liệu tùy ý; validate ID và có fallback đã duyệt.

### 5.5. Calendar components và date arithmetic

~~~swift
import Foundation

func nextCalendarDay(_ date: Date, calendar: Calendar) -> Date? {
    calendar.date(byAdding: .day, value: 1, to: date)
}

func startOfDay(_ date: Date, calendar: Calendar) -> Date {
    calendar.startOfDay(for: date)
}
~~~

Một ngày lịch kế tiếp không luôn bằng cộng 86.400 giây; ngày DST có thể dài 23 hoặc 25 giờ. Dùng Calendar arithmetic khi business yêu cầu “ngày kế tiếp”, duration arithmetic khi business yêu cầu “sau 24 giờ”.

### 5.6. Date.FormatStyle và DateFormatter

~~~swift
import Foundation

func formatted(
    _ instant: Date,
    locale: Locale,
    timeZone: TimeZone,
    calendar: Calendar
) -> String {
    var configured = calendar
    configured.locale = locale
    configured.timeZone = timeZone
    return instant.formatted(
        .dateTime
            .calendar(configured)
            .locale(locale)
            .timeZone(timeZone)
            .dateStyle(.medium)
            .timeStyle(.short)
    )
}
~~~

API chaining/availability phụ thuộc Swift/Foundation version; kiểm compile theo target. DateFormatter có thể dùng khi cần compatibility; cả hai phải nhận explicit locale/calendar/timezone cho tests và refresh/cache invalidation khi settings đổi.

### 5.7. iOS notifications khi system preferences đổi

iOS có notifications liên quan locale/time-zone/system clock changes và app lifecycle, nhưng behavior cụ thể cần đối chiếu SDK/OS version. App cần refresh formatters/calendar views khi trở lại foreground, xem lại scheduled notifications/local reminders theo policy, và tránh duplicate scheduling. Remote push đã gửi không thể được sửa text hồi tố khi user đổi language.

### 5.8. UIKit, SwiftUI và extensions có thể có context riêng

Một app có nhiều scenes, widgets, App Intents, notification extensions. Không giả mọi extension tự dùng cùng singleton/calendar cached trong main app. Truyền rõ **locale/calendar/timezone policy** hoặc resolve lại theo đúng extension context; dùng shared business model canonical và test bundle/extension target riêng.

### 5.9. Permission/system text không thuộc app formatter

String Catalog của app không thay mọi system date picker, permission dialog, keyboard, notification center hoặc OS-generated text. Test những phần do OS render trên actual supported OS language settings. Không tuyên bố app đã dịch toàn bộ iOS/Android system surfaces chỉ vì main UI đổi locale.

### 5.10. Kết hợp device setting và in-app override

Nếu user chọn explicit app language nhưng giữ device calendar/timezone, xác định app có theo calendar của OS hay có calendar setting riêng. Tránh một màn dùng Buddhist calendar, màn khác Gregorian vì một view nhận environment override còn một view lấy `Calendar.current`. Đặt **configuration provider** chung, inject vào SwiftUI/UIKit/Foundation renderers và refresh theo lifecycle.

## 6. Lưu ngày giờ đúng loại dữ liệu

### 6.1. Instant là một điểm duy nhất trên timeline

`Instant` (java.time) hoặc `Date` (Foundation) biểu diễn một thời điểm tuyệt đối. Ví dụ:

~~~text
2026-07-15T07:00:00Z
~~~

Đây là một instant; format thành 09:00 ở Berlin hay 14:00 tại TP. Hồ Chí Minh phụ thuộc time zone tại ngày đó. Đổi ngôn ngữ/calendar không đổi instant. Dùng instant cho audit timestamp, upload ACK, log server và sự kiện đã xảy ra.

### 6.2. LocalDate là ngày lịch không có giờ/time zone

`2026-07-16` có thể là due date “hạn hoàn thành trong ngày 16 tháng 7” mà không chỉ ra giờ. Đây là **LocalDate**, không phải instant `2026-07-16T00:00:00Z`. Nếu encode ngày all-day bằng midnight UTC rồi đổi sang timezone âm, ngày có thể hiển thị là ngày 15. Lưu dạng date-only ISO/canonical type hoặc calendar components theo contract, không gắn UTC tùy tiện.

### 6.3. LocalTime là giờ đồng hồ

`09:00` có thể là giờ mở cửa hằng ngày hoặc giờ khảo sát tại công trình. Nó chưa xác định instant cho đến khi biết ngày + time zone + DST resolution policy. Lưu `LocalTime` cùng recurrence/zone khi business nghĩa là “mỗi ngày lúc 09:00 địa phương”.

### 6.4. LocalDateTime chưa có time zone

`2026-03-29T02:30` chỉ là các thành phần ngày/giờ; ở Europe/Berlin năm 2026 nó rơi vào DST gap và **không tồn tại** như wall time. Không serialize một `LocalDateTime` rồi giả server biết cần offset nào. API cần zone ID và explicit resolution policy hoặc yêu cầu user chọn một giờ hợp lệ.

### 6.5. ZonedDateTime gồm zone rules

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId

val local = LocalDateTime.parse("2026-07-15T09:00:00")
val zone = ZoneId.of("Europe/Berlin")
val scheduled = local.atZone(zone)
~~~

`ZonedDateTime` gắn wall time với zone rules và offset được resolve. Nhưng `atZone` có default behavior khi gặp gap/overlap; **không** dùng mặc định nếu nghiệp vụ cần lựa chọn khác. Kiểm explicit gap/fold policy ở mục 8.

### 6.6. Phân loại dữ liệu trước khi chọn storage

| Trường nghiệp vụ | Type đề xuất | Ví dụ | Không nên |
| --- | --- | --- | --- |
| Sự kiện đã xảy ra | Instant | Server ACK timestamp | Lưu formatted string |
| Due date cả ngày | LocalDate | 2026-07-16 | Midnight UTC |
| Giờ mở cửa | LocalTime | 09:00 | Instant giả |
| Lịch hẹn local tại công trình | LocalDateTime + ZoneId + resolution policy | 2026-03-29 02:30 Europe/Berlin | LocalDateTime đơn lẻ |
| Event đã chốt instant | Instant + zone ID nếu cần giữ display context | 2026-10-25T00:30Z | Chỉ lưu “02:30” |
| Recurrence | Local rule + zone + calendar semantics | Every Monday 09:00 Berlin | Lặp mỗi 604800 giây |
| Month/year due date | Calendar components/LocalDate + calendar ID nếu nghĩa lịch | 1 Ramadan (calendar-specific) | Chỉ lưu chuỗi hiển thị |

### 6.7. API wire format phải nói rõ semantics

~~~json
{
  "acknowledged_at": "2026-07-15T07:00:00Z",
  "due_date": "2026-07-16",
  "appointment": {
    "local_date_time": "2026-03-29T02:30:00",
    "time_zone": "Europe/Berlin",
    "gap_policy": "reject_and_request_new_time"
  }
}
~~~

Đây là JSON minh họa; API thật phải định nghĩa schema/version, validation và timezone database authority. `due_date` không có `Z`; appointment có zone ID và gap policy; ACK là instant. Không nhận `GMT+1` hoặc abbreviation như `CET` làm canonical zone nếu business cần quy tắc đầy đủ.

### 6.8. Calendar system là dimension khác của date storage

Một event lưu Gregorian ISO date để trao đổi backend có thể được render bằng Buddhist/Japanese/Islamic calendar. Nếu domain event có ý nghĩa “ngày 1 của tháng Ramadan” hoặc “ngày đầu tháng lịch Hebrew”, lưu **calendar identifier + components/rule** cùng policy cần thiết, không chuyển sang Gregorian date rồi xóa calendar semantics. Với due date công trình theo hợp đồng, Gregorian ISO LocalDate có thể là canonical; alternate calendar chỉ là presentation. Product phải quyết định rõ từng field.

## 7. Time zone, offset, device travel và timezone database

### 7.1. Offset không phải time zone

`+01:00` là một offset ở một thời điểm. `Europe/Berlin` là một zone ID chứa lịch sử/luật có thể chuyển giữa +01:00 và +02:00. Không lưu `UTC+1` cố định cho lịch hẹn tương lai ở Berlin nếu cần DST. Dùng IANA zone IDs, kiểm alias/canonicalization và dữ liệu runtime.

### 7.2. Hai policy hiển thị khác nhau

**Fixed business zone:** lịch hẹn luôn hiển thị theo zone của công trình, bất kể thiết bị ở đâu. **Device-current zone:** lịch hẹn instant được hiển thị theo timezone thiết bị hiện tại. Cả hai đều hợp lệ cho các sản phẩm khác nhau; không tự chọn theo UI language.

Ví dụ event tại Berlin:

~~~text
event instant: 2026-07-15T07:00:00Z
business zone: Europe/Berlin (09:00 CEST)
device zone: Asia/Ho_Chi_Minh (14:00 ICT)
~~~

Nếu FieldClock hiển thị giờ địa điểm công trình, UI ghi 09:00 Berlin. Nếu hiển thị theo thiết bị, UI ghi 14:00 tại Việt Nam. Một thiết kế tốt có thể ghi cả hai kèm labels; **không** đổi instant.

### 7.3. User travel không tự thay time zone của event

Khi kỹ thuật viên đi từ Berlin tới Việt Nam:

- Event đã chốt instant: cùng instant, display có thể đổi theo zone policy.
- Appointment “09:00 Berlin local”: giữ local time/zone của Berlin.
- Reminder “30 phút trước event”: tính từ instant đã chốt, không lấy giờ đồng hồ hiện tại cộng theo zone sai.
- Due date all-day: giữ LocalDate theo business calendar.
- Daily local opening time: có thể theo business zone hoặc device zone, phải định nghĩa.

### 7.4. Time zone database có thể cập nhật

Chính phủ có thể thay đổi luật DST hoặc offset. OS/runtime có thể nhận tz database update khác nhau; server và thiết bị có thể tạm thời không cùng version. Với event tương lai được biểu diễn bằng wall time + zone, cách resolve instant có thể đổi theo luật mới. Lưu **zone ID và business meaning**, xác định authority khi resolve; ghi audit/notification policy khi re-schedule. Đừng hardcode danh sách DST dates nhiều năm trong business logic.

### 7.5. Kiểm time zone bị đổi trong khi app background

Test:

1. Tạo event/reminder khi device zone `Europe/Berlin`.
2. Đưa app background/force stop.
3. Đổi device zone sang `Asia/Ho_Chi_Minh`.
4. Mở lại app; xác định config refresh.
5. Kiểm formatter, date picker, timeline và reminder scheduling.
6. Xác nhận business zone/event instant/LocalDate không đổi ngoài policy.
7. Kiểm widget/notification extension không dùng cached timezone cũ.

### 7.6. Time zone auto và manual

Device có thể bật automatic time zone hoặc user chọn thủ công. App không nên ép sửa OS time zone; chỉ đọc current preference khi policy yêu cầu, đồng thời hỗ trợ manual setting. Không giả GPS location là time zone chính xác hoặc gửi location tracking chỉ để format ngày.

### 7.7. DST không có ở mọi zone và không luôn chuyển một giờ

Một số zone không dùng DST; một số thay đổi lịch sử có độ dài khác một giờ; luật thay đổi theo thời gian. Test dựa zone rules/tzdb chứ không viết `if month in [3,10] then add one hour`. Với test lịch sử, timezone database version còn quan trọng hơn.

### 7.8. Zone IDs và user input

Chỉ chấp nhận zone IDs trong allowlist/IANA database mà product hỗ trợ. Kiểm input null/invalid/alias, không cho một arbitrary string tạo memory/cache explosion. Khi user nhập thành phố, dùng resolver/location service có consent; không đoán zone từ locale hoặc region tag.

## 8. DST gap và fold: kiểm thử giờ không tồn tại hoặc bị lặp

### 8.1. Gap: local time không tồn tại

Tại `Europe/Berlin`, fixture `2026-03-29 02:30` nằm trong giờ bị bỏ qua khi đồng hồ chuyển từ 02:00 sang 03:00. Nếu user chọn giờ đó:

- **Reject:** báo giờ không tồn tại, yêu cầu chọn giờ hợp lệ.
- **Shift forward:** chuyển tới next valid local time theo policy, thường 03:00/hoặc giữ phần phút tùy rule được chọn.
- **Ask user:** cho user chọn 03:00 hoặc thời gian khác.

Không có một câu trả lời phù hợp cho mọi nghiệp vụ. Appointment bệnh viện/thi công có thể yêu cầu reject; một recurrence có thể shift theo rule. Cần ghi policy và hiển thị kết quả rõ.

### 8.2. Fold: local time xảy ra hai lần

`2026-10-25 02:30 Europe/Berlin` xuất hiện hai lần:

| Local time | Offset | Instant |
| --- | --- | --- |
| 02:30 lần đầu (summer offset) | +02:00 | 2026-10-25T00:30:00Z |
| 02:30 lần hai (winter offset) | +01:00 | 2026-10-25T01:30:00Z |

Hai instant cách nhau **1 giờ** dù clock face cùng là 02:30. UI cần phân biệt “lần đầu/lần sau”, offset hoặc lựa chọn cụ thể khi ambiguity có ảnh hưởng. Không chỉ lưu local text “02:30”.

### 8.3. Java ZoneRules kiểm valid offsets

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId

fun inspectWallTime(local: LocalDateTime, zone: ZoneId): Int {
    val rules = zone.rules
    return rules.getValidOffsets(local).size
}

// 0 = gap, 1 = unique local time, 2 = overlap/fold
~~~

Đây là cách phân biệt trước khi chọn policy. Với overlap, code có thể lấy valid offsets và hỏi/áp dụng explicit earlier/later choice. Với gap, xem `ZoneOffsetTransition` để quyết định shift/reject. Không gọi `local.atZone(zone)` rồi bỏ qua default resolution.

### 8.4. Java resolve fold explicit

~~~kotlin
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZonedDateTime

fun resolveFoldLater(
    local: LocalDateTime,
    zone: ZoneId
): ZonedDateTime {
    val initial = local.atZone(zone)
    return initial.withLaterOffsetAtOverlap()
}
~~~

Ví dụ này chọn **offset muộn hơn** nếu local time nằm trong overlap; với local time bình thường, instant giữ nguyên. Đây chỉ là một policy minh họa; không dùng cho mọi event mà không có product decision.

### 8.5. Swift Calendar matching policy

Foundation có các API tìm ngày theo components và policy khi gặp giờ không tồn tại/repeated time (ví dụ `Calendar.nextDate(after:matching:matchingPolicy:repeatedTimePolicy:direction:)`, tùy target). Kiểm enum options/availability trong SDK đang dùng. Định nghĩa rõ:

- Giờ không tồn tại: nextTime/nextTimePreservingSmallerComponents/strict hoặc behavior tương ứng.
- Giờ lặp: first hay last occurrence.
- User edit: show choice hoặc reject.
- Recurrence: giữ wall clock, instant hay shift theo business rule.

Không dùng `Calendar.date(from:)` và giả mọi DST cases đều được resolve theo đúng policy mong muốn.

### 8.6. Test boundaries hai phía

Với mỗi gap/fold:

- Một phút trước transition.
- Exact boundary.
- Một phút sau transition.
- Giờ local bị thiếu/giờ local bị lặp.
- Instant UTC trước/sau.
- Recurring event đi qua transition.
- Notification scheduled trước transition.
- App bị kill/background khi transition xảy ra.

### 8.7. Reminder trước/sau event

“Nhắc 30 phút trước event” nên tính từ **resolved instant** của appointment. “Nhắc lúc 09:00 mỗi ngày” là wall-clock recurrence và cần zone/calendar rule. Hai semantics khác nhau; nếu cùng dùng `LocalTime` hoặc cùng cộng 1.800 giây thì một trong hai có thể sai.

### 8.8. Audit và giải thích với user

Khi app tự shift/reject giờ gap hoặc chọn lần đầu/lần hai trong fold, lưu resolved decision (local input, zone, chosen offset/instant, policy version) theo mức tối thiểu cần audit. UI nên cho user biết thời gian đã được đổi khi điều đó ảnh hưởng cuộc hẹn. Không log location/person data dư thừa để chứng minh timezone.

## 9. Recurrence: ngày lịch lặp lại khác duration cố định

### 9.1. “Mỗi ngày lúc 09:00” không phải “sau 24 giờ”

Nếu user đặt mỗi ngày 09:00 tại Berlin, recurrence nên là rule theo wall clock + `Europe/Berlin`. Ngày DST có thể 23/25 giờ, nên hai lần 09:00 cách nhau không nhất thiết 86.400 giây. Nếu user đặt “lặp mỗi 24 giờ từ thời điểm bắt đầu”, đó là duration-based interval khác.

### 9.2. Mô hình recurrence

~~~json
{
  "rule_id": "RULE-FC-DAILY-01",
  "frequency": "DAILY",
  "interval": 1,
  "local_time": "09:00:00",
  "time_zone": "Europe/Berlin",
  "calendar_id": "gregorian",
  "gap_policy": "shift_to_next_valid_time",
  "fold_policy": "first_occurrence",
  "effective_from": "2026-01-01"
}
~~~

Đây là schema giả lập; recurrence thật có thể dùng RFC 5545 RRULE hoặc contract riêng. Cần xác định exception/holiday/end date, user edits, timezone database update và recurrence instance identity. Không tự giả một trường `frequency=DAILY` đủ để mô tả mọi business calendar.

### 9.3. Weekly recurrence và week start

“Mỗi thứ Hai” có thể là weekday theo calendar, không là index 1 nếu code dùng Sunday=1. Lưu semantic weekday (ISO day-of-week hoặc calendar-aware component) rõ; render weekday name theo locale. Test first weekday khác nhau và locale changes không làm recurrence chuyển sang ngày khác.

### 9.4. Monthly recurrence

“Ngày 31 mỗi tháng” không có trong mọi tháng. Product phải chọn:

- Skip month không có ngày 31.
- Last day of month.
- Clamp về ngày cuối tháng.
- Shift overflow sang tháng sau.

Đừng dựa default của `plusMonths(1)` nếu chưa xác định policy. Ví dụ Jan 31 + 1 month có thể thành Feb 28/29, Mar 3, hoặc một result khác tùy API/algorithm; test explicit.

### 9.5. Annual recurrence và leap day

Ngày 29/2 lặp mỗi năm phải định nghĩa khi năm không nhuận: 28/2, 1/3 hay skip. Test năm nhuận/không nhuận (2024, 2025, 2028) và khi user chọn calendar khác. Không dùng số ngày cố định 365 để tính “năm sau”.

### 9.6. Calendar-specific recurrence

“Ngày đầu tháng Hijri” không giống “ngày 1 Gregorian mỗi tháng”. Một số lịch có leap months, tháng dài/ngắn hoặc dữ liệu thiên văn/observational khác nhau. Cần calendar identifier/version và business rule, kiểm runtime data, không quy đổi một lần sang Gregorian rồi lặp theo số ngày cố định.

### 9.7. Reminder schedule và notification permission

Android/iOS có giới hạn background execution, exact alarms, notification permission và delivery timing. Không hứa reminder chính xác từng giây nếu nền tảng không bảo đảm. Tách:

- Event occurrence (canonical instant hoặc recurrence instance).
- Reminder trigger (relative duration/wall time).
- OS scheduled notification identifier.
- Delivery status (scheduled/delivered/permission denied).

Locale/calendar change có thể yêu cầu refresh text/time display và reschedule, nhưng không tạo duplicate notification. Test sau process restart và permission changes.

### 9.8. Recurrence exceptions và idempotency

Nếu user đổi một occurrence duy nhất, cần exception gắn với recurrence rule ID/instance date canonical. Đổi locale không được coi như edit event. Background scheduler phải dedupe theo stable IDs và timezone policy; không sinh lại hàng loạt reminders mỗi lần Activity/Scene re-render.

## 10. Calendar systems, era, leap year và month arithmetic

### 10.1. Gregorian leap-year rule

Trong Gregorian calendar, năm nhuận chia hết cho 4, ngoại trừ năm chia hết cho 100 nhưng không chia hết cho 400. Vì vậy 2000 là năm nhuận, 1900 không; 2024/2028 là năm nhuận, 2025/2026 không. Dùng calendar API, không viết một điều kiện đơn giản `year % 4 == 0` cho mọi thế kỷ.

### 10.2. Buddhist calendar

Trong Buddhist calendar phổ biến tại Thái Lan, năm có thể hiển thị cao hơn Gregorian 543 năm (ví dụ 2026 tương ứng 2569 trong cách biểu diễn thông dụng). Tuy nhiên, **không** tự cộng 543 cho mọi locale `th`: runtime calendar/era, locale preferences và product rules quyết định. Test year/month/day, parsing, picker và export nhất quán.

### 10.3. Japanese calendar và era boundaries

Japanese calendar biểu diễn năm theo era (ví dụ Reiwa). Khi era chuyển, một Gregorian year có thể chứa phần cuối era cũ và đầu era mới. Test ngày sát ranh giới era, năm 1 của era, formatter, picker, recurrence và parser. Không giả `yearOfEra` luôn là Gregorian year; lưu canonical date/instant cùng calendar semantics.

### 10.4. Islamic calendar variants

Các implementation Islamic calendar có thể dùng calculation/tabular hoặc dữ liệu quan sát/authority khác nhau; Umm al-Qura có data source riêng. Cùng một ngày Gregorian có thể mapping khác giữa implementations. Nếu business yêu cầu chính xác lịch tôn giáo hoặc deadline chính thức, chọn **authority/data source** và policy đã xác minh, không tuyên bố mọi `islamic` identifiers tương đương.

### 10.5. Leap months và month numbering

Một số calendar có tháng nhuận hoặc month codes/numbering không tương đương Gregorian 1–12. Test month identifiers, leap month, year length, day count, next month/year. Không lưu chỉ `month=7` nếu calendar ID/era context bị bỏ mất; có thể gây hiểu sai khi đọc lại.

### 10.6. Cộng tháng không giống cộng 30 ngày

`addMonths(1)` là calendar arithmetic; `plusDays(30)` là duration/date arithmetic khác. Với ngày 31, cuối tháng, leap day và alternate calendar, kết quả cần theo product rule. Một invoice monthly due date có thể là last day-of-month, còn recurring meeting ngày 15 thì giữ day-of-month; định nghĩa riêng.

### 10.7. All-day events

All-day event có `startDate/endDateExclusive` hoặc date range theo contract; nó không phải một event tại 00:00 UTC. Nếu user chọn 2026-03-29 cả ngày, thiết bị ở timezone khác vẫn nên hiển thị đúng ngày theo policy. Calendar API thường biểu diễn end exclusive trong range; kiểm inclusive/exclusive để không hiển thị thêm/mất một ngày.

### 10.8. Month/year boundary và locale display

Test:

- Ngày đầu/cuối tháng.
- Feb 28/29 và 31-day months.
- Năm chuyển era.
- Tháng nhuận.
- Calendar year vs week-based year.
- Picker navigation across year/month.
- Accessibility announcements cho era/month names.
- Export/import round-trip canonical values.

### 10.9. Không tự chuyển calendar của record khi user đổi display calendar

Một record lưu Gregorian date canonical có thể hiển thị Buddhist/Japanese date view; khi user quay lại Gregorian, record vẫn cùng ngày. Nếu record business semantics là ngày theo Islamic calendar, giữ calendar identity/components thay vì chuyển một lần sang Gregorian mà bỏ gốc. **Display conversion** và **domain conversion** phải là hai thao tác rõ ràng.

## 11. Week rules, week-year và ngày đầu tuần

### 11.1. First day of week

Một calendar grid có thể bắt đầu từ Sunday hoặc Monday tùy locale/preference. Nếu code giả `Monday=0` hoặc `Sunday=0` mà không chuyển mapping, ngày sẽ lệch cột hoặc tuần lặp. Lưu/compute theo semantic weekday API (ISO day-of-week hoặc calendar weekday) rồi map sang UI order theo calendar/locale policy.

### 11.2. Minimum days in first week

Week number phụ thuộc số ngày tối thiểu của tuần đầu năm. ISO 8601 dùng Monday và ít nhất 4 ngày; locale khác có thể dùng một quy tắc khác. Vì vậy cùng một ngày cuối tháng 12/đầu tháng 1 có thể thuộc **week 1 của week-based year kế tiếp** hoặc week 52/53 của năm trước.

### 11.3. ISO week-year khác calendar year

Ví dụ `2021-01-01` theo ISO week date thuộc **week 53 của week-year 2020**, dù Gregorian calendar year là 2021. Nếu UI hiển thị “Week 53, 2020” mà code ghép `date.year` thành 2021 thì bug. Test riêng `weekBasedYear` và `weekOfWeekBasedYear`.

### 11.4. Android WeekFields

~~~kotlin
import java.time.LocalDate
import java.time.temporal.WeekFields
import java.util.Locale

fun weekLabel(date: LocalDate, locale: Locale): Pair<Int, Int> {
    val fields = WeekFields.of(locale)
    val week = date.get(fields.weekOfWeekBasedYear())
    val year = date.get(fields.weekBasedYear())
    return year to week
}
~~~

Kết quả cần được so với expected fixtures theo locale/week policy. Nếu sản phẩm bắt buộc ISO week bất kể locale, dùng ISO fields rõ ràng, không để locale formatter tự đổi.

### 11.5. iOS Calendar week properties

Foundation Calendar có `firstWeekday` và `minimumDaysInFirstWeek` (cùng identifier/locale/timezone). Cần kiểm values thực trên calendar được chọn và deployment target. Đừng hardcode Sunday/Monday theo một thị trường rồi áp cho tất cả; cũng đừng giả một date picker đã render locale nghĩa là backend report dùng cùng week-year.

### 11.6. Báo cáo và analytics

Nếu dashboard nhóm doanh thu/số cuộc hẹn theo tuần, định nghĩa week policy ở **business/report contract**. Client locale chỉ có thể điều khiển cách trình bày calendar grid. Hai người dùng khác locale có thể thấy cùng một tuần business theo cách label khác; backend aggregate không nên thay grouping chỉ vì app language.

### 11.7. Week picker và navigation

Kiểm:

- Tuần đầu/cuối năm.
- Năm có week 52/53.
- First day of week khác.
- Min days 1/4/7.
- Month view chuyển tháng khi tuần bắt đầu từ tháng trước.
- RTL layout và weekday order.
- Accessibility label “Week 1 of 2027” theo đúng week-year.

### 11.8. Calendar locale không tự đổi business deadline

Một deadline “trước tuần ISO 14” có semantics khác “trước tuần thứ 14 theo locale”. Ghi rõ calendar/week rule ID trong API nếu business cần; không dựa current locale trên client để tính deadline server.

## 12. Hour cycle, digits, date patterns và locale formatting

### 12.1. 12-hour và 24-hour clock

`hc=h12`, `hc=h23` là preferences có thể ảnh hưởng cách hiển thị. 12-hour có AM/PM; 24-hour không. Các ranh giới cần test:

- 00:00 / midnight.
- 00:01.
- 11:59.
- 12:00 noon.
- 12:01.
- 23:59.

Không tạo pattern `hh:mm a` hoặc `HH:mm` cho mọi locale bằng một hằng số. Dùng localized formatter/OS user preference và verify hour cycle thực tế.

### 12.2. Locale digits và numbering system

`nu=latn`, `nu=thai`, `nu=arab` có thể yêu cầu các hệ chữ số khác nhau. Display count/date bằng digits bản địa nhưng:

- API values vẫn numeric typed.
- Record IDs/serials không tự đổi chữ số hoặc mất leading zeros.
- Copy/paste phải giữ ID chính xác.
- Parsing cần chấp nhận numbering systems được hỗ trợ.
- Screen reader phải đọc đúng ngôn ngữ/giá trị.

### 12.3. Date order và month names

Ngày `04/05/2026` có thể là 4 May hoặc April 5 theo locale. Không dùng chuỗi này làm wire/storage. Date picker và text field phải có context/label, ví dụ tên tháng đầy đủ hoặc input segmented. Test các ngày mơ hồ như 01/02 và 11/12, không chỉ một screenshot.

### 12.4. Relative dates

“Hôm nay”, “ngày mai”, “thứ Hai tuần sau” phụ thuộc current clock, calendar và timezone. Một cache string relative date cần invalidation khi qua midnight hoặc time zone đổi. Với thông tin lịch hẹn quan trọng, hiển thị **absolute date/time** cùng relative hint nếu có nguy cơ mơ hồ.

### 12.5. Android localized formatters

Java/Android có `DateTimeFormatter`, `DateFormat`, `NumberFormat`, Android ICU APIs và format styles. API/CLDR behavior khác theo OS. Dùng explicit `Locale`, `ZoneId`, chronology khi cần; không dùng localized string để parse về domain date. Test 12/24-hour preferences và numbering system trên target devices.

### 12.6. iOS localized formatters

Foundation có `Date.FormatStyle`, `DateFormatter`, `NumberFormatter`, `RelativeDateTimeFormatter`, `Calendar` và `Locale`. Có thể dùng format style theo locale nhưng cần explicit calendar/timezone khi domain yêu cầu. Cache formatter có key/config đúng; invalidate khi locale/calendar/timezone hoặc hour-cycle preference thay.

### 12.7. Collation và search

Thứ tự sắp xếp tên tháng, tên người, ký tự có dấu có thể phụ thuộc locale/collation. Test:

- Sorting stable khi đổi locale.
- Search không mất dấu nếu product muốn accent-insensitive.
- Case mapping không dùng locale-sensitive lowercasing cho IDs/tokens.
- Turkish dotted/dotless I và Unicode normalization nếu app hỗ trợ.
- Arabic/Cyrillic/Thai/Chinese names.

Sort order của UI không được làm đổi thứ tự business records/authorization; database sort và localized display sort có thể là hai policy khác nhau.

### 12.8. Measurement system

Locale/region có thể gợi ý metric/US customary nhưng user/business preference có thể khác. Lưu distance canonical (ví dụ meters) và format qua unit formatter; không đổi số đo gốc khi chuyển ngôn ngữ. Với kỹ thuật/công trình, độ chính xác, rounding và tolerance quan trọng hơn text hiển thị đẹp.

## 13. Date input, picker, parsing và validation

### 13.1. Không parse ngày bằng một pattern cho mọi locale

~~~kotlin
// Fragile: ambiguous input such as 04/05/2026.
val date = LocalDate.parse(userText)
~~~

`LocalDate.parse` không mặc định hiểu arbitrary localized date strings; ISO parser chỉ xử lý format ISO. Với user input, dùng locale-aware date picker hoặc parser đã cấu hình locale/calendar/strictness; nếu nghiệp vụ cần một ngày cụ thể, lưu canonical date sau validation.

### 13.2. Strict vs lenient parsing

Parser lenient có thể biến ngày không tồn tại thành ngày kế tiếp/tháng kế tiếp. Điều này nguy hiểm với due date hoặc legal date. Chọn strict validation nếu user nhập ngày; nếu có correction tự động, giải thích rõ và yêu cầu xác nhận. Test `31/04`, `29/02` năm không nhuận, era-year không hợp lệ và ngày không có trong calendar.

### 13.3. Calendar picker và calendar identity

Date picker có thể theo current calendar, locale và timezone; app có thể có custom picker. Kiểm selected date roundtrip: chọn Buddhist 2569-07-16 → lưu canonical date → mở lại vẫn hiện đúng theo Buddhist calendar; đổi sang Gregorian phải cùng một ngày thực. Với event time, chọn date/time cần zone + gap/fold policy.

### 13.4. Validation message cũng phải theo field semantics

“Ngày kết thúc phải sau ngày bắt đầu” so sánh LocalDate hay Instant? Với all-day range, compare date range; với timed appointments, compare resolved instants/zone policy. Không so localized strings theo lexical order. Lỗi validation phải localize và announce bằng VoiceOver/TalkBack.

### 13.5. Input 12/24-hour và AM/PM

Một text field nhập `12:30 AM` không thể parse như 12:30 trưa. Một user có thể dùng 24-hour input `00:30`. Hãy dùng picker/input mode theo locale preference, xác nhận noon/midnight, và giữ value typed. Test khi device 24-hour setting đổi giữa lúc draft đang mở.

### 13.6. Calendar fields không luôn có cùng month/day range

Một UI custom picker hardcode 12 tháng, 31 ngày hoặc năm 1–9999 có thể sai với calendar-specific months/eras. Ưu tiên native/locale-aware APIs; nếu custom, lấy component ranges từ calendar implementation và kiểm leap month/era boundaries.

### 13.7. User edit một date-only field khi offline

Lưu canonical LocalDate/calendar semantics bền cùng draft revision. Đổi locale/calendar chỉ refresh display; không reset input, không auto-convert sang một ngày khác nếu user chưa chọn. Khi reconnect, backend validate cùng contract, không parse chuỗi localized đã lưu.

### 13.8. Input error và privacy

Đừng log raw date-of-birth, appointment location hoặc personal calendar event khi debug parser. Telemetry nên dùng error code, locale/calendar IDs và synthetic boundary category. Date/time có thể nhạy cảm; áp dụng data minimization/retention.

## 14. Thay đổi settings trong vòng đời ứng dụng

### 14.1. Các thay đổi có thể xảy ra

Người dùng có thể thay:

- App language.
- System preferred languages.
- Region/format locale.
- Calendar preference.
- Time zone tự động/thủ công.
- 12/24-hour clock.
- Numbering system/measurement preference.
- Date/time thủ công hoặc tự động.

Một số setting có thể được quản riêng theo OS, app hoặc account; app phải xác định **nguồn nào là authoritative** cho mỗi field.

### 14.2. Refresh khi foreground/resume

Khi app quay lại foreground, đọc lại config provider có scope rõ, so effective configuration revision và refresh những thành phần phụ thuộc. Không nhất thiết reload business data; chỉ re-render/format nếu instant/date/record không đổi. Tránh chỉ dựa một event callback vì process có thể bị kill khi background.

### 14.3. Android lifecycle

App language/config changes có thể recreate Activity; time/date/timezone changes có system broadcasts. Kiểm:

- ViewModel/saved state giữ form.
- Database/file store giữ records/originals.
- Context/Resources mới cho string/formatter.
- Worker scheduling dedupe.
- Widget/notification refresh theo policy.
- App process restart vẫn đọc canonical values.

### 14.4. iOS lifecycle

SwiftUI View có thể re-render, UIKit scene có thể activate lại, app/extension có thể dùng context khác. Refresh locale/calendar/timezone dependencies ở layer quản lý state/config; không gọi side effects trong body/view recomputation. Test multiple scenes và notification/widget extension.

### 14.5. User thay settings khi form đang mở

Giữ typed form values, selection IDs và dirty state. Reformat displayed labels, nhưng không parse lại text đã format rồi overwrite typed value. Nếu field hiển thị giờ đổi 12h→24h, giữ cùng LocalTime/Instant. Nếu calendar đổi, giữ canonical date/selection và render tương ứng; yêu cầu user xác nhận nếu domain conversion có thể đổi ý nghĩa.

### 14.6. Settings revision và stale callbacks

Mỗi async formatting/content response nên gắn config revision hoặc requested locale/timezone. Nếu response cũ về sau khi user đổi setting, không ghi đè view hiện tại. Background callback của user A không được render data khi B đã login. Locale/calendar revision không thay auth/session generation.

### 14.7. Scheduled reminders và notification refresh

Nếu setting đổi làm thay đổi **display** nhưng không đổi event instant, chỉ refresh content/zone labels. Nếu policy dựa wall clock/current zone, có thể cần reschedule. Dedupe bằng stable reminder ID và cancellation/version policy; không schedule duplicate khi Activity/Scene recreate. Kiểm notification permission và background limits.

### 14.8. Offline và reconnect

Khi offline:

- Static localized resources vẫn có sẵn.
- User settings được lưu local theo policy.
- Event/date/record canonical không bị rewrite theo locale.
- Cached backend content có locale/config version.
- Pending upload IDs và originals bền.

Khi reconnect, sync preferences/config version nếu cần, nhưng không overwrite settings mới hơn bằng response cũ; dùng revision/last-write policy có chủ đích.

### 14.9. Locale change không phải logout hoặc data migration

Không clear account/session/database vì user đổi language/calendar. Nếu app cần migrate preference schema, version migration riêng, backup state và test rollback. **Locale config cache** có thể bị evict; **business data** không bị xóa theo thao tác đó.

## 15. Kiến trúc test deterministic cho thời gian và locale

### 15.1. Không gọi clock toàn cục ở domain logic

Một function trực tiếp gọi `Date()`/`Date.now`/`Instant.now()` sẽ phụ thuộc thời điểm chạy, khó test midnight/DST. Inject clock:

~~~kotlin
import java.time.Clock
import java.time.Instant

class DeadlineService(private val clock: Clock) {
    fun isOverdue(deadline: Instant): Boolean =
        clock.instant().isAfter(deadline)
}

val fixedClock = Clock.fixed(
    Instant.parse("2026-07-15T07:00:00Z"),
    java.time.ZoneOffset.UTC
)
~~~

### 15.2. Swift inject DateProvider/Clock abstraction

~~~swift
import Foundation

protocol DateProviding {
    var now: Date { get }
}

struct FixedDateProvider: DateProviding {
    let now: Date
}

struct SystemDateProvider: DateProviding {
    var now: Date { Date.now }
}
~~~

Một protocol nhỏ phù hợp deployment target nếu không dùng trực tiếp Swift Clock APIs. Unit tests dùng fixed provider để kiểm deadline/relative labels; UI tests cấu hình locale/calendar/timezone explicit. Không để test chạy phụ thuộc giờ thật của máy developer.

### 15.3. Inject locale/calendar/timezone cùng clock

Testable service có thể nhận:

~~~text
Clock / DateProvider
Locale
Calendar identifier + configured Calendar
TimeZone / ZoneId
Week rules
Numbering system / hour-cycle policy
TZ database/runtime version (where available)
~~~

Đây là dependency set minh họa; chỉ inject những thành phần service thực sự dùng. Tránh một singleton global có thể bị test khác mutate đồng thời.

### 15.4. Unit tests cho pure date logic

Kiểm các hàm:

- Leap-year/month length.
- Month-end recurrence policy.
- Week-of-year/week-based-year.
- Instant ↔ ZonedDateTime conversions.
- Gap/fold valid offsets and resolution.
- LocalDate all-day roundtrip.
- Calendar-specific components.

Pure tests nhanh nhưng không thay platform resource/date-picker integration tests.

### 15.5. Integration tests cho actual OS behavior

Android instrumentation/device và iOS simulator/device cần xác minh:

- Locale selection/effective preferences.
- Native date picker/calendar display.
- System date/time/timezone change.
- App lifecycle/background/notifications.
- Calendar APIs và timezone database behavior.
- Numbering/hour-cycle settings.
- Widgets/extensions.

Không mock hết OS behavior rồi tuyên bố app hỗ trợ mọi calendar.

### 15.6. Snapshot tests phải cố định mọi input

Một screenshot date label cần cố định:

~~~text
instant/date components
locale and calendar
time zone
hour cycle and numbering system
font scale / layout direction
app build and OS/runtime version
clock if relative text is used
~~~

Nếu thiếu một biến, cùng screenshot test có thể khác giữa developer/CI/OS update. Khi snapshot đổi, reviewer cần phân biệt đúng locale data update hay regression.

### 15.7. Time travel và test boundaries

Đặt fixed clock ngay trước/sau:

- Midnight local vs UTC.
- Month/year boundary.
- DST gap/fold.
- Leap day.
- Week 1/53 boundary.
- Japanese era change.
- Calendar month transition/leap month.
- Notification fire time và deadline threshold.

Test một phút/giây trước/sau boundary, không chỉ giữa ngày bình thường.

### 15.8. Property tests và invariant

Các invariant hữu ích:

- Formatting cùng instant/locale/calendar/zone/config phải deterministic trong cùng runtime data version.
- Reformat không đổi instant/LocalDate/domain ID.
- Date-only roundtrip giữ cùng calendar date theo contract.
- Locale switch lặp n lần không thay records/owner/operation IDs.
- Time zone display policy không đổi canonical event instant.
- All-day date không dịch ngày do timezone offset.
- Calendar arithmetic tuân policy đã định cho month end/leap.
- Không có duplicate reminder IDs sau re-render/reschedule.

### 15.9. Kiểm dữ liệu tzdb và CLDR

Khi device và server cho kết quả khác, ghi runtime/OS/tzdb/CLDR version nếu có thể lấy; không hardcode một expected output thiếu version. Với sự kiện tương lai, xác định server hay client là authority để resolve; khi luật thay đổi, có policy re-resolve, notify user và audit. Không assume timezone rules sẽ bất biến trong suốt vòng đời app.

### 15.10. Flaky test và parallel tests

Không thay process-wide default locale/timezone trong nhiều tests chạy song song nếu chúng chia sẻ process/global state. Ưu tiên inject explicit config, tạo test isolation, restore settings và dùng simulator/device profile riêng khi cần. Không sleep để chờ midnight; dùng fake clock/time provider và deterministic scheduler.

## 16. Ma trận kiểm thử thay đổi locale, calendar và time zone

### 16.1. Cấu trúc một test case

~~~text
case_id
platform / OS / app build / device profile
requested language tag and resolved language tag
effective formatting locale / calendar identifier / time zone
hour cycle / numbering system / week rules
fixed clock / input date or instant / business field type
precondition and action (foreground/background/settings change)
expected display + expected canonical value
expected recurrence/notification + accessibility result
observed result / PASS / FAIL / BLOCKED / NOT_RUN / N/A
reviewer / evidence / tested_at / runtime data version
~~~

Một test date/time cần ghi **calendar và zone**, không chỉ locale. Một test đổi ngôn ngữ cần ghi **business value trước/sau**. Một test recurrence phải ghi wall-time/instant policy và gap/fold policy.

### 16.2. Nhóm A — locale tags, preference và platform selection

| ID | Input/thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| LOC-01 | Parse `en-GB` | Language=en, region=GB | BCP 47 |
| LOC-02 | Parse `zh-Hant-TW` | Script Hant được giữ | Script |
| LOC-03 | Parse `th-TH-u-ca-buddhist` | Calendar extension được nhận nếu runtime hỗ trợ | Extension |
| LOC-04 | Parse `ar-SA-u-ca-islamic-umalqura-nu-arab` | Calendar/numbering được kiểm riêng | Extension |
| LOC-05 | Malformed/unsupported locale | Safe validation/fallback, không crash | Input |
| LOC-06 | App language khác system language | App UI theo policy per-app | Preference |
| LOC-07 | Follow system sau explicit override | Override được xóa, app theo OS | Preference |
| LOC-08 | Locale extension unsupported | Effective preference/fallback được ghi rõ | Capability |
| LOC-09 | User chọn Arabic + Gregorian | Không tự ép Islamic calendar | Independence |
| LOC-10 | Device đổi region nhưng giữ language | Format theo policy, business values không đổi | Region |
| LOC-11 | 12h→24h khi form đang mở | Cùng typed time, format mới | Hour cycle |
| LOC-12 | Locale change lúc app background | Resume refresh, không stale format | Lifecycle |
| LOC-13 | Settings response cũ về sau locale mới | Stale callback không overwrite current config | Async |
| LOC-14 | User A logout, B login | Calendar/cache/data không leak session | Security |
| LOC-15 | Multiple preferred languages | Resolver chọn supported locale đúng policy | Locale list |
| LOC-16 | Per-app language trên Android/iOS targets | Đúng theo OS/API/deployment matrix | Platform |

### 16.3. Nhóm B — calendar, week, date input và formatting

| ID | Input/thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| CAL-17 | Buddhist year 2026 | Display year theo calendar runtime, canonical date giữ nguyên | Calendar |
| CAL-18 | Japanese era/year | Era boundary và year-of-era đúng | Era |
| CAL-19 | Islamic/Umm al-Qura date | Đúng implementation/data authority | Calendar data |
| CAL-20 | Gregorian 1900 vs 2000 | 1900 không leap, 2000 leap | Leap |
| CAL-21 | Feb 28/29/Mar 1 | Date arithmetic đúng năm nhuận | Leap |
| CAL-22 | Month 31 + 1 month | Kết quả theo explicit product rule | Month-end |
| CAL-23 | Calendar with leap month | Month identity/sequence không mất | Leap month |
| CAL-24 | All-day 2026-03-29 qua timezone đổi | LocalDate giữ nguyên | Date-only |
| CAL-25 | `2021-01-01` ISO week | Week 53, week-year 2020 | Week |
| CAL-26 | Locale Sunday vs Monday start | Grid order đúng, date selection không đổi | Week |
| CAL-27 | Minimum days first week khác | Week-year theo policy | Week |
| CAL-28 | Date text `04/05/2026` | Không parse mơ hồ sai | Input |
| CAL-29 | Invalid date 31/04 | Strict validation, không tự rollover | Input |
| CAL-30 | Date picker alternate calendar | Selected date roundtrip đúng | Picker |
| CAL-31 | Arabic/Thai digits | Display digits đúng, numeric value giữ nguyên | Numbering |
| CAL-32 | 00:00, 12:00, 23:59 | Hour-cycle/AM-PM đúng | Formatting |

### 16.4. Nhóm C — time zone, DST, recurrence và background

| ID | Input/thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| TZ-33 | Instant format Berlin vs HCMC | Cùng instant, giờ display khác đúng | Zone |
| TZ-34 | Device travel, fixed business zone | Appointment vẫn giữ business wall time | Travel |
| TZ-35 | Berlin gap 2026-03-29 02:30 | Reject/shift theo policy, không silently guess | DST gap |
| TZ-36 | Berlin fold 2026-10-25 02:30 | First/second offset được phân biệt | DST fold |
| TZ-37 | Một phút trước/sau transition | Offset and display boundary đúng | DST |
| TZ-38 | Reminder 30 phút trước instant | Trigger theo resolved instant | Reminder |
| TZ-39 | Daily 09:00 recurrence qua DST | Wall time giữ policy, interval có thể 23/25h | Recurrence |
| TZ-40 | Every 24 hours recurrence | Duration semantics giữ 24h | Duration |
| TZ-41 | Weekly Monday, locale Sunday start | Recurrence không đổi weekday | Recurrence |
| TZ-42 | Monthly day 31 | Skip/clamp/last-day theo rule | Recurrence |
| TZ-43 | Yearly Feb 29 | 28/2, 1/3 hoặc skip theo rule | Recurrence |
| TZ-44 | OS timezone change while background | Resume refresh, no stale formatter | Lifecycle |
| TZ-45 | Tzdb updated for future event | Re-resolve according to authority/policy | Tzdb |
| TZ-46 | Reminder scheduled before locale switch | Không duplicate notification | Background |
| TZ-47 | App killed at DST boundary | Persisted rule/ID survives restart | Lifecycle |
| TZ-48 | Notification permission denied | UI state truthful, no fake delivery | Permission |

### 16.5. Nhóm D — data integrity, determinism, accessibility và release

| ID | Input/thao tác | Kết quả mong đợi | Phạm vi |
| --- | --- | --- | --- |
| SYS-49 | Clock fixed before deadline | Deterministic overdue=false | Clock |
| SYS-50 | Clock fixed after deadline | Deterministic overdue=true | Clock |
| SYS-51 | Test parallel with different locale | Không mutate shared process state | Isolation |
| SYS-52 | Change calendar display | 32 records/IDs remain identical | Data |
| SYS-53 | Locale/timezone change offline | 6 originals remain before ACK | Offline |
| SYS-54 | Process death/relaunch | 32 records, recurrence and preferences restored | Storage |
| SYS-55 | Reformat same instant/config | Same output within same runtime version | Determinism |
| SYS-56 | Timezone display change | Canonical instant unchanged | Invariant |
| SYS-57 | User TECH-S requests TECH-N record | Backend DENY, independent of locale | Authz |
| SYS-58 | Widget/extension uses old timezone cache | Refresh/resolve current policy | Extension |
| SYS-59 | VoiceOver/TalkBack reads date/era | Correct language/calendar semantics | A11y |
| SYS-60 | Large text and RTL calendar grid | No clipped dates/actions/focus errors | UI |
| SYS-61 | Collation/search after locale change | Search policy correct; IDs stable | Search |
| SYS-62 | Backend API returns date-only | No midnight UTC conversion | API |
| SYS-63 | App update with new locale/calendar data | Preferences/data migrate without shifts | Upgrade |
| SYS-64 | Signed final build and full acceptance | Evidence complete before GO | Release |

### 16.6. Trạng thái test không được nhập nhằng

| Status | Ý nghĩa | Qua gate bắt buộc? |
| --- | --- | --- |
| **PASS** | Đã chạy đúng build/OS/config, actual khớp expected và có evidence | Có trong scope |
| **FAIL** | Ngày/giờ/locale/data/a11y sai | Không |
| **BLOCKED** | Thiếu thiết bị, quyền, calendar data hoặc reviewer | Không |
| **NOT_RUN** | Chưa chạy | Không |
| **N/A** | Feature không áp dụng, có lý do được owner duyệt | Không tự thành PASS |
| **ACCEPTED_RISK** | Exception noncritical có owner/expiry | Không thay P0/data/legal gates |

### 16.7. Test deterministic calendar/date logic

Ví dụ Kotlin cho invariant date-only:

~~~kotlin
import java.time.LocalDate

fun roundTripDateOnly(date: LocalDate): LocalDate {
    val wireValue = date.toString()
    return LocalDate.parse(wireValue)
}
~~~

Unit test này kiểm tra date-only wire roundtrip. Integration test riêng phải xác minh cùng `LocalDate` được render đúng trên các timezone khác nhau và serializer không lén chuyển thành midnight UTC.

### 16.8. Test fixed clock cho deadline

~~~kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneOffset
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class DeadlineTests {
    @Test fun comparesAgainstInjectedClock() {
        val deadline = Instant.parse("2026-07-15T07:00:00Z")
        val before = Clock.fixed(
            Instant.parse("2026-07-15T06:59:59Z"), ZoneOffset.UTC
        )
        val after = Clock.fixed(
            Instant.parse("2026-07-15T07:00:01Z"), ZoneOffset.UTC
        )
        assertFalse(DeadlineService(before).isOverdue(deadline))
        assertTrue(DeadlineService(after).isOverdue(deadline))
    }
}
~~~

Đoạn này dùng class `DeadlineService` ở phần kiến trúc test; kiểm compile trong project thực. Không gọi đồng hồ hệ thống nên không flaky theo giờ CI.

### 16.9. Test instant và display zone trên iOS

~~~swift
import Foundation
import XCTest

final class ZoneDisplayTests: XCTestCase {
    func testSameInstantInTwoZones() {
        let instant = Date(
            timeIntervalSince1970: 1_784_098_800
        )
        let berlin = TimeZone(identifier: "Europe/Berlin")!
        let hcm = TimeZone(identifier: "Asia/Ho_Chi_Minh")!
        XCTAssertNotEqual(berlin.secondsFromGMT(for: instant),
                          hcm.secondsFromGMT(for: instant))
        XCTAssertEqual(instant.timeIntervalSince1970,
                       1_784_098_800, accuracy: 0.001)
    }
}
~~~

Đây là test minh họa về cùng instant nhưng offset khác; epoch literal cần được xác minh khi đưa vào project và test timezone rules. Production test nên inject fixed `Date`/zones, assert formatted values và canonical event IDs; không chỉ assert offset khác.

### 16.10. Vì sao snapshot không đủ?

Screenshot cho thấy ngày/giờ trông hợp lý, nhưng không chứng minh:

- Appointment lưu đúng instant/zone.
- Date-only không bị chuyển sang ngày trước.
- Recurrence đi qua DST đúng policy.
- Notification được schedule đúng/deduped.
- Calendar era/leap month đúng.
- Background update không mất dữ liệu.
- TECH-S không xem data TECH-N.

Kết hợp **unit/property + platform integration + lifecycle/background + native visual/a11y + backend contract**.

## 17. Hai mươi bốn phản mẫu khi kiểm thử language, locale và calendar

### 17.1. Coi language tag là time zone

**Sai:** `en-GB` thì event ở London. **Đúng:** zone là `Europe/London` nếu business/location xác định; language chỉ chọn nội dung.

### 17.2. Coi region tag là calendar

**Sai:** `th-TH` luôn phải hiển thị Buddhist calendar. **Đúng:** kiểm calendar preference/extension thực, cho phép user chọn Gregorian nếu sản phẩm hỗ trợ.

### 17.3. Dùng một biến `currentLocale` cho mọi việc

**Sai:** ngôn ngữ, formatting, calendar, timezone, currency, legal country đều lấy một biến. **Đúng:** cấu hình riêng từng dimension, nguồn có thẩm quyền riêng.

### 17.4. Lưu all-day date bằng midnight UTC

**Sai:** `2026-03-29T00:00Z` đổi sang timezone âm thành ngày 28. **Đúng:** lưu LocalDate/date-only hoặc calendar date contract.

### 17.5. Lưu giờ hẹn local mà không có zone

**Sai:** `2026-03-29T02:30` không xác định instant và có thể không tồn tại. **Đúng:** LocalDateTime + ZoneId + gap/fold policy.

### 17.6. Chỉ lưu offset `+01:00`

**Sai:** Berlin tương lai luôn +01:00. **Đúng:** lưu IANA Zone ID và dùng tzdb rules.

### 17.7. Giả DST luôn đổi một giờ vào tháng 3/10

**Sai:** hardcode tháng và cộng trừ 3600 giây. **Đúng:** query zone rules theo ngày và runtime data.

### 17.8. Chấp nhận giờ trong DST gap im lặng

**Sai:** 02:30 tự nhảy thành 03:30 mà user không biết. **Đúng:** reject/shift/ask theo business policy, audit resolution.

### 17.9. Bỏ qua fold và chọn occurrence mặc định

**Sai:** 02:30 lặp hai lần nhưng app không phân biệt. **Đúng:** chọn first/last/explicit offset và test hai instants.

### 17.10. Cộng 86.400 giây để sang ngày kế tiếp

**Sai:** day boundary qua DST có thể 23/25 giờ. **Đúng:** calendar day arithmetic khi ý nghĩa là ngày kế tiếp.

### 17.11. Cộng 30 ngày để sang tháng sau

**Sai:** month-end/short month/lunar calendar sai. **Đúng:** calendar arithmetic và policy cho day 31.

### 17.12. Dùng `year % 4 == 0` làm mọi leap-year rule

**Sai:** Gregorian century rule sai và alternate calendars khác. **Đúng:** calendar API/chronology đúng.

### 17.13. Hardcode Buddhist year = Gregorian +543

**Sai:** bỏ qua calendar/era/runtime preferences. **Đúng:** formatter/calendar implementation, test roundtrip.

### 17.14. Coi mọi Islamic calendar giống Umm al-Qura

**Sai:** data source/authority khác nhau cho ngày/tháng. **Đúng:** xác định calendar identifier/data version và business authority.

### 17.15. Dùng `Calendar.current` rải khắp app

**Sai:** view, API, scheduler có settings khác nhau/stale. **Đúng:** inject configuration provider, refresh theo lifecycle.

### 17.16. Dùng localized date string làm API/database value

**Sai:** `04/05/2026` ambiguous. **Đúng:** Instant/LocalDate/components typed và schema rõ.

### 17.17. Parse input bằng pattern dd/MM/yyyy cho toàn thế giới

**Sai:** user en-US nhập nhầm tháng/ngày. **Đúng:** locale-aware picker/parser, strict validation, canonical storage.

### 17.18. Chỉ test giữa ngày, bỏ midnight/week-year

**Sai:** bug xảy ra đúng 00:00, 31/12, ISO week 1/53. **Đúng:** boundary tests fixed clock.

### 17.19. Dùng locale week start để đổi recurrence

**Sai:** UI chuyển Sunday/Monday làm recurring weekday đổi. **Đúng:** recurrence stores semantic weekday/calendar rule, display order riêng.

### 17.20. Coi “mỗi ngày 09:00” là mỗi 24 giờ

**Sai:** sau DST giờ wall-clock bị lệch. **Đúng:** phân biệt wall-clock recurrence và fixed-duration interval.

### 17.21. Cache formatter không có config key

**Sai:** sau locale/timezone/hour-cycle change app dùng format cũ. **Đúng:** cache keyed theo locale/calendar/zone/clock-cycle/runtime và invalidate.

### 17.22. Dùng `Date.now` trực tiếp trong domain logic/test

**Sai:** test phụ thuộc thời điểm/CI timezone. **Đúng:** inject Clock/DateProvider và fixed fixtures.

### 17.23. Reschedule notification mỗi lần View render

**Sai:** Compose recomposition/SwiftUI body sinh duplicate reminders. **Đúng:** side effects ở lifecycle/domain scheduler, stable IDs và idempotency.

### 17.24. Đổi calendar/timezone thì migrate/xóa business records

**Sai:** chỉ là presentation preference nhưng làm lệch due date hoặc mất original. **Đúng:** đổi display config, giữ canonical values/records/owner và test invariants.

## 18. Case study FieldClock 4.2.0: đổi calendar và time zone trong lịch khảo sát

### 18.1. Mục tiêu nghiệm thu

FieldClock cần phát hành Android 4.2.0 (`versionCode 420000`) và iOS 4.2.0 (`CFBundleVersion 320`) với sáu locale configurations, hỗ trợ calendar/date/time display và nhắc việc khi kỹ thuật viên di chuyển. Sản phẩm cần bảo đảm:

- Lịch hẹn cố định theo business zone của công trình.
- Due date all-day không dịch ngày khi đổi timezone.
- Calendar display có thể đổi Buddhist/Japanese/Islamic theo hỗ trợ.
- DST gap/fold được xử lý theo policy.
- Background reminders không duplicate.
- Locale/calendar/timezone changes không xóa dữ liệu offline.

Tất cả dữ liệu ở case là **synthetic**; không có signed artifact, thiết bị, Store hay hệ thống production nào được truy vấn.

### 18.2. Release manifest

~~~yaml
case_id: "fieldclock-locale-calendar-2026r1"
android:
  application_id: "com.example.fieldclock"
  version_name: "4.2.0"
  version_code: 420000
ios:
  bundle_id: "com.example.fieldclock"
  marketing_version: "4.2.0"
  build_number: "320"
locale_configs: 6
locales:
  - vi-VN-u-ca-gregory-hc-h23-nu-latn
  - en-US-u-ca-gregory-hc-h12-nu-latn
  - en-GB-u-ca-gregory-hc-h23-nu-latn
  - th-TH-u-ca-buddhist-nu-thai
  - ja-JP-u-ca-japanese
  - ar-SA-u-ca-islamic-umalqura-nu-arab
ui_message_keys: 96
calendar_time_fixtures: 48
scheduled_inspections: 36
recurrence_rules: 4
all_day_deadlines: 9
critical_keys: 18
missing_or_invalid_cells: 4
critical_invalid_cells: 1
catalog_version: "fieldclock-locale-42"
release_state: "SYNTHETIC_NOT_APPROVED"
~~~

### 18.3. Bảng coverage strings giả lập

| Locale config | Required keys | Missing/invalid | Approved | Critical invalid |
| --- | ---: | ---: | ---: | ---: |
| vi-VN Gregorian | 96 | 0 | 96 | 0 |
| en-US Gregorian 12h | 96 | 0 | 96 | 0 |
| en-GB Gregorian 24h | 96 | 0 | 96 | 0 |
| th-TH Buddhist/Thai digits | 96 | 1 | 95 | 0 |
| ja-JP Japanese era | 96 | 0 | 96 | 0 |
| ar-SA Umm al-Qura/Arabic digits | 96 | **3** | **93** | **1** |
| **Tổng** | **576** | **4** | **572** | **1** |

### 18.4. Tính coverage và release decision

\[
\mathrm{RequiredCells}=96\times6=576,\quad
\mathrm{ApprovedCells}=576-4=572.
\]

\[
\mathrm{OverallCoverage}=\frac{572}{576}\times100\%
\approx99.31\%.
\]

Critical keys:

\[
\mathrm{CriticalExpected}=18\times6=108,\quad
\mathrm{CriticalApproved}=107.
\]

\[
\mathrm{CriticalCoverage}=\frac{107}{108}\times100\%
\approx99.07\%.
\]

**Quy tắc:** critical phải **108/108 approved**. Một key `all_day_deadline_and_timezone_warning` ar-SA thiếu/invalid làm **NO GO** dù overall 99,31%. Ba missing khác (1 th-TH, 2 ar-SA) cần owner/fallback reviewed và deadline; không tự tính approved.

### 18.5. Lỗi DST gap

Fixture `2026-03-29 02:30 Europe/Berlin` được user chọn làm giờ đến công trình. Business policy yêu cầu **reject giờ không tồn tại và đề nghị giờ hợp lệ**. Candidate app lại tự shift thành 03:30, không thông báo.

Đây là **FAIL** vì appointment đã thay đổi ý nghĩa. Cần:

1. Kiểm ZoneRules/Calendar matching behavior.
2. Không dùng default resolver mà chưa policy.
3. Show validation error localized và accessible.
4. Yêu cầu user chọn giờ hợp lệ.
5. Lưu input/rejected reason theo audit policy.
6. Test lại cả Android/iOS và backend contract.

### 18.6. Lỗi all-day date

Một deadline `2026-03-29` được serialize thành `2026-03-29T00:00:00Z`. Khi thiết bị chuyển sang timezone âm, màn hình có thể hiển thị ngày 28. Đây là lỗi **type mismatch**: due date là LocalDate, không là Instant. Fix:

- API date-only field, ví dụ `"due_date":"2026-03-29"`.
- Storage local giữ date-only canonical.
- Renderer dùng calendar/timezone display policy.
- Roundtrip test trên nhiều timezone.
- Không tự trừ một ngày bằng offset hack.

### 18.7. Lỗi fold và reminder

Ở `2026-10-25 02:30 Europe/Berlin`, candidate app tạo một reminder cho lần đầu nhưng event lại được resolve theo lần hai. Reminder lệch một giờ. Cần lưu/resolve same **occurrence instant** hoặc policy first/last rõ ràng; reminder “30 phút trước” tính từ instant đó. Test cả hai instants:

~~~text
first 02:30 +02:00 = 2026-10-25T00:30:00Z
second 02:30 +01:00 = 2026-10-25T01:30:00Z
~~~

### 18.8. Calendar change không được đổi canonical date

User mở deadline Gregorian `2026-07-16`, chuyển app calendar sang Buddhist và thấy năm 2569 theo runtime calendar. Sau khi quay lại Gregorian, ngày phải là 2026-07-16. Japanese era/Islamic display cần đúng runtime/data version và user setting; **không** sửa canonical record thành một chuỗi “2569/…” không có calendar ID.

### 18.9. User đi khỏi Berlin

Event:

~~~text
local appointment: 2026-07-15 09:00 Europe/Berlin
resolved instant: 2026-07-15T07:00:00Z
device zone after travel: Asia/Ho_Chi_Minh
device-local display: 14:00 ICT
business-zone display: 09:00 CEST
~~~

FieldClock policy trong case là **fixed business zone**, nên giờ chính hiển thị 09:00 Berlin và có thể kèm local device hint 14:00. Không đổi appointment thành 14:00 Berlin hoặc reschedule chỉ vì device timezone đổi.

### 18.10. Dữ liệu offline và ownership

Trước đổi locale/calendar/timezone:

~~~text
local records = 32
original pending photos = 6
record = FC-042 revision 3
owner = TECH-N / REGION-NORTH
operation = OP-FC-042-1
status = PENDING_UPLOAD
server ACK = NONE
~~~

Sau app language/calendar/timezone changes, Activity/Scene recreation và process relaunch:

- 32/32 records còn.
- 6/6 originals còn tới canonical ACK.
- Record revision, owner, operation ID không đổi.
- No duplicate upload/reminder.
- TECH-S/REGION-SOUTH không đọc record TECH-N.
- Calendar/date display thay đổi đúng nhưng domain values không bị rewrite.

### 18.11. Kế hoạch kiểm thử release

1. Validate 6 BCP 47 tags/extensions và actual effective preferences.
2. Chạy date/locale/calendar formatting tests Android/iOS.
3. Chạy gap/fold vectors 2026 với tzdb versions ghi rõ.
4. Test Buddhist/Japanese/Islamic calendar fixtures.
5. Test week rules, 12/24-hour, numbering system.
6. Test all-day LocalDate API roundtrip.
7. Test recurring reminders across DST/background/restart.
8. Native visual/a11y QA, large fonts và RTL.
9. Data invariants 32/32, 6/6, owner/op ID và tenant negative.
10. Review 108 critical cells, signed build and release owner evidence.

### 18.12. Decision

**Synthetic decision: NO GO** vì:

- 107/108 critical cells, thiếu cảnh báo all-day/timezone ar-SA.
- DST gap bị tự shift 02:30→03:30 trái business policy.
- All-day LocalDate bị encode thành UTC midnight.
- Fold reminder có thể lệch một giờ.

Sau khi sửa các lỗi trên, phải chạy lại platform integration và data tests. Nếu chỉ sửa translation coverage mà không sửa DST/all-day/reminder logic, vẫn **NO GO**. Nếu mất 1/6 original trước ACK, đây là **P0 data integrity** và độc lập với i18n coverage.

### 18.13. Evidence phải gắn với đúng artifact

~~~text
case_id, app build and signing/artifact hash
OS/device/API deployment target
locale tag and effective calendar/hour-cycle/numbering
time zone ID and tzdb/runtime version
clock fixture and gap/fold resolution policy
message/catalog revision and critical approval
actual all-day/instant/recurrence values before/after
record/photo counts and canonical ACK evidence
tenant negative test result
PASS/FAIL/BLOCKED and reviewer/time
~~~

Không dùng các con số synthetic trong case làm báo cáo đã chạy thiết bị hoặc chứng cứ Store review.

## 19. Mười sáu điều kiện nghiệm thu lịch và locale

| ID | Điều kiện | Evidence/owner |
| --- | --- | --- |
| CALG-01 | Language, formatting locale, calendar, timezone, hour-cycle và numbering tách riêng | Product/config contract |
| CALG-02 | BCP 47 tags/extensions parse, canonicalize và unsupported fallback đúng | Locale tests |
| CALG-03 | Android app-language/Configuration refresh không stale | Android lifecycle QA |
| CALG-04 | iOS Locale/Calendar/TimeZone/SwiftUI environment đúng target | iOS integration QA |
| CALG-05 | Instant/LocalDate/LocalTime/LocalDateTime/Zone types dùng đúng | API/storage schema |
| CALG-06 | All-day dates giữ nguyên qua timezone changes | Date-only roundtrip |
| CALG-07 | DST gap/fold resolution theo explicit policy | Boundary tests |
| CALG-08 | Recurrence wall-time/duration/month-end/leap behavior đúng | Scheduler tests |
| CALG-09 | Calendar era/leap year/leap month/week-year đúng | Calendar fixtures |
| CALG-10 | Week rules/12-24h/digits/date patterns đúng | Locale formatting QA |
| CALG-11 | Date picker/input strict parse, không ambiguous rollover | UI validation |
| CALG-12 | Injected clock/config cho deterministic tests | Unit/property test report |
| CALG-13 | Background reminders/widgets/extensions refresh/dedupe | Platform lifecycle QA |
| CALG-14 | 108/108 critical cells approved và copy lịch/timezone đúng | Linguistic/domain review |
| CALG-15 | 32/32 records, 6/6 originals và owner/op ID bền trước ACK | Offline/security QA |
| CALG-16 | Signed Android/iOS artifacts, evidence và GO/NO GO owner | Release dossier |

### 19.1. Decision table

| Tình huống | Kết luận |
| --- | --- |
| 572/576 approved, 107/108 critical | **NO GO** |
| 108/108 critical nhưng DST gap silently shifted | **NO GO** |
| All-day date bị lùi một ngày khi timezone change | **NO GO** |
| Reminder fold lệch một giờ | **NO GO** |
| 5/6 original còn trước ACK | **P0 NO GO** |
| All mandatory evidence PASS, noncritical fallback reviewed | Có thể GO/CONDITIONAL GO theo policy |
| Không có signed artifacts/device test | **BLOCKED**, không claim shipped |

### 19.2. Checklist khi review từng test result

- [ ] Expected date/time có type rõ.
- [ ] Locale tag và effective settings được ghi.
- [ ] Calendar identifier/data source được ghi.
- [ ] Time zone ID và instant/offset được ghi.
- [ ] DST policy/recurrence semantics được ghi.
- [ ] Before/after canonical values không đổi sai.
- [ ] Visual + accessibility evidence đúng locale.
- [ ] Data/owner/ACK invariants pass.
- [ ] App/build/catalog/runtime version khớp.
- [ ] Reviewer và status chính xác, không invent PASS.

## 20. Bài tập độc lập: CampusPass Mobile và lịch học qua nhiều múi giờ

### 20.1. Mục tiêu

**CampusPass Mobile** cho sinh viên xem lịch thi, đăng ký lịch tư vấn, nhận thông báo hạn nộp và lưu tài liệu offline. Người dùng có thể dùng English, French, Thai hoặc Arabic; calendar preference có thể khác language; một sinh viên đi từ New York đến Kathmandu nhưng lịch thi vẫn theo timezone của campus.

Đây là **case độc lập** với FieldClock: IDs, số liệu, locale set, zone, records và reminders khác; không cộng dồn hoặc tái sử dụng `FC-042`/`OP-FC-042-1`.

### 20.2. Manifest synthetic

| Trường | Giá trị | Mục đích |
| --- | --- | --- |
| Case ID | `campuspass-calendar-2026r2` | Fixture giả |
| Android ID | `edu.example.campuspass` | Minh họa |
| iOS Bundle ID | `edu.example.campuspass` | Minh họa |
| Android candidate | `2.8.0 (280000)` | Build giả |
| iOS candidate | `2.8.0 (180)` | Build giả |
| Locale configs | **5** | Danh sách bên dưới |
| Localized keys | **72** | Text/labels |
| Critical keys | **10** | Deadline/consent/destructive |
| Expected locale-key cells | **360** | 72 × 5 |
| Missing/invalid cells | **2** | 1 noncritical, 1 critical |
| Critical invalid | **1** | `exam_deadline_timezone_warning` ar-SA |
| Events | **24** | Lịch thi/tư vấn |
| Recurrence rules | **3** | Weekly office hours |
| All-day dates | **8** | Ngày thi/deadline |
| Local records | **17** | Offline cache |
| Original pending attachments | **4** | Giữ đến server ACK |
| Record | `CAMP-EXAM-026`, revision 4 | Synthetic |
| Operation ID | `OP-CAMP-026-1` | Idempotent |
| Owner | `STUDENT-A / CAMPUS-EAST` | Data scope |
| Other account | `STUDENT-B / CAMPUS-WEST` | Negative authz |

Locale configs:

- `en-US-u-ca-gregory-hc-h12`
- `en-CA-u-ca-gregory-hc-h23`
- `fr-FR-u-ca-gregory`
- `th-TH-u-ca-buddhist-nu-thai`
- `ar-SA-u-ca-islamic-umalqura-nu-arab`

Đây là preference fixtures, không bảo đảm mọi device support extensions giống nhau. 

### 20.3. Nhiệm vụ A — tách cấu hình

1. Thiết kế storage cho **ngày thi all-day** bằng date-only type.
2. Thiết kế một lịch tư vấn 08:30 campus local time, recurrence weekly theo campus zone.
3. Xác định calendar preference riêng với language cho `th-TH` và `ar-SA`.
4. Phân biệt campus timezone `America/New_York` với device timezone `Asia/Kathmandu`.
5. Định nghĩa week start/first week rule cho lịch học và backend reports.
6. Giải thích hour-cycle/numbering system extension được runtime chấp nhận thế nào.
7. Nêu dữ liệu nào là Instant, LocalDate, LocalTime, LocalDateTime + ZoneId.
8. Chỉ ra dữ liệu nào không được đổi khi user đổi language/calendar.

### 20.4. Nhiệm vụ B — DST và recurrence

Fixture:

~~~text
weekly office hours: Wednesday 08:30 America/New_York
gap test: 2026-03-08 02:30 America/New_York
fold test: 2026-11-01 01:30 America/New_York
device after travel: Asia/Kathmandu
all-day exam: 2026-11-01
~~~

Trả lời:

1. 02:30 ngày gap được reject, shift hay ask user? Chọn policy và lý do.
2. Hai lần 01:30 ngày fold tạo instant nào? Lưu occurrence identity thế nào?
3. Reminder “30 phút trước” gắn với instant hay local wall time?
4. Khi device sang Kathmandu, lịch office hours giữ 08:30 campus hay chuyển theo device? Giải thích.
5. Due date 2026-11-01 có bị đổi thành 2026-10-31 không? Vì sao?
6. Nếu tzdb update khi event còn ở tương lai, authority nào re-resolve và ai được notify?
7. Test app killed/background khi DST transition và reconnect.
8. Kiểm duplicate notifications bằng stable reminder IDs.

### 20.5. Nhiệm vụ C — coverage và release

Tính:

- Required = 72 × 5.
- Approved = expected −2.
- Overall approved coverage.
- Critical expected = 10 × 5.
- Critical approved = expected −1.
- Critical coverage.
- Release decision khi ar-SA deadline warning missing.
- Nếu fix critical, noncritical fallback đã review thì có thể conditional go không?

### 20.6. Nhiệm vụ D — offline data

Trước locale/calendar/timezone change:

~~~text
records=17
pending_original_attachments=4
record=CAMP-EXAM-026 rev4
owner=STUDENT-A/CAMPUS-EAST
operation=OP-CAMP-026-1
status=PENDING_UPLOAD
server_ACK=NONE
~~~

Sau thay đổi:

- 17/17 records giữ nguyên.
- 4/4 attachments giữ nguyên.
- Due date và campus timezone không đổi.
- Operation ID và owner không đổi.
- STUDENT-B không đọc được record A.
- UI date/weekday/clock format thay theo policy.
- Khi reconnect, retry idempotent; chỉ cleanup sau canonical ACK.

### 20.7. Nhiệm vụ E — platform/API

- Android app-language config, `java.time`, `WeekFields`, date picker.
- iOS `Locale`/`Calendar`/`TimeZone`, SwiftUI environment, Date.FormatStyle.
- Strict input parsing và calendar selection.
- API date-only vs instant vs local wall time + zone.
- Push/local notifications và OS permission.
- Clock injection/property tests.
- Signed archive/resource evidence.
- Native/accessibility QA cho Arabic/Thai.

### 20.8. Đáp án coverage

\[
\mathrm{Required}=72\times5=360,\quad
\mathrm{Approved}=360-2=358.
\]

\[
\mathrm{OverallCoverage}=\frac{358}{360}\times100\%
\approx99.44\%.
\]

\[
\mathrm{CriticalExpected}=10\times5=50,\quad
\mathrm{CriticalApproved}=49.
\]

\[
\mathrm{CriticalCoverage}=\frac{49}{50}\times100\%=98.00\%.
\]

**Đáp án:** **NO GO** vì `exam_deadline_timezone_warning` ar-SA missing/invalid và 49/50 critical. Nếu sửa warning, native/domain reviewer approve, date-only/DST/zone/authz/offline tests PASS, một noncritical missing có reviewed fallback/owner/deadline có thể được xét **CONDITIONAL GO** theo policy.

### 20.9. Nếu mất một attachment

Nếu sau locale switch chỉ còn 3/4 attachments trước ACK:

\[
\mathrm{Retention}=\frac34\times100\%=75.00\%.
\]

**P0 NO GO**, bất kể translation coverage. Cần xử lý như data integrity incident, giữ pending files và test lại app lifecycle/storage. Không yêu cầu sinh viên uninstall app để khắc phục calendar display.

### 20.10. Mười sáu câu hỏi tự kiểm

1. Ngày thi all-day nên lưu type nào?
2. Vì sao campus zone khác device zone?
3. Calendar Thai Buddhist có tự chứng minh user ở Thailand không?
4. Vì sao date-only không được lưu midnight UTC?
5. 08:30 mỗi Wednesday khác mỗi 604800 giây thế nào?
6. New York gap/fold cần test gì?
7. Week-year có thể khác Gregorian year ra sao?
8. Locale extension unsupported thì app phải làm gì?
9. Vì sao user đổi calendar không được đổi record ID?
10. Date picker localized có bảo đảm parser backend đúng không?
11. Tzdb update có thể ảnh hưởng event tương lai thế nào?
12. Vì sao cached formatter phải invalidated?
13. Tại sao 49/50 critical là NO GO?
14. Tại sao 3/4 attachments là P0?
15. Cần negative authorization test nào?
16. Bằng chứng nào đủ để nói CampusPass hỗ trợ lịch Thai/Islamic?

### 20.11. Sản phẩm cần nộp

Một bài giải gồm **locale/calendar/timezone policy**, data model/API schema, gap/fold/recurrence rules, week/date formatting test fixtures, Android/iOS implementation notes, ít nhất **20 test cases**, coverage 358/360 và 49/50, offline attachment invariants, GO/NO GO memo và issue plan. Phân biệt rõ **expected** với **observed**; không tạo screenshot hoặc approval giả.
## 21. Runbook xử lý lỗi khi đổi language, locale, calendar và time zone

### 21.1. Thông tin chung trước khi điều tra

~~~text
incident_id / severity / owner
app build / platform / OS / device profile
requested language / resolved language
formatting locale / calendar identifier / time zone
numbering system / hour cycle / week rules
clock fixture / event type / canonical input
tzdb / CLDR / runtime version when available
notification or recurrence IDs / policy revision
before-after records / all-day dates / originals / ACK state
expected and actual rendering / accessibility evidence
~~~

Không ghi location/person data dư thừa, calendar events riêng tư, ảnh gốc, access token hoặc thông tin sinh nhật vào log chỉ để debug format. Trước hết xác định **nguồn thời gian là Instant, LocalDate hay local wall time**.

### 21.2. Runbook A — lịch hẹn lệch một giờ sau DST

1. Lấy event canonical type, zone ID và resolved instant.
2. Kiểm ngày nằm trong gap/fold hay không.
3. Kiểm Android `ZoneRules` hoặc iOS Calendar matching policy.
4. Kiểm first/last occurrence và chosen offset.
5. Kiểm reminder có dùng cùng resolved instant không.
6. So tzdb version client/server.
7. Kiểm recurrence policy và notification scheduling.
8. Nếu đã ảnh hưởng lịch thi/công việc, giữ audit và notify user theo policy.

Không sửa bằng cách cộng/trừ 3600 giây cho toàn bộ zone.

### 21.3. Runbook B — ngày all-day lùi một ngày

- Kiểm API field có `Z`/time/offset dù domain là date-only không.
- Kiểm storage dùng LocalDate/date-only canonical hay Instant.
- Kiểm renderer có convert midnight UTC sang device zone không.
- Kiểm range start inclusive/end exclusive.
- Test trên timezone âm/dương và DST boundary.
- Sửa schema/serializer, không dùng offset hack.
- Verify date-only roundtrip trên Android/iOS.

### 21.4. Runbook C — Buddhist/Japanese/Islamic calendar hiển thị sai năm

1. Xác nhận requested locale/calendar extension và effective calendar.
2. Kiểm user calendar preference có override OS default không.
3. Kiểm calendar identifier và runtime/data version.
4. Kiểm Gregorian canonical date và calendar conversion riêng.
5. Test year/month/day, era, leap year/month và date picker.
6. Không hardcode +543 hoặc tự map year/era.
7. Nếu business yêu cầu authority cụ thể, xác minh data source.
8. Lưu fallback/unsupported behavior rõ ràng.

### 21.5. Runbook D — app đổi locale nhưng formatter cũ

- Xác định formatter cache key.
- Kiểm Android Context/Configuration hoặc iOS Calendar/Locale snapshot.
- Kiểm settings update trong background/resume.
- Kiểm widget/extension có cache riêng.
- Kiểm async callback của locale cũ về trễ.
- Recreate display state từ canonical data.
- Invalidate formatter/date-pattern cache đúng scope.
- Không xóa database/outbox để sửa cache.

### 21.6. Runbook E — week number khác giữa client và backend

1. Kiểm locale/week policy và calendar.
2. Kiểm first day of week.
3. Kiểm minimum days in first week.
4. Kiểm calendar year vs week-based year.
5. Kiểm backend report dùng ISO week hay locale week.
6. Đồng bộ contract hoặc label rõ “ISO week”.
7. Test 31/12, 01/01, week 52/53.
8. Không dùng client display week để tính quyền/deadline server.

### 21.7. Runbook F — date input bị parse thành ngày khác

- Kiểm locale/parser/calendar của text field.
- Kiểm input ambiguous dd/MM vs MM/dd.
- Kiểm strict/lenient parsing và rollover.
- Kiểm alternate calendar/year era.
- Dùng date picker/strict parser, confirm nếu correction.
- Lưu canonical date/type sau validation.
- Không parse localized display string từ DB/API.

### 21.8. Runbook G — 12/24-hour hoặc numbering system không theo user

1. Xác nhận effective `hc`/`nu` preference, không chỉ requested tag.
2. Kiểm OS override/locale resolver.
3. Kiểm hardcoded patterns `hh:mm a`/`HH:mm`.
4. Kiểm digits và parsing (Latin/Thai/Arabic).
5. Kiểm noon/midnight và screen-reader announcement.
6. Refresh formatter cache khi settings đổi.
7. Test device setting manual và per-app preference.

### 21.9. Runbook H — reminder duplicate sau locale/calendar change

- Kiểm scheduler được gọi trong render/recomposition hay lifecycle.
- Kiểm stable reminder ID và dedupe key.
- Kiểm reschedule/cancel versioning.
- Kiểm event instant vs recurrence wall time.
- Kiểm process restart/background callbacks.
- Kiểm notification permission và delivery status.
- Giữ idempotent scheduling; không tạo một reminder mới chỉ vì label đổi.

### 21.10. Runbook I — timezone device thay nhưng business event cũng bị thay

1. Xác định fixed business zone hay device-current display policy.
2. Kiểm event được lưu Instant hay LocalDateTime+ZoneId.
3. Kiểm code có ghi lại canonical time khi chỉ refresh UI không.
4. Kiểm backend timezone conversion và tzdb version.
5. Kiểm date picker có reparse formatted string rồi overwrite field không.
6. Khôi phục canonical event data từ nguồn đáng tin nếu có.
7. Thêm invariant test same event ID/instant/zone.

### 21.11. Runbook J — locale/calendar change làm mất draft hoặc original

Xử lý như data integrity issue:

1. Hold rollout nếu có nguy cơ xóa dữ liệu.
2. Kiểm Activity/Scene recreation và process death.
3. Kiểm DB/file storage transaction và cache namespaces.
4. Kiểm cleanup có chạy khi locale/timezone update không.
5. Kiểm record owner, revision, operation ID.
6. Kiểm canonical ACK trước khi delete originals.
7. Reproduce offline với 32 records/6 originals.
8. Kiểm retry/lost ACK và duplicate upload.
9. Không yêu cầu uninstall khi pending data chưa được bảo toàn.

### 21.12. Runbook K — reminder sai sau tzdb update

- Ghi timezone database/runtime versions client/server.
- Xác định event tương lai là Instant hay local wall-time recurrence.
- Xác định authority resolve future occurrences.
- So zone rules cũ/mới và affected event instances.
- Chỉ reschedule theo policy, giữ stable rule/instance IDs.
- Notify user khi local appointment thay đổi đáng kể.
- Test old offline device reconnect.
- Audit policy/data revision; không hardcode offset.

### 21.13. Runbook L — iOS và Android cho kết quả calendar khác nhau

1. Kiểm OS/deployment target và calendar identifiers.
2. Kiểm locale extensions có được platform nhận không.
3. Kiểm ICU/CLDR/tzdb versions nếu available.
4. So cùng canonical date/instant/zone fixtures.
5. Kiểm alternate calendar data source/variant.
6. Chọn backend authority nếu business cần thống nhất tuyệt đối.
7. Nếu presentation được phép khác, ghi policy và expected output theo platform.
8. Không giả cùng BCP 47 tag đảm bảo byte-for-byte output giống mọi OS.

### 21.14. Runbook M — date picker/notification extension hiển thị locale cũ

- Xác định target/bundle/extension resource source.
- Kiểm extension có nhận locale/calendar/timezone update không.
- Kiểm formatter cache lifetime.
- Kiểm app group/shared preferences version.
- Kiểm scheduled notification content đã được snapshot lúc tạo hay chưa.
- Rebuild/re-schedule có dedupe.
- Test đúng signed app + extension bundle, không chỉ main app preview.

### 21.15. Runbook N — calendar preference bị dùng làm legal country

1. Xác định code path dùng calendar/locale để quyết jurisdiction.
2. Loại bỏ suy luận từ tag, digits hoặc calendar.
3. Dùng trusted account/service configuration.
4. Revalidate pricing, consent, retention và legal terms.
5. Kiểm tenant/role authorization độc lập.
6. Review privacy nếu đã suy/ghi personal traits.
7. Xem xét security/compliance incident nếu quyền hoặc giá bị ảnh hưởng.

### 21.16. Runbook O — test flaky theo ngày/giờ chạy CI

- Tìm `Date.now`/`Instant.now`/`Calendar.current` global calls.
- Inject fixed clock, locale, calendar, timezone.
- Kiểm parallel tests mutate shared defaults.
- Pin device/simulator profile/runtime version.
- Tránh sleep chờ midnight/DST.
- Test boundary bằng fixtures trước/sau.
- Reset test state và timezone/locale environment sau test.

### 21.17. Phân loại severity

| Mức | Ví dụ | Quyết định |
| --- | --- | --- |
| **P0** | Sai giờ thi/appointment, mất all-day deadline, mất original, lộ tenant | NO GO/incident |
| **P1** | Calendar/year/era sai gây user miss deadline; reminder lệch giờ | Hold affected release |
| **P2** | Week start/format label không nhất quán nhưng canonical data đúng | Fix/conditional policy |
| **P3** | Spacing/date pattern cosmetic, no semantic impact | Track nonblocking |
| **BLOCKED** | Thiếu device/OS/calendar data/evidence | Không claim PASS |

Không giảm P0 thành cosmetic chỉ vì screenshot text nhìn hợp lý.

## 22. Checklist phát hành cho thay đổi locale, lịch và thời gian

### 22.1. Checklist cấu hình

- [ ] BCP 47 locale allowlist/canonicalization được định nghĩa.
- [ ] UI language và formatting locale được tách nếu product cần.
- [ ] Calendar identifier/preference được quản riêng.
- [ ] Time zone của event/business/device display có policy.
- [ ] Hour cycle/numbering system/measurement/week rules có test.
- [ ] Unsupported extensions/fallback được ghi nhận.
- [ ] Locale/calendar không được dùng suy nationality/religion/jurisdiction.
- [ ] Settings revision có source/priority và behavior khi đổi.

### 22.2. Checklist date/time data model

- [ ] Instant cho event đã xảy ra và canonical ACK.
- [ ] LocalDate/date-only cho all-day deadline.
- [ ] LocalTime cho giờ đồng hồ chưa gắn ngày.
- [ ] LocalDateTime luôn có ZoneId/resolution policy trước khi resolve.
- [ ] Zoned event giữ zone semantics khi business cần.
- [ ] Recurrence phân biệt wall-clock và duration.
- [ ] API phân biệt UTC instant, date-only và local time + zone.
- [ ] Không lưu localized display strings làm business fields.
- [ ] Calendar-specific date lưu identifier/components nếu semantics yêu cầu.
- [ ] Month-end/leap-year/leap-month policy có định nghĩa.
- [ ] All-day range inclusive/exclusive rõ.

### 22.3. Checklist Android

- [ ] Per-app language config hỗ trợ đúng Android API/AndroidX versions.
- [ ] Activity recreation dùng Resources/Context đúng config.
- [ ] Không giữ Activity Context hoặc cached formatter cũ.
- [ ] java.time/Calendar/ICU APIs phù hợp minSdk/desugaring.
- [ ] WeekFields/Calendar chronology đúng policy.
- [ ] Date picker và input strict validation.
- [ ] Timezone/locale/date changes refresh khi foreground.
- [ ] WorkManager/alarms/reminders có semantics và permission rõ.
- [ ] Notification/widget không stale/duplicate.
- [ ] Instrumented tests xác minh actual resource/calendar behavior.

### 22.4. Checklist iOS

- [ ] Locale/Calendar/TimeZone current vs autoupdating được chọn có chủ đích.
- [ ] SwiftUI environment values không thay business storage.
- [ ] UIKit/SwiftUI/scenes/extensions dùng đúng config.
- [ ] Calendar identifiers/availability theo deployment target.
- [ ] Date.FormatStyle/DateFormatter nhận explicit locale/calendar/zone khi cần.
- [ ] Calendar arithmetic cho ngày/tháng/năm.
- [ ] BackgroundTasks/UserNotifications behavior có policy.
- [ ] Date picker/calendar view roundtrip.
- [ ] VoiceOver/Dynamic Type/RTL calendar grid QA.
- [ ] Final archive/extension resources được test.

### 22.5. Checklist time zone, DST và recurrence

- [ ] Dùng IANA Zone IDs, không chỉ offset/abbreviation.
- [ ] Tzdb/runtime versions ghi trong test evidence khi cần.
- [ ] Gap reject/shift/ask policy rõ.
- [ ] Fold first/last/explicit offset policy rõ.
- [ ] Test một phút trước/đúng/sau transition.
- [ ] Reminder relative-to-instant vs wall-time rõ.
- [ ] Recurrence daily/weekly/monthly/yearly có semantics.
- [ ] Month 31/leap day/holiday exception được test.
- [ ] Travel/device timezone change không đổi business event ngoài policy.
- [ ] Tzdb update có re-resolve/notify/audit policy.

### 22.6. Checklist locale/calendar display

- [ ] Gregorian/Buddhist/Japanese/Islamic variants theo runtime/data.
- [ ] Era/year-of-era và leap month được test.
- [ ] First weekday/minimum days/week-year đúng.
- [ ] 12/24h, AM/PM, midnight/noon đúng.
- [ ] Numbering system hiển thị đúng và parsing giữ numeric.
- [ ] Date order/month names/relative date đúng.
- [ ] Search/collation/case behavior theo locale.
- [ ] Large fonts, text expansion, RTL/Bidi và screen reader.
- [ ] All-day dates không shift do timezone.
- [ ] UI copy/accessibility labels không bị cache stale.

### 22.7. Checklist data/security/offline

- [ ] FieldClock giữ **32/32 records và 6/6 originals** trước ACK.
- [ ] `OP-FC-042-1`, owner/revision không đổi do locale/calendar.
- [ ] Không duplicate reminders/uploads sau re-render/restart.
- [ ] TECH-S không truy cập data TECH-N.
- [ ] User A/B session switch không rò config/data.
- [ ] Locale/calendar không cấp quyền hoặc chọn legal jurisdiction.
- [ ] Không log sensitive calendar/location/event content dư thừa.
- [ ] Cache config tách khỏi business store/original files.
- [ ] Lost ACK và retry idempotent.
- [ ] Process death/offline/reconnect đã được kiểm.

### 22.8. Checklist release decision

- [ ] 6 locale configs × 96 keys = **576** expected cells.
- [ ] Critical 18 × 6 = **108**, cần **108/108 approved**.
- [ ] Missing 4 cells được phân loại và assigned owner.
- [ ] Critical ar-SA deadline/timezone warning được duyệt.
- [ ] 64 test IDs LOC-01..SYS-64 có status/evidence.
- [ ] 16 acceptance gates CALG-01..CALG-16 đạt.
- [ ] Android/iOS signed artifacts đúng build/catalog/runtime.
- [ ] DST gap/fold/all-day/recurrence actual tests pass.
- [ ] Backend old/new client compatibility pass.
- [ ] No P0 data/security/time correctness failures.
- [ ] Store/privacy/legal copy đúng nguồn và market.
- [ ] Release owner ký GO/CONDITIONAL GO/NO GO có evidence.

### 22.9. Mẫu một trang bàn giao

~~~text
PRODUCT / BUILD:
  Android applicationId/versionCode:
  iOS Bundle ID/CFBundleVersion:
  signed artifact hash / OS support:

EFFECTIVE CONFIG:
  requested/resolved language:
  formatting locale / calendar identifier:
  event zone / device display zone:
  hour cycle / numbering / week rules:
  timezone database / CLDR runtime versions:

DATE-TIME CONTRACT:
  Instant / LocalDate / LocalTime / ZonedDateTime fields:
  recurrence, gap/fold and month-end policies:
  all-day API format and inclusive/exclusive range:
  notification/background reschedule policy:

QUALITY / RELEASE:
  locale-key and critical coverage:
  LOC-01..SYS-64 results:
  CALG-01..CALG-16 evidence:
  32 records / 6 originals / ACK / owner checks:
  accessibility/security/native QA:
  GO / CONDITIONAL GO / NO GO / BLOCKED:
  release owner / timestamp / artifact evidence:
~~~

Không điền PASS hoặc signed hash giả. Khi chưa chạy thiết bị/CI, dùng `NOT_RUN`/`BLOCKED`.

## 23. Tài liệu chuẩn và tài liệu SDK để đối chiếu

### 23.1. BCP 47 và Unicode locale data

- [IETF RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646) — cấu trúc language/script/region/variant.
- [IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry) — registry subtags hợp lệ.
- [Unicode UTS #35 — Locale Data Markup Language](https://www.unicode.org/reports/tr35/) — calendar, date/time/number formats và Unicode extensions.
- [Unicode CLDR](https://cldr.unicode.org/) — locale data và các chart theo version.
- [Unicode TR35 Dates](https://www.unicode.org/reports/tr35/tr35-dates.html) — calendar/date patterns, week data.

### 23.2. Time zone, instant và recurrence

- [IANA Time Zone Database](https://www.iana.org/time-zones) — lịch sử/quy tắc time zones.
- [IANA tz database theory](https://data.iana.org/time-zones/tzdb/theory.html) — mô hình zone rules và giới hạn dữ liệu.
- [IETF RFC 3339](https://www.rfc-editor.org/rfc/rfc3339) — timestamps Internet.
- [IETF RFC 5545 — iCalendar](https://www.rfc-editor.org/rfc/rfc5545) — date-time, timezone và recurrence rules.
- [Unicode UAX #35 / CLDR](https://unicode.org/reports/tr35/) — locale date/calendar data; cần phân biệt với IANA tzdb.

### 23.3. Android

- [Android Developers — App languages](https://developer.android.com/guide/topics/resources/app-languages) — per-app language settings và config.
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization) — locale resources.
- [Android Developers — Providing resources](https://developer.android.com/guide/topics/resources/providing-resources) — resource qualifiers/resolution.
- [Android Developers — java.time ZoneId](https://developer.android.com/reference/java/time/ZoneId) — zone identifiers.
- [Android Developers — ZoneRules](https://developer.android.com/reference/java/time/zone/ZoneRules) — valid offsets/transitions.
- [Android Developers — WeekFields](https://developer.android.com/reference/java/time/temporal/WeekFields) — week rules.
- [Android Developers — ICU Calendar](https://developer.android.com/reference/android/icu/util/Calendar) — Android ICU calendar API.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — background work scheduling.
- [Android Developers — Exact alarms](https://developer.android.com/develop/background-work/services/alarms) — alarms/permissions/constraints.

### 23.4. Apple

- [Apple Developer — Foundation Calendar](https://developer.apple.com/documentation/foundation/calendar) — calendar components/arithmetic.
- [Apple Developer — Foundation Locale](https://developer.apple.com/documentation/foundation/locale) — locale identifiers/preferences.
- [Apple Developer — Foundation TimeZone](https://developer.apple.com/documentation/foundation/timezone) — time zone APIs.
- [Apple Developer — Date.FormatStyle](https://developer.apple.com/documentation/foundation/date/formatstyle) — localized date/time formatting.
- [Apple Developer — DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter) — formatter compatibility.
- [Apple Developer — Calendar.nextDate](https://developer.apple.com/documentation/foundation/calendar/nextdate(after:matching:matchingpolicy:repeatedtimepolicy:direction:)) — matching policies around missing/repeated times.
- [Apple Developer — UserNotifications](https://developer.apple.com/documentation/usernotifications) — local/remote notifications.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — background task scheduling.
- [Apple Developer — Internationalization and localization](https://developer.apple.com/localization/) — localization workflow.

### 23.5. Điều phải xác minh theo phiên bản

| Thành phần | Vì sao cần kiểm |
| --- | --- |
| Android per-app language | OS API, AppCompat/AGP version, manifest/locale config |
| Android java.time/ICU | minSdk/desugaring và runtime data |
| Android alarms/WorkManager | exact-alarm permission, battery/background restrictions |
| iOS Calendar identifiers | deployment target, supported calendar data |
| SwiftUI environment | SDK/SwiftUI version, UIKit/extension boundaries |
| Date.FormatStyle | Swift/Foundation availability và output |
| Calendar DST matching | gap/fold matching/repeated-time policy |
| tzdb | luật địa phương và version trên client/server |
| CLDR | week/date/number/era data theo runtime |
| Background notifications | OS permission/delivery constraints |

Các link trên là **điểm bắt đầu tài liệu chính thức**, không có nghĩa nội dung đã được kiểm trực tuyến ở thời điểm biên soạn hoặc API có mặt ở mọi target. Khi áp dụng, đọc docs đúng SDK/OS version, compile với deployment target và test actual device/runtime. Không dùng một chart CLDR mới nhất để khẳng định device cũ có cùng kết quả.

## 24. Tổng hợp và kết luận

### 24.1. Luồng kiểm thử nên đi theo

~~~mermaid
flowchart TD
    A["User/system settings"] --> B["Resolve supported language and preferences"]
    B --> C["Resolve formatting locale, calendar and zone separately"]
    C --> D["Read canonical typed business data"]
    D --> E["Apply calendar/timezone rules and explicit DST policy"]
    E --> F["Format UI, date picker, notification and accessibility"]
    F --> G["Lifecycle/background/offline tests"]
    G --> H{"Time, data, privacy and release gates PASS?"}
    H -->|No| I["HOLD / NO GO / incident"]
    H -->|Yes| J["Controlled release with evidence"]
~~~

Không lấy text đã localize ở bước F làm nguồn ngược để thay business data ở bước D. Render là lớp presentation; instant, date-only, recurrence, owner và ACK cần nguồn canonical.

### 24.2. Bảng phân biệt nhanh

| Câu hỏi | Dimension/type |
| --- | --- |
| App hiển thị tiếng Việt hay Arabic? | UI language |
| Số 1.234,56 hay 1,234.56? | Formatting locale/numbering |
| Năm 2569 hay 2026? | Calendar system/era |
| 09:00 ở Berlin hay 14:00 ở HCMC? | Time zone/display policy |
| Tuần bắt đầu Sunday hay Monday? | Week rules |
| Sự kiện đã xảy ra lúc nào? | Instant |
| Hạn nộp trong ngày nào? | LocalDate |
| Mỗi thứ Tư lúc 09:00 ở campus? | Recurrence + LocalTime + ZoneId |
| 02:30 bị thiếu/lặp xử lý ra sao? | DST gap/fold policy |

### 24.3. Những điều phải nhớ

1. **Locale không phải time zone và không phải calendar.** Language/region/script, calendar, numbering/hour-cycle, week rules và timezone có thể được lựa chọn độc lập.
2. **Instant khác LocalDate và local wall time.** All-day date không phải midnight UTC; appointment local cần zone và gap/fold policy.
3. **Một ngày lịch không luôn dài 24 giờ.** DST có thể tạo ngày 23/25 giờ; recurrence theo 09:00 local khác lặp mỗi 86.400 giây.
4. **Calendar arithmetic khác cộng số ngày.** Leap year, month end, era, leap month và week-year cần calendar API/data đúng.
5. **Settings change là lifecycle event.** Activity/Scene/widget/background task phải refresh formatter nhưng không reset records, uploads hoặc reminders.
6. **Test phải deterministic.** Inject clock/locale/calendar/zone; pin runtime data versions và kiểm boundary.
7. **Screenshot không đủ.** Cần canonical value assertions, native integration, a11y, notification/background, offline/security tests.
8. **P0 data/time errors không thể được bù bằng coverage.** Một deadline sai, lịch hẹn lệch một giờ, hoặc mất original trước ACK là NO GO.

### 24.4. Kết luận

Kiểm thử thay đổi ngôn ngữ, locale và lịch trong ứng dụng di động đòi hỏi **tách các preference hiển thị khỏi semantics thời gian và dữ liệu**. Android và iOS có cơ chế app language, Foundation/Java calendar APIs và lifecycle khác nhau; cả hai đều dựa vào dữ liệu locale/timezone có thể thay đổi theo OS/runtime. Một instant lịch sử phải giữ nguyên; all-day deadline cần là date-only; một lịch hẹn local phải có time zone và policy cho DST gap/fold; recurrence phải phân biệt wall-clock với duration. Calendar Buddhist/Japanese/Islamic, week-year, 12/24-hour, digits và date parsing phải được test trên cấu hình thực tế, không hardcode theo language hoặc region. Khi user đổi settings, app chỉ cập nhật cách trình bày và các reminder cần thiết theo policy, đồng thời bảo toàn **32 records, 6 original photos, operation IDs, owner và canonical ACK state**. **Một ứng dụng chỉ đủ điều kiện phát hành khi ngày giờ, lịch, thông báo, dữ liệu offline và quyền truy cập vẫn đúng sau thay đổi settings, có test deterministic và evidence gắn với đúng build/OS/runtime.**
