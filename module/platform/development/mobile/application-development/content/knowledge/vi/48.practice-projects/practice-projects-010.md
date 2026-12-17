# Thiết lập unit, integration và UI test trên thiết bị đại diện

Một bộ test di động hữu ích phải giúp nhóm biết lỗi nằm ở quy tắc nghiệp vụ, ở tích hợp dữ liệu hay ở trải nghiệm người dùng trên thiết bị. Nếu mọi assertion đi qua UI, suite thường chậm và khó chẩn đoán. Nếu chỉ có unit test với fake repository, ứng dụng vẫn có thể mất note khi mở lại, parse sai response hoặc có nút không thể bấm khi font lớn. Dự án này thiết lập cả ba tầng và nối mỗi kết quả với đúng phạm vi bằng chứng.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Thiết lập unit, integration và UI test trên thiết bị đại diện”**.

Người học xây **FieldLog Test Lab**, bộ kiểm thử cho luồng tìm ghi chú, sửa nội dung, lưu local và đồng bộ có phản hồi lỗi. Android dùng Kotlin, JUnit, coroutines test, Room và Compose UI test. iOS dùng Swift, XCTest, persistent store native và XCUIAutomation qua test target. Có thể dùng stack khác nếu giữ cùng contract và chỉ ra test nào chạy thật ở layer nào.

Tất cả tài khoản, note IDs, dữ liệu, thời gian chờ, thiết bị mã hóa và báo cáo trong bài là fixture tổng hợp. Code là skeleton chưa build hoặc chạy; test cases là thiết kế mặc định NOT_RUN. Không có PRACTICE_CONTEXT bổ sung và SPECIAL_NOTE rỗng. Bài không viết lại migration nhiều phiên bản hoặc lập benchmark chọn framework: database được mở ở schema hiện tại, còn performance/architecture decision thuộc thí nghiệm riêng.

## 1. Project brief và Definition of Done

### 1.1. Luồng cần kiểm

1. Mở danh sách note bằng dữ liệu local.
2. Tìm theo tiêu đề.
3. Mở note bằng ID ổn định, kể cả hai note cùng tên.
4. Sửa body, validate và lưu.
5. Hiển thị “Đã lưu trên thiết bị” sau commit.
6. Đồng bộ khi test transport được cho phản hồi.
7. Hiển thị pending, error hoặc synced đúng contract.
8. Đóng/mở lại đọc được dữ liệu đã báo lưu.
9. Đổi account khi request còn chờ không làm trộn dữ liệu.

Luồng đủ nhỏ để đọc hết fixture nhưng chạm UI, domain, persistence và transport. Không cần tạo một app nhiều màn hình trước khi test setup hoạt động.

### 1.2. Fixture ban đầu

| Account | Note ID | Title | Body | Server revision |
| --- | --- | --- | --- | ---: |
| ACCOUNT-A | N01 | Kế hoạch tuần | Chuẩn bị ca kiểm tra thứ hai. | 2 |
| ACCOUNT-A | N02 | Họp nhóm | Tổng hợp tiến độ buổi sáng. | 5 |
| ACCOUNT-A | N03 | Họp nhóm | Ghi quyết định của ca chiều. | 7 |
| ACCOUNT-B | N01 | Ghi chú riêng | Nội dung chỉ thuộc tài khoản B. | 1 |

ID N01 được lặp giữa hai accounts để kiểm composite identity. N02/N03 có title trùng để ngăn test locator theo text đơn lẻ. Mỗi execution tạo namespace/store riêng; fixture không dùng dữ liệu người dùng thật.

### 1.3. Acceptance criteria

- Query “họp” trong ACCOUNT-A trả đúng N02/N03 theo thứ tự fixture.
- Mở N03 phải thấy body N03, không chỉ title “Họp nhóm”.
- Title rỗng sau policy trim bị từ chối, không tạo network request.
- Body mới còn sau khi persistent store được đóng/mở lại.
- Khi transaction fail, UI không báo saved.
- Khi response chưa xác nhận, UI không báo synced.
- Error transport có đường thử lại mà không xóa local body.
- Callback A tới sau khi B active không sửa store/UI của B.
- Hành động cốt lõi dùng được bằng touch và screen reader trên targets đã chọn.

### 1.4. Definition of Done cho lab

Bộ nộp có ít nhất một unit suite, một actual-store/transport integration suite và một UI task suite ở mỗi platform nằm trong phạm vi. Mỗi suite có cách chạy, dependency versions, fixture reset, expected/observed và evidence. Device matrix có rationale, không chỉ liệt kê điện thoại đang có trên bàn.

Nếu iOS chưa chạy do thiếu Mac/device, ghi BLOCKED và mục còn thiếu. Android pass không điền thay iOS. “Build test target thành công” cũng chưa chứng minh một test đã được discovery/thực thi.

## 2. Phân loại test theo subject, scope và nơi chạy

### 2.1. Ba khái niệm không trùng nhau

Unit/integration/UI mô tả subject và mức kết nối; local/instrumented/device mô tả môi trường chạy. Một test database nhỏ có thể là instrumented integration test, còn một test ViewModel lớn vẫn chạy local với fakes.

Android phân biệt local tests chạy trên host JVM và instrumented tests chạy trên thiết bị thật hoặc emulator; scope nhỏ/lớn là một trục khác. [Android — Fundamentals of testing](https://developer.android.com/training/testing/fundamentals).

### 2.2. Bảng phân bổ của dự án

| Tầng | Subject | Dependency thật | Dependency kiểm soát | Không chứng minh |
| --- | --- | --- | --- | --- |
| Unit | Validator/search/reducer/use case | Logic thuần | Clock, IDs, store/transport fake | SQLite, native UI, OS |
| Integration | Repository + store + mapper | Store/serializer thật | Server script, session fixture | User thao tác được |
| Transport integration | HTTP client + decoder | Network stack hoặc test client thật | Isolated local server | Backend production đúng |
| UI component | Một screen với fake dependencies | UI tree/state binding | Repo/gateway test composition | Persistence thật nếu fake |
| App UI | User flow qua app process | App/store/DI thật theo profile | Test backend/config | Mọi device/OS |
| Device/manual | Permission/lifecycle/accessibility | SDK/OS/hardware | Synthetic accounts/scripts | Toàn bộ dân số users |

### 2.3. Không đặt tỷ lệ phần trăm cứng cho mọi app

Test pyramid là gợi ý chi phí/phản hồi, không là luật phải có 70% unit và 10% UI. Chọn tầng thấp nhất phát hiện đúng failure với độ tin cậy phù hợp, rồi giữ một số user flows ở tầng app để kiểm wiring.

Ví dụ validator nên có nhiều boundary cases ở unit. Save atomicity cần store integration. Nút Lưu bị keyboard che cần UI/device. Viết cùng một assertion title-required qua 50 UI tests làm suite chậm mà chưa chắc tăng coverage meaningful.

### 2.4. Traceability từ requirement tới test

```text
Requirement: body đã báo lưu phải còn sau reopen
  Unit: use case chỉ emit saved sau store success
  Integration: actual store commit/reopen giữ body
  UI: screen hiển thị saved đúng state và load lại nội dung
```

Ba tests có oracle khác nhau và bổ sung nhau. Không gọi đó là lặp implementation nếu mỗi tầng kiểm một boundary thật. Ngược lại, ba mocks đều trả cùng Success mà không dùng store thật chỉ lặp giả định.

## 3. Kiến trúc tối thiểu để test được

### 3.1. Dependency direction

```mermaid
flowchart LR
    UI[Native UI] --> VM[Presentation model]
    VM --> UC[Use cases]
    UC --> RP[Repository contract]
    RP --> DB[Actual local store]
    RP --> API[Transport client]
    TEST[Test composition] -. inject .-> UC
    TEST -. inject .-> RP
```

Domain không import Activity, UIViewController hoặc test framework. UI không tự tạo database/HTTP client bên trong button handler. Composition root chọn actual/fake dependencies theo test profile được giới hạn trong build test.

### 3.2. Contract dữ liệu

```kotlin
data class NoteKey(val accountId: String, val noteId: String)

data class Note(
    val key: NoteKey,
    val title: String,
    val body: String,
    val localSequence: Long,
    val serverRevision: Long?,
    val syncState: SyncState
)

enum class SyncState { PENDING, SENDING, SYNCED, FAILED, CONFLICT }

interface NoteRepository {
    suspend fun find(key: NoteKey): Note?
    suspend fun saveBody(key: NoteKey, body: String): SaveResult
    suspend fun synchronize(key: NoteKey): SyncResult
}
```

Types SaveResult/SyncResult cần domain error code đủ rõ. Contract không trả raw database/network exception làm message UI. Với app thật có coroutine/stream, thêm cancellation và observation semantics theo feature; không dùng unit test để tự chứng minh adapter native đã giữ chúng.

### 3.3. Những dependency nên thay được

```text
Clock -> fixed time trong unit
ID generator -> sequence IDs trong test
Session provider -> explicit account/generation
Note store -> fake unit hoặc actual temp store integration
Transport -> scripted responses/barriers
Scheduler -> manual trigger trong logic test
Logger -> recording redacted events
```

Không inject mọi getter chỉ vì có thể. Tách đúng nguồn nondeterminism và side effect. Một interface file system tổng quát lớn thường khó fake đúng hơn một artifact repository nhỏ có contract cụ thể.

### 3.4. Test composition không là backdoor sản phẩm

UI runner cần seed account/dataset, offline profile và fake transport, nhưng những hook đó chỉ nằm trong test build/config được kiểm soát. Không expose arbitrary file path, SQL hoặc endpoint override qua public deep link của app phát hành.

Launch argument như `--uitest-scenario save-offline` được app test target nhận và map vào allowlist fixture. Không đưa token production hoặc raw dữ liệu thật vào arguments, logs hoặc screenshot. Release build cần có check rằng test hooks không được bật ngoài scope.

## 4. Chốt toolchain và cấu trúc test targets

### 4.1. Android source sets

```text
app/
  src/main/...             production app + composition
  src/test/...             local unit tests
  src/androidTest/...      instrumented store/UI tests
  src/debug/...            diagnostic/test-only helpers khi phù hợp
```

Có thể tách modules domain/data/ui và test fixtures package khi dự án lớn. Với lab, ưu tiên cấu trúc đọc được và chạy đúng trước; không tạo nhiều modules chỉ để giống sơ đồ lý tưởng.

### 4.2. Android dependencies minh họa

```kotlin
android {
    defaultConfig {
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)

    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.room.testing)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
```

`libs.*` là alias phải định nghĩa trong version catalog, không là artifact coordinates universal. Pin bộ AndroidX/Compose/Room/coroutines tương thích với app hiện tại; không dùng `latest` để một lần CI ngày mai đổi toolchain ngoài ý muốn.

### 4.3. iOS targets

```text
FieldLogApp            app target
FieldLogUnitTests      logic/presentation tests
FieldLogIntegrationTests actual temporary store/client tests
FieldLogUITests        separate UI automation runner
```

Có thể gộp unit/integration trong một test target với test plan/tag phù hợp, nhưng report vẫn phân biệt composition. UI automation chạy qua app process, không có quyền trực tiếp gọi ViewModel instance như unit test.

### 4.4. XCTest và framework lựa chọn

Bài dùng XCTest để thống nhất ví dụ unit/async/UI trong lab. Xcode có các lựa chọn Swift Testing/XCUIAutomation tùy version; project có thể dùng chúng nếu pin toolchain và không trộn assertion APIs trong cùng test một cách mơ hồ. XCTest hỗ trợ unit/performance và UI workflow thông qua công cụ automation tương ứng. [Apple — XCTest](https://developer.apple.com/documentation/xctest).

Không migrate framework test giữa lượt đo mà không ghi thay đổi. Mục tiêu là hệ thống test hoạt động và có evidence, không phải bắt buộc mọi app dùng cùng framework version.

### 4.5. Environment fingerprint

```text
RUN ID / SOURCE COMMIT:
APP BUILD / TEST BUILD ID:
ANDROID: Gradle, AGP, JDK, SDK/API, AndroidX versions
IOS: Xcode, SDK, deployment target, Swift mode
DEVICE/EMULATOR/SIMULATOR MODEL + OS BUILD:
BUILD CONFIGURATION / TEST PROFILE:
FIXTURE VERSION / DATASET DIGEST:
LOCALE / TIME ZONE / FONT SCALE / ORIENTATION:
NETWORK SCRIPT / SERVER VERSION:
TEST SELECTION / EXPECTED CASE COUNT:
```

Ghi exact versions khi chạy thật. Một host test pass trên developer laptop không được gọi là physical-device evidence. Một Simulator ID là environment locator, không là dữ liệu người dùng cần công khai trong báo cáo.

## 5. Unit tests: quy tắc nhỏ, oracle rõ

### 5.1. Search có identity và policy

Lab tìm title không phân biệt ASCII case trong tập fixture, giữ dấu tiếng Việt và trim U+0020 ở hai đầu query. Không coi “hop” bằng “họp” khi chưa có requirement bỏ dấu. Sort giữ thứ tự fixture và ID là identity.

```kotlin
fun search(notes: List<Note>, rawQuery: String): List<Note> {
    val query = rawQuery.trim(' ')
    return notes.filter {
        it.title.contains(query, ignoreCase = true)
    }
}

@Test
fun searchingHopKeepsBothDistinctNotes() {
    val result = search(accountAFixture(), "họp")
    assertEquals(listOf("N02", "N03"), result.map { it.key.noteId })
}
```

Snippet policy chỉ bao dataset đã chốt. Nếu sản phẩm cần Unicode normalization, full locale search hoặc accent folding, định nghĩa riêng và thêm vectors; không suy từ `ignoreCase` rằng mọi ngôn ngữ có semantics phù hợp.

### 5.2. Validation thuần

```kotlin
sealed interface TitleValidation {
    data object Valid : TitleValidation
    data class Invalid(val code: String) : TitleValidation
}

fun validateTitle(raw: String): TitleValidation =
    if (raw.trim(' ', '\t', '\r', '\n').isEmpty()) {
        TitleValidation.Invalid("TITLE_REQUIRED")
    } else {
        TitleValidation.Valid
    }

@Test
fun whitespaceTitleReturnsStableCode() {
    assertEquals(
        TitleValidation.Invalid("TITLE_REQUIRED"),
        validateTitle(" \t\r\n ")
    )
}
```

Expected là stable code, không localized message. Test valid title, empty và whitespace boundary có ý nghĩa; không viết hàng chục tests chỉ xác nhận constant getter trả chính constant đó.

### 5.3. Swift unit tương ứng

```swift
import XCTest

final class NoteSearchTests: XCTestCase {
    func testSearchReturnsN02AndN03() {
        let result = searchFixtureNotes(
            accountAFixture(),
            rawQuery: "họp"
        )
        XCTAssertEqual(result.map(\.id), ["N02", "N03"])
    }

    func testWhitespaceTitleIsRejected() {
        XCTAssertEqual(
            validateFixtureTitle(" \t\r\n "),
            .invalid(code: "TITLE_REQUIRED")
        )
    }
}
```

Các helper Swift được hiện thực theo cùng contract, không gọi Kotlin implementation để tính expected nếu đang kiểm hai implementations độc lập. Nếu dùng shared domain, chạy shared tests và thêm consumer mapping tests thay vì giả cả hai native surfaces đã được kiểm chỉ từ core.

### 5.4. Fake repository có behavior, không chỉ một giá trị trả về

```kotlin
class RecordingNoteRepository : NoteRepository {
    val savedBodies = mutableListOf<Pair<NoteKey, String>>()
    var saveResult: SaveResult = SaveResult.SavedLocally
    var syncResult: SyncResult = SyncResult.Pending
    var note: Note? = null

    override suspend fun find(key: NoteKey): Note? =
        note?.takeIf { it.key == key }

    override suspend fun saveBody(key: NoteKey, body: String): SaveResult {
        savedBodies += key to body
        return saveResult
    }

    override suspend fun synchronize(key: NoteKey): SyncResult = syncResult
}
```

SaveResult/SyncResult là types của app cần hoàn thiện. Fake giúp kiểm command dùng đúng NoteKey và input, nhưng không có disk transaction. Tên test/report phải phản ánh điều đó.

### 5.5. Test state phản ánh save failure

Một presentation model có state `Editing`, `Saving`, `SavedLocally` và `SaveFailed(code)`. Khi repository fail, body đang nhập phải còn và UI không nhận saved label.

```kotlin
@Test
fun saveFailureKeepsEditedBodyAndDoesNotClaimSaved() = runTest {
    val repository = RecordingNoteRepository().apply {
        saveResult = SaveResult.Failed("LOCAL_IO_ERROR")
    }
    val model = makeEditorModel(repository, backgroundScope)
    model.open(NoteKey("ACCOUNT-A", "N03"))
    model.changeBody("Marker SAVE-FAIL-01")
    model.save()
    runCurrent()

    assertEquals("Marker SAVE-FAIL-01", model.state.value.body)
    assertEquals(SaveStatus.Failed("LOCAL_IO_ERROR"), model.state.value.saveStatus)
}
```

Helpers/state types là skeleton. Test use case boundary qua public methods; không assert private method được gọi theo từng dòng nếu behavior không yêu cầu thứ tự đó. Interaction assertion có ích cho side effect như không gửi network khi validation fail, không cho mọi internal call.

### 5.6. Async test không dùng sleep thật

Inject dispatcher/clock phù hợp để unit test điều khiển công việc. Với coroutines, `runTest`/test scheduler hỗ trợ delay trong scope/dispatcher đã gắn; không tự điều khiển mọi executor/native callback ngoài nó.

```text
Arrange controlled repository
Start save, hold commit result
Assert Saving and no SavedLocally
Release repository result
Run scheduled work
Assert SavedLocally
```

Đây là test temporal có ý nghĩa: không chỉ final state mà cả feedback trước khi commit trả về. Khi fail, trace có barrier giúp tái lập; sleep 1 giây chỉ làm timing tình cờ khác đi.

### 5.7. Unit suite đầu tiên nên bắt được lỗi gì?

- Tìm “họp” trả thiếu một note cùng title.
- Open command dùng title/index nên mở nhầm N02.
- Validation fail vẫn gửi request.
- Save failure bị map thành SavedLocally.
- Response cũ ghi đè body mới trong state reducer.
- Callback của session A được áp sau generation đổi.

Seed một defect nhỏ trong nhánh test để kiểm suite thật sự fail, rồi bỏ defect trước khi nộp. Một suite luôn xanh ngay cả khi đổi expected-critical value có thể chưa đi qua code cần kiểm.

## 6. Integration tests: repository với store thật

### 6.1. Chọn store theo claim

DAO query logic có thể dùng in-memory store để nhanh. Claim dữ liệu tồn tại sau reopen cần file-backed temporary store. Claim atomicity cần transaction engine thật, không fake DAO trả Success.

Mỗi test dùng database/store URL riêng theo run ID và đóng mọi handles trước khi reopen/cleanup. Không dùng database app thật trên máy cá nhân hoặc xóa toàn bộ sandbox của một app khác để reset fixture.

### 6.2. Android Room fixture

```kotlin
@RunWith(AndroidJUnit4::class)
class NoteRepositoryDiskTest {
    private lateinit var database: FieldLogDatabase
    private lateinit var databaseName: String

    @Before
    fun setUp() {
        databaseName = "test-" + UUID.randomUUID() + ".db"
        database = Room.databaseBuilder(
            ApplicationProvider.getApplicationContext(),
            FieldLogDatabase::class.java,
            databaseName
        ).build()
    }

    @After
    fun tearDown() {
        database.close()
        ApplicationProvider.getApplicationContext<Context>()
            .deleteDatabase(databaseName)
    }
}
```

Đây là fixture outline, chưa có entities/DAOs/repository factories. Cleanup cần chạy cả khi test fail và không double-close handle đã chuyển ownership. Nếu database property đã close/replaced trong test, fixture phải quản lý lifecycle chính xác thay vì giữ một reference cũ.

### 6.3. Save/reopen assertion

```kotlin
@Test
fun savedBodySurvivesDatabaseReopen() = runTest {
    val key = NoteKey("ACCOUNT-A", "N03")
    seedFixture(database)
    val first = makeRepository(database)
    assertEquals(SaveResult.SavedLocally, first.saveBody(key, "Persist TEST-01"))

    database.close()
    database = reopenDatabase(databaseName)
    val restored = makeRepository(database).find(key)

    assertEquals("Persist TEST-01", restored?.body)
    assertEquals(SyncState.PENDING, restored?.syncState)
    assertEquals(1, pendingOperationsFor(database, key).size)
}
```

Không chỉ so body; pending operation/state cũng phải đúng nếu contract save bao gồm việc chuẩn bị sync. Reopen database trong cùng process chứng minh store round-trip, không tự chứng minh OS process restoration. Test relaunch/device là một tầng khác.

### 6.4. Transaction rollback

Inject failure trong transaction sau note update nhưng trước pending-operation insert. Test đọc lại store và kiểm không có note body mới thiếu pending work. Failure injector chỉ ở test implementation boundary, không thành API debug production.

```text
Before: N03 body=old, seq=4, no pending operation
Attempt save body=new
Fault: after note update, before operation insert
Expected after rollback:
  body=old, seq=4, pending count=0
  result=LOCAL_SAVE_FAILED
```

Nếu repository chọn journal/recovery protocol khác vì hai stores không chung transaction, expected có thể là recoverable state đã chốt, nhưng không là “saved” khi công việc còn có thể mất. Bài không yêu cầu viết schema migration history; dùng schema current fixture.

### 6.5. Account scope query

ACCOUNT-A/N01 và ACCOUNT-B/N01 đều tồn tại. Test find/update/delete với composite key và kiểm record của account kia giữ nguyên.

```kotlin
@Test
fun savingAccountAN01DoesNotChangeAccountBN01() = runTest {
    seedFixture(database)
    val repository = makeRepository(database)
    repository.saveBody(NoteKey("ACCOUNT-A", "N01"), "Only A changed")

    assertEquals(
        "Nội dung chỉ thuộc tài khoản B.",
        repository.find(NoteKey("ACCOUNT-B", "N01"))?.body
    )
}
```

Client partitioning không thay backend authorization. Test local isolation có giá trị riêng và phải có server contract test nếu app gửi account-scoped mutations.

### 6.6. iOS persistent store fixture

```swift
final class NoteStoreIntegrationTests: XCTestCase {
    private var temporaryRoot: URL!

    override func setUpWithError() throws {
        temporaryRoot = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(
            at: temporaryRoot,
            withIntermediateDirectories: true
        )
    }

    override func tearDownWithError() throws {
        try FileManager.default.removeItem(at: temporaryRoot)
    }

    func testSavedBodySurvivesReopen() async throws {
        let url = temporaryRoot.appendingPathComponent("notes.sqlite")
        let first = try makeDiskNoteStore(url: url)
        try await first.seed(fixture: .fieldLogV1)
        try await first.saveBody(accountID: "ACCOUNT-A", noteID: "N03", body: "Persist TEST-01")
        try await first.close()

        let reopened = try makeDiskNoteStore(url: url)
        defer { reopened.closeForTestCleanup() }
        let note = try await reopened.find(accountID: "ACCOUNT-A", noteID: "N03")
        XCTAssertEqual(note?.body, "Persist TEST-01")
        XCTAssertEqual(note?.syncState, .pending)
    }
}
```

Factories/close helpers phụ thuộc Core Data, SwiftData hoặc SQLite adapter người học dùng. Đóng contexts/connections và background tasks trước xóa directory, gồm SQLite sidecar files nếu có. Không kiểm durability bằng một in-memory store rồi đặt tên test `survivesRestart`.

### 6.7. Store API concurrency

Test hai saves có sequence hoặc serialize contract rõ. Nếu app cho edit mới trong lúc save cũ pending, kiểm final record là ý định mới theo policy, không callback tới sau tự ghi snapshot cũ.

Integration suite phải dùng concurrency model native thật: Room transactions/dispatchers, Core Data contexts hoặc actor/store adapter. Một lock trong test fake không chứng minh store actual an toàn. Test deterministic barriers trước, rồi stress nhỏ có trace nếu cần; không dùng random threads không lưu schedule làm bằng chứng duy nhất.

## 7. Integration với transport và server được điều khiển

### 7.1. Không gọi production backend trong suite tự động

Dùng server test cô lập hoặc scripted transport theo lớp cần kiểm. Client fake phù hợp unit state, nhưng test HTTP decoder/header/error mapping cần client thật nói chuyện với local/test server. Test backend production contract lại là một execution riêng được cấp môi trường phù hợp.

Mỗi run có namespace/receipt ledger riêng, không dùng account thật hoặc xoá dữ liệu chung của nhóm khác để reset. Server test phải có cách đọc số logical mutations nếu test cần chứng minh retry không tạo side effect lặp.

### 7.2. Script theo phase, không chỉ status code

```text
SUCCESS_200_WITH_CANONICAL_NOTE
VALIDATION_422_WITH_FIELD_ERRORS
AUTH_401
REVISION_CONFLICT_412
TIMEOUT_BEFORE_SERVER_RECEIVE
COMMIT_THEN_DROP_RESPONSE
HOLD_RESPONSE_UNTIL_TEST_RELEASES_BARRIER
MALFORMED_RESPONSE_BODY
```

Timeout trước receive và drop response sau commit khác nhau. Một fake luôn throw timeout trước send không kiểm được case server đã thành công mà client chưa biết. Bài tập trung test setup; implementation idempotency cần hợp đồng server rõ, không tự có vì header được đặt tên Idempotency-Key.

### 7.3. Request assertions

Kiểm method/path/schema, account scope từ credential/test session, operation ID, expected revision và semantic payload. Không so raw JSON key order nếu schema không yêu cầu, nhưng không sort array có ý nghĩa nghiệp vụ để test pass.

```kotlin
@Test
fun syncSendsNoteIdentityAndPreservesLocalBodyOnServerError() = runTest {
    val harness = makeHttpRepositoryHarness()
    harness.seed(accountAFixture())
    harness.server.enqueueValidationError(field = "body", code = "BODY_REJECTED")
    val key = NoteKey("ACCOUNT-A", "N03")
    harness.repository.saveBody(key, "Local marker NET-01")

    val result = harness.repository.synchronize(key)
    val request = harness.server.takeRecordedRequest()

    assertEquals("N03", request.noteId)
    assertEquals("ACCOUNT-A", request.authorizedAccountScope)
    assertEquals(SyncResult.Rejected("BODY_REJECTED"), result)
    assertEquals("Local marker NET-01", harness.repository.find(key)?.body)
}
```

Helpers cần hiện thực và đóng server/client/store trong teardown. Field error fixture phải phù hợp API contract thật; không dựa exception string chứa một từ để map thành code.

### 7.4. Lost ACK test

```text
Initial server revision: 7
Local save seals OP-TEST-1
Attempt 1: server commits revision 8, response dropped
Attempt 2: same OP-TEST-1 and same payload
Server returns stored canonical outcome
Expected: request attempts=2, logical mutations=1, local revision=8
```

Request count 2 không phải duplicate bug nếu contract cho retry. Mutation count và operation identity mới là oracle. Test đọc server ledger và local ACK state; UI label alone không đủ.

Nếu production server chưa có dedup/receipt contract, ghi BLOCKED hoặc scope chỉ client behavior. Không gọi một mocked receipt là bằng chứng backend thật đã atomic commit.

### 7.5. Hold response để kiểm edit và account race

Barrier cho test dừng response ở phase đã biết, sau đó gửi edit mới hoặc account switch rồi release. Nó tốt hơn sleep ngẫu nhiên vì người review đọc được thứ tự gây lỗi.

```text
start sync A/N03 under generation 12
wait until transport barrier reached
switch active session to B generation 13
release A response
assert B/N01 and B UI unchanged
```

Credential/account scope của request cũ không tự đổi sang B. Callback được fence trước local write/render. Nếu app reconcile A khi A đăng nhập lại, cần test policy đó riêng, không gán outcome A vào currentAccount.

### 7.6. Decoder và error-body boundaries

Thêm response malformed JSON, missing required field, unknown enum, empty body và integer lớn theo wire schema. HTTP success code với body không hợp lệ không được biến thành SYNCED mặc định.

Server error body có thể thiếu field hoặc dùng version mới; app cần safe fallback mà vẫn giữ local content/operation để xử lý. Test error taxonomy giúp UI không hiển thị “Lỗi mạng” cho mọi permission/auth/validation failure.

## 8. Android UI test: kiểm task bằng semantics

### 8.1. Gắn test tags vào control có ý nghĩa

```kotlin
@Composable
fun NoteEditor(
    state: EditorState,
    onBodyChanged: (String) -> Unit,
    onSave: () -> Unit
) {
    Column {
        Text(state.noteId, Modifier.testTag("editor-note-id"))
        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChanged,
            modifier = Modifier.testTag("editor-body"),
            label = { Text("Nội dung") }
        )
        Button(
            onClick = onSave,
            modifier = Modifier.testTag("save-note")
        ) { Text("Lưu ghi chú") }
        Text(
            text = localizedSaveStatus(state.saveStatus),
            modifier = Modifier.testTag("save-status")
        )
    }
}
```

TestTag hỗ trợ runner, không thay accessible label/role. Row list nên có identity theo note key hoặc một semantic identifier phù hợp; không dùng text “Họp nhóm” làm locator duy nhất.

### 8.2. Component test với state fixture

```kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun failureStateShowsRetryAndKeepsBody() {
    composeRule.setContent {
        NoteEditor(
            state = editorFixture(
                noteId = "N03",
                body = "Marker UI-FAIL-01",
                saveStatus = SaveStatus.Failed("LOCAL_IO_ERROR")
            ),
            onBodyChanged = {},
            onSave = {}
        )
    }
    composeRule.onNodeWithTag("editor-note-id").assertTextEquals("N03")
    composeRule.onNodeWithTag("editor-body").assertTextEquals("Marker UI-FAIL-01")
    composeRule.onNodeWithTag("save-status").assertTextContains("Chưa lưu")
}
```

Component test kiểm rendering/semantics state, không kiểm repository thật. Nếu UI có một Retry riêng, assert nó hiện và phát event đúng; skeleton trên dùng lại nút Save. Localized text assertion cần locale cố định hoặc stable state semantics kèm UI copy test riêng.

### 8.3. App task test

```kotlin
@RunWith(AndroidJUnit4::class)
class SaveNoteFlowTest {
    @get:Rule
    val rule = createAndroidComposeRule<TestHostActivity>()

    @Test
    fun userOpensN03AndSavesBodyOffline() {
        rule.onNodeWithTag("note-query").performTextInput("họp")
        rule.onNodeWithTag("note-row-N03").performClick()
        rule.onNodeWithTag("editor-note-id").assertTextEquals("N03")
        rule.onNodeWithTag("editor-body")
            .performTextReplacement("Marker UI-SAVE-01")
        rule.onNodeWithTag("save-note").performClick()

        waitForLocalCommit("ACCOUNT-A", "N03")
        rule.onNodeWithTag("save-status").assertTextContains("Đã lưu")
        assertPersistedBody("ACCOUNT-A", "N03", "Marker UI-SAVE-01")
    }
}
```

TestHostActivity/test composition phải được seed trước launch và offline profile rõ. `waitForLocalCommit`/`assertPersistedBody` là helpers app test cần triển khai bằng test-safe API; không gọi private production object tùy ý trong một test được quảng cáo là black-box.

Có thể tách UI app test dùng label/state chỉ và actual-store integration assertion ở suite riêng. Nếu kết hợp hooks, report phải ghi test có privileged observation; hook không được can thiệp write làm task dễ pass hơn app thật.

### 8.4. Compose synchronization có phạm vi

Compose test rule tự đồng bộ với UI/recomposition phù hợp, nhưng công việc ngoài Compose như database/network/background executor có thể cần idling resource hoặc wait condition rõ. `waitForIdle()` không tự chứng minh mọi request server đã hoàn tất. [Android — Synchronize Compose tests](https://developer.android.com/develop/ui/compose/testing/synchronization).

```kotlin
rule.waitUntil(timeoutMillis = 5_000) {
    commitProbe.hasCommitted("ACCOUNT-A", "N03")
}
```

5 giây là deadline bảo vệ test minh họa, không là SLO sản phẩm. Predicate chỉ đọc state thread-safe của probe; không chạy transaction blocking/UI mutation trong polling condition. Ưu tiên signal/idling resource khi công việc có lifecycle rõ, tránh busy-wait tự chế.

### 8.5. Espresso/legacy View integration

Nếu app dùng Views hoặc UI hỗn hợp, Espresso idling resource thông báo công việc async ảnh hưởng assertions. Register trước khi action và unregister sau test; counter increment/decrement phải cân bằng ở success/error/cancel. [Android — Espresso idling resources](https://developer.android.com/training/testing/espresso/idling-resource).

```text
begin local save -> busy count +1
transaction returns success/failure -> busy count -1 in finally
idle only when relevant work has finished
```

Không đếm một periodic worker vô hạn là busy mãi khiến mọi UI action chờ timeout. Idling định nghĩa theo công việc liên quan test, không phải toàn process không còn thread nào.

### 8.6. UI test không là performance benchmark

Automation assertions, debug hooks và idling có overhead. Dùng chúng để kiểm correctness/task behavior; startup/frame benchmark cần build/instrumentation/protocol riêng. Một UI test mất 8 giây gồm wait/retry không cho biết user-save latency chính xác.

Không tăng animation speed/tắt mọi behavior rồi dùng screenshot đó để kết luận release UI mượt. Nếu test config tắt animation để giảm noise, ghi config và vẫn có device UX checks phù hợp.

## 9. iOS UI test: app process, launch profile và accessibility identifiers

### 9.1. Identifiers trong SwiftUI

```swift
struct NoteEditorView: View {
    @ObservedObject var model: EditorModel

    var body: some View {
        VStack {
            Text(model.noteID)
                .accessibilityIdentifier("editor-note-id")
            TextEditor(text: $model.body)
                .accessibilityIdentifier("editor-body")
            Button("Lưu ghi chú") { model.save() }
                .accessibilityIdentifier("save-note")
            Text(model.saveStatusText)
                .accessibilityIdentifier("save-status")
        }
    }
}
```

Identifier là locator ổn định, không phải label người dùng. Với TextEditor/keyboard/accessibility tree, cách query cụ thể cần kiểm trên toolchain/OS mục tiêu; không dựa screenshot recorder sinh index dài làm contract lâu dài.

### 9.2. Launch profile

```swift
final class SaveNoteUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    func testOpenN03AndSaveOffline() throws {
        let app = XCUIApplication()
        app.launchArguments = [
            "--uitest",
            "--scenario", "save-offline",
            "--fixture", "fieldlog-v1",
            "--reset-test-store"
        ]
        app.launch()

        let query = app.searchFields["note-query"]
        XCTAssertTrue(query.waitForExistence(timeout: 5))
        query.tap()
        query.typeText("họp")
        app.buttons["note-row-N03"].tap()
        XCTAssertEqual(app.staticTexts["editor-note-id"].label, "N03")

        let body = app.textViews["editor-body"]
        replaceText(body, with: "Marker UI-SAVE-01")
        app.buttons["save-note"].tap()
        let saved = app.staticTexts["save-status"]
        waitForLabel(saved, toContain: "Đã lưu", timeout: 5)
    }
}
```

`replaceText` và `waitForLabel` là helpers cần hiện thực với deadline/assertion rõ. App phải parse allowlist launch profile trong test build; `--reset-test-store` không được xóa user data production. Không đưa password/API token vào launch arguments.

### 9.3. Chờ điều kiện, không sleep

`waitForExistence` chỉ chờ element tồn tại, không chứng minh text/state đã cập nhật hoặc element hittable. Với status thay đổi, dùng expectation/predicate phù hợp và assert kết quả timeout. Với button, kiểm nó có thể tương tác trên UI thật nếu đó là mục tiêu test.

```text
wait for editor ID -> assert N03
perform edit/save
wait for saved status condition
assert body still marker
optionally relaunch without reset -> assert persistent body
```

Không block main actor của app bằng semaphore từ một helper test nội bộ trong khi callback cần main actor để hoàn tất. UI runner và app là hai processes; synchronization cần qua UI/diagnostic channel được thiết kế, không giả chúng chia cùng object memory.

### 9.4. Relaunch không reset

Một test persistence UI có hai launches: launch đầu reset/seed, save marker; terminate/relaunch thứ hai **không** reset store. Nếu helper luôn thêm `--reset-test-store`, test vô tình xóa dữ liệu vừa lưu rồi có thể seed marker cứng làm pass giả.

Ghi exact termination action và process mới. Harness terminate/relaunch kiểm durable data qua relaunch, không tự chứng minh system-initiated memory-pressure restoration. Không dùng expected navigation route do OS không bảo đảm ở mọi cách kết thúc nếu contract chưa yêu cầu.

### 9.5. UI accessibility checks

Chạy một task bằng VoiceOver ngoài automation locator tests: tìm N03, sửa/lưu, đọc error và quay lại. Accessibility identifiers giúp test không đồng nghĩa role/label/focus order đúng.

Kiểm Dynamic Type, landscape và keyboard có che Save không. Một element tồn tại trong accessibility tree nhưng không reachable/useable vẫn có thể là blocker cho người dùng. Report automation PASS và accessibility task result riêng.

## 10. Thiết bị đại diện: chọn theo rủi ro và phạm vi hỗ trợ

### 10.1. Representative không có nghĩa đủ mọi thiết bị

Một matrix nhỏ cần đại diện cho boundary có khả năng làm app hỏng: minimum OS, current OS, màn hình nhỏ/lớn, tài nguyên thấp, keyboard/font scale, native capability và OEM khi behavior liên quan. Không chọn toàn flagship vì chúng chạy nhanh và có sẵn.

Support policy đến từ sản phẩm; lab ghi mã target và điền model/OS thật khi chạy. Không mặc định một phiên bản OS giả định là requirement của mọi app. Emulator/simulator hữu ích cho repeatability, physical device cần cho những claim phụ thuộc hardware, resource pressure và system behavior.

### 10.2. Matrix đề xuất

| Target code | Loại | Rationale | Suite ưu tiên |
| --- | --- | --- | --- |
| A-min | Android emulator minimum supported API | Compatibility/storage/query | Integration + core UI |
| A-current | Android emulator/current supported API | Toolchain/system behavior hiện tại | UI smoke + error flow |
| A-low | Android physical resource thấp trong audience | Memory/keyboard/lifecycle | Save/relaunch/long session |
| A-oem | Android physical OEM quan trọng nếu có | Background/permission khác biệt thực | Adapter/lifecycle |
| I-min | iOS simulator hoặc device minimum target | API/deployment compatibility | Unit/integration/UI |
| I-current | iOS current physical target | Keyboard/system UI/lifecycle | App UI + native flow |
| I-small | Màn hình iPhone nhỏ thuộc support | Layout/text/keyboard | Error/save accessibility |
| T-large | Tablet/foldable nếu support | Adaptive layout/multi-window | Search/detail/navigation |

Một model có thể đáp ứng nhiều target codes, nhưng report không tính nó như nhiều thiết bị độc lập. Nếu tablet ngoài support thì ghi N/A có rationale trước test; nếu support nhưng chưa có máy thì BLOCKED.

### 10.3. Ma trận case × device có chủ ý

Không chạy mọi unit vector trên mọi physical device chỉ để tăng số execution. Unit suite chủ yếu chạy host/runtime targets phù hợp. Store integration chạy boundary OS/engine; UI smoke chạy matrix rộng hơn; critical hardware/lifecycle/accessibility chạy physical targets có rủi ro.

```text
All changes:
  host unit + selected store integration + Android/iOS UI smoke

Nightly/RC:
  expanded OS/device matrix + relaunch/error/account flows

Capability change:
  affected native adapters + physical target scenarios
```

Lịch là ví dụ tổ chức, không đảm bảo release readiness. Một critical case fail không được đẩy sang nightly để PR xanh rồi bỏ qua trong release decision.

### 10.4. Cấu hình môi trường được cố định

Ghi locale, time zone, font scale, orientation, network script, permission state, battery/thermal khi liên quan và build profile. Test keyboard phải dùng configuration thực có trong support, không chỉ tắt keyboard để nút Save dễ bấm.

Cấu hình cần reset có scope: test store namespace, session fixture, transport script và permission policy. Không reset toàn thiết bị giữa mọi case nếu điều đó làm mất trạng thái cần kiểm, chẳng hạn relaunch hoặc permission-denied-return.

### 10.5. Device lab readiness

Trước suite, xác nhận device boot/unlocked, storage đủ, app/test artifact đúng, network tới isolated server hoạt động và OS update không đang chạy. Nếu preflight fail, báo infrastructure BLOCKED/INVALID_RUN, không ghi product test fail hoặc pass tùy tiện.

Đối với physical device dùng chung, lock/reserve target theo run để hai jobs không cài app hoặc thay permission cùng lúc. Một run bị job khác reset store không tạo bằng chứng hợp lệ về app durability.

## 11. Test data, isolation và teardown

### 11.1. Namespace theo test

```text
runId = RUN-2026-TEST-001
caseId = INT-SAVE-01
store namespace = runId/caseId/random-safe-token
account fixtures = ACCOUNT-A, ACCOUNT-B
server namespace = same logical run/case scope
```

ID minh họa không cần chứa email hoặc machine username. Database filenames/temporary URLs được tạo bằng API an toàn; không ghép input untrusted vào path rồi recursive delete. Teardown chỉ dọn vùng fixture đã được tạo cho test.

### 11.2. Seed deterministic

Seed qua repository/store fixture trước launch theo contract. UI test không nên gõ lại toàn bộ bốn notes trong setup cho mỗi case, vì đó là công việc chậm và dễ làm lỗi setup che lỗi subject.

Tuy nhiên, giữ một create-note UI flow để kiểm wiring tạo mới nếu thuộc scope. Seed nhanh không thay test feature. Ghi digest/version fixture và assert count/IDs trước action để phát hiện reset/loader sai.

### 11.3. Reset được kiểm bằng assertion

```text
Before test:
  account A note IDs = [N01,N02,N03]
  account B note IDs = [N01]
  pending operations = 0
  server receipts = 0
  active session generation = expected fixture
```

Nếu baseline không đúng, dừng case là invalid setup. Không tiếp tục rồi sửa expected theo số rows còn sót từ lần trước. Chạy tests theo thứ tự đảo hoặc randomized order có seed để tìm dependency ẩn, lưu thứ tự khi fail.

### 11.4. Teardown ở success, fail và cancellation

Đóng store/client/server, hủy coroutine/tasks/subscriptions thuộc fixture, unregister idling resources và xóa temporary namespace sau khi resource đã release. Cleanup failure được ghi riêng cùng primary failure, không che diff gốc.

Một `@After` chạy không có nghĩa mọi background callback đã hết. Fixture cần await cleanup completion hoặc fence generation trước khi case sau bắt đầu. Nếu không thể đảm bảo, dùng process isolation/sharding phù hợp và ghi giới hạn.

### 11.5. Test observer không sửa subject

Probe ghi local commit/request count cần read-only, thread-safe và không làm UI behavior dễ hơn. Không cho `waitForLocalCommit()` tự gọi save lần nữa hoặc force state thành saved khi timeout.

Instrumentation có thể đổi schedule hoặc tạo overhead. Với race nghiêm trọng, dùng controlled barriers ở test layer và thêm release-like integration/device verification. Không dùng full debug logging làm bằng chứng performance đại diện.

## 12. Synchronization, timeout và test ổn định

### 12.1. Ba loại clock

- Virtual clock cho unit policy/coroutine được inject.
- UI test clock/idling cho rendering và work được framework biết.
- Monotonic real clock cho deadlines/instrumented async ngoài virtual scheduler.

Không dùng advanceTimeBy của unit scheduler để kết luận network/native callback thật đã hoàn tất. Không dùng wall-clock từ server trừ device clock để suy chính xác latency nếu chưa có clock synchronization.

### 12.2. Deadline của test và timeout sản phẩm

Test deadline ngăn suite treo; timeout sản phẩm là behavior user/network policy. Hai giá trị có thể khác nhau. Ví dụ transport timeout fixture 1 giây virtual, UI test deadline 5 giây real cho setup/render; đừng ghi product SLA 5 giây chỉ vì helper dùng số đó.

Nếu deadline hết, report phase đang chờ và evidence partial. “Element not found” cần đi kèm screen/tree/status/server/store checkpoint để biết app chưa launch, locator sai, network pending hay UI fail.

### 12.3. Chờ điều kiện có ý nghĩa

```text
Bad:
  sleep(3000)
  assert saved label

Better:
  trigger save
  await authoritative commit/result signal
  wait for UI status render
  assert body/key and persisted state
```

Một wait loop cũng cần interval/deadline và predicate nhẹ. Idling/expectation tốt hơn khi có signal rõ, nhưng đừng làm tất cả long-lived streams thành busy vô hạn. Quiescence được định nghĩa theo task đang kiểm.

### 12.4. Rerun policy

Fail rồi rerun pass phải giữ cả hai executions. Rerun giúp tìm infrastructure/flake/product race, không xóa fail history. Test account leakage hoặc data loss fail hợp lệ là blocker dù lần sau xanh.

Quarantine chỉ áp theo policy có owner, defect, expiry và phạm vi; không tự bỏ hard gate để tăng pass rate. Nếu infrastructure fail trước khi subject được chạy, đánh INVALID_RUN/BLOCKED, không count như product regression đã xác minh.

### 12.5. Flake triage

| Dấu hiệu | Điều tra trước | Không sửa vội bằng |
| --- | --- | --- |
| Fail khi chạy cả suite | Fixture isolation/teardown/order | Tăng mọi timeout |
| Fail trên device chậm | Missing async sync/UI not hittable | Sleep rất dài |
| Element có text trùng | Locator theo ID/semantics | Tap tọa độ cố định |
| Callback sau account switch | Product scope fence | Rerun tới khi pass |
| Database locked | Handle/task cleanup | Xóa database đang mở |
| Server không tới barrier | Script/client route/config | Bỏ assertion fault hit |
| Zero tests discovered | Test plan/source set/count | Gọi exit 0 là PASS |

### 12.6. Test suite cần negative controls

Tạm làm validator chấp nhận title whitespace, map save error thành success, đổi N03 lookup sang title hoặc để callback A vào B trong fixture mutation. Những tests tương ứng phải fail đúng reason.

Đây là kiểm chất lượng suite có giá trị hơn việc chỉ báo coverage lines cao. Không cần để defects tồn tại trong branch nộp; lưu kế hoạch/observed negative-control run nếu thực thi và restore implementation đúng sau đó.

## 13. Lifecycle và system UI ở mức kiểm thử dự án

### 13.1. Activity/page recreation

Android ActivityScenario recreation test kiểm một boundary cụ thể; rotation sensor/window resize là device behavior khác. iOS view layout/scene transition không có mapping một-một với Activity recreate.

Portable assertions là note ID/body/save state đúng và không duplicate action. Ghi exact action, page/model instance changes nếu instrumented, process identity và recovery source. Không gộp mọi trường hợp dưới tên “restart test”.

### 13.2. Process relaunch

Save marker, đợi local commit, terminate/relaunch qua harness phù hợp và đọc lại. Launch thứ hai không reset fixture. Kiểm body, account key và pending operation, không chỉ màn hình Home xuất hiện.

Harness terminate/force-stop/user force-quit khác system-initiated process death. Test persistence deterministic có giá trị nhưng không được đổi tên thành memory-pressure proof. Nếu exploratory condition OS không xảy ra, ghi NOT_REPRODUCED.

### 13.3. Permission/system sheet

Một UI smoke có thể mở system picker/share hoặc permission flow rồi cancel/deny, kiểm note/query/selection còn. Platform driver thao tác nút/Back tương ứng; không đòi pixel-identical dialog.

Fake permission gateway kiểm reducer đầy đủ, device run kiểm OS integration. Nếu chỉ fake Unsupported, report SIMULATED. Không gọi camera/hardware PASS vì một dialog fake xuất hiện.

### 13.4. Accessibility task execution

Chọn task cụ thể: tìm N03, mở đúng note, nhận lỗi title, sửa/lưu và đọc status. Dùng TalkBack/VoiceOver thật trên target, font lớn và keyboard context phù hợp.

Record task completion, blocker, focus/announcement và environment. Không đếm accessibility identifiers như bằng chứng accessible; chúng là locator của automation, không tự cung cấp label/role/state đủ cho người dùng.

### 13.5. Resource baseline

Nếu screen đăng ký listener/observer, test repeated open/close kiểm active count không tích lũy ngoài policy. Memory không cần giảm tức thì về đúng byte baseline vì allocator/runtime cache; cần retained objects/resource lifetime có thể giải thích.

Không viết profiler benchmark dài trong lab setup chỉ để có nhiều output. Chọn resource checks đúng scope, link tới việc suite có teardown sạch và không làm case sau nhiễm state.

## 14. Cách chạy và tổ chức CI

### 14.1. Android commands có target rõ

```powershell
# Ví dụ trong Android project có module app, chưa chạy trong bài.
.\gradlew.bat :app:testDebugUnitTest
.\gradlew.bat :app:connectedDebugAndroidTest
```

Task names phụ thuộc modules/build variants. Local unit task không cần device; connected instrumented task cần target được chọn và runner đúng. Nếu nhiều devices đang kết nối, job phải chỉ định/reserve target theo công cụ orchestration của nhóm, không để kết quả trộn mà report chỉ có một device name.

Không coi command exit 0 là đủ: kiểm test discovery/count, skipped/failed, report artifact và target identity. Một task UP-TO-DATE với report cũ cần cache policy/evidence rõ, không giả là execution mới.

### 14.2. iOS command outline

```bash
# Ví dụ, cần thay scheme/destination/test plan theo project thật.
xcodebuild test \
  -scheme FieldLog \
  -testPlan FieldLogRegression \
  -destination 'platform=iOS Simulator,name=TEST_SIMULATOR_NAME' \
  -resultBundlePath TestResults/FieldLogRun.xcresult
```

Scheme/test plan phải được share/configure để CI discover đúng targets. Destination model/OS cần pin phù hợp runner; placeholder không phải tên thiết bị thật. Result bundle path phải unique theo run hoặc được quản lý tránh overwrite history.

Physical device execution cần provisioning/signing/device access hợp lệ. Thiếu môi trường là BLOCKED, không sửa expected iOS thành N/A nếu iOS nằm trong yêu cầu bài.

### 14.3. Pipeline lanes

```mermaid
flowchart TD
    C[Clean checkout + pinned dependencies] --> P[Preflight + fixture schema]
    P --> U[Android/iOS unit suites]
    U --> I[Actual store + transport integration]
    I --> A[Android UI smoke on selected targets]
    I --> S[iOS UI smoke on selected targets]
    A --> E[Expanded representative-device jobs]
    S --> E
    E --> R[Collect raw results + evidence + coverage]
    R --> G[Gate decision]
```

Unit/integration feedback nhanh giúp tránh dùng device minutes cho lỗi validator đơn giản. Nhưng UI smoke vẫn cần chạy sau wiring changes. Nếu test bị skip vì target không boot, report giữ missing coverage thay vì gate xanh do unit pass.

### 14.4. Sharding và parallelism

Có thể chia suite theo test class/case hoặc device cohort để giảm wall time. Mỗi shard cần store/server namespace riêng, deterministic fixture và report case IDs; không chia một scenario stateful qua hai shards nếu chưa có protocol.

Parallel jobs không được cài/xóa app trên cùng physical device hoặc dùng chung backend receipt namespace. Nếu iOS simulator clones/Android managed devices được orchestration tạo, ghi clone/run identity và cleanup policy.

### 14.5. Cache và reproducibility

Cache dependency/build có thể tăng tốc nhưng subject artifact phải trỏ đúng source/configuration. Test report cần build/test bundle identity, không chỉ branch name. Nếu cache khiến test không thực thi, report phải phân biệt reused result với execution mới.

Không commit raw test credentials hoặc signing material để CI “dễ chạy”. Test server tokens có scope/thời hạn phù hợp và không xuất hiện trong launch args public/log. Fixture dữ liệu tổng hợp là đủ cho bài này.

### 14.6. Fail-fast có giới hạn

Có thể dừng dependent expensive lanes khi unit build/test fail, nhưng giữ trạng thái lanes chưa chạy là NOT_RUN/BLOCKED_BY_DEPENDENCY. Đừng báo toàn matrix PASS vì một job đầu fail-fast khiến không còn failure entries ở jobs sau.

Trên RC, cần required target coverage đã chốt. Một test fail valid cần defect/triage; infrastructure failure cần rerun hợp lệ hoặc report blocked. Không retry vô hạn device job cho tới khi chỉ còn một lần xanh.

## 15. Ma trận 36 ca kiểm thử thiết lập test

Các mã **TST-01…TST-36** là test designs, chưa được thực thi. Chúng kiểm cả feature fixture lẫn chất lượng setup để tránh suite xanh giả. Một case có thể cần nhiều platform/device executions.

### 15.1. Unit và test composition (TST-01…TST-09)

| Mã | Case | Expected evidence |
| --- | --- | --- |
| TST-01 | Search “họp” | Exact IDs N02/N03 |
| TST-02 | Title whitespace | TITLE_REQUIRED, không side effect |
| TST-03 | Open title trùng | Selected N03/body N03 |
| TST-04 | Save held trước result | Saving, chưa SavedLocally |
| TST-05 | Save failure | Body giữ, error code đúng |
| TST-06 | Validation fail | Repository/network request count 0 |
| TST-07 | Callback stale generation | Không update active scope |
| TST-08 | Fake/data reset | Baseline IDs/count đúng mỗi case |
| TST-09 | Seeded defect negative control | Suite fail đúng assertion |

### 15.2. Integration boundaries (TST-10…TST-18)

| Mã | Case | Expected evidence |
| --- | --- | --- |
| TST-10 | Disk save/reopen | Body marker + pending work còn |
| TST-11 | Transaction fault | Không partial saved row/queue |
| TST-12 | Account A/N01 update | B/N01 giữ nguyên |
| TST-13 | Concurrent saves | Sequence/order theo contract |
| TST-14 | HTTP request mapping | ID/scope/payload/revision đúng |
| TST-15 | Validation/auth response | Stable domain error, local body giữ |
| TST-16 | Commit-then-drop response | 2 attempts, 1 logical mutation |
| TST-17 | Malformed success body | Không false synced |
| TST-18 | Response sau account switch | Không cross-account write |

### 15.3. UI và device task (TST-19…TST-27)

| Mã | Case | Expected evidence |
| --- | --- | --- |
| TST-19 | Android search/open/save | UI ID/body/status đúng |
| TST-20 | iOS search/open/save | UI ID/body/status đúng |
| TST-21 | Error UI render/retry | Người dùng thấy và thử lại được |
| TST-22 | Relaunch không reset | Marker đã save đọc lại |
| TST-23 | Rotation/resize | State theo contract, không duplicate action |
| TST-24 | Keyboard/font lớn | Save/error path thao tác được |
| TST-25 | Permission/system sheet cancel | Note/query/selection giữ |
| TST-26 | TalkBack/VoiceOver | Task hoàn tất, focus/announcement đúng |
| TST-27 | Repeated open/close | Observer/resource baseline không tăng sai |

### 15.4. Harness, CI và report (TST-28…TST-36)

| Mã | Case | Expected evidence |
| --- | --- | --- |
| TST-28 | Zero tests discovered | Gate fail/incomplete, không exit-0 PASS |
| TST-29 | Missing iOS target | Pair/matrix INCOMPLETE |
| TST-30 | Wrong fixture version | Preflight invalid run |
| TST-31 | Device không ready | Infrastructure BLOCKED |
| TST-32 | Teardown callback còn chờ | Cleanup/fence phát hiện, case sau không nhiễm |
| TST-33 | Shards trùng namespace | Isolation guard/test phát hiện |
| TST-34 | Fail rồi rerun pass | Giữ cả execution, triage owner |
| TST-35 | Test hooks trong release profile | Build/config gate phát hiện |
| TST-36 | Artifact/report identity | Commit/build/device/test selection truy được |

### 15.5. Coverage plan theo layer

TST-01…09 chạy nhanh trên host/runtime phù hợp. TST-10…18 dùng actual store/HTTP client theo composition, có instrumented targets khi cần. TST-19…27 chạy UI/device; fake UI component không tự thay app task. TST-28…36 là harness/CI negative controls và review checks.

Không cộng 36 designs thành 36 executions đã PASS. Report cần planned, executed, PASS, FAIL, BLOCKED, NOT_RUN và N/A có rationale; một case chạy trên Android+iOS là hai executions với identity riêng.

## 16. Evidence report và gate của lab

### 16.1. Một test record

```text
TEST ID / RUN ID:
LAYER: UNIT / INTEGRATION / UI / DEVICE / HARNESS
SUBJECT / REAL DEPENDENCIES / FAKES:
SOURCE COMMIT / APP AND TEST BUILD:
DEVICE / OS / RUNNER:
FIXTURE VERSION / INITIAL STATE:
ACTION / FAULT BARRIER HIT:
EXPECTED:
OBSERVED:
AUTHORITATIVE ASSERTIONS:
SCREENSHOT / TREE / LOG / STORE / SERVER REFERENCES:
RESULT: PASS / FAIL / BLOCKED / NOT_RUN / INVALID_RUN / NOT_REPRODUCED
DEFECT / OWNER / LIMITATION:
```

“Authoritative” nghĩa nguồn phù hợp claim: store reopen cho durability, server receipt/mutation ledger cho duplicate effect, UI tree/task cho interaction. Một log app tự viết `success=true` không thể làm authority cho mọi assertion.

### 16.2. Báo cáo tổng hợp fixture

Giả định riêng để luyện đọc report: planned 30 executions, 25 PASS, 2 FAIL, 2 BLOCKED, 1 NOT_RUN. Đây không phải kết quả bộ TST thật.

```text
Executed = PASS + FAIL = 27
Execution coverage = 27/30 = 90%
Pass among executed = 25/27 ≈ 92.59%
Pass among planned = 25/30 ≈ 83.33%
```

BLOCKED/NOT_RUN không là executed. Nếu một FAIL là cross-account write hoặc mất dữ liệu đã báo saved, không lấy 92,59% để cho lab/release đạt. Nếu 2 blocked là critical iOS device checks, scope vẫn incomplete.

### 16.3. Gate tiêu chuẩn của bài

Lab đạt khi cả ba tầng được thiết lập/chạy đúng scope, required cases có evidence, không còn hard invariant fail và report trung thực về limitations. Đây là tiêu chí học tập, không tự chứng nhận production release.

Hard invariants gồm đúng note/account ID, không false saved/synced, không mất body đã commit và không duplicate logical mutation trong contract retry. UI critical task/accessibility còn blocked thì cần hoàn thành coverage trước khi tuyên bố mục tiêu thiết bị đại diện đã đáp ứng.

### 16.4. Defect report có repro nhỏ

Một defect nên ghi case, exact fixture, build/device, expected/observed, barrier/phase và evidence. Sau triage, thêm regression test ở tầng thấp nhất bắt được nguyên nhân, giữ app UI smoke để kiểm wiring.

Ví dụ lỗi Save bị keyboard che cần UI/layout regression trên target; thêm 20 validator tests không sửa coverage đó. Lỗi Room transaction cần store integration; screenshot mới không chứng minh rollback.

## 17. Bài tập A–H: thiết kế đúng tầng và đọc kết quả

Các nhánh độc lập, dùng dữ liệu tổng hợp. Mỗi bài nộp subject, dependency thật/fake, oracle, target và evidence cần có trước khi xem phần tự đối chiếu.

### 17.1. Bài A — Unit test hay integration test?

Một test gọi repository thật nhưng DAO là mock luôn trả note vừa save. Nó đóng/mở lại repository object rồi assert body đúng, tên test `survivesProcessDeath`. Hãy phân loại claim thực sự đã kiểm và thiết kế test thay thế cho persistent reopen. Cần gì thêm để kiểm process relaunch?

### 17.2. Bài B — Hai hàng cùng tên

UI test tìm `onNodeWithText("Họp nhóm")`, bấm match đầu tiên và assert detail title “Họp nhóm”. Feature requirement là mở N03. Hãy chỉ ra false pass, locator/assertion mới và unit test hỗ trợ ở layer command.

### 17.3. Bài C — Sleep làm suite xanh tạm thời

Sau Save, test sleep 2 giây rồi assert “Đã lưu”. CI device chậm đôi lúc fail nên nhóm tăng lên 10 giây. Hãy thiết kế synchronization theo commit/result/UI render và phân biệt deadline test với timeout sản phẩm. Khi nào cần idling resource?

### 17.4. Bài D — Relaunch tự reset

XCUITest launch lần đầu với `--reset-test-store`, lưu marker, terminate, gọi helper `launchApp()` lần hai. Helper luôn thêm reset/seed. Seed vô tình chứa marker giống expected nên test pass. Hãy sửa launch profiles và thêm setup assertion để bắt lỗi harness.

### 17.5. Bài E — Rerun che account race

Android pass, iOS fail TST-18 một lần vì response A ghi vào B, rerun pass. CI chỉ giữ lần cuối và báo 100%. Hãy viết report policy, triage sequence và gate decision. Có thể quarantine case này như một flaky cosmetic test không?

### 17.6. Bài F — Device matrix toàn máy mạnh

Nhóm hỗ trợ Android/iOS cũ và màn hình nhỏ nhưng chỉ chạy emulator mới + iPhone flagship. Unit coverage 94%. Hãy chọn thêm targets có rationale và xác định claim chưa được chứng minh. Nếu chưa có physical device, trạng thái nào đúng?

### 17.7. Bài G — Đếm results

Một execution plan độc lập có 40 entries: 31 PASS, 3 FAIL, 4 BLOCKED và 2 NOT_RUN. Tính executed, execution coverage, pass among executed và pass among planned. Nếu một FAIL là data loss sau false saved, tỷ lệ tổng có thể bù không?

### 17.8. Bài H — Zero tests trên iOS

iOS scheme không share test target; `xcodebuild` job không chạy case dự kiến, wrapper script chỉ nhìn exit code và báo PASS. Android chạy đủ 36 TST designs được chọn. Thiết kế expected-case handshake và result status; build success khác test discovery/execution thế nào?

## 18. Phần tự đối chiếu

### 18.1. Bài A

Test mới chỉ kiểm repository control flow/mapping qua mock DAO, không có storage durability hay process death. Dùng file-backed actual store, save marker, đóng mọi handle và reopen cùng location, assert body/key/pending work.

Process relaunch cần app/test orchestration ngoài subject process, launch thứ hai không reset và evidence process mới. Ghi loại termination đúng; không gọi deterministic harness terminate là system memory pressure. Mỗi tầng có claim riêng, không cần bỏ unit test hữu ích nhưng phải đổi tên/report đúng.

### 18.2. Bài B

Title trùng làm test có thể mở N02 mà vẫn pass. Locator dùng `note-row-N03` hoặc identity semantics phù hợp, detail assert ID N03 và body “Ghi quyết định của ca chiều.”. Query assertion kiểm exact IDs N02/N03, không chỉ count 2.

Unit test command kiểm nó gọi repository bằng NoteKey(ACCOUNT-A,N03), không lookup theo first title. UI test giữ một flow để xác minh locator/binding/command wiring thật.

### 18.3. Bài C

Giữ barrier/probe cho local commit, await result/idling liên quan và chờ UI status condition có deadline. Compose synchronization chỉ quản phần UI/work được đăng ký; database/network ngoài nó có thể cần idling/explicit condition.

Deadline 5 hoặc 10 giây là test protection theo môi trường đã chốt, không thành product SLA. Nếu test fail vì label xuất hiện trước commit thì tăng sleep chỉ che temporal bug; cần assert không SavedLocally khi result còn held.

### 18.4. Bài D

Có profile reset-seed cho launch đầu và preserve-store cho relaunch. Seed baseline chứa body gốc khác marker; assert baseline trước edit và marker chỉ xuất hiện sau save. Ghi launch args/evidence để thấy reset flag không còn ở lần hai.

Helper test không được tự tạo expected output. Một negative control bỏ save hoặc force save fail phải khiến relaunch-marker test fail, chứng minh seed không làm pass giả.

### 18.5. Bài E

Giữ fail và rerun pass với run IDs/build/device/schedule. Cross-account write là hard invariant fail nếu execution hợp lệ, gate chưa đạt. Triage corpus/setup, fault/barrier hit, scope generation và actual store/UI observations rồi tạo deterministic regression.

Không quarantine như cosmetic flake. Nếu harness sai thì ghi INVALID_RUN với bằng chứng, sửa harness và chạy lại; không dùng một rerun xanh làm chứng cứ fail trước không tồn tại.

### 18.6. Bài F

Thêm minimum OS/API, Android resource thấp/OEM quan trọng, iPhone màn hình nhỏ/minimum target và tablet nếu support. Unit line coverage không chứng minh keyboard/font-scale/lifecycle/hardware behavior.

Thiếu physical target cho critical claim là BLOCKED, phần chưa chạy NOT_RUN theo kế hoạch. Emulator/simulator pass vẫn được giữ đúng scope, không suy thành physical-device PASS. Không sửa support policy sau kết quả chỉ để coverage trông đủ.

### 18.7. Bài G

Executed=31+3=34. Execution coverage=34/40=85%. Pass among executed=31/34≈91,18%. Pass among planned=31/40=77,5%. BLOCKED/NOT_RUN không được tính executed.

Data loss/false saved FAIL không được bù bằng tỷ lệ. Báo missing critical coverage và defect riêng. Các phép tính thuộc nhánh này, không cộng với fixture planned 30 ở phần report.

### 18.8. Bài H

Job xuất expected/discovered/executed case IDs, target/scheme/test plan, skipped results và report path. Gate kiểm set/count/digest trước failure count. Zero/missing tests là INCOMPLETE/INVALID_RUN, không PASS.

Build success chỉ chứng minh compile/package trong scope đó. Test target có thể chưa discover hoặc chưa chạy. Android đủ cases không thay iOS target; aggregate report giữ hai platform statuses riêng.

## 19. Milestones và bộ nộp dự án

### 19.1. M0 — Contract và fixture

Chốt use case, NoteKey, validation/search policy, saved/synced meanings và fixture version. Nộp requirement-to-test map và device support assumptions. Exit: expected có thể đọc độc lập từ code đang kiểm, không chỉ “giống hiện tại”.

### 19.2. M1 — Unit feedback loop

Tạo test targets/source sets, pin dependencies, chạy search/validation/state failure và negative controls. Exit: một seeded bug làm test fail đúng reason, suite không phụ thuộc device/network thật cho logic thuần.

### 19.3. M2 — Actual integration

Thiết lập disk store fixture, transaction fault, account isolation và scripted HTTP client/server. Exit: reopen/rollback/error mapping/ACK loss có authoritative evidence, teardown đóng sạch.

### 19.4. M3 — UI task automation

Gắn stable locators, tạo allowlist test launch profiles, dùng synchronization đúng boundary và chạy search/open N03/save/error/relaunch trên Android/iOS. Exit: UI assertions không pass nhờ seed expected hoặc title trùng.

### 19.5. M4 — Representative device coverage

Reserve/configure targets theo matrix, chạy font/keyboard/lifecycle/accessibility/system UI cases. Exit: environment/observed result rõ cho từng target, các limitation không được nâng thành PASS.

### 19.6. M5 — CI và evidence

Tạo lanes, sharding/isolation, raw reports, case-count handshake và gate policy. Exit: source/build/test/device/fixture nối được tới một report; fail/rerun history giữ nguyên và missing coverage nhìn thấy.

### 19.7. Deliverables

1. Test strategy và requirement-to-layer mapping.
2. Fixture builder/reset/preserve profiles.
3. Android/iOS unit suites và test configuration.
4. Disk-store/transport integration fixtures với teardown.
5. Compose/XCUIAutomation task suites, stable locators và async synchronization.
6. Device matrix có rationale, support scope và execution status.
7. Ma trận TST-01…TST-36 được điền observed results khi chạy.
8. Reports/logs/store/server evidence đã scrub.
9. Flake/defect ledger, negative controls và known limitations.
10. Demo từ clean test environment đến aggregate gate report.

### 19.8. Rubric

| Tiêu chí | Trọng số | Evidence |
| --- | ---: | --- |
| Unit design/behavior oracle | 20% | Search/validation/state/error tests có ý nghĩa |
| Integration correctness | 25% | Actual store/client, fault/reopen/isolation |
| UI automation/synchronization | 25% | Task qua app, locators, async conditions |
| Representative device coverage | 15% | Matrix rationale và runs đúng target |
| CI/evidence/triage | 15% | Case counts, identities, raw results, honest limits |

Hard gates của bài: không false saved/synced, không cross-account write, không mất dữ liệu đã commit trong scope kiểm, không duplicate logical effect theo retry contract và không báo PASS khi tests/targets bắt buộc chưa chạy. Điểm coverage lines hoặc số lượng tests không bù hard gate fail.

## 20. Checklist hoàn thiện và giới hạn kết luận

### 20.1. Trước lần chạy đầu

- [ ] Unit/integration/UI test targets được discover đúng.
- [ ] Dependencies/toolchain và test selection được pin/ghi rõ.
- [ ] Fixture có exact IDs/body và baseline khác marker cần save.
- [ ] Test composition chỉ có trong profile được phép.
- [ ] Actual store/transport dùng đúng namespace test.
- [ ] Clock/ID/session/async barriers điều khiển được nơi cần.
- [ ] Locators phân biệt title trùng và không dựa row index.
- [ ] Device ready/preflight và support rationale đã có.

### 20.2. Sau mỗi execution

- [ ] Đọc discovered/executed/skipped/fail counts, không chỉ exit code.
- [ ] Expected/observed tách rõ và evidence đúng claim.
- [ ] Store/client/server/subscriptions/idling được cleanup.
- [ ] Fail/rerun history không bị ghi đè.
- [ ] Missing platform/device cases giữ BLOCKED/NOT_RUN.
- [ ] Logs/screenshots không chứa secrets hoặc dữ liệu thật.
- [ ] Defect có repro nhỏ và regression layer phù hợp.

### 20.3. Điều bộ test này chưa chứng minh

Một lab có unit, integration và UI pass trên matrix đã chọn vẫn chưa chứng minh mọi OS/OEM, mọi dữ liệu lớn, mọi migration hoặc production backend luôn đúng. Coverage có phạm vi; device đại diện giúp giảm rủi ro chứ không biến thành đảm bảo tuyệt đối.

Bài không dùng test duration để xếp hạng framework, không suy memory/performance từ emulator và không coi UI automation thay cho usability/accessibility study toàn sản phẩm. Khi requirement/capability mới xuất hiện, cập nhật test strategy, device risks và oracle trước khi tăng số tests.

Các snippets, **36 ca TST**, các report số liệu và **8 bài tập A–H** trong tài liệu là thiết kế học tập, chưa được build/chạy trên SDK, thiết bị hoặc CI thật. Người học phải hoàn thiện helpers/project configuration, chạy từng target và lưu observed evidence trước khi tuyên bố lab hoàn tất. Content QA chuyên môn thuộc bước tiếp theo của quy trình.

Một thiết lập test tốt tạo phản hồi nhanh ở logic thuần, dùng integration để kiểm boundary thật và giữ UI/device tests cho những task người dùng cần hoàn thành. Khi lỗi xảy ra, suite phải giúp trả lời **hỏng ở đâu, trên build/thiết bị nào, dữ liệu nào và bằng chứng nào xác nhận**, để nhóm sửa đúng vấn đề thay vì chỉ chạy lại đến khi có màu xanh.
