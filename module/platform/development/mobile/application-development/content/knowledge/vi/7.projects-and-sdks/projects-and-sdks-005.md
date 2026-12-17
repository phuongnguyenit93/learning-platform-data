# Quản lý build type, flavor, configuration và môi trường chạy

Một ứng dụng di động có thể cần cài đồng thời **bản dành cho lập trình viên**, **bản thử nghiệm trước phát hành** và **bản chính thức**. Chúng có thể dùng chung phần lớn mã nguồn nhưng kết nối tới hệ thống máy chủ, kho dữ liệu, khóa định danh, cơ chế logging và quyền phân phối khác nhau. Nếu nhóm không quản lý các khác biệt này từ đầu, một bản test có thể vô tình ghi dữ liệu vào production, một bản phát hành có thể bật cờ debug hoặc ứng dụng staging có thể cài đè ứng dụng thật trên thiết bị.

Trong Android, việc tạo các biến thể thường dựa trên **build type**, **product flavor** và cơ chế cấu hình của Gradle/Android Gradle Plugin (AGP). Trong iOS, Xcode dùng **target**, **build configuration**, **scheme**, **build settings** và tệp `.xcconfig` để đạt mục tiêu tương tự. Ở cả hai nền tảng, vẫn phải phân biệt những gì được quyết định **lúc build** với trạng thái được quyết định **khi ứng dụng đang chạy**.

Bài thuộc chương **Dự án và SDK**, trong phạm vi thiết kế, kiểm thử và phát hành ứng dụng Android/iOS: làm việc với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền, đồng thời hiểu cách duy trì cấu hình tương ứng khi dùng giải pháp đa nền tảng.

## 1. Mục tiêu và thuật ngữ

Sau bài này, người học có thể:

1. Phân biệt build type, product flavor, build variant, build configuration, scheme, target và runtime environment.
2. Thiết kế ma trận dev/staging/production có danh tính ứng dụng, endpoint, cấu hình quyền, ký và kênh phân phối rõ ràng.
3. Thiết lập cấu hình minh họa bằng Gradle Kotlin DSL trên Android và `.xcconfig`/scheme trên Xcode.
4. Đọc và xác minh đúng môi trường trong runtime mà không nhúng bí mật vào package cài đặt.
5. Đưa kiểm tra tự động vào CI để giảm nguy cơ phát hành sai endpoint hoặc lẫn dữ liệu giữa các môi trường.

| Thuật ngữ | Câu hỏi nó trả lời | Android | iOS |
| --- | --- | --- | --- |
| **Build type** | “Mã được build theo chính sách debug/release nào?” | `debug`, `release`, hoặc build type tùy chỉnh | Không có thuật ngữ tương đương một-một; dùng build configuration và các build setting |
| **Flavor** | “Đây là biến thể sản phẩm/phân phối nào?” | `productFlavors` như `dev`, `staging`, `prod` | Thường thể hiện bằng target/configuration/scheme; không có cơ chế flavor mặc định giống AGP |
| **Build variant** | “Tổ hợp cấu hình Android cụ thể là gì?” | Kết hợp flavor(s) và build type, ví dụ `stagingDebug` | Một scheme chọn configuration/target cho từng action; không đồng nhất trực tiếp với Android variant |
| **Build configuration** | “Tập build settings cụ thể là gì?” | Các thiết lập Gradle theo variant/source set | Xcode `Debug`, `Release` hoặc `Debug-Dev`, `Release-Prod` |
| **Runtime environment** | “Ứng dụng đang tương tác với dịch vụ và dữ liệu nào?” | Endpoint, tài khoản, trạng thái kết nối, quyền hiện tại | Tương tự; phần build-time có thể được đọc từ Info.plist nhưng môi trường thực tế vẫn có thể thay đổi |
| **SDK/toolchain** | “Dùng compiler, Android/iOS SDK và công cụ ký nào?” | Gradle wrapper, AGP, JDK, compile/target/min SDK | Xcode, SDK, Swift compiler, deployment target, provisioning |
| **Signing/distribution** | “Ai ký, cài và phát hành bản này?” | Keystore, application ID, Play/internal distribution | Certificate, provisioning profile, bundle ID, TestFlight/App Store |

**Nguyên tắc chính:** `debug` và `production` nói về **hai trục khác nhau**. Bản `prodDebug` có thể là debug build nhưng vẫn trỏ vào production nếu cấu hình cho phép. Ngược lại, `stagingRelease` có thể không cho phép debugger nhưng vẫn chỉ kết nối staging.

## 2. Bốn trục quyết định độc lập

### 2.1. Build type: đặc tính của binary được biên dịch

Build type chủ yếu quyết định chính sách kỹ thuật của bản build:

- Cho phép attach debugger và đặt breakpoint hay không.
- Có tối ưu, rút gọn hoặc làm rối mã tùy cấu hình không.
- Có sử dụng các nguồn mã/tài nguyên riêng cho debug/release không.
- Có được ký bằng cấu hình và chính sách phù hợp để phân phối không.
- Có bật công cụ chẩn đoán phục vụ phát triển hay không.

Trên Android, AGP tạo sẵn `debug` và `release`, nhưng đặc tính cụ thể của một build còn tùy phần cấu hình của dự án. Không được khẳng định cứ `release` là đã được ký phát hành hoặc đã bật tối ưu nếu chưa kiểm tra.

### 2.2. Flavor: biến thể sản phẩm/nhóm môi trường

Một **product flavor** Android là bộ cấu hình theo chiều sản phẩm hoặc mục đích phân phối. Ví dụ `dev`, `staging`, `prod` có thể quy định:

- `applicationIdSuffix` và tên ứng dụng để cài song song.
- Endpoint và ID công khai của dịch vụ cần kết nối.
- Tài nguyên khác nhau như app label, icon có nhãn DEV/UAT.
- Source set dành cho thư viện tích hợp giả lập/khác nhau theo môi trường.

Flavor cũng có thể đại diện loại khách hàng `free`/`paid` hoặc vùng thị trường. Trong AGP, nhiều `flavorDimensions` sẽ nhân tổ hợp variant; nên chỉ thêm chiều khi sản phẩm thật sự có nhu cầu.

### 2.3. Configuration: tập tham số mà build system diễn giải

Trong Xcode, **build configuration** là tập build settings theo tên như `Debug` hoặc `Release`. Mỗi target và project có thể có các giá trị được kế thừa/ghi đè; `.xcconfig` là phương tiện quản lý các giá trị này bằng tệp văn bản dễ review.

Trong Android, từ “configuration” còn có nhiều nghĩa khác: dependency configuration (`implementation`, `testImplementation`), cài đặt Gradle/AGP, biến build-time và file config riêng. Vì vậy khi nói “đổi configuration”, phải ghi rõ **cấu hình nào**.

### 2.4. Môi trường chạy: kết quả thực tế ở thời điểm thực thi

“Ứng dụng đang dùng staging” cần được xác định bằng **backend và dữ liệu mà nó thật sự giao tiếp**, cùng auth issuer, push notification, storage bucket và các dịch vụ có liên quan. Một hằng số `ENV_NAME=staging` không chứng minh toàn bộ kết nối đang vào staging nếu còn SDK khác bị hardcode production.

Môi trường còn có các điều kiện runtime thay đổi ngoài build: phiên đăng nhập, quyền camera/vị trí hiện thời, trạng thái mạng, trạng thái app foreground/background, thiết bị/OS và feature flag được cấp từ server. Không phải mọi runtime condition đều cần tạo một build variant mới.

## 3. Thiết kế ma trận dev, staging và production

Giả sử ứng dụng khảo sát hiện trường `FieldNotes` hỗ trợ Android/iOS, nhập phiếu offline, chụp ảnh và đồng bộ sau khi có mạng.

| Thuộc tính | **Development (dev)** | **Staging/UAT** | **Production (prod)** |
| --- | --- | --- | --- |
| Mục đích | Lập trình, debug, kiểm thử tích hợp nhanh | Kiểm thử gần bản phát hành, UAT, xác minh quy trình trước khi lên store | Dữ liệu và người dùng thật |
| Backend | `dev-api.example.invalid` | `staging-api.example.invalid` | `api.example.invalid` |
| Dữ liệu | Tạo/xóa phục vụ test | Dữ liệu tổng hợp hoặc test được quản lý | Dữ liệu nghiệp vụ thật |
| Danh tính cài đặt | `com.example.fieldnotes.dev` | `com.example.fieldnotes.staging` | `com.example.fieldnotes` |
| Tên/icon | FieldNotes DEV, icon gắn dấu DEV | FieldNotes UAT, icon gắn dấu UAT | FieldNotes |
| Ký và phân phối | Debug/internal | Ký và phân phối nội bộ/TestFlight phù hợp | Khóa ký/certificate phát hành, store |
| Debug logging | Có giới hạn, không log bí mật | Chỉ các log được phép trong kiểm thử | Cấu hình mức log tối thiểu, phù hợp quyền riêng tư |
| Tích hợp push/auth | Project/tenant dev | Project/tenant staging | Project/tenant prod riêng |
| Ràng buộc dữ liệu | Không dùng tài khoản production | Không dùng production token hoặc dữ liệu thật khi chưa có phê duyệt | Chặn endpoint test, test keys và tính năng nguy hiểm |

Các host `example.invalid` trong bài là **placeholder cố ý không dùng cho kết nối thực tế**. Phải thay bằng host được dự án phê duyệt, xác thực TLS và tài nguyên backend tương ứng.

Một sản phẩm không nhất thiết có đúng ba môi trường. Có thể thêm preview, QA hoặc region, nhưng mỗi môi trường mới tạo chi phí CI, provisioning, tài nguyên cloud, tài khoản thử, quyền truy cập và giám sát. Cần có lý do rõ ràng trước khi mở rộng.

### 3.1. Ma trận ứng dụng thực sự có thể build

Nếu Android có **3 flavor** × **2 build type**, có **6 build variant**:

| Flavor | Debug build | Release build |
| --- | --- | --- |
| `dev` | `devDebug`: lập trình | `devRelease`: tùy nhu cầu thử nghiệm |
| `staging` | `stagingDebug`: gỡ lỗi UAT | `stagingRelease`: kiểm tra gần bản phát hành |
| `prod` | `prodDebug`: **nguy cơ truy cập prod từ bản có debugger** | `prodRelease`: ứng viên phát hành chính thức |

**Tồn tại variant không đồng nghĩa được phép phân phối variant đó.** CI nên có allowlist, ví dụ kiểm thử thường xuyên `devDebug`, `stagingDebug`, `stagingRelease`; chỉ pipeline phát hành được duyệt mới ký/đẩy `prodRelease`. `prodDebug` cần bị chặn khỏi luồng kiểm thử thông thường hoặc có biện pháp kỹ thuật ngăn truy cập dữ liệu thật. Có thể dùng quy tắc loại variant khi kiến trúc hỗ trợ, thay vì trông cậy vào người build nhớ tên.

Số tổ hợp tăng nhanh: 3 môi trường × 2 build type × 2 phân khúc sản phẩm = **12 variant** khi thêm một flavor dimension có 2 flavor. Không tạo “mỗi khách hàng một flavor” nếu cấu hình remote/tenant runtime đáp ứng yêu cầu tốt hơn.

## 4. Android: build type, product flavor và Gradle Kotlin DSL

Các phần cấu hình sau là **minh họa có thể điều chỉnh để đưa vào tệp `app/build.gradle.kts` hiện có**. Giả định dự án đã khai báo plugin Android application, `namespace`, `defaultConfig` và các phiên bản SDK theo chính sách của dự án. Ví dụ không chứa khóa ký hoặc token.

~~~kotlin
android {
    // BuildConfig được tạo khi bật tính năng tương ứng.
    buildFeatures {
        buildConfig = true
    }

    flavorDimensions += "environment"

    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
            buildConfigField(
                "String", "ENV_NAME", "\"dev\""
            )
            buildConfigField(
                "String", "API_BASE_URL",
                "\"https://dev-api.example.invalid/\""
            )
        }

        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-uat"
            buildConfigField(
                "String", "ENV_NAME", "\"staging\""
            )
            buildConfigField(
                "String", "API_BASE_URL",
                "\"https://staging-api.example.invalid/\""
            )
        }

        create("prod") {
            dimension = "environment"
            buildConfigField(
                "String", "ENV_NAME", "\"prod\""
            )
            buildConfigField(
                "String", "API_BASE_URL",
                "\"https://api.example.invalid/\""
            )
        }
    }

    buildTypes {
        getByName("debug") {
            // Giúp phân biệt debug với release khi cài cạnh nhau.
            applicationIdSuffix = ".debug"
            isDebuggable = true
        }

        getByName("release") {
            isDebuggable = false
            // Signing, shrink/obfuscation và các quy định phát
            // hành khác phải được cấu hình phù hợp dự án.
        }
    }
}
~~~

Điểm cần hiểu:

- `applicationId` là **danh tính cài đặt/phân phối** của ứng dụng Android; hậu tố được cộng theo flavor và build type nếu khai báo. `namespace` là không gian tên mã/R/BuildConfig, **không tự động là ID cài đặt**. Với app đã phát hành, đổi application ID chính thức có thể làm cửa hàng xem đó là ứng dụng khác.
- `productFlavors` cung cấp khác biệt theo môi trường; `buildTypes` cung cấp khác biệt debug/release. Tổ hợp tạo ra variant như `devDebug`.
- `BuildConfig.ENV_NAME` và `BuildConfig.API_BASE_URL` là **giá trị nhúng vào ứng dụng khi build**, có thể bị trích từ binary. **Không đưa password, token hay private key vào đó.**
- Chuỗi trong `buildConfigField("String", ...)` phải có dấu ngoặc kép của string literal Java/Kotlin sau khi Gradle tạo mã; vì vậy ví dụ sử dụng `"\"dev\""`.
- Trong ứng dụng dùng nhiều module, giá trị `BuildConfig` được tạo ở module đã bật tính năng; không giả định mọi Android library module đều tự phát sinh cùng một `BuildConfig`.

Ở nơi khởi tạo dependency của ứng dụng:

~~~kotlin
data class AppEnvironment(
    val name: String,
    val apiBaseUrl: String
)

fun loadEnvironment(): AppEnvironment {
    val environment = AppEnvironment(
        name = BuildConfig.ENV_NAME,
        apiBaseUrl = BuildConfig.API_BASE_URL
    )

    require(environment.apiBaseUrl.startsWith("https://")) {
        "API endpoint must use HTTPS"
    }

    return environment
}
~~~

Ví dụ chỉ minh họa cách đọc giá trị. Trong ứng dụng thực tế, cần kiểm tra URL hợp lệ, host nằm trong allowlist, không tùy ý nhận redirect sang môi trường khác và bảo đảm các SDK khác (auth, push, analytics, storage) dùng **cùng bản định nghĩa môi trường**.

### 4.1. Source set và tài nguyên theo variant

Android cho phép giữ tài nguyên/mã nguồn riêng theo flavor và build type:

~~~text
app/src/
  main/
    java/...
    res/...
    AndroidManifest.xml
  dev/
    res/values/strings.xml          # Tên app DEV
  staging/
    res/values/strings.xml          # Tên app UAT
  prod/
    res/values/strings.xml          # Tên app chính thức
  debug/
    ...                             # Tiện ích chỉ dùng trong debug
  release/
    ...                             # Cấu hình chỉ dùng trong release
  stagingDebug/
    ...                             # Tùy chỉnh riêng variant
~~~

**Source set có thứ tự ưu tiên khi merge**. Cấu hình mức variant cụ thể thường có ưu tiên cao hơn source set theo flavor/build type, và chúng có ưu tiên hơn `main`. Khi có nhiều flavor dimension, thứ tự ưu tiên phụ thuộc cấu hình dimension; cần xem tài liệu AGP và kết quả merge cụ thể. Không dự đoán bằng cảm tính nếu hai manifest/resource cùng khai báo một thuộc tính.

Trường hợp sử dụng thực tế:

- Thay tên và icon bằng nhãn DEV/UAT để tránh nhập nhầm dữ liệu.
- Thêm công cụ mock/debug menu ở `src/debug`, không để code test-only xuất hiện trong `prodRelease`.
- Tách cấu hình dịch vụ theo `applicationId`, ví dụ file/cấu hình provider push phù hợp từng package và variant.
- Kiểm tra **Merged Manifest** cho quyền, intent filter, exported components, network security và các metadata SDK gốc.

**Cẩn trọng với network security:** không dùng `usesCleartextTraffic=true` hoặc trust-all certificate chung cho mọi variant để tiện gọi máy dev. Nếu thực sự cần kết nối HTTP trong thử nghiệm có kiểm soát, giới hạn rõ ở debug/dev bằng cấu hình mạng riêng; production phải dùng TLS, xác thực chứng thư phù hợp.

### 4.2. Chọn và build đúng variant

Trong Android Studio, dùng **Build Variants** để chọn variant cho module app; kiểm tra tên variant đang chọn trước khi chạy lên thiết bị.

Ví dụ Gradle Wrapper chạy từ thư mục project Android:

~~~bash
./gradlew :app:assembleDevDebug
./gradlew :app:assembleStagingRelease
./gradlew :app:bundleProdRelease
~~~

Trong Windows PowerShell, lệnh tương ứng dùng `.\gradlew.bat` thay cho `./gradlew`. Việc tồn tại task cụ thể phụ thuộc cấu hình module và phiên bản plugin. `assemble...` tạo APK, `bundle...` tạo Android App Bundle trong dự án application thông thường; **build thành công không có nghĩa đã ký, kiểm thử hoặc phát hành thành công**.

Với mã kiểm thử variant, Gradle thường cung cấp task theo variant như `testDevDebugUnitTest` và `connectedDevDebugAndroidTest` khi project đã cấu hình test. CI phải xác nhận task và thiết bị test thích hợp, thay vì xem tên ví dụ là lệnh tồn tại trong mọi repository.

### 4.3. Khi nào không dùng flavor?

Nếu yêu cầu chỉ là hiển thị một biểu ngữ hoặc bật/tắt chức năng nhỏ theo tài khoản, dùng feature flag/runtime configuration thường hợp lý hơn là tạo hàng loạt binary. Flavor phù hợp khi cần **khác danh tính cài đặt**, source set, SDK provisioning hoặc thiết lập build-time tách biệt.

Không cho phép người dùng production tự nhập host tùy ý rồi coi đó là “chọn môi trường linh hoạt”: có thể dẫn đến gửi token/nghiệp vụ tới máy chủ không đáng tin. Nếu cần chuyển server phục vụ hỗ trợ, phải có quyền, allowlist và chính sách bảo mật rõ.

## 5. iOS: Xcode target, scheme, build configuration và .xcconfig

Xcode không có đối tượng “product flavor” tích hợp giống AGP. Một cách triển khai phổ biến dùng **một target iOS** và các **build configuration** tách môi trường; các **scheme** quyết định configuration cho từng action. Trường hợp cần app extension/entitlement/bundle resources khác nhau nhiều, có thể chọn nhiều target, nhưng nên đánh giá chi phí duy trì.

| Thành phần Xcode | Vai trò | Ví dụ |
| --- | --- | --- |
| **Target** | Mô tả sản phẩm cần build (app, extension, framework) | `FieldNotesApp` |
| **Build configuration** | Bộ build settings cho target/project | `Debug-Dev`, `Debug-Staging`, `Release-Staging`, `Release-Prod` |
| **Scheme** | Quy định target và configuration cho Run, Test, Profile, Analyze, Archive | `FieldNotes-Dev`, `FieldNotes-UAT`, `FieldNotes-Prod` |
| **.xcconfig** | File văn bản chứa build settings, được gắn cho configuration | `Common.xcconfig`, `Debug-Dev.xcconfig`, `Release-Prod.xcconfig` |
| **Bundle identifier** | Danh tính cài đặt/ký/phân phối iOS | `com.example.fieldnotes.staging` |
| **Info.plist / generated Info.plist** | Thông tin cấu hình được đưa vào app bundle | `AppEnvironment`, `APIHost`, display name |

**Scheme không tự tạo môi trường hoặc bundle ID.** Nó chọn action/configuration đang dùng. Nếu đổi scheme mà action `Archive` vẫn trỏ vào configuration sai, có thể xuất bản staging như production. Vì vậy phải kiểm tra **Run, Test và Archive** của từng scheme.

### 5.1. Một cách đặt tên dễ review

Ví dụ một target `FieldNotesApp` với các configuration:

| Configuration | Scheme/action thông thường | Bundle ID | Backend |
| --- | --- | --- | --- |
| `Debug-Dev` | `FieldNotes-Dev` / Run, Test | `com.example.fieldnotes.dev` | Dev |
| `Debug-Staging` | `FieldNotes-UAT` / Run, Test | `com.example.fieldnotes.staging` | Staging |
| `Release-Staging` | `FieldNotes-UAT` / Archive thử nghiệm | `com.example.fieldnotes.staging` | Staging |
| `Release-Prod` | `FieldNotes-Prod` / Archive | `com.example.fieldnotes` | Production |

Xcode cho phép cấu hình thêm các action khác; không có yêu cầu tất cả phải dùng cùng một configuration. Một scheme production có thể dùng Run với configuration dành riêng kiểm thử hoặc chỉ được dùng trong pipeline Archive; phải ghi rõ chính sách đội ngũ.

### 5.2. Ví dụ các tệp .xcconfig

Tạo build configurations trong phần **Project → Info → Configurations** rồi gắn file `.xcconfig` phù hợp cho từng configuration/target. Ví dụ:

`Common.xcconfig`:

~~~text
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited)
IPHONEOS_DEPLOYMENT_TARGET = 16.0
~~~

Giá trị deployment target `16.0` **chỉ minh họa**: dự án phải chọn phiên bản iOS tối thiểu theo yêu cầu sản phẩm/SDK và công cụ phát hành đang hỗ trợ.

`Debug-Dev.xcconfig`:

~~~text
#include "Common.xcconfig"
APP_ENV = dev
API_HOST = dev-api.example.invalid
APP_DISPLAY_NAME = FieldNotes DEV
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.dev
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG
~~~

`Debug-Staging.xcconfig`:

~~~text
#include "Common.xcconfig"
APP_ENV = staging
API_HOST = staging-api.example.invalid
APP_DISPLAY_NAME = FieldNotes UAT
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.staging
SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited) DEBUG
~~~

`Release-Staging.xcconfig`:

~~~text
#include "Common.xcconfig"
APP_ENV = staging
API_HOST = staging-api.example.invalid
APP_DISPLAY_NAME = FieldNotes UAT
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes.staging
~~~

`Release-Prod.xcconfig`:

~~~text
#include "Common.xcconfig"
APP_ENV = prod
API_HOST = api.example.invalid
APP_DISPLAY_NAME = FieldNotes
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldnotes
~~~

Các giá trị ví dụ **không chứa bí mật**. File `.xcconfig` là cấu hình build, và những giá trị được nhúng vào binary vẫn có thể xem được. Tệp dùng cú pháp build setting, không phải script shell; `$(inherited)` ở đây là tham chiếu build setting của Xcode, không phải biến môi trường runtime.

Để truyền giá trị vào ứng dụng, thêm các khóa tương ứng trong target Info.plist (hoặc cấu hình generation Info.plist phù hợp với phiên bản Xcode):

~~~xml
<key>AppEnvironment</key>
<string>$(APP_ENV)</string>
<key>APIHost</key>
<string>$(API_HOST)</string>
<key>CFBundleDisplayName</key>
<string>$(APP_DISPLAY_NAME)</string>
~~~

Đây là **đoạn khóa/giá trị bên trong một plist hiện có**, không phải tệp plist XML hoàn chỉnh. Nếu Xcode tự sinh Info.plist, dùng phương thức bổ sung custom Info.plist keys của target và kiểm tra giá trị sau build. Không ghi cùng một key theo hai cơ chế mâu thuẫn.

**Tại sao tách `API_HOST` thay vì đặt URL nguyên?** Trong cú pháp `.xcconfig`, ký tự `//` của `https://` có thể gây nhầm với comment khi cấu hình trực tiếp; lưu host và để Swift tạo URL HTTPS tránh bẫy parsing này và giúp áp chính sách bắt buộc TLS.

### 5.3. Đọc config từ Info.plist trong Swift

~~~swift
import Foundation

enum AppConfigError: Error {
    case invalidEnvironment
    case invalidHost
}

struct AppConfig {
    let environment: String
    let baseURL: URL

    init(bundle: Bundle = .main) throws {
        guard
            let env = bundle.object(
                forInfoDictionaryKey: "AppEnvironment"
            ) as? String,
            ["dev", "staging", "prod"].contains(env)
        else {
            throw AppConfigError.invalidEnvironment
        }

        guard
            let host = bundle.object(
                forInfoDictionaryKey: "APIHost"
            ) as? String,
            !host.isEmpty
        else {
            throw AppConfigError.invalidHost
        }

        var components = URLComponents()
        components.scheme = "https"
        components.host = host

        guard let url = components.url else {
            throw AppConfigError.invalidHost
        }

        self.environment = env
        self.baseURL = url
    }
}
~~~

Đoạn này minh họa fail-fast khi thiếu config, thay vì im lặng fallback sang production. Trong dự án thật, bổ sung **allowlist host theo môi trường**, xác minh cấu hình của auth/push/storage, không dùng host nhận từ đầu vào không đáng tin và viết unit test cho config.

**Đừng dùng `#if DEBUG` để xác định dev/prod.** Cờ compile `DEBUG` mô tả configuration được build với điều kiện nào; `Release-Staging` có thể là bản release-mode nhưng vẫn là môi trường staging. Swift cần lấy `AppEnvironment` theo build configuration đã chọn.

### 5.4. Scheme environment variables khác cấu hình đóng gói

Xcode cho phép đặt **Environment Variables/Launch Arguments** trong Scheme → Run. Chúng rất hữu ích khi thử một hành vi trong debugger, nhưng không phải nguồn cấu hình tin cậy cho bản Archive và người dùng cài từ App Store. Một biến như `ProcessInfo.processInfo.environment["API_HOST"]` chỉ tồn tại khi launch process có biến đó; scheme Run trên máy lập trình không bảo đảm biến được đặt trong bản TestFlight/production.

Nếu cần giá trị luôn hiện diện trong app cài đặt, dùng build setting → Info.plist, asset config hoặc cơ chế remote config có bảo vệ. Nếu cần bí mật server, **không nhúng vào app** dù qua xcconfig hay scheme.

## 6. Cấu hình được quyết định khi build và khi chạy

| Loại thông tin | Xác định khi nào? | Ví dụ | Có nên cho thay đổi runtime? |
| --- | --- | --- | --- |
| **Application ID / Bundle ID** | Build/sign/install | `com.example.fieldnotes.dev` | Không; đổi cần build/định danh phân phối phù hợp |
| **Compiler optimization/debuggability** | Build | Debugger, shrinking, symbol map | Không như một remote flag |
| **Entitlements/permissions khai báo** | Build/sign/manifest | iOS Associated Domains, push entitlement, Android manifest permission | Phải khai báo đúng trước; không thể thêm entitlement bằng remote config |
| **Backend host cố định theo môi trường** | Có thể chọn lúc build | Host dev/staging/prod | Thường khóa theo binary hoặc allowlist; chỉ mở đổi khi có yêu cầu an toàn |
| **Feature flag** | Server/runtime hoặc build, tùy mục tiêu | Bật một tính năng thử cho nhóm user | Có, nhưng không thay quyền/entitlement và không bảo vệ được bí mật |
| **Phiên xác thực** | Runtime | Access token, user account | Có, hết hạn/đăng xuất/thu hồi cần cập nhật |
| **Quyền hệ điều hành hiện tại** | Runtime, chịu quyết định người dùng/OS | Camera, vị trí, notification permission | Có, app phải kiểm tra lại khi cần |
| **Khả năng offline/nền thực tế** | Runtime, chịu OS/thiết bị | Mạng mất, pin yếu, WorkManager/BGTaskScheduler chưa chạy | Có thể biến động; build variant không bảo đảm job chạy đúng thời điểm |

**Một cờ runtime không biến app debug thành release.** Các ranh giới ký, entitlement, sandbox, quyền truy cập và API native vẫn do OS/cấu hình build quyết định.

### 6.1. Một nguồn sự thật cho môi trường

Không để mỗi SDK tự lựa chọn backend rời rạc, ví dụ repository gọi staging nhưng analytics ghi production. Nên có một cấu trúc **AppEnvironment** được tạo từ build config, áp dụng cho:

- API base URL và xác thực (issuer/audience/tenant phù hợp).
- Cấu hình push/project, analytics và crash reporting theo mục đích.
- Cloud storage, database host, CDN hoặc cấu hình tệp đính kèm.
- Tên/icon và dấu hiệu hiển thị môi trường.
- Các biện pháp hạn chế tính năng thử nghiệm.
- Cấu hình ký và entitlement tương thích với định danh ứng dụng.

Ở tầng app startup, có thể **xác minh tính nhất quán** các giá trị trước khi bắt đầu gọi API và báo lỗi cấu hình an toàn. Không tự sửa mismatch bằng cách fallback sang prod.

### 6.2. Không lấy biến “môi trường” thay cho bảo mật

Biến `ENV_NAME=staging` không phải cơ chế cách ly truy cập. Backend cần kiểm tra token/issuer, role, tenant, policy dữ liệu và quyền ở server. Ngay cả khi app chỉ có nút “Staging”, một client bị chỉnh sửa vẫn có thể thử gọi API khác; hãy thiết kế tài khoản và dữ liệu để production không chấp nhận credential staging.

## 7. Secrets, signing, chứng chỉ và dữ liệu nhạy cảm

**Bất kỳ thứ gì đóng gói trong APK/AAB/IPA đều có thể bị trích xuất ở mức nào đó.** Không sử dụng `BuildConfig`, `.xcconfig`, Info.plist, resource string, file `.env` hoặc Dart/JS define để giữ **server secret**, token đặc quyền, private key hoặc mật khẩu production.

| Thông tin | Có thể xuất hiện trong binary? | Cách xử lý |
| --- | --- | --- |
| Host API công khai, tên môi trường | Thường được, nếu không có dữ liệu nhạy cảm | Vẫn dùng TLS và allowlist, kiểm tra sau build |
| Public client ID hoặc khóa SDK phía client | Có thể theo tài liệu nhà cung cấp | Hạn chế theo bundle ID/package+signing fingerprint, quota, quyền và rotate |
| Private API secret, DB password production, server signing key | **Không** | Giữ phía server/secret manager, không giao cho app |
| Android upload keystore và mật khẩu | **Không** | Quản lý trong secret store/CI, giới hạn quyền truy cập, backup và quy trình rotate |
| iOS certificate private key/provisioning material | Không commit tùy tiện vào source | Quản lý signing bằng tài khoản/CI được cấp quyền; kiểm soát hạn dùng và phục hồi |
| Token người dùng | Không hardcode | Nhận qua luồng auth, lưu bảo vệ phù hợp (Android Keystore kết hợp storage thích hợp; iOS Keychain) |

`google-services.json` và `GoogleService-Info.plist` thường chứa **định danh cấu hình dịch vụ client** và phải khớp package/bundle ID. Không mặc nhiên coi mọi trường trong đó là server secret, nhưng cần phân loại dữ liệu và tuân theo quy định lưu trữ của nhóm; API key phía client nếu có phải bị giới hạn đúng phạm vi sử dụng.

**Ký phát hành cần cổng kiểm soát riêng.** Trên Android, debug keystore thường phù hợp phát triển, còn bản phát hành cần cấu hình ký và chính sách phân phối phù hợp Play App Signing/upload key. Trên iOS, bundle ID, capabilities/entitlements, certificate, provisioning và kênh TestFlight/App Store phải khớp. Một archive “build được” chưa chứng minh có thể cài/phát hành.

### 7.1. Không dùng cùng dữ liệu test và production

Khi dev/staging/prod có backend riêng nhưng cùng một hệ thống auth hoặc storage bucket, dữ liệu vẫn có thể bị lẫn. Phải xác nhận độc lập:

- Cơ sở dữ liệu và tài khoản truy cập.
- Auth issuer/tenant, token audience và quyền.
- Push project/environment và device token hợp lệ cho từng hệ.
- Storage bucket và webhook đích.
- Chính sách giữ/xóa dữ liệu, log và analytics.
- Thao tác có thể gây hại như gửi email/SMS hoặc tạo đơn hàng thật trong staging.

Các hệ thống tích hợp có side effect cần sandbox/test account được nhà cung cấp hỗ trợ, cùng cơ chế chặn thao tác thật ở môi trường thử nghiệm.

## 8. Version, SDK và tái lập bản build

Không nên dùng “môi trường” để thay thế **phiên bản app** hoặc **phiên bản toolchain**.

| Thuộc tính | Android | iOS | Ý nghĩa |
| --- | --- | --- | --- |
| Phiên bản hiển thị | `versionName` | `CFBundleShortVersionString` | Người dùng biết bản phát hành |
| Mã build | `versionCode` | `CFBundleVersion` | Phân biệt các bản build theo quy tắc kênh phân phối |
| SDK tối thiểu | `minSdk` | iOS Deployment Target | OS thấp nhất có thể cài/chạy theo phạm vi hỗ trợ |
| SDK compile | `compileSdk` và Android SDK | SDK trong Xcode toolchain | API dùng khi biên dịch |
| Chính sách hành vi OS mục tiêu | `targetSdk` | iOS có các thay đổi hành vi theo SDK/Xcode và OS; không có trường targetSdk tương đương 1:1 | Không đánh đồng với phiên bản OS đang chạy |
| Toolchain | Gradle wrapper, AGP, Kotlin/JDK | Xcode, Swift, SwiftPM/CocoaPods nếu dùng | Ảnh hưởng kết quả build, warning và binary |
| Binary/symbols | APK/AAB, mapping R8 | IPA/archive, dSYM | Phải khớp đúng bản để chẩn đoán crash |

Đối với Android, nên cố định Gradle Wrapper và phiên bản plugin theo chính sách dự án, version catalog/dependency locking khi cần; không cập nhật toolchain vô thức ngay trước release. Trên iOS, ghi lại phiên bản Xcode/Swift và dependency resolution, giữ bản ghi dependency lock/Package.resolved theo cách quản lý của repo. **Cùng mã nguồn nhưng toolchain khác có thể cho binary/hiệu năng hoặc quy tắc kiểm tra khác.**

Một bản phát hành cần truy nguyên được: source commit, toolchain, variant/configuration, app ID/bundle ID, phiên bản, signing identity phù hợp, cấu hình endpoint và vị trí artifact. Không lưu private signing material trong build metadata công khai.

## 9. CI/CD: build đúng tổ hợp và kiểm chứng trước phát hành

Pipeline không nhất thiết build tất cả 6 Android variant hay tất cả iOS configuration ở mọi commit. Chọn **ma trận kiểm thử đủ đại diện** cho rủi ro:

| Thời điểm | Android | iOS | Cổng kiểm tra |
| --- | --- | --- | --- |
| Pull request | `devDebug` + unit test/lint | Scheme/config dev + unit test | Compile, static analysis, config sanity |
| Tích hợp hằng ngày | `stagingDebug`, smoke/emulator/thiết bị | `Debug-Staging`, simulator/thiết bị | API staging, quyền, local DB, tác vụ nền ở mức phù hợp |
| Candidate UAT | `stagingRelease` đã ký theo kênh thử nghiệm | `Release-Staging`/TestFlight nội bộ nếu phù hợp | Không debuggable; signing, analytics, auth, push đúng staging |
| Phát hành production | `prodRelease` / AAB | `Release-Prod` / Archive | Phê duyệt, endpoint prod, version/build tăng đúng, signing và store validation |
| Sau phát hành | Theo dõi bản được triển khai | Theo dõi build tương ứng | Crash/ANR/hang, cảnh báo, rollback/phát hành bản sửa khi có kế hoạch |

**Không coi staging release là “giống hệt” production release** nếu signing, entitlement hoặc SDK thực tế khác nhau. Phải có bước nghiệm thu production candidate, dùng tài khoản test được kiểm soát và tránh gây tác động dữ liệu thật.

### 9.1. Các kiểm tra cấu hình nên tự động hóa

- **Build identity:** `applicationId`/`CFBundleIdentifier` đúng môi trường và không xung đột khi yêu cầu cài song song.
- **API/auth/push/storage:** endpoint, issuer/project ID phù hợp; không chứa host production trong bản dev/staging nếu chính sách cấm.
- **Build type/mode:** bản phát hành không bật debugger/tool debug menu, debug overlay, logging nhạy cảm hoặc network trust bypass.
- **Signing/entitlement:** hồ sơ ký, push/environment và capabilities khớp bundle ID; upload keystore đúng quyền.
- **Resource/manifest/plist merge:** các giá trị cuối cùng đúng, kể cả overrides của source set/build setting.
- **Số phiên bản:** phân biệt bản chính thức đã đưa lên store với candidate tiếp theo.
- **Kiểm thử:** đơn vị, tích hợp, smoke launch, offline persistence, permission denied, background retry theo thiết bị đã xác định.
- **Bảo vệ secret:** quét secret và kiểm tra binary/config không chứa thông tin đặc quyền; việc scan là lớp phòng vệ bổ sung, không thể chứng minh tuyệt đối mọi bí mật đều vắng mặt.

Ví dụ một **policy matrix** (dữ liệu minh họa, có thể đặt vào cấu hình pipeline):

~~~yaml
allowedArtifacts:
  pullRequest:
    android: [devDebug]
    ios: [Debug-Dev]
  stagingCandidate:
    android: [stagingRelease]
    ios: [Release-Staging]
  productionRelease:
    android: [prodRelease]
    ios: [Release-Prod]

requiredChecks:
  - environment_matches_bundle_identity
  - endpoint_and_service_config_consistent
  - no_debug_capabilities_in_release
  - signing_and_entitlements_valid
  - smoke_test_passed
  - secrets_not_packaged
~~~

Pipeline thật cần ánh xạ các tên này tới task Xcode/Gradle, môi trường chạy và chứng thư. YAML trên là **mẫu minh họa quy tắc**, không phải file cấu hình CI của một nhà cung cấp cụ thể.

### 9.2. Verify build artifact, không chỉ verify file nguồn

Một thay đổi trong `.xcconfig` có thể bị ghi đè bởi target build setting; Gradle có thể merge manifest/resource theo độ ưu tiên; scheme có thể Archive bằng configuration khác dự kiến. Vì vậy phải kiểm tra **giá trị trong binary cuối cùng**.

Gợi ý kiểm tra ở môi trường thử:

- Android: xem BuildConfig và merged manifest/resource của đúng variant; cài APK trên thiết bị và xác nhận app ID, tên/icon, endpoint an toàn.
- iOS: xem **Build Settings được resolve** theo scheme/configuration, Info.plist của app đã build, bundle ID, entitlements và khả năng cài/ký.
- Ghi lại report gồm môi trường, endpoint host đã che phù hợp, app identifier, build number, ký và kết quả smoke test.

Không in nguyên các biến môi trường của CI: chúng có thể chứa secrets. Ghi **tên secret reference và trạng thái kiểm tra**, không ghi giá trị.

## 10. Kịch bản đầy đủ: một ứng dụng offline cho Android và iOS

Sản phẩm `FieldNotes` cho nhân viên tạo phiếu hiện trường `F-204`, chụp ảnh, lưu offline và đồng bộ khi có mạng. Nhóm cần ba bản: dev để lập trình, staging để nghiệm thu và production cho người dùng thật.

### 10.1. Xác định yêu cầu cấu hình

| Nhu cầu | Giải pháp build-time | Điều vẫn phải xử lý runtime |
| --- | --- | --- |
| Cài dev và prod cùng máy | Android application ID suffix; iOS bundle ID riêng | Mỗi bản có sandbox/storage riêng theo chính sách nền tảng |
| Hiển thị cảnh báo khi đang dùng staging | Tên/icon/nhãn UAT theo variant/configuration | UI còn có thể kiểm tra AppEnvironment và hiển thị banner |
| Chụp ảnh, vị trí | Manifest/Info.plist usage descriptions, quyền SDK | Xin quyền, xử lý từ chối/thu hồi, kiểm tra lại khi cần |
| Đồng bộ khi kết nối lại | WorkManager/BackgroundTasks được tích hợp đúng build | OS tự quyết định cơ hội chạy; retry, idempotency, auth còn hiệu lực |
| Ghi bản nháp offline | Chọn persistence implementation và cấu hình database theo app | Ghi commit bền vững, xử lý process death và khôi phục state |
| Push và đăng nhập | Cấu hình project/entitlement theo môi trường | Token, permission, account và tình trạng kết nối thay đổi |
| Phát hành store | Variant release + signing phù hợp | Quy trình review, giám sát và xử lý sự cố |

### 10.2. Kịch bản lỗi do cấu hình sai

Nhóm phát triển build `stagingRelease`, nhưng một SDK tải ảnh vẫn dùng `storageBucket=prod` được hardcode. Màn hình hiển thị UAT; API gọi staging, nhưng ảnh có thể tải vào tài nguyên production.

Cách xác minh:

1. Xem report cấu hình đã resolve cho **từng** tích hợp, không chỉ `API_BASE_URL`.
2. Dùng tài khoản và dữ liệu giả; chặn thử nghiệm nếu phát hiện endpoint prod ngoài allowlist.
3. Tạo phiếu test `F-204`, chụp ảnh, lưu local rồi kích hoạt đồng bộ theo điều kiện OS.
4. Xem ID môi trường/trace ID ở backend và storage thử nghiệm được phép, không đính kèm ảnh chứa dữ liệu riêng tư.
5. Sửa nguồn cấu hình chung để storage SDK được cung cấp từ AppEnvironment, thêm automated check và smoke test.
6. Build lại `stagingRelease`, kiểm tra artifact và chạy lại kịch bản trước khi cho phép UAT.

**Bài học:** tách build variant giúp giảm nhầm lẫn nhưng chỉ an toàn khi các dịch vụ thật sự được cấu hình nhất quán và backend bảo vệ dữ liệu theo môi trường.

### 10.3. Kịch bản lỗi khác: tưởng debug đồng nghĩa dev

Một kỹ sư chọn `prodDebug` vì muốn xem log khi xử lý bug. Binary vẫn chứa host production từ `prod`. Nếu đăng nhập bằng tài khoản thật và chạy chức năng xóa/đồng bộ, hành động có thể ảnh hưởng dữ liệu thật.

Phòng ngừa gồm giới hạn ai được chạy production debug, allowlist artifact CI, bắt buộc role/test account, feature permission theo server và khả năng điều tra lỗi production qua telemetry an toàn. Không sửa bằng cách đổi tên `prodDebug` thành “test” mà bỏ qua backend đang kết nối.

## 11. Quy trình thực hành để chọn cấu hình đúng

### Trước khi chạy bản dev

1. Xác nhận variant/configuration đang chọn là dev.
2. App ID/bundle ID có hậu tố dev nếu yêu cầu cài song song.
3. Host API, auth project, push/storage và các SDK liên quan đều là dev.
4. Debug logging không ghi thông tin cá nhân hoặc token.
5. Dữ liệu test được tách và có cách reset an toàn.
6. Phiên bản Android/iOS SDK và thiết bị thử nằm trong phạm vi yêu cầu.

### Trước khi mời QA/UAT

1. Tạo candidate staging có source commit cố định.
2. Kiểm tra metadata và manifest/plist trong artifact đã build.
3. Xác nhận signing/provisioning cho kênh phân phối nội bộ.
4. Chạy smoke test đăng nhập, từ chối quyền, offline, process restart, background sync, logout.
5. Đảm bảo kết nối không đi vào production trừ khi có tích hợp được phê duyệt riêng.
6. Ghi kết quả, lỗi mở và người phê duyệt candidate.

### Trước khi phát hành production

1. Chốt commit, version/build, toolchain, scheme/variant và artifact.
2. Chạy cổng kiểm tra cấu hình production, không có debug bypass.
3. Xác nhận server/auth/push/storage đồng nhất và theo chính sách bảo mật.
4. Ký bằng vật liệu được quản lý an toàn trong hệ thống phát hành; xác minh bundle ID/entitlement.
5. Kiểm thử bản ứng viên release trên thiết bị thật, bao gồm các quyền SDK native và hành vi offline/nền.
6. Chuẩn bị xử lý sự cố, crash symbol/mapping tương ứng với binary và cơ chế roll-forward/rollback phù hợp.
7. Chỉ phát hành sau khi có phê duyệt của người chịu trách nhiệm phát hành.

## 12. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân cần kiểm tra | Phương pháp xác minh |
| --- | --- | --- |
| Cài staging làm mất app production | Trùng application ID/bundle ID | Kiểm tra ID trong artifact và package đã cài |
| App mang nhãn DEV nhưng gọi server production | SDK thứ hai hardcode host hoặc config override | Liệt kê toàn bộ endpoint đã resolve, kiểm tra network trace an toàn |
| Android BuildConfig không có field | BuildConfig generation chưa bật hoặc đọc nhầm module/variant | Kiểm tra `buildFeatures.buildConfig`, namespace và task variant |
| Cấu hình flavor không có tác dụng | Source set/manifest override hoặc chọn sai variant | Kiểm tra Build Variants, merged manifest/resource và APK |
| Build release vẫn bật menu debug | Feature bị khóa theo flavor thay vì build type hoặc conditional sai | Kiểm tra artifact release và UI trên thiết bị |
| iOS đổi scheme nhưng archive sai môi trường | Archive action dùng configuration khác Run | Mở Edit Scheme, xem Archive; kiểm tra Info.plist bản archive |
| iOS target đọc giá trị xcconfig cũ | Target override build setting hoặc base config chưa gắn đúng | Xem resolved Build Settings và giá trị Info.plist sau build |
| Push hoặc login chỉ lỗi ở staging | Cấu hình app ID, tenant, capability, APNs/project không khớp | Kiểm tra định danh, signing, entitlements và callback/log đã ẩn dữ liệu |
| Staging release chạy được simulator, không cài máy thật | Signing/provisioning hoặc capabilities sai | Kiểm tra certificate, profile, thiết bị/kênh phân phối |
| API dùng HTTP chạy ở dev nhưng thất bại trong bản khác | Network security/ATS và TLS policy khác | Kiểm tra security config của variant/configuration và host |
| Background sync chậm trên thiết bị thật | Constraint/OS scheduling, entitlement hoặc runtime policy | Kiểm tra job state và thiết bị thay vì chỉ xem build flag |
| Crash stack release khó đọc | Không lưu mapping/dSYM khớp build | Tra đúng artifact, build ID, symbols và mapping |
| Phiên bản khác nhau giữa hai nền tảng | Quy trình versioning chưa đồng bộ | Xem manifest/plist và metadata store của từng bản |

Đừng dùng cách xóa cache, reset toàn bộ dữ liệu hay thay signing để thử ngay khi chưa lưu bằng chứng. Các thao tác này làm thay đổi môi trường và có thể che triệu chứng gốc.

## 13. Bài tập tự đối chiếu

**Bài A — Đếm variant và chọn build.** Dự án Android có ba flavor `dev`, `staging`, `prod` trong một dimension và hai build type `debug`, `release`. Hãy liệt kê số variant, tên của chúng và giải thích vì sao `prodDebug` là một cấu hình cần kiểm soát.

**Bài B — Định nghĩa môi trường chạy.** Một bản `stagingRelease` kết nối API staging, nhưng tính năng đính kèm tệp dùng bucket production. Nhóm nói “đang dùng staging”. Kết luận đó có đúng cho toàn bộ ứng dụng không? Đề xuất cách tổ chức cấu hình và kiểm thử.

**Bài C — Tìm lỗi Xcode scheme.** Scheme `FieldNotes-Prod` chạy local với `Debug-Dev` để lập trình viên xem UI nhưng action **Archive** lại vô tình dùng `Release-Staging`. Hãy nêu nguy cơ, vị trí kiểm tra và bằng chứng cần lấy từ app archive.

**Bài D — Cấu hình bí mật.** Có đề xuất đặt `PAYMENT_SERVER_SECRET` vào `BuildConfig` Android và `.xcconfig` iOS vì repo có private access. Giải thích vì sao không an toàn và chuyển thông tin này sang đâu.

**Bài E — Thực hành thử nghiệm ngoại tuyến.** Thiết kế một bộ test tối thiểu để xác nhận bản staging của ứng dụng khảo sát tạo phiếu offline, chụp ảnh khi có quyền, khôi phục sau process death, đồng bộ khi có mạng và không gửi nhầm dữ liệu production.

<details>
<summary>Gợi ý lời giải</summary>

- **A:** 3 × 2 = **6 variant**: `devDebug`, `devRelease`, `stagingDebug`, `stagingRelease`, `prodDebug`, `prodRelease`. `prodDebug` vừa debuggable vừa có thể trỏ production; cần chặn/phân quyền và dùng sandbox khi điều tra.
- **B:** Chưa đúng. Môi trường thực tế gồm các dịch vụ được gọi; cần cấu hình tập trung API/auth/storage/push, kiểm tra host/tenant và dữ liệu test, chặn request ra ngoài allowlist.
- **C:** Có thể archive một app với bundle ID, endpoint và tên môi trường staging; cần sửa Scheme → Edit Scheme → Archive, chọn configuration chính xác, kiểm tra build settings, Info.plist, bundle ID, signing/entitlements trong artifact.
- **D:** Bí mật phía server không được nhúng vào binary vì có thể trích xuất dù repository private. Giữ trong backend/secret manager, cho app gọi API được xác thực và giới hạn quyền, không gửi khóa đặc quyền xuống client.
- **E:** Cài staging với ID/icon UAT, xác nhận API/auth/storage đều staging; tạo phiếu khi offline và xác nhận database đã commit; thử OS process death rồi khôi phục; khi có mạng chờ job được cấp cơ hội chạy, xác nhận retry/idempotency; ghi log/trace không lộ PII và xác nhận không có yêu cầu tới backend/bucket production.

</details>

## 14. Những nguyên tắc cần nhớ

- **Build type** quy định cách build theo chính sách debug/release; **flavor** Android biểu thị nhánh sản phẩm/môi trường; **variant** là tổ hợp hai chiều đó.
- Trên **iOS**, dùng **target, build configuration, scheme và .xcconfig**; scheme Run và Archive có thể dùng configuration khác nhau.
- **Môi trường chạy** là các backend và dữ liệu ứng dụng đang giao tiếp, không chỉ là nhãn DEV/UAT trên màn hình.
- **BuildConfig, Info.plist, xcconfig và feature flag không phải nơi cất bí mật**; mọi cấu hình nhúng vào app đều có thể bị xem xét.
- **Release có thể là staging**, còn **debug có thể trỏ production**; hai trục phải được kiểm tra độc lập.
- **Quyền, auth session, kết nối, lưu trữ offline và tác vụ nền** vẫn chịu hành vi Android/iOS khi runtime; không thể bảo đảm bằng build flag.
- **Kiểm tra artifact cuối cùng** quan trọng hơn chỉ đọc source, vì manifest/resource và build settings có thể bị merge/override.
- Pipeline phát hành cần gắn **source commit, toolchain, variant/configuration, version, signing và endpoint** vào chứng cứ kiểm thử có thể truy nguyên.

Lựa chọn cấu hình tốt giúp nhóm **cài song song các bản cần thiết, kiểm thử đúng backend và phát hành chính xác binary đã được kiểm chứng**, đồng thời giảm nguy cơ dữ liệu thử nghiệm bị chuyển vào production.

## Tài liệu tham khảo

- Android Developers — [Configure build variants](https://developer.android.com/build/build-variants).
- Android Developers — [Configure the app module](https://developer.android.com/build/configure-app-module).
- Android Developers — [Configure your build](https://developer.android.com/build).
- Android Developers — [Configure your app's network security](https://developer.android.com/privacy-and-security/security-config).
- Android Developers — [Build and run your app](https://developer.android.com/studio/run).
- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing).
- Apple Developer — [Adding a build configuration file to your project](https://developer.apple.com/documentation/xcode/adding-a-build-configuration-file-to-your-project).
- Apple Developer — [Customizing the build schemes for a project](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project).
- Apple Developer — [Build settings reference](https://developer.apple.com/documentation/xcode/build-settings-reference).
- Apple Developer — [Configure app capabilities](https://developer.apple.com/documentation/xcode/configuring-your-app-s-capabilities).
- Apple Developer — [Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).
- Apple Developer — [Keychain services](https://developer.apple.com/documentation/security/keychain-services).
