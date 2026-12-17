# Tạo Baseline Profile cho luồng mở và đọc ghi chú

Người dùng cài mới **Study Notes** trên điện thoại Android, mở ứng dụng, thấy danh sách ghi chú lưu bằng **Room**, rồi chạm vào một ghi chú để đọc nội dung. Những lượt đầu có thể chậm hơn các lượt sau vì **Android Runtime (ART)** còn phải diễn giải hoặc biên dịch JIT một số phương thức Kotlin/Compose/Room được thực thi lần đầu. **Baseline Profile** giúp chỉ dẫn ART tối ưu sớm những code path quan trọng từ khi app được phân phối/cài đặt, để cải thiện trải nghiệm khởi động và tương tác đầu tiên.

Bài học này tập trung vào **tạo Baseline Profile cho hai Critical User Journeys (CUJs)**: **mở app tới khi danh sách ghi chú dùng được** và **mở, đọc một ghi chú từ danh sách**. Để có giá trị, profile phải đi hết đường từ **generator test → profile rules → build APK/AAB → ART nhận/biên dịch → Macrobenchmark xác nhận hiệu quả**. File `baseline-prof.txt` tồn tại chưa có nghĩa ứng dụng chắc chắn đã nhanh hơn.

Đây là bài thuộc chương **Tối ưu và tương thích** trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng **Kotlin/Jetpack Compose**, sử dụng **ViewModel/Flow**, dữ liệu **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, kiểm thử thiết bị, đo hiệu năng và phát hành qua **Google Play**. Luồng đọc ghi chú vẫn phải hoạt động đúng khi ngoại tuyến; tối ưu compilation không được làm thay đổi dữ liệu, quyền truy cập hay thứ tự đồng bộ.

**Bất biến của bài:** Generator mở app → đợi danh sách **500 ghi chú local** thật sự sẵn → chọn `note-17` → đọc màn chi tiết đúng nội dung. **Startup Profile** chỉ nhận code path thiết yếu của màn mở đầu; **Baseline Profile** nhận cả luồng startup và đọc chi tiết. Kết quả được đo riêng theo startup/đọc, trên **cùng bản build và điều kiện thiết bị**, không dựa vào cảm giác sau một lần chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **Baseline Profile** là tập quy tắc dùng cho **profile-guided AOT compilation** của ART, khác với profile CPU/profiler trace.
2. Phân biệt **Baseline Profile**, **Startup Profile** và **Google Play Cloud Profiles** theo mục đích, nơi sử dụng và thời điểm áp dụng.
3. Chọn hai CUJ phù hợp trong Study Notes: **cold open/list-ready** và **open/read note detail**, không ghi lại toàn bộ thao tác ngẫu nhiên.
4. Chuẩn bị **fixture Room 500 note**, tài khoản `scope-A`, `note-17` cố định và trạng thái offline có thể tái lập.
5. Cấu hình mô-đun generator với **Android Studio Baseline Profile module template** hoặc Baseline Profile Gradle plugin.
6. Viết `BaselineProfileRule.collect` cho startup, có `includeInStartupProfile = true` chỉ ở journey thật sự cần cho màn đầu tiên.
7. Viết `BaselineProfileRule.collect` riêng cho đọc note với `includeInStartupProfile = false`, điều khiển app bằng **UI Automator** từ process benchmark.
8. Cung cấp **Compose semantics/testTag** được UI Automator tìm thấy bằng `By.res` sau khi bật `testTagsAsResourceId` trên ancestor.
9. Tạo profile với tác vụ Gradle theo variant và phân biệt nguồn `baseline-prof.txt` với profile nhị phân đóng gói.
10. Kiểm tra **profile đã đóng gói** vào APK/AAB và kiểm tra **trạng thái đã compile** bằng ProfileVerifier/công cụ hệ thống.
11. Chạy **Macrobenchmark đối chứng** `CompilationMode.None()` và `Partial(BaselineProfileMode.Require)` trên cùng app/thiết bị/fixture.
12. Chọn metric **TTID/TTFD** cho mở app, **tap-to-detail-ready/frame timing** cho đọc note; không lấy một metric thay mọi trải nghiệm.
13. Hiểu giới hạn theo Android API, rooted/API 33+ khi tạo profile, setup installer và các khác biệt phân phối qua Play.
14. Phân tích số liệu median/p95 và nói rõ **cải thiện đã đo** so với **mức kỳ vọng**, kể cả khi profile không có lợi.
15. Thiết kế quy trình cập nhật profile khi CUJ, navigation, Compose, Room schema hoặc release variant thay đổi.
16. Tránh lỗi profile rỗng/sai package, test chưa chờ màn sẵn, chạy generator trong debug, quên bundle, profile mismatch sau R8.
17. Hoàn thành bài thực hành gồm cấu hình, CUJ Kotlin, hậu kiểm và đánh giá phát hành với đáp án tự đối chiếu.

## 2. Ca xuyên suốt: Study Notes mở và đọc ghi chú khi offline

Dữ kiện đều là **fixture giả lập** để bài tự giải được; chúng không mô tả thiết bị, tệp hay benchmark hiện có của người học.

| Thuộc tính | Giá trị |
| --- | --- |
| Package ứng dụng | `com.example.studynotes` |
| Module app | `:app` |
| Module tạo/đo profile | `:baselineprofile` |
| Dữ liệu đầu vào | **500 ghi chú** của `scope-A` trong Room |
| Ghi chú để đọc | `note-17`, title “Room và Flow”, content “Đọc nội dung ghi chú số 17.” |
| Tài khoản | `scope-A` đã có session hợp lệ local; không yêu cầu login trong CUJ |
| Network | **OFFLINE** cho hai CUJ |
| Màn ban đầu | Danh sách `LazyColumn`; marker `notes_list_ready` chỉ xuất hiện khi Room Flow đã nạp xong |
| Màn đích | Chi tiết `note-17`; marker `note_detail_ready` khi nội dung note đã render |
| Navigation | Danh sách → nhấn row note-17 → detail; có nút Quay lại |
| Profile startup | Chỉ code được chạy trước/lúc nội dung danh sách ban đầu sẵn |
| Profile đọc | Startup + tương tác chọn row và dựng màn chi tiết |
| Tác vụ nền | WorkManager có thể tồn tại nhưng network bị chặn; không đợi server ACK |
| Build đo | **release-like**, không debugger, không đem debug latency làm kết quả |
| Thiết bị đo giả định | D1 4 GiB/60Hz/API 33, D2 8 GiB/90Hz/API 34, D3 12 GiB/120Hz/API 35 |

Trong hệ thống thật, nếu người dùng có màn chào/login trước lần đầu, hãy **định nghĩa rõ CUJ khác** thay vì âm thầm bỏ qua login rồi gọi đó là toàn bộ startup. Profile đầu tiên cần tập trung **hành trình quan trọng và phổ biến**, nhưng một profile vẫn có thể gồm nhiều test journeys nếu các đường đi chính khác nhau.

### Hai CUJ cụ thể

| CUJ | Điểm bắt đầu | Điều kiện kết thúc | Điều cần giữ cố định |
| --- | --- | --- | --- |
| **CUJ-S1: mở danh sách** | Launch từ launcher trong trạng thái startup đã định nghĩa | `notes_list_ready`, có thể đọc/chạm note list | Room 500 note, scope-A, offline, startup mode |
| **CUJ-R1: đọc note** | Màn list đã sẵn với note-17 | `note_detail_ready`, title/content đúng, có thể cuộn | Cùng fixture, note ID, route, không đợi HTTP |

Trong profile generation, thao tác test chạy nhiều lần để **thu thập các phương thức thực thi**. Trong benchmark xác nhận, đo **thời gian/frame rendering** của hai hành trình. **Đó là hai nhiệm vụ khác nhau.**

## 3. Baseline Profile giải quyết điều gì trong ART?

Kotlin và Jetpack Compose cuối cùng được biên dịch thành **DEX**. Khi app chạy, **ART** có thể thực thi code theo các chế độ kết hợp interpreted/JIT/AOT. Nếu một phương thức cần chạy ngay ở first launch mà chưa được tối ưu sớm, chi phí ban đầu có thể gây startup chậm hoặc jank. Baseline Profile chỉ ra các **class/method code paths quan trọng** để hệ thống có thể chuẩn bị biên dịch **trước** khi người dùng thực hiện chúng (tùy phiên bản Android, kênh cài đặt và trạng thái compilation).

~~~mermaid
flowchart LR
    A["Instrumentation CUJ generator"] --> B["baseline-prof.txt"]
    B --> C["AGP/R8 build, merge/rewrite rules"]
    C --> D["baseline.prof trong APK/AAB"]
    D --> E["Play install / ProfileInstaller / ART"]
    E --> F["AOT profile-guided compilation"]
    F --> G["First launch + đọc note có thể nhanh hơn"]
    G --> H["Macrobenchmark + Android vitals xác nhận"]
~~~

**Không phải trình ghi macro UI:** `baseline-prof.txt` **không** lưu chuỗi thao tác “tap at (x,y)” để phát lại cho người dùng; nó chứa **profile rules về bytecode/method**. Test `BaselineProfileRule` mới là nơi mô tả cú chạm để thu thập các code paths.

### Những việc Baseline Profile có thể và không thể

| Có thể giúp | Không tự giải quyết |
| --- | --- |
| Giảm interpreted/JIT work trên startup/first interactions | Room query N+1 hoặc schema thiếu index |
| Đẩy nhanh hot methods trong Compose/navigation | Gọi HTTP đồng bộ trên main thread |
| Giảm một phần jank của first-time detail navigation | Lỗi recomposition không đúng/logic UI sai |
| Mang thông tin compilation sớm hơn Cloud Profile | Process startup phải đợi server trước khi hiện màn |
| Tối ưu một số code path được generator đi qua | Lưu note/outbox không nguyên tử, bảo mật tài khoản |
| Mang rules vào build release nếu cấu hình đúng | Bảo đảm giảm đúng một tỷ lệ % trên mọi thiết bị |

Google nêu nhiều ứng dụng có thể tăng tốc đáng kể nhờ Baseline Profiles, nhưng **không có cam kết “mọi app nhanh hơn 30%”**. Hiệu quả phụ thuộc lượng bytecode JIT cần tối ưu, hành trình, thiết bị, bản Android và mức độ profile bao phủ đúng code. Một build có profile vẫn có thể chậm hơn khi code đổi, dữ liệu tăng hoặc có I/O kéo dài.

## 4. Baseline Profile, Startup Profile và Cloud Profile không giống nhau

| Thuộc tính | Baseline Profile | Startup Profile | Cloud Profile |
| --- | --- | --- | --- |
| Nguồn | Tests ghi lại CUJ quan trọng của app/library | Startup CUJ, có thể tạo từ cùng generator | Tổng hợp profile từ hành vi user thực tế qua Play |
| File text điển hình | `baseline-prof.txt` | `startup-prof.txt` | Không do app tạo như file test |
| Dùng bởi | **ART** để hướng dẫn profile-guided AOT | Công cụ build/R8/D8 để tối ưu **DEX layout** | Play/ART cho tối ưu theo dữ liệu thực |
| Thời điểm | Được đóng gói sẵn từ release build | Được tiêu thụ khi build/DEX layout | Phụ thuộc dữ liệu user và chu kỳ phân phối |
| Phạm vi | Startup **và** các CUJ khác | Chỉ code cần cho startup | Hot paths thực tế mà Google tổng hợp được |
| Điều khiển | `BaselineProfileRule.collect` + Gradle plugin | `includeInStartupProfile` và công cụ build | Không thay thế fixture/generator riêng |

**Quy tắc quan trọng trong bài:**

- Với **CUJ-S1**, dùng `includeInStartupProfile = true` vì path liên quan đến nội dung màn đầu tiên; method cũng vào Baseline Profile.
- Với **CUJ-R1**, dùng `includeInStartupProfile = false` vì mở ghi chú là hành động **sau** khi danh sách sẵn. Method của journey đọc vẫn vào **Baseline Profile**, nhưng không cần làm Startup Profile phình ra.
- Nếu một phần đọc note **thật sự là điều kiện để đạt initial display** theo thiết kế app khác, điều chỉnh định nghĩa và thu thập; không chỉ dựa vào tên test.
- Đừng “đưa tất cả journey vào Startup Profile để tối ưu tối đa”: DEX primary code layout có giới hạn, code không thiết yếu có thể làm startup chậm.

Tài liệu chính thức: [Baseline Profiles overview](https://developer.android.com/topic/performance/baselineprofiles/overview) và [Difference between Baseline and Startup Profiles](https://developer.android.com/topic/performance/baselineprofiles/difference-baseline-startup).

## 5. Chọn đường tạo profile trước khi sửa Gradle

**Đường được khuyến nghị:** Với Android Studio và Android Gradle Plugin đủ mới, dùng **File → New → New Module → Baseline Profile Generator**; template sẽ tạo module/test/Gradle wiring và một benchmark khởi động cơ bản. Sau đó **bổ sung CUJ đọc ghi chú**, không cần tự gõ toàn bộ plugin cấu hình từ trí nhớ.

### Kiểm tra điều kiện trước khi bắt đầu

- Có module ứng dụng `:app` với `applicationId`/target variant chính xác.
- Có AGP **8.0+** cho Baseline Profile Gradle plugin; Android Studio Baseline Profile module template tiện hơn với **AGP 8.2+**. Chọn tổ hợp AGP/Kotlin/Compose/AndroidX được dự án hỗ trợ, không lấy version trong bài làm mệnh lệnh hạ/nâng.
- AndroidX Benchmark Macrobenchmark artifact và JUnit instrumentation runner phù hợp với plugin phiên bản đang dùng.
- Có **thiết bị sinh profile**: emulator/AOSP rooted hoặc thiết bị **API 33+** không cần root theo Macrobenchmark hiện đại; kiểm quyền của hãng/ROM.
- Có bản ứng dụng **non-minified for profile collection** do plugin xử lý; release artifact vẫn áp dụng R8 như chính sách phát hành.
- Có đường nạp **500 note giả** lặp lại được; không seed dữ liệu ngay trong vùng profile được đo rồi coi đó là hành trình mở app thông thường.
- Có thiết bị vật lý để **đo lợi ích**; emulator/GMD rất tiện tạo profile nhưng latency/timing phụ thuộc host.

### Sơ đồ project minh họa

~~~text
study-notes/
  app/
    src/main/...             // Compose, Room, ViewModel
    build.gradle.kts
  baselineprofile/
    src/main/java/.../BaselineProfileGenerator.kt
    src/main/java/.../StartupBenchmarks.kt
    build.gradle.kts
  settings.gradle.kts
  build.gradle.kts
  gradle/libs.versions.toml    // nếu dùng version catalog
~~~

Tên module `baselineprofile` ở đây được chọn để thống nhất với ví dụ; Android Studio có thể tạo tên khác. **Không** tạo thêm một module chỉ vì folder tên giống; chọn đúng **target application module** đang phát hành.

## 6. Cấu hình Gradle: app tiêu thụ, module test tạo profile

Cấu hình bên dưới là **phác thảo Kotlin DSL** cho project đã có AGP/namespace/build variants. Ưu tiên **module template** vì cách khai báo compiler/plugin/dependency có thể đổi giữa các phiên bản.

### Ở app module `:app`

~~~kotlin
// app/build.gradle.kts — mảnh ghép cần tích hợp với build script hiện có.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("androidx.baselineprofile")
}

android {
    namespace = "com.example.studynotes"

    defaultConfig {
        applicationId = "com.example.studynotes"
        // compileSdk, minSdk, targetSdk, buildTypes...
        // Giữ từ cấu hình module thật của dự án.
    }
}

dependencies {
    baselineProfile(project(":baselineprofile"))
}

baselineProfile {
    // Giữ các rules theo variant release để tránh profile sai flavor.
    mergeIntoMain = false

    // Có thể commit rules được tạo vào Git khi muốn review rõ.
    saveInSrc = true

    // Trong bài chọn generation tường minh, không chạy
    // thiết bị instrumentation mỗi lần assemble release.
    automaticGenerationDuringBuild = false
}
~~~

**Cần phân biệt:** `androidx.baselineprofile` là **Gradle plugin**, không phải `androidx.profileinstaller` runtime library. Và `baselineProfile(project(":baselineprofile"))` là **configuration dependency** plugin tạo ra, không thay thế `implementation` của app.

### Ở generator module `:baselineprofile`

~~~kotlin
// baselineprofile/build.gradle.kts — minh họa các mảnh chính.
plugins {
    id("com.android.test")
    id("org.jetbrains.kotlin.android")
    id("androidx.baselineprofile")
}

android {
    namespace = "com.example.studynotes.baselineprofile"
    targetProjectPath = ":app"

    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}

baselineProfile {
    // Nếu đo bằng máy API33+ connected, bật đường này.
    useConnectedDevices = true

    // Với Gradle Managed Device AOSP, có thể đặt false
    // và khai báo managedDevices riêng (mục 13).
}

dependencies {
    implementation("androidx.test.ext:junit:VERSION")
    implementation("androidx.test.uiautomator:uiautomator:VERSION")
    implementation("androidx.benchmark:benchmark-macro-junit4:VERSION")
}
~~~

`VERSION` là **placeholder cấu hình**: thay bằng thư viện/version catalog hiện hành và được AGP của dự án hỗ trợ. Không copy chuỗi `"VERSION"` để chạy Gradle. Có template dùng `implementation(libs.androidx.benchmark.macro.junit4)` và khai báo plugin bằng aliases; hãy giữ nhất quán với project.

**Lưu ý compatibility:** Một số phiên bản plugin/module template thêm target build type, GMD, BuildConfig, plugin DSL khác. Mục tiêu của hai đoạn là cho biết rõ **app tiêu thụ rules**, **generator tạo rules**; không coi ví dụ là nguyên một Gradle file có thể build trong mọi repo.

## 7. Chuẩn bị fixture Room trước khi thu thập code paths

Generator phải tương tác như người dùng, nhưng **trạng thái đầu vào phải có thể tái tạo**. Với Study Notes:

~~~text
Profile fixture V1
  accountScopeKey = scope-A (phiên local test)
  notes count = 500 chính xác
  note-17:
    title = "Room và Flow"
    content = "Đọc nội dung ghi chú số 17."
    localRevision = 4
  list ordering = deterministic; note-17 nhìn thấy hoặc có
      cách scroll/find rõ ràng theo UI
  network = OFFLINE
  pending outbox = 0 (không cần sync cho journey chỉ đọc)
  WorkManager = bị constraint chặn, không crash/đợi HTTP
  preferences/theme/font = cố định
~~~

**Không trộn dữ liệu của tài khoản thật** vào benchmark: fake account/notes không chứa secret; không đưa text note người dùng vào test assets hoặc trace. Nếu app cần auth, dùng test-only login/session setup an toàn trong build/profile variant, không hardcode production token trong `BuildConfig`.

### Quy trình tạo fixture đáng tin

1. Trong bước setup **ngoài profileBlock** nếu khả thi, reset dữ liệu test ở đúng app variant và nạp 500 note bằng seed **idempotent**.
2. Kiểm **có đúng 500 note**, note-17 tồn tại, Room Flow phát `Loaded`.
3. Kiểm session test đúng `scope-A`; nếu không, **fail sớm** thay vì profile một màn login/empty.
4. Cố định sorting để note-17 được tìm bằng tag/text đúng quy trình; tránh dùng tọa độ đoán.
5. Tránh đồng bộ server khi khởi động làm thay dữ liệu bất định. Nếu muốn profile journey “mở note từ remote”, tạo **kịch bản khác** với fake/stable server, không gọi nó là offline local.
6. Đảm bảo lần collect lặp lại không tự **nhân 500 note thành 1.000/1.500** hoặc giữ điều hướng ở detail từ iteration trước.

### Đừng seed bằng cơ chế production nguy hiểm

Có thể dùng test-only dependency injection/seed command hoặc prepackaged DB được kiểm soát; tuyệt đối không tạo public exported receiver `ACTION_SEED_DATABASE` chứa đặc quyền sản phẩm production. Nếu dùng một entrypoint test-only, chỉ bật ở non-minified profile-generation variant, gỡ khỏi release distribution, yêu cầu quyền/thẩm quyền rõ ràng.

**Nếu app khởi tạo Room trong Application**, đó là code path startup thật. Nhưng nếu app phải nạp 500 note bằng một câu lệnh seed mới mỗi lần profile, bạn đang thu thập **seed logic**, không phải trải nghiệm startup thường ngày; kết quả profile có thể chứa các phương thức không cần thiết.

## 8. Compose semantics: định danh list-ready, note row và detail-ready

**UI Automator** chạy ở process test, khác với Compose UI test thường dùng `createComposeRule`. Theo mặc định, `Modifier.testTag` không nhất thiết được UI Automator nhìn dưới dạng resource ID. Muốn `By.res("notes_list_ready")` hoạt động, bật **`testTagsAsResourceId = true` trên một ancestor** của các composable mục tiêu.

### Đặt tag tại thời điểm màn thực sự có thể dùng

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId

data class NotePreview(
    val id: String,
    val title: String
)

@Composable
fun NotesHomeForProfile(
    loaded: Boolean,
    notes: List<NotePreview>,
    onOpen: (String) -> Unit
) {
    Scaffold(
        modifier = Modifier.semantics {
            testTagsAsResourceId = true
        }
    ) { padding ->
        if (!loaded) {
            Text("Đang tải ghi chú")
        } else {
            LazyColumn(
                modifier = Modifier.testTag("notes_list_ready"),
                contentPadding = padding
            ) {
                items(notes, key = { it.id }) { note ->
                    NoteRowForProfile(
                        note = note,
                        onClick = { onOpen(note.id) }
                    )
                }
            }
        }
    }
}
~~~

Trong app thực, `NoteRowForProfile` là composable row có clickable semantics và tag ổn định **theo ID fixture**. Ví dụ:

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun NoteRowForProfile(
    note: NotePreview,
    onClick: () -> Unit
) {
    Column(
        modifier = Modifier
            .testTag("note_row_" + note.id.removePrefix("note-"))
            .clickable(onClick = onClick)
    ) {
        Text(note.title)
    }
}
~~~

Khi note ID `note-17`, tag trở thành `note_row_17`. Trong **fixture**, ta bảo đảm note-17 nằm ở viewport đầu hoặc cuộn đến bằng thao tác xác định. `LazyColumn` chỉ compose các mục đang hiện trên màn, nên **chờ một row ngoài màn có thể timeout**; không giả định 500 node đều tồn tại cùng lúc.

### Detail-ready khi đã có nội dung từ Room

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun NoteDetailForProfile(
    isLoaded: Boolean,
    noteId: String,
    title: String,
    content: String
) {
    if (!isLoaded) {
        Text("Đang đọc ghi chú")
        return
    }

    Column(
        modifier = Modifier.testTag("note_detail_ready")
    ) {
        Text(title)
        Text(content)
    }
}
~~~

**Không chỉ dựa vào flag `isLoaded` của một request sai account:** ứng dụng phải lọc theo `scope-A/note-17`, quyền đọc và revision hợp lệ. Trong test có thể assert text của detail đúng fixture trước khi chấp nhận generator thành công. Tag là **dấu hiệu UI đã load**, không thay thế điều kiện bảo mật.

Nếu list có trạng thái **empty hợp lệ**, có thể thêm `empty_state_ready` và thiết kế kịch bản riêng; ca này yêu cầu **500 note** nên test phải thất bại nếu thấy empty view. Đừng làm profile generator PASS bằng cách chờ mọi node bất kỳ có mặt.

### TTFD cho lần mở đầu

Nếu muốn đo **Time to Full Display**, Compose có thể dùng `ReportDrawnWhen` theo điều kiện list local đã sẵn:

~~~kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.runtime.Composable

@Composable
fun NotesHomeRoute(state: NotesUiState) {
    ReportDrawnWhen { state.isLoadedFromRoom }
    // Render NotesHomeForProfile...
}
~~~

`NotesUiState` là kiểu do app định nghĩa. Việc báo fully drawn phải khớp mục tiêu UX; nếu luôn true khi skeleton vừa xuất hiện, TTFD sẽ đẹp giả. Báo hoàn tất không nên phụ thuộc Google Play/server khi mục tiêu là **đọc offline từ Room**.

## 9. Generator thứ nhất: mở app tới danh sách ghi chú

`BaselineProfileRule.collect` thu thập profile khi chạy **CUJ-S1**. Tham số `includeInStartupProfile = true` có nghĩa code path liên quan khởi động cũng được đưa vào **Startup Profile** để tối ưu DEX layout khi build. Chỉ dùng cho hành trình liên quan màn đầu tiên.

~~~kotlin
package com.example.studynotes.baselineprofile

import androidx.benchmark.macro.junit4.BaselineProfileRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Until
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

private const val TARGET_PACKAGE =
    "com.example.studynotes"
private const val READY_TIMEOUT_MS = 10_000L

@LargeTest
@RunWith(AndroidJUnit4::class)
class NotesBaselineProfileGenerator {

    @get:Rule val rule = BaselineProfileRule()

    @Test
    fun startupNotesList() = rule.collect(
        packageName = TARGET_PACKAGE,
        includeInStartupProfile = true,
        maxIterations = 15,
        stableIterations = 3
    ) {
        pressHome()
        startActivityAndWait()

        check(
            device.wait(
                Until.hasObject(By.res("notes_list_ready")),
                READY_TIMEOUT_MS
            )
        ) { "Danh sách 500 ghi chú chưa sẵn" }

        check(
            device.hasObject(By.res("note_row_17"))
        ) { "Không thấy note-17 trong fixture" }
    }
}
~~~

**Đoạn mã giả định fixture đã được chuẩn bị từ trước** và list note-17 ở viewport đầu. Khi implementation thật không bảo đảm hàng này nhìn thấy, dùng một **thao tác scroll xác định** để locate, nhưng cần cân nhắc: kéo list dài trong **startup test `includeInStartupProfile=true`** sẽ vô tình đưa thao tác cuộn sau startup vào Startup Profile. Tốt hơn là kiểm tính sẵn sàng của danh sách ở CUJ startup, và để hành trình scroll/tap cho test đọc riêng.

`BaselineProfileRule.collect` có `maxIterations` và `stableIterations` nhằm thu thập quy tắc ổn định qua các lần chạy. **Không tự điền `iterations = 10` giống `MacrobenchmarkRule.measureRepeated`; API này dùng tham số khác.** Nếu profile thu thập không ổn định hoặc test timeout, sửa fixture/selector thay vì hạ threshold/số lần đến khi nó “xanh”.

### Tại sao đợi list-ready sau startActivityAndWait?

`startActivityAndWait()` đợi app start và frame Activity cơ bản, nhưng **Room Flow có thể tải tiếp**. Nếu bỏ `Until.hasObject("notes_list_ready")`, code query/transform/render list có thể chưa được thực thi khi test kết thúc, khiến Baseline Profile chỉ bao phủ Activity skeleton/initial composition. Mục tiêu đúng là **startup tới nội dung danh sách dùng được**, không phải startup tới logo.

### Cảnh báo cấp quyền và login

Nếu generator mở màn xin permission hoặc đăng nhập bất ngờ, `notes_list_ready` không xuất hiện nên test **phải FAIL**. Không tự click “Allow” trong generator mà không xác định chính sách permission, vì UI system dialog có thể thay đổi theo Android version. Chuẩn bị permission/test session hợp lệ trước; với luồng onboarding thực tế quan trọng, tạo CUJ riêng.

## 10. Generator thứ hai: chạm note-17 và đọc detail

Cuộn/chọn ghi chú sau khi home đã sẵn là **một CUJ ngoài startup**. `includeInStartupProfile = false` giúp Startup Profile chỉ tập trung lúc mở app. **Baseline Profile vẫn ghi nhận toàn bộ phương thức được thực thi** trong `profileBlock` của CUJ này, bao gồm startup cần để vào list nếu block có gọi `startActivityAndWait()`.

Thêm method vào **cùng class generator**:

~~~kotlin
@Test
fun openAndReadNote17() = rule.collect(
    packageName = TARGET_PACKAGE,
    includeInStartupProfile = false,
    maxIterations = 15,
    stableIterations = 3
) {
    pressHome()
    startActivityAndWait()

    check(
        device.wait(
            Until.hasObject(By.res("notes_list_ready")),
            READY_TIMEOUT_MS
        )
    ) { "Danh sách chưa sẵn để chọn ghi chú" }

    val row = requireNotNull(
        device.findObject(By.res("note_row_17"))
    ) { "Không tìm thấy note-17 ở viewport đầu" }

    row.click()

    check(
        device.wait(
            Until.hasObject(By.res("note_detail_ready")),
            READY_TIMEOUT_MS
        )
    ) { "Chưa mở được màn chi tiết note-17" }

    check(
        device.hasObject(
            By.text("Đọc nội dung ghi chú số 17.")
        )
    ) { "Detail sai nội dung fixture" }
}
~~~

**Ý nghĩa của code:** Đây là method **thu thập phương thức ART** qua thao tác mở detail, không phải script đo “màn detail mất bao nhiêu ms”. Chờ tối đa 10 giây là **timeout để phát hiện lỗi fixture/luồng**, không phải ngưỡng hiệu năng được chấp nhận. Thời gian mở detail phải đo riêng bằng Macrobenchmark hoặc trace khi so profile None/Require.

### Chọn row nằm ngoài màn thế nào?

Nếu note-17 không ở viewport đầu, đừng gọi `findObject(By.res("note_row_17"))` rồi coi null là lỗi app. Tạo một helper UI Automator cho phép:

1. Xác nhận `notes_list_ready`.
2. Lưu điều kiện list đang ở đầu/cuộn reset được.
3. Kéo list theo hướng và số lần giới hạn, kiểm `note_row_17` xuất hiện.
4. Nếu không thấy sau ngưỡng lượt, FAIL để điều tra fixture/sorting.
5. Click đúng row; không click tọa độ tuyệt đối có thể trỏ sang note khác trên màn 60Hz/120Hz hoặc khi font scale khác.

Ví dụ helper trong profile test module:

~~~kotlin
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until

fun UiDevice.findNote17AfterScroll(
    maxSwipes: Int = 8
): androidx.test.uiautomator.UiObject2 {
    val list = requireNotNull(
        findObject(By.res("notes_list_ready"))
    )

    repeat(maxSwipes + 1) { attempt ->
        findObject(By.res("note_row_17"))?.let {
            return it
        }
        if (attempt < maxSwipes) {
            list.setGestureMargin(displayWidth / 5)
            list.scroll(Direction.DOWN, 0.8f)
            waitForIdle()
        }
    }
    error("Không tìm thấy note-17 sau số lượt scroll cho phép")
}
~~~

`UiObject2.scroll(Direction, percent)` cuộn theo **mức phần trăm tương đối trong vùng UI**, không phải danh sách 500 mục chắc chắn hiển thị theo cùng tốc độ trên mọi DPI. Để có profile ổn định, tốt nhất cố định sorting/fixture để note-17 nằm ở một vị trí dễ tìm hoặc thiết kế entrypoint điều hướng có thể lặp lại mà vẫn tương đương user journey.

**Không profile một trang detail sai dữ liệu rồi nói đã thành công:** text content fixture là một assert bổ sung để đảm bảo không chạm vào note của tài khoản khác. Với nội dung thật, không ghi note text vào test logs; chỉ dùng dữ liệu giả.

## 11. Sơ đồ thứ tự hành trình và những phần không nên thu

~~~mermaid
sequenceDiagram
    participant G as Generator test process
    participant A as Android/Study Notes
    participant V as ViewModel/Flow
    participant DB as Room
    participant P as ART profile recorder

    Note over G,P: Fixture 500 notes, account A, offline
    G->>A: startActivityAndWait()
    A->>V: Khởi tạo màn list
    V->>DB: Query local notes
    DB-->>V: 500 notes
    V-->>A: State Loaded
    A-->>G: notes_list_ready
    P->>P: Thu code paths startup + Compose/Room
    G->>A: Click note_row_17
    A->>V: Navigation + detail ViewModel
    V->>DB: Query note-17 (scope-A)
    DB-->>V: Nội dung note-17
    V-->>A: Detail Loaded
    A-->>G: note_detail_ready
    P->>P: Thu code paths detail + text rendering
    Note over G,P: Gradle plugin gom rules/variant sau test
~~~

### Code paths cần có

- App initialization và Activity/Compose setup thiết yếu.
- Room database/query để tải danh sách local.
- ViewModel/Flow mapping để hiển thị trạng thái loaded.
- `LazyColumn` composition/layout cần cho danh sách.
- Navigation list → detail.
- Đọc Room note-17; Compose text rendering và phần logic đọc được thực thi.

### Code paths không phải mục tiêu của bài

- Login giả/lấy token bên ngoài app.
- WorkManager sync/upload đang offline hay retry liên tục.
- Media player/audio recorder/editor khi user chỉ **đọc**.
- Mua hàng Google Play/entitlements không thuộc CUJ.
- Database migration/seed data chạy một lần trong instrumentation setup.
- Debug-only feature flag, idling tool hoặc fake logic chỉ có ở test app.

**Nếu những code path không liên quan liên tục xuất hiện trong profile**, đó có thể là dấu hiệu test không cô lập đúng hành trình. Không cắt bỏ class/method bằng filter tùy tiện nếu chưa điều tra vì có thể loại code thật sự quan trọng.

## 12. Stable collection: kiểm đầu vào trước khi mừng file được sinh

Một generator có thể hoàn thành lệnh Gradle và tạo file, nhưng profile vẫn yếu nếu automation chỉ mở màn splash. Hãy đặt **chốt kiểm**:

| Chốt | Cách xác nhận |
| --- | --- |
| S1 bắt đầu đúng trạng thái app | Không có detail cũ, session A, dữ liệu 500 |
| S1 không dừng ở splash | `notes_list_ready` được render |
| R1 click đúng hàng | UI Automator tìm `note_row_17` |
| R1 đã load Room detail | `note_detail_ready` + text fixture |
| S1 được đánh dấu startup | `includeInStartupProfile = true` |
| R1 không bị đánh dấu startup | `includeInStartupProfile = false` |
| Một journey không làm biến dạng fixture | Sau test vẫn 500 note, không tạo R5 |
| Profile không quá rộng/rỗng | Generated rules có nội dung và code paths hợp lý |
| Không có lỗi runner | Log/Gradle task báo PASS, không chỉ có file cũ |
| Không có trace chứa PII | Fixture giả, test artefacts được bảo vệ |

### Tránh việc profile sai do thay đổi UI

Nếu `LazyColumn` được đổi thành Paging, `note_row_17` có thể chưa hiện và test fail. Đó là tín hiệu **cần cập nhật generator cùng UI**, không phải lý do bỏ check cho mọi màn. Nếu màn detail chuyển sang layout hai pane trên tablet, profile generator cần kịch bản **thiết bị màn lớn** riêng nếu đây là user cohort đáng kể; không cưỡng ép test điện thoại chọn một row rồi kết luận toàn bộ giao diện adaptive đã được profile.

### Vì sao không dùng sleep 5 giây?

~~~kotlin
// PHẢN VÍ DỤ: đợi tùy ý, có thể vẫn đang loading.
Thread.sleep(5_000)
~~~

Không có quan hệ bảo đảm giữa 5 giây và Room Flow/Compose completion trên emulator đang bận. Dùng `Until.hasObject` của UiAutomator, thêm assert dữ liệu đúng. Timeout chỉ là ranh giới phát hiện lỗi, không thay thế marker hoàn tất.

## 13. Thiết bị tạo profile: connected API 33+ hoặc GMD AOSP

Theo tài liệu Android hiện hành, có thể sinh profile trên **thiết bị root** (emulator/managed device AOSP) hoặc nhiều **thiết bị Android 13/API 33+ không root** với Macrobenchmark phiên bản đủ mới. Một số ROM có chặn quyền profile generation; nếu generator fail do permission, xác minh thiết bị/Developer Options thay vì đổi luật bảo mật app.

### Đường A — Thiết bị connected

~~~kotlin
// baselineprofile/build.gradle.kts
baselineProfile {
    useConnectedDevices = true
}
~~~

- Kiểm `adb devices` thấy đúng thiết bị đang kết nối; có thể có nhiều thiết bị gây nhầm.
- Nếu thiết bị API thấp và không root, generator có thể không được quyền profile capture.
- Nếu test bám API 33+, không tự kết luận mọi OEM thiết bị đều cho phép.
- Dùng máy vật lý **cho đo tác động** trên cohort thực, nhưng không bắt buộc chính máy đó phải sinh rules.

### Đường B — Gradle Managed Device API 31 với AOSP image

~~~kotlin
// Mảnh cấu hình trong baselineprofile/build.gradle.kts
android {
    testOptions.managedDevices.devices {
        create<com.android.build.api.dsl.ManagedVirtualDevice>(
            "pixel6Api31"
        ) {
            device = "Pixel 6"
            apiLevel = 31
            systemImageSource = "aosp"
        }
    }
}

baselineProfile {
    managedDevices += "pixel6Api31"
    useConnectedDevices = false
}
~~~

Đoạn này minh họa syntax Gradle Managed Devices của AGP hiện đại; kiểm API DSL của phiên bản dự án nếu có lỗi compile. **Dùng image `aosp`** để có môi trường phù hợp quyền root cho API 31; image Google Play thường không root. Không lấy benchmark latency của GMD như chỉ số đại diện máy người dùng vì hiệu năng phụ thuộc CPU/GPU/disk của host.

### Quy trình chọn

| Mục đích | Thiết bị phù hợp |
| --- | --- |
| Generator trong CI tái tạo đều | **GMD AOSP** với config cố định |
| Generator nhanh bằng máy đang kết nối | Root/API 33+ phù hợp, verify permissions |
| Xác nhận hiệu năng startup | **Điện thoại vật lý** cohort thấp/trung/cao |
| Xác nhận scroll và jank | Thiết bị 60Hz/90Hz/120Hz đại diện |
| Xác nhận app trên API 24–27 | Thiết bị/emulator API thấp với ProfileInstaller và kiểm thực |
| Xác nhận Google Play install | **Internal testing track** hoặc track phù hợp, không chỉ debug install |

**Không đợi đến khi cần release mới kiểm test generator:** Có thể chạy định kỳ trước khi merge thay đổi lớn ở navigation/Compose, vì test sẽ lộ selector/fixture đã stale sớm.

## 14. Chạy Gradle generation và kiểm đúng biến thể

Sau khi module generator đã biên dịch và fixture sẵn sàng, chạy **tác vụ do Baseline Profile Gradle plugin tạo ra**. Ví dụ khi có release variant:

~~~bash
# Linux/macOS, hoặc dùng gradlew.bat trên Windows.
./gradlew :app:generateBaselineProfile

# Nếu project tạo task riêng theo release variant:
./gradlew :app:generateReleaseBaselineProfile

# Sau khi rules đã được sinh và lưu:
./gradlew :app:assembleRelease
~~~

**Đây là lệnh hướng dẫn, không phải lệnh đã được thực thi trong bài.** Nếu build có product flavors, tên task có thể là `generateFreeReleaseBaselineProfile` hoặc `generatePaidReleaseBaselineProfile`. Hãy dùng Gradle tasks do plugin/version hiện tại liệt kê, không đoán task mới không có.

### Khi `saveInSrc = true`, `mergeIntoMain = false`

Output điển hình:

~~~text
app/
  src/
    release/
      generated/
        baselineProfiles/
          baseline-prof.txt
          startup-prof.txt  (nếu tạo Startup Profile)
~~~

Nếu `mergeIntoMain = true`, file có thể nằm ở:

~~~text
app/src/main/generated/baselineProfiles/baseline-prof.txt
~~~

Với `saveInSrc = false`, các output được giữ trong thư mục trung gian của build và vẫn có thể được tích hợp theo plugin, nhưng không tự xuất hiện trong Git source. **Output chính xác phụ thuộc plugin, variant và `baselineProfileOutputDir`**, nên kiểm log và tài liệu cấu hình thay vì hardcode đường dẫn rồi báo profile mất.

### Bốn kiểm tra cần có sau generation

1. **Gradle task PASS**: test S1/R1 chạy thật, không bị skip bởi filter runner.
2. **File vừa được sinh trong build hiện tại**: modified time/commit phù hợp; không đọc file cũ của build trước rồi tưởng thành công.
3. **Profile không rỗng** và có các line rule thuộc code paths ứng dụng/phụ thuộc mà hành trình dùng. Không nên đếm mỗi dòng và gọi số dòng lớn hơn là profile tốt hơn.
4. **Startup và read được phân loại đúng**: `startup-prof.txt` chỉ có startup-essential paths từ test `includeInStartupProfile=true`; `baseline-prof.txt` có cả startup và chi tiết.

### Rules text có hình dạng gì?

Đoạn sau chỉ mô tả **dạng minh họa** của phương thức/profile rules, không phải output thực được tạo từ Study Notes:

~~~text
HSPLcom/example/studynotes/MainActivity;->onCreate(Landroid/os/Bundle;)V
HSPLcom/example/studynotes/ui/NotesHomeKt;->NotesHomeScreen(...)V
PLcom/example/studynotes/ui/NoteDetailKt;
~~~

**Không sao chép ba dòng này làm file profile production.** Quy tắc thật phải có descriptor JVM/DEX hợp lệ do generator sinh; dấu `...` ở dòng ví dụ không là signature hợp lệ. Tài liệu ví dụ dùng dạng rules như `Lcom/example/Class;` và method signatures, có thể chứa prefix flags `H/S/P` cho hot/startup/post-startup. Đừng giải thích rằng chỉ cần 1 dòng chứa `MainActivity` thì đã tối ưu toàn bộ Compose.

### Có nên commit file profile?

**Có thể**, nếu team muốn review/trace profile theo commit, dùng `saveInSrc=true` và commit cùng thay đổi code. Nhưng cần:

- Tránh merge nhầm profile của `demo` flavor vào `paid`.
- Không commit profile output cũ khi đã đổi navigation/code path.
- Không để generator phụ thuộc vào một service production chạy ngoài kiểm soát.
- Review diff dựa vào thay đổi app/CUJ; số dòng tăng đột biến cần điều tra.
- CI có thể sinh profile trên GMD ở checkpoint định kỳ; nếu không commit, phải bảo đảm job release **có profile được sinh/đóng gói** đúng thời điểm.

### Tự động tạo khi assembleRelease

~~~kotlin
baselineProfile {
    automaticGenerationDuringBuild = true
}
~~~

Khi bật, build release có thể **khởi chạy test generator**, cần môi trường có thiết bị/GMD và làm pipeline build tốn thời gian hơn. Đây không phải yêu cầu bắt buộc cho mọi `assembleRelease`. Với đội có CI, có thể chọn **generation tường minh định kỳ** và kiểm profile bundled trong release; tránh việc dev build release ở máy không có emulator rồi fail ngoài ý muốn.

Tài liệu: [Configure Baseline Profile generation](https://developer.android.com/topic/performance/baselineprofiles/configure-baselineprofiles).

## 15. Từ file text tới APK/AAB: không bỏ qua khâu đóng gói

Tài liệu Android mô tả luồng cơ bản:

~~~text
generator test
  -> build outputs: baseline-prof.txt (+ startup-prof.txt)
  -> target app module nhận rules theo variant
  -> AGP/R8 biên dịch/viết lại theo code release đã tối ưu
  -> binary baseline.prof được đóng gói
  -> installer / ART xử lý profile
~~~

### Kiểm trong APK Analyzer

Mở Android Studio → **Build → Analyze APK** và kiểm release artifact tương ứng:

| Artifact | Vị trí profile nhị phân cần tìm |
| --- | --- |
| **APK** | `assets/dexopt/baseline.prof` |
| **AAB** | `BUNDLE-METADATA/com.android.tools.build.profiles/baseline.prof` |

**Đây là điều kiện cần, không đủ.** Nếu không có `baseline.prof`, release artifact không chuyển được rules đến ART theo đường thông thường. Nếu có, vẫn cần biết **profile đã được cài/biên dịch** trên thiết bị mục tiêu và benchmark có thật sự sử dụng nó.

### Baseline Profile và Startup Profile đóng gói khác vai trò

`baseline-prof.txt` là text inputs cho ART profile compilation; `startup-prof.txt` giúp R8/D8 **sắp xếp DEX code** trong build. Đừng tìm `startup-prof.txt` dưới `assets/dexopt` rồi kết luận nó “mất”; input Startup Profile có thể đã được tiêu thụ ở bước build layout. Hai profile có thể cùng có nguồn từ test generator, nhưng không phải cùng một binary runtime artifact.

### Mismatch do R8/minification

Khi **thu thập**, app phải được dùng ở variant không bị obfuscate/optimize để generator nhận method names chính xác. Baseline Profile Gradle plugin xử lý bước non-minified generation variant khi dùng đúng workflow.

Khi **build release**, app nên áp dụng R8 minification/optimization theo chiến lược phát hành. R8 chuyển đổi/viết lại text profile rules để khớp code đã obfuscate và tối ưu. **Không cần tắt R8 ở release để “giữ cho profile hoạt động”**. Cách làm đó vừa đi ngược mục đích build được tối ưu, vừa có thể làm artifact lớn không cần thiết.

~~~kotlin
// app/build.gradle.kts — chỉ minh họa release policy.
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            // proguardFiles(...): khai báo theo app hiện có.
        }
    }
}
~~~

Nếu từng tùy biến pipeline build ngoài Gradle plugin, cần bảo đảm **unobfuscated rules capture** và **release R8 rules rewrite** vẫn đi cùng nhau; không copy rules từ package/signature đã obfuscate của bản A sang bản B khác rồi hy vọng ART tự map.

### Kích thước profile

Theo tài liệu Baseline Profiles, binary `baseline.prof` phải phù hợp giới hạn công cụ/ART (tài liệu mô tả giới hạn **1,5 MB**). **Profile càng to không phải càng tốt**; tập rules phình ra vì generator click mọi màn có thể gây tác dụng ngược cho thời gian build/code layout/coverage. Ưu tiên **hai CUJ quan trọng** đúng thực tế trước khi thêm đường hiếm sử dụng.

## 16. Kiểm tra ProfileVerifier và trạng thái dexopt trên thiết bị

**Có profile trong APK** vẫn chưa chắc thiết bị đã compile theo profile. Trên thiết bị, có thể kiểm bằng **`androidx.profileinstaller.ProfileVerifier`** hoặc thông tin dexopt.

### Các trạng thái có ý nghĩa

| Tín hiệu | Ý nghĩa cần hiểu |
| --- | --- |
| `RESULT_CODE_COMPILED_WITH_PROFILE` | Đã compile với profile; tín hiệu tốt để đo |
| `RESULT_CODE_PROFILE_ENQUEUED_FOR_COMPILATION` | Profile đã được nhận/đưa vào hàng chờ, **chưa chắc có lợi ích AOT ngay** |
| `RESULT_CODE_NO_PROFILE` | Không tìm thấy profile đã được install; điều tra installer/packaging |
| `RESULT_CODE_ERROR_NO_PROFILE_EMBEDDED` | Build APK không có profile được nhúng |
| `RESULT_CODE_COMPILED_WITH_PROFILE_NON_MATCHING` | Có compilation với profile không khớp hoàn toàn; phần khớp có thể vẫn tối ưu |
| `RESULT_CODE_ERROR_UNSUPPORTED_API_VERSION` | ProfileVerifier không hỗ trợ API thiết bị hiện tại; không suy tất cả ProfileInstaller đều không hoạt động |

**Điểm tương thích:** ProfileVerifier được tài liệu mô tả hỗ trợ **Android 9/API 28+**, trong khi cơ chế **ProfileInstaller** có thể giúp các thiết bị **Android 7–8.1/API 24–27** ở đường profile install/background dexopt. Vì vậy không dùng một API verifier không hỗ trợ để kết luận app trên Android 8 “không bao giờ dùng profile”.

### Tích hợp ProfileInstaller vào target app

~~~kotlin
// app/build.gradle.kts — dùng version catalog trong project thật.
dependencies {
    implementation(
        "androidx.profileinstaller:profileinstaller:VERSION"
    )
}
~~~

Chỉ ví dụ, thay `VERSION` bằng phiên bản tương thích thực. Một số app đã nhận dependency transitively; kiểm dependency graph nếu cần, không tự áp một version xung đột. ProfileInstaller cũng cung cấp cơ chế hỗ trợ cài/verify profile, đặc biệt ở install path không tự compile profile ngay.

### Diagnostic bằng adb

~~~bash
# Lệnh ví dụ, cần adb và app test đã cài trên thiết bị.
adb shell dumpsys package dexopt

# Trên thiết bị và test environment phù hợp, có thể
# yêu cầu background compilation cho app:
adb shell cmd package compile -r bg-dexopt com.example.studynotes
~~~

Output `dumpsys package dexopt` có thể chứa trạng thái như `speed-profile` hoặc `verify` và lý do `bg-dexopt/install-dm/cmdline`. Cần đọc cả **status + reason + API/device**, không coi `speed-profile` là chắc chắn **đúng profile mới được tạo** nếu không kiểm build/package/variant. `verify` không nhất thiết nghĩa artifact thiếu profile; nó có thể còn trong hàng chờ.

**Không force-compile một bản rồi so với bản chưa compile** nếu mục tiêu so A/B. `CompilationMode` trong Macrobenchmark giúp kiểm trạng thái compilation một cách có chủ đích, tránh “test B hôm nay đã AOT nhưng A hôm qua chưa” gây kết luận sai.

Tài liệu: [Debug Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/debug-baseline-profiles).

## 17. Macrobenchmark đối chứng: None vs Require trên cùng ứng dụng

Generator dùng `BaselineProfileRule` để **thu rules**; đo hiệu năng phải dùng **`MacrobenchmarkRule.measureRepeated`**. Một cách học tác dụng AOT của Baseline Profile là so:

- `CompilationMode.None()`: reset compilation trước lần chạy; JIT vẫn có thể hoạt động.
- `CompilationMode.Partial(BaselineProfileMode.Require)`: biên dịch theo Baseline Profile được đóng gói; yêu cầu profile hiện diện, tránh tình huống không có profile mà vẫn âm thầm đo.
- Giữ **cùng APK target**, cùng thiết bị, dataset và startup mode; hai lần benchmark thay **compilation condition** là biến thí nghiệm có chủ đích.

### Benchmark cho cold startup

~~~kotlin
package com.example.studynotes.baselineprofile

import androidx.benchmark.macro.BaselineProfileMode
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class NotesStartupBenchmarks {

    @get:Rule val benchmark = MacrobenchmarkRule()

    @Test
    fun startupNoPrecompile() = runStartup(
        CompilationMode.None()
    )

    @Test
    fun startupWithBaselineProfile() = runStartup(
        CompilationMode.Partial(
            BaselineProfileMode.Require
        )
    )

    private fun runStartup(mode: CompilationMode) {
        benchmark.measureRepeated(
            packageName = "com.example.studynotes",
            metrics = listOf(StartupTimingMetric()),
            compilationMode = mode,
            startupMode = StartupMode.COLD,
            iterations = 10,
            setupBlock = {
                pressHome()
                // Fixture 500 notes đã nạp sẵn bên ngoài benchmark.
            }
        ) {
            startActivityAndWait()
        }
    }
}
~~~

**Giới hạn quan trọng:**

- Nếu dùng `StartupTimingMetric.timeToFullDisplayMs`, app phải gọi signal fully drawn **khi nội dung danh sách thực sự sẵn**, ví dụ `ReportDrawnWhen`. `StartupTimingMetric` luôn có giới hạn metric theo cấu hình/app state; không tự tạo số TTFD nếu app không báo đúng.
- `BenchmarkRule`/`MacrobenchmarkRule` chỉ đo phần đã được định nghĩa, **không kiểm nội dung 500 note** trừ khi setup/harness làm rõ fixture. Nên có assertion/fixture preflight bên ngoài lần đo để tránh cảnh danh sách trống nhưng startup “nhanh”.
- Test cần chạy trên **thiết bị vật lý** cho kết luận hiệu năng người dùng; emulator có thể dùng khói thử (smoke) nhưng không là bằng chứng cuối.
- Chạy trên cùng release-like build, không bật debugger/CPU method tracing nặng. Kết quả còn phụ thuộc device/API/thermal/data.
- `BaselineProfileMode.Require` có thể FAIL nếu target APK chưa có ProfileInstaller/embedded profile hoặc build không tương thích. **Đó là kết quả cần điều tra**, không nên đổi sang mode fallback rồi báo đã đo được lợi ích profile.

### Hai loại so sánh không được trộn

| Thí nghiệm | A | B | Điều có thể kết luận |
| --- | --- | --- | --- |
| **AOT compilation benefit** | Cùng APK + `None()` | Cùng APK + `Partial(Require)` | Tác động **của compilation mode/profile** trên artifact đó |
| **Code optimization benefit** | Code version cũ, cùng compilation policy | Code version mới, cùng compilation policy | Tác động của **bản code** trong policy đó |
| **New profile benefit** | Same code, build không profile hoặc profile cũ | Same code, build với profile mới | Tác động **profile packaged**, phải kiểm artifacts không có biến phụ |
| **Play release field effect** | Người dùng phiên bản cũ | Người dùng phiên bản mới | Quan sát field; cần kiểm device mix, OS, release distribution |

Nếu dùng **A (None)** và **B (Partial)** để kết luận “code mới của chúng tôi nhanh hơn” là sai: code không đổi trong thí nghiệm đó. Ngược lại nếu phiên bản code mới thêm cache/đổi Room query, tác động không thể tự gán cho Baseline Profile.

## 18. Đọc chi tiết cần metric riêng: không lấy TTID thay toàn bộ CUJ

Startup TTID/TTFD đo việc app mở, còn **CUJ-R1** là từ lúc user chạm note-17 tới khi màn chi tiết có nội dung. Đối với route detail, có thể đo:

- **Tap-to-detail-content-ready**: từ event user click tới khi nội dung của note-17 thực sự hiển thị (định nghĩa điểm kết thúc bằng marker/render).
- **FrameTimingMetric** quanh navigation và render để xem jank do code chưa AOT; `frameOverrunMs` là metric đáng xem trên **API 31+**.
- `TraceSectionMetric` nếu app tự đặt trace section đúng ranh giới; `Perfetto FrameTimeline` để giải thích spike.
- **Room SELECT latency** như metric phụ: không suy “profile không hiệu quả” chỉ từ query disk I/O vốn không được AOT làm nhanh một cách trực tiếp.
- **Correctness guardrails**: đúng note-17, đúng account, không làm lạc route, không làm app đợi network.

### Macrobenchmark skeleton cho detail render

~~~kotlin
import androidx.benchmark.macro.BaselineProfileMode
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Until

fun measureReadNote(
    rule: MacrobenchmarkRule,
    mode: CompilationMode
) {
    rule.measureRepeated(
        packageName = "com.example.studynotes",
        metrics = listOf(FrameTimingMetric()),
        compilationMode = mode,
        iterations = 10,
        startupMode = null,
        setupBlock = {
            pressHome()
            startActivityAndWait()
            check(
                device.wait(
                    Until.hasObject(By.res("notes_list_ready")),
                    10_000L
                )
            )
            // Phải bảo đảm list đang ở đầu, note-17 thấy được
            // trước mỗi iteration.
        }
    ) {
        val row = requireNotNull(
            device.findObject(By.res("note_row_17"))
        )
        row.click()
        check(
            device.wait(
                Until.hasObject(By.res("note_detail_ready")),
                10_000L
            )
        )
    }
}
~~~

**Không gọi đoạn này là đo tap-to-ready bằng `FrameTimingMetric`**: nó đo **phân phối frame** trong phần measure block. Để có một con số **tap-to-ready**, cần thêm custom tracing/monotonic timestamp với ranh giới rõ hoặc metric chuyên biệt. `startActivityAndWait` và fixture setup nằm **ngoài measure block**, tránh đo cả startup vào gesture detail.

**Đo đúng ở cùng trạng thái list:** Nếu lần đầu note-17 ở viewport đầu, lần sau app nhớ navigation/scroll ở cuối hoặc process còn ở detail, benchmark phải reset route/dữ liệu. Nếu không, phép so sai ngay cả khi các hàm trả về số hợp lệ.

### Điều kiện thành công của CUJ-R1

~~~text
1. App mở danh sách đã loaded 500 note.
2. UI Automator tìm đúng note_row_17.
3. Click phát navigation đúng một lần.
4. note_detail_ready xuất hiện với nội dung fixture.
5. Render không có crash/ANR.
6. FrameTimingMetric/trace cho biết thay đổi về độ mượt.
7. Room và outbox không bị sửa chỉ vì hành vi đọc.
~~~

**Nếu thao tác đọc tự mở WorkManager sync ngay khi có mạng**, đó là hành vi runtime cần đo/kiểm riêng. Trong case offline này, không đợi server ACK. Không “đạt profile” bằng cách ngắt toàn bộ data layer hoặc bỏ loading/correctness constraints.

## 19. Tương thích Android và phân phối qua Google Play

Baseline Profile không có một “đường sử dụng duy nhất” cho mọi hệ điều hành. Hành vi phụ thuộc **ART/API level, kênh cài đặt và trình quản lý profile**.

| Nhóm Android | Cơ chế điển hình | Điều cần kiểm |
| --- | --- | --- |
| **Android 5–6 (API 21–23)** | ART dùng hình thức AOT khác; không áp dụng cùng cơ chế Baseline Profile như 7+ | Tương thích chức năng; không hứa cải thiện Baseline Profile như API mới |
| **Android 7–8.1 (API 24–27)** | `androidx.profileinstaller` có thể cài rules sau lần mở đầu, ART compile khi đến chu kỳ tối ưu phù hợp | Không tự hứa lợi ích đầy đủ ngay first-ever launch |
| **Android 9+ (API 28+)** | Play/ART hỗ trợ đường Baseline + Cloud Profiles/compilation trên các tình huống phân phối phù hợp | Kiểm file embedded, cài đặt/compilation thực và rollout |
| **Android 12/API 31+** | Có thể đo `FrameTimingMetric.frameOverrunMs` trong Macrobenchmark | Không ép metric này cho thiết bị API thấp không hỗ trợ |
| **Android 13/API 33+** | Nhiều thiết bị hỗ trợ profile collection không root qua Macrobenchmark mới | Hãng/ROM vẫn có giới hạn quyền; cần test thật |

**Không nhầm “ProfileVerifier hỗ trợ API 28+” với “profile chỉ hoạt động từ API 28+”.** ProfileInstaller đã được AndroidX dùng cho các phiên bản 24–27. Tuy nhiên thiết bị API thấp có thể áp dụng profile ở thời điểm khác và lợi ích của first launch không giống Play compile trên Android mới.

### Kênh phân phối cũng là biến thử nghiệm

- **Google Play release/track**: kiểm APK/AAB đã được build đúng, track tương ứng đã nhận package có Baseline Profile.
- **Internal testing track**: thích hợp để xác nhận đường phân phối thật ở phạm vi hạn chế.
- **Play internal app sharing**: tài liệu Android có ghi giới hạn hỗ trợ Baseline Profiles ở một số đường cài; không lấy kết quả internal app sharing làm bằng chứng tuyệt đối rằng release track hoạt động tương tự.
- **Cài bằng adb/Android Studio**: đường compilation/install có thể khác Play, nhất là AGP cũ. Dùng ProfileVerifier hoặc Macrobenchmark compilation mode để kiểm.
- **Store bên thứ ba/sideload**: có thể phụ thuộc ProfileInstaller và background dexopt; cần test theo kênh được app hỗ trợ.

Một report phải ghi **kênh cài đặt** nếu dùng kết quả ngoài thực tế. Không so một app tải Play đã compile với bản debug qua adb rồi tuyên bố release nhanh hơn 40% nhờ profile.

### ViewModel/Room/WorkManager không thay hợp đồng nghiệp vụ

Profile tối ưu **bytecode đã thực thi**, không thay cách dùng Repository. Đối với hành trình chỉ đọc, **không** tạo outbox R5 hay thay `syncedLocalRevision`. Nếu app thật có WorkManager nhận mạng đột ngột, profile test offline nên bảo đảm nó không làm thay fixture. Với quyền truy cập note của A/B, generator phải dùng account test phù hợp, không mở note cùng ID của B rồi gán code path đó là đúng nghiệp vụ.

### Kiến trúc đa thiết bị và foldables

Màn lớn có thể dùng list-detail hai pane; CUJ đọc khi ấy không phải tap row rồi push một detail route toàn màn. Nếu thiết bị màn lớn là user cohort quan trọng, hãy thêm một generator/benchmark path **màn lớn** phù hợp; đừng áp một kiểm tra `note_detail_ready` kiểu phone vào mọi layout rồi kết luận Baseline Profile không hoạt động. Tập rules có thể được merge theo variant; cần phân tách lợi ích/coverage của từng journey trong kết quả đo.

## 20. Đọc số liệu: profile có hiệu quả thật không?

Giả sử nhóm đã chạy **cùng APK Study Notes có Baseline Profile** trên D1, so `CompilationMode.None()` với `Partial(BaselineProfileMode.Require)`. Dữ liệu sau hoàn toàn **giả lập**; 5 lượt startup chỉ để minh họa phép tính, chưa đủ để suy toàn bộ người dùng.

### Cold startup D1 — các lượt giả lập

| Lượt | None: TTID (ms) | Partial Require: TTID (ms) |
| --- | ---: | ---: |
| 1 | 900 | 780 |
| 2 | 930 | 790 |
| 3 | 950 | 770 |
| 4 | 920 | 760 |
| 5 | 910 | 800 |

~~~text
None sorted:    [900, 910, 920, 930, 950] → median 920 ms
Require sorted: [760, 770, 780, 790, 800] → median 780 ms

Delta (Require − None) = 780 − 920 = −140 ms.
Mức giảm tương đối = (920 − 780) / 920 × 100
                   ≈ 15,22%.
~~~

**Kết luận giới hạn:** Với 5 phép đo giả lập trên D1, median TTID thấp hơn **140 ms (~15,2%)** khi bật profile-based precompilation. Đây chỉ là **tín hiệu có lợi trong cohort**; không tự khẳng định người dùng toàn cầu nhanh hơn 15,2% hoặc mọi máy đều có cùng mức lợi.

### Tổng hợp đa thiết bị trong một lô đo riêng

| Chỉ số | D1 4 GiB/60Hz/API33 | D2 8 GiB/90Hz/API34 | D3 12 GiB/120Hz/API35 |
| --- | ---: | ---: | ---: |
| TTID None median (ms) | 920 | 510 | 350 |
| TTID Require median (ms) | **780** | **495** | **355** |
| TTFD None median (ms) | 1380 | 820 | 580 |
| TTFD Require median (ms) | **1170** | **790** | **590** |
| R1 tap-to-detail-ready p95 None (ms) | 220 | 155 | 102 |
| R1 tap-to-detail-ready p95 Require (ms) | **175** | **143** | **100** |
| R1 `frameOverrunMs.p95` None | +8 | +4 | −1 |
| R1 `frameOverrunMs.p95` Require | **+3** | **+1** | **−2** |
| Save local p95 None (ms) | 135 | 90 | 65 |
| Save local p95 Require (ms) | **140** | **91** | **64** |
| Note/outbox correctness | 100% | 100% | 100% |

**Đọc bảng đúng cách:**

- **D1 TTID**: 920→780 ms là cải thiện rõ trong dữ liệu giả lập; TTFD 1.380→1.170 ms giảm 210 ms.
- **D2 TTID**: 510→495 ms giảm 15 ms, tương đối khoảng **2,94%**; nhỏ hơn D1, cần kiểm variance.
- **D3 TTID**: 350→355 ms **tăng 5 ms (~1,43%)**; không thể nói profile cải thiện startup ở mọi máy.
- **D1 detail p95**: 220→175 ms, giảm 45 ms tương đương khoảng **20,45%**, nhưng số p95 là tổng hợp từ một tập giả lập riêng, **không được suy ra từ 5 lần startup**.
- **D1 frame overrun p95**: +8→+3 ms; tail cải thiện 5 ms, nhưng p95 **vẫn trễ deadline**.
- **D1 Save p95**: 135→140 ms tăng 5 ms (~**3,70%**). Nếu guardrail giả lập cho phép tăng không quá **5%**, riêng dữ liệu này **chưa vượt**; vẫn cần đo lại để xem đây là noise.

### Percentile không thể bị “trung bình hóa”

**p95 D1 + D2 + D3 chia 3 không phải p95 của toàn bộ người dùng.** Nó thiếu raw samples và trọng số phân bố thiết bị. Chưa có telemetry phân phối thực thì báo theo từng cohort, không tính một con số “p95 toàn app” bằng trung bình ba phân vị.

### Không coi một lượt nhanh là bằng chứng

- **Median/p50** phản ánh thường gặp trong mẫu.
- **p95/p99** giúp nhìn tail (startup dài bất thường, jank).
- **Min/max** giúp phát hiện các lượt dị thường và thermal throttling.
- **Số lượt và biến thiên** quyết định mức chắc chắn; 5 lần chỉ là demo học thuật.
- **Benchmark trên emulator** có thể dùng smoke test nhưng không là kết luận về user experience phổ biến.
- **A/B cần cùng compiler mode trừ khi chính compiler mode là biến thí nghiệm**.

Báo cáo phù hợp sẽ viết: “Trên D1 ở fixture 500 note, bản Require cho median TTID thấp hơn; cần thêm repetitions và xác nhận artifact/cách cài đúng”. Báo cáo không phù hợp: “Baseline Profile chắc chắn tăng tốc ứng dụng 15,2% trên mọi thiết bị”.

## 21. Quy trình đưa generator vào CI và bảo trì qua các bản Android

**Không nên để một Baseline Profile sinh một lần rồi quên** khi code Compose/navigation/Room đổi liên tục. Một release policy có thể yêu cầu CI xác nhận profile không stale và benchmark không regression.

### Pipeline khuyến nghị

~~~mermaid
flowchart TD
    A["PR đổi Compose/Room/navigation"] --> B["Unit + UI correctness tests"]
    B --> C["Seed fixture scope-A / 500 notes"]
    C --> D["Chạy generator S1 + R1 trên GMD AOSP"]
    D --> E{"CUJs PASS, profile mới không rỗng?"}
    E -->|Không| F["Fail build / sửa fixture & selector"]
    E -->|Có| G["Merge rules đúng release variant"]
    G --> H["Assemble release-like APK/AAB"]
    H --> I{"APK/AAB có baseline.prof?"}
    I -->|Không| F
    I -->|Có| J["Benchmark physical device None vs Require"]
    J --> K["So TTID/TTFD + R1 jank + guardrails"]
    K --> L["Review kết quả/trace và phát hành có kiểm soát"]
~~~

### Các checkpoint quan trọng

1. **Unit/instrumentation correctness**: fixture note-17, Room query, Compose, navigation hoạt động. Generator không thay thế test chức năng.
2. **Profile generator**: cả S1 và R1 phải PASS, không chỉ startup skeleton; lưu output và báo variant.
3. **Profile packaging**: sau assemble, kiểm APK/AAB có `baseline.prof`; startup rules chỉ cho startup thật.
4. **Macrobenchmark**: chạy trên **thiết bị vật lý** representative; có None/Require, ≥ nhiều iterations và thermal control.
5. **Guardrails**: không tăng crash/ANR, memory leak, time-to-SavedLocal bất thường hoặc mất note/outbox.
6. **Review diff của profile**: profile changed do code mới? Nếu nhiều rule biến mất, có thể selector/fixture bị sai.
7. **Phát hành qua Google Play**: dùng track phù hợp; theo dõi **Android vitals startup/rendering** và rollback khi có regression.
8. **Lặp lại theo lần thay đổi code**: không cần tự động generate mọi debug build; có thể regenerate ở PR ảnh hưởng performance và trước release.

### Lưu metadata để kết quả có thể lặp lại

~~~json
{
  "module": "ANDROID_APPLICATION_DEVELOPMENT",
  "appId": "com.example.studynotes",
  "journey": "CUJ-S1+CUJ-R1",
  "fixture": "scope-A / 500 local notes / note-17",
  "build": "release-like",
  "profileVariant": "release",
  "generationDevice": "GMD AOSP API 31",
  "benchmarkDevice": "D1 physical API 33, 60Hz, 4 GiB",
  "compilationComparison": "None vs Partial(Require)",
  "network": "offline",
  "iterations": 10,
  "artifacts": [
    "baseline-prof.txt",
    "baseline.prof in release APK",
    "benchmark JSON and Perfetto trace"
  ]
}
~~~

**Đây là schema báo cáo nội bộ ví dụ**, không phải output JSON do AndroidX tạo sẵn. Trong report thật cần thêm build commit/hash, plugin/AGP version, device model/OS build, nhiệt, pin, thời điểm, thống kê sample và link artifacts. Không đính kèm dữ liệu ghi chú người dùng.

### Khi nào cần tạo profile lại?

- Đổi entrypoint từ splash → login → home.
- Đổi `LazyColumn` sang Paging/2-pane layout.
- Thay graph Navigation hoặc màn detail.
- Đổi cấu trúc ViewModel/DI làm startup path khác.
- Đổi Room entities/queries/migrations hoặc phương thức mapping data.
- Thêm đường đọc note rất phổ biến (ví dụ deep link tới detail).
- Nâng lớn Compose/Kotlin/AGP/ART toolchain làm code shape khác.
- Thêm flavors hay dynamic features thay code paths giữa các bản.

**Không có quy luật “profile file không thay đổi nghĩa là sai”**; thay đổi code có thể không ảnh hưởng phương thức được thu. Nhưng phải có generator test chạy thật, output khớp build và benchmark xác nhận, không chấp nhận một file cũ vô hạn chỉ vì Git diff sạch.

## 22. Ma trận kiểm tra Baseline Profile và những lỗi điển hình

Các case dưới đây dùng fixture **500 note, `scope-A/note-17`, offline** ở mục 2 trừ khi nêu rõ dữ kiện thay thế. Mỗi ca cần có **assert/artefact cụ thể**, không chỉ lời hứa “profile đã bật”.

| Mã | Tình huống | Kỳ vọng/tiêu chí đạt |
| --- | --- | --- |
| B01 | Tạo module bằng template | App được chọn đúng `:app`, module `:baselineprofile` được tích hợp |
| B02 | Profile plugin không được áp dụng ở app | CI/build phát hiện thiếu `baselineProfile(project(...))` |
| B03 | Generator `targetProjectPath` sai | Báo lỗi, không sinh profile cho app khác |
| B04 | Package generator khác `applicationId` thực | Fail CUJ hoặc xử lý đúng package variant |
| B05 | Generator chạy trên debug app để lấy release rules | Reject/đổi non-minified profile variant đúng |
| B06 | Đường generator root/API33+ không phù hợp | Chọn GMD AOSP hoặc thiết bị có quyền thu profile |
| B07 | GMD API31 dùng image Google Play không root | Chuyển sang AOSP/root phù hợp |
| B08 | Fixture chưa có 500 note | CUJ fail, không chấp nhận list rỗng là ready |
| B09 | Lần chạy sau seed nhân thành 1.000 note | Seed idempotent/reset, không gộp profile sai |
| B10 | Account hiện hành là scope-B | CUJ A fail; không đọc note B cùng ID |
| B11 | WorkManager cố đồng bộ khi offline | Không chờ HTTP, không biến đổi 500 note fixture |
| B12 | `startActivityAndWait()` trả nhưng list còn skeleton | Đợi `notes_list_ready`; không kết thúc S1 sớm |
| B13 | Test chỉ thấy splash và vẫn PASS | Sai, thiếu assert list loaded |
| B14 | S1 đánh dấu `includeInStartupProfile=true` | Các method startup được đưa vào Startup Profile |
| B15 | R1 đánh dấu `includeInStartupProfile=false` | Detail paths chỉ đóng góp Baseline Profile |
| B16 | Test R1 đưa scroll dài vào Startup Profile | Không làm vậy trừ khi thuộc initial display |
| B17 | Compose dùng testTag nhưng không `testTagsAsResourceId` | By.res không nhận tag; sửa semantics trên ancestor |
| B18 | `By.res("notes_list_ready")` không tìm thấy | Kiểm cây semantics/fixture, không dùng sleep mù |
| B19 | `note_row_17` ngoài viewport của LazyColumn | Cuộn xác định hoặc đặt fixture để row hiện |
| B20 | Row click trúng note khác | Assert `note_detail_ready` và content của note-17 |
| B21 | Detail hiện loading skeleton | Không coi `note_detail_ready` là có thật trước loaded |
| B22 | UI adaptive hai pane | Tạo CUJ màn lớn phù hợp nếu cohort đáng kể |
| B23 | Generator fail vì permission của ROM | Điều tra quyền/trình thu profile trước khi bỏ test |
| B24 | `maxIterations` quá ít, rules chưa ổn định | Xem stability/coverage, sửa setup |
| B25 | Generator dùng `Thread.sleep` để chờ Room | Thay bằng UiAutomator wait điều kiện UI |
| B26 | File `baseline-prof.txt` không được tạo | Không đổi status build thành profile-ready |
| B27 | File profile rỗng | Fail generation/QA; điều tra app không được thực thi |
| B28 | File profile có 5.000 rules không liên quan | Review các CUJ, không mặc định “nhiều là tốt” |
| B29 | `saveInSrc=true` nhưng chưa commit profile | CI kiểm artifact/biến thể, không dựa file từ workspace dev |
| B30 | `mergeIntoMain=true` ở app nhiều flavors | Xác minh rules phù hợp mọi variant; nếu không tách |
| B31 | `generateReleaseBaselineProfile` không tồn tại | Xem Gradle task tương ứng, không tự đoán plugin |
| B32 | `automaticGenerationDuringBuild=true` trên CI thiếu GMD | Cấu hình thiết bị hoặc chuyển generation tường minh |
| B33 | App release bật R8 nhưng generator non-minified | Đúng; plugin/R8 rewrite profile rules |
| B34 | App tắt R8 chỉ vì sợ profile mismatch | Không cần; dùng workflow toolchain phù hợp |
| B35 | APK release thiếu `assets/dexopt/baseline.prof` | Fail packaging check |
| B36 | AAB thiếu `BUNDLE-METADATA/.../baseline.prof` | Fail packaging check |
| B37 | Có file text nhưng APK không có binary | Chưa thành công; kiểm app plugin/dependency/variant |
| B38 | APK chứa binary nhưng chưa compile trên máy | ProfileVerifier/dexopt xác minh trạng thái |
| B39 | `PROFILE_ENQUEUED` bị báo thành `COMPILED` | Sai; chưa chứng minh AOT active |
| B40 | ProfileVerifier trên API27 unsupported | Không kết luận ProfileInstaller/ART đều thất bại |
| B41 | App cài qua Play internal app sharing | Kiểm khác biệt hỗ trợ profile theo kênh |
| B42 | A chạy `None()`, B chạy `Partial(Require)` | Đúng cho thí nghiệm compilation benefit |
| B43 | `Require` fail vì profile không embedded | Fix packaging; không fallback rồi báo profile có lợi |
| B44 | So cold A với hot B | Sai; phải cùng `StartupMode.COLD` |
| B45 | A và B khác dataset/room cache | Không so A/B cho cùng journey |
| B46 | Dùng emulator để tuyên bố người dùng flagship tốt hơn | Chỉ smoke trên emulator; đo máy thật |
| B47 | D1 nóng hơn trong lượt B | Theo dõi thermal/cooldown, đo lại |
| B48 | TTID tốt nhưng TTFD xấu | Điều tra list-ready/Room/Flow, không chỉ mừng TTID |
| B49 | R1 chỉ đo TTID startup | Thiếu metric tap-to-detail/frame timing |
| B50 | `FrameTimingMetric` trả overrun trên API dưới 31 | Không kỳ vọng field chưa được hỗ trợ |
| B51 | D1 None 920→Require 780ms | Median giảm 140ms ≈15,2% trong fixture |
| B52 | D2 None 510→Require 495ms | Giảm ≈2,94%, cần xem noise |
| B53 | D3 None 350→Require 355ms | Tăng ≈1,43%, không có lợi rõ trên D3 |
| B54 | R1 D1 detail p95 220→175ms | Cải thiện trong cohort, không suy từ 5 startup samples |
| B55 | D1 frame overrun p95 +8→+3ms | Vẫn miss deadline; chưa hết jank |
| B56 | Save p95 135→140ms | Tăng ≈3,70%, kiểm guardrail/correctness |
| B57 | Tính trung bình p95 của ba máy | Không phải p95 dân số; thiếu raw sample/user mix |
| B58 | Thay code và profile cùng lúc | Thí nghiệm cần phân biệt code benefit và compilation benefit |
| B59 | Profile path thay nhưng benchmark không đổi | Có thể bottleneck I/O; trace và đo lại |
| B60 | Profile giúp startup nhưng làm màn detail crash | Không chấp nhận; sửa correctness/release gate |
| B61 | Mở note tạo R5 outbox | Sai: CUJ chỉ đọc không tạo lệnh ghi |
| B62 | Profile test log raw note user | Sai privacy; dùng fixture giả |
| B63 | Nâng Compose/Navigation nhưng giữ profile cũ vô hạn | Chạy lại generator, kiểm diff/coverage |
| B64 | Rollout có user-perceived ANR tăng | Theo dõi Android vitals, điều tra cluster, không viện cớ startup nhanh |
| B65 | Benchmark không lưu build/plugin/device metadata | Không tái lập kết quả; CI lưu artifact |
| B66 | Sample chỉ 5 lượt nhưng báo p99 chắc chắn | Thiếu sample; bổ sung run phù hợp |
| B67 | ProfileGenerator test PASS nhưng `baseline.prof` release khác variant | Kiểm đúng flavor/buildType/packaging |
| B68 | R1 detail render text sai tài khoản | Fail CUJ dù marker xuất hiện |

### Nhóm kiểm tối thiểu

**Generation:** B01–B03, B07–B09, B12, B14–B20, B24–B28. **Packaging/install:** B29–B40, B67. **Benchmark/UX:** B42–B56, B58–B60. **Dữ liệu và riêng tư:** B10–B11, B61–B62, B68. **Bảo trì và rollout:** B63–B66.

**Không được chuyển 68 dòng bảng thành 68 bài test UI vô nghĩa:** một số case là review build pipeline/artifact, một số là benchmark, một số là integration check. Chọn đúng tầng kiểm. Một test chỉ kiểm `rule.collect` trả về chưa chứng minh `baseline.prof` release được ART sử dụng.

### Các anti-pattern cần phát hiện trong code review

~~~kotlin
// PHẢN VÍ DỤ #1: mọi màn vào Startup Profile.
rule.collect(
    packageName = "com.example.studynotes",
    includeInStartupProfile = true
) {
    startActivityAndWait()
    // Click/mở mọi tab/màn hiếm dùng; Startup Profile phình.
}

// PHẢN VÍ DỤ #2: profile chỉ dừng ở Activity shell.
rule.collect(
    packageName = "com.example.studynotes"
) {
    startActivityAndWait()
    // Không đợi Room list-ready.
}

// PHẢN VÍ DỤ #3: trong UI dùng fake "loaded" ngay từ đầu.
// Đây không phải code production hợp lệ cho CUJ đọc thật.
// hasLoadedLocalNotes = true; nhưng Room vẫn loading.
~~~

Với anti-pattern #1, không tự động cấm mọi thao tác ngoài startup trong **Baseline Profile** — chỉ cấm gắn **Startup Profile flag** cho các đường không thuộc initial display. Với anti-pattern #2, nếu app có first frame đã chứa nội dung thì `startActivityAndWait` có thể đủ cho một CUJ rất đơn giản; **trong fixture này** dữ liệu Room nạp bất đồng bộ, nên bắt buộc chờ list-ready. Với anti-pattern #3, marker phải xuất hiện sau khi data/UI thực đã sẵn.

## 23. Bài thực hành: tạo và đo profile cho luồng mở/đọc note-17

### Đề bài và dữ liệu khởi đầu

Nhóm Android đang phát triển **Study Notes** bằng Kotlin + Jetpack Compose, Room, ViewModel/StateFlow và WorkManager. Người dùng phàn nàn **lần đầu mở app còn chậm** và **lần đầu đọc ghi chú chi tiết bị khựng** sau khi cài mới. Nhóm muốn dùng **Baseline Profile**, nhưng vẫn giữ tính đúng đắn của app offline-first.

| Yếu tố | Dữ liệu bài tập |
| --- | --- |
| Target application | `com.example.studynotes`, module `:app` |
| Module generator | `:baselineprofile` |
| Build phát hành | `release`, release-like/obfuscated theo policy |
| Fixture | 500 ghi chú trong Room, user `scope-A` |
| Note cần mở | `note-17`, title “Room và Flow”, content “Đọc nội dung ghi chú số 17.” |
| Trạng thái mạng | **OFFLINE**, WorkManager không được đợi backend để hiện nội dung |
| List marker | `notes_list_ready` chỉ có sau khi Room Flow loaded |
| Row marker | `note_row_17` (được bảo đảm xuất hiện ở viewport đầu trong fixture) |
| Detail marker | `note_detail_ready` sau khi đúng nội dung xuất hiện |
| CUJ S1 | Cold launch → danh sách dùng được |
| CUJ R1 | List ready → chạm note-17 → detail content ready |
| Generator device | GMD Android API 31 **AOSP rooted** |
| Benchmark device D1 | Android API 33, RAM 4 GiB, 60Hz, thiết bị vật lý |
| Benchmark device D2 | Android API 34, RAM 8 GiB, 90Hz |
| Benchmark device D3 | Android API 35, RAM 12 GiB, 120Hz |
| Yêu cầu artifact | Text rules, embedded binary profile, kiểm compilation, benchmark |
| Compiler mode thử nghiệm | Cùng APK: `None()` và `Partial(BaselineProfileMode.Require)` |
| Điều kiện dữ liệu | Không ghi note mới, không tạo R5 khi chỉ đọc |
| Độ tin cậy | 5 startup measurements D1 để học tính median; muốn release cần nhiều batches |

**Giả định quan trọng:** `notes_list_ready` và `note_detail_ready` được app phát đúng lúc nội dung có thể dùng; note-17 nằm ở viewport đầu; fixture seed/reset đã chạy **trước** `profileBlock`. Đây là các điều kiện của bài tập, không phải giả định áp dụng cho mọi app thật.

### Thời gian và đường đi của ca cơ sở

~~~text
08:50  Seed fixture scope-A: 500 notes, note-17 đúng.
       Network OFFLINE, không có pending outbox.
       Test runner có quyền profile capture trên GMD AOSP.

08:55  Generator S1:
       BaselineProfileRule.collect(
           includeInStartupProfile = true
       )
       startActivityAndWait()
       wait notes_list_ready
       assert note_row_17 visible.

08:57  Generator R1:
       BaselineProfileRule.collect(
           includeInStartupProfile = false
       )
       startActivityAndWait()
       wait notes_list_ready
       click note_row_17
       wait note_detail_ready
       assert nội dung "Đọc nội dung ghi chú số 17.".

09:00  Gradle generateReleaseBaselineProfile PASS.
       app/src/release/generated/baselineProfiles/
         baseline-prof.txt  (mới, không rỗng)
         startup-prof.txt   (nếu được generate)

09:05  Assemble release:
       APK có assets/dexopt/baseline.prof.
       AAB có BUNDLE-METADATA/.../baseline.prof.

09:10  Cài bản đo trên D1, kiểm profile compilation.
       Chạy Macrobenchmark None vs Partial(Require)
       cùng package, fixture, StartupMode.COLD.

09:20  Đo lại luồng mở note-17 riêng bằng
       frame timing/custom tap-to-detail-ready.
       Không lấy TTID làm metric detail.
~~~

Các mốc giờ chỉ thể hiện thứ tự **giả lập**, không phải lịch chạy thực hoặc thời lượng benchmark bắt buộc.

### Số liệu giả lập cho bài tính

| Lượt D1 cold startup | None TTID (ms) | Partial Require TTID (ms) |
| --- | ---: | ---: |
| 1 | 900 | 780 |
| 2 | 930 | 790 |
| 3 | 950 | 770 |
| 4 | 920 | 760 |
| 5 | 910 | 800 |

| Cohort/metric | None | Require |
| --- | ---: | ---: |
| D2 TTID median | 510 ms | 495 ms |
| D3 TTID median | 350 ms | 355 ms |
| D1 detail tap-to-ready p95 | 220 ms | 175 ms |
| D1 detail `frameOverrunMs.p95` | +8 ms | +3 ms |
| D1 local Save p95 (guardrail, hành trình riêng) | 135 ms | 140 ms |

**Ngưỡng giả lập của đội:** D1 startup Require median **≤800ms**; D1 detail p95 sau tối ưu **≤180ms**; không tăng Save p95 quá **5%** theo điều kiện đo nhất quán; dữ liệu note/outbox phải đúng 100%. Đây là **ngưỡng bài tập**, không phải chuẩn Android/Google Play.

### Nhiệm vụ

1. Giải thích vì sao một lần cuộn/chạm ghi chú nên được thu vào **Baseline Profile**, còn chỉ luồng mở đến list-ready được đánh dấu cho **Startup Profile**.
2. Phân biệt `BaselineProfileRule.collect` với `MacrobenchmarkRule.measureRepeated`. Công cụ nào **tạo rules**, công cụ nào **đo ms/frame**?
3. Viết mảnh Gradle tối thiểu trong `:app` và `:baselineprofile` để nối generator với app; nêu bản nào non-minified, bản nào dùng R8.
4. Giải thích việc **seed 500 note trước `profileBlock`** giúp loại sai lệch nào.
5. Thêm Compose `testTagsAsResourceId=true` và tags cho list, note row, detail. Tại sao `By.res` không luôn tìm được `testTag` nếu thiếu flag?
6. Viết `rule.collect(...)` cho S1, có `includeInStartupProfile=true`, chờ list-ready sau `startActivityAndWait()`.
7. Viết `rule.collect(...)` cho R1, có `includeInStartupProfile=false`, click note-17 và chờ detail-ready.
8. Nếu `startActivityAndWait()` đã trả nhưng UI còn loading, generator nên kết thúc hay chờ? Vì sao?
9. Nếu note-17 nằm ngoài viewport `LazyColumn`, cần đổi fixture/automation thế nào mà không click tọa độ ngẫu nhiên?
10. Định nghĩa chỗ đặt `ReportDrawnWhen` và phân biệt mục tiêu **TTID** với **TTFD**.
11. Với GMD API31 AOSP, cần điều gì để generator có quyền thu profile? Với device API33+ không root, thay đổi nào có thể làm được?
12. Viết tên task Gradle để generate profile cho app, và nơi text rules điển hình khi `saveInSrc=true`, `mergeIntoMain=false`.
13. Vì sao `baseline-prof.txt` ở source không đủ? Nêu path profile nhị phân trong **APK** và **AAB**.
14. Phân biệt `PROFILE_ENQUEUED_FOR_COMPILATION` với `COMPILED_WITH_PROFILE`. Có thể benchmark lợi ích AOT khi mới enqueued không?
15. Viết hai `CompilationMode` dùng trong thí nghiệm profile benefit. Vì sao cần **cùng APK**?
16. Với startup metric, chọn `StartupMode` nào và phải giữ những yếu tố nào cố định?
17. Sắp xếp 5 kết quả D1, tính median None/Require, delta tuyệt đối và tỷ lệ giảm.
18. D1 Require median có đạt **≤800ms** không? Có được suy app nhanh hơn cùng tỷ lệ trên mọi máy không?
19. D2 và D3 cho biết điều gì về lợi ích profile theo cohort?
20. Tính mức giảm detail p95 D1 220→175ms. Nó có phải p95 tính từ **5 lần startup** không?
21. Với `frameOverrunMs.p95` từ +8 xuống +3ms, có được gọi là hết jank không?
22. Tính mức tăng Save p95 135→140ms và so guardrail không quá 5%. Vì sao đúng dữ liệu/outbox vẫn là điều kiện bắt buộc?
23. Nếu profile đã đóng gói nhưng `Require` không thể tìm profile, cần kiểm gì trước khi đổi mode fallback?
24. Một bản release mới thay Navigation route mà generator không đi được detail, CI phải làm gì?
25. Nếu rollout qua Play cho thấy ANR tăng ở thiết bị API33 RAM thấp, nhóm nên ưu tiên điều tra điều gì?
26. Viết kết luận **đủ thận trọng** từ số liệu bài tập, nêu kết quả đo được và những việc còn thiếu trước release.

### Đáp án tự đối chiếu

**Câu 1–2:** `BaselineProfileRule.collect` chạy CUJ và thu rules ART. S1 là startup nên dùng `includeInStartupProfile=true`; R1 là click sau startup nên `false` để tránh làm Startup Profile phình. Cả hai đều đóng góp cho Baseline Profile. `MacrobenchmarkRule.measureRepeated` dùng để đo startup/frame/journey trên target app, không tạo rules thay cho generator.

**Câu 3–5:** `:app` áp `androidx.baselineprofile` và `baselineProfile(project(":baselineprofile"))`; `:baselineprofile` dùng `com.android.test`, `targetProjectPath=":app"` và plugin. Generator variant không obfuscate để thu rules; release dùng R8 để rewrite. Seed trước profileBlock để không thu overhead của việc chèn dữ liệu test. Compose phải bật `testTagsAsResourceId` trên ancestor; otherwise `By.res("note_row_17")` có thể không tìm node.

**Câu 6–9:** Hai ví dụ `startupNotesList()` và `openAndReadNote17()` ở mục 9–10 là mẫu. Chờ list-ready để profile code load/render Room, không dừng ở splash; với `LazyColumn` cần đặt note-17 gần đầu hoặc cuộn có điều kiện, không click vị trí ngẫu nhiên.

**Câu 10:** TTID kết thúc ở frame đầu, TTFD ở condition fully drawn hợp lệ. `ReportDrawnWhen { state.isLoadedFromRoom }` là ý tưởng, nhưng nếu state chưa biểu thị list có thể dùng thì điều kiện đó cũng phải sửa.

**Câu 11–14:** GMD API31 nên dùng **AOSP rooted** theo plugin/test harness; API33+ có khả năng thu không root trong Macrobenchmark hỗ trợ, nhưng một số OEM hạn chế. Task `:app:generateBaselineProfile` hoặc `:app:generateReleaseBaselineProfile` theo variant; text rules ở `app/src/release/generated/baselineProfiles/` khi config tương ứng. APK cần `assets/dexopt/baseline.prof`, AAB cần `BUNDLE-METADATA/com.android.tools.build.profiles/baseline.prof`. `ENQUEUED` là chờ compile; chưa thể khẳng định đã hưởng AOT.

**Câu 15–16:** `CompilationMode.None()` so với `CompilationMode.Partial(BaselineProfileMode.Require)` trên **cùng target APK**, `StartupMode.COLD` cho cold start. Giữ fixture 500 note, account, build, thermal, Android/refresh, không bật profiler nặng; ProfileInstaller/embedded binary được kiểm trước.

**Câu 17 — D1 median:**

~~~text
None sorted:    [900, 910, 920, 930, 950]
Require sorted: [760, 770, 780, 790, 800]

Median None    = 920 ms
Median Require = 780 ms

Delta Require - None = -140 ms
Mức giảm tương đối = (920 - 780)/920 x 100%
                  = 15,217...% ≈ 15,22%
~~~

**Câu 18:** D1 **780 ≤ 800ms**, đạt ngưỡng *trong 5 lượt giả lập*. Chưa đủ số mẫu để suy lợi ích phổ quát, cần đo thêm nhiều batches/thiết bị.

**Câu 19:** D2 giảm `510→495ms`, tương đương `(510−495)/510×100≈2,94%`. D3 tăng `350→355ms`, tương đương `(355−350)/350×100≈1,43%`. **Không** được khẳng định profile làm mọi máy nhanh hơn; chênh D3 có thể do noise.

**Câu 20:** D1 detail p95 giảm `220−175=45ms`, tương đối `45/220×100≈20,45%`; số p95 là từ **journey R1 riêng** với đủ samples/định nghĩa theo giả định, **không** suy từ năm lần TTID.

**Câu 21:** `frameOverrunMs.p95` từ +8 xuống +3 nghĩa tail cải thiện 5ms nhưng vẫn **dương**, tức ở mức p95 còn frame trễ deadline; không tuyên bố hết jank.

**Câu 22 — Save guardrail:**

~~~text
None Save p95 = 135 ms
Require Save p95 = 140 ms
Tăng = +5 ms
Tỷ lệ = 5/135 x 100 = 3,7037...% ≈ 3,70%
Guardrail 5% → CHƯA VƯỢT trong dữ liệu giả lập
~~~

Dù vậy phải kiểm **Room note+outbox atomicity**, không đánh đổi bằng cách bỏ ghi command R5 để giảm ms; Save correctness là điều kiện độc lập với benchmark profile.

**Câu 23–25:** Nếu `Require` fail, kiểm APK binary, plugin/variant, ProfileInstaller/compile state và version tương thích; **không** đổi mode rồi giả đã profile. Navigation đổi làm R1 không đến detail thì **CI phải fail** và sửa selector/journey hoặc app regression. ANR user-perceived tăng trên API33 RAM thấp thì khoanh cohort, dùng Android vitals + Perfetto/trace, ưu tiên ổn định trước “startup nhanh”.

**Câu 26 — Kết luận mẫu:**

> “Trong dữ liệu minh họa, D1 có median cold TTID thấp hơn 140 ms (~15,22%) khi dùng profile-based compilation, và lần đọc note có p95 tốt hơn. Hai mục tiêu D1 của bài đều đạt trên những phép đo giả lập. Tuy nhiên D2 ít lợi hơn, D3 chưa chứng minh cải thiện; frame overrun p95 trên D1 vẫn dương. Cần kiểm artifact/ART đã compile thật, chạy nhiều batch trên thiết bị vật lý và kiểm Room/ANR/memory trước khi kết luận đủ an toàn để rollout.”

### Các biến thể độc lập

Mỗi biến thể sau **thay dữ kiện được ghi**, không cộng dồn với ca cơ sở hoặc với biến thể khác.

**Biến thể A — chỉ có `baseline-prof.txt`, APK không có binary**

Generator S1/R1 PASS và source có file text, nhưng APK Analyzer không tìm thấy `assets/dexopt/baseline.prof`.

**Đáp án:** Chưa hoàn tất phân phối profile. Kiểm app plugin/dependency/variant, generation→merge→assemble và R8 packaging. Không được tuyên bố đã tối ưu trên thiết bị chỉ vì generator file tồn tại.

**Biến thể B — R1 vô tình được đánh dấu startup**

Đổi `openAndReadNote17()` sang `includeInStartupProfile=true` trong khi initial display chỉ cần list.

**Đáp án:** Hãy để `false` cho R1, vì detail chỉ mở sau khi chạm. Baseline Profile vẫn thu R1 dù false; việc đưa R1 vào Startup Profile có thể làm DEX layout không tối ưu.

**Biến thể C — list-ready được đặt trên skeleton**

Marker `notes_list_ready` xuất hiện ngay khi Activity render placeholder, 500 note chỉ nạp xong sau 1.500ms.

**Đáp án:** S1 đang FAIL về semantics dù UI Automator thấy marker. Chuyển tag vào nhánh **Loaded thật**, dùng `ReportDrawnWhen` đúng điều kiện; generate và đo lại. Không dùng chỉ TTID nhỏ để chứng minh list usable.

**Biến thể D — bản A debug chưa compile, bản B release có profile**

Nhóm so A debug trên emulator API31 với B release trên D1 physical API33 và báo B nhanh 50%.

**Đáp án:** Kết quả không có giá trị suy nguyên nhân do nhiều biến thay đổi cùng lúc (build, device, API, compiler). Dùng cùng target APK và D1 cho `None()` vs `Partial(Require)` hoặc thí nghiệm khác có biến được ghi rõ.

**Biến thể E — ProfileVerifier báo enqueued**

APK có `baseline.prof` nhưng ProfileVerifier trên thiết bị báo `RESULT_CODE_PROFILE_ENQUEUED_FOR_COMPILATION`.

**Đáp án:** Rules đã được đưa vào hàng chờ nhưng chưa xác nhận code đã được AOT biên dịch. Xem đường install/dexopt, yêu cầu compile trong môi trường test có kiểm soát hoặc để Macrobenchmark chuẩn bị mode `Require`; không so “đã AOT” trước khi hoàn tất compilation.

**Biến thể F — Note-17 ngoài viewport**

Sau khi đội đổi sorting, note-17 nằm ở vị trí 400/500, nhưng generator vẫn `findObject(By.res("note_row_17"))` và fail.

**Đáp án:** Không tắt assertion. Dùng fixture/sorting xác định hoặc helper scroll có giới hạn tới row, kiểm nội dung detail sau click, rồi generate lại. Nếu startup test không cần click, đừng kéo list dài trong S1.

**Biến thể G — profile tăng tốc startup nhưng Save bị bỏ lệnh R5**

Đội bỏ insert outbox khi Save nhằm cải thiện tap-to-SavedLocal; TTID vẫn đẹp, Save cũng giảm 20ms.

**Đáp án:** **Không đạt** vì mất dữ liệu đồng bộ. Baseline Profile không sửa lỗi nghiệp vụ, và performance gate phải đi kèm test Room transaction **note+outbox nguyên tử**. Không công nhận “tăng tốc” dựa vào xóa chức năng.

**Biến thể H — user chuyển từ điện thoại 60Hz sang tablet hai pane**

Trên tablet, chọn note hiện chi tiết ngay ở pane phải, không có route toàn màn; generator phone vẫn chờ một marker detail route khác.

**Đáp án:** Tạo CUJ/tags theo màn adaptive với cùng semantics đọc note, đo trên nhóm thiết bị lớn. Không sửa app tablet thành phone chỉ để generator PASS; duy trì coverage đúng trải nghiệm người dùng thực.

## 24. Checklist cuối, tài liệu chính thức và tổng kết

### Checklist tạo Baseline Profile cho Study Notes

| Nhóm | Câu hỏi review | Điều kiện đạt |
| --- | --- | --- |
| **Phạm vi** | Có đúng hai CUJ mở/list-ready và mở/đọc note? | S1 + R1 được định nghĩa rõ |
| **Dữ liệu** | 500 note thuộc scope-A, note-17 đúng fixture? | Không phụ thuộc dữ liệu production |
| **Offline** | List/detail từ Room có hoạt động khi không có mạng? | Không đợi WorkManager/server |
| **Startup Profile** | S1 `includeInStartupProfile=true`? | Có, chỉ startup-essential |
| **Read Profile** | R1 `includeInStartupProfile=false`? | Có, vẫn vào Baseline Profile |
| **Compose tags** | `testTagsAsResourceId` trên ancestor? | UI Automator `By.res` tìm được |
| **List ready** | Marker chỉ xuất hiện sau Room Flow Loaded? | Có |
| **Detail ready** | Marker và text đúng note-17? | Có, kiểm owner/scope |
| **Fixture reset** | Mỗi lượt profile có cùng số note và route? | Không nhân dữ liệu/đi lạc |
| **Generator** | `BaselineProfileRule.collect` chạy PASS? | Có, profile ổn định/không rỗng |
| **Thiết bị sinh** | GMD AOSP root hoặc connected API33+ phù hợp? | Có, quyền capture hợp lệ |
| **Gradle target** | Plugin ở app + module generator, targetProjectPath đúng? | Có |
| **Variant** | Text rules ứng với release/flavor mục tiêu? | Có |
| **R8** | Generation không obfuscate, release có rewrite profile? | Có |
| **Text artifact** | `baseline-prof.txt` mới được tạo? | Có |
| **Startup artifact** | `startup-prof.txt` được tạo/tiêu thụ đúng khi bật? | Kiểm theo toolchain |
| **APK** | `assets/dexopt/baseline.prof` tồn tại? | Có |
| **AAB** | `BUNDLE-METADATA/.../baseline.prof` tồn tại? | Có nếu build AAB |
| **ART** | Profile đã compile chứ không chỉ enqueued? | Kiểm ProfileVerifier/dexopt |
| **Benchmark** | `None()` vs `Partial(Require)` cùng APK? | Có |
| **Cold startup** | Cùng `StartupMode.COLD`/TTID/TTFD? | Có |
| **Read detail** | Có frame/journey metric riêng, không lấy TTID thay? | Có |
| **Thiết bị vật lý** | Có D1/D2/D3 hoặc cohort thực tương đương? | Có |
| **Phân phối** | Play/internal track và Android API được ghi rõ? | Có |
| **Số mẫu** | Không dựa một lượt hoặc 5 lượt để suy toàn dân số? | Có |
| **Guardrail** | Room note/outbox, ANR, crash, memory và Save latency không bị hỏng? | Có |
| **CI** | Có task generation, artifact check, benchmark/trend và log an toàn? | Có |
| **Bảo trì** | Khi đổi Compose/Room/Navigation có regenerate? | Có |
| **Quyền riêng tư** | Không đưa raw note/token/PII vào test/artifacts? | Có |

### Tài liệu chính thức để đối chiếu trước mỗi đợt phát hành

Tài liệu plugin/API có thể thay đổi theo Android Gradle Plugin, AndroidX và bản Android đang dùng. Giữ các liên kết sau làm nguồn kiểm tên API, default values, task/variant và điều kiện thiết bị:

- [Android Developers — Baseline Profiles overview](https://developer.android.com/topic/performance/baselineprofiles/overview): cơ chế ART, lợi ích/giới hạn, Baseline Profile so với Startup/Cloud.
- [Android Developers — Create Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/create-baselineprofile): Android Studio generator template, `BaselineProfileRule`, app module và critical journeys.
- [Android Developers — Configure Baseline Profile generation](https://developer.android.com/topic/performance/baselineprofiles/configure-baselineprofiles): `saveInSrc`, `mergeIntoMain`, `automaticGenerationDuringBuild`, connected devices/GMD và variant tasks.
- [Android Developers — BaselineProfileRule API](https://developer.android.com/reference/kotlin/androidx/benchmark/macro/junit4/BaselineProfileRule): `collect`, `includeInStartupProfile`, `maxIterations`, `stableIterations`, `filterPredicate`.
- [Android Developers — Baseline vs Startup Profiles](https://developer.android.com/topic/performance/baselineprofiles/difference-baseline-startup): ART AOT và DEX layout.
- [Android Developers — Create Startup Profiles](https://developer.android.com/topic/performance/startupprofiles/dex-layout-optimizations): những path nào nên có trong startup profile.
- [Android Developers — Debug Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/debug-baseline-profiles): APK/AAB Analyzer, ProfileVerifier, dexopt và trạng thái compilation.
- [Android Developers — ProfileVerifier](https://developer.android.com/reference/kotlin/androidx/profileinstaller/ProfileVerifier): API lấy compilation status.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo startup/jank trên release-like app từ process test.
- [Android Developers — Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): `StartupTimingMetric`, `FrameTimingMetric` và giới hạn theo API.
- [Android Developers — CompilationMode.Partial API](https://developer.android.com/reference/kotlin/androidx/benchmark/macro/CompilationMode.Partial): `BaselineProfileMode.Require` và warmup.
- [Android Developers — Control app from Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-control-app): `UiAutomator`, process separation, Compose tags.
- [Android Developers — Compose testing interoperability](https://developer.android.com/develop/ui/compose/testing/interoperability): `testTagsAsResourceId` và `By.res`.
- [Android Developers — ReportDrawnWhen](https://developer.android.com/reference/kotlin/androidx/activity/compose/package-summary): báo TTFD đúng điều kiện UI.
- [Android Developers — Benchmarking in CI](https://developer.android.com/topic/performance/benchmarking/benchmarking-in-ci): lưu JSON/traces, trend và CI thiết bị.
- [Android Developers — Baseline Profiles codelab](https://developer.android.com/codelabs/android-baseline-profiles-improve): quy trình thực hành tạo/đo profile.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): theo dõi hiệu năng sau phát hành qua Google Play.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): kiểm nguồn dữ liệu local của list/detail.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background constraints, không biến sync thành bước chặn đọc offline.

### Tóm tắt

Để **tạo Baseline Profile cho luồng mở và đọc ghi chú** trong Study Notes, trước hết hãy cố định **hai CUJ thực tế** trên dữ liệu Room: (S1) mở app đến lúc danh sách 500 ghi chú dùng được và (R1) chọn đúng note-17, chờ nội dung detail render. Tạo `:baselineprofile`, kết nối app với Baseline Profile Gradle plugin và viết **hai `BaselineProfileRule.collect` tests**. Dùng `includeInStartupProfile=true` **chỉ cho S1**; R1 là đường đọc sau startup nên dùng `false` nhưng vẫn tạo rules cho **Baseline Profile**. Với Compose, bật `testTagsAsResourceId` và dùng UI Automator chờ marker **thật sự loaded**, không profile một skeleton rồi mừng file đã sinh.

Tiếp theo, chạy Gradle generation đúng variant, kiểm `baseline-prof.txt`, **binary `baseline.prof` trong APK/AAB** và trạng thái ART đã nhận/compile. Dùng **Macrobenchmark** đối chứng `CompilationMode.None()` với `Partial(BaselineProfileMode.Require)` trên **cùng artifact** và thiết bị vật lý; đo **TTID/TTFD** riêng cho startup, **tap-to-detail-ready/frame timing** riêng cho đọc ghi chú. Báo median/p95 cùng giới hạn mẫu và kiểm D1/D2/D3; đừng suy “đã tạo profile” đồng nghĩa “mọi thiết bị nhanh hơn”. Khi nâng Compose/Navigation/Room hoặc đổi layout adaptive, cần kiểm lại CUJ, rules và benchmark. **Tính đúng đắn của ghi chú, quyền truy cập và outbox luôn là guardrail**, kể cả khi tốc độ mở app được cải thiện.













