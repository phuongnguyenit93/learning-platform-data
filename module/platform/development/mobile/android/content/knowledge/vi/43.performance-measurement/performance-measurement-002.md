# Đo khởi động bằng Macrobenchmark trên bản gần phát hành

## Mục tiêu học tập và bối cảnh

Ứng dụng Android bằng **Kotlin và Jetpack Compose** đôi khi mở rất nhanh trong quá trình phát triển nhưng trở nên chậm ở bản cài thực tế, hoặc ngược lại: một bản debug bị chậm do debugger trong khi người dùng bản release không gặp vấn đề ấy. Chỉ nhìn màn hình bằng mắt hoặc bấm đồng hồ từ khi chạm biểu tượng không đủ để kết luận rằng khởi động đã được cải thiện.

Bài thuộc chương **Đo hiệu năng**, chủ đề trực tiếp **“Đo khởi động bằng Macrobenchmark trên bản gần phát hành”**, trong dịch vụ học **ANDROID_APPLICATION_DEVELOPMENT**. Ngữ cảnh ứng dụng **Notes**: Kotlin + Jetpack Compose, ViewModel/StateFlow, dữ liệu ghi chú trong Room, đồng bộ ngoại tuyến qua WorkManager, và mục tiêu phát hành Google Play.

Sau bài này, người học có thể:

1. Giải thích vì sao đo **bản release-like**, không đo debug build rồi suy ra hiệu năng phát hành.
2. Phân biệt **cold, warm, hot startup** và hiểu rằng cold startup **không đồng nghĩa fresh install**.
3. Phân biệt **time to initial display (TTID)** và **time to full display (TTFD)**, biết khi nào dùng ReportDrawn/ReportDrawnWhen trong Compose.
4. Cấu hình một **module Macrobenchmark riêng** và build type **benchmark** kế thừa release.
5. Viết **MacrobenchmarkRule.measureRepeated** sử dụng **StartupTimingMetric** và StartupMode.COLD.
6. Kiểm soát **CompilationMode**, phân biệt phép đo không biên dịch sẵn với có **Baseline Profile**, tránh so sánh hai chế độ AOT khác nhau.
7. Chạy benchmark trong điều kiện thiết bị/fixture/phiên bản app được ghi rõ và có thể lặp lại.
8. Đọc **median, min/max, p90**, nhận ra biến động nhiệt, nhiễu nền và khác biệt giữa các lần đo.
9. Mở **Perfetto/System Trace** để xác định điểm nghẽn Application, Room, Compose, IO, Binder hoặc thư viện khởi tạo.
10. Đề xuất thay đổi có mục tiêu, chạy **A/B với cùng điều kiện**, báo cáo kết quả có giới hạn và xây regression gate trong CI.
11. Làm bài thực hành có dữ liệu số cụ thể, tính đúng phần trăm và chọn hành động tối ưu thích hợp.

> **Giả định học tập:** App Notes dùng applicationId minh họa **com.example.notes**; module benchmark gọi là **:macrobenchmark**; màn hình đầu tiên là danh sách ghi chú của tài khoản thử nghiệm A. Mã Gradle/Kotlin trong bài là **mẫu triển khai theo AndroidX hiện đại**, cần đồng bộ phiên bản thư viện và chỉnh cấu hình theo project thực tế. Không có benchmark nào được thực thi trong quá trình viết bài; mọi số đo trong phần bài tập **được tạo làm dữ liệu giả định**, không đại diện kết quả trên điện thoại hay sản phẩm đang vận hành. Không dùng tài khoản, ghi chú hoặc token thật làm fixture.

## 1. Vì sao phải đo trên bản gần phát hành?

Một build **debug** được thiết kế để phát triển, không phải để phản ánh tối ưu hóa thực tế:

- App thường có **android:debuggable=true**, cho phép kiểm tra/đính debugger; runtime có thể chậm hơn đáng kể.
- **R8/minification/shrinking**, packaging và một số build optimizations có thể khác release.
- Code development có thể bật StrictMode, logging chi tiết, debug menus, mock server, inspection hoặc animation debug flags.
- App process có thể vừa được khởi động lại sau hot reload, khác hoàn toàn cách người dùng mở một APK/AAB được cài đặt.
- Phần profiling quá nặng trong cùng process cũng có thể gây overhead lên chính thứ đang đo.

**Macrobenchmark** chạy dưới dạng **test package/process riêng** điều khiển **target application**, giúp đo những hành vi ứng dụng hoàn chỉnh như khởi động hoặc cuộn danh sách. Nhưng nó vẫn đo đúng **artifact đã cài**, không tự biến một debug APK thành release.

Mục tiêu là **“release-like”**: có những thuộc tính quan trọng tương đương bản phát hành, nhưng vẫn cho phép cài trong phòng lab bằng ký debug/test và bật quyền **profileable** phù hợp. Gọi release-like thay vì tự khẳng định APK benchmark giống hệt gói Google Play được cài từ Store.

### Bản gần phát hành phải giống ở đâu?

| Yếu tố | Kỳ vọng với target APK | Lý do |
|---|---|---|
| **Build type** | Benchmark kế thừa release | Giữ các tối ưu hóa runtime/packaging |
| **debuggable** | **false** | Tránh tác động lớn từ build debug |
| **R8/minify** | Theo release thật | Code size/inlining/deobfuscation khác |
| **Resources shrinking** | Theo release thật nếu app bật | Ảnh hưởng tải resources/APK |
| **Code + dependencies** | Cùng revision/module graph | So sánh đúng thay đổi |
| **Baseline Profile** | Có/không theo kịch bản được định nghĩa | Kiểm soát ART compilation |
| **Startup screen** | Cùng intent, route, account state | Không đo hai đường đi khác nhau |
| **Feature flags/config** | Ghi rõ và giữ cố định | Thay startup graph/SDK init |
| **Network/data** | Fixture ổn định, account test | Không để backend ngẫu nhiên quyết định |
| **Signing** | Có thể dùng debug signing cục bộ | Thuận tiện cài thử, không phải sản phẩm upload Store |
| **Profileable** | Cho phép shell profiling theo AndroidX | Thu trace dù không debuggable |
| **Device/runtime** | Cùng model, OS, môi trường | Độ trễ không chỉ do code |

**Không bật isDebuggable=true để chạy được profiler.** Sửa cấu hình profiling theo hướng dẫn, không làm lệch bản cần đo. Cũng không vô hiệu hóa R8/shrinking chỉ vì cấu hình benchmark cũ không build được; nếu phải khác release, nêu rõ khác biệt trong báo cáo.

## 2. Startup timing là đo cái gì?

**Khởi động** không chỉ là thời điểm Activity.onCreate() được gọi. Khi user mở app, Android phải chuẩn bị process, tạo các thành phần hệ thống, chạy Application/ContentProviders theo nhu cầu, tạo Activity, inflate/compose UI và vẽ khung hình.

Một đường đi minh họa:

~~~mermaid
flowchart LR
    A["Launcher intent"] --> B["Zygote/process nếu cold"]
    B --> C["Providers + Application"]
    C --> D["Activity.onCreate"]
    D --> E["Compose setContent/first frame"]
    E --> F["TTID"]
    F --> G["Room Flow/notes ready"]
    G --> H["reportFullyDrawn"]
    H --> I["TTFD"]
~~~

**Time to Initial Display (TTID)** là khoảng từ khi hệ thống nhận ý định mở Activity đến **khung hình đầu tiên** của UI được vẽ. Đây là tín hiệu khởi động được hệ thống đo tự động, không phụ thuộc app có gọi reportFullyDrawn hay không.

**Time to Full Display (TTFD)** là thời gian tới khi **nội dung quan trọng sẵn sàng để người dùng tương tác**, dựa trên việc app thông báo **reportFullyDrawn** đúng lúc. Một màn hình Compose chỉ hiện thanh loading ở khung hình đầu có thể cho TTID tốt nhưng TTFD kém nếu danh sách Notes cần chờ Room để hiển thị.

| Chỉ số | Mốc hoàn tất | Trả lời câu hỏi |
|---|---|---|
| **TTID** | First rendered frame | “Người dùng nhìn thấy khung hình đầu tiên sau bao lâu?” |
| **TTFD** | App báo fully drawn đúng lúc | “Màn hình cốt lõi có thể sử dụng sau bao lâu?” |
| **Trace section duration** | Phần code được đánh dấu | “Một bước cụ thể mất bao lâu?” |
| **Frame timing/jank** | Các frame khi tương tác | “Sau khởi động, cuộn có mượt không?” |

**StartupTimingMetric** của AndroidX Macrobenchmark có thể cung cấp **timeToInitialDisplayMs** và **timeToFullDisplayMs** khi app cung cấp dấu fully-drawn phù hợp. **Nếu app không báo reportFullyDrawn đúng cách, không được tự suy ra TTFD từ TTID**. Việc một test UI Automator chờ thấy một node cũng không tự định nghĩa mốc TTFD của Android.

### Ví dụ trực giác

App mở lên sau **320 ms** có khung đầu là skeleton, nhưng sau **1.400 ms** mới hiển thị ghi chú và nhận thao tác. TTID khoảng 320 ms; nếu reportFullyDrawn được phát khi danh sách sẵn sàng, TTFD khoảng 1.400 ms. Hai con số phải cùng được kiểm, vì **tối ưu cho splash/placeholder nhanh không đủ chứng minh app dùng được nhanh**.

## 3. Cold, warm và hot startup: không thể đánh đồng

AndroidX Macrobenchmark hỗ trợ **StartupMode.COLD**, **WARM** và **HOT**, tương ứng các điều kiện process/Activity khác nhau.

| Mode | Process trước launch | Activity cần làm gì? | Có ích khi |
|---|---|---|---|
| **COLD** | Không có process đang sống | Khởi tạo process, app, Activity | Người dùng mở sau khi process bị hủy |
| **WARM** | Process vẫn có, Activity cần khởi tạo lại | Chạy vòng Activity startup, bỏ qua nhiều bước process init | Mở lại khi process được giữ nhưng Activity không |
| **HOT** | Process và Activity còn hoạt động trong bộ nhớ | Đưa Activity lên foreground | Quay lại app khi nó còn sẵn |

Tình trạng thực tế còn phụ thuộc Android lifecycle, launch mode và phiên bản hệ điều hành; bảng diễn giải **ý nghĩa phép đo**, không phải một bản cam kết mọi Activity lifecycle callback trên mọi OS.

### Cold không có nghĩa fresh install

**StartupMode.COLD chủ yếu điều khiển trạng thái process trước lần khởi động được đo**. Nó không mặc định xóa Room, DataStore, outbox, user login, cache trên đĩa, Google Play services cache hay mọi JIT/ART compilation state theo nghĩa “vừa cài app xong”. **CompilationMode** là trục khác cần xác định độc lập.

Trong **MacrobenchmarkRule.measureRepeated** với StartupMode.COLD, thư viện có thể **kill process giữa setupBlock và measureBlock**. Vì vậy:

- Không xây test bằng cách mở target app, chờ singleton in-memory trong setup rồi tưởng nó vẫn tồn tại trong measure.
- Chuẩn bị fixture vào lưu trữ bền vững/trạng thái được kiểm soát trước khi đo.
- Không xóa sạch dữ liệu giữa các iteration nếu mục tiêu là startup của user đã đăng nhập với Room có dữ liệu.
- Nếu muốn đo onboarding/fresh-install startup, đó là **một scenario khác**, cần mô tả rõ trạng thái cài đặt và compiler; không gắn nhãn sai cho StartupMode.COLD.

**Câu hỏi nghiệp vụ quyết định kịch bản:** người dùng mới chưa từng mở Notes, hay người dùng A đã có 500 ghi chú offline và quay lại app sau khi hệ thống kill process? Cả hai có thể là cold launch nhưng chi phí và hành vi khác nhau.

## 4. Phân biệt Macrobenchmark, Microbenchmark và Profiler

| Công cụ | Phạm vi | Khi nên dùng |
|---|---|---|
| **Macrobenchmark** | Hành vi app đầy đủ trên thiết bị | Startup, scroll, animation, end-to-end performance |
| **Microbenchmark** | Hàm/đoạn code cô lập | Parser, serializer, thuật toán nhỏ có chi phí đáng kể |
| **System Trace / Perfetto** | Timeline nhiều thread/process, CPU/IO/scheduling | Chẩn đoán vì sao startup chậm |
| **Android Studio Profiler** | Phân tích CPU/memory/energy theo công cụ | Tìm chi phí của các thành phần |
| **Android vitals/Play Console** | Tín hiệu thực tế từ nhiều người dùng | Phát hiện phân bố chậm trên thiết bị ngoài lab |
| **JUnit local test** | Kết quả đúng/sai | Không suy ra độ trễ startup của APK release |

Macrobenchmark không thay thế functional test: test có thể đo startup nhanh **trong khi danh sách ghi chú rỗng vì một bug**. Cần **assert/kịch bản kiểm UI đã sẵn sàng** ngoài các con số tốc độ. Ngược lại, một UI test PASS không chứng minh TTID đã tốt.

## 5. Cấu trúc project: target app và module Macrobenchmark riêng

Một project giả định:

~~~text
notes-project/
  app/
    build.gradle.kts
    src/main/
      AndroidManifest.xml
      java/com/example/notes/
      res/
  macrobenchmark/
    build.gradle.kts
    src/main/
      AndroidManifest.xml
    src/androidTest/
      java/com/example/notes/benchmark/
        NotesStartupBenchmark.kt
  gradle/libs.versions.toml
  settings.gradle.kts
~~~

Module **:app** chứa app production. Module **:macrobenchmark** chỉ chứa bộ kiểm thử đo hiệu năng, dùng plugin **com.android.test**. Android Studio có **Benchmark module template** hỗ trợ dựng cấu trúc và manifest/Gradle cơ bản; nên dùng template tương thích phiên bản IDE/AndroidX của dự án rồi tinh chỉnh, thay vì chép cấu hình cũ từ một blog.

### Dòng thực thi

~~~mermaid
sequenceDiagram
    participant H as CI / thiết bị thử
    participant B as Benchmark test APK
    participant A as Target Notes APK
    participant T as Perfetto trace
    H->>H: Cài release-like Notes + benchmark test
    H->>B: Chạy AndroidJUnitRunner
    B->>A: Chuẩn bị startup state
    B->>A: Khởi động Activity
    A->>T: Android startup + app trace markers
    A-->>B: Frame / fully-drawn signal
    B-->>H: Timing JSON + trace từng iteration
~~~

Điều quan trọng: Macrobenchmark chạy **ngoài process của app được đo**, nhưng vẫn có overhead từ điều khiển/đo. Vì vậy cần so sánh **cùng kiểu đo** và cùng môi trường, không ghép chênh lệch giữa số measured bởi công cụ khác nhau thành phần trăm cải thiện.

## 6. Tạo build type benchmark gần release

Ví dụ ở **app/build.gradle.kts**:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            // Giữ signing và proguardFiles thực tế của project.
        }

        create("benchmark") {
            initWith(getByName("release"))

            // Ký cục bộ để cài trên device thử nghiệm.
            signingConfig = signingConfigs.getByName("debug")
            isDebuggable = false

            // Hữu ích khi các module thư viện
            // chỉ phát hành biến thể release.
            matchingFallbacks += listOf("release")
        }
    }
}
~~~

**Đây là đoạn tập trung vào build type**, không phải một build.gradle.kts đầy đủ. App phải có Kotlin/Android plugins, namespace, compileSdk, minSdk, dependencies, signing và ProGuard rules phù hợp. **Không tự thay release flags production chỉ để thử benchmark.** Nếu bản phát hành thực tế chưa bật minify/shrink, benchmark nên phản ánh chính bản đó; bật chúng một mình trong bản đo có thể làm kết quả đẹp hơn nhưng **không còn tương đồng**.

Dùng **debug signing** cho bản benchmark **không đồng nghĩa app là debug build**: biến thể benchmark vẫn có **isDebuggable=false**. Signing và app identifier ảnh hưởng cài đặt; nếu benchmark bị đổi applicationIdSuffix thì phải cập nhật **packageName** của test, target manifest và dữ liệu/lưu trữ thử nghiệm. Tốt nhất ghi **applicationId chính xác của APK được cài**.

### Manifest profileable cho target

Một cấu hình phổ biến trong manifest được merge vào target benchmark:

~~~xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <application>
        <profileable
            android:shell="true"
            tools:targetApi="29" />
    </application>
</manifest>
~~~

**profileable không giống debuggable**: cho phép profiling/trace bằng shell trong điều kiện được Android hỗ trợ, không biến app thành phiên gỡ lỗi đầy đủ. Hãy kiểm manifest merged của **biến thể benchmark thực tế**, không chỉ nhìn file XML riêng. AndroidX Benchmark có thể báo lỗi/warning nếu profileable thiếu hoặc app debuggable; xử lý nguyên nhân, **không tắt cảnh báo chỉ để lấy số**.

**Lưu ý phiên bản:** Tài liệu Macrobenchmark đề cập thành phần **ProfileInstaller** cần thiết với một số thao tác benchmark/profile compilation và tương thích AndroidX; chọn phiên bản theo hướng dẫn hiện hành cho version benchmark đang dùng. Không tự kéo dependency từ một version cũ chỉ để làm một codelab cũ build được.

## 7. Gradle cho module :macrobenchmark

Một khung Kotlin DSL minh họa (những giá trị in hoa cần thay bằng config dự án):

~~~kotlin
plugins {
    id("com.android.test")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.notes.macrobenchmark"
    compileSdk = COMPILE_SDK_OF_PROJECT

    defaultConfig {
        minSdk = MIN_SDK_SUPPORTED_BY_BENCHMARK
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }

    // Dự án thực cần nối tới app target.
    targetProjectPath = ":app"

    // Tên build type/variant phải khớp
    // cách project dựng target APK.
    buildTypes {
        create("benchmark") {
            isDebuggable = true // Chỉ test APK, không phải target.
            matchingFallbacks += listOf("release")
        }
    }
}

dependencies {
    implementation(
        "androidx.benchmark:benchmark-macro-junit4:VERSION"
    )
    implementation(
        "androidx.test.ext:junit:VERSION"
    )
    implementation(
        "androidx.test:runner:VERSION"
    )
    implementation(
        "androidx.test.uiautomator:uiautomator:VERSION"
    )
}
~~~

**Khung chỉ giải thích vai trò**, không được chép nguyên để chạy vì **COMPILE_SDK_OF_PROJECT**, **MIN_SDK_SUPPORTED_BY_BENCHMARK** và **VERSION** là placeholder. Các phiên bản Android Gradle Plugin/Benchmark plugin có thể cung cấp cấu hình build types và dependencies riêng; ưu tiên **module Benchmark template** của Android Studio và **version catalog** đang được kiểm chứng trong dự án. Trong module com.android.test, dependencies/binary được đóng gói vào test APK; đừng chép mặc định cách khai **androidTestImplementation** của app module mà không kiểm plugin này.

Có thể dùng **Baseline Profile Gradle Plugin** để tạo/nối profile và benchmark theo mẫu Android hiện tại, nhưng cần phân biệt: **sinh profile** là một workflow khác với **đo performance**. Nội dung file profile và bản app chứa profile phải được xác minh trước khi so sánh.

**Không đóng gói test APK hoặc test runner vào bản phát hành Google Play.** :macrobenchmark là module kiểm thử riêng; target APK được cài phải có đúng build variant đã định nghĩa.

## 8. Viết phép đo cold startup đầu tiên với StartupTimingMetric

Giả định target app đã được cài dưới applicationId **com.example.notes** và có một launcher Activity. Một bài đo trong **:macrobenchmark/src/androidTest**:

~~~kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
@LargeTest
class NotesColdStartupBenchmark {

    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStartupDefaultCompilation() {
        benchmarkRule.measureRepeated(
            packageName = "com.example.notes",
            metrics = listOf(
                StartupTimingMetric()
            ),
            compilationMode = CompilationMode.DEFAULT,
            startupMode = StartupMode.COLD,
            iterations = 10,
            setupBlock = {
                // Đưa launcher lên trước lần đo,
                // không bao gồm pressHome trong metric.
                pressHome()
            },
            measureBlock = {
                // Khởi chạy Activity launcher
                // và chờ startup theo Macrobenchmark API.
                startActivityAndWait()
            }
        )
    }
}
~~~

**Ý nghĩa từng tham số:**

| Tham số | Ý nghĩa thực tế |
|---|---|
| **packageName** | ApplicationId của **APK target**, không phải test module |
| **metrics** | Danh sách metric; StartupTimingMetric thu timing khởi động |
| **compilationMode** | Trạng thái biên dịch ART trước phép đo |
| **startupMode** | Cold/Warm/Hot được áp dụng cho lần launch |
| **iterations** | Số lần measureBlock thực hiện; 10 là ví dụ, không phải ngưỡng bắt buộc |
| **setupBlock** | Công việc mỗi iteration trước khi ghi metric |
| **measureBlock** | Tác vụ có thời gian được ghi nhận |
| **startActivityAndWait** | Phương thức MacrobenchmarkScope mở target Activity và chờ startup theo thư viện |

Code này dùng API có trong AndroidX Benchmark hiện hành; imports có thể cần điều chỉnh theo version. **Không tạo Notes Activity bên trong test APK** rồi đo nó: cần mở **target application**. Khi app có nhiều launcher/deep links, phải chỉ rõ intent để đo đúng startup route.

### Khi cần launch một màn hình qua Intent có kiểm soát

~~~kotlin
benchmarkRule.measureRepeated(
    packageName = "com.example.notes",
    metrics = listOf(StartupTimingMetric()),
    compilationMode = CompilationMode.DEFAULT,
    startupMode = StartupMode.COLD,
    iterations = 10,
    setupBlock = { pressHome() }
) {
    val intent = Intent(
        Intent.ACTION_MAIN
    ).apply {
        addCategory(Intent.CATEGORY_LAUNCHER)
        setPackage("com.example.notes")
    }

    // Chỉ dùng intent nếu nó resolve đúng
    // Activity mà app thực sự xuất bản.
    startActivityAndWait(intent)
}
~~~

Với project thực, kiểm intent đã resolve được **launcher Activity** và được export đúng. Nếu ứng dụng có deep link yêu cầu login hoặc màn hình khác, measurement sẽ khác; ghi tên route/intent rõ trong benchmark và báo cáo. **Không cho một lần đo chạy splash/login, lần khác chạy danh sách Notes đã đăng nhập** rồi gộp thành một phân bố.

### Tại sao phải đo nhiều iteration?

Ngay cả trên cùng thiết bị, startup time có nhiễu từ:

- Android scheduler và việc chuyển thread.
- CPU frequency/governor, nhiệt độ máy và throttling.
- Bộ nhớ/disk cache và IO trên thiết bị.
- Hoạt động hệ thống, notification, backup, Google Play services.
- Mạng và thời gian backend nếu màn đầu đợi network.
- Biến thiên ART/JIT, compilation mode, dữ liệu/caches.
- Animation/Activity launch behavior và state thiết bị.

Một lần đo duy nhất **không đủ để quyết định tối ưu**. Iterations=10 là điểm bắt đầu thuận tiện; tăng số lần và lặp lại **cả phiên chạy** khi kết quả có độ phân tán lớn, không dùng một minimum may mắn để tuyên bố cải thiện.

## 9. SetupBlock, measureBlock và ranh giới phép đo

Một sai lầm thường gặp là đặt quá nhiều thao tác có giá trị vào setupBlock để số startup trông đẹp hơn:

~~~kotlin
// SAI nếu báo cáo là đo trọn cold startup.
setupBlock = {
    startActivityAndWait()
    // App đã khởi động và render ở ngoài phép đo.
},
measureBlock = {
    // Chỉ chuyển về Activity đang sống,
    // rồi gọi đó là COLD.
}
~~~

Với StartupMode.COLD, Macrobenchmark có thể kill process giữa setup và measure; đoạn trên vừa khó hiểu vừa không tạo fixture có ý nghĩa. Hãy thiết kế tách biệt:

- **Trước phiên benchmark**: seed dữ liệu/account test qua một cơ chế có kiểm soát.
- **setupBlock**: chuẩn bị trạng thái ngắn, ví dụ pressHome, nhưng không làm thay nội dung đang muốn đo.
- **measureBlock**: **startActivityAndWait**, đúng hành động khởi động mục tiêu.
- **Sau mỗi lần đo**: thư viện thu metric và trace; không dùng thao tác sửa state làm lẫn nội dung đo.

**Ranh giới cần rõ:** Nếu báo cáo là “từ người dùng bấm launcher đến danh sách ghi chú sẵn sàng”, cần có đầy đủ TTID/TTFD và kiểm đúng Ready state. Nếu chỉ đo TTID, gọi tên là TTID; đừng nói đã đo thời gian user có thể edit note.

### Thao tác chờ nội dung không tự là TTFD

Với UI Automator có thể chờ một node như “Notes loaded” nhằm **kiểm flow sẵn sàng**, nhưng nếu không có reportFullyDrawn, Macrobenchmark không tự sinh ra TTFD chỉ vì test đợi node. Đừng tự lấy elapsedTime của thao tác UI Automator rồi trộn vào StartupTimingMetric mà không định nghĩa lại nguồn metric.

### Macrobenchmark không phải phép đo lực tải backend

App có thể fetch remote configuration, auth token hoặc sync queue. Nếu muốn **startup performance** của UI và local database, hãy kiểm network/remote state trước. Nếu muốn đo **startup trong điều kiện mất mạng hoặc server chậm**, tạo kịch bản riêng với tên và giả định cụ thể, không trộn vào baseline mặc định.

## 10. TTID và TTFD trong ứng dụng Compose + Room

Màn hình Notes có thể vẽ **loading skeleton** rất sớm, rồi Room phát danh sách ghi chú qua StateFlow:

~~~kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Ready(
        val notes: List<NoteItemUi>
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}

data class NoteItemUi(
    val id: String,
    val title: String
)
~~~

**Nhớ rằng danh sách trống cũng có thể là Ready**. Không dùng điều kiện “notes.size > 0” như bằng chứng duy nhất của fully drawn, vì tài khoản mới có thể hợp lệ với **0 ghi chú** và khi ấy app sẽ không bao giờ báo xong.

### Đánh dấu fully drawn đúng thời điểm

Trong Compose, có thể dùng **ReportDrawnWhen** từ AndroidX Activity Compose:

~~~kotlin
@Composable
fun NotesHomeScreen(
    state: NotesUiState
) {
    ReportDrawnWhen {
        state is NotesUiState.Ready ||
            state is NotesUiState.Error
    }

    when (state) {
        NotesUiState.Loading -> {
            CircularProgressIndicator()
        }

        is NotesUiState.Ready -> {
            NotesList(state.notes)
        }

        is NotesUiState.Error -> {
            ErrorMessage(state.message)
        }
    }
}
~~~

**Giới hạn có chủ ý:** xem Error là fully drawn là một **quyết định sản phẩm**, không phải mặc định kỹ thuật. Nếu Error là một trang lỗi hữu dụng với nút Retry và app vẫn có thể tiếp tục, có thể đánh dấu ready cho **startup-to-usable-error-screen**. Nếu mục tiêu đo là **danh sách ghi chú có thể tương tác**, loại Error khỏi điều kiện hoặc lập scenario khác và ghi rõ tiêu chí. Không gian lận bằng cách gọi reportFullyDrawn khi loading placeholder chỉ vừa xuất hiện.

Các API liên quan gồm:

- **Activity.reportFullyDrawn()**: báo đã sẵn sàng ở Android activity level.
- **ReportDrawn**: Composable có thể báo sẵn sàng ngay.
- **ReportDrawnWhen**: chỉ báo khi predicate đạt.
- **ReportDrawnAfter**: báo khi suspend work hoàn tất.

**Không vừa gọi reportFullyDrawn quá sớm trong Activity vừa dùng ReportDrawnWhen ở Composable** mà không hiểu quan hệ của FullyDrawnReporter. Chỉ nên có một định nghĩa rõ về điểm “đủ dùng”.

### Bài toán loading vô tận hoặc user chưa đăng nhập

Với tài khoản chưa đăng nhập, app có thể hiện màn login thay vì Notes. Nếu benchmark “startup sau khi login”, target cần được chuẩn bị **auth/session fixture hợp lệ**. Nếu app ở login screen, không gắn nó vào nhóm số startup của màn Notes đã có dữ liệu. Thời gian “chờ user nhập mật khẩu” không phải startup time và không nên được nhét vào TTFD.

### Không lấy server ACK làm điều kiện fully drawn

Trong mô hình offline-first, danh sách Notes đọc từ Room có thể sẵn sàng khi không có mạng. **WorkManager chờ đồng bộ trong nền** không được khiến fully drawn phải đợi server ACK (trừ khi sản phẩm thật sự không dùng được trước ACK). App nên đo khi người dùng đã **xem/mở/sửa ghi chú được**, không tự trói mốc vào một background task không cần thiết.

## 11. Khác biệt compile mode quan trọng ngang startup mode

**StartupMode** quyết định điều kiện process/Activity; **CompilationMode** quyết định trạng thái **ART pre-compilation/JIT**. Hai trục phải mô tả riêng.

| CompilationMode | Mô tả | Lưu ý khi so sánh |
|---|---|---|
| **DEFAULT** | Trạng thái mặc định theo AndroidX/platform; có thể dùng Baseline Profile nếu sẵn có | Thuận tiện cho baseline gần thực tế; cần kiểm profile thực |
| **None()** | Không precompile, đặt lại trạng thái compilation thích hợp; JIT vẫn có thể xảy ra khi chạy | Mô phỏng tình trạng không có AOT tối ưu, không phải “tắt mọi compiler” |
| **Partial(...)** | AOT một phần dựa Baseline Profile và/hoặc warmup | Cần ghi rõ profile mode/warmup |
| **Full()** | AOT toàn bộ method khi nền tảng hỗ trợ | Có thể không đại diện user thực, đôi khi còn chậm do code size |
| **Ignore** | Không điều khiển compilation state ở đầu benchmark | Chỉ dùng khi tự quản lý trạng thái/kiểm soát rõ |

**Không kết luận:** “Partial nhanh hơn None nên app release mới tối ưu 20% nhờ thay đổi UI” nếu hai lần chạy **khác compilation mode**. Kết quả đó chứng minh **tác động của trạng thái compiler/Profile**, không phân lập thay đổi UI.

### Tạo hai phép đo để lượng hóa Baseline Profile

~~~kotlin
@RunWith(AndroidJUnit4::class)
@LargeTest
class NotesBaselineProfileComparison {

    @get:Rule
    val rule = MacrobenchmarkRule()

    @Test
    fun coldWithoutAot() =
        coldStartup(CompilationMode.None())

    @Test
    fun coldWithRequiredBaselineProfile() =
        coldStartup(
            CompilationMode.Partial(
                baselineProfileMode =
                    BaselineProfileMode.Require
            )
        )

    private fun coldStartup(
        mode: CompilationMode
    ) {
        rule.measureRepeated(
            packageName = "com.example.notes",
            metrics = listOf(StartupTimingMetric()),
            startupMode = StartupMode.COLD,
            compilationMode = mode,
            iterations = 10,
            setupBlock = {
                pressHome()
            },
            measureBlock = {
                startActivityAndWait()
            }
        )
    }
}
~~~

**Imports cần thêm:** CompilationMode, BaselineProfileMode, StartupMode, StartupTimingMetric, MacrobenchmarkRule, AndroidJUnit4/JUnit. **Require** là chọn lựa có ý nghĩa: nếu build không có Baseline Profile hợp lệ/không thể áp dụng, phép đo có thể thất bại thay vì âm thầm chuyển về “không profile”. Với phiên bản AndroidX khác, kiểm đúng tên enum/API theo library đang sử dụng.

**Chỉ so sánh này khi hai bài dùng cùng target APK, device, OS, dữ liệu, kịch bản, cùng số lần và trạng thái phụ**. Khác biệt được đo là hiệu ứng profile/compiler, **không mặc nhiên là phần trăm cải thiện của một commit code**.

### Baseline Profile đã có trong APK thật chưa?

Đừng chỉ thấy file baseline-prof.txt ở nguồn rồi khẳng định APK benchmark đã chứa và ART đã áp dụng:

1. Xác nhận profile được sinh từ đúng đường startup quan trọng.
2. Kiểm phiên bản/profile được đóng gói vào artifact target.
3. Kiểm **ProfileInstaller hoặc pipeline install** hoạt động theo Android API/distribution mode của dự án.
4. Dùng Require/benchmark/trace để xác minh khả năng áp dụng.
5. Khi đo app phát hành qua Google Play, ghi nhận chênh lệch giữa **lab installation** và **Play Cloud Profile / store installation** nếu có.
6. So sánh dưới cùng điều kiện; không thay source, compiler hoặc thư viện giữa hai lần đo trừ biến muốn nghiên cứu.

**Tạo Baseline Profile không đồng nghĩa đo startup**. Generator profile thực thi những đường code để thu phương thức/hot paths; Macrobenchmark sau đó **đo** tác động trên artifact tương ứng. Hai workflow có thể dùng một dự án/module tooling nhưng kết quả và tiêu chí nghiệm thu khác nhau.

## 12. Android 14+ và việc duy trì trạng thái dữ liệu khi benchmark

Tài liệu AndroidX Macrobenchmark lưu ý: việc reset trạng thái compilation cho mỗi run trên **Android trước 14** có thể đòi **cài lại APK**, khiến **app state bị mất** hoặc không giữ như thiết kế. Vì vậy nếu cần **user đã login + Room có 500 notes**, ưu tiên **thiết bị Android 14 (API 34) trở lên** để duy trì state phù hợp trong quá trình chạy compilation-controlled benchmark.

Với API cũ:

- Không tự coi việc cài lại target là “một iteration cold startup tương đương”.
- Kiểm xem login token, Room và DataStore còn sau reset/reinstall hay không.
- Cân nhắc điều khiển compilation bên ngoài và dùng **CompilationMode.Ignore** **khi hiểu rõ** tác động và ghi chép trạng thái compiler.
- Hoặc dựng fixture mới có kiểm soát cho mỗi run, nhưng phải phân biệt chi phí seed và trạng thái cache.
- Nếu benchmark tự vào màn login giữa chừng, **fail phép đo**, không cộng các số đó vào median của Notes home startup.

**Không đổi API 34 sang API 33 chỉ vì “cùng là cold startup”** rồi so absolute ms; hệ thống, ART và quản lý state khác nhau.

## 13. Warm/hot startup là phép đo riêng

Sau khi đã có cold baseline, có thể thêm warm/hot benchmarks để phản ánh người dùng chuyển app:

~~~kotlin
private fun measureStartup(
    mode: StartupMode
) {
    benchmarkRule.measureRepeated(
        packageName = "com.example.notes",
        metrics = listOf(StartupTimingMetric()),
        compilationMode = CompilationMode.DEFAULT,
        startupMode = mode,
        iterations = 10,
        setupBlock = {
            pressHome()
        },
        measureBlock = {
            startActivityAndWait()
        }
    )
}

@Test
fun warmStartup() = measureStartup(
    StartupMode.WARM
)

@Test
fun hotStartup() = measureStartup(
    StartupMode.HOT
)
~~~

Đây là **các method đặt trong cùng class có benchmarkRule**. Với từng mode, AndroidX điều khiển cách process/Activity được tái sử dụng. Đừng gọi COLD measurement “warm” chỉ vì đã chạy qua iteration thứ hai; COLD kill process, còn warm/hot được chuẩn hóa theo mode của thư viện.

### Điều kiện đo cần phân biệt

- **Cold**: bộc lộ chi phí Application/ContentProvider, Room init và Compose first frame.
- **Warm**: giảm hoặc bỏ phần process init, nhưng Activity/UI initialization có thể vẫn lớn.
- **Hot**: phần lớn chi phí chuyển foreground, rất khác cold.
- **Back navigation** từ editor tới list không tự là một app startup; có thể cần benchmark navigation/FrameTimingMetric khác.
- **Resume app sau vài giờ** có thể là cold/warm/hot tùy Android đã kill process hay chưa; không tự gắn mọi resume vào cùng mode.

Báo cáo nên có **bảng riêng cho từng mode**; không trộn 10 cold + 10 hot thành 20 mẫu rồi tính một median “startup chung”.

## 14. Chuẩn bị dữ liệu Notes để kết quả có ý nghĩa

Nếu app mở một danh sách ghi chú, thời gian startup phụ thuộc **số lượng note, account state, attachment/cache, Room schema, pending WorkManager**. Không thể lấy số từ “database trống” rồi dùng nó làm bằng chứng rằng người dùng có 20.000 notes cũng mở nhanh.

Một fixture thử nghiệm được định nghĩa trước:

| Trường | Giá trị của kịch bản R1 |
|---|---|
| App | com.example.notes, build benchmark release-like |
| Tài khoản | **test-user-A** (giả, không dùng production) |
| Workspace | **workspace-A** |
| Ghi chú hiện có | **500** rows trong Room |
| Ghi chú bị soft-delete | **20** rows, tách khỏi 500 visible |
| Outbox chưa ACK | **10** operations |
| Attachments | 5 ảnh giả đã cache (không chứa EXIF vị trí thật) |
| Đường mở app | MAIN/LAUNCHER → Notes Home |
| Network | Có mạng nhưng **không chờ sync** để fully drawn |
| Đồng bộ | Worker có thể pending, **không đợi server ACK** |
| UI Ready | Room phát xong dữ liệu màn đầu và có thể chọn note |
| Compilation | DEFAULT, ghi Baseline Profile status |
| Mode | COLD |
| Iterations | 10 đo theo cùng fixture |

**Tổng rows theo dữ kiện này là 520** nếu tính cả soft-deleted 20, nhưng số visible là **500**. Không cộng 10 outbox thành 530 notes vì outbox là bảng riêng. Dùng số lượng rõ để người khác có thể tái hiện cùng workload.

### Cần seed dữ liệu ở đâu?

- Có thể có **test-only setup** chạy trước benchmark để ghi dữ liệu local bằng API/DAO chuyên cho fixture, với quyền giới hạn.
- Hoặc chạy app một lần trong một bước chuẩn bị ngoài vùng đo, nhưng phải biết **COLD kill process giữa setup/measure** và compilation có thể cài lại trên API cũ.
- Có thể dùng bản target benchmark với dữ liệu preloaded giả, nhưng **đừng ship fixture trong release**.
- Không dùng **Room destructive migration** hoặc xóa sạch data mỗi iteration nếu scenario đo user returning với dữ liệu.
- Không chạy WorkManager thực với backend không ổn định trong lúc đang đo, trừ khi đó là **một bài đo riêng cho workload background**.

**Mọi cách seed có trade-off:** nếu thêm test-only API làm target khác release, ghi rõ khác biệt và đảm bảo nó **không nằm trên critical startup path**. Với mục tiêu đo artifact gần phát hành, cân nhắc seed thông qua quy trình cài test, không sửa behavior runtime production.

### Test Ready state phải hợp lý

Nếu Notes cho phép thao tác offline, khi Room query xong và Compose có danh sách, đó có thể là Ready, dù WorkManager vẫn đang Pending. **Không kéo TTFD tới lúc sync server hoàn tất** nếu user có thể sử dụng app trước đó; nhưng cũng không đánh dấu Ready khi chưa có navigation/editor action.

## 15. Các kịch bản không được trộn trong một phân bố

| Ký hiệu | Kịch bản | Bản chất |
|---|---|---|
| **R0** | Người dùng mới, chưa đăng nhập | Mở onboarding/login |
| **R1** | A đăng nhập, Room có 500 notes, mạng ổn định | Returning cold startup |
| **R2** | A đăng nhập, Room có 500 notes, airplane mode | Offline cold startup |
| **R3** | A đăng nhập, Room 20.000 notes | Large dataset cold startup |
| **R4** | A có 10 outbox ops đang xử lý | Startup dưới background load |
| **R5** | A mở từ notification/deep link tới note-42 | Entry route khác launcher |
| **R6** | A nâng cấp app từ DB version cũ | First start sau migration |
| **R7** | A có Baseline Profile so với None | Compiler intervention, cùng state |

**Mỗi dòng là một kịch bản độc lập**, có fixture riêng. R1 không tự bao gồm airplane mode R2, không nhận large dataset R3, không giữ migration R6. Nếu muốn so sánh hai phiên bản code, **lặp lại cùng một kịch bản** trên cả hai bản.

Các câu hỏi nên thống nhất trước khi đo:

1. Người dùng **mới hay trở lại**?
2. App **login trước** hay mở màn xác thực?
3. Room có bao nhiêu notes, outbox, attachments?
4. Màn đầu **loading, list, login, error**?
5. Thiết bị có mạng hay offline? Có remote flags thay đổi được không?
6. TTFD là khi nào, nhất quán giữa A/B?
7. StartupMode và CompilationMode là gì?
8. Benchmark target APK ở commit/build nào?
9. Có giới hạn API/OS/điện thoại nào đang kiểm?
10. Trong phép đo có WorkManager/service/analytics nào chạy nền?

## 16. Chọn thiết bị và trạng thái hệ thống để giảm nhiễu

Android khuyến nghị **thiết bị vật lý** cho số liệu Macrobenchmark đại diện hiệu năng người dùng. Emulator chạy chung tài nguyên CPU/RAM/disk với host và có overhead mô phỏng, nên **con số milliseconds từ emulator không đủ để đặt performance gate phát hành**. Emulator vẫn hữu ích để **smoke test cấu hình benchmark chạy được** và kiểm đường đi Activity.

### Setup thiết bị thử nghiệm

| Thành phần | Yêu cầu |
|---|---|
| Device | Ghi model, SoC, RAM, OS/API và build fingerprint |
| Nguồn | Pin ở mức ổn định, tránh chế độ tiết kiệm pin và sắp hết pin |
| Nhiệt | Thiết bị nguội ở trạng thái tương đương, theo dõi thermal throttling |
| Màn hình | Độ phân giải/density/refresh rate được ghi; không đổi giữa hai bản |
| Animation | Giữ cấu hình nhất quán (không “tắt hết” tùy tiện chỉ ở bản mới) |
| Network | Cùng Wi-Fi/offline profile và backend fixture |
| App state | Cùng account, Room records, flags, outbox |
| Process | Dùng StartupMode rõ ràng, không chỉ bấm Force stop bằng tay |
| Compilation | Cùng CompilationMode/Baseline Profile state |
| Background | Giảm jobs hệ thống gây nhiễu, không root/sửa OS mù |
| Test tooling | Cùng version benchmark library/AGP/Test runner khi so A/B |

**Không sử dụng benchmark khi đang bật debugger, profiler sampling nặng khác, screen recorder tiêu tốn CPU hoặc stress test thiết bị khác** để so với baseline bình thường. Perfetto tracing của Macrobenchmark có overhead riêng nhưng nằm trong cùng phương pháp đo; không ghép kết quả với phép đo một công cụ khác mà không hiệu chuẩn.

### Có nên bật chế độ máy bay?

Nếu app startup **không cần network**, một phép đo offline có thể cô lập biến dao động backend và kiểm offline-first. Nhưng **đó là kịch bản R2**; không âm thầm đổi từ R1 sang R2 giữa hai bản. Nếu WorkManager sync hoặc auth network ảnh hưởng startup, cần đo cả tình huống thực tế và tách từng biến khi chẩn đoán.

### Nhiệt độ làm sai kết luận

Sau nhiều lần chạy, CPU có thể giảm xung do nhiệt. Ví dụ bản B được đo **sau** bản A khi máy nóng hơn, median B cao hơn dù code B không chậm. Nên:

- Cho máy về trạng thái nhiệt ổn định theo quy trình lab.
- Đảo thứ tự đo A/B qua nhiều phiên, hoặc **A–B–B–A** khi phù hợp.
- Ghi thứ tự, thời điểm, dữ liệu và thermal status nếu có.
- Không xóa run “xấu” chỉ vì nó bất lợi; điều tra nguyên nhân, ghi loại mẫu nếu có tiêu chí loại trước.

**Số liệu benchmark có phương sai**; đó là đặc điểm của đo hiệu năng, không phải lỗi mà có thể sửa bằng lệnh assertEquals với một mili-giây cố định.

## 17. Chạy Macrobenchmark và lưu đầy đủ artifacts

Nếu module được cấu hình theo Benchmark template và thiết bị đã kết nối, ví dụ chạy bằng Gradle:

~~~bash
# Linux/macOS, tại thư mục project
./gradlew :macrobenchmark:connectedCheck

# Chỉ một method cụ thể trong module test:
./gradlew :macrobenchmark:connectedCheck \
  -P android.testInstrumentationRunnerArguments.class=com.example.notes.macrobenchmark.NotesColdStartupBenchmark#coldStartupDefaultCompilation
~~~

Trong Windows PowerShell:

~~~powershell
.\gradlew.bat :macrobenchmark:connectedCheck
~~~

**Các lệnh chỉ là ví dụ để học, không phải lệnh đã chạy.** Tên module/build variant/test class phải khớp project thực. Android Studio cũng cho phép chạy benchmark từ **gutter** của method/class trong test file. Tên Gradle task có thể khác với cấu hình plugin/variant hoặc AGP của bạn; kiểm danh sách task do module hiện có tạo ra.

**Trước khi chạy:**

1. Cài **đúng target benchmark APK** chứ không phải debug APK cũ.
2. Kiểm applicationId **com.example.notes** tồn tại.
3. Cài/đảm bảo test APK của module macrobenchmark.
4. Kiểm **non-debuggable** và **profileable**, không bỏ qua warnings.
5. Kiểm login/Room fixture ở thiết bị và app mở đúng route.
6. Kiểm Battery Saver, nhiệt, nguồn, OS và network theo kịch bản.
7. Đặt tên **run/build/commit/device/scenario** trong hệ thống lưu báo cáo.

### Kết quả thu được

Macrobenchmark thường cung cấp:

- Thống kê metric trong **Android Studio Test Results/Benchmark output**.
- **JSON benchmarkData** có samples của từng metric và metadata môi trường.
- **Perfetto/System Trace cho từng iteration** giúp tìm nguyên nhân.
- Thông tin build/device trong các artifacts theo version/library.
- Test pass/fail nếu app không mở được hoặc cấu hình benchmark không hợp lệ.

Khi chạy qua Gradle/connected tests, artifacts có thể được **copy tự động về thư mục build outputs trên host**; ví dụ đường dẫn theo tài liệu:

~~~text
macrobenchmark/build/outputs/
  connected_android_test_additional_output/
    debugAndroidTest/
      connected/
        <device>/
          ...-benchmarkData.json
          ...-iter-0.perfetto-trace
~~~

**Đường dẫn trên là cấu trúc gợi ý**, không phải lời cam kết mọi version xuất cùng tên hoặc cùng thư mục. Tham chiếu output/report từ chính Gradle/Android Studio; một số cấu hình sử dụng module-level build outputs khác nhau. Nếu chạy trực tiếp bằng adb, có thể phải **adb pull** JSON và trace theo đường dẫn thư viện in trong Logcat.

**Không chỉ chụp một ảnh console “median=xxx ms”.** Giữ **toàn bộ JSON samples, traces, commit SHA/app version, OS/API, device model, compilation/startup modes và mô tả fixture**. Nếu không giữ trace, khi có regression khó truy nguyên.

## 18. Đọc JSON và không nhầm đơn vị, số mẫu

Một ví dụ rút gọn **giả lập** theo cấu trúc báo cáo benchmark, chỉ nhằm minh họa:

~~~json
{
  "context": {
    "build": {
      "brand": "example",
      "model": "ReferencePhone",
      "version": {
        "sdk": 35
      }
    }
  },
  "benchmarks": [
    {
      "name": "coldStartupDefaultCompilation",
      "metrics": {
        "timeToInitialDisplayMs": {
          "minimum": 410,
          "median": 445.5,
          "maximum": 510,
          "runs": [
            410, 425, 431, 439, 442,
            449, 458, 469, 485, 510
          ]
        }
      },
      "repeatIterations": 10
    }
  ]
}
~~~

**Đây là JSON minh họa, không phải file thực vừa xuất từ Macrobenchmark.** Cấu trúc và trường metrics có thể thay theo version AndroidX; không viết parser cứng rồi giả mọi field đều hiện diện. Nếu chưa có **timeToFullDisplayMs**, trước tiên kiểm **reportFullyDrawn** và kịch bản, không tự gán TTFD bằng TTID.

### Chọn metric đúng

**timeToInitialDisplayMs** và **timeToFullDisplayMs** đều có đơn vị **milliseconds** trong metric name. Perfetto timeline thường dùng nanoseconds/microseconds nội bộ; khi so numbers cần **đổi đơn vị**. Ví dụ 450 ms = 0,45 giây; không đổi 450ms thành 450 giây.

### Số lần đo

Các giá trị trong **runs** là sample đo trong cùng một benchmark method/scenario. Iteration tổng có thể nhiều hơn số được khai báo vì thư viện phải **warm up compilation mode**. Nếu benchmark fail ở iteration thứ 7, không giả kết quả 6 iteration bằng một phiên hoàn chỉnh 10 mẫu.

## 19. Cách đọc median, p90 và biến động

Giả sử lần đo R1 COLD/DEFAULT có 10 giá trị **TTID (ms)** đã sắp tăng:

~~~text
410, 425, 431, 439, 442,
449, 458, 469, 485, 510
~~~

- **Min = 410 ms.**
- **Max = 510 ms.**
- **Median = (442 + 449) / 2 = 445,5 ms** vì 10 giá trị là số chẵn.
- **p90 nearest-rank = phần tử thứ ceil(0,9 × 10) = thứ 9 = 485 ms.**
- **Range = 510 − 410 = 100 ms.**

**p90 không có duy nhất một công thức nội suy cho bộ mẫu nhỏ**. Nếu công cụ dùng percentiles theo cách khác, p90 có thể khác; báo cáo cần ghi **phương pháp nearest-rank** của ví dụ và tránh tuyên bố JSON AndroidX tự chứa đúng con số p90 ấy. Với 10 mẫu, p90 rất nhạy một hai run; cho quyết định nghiêm túc cần thêm mẫu và lặp lại phiên đo.

### Tại sao không lấy minimum làm “thời gian khởi động”?

Min thường thể hiện trường hợp may mắn, ít nhiễu. Một người dùng có thể thấy độ trễ ở median hoặc đuôi phân phối. **Median** bền vững hơn với outliers, còn **p90/p95** giúp nhìn trải nghiệm chậm hơn (nhưng cần cỡ mẫu đủ và phương pháp nhất quán).

**Một chênh lệch vài mili-giây** trên nền 450ms có thể nằm trong biến động thiết bị, không nên tự gọi regression. Xem nhiều phiên, percentile, confidence/noise và trace trước khi quyết định.

## 20. So sánh A/B: cùng kịch bản, chỉ đổi một biến

Giả sử cả hai bản A và B:

- Cùng thiết bị, Android API 35, cùng thermal/network conditions.
- Cùng **R1 returning user, 500 notes**, COLD/DEFAULT, 10 measured iterations.
- Không thay phiên bản AndroidX Macrobenchmark.
- A là commit cũ; B là commit mới chỉ thay **lazy initialization của một SDK**.
- TTID samples được tạo cho bài tập; **không phải số đo sản phẩm**.

| Lần | Bản A (ms) | Bản B (ms) |
|---:|---:|---:|
| 1 | 500 | 410 |
| 2 | 515 | 425 |
| 3 | 522 | 431 |
| 4 | 530 | 439 |
| 5 | 540 | 442 |
| 6 | 548 | 449 |
| 7 | 555 | 458 |
| 8 | 568 | 469 |
| 9 | 580 | 485 |
| 10 | 620 | 510 |

**Tính median:**

~~~text
A median = (540 + 548) / 2 = 544,0 ms
B median = (442 + 449) / 2 = 445,5 ms

Cải thiện tuyệt đối = 544,0 − 445,5 = 98,5 ms

Cải thiện tương đối (so với A)
= 98,5 / 544,0 × 100%
≈ 18,11%
~~~

**p90 nearest-rank với 10 mẫu:** A = 580 ms, B = 485 ms. Chênh lệch p90 = **95 ms**, phần trăm cải thiện p90 = **95 / 580 × 100% ≈ 16,38%**.

Kết quả này minh họa một phép tính đúng; **không có nghĩa đã chứng minh tối ưu code thực sự đạt 18,11%**. Trong lab thực tế phải lặp lại các phiên đo, kiểm trace và xác nhận không có khác biệt fixture/thermal/compilation.

### So sánh compiler khác so sánh commit

Giả sử bản **A ở None()** nhưng bản **B ở Partial(Require)**. Dù B nhanh hơn, bạn không thể quy tất cả 98,5 ms cho **lazy SDK init**: đã thay **hai biến**. Phải làm factorial design riêng hoặc đo **cùng CompilationMode** để cô lập code change.

### So sánh TTID và TTFD

Một thay đổi có thể rút TTID từ 544 còn 445ms nhưng khiến danh sách Room được load muộn hơn, làm TTFD tăng. Khi đó nói “startup UX cải thiện” mà không kèm TTFD là thiếu. Tối ưu thực sự cần xem **TTID, TTFD và khả năng dùng được của màn hình**, nhất là offline-first app có loading screen.

## 21. Phân tích Perfetto: biến con số thành nguyên nhân

Một câu hỏi từ JSON: **vì sao bản A có TTID median 544ms?** Trace giúp nhìn timeline trước khung hình đầu, không đoán chỉ từ onCreate.

### Mở trace

1. Chạy Macrobenchmark và giữ trace file của **iteration nhanh, gần median, chậm**.
2. Mở trace từ link trong Android Studio Test Results hoặc mở file Perfetto trong Android Studio/Perfetto UI.
3. Chọn process **com.example.notes**, thread **main**, RenderThread và worker/background threads liên quan.
4. Xem vùng Android app startup: process start → Application/providers → Activity → first frame.
5. So sánh với trace cùng kịch bản của bản B, tìm **thay đổi slice và critical path**.
6. Ghi giả thuyết có bằng chứng, không chỉ “Room chậm” hoặc “Compose chậm”.

### Những vị trí đáng chú ý trong startup của Notes

| Dấu hiệu trace | Giả thuyết | Bước kiểm tiếp |
|---|---|---|
| Application.onCreate dài | SDK init nặng trên main | Trace SDK init riêng, cân nhắc lazy |
| ContentProvider init trước Activity | WorkManager/App Startup provider | Kiểm auto-init/cấu hình không cần thiết |
| Main thread disk read | Mở Room/đọc prefs đồng bộ | Xác định IO, thread, schema/queries |
| Binder calls dài | Gọi dịch vụ hệ thống nhiều lần | Kiểm API/lifecycle, tránh gọi lặp |
| Compose first composition/layout chậm | Cây UI lớn, tính toán trong composition | Profile recomposition, defer phần chưa cần |
| Choreographer#doFrame bất thường | Công việc trên UI thread/first frame | Kiểm main-thread slices |
| RenderThread/GPU chậm | Vẽ/bitmap/rendering nặng | Kiểm ảnh/tài nguyên/layer |
| CPU thread pool tranh chấp | Quá nhiều tác vụ nền lúc startup | Điều phối concurrency |
| Room query/Flow phát nhiều | Query dư, index chưa phù hợp, collect lặp | DAO tests, query plan, state mapping |
| Worker/network kéo dài critical path | Có await nhầm sync ở startup | Tách state local và background sync |
| Dex/class loading nhiều | DEX layout/profile/khởi tạo sớm | Đo tác động Baseline Profiles |

**Một slice dài không tự chứng minh nó nằm trên critical path của first frame.** Nếu một tác vụ dài chạy ở thread nền và không chặn main hoặc điều kiện ready, nó có thể không làm TTID tăng. Xem dependencies, blocking/waiting và thời điểm tương tác thật.

### Tracing thủ công bằng androidx.tracing

Một chỗ có giả thuyết rõ (ví dụ xây index note list) có thể thêm trace section ngắn:

~~~kotlin
import androidx.tracing.trace

fun buildVisibleNotes(
    notes: List<NoteEntity>
): List<NoteItemUi> =
    trace("Notes/BuildVisibleList") {
        notes
            .asSequence()
            .filterNot { it.deleted }
            .map {
                NoteItemUi(
                    id = it.noteId,
                    title = it.title
                )
            }
            .toList()
    }
~~~

**Đoạn này minh họa trace marker, không có ý định chuyển toàn bộ Room query sang một vòng filter client-side trong production.** Nếu DAO đã lọc đúng bằng SQL, đừng lấy hết 20.000 note ra RAM rồi lọc chỉ để code trùng mẫu.

Dùng trace section **ngắn, tên ổn định, không chứa user ID/token/title note**. Đừng biến tracing thành log nội dung cá nhân; không trace data nhạy cảm, và không thêm hàng nghìn marker làm chính trace nặng hơn.

### Tracing trước và sau tối ưu

Một quy trình có kiểm chứng:

~~~text
Benchmark A: median 544 ms
  ↓
Perfetto: 85–120 ms SDK initialization trên main
  ↓
Giả thuyết: trì hoãn SDK không cần để first frame
  ↓
Sửa code nhưng giữ hành vi bảo mật/analytics cần thiết
  ↓
Benchmark B: median 445,5 ms (minh họa)
  ↓
Trace B: SDK init không còn trên first-frame critical path
  ↓
Kiểm TTID/TTFD, Crash, Notes correctness và background behavior
~~~

**Không loại bỏ initialization quan trọng về bảo mật, đăng nhập, migrations hoặc dữ liệu chỉ vì muốn TTID đẹp.** Nếu trì hoãn WorkManager làm mất đồng bộ hoặc trì hoãn Room khiến UI ready sai, bài benchmark không được coi là tối ưu thành công.

## 22. Hướng tối ưu theo critical path, không theo cảm giác

Sau khi đo và đọc trace, hãy xử lý **phần nằm trên đường tới first frame hoặc fully drawn**, bắt đầu từ các tác nhân có độ trễ và rủi ro cao. Với app Notes có Kotlin/Compose/Room/WorkManager, các hướng đáng khảo sát là:

### Application và dependency initialization

- **Lazy initialize** những SDK chỉ cần khi user mở một tính năng cụ thể.
- Kiểm các **ContentProvider/App Startup initializers** tự khởi tạo trước Activity, tránh trùng initializer hoặc khởi tạo sớm thành phần không dùng trên màn đầu.
- Hạn chế IO, đồng bộ hóa dài hoặc network call trên **main thread**.
- Dùng DI đúng mức, không xây toàn bộ object graph cho các màn chưa cần.
- Không tự động đăng ký nhiều observer/collector trong Application nếu chỉ cần khi vào màn.
- **Không trì hoãn** security initialization cần thiết để tránh mở note trái quyền hoặc ghi log nhạy cảm.

**Đừng nhầm “chuyển IO sang background” với “không tốn CPU/IO”**: nó vẫn có thể tranh chấp tài nguyên, và nếu UI await kết quả thì TTFD vẫn chậm. Đo sau khi thay đổi, kiểm dữ liệu/permission vẫn đúng.

### Room và dữ liệu khởi động

- Nếu màn đầu chỉ hiển thị 20 ghi chú gần đây, đừng mở một query trả **toàn bộ 20.000 notes** rồi sort trong Kotlin.
- Kiểm query, index và projection cần cho danh sách.
- Dùng **Paging** nếu dataset lớn và UX phù hợp, nhưng phải đo first page ready và trạng thái loading.
- Không ép Room migration hoặc FTS rebuild mỗi lần mở app; migration nên xảy ra khi nâng version và được test riêng.
- Không chạy query trên main thread rồi coi nhanh trên thiết bị dev là đủ.
- Nếu dùng Flow/StateFlow từ Room, tránh map dữ liệu quá nặng nhiều lần ngay trước first composition.

**Đúng nghiệp vụ là bắt buộc:** không bỏ account/workspace WHERE chỉ để query nhanh hơn; không giảm chuẩn bảo mật để làm metric đẹp. Mọi thay đổi DAO cần unit/instrumentation tests và benchmark lại với cùng số ghi chú.

### Compose first frame và màn splash

- Màn đầu có thể render **khung xương hữu ích** sớm, nhưng phải ghi rõ TTID vs TTFD và không giả vờ skeleton đã fully ready.
- Tránh tính toán phức tạp trong Composable body, object allocations hoặc query DB khi recomposition.
- Dùng remember/derivedStateOf theo nhu cầu để tránh recompositions dư; không gắn nhớ/caching bừa khiến UI stale.
- Không compose toàn bộ danh sách bằng Column cho hàng nghìn notes; dùng LazyColumn/Paging.
- Trì hoãn render/khởi tạo nội dung phụ không cần thiết trên màn đầu.
- Đo cả **FrameTimingMetric** khi lo ngại khởi động xong rồi cuộn jank; StartupTimingMetric không phản ánh toàn bộ smoothness.

**SplashScreen** có thể che chờ đợi để tạo cảm giác mượt nhưng không làm công việc sớm hơn. Nếu splash kéo dài sau TTID hoặc TTFD được báo sai, metric có thể đánh lừa người phân tích. Khai báo splash policy riêng và quan sát UX.

### WorkManager và đồng bộ offline

Một startup thường không cần chờ upload outbox:

~~~mermaid
flowchart TD
    A["Start Notes app"] --> B["Room opens / reads visible notes"]
    B --> C["Compose shows usable list"]
    C --> D["reportFullyDrawn"]
    A --> E["WorkManager scheduled when eligible"]
    E --> F["Network sync in background"]
    F --> G["Room updates sync status"]
    G --> C
~~~

Sơ đồ nói về **tổ chức trách nhiệm**, không bảo đảm WorkManager chạy đồng thời đúng thời điểm hay không chiếm CPU. Nếu Worker được enqueue/start khi Activity vừa mở, background CPU/IO có thể tranh chấp và làm TTID tăng; đo kịch bản **worker inactive** và **worker active** riêng để biết mức ảnh hưởng.

**Không tắt hoàn toàn WorkManager trong bản benchmark mà vẫn tuyên bố “đây là startup release thực tế”.** Nếu tách biến để chẩn đoán, đánh dấu là **experimental condition**. Kết quả phát hành phải đo lại với behavior production hoặc một trạng thái user thực tế có thể gặp.

### Baseline Profile

Nếu trace cho thấy class loading/JIT chiếm startup, **Baseline Profile** có thể là một cách cải thiện, nhất là Android 7+ với profile-guided AOT. Nhưng cần:

1. Profile đi qua đúng Notes startup code path.
2. Profile đúng app version và được package/install hợp lệ.
3. Compare **None vs Partial(Require)** trên cùng artifact/fixture.
4. Kiểm extra overhead/profile generation không được lẫn vào measured startup.
5. Đo thêm TTID/TTFD và các device tiers.
6. Không kỳ vọng profile giải quyết network I/O hoặc disk migration nặng.

**Optimization phải được đo lại**: một thay đổi tăng TTID nhưng giảm TTFD hoặc ngược lại cần giải thích trade-off, không chỉ chọn metric có vẻ đẹp nhất.

## 23. Macrobenchmark ở lab và số liệu thực từ Google Play

Macrobenchmark có giá trị lớn vì bạn kiểm **một kịch bản lặp lại được**, dùng trace để tìm nguyên nhân và so các commit. Nhưng nó không phải toàn bộ trải nghiệm của hàng triệu thiết bị:

| Lab Macrobenchmark | Thông tin thực tế ngoài sản phẩm |
|---|---|
| Một vài device được kiểm soát | Nhiều SoC, RAM, vendor/OEM, OS |
| Fixture cố định, account test | User có lịch sử data rất khác nhau |
| StartupMode định nghĩa rõ | Android quyết định process survive/kill |
| CompilationMode do test đặt | ART/profile theo cài đặt và lịch sử dùng |
| Mạng có kiểm soát | Mạng thực biến thiên, offline bất ngờ |
| JSON + Perfetto per iteration | Android vitals/Play Console tổng hợp hành vi quy mô lớn |
| Rất tốt cho root cause | Tốt hơn khi xác định vấn đề phổ biến |

**Android vitals/Play Console** có thể giúp quan sát startup trải nghiệm thực tế sau phát hành (tùy metric và dữ liệu có sẵn), nhưng không cung cấp toàn bộ trace của một phiên cụ thể như Macrobenchmark. Không so trực tiếp **median lab 445ms** với một percentile Play Console khác định nghĩa rồi tự khẳng định lỗi.

### “Release-like” không phải gói Play cuối cùng

Bản benchmark có thể dùng debug signing, cài cục bộ và bật profileable. Gói Google Play có thể được phân phối dưới dạng **AAB/split APKs**, với optimizations/ART/cloud profiles khác. Vì thế:

- Dùng benchmark để **so code changes có kiểm soát**.
- Đảm bảo variant gần release về R8/resources/dependencies.
- Khi cần bảo đảm phát hành, bổ sung **release candidate smoke checks** và số liệu thực tế sau triển khai.
- Ghi rõ khác biệt giữa cài lab và Play-distributed package.
- Không ghi “đã đo Google Play release” chỉ vì chạy build type benchmark.

### Cập nhật hiệu năng cũng cần functional regression tests

Sau tối ưu startup, vẫn phải chạy tests:

- Room note list không bỏ sót do query giới hạn/pagination.
- User A không thấy notes B; login/deep link authorization vẫn hoạt động.
- WorkManager outbox pending không bị mất/nhân đôi.
- TTFD không bị gọi trước khi nội dung tương tác sẵn sàng.
- Compose accessibility và font/locale/adaptive vẫn đúng.
- Không tăng ANR/crash hoặc lỗi storage do lazy init/migration.

Không vì giảm 100ms TTID mà đánh đổi **mất ghi chú offline hoặc lộ dữ liệu tài khoản khác**.

## 24. Regression gate trong CI: đo thay vì assert thời gian cố định

Một unit test thường có kết quả đúng/sai; benchmark cung cấp **một phân bố số liệu chịu nhiễu**. Không nên viết:

~~~kotlin
// Anti-pattern: không bền theo device/noise.
assertTrue(startupMs < 450.0)
~~~

Trong CI, nên theo dõi **median và percentile trên các phiên chạy có cùng device/scenario/compiler**. Có thể định nghĩa **performance budget** theo mục tiêu sản phẩm và phương sai đã đo.

### Một quy tắc gate minh họa (không phải chuẩn Android)

Giả định đội ngũ đã phân tích nhiễu và chọn:

- Cùng device model/OS, same Notes R1 scenario.
- Mỗi commit quan trọng chạy **ít nhất hai phiên benchmark độc lập**, mỗi phiên 10 iterations.
- Có baseline median lịch sử gần nhất và p90 nearest-rank cùng cách tính.
- **Cờ cần điều tra** nếu median candidate **tăng hơn 10% đồng thời trên 50ms** trong ít nhất **hai phiên**, sau khi xác minh không có thermal/fixture drift.
- Nếu báo động, đọc trace và so code changes trước khi block release.

Đây chỉ là **policy ví dụ**, không phải mức Android yêu cầu. Với app có TTID 150ms, tăng 40ms đã rất đáng chú ý dù chưa tới 50ms; với app 2 giây, tăng 50ms có thể là noise. **Ngưỡng phải dựa trên ngân sách UX và dữ liệu noise thật**, không áp dụng một cách cơ học.

### Một cấu trúc report nên lưu

~~~json
{
  "scenario": "R1_ReturningNotes_500",
  "startupMode": "COLD",
  "compilationMode": "DEFAULT",
  "appBuild": "example-commit-b",
  "device": {
    "model": "ReferencePhone",
    "api": 35
  },
  "metric": "timeToInitialDisplayMs",
  "unit": "ms",
  "runs": [410,425,431,439,442,449,458,469,485,510],
  "medianMs": 445.5,
  "p90Method": "nearest-rank",
  "p90Ms": 485,
  "profileApplied": "verified-in-test",
  "notes": "Synthetic training dataset only"
}
~~~

**Đây là một report do đội tự định nghĩa**, không phải nguyên dạng JSON AndroidX. Khi viết parser CI, đọc dữ liệu từ **-benchmarkData.json thực** rồi chuyển sang schema nội bộ, giữ bản gốc kèm trace. **Không gán profileApplied=verified-in-test** khi chưa có bằng chứng Require/packaging thực tế.

### Đọc regression theo cả TTID/TTFD

| Trường hợp | TTID | TTFD | Diễn giải |
|---|---|---|---|
| S1 | Giảm | Giảm | Có khả năng cải thiện trải nghiệm, kiểm trace/độ ổn định |
| S2 | Giảm | Tăng | First frame nhanh hơn nhưng nội dung dùng được chậm hơn |
| S3 | Tăng | Giảm | Chậm thấy khung đầu, có thể tải data hữu ích sớm hơn |
| S4 | Không đổi | Tăng | Rủi ro loading Room/data/async |
| S5 | Giảm | Không có TTFD | Chưa biết readiness, kiểm reportFullyDrawn |
| S6 | Giảm ở device cao cấp, tăng ở device RAM thấp | Khác nhau | Cần device-tier analysis, không gộp một số |

Với mục tiêu startup của app Notes, **không khóa release chỉ bằng một TTID metric nếu TTFD/functional correctness chưa được định nghĩa**.

### Dữ liệu cần giữ để debug CI

- JSON gốc và trace per iteration.
- Commit/app versionName/versionCode, target APK hash/variant.
- Test module/AndroidX Benchmark version.
- Device model, API, fingerprint và điều kiện nguồn/nhiệt/animation.
- Scenario, startupMode, compilationMode, baseline profile status.
- Số vòng, số phiên, median/percentile method.
- Thông tin fixture Room, account giả, network, WorkManager.
- Trạng thái PASS/FAIL và nguyên nhân nếu thiếu số liệu.

Không commit **token thật, ghi chú cá nhân hoặc đường dẫn chứa PII** vào benchmark artifact có thể được chia sẻ trong CI.

## 25. Những lỗi thường gặp khi đo startup

| Sai lầm | Vì sao làm phép đo sai | Cách sửa |
|---|---|---|
| Đo debug APK | debuggable làm timing khác release | Benchmark build type initWith release, debuggable=false |
| Thấy cảnh báo DEBUGGABLE nhưng suppress | Số vẫn không đại diện release | Sửa target variant |
| Dùng emulator để đặt ms gate phát hành | Host CPU/IO chia sẻ, độ trễ không đại diện | Thiết bị Android vật lý |
| Gọi cold bằng thao tác bấm Home rồi mở lại | Process có thể vẫn sống | StartupMode.COLD |
| Cold startup được hiểu là fresh install | Room/caches vẫn còn | Định nghĩa fixture/onboarding riêng |
| Đo build A COLD, build B HOT | Khác process state | Cùng mode |
| Bản A CompilationMode.None, B Partial | Khác ART state | Giữ mode khi so code |
| Dùng Full rồi nói đó là trải nghiệm người dùng phổ biến | Full AOT ít đại diện trên API 24+ | Default/Partial có giải thích |
| Baseline Profile file có mặt nghĩa là ART chắc đã dùng | Có thể chưa package/install | Kiểm Require và artifact |
| Không nhớ Android <14 reinstall khi reset compile | Session/Room có thể bị xóa | API 34+ hoặc kiểm state/Ignore có kiểm soát |
| packageName trỏ nhầm benchmark test APK | Đo sai process hoặc fail | Kiểm applicationId target |
| Dùng Activity debug tool để launch một route khác | Thay đổi startup workload | Launcher/intent ổn định |
| Thay đổi account/login giữa iterations | Lúc đo login, lúc list | Dùng fixture xác định, fail sai route |
| Không seed Room mà claim “500 notes” | Workload không đúng | Kiểm row counts trước measurement |
| TTFD đánh dấu khi skeleton xuất hiện | Méo mức độ usable | ReportDrawnWhen đúng Ready |
| Không gọi reportFullyDrawn nhưng báo TTFD | Không có metric readiness | Thiết lập fully drawn contract |
| ReportDrawnWhen chờ list không rỗng | User có 0 notes không bao giờ Ready | Sử dụng trạng thái Ready, không count > 0 |
| Chờ WorkManager ACK trước fully drawn | TTFD phụ thuộc mạng không cần thiết | Dừng khi UI dùng được |
| Tắt WorkManager riêng trong build B | Không cùng production behavior | Giữ cấu hình hoặc ghi experimental |
| Seed data nằm trong measureBlock | Đo cả công việc chuẩn bị | Seed trước, đo chỉ startup |
| SetupBlock khởi động app và coi đó là cold | Đo sai ranh giới | startActivityAndWait trong measureBlock |
| Chỉ 1 iteration/minimum | Rất nhạy nhiễu | Nhiều iterations và sessions |
| Xóa các run chậm vì “outlier” mà không có quy tắc | Chọn mẫu thiên vị | Đặt tiêu chí trước, giữ raw runs |
| Không kiểm nhiệt và thứ tự A/B | A/B bị thermal drift | Nhiều phiên, đảo thứ tự |
| So API 33 với API 35 cùng tên device | ART/framework khác | Thiết bị/OS tương đương |
| Copy median từ hai công cụ khác nhau | Định nghĩa và overhead khác | Cùng tool/metric |
| Lấy p90 nhưng không ghi cách tính | Kết quả bộ 10 mẫu có thể khác | Ghi nearest-rank/interpolation |
| Nhầm ms và ns | Sai hàng triệu lần | Đổi đơn vị rõ |
| Tính phần trăm cải thiện theo B thay vì A | Mẫu số sai | (A−B)/A |
| Nói “tối ưu 20%” khi TTID giảm còn TTFD tăng | Lờ UX chậm hơn | Cùng kiểm TTID/TTFD |
| Đổ lỗi Room chỉ vì slice nền dài | Slice có thể không trên critical path | Xem blocking thread/ready state |
| Tối ưu bằng bỏ authorization check | Rủi ro dữ liệu và quyền | Không hy sinh correctness |
| Đo gần release nhưng cài APK release cũ | Benchmark không phản ánh commit | Kiểm build hash/variant |
| Chỉ giữ screenshot console, bỏ trace/JSON | Không phân tích được | Lưu artifacts per iteration |
| Dùng API online public trong benchmark thường xuyên | Biến động server/network | Fixture/test backend ổn định |
| Gọi lab median là Android vitals production | Phân bố khác nhau | Báo nguồn, device, metric đúng |
| Assert startup <450ms cho mọi device | Fail vì hardware/noise | Threshold theo device/tier và baseline |

**Một phép đo đáng tin không phải phép đo có số nhỏ nhất**, mà là phép đo đúng kịch bản, có thể lặp lại, lưu được trace và giúp tìm bottleneck mà không vi phạm tính đúng của ứng dụng.

## 26. Ma trận 40 ca nghiệm thu độc lập

Mỗi ca dưới đây **bắt đầu từ fixture và môi trường riêng**. Không mang trạng thái compile, account, Room data, thermal state hoặc WorkManager từ một hàng sang hàng tiếp theo. Nếu bên trong một hàng có chuỗi T0–T2 thì chỉ chuỗi đó thuộc về ca ấy.

| Mã | Tình huống | Điều cần có/kết quả đúng |
|---|---|---|
| P01 | Target benchmark build có debuggable=false | Không có cảnh báo DEBUGGABLE |
| P02 | Manifest target có profileable | Thu trace hợp lệ theo API Android |
| P03 | Test module dùng packageName của target | Activity com.example.notes được mở |
| P04 | packageName bị nhập thành test package | Test fail/chỉ ra sai target, không nhận số giả |
| P05 | COLD, Room 500 visible notes | Process mới, mở đúng Notes Home |
| P06 | WARM, cùng fixture R1 | Dữ liệu giữ, process state theo WARM |
| P07 | HOT, cùng fixture R1 | Đo riêng, không gộp COLD |
| P08 | COLD không clear app data | Không tự gắn nhãn fresh install |
| P09 | User mới chưa login (R0) | Đo onboarding/login riêng |
| P10 | COLD setupBlock pressHome | Không đo nhầm pressHome thành startup |
| P11 | setupBlock làm singleton in-memory | Không dựa vào singleton sống khi COLD kill |
| P12 | None() compilation | Không AOT precompile, JIT vẫn có thể diễn ra |
| P13 | Partial(Require), app có profile hợp lệ | Profile được yêu cầu và áp dụng |
| P14 | Partial(Require), app thiếu profile | Không âm thầm chuyển về None rồi gắn nhãn Profile |
| P15 | Full() trên API 34 | Ghi đây là AOT test, không đại diện mọi user |
| P16 | API 33 reset compile làm cài lại app | Xác minh fixture/session còn hay mất |
| P17 | API 35 cùng fixture sau compile reset | Data/state được kiểm trước mỗi run |
| P18 | TTID 320ms skeleton, Ready 1.400ms | Không báo UI usable tại 320ms |
| P19 | Compose ReportDrawnWhen có Ready(emptyList) | Có thể báo fully drawn với list rỗng hợp lệ |
| P20 | Notes chưa gọi reportFullyDrawn | Không gán TTID thành TTFD |
| P21 | Room đã Ready, WorkManager pending | Có thể fully drawn trước server ACK |
| P22 | Worker lỗi mạng, UI vẫn offline usable | Không buộc TTFD chờ network |
| P23 | Benchmark một lần duy nhất | Không quyết định cải thiện từ 1 sample |
| P24 | 10 TTID samples theo bài | Median 445,5ms, nearest-rank p90 485ms |
| P25 | Sample 510ms ở cuối | Không xóa tùy tiện như outlier |
| P26 | Bản A/B khác Android API | Không so absolute numbers như cùng nền |
| P27 | Thiết bị nóng sau 5 phiên | Nghỉ/ghi nhiệt, không tự cho B chậm |
| P28 | Bản A None, bản B Partial | Chỉ kết luận compiler khác, không cô lập code |
| P29 | Bản A/B cùng R1 COLD/DEFAULT | Có thể tính chênh median với giới hạn |
| P30 | Bản B TTID giảm, TTFD tăng | Cần xem readiness và UX, không chỉ TTID |
| P31 | Trace Application.onCreate dài | Điều tra SDK/Provider main-thread critical path |
| P32 | Trace Room query nặng | Kiểm SQL/index/dữ liệu, không bỏ WHERE authz |
| P33 | Trace Compose first frame chậm | Kiểm composition/layout, không kết luận theo cảm giác |
| P34 | Trace Worker thread dài nhưng không block UI | Không tự gán chi phí cho TTID |
| P35 | Target APK cài là debug cũ | Không nhận benchmark làm bằng chứng |
| P36 | Chạy 10 iterations bằng emulator | Có thể smoke test, không dùng làm performance gate |
| P37 | CI chỉ lưu median screenshot | Thiếu JSON/traces/environment, không nghiệm thu |
| P38 | Performance gate dùng 10% và 50ms giả định | Ghi đó là policy đội, không chuẩn Android |
| P39 | User A có 500 visible + 20 soft-deleted | Kiểm đúng 520 rows note, 500 visible |
| P40 | Android vitals ngoài production khác lab | Báo riêng nguồn/metric/aggregation |

### Vì sao 40 ca không được cộng dồn?

P05 có fixture returning user với 500 notes; P09 là user mới chưa login. P16 chạy Android 13 và phải kiểm cài lại compilation; P17 chạy Android 15 theo setup khác, **không dùng dữ liệu P16 làm input**. P24 tính từ một bộ 10 mẫu giả, P25 xem đúng mẫu ấy nhưng là một ca thẩm định outlier độc lập. P29 dùng bảng A/B của riêng bài; P30 có TTFD giả định khác để thảo luận, không tự suy từ P29.

### Ưu tiên kiểm trước release

Nếu thời gian hạn chế, chọn ít nhất:

- Build **non-debuggable/profileable đúng variant** (P01–P04/P35).
- **R1 COLD** với data thật của fixture, không nhầm login/empty DB (P05/P39).
- **TTID + TTFD readiness** khi app hiển thị Notes (P18–P22).
- **Same-device A/B** và chỉ đổi một biến (P26–P30).
- **JSON + Perfetto trace**, không chỉ số summary (P31–P37).
- Một lượt functional regression về Room/WorkManager sau tối ưu.

Nhóm P01–P40 là checklist học tập, **không đại diện toàn bộ công tác hiệu năng sản phẩm thật**. Sản phẩm có launch paths khác cần thêm scenario như deep link, notification và onboarding.

## 27. Bài thực hành: đo cold startup Notes gần release

### Bối cảnh

Đội phát triển ứng dụng Notes đang đánh giá thay đổi **trì hoãn khởi tạo một SDK phụ** để cải thiện startup. Họ có:

| Thuộc tính | Dữ kiện bài tập |
|---|---|
| App | com.example.notes |
| Module benchmark | :macrobenchmark |
| Target build | **benchmark**, kế thừa release, **isDebuggable=false** |
| Test device | Điện thoại vật lý giả định, Android API 35 |
| Chế độ | **StartupMode.COLD + CompilationMode.DEFAULT** |
| Người dùng | test-user-A đã đăng nhập, không dùng tài khoản thật |
| Room | **500 visible notes + 20 soft-deleted notes** |
| Outbox | **10 operations chưa ACK** |
| Startup route | MAIN/LAUNCHER → Notes Home |
| Khi UI usable | Danh sách Room đã hiển thị và có thể mở note |
| Server/network | Mạng ổn định; không cần server ACK để tương tác |
| Số mẫu | 10 iteration cho mỗi bản |
| Đơn vị | **milliseconds** |

Hai bản cùng data/compilation/OS/hardware; khác biệt code dự kiến **chỉ là thời điểm SDK phụ được init**. Thời gian TTID **giả định**, đã sắp tăng:

| Thứ tự | A trước tối ưu (ms) | B sau tối ưu (ms) |
|---:|---:|---:|
| 1 | 500 | 410 |
| 2 | 515 | 425 |
| 3 | 522 | 431 |
| 4 | 530 | 439 |
| 5 | 540 | 442 |
| 6 | 548 | 449 |
| 7 | 555 | 458 |
| 8 | 568 | 469 |
| 9 | 580 | 485 |
| 10 | 620 | 510 |

**Những số trên chỉ để tự tính**, không phải kết quả chạy benchmark. Quy ước bài dùng **median của mẫu chẵn** và **p90 nearest-rank**, tức lấy giá trị tại thứ tự ceil(0,9 × n) của dãy tăng. Với p90 thật của một library khác có thể có nội suy khác; phải ghi rõ phép tính.

**Các nhóm A–E độc lập.** Mỗi nhóm bắt đầu ở trạng thái nói rõ trong nhóm và dữ kiện chung; không cộng dồn việc đổi CompilationMode, mất session, device nóng hoặc thay đổi TTFD từ câu trước sang câu sau. Ví dụ nhóm C so profile là một **thí nghiệm khác** nhóm B so commit.

### Phần A — Thiết lập và ý nghĩa metric (6 câu)

**A1.** Vì sao test nên cài target variant benchmark **không debuggable** thay vì cài app debug APK đang dùng trong Android Studio?

**A2.** Module Macrobenchmark cần độc lập với app ở những mặt nào? packageName truyền vào MacrobenchmarkRule là package của **app** hay của **test APK**?

**A3.** Với StartupMode.COLD, process của Notes còn sống trước lần mở được đo không? Kết quả COLD có tự nghĩa là dữ liệu Room đã được xóa sạch không?

**A4.** Khi first frame vẽ skeleton ở 280 ms nhưng Room Ready sau 900 ms, TTID và TTFD có thể tương ứng với mốc nào nếu app đánh dấu correctly?

**A5.** Nếu Notes không hề gọi reportFullyDrawn hoặc ReportDrawnWhen, có được đưa một số timeToFullDisplayMs do người viết tự tính từ screenshot vào cột StartupTimingMetric không?

**A6.** Android trước API 34 có thể reinstall khi reset compilation state. Nếu người thử nghiệm cần login A và 500 notes, phải xác minh điều gì sau preparation trước mỗi lần đo?

### Phần B — Đọc thống kê A/B (6 câu)

**B1.** Tính **min, max, median** của 10 mẫu TTID bản A.

**B2.** Tính **min, max, median** của 10 mẫu TTID bản B.

**B3.** Tính **mức giảm tuyệt đối (ms)** và **phần trăm giảm median so với A**. Ghi rõ mẫu số.

**B4.** Tính **p90 nearest-rank** của A và B, và **chênh lệch p90 (ms)**.

**B5.** Nếu hai mẫu 620ms (A) và 510ms (B) xảy ra cuối phiên, có thể xóa chúng khỏi dữ liệu để biểu đồ đẹp hơn không? Cần làm gì trước khi kết luận?

**B6.** Dù B median thấp hơn A theo các con số giả định, cần thêm tối thiểu **ba thông tin/kiểm tra** gì để khẳng định code change thực sự có lợi trên thiết bị?

### Phần C — Compiler và Baseline Profile (6 câu)

**C1.** Một thí nghiệm độc lập: đo app A với **CompilationMode.None()** rồi đo app B với **CompilationMode.Partial(BaselineProfileMode.Require)**. Có thể quy toàn bộ chênh TTID cho thay đổi code A→B không?

**C2.** CompilationMode.None có đồng nghĩa vô hiệu hóa JIT ở runtime không?

**C3.** Nếu bản benchmark chưa đóng gói Baseline Profile nhưng bạn chọn **Require**, phép đo nên báo điều gì? Có nên âm thầm chuyển thành None rồi vẫn đặt tên WithBaselineProfile?

**C4.** Vì sao CompilationMode.Full() thường không phản ánh chính xác một app phổ biến cài từ Play trên Android 7+?

**C5.** Nếu chọn startupMode=HOT nhưng giữ CompilationMode.DEFAULT, phép đo đang thay trục nào so với COLD/DEFAULT?

**C6.** Một build chứa Baseline Profile file trong source nhưng runtime chưa áp dụng. Nêu hai việc cần kiểm trước khi đưa ra kết luận profile làm startup nhanh hơn.

### Phần D — Ready state, tracing và correctness (6 câu)

**D1.** Trong một kịch bản độc lập, bản A có TTID=544ms và TTFD=980ms, bản B TTID=445,5ms nhưng TTFD=1.120ms. Có nên nói “startup UX chắc chắn nhanh hơn” không? Tính TTFD tăng bao nhiêu ms.

**D2.** Tại sao điều kiện ReportDrawnWhen { notes.isNotEmpty() } là sai đối với tài khoản A mới tạo chưa có ghi chú?

**D3.** Worker có 10 outbox pending; app đã đọc Room và cho phép mở/sửa note. TTFD có nên mặc định đợi 10 operations được server ACK không?

**D4.** Perfetto trace thấy một background thread chạy 350ms nhưng main thread không đợi. Có đủ bằng chứng rằng 350ms ấy gây chậm TTID không?

**D5.** Trace bản A thấy Application.onCreate có một SDK init ~110ms trên main; bản B trì hoãn SDK. Nêu cách kiểm bằng trace sau tối ưu và **một kiểm thử chức năng** cần chạy.

**D6.** Nếu tối ưu query Room bằng cách bỏ điều kiện accountId trong WHERE, TTID giảm 40ms nhưng user-B thấy note của A, thay đổi có thể được nghiệm thu không?

### Phần E — Lab, CI và báo cáo (6 câu)

**E1.** Nhóm chỉ có emulator để chạy benchmark. Số đó có thể dùng làm **smoke** gì, và chưa đủ để khẳng định gì?

**E2.** Thí nghiệm khác: A đo trên máy nguội, B đo sau 25 phiên benchmark khi máy nóng. So median trực tiếp có công bằng không? Đề xuất phương án.

**E3.** Vì sao báo cáo chỉ chứa ảnh chụp “median 445,5ms” chưa đủ? Kể ít nhất ba artifacts/metadata cần lưu.

**E4.** Một CI policy giả định cảnh báo khi median **tăng hơn 10% và hơn 50ms** trong **hai phiên độc lập**. Nếu baseline là 450ms, candidate là 505ms ở cả hai phiên, có cảnh báo theo policy không? Giải thích.

**E5.** Sau khi phát hành, Android vitals cho thấy startup ở thiết bị RAM thấp chậm hơn số lab. Vì sao không kết luận ngay benchmark sai? Cần phân tích thêm gì?

**E6.** Bản benchmark cài bằng debug signing, không debuggable, R8 như release. Có được gọi nó là “app đang phát hành qua Google Play” không? Phải mô tả build thế nào?

### Yêu cầu bài làm

- Viết câu trả lời đủ **đơn vị**, không chỉ ghi một số như 445,5.
- Với câu phép tính, ghi công thức hoặc vị trí trong dãy để người khác kiểm chứng.
- Với câu chọn môi trường, chỉ ra **StartupMode, CompilationMode, device/API, fixture** có tương đương nhau không.
- Không tự lấy dữ kiện của nhóm C sang nhóm B: so commit A/B với cùng compiler là một bài khác so None/Partial.
- Mọi quyết định tối ưu phải đi cùng **TTID/TTFD + trace + tính đúng của ghi chú/offline sync**.

## 28. Đáp án tự đối chiếu bài thực hành

### Phần A — Build, startup và metric

| Câu | Đáp án |
|---|---|
| **A1** | Debuggable làm runtime chậm/khác bản phát hành; dùng target **benchmark kế thừa release, isDebuggable=false**, minify/shrink tương đương release và profileable cho trace. |
| **A2** | **:macrobenchmark** dùng com.android.test, test APK/process riêng. **packageName=com.example.notes** là applicationId của **target app**, không phải package test APK. |
| **A3** | COLD làm process không còn sống trước lần launch được đo, nhưng **không tự xóa Room/account/cache**. Không đánh đồng cold và fresh install. |
| **A4** | **TTID ≈ 280ms**, TTFD ≈ **900ms** nếu app báo fully drawn đúng tại Ready; skeleton sớm không có nghĩa dữ liệu đã dùng được. |
| **A5** | Không. Nếu thiếu reportFullyDrawn đúng thời điểm thì không được suy từ screenshot hay từ TTID thành **timeToFullDisplayMs của Macrobenchmark**. |
| **A6** | Kiểm app vẫn được cài đúng variant, session A còn hợp lệ, Room có 500 visible + 20 soft-deleted và outbox đúng; nếu bị reinstall/clear cần chuẩn bị lại hoặc chuyển strategy/thiết bị. |

### Phần B — Median và percentile

| Câu | Phép tính/đáp án |
|---|---|
| **B1** | A **min=500ms, max=620ms, median=(540+548)/2 = 544ms**. |
| **B2** | B **min=410ms, max=510ms, median=(442+449)/2 = 445,5ms**. |
| **B3** | Giảm **544−445,5=98,5ms**. Tương đối **98,5/544×100%≈18,11%**, mẫu số là median A. |
| **B4** | Nearest-rank p90 là mẫu thứ **ceil(0,9×10)=9**: A=**580ms**, B=**485ms**; chênh **95ms**. |
| **B5** | Không xóa tùy tiện. Kiểm trace, nhiệt, background load; nếu có quy tắc loại mẫu được định trước thì áp dụng minh bạch và giữ raw samples; nếu không, giữ cả hai. |
| **B6** | Ít nhất: same physical device/OS; same fixture/route/compilation; kiểm nhiệt và thứ tự runs; lặp lại sessions; đối chiếu TTFD/trace; test functional correctness. |

### Phần C — Compiler

| Câu | Đáp án |
|---|---|
| **C1** | Không. Thay hai biến: source A/B và compiler None/Partial. Muốn đo code change phải giữ compilation mode như nhau. |
| **C2** | Không. None() **không precompile AOT**, nhưng runtime **JIT vẫn có thể xảy ra**. |
| **C3** | Require phải giúp phát hiện profile không sẵn/không áp dụng; **không gắn nhãn WithBaselineProfile** cho một phép đo fallback None. |
| **C4** | Trên Android 7+ app người dùng thường **không được AOT toàn bộ**; Full có thể không đại diện, thậm chí tăng load/code size. |
| **C5** | Đổi **StartupMode** từ cold sang hot, còn CompilationMode vẫn DEFAULT; process/Activity reuse thay đổi. Không so hai mode như cùng một workload. |
| **C6** | Xác minh profile nằm trong packaged artifact/install pipeline và **thực sự được ART áp dụng**; kiểm Require/ProfileInstaller phù hợp, cùng app build/trace/conditions trước so. |

### Phần D — TTFD, trace, correctness

| Câu | Đáp án |
|---|---|
| **D1** | Không khẳng định UX tốt hơn: TTID giảm **98,5ms**, nhưng TTFD **tăng 1.120−980=140ms**; user có thể chờ Notes usable lâu hơn. |
| **D2** | **0 note là trạng thái hợp lệ**. Điều kiện isNotEmpty sẽ mãi false; dùng **NotesUiState.Ready** kể cả Ready(emptyList). |
| **D3** | Không. Nếu Notes đã có thể xem/sửa offline thì không cần chờ server ACK; background sync là công việc khác. |
| **D4** | Chưa đủ. Phải chứng minh background thread chặn/cạnh tranh tài nguyên nằm trên **critical path tới TTID**; slice dài không tự là nguyên nhân. |
| **D5** | So A/B trace: SDK init ~110ms không còn trên main critical path, các bước khác không kéo dài; kiểm SDK vẫn hoạt động khi user dùng tính năng cần nó hoặc không làm mất yêu cầu bảo mật. |
| **D6** | Tuyệt đối không. Thiếu WHERE accountId làm rò ghi chú giữa tài khoản; phải giữ authz/correctness và tối ưu bằng index/query hợp lệ. |

### Phần E — Thiết bị, CI, báo cáo

| Câu | Đáp án |
|---|---|
| **E1** | Emulator có thể smoke-test Gradle, target launch, JSON/trace và test logic; không đủ đặt performance budget ms cho thiết bị người dùng. |
| **E2** | Không công bằng. Kiểm thermal state, nghỉ nguội, đảo thứ tự A/B, chạy nhiều phiên trên cùng device và ghi môi trường. |
| **E3** | Cần ít nhất **JSON raw runs, Perfetto traces, build/app hash, device/API, compilation/startup mode, fixture, benchmark version, thermal/network state**. |
| **E4** | **Có.** Tăng 505−450=**55ms**, tỷ lệ **55/450≈12,22%**; cả hai điều kiện >50ms và >10% đều đạt ở hai phiên giả định. Đây chỉ là policy đội. |
| **E5** | Lab là kịch bản/device cố định; production có nhiều hardware tiers, data sizes, runtime compiler, mạng/process histories. Phân nhóm API/device/RAM và đối chiếu metric definition, rồi bổ sung lab scenario cho nhóm chậm. |
| **E6** | Không. Gọi **release-like benchmark target**: R8/packaging sát release, non-debuggable, ký cục bộ và profileable. Chưa phải AAB/split package được Play phân phối. |

**Phân biệt kết quả của bài và sản phẩm:** 18,11% trong B3 và 12,22% trong E4 là kết quả tính học tập từ số liệu **giả định**. Không đưa các con số đó vào PR/release note như “đã giảm startup 18%” khi chưa có một phép đo thực tế đúng điều kiện.

### Cách tự chấm

Tổng có **30 câu**: A1–A6, B1–B6, C1–C6, D1–D6, E1–E6. Mỗi câu **1 điểm** nếu đúng định nghĩa/phép tính và nêu giới hạn của kết luận:

- **26–30 điểm:** phân biệt tốt công cụ, metric, compilation và đánh giá kết quả.
- **20–25 điểm:** hiểu cơ bản; nên luyện phần compiler, TTFD và môi trường.
- **Dưới 20 điểm:** đọc lại mục 2–3, 8–12, 18–21, sau đó làm lại với dữ kiện không đổi.

Đây là **rubric học tập**, không phải chứng chỉ năng lực hiệu năng. Một bài report thiếu TTFD, thiếu trace hoặc làm mất dữ liệu người dùng vẫn có thể sai dù số phép tính đúng.

## 29. Checklist đo startup trước khi phát hành

### Build và module

- [ ] Dùng **:macrobenchmark** là module test riêng, target là app APK đúng applicationId.
- [ ] Build **benchmark kế thừa release**, non-debuggable, giữ R8/minify/resource shrinking tương đương.
- [ ] Đã xác minh **profileable** trong manifest merged của target variant cần đo.
- [ ] Không bỏ qua DEBUGGABLE/NOT-PROFILEABLE warning chỉ để lấy số.
- [ ] Không dùng debug build hoặc APK target cũ để báo kết quả của commit mới.
- [ ] Kiểm Baseline Profile có trong artifact và được áp dụng nếu claim về profile.
- [ ] Module benchmark và dependencies không đóng gói vào bản phát hành Google Play.

### Kịch bản và dữ liệu

- [ ] Xác định **user mới hay returning**, login/launcher/deep link và màn hình đầu.
- [ ] Ghi **StartupMode.COLD/WARM/HOT**, không trộn các mode.
- [ ] COLD không bị gọi sai thành fresh install hay xóa dữ liệu.
- [ ] Ghi **CompilationMode**, không đổi compiler khi chỉ muốn so code A/B.
- [ ] Fixture Room có số visible/soft-deleted/outbox rõ, kiểm trước run.
- [ ] Account/feature flags/network/màn hình đầu giữ giống nhau qua iterations.
- [ ] Trên Android trước 14, kiểm tác động reinstall khi reset compilation.
- [ ] Seed dữ liệu/điều khiển setup nằm ngoài measured startup.
- [ ] Không dùng backend/token/ghi chú người dùng thật cho phép đo.

### Metrics và trải nghiệm

- [ ] StartupTimingMetric thu **timeToInitialDisplayMs** với đơn vị ms.
- [ ] TTFD chỉ được báo khi app có **reportFullyDrawn/ReportDrawnWhen** đúng lúc.
- [ ] Ready(emptyList) của tài khoản không có notes không bị xem là Loading mãi.
- [ ] Skeleton/splash không bị coi là màn hình usable khi data chưa ready.
- [ ] UI offline được xem là ready khi có thể xem/sửa note, không chờ mọi ACK WorkManager.
- [ ] Có kiểm **TTID và TTFD** khi thay đổi lazy init, Room, splash, Compose.
- [ ] Tính đúng account/permission/Room/outbox vẫn được test sau tối ưu.

### Thiết bị và thống kê

- [ ] Dùng **physical device** khi so hiệu năng có ý nghĩa phát hành; emulator chỉ smoke.
- [ ] Ghi device/OS/API/SoC/RAM, app version, compiler, thư viện benchmark.
- [ ] Pin, thermal, animation, mạng, Android background load được giữ ổn định.
- [ ] Chạy nhiều iterations và **nhiều phiên độc lập** khi quyết định regression.
- [ ] Xem median, p90 đúng cách tính; không chọn minimum may mắn.
- [ ] Không tự loại outliers hoặc đổi thứ tự A/B không ghi nhận.
- [ ] Ngưỡng performance budget được định nghĩa theo ứng dụng/device/noise thật.
- [ ] So sánh A/B chỉ thay một biến, giữ workload đúng.

### Trace, CI, báo cáo

- [ ] Lưu **JSON benchmarkData** và **Perfetto traces theo iteration**.
- [ ] Mỗi report có scenario, commit/build hash, device, modes, sample count, units.
- [ ] Trace phân tích **critical path** trước first frame/full display, không chỉ thời gian thread nền dài.
- [ ] Giả thuyết tối ưu được kiểm trước/sau, gồm functional regressions.
- [ ] CI cảnh báo regression có dữ kiện, không chỉ rerun đến xanh.
- [ ] Phân biệt **lab benchmark** với Android vitals/Play Console ngoài production.
- [ ] Không log/đẩy artifacts chứa PII, token, nội dung ghi chú thật.
- [ ] Không công bố “giảm 18%” từ dữ liệu giả định bài thực hành.

## 30. Tổng kết và nguồn tham khảo

**Macrobenchmark startup** trả lời câu hỏi “APK gần phát hành khởi động nhanh tới đâu với một người dùng và một thiết bị đã mô tả rõ?”, không phải “một lần nhìn bằng mắt trên debug build thấy nhanh hơn chưa?”.

Quy trình nhớ nhanh:

~~~mermaid
flowchart TD
    A["Chọn user scenario và định nghĩa TTID/TTFD"] --> B["Build release-like, non-debuggable, profileable"]
    B --> C["Chuẩn bị Room, account và compilation state"]
    C --> D["Macrobenchmark COLD trên thiết bị vật lý"]
    D --> E["JSON samples + Perfetto traces"]
    E --> F["Median/p90 và lặp lại A-B"]
    F --> G["Tìm bottleneck trên critical path"]
    G --> H["Tối ưu một nguyên nhân, giữ correctness"]
    H --> I["Đo lại và chạy regression tests"]
    I --> J["Báo CI/release với giới hạn rõ"]
~~~

Các phân biệt cần giữ vững:

- **Cold startup không phải fresh install**; Room và account có thể còn nguyên, còn compilation state là một trục riêng.
- **TTID là first frame**, **TTFD là lúc app báo đầy đủ và có thể dùng được**; một skeleton nhanh không đủ.
- **Baseline Profile/CompilationMode** có thể tác động đáng kể nhưng không được trộn với thay đổi code khi muốn xác định nguyên nhân.
- **Perfetto trace** giúp tìm Application, ContentProvider, Compose, Room, IO hoặc Worker có thực sự chặn first frame/Ready không.
- **Số đo phải lặp lại và tương đương** về device, OS, compiler, session, data, network và nhiệt.
- **Không hy sinh dữ liệu, authorization hay sync correctness để giảm một con số startup**.

Câu hỏi cuối cùng khi review một PR tối ưu: **“Chúng ta đo đúng bản build, đúng đường người dùng, có thấy bottleneck biến mất trong trace và đã xác minh UI dùng được sớm hơn mà vẫn an toàn dữ liệu chưa?”**

### Tài liệu Android chính thức

- [Android Developers — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)
- [Android Developers — MacrobenchmarkRule API](https://developer.android.com/reference/kotlin/androidx/benchmark/macro/junit4/MacrobenchmarkRule)
- [Android Developers — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics)
- [Android Developers — Inspect app performance with Macrobenchmark](https://developer.android.com/codelabs/android-macrobenchmark-inspect)
- [Android Developers — App startup time, TTID and TTFD](https://developer.android.com/topic/performance/issues/launch-time)
- [Android Developers — Benchmark Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/measure-baselineprofile)
- [Android Developers — Create Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/create-baselineprofile)
- [Android Developers — Baseline Profiles codelab](https://developer.android.com/codelabs/android-baseline-profiles-improve)
- [Android Developers — CompilationMode API](https://developer.android.com/reference/androidx/benchmark/macro/CompilationMode)
- [Android Developers — Benchmarking in CI](https://developer.android.com/topic/performance/benchmarking/benchmarking-in-ci)
- [Android Developers — Macrobenchmark instrumentation arguments](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-instrumentation-args)
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing)
- [Android Developers — Profileable applications](https://developer.android.com/studio/profile#profileable)
- [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — App Startup library](https://developer.android.com/topic/libraries/app-startup)
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals)
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)















