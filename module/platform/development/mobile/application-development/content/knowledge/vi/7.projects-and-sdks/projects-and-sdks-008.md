# Thiết lập feature flag và cấu hình theo môi trường

Trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, người học thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc hoặc cân nhắc giải pháp đa nền tảng. Khi ứng dụng lớn hơn một bản demo, nhóm phát triển cần trả lời hai câu hỏi liên quan nhưng khác nhau: **bản ứng dụng đang kết nối môi trường nào?** và **tính năng nào được phép xuất hiện, hoạt động ở thời điểm này?** Cấu hình theo môi trường (*environment configuration*) và cờ tính năng (*feature flag*) giúp trả lời hai câu hỏi ấy mà không phải sửa thủ công mã nguồn trước mỗi lần build.

Nếu tổ chức thiếu quy tắc rõ ràng, bản thử nghiệm có thể ghi dữ liệu lên máy chủ sản xuất, một cờ bật thử có thể vô tình xuất hiện với tất cả người dùng, hoặc ứng dụng mất mạng sẽ thay đổi hành vi không dự đoán được. Đặc biệt trên di động, **ứng dụng đã phát hành có thể hoạt động ngoại tuyến nhiều ngày và không nâng cấp ngay**, nên thiết kế phải tính cả giá trị mặc định, phiên bản cũ, quyền truy cập và vòng đời ứng dụng.

Bài này hướng dẫn phân loại cấu hình, tổ chức dự án Android/iOS, xây hợp đồng cho cờ tính năng, triển khai an toàn theo nhóm người dùng, kiểm thử và xử lý sự cố. Mọi tên miền `example.invalid`, định danh và giá trị cấu hình trong ví dụ là **giả định dành cho học tập**, không phải địa chỉ máy chủ thật.

## 1. Mục tiêu và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt cấu hình **dev/staging/prod**, bản build debug/release và trạng thái **bật/tắt feature flag**; không dùng các khái niệm này thay thế nhau.
2. Biết nên cố định thông số nào **lúc build** và nên thay đổi thông số nào **khi ứng dụng chạy**.
3. Thiết lập cấu hình theo môi trường với Android product flavors/build variants và iOS schemes/build configurations/`.xcconfig`.
4. Xác định giá trị mặc định an toàn khi tải cấu hình từ xa thất bại hoặc thiết bị mất mạng.
5. Thiết kế quá trình rollout/rollback, giới hạn phiên bản, theo dõi kết quả và dọn các cờ đã hết nhiệm vụ.
6. Kiểm chứng môi trường, quyền, offline, tính nhất quán dữ liệu và khả năng tương thích trên cả thiết bị ảo lẫn thiết bị thật.

### Ứng dụng mẫu: Nhật ký công việc

Nhóm phát triển một ứng dụng ghi công việc cho nhân viên hiện trường. Người dùng có thể **tạo, sửa và lưu công việc cục bộ** khi không có mạng. Bản mới dự kiến bổ sung **trình soạn thảo công việc mới**, **đính kèm ảnh** và **đồng bộ lên máy chủ** khi có kết nối.

Nhóm có ba môi trường:

| Môi trường | Mục đích | Ví dụ máy chủ API | Dữ liệu và người sử dụng |
|---|---|---|---|
| **Development (dev)** | Lập trình và thử nhanh những thay đổi chưa ổn định | `api-dev.example.invalid` | Dữ liệu giả lập; tài khoản thử nghiệm |
| **Staging** | Kiểm thử tích hợp và nghiệm thu trước phát hành | `api-staging.example.invalid` | Dữ liệu thử đại diện, tách khỏi sản xuất |
| **Production (prod)** | Phục vụ người dùng cuối | `api.example.invalid` | Dữ liệu thật; quyền truy cập sản xuất |

Hai cờ tính năng của bài tập:

- `new_task_editor`: bật giao diện soạn công việc phiên bản mới cho nhóm được chọn.
- `photo_attachment`: cho phép người dùng **đi vào luồng đính kèm ảnh**, nhưng vẫn phụ thuộc quyền truy cập, API Android/iOS, khả năng lưu và quy định nghiệp vụ.

Quy tắc bất biến trong ví dụ: **tính năng lưu công việc ngoại tuyến tối thiểu phải tiếp tục hoạt động**. Không dùng một cờ giao diện để làm mất dữ liệu cũ hoặc xóa bảng lưu trữ. Nếu có đồng bộ, “đã lưu trên thiết bị” và “đã đồng bộ với máy chủ” phải có trạng thái riêng.

## 2. Phân biệt ba trục cấu hình

Một lỗi tư duy phổ biến là coi mọi tổ hợp như `dev = bật tất cả` và `prod = tắt tất cả`. Thực tế cần tách ba trục:

| Trục | Ví dụ giá trị | Được quyết định khi nào? | Thay đổi có cần cài bản mới? |
|---|---|---|---|
| **Môi trường triển khai** | `dev`, `staging`, `prod` | Thường chọn khi build/đóng gói | Thường **có**, nếu endpoint, bundle ID và signing nằm trong bản build |
| **Chế độ build** | `debug`, `release` | Khi build | **Có** |
| **Feature flag** | `new_task_editor = true/false` | Tại build, từ cấu hình local hoặc từ dịch vụ cấu hình từ xa | **Không nhất thiết**, nếu mã tính năng đã nằm trong ứng dụng và flag được cập nhật lúc chạy |

Ví dụ **`stagingRelease`** trên Android là một bản được build theo cấu hình release nhưng dùng môi trường staging; điều đó **không làm bản build trở thành bản production**. Ngược lại, `prodDebug` vẫn có thể kết nối production nếu người thiết kế không ngăn nó. Tên variant tự nó không phải cơ chế bảo mật.

```text
Môi trường:      dev          staging          prod
Chế độ build:   debug/release  debug/release     debug/release
Feature flags:  bật/tắt theo chính sách và điều kiện từng bản cài

Ví dụ:
  devDebug + new_task_editor=ON
  stagingRelease + new_task_editor=ON cho nhóm QA
  prodRelease + new_task_editor=ON cho 5% nhóm đủ điều kiện
```

Ba giá trị cấu hình cần được ghi riêng trong nhật ký kiểm thử: `environment`, `buildType` và `effectiveFlags`. Khi một người nói “lỗi chỉ xuất hiện trên production”, hãy xác định họ nói về **máy chủ production**, **bản release**, hay **nhóm người dùng đã được bật một flag**.

## 3. Chọn cấu hình build-time và runtime

### 3.1. Cấu hình build-time

Build-time configuration được đóng vào ứng dụng lúc biên dịch/đóng gói. Phù hợp cho:

- Tên ứng dụng và nhãn phân biệt bản dev/staging (ví dụ “Nhật ký công việc [STG]”).
- Android `applicationId` và iOS `PRODUCT_BUNDLE_IDENTIFIER` để cài bản thử và bản chính cạnh nhau nếu cần.
- Máy chủ API mặc định và mã định danh môi trường của bản build.
- Chế độ logging hoặc công cụ chẩn đoán phù hợp với từng bản; không bật ghi dữ liệu nhạy cảm vì đây là debug.
- Quy tắc chọn cấu hình signing và luồng phân phối theo môi trường.

**Không dùng build-time config như nơi cất bí mật.** Chuỗi trong APK/IPA, tệp `BuildConfig`, resource hay `Info.plist` có thể bị trích xuất. API secret, mật khẩu máy chủ, private key và khóa ký phải được giữ trong cơ chế bí mật phù hợp; phía máy chủ phải xác thực và phân quyền thực sự.

### 3.2. Cấu hình runtime và remote flags

Runtime configuration có thể được đọc từ tệp local, bộ nhớ hoặc dịch vụ cấu hình từ xa sau khi app khởi động. Phù hợp cho:

- Bật/tắt một giao diện mới đã được đóng trong bản app.
- Triển khai tính năng từng phần (rollout) và dừng tính năng khi có sự cố.
- Điều chỉnh một giá trị vận hành không nhạy cảm, ví dụ số mục hiển thị mặc định, trong phạm vi đã kiểm thử.
- Thử nghiệm tính năng cho một nhóm người dùng, nếu có cơ chế phân nhóm và đo lường phù hợp.

**Không phải mọi điều khiển từ xa đều thay đổi được ngay:** app đang offline không nhận giá trị mới; app bị hệ điều hành tạm dừng không lập tức tải lại; người dùng bản cũ chưa chứa mã tính năng sẽ không thể bật tính năng đó chỉ nhờ flag. Cần xét chính sách làm mới, cache, thời hạn giá trị và yêu cầu phiên bản tối thiểu.

### 3.3. Phân loại cấu hình theo rủi ro

| Thông số | Đặt ở đâu là phù hợp? | Vì sao? |
|---|---|---|
| Endpoint `dev/staging/prod` | Build-time theo môi trường; được kiểm tra khi khởi động | Tránh bản production bị cấu hình từ xa chuyển ngầm sang backend thử |
| `applicationId`/bundle identifier | Build-time | Định danh gói và ký ứng dụng, không thể đổi bằng remote flag |
| Khóa bí mật ký bản phát hành | Kho bí mật của quá trình build/phát hành | Không đóng vào ứng dụng hoặc đẩy vào repository |
| `new_task_editor` | Runtime flag với mặc định cục bộ | Cho phép phát hành theo nhóm mà không cần build lại |
| `photo_attachment` | Runtime flag **kèm** kiểm tra quyền/khả năng hệ thống | Flag không tự cấp quyền hay bảo đảm lưu ảnh thành công |
| `enable_diagnostics` | Chính sách build + điều khiển runtime được kiểm soát | Tránh thu thập log nhạy cảm; phân biệt telemetry và debug local |
| Quyền truy cập dữ liệu của người dùng | **Máy chủ và hệ thống xác thực/phân quyền** | Flag trong client không thể thay thế authorization |
| Thông số tác vụ nền | Hợp đồng và giới hạn an toàn đã xác định, có thể bổ sung remote policy | Android/iOS vẫn quyết định thời điểm thực thi công việc nền |

Một giá trị đáng được điều khiển từ xa khi nó có **mục đích rõ, tác động giới hạn, giá trị mặc định an toàn và kiểm thử được cả hai trạng thái**. Tránh biến toàn bộ cấu hình kỹ thuật và chính sách bảo mật thành flag để vận hành tùy tiện.

## 4. Thiết kế tổ chức cấu hình và trách nhiệm module

Ứng dụng nhỏ có thể để cấu hình trong app module; dự án nhiều feature nên thống nhất hợp đồng và nơi phân giải các cờ.

```text
app/
  build config / xcconfig       # môi trường, app id, host mặc định
  composition root             # khởi tạo các dịch vụ, DI
core/config/
  AppEnvironment               # dev / staging / prod
  AppConfiguration             # thông số bất biến của bản build
core/featureflags/
  FeatureFlagSnapshot          # giá trị hiệu lực có kiểu rõ
  FeatureFlagProvider          # đọc/cập nhật snapshot
feature/tasks/
  TasksScreen                  # hỏi new_task_editor
feature/inspections/
  AttachmentFlow               # hỏi photo_attachment và quyền hệ thống
data/
  repository / local storage   # lưu dữ liệu công việc, tách quyền sở hữu
platform/
  permissions, notifications   # adapter Android/iOS nếu thực sự cần
```

Đây là **sơ đồ trách nhiệm**, không bắt buộc mỗi thư mục phải là một Gradle module hay Swift Package riêng. Với một ứng dụng nhỏ, có thể giữ chung module build nhưng chỉ cho feature phụ thuộc vào một **interface cấu hình**. Khi tách module, hạn chế feature import trực tiếp cấu hình phát hành hoặc SDK remote config của vendor.

```mermaid
flowchart TD
    BUILT["Cấu hình build đã chọn: dev/staging/prod"] --> RES["Configuration Resolver"]
    FALLBACK["Mặc định an toàn trong app"] --> RES
    CACHE["Cache flag đã xác minh (nếu có)"] --> RES
    REMOTE["Remote configuration đã kiểm tra"] --> RES
    RES --> SNAPSHOT["Effective Flag Snapshot"]
    SNAPSHOT --> TASKS["Feature Tasks"]
    SNAPSHOT --> INS["Feature Inspections"]
    BUILT --> CLIENT["API client trỏ đúng môi trường"]
    CLIENT --> SERVER["Backend của môi trường tương ứng"]
```

**Ranh giới cần giữ:** môi trường build chọn backend và định danh ứng dụng; provider flag cung cấp **quyết định bật/tắt** cho feature. Không để cấu hình từ xa quyết định lại địa chỉ sản xuất tùy ý, không để màn hình tự tải raw JSON từ server rồi đoán kiểu. Các tầng nghiệp vụ và lưu trữ vẫn phải áp dụng quy tắc dữ liệu độc lập với việc một nút có được hiển thị hay không.

### Hợp đồng cấu hình có kiểu rõ ràng

Một snapshot hữu ích có thuộc tính:

- **Bất biến** trong một lần sử dụng: các màn hình đọc cùng phiên bản snapshot trong cùng một quyết định.
- **Giá trị mặc định** cho mỗi flag; không bỏ mặc xử lý khi server thiếu khóa.
- **Nguồn và thời điểm:** biết snapshot từ default, cache hay remote; biết thời điểm đã đồng bộ để gỡ lỗi.
- **Quy tắc phiên bản:** không bật tính năng nếu client không hỗ trợ hoặc migration chưa hoàn tất.
- **Tính nhất quán:** nếu flag thay đổi khi đang điền biểu mẫu, không đột ngột làm biến mất dữ liệu chưa lưu.

Đặt tên flag theo **hành vi** như `new_task_editor`, tránh tên mơ hồ `v2`, `flagA`. Dùng một quy ước tên nhất quán và chủ sở hữu flag (người/nhóm quản lý, thời hạn xem lại).

## 5. Android: product flavors và build variants

Trong dự án Android dùng Gradle, **product flavor** là cơ chế thường dùng để tạo biến thể theo môi trường; **build type** chọn các đặc điểm debug/release. Cấu hình cụ thể phụ thuộc Android Gradle Plugin của dự án.

### 5.1. Ví dụ Kotlin DSL cho Android app module

Đoạn sau minh họa **khối `android { ... }`** trong `app/build.gradle.kts` khi module áp dụng Android application plugin. Cấu hình plugin, SDK, namespace và signing được thiết lập riêng.

```kotlin
android {
    flavorDimensions += "environment"

    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
            resValue("string", "app_environment", "dev")
            resValue("string", "api_host", "api-dev.example.invalid")
        }
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
            resValue("string", "app_environment", "staging")
            resValue("string", "api_host", "api-staging.example.invalid")
        }
        create("prod") {
            dimension = "environment"
            resValue("string", "app_environment", "prod")
            resValue("string", "api_host", "api.example.invalid")
        }
    }
}
```

Ở đây `resValue` thêm các string resources theo flavor, ví dụ `R.string.app_environment` và `R.string.api_host`. Dùng giá trị hostname tránh đưa credential vào resource; app phải kiểm tra và dùng **HTTPS** với thiết lập bảo mật mạng phù hợp. Không dùng tên host này như bằng chứng rằng endpoint tồn tại trong bài tập.

Nếu cần hằng số compile-time cho Kotlin/Java, Android Gradle Plugin cũng hỗ trợ `buildConfigField`; hãy bật sinh `BuildConfig` theo quy tắc phiên bản AGP đang sử dụng và chú ý cú pháp literal Java cho giá trị chuỗi. Cả resource lẫn `BuildConfig` đều **nằm trong gói cài**, không chứa bí mật.

### 5.2. Build và xác định variant

Với cấu hình ví dụ, các variant thường gặp gồm `devDebug`, `devRelease`, `stagingDebug`, `stagingRelease`, `prodDebug`, `prodRelease`. Từ thư mục root có Gradle Wrapper:

```powershell
# Windows PowerShell: build APK cho môi trường staging, build type debug.
.\gradlew.bat :app:assembleStagingDebug
```

```bash
# macOS/Linux: build APK debug cho dev.
./gradlew :app:assembleDevDebug
```

Tên task và đường dẫn APK có thể khác nếu dự án có thêm flavor dimensions hoặc tùy chỉnh output. Kiểm tra Gradle tasks và artifact thực tế. `assembleProdRelease` là bước build release variant; còn ký mã, kiểm thử và phát hành lên cửa hàng ứng dụng là các bước riêng.

**Ngăn nhầm môi trường:** dùng `applicationIdSuffix` cho dev/staging để có thể cài cạnh bản chính, đặt tên/biểu tượng thử dễ phân biệt, hiển thị nhãn môi trường trong bản nội bộ và xác minh host thực sự tại thời điểm chạy. CI cần ràng buộc rõ biến thể cho từng luồng phát hành. Với công việc có thể sửa dữ liệu thật, **không dựa vào màu icon hay tên variant để bảo vệ production**: backend phải xác thực và phân quyền đúng.

### 5.3. Đọc cấu hình trong Kotlin

Ví dụ hàm đọc hai giá trị resource được chọn bởi flavor:

```kotlin
data class AppConfiguration(
    val environment: String,
    val apiHost: String
)

fun loadConfiguration(context: android.content.Context): AppConfiguration {
    val environment = context.getString(R.string.app_environment)
    val host = context.getString(R.string.api_host)

    require(environment in setOf("dev", "staging", "prod")) {
        "Unsupported build environment"
    }
    require(host.isNotBlank() && !host.contains("/")) {
        "Invalid API host"
    }

    return AppConfiguration(environment, host)
}
```

Đoạn này cần đặt trong package/module có thể truy cập resource `R` của app và được cấu hình Gradle tương ứng. Kiểm tra `host` trên chỉ là **xác nhận định dạng sơ bộ**; thực tế phải có chính sách host tin cậy, URL parsing và cấu hình kết nối HTTPS phù hợp. Không để người dùng nhập một hostname tùy ý để chuyển bản sản xuất sang server lạ.

## 6. iOS: schemes, build configurations và `.xcconfig`

Trên iOS, Xcode có **scheme** để lựa chọn cách build/run/archive và **build configuration** (thường là Debug/Release, có thể bổ sung Dev/Staging/Production). Tệp `.xcconfig` lưu build settings để tránh sửa tay trên nhiều màn hình cấu hình. Các giá trị có thể được truyền vào `Info.plist` tại bước build.

### 6.1. Mẫu cấu hình theo môi trường

Ví dụ tách các tệp:

```text
Configuration/
  Development.xcconfig
  Staging.xcconfig
  Production.xcconfig
```

Nội dung minh họa:

```ini
// Development.xcconfig
APP_ENV = dev
API_HOST = api-dev.example.invalid
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.dev
```

```ini
// Staging.xcconfig
APP_ENV = staging
API_HOST = api-staging.example.invalid
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.staging
```

```ini
// Production.xcconfig
APP_ENV = prod
API_HOST = api.example.invalid
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
```

Trong Xcode, tạo hoặc gán **build configurations** tương ứng với các tệp này; thiết lập schemes để Run/Test/Archive chọn đúng configuration. Nếu dự án có tệp build settings cơ sở, dùng cơ chế include/cấu hình kế thừa phù hợp để các bản không vô tình thiếu signing, Swift flags hoặc dependency.

Để code Swift đọc giá trị, có thể định nghĩa các khóa trong `Info.plist` của app target:

```xml
<key>AppEnvironment</key>
<string>$(APP_ENV)</string>
<key>ApiHost</key>
<string>$(API_HOST)</string>
```

Đây là **đoạn nội dung của một property-list dictionary** đang có, không phải tệp `Info.plist` hoàn chỉnh. Tên `AppEnvironment` và `ApiHost` là khóa do dự án tự định nghĩa.

### 6.2. Đọc cấu hình từ Swift

```swift
import Foundation

enum AppEnvironment: String {
    case dev, staging, prod
}

struct AppConfiguration {
    let environment: AppEnvironment
    let apiBaseURL: URL

    static func load(bundle: Bundle = .main) throws -> AppConfiguration {
        guard
            let value = bundle.object(forInfoDictionaryKey: "AppEnvironment") as? String,
            let environment = AppEnvironment(rawValue: value),
            let host = bundle.object(forInfoDictionaryKey: "ApiHost") as? String,
            !host.isEmpty,
            !host.contains("/")
        else {
            throw ConfigError.invalidBuildConfiguration
        }

        guard let url = URL(string: "https://\(host)/") else {
            throw ConfigError.invalidBuildConfiguration
        }
        return AppConfiguration(environment: environment, apiBaseURL: url)
    }

    enum ConfigError: Error {
        case invalidBuildConfiguration
    }
}
```

Khi sử dụng trong app thật, nên kết hợp **danh sách host tin cậy theo từng môi trường** và xử lý lỗi cấu hình trước khi tạo mạng client. Cũng như Android, **`Info.plist` không phải nơi cất bí mật**. `PRODUCT_BUNDLE_IDENTIFIER` khác nhau cho phép cài nhiều bản khi signing/provisioning tương ứng được cấu hình đúng; không tự bảo đảm tất cả schemes đã ký và phát hành được.

### 6.3. Không nhầm scheme với quyền truy cập

Scheme có thể quyết định bản build và các launch arguments dành cho kiểm thử, nhưng **nó không bảo đảm app được phép gọi API production**. Máy chủ cần chính sách xác thực, quyền và môi trường dữ liệu riêng. Để thử cấu hình nhạy cảm, nên dùng tài khoản/data thử nghiệm và giới hạn người được cấp build nội bộ.

## 7. Thiết kế feature flag provider

Màn hình nên hỏi `new_task_editor` có được bật hay không, **không cần biết** flag được lưu trong file, cache hay sản phẩm remote config nào. Điều này giúp thay nhà cung cấp và viết unit test dễ hơn.

### 7.1. Mô hình Kotlin có kiểu và mặc định

```kotlin
data class FeatureFlagSnapshot(
    val newTaskEditor: Boolean = false,
    val photoAttachment: Boolean = false
)

interface FeatureFlagProvider {
    fun current(): FeatureFlagSnapshot
}

enum class EditorRoute {
    LEGACY, NEW
}

fun chooseEditor(flags: FeatureFlagSnapshot): EditorRoute =
    if (flags.newTaskEditor) EditorRoute.NEW else EditorRoute.LEGACY
```

Ví dụ này là lõi Kotlin thuần có thể unit test, không gắn với SDK remote config cụ thể. Khi xây provider thực, nhóm bổ sung cơ chế cập nhật snapshot, đọc cache, kiểm tra thời hạn, phiên bản, nguồn dữ liệu và quan sát thay đổi.

Giao diện có thể lấy **một snapshot tại thời điểm bắt đầu tác vụ**. Nếu `newTaskEditor` tắt trong khi người dùng đang nhập ghi chú dài, không nên xóa form hoặc đổi giao diện giữa chừng. Có thể áp dụng thay đổi ở lần mở màn hình tiếp theo; quy tắc này cần được thống nhất giữa product, UX và QA.

### 7.2. Provider có thể cập nhật từ xa

Hợp đồng mở rộng có thể có dạng sau (minh họa interface, chưa phụ thuộc SDK cụ thể):

```kotlin
interface ObservableFeatureFlags {
    val snapshots: kotlinx.coroutines.flow.StateFlow<FeatureFlagSnapshot>
    suspend fun refresh(): RefreshResult
}

sealed interface RefreshResult {
    data object Updated : RefreshResult
    data class Failed(val reason: String) : RefreshResult
}
```

`StateFlow` phát giá trị đã có ngay cho subscriber mới, phù hợp với việc hiển thị tính năng theo snapshot hiện tại. `refresh` là hàm `suspend`; trong app phải gọi từ coroutine scope có vòng đời phù hợp, xử lý timeout/lỗi mạng, không chặn main thread. Trên dự án dùng phiên bản Kotlin không hỗ trợ `data object`, có thể dùng `object Updated` tương ứng. **Nếu dùng Java caller**, cần một facade callback hoặc API Java-friendly thay vì để Java trực tiếp gọi `suspend` theo chữ ký continuation của Kotlin.

### 7.3. Swift tương đương

```swift
struct FeatureFlags: Equatable {
    var newTaskEditor = false
    var photoAttachment = false
}

protocol FeatureFlagProviding {
    var current: FeatureFlags { get }
}

enum TaskEditorMode {
    case legacy
    case modern
}

func taskEditorMode(flags: FeatureFlags) -> TaskEditorMode {
    flags.newTaskEditor ? .modern : .legacy
}
```

Với SwiftUI, có thể truyền provider vào view model/environment theo kiến trúc của dự án và dùng cơ chế quan sát trạng thái phù hợp. Không để mỗi màn hình tự giữ bản sao flag không có quy tắc đồng bộ. Nếu ứng dụng dùng Flutter/React Native, áp dụng nguyên tắc tương tự qua một service/interface Dart hoặc TypeScript, nhưng **vẫn cần adapter native** cho quyền, thông báo và các chính sách hệ điều hành.

## 8. Nguồn dữ liệu, thứ tự ưu tiên và tình trạng offline

Các nguồn cấu hình có thể tồn tại đồng thời:

1. **Defaults đóng trong ứng dụng:** luôn sẵn sàng ngay cả khi chưa từng kết nối mạng.
2. **Cache cục bộ:** snapshot nhận trước đó, có thông tin về nguồn/thời gian và chính sách hết hạn.
3. **Remote config:** giá trị mới đã được tải, xác thực, kiểm tra kiểu, version và các điều kiện áp dụng.
4. **Override cho QA/dev:** chỉ dùng khi được phép trong bản nội bộ, có dấu hiệu hiển thị rõ và cơ chế reset; không đưa đường override tùy ý vào bản sản xuất.

Không có một thứ tự ưu tiên đúng cho mọi tính năng. Một ví dụ chính sách cho **giao diện soạn mới**:

```text
Khởi động:
  dùng default mới nhất đóng cùng ứng dụng
  -> nếu cache hợp lệ, tương thích phiên bản và chưa hết hạn: dùng cache
  -> tải remote khi có mạng; kiểm tra schema/phiên bản
  -> khi tải thành công: ghi cache atomically, phát snapshot mới
  -> khi lỗi hoặc offline: giữ snapshot hiệu lực hoặc quay về default theo policy

Chú ý:
  default new_task_editor = false
  nếu đang nhập dữ liệu, chỉ áp dụng thay đổi UI vào lần mở biểu mẫu tiếp theo
```

Ví dụ khác, **`photo_attachment`** có thể cần bật chỉ khi app đã hỗ trợ cơ chế chọn ảnh và lưu dữ liệu phù hợp. Nếu app chưa từng tải flag và offline, mặc định `false` là lựa chọn bảo thủ. Khi người dùng đang tải ảnh, không được tự hủy hoặc xóa ảnh chưa lưu chỉ vì cờ chuyển sang `false`; hãy có trạng thái chuyển tiếp rõ ràng, xử lý dữ liệu và khả năng hoàn tác nếu cần.

### Những câu hỏi phải được chốt bằng hợp đồng

| Câu hỏi | Ví dụ chính sách |
|---|---|
| Khi chưa bao giờ kết nối mạng? | Dùng default cục bộ; màn hình cơ bản và lưu ngoại tuyến vẫn hoạt động |
| Cache cũ sau vài ngày? | Dùng cache hoặc reset theo TTL/tính chất flag; ghi rõ policy từng flag |
| Remote thiếu một khóa? | Dùng giá trị fallback đã định nghĩa, không coi thiếu là `true` |
| Remote trả sai kiểu, ví dụ `"yes"` cho Boolean? | Từ chối giá trị sai, giữ snapshot hợp lệ, ghi lỗi kỹ thuật không chứa dữ liệu nhạy cảm |
| Flag yêu cầu phiên bản cao hơn app? | Không bật nếu client thiếu mã hoặc schema cần thiết |
| Flag đổi trong lúc người dùng đang hoàn thành tác vụ? | Chốt snapshot cho tác vụ hoặc áp dụng thay đổi tại ranh giới màn hình |
| Remote config bị chậm? | UI không chờ vô hạn; khởi động với default/cache và làm mới không chặn |
| Người dùng đổi tài khoản? | Xóa/đánh giá lại flag phân theo user; không để cache của người A ảnh hưởng người B |

**Đặc biệt với dữ liệu:** thay schema SQLite/Room/Core Data/SwiftData là thay đổi cần migration. Feature flag có thể quyết định hiển thị UI mới, nhưng không thay thế **migration dữ liệu bền vững**, cũng không bảo đảm bản app cũ hiểu dữ liệu mới. Thiết kế schema có thể đọc/ghi bởi cả đường mã cũ và mới trong giai đoạn rollout, hoặc dùng chiến lược tương thích được kiểm thử.

## 9. Rollout, thử nghiệm và cơ chế tắt nhanh

Một feature flag có thể được dùng để:

- **Release flag:** bật dần chức năng đã được build vào app; đóng sau khi triển khai ổn định.
- **Operational flag / kill switch:** tạm vô hiệu hóa một hành vi có rủi ro khi có sự cố, trong phạm vi app có thể nhận cập nhật.
- **Experiment flag:** chia người dùng vào các biến thể để đo một giả thuyết đã xác định.
- **Permission/entitlement view flag:** chỉ điều khiển hiển thị; **quyền sử dụng thật phải được kiểm soát ở backend**.

### 9.1. Mẫu rollout có kiểm soát

Giả sử `new_task_editor` đã qua kiểm thử cơ bản:

| Giai đoạn ví dụ | Nhóm được bật | Điều kiện để chuyển |
|---|---|---|
| **Nội bộ** | Dev/QA và nhân viên được chọn | Chạy ca UI, offline, lưu dữ liệu, khôi phục màn hình |
| **Staging nghiệm thu** | Tài khoản thử trên staging | Kiểm thử tích hợp, tương thích API, migration và quyền |
| **Pilot sản xuất** | Nhóm người dùng tự nguyện/đủ điều kiện, ví dụ 5% | Theo dõi crash, lỗi lưu, thời gian hoàn tất tác vụ |
| **Mở rộng dần** | Nhóm lớn hơn sau khi kiểm tra số liệu | Không có dấu hiệu tăng lỗi nghiêm trọng; có phương án rollback |
| **Ổn định** | Toàn bộ đối tượng hỗ trợ | Xác nhận đường cũ không còn cần; lên kế hoạch xóa flag |

Các tỷ lệ và giai đoạn là **ví dụ quy trình**, không phải tỷ lệ bắt buộc. Cần xác định trước ai được phép mở rộng/tắt flag, điều kiện dừng, cách lưu lại lịch sử thay đổi và metric nào là dấu hiệu bất thường.

### 9.2. Phân nhóm ổn định

Nếu mỗi lần mở app lại dùng một giá trị ngẫu nhiên mới, người dùng có thể liên tục đổi giữa hai UI. Khi thử nghiệm phân nhóm, thường cần **phân bổ ổn định** theo một định danh được phép sử dụng (ví dụ ID người dùng đã được xử lý phù hợp chính sách riêng tư) và khóa thử nghiệm, hoặc dựa vào dịch vụ flag có cơ chế sticky assignment. Không tự gửi email, số điện thoại hoặc số định danh nhạy cảm làm khóa phân nhóm nếu không cần.

Ví dụ: một người được gán “modern” sẽ tiếp tục thấy màn hình hiện đại trong suốt thời gian thí nghiệm, trừ khi có quyết định thay đổi rõ ràng hoặc flag bị tắt do lỗi nghiêm trọng. Khi đổi tài khoản hoặc reset dữ liệu, cần quy định cách xử lý assignment.

### 9.3. Kill switch và giới hạn thực tế

Kill switch hữu ích để **ngừng tạo thao tác mới** vào phần có lỗi khi client nhận được flag. Tuy nhiên:

- Thiết bị offline hoặc bị hệ điều hành giới hạn nền có thể chưa nhận giá trị mới.
- Chặn nút UI không bảo đảm dừng mọi công việc đã xếp lịch hoặc request đang chạy.
- Nếu lỗi nằm ở backend, phải có biện pháp bảo vệ ở backend; client flag không phải khóa an toàn duy nhất.
- Khi tính năng đã ghi dữ liệu, tắt flag không được tự động xóa hay khiến dữ liệu không thể đọc.
- Với các phiên bản ứng dụng cũ không hỗ trợ flag, cần phương án kiểm soát tương thích độc lập.

**Rollback** là đưa người dùng trở lại **hành vi đã biết an toàn**; không chỉ thay `true` thành `false`. Cần thử toàn bộ hành trình đang sử dụng, dữ liệu tồn tại sau khi tắt, xử lý giao dịch đang diễn ra, và đo tỷ lệ lỗi trước/sau.

## 10. Quyền truy cập, ngoại tuyến, tác vụ nền và bảo mật

### Quyền truy cập không thể được “bật” bằng feature flag

`photo_attachment = true` chỉ cho phép UI đi vào luồng đính kèm; Android/iOS vẫn có quy tắc riêng về bộ chọn ảnh, camera, quyền truy cập media và dữ liệu người dùng. Chọn ảnh qua photo picker phù hợp có thể không cần xin quyền đọc toàn bộ thư viện; nếu dùng camera trực tiếp hoặc API yêu cầu quyền, ứng dụng phải xử lý quyền đúng thời điểm. Flag phải được kiểm tra **cùng điều kiện khả dụng của thiết bị và quyền**, không thay thế chúng.

### Offline-first cần đường chạy ổn định

Người dùng có thể mở ứng dụng khi không có mạng. Không đặt màn hình danh sách hoặc nút “Lưu cục bộ” phía sau một yêu cầu tải remote config thành công. Khi lưu công việc, trước hết ghi thành công xuống kho cục bộ và hiển thị “Đã lưu trên thiết bị”; chỉ báo “Đã đồng bộ” sau khi backend xác nhận. Việc chuyển cờ UI không được thay đổi định dạng lưu dữ liệu âm thầm.

### Tác vụ nền có giới hạn hệ thống

Nếu dùng flag để điều khiển tính năng đồng bộ nền hoặc nhắc việc, cần phân biệt **ý định sản phẩm** với **khả năng thực thi**. Android WorkManager và iOS BackgroundTasks có điều kiện và lịch do hệ thống điều phối; không thể bảo đảm mọi lệnh chạy đúng giờ hoặc lập tức đọc được flag khi app đang ngủ. Dừng tác vụ nền cần cơ chế hủy, trạng thái và xử lý idempotency riêng theo nền tảng.

### Không dùng client flag làm hàng rào bảo mật

Mọi cấu hình đóng trong APK/IPA hoặc cache remote có thể bị đọc/sửa trong các điều kiện nhất định. Không dùng `isAdmin = false`, `paymentEnabled = false` hoặc “ẩn menu” làm bằng chứng rằng người dùng không có quyền gọi API. **Máy chủ phải kiểm tra quyền trên mỗi hành động nhạy cảm**. Với môi trường dev/staging/prod, dùng tài khoản, dữ liệu và các nguồn truy cập tách biệt; không để token staging có quyền production.

### Giới hạn quan sát và quyền riêng tư

Khi ghi log hiệu quả rollout, ưu tiên thông tin vừa đủ: build ID, môi trường, tên flag, phiên bản snapshot, kết quả lỗi/crash và chỉ số hành vi đã được cho phép đo. Tránh log token, ảnh, nội dung ghi chú, định danh thiết bị đầy đủ. Nếu đo A/B test với dữ liệu người dùng, phải tuân thủ quy định riêng tư, thông báo và sự đồng ý theo bối cảnh sản phẩm.

## 11. Kiểm thử theo ma trận: môi trường × build × flag

Kiểm thử tất cả tổ hợp một cách máy móc có thể quá tốn kém. Nên chọn **các đường đi quan trọng**, ranh giới có rủi ro và một số tổ hợp đại diện, nhưng tuyệt đối không bỏ qua production release có các cờ thực sự dùng trong phát hành.

### 11.1. Ma trận trọng tâm

| Mã | Môi trường / build | Trạng thái flag | Hành vi mong đợi |
|---|---|---|---|
| **CFG-01** | `devDebug` | Mặc định local | App hiển thị nhãn dev, kết nối host dev; lưu cục bộ hoạt động |
| **CFG-02** | `stagingDebug` hoặc `stagingRelease` | Cả hai flag tắt | App không gọi backend production; editor cũ và dữ liệu cũ vẫn dùng được |
| **CFG-03** | `prodRelease` | Flag tắt | App trỏ đúng production, không để lộ công cụ test/debug |
| **CFG-04** | `prodRelease` bản đủ điều kiện | `new_task_editor = true` | Editor mới xuất hiện cho nhóm được chọn; lưu dữ liệu chính xác |
| **CFG-05** | Bất kỳ môi trường cần thử | `new_task_editor = false` sau khi từng bật | Mở tác vụ mới bằng editor cũ; dữ liệu đã tạo bằng editor mới vẫn còn |
| **CFG-06** | Máy thật, không mạng từ lần cài đầu | Không có remote/cache | Dùng defaults cục bộ, không chặn lưu công việc |
| **CFG-07** | Máy thật, từng nhận remote hợp lệ | Mất mạng sau đó | Dùng cache/default theo TTL và chính sách đã công bố |
| **CFG-08** | Môi trường thử | Remote thiếu khóa hoặc sai kiểu | Không crash; không bất ngờ bật tính năng; ghi lỗi kỹ thuật |
| **CFG-09** | App phiên bản cũ | Remote yêu cầu tính năng mới | Không cố mở đường mã chưa tồn tại; hành vi cũ dùng được |
| **CFG-10** | Bất kỳ app có ảnh | `photo_attachment = true`, người dùng từ chối quyền khi cần | UI xử lý từ chối/hủy, không truy cập trái phép, lưu công việc không ảnh vẫn hoạt động |
| **CFG-11** | Staging và máy thật | Flag thay đổi khi đang nhập biểu mẫu | Nội dung đang nhập không mất; chuyển giao diện tại điểm an toàn |
| **CFG-12** | Đúng bản chuẩn bị phát hành | Flag bật/tắt theo rollout | Ghi đúng `environment`, `buildType`, `effectiveFlags`, phiên bản và số liệu theo dõi |
| **CFG-13** | Dev/staging nội bộ | Thử cấu hình sai hostname hoặc thiếu khóa | Ứng dụng báo lỗi cấu hình rõ; không tự rơi sang backend production |
| **CFG-14** | Bản đã từng dùng tính năng mới | Kill switch tắt giữa vòng sử dụng | Không tạo tác vụ mới vào luồng lỗi; dữ liệu đã lưu còn và có đường xử lý hợp lệ |

Với kiểm thử E2E, nên dùng cả **Android Emulator/iOS Simulator** cho cấu hình khác nhau và **thiết bị Android/iPhone thật** để kiểm tra quyền, mạng, vòng đời và sự kiện chạy nền. Chỉ đánh dấu `PASS` sau khi thực sự chạy; `BLOCKED` khi thiếu thiết bị hoặc cấu hình, `N/A` khi có giải thích hợp lệ.

### 11.2. Ví dụ unit test cho quyết định từ flag

Ví dụ Kotlin dùng JUnit và đoạn `chooseEditor` ở mục 7:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EditorFlagsTest {
    @Test
    fun defaultsToLegacyEditor() {
        val route = chooseEditor(FeatureFlagSnapshot())
        assertEquals(EditorRoute.LEGACY, route)
    }

    @Test
    fun enablesModernEditorWhenFlagIsTrue() {
        val flags = FeatureFlagSnapshot(newTaskEditor = true)
        assertEquals(EditorRoute.NEW, chooseEditor(flags))
    }
}
```

Đây chỉ là unit test cho **logic chọn nhánh**, không chứng minh khả năng tải remote, cache offline, tính đúng của backend hoặc không mất dữ liệu. Cần bổ sung integration test provider, test tác vụ trên app thật và test nâng cấp dữ liệu nếu có thay đổi schema.

### 11.3. Mẫu biên bản cấu hình

```text
Test case: CFG-07
Build: [versionName/versionCode hoặc iOS build number thực tế]
OS/device: [Android/iOS, model và phiên bản]
Environment: staging
Build type/configuration: [đúng giá trị đang chạy]
Remote fetch lúc có mạng: success, timestamp [điền]
Cache policy: [TTL và fallback đã thiết kế]
Khi mất mạng: [thao tác thực tế]
Expected: dùng cache/default theo policy, lưu công việc cục bộ được
Actual: [kết quả quan sát]
Effective flags: [new_task_editor=?, photo_attachment=?]
Result: PASS / FAIL / BLOCKED
Evidence: [ảnh hoặc log đã bỏ dữ liệu cá nhân]
```

Đừng đưa vào báo cáo token xác thực, nội dung công việc thật hoặc khóa ký. Khi lỗi có vẻ chỉ xảy ra “ở staging”, cần ghi chính xác **scheme/flavor, build configuration, ứng dụng đã cài, endpoint được chọn và snapshot flag** để người khác tái hiện được.

## 12. Quy trình phát hành và trách nhiệm vận hành

Một tính năng có flag vẫn cần quy trình phát hành bình thường:

1. **Thiết kế và đặt tên:** ghi mục đích flag, giá trị mặc định, chủ sở hữu, phạm vi Android/iOS, mức app tối thiểu, điều kiện an toàn và ngày xem lại.
2. **Triển khai cả hai nhánh:** giữ đường cũ hoạt động, test khi ON và OFF; kiểm tra lưu trữ/di trú dữ liệu khi đổi nhánh.
3. **Tạo bản build đúng môi trường:** xác nhận Gradle variant hoặc Xcode scheme, signing, app ID/bundle ID, endpoint và nhãn phân biệt.
4. **Thử staging:** kiểm tra API, quyền truy cập, mất mạng, màn hình, vòng đời và tác vụ nền theo phạm vi tính năng.
5. **Phát hành app có mã tính năng:** mã đã nằm trong gói; remote flag không thể đưa vào mã chưa phát hành.
6. **Rollout:** bật cho nhóm nhỏ đủ điều kiện, theo dõi chỉ số và phản hồi; mở rộng khi qua tiêu chí.
7. **Ứng phó sự cố:** có người trực, điều kiện tắt, cơ chế hạn chế backend và đường phục hồi dữ liệu; ghi lại thời gian và quyết định rollback.
8. **Dọn cờ:** khi rollout ổn định và hỗ trợ các bản app cũ đã được xử lý, xóa mã nhánh cũ, cấu hình, test không còn giá trị và dashboard liên quan.

### Khi nào xóa feature flag?

Flag tạm thời tồn tại quá lâu sẽ tạo nhánh logic ở nhiều nơi, khiến mỗi thay đổi phải kiểm tra thêm tổ hợp ON/OFF. Chỉ xóa khi chắc chắn không còn bản app hoặc quy trình rollback cần đường cũ. Nếu chức năng cần được bật/tắt lâu dài vì lý do vận hành (ví dụ tạm ngừng một tích hợp ngoài), hãy ghi rõ đây là **cờ vận hành dài hạn**, có chủ sở hữu và quy trình kiểm tra định kỳ.

| Loại flag | Khi có thể dọn | Điều cần xác minh trước |
|---|---|---|
| Release flag | Tính năng đã mở ổn định và không cần nhánh cũ | Tỷ lệ phiên bản app cũ, kế hoạch rollback, migration |
| Experiment flag | Thử nghiệm đã kết thúc, lựa chọn được chốt | Dữ liệu đo, cohort, quy tắc quyết định |
| Operational kill switch | Có thể giữ nếu thật sự cần | Quyền ai được tắt/bật, offline behavior, test định kỳ |
| Cờ quyền truy cập giao diện | Có thể tồn tại theo sản phẩm | Backend vẫn là nguồn xác thực/phân quyền |

## 13. Bài thực hành: thiết kế và kiểm chứng cấu hình

### Đề bài

Giả sử nhóm có một app Nhật ký công việc hỗ trợ Android trước và dự kiến iOS sau. Hai tính năng `new_task_editor` và `photo_attachment` đã được lập trình trong app nhưng **mặc định đều tắt**. Có ba môi trường với hostname như mục 1; dữ liệu công việc phải luôn lưu được cục bộ. Nhóm muốn đưa editor mới cho một nhóm nhỏ người dùng production, có khả năng tắt khi phát hiện lỗi.

Hãy thực hiện một phương án hoàn chỉnh:

1. Vẽ bảng cấu hình `dev/staging/prod`, chọn định danh gói, tên hiển thị bản thử và API host; chỉ rõ thông số nào cố định lúc build và thông số nào thay đổi lúc chạy.
2. Trên Android, mô tả hoặc tạo product flavors tương ứng và lệnh build **một variant dev** và **một variant staging**. Nếu có Xcode, thiết lập `.xcconfig` và scheme tương ứng cho iOS; nếu không có Mac/iPhone, mô tả thiết kế iOS và ghi rõ chưa thực thi.
3. Tạo `FeatureFlagSnapshot` cùng interface provider. Đặt `new_task_editor = false` và `photo_attachment = false` khi chưa từng nhận remote.
4. Viết chính sách cache/TTL, kiểm tra kiểu, giới hạn phiên bản và lúc nào áp dụng thay đổi nếu người dùng đang nhập dữ liệu.
5. Mô tả kế hoạch rollout editor: nhóm nội bộ → staging → nhóm production nhỏ → mở rộng, có điều kiện dừng cụ thể và cách rollback.
6. Thực hiện tối thiểu các ca `CFG-01`, `CFG-04`, `CFG-05`, `CFG-06`, `CFG-08`, `CFG-11`, `CFG-13`, nếu có đủ môi trường. Nếu không thể thử production, dùng kịch bản/simulation hợp lệ và đánh dấu **chưa kiểm chứng production**.
7. Viết một bản ghi thay đổi flag kèm `owner`, `createdAt`, `purpose`, `default`, `minimumAppVersion`, `rolloutRule`, `rollbackRule` và `reviewBy`. Không cần chọn nhà cung cấp remote config cụ thể.

### Bảng đầu ra gợi ý

| Thành phần | Quyết định của nhóm | Bằng chứng cần có |
|---|---|---|
| Môi trường và endpoint | ? | Build config/flavor/scheme + host xác minh |
| Bản debug/release | ? | Tên variant/configuration, dấu hiệu bản thử |
| Default flags | ? | Unit test khi không có remote |
| Cache offline | ? | Test khởi động mất mạng và sau khi có cache |
| Quyền ảnh | ? | Test chọn/hủy/từ chối khi phù hợp |
| Rollout nhóm nhỏ | ? | Quy tắc phân nhóm, version gate và metric |
| Rollback | ? | Chuyển ON → OFF không mất dữ liệu |
| Security | ? | Kiểm tra backend xác thực/phân quyền, không có bí mật trong gói |
| Xác minh thiết bị | ? | Android ảo/thật và iOS khi thuộc phạm vi hỗ trợ |

### Tự đánh giá trước khi nộp

- [ ] Môi trường, build type và feature flags được mô tả bằng các trường riêng.
- [ ] Dev/staging có app ID/bundle ID và nguồn dữ liệu thử nghiệm phù hợp; prod được bảo vệ bằng phân quyền backend.
- [ ] Không chứa private key, token, secret hoặc mật khẩu sản xuất trong resource/`BuildConfig`/`Info.plist`.
- [ ] Có default rõ khi chưa tải remote, khi sai kiểu, khi mất mạng và khi cache hết hạn.
- [ ] Tắt cờ không làm mất công việc đã lưu hoặc phá màn hình đang nhập liệu.
- [ ] Flag không thay thế permission hệ điều hành và authorization máy chủ.
- [ ] Có quy tắc rollout, tiêu chí dừng, người sở hữu, thời gian xem lại và kế hoạch xóa cờ.
- [ ] Kết quả kiểm thử ghi rõ thiết bị, phiên bản app, môi trường, build và snapshot hiệu lực.

### Câu hỏi tự đối chiếu

1. Vì sao `stagingRelease` không đồng nghĩa với `prodRelease` dù cả hai dùng build type `release`?
2. Vì sao cấu hình API host trong APK/IPA không nên chứa khóa bí mật, và tại sao ẩn nút “Admin” bằng flag không bảo vệ được API?
3. Người dùng đang nhập biểu mẫu khi `new_task_editor` chuyển từ ON sang OFF. Ứng dụng nên làm gì để không mất dữ liệu?
4. Nếu điện thoại offline ba ngày, kill switch từ server có chắc được áp dụng ngay không? Cơ chế bổ sung nào cần thiết khi lỗi nằm ở backend?
5. Nếu bản app cũ không có màn hình đính kèm ảnh, việc bật `photo_attachment` trên server có thể tạo mã mới trong app không? Cần giới hạn phiên bản ra sao?
6. Khi nào có thể xóa cờ `new_task_editor` và nhánh editor cũ mà vẫn giữ khả năng rollback hợp lý?

**Kết luận áp dụng:** cấu hình theo môi trường giúp bản ứng dụng **được build, kết nối và kiểm thử đúng nơi**; feature flags giúp nhóm **điều phối việc sử dụng mã đã phát hành**. Trên Android/iOS, hai cơ chế chỉ đáng tin cậy khi có giá trị mặc định an toàn, quản lý quyền và dữ liệu đúng, đường offline rõ ràng, kiểm thử cả hai trạng thái, cùng quy trình rollout/rollback và dọn cờ có trách nhiệm.
