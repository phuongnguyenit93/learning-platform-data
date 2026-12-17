# Chặn phản hồi phiên A cập nhật màn hình tài khoản B

> **Chương:** Phiên và tài khoản  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức UI qua ViewModel và Flow, lưu dữ liệu qua Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

Ứng dụng ghi chú cho phép đăng nhập bằng nhiều tài khoản. Người dùng đang xem ghi chú riêng của **tài khoản A**, ứng dụng gửi yêu cầu tải danh sách ghi chú của A. Trước khi server trả kết quả, người dùng **chuyển sang tài khoản B**. Danh sách B được tải và hiển thị; vài giây sau, **response của A mới đến**. Nếu callback cũ không được kiểm soát, màn hình đang mang tên tài khoản B lại hiển thị **ghi chú riêng của A**.

Đây không chỉ là lỗi “danh sách nhảy về kết quả cũ”. Nó còn có thể là **lộ dữ liệu giữa các tài khoản trên cùng thiết bị**, gây nhầm lẫn quyền sở hữu ghi chú, sửa/xóa nhầm dữ liệu và đồng bộ sai tài khoản. Chặn nút bấm trong lúc tải hoặc chỉ kiểm tra tên hiển thị không giải quyết triệt để vấn đề.

Bài này trình bày một cơ chế **session identity + epoch (mã đời phiên) + cancellation + kiểm tra trước khi công bố kết quả**, đồng thời bảo vệ Room/cache, request HTTP, refresh token và WorkManager. Ví dụ sử dụng Kotlin, coroutine/StateFlow, ViewModel, Jetpack Compose và một API ghi chú giả định.

> **Phạm vi ví dụ:** A và B là hai tài khoản **giả định**, dữ liệu và ID do bài đặt ra. Backend phải xác thực người dùng và kiểm tra quyền với từng request; `accountId` ở phía client chỉ là **ngữ cảnh phân vùng và kiểm tra stale**, không thay cho authorization của server. `epoch` là mã đời phiên tạo mới mỗi lần đăng nhập/chuyển tài khoản, không phải access token. Bài dùng một session manager **trong một tiến trình Android** để minh họa; ứng dụng nhiều process, nhiều nguồn trạng thái hoặc đồng bộ sau restart cần điều phối bền vững bổ sung như đã chỉ rõ ở từng phần.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả chính xác race: gửi request của A, chuyển sang B, response A về muộn và ghi đè màn hình B.
2. Phân biệt **account ID**, **session epoch**, **access token**, **server authorization** và **revision của dữ liệu**.
3. Giải thích vì sao **hủy coroutine/HTTP request không phải là hàng rào đủ mạnh** khi API callback, cache hoặc Worker có side effect.
4. Thiết kế `SessionKey(accountId, epoch)` và guard để một response chỉ được công bố khi phiên phát yêu cầu vẫn là phiên đang hoạt động.
5. Dùng `collectLatest`/`flatMapLatest`, `StateFlow` và Compose lifecycle-aware collection để thay dữ liệu phiên khi người dùng đổi tài khoản.
6. Đặt hàng rào ở **cả tầng UI và tầng repository/cache**, không dùng bảng Room chung “latestNotes” thiếu khóa tài khoản.
7. Xử lý response 401/refresh token của A sau khi B đăng nhập mà không đăng xuất hoặc thay token của B.
8. Ngăn WorkManager của A đọc token hoặc ghi chú của B; giữ outbox theo đúng chủ sở hữu.
9. Viết kiểm thử có thể điều khiển response B về trước A, kể cả chuỗi **A → B → A**.
10. Kiểm tra thao tác logout, xóa/giữ cache theo chính sách, quay lại ứng dụng và hiển thị lỗi theo đúng phiên.

## 1. Timeline lỗi: response A về sau khi màn hình đã là B

Giả sử ứng dụng có hai tài khoản thử nghiệm:

| Tài khoản | ID dùng trong ví dụ | Ghi chú riêng |
| --- | --- | --- |
| A | `account-a` | `note-a1`: “Kế hoạch Kotlin” |
| B | `account-b` | `note-b1`: “Báo cáo dự án” |

Chuỗi sự kiện:

```text
t0  Đang đăng nhập A (phiên A#1).
t1  Request GET /notes của A bắt đầu, mạng chậm.
t2  Người dùng chọn B. Ứng dụng chuyển sang phiên B#2.
t3  Request GET /notes của B bắt đầu.
t4  Response B trả nhanh → danh sách B hiển thị.
t5  Response A trả chậm → callback A cố cập nhật cùng biến notes.

KẾT QUẢ SAI: Header "Tài khoản B" + item "Kế hoạch Kotlin" của A.
KẾT QUẢ ĐÚNG: Header "Tài khoản B" + item "Báo cáo dự án" của B.
```

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose
    participant VM as ViewModel
    participant API as Notes API
    U->>UI: Xem tài khoản A
    VM->>API: GET notes (A, epoch a1)
    U->>UI: Chuyển sang B
    UI->>VM: Kích hoạt epoch b1; bỏ dữ liệu A
    VM->>API: GET notes (B, epoch b1)
    API-->>VM: Response B đến trước
    VM->>UI: Content(B, b1)
    API-->>VM: Response A đến sau
    VM--xUI: Bỏ response A: epoch a1 != b1
```

Một phản mẫu có vẻ đơn giản nhưng rất nguy hiểm:

```kotlin
// SAI: hai callback độc lập cùng ghi vào danh sách chung.
fun loadNotes() {
    viewModelScope.launch {
        val notes = remote.loadNotes() // sử dụng "tài khoản hiện tại"
        _notes.value = notes            // không kiểm tra nguồn response
    }
}
```

Nếu `loadNotes()` được gọi khi A đang hoạt động rồi lại được gọi cho B, hai coroutine có thể hoàn tất **không theo thứ tự gửi**. Việc chỉ thay một biến `currentAccount = B` ở đầu màn hình không tự ngăn coroutine của A ghi vào `_notes`.

**Quy tắc an toàn:** mỗi kết quả phải mang hoặc được liên kết với **phiên khởi tạo yêu cầu**, và phải được kiểm tra ngay trước khi thay đổi state hay side effect. Người dùng chuyển tài khoản phải làm nội dung của phiên cũ **không còn được phép xuất hiện trên màn hình mới**.

## 2. Vì sao accountId chưa đủ: cần mã đời phiên

Một tài khoản không phải một phiên. Người dùng có thể:

1. Đăng nhập A lần thứ nhất.
2. Chuyển sang B.
3. Quay lại A, đăng nhập lại với credential mới.

Nếu chỉ làm:

```kotlin
if (requestAccountId == currentAccountId) {
    showNotes(response)
}
```

thì response từ **lần đăng nhập A đầu tiên** vẫn có thể được chấp nhận khi người dùng đã quay lại A ở **phiên A mới**. Dữ liệu đó có thể cũ, thuộc phạm vi quyền khác hoặc đến từ token đã bị thay thế.

### 2.1. Hai thành phần của SessionKey

```kotlin
// session/SessionKey.kt
data class SessionKey(
    val accountId: String,
    val epoch: String
)
```

- `accountId`: danh tính người dùng/tài khoản đã xác thực, dùng để phân vùng dữ liệu Room và chọn tài nguyên.
- `epoch`: mã tạo mới **mỗi lần kích hoạt phiên**; không tái sử dụng khi logout/relogin hoặc A→B→A.
- **Access token**: bí mật xác thực, được quản lý tại tầng auth riêng, không đưa vào `SessionKey` hiển thị trong UI, không log hay lưu vào saved state của Compose.
- **Server revision**: phiên bản nội dung ghi chú do backend cung cấp; không phải mã đời đăng nhập.

Ví dụ:

| Hành động | `accountId` | `epoch` |
| --- | --- | --- |
| Đăng nhập A | `account-a` | `a1` |
| Chuyển sang B | `account-b` | `b1` |
| Quay lại A | `account-a` | `a2` |
| Logout | Không có | Không có |

`a1` và `a2` là hai đời phiên khác nhau dù cùng account. Trong code, epoch có thể là UUID ngẫu nhiên thay cho các ký hiệu ngắn trong bảng; đừng sử dụng tên tài khoản hay `System.currentTimeMillis()` như một token chắc chắn không trùng.

### 2.2. Không dùng SessionKey làm bằng chứng bảo mật

`SessionKey(accountId, epoch)` là **hàng rào dữ liệu của client**, không phải một chữ ký số. Người dùng hoặc app đã bị sửa đổi vẫn có thể tạo chuỗi accountId tùy ý. Backend phải kiểm tra access token/session và quyền sở hữu tài nguyên của chính request. Client **không được** tin một `accountId` trong JSON response để tự cấp quyền truy cập dữ liệu.

### 2.3. “Đúng account” khác “đúng phiên”

Với một request đọc đơn giản, chính sách thông thường là **latest active session wins**: chỉ phiên đang hoạt động được công bố kết quả mới. Với dữ liệu cache cho tài khoản cũ, có thể lưu riêng theo account sau khi kiểm tra nguồn/revision phù hợp, nhưng **không bao giờ** ghi nó vào cache hoặc trạng thái đại diện cho tài khoản đang hoạt động B.

## 3. Hai vòng bảo vệ: hủy tác vụ và kiểm tra phiên trước khi commit

Không nên chỉ dựa vào một cơ chế.

| Cơ chế | Giải quyết điều gì? | Giới hạn |
| --- | --- | --- |
| `collectLatest` / `flatMapLatest` | Hủy luồng xử lý request cũ khi session mới được phát. | Chỉ bảo vệ những công việc tuân thủ cancellation; side effect ở callback/SDK ngoài coroutine vẫn có thể đến. |
| Hủy Retrofit/OkHttp call | Giảm request mạng vô ích và tài nguyên khi phiên thay đổi. | Request có thể đã đến backend; callback có thể được lên hàng đợi trước khi hủy. |
| Kiểm tra `SessionKey` trước khi publish UI | Chặn response A làm thay nội dung hiển thị khi B đang hoạt động. | Phải thực hiện ở **đúng ranh giới đồng bộ**, không check rồi chờ suspend trước khi ghi. |
| Key cache/Room theo `accountId` | Không ghi note A vào bảng/danh sách của B. | Nếu ghi từ response cũ vào cache A, vẫn phải xét revision để không đè bản A mới hơn. |
| Kiểm tra session khi xử lý 401/logout | Không để lỗi auth A đăng xuất phiên B. | Credential/token refresh cũng phải được gắn với phiên khởi tạo. |
| Server authorization | Ngăn client truy cập trái phép tài nguyên của account khác. | Không tự ngăn UI client hiển thị nhầm dữ liệu đã tải hợp lệ cho A. |

**Thứ tự đúng:** chuyển session → giao diện lập tức ngừng hiển thị dữ liệu phiên cũ → tác vụ đọc cũ bị cancel nếu có thể → mọi callback/response muộn đều kiểm tra session trước khi phát trạng thái → side effect Room/cache/Worker được phân vùng và kiểm soát độc lập.

Quan trọng: một mẫu như:

```kotlin
if (sessions.active.value == requestKey) {
    delay(100)                      // cửa sổ để chuyển tài khoản!
    _notes.value = response.notes // SAI: check đã hết hiệu lực
}
```

không có tính nguyên tử. Sau `delay`, session có thể đã đổi. Khi bảo vệ một bước publish, **kiểm tra và thay state phải nằm trong cùng đoạn đã tuần tự hóa**, không có suspension giữa hai thao tác. Phần tiếp theo dùng `Mutex` để diễn đạt điều đó rõ ràng.

## 4. SessionCoordinator: một nguồn sự thật về đời phiên đang hoạt động

Trong ví dụ, chỉ một thành phần được phép **kích hoạt hoặc kết thúc phiên**. Mỗi lần kích hoạt tạo một epoch mới; màn hình và repository quan sát cùng `StateFlow`.

### 4.1. Cài đặt đơn tiến trình bằng Mutex

```kotlin
// session/SessionCoordinator.kt
import java.util.UUID
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SessionCoordinator {
    private val guard = Mutex()
    private val _active = MutableStateFlow<SessionKey?>(null)
    val active: StateFlow<SessionKey?> = _active.asStateFlow()

    suspend fun activate(accountId: String): SessionKey =
        guard.withLock {
            require(accountId.isNotBlank())
            SessionKey(
                accountId = accountId,
                epoch = UUID.randomUUID().toString()
            ).also { key ->
                _active.value = key
            }
        }

    suspend fun signOut() {
        guard.withLock {
            _active.value = null
        }
    }

    suspend fun invalidateIfCurrent(
        key: SessionKey
    ): Boolean = guard.withLock {
        if (_active.value == key) {
            _active.value = null
            true
        } else {
            false
        }
    }

    suspend fun publishIfCurrent(
        key: SessionKey,
        publish: () -> Unit
    ): Boolean = guard.withLock {
        if (_active.value != key) {
            false
        } else {
            // Không suspend giữa kiểm tra và publish.
            publish()
            true
        }
    }

    suspend fun commitIfCurrent(
        key: SessionKey,
        shortCommit: suspend () -> Unit
    ): Boolean = guard.withLock {
        if (_active.value != key) {
            false
        } else {
            // Chỉ đặt một giao dịch NGẮN tại đây;
            // tuyệt đối không gọi mạng hoặc chờ người dùng.
            shortCommit()
            true
        }
    }
}
```

**Ý nghĩa của khóa:**

- `activate()`, `signOut()` và `publishIfCurrent()` được **tuần tự hóa** bởi cùng một `Mutex`. Không có cửa sổ chuyển từ A sang B giữa check và publish.
- `publishIfCurrent(A1)` sau khi `activate(B1)` hoàn thành trả `false`. Callback A1 không cập nhật state.
- `commitIfCurrent()` có thể bảo vệ một **Room transaction rất ngắn** nếu chính sách không cho phép response cũ ghi cache. Đặt toàn bộ request HTTP bên ngoài khóa, không giữ mutex suốt hàng giây vì sẽ làm thao tác chuyển tài khoản bị chặn.
- `invalidateIfCurrent(A1)` chỉ kết thúc phiên nếu **A1 vẫn là phiên hiện hành**. Lỗi 401 của A1 sau khi B1 kích hoạt không thể gọi logout toàn cục để xóa B1.
- `epoch` được tạo mới mỗi lần `activate()`. Trường hợp A1 → B1 → A2 sẽ **không** coi A1 là A2.

**Giới hạn:** ví dụ giả định mọi nơi chuyển phiên trong process đều đi qua một coordinator instance. Nếu có Activity/process thứ hai tự ghi session, hoặc session state được khôi phục từ đĩa qua đường khác, một `Mutex` trong RAM **không tự điều phối liên tiến trình**. Ứng dụng cần một kiến trúc có nguồn sự thật duy nhất/transaction và ranh giới phiên rõ hơn khi hỗ trợ multi-process. `UUID` ở đây là mã đời phiên client, không phải cơ chế xác thực hay session ID bảo mật do server cấp.

### 4.2. SessionKey không chứa credential

Không đưa access token vào `SessionKey` vì nó sẽ lan sang state của Compose, test log và các loại observer. Tầng xác thực giữ credential riêng, ví dụ:

```kotlin
interface SessionCredentials {
    // Chỉ trả credential thuộc ĐÚNG đời phiên.
    suspend fun tokenFor(session: SessionKey): String?
}

class MissingSessionCredentialException :
    IllegalStateException("Không có credential cho phiên yêu cầu")
```

Sau khi người dùng chọn B, repository gửi request B bằng credential **gắn với B1**, không dùng một biến mutable toàn cục kiểu `currentToken` mà interceptor có thể đọc lại ở thời điểm khác. Khi A1 bị kết thúc, token/refresh state của A1 có thể được thu hồi theo chính sách; một request A1 đã gửi có thể vẫn trả sau, vì vậy guard công bố vẫn cần thiết.

### 4.3. Quy tắc của thao tác chuyển tài khoản

Một luồng chọn tài khoản an toàn có thể gồm:

1. Xác thực/chuẩn bị credential và xác minh danh tính B ở tầng auth, không dùng thông tin tài khoản người dùng tự gõ để cấp quyền.
2. Kích hoạt `SessionKey(account-b, b1)` ở coordinator và **xóa/ngăn hiển thị ngay** nội dung A bằng state gắn khóa phiên.
3. Hủy các request/collector UI thuộc A nếu có thể; không đợi chúng hoàn tất mới cho màn B hoạt động.
4. Bắt đầu tải dữ liệu riêng của B (ưu tiên cache Room đã phân vùng tài khoản B nếu được phép).
5. Mọi response/callback/refresh token/outbox cũ của A đi qua quy tắc guard tương ứng.

Nếu yêu cầu sản phẩm là “chuyển sang B không được chờ mạng”, hãy **kích hoạt B và hiển thị loading/empty state ngay**, còn network B chạy sau. Tránh để danh sách A tồn tại trên màn trong lúc chờ response B: việc giữ dữ liệu cũ như một placeholder có thể gây lộ chéo tài khoản.

## 5. Tầng HTTP: request phải gắn với credential của phiên khởi tạo

Chặn stale UI không có nghĩa gửi request với token của sai tài khoản là chấp nhận được. Mỗi request cũng phải được **định tuyến và xác thực đúng** ngay từ đầu.

### 5.1. Ví dụ Retrofit với token lấy theo SessionKey

```kotlin
// network/NotesApi.kt
import retrofit2.http.GET
import retrofit2.http.Header

data class RemoteNoteDto(
    val id: String,
    val title: String,
    val serverRevision: Long
)

interface NotesApi {
    @GET("notes")
    suspend fun getNotes(
        @Header("Authorization") authorization: String
    ): List<RemoteNoteDto>
}

data class NoteRow(
    val remoteId: String,
    val title: String,
    // Mặc định 0 chỉ giúp fake UI/test ngắn gọn;
    // không được dùng 0 như server revision hợp lệ.
    val serverRevision: Long = 0L
)

interface AccountNotesRepository {
    suspend fun fetchNotes(session: SessionKey): List<NoteRow>
}
```

Triển khai repository tách credential theo phiên:

```kotlin
// data/RemoteAccountNotesRepository.kt
class RemoteAccountNotesRepository(
    private val credentials: SessionCredentials,
    private val api: NotesApi
) : AccountNotesRepository {

    override suspend fun fetchNotes(
        session: SessionKey
    ): List<NoteRow> {
        val token = credentials.tokenFor(session)
            ?: throw MissingSessionCredentialException()

        // "Authorization" gắn đúng credential được lấy cho
        // phiên đã khởi tạo request; không đọc currentToken.
        return api.getNotes("Bearer $token").map { dto ->
            NoteRow(
                remoteId = dto.id,
                title = dto.title,
                serverRevision = dto.serverRevision
            )
        }
    }
}
```

Trong project thật, dùng mô hình security/token store và refresh hợp lệ (thường là interceptor/authenticator có scope), không mặc định log token/URL nhạy cảm. Ví dụ truyền header trực tiếp để **làm lộ rõ ranh giới phiên**; khi dùng OkHttp interceptor, vẫn phải gắn request với phiên khởi tạo và không dùng `currentToken` của B để tự động retry request A.

**Backend có trách nhiệm:** lấy danh tính từ access token/session server, kiểm tra chủ sở hữu của endpoint `GET /notes` và từng object. Client **không thể** bảo vệ dữ liệu nếu server cho A đọc ghi chú của B chỉ vì truyền `accountId=B` trên query. Ngược lại, server xác thực đúng request A vẫn có thể trả dữ liệu A về muộn; chặn hiển thị là trách nhiệm của client.

### 5.2. Không gọi lại token của tài khoản hiện tại giữa request cũ

Phản mẫu nguy hiểm:

```kotlin
// Không nên: request A có thể bị gắn token B khi retry.
val authHeader = "Bearer ${globalSession.currentToken}"
retryRequestWith(authHeader)
```

Đây là **pseudocode phản mẫu**, không phải API cụ thể. Khi A chuyển sang B, một bộ retry/Authenticator đọc token global hiện tại có thể đổi **ngữ cảnh bảo mật của request A**. Đúng hơn, retry chỉ dùng/refresh credential của **đời phiên A1 đã gắn với request gốc**. Nếu A1 không còn được phép dùng credential, **dừng request A1**, không chuyển nó thành request B bằng cách thay token.

### 5.3. Refresh token và HTTP 401

Nếu response A1 trả 401 sau khi B1 đã trở thành active session:

- Không gọi `signOut()` toàn cục không điều kiện.
- Không cập nhật thông báo “Phiên hết hạn” cho màn B từ lỗi của A.
- Không ghi refresh token hoặc access token A1 vào slot credential của B1.
- Có thể gọi `invalidateIfCurrent(A1)`: nó sẽ trả false, **B1 được giữ nguyên**.
- Nếu B1 bị 401 và chính sách hết phiên áp dụng, mới đưa **B1** vào luồng refresh/re-auth có bảo vệ; refresh phải gắn với B1, không dựa duy nhất vào accountId.

**Mỗi nơi xử lý lỗi cũng cần guard**, không chỉ nhánh success. Một callback A trả lỗi muộn có thể làm B xuất hiện màn đăng nhập hoặc snackbar “Không có quyền”, cũng là một lỗi phiên dù danh sách A không hiển thị.

## 6. ViewModel: thu thập theo phiên và chặn stale response

Tầng ViewModel chịu trách nhiệm điều phối request, nhưng **không tự nắm credential bí mật**. Nó nhận `SessionCoordinator` và `AccountNotesRepository` qua dependency injection hoặc ViewModel factory.

### 6.1. UI state mang khóa phiên

```kotlin
// ui/AccountNotesUiState.kt
sealed interface AccountNotesUiState {
    data object SignedOut : AccountNotesUiState

    data class Loading(
        val session: SessionKey
    ) : AccountNotesUiState

    data class Content(
        val session: SessionKey,
        val notes: List<NoteRow>
    ) : AccountNotesUiState

    data class Failure(
        val session: SessionKey,
        val message: String
    ) : AccountNotesUiState
}
```

Kết quả không phải `List<NoteRow>` trần trụi. Với `Content(session=B1, notes=B)`, ViewModel/Compose biết chính xác dữ liệu thuộc phiên nào. `Failure(session=A1, ...)` cũng được phân biệt với lỗi của B1.

Hàm thuần sau đây là **hàng rào render**: response không có đúng `SessionKey` hiện hành thì chỉ hiển thị Loading của phiên mới, không trả lại Content từ phiên cũ.

```kotlin
// ui/AccountNotesUiGuard.kt
fun visibleForSession(
    active: SessionKey?,
    value: AccountNotesUiState
): AccountNotesUiState = when {
    active == null -> AccountNotesUiState.SignedOut
    value is AccountNotesUiState.Content &&
        value.session == active -> value
    value is AccountNotesUiState.Loading &&
        value.session == active -> value
    value is AccountNotesUiState.Failure &&
        value.session == active -> value
    else -> AccountNotesUiState.Loading(active)
}
```

### 6.2. collectLatest + kiểm tra ngay trước khi công bố

```kotlin
// ui/AccountNotesViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class AccountNotesViewModel(
    private val sessions: SessionCoordinator,
    private val repository: AccountNotesRepository
) : ViewModel() {

    val activeSession = sessions.active

    private val response = MutableStateFlow<AccountNotesUiState>(
        AccountNotesUiState.SignedOut
    )

    // State trình bày chính đã được lọc theo phiên.
    // Compose còn đối chiếu activeSession lần nữa
    // để bảo vệ các khung hình chuyển tiếp.
    val uiState: StateFlow<AccountNotesUiState> =
        combine(sessions.active, response) { active, value ->
            visibleForSession(active, value)
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.Eagerly,
            initialValue = AccountNotesUiState.SignedOut
        )

    init {
        viewModelScope.launch {
            sessions.active.collectLatest { key ->
                if (key == null) {
                    response.value = AccountNotesUiState.SignedOut
                    return@collectLatest
                }

                sessions.publishIfCurrent(key) {
                    response.value = AccountNotesUiState.Loading(key)
                }

                try {
                    // suspend request; collectLatest hủy khi đổi phiên.
                    val notes = repository.fetchNotes(key)

                    // Guard vẫn cần nếu SDK/adapter hoặc một side
                    // effect nào đó không tuân theo cancellation.
                    sessions.publishIfCurrent(key) {
                        response.value =
                            AccountNotesUiState.Content(key, notes)
                    }
                } catch (cancelled: CancellationException) {
                    throw cancelled
                } catch (missing: MissingSessionCredentialException) {
                    sessions.publishIfCurrent(key) {
                        response.value =
                            AccountNotesUiState.Failure(
                                key,
                                "Phiên cần xác thực lại"
                            )
                    }
                } catch (io: IOException) {
                    sessions.publishIfCurrent(key) {
                        response.value =
                            AccountNotesUiState.Failure(
                                key,
                                "Chưa thể tải ghi chú do kết nối"
                            )
                    }
                } catch (unexpected: Exception) {
                    // Production: log lỗi đã loại bỏ dữ liệu nhạy cảm.
                    sessions.publishIfCurrent(key) {
                        response.value =
                            AccountNotesUiState.Failure(
                                key,
                                "Chưa tải được ghi chú"
                            )
                    }
                }
            }
        }
    }
}
```

**Ba hàng rào bổ sung nhau:**

1. `collectLatest` hủy khối xử lý phiên cũ khi `sessions.active` đổi. Với suspend Retrofit/coroutines thông thường, request A bị hủy và không đi tiếp đến nhánh công bố.
2. `publishIfCurrent(key)` kiểm tra epoch trong cùng khóa với thao tác đổi session; nếu một callback/suspend function cũ vẫn hoàn tất, A1 không thể ghi vào `response` của B1.
3. `combine(sessions.active, response)` chỉ đưa dữ liệu đúng phiên tới Compose; route còn gọi `visibleForSession(active, state)` với phiên đang được quan sát để tránh lộ một khung hình cũ khi hai StateFlow phát lệch nhịp. Ở thời điểm A đã đổi thành B nhưng response vẫn là `Content(A)`, UI phải nhận `Loading(B)` thay vì nội dung A.

**Lưu ý về sự kiện trạng thái:** khi A1 bị hủy, khối catch `CancellationException` phải **ném lại**. Không báo “A1 lỗi mạng” lên UI B1 do cancellation. Khi session được logout, `uiState` chuyển `SignedOut` dù response cũ chưa được dọn xong; giá trị từ response A không thể lọt qua `combine`.

**Chi phí lifecycle:** `init` ở ví dụ thu thập phiên suốt vòng đời ViewModel, còn `uiState` dùng `Eagerly` để luôn cập nhật phép lọc theo phiên ngay cả khi màn hình ngừng collect. Nếu sản phẩm chỉ muốn tải khi màn hình được xem, có thể xây Flow từ `sessions.active.flatMapLatest { ... }` rồi `stateIn(WhileSubscribed)` để upstream dừng theo subscription; phải có **guard tại điểm render** khi subscribe lại để tránh vẽ state đã lưu của phiên cũ trong một khung hình chuyển tiếp. Dù theo cách nào, **kiểm tra session trước side effect** vẫn là yêu cầu riêng.

### 6.3. Vì sao chỉ gọi cancel() vẫn có khe hở?

Một số API cũ trả về callback thay vì suspend. Lúc người dùng đổi A→B, lời gọi `cancel()` của request A có thể xảy ra **sau khi SDK đã đặt callback A vào hàng đợi của main thread**. Hủy network không đồng nghĩa callback đã xếp hàng biến mất.

Với callback, cần giữ `SessionKey` từ **lúc gửi**:

```kotlin
// Ví dụ trong adapter sử dụng API callback.
import kotlinx.coroutines.launch

fun fetchWithCallback(
    capturedSession: SessionKey,
    callbackApi: CallbackNotesApi,
    scope: kotlinx.coroutines.CoroutineScope,
    sessions: SessionCoordinator,
    publish: (List<NoteRow>) -> Unit
) {
    callbackApi.load(capturedSession) { notes ->
        scope.launch {
            sessions.publishIfCurrent(capturedSession) {
                publish(notes)
            }
        }
    }
}

interface CallbackNotesApi {
    fun load(
        session: SessionKey,
        callback: (List<NoteRow>) -> Unit
    )
}
```

Đây là **khung adapter**; cần sử dụng scope theo owner phù hợp. Trong ví dụ, callback `publish` chỉ cập nhật state nhanh và **không suspend**, nên guard được giữ nguyên tử. Nếu SDK có callback lỗi, nó cũng phải qua cùng guard. Nếu SDK cung cấp `cancel/unregister`, vẫn nên gọi để giải phóng tài nguyên và tránh giữ tham chiếu Activity; guard là lớp bảo vệ **ngay cả khi cancel chưa kịp ngăn callback**.

## 7. Jetpack Compose: không render giao diện nửa A nửa B

Màn hình không nên quản lý một `remember { mutableStateOf(listOfNotesA) }` độc lập mà quên xóa khi phiên thay đổi. Route thu thập `uiState` cùng `activeSession`, đối chiếu lại bằng hàm thuần `visibleForSession` trước khi vẽ:

```kotlin
// ui/AccountNotesRoute.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AccountNotesRoute(
    viewModel: AccountNotesViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val active by viewModel.activeSession.collectAsStateWithLifecycle()

    // Bảo vệ cả lúc stateIn/UI observer vừa được subscribe lại:
    // nếu hai luồng cập nhật lệch một nhịp, không vẽ Content cũ.
    // Snapshot .value mới nhất là lớp kiểm tra cuối cùng.
    val safeState = visibleForSession(
        viewModel.activeSession.value,
        visibleForSession(active, state)
    )
    AccountNotesScreen(safeState)
}

@Composable
fun AccountNotesScreen(state: AccountNotesUiState) {
    when (val current = state) {
        AccountNotesUiState.SignedOut ->
            Text("Hãy đăng nhập để xem ghi chú.")

        is AccountNotesUiState.Loading -> {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("Tài khoản: ${current.session.accountId}")
                CircularProgressIndicator()
                Text("Đang tải ghi chú...")
            }
        }

        is AccountNotesUiState.Content -> {
            // Đổi epoch thì subtree/list item state cũng đổi.
            key(current.session.epoch) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Tài khoản: ${current.session.accountId}")
                    LazyColumn {
                        items(
                            items = current.notes,
                            key = { note -> note.remoteId }
                        ) { note ->
                            Text(
                                text = note.title,
                                modifier = Modifier.padding(8.dp)
                            )
                        }
                    }
                }
            }
        }

        is AccountNotesUiState.Failure -> {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("Tài khoản: ${current.session.accountId}")
                Text(current.message)
            }
        }
    }
}
```

**Quan sát chính:** UI không bao giờ nhận `Content(A1)` khi phiên hiện tại B1. `key(current.session.epoch)` còn giúp reset state `remember` thuộc subtree danh sách khi người dùng đổi đời phiên, tránh tình trạng phần tử UI được tái sử dụng chỉ vì hai tài khoản tình cờ có `remoteId` giống nhau.

Nếu có Navigation với back stack riêng cho mỗi tài khoản, còn phải thiết kế **reset/pop** navigation state và các destination giữ ViewModel hoặc SavedStateHandle cũ khi logout/switch. Không để người dùng bấm Back sau khi đã vào B rồi quay lại màn có nội dung A mà chưa xác thực lại; tùy kiến trúc, xóa graph con theo phiên hoặc dùng guard ở mọi destination.

**Không chỉ đổi nhãn tài khoản:** việc header được cập nhật từ SessionFlow B trong khi danh sách lấy từ một state không có khóa phiên là nguồn gốc của lỗi. Hoặc tạo một screen state nguyên tử gắn key phiên, hoặc kiểm tra key ở ranh giới render như ví dụ.

### Kinh nghiệm UX khi đổi tài khoản

- Sau khi chọn B, ngay lập tức hiển thị “Đang tải ghi chú B” hoặc cache **của B**, không giữ danh sách A dưới nhãn B.
- Nếu B không có ghi chú, hiển thị danh sách rỗng hợp lệ **cho B**; không lấy ghi chú A để “lấp chỗ trống”.
- Nếu B lỗi kết nối, hiển thị lỗi của B, vẫn không hiện A.
- Không giữ search query, ảnh thumbnail, nội dung dialog chỉnh sửa hoặc draft của A khi chuyển B trừ khi sản phẩm có chính sách phân vùng rõ ràng.
- Với TalkBack, nhãn tài khoản và trạng thái tải cần được trình bày bằng text/resource, không chỉ màu/avatar.

## 8. Room: phân vùng ghi chú theo account, không dùng cache “hiện tại” chung

Một UI guard đúng vẫn chưa đủ nếu repository tự ghi dữ liệu về Room khi HTTP response hoàn tất. Ví dụ code lỗi:

```kotlin
// SAI về dữ liệu đa tài khoản:
suspend fun updateCacheAfterFetch(response: List<RemoteNoteDto>) {
    dao.deleteAllNotes()
    dao.insertAll(response.map { toEntity(it) })
}
```

Nếu response A về muộn sau response B, lệnh `deleteAllNotes()` có thể xóa cache B rồi chèn A. UI B đang observe Room sẽ thấy A, dù ở ViewModel đã cố hủy coroutine request A. Nguy hiểm hơn, việc xóa tất cả bảng có thể làm mất **ghi chú offline chưa đồng bộ** của B.

### 8.1. Entity có owner và khóa chính ghép

Đây là **schema minh họa của một ứng dụng mới**, không phải migration được phép áp thẳng lên database đang có dữ liệu. Nếu app đã lưu ghi chú, việc thêm `ownerAccountId` phải được thực hiện bằng migration bảo toàn dữ liệu cũ và kiểm thử.

```kotlin
// data/local/AccountNoteEntity.kt
import androidx.room.Entity

@Entity(
    tableName = "account_notes",
    primaryKeys = ["ownerAccountId", "remoteId"]
)
data class AccountNoteEntity(
    val ownerAccountId: String,
    val remoteId: String,
    val title: String,
    val serverRevision: Long
)
```

Giả sử cả A và B đều có một ghi chú server ID `"42"`. Khóa chính chỉ theo `remoteId` sẽ xung đột; khóa **`(ownerAccountId, remoteId)`** cho phép hai bản ghi tồn tại độc lập mà không gán nhầm chủ sở hữu.

```kotlin
// data/local/AccountNotesDao.kt
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface AccountNotesDao {
    @Query(
        "SELECT * FROM account_notes " +
            "WHERE ownerAccountId = :owner " +
            "ORDER BY remoteId"
    )
    fun observeOwned(owner: String): Flow<List<AccountNoteEntity>>

    @Upsert
    suspend fun upsertAll(notes: List<AccountNoteEntity>)

    @Query(
        "DELETE FROM account_notes WHERE ownerAccountId = :owner"
    )
    suspend fun deleteOwnedCache(owner: String)
}
```

Database demo được khai báo với đúng DAO này:

```kotlin
// data/local/AccountsDatabase.kt — chỉ dành cho một app demo mới.
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [AccountNoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class AccountsDatabase : RoomDatabase() {
    abstract fun accountNotesDao(): AccountNotesDao
}
```

**Ranh giới trách nhiệm:**

- `ownerAccountId` phải đến từ **ngữ cảnh xác thực đáng tin cậy** của request đã gửi, không lấy từ một tham số người dùng tự tùy chỉnh để cấp quyền.
- Query giao diện luôn có điều kiện `WHERE ownerAccountId = :owner`. Đừng dùng `SELECT * FROM account_notes` rồi lọc theo tài khoản bằng state UI **sau khi** đã trộn dữ liệu.
- `deleteOwnedCache(owner)` chỉ có ý nghĩa nếu chính sách logout thật sự muốn xóa **cache thuộc owner đó**, sau khi đã phân biệt cache có thể tải lại với dữ liệu offline không được phép mất. Nó không phải lựa chọn mặc định cho mọi logout.
- `@Upsert` ở đây minh họa **phân vùng theo chủ sở hữu**. Nếu server gửi bản ghi có revision cũ, upsert mù vẫn có thể ghi đè bản mới trong **cùng một account**. Ứng dụng production phải có quy tắc `serverRevision`/transaction phù hợp, không coi “response về sau” là “dữ liệu mới hơn”.

### 8.2. Lưu cache chỉ khi request còn thuộc active session

Repository có thể nhận response ngoài mutex, sau đó chỉ commit nếu session vẫn còn active:

```kotlin
// data/AccountNotesCacheRefresher.kt
import androidx.room.withTransaction

class AccountNotesCacheRefresher(
    private val sessions: SessionCoordinator,
    private val remote: AccountNotesRepository,
    private val database: AccountsDatabase,
    private val dao: AccountNotesDao
) {
    suspend fun refresh(session: SessionKey): Boolean {
        // KHÔNG giữ session mutex trong suốt HTTP call.
        val received = remote.fetchNotes(session)

        // Client không tự bịa revision của server khi ghi cache.
        require(received.all { it.serverRevision > 0L }) {
            "Response thiếu revision đáng tin cậy"
        }

        val rows = received.map { row ->
            AccountNoteEntity(
                ownerAccountId = session.accountId,
                remoteId = row.remoteId,
                title = row.title,
                serverRevision = row.serverRevision
            )
        }

        return sessions.commitIfCurrent(session) {
            database.withTransaction {
                // Sản phẩm thật phải guard serverRevision.
                dao.upsertAll(rows)
            }
        }
    }
}
```

`AccountsDatabase` là một `RoomDatabase` của app có `AccountNotesDao`, được truyền qua DI; đoạn mã giả định đã được tạo với schema phù hợp. `RemoteNoteDto`/backend trong ví dụ trả `serverRevision` hợp lệ lớn hơn 0. **Kiểm tra giá trị đầu vào không thay cho chống ghi lùi**: trong app thực tế repository còn phải dùng transaction/điều kiện revision để chỉ chấp nhận dữ liệu mới hơn bản hiện có, thay vì dùng `@Upsert` mù theo thứ tự response.

**Vì sao gọi `commitIfCurrent` quanh một transaction ngắn?** Nếu chỉ kiểm tra `sessions.active.value == session` rồi `suspend` trong `withTransaction`, người dùng có thể đổi sang B giữa check và commit. Cùng một `Mutex` của coordinator khiến bước đổi phiên và bước kiểm tra/commit cache **có thứ tự rõ ràng**. Không gọi HTTP/đọc tệp lớn bên trong khóa, vì chuyển tài khoản phải nhanh.

### 8.3. Quan sát Room theo tài khoản hiện hành

Khi màn hiển thị dữ liệu từ Room:

```kotlin
// Ý tưởng trong repository / ViewModel.
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

val currentAccountNotes: Flow<List<AccountNoteEntity>> =
    sessions.active.flatMapLatest { session ->
        if (session == null) {
            flowOf(emptyList())
        } else {
            dao.observeOwned(session.accountId)
        }
    }
```

Khối trên là **đoạn trích thuộc class có `sessions` và `dao`**, không phải file Kotlin độc lập. Khi đổi A→B, `flatMapLatest` ngắt collector Room của A và bắt đầu collector B. Vì các flow riêng có thể phát theo những thời điểm khác nhau, **UI vẫn phải gắn note list với `SessionKey` và kiểm tra trước khi render**, giống `combine` ở mục 6. Không lưu một flow `observeAll()` chung rồi dùng biến `currentAccountId` mutable khi vẽ từng item.

### 8.4. Khi logout: dữ liệu offline không được xóa bừa

Một sản phẩm có thể yêu cầu xóa cache cục bộ khi logout để người khác dùng chung thiết bị không xem được dữ liệu của A. Nhưng còn phải cân nhắc:

- Nếu A có ghi chú **chưa đồng bộ**, xóa bảng note/outbox có thể làm mất nội dung vĩnh viễn. Chính sách sản phẩm phải giải quyết “đồng bộ trước / giữ dữ liệu mã hóa có khóa / cảnh báo và xác nhận xóa” thay vì xóa ngầm.
- Nếu cho phép nhiều tài khoản dùng chung thiết bị, mỗi tài khoản cần phân vùng cache, outbox, khóa và quyền đọc, kể cả trong backup/export.
- Nếu đăng xuất A rồi đăng nhập B, B không được truy cập cache A chỉ vì hai người có remote ID giống nhau.
- Tầng lưu token nên dùng cơ chế lưu trữ an toàn phù hợp; **không lưu access token dưới dạng plaintext trong Preferences DataStore hoặc `SavedStateHandle`**.
- Nếu app sử dụng Room cùng một database cho nhiều account, phải thiết kế quyền hiển thị/khôi phục rõ. Một `WHERE ownerAccountId` cần thiết nhưng **không thay thế** bảo vệ dữ liệu at-rest khi thiết bị hoặc app bị xâm phạm.

## 9. WorkManager: job của A không được dùng token của B

Trong module, ghi chú được lưu Room ngay và đồng bộ nền bằng WorkManager. Đây là một điểm có thể gây lẫn account nghiêm trọng nếu Worker đọc token **“hiện tại”** mà không kiểm tra chủ sở hữu operation.

### 9.1. Ràng buộc mỗi operation với owner

Một outbox an toàn cần metadata chủ sở hữu, không chỉ payload và `operationId`:

```kotlin
// data/local/PendingAccountOperation.kt
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "pending_account_ops",
    indices = [Index(value = ["ownerAccountId"])]
)
data class PendingAccountOperation(
    @PrimaryKey val operationId: String,
    val ownerAccountId: String,
    val noteRemoteId: String?,
    val payloadSnapshot: String,
    val createdAtMillis: Long,
    val state: String = "PENDING"
)
```

`payloadSnapshot` trong ví dụ đại diện cho nội dung nghiệp vụ **đã được kiểm soát và lưu trong Room**, không phải JSON nhận vô điều kiện từ một tài khoản khác. Trên thiết bị có nhiều tài khoản, outbox của A và B có thể cùng tồn tại nhưng **không được gửi bằng cùng một credential tùy hứng**.

### 9.2. Chính sách Worker khi active session đổi

Khi WorkManager khởi động và đọc operation có `ownerAccountId = account-a`, trong khi active session là B:

1. **Không** đọc `currentToken(B)` rồi gửi payload A lên endpoint với token B.
2. Tùy chính sách: **tạm hoãn A** cho đến khi A đăng nhập lại, hoặc xử lý A bằng credential A hợp lệ được quản lý riêng nếu sản phẩm có quyền và chế độ multi-account background được người dùng cho phép.
3. Không được tự thay `ownerAccountId` của operation từ A thành B để “vừa tài khoản hiện tại”.
4. Nếu A đã logout và credential bị thu hồi, giữ/giải quyết outbox theo chính sách dữ liệu và xác thực; WorkManager không tạo quyền truy cập mới.
5. Nếu server đã nhận POST của A trước khi B được kích hoạt, không tự tạo POST mới cho B. Khi retry, phải dùng **operation ID/payload/account scope ban đầu** với server-side idempotency.

Một chiến lược **đơn tài khoản active** có thể dùng Worker quét **chỉ outbox của phiên đang hoạt động**, và giữ các operation của tài khoản khác ở trạng thái cần resume khi tài khoản đó được xác thực lại. Một chiến lược **multi-account background** khác cần credential store/scoping và permission policy riêng cho từng account. Bài không yêu cầu chọn chung một chính sách cho mọi sản phẩm; cả hai đều cần tránh cross-account.

### 9.3. Ví dụ guard trước khi xử lý operation

```kotlin
// Hàm thuộc repository đồng bộ, với SessionCoordinator đã tiêm.
suspend fun canRunOperationForCurrentSession(
    operation: PendingAccountOperation,
    sessions: SessionCoordinator
): Boolean {
    val captured = sessions.active.value ?: return false

    // Kiểm tra owner ngay từ đầu là bắt buộc,
    // nhưng vì còn HTTP suspend sau đó, mọi side effect
    // cuối vẫn phải guard lại theo captured epoch.
    return captured.accountId == operation.ownerAccountId
}
```

Hàm trên chỉ là **bước kiểm tra sơ bộ**, không phải bằng chứng an toàn trọn vẹn: session có thể đổi ngay sau dòng `return`. Trong Worker, cần **capture `SessionKey`**, lấy credential cho **đúng key**, xác thực ownership trước network và guard ở ranh giới commit/ACK. Nếu đang xử lý một operation A mà B được kích hoạt, quyết định tiếp tục ghi ACK vào **phân vùng A có kiểm soát** hoặc hoãn commit tùy chính sách; tuyệt đối không ghi ACK hoặc note A vào dữ liệu của B.

**Một việc cần phân biệt:** response mạng muộn của một thao tác **đọc UI** thường có thể bỏ luôn. Còn ACK của một thao tác **ghi bền vững** có thể xác nhận server đã xử lý trước lúc chuyển tài khoản. Không được xóa outbox tùy tiện chỉ vì đã đổi màn, cũng không nên tạo lại thao tác ghi mà không có idempotency. Phân vùng ownership, revision, operation ID và auth scope mới quyết định hành vi an toàn.

## 10. Logout, chuyển tài khoản và quay lại bằng Back

Chuyển tài khoản là một thay đổi lớn hơn đổi text trên thanh tiêu đề. Nó ảnh hưởng nhiều trạng thái tồn tại độc lập trong Android:

| Thành phần | Điều cần xem xét khi đổi A→B |
| --- | --- |
| `SessionCoordinator.active` | Đổi sang `B1` (epoch mới) hoặc `null` khi logout. |
| ViewModel ghi chú | Hủy/hết hiệu lực mọi request A; phát loading hoặc cache B đã phân vùng. |
| Compose `remember` | Reset state nhạy cảm của subtree theo session key; không giữ form A trong màn B. |
| Navigation back stack | Không cho Back quay lại destination hiển thị A mà không qua auth guard. |
| Room notes/cache | Mọi query theo owner account, không xóa/sao chép dữ liệu giữa owner. |
| Room outbox | Giữ operation owner đúng, xử lý pending khi đổi/logout theo policy. |
| WorkManager | Work A không được lấy token B; tránh job cũ ghi nhầm phân vùng. |
| OkHttp/Retrofit | Request A đã gửi có thể trả muộn; token refresh A không ghi vào credential B. |
| Image/file cache | Thumbnail và file tải về phải được phân vùng/xóa quyền truy cập theo account. |
| SavedStateHandle / DataStore | Không để snapshot A được restore trên màn B; credential được lưu riêng an toàn. |

### 10.1. Đừng tự hủy tất cả dữ liệu hoặc công việc chỉ để chuyển account

`WorkManager.cancelAllWork()` có thể vô tình hủy cả công việc không liên quan tài khoản, như dọn cache hoặc upload đang hợp lệ. Xóa toàn bộ Room chỉ để ẩn A còn có thể xóa dữ liệu chưa đồng bộ của A. Nếu yêu cầu sản phẩm phải dọn dữ liệu nhạy cảm khi logout, cần chính sách phân vùng/xác nhận/backup và thử nghiệm trước phát hành.

### 10.2. Đổi account khi đang có một màn chỉnh sửa

Nếu A có bản nháp chưa lưu và người dùng chọn B, app cần chính sách rõ:

- Lưu bản nháp A vào Room trước khi chuyển (nếu cho phép), hoặc hiển thị cảnh báo trước khi bỏ thay đổi.
- Nếu bản nháp A được giữ để người dùng quay lại, lưu dưới **owner A**, không cho màn B quan sát hoặc sửa.
- Chỉ chuyển sang B sau khi luồng xác thực/chuyển phiên được commit; không trộn title B với body A trong một khung hình.
- Back stack/Navigation cần gắn session context hoặc được làm mới khi chuyển, không chỉ gọi `navController.navigate("notes")` và kỳ vọng ViewModel cũ tự quên state.

### 10.3. Khi app process chết hoặc thiết bị xoay

Trong một process mới, `epoch` cũ trong RAM không còn tin cậy để tự kích hoạt lại. Quy trình restore phải:

1. Tải session/credential từ nơi được phép và **xác minh nó còn hợp lệ** theo chính sách.
2. Tạo **SessionKey mới** khi tái kích hoạt phiên sau restore, thay vì giả định request cũ còn đang chạy trong RAM.
3. Phát đúng loading/cache của account đó; không hiện snapshot nhạy cảm của account trước chỉ vì `rememberSaveable` hoặc `SavedStateHandle` đã lưu nó.
4. Khôi phục outbox từ Room theo owner và lên lịch WorkManager tương ứng.
5. Không nhầm “có cache A” với “người dùng hiện tại đã đăng nhập A”.

Với thay đổi cấu hình thông thường, ViewModel có thể sống qua Activity recreation theo đúng owner, nên session key có thể giữ nguyên; **process death** và **đăng nhập mới** là những trường hợp cần phân biệt.

## 11. Checklist nhận diện mọi nhánh “response cũ về muộn”

Lỗi cross-account không chỉ xảy ra tại một màn danh sách. Khi rà soát ứng dụng, tìm mọi chỗ công việc A có thể kết thúc sau khi đã đổi sang B:

| Nguồn phản hồi A | Hậu quả nếu không kiểm tra phiên | Hàng rào phù hợp |
| --- | --- | --- |
| HTTP `GET /notes` success | Ghi chú A xuất hiện dưới header B. | Key response + `collectLatest` + `publishIfCurrent` + render guard. |
| HTTP `GET /notes` 404/500 | B hiện lỗi của request A, có thể che danh sách B. | Chỉ cập nhật Failure cho đúng `SessionKey`. |
| HTTP 401 A | App đăng xuất B hoặc xóa credential B. | `invalidateIfCurrent(A1)`; Authenticator theo session. |
| Refresh token của A trả muộn | Ghi token A vào slot token B hoặc “current token” chung. | Credential store theo owner/session, compare session/token version trước ghi. |
| Callback SDK cũ | Callback A vẫn chạy dù đã gọi cancel. | Token/epoch check ngay trước publish, unregister khi có thể. |
| Room cache refresh | Response A xóa cache B và trigger Flow hiển thị A. | Schema/query có owner, transaction guard và revision check. |
| Paging / infinite scroll | Trang tiếp theo của A append vào list B. | Reset PagingSource/pager theo account+epoch; không dùng chung state list. |
| Ảnh đại diện/thumbnail | Ảnh riêng A trong item/avatar B. | Image request/cache key bao gồm owner; reset khi đổi session. |
| Dialog “Sửa ghi chú” | Form đang chứa A được áp vào note B. | Route/draft key theo session, kiểm tra owner khi thao tác. |
| WorkManager upload của A | Worker lấy token B để gửi payload A. | Outbox owner, token theo phiên, không gửi cross-owner. |
| ACK của Worker A | Xóa pending operation của B hoặc đánh dấu B đã sync. | Operation ID/owner/revision guard trong Room. |
| Snackbar A | B nhìn thấy “Đã xóa ghi chú A” hoặc “Cần đăng nhập A”. | Event mang `SessionKey`, collector bỏ event stale. |
| Navigation/back stack | B bấm Back thấy màn A với nội dung riêng. | Reset graph theo phiên hoặc guard ở mọi destination. |
| Saved state/process restore | Nhớ lại bản nháp A khi mở B. | Phân vùng state theo account và chính sách restore. |
| Lưu/xuất tệp JSON | Export dữ liệu A khi B đang chọn nơi lưu. | Capture owner/epoch tại lệnh xuất, guard trước đọc và trước ghi. |

### Một nguyên tắc xuyên suốt

**Không chuyển “kiểm tra phiên” thành trách nhiệm của riêng Composable.** Nếu repository đã ghi dữ liệu A vào hàng của B trong Room, Compose có lọc đúng trong một khung hình cũng không khắc phục được dữ liệu bị ô nhiễm, và WorkManager vẫn có thể đồng bộ sai.

Thay vào đó, tại mỗi ranh giới bất đồng bộ:

1. Capture **owner + epoch + operation ID** (nếu có) khi bắt đầu.
2. Dùng credential và tài nguyên **đúng owner** trong suốt hành động.
3. Khi nhận callback/response, kiểm tra epoch trước khi ghi state cho màn hiện hành.
4. Trước ghi Room, đảm bảo **owner được gắn cố định** và dùng transaction/revision policy phù hợp.
5. Mọi lỗi auth, snackbar, navigation và cache cũng phải được gắn phiên.
6. Đừng giữ dữ liệu nhạy cảm vượt qua logout/switch theo một cách trái với chính sách sản phẩm.

## 12. Kiểm thử xác định: cho B trả trước A

Một ca kiểm thử tốt phải **chủ động điều khiển thứ tự response**, không trông chờ mạng tự tình cờ trả B nhanh hơn A. Dùng fake callback cố tình **bỏ qua cancellation** giúp chứng minh lớp guard thực sự hoạt động.

### 12.1. Fake callback cho hai phiên

```kotlin
// test/ManualCallbackNotesApi.kt
class ManualCallbackNotesApi : CallbackNotesApi {
    private val callbacks =
        mutableMapOf<SessionKey, (List<NoteRow>) -> Unit>()

    override fun load(
        session: SessionKey,
        callback: (List<NoteRow>) -> Unit
    ) {
        callbacks[session] = callback
    }

    fun deliver(
        session: SessionKey,
        notes: List<NoteRow>
    ) {
        callbacks.getValue(session).invoke(notes)
    }
}
```

Fake lưu callback theo **`SessionKey`**, không chỉ theo `accountId`. Nhờ vậy A1 và A2 đều được lưu riêng; một callback của A1 không bị nhầm thành callback A2 khi đăng nhập lại cùng account.

### 12.2. Unit test: B trả trước rồi A trả sau

```kotlin
// test/SessionGuardTest.kt
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SessionGuardTest {

    @Test
    fun responseBThenA_doesNotReplaceB() = runTest {
        val sessions = SessionCoordinator()
        val api = ManualCallbackNotesApi()
        var displayed = emptyList<NoteRow>()

        val a1 = sessions.activate("account-a")
        fetchWithCallback(
            capturedSession = a1,
            callbackApi = api,
            scope = this,
            sessions = sessions,
            publish = { displayed = it }
        )

        val b1 = sessions.activate("account-b")
        fetchWithCallback(
            capturedSession = b1,
            callbackApi = api,
            scope = this,
            sessions = sessions,
            publish = { displayed = it }
        )

        // Chủ động cho response B hoàn tất trước.
        api.deliver(
            b1,
            listOf(NoteRow("note-b1", "Báo cáo dự án"))
        )
        runCurrent()
        assertEquals(
            listOf("note-b1"),
            displayed.map { it.remoteId }
        )

        // Response A tới rất muộn; guard phải bỏ.
        api.deliver(
            a1,
            listOf(NoteRow("note-a1", "Kế hoạch Kotlin"))
        )
        runCurrent()
        assertEquals(
            listOf("note-b1"),
            displayed.map { it.remoteId }
        )
        assertEquals(b1, sessions.active.value)
    }

    @Test
    fun firstAResponseDoesNotBelongToSecondALogin() = runTest {
        val sessions = SessionCoordinator()
        val a1 = sessions.activate("account-a")
        val b1 = sessions.activate("account-b")
        val a2 = sessions.activate("account-a")

        assertNotEquals(a1.epoch, a2.epoch)
        assertNotEquals(b1, a2)

        var displayed = "Chưa có kết quả"
        val oldWasAccepted = sessions.publishIfCurrent(a1) {
            displayed = "Dữ liệu phiên A1 cũ"
        }
        assertFalse(oldWasAccepted)

        val newWasAccepted = sessions.publishIfCurrent(a2) {
            displayed = "Dữ liệu phiên A2 mới"
        }
        assertTrue(newWasAccepted)
        assertEquals("Dữ liệu phiên A2 mới", displayed)
    }

    @Test
    fun oldUnauthorizedCannotSignOutNewAccount() = runTest {
        val sessions = SessionCoordinator()
        val a1 = sessions.activate("account-a")
        val b1 = sessions.activate("account-b")

        assertFalse(sessions.invalidateIfCurrent(a1))
        assertEquals(b1, sessions.active.value)

        assertTrue(sessions.invalidateIfCurrent(b1))
        assertEquals(null, sessions.active.value)
    }
}
```

**Phép chứng minh:**

- Test 1 gửi request A trước, B sau, cấp response **B rồi A**, cuối cùng danh sách vẫn là B. Nếu callback không kiểm tra session, A sẽ thay B và test thất bại.
- Test 2 xác nhận **A1 → B1 → A2**; kiểm tra chỉ bằng `accountId` sẽ sai, còn epoch khiến A1 bị từ chối dù cùng account A.
- Test 3 chứng minh lỗi 401/phiên hết hạn từ A1 không được gọi logout trên B1; chỉ đúng đời B1 mới có quyền thay đổi active session.

`runTest` sử dụng test dispatcher để kiểm soát coroutine không phụ thuộc `Thread.sleep()`. `runCurrent()` xử lý các callback đã được xếp lịch bởi `scope.launch`. Cần dependency `kotlinx-coroutines-test` tương thích và JUnit4; test ở đây không gọi HTTP thật.

### 12.3. Unit test guard lúc render hai Flow phát lệch nhịp

Hai nguồn state có thể cập nhật khác nhau trong một khung hình: header đã chuyển sang B trong khi response vẫn là Content A. Hàm `visibleForSession` phải không phát Content A:

```kotlin
// test/AccountUiGuardTest.kt
import org.junit.Assert.assertEquals
import org.junit.Test

class AccountUiGuardTest {

    @Test
    fun activeBWithContentA_showsLoadingB() {
        val a1 = SessionKey("account-a", "a1")
        val b1 = SessionKey("account-b", "b1")

        val stale = AccountNotesUiState.Content(
            session = a1,
            notes = listOf(
                NoteRow("note-a1", "Kế hoạch Kotlin")
            )
        )

        assertEquals(
            AccountNotesUiState.Loading(b1),
            visibleForSession(b1, stale)
        )
        assertEquals(
            AccountNotesUiState.SignedOut,
            visibleForSession(null, stale)
        )
    }
}
```

Test này **không** yêu cầu Android instrumentation, vì phần bảo vệ được trích thành hàm Kotlin thuần. Kiểm thử Compose UI có thể bổ sung assertion rằng `AccountNotesScreen(Loading(B))` không có text “Kế hoạch Kotlin” và việc chuyển account reset state riêng của list; test coroutine ở trên mới kiểm tra callback trả về ngược thứ tự.

### 12.4. Test Room phân vùng và side effect

Tạo một Room database dành riêng cho test (ví dụ `Room.inMemoryDatabaseBuilder`) với schema `AccountsDatabase`/`AccountNotesDao` của mục 8. Chèn hai bản ghi có cùng remote ID:

```kotlin
// Phần thân một instrumentation test có dao/database đã tạo.
dao.upsertAll(
    listOf(
        AccountNoteEntity(
            ownerAccountId = "account-a",
            remoteId = "42",
            title = "Ghi chú A",
            serverRevision = 1L
        ),
        AccountNoteEntity(
            ownerAccountId = "account-b",
            remoteId = "42",
            title = "Ghi chú B",
            serverRevision = 1L
        )
    )
)

val fromB = dao.observeOwned("account-b").first()
assertEquals(1, fromB.size)
assertEquals("Ghi chú B", fromB.single().title)
```

Đây là **phần thân test**, cần `import kotlinx.coroutines.flow.first`, `assertEquals`, runner/Room database init và coroutine test/Android instrumentation phù hợp. Nó kiểm tra rằng ID `"42"` ở A không thay thế ID `"42"` ở B. Các kiểm thử tăng độ khó cần:

1. Start refresh A, **chưa cho response**.
2. Chuyển sang B, refresh và commit B.
3. Trả response A muộn.
4. Khẳng định query `observeOwned("account-b")` vẫn là B, Room không bị xóa/gán owner sai.
5. Kiểm tra cả A1→B1→A2: cache A2 không bị response A1 ghi lùi khi có revision mới hơn.
6. Nếu app dùng Worker, đưa pending operation A và B vào Room, xác minh Worker với credential B **không gửi operation A**.

**Điểm cần kiểm tra sâu hơn:** `commitIfCurrent` ở ví dụ giải quyết race chuyển session trong một process. Với nhiều sync Worker, cần transaction/ownership/lease và revision policy riêng; tuyệt đối không dùng một bảng global cache không có owner rồi trông chờ UI filter che hết lỗi.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng / phản mẫu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| B hiển thị ghi chú của A sau khi tải xong | Response A về muộn ghi vào list chung. | `SessionKey + collectLatest + publishIfCurrent`, UI render guard. |
| B chỉ hiển thị ghi chú A trong một khung hình | Header đổi nhanh hơn Content, hai flow phát lệch nhịp. | `visibleForSession` tại ranh giới render, key subtree theo epoch. |
| A→B→A chấp nhận response A cũ | Chỉ so sánh `accountId`, không phân biệt hai đời A. | Epoch mới mỗi lần kích hoạt; so sánh toàn bộ `SessionKey`. |
| Gọi `cancel()` mà callback A vẫn chạy | SDK callback đã xếp lịch hoặc bỏ qua cancel. | Kiểm tra session ngay trước publish; unregister để tiết kiệm tài nguyên. |
| B bị logout sau khi A trả 401 | Xử lý 401 gọi logout toàn cục không có guard. | `invalidateIfCurrent(requestKey)`; auth event mang session. |
| Lỗi mạng A làm B hiển thị “Không tải được” | Chỉ guard success, không guard failure. | Guard cả lỗi, snackbar, navigation, refresh token. |
| Request A bị retry bằng token B | Interceptor/Authenticator đọc `currentToken` mutable. | Gắn request với credential/session nguồn, không tái sử dụng B token. |
| Cache Room B bị thay bằng A | Repository dùng `deleteAll()+insertAll` trên bảng chung. | Khóa owner trong schema, query phân vùng, guard commit. |
| Hai account có remote ID 42 và bị ghi đè | Primary key chỉ có `remoteId`. | Dùng PK ghép `(ownerAccountId, remoteId)` hoặc khóa global thực sự từ backend. |
| A được nhận vào cache A nhưng làm mất version A mới | Response về sau bị coi là revision mới. | Version-aware transaction, không blind upsert theo thứ tự response. |
| B nhìn thấy thumbnail/profile A | Image cache/disk cache không phân vùng identity. | Account-scoped cache keys và clear/isolated scope khi đổi phiên. |
| B bấm Back quay lại màn A | Navigation graph/state cũ tồn tại sau login switch. | Clear/guard back stack theo phiên; ViewModel không reuse nội dung A. |
| Đăng xuất A làm mất note offline chưa sync | Xóa Room/outbox toàn cục khi logout. | Chính sách clear riêng account và bảo toàn pending data theo quyết định sản phẩm. |
| Worker A gửi nội dung bằng token B | Worker đọc account hiện hành thay vì owner của operation. | Owner trong outbox + credential scope + guard trước mạng/ACK. |
| WorkManager ACK A xóa operation B | Xóa bằng note ID không scoped, không kiểm tra operation ID/owner. | Transaction với operation ID, account, revision và ownership check. |
| Refresh token A ghi đè token B | Token store một ô mutable toàn cục. | Phân vùng refresh/session, compare-and-set cho đúng đời token. |
| `SavedStateHandle` mở lại dữ liệu A dưới B | Bản nháp/session cũ được restore không kiểm tra owner. | Gắn key phiên/owner, không lưu token, reset state khi switch. |
| Test mạng lúc pass lúc fail | Dùng `Thread.sleep` để mong B trả trước. | Fake callback/`CompletableDeferred` và scheduler xác định. |
| Có icon spinner nên tưởng đã bảo vệ phiên | UI loading không chặn mọi response cũ. | Tách pending/sync state, assert dữ liệu hiển thị cuối và side effect Room. |
| Dữ liệu B đúng nhưng log chứa nội dung A | Log request/response chứa ghi chú/token. | HTTP logging có redaction, tắt body logging trong release. |
| Chỉ kiểm tra Compose mà backend trả nhầm owner | Client-side check không thay authorization. | Backend kiểm tra access control mỗi request; contract/security test độc lập. |
| Chuyển account đợi request A xong | Thao tác network cũ được await trong đường switch. | Invalidate phiên A, show B loading ngay; không giữ mutex qua HTTP. |

### Một tình huống đặc biệt: response cũ hoàn tất ngay lúc đổi phiên

Với công việc bất đồng bộ, thứ tự thao tác là quan trọng:

- **ACK/commit A xảy ra trước** khi B được kích hoạt dưới cùng session lock: đó vẫn là thao tác thuộc thời điểm A active. Nhưng UI sau khi B active **không được quan sát dữ liệu A**; Room phải phân vùng owner.
- **B được kích hoạt trước** rồi callback A mới xin quyền publish/commit: `publishIfCurrent(A1)`/`commitIfCurrent(A1)` phải trả false.
- **A1 bị hủy giữa lúc chờ mạng:** coroutine hợp tác sẽ không publish. Nếu SDK không hợp tác, epoch guard là tuyến phòng thủ thứ hai.
- **B bị logout ngay sau response B:** kể cả một callback B thành công rồi mới tới màn hình, `visibleForSession(null, Content(B))` cho `SignedOut`, không render dữ liệu B khi đã logout.

Do vậy, chỉ làm `if (session == current)` ở **đầu** request không đủ. Kiểm tra phải ở **thời điểm công bố/commit**, được tuần tự hóa với thao tác đổi phiên.

## 14. Bài thực hành: đổi A→B khi A vẫn đang tải

**Bối cảnh:** Bạn phát triển ứng dụng sổ tay Android dùng Kotlin, Jetpack Compose, ViewModel, Retrofit, Room và WorkManager. Có hai tài khoản A/B đã được xác thực bằng credential riêng. Người dùng có thể chuyển tài khoản khi request còn chờ. Backend luôn kiểm tra authorization trên token; bài thực hành chỉ kiểm tra **race và phân vùng trong client**, không giả định server tự động chặn callback cũ.

Dữ liệu bài:

| Phiên | `SessionKey` | Request | Response mẫu |
| --- | --- | --- | --- |
| A lần 1 | `("account-a", "a1")` | `GET /notes` của A | `[note-a1: "Kế hoạch Kotlin"]` |
| B lần 1 | `("account-b", "b1")` | `GET /notes` của B | `[note-b1: "Báo cáo dự án"]` |
| A lần 2 (mở rộng) | `("account-a", "a2")` | `GET /notes` của A sau đăng nhập lại | `[note-a2: "Ôn Room"]` |

Timeline bắt buộc trong **kịch bản chính**:

```text
t0: A1 đang active, gửi request A1 nhưng chưa có response.
t1: Người dùng kích hoạt B1; request B1 được gửi.
t2: Response B1 về trước → hiển thị note-b1.
t3: Response A1 về sau → callback A1 được gọi dù app đã cancel.
Kỳ vọng: cuối cùng vẫn hiển thị đúng ghi chú của B1.
```

Các câu từ 8 trở đi nếu giới thiệu tình huống khác (401, Room cache, A2...) thì là **ca độc lập**, không tự cộng dồn trạng thái với kịch bản chính.

### Đề bài

1. Vẽ timeline t0–t3. Với một biến `_notes` chung mà hai coroutine đều ghi trực tiếp, sau t3 danh sách là A hay B? Vì sao?
2. Giải thích khác nhau giữa `accountId`, `SessionKey.epoch`, access token và revision của ghi chú. Tại sao dùng mỗi `accountId` không đủ cho A1→B1→A2?
3. Viết `SessionCoordinator` có `activate(accountId)` tạo epoch mới và một thao tác `publishIfCurrent(key)` tuần tự hóa với chuyển account. Có được gọi HTTP trong đoạn khóa không?
4. Viết `ViewModel` nhận `sessions.active` và dùng `collectLatest` để hủy request cũ. Sau khi repository trả dữ liệu, điều kiện nào phải đúng trước khi publish `Content`?
5. Viết điều kiện để màn B không bao giờ hiển thị `Content(A1)` khi hai StateFlow tạm lệch nhịp. Nếu chuyển account khi `LazyColumn` có remembered item state thì nên xử lý gì?
6. Tạo fake callback không tuân thủ cancellation. Cho B trả trước A, khẳng định cuối cùng `remoteId` đang hiển thị vẫn là `note-b1`. Vì sao test gõ/đợi mạng thật không xác định?
7. Sau A1→B1→A2, nếu response của A1 về cuối, có thể chấp nhận vì `accountId="account-a"` trùng A2 không? Cần so sánh gì?
8. **Ca độc lập:** A1 nhận 401 sau khi người dùng đã vào B1. App có được gọi logout toàn cục để đăng xuất B1 không? Hãy nêu cách guard.
9. **Ca độc lập:** A và B đều có một ghi chú với `remoteId = "42"`. Đề xuất primary key Room và câu SQL query để B chỉ thấy note B.
10. **Ca độc lập:** WorkManager đang xử lý pending operation của A nhưng người dùng chuyển sang B. Worker có được dùng access token B để tiếp tục upload payload A? Nêu hai chính sách hợp lệ với outbox A.
11. **Ca độc lập:** repository kiểm tra `sessions.active.value == A1`, gọi `delay(100)`, rồi ghi A vào Room. Có an toàn không? Viết lại ranh giới kiểm tra/commit.
12. Nếu người dùng logout A khi có ghi chú chưa đồng bộ, có nên gọi `dao.deleteAll()` ngay không? Nêu xung đột giữa quyền riêng tư và bảo toàn dữ liệu.
13. Nêu ít nhất **tám ca kiểm thử** gồm response đảo thứ tự, A→B→A, 401 cũ, cache Room, callback không hủy, WorkManager owner và điều hướng Back.
14. Đưa ra checklist tối thiểu trước khi phát hành để kiểm tra không có dữ liệu phiên A xuất hiện ở màn B, kể cả khi offline và sau process death.

### Tự đối chiếu

**1. Timeline và lỗi:** gửi A trước B nhưng B trả trước A. Nếu không guard, `_notes` nhận B ở t2 rồi nhận A ở t3 nên **cuối cùng hiển thị A dưới header B**. Đây là kết quả sai và có nguy cơ lộ dữ liệu chéo tài khoản.

**2. Phân biệt:** `accountId` định danh chủ sở hữu, epoch định danh **đời phiên** mỗi lần kích hoạt, access token là credential bí mật server dùng để xác thực, revision là phiên bản dữ liệu ghi chú. A1 và A2 có cùng accountId nhưng **khác epoch**; response của A1 không thuộc A2.

**3. SessionCoordinator:** xem mục 4. Cốt lõi là kích hoạt và `publishIfCurrent` cùng dùng một mutex, chỉ ghi state khi toàn bộ `SessionKey` khớp; **không gọi HTTP trong lock**. Chỉ đặt thao tác publish không suspend hoặc transaction local rất ngắn bên trong lock.

**4. ViewModel:** dùng `sessions.active.collectLatest { key -> repository.fetchNotes(key) }` rồi `sessions.publishIfCurrent(key) { response.value = Content(key, notes) }`. Cancellation hỗ trợ hủy request cũ; guard hỗ trợ callback/adapter không hợp tác. Cả error cũng gắn key.

**5. Render:** `visibleForSession(activeKey, responseState)` trả `Loading(B1)` nếu response là `Content(A1)`; `null` active trả `SignedOut`. Khi đổi epoch, dùng `key(epoch)` để reset subtree Compose/paging/remembered state nhạy cảm; không chỉ thay header.

**6. Test đảo thứ tự:** fake giữ callback A1 và B1, cho `deliver(B1, [note-b1])` rồi `deliver(A1, [note-a1])`. Sau mỗi lần chạy scheduler, assert danh sách cuối vẫn chứa **note-b1**. Không dùng `Thread.sleep` vì tốc độ mạng/CI không ổn định.

**7. A→B→A:** không nhận response A1 khi A2 đang active; so sánh **`SessionKey(accountId, epoch)`**, không chỉ chuỗi `accountId`. `a1 != a2`.

**8. 401 cũ:** gọi `invalidateIfCurrent(A1)` trả false nếu active là B1; B không bị đăng xuất. Token refresh và snackbar cũng phải guard bằng session gốc.

**9. Room:** dùng khóa chính **`(ownerAccountId, remoteId)`**. Query `SELECT * FROM account_notes WHERE ownerAccountId = :owner` với `owner = "account-b"`; không xóa/replace bảng chung. Revision update phải được bảo vệ riêng.

**10. WorkManager:** không được dùng token B cho payload A. Có thể **tạm giữ outbox A và resume khi A login lại** hoặc, nếu sản phẩm hỗ trợ multi-account background và có quyền, **tiếp tục bằng credential A hợp lệ riêng**, luôn giữ owner/operation ID/metadata của A. Server vẫn xác minh quyền.

**11. Race check–suspend–write:** không an toàn. Cần `sessions.commitIfCurrent(A1) { database.withTransaction { dao.upsert... } }` với transaction ngắn/owner scope; hoặc một cơ chế epoch+version guard bền vững khác. Mạng phải ở ngoài guard.

**12. Logout và dữ liệu offline:** xóa `deleteAll()` có thể làm mất ghi chú A chưa sync và xóa cả cache B. Cần chính sách riêng account về giữ dữ liệu mã hóa, đồng bộ/xác nhận trước logout hoặc cảnh báo rủi ro trước khi xóa. Không cho B thấy dữ liệu A dù tạm giữ trên thiết bị.

**13. Test cases:** B trả trước A; A→B→A; A 401 sau B; callback A không tuân thủ cancel; render `Content(A)` khi active B; Room remote ID trùng 42 nhưng owner khác; response A commit muộn; Worker A không dùng token B; back stack không lộ A; refresh token A không ghi đè token B; logout khi outbox A pending; restore sau process death. Chạy nhiều lớp: unit test guard, Room instrumentation, Compose UI và contract test auth.

**14. Checklist:** epoch mới mỗi lần kích hoạt; tất cả response/error/callback có key; guard publish có thứ tự với switch; repository/token provider đúng credential của key; Room/WorkManager có owner; không blind delete cache; reset navigation/remember/saved state; test forced late response và multi-account; không log token/note; kiểm thử offline/process death; backend authorization mỗi endpoint.

## 15. Checklist triển khai và phát hành

Trước khi đưa tính năng chuyển tài khoản lên Google Play, rà soát:

- **Nhận diện:** accountId thuộc danh tính được xác thực, epoch mới cho mỗi lần activate/re-login; không xem epoch như token hoặc server authorization.
- **UI:** header và content đều xuất phát từ state đúng SessionKey; render guard không vẽ một khung hình Content A trên B; reset subtree/Navigation đúng chính sách.
- **Request:** capture session key lúc gửi, cancel khi đổi, guard cả success/failure/callback. Không swallow `CancellationException`.
- **Auth:** token B không đi vào request A đang retry; lỗi 401 A không logout B; refresh token được khóa theo đúng phiên.
- **Room:** entity/query/cache phân vùng bằng owner, ID ghi chú không được giả định global nếu server chỉ bảo đảm unique trong một account; chống response cũ ghi lùi revision.
- **Offline:** không xóa ghi chú/outbox của A tùy tiện khi logout; B không thể đọc dữ liệu A khi offline.
- **WorkManager:** mỗi operation có owner và ID; Worker không tự gắn owner theo `currentAccount`, retry giữ đúng payload/credential scope và dùng backend idempotency.
- **Bảo mật:** server kiểm tra quyền mỗi request; client không tin accountId do dữ liệu chưa xác thực gửi; không log note/token hoặc lưu token plaintext vào state.
- **Vòng đời:** thử xoay màn, dừng ứng dụng, process death, logout/login và Back; state nhạy cảm cũ không được khôi phục sai tài khoản.
- **Kiểm thử tự động:** callback A về muộn, B trả trước A, A→B→A, 401 cũ, Room owner key, cache, WorkManager, Compose và navigation.
- **Release:** xem crash/log đã redact, bug report hiển thị sai account, kết quả truy vấn stale; nếu thay Room schema, phải có migration kiểm thử dữ liệu cũ trước rollout.
- **Khôi phục:** chính sách rollback/dừng rollout không được mặc định xóa dữ liệu người dùng để làm hết lỗi phân vùng.

## Ghi nhớ

**Một phản hồi hợp lệ từ server vẫn có thể không còn hợp lệ với màn hình hiện tại.** Khi người dùng chuyển từ tài khoản A sang B trong lúc request A đang chờ, mọi kết quả, lỗi, refresh token và callback của A phải giữ ngữ cảnh A. `collectLatest` và cancellation giúp dừng công việc cũ; `SessionKey(accountId, epoch)` và guard ngay trước publish/commit ngăn kết quả cũ ảnh hưởng màn B, kể cả A→B→A.

Đừng chỉ bảo vệ một `LazyColumn`: cache Room, outbox WorkManager, HTTP credential, dialog, navigation và saved state đều phải **phân vùng theo đúng chủ sở hữu**. Backend vẫn phải kiểm tra quyền truy cập; guard client không thay thế authorization.

### Tài liệu tham khảo chính thức

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): ranh giới UI/data và state holder.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state, unidirectional data flow.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): phát/thu thập state bất đồng bộ.
- [Android Developers — Lifecycle-aware state in Compose](https://developer.android.com/develop/ui/compose/state): `collectAsStateWithLifecycle`, Compose state và vòng đời.
- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html): `collectLatest`/`flatMapLatest` và cancellation.
- [Kotlin — Shared mutable state and concurrency](https://kotlinlang.org/docs/shared-mutable-state-and-concurrency.html): `Mutex` và tránh race check–act.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): xử lý đúng `CancellationException`.
- [Android Developers — Store data locally with Room](https://developer.android.com/training/data-storage/room): entity, query, primary key và transaction.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room outbox, đồng bộ bền vững và account-scoped data.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền/constraints/retry.
- [Android Developers — Navigation for Compose](https://developer.android.com/develop/ui/compose/navigation): back stack và điều hướng theo trạng thái xác thực.
- [Android Developers — Test Jetpack Compose apps](https://developer.android.com/develop/ui/compose/testing): kiểm tra state và nội dung hiển thị.
- [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): kiểm soát xác thực, lưu trữ và rò rỉ dữ liệu ứng dụng di động.
