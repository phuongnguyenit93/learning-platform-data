# Dùng expect và actual để lấy thông tin nền tảng rồi so sánh với cách truyền phụ thuộc qua interface

## Mục tiêu và phạm vi bài lab

Kotlin Multiplatform cho phép common code gọi một khai báo có implementation khác theo target.
`expect/actual` là một cơ chế ngôn ngữ để làm việc đó; interface được truyền qua constructor là một cách thiết kế dependency khác, có thể dùng cùng cơ chế ấy tại composition boundary.
Hai cách không phải hai framework cạnh tranh và không cần loại trừ nhau.
Bài lab giúp bạn tự triển khai, kiểm tra và so sánh chúng bằng một dependency nhỏ: thông tin nền tảng.

Bài thuộc chương **Kotlin Multiplatform thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**.
Phạm vi học phần là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, dữ liệu offline, tác vụ nền và đánh giá lựa chọn đa nền tảng.
Ở bài này, tên hệ điều hành chỉ phục vụ phần giới thiệu/chẩn đoán tối thiểu; nó không quyết định quyền tài khoản, quy tắc tìm kiếm hay kết quả đồng bộ.
Storage và scheduling của sổ tay vẫn ở mỗi nền tảng.

Sau bài học, bạn có thể:

1. Khai báo một expected function trong `commonMain` và actualize nó ở Android/iOS.
2. Phân biệt compiler binding theo target với chọn implementation ở runtime.
3. Đọc lỗi thiếu actual, sai package, sai signature và actual trùng theo source-set hierarchy.
4. Thiết kế cùng capability bằng interface và constructor injection thủ công.
5. Dùng fake trong `commonTest` mà không thay một global platform state.
6. Kết hợp expected factory với interface khi cần cấu hình mặc định native và consumer dễ kiểm thử.
7. Chọn scope cho provider, tránh giữ Activity, scene hoặc phiên đăng nhập không cần thiết.
8. Chứng minh đổi provider không làm thay các invariant sổ tay được giao.
9. Lập thử nghiệm thay một quy tắc chung và so effort có kiểm soát.
10. Nộp evidence phân biệt compile, mô phỏng và chạy Android/iOS thật.

Tất cả code là ví dụ học tập hoặc skeleton có phạm vi ghi rõ, chưa được build/chạy trong bước soạn tài liệu.
API và DSL cần đối chiếu với Kotlin/KGP, Android plugin, Xcode và export mechanism của project thực.
Không có ghi chú đặc biệt bổ sung.
Ngữ cảnh thực hành bắt buộc là **`khoi-phuc-so-tay`**, được dùng nguyên dữ kiện liên quan trong các phần kiểm chứng.

## 1. Bắt đầu từ một câu hỏi nhỏ có thể kiểm

### 1.1. Dependency cần làm gì?

Màn “Giới thiệu sổ tay” cần hiển thị nền tảng đang chạy và phiên bản OS ở mức người dùng hiểu được.
Nó không cần số serial, advertising ID, tên thiết bị cá nhân, model phần cứng hay trạng thái tài khoản.
Một capability nhỏ như vậy phù hợp để học compile-time binding và injection mà không bị phân tán bởi permission hay network.

Contract của bài:

```text
PlatformSnapshot:
  family: ANDROID or IOS
  displayName: human-readable OS family label
  osVersionText: user-visible version text if available
  androidApiLevel: integer only on Android, null on iOS

readPlatformSnapshot():
  reads public platform information
  has no database or network side effects
  never requests permission or opens UI
  does not include user/device identifiers
```

`displayName` là label, không phải một feature flag.
`osVersionText` là text hiển thị, không phải chuỗi để so sánh lớn/nhỏ bằng thứ tự từ điển.
`androidApiLevel` có ý nghĩa riêng của Android; không bịa một số tương đương iOS để lấp null.
Nếu feature cần availability, adapter capability phải kiểm API cụ thể theo platform.

### 1.2. Cùng behavior để so hai phương án

Hai phương án sẽ dùng chung model, formatter và assertions:

- **Phương án E:** common consumer gọi expected function, compiler chọn actual của target.
- **Phương án I:** common consumer nhận `PlatformInfoProvider`, platform entry point truyền implementation.
- **Phương án H:** expected factory trả interface; consumer vẫn nhận dependency qua constructor.

So sánh dựa cách wiring, test và thay implementation, không dựa tên file hoặc số từ khóa.
Không thêm behavior riêng cho một phương án rồi kết luận phương án kia đơn giản hơn.
Một provider lấy thêm network/device data sẽ khác scope với provider chỉ đọc OS label.

### 1.3. Câu hỏi cần trả lời sau lab

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Target chọn actual nào? | Compile target và platform smoke |
| Thiếu iOS actual thì sao? | Compiler diagnostic trong bài thử cô lập |
| Test dùng dữ liệu giả được không? | commonTest với fake hoặc pure formatter |
| Có hai provider cùng process được không? | Hai object consumer độc lập |
| Chọn implementation theo environment thế nào? | Composition root rõ ràng |
| Thêm target mới ảnh hưởng đâu? | Diff declaration/wiring và compile matrix |
| Provider có làm lệch dữ liệu sổ tay không? | Cùng regression vectors trước/sau |

Các hàng là mục tiêu kiểm chứng, chưa phải kết quả đã chạy.
Một expected declaration compile được không chứng minh actual trả đúng dữ liệu.
Một fake test pass không chứng minh Android/iOS APIs được gọi đúng.
Bài sẽ giữ những lớp evidence này tách biệt trong hồ sơ.

## 2. Fixture sổ tay và ranh giới của dependency

### 2.1. Dữ liệu gốc được bảo toàn

Chỉ dùng tài khoản giả lập.
Khóa của ghi chú gồm cả `account` và `id`; `rev` là phiên bản máy chủ.
Mỗi ca bắt đầu độc lập từ năm dòng dưới đây, trừ khi timeline của chính ca yêu cầu tiếp tục.

```csv
account,id,title,archived,rev
A,N01,Kế hoạch tuần,false,3
A,N02,Họp nhóm,false,1
A,N03,Họp nhóm,false,2
A,N04,Kế hoạch cũ,true,6
B,N01,Sổ riêng,false,8
```

`A/N01` và `B/N01` là hai khóa khác nhau.
Hai title “Họp nhóm” không làm N02/N03 trở thành cùng một ghi chú.
Platform provider không được dùng để tạo khóa thay cho account/id, không lọc theo title như identity và không đổi rev.

### 2.2. Search contract không phụ thuộc OS name

Khi tìm, trim khoảng trắng hai đầu query, so khớp chuỗi con không phân biệt hoa thường, giữ dấu tiếng Việt và sắp theo mã.
Chỉ lấy ghi chú chưa lưu trữ của tài khoản hiện tại.

| Account | Query | IDs mong đợi |
|---|---|---|
| A | Toàn khoảng trắng | N01, N02, N03 |
| A | `  HỌP  ` | N02, N03 |
| A | `kế` | N01 |
| A | `sổ` | Rỗng |
| B | `sổ` | N01 của B |

Không strip dấu để làm `ke` giống `kế` nếu contract không yêu cầu.
Không đưa archived N04 vào kết quả `kế`.
Nếu provider trả “Android” hoặc “iOS”, cùng input phải cho cùng IDs ở bảng.
Đây là một regression guard để ngăn platform-specific business policy lẻn vào actual.

### 2.3. Phân loại dữ liệu và state

| Thành phần | Owner/lifetime phù hợp trong ngữ cảnh |
|---|---|
| Năm khóa ghi chú | Local store native, dữ liệu bền theo account |
| Bản nháp và lệnh chờ | Room/SwiftData, sống qua đóng app và mở lại |
| Mã đang chọn và query nhỏ | State phục hồi UI theo native owner |
| Pending deep-link target | Session/navigation owner; xóa khi đổi account |
| Search request generation | Screen/session owner trong memory |
| PlatformSnapshot | Value đọc từ platform, không thay dữ liệu ghi chú |
| Work schedule | WorkManager/BGTaskScheduler native |
| Quy tắc xử lý sync outcome | commonMain theo yêu cầu thực hành |

Không lưu OS label vào mỗi note row để xác định ownership.
Không đặt bản nháp và R1 vào SavedStateHandle/SceneStorage rồi gọi đó là durable outbox.
Không đặt platform provider trong mỗi row UI nếu nó không phụ thuộc row.
Một dependency nhỏ vẫn cần đúng scope, nhưng không cần trở thành một service manager toàn ứng dụng.

### 2.4. Acceptance riêng của bài

Bài này hoàn thành về mặt triển khai khi:

1. Có hai cách cung cấp platform snapshot với cùng contract.
2. Formatter/common consumer không import Android hoặc UIKit.
3. Android/iOS actual hoặc implementation gọi API native ở đúng source set.
4. Có fake provider, tests deterministic và wiring rõ.
5. Có bằng chứng target compile và native read riêng, nếu thực thi lab.
6. Regression fixture sổ tay không đổi meaning khi thay provider.
7. So sánh lựa chọn bằng trade-off thật, không gán một cách luôn tốt hơn.

Phần sync recovery phức tạp hơn chỉ được dùng như invariant tích hợp và đề kiểm đối chiếu.
Bài không triển khai lại toàn bộ retry DTO/Swift mapping của bài kế tiếp.
Người học giữ storage/scheduler native và gọi quy tắc chung từ nơi đã được thiết kế.

## 3. Model dùng chung cho thông tin nền tảng

### 3.1. Chọn value nhỏ và immutable

```kotlin
// commonMain/kotlin/lab/platform/PlatformSnapshot.kt
package lab.platform

enum class PlatformFamily {
    ANDROID,
    IOS
}

data class PlatformSnapshot(
    val family: PlatformFamily,
    val displayName: String,
    val osVersionText: String?,
    val androidApiLevel: Int?
)
```

Model không chứa `Build.VERSION`, `UIDevice`, Context hoặc một native object.
Nullable OS version có nghĩa thông tin hiển thị không sẵn có theo contract, không nghĩa có lỗi quyền.
`androidApiLevel=null` trên iOS là không áp dụng.
Nếu sau này thêm desktop, phải review enum/export/consumer và target support, không dùng IOS làm default cho mọi target còn lại.

### 3.2. Invariant của snapshot

Trong bài lab, định nghĩa:

```text
displayName must not be blank.
ANDROID -> androidApiLevel must be a positive integer.
IOS -> androidApiLevel must be null.
osVersionText is either null or a nonblank display string.
No account ID, note ID, token, serial or device name is included.
```

Có thể validate bằng factory thay vì cho mọi constructor public nếu library cần bảo vệ API rộng.
Để ví dụ ngắn, các snippet dùng data class và test invariant tại boundary.
Không gán `androidApiLevel=0` cho iOS chỉ để tránh optional; 0 dễ bị caller hiểu là một API level thật thấp.

### 3.3. Formatter là pure common code

```kotlin
// commonMain/kotlin/lab/platform/PlatformLabel.kt
package lab.platform

fun formatPlatformLabel(snapshot: PlatformSnapshot): String {
    val version = snapshot.osVersionText?.trim()
        ?.takeIf { it.isNotEmpty() }
    val base = if (version == null) {
        snapshot.displayName
    } else {
        "${snapshot.displayName} $version"
    }
    return if (snapshot.family == PlatformFamily.ANDROID) {
        "$base (API ${snapshot.androidApiLevel})"
    } else {
        base
    }
}
```

Formatter tạo label kỹ thuật minh họa, không thay localization của UI sản phẩm.
Nó không parse version, không quyết định capability và không ghi database.
Test formatter dùng snapshot giả nên không phụ thuộc OS của máy chạy test.
Nếu localization yêu cầu khác, UI nhận fields và format theo nguồn string native, vẫn giữ provider contract.

### 3.4. Không lấy version text làm policy engine

Chuỗi `"9"` và `"10"` không được so bằng lexicographic để quyết định API mới.
Android có API level và API guard riêng; iOS có availability check của symbol/API cụ thể.
Một OS version đủ mới không chứng minh quyền đã cấp hoặc thiết bị có hardware cần thiết.

Bài chỉ lấy thông tin hiển thị.
Nếu requirements mở rộng sang capability, tạo contract khác trả trạng thái có meaning và kiểm native API đúng lúc dùng.
Đừng dần thêm camera, storage, login, background vào PlatformSnapshot cho tiện.
Một model thông tin nền tảng không nên trở thành nơi gom mọi state hệ thống.

## 4. Phương án E: expected function

### 4.1. Khai báo trong commonMain

```kotlin
// commonMain/kotlin/lab/platform/CurrentPlatform.kt
package lab.platform

expect fun currentPlatformSnapshot(): PlatformSnapshot
```

Expected declaration mô tả signature để common code gọi mà không chứa implementation.
Compiler kết nối actual phù hợp khi build target.
Đây không phải reflection, không phải runtime if/else theo string OS và không là network lookup.

Kotlin yêu cầu expected/actual tương ứng cùng package và signature phù hợp theo quy tắc ngôn ngữ.
Actual có thể nằm ở source set trung gian như iosMain khi hierarchy cho các iOS targets dùng implementation đó.
[Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html)

### 4.2. Android actual

```kotlin
// androidMain/kotlin/lab/platform/CurrentPlatform.android.kt
package lab.platform

import android.os.Build

actual fun currentPlatformSnapshot(): PlatformSnapshot {
    val releaseText = Build.VERSION.RELEASE
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
    return PlatformSnapshot(
        family = PlatformFamily.ANDROID,
        displayName = "Android",
        osVersionText = releaseText,
        androidApiLevel = Build.VERSION.SDK_INT
    )
}
```

`RELEASE` là user-visible version string; `SDK_INT` mô tả SDK version phần mềm đang chạy theo API Android.
Giữ hai field riêng vì chúng phục vụ hai mục đích khác nhau.
Không hardcode một Android release hiện hành vào actual rồi gọi đó là đọc thiết bị.
[Android — Build.VERSION](https://developer.android.com/reference/android/os/Build.VERSION)

Đoạn này không cần Activity hoặc application Context.
Không thêm Context parameter nếu API không dùng nó.
Khi chạy host unit test không có Android runtime phù hợp, đừng gọi actual trực tiếp rồi kỳ vọng Build fields giống thiết bị.
Dùng instrumentation hoặc harness được project cấu hình cho native read; formatter/common rules vẫn test bằng values giả.

### 4.3. iOS actual

```kotlin
// iosMain/kotlin/lab/platform/CurrentPlatform.ios.kt
package lab.platform

import platform.UIKit.UIDevice

actual fun currentPlatformSnapshot(): PlatformSnapshot {
    val device = UIDevice.currentDevice
    val version = device.systemVersion.trim()
        .takeIf { it.isNotEmpty() }
    return PlatformSnapshot(
        family = PlatformFamily.IOS,
        displayName = "iOS",
        osVersionText = version,
        androidApiLevel = null
    )
}
```

Ví dụ sử dụng UIKit interop trong iosMain; cú pháp/annotations cần đối chiếu Kotlin/Native và Apple SDK thực.
Tài liệu Kotlin về platform APIs có ví dụ đọc UIDevice để cung cấp tên/version; contract ở đây cố ý giữ displayName ổn định và version riêng.
[Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html)

Nếu sản phẩm hỗ trợ iPadOS và muốn label hệ thống chính xác theo device, có thể dùng systemName theo contract đã cập nhật.
Bài lab target Android/iOS và không suy tên platform từ model thiết bị.
Không đọc `UIDevice.name` vì nhu cầu bài không cần tên cá nhân của thiết bị.
Không đưa UIDevice ra common DTO hoặc giữ nó trong state UI dùng chung.

### 4.4. Common consumer gọi expected function

```kotlin
// commonMain/kotlin/lab/platform/ExpectedAboutService.kt
package lab.platform

class ExpectedAboutService {
    fun label(): String =
        formatPlatformLabel(currentPlatformSnapshot())
}
```

Consumer này có dependency ngầm trong thân hàm: `currentPlatformSnapshot` được bind theo target.
Constructor không thể nhận fake khác cho từng instance.
Điều đó không làm cách này sai; nó cho thấy trade-off testability và configuration cần xem.
Pure formatter vẫn kiểm được bằng fake values, còn service gọi actual cần native-target test hoặc refactor seam.

### 4.5. Vì sao không cần actual ở commonTest để thay implementation?

`commonTest` không phải một target thay thế toàn bộ Android/iOS actual.
Tests được biên dịch cho target đã cấu hình và nhìn implementation phù hợp của target đó.
Thêm một actual trùng chỉ để fake có thể tạo duplicate/matching issue thay vì override hợp lệ.

Nếu cần fake khác nhau trong cùng test run, interface hoặc function parameter thường rõ hơn.
Có thể dùng test-specific source-set/build configuration phức tạp cho một số trường hợp, nhưng không nên bắt đầu bằng hack replacement actual cho dependency đơn giản.
Giữ test formatter thuần và dùng phương án I/H để so khả năng inject fake tại instance.

## 5. Compiler binding và lỗi cần chủ động tạo trong lab

### 5.1. Compiler kiểm hình dạng, không kiểm business truth

Compiler có thể phát hiện thiếu actual hoặc signature không khớp.
Nó không biết Android actual trả “iOS” là sai contract của bài.
Nó cũng không biết actual âm thầm lọc archived note khác nhau là sai nghiệp vụ.

| Lỗi chủ động | Evidence mong đợi |
|---|---|
| Bỏ iOS actual | Build iOS target báo thiếu matching actual |
| Sai package | Expected/actual không ghép đúng |
| Đổi return type | Signature mismatch hoặc compile diagnostic |
| Bỏ `actual` modifier | Không đáp ứng actualization theo quy tắc |
| Thêm Android import vào common | Compile/static boundary check phát hiện |
| Actual trả family sai | Compile có thể pass, runtime contract test fail |

Chỉ làm những biến đổi này trên branch/bài thử cô lập và revert sau khi lưu diagnostic.
Không xóa target iOS để làm build xanh nếu iOS là target sản phẩm.
Không gọi một lỗi compiler là đã kiểm runtime correctness.

### 5.2. Cùng package không phụ thuộc tên file

Tên `CurrentPlatform.android.kt` và `.ios.kt` giúp người đọc; compiler ghép declaration theo cấu trúc package/signature/source sets, không theo suffix file do bạn tự đặt.
Một file tên đẹp nhưng package sai vẫn không hợp.
Một file tên khác vẫn có thể hợp nếu declaration và source-set graph đúng.

Khi debug, kiểm package đầu file, declaration signature và source set nơi file nằm.
Không chỉ đổi tên file tới khi IDE hết đỏ.
Nếu IDE index khác Gradle compile, lưu exact diagnostic và refresh project theo quy trình toolchain, tránh sửa domain code để chữa state IDE.

### 5.3. iosMain có thể phục vụ nhiều leaf targets

Trong hierarchy phù hợp, iosMain là nơi chia sẻ actual cho iOS device và simulator targets.
Không cần copy cùng actual vào mọi leaf chỉ vì có hai architecture.
Nếu thêm actual trùng ở đường source-set được cùng target nhìn thấy, có thể gây conflict.

```text
commonMain: expect currentPlatformSnapshot
  -> androidMain: Android actual
  -> iosMain: iOS actual
       -> iosArm64Main
       -> iosSimulatorArm64Main
```

Sơ đồ minh họa ý tưởng, không thay source-set graph của project.
Tên và task phụ thuộc KGP/targets thực.
Kiểm graph và docs đúng version, không tự tạo dependsOn vòng hoặc duplicate hierarchy để ép compiler chọn file mong muốn.

### 5.4. Thêm target mới có chi phí gì?

Nếu thêm JVM desktop target, expected function cần actual được target đó nhìn thấy.
Điều đó làm compiler yêu cầu hoàn thiện coverage cho target.
Nhưng cũng làm API common phụ thuộc một primitive phải được actualize trên mọi target được hỗ trợ.

Với interface, common consumer không buộc có implementation cho target cho tới entry point muốn dựng nó.
Tuy nhiên thiếu wiring có thể chỉ lộ ở composition/integration nếu không có compile/test phù hợp.
Đây là khác biệt loại bằng chứng, không phải một bên có lỗi và bên kia tự động an toàn.
Bài so sánh phải ghi target matrix của chính project.
## 6. Phương án I: interface và constructor injection

### 6.1. Contract nằm trong commonMain

```kotlin
// commonMain/kotlin/lab/platform/PlatformInfoProvider.kt
package lab.platform

interface PlatformInfoProvider {
    fun read(): PlatformSnapshot
}

class InjectedAboutService(
    private val platformInfo: PlatformInfoProvider
) {
    fun label(): String =
        formatPlatformLabel(platformInfo.read())
}
```

Consumer nhận đúng dependency nó cần và không biết lớp native cụ thể.
Dependency injection ở đây chỉ là truyền object qua constructor.
Không cần thêm DI framework để chứng minh nguyên tắc.
Một DI framework có thể quản lý graph lớn hơn, nhưng không thay contract, owner hay test.

### 6.2. Android implementation

```kotlin
// androidMain/kotlin/lab/platform/AndroidPlatformInfoProvider.kt
package lab.platform

import android.os.Build

class AndroidPlatformInfoProvider : PlatformInfoProvider {
    override fun read(): PlatformSnapshot = PlatformSnapshot(
        family = PlatformFamily.ANDROID,
        displayName = "Android",
        osVersionText = Build.VERSION.RELEASE
            ?.trim()
            ?.takeIf { it.isNotEmpty() },
        androidApiLevel = Build.VERSION.SDK_INT
    )
}
```

Lớp dùng `override`, không dùng `actual` vì nó triển khai regular interface.
Tên class không cần giống class iOS.
Interface là common Kotlin API nên compiler kiểm requirement của read(), còn composition root quyết định object nào được dùng.
Không tạo class `actual` nếu common không có expected class tương ứng.

### 6.3. iOS implementation

```kotlin
// iosMain/kotlin/lab/platform/IosPlatformInfoProvider.kt
package lab.platform

import platform.UIKit.UIDevice

class IosPlatformInfoProvider : PlatformInfoProvider {
    override fun read(): PlatformSnapshot {
        val version = UIDevice.currentDevice.systemVersion
            .trim()
            .takeIf { it.isNotEmpty() }
        return PlatformSnapshot(
            family = PlatformFamily.IOS,
            displayName = "iOS",
            osVersionText = version,
            androidApiLevel = null
        )
    }
}
```

Đây là alternative implementation cùng behavior với actual ở mục 4.
Không giữ đồng thời hai bản đọc native giống hệt trong production nếu không cần; lab tách để nhìn rõ cơ chế.
Sau so sánh, có thể trích một native helper dùng chung trong source set để tránh drift giữa hai đường thử.
Helper đó không được đưa Android/UIKit dependency ngược vào commonMain.

### 6.4. Android entry point truyền dependency

```kotlin
// Android app composition code, rút gọn.
val platformProvider: PlatformInfoProvider =
    AndroidPlatformInfoProvider()

val aboutService = InjectedAboutService(
    platformInfo = platformProvider
)
```

Object có thể được tạo ở app container hoặc feature container tùy nhu cầu.
Vì provider hiện không giữ tài nguyên, việc tạo ít instance không có lifecycle phức tạp.
Tuy vậy, không tạo lại provider và service mỗi lần render chỉ vì constructor rẻ; wiring ổn định giúp reasoning và test dễ hơn.
Nếu provider sau này quan sát thay đổi, cần owner/dispose mới và phải review contract.

### 6.5. iOS entry point và factory nhỏ

Một cách giảm export surface là để iosMain cung cấp factory dựng service:

```kotlin
// iosMain/kotlin/lab/platform/IosAboutFactory.kt
package lab.platform

fun createIosAboutService(): InjectedAboutService =
    InjectedAboutService(IosPlatformInfoProvider())
```

Swift app gọi factory hoặc constructor đã export theo toolchain thực.
Tên function trong Swift có thể nằm dưới generated holder/API khác theo export mechanism.
Inspect interface và tạo một Swift consumer nhỏ; đừng đoán tên selector rồi coi compile fail là lỗi business.
Factory chỉ wiring native dependency, không chứa filter/sync rules.

### 6.6. Fake provider cho commonTest

```kotlin
// commonTest/kotlin/lab/platform/FakePlatformInfoProvider.kt
package lab.platform

class FixedPlatformInfoProvider(
    private val value: PlatformSnapshot
) : PlatformInfoProvider {
    var readCount: Int = 0
        private set

    override fun read(): PlatformSnapshot {
        readCount += 1
        return value
    }
}
```

Fake này là object test, không phải global singleton.
Mỗi test tạo instance riêng nên không đổi dữ liệu của test khác.
`readCount` chỉ hữu ích khi contract cần biết số lần đọc; đừng viết hàng chục assertions call count thay behavior thật.
Nếu service đọc một lần hay hai lần đều đúng contract, test label output quan trọng hơn ép implementation detail.

### 6.7. Test hai instance cùng process

```kotlin
package lab.platform

import kotlin.test.Test
import kotlin.test.assertEquals

class InjectedAboutServiceTest {
    @Test
    fun twoConsumersCanUseIndependentProviders() {
        val android = FixedPlatformInfoProvider(
            PlatformSnapshot(
                PlatformFamily.ANDROID,
                "Android",
                "TEST-OS-A",
                31
            )
        )
        val ios = FixedPlatformInfoProvider(
            PlatformSnapshot(
                PlatformFamily.IOS,
                "iOS",
                "TEST-OS-I",
                null
            )
        )

        val first = InjectedAboutService(android)
        val second = InjectedAboutService(ios)

        assertEquals("Android TEST-OS-A (API 31)", first.label())
        assertEquals("iOS TEST-OS-I", second.label())
        assertEquals("Android TEST-OS-A (API 31)", first.label())
    }
}
```

API 31 và text TEST-OS là fixture, không khẳng định OS hiện hành hoặc thiết bị đã chạy.
Test chứng minh consumer không đọc platform global ngoài dependency đã truyền.
Nó không chứng minh Android provider đọc Build đúng hoặc iOS provider đọc UIDevice đúng.
Đó là native smoke test riêng.

### 6.8. Injection không tự chọn đúng implementation

Một Android container vẫn có thể truyền FixedPlatformInfoProvider vào release do wiring sai.
Interface làm thay thế dễ hơn, đồng thời cần composition test và build configuration rõ.
Compiler kiểm interface conformance, không biết fake có được phép trong production không.

Không tạo cơ chế fallback tự động từ native provider lỗi sang fake để app “chạy được”.
Nếu thông tin hiển thị không có, trả trạng thái/giá trị optional đúng contract.
Nếu dependency quan trọng không được wiring, fail sớm ở môi trường phù hợp và ghi diagnostic an toàn.
Tránh giấu lỗi cấu hình bằng một label “iOS” mặc định trên mọi platform.

## 7. Phương án H: expected factory trả interface

### 7.1. Kết hợp hai cơ chế tại đúng boundary

```kotlin
// commonMain/kotlin/lab/platform/DefaultPlatformProvider.kt
package lab.platform

expect fun defaultPlatformInfoProvider(): PlatformInfoProvider
```

```kotlin
// androidMain
package lab.platform

actual fun defaultPlatformInfoProvider(): PlatformInfoProvider =
    AndroidPlatformInfoProvider()
```

```kotlin
// iosMain
package lab.platform

actual fun defaultPlatformInfoProvider(): PlatformInfoProvider =
    IosPlatformInfoProvider()
```

Expected factory chỉ chọn default native implementation theo target.
Business consumer vẫn nhận interface qua constructor.
Tests có thể truyền fake mà không gọi factory.
Đây là một pattern được tài liệu Kotlin trình bày: common interface kết hợp expected factory hoặc entry points để cung cấp implementation.
[Platform APIs và interface injection](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html)

### 7.2. Giữ factory ở composition, không rải trong use case

```kotlin
package lab.platform

fun createDefaultAboutService(): InjectedAboutService =
    InjectedAboutService(defaultPlatformInfoProvider())
```

Nếu mọi method của service tự gọi default factory, dependency lại trở thành ngầm và tests mất lợi thế injection.
Tạo object graph ở composition boundary rồi truyền vào consumer.
Không để một use case sync tự đọc defaultPlatformInfoProvider để chọn business rule theo string.

Một factory có thể trả singleton hoặc instance mới, nhưng phải công bố lifetime nếu có resource.
Ở lab hiện tại provider stateless, có thể tạo instance mới đơn giản.
Đừng thêm singleton chỉ để giảm vài allocation nhỏ mà chưa có nhu cầu hoặc evidence.

### 7.3. Vì sao thường chưa cần expect class?

Bài chỉ cần một function hoặc interface; expected class làm public shape lớn hơn nhu cầu.
Tài liệu hiện hành đánh dấu expected/actual classes ở Beta và khuyên cân nhắc interfaces/DI trong kiến trúc phù hợp.
Không gộp trạng thái này với mọi function/property expect/actual; kiểm trạng thái từng feature theo version.
[Expected and actual classes](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html)

Có trường hợp expected class/typealias hữu ích để biểu diễn native type hoặc API đã có, nhưng không cần cho platform label lab này.
Chọn construct nhỏ nhất giữ ownership rõ.
Tránh tạo expected `PlatformManager` với storage, scheduler, navigation, clock và permission chỉ vì muốn một entry point chung.

### 7.4. Một default parameter có thể che dependency

```kotlin
// Cân nhắc trước khi dùng dạng này ở thư viện.
class AboutWithDefault(
    private val provider: PlatformInfoProvider =
        defaultPlatformInfoProvider()
)
```

Dạng trên tiện cho caller nhưng làm native default được tạo khi constructor không truyền tham số.
Nó vẫn có thể test bằng fake, nhưng cần hiểu side effects/lifetime của default.
Nếu provider mở database hoặc observer, default parameter có thể làm khởi tạo ngoài dự kiến.

Với dependency nhỏ như lab có thể chấp nhận nếu API docs rõ.
Với service có tài nguyên, factory/composition root tường minh thường dễ review hơn.
Không dùng default native dependency để che thiếu wiring trong tests quan trọng.

## 8. So sánh theo thay đổi và ownership

### 8.1. Bảng đối chiếu ba phương án

| Trục | Expected function trực tiếp | Interface qua entry point | Expected factory + interface |
|---|---|---|---|
| Chọn native implementation | Compiler theo target | Composition root | Factory theo target |
| Dependency của consumer | Ngầm qua function call | Tường minh qua constructor | Tường minh qua constructor |
| Fake mỗi instance | Cần seam/refactor khác | Trực tiếp | Trực tiếp nếu không gọi factory trong test |
| Nhiều implementation cùng target | Không qua một declaration đơn giản | Có thể truyền nhiều object | Có thể override bằng injection |
| Target mới | Cần matching actual | Cần wiring nơi dùng | Cần actual factory và implementation |
| Lifecycle | Function dễ nếu stateless | Owner chọn instance/scope | Factory phải công bố instance semantics |
| Compiler phát hiện thiếu native binding | Theo actual coverage | Theo code wiring/conformance được build | Theo actual factory coverage |
| Độ đơn giản cho primitive nhỏ | Tốt | Thêm một abstraction nhỏ | Thêm factory nhưng cân bằng testability |

Bảng không chấm một cách thắng tuyệt đối.
Expected function trực tiếp có thể rất hợp cho platform primitive nhỏ, ổn định và ít cần cấu hình.
Interface injection có lợi khi tests, nhiều implementation hoặc lifetime quan trọng.
Hybrid giữ compile-time default mà vẫn cho consumer thay dependency có chủ đích.

### 8.2. Thay đổi 1: đổi format label

Nếu format ở common pure function, cả ba phương án chỉ cần sửa formatter và tests của nó.
Không sửa actual Android/iOS nếu native data contract không đổi.
Nếu mỗi actual tự nối text hoàn chỉnh, cùng một thay đổi format phải sửa nhiều nơi và dễ drift.

Điều đó cho thấy vị trí policy quan trọng hơn từ khóa expect/interface.
Shared formatting rule có thể dùng với cả hai.
Không cố tình đặt formatter vào actual để làm phương án E trông kém; giữ cùng boundary mới so công bằng.

### 8.3. Thay đổi 2: preview UI cần platform giả

Preview/snapshot test muốn hiển thị Android và iOS labels trong cùng process.
Interface injection cho phép hai service nhận hai fake values cùng lúc.
Expected function trực tiếp luôn đi actual của target được build, nên cần thêm seam như formatter nhận snapshot hoặc wrapper interface.

Không thay global `currentPlatform` trong test rồi chạy tests song song.
Mutable global làm kết quả phụ thuộc thứ tự và khó đảm bảo teardown.
Một constructor fake có scope theo test giúp giới hạn ảnh hưởng rõ hơn.
Nếu chỉ preview formatter, không cần tạo toàn bộ provider service.

### 8.4. Thay đổi 3: provider bắt đầu quan sát một state động

Nếu sau này cần theme/accessibility setting động, `read()` snapshot có thể không đủ.
Cần stream/observer, lifecycle và cleanup.
Đó là thay contract, không chỉ thêm một field vào PlatformSnapshot.

Interface có thể mở rộng capability riêng hoặc thêm service mới; consumer cần owner cho subscription.
Expected factory có thể tạo service native, nhưng không tự giải quyết lifetime.
Expected object singleton có thể giữ observer quá lâu nếu dùng máy móc.
Đừng để một bài lab stateless tạo thói quen gom mọi hệ thống vào global object.

### 8.5. Thay đổi 4: hai scene có cấu hình khác nhau

Thông tin OS là chung, nhưng selection/query của hai cửa sổ không chung.
Không đặt selectedNote/query trong PlatformInfoProvider để tiện truyền một object.
Một platform provider application-scoped có thể được dùng chung, còn scene/session state owners vẫn độc lập.

Bài thực hành yêu cầu hai cửa sổ không lấy nhầm lựa chọn.
DI graph đúng có thể share stateless provider và tạo scene-specific coordinator.
Expect/actual không quyết định những scope này cho bạn.
Scope là quyết định kiến trúc phải được ghi và test.

### 8.6. Kết luận lựa chọn cho lab

Với API đọc OS nhỏ, E là implementation gọn và dễ quan sát compiler binding.
Để consumer có fake/preview độc lập, I hoặc H làm dependency rõ hơn.
Một lựa chọn thực dụng cho app lab là H tại bootstrap, interface tại consumer và pure function cho policy.

Đó là kết luận có bối cảnh, không yêu cầu mọi project phải dùng hybrid.
Nếu project đã có composition roots native rõ và không cần default factory common, I đủ.
Nếu chỉ cần một primitive ở một điểm và tests không cần thay provider, E có thể đủ.
Ghi lý do và trigger đổi thay vì áp một mẫu duy nhất cho mọi capability.
## 9. Regression sổ tay: platform info không được làm lệch quy tắc chung

### 9.1. Model fixture tối thiểu

```kotlin
// commonMain/kotlin/lab/notebook/Note.kt
package lab.notebook

data class NoteKey(
    val account: String,
    val id: String
)

data class Note(
    val key: NoteKey,
    val title: String,
    val archived: Boolean,
    val rev: Long
)
```

Model dùng composite key đúng đề.
Không đưa platform family vào key và không dùng note title làm identity.
`rev` là server revision, không phải số lần render hay source-set version.
Bản nháp có thể overlay title local nhưng không tự nâng server rev trước ACK.

### 9.2. Rule tìm kiếm trong commonMain

```kotlin
package lab.notebook

fun searchNotes(
    notes: List<Note>,
    account: String,
    query: String
): List<Note> {
    val needle = query.trim()
    return notes.asSequence()
        .filter { it.key.account == account }
        .filterNot { it.archived }
        .filter {
            needle.isEmpty() ||
                it.title.contains(needle, ignoreCase = true)
        }
        .sortedBy { it.key.id }
        .toList()
}
```

Rule không nhận PlatformInfoProvider vì không cần nó.
Không có nhánh `if Android then ... else ...` cho trim/case/archived.
Cách so ignoreCase của common Kotlin cần được kiểm với bộ tiếng Việt đã giao trên targets; bài không mở rộng thành tìm kiếm không dấu hay mọi quy tắc ngôn ngữ tự nhiên.
Nếu sản phẩm có requirement Unicode/locale rộng hơn, bổ sung đặc tả và vectors trước khi thay rule.

### 9.3. Fixture dùng chung cho commonTest

```kotlin
package lab.notebook

fun originalNotes(): List<Note> = listOf(
    Note(NoteKey("A", "N01"), "Kế hoạch tuần", false, 3L),
    Note(NoteKey("A", "N02"), "Họp nhóm", false, 1L),
    Note(NoteKey("A", "N03"), "Họp nhóm", false, 2L),
    Note(NoteKey("A", "N04"), "Kế hoạch cũ", true, 6L),
    Note(NoteKey("B", "N01"), "Sổ riêng", false, 8L)
)
```

Mỗi test gọi hàm để tạo snapshot fixture độc lập.
Nếu fake store có mutable state, không dùng một singleton store chung cho cả suite.
Không lấy state sau R1 làm đầu vào ca search gốc hoặc ca xung đột nếu đề không yêu cầu.
Fixture functions nhỏ giúp người học thấy rõ data gốc và tránh “test pass do thứ tự chạy”.

### 9.4. Bảng search thành test cases

```kotlin
package lab.notebook

import kotlin.test.Test
import kotlin.test.assertEquals

class SearchNotesTest {
    @Test
    fun searchMatchesProvidedContract() {
        data class Case(
            val account: String,
            val query: String,
            val expectedIds: List<String>
        )
        val cases = listOf(
            Case("A", "   ", listOf("N01", "N02", "N03")),
            Case("A", "  HỌP  ", listOf("N02", "N03")),
            Case("A", "kế", listOf("N01")),
            Case("A", "sổ", emptyList()),
            Case("B", "sổ", listOf("N01"))
        )
        for (case in cases) {
            val result = searchNotes(
                originalNotes(), case.account, case.query
            )
            assertEquals(case.expectedIds, result.map { it.key.id })
            result.forEach {
                assertEquals(case.account, it.key.account)
            }
        }
    }
}
```

Test IDs của B cần thêm owner assertion vì B/N01 và A/N01 cùng mã.
Nếu chỉ so `N01`, một bug lọc account có thể không lộ ở case riêng.
Trong integration report, ghi composite key hoặc account riêng, không chỉ title.
N02 và N03 có cùng title nên phải giữ cả hai kết quả.

### 9.5. Chứng minh independence của provider

Không cần truyền provider vào search chỉ để test “không ảnh hưởng”.
Điều tốt nhất là dependency graph không có cạnh từ search tới platform info.
Có thể tạo một feature facade có hai capability độc lập:

```kotlin
class NotebookFeature(
    private val platformInfo: PlatformInfoProvider
) {
    fun platformLabel(): String =
        formatPlatformLabel(platformInfo.read())

    fun search(
        notes: List<Note>,
        account: String,
        query: String
    ): List<Note> = searchNotes(notes, account, query)
}
```

Snippet lược bỏ imports/package để nhấn trách nhiệm.
Hai fake provider cho hai feature instance phải chỉ làm label khác nhau; search IDs/owners/revs giữ nguyên.
Nếu search vô tình đọc provider và branch theo OS, test parity phải phát hiện hoặc review dependency phải yêu cầu bỏ nhánh đó.
Đừng dùng platform name như một cách chọn schema, authorization hoặc semantics chung.

## 10. Common rule xử lý sync outcome trong ngữ cảnh được giao

### 10.1. Chia sẻ quyết định, giữ IO native

PRACTICE_CONTEXT yêu cầu đưa quy tắc xử lý kết quả vào commonMain và commonTest cho lệnh mới hợp lệ, lệnh đã xác nhận, mất mạng và conflict.
Bài dùng một reducer nhỏ để tạo oracle; Room/SwiftData và scheduler vẫn native.
Reducer không gọi PlatformInfoProvider vì cùng outcome phải có cùng decision trên Android/iOS.

```kotlin
package lab.notebook

enum class SyncSignal {
    ACCEPTED_NEW,
    ALREADY_ACKNOWLEDGED,
    OFFLINE,
    REVISION_CONFLICT
}

enum class LocalSyncAction {
    RECORD_ACK_AND_REMOVE_FROM_QUEUE,
    KEEP_PENDING,
    KEEP_DRAFT_AND_SERVER_FOR_RESOLUTION
}

fun actionFor(signal: SyncSignal): LocalSyncAction =
    when (signal) {
        SyncSignal.ACCEPTED_NEW,
        SyncSignal.ALREADY_ACKNOWLEDGED ->
            LocalSyncAction.RECORD_ACK_AND_REMOVE_FROM_QUEUE
        SyncSignal.OFFLINE ->
            LocalSyncAction.KEEP_PENDING
        SyncSignal.REVISION_CONFLICT ->
            LocalSyncAction.KEEP_DRAFT_AND_SERVER_FOR_RESOLUTION
    }
```

Đây chỉ là quy tắc chọn hành động sau một outcome đã được xác minh.
Native repository phải kiểm ACK thuộc đúng account/command trước khi áp action, ghi metadata/queue theo transaction phù hợp.
Reducer không tự tạo server revision, không bảo đảm network idempotency và không xóa bản nháp khi conflict.
Bài kế tiếp xử lý contract Kotlin→Swift sâu hơn; ở đây cần chứng minh policy không drift theo platform.

### 10.2. Bốn test bắt buộc

```kotlin
package lab.notebook

import kotlin.test.Test
import kotlin.test.assertEquals

class SyncActionTest {
    @Test
    fun newAcceptedCommandIsAcknowledged() {
        assertEquals(
            LocalSyncAction.RECORD_ACK_AND_REMOVE_FROM_QUEUE,
            actionFor(SyncSignal.ACCEPTED_NEW)
        )
    }

    @Test
    fun acknowledgedReplayDoesNotCreateNewWork() {
        assertEquals(
            LocalSyncAction.RECORD_ACK_AND_REMOVE_FROM_QUEUE,
            actionFor(SyncSignal.ALREADY_ACKNOWLEDGED)
        )
    }

    @Test
    fun offlineCommandStaysPending() {
        assertEquals(
            LocalSyncAction.KEEP_PENDING,
            actionFor(SyncSignal.OFFLINE)
        )
    }

    @Test
    fun conflictKeepsBothVersions() {
        assertEquals(
            LocalSyncAction.KEEP_DRAFT_AND_SERVER_FOR_RESOLUTION,
            actionFor(SyncSignal.REVISION_CONFLICT)
        )
    }
}
```

Các test được viết để người học chạy trong project; chưa có kết quả thực thi sẵn.
Khi chuyển sang Swift, gọi cùng rule qua facade hoặc map DTO theo generated interface rồi so cùng action codes.
Không viết một switch Swift khác tự quyết định conflict thành overwrite để “hợp iOS”.
Swift có thể hiển thị khác Android nhưng action meaning phải giữ.

### 10.3. Mốc 1–2: R1 và ACK mất

Theo dữ kiện bắt buộc:

| Mốc | State cần giữ |
|---|---|
| A sửa N01 offline | Title local “Tuần mới”, R1 dựa rev 3 |
| Đóng/mở lại vẫn offline | Bản nháp còn, đúng một R1 pending |
| Server áp dụng R1 | A/N01 lên rev 4, kết quả R1 được ghi |
| Response mất, app restart | Client chưa được xóa R1 vì chưa biết ACK |
| Gửi lại chính R1 cùng nội dung | Server trả kết quả đã ghi; rev vẫn 4 |
| Client nhận ACK đúng owner/command | Xóa R1 khỏi hàng chờ, ghi state xác nhận |

Server fake tra kết quả theo `(account, commandId)` trước khi so base revision khi replay cùng nội dung.
Nếu so base rev 3 với server rev 4 trước ledger lookup, replay R1 có thể bị báo conflict sai.
Nếu tái dùng R1 với nội dung khác, phải từ chối và giữ nguyên dữ liệu.
Không dùng OS label hoặc request ID mới để thay command ID bền.

### 10.4. Mốc 3–4: conflict và chuyển account

R2 của A sửa title thành “Bản nháp A”, dựa rev 4.
Thiết bị khác đã lưu “Bản nhóm” ở rev 5.
Kết quả đúng là giữ draft và server snapshot cho người dùng chọn, chưa ghi rev 6.

Khi đổi sang B lúc R2 chưa xử lý xong:

```text
Visible account B:
  B/N01 = "Sổ riêng", rev 8.
Late A response:
  must not change B UI/cache projection.
Pending R2:
  owner A remains A; never sent with B session.
Return to A:
  conflict remains resolvable with A draft and server version.
```

Provider “iOS” hay “Android” không thay các state đó.
Nếu actual implementation bắt đầu tự xử lý conflict theo platform, bài lab đã sai boundary.
Giữ reducer common, application of data owner-scoped và UI resolution native.

### 10.5. Ca dừng giữa hai lệnh độc lập

Ca này reset từ năm dòng gốc, không tiếp tục state conflict.
Xếp R1 cho A/N01 và R3 đổi A/N02 thành “Họp chiều” dựa rev 1.
Dừng sau server áp dụng R1 nhưng trước client ghi ACK, rồi chạy lại đến hết queue.

Oracle:

- A/N01 rev 4.
- A/N02 rev 2, title “Họp chiều”.
- R1 và R3 mỗi lệnh có đúng một lần ghi server.
- Queue hết sau client nhận/xác minh ACK của từng lệnh.
- Không có R2/conflict state được mang từ ca khác vào.

Test fake server ledger theo account/command giúp tạo sự gián đoạn chính xác.
Native WorkManager/BGTaskScheduler tests chỉ chứng minh cơ chế gọi lại theo điều kiện OS thực, không thay ledger oracle.
Một task chạy hai lần không đồng nghĩa command ghi hai lần nếu idempotency đúng.

### 10.6. Thử nâng cấp riêng

Ở app v1, lưu năm dòng gốc cùng bản nháp “Tuần mới” và R1 pending của mốc 1.
App v2 thêm `last_synced_at` nullable.
Sau migration phải còn năm composite keys, một draft, một pending command; các dòng cũ chưa có thời điểm sync.

Không điền timestamp hiện tại cho mọi dòng cũ chỉ vì migration chạy thành công.
Thông tin đó chưa tồn tại và không được bịa.
Sau nối mạng, làm lại mốc 2 để replay R1 đúng ledger, server rev vẫn 4 và client xóa R1 khi ACK.
Thông tin platform có thể hiện trong evidence header nhưng không trở thành migration key hoặc timestamp sync.

## 11. Search out-of-order và phục hồi native: giữ scope đúng

### 11.1. T1/T2 kiểm logical race độc lập provider

Gửi T1 tìm `kế`, sau đó T2 tìm `họp`, chủ động hoàn tất T2 trước T1.
Kết quả cuối account A phải là N02 và N03.
Nếu T1 trả sau mà overwrite UI, lỗi nằm ở request/owner ordering chứ không được sửa bằng đổi platform provider.

Một ticket tối thiểu:

```kotlin
data class SearchTicket(
    val account: String,
    val screenGeneration: Long,
    val requestSequence: Long,
    val query: String
)
```

Screen state owner kiểm ticket tại lúc apply, không chỉ trước khi bắt đầu query.
Đóng màn hoặc đổi account làm ticket cũ không còn đủ điều kiện áp UI mới.
Nếu callback đã queued về main, compare-and-apply vẫn cần thực hiện trong owner serialized của UI.
Không giữ global “current listener” mà response T1 đọc sau để gửi vào screen mới.

### 11.2. SavedStateHandle/SceneStorage giữ định danh nhỏ

Android dùng SavedStateHandle cho note ID/filter cần phục hồi phù hợp owner.
iOS dùng SceneStorage cho đường dẫn nhỏ từng scene.
Sau phục hồi, xác nhận session/account rồi tra lại dữ liệu từ store; không coi UI-restored ID là quyền đọc.

Hai cửa sổ có thể cùng dùng một provider OS stateless nhưng selection/filter độc lập.
Nếu scene A chọn A/N01 và scene B đang ở danh sách, một singleton navigation state sẽ phá yêu cầu đó.
Interface injection không tự giải quyết; composition root phải phân biệt app-scoped dependency với scene-scoped state.
Expect/actual cũng không làm native restoration thay đổi semantics.

### 11.3. Deep link chờ đăng nhập

Mở `/notes/N01?q=k%E1%BA%BF` khi chưa có phiên.
Login A, xác minh quyền đọc, mở N01 đúng một lần dù link nhận hai lần; quay danh sách giữ filter `kế`.
Nếu hủy login, giữ màn công khai.
Khi đổi account, xóa pending target của phiên cũ.

Đó là navigation/session contract, không phải nhiệm vụ của PlatformInfoProvider.
Provider không nên giữ pending URL hay current account chỉ vì được tạo từ bootstrap.
Một composition graph có thể đưa hai dependency vào coordinator, nhưng trách nhiệm vẫn tách.
Test dedupe link phải dựa route/session identity phù hợp, không dựa OS name.

### 11.4. Không hứa OS đánh thức app đúng hạn

WorkManager và BGTaskScheduler có thể hoãn hoặc dừng task.
Khi có cơ hội chạy lại, xử lý những command chưa được xác nhận bằng ID cũ và owner đúng.
Không dùng expected function `runInBackgroundForever()` để giả hai OS có cùng guarantee.

Thông tin “Android/iOS” không phải eligibility của job tại thời điểm chạy.
Nếu muốn chia sẻ policy, truyền input trạng thái đã chuẩn hóa; scheduler/secure credentials/storage vẫn native theo context.
Bài lab đọc platform info là primitive nhỏ; không mở rộng nó thành abstraction hứa behavior mà OS không cung cấp.
## 12. Kiểm thử hai phương án bằng cùng bộ tiêu chí

### 12.1. Tách ba lớp bằng chứng

| Lớp | Có thể chứng minh | Chưa chứng minh |
|---|---|---|
| Pure/common tests | Formatter, search, action reducer và fake injection | Native OS read đúng trên device |
| Target compile/consumer | Matching actual, interface export, Swift call site | Lifecycle, durable recovery thực |
| Native integration/device | API native, composition, scene/process và stores | Mọi OS/device ngoài matrix |

Không lấy commonTest xanh làm bằng chứng iOS framework đã link.
Không lấy iOS label hiện đúng làm bằng chứng R1 sống qua app termination.
Mỗi claim phải dùng evidence gần với behavior được claim.
Trong bài học, tất cả ma trận dưới đây là kế hoạch để người học thực thi, chưa có Actual.

### 12.2. Contract assertions cho snapshot

```kotlin
package lab.platform

import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

fun assertSnapshotContract(value: PlatformSnapshot) {
    assertFalse(value.displayName.isBlank())
    value.osVersionText?.let {
        assertFalse(it.isBlank())
    }
    when (value.family) {
        PlatformFamily.ANDROID -> {
            val level = value.androidApiLevel
            assertTrue(level != null && level > 0)
        }
        PlatformFamily.IOS -> {
            assertEquals(null, value.androidApiLevel)
        }
    }
}
```

Đặt assertions trong test source set/harness thích hợp, không import kotlin.test vào production API.
Assertions không ép actual OS version bằng một số hardcode vì môi trường test có thể khác.
Native test ghi giá trị thực vào evidence và so family/range/meaning phù hợp.
Nếu CI simulator version đổi, test không nên fail chỉ vì label version text hợp lệ đã đổi.

### 12.3. Formatter tests có input cố định

```kotlin
package lab.platform

import kotlin.test.Test
import kotlin.test.assertEquals

class PlatformLabelTest {
    @Test
    fun missingVersionDoesNotPrintNull() {
        val value = PlatformSnapshot(
            family = PlatformFamily.IOS,
            displayName = "iOS",
            osVersionText = null,
            androidApiLevel = null
        )
        assertEquals("iOS", formatPlatformLabel(value))
    }

    @Test
    fun androidLabelKeepsApiSeparateFromVersionText() {
        val value = PlatformSnapshot(
            family = PlatformFamily.ANDROID,
            displayName = "Android",
            osVersionText = "DISPLAY-X",
            androidApiLevel = 31
        )
        assertEquals(
            "Android DISPLAY-X (API 31)",
            formatPlatformLabel(value)
        )
    }
}
```

Các test này áp dụng cho E, I và H vì formatter chung.
Không dùng fake label để suy feature availability; DISPLAY-X cố ý không phải version có thể parse.
Nếu code consumer bắt đầu parse label để branch, test về capability riêng phải được bổ sung và review nên yêu cầu đổi API.
Một string presentation không phải protocol policy ổn định.

### 12.4. Native smoke cho E và I

Trên Android runtime phù hợp, lấy snapshot qua currentPlatformSnapshot và AndroidPlatformInfoProvider.read.
Cả hai phải thỏa contract và trả cùng OS fields khi đọc trong cùng điều kiện.
Trên iOS, làm tương tự với actual và IosPlatformInfoProvider.

```text
Given:
  exact app/shared build and target recorded
When:
  read through expected function
  read through injected native provider
Then:
  both satisfy family/version/API contract
  both have equal fields for this stateless read
  no permission UI, network request or note-store write occurs
Evidence:
  native test output, OS/runtime metadata, build provenance
```

Không cần gọi hàng nghìn lần để kiểm một primitive không có load-sensitive requirement.
Nếu output khác, kiểm hai implementation có dùng cùng helper/contract không và có hardcode/cache khác nhau không.
Một integration difference nên được giải thích, không sửa test bằng cách chấp nhận mọi string.

### 12.5. Swift consumer chỉ cần bề mặt nhỏ

Một facade có thể trả scalar label để Swift gọi thử mà không phải xử lý mọi Kotlin enum trước khi học export sâu:

```kotlin
package lab.platform

class AboutFacade(
    private val service: InjectedAboutService
) {
    fun platformLabel(): String = service.label()
}
```

iosMain factory dựng AboutFacade từ IosPlatformInfoProvider; Swift app giữ facade theo app/feature scope đã chọn.
Tên imported initializer/factory phải lấy từ generated interface của project, không sao chép tên đoán từ bài.
Swift test gọi platformLabel, xác nhận không rỗng và đối chiếu native family/version theo fixture/harness.
Đây là compile/runtime smoke cho boundary nhỏ; không thay test sync outcome Kotlin→Swift.

### 12.6. Test wiring release và preview

Preview có thể dùng fake provider, release dùng native provider.
Tách entry point/configuration rõ thay vì cho production tự fallback sang fake khi error.
Có thể viết composition smoke xác nhận provider kind hoặc dùng factory kiểm bằng behavior được phép.

Không expose một public setter đổi global provider chỉ để test.
Nếu test framework cần override binding, override trong container của test, có teardown và không tác động container production.
Manual constructor injection thường đủ cho lab này, giúp người học thấy rõ object nào được truyền.
DI framework chỉ nên thêm khi nó phục vụ graph thực, không để che việc thiếu hiểu biết về scope.

### 12.7. Ma trận LAB-01 đến LAB-24

Các cases độc lập, chưa được chạy.
Ghi build, Kotlin/KGP, target, OS, phương án E/I/H, Actual và evidence trước khi đánh PASS.

| ID | Ca kiểm | Oracle |
|---|---|---|
| LAB-01 | Formatter với version null | Không in chữ null hoặc khoảng trắng thừa |
| LAB-02 | Formatter Android fixture | Version text và API level giữ riêng |
| LAB-03 | Android expected actual | Family Android, API level dương |
| LAB-04 | iOS expected actual | Family iOS, Android API null |
| LAB-05 | Android interface provider | Cùng contract với actual |
| LAB-06 | iOS interface provider | Cùng contract với actual |
| LAB-07 | Hai fake cùng process | Mỗi consumer dùng đúng instance được inject |
| LAB-08 | Bỏ matching actual ở test branch | Compiler phát hiện trên target ảnh hưởng |
| LAB-09 | Sai package actual | Compiler diagnostic được ghi và revert |
| LAB-10 | Sai return/signature | Không thể coi target đã build đúng |
| LAB-11 | Swift gọi facade | Consumer compile và label runtime phù hợp |
| LAB-12 | E và I native read cùng môi trường | Fields tương đương theo contract |
| LAB-13 | A query khoảng trắng | N01,N02,N03; không N04 |
| LAB-14 | A query HỌP có trim | N02,N03, cả hai dù title trùng |
| LAB-15 | A/B query sổ | A rỗng, B/N01 đúng owner |
| LAB-16 | T2 hoàn tất trước T1 | Cuối A vẫn N02,N03 |
| LAB-17 | Đóng màn trước T1 | Response cũ không áp UI mới |
| LAB-18 | Đổi B trước response A | B chỉ thấy dữ liệu của B |
| LAB-19 | R1 offline rồi đóng/mở | Draft “Tuần mới”, một R1 pending |
| LAB-20 | Replay R1 sau lost ACK | Server rev 4, một ghi, ACK xóa queue |
| LAB-21 | R2 conflict | Giữ draft/server, chưa rev 6 |
| LAB-22 | Migration v1→v2 | Năm khóa, một draft, một R1; old sync time null |
| LAB-23 | Hai scene phục hồi | Selection/filter độc lập; session được xác nhận |
| LAB-24 | Native task bị hoãn/dừng | Chạy lại command chưa ACK, không deadline giả |

Các hàng 13–24 là regression context, không phải proof rằng platform provider tự thực hiện những behavior ấy.
Nếu thay provider mà các hàng đó đổi, điều tra boundary/coupling hoặc state fixture bị dùng sai.
Không thêm dependency provider vào mọi use case chỉ để tick ma trận.

## 13. Thực nghiệm so effort sửa quy tắc

### 13.1. Định nghĩa phép thay đổi trước khi đo

PRACTICE_CONTEXT yêu cầu so thời gian sửa một quy tắc ở hai bản riêng và ở bản có mã dùng chung.
Chọn cùng một yêu cầu, cùng acceptance và cùng mức test.
Một ví dụ hợp scope là thay rule xử lý một sync outcome giả định trong nhánh thử, rồi revert sau khi đo; không thay dữ kiện bắt buộc của ca gốc.

Nếu chọn search rule, phải tạo variant requirement riêng có nhãn, không âm thầm đổi bảng search được giao.
Chẳng hạn thêm một tie-breaker cho dataset mở rộng có mô tả riêng, thay vì đổi `kế` thành tìm không dấu trái contract gốc.
Đầu ra đo phải nêu rule gốc, rule mới và fixtures mới được dùng cho phép thử đó.
Không gộp thời gian học toolchain lần đầu của một phương án với thời gian sửa quen tay của phương án kia rồi gọi đó là productivity chung.

### 13.2. Đo theo các phần việc tương đương

| Giai đoạn | Hai bản riêng | Có common rule |
|---|---|---|
| Hiểu requirement | Cùng đầu vào | Cùng đầu vào |
| Sửa rule | Kotlin native và Swift native | Một common implementation |
| Sửa mapping khi cần | Mỗi platform bị ảnh hưởng | Mỗi consumer bị ảnh hưởng |
| Unit regression | Hai bộ rule tests | Common tests + tests mapping cần thiết |
| Build/interop | Android và iOS | Android và iOS, gồm KMP boundary |
| Review | Hai implementation | Common rule và native consumers |
| Chạy integration | Cùng cases | Cùng cases |

Một lần sửa common không loại bỏ nhu cầu build/test cả hai apps.
Nếu API không đổi, native mapping có thể không cần sửa nhưng vẫn cần regression phù hợp.
Nếu public API đổi, effort interop có thể tăng; ghi nó vào kết quả, không bỏ để làm shared trông nhanh.
Ngược lại, không bắt shared viết lại UI không liên quan nếu native riêng cũng không làm.

### 13.3. Bảng thu thời gian thực, không điền sẵn kết quả

```text
Experiment ID:
Rule/requirement variant:
Developer familiarity and environment:
Start condition / branch / toolchain:

Separate native:
  analysis minutes:
  Android edit + test minutes:
  iOS edit + test minutes:
  integration/review minutes:
  elapsed wall-clock:
  total person-minutes:

Shared rule:
  analysis minutes:
  common edit + test minutes:
  consumer/interop minutes:
  integration/review minutes:
  elapsed wall-clock:
  total person-minutes:

Same acceptance cases:
Excluded setup/learning time and reason:
Result limitations:
```

Wall-clock và person-minutes khác nhau khi hai developer làm song song.
Không cộng thời gian hai lanes rồi gọi đó là elapsed time nếu chúng chạy đồng thời.
Không dùng một phép thử đơn lẻ để kết luận KMP luôn tiết kiệm một tỷ lệ cố định.
Ghi raw start/end hoặc activity log phù hợp giúp người đọc kiểm cách cộng.

### 13.4. Ví dụ số học độc lập để luyện đọc

Các số dưới đây là giả định, không phải kết quả đo project.
Hai bản riêng cần 12 phút phân tích chung, 24 phút sửa/test Android, 28 phút sửa/test iOS và 16 phút tích hợp/review chung.
Bản dùng chung cần 12 phút phân tích, 20 phút common edit/test, 10 phút consumer/interop và 16 phút integration/review.
Giả sử mọi việc tuần tự do một người thực hiện.

```text
Separate = 12 + 24 + 28 + 16 = 80 person-minutes.
Shared = 12 + 20 + 10 + 16 = 58 person-minutes.
Difference = 22 person-minutes.
Relative reduction = 22 / 80 × 100 = 27.5%.
```

Nếu Android/iOS lanes của bản riêng chạy song song sau phân tích, elapsed có thể là `12 + max(24,28) + 16 = 56` phút, trong điều kiện đủ người và không có dependency khác.
Person-minutes không vì vậy tự giảm còn 56.
Không so 58 phút tuần tự với 56 phút song song để kết luận một kiến trúc kém mà bỏ qua staffing/cost.
Phải công khai mô hình thực hiện.

### 13.5. Expected và interface không phải đối tượng đo productivity rule

Rule đã đặt common thuần có thể dùng với cả E và I.
Khác biệt E/I nằm ở cách cung cấp platform dependency, không phải số implementation của rule search/sync.
Đừng gán lợi ích của “common business rule” hoàn toàn cho expect/actual.

Một phép thử riêng về E/I có thể đo effort thêm fake preview hoặc thêm target, với cùng output.
Nó khác phép thử sửa một rule dùng chung.
Tách hai câu hỏi giúp kết luận chính xác: KMP chia sẻ policy giảm duplication, còn interface injection có thể giảm effort test/configuration của dependency.
Không trộn hai trục thành khẩu hiệu một cách luôn nhanh hơn.

## 14. Bài tập thực hành độc lập A–H

### 14.1. Quy ước

Mỗi nhánh là một ca độc lập; reset fixture theo đề.
A–D tập trung platform dependency, E–G dùng context sổ tay, H là số học effort giả định.
Không chạy code hoặc ghi PASS chỉ vì mẫu trông hợp lý.
Nộp declaration/wiring, expected, actual nếu đã chạy và evidence theo từng platform.

### 14.2. A — Hoàn thiện expected function

Bạn có PlatformSnapshot và formatter của mục 3.
Hãy tạo expected currentPlatformSnapshot trong commonMain, Android actual dùng Build.VERSION và iOS actual dùng UIDevice.
Dùng cùng package `lab.platform` và không đưa native type vào snapshot.

Yêu cầu:

1. Giải thích compiler chọn implementation lúc nào.
2. Nêu actual nào phục vụ iosArm64 và iosSimulatorArm64 nếu cùng dùng iosMain.
3. Viết một native smoke oracle không hardcode OS release text.
4. Chỉ ra điều compiler không thể chứng minh về returned data.

### 14.3. B — Fake hai platform trong một common test

Một preview cần label Android TEST-A/API31 và iOS TEST-I trong cùng process.
Consumer hiện gọi expected function trực tiếp.
Hãy refactor bằng interface injection, giữ formatter cũ và không thêm global mutable override.

Yêu cầu:

1. Viết interface và constructor consumer.
2. Tạo hai fake instances.
3. Assert mỗi consumer luôn dùng đúng fake khi gọi xen kẽ.
4. Phân biệt kết quả này với native API evidence.

### 14.4. C — Compiler diagnostic và source-set graph

Trong branch thử nghiệm, một developer đặt iOS actual cùng signature nhưng package `lab.platform.ios`.
Sau đó họ copy một actual khác vào leaf iosArm64Main để “sửa nhanh”, còn iosMain vẫn chứa file sai package.

Yêu cầu:

1. Vì sao cùng tên function chưa đủ matching?
2. Có thể iosArm64 pass nhưng simulator còn fail không? Nêu điều phải kiểm theo graph thực.
3. Cách sửa tối thiểu để shared iOS actual phục vụ hai targets?
4. Evidence nào cần sau sửa và vì sao không xóa simulator target?

### 14.5. D — Hybrid factory và scope

App có hai scenes với selectedNote/query độc lập.
Một stateless platform provider chỉ đọc OS info.
Một thiết kế mới gom provider, currentAccount, selectedNote, query và pendingDeepLink trong một expected object singleton.

Yêu cầu:

1. Những state nào không nên gộp vào singleton đó?
2. Thiết kế expected factory trả interface và scene-specific coordinator.
3. Fake provider được truyền ở đâu trong tests?
4. Hai scenes dùng chung provider có đồng nghĩa dùng chung selection không?

### 14.6. E — Search và phản hồi cũ

Dùng năm dòng gốc của `khoi-phuc-so-tay`.
A gửi T1 `kế`, sau đó T2 `họp`, T2 hoàn tất trước.
Sau đó cho T1 tới; lặp một ca riêng khi A đóng màn, một ca riêng khi đổi sang B trước T1.

Yêu cầu:

1. IDs cuối của A ở ca T1/T2 bình thường?
2. Ticket cần những identity nào để chặn stale apply?
3. Khi đổi B và query `sổ`, composite key/rev nào đúng?
4. Có nên đặt logic chặn stale response trong PlatformInfoProvider không?
5. Chạy cùng oracle với fake Android/iOS provider, nêu meaning cần bất biến.

### 14.7. F — R1 replay và R2 conflict

Nhánh này theo đúng timeline sync được giao.
R1 sửa A/N01 thành “Tuần mới” từ rev3; server áp dụng lên rev4 nhưng ACK mất.
App restart gửi lại chính R1 cùng nội dung.
Tiếp đó R2 sửa “Bản nháp A” từ rev4, trong khi server có “Bản nhóm” rev5.

Yêu cầu:

1. Server kiểm ledger hay base rev trước khi xử lý replay R1?
2. Rev sau replay R1 và queue khi client nhận ACK?
3. State conflict R2, có rev6 chưa?
4. Đổi B lúc response A tới muộn phải giữ gì?
5. Common action reducer có cần biết OS family không?

### 14.8. G — Migration và dừng task là hai ca riêng

G1: v1 lưu năm dòng gốc, một draft “Tuần mới” và R1 pending; v2 thêm last_synced_at nullable.
G2: reset từ dữ liệu gốc, queue R1 cho A/N01 và R3 đổi A/N02 thành “Họp chiều” từ rev1; dừng sau server apply R1 trước client ACK rồi chạy lại.

Yêu cầu:

1. G1 sau upgrade có bao nhiêu khóa/draft/pending và sync timestamps thế nào?
2. Nối mạng G1 replay R1 phải giữ rev nào?
3. G2 final rev của N01/N02 và số lần ghi mỗi command?
4. Vì sao không dùng state G2 làm đầu ca conflict R2?
5. OS label được phép xuất hiện ở evidence đâu và không được trở thành gì?

### 14.9. H — Tính effort với đơn vị rõ

Một phép thử độc lập có hai bản native riêng: phân tích 10 phút, Android edit/test 30 phút, iOS edit/test 35 phút, integration/review 20 phút.
Bản shared: phân tích 10 phút, common edit/test 25 phút, consumer check 12 phút, integration/review 20 phút.
Một người làm tuần tự trong mô hình cơ sở.
Nếu đủ hai người cho Android/iOS lanes, chỉ hai lanes đó của bản riêng chạy song song.

Yêu cầu:

1. Tổng person-minutes của hai phương án cơ sở?
2. Chênh lệch và tỷ lệ giảm so bản riêng?
3. Elapsed của bản riêng khi hai lanes song song?
4. Có được gọi elapsed song song đó là person-minutes không?
5. Những giới hạn nào phải ghi trước khi suy kết luận kiến trúc?
## 15. Đáp án tự đối chiếu A–H

### 15.1. A — Binding theo target, không theo runtime string

Compiler ghép expected declaration với actual được target nhìn thấy trong source-set graph.
Android binary dùng Android actual; iOS framework dùng iOS actual.
Trong hierarchy phù hợp, actual ở iosMain phục vụ cả iosArm64 và iosSimulatorArm64; không cần copy cùng implementation vào hai leaf.

Native smoke không hardcode release text: kiểm family đúng, displayName không blank, version null hoặc nonblank theo contract và Android API dương/iOS API null.
Ghi exact runtime OS vào report để đối chiếu.
Compiler kiểm declaration matching, không biết actual trả family sai hoặc đọc dữ liệu không phù hợp privacy.
Do đó cần contract test và native evidence riêng.

### 15.2. B — Constructor fake thay global override

Interface có một method read() trả PlatformSnapshot; consumer giữ private provider từ constructor.
Tạo FixedPlatformInfoProvider Android TEST-A/API31 và iOS TEST-I/null API, truyền mỗi object vào một service riêng.
Gọi first, second, first và so labels để chắc dependency không bị thay toàn cục.

Không cần fake actual của target để làm test này.
Đường expected trực tiếp vẫn có thể giữ để học compiler binding, nhưng consumer cần fake nên đổi sang I hoặc H.
Common test chỉ chứng minh wiring/value formatting, không chứng minh Build.VERSION hoặc UIDevice được đọc đúng trên môi trường native.
Phải ghi điều đó trong evidence thay vì sao chép PASS sang native rows.

### 15.3. C — Package thuộc matching contract

`lab.platform.ios.currentPlatformSnapshot` là declaration khác với expected trong `lab.platform`.
Tên function giống nhau chưa đủ.
Nếu leaf iosArm64Main có actual đúng mà simulator không nhìn thấy, device target có thể có evidence khác simulator; cần kiểm graph và compile cả hai, không suy từ một target.

Cách sửa hợp scope là đặt actual đúng package/signature ở iosMain được hai iOS targets dùng, gỡ actual leaf dư để tránh conflict.
Sau sửa, compile iOS device/simulator và smoke native contract khi có môi trường thực thi.
Không xóa simulator target để che thiếu actual nếu nó thuộc support matrix.
Không sửa generated headers bằng tay vì chúng là output, không là source của actualization.

### 15.4. D — Provider stateless có thể share, state UI không nên bị gom

Current account, selected note, query và pending deep-link có ownership/lifetime riêng.
Selection/query theo scene; pending target theo session/navigation và phải xóa khi account đổi.
Gom chúng vào expected object singleton tạo coupling và nguy cơ hai cửa sổ lấy nhầm lựa chọn.

Expected factory chỉ trả PlatformInfoProvider native.
App/feature bootstrap tạo provider theo scope phù hợp, rồi scene coordinator nhận provider cùng state owner riêng.
Tests truyền fixed fake trực tiếp vào constructor, không gọi default native factory.
Hai scenes dùng chung provider không đồng nghĩa chung selection; provider contract không chứa selection.
Nếu provider sau này có observer/resource, review lifecycle lại thay vì mặc định singleton vẫn phù hợp.

### 15.5. E — A giữ N02/N03, B giữ B/N01 rev8

T2 `họp` là intent mới nhất nên cuối A là N02,N03 dù T1 `kế` trả sau.
Ticket nên giữ account/session hoặc screen generation, request sequence/ID và query/selection identity cần cho apply.
Check thực hiện tại state owner lúc apply; closing screen hoặc switching account làm ticket cũ stale.

Ở ca B query `sổ`, kết quả là B/N01, title “Sổ riêng”, rev8.
A/N01 cùng ID không được lọt vào bằng việc chỉ so id mà quên account.
PlatformInfoProvider không quản lý stale response; đó là trách nhiệm screen/session state owner.
Chạy với hai fake platform chỉ đổi label; IDs, owners, revs và stale-drop outcome không đổi.

### 15.6. F — Ledger replay trước revision check

Server fake tra `(account, commandId)` và cùng nội dung đã ghi trước khi so base rev.
R1 replay cùng payload trả kết quả đã ghi, A/N01 vẫn rev4; sau ACK được xác minh, client xóa R1 khỏi queue.
Dùng lại R1 cho nội dung khác phải bị từ chối và không thay dữ liệu.

R2 dựa rev4 gặp server “Bản nhóm” rev5 nên conflict: giữ “Bản nháp A” và server snapshot, chưa rev6.
Khi đổi B, UI chỉ thấy B/N01 “Sổ riêng” rev8; R2 vẫn thuộc A, không gửi bằng session B và quay A vẫn resolve được.
Common action reducer không cần OS family.
Nếu Android/iOS cần schedule khác nhau, khác ở cơ hội thực thi, không đổi meaning conflict/replay.

### 15.7. G — Giữ các ca và dữ liệu độc lập

G1 sau upgrade có năm composite keys, một draft và một pending R1.
`last_synced_at` của các dòng cũ vẫn null vì chưa có thời điểm xác nhận được cung cấp.
Nối mạng/replay R1 đúng ledger giữ A/N01 rev4, rồi client nhận ACK và xóa R1.

G2 final A/N01 rev4 và A/N02 rev2, N02 title “Họp chiều”.
Mỗi R1/R3 có đúng một server write dù R1 có thể được gửi lại sau lost ACK.
Không dùng state G2 làm đầu ca conflict vì context quy định các ca độc lập và R2 timeline có base/server versions riêng.

OS label có thể nằm trong metadata report cùng exact OS/build để giải thích môi trường.
Nó không là account key, command ID, server revision, authorization hay last_synced_at.
Không điền dữ liệu chưa có bằng thời điểm chạy platform provider.

### 15.8. H — Person-minutes và elapsed khác nhau

```text
Separate sequential person-minutes:
  10 + 30 + 35 + 20 = 95.

Shared sequential person-minutes:
  10 + 25 + 12 + 20 = 67.

Difference:
  95 - 67 = 28 person-minutes.

Relative reduction:
  28 / 95 × 100 ≈ 29.47%.

Separate parallel elapsed, under the given model:
  10 + max(30,35) + 20 = 65 minutes.
```

65 phút elapsed không thay 95 person-minutes effort trong giả định staffing đó.
Cần ghi developer familiarity, setup, toolchain, scope test/review, mức song song và variance trước khi suy kết luận.
Một case synthetic không chứng minh KMP luôn giảm 29,47% effort.
Lợi ích một common rule và trade-off E/I/H là hai câu hỏi có liên quan nhưng không đồng nhất.

## 16. Runbook sửa lỗi trong lab

### 16.1. Không tìm thấy actual khi build iOS

Ghi exact target, KGP, source-set graph và diagnostic.
Kiểm expected/actual cùng package, signature, visibility phù hợp và file thật nằm trong source set target nhìn thấy.
Kiểm actual ở iosMain có được dùng bởi cả device/simulator hay bị custom hierarchy tách mất.

Không copy actual vào nhiều nơi trước khi hiểu graph.
Không sửa bằng cách xóa expected rồi viết Android import trong commonMain.
Sau sửa, compile cả iOS targets thuộc matrix và Android để tránh sửa một đường làm hỏng đường khác.
Lưu diagnostic trước/sau và revert mọi lỗi chủ động của bài thử.

### 16.2. Interface implementation compile nhưng release dùng fake

Tìm composition entry point của build variant/scheme thực.
Kiểm factory nào được gọi, object nào được truyền và có binding override dành cho preview/test bị giữ lại không.
Không suy class name native tồn tại trong repository nghĩa nó được dùng trong release.

Sửa wiring, thêm composition smoke có scope phù hợp và giữ preview entry point tách.
Không thêm một `if release then ...` sâu trong business consumer; chọn dependency tại bootstrap.
Nếu DI framework được dùng, kiểm container test và production không chia mutable global binding vô ý.
Evidence cần thuộc artifact/variant được phát hành, không chỉ unit test container khác.

### 16.3. Hai đường E/I trả thông tin khác nhau

So contract fields, không chỉ label cuối.
Một đường có thể hardcode version, một đường đọc systemName còn đường kia cố định iOS, hoặc một formatter trim khác.
Xác định khác biệt có do contract chưa chốt hay implementation drift.

Nếu cùng scope, trích helper native để cả actual và provider dùng chung trong phiên bản cuối.
Giữ abstraction khác nhau ở wiring, không nhân đôi native read vô lý.
Nếu contract muốn label iPadOS khác, cập nhật model/tests có chủ đích cho cả đường.
Không sửa test bằng wildcard chấp nhận mọi string khiến contract mất ý nghĩa.

### 16.4. Common test gọi actual và fail vì thiếu runtime

Phân loại test: pure formatter, consumer injection hay native API read.
Pure tests dùng PlatformSnapshot values; injection tests dùng fake provider.
Native read cần môi trường Android/iOS phù hợp và target task thật.

Không hardcode OS result trong common test để nó pass trên một máy.
Không dùng một fake native API shadow không phản ánh runtime rồi claim device PASS.
Có thể dùng host test harness được dự án hỗ trợ, nhưng ghi đúng evidence layer và giới hạn.
Nếu môi trường không có macOS/Xcode, đánh iOS compile/runtime NOT_RUN/BLOCKED theo thực tế, không suy từ Android.

### 16.5. Sổ tay lệch kết quả khi đổi platform provider

Trước hết reset năm dòng gốc và xác nhận mỗi ca độc lập.
So keys theo account/id, archived filter, query trim/case/diacritics và sorting.
Kiểm actual/provider có vô tình giữ currentAccount/query hoặc chọn rule theo OS label không.

Nếu có coupling, chuyển policy về common pure rule và state về owner đúng scope.
Nếu chỉ callback out-of-order, sửa ticket compare-and-apply, không đổi provider.
Nếu R1 replay conflict sai, kiểm server fake ledger order trước revision check.
Provider OS không phải nơi sửa những lỗi đó; giữ finding tại đúng boundary và chạy regression cả hai nền tảng.

### 16.6. Thay rule chung làm Swift consumer fail

Kiểm public signature có đổi không hay chỉ implementation common.
Nếu API đổi, inspect generated interface và cập nhật facade/consumer ở một nơi.
Nếu API không đổi nhưng framework stale, kiểm artifact/source build provenance trước khi sửa caller theo một signature cũ.

Không sửa generated header bằng tay hoặc bỏ iOS test khỏi pipeline.
Không coi Kotlin tests pass là đã hoàn tất thay rule cho iOS consumer.
Record việc sửa mapping/interop vào effort experiment nếu nó thuộc thay đổi thực, để so sánh chi phí không thiên lệch.
Kết thúc khi consumer compile và relevant common/native assertions có Actual đúng.

## 17. Hồ sơ nộp và tiêu chí tự đánh giá

### 17.1. Những file/đầu ra trong project lab

Người học có thể tổ chức khác tên folder mẫu, nhưng hồ sơ phải chỉ ra:

| Đầu ra | Nội dung cần xem |
|---|---|
| Common model/formatter | Không import platform, semantics fields rõ |
| Expected declaration | API nhỏ, không implementation common |
| Android/iOS actual | Đúng package/signature và native read |
| Interface path | Provider implementations và constructor consumer |
| Hybrid nếu chọn | Expected factory tại composition boundary |
| Fakes/common tests | Hai instances, formatter/search/action vectors |
| Native/Swift smoke | Artifact/target, imported API và OS read |
| Regression context | Search, T1/T2, recovery/ownership đúng dữ kiện |
| Decision note | Lý do chọn E/I/H và điều kiện xem lại |
| Effort experiment | Cùng scope, units, raw timings, limitations |

Không nộp một ảnh label “Android” rồi coi mọi tiêu chí đã đạt.
Không cần tạo nhiều abstraction hơn yêu cầu để hồ sơ trông lớn.
Chất lượng nằm ở matching đúng, dependency rõ và invariant giữ được khi thay implementation.

### 17.2. Evidence record bắt buộc của ngữ cảnh

```text
Case ID / independent fixture reset:
Android or iOS:
OS version / device or simulator / architecture:
App/shared build and Kotlin/KGP/Xcode where applicable:
Provider strategy E/I/H and implementation:
Interruption method:
Account and note composite key:
Revision before / after:
Draft and pending command IDs/counts:
Expected:
Actual:
Evidence of rerun / server ledger / local readback:
Status: PASS / FAIL / NOT_RUN / BLOCKED / N/A with reason
Simulation or physical-device result:
Owner / defect / follow-up:
```

Report của ca search ghi IDs và account, không chỉ số lượng.
Report lost ACK ghi server write count, rev và queue trước/sau, không chỉ “sync success”.
Report migration ghi năm khóa, draft, R1 và null last_synced_at.
Không copy kết quả mô phỏng sang cột thiết bị; ghi cách tạo gián đoạn thực và giới hạn của nó.

### 17.3. Checklist trước khi kết luận

- [ ] PlatformSnapshot chỉ có thông tin cần thiết, không định danh người dùng/thiết bị riêng tư.
- [ ] OS version text không bị dùng để so capability bằng chuỗi.
- [ ] Expected/actual cùng package và matching signature.
- [ ] Actual ở source set được đúng targets nhìn thấy; không duplicate tùy tiện.
- [ ] Android API chỉ ở Android implementation, UIKit chỉ ở iOS implementation.
- [ ] Interface consumer nhận dependency qua constructor, không đọc service locator mutable.
- [ ] Fake mỗi test có scope riêng; hai fake cùng process không ảnh hưởng nhau.
- [ ] Hybrid factory chỉ wiring default native, không chứa business rules.
- [ ] Provider không giữ Activity, scene, current account hoặc pending deep link.
- [ ] Search giữ dấu, trim/case/sort/account/archived đúng bảng được giao.
- [ ] T2 trước T1 không làm UI quay lại kết quả cũ.
- [ ] Đóng màn/đổi account chặn callback A áp vào UI mới.
- [ ] R1 replay tra ledger đúng thứ tự và không lên rev5 vì retry.
- [ ] R2 conflict giữ draft/server, chưa rev6 và không gửi bằng B session.
- [ ] Migration giữ năm keys/một draft/một R1, sync timestamps cũ null.
- [ ] Ca R1/R3 dừng task độc lập ca conflict, mỗi command ghi một lần.
- [ ] SavedStateHandle/SceneStorage chỉ giữ state UI nhỏ phù hợp, không thay durable draft/outbox.
- [ ] WorkManager/BGTaskScheduler không bị hứa deadline đánh thức bắt buộc.
- [ ] Common tests, target compile và native evidence có nhãn riêng.
- [ ] So effort giữ cùng acceptance, phân biệt elapsed và person-minutes.

Các ô là yêu cầu tự kiểm, chưa mang trạng thái PASS sẵn.
Nếu mới có code và expected, ghi NOT_RUN cho runtime.
Nếu chưa có iOS toolchain, ghi thiếu evidence rõ thay vì tuyên bố hai platform tương đương.

### 17.4. Mẫu decision note ngắn

```text
Decision:
  Use interface at consumer; choose native default through [entry point / expect factory].
Reason:
  Platform information is a small capability; tests need independent fake instances.
Scope:
  OS family/version display only; no auth, storage, navigation or scheduler policy.
Evidence:
  Common tests ...; Android ...; iOS ...; Swift consumer ...
Unknowns:
  Record NOT_RUN/BLOCKED accurately.
Revisit:
  New targets, dynamic observations, resource lifetime or broader capability requirements.
```

Nếu chọn E trực tiếp, có thể ghi lý do primitive nhỏ và test formatter thuần là đủ cho nhu cầu hiện tại.
Không cần giả I/H luôn có lợi hơn để hợp rubric.
Điều cần đạt là nhận diện trade-off, không để dependency/lifetime ngầm vượt scope.

## 18. Tài liệu đối chiếu và điểm ghi nhớ

Các tài liệu sau được mở khi soạn ngày 15/12/2026.
Chọn đúng version khi áp dụng vì Kotlin/Native export, source-set hierarchy, Android plugin và Swift interop có thể đổi theo toolchain.
Những snippet trong bài chưa được build/chạy, còn academic/content QA là bước độc lập chưa thực hiện trong lượt viết.

| Chủ đề | Nguồn chính thức | Câu hỏi được hỗ trợ |
|---|---|---|
| Matching expected/actual | [Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html) | Declaration matching, source-set trung gian và các lựa chọn interface |
| Kết nối platform APIs | [Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html) | Native implementation, entry points và expected factory |
| Android OS information | [Build.VERSION](https://developer.android.com/reference/android/os/Build.VERSION) | Release text khác API level runtime |
| iOS version display | [UIDevice.systemVersion](https://developer.apple.com/documentation/uikit/uidevice/systemversion) | Nguồn version text Apple platform |

`expect/actual` giúp compiler nối một API common với implementation theo target.
Interface injection giúp consumer biểu lộ dependency và cho phép nhiều implementation/fake theo instance.
Expected factory có thể đứng ở composition boundary để kết hợp hai lợi ích mà không làm business consumer biết native class.

Trong sổ tay thực hành, tên nền tảng chỉ là thông tin hiển thị hoặc metadata môi trường.
Quy tắc search, account isolation, R1 replay, R2 conflict và dữ liệu sống qua upgrade phải giữ cùng meaning trên Android/iOS.
Storage và scheduling native vẫn có owner, lifecycle và evidence riêng.
Chọn cách cung cấp dependency sao cho việc test, thay implementation và bàn giao trách nhiệm đều rõ, rồi kiểm bằng cùng fixture thay vì đo thành công bằng số dòng dùng chung.
