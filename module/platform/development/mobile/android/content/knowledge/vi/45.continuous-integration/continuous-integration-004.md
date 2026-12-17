# Tách nguồn dữ liệu thử để pipeline không dùng dữ liệu thật

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **tích hợp liên tục (CI)** phải kiểm thử Android bằng dữ liệu giả, không dùng tài khoản, ghi chú, token hay cơ sở dữ liệu của người dùng thật.
2. Phân biệt **unit test với fake**, **integration test với MockWebServer/Room in-memory**, **Compose instrumentation test trên emulator** và **staging end-to-end test**.
3. Xác định các con đường mà dữ liệu thật có thể lọt vào pipeline: Retrofit base URL, Room file, DataStore, đăng nhập, WorkManager, SDK phân tích, Crashlytics, push, Google Play Billing và biến môi trường.
4. Thiết kế dependency injection để code Kotlin/Compose/ViewModel **không tự tạo Retrofit/Room production**, mà dùng những interface có thể thay trong test.
5. Tạo `FakeNotebookRepository` lưu dữ liệu vào bộ nhớ có phân vùng theo account, test deterministic và không có network thật.
6. Dùng Android **product flavors** hoặc dependency graph của test để tách build/nguồn dữ liệu; không coi đổi tên flavor là bằng chứng cách ly.
7. Dùng **MockWebServer** và HTTP client riêng cho test để xác minh request/response, đồng thời chặn redirect hoặc URL ngoài server giả.
8. Tạo Room **in-memory database** và DataStore file tạm trong kiểm thử; không tái sử dụng đường dẫn database/SharedPreferences của ứng dụng production.
9. Kiểm **WorkManager** bằng TestDriver, worker factory và fake backend, tránh worker chạy đồng bộ với account thật.
10. Cấu hình pipeline CI theo nguyên tắc **fail closed**, không cấp production credentials cho PR/test jobs, không bật quyền publish.
11. Kiểm tra task Gradle thực sự chạy đúng variant (`testMockDebugUnitTest`, `connectedMockDebugAndroidTest`) và hạn chế chuyện test vô tình dùng production graph.
12. Kiểm tra không chỉ UI đúng mà còn **không phát request ra production**, không tạo telemetry/crash report thật và không dùng dữ liệu thật trong logs/artifacts.
13. Xử lý những giới hạn khó: test host chạy MockWebServer cục bộ, HTTPS/redirect, fake state tràn giữa tests, dependency khởi tạo sớm và các SDK có đường mạng riêng.
14. Tạo bài kiểm thử hồi quy cho offline save, Room/outbox transaction, WorkManager retry, account A → B, lỗi 401/503 và xóa cache giữa các test.
15. Viết checklist và một mô hình workflow dễ audit, trong đó mọi đường gọi từ test phải kết thúc tại **fake/local test service** hoặc bị chặn.

## 1. Bối cảnh của bài học

Dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** xây dựng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn qua **ViewModel/Flow**, lưu trữ bằng **Room**, đồng bộ khi mất mạng với **WorkManager**, kiểm thử thiết bị, đo hiệu năng và phát hành qua **Google Play**.

Trong chương **Tích hợp liên tục**, chủ đề cụ thể là:

**“Tách nguồn dữ liệu thử để pipeline không dùng dữ liệu thật.”**

Một pull request đổi UI tìm kiếm hoặc sửa câu query Room thường kích hoạt CI: build APK, chạy JVM tests, khởi động emulator và kiểm Compose. Nếu các test lấy base URL mặc định từ production hoặc dùng file database từ một máy đã đăng nhập, CI có thể:

- Đọc hoặc cập nhật ghi chú có thật.
- Gửi command outbox tới máy chủ production.
- Lưu token, thông tin người dùng hoặc nội dung note vào log.
- Làm thay đổi analytics, Crashlytics, push hay dịch vụ thanh toán thật.
- Tạo kết quả kiểm thử phụ thuộc mạng/dữ liệu ngoài, nên hôm nay pass và hôm sau fail.

**Yêu cầu kiến trúc:** mặc định không có quyền đụng nguồn dữ liệu thật. Test chỉ dùng dữ liệu tổng hợp, tài khoản giả và dependency đã được kiểm soát.

### Tình huống nhất quán dùng xuyên suốt

| Dữ liệu | Giá trị giả |
| --- | --- |
| Tài khoản thử | **A** |
| Tài khoản khác | **B** |
| Note của A | `N01`, “Ghi chú thử nghiệm offline” |
| Note của B | `B01`, “Danh sách riêng của B” |
| Lệnh đồng bộ | `C01`, thuộc A/N01 |
| Trạng thái offline | N01 trong Room, C01 ở `PENDING` |
| Kết quả server giả | ACK `C01` khi test chủ động cho phép |
| Bộ test | JVM + Compose instrumentation + WorkManager test |
| Endpoint được phép | URL động của MockWebServer, hoặc fake không có HTTP |
| Endpoint không được phép | Bất kỳ API production hay tài khoản thật nào |

Tất cả dữ liệu trên **chỉ là fixture học tập**; không có `PRACTICE_CONTEXT` riêng được prime giao. Các tình huống phía cuối bài độc lập, không cộng dồn hành động giữa chúng.

## 2. Thế nào là “không dùng dữ liệu thật”?

Không dùng dữ liệu thật **không chỉ có nghĩa** đổi tiêu đề ghi chú thành “Test”.

Đòi hỏi đủ các lớp:

| Lớp | Phải bảo đảm |
| --- | --- |
| **Input** | Fixture được tạo có chủ đích; không copy dump có PII/secret |
| **Network** | Client test chỉ đến MockWebServer/host giả được cho phép |
| **Authentication** | Session/token giả; không tải OAuth credentials thật |
| **Local storage** | Room in-memory/file riêng, DataStore riêng, cleanup |
| **Background** | Worker dùng fake gateway và work scheduler test |
| **Analytics/Crash** | SDK thật không gửi sự kiện từ test |
| **Billing/Push** | Không mua hàng hoặc gửi notification production |
| **Artifacts** | Logs, screenshots, traces không chứa nội dung thực |
| **CI credentials** | PR jobs không có signing, publish, cloud/DB production keys |
| **Phân quyền** | Fake test A/B không biến thành chứng minh backend thật an toàn |

Một unit test pass khi dùng fake chỉ chứng minh logic trong test. Nó **không tự bảo đảm** mọi HTTP client khác trong ứng dụng đã bị chặn, hoặc người dùng thật được backend bảo vệ đúng.

## 3. Mô hình nguy cơ: những “đường thoát” không để ý

Giả sử CI chạy một Compose test:

```text
launch Activity
  -> Hilt tạo ViewModel
  -> Repository tạo Retrofit mặc định
  -> BuildConfig.API_BASE_URL trỏ production
  -> ViewModel refresh()
  -> GET /notes dùng token từ cached DataStore
  -> WorkManager chạy tiếp outbox cũ
  -> Crash/Analytics SDK tự gửi telemetry
```

Ngay cả khi **assertion cuối** chỉ tìm `Text("N01")`, đường side effect đã đi qua production từ trước.

### Các failure modes cần chủ động tìm

1. App bắt đầu HTTP trong `Application.onCreate()`, **trước khi test inject fake**.
2. Một ViewModel tự gọi `Retrofit.Builder()`, bỏ qua DI.
3. `BuildConfig` dùng default production URL khi biến test bị thiếu.
4. Repository fake nhưng **WorkManager** dùng real `WorkerFactory` và real backend.
5. Room test dùng `databaseBuilder(...,"notes.db")` với file của app target đã có dữ liệu.
6. Session test đọc DataStore/EncryptedSharedPreferences của app thật.
7. Test lưu kết quả bằng SDK Crashlytics/Analytics không được tắt.
8. API trả HTTP 302 redirect từ mock host sang domain ngoài.
9. CI secrets được đặt ở global env và có thể bị đọc từ PR code.
10. Smoke test “mặc định production nhưng không có token” vẫn thử kết nối đến host thật; **gửi request** đã vi phạm yêu cầu cách ly dù backend trả 401.
11. Gradle `build` gọi tất cả variants, một test hoặc build-time script không được cấu hình rõ có thể dùng environment sai.
12. Emulator còn dữ liệu từ job trước hoặc dùng snapshot có phiên đăng nhập cũ.

**Tư duy đúng:** coi mỗi con đường mạng/dữ liệu là một boundary cần chặn, không coi việc “test hiếm khi chạm production” là đủ.

## 4. Phân tầng test và nguồn dữ liệu tương ứng

| Tầng | Test cái gì? | Dữ liệu hợp lệ | Có truy cập production? |
| --- | --- | --- | --- |
| Unit/JVM | ViewModel, mapper, validation, retry policy | `FakeNotebookRepository`, clock/dispatcher giả | **Không** |
| HTTP integration/JVM | JSON contract, status, headers, retry | `MockWebServer` localhost | **Không** |
| Room instrumentation | DAO, transaction, Flow, migration | Room in-memory hoặc file test riêng | **Không** |
| Compose UI/instrumentation | Semantics, state, navigation, A/B | Fake injected bằng DI | **Không** |
| WorkManager test | Constraints, worker behavior | TestDriver, fake gateway, fake outbox | **Không** |
| Staging E2E | Contract với dịch vụ thử thật | Test tenant/staging data riêng, không PII | Chỉ **staging** có kiểm soát |
| Production smoke | Xác minh sau release | Có thể dùng synthetic canary riêng theo quy trình | **Không nằm trong PR/test CI mặc định** |

**Điểm ranh giới:** staging cũng là tài nguyên ngoài. Nó có thể chứa dữ liệu thật nếu dùng chung user tenant hoặc copy database production. Chỉ gọi staging là an toàn khi đã thực sự **tách tenant, credentials, lưu trữ, telemetry và quyền**.

## 5. Quy tắc fail closed: thiếu cấu hình nghĩa là không chạy

Một lỗi nguy hiểm:

```kotlin
// SAI: test quên cung cấp URL thì tự rơi về production.
val endpoint =
    System.getenv("TEST_API_URL")
        ?: "https://api.production.example"
```

Cách đúng trong test/integration:

```kotlin
data class TestEndpoint(
    val baseUrl: String
)

fun requireTestEndpoint(
    raw: String?
): TestEndpoint {
    require(!raw.isNullOrBlank()) {
        "Test endpoint is required; no production fallback"
    }
    return TestEndpoint(raw)
}
```

**Chỉ `requireNotNull` chưa đủ** nếu giá trị được cung cấp lại chính là production URL. Phải kiểm host/port/scheme của endpoint, định danh environment và **không cấp production credentials**.

### Ba lớp bảo vệ độc lập

- **Cấu hình build/test:** đúng flavor, đúng graph, rõ endpoint.
- **Chặn lúc chạy:** HTTP test client chỉ chấp nhận URL MockWebServer hợp lệ, không follow redirect đến host ngoài.
- **Hạ tầng:** CI egress policy/proxy/firewall (nếu có) và IAM để test job không thể đọc/ghi dữ liệu production.

Một lớp sai vẫn còn hai lớp còn lại. **Không có một flag `isTest=true` nào đủ để bảo đảm tất cả SDK không dùng production.**

## 6. Sơ đồ cách ly nguồn dữ liệu từ CI đến UI

```mermaid
flowchart TD
    PR["Pull request"] --> CI["CI job không có prod secrets"]
    CI --> TASK["Gradle task chỉ định variant mockDebug"]
    TASK --> TEST["Unit / Instrumented Tests"]
    TEST --> DI["Test Dependency Graph"]
    DI --> FAKE["In-memory FakeRepository"]
    DI --> ROOM["Room in-memory / isolated DB"]
    DI --> SERVER["MockWebServer localhost"]
    DI --> WORK["Test WorkManager + fake gateway"]
    DI --> SESSION["Fake Session A/B"]
    DI --> NOOP["No-op Analytics/Crash/Push"]
    SERVER --> NET["Strict allowlist + no redirects"]
    NET --> LOCAL["Chỉ HTTP local test server"]
    PROD[["Production API / DB / Credentials"]]:::unsafe
    CI -. "KHÔNG có đường gọi" .- PROD
    classDef unsafe fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
```

Đường nét đứt ở cuối là **yêu cầu phải xác minh**, không tự nhiên đúng chỉ vì bạn đã vẽ sơ đồ. Trong CI thực, kiểm cả các dependency nằm ngoài DI graph như SDK khởi tạo từ manifest, WorkManager auto-init, WebView và dịch vụ bên thứ ba.

## 7. Thiết kế fixture nhỏ nhưng đủ chẩn đoán

Fixture cần **có chủ ý, tái lập**, không copy từ database production:

```json
{
  "accounts": [
    {
      "accountId": "A",
      "notes": [
        {
          "noteId": "N01",
          "title": "Ghi chú thử nghiệm offline",
          "syncState": "PENDING"
        }
      ],
      "outbox": [
        {
          "commandId": "C01",
          "noteId": "N01",
          "type": "SAVE_NOTE",
          "state": "PENDING"
        }
      ]
    },
    {
      "accountId": "B",
      "notes": [
        {
          "noteId": "B01",
          "title": "Danh sách riêng của B",
          "syncState": "SYNCED"
        }
      ],
      "outbox": []
    }
  ]
}
```

### Các đặc tính cần giữ

- `accountId`, `noteId`, `commandId` là **khóa giả rõ ràng**, không phải giá trị hash lại từ production.
- Timestamp, revision, content length phải **cố định** khi chúng ảnh hưởng test.
- Không có email, access token thật, địa chỉ, số thẻ hoặc attachment URI thực.
- Có ít nhất hai account để kiểm **không trộn dữ liệu A/B**.
- Có note offline + command pending để kiểm Worker/Room.
- Có lỗi giả (401/503), kết quả rỗng và retry để không chỉ test happy path.
- Mỗi test tạo hoặc reset fixture; không phụ thuộc vào test khác đã chạy trước.

### Không dùng bản sao production đã “ẩn tên” mà chưa kiểm chứng

Xóa cột email chưa chắc đã loại PII: title/body, địa chỉ trong ghi chú, token đính kèm, tọa độ và metadata vẫn có thể nhạy cảm. Cách an toàn mặc định là **sinh dữ liệu tổng hợp từ đầu**, không lấy dump thật.

## 8. Tách interface Repository khỏi môi trường chạy

Đặt contract ở phần Kotlin dùng chung; chỉ implementation được thay theo environment.

```kotlin
import kotlinx.coroutines.flow.Flow

enum class SyncState {
    PENDING, SYNCED, CONFLICT, AUTH_REQUIRED
}

data class NoteSummary(
    val accountId: String,
    val noteId: String,
    val title: String,
    val syncState: SyncState
)

interface NotebookRepository {
    fun observeNotes(accountId: String): Flow<List<NoteSummary>>

    suspend fun saveLocal(
        accountId: String,
        noteId: String,
        newTitle: String
    )
}
```

Trong code production, `NotebookRepository` có thể phối hợp Room/outbox, và network sync có thể tách qua `SyncGateway`. Điểm quan trọng: **ViewModel không cần biết đang dùng backend production hay fake**, chỉ dùng contract.

### Contract vẫn phải biểu đạt đúng nghiệp vụ

- `saveLocal()` chỉ trả về sau transaction Room local đã commit.
- `SyncState.PENDING` không đồng nghĩa đã ACK server.
- Query phải scope theo `accountId`.
- Không cho test tùy ý bỏ authorization và rồi kết luận authz backend đúng.
- Fake phải đủ hành vi để phát hiện lỗi UI/logic mà test định kiểm, không chỉ luôn trả danh sách giống nhau.

## 9. Một fake Repository không có network và không có disk

Ví dụ fake hỗ trợ Flow, lưu state trong bộ nhớ và phân vùng account:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update

class FakeNotebookRepository(
    initialNotes: List<NoteSummary> = listOf(
        NoteSummary(
            accountId = "A",
            noteId = "N01",
            title = "Ghi chú thử nghiệm offline",
            syncState = SyncState.PENDING
        ),
        NoteSummary(
            accountId = "B",
            noteId = "B01",
            title = "Danh sách riêng của B",
            syncState = SyncState.SYNCED
        )
    )
) : NotebookRepository {

    private val notes = MutableStateFlow(
        initialNotes.groupBy { it.accountId }
    )

    override fun observeNotes(
        accountId: String
    ): Flow<List<NoteSummary>> =
        notes
            .map { it[accountId].orEmpty() }
            .distinctUntilChanged()

    override suspend fun saveLocal(
        accountId: String,
        noteId: String,
        newTitle: String
    ) {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())

        notes.update { current ->
            val ownNotes = current[accountId].orEmpty()
            val replacement = NoteSummary(
                accountId = accountId,
                noteId = noteId,
                title = newTitle,
                syncState = SyncState.PENDING
            )

            current + (
                accountId to (
                    ownNotes.filterNot { it.noteId == noteId } +
                        replacement
                )
            )
        }
    }

    fun resetTo(
        items: List<NoteSummary>
    ) {
        notes.value = items.groupBy { it.accountId }
    }
}
```

Fake này **không tạo Retrofit, không mở file DB, không lấy credential và không truy cập mạng**. Nó cho test chủ động tạo trạng thái của A/B.

### Ranh giới của fake

- Nó **không** triển khai Room transaction/outbox thật; hãy test Room ở tầng DAO/integration.
- Nó không giả lập tự động mọi constraint hay server behavior; đừng coi fake pass là chứng minh WorkManager/back-end.
- `saveLocal()` ghi title thành công ngay: với UI test cần giữ Loading, dùng thêm `CompletableDeferred` (mục sau).
- Nếu fake được scope singleton giữa nhiều tests, cần **reset** trong setup/teardown. Tốt hơn tạo instance mới mỗi test.
- `groupBy()` giúp ngăn trộn account trong fake, nhưng **không thay** authorization phía server.

## 10. Fake điều khiển kết quả để test UI Loading/Error

Để chứng minh Compose chờ thực sự và không dùng `Thread.sleep()`, cho Repository hoàn tất theo tín hiệu test:

```kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledNotebookRepository(
    private val delegate: NotebookRepository
) : NotebookRepository by delegate {

    val started = CompletableDeferred<Unit>()
    val release = CompletableDeferred<Unit>()

    override suspend fun saveLocal(
        accountId: String,
        noteId: String,
        newTitle: String
    ) {
        started.complete(Unit)
        release.await()
        delegate.saveLocal(accountId, noteId, newTitle)
    }

    fun succeed() {
        release.complete(Unit)
    }

    fun fail(error: Throwable) {
        release.completeExceptionally(error)
    }
}
```

Test dùng instance riêng rồi:

1. Gọi `saveLocal()` trong coroutine.
2. Đợi `started`, assert UI đang **SavingLocal**.
3. Gọi `succeed()` hoặc `fail(IOException("test failure"))`.
4. Đợi state phù hợp rồi assert.
5. Hủy test scope/cleanup.

Không có request production; lỗi chỉ do test tạo. **Nếu test cần nhiều lần save**, đừng tái sử dụng một `CompletableDeferred` đã hoàn tất; tạo gate theo request ID.

## 11. ViewModel chỉ làm việc qua interface

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface SaveUiState {
    data object Idle : SaveUiState
    data object SavingLocal : SaveUiState
    data object SavedLocal : SaveUiState
    data object Error : SaveUiState
}

class NoteEditorViewModel(
    private val repository: NotebookRepository,
    private val session: SessionProvider
) : ViewModel() {
    private val mutable =
        MutableStateFlow<SaveUiState>(SaveUiState.Idle)

    val state = mutable.asStateFlow()

    fun save(noteId: String, title: String) {
        val account = session.activeAccountId() ?: return

        viewModelScope.launch {
            mutable.value = SaveUiState.SavingLocal

            try {
                repository.saveLocal(account, noteId, title)

                // Báo lưu CỤC BỘ hoàn tất, không phải Synced.
                if (session.activeAccountId() == account) {
                    mutable.value = SaveUiState.SavedLocal
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (session.activeAccountId() == account) {
                    mutable.value = SaveUiState.Error
                }
            }
        }
    }
}
```

`SessionProvider` là abstraction của project; nên có **session generation**, không chỉ account ID, để response A cũ bị loại cả khi A đăng nhập lại. Đoạn này minh họa nguyên tắc phụ thuộc Repository interface và phân biệt SavedLocal/Synced; không phải giải pháp session hoàn chỉnh.

**Không được** viết:

```kotlin
// SAI: ViewModel tự tạo URL/client thật,
// bỏ qua mọi fake đã đăng ký cho test.
private val api = Retrofit.Builder()
    .baseUrl(BuildConfig.PRODUCTION_URL)
    .build()
    .create(NotesApi::class.java)
```

Nếu phần khởi tạo thật xảy ra ngay trong ViewModel hoặc static singleton, test graph **không thể thay thế dependency** bằng DI một cách chắc chắn.

## 12. Product flavors tách variant mock và prod

Một thiết kế Android Gradle Plugin Kotlin DSL mẫu:

```kotlin
android {
    buildFeatures {
        buildConfig = true
    }

    flavorDimensions += "backend"

    productFlavors {
        create("mock") {
            dimension = "backend"
            applicationIdSuffix = ".mock"
            versionNameSuffix = "-mock"

            // Một URL KHÔNG có server mặc định.
            // Test phải inject MockWebServer URL động.
            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"http://127.0.0.1:1/\""
            )
        }

        create("prod") {
            dimension = "backend"
            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://api.example.invalid/\""
            )
        }
    }
}
```

**Các địa chỉ ở đây đều là placeholder/học tập**; đặc biệt `example.invalid` không phải production endpoint. App sản xuất phải nhận URL phù hợp trong cấu hình release có kiểm soát, nhưng **CI test không được thử truy cập vào URL ấy**.

### Điều flavor giải quyết và không giải quyết

- `mockDebug`, `prodRelease` có thể tách source sets/resources/manifest/config.
- `applicationIdSuffix=".mock"` tạo sandbox ứng dụng khác trên thiết bị, giảm rủi ro đụng dữ liệu của prod app.
- Nhưng flavor **không tự thay** một singleton Retrofit production được hardcode.
- Nếu `mock` dùng URL localhost port 1 mà không inject server, kết nối fail, **không fallback sang production**.
- `prodRelease` cũng có thể được **build** trên CI để kiểm compile, nhưng test jobs mặc định không chạy app prod/cấp creds.
- Một release pipeline riêng cần approval/secret scope phù hợp và các bước phát hành được ủy quyền.

Không tự tạo “flavor thứ ba staging” nếu chưa có dữ liệu kiểm thử staging và IAM cách ly. Mục tiêu bài là **không dùng dữ liệu thật**, không phải có nhiều tên môi trường.


## 13. Source sets và Gradle tasks: chạy đúng variant

Một cấu trúc dự án minh họa:

```text
app/
  src/
    main/           # interface, ViewModel, UI, production-safe contracts
    mock/           # cấu hình mock, manifest/resources riêng nếu cần
    prod/           # cấu hình production, không dành cho PR test
    test/           # unit tests, fake, MockWebServer JVM
    androidTest/    # Room, Compose, WorkManager instrumentation tests
```

Khi product flavor `mock` và build type `debug` được bật, AGP tạo những task dạng:

```text
:app:assembleMockDebug
:app:testMockDebugUnitTest
:app:connectedMockDebugAndroidTest
```

Cú pháp task cụ thể có thể phụ thuộc plugin/module/variant filters. Nếu một project chưa khai báo flavor `mock`, các task đó sẽ không tồn tại. Bài chỉ hướng dẫn thiết kế; **chưa sửa Gradle files hoặc chạy build**.

### Không dùng một task quá rộng khi cần giới hạn dữ liệu

Một job CI chỉ cần mock unit test không nên chạy chung mọi flavor không phân biệt:

```text
# Dễ bị chạy cả tasks/variants không nằm trong phạm vi test:
./gradlew test

# Rõ mục tiêu hơn với setup của bài:
./gradlew :app:testMockDebugUnitTest
```

`:app:assembleMockDebug` kiểm build của variant an toàn. **Gradle build không phải runtime test**; một script build/plugin vẫn có thể đọc credential hoặc kết nối ngoài. Vì vậy cần audit Gradle init/scripts, quyền job và dependency resolution, không kết luận “không chạy app = không có network nào”.

### Quy tắc source set

- `src/main` chứa interface và hành vi domain, không hardcode secret.
- `src/mock` phải có implementation hoặc cấu hình test-only đúng mục tiêu; **không để fallback** sang `src/prod`.
- `src/test` dùng JVM fake, không dựa vào emulator.
- `src/androidTest` dùng Android context với target variant tương ứng.
- Test module chạy variant `mockDebug` chỉ dùng **test-only DI graph**; các service ngoài DI vẫn phải được kiểm.
- Không dùng tên `staging` hay `mock` như giấy phép bypass security policy.

## 14. Production Repository và test Repository thay bằng Hilt

Một ví dụ production dùng Hilt binding:

```kotlin
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

@Module
@InstallIn(SingletonComponent::class)
abstract class NotebookRepositoryModule {
    @Binds
    abstract fun bindNotebookRepository(
        impl: RoomNotebookRepository
    ): NotebookRepository
}
```

`RoomNotebookRepository` cần được khai báo với constructor/injection phù hợp của dự án, ví dụ nhận Room DAOs; không tạo HTTP client riêng trong ViewModel.

Đối với **instrumentation test dùng Hilt**, có thể thay module production:

```kotlin
import dagger.Binds
import dagger.Module
import dagger.hilt.components.SingletonComponent
import dagger.hilt.testing.TestInstallIn

@Module
@TestInstallIn(
    components = [SingletonComponent::class],
    replaces = [NotebookRepositoryModule::class]
)
abstract class FakeNotebookRepositoryModule {
    @Binds
    abstract fun bindNotebookRepository(
        impl: InjectedFakeNotebookRepository
    ): NotebookRepository
}
```

Implementation test:

```kotlin
import javax.inject.Inject

class InjectedFakeNotebookRepository @Inject constructor() :
    NotebookRepository by FakeNotebookRepository()
```

`FakeNotebookRepositoryModule` và implementation test phải nằm trong **test source sets** được Hilt plugin áp dụng. `@TestInstallIn` thay module trong các Hilt test graphs đúng phạm vi; cần cấu hình test runner và Hilt instrumentation như tài liệu hiện hành. **Đừng đặt test replacement trong main/release source set**.

### Một replacement có thể chưa đủ

Nếu production graph còn:

- `RemoteSyncGateway` dùng Retrofit thật;
- `SessionProvider` đọc token thật;
- `AnalyticsClient`, `CrashReporter` khởi tạo SDK;
- WorkerFactory tạo real worker;
- App startup initializer tự đồng bộ;

thì thay **chỉ một Repository** không cách ly tất cả. Kiểm và thay **mọi boundary có side effect** đang được scenario kích hoạt.

### Định danh instance fake đúng cách

Ở ví dụ trên `InjectedFakeNotebookRepository` bọc một instance `FakeNotebookRepository` mới. Nếu test cần **điều khiển** cùng fake instance đang được ViewModel dùng, bind một `@Singleton` fake hoặc cung cấp reference qua Hilt injection và reset trong setup. Không tạo một fake ở test function nhưng UI lại nhận **fake khác** qua DI graph rồi nghĩ `fake.succeed()` đang giải phóng UI.

## 15. Hilt instrumentation tests: test graph phải sẵn trước UI

Một test Hilt thường dùng:

```kotlin
import dagger.hilt.android.testing.HiltAndroidRule
import dagger.hilt.android.testing.HiltAndroidTest
import org.junit.Before
import org.junit.Rule
import org.junit.Test

@HiltAndroidTest
class NotebookFlowInstrumentedTest {
    @get:Rule(order = 0)
    val hiltRule = HiltAndroidRule(this)

    @Before
    fun inject() {
        hiltRule.inject()
    }

    @Test
    fun appUsesFakeData() {
        // Tạo Activity/Composable sau khi test graph
        // đã được cấu hình và inject đúng.
        // Đọc Repository fake từ graph; không gọi prod endpoint.
    }
}
```

Đây là **khung Hilt test**, không phải một test hoàn chỉnh: cần test application/runner đúng phiên bản Hilt, Activity host (nếu kiểm Compose), đúng module replacement, và assertion. Tránh mở Activity trước khi DI graph test được dựng nếu Activity `onCreate()` có side effects.

### Tách logic thuần khỏi Android graph khi có thể

Nếu test chỉ kiểm phân vùng account hoặc trạng thái Loading, **đừng bắt emulator chạy toàn Activity/Hilt**. Dựng trực tiếp ViewModel/controller và fake trong JVM test. Instrumentation chỉ cần cho những khả năng thực sự cần Android runtime: Room, WorkManager, Compose UI, permission/lifecycle.

### Thay production module theo test riêng

Hilt có cơ chế `@UninstallModules` kết hợp test-specific modules cho một test class theo khả năng thư viện. Cách này linh hoạt nhưng dễ tạo chi phí compilation và cấu hình phức tạp. `@TestInstallIn` thích hợp khi một fake thay toàn bộ module trong nhiều tests; lựa chọn dựa trên phạm vi mong muốn.

## 16. MockWebServer: network local thay vì API thật

Fake hoàn toàn loại bỏ HTTP nên không phát hiện lỗi encode URL, headers, JSON parser hoặc HTTP status. Khi test contract HTTP, hãy dùng **MockWebServer**.

Ví dụ dùng API **MockWebServer 4.x**; nhánh 5.x có package API khác nên phải theo phiên bản đã ghim trong project:

```kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

interface NotesApi {
    @retrofit2.http.GET("v1/notes")
    suspend fun getNotes(
        @retrofit2.http.Query("account") account: String
    ): NotesPayload
}

data class NotesPayload(
    val items: List<NotePayload>
)

data class NotePayload(
    val id: String,
    val title: String
)

fun createTestNotesApi(
    server: MockWebServer
): NotesApi {
    val base = server.url("/")
    val client = OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .addInterceptor(
            OnlyTestServerInterceptor(
                allowedHost = base.host,
                allowedPort = base.port
            )
        )
        .build()

    return Retrofit.Builder()
        .baseUrl(base)
        .client(client)
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(NotesApi::class.java)
}
```

Các type response được khai báo trong bài; server test cần `server.start()` và trả JSON phù hợp. Trong app thật, backend **không được tin** tham số `account` từ client làm bằng chứng phân quyền: auth token/server session phải quyết định quyền truy cập.

### Không hardcode port

`MockWebServer` chọn port động sau `start()`; nên lấy `server.url("/")`. Port cố định có thể bị test khác chiếm, gây flaky.

### JVM và Android emulator có địa chỉ khác nhau

- **JVM test trên host:** `server.url("/")` thường là loopback của host chạy test.
- **Android instrumentation chạy MockWebServer ngay trên thiết bị/emulator:** `server.url("/")` trỏ loopback của **thiết bị**, phù hợp nếu client Android cũng nằm trên thiết bị.
- **Server chạy trên host, app chạy trong Android emulator:** `127.0.0.1` của emulator **không phải** loopback host; thường cần gateway emulator như `10.0.2.2`, port forwarding hoặc test network setup riêng.
- Không hardcode `10.0.2.2` cho **thiết bị vật lý** hoặc cho JVM; nó không đại diện mọi môi trường.

Vì vậy chỉ lấy URL thực được dựng trong fixture đúng nơi server chạy, rồi inject vào client. Không dựa một URL test chung cho mọi môi trường.

## 17. Chặn endpoint không được phép ở HTTP client test

Một bảo vệ quan trọng là **HTTP allowlist có hiệu lực khi chạy**.

```kotlin
import okhttp3.Interceptor
import okhttp3.Response

class OnlyTestServerInterceptor(
    private val allowedHost: String,
    private val allowedPort: Int
) : Interceptor {

    override fun intercept(
        chain: Interceptor.Chain
    ): Response {
        val url = chain.request().url

        check(
            url.host == allowedHost &&
                url.port == allowedPort &&
                (url.scheme == "http" ||
                    url.scheme == "https")
        ) {
            "Unexpected outbound host/port in test"
        }

        return chain.proceed(chain.request())
    }
}
```

Với `createTestNotesApi()`, client đã tắt tự đi theo HTTP redirects. Nếu MockWebServer gửi `302 Location: https://production...`, client **không tự gửi request tiếp** tới domain đó qua redirect.

### Hạn chế mà bạn phải biết

- Interceptor này chỉ kiểm **những request đi qua OkHttpClient đó**. Một SDK tạo client riêng có thể bỏ qua.
- So host + port chính xác tốt hơn chỉ nhìn chuỗi `contains("localhost")`; các tên như `localhost.attacker.invalid` không được coi local.
- Nếu server thay hostname qua DNS/IPv6, cần thiết kế allowlist theo môi trường chứ không bỏ kiểm.
- Với HTTPS test cần certificate/TLS fixture hợp lệ; **không tắt kiểm chứng TLS toàn app** để thử mạng.
- Với URL host giả nhưng redirect không bị chặn, một **application interceptor** có thể không được gọi lại cho mỗi follow-up redirect; tắt redirects hoặc kiểm từng network request đúng chỗ.
- Không cho production network client dùng interceptor “chỉ test host”, và không đưa một bypass kiểu `allowAnyHost = true` vào release.
- Chỉ dựa vào interceptor app chưa thể bảo đảm **zero egress** tuyệt đối: cần network policy/firewall/proxy ở CI và audit các SDK/Gradle plugins khác khi yêu cầu nghiêm ngặt.

**Fail closed ở đường HTTP test:** nếu URL production bị inject nhầm, test phải **fail trước khi gọi socket**, chứ không “gọi rồi hy vọng nhận 401”.

## 18. HTTP test kiểm đúng dữ liệu và không ra host thật

Một test JVM ví dụ:

```kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import kotlinx.coroutines.runBlocking
import java.util.concurrent.TimeUnit

class NotesHttpContractTest {
    @Test
    fun getNotesUsesLocalMockServer() = runBlocking {
        val server = MockWebServer()
        server.start()

        try {
            server.enqueue(
                MockResponse()
                    .setResponseCode(200)
                    .setHeader(
                        "Content-Type",
                        "application/json"
                    )
                    .setBody(
                        """{"items":[{"id":"N01","title":"Ghi chú thử nghiệm offline"}]}"""
                    )
            )

            val api = createTestNotesApi(server)
            val payload = api.getNotes("A")

            assertEquals(
                "N01",
                payload.items.single().id
            )
            assertEquals(
                "Ghi chú thử nghiệm offline",
                payload.items.single().title
            )

            val recorded = server.takeRequest(
                5,
                TimeUnit.SECONDS
            )
            assertNotNull(recorded)

            assertEquals("GET", recorded?.method)
            assertEquals(
                "/v1/notes",
                recorded?.requestUrl?.encodedPath
            )
            assertEquals(
                "A",
                recorded?.requestUrl?.queryParameter("account")
            )
            assertEquals(1, server.requestCount)
        } finally {
            server.shutdown()
        }
    }
}
```

Kiểm `RecordedRequest` cho phép xác nhận request thực đã đến server **local**. Tuy nhiên **không đủ chứng minh toàn app không phát request nào khác**: một SDK bên thứ ba, worker hoặc static init vẫn có thể dùng client riêng.

### Trường hợp response 503, 401 và timeout

Dùng `MockResponse.setResponseCode(503)` để kiểm retry policy; `401` để kiểm auth-required trong fake session; dùng dispatcher/latch để giữ response rồi release có kiểm soát. Không dùng production API làm “máy chủ giả” và không chờ `Thread.sleep()` đoán khi nào response sẽ đến.

## 19. Room test phải có database riêng

Một test DAO/transaction cần Room thật để kiểm SQL, nhưng **không được mở file database của app production**.

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import org.junit.After
import org.junit.Before

class NotebookRoomTest {
    private lateinit var database: NotebookDatabase

    @Before
    fun setup() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        database = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()
    }

    @After
    fun teardown() {
        database.close()
    }
}
```

`NotebookDatabase` là RoomDatabase type của project; ví dụ chỉ minh họa setup/teardown. Dữ liệu in-memory không sống qua đóng DB và không đụng `notes.db` của app thật.

### Những điểm cần test cho offline-first

1. Ghi `NoteEntity(A,N01)` và `OutboxCommand(A,C01)` trong cùng transaction.
2. Query `observeNotes("A")` chỉ có N01; `observeNotes("B")` chỉ có B01.
3. Lỗi insert outbox làm rollback note update.
4. Room Flow phát trạng thái PENDING sau commit.
5. WorkManager chưa ACK thì note vẫn PENDING.
6. Sau fake ACK hợp lệ, Room transaction mới chuyển SYNCED.
7. Migrate schema vẫn giữ note/outbox; migration test là **bài riêng** có file DB fixture test, không tái sử dụng DB từ thiết bị người dùng.

### In-memory không giải quyết toàn bộ vấn đề

- Một test khác có thể vẫn mở `Room.databaseBuilder(context, ..., "production.db")` nếu DI chưa thay.
- ContentProvider/App Startup có thể tự mở database trước khi test setup.
- Test runner có thể chạy nhiều class trên cùng target app/emulator; cần cleanup state ngoài Room in-memory.
- In-memory DB giúp bảo vệ dữ liệu local trong test đó, **không chặn network của Worker**.
- Không lấy app Room DB từ production làm input của migration test; tạo database fixture giả theo schema cũ.

## 20. DataStore, SharedPreferences và file attachments

Room chưa phải nơi duy nhất giữ thông tin phiên. App có thể dùng:

- Proto/Preferences DataStore chứa setting, account ID, token metadata.
- SharedPreferences/EncryptedSharedPreferences.
- App-private `filesDir` chứa tệp đính kèm.
- URI grant từ Storage Access Framework.
- Cache của image loader hoặc network client.

### Cách ly theo test

- Tạo **file test riêng** dưới thư mục được kiểm soát (temp/test context) hoặc test scope data store.
- Dùng một instance DataStore phù hợp cho mỗi file, đóng/cancel scope để không xung đột singleton per file.
- Không copy file từ `/data/data/<real_app_id>` hoặc backup thực.
- Mỗi test tạo attachment bytes giả, MIME/size xác định; cleanup trong teardown.
- Không yêu cầu quyền truy cập ảnh/tệp thật hoặc đồng bộ lên cloud chỉ để kiểm UI attachment.
- Nếu test chọn URI, sử dụng `ContentProvider` fixture/test FileProvider hoặc fake `ContentResolver` phù hợp, không tự lấy file riêng tư của máy.

### Đừng khởi tạo DataStore test bằng token thật

Ngay cả khi backend đã mock, token thật có thể lọt vào log, crash report hoặc header do interceptor khác. Fake session nên trả **giá trị không có ý nghĩa xác thực**, và một test bảo vệ nên đảm bảo HTTP request đến mock **không có Production Authorization token**.

## 21. Tách SessionProvider, auth và quyền account

Một interface riêng:

```kotlin
data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

interface SessionProvider {
    fun activeSession(): SessionSnapshot?
    fun activeAccountId(): String? =
        activeSession()?.accountId
}

class FakeSessionProvider(
    var current: SessionSnapshot? =
        SessionSnapshot("A", generation = 1L)
) : SessionProvider {
    override fun activeSession(): SessionSnapshot? = current
}
```

Fake này dùng để **test app logic**, không phải mô phỏng toàn bộ OAuth/refresh token hay bảo đảm backend phân quyền đúng.

### Test A → B

```text
T0: Fake session A generation=1
T1: A bấm Lưu N01, fake Repository giữ response
T2: Fake session -> null (logout)
T3: Fake session B generation=2
T4: Mở gate của response A
Expected:
  B không thấy N01 hoặc "đã lưu A"
  Room/cache thuộc account B không bị ghi từ A
  WorkManager không gửi C01 với token B
```

**Không chỉ so `accountId` khi commit kết quả**: người dùng có thể logout rồi login lại A, nên một response cũ vẫn mang accountId A. Cần thêm session generation/request ID khi state sống qua các phiên.

### Không nâng cấp fake thành “bỏ qua auth” ở backend

Test giả giúp kiểm session lifecycle, nhưng backend production vẫn phải xác thực mọi request, kiểm quyền với note và account theo danh tính do server kiểm chứng. Không dùng test bypass trong production client.

## 22. WorkManager: test phải kiểm soát cả factory và scheduler

Worker thường chạy **sau** khi Compose test đã kết thúc click, có thể dùng dependency graph khác ViewModel. Nếu test chỉ thay Repository trong Activity nhưng worker vẫn là production worker, pipeline có thể gửi C01 tới API thật.

Tầng test phải kiểm:

- `WorkManager` được khởi tạo bằng cấu hình test, không dùng production auto-initializer.
- `WorkerFactory` trong test tạo worker với **fake sync gateway**.
- Worker chỉ đọc DB/outbox fixture, đúng account A.
- Network constraints và initial delay được điều khiển bởi TestDriver.
- Không có một WorkRequest tồn tại từ test trước trên device/emulator.
- `Result.success()` không đồng nghĩa backend đã ACK N01, cần kiểm trạng thái Room/outbox.

### API WorkManager testing (khung minh họa)

```kotlin
import androidx.work.Configuration
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import androidx.test.core.app.ApplicationProvider
import android.content.Context

fun initializeWorkerTest(
    fakeWorkerFactory: androidx.work.WorkerFactory
): WorkManager {
    val context =
        ApplicationProvider.getApplicationContext<Context>()

    val config = Configuration.Builder()
        .setWorkerFactory(fakeWorkerFactory)
        .build()

    WorkManagerTestInitHelper.initializeTestWorkManager(
        context, config
    )

    return WorkManager.getInstance(context)
}
```

`fakeWorkerFactory` phải được project/test triển khai. Khi cần dùng `WorkManagerTestInitHelper.getTestDriver(context)` rồi `setAllConstraintsMet(id)`, `setInitialDelayMet(id)`. API/khả năng cụ thể phụ thuộc phiên bản WorkManager.

**Cảnh báo:** `initializeTestWorkManager` phải chạy trước khi WorkManager được production initializer khởi tạo; cần test manifest/config phù hợp. Nếu app đã tự tạo WorkManager từ `Application.onCreate()`, test không thể “hoán đổi” instance toàn cục một cách đáng tin chỉ bằng gọi helper muộn.

## 23. Giữ các SDK ngoài mạng ở chế độ no-op

Ngoài Retrofit, ứng dụng có thể có các SDK tự gửi dữ liệu:

| SDK/Subsystem | Thay trong test | Điều cần khẳng định |
| --- | --- | --- |
| Analytics | `NoOpAnalytics` | Không có event thật |
| Crash reporting | `NoOpCrashReporter` | Không upload error dump |
| Push/FCM | Fake token provider/receiver | Không gửi notification production |
| Billing | Fake billing gateway / Play test environment khi cần | Không mua/gán quyền lợi thật |
| Remote Config | In-memory config | Không download remote config |
| Image/network loader | Fake bitmap/cache hoặc local server | Không request CDN người dùng |
| OAuth | Fake session/sign-in provider | Không lấy production token |
| Files/cloud storage | Fake storage adapter | Không đọc/upload attachment thật |
| Telemetry/performance | Local recorder | Không đẩy event tới dashboard thật |

### No-op implementation đơn giản

```kotlin
interface AnalyticsClient {
    fun track(eventName: String)
}

class NoOpAnalytics : AnalyticsClient {
    override fun track(eventName: String) = Unit
}
```

Ở một số test, **recording fake** tốt hơn no-op để assert đã phát đúng event mà không gửi mạng:

```kotlin
class RecordingAnalytics : AnalyticsClient {
    val events = mutableListOf<String>()
    override fun track(eventName: String) {
        events += eventName
    }
}
```

Không cần bật SDK analytics thật trong PR CI chỉ để xem một `track()` được gọi hay chưa.

### Kiểm manifest/app startup

Một số SDK auto-init qua `ContentProvider` hoặc AndroidX Startup **trước** Hilt test graph. Vì vậy audit:

- Manifest merge của `mockDebug` (providers/services/receivers).
- SDK config resources theo variant.
- InitializationProvider entries và startup initializers.
- WorkManager auto-initialization.
- Scheduled alarms/notifications và WebView/network loaders.

**Chỉ DI không bảo đảm mọi SDK đã được thay** nếu chúng có lifecycle riêng.

## 24. Network Security Config không phải cơ chế thay dữ liệu

Để MockWebServer dùng HTTP local trên Android emulator/device, ứng dụng có thể cần cấu hình cleartext test-only tương thích API/target SDK.

### Thiết kế an toàn

- Chỉ cho phép HTTP local test khi cần và **chỉ trong variant/test cấu hình tương ứng**.
- Production sử dụng HTTPS/TLS đúng chuẩn, không tắt certificate validation.
- Nếu cần certificate self-signed trong test HTTPS, dùng test CA hoặc TLS fixture **chỉ** trong client test.
- Không đặt `android:usesCleartextTraffic="true"` toàn bộ production chỉ vì MockWebServer thuận tiện.
- Không dùng một TrustManager chấp nhận mọi chứng chỉ trong code main/release.
- Không bỏ xác minh hostname hoặc thêm wildcard `*.example.com` để “chữa” URL sai.

### Chú ý đường kết nối Android emulator

Nếu MockWebServer chạy trong emulator, HTTP loopback có thể cần quyền cleartext phù hợp. Nếu server chạy trên CI host và emulator gọi `10.0.2.2`, đây là một host test khác phải được allowlist đúng setup. Không sửa production network-security-config để phục vụ test host.

### Cách kiểm đơn giản

Một test cố inject URL production vào **client test** phải fail **trước khi tạo socket**. Test redirect 302 ra ngoài phải không follow. Đây là lớp bảo vệ ứng dụng; còn test job phải không có production credentials và khi cần có egress restriction ở hạ tầng.


## 25. CI workflow mẫu: PR chỉ chạy mock data

Ví dụ một **GitHub Actions** workflow cho job build + JVM tests của variant `mockDebug`. Đây là **YAML minh họa trong bài học**, chưa được thêm vào repository:

```yaml
name: Android fake-data checks

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  mock-unit:
    runs-on: ubuntu-latest
    env:
      NOTEBOOK_ENV: mock
      TEST_ALLOW_REAL_API: "false"

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: android-actions/setup-android@v3

      - uses: gradle/actions/setup-gradle@v4

      - name: Fail closed on unsafe environment
        shell: bash
        run: |
          test "$NOTEBOOK_ENV" = "mock"
          test "$TEST_ALLOW_REAL_API" = "false"

      - name: Assemble + run mock JVM tests
        run: |
          ./gradlew --no-daemon \
            :app:assembleMockDebug \
            :app:testMockDebugUnitTest
```

### Đây là một mẫu, không phải file triển khai nguyên xi

- Job đang dùng Java 17 **như ví dụ**; phải chọn JDK tương thích Android Gradle Plugin/Kotlin của project.
- Các action versions cần được **kiểm tra tính tương thích** và ở CI sản phẩm nên pin theo **commit SHA** đã review, không phụ thuộc tag có thể thay đổi.
- Gradle Wrapper phải nằm trong repository, được review; dependency lock/verifications giúp chống sửa dependency ngoài ý định.
- `ubuntu-latest` có thể cập nhật image; khi cần kết quả benchmark/perf tái lập, dùng runner/image/version cố định hơn.
- `android-actions/setup-android` thiết lập SDK theo khả năng action; test module/SDK packages cần có đủ.
- Workflow **không định nghĩa `secrets.*`** và không có lệnh publish Google Play, upload analytics hay chạy backend production.
- Hai biến `NOTEBOOK_ENV`/`TEST_ALLOW_REAL_API` là **dấu hiệu cấu hình**, không phải hàng rào bảo vệ duy nhất. App code + network guard + IAM mới tạo cách ly thực.
- Gradle vẫn cần tải Maven dependencies từ các repository được phép, khác với truy cập **API dữ liệu sản phẩm**. Khi cần zero-unknown-egress, dùng runner network policy/caches có kiểm soát.

**Một workflow không an toàn nếu chỉ đổi tên job thành “mock”.** Nó phải chọn đúng variant, đúng DI graph và không có tài nguyên production.

## 26. Instrumentation test trên emulator trong CI

Compose/Room/WorkManager instrumentation tests cần Android runtime. Một job **riêng** có thể dùng emulator action và chỉ gọi `connectedMockDebugAndroidTest`.

Ví dụ phần bổ sung vào workflow:

```yaml
  mock-android:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    env:
      NOTEBOOK_ENV: mock
      TEST_ALLOW_REAL_API: "false"

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: android-actions/setup-android@v3
      - uses: gradle/actions/setup-gradle@v4

      - name: Run mock instrumentation tests
        uses: reactivecircus/android-emulator-runner@v2
        with:
          api-level: 35
          target: google_apis
          arch: x86_64
          script: |
            ./gradlew --no-daemon \
              :app:connectedMockDebugAndroidTest
```

**Đây là đoạn `jobs:` bổ sung**, không phải một workflow đầy đủ có thể đứng độc lập. Phiên bản action, API image, quyền tăng tốc phần cứng/KVM và Gradle task phải được kiểm theo hạ tầng thực tế.

### Chặn “emulator bẩn”

- Khởi tạo emulator riêng cho job/test, không dùng snapshot có account hoặc token thật.
- Cài APK `mockDebug` với applicationId sandbox riêng.
- Test setup seed dữ liệu A/B và teardown dọn WorkManager, DB, cache, fake sessions.
- Hilt test runner phải chạy graph test, không graph production.
- Test assertion đầu tiên có thể kiểm **sentinel giả** `N01`; nếu sentinel không có, phải fail.
- MockWebServer chạy local đúng network namespace.
- Tắt/no-op services tự gửi bên ngoài và kiểm merged manifest phù hợp variant.

### Không chạy end-to-end production trong cùng job

Một job PR nên có ý nghĩa **không có quyền production**. Nếu team cần chạy smoke ở hệ thống staging biệt lập, tạo job/workflow khác với quyền staging giới hạn, dữ liệu tổng hợp và approval phù hợp; không dùng credential sản phẩm vì “tiện sẵn”.

## 27. Phân quyền CI: một test không thể làm điều không được cấp quyền

Những quy tắc quan trọng để giảm tác hại khi test chạy sai code:

1. **Không cung cấp production API key, OAuth refresh token, service-account JSON, DB password, signing key hoặc Play publishing credential** trong PR CI jobs.
2. Giới hạn token workflow ở mức **read-only** khi chỉ cần checkout/build/test.
3. Không dùng `pull_request_target` để checkout và chạy code từ PR không tin cậy trong job có secrets hoặc quyền ghi.
4. Tách release/publish workflow, chạy ở branch/commit được kiểm, protected environment và approval khi cần; các quyền production phải chỉ xuất hiện tại job/thời điểm thật sự cần.
5. Dùng secret manager/OIDC credential ngắn hạn và phân quyền nhỏ nhất cho **workflow phát hành riêng** khi được ủy quyền.
6. Với staging, dùng account/tenant thử tách khỏi production, quyền chỉ tới staging và TTL/cleanup.
7. Không ghi secrets vào Gradle command-line, environment dump, test snapshots hoặc artifacts.
8. Review dependency/action supply chain: source code PR có thể thay script và đọc bất kỳ secret nào job được cấp.
9. Không giả định vì GitHub không chuyển secrets tới fork PR trong một số trường hợp thì mọi event/action đều an toàn; kiểm **đúng event và runner configuration**.
10. Bảo vệ credentials của runner tự host và workspace cache, không để PR không tin cậy thừa hưởng `~/.gradle` hoặc credential helper của production.

### Điều chỉnh tư duy bảo vệ

**Kẻ gây lỗi có thể không ác ý.** Một lập trình viên thêm `NotesApiFactory.default()` khiến UI test dùng URL thật cũng nguy hiểm khi job có quyền production. **Quyền job rỗng + runtime guard** giảm hậu quả của lỗi vô tình.

## 28. Negative test: thử trỏ production phải bị chặn

Chỉ assert rằng MockWebServer đã nhận request N01 là chưa đủ. Thêm một test **cố tình đưa URL ngoài allowlist** và chứng minh nó bị từ chối **trước network I/O**.

```kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import org.junit.Assert.assertThrows
import org.junit.Test

class TestNetworkGuardTest {
    @Test
    fun unexpectedHostIsRejectedBeforeSocket() {
        val client = OkHttpClient.Builder()
            .followRedirects(false)
            .followSslRedirects(false)
            .addInterceptor(
                OnlyTestServerInterceptor(
                    allowedHost = "127.0.0.1",
                    allowedPort = 12345
                )
            )
            .build()

        val request = Request.Builder()
            .url("https://api.example.invalid/v1/notes")
            .build()

        assertThrows(IllegalStateException::class.java) {
            client.newCall(request).execute().use {
                error("Unexpected request was allowed")
            }
        }
    }
}
```

`example.invalid` là domain không hợp lệ dành cho minh họa, **không phải máy chủ production**. Nếu guard hoạt động, code không tiến tới lookup/socket cho host đó. Không chạy test kiểu này với domain production thật, vì mục tiêu chính là **không gửi bất kỳ traffic nào tới sản phẩm**.

### Test redirect

Tạo MockWebServer trả:

```http
HTTP/1.1 302 Found
Location: https://api.example.invalid/v1/notes
```

Với `followRedirects(false)`, response phải giữ 302; client **không mở request thứ hai**. Có thể assert `server.requestCount == 1`, nhưng để chứng minh không có traffic ở nơi khác cần egress monitoring hoặc chính sách chặn mạng ở hạ tầng.

### Kiểm host không được nhúng vào source

CI cũng có thể kiểm cấu hình source/build artifact bằng quy tắc do team định nghĩa, nhưng **grep không đủ**: URL có thể được ghép ở runtime hoặc nằm trong dependency. Kết hợp static review, test guard, DI inspection và network egress logging.

## 29. Tín hiệu kiểm tra không có production egress

Một bằng chứng tốt có **hai chiều**:

- **Positive evidence:** test thật sự gọi MockWebServer và chỉ nhận fixture.
- **Negative evidence:** các cố gắng truy cập host ngoài được chặn, không có production credentials trong job, và network policy/logs không thấy outbound API sản phẩm.

### Mức độ tin cậy

| Bằng chứng | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| FakeRepository không có code network | Flow/logic qua fake không tạo socket | SDK/worker khác |
| MockWebServer requestCount > 0 | HTTP fixture được dùng | Không có client khác gọi ra ngoài |
| Test interceptor reject host | Các call đi qua client đó bị chặn | Retrofit/OkHttp khác, WebView, SDK |
| Mock/prod flavors | Tách cấu hình của build đã chọn | Mọi singleton/test graph đã đúng |
| PR job không có secrets | Không có production credentials được cấp qua job | Endpoint công khai có thể nhận anonymous requests |
| Runner egress denylist/allowlist | Chặn một lớp network outbound ngoài policy | Các exception/runner khác chưa được audit |
| Code review/manifest inspection | Phát hiện auto-init không mong muốn | Runtime behavior dưới mọi tình huống |
| Staging/test tenant tách biệt | Giới hạn dữ liệu có thể truy cập | Mã test có thể vẫn sai business logic |

### Không tuyên bố “zero production calls” chỉ từ một test

Nếu yêu cầu bảo mật ở mức kiểm chứng tuyệt đối, cần xác định rõ **phạm vi, log và cấp độ mạng**: outbound từ Android emulator, JVM Gradle process, container, runner và các SDK phụ trợ. Một OkHttp interceptor không quan sát được hết các process này.

**Báo cáo có giới hạn:** “Trong các đường HTTP đã thử với client được inject, tất cả request chỉ tới MockWebServer; job không được cấp production credentials; network policy của runner được cấu hình chặn API sản phẩm” đáng tin hơn “CI chắc chắn không bao giờ đụng production” khi chưa kiểm toàn bộ.

## 30. Kiểm soát retry, background sync và queue cũ

Tính năng offline-first thường tạo command trước khi có mạng:

```text
A tạo N01 -> Room note PENDING
Outbox thêm C01 (owner=A)
WorkManager enqueue SyncNotebookWorker
Mạng offline -> Work bị trì hoãn
CI/emulator bật mạng -> Worker chạy
```

Nếu Worker đang dùng graph production, nó có thể gửi C01 thật ngay khi emulator có mạng.

### Giao thức an toàn

1. Test lưu C01 vào **Room in-memory/test DB**.
2. WorkerFactory test dùng `FakeSyncGateway` không có socket.
3. TestDriver chủ động thỏa constraint trong đúng test.
4. Fake gateway trả ACK giả cho C01 hoặc lỗi giả 503.
5. Repository xác minh command ID/owner trước khi cập nhật SYNCED.
6. Assert A/N01 được SYNCED sau ACK, B/B01 không thay đổi.
7. Cleanup WorkManager/database sau test.
8. Khi fake báo lỗi mạng, assert PENDING/RETRY thay vì đánh dấu SYNCED.
9. Khi account chuyển A → B, command C01 không được gửi bằng token B.
10. Không để retry vô hạn giữ CI job treo: fake điều khiển completion và test timeout hữu hạn.

**WorkInfo.State.SUCCEEDED không tự bằng backend ACK.** Có thể worker báo success vì không còn command cần làm, hoặc do policy park command cần đăng nhập. Kiểm trạng thái **Room/outbox** mới xác nhận nghiệp vụ.

## 31. Dữ liệu test phải được reset giữa các ca

Một nguồn flaky thường gặp là giả lập “tự nhiên” có state chung:

- Test 1 thêm N02 vào fake singleton.
- Test 2 kỳ vọng chỉ có N01, nhưng N02 vẫn còn.
- Test 3 logout A; Test 4 khởi động khi session còn null.
- WorkManager work request từ test trước vẫn còn queue.
- MockWebServer còn request/response từ case trước.
- DataStore file test được tái sử dụng giữa các class.
- Compose test chụp screenshot với title từ lần trước.

### Quy trình mỗi test

```text
Before:
  create unique FakeRepository or reset()
  create fake Session(A,generation=1)
  new in-memory Room / fresh test DataStore
  new MockWebServer with dynamic port
  configure test WorkerFactory/WorkManager
  assert no prod secrets and mock variant

Test:
  perform one scenario
  assert state + account scope + expected request

Finally/After:
  release any test gates/latches
  cancel test coroutine scopes/work where appropriate
  shutdown MockWebServer
  close Room
  remove test temporary files safely
  reset global/session/singleton SDK test state
```

**Cleanup quan trọng nhưng không được xóa đường dữ liệu không thuộc test.** Nếu dùng Android `context.deleteDatabase(name)`, `name` phải là **tên database thử riêng**. Không gọi xóa chung app/user storage trong runner đang chứa dữ liệu thật.

### Test song song và singleton

Nếu tests chạy parallel, không dùng một `object FakeSession` toàn process mà các test cùng sửa. Dùng instance riêng/unique names, test DI scope cô lập hoặc điều khiển execution; đừng “sửa” race bằng `Thread.sleep()` giữa test classes.

## 32. Bảo vệ logs, screenshots và artifacts của CI

Kể cả khi không gọi production, **artifacts** có thể lộ dữ liệu nếu fixture vô tình dùng nội dung người dùng thật.

Không lưu:

- Auth token, cookie, Authorization header, signing key.
- Note title/body/attachment từ production.
- SQL dump của Room app thật.
- Google Play credential JSON hoặc service-account material.
- Screenshot khi account thật đăng nhập.
- URL có query chứa email/account secret.
- Tập tin trong `filesDir` lấy từ thiết bị cá nhân.

Chỉ dùng:

- Synthetic note IDs/titles như N01/C01.
- Event codes, trạng thái PENDING/SYNCED/RETRY.
- HTTP status/request path của server giả, không raw secrets.
- Unit test reports, benchmark traces từ fixture.
- Redacted stack traces có chính sách retention phù hợp.

### Những điều chỉnh CI

- Giới hạn quyền xem/download artifacts và thời hạn lưu.
- Không bật `set -x` hoặc dump toàn bộ `env` trong job có secret.
- Không upload toàn bộ emulator home/data directory.
- Review screenshot/golden files trước khi commit.
- Không đưa vào CI logs thông tin lấy từ user-facing bug report chưa được làm sạch.
- Tắt SDK analytics/crash upload trong test graph **trước** khi Activity/Worker khởi tạo.

## 33. Ma trận kiểm thử cách ly theo từng đường dữ liệu

| ID | Tầng | Hành động | Kỳ vọng cách ly |
| --- | --- | --- | --- |
| I01 | JVM | ViewModel mở A/N01 | Fake trả đúng N01, không HTTP |
| I02 | JVM | ViewModel mở B/B01 | Không xuất hiện N01 của A |
| I03 | JVM | User lưu A/N01 offline | Fake state PENDING, không server |
| I04 | HTTP | GET notes bằng NotesApi | MockWebServer thấy đúng request |
| I05 | HTTP | Gắn URL ngoài allowlist | Fail trước socket |
| I06 | HTTP | Mock trả 302 ra ngoài | Không follow tới domain khác |
| I07 | HTTP | Mock trả 503 | Error/retry theo policy, không fallback |
| I08 | Room | Ghi Note + Outbox C01 | Transaction trên in-memory DB |
| I09 | Room | Outbox insert lỗi | Rollback, không đụng DB file thật |
| I10 | Room | observe A/B | Không lẫn account |
| I11 | DataStore | Đọc token/session fixture | Không lấy token production |
| I12 | Compose | Mở Home trong emulator | Hilt test graph chứa fake |
| I13 | Compose | Lưu N01, fake giữ response | Loading rồi SavedLocal theo gate |
| I14 | WorkManager | Enqueue command C01 | WorkerFactory fake, không socket |
| I15 | WorkManager | Thỏa network constraint | Fake ACK, không production |
| I16 | WorkManager | Retry lỗi 503 giả | Không gửi request thật hoặc loop vô hạn |
| I17 | Session | A logout, B login | Response A không cập nhật UI B |
| I18 | Analytics | UI event click/save | Recording/NoOp, không telemetry |
| I19 | Crash | Fake exception | Không upload crash event thật |
| I20 | Gradle/CI | Chạy PR tasks | Chỉ variant mockDebug, không secrets |
| I21 | Emulator | Reset fixture giữa tests | Không có state/snapshot cũ |
| I22 | Artifacts | Upload reports | Không có PII/token |
| I23 | Build | Build prodRelease độc lập nếu cần | Compile-only, không chạy production API |
| I24 | Infrastructure | Audit egress | Mọi network ngoài policy bị chặn/ghi nhận |

**Mỗi test chỉ chứng minh phạm vi của chính nó.** Không dùng một test I04 pass để đánh dấu toàn ma trận hoàn thành.

## 34. Chống các lối tắt khiến pipeline “xanh giả”

### Trường hợp 1: fallback khi thiếu fixture

```kotlin
// SAI: fake không có note thì dùng Repository thật.
return fake.lookup(id) ?: productionRepository.fetch(id)
```

Sửa: fixture thiếu là **test failure**, không phải quyền truy cập production.

### Trường hợp 2: test dùng live service vì “dữ liệu staging cũng giả”

Nếu staging dùng chung database production hoặc token có quyền xuyên tenant, nhãn “staging” không đủ. Xác minh network, IAM, DB, logs và tài khoản **cách ly thật**.

### Trường hợp 3: tắt cả security ở production

Bỏ kiểm TLS, bật cleartext toàn app hoặc dùng token giả cho mọi build sẽ làm an toàn sản phẩm tệ hơn. Test bypass chỉ tồn tại trong test/mock source set và không vào release.

### Trường hợp 4: chỉ tắt WorkManager bằng một Boolean

Worker đã enqueue có thể chạy trước khi flag được set, hoặc process khác dùng worker graph riêng. Chặn bằng **test initialization, WorkManager test configuration, WorkerFactory và network policy**.

### Trường hợp 5: “không có secrets nên gọi production URL cũng không sao”

Sai. Một endpoint public có thể ghi analytics, tiêu tốn quota, làm nhiễm logs, gây load hoặc mở thông tin được phép truy cập anonymous. Yêu cầu bài học là **không phát production request**, không chỉ không có credential.

### Trường hợp 6: dùng dữ liệu thật đã xóa email

Note body, attachments, IDs, location, event logs và search queries có thể tái nhận diện. Ưu tiên **synthetic fixtures** từ đầu.

### Trường hợp 7: pipeline dùng test data nhưng artifact vẫn là release

Một test script accidentally gọi Google Play publisher có thể phát hành artifact hoặc tiêu thụ API quota nếu job có creds. Release workflow tách khỏi PR test, quyền publish chỉ cấp nơi được kiểm và có authorization.

### Trường hợp 8: chỉ xem màu xanh của CI

CI pass không chứng minh không có request âm thầm từ SDK/Worker. Cần negative tests, network instrumentation/egress policy và review manifest/DI bindings.


## 35. Bài thực hành: pipeline chỉ dùng dữ liệu thử

### Dữ kiện chung

Ứng dụng sổ tay Android có:

| Thành phần | Dữ liệu bài tập (giả) |
| --- | --- |
| UI | Jetpack Compose + ViewModel/StateFlow |
| Local store | Room và outbox |
| Đồng bộ nền | WorkManager |
| Tài khoản thử | A và B |
| Note của A | N01 — “Ghi chú thử nghiệm offline” |
| Note của B | B01 — “Danh sách riêng của B” |
| Lệnh outbox | C01, thuộc A/N01, `PENDING` |
| HTTP server test | MockWebServer local, port động |
| Android test variant | `mockDebug` |
| CI PR permissions | Read-only, không có prod credentials |
| Storage/session | Room in-memory và FakeSessionProvider |
| External SDK | No-op hoặc recording adapter |

**Các tình huống A–L độc lập** và luôn bắt đầu lại từ dữ liệu nền trên. Không cộng dồn thao tác logout, response, retry hay các lỗi giữa từng câu. Tất cả là fixture tổng hợp, không lấy từ tài khoản thật.

### Câu A — production fallback

`TEST_API_URL` không được đặt. Code lấy URL production mặc định và gọi GET không có token; server trả 401. Có chấp nhận được vì không đọc được dữ liệu không? Nên sửa thế nào?

### Câu B — fake Repository nhưng analytics vẫn gửi

Home nhận FakeNotebookRepository, nhưng Application tự khởi tạo Analytics SDK và gửi event sang môi trường production. Test vẫn pass. Mức độ cách ly đã đạt chưa?

### Câu C — chứng cứ MockWebServer

Test thấy `server.requestCount == 1` và RecordedRequest là GET notes của A. Kết quả này chứng minh những gì và chưa chứng minh được gì?

### Câu D — HTTP redirect

MockWebServer trả 302 Location trỏ đến host ngoài allowlist. Client đang tự follow redirect. Chặn như thế nào và assert ở đâu?

### Câu E — Room đọc nhầm database

Test mở file `notes.db` có thể đã tồn tại trong target app, thay vì dùng in-memory database. Vì sao không an toàn? Cần đổi cách setup và cleanup ra sao?

### Câu F — WorkerFactory bị bỏ quên

Activity dùng fake nhưng Worker được factory production tạo, gọi API thật khi emulator có mạng. Phải thay thế các boundary nào?

### Câu G — account A sang B

A đang lưu N01; A logout rồi B login; response A hoàn tất cuối cùng. UI, Repository/Room và WorkManager phải giữ những bất biến nào?

### Câu H — secret nằm trong PR job

Workflow ghi `NOTEBOOK_ENV=mock` nhưng cũng cấp `PROD_SERVICE_ACCOUNT` cho cả job. Việc chưa gọi SDK production có làm cách làm này an toàn không?

### Câu I — staging copy từ production

Team dựng staging từ bản sao production rồi xóa email. Dữ liệu này đã an toàn dùng trong CI chưa?

### Câu J — chọn Gradle task

Một job dùng `./gradlew test` nhưng project có nhiều flavors. Làm sao giới hạn test đúng variant?

### Câu K — Remote Config đòi internet

Tất cả Repository được fake, nhưng SDK Remote Config tự tải khi Application khởi chạy nên test chỉ pass khi runner có mạng. Có nên cấp internet tùy ý hay phải sửa boundary?

### Câu L — tuyên bố “zero production calls”

CI đã dùng fake, MockWebServer và read-only permissions, nhưng chưa kiểm auto-init manifest, WorkerFactory và network egress. Có thể tuyên bố tuyệt đối không bao giờ gửi production request không?

## 36. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không.** Một request đến production đã vi phạm boundary dù 401. Không có test endpoint phải fail closed; inject và verify URL của server giả. |
| **B** | **Chưa.** Cần no-op SDK, kiểm manifest auto-init và giám sát mọi outbound clients, không chỉ Repository. |
| **C** | Có bằng chứng client đang test đã gọi local server đúng request. Chưa chứng minh SDK/Worker/client khác không gọi ra ngoài. |
| **D** | Tắt auto-follow redirects hoặc kiểm từng hop; thêm allowlist host/port, assert không phát outbound thứ hai tới host lạ. |
| **E** | Có nguy cơ dùng dữ liệu tồn tại. Dùng Room in-memory hoặc test-only file/sandbox riêng, kiểm cleanup không đụng DB thật. |
| **F** | Thay WorkerFactory, test WorkManager initialization, DB/outbox, fake gateway/session, TestDriver và chặn network ngoài. |
| **G** | A result không được hiện trong B hoặc ghi scope B; C01 không dùng token B; check account + session generation. |
| **H** | **Không.** PR code có thể đọc secret được cấp. Xóa hoàn toàn production creds khỏi test job, tách release quyền hạn riêng. |
| **I** | **Chưa.** Note body, attachments, IDs, metadata còn có thể là PII. Sinh fixture tổng hợp từ đầu. |
| **J** | Dùng `:app:testMockDebugUnitTest` và `:app:connectedMockDebugAndroidTest` với variant/test graph đúng. |
| **K** | Thay Remote Config bằng test adapter/in-memory và kiểm auto-init, không cấp mạng không kiểm soát để che lỗi. |
| **L** | **Chưa.** Báo chính xác phạm vi đã kiểm, audit các đường ngoài DI và áp dụng egress policy/monitoring nếu cần bảo đảm mạnh hơn. |

### Bài lập trình tự kiểm

1. Tạo fake repository A/N01 và B/B01, giữ theo account.
2. Test Flow của A không chứa B01; Flow của B không chứa N01.
3. Tạo `ControlledNotebookRepository` giữ và release save bằng Deferred.
4. Test offline save khiến N01 PENDING, không tự SYNCED.
5. Dùng MockWebServer local cho GET /v1/notes và assert RecordedRequest.
6. Inject URL `example.invalid` để test host guard fail trước socket.
7. Mock redirect 302 ngoài host; assert client không follow.
8. Test Room in-memory ghi note và C01 atomically, rollback khi lỗi.
9. Test WorkerFactory fake xử lý C01 theo TestDriver, không gọi production.
10. Test session A logout → B login trước khi response A về.
11. Audit merged manifest/mockDebug để tìm SDK tự gửi network.
12. Viết report gồm phạm vi, bằng chứng, giới hạn và quyền job.

**Tiêu chí đạt:** mỗi đường test quan trọng dùng dữ liệu giả; không có credential production; các phép thử có assertion thật và chặn đường gọi ngoài policy.

## 37. JVM test hoàn chỉnh cho fake account isolation

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeNotebookIsolationTest {
    @Test
    fun aAndBHaveIndependentNoteLists() = runTest {
        val repository = FakeNotebookRepository()

        assertEquals(
            listOf("N01"),
            repository.observeNotes("A").first()
                .map { it.noteId }
        )
        assertEquals(
            listOf("B01"),
            repository.observeNotes("B").first()
                .map { it.noteId }
        )

        repository.saveLocal(
            "A", "N02", "Một bản nháp giả khác"
        )

        val a = repository.observeNotes("A").first()
        val b = repository.observeNotes("B").first()

        assertEquals(
            setOf("N01", "N02"),
            a.map { it.noteId }.toSet()
        )
        assertEquals(
            listOf("B01"),
            b.map { it.noteId }
        )
        assertEquals(
            SyncState.PENDING,
            a.single { it.noteId == "N02" }.syncState
        )
    }
}
```

Test này chứng minh **fake có account scope**, không tạo HTTP và có trạng thái PENDING. Nó **không chứng minh** query Room, Worker, SDK hoặc toàn bộ Hilt graph đã cách ly; cần các kiểm thử và egress controls khác.

### Khi cần kiểm tính bền qua restart

`FakeNotebookRepository` mất dữ liệu khi tạo instance mới, nên không đại diện Room persistence. Test reopen trên **test-only DB file** riêng, không dùng database của người dùng hoặc biến file test thành production backup.

## 38. Các lỗi thường gặp và cách phòng

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Test URL thiếu thì dùng production | Request ra ngoài | Fail closed |
| Chỉ đặt tên flavor mock | Graph thật vẫn dùng | DI replacement + runtime validation |
| ViewModel tự tạo Retrofit | Không thay fake được | Inject contract |
| Fake Repository, quên Worker | Background sync thật | Test WorkerFactory/gateway |
| App Startup tự init Analytics/Crash | Network ngoài test | Mock/no-op/disable trong test |
| Hilt test inject quá muộn | Activity đã side effect | Test graph sẵn trước launch |
| Test mở DB file cũ | Đọc hoặc sửa dữ liệu thật | In-memory/test DB riêng |
| DataStore dùng token từ device | Secret leakage | Test-only SessionProvider |
| Fake singleton không reset | Flaky giữa test cases | Instance riêng/reset fixture |
| Cùng ID N01 nhưng bỏ owner | Rò A/B | Account namespace + generation |
| MockWebServer hardcode port | Port conflict | Dynamic server.url |
| Dùng 127.0.0.1 của emulator gọi server ở host | Kết nối sai namespace | Host gateway/forwarding đúng setup |
| Allowlist dùng string.contains("localhost") | Có thể bị lừa hostname | Host/port exact comparison |
| Client auto-follow redirect | Gọi host khác | Disable redirects |
| Tắt TLS validation toàn app | Lỗ hổng bảo mật | HTTPS/test-only CA |
| Production creds cấp cho PR job | Có thể bị code đọc | No secrets, least privilege |
| Dùng `pull_request_target` với code PR | Supply-chain risk | Tách trust boundary |
| Staging copy data production | PII vẫn còn | Synthetic fixtures |
| UI test pass nhưng không xem request | Không biết side effects | Positive + negative evidence |
| CI artifacts chứa token/notes | Lộ thông tin | Redaction, retention |
| Gradle test task không rõ variant | Chạy sai graph | Variant-specific tasks |
| Test fail khi offline vì SDK phụ | Phụ thuộc network ngoài | No-op Remote Config/telemetry |
| Release credentials trong cùng test job | Rủi ro publish ngoài ý muốn | Separate protected workflow |
| Không cleanup server/Room/WorkManager | Flaky, rò trạng thái | finally/teardown |
| Bypass production authorization vì fake pass | Security bug | Authz backend test riêng |
| Kiểm “no production” bằng một interceptor | Bỏ sót clients khác | Egress + manifest/SDK audit |

## 39. Checklist nghiệm thu pipeline

- [ ] PR CI gọi đúng variant mockDebug, không dùng production runtime graph.
- [ ] Thiếu test endpoint hoặc fixture phải fail closed, không fallback.
- [ ] PR jobs không nhận service account, signing key, Play publishing key, token production.
- [ ] Workflow permissions được giới hạn read-only và không chạy untrusted code dưới quyền secrets.
- [ ] Source/Gradle/build actions và dependency trust đã được review.
- [ ] Synthetic fixture A/N01/B/B01/C01 không chứa PII.
- [ ] ViewModel phụ thuộc Repository/Session interfaces, không tự tạo production client.
- [ ] Hilt instrumentation dùng đúng test module replacements.
- [ ] Manifest/App Startup providers và SDK auto-init đã được audit.
- [ ] Analytics/Crash/Push/Billing/Remote Config dùng no-op/fake phù hợp.
- [ ] MockWebServer có URL/port động trong test network namespace.
- [ ] Strict host/port interceptor hoặc policy tương đương ngăn host lạ.
- [ ] Redirect 302 không gửi request tới domain ngoài allowlist.
- [ ] TLS/cleartext test settings không đi vào release variant.
- [ ] Room tests dùng in-memory hoặc test-only database.
- [ ] DataStore/SharedPreferences/attachments dùng test storage riêng.
- [ ] Session A/B và generation chống commit response cũ sang phiên mới.
- [ ] WorkManager có test factory, test config, TestDriver và fake gateway.
- [ ] Outbox C01 PENDING không tự thành SYNCED trước fake ACK.
- [ ] Có test success, lỗi, 401/503, retry và cancellation.
- [ ] Có kiểm trường hợp sai URL fail trước socket.
- [ ] Nếu yêu cầu mạnh, CI runner có network egress policy và giám sát.
- [ ] Không để token/PII xuất hiện trong logs, screenshots, traces và artifacts.
- [ ] DB/server/gates/scopes/WorkManager state được dọn sau test.
- [ ] Test không gọi production vì thiếu config hoặc vì lỗi fixture.
- [ ] Báo cáo phân biệt đường đã kiểm và chưa kiểm.
- [ ] Workflow phát hành Google Play tách khỏi PR test.
- [ ] Không coi fake test xanh là xác minh backend production authorization.
- [ ] Chưa mạo nhận đã chạy Gradle/QA từ bước chỉ soạn Markdown STEP 4.

## 40. Ghi nhớ

- **Không cấp production access cho CI test** là hàng rào mạnh hơn lời hứa “test sẽ không gọi production”.
- **Tách data source qua interface + DI**: fake cho UI/logic, MockWebServer cho HTTP, in-memory Room cho SQL/Flow.
- **Chặn fallback**: thiếu URL/fixture phải fail, không dùng production default.
- **Tách tài khoản A/B và session generation** để response cũ không gây lộ dữ liệu.
- **WorkManager, SDK Analytics/Crash/Push/Remote Config và manifest initializers** là các đường side effect khác Repository.
- **MockWebServer nhận request đúng không chứng minh mọi client đều an toàn**; thêm negative test, network policy/monitoring và audit graph.
- **Không dùng dữ liệu thật đã chỉ xóa email**; ưu tiên fixtures tổng hợp.
- **PR jobs không có secrets/publish quyền production**; phát hành là workflow riêng được bảo vệ.
- **Không dùng một tên flavor làm chứng chỉ bảo mật**; build, runtime graph, network, storage và logs đều phải được kiểm.
- **Pipeline tốt là pipeline lặp lại được, fail closed, có assertions và evidence đúng phạm vi**.

### Tài liệu tham khảo

- [Android Developers — Test your app](https://developer.android.com/training/testing): các mức kiểm thử Android.
- [Android Developers — Build variants](https://developer.android.com/build/build-variants): product flavors, source sets, Gradle variants.
- [Android Developers — Dependency injection](https://developer.android.com/training/dependency-injection): abstraction và test graph.
- [Android Developers — Hilt testing](https://developer.android.com/training/dependency-injection/hilt-testing): `@TestInstallIn`, test modules và runner.
- [Android Developers — Room testing](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory và integration tests.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestDriver và test WorkerFactory.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): semantics và test rules.
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config): test-only cleartext/TLS.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): local HTTP fixtures và RecordedRequest.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/): xác minh mạng qua OkHttp.
- [GitHub Docs — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): PR/secrets/permissions.
- [GitHub Docs — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions): jobs và events.
- [Gradle — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): bảo vệ nguồn build.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): data/credential safety.
