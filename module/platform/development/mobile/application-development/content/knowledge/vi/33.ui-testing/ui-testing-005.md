# Snapshot hoặc screenshot test cùng quản lý khác biệt hiển thị

## Mục tiêu bài học và tình huống ứng dụng

Ứng dụng **Kho Di Động** phát triển cho Android và iOS có màn danh sách phiếu nhập kho, biểu mẫu thêm hàng, trạng thái đồng bộ ngoại tuyến và trang gói Pro. Một thay đổi trong typography khiến nút **“Xác nhận nhập kho”** bị cắt trên điện thoại nhỏ, một bản nâng cấp SDK làm màu cảnh báo tối đi, còn ngày giờ trong ảnh chụp màn hình biến đổi theo mỗi lần chạy CI. Nhóm muốn dùng **snapshot hoặc screenshot test** để phát hiện khác biệt hiển thị, nhưng không muốn mỗi lần thay OS/font lại nhận hàng nghìn ảnh diff vô nghĩa.

Bài thuộc chương **Kiểm thử giao diện** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; qua đó đánh giá cả chất lượng UI trước khi cân nhắc giải pháp đa nền tảng. Chủ đề trực tiếp là **snapshot/screenshot testing và quản lý những khác biệt hiển thị**. Không có ghi chú đặc biệt bổ sung. Các tên màn hình, dữ liệu, số pixel, thời lượng và ngưỡng bên dưới là **dữ kiện học tập** chứ không phải giá trị mặc định của Android/iOS hoặc một thư viện so sánh ảnh.

Sau khi học, bạn có thể:

1. Phân biệt **UI behavior test**, **snapshot tree/semantic test**, **screenshot/golden image test**, **visual regression review** và **E2E test**.
2. Xác định **cái gì được chụp**, trên màn hình hay component, trạng thái nào, môi trường render nào; không dùng một baseline cho mọi Android/iOS.
3. Thiết lập quy trình **record → commit golden → render actual → compare → review diff → approve/reject update**.
4. Kiểm soát các nguồn nhiễu: **locale, timezone, fonts, density/scale, Dynamic Type, theme, dark mode, status bar, system dialogs, accessibility, network, animation, clock và dữ liệu bất định**.
5. Dùng Android Compose test capture, nền tảng View/instrumentation, iOS XCTest/XCUITest, SwiftUI/UIKit và thư viện golden phù hợp; hiểu ranh giới của từng API.
6. So sánh ảnh bằng pixel/region/tolerance/perceptual metrics một cách có lý do; không nới ngưỡng để che bug thực.
7. Quản lý baseline theo **OS/toolchain/device profile**, review artifacts/CI, ownership, versioning, bảo mật dữ liệu và các quyết định approve.
8. Lập ma trận test trọng tâm và giải bài tập về pixel diff, ngưỡng, vùng mask, thiết bị và chi phí CI.

## 1. Snapshot và screenshot: cùng tên nhưng khác loại bằng chứng

### 1.1. Ba câu hỏi mà test UI phải trả lời

1. **Hành vi đúng không?** Button được bấm, validation hiện, focus chuyển, dữ liệu được gửi hay thông báo lỗi có ý nghĩa? → **Behavior/interaction test**.
2. **Cấu trúc và semantics đúng không?** Element tồn tại, text/tag/role/hierarchy/accessibility label được công bố? → **UI tree/semantic assertions hoặc structural snapshot**, nếu framework hỗ trợ.
3. **Ảnh render trông đúng không?** Text có bị cắt, spacing sai, icon che nút, màu contrast bất thường, layout đè nhau? → **Screenshot/golden image test**.

Một screenshot giống baseline **không chứng minh** màn cho phép người dùng bấm nút hoặc backend nhận đúng dữ liệu; một UI test bấm nút được **không chứng minh** text vẫn đọc được ở cỡ chữ lớn. Cần test bổ sung đúng failure mode.

### 1.2. Định nghĩa thực hành

| Thuật ngữ | Đối tượng so sánh | Kết quả | Giới hạn |
|---|---|---|---|
| **Screenshot test** | Pixel image render từ screen/component | Ảnh actual hoặc assertion ảnh | Có thể chỉ capture, chưa compare |
| **Golden test / visual snapshot** | Actual image so với reference đã chấp thuận | Pass/diff | Phụ thuộc môi trường render |
| **Snapshot tree test** | Cấu trúc view/serialized state/semantics | Text/tree diff | Không chứng minh màu, font, clipping ở pixel |
| **UI automation** | Chuỗi thao tác và elements | Hành vi pass/fail | Không tự kiểm thiết kế pixel |
| **Visual regression review** | Các diff do tool sinh, reviewer đánh giá | Approve/reject thay đổi | Cần quản trị baseline tránh “rubber-stamp” |
| **E2E UI test** | Hành trình từ app tới backend/provider thật hoặc sandbox | Outcome nghiệp vụ | Có thể không capture pixel nào |

Một test có thể kết hợp: mở form bằng Compose UI test, nhập dữ liệu, assert error semantics, rồi **capture screenshot** trạng thái lỗi để so với golden. Khi báo cáo, gắn mục tiêu chính và giữ cả hai loại assertion thay vì gọi mọi ảnh chụp là E2E.

### 1.3. Một màn hình có thể có nhiều golden hợp lệ

Ví dụ màn **Phiếu nhập kho**:

```text
Screen = IncomingReceipt

State:
    EMPTY        no items
    LOADING      progress
    READY        populated sample data
    ERROR        network/server unavailable
    OFFLINE      local pending changes

Appearance:
    LIGHT
    DARK

Size / accessibility:
    SMALL_PHONE  normal text
    LARGE_PHONE  large text
    TABLET       landscape

Locale:
    vi-VN
    en-US
    right-to-left locale if supported
```

Không phải mọi tích Descartes đều cần golden, nhưng **một golden “mặc định” duy nhất** dễ bỏ các lỗi dark mode, font lớn hoặc offline. Chọn profiles dựa trên risk, sau đó tạo baseline riêng cho mỗi profile được hỗ trợ.

### 1.4. Visual testing không phải “so xem có đẹp không”

Một baseline có thể chứa lỗi từ đầu: nếu bản ghi hình ảnh đầu tiên đã có nút bị cắt, test vẫn pass cho tới khi có người review. Baseline là **quyết định thiết kế đã được kiểm**, không phải ảnh nào được công cụ tạo cũng mặc nhiên đúng. Mọi bước “Update snapshots” cần **human review** hoặc một quy trình phê duyệt có trách nhiệm, nhất là màn thu phí, quyền truy cập và lỗi dữ liệu.

### 1.5. Vòng lặp so sánh ảnh

```mermaid
flowchart TD
    S["Define visual state + device profile"] --> G["Render approved baseline/golden"]
    G --> B["Version baseline with code or artifact storage"]
    B --> C["CI renders actual from deterministic fixture"]
    C --> D{"Visual difference passes rule?"}
    D -->|"Yes"| P["PASS + keep evidence"]
    D -->|"No"| A["Create baseline / actual / diff / metadata artifacts"]
    A --> R{"Reviewer: intentional change?"}
    R -->|"No / regression"| F["Fix UI; rerun against old baseline"]
    R -->|"Yes + design review"| U["Approve new baseline; record reason"]
    F --> C
    U --> B
```

**Không đảo quy trình thành** CI fail → tự thay mọi baseline bằng actual → pass. Khi làm vậy, test không còn khả năng phát hiện regression; nó chỉ chụp ảnh mới mỗi lần.

## 2. Cần kiểm soát điều gì để golden đáng tin?

### 2.1. Rendering environment là một phần của dữ liệu test

Một ảnh golden không chỉ đại diện cho UI code. Có thể mô hình hóa:

```text
ActualImage = Render(
    component and state,
    fixture data,
    screen size and orientation,
    OS version and graphics stack,
    device scale/density,
    font family + font files + font scale,
    locale + writing direction + timezone,
    theme + color scheme + contrast settings,
    system UI bars + insets,
    animation stage + async completion,
    screenshot mechanism and encoding
)
```

Nếu những biến này thay đổi mà **không có chủ đích**, diff có thể không liên quan đến code vừa sửa. Đối với golden quan trọng, lưu metadata của **device profile và toolchain** cạnh baseline hoặc trong test manifest.

### 2.2. Các nguồn khác biệt cần phân loại

| Nhóm | Ví dụ | Chiến lược |
|---|---|---|
| OS/SDK | Text antialiasing, emoji glyph, blur, system controls | Pin OS/toolchain, baseline riêng khi cần |
| Device | Pixel ratio, screen resolution, notch/cutout, foldable, tablet | Representative device profiles |
| Text | Dynamic Type/Android fontScale, line break, custom fonts | Load font ổn định, golden cho cỡ chữ cao |
| Theme | Light/dark/dynamic colors/high contrast | Cố định theme và chủ động test biến thể |
| Locale | vi/en, separators, pluralization, RTL | Locale cố định per test, một số RTL tests |
| Clock | “14 phút trước”, thời điểm, weekday | Inject fixed clock, fixture values |
| Network | Avatar/ảnh tải chưa xong, loading vs ready | Stub response/dữ liệu, await idle |
| Animation | Spinner, shimmer, blinking cursor, transitions | Disable/settle animations theo contract |
| System UI | Battery/time/status bar, navigation bar, keyboard | Crop/capture app content có kiểm soát |
| Platform font | Core Text vs Skia, OS emoji, font fallback | Baseline theo platform, không pixel-compare trực tiếp |
| Images | CDN resized/cropped variant, remote avatar | Bundled test asset, stub image loader |
| GPU/renderer | Subpixel blending/shadow/pixel boundaries | Phân tích diff vùng, tolerance có giới hạn |

Không giải quyết mọi false positive bằng một threshold thật lớn. Nhiều trường hợp nên **sửa fixture/environment** thay vì nới comparator.

### 2.3. Bốn trạng thái của một ảnh kiểm thử

| Trạng thái | Ý nghĩa | CI nên làm gì |
|---|---|---|
| **NO_BASELINE** | Test mới chưa có reference được chấp thuận | Tạo candidate, yêu cầu review; không giả pass |
| **MATCH** | Actual tương đương reference theo comparator/policy | Pass |
| **DIFFERENT** | Khác theo threshold | Fail và xuất diff; xem intentional/regression |
| **NOT_COMPARABLE** | Metadata/profile sai, ảnh thiếu, kích thước bất thường | Fail infrastructure/config, không chấp nhận “0% diff” |

Một baseline của Android xxhdpi **không** nên bị dùng để so với ảnh iPhone 3x; cùng tên file `incoming_receipt.png` không làm hai ảnh thành comparable.

## 3. Chiến lược chọn màn và trạng thái theo rủi ro

### 3.1. Không chụp mọi màn trong mọi phiên bản hệ điều hành

Số lượng biến thể tăng rất nhanh. Giả sử một màn có:

```text
5 UI states
2 themes
3 device sizes
2 locales
2 font scales

Full cross-product = 5 × 2 × 3 × 2 × 2 = 120 images.
```

Nếu ứng dụng có 20 màn, full product có thể là **2.400 ảnh**, chưa tính Android/iOS và OS versions. Chụp quá nhiều golden giống nhau làm baseline review mệt, PR tốn phút và người duyệt dễ “approve all”. Tốt hơn: **risk-based representative combinations**, pairwise khi hữu ích, cộng bắt buộc các tình huống accessibility/data loss/payment/permission quan trọng.

### 3.2. Risk-to-visual matrix cho Kho Di Động

| Failure mode | Tác động | Visual golden nên có | Test khác cần đi kèm |
|---|---|---|---|
| CTA xác nhận bị cắt ở font 200% | Cao, chặn thao tác | Small phone + large text | UI tap/focus/scroll/a11y |
| Màn offline trông như “Đã đồng bộ” | Cao, hiểu sai trạng thái dữ liệu | Offline pending banner | Repository sync state assertions |
| Pro price/renewal terms bị ẩn | Cao, ảnh hưởng người mua | Paywall long text/locale | Store product/pricing contract |
| Text nhập sai nhưng thiếu error style | Vừa/cao | Error state, border/label | Validation logic + semantics |
| Dark theme contrast làm text khó đọc | Cao với accessibility | Dark/contrast representative | Contrast/accessibility manual+automatic |
| Icon trang chủ lệch 1px | Thấp | Thường không cần golden riêng | Design review nếu cần |
| Avatar động khác mỗi lần test | False positive | Fixture avatar cố định | Test URL/image decoding riêng |
| Camera preview đen trên device thật | Cao nhưng nhiều phụ thuộc camera | Static preview overlay component | Camera/device integration tests |

Một screenshot golden chỉ là **bằng chứng hình ảnh**. Với tình trạng offline, assert `syncState == PENDING` mới là phép kiểm dữ liệu gốc; golden chỉ xác nhận trạng thái đó **được diễn đạt đúng bằng giao diện**.

### 3.3. Component golden hay full-screen golden?

| Kích thước test | Khi phù hợp | Điểm mạnh | Điểm mù |
|---|---|---|---|
| **Component** (button, cell, banner) | Design system, nhiều biến thể | Nhanh, ít nhiễu, diff dễ định vị | Không thấy clipping vì parent/insets |
| **Screen** | Layout hoàn chỉnh, navigation/form | Bắt spacing, keyboard/viewport | Tốn review, dễ nhiễu dữ liệu |
| **Whole-device** | System bars, window inset, edge-to-edge | Bắt OS integration thực | OS/status bar biến động nhiều |
| **E2E screenshot** | Hành trình quan trọng cần bằng chứng UI | Nhìn đúng trạng thái sau journey | Chậm, khó ổn định, không thay server assertions |

Chiến lược thường hiệu quả: component goldens ở **design-system library**, screen goldens cho **màn/trạng thái rủi ro cao**, một số whole-device checks cho permission/IME/edge-to-edge khi thật sự cần.

### 3.4. Biến thể được chọn phải có tên mô tả rõ

Ví dụ mã định danh:

```text
screen:      receiving-form
state:       validation-error
platform:    android
device:      compact-1080x2400-density-3
theme:       dark
locale:      vi-VN
fontScale:   1.3
osProfile:   android-api-profile-A

Key:
receiving-form__error__android-compact__dark__vi-VN__fs1_3.png
```

Tên chỉ là phần hiển thị; **manifest phải giữ đủ metadata** (renderer, OS, pixel dimensions, color profile, commit/build, plugin config). Nếu test chụp kích thước ảnh 1.080×2.400 nhưng baseline có 360×800 do không thống nhất density/pixel conversion, cần báo **NOT_COMPARABLE** chứ không đưa ảnh vào thuật toán pixel diff.

## 4. Dựng fixture và môi trường render có thể tái lập

### 4.1. Cố định dữ liệu trước khi bắt đầu chụp

Một golden của màn **Phiếu nhập kho** dùng fixture:

```text
Account: synthetic-test-account-A
Form ID: F-019
Warehouse: Kho Đông
Item count: 3
Total quantity: 18
Updated at: 2030-01-02T09:30:00Z  (fixed test instant)
Network state: OFFLINE
Sync state: PENDING
Avatar/icon: bundled test asset (not remote)
Currency: VND
Locale: vi-VN
Timezone: Asia/Ho_Chi_Minh
```

Không tải dữ liệu từ production để tạo golden: danh sách thực sẽ thay đổi, có thể chứa PII và gây diff khó hiểu. Tách fixture khỏi backend bằng fake repository/preview state; với E2E screenshot có backend staging thì cần **test tenant/resettable fixture** để bảo đảm đầu vào cố định.

### 4.2. Clock và thời gian tương đối

Text “5 phút trước” phụ thuộc current time. Với test phải inject một **Clock** vào formatter/presentation model, thay vì hardcode một text khó hiểu hoặc dùng đồng hồ điện thoại:

```kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneId

val testClock = Clock.fixed(
    Instant.parse("2030-01-02T09:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
)

// UiState/formatter đọc thời gian từ testClock.
// Screenshot sau khi đã render trạng thái hoàn chỉnh.
```

Trên Swift, có thể inject `Date` cố định hoặc abstraction time source; nếu production dùng Swift Clock cho scheduling, tách presentation date formatting khỏi async sleep. Một golden không nên fail chỉ vì CI chạy 10 phút muộn hơn hôm qua.

### 4.3. Kiểm network và async UI state

Một ảnh chụp ngay sau `setContent`/`launch()` có thể bắt trạng thái **loading** thay vì **ready**; trên máy chạy nhanh thì ngược lại. Nếu mục tiêu là golden cho ready:

1. Fake repository trả **dữ liệu cố định**.
2. Await signal UI **đã chuyển READY** và hình ảnh test asset đã giải mã.
3. Cho animation/transition kết thúc hoặc đặt animation clock ở thời điểm xác định.
4. Capture đúng subtree/window.
5. Verify metadata và compare.

Nếu mục tiêu là golden loading thì **chủ động đưa UI vào LOADING**, không để loading xảy ra ngẫu nhiên. Điều này cũng áp dụng cho ERROR, EMPTY, OFFLINE và PERMISSION_DENIED.

### 4.4. Animation, shimmer, cursor và tiến trình

Các animation liên tục là nguồn nondeterminism lớn:

- **Spinner/shimmer:** thay bằng fixed phase, disable motion ở test hoặc chụp một static placeholder representative.
- **Blinking cursor:** blur text field, giấu caret hoặc chụp thời điểm được điều khiển.
- **Navigation transition:** chờ transition settle, không chụp giữa frame trừ khi chủ đích test animation.
- **Skeleton → loaded:** assert đúng state trước capture.
- **Progress:** dùng số % giả xác định (ví dụ 60%) thay vì thread/network thật.

Không xóa animation khỏi **mọi** test: timing/interaction của transition vẫn cần behavior/UI test riêng. Golden cần ổn định ở **mốc** đã định, còn animation quality dùng test khác có tiêu chí phù hợp.

### 4.5. Locale, text direction và fonts

Với Android, cấu hình locale ứng dụng/test rule phải phản ánh ngôn ngữ, layout direction và fontScale mong muốn; thay đổi locale toàn hệ thống có thể ảnh hưởng các tests chạy song song. Với iOS, `Locale`, `Calendar`, `TimeZone` và Dynamic Type size phải được cố định cho test component, trong khi UI automation cần cấu hình app launch/simulator tương ứng.

Không lấy chuỗi tiếng Việt dài làm “một trường hợp tiếng Anh có dấu”: tiếng Việt, tiếng Đức, tiếng Ả Rập/Do Thái và CJK có line-breaking, glyph và direction khác nhau. Ảnh golden cho **RTL** chỉ có ý nghĩa nếu sản phẩm thực sự hỗ trợ locale/RTL đó; kết hợp với UI semantics tests cho reading/focus order.

Nếu ứng dụng dùng custom font, nên dùng **file font versioned trong app**. Font hệ thống thường đổi metrics theo OS; pin toolchain/runtime hoặc duy trì baseline theo OS profile thay vì chấp nhận một “tolerance” rất lớn khiến clipping không bị phát hiện.

### 4.6. Light/dark, dynamic color, accessibility

- Light và dark cần baseline riêng khi thiết kế giao diện thay đổi có chủ đích.
- Android Dynamic Color (Material You) có thể lấy palette từ wallpaper; golden nên dùng **fixed color scheme** hoặc explicit test palette, không để wallpaper CI quyết định màu.
- iOS Dark Mode/High Contrast có thể thay đổi system colors; chụp profile đã cố định và thêm accessibility checks thích hợp.
- Android fontScale và iOS Dynamic Type nên có ít nhất một case **large text** cho các màn có CTA quan trọng.
- Screenshot không tự tính color contrast hay VoiceOver/TalkBack label; kết hợp semantic/accessibility assertions.

### 4.7. Status bar và system permission dialogs

Thời gian/battery/carrier icon trên status bar biến động. Với **component/screen golden**, ưu tiên chụp **app content subtree** không gồm system chrome. Nếu test edge-to-edge, notch, status bar icon contrast, hãy tạo **whole-device golden profile riêng**, đặt trạng thái hệ thống ổn định khi công cụ cho phép.

Không tự mask toàn bộ system dialog nếu mục tiêu là phát hiện dialog bị đè/không hiện. Permission dialog do Android/iOS quản lý, có thể đổi theo OS/locale; kiểm **behavior và system UI integration trên thiết bị đại diện**, không khăng khăng pixel-perfect across versions.

## 5. Android: screenshot test với Jetpack Compose

### 5.1. Phân biệt công cụ và môi trường

Android có nhiều lựa chọn:

- **Compose UI testing**: render composable trong instrumented/emulator/device test, dùng `onRoot().captureToImage()` để lấy `ImageBitmap`.
- **Compose Preview Screenshot Testing**: workflow preview/golden ở JVM/Gradle plugin theo phiên bản Android Gradle Plugin, Kotlin/Compose và tooling hiện hành; kiểm khả năng tương thích trước khi cấu hình.
- **Paparazzi/Roborazzi** hoặc công cụ tương tự: render/record/compare golden theo thư viện và môi trường xác định; không nhầm quy tắc của thư viện thứ ba với API chuẩn Android.
- **View-based Android UI**: có thể chụp View/root/window bằng instrumentation, custom rendering, PixelCopy hoặc test framework thích hợp, tùy SurfaceView/TextureView/renderer.

**Không có một cú pháp `assertScreenshotMatchesGolden()` mặc định cho mọi Compose test target.** Capture, golden storage và comparator có thể thuộc **ba công cụ khác nhau**. Khi copy ví dụ, xem version và documentation của plugin đang cài.

### 5.2. Component được kiểm bằng Compose

Ví dụ một thành phần banner offline nhận trạng thái trực tiếp, không phụ thuộc network:

```kotlin
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun OfflinePendingBanner(
    pendingCount: Int,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .background(Color(0xFFFFF3D1))
            .padding(16.dp)
            .testTag("offline-pending")
    ) {
        Text(
            text = "Chưa đồng bộ",
            style = MaterialTheme.typography.titleMedium,
            color = Color(0xFF332600)
        )
        Text(
            text = "$pendingCount phiếu đang chờ gửi",
            style = MaterialTheme.typography.bodyMedium,
            color = Color(0xFF332600)
        )
    }
}
```

Ví dụ dùng màu cố định chỉ để có ảnh deterministic; sản phẩm thực nên lấy màu từ design tokens/theme có contrast được kiểm. `testTag` hỗ trợ tìm component trong test, **không tự là nhãn truy cập TalkBack**.

### 5.3. Chụp `ImageBitmap` trong Compose UI test

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class OfflineBannerCaptureTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun capturesStableOfflineBanner() {
        composeRule.setContent {
            MaterialTheme {
                OfflinePendingBanner(pendingCount = 3)
            }
        }
        composeRule.waitForIdle()

        val actual = composeRule
            .onNodeWithTag("offline-pending")
            .captureToImage()
            .asAndroidBitmap()

        assertTrue(actual.width > 0 && actual.height > 0)

        // Đây mới là bước CAPTURE, chưa phải golden assertion:
        // assertGolden(actual, profile = "offline-banner__vi__light")
        // cần một verifier/plugin đã được dự án triển khai.
    }
}
```

Test code này **không tự so với baseline**: nó chụp và kiểm ảnh có kích thước dương. Tầng golden phải load ảnh reference từ artifact/test resources, verify dimensions/profile, compare và xuất diff. Đừng ghi `assertTrue(bitmap.width > 0)` rồi gọi đó là visual regression test.

### 5.4. Screenshot capture có thể không bao trùm toàn màn

`onNodeWithTag("offline-pending").captureToImage()` chỉ chụp **subtree** tương ứng với node. Để chụp toàn nội dung Compose, dùng `onRoot().captureToImage()` khi phù hợp. Nếu app vẽ bằng SurfaceView/embedded maps/video/camera preview, một capture Compose subtree **có thể không chứa** nội dung renderer khác; cần PixelCopy/whole-window screenshot hoặc test device riêng.

**Kích thước:** `dp` và `px` khác nhau theo density. Golden ảnh 360dp trên density 3 có thể rộng 1.080px; comparator phải so với **đúng output pixel dimensions**. Không tự scale actual image về reference như cách xử lý mọi trường hợp, vì resizing sẽ che lỗi layout.

### 5.5. Render Compose Preview snapshot test

Với Android Gradle Plugin/Compose versions hỗ trợ, preview screenshot workflow thường gồm:

1. Định nghĩa `@Preview` của component với fixture cố định.
2. Chọn/khai báo device, locale, uiMode/fontScale theo cơ chế preview hỗ trợ.
3. Chạy task sinh reference golden qua plugin.
4. Review/commit reference.
5. Chạy task kiểm screenshot trong CI; lưu actual/diff khi thất bại.

**Tên Gradle tasks, DSL và mức hỗ trợ** thay đổi theo phiên bản plugin; không hardcode một lệnh giống nhau cho mọi dự án. Preview screenshot tests chạy trong môi trường render khác device integration tests: một preview xanh **không thay thế** kiểm camera, system permission, IME, navigation insets và hardware surfaces.

### 5.6. Android Views và screenshot window

Với UI truyền thống, một cách dựng ảnh của **View thường** là vẽ nó vào bitmap `Canvas` sau khi đã measure/layout phù hợp:

```kotlin
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View

fun captureRegularView(view: View): Bitmap {
    require(view.width > 0 && view.height > 0) {
        "View phải được layout trước khi chụp"
    }

    val bitmap = Bitmap.createBitmap(
        view.width,
        view.height,
        Bitmap.Config.ARGB_8888
    )
    view.draw(Canvas(bitmap))
    return bitmap
}
```

Hàm trên chỉ dành cho **regular View drawing**. Một `SurfaceView`/camera preview/video/GL có thể được vẽ trên surface riêng và **không xuất hiện** trong `view.draw(Canvas)`. Khi cần chụp cửa sổ/hardware surface thật, dùng API phù hợp như `PixelCopy` theo phiên bản Android và test riêng với thiết bị/renderer thực.

### 5.7. Kotlin pixel comparator tối giản

Để hiểu nguyên lý, có thể viết comparator thuần nhận hai Android `Bitmap` dạng ARGB_8888 đã render cùng profile. Ví dụ kiểm **exact pixel mismatch count**, không dùng nó mặc định thay một visual-test library có xử lý antialias/colorspace:

```kotlin
import android.graphics.Bitmap

data class PixelDiffSummary(
    val width: Int,
    val height: Int,
    val differentPixels: Long,
    val comparedPixels: Long
) {
    val fraction: Double
        get() = if (comparedPixels == 0L) 0.0
            else differentPixels.toDouble() / comparedPixels
}

fun compareExactPixels(
    baseline: Bitmap,
    actual: Bitmap
): PixelDiffSummary {
    require(
        baseline.width == actual.width &&
        baseline.height == actual.height
    ) { "Baseline và actual khác kích thước" }

    var different = 0L
    for (y in 0 until baseline.height) {
        for (x in 0 until baseline.width) {
            if (baseline.getPixel(x, y) != actual.getPixel(x, y)) {
                different++
            }
        }
    }

    val total = baseline.width.toLong() * baseline.height
    return PixelDiffSummary(
        width = baseline.width,
        height = baseline.height,
        differentPixels = different,
        comparedPixels = total
    )
}
```

Một bitmap khác chỉ **1 mức RGB** cũng được tính mismatch; vì vậy exact-pixel comparator thường nhạy với font antialiasing và system rendering. Trước khi so, phải thống nhất color space, alpha/premultiplication, kích thước và profile. `getPixel()` lặp theo từng pixel là ví dụ học tập chứ không tối ưu cho ảnh lớn; production có thể dùng vectorized comparison/tool library.

### 5.8. Tách lỗi capture và lỗi appearance

Nếu ảnh actual có size 0, node chưa render, profile sai hoặc screenshot API không chụp được camera surface, **không đánh dấu visual diff**. Phân loại riêng:

- `CAPTURE_FAILURE`: không tạo ảnh/không thấy đúng node.
- `PROFILE_MISMATCH`: dimensions/device/renderer khác expected.
- `VISUAL_DIFFERENCE`: ảnh đúng profile nhưng khác golden.
- `GOLDEN_MISSING`: chưa có reference được duyệt.

Phân loại rõ giúp CI biết nên sửa test environment hay sửa UI.

## 6. iOS: chụp SwiftUI, UIKit và XCTest UI screenshots

### 6.1. Hai mức chụp ảnh trên iOS

| Cơ chế | Phạm vi | Dùng khi |
|---|---|---|
| **SwiftUI `ImageRenderer`** | Render nội dung SwiftUI vào `UIImage`/context theo kích thước | Component/card snapshot, fixture cố định |
| **UIKit `UIGraphicsImageRenderer`** | Render/draw UIView hierarchy vào ảnh | UIKit component, view layout riêng |
| **`XCUIApplication.screenshot()`** | Chụp giao diện app khi chạy UI test | End-to-end visual evidence, navigation/system state |
| **XCTest `XCTAttachment`** | Đính kèm ảnh hoặc screenshot vào test result | Debug artifact, review; **không tự compare golden** |
| **Thư viện snapshot của dự án** | Record/reference/compare/diff theo API thư viện | Assertion golden ở CI |

ImageRenderer tạo ảnh từ view hierarchy SwiftUI với môi trường mô phỏng, còn XCUI screenshot chụp app đang chạy trong Simulator/device. Hai ảnh có thể **khác font rendering, safe area, platform view hoặc animation timing**; không dùng một baseline duy nhất cho cả hai loại renderer.

### 6.2. SwiftUI component có dữ liệu cố định

```swift
import SwiftUI

struct ReceiptSummaryCard: View {
    let receiptID: String
    let pendingCount: Int

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Phiếu \(receiptID)")
                .font(.headline)
            Text("Đang chờ đồng bộ")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Text("\(pendingCount) mục chưa gửi")
                .font(.body)
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(red: 1.0, green: 0.94, blue: 0.78))
        .accessibilityIdentifier("receipt-summary")
    }
}
```

Fixture phải gồm ID, count, locale và theme rõ ràng. Với preview/snapshot test, không để card tự gọi API hoặc đọc thời gian hiện tại; parent nên truyền một **view state** đã cố định. Màu vàng trong ví dụ chỉ là dữ liệu test, không thay design tokens/accessibility review ở production.

### 6.3. Render SwiftUI bằng `ImageRenderer`

Trong iOS/Xcode hỗ trợ `ImageRenderer`:

```swift
import SwiftUI
import UIKit

@MainActor
func renderReceiptCard() -> UIImage? {
    let content = ReceiptSummaryCard(
        receiptID: "F-019",
        pendingCount: 3
    )
    .environment(\.locale, Locale(identifier: "vi_VN"))
    .environment(\.colorScheme, .light)
    .environment(\.sizeCategory, .medium)

    let renderer = ImageRenderer(content: content)
    renderer.proposedSize = ProposedViewSize(
        width: 360,
        height: 170
    )
    renderer.scale = 2.0
    return renderer.uiImage
}
```

Đây là **render/capture**, chưa so với baseline. `ImageRenderer.uiImage` có thể không phù hợp với mọi loại view phụ thuộc UIKit/AppKit, media surface, remote assets hoặc môi trường view đang chạy thực. Cần kiểm ảnh tạo ra **khác nil**, đúng width/height và cùng profile trước khi compare. `renderer.scale` ảnh hưởng số pixel; cùng 360 points với scale 2 khác kích thước pixel so với scale 3.

### 6.4. UIKit snapshot bằng `UIGraphicsImageRenderer`

```swift
import UIKit

@MainActor
func renderUIKitView(
    _ view: UIView,
    size: CGSize,
    scale: CGFloat
) -> UIImage {
    view.frame = CGRect(origin: .zero, size: size)
    view.setNeedsLayout()
    view.layoutIfNeeded()

    let format = UIGraphicsImageRendererFormat()
    format.scale = scale
    format.opaque = false

    let renderer = UIGraphicsImageRenderer(
        size: size,
        format: format
    )
    return renderer.image { _ in
        view.drawHierarchy(
            in: CGRect(origin: .zero, size: size),
            afterScreenUpdates: true
        )
    }
}
```

Đặt kích thước và layout trước khi render; nếu view cần window/trait collection hoặc system appearance thực, nên dựng `UIHostingController`/`UIViewController` trong environment test phù hợp. Một `drawHierarchy` của view offscreen **không bảo đảm** bắt mọi blur, video, camera/Metal và UIKit controls như screenshot cửa sổ thật. Khi cần kiểm surface, chuyển sang capture thiết bị/renderer chuyên dụng.

### 6.5. XCTest UI: lưu screenshot thành attachment

```swift
import XCTest

final class ReceiptScreenUITests: XCTestCase {
    func testOfflineReceiptScreenshotEvidence() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-ui-testing",
            "-fixture-receipt-offline",
            "-AppleLanguages", "(vi)",
            "-AppleLocale", "vi_VN"
        ]
        app.launch()

        let banner = app.staticTexts["offline-banner"]
        XCTAssertTrue(banner.waitForExistence(timeout: 5))

        let image = app.screenshot()
        let attachment = XCTAttachment(screenshot: image)
        attachment.name = "receipt-offline-vi"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
```

Để ví dụ chạy, **ứng dụng test target phải tự hỗ trợ** các fixture launch arguments và gắn `accessibilityIdentifier` phù hợp. Các launch arguments về locale có thể phụ thuộc test runner/platform; kiểm cấu hình Simulator và việc ứng dụng có override locale riêng. Capture attachment chỉ cho ta **evidence khi test chạy**; muốn golden assertion cần thêm tool comparator hoặc snapshot-testing framework và reference đã duyệt.

**Không cho phép `-ui-testing` trở thành cách bypass authentication/IAP/security kích hoạt được trong bản phát hành**. Test fixtures nên nằm trong debug/test configuration an toàn, không lộ dữ liệu sản phẩm.

### 6.6. SnapshotTesting library cho SwiftUI/UIKit

Một lựa chọn cộng đồng phổ biến là thư viện **SnapshotTesting** (Point-Free). Cú pháp minh họa theo API các bản hỗ trợ SwiftUI image strategies:

```swift
import XCTest
import SwiftUI
import SnapshotTesting

final class ReceiptCardGoldenTests: XCTestCase {
    @MainActor
    func testReceiptCardLight() {
        let view = ReceiptSummaryCard(
            receiptID: "F-019",
            pendingCount: 3
        )
        .environment(\.locale, Locale(identifier: "vi_VN"))
        .environment(\.colorScheme, .light)

        assertSnapshot(
            of: view,
            as: .image(layout: .fixed(width: 360, height: 170)),
            named: "receipt-card__vi__light"
        )
    }
}
```

Đây là **API của thư viện bên ngoài, không phải XCTest tích hợp sẵn**. Chi tiết overload, trait/layout strategy, baseline location, cách record và xử lý screenshot diff phụ thuộc **phiên bản package**; khi dự án nâng Swift/Xcode hoặc thư viện, kiểm API được package cung cấp. Một test chụp SwiftUI qua thư viện và một XCUIApplication test chụp màn live **không có cùng contract pixel**.

### 6.7. iOS traits, safe area và Dynamic Type

Muốn test các biến thể:

- Với SwiftUI component, truyền `.environment(\.colorScheme, …)`, `.environment(\.locale, …)` và Dynamic Type environment theo mục tiêu.
- Với UIKit, dùng trait collection/appearance trong host controller và kiểm screen size; snapshot view tự dựng không luôn kế thừa trait của Simulator.
- Để test keyboard, navigation bar, sheet, safe area hay split view, dùng **UI test chạy app thật** thay vì chỉ `ImageRenderer` của card.
- Chọn một số iPhone/iPad profiles có nhiều người dùng hoặc từng gặp lỗi, không render toàn bộ mọi OS/device mỗi PR.

Xcode/Simulator, iOS version và text rendering cần được **pin/version trong metadata**; vàng/đỏ vì font fallback đổi không có nghĩa UI source code mới sai, nhưng cũng không nên ignore nếu glyph của người dùng bị cắt trong production.

### 6.8. Screenshot pixel và VoiceOver là hai loại bằng chứng khác nhau

Một ảnh iOS có thể hiển thị icon nút rõ nhưng VoiceOver không có accessibility label, hoặc thứ tự focus không thể dùng. Golden phải đi cùng XCT UI assertions/human accessibility review:

```swift
let button = app.buttons["confirm-receipt"]
XCTAssertTrue(button.exists)
XCTAssertTrue(button.isHittable)
// Kiểm nhãn/semantics của control theo UX contract riêng.
```

Tương tự, chữ hiển thị “Thanh toán thành công” không chứng minh Apple StoreKit entitlement đã verify; screenshot chỉ kiểm trình bày khi trạng thái giả được cấp vào view.

## 7. Comparator: chính xác pixel, ngưỡng và khác biệt cảm nhận

### 7.1. Trước tiên phải cùng kích thước và màu

Ảnh actual và baseline cần:

1. Cùng **width, height** tính bằng pixel.
2. Cùng orientation/viewport/crop rectangle.
3. Cùng cách xử lý **alpha, màu nền và color profile** (ví dụ chuẩn hóa về không gian màu phù hợp).
4. Cùng device/OS/renderer profile theo policy.
5. Có dữ liệu ảnh hợp lệ, không phải placeholder/transparent do capture bug.

Nếu khác width/height, phải báo `PROFILE_MISMATCH` hoặc **layout-size regression**, không tự resize rồi chấm pass. Việc “align” ảnh bằng dịch chuyển vài pixel cũng có thể **che chính lỗi canh lề** cần bắt.

### 7.2. Exact pixel difference

Cho ảnh baseline và actual cùng kích thước `W × H`, xét **mọi pixel thuộc vùng compare**. Một pixel khác nếu ít nhất một channel màu khác giá trị, thì:

```text
TotalPixels = W × H
ComparedPixels = TotalPixels − MaskedPixels
DifferentPixels = number of compared pixels deemed different
DiffFraction = DifferentPixels / ComparedPixels
DiffPercent = 100 × DiffFraction
```

Với exact compare, channel threshold bằng 0. Cách này rất nhạy với antialiasing, font smoothing, color-space differences: một thay đổi 1 đơn vị red tại nhiều chữ có thể tạo diff dày đặc dù người dùng khó nhận ra.

### 7.3. Per-channel tolerance và tỷ lệ mismatch

Một comparator đơn giản có thể coi một pixel là khác nếu:

```text
max(
    abs(R_actual − R_base),
    abs(G_actual − G_base),
    abs(B_actual − B_base),
    abs(A_actual − A_base)
) > ChannelTolerance
```

Rồi cho pass nếu `DiffFraction <= AllowedDiffFraction`. Hai thresholds kiểm **hai loại nhiễu**:

- **ChannelTolerance** bỏ qua khác biệt màu rất nhỏ của một pixel.
- **AllowedDiffFraction** giới hạn số pixel khác còn lại.

Không được suy hai thresholds giống nhau hoặc cộng bù cho nhau. Ngưỡng `per channel = 4` và `allowed pixel fraction = 0.0025` là **dữ kiện minh họa**, không phải ngưỡng chính thức của Android, Apple hay thư viện.

### 7.4. Ví dụ phân số và ngưỡng

Ảnh 800×600 = **480.000 pixels**. Mask một vùng thời gian động 200×100 = **20.000 pixels**, còn **460.000 pixels được so**. Sau khi áp channel tolerance, có 840 pixel thuộc vùng so sánh bị khác:

```text
TotalPixels        = 800 × 600     = 480,000
MaskedPixels       = 200 × 100     = 20,000
ComparedPixels     = 480,000 − 20,000 = 460,000
DifferentPixels    = 840
DiffFraction       = 840 / 460,000 ≈ 0.00182609
DiffPercent        ≈ 0.182609%

AllowedDiffFraction = 0.0025 = 0.25%
AllowedDifferentPixels = 0.0025 × 460,000 = 1,150

840 <= 1,150 → PASS by pixel-ratio policy.
```

Kết quả này chỉ là **pass theo comparator đã chọn**, không bảo đảm màn đúng về nghiệp vụ hay accessibility. Nếu 840 pixels nằm trọn trên một giá sản phẩm bị thay từ “100.000 ₫” thành “10.000 ₫”, tỷ lệ thấp vẫn có thể che một lỗi nghiêm trọng. Với text/payment/permission cần **assert semantic text riêng hoặc region stricter threshold**.

### 7.5. Bảng trade-offs comparator

| Cách so | Điểm mạnh | Hạn chế | Dùng khi |
|---|---|---|---|
| **Pixel exact** | Đơn giản, rất nhạy, dễ định vị | False positive vì font/antialias | Môi trường render được pin nghiêm ngặt |
| **Channel tolerance** | Bỏ khác biệt màu nhỏ | Có thể bỏ màu đổi nhẹ có ý nghĩa | Pixel render có nhiễu nhỏ |
| **Pixel mismatch fraction** | Giới hạn số pixel khác | Vẫn có thể bỏ lỗi nhỏ nhưng critical | Kèm region/semantic assertions |
| **Mean absolute error (MAE)** | Tổng hợp độ lớn sai khác | Cân bằng sai khác lớn nhỏ, mất thông tin vị trí | Theo dõi drift hoặc dùng cùng diff map |
| **SSIM/perceptual** | Đo cấu trúc hình ảnh gần cảm nhận hơn | Có thể bỏ text nhỏ, phụ thuộc implementation | Regression thị giác rộng, cần review |
| **Region-based** | Ngưỡng riêng cho header/CTA/text | Cần định nghĩa vùng ổn định | Màn nhiều khu vực có criticality khác nhau |
| **Mask động** | Loại timestamp/random avatar khỏi diff | Mask quá rộng có thể che bug | Chỉ vùng bất định không thể cố định |
| **Semantic assertion** | Bắt giá/text/state độc lập pixel | Không kiểm clipping/spacing | Bổ sung golden cho thông tin quan trọng |

Không có một comparator “thông minh” nào hoàn toàn thay **human review diff** khi UI thật sự thay đổi.

### 7.6. MAE, SSIM và vấn đề thông tin vị trí

MAE có thể tính trung bình sai khác RGB chuẩn hóa, ví dụ:

```text
MAE_RGB = Σ_over_compared_pixels (|ΔR| + |ΔG| + |ΔB|)
          / (3 × 255 × ComparedPixels)
```

Giá trị từ 0 đến 1 cho RGB 8-bit sau khi đã xử lý color-space/alpha phù hợp. SSIM đánh giá độ tương đồng cấu trúc bằng những cửa sổ lân cận; hai công cụ cùng tên SSIM có thể khác config. **Không đưa ngưỡng 0.99 từ dự án A sang dự án B mà không hiệu chuẩn**.

Một ảnh đổi vị trí icon 3 px có thể có SSIM rất cao nhưng lỗi alignment rõ rệt. Ngược lại một font renderer mới có thể tạo nhiều pixel differences mà UI vẫn hợp lệ. Giữ **heatmap/region review**, không chỉ một scalar score.

### 7.7. Những vùng không nên mask

Không mask:

- Nút thanh toán, giá/đơn vị tiền tệ và điều khoản thuê bao.
- Warning “Chưa đồng bộ” hoặc error/permission message.
- CTA chính trên form, spinner blocking layer, trạng thái destructive action.
- Thông tin bảo mật/tenant/account nếu golden dùng để bắt lộ dữ liệu.
- Khu vực focus/keyboard che nội dung quan trọng.

Mask hợp lý cho **avatar random fixture chưa thể cố định** hoặc **đồng hồ system chrome không thuộc mục tiêu test**. Tốt hơn vẫn là **làm dữ liệu deterministic** thay vì mask cả một khối lớn.

### 7.8. Vùng nhỏ quan trọng có threshold nghiêm hơn

Giả sử màn 600×400, trong đó price card 120×60 cần kiểm nghiêm ngặt và background decor có threshold nới hơn. Có thể dùng:

```text
Price region:
    assert exact price text via UI semantics
    assert visual region mismatch <= 0.05%

Decor region:
    assert pixel mismatch <= 0.50%

Whole screen:
    compare overall layout geometry;
    fail if viewport changed unexpectedly
```

Ngưỡng trên chỉ minh họa. Không cho tổng diff thấp ở vùng decor bù cho giá bị che. Tốt hơn dùng **mỗi region một assertion** và một **overall constraint**; muốn thay baseline phải review riêng critical region.

### 7.9. Từ binary diff đến ba ảnh review

Khi fail, xuất **baseline**, **actual** và **diff/heatmap** kèm legend:

```mermaid
flowchart LR
    B["Approved baseline"] --> C["Comparator"]
    A["Actual screenshot"] --> C
    M["Profile + region masks + thresholds"] --> C
    C --> D["Diff mask/heatmap + numerical metrics"]
    D --> R["Review: intentional or regression?"]
    R --> FIX["Fix UI"]
    R --> OK["Approve updated golden"]
```

Một heatmap minh bạch có thể dùng overlay magenta cho pixel mismatches, nhưng **màu highlight diff không được dùng như kết luận tự động**. Reviewer cần thấy ảnh thật, vị trí vùng khác và context thiết kế.

## 8. Quản lý golden baseline như một phần của sản phẩm

### 8.1. Golden là artifact được quản trị, không chỉ là file PNG

Một baseline cần tối thiểu:

- **Test identity:** component/screen, trạng thái, fixture và mục tiêu.
- **Render identity:** platform/OS, screen dimensions, density/scale, locale, fontScale/Dynamic Type, theme, renderer version.
- **Comparison policy:** exact/tolerance/perceptual/regions/masks và threshold đã được duyệt.
- **Source history:** commit, phiên bản toolchain, người phê duyệt, lý do thay đổi.
- **Image integrity:** checksum/content address để biết file tham chiếu bị đổi ngoài quy trình.

Một mẫu manifest minh họa:

```yaml
goldenId: receiving-form__error__ios-compact__dark__vi-VN
screen: receiving-form
state: validation-error
fixtureVersion: 3
platform: ios
renderer: swiftui-image-renderer
deviceProfile: iphone-compact-profile-A
osProfile: ios-simulator-profile-A
pixelWidth: 720
pixelHeight: 340
scale: 2.0
locale: vi-VN
theme: dark
dynamicType: medium
comparison:
  mode: region-based
  maxMismatchFraction: 0.0025
  maxChannelDelta: 4
  masks: []
approvedBy: design-and-mobile-review
```

Đây là **schema nội bộ giả định**, không phải YAML do XCTest, SnapshotTesting hay Android Gradle Plugin tự tạo. Cần chọn convention ổn định và **không lưu tên file goldens ngoài những đường dẫn được dự án phê duyệt**.

### 8.2. Cách tổ chức reference files

Một cấu trúc *minh họa cho dự án ứng dụng*, không phải thư mục bài học:

```text
visual-tests/
  android/
    compact-light/
      receiving-form__ready.png
      receiving-form__error.png
      offline-banner__pending.png
    tablet-dark/
      receiving-form__ready.png
  ios/
    iphone-light/
      receiving-form__ready.png
      receipt-card__pending.png
    ipad-dark/
      receiving-form__ready.png
  manifests/
    visual-profiles.yml
    reference-approvals.yml
```

Có thể lưu baseline trong Git khi file ít/nén tốt, hoặc artifact store có version/checksum khi bộ ảnh lớn. Quan trọng là **PR versioned changes dễ review**, không tạo các file ảnh nhị phân không thể truy vết và không quên vòng đời lưu trữ.

### 8.3. Quy trình cập nhật có trách nhiệm

1. CI phát hiện `DIFFERENT`, tải lên baseline/actual/diff + metadata.
2. Người sửa xác nhận **thay đổi code nào** tạo diff.
3. Reviewer có trách nhiệm thiết kế/UX kiểm từng ảnh, chú ý critical region, font lớn, dark/RTL.
4. Nếu regression, **sửa code**, không update reference.
5. Nếu đổi thiết kế có chủ đích, **phê duyệt baseline** và mô tả trong PR.
6. Với đổi OS/font renderer, tạo **profile mới hoặc migration plan**, không ghi đè baseline profile cũ khi app còn hỗ trợ runtime cũ.
7. Sau approval, chạy lại snapshot tests với toolchain/profile đúng.
8. Giữ audit trail gồm source commit, checksum và lý do thay đổi.

**Cấm** nút “Accept all goldens” như cách phản xạ khi suite đỏ. Trong tổ chức lớn có thể hỗ trợ bulk approval cho thay đổi font/tokens toàn hệ thống, nhưng phải có **review theo nhóm vùng, sample kiểm đủ và sign-off**.

### 8.4. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
|---|---|
| Mobile developer | Viết fixture/test, tìm nguyên nhân render diff và sửa code |
| Design system/UX | Xác nhận khác biệt visual có chủ đích, typography/token/spacing |
| QA/test engineering | Định nghĩa coverage, device matrix, threshold, flaky triage |
| Security/privacy | Không để ảnh golden/report lộ tên/số đơn hàng/PII/secret |
| Release owner | Quyết định có chặn phát hành khi visual high-risk fail |

Approval nên thuộc **người hiểu UI/UX của màn**, không mặc định để author tự duyệt mọi thay đổi trong PR. Với thay đổi nhạy cảm như giá thuê bao/permission message, cần review nội dung/logic bên cạnh ảnh.

### 8.5. Baseline update khác baseline migration

- **Update do UI intentional:** thay reference của *cùng profile* vì design đã đổi.
- **Migration do runtime thay đổi:** tạo/cập nhật reference theo *profile mới*, ví dụ iOS/Android font renderer hoặc OS target mới.
- **Regeneration do test infrastructure:** có thể đổi nhiều ảnh vì tool; phải phân tích liệu **visual output có còn đúng** chứ không chỉ tin regenerate.

Không gắn “mọi ảnh khác sau nâng Xcode = harmless”; OS renderer có thể thật sự làm clipping ở Dynamic Type lớn. Migration chỉ được chấp thuận sau **sample review critical states**, rồi mở rộng theo policy.

### 8.6. Đổi package/toolchain phải có kế hoạch

Khi cập nhật Android Gradle Plugin, Compose, Roborazzi/Paparazzi, Kotlin, Xcode, SwiftUI hoặc SnapshotTesting:

1. Chạy baseline hiện tại với **toolchain cũ và mới** trên fixtures mẫu.
2. Lưu tỷ lệ diff và vùng ảnh có xu hướng đổi.
3. Tách khác biệt font/render khỏi thay đổi code UI.
4. Review các màn critical bằng người thật.
5. Chọn baseline profile mới và migration PR có audit.
6. Không trộn cập nhật hàng nghìn golden với refactor UI khác nếu có thể tách.

Việc pin runtime không có nghĩa mãi mãi không update; nó giúp **mỗi lần update được chủ động kiểm chứng**.

## 9. CI/CD: chạy lúc nào, artifacts và release gates

### 9.1. Chia bộ kiểm theo chi phí và giá trị

| Stage | Visual tests nên chạy | Mục đích |
|---|---|---|
| **Local** | Component/screen golden bị ảnh hưởng | Fast feedback khi sửa UI |
| **PR** | Golden trọng yếu, design-system, changed screens; UI semantics checks | Chặn regression nhanh và review diff |
| **Merge** | Full component + representative screen set | Kiểm integration với code của nhóm |
| **Nightly** | Thêm dark/RTL/large font/device profiles và randomized screens có kiểm soát | Bao phủ biến thể, không làm PR quá chậm |
| **Pre-release** | Thiết bị thật, min supported OS, upgrade, edge-to-edge, keyboard, accessibility | Chặn lỗi người dùng thật gặp |
| **Production** | Crash/ANR/feedback, analytics của màn bị lỗi, canary/rollback | Phát hiện những thứ golden chưa bao phủ |

Một app có 50 component goldens cực nhanh và chỉ 5 screen goldens quan trọng có thể đặt phần lớn ở PR; app có 1.000 whole-device screenshots nên dùng **phân tầng**. Không áp “toàn bộ screenshot tests chạy trong PR” mà không đo critical path.

### 9.2. Pipeline giả định

```text
PR:
    compile + lint + unit semantics
    render 40 critical goldens on pinned renderer
    compare
    if diff: publish triple images and metadata
    block merge for unreviewed critical visual diff

Merge:
    render design-system and 120 representative screens

Nightly:
    4 device profiles × selected light/dark/large-text
    broader localization/accessibility checks

Pre-release:
    real-device smoke + manual visual sampling
    verify no stale baseline approvals
```

Không cần tool phải chạy qua GitHub Actions hay một CI cụ thể; dùng cùng một **test manifest, profile, threshold và artifact contract** trên local và CI để giảm chênh lệch “local xanh, CI đỏ”.

### 9.3. Tính thời gian khi chạy song song

Giả sử 60 goldens, mỗi ảnh mất **0,8 giây** render+compare trung bình và startup renderer mất **20 giây**:

```text
Sequential stage duration:
    startup 20 + 60 × 0.8 = 68 seconds.

If 3 independent workers each handle 20 images,
and startup cost is shared as 20 seconds:
    duration = 20 + max(20 × 0.8, 20 × 0.8, 20 × 0.8)
             = 36 seconds.
```

Đây là **mô hình bài toán**. CI thật có thể phải boot simulator riêng cho mỗi worker, tạo cache/font riêng, trả giá startup trên từng lane hoặc bị queue; không copy kết quả lý tưởng như đo đạc thực. Nếu một stage chạy trên device farm, thời gian đặt máy/ảnh upload có thể lớn hơn thời gian compare.

### 9.4. Lưu artifacts khi pass/fail

Khi fail nên giữ tối thiểu:

- `baseline.png` phiên bản chính xác đang so.
- `actual.png` từ job thất bại.
- `diff.png` hoặc heatmap có scale/legend.
- `manifest.json/yml` hoặc metadata snapshot (OS, density, locale, theme, font scale, renderer, tool version).
- `metrics.json` (compared pixels, mismatches, fraction, region-specific).
- Build SHA/test ID/logs và lý do đánh dấu profile mismatch nếu có.

Khi pass không nhất thiết lưu toàn bộ ảnh mỗi run; lưu số liệu và sample artifact theo retention policy, để tiết kiệm dung lượng. **Không upload ảnh chụp có dữ liệu khách hàng thật** vào public CI artifact, PR comment hoặc cộng đồng.

### 9.5. Chính sách gate cho diff

| Trạng thái | Quyết định |
|---|---|
| Missing/invalid golden | Fail test config, yêu cầu baseline review |
| Wrong dimensions/profile | Fail capture/profile, điều tra |
| Minor known platform artifact trong ngưỡng đã phê duyệt | Pass + ghi metrics nếu policy cho |
| Diff ngoài ngưỡng ở màn phụ | Fail hoặc nightly ticket theo risk policy |
| Diff ở giá/đăng nhập/quyền truy cập/CTA chính | **Block** cho đến khi review và pass |
| Intentional redesign đã approve | Update baseline có audit và rerun |
| Screenshot test flaky chưa rõ nguyên nhân | Điều tra, không tự quarantine critical |

Không suy ra bảo mật từ golden: app trả dữ liệu account A dưới B là **security failure** cần backend/UI assertions, cho dù screenshot image diff nhỏ hay trông “hợp lý”.

### 9.6. Flaky screenshot tests và rerun

Nguyên nhân thường gặp: ảnh được chụp khi loading chưa kết thúc, chữ chưa load font, network avatar từ CDN, animation frame bất định, thay wall clock/locale/OS patch. Trình tự debug:

1. So metadata và kích thước giữa pass/fail.
2. Nhìn heatmap: diff tập trung trên cursor/time/avatar hay trên toàn font?
3. Rerun **để chẩn đoán**, không dùng pass-on-rerun để xóa lỗi trước đó.
4. Sửa fixture/synchronization/font/clock, không tăng threshold bừa.
5. Nếu pixel renderer drift có căn cứ, quản lý profile migration.
6. Nếu critical text bị cắt dù intermittent, ưu tiên sửa sản phẩm.

**Flaky không luôn là lỗi test.** Một layout race khi keyboard xuất hiện có thể thật sự gây lỗi hiếm ở production; chỉ có điều kiện tái hiện và dữ liệu quan sát mới phân loại chính xác.

### 9.7. Baseline review không được lẫn với code review hình thức

Một pull request đổi 80 PNG và 4 dòng code có thể là **risk đáng xem kỹ hơn** PR chỉ đổi 4 dòng code. Reviewer nên có một bảng *changed snapshots* gồm test profile, **ảnh trước/ảnh sau/diff**, metrics và justification per group. Yêu cầu product/design sign-off khi thay đổi làm người dùng hiểu sai trạng thái thanh toán/offline.

## 10. Phân tích khác biệt: root cause thay vì “accept image”

### 10.1. Mẫu quan sát heatmap

| Dạng diff | Giả thuyết | Kiểm tra tiếp |
|---|---|---|
| Chỉ khác một khối timestamp | Timezone/clock fixture không cố định | Inject fixed clock |
| Toàn bộ vùng text có viền diff mỏng | Font anti-alias/OS patch | So toolchain/renderer/profile |
| Text bị đổi dòng ở cuối button | FontScale/width/padding/locale | Assert CTA hittable, font metrics |
| Cả ảnh lệch sang phải 8px | Insets/layout direction/window size | Kiểm safe area và root size |
| Background toàn màn khác màu | Dark mode/dynamic color | Fix theme test config hoặc review tokens |
| Spinner nằm vị trí khác | Captured animation frame | Freeze animation/explicit UI state |
| Ảnh avatar thay nhưng phần khác ổn | Remote random asset | Bundled fixture hoặc localized mask |
| Image actual trắng/trong suốt | Capture sai node/surface chưa render | Capture failure, không update golden |
| Một vùng CTA biến mất | Regressions có thể chặn thao tác | Fail critical, kiểm interaction/a11y |
| Nhiều PNG thay sau upgrade tool | Renderer migration | So old/new on fixed fixtures |

### 10.2. Một quy trình triage cụ thể

Ví dụ diff màn offline sau PR đổi typography:

1. CI báo `DIFFERENT` 1,8% pixel ở compact phone, còn tablet chỉ 0,03%.
2. Review diff: vùng CTA/button/text tập trung ở cạnh phải.
3. Kiểm fixture: locale vi-VN, fontScale 1,3, OS profile đúng.
4. Dùng UI test kiểm button text/role, accessibility label và có thể bấm.
5. Nếu CTA bị cắt, sửa layout dùng flexible sizing/scroll, rồi render lại.
6. Nếu thay đổi design intentional và CTA vẫn usable, reviewer approve golden cho **compact profile**.
7. Không lấy golden tablet để overwrite compact; mỗi profile có reference riêng.

### 10.3. Đừng so ảnh đã bị vô tình crop

Ví dụ actual capture trùng baseline **ở top 700px** nhưng đáy 100px bị crop làm nút không hiển thị. Nếu comparator tự crop cả hai về 700px, nó có thể báo pass. Bắt buộc assert **expected dimensions và capture bounds**, rồi mới so pixel. Khi mục tiêu là test scroll content, chụp nhiều viewport/state hoặc dùng scroll-to-element assertions thay vì bỏ phần dưới.

### 10.4. So sánh theo region quan trọng

Với màn nhập kho, chia:

```text
Header        → layout alignment, account context
Form fields   → labels, error indicators, spacing
Items list    → rows, quantities, truncation
Sync banner   → OFFLINE/PENDING/SYNCED visually distinct
Bottom CTA    → visible, legible, clickable
System chrome → compare only if test requires
```

Nếu một vùng danh sách dài khác vì dữ liệu fixture, fix data; nếu thay đổi product UI có chủ đích, update đúng region/profile. Không cho khu vực danh sách ít quan trọng bù trừ khác biệt ở bottom CTA.

### 10.5. Regression thật có thể có rất ít pixel khác

Giả sử text giá “1.000.000 ₫” bị thành “100.000 ₫”, tổng diff chỉ 60 pixel trong màn 1.000×2.000 (0,003%). Golden toàn màn với allowed 0,1% vẫn pass. **Giải pháp:** semantic text assertion giá theo store/backend fixture, cộng region-level visual assertion nghiêm ngặt. Một **ngưỡng thấp** không hoàn toàn thay việc hiểu thông tin nào là critical.

## 11. Giao diện thích ứng và khả năng truy cập

### 11.1. Kích thước màn quan trọng hơn số model điện thoại

Một thiết bị Android có thể chạy multiwindow; iPad có thể ở split view; font có thể phóng rất lớn. Đối với visual regression, nên định nghĩa **viewport class** có ý nghĩa (compact, medium, expanded) và **accessibility font size**, không chỉ gắn tên điện thoại. Device model cụ thể vẫn hữu ích cho notch, insets, system bars hoặc lỗi hardware/OEM.

| Profile | Mục tiêu golden | Thêm phép kiểm |
|---|---|---|
| Compact phone, portrait | CTA, form fields, line break | Scroll/hittability |
| Compact + large text | Nội dung/CTA không bị cắt | TalkBack/VoiceOver, focus |
| Medium phone, dark | Color tokens, button contrast | Semantics/error states |
| Tablet/iPad landscape | Pane spacing, adaptive grids | Navigation, split view |
| Android foldable/resize | Responsive reflow, hinge-safe area | Resize/state retention |
| iPad split view | Container width thay đổi | Interaction/keyboard/scroll |

Không cần chụp **mọi** kích thước theo từng pixel; chụp các breakpoint, cả ngay trước và sau breakpoint quan trọng khi layout dùng adaptive rules.

### 11.2. FontScale và Dynamic Type là dữ liệu test

Một button vừa với text ở Android fontScale 1.0 nhưng có thể bị cắt ở 1.8; iOS Dynamic Type accessibility size còn lớn hơn. Cần test:

- Text wrapping đúng thay vì ellipsis ở nội dung quan trọng.
- Nút thao tác vẫn hiển thị/scroll tới được.
- Error message vẫn kết nối với field và không che keyboard.
- Tab bar/navigation labels không overlap.
- Touch target không bị co lại dưới ngưỡng UX/accessibility được sản phẩm áp dụng.

Golden có thể phát hiện vấn đề hình ảnh; UI tests/manual audit phải kiểm **người dùng có thể thao tác**. Một golden của màn “đã scroll đến bottom” có thể hữu ích nếu CTA nằm dưới fold.

### 11.3. RTL, locale và số dài

Với RTL, cần xem thứ tự icon/text, placement nút back, chip và label. Đừng tự flip ảnh golden LTR thành RTL rồi coi là expected; nhiều icon có quy tắc mirroring riêng. Tạo fixture locale RTL thực, kiểm behavior/semantics và golden đúng runtime.

Với tiền tệ/số lượng, dấu phân cách, khoảng trắng, ký hiệu tiền và chữ số có thể đổi theo locale. Dữ liệu phải được **format từ cùng locale fixture**, không hardcode text từ thiết bị của người viết test.

### 11.4. Screenshot không đo accessibility toàn diện

| Khía cạnh | Golden có thể gợi ý | Cần test thêm |
|---|---|---|
| Contrast | Phát hiện màu nhìn khác | Contrast ratio/UX review theo chuẩn dự án |
| Truncation | Nhìn text bị cắt | Element text/value/accessible name |
| Focus order | Không thể thấy chắc từ ảnh tĩnh | UI automation/VoiceOver/TalkBack |
| Screen reader label | Không có trong pixel | Accessibility semantics assertions |
| Touch targets | Ước lượng bố cục | Hittability và kích thước hit area |
| Motion sensitivity | Ảnh tĩnh không thể chứng minh | Reduce Motion/animation behavior |
| Keyboard navigation | Không thể từ một ảnh | UI interaction tests |

Nguyên tắc: ảnh golden là **một nguồn bằng chứng**, không thay semantic tree, keyboard/focus, voice reader và review thiết kế.

### 11.5. Kiểm trạng thái loading, empty và error

Một màn tốt có thể có năm goldens nhưng chỉ cần một số:

1. **EMPTY**: icon và hướng dẫn thêm dữ liệu đọc được.
2. **READY**: danh sách có ảnh/giá/nhãn dài representative.
3. **ERROR**: thông báo kỹ thuật được chuyển thành hành động của người dùng.
4. **OFFLINE**: dữ liệu nháp còn, trạng thái chưa đồng bộ rõ ràng.
5. **LOADING**: placeholder/skeleton không che content khi render.

Nếu chỉ chụp READY, không phát hiện banner lỗi tràn màn hoặc nút retry bị che. Tuy nhiên, không cần chụp LOADING trên 8 thiết bị nếu chỉ một component shared và không có rủi ro responsive riêng.

## 12. Các luồng mobile dễ gây visual false positive

### 12.1. Offline-first và trạng thái đồng bộ

Khi mất mạng, app vẫn có thể hiển thị phiếu cũ và icon “đang đồng bộ”. Chụp trạng thái OFFLINE có fixture cố định:

```text
network = OFFLINE
localForms = [F-019, F-020]
outbox = [OP-42 PENDING]
serverUpdates = NONE
visibleBanner = "Chưa đồng bộ: 1 phiếu"
primaryAction = "Xem phiếu"
```

Golden kiểm **cách hiển thị**, nhưng để chắc số phiếu đúng phải có unit/integration assert outbox state. Nếu ảnh actual có số “1 phiếu” giống baseline nhưng backend đã gửi trùng, golden vẫn xanh; cần test idempotency riêng.

### 12.2. Permission denied và system dialog

Trong screenshot test component, có thể đưa ViewModel vào trạng thái `CAMERA_PERMISSION_DENIED` để kiểm màn giải thích quyền truy cập. Nhưng system permission dialog của Android/iOS:

- Do OS render, tùy locale/version.
- Có thể xuất hiện sau API request hoặc không xuất hiện nếu đã hỏi trước.
- Không nên pixel-perfect compare với golden của OS khác.
- Quan trọng hơn là test **tap "Cấp quyền" → OS flow**, denied/permanently denied, return từ Settings và UI fallback.

Hãy dùng UI/device automation có kiểm soát cho system dialog; golden của **màn giải thích do app sở hữu** mới là baseline ổn định.

### 12.3. Camera, video, Map và media

Camera/video/Map view có ảnh từ hardware/provider, tọa độ, ánh sáng và frame timestamp; chụp pixel trong CI thường không deterministic. Tách:

1. **Component golden** cho overlay controls, guides, buttons, labels.
2. **Adapter/permission tests** cho camera/map availability.
3. **Device visual/manual/automated checks** cho preview thật trên hardware representative.

Nếu ứng dụng dùng mock camera frame/static map tile cho screenshot test, **ghi rõ đây là fixture**. Không báo “đã test camera trên device thật” khi thực ra chỉ render JPEG.

### 12.4. Push notifications và dynamic content

Push banner system-generated có thể do OS quản lý, xuất hiện/ẩn theo Focus, permission, foreground policy. Không dùng nó làm golden chính cho app screen. Kiểm payload/deep-link/inbox logic bằng integration; chụp **in-app notification center UI** với fixture cố định. Test OS notification banner trên một số thiết bị, chú trọng nội dung riêng tư ở lock screen, không đòi pixel-perfect giữa mọi OS.

### 12.5. In-app purchases và paywall

Paywall có giá/thuế/tiền tệ/offer từ Google Play/App Store, nên **không hardcode price trong golden rồi coi đó là chính sách giá**. Với visual test:

- Fake store ProductDetails/StoreKit Product ở tầng UI với display prices/terms xác định.
- Golden theo long title, free trial/disclosure, locale/dark/large text.
- Assert semantic text và CTA labels riêng.
- Sandbox integration kiểm giá/phases/recovery theo API thật ở các môi trường test được phép.

Golden chỉ chứng minh UI của **dữ liệu giả** trông đúng. Nó không chứng minh giao dịch đã thu phí, refund hay entitlement grant hợp lệ.

### 12.6. Background/scene lifecycle và ảnh chụp sai thời điểm

Android Activity recreate, iOS scene foreground/background, SwiftUI navigation hoặc WorkManager/BGTaskScheduler có thể làm state thay đổi khi screenshot chụp. Với visual tests:

- Snapshot một trạng thái xác định thông qua fake repository.
- Device UI flow: background/relaunch, await state đã phục hồi, sau đó capture nếu mục tiêu là hình ảnh sau recovery.
- Không chờ background scheduler “sau đúng 30 giây” rồi fail: OS không bảo đảm lịch như vậy.
- Nếu app chỉ lưu state trong RAM, golden được chụp trước process kill không chứng minh persistence; cần integration DB.

### 12.7. Trạng thái nhạy cảm và dữ liệu cá nhân

Ảnh screenshot có thể chứa account email, customer name, ảnh camera, barcode, GPS, hóa đơn; test artifacts thường được lưu trên CI hoặc gửi qua PR. Nguy cơ không chỉ sản phẩm, mà **bản thân bộ test** làm lộ dữ liệu. Quy tắc:

1. Chỉ dùng **synthetic/test fixture data**.
2. Che/không log purchase tokens, session tokens, mã xác thực, PII thật.
3. Kiểm quyền truy cập artifact store và retention.
4. Không cho public PR nhận screenshot có dữ liệu production.
5. Nếu cần test privacy redaction, dùng fixture có canary strings giả và assert chúng **không xuất hiện** ở UI/ảnh logs.

## 13. Ma trận 100 tình huống kiểm thử visual regression

Mã `VIS-001` đến `VIS-100` là **test objectives** và oracle. Không bắt buộc tạo 100 test methods hay 100 E2E. Chọn thành phần/thiết bị/môi trường phù hợp rủi ro; nhiều mục thuộc **test setup, security, CI policy hoặc review**, không phải pixel comparator.

### 13.1. Nhận diện test và phạm vi

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-001 | Screenshot capture không golden | Không báo là golden match |
| VIS-002 | Screenshot bằng `XCTAttachment` | Evidence, không tự compare |
| VIS-003 | UI behavior click đúng nhưng text bị cắt | Visual test phát hiện; behavior test không đủ |
| VIS-004 | Golden match nhưng label accessibility thiếu | Semantic test phát hiện |
| VIS-005 | Android component và whole-device screenshot | Hai profile/phạm vi khác nhau |
| VIS-006 | iOS ImageRenderer và XCUIApplication screenshot | Không so trực tiếp như cùng renderer |
| VIS-007 | Capture empty/ready/error | Explicit state fixture |
| VIS-008 | Cùng screen với dark/light | Reference riêng |
| VIS-009 | Screenshot test có fake backend | Không gọi là full backend E2E |
| VIS-010 | Test case thiếu review owner | Baseline governance báo incomplete |

### 13.2. Fixture, clock và dữ liệu động

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-011 | Date “5 phút trước” biến theo CI | Fixed clock |
| VIS-012 | Avatar từ CDN thay ảnh | Bundled fixture |
| VIS-013 | Remote product list reorder | Deterministic sorted fixture |
| VIS-014 | Animation spinner khác frame | Freeze/controlled phase |
| VIS-015 | Cursor blink khi capture | Blur hoặc captured phase cố định |
| VIS-016 | Loading→ready race | Await semantic READY before screenshot |
| VIS-017 | PermissionDenied fake UI | Capture đúng state |
| VIS-018 | Random ID trong text | Inject deterministic ID |
| VIS-019 | Timezone locale khác CI host | Explicit timezone/locale |
| VIS-020 | Test account fixture đổi mỗi run | Synthetic stable fixtures |

### 13.3. Android Compose và Views

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-021 | `onNodeWithTag().captureToImage()` | Đúng subtree/component |
| VIS-022 | `onRoot().captureToImage()` | App root content theo Compose |
| VIS-023 | Bitmap dimensions >0 | Capture hợp lệ nhưng chưa compare |
| VIS-024 | Actual 1080px vs baseline 360px | PROFILE_MISMATCH, không resize pass |
| VIS-025 | Dark theme đổi token | Diff đúng profile, review |
| VIS-026 | Material dynamic color từ wallpaper | Fixed palette profile |
| VIS-027 | Android screenshot preview plugin | Versioned reference tasks |
| VIS-028 | View.draw(Canvas) chụp SurfaceView camera | Không giả content đầy đủ; chọn PixelCopy/device |
| VIS-029 | Compose subtree không chụp system bars | Phân biệt content vs whole-device |
| VIS-030 | FontScale lớn làm CTA bị che | Critical golden + interaction test |

### 13.4. iOS SwiftUI/UIKit/XCUI

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-031 | ImageRenderer scale 2 vs 3 | Different pixel profile |
| VIS-032 | SwiftUI locale vi_VN | Deterministic text layout |
| VIS-033 | UIKit view chưa layout | Capture failure/sync layout first |
| VIS-034 | UIView renderer không có camera preview | Device capture khi cần |
| VIS-035 | XCTest attachment screenshot | Không nhầm golden assertion |
| VIS-036 | SnapshotTesting third-party record/compare | Review approved reference |
| VIS-037 | iPhone compact + Dynamic Type large | Text wrap/CTA usable |
| VIS-038 | iPad split view resize | Responsive screen golden/UI test |
| VIS-039 | SwiftUI safe area khác UIKit snapshot | Profile/scope rõ |
| VIS-040 | VoiceOver focus order | UI accessibility test, không chỉ pixel |

### 13.5. Pixel comparator và masks

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-041 | Baseline dimensions khác actual | NOT_COMPARABLE |
| VIS-042 | Color profile/alpha khác | Normalize hoặc fail config |
| VIS-043 | Exact diff của font anti-alias | Có thể false positive |
| VIS-044 | Per-channel tolerance = 4 | Pixel diff rule theo max channel delta |
| VIS-045 | Allowed mismatch fraction 0,25% | Dùng mẫu số unmasked |
| VIS-046 | Mask timestamp nhỏ | Exclude đúng region không quan trọng |
| VIS-047 | Mask phủ cả CTA | Reject mask policy |
| VIS-048 | SSIM cao nhưng price text sai | Semantic text assertion |
| VIS-049 | Thay đổi 8px safe-area | Geometry/region diff phát hiện |
| VIS-050 | MAE thấp nhưng payment number sai | Không pass chỉ theo MAE |
| VIS-051 | Heatmap fail không có baseline image | Artifact incomplete |
| VIS-052 | Reviewer chỉ thấy một scalar percent | Yêu cầu triple images/metadata |

### 13.6. Golden quản trị và migration

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-053 | Golden mới chưa được duyệt | NO_BASELINE, request review |
| VIS-054 | Intentional redesign đã approve | Update reference cùng profile |
| VIS-055 | Real regression làm CTA mất | Fix UI, không update baseline |
| VIS-056 | OS renderer nâng version | Profile migration review |
| VIS-057 | 80 images đổi sau đổi font toolchain | Sample critical images + owner sign-off |
| VIS-058 | “Accept all” không review | Release policy từ chối |
| VIS-059 | Golden tên giống nhưng fixture khác | Manifest mismatch |
| VIS-060 | File PNG reference đổi ngoài workflow | Checksum/audit phát hiện |
| VIS-061 | Design sign-off thay màu token | Record reason/approval |
| VIS-062 | Old OS vẫn được support | Không xóa baseline old profile tùy tiện |
| VIS-063 | PR đổi cả toolchain và UI redesign | Tách migration để dễ triage |
| VIS-064 | Baseline artifact bị mất | Missing golden, không mặc định pass |

### 13.7. Responsive, offline và accessibility

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-065 | Compact phone fontScale 1.8 | CTA không cắt/che |
| VIS-066 | Tablet landscape | Adaptive grid đúng |
| VIS-067 | iPad split view narrow | Reflow và scroll đúng |
| VIS-068 | Android foldable resize | State không mất khi reflow |
| VIS-069 | RTL layout | Direction và icons đúng quy tắc |
| VIS-070 | Long Vietnamese string | Không overflow/truncate critical |
| VIS-071 | Screen reader label invisible | Semantics test phát hiện |
| VIS-072 | Dark/high contrast | Readable text và golden representative |
| VIS-073 | Offline PENDING banner | Visual khác SYNCED rõ ràng |
| VIS-074 | Network loading ảnh chưa xong | Wait READY/test asset |
| VIS-075 | Permission OS dialog trên iOS mới | UI/device behavior test |
| VIS-076 | Camera preview hardware khác mock | Không suy mock test thành device verified |
| VIS-077 | Push notification lock screen PII | Privacy device review |
| VIS-078 | Paywall display price dài | UI golden + store contract |
| VIS-079 | Account A data trong ảnh khi B login | Security failure, không chỉ diff metric |
| VIS-080 | Form keyboard che Submit | Device/UI test cùng targeted screenshot |

### 13.8. CI, artifacts và chi phí

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-081 | Critical golden diff trong PR | Block hoặc approved change |
| VIS-082 | Nightly expanded locale/device matrix | Coverage vượt PR smoke |
| VIS-083 | Actual screenshot có PII thật | Security check và artifact access |
| VIS-084 | Artifacts thiếu toolchain metadata | Không thể reproduce, fail evidence policy |
| VIS-085 | 3 runners song song độc lập | Critical path theo longest lane |
| VIS-086 | CI queue/device boot có dependency | Không dùng max độc lập đơn giản |
| VIS-087 | Screenshot flaky do cursor | Fix fixture/phase, không nới ngưỡng |
| VIS-088 | Screenshot diff do regression race | Điều tra sản phẩm, không auto-quarantine |
| VIS-089 | Retry xanh che initial fail | Giữ cả hai kết quả trong báo cáo |
| VIS-090 | Reviewer approve baseline không có lý do | Audit incomplete |

### 13.9. Release và giám sát chất lượng

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| VIS-091 | App upgrade đổi typography | Golden migration + device review |
| VIS-092 | Min supported OS bị text clipping | Pre-release gate |
| VIS-093 | Dark theme error banner mất contrast | Design/accessibility review |
| VIS-094 | Status bar icon không đọc được edge-to-edge | Device-specific whole-window test |
| VIS-095 | Camera/Map blank khi real device | Hardware test, không chỉ golden |
| VIS-096 | Onboarding screenshot sai locale | Test fixture and golden localization |
| VIS-097 | Login failed error message bị che | UI semantic/hittability + screenshot |
| VIS-098 | Test environment leak tài khoản/test secrets | Reject/cleanup and artifact retention |
| VIS-099 | Visual test pass nhưng outbox trùng | Backend idempotency integration cần riêng |
| VIS-100 | Incident visual mới trong production | New targeted regression case + baseline review |

### 13.10. Đếm và sử dụng ma trận đúng cách

Một test method có thể kiểm nhiều trạng thái; một mã `VIS-070` có thể triển khai trên ba locale, tạo ba executions. **100 mã mục tiêu không có nghĩa 100 ảnh, 100 executions hay 100 E2E**. Khi chọn thực hiện, ghi test fixture, capture scope, profile, comparison rule, oracle, artifact policy, owner và test stage. Bắt đầu từ **màn/biến thể có hậu quả cao** chứ không chạy mọi tổ hợp cho đủ số.

## 14. Bài thực hành: thiết kế visual regression pipeline cho ứng dụng kho

### 14.1. Quy ước của sáu nhánh

Sáu nhánh **A–F độc lập**, cùng lấy bối cảnh Kho Di Động nhưng **không cộng dữ kiện giữa các nhánh**. Mọi ảnh đều là fixture giả không chứa PII; không có thay đổi dữ kiện ngầm. Các mốc pixel tính theo **kích thước ảnh actual/baseline cùng profile**. Threshold theo bài là **dữ kiện giả định** và chỉ dùng để giải đề, không phải chuẩn Android/iOS.

Định nghĩa trong bài:

```text
ComparedPixels = Width × Height − MaskedPixels
DiffFraction = DifferentUnmaskedPixels / ComparedPixels
DiffPercent = 100 × DiffFraction

PASS only if DiffFraction <= AllowedFraction
AND there is no mandatory critical-region failure.

CI wall-clock for independent parallel lanes:
    Overhead + max(lane durations)

CI wall-clock for one sequential runner:
    Overhead + sum(lane durations)
```

### 14.2. Nhánh A — So khớp một screenshot có vùng timestamp bị mask

Màn **Phiếu nhập kho** có baseline và actual cùng kích thước **800×600 px** và metadata trùng hoàn toàn. Chỉ một vùng đồng hồ động hình chữ nhật **200×100 px** bị mask; không có mask khác, không overlap. Pixel comparator đã áp **channel tolerance = 4** và đếm được **840 khác biệt ở phần không mask**. Ngưỡng cho toàn màn là **`AllowedFraction = 0.0025` (0,25%)**, và không có critical-region rule bổ sung trong nhánh A.

Câu hỏi:

1. Tổng số pixel và số pixel bị mask?
2. Có bao nhiêu pixel được đem so?
3. Tỷ lệ diff (fraction và %) là bao nhiêu?
4. Số pixel khác tối đa vẫn pass theo ngưỡng là bao nhiêu?
5. Với 840 pixels khác, kết quả pass hay fail?
6. Nếu tăng số pixel khác thành **1.300** (giữ mọi thứ khác), pass hay fail? Diff% mới?
7. Nếu bỏ mask nhưng giữ nguyên 840 pixels không mask và **giả sử vùng timestamp có thêm 6.000 pixel khác**, tỷ lệ toàn màn là bao nhiêu? Có nên cứ mask mọi vùng lớn cho pass không?

### 14.3. Nhánh B — Ma trận golden tăng nhanh

Một màn có:

| Trục | Số biến thể |
|---|---:|
| UI state (empty/loading/ready/error/offline) | 5 |
| Theme (light/dark) | 2 |
| Viewport (compact/medium/tablet) | 3 |
| Locale (vi/en) | 2 |
| Font scale (normal/large) | 2 |

Giả định đây là **một nền tảng**, mỗi tổ hợp đầy đủ sinh một ảnh. Ứng dụng có **12 màn** như vậy. PR chỉ chọn **24 goldens đại diện** cho cả 12 màn; nightly có thể chạy bộ khác rộng hơn. Không xét device/OS profiles phụ ngoài bảng.

Câu hỏi:

1. Một màn có bao nhiêu ảnh nếu kiểm full cross-product?
2. 12 màn có bao nhiêu ảnh?
3. 24 goldens đại diện bằng bao nhiêu phần trăm số ảnh của full product?
4. Chụp 24/total ảnh có nghĩa đã giảm đúng cùng tỷ lệ rủi ro không?
5. Nếu một màn thanh toán chỉ đúng ở compact+large-font+vi, cần chọn test thế nào thay vì sampling ngẫu nhiên?
6. Có phải một screenshot baseline “universal” dùng cho Android và iOS được không? Vì sao?

### 14.4. Nhánh C — Ngân sách CI bốn lanes

Nhóm chọn **4 lanes độc lập**, được giả định có 4 runners ngay từ đầu; thời lượng test lanes là:

| Lane | Công việc | Duration |
|---|---|---:|
| L1 | Compose component snapshots | 3 phút |
| L2 | Android device screen tests | 6 phút |
| L3 | SwiftUI component snapshots | 9 phút |
| L4 | iOS UI screenshot smoke | 14 phút |

Overhead chung (artifact consolidation) là **2 phút**, cộng **một lần sau khi tất cả lanes hoàn tất**. Nếu chỉ có một runner, lanes phải chạy nối tiếp và overhead vẫn 2 phút. Không có queue/dependency khác.

Câu hỏi:

1. Wall-clock với bốn runners?
2. Wall-clock nếu chỉ có một runner?
3. Chạy song song tiết kiệm bao nhiêu phút?
4. Lane nào là critical path?
5. Nếu iOS smoke từ **14 phút tăng lên 18 phút**, wall-clock song song mới là bao nhiêu?
6. Vì sao khi CI thật có simulator boot/queue/dependency, công thức đơn giản có thể sai?

### 14.5. Nhánh D — Đếm đỏ trong visual CI

Một bộ visual test được chạy **300 executions** trong tuần. Lần chạy đầu có **24 executions đỏ**, được điều tra thành ba loại **không chồng lấn**:

- **15 executions** vì timestamp/remote fixture không cố định.
- **6 executions** phát hiện **layout regression thật** (CTA text clipped).
- **3 executions** vì OS color profile của runner khác cấu hình golden.

Các lần còn lại xanh ngay lần đầu. Giả định nhóm sửa hoàn toàn **18 failures không phải lỗi sản phẩm** (15 fixture + 3 environment) mà số lần chạy vẫn 300 và 6 regressions thực vẫn tồn tại.

Câu hỏi:

1. Observed red rate?
2. Fixture-related red rate?
3. Real layout regression red rate?
4. Environment/profile red rate?
5. First-run green rate?
6. Sau khi sửa 18 failures không thuộc sản phẩm, red rate mới theo mẫu số cũ?
7. Có nên tăng threshold tới mức sáu CTA regressions cũng “pass” không?
8. Rerun xanh có được xóa log lần fail đầu không?

### 14.6. Nhánh E — Whole-image pass nhưng critical region fail

Golden và actual đều có kích thước **1.200×800 px**. Ba vùng mask **không chồng lấn** lần lượt có diện tích **10.000, 20.000 và 30.000 pixels**. Sau khi bỏ masks, số pixel khác (đã áp channel tolerance) là **1.350 pixels**. Ngưỡng mismatch toàn màn là **0,20%**.

Trong phần được compare có một **vùng nút thanh toán 100×80 px**, không overlap mask. Vùng này có **32 pixels khác**, ngưỡng riêng **0,10%**. Diff của vùng nút **đã nằm trong 1.350 pixels khác toàn màn**, không cộng lần thứ hai.

Câu hỏi:

1. Tổng ảnh, tổng mask và số pixels được compare?
2. Tỷ lệ mask là bao nhiêu phần trăm của ảnh?
3. Mismatch toàn màn là bao nhiêu %? Ngưỡng toàn màn cho phép tối đa bao nhiêu pixels?
4. Whole-image check pass/fail?
5. Vùng CTA có bao nhiêu pixels? Mismatch % và số pixel cho phép trong vùng là bao nhiêu?
6. Kết quả **cuối cùng** của bài test khi áp cả hai assertions?
7. Vì sao không dùng whole-image pass để bỏ qua CTA?
8. Nếu có semantic assertion về đúng text giá nhưng pixel vẫn khác ở CTA, có thể kết luận chắc chắn không có lỗi layout không?

### 14.7. Nhánh F — Phân loại 42 ảnh diff trước khi duyệt

Một PR làm **42 screenshot goldens đổi ảnh**. Sau điều tra từng ảnh, nhóm thấy bốn nhóm loại trừ nhau:

| Nhóm | Số ảnh | Nguyên nhân |
|---|---:|---|
| F1 | 12 | Intentional redesign có spec và đã được UX chấp thuận |
| F2 | 8 | Khác rendering vì nâng iOS simulator OS; app còn hỗ trợ profile cũ |
| F3 | 4 | Lỗi thật: nút xác nhận bị cắt trên compact device |
| F4 | 18 | Timestamp/avatar fixture không ổn định |

Policy: F1 có thể update **baseline cùng profile** sau review; F2 cần tạo **baseline mới cho OS profile mới** sau reviewer sign-off và giữ profile cũ; F3 phải sửa UI; F4 phải sửa fixture. Không có ngoại lệ tự động bulk approve.

Câu hỏi:

1. Tổng 42 có được phân nhóm đầy đủ không?
2. Bao nhiêu ảnh có thể **update baseline cùng profile** sau approval?
3. Bao nhiêu baseline **cho profile mới** có thể cần tạo sau migration review?
4. Bao nhiêu ảnh phải sửa UI, bao nhiêu ảnh phải sửa fixture?
5. Tổng ảnh có thể thay đổi reference sau **đúng quy trình review/migration** là bao nhiêu? Có phải được auto accept hết không?
6. Nếu tool tự ghi đè 42 ảnh thành actual trước khi reviewer xem, điều gì bị mất?
7. Có nên xóa baseline OS profile cũ khi ứng dụng còn hỗ trợ phiên bản đó?

### 14.8. Bài nộp thực hành

Học viên chuẩn bị một **visual testing plan** cho một màn nhập kho và một màn thanh toán gồm:

1. Danh sách states, fixture IDs, device/theme/locale/font profiles và lý do lựa chọn theo rủi ro.
2. Một golden của **component**, một golden của **screen**, và một test UI semantics/hittability cho CTA.
3. Phân biệt Android Compose capture, iOS ImageRenderer/XCTest capture, và nơi project cần thêm comparator plugin/library.
4. Một manifest profile + comparison rule/region masks, giải thích các biến đã được cố định.
5. Quy trình baseline review có owner, artifacts baseline/actual/diff, approval audit.
6. CI stages PR/merge/nightly/pre-release và kế hoạch xử lý false positives.
7. Đáp án A–F với **số học, đơn vị và kết luận rõ**, không cộng dữ kiện giữa nhánh.
8. Tối thiểu **3 unit/semantic tests, 3 visual component/screen tests và 8 device/accessibility/OS checks**, chọn từ `VIS-001`..`VIS-100`.

## 15. Đáp án và cách tự đối chiếu

### 15.1. Nhánh A — Pixel diff sau khi mask

```text
TotalPixels = 800 × 600 = 480,000
MaskedPixels = 200 × 100 = 20,000
ComparedPixels = 480,000 − 20,000 = 460,000

DifferentPixels = 840
DiffFraction = 840 / 460,000 ≈ 0.001826087
DiffPercent ≈ 0.1826087%

AllowedFraction = 0.0025
AllowedDifferentPixels = 460,000 × 0.0025 = 1,150

840 <= 1,150  → PASS.
```

Khi khác biệt tăng thành **1.300 pixels**, fraction = 1.300/460.000 ≈ 0,002826087; **0,2826087% > 0,25%**, nên **FAIL**.

Nếu bỏ mask, giả định vùng timestamp có thêm 6.000 pixels khác, tổng khác là **840 + 6.000 = 6.840 pixels** trên 480.000 pixels; tỷ lệ **6.840/480.000 = 0,01425 = 1,425%** → fail ngưỡng 0,25%. Mask hợp lý với timestamp không thể cố định, nhưng nếu mask phủ CTA hoặc giá thì có thể bỏ lọt regression; nên **inject fixed clock** trước khi mask.

### 15.2. Nhánh B — 1.440 goldens nếu nhân đủ tổ hợp

```text
One screen:
    5 states × 2 themes × 3 devices × 2 locales × 2 font scales
    = 120 screenshots

12 screens:
    120 × 12 = 1,440 screenshots

24 selected / 1,440 full = 1/60
Selection = 1.666666...% ≈ 1.67% of all configurations.
```

**1,67% số cấu hình không có nghĩa 1,67% chất lượng/rủi ro được bảo đảm**. Một critical case `compact + large font + vi-VN` với thông tin thanh toán dài có thể bắt lỗi mà hàng trăm screenshot theme/default khác không bắt. Cần chọn **risk-specific mandatory combinations** cộng representative sampling. Android và iOS có renderer/font/safe-area khác nhau; không dùng cùng golden ảnh cho cả hai nền tảng dù nội dung UI tương tự.

### 15.3. Nhánh C — 16 phút song song, 34 phút nối tiếp

```text
Parallel:
    2 + max(3, 6, 9, 14)
    = 2 + 14
    = 16 minutes.

Sequential:
    2 + 3 + 6 + 9 + 14
    = 2 + 32
    = 34 minutes.

Savings:
    34 − 16 = 18 minutes.

Critical lane:
    L4 = iOS screenshot smoke = 14 minutes.

If L4 rises to 18 minutes:
    2 + max(3, 6, 9, 18) = 20 minutes.
```

Công thức chỉ đúng với **4 runners đồng thời, không queue/dependency và overhead chung cộng một lần**. Thực tế simulator boot và device-farm queue có thể làm critical path dài hơn; phải đo wall-clock/p95 và dependency graph, không chỉ lấy tổng số test methods.

### 15.4. Nhánh D — 8% đỏ ban đầu, trong đó 2% là regression thật

```text
Total executions = 300
Initial failures = 24
Fixture-related failures = 15
Real layout regressions = 6
Runner color-profile failures = 3
Initial green executions = 300 − 24 = 276

Observed red rate = 24 / 300 × 100 = 8.00%
Fixture-related red rate = 15 / 300 × 100 = 5.00%
Real regression red rate = 6 / 300 × 100 = 2.00%
Runner environment red rate = 3 / 300 × 100 = 1.00%
First-run green rate = 276 / 300 × 100 = 92.00%

After fixing 18 non-product failures
  (assuming the same 300 executions and 6 real failures):
    remaining red = 6
    red rate = 6 / 300 × 100 = 2.00%.
```

Sáu layout regressions làm CTA bị cắt phải được **sửa UI hoặc review visual design**, không nới ngưỡng cho pass. Một rerun xanh là dữ liệu chẩn đoán timing/fixture; **không xóa bản ghi lần fail đầu** hoặc tuyên bố suite 100% ổn định. Mẫu số 300 là **test executions**, không phải 300 người dùng hoặc 300 screenshot IDs duy nhất.

### 15.5. Nhánh E — Toàn màn pass nhưng nút thanh toán fail

```text
TotalPixels = 1,200 × 800 = 960,000
MaskedPixels = 10,000 + 20,000 + 30,000 = 60,000
ComparedPixels = 960,000 − 60,000 = 900,000
Masked fraction = 60,000 / 960,000 = 6.25%

Whole-screen:
    DifferentPixels = 1,350
    DiffPercent = 1,350 / 900,000 × 100 = 0.15%
    Allowed = 0.20%
    Maximum mismatches = 900,000 × 0.0020 = 1,800
    1,350 <= 1,800 → PASS.

Critical payment CTA region:
    RegionPixels = 100 × 80 = 8,000
    DifferentPixels = 32
    DiffPercent = 32 / 8,000 × 100 = 0.40%
    Allowed = 0.10%
    Maximum mismatches = 8,000 × 0.0010 = 8
    32 > 8 → FAIL.

Final decision = FAIL
because BOTH whole-screen and region checks are mandatory.
```

**Không cộng 32 pixels lần thứ hai vào 1.350**, vì chúng đã nằm trong toàn màn. Whole-image pass không được bù cho critical-region fail. Nếu semantic assertion xác nhận text giá đúng, vẫn có thể có lỗi **CTA bị cắt, icon phủ text, color contrast hoặc hit target**, nên cần xem ảnh diff và hành vi trước khi kết luận không có regression.

### 15.6. Nhánh F — 42 ảnh được phân loại, không phải 42 baseline được thay ngay

```text
F1 intentional redesign (same profile) = 12
F2 new OS profile rendering migration   = 8
F3 real layout regressions             = 4
F4 nondeterministic fixture failures   = 18

Total = 12 + 8 + 4 + 18 = 42.

Reference changes allowed after the correct approval process:
    Same-profile updates = 12
    New-profile baselines = 8
    Potential total       = 20

Do not update reference as a fix for:
    Actual layout bug = 4
    Nondeterministic fixture = 18
    Total requiring source/fixture work = 22.
```

**20** là số reference update/create **có thể thực hiện sau review và kiểm chứng**, không phải số ảnh CI được phép tự động accept. Khi overwrite cả 42 ảnh, team mất **bằng chứng regression**, khả năng phân biệt OS migration với lỗi source, lịch sử quyết định của design và khả năng tái hiện trên OS cũ. Vì app còn hỗ trợ OS profile cũ, phải **giữ reference cũ** theo retention/support policy.

### 15.7. Tám câu hỏi đúng/sai để tự kiểm

1. “Lưu `XCTAttachment(screenshot:)` là đã có golden assertion.” — **Sai**, mới capture evidence.
2. “Exact-pixel compare pass chứng minh người dùng bấm được button.” — **Sai**, cần interaction test.
3. “Khi ảnh khác kích thước, cứ resize actual cho khớp.” — **Sai** nếu dimensions là một phần contract UI.
4. “Có thể dùng một golden PNG cho Android và iOS cùng màn.” — **Không mặc định**, renderer/fonts khác.
5. “Golden thay đổi có chủ đích vẫn cần review.” — **Đúng**.
6. “Dùng mask cho nút thanh toán để bớt diff.” — **Không nên**, đây là critical region.
7. “Môi trường CI khác font nhưng UI source không đổi thì có thể phát sinh false positive.” — **Đúng**.
8. “Ảnh chỉ khác 0,005% pixel luôn là lỗi không đáng quan tâm.” — **Sai**, khác biệt có thể nằm ở giá hoặc quyền người dùng.

## 16. Anti-patterns: những cách làm visual test mất ý nghĩa

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Screenshot capture xong coi test visual đã pass | Không có baseline/compare | Có comparator và approved golden |
| Chỉ kiểm width/height của bitmap | Không biết UI trông đúng không | Visual assertions/actual-diff review |
| Update mọi ảnh golden mỗi khi CI fail | Che regression, không còn guard | Human approval + audit |
| “Accept all” diff không xem ảnh | Có thể duyệt lỗi CTA/price | Review per critical region/group |
| Dùng cùng golden cho Android và iOS | Renderer, font, safe area khác | Platform-specific profiles |
| Dùng ảnh chung cho mọi OS/fontScale | False positives và bỏ lỗi responsive | Versioned device/render profiles |
| Actual khác dimensions thì auto resize | Che clipping và geometry bug | Fail profile/layout, sửa capture hoặc UI |
| Pixel exact cho mọi device OS | Nhiễu antialias/fonts | Pin renderer hoặc region/tolerance đã duyệt |
| Threshold rất lớn để giữ CI xanh | Bỏ text bị cắt, icon mất | Fix deterministic config, strict critical regions |
| Chỉ nhìn SSIM scalar score | Lọt chữ sai nhỏ nhưng quan trọng | Semantic + heatmap/regions |
| Dùng toàn màn diff ratio làm phép kiểm giá | Giá khác ít pixel vẫn pass | Assert text giá và strict region |
| Mask toàn bộ header/footer/CTA | Mất vùng quan trọng | Mask tối thiểu hoặc fixture ổn định |
| Remote avatar ảnh thật trong golden | Thay đổi ngẫu nhiên, PII | Bundled synthetic asset |
| Dùng current time trong text “5 phút trước” | Diff mỗi run | Fixed clock/timezone |
| Chụp khi API request chưa xong | Loading/ready race | Wait semantic READY/fake repository |
| Chụp animation giữa frame ngẫu nhiên | Flaky | Freeze/controlled phase |
| Chờ `Thread.sleep(3000)` cho UI ready | CI lúc đỏ lúc xanh | Condition-based synchronization |
| Cursor blink/keyboard tự nhiên | Golden không ổn định | Explicit focus state |
| Không khóa theme khi Material Dynamic Color | Wallpaper quyết định màu | Fixed palette/test theme |
| Chỉ test light mode | Không thấy dark/contrast lỗi | Representative dark tests |
| Chỉ test font thường | Large text CTA bị che | FontScale/Dynamic Type variants |
| Chỉ test một locale | Tiếng Việt dài/RTL overflow | Locale representative |
| Đo accessibility bằng screenshot duy nhất | Không thấy VoiceOver/TalkBack labels | Semantic/interaction tests |
| Tin View.draw(Canvas) chụp được camera | Surface độc lập bị bỏ sót | PixelCopy/device capture |
| Tin SwiftUI ImageRenderer chụp OS permission dialog | Không phải live system UI | XCUI/device test |
| Chụp app content rồi gọi là full-device test | Không thấy status bars/insets | Explicit capture scope |
| Chỉ test happy path READY | Error/offline/empty UI lỗi | State-specific fixtures |
| UI golden offline pass nên sync đúng | UI có thể đúng trong khi DB sai | Repository/outbox integration |
| Golden paywall pass nghĩa mua hàng an toàn | Không kiểm Store transaction | StoreKit/Play Billing sandbox |
| Lấy baseline của renderer mới thay old profile | Thiết bị cũ còn supported | Versioned OS baselines |
| Nâng Xcode và redesign đồng thời rồi accept hàng loạt | Không phân biệt nguyên nhân | Tách migration/review |
| Test golden dùng production ảnh/người dùng | Lộ dữ liệu qua CI artifacts | Synthetic/test tenants |
| Artifacts public không có retention | PII/ảnh tồn tại lâu | Access control, redaction, retention |
| Không lưu actual/diff khi fail | Developer không thể debug | Triple artifacts + metadata |
| Chỉ upload diff không baseline/reference | Không biết target là gì | Baseline+actual+diff |
| Chỉ lưu tên ảnh, không renderer/OS/density | Không tái hiện được | Manifest metadata |
| Test trên local OS khác CI pinned runtime | Local xanh, CI đỏ | Reproduce with same profile |
| Rerun xanh thì xóa lần đỏ | Che flaky/layout race | Initial fail preserved, triage |
| Quarantine visual security/payment tests vì nhiễu | Ship lỗi hiển thị nghiêm trọng | Fix fixture/infrastructure, keep gate |
| Dùng 2.400 ảnh mọi PR và không ai review | Pipeline chậm, approvals hời hợt | Risk-based subset/nightly |
| Đếm PNG là số lượng bug đã ngăn | Số test không đo giá trị thực | Risk-to-test traceability |
| Không kiểm code/asset license khi dùng screenshot | Rủi ro bản quyền/ảnh cá nhân | Licensed synthetic fixtures |
| Bỏ geometry assertions vì perceptual metric cao | Align/crop bug có thể pass | Explicit dimensions/region layout |
| Chụp screenshot sau app process kill nhưng không test DB | Mất trạng thái durable vẫn lọt | Persistence/relaunch integration |

### 16.1. Dấu hiệu ngưỡng so sánh đang không phù hợp

**Quá nghiêm:** mỗi PR đổi vài glyph render cũng làm hàng trăm goldens fail, dù không có thay đổi UI. Hãy kiểm toolchain/locale/font/profile trước, rồi cân nhắc threshold per-region nhỏ có dữ liệu so sánh.

**Quá lỏng:** đổi kích thước CTA, bỏ icon cảnh báo hoặc thay một chữ số giá vẫn pass. Phải thêm semantic assertions/geometry/critical-region strict rules; không chỉ giảm một số threshold tổng thể vì có thể vẫn bỏ lỗi cục bộ.

**Không hiệu chuẩn:** lấy threshold của một thư viện/thiết bị đem áp cho tất cả sản phẩm. Cần thu dữ liệu **phân bố diff của các runs ổn định**, so với **regressions đã biết**, chọn mức chấp nhận có review và kiểm lại sau upgrade renderer.

### 16.2. Cách phân biệt UI bug với test infrastructure bug

Một diff do font renderer đổi **có thể** cần cập nhật baseline, nhưng nếu font mới làm CTA bị cắt thì đó là **sản phẩm không thích ứng** trên runtime mới. Do đó không dựa duy nhất vào “code UI không đổi” để gắn nhãn false positive. Xem:

1. Actual device/runtime profile của người dùng có được hỗ trợ không?
2. Diff có ảnh hưởng khả năng đọc/bấm/trạng thái không?
3. Baseline cũ có còn là thiết kế đúng cho profile mới?
4. Bug có tái hiện trên simulator/device phù hợp?
5. Cần sửa UI, fixture, comparator hay bản golden mới?

## 17. Checklist triển khai cho dự án Android và iOS

### 17.1. Định nghĩa trường hợp kiểm thử

1. [ ] Liệt kê critical screens/components và visual failure modes.
2. [ ] Mỗi golden có test ID, trạng thái, fixture và owner.
3. [ ] Phân biệt screenshot capture, golden assertion, UI semantics và E2E.
4. [ ] Không suy một screenshot xanh chứng minh backend/data flow đúng.
5. [ ] Chọn component/screen/device capture theo mục tiêu.
6. [ ] Có representative READY, ERROR, EMPTY, OFFLINE states khi cần.
7. [ ] Có màn nhỏ và text dài/font lớn cho CTA quan trọng.
8. [ ] Có dark theme và high-contrast accessibility checks theo policy.
9. [ ] Có locale vi-VN, en-US và RTL nếu sản phẩm hỗ trợ.
10. [ ] Mỗi ảnh có oracle/baseline review rõ ràng.

### 17.2. Render và fixture ổn định

11. [ ] Fixed clock/timezone cho text tương đối và ngày giờ.
12. [ ] Synthetic dataset, không gọi production backend.
13. [ ] Remote images/avatars đổi thành bundled test assets.
14. [ ] Fake repository trả đúng UI state trước capture.
15. [ ] UI settle bằng semantics/state wait, không chỉ fixed sleep.
16. [ ] Animations/cursor được điều khiển tại phase xác định.
17. [ ] Font family/version và locale được ghi trong profile.
18. [ ] Android density/fontScale/Material Dynamic Color kiểm soát.
19. [ ] iOS Dynamic Type/color scheme/trait collection được kiểm soát.
20. [ ] Không để system time/battery/network icon chi phối component golden.
21. [ ] Capture scope và dimensions được kiểm trước compare.
22. [ ] Screenshot đã lưu đúng color space/alpha policy.

### 17.3. Android

23. [ ] Compose snapshot dùng correct semantics node/root theo phạm vi.
24. [ ] Phân biệt `captureToImage` và actual golden comparison.
25. [ ] Preview screenshot plugin/third-party library pin version phù hợp.
26. [ ] View-based rendering đã measure/layout và không giả capture surface.
27. [ ] Camera/Map/video/surface dùng selected device integration tests.
28. [ ] Edge-to-edge/window insets có whole-screen cases khi quan trọng.
29. [ ] FontScale, orientation, tablet/foldable được chọn theo usage/risk.
30. [ ] Android permission dialog được test như OS UI behavior, không chỉ golden.

### 17.4. iOS

31. [ ] ImageRenderer/UIKit renderer có size, scale, locale và theme rõ.
32. [ ] View-controller/window/safe-area behavior không bị suy từ offscreen card.
33. [ ] XCUIApplication screenshot đính kèm artifact và nếu cần thêm comparator.
34. [ ] Thư viện SnapshotTesting version và reference location được xác nhận.
35. [ ] iPhone/iPad, split view, dark/Dynamic Type có representative cases.
36. [ ] VoiceOver/reading order và accessibility identifiers được test riêng.
37. [ ] UIKit/SwiftUI embedded media content có hardware/device checks.
38. [ ] Simulator OS/Xcode version được ghi cạnh golden.
39. [ ] Không tạo debug fixture switch bypass security trong release build.

### 17.5. Comparator, mask và quality control

40. [ ] Baseline/actual dimensions/profile phải khớp.
41. [ ] Mismatch fraction dùng **unmasked compared pixels** làm mẫu số.
42. [ ] Channel tolerance có lý do và được review theo renderer.
43. [ ] Threshold không che lỗi text/price/CTA critical.
44. [ ] Có region-based strict assertions nếu màn có thông tin nhạy cảm.
45. [ ] Masks chỉ dành vùng động không thể deterministic và không ảnh hưởng quyền.
46. [ ] Không auto-resize/crop actual để làm ảnh pass.
47. [ ] SSIM/MAE/perceptual chỉ là tín hiệu, có visual review.
48. [ ] Diff visualization cho thấy baseline, actual, heatmap và legend.
49. [ ] Semantic/UI interaction tests bổ sung visual assertions.

### 17.6. Baseline governance và CI

50. [ ] Goldens mới cần approval, không tự pass missing baseline.
51. [ ] Mỗi update có review owner, source commit, lý do, checksum.
52. [ ] OS/renderer migration có profile riêng và giữ supported references cũ.
53. [ ] PR chạy subset risk-based; nightly/release mở rộng matrix.
54. [ ] CI artifact gồm images, metrics và environment metadata.
55. [ ] Initial failures/reruns được log riêng; flaky được triage.
56. [ ] Không quarantine critical paywall/privacy/error visual regression tùy tiện.
57. [ ] Artifact store access/retention/redaction bảo vệ dữ liệu test.
58. [ ] Test accounts, screenshots và assets không chứa PII/secrets thật.
59. [ ] Release có review critical screens trên thiết bị đại diện.
60. [ ] Khi có incident visual từ production, tạo regression guard đúng profile/state.

## 18. Tài liệu tham khảo và điểm kiểm tra phiên bản

Các nguồn dưới đây là điểm bắt đầu cho API và tooling. Một số công cụ screenshot testing thay đổi task names, Gradle DSL, record/verify mode, baseline folder và hỗ trợ renderer theo version. **Khi triển khai thực tế, tra tài liệu đúng phiên bản package/Xcode/Android Gradle Plugin đang dùng**.

| Nguồn | Dùng để kiểm tra |
|---|---|
| [Android — Test your app](https://developer.android.com/training/testing) | Tổng quan chiến lược Android testing |
| [Android — Compose testing](https://developer.android.com/develop/ui/compose/testing) | Compose UI assertions, semantics, capture |
| [Android — Compose testing APIs](https://developer.android.com/develop/ui/compose/testing/apis) | Finders, actions, screenshot-related APIs |
| [Android — Synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization) | Idle/animation clock và UI waits |
| [Android — Compose screenshot testing](https://developer.android.com/studio/preview/compose-screenshot-testing) | Preview screenshot workflow và version-specific setup |
| [Android — PixelCopy](https://developer.android.com/reference/android/view/PixelCopy) | Chụp surface/window khi View.draw không đủ |
| [Apple — ImageRenderer](https://developer.apple.com/documentation/swiftui/imagerenderer) | Render SwiftUI offscreen thành ảnh |
| [Apple — UIGraphicsImageRenderer](https://developer.apple.com/documentation/uikit/uigraphicsimagerenderer) | Render UIKit image context |
| [Apple — XCTest](https://developer.apple.com/documentation/xctest) | Assertions, attachments, test runner |
| [Apple — XCUIAutomation](https://developer.apple.com/documentation/xcuiautomation) | App screenshots, interaction, device UI tests |
| [Apple — Accessibility](https://developer.apple.com/accessibility/) | Dynamic Type, VoiceOver và khả năng truy cập |
| [Point-Free Swift SnapshotTesting](https://github.com/pointfreeco/swift-snapshot-testing) | Record/compare image golden cho Swift/iOS |
| [Cash App Paparazzi](https://github.com/cashapp/paparazzi) | Android screenshot testing trên JVM theo thư viện |
| [Roborazzi](https://github.com/takahirom/roborazzi) | Screenshot test/record/verify trên Android |

Tài liệu chính thức thường mô tả **capture/test API**, còn **golden comparison workflow** có thể thuộc package cộng đồng hoặc plugin dự án. Việc dùng screenshot tool không có nghĩa Android/iOS bảo đảm pixel giống nhau giữa các OS hay device renderers. Khóa version, xác minh API và quản lý baseline mới là phần cốt lõi của quy trình.

## 19. Tổng kết

**Snapshot hoặc screenshot testing** mang lại bằng chứng trực quan để phát hiện text bị cắt, layout chồng lấn, font/tokens lệch, lỗi dark mode và nhiều khác biệt mà test logic thuần không thấy. Tuy nhiên, kết quả chỉ đáng tin khi **trạng thái UI, fixture, clock, viewport, font, locale, theme, OS/renderer và thời điểm capture** được kiểm soát. `captureToImage()` hay `XCUIApplication.screenshot()` mới là bước thu ảnh; muốn visual regression cần **reference đã duyệt, comparator có ngưỡng, artifacts diff và người review có trách nhiệm**.

Một chiến lược hiệu quả ưu tiên **component goldens cho design system**, **screen goldens cho trạng thái/màn rủi ro cao** và **selected device/E2E checks** cho permission, keyboard, media, offline và các luồng nhạy cảm. Kết hợp thêm **semantic text, accessibility, hit-target và backend/data assertions** để phát hiện những lỗi mà pixel ratio/SSIM có thể bỏ lọt. Khi runtime đổi, phải phân biệt **baseline migration** với **sửa UI intentional** và **regression** thay vì auto-accept mọi ảnh.

**Điểm cần nhớ:** **Screenshot match không chứng minh ứng dụng đúng; screenshot diff không mặc nhiên là bug.** Hãy giữ môi trường render ổn định, so đúng profile, dùng threshold/region mask có lý do, xem actual–baseline–diff và chỉ cập nhật golden sau review. Chất lượng visual test nằm ở **khả năng phát hiện đúng lỗi với ít nhiễu**, không ở số lượng PNG được tạo ra.







