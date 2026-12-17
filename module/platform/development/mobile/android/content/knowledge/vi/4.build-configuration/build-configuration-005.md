# Tách build type debug và release theo mục đích sử dụng

Một ứng dụng Android thường cần ít nhất hai cách đóng gói: bản để **lập trình viên chạy, đặt breakpoint và tìm lỗi**; bản để **kiểm thử gần với môi trường người dùng, ký và phát hành**. Android Gradle Plugin (AGP) cho phép thể hiện sự khác biệt đó bằng **build type** `debug` và `release`.

Bài học thuộc chương **Cấu hình bản dựng** của mô-đun phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ví dụ xuyên suốt là một ứng dụng học tập có màn hình Compose, ViewModel phát trạng thái qua `StateFlow`, Room lưu nội dung/tiến độ offline, WorkManager gửi các thay đổi lên máy chủ khi có mạng. Chúng ta sẽ tách công cụ chẩn đoán và môi trường thử nghiệm khỏi bản dành cho người học, đồng thời kiểm tra chất lượng **trên chính bản release** trước khi gửi lên Google Play.

## 1. Build type là gì và vì sao cần tách?

**Build type** là tập hợp tùy chọn mà Gradle áp dụng khi xây dựng một biến thể ứng dụng (*build variant*). Một dự án ứng dụng Android thường có sẵn hai build type:

- **`debug`**: hỗ trợ phát triển hằng ngày, chạy qua Android Studio, dùng trình gỡ lỗi, cài nhanh lên thiết bị hoặc máy ảo.
- **`release`**: chuẩn bị bản cho người dùng hoặc kiểm thử cuối trước khi phát hành; tối ưu hóa mã, cấu hình ký và kiểm tra hành vi thực tế khi không có công cụ debug.

Vì **cùng một codebase** được dùng cho cả hai bản, mục tiêu không phải viết lại nghiệp vụ hai lần. Mục tiêu là khác biệt có kiểm soát ở những điểm thực sự phụ thuộc môi trường.

| Khía cạnh | `debug` | `release` |
| --- | --- | --- |
| Mục đích | Phát triển, điều tra lỗi, thử tính năng | Kiểm thử bản phát hành và phân phối cho người dùng |
| Khả năng attach debugger | Bật theo mặc định | Tắt theo mặc định; không bật cho bản phân phối thông thường |
| Ký ứng dụng | SDK/Android Studio tự dùng **debug signing key** | Dùng khóa ký phát hành hoặc **upload key** cho Google Play |
| Tối ưu R8 | Thường tắt để dễ gỡ lỗi và rút ngắn build | Nên bật và kiểm thử với tối ưu hóa thực tế |
| Đường dẫn API / dịch vụ | Có thể dùng môi trường thử nghiệm (staging) | Môi trường sản xuất theo chính sách triển khai |
| Công cụ xem log / network / test | Chỉ kèm những công cụ cần cho phát triển | Không đóng gói công cụ phát triển và dữ liệu thử nghiệm |
| Nhận diện ứng dụng | Có thể thêm đuôi `.debug` vào application ID, thêm nhãn DEV | Giữ application ID đã đăng ký với Google Play |
| Kiểm thử | Vòng lặp nhanh, unit/UI test, debug session | Smoke test, luồng thực tế, R8, ký, hiệu năng, phát hành |

**Lưu ý:** Bảng trên diễn tả cấu hình **mong muốn**, không phải mọi giá trị đều được Android bảo đảm tự động. Chẳng hạn, release chỉ được tối ưu hóa khi dự án bật cấu hình tương ứng; release không tự sử dụng production backend nếu lập trình viên không khai báo rõ.

### Build type khác gì product flavor?

- **Build type** trả lời: *đang phát triển hay phát hành?* (`debug` / `release`).
- **Product flavor** trả lời: *đây là dòng sản phẩm/khách hàng/môi trường sản phẩm nào?* (ví dụ `demo` / `full` hoặc `student` / `teacher` nếu có lý do thật).
- **Build variant** là một tổ hợp được build. Ví dụ có `demo` và `full`, kết hợp với `debug` và `release` sẽ tạo ra `demoDebug`, `demoRelease`, `fullDebug`, `fullRelease`.

Bài này chỉ cần **hai build type**, không cần thêm flavor. Khi ứng dụng có nhiều môi trường staging/production phải được kiểm thử với cùng đặc tính release, có thể thiết kế product flavor hoặc một build type riêng phù hợp thay vì biến `debug` thành một môi trường tích hợp khác hẳn sản phẩm.

## 2. Khai báo debug và release trong app/build.gradle.kts

Cấu hình build type nằm ở **module ứng dụng** có plugin `com.android.application`, thường là `app/build.gradle.kts` (Kotlin DSL). Android tạo sẵn `debug` và `release` cho module ứng dụng; dùng `getByName(...)` để cấu hình chính những build type đó.

Ví dụ rút gọn sau giả định dự án đã có Android/Kotlin/Compose plugin được cấu hình hợp lệ:

~~~kotlin
android {
    namespace = "com.example.learning"
    compileSdk = 37  // Giá trị minh họa, phụ thuộc AGP/SDK thực tế

    defaultConfig {
        applicationId = "com.example.learning"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-dev"
            isDebuggable = true
        }

        getByName("release") {
            isDebuggable = false
            // Cấu hình tối ưu R8 và ký ở những mục tiếp theo.
        }
    }
}
~~~

Ở đây:

- `namespace` xác định namespace của mã sinh ra (ví dụ `R`); `applicationId` là danh tính ứng dụng khi cài đặt và phân phối. Hai giá trị có thể giống nhau, nhưng **không có cùng mục đích**.
- `defaultConfig` chứa thông số chia sẻ giữa hai bản: `minSdk`, `targetSdk`, mã phiên bản. Không đặt khóa bí mật trong cấu hình này.
- `applicationIdSuffix = ".debug"` biến application ID của bản debug thành `com.example.learning.debug`; bản release vẫn là `com.example.learning`. Do ID khác nhau, **hai bản có thể cài song song**.
- `versionNameSuffix = "-dev"` tạo tên phiên bản hiển thị như `1.0-dev` cho debug, hữu ích khi nhận diện bản thử nghiệm.
- `isDebuggable` cho phép hoặc ngăn kết nối debugger tới tiến trình ứng dụng. Không bật nó trong bản phát hành cho người dùng.

**Hệ quả của application ID khác nhau:** debug và release sử dụng vùng dữ liệu ứng dụng riêng (Room database, DataStore, thư mục riêng, các quyền/cấu hình dựa trên package). Hai bản **không tự chia sẻ tiến độ học hay ghi chú**. Với OAuth, deep link, Firebase hoặc Android App Links, cấu hình có thể phải khai báo đúng package ID và chứng chỉ ký của từng bản; đổi `applicationId` không tự động tạo các đăng ký bên ngoài tương ứng.

### Khi nào không cần thay application ID của debug?

Nếu cần kiểm tra hành vi nâng cấp trên **cùng** ứng dụng đang cài, việc thêm `.debug` sẽ khiến debug trở thành một ứng dụng riêng. Khi đó hãy dùng bản thử nghiệm phù hợp có **cùng application ID và chuỗi ký tương thích**, hoặc dùng kênh phân phối thử nghiệm có kiểm soát. Không nên sửa `applicationIdSuffix` tùy tiện giữa các bản đã cài vì sẽ thay đổi danh tính ứng dụng và vùng dữ liệu.

## 3. Tách cấu hình môi trường và mã riêng theo source set

Gradle có **source set** dùng chung và source set theo build type. Với module `app`, cấu trúc khái niệm như sau:

~~~text
app/
  build.gradle.kts
  src/
    main/
      AndroidManifest.xml
      kotlin/com/example/learning/...
      res/...
    debug/
      kotlin/com/example/learning/...
      res/values/build_settings.xml
      AndroidManifest.xml          # Chỉ khi cần khác biệt cho debug
    release/
      kotlin/com/example/learning/...
      res/values/build_settings.xml
      AndroidManifest.xml          # Chỉ khi cần khác biệt cho release
~~~

`src/main/` được dùng chung; `src/debug/` chỉ xuất hiện trong build debug và `src/release/` chỉ xuất hiện trong build release. Gradle kết hợp mã, resource, manifest theo thứ tự ưu tiên áp dụng cho biến thể. Không cần tạo đủ mọi thư mục nếu chúng không có dữ liệu riêng.

### Ví dụ tách URL của dịch vụ đồng bộ

Giả sử ứng dụng có hai endpoint minh họa (không phải tên miền vận hành thật):

**`src/debug/res/values/build_settings.xml`**

~~~xml
<resources>
    <string name="api_base_url" translatable="false">https://staging.example.test/</string>
    <string name="app_name">Learning DEV</string>
</resources>
~~~

**`src/release/res/values/build_settings.xml`**

~~~xml
<resources>
    <string name="api_base_url" translatable="false">https://api.example.test/</string>
    <string name="app_name">Learning</string>
</resources>
~~~

Khi cả hai source set có cùng tên resource, Gradle chọn bản phù hợp với build type. Mã chung có thể sử dụng:

~~~kotlin
import android.content.Context

fun syncBaseUrl(context: Context): String {
    return context.getString(R.string.api_base_url)
}
~~~

Đoạn Kotlin này cần import `R` từ namespace của module ứng dụng nếu mã nằm ở package khác. Tên miền `example.test` chỉ là giá trị giả định; một dự án thật cần dùng địa chỉ HTTPS hợp lệ của môi trường được phép.

Một cách khác là dùng `resValue(...)` hoặc `buildConfigField(...)` trong Gradle để khai báo giá trị theo build type. Nếu dùng **trường `BuildConfig` tự tạo**, một số phiên bản AGP yêu cầu bật rõ:

~~~kotlin
android {
    buildFeatures {
        buildConfig = true
    }
}
~~~

Cần đối chiếu API DSL của AGP đang dùng. Với trường kiểu `String`, `buildConfigField` yêu cầu **dấu ngoặc kép là một phần của biểu thức giá trị**. Trong các dự án mới dùng AGP 9, cơ chế khai báo trường tùy chỉnh có thể khác DSL cũ; hãy xem tài liệu phiên bản của công cụ. Ví dụ source set ở trên đơn giản và không phụ thuộc `BuildConfigField` tùy chỉnh.

**Đừng đặt bí mật vào resource, `BuildConfig`, manifest, Gradle hay mã Kotlin của release.** Mọi giá trị được đóng gói trong APK/AAB có thể bị trích xuất hoặc phân tích. API key nếu phải có ở client cần giới hạn quyền, khóa theo package/chứng chỉ, quota hoặc cơ chế của nhà cung cấp; token riêng tư và quyền truy cập nhạy cảm phải được bảo vệ ở phía máy chủ.

### Tách thành phần chỉ dùng trong debug

Ví dụ, nhóm có thể bổ sung bộ quan sát HTTP, nút tạo dữ liệu giả hoặc công cụ xem cơ sở dữ liệu Room chỉ ở debug. Hai cách phổ biến:

1. Đặt mã trong `src/debug/kotlin/`; nếu phần chung cần gọi mã đó, tạo một API/triển khai tương ứng trong cả `src/debug` và `src/release`.
2. Thêm thư viện phát triển qua `debugImplementation(...)` thay vì `implementation(...)`. Phụ thuộc này chỉ tham gia cấu hình debug; đừng để mã trong `src/main` tham chiếu trực tiếp đến một lớp chỉ có ở `debugImplementation`, nếu không bản release sẽ không biên dịch.

Ví dụ về interface chung với hai triển khai theo source set:

**`src/main/kotlin/com/example/learning/Diagnostics.kt`**

~~~kotlin
package com.example.learning

interface Diagnostics {
    fun record(message: String)
}
~~~

**`src/debug/kotlin/com/example/learning/DefaultDiagnostics.kt`**

~~~kotlin
package com.example.learning

import android.util.Log

class DefaultDiagnostics : Diagnostics {
    override fun record(message: String) {
        Log.d("LearningDev", message)
    }
}
~~~

**`src/release/kotlin/com/example/learning/DefaultDiagnostics.kt`**

~~~kotlin
package com.example.learning

class DefaultDiagnostics : Diagnostics {
    override fun record(message: String) {
        // Không ghi log chẩn đoán của bản phát triển.
    }
}
~~~

Mỗi build type chỉ biên dịch một `DefaultDiagnostics`, nên không có xung đột định nghĩa lớp. Khi tạo dependency ở nơi khởi tạo ứng dụng, phần còn lại chỉ phụ thuộc `Diagnostics`. Ví dụ này giữ API đơn giản để giảng giải source set; trong ứng dụng thật, tránh log nội dung ghi chú, token, email hay dữ liệu riêng tư kể cả ở debug nếu không thực sự cần thiết.

## 4. Dùng BuildConfig.DEBUG đúng phạm vi

`BuildConfig.DEBUG`, khi lớp `BuildConfig` được sinh cho module, cho phép điều kiện hóa những tiện ích cần thiết ở runtime:

~~~kotlin
import com.example.learning.BuildConfig

fun logEditorState(noteId: String) {
    if (BuildConfig.DEBUG) {
        android.util.Log.d("NoteEditor", "Editing id=$noteId")
    }
}
~~~

Trong ví dụ này, giả định `buildFeatures.buildConfig = true` đã được bật nếu AGP yêu cầu. Nhớ import `BuildConfig` từ **module ứng dụng**; dùng nhầm `BuildConfig` của thư viện khác có thể gây hiểu lầm về build type đang chạy.

`BuildConfig.DEBUG` phù hợp với mã tiện ích nhỏ dùng chung. Đối với công cụ lớn hoặc dependency chuyên dùng để debug, **source set và `debugImplementation`** dễ xác nhận phạm vi đóng gói hơn. Không dùng `if (BuildConfig.DEBUG)` làm cơ chế bảo vệ dữ liệu, phân quyền hay quyết định một tính năng bảo mật phải có trên máy chủ: client có thể bị sửa đổi.

## 5. Tối ưu mã và tài nguyên ở release bằng R8

Để giảm dung lượng và cải thiện hiệu quả, bản release nên được xây dựng với các tối ưu đã kiểm thử. **R8** có thể loại mã không sử dụng, tối ưu đường thực thi và rút ngắn tên lớp/phương thức. Quá trình thu gọn resource giúp loại bỏ tài nguyên không cần đến.

Cú pháp cấu hình phụ thuộc phiên bản **Android Gradle Plugin**:

### AGP 9.3 trở lên: DSL tối ưu mới

Với AGP **9.3+**, tài liệu Android hướng dẫn bật tối ưu trong `release` bằng:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isDebuggable = false
            optimization {
                enable = true
            }
        }
    }
}
~~~

DSL mới bật tối ưu mã và tài nguyên cùng bộ quy tắc nền tảng mặc định. Với các thư viện dùng reflection/serialization hoặc JNI cần giữ một số lớp/phương thức, hãy xác định **keep rules** dựa trên hành vi thực tế theo tài liệu công cụ, đồng thời kiểm tra cơ chế khai báo rule của phiên bản AGP (bao gồm source set `keepRules` ở DSL mới).

### AGP trước 9.3: DSL truyền thống

Với các dự án dùng AGP cũ hơn, cấu hình tương ứng là:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
}
~~~

`isMinifyEnabled` bật bước R8 cho mã. `isShrinkResources` yêu cầu thu gọn resource khi tối ưu mã đã bật; `proguard-rules.pro` chứa các quy tắc dự án cần thêm nếu có. **Hai ví dụ trên là các phương án theo phiên bản AGP, không cần chép cả hai vào cùng một `release`.** DSL cũ vẫn có thể được hỗ trợ ở một số phiên bản mới, nhưng nên ưu tiên hướng dẫn đúng với AGP đang dùng.

**Vì sao phải thử riêng release?** R8 có thể làm lộ lỗi cấu hình khi framework hoặc thư viện dùng reflection, tạo serializer động, hoặc truy cập tên lớp bằng chuỗi. Bản debug chạy tốt nhưng release có thể lỗi khởi tạo tính năng. Bắt đầu bằng việc cập nhật thư viện và xác định quy tắc giữ mã thực sự cần, tránh cấu hình kiểu “giữ toàn bộ `**`” khiến tối ưu gần như vô hiệu.

Khi release có lỗi, giữ **mapping file đúng với từng build** và dùng công cụ giải mã stack trace (*Retrace*) trước khi sửa. Mapping có thể chứa thông tin về cấu trúc mã ứng dụng; quản lý nó như artifact nội bộ theo phiên bản, không công khai tùy tiện.

## 6. Ký debug và release: không dùng khóa debug để phát hành

**Mọi APK cài trên Android phải được ký.** Khi chạy debug qua Android Studio/Gradle, hệ thống build thường tự tạo và sử dụng **debug keystore**, nhờ đó có thể cài nhanh và gỡ lỗi.

Ngược lại, để phát hành ứng dụng:

- **Release APK** cho kênh phân phối riêng cần được ký bằng khóa hợp lệ theo chiến lược phân phối của nhóm.
- **Android App Bundle (AAB)** gửi lên Google Play cần được ký bằng **upload key** khi dùng Play App Signing. Google Play quản lý khóa dùng để ký APK phân phối tới thiết bị theo cơ chế dịch vụ.
- Với ứng dụng mới phát hành trên Google Play, **Play App Signing** là quy trình chuẩn bắt buộc theo chính sách áp dụng; ứng dụng cũ có ngoại lệ theo lịch sử đăng ký.

Có thể tạo bản ký bằng **Build → Generate Signed Bundle / APK** trong Android Studio hoặc cấu hình ký bảo mật trong CI. Các tệp và mật khẩu khóa ký phải nằm trong **secret store/CI secret hoặc kho được quản lý phù hợp**, không hardcode vào `build.gradle.kts`, không commit keystore hoặc file chứa mật khẩu vào Git. Chỉ nhân sự/hệ thống được phép mới truy cập chúng.

Một vài hiểu nhầm thường gặp:

- `:app:assembleRelease` **có thể tạo APK release chưa ký** nếu không có cấu hình ký; lệnh build thành công không đồng nghĩa artifact đã sẵn sàng phát hành.
- `:app:bundleRelease` tạo AAB; để đưa lên Play Console vẫn phải đáp ứng yêu cầu ký tương ứng. **AAB không phải APK để cài trực tiếp bằng thao tác tap**.
- **Bản debug đã ký bằng debug key không phù hợp để đưa lên Google Play**.
- Chữ ký ảnh hưởng đến **cập nhật ứng dụng đã cài**, Android App Links và các dịch vụ yêu cầu SHA certificate fingerprint. Không thay đổi khóa ký mà không có kế hoạch chuyển đổi được nền tảng cho phép.

### Phân biệt kiểm thử bản release và phát hành sản phẩm

Người kiểm thử nên chạy **bản release hoặc bản có cấu hình tối ưu tương đương release** với môi trường backend được kiểm soát, qua kênh như **Internal testing** trên Play Console hoặc cơ chế phân phối nội bộ. Gửi bản release trực tiếp tới mọi người dùng chỉ sau khi đã kiểm tra phiên bản, ký, chính sách và khả năng khôi phục sự cố.

Nếu phải kiểm thử backend staging nhưng vẫn cần `release`-like (không cho debugger, có R8), cân nhắc một flavor môi trường hoặc build type riêng **kế thừa từ release** và kiểm tra rõ signing/applicationId. Không dùng chỉ mỗi debug để suy ra bản release chắc chắn chạy đúng.

## 7. Build, cài đặt và chạy kiểm thử theo từng biến thể

Trong terminal ở thư mục gốc dự án, có thể gọi các Gradle task sau (giả định module tên `app` và dự án có Gradle Wrapper):

~~~powershell
# Windows PowerShell
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:assembleRelease
.\gradlew.bat :app:bundleRelease

# Unit tests cho biến thể debug
.\gradlew.bat :app:testDebugUnitTest

# Kiểm thử Android instrumented (cần thiết bị/máy ảo)
.\gradlew.bat :app:connectedDebugAndroidTest
~~~

Trên macOS/Linux, dùng `./gradlew` thay cho `.\gradlew.bat`. Tên task có thể dài hơn khi dự án có product flavor, chẳng hạn `assembleDemoDebug`.

Output thường nằm ở:

- `app/build/outputs/apk/debug/`: APK debug, thường đã ký bằng debug key.
- `app/build/outputs/apk/release/`: APK release, trạng thái ký tùy cấu hình.
- `app/build/outputs/bundle/release/`: AAB release.

Đường dẫn/tên tệp có thể thay đổi theo cấu hình Gradle và phiên bản công cụ. Khi chọn variant trong **Build Variants** của Android Studio, chú ý IDE sẽ đồng bộ phần mã/resource theo biến thể đang chọn. Lệnh **Run** ở IDE không thay thế cho việc build, ký và kiểm tra artifact phát hành; một số bản do Run tạo có thể mang `testOnly="true"`.

### Kiểm thử gì ở mỗi bản?

| Mức kiểm thử | Bản nên chạy | Điều cần xác nhận |
| --- | --- | --- |
| Sửa giao diện Compose, breakpoint ViewModel | `debug` | Luồng tương tác, recomposition, trạng thái màn hình; điều tra nhanh lỗi. |
| Unit test nghiệp vụ và mapper | Thường `debug` | Quy tắc ghi chú/tiến độ, chuyển đổi Room và đồng bộ. |
| Room migration và cập nhật dữ liệu | `release` hoặc variant tương đương | Người dùng cập nhật không mất ghi chú/progress; database cũ lên schema mới chính xác. |
| R8, serialization, reflection, tính năng đăng nhập | `release` có tối ưu | Không lỗi chỉ xuất hiện sau minify/shrink; thư viện và đường truyền chạy đúng. |
| WorkManager khi mất mạng/khôi phục mạng | Cả hai, ưu tiên **release gần phân phối** | Work được lên lịch theo ràng buộc; không tạo trùng bản ghi; dữ liệu cục bộ nhất quán. |
| Khởi động, cuộn danh sách, điều hướng, bộ nhớ | `release` | Chỉ số đo phản ánh bản người dùng thực chạy, không nhiễu từ debugger. |
| Quyền, thông báo, liên kết ứng dụng, chữ ký | `release` đã ký | Manifest cuối, chứng chỉ và cấu hình external service khớp biến thể. |
| Phân phối Google Play | AAB `release` đã ký đúng | `applicationId`, `versionCode`, target API, Play Console checks và thử internal track. |

**Đo hiệu năng trên release** vì debug có thêm chi phí kiểm tra, khác tối ưu hóa và một số cơ chế hệ thống xử lý khác nhau. Nếu đo benchmark theo hướng dẫn Android Macrobenchmark, cần dùng variant/profileable phù hợp với bộ công cụ đo; không đơn giản bật `isDebuggable=true` cho bản release để “dễ đo”.

## 8. Một quy trình phát hành an toàn và dễ lặp lại

Với ứng dụng học tập có Compose, ViewModel, Room và WorkManager, quy trình từ phát triển đến phát hành có thể tổ chức:

~~~mermaid
flowchart TD
    A["Phát triển bằng debug"] --> B["Unit/UI test + kiểm tra offline"]
    B --> C["Build release với R8"]
    C --> D["Kiểm thử bản đã tối ưu"]
    D --> E["Ký AAB bằng upload key"]
    E --> F["Google Play Internal testing"]
    F --> G["Kiểm tra crash, ANR, hiệu năng"]
    G --> H["Phê duyệt phát hành theo giai đoạn"]
~~~

Trước khi tạo bản đưa lên Play:

1. **Khóa định danh bản phát hành**: xác nhận application ID chính thức, `versionCode` tăng so với bản đã phát hành và `versionName` dễ nhận biết.
2. **Kiểm tra môi trường**: release gọi endpoint phù hợp, không chứa dữ liệu giả, quyền debug hoặc network inspector; kiểm tra manifest được hợp nhất và các quyền thực tế.
3. **Chạy kiểm thử nghiệp vụ**: đăng nhập, hiển thị Compose, trạng thái ViewModel, đồng bộ tiến độ, đổi tài khoản, ngoại tuyến và cập nhật dữ liệu từ bản cũ.
4. **Bật/kiểm thử R8**: chạy được các màn hình dùng reflection/serialization; giữ mapping của đúng build.
5. **Kiểm tra ký và phân phối**: tạo signed AAB/APK phù hợp, xác nhận certificate fingerprint khi có dịch vụ cần đăng ký.
6. **Phân phối thử**: cài từ internal testing hoặc kênh nội bộ, xác nhận luồng cài mới/cập nhật và crash reporting.
7. **Theo dõi sau phát hành**: crash, ANR, độ trễ khởi động, tỷ lệ lỗi đồng bộ; sẵn sàng khắc phục và phát hành bản tiếp theo nếu cần.

Đối với ứng dụng có dữ liệu offline, **không xóa hoặc tái tạo Room database chỉ để giải quyết lỗi migration của bản release**. Hãy sửa migration, bổ sung kiểm thử nâng cấp từ schema cũ và xử lý dữ liệu người dùng an toàn. Tương tự, không giải quyết lỗi WorkManager bằng cách chuyển toàn bộ đồng bộ sang chạy liên tục trong nền: bản release vẫn chịu các giới hạn hệ thống và phải thiết kế retry, idempotency, xử lý xung đột riêng.

## 9. Lỗi cấu hình điển hình và cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Debug chạy được, release crash khi vào màn hình cụ thể | R8, reflection/serialization, khác endpoint, class chỉ có trong debug | Tái hiện ở release; phân tích stack trace đã retrace; cập nhật thư viện/keep rules theo nguyên nhân. |
| Không thể cài debug đè release | `applicationIdSuffix=".debug"` khiến ID khác; hoặc hai bản cùng ID nhưng khóa ký khác | Nếu muốn cài song song, giữ ID khác nhau. Nếu muốn nâng cấp cùng app, cần cùng ID và chứng chỉ ký tương thích. |
| Cài song song nhưng không thấy ghi chú giữa hai bản | Hai application ID có vùng dữ liệu Room riêng | Kiểm thử migration trên đúng package; thiết kế đồng bộ qua backend nếu cần chia sẻ dữ liệu. |
| Release gọi staging hoặc bật menu debug | Resource/source set bị đặt nhầm, fallback sai, logic môi trường hardcode | Kiểm tra merged resources/manifest và kiểm thử endpoint bằng bản release đã ký. |
| `BuildConfig` không được tạo hoặc custom field báo lỗi | Build feature `buildConfig` chưa bật; cú pháp DSL thay đổi theo AGP | Bật `buildFeatures.buildConfig` nếu cần và xem tài liệu AGP đang dùng. |
| Release báo thiếu class từng thấy trong debug | Mã chung tham chiếu class ở `src/debug` hoặc `debugImplementation` | Cung cấp abstraction/triển khai cho release hoặc đưa phụ thuộc thật sự cần thiết vào cấu hình chung. |
| Google Play từ chối bản upload | Ký bằng debug key, sai application ID, versionCode, chính sách API hoặc quy định Play | Xác minh yêu cầu Play Console hiện hành, tạo AAB đã ký đúng và tăng versionCode phù hợp. |
| Release APK/AAB build xong nhưng chưa cài/phát hành được | Artifact chưa ký hoặc đang dùng AAB như APK | Ký đúng; cài bằng APK/bundletool hoặc phân phối AAB qua Google Play. |
| R8 làm mất tài nguyên tải động | Resource được tham chiếu bằng tên động, optimizer không phát hiện | Kiểm tra cơ chế tải, thêm resource keep rules theo tài liệu optimizer và kiểm thử thực tế. |

## 10. Bài thực hành: hai bản cho ứng dụng ghi chú ngoại tuyến

**Bối cảnh:** Nhóm xây dựng ứng dụng học tập với Compose + ViewModel + Room + WorkManager. Trong khi phát triển cần thử đồng bộ tới `https://staging.example.test/`, đặt breakpoint, hiển thị nhãn ứng dụng **Learning DEV** và cài song song với bản đang dùng. Bản phát hành gọi `https://api.example.test/`, mang nhãn **Learning**, không cho debugger, tối ưu kích thước và được ký đúng để gửi lên Google Play. Nhóm dùng **AGP 9.3+** và đã cấu hình Android/Kotlin/Compose phù hợp.

**Yêu cầu tự làm:**

1. Khai báo `defaultConfig.applicationId = "com.example.learning"`; thêm `.debug` cho bản debug.
2. Cấu hình riêng nhãn và API URL cho debug/release bằng source set.
3. Bật `optimization { enable = true }` cho release, giữ release không debuggable.
4. Nêu Gradle task tạo debug APK, release AAB; phân biệt trạng thái ký.
5. Liệt kê ít nhất **bốn phép kiểm thử** trước khi gửi release lên Play, bao gồm Room và WorkManager.
6. Giải thích vì sao việc hardcode một token đồng bộ trong `src/release/res/values` là không an toàn.

### Tự đối chiếu

Một cấu hình build type có thể là:

~~~kotlin
android {
    namespace = "com.example.learning"

    defaultConfig {
        applicationId = "com.example.learning"
        // minSdk, targetSdk, versionCode ... theo dự án.
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-dev"
            isDebuggable = true
        }

        getByName("release") {
            isDebuggable = false
            optimization {
                enable = true
            }
        }
    }
}
~~~

Đặt tài nguyên ở **hai source set** `src/debug/res/values/build_settings.xml` và `src/release/res/values/build_settings.xml` như mục 3. Thực hiện `:app:assembleDebug` cho APK debug, `:app:bundleRelease` cho AAB release, rồi dùng quy trình ký tương ứng. Nếu chưa cấu hình ký, **không mặc định xem AAB release đã hợp lệ để tải lên**.

Bốn kiểm thử tối thiểu có thể chọn:

- Cài **debug và release song song**; xác nhận ID ứng dụng, nhãn và URL thực tế của mỗi bản.
- Cập nhật từ bản release cũ có Room database chứa ghi chú; không mất dữ liệu hoặc lỗi migration.
- Sửa tiến độ khi offline; mở mạng lại; WorkManager gửi đúng một thay đổi theo logic idempotency do nhóm thiết kế.
- Chạy bản release đã bật R8 để xác nhận navigation/Compose, serialization, truy cập Room và khởi tạo worker không bị lỗi.

Nên kiểm tra thêm quyền hệ thống, crash report, khởi động, bộ nhớ và phân phối trên internal track. Token lưu trong APK có thể bị trích xuất dù tên biến được làm rối; bí mật phải được cấp/bảo vệ bằng cơ chế xác thực an toàn từ phía dịch vụ.

## 11. Câu hỏi tự kiểm tra

1. `debug` và `release` là hai **build type** hay hai **product flavor**?
2. Khi thêm `applicationIdSuffix=".debug"`, vì sao ứng dụng debug và release cài song song được? Hai bản có tự chia sẻ Room database không?
3. Đặt dependency chỉ ở `debugImplementation` nhưng import từ `src/main` có thể gây lỗi gì ở release?
4. Build `assembleRelease` thành công có chứng minh APK đã được ký và bản release chạy tốt không?
5. Vì sao cần đo hiệu năng và chạy các luồng trọng yếu ở bản tối ưu R8?
6. `BuildConfig.DEBUG` có phải cơ chế bảo vệ secret hoặc phân quyền người dùng không?

**Đáp án ngắn:** (1) Build type. (2) Khác application ID nên là hai ứng dụng độc lập, không tự chia sẻ dữ liệu. (3) Release có thể lỗi biên dịch do thiếu class. (4) Không; cần kiểm tra ký và hành vi thật. (5) R8/điều kiện runtime của release có thể khác debug. (6) Không; client không đáng tin cậy cho việc giữ secret và phân quyền.

## 12. Tài liệu Android chính thức

Những lựa chọn về AGP/R8/Play App Signing thay đổi theo phiên bản công cụ và chính sách phát hành. Khi triển khai, ưu tiên đối chiếu tài liệu chính thức áp dụng cho dự án:

- [Configure build variants](https://developer.android.com/build/build-variants): build types, flavors, variants, source sets và `applicationIdSuffix`.
- [Configure your build](https://developer.android.com/build): cấu trúc Gradle, cấu hình Android module và cách kết hợp resource.
- [Build your app from the command line](https://developer.android.com/build/building-cmdline): `assembleDebug`, build tasks và các loại artifact.
- [Build your app for release](https://developer.android.com/build/build-for-release): tạo release APK/AAB và ký bằng Android Studio.
- [Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization): cách bật tối ưu theo phiên bản AGP và lưu ý khi debug vấn đề sau tối ưu.
- [Customize which resources to keep](https://developer.android.com/topic/performance/app-optimization/customize-which-resources-to-keep): tài nguyên bị loại hoặc cần giữ khi tối ưu.
- [Sign your app](https://developer.android.com/studio/publish/app-signing): debug key, upload key và Play App Signing.
- [Build and test your Android App Bundle](https://developer.android.com/guide/app-bundle/test): kiểm thử bằng các kênh của Google Play.
- [AGP 9 BuildConfig migration](https://developer.android.com/agents/skills/build-system/agp/agp-9-upgrade/references/buildconfig): các lưu ý với `BuildConfig` tùy chỉnh.

**Ghi nhớ:** Dùng `debug` để rút ngắn vòng lặp phát triển; dùng `release` để tạo bản được ký và tối ưu theo điều kiện phân phối thực. Cấu hình riêng thông qua `buildTypes`, `source sets` và phụ thuộc theo variant, sau đó **kiểm thử bản release đã tối ưu và đã ký** trước khi phát hành cho người dùng.
