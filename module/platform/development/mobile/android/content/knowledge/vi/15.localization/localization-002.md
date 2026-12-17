# Định dạng ngày giờ theo locale và múi giờ người dùng

**Chương:** Bản địa hóa  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Biểu diễn thời điểm đúng bằng `java.time`, chuyển đổi qua múi giờ người dùng, hiển thị ngày giờ theo `Locale` và định dạng 12/24 giờ của Android mà không làm sai dữ liệu lưu trữ.

Giả sử một ứng dụng học Android gửi thông báo “Buổi học bắt đầu lúc 08:30 UTC”. Người dùng ở Việt Nam có thể cần nhìn thấy **15:30 ngày 15/12/2026**, trong khi người dùng ở New York nhìn thấy **03:30 cùng ngày**. Nếu chỉ dịch nhãn “Start time” sang “Giờ bắt đầu” mà không chuyển múi giờ, giao diện vẫn gây hiểu nhầm; nếu tự nối chuỗi `dd/MM/yyyy HH:mm` cho mọi quốc gia, thứ tự tháng/ngày và cách hiển thị 12/24 giờ lại không đúng sở thích của người dùng.

Bài này hướng dẫn quy trình từ dữ liệu API/Room đến giao diện Kotlin + Jetpack Compose, chú ý thay đổi ngôn ngữ của riêng ứng dụng, đổi múi giờ trên thiết bị, ngày giáp ranh và quy tắc giờ mùa hè (*daylight saving time*, DST). Kiến thức sẽ được dùng lại khi xây dựng ViewModel, đồng bộ offline và xử lý tác vụ nền với WorkManager.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **`Instant`**, **`LocalDate`**, **`LocalTime`**, **`LocalDateTime`**, **`ZonedDateTime`**, **`ZoneId`** và **`Locale`**.
2. Đọc thời điểm ISO 8601 từ server, hiển thị cùng thời điểm tại nhiều múi giờ mà không sửa giá trị gốc.
3. Dùng `DateTimeFormatter` theo locale để hiển thị ngày/giờ, đồng thời tôn trọng lựa chọn đồng hồ **12 giờ/24 giờ** của người dùng trên Android.
4. Lấy locale hiện tại của **ứng dụng** trong Compose, không luôn giả định nó giống locale hệ thống.
5. Cập nhật nhãn thời gian khi locale hoặc múi giờ thay đổi và tránh cache chuỗi đã định dạng quá lâu.
6. Xử lý khác biệt giữa thời điểm tuyệt đối, sự kiện “cả ngày”, giờ hẹn theo địa phương và giờ có DST.
7. Viết unit test độc lập với đồng hồ/múi giờ của máy chạy test bằng `Clock.fixed`, `ZoneId` và `Locale`.

**Kiến thức đầu vào:** Kotlin cơ bản, resource `strings.xml`, `@Composable` và `State`. Bạn cần dự án Android Studio Kotlin/Compose có khả năng chạy trên emulator hoặc thiết bị thật. Các ví dụ Java Time yêu cầu Android API 26 trở lên **hoặc** bật *core library desugaring* khi hỗ trợ API cũ.

## 2. Ba khái niệm không được đánh đồng

| Khái niệm | Trả lời câu hỏi | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| **`Instant`** | Sự kiện xảy ra **khi nào trên dòng thời gian**? | `2026-12-15T08:30:00Z` | Không mang ngôn ngữ hay múi giờ hiển thị; `Z` biểu thị UTC. |
| **`ZoneId`** | Người dùng muốn nhìn theo **quy tắc giờ của vùng nào**? | `Asia/Ho_Chi_Minh`, `America/New_York` | Chứa quy tắc offset và DST theo thời gian; không chỉ là một số `+07:00`. |
| **`Locale`** | Ngày giờ nên được **trình bày theo quy ước nào**? | `vi-VN`, `en-US`, `en-GB` | Ảnh hưởng thứ tự thành phần, tên tháng, ký tự, dấu phân cách; **không** tự chuyển thời điểm sang múi giờ mới. |

Một người dùng có thể đặt **ngôn ngữ ứng dụng là tiếng Việt**, **múi giờ thiết bị là Tokyo** và **đồng hồ hệ thống ở chế độ 12 giờ**. Đây là ba lựa chọn riêng; ứng dụng tốt phải xác định rõ sở thích nào được dùng cho mỗi mục.

### 2.1. Cùng một thời điểm, nhiều giờ địa phương

Dữ liệu gốc:

```text
2026-12-15T08:30:00Z
```

| Vùng hiển thị | Múi giờ | Ngày và giờ địa phương trong ví dụ |
| --- | --- | --- |
| Việt Nam | `Asia/Ho_Chi_Minh` | **15/12/2026, 15:30** (UTC+07:00). |
| New York, Hoa Kỳ | `America/New_York` | **15/12/2026, 03:30** (UTC−05:00 vào tháng 12). |
| London, Anh | `Europe/London` | **15/12/2026, 08:30** (UTC+00:00 vào tháng 12). |

Các cách viết ngày ở bảng chỉ minh họa thời gian theo dạng số để dễ so sánh. **Chuỗi thực tế mà hệ điều hành định dạng có thể khác** theo `Locale`, phiên bản Android và dữ liệu CLDR. Thời điểm `Instant` bên dưới vẫn là **một giá trị duy nhất**.

### 2.2. Chọn loại dữ liệu theo nghiệp vụ

| Kiểu Java Time | Phù hợp cho | Có chứa múi giờ? |
| --- | --- | --- |
| `Instant` | Thời điểm tạo bản ghi, gửi tin nhắn, bắt đầu buổi học online, lịch sử thanh toán. | Mốc UTC tuyệt đối; không chứa múi giờ trình bày. |
| `LocalDate` | Ngày sinh, ngày kỷ niệm, sự kiện **cả ngày**, hạn theo ngày không có giờ cụ thể. | **Không**. |
| `LocalTime` | Giờ địa phương dạng “08:00” trong quy tắc lặp hằng ngày. | **Không**. |
| `LocalDateTime` | Ngày giờ “trên đồng hồ tường” chưa gắn vùng, ví dụ người dùng chọn “09:00 ngày 20/3”. | **Không**; không xác định duy nhất một thời điểm. |
| `ZonedDateTime` | Thời điểm trong một `ZoneId` có quy tắc DST, phục vụ hiển thị hoặc lên lịch. | **Có**. |
| `OffsetDateTime` | Ngày giờ kèm một offset cụ thể, dùng được để định danh thời điểm. | Có **offset** (ví dụ `+07:00`), không đầy đủ quy tắc của vùng qua nhiều năm. |

**Quy tắc chọn dữ liệu:** Nếu sự kiện xảy ra tại một thời điểm cụ thể trên toàn cầu, lưu hoặc trao đổi bằng `Instant`/thời gian UTC có offset rõ ràng. Nếu nghiệp vụ nói “ngày sinh 15/12” hoặc “hằng ngày lúc 08:00 ở Hà Nội”, **không** tùy tiện chuyển chúng sang `Instant` mà chưa có quy tắc múi giờ và ngày/giờ áp dụng.

## 3. Dùng `java.time` trong Android Kotlin

Các lớp `java.time` có sẵn trực tiếp từ Android API 26. Nếu ứng dụng có `minSdk < 26`, hãy cấu hình **core library desugaring** đúng theo Android Gradle Plugin và phiên bản thư viện mà dự án sử dụng để chạy các API `java.time` được hỗ trợ trên Android cũ.

Ví dụ cấu hình theo version catalog đã khai báo alias desugaring:

```kotlin
// build.gradle.kts (module app): chỉ phần liên quan.
android {
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_1_8
        targetCompatibility = JavaVersion.VERSION_1_8
        isCoreLibraryDesugaringEnabled = true
    }
}

dependencies {
    // Dự án cần định nghĩa alias libs.desugar.jdk.libs trong version catalog.
    coreLibraryDesugaring(libs.desugar.jdk.libs)
}
```

Nếu dự án không dùng version catalog, thay alias bằng tọa độ `com.android.tools:desugar_jdk_libs` với **phiên bản tương thích** theo [hướng dẫn chính thức](https://developer.android.com/studio/write/java8-support). Đừng sao chép một phiên bản không khớp với AGP. Core library desugaring hỗ trợ một tập hợp API; đối chiếu [bảng các API được hỗ trợ](https://developer.android.com/studio/write/java8-support-table) nếu dùng tính năng đặc biệt.

### 3.1. Đọc ISO 8601 từ server

```kotlin
import java.time.Instant

val serverValue = "2026-12-15T08:30:00Z"
val instant: Instant = Instant.parse(serverValue)

// Định dạng trung tính để trao đổi dữ liệu:
val serialized = instant.toString()
// "2026-12-15T08:30:00Z"
```

Không dùng `LocalDateTime.parse(...)` cho một chuỗi chứa `Z` nếu dữ liệu là thời điểm UTC. Tương tự, không bỏ chữ `Z` rồi gán mặc định giờ máy, vì điều đó sẽ thay đổi ý nghĩa của dữ liệu.

### 3.2. Chuyển thời điểm qua từng vùng

```kotlin
import java.time.ZoneId

val vnZone = ZoneId.of("Asia/Ho_Chi_Minh")
val nyZone = ZoneId.of("America/New_York")

val inVietnam = instant.atZone(vnZone)
val inNewYork = instant.atZone(nyZone)

println(inVietnam.hour) // 15
println(inNewYork.hour)  // 3 (tháng 12, giờ mùa đông New York)
```

`Instant.atZone(zone)` không thay đổi `Instant` gốc. Nó chỉ tìm **ngày và giờ địa phương tương ứng với cùng thời điểm** trong vùng đã chọn. Hãy dùng IANA zone ID như `America/New_York` thay vì tự đặt múi giờ “New York luôn UTC−05:00”, bởi New York có DST.

### 3.3. Ngày địa phương có thể đổi khi chuyển múi giờ

```kotlin
val lateUtc = Instant.parse("2026-12-31T18:00:00Z")

val dateInVietnam = lateUtc
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate()

val dateInNewYork = lateUtc
    .atZone(ZoneId.of("America/New_York"))
    .toLocalDate()

println(dateInVietnam) // 2027-01-01
println(dateInNewYork) // 2026-12-31
```

Lỗi thường gặp là lấy `instant`, cắt chuỗi ISO thành phần `yyyy-MM-dd` rồi kết luận đó là “ngày hôm nay” của mọi người dùng. **Ngày UTC và ngày ở múi giờ người dùng có thể khác nhau**.

## 4. Định dạng theo Locale thay vì hardcode mẫu

### 4.1. Dùng formatter localized

```kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun localizedDateTime(
    instant: Instant,
    locale: Locale,
    zoneId: ZoneId
): String {
    return DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zoneId)
        .format(instant)
}

val event = Instant.parse("2026-12-15T08:30:00Z")
val vietnamese = localizedDateTime(
    event,
    Locale.forLanguageTag("vi-VN"),
    ZoneId.of("Asia/Ho_Chi_Minh")
)

val english = localizedDateTime(
    event,
    Locale.forLanguageTag("en-US"),
    ZoneId.of("America/New_York")
)
```

`DateTimeFormatter` là đối tượng **bất biến và an toàn để dùng lại giữa các thread**. `ofLocalizedDateTime` chọn mẫu ngày giờ phù hợp với locale, còn `withZone` xác định vùng thời gian. Cả hai đều cần thiết khi định dạng từ `Instant`.

**Cần phân biệt:** Định dạng `FormatStyle.SHORT/MEDIUM/LONG/FULL` phù hợp quy ước locale, **nhưng không mặc nhiên tôn trọng cài đặt 12/24 giờ riêng của Android**. Nếu yêu cầu là “hiển thị theo lựa chọn đồng hồ của thiết bị”, hãy xem `android.text.format.DateFormat` ở mục 5.

### 4.2. Định dạng một ngày không có giờ

```kotlin
import java.time.LocalDate

fun localizedDate(
    date: LocalDate,
    locale: Locale
): String = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.LONG)
    .withLocale(locale)
    .format(date)

val birthday = LocalDate.of(2000, 2, 29)
val label = localizedDate(
    birthday,
    Locale.forLanguageTag("vi-VN")
)
```

Không truyền `ZoneId` để định dạng ngày sinh dưới dạng `LocalDate`, vì ngày sinh không tự mang một thời điểm UTC. Nếu ứng dụng đổi locale, chuỗi hiển thị có thể đổi; **giá trị `birthday` không đổi**.

### 4.3. Những lỗi thường gặp với pattern tự viết

```kotlin
// Dễ gây hiểu nhầm trên thiết bị quốc tế:
val formatter = DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm")
```

| Lỗi | Vì sao sai | Cách tốt hơn |
| --- | --- | --- |
| Áp `dd/MM/yyyy` cho mọi locale | Người dùng Mỹ có thể mong tháng/ngày, các vùng khác dùng quy ước riêng. | `ofLocalizedDate(...)` với locale đã chọn. |
| Dùng `HH:mm` bất kể cài đặt thiết bị | Bỏ qua 12/24 giờ và AM/PM do người dùng chọn. | Dùng `DateFormat.getTimeFormat(context)` trên Android. |
| Dùng `YYYY` thay cho `yyyy` | `Y` là **week-based-year**, có thể khác năm lịch gần đầu/cuối năm. | Khi cần năm lịch, dùng `uuuu` cho ISO proleptic year hoặc `yyyy` theo yêu cầu hiển thị. |
| Dùng `MM` để chỉ phút | `MM` là **tháng**, `mm` là phút. | Kiểm tra đúng ký hiệu. |
| Dùng `hh` mà quên AM/PM | `hh` là giờ 12 tiếng; thiếu `a` sẽ gây mơ hồ. | Dùng formatter lấy theo sở thích 12/24 giờ của thiết bị. |
| Tự ghép tên tháng từ bảng chuỗi | Bỏ qua dạng ngữ pháp, chữ viết và cập nhật CLDR. | Dùng hệ thống định dạng localized. |
| Tự thêm cố định “GMT+7” cho người ở một nước | Múi giờ thiết bị có thể khác; vùng có DST theo ngày. | Chọn `ZoneId` theo người dùng/sự kiện. |

**Ngoại lệ hợp lý:** Với API, log, khóa dữ liệu hoặc tệp trao đổi theo chuẩn kỹ thuật cố định, dùng ISO 8601/`DateTimeFormatter.ISO_INSTANT` hoặc chuẩn đã thỏa thuận. Chuỗi dành cho **người đọc** mới cần định dạng theo locale.

## 5. Tôn trọng cài đặt đồng hồ 12/24 giờ của Android

Người dùng Android có thể chọn hiển thị 12 giờ hoặc 24 giờ trong **Settings**. Hai người cùng ngôn ngữ `en-US` vẫn có thể dùng hai cách hiển thị giờ khác nhau.

Android cung cấp:

- `android.text.format.DateFormat.is24HourFormat(context)`: đọc tùy chọn 12/24 giờ có hiệu lực.
- `android.text.format.DateFormat.getTimeFormat(context)`: tạo `java.text.DateFormat` phù hợp locale và lựa chọn 12/24 giờ của người dùng.
- `android.text.format.DateFormat.getBestDateTimePattern(locale, skeleton)`: tạo pattern theo locale từ skeleton khi cần định dạng đặc thù.

### 5.1. Hàm định dạng thực tế cho Android

Tạo file `UserDateTimeFormatter.kt`:

```kotlin
package com.example.learning

import android.content.Context
import android.text.format.DateFormat as AndroidDateFormat
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Date
import java.util.Locale
import java.util.TimeZone

object UserDateTimeFormatter {
    fun date(
        instant: Instant,
        locale: Locale,
        zoneId: ZoneId
    ): String {
        val localDate = instant.atZone(zoneId).toLocalDate()
        return DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
            .withLocale(locale)
            .format(localDate)
    }

    fun time(
        context: Context,
        instant: Instant,
        zoneId: ZoneId
    ): String {
        // Hàm factory của Android tôn trọng cài đặt 12/24 giờ.
        val formatter = AndroidDateFormat.getTimeFormat(context)
        formatter.timeZone = TimeZone.getTimeZone(zoneId.id)
        return formatter.format(Date.from(instant))
    }

    fun dateTime(
        context: Context,
        instant: Instant,
        locale: Locale,
        zoneId: ZoneId
    ): String {
        return date(instant, locale, zoneId) +
            " · " +
            time(context, instant, zoneId)
    }
}
```

Hàm `date` dùng locale đã truyền vào; hàm `time` dùng **locale hiệu lực của `context` và cài đặt 12/24 giờ hệ thống**, do `getTimeFormat` đảm trách. Khi ứng dụng hỗ trợ chọn ngôn ngữ riêng, hãy đưa vào `context` có cấu hình ngôn ngữ của **ứng dụng** (thường là `LocalContext.current` trong Compose) thay vì tự giữ một application context cũ không được cập nhật.

Đặt `formatter.timeZone` theo `zoneId` để chắc rằng phần giờ không vô tình sử dụng một vùng khác với phần ngày. Tạo `java.text.DateFormat` mới cho mỗi lần gọi; các lớp formatter cũ của `java.text` **không an toàn nếu chia sẻ mutable instance giữa nhiều thread**. Đối tượng `DateTimeFormatter` của `java.time` thì bất biến và an toàn hơn cho trường hợp dùng lại.

Nếu cần một mẫu riêng như “Thứ Ba, 15 tháng 12, 15:30”, có thể dùng `getBestDateTimePattern(locale, skeleton)` để chọn thứ tự và dấu câu theo locale, nhưng phải xem xét tương thích giữa pattern Android/Unicode và API định dạng định dùng. Không nên tự áp một mẫu Latin cố định cho toàn bộ ngôn ngữ.

### 5.2. Locale và sở thích 12/24 giờ là hai đầu vào khác nhau

Trong bài này:

```text
ISO Instant từ server
        |
        +------> ZoneId của người dùng -> LocalDate / LocalTime
        |
        +------> Locale của ứng dụng --> tên/thứ tự ngày tháng
        |
        +------> Android 12/24 setting --> hiển thị giờ
                              |
                              v
                      "Buổi học: ... "
```

Nếu sản phẩm có cài đặt **riêng** chọn 12/24 giờ, hãy ưu tiên tùy chọn của sản phẩm theo yêu cầu thiết kế và cung cấp cách quay lại chế độ “Theo hệ thống”. Không dùng `Locale.US` như một cách buộc đồng hồ 12 giờ.

## 6. Lấy đúng locale của ứng dụng trong Compose

Android 13 (API 33) hỗ trợ người dùng chọn **ngôn ngữ riêng cho từng ứng dụng**. Thiết bị có thể dùng tiếng Anh nhưng ứng dụng học của bạn dùng tiếng Việt. Vì vậy, `Locale.getDefault()` không phải nguồn duy nhất đáng tin cậy cho **locale trình bày của màn hình hiện tại**.

Trong Compose:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalConfiguration
import androidx.core.os.ConfigurationCompat
import java.util.Locale

@Composable
fun currentAppLocale(): Locale {
    val configuration = LocalConfiguration.current
    return ConfigurationCompat.getLocales(configuration).get(0)
        ?: Locale.getDefault()
}
```

`LocalConfiguration.current` là composition local gắn với cấu hình UI; khi cấu hình locale thay đổi và Compose nhận được cập nhật, các composable đọc nó sẽ được cập nhật. `ConfigurationCompat.getLocales(...)` của AndroidX Core hỗ trợ truy cập danh sách locale ở nhiều phiên bản Android; `get(0)` lấy locale ưu tiên đầu tiên nếu tồn tại.

**Tại sao không đọc `Locale.getDefault()` trực tiếp trong thân composable rồi mong màn hình tự đổi?** Vì bản thân lời gọi static đó **không tạo Compose `State`**. Nếu không có state/configuration làm tín hiệu cập nhật, Compose không tự biết cần recompose. Hãy ưu tiên `LocalConfiguration` hoặc một nguồn state rõ ràng.

### 6.1. Dùng string resource thay cho chữ cố định

Tài nguyên mặc định `res/values/strings.xml`:

```xml
<resources>
    <string name="event_starts_at">Buổi học bắt đầu: %1$s</string>
</resources>
```

Tài nguyên tiếng Anh `res/values-en/strings.xml`:

```xml
<resources>
    <string name="event_starts_at">Lesson starts: %1$s</string>
</resources>
```

Trong Compose:

```kotlin
Text(stringResource(R.string.event_starts_at, formattedDateTime))
```

Ở đây `formattedDateTime` là ngày/giờ đã định dạng, `R` là class resource của ứng dụng và cần import `stringResource` nếu dùng trong file khác. Mẫu `%1$s` giúp dịch cả câu, không tự ghép cứng `"Start" + date` vì thứ tự các thành phần có thể khác theo ngôn ngữ.

Khi triển khai đầy đủ tính năng ngôn ngữ riêng của ứng dụng, xem hướng dẫn [Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages). Đổi ngôn ngữ ứng dụng có thể làm Activity được tạo lại theo cơ chế cấu hình; đó là điều bình thường. **Không tự đặt Locale toàn cục cho mọi thread** chỉ để đổi một nhãn UI.

## 7. Ví dụ Compose hoàn chỉnh: hiển thị giờ buổi học theo thiết bị

Ví dụ này dùng:

- `Instant` cố định do ViewModel/repository cung cấp;
- `LocalConfiguration.current` để theo dõi locale của UI;
- `ZoneId.systemDefault()` để lấy múi giờ thiết bị tại lần cập nhật;
- `LifecycleEventEffect(ON_RESUME)` và broadcast `ACTION_TIMEZONE_CHANGED` để định dạng lại khi app trở lại foreground hoặc hệ thống đổi múi giờ trong lúc màn hình đang hiển thị;
- `UserDateTimeFormatter` ở mục 5 để tôn trọng cài đặt đồng hồ 12/24 giờ.

Tạo `LessonTimeScreen.kt` (cùng package với formatter):

```kotlin
package com.example.learning

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.os.ConfigurationCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import java.time.Instant
import java.time.ZoneId
import java.util.Locale

@Composable
fun LessonTimeScreen(
    startsAt: Instant,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val configuration = LocalConfiguration.current
    val locale = ConfigurationCompat.getLocales(configuration).get(0)
        ?: Locale.getDefault()

    var refreshVersion by remember { mutableIntStateOf(0) }

    // Khi người dùng quay lại app, đọc lại timezone và cài đặt giờ.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        refreshVersion++
    }

    // Theo dõi lúc hệ thống đổi timezone trong khi màn hình đang tồn tại.
    DisposableEffect(context) {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(
                context: Context?,
                intent: Intent?
            ) {
                if (intent?.action == Intent.ACTION_TIMEZONE_CHANGED) {
                    refreshVersion++
                }
            }
        }

        context.registerReceiver(
            receiver,
            IntentFilter(Intent.ACTION_TIMEZONE_CHANGED)
        )

        onDispose {
            context.unregisterReceiver(receiver)
        }
    }

    // Khi một trong các đầu vào thay đổi, tạo lại chuỗi trình bày.
    val label = remember(startsAt, locale, refreshVersion) {
        UserDateTimeFormatter.dateTime(
            context = context,
            instant = startsAt,
            locale = locale,
            zoneId = ZoneId.systemDefault()
        )
    }

    Column(modifier = modifier.padding(16.dp)) {
        Text(stringResource(R.string.event_starts_at, label))
    }
}
```

Trong Activity Compose, bạn có thể gọi:

```kotlin
setContent {
    MaterialTheme {
        LessonTimeScreen(
            startsAt = Instant.parse("2026-12-15T08:30:00Z")
        )
    }
}
```

Đoạn `setContent` chỉ minh họa vị trí gọi; dùng trong `ComponentActivity` đã import `setContent` và `MaterialTheme`. Với dự án sản phẩm, `startsAt` nên được cung cấp từ ViewModel hoặc dữ liệu repository, không tạo lại sự kiện bằng `Instant.now()` trong thân composable.

### 7.1. Vì sao có refreshVersion?

`ZoneId.systemDefault()` cũng như `Locale.getDefault()` không phải Compose State. Chỉ gọi chúng trong một `remember` không khiến UI tự cập nhật khi cài đặt hệ thống thay đổi. `refreshVersion` là tín hiệu state làm phép định dạng chạy lại:

- locale đổi → `LocalConfiguration.current` cập nhật;
- múi giờ đổi → receiver tăng `refreshVersion`;
- quay lại ứng dụng → hiệu ứng lifecycle tăng `refreshVersion`, cho phép đọc lại múi giờ và cài đặt 12/24 giờ;
- `startsAt` đổi → phép định dạng thực hiện lại.

Receiver chỉ đăng ký khi composable còn trong Composition và được **gỡ bằng `onDispose`**. Nếu chỉ cần làm mới khi người dùng quay lại màn hình, có thể bỏ receiver và dùng lifecycle effect; nếu màn hình lịch/đồng hồ phải cập nhật ngay khi cài đặt thay đổi trong foreground, hãy giữ cơ chế theo dõi phù hợp.

**Giới hạn của mẫu:** Thay đổi sở thích 12/24 giờ trong khi ứng dụng vẫn mở có thể cần quan sát thêm cài đặt hệ thống (`ContentObserver`) hoặc một tín hiệu làm mới cụ thể nếu sản phẩm yêu cầu phản hồi tức thì; việc quay lại `ON_RESUME` đã xử lý trường hợp phổ biến. Nếu hiển thị **giờ hiện tại thay đổi theo từng phút**, cần một ticker có vòng đời riêng; receiver đổi múi giờ không phải ticker mỗi phút.

### 7.2. Khi app cho phép chọn timezone riêng

Nếu ứng dụng có cài đặt “Luôn hiển thị theo giờ Việt Nam”, hãy lưu một `zoneId` như `Asia/Ho_Chi_Minh` vào DataStore/Room hoặc nguồn state thích hợp rồi dùng:

```kotlin
val zone = ZoneId.of(userPreferences.timeZoneId)
val label = UserDateTimeFormatter.dateTime(
    context = context,
    instant = startsAt,
    locale = appLocale,
    zoneId = zone
)
```

Ở đây `userPreferences` và `appLocale` là dữ liệu minh họa từ lớp quản lý tùy chọn, chưa định nghĩa trong bài. Với timezone do người dùng chọn, **không** ghi đè nó bằng `ZoneId.systemDefault()`. Nên có phương án fallback hoặc thông báo rõ nếu một ID không hợp lệ.

## 8. Locale, timezone và ngày “Hôm nay”

Các nhãn tương đối như **Hôm nay**, **Ngày mai**, **Hôm qua** cũng phải được xác định trong **múi giờ đang hiển thị**.

```kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneId
import java.time.LocalDate

enum class RelativeDay {
    YESTERDAY, TODAY, TOMORROW, OTHER
}

fun relativeDay(
    instant: Instant,
    zoneId: ZoneId,
    clock: Clock
): RelativeDay {
    val today = LocalDate.now(clock.withZone(zoneId))
    val eventDate = instant.atZone(zoneId).toLocalDate()

    return when (eventDate) {
        today.minusDays(1) -> RelativeDay.YESTERDAY
        today -> RelativeDay.TODAY
        today.plusDays(1) -> RelativeDay.TOMORROW
        else -> RelativeDay.OTHER
    }
}
```

Việc so sánh hai `LocalDate` đã được tạo **trong cùng ZoneId** tránh kết luận sai ở ngày giáp ranh. Để hiển thị chữ “Hôm nay” trong ứng dụng nhiều ngôn ngữ, chọn string resource theo locale thay vì hardcode tiếng Việt trong repository.

**Quan trọng với UI đang mở lâu:** khi đồng hồ qua nửa đêm, ngày `today` đổi dù `Instant` của sự kiện không đổi. Nếu màn hình vẫn mở liên tục, bạn cần cơ chế cập nhật đúng thời điểm (chẳng hạn khi app trở lại foreground hoặc ticker/lịch phù hợp), không chỉ tính một lần lúc màn hình được tạo.

## 9. DST: vì sao một giờ địa phương có thể không tồn tại hoặc xảy ra hai lần?

Một `Instant` luôn chỉ một thời điểm. Trái lại, `LocalDateTime` như “01:30 ngày 01/11/2026 tại New York” **không đủ thông tin** để xác định một thời điểm vì vào ngày kết thúc DST, 01:30 xảy ra **hai lần**.

### 9.1. Trường hợp không tồn tại (*gap*)

Tại `America/New_York`, ngày **08/03/2026**, đồng hồ chuyển từ khoảng **01:59** sang **03:00**. Vì thế `02:30` là giờ địa phương **không tồn tại** trong ngày đó.

```kotlin
import java.time.LocalDateTime
import java.time.ZoneId

val newYork = ZoneId.of("America/New_York")
val missing = LocalDateTime.of(2026, 3, 8, 2, 30)
val possibleOffsets = newYork.rules.getValidOffsets(missing)

println(possibleOffsets.size) // 0: local time không tồn tại
```

Nếu người dùng nhập lịch hẹn 02:30 hôm đó, không nên âm thầm khẳng định lịch đã được hẹn đúng 02:30. Hãy yêu cầu chọn giờ hợp lệ hoặc áp dụng **chính sách nghiệp vụ đã công bố**.

`LocalDateTime.atZone(newYork)` có cơ chế **tự điều chỉnh tiến lên qua gap** để tạo thời điểm hợp lệ; đừng lạm dụng mà không biết người dùng thực sự muốn gì.

### 9.2. Trường hợp mơ hồ (*overlap*)

Ngày **01/11/2026** tại New York, giờ `01:30` xảy ra hai lần: một lần trước và một lần sau khi đồng hồ lùi.

```kotlin
val repeated = LocalDateTime.of(2026, 11, 1, 1, 30)
val offsets = newYork.rules.getValidOffsets(repeated)

println(offsets.size) // 2: có hai offset hợp lệ
// Thường là -04:00 và -05:00 trong ví dụ này.
```

Chính sách cho lịch hẹn cần xác định chọn lần `01:30` nào hoặc yêu cầu người dùng xác nhận. Nếu một thời điểm đã được server gửi ở dạng `Instant` (ví dụ `2026-11-01T05:30:00Z`), việc chuyển sang `newYork` không mơ hồ: hệ thống biết đó là lần 01:30 có offset nào.

### 9.3. Không dùng offset cố định thay cho ZoneId dài hạn

```kotlin
// Không thích hợp để đặt lịch cho New York cả năm:
val fixed = ZoneId.of("-05:00")

// Mô tả đầy đủ quy tắc thời gian của vùng:
val region = ZoneId.of("America/New_York")
```

Offset cố định không biểu diễn việc New York chuyển sang `-04:00` trong mùa hè. Đối với ứng dụng có lịch hẹn định kỳ **“08:00 mỗi thứ Hai theo giờ người dùng”**, cần lưu **giờ địa phương + múi giờ IANA + quy tắc lịch**, sau đó tính các `Instant` thực thi tương ứng. Đây là bài toán khác với việc chuyển một `Instant` đã có để hiển thị.

## 10. Lưu trữ, ViewModel, Room và WorkManager

Một thiết kế dữ liệu rõ ràng giúp tránh lỗi locale/timezone lan qua nhiều lớp:

```text
Backend / API
    "2026-12-15T08:30:00Z"
             |
             v
    Parse thành Instant
             |
             v
    Repository / Room
    lưu timestamp hoặc Instant qua converter
             |
             v
    ViewModel -> StateFlow<EventUiState>
             |
             v
    Compose UI
      +---- app Locale
      +---- user ZoneId
      +---- Android 12/24 setting
             |
             v
    Chuỗi ngày giờ theo người dùng
```

### 10.1. Room: lưu dữ liệu, không lưu sẵn câu hiển thị

Đối với sự kiện có mốc thời gian tuyệt đối, có thể lưu **epoch milliseconds** theo UTC với một converter:

```kotlin
import androidx.room.TypeConverter
import java.time.Instant

class InstantConverters {
    @TypeConverter
    fun toEpochMillis(value: Instant?): Long? =
        value?.toEpochMilli()

    @TypeConverter
    fun fromEpochMillis(value: Long?): Instant? =
        value?.let(Instant::ofEpochMilli)
}
```

Đăng ký converter với database tương ứng bằng `@TypeConverters(InstantConverters::class)`. Kiểu `Long` biểu diễn mốc thời gian, không chứa chuỗi “15/12/2026 15:30”. Mức chính xác ở ví dụ là **millisecond**; nếu domain yêu cầu nanosecond, chọn biểu diễn khác phù hợp.

Không lưu cùng một sự kiện hai lần thành chuỗi Việt và Anh: khi người dùng đổi ngôn ngữ hoặc múi giờ, chuỗi cũ sẽ trở nên sai. Việc định dạng là trách nhiệm của tầng trình bày.

### 10.2. ViewModel: giữ dữ liệu có ngữ nghĩa

```kotlin
data class LessonEventUiState(
    val title: String,
    val startsAt: Instant,
    val isLoading: Boolean = false
)
```

ViewModel có thể cung cấp state qua `StateFlow`; composable sẽ chọn locale và múi giờ rồi định dạng `startsAt`. Nếu có tùy chọn timezone độc lập với thiết bị, đưa `userTimeZoneId` vào state hoặc một flow tùy chọn để Compose cập nhật khi người dùng chọn lại.

**Không bắt đầu một lần tải API khác chỉ vì thay đổi múi giờ hiển thị**, trừ khi truy vấn thực sự phụ thuộc ngày/giờ địa phương (ví dụ “danh sách lịch học của **ngày hôm nay**” cần tính lại phạm vi ngày trong múi giờ mới).

### 10.3. WorkManager và thời điểm thực thi

Với công việc đồng bộ offline hay thông báo, **WorkManager** có thể phục hồi/lập lịch công việc bền vững theo ràng buộc. Nó không tự giải quyết sự khác nhau giữa:

- “thực hiện đúng một thời điểm UTC đã xác định”; và
- “thực hiện lúc 08:00 sáng mỗi ngày tại múi giờ người dùng”.

Nếu người dùng đổi múi giờ hoặc DST xảy ra, lịch hằng ngày dạng **wall-clock** cần được tính lại theo quy tắc lưu trữ; không đơn giản lấy `Instant` hôm nay cộng đúng 24 giờ cho mọi ngày. WorkManager cũng không cam kết thực thi chính xác đến từng giây; yêu cầu alarm chính xác cần xem chính sách Android và API phù hợp.

## 11. Kiểm thử không phụ thuộc đồng hồ máy

Với unit test, **không** dựa vào `Instant.now()` và `ZoneId.systemDefault()` của máy chạy CI nếu có thể tiêm giá trị. Hai nguồn này thay đổi theo thời điểm và cấu hình hệ thống.

### 11.1. Kiểm tra cùng thời điểm ở hai vùng

```kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Test

class LocalizedTimeTest {
    @Test
    fun instantConvertsToExpectedLocalHours() {
        val instant = Instant.parse("2026-12-15T08:30:00Z")
        val vietnam = instant.atZone(
            ZoneId.of("Asia/Ho_Chi_Minh")
        )
        val newYork = instant.atZone(
            ZoneId.of("America/New_York")
        )

        assertEquals(15, vietnam.hour)
        assertEquals(30, vietnam.minute)
        assertEquals(3, newYork.hour)
        assertEquals(30, newYork.minute)
        assertEquals(LocalDate.of(2026, 12, 15), vietnam.toLocalDate())
    }

    @Test
    fun localDateCanCrossYearBoundary() {
        val instant = Instant.parse("2026-12-31T18:00:00Z")
        val date = instant.atZone(
            ZoneId.of("Asia/Ho_Chi_Minh")
        ).toLocalDate()

        assertEquals(LocalDate.of(2027, 1, 1), date)
    }
}
```

Đây là JUnit local unit test thuần JVM. Các test không cần emulator vì không gọi API Android. Chúng kiểm tra **phép chuyển thời điểm**; chưa kiểm tra văn bản 12/24 giờ của cài đặt thiết bị.

### 11.2. Kiểm tra “Hôm nay” bằng Clock.fixed

```kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Test

class RelativeDayTest {
    @Test
    fun todayUsesTheChosenZone() {
        val zone = ZoneId.of("Asia/Ho_Chi_Minh")
        val clock = Clock.fixed(
            Instant.parse("2026-12-31T18:30:00Z"),
            ZoneId.of("UTC")
        )
        val event = Instant.parse("2026-12-31T19:00:00Z")

        assertEquals(RelativeDay.TODAY, relativeDay(event, zone, clock))
    }

    @Test
    fun tomorrowCanDifferInAnotherZone() {
        val zone = ZoneId.of("America/New_York")
        val clock = Clock.fixed(
            Instant.parse("2026-12-15T08:00:00Z"),
            ZoneId.of("UTC")
        )
        val event = Instant.parse("2026-12-16T08:00:00Z")

        assertEquals(RelativeDay.TOMORROW, relativeDay(event, zone, clock))
    }
}
```

### 11.3. Kiểm tra gap/overlap của DST

```kotlin
import java.time.LocalDateTime
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Test

class DstRulesTest {
    private val zone = ZoneId.of("America/New_York")

    @Test
    fun springGapHasNoValidOffset() {
        val missing = LocalDateTime.of(2026, 3, 8, 2, 30)
        assertEquals(0, zone.rules.getValidOffsets(missing).size)
    }

    @Test
    fun autumnOverlapHasTwoValidOffsets() {
        val repeated = LocalDateTime.of(2026, 11, 1, 1, 30)
        assertEquals(2, zone.rules.getValidOffsets(repeated).size)
    }
}
```

Các test dựa trên quy tắc IANA hiện hành; vùng và chính sách thời gian có thể thay đổi theo quyết định địa phương hoặc cập nhật tzdb. Với hệ thống lịch nghiêm ngặt, cần có quy trình cập nhật quy tắc và kiểm tra ở các phiên bản Android được hỗ trợ.

### 11.4. Kiểm tra hiển thị thực tế bằng emulator

Chạy màn hình `LessonTimeScreen` với `Instant.parse("2026-12-15T08:30:00Z")`:

1. Đặt ngôn ngữ ứng dụng tiếng Việt và timezone `Asia/Ho_Chi_Minh`; kiểm tra mốc **15:30**.
2. Đổi timezone sang `America/New_York`, quay lại app; kiểm tra mốc **03:30** và ngày vẫn là 15/12/2026.
3. Đổi tùy chọn đồng hồ thiết bị 12 giờ ↔ 24 giờ; quay lại app và quan sát nhãn giờ.
4. Đổi ngôn ngữ ứng dụng sang tiếng Anh nếu dự án đã cấu hình locale resources; kiểm tra cả nhãn câu và thứ tự/tên ngày tháng.
5. Dùng mốc `2026-12-31T18:00:00Z` và so sánh ngày hiển thị ở Việt Nam với New York.
6. Xoay màn hình hoặc vào lại composable; xác nhận thời điểm **không** bị cộng offset thêm lần nữa.

**Không nên assert chính xác toàn bộ chuỗi có tên tháng trong mọi bản Android:** dữ liệu locale/CLDR và dấu câu có thể khác. Trong test logic, ưu tiên assert kết quả `LocalDate`/`LocalTime`; trong UI test, xác nhận ngữ nghĩa và các chi tiết phù hợp theo bản nền tảng mục tiêu.

## 12. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Giờ Việt Nam bị cộng +7 **hai lần** | Backend đã gửi giờ địa phương nhưng app giả định UTC, hoặc convert lặp sai. | Xác định rõ hợp đồng API; parse thời điểm có `Z`/offset một lần, rồi định dạng theo `ZoneId`. |
| Người dùng đổi ngôn ngữ, ngày vẫn kiểu Mỹ | Formatter dùng `Locale.US` cố định hoặc cache chuỗi cũ. | Đọc locale UI từ `LocalConfiguration` và tạo lại chuỗi khi locale đổi. |
| Người dùng đổi timezone nhưng UI vẫn giờ cũ | Chỉ gọi `ZoneId.systemDefault()` một lần lúc khởi tạo và không có tín hiệu cập nhật. | Quan sát thay đổi timezone/foreground, hoặc dùng state timezone riêng. |
| Cả ứng dụng vẫn hiển thị giờ 24h dù thiết bị chọn 12h | Hardcode `HH:mm` hoặc formatter chỉ theo locale. | Dùng `Android DateFormat.getTimeFormat(context)` khi muốn theo sở thích hệ thống. |
| Sự kiện 23:30 UTC hiển thị sai ngày | Lấy ngày bằng cách cắt chuỗi UTC thay vì chuyển sang vùng. | `instant.atZone(zoneId).toLocalDate()`. |
| Lịch 08:00 hằng ngày trôi 1 giờ sau đổi DST | Cộng 24 giờ vào `Instant` ngày trước. | Lưu quy tắc thời gian địa phương cùng `ZoneId`, tính lại từng lần. |
| Ngày sinh thay đổi khi đi du lịch | Lưu `LocalDate` dưới dạng mốc UTC rồi chuyển múi giờ. | Giữ `LocalDate` cho dữ liệu chỉ có ngày. |
| UI hiển thị 01:30 nhưng không biết lần nào ở DST overlap | `LocalDateTime` không có offset/zone đủ để phân giải. | Kiểm tra `ZoneRules` và chọn offset có chủ đích. |
| `DateTimeFormatter` không hoạt động trên máy Android cũ | `java.time` không được hỗ trợ đầy đủ nếu thiếu desugaring. | Kiểm tra `minSdk`, AGP và cấu hình core library desugaring. |
| Chuỗi format khác giữa emulator và unit test JVM | Phiên bản CLDR/tzdb hoặc thư viện locale khác nhau. | Test giá trị thời gian đã chuẩn hóa; UI test trên thiết bị mục tiêu. |
| Định dạng lại trên background thread gây lỗi lạ | Chia sẻ cùng đối tượng `SimpleDateFormat`/`java.text.DateFormat` mutable giữa thread. | Tạo đối tượng mới từng lần hoặc dùng `DateTimeFormatter` bất biến. |
| “Hôm nay” đứng yên khi qua nửa đêm | Không cập nhật state theo thời gian. | Tính lại khi resume hoặc dùng ticker/lịch cập nhật đúng thời điểm. |

## 13. Bài thực hành: lịch học theo múi giờ cá nhân

**Tình huống:** Ứng dụng học Android có buổi thực hành Kotlin/Jetpack Compose diễn ra tại một thời điểm toàn cầu; người dùng ở nhiều quốc gia cần nhìn thấy giờ đúng, kể cả khi ứng dụng được đặt ngôn ngữ khác ngôn ngữ hệ thống.

**Dữ kiện cho bài tập:**

- API trả thời điểm bắt đầu: `2026-12-15T08:30:00Z`.
- Một bản ghi khác để kiểm tra giáp năm: `2026-12-31T18:00:00Z`.
- Locale cần kiểm thử: `vi-VN`, `en-US`, `en-GB`.
- Múi giờ cần kiểm thử: `Asia/Ho_Chi_Minh` và `America/New_York`.
- Người dùng có thể chọn hệ thống hiển thị giờ 12 giờ hoặc 24 giờ.
- Người dùng có thể đổi múi giờ khi màn hình vẫn được mở hoặc khi ứng dụng ở background.

### Yêu cầu

1. Parse cả hai giá trị API thành `Instant`. Không lưu kết quả dưới dạng chuỗi “15/12/2026 15:30”.
2. Viết hàm `formatLessonStart(context, instant, locale, zoneId)` trả nhãn ngày/giờ; dùng formatter localized cho ngày và `getTimeFormat(context)` cho giờ.
3. Tạo một composable hiển thị nhãn và lấy locale từ `LocalConfiguration.current`; hỗ trợ cập nhật sau khi múi giờ thay đổi.
4. Dùng string resource để dịch câu “Buổi học bắt đầu” thay vì nối chuỗi tiếng Việt cố định.
5. Viết unit test xác nhận `2026-12-15T08:30:00Z` thành 15:30 ở Việt Nam và 03:30 ở New York.
6. Viết unit test xác nhận `2026-12-31T18:00:00Z` thành ngày **01/01/2027** tại Việt Nam.
7. Kiểm tra ở emulator khi thay locale ứng dụng và cài đặt 12/24 giờ; ghi rõ sự khác biệt.
8. Nêu cách lưu giờ “08:00 hằng ngày theo giờ người dùng” và giải thích vì sao `Instant + 24 giờ` không tương đương lịch địa phương trong vùng có DST.
9. Nếu muốn lên lịch nhắc học khi thiết bị offline qua WorkManager, phân biệt rõ **thời điểm dự kiến** và **thời điểm thực tế worker được chạy**.

### Bảng tự đối chiếu

| Hạng mục | Kỳ vọng |
| --- | --- |
| Phân tách dữ liệu | Giữ `Instant` gốc, `Locale` và `ZoneId` là đầu vào định dạng. |
| Giờ Việt Nam | `15:30` ngày `15/12/2026` với UTC+7. |
| Giờ New York | `03:30` ngày `15/12/2026` với UTC−5 vào tháng 12. |
| Ngày giáp năm | `2026-12-31T18:00:00Z` thành `2027-01-01` ở Việt Nam. |
| Tôn trọng 12/24 | Giao diện thay cách hiển thị khi cài đặt hệ thống đổi. |
| Bản địa hóa | Nhãn câu và định dạng theo locale của ứng dụng. |
| Cập nhật động | Đổi timezone/locale không cần thay bản ghi trong repository. |
| Kiểm thử | Các unit test độc lập đồng hồ/múi giờ máy; có kiểm thử UI trên emulator. |

### Hướng tự đối chiếu sau khi thực hiện

Một cách kiểm tra quy trình là:

```kotlin
val serverTime = Instant.parse("2026-12-15T08:30:00Z")
val vietnamHour = serverTime
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .hour
val newYorkHour = serverTime
    .atZone(ZoneId.of("America/New_York"))
    .hour

check(vietnamHour == 15)
check(newYorkHour == 3)
```

Phần tự đối chiếu chỉ kiểm tra **giờ và chuyển đổi timezone**. Một bài làm đầy đủ phải có thêm định dạng theo `Locale`, cài đặt 12/24 giờ, UI Compose và những ca đổi timezone đã yêu cầu.

## 14. Câu hỏi tự kiểm tra

**1. `Locale("vi", "VN")` có tự động chuyển một `Instant` sang giờ Việt Nam không?**  
Không. Locale mô tả cách trình bày ngôn ngữ/ngày tháng. Muốn chuyển giờ, cần `ZoneId.of("Asia/Ho_Chi_Minh")` hoặc vùng người dùng đã chọn.

**2. Nếu API gửi `2026-12-15T08:30:00Z`, có nên bỏ `Z` rồi parse như `LocalDateTime`?**  
Không. `Z` mang ý nghĩa UTC. Bỏ nó khiến dữ liệu mất thông tin quan trọng và có thể hiển thị sai nhiều giờ.

**3. Vì sao `DateTimeFormatter.ofLocalizedDateTime(...)` vẫn chưa đủ trong một số ứng dụng Android?**  
Nó áp dụng quy ước của locale nhưng không tự bảo đảm tuân thủ lựa chọn 12/24 giờ riêng trong Android Settings. Khi cần theo hệ thống, dùng `android.text.format.DateFormat.getTimeFormat(context)`.

**4. Có thể lưu ngày sinh bằng `Instant` mà không cần quan tâm timezone không?**  
Không nên nếu nghiệp vụ chỉ có ngày. `LocalDate` mô tả đúng nghĩa ngày sinh; đổi timezone không làm ngày sinh thay đổi.

**5. Vì sao gọi `Locale.getDefault()` trực tiếp không khiến composable tự recompose sau đổi ngôn ngữ?**  
Đó không phải một `State` được Compose quan sát. Hãy đọc `LocalConfiguration.current` hoặc nguồn state cấu hình thích hợp.

**6. Chuyển từ New York sang Việt Nam có làm thay đổi `Instant` được lưu trong Room không?**  
Không. Cùng một thời điểm chỉ được hiển thị bằng ngày/giờ địa phương khác.

**7. Ngày DST có thể không tồn tại giờ 02:30 hoặc có hai lần 01:30 không?**  
Có, tùy múi giờ và ngày. Phải kiểm tra `ZoneRules` khi chuyển giờ địa phương của một lịch hẹn thành thời điểm tuyệt đối.

**8. Vì sao không dùng `ZoneId.of("-05:00")` để đại diện cho New York quanh năm?**  
Vì New York có DST và thay đổi offset theo thời gian. Dùng `America/New_York` khi cần quy tắc vùng đầy đủ.

**9. Muốn cập nhật nhãn “Hôm nay” khi bước sang ngày mới, chỉ quan sát `ACTION_TIMEZONE_CHANGED` đã đủ chưa?**  
Chưa. Ngày có thể đổi dù timezone không thay đổi; cần cơ chế cập nhật theo thời gian hoặc khi ứng dụng trở lại foreground.

**10. WorkManager có bảo đảm thông báo lịch học chạy đúng 08:00:00 theo giờ địa phương không?**  
Không. Nó dùng cơ chế lập lịch nền với ràng buộc và chính sách của hệ thống; nếu cần alarm chính xác phải đánh giá API và điều kiện Android tương ứng.

## 15. Tài liệu tham khảo chính thức

- [Android Developers — DateFormat API](https://developer.android.com/reference/android/text/format/DateFormat): `getDateFormat`, `getTimeFormat`, `getBestDateTimePattern` và `is24HourFormat`.
- [Android Developers — Handle configuration changes](https://developer.android.com/guide/topics/resources/runtime-changes): cập nhật locale trong Compose và vai trò của `LocalConfiguration`.
- [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages): ngôn ngữ riêng cho ứng dụng Android 13+ và AppCompat.
- [Android Developers — Support different languages and cultures](https://developer.android.com/training/basics/supporting-devices/languages): tài nguyên theo locale và kiểm thử bản địa hóa.
- [Android Developers — Use Java 8+ APIs](https://developer.android.com/studio/write/java8-support): core library desugaring cho `java.time` trên Android API cũ.
- [Android Developers — Java 8+ API desugaring support table](https://developer.android.com/studio/write/java8-support-table): phạm vi hỗ trợ và khác biệt trên Android cũ.
- [Android Developers — Intent API](https://developer.android.com/reference/android/content/Intent): `ACTION_TIMEZONE_CHANGED`, `ACTION_TIME_CHANGED` và các broadcast thời gian.
- [Java — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html): formatter theo locale và kiểu mẫu.
- [Java — LocalDateTime.atZone](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDateTime.html#atZone-java.time.ZoneId-): xử lý khoảng trống và khoảng trùng do DST.
- [Java — Clock](https://docs.oracle.com/javase/8/docs/api/java/time/Clock.html): tiêm đồng hồ cố định để unit test ổn định.

**Điều cần nhớ:** **Thời điểm, múi giờ và locale là ba khái niệm khác nhau.** Giữ thời điểm tuyệt đối bằng `Instant` khi phù hợp, chuyển theo `ZoneId` của người dùng, định dạng theo `Locale` của ứng dụng và tôn trọng cài đặt 12/24 giờ của Android. Đừng hardcode ngày giờ cho mọi quốc gia; hãy kiểm thử ngày đổi qua ranh giới múi giờ, DST và việc người dùng đổi cấu hình trong lúc sử dụng ứng dụng.
