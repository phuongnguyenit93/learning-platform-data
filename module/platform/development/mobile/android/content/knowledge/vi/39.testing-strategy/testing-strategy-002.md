# Phân biệt kiểm thử cục bộ với kiểm thử instrumented trong Android

## Mục tiêu học tập

Một ứng dụng Android bằng **Kotlin và Jetpack Compose** có thể có hàm chuẩn hóa tiêu đề, ViewModel quản lý StateFlow, DAO truy cập Room, WorkManager đồng bộ ghi chú ngoại tuyến và luồng đăng nhập/điều hướng trên thiết bị. Những phần này không cần—và không nên—được kiểm thử tất cả trong cùng một môi trường. Chọn môi trường sai có thể khiến bài kiểm thử chạy quá chậm, phụ thuộc thiết bị không cần thiết, hoặc “PASS” trên máy phát triển trong khi ứng dụng thực tế vẫn lỗi.

Bài học thuộc chương **Chiến lược kiểm thử** với đề bài **“Phân biệt kiểm thử cục bộ với kiểm thử instrumented”**. Phạm vi gắn với quá trình xây dựng và phát hành ứng dụng Android **Kotlin + Jetpack Compose + ViewModel + Room + WorkManager**, bao gồm các hành vi quan trọng của đồng bộ khi mất mạng, kiểm thử trên thiết bị và chuẩn bị phát hành qua Google Play.

Sau bài học, bạn sẽ:

1. Giải thích được sự khác nhau giữa **local test chạy trên host JVM** và **instrumented test chạy trên Android device/emulator**.
2. Phân biệt **môi trường chạy** với **phạm vi kiểm thử** (unit/integration/end-to-end); không gọi mọi local test là unit hoặc mọi instrumented test là UI test.
3. Biết khi nào nên chọn **pure Kotlin + JUnit**, **Robolectric**, hoặc **AndroidJUnit4 + thiết bị**.
4. Sắp xếp bài kiểm thử vào đúng source set **src/test** và **src/androidTest**, cấu hình Gradle và test runner cơ bản.
5. Viết local tests cho **validation, use case, repository giả, coroutine và StateFlow** bằng **runTest/TestDispatcher**.
6. Viết instrumented tests cho **Room**, **Compose semantics**, và những hành vi phụ thuộc Android thực.
7. Biết dùng **fake, stub, mock và test database** để cô lập dữ liệu; tránh phụ thuộc mạng/giờ hệ thống trong test thường xuyên.
8. Thiết kế kiểm thử **WorkManager**, xử lý offline/online, retry, session đổi và backend conflict theo đúng tầng.
9. Tổ chức chạy local tests ở mỗi commit và instrumented tests trên emulator/thiết bị trong CI.
10. Đánh giá tốc độ, mức độ tin cậy, hiện tượng flaky và quyết định cần **chuyển test sang tầng khác**.
11. Hoàn thành một ma trận test độc lập và bài thực hành có đáp án cho ứng dụng ghi chú offline-first.

> **Quy ước ví dụ:** ứng dụng giả định tên **Notes** có hai tài khoản A/B, mỗi tài khoản có ghi chú **note-42** riêng; hệ thống lưu Room, đồng bộ qua API bằng WorkManager, UI Compose nhận StateFlow từ ViewModel. Mã Kotlin và Gradle là **các ví dụ minh họa từng lớp**, không phải toàn bộ dự án có thể build ngay; cần khai báo imports, thư viện tương thích, class/DAO còn thiếu và inject dependencies theo cấu trúc dự án. Các ca trong bài thực hành được coi là **độc lập** trừ khi mô tả cụ thể một chuỗi sự kiện.

## 1. Điểm khác biệt quyết định: test chạy ở đâu?

**Local test** thường nằm trong source set **app/src/test/** và chạy trên **JVM của máy phát triển hoặc CI host**. Những test này có chi phí khởi động thấp, dễ chạy liên tục. Thuần Kotlin/Java, JUnit, coroutine test và fake repository thường rất phù hợp. Một local test thuần không có Android runtime thật.

**Instrumented test** thường nằm trong **app/src/androidTest/**. Gradle xây dựng APK ứng dụng và APK kiểm thử, cài lên **emulator hoặc thiết bị Android thật**, rồi AndroidX Test runner thực thi test dưới môi trường Android. Test có thể truy cập **Context, PackageManager, SQLite/framework, Activity, Compose UI, hệ thống permission**, tùy phạm vi và quyền test.

~~~mermaid
flowchart TD
    C["Mã nguồn ứng dụng"]
    C --> L["src/test: Local JVM"]
    C --> I["src/androidTest: Instrumented Android"]
    L --> U["JUnit/Kotlin/coroutine fake tests"]
    L --> R["Robolectric: Android shadows trên host JVM"]
    I --> DB["Room trên Android SQLite"]
    I --> UI["Compose UI / Activity / Navigation"]
    I --> W["WorkManager integration / Android services"]
    U --> CI1["CI: chạy nhanh cho mỗi thay đổi"]
    R --> CI1
    DB --> CI2["CI: emulator/thiết bị được quản lý"]
    UI --> CI2
    W --> CI2
~~~

**Chọn theo môi trường cần xác nhận**, không theo tên class được test. Một class **NotesRepository** có thể được test ở cả local với fake DAO/API và instrumented với Room/Android runtime. Điều khác nhau là **bằng chứng bạn cần**.

### Ví dụ trực giác

- Hàm **normalizeTitle("  Android  ") → "Android"**: **local JUnit** là đủ.
- **ViewModel** phải hiển thị trạng thái Loading → Success khi fake repository trả dữ liệu: **local với coroutine test** là đủ.
- **@Query Room** phải lọc đúng **accountId** và thực thi trên SQLite Android: **instrumented DAO test** có giá trị cao.
- Người dùng bấm **Lưu** trên Compose, keyboard/focus và semantics thực: **instrumented Compose UI test** phù hợp.
- **Permission** bị rút ở Android Settings: chỉ mock Boolean trong local chưa đủ; cần **device/emulator** cho hành vi permission thật.

## 2. Hai trục độc lập: môi trường và phạm vi

Cần tránh nhầm lẫn hai cách phân loại:

| Trục | Các giá trị thường gặp | Trả lời câu hỏi |
|---|---|---|
| **Môi trường chạy** | Local JVM, Robolectric JVM, Android instrumented | Test chạy **ở đâu**? |
| **Phạm vi kiểm chứng** | Unit, integration, end-to-end/system | Test xác minh **bao nhiêu thành phần**? |

Ví dụ:

| Bài test | Môi trường | Phạm vi |
|---|---|---|
| Hàm chuẩn hóa tiêu đề | Local JVM | Unit |
| Use case với fake API và fake DAO | Local JVM | Unit hoặc integration nhỏ tùy ranh giới |
| Activity lifecycle giả lập bằng Robolectric | Local JVM + Robolectric | Component/integration |
| DAO Room thật trên thiết bị | Instrumented | Integration nhỏ giữa DAO, Room và SQLite |
| Compose một màn hình với fake ViewModel | Instrumented | UI component |
| Đăng nhập → tạo note → sync → mở lại | Instrumented với backend test | End-to-end |
| Kiểm permission location Android 12+ | Instrumented/manual device | System/platform behavior |

**Không đúng:** “local = unit, instrumented = end-to-end”. Trên thiết bị có thể chạy một unit test rất nhỏ chỉ gọi một hàm Kotlin. Trên JVM với Robolectric có thể test một phần tích hợp Activity. Đây là hai trục, không phải hai nhãn thay thế nhau.

### Khái niệm test dễ gây nhầm

- **Unit test:** kiểm một đơn vị hành vi, cô lập phụ thuộc khi cần; có thể chạy local hoặc instrumented.
- **Integration test:** kiểm hai hoặc nhiều thành phần thật cùng làm việc, ví dụ DAO + Room + SQLite.
- **End-to-end:** kiểm đường đi từ tương tác đến kết quả hệ thống, thường đòi môi trường gần thực tế.
- **Functional test:** kiểm hành vi nhìn thấy được theo yêu cầu.
- **Regression test:** đảm bảo lỗi cũ không tái diễn, ở bất kỳ tầng nào.
- **UI test:** kiểm điều khiển, nội dung, semantics; không tự khẳng định backend đã đúng.
- **Performance/benchmark:** kiểm thời gian/tài nguyên trong điều kiện được kiểm soát; cần setup riêng, không suy từ độ nhanh một unit test.

## 3. Bảng đối chiếu đầy đủ local và instrumented

| Tiêu chí | Local test | Instrumented test |
|---|---|---|
| Nơi chạy | JVM trên host | Android emulator hoặc thiết bị vật lý |
| Source set thường dùng | **src/test/** | **src/androidTest/** |
| Gradle dependency | **testImplementation** | **androidTestImplementation** |
| JUnit | JUnit 4/5 theo cấu hình dự án | Thường JUnit 4 với AndroidJUnitRunner/AndroidJUnit4 |
| Android framework | Không có runtime Android thật; Android APIs thường là stub | Có runtime/framework Android thật của thiết bị |
| Context/Resources | Mock/fake hoặc Robolectric | Context/Resources thật trong test package |
| SQLite/Room | Fake; có thể dùng Robolectric/JVM với cấu hình thích hợp | DB/SQLite trên Android, phù hợp kiểm DAO và migrations |
| Compose UI | Một số cấu hình Robolectric hỗ trợ; phải chuẩn bị | AndroidX Compose UI testing chính thống |
| Coroutines/Flow | **runTest/TestDispatcher** điều khiển virtual time | Có thể test, nhưng UI/Android main loop thật và synchronization khác |
| Quyền hệ điều hành | Chỉ mô hình hóa logic qua fake | Kiểm được runtime permission/Settings phù hợp |
| Hệ thống nền | Fake scheduler; một số thư viện test JVM | WorkManager Android/testing integration |
| Tốc độ | Thường nhanh hơn, chi phí thấp | Chậm hơn do build/install/start device |
| Độ trung thực | Cao với logic thuần, giới hạn với Android behavior | Cao hơn cho API/framework thực; vẫn có khác biệt emulator/OEM |
| Khả năng flaky | Thường thấp nếu code tách dependencies | Cao hơn khi dựa vào timing, animation, mạng, trạng thái thiết bị |
| Khả năng chạy CI | Dễ chạy trên mọi worker có JDK/SDK thích hợp | Cần emulator/device, image API/ABI phù hợp |
| Mục đích chính | Phản hồi nhanh, bao phủ logic và edge cases | Xác minh integration thực, tương tác và platform behavior |

**Đánh đổi quan trọng:** test chạy trên Android không tự động tốt hơn mọi local test. Một test logic 0,02 giây đặt vào androidTest có thể mất hàng chục giây trong pipeline mà không tăng bằng chứng có ý nghĩa. Ngược lại, một test dùng mock **SQLiteOpenHelper** không chứng minh SQL thực của Room hoạt động trên hệ điều hành.

## 4. Quy tắc chọn môi trường theo rủi ro

Hãy hỏi ba câu:

1. **Hành vi cần chứng minh có phụ thuộc Android runtime không?** Nếu không, bắt đầu bằng local JVM.
2. **Có một quy tắc hợp đồng Android/SQLite/Activity/Compose/permission cần xác minh thật không?** Nếu có, thêm instrumented test theo lớp cần thiết.
3. **Đã có local test phát hiện phần lớn lỗi nghiệp vụ chưa?** Nếu chưa, viết local test cho policy và input/output trước khi mở rộng UI test.

Một bảng phân loại ứng dụng ghi chú:

| Cấu phần | Nên bắt đầu | Khi nào thêm instrumented |
|---|---|---|
| Title validator / slug | Local unit | Hầu như không cần nếu không dựa Android APIs |
| Phân quyền đọc note theo account | Local use case + fake | Kiểm DAO Room thật và network/authz thực |
| ViewModel StateFlow | Local runTest | Khi xác minh Compose lifecycle, focus, navigation |
| API mapping JSON | Local serialization test | Khi có contract/protocol/device integration đặc biệt |
| DAO Room SQL | Instrumented in-memory Room | Khi cần SQLite thật, migration, reactive query |
| DataStore preference logic | Local fake repo | Khi cần đọc/ghi DataStore thật qua Context/file |
| WorkManager sync state machine | Local unit trên repository/sync use case | Khi cần constraints, retry, WorkerFactory, scheduling tích hợp |
| Compose validation UI | Instrumented Compose test | Có thể dùng Robolectric cho một số test nếu cấu hình hỗ trợ |
| Runtime notification/location permission | Local policy decision | Device/emulator để kiểm system prompt và Android version |
| Deep link/App Links routing | Local parser + fake authorization | Android manifest/Activity/NavController trên device |
| Hiệu năng scroll/khởi động | Benchmark riêng trên device | Không suy từ test JVM |
| Quy trình Google Play | Unit test chính sách/version | Smoke tests, release-build validation và quy trình riêng |

**Chọn instrumented khi lợi ích về độ trung thực xứng đáng chi phí**, không dùng một loại test cho toàn bộ project.

## 5. Cấu trúc dự án và vòng lặp chạy test

Một project Android Gradle thông thường:

~~~text
app/
  src/
    main/
      java/com/example/notes/
        domain/
        data/
        ui/
        worker/
      res/
      AndroidManifest.xml
    test/
      java/com/example/notes/
        domain/NormalizeNoteTitleTest.kt
        data/FakeNotesRepositoryTest.kt
        ui/NoteEditorViewModelTest.kt
    androidTest/
      java/com/example/notes/
        data/NoteDaoInstrumentedTest.kt
        ui/NoteEditorScreenTest.kt
        worker/SyncWorkerIntegrationTest.kt
~~~

Không cần **chép file production vào mỗi test folder**. Mã production ở **main**, test chỉ tham chiếu qua Gradle source set và phụ thuộc kiểm thử tương ứng.

### Quy tắc đặt test

- Đặt **local test** vào **src/test/kotlin** hoặc **src/test/java** theo cấu trúc project; cả Kotlin dưới đường dẫn java thường được Gradle nhận tùy plugin.
- Đặt **instrumented test** vào **src/androidTest/kotlin** hoặc **src/androidTest/java**.
- Test file có tên phản ánh **behavior được kiểm**, không chỉ tên API.
- Tách fixture/fake dùng chung theo test source set thích hợp; không vô tình đóng gói fake vào app phát hành.
- Với build variants/flavors, có thể có **src/testDebug**, **src/androidTestDebug** hoặc source sets tương ứng; đường dẫn cụ thể phụ thuộc cấu hình Gradle/AGP.
- Trong project đa module, mỗi Android library/app module có thể có bộ test riêng; **không bắt buộc mọi test nằm trong module app**.

### Thứ tự phản hồi đề xuất

~~~text
Mỗi lần chỉnh Kotlin domain / ViewModel
    → Local test trên JVM
    → Static analysis / compile

Mỗi PR trước khi merge
    → Local tests toàn module
    → Instrumented smoke + Room/Compose trọng yếu

Trước release
    → Device matrix/API/OS kiểm thêm
    → UI user flows, migration, offline/permissions
    → Benchmark/performance và QA phát hành riêng
~~~

Đây là **chiến lược tham khảo**; nhóm có CI nhanh và thiết bị sẵn có có thể chạy nhiều instrumented tests hơn tại PR, nhưng không nên bắt cả nhóm chờ một emulator chỉ để test hàm thuần.

## 6. Gradle Kotlin DSL: cấu hình hai nhóm phụ thuộc

Một cấu hình **minh họa** trong **app/build.gradle.kts**:

~~~kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }

    testOptions {
        unitTests {
            isIncludeAndroidResources = true // Nếu dùng Robolectric/resource tests
        }
    }
}

dependencies {
    // Local JVM tests
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.robolectric) // Chỉ cần khi dùng Robolectric

    // Android instrumented tests
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.work.testing)
    androidTestImplementation(libs.kotlinx.coroutines.test)

    // Hỗ trợ createComposeRule() ở một số cấu hình
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
~~~

**Chú ý quan trọng:** Các tên **libs.xxx** là alias giả định của **Gradle version catalog**; dự án phải định nghĩa chúng trong catalog hoặc dùng tọa độ dependency với phiên bản tương thích. **Không sao chép nguyên đoạn rồi nghĩ alias đã tồn tại**. Project chỉ nên khai báo thư viện thực sự dùng; ví dụ không cần Robolectric nếu toàn bộ local tests thuần Kotlin.

Chọn versions phù hợp từ **AndroidX/Compose/Kotlin releases** hiện hành và **BOM** nếu project dùng Compose BOM. Version của **work-testing** nên khớp phiên bản work-runtime của cùng project; không pha bừa dependency test/runtime từ các major versions khác nhau.

### Tại sao dùng dependency scope khác nhau?

**testImplementation** đưa dependency vào classpath local test, **androidTestImplementation** vào classpath test APK chạy trên Android. Nếu JUnit dùng cho cả hai, có thể cần khai báo phù hợp cho cả hai; việc khai một test dependency ở nhầm scope có thể gây **unresolved reference**, dù class production compile bình thường.

**Không đưa fake server, test database, runner và UI test helpers vào implementation của app production** trừ khi thư viện đó thực sự phục vụ tính năng phát hành.

## 7. Một local test thuần Kotlin đầu tiên

Ví dụ nghiệp vụ: chuẩn hóa tiêu đề ghi chú, không cho tiêu đề trống hoặc dài quá **60 ký tự**. Đây là policy của ứng dụng minh họa, không phải giới hạn hệ điều hành Android.

~~~kotlin
sealed interface TitleValidation {
    data class Valid(val title: String) : TitleValidation
    data object Blank : TitleValidation
    data object TooLong : TitleValidation
}

fun validateTitle(raw: String): TitleValidation {
    val normalized = raw.trim()
    return when {
        normalized.isEmpty() -> TitleValidation.Blank
        normalized.length > 60 -> TitleValidation.TooLong
        else -> TitleValidation.Valid(normalized)
    }
}
~~~

Test ở **src/test/.../TitleValidationTest.kt**:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class TitleValidationTest {
    @Test
    fun trimsSurroundingWhitespace() {
        assertEquals(
            TitleValidation.Valid("Kotlin"),
            validateTitle("  Kotlin  ")
        )
    }

    @Test
    fun rejectsOnlyWhitespace() {
        assertEquals(
            TitleValidation.Blank,
            validateTitle(" \t \n ")
        )
    }

    @Test
    fun allowsExactlySixtyCodeUnits() {
        val raw = "a".repeat(60)
        assertEquals(
            TitleValidation.Valid(raw),
            validateTitle(raw)
        )
    }

    @Test
    fun rejectsSixtyOneCodeUnits() {
        val raw = "a".repeat(61)
        assertEquals(
            TitleValidation.TooLong,
            validateTitle(raw)
        )
    }
}
~~~

JUnit chạy trên host JVM, không cần **Context, Activity, AndroidJUnit4 hay emulator**. Đây là một unit test thuần, thường chạy nhanh và rất dễ cô lập.

**Lưu ý Unicode:** **String.length** trong Kotlin/JVM đếm UTF-16 code units, không trực tiếp đếm số grapheme người dùng nhìn thấy. Ví dụ dùng ASCII nên kết quả không nhập nhằng. Nếu yêu cầu sản phẩm là “tối đa 60 ký tự mà người dùng nhìn thấy”, cần định nghĩa rõ phép đếm grapheme, normalization và test tiếng Việt/emoji tương ứng. Không lén coi String.length là giải pháp hoàn chỉnh cho mọi ngôn ngữ.

### Tại sao không cần instrumented cho hàm này?

Vì mọi đầu vào/đầu ra đều được định nghĩa bằng Kotlin thuần, không phụ thuộc API Android. Chạy cùng test trên thiết bị không tăng kiểm chứng về validation; nó chỉ thêm chi phí chuẩn bị emulator và cài test APK.

## 8. Local tests với fake repository: kiểm nghiệp vụ, không giả vờ kiểm Room

Ứng dụng Notes cần kiểm: chỉ tài khoản có quyền mới sửa note, tiêu đề phải hợp lệ, lưu tạo revision mới. Policy này có thể kiểm ở **JVM** bằng fake repository, không cần database Android.

~~~kotlin
data class NoteDraft(
    val noteId: String,
    val accountId: String,
    val title: String,
    val body: String,
    val revision: Long
)

interface NoteStore {
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteDraft?

    suspend fun save(note: NoteDraft)
}

interface NoteWritePermission {
    suspend fun canWrite(
        accountId: String,
        noteId: String
    ): Boolean
}

sealed interface SaveNoteResult {
    data class Saved(val note: NoteDraft) :
        SaveNoteResult
    data object InvalidTitle : SaveNoteResult
    data object NotAuthorized : SaveNoteResult
    data object NoteMissing : SaveNoteResult
}
~~~

Một use case thuần, gọi validateTitle của mục 7:

~~~kotlin
class SaveNoteUseCase(
    private val store: NoteStore,
    private val permission: NoteWritePermission
) {
    suspend fun save(
        accountId: String,
        noteId: String,
        inputTitle: String,
        inputBody: String
    ): SaveNoteResult {
        val validated = validateTitle(inputTitle)
        if (validated !is TitleValidation.Valid) {
            return SaveNoteResult.InvalidTitle
        }

        if (!permission.canWrite(accountId, noteId)) {
            return SaveNoteResult.NotAuthorized
        }

        val original = store.find(accountId, noteId)
            ?: return SaveNoteResult.NoteMissing

        val updated = original.copy(
            title = validated.title,
            body = inputBody,
            revision = original.revision + 1
        )
        store.save(updated)
        return SaveNoteResult.Saved(updated)
    }
}
~~~

**Đây là policy client rút gọn**: backend vẫn phải kiểm WRITE/revision/If-Match; production còn workspace, Room/outbox transaction và error mapping. Test local không chứng minh Room SQL hoặc authorization server chính xác.

Fake in-memory:

~~~kotlin
class FakeNoteStore(
    initial: List<NoteDraft>
) : NoteStore {
    private val notes = initial.associateBy {
        it.accountId to it.noteId
    }.toMutableMap()

    var saveCount = 0
        private set

    override suspend fun find(
        accountId: String,
        noteId: String
    ): NoteDraft? =
        notes[accountId to noteId]

    override suspend fun save(note: NoteDraft) {
        notes[note.accountId to note.noteId] = note
        saveCount++
    }
}

class FakeWritePermission(
    private val allowed: Boolean
) : NoteWritePermission {
    override suspend fun canWrite(
        accountId: String,
        noteId: String
    ): Boolean = allowed
}
~~~

Test:

~~~kotlin
class SaveNoteUseCaseTest {

    private val noteA = NoteDraft(
        noteId = "note-42",
        accountId = "A",
        title = "Cũ",
        body = "A",
        revision = 7
    )

    @Test
    fun deniesWriteWithoutPermission() = runTest {
        val store = FakeNoteStore(listOf(noteA))
        val useCase = SaveNoteUseCase(
            store,
            FakeWritePermission(false)
        )
        val result = useCase.save(
            "A", "note-42", "  Mới  ", "Nội dung"
        )

        assertEquals(
            SaveNoteResult.NotAuthorized,
            result
        )
        assertEquals(0, store.saveCount)
    }

    @Test
    fun allowedSaveNormalizesTitleAndRevision() = runTest {
        val store = FakeNoteStore(listOf(noteA))
        val useCase = SaveNoteUseCase(
            store,
            FakeWritePermission(true)
        )
        val result = useCase.save(
            "A", "note-42", "  Android  ", "Mới"
        )

        val saved = result as SaveNoteResult.Saved
        assertEquals("Android", saved.note.title)
        assertEquals(8L, saved.note.revision)
        assertEquals(1, store.saveCount)
    }

    @Test
    fun otherAccountCannotFindNote() = runTest {
        val store = FakeNoteStore(listOf(noteA))
        val useCase = SaveNoteUseCase(
            store,
            FakeWritePermission(true)
        )

        assertEquals(
            SaveNoteResult.NoteMissing,
            useCase.save("B", "note-42", "Tên B", "X")
        )
        assertEquals(0, store.saveCount)
    }
}
~~~

**Test thứ ba** xác nhận fake giới hạn account khi noteId trùng. Để chứng minh DAO Room thật làm như vậy, cần instrumented DAO test riêng.

**Fake vs mock:** FakeNoteStore có hành vi/Map trong RAM, thuận tiện cho nhiều kịch bản. Mock thường chuyên kiểm tương tác như API upload đã gọi bao nhiêu lần. Tránh mock DAO/SQLite mà tuyên bố đã kiểm Room integration.

## 9. Coroutines local: runTest và thời gian ảo

Ứng dụng ghi chú dùng coroutines cho debounce tìm kiếm, repository, StateFlow và retry. Unit test nên điều khiển **thời gian ảo**, không dùng Thread.sleep hoặc delay thật để “chờ”.

| Thành phần | Dùng để |
|---|---|
| **runTest** | TestScope/scheduler kiểm công việc coroutine |
| **TestCoroutineScheduler** | Hàng đợi và đồng hồ ảo |
| **StandardTestDispatcher** | Launch xếp hàng; không tự chạy ngay |
| **UnconfinedTestDispatcher** | Bắt đầu eagerly, khác scheduling production |
| **runCurrent** | Chạy tác vụ đã xếp ở thời điểm hiện tại |
| **advanceTimeBy** | Tiến thời gian ảo |
| **advanceUntilIdle** | Chạy tác vụ cho đến khi scheduler rỗng |
| **Dispatchers.setMain/resetMain** | Thay Main trong local JVM test khi cần |

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class SearchDebounceTest {
    @Test
    fun delayUsesVirtualTime() = runTest {
        var calls = 0
        val job = launch {
            delay(2_000)
            calls++
        }

        runCurrent()
        assertEquals(0, calls)

        advanceTimeBy(1_999)
        runCurrent()
        assertEquals(0, calls)

        advanceTimeBy(1)
        runCurrent()
        assertEquals(1, calls)
        job.join()
    }
}
~~~

**advanceTimeBy** không nhất thiết chạy một tác vụ nằm đúng mốc cuối; gọi **runCurrent** trước assert sẽ xử lý tác vụ đến hạn. Test không chờ 2 giây thật. Virtual time không chứng minh WorkManager/AlarmManager chạy đúng lịch khi thiết bị Doze.

### StandardTestDispatcher không tự chạy launch

~~~kotlin
@Test
fun launchCanBeQueued() = runTest {
    var ready = false
    launch { ready = true }

    // Không giả định ready == true ngay lúc này.
    runCurrent()
    assertTrue(ready)
}
~~~

**Các TestDispatcher liên quan phải cùng TestCoroutineScheduler**. Nếu code hard-code Dispatchers.IO, phần việc có thể chạy ở thread thật và thoát khỏi test clock. Nên inject CoroutineDispatcher/CoroutineContext để thay bằng TestDispatcher. API mới sử dụng **runTest**, không dùng runBlockingTest đã lỗi thời.

## 10. MainDispatcherRule: test ViewModel trên local JVM

**viewModelScope** thường dùng **Dispatchers.Main** nhưng JVM test không có Android main looper thật. Một JUnit 4 rule giúp thay Main bằng TestDispatcher trong thời gian test:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher =
        StandardTestDispatcher()
) : TestWatcher() {

    override fun starting(
        description: Description
    ) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(
        description: Description
    ) {
        Dispatchers.resetMain()
    }
}
~~~

**Imports:** TestWatcher, Description, Dispatchers, StandardTestDispatcher, TestDispatcher, setMain/resetMain và ExperimentalCoroutinesApi. Rule đảm bảo resetMain kể cả khi test thất bại. Đối với instrumented UI tests có Android main looper thật, thường **không cần thay Main** như trong local test.

Mẫu ViewModel:

~~~kotlin
sealed interface EditorUiState {
    data object Idle : EditorUiState
    data object Saving : EditorUiState

    data class Saved(
        val title: String
    ) : EditorUiState

    data class Error(
        val reason: String
    ) : EditorUiState
}

class EditorViewModel(
    private val saveNote: suspend (String) -> Boolean
) : ViewModel() {
    private val _state =
        MutableStateFlow<EditorUiState>(
            EditorUiState.Idle
        )

    val state: StateFlow<EditorUiState> =
        _state.asStateFlow()

    fun save(title: String) {
        viewModelScope.launch {
            _state.value = EditorUiState.Saving
            val accepted = saveNote(title)
            _state.value =
                if (accepted) {
                    EditorUiState.Saved(title)
                } else {
                    EditorUiState.Error("SAVE_REJECTED")
                }
        }
    }
}
~~~

Local tests:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class EditorViewModelTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun saveAcceptedShowsSaved() = runTest {
        val vm = EditorViewModel(
            saveNote = { it == "Android" }
        )
        vm.save("Android")
        advanceUntilIdle()

        assertEquals(
            EditorUiState.Saved("Android"),
            vm.state.value
        )
    }

    @Test
    fun saveRejectedShowsError() = runTest {
        val vm = EditorViewModel(
            saveNote = { false }
        )
        vm.save("Khác")
        advanceUntilIdle()

        assertEquals(
            EditorUiState.Error("SAVE_REJECTED"),
            vm.state.value
        )
    }
}
~~~

**Scheduler:** MainDispatcherRule thay Main trước runTest, giúp scheduler được chia sẻ bởi các TestDispatcher khởi tạo sau. Nếu class đang test giữ một dispatcher được tạo trước đó với scheduler khác, advanceUntilIdle có thể không chạy công việc của nó. Inject dispatcher và kiểm scheduler, đừng dùng Thread.sleep chữa test không ổn định.

**Đây là ViewModel rút gọn** để minh họa local coroutine tests; code production cần dùng SaveNoteUseCase và xử lý lỗi/cancellation phù hợp.

## 11. StateFlow và SharedFlow: tránh chờ một stream không kết thúc

**StateFlow** là hot flow có giá trị hiện tại và thông thường **không hoàn thành**. Không gọi toList() vô hạn rồi chờ unit test kết thúc. Có thể:

- Assert **state.value** nếu quan tâm state cuối.
- Dùng **first { condition }** hoặc **take(n)** nếu dự kiến số emission hữu hạn.
- Collect trong **backgroundScope** và cancel theo lifecycle test.
- Dùng **Turbine** khi đã có dependency và muốn kiểm sự kiện bất đồng bộ rõ ràng.
- Inject fake repository và test dispatcher, tránh phụ thuộc timing mạng thật.

Ví dụ kiểm các state có delay ảo để tránh conflation:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class EditorFlowTest {
    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun savingThenSavedAreObserved() = runTest {
        val vm = EditorViewModel(
            saveNote = {
                delay(100)
                true
            }
        )
        val observed = mutableListOf<EditorUiState>()
        val collector = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            vm.state.take(3).toList(observed)
        }

        vm.save("Kotlin")
        advanceUntilIdle()

        assertEquals(
            listOf(
                EditorUiState.Idle,
                EditorUiState.Saving,
                EditorUiState.Saved("Kotlin")
            ),
            observed
        )
        collector.cancel()
    }
}
~~~

**StateFlow có conflation:** producer cập nhật nhiều trạng thái quá nhanh thì một consumer có thể không thấy đủ trạng thái trung gian. Khi test quan tâm chuỗi trạng thái, dùng scheduler/collector có kiểm soát hoặc fake suspension phù hợp; đừng tự khẳng định StateFlow luôn giữ tất cả events.

Local ViewModel PASS chưa chứng minh Compose render đúng, lifecycle collecting, IME/focus, accessibility, Navigation, Room Flow thực sự phát sau transaction hoặc SavedStateHandle khôi phục khi process death. Những nhu cầu này có thể được kiểm bằng instrumented tests.

## 12. Robolectric là local JVM test, không phải device test

**Robolectric** mô phỏng nhiều Android APIs bằng **shadows** trên host JVM. Nó hữu ích khi code phụ thuộc Context/Resources/Bundle/Intent/Activity lifecycle mà tách sang Kotlin thuần không thuận lợi. Vì vẫn chạy trên host, **Robolectric không trở thành instrumented chỉ vì import Android classes**.

~~~kotlin
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33])
class NoteLinkRobolectricTest {
    @Test
    fun extractsNoteIdFromUri() {
        val uri = Uri.parse(
            "https://notes.example.com/notes/note-42"
        )
        val id = uri.pathSegments
            .takeIf {
                it.size == 2 && it[0] == "notes"
            }
            ?.get(1)

        assertEquals("note-42", id)
    }
}
~~~

**Imports:** RobolectricTestRunner, Config, JUnit RunWith/Test, Android Uri, assertions. @Config(sdk = [33]) chọn môi trường SDK mô phỏng mà phiên bản Robolectric/toolchain cần hỗ trợ.

| Robolectric có giá trị | Không đủ chứng minh |
|---|---|
| Parser Android Uri, Bundle, Resources | Các OEM xử lý mọi trường hợp giống hệt |
| Activity lifecycle đơn giản | Process death thật đã được kiểm |
| Một số Compose/Espresso tests trong setup hỗ trợ | GPU/keyboard/insets trên mọi thiết bị đúng |
| Cấu phần có shadows | Runtime permission dialog hệ thống đúng |
| Room/SQLite trong cấu hình JVM tương thích | SQLite/device migration thực đã đúng |

**Robolectric có thể chạy Compose UI tests** trong những cấu hình hỗ trợ; không nói rằng mọi Compose test bắt buộc instrumented. Nhưng nếu kiểm hành vi nền tảng/thiết bị thực, hãy bổ sung instrumented.

## 13. Activity, Navigation và user-flow tests

Ví dụ **createComposeRule** ở phần Compose UI của bài kiểm một Composable độc lập. Nhưng một số lỗi chỉ xuất hiện khi Android khởi chạy Activity, nhận Intent hoặc quản lý back stack:

- ACTION_VIEW từ browser mở note-42 qua Manifest.
- User nhấn Back, mở lại editor, draft có giữ đúng?
- Activity recreate sau xoay màn hình hoặc thay đổi configuration.
- User-A logout/login user-B, route cũ có lộ note A?
- Keyboard/IME, focus restoration và system window insets.
- Compose ở chung View/Fragment legacy.

Khi cần Activity, dùng **createAndroidComposeRule** với Activity thật hoặc **ActivityScenario**; khi cần View UI, dùng **Espresso**; khi cần tương tác system permission dialog hoặc app khác, dùng **UI Automator**.

| Công cụ | Môi trường thường gặp | Phù hợp |
|---|---|---|
| **Compose UI test APIs** | Android device, đôi khi Robolectric | Semantics, text, clicks, forms |
| **Espresso** | Instrumented; một số Robolectric setup | View-based UI |
| **ActivityScenario** | Android hoặc Robolectric | Lifecycle và recreation |
| **UI Automator** | Device/emulator | System settings/permission dialog |
| **Macrobenchmark** | Dedicated Android benchmark | Startup, scroll, jank |
| **Robolectric** | Host JVM | Shadows/lifecycle tests, chi phí thấp |

**Không cần mọi UI test chạy toàn bộ app**. Giữ nhiều screen UI tests với fake state; chỉ chọn một số user flows quan trọng để chạy full integration.

~~~mermaid
flowchart TD
    A["Mở app"] --> B["Đăng nhập A"]
    B --> C["Tạo ghi chú bằng Compose"]
    C --> D["Room lưu offline"]
    D --> E["WorkManager chờ mạng"]
    E --> F["Server ACK"]
    F --> G["UI báo đã đồng bộ"]
    G --> H["Khởi động lại và mở ghi chú"]
~~~

E2E flow kiểm đường nối nhiều lớp, nhưng khi fail khó biết lỗi nằm ở Navigation, Room, Worker, API hay timing. Local unit tests là lớp chẩn đoán nhanh cần có ngay cả khi đã có smoke E2E.

## 14. Quyền thiết bị và Android API levels không thể chỉ mock

Các hành vi dưới đây phụ thuộc OS/runtime:

| Tính năng | Local có thể kiểm | Instrumented/device cần kiểm thêm |
|---|---|---|
| Vị trí Approximate/Precise | App decision khi COARSE/FINE khác nhau | Android 12+ grant dialog, process restart |
| Notification | Mapping channel/permission-state UI | Android 13+ prompt, channel Settings |
| Photo Picker | Parser result URI, hủy/chọn giả | System picker, ContentResolver grants |
| FileProvider | Path allowlist logic | URI grants giữa apps |
| Deep Link/App Links | URL parser, authz policy | Manifest resolving, Activity lifecycle |
| Camera/Micro/Bluetooth | Branch khi permission granted/denied | Platform APIs và runtime revoke |
| Widget | Render model | AppWidgetHost/RemoteViews hoặc Glance |
| Background sync | Retry state machine | Constraints/scheduling/foreground rules |

**Test Compose nút “Gắn ảnh” bấm được chưa chứng minh Android Photo Picker cấp đúng quyền URI**. Test local dùng một boolean granted=false cũng chưa chứng minh permission dialog, auto-reset hay process death. Hãy thêm device tests tại ranh giới Android, trên API level phù hợp **minSdk/targetSdk và các thay đổi hành vi hệ điều hành**.

### Test môi trường Android phải độc lập

Một permission được cấp ở test trước có thể ảnh hưởng test sau trên cùng emulator/package. Chuẩn bị state được cấp/deny theo từng test, reset vào điều kiện định trước, không dựa vào thứ tự JUnit; dùng test package, emulator snapshot hoặc manual protocol phù hợp.

**Không kiểm thử Android OS thay cho code của mình**: test local về cách app xử lý callback, cộng với số ít instrumented tests chứng minh luồng end-to-end qua API Android quan trọng. Không cần viết hàng trăm test để chứng minh chính framework Android triển khai đúng tài liệu.

## 15. WorkManager: sync policy local khác scheduling integration

Một ứng dụng offline-first dùng WorkManager để gửi outbox khi có mạng. Cần chia câu hỏi theo tầng:

**Local/JVM nên kiểm:**

- API trả 200 thì operation được ACK đúng account chưa?
- IOException được retry, HTTP 401/403/409 xử lý hợp đồng khác ra sao?
- User xóa note hoặc location trước khi work chạy, op cũ có được coalesce đúng không?
- A logout/B login lúc HTTP response A còn chờ, có commit sai không?
- Idempotency key có giữ nguyên qua retry?

Dùng **fake API, fake DAO, TestDispatcher và clock**. Không cần tắt Wi-Fi emulator để kiểm nhánh IOException → Retry.

**Instrumented/WorkManager testing nên kiểm:**

- WorkerFactory tạo đúng CoroutineWorker với dependency injection?
- InputData/WorkerParameters truyền qua WorkManager đúng?
- TestDriver điều khiển initial delay và network constraints ra sao?
- Work enqueue unique không tạo jobs trùng?
- Long-running Worker dùng ForegroundInfo và notification theo platform policy nếu cần?

Worker đơn giản:

~~~kotlin
class EchoSyncWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val retry =
            inputData.getBoolean("retry", false)

        return if (retry) {
            Result.retry()
        } else {
            Result.success(
                workDataOf("ack" to true)
            )
        }
    }
}
~~~

Test implementation bằng **TestListenableWorkerBuilder** dưới androidTest:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class EchoSyncWorkerTest {

    @Test
    fun successProducesAck() = runBlocking {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        val worker =
            TestListenableWorkerBuilder<EchoSyncWorker>(
                context
            )
                .setInputData(
                    workDataOf("retry" to false)
                )
                .build()

        assertEquals(
            ListenableWorker.Result.success(
                workDataOf("ack" to true)
            ),
            worker.doWork()
        )
    }
}
~~~

**Imports:** WorkManager runtime/work-testing, AndroidJUnit4, ApplicationProvider, JUnit, runBlocking. **TestListenableWorkerBuilder** phù hợp với CoroutineWorker implementation tests và được AndroidX WorkManager hướng dẫn. Đoạn này chưa test network/backend hay JobScheduler thật.

### Test scheduling/constraints

WorkManager cung cấp **WorkManagerTestInitHelper**, **TestDriver** và test-mode WorkManager để test enqueue/constraint/initial delay mà không đợi thời gian thật. Cần cấu hình đúng test initialization và WorkerFactory; nếu Application đã tự khởi tạo WorkManager rồi test khởi tạo lại, có thể gây double initialization.

Test mode không tự chứng minh Doze hoặc chính sách pin/OEM sẽ chạy y như production. Những trường hợp đó cần device/system testing riêng.

**Quan trọng:** Một Worker test chạy trên emulator là **instrumented** dù repository bên trong là fake. Một SyncPolicy test trên host JVM là **local** dù tên class của nó có chữ Worker. Phân loại theo **nơi chạy**, không theo tên thành phần.

## 16. Kiểm thử HTTP/API và offline mà không phụ thuộc mạng công cộng

Dùng fake hoặc MockWebServer để không biến unit tests thành các request cloud thật:

| Câu hỏi | Môi trường phù hợp |
|---|---|
| Map response 403 thành PermissionDenied | Local fake API |
| IOException rồi retry cùng operation ID | Local fake API + coroutine scheduler |
| JSON serialize đúng trường body/revision | Local serialization/contract test |
| Gửi Authorization/If-Match và parse 409 | Local MockWebServer hoặc instrumented HTTP |
| Android Network Security Config/TLS | Instrumented trên Android |
| Server thực chặn user B đọc note của A | Backend integration/authz test |
| Offline sync có Room + WorkManager + UI | Instrumented hoặc E2E có fake backend |

Một kịch bản local:

~~~text
Given:
  Outbox fake có op-1 của tài khoản A.
  API fake: lần 1 ném IOException.
  API fake: lần 2 trả 200 ACK.

When:
  SyncUseCase chạy với fake clock/TestDispatcher.

Then:
  Lần 1 không ACK.
  Lần 2 dùng cùng operationId.
  Chỉ sau ACK mới cập nhật confirmed.
  Không ghi nhầm account B.
~~~

**MockWebServer** giúp kiểm HTTP request/response và lỗi transport trên host, nhưng không thay backend production authorization. Một test giả trả 403 chỉ chứng minh **client xử lý 403**, chưa chứng minh server thực sẽ từ chối user B. BOLA/IDOR, quyền workspace và conditional PATCH phải được kiểm tại backend riêng.

### Vì sao không gọi server thật trong mọi test?

Mạng công cộng có DNS, VPN, quota, rate limit, uptime và nội dung biến đổi. Một test fail do mạng có thể không phải bug app, làm CI flaky. Dành một bộ **staging contract/E2E nhỏ** có dữ liệu và credentials test riêng, không chạy với tài khoản production hoặc viết vào database thật của người dùng.

## 17. DataStore, tệp và tài nguyên Android ở tầng nào?

Một ứng dụng ghi chú có thể lưu preference bằng DataStore và backup/export tệp. Chọn test theo mục đích:

| Mục tiêu | Loại test |
|---|---|
| Quy tắc “sync Wi-Fi only” chuyển thành Boolean | Local pure Kotlin |
| ViewModel phản ánh fake preference Flow | Local coroutine/StateFlow |
| DataStore thật đọc/ghi dữ liệu và xử lý lỗi file | Instrumented hoặc Robolectric/JVM nếu setup hỗ trợ |
| Export JSON thuần Kotlin từ model | Local serialization |
| Tạo tệp qua Storage Access Framework, URI grant | Instrumented device |
| Android FileProvider path và grant | Instrumented device |
| Backup/restore policy trên Android version | Device/system integration |
| Dữ liệu chọn từ Photo Picker | Instrumented end-to-end khi cần |

Một test local tạo **FakePreferenceStore** có thể chứng minh UI thay đổi khi user bật “Wi-Fi only”; nó chưa kiểm việc DataStore ghi file thật hoặc snapshot được giữ sau process recreation.

### Không dùng file path global trong tests

Nếu test cần file thật, tạo thư mục/temp file theo từng test trong test sandbox, dọn ở teardown. Với instrumented test, dùng test context/filesDir theo vòng đời và xóa dữ liệu test trước/sau. Không dùng đường dẫn người dùng, tài khoản thật hoặc nguồn dữ liệu đang được app production sử dụng.

### Tránh quyền rộng chỉ để test

Một test cần export một file nên dùng SAF/test URI grant phù hợp, không mặc định cấp quyền đọc toàn bộ storage hoặc dùng đường dẫn ứng dụng khác. Environment kiểm thử không nên làm thay đổi security model mà người dùng production gặp.





### “Method ... not mocked”

Local tests thuần Android Gradle Plugin có **mockable android.jar**: chữ ký API tồn tại, implementation hệ thống thường không. Gọi Context/Resources trực tiếp có thể phát sinh “Method ... not mocked”.

Giải pháp: (1) tách Kotlin logic, (2) fake/mock dependency nhỏ, (3) Robolectric khi cần shadow, hoặc (4) instrumented để dùng Android thật.

**Tránh bật unitTests.returnDefaultValues=true để ép xanh**, vì API trả null/0 giả có thể che lỗi runtime và cho cảm giác an toàn sai.

## 18. Test doubles giúp test nhanh nhưng không thay phần cần kiểm thật

| Loại | Dùng để | Ví dụ |
|---|---|---|
| **Stub** | Trả giá trị cố định | Note API luôn trả note-42 |
| **Fake** | Logic đơn giản có state | FakeNoteStore dùng Map |
| **Mock** | Kiểm expectation lời gọi | Verify enqueue chỉ một lần |
| **Spy** | Ghi lại các lần gọi | Recorder lưu upload attempts |

Fake tốt cần đủ ý nghĩa để kiểm use case, dễ tạo state account A/B riêng, có thể mô phỏng IOException/403/conflict, nhưng **không cần tái tạo mọi chi tiết SQLite/Retrofit**. Mỗi test nên có fixture độc lập, tránh mutable singleton giữa các tests.

**Không fake tầng đang muốn xác minh.** Nếu cần kiểm SQL @Query Room lọc account, Map fake không đủ; cần Room implementation trong một test môi trường thích hợp. Nếu chỉ kiểm retry policy của sync use case, fake API trả IOException và virtual clock là đủ.

Contract tests có thể kiểm một tính chất chung (ví dụ tìm note không trả dữ liệu khác account) ở cả fake và real adapter. Tuy nhiên một contract PASS trên fake chưa chứng minh implementation production đúng.

## 19. Instrumented Room DAO test: kiểm SQL thật, không dùng fake Map

Nếu Notes có hai tài khoản cùng sở hữu note-42 nhưng nội dung khác nhau, một yêu cầu bảo mật quan trọng là **DAO chỉ đọc đúng account**. Local fake có thể đã thực hiện điều này, nhưng để chứng minh **SQL, bind parameters, Room mapping và SQLite** hoạt động đúng, hãy chạy instrumented DAO test trên Android.

Một schema thử nghiệm:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class TestNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val deleted: Boolean
)

@Dao
interface TestNoteDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(note: TestNoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND deleted = 0
        LIMIT 1
        """
    )
    suspend fun findVisible(
        accountId: String,
        noteId: String
    ): TestNoteEntity?
}

@Database(
    entities = [TestNoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class TestNotesDb : RoomDatabase() {
    abstract fun noteDao(): TestNoteDao
}
~~~

**Đây là schema để trình bày nguyên lý.** Trong project thật, phải kiểm **DAO production**, không tạo một DAO test có truy vấn đúng rồi suy ra production query cũng đúng. Khi data model có workspaceId, cho workspaceId vào khóa, WHERE và test.

Instrumented test dưới **src/androidTest**:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class TestNoteDaoInstrumentedTest {
    private lateinit var db: TestNotesDb
    private lateinit var dao: TestNoteDao

    @Before
    fun createDb() {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            TestNotesDb::class.java
        ).build()
        dao = db.noteDao()
    }

    @After
    fun closeDb() {
        db.close()
    }

    @Test
    fun queryReturnsOnlyRequestedAccount() = runTest {
        dao.insert(
            TestNoteEntity(
                "A", "note-42", "Ghi chú A", false
            )
        )
        dao.insert(
            TestNoteEntity(
                "B", "note-42", "Ghi chú B", false
            )
        )

        val result = dao.findVisible("A", "note-42")

        assertEquals("Ghi chú A", result?.title)
        assertEquals("A", result?.accountId)
    }

    @Test
    fun deletedNoteIsNotVisible() = runTest {
        dao.insert(
            TestNoteEntity(
                "A", "note-42", "Đã xóa", true
            )
        )
        assertNull(
            dao.findVisible("A", "note-42")
        )
    }
}
~~~

**Imports:** AndroidJUnit4, JUnit @Before/@After/@Test/RunWith, Room, ApplicationProvider, Context, runTest và assertions. **inMemoryDatabaseBuilder** không giữ dữ liệu sang test tiếp theo; @After đóng DB để tránh rò tài nguyên. Room version mới có thêm lựa chọn SQLiteDriver; chọn builder/driver phù hợp phiên bản đang dùng.

Test nhỏ này **không cần Activity**. Một instrumented DAO test thường rẻ hơn UI test vì không render màn hình.

### Migration khác in-memory test

In-memory DB tạo schema hiện tại, nên không chứng minh dữ liệu cũ vẫn còn khi người dùng nâng cấp app. Với Room migration:

1. Bật exportSchema và lưu JSON schema versions trong project.
2. Dùng MigrationTestHelper tạo database version cũ, chèn notes/outbox mẫu.
3. Chạy migration lên schema mới.
4. Kiểm dữ liệu, constraints, indices và query tiếp tục hoạt động.
5. Với thay đổi SQLite/API quan trọng, kiểm trên device API cần hỗ trợ.

Đừng đưa migration logic vào một fake Map rồi khẳng định migration PASS. Một số cấu hình **Robolectric + Room** cho phép test trên JVM, nhưng **thiết bị Android** vẫn hữu ích khi kiểm framework SQLite hoặc behavior phụ thuộc OS thật.

## 20. Instrumented Compose UI test: kiểm semantics và nút bấm

Một local ViewModel test có thể chứng minh state đổi, nhưng không chứng minh Composable thực sự render đúng, nút được bật/tắt đúng, focus hay semantics hợp lệ.

Ví dụ Composable tách khỏi database:

~~~kotlin
@Composable
fun NoteEditorForm(
    title: String,
    saving: Boolean,
    onSave: () -> Unit
) {
    Column {
        Text(
            text = title,
            modifier = Modifier.testTag("note_title")
        )

        Button(
            onClick = onSave,
            enabled = !saving,
            modifier = Modifier.testTag("save_note")
        ) {
            Text(
                if (saving) "Đang lưu"
                else "Lưu"
            )
        }
    }
}
~~~

Instrumented test trong **src/androidTest**:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NoteEditorFormTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveButtonInvokesCallback() {
        var saveCount = 0

        rule.setContent {
            NoteEditorForm(
                title = "Kotlin",
                saving = false,
                onSave = { saveCount++ }
            )
        }

        rule.onNodeWithTag("note_title")
            .assertTextEquals("Kotlin")

        rule.onNodeWithTag("save_note")
            .assertIsEnabled()
            .performClick()

        rule.runOnIdle {
            assertEquals(1, saveCount)
        }
    }

    @Test
    fun savingStateDisablesSave() {
        rule.setContent {
            NoteEditorForm(
                title = "Android",
                saving = true,
                onSave = {}
            )
        }

        rule.onNodeWithTag("save_note")
            .assertIsNotEnabled()
    }
}
~~~

**Dependencies:** Compose UI test JUnit4, AndroidX Test, JUnit và Compose runtime/UI/Material. **createComposeRule()** thường dùng kèm **ui-test-manifest** cho debug build theo setup chính thức; khi muốn truy cập Activity thực, dùng **createAndroidComposeRule** với Activity cụ thể.

### Semantics là thứ test, không chỉ tag

**Modifier.testTag** là một locator ổn định, nhưng test chỉ tìm tag chưa chắc kiểm tên người đọc màn hình hoặc trạng thái đúng. Kết hợp **onNodeWithText**, contentDescription, role, selected/disabled semantics và assert hiển thị. Với merged semantics của Compose, đôi khi phải điều chỉnh cách tìm node; không dựa chỉ số node trong cây UI.

**Compose test rule** đồng bộ với Compose idle. Ưu tiên **waitForIdle/condition** hoặc fake dependencies; không dùng Thread.sleep ngẫu nhiên để chờ HTTP. Compose idle không tự biết tất cả tác vụ mạng/WorkManager đã kết thúc.

### Robolectric có test Compose được không?

Có thể trong **một số cấu hình Robolectric và phiên bản Compose hỗ trợ**. Đó vẫn là **local UI test trên JVM**, không phải instrumented. Khi cần xác minh bàn phím, renderer, system insets hoặc tương tác với Android thực, dùng emulator/device.

## 21. Chạy local và instrumented tests bằng Gradle

Với module tên **app** và build variant **debug**, các task thường gặp:

~~~bash
# Linux/macOS, chạy local JVM tests
./gradlew :app:testDebugUnitTest

# Cần Android emulator hoặc thiết bị kết nối
./gradlew :app:connectedDebugAndroidTest
~~~

Với Windows PowerShell hoặc CMD:

~~~powershell
.\gradlew.bat :app:testDebugUnitTest
.\gradlew.bat :app:connectedDebugAndroidTest
~~~

**Lưu ý:** Đây là lệnh học tập, **không phải lệnh đã thực thi cho bài này**. Tên task phụ thuộc module, variant, product flavors và Android Gradle Plugin. Khi module app không tên app hoặc dùng variant khác, thay tên tương ứng và xem Gradle tasks được tạo ra. Instrumented test phải có emulator/device được kết nối; local không cần thiết bị Android.

### Android Studio và CI

Trong Android Studio, có thể Run riêng file test, chọn emulator/thiết bị phù hợp rồi kiểm báo cáo test. Một source set androidTest không tự động trở thành local chỉ vì bạn bấm Run từ IDE.

Một pipeline tham khảo:

~~~mermaid
flowchart LR
    PR["Push / Pull Request"] --> C["Compile + lint"]
    C --> L["Local JVM test"]
    L --> G{"Local PASS?"}
    G -->|No| STOP["Không merge"]
    G -->|Yes| A["Instrumented Room + Compose smoke"]
    A --> V{"Device PASS?"}
    V -->|No| FIX["Phân tích lỗi, không che flaky"]
    V -->|Yes| REVIEW["Code review / merge"]
    REVIEW --> NIGHT["Nightly: device/API matrix"]
    NIGHT --> RELEASE["Release verification"]
~~~

Nhóm có emulator/CI mạnh có thể chạy nhiều instrumented tests trên mỗi PR. Nhóm nhỏ có thể chạy local tests mỗi commit, một tập instrumented smoke tại PR, phần matrix rộng hơn hằng đêm. **Critical security, Room migration và offline-sync correctness** không nên chỉ được phát hiện sát ngày phát hành.

### Gradle Managed Devices

Android Gradle Plugin hỗ trợ **Gradle Managed Devices** trong phiên bản tương ứng, giúp quản lý emulator API/ABI qua Gradle. Các task tự sinh tùy device name/variant. Firebase Test Lab hoặc device farm cũng có thể cung cấp ma trận thiết bị. **Không có một emulator duy nhất** bảo đảm mọi permission, OEM behavior và configuration đã đúng.

## 22. Flaky tests: nguồn lỗi và cách sửa

**Flaky test** là test cùng code/fixture nhưng lúc pass lúc fail. Local tests thường dễ ổn định hơn, nhưng vẫn flaky nếu dùng thread/clock/mạng thật. Instrumented tests có thêm animation, lifecycle, performance, device state.

| Biểu hiện | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| Local Flow timeout ngẫu nhiên | Dispatcher thật hoặc collector chưa start | TestDispatcher và scheduler chung |
| Test ViewModel thấy Idle ngay sau save | StandardTestDispatcher chưa chạy | runCurrent/advanceUntilIdle |
| Test chậm tùy thời điểm | Clock/Thread.sleep thật | Inject clock, virtual time |
| Room test fail khi chạy cả suite | Database hoặc singletons còn state cũ | DB in-memory mới, close trong @After |
| Compose không tìm thấy nút | Async state/animation chưa idle | UI synchronization, fake input |
| UI test click fail trên CI | Emulator yếu/đang animation | waitForIdle, stable device settings |
| Network integration fail | DNS/backend công cộng thay đổi | Fake API/MockWebServer |
| WorkManager job chạy trước test fixture | Test initialization sai | WorkerFactory/test init riêng |
| Permission test fail ở API mới | OS/target permission behavior đổi | Matrix theo API |
| Locale làm text khác | Thiết bị khác ngôn ngữ | Resource/test locale rõ |
| Test chạy từng cái PASS, chạy cùng FAIL | Shared mutable state, order dependence | Isolation, teardown |

Một anti-pattern:

~~~kotlin
// Sai: Sleep cố định không bảo đảm event đã xử lý.
viewModel.save("note-42")
Thread.sleep(2000)
assertEquals("Saved", viewModel.state.value.toString())
~~~

Ưu tiên **runTest** cho coroutine, **Compose rule synchronization** cho UI, **await Flow emission** cho Room và **TestDriver** cho WorkManager scheduling. Với E2E thật, cần timeout hữu hạn, điều kiện chờ có ý nghĩa, diagnostics và cleanup.

**Không sửa flaky test bằng cách rerun đến khi xanh rồi tính pass.** Điều này biến pipeline thành khó tin cậy; xem logcat, API/ABI, concurrent devices, scheduler và test fixture để xác định nguyên nhân.

## 23. Chọn test theo rủi ro và bằng chứng cần thiết

Một cây quyết định:

~~~mermaid
flowchart TD
    A["Hành vi cần chứng minh"] --> B{"Phụ thuộc Android runtime thực?"}
    B -->|Không| L["Local Kotlin + fake/JUnit"]
    B -->|Có| C{"Robolectric shadow đủ?"}
    C -->|Có| R["Robolectric local"]
    C -->|Không| I["Instrumented device"]
    L --> D{"Còn ranh giới Room/UI/OS cần kiểm?"}
    R --> D
    D -->|Không| DONE["Local đủ cho hành vi này"]
    D -->|Có| I
    I --> E{"Cần nhiều API/OEM?"}
    E -->|Có| M["Device matrix"]
    E -->|Không| END["Instrumented component test"]
~~~

Một behavior có thể cần **nhiều test mỗi tầng một mục đích**. Ví dụ “Không hiển thị ghi chú A trong tài khoản B”:

- Local: use case với fake repository tôn trọng account scope.
- Instrumented: Room DAO WHERE accountId/workspaceId chính xác.
- Compose instrumented: UI không render nội dung A khi session B active.
- Backend integration: token B không thể GET/PATCH note A.

**Không duplicate chính xác cùng assertion vô ích**, nhưng cũng không cho rằng UI test dùng fake đã chứng minh SQL backend. Ưu tiên lỗi nghiêm trọng: lộ dữ liệu giữa tài khoản, mất note khi migration, outbox retry trùng, mutation không đúng quyền, permission bị từ chối và UI lưu ghi chú.

### Coverage không phải thước đo duy nhất

Test coverage nói những dòng/nhánh nào được chạy; không bảo đảm assertion bắt đúng lỗi. Một test 100% coverage của hàm mà không assert kết quả vẫn yếu. Hãy hỏi: **“Nếu vô tình bỏ điều kiện accountId trong query, test nào sẽ đỏ?”** Nếu không có, cần thêm một test đúng ranh giới.

### Chọn đường đi nhỏ nhất để chứng minh lỗi

Nếu bug là trim tiêu đề, một local unit test đủ. Nếu bug là Room transaction không ghi outbox, instrumented integration DAO/repository tốt hơn UI E2E. Nếu bug là nút Lưu ngoài màn hình khi bàn phím bật, Compose/device UI test có ý nghĩa hơn local state-only test.

## 24. Fixture độc lập, không dùng dữ liệu cá nhân

Mỗi test cần trạng thái đầu vào xác định, không phụ thuộc thứ tự chạy hoặc tài khoản thật.

~~~text
Arrange: Tạo A/B và notes theo fixture giả.
Act: Gọi use case / DAO / UI event.
Assert: Kiểm quyền, dữ liệu, status và số side effects.
Cleanup: Close DB, cancel jobs, reset test state.
~~~

Khuyến nghị:

- **IDs cố định:** note-42, op-1, workspace-A/B.
- **Clock giả:** 2026-12-01T10:00:00Z, không suy từ hiện tại.
- **Fake tokens:** token-test-A, không dùng secret production.
- **Database mới:** in-memory Room hoặc file test riêng và @After close.
- **Network giả:** fake API/MockWebServer cho test thường xuyên.
- **Coroutines:** shared TestCoroutineScheduler.
- **Emulator:** API/locale/device state có tài liệu, có cleanup.
- **Test credentials:** không dùng account Google Play hay server production để seed/xóa data.

Một instrumented test có thể lưu SharedPreferences/Room/WorkManager state sang test kế tiếp nếu không cleanup. **Đây là vấn đề test isolation**, không phải lý do bỏ qua lỗi và chạy lại đến khi xanh.

### Không sửa quyền hệ thống vô tội vạ

Nếu kiểm runtime permission, dùng test APK/emulator có trạng thái kiểm soát; không chỉnh Settings của máy người dùng. Nếu test export file, dùng sandbox/SAF URI được phép; không thêm quyền storage rộng chỉ vì test cần truy cập file.

### Mutation thinking

Trước khi viết test, tự hỏi bug nào khiến nó đỏ: đổi title trim, bỏ WHERE accountId, bỏ transaction outbox, tự retry HTTP 403, hoặc login B vẫn hiển thị A. Nếu không nghĩ được mutation nào khiến test fail, cần xem lại assert/test layer.

## 25. Ma trận 42 tình huống kiểm thử độc lập

Mỗi hàng là một ca độc lập với fixture, tài khoản, DB, quyền và lịch chạy riêng; **không cộng dồn trạng thái của các hàng khác**. Nếu có chuỗi sự kiện A → B bên trong một hàng thì chỉ chuỗi ấy được dùng làm dữ kiện của hàng đó.

| Mã | Điều cần chứng minh | Môi trường ưu tiên | Kỳ vọng |
|---|---|---|---|
| T01 | Title “  Kotlin  ” | Local JVM | Trim thành Kotlin |
| T02 | Title chỉ có whitespace | Local JVM | Blank |
| T03 | Title 60 UTF-16 code units | Local JVM | Hợp lệ theo contract |
| T04 | Title 61 code units | Local JVM | TooLong |
| T05 | Tiếng Việt/emoji và quy tắc grapheme | Local JVM | Đếm theo policy được định nghĩa |
| T06 | User A có WRITE note-42 | Local use case | Save, revision tăng |
| T07 | User B thiếu WRITE note của A | Local use case | Không gọi save |
| T08 | A/B trùng noteId, khác account | Local fake repo | Không trả nhầm account |
| T09 | API fake IOException | Local coroutine | Retryable, chưa ACK |
| T10 | API fake HTTP 403 | Local coroutine | Không retry vô hạn |
| T11 | API fake HTTP 409/412 | Local coroutine | Conflict, giữ draft |
| T12 | Search debounce 2.000 ms | Local runTest | Không gọi trước thời gian ảo |
| T13 | StandardTestDispatcher queue launch | Local runTest | Sau runCurrent có state |
| T14 | ViewModel save thành công | Local MainDispatcherRule | Saved |
| T15 | ViewModel save thất bại | Local MainDispatcherRule | Error |
| T16 | StateFlow cập nhật rất nhanh | Local coroutine | Hiểu conflation, không giả mọi event |
| T17 | Parser Android Uri | Local Robolectric | Đúng path/route |
| T18 | Activity recreate khi có draft | Instrumented Activity | Phục hồi đúng policy |
| T19 | Deep link note không có quyền | Instrumented navigation + fake auth | Không hiển thị note |
| T20 | Save button enable khi hợp lệ | Instrumented Compose | Có thể bấm |
| T21 | Save disabled khi Saving | Instrumented Compose | Không thể bấm |
| T22 | Compose accessibility semantics | Instrumented Compose | Role/label đúng |
| T23 | DAO chứa note A/B cùng ID | Instrumented Room | SQL WHERE trả đúng account |
| T24 | DAO truy vấn note deleted | Instrumented Room | Không hiển thị |
| T25 | Room Flow sau transaction | Instrumented Room | Có emission mới |
| T26 | Migration 120 notes | Instrumented migration | Không mất dữ liệu |
| T27 | DataStore ghi/đọc preference | Instrumented hoặc Robolectric phù hợp | Readback đúng |
| T28 | CoroutineWorker trả Result.success | Instrumented work-testing | Output như contract |
| T29 | WorkManager delay/constraints | Instrumented TestDriver | Chạy khi test đánh dấu đủ |
| T30 | Retry cùng operationId | Local sync policy | Không duplicate mutation |
| T31 | A logout/login B khi HTTP A về muộn | Local state machine + selected integration | ACK A không ghi sang B |
| T32 | API 33+ POST_NOTIFICATIONS denied | Device/emulator | App vẫn lưu note |
| T33 | API 31+ chỉ grant COARSE | Device/emulator | Hỏi fallback, không lấy fine |
| T34 | Photo Picker URI bị revoke | Instrumented/device | Thất bại an toàn |
| T35 | FileProvider read grant | Instrumented/device | Chỉ mở file được share |
| T36 | Android App Links được verify | Device/integration | Routing + authz vẫn cần |
| T37 | HTTP client gửi If-Match | Local MockWebServer | Header đúng, conflict mapped |
| T38 | Backend token B GET note A | Backend authz integration | Từ chối theo contract |
| T39 | Offline save note + outbox | Instrumented Room/repository | Transaction bền vững |
| T40 | Mở lại app sau offline save | Instrumented smoke | Draft còn tồn tại |
| T41 | Scroll 2.000 notes có jank | Device benchmark | So với baseline performance |
| T42 | Chạy song song các tests với fixture riêng | CI local/device | Không rò state |

**Môi trường ưu tiên không có nghĩa các tầng khác bị cấm.** T31 hợp lý khi có local policy test và một integration test nhỏ với Room/Worker. T23 cần SQL thật vì bug đích là query thiếu accountId; T08 chỉ chứng minh fake policy. T41 là benchmark, không suy từ thời gian một JUnit test.

### Những ca có rủi ro cao

- **T07/T23/T38:** quyền account ở client, Room và backend là ba lớp khác nhau.
- **T11/T30/T31:** offline retry và response muộn có thể nhân đôi hoặc làm sai dữ liệu.
- **T18/T40:** restart/process recreation có thể làm mất draft dù unit test PASS.
- **T32/T33:** quyền hệ điều hành không thể xác minh chỉ bằng fake Boolean.
- **T26:** data migration có thể làm mất dữ liệu khi app nâng cấp.
- **T20/T21:** ViewModel state đúng nhưng Compose button chưa chắc đúng.

### Chọn bộ smoke nhỏ trước khi mở rộng

Một nhóm có thể bắt đầu bằng instrumented smoke cho **DAO account isolation**, **Compose Save** và **Room migration/offline persistence**. Sau đó thêm WorkManager constraints, notification/location, FileProvider và các tính năng thực sự triển khai. Không cần test một API mà app không dùng chỉ để có nhiều ca trong bảng.

## 26. Bài thực hành: chọn đúng môi trường test cho ứng dụng Notes

### Dữ liệu cố định cho bài tập

Ứng dụng Notes có **hai tài khoản**:

| Tài khoản | Workspace | Note ID | Title | Revision |
|---|---|---|---|---|
| **A** | workspace-A | note-42 | Kế hoạch Kotlin | 7 |
| **B** | workspace-B | note-42 | Nhật ký Compose | 3 |

Quy tắc nghiệp vụ:

- Title được **trim** trước khi kiểm; trống sau trim là không hợp lệ.
- Độ dài title tối đa **60 UTF-16 code units** trong bài (không phải số grapheme hiển thị).
- Note chỉ đọc/ghi theo **accountId + workspaceId + noteId**.
- Mỗi lần lưu hợp lệ cập nhật **Room note + outbox operation trong một transaction**.
- Sync operation **op-1** của A: lần HTTP đầu ném **IOException**, lần thứ hai trả **200 ACK**. Hai attempt giữ **cùng idempotency key**.
- ViewModel có StateFlow **Idle → Saving → Saved/Error**; Compose Save button disabled khi Saving.
- Android emulator của nhóm có thể chạy API 33; production minSdk/targetSdk sẽ được xác định theo project thật.

**Các phần A–F độc lập**, không cộng dồn database, permission hoặc session giữa các phần. Trong từng câu có T0/T1/T2, đó là một chuỗi chỉ thuộc chính câu ấy. Dữ kiện bài tập không chứng minh backend production có authorization đúng nếu không nêu test server.

### Phần A — Local JVM hay instrumented?

**A1.** Với title **“  Kotlin  ”**, hãy chọn môi trường phù hợp nhất và nêu expected result.

**A2.** Với title gồm **61 chữ ASCII “a”**, cần loại test gì và vì sao không cần emulator?

**A3.** Nếu sản phẩm muốn giới hạn **60 ký tự người dùng nhìn thấy** thay vì UTF-16 code units, điểm nào trong hàm validateTitle phải được làm rõ?

**A4.** Fake repository có note-42 của A và B: hãy viết hai assertions cần có để test không lộ note B khi đang xem A.

**A5.** Nếu FakeNoteWritePermission từ chối WRITE, use case có được gọi store.save không?

### Phần B — Coroutine và ViewModel

**B1.** ViewModel dùng viewModelScope: local JVM test cần thay Dispatcher nào, bằng công cụ gì?

**B2.** Vì sao StandardTestDispatcher có thể chưa chạy launch ngay sau lời gọi save()?

**B3.** Với debounce 2 giây, dùng lệnh nào để tiến thời gian ảo và tránh Thread.sleep?

**B4.** Nếu chỉ muốn kiểm StateFlow cuối cùng là Saved, có cần collect vô hạn mọi emission không?

**B5.** Nếu code hard-code Dispatchers.IO và test coroutine chậm/flaky, thay đổi thiết kế nào giúp giải quyết?

### Phần C — Room và Compose

**C1.** Fake Map đã kiểm accountId: có đủ bằng chứng rằng Room WHERE trong production đúng chưa?

**C2.** Tạo DB test chứa note-42 của cả A và B. Nêu hai assertions quan trọng của instrumented DAO test.

**C3.** Vì sao Room in-memory test của schema mới không chứng minh migration từ schema cũ giữ 120 notes?

**C4.** Muốn kiểm nút Save disabled khi Saving, nên dùng công cụ và test source set nào?

**C5.** Compose UI test với fake ViewModel PASS có chứng minh server kiểm WRITE đúng không?

### Phần D — Offline sync và WorkManager

**D1.** API giả IOException rồi ACK. Local test cần kiểm gì về trạng thái op-1 và idempotency key sau hai attempts?

**D2.** Muốn kiểm CoroutineWorker tạo ra từ WorkerFactory và Result thực, chọn gì?

**D3.** Muốn kiểm network constraints của WorkManager, TestDriver hay tắt Wi-Fi thủ công trong mọi test phù hợp hơn?

**D4.** Chuỗi T0: A upload, T1: A logout/B login, T2: response A về. Những owner keys nào phải được giữ để ngăn commit sang B?

**D5.** Worker xử lý thành công batch cũ nhưng trong lúc đó có hai notes mới vào outbox. Có được chỉ dựa vào Result.success để báo “Toàn bộ đã đồng bộ” không?

### Phần E — Android và backend

**E1.** Local test với biến isPermissionGranted=false chứng minh điều gì, và chưa chứng minh điều gì về Android 13 notification prompt?

**E2.** Muốn kiểm chỉ cấp Approximate trên Android 12+, cần môi trường nào?

**E3.** Compose UI với fake repo PASS có chứng minh Android App Links verification và Manifest intent-filter đúng không?

**E4.** MockWebServer trả 403: đã chứng minh backend production thực sự chặn token B đọc note A chưa?

**E5.** Vì sao một test gọi API công cộng trực tiếp dễ flaky dù logic app đúng?

### Phần F — CI và release

**F1.** Viết lệnh Gradle dự kiến chạy local debug tests và connected Android debug tests cho module app.

**F2.** Trong ba nhiệm vụ: title validator, Room migration và Compose Save button, cái nào nên chạy local trong mỗi commit và cái nào cần emulator?

**F3.** Một E2E test fail vì emulator mất kết nối, nên làm gì thay vì chạy lại tùy tiện đến khi xanh?

**F4.** Nếu nhóm chỉ chạy emulator API 33, họ đã chứng minh được gì và chưa chứng minh được gì cho API 26/31/34?

**F5.** Vì sao “coverage 95%” chưa bảo đảm không có lỗi BOLA giữa A/B?

### Yêu cầu bài làm

Với mỗi câu, ghi rõ **môi trường chạy**, **đơn vị/hợp đồng được kiểm**, **assertion kiểm được**. Đừng chỉ nói “JUnit” hoặc “Espresso”: JUnit có thể chạy trên cả local và instrumented, và một bộ test dùng fake không thể chứng minh mọi integration bên ngoài đều đúng.

## 27. Đáp án tự đối chiếu bài thực hành

### Phần A — Kotlin local

| Câu | Đáp án |
|---|---|
| **A1** | **Local JUnit**, validateTitle trả **Valid("Kotlin")**; không cần Android runtime. |
| **A2** | Local JUnit, **TooLong** vì 61 > 60 UTF-16 code units. |
| **A3** | Cần định nghĩa rõ phép đếm grapheme clusters, emoji sequences và normalization. **String.length** không trực tiếp đếm số ký tự người dùng nhìn thấy. |
| **A4** | Query A trả accountId=A và title **Kế hoạch Kotlin**; không được trả title **Nhật ký Compose** của B. |
| **A5** | Không. Assert **NotAuthorized** và **store.saveCount=0**. |

**Giới hạn A4:** local fake Map đúng vẫn không chứng minh DAO production WHERE đúng. Bổ sung instrumented Room test để kiểm actual SQL.

### Phần B — Coroutine/StateFlow

| Câu | Đáp án |
|---|---|
| **B1** | Dùng **MainDispatcherRule** để setMain TestDispatcher và resetMain trong local JUnit. |
| **B2** | StandardTestDispatcher xếp coroutine vào scheduler, không chạy ngay. Dùng runCurrent/advanceUntilIdle. |
| **B3** | **runTest + advanceTimeBy + runCurrent**, hoặc kiểm thời gian ảo theo lịch. Không Thread.sleep. |
| **B4** | Không. Assert **state.value** sau khi scheduler xử lý nếu chỉ cần state cuối. |
| **B5** | Inject CoroutineDispatcher/CoroutineContext, dùng TestDispatcher với cùng TestCoroutineScheduler. |

**B3** phải kiểm cả trước mốc 2.000ms và sau mốc: nếu chỉ gọi advanceUntilIdle, không chứng minh debounce đã thực sự chờ đủ thời gian.

### Phần C — Room/Compose

| Câu | Đáp án |
|---|---|
| **C1** | Chưa đủ; fake chỉ kiểm policy, không kiểm SQL. |
| **C2** | Instrumented Room in-memory chứa A/B cùng note ID; query A trả title **Kế hoạch Kotlin** với accountId=A, query B trả title **Nhật ký Compose** với accountId=B. |
| **C3** | In-memory tạo schema mới; cần MigrationTestHelper và schema version cũ với 120 bản ghi để kiểm migration. |
| **C4** | **Compose UI testing** trong androidTest, hoặc Robolectric local nếu setup hỗ trợ; assert nút save_note disabled khi Saving. |
| **C5** | Không; UI fake chỉ kiểm render/callback. Backend authz phải test riêng. |

**C2** là một test DB có **hai hàng trong chính fixture**; không lấy dữ liệu từ test trước. Nếu muốn test workspace isolation, thêm workspaceId trong khóa/truy vấn đúng theo production model.

### Phần D — WorkManager/Offline

| Câu | Đáp án |
|---|---|
| **D1** | Attempt IOException chưa ACK; attempt tiếp theo giữ **op-1** và idempotency key cũ; chỉ sau 200 mới ACK; không duplicate. |
| **D2** | **androidTest với TestListenableWorkerBuilder** cho CoroutineWorker implementation, WorkerFactory/fake dependencies được inject trong test. |
| **D3** | **WorkManagerTestInitHelper/TestDriver** cho constraints, không phải ngắt Wi-Fi trong mọi unit test. |
| **D4** | Giữ accountId=A, workspaceId=workspace-A, noteId=note-42, operationId=op-1, owner/session generation; không dùng currentAccount=B cho ACK A. |
| **D5** | Không. Result.success có thể chỉ là một batch; cần kiểm Room outbox/ACK state hiện tại để biết còn pending work. |

**D4** ngoài client còn cần server kiểm token/principal và quyền tài nguyên. Local test không thể chứng minh server thật không có lỗ hổng BOLA.

### Phần E — OS/Backend

| Câu | Đáp án |
|---|---|
| **E1** | Local test chỉ chứng minh app xử lý denied branch. Android 13+ prompt/channel cần emulator/device. |
| **E2** | Android 12+ device/emulator; request FINE+COARSE, user chọn Approximate, test fallback trong app. |
| **E3** | Không; Manifest/App Links verification và Activity routing phải kiểm ở môi trường Android phù hợp. |
| **E4** | Chưa đủ; MockWebServer kiểm client handling 403, backend thực phải có authz tests với token B. |
| **E5** | DNS, VPN, rate limits, server availability, nội dung thay đổi; dùng fake/MockWebServer cho suite thường xuyên. |

### Phần F — CI/Release

| Câu | Đáp án |
|---|---|
| **F1** | Gradle tasks **:app:testDebugUnitTest** và **:app:connectedDebugAndroidTest**, qua wrapper; Windows dùng gradlew.bat. |
| **F2** | Title validator local mọi commit; Room migration instrumented; Compose Save instrumented (hoặc Robolectric JVM nếu tương thích). |
| **F3** | Thu thập logs, xác định lỗi emulator/ADB/test fixture, sửa nguyên nhân. Retry theo policy có ghi nhận, không dùng “rerun đến xanh” thay kiểm soát. |
| **F4** | Có bằng chứng trên API 33 đã test, không suy ra behavior đúng trên API 26/31/34. |
| **F5** | Coverage không khẳng định đã assert account boundary; cần use case/Room/backend authorization tests. |

### Kết luận bài thực hành

Mỗi câu trả lời tốt phải nói rõ **môi trường chạy**, **ranh giới đang được kiểm** và **assertion bắt được bug nào**. Có tình huống cần cả local và instrumented vì chúng cung cấp hai loại bằng chứng khác nhau. Không đánh giá chất lượng một test chỉ bằng thời gian chạy, số dòng test code hay nhãn unit/integration.

## 28. Sai lầm thường gặp khi phân biệt hai loại test

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Local = unit, instrumented = E2E | Nhầm môi trường với phạm vi | Đánh giá hai trục riêng |
| Test hàm thuần Kotlin trên emulator | Tốn tài nguyên CI | Dùng local JUnit |
| Fake DAO rồi gọi là test SQL | Không bắt WHERE thiếu accountId | Instrumented Room |
| UI fake PASS nên khẳng định backend authz đúng | Bỏ lỗi BOLA/IDOR | Backend integration |
| ViewModel local dùng Main thật | Không có Android main looper | MainDispatcherRule |
| Nhiều TestDispatcher độc lập | Virtual time không đồng bộ | Shared scheduler |
| Assert ngay sau StandardTestDispatcher launch | Tác vụ chưa chạy | runCurrent/advanceUntilIdle |
| Thread.sleep chờ UI/Flow | Flaky và chậm | Scheduler/synchronization phù hợp |
| Collect StateFlow vô hạn | Test treo | state.value/take(n)/backgroundScope |
| Không biết StateFlow conflation | Assert emission sai | Test semantics và dispatcher |
| Đặt returnDefaultValues=true để tắt lỗi Android stub | Kết quả ảo null/0 che bug | Robolectric hoặc device |
| Coi Robolectric là Android emulator | Bỏ khác biệt OS/OEM | Device tests khi cần |
| Chỉ mock permission granted | Không kiểm system dialog | API-level device matrix |
| Compose UI test gọi mạng production | Network flaky, rủi ro dữ liệu | Fake backend/test server |
| MockWebServer trả 403 nghĩa server đã chặn B | Không kiểm backend thật | Authz test trên server |
| Room in-memory PASS nên bỏ migration | Có thể mất data khi nâng app | MigrationTestHelper |
| Không đóng DB hoặc cancel jobs sau test | Test state leak | @After/teardown |
| Instrumented test dùng tài khoản thật | Rò/xóa dữ liệu ngoài ý | Test credentials/fixtures |
| WorkManager test init trùng production | Job chạy trước test fixture | Test initializer/WorkerFactory |
| Ngắt Wi-Fi cho mọi retry unit test | Khó tái hiện, chậm | Fake IOException/TestDriver |
| Result.success = mọi note synced | Outbox có thể còn item mới | Query ACK/pending thực |
| UI test tìm node theo index | Dễ vỡ khi đổi layout | Stable semantics/test tags |
| Chỉ test happy path | Bỏ denied/conflict/cancel | Test ma trận biên/lỗi |
| Rerun flaky tới khi pass | Che nguyên nhân | Debug scheduler/device/state |
| Dùng một emulator kiểm mọi Android | Bỏ behavior từng API | Device matrix theo rủi ro |
| Chỉ xem coverage % | Assertion yếu vẫn xanh | Mutation thinking |
| Log raw token/note trong CI | Lộ dữ liệu | Fake fixture, log redaction |
| Không test logout A/login B giữa sync | Rò chéo tài khoản | Policy unit + DB integration |

### Ví dụ cải thiện bằng cách đổi tầng

Nếu một E2E test “Không lưu tiêu đề trống” chạy chậm và đôi lúc fail vì keyboard:

1. Đặt quy tắc trim/blank/length thành **local unit tests** với nhiều input.
2. Giữ **một Compose screen test** kiểm nút Save disabled hoặc error state khi input invalid.
3. Nếu có autosave, thêm **instrumented repository/Room test** kiểm không ghi dữ liệu invalid.
4. Chỉ giữ E2E dài cho đường đi thực sự cần kiểm end-to-end, không duplicate mọi biến thể title trên device.

Mỗi test trả lời một câu hỏi rõ hơn, và local suite cung cấp phản hồi nhanh khi code thay đổi.

## 29. Checklist nghiệm thu chiến lược kiểm thử

### Phân loại đúng môi trường

- [ ] Phân biệt local JVM và instrumented Android theo **nơi chạy**.
- [ ] Unit/integration/E2E là **phạm vi**, không phải tên khác của môi trường.
- [ ] Pure Kotlin tests nằm trong **src/test**, không cần emulator.
- [ ] Robolectric là local JVM với Android shadows, hiểu giới hạn mô phỏng.
- [ ] Tests cần Android runtime thật nằm trong **src/androidTest**.
- [ ] Gradle **testImplementation** và **androidTestImplementation** đúng source set.
- [ ] Có AndroidJUnitRunner/AndroidJUnit4 cho instrumented tests phù hợp.
- [ ] Version catalog/dependencies được khai báo thật, không sao chép alias giả định.

### Unit, fake và coroutine

- [ ] Validation có tests hợp lệ, không hợp lệ và boundary values.
- [ ] Fake data có accountId/workspaceId, tests không dùng chung mutable singleton.
- [ ] Test permission/write policy có cả allow và deny branches.
- [ ] Không gọi fake Map là bằng chứng SQL/SQLite thực.
- [ ] Coroutines dùng **runTest**, không Thread.sleep.
- [ ] Các TestDispatcher liên quan dùng chung TestCoroutineScheduler.
- [ ] ViewModel local dùng MainDispatcherRule và resetMain sau test.
- [ ] Inject IO dispatcher/clock nếu behavior phụ thuộc scheduling/thời gian.
- [ ] StateFlow tests không collect vô hạn; hiểu conflation.
- [ ] Có test cancellation, timeout, lỗi mạng và conflict.
- [ ] Assertions kiểm cả kết quả lẫn **side effects không được xảy ra**.

### Instrumented, Room và UI

- [ ] DAO production có tests với Room/SQLite thực và dữ liệu A/B độc lập.
- [ ] Test Room in-memory đóng DB trong @After.
- [ ] Migration tests dùng old schemas và kiểm dữ liệu được giữ.
- [ ] Compose screen tests assert text, semantics, enable/disable và click callback.
- [ ] UI tests dùng fake state/repository khi không cần mạng.
- [ ] Có smoke Activity/navigation/process recreation khi tính năng cần.
- [ ] Test Android permissions/URI grants theo API level liên quan.
- [ ] Robolectric PASS không tự thay thế device tests cho OS-specific behavior.
- [ ] UI test không tìm node bằng layout index giòn hoặc sleep tùy tiện.
- [ ] CI device tests có app data/permission state được reset hợp lý.

### Offline, API và WorkManager

- [ ] Sync policy local có 200, IOException, 401/403, conflict và retry.
- [ ] Retry giữ operationId/idempotency key đúng contract.
- [ ] Logout A/login B không khiến response A commit vào B.
- [ ] Worker implementation test dùng WorkManager work-testing khi thích hợp.
- [ ] Constraints/initial delay được test bằng TestDriver khi cần.
- [ ] WorkManager test init/WorkerFactory không trùng production initialization.
- [ ] Result.success không đồng nghĩa toàn bộ outbox đã ACK.
- [ ] MockWebServer/fake API giúp test thường xuyên không phụ thuộc mạng công cộng.
- [ ] Backend authorization có integration tests trên server, không chỉ client fake.
- [ ] Offline Room transaction và restore behavior được kiểm trên Android.

### CI, chất lượng và an toàn dữ liệu

- [ ] Có lệnh Gradle cho local và connected tests của build variant.
- [ ] Local tests chạy thường xuyên, instrumented suites theo rủi ro.
- [ ] Device matrix xét minSdk, targetSdk và thay đổi permission/platform.
- [ ] Fixture có ID/Clock/locale/test account xác định.
- [ ] Tests không chạm token, ghi chú, ảnh hoặc cơ sở dữ liệu production.
- [ ] CI logs không tiết lộ secret, note body hay PII.
- [ ] Flaky tests được phân tích thay vì chỉ rerun đến PASS.
- [ ] Failure reports có test layer, Android API và nguyên nhân hữu ích.
- [ ] Benchmarks đo trong môi trường riêng, không dùng thời gian một JUnit test.
- [ ] Coverage đi kèm assertion quality, rủi ro và regression tests.
- [ ] Mỗi bug quan trọng có test tại **tầng thấp nhất bắt được đúng lỗi**, cộng test integration nếu ranh giới khác vẫn cần.

## 30. Tổng kết

**Local test và instrumented test khác nhau trước hết ở môi trường thực thi:** local chạy trên **JVM host** của máy phát triển hoặc CI, instrumented chạy trên **Android device/emulator** với AndroidX instrumentation runner. **Unit, integration và end-to-end** là trục phân loại riêng theo phạm vi. **Robolectric** là local JVM test có Android shadows, đôi khi có thể chạy cả Compose tests nhưng không thay hoàn toàn hành vi Android thực.

Trong một ứng dụng ghi chú **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, local tests nên bao phủ validator, use case, quyền nghiệp vụ, fake repository, retry/idempotency, coroutine scheduling và ViewModel. Instrumented tests chọn lọc cần kiểm Room SQL/migrations, Compose semantics, Activity/Navigation, runtime permissions/URI grants và WorkManager integration. **Backend authorization** phải được kiểm tại server; client nhận một HTTP 403 từ MockWebServer không chứng minh server production có phân quyền đúng.

Cốt lõi chiến lược kiểm thử là **mỗi rủi ro quan trọng có bằng chứng ở ranh giới đủ trung thực, assertion bắt được đúng lỗi và test chạy lặp lại được**. Local cho phản hồi nhanh; instrumented xác minh những ranh giới Android JVM không thể thay; E2E và benchmark bổ sung khi có giá trị phát hành. Không nên đánh giá một dự án chỉ bằng số lượng tests, độ chậm của bộ instrumented hay tỷ lệ line coverage.

### Tài liệu chính thức và tham khảo

- [Android Developers — Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals)
- [Android Developers — What to test](https://developer.android.com/training/testing/fundamentals/what-to-test)
- [Android Developers — Build local unit tests](https://developer.android.com/training/testing/local-tests)
- [Android Developers — Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests)
- [Android Developers — Robolectric strategies](https://developer.android.com/training/testing/local-tests/robolectric)
- [Android Developers — Test doubles](https://developer.android.com/training/testing/fundamentals/test-doubles)
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Compose testing codelab](https://developer.android.com/codelabs/jetpack-compose-testing)
- [Android Developers — Test and debug Room database](https://developer.android.com/training/data-storage/room/testing-db)
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl)
- [Android Developers — WorkManager integration tests](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing)
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Gradle Managed Devices](https://developer.android.com/studio/test/gradle-managed-devices)
- [Android Developers — Navigation Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [Android Developers — Benchmarking](https://developer.android.com/topic/performance/benchmarking/overview)
- [Kotlin — kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)

















