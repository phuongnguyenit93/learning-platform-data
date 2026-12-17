# Pseudo-localization và phát hiện chuỗi chưa dịch

> **Chương:** Quốc tế hóa  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.  
> **Chủ đề:** Dùng pseudo-localization để phát hiện sớm chuỗi giao diện chưa được trích xuất, lỗi fallback, cắt chữ, sai placeholder, định dạng theo locale và lỗi bố cục RTL trước khi chuyển bản dịch sang production.  
> **Mốc tài liệu:** 15/12/2026. Mã app, build, ngôn ngữ, số liệu và test fixture trong bài là **dữ liệu mô phỏng**, không phải dữ liệu thực của Store hay người dùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích pseudo-localization là một kỹ thuật kiểm thử, không phải bản dịch thật hay một ngôn ngữ để phát hành.
2. Tạo dữ liệu giả lập có dấu, mở rộng độ dài, giữ nguyên placeholder và kiểm tra chuỗi có thể đọc được.
3. Dùng pseudo locale `en-XA` và `ar-XB` trên Android để phát hiện hard-coded strings, clipping và lỗi RTL.
4. Dùng Xcode Scheme pseudo languages để kiểm tra văn bản mở rộng và giao diện phải-hiển-thị trên iOS.
5. Phân biệt chuỗi được trích xuất từ resource/catalog với literal viết trực tiếp trong Kotlin, Java, Swift hoặc SwiftUI.
6. Dùng Android `strings.xml`, plurals, `stringResource`, iOS String Catalog (`.xcstrings`), `String(localized:)` và `LocalizedStringResource` đúng cách.
7. Phát hiện resource key thiếu ở locale, key thừa, key trùng, fallback ngoài ý muốn và placeholder không tương thích.
8. Không ghép câu từ nhiều mảnh tùy tiện; để translator xử lý thứ tự từ, giống, số ít/số nhiều và ngữ cảnh.
9. Định dạng ngày, số, tiền tệ, đơn vị đo và danh sách theo `Locale` thay vì nối chuỗi hoặc tự chèn dấu phân cách.
10. Kiểm tra văn bản dài hơn, font scaling, Dynamic Type, multiline, line height và nút không cố định chiều rộng.
11. Thiết kế RTL bằng semantic `start/end`, `leading/trailing`, direction-aware layout và hỗ trợ bidirectional text.
12. Kiểm tra chuỗi trộn Arabic/Hebrew với mã phiếu, số, URL, email và dấu câu mà không đảo dữ liệu.
13. Dịch cả accessibility labels, VoiceOver/TalkBack hints, lỗi xác thực, thông báo nền, notification và permission rationale.
14. Xử lý font, glyph, dấu tiếng Việt, combining marks, emoji và Unicode normalization an toàn.
15. Dùng static scan, resource parity, pseudo locale runtime và screenshot tests theo đúng giới hạn từng phương pháp.
16. Thiết kế pipeline localization có key ổn định, context/comment, ownership, version, fallback và release gate.
17. Đối chiếu **120 resource keys** trên Android/iOS và bốn locale trong fixture `PL-09`, tính đúng missing entries và hard-coded findings.
18. Phân biệt `missing`, `not translated`, `not applicable`, `intentionally shared` và `fallback used`; không tự điền bản dịch giả.
19. Viết Kotlin/Swift/SQL mẫu để kiểm tra key và locale, đồng thời hiểu rằng ví dụ không thay thế build/test trên project thật.
20. Xây ma trận kiểm thử, phân loại severity và theo dõi lỗi đến khi bản dịch/layout được xác nhận trên đúng build.

## 1. Câu hỏi xuất phát: tại sao app chạy được nhưng vẫn chưa sẵn sàng quốc tế hóa?

Một màn hình đăng nhập hiển thị tốt bằng tiếng Anh có thể gặp nhiều lỗi khi đổi ngôn ngữ:
- `Continue` bị viết trực tiếp trong SwiftUI nên không đổi khi chọn tiếng Việt.
- Bản dịch tiếng Pháp dài hơn làm nút bị cắt.
- Tiếng Ả Rập cần bố cục phải-sang-trái nhưng mũi tên điều hướng vẫn chỉ sang phải.
- Chuỗi `You have 1 ticket(s)` không có plural rule đúng.
- `1,234.50` bị dùng cho mọi locale dù dấu thập phân và nhóm số khác nhau.
- Placeholder `%1$s` bị dịch thành `%1$d`, khiến runtime crash hoặc hiển thị sai.
- VoiceOver đọc nút nhưng chỉ đọc tiếng Anh vì accessibility label không được localize.
- Một số string có trong default resource nhưng locale mới thiếu, khiến app âm thầm fallback sang tiếng Anh.
- Chuỗi từ server được dịch nhưng empty state hoặc lỗi mạng vẫn còn literal trong code.

Nếu chỉ mở app bằng tiếng Anh, các lỗi này có thể không lộ ra. Nếu chỉ đưa file cho translator, họ cũng không thấy những chuỗi **chưa được trích xuất**.

**Pseudo-localization tạo một ngôn ngữ kiểm thử có chủ ý khác thường** để ép giao diện bộc lộ vấn đề trước khi phải dịch đầy đủ và phát hành.

## 2. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| **Internationalization (i18n)** | Thiết kế code, data và UI có thể thích nghi nhiều ngôn ngữ/vùng | Chỉ dịch text |
| **Localization (l10n)** | Điều chỉnh nội dung, định dạng, tài nguyên và trải nghiệm cho locale cụ thể | Thay mọi chữ tiếng Anh bằng chữ khác |
| **Translation** | Chuyển ngữ theo ngữ cảnh | Tự động thay text từng từ |
| **Pseudo-localization** | Sinh chuỗi giả có dấu/độ dài/đặc tính RTL để kiểm thử | Bản dịch production |
| **Locale** | Ngôn ngữ, script và quy ước vùng, ví dụ `fr-CA` | Quốc gia hoặc múi giờ đơn lẻ |
| **Language fallback** | Quy tắc chọn resource khi locale không có bản dịch | Chứng minh locale đã hoàn chỉnh |
| **Hard-coded string** | Văn bản giao diện nằm trực tiếp trong source hoặc cấu hình không được localize | Mọi string literal trong code |
| **Missing translation** | Key có trong source locale nhưng thiếu ở locale đích | Key không được sử dụng |
| **Pseudo locale** | Locale thử nghiệm do hệ điều hành/toolchain hỗ trợ | Ngôn ngữ người dùng chọn khi phát hành |
| **Bidirectional text (bidi)** | Quy tắc hiển thị hỗn hợp LTR/RTL | Chỉ lật toàn bộ màn hình |

**Pseudo-localization kiểm tra khả năng chịu biến đổi của giao diện và pipeline resource.** Nó không đánh giá ngữ pháp, văn hóa, thuật ngữ hoặc chất lượng bản dịch thật.

## 3. Pseudo-localization biến chuỗi như thế nào?

Một pseudo-localizer thường kết hợp nhiều phép biến đổi có thể bật riêng:

1. **Accented characters:** thay chữ Latin bằng glyph có dấu/biến thể dễ nhận biết, ví dụ `Settings` → `[Šëţţïñğš]`.
2. **Expansion:** tăng độ dài khoảng 30–50% để mô phỏng bản dịch dài hơn: `Save` → `[Šåååvëëë]`.
3. **Delimiters:** thêm dấu ngoặc `⟦ ... ⟧` để phân biệt chuỗi đã đi qua localization pipeline.
4. **Token preservation:** giữ `%1$s`, `%d`, `{count}`, `%@`, `%%`, ICU placeholders và tên biến không bị biến đổi.
5. **RTL simulation:** tạo văn bản phải-sang-trái và kiểm tra hướng bố cục/bidi.
6. **Stable mapping:** cùng một source string phải cho output ổn định để screenshot diff có thể so sánh.
7. **No accidental semantic mutation:** không biến ký tự định dạng, escape sequence, newline hay markup thành text giả.

Ví dụ:

| Source | Pseudo output |
|---|---|
| `Save` | `⟦Šåååvëë⟧` |
| `Cancel` | `⟦Çåñçëëll⟧` |
| `Welcome, %1$s` | `⟦Wëëllççøømëë, %1$s⟧` |
| `%1$d files` | `⟦%1$d fïïllëëš⟧` |
| `Sync complete` | `⟦Šÿÿñç çøømpplëëtë⟧` |

Pseudo string cần đủ dễ nhận biết nhưng không được quá méo khiến developer không biết text gốc. Có thể dùng hai mode: **accented** để kiểm tra source coverage và **expanded** để kiểm tra layout.

## 4. Tạo pseudo locale không phải tạo một bản dịch giả rồi đưa lên Store

Pseudo locale chỉ nên xuất hiện trong:
- Debug/development builds.
- QA automation và screenshot test.
- Localization review builds được gắn nhãn rõ.
- Test data hoặc preview trong localization tooling.

Không nên:
- Đưa `en-XA`/`ar-XB` vào danh sách ngôn ngữ phát hành.
- Gửi pseudo strings vào server như nội dung user-facing thật.
- Dùng pseudo build để tính tỷ lệ hoàn tất dịch.
- Lưu pseudo text vào database production, push notifications hoặc email.
- Để pseudo locale làm default fallback khi resource thật thiếu.

Build release phải dùng locale được hỗ trợ và resource đã qua quality gate. Pseudo locale là **test fixture**, không phải sản phẩm.

## 5. Android pseudo locales: `en-XA` và `ar-XB`

Android cung cấp pseudo locales cho developer testing:
- `en-XA`: English accented, thường mở rộng chuỗi để làm lộ clipping và hard-coded text.
- `ar-XB`: pseudo locale RTL; nó đổi hướng và biến đổi chuỗi LTR gốc để làm lộ lỗi bidi/layout, **không** phải nội dung Arabic thật.

Điều kiện và cách bật có thể phụ thuộc Android version, emulator/device image và cấu hình build. Thông thường:
1. Bật Developer options trên emulator/device.
2. Bật pseudo locales cho debug build theo Android Gradle Plugin đang dùng, ví dụ Kotlin DSL:

~~~kotlin
android {
    buildTypes {
        debug {
            isPseudoLocalesEnabled = true
        }
    }
}
~~~

3. Chọn pseudo locale trong danh sách ngôn ngữ hệ thống nếu image hỗ trợ; thao tác có thể khác theo Android version.
4. Bật hỗ trợ RTL trong manifest bằng `android:supportsRtl="true"` nếu app hỗ trợ.
5. Chạy lại app từ cold start; một số resource/config changes cần Activity recreate hoặc process restart.
6. Chụp các màn hình critical và kiểm navigation, dialog, toolbar, forms, bottom sheets, notifications.

`en-XA` kiểm text expansion, không thay cho test locale thật như `fr-CA`, `vi-VN`, `de-DE`. `ar-XB` kiểm hướng hiển thị, không chứng minh mọi ngôn ngữ RTL có cùng quy tắc.

## 6. Android resources: default locale là fallback bắt buộc

Một cấu trúc resource điển hình:

~~~text
app/src/main/res/
  values/
    strings.xml
    plurals.xml
  values-fr-rCA/
    strings.xml
    plurals.xml
  values-vi/
    strings.xml
    plurals.xml
  values-ar/
    strings.xml
    plurals.xml
  values-en-rXA/
    strings.xml
  values-ar-rXB/
    strings.xml
~~~

Trong dự án thực, tên resource directory phải tuân theo **Android resource qualifier syntax** của Gradle/Android SDK. Pseudo locale có thể được hệ thống cung cấp thay vì lưu một bộ dịch riêng trong source; cấu trúc trên là sơ đồ minh họa, không phải khuyến nghị thêm pseudo strings vào production resources.

- `values/strings.xml` là bộ resource mặc định cần đầy đủ.
- `values-fr-rCA` chỉ chứa các bản dịch locale tương ứng; Android sẽ fallback theo resource resolution khi thiếu.
- Fallback làm app có thể vẫn chạy, nhưng **không có nghĩa locale hoàn chỉnh**.
- Không copy nguyên default strings vào tất cả thư mục locale chỉ để làm biến mất lỗi missing translation.
- Không dùng tên key dựa trên câu đã dịch; key nên ổn định, ngữ nghĩa và có context.

Ví dụ:

~~~xml
<resources>
    <string name="scan_title">Scan document</string>
    <string name="draft_saved_local">Saved on this device</string>
    <string name="sync_pending">Waiting to sync</string>
    <string name="welcome_user">Welcome, %1$s</string>
</resources>
~~~

## 7. Android Compose: truy cập resource, không viết text trực tiếp

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource

@Composable
fun ScanHeader() {
    Text(text = stringResource(R.string.scan_title))
}
~~~

Với accessibility:

~~~kotlin
import androidx.compose.foundation.Image
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.size
import androidx.compose.ui.unit.dp

@Composable
fun ScanButton() {
    Image(
        painter = painterResource(R.drawable.ic_scan),
        contentDescription = stringResource(R.string.scan_action),
        modifier = Modifier.size(48.dp)
    )
}
~~~

`contentDescription` phải được localize giống text nhìn thấy. Nếu icon chỉ trang trí và bên cạnh đã có label đầy đủ, có thể dùng `null` theo semantics phù hợp để tránh screen reader đọc trùng. **Không** tự tạo mô tả từ tên file `ic_scan`.

## 8. iOS String Catalog: key, variation và context

Xcode String Catalog (`.xcstrings`) lưu localization keys, translations, states và variations trong một catalog; Xcode có thể extract các localization APIs được hỗ trợ và quản lý export/import. Dự án cũ có thể còn `.strings`, `.stringsdict` hoặc `Localizable.strings`; không cần di chuyển hàng loạt nếu chưa có kế hoạch.

Một ví dụ minh họa rút gọn:

~~~json
{
  "sourceLanguage": "en",
  "strings": {
    "scan.title": {
      "comment": "Title of the document scanning screen",
      "localizations": {
        "en": { "stringUnit": { "state": "translated", "value": "Scan document" } },
        "vi": { "stringUnit": { "state": "translated", "value": "Quét tài liệu" } }
      }
    }
  },
  "version": "1.0"
}
~~~

Ví dụ chỉ giải thích cấu trúc; file `.xcstrings` thực tế có schema do Xcode quản lý. Không sửa tay metadata/version hoặc trạng thái generated nếu không hiểu toolchain.

- `sourceLanguage` xác định ngôn ngữ nguồn.
- `comment` cung cấp ngữ cảnh cho translator.
- `state` cần phản ánh trạng thái translation thực.
- Mỗi locale có thể có variations cho plural/device/context tùy APIs.
- `new`, `needs_review`, `translated` không nên bị đánh đồng.
- String key nên có nghĩa nghiệp vụ ổn định, không phải nguyên văn câu đã dịch.

## 9. Swift và SwiftUI: dùng localization-aware APIs

~~~swift
import SwiftUI

struct ScanHeader: View {
    var body: some View {
        Text("scan.title")
    }
}
~~~

Với String Catalog, SwiftUI `Text` có thể nhận diện string literal như `LocalizedStringKey` và trích xuất theo localization pipeline. Khi cần một `String` cụ thể:

~~~swift
let title = String(localized: "scan.title")
~~~

Có thể ghi context:

~~~swift
let buttonTitle = String(
    localized: "scan.save",
    comment: "Verb on the primary button that saves the current draft"
)
~~~

**Chú ý kiểu dữ liệu:** `Text("scan.title")` trong SwiftUI có thể là localization key theo initializer phù hợp, nhưng `let s = "scan.title"` chỉ là Swift `String` thường; truyền `s` vào API không localization-aware có thể hiển thị nguyên key. Khi refactor, kiểm overload/initializer được gọi, không dựa vào hình thức chữ giống nhau.

## 10. Phát hiện hard-coded strings: tìm đúng literal user-visible

Hard-coded string thường xuất hiện ở:
- `Text("Continue")`, `Button("Retry")`, `Alert(title: Text("Error"))`.
- Android `Text("Sign in")`, XML layout `android:text="Loading..."`.
- Snackbar/toast, menu, dialog, notification, permission rationale.
- Empty/error/loading states, validation messages, onboarding.
- Accessibility `contentDescription`, `accessibilityLabel`, hints.
- Widget/extension/share sheet/keyboard extension.
- App shortcuts, quick actions, settings bundle, Info.plist display strings.

Không phải mọi string literal đều cần dịch. Các trường sau thường không dịch:
- API endpoint, JSON key, database column, analytics event ID.
- Internal enum/case, feature flag key, log category.
- Stable identifier, UUID, file extension, MIME type.
- Test fixture, source-code comment, debug-only output (nhưng debug UI nếu được người dùng nhìn thấy vẫn cần localize).

**Static scan phải phân biệt `user_visible`, `non_user_visible`, `test_only`, `false_positive`, `needs_review`.** Đếm tất cả string literals rồi gọi chúng là missing translations sẽ tạo rất nhiều false positives.

## 11. Static scan: tìm literal nhưng không kết luận bằng regex đơn giản

Một scanner nên đọc AST/source context nếu có, không chỉ `grep '"[^"]+"'`:
- Kotlin: Android Lint và PSI/UAST có thể phân biệt một số API text/resource references; Compose custom wrappers cần rule bổ sung.
- XML: kiểm `android:text`, `contentDescription`, `hint`, `title`, `summary` và notification/action labels; loại `tools:text` chỉ preview nếu được cấu hình.
- Swift: kiểm `Text`, `Button`, `Label`, `Alert`, `confirmationDialog`, `accessibilityLabel`, `navigationTitle`, `toolbar` và các initializer localization-aware.
- Storyboards/XIB, plist, widget/extensions, notification service/content extension và watch targets phải nằm trong scope.
- `String(format:)`, interpolation, concatenation và server error mapping cần review thủ công; scanner có thể không biết text xuất hiện trên UI qua helper.
- Hard-coded URL, event names, SQL, enum và fixture không nên bị đẩy vào catalog chỉ để làm số findings giảm.

**Output nên có** `file`, `line`, `symbol`, `literal`, `sink_api`, `classification`, `locale_resource_key`, `owner`, `suppression_reason`. Nếu scanner không thể quyết định, trả `NEEDS_REVIEW`, không tự xóa cảnh báo.

## 12. Resource parity: so key, không so bản dịch có cùng độ dài

Một manifest đơn giản:

| Key | Source `en` | `fr-CA` | `vi-VN` | `ar` |
|---|---|---|---|---|
| `scan.title` | translated | translated | translated | translated |
| `draft.pending` | translated | missing | translated | missing |
| `sync.retry` | translated | translated | missing | translated |
| `auth.expired` | translated | translated | translated | needs_review |

Kiểm parity cần phát hiện:
1. Key nguồn thiếu ở locale đích.
2. Key locale đích không còn trong source (orphan/obsolete).
3. Duplicate key hoặc key bị trùng sau normalization.
4. Placeholder names/count/type không giống nhau.
5. Plural/select variations thiếu category cần thiết.
6. Locale code không chuẩn (`fr_CA` vs `fr-CA`, `ar` vs `ar-XB` pseudo).
7. Translation state chưa hoàn tất nhưng pipeline coi là release-ready.
8. Resource chỉ có ở một platform nhưng tính năng tồn tại trên cả hai.

**Không yêu cầu bản dịch cùng độ dài hoặc cùng số từ.** Yêu cầu parity là coverage và contract placeholders/variations, không phải string equality.

## 13. Placeholder: giữ nguyên kiểu, số lượng và ý nghĩa

Android formatting:

~~~xml
<resources>
    <string name="welcome_user">Welcome, %1$s</string>
    <string name="files_count">%1$d files</string>
    <string name="storage_used">Used %1$.1f MB</string>
</resources>
~~~

- `%1$s`: argument dạng string.
- `%1$d`: integer.
- `%1$.1f`: floating-point có precision.
- `%` literal cần escape đúng theo Android resource/formatting rules, thường `%%` với format string.
- Đánh số positional (`%1$s`, `%2$d`) giúp translator đổi thứ tự argument mà không thay dữ liệu.

iOS `String(localized:)`/String Catalog hỗ trợ interpolation có metadata và type; khi dùng `String(format:)`, cần `locale:` rõ và format specifier đúng. **Không sửa placeholder thành một từ dịch được** và không đưa giá trị user vào string key.

Ví dụ source `Hello, %1$s` và target `%1$d, bonjour` là **type mismatch**, không phải lỗi dịch ngữ nghĩa đơn thuần; phải chặn CI.

## 14. Pluralization: số ít/số nhiều phụ thuộc locale

Không tự viết:

~~~kotlin
val label = "$count ticket(s)"
~~~

Dùng Android plurals:

~~~xml
<plurals name="ticket_count">
    <item quantity="one">%1$d ticket</item>
    <item quantity="other">%1$d tickets</item>
</plurals>
~~~

~~~kotlin
val label = pluralStringResource(
    R.plurals.ticket_count,
    count,
    count
)
~~~

`quantity="one"`/`other` trong ví dụ là minh họa; ngôn ngữ thật có thể cần `zero`, `two`, `few`, `many`, `other` theo CLDR/Android rules. Không giả mọi locale chỉ có hai dạng. `zero` cũng không có nghĩa mọi số 0 sẽ luôn chọn category `zero` nếu locale rule không yêu cầu; kiểm plural rules và tài liệu platform.

Swift/Apple String Catalog có plural variations theo localized format. Không viết `if count == 1` bằng tiếng Anh rồi dùng chung mọi ngôn ngữ.

## 15. Đừng nối các mảnh câu theo thứ tự tiếng Anh

Ví dụ sai:

~~~kotlin
val message = getString(R.string.user) + " " +
    getString(R.string.has) + " " +
    count + " " + getString(R.string.messages)
~~~

Cách này giả định:
- Thứ tự từ không đổi.
- Khoảng trắng luôn giống nhau.
- Giống/số/cách biến tố không phụ thuộc danh từ.
- Số có thể được đặt vào bất kỳ vị trí nào.
- Translator có thể dịch từng mảnh mà vẫn giữ ngữ pháp.

Dùng **một message có placeholders/plural/select** để translator kiểm soát cả câu. Khi câu phức tạp theo giới tính, số, trạng thái hoặc người nhận, cần ICU MessageFormat hoặc cơ chế tương ứng được platform/tooling hỗ trợ; không tự tạo một bộ parser đơn giản rồi coi là chuẩn.

## 16. Định dạng số, ngày, tiền tệ và đơn vị theo locale

Các giá trị sau không nên tự format bằng nối chuỗi:
- Decimal/group separators: `1,234.5` vs `1.234,5`.
- Currency: symbol, position, spacing và currency code.
- Date/time: thứ tự ngày-tháng-năm, thứ, calendar, 12/24-hour, timezone.
- Measurement: km/mi, °C/°F, kilogram/pound.
- Percentages, compact numbers, ranges, lists.

Android:

~~~kotlin
val number = NumberFormat.getNumberInstance(locale)
val amount = NumberFormat.getCurrencyInstance(locale)
val date = DateFormat.getDateInstance(DateFormat.MEDIUM, locale)
~~~

iOS:

~~~swift
let amountText = amount.formatted(
    .currency(code: "CAD").locale(locale)
)
let dateText = date.formatted(
    Date.FormatStyle(date: .long, time: .omitted, locale: locale)
)
~~~

**Currency là dữ liệu nghiệp vụ riêng**: dùng currency code của giao dịch (CAD, USD, VND) thay vì suy từ ngôn ngữ. Locale `fr-CA` không đồng nghĩa mọi khoản đều là CAD. Không dùng locale của thiết bị để tự đổi currency hoặc timezone của hồ sơ tài chính.

## 17. Locale và timezone là hai cấu hình khác nhau

- `Locale` ảnh hưởng ngôn ngữ, cách hiển thị số, ngày, tiền tệ và plural rules.
- `TimeZone` ảnh hưởng cách chuyển instant thành giờ địa phương và quy tắc daylight saving.
- Calendar có thể là Gregorian, Buddhist, Islamic hoặc lịch khác tùy user/region settings.
- User có thể dùng app tiếng Việt nhưng timezone ở Canada; không tự ép `vi-VN` thành `Asia/Ho_Chi_Minh`.
- Thời điểm nghiệp vụ nên lưu instant/UTC; format hiển thị theo locale/timezone user đã chọn hoặc timezone nghiệp vụ được chỉ rõ.
- Khi hiển thị giờ cuộc hẹn, hóa đơn hoặc deadline, phải nói rõ timezone và tránh biến đổi âm thầm.

## 18. RTL: thiết kế theo hướng logic thay vì xoay toàn bộ giao diện

Với Arabic/Hebrew:
- Dùng `start/end` thay `left/right` trong layout logic.
- Android `start/end`, `paddingStart`, `paddingEnd`, `layoutDirection`; Compose `Arrangement.Start`, `Alignment.Start`.
- SwiftUI `leading/trailing`, `HStack`, `Environment(\.layoutDirection)`.
- Dùng navigation/back affordance theo semantics và platform conventions; không lật logo, ảnh sản phẩm hoặc icon có ý nghĩa cố định.
- Dùng leading/trailing alignment cho text; không tự `scaleX(-1)` toàn màn hình.
- Kiểm thứ tự focus/accessibility và thứ tự nghiệp vụ, không chỉ pixel alignment.
- Horizontal scrolling, charts, timeline, progress, carousel có thể có quy tắc riêng; hỏi product/design về direction semantics.

Một icon mũi tên “next” có thể cần đổi hướng theo layout; icon play/video hoặc biểu tượng thương hiệu thường không. Phải quyết định theo **ngữ nghĩa**, không áp lệnh mirror đồng loạt.

## 19. Bidirectional text: xử lý nội dung trộn LTR/RTL

Một dòng Arabic có thể chứa:
- Mã phiếu `INV-2026-0042`.
- Email `support@example.com`.
- Số tiền `1,250.00 CAD`.
- URL hoặc số điện thoại.
- Dấu ngoặc, dấu hai chấm và punctuation.

Bidi algorithm có thể khiến chuỗi nhìn khác thứ tự codepoint; không đảo string thủ công. Khi ghép nội dung động, dùng API/platform isolation phù hợp và kiểm hỗn hợp ký tự trong UI. Tránh thêm LRM/RLM/FSI/PDI tùy tiện nếu chưa hiểu tác động copy/paste, selection và accessibility. Với ID/codes, có thể hiển thị trong một vùng LTR semantic rõ ràng nhưng phải kiểm đọc bằng screen reader.

## 20. Text expansion, line wrapping và responsive controls

Bản dịch có thể dài hơn source đáng kể, nhưng expansion không đồng đều. Test:
- Button có width cố định, icon + label, chip/tag, segmented controls.
- Navigation title, tab labels, menu, toolbar actions.
- Dialog với hai/ba nút, form errors, snackbar, empty states.
- Table/row có dữ liệu số và tên dài.
- Landscape, split-screen, tablet, foldable, iPad multitasking.
- Font scaling, Dynamic Type, bold text, accessibility text sizes.
- Text wrapping và truncation; không cắt giữa grapheme/combining sequence.
- Scrolling container có content cuối bị che bởi bottom bar/keyboard.

Ưu tiên intrinsic content size, constraints linh hoạt, multiline và scroll; không giảm font tự động đến mức khó đọc chỉ để giữ một dòng.

## 21. Accessibility là một phần của localization

Mỗi locale cần kiểm:
- Visible label và accessibility label có cùng ngôn ngữ/ngữ nghĩa.
- VoiceOver/TalkBack đọc đúng thứ tự, không lặp icon decoration.
- Hint giải thích hành động, không thay label.
- Error announcement và validation state được đọc khi xuất hiện.
- Text size, contrast, focus order, switch control và touch target.
- Ngôn ngữ của nội dung động nếu khác ngôn ngữ giao diện; dùng language metadata khi platform hỗ trợ.
- Pronunciation của tên riêng/mã số và currency; không ghép ký tự khiến screen reader đọc sai.
- Accessibility actions của nút icon-only phải được localize.

**Pseudo locale giúp phát hiện chuỗi chưa localize nhưng không thay người kiểm ngôn ngữ thật với assistive technology.**

## 22. Font, Unicode và dấu tiếng Việt

Không giả định một glyph có chiều rộng một byte hay một code unit:
- UTF-8 bytes, UTF-16 code units, Unicode scalar values và grapheme clusters là các khái niệm khác nhau.
- Emoji có thể gồm nhiều code points/variation selectors/ZWJ sequences.
- Tiếng Việt có dấu có thể ở dạng precomposed hoặc combining marks.
- Font fallback có thể khiến một ký tự xuất hiện bằng font khác, khác baseline/line-height.
- Cắt chuỗi theo `substring(0, n)` có thể chia đôi surrogate pair/grapheme; dùng API theo grapheme/character phù hợp.
- Search/equality có thể cần Unicode normalization; không normalize password/token hay dữ liệu nhạy cảm theo cách làm thay đổi semantics.
- Không thay glyph lỗi bằng `?` hoặc xóa dấu để “sửa” UI.

## 23. Asset và nội dung không phải text

Localization có thể ảnh hưởng:
- Screenshot/tutorial artwork có chữ nằm trong ảnh.
- Biểu tượng hướng dẫn có mũi tên hoặc thứ tự thao tác.
- Store screenshots, preview videos, onboarding illustrations.
- Date picker/calendar, number keyboard, input validation.
- Notification icons/attachments và email templates.
- Audio prompt, speech content, subtitle/caption.
- Legal text, consent dialogs và permission explanations.

Không dùng hình có chữ tiếng Anh cố định trong locale khác nếu nội dung quan trọng. Không mirror mọi ảnh trong RTL; review từng asset theo semantics và thương hiệu.

## 24. Static scan và runtime pseudo test bổ sung cho nhau

| Phương pháp | Bắt được tốt | Không bảo đảm bắt được |
|---|---|---|
| **Source scan/AST** | Literal user-visible, API sinks | Dynamic server content, custom UI helper không khai báo |
| **Resource parity** | Key thiếu, orphan, placeholder mismatch | String không được extract |
| **Pseudo locale runtime** | Hardcoded còn nguyên source, text expansion, fallback, layout | Bản dịch thật, thuật ngữ/văn hóa |
| **Screenshot/UI tests** | Clipping, overlap, alignment, RTL | Mọi device size/OS/dynamic content |
| **Translator review** | Ngữ nghĩa, tone, context | Runtime crash/layout chưa test |
| **Native speaker QA** | Natural language, accessibility, local conventions | Full source-code coverage nếu không có inventory |

Không phương pháp đơn lẻ nào chứng minh localization hoàn chỉnh. Release gate cần **source inventory + resource parity + pseudo locale runtime + locale thật + accessibility**.

## 25. Android lint và CI localization gate

Android Studio/Gradle Lint có thể phát hiện một số vấn đề resource như hardcoded text, missing translation và formatting, tùy rule/version/project config. Kiểm tra:
- Lint đúng module, variant và source sets.
- `res/values` có source string đầy đủ.
- Locale folder không bị bỏ khỏi source set hoặc product flavor.
- `tools:ignore` có justification/owner/expiry.
- Plurals, arrays, format arguments và Compose wrappers được scan.
- CI giữ lint report artifact; không chỉ exit code xanh khi rule đã bị disable.
- `lintVitalRelease`/release checks theo Gradle plugin version của project; không copy task name mà không xác nhận.
- Kiểm resource keys thực sự được gọi; key orphan có thể là obsolete hoặc runtime dynamic, không tự xóa.

## 26. iOS String Catalog và build pipeline

Xcode localization workflow thường dùng:
- Localizable String Catalogs (`.xcstrings`) cho app/UI strings.
- String Catalog variations cho plural/device context.
- Export/import XLIFF hoặc quy trình localization management đã chọn.
- `NSLocalizedString`, `String(localized:)`, `LocalizedStringResource` và SwiftUI `Text` theo overload localization-aware.
- Localizable InfoPlist strings/metadata khi cần.
- Review extraction warnings và catalog states; kiểm cả extensions, widgets, notifications, share extensions và targets.
- Giữ `comment`/translator notes và source context.
- CI có script kiểm key coverage, placeholders và translation states; không sửa generated catalog bằng find/replace mù.
- Build app với locale thật và pseudo language trong scheme/preview/runtime test.

## 27. Xcode pseudo languages: kiểm text expansion và RTL riêng

Xcode Scheme có thể cung cấp pseudo-language options như **Double-Length Pseudolanguage** và **Right-to-Left Pseudolanguage** (tên/menu có thể khác theo Xcode version). Dùng chúng để:
- Trong Scheme > Run > Options > Localization Debugging, bật **Show non-localized strings** để làm nổi text chưa qua localization pipeline (Xcode có thể hiển thị các chuỗi này bằng chữ hoa).
- Mở mọi màn hình quan trọng bằng chuỗi dài hơn.
- Kiểm title, tab, menu, alert, button, form, notification preview.
- Kiểm RTL direction, navigation, text alignment, mixed bidi.
- Chụp screenshot snapshots và ghi Xcode/build/device/scheme.
- Kiểm accessibility labels, Dynamic Type và VoiceOver.
- So sánh với String Catalog extraction; literal không qua localization pipeline sẽ không biến đổi và có thể bị phát hiện.

Không thay locale system trong production user profile để test; dùng scheme/test device riêng. Không phát pseudo language ra App Store.

## 28. Detect missing strings trong CI: hợp đồng dữ liệu

Mỗi resource inventory có thể biểu diễn:

~~~yaml
key: "draft.pending"
source_locale: "en"
source_value: "Waiting to sync"
locales:
  fr-CA:
    state: "missing"
  vi-VN:
    state: "translated"
  ar:
    state: "needs_review"
placeholders: []
platforms:
  - "android"
  - "ios"
visibility: "user_visible"
owner: "localization"
release_blocker: true
~~~

Trạng thái:
- `translated`: có giá trị bản dịch đã qua review theo workflow.
- `needs_review`: đã có bản dịch nhưng cần review/cập nhật.
- `missing`: chưa có value; fallback có thể hiển thị nhưng không tính là complete.
- `not_applicable`: key chỉ dùng ở một platform/feature không có trên locale/platform đó, phải có rationale.
- `intentionally_shared`: brand/product code hoặc nội dung bất biến đã được duyệt giữ nguyên.
- `obsolete`: key không còn được tham chiếu, chờ cleanup theo quy trình.
- `fallback_used`: runtime đã hiển thị source fallback, là một **observed outcome**, không là translation state.

Không tự đổi `missing` thành `not_applicable` để CI xanh.

## 29. Fallback phải minh bạch và có thể quan sát

Android/iOS đều có cơ chế fallback theo resource/localization resolution, nhưng behavior phụ thuộc locale specificity, available localizations, development language và platform settings.

Thiết kế:
- Có một default source locale hoàn chỉnh và đúng ngữ nghĩa.
- Xác định locale supported chính thức; không tuyên hỗ trợ locale chỉ vì fallback hoạt động.
- Log aggregate `fallback_key`, `target_locale`, `build`, không gửi user text/identifier.
- Không fallback giữa hai ngôn ngữ có thể gây hiểu sai về an toàn, tiền, pháp lý hoặc quyền.
- Với một locale chưa sẵn sàng, chọn rõ `unsupported`/source-language fallback và thông báo phù hợp.
- Khi thay đổi source key, đưa key vào localization pipeline và đánh dấu target translations `needs_review`.
- Không giữ các bản dịch cũ âm thầm khi ý nghĩa source thay đổi.

## 30. Nội dung động từ server và user-generated text

Không phải mọi nội dung đều đến từ string catalog:
- API có thể trả `error_code` ổn định để app map sang localized resource.
- Backend có thể trả nội dung theo locale nếu contract/ownership rõ; phải có fallback/version/translation QA.
- User-generated text không được pseudo-localize hoặc tự dịch âm thầm; giữ nguyên nội dung và chỉ format metadata.
- Product names, legal content, address, currency, measurement có policy riêng.
- Push notifications/email cần localization tại service gửi, không dùng app locale của thiết bị làm giả định nếu user chọn locale khác.
- Server error message raw không nên hiển thị trực tiếp cho user; map qua code và localized resource, giữ request ID an toàn cho support.

## 31. Localization workflow: source string có owner và context

Một quy trình ổn định:

1. Product/design tạo UI copy trong source language và xác định ngữ cảnh.
2. Developer extract key vào resource/catalog đúng platform.
3. Static scan tìm user-visible literal chưa extract.
4. Resource parity kiểm key, placeholder, plural và locale states.
5. Translator nhận key cùng screenshot/context/character limit nếu thực sự có giới hạn.
6. Reviewer/native speaker kiểm meaning, terminology, tone, legal wording.
7. CI chạy lint, pseudo locale, locale snapshots và accessibility checks.
8. QA xác nhận bản dịch thật trên device/screen size/OS phù hợp.
9. Release chỉ đóng locale/feature scope đã đạt gate.
10. Khi source copy đổi, invalidation/retranslation được theo dõi qua source revision.

Mỗi key nên có **owner**. Một string dùng ở nhiều nơi có thể share key nếu cùng ý nghĩa/context; không share chỉ vì hai câu đang trùng chữ. Nếu “Open” là động từ mở hồ sơ ở một nơi và trạng thái hồ sơ ở nơi khác, translator có thể cần hai keys riêng.

## 32. Naming và translator context: key không phải bản dịch

Ví dụ naming:
- `scan.action.start`
- `scan.state.permissionDenied`
- `draft.status.pendingSync`
- `auth.error.sessionExpired`
- `settings.accessibility.textSize`
- `notification.syncCompleted.title`

Context/comment nên nói:
- String xuất hiện ở đâu và đối tượng nhìn thấy là ai.
- Là danh từ, động từ, trạng thái hay lời cảnh báo.
- Placeholder biểu thị giá trị gì, có thể đổi thứ tự không.
- Có giới hạn UI thật nào không, và cách layout thích nghi.
- Brand/legal/technical term có được giữ nguyên không.
- Khi có plural, biến count có nghĩa là gì.

Không ghi `btn_1`, `label_2`, `string_003` nếu không có catalog metadata khác giải thích; key quá chung làm translator đoán nghĩa.

## 33. Source string thay đổi: invalidation phải có version

Khi source English thay `Save draft` thành `Submit draft`, bản dịch cũ có thể không còn đúng dù key vẫn còn. Pipeline nên lưu:
- `source_revision` hoặc hash.
- `translation_revision`, `translation_state`, `reviewed_at`.
- `last_context_change`.
- `release_branch`, `target_locales`, `owner`.
- `reason_for_not_applicable` nếu có.

Một bản dịch `translated` cho source revision trước có thể trở thành `needs_review` khi nghĩa đổi. Không chỉ so key tồn tại để kết luận đã dịch xong. Tránh tự động đánh dấu mọi bản dịch stale là missing nếu translator chưa xem; nhưng release gate phải biết trạng thái stale.

## 34. Locale fallback, app language override và user preference

Thiết bị có thể dùng locale `fr-CA`, app có ngôn ngữ override `vi-VN`, và backend profile có language preference `en`. Cần quyết định thứ tự ưu tiên rõ:
1. User chọn ngôn ngữ app trong settings (nếu app hỗ trợ).
2. Nếu chưa chọn, platform app-language/system locale theo policy.
3. Nếu không hỗ trợ, fallback về source locale đã công bố.
4. Nội dung theo hồ sơ/tài khoản chỉ override nếu sản phẩm nói rõ và cho user kiểm soát.

Android có cơ chế per-app language support trên các Android versions tương ứng; iOS có app-specific language settings qua hệ điều hành. App phải dùng locale resolution của platform hoặc một policy nhất quán, không tự đọc locale từ nhiều nguồn rồi mỗi màn hình chọn một kiểu.

Khi user đổi ngôn ngữ:
- Recreate/recompose/reload UI theo lifecycle phù hợp.
- Không xóa draft, session hoặc offline queue.
- Định dạng lại dữ liệu hiển thị, không sửa giá trị lưu trữ gốc.
- Notification đang xếp hàng cần có policy: dùng locale lúc tạo hay locale lúc gửi.
- Log aggregate locale/build changes nếu cần debug, không tạo language fingerprint.

## 35. Screenshot matrix và layout test coverage

Một screenshot suite nên cover:
- **Text states:** default, expanded pseudo, long real translation, empty, error, loading, disabled.
- **Device:** small phone, regular phone, large font, tablet/foldable, iPad.
- **Orientation/window:** portrait, landscape, split screen/resizable.
- **Theme:** light/dark/high contrast nếu app hỗ trợ.
- **Direction:** LTR, RTL, mixed bidi identifiers.
- **Accessibility:** default/Dynamic Type or font scale, bold text, screen reader focus.
- **OS:** min supported và latest supported, vì native text rendering/resource behavior thay đổi.

Không cần chụp mọi tổ hợp Cartesian nếu chi phí quá cao. Chọn pairwise/critical-path coverage và ghi rõ **những kết hợp chưa chạy**; P0/legal/financial screens cần test theo rủi ro riêng.

## 36. Pseudo runtime coverage: màn hình được mở mới có thể kiểm

Pseudo locale chỉ làm biến đổi resource strings đã qua localization system. Vì vậy:
- Một literal hard-coded có thể vẫn hiện tiếng Anh, rất hữu ích để phát hiện.
- Một string từ server có thể không đổi; cần kiểm API localization contract.
- Một dialog hiếm chỉ mở khi permission denied có thể chưa được test.
- A/B feature flag có thể ẩn màn hình khỏi screenshot suite.
- Deep links/notifications/shortcuts có thể đi vào screen khác đường navigation chính.
- Accessibility labels có thể không nằm trong screenshot nhưng vẫn còn tiếng source.
- Background notifications/widgets/extensions có resource catalog riêng.

Cần inventory **routes + states + entry points**, không chỉ danh sách screens trên Figma. Coverage report nên có `visited`, `not_visited`, `not_applicable` và lý do.

## 37. Runtime detection và fallback telemetry

Một số ứng dụng có thể ghi aggregate fallback events:
- `locale_requested`, `locale_resolved`, `fallback_source`, `resource_key_id`, `build`.
- `pseudo_locale_active` chỉ trong QA/dev.
- `missing_resource` nếu framework/app wrapper có thể phát hiện; không giả mọi runtime missing key đều sinh callback.
- `translation_state` không nên gửi toàn bộ string value.
- `screen_id` ổn định và không chứa nội dung cá nhân.

**Không log text người dùng nhìn thấy** hoặc nội dung dynamic chỉ để biết localization fallback. Nếu app không có instrumentation cho fallback, dùng static resource audit và runtime tests; ghi rõ giới hạn quan sát.

## 38. Offline localization và cập nhật resource

App có thể tải translation bundles hoặc nội dung server theo locale. Cần:
- Version/hash/signature của bundle, locale và source revision.
- Cache atomic update; nếu bundle mới lỗi, quay về bundle đã kiểm hoặc source locale an toàn.
- Không để một nửa màn hình dùng bundle cũ và nửa còn lại bundle mới.
- Giữ fallback khi offline; không yêu cầu mạng để render nút Save/Cancel.
- Không tải bundle từ URL không xác thực hoặc dùng translation text như code/HTML chưa sanitize.
- Locale bundle không được chứa secret, user data hoặc business records.
- Khi app offline, language change vẫn phải không phá drafts/outbox.
- Có rollback policy và observability aggregate, không thu locale preferences quá mức.

Nếu localization do backend quản lý, contract cần `bundle_version`, `locale_tag`, `min_app_version`, `content_revision`, `fallback_locale`, `signature` và expiry.

## 39. Pseudo generation: bảo vệ token và format sequence

Một pseudo-localizer tự xây cần token-aware parsing. Ví dụ:
- `Welcome, %1$s` → `⟦Wëëllçøømëë, %1$s⟧`.
- `Hello {userName}` → `⟦Hëëlløø {userName}⟧`.
- ICU `{count, plural, one {...} other {...}}` phải giữ cú pháp và biến, chỉ transform literal text ở các nhánh.
- HTML/XML tags, escaped entities, `\n`, `%%`, format specifiers và markup không bị thay.
- Source có thể chứa literal `[` hoặc `]`; delimiters pseudo nên không nhập nhằng với syntax thật.
- Unicode output phải hợp lệ và ổn định.
- RTL mode cần giữ mã định danh và placeholder đúng thứ tự logic, không đảo source string thủ công.

Không dùng một regex thay từng chữ trên file `.xcstrings`/XML/ICU tùy tiện. Nếu dùng script pseudo, parse format grammar/resource schema hoặc giới hạn input đã chuẩn hóa.

## 40. Release gate: missing strings và layout defects có severity khác nhau

| Severity | Ví dụ | Release action |
|---|---|---|
| **P0** | Bản dịch làm thay đổi số tiền, quyền, consent hoặc hành động pháp lý sai nghĩa; RTL làm lộ dữ liệu | Block locale/build, Security/Legal/Product review |
| **P1** | Chuỗi core task thiếu dịch, placeholder sai làm crash/hiển thị sai số, nút không thể bấm, RTL không thể điều hướng | Block locale/feature; fix + regression |
| **P2** | Text clipping ở màn hình phụ, fallback English ngoài scope chính, accessibility label chưa dịch | Release theo policy có owner/known issue hoặc block locale cụ thể |
| **P3** | Spacing, punctuation, terminology nhỏ chưa ảnh hưởng hiểu/hoàn thành task | Backlog có owner |

**Không nhất thiết block toàn app cho mọi locale chưa hỗ trợ**, nếu sản phẩm không tuyên bố hỗ trợ locale đó và fallback được thông báo đúng. Nhưng không được quảng cáo locale hoàn chỉnh khi resource thiếu. Một issue ở `fr-CA` có thể block `fr-CA` launch trong khi `en-US` tiếp tục, tùy release policy và tính năng.

## 41. Ma trận 80 ca kiểm thử pseudo-localization và string coverage

**PL-01 đến PL-80** là test design; chưa phải kết quả test trên project thật. Mỗi lần chạy phải ghi `testRunId`, build, platform/OS, locale, device/window, route/state, expected/actual và artifact. Chưa thực thi thì `NOT_RUN`.

| Mã | Điều kiện thử | Expected / oracle |
|---|---|---|
| **PL-01** | Android default `values/strings.xml` | Có source key inventory đầy đủ |
| **PL-02** | Android `en-XA` enabled | Chuỗi resource được pseudo hóa |
| **PL-03** | Android `ar-XB` enabled | RTL direction được kích hoạt đúng |
| **PL-04** | Android hard-coded `Text("Retry")` | Scanner hoặc pseudo runtime phát hiện |
| **PL-05** | Android XML `android:text` literal | Static lint cảnh báo |
| **PL-06** | Compose `stringResource` | Đọc đúng localized resource |
| **PL-07** | Compose `contentDescription` | Accessibility label đã localize |
| **PL-08** | Android plural `ticket_count` | Chọn plural category theo locale |
| **PL-09** | Android `%1$s` translated | Placeholder name/order/type giữ nguyên |
| **PL-10** | Android `%1$d` target thành `%1$s` | CI BLOCK type mismatch |
| **PL-11** | Android literal percent | Escaped/format đúng, không crash |
| **PL-12** | Android locale fallback | Fallback rõ, missing vẫn bị báo |
| **PL-13** | `values-fr-rCA` missing key | Resource parity phát hiện |
| **PL-14** | Key locale thừa/orphan | Báo owner, không tự xóa |
| **PL-15** | Duplicate resource key | Build/static check fail |
| **PL-16** | `tools:text` preview only | Classification đúng, tránh false positive |
| **PL-17** | Android notification title | Resource localized |
| **PL-18** | Android permission rationale | Resource localized, ngữ cảnh rõ |
| **PL-19** | Android app language override | Tất cả screens dùng cùng resolved locale |
| **PL-20** | Android đổi locale khi có draft PENDING | Không mất draft/outbox |
| **PL-21** | iOS `.xcstrings` source key | Catalog extraction có key/comment |
| **PL-22** | SwiftUI `Text("scan.title")` | Đúng localization-aware initializer |
| **PL-23** | Swift `let s = "scan.title"` | Scanner nhận diện plain String không localize |
| **PL-24** | `String(localized:)` | Resolved value theo locale |
| **PL-25** | iOS plural variation | Đúng category theo locale |
| **PL-26** | iOS XLIFF export/import | Keys/metadata được bảo toàn |
| **PL-27** | `.xcstrings` state `needs_review` | Release gate không coi translated |
| **PL-28** | iOS extension/widget target | Có localization coverage riêng |
| **PL-29** | InfoPlist usage description | Được dịch và đúng purpose |
| **PL-30** | iOS StoreKit review prompt | Không dùng thay feedback form |
| **PL-31** | Xcode Double-Length Pseudolanguage | Text expansion được áp dụng |
| **PL-32** | Xcode Right-to-Left Pseudolanguage | Layout direction RTL |
| **PL-33** | Pseudo locale trong release archive | Release configuration chặn |
| **PL-34** | `fr-CA` real locale | Native copy được kiểm, không pseudo |
| **PL-35** | `vi-VN` real locale | Dấu tiếng Việt và line height đúng |
| **PL-36** | `ar` real locale | Native Arabic translation reviewed |
| **PL-37** | Hardcoded user-visible literal | Static scan gắn đúng sink/API |
| **PL-38** | Log-only literal | Không bắt buộc translator |
| **PL-39** | Test fixture literal | `test_only`, không suppress rộng |
| **PL-40** | Server error code | Map code sang localized message |
| **PL-41** | `missing` translation | Không tính complete dù fallback |
| **PL-42** | `not_applicable` không rationale | CI BLOCK |
| **PL-43** | Source revision thay đổi | Target translation chuyển needs_review |
| **PL-44** | ICU plural/select placeholders | Syntax và variable preserved |
| **PL-45** | Placeholder reordered | Positional arguments render đúng |
| **PL-46** | Number locale `fr-CA` | Decimal/group formatting đúng |
| **PL-47** | Currency code CAD/USD/VND | Không suy currency từ locale |
| **PL-48** | Date format khác locale | Format theo locale/calendar |
| **PL-49** | User timezone khác locale | Không ép timezone theo language |
| **PL-50** | Count =0/1/2/5/21 | Plural categories đúng fixture/locale |
| **PL-51** | RTL `start/end` constraints | Leading/trailing semantic đúng |
| **PL-52** | RTL navigation/back arrow | Chỉ mirror icon theo meaning |
| **PL-53** | Brand/product logo ở RTL | Không mirror sai |
| **PL-54** | Arabic + `INV-2026-0042` | Bidi code đọc/hiển thị đúng |
| **PL-55** | Arabic + email/URL | Link không đảo/corrupt |
| **PL-56** | Parentheses/punctuation mixed bidi | Hiển thị và copy đúng |
| **PL-57** | Horizontal chart/timeline RTL | Direction theo product semantics |
| **PL-58** | Focus order RTL | VoiceOver/TalkBack logic đúng |
| **PL-59** | Pseudo string 40% longer | Không clip core controls |
| **PL-60** | Nút chứa icon + long text | Intrinsic sizing/wrap đúng |
| **PL-61** | Dialog 3 actions expanded | Không overlap/offscreen |
| **PL-62** | Tab/navigation labels expanded | Không cắt hoặc chồng |
| **PL-63** | Small phone + landscape | Layout responsive |
| **PL-64** | Tablet/foldable/iPad | Split/window sizing đúng |
| **PL-65** | Font scale/Dynamic Type max | Nội dung đọc được/scroll |
| **PL-66** | Combining marks/graphemes | Không cắt giữa cluster |
| **PL-67** | Emoji ZWJ sequence | Glyph và selection đúng |
| **PL-68** | Font fallback thiếu glyph | Có fallback, không tofu |
| **PL-69** | VoiceOver/TalkBack label | Không còn source language ngoài ý muốn |
| **PL-70** | Error announcement | Localized và được announce |
| **PL-71** | Accessibility icon-only action | Label/hint localized |
| **PL-72** | Dark mode/high contrast | Text contrast đạt chuẩn app |
| **PL-73** | Screenshot suite bỏ qua modal | Coverage báo not_visited |
| **PL-74** | Deep link mở screen hiếm | Localization vẫn đúng |
| **PL-75** | Offline translation bundle update | Atomic, fallback safe |
| **PL-76** | Bundle signature/hash sai | Reject, giữ bundle an toàn trước đó |
| **PL-77** | Dynamic content từ server | Locale contract/fallback rõ |
| **PL-78** | User-generated text | Không pseudo/translate âm thầm |
| **PL-79** | CI report có missing/placeholder/layout findings | Release gate BLOCK đúng scope |
| **PL-80** | Pseudo locale bị đưa vào production | Release BLOCK |

### Trạng thái test

- `NOT_RUN`: mới có test design, không có run thực.
- `PASS`: test thực thi trên build/device/locale cụ thể, expected/actual và artifact có thể xem lại.
- `FAIL`: actual sai expected.
- `BLOCK`: lỗi làm release locale/feature không an toàn, ví dụ số tiền/consent sai nghĩa hoặc placeholder crash.
- `N/A`: có rationale và approval, ví dụ một feature không tồn tại trên target platform.
- `INSUFFICIENT_EVIDENCE`: không có device, translation state, native speaker hoặc artifact cần thiết.

Không đánh dấu PL-01..80 `PASS` chỉ vì pseudo build được tạo hoặc static scan exit code 0.




## 42. Fixture thực hành PL-09: 120 keys trên hai nền tảng và bốn locale

### 42.1. Bối cảnh và hợp đồng đo

Ứng dụng mô phỏng **Phiếu hiện trường** có Android và iOS, source locale `en-US`, ba locale mục tiêu:
- `fr-CA`: French (Canada).
- `vi-VN`: Vietnamese (Vietnam).
- `ar`: Arabic (locale thật, RTL).
- Pseudo test riêng: Android `en-XA`/`ar-XB`, iOS Xcode Double-Length/Right-to-Left Pseudolanguage.

Build fixture: Android `versionCode=72010`, iOS `CFBundleShortVersionString=7.2.0`, `CFBundleVersion=72011`. Mỗi platform có **120 source keys** cho tập feature tương đương. `en-US` có120/120 source keys. Không giả pseudo locale là một locale được hỗ trợ phát hành.

Mỗi cặp **platform × target locale × source key** là một **translation entry**. Có `2 platform ×3 target locales ×120 keys=720` entries cần kiểm.

### 42.2. Resource parity theo platform

**Android:**

| Locale | Source keys | Translation values present | Missing | `needs_review` trong số present | Approved |
|---|---:|---:|---:|---:|---:|
| `fr-CA` | 120 | **114** | **6** | **2** | **112** |
| `vi-VN` | 120 | **118** | **2** | **1** | **117** |
| `ar` | 120 | **112** | **8** | **3** | **109** |
| **Tổng** | **360** | **344** | **16** | **6** | **338** |

**iOS:**

| Locale | Source keys | Translation values present | Missing | `needs_review` trong số present | Approved |
|---|---:|---:|---:|---:|---:|
| `fr-CA` | 120 | **115** | **5** | **1** | **114** |
| `vi-VN` | 120 | **119** | **1** | **2** | **117** |
| `ar` | 120 | **110** | **10** | **3** | **107** |
| **Tổng** | **360** | **344** | **16** | **6** | **338** |

**Đối soát chung:** `720 total entries = 32 missing +12 needs_review +676 approved`. Approved coverage `676/720×100≈93,889%`. Tỷ lệ này là **resource-entry approval coverage** trong fixture, không phải tỷ lệ màn hình dịch, người dùng được phục vụ hay chất lượng ngôn ngữ.

Trong **12 entries `needs_review`**, có **3 placeholder type/order mismatches**; 9 entry còn lại đang chờ native/context review. Các mismatch nằm trong tập present, không cộng thêm vào 32 missing.

### 42.3. Static scan 18 findings và cách phân loại

Scanner trên cả hai source trees trả **18 findings**:

| Classification | Count | Ví dụ |
|---|---:|---|
| `USER_VISIBLE_CONFIRMED` | **7** | `"Continue"`, `"Try again"`, `"Drafts"`, `"No results"`, `"Scan"`, `"Upload complete"`, `"Help"` |
| `LOG_ONLY` | **5** | Debug log category/trace text, không hiển thị UI |
| `TEST_ONLY` | **3** | Unit/UI test fixtures |
| `FALSE_POSITIVE` | **3** | API identifier, enum label, generated key |
| **Tổng** | **18** | 7 cần extract/localize; 11 không phải user-visible translation defect |

Bảy confirmed UI strings nằm ở button, error, tab, empty state, accessibility label, notification và menu. Pseudo locale **không biến đổi** chúng vì chúng chưa đi qua localization API; đây là bằng chứng static scan và runtime pseudo test bổ sung nhau.

### 42.4. Runtime pseudo localization và screenshot findings

- **Android `en-XA`:** mở **12 critical screens**, 9 pass, 3 fail:
  1. Scan toolbar title clipped.
  2. Primary submit button clipped ở font scale mặc định.
  3. Dialog hai action overlap khi chuỗi mở rộng.
- **Android `ar-XB`:** kiểm **10 critical screens**, 7 pass, 3 fail:
  1. Back arrow không đổi theo semantic direction.
  2. Invoice code `INV-2026-0042` bị bidi hiển thị khó đọc.
  3. Bottom-sheet action alignment sai.
- **iOS Xcode pseudo languages:** cùng tập 12 screen expansion và 10 screen RTL; fixture có cùng ba nhóm issue để so sánh UI parity, nhưng từng finding có artifact/build riêng.
- **Accessibility:** 8 components được kiểm, 6 pass, 2 fail:
  1. Scan button VoiceOver/TalkBack label còn English hard-coded.
  2. Validation error announcement không theo thứ tự focus mong muốn.

Pseudo runtime không thể chứng minh bản dịch `fr-CA`, `vi-VN`, `ar` thật tự nhiên; native-language review là bước riêng.

### 42.5. Release gate của fixture

| Finding | Số lượng | Phân loại |
|---|---:|---|
| Missing translation entries | **32** | `P1/P2` theo locale và màn hình |
| Present entries chờ review | **12** | Trong đó 3 placeholder mismatch cần chặn |
| Confirmed hard-coded UI literals | **7** | `P1` nếu nằm trên core path |
| Pseudo expansion failures | **3** | `P1` vì CTA/dialog không dùng được |
| RTL layout/bidi failures | **3** | `P1` cho locale RTL |
| Accessibility failures | **2** | `P1/P2` theo task impact |

Không cộng những nhóm trên thành “59 bugs” nếu có thể cùng key/screen overlap; đây là **findings ở các grain khác nhau**. Build chưa đạt release gate cho locale mục tiêu. Có thể phát hành locale đã đủ điều kiện theo policy, nhưng phải xác định supported-locale scope và chặn đúng feature/locale có lỗi. Fixture **không** khẳng định build đã được phát hành.

### 42.6. Dữ kiện để tự tính

- Android `fr-CA` present114, missing6, review2; `vi-VN` present118, missing2, review1; `ar` present112, missing8, review3.
- iOS `fr-CA` present115, missing5, review1; `vi-VN` present119, missing1, review2; `ar` present110, missing10, review3.
- 7/18 static findings là user-visible; 11 còn lại là log/test/false-positive.
- Android `en-XA` 9/12 screens pass; `ar-XB` 7/10 pass.
- Accessibility 6/8 components pass.
- Có 3 placeholder mismatches nằm trong 12 `needs_review`.
- Target locale entry denominator là **720**, không gồm source `en-US` và không gồm pseudo locales.
- `as_of=15/12/2026 15:00 UTC+7`; không có dữ liệu mới sau mốc này.

### 42.7. Điều không thể kết luận từ fixture

Không suy:
1. `676/720` approved entries nghĩa là **93,889% người dùng** có trải nghiệm dịch hoàn chỉnh.
2. `18 static findings` đều là 18 lỗi dịch.
3. `7 hard-coded literals` là 7 unique screens hoặc 7 users bị ảnh hưởng.
4. Pseudo `en-XA` pass nghĩa bản dịch tiếng Pháp/Việt/Ả Rập đã đúng.
5. `ar-XB` pass nghĩa mọi Arabic typography/voice/accessibility đều đúng.
6. Một locale có tỷ lệ coverage cao hơn tự động ưu tiên release hơn locale khác; phải xét feature impact, supported promise và blocker severity.
7. Build B72010/72011 đã được phát hành hoặc đã qua native-speaker review.

Kết luận đúng là: **release gate chưa PASS**; cần sửa/duyệt các entries và UI findings trong scope trước khi tuyên locale tương ứng sẵn sàng.

## 43. Timeline T0–T23 của PL-09

Tất cả mốc trong fixture thuộc tháng12/2026, UTC+7. Đây là lịch xử lý **đề xuất/quan sát mô phỏng**, không chứng minh một build production đã được phát.

| Mốc | Ngày giờ | Công việc / evidence |
|---|---|---|
| **T0** | **01/12 09:00** | Product khóa source inventory120 keys cho `en-US`, scope Android/iOS và locale mục tiêu. |
| **T1** | **02/12 10:00** | Developer xác định owners, context comments và key naming; tách app strings khỏi API/log/test IDs. |
| **T2** | **03/12 09:00** | Resource parity Android: 16 missing entries,6 `needs_review`; iOS16 missing,6 `needs_review`. |
| **T3** | **04/12 11:00** | Placeholder contract phát hiện3 type/order mismatches nằm trong tập `needs_review`. |
| **T4** | **05/12 09:00** | Static scan ghi18 findings:7 user-visible,5 log-only,3 test-only,3 false positives. |
| **T5** | **06/12 10:00** | Android `en-XA` kiểm12 critical screens:9 pass,3 expansion failures. |
| **T6** | **07/12 10:00** | Android `ar-XB` kiểm10 screens:7 pass,3 RTL/bidi failures. |
| **T7** | **08/12 09:00** | Xcode Double-Length/RTL pseudo test trên iOS cùng scope; lưu artifact/build riêng. |
| **T8** | **09/12 13:00** | Translator nhận context/screenshots/source revision cho `fr-CA`, `vi-VN`, `ar`; chưa coi bản nháp là approved. |
| **T9** | **10/12 09:00** | Candidate Android B72010 và iOS B72011 được tạo cho localization QA; không suy đã phát Store. |
| **T10** | **10/12 13:00** | Android Compose/XML scan, notifications và permission strings được rà soát; 7 hard-coded UI literals vẫn là blockers. |
| **T11** | **11/12 09:00** | iOS String Catalog/InfoPlist/extensions scan; kiểm `String(localized:)` và SwiftUI extraction. |
| **T12** | **11/12 13:00** | Accessibility suite:8 components,6 pass,2 fail (label English, validation announcement order). |
| **T13** | **12/12 09:00** | Native pseudo screenshot matrix xác nhận toolbar, CTA và dialog expansion failures. |
| **T14** | **12/12 11:00** | RTL review xác nhận back arrow, invoice code và bottom-sheet alignment cần sửa. |
| **T15** | **12/12 13:00** | Release gate tổng hợp720 target entries:32 missing,12 needs review,676 approved; coverage93,889%. |
| **T16** | **13/12 09:00** | Localization owner nhận32 missing keys theo locale/platform; gán owner/ETA, không tự fallback giả là complete. |
| **T17** | **13/12 13:00** | Android/iOS developers trích xuất7 literals user-visible; logs/tests/false positives giữ đúng classification. |
| **T18** | **14/12 09:00** | UI team sửa layout theo constraints/semantic direction; chưa được đánh dấu pass khi chưa có rerun artifact. |
| **T19** | **14/12 13:00** | Native reviewer rà12 `needs_review`, đặc biệt3 placeholder mismatches và legal/financial text nếu có. |
| **T20** | **15/12 09:00** | CI chạy lại parity, lint và pseudo suite trên candidate; chỉ nhận report theo đúng build/locale. |
| **T21** | **15/12 11:00** | QA kiểm lại small phone/tablet/font scale, RTL, mixed bidi và accessibility trên supported OS. |
| **T22** | **15/12 13:00** | Release manager đánh giá blockers theo locale/feature; không gộp findings khác grain thành một số lỗi giả. |
| **T23** | **15/12 15:00** | Snapshot `PL-09`:32 missing,12 needs review,7 hard-coded UI,3 expansion,3 RTL,2 accessibility findings; **release gate chưa PASS**. |

### Diễn giải as-of

- `676/720` là approved translation entries tại snapshot, không phải user coverage.
- Static scan18 findings được phân loại; chỉ7 là user-visible literals.
- Pseudo screenshot defects và translation completeness là hai tập kiểm khác nhau, có thể cùng một màn hình.
- Các fix ở T18 là kế hoạch xử lý; nếu chưa có rerun, status vẫn `NOT_RUN`/`FAIL` theo evidence.
- Không có căn cứ tuyên Android/iOS build đã được phát hành, hay mọi locale đã native-speaker approved.

## 44. Bài thực hành: 40 câu hỏi về pseudo-localization và missing strings

**Hướng dẫn:** Chỉ dùng dữ kiện PL-09 tại mục42–43 và định nghĩa ở các mục trước. Ghi rõ **platform, locale, source key, denominator, test build và `as_of`**. Mục45 có lời giải để tự đối chiếu.

### A. Khái niệm và phát hiện strings (câu 1–10)

1. Pseudo-localization là gì và không phải là gì? Nêu ba phép biến đổi thường dùng.
2. Phân biệt `en-XA`, `ar-XB` và một bản dịch `ar` thật.
3. Vì sao một literal hard-coded có thể vẫn hiện English khi app chạy `en-XA`?
4. Kể ít nhất sáu nhóm string user-visible dễ bị bỏ sót khi scan.
5. Nêu bốn loại string literal thường không cần dịch và lý do.
6. Vì sao regex tìm mọi `"..."` không đủ để phân loại missing strings?
7. Resource parity nên so những gì ngoài key tồn tại?
8. Phân biệt `missing`, `needs_review`, `not_applicable`, `intentionally_shared` và `fallback_used`.
9. Tại sao fallback English không chứng minh locale hoàn chỉnh?
10. Nêu khác nhau giữa `source_revision` và `translation_revision`.

### B. Android/iOS, plural, placeholders và formatting (câu 11–20)

11. Android `values/strings.xml` và `values-fr-rCA` có vai trò gì? Vì sao default resource phải đầy đủ?
12. Viết ví dụ Compose đọc `scan.title` và accessibility label từ resource.
13. Vì sao `Text("scan.title")` và `let s = "scan.title"` có thể khác localization behavior trong Swift?
14. String Catalog `.xcstrings` cần context/comment và state vì sao?
15. Giải thích `%1$s`, `%1$d`, `%1$.1f`; target đổi type phải xử lý thế nào?
16. Vì sao `"$count ticket(s)"` không đúng cho mọi locale? Android/iOS nên dùng cơ chế nào?
17. Nêu ví dụ một câu bị sai ngữ pháp nếu nối các mảnh theo thứ tự English.
18. Tại sao không dùng `1,234.50` cho tất cả locale hoặc tự suy CAD từ `fr-CA`?
19. Phân biệt `Locale` với `TimeZone` và nêu một trường hợp app tiếng Việt ở múi giờ Canada.
20. Khi app đổi language override, cần bảo toàn dữ liệu nào và cập nhật UI ra sao?

### C. Pseudo, RTL, Unicode và accessibility (câu 21–30)

21. Pseudo `en-XA` mở rộng text giúp phát hiện loại lỗi nào? Nêu ba UI controls dễ lỗi.
22. Pseudo RTL `ar-XB` giúp phát hiện điều gì? Vì sao không lật mọi icon/ảnh?
23. Nêu quy tắc `start/end` Android và `leading/trailing` SwiftUI.
24. Một Arabic string có mã `INV-2026-0042`, email và số tiền; cần kiểm những lỗi bidi nào?
25. Vì sao không đảo string bằng code hoặc chèn LRM/RLM/FSI/PDI tùy tiện?
26. Phân biệt UTF-8 byte, UTF-16 code unit và grapheme cluster; lỗi nào xảy ra khi cắt chuỗi sai?
27. Nêu ít nhất năm accessibility checks cần thực hiện cho mỗi locale.
28. Vì sao pseudo pass không thay native-speaker review và VoiceOver/TalkBack test?
29. Khi notification/widget/email có text, vì sao không chỉ kiểm app screens?
30. Fallback telemetry nên ghi trường nào và trường nào không được gửi?

### D. Tính fixture PL-09 và quyết định release (câu 31–40)

31. Tính tổng missing entries Android, iOS và combined; tính tổng `needs_review` và approved.
32. Tính approved translation coverage `676/720`; giải thích tại sao không là user coverage.
33. Static scan18 findings chia thành những nhóm nào? Có bao nhiêu cần extract/localize?
34. Tính pseudo `en-XA` pass rate 9/12 và RTL `ar-XB` pass rate 7/10.
35. Tính accessibility pass rate 6/8 và nêu hai failure.
36. Vì sao không cộng32 missing+12 needs_review+7 hard-coded+3 expansion+3 RTL+2 a11y thành “59 lỗi độc lập”?
37. Những findings nào nên là P0/P1 và khi nào chỉ block một locale?
38. Nếu target locale `fr-CA` có fallback English nhưng sản phẩm quảng cáo hỗ trợ tiếng Pháp, release manager cần quyết định gì?
39. Lập một CI gate tối thiểu có source scan, resource parity, placeholder/plural, pseudo, RTL, accessibility và native review.
40. Tại T23, kết luận nào được phép và những điều gì vẫn `UNKNOWN`?

### Bài nộp tối thiểu

- Bảng locale × platform với `source keys`, `present`, `missing`, `needs_review`, `approved`.
- Phân loại 18 static findings, giải thích7 user-visible và11 không phải translation defects.
- Report pseudo expansion/RTL/accessibility có build, screen, expected/actual và artifact.
- Ít nhất16 mã PL-xx được chọn để chạy, các case chưa chạy ghi `NOT_RUN`.
- Một ví dụ placeholder mismatch, một plural và một mixed-bidi case.
- Release memo nêu scope locale/feature bị block, owners, fix/retest evidence và `as_of`.

## 45. Đáp án tự đối chiếu: tính đúng resource coverage và không phóng đại QA

<details>
<summary>Mở đáp án 40 câu PL-09 sau khi tự làm</summary>

### 45.1. Khái niệm và detection (câu 1–10)

**1.** Pseudo-localization là tạo chuỗi giả có dấu, mở rộng hoặc mô phỏng RTL để test khả năng chịu locale. Nó **không** là bản dịch thật, không đánh giá văn hóa/thuật ngữ. Ba phép thường dùng: accented substitution, expansion và delimiters; token preservation là điều kiện quan trọng.

**2.** `en-XA` là pseudo English có dấu/độ dài mở rộng; `ar-XB` là pseudo RTL để kiểm direction/bidi; `ar` là locale Arabic thật với nội dung do translator/native reviewer duyệt. Không dùng `ar-XB` làm bản dịch Arabic phát hành.

**3.** Hard-coded literal không qua resource/catalog localization pipeline, vì vậy pseudo locale không biến đổi nó; đây là một dấu hiệu tốt để tìm literal còn sót.

**4.** Ví dụ: buttons/labels, dialogs/alerts, empty/loading/error states, notifications, permission rationale, accessibility labels/hints, widgets/extensions, shortcuts/settings/InfoPlist, onboarding/tutorial artwork.

**5.** API endpoints/JSON keys, analytics IDs, database columns, enum/internal state và test fixtures thường không phải text hiển thị. Phải phân loại theo sink/visibility; debug UI mà user thấy vẫn cần dịch.

**6.** Regex không hiểu AST/sink API, interpolation, generated resources, Compose helpers, SwiftUI overload, XML preview `tools:text`, logs và tests; dễ false positives/negatives. Dùng AST/IDE lint + review thủ công.

**7.** Key parity, placeholder names/count/types/order, plural/select categories, state, source revision, orphan/duplicate keys, locale tag chuẩn, platform/feature applicability và translation context.

**8.**
- `missing`: chưa có value.
- `needs_review`: có value nhưng chưa được duyệt hoặc source context đổi.
- `not_applicable`: không áp dụng, cần rationale.
- `intentionally_shared`: đã duyệt giữ nguyên brand/technical token.
- `fallback_used`: runtime dùng fallback source, là event/outcome chứ không phải trạng thái bản dịch.

**9.** Fallback có thể khiến app vẫn render English nhưng target locale thiếu resource. Nếu product nói hỗ trợ locale, phải có value đã duyệt; không tính fallback là complete.

**10.** `source_revision` là phiên bản/ngữ nghĩa source text; `translation_revision` là phiên bản bản dịch. Source đổi có thể làm target translation stale dù key vẫn còn.

### 45.2. Android/iOS, placeholders, plurals, formatting (câu 11–20)

**11.** `values/strings.xml` là default resources; `values-fr-rCA` là locale-specific override. Default cần đầy đủ để fallback và locale resolution có source an toàn; missing target vẫn phải được parity checker báo.

**12.** Ví dụ:

~~~kotlin
Text(stringResource(R.string.scan_title))
IconButton(onClick = onScan) {
    Icon(
        imageVector = Icons.Default.CameraAlt,
        contentDescription = stringResource(R.string.scan_action)
    )
}
~~~

Label screen reader cũng lấy từ resource; icon trang trí không cần đọc thì có thể `null` theo semantics.

**13.** SwiftUI `Text("scan.title")` có overload nhận `LocalizedStringKey` và tham gia extraction; `let s = "scan.title"` là `String` thường. Khi chuyển qua helper/API, cần dùng `String(localized:)` hoặc localization-aware resource đúng kiểu.

**14.** `.xcstrings` context/comment giải thích mục đích, grammatical role, placeholder và screen. State giúp pipeline biết translated/needs review; key tồn tại nhưng stale/unchecked không phải release-ready.

**15.** `%1$s` string, `%1$d` integer, `%1$.1f` floating point với một chữ số thập phân. Target đổi `%1$d` thành `%1$s` là type mismatch; CI phải block và yêu cầu sửa với translator/developer, không tự cast/đổi dữ liệu.

**16.** Plural category phụ thuộc ngôn ngữ/CLDR; `ticket(s)` chỉ là workaround tiếng Anh. Android dùng `plurals`/`pluralStringResource`; iOS String Catalog/format variations phù hợp. Test nhiều counts và locale thật.

**17.** Ví dụ “{user} has {count} messages” có thể phải đổi thứ tự từ, biến tố hoặc vị trí count ở locale khác. Ghép `user + has + count + messages` không cho translator đổi toàn câu tự do.

**18.** Decimal/group separators và currency symbol/position khác theo locale. Dùng locale-aware Number/FormatStyle; currency lấy từ transaction currency code (CAD/USD/VND), không suy từ `fr-CA`.

**19.** Locale định dạng ngôn ngữ/số/ngày; TimeZone chuyển instant sang local clock. Ví dụ user dùng UI `vi-VN` nhưng đang ở Toronto, app vẫn giữ timezone `America/Toronto` nếu đó là user setting/ngữ cảnh nghiệp vụ.

**20.** Recompose/recreate/reload các screens, notifications theo policy, định dạng lại display; giữ drafts, DB, auth/session và offline outbox nguyên vẹn. Không thay raw stored values khi đổi locale.

### 45.3. Pseudo, RTL, Unicode và accessibility (câu 21–30)

**21.** `en-XA` expansion phát hiện clipping, overlap, button width cố định, dialog/action layout, navigation/tab title, multiline/wrapping. Cần test small screen và font scaling.

**22.** `ar-XB` mô phỏng direction RTL, phát hiện left/right constraints, navigation/back arrow, focus order và mixed bidi. Không lật logo, ảnh, play icon hay symbol có semantics không phụ thuộc hướng.

**23.** Android dùng `paddingStart/paddingEnd`, `layoutDirection`, Compose `Arrangement.Start/Alignment.Start`; SwiftUI dùng `leading/trailing`, `Environment(\.layoutDirection)`. Không hardcode left/right cho logical UI.

**24.** Kiểm thứ tự mã `INV-2026-0042`, email/URL, số tiền và currency, dấu ngoặc/punctuation, copy/paste, selection, screen-reader pronunciation. Mã định danh có thể cần vùng LTR rõ nhưng vẫn giữ logical value.

**25.** Bidi algorithm xử lý hướng text theo Unicode; đảo string sẽ phá ID/email và ký tự kết hợp. LRM/RLM/FSI/PDI có thể thay copy/accessibility và nên dùng API/isolation đúng trường hợp, không chèn mù.

**26.** UTF-8 bytes là đơn vị encoding; UTF-16 code units là đơn vị code unit; grapheme cluster là đơn vị người đọc cảm nhận như một ký tự. Cắt sai có thể tách surrogate pair, dấu kết hợp hoặc emoji ZWJ.

**27.** Tối thiểu: label/hint localized, focus order, announcements, Dynamic Type/font scaling, contrast, touch target, switch access, language/pronunciation và tránh đọc lặp icon decoration.

**28.** Pseudo chỉ test biến đổi layout/resource, không kiểm ngữ pháp/tone/thuật ngữ và không mô phỏng đầy đủ accessibility language. Cần native-speaker và VoiceOver/TalkBack trên bản dịch thật.

**29.** Notification, widget, extension, email và Store artwork có resource/source pipelines riêng, có thể không nằm trong app screen navigation. Cần inventory entry points và owner riêng.

**30.** Có thể ghi `locale_requested`, `locale_resolved`, `fallback_source`, `resource_key_id`, `build`, `screen_id` ở dạng aggregate. Không gửi raw user text, token, account ID, precise location hoặc toàn bộ content chỉ để debug locale.

### 45.4. Tính PL-09 (câu 31–40)

**31.** Android missing `6+2+8=**16**`; iOS missing `5+1+10=**16**`; combined **32**. `needs_review` Android `2+1+3=6`, iOS `1+2+3=6`, tổng **12**. Approved `720−32−12=**676**`.

**32.**
\[
676/720\times100=\mathbf{93,888\ldots\%\approx93,889\%}.
\]
Đây là tỷ lệ **approved resource entries** trên platform-locale-target combinations, không là user coverage, screen coverage hay quality score. User còn có thể gặp hard-coded strings/layout defects.

**33.** 18 findings = **7 user-visible +5 log-only +3 test-only +3 false-positive**. Chỉ7 cần extract/localize. 11 remaining được phân loại không phải translation defects; không xóa rule tổng thể để suppress.

**34.** `en-XA`: `9/12=**75%**` pass, `3/12=25%` fail. `ar-XB`: `7/10=**70%**` pass, `3/10=30%` fail.

**35.** Accessibility `6/8=**75%**` pass, `2/8=25%` fail: button label còn English và validation announcement order. Đây là component checks, không phải toàn app accessibility conformance.

**36.** Các findings ở nhiều grain: missing **resource entries**, hardcoded **source literals**, expansion/RTL **screen snapshots**, accessibility **components**. Có thể trùng cùng screen/key. Không cộng thành số defect độc lập nếu không có cross-reference/dedup.

**37.** P0 nếu bản dịch làm sai số tiền, consent, quyền hoặc làm lộ dữ liệu; P1 nếu core task không thể hoàn thành, placeholder crash, RTL navigation fail; P2/P3 theo impact. Có thể block riêng locale/feature nếu release policy cho phép, không nhất thiết block tất cả locales.

**38.** Nếu product tuyên hỗ trợ `fr-CA`, English fallback không đủ. Cần block `fr-CA` scope hoặc gỡ supported claim/ẩn locale rõ ràng; giao owner dịch/review, fix UI/placeholder và rerun parity/pseudo/native QA. Không gọi locale complete.

**39.** CI gate:
1. AST/source scan user-visible literals.
2. Resource/catalog parity + key states.
3. Placeholder/plural type checks.
4. Android lint + Xcode extraction/catalog validation.
5. `en-XA`/Double-Length expansion screenshots.
6. `ar-XB`/RTL mixed bidi.
7. Accessibility labels/announcements/Dynamic Type.
8. Real locale/native-speaker approval.
9. Release manifest có build/locale/as-of/artifacts.
10. Block P0/P1; chỉ waive P2/P3 có owner/rationale/expiry.

**40.** T23 chỉ xác minh snapshot có32 missing,12 needs review,7 hardcoded user-visible,3 expansion,3 RTL,2 accessibility findings và release gate **chưa PASS**. `UNKNOWN`: chất lượng ngữ nghĩa bản dịch chưa review, các fix chưa rerun, user coverage, mọi combinations/device sizes, việc build được phát hành hay không. Không được tuyên các locale đã sẵn sàng.

### 45.5. Bảng đáp số fixture

| Metric | Kết quả | Grain |
|---|---:|---|
| Target translation entries | **720** | platform × locale × key |
| Missing | **32** | resource entries |
| Needs review | **12** | present entries |
| Approved | **676 (93,889%)** | approved resource entries |
| Static scan findings | **18** | source findings |
| User-visible hardcoded | **7** | literals |
| en-XA screens | **9/12 pass** | screens |
| ar-XB screens | **7/10 pass** | screens |
| Accessibility | **6/8 pass** | components |
| Release gate | **NOT PASS** | candidate build/locale scope |

</details>




## 46. Kotlin: pseudo-localizer minh họa có giữ format tokens

Đoạn code chỉ hỗ trợ **positional printf placeholders, named placeholders, XML tags, escaped newline và `%%`**. Mức expansion là một intensity thô theo từng nguyên âm, không bảo đảm chính xác một tỷ lệ phần trăm cho mọi chuỗi. Nó không parse đầy đủ ICU MessageFormat, XML/HTML semantics hoặc `.xcstrings`; không dùng làm công cụ production trên file catalog phức tạp.

~~~kotlin
private val protectedToken = Regex(
    """(%\d+${'$'}[-#+ 0,(<]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z_][A-Za-z0-9_]*\}|<[^>]+>|\\[nrt]|%%)"""
)

private val accentMap = mapOf(
    'a' to 'å', 'e' to 'ë', 'i' to 'ï', 'o' to 'ø',
    'u' to 'ü', 'A' to 'Å', 'E' to 'Ë', 'I' to 'Ï',
    'O' to 'Ø', 'U' to 'Ü', 's' to 'š', 'S' to 'Š',
    'c' to 'ç', 'C' to 'Ç', 'n' to 'ñ', 'N' to 'Ñ'
)

fun pseudoizeSimple(source: String, expansionPercent: Int = 35): String {
    require(expansionPercent in 0..100)

    val out = StringBuilder("⟦")
    var cursor = 0

    fun transform(segment: String): String {
        val mapped = buildString {
            for (ch in segment) append(accentMap[ch] ?: ch)
        }
        // Expand vowels only; preserve whitespace/punctuation.
        val repeats = expansionPercent / 25
        return buildString {
            for (ch in mapped) {
                append(ch)
                if (ch.lowercaseChar() in setOf('å', 'ë', 'ï', 'ø', 'ü')) {
                    repeat(repeats) { append(ch) }
                }
            }
        }
    }

    protectedToken.findAll(source).forEach { match ->
        out.append(transform(source.substring(cursor, match.range.first)))
        out.append(match.value) // preserve token exactly
        cursor = match.range.last + 1
    }
    out.append(transform(source.substring(cursor)))
    out.append("⟧")
    return out.toString()
}
~~~

Ví dụ:

~~~kotlin
val result = pseudoizeSimple("Welcome, %1\$s")
check(result.contains("%1\$s"))
check(result.startsWith("⟦") && result.endsWith("⟧"))
~~~

**Giới hạn bắt buộc:** regex không hiểu nested ICU plural/select như `{count, plural, one {...} other {...}}`; token trên chỉ bảo vệ named placeholders đơn giản. Muốn pseudo hóa ICU, parse grammar đầy đủ và chỉ transform literal segments. Cần xử lý escaped `%%`, `%n$s`, markup, entities, newline và token lồng nhau theo format thực của app.

## 47. Kotlin/JUnit: kiểm pseudo token, parity và release gate

~~~kotlin
import org.junit.Assert.*
import org.junit.Test

class PseudoLocalizationTest {
    @Test fun preservesPrintfPlaceholder() {
        val output = pseudoizeSimple("Welcome, %1\$s")
        assertTrue(output.contains("%1\$s"))
    }

    @Test fun preservesNamedPlaceholder() {
        val output = pseudoizeSimple("Hello {userName}")
        assertTrue(output.contains("{userName}"))
    }

    @Test fun addsVisiblePseudoDelimiters() {
        val output = pseudoizeSimple("Save")
        assertTrue(output.startsWith("⟦"))
        assertTrue(output.endsWith("⟧"))
        assertNotEquals("Save", output)
    }

    @Test fun preservesMarkupToken() {
        val output = pseudoizeSimple("Open <b>draft</b>")
        assertTrue(output.contains("<b>"))
        assertTrue(output.contains("</b>"))
    }

    @Test fun rejectsUnsupportedExpansionRange() {
        try {
            pseudoizeSimple("Save", 150)
            fail("Expansion outside supported range must fail")
        } catch (_: IllegalArgumentException) {
            // expected
        }
    }

    @Test fun resourceCountsReconcile() {
        val androidMissing = 6 + 2 + 8
        val iosMissing = 5 + 1 + 10
        val needsReview = 6 + 6
        val approved = 720 - androidMissing - iosMissing - needsReview
        assertEquals(16, androidMissing)
        assertEquals(16, iosMissing)
        assertEquals(12, needsReview)
        assertEquals(676, approved)
    }

    @Test fun hardcodedFindingsAreClassified() {
        val findings = listOf(7, 5, 3, 3)
        assertEquals(18, findings.sum())
        assertEquals(7, findings.first())
    }

    @Test fun pseudoAndAccessibilityRatesAreNotMerged() {
        assertEquals(75.0, 9.0 / 12.0 * 100, 0.0001)
        assertEquals(70.0, 7.0 / 10.0 * 100, 0.0001)
        assertEquals(75.0, 6.0 / 8.0 * 100, 0.0001)
    }
}
~~~

**Đây là code minh họa, chưa chạy Gradle/JUnit trong repository.** Nó không chứng minh Android Lint, Xcode String Catalog, pseudo locale OS, screenshot tests hay native-speaker review đã PASS.

## 48. Swift: sử dụng localized key và format theo locale

~~~swift
import SwiftUI
import Foundation

struct LocalizedScanHeader: View {
    let count: Int

    var body: some View {
        VStack(alignment: .leading) {
            Text("scan.title")
            Text("tickets.count \(count, format: .number)")
        }
    }
}

func localizedCurrency(
    _ amount: Decimal,
    currencyCode: String,
    locale: Locale
) -> String {
    amount.formatted(
        .currency(code: currencyCode).locale(locale)
    )
}

func localizedDate(
    _ date: Date,
    locale: Locale,
    timeZone: TimeZone
) -> String {
    date.formatted(
        Date.FormatStyle(
            date: .long,
            time: .short,
            locale: locale,
            timeZone: timeZone
        )
    )
}
~~~

`Text("scan.title")` và string interpolation trong SwiftUI cần được xử lý theo localization-aware APIs/String Catalog extraction. Với helper trả `String`, dùng `String(localized:)` hoặc API tương ứng để key được resolve. `currencyCode` là currency của giao dịch; không suy từ `locale`. `timeZone` là tham số độc lập.

Accessibility label:

~~~swift
Button(action: startScan) {
    Image(systemName: "camera")
}
.accessibilityLabel(Text("scan.action.start"))
.accessibilityHint(Text("scan.action.start.hint"))
~~~

Không để accessibility label trống chỉ vì icon nhìn thấy được; ngược lại, không đọc lặp nếu button đã có label rõ. Cần kiểm VoiceOver thật với bản dịch.

## 49. SQL: resource inventory, translation parity và findings theo locale

Ví dụ PostgreSQL-like trên bảng inventory đã chuẩn hóa; raw source files và generated catalog vẫn thuộc toolchain native.

~~~sql
CREATE TABLE localization_entry (
    platform           VARCHAR(16) NOT NULL,
    locale_tag         VARCHAR(20) NOT NULL,
    resource_key       VARCHAR(160) NOT NULL,
    source_revision    VARCHAR(80) NOT NULL,
    translation_state  VARCHAR(24) NOT NULL,
    placeholder_hash  VARCHAR(80) NOT NULL,
    is_user_visible    BOOLEAN NOT NULL,
    build_id            VARCHAR(40) NOT NULL,
    PRIMARY KEY (
        platform, locale_tag, resource_key, build_id
    )
);

-- Count approved/missing/review entries per platform and locale.
SELECT
    platform,
    locale_tag,
    translation_state,
    COUNT(*) AS entry_count
FROM localization_entry
WHERE build_id IN ('android-72010', 'ios-72011')
GROUP BY platform, locale_tag, translation_state
ORDER BY platform, locale_tag, translation_state;
~~~

Placeholder contract check cần so `placeholder_hash` với source key cùng revision; nếu source revision đổi, target có thể `needs_review` dù hash cũ vẫn giống. Một query chỉ đếm key không thể xác minh ngữ nghĩa hoặc type-safe interpolation.

Static scan findings nên ở bảng riêng:

~~~sql
SELECT
    classification,
    platform,
    COUNT(*) AS finding_count
FROM source_string_finding
WHERE build_id = 'candidate-72010-72011'
GROUP BY classification, platform;
~~~

**Không join resource entries với screenshot findings bằng `COUNT(*)` trực tiếp** nếu một key xuất hiện trên nhiều screens; phải xác định grain, ví dụ một finding per `file + line + sink + build` hoặc một snapshot per `screen + state + locale`.

## 50. Checklist Android — resources, pseudo locales và Compose

### Resource và source scan

- [ ] `res/values/strings.xml` có source keys đầy đủ cho module/feature được hỗ trợ.
- [ ] `values-<locale>` dùng qualifier hợp lệ, locale tag và fallback đã được kiểm.
- [ ] Không copy source English vào locale khác để che missing translation.
- [ ] XML `android:text`, `hint`, `title`, `contentDescription`, notification/actions được scan.
- [ ] Compose `Text`, `Button`, Snackbar, dialogs, navigation và accessibility wrappers dùng resource.
- [ ] String arrays, plurals, format args, permissions và widget/extension resources có inventory.
- [ ] Lint rule hard-coded/missing translation được bật cho đúng variant; suppression có rationale/owner/expiry.
- [ ] Test/log/API/database literals được phân loại đúng, không tạo false positives thành blockers.
- [ ] Placeholder `%1$s/%1$d/%1$.1f`, literal `%`, escape và format flags được kiểm.
- [ ] Plural categories được test theo target locale, không chỉ English `one/other`.

### Pseudo locale và UI

- [ ] `en-XA` mở rộng text trên toàn critical route/state; test cả cold start và permission/error paths.
- [ ] `ar-XB` kích hoạt direction RTL; không tự mirror logo/icon cố định.
- [ ] Layout dùng `start/end`, `paddingStart/End`, Compose `Alignment.Start/Arrangement.Start`.
- [ ] Button, toolbar, tabs, dialog, form validation, snackbar và notification không clipping.
- [ ] `fontScale` lớn và small screens/tablet/foldable được test theo matrix.
- [ ] Bidi mixed text với mã phiếu, URL/email, tiền và punctuation được kiểm.
- [ ] Dynamic Type/font fallback/glyph tiếng Việt/Arabic/emoji không bị tofu hoặc baseline lệch.
- [ ] TalkBack đọc label/hint/state/error bằng đúng locale, focus order hợp lý.
- [ ] App language override thay đổi UI nhưng giữ DB, drafts, session và WorkManager/outbox.
- [ ] Notification đã xếp hàng có policy rõ khi user đổi locale.
- [ ] Pseudo locale chỉ có trong debug/QA; không xuất hiện trong release locale list.

### Data và vận hành

- [ ] Resource update offline có version/hash/signature và atomic fallback.
- [ ] Error code từ backend map sang resource; raw server text không hiển thị trực tiếp.
- [ ] User-generated content được giữ nguyên, không pseudo/translate âm thầm.
- [ ] CI giữ lint report, resource parity, screenshot artifacts và testRunId.
- [ ] `missing`, `needs_review`, `not_applicable`, `fallback_used` được tách.
- [ ] Build release có locale scope, owners và exception rationale.
- [ ] Không tuyên `fr-CA`/`ar` supported nếu key core hoặc accessibility còn thiếu.

## 51. Checklist iOS — String Catalog, Xcode pseudo languages và SwiftUI

### String Catalog và code

- [ ] `.xcstrings` có source language, keys, comments/context và trạng thái rõ.
- [ ] `Text`, `Button`, `Label`, alerts, navigation title, toolbar và menus dùng localization-aware APIs.
- [ ] `String(localized:)`/`LocalizedStringResource` dùng đúng khi cần String ngoài SwiftUI.
- [ ] Plain Swift `String` không vô tình đi qua API không localize.
- [ ] `NSLocalizedString`/legacy `.strings`/`.stringsdict` có workflow migration rõ, không có hai source of truth.
- [ ] Export/import XLIFF giữ keys, comments, placeholders và locale tags.
- [ ] App targets, widgets, share extensions, notification extensions, settings/InfoPlist có coverage riêng.
- [ ] Plural variations, interpolation metadata, `String(format:locale:)` và placeholders được type-check.
- [ ] Source revision thay đổi làm target translations stale/needs_review đúng workflow.
- [ ] Build warnings/extraction/catalog state được giữ làm CI artifact.

### Pseudo và layout

- [ ] Xcode Scheme Double-Length Pseudolanguage kiểm text expansion.
- [ ] Right-to-Left Pseudolanguage kiểm layout direction và mixed bidi.
- [ ] Navigation/back affordance, leading/trailing, HStack và alignment theo semantics.
- [ ] Dynamic Type, Bold Text, multiline, content size category và iPad split view được kiểm.
- [ ] VoiceOver label/hint/announcement/focus order được localize.
- [ ] `OSLog` không ghi raw user text, token, account IDs hoặc private dynamic values.
- [ ] Font fallback hỗ trợ tiếng Việt, Arabic, combining marks và emoji.
- [ ] Store screenshots/tutorial artwork và notification content có locale-specific review.
- [ ] Pseudo scheme không bị dùng trong App Store archive/release.
- [ ] Test trên minimum/latest supported iOS với đúng build/locale.

### Quyền và phát hành

- [ ] Supported locales được cấu hình rõ; app-specific language setting được kiểm.
- [ ] Locale không được dùng làm proxy cho timezone/currency/user identity.
- [ ] Legal, privacy, permission và financial strings có native/legal reviewer khi cần.
- [ ] Không phát hành locale có placeholder mismatch hoặc core task RTL failure.
- [ ] Native-speaker sign-off có revision, reviewer và build scope.
- [ ] Nếu locale không được hỗ trợ, fallback/source-language policy được công bố rõ.

## 52. Checklist Localization QA/Release Manager — gate có thể audit

### Trước khi đưa candidate vào QA

- [ ] Source key inventory được freeze/version.
- [ ] Key có owner, context, source revision và translator notes.
- [ ] Supported locales/platforms được thống nhất với Product/Marketing.
- [ ] Static scanner phân biệt user-visible/non-user-visible/test/false-positive.
- [ ] Resource parity kiểm 100% source keys theo từng target locale.
- [ ] Placeholder/plural/select contracts được kiểm theo type và locale.
- [ ] `not_applicable` và `intentionally_shared` có rationale.
- [ ] Missing/fallback/needs_review không bị đếm thành translated.
- [ ] Pseudo locales không nằm trong production locale list.

### Trong QA

- [ ] `en-XA`/Double-Length coverage có critical routes, dialogs, error/permission states.
- [ ] `ar-XB`/RTL coverage có navigation, forms, mixed bidi và accessibility.
- [ ] Real `fr-CA`, `vi-VN`, `ar` review bởi native/context reviewers.
- [ ] Small phone, tablet/iPad, landscape, font scaling và theme được test.
- [ ] VoiceOver/TalkBack và accessibility labels được kiểm bằng assistive tech thật.
- [ ] Dynamic content, notification, widget, extension và Store artwork được kiểm.
- [ ] Screenshot artifacts gắn đúng build, OS, device, locale, scheme/variant.
- [ ] Tất cả case chưa chạy ghi `NOT_RUN`; không đánh dấu pass từ static report.

### Release decision

- [ ] P0/P1 blockers được sửa và rerun trên đúng build/locale.
- [ ] P2/P3 waiver có owner, impact, rationale, expiry và supported scope.
- [ ] Ứng dụng không tuyên locale supported nếu coverage/quality gate chưa đạt.
- [ ] Có fallback policy rõ, không che missing strings.
- [ ] Translation revision khớp source revision.
- [ ] Candidate release không chứa pseudo output/debug overrides.
- [ ] Build artifact và localization manifest có version/hash/locale list.
- [ ] Có rollback/feature disable nếu locale bundle remote bị lỗi.
- [ ] Support/Release notes nêu đúng locale/feature đã phát hành.
- [ ] `as_of`, CI artifacts, translator approvals và testRunIds được lưu.

### Regression cho fixture PL-09

- [ ] Android missing6+2+8=16; iOS missing5+1+10=16.
- [ ] Needs-review Android6 + iOS6 =12.
- [ ] `720−32−12=676` approved entries.
- [ ] Static scan18 =7 user-visible+5 logs+3 tests+3 false positives.
- [ ] `en-XA` 9/12 pass; `ar-XB` 7/10 pass.
- [ ] Accessibility6/8 pass, 2 failures remain explicit.
- [ ] 3 placeholder mismatches are inside the 12 `needs_review`, not additional missing entries.
- [ ] UI/screenshot findings are not summed as unique defects without cross-reference.
- [ ] Release gate remains `NOT_PASS` until blockers have verified fixes.

## 53. Phản mẫu khiến localization trông hoàn chỉnh nhưng vẫn hỏng

| Phản mẫu | Vì sao sai | Cách đúng |
|---|---|---|
| “Pseudo English pass nghĩa bản dịch thật đúng” | Không đánh giá meaning/tone | Native-speaker review |
| “`en-XA` đổi được hard-coded strings” | Literal không qua localization pipeline | Static scan + pseudo runtime |
| “Fallback English = đã dịch” | Key vẫn missing | Resource parity |
| “Copy source text sang mọi locale” | Che missing, tạo false completeness | State missing rõ |
| “Mọi string literal đều cần dịch” | API/log/test IDs không phải UI | Classify by sink/visibility |
| “Regex là đủ để phát hiện hard-coded” | Không hiểu AST/helpers/overloads | AST/Lint + manual review |
| “Key có value là translated” | Có thể stale/needs_review | Source revision/state |
| “Translator tự đoán context” | Một từ nhiều nghĩa/grammatical role | Comments/screenshots |
| “`%1$d` đổi thành `%1$s` cũng được” | Type mismatch | Placeholder contract gate |
| “`ticket(s)` dùng cho mọi ngôn ngữ” | Plural rules khác | CLDR/platform plurals |
| “Nối từng mảnh câu” | Word order/grammar đổi | Full sentence with arguments |
| “Currency theo locale” | Language không xác định currency | Transaction currency code |
| “Timezone theo language” | Locale và timezone độc lập | Explicit timezone |
| “RTL chỉ mirror màn hình” | Logo/icons/flow bị đảo sai | Semantic direction |
| “Đảo string Arabic bằng code” | Phá ID/URL/bidi | Unicode bidi support |
| “Chèn RLM/LRM mọi chỗ” | Copy/selection/screen reader bị ảnh hưởng | Direction isolation đúng API |
| “Pseudo dài 35% đảm bảo mọi bản dịch vừa” | Expansion không đồng đều | Real translation layout QA |
| “Một screenshot home screen là đủ” | Dialog/notifications/rare routes bị bỏ | Route/state inventory |
| “Accessibility label không phải localization” | VoiceOver/TalkBack đọc sai language | Localize semantics |
| “Dấu tiếng Việt là một ký tự cố định” | Combining/grapheme khác | Unicode-aware operations |
| “Cắt substring theo byte” | Có thể split UTF-8/UTF-16/grapheme | Grapheme-safe truncation |
| “Mọi icon phải mirror trong RTL” | Semantics có thể cố định | Review từng asset |
| “String Catalog chỉ cần app target” | Extension/InfoPlist có text riêng | Inventory mọi target |
| “Swift `String` nào cũng localize” | Plain String không tự là localized key | Correct initializer/type |
| “Xcode pseudo scheme là ngôn ngữ phát hành” | Pseudo output lọt production | Block pseudo locale release |
| “Backend error raw hiển thị cho user” | Không localized, leak implementation | Stable error code → resource |
| “User-generated text cũng pseudo” | Thay nội dung người dùng | Giữ nguyên content |
| “Offline bundle update từng file một” | UI trộn revision | Atomic bundle/version |
| “Thiếu key thì tự đổi `not_applicable`” | Bỏ qua blocker | Rationale/approval |
| “Bản dịch cũ giữ nguyên sau source meaning change” | Có thể sai nghĩa | Needs review by source revision |
| “Có 93,889% entries tức 93,889% users localized” | Grain khác nhau | Label resource coverage |
| “Cộng missing+layout findings thành unique bugs” | Overlap khác grain | Cross-reference/dedup |
| “CI xanh do rule bị disable” | False confidence | Audit config/artifacts |
| “Chỉ test locale thật, không pseudo” | Hardcoded/expansion khó thấy | Combine both |
| “Chỉ test pseudo, không native speaker” | Meaning/culture chưa kiểm | Native review |
| “Release all locales dù core task RTL không dùng được” | Feature unavailable | Block affected locale/feature |
| “Waive legal/consent string sai nghĩa” | P0 impact | Hard stop |
| “Locale override xóa draft để recreate app” | Mất offline data | Preserve persistent state |
| “Push notification dùng locale thiết bị luôn” | User preference có thể khác | Explicit notification locale policy |
| “App Store screenshot dùng tiếng English cho mọi vùng” | Store experience không localized | Localized store assets |
| “Đã tạo resource key là đã test” | Extraction không chứng minh runtime | Device/runtime evidence |
| “Chưa chạy test vẫn PASS” | Sai báo cáo QA | `NOT_RUN` |
| “Pseudo locale vào analytics production” | Làm sai metrics/UX | QA-only isolation |
| “Log cả localized text để debug” | Có thể chứa PII/user content | Key/metadata only |
| “Đổi ngôn ngữ làm thay raw date/currency” | Thay đổi semantics dữ liệu | Reformat display only |
| “Một locale hoàn chỉnh nghĩa mọi locale hoàn chỉnh” | Platform/locale parity khác nhau | Gate theo từng locale/platform |

**Pseudo-localization hữu ích nhất khi nó làm lộ điều developer chưa nghĩ tới; không phải khi nó tạo một báo cáo đẹp để bỏ qua lỗi.**

## 54. Tài liệu tham khảo chính thức

Các tài liệu dưới đây là nguồn để kiểm tra API, toolchain và hành vi platform. Tên menu/phiên bản có thể thay đổi; xác nhận với Android SDK/Gradle Plugin/Xcode versions đang dùng. Mốc đối chiếu nội dung là **15/12/2026**.

### Android

- [Android Developers — Test your app with pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales): `en-XA`, `ar-XB`, pseudo locale setup và mục đích test.
- [Android Developers — Localization](https://developer.android.com/guide/topics/resources/localization): resource qualifiers, locale resources và fallback.
- [Android Developers — Provide resources](https://developer.android.com/guide/topics/resources/providing-resources): resource resolution, default resources và qualifiers.
- [Android Developers — String resources](https://developer.android.com/guide/topics/resources/string-resource): strings, formatting, plurals.
- [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages): app-specific language settings.
- [Android Developers — Support RTL](https://developer.android.com/training/basics/supporting-devices/languages): RTL layout support, direction-aware attributes.
- [Android Developers — Compose resources](https://developer.android.com/develop/ui/compose/resources): `stringResource`, plural resources và localized content.
- [Android Developers — Android Lint](https://developer.android.com/studio/write/lint): static analysis, resource/literal findings và configuration.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): content descriptions, semantics và assistive technologies.

### Apple

- [Apple — Localizing and varying text with a string catalog](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog): `.xcstrings`, extraction, variations và workflow.
- [Apple — Export and import localizations](https://developer.apple.com/documentation/xcode/exporting-localizations): XLIFF export/import và translation workflow.
- [Apple — Localizing your app](https://developer.apple.com/documentation/xcode/localization): app language, resources và build configuration.
- [Apple — Preparing your interface for localization](https://developer.apple.com/documentation/xcode/preparing-your-interface-for-localization): layout/text expansion considerations.
- [Apple — Test localizations](https://help.apple.com/xcode/mac/current/en.lproj/dev499a9529e.html): Scheme pseudo languages and Show non-localized strings.
- [Apple — String(localized:)](https://developer.apple.com/documentation/swift/string/init(localized:)): Swift localization API.
- [Apple — LocalizedStringResource](https://developer.apple.com/documentation/foundation/localizedstringresource): localized resource representation.
- [Apple — Localizing and formatting data](https://developer.apple.com/documentation/foundation/formatstyle): locale-aware numbers, dates, measurements and currency.
- [Apple — Right-to-left languages](https://developer.apple.com/design/human-interface-guidelines/right-to-left): semantic direction and interface behavior.
- [Apple — Supporting right-to-left languages](https://developer.apple.com/documentation/uikit/appearance_customization/supporting_right-to-left_languages): UIKit layout direction and mirroring.
- [Apple — Dynamic Type](https://developer.apple.com/design/human-interface-guidelines/typography): readable type sizes and accessibility.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, semantics and assistive technologies.

### Unicode, formats và localization quality

- [Unicode — Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): bidi behavior for mixed-direction text.
- [Unicode — Normalization Forms](https://www.unicode.org/reports/tr15/): canonical/compatibility normalization.
- [Unicode — Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters and boundaries.
- [Unicode CLDR — Plural Rules](https://cldr.unicode.org/index/cldr-spec/plural-rules): plural categories by locale.
- [Unicode CLDR — Number Formatting](https://cldr.unicode.org/translation/number-currency-formats): locale-specific number/currency formats.
- [W3C Internationalization — Text direction](https://www.w3.org/International/questions/qa-html-dir): direction and bidi concepts.

**Giới hạn:** Kotlin/Swift/SQL trong bài là ví dụ học tập; chưa được build trên project Android/iOS thực. Ma trận PL-01..80 và fixture PL-09 chưa được chạy với Gradle, Xcode, thiết bị hay native translators. Nội dung này hoàn thành **STEP 4** về mặt viết tài liệu, không thay thế Content QA chuyên môn của STEP 6.

## 55. Kết luận

**Pseudo-localization giúp tìm lỗi trước khi bản dịch thật đến, còn resource parity giúp phát hiện những chuỗi thậm chí chưa bước vào quy trình dịch.** Hai kỹ thuật phải đi cùng kiểm thử runtime, accessibility và native-language review.

Mười nguyên tắc cốt lõi:

1. **Pseudo locale là test data**, không là bản dịch production; tách `en-XA`/`ar-XB` khỏi supported locales.
2. **Source scan và pseudo runtime bổ sung nhau**: một cái tìm literal user-visible, một cái cho thấy text không qua localization pipeline.
3. **Resource parity kiểm key, state, source revision, placeholders và plurals**, không chỉ xem app có fallback được hay không.
4. **Không nối câu theo thứ tự English**; để translator xử lý toàn câu, plural/select và placeholder có type.
5. **Locale-aware formatting** cho ngày, số, tiền tệ và đơn vị; currency/timezone là dữ liệu riêng.
6. **RTL dùng semantic start/end, leading/trailing và bidi-aware rendering**; không lật toàn bộ giao diện hoặc đảo chuỗi thủ công.
7. **Text expansion, Dynamic Type, Unicode, font fallback và accessibility** cần kiểm trên device/runtime, không chỉ screenshot desktop.
8. **Android resources/Compose và iOS String Catalog/SwiftUI** cần extraction, lint, CI và coverage riêng cho extension/notification.
9. **Fallback không phải translation approval**; `missing`, `needs_review`, `not_applicable` và `fallback_used` phải được tách.
10. **Release gate theo locale/platform/feature và severity**, giữ artifacts, owner, revision và test status có thể audit.

Trong fixture PL-09, 720 target resource entries có **32 missing**, **12 needs review** và **676 approved (93,889%)**. Static scan có18 findings nhưng chỉ7 là user-visible hard-coded literals. Pseudo `en-XA` pass9/12 screens; `ar-XB` pass7/10; accessibility pass6/8 components. Ba placeholder mismatches nằm trong tập needs-review, còn layout/RTL/accessibility findings có thể overlap với cùng screens/keys. Vì vậy **release gate chưa PASS** dù phần lớn resource entries đã approved.

**Một ứng dụng sẵn sàng quốc tế hóa không phải là ứng dụng có nhiều file dịch; đó là ứng dụng có thể hiển thị đúng, giữ nguyên ý nghĩa dữ liệu, cho phép hoàn thành tác vụ và hỗ trợ mọi người dùng trong từng locale mà sản phẩm cam kết.**


