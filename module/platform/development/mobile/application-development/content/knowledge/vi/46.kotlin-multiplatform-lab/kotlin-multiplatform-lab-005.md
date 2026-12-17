# Chạy cùng bộ ca kiểm thử trong commonTest và kiểm tra tích hợp trên cả hai nền tảng

Kotlin Multiplatform (KMP) cho phép chia sẻ logic giữa Android và iOS, nhưng chia sẻ source code không tự chứng minh rằng logic đó hoạt động giống nhau trên hai nền tảng. Một test trong commonTest chỉ có giá trị đối với target mà test đã được compile và thực thi. Muốn có bằng chứng đáng tin cậy, nhóm cần chạy cùng contract/test suite trên Android và iOS, sau đó bổ sung platform integration tests để kiểm tra những phần phụ thuộc SDK, lifecycle, storage, networking, permission và native interop.

Bài thuộc chương **Kotlin Multiplatform thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Chạy cùng bộ ca kiểm thử trong commonTest và kiểm tra tích hợp trên cả hai nền tảng”**.

> **Nguyên tắc:** một test suite chung phải được compile và chạy trên từng target cần hỗ trợ; commonTest xác minh hành vi portable; platform tests xác minh adapter và native integration; device tests xác minh hành vi thực tế của OS/hardware; CI lưu evidence riêng cho Android và iOS.

Các module, package, IDs, dữ liệu và tên fixture trong bài là **ví dụ tổng hợp**. Code snippets và Gradle configuration minh họa cấu trúc, chưa được build hoặc chạy trong repository này. Tên source set/task có thể thay đổi theo Kotlin Gradle Plugin, Android Gradle Plugin, cấu hình target và template dự án; luôn kiểm tra task/source sets thực tế của project trước khi sao chép.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt commonTest, platform unit tests, integration tests, instrumented tests và UI tests.
2. Giải thích cách commonTest được compile/chạy cho các target KMP khác nhau.
3. Thiết kế test suite portable không phụ thuộc Android SDK, UIKit hoặc filesystem cụ thể.
4. Inject clock, dispatcher, storage, HTTP client, UUID và platform capability để test deterministic.
5. Dùng kotlin.test và kotlinx-coroutines-test trong shared tests.
6. Tổ chức source sets cho Android, iOS simulator và iOS device.
7. Viết contract tests dùng chung cho repository, API client, serializer và platform adapters.
8. Kiểm thử native integration riêng trên Android và iOS.
9. Phân biệt test chạy trên JVM, Kotlin/Native simulator và XCTest app host.
10. Xây dựng CI matrix bảo đảm cả hai nền tảng đều có evidence.
11. Chẩn đoán flaky tests, environment drift, concurrency và test isolation.
12. Đọc test reports, phân tích coverage/limitations và quyết định release gate.

## 2. Kiến trúc kiểm thử trong Kotlin Multiplatform

### 2.1. Chia sẻ implementation không có nghĩa chia sẻ runtime

Trong KMP, commonMain chứa code portable. Android và iOS compile code đó thành artifacts cho runtime/target tương ứng. commonTest chứa test source portable; cùng một test source có thể được compile vào các test compilations của nhiều target. Mỗi target chạy test trong môi trường riêng:

- Android unit tests thường chạy trên JVM của Gradle/host process.
- Android instrumented tests chạy trong Android runtime trên emulator hoặc thiết bị.
- iOS Kotlin tests được compile thành Kotlin/Native test executable và chạy trên simulator/target được hỗ trợ.
- Swift/XCTest integration tests có thể kiểm tra framework KMP đã được link vào iOS app/test host.

Vì vậy “commonTest pass” chỉ có nghĩa những test task đã chạy đều pass. Nếu CI chỉ gọi Android test task, chưa có bằng chứng iOS.

### 2.2. Các lớp test

| Lớp | Source set/vị trí thường gặp | Kiểm tra điều gì? | Môi trường |
|---|---|---|---|
| Shared unit/contract | commonTest | Domain rules, state machine, serialization contract | Mỗi target test compilation |
| Android unit | androidUnitTest hoặc module Android test source | Android adapter với fakes, mapping, config | JVM |
| Android instrumented | androidInstrumentedTest/androidTest tùy plugin | Android framework, database, permission, Activity | Emulator/device |
| iOS Kotlin test | iosTest | Kotlin/Native adapter và interop boundary | iOS simulator/device tùy target |
| iOS XCTest | Xcode test target | Swift-facing framework, UIKit, app host | iOS simulator/device |
| End-to-end | App-level test target | User flow qua UI, network, storage, OS | Emulator/device |

Không phải mọi project đều có tất cả source set với đúng các tên trên. Cấu hình KMP/AGP mới và cũ có khác biệt. Đọc generated source set/task graph của chính project.

### 2.3. Ma trận evidence

```mermaid
flowchart TB
  COMMON["commonTest<br/>Portable rules and contracts"]
  ANDROID["Android test compilation"]
  IOS["iOS test compilation"]
  ANDROID_UNIT["Android JVM unit tests"]
  ANDROID_DEVICE["Android emulator/device integration"]
  IOS_NATIVE["Kotlin/Native simulator tests"]
  IOS_XCTEST["Swift/XCTest framework integration"]
  COMMON --> ANDROID
  COMMON --> IOS
  ANDROID --> ANDROID_UNIT
  ANDROID --> ANDROID_DEVICE
  IOS --> IOS_NATIVE
  IOS --> IOS_XCTEST
```

Sơ đồ là mô hình kiểm thử. Không phải mọi KMP project dùng cùng task names hoặc buộc có XCTest target. Điều bắt buộc là xác định target thật, chạy test task tương ứng và lưu kết quả tách biệt.

### 2.4. Phân định trách nhiệm

- **commonTest:** xác minh logic có thể chia sẻ, contract, serialization, reducers, validation, use case và state transitions.
- **Android tests:** xác minh adapter Android, Android context/lifecycle, permission, Room/SQLite integration, WorkManager và Android-specific behavior.
- **iOS tests:** xác minh Kotlin/Native adapter, Swift interop, Foundation/UIKit/AVFoundation, file URL, permission và iOS-specific behavior.
- **Device/UI tests:** xác minh điều chỉ OS/hardware thật mới thể hiện: camera, background scheduling, push, biometric prompt, lifecycle/process behavior và accessibility.

Không chuyển mọi test sang commonTest chỉ để tăng tỷ lệ code/test sharing. Test đúng boundary sẽ rõ hơn và ít brittle hơn.

## 3. Cấu trúc module và source sets

### 3.1. Ví dụ cấu trúc

Một module shared có thể tổ chức như sau:

```text
shared/
  src/
    commonMain/kotlin/
      domain/
      data/
      platform/
    commonTest/kotlin/
      domain/
      data/
      contract/
    androidMain/kotlin/
      platform/
    androidUnitTest/kotlin/
      platform/
    androidInstrumentedTest/kotlin/
      integration/
    iosMain/kotlin/
      platform/
    iosTest/kotlin/
      platform/
      integration/
```

Đây là layout tham khảo. Một số plugin/phiên bản dùng androidTest, androidInstrumentedTest hoặc source set khác; Android app module có thể giữ instrumented tests ở module riêng. iOS XCTest thường nằm trong Xcode project, không nhất thiết nằm trong source tree Kotlin.

### 3.2. Source set hierarchy

KMP có thể tạo intermediate source sets để chia sẻ code giữa nhóm targets. Ví dụ iosMain/iosTest là nơi đặt code dùng chung cho iOS targets; không đặt API chỉ có trên một target vào source set rộng hơn nếu các target khác không cung cấp nó.

Ví dụ:

```text
commonMain
  ├── androidMain
  └── appleMain
        ├── iosMain
        │     ├── iosArm64Main
        │     └── iosSimulatorArm64Main
        └── ...

commonTest
  ├── androidUnitTest
  └── appleTest / iosTest
```

Tên intermediate source set phụ thuộc target hierarchy được plugin tạo. Kiểm tra source set tree của project; không tự tạo source set trùng tên hoặc phụ thuộc sai chiều.

### 3.3. Hướng dependency

Quy tắc:

- commonMain không import Android SDK, UIKit, Foundation-only APIs hoặc native framework cụ thể.
- commonTest phụ thuộc commonMain và các test libraries portable.
- androidMain/iosMain implement interface hoặc actual declarations.
- Platform tests có thể phụ thuộc platform implementation và test fixtures.
- Không để commonTest gọi ngược vào androidUnitTest/iosTest.

### 3.4. expect/actual và dependency injection

Nếu dùng expect/actual, kiểm tra actual implementation theo từng target. Với logic cần nhiều dependency hoặc test isolation, interface injection thường dễ fake hơn:

```kotlin
interface Clock {
    fun nowEpochMillis(): Long
}

interface NoteStore {
    suspend fun save(note: Note)
    suspend fun find(id: NoteId): Note?
}

class SaveNoteUseCase(
    private val store: NoteStore,
    private val clock: Clock
) {
    suspend fun execute(title: String, body: String): Note {
        val note = Note(
            id = NoteId("note-001"),
            title = title.trim(),
            body = body,
            updatedAt = clock.nowEpochMillis()
        )
        store.save(note)
        return note
    }
}
```

Đoạn code minh họa. Common test có thể inject FakeClock/FakeNoteStore; platform integration test inject adapter thật và kiểm behavior native.

## 4. Cấu hình test dependencies trong Gradle

### 4.1. Ví dụ Kotlin Multiplatform DSL

Một cấu hình khái niệm:

```kotlin
plugins {
    alias(libs.plugins.kotlinMultiplatform)
    alias(libs.plugins.androidLibrary)
}

kotlin {
    androidTarget()
    iosArm64()
    iosSimulatorArm64()

    sourceSets {
        commonMain.dependencies {
            implementation(libs.kotlinx.coroutines.core)
        }

        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation(libs.kotlinx.coroutines.test)
        }

        androidUnitTest.dependencies {
            implementation(kotlin("test"))
        }

        iosTest.dependencies {
            implementation(kotlin("test"))
        }
    }
}
```

Đây là ví dụ cấu trúc, không phải file có thể dán nguyên xi vào mọi KMP project. Alias plugin, Android target DSL, intermediate test source set và dependency notation phụ thuộc Kotlin/AGP version. Nếu project không nhận androidUnitTest hoặc iosTest, kiểm tra plugin và source set hierarchy thay vì thêm dependency vào commonTest một cách tùy tiện.

### 4.2. kotlin.test

commonTest thường dùng kotlin.test để viết assertions portable:

- Test annotation và lifecycle.
- assertEquals/assertTrue/assertFalse.
- assertNull/assertNotNull.
- assertFailsWith khi exception type portable.

Giữ assertion ở mức domain semantics. Không kiểm implementation detail hoặc message string phụ thuộc locale/runtime nếu không phải contract.

### 4.3. Coroutines test

Nếu shared logic dùng coroutine/Flow, khai báo kotlinx-coroutines-test trong commonTest. Dùng TestDispatcher/TestScope và scheduler để điều khiển thời gian:

```kotlin
commonTest.dependencies {
    implementation(kotlin("test"))
    implementation(libs.kotlinx.coroutines.test)
}
```

Giữ phiên bản kotlinx-coroutines-test tương thích với kotlinx-coroutines-core. Không trộn test scheduler với real delay nếu không có lý do; test chạy chậm và flaky hơn.

### 4.4. Test task names

Tên task tùy plugin/target. Các tên có thể gặp:

- allTests hoặc test task aggregate do KMP plugin tạo.
- androidUnitTest/testDebugUnitTest cho Android unit tests, tùy cấu hình.
- connected...AndroidTest cho instrumented tests.
- iosSimulatorArm64Test cho Kotlin/Native simulator target.
- XCTest scheme/test action cho Swift integration tests.

Không đoán tên task. Trước tiên liệt kê:

```bash
./gradlew :shared:tasks --all
./gradlew :shared:tasks --all | grep -i test
```

Trên Windows, dùng lệnh tương đương PowerShell:

```powershell
.\gradlew.bat :shared:tasks --all
```

Sau đó gọi đúng task của project. Task aggregate chỉ đáng tin nếu đã xác nhận nó bao gồm mọi target bắt buộc.

## 5. Viết commonTest: chỉ kiểm tra contract portable

### 5.1. Ví dụ test domain

```kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class NoteTitleTest {
    @Test
    fun trimsWhitespaceWithoutChangingBody() {
        val note = Note(
            id = NoteId("note-001"),
            title = "  Kiểm tra hiện trường  ",
            body = "Nội dung giữ nguyên",
            updatedAt = 100L
        )

        val normalized = note.normalize()

        assertEquals("Kiểm tra hiện trường", normalized.title)
        assertEquals("Nội dung giữ nguyên", normalized.body)
    }
}
```

Test này không cần Android/iOS SDK nên phù hợp commonTest. Dữ liệu cố định làm kết quả dễ tái lập.

### 5.2. Test validation và boundary

Test input:

- Chuỗi rỗng/whitespace.
- Unicode và combining characters.
- Text dài tại giới hạn.
- Emoji và ký tự ngoài BMP.
- Nullability/optional fields.
- Invalid IDs và duplicate IDs.
- Timestamp boundary.

Định nghĩa giới hạn theo product/domain contract, không phụ thuộc font hoặc kích thước màn hình.

### 5.3. Test reducer/state machine

Shared state machine nên được kiểm bằng event sequences:

```kotlin
class UploadReducerTest {
    @Test
    fun ackMovesPendingUploadToSynced() {
        val initial = UploadState.Pending("op-001")

        val next = reduce(
            initial,
            UploadEvent.ServerAcknowledged("op-001", revision = 7)
        )

        assertEquals(UploadState.Synced("op-001", 7), next)
    }
}
```

Test thêm duplicate ACK, ACK sai operation ID, retry, conflict, cancellation và stale session generation. CommonTest xác minh state transition; server integration test mới xác minh backend semantics.

### 5.4. Fake thay vì mock native SDK

Dùng fake deterministic cho dependency của domain:

```kotlin
class FakeClock(
    var currentMillis: Long = 1_700_000_000_000L
) : Clock {
    override fun nowEpochMillis(): Long = currentMillis
}

class FakeNoteStore : NoteStore {
    private val notes = mutableMapOf<NoteId, Note>()

    override suspend fun save(note: Note) {
        notes[note.id] = note
    }

    override suspend fun find(id: NoteId): Note? = notes[id]
}
```

Fake này chỉ dùng cho shared unit tests. Nó không chứng minh SQL transaction, filesystem durability, database migration hoặc platform adapter đúng.

### 5.5. Không dùng real clock trong assertions

Tránh:

```kotlin
assertTrue(note.updatedAt >= System.currentTimeMillis())
```

Test này phụ thuộc wall clock và có thể fail do timing/clock skew. Inject Clock và assert timestamp chính xác theo fixture. Đối với đo duration, dùng monotonic clock abstraction riêng; không dùng wall clock để đo elapsed time.

### 5.6. Không để commonTest phụ thuộc environment

Tránh phụ thuộc current working directory/path separator, locale/timezone mặc định, real network, current time/random UUID không inject, OS permission/device state, Android Context/UIKit object và thread scheduling không được điều khiển.

Nếu cần test behavior platform-specific, đặt ở source set/platform test tương ứng.

## 6. Test coroutine và Flow deterministic

### 6.1. runTest và virtual time

```kotlin
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlin.test.Test
import kotlin.test.assertEquals

class RetryPolicyTest {
    @Test
    fun retryWaitsForConfiguredBackoff() = runTest {
        val policy = RetryPolicy(
            delaysMillis = listOf(100L, 200L)
        )
        val events = mutableListOf<String>()

        val job = launch {
            policy.execute {
                events += "attempt"
                if (events.size < 2) error("temporary")
            }
        }

        advanceTimeBy(99L)
        assertEquals(1, events.size)
        advanceTimeBy(1L)
        advanceUntilIdle()
        job.join()
        assertEquals(2, events.size)
    }
}
```

Đây là ví dụ minh họa; implementation RetryPolicy cần dùng delay trên dispatcher được test scheduler quản lý. Nếu code hardcode Dispatchers.IO/Default, test scheduler có thể không điều khiển được toàn bộ work. Inject dispatcher hoặc scope phù hợp.

### 6.2. Test StateFlow

Test initial value, transition, duplicate emission policy và state sau cancellation. Nếu chỉ quan tâm state cuối, có thể assert value; nếu thứ tự event quan trọng, collect với Turbine hoặc test collector phù hợp phiên bản thư viện.

### 6.3. Test SharedFlow/channel

Xác định replay, buffer capacity, overflow policy và subscriber lifecycle. Test subscriber đến trước/sau emit, cancel collector, slow consumer và duplicate event. Không giả SharedFlow tự lưu mọi event nếu replay/buffer không cấu hình như vậy.

### 6.4. Tránh real delay và Thread.sleep

Thread.sleep làm test chậm và timing-dependent. Dùng virtual time hoặc synchronization primitive. Với native callbacks không thể điều khiển bằng virtual time, viết adapter integration test có timeout hợp lý và log state transition.

### 6.5. Test cancellation

Khi owner cancel, job bị cancel, native adapter nhận cancellation nếu contract hỗ trợ, callback muộn không cập nhật state, subscription được đóng và resource count trở expected state.

CommonTest fake có thể xác minh propagation đến interface; platform tests xác minh adapter thật gọi API cancel/unregister tương ứng.

## 7. Chạy cùng contract tests với nhiều implementations

### 7.1. Phân biệt test suite chung và fixture chung

Có hai cách chia sẻ:

- **Cùng test source:** commonTest class được compile và chạy trên Android/iOS targets đã cấu hình.
- **Cùng contract helper:** một hàm test helper định nghĩa các invariant; commonTest chạy helper với fake, còn androidUnitTest/iosTest gọi lại helper với implementation thật.

Hai cách bổ trợ nhau. Cùng test source chứng minh shared code hoạt động trên nhiều runtime. Contract helper chứng minh nhiều adapter tuân cùng semantics.

### 7.2. Contract helper cho NoteStore

```kotlin
// commonTest
suspend fun verifyNoteStoreContract(
    createStore: suspend () -> NoteStore
) {
    val store = createStore()
    val note = Note(
        id = NoteId("note-contract-001"),
        title = "Field note",
        body = "Saved by contract test",
        updatedAt = 100L
    )

    store.save(note)
    assertEquals(note, store.find(note.id))
}
```

Contract test thực tế nên có setup/cleanup rõ, unique test database và assertions cho update/delete/ordering/transaction. Helper cần tránh state dùng chung giữa tests.

### 7.3. Chạy helper với fake trong commonTest

```kotlin
class FakeNoteStoreContractTest {
    @Test
    fun fakeSatisfiesStoreContract() = runTest {
        verifyNoteStoreContract { FakeNoteStore() }
    }
}
```

Fake test giúp kiểm helper và expected semantics nhanh. Nó không được tính là evidence cho database adapter.

### 7.4. Chạy helper với Android adapter

```kotlin
class AndroidNoteStoreContractTest {
    @Test
    fun androidStoreSatisfiesContract() = runTest {
        verifyNoteStoreContract {
            createIsolatedAndroidNoteStore()
        }
    }
}
```

Nếu adapter dùng Android Context/SQLite/Room thật, đặt test trong source set và runtime phù hợp. Nếu chỉ dùng in-memory database JVM, ghi rõ test đó không chứng minh filesystem/device behavior.

### 7.5. Chạy helper với iOS adapter

```kotlin
class IOSNoteStoreContractTest {
    @Test
    fun iosStoreSatisfiesContract() = runTest {
        verifyNoteStoreContract {
            createIsolatedIOSNoteStore()
        }
    }
}
```

Đặt test vào iosTest hoặc target-specific test source set phù hợp. Nếu implementation gọi Foundation/SQLite/native file APIs, chạy trên Kotlin/Native simulator/device target; không chạy bằng JVM fake rồi gọi đó là iOS integration.

### 7.6. Test isolation là một phần contract

Mỗi test cần:

- Tạo database/container riêng hoặc namespace riêng.
- Không dùng singleton state tồn dư từ test trước.
- Dọn temporary files và observers.
- Đóng database/driver.
- Không dùng cùng operation ID nếu test song song.
- Không phụ thuộc thứ tự test execution.

Nếu adapter là singleton app service, inject factory hoặc test-specific scope để kiểm soát lifecycle.

## 8. Kiểm thử serialization và data compatibility

### 8.1. Shared serialization tests

Nếu commonMain dùng kotlinx.serialization, commonTest có thể kiểm:

- Encode/decode round trip.
- Optional/default fields.
- Unknown fields policy.
- Enum evolution.
- Nullability.
- Timestamp/number representation.
- Unicode.
- Backward-compatible payload fixture.

```kotlin
class NoteJsonTest {
    private val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    @Test
    fun roundTripsNote() {
        val original = NoteDto(
            id = "note-001",
            title = "Ghi chú",
            body = "Nội dung",
            revision = 4
        )

        val encoded = json.encodeToString(original)
        val decoded = json.decodeFromString<NoteDto>(encoded)

        assertEquals(original, decoded)
    }
}
```

Ví dụ giả định DTO đã có serializer và Json dependency. Cần test payload fixtures từ API thực tế, không chỉ round-trip object tự tạo vì encode/decode cùng một bug vẫn có thể pass.

### 8.2. Test fixture versioned

Lưu fixtures với schema/API version rõ:

```text
commonTest/resources/
  api/
    note-v1-minimal.json
    note-v1-unknown-field.json
    note-v2-expanded.json
  storage/
    db-v3-outbox-pending.json
    db-v4-note-with-attachment.json
```

Tên file là ví dụ. Resource loading trong commonTest phải dùng cơ chế portable của test framework/build plugin; không đọc bằng relative path phụ thuộc working directory.

### 8.3. Cross-platform byte/string assumptions

Kiểm UTF-8/UTF-16 conversion, newline, URL encoding, decimal parsing và date formatting. Không dùng locale/timezone máy chạy test làm expected. Dùng locale/timezone fixture và explicit format.

### 8.4. Database migration cần platform integration

commonTest có thể test migration planner/domain schema mapping nếu portable. Migration thật cần chạy với database engine/driver đang dùng trên từng platform:

- Mở fixture schema cũ.
- Chạy migration.
- Kiểm dữ liệu/indices/constraints.
- Kiểm transaction rollback khi migration fail.
- Kiểm app restart sau migration.
- Kiểm file references và outbox consistency.

Đừng chỉ test migration function trên in-memory map rồi tuyên bố SQLite/Native driver pass.

## 9. Android integration tests

### 9.1. Android JVM unit tests

Dùng cho logic adapter có thể kiểm trên JVM:

- Mapping domain errors sang Android adapter result.
- Dependency wiring/configuration.
- Request/response mapping.
- Fake clock/dispatcher.
- Retry policy wrapper.
- Serialization ở module shared.

JVM test không có Android OS thật. Android framework API có thể cần Robolectric hoặc instrumented runtime tùy mục tiêu; ghi rõ môi trường.

### 9.2. Instrumented tests

Chạy trong emulator/thiết bị Android để kiểm:

- Context, Activity/Fragment lifecycle.
- Permission request/grant/deny/revoke.
- SQLite/Room driver thực tế.
- ContentResolver, URI và file provider.
- Camera/location/sensor adapter.
- WorkManager/foreground service integration.
- Native view/Compose interop.

Không cần instrument mọi business rule. Chọn test có lý do cần Android runtime.

### 9.3. Ví dụ database integration

```kotlin
@RunWith(AndroidJUnit4::class)
class AndroidDatabaseIntegrationTest {
    @Test
    fun noteSurvivesDatabaseReopen() = runTest {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val name = "notes-contract-test.db"

        context.deleteDatabase(name)
        val first = createAndroidStore(context, name)
        val note = sampleNote("note-android-001")
        first.save(note)
        first.close()

        val reopened = createAndroidStore(context, name)
        assertEquals(note, reopened.find(note.id))
        reopened.close()
        context.deleteDatabase(name)
    }
}
```

Đây là ví dụ minh họa, cần fixture factory, test runner và cleanup phù hợp project. Với test song song, database name phải unique; cleanup nên ở finally để tránh file sót khi assertion fail.

### 9.4. Permission tests

Test trạng thái:

- Chưa hỏi quyền.
- Granted.
- Denied có thể hỏi lại.
- Denied/permanent restriction theo platform semantics.
- Permission bị revoke trong Settings khi app đang chạy.
- Capability không có trên device.

Không hardcode số lần từ chối để suy ra vĩnh viễn nếu OS không bảo đảm. Kiểm capability state bằng API hiện hành và xử lý user action.

### 9.5. Lifecycle tests

Test Activity recreate, background/foreground, process recreation, configuration change và screen removal. Xác minh:

- Không duplicate listeners.
- Request cũ bị cancel/fence.
- Durable state đã persist trước process death.
- Native resources release/recreate đúng owner.
- UI không nhận callback sau dispose.

### 9.6. Network integration

Dùng local mock server/test backend với deterministic responses. Kiểm timeout, connection reset, partial response, duplicate request, auth expiry, TLS/configuration và retry. Không để test suite gọi production service hoặc dùng production credentials.

### 9.7. Emulator và physical device

Emulator phù hợp cho API/lifecycle nhiều tình huống và CI. Physical device cần thiết khi test camera/hardware vendor, biometric, power/background behavior, OEM restrictions, sensor fidelity hoặc performance đại diện. Ghi model/OS/build; không coi emulator pass là hardware pass.

## 10. iOS integration tests

### 10.1. Kotlin/Native tests trên simulator

KMP có thể tạo iOS target test executable. Ví dụ task thường gặp là iosSimulatorArm64Test cho Apple Silicon simulator; target Intel hoặc device có task/khả năng khác. Chạy trên macOS có Xcode và simulator runtime phù hợp.

Kotlin/Native test xác minh shared Kotlin và iOS platform implementation. Nó không tự động kiểm toàn bộ Swift UI/app launch flow.

### 10.2. XCTest cho Swift-facing framework

Swift/XCTest có thể kiểm API KMP được export và link vào framework/app:

```swift
import XCTest
@testable import SharedKit

final class SharedKitIntegrationTests: XCTestCase {
    func testSharedValidationThroughSwiftAPI() {
        let result = NoteValidatorKt.validateTitle(
            title: "  Field note  "
        )
        XCTAssertTrue(result.isValid)
    }
}
```

Tên module, generated symbols và API signature chỉ là minh họa. Kotlin/Native export có thể đổi tên theo package, top-level declarations, framework configuration và interop settings. Dùng API thực tế của framework trong Xcode project.

### 10.3. iOS native APIs

Kiểm adapter với:

- Foundation file URL/temp directory.
- SQLite/native database driver.
- Keychain/secure storage.
- UserNotifications registration/authorization state.
- CoreLocation authorization and updates.
- AVFoundation camera/audio.
- UIKit/SwiftUI presentation/scene lifecycle.
- Background URLSession hoặc background task integration.

Permission/hardware tests cần simulator/device thích hợp; simulator không đại diện tất cả hardware behavior.

### 10.4. XCTest app host vs Kotlin/Native test

Phân biệt:

- Kotlin/Native test target: chạy Kotlin tests trên native runtime.
- XCTest framework integration: Swift gọi framework KMP.
- XCTest UI test: điều khiển app qua UI automation.

Một test suite không thay thế hai suite còn lại nếu mục tiêu kiểm tra khác nhau.

### 10.5. iOS file/resource cleanup

Test file URL creation, atomic writes, temporary file cleanup, access scope nếu dùng security-scoped URLs và file persistence sau app restart. Không persist temporary URL/token như durable domain ID nếu API không bảo đảm lifetime.

### 10.6. iOS lifecycle/permission

Test scene inactive/background/active, permission state thay đổi từ Settings, app relaunch, callback đến sau view/controller dispose và native object ownership. XCTest simulator không thể chứng minh background execution được schedule chính xác trong production.

## 11. Kiểm thử native adapter bằng contract suite

### 11.1. Contract cho platform services

Các service thường có shared interface nhưng platform implementation riêng:

- Clock/UUID.
- Secure storage.
- File storage.
- Connectivity/network monitor.
- Permission/capability provider.
- Background scheduler.
- Camera/media picker.
- Notification registration.
- Database driver.

Contract cần định nghĩa semantics, error, cancellation, thread/lifecycle và ownership.

### 11.2. Chia sẻ contract test helper

Một commonTest helper có thể nhận factory và kiểm các invariant chung. Platform test gọi helper với adapter thật; test integration bổ sung những hành vi chỉ native runtime mới kiểm được.

Ví dụ cho secure storage:

```kotlin
suspend fun verifySecureStoreContract(
    createStore: () -> SecureStore
) {
    val store = createStore()
    val key = "contract-key"
    val value = "synthetic-secret"

    store.write(key, value)
    assertEquals(value, store.read(key))
    store.delete(key)
    assertEquals(null, store.read(key))
}
```

Helper này chỉ kiểm API semantics. Test bảo đảm Keychain/Android Keystore thật cần platform integration tests và kiểm access policy sau app restart/device lock.

### 11.3. Parity không có nghĩa giống implementation

Android và iOS có thể có behavior native khác. Contract chỉ nên yêu cầu cùng semantics mà sản phẩm cần:

- Save trả về khi dữ liệu đạt durability guarantee đã định nghĩa.
- Permission denial được biểu diễn rõ.
- Cancel có semantics được document.
- File ID có owner/lifetime rõ.
- Error mapping ổn định.
- Unsupported capability trả Unsupported thay vì fake success.

Không ép một OS giả lập guarantee mà nó không cung cấp.

### 11.4. Contract versioning

Khi interface đổi:

- Update contract tests.
- Update cả Android và iOS adapters.
- Update fakes.
- Kiểm compatibility của Swift API.
- Kiểm persisted operation/data nếu semantics thay đổi.
- Chạy target matrix trước merge.

Không để một platform adapter compile nhưng không implement đúng semantics mới.

## 12. Kiểm thử networking và API contract

### 12.1. Common tests cho HTTP client

Nếu HTTP client và serialization chạy trong commonMain, test request construction/response mapping bằng mock engine phù hợp:

- URL/path/query parameters.
- Headers và content type.
- Serialization/deserialization.
- HTTP status mapping.
- Retry eligibility.
- Idempotency key.
- Cancellation mapping.
- Error body parsing.

Không gọi internet thật trong unit test. Mock engine cần kiểm cả request được gửi, không chỉ response cuối.

### 12.2. Contract test cho backend

Integration với test backend cần xác minh:

- Authentication/authorization.
- Server validation.
- Idempotency.
- Conflict/revision.
- Pagination/filter semantics.
- API version compatibility.
- Timeout/rate limiting.

Backend contract test không thay test shared reducer; reducer test không thay backend integration.

### 12.3. Android/iOS transport differences

Platform engine có thể khác TLS configuration, proxy, certificate trust, DNS, connection pooling và background transfer. Nếu dùng engine native, kiểm từng implementation. Nếu dùng cùng Ktor engine abstraction, vẫn cần integration test trên từng target vì runtime/network stack khác nhau.

### 12.4. Không chia sẻ credentials production

CI dùng test credentials ngắn hạn và secrets store. Không commit token vào fixtures/logs. Test account cần dữ liệu synthetic, reset strategy và quyền tối thiểu.

### 12.5. Offline/retry tests

Test network unavailable, timeout, connection reset, response lost sau server commit, duplicate retry và app restart. Dùng operation ID ổn định để tránh duplicate side effect. Mock network có thể mô phỏng lỗi; server integration cần chứng minh idempotency thực.

## 13. Kiểm thử local storage và migration

### 13.1. Phân biệt repository contract và database engine

commonTest có thể kiểm repository semantics qua fake. Database adapter cần test với engine/driver thật trên từng platform:

| Concern | commonTest | Android integration | iOS integration |
|---|---|---|---|
| Domain repository rules | Có | Có thể chạy lại contract | Có thể chạy lại contract |
| SQL syntax/driver | Không | Có | Có |
| Transaction durability | Không | Có | Có |
| File URL/sandbox | Không | Có | Có |
| Migration from old schema | Planner/logic portable nếu có | Database thật | Database thật |
| Process restart | Mô hình hóa | Device/emulator | Simulator/device |

### 13.2. Test transaction boundaries

Kiểm:

- Save note và outbox row trong cùng transaction.
- Rollback khi một insert fail.
- Unique constraints.
- Concurrent writes.
- Database reopen.
- Crash/restart recovery.

### 13.3. Test migration

Dùng fixture database của từng schema version:

1. Copy fixture vào sandbox test.
2. Mở bằng adapter thật.
3. Chạy migration.
4. Kiểm records, constraints, indices và relationships.
5. Kiểm dữ liệu attachment/outbox.
6. Kiểm app có thể đọc/ghi sau migration.
7. Test migration failure không để database nửa cập nhật.

Không dùng database shared giữa test cases; mỗi test cần database name/path riêng và cleanup trong finally.

### 13.4. Test secure storage

commonTest chỉ test abstraction semantics bằng fake. Android cần test adapter với Android Keystore/encrypted storage behavior; iOS cần test Keychain. Kiểm app restart, device lock/unlock, key invalidation và error mapping. Không assert secret raw xuất hiện trong logs hoặc plaintext storage.

### 13.5. File/attachment integration

Test file copy, rename, delete, interrupted write, permission/URI scope, app restart và orphan cleanup. Trên iOS kiểm file protection/security-scoped URL nếu sử dụng; trên Android kiểm content URI/provider semantics. Dùng synthetic files và không ghi dữ liệu người dùng.

## 14. Kiểm thử permission, lifecycle và background

### 14.1. Permission là platform behavior

commonTest có thể kiểm policy logic sau khi nhận PermissionState. Nhưng permission prompt, Settings transition, limited access và revoke phải kiểm platform-specific:

- Android runtime permissions và one-time/limited behavior tùy API.
- iOS authorization status, limited Photos access, location accuracy và Settings changes.

Không giả permission là boolean đơn giản nếu product cần phân biệt not-determined, denied, restricted, limited và granted.

### 14.2. Lifecycle integration

Test screen rotation/recreate, scene inactive/active, background/foreground, navigation removal và process death. Xác minh owner, callback fencing, state restoration và native cleanup.

### 14.3. Background execution

Background scheduling do OS quản lý; test phải xác minh contract thực tế thay vì exact execution time:

- WorkManager constraints/retry/persistence trên Android.
- BGTaskScheduler/background URLSession semantics trên iOS.
- Upload resume và operation reconciliation.
- Permission/entitlement và user settings.

Không dùng test giả lập delay để khẳng định OS sẽ chạy job đúng một thời điểm.

### 14.4. Process death

Process death test phải phân biệt:

- Graceful shutdown có cleanup callback.
- OS kill không bảo đảm callback cuối.
- Restart khôi phục durable state và reconcile in-flight operations.

Không chờ dispose khi process bị kill. Test app relaunch và kiểm state/operation recovery.

### 14.5. Native resource tests

Camera, microphone, location, sensors, Bluetooth và notifications cần platform test. Simulator có thể hỗ trợ một phần; physical device cần cho hardware fidelity, OEM behavior và power/resource measurements.

## 15. CI matrix cho Android và iOS

### 15.1. Tại sao cần hai runner?

Android unit tests có thể chạy trên Linux/Windows host tùy toolchain. iOS Kotlin/Native simulator tests và XCTest cần macOS với Xcode. CI nên có job riêng:

| Job | Runner điển hình | Test scope | Evidence |
|---|---|---|---|
| Shared + Android JVM | Linux/macOS/Windows tùy project | commonTest trên Android/JVM target + androidUnitTest | Gradle XML/HTML |
| Android device | Linux/macOS với emulator | Instrumented/native integration | Instrumented reports/logs |
| Shared + iOS Native | macOS + Xcode | commonTest qua iOS simulator target + iosTest | Native test report |
| iOS XCTest | macOS + simulator | Framework/app integration | xcresult |
| Physical device lane | Device farm/local lab | Hardware/background/accessibility | Device logs/video/report |

Windows developer workstation không thể chạy iOS simulator/XCTest. Dùng macOS runner hoặc Mac build host cho iOS validation.

### 15.2. Ví dụ CI workflow

```yaml
name: KMP tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  android:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: 17
      - name: Run Android and shared tests
        run: ./gradlew :shared:tasks --all
      - name: Execute verified Android test tasks
        run: ./gradlew :shared:testDebugUnitTest

  ios:
    runs-on: macos-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: 17
      - name: Show available KMP test tasks
        run: ./gradlew :shared:tasks --all
      - name: Run iOS simulator tests
        run: ./gradlew :shared:iosSimulatorArm64Test
```

Đây là khung minh họa. Task Android/iOS phải được xác minh trong project trước khi dùng; một số project cần thêm Xcode scheme tests, simulator setup, signing settings, Android SDK/AVD và build configuration. Không thêm task mẫu vào CI nếu project không tạo task đó.

### 15.3. CI nên fail khi target bắt buộc không chạy

Không để job iOS bị skip âm thầm khi runner không có Xcode. Nếu iOS là supported target, job phải required check. Nếu môi trường chưa thể chạy, báo BLOCKED rõ ràng và không gộp status thành pass.

### 15.4. Pin toolchain

Ghi và pin:

- Kotlin/Kotlin Gradle Plugin.
- Gradle wrapper.
- Android Gradle Plugin.
- JDK.
- Xcode/Swift toolchain.
- Coroutines/test libraries.
- Ktor/serialization/database driver.
- Plugin/native SDK versions.

Upgrade theo PR riêng hoặc migration plan; tránh toolchain drift giữa local và CI.

### 15.5. Test reports và artifacts

Lưu:

- Gradle XML/HTML reports.
- iOS test results/xcresult.
- Build scan hoặc task logs theo policy.
- Device/OS/simulator details.
- Test seed và fixture version.
- Crash logs và sanitized diagnostics.

Không upload production secrets, user data hoặc raw tokens trong artifacts.

## 16. Chạy test local và đọc Gradle task graph

### 16.1. Khám phá trước khi chạy

Bắt đầu bằng tasks --all và xác định:

- Target Android nào có unit test.
- iOS simulator architecture nào được khai báo.
- Aggregate task bao gồm targets nào.
- Integration tests nằm trong module/source set nào.
- Task có yêu cầu simulator boot hoặc device không.

Không dùng tên task copy từ tutorial nếu project khác plugin/version.

### 16.2. Ví dụ task thường gặp

```bash
./gradlew :shared:allTests
./gradlew :shared:testDebugUnitTest
./gradlew :shared:iosSimulatorArm64Test
```

Các task trên chỉ là ví dụ phổ biến. Chỉ chạy task tồn tại trong task graph của project. Nếu allTests aggregate không bao gồm iOS target, gọi task iOS riêng.

### 16.3. Windows và iOS

Trên Windows, chạy shared/JVM/Android tests theo project setup:

```powershell
.\gradlew.bat :shared:tasks --all
.\gradlew.bat :shared:testDebugUnitTest
```

Kotlin/Native iOS simulator và XCTest cần macOS/Xcode. Không đánh dấu iOS test PASS chỉ vì commonTest chạy trên Windows/JVM.

### 16.4. XCTest từ Xcode

Ví dụ command line tổng quát:

```bash
xcodebuild test \
  -scheme App \
  -destination 'platform=iOS Simulator,name=iPhone 16'
```

Scheme, simulator name, configuration và derived data path phụ thuộc Xcode project. Chọn destination đang được cài trong runner và export xcresult để lưu evidence.

### 16.5. Chạy lại test fail có kiểm soát

Khi fail:

1. Lưu first failure và full stack trace.
2. Phân biệt compile failure, test assertion, environment failure và timeout.
3. Chạy lại đúng task/target một lần để xác định flakiness.
4. Nếu fail lặp lại, tái hiện với fixture cô lập.
5. Không thêm retry vô hạn để che bug.

## 17. Test quality: deterministic, isolated và meaningful

### 17.1. Deterministic fixtures

Mỗi test nên kiểm soát:

- Time/clock.
- Random/UUID.
- Network response.
- Dispatcher/executor.
- Locale/timezone.
- Filesystem path/temp directory.
- Database state.
- Account/session generation.
- Feature flags/capabilities.

Seed random nếu property-based test dùng randomness; ghi seed khi fail để tái hiện.

### 17.2. Test isolation

Không dùng mutable global singleton giữa test cases. Mỗi test tạo dependencies riêng, cleanup resources và không phụ thuộc test order. Chạy tests song song để phát hiện shared temp files/database names.

### 17.3. Assertion chất lượng

Assert observable behavior:

- Returned domain value.
- Persisted data.
- Event sequence.
- Error type.
- Cancellation outcome.
- Resource close/unsubscribe invocation.
- Side-effect count.

Tránh assert private method calls hoặc internal implementation detail nếu không phải contract.

### 17.4. Test boundary và negative path

Test:

- Empty/null/invalid input.
- Timeout/network disconnect.
- Duplicate events/requests.
- Out-of-order response.
- Cancellation race.
- Permission denied/revoked.
- Disk full/write failure.
- Database migration error.
- Process restart.
- Unsupported capability.

Happy-path-only suite tạo cảm giác an toàn giả.

### 17.5. Flaky tests

Nguồn flaky thường gặp:

- Real time/delay.
- Network thật.
- Shared state và test order.
- Race không đồng bộ.
- Simulator boot/permission prompt.
- UI animation/keyboard.
- Random data không seed.
- File/database path trùng.
- Environment/version drift.

Ghi flake rate, owner và deadline fix. Không bỏ qua test flaky vô thời hạn.

### 17.6. Timeout và retry

Timeout bảo vệ CI khỏi treo, nhưng cần đủ rộng theo runner/device. Retry chỉ phục vụ chẩn đoán hoặc chính sách có giới hạn; test fail lần đầu vẫn phải được lưu evidence. Không biến flaky retry pass thành green không có chú thích.

### 17.7. Parallel test execution

Kiểm database/file temp path unique, port allocation, shared test account isolation, simulator destination, singleton state và native resource contention. Nếu test không thread-safe, cấu hình serial scope và ghi lý do.

## 18. Test reports, coverage và release gates

### 18.1. Một kết quả test phải có target identity

Không chỉ lưu tổng số tests pass. Mỗi report cần gắn:

- Commit SHA và branch.
- Kotlin/Gradle/AGP/JDK/Xcode versions.
- Target compilation và task name.
- Android API/device hoặc iOS simulator/device.
- Build variant/configuration.
- Test suite/source set.
- Fixture/schema version.
- Start/end time và duration.
- Pass/fail/skip/blocked counts.

Nếu report không chỉ rõ iOS simulator target, không dùng nó làm bằng chứng iOS integration.

### 18.2. Phân loại trạng thái

| Trạng thái | Ý nghĩa | Có thể tính là release pass? |
|---|---|---|
| PASS | Test chạy và assertion đạt | Có, trong scope đã chạy |
| FAIL | Test chạy và assertion fail | Không |
| NOT_RUN | Chưa được thực thi | Không |
| BLOCKED | Không chạy do thiếu environment/device/permission | Không |
| SKIPPED | Bị bỏ qua bởi filter/configuration | Không nếu test bắt buộc |
| N/A | Không áp dụng theo requirement đã ghi | Chỉ khi reviewer chấp nhận |

Không đổi BLOCKED/NOT_RUN thành PASS vì platform khác pass.

### 18.3. Release gate tối thiểu

Với KMP Android/iOS, một gate có thể yêu cầu:

- commonTest pass trên Android target.
- commonTest pass trên iOS target.
- Android platform unit/integration tests pass theo scope.
- iOS Kotlin/Native/XCTest integration pass theo scope.
- Build Android release-like artifact pass.
- Build/link iOS framework/app pass.
- Critical device tests pass hoặc có exception được phê duyệt.
- No unresolved high-severity crash/security issue.

Release gate phải phù hợp risk và product scope. Nếu một target không được kiểm thử, release note/decision phải nêu limitation rõ.

### 18.4. Coverage

Coverage giúp tìm vùng code chưa được exercise, nhưng:

- 100% line coverage không chứng minh behavior đúng.
- Shared code coverage không chứng minh Android/iOS adapter coverage.
- Branch coverage quan trọng với permission/error/retry state machines.
- Kotlin/Native coverage tooling và report aggregation có thể khác JVM.
- Không gộp tỷ lệ giữa targets nếu instrumented code/scope khác nhau.

Dùng coverage để tìm gap, sau đó review assertions và scenario quality.

### 18.5. Test count không phải chất lượng

Một test có nhiều assertions vào implementation detail có thể brittle. Ưu tiên test rõ behavior, failure paths, data invariants, cancellation và platform boundaries. Test matrix 80 ca ở phần sau là kế hoạch coverage, không phải bằng chứng đã chạy.

### 18.6. Triage failure theo layer

```text
Compile failure?
  -> Gradle/source set/toolchain/dependency
Test assertion failure?
  -> Shared logic or adapter behavior
Only Android fails?
  -> Android target/adapter/runtime/config
Only iOS fails?
  -> Kotlin/Native/Swift interop/Xcode/runtime
Only device fails?
  -> OS/hardware/permission/OEM/environment
Flaky across runs?
  -> Time/race/isolation/resource contention
```

Không quy tất cả iOS failures cho Kotlin/Native hoặc tất cả Android failures cho plugin. Triage theo evidence.

## 19. CI implementation và operational practices

### 19.1. Pull request pipeline

Pipeline PR nên chạy nhanh nhưng có đủ hard gates:

1. Static checks/format/lint.
2. Compile common and platform targets.
3. Run commonTest on Android/JVM target.
4. Run commonTest on iOS/Native target.
5. Run platform unit/contract tests.
6. Run selected emulator/simulator integration tests.
7. Upload reports and diagnostics.

Có thể tách full device suite thành scheduled/nightly hoặc pre-release lane, nhưng critical tests phải nằm trước release.

### 19.2. Cache

Gradle dependency/build cache có thể giảm thời gian. Không cache:

- Mutable test databases.
- Simulator state không được kiểm soát.
- Generated artifacts có thể chứa secrets.
- Test reports từ commit khác.

Cache key cần phản ánh toolchain/lockfiles/build scripts. Khi nghi ngờ cache corruption, thử clean isolated build.

### 19.3. Xcode và simulator setup

Mac runner cần chọn Xcode version, simulator runtime/device destination và có đủ disk. Ghi simulator boot/log output. Không giả iOS tests pass nếu runner chỉ compile framework mà không chạy test executable.

### 19.4. Android emulator setup

Pin API level/system image/ABI, boot emulator và chờ readiness. Dùng headless emulator nếu phù hợp; test hardware-only cần physical device lane. Ghi API level và emulator image.

### 19.5. Build matrix và test matrix

Không nhất thiết chạy mọi permutation ở mọi PR. Có thể:

- PR: Android JVM + iOS simulator + compile cả targets.
- Nightly: Android emulator matrix + iOS simulator matrix.
- Pre-release: physical device/hardware/accessibility tests.

Matrix phải bao phủ các supported targets theo risk; ghi rõ những target chưa chạy.

### 19.6. Merge gate và branch protection

Đặt required checks cho Android và iOS riêng. Nếu job iOS flaky, fix hoặc tạm block có exception owner/time limit; không xóa required check để merge dễ hơn. Giữ report link cùng build.

### 19.7. Build reproducibility

Một clean checkout trên CI phải resolve dependencies, compile targets và chạy test mà không dựa vào local generated files. Pin Gradle wrapper, plugin versions, toolchain và dependency versions. Kiểm lockfiles/version catalogs theo quy ước repo.

## 20. Ma trận 80 ca kiểm thử KMP-01…KMP-80

Các mã **KMP-01…KMP-80** là test designs cho bài học, chưa được thực thi. Trạng thái mặc định là **NOT_RUN**. Mỗi test cần ghi target, task, platform/runtime, build, expected/observed và evidence. Chỉ đánh PASS khi test chạy thật trên target được chỉ định.

### 20.1. CommonTest và domain behavior (KMP-01…KMP-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-01** | Common test compile cho Android target | Không dùng API ngoài commonMain | Compile |
| **KMP-02** | Cùng test compile cho iOS target | Không phụ thuộc JVM-only API | Compile |
| **KMP-03** | Title normalization | Whitespace được chuẩn hóa theo contract | Domain |
| **KMP-04** | Empty title | Validation trả lỗi đúng loại | Domain |
| **KMP-05** | Unicode/emoji title | Không cắt sai ký tự | Domain |
| **KMP-06** | Maximum length | Boundary được xử lý nhất quán | Domain |
| **KMP-07** | Duplicate note ID | Invariant được bảo vệ | Domain |
| **KMP-08** | Timestamp fixture | Clock injection tạo kết quả xác định | Determinism |
| **KMP-09** | Invalid operation ID | Request bị từ chối theo contract | Domain |
| **KMP-10** | Reducer pending → synced | Revision/operation state đúng | State |
| **KMP-11** | Duplicate ACK | Không tạo side effect lần hai | State |
| **KMP-12** | ACK sai operation ID | Event cũ bị bỏ qua | State |
| **KMP-13** | Conflict event | Conflict state được biểu diễn | State |
| **KMP-14** | Retry limit | Terminal failure đúng | State |
| **KMP-15** | Cancellation event | State terminal không nhận update cũ | State |
| **KMP-16** | Account generation đổi | Callback cũ bị fence | Security |

### 20.2. Coroutine, Flow và serialization (KMP-17…KMP-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-17** | Retry virtual time | Không dùng real sleep | Coroutine |
| **KMP-18** | Cancellation trong delay | Job dừng theo contract | Coroutine |
| **KMP-19** | Callback race | Continuation chỉ complete một lần | Coroutine |
| **KMP-20** | StateFlow initial value | State ban đầu chính xác | Flow |
| **KMP-21** | StateFlow transition | State mới được phát | Flow |
| **KMP-22** | SharedFlow replay | Replay policy đúng | Flow |
| **KMP-23** | Slow collector | Buffer/overflow policy đúng | Flow |
| **KMP-24** | Collector cancel | Upstream cleanup đúng | Flow |
| **KMP-25** | JSON round trip | DTO giữ semantics | Serialization |
| **KMP-26** | Unknown JSON field | Policy backward compatibility đúng | Serialization |
| **KMP-27** | Missing optional field | Default/nullability đúng | Serialization |
| **KMP-28** | Enum unknown value | Fallback/error theo contract | Serialization |
| **KMP-29** | Unicode JSON | UTF-8/escaping đúng | Serialization |
| **KMP-30** | Timestamp encode/decode | Unit/format không lệch | Serialization |
| **KMP-31** | Old API fixture | Parser tương thích schema cũ | Compatibility |
| **KMP-32** | New API fixture | Unsupported fields được xử lý rõ | Compatibility |

### 20.3. Repository, network và contract (KMP-33…KMP-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-33** | Fake NoteStore save/find | Repository contract pass | Contract |
| **KMP-34** | Android NoteStore contract | Cùng semantics trên adapter Android | Contract |
| **KMP-35** | iOS NoteStore contract | Cùng semantics trên adapter iOS | Contract |
| **KMP-36** | Database reopen Android | Data bền sau reopen | Storage |
| **KMP-37** | Database reopen iOS | Data bền sau reopen | Storage |
| **KMP-38** | Transaction rollback Android | Không có partial state | Storage |
| **KMP-39** | Transaction rollback iOS | Không có partial state | Storage |
| **KMP-40** | Migration old schema Android | Records/indices đúng | Migration |
| **KMP-41** | Migration old schema iOS | Records/indices đúng | Migration |
| **KMP-42** | HTTP request mapping | URL/header/body đúng | Network |
| **KMP-43** | HTTP unauthorized | Error/auth state mapping đúng | Network |
| **KMP-44** | HTTP timeout | Timeout được phân loại | Network |
| **KMP-45** | Response lost after commit | Retry không duplicate operation | Network |
| **KMP-46** | Duplicate idempotency key | Server side effect một lần | Backend |
| **KMP-47** | Conflict revision | Server conflict được biểu diễn | Backend |
| **KMP-48** | Network cancellation | Adapter cancellation contract đúng | Network |

### 20.4. Android integration (KMP-49…KMP-60)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-49** | Android unit test task | Task chạy và report được lưu | CI |
| **KMP-50** | Android instrumented test | Test chạy trong emulator/device | Android |
| **KMP-51** | Runtime permission granted | Capability available | Permission |
| **KMP-52** | Runtime permission denied | Typed denied result | Permission |
| **KMP-53** | Permission revoked in Settings | Adapter re-checks state | Permission |
| **KMP-54** | Activity recreate | Không duplicate observers | Lifecycle |
| **KMP-55** | Process restart | Durable state được restore | Lifecycle |
| **KMP-56** | Content URI read | URI ownership/permission đúng | File |
| **KMP-57** | Camera adapter release | Session/listener được release | Hardware |
| **KMP-58** | WorkManager constraints | Scheduling/retry policy đúng | Background |
| **KMP-59** | Compose/native view cleanup | Observer/controller được dispose | UI |
| **KMP-60** | Android target CI report | API/device/build identity đầy đủ | CI |

### 20.5. iOS integration và XCTest (KMP-61…KMP-72)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-61** | iosSimulatorArm64Test | Kotlin/Native tests chạy trên simulator | iOS |
| **KMP-62** | iosTest adapter contract | iOS implementation pass contract | iOS |
| **KMP-63** | Swift imports KMP framework | Framework link/API export thành công | Interop |
| **KMP-64** | XCTest calls shared API | Swift-facing result đúng | XCTest |
| **KMP-65** | Keychain adapter write/read/delete | Semantics đúng trên iOS | Security |
| **KMP-66** | iOS file URL persistence | File access/reopen đúng | Storage |
| **KMP-67** | iOS permission denied | Typed authorization state | Permission |
| **KMP-68** | Scene background/active | Lifecycle policy đúng | Lifecycle |
| **KMP-69** | AVFoundation session cleanup | Capture resource release | Hardware |
| **KMP-70** | Background URLSession recovery | Operation state reconcile | Background |
| **KMP-71** | XCTest UI launch flow | App host/launch integration đúng | UI |
| **KMP-72** | iOS CI report | Xcode/simulator/test identity đầy đủ | CI |

### 20.6. CI, reliability và release readiness (KMP-73…KMP-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **KMP-73** | Android and iOS required jobs | Không target nào bị skip âm thầm | CI |
| **KMP-74** | Toolchain version drift | CI phát hiện version mismatch | Build |
| **KMP-75** | Parallel tests with shared DB name | Isolation test phát hiện collision | Isolation |
| **KMP-76** | Flaky test rerun | First failure vẫn được lưu | Reliability |
| **KMP-77** | Test timeout | Failure report có diagnostics | Reliability |
| **KMP-78** | Clean checkout build | Không cần local generated state | Reproducibility |
| **KMP-79** | Release-like Android/iOS build | Shared framework/app link thành công | Release |
| **KMP-80** | Release gate summary | PASS/FAIL/BLOCKED/NOT_RUN theo từng target | Governance |

### 20.7. Mẫu ghi test result

```text
TEST ID: KMP-xx
COMMIT / BRANCH: [...]
SOURCE SET / TASK: [...]
TARGET / RUNTIME: [...]
OS / DEVICE / SIMULATOR: [...]
KOTLIN / GRADLE / AGP / XCODE: [...]
EXPECTED: [...]
OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / SKIPPED / N/A
REPORT / LOG: [...]
LIMITATION / OWNER: [...]
```

Không đánh PASS cho test design chưa chạy. Nếu Android pass nhưng iOS chưa chạy, report tổng thể phải thể hiện iOS NOT_RUN/BLOCKED.

## 21. Bài thực hành tổng hợp A–L

Các nhánh dưới đây là **tình huống độc lập**, không cộng dồn dữ kiện. IDs và dữ liệu là synthetic. Với mỗi nhánh, người học cần tự xác định source set, dependency, target task, test evidence và limitation trước khi đọc phần tự đối chiếu.

### 21.1. Nhánh A — commonTest pass trên Android, chưa chạy iOS

**Đề:** CI PR chỉ chạy Android JVM unit tests. Dashboard hiển thị “shared tests green”, nhưng iOS simulator job chưa được cấu hình.

**Tự đối chiếu:** Trạng thái chỉ chứng minh Android/JVM test compilation pass. Thêm iOS target test task trên macOS/Xcode runner và đặt required check. Không báo cross-platform pass trước khi iOS task chạy.

### 21.2. Nhánh B — commonMain vô tình import Android Context

**Đề:** Một use case dùng Context để đọc file nên commonTest compile được trên Android nhưng iOS target fail.

**Tự đối chiếu:** Tách capability thành interface/expect-actual phù hợp; commonMain chỉ dùng portable contract. Android/iOS adapter implement riêng; commonTest inject fake. Thêm compile check cho tất cả targets.

### 21.3. Nhánh C — Retry test flaky

**Đề:** Test retry dùng delay thật và đôi lúc fail trên CI runner chậm.

**Tự đối chiếu:** Dùng kotlinx-coroutines-test virtual time, inject dispatcher/scope và assert timeline deterministic. Không tăng timeout vô hạn hoặc thêm retry để che timing dependency.

### 21.4. Nhánh D — Android database pass, iOS driver chưa kiểm

**Đề:** Repository contract helper chỉ được gọi với Room adapter; iOS native driver chưa chạy cùng contract.

**Tự đối chiếu:** Gọi cùng helper với iOS adapter trong iosTest; bổ sung database reopen, migration và transaction tests trên Kotlin/Native simulator/device. Fake commonTest không thay integration.

### 21.5. Nhánh E — Swift không gọi được API KMP

**Đề:** commonTest và iosSimulatorArm64Test pass nhưng Swift app không import được generated framework.

**Tự đối chiếu:** Đây là framework/Xcode integration gap. Thêm XCTest target link framework, kiểm export visibility, framework name, architecture, linker settings và generated API. Kotlin/Native test pass không chứng minh Swift interop.

### 21.6. Nhánh F — iOS simulator task không chạy trên Windows

**Đề:** Developer Windows chạy Gradle task Android và muốn đánh dấu iOS tests pass vì commonTest source giống nhau.

**Tự đối chiếu:** Không suy diễn. Chạy iOS Kotlin/Native tests trên macOS/Xcode runner. Windows có thể chạy common/JVM/Android tasks theo setup; iOS simulator/XCTest cần Mac.

### 21.7. Nhánh G — Shared test dùng filesystem path tương đối

**Đề:** Test đọc fixture từ current working directory; pass local nhưng fail khi Gradle chạy từ CI subproject.

**Tự đối chiếu:** Dùng test resources/portable fixture loader được cấu hình trong project. Không giả working directory. Mỗi target phải có cách load resource tương ứng và cùng fixture bytes.

### 21.8. Nhánh H — iOS permission test chỉ dùng fake

**Đề:** commonTest fake trả Granted; team kết luận iOS Photos limited access đã hoạt động.

**Tự đối chiếu:** Fake chỉ kiểm shared policy. Thêm iOS permission adapter/device/simulator tests cho not-determined, denied, limited và Settings change theo OS support. Ghi limitation nếu simulator không mô phỏng đủ.

### 21.9. Nhánh I — Common contract nhưng semantics lệch

**Đề:** Android storage trả khi data đã commit; iOS adapter trả ngay sau khi enqueue async write. Cùng method name nhưng durability khác nhau.

**Tự đối chiếu:** Định nghĩa durability guarantee trong contract. Điều chỉnh adapter để semantics tương đương hoặc expose typed state/completion khác biệt. Chạy contract helper trên cả implementations.

### 21.10. Nhánh J — Tests chạy song song ghi cùng database

**Đề:** Một số CI runs fail do test cases dùng chung database name và cleanup race.

**Tự đối chiếu:** Tạo database/temp directory riêng theo test, cleanup trong finally, không dùng mutable global singleton. Chạy parallel stress để xác nhận isolation.

### 21.11. Nhánh K — Android pass, iOS compile fail sau dependency upgrade

**Đề:** Upgrade coroutines/serialization khiến iOS source set không compile dù Android tests pass.

**Tự đối chiếu:** Required iOS compile/test job phải chặn merge. Kiểm compatibility matrix, native target support và dependency constraints. Không rollback check iOS để giữ pipeline xanh.

### 21.12. Nhánh L — Release gate có test NOT_RUN

**Đề:** Tất cả shared tests pass trên Android, iOS job bị blocked do simulator runtime thiếu, release candidate sắp phát hành.

**Tự đối chiếu:** Báo BLOCKED cho iOS và đánh giá theo release policy/hard gates. Có thể cài simulator runtime hoặc dùng runner khác; nếu không thể, cần exception được phê duyệt, nêu rủi ro/target chưa kiểm. Không đổi status thành PASS.

### 21.13. Phiếu ghi kết quả thực hành

```text
STUDY: KOTLIN-MULTIPLATFORM-LAB-005
SCENARIO: [A-L]
REQUIREMENT:
  [...]
SOURCE SET(S):
  [...]
TARGET TASKS:
  Android: [...]
  iOS: [...]
TEST LEVEL:
  common / unit / integration / device / XCTest
FIXTURE / DEPENDENCIES:
  [...]
EXPECTED EVIDENCE:
  [...]
STATUS PER PLATFORM:
  Android: [...]
  iOS: [...]
LIMITATION / NEXT ACTION:
  [...]
```

Một kết quả tốt luôn tách trạng thái Android và iOS, nêu test level và chỉ kết luận trong phạm vi evidence đã thu thập.

## 22. Checklist trước khi merge và release

### 22.1. CommonTest

- [ ] commonMain không import platform APIs.
- [ ] commonTest dùng portable test dependencies.
- [ ] Cùng test source được compile/run trên Android và iOS targets cần hỗ trợ.
- [ ] Clock, UUID, dispatcher, storage và network được inject.
- [ ] Coroutines dùng test scheduler, không real sleep.
- [ ] Fixtures có version và deterministic.
- [ ] Test không phụ thuộc locale/timezone/current directory.
- [ ] Negative paths, cancellation và state transitions được kiểm.

### 22.2. Android

- [ ] Android target compile.
- [ ] Android unit tests pass.
- [ ] Instrumented tests chạy trên emulator/device phù hợp.
- [ ] Permission/lifecycle/storage/database adapter được kiểm.
- [ ] Background APIs và resource cleanup được kiểm theo scope.
- [ ] API level/device/build variant được ghi.

### 22.3. iOS

- [ ] iOS Kotlin/Native target compile.
- [ ] iOS simulator test task chạy trên macOS/Xcode.
- [ ] iosTest contract/platform tests pass.
- [ ] Swift/XCTest framework integration pass khi app export KMP framework.
- [ ] Permission, file, Keychain, lifecycle và native SDK được kiểm.
- [ ] Xcode/simulator/device/architecture được ghi.

### 22.4. CI/release

- [ ] Android và iOS jobs là required checks.
- [ ] Aggregate task đã xác minh bao gồm targets cần thiết.
- [ ] Toolchain/dependencies được pin.
- [ ] Reports/artifacts được lưu và scrub.
- [ ] NOT_RUN/BLOCKED không bị đổi thành PASS.
- [ ] Flaky failures có owner và remediation.
- [ ] Clean checkout/release-like build pass.
- [ ] Release gate có decision/evidence riêng theo platform.

## 23. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Nghĩ commonTest tự chạy trên mọi target | Chỉ một target có evidence | Chạy test task cho từng target |
| Chỉ chạy Android JVM tests | Không chứng minh iOS/Kotlin Native | Required iOS test job trên Mac |
| Gọi aggregate task mà không kiểm task graph | Có target bị bỏ qua | Liệt kê tasks và xác minh |
| Đặt Android API trong commonMain | iOS compile fail hoặc coupling | Interface/expect-actual + adapter |
| Đặt test platform-specific vào commonTest | Suite không portable | Chuyển đúng platform source set |
| Fake pass được xem là native integration pass | Bỏ sót SDK/driver behavior | Adapter integration/device tests |
| Test database bằng in-memory map | Không kiểm SQL/transaction/migration | Test engine thật trên mỗi platform |
| Dùng real clock | Flaky timing | Inject Clock |
| Dùng Thread.sleep | Chậm và timing-dependent | Virtual time/synchronization |
| Hardcode Dispatchers.IO | Scheduler không kiểm soát được | Inject dispatcher/scope |
| Test dùng real network | Không deterministic | Mock engine/test backend |
| Chỉ test JSON round trip | Cùng bug encoder/decoder có thể pass | Versioned external fixtures |
| Dùng path tương đối | Fail theo working directory | Test resources/portable loader |
| Test dùng global singleton | Test order/race | Per-test dependencies |
| Dùng chung database name | Parallel collision | Unique database per test |
| Bỏ cleanup trong finally | File/DB/listener tồn dư | Scoped cleanup |
| Không test cancellation | Job/observer vẫn chạy | Cancellation contract + adapter tests |
| Gọi Kotlin/Native test là XCTest | Nhầm test level | Tách native test và Swift XCTest |
| Compile iOS nhưng không chạy test | Không có runtime evidence | Run simulator test task |
| Chạy iOS task trên Windows | Không có Xcode/simulator | macOS runner |
| Không pin Xcode/Kotlin/Gradle | Environment drift | Pin toolchain |
| CI skip iOS khi thiếu simulator | False green | Required job + BLOCKED status |
| Retry flaky test không ghi first failure | Che lỗi | Preserve first failure and triage |
| Coverage cao được xem là quality | Assertion có thể yếu | Review behavior/branches |
| Chỉ test happy path | Không kiểm failure semantics | Permission/network/storage failure cases |
| Test shared code nhưng không test adapters | expect/actual divergence | Contract tests cho từng adapter |
| Ép Android/iOS implementation giống nhau | Bỏ qua OS semantics | Giữ cùng domain contract, platform behavior rõ |
| Chỉ test emulator camera | Không đại diện hardware | Physical device lane |
| Test UI cho mọi logic | Chậm, brittle | Unit/contract trước, UI cho critical flow |
| Report thiếu target identity | Không biết test chạy ở đâu | Ghi target/task/device/toolchain |
| Test NOT_RUN được coi là N/A | Release risk bị che | N/A phải có lý do/approval |
| Chạy test sau khi đã release | Feedback quá muộn | PR/merge/release gates |
| Không lưu xcresult/Gradle reports | Khó debug/audit | Upload sanitized artifacts |
| Fixture chứa production data | Privacy/security risk | Synthetic fixtures |
| Credentials nằm trong test code | Secret leak | CI secret store/test accounts |
| Upgrade dependency không chạy iOS | Native target regression | Matrix test cho cả targets |
| Test pass nhưng release build fail | Chưa kiểm link/signing/packaging | Release-like build validation |

## 24. Câu hỏi tự kiểm tra

1. commonTest khác androidUnitTest và iosTest ở mục tiêu nào?
2. Vì sao cùng một source test vẫn phải chạy trên từng target?
3. “commonTest pass” chứng minh điều gì và không chứng minh điều gì?
4. Android JVM test khác instrumented test như thế nào?
5. Kotlin/Native simulator test khác Swift/XCTest như thế nào?
6. Vì sao iOS test runner cần macOS/Xcode?
7. Source set hierarchy giúp chia sẻ test code ra sao?
8. Vì sao commonMain không được import Android Context hoặc UIKit?
9. Khi nào dùng expect/actual và khi nào interface injection dễ test hơn?
10. kotlin.test cung cấp những assertion portable nào?
11. kotlinx-coroutines-test giúp deterministic test thế nào?
12. Vì sao không dùng Thread.sleep trong retry tests?
13. Hardcoded Dispatchers.IO gây vấn đề gì với virtual time?
14. FakeNoteStore chứng minh được điều gì?
15. FakeNoteStore không chứng minh được điều gì về database thật?
16. Contract helper có thể được gọi từ platform tests như thế nào?
17. Vì sao cùng contract không yêu cầu Android/iOS có cùng implementation?
18. Serialization round trip có thể bỏ sót bug nào?
19. Vì sao cần versioned external JSON fixtures?
20. Test unknown fields và missing fields quan trọng thế nào?
21. Database migration cần chạy trên engine thật ở đâu?
22. Vì sao test database cần unique path/name?
23. Permission state cần nhiều hơn boolean như thế nào?
24. Những test nào cần Android emulator/device?
25. Những test nào cần iOS simulator hoặc physical device?
26. WorkManager và BGTaskScheduler cần test semantics nào?
27. Process death khác graceful cleanup test ra sao?
28. HTTP mock engine khác test backend integration như thế nào?
29. Vì sao test không nên gọi production API?
30. CI matrix cần job Android/iOS nào?
31. Aggregate Gradle task có thể gây hiểu lầm ra sao?
32. Vì sao iOS job phải là required check?
33. Toolchain nào cần pin trong KMP CI?
34. Những artifacts nào nên lưu sau test run?
35. Report cần ghi target/device/toolchain identity nào?
36. PASS, FAIL, NOT_RUN, BLOCKED, SKIPPED và N/A khác nhau thế nào?
37. Vì sao BLOCKED không được tính là PASS?
38. Coverage cao có bảo đảm test chất lượng không?
39. Flaky tests thường bắt nguồn từ đâu?
40. Khi nào test retry có ích và khi nào che bug?
41. Parallel test execution có thể làm hỏng fixture ra sao?
42. Vì sao cần test adapter thật ngoài commonTest fake?
43. Làm thế nào để kiểm Swift-facing KMP API?
44. Vì sao compile framework chưa đủ chứng minh XCTest integration?
45. Release-like build kiểm thêm điều gì ngoài unit tests?
46. Làm thế nào để chứng minh commonTest đã chạy trên cả Android và iOS?
47. Test fixture và test account cần bảo vệ privacy ra sao?
48. Khi nào physical device là hard requirement?
49. Nếu Android pass nhưng iOS NOT_RUN, report tổng thể nên ghi thế nào?
50. Evidence nào đủ để cho phép merge/release KMP feature trên cả hai nền tảng?

## 25. Kết luận: cùng test source, evidence riêng từng target

KMP giúp chia sẻ logic và test source, nhưng mỗi target vẫn có compiler, runtime, platform APIs và failure modes riêng. commonTest là nơi phù hợp để xác minh domain rules, reducers, serializers, repository contracts và use cases portable. Để kết quả có ý nghĩa, test phải deterministic, không phụ thuộc Android/iOS APIs, đồng thời inject clock, dispatcher, storage, network và các capabilities cần thiết.

Chạy cùng test source trên Android và iOS đòi hỏi chạy test task của từng target. Android JVM tests không thay instrumented tests; Kotlin/Native simulator tests không thay Swift/XCTest framework integration; simulator không thay physical device khi cần hardware evidence. Contract helpers có thể tái sử dụng để kiểm fake và native adapters, nhưng mỗi adapter vẫn cần integration tests ở runtime tương ứng.

CI nên có Android và iOS jobs riêng, toolchain được pin, required checks rõ, reports gắn target identity và trạng thái NOT_RUN/BLOCKED được thể hiện trung thực. Với máy Windows, có thể chạy các task JVM/Android phù hợp; iOS simulator/XCTest phải chạy trên macOS có Xcode. Release decision cần căn cứ vào evidence của từng nền tảng và mức rủi ro của feature.

Ma trận **80 ca KMP-01…KMP-80**, **12 nhánh thực hành A–L** và **50 câu hỏi tự kiểm tra** trong bài là học liệu/test designs tổng hợp, chưa được thực thi. Code snippets và Gradle workflow chưa được build/chạy trong repository. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** chia sẻ test source để giữ contract nhất quán; chạy test trên mọi target được hỗ trợ; kiểm platform integration tại nơi native behavior thực sự xảy ra; lưu evidence riêng Android và iOS. Chỉ khi cả hai nền tảng có bằng chứng phù hợp mới kết luận feature KMP đã được kiểm thử trên cả hai.
