# Chạy kiểm tra Kotlin, Android Lint và unit test trong CI

> **Học phần:** Tích hợp liên tục  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng Android bằng Kotlin và Jetpack Compose, sử dụng ViewModel/Flow, Room, WorkManager để đồng bộ offline, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** thiết kế một pipeline **Continuous Integration (CI)** có thể tái lập, chạy **kiểm tra biên dịch Kotlin, Android Lint và unit test** trên từng thay đổi, trả kết quả rõ ràng và chặn merge khi lỗi quan trọng chưa được khắc phục.

## 1. Tình huống thực tế: pull request của ứng dụng Sổ Tay

Giả sử nhóm phát triển ứng dụng ghi chú **Sổ Tay** với các module Gradle `:app` và các package chứa repository, ViewModel, Room DAO, WorkManager. Developer vừa tạo pull request (PR) thêm chức năng sửa ghi chú khi offline.

Trên máy cá nhân, màn chỉnh sửa vẫn chạy. Tuy nhiên có thể tồn tại những lỗi khác:

- Kotlin compilation fail trên clean checkout vì quên commit một file hoặc phụ thuộc môi trường local.
- Layout/manifest/resource mắc lỗi Android Lint.
- Unit test ViewModel thất bại vì trạng thái `SavedLocally` được phát trước khi Room commit.
- Reducer đồng bộ xử lý nhầm ACK của command R1 khi R2 còn pending.
- Test chạy trên máy người viết nhưng fail khi timezone, ngôn ngữ, seed hoặc cache khác.
- CI chỉ chạy `assembleDebug` rồi được gắn nhãn “đã kiểm thử”, dù không có test nào thực thi.

**Mục tiêu:** mỗi PR có một pipeline thống nhất, chạy trên runner sạch và trả lời **“code có biên dịch được không, Android Lint có phát hiện vấn đề không, các unit tests có pass không?”**. Chỉ khi các bước đều đạt và đúng phiên bản code đang được merge, nhóm mới xem đây là **CI gate đạt**.

**Giới hạn rõ ràng:** CI gate xanh **không đồng nghĩa** ứng dụng không có lỗi bảo mật, không mất ghi chú, chạy mượt trên mọi điện thoại hay đã được Google Play chấp nhận. Những điều đó cần kiểm thử/tầng phát hành khác.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CI**, local build, pull-request check và Continuous Delivery/Deployment.
2. Biết nhiệm vụ và giới hạn của `compileDebugKotlin`, Android Lint, `testDebugUnitTest`.
3. Biết tìm **tên Gradle task thật** thay vì copy lệnh mù quáng giữa các dự án.
4. Thiết kế pipeline qua Gradle Wrapper để máy developer và runner dùng cùng Gradle distribution.
5. Viết một workflow GitHub Actions ví dụ chạy trên PR và nhánh chính.
6. Xác định JDK/Android SDK/Kotlin/AGP theo dự án thực và tránh giả định mọi repo giống nhau.
7. Thiết lập thứ tự **compile → lint → unit test → report** hoặc chạy theo DAG Gradle.
8. Tích hợp ktlint/detekt **chỉ khi đã áp plugin/cấu hình**, không nhận nhầm chúng là Kotlin compiler.
9. Viết unit test phù hợp cho ViewModel/StateFlow, reducer, repository và xử lý đồng bộ offline.
10. Phân biệt unit tests JVM, Room integration tests và `connectedAndroidTest` cần emulator/thiết bị.
11. Lưu test reports/lint reports có ích ngay cả khi một bước fail.
12. Tách lỗi source code, lỗi dependency/environment và flaky test.
13. Giới hạn quyền CI và tránh lộ secrets khi nhận PR từ fork.
14. Quản lý dependency cache/reproducibility mà không che các lỗi clean build.
15. Định nghĩa điều kiện **PASS / FAIL / BLOCKED** và cấu hình required checks.
16. Biết khi nào phải mở rộng sang instrumentation test, performance benchmark và Play release validation.

## 3. Ba kiểm tra cốt lõi và câu hỏi mà chúng trả lời

| Kiểm tra | Lệnh Gradle ví dụ nếu module là `:app` | Chứng minh được | Không chứng minh được |
|---|---|---|---|
| **Kotlin compilation** | `:app:compileDebugKotlin` | Mã Kotlin của variant tương ứng biên dịch với dependencies/toolchain hiện có. | Toàn bộ UI/DB/backend hoạt động đúng; mọi warning đã được xử lý. |
| **Android Lint** | `:app:lintDebug` | Các quy tắc Lint áp dụng cho variant phát hiện vấn đề trong code, manifest, resources, Android API usage. | Không còn bug logic, bảo mật backend hoặc rò dữ liệu; không thay được test UX thực. |
| **Local unit tests (JVM)** | `:app:testDebugUnitTest` | Các test cho debug variant chạy và assertions đạt ở môi trường JVM được cấu hình. | UI chạy đúng trên mọi thiết bị, WorkManager chạy thật dưới Doze, APK phát hành hợp lệ. |

Có thể thêm `:app:assembleDebug` để đảm bảo sản xuất được APK debug với bước resources/manifest/package. Đây là **một gate khác**, hữu ích nhưng **không thay** Lint hoặc unit test.

Nếu dự án có module `:core:model`, `:core:data`, `:feature:notes`, chỉ chạy `:app:...` không tự bảo đảm mọi kiểm tra của các module khác được phủ. Phải lập **ma trận module + task** theo cấu trúc thật, tránh giả sử `check` sẽ luôn bao hết.

## 4. CI khác CD và khác build trên máy cá nhân

- **Local development:** developer chạy test trước commit, có thể phụ thuộc cache, SDK đã cài và cấu hình IDE.
- **CI:** service tạo runner hoặc môi trường đã khai báo, checkout commit, resolve dependencies, compile, lint, test và báo kết quả cho PR.
- **Continuous Delivery:** sau quality gates, tạo artifact sẵn sàng release nhưng có thể chờ duyệt.
- **Continuous Deployment:** tự động phát hành theo policy và quyền phù hợp sau gates, là bước ngoài phạm vi bài.

Một pipeline **CI** vẫn có thể chạy trên `push` lẫn `pull_request`; không bắt buộc deploy. **Không nên gọi workflow build+test là “đã phát hành qua Google Play”**.

```mermaid
flowchart TD
    A["Developer mở PR"] --> B["CI checkout đúng commit"]
    B --> C["Cài JDK, SDK và Gradle Wrapper"]
    C --> D["Compile Kotlin/Android resources"]
    D --> E["Android Lint"]
    E --> F["Unit tests JVM"]
    F --> G["Thu lint/test reports"]
    G --> H{"Tất cả gate bắt buộc PASS?"}
    H -->|Không| I["FAIL/BLOCKED: sửa và chạy lại"]
    H -->|Có| J["CI green / review / merge policy"]
    J --> K["CI nhánh main + test bổ sung tùy scope"]
```

Sơ đồ thể hiện logic gate; Gradle có thể tự xây **DAG task** và thực hiện các task độc lập theo lịch của nó, không nhất thiết chạy từng khối nối tuần tự tuyệt đối.

## 5. Chọn một mô hình dự án mẫu và không nhầm với dự án thật

Ví dụ giả định:

```text
notes-app/
  settings.gradle.kts
  build.gradle.kts
  gradle.properties
  gradlew
  gradlew.bat
  gradle/wrapper/gradle-wrapper.properties
  gradle/wrapper/gradle-wrapper.jar
  app/
    build.gradle.kts
    src/main/
    src/test/
    src/androidTest/
  .github/workflows/android-ci.yml
```

Đây là **cấu trúc ví dụ**, không phải hướng dẫn tạo thêm tệp trong workspace được giao. Bài học này chỉ viết Markdown.

Tên module `:app`, nhánh `main`, flavor `debug` và đường dẫn report được dùng để minh họa. Với sản phẩm thật:

- Xem `settings.gradle.kts` và module structure của chính project.
- Xem build types/product flavors: có thể là `freeDebug`, `stagingDebug` hoặc khác.
- Kiểm Kotlin/Android Gradle Plugin (AGP)/Gradle/JDK tương thích.
- Tìm task chính xác bằng Gradle help/tasks trước khi cấu hình CI.

**Một workflow có syntax đúng vẫn có thể fail nếu task/variant không tồn tại.**

## 6. Gradle Wrapper: chạy Gradle đúng phiên bản dự án

Ưu tiên gọi:

```bash
./gradlew --version
./gradlew tasks --all
./gradlew :app:tasks --all
```

Thay vì:

```bash
gradle :app:testDebugUnitTest
```

`./gradlew` dùng **Gradle Wrapper** trong repo; runner có thể không cài Gradle toàn cục, hoặc cài phiên bản khác. Trên Windows local, chạy `gradlew.bat` hoặc lệnh tương đương với shell.

**Các tệp wrapper cần được version control:** script, JAR wrapper và `gradle-wrapper.properties`. Cần review thay đổi distribution URL/Wrapper JAR, có cơ chế xác minh tính toàn vẹn (Gradle Wrapper validation/checksum theo cấu hình bảo mật nhóm). Không chấp nhận một PR không tin cậy tự thay wrapper bằng mã độc rồi chạy với secret của CI.

**Không dùng `chmod +x gradlew` trong workflow để che lỗi quyền thực thi mãi mãi.** Sửa executable bit trong Git repo nếu cần, kiểm đồng bộ developer/CI.

## 7. Phát hiện tên Gradle task trước khi chốt pipeline

Lệnh ví dụ:

```bash
./gradlew :app:tasks --all
```

Tìm trong output:

```text
compileDebugKotlin
lintDebug
testDebugUnitTest
assembleDebug
```

Không có nghĩa mọi dự án đều có đúng các dòng này:

- Kotlin Multiplatform/KMP hoặc AGP/plugin versions có thể dùng task khác.
- Product flavors tạo tên variant ghép như `testStagingDebugUnitTest`.
- Nếu module không áp Android plugin, có thể có `test` thay vì `testDebugUnitTest`.
- Một plugin static analysis sẽ tạo task riêng như `ktlintCheck` hoặc `detekt`, tùy plugin/cấu hình.
- `lint`/`check` có thể có quan hệ với variant/tasks khác theo plugin; **không đoán** nó bao tất cả ở mọi project.

Khi script nói `Task 'lintDebug' not found`, đó trước hết là lỗi **cấu hình task/module/variant** — đừng coi là lỗi Lint phát hiện vấn đề trong source.

## 8. Lệnh baseline để tái hiện kết quả CI trên máy

Với dự án mẫu `:app`:

```bash
./gradlew --no-daemon --stacktrace --console=plain   :app:compileDebugKotlin   :app:lintDebug   :app:testDebugUnitTest   :app:assembleDebug
```

Lệnh ở trên được viết trên **một dòng** để dùng trong terminal Bash/Linux. Nếu muốn chia thành nhiều dòng trong Bash, đặt dấu `\` ở cuối mỗi dòng trước dòng cuối; trong PowerShell hoặc Windows CMD, dùng cú pháp nối dòng phù hợp shell, không copy máy móc dấu nối dòng của Bash.

Giải thích:

- `--no-daemon`: yêu cầu Gradle không giữ reusable daemon sau build; Gradle vẫn có thể dùng single-use daemon theo cấu hình JVM — không phải “tắt mọi process Gradle”.
- `--stacktrace`: giúp xem lỗi task; stack trace có thể chứa path/metadata nên cần review trước khi upload public.
- `--console=plain`: output dễ đọc trong CI.
- Các task được Gradle sắp theo dependency graph; compile không chạy lặp không cần thiết nếu các task sau phụ thuộc nó.
- `:app:assembleDebug` bao gồm nhiều bước build Android hơn compile Kotlin nhưng không thay assertions của test.

Chạy `./gradlew test` trên root project **có thể** hợp lệ với một số cấu hình, nhưng với Android multi-variant/multi-module cần biết rõ test nào được chọn. Luôn ghi scope.

## 9. Những gì Kotlin compiler bắt được và không bắt được

Ví dụ lỗi build:

```kotlin
fun titleLength(title: String): Int = title.length

val count = titleLength(null) // Không hợp lệ trong Kotlin null safety.
```

Kotlin compiler có thể bắt lỗi type/nullability, reference không tồn tại, syntax/generic mismatches khi compile task chạy.

Nhưng compiler **không biết** yêu cầu nghiệp vụ:

```kotlin
fun isCommandAcked(
    commandSequence: Long,
    acknowledgedSequence: Long
): Boolean = acknowledgedSequence >= commandSequence
```

Hàm này biên dịch, nhưng liệu rule đúng hay không còn tùy **backend ACK protocol, owner, command ID**. Nếu chỉ so sequence mà thiếu owner/command, có thể đánh dấu ACK sai. Cần **unit tests và integration tests**, không thể nhờ compile chứng minh business correctness.

Tương tự, Kotlin biên dịch được không chứng minh thao tác Room nằm ngoài main thread hoặc UI Compose đủ accessible.

## 10. Cảnh báo Kotlin và code style là các gate tùy chính sách

**Kotlin compiler check** chủ yếu kiểm tính hợp lệ mã; style formatting cần công cụ khác.

Ba lớp:

1. **Compiler errors:** bắt buộc fail build.
2. **Compiler warnings:** có thể được cấu hình warnings-as-errors theo Kotlin Gradle Plugin/version.
3. **Formatting/static analysis:** ktlint, detekt hoặc plugin tương đương, nếu dự án chủ động áp dụng.

Ví dụ **ý tưởng cấu hình** Kotlin compiler (DSL thực khác nhau theo plugin/version):

```kotlin
// Cấu hình trong project phù hợp Kotlin Gradle Plugin đang dùng.
kotlin {
    compilerOptions {
        allWarningsAsErrors.set(true)
    }
}
```

**Không bật warnings-as-errors mù quáng** khi vừa cập nhật Kotlin/AGP mà chưa baseline warnings; nhóm phải đánh giá compatibility và rollout chính sách. Warning không tự là lỗi an toàn nghiêm trọng, nhưng việc nâng lên gate có thể hữu ích khi đã thống nhất.

Nếu muốn style check:

```text
Kiểm tra trước: plugin ktlint hoặc detekt có thực sự được apply không?
Sau đó xem Gradle tasks --all:
  ktlintCheck  (tùy plugin)
  detekt      (tùy plugin)

Không giả định các task này được Android Gradle Plugin tự cung cấp.
```

## 11. Android Lint là gì và nên kỳ vọng gì?

**Android Lint** là kiểm tra tĩnh theo ngữ cảnh Android, bao gồm một số vấn đề trong source, manifest, resources, API compatibility, performance/usability, accessibility và correctness.

Ví dụ nhóm vấn đề Lint thường có thể phát hiện:

- Dùng API ở mức Android cao hơn so với `minSdk` mà không có guard thích hợp.
- Vấn đề resource strings, hardcoded text, missing translation theo rule.
- Manifest/exported/permission problems có rule phù hợp.
- Một số cảnh báo về accessibility, UI resource, performance hoặc thiết kế API.
- Các vấn đề từ custom lint rules của thư viện/dự án nếu được đăng ký.

**Không kỳ vọng:** Lint sẽ chứng minh backend kiểm quyền owner, WorkManager idempotent hoặc app không mất dữ liệu khi process death. Một rule có thể có false positive/false negative và mức severity phụ thuộc cấu hình.

Lint cần được xem như **một tầng quality gate**, không thay thế review/thử trên thiết bị.

## 12. Chạy Android Lint theo variant

Ví dụ:

```bash
./gradlew :app:lintDebug
```

Với app có flavor `staging`:

```text
Task có thể là lintStagingDebug.
Đừng lấy tên ví dụ rồi coi là hiện diện chắc chắn.
```

Một build type production có dependencies, manifest placeholders và minification khác debug. Nếu mục tiêu là phát hành lên Google Play, nên cân nhắc **Lint variant release hoặc một variant release-like** tương ứng trong các gate bổ sung, không chỉ debug.

**Nguồn kết quả:** Android Lint thường tạo các báo cáo HTML/XML/SARIF hoặc output khác theo AGP/config và đường dẫn của module. Đừng hardcode một đường dẫn duy nhất rồi cho rằng mọi phiên bản AGP giống nhau; kiểm output và cấu hình `lint { ... }` của project.

## 13. Quy tắc Lint theo build policy

Một cấu hình Kotlin DSL ví dụ:

```kotlin
android {
    lint {
        abortOnError = true
        checkReleaseBuilds = true
        // warningsAsErrors = true // Bật khi nhóm chốt policy.
    }
}
```

Giải thích:

- `abortOnError`: build sẽ thất bại khi Lint có issues đủ severity theo policy.
- `checkReleaseBuilds`: ảnh hưởng việc kiểm Lint ở release build theo plugin configuration; **không thay việc gọi task Lint đúng variant**.
- `warningsAsErrors`: có thể nâng warning thành error; không bật tràn lan mà không xem false positives/baseline.
- Custom rules và severity overrides cần review theo version AGP.

Một Lint gate tốt không chỉ “chạy thành công” mà còn chỉ ra **đã scan variant/module nào** và policy xử lý issues.

## 14. Baseline Lint: công cụ quản lý nợ, không phải nút tắt kiểm tra

Có dự án cũ chứa nhiều cảnh báo chưa thể sửa ngay. Android Lint hỗ trợ baseline theo cấu hình/plugin version; ý tưởng là:

- Lưu lại những issues đã biết/tồn đọng, kiểm soát số lượng và owner.
- CI **fail khi xuất hiện issues mới** vượt chính sách.
- Giảm dần baseline theo kế hoạch, ưu tiên security/correctness/accessibility.
- Review thay đổi baseline trên PR; không tự tái tạo baseline mỗi lần build để CI xanh.

**Anti-pattern:** mỗi khi Lint đỏ, CI tự chạy update baseline rồi commit/ghi đè file baseline, khiến lỗi mới biến mất. CI thường nên **đọc baseline đã duyệt**, không âm thầm chấp nhận thêm nợ kỹ thuật.

Nếu cảnh báo là truy cập file URI nguy hiểm hoặc permission/exported, không chôn nó trong baseline vô thời hạn chỉ để merge.

## 15. Lint suppression phải có phạm vi và lý do

Nếu một rule báo false positive đã xác minh, suppress tại phạm vi nhỏ nhất phù hợp và ghi lý do:

```kotlin
@SuppressLint("NewApi")
fun exampleOnlyWhenVersionIsSupported() {
    // Có guard API/runtime contract ở vị trí gọi hoặc trong hàm
    // đã được kiểm chứng; annotation không thay guard thật.
}
```

**Cảnh báo:** `@SuppressLint("NewApi")` không khiến API mới tự chạy được trên Android cũ. Có thể crash runtime nếu thiếu guard. Cách tốt hơn là dùng `Build.VERSION.SDK_INT` hoặc helper/`@RequiresApi` đúng contract, còn suppress chỉ là quyết định có căn cứ.

Một PR thêm `@SuppressLint("all")` hoặc đổi global severity rộng phải được reviewer xem như **thay đổi quality gate**, không chỉ sửa code bình thường.

## 16. Unit test JVM trong Android là tầng nào?

Thư mục thường gặp:

```text
app/src/test/java/...       # Local JVM unit tests
app/src/test/kotlin/...     # Khi source set/Gradle đã cấu hình
app/src/androidTest/java/...# Instrumentation Android device/emulator tests
```

Local unit tests với task `testDebugUnitTest` chạy **trên JVM của runner**, không cần thiết bị Android cho các test thuần Kotlin.

Phù hợp kiểm:

- Reducer/ViewModel state transformation có dispatcher/test lifecycle được chuẩn bị.
- Validation và command sequence rules.
- State machine sync: PENDING → IN_FLIGHT → ACKED/RETRYABLE.
- Conflict policy/retry classification.
- Account scope/generation guards.
- Serialization/model mapping thuần Kotlin.

Không nên coi mọi Android API đều hoạt động thật trong JVM local test. Android `android.jar` có thể chứa stub; nếu cần chạy code Android thật, dùng Robolectric (được cấu hình) hoặc instrumentation trên emulator/thiết bị tùy độ tin cậy cần thiết.

## 17. Unit test Kotlin thuần: không ACK sai command

Một ví dụ đủ nhỏ để hiểu gate:

```kotlin
data class PendingCommand(
    val accountId: String,
    val commandId: String,
    val sequence: Long
)

data class CommandAck(
    val accountId: String,
    val commandId: String,
    val acknowledgedSequence: Long
)

fun ackMatches(
    command: PendingCommand,
    ack: CommandAck
): Boolean =
    command.accountId == ack.accountId &&
    command.commandId == ack.commandId &&
    command.sequence == ack.acknowledgedSequence
```

Unit test JUnit 4:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AckMatchesTest {
    private val pending =
        PendingCommand("A", "R1", sequence = 7)

    @Test
    fun correctAckMatches() {
        assertTrue(
            ackMatches(
                pending,
                CommandAck("A", "R1", 7)
            )
        )
    }

    @Test
    fun ackForAnotherAccountIsRejected() {
        assertFalse(
            ackMatches(
                pending,
                CommandAck("B", "R1", 7)
            )
        )
    }

    @Test
    fun ackForAnotherCommandIsRejected() {
        assertFalse(
            ackMatches(
                pending,
                CommandAck("A", "R2", 7)
            )
        )
    }

    @Test
    fun staleSequenceIsRejected() {
        assertFalse(
            ackMatches(
                pending,
                CommandAck("A", "R1", 6)
            )
        )
    }
}
```

Đây là **hàm minh họa contract ACK**, không phải toàn bộ backend protocol. Trong thực tế, server có thể dùng ACK range/sequence; khi đó **định nghĩa lại expected và test cho đúng contract**, không copy nguyên logic này vào app mà bỏ qua server semantics.

CI dùng `testDebugUnitTest` chạy lớp test như trên (nếu được đặt đúng source set, cấu hình JUnit, Kotlin compilation và Android Gradle Plugin phù hợp).

## 18. Unit test ViewModel/StateFlow cần kiểm kết quả chứ không chờ thời gian tùy ý

Một state reducer thuần cho màn ghi chú:

```kotlin
sealed interface SaveState {
    data object Editing : SaveState
    data object Saving : SaveState
    data object SavedLocally : SaveState
    data object Synced : SaveState
    data class Failed(val reason: SaveFailure) : SaveState
}

enum class SaveFailure { STORAGE, SESSION_CHANGED }

fun stateAfterLocalCommit(
    committed: Boolean,
    sessionMatches: Boolean
): SaveState = when {
    !sessionMatches ->
        SaveState.Failed(SaveFailure.SESSION_CHANGED)
    !committed ->
        SaveState.Failed(SaveFailure.STORAGE)
    else ->
        SaveState.SavedLocally
}
```

Tests:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SaveStateTest {
    @Test
    fun commitSuccessIsOnlyLocalSaved() {
        assertEquals(
            SaveState.SavedLocally,
            stateAfterLocalCommit(
                committed = true,
                sessionMatches = true
            )
        )
    }

    @Test
    fun wrongSessionCannotSignalSaved() {
        assertEquals(
            SaveState.Failed(SaveFailure.SESSION_CHANGED),
            stateAfterLocalCommit(
                committed = true,
                sessionMatches = false
            )
        )
    }

    @Test
    fun failedRoomCommitCannotSignalSaved() {
        assertEquals(
            SaveState.Failed(SaveFailure.STORAGE),
            stateAfterLocalCommit(
                committed = false,
                sessionMatches = true
            )
        )
    }
}
```

**Không có test nào ở đây chứng minh Room thật đã commit**: reducer nhận `committed` từ bên ngoài. Cần integration test Room để xác minh thực tế transaction/outbox bền vững, và ViewModel test để xác minh caller chỉ phát `SavedLocally` sau commit thành công.

## 19. Coroutine tests: dùng scheduler điều khiển thay `Thread.sleep`

Với Kotlin coroutines/Flow, dùng `kotlinx.coroutines.test`:

```kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class DebounceDecisionTest {
    @Test
    fun delayCanBeControlledByTestScheduler() = runTest {
        var commitCalls = 0

        val job = backgroundScope.launch {
            delay(500)
            commitCalls++
        }

        runCurrent()
        assertEquals(0, commitCalls)

        testScheduler.advanceTimeBy(500)
        runCurrent()
        assertEquals(1, commitCalls)

        job.cancel()
    }
}
```

Đây là test **cách điều khiển virtual time**, chưa là unit test autosave business flow thật. Test sản phẩm cần drive ViewModel/repository có injected dispatcher và fake clock, rồi assert commit sau debounce theo contract.

Các chú ý:

- `MainDispatcherRule`/`Dispatchers.setMain` được dùng khi test ViewModel thực có `viewModelScope`; phải reset dispatcher sau test.
- `runTest` không tự điều khiển WorkManager/Android OS scheduler hoặc network thật.
- Tránh dùng `Thread.sleep(1_000)` làm bằng chứng “WorkManager đã xong”; CI runner chậm/nhanh khác nhau.
- StateFlow có conflation; test emission sequence cần chọn cách observe phù hợp (ví dụ Turbine, collector dùng test scheduler), không giả định mọi state trung gian đều luôn được emit.

## 20. Unit test nào nên chạy mọi PR, test nào nên nằm ở tầng khác?

| Loại test | Phù hợp chạy ở JVM CI job này? | Ví dụ |
|---|---|---|
| Hàm Kotlin thuần/reducer | **Có**. | ACK owner/sequence, conflict resolution. |
| ViewModel với fake repository và dispatcher | **Có**, nếu test setup đúng. | Loading/Ready/Failed, account switch. |
| Repository thuần dùng fake DAO/HTTP | **Có**, để test điều phối logic. | Không enqueue lệnh trùng. |
| Room query/transaction với database thực | **Có khi cấu hình Robolectric/SQLite phù hợp; nếu không, chạy instrumentation**. | Composite key A/N01 + B/N01. |
| WorkManager scheduler behavior/constraints | **Tùy test harness**; nhiều tình huống cần Android instrumentation. | Retry khi network trở lại. |
| Compose semantics/UI | **Thường instrumentation**, hoặc framework JVM phù hợp nếu có. | Nút Lưu đọc được bằng TalkBack. |
| Camera, biometric, notifications | **Device/emulator**. | Permission/OS interaction. |
| Macrobenchmark startup/scroll | **Tầng benchmark riêng trên thiết bị thật**, không gộp JVM unit test. | FrameTiming/StartupTiming. |
| Google Play AAB distribution | **Release validation riêng**. | Tester cài từ test track. |

Cần ghi rõ một test đã chạy ở **môi trường nào**. Unit test mock Room thành công không chứng minh SQLite migration không mất dữ liệu; một Android Lint PASS cũng không thay được device test.

## 21. Một workflow CI cần những khối công việc nào?

Đối với một ứng dụng Android Kotlin nhỏ, có thể bắt đầu từ một job:

```mermaid
flowchart TD
    A["pull_request / push main"] --> B["Checkout commit"]
    B --> C["JDK + Android SDK + Gradle Wrapper"]
    C --> D["Gradle compileDebugKotlin"]
    D --> E["Android Lint lintDebug"]
    E --> F["JVM tests testDebugUnitTest"]
    F --> G["assembleDebug (kiểm build)"]
    G --> H["Upload reports (kể cả khi lỗi)"]
    H --> I{"Gate result"}
    I -->|PASS| J["Required check green"]
    I -->|FAIL| K["PR bị chặn cho tới khi fix"]
```

Đây là một **mô hình kiểm tra PR**, chưa bao gồm instrumentation emulator, ký release AAB hoặc deploy Google Play. Có thể tách thành nhiều jobs song song, nhưng version/caching/artifact vẫn cần nhất quán.

**Ưu điểm một job lúc đầu:** ít cấu hình, cùng JDK/SDK và Gradle cache, báo lỗi dễ đọc. Khi dự án lớn, có thể tách `lint` và `unit-tests` để chạy song song nhưng không được bỏ các required gates.

## 22. GitHub Actions ví dụ: Kotlin + Android Lint + JVM unit test

Workflow dưới đây là **bản mẫu** dành cho dự án GitHub Actions có module `:app`, build type `debug`, Gradle Wrapper đã được commit. Đây không phải tệp CI đang tồn tại trong workspace này.

```yaml
name: Android CI

on:
  pull_request:
  push:
    branches: [main]

# Pull request chưa tin cậy không cần write permissions.
permissions:
  contents: read

concurrency:
  group: android-ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    name: Kotlin, Android Lint, JVM tests
    runs-on: ubuntu-latest
    timeout-minutes: 40

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Android SDK tools
        uses: android-actions/setup-android@v3

      - name: Set up Gradle and dependency cache
        uses: gradle/actions/setup-gradle@v4

      - name: Compile, lint, test and assemble
        run: |
          ./gradlew --no-daemon --stacktrace --console=plain \
            :app:compileDebugKotlin \
            :app:lintDebug \
            :app:testDebugUnitTest \
            :app:assembleDebug

      - name: Upload lint and unit-test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: android-ci-reports
          if-no-files-found: warn
          retention-days: 7
          path: |
            app/build/reports/tests/**
            app/build/test-results/**/*.xml
            app/build/reports/lint-results-*.html
            app/build/reports/lint-results-*.xml
```

**Cách đọc chính xác:**

- `on.pull_request`: chạy khi PR có sự kiện phù hợp trên GitHub; GitHub sẽ báo trạng thái check cho revision tương ứng.
- `on.push`: chạy khi nhánh chính được cập nhật; tên `main` chỉ là **giả định**.
- `permissions.contents: read`: workflow không cần quyền write repository cho việc build/test.
- `concurrency.cancel-in-progress`: hủy build cũ của **cùng ref** để ưu tiên commit mới; khi cần audit tất cả commit, cân nhắc policy khác.
- `ubuntu-latest` là môi trường hosted có thể thay đổi theo thời gian; muốn tái lập chặt, ghi runner image/OS hoặc pin image có policy cập nhật.
- **JDK 17 là ví dụ thường dùng cho dự án AGP 8.x**, không phải quy tắc vĩnh viễn. Cần lấy **JDK yêu cầu thực tế theo AGP/Gradle/Kotlin** và điều chỉnh.
- `setup-gradle` hỗ trợ Gradle dependency caching và những kiểm tra wrapper theo khả năng phiên bản action. Không cần tự thêm một cơ chế cache `~/.gradle` xung đột nếu chưa hiểu policy.
- `:app:compileDebugKotlin`, `:app:lintDebug`, `:app:testDebugUnitTest` là ví dụ cần được xác minh qua `tasks --all`.
- `if: always()` bảo đảm bước upload reports **được xem xét chạy dù kiểm tra trước fail**; upload thành công **không biến job fail thành success**.
- `retention-days: 7` là retention **ví dụ**; cần policy dự án và giới hạn GitHub/enterprise.

**Quan trọng:** tên actions và major versions được viết làm mẫu. Khi áp dụng thật, kiểm tra bản action được duy trì và pin **commit SHA hoặc release được tổ chức tin cậy phê duyệt** theo security policy. Không dùng mã từ workflow này mà bỏ qua quy trình supply-chain review.

## 23. Tại sao không viết `continue-on-error: true` để CI “xanh”?

Cấu hình nguy hiểm:

```yaml
- name: Unit tests
  continue-on-error: true
  run: ./gradlew :app:testDebugUnitTest
```

Nếu unit tests fail nhưng job tiếp tục kết thúc xanh, PR reviewer có thể hiểu sai rằng kiểm tra bắt buộc đạt. Với gate cốt lõi:

- **Không** bật `continue-on-error` cho Kotlin compile, Lint hoặc unit tests.
- **Có** thể dùng `if: always()` trên bước upload report, vì chỉ thu bằng chứng; nó không thay đổi kết quả Gradle step đã fail.
- Nếu muốn tất cả Gradle tasks cố chạy để nhận đủ reports, cân nhắc `--continue`: Gradle tiếp tục các task độc lập khi có failure nhưng vẫn **exit nonzero**; cần xác minh chính sách lỗi.
- Một test bị quarantine/flaky phải theo policy có owner, hạn xử lý và phạm vi cụ thể; không bỏ qua toàn bộ task.

**Không sửa gate chỉ để đổi màu status.** CI có giá trị vì phát hiện regression và chặn merge có rủi ro.

## 24. Chọn JDK/Android SDK theo toolchain của repo

Các version phối hợp:

```text
Gradle Wrapper distribution
       ↕
Android Gradle Plugin (AGP)
       ↕
Kotlin Gradle Plugin / Kotlin compiler
       ↕
JDK dùng chạy Gradle
       ↕
compileSdk + Android SDK build tools
       ↕
test libraries (JUnit, Coroutines, Robolectric...)
```

**Không phải tất cả các version đều hoán đổi tự do.**

CI phải:

1. Dùng wrapper đã commit, không ngẫu nhiên cài Gradle global mới.
2. Chọn JDK theo yêu cầu AGP/Gradle của **phiên bản dự án thực**; ví dụ JDK 17 chỉ là lựa chọn của pipeline mẫu.
3. Bảo đảm `compileSdk`/SDK components có thể được cài và license được xử lý theo môi trường CI.
4. Pin hoặc quản lý phiên bản plugin/dependency; tránh thay đổi ngoài ý muốn khi rerun.
5. Chọn Gradle toolchain cho Kotlin/Java targets phù hợp, không “sửa” lỗi bytecode bằng cách bỏ task.
6. Kiểm các nguồn Maven/Google repository và network access cần thiết.

Lỗi `Unsupported class file major version` hoặc AGP yêu cầu JDK khác là **mismatch environment/toolchain** trước khi kết luận logic ứng dụng có bug.

## 25. Gradle caching: tăng tốc nhưng phải giữ độ tin cậy

Trên runner GitHub hosted, dependencies có thể được cache giữa các CI jobs. Điều này làm build nhanh hơn, nhưng có bẫy:

- Cache không phải source of truth; Gradle phải tải đúng artifact khi cache miss.
- Cache cần khóa/namespace theo Gradle, OS và chính sách đã chọn; tránh tự cache tất cả tệp build output tạm mà không hiểu versioning.
- `gradle/actions/setup-gradle` có cơ chế caching riêng; dùng thêm `actions/setup-java cache: gradle` cùng lúc có thể chồng chéo và gây khó chẩn đoán.
- Không cache secret, key stores, token hoặc file environment chứa credential.
- Dự án có thể dùng dependency verification hoặc locking để tăng tính tái lập.
- PR từ fork có khả năng tương tác với cache theo quy tắc GitHub; không trao quyền truy cập dữ liệu riêng chỉ vì cache giúp nhanh.

Khi CI lỗi chỉ trên clean runner:

1. Chạy **không cache/clean checkout** một lượt để tìm phụ thuộc local.
2. Kiểm dependency versions, repositories, Gradle configuration cache compatibility.
3. Không xóa tất cả test/quality gate chỉ vì cache miss khiến build lâu hơn.
4. Ghi rõ cache hit/miss trong báo cáo điều tra.

**Gradle build cache** và **Gradle configuration cache** là hai cơ chế khác nhau. Không gọi chúng là “một cái cache” rồi bật/tắt đồng loạt mà không biết task/plugin có tương thích.

## 26. Pipeline phải xử lý Gradle Wrapper như mã chạy được

Một PR có thể sửa:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.properties
gradle/wrapper/gradle-wrapper.jar
settings.gradle.kts
build.gradle.kts
```

Đây là những vị trí có thể quyết định CI sẽ tải/chạy **mã nào**. Bảo mật tối thiểu:

- Review các tệp wrapper/plugin/repositories; pin hoặc verify distribution integrity theo hướng dẫn Gradle.
- Dùng action từ nguồn uy tín; pin commit SHA theo policy nếu môi trường yêu cầu.
- Không để PR từ fork nhận secrets release signing, service account hoặc deployment tokens.
- **Tránh `pull_request_target` để checkout/chạy trực tiếp mã PR không tin cậy** trong job có quyền/secrets cao; mặc định `pull_request` với quyền read là đơn giản hơn cho build/test.
- Tách CI PR không tin cậy khỏi workflows ký/phát hành có quyền rộng.
- Không chạy shell command được xây dựng từ title/branch name của PR mà không quote/validate.
- Nếu logs/test artifacts có thông tin nhạy cảm, giới hạn quyền xem và retention.

CI là một **bề mặt thực thi code**, không chỉ máy chạy linter.

## 27. GitHub Actions required checks: CI xanh mới có tác dụng

Một workflow có thể chạy nhưng **không chặn merge** nếu repository không thiết lập branch protection/ruleset.

Một chính sách tham khảo:

```text
Protected branch: main
Require PR review: theo quy trình nhóm
Require status check: "Kotlin, Android Lint, JVM tests"
Require branch up to date / merge queue: theo quy tắc dự án
Block merge when check: failed / pending / missing
No blanket bypass for ordinary contributors
```

Tên check trong mẫu thường là job name; khi workflow/jobs đổi tên, cần cập nhật rule. Các tùy chọn thực tế có thể khác theo hosting provider, branch rules và quyền tổ chức.

**Đừng chỉ nhìn “một workflow xanh”** nếu check đó không chạy trên đúng commit/merge ref mà repository yêu cầu. PR mới push commit phải có check tương ứng; nếu artifact sau merge khác biệt do merge queue, kiểm theo quy trình riêng.

## 28. Lưu test results và Lint reports để sửa lỗi

Một bộ output mẫu của AGP/Gradle thường nằm dưới:

```text
app/build/reports/tests/testDebugUnitTest/index.html
app/build/test-results/testDebugUnitTest/TEST-*.xml
app/build/reports/lint-results-debug.html
app/build/reports/lint-results-debug.xml
```

**Đường dẫn minh họa**, có thể thay đổi theo AGP/Gradle config và task name. Workflow mẫu dùng glob để tìm report phù hợp.

Một báo cáo tốt cho fail gồm:

- Build SHA/PR revision, module và task đã chạy.
- Test suite/test method name; assertion expected vs actual.
- Lint issue ID/severity/file/line; baseline/suppression nếu có.
- JDK/Gradle/AGP/Kotlin toolchain snapshot.
- Link report artifact hoặc CI logs đã redact.
- Trạng thái `PASS/FAIL/BLOCKED`, không chỉ “Run completed”.

Nếu task compile fail trước khi test start, **không có file JUnit report là bình thường**: đánh `BLOCKED_NOT_EXECUTED` cho unit tests, không đánh PASS vì “không có test fail”.

## 29. Khi thiếu report, không được suy rằng test đã PASS

Các khả năng:

| Quan sát | Có thể xảy ra | Hành động |
|---|---|---|
| `:app:compileDebugKotlin` fail | Source compile error hoặc mismatch toolchain. | Xem compiler output; test chưa chạy. |
| `:app:lintDebug` fail | Lint errors hoặc cấu hình lint/task. | Xem issue report và exit code. |
| `:app:testDebugUnitTest` fail | Assertion fail, timeout, crash test process. | Xem JUnit XML/HTML, stack trace. |
| Không có JUnit XML | Task chưa chạy, skip, no tests discovered hoặc path khác. | Xem task execution/logs, test discovery. |
| Workflow xanh nhưng không chạy `testDebugUnitTest` | Command sai/chỉ assemble. | Sửa cấu hình CI, không gắn nhãn unit test pass. |
| Report upload fail | Có thể là path/policy/quyền/budget. | Điều tra artifacts, không che kết quả tests. |

**Các bước không chạy vì lỗi trước** là `BLOCKED`, không tự chuyển thành `PASS`.

## 30. Chạy tất cả module: đừng để :app che thiếu coverage

Ví dụ cấu trúc:

```text
:app
:core:model
:core:data
:core:network
:feature:notes
:feature:auth
```

Một module JVM thuần có thể có task `:core:model:test`; một module Android library có `:core:data:testDebugUnitTest` và `:core:data:lintDebug` nếu áp Android Gradle Plugin.

Hai cách chọn:

**Cách A — Explicit tasks theo module/variant:** dễ audit, phải cập nhật khi thêm module.

```bash
./gradlew --no-daemon --console=plain \
  :core:model:test \
  :core:data:testDebugUnitTest \
  :core:data:lintDebug \
  :feature:notes:testDebugUnitTest \
  :feature:notes:lintDebug \
  :app:testDebugUnitTest \
  :app:lintDebug
```

**Cách B — Root-level aggregate tasks:** dùng `check` hoặc custom task aggregate **sau khi xác minh dependency graph và scope**, có thể tiện bảo trì khi nhiều module.

Không copy task của module giả định khi repo thật chưa có. Nếu module mới được thêm, pipeline phải có policy tự phát hiện/đăng ký để không âm thầm bỏ qua.

## 31. Nếu dùng ktlint, detekt hoặc formatter thì thêm gate riêng

Kotlin compile **không kiểm tất cả style conventions**; Android Lint cũng không phải ktlint.

Ví dụ sau khi dự án **đã áp plugin tương ứng**:

```bash
./gradlew :app:ktlintCheck
./gradlew :app:detekt
```

Tên chính xác phụ thuộc plugin. Có thể cần các task theo source set/variant như `ktlintMainSourceSetCheck` hoặc `detektDebug`. Kiểm `tasks --all` và docs phiên bản đang dùng.

Một rollout chính sách:

1. Chọn formatter/linter và phiên bản, ghi trong version catalog/Gradle.
2. Có cấu hình code style thống nhất local + CI.
3. Format code local trước khi PR; CI chỉ **check**, không tự sửa silently.
4. Bổ sung baseline/suppression có kiểm soát nếu repo cũ cần.
5. Test trên clean checkout để không phụ thuộc IDE plugin.

**Không được khẳng định `:app:ktlintCheck` chạy được** chỉ vì app viết bằng Kotlin.

## 32. Lint phát hiện accessibility, nhưng Compose test vẫn cần

Một lỗi Lint có thể chỉ ra resource/content descriptions hoặc vấn đề Android API, nhưng UI Compose có semantics runtime:

```kotlin
@Composable
fun SaveButton(onClick: () -> Unit) {
    IconButton(onClick = onClick) {
        Icon(
            imageVector = Icons.Default.Save,
            contentDescription = "Lưu ghi chú"
        )
    }
}
```

Ví dụ trên là một ý tưởng thiết kế. CI Lint có thể kiểm một số vấn đề trong code; để chứng minh TalkBack thực sự điều hướng được, cần Compose semantics/instrumentation test, font scale và device manual.

**Đừng đánh PASS accessibility toàn sản phẩm chỉ vì Android Lint không báo issue.**

## 33. Lint và unit test phải chạy trên cùng code revision

Giả sử:

```text
PR commit A: compile PASS, lint PASS, unit PASS
Developer force-push commit B: đổi DAO ownership predicate
Workflow cũ của commit A vẫn xanh
```

Nếu reviewer merge commit B mà chưa có checks tương ứng, kết quả A **không bảo đảm** B. Dùng required checks/ruleset để gắn status với revision/merge queue phù hợp.

Một pipeline nên lưu:

```text
commit SHA
PR number/ref (nếu có)
workflow run ID
run attempt
Gradle/AGP/Kotlin/JDK info
lint/test report hash hoặc artifact ID
```

Không ghi token, note contents, dữ liệu tài khoản thật trong report.

## 34. Phân loại lỗi CI trước khi sửa

| Nhóm lỗi | Triệu chứng | Cách xử lý |
|---|---|---|
| **Compile error** | Kotlin unresolved reference/type mismatch. | Fix source/dependency, chạy compile lại. |
| **Lint issue** | Một lint ID với severity và file/line. | Sửa nguyên nhân hoặc suppress có lý do. |
| **Test assertion** | Expected khác actual. | Điều tra logic hoặc test expectation sai. |
| **No tests found** | Task chạy nhưng không discover test. | Kiểm source set, JUnit runner, package/filter. |
| **SDK/JDK mismatch** | AGP/Gradle yêu cầu JDK/compile SDK khác. | Đồng bộ toolchain. |
| **Dependency resolution** | Repository không reachable hoặc artifact missing. | Kiểm pin versions, repository, mạng, cache. |
| **Flaky/race** | Cùng SHA lúc pass lúc fail. | Giả lập scheduler/clock/network, fix nondeterminism. |
| **Runner timeout/OOM** | Job bị kill/cạn RAM, không có assertion rõ. | Tối ưu memory, resource budget, timeout có căn cứ. |
| **Secret/permission issue** | Fetch private repo/service fail. | Cấu hình least privilege, tách trust boundary. |
| **Artifact reporting** | Job có test report nhưng upload không thành. | Kiểm glob/path/permissions/retention. |

**Không chọn “rerun until green” làm chiến lược sửa flaky test**, vì nó làm required check thiếu tin cậy. Rerun phục vụ thu thập tín hiệu, kết luận phải dựa vào nguyên nhân và test ổn định.

## 35. Flaky test: bốn nguồn phổ biến ở Android

1. **Thời gian thật:** `Thread.sleep`/`delay` cứng; VM/scheduler khác nhau trên CI.
2. **Shared state:** Room file, singleton/session, fake backend, temp directories không reset giữa test.
3. **Concurrency:** coroutine/Flow emissions được assert theo thứ tự không có guarantee.
4. **Môi trường:** default locale/timezone, process environment, network API, cached dependencies và random seed.

Ví dụ test sai:

```kotlin
@Test
fun syncEventuallyCompletes() {
    triggerSync()
    Thread.sleep(500)
    assertEquals(0, pendingCount())
}
```

Nó có thể PASS trên máy nhanh và FAIL trên runner chậm, hoặc phát ra PASS giả khi command bị ACK sớm do bug.

Thay bằng test driver/fake scheduler/virtual time, assert trạng thái sự kiện/transaction. Với WorkManager system-level, dùng test harness/driver, còn behavior thực của Doze/force-stop thuộc emulator/device suite riêng.

## 36. Test không nên phụ thuộc backend internet trong job PR

CI unit test cần đủ độc lập:

- Dùng fake repository/HTTP client hoặc MockWebServer cho request/response.
- Không dùng token production/service thật chỉ để test reducer.
- Seed Room test DB có A/N01 và B/N01 trùng ID, không test bằng dữ liệu người dùng.
- Khi test retry, fake server **commit rồi drop response**, sau đó replay ACK khi retry cùng command ID.
- Nếu test API contract thật, chạy ở job riêng có credential/environment isolation và policy rõ.

**Vì sao?** Backend staging đang down không nhất thiết có nghĩa source Kotlin bị lỗi. Phân loại rõ **unit gate** và **integration environment gate**, cả hai đều có giá trị nhưng không nên lẫn nhau.

## 37. Test coverage: hữu ích nhưng không tự động là quality gate

Coverage cao có thể cho thấy đường code được thực thi, nhưng **không chứng minh assertions tốt**.

Một module có thể đạt 95% line coverage nhưng bỏ qua:

- Account A và B cùng noteId N01.
- HTTP timeout sau server commit.
- WorkManager constraint chuyển mạng.
- Room migration từ schema cũ.
- Compose state từ phiên cũ sau A→B→A.

Khi đặt coverage gate:

- Chọn công cụ (ví dụ JaCoCo/Kover) và version theo build stack thật.
- Xác định modules/source sets và exclusions hợp lý.
- Đặt ngưỡng có căn cứ, không kéo số bằng test không có assertion.
- Luôn yêu cầu test scenarios cho các invariant P0/P1 dù coverage tổng thể cao.

**Nói “CI xanh + coverage 90% = ứng dụng an toàn” là kết luận không đủ căn cứ.**

## 38. Mức độ ưu tiên chất lượng cho PR và nhánh chính

Một policy tham khảo:

| Gate | PR | Main | Beta/release |
|---|---|---|---|
| Kotlin compile của variant liên quan | Bắt buộc. | Bắt buộc. | Bắt buộc trên release-like. |
| Android Lint | Bắt buộc. | Bắt buộc. | Bao thêm release variant. |
| JVM unit tests | Bắt buộc. | Bắt buộc. | Bắt buộc và có evidence. |
| ktlint/detekt nếu áp plugin | Bắt buộc theo rollout policy. | Bắt buộc. | Bắt buộc. |
| Room migration/integration | Ưu tiên khi đổi schema/data. | Chạy định kỳ/required. | Bắt buộc trên upgrade paths. |
| Device/instrumentation/Compose tests | Tùy chi phí, nhóm critical flows. | Theo matrix/định kỳ. | Bắt buộc các luồng cốt lõi. |
| Macrobenchmark/vitals | Không nhất thiết mọi PR. | Scheduled/baseline runs. | Perf gate theo risk + beta monitoring. |
| AAB signing/Play test track | Không dùng secret release cho PR chưa tin. | Release pipeline riêng. | Check bản cài thực và rollout process. |

**Mỗi tổ chức có thể chọn cadence khác**. Bảng là khung ra quyết định, không phải quy định Google Play. Điều quan trọng là PR không được merge khi **gate bắt buộc** chưa đạt, và bản release có thêm kiểm chứng phù hợp rủi ro.

## 39. Khi nào chạy CI trên pull_request và khi nào dùng workflow khác?

- `pull_request`: kiểm code đề xuất; quyền hạn thấp, không cấp production secrets.
- `push` nhánh `main`: kiểm trạng thái sau merge; có thể thực hiện build smoke và lưu artifacts theo policy.
- `schedule`: jobs tốn thời gian như device matrix, dependency scan hoặc test ổn định định kỳ.
- `workflow_dispatch`: chạy thủ công khi cần điều tra/so sánh.
- **Release pipeline**: tách để ký AAB/đẩy Play và giới hạn môi trường/approvals.

Không dùng `pull_request_target` chỉ để được truy cập secret khi code từ fork chưa tin cậy. Các workflow phát hành cần riêng trust boundary, signing keys, service-account permissions, approvals và artifact provenance.

## 40. Tối ưu tốc độ CI mà không cắt bỏ bảo vệ

Một job chạy lâu cần tối ưu theo dữ liệu:

1. Ghi duration từng task từ Gradle logs/build scan được phép.
2. Kiểm cache hit/miss, JDK/SDK install time, Gradle configuration time.
3. Chạy tasks có DAG phù hợp, tránh cấu hình lặp và Gradle invocation không cần thiết.
4. Xác định các test JVM quá chậm vì sleep/real network, chuyển sang fake/time control.
5. Tách module tasks độc lập thành jobs/matrix khi đủ lợi ích.
6. Dùng Gradle build cache/configuration cache **khi task/plugins tương thích**.
7. Cân nhắc test sharding, nhưng bảo đảm mọi test được discover và không có shared-state race.
8. Giữ Lint/compile/unit tests làm required gates, không loại bỏ vì “mất vài phút”.

**Số đo tốc độ pipeline** là metric vận hành: p50/p95 job duration, tỷ lệ flaky rerun, queue wait, cache hit ratio. Đừng báo CI nhanh hơn vì đã bỏ 30% tests mà không nêu mất coverage.

## 41. Chẩn đoán một PR đỏ theo thứ tự thực tế

Giả sử PR “Offline save” fail.

```text
Commit: abc123 (ví dụ)
Task :app:compileDebugKotlin  SUCCESS
Task :app:lintDebug          SUCCESS
Task :app:testDebugUnitTest FAILED

Failing test:
  AckMatchesTest.ackForAnotherAccountIsRejected
Expected: false
Actual:   true
```

Điều tra:

1. Kiểm test đã chạy trên commit abc123 thật.
2. Đọc assertion, xem `ackMatches` có kiểm `accountId` không.
3. Nếu code chỉ so `commandId` + `sequence`, sửa rule/implementation.
4. Chạy test đơn lẻ local với đúng variant; sau đó chạy lại toàn suite.
5. Re-run CI trên commit có fix; không reuse status từ commit trước.
6. Nếu lỗi liên quan backend contract, bổ sung integration test riêng và ghi phạm vi CI đã bao phủ.

Một lỗi unit test trong policy owner/ACK có thể là **P0 dữ liệu** ngay cả khi app vẫn build và Android Lint không báo gì. Đó là lý do ba gate cần thiết nhưng vẫn phải có **tests có ý nghĩa**.

## 42. Định nghĩa tiêu chí đạt cho pipeline

Một bản CI gate minh họa cho `Sổ Tay Beta 0.9.0`:

| AC-ID | Điều kiện nghiệm thu | Độ ưu tiên | Evidence cần lưu |
|---|---|---|---|
| **CI-01** | Runner checkout đúng commit và dùng Gradle Wrapper của repo đã được kiểm tin cậy. | P0 | Git SHA, wrapper/version metadata. |
| **CI-02** | Kotlin code module/variant bắt buộc compile PASS. | P0 | Task output/exit code. |
| **CI-03** | Android Lint chạy trên variant/module đã duyệt và không có issue chặn. | P1 | Lint report + policy/baseline. |
| **CI-04** | Local unit tests được discover và tất cả test bắt buộc PASS. | P0 | JUnit XML/HTML, test count. |
| **CI-05** | Job fail khi một gate fail; report vẫn được thu theo policy. | P0 | GitHub check status + artifacts. |
| **CI-06** | Không chạy code PR không tin cậy trong job có secret/phạm vi quyền cao. | P0 | Workflow permissions/security review. |
| **CI-07** | Kết quả check gắn đúng commit/merge ref, branch ruleset chặn PR đỏ. | P0 | Required status settings/test merge. |
| **CI-08** | Clean runner tái lập, version/dependency policy rõ. | P1 | Wrapper/AGP/JDK/SDK versions, log. |
| **CI-09** | Flaky tests đã được kiểm soát, không “rerun đến xanh”. | P1 | Flaky issue/owner + regression test. |
| **CI-10** | Unit/lint reports không chứa secrets, dữ liệu tài khoản hoặc ghi chú thật. | P0 | Report redaction + artifact access review. |
| **CI-11** | Khi thêm module/variant, quality gate cũng được cập nhật. | P1 | Module task inventory/test discovery. |
| **CI-12** | Release branch dùng kiểm tra release-like/thiết bị nếu sản phẩm yêu cầu. | P1 | Release QA/test track evidence. |

Ngưỡng P0/P1 là **chính sách nội bộ minh họa**. Nếu repo không dùng GitHub Actions, ánh xạ logic gate sang GitLab CI/Jenkins/Buildkite hoặc dịch vụ tương đương; không lấy tên job GitHub làm chuẩn độc quyền.

## 43. Những trường hợp không nên chặn PR vì lỗi environment tạm thời

Ví dụ:

```text
Runner đang mất kết nối tới Maven Central.
Task tải dependency fail, compiler chưa chạy.
Không có JUnit report.
```

Đây là một **lần chạy không chứng minh chất lượng source**; ghi `BLOCKED/INFRA_FAILURE`, không tự gọi là Kotlin FAIL hay PASS. Có thể rerun khi dependency service phục hồi.

Nhưng không được dùng nhãn “infra flake” để bỏ qua:

- Một assertion lặp lại fail trên clean runner.
- Unit test timeout do race trong code sản phẩm.
- Lint warning/error mới.
- Mismatch JDK do workflow chọn sai version.
- Dependency chưa được khai báo nhưng developer có trong local cache.

**Ranh giới quyết định:** một lỗi hạ tầng tạm thời có thể được rerun sau khi xác minh môi trường; một lỗi cấu hình CI hoặc logic test vẫn cần sửa code/config và ghi nhận nguyên nhân.

## 44. Báo cáo PR nên giúp reviewer ra quyết định

Mẫu kết quả:

```text
PR: #142 — Offline note save
Commit SHA: abc123 (ví dụ)
Runner: ubuntu-latest / image revision ghi trong log
JDK: 17 (theo demo toolchain)
Gradle: từ Wrapper version của repo
Scope:
  :app:compileDebugKotlin   PASS
  :app:lintDebug            PASS
  :app:testDebugUnitTest    FAIL (1/146 tests)
  :app:assembleDebug        NOT_RUN (do task failure)
Key failure:
  AckMatchesTest.ackForAnotherAccountIsRejected
Risk:
  ACK có nguy cơ không scoped đúng account
Decision:
  NO-GO for merge
Evidence:
  JUnit XML + lint report + build log đã redact
```

**Không nhất thiết mọi task được Gradle thực thi theo thứ tự từ trên xuống**; trong một Gradle invocation, tasks chạy theo dependency DAG và Gradle behavior. Báo cáo `NOT_RUN` phải lấy từ thực tế task graph/log.

Không gửi email/token/nội dung ghi chú trong failure screenshots và artifacts. Một report sau PR cần nêu **mục tiêu, phạm vi, kết quả và blocker**; không chỉ paste toàn bộ log 10.000 dòng.

## 45. Khi workflow cần tách jobs song song

Khi dự án có hàng trăm tests và Lint tốn thời gian, tách thành:

```text
prepare/check toolchain
  ↘ compile + lint
  ↘ JVM unit test
  ↘ optional static analysis
all required checks → merge gate
```

Một bản GitHub Actions rút gọn về ý tưởng:

```yaml
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      # Checkout/JDK/SDK/setup-gradle như mẫu mục 22.
      - name: Android Lint
        run: ./gradlew --no-daemon :app:lintDebug

  unit_test:
    runs-on: ubuntu-latest
    steps:
      # Mỗi job là runner riêng; phải tự setup toolchain.
      - name: JVM unit tests
        run: ./gradlew --no-daemon :app:testDebugUnitTest
```

**Đây là pseudocode YAML minh họa việc tách job**, **không phải workflow chạy được khi copy nguyên**, vì các bước checkout/JDK/SDK/Gradle được lược bỏ. Khi triển khai thật, viết đầy đủ từng job hoặc tạo reusable workflow/composite action được kiểm tin cậy.

Khi song song:

- Mỗi job có filesystem/cache scope riêng, không tự chia sẻ output trừ khi upload/download artifacts có kiểm soát.
- Both jobs phải dùng cùng SHA và toolchain policy.
- Branch rules yêu cầu **cả hai checks**, không chỉ một.
- Nếu thêm `needs`/aggregate status job, phải xử lý failure/skipped đúng để không tạo gate xanh giả.
- Chia jobs chỉ có ích khi chi phí runner/caching và thời gian thực có lợi; một job đơn giản dễ debug hơn lúc mới bắt đầu.

## 46. Ma trận 30 tình huống kiểm thử CI

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **C01** | PR Kotlin compile PASS | Compiler task executed và green. |
| **C02** | PR có unresolved reference | Compile FAIL, merge blocked. |
| **C03** | Kotlin nullable mismatch | Compile FAIL, báo vị trí. |
| **C04** | PR code hợp lệ nhưng Lint error | Lint FAIL, merge blocked. |
| **C05** | Lint warning với policy warnings-as-errors tắt | Đúng severity theo policy, không tự đổi policy. |
| **C06** | Lint baseline có issue cũ | Baseline giữ issue cũ, issue mới vẫn được phát hiện. |
| **C07** | PR tự tăng baseline để che issue | Review/gate nhận diện thay đổi baseline cần duyệt. |
| **C08** | Unit test một assertion fail | Gradle return nonzero, check đỏ. |
| **C09** | Unit test chưa được discover | Không gắn nhãn đã PASS nếu coverage/test count thiếu. |
| **C10** | Compile fail nên JUnit report không sinh | Unit result = NOT_RUN/BLOCKED. |
| **C11** | Test reports upload khi task fail | Upload vẫn chạy, job cuối vẫn FAIL. |
| **C12** | `continue-on-error: true` trên unit test | Phát hiện policy vi phạm; sửa ngay. |
| **C13** | PR từ fork | Chạy CI read-only, không có secrets production. |
| **C14** | PR sửa wrapper JAR/URL | Wrapper integrity/security review. |
| **C15** | PR thay Gradle/AGP/Kotlin | Kiểm compatibility JDK/SDK và toàn suite. |
| **C16** | Repo sạch thiếu file do developer quên commit | CI compile fail đúng, sửa commit. |
| **C17** | Cache bị miss | Build vẫn resolve dependency đúng, không phụ thuộc local cache. |
| **C18** | Cache cũ làm fail lạ | Re-run clean policy, điều tra dependency/cache. |
| **C19** | Module `:core:data` mới có tests | CI scope cập nhật để chạy module test. |
| **C20** | Thêm product flavor `staging` | Đổi task đúng variant qua Gradle task discovery. |
| **C21** | JVM test gọi Android API chưa mock | FAIL phù hợp, quyết định Robolectric/instrumentation. |
| **C22** | Coroutines test dùng `Thread.sleep` và flake | Dùng test scheduler/fake dependency. |
| **C23** | Test phụ thuộc timezone/locale | Set inputs/clock/locale ổn định trong test. |
| **C24** | Test gọi backend production | Tách fake/mock; không cấp secret vào PR untrusted. |
| **C25** | Device UI tests không nằm trong JVM job | Có suite riêng, không claim full UI coverage. |
| **C26** | Commit mới được push sau CI xanh cũ | Required checks cho SHA mới, không reuse PASS. |
| **C27** | CI timeout trước tests | Báo infra/config BLOCKED, không PASS tests. |
| **C28** | Test artifacts chứa token/body ghi chú | FAIL privacy gate và sanitize artifacts. |
| **C29** | Release variant bị R8 issue | Release-like gate bổ sung, PR debug PASS không đủ. |
| **C30** | Pipeline xanh nhưng Play tester không cài được AAB | Release validation vẫn phải FAIL/blocked riêng. |

Một test Cxx PASS cần **bằng chứng kiểm đúng tình huống**, không chỉ người viết workflow nói nó sẽ chạy. Với các tình huống security, dùng test harness/mock dữ liệu, không thực sự làm rò secret vào workflow.

## 47. Bài tập thực hành

### Bài 1 — Chọn ba Gradle task

Dự án có module `:app` và build type `debug`. Hãy nêu ba task kiểm Kotlin compiler, Android Lint và local unit tests. Task nào không được dùng thay cho unit test?

### Bài 2 — Phân biệt compile và logic

Hàm `ackMatches` chỉ so `commandId`, không so `accountId`. Kotlin compile PASS. CI còn cần test gì và vì sao?

### Bài 3 — Lint phát hiện vấn đề API

Lint cảnh báo dùng API mới hơn `minSdk` không có guard. Developer thêm `@SuppressLint("NewApi")`. Có thể coi vấn đề đã được sửa chưa?

### Bài 4 — CI YAML

Trong mẫu workflow mục 22, hãy giải thích `pull_request`, `push main`, `permissions.contents: read`, `if: always()` và `cancel-in-progress`.

### Bài 5 — JDK mismatch

Local Android Studio build được, CI báo AGP yêu cầu JDK khác. Đây là source Kotlin syntax error hay environment mismatch? Hướng khắc phục?

### Bài 6 — Local unit và Android instrumentation

Vì sao `testDebugUnitTest` không tự chứng minh TalkBack hoạt động hoặc WorkManager chạy đúng trong Doze? Cần tầng test nào?

### Bài 7 — Test discovery

Gradle unit task trả success nhưng logs cho thấy 0 test được thực thi. Có đủ điều kiện CI-04 PASS không? Nêu hành động.

### Bài 8 — Reports khi fail

Compiler fail trước unit tests. Workflow vẫn upload artifacts. Unit tests nên được báo `PASS`, `FAIL` hay `NOT_RUN/BLOCKED`?

### Bài 9 — Warning policy

Nhóm muốn warnings-as-errors cho Kotlin compiler. Những rủi ro nào cần chuẩn bị khi cập nhật Kotlin/AGP?

### Bài 10 — ktlint/detekt

Developer copy `./gradlew :app:ktlintCheck` nhưng task không tồn tại. Vì sao? Cần làm gì?

### Bài 11 — Lint baseline

Mỗi PR tự chạy lệnh tạo baseline mới trước Lint, không có reviewer. Hệ quả và cách thiết kế lại?

### Bài 12 — Flaky test

Test ViewModel dùng `Thread.sleep(300)` và lúc pass lúc fail trên CI. Cần thay bằng cách kiểm nào?

### Bài 13 — Gradle Wrapper

Vì sao nên chạy `./gradlew` thay vì `gradle` global? Khi PR sửa wrapper URL/JAR, cần bảo vệ điều gì?

### Bài 14 — PR từ fork

Workflow PR chạy script dự án không tin cậy và có Google Play service account token trong environment. Sai ở đâu? Đề xuất trust boundary.

### Bài 15 — Thêm module

Repo bổ sung `:core:model` (JVM) với 15 unit tests nhưng CI chỉ gọi `:app:testDebugUnitTest`. Có thể tuyên bố toàn project test PASS không?

### Bài 16 — CI và coverage

Một project có 95% line coverage nhưng không test A/N01 và B/N01 trùng ID hoặc timeout sau server commit. Có an toàn cho beta không?

### Bài 17 — Required status check

Workflow xanh trên commit A nhưng PR force-push commit B và team merge dựa vào A. Cần sửa repository rule nào?

### Bài 18 — Cache

Sau khi xóa Gradle cache, clean runner không tải được dependency do private registry thiếu auth. Có nên skip dependency trong CI không? Cần điều tra gì?

### Bài 19 — Tách jobs

Nhóm muốn tách Lint và JVM tests chạy song song. Hãy nêu ba điều kiện để không tạo gate xanh giả hoặc thiếu toolchain.

### Bài 20 — Release quality

CI PR đã PASS Kotlin, Lint và unit tests. Điều này đã đủ bảo đảm AAB lên Google Play hoạt động tốt và hiệu năng đạt không? Hãy thiết kế các bước bổ sung phù hợp.

## 48. Lời giải gợi ý và tự đối chiếu

**Bài 1.** `:app:compileDebugKotlin`, `:app:lintDebug`, `:app:testDebugUnitTest` với giả định module/variant tồn tại. `assembleDebug` biên dịch/package nhưng **không thay** việc chạy unit test. Xác minh task thật bằng `tasks --all`.

**Bài 2.** Compiler chỉ kiểm cú pháp/types. Cần unit test ACK từ owner B bị từ chối với command A, và backend/Room integration test nếu có dữ liệu đồng bộ. Thiếu owner có thể ACK nhầm command.

**Bài 3.** Chưa. `@SuppressLint` che tín hiệu, không tạo guard runtime. Dùng API-level condition hoặc kiến trúc fallback, test trên minSdk/device, suppress nếu rule được xác nhận false positive.

**Bài 4.** PR trigger chạy khi code được đề xuất; push main kiểm sau merge; read permission giới hạn token quyền; `always()` giúp upload reports khi trước đó fail; concurrency hủy run cũ của cùng ref để ưu tiên code mới.

**Bài 5.** Environment/toolchain mismatch. Kiểm AGP/Gradle/Kotlin compatibility, JDK runner và wrapper, sửa setup-java/toolchain config; không xóa unit tests hoặc downgrade JDK theo cảm tính.

**Bài 6.** Local JVM tests không có đầy đủ OS/device UI/runtime. Dùng Compose instrumentation/emulator/TalkBack manual và WorkManager instrumentation/device tests ở tầng thích hợp.

**Bài 7.** Chưa đủ. Kiểm source sets, runner, test classes, Gradle task, filters; thêm kiểm **số test tối thiểu/suite inventory** theo policy, không lấy success của task rỗng làm bằng chứng.

**Bài 8.** `NOT_RUN/BLOCKED` vì test chưa thực thi. Upload report có thể không thấy JUnit XML; chỉ compiler có kết quả FAIL, không tự chuyển test thành PASS.

**Bài 9.** Warnings có thể tăng sau upgrade compiler, plugin DSL có thể đổi, cần baseline/owner/rollout và test compatibility. Bật policy theo review thay vì biến mọi warning cũ thành blocker bất ngờ.

**Bài 10.** Ktlint không là task built-in của Kotlin/AGP; cần áp plugin + version/config được duyệt và xác minh task name/variant thực bằng Gradle.

**Bài 11.** Tự làm mới baseline có thể hợp thức hóa issues mới, tạo “Lint xanh giả”. Baseline được review và version control; CI đọc baseline chứ không âm thầm update.

**Bài 12.** Dùng `kotlinx.coroutines.test` virtual time, TestDispatcher/FakeClock, barrier hoặc flow collector kiểm sự kiện, không dựa vào sleep theo tốc độ CI.

**Bài 13.** Wrapper cố định Gradle distribution của repo. PR thay JAR/URL có thể đổi mã runner thực thi; cần validate wrapper, distribution checksum, review dependencies/plugins và least privilege.

**Bài 14.** Secret cấp vào job chạy mã không tin cậy là rủi ro lộ khóa/chiếm quyền Play. PR check chỉ read, không secret; release signing/Play upload ở workflow riêng, permissions/approval controls và artifact provenance.

**Bài 15.** Không. Module mới có thể không được `:app` task bao phủ, tùy dependency graph. Thêm `:core:model:test` hoặc aggregate task verified; theo dõi modules inventory.

**Bài 16.** Không. Coverage không thay assertions cho owner isolation/idempotency, cần deterministic tests và integration/server contract test cho các bất biến mất/rò dữ liệu.

**Bài 17.** Thiết lập required status checks cho revision phù hợp, yêu cầu branch up-to-date hoặc merge queue theo policy; không reuse green check của commit A cho B.

**Bài 18.** Không skip. Kiểm repository auth, dependency coordinates/pinning, access policy runner, secret scope cho private registry đáng tin; không cấp production token cho PR untrusted, có chiến lược mirror/dependency access được duyệt.

**Bài 19.** Mỗi job checkout/setup JDK/SDK/Gradle đúng, chạy cùng commit, branch rules yêu cầu **cả lint và unit**; outputs/report paths rõ, trạng thái job fail không bị bypass.

**Bài 20.** Chưa đủ. Cần Room migration/integration, device/Compose UI tests, WorkManager background scenarios, Macrobenchmark release-like, ký/AAB/Play test track validation, privacy/security QA và theo dõi crash/ANR sau beta. Gate CI là một tầng trong release process.

## 49. Checklist triển khai CI trước khi dùng thực tế

- [ ] Ghi rõ Android module/variant và Gradle task thực bằng `tasks --all`.
- [ ] Commit Gradle Wrapper đầy đủ, validate integrity/URL/JAR theo security policy.
- [ ] Dùng JDK đúng với Gradle/AGP/Kotlin của repo, không hardcode theo bài mẫu.
- [ ] Đảm bảo Android SDK/`compileSdk` và licenses có sẵn trong runner.
- [ ] Workflow chạy trên PR và nhánh chính theo policy; check gắn đúng SHA.
- [ ] Pull request không tin cậy dùng quyền read, không có Play signing secrets.
- [ ] CI chạy Kotlin compile task bắt buộc, fail nếu compile error.
- [ ] CI chạy Android Lint đúng variant/module, policy error/baseline rõ.
- [ ] Không tự update lint baseline hay suppress warnings mù quáng để green.
- [ ] CI chạy local JVM unit tests thực, kiểm test discovery/số suite kỳ vọng.
- [ ] Tests dùng fake clock/HTTP/repository, không phụ thuộc network production.
- [ ] Unit tests có assertions cho ViewModel/Flow, Room command logic, ACK owner/sequence và retry.
- [ ] Phân biệt local JVM, Robolectric và emulator/`androidTest`; không claim quá phạm vi.
- [ ] Nếu áp ktlint/detekt, plugin/tasks đã được cấu hình và xác minh.
- [ ] Không bật `continue-on-error` cho quality gates bắt buộc.
- [ ] Reports được upload khi có fail nhưng không chuyển job fail thành green.
- [ ] Báo cáo lỗi phân biệt Compile/Lint/Test/Infra/Blocked; không coi report thiếu là PASS.
- [ ] Paths/test artifacts không chứa token, ghi chú thật hoặc PII.
- [ ] Có branch protection/ruleset yêu cầu CI xanh trên revision phù hợp.
- [ ] Khi thêm module/flavor, cập nhật test matrix và inventory tasks.
- [ ] Không dùng “rerun đến xanh” để bỏ qua flaky test; có owner/regression.
- [ ] Có clean checkout/cache miss verification và dependency/version policy.
- [ ] Không chồng nhiều Gradle caches không hiểu vì dễ làm khó chẩn đoán.
- [ ] Các release artifacts ký/AAB/Play thuộc workflow riêng có quyền cao và approvals.
- [ ] Có instrumentation/device/performance/Google Play validation ở tầng phù hợp.
- [ ] Sau khi đổi source/toolchain/CI, chạy lại checks cho artifact/commit mới.
- [ ] Kết luận CI chỉ khẳng định đúng **phạm vi đã kiểm**; không coi green đồng nghĩa app không có lỗi.

## 50. Tài liệu và hướng dẫn tham khảo

Khi áp dụng vào dự án thật, kiểm phiên bản công cụ/Gradle Plugin và các yêu cầu mới nhất thay vì dùng nguyên giá trị từ workflow mẫu:

1. [Android Developers — Build your app from the command line](https://developer.android.com/build/building-cmdline) — Gradle Wrapper và build/tasks Android.
2. [Android Developers — Android Lint](https://developer.android.com/studio/write/lint) — rule, baseline, severity và reports.
3. [Android Developers — Test your app](https://developer.android.com/studio/test) — tầng kiểm thử và công cụ Android.
4. [Android Developers — Test on the JVM](https://developer.android.com/training/testing/local-tests) — local unit tests và giới hạn Android APIs.
5. [Android Developers — JDK versions and Android builds](https://developer.android.com/build/jdks) — JDK/AGP compatibility.
6. [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — test Worker/constraints đúng môi trường.
7. [Kotlin — Coroutines test APIs](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/) — `runTest`/test scheduler.
8. [Gradle User Manual — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — distribution, wrapper verification.
9. [GitHub Docs — GitHub Actions](https://docs.github.com/en/actions) — workflows, events, job/step statuses.
10. [GitHub Docs — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — least privilege, untrusted PR.
11. [Gradle Actions — setup-gradle](https://github.com/gradle/actions/tree/main/setup-gradle) — tích hợp cache/Gradle.
12. [Android Developers — Test in Compose](https://developer.android.com/develop/ui/compose/testing) — Compose UI instrumentation.
13. [Google Play — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348) — kiểm tra phát hành sau CI.

Các lệnh và workflow ở bài là **hướng dẫn có điều kiện**, không phải kết quả đã chạy trong repository được giao. Chưa có thông tin về module thực, Gradle/AGP/Kotlin versions, CI hosting, credentials và branch rules nên **không khẳng định workflow sẽ chạy ngay** khi copy sang bất kỳ project nào. Theo nhiệm vụ biên soạn này **không chạy Gradle hay Content QA học thuật**.

## 51. Tổng kết

**Chạy kiểm tra Kotlin, Android Lint và unit test trong CI** có nghĩa là biến những kiểm tra developer có thể quên thực hiện thành một **hợp đồng tự động trên đúng commit và đúng build variant**. Kotlin compiler bắt lỗi cú pháp/kiểu, Android Lint bắt một lớp vấn đề Android tĩnh, còn JVM unit tests xác minh các quy tắc nghiệp vụ như ACK đúng owner/sequence, trạng thái ViewModel và retry đồng bộ offline; **ba tầng này bổ sung, không thay thế nhau**.

Pipeline đáng tin dùng **Gradle Wrapper, JDK/SDK phù hợp, task scope đã xác nhận, reports dễ truy và required status checks thực sự chặn merge**. Nó phải fail khi code/lint/test fail, phân biệt test chưa chạy với PASS, không tự cho qua warning hoặc flaky tests để tạo trạng thái xanh. Với PR không tin cậy, runner chỉ có quyền tối thiểu và không chứa secrets ký AAB/Google Play; release pipeline tách biệt.

**Kết luận cần nhớ:** CI xanh chứng minh **các phép kiểm đã định trên revision đó đạt**, không phải toàn bộ ứng dụng Android được chứng nhận an toàn hoặc đã phát hành. Dữ liệu Room, WorkManager, giao diện Compose trên thiết bị thật, hiệu năng release và Play distribution vẫn cần các tầng kiểm thử tiếp theo tương ứng với rủi ro.



