# Kiểm tra liên kết tới ghi chú không tồn tại hoặc không có quyền đọc

Trong ứng dụng Android dùng **Kotlin và Jetpack Compose**, một ghi chú có thể được mở từ danh sách, thông báo hoặc **liên kết HTTPS** do người khác chia sẻ. Người dùng chạm vào liên kết minh họa `https://notes.example.com/n/note-42` và kỳ vọng thấy nội dung. Nhưng ID ấy có thể không còn tồn tại, đã bị xóa, thuộc một tài khoản khác hoặc đã bị thu hồi quyền đọc. Nếu ứng dụng chỉ dựa vào việc ID xuất hiện trong URL để mở dữ liệu cũ từ Room, nó có thể hiển thị sai và **làm lộ thông tin riêng tư**.

Bài thuộc chương **Điều hướng** hướng dẫn thiết kế và kiểm thử đường đi từ **deep link → Navigation Compose → ViewModel → repository → màn hình kết quả**, bao gồm các trường hợp không tồn tại, không có quyền, chưa đăng nhập, mất mạng và đổi tài khoản. Ngữ cảnh là ứng dụng ghi chú có ViewModel/StateFlow, Room lưu cục bộ và WorkManager đồng bộ khi cần. Mọi kiểm tra quyền đọc cuối cùng phải do hệ thống dữ liệu có thẩm quyền, thường là backend, quyết định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **URI/deep link**, **Android App Link**, **navigation destination** và **quyền đọc dữ liệu**.
2. Trích xuất và kiểm tra ID ghi chú từ route mà không coi ID hợp lệ là bằng chứng được phép đọc.
3. Thiết kế `NoteUiState` cho các kết quả tải được, không thể mở, cần đăng nhập, mất kết nối và lỗi bất thường.
4. Ánh xạ `404 Not Found` và `403 Forbidden` thành thông báo phù hợp với chính sách không tiết lộ sự tồn tại của dữ liệu.
5. Viết unit test với fake repository, Compose UI test và smoke test mở link từ ngoài ứng dụng trên thiết bị.
6. Kiểm thử cold/warm start, Back, đổi tài khoản, thu hồi quyền và dữ liệu cache cũ.

**Giả định của ví dụ:** app có màn `home` (Danh sách) và `note/{noteId}` (Chi tiết). Link công khai có mẫu `https://notes.example.com/n/{noteId}`. Miền `notes.example.com` là **miền minh họa**, không phải App Link đã được xác minh; khi phát hành cần thay bằng miền HTTPS thật mà sản phẩm quản lý. `noteId` chỉ là định danh, không phải token cấp quyền.

## 2. Mở đúng màn hình khác với được đọc dữ liệu

| Lớp | Chức năng | Điều không được suy ra |
| --- | --- | --- |
| **URI/deep link** | Truyền địa chỉ đích và một ID như `note-42`. | Không chứng minh ID có tồn tại hoặc được cấp quyền. |
| **Android App Link** | Liên kết HTTPS được hệ điều hành xác minh để điều hướng tới app. | Không xác thực người dùng với dịch vụ ghi chú. |
| **Navigation Compose** | Chọn destination `note/{noteId}` và cung cấp argument. | Không tự áp chính sách chia sẻ/ACL của backend. |
| **ViewModel/repository** | Tải trạng thái và phân biệt kết quả truy cập. | Không thể thay xác thực server chỉ bằng kiểm tra UI. |
| **Backend** | Xác thực và ủy quyền cho mỗi yêu cầu tài nguyên. | Không được tin vào `noteId` vì nó đi từ client. |

```text
https://notes.example.com/n/note-42
             │ ACTION_VIEW / App Link
             ▼
MainActivity + Navigation Compose
             │ route note/{noteId}
             ▼
NoteViewModel(noteId="note-42") → Loading
             │ repository.lookup(noteId)
             ▼
        Kết quả tra cứu
             │
             ├── Found(note) ──────────► Ready(note)
             ├── NotFound / Forbidden ─► Unavailable
             ├── NeedSignIn ───────────► SignInRequired
             ├── Offline ──────────────► Offline
             └── OtherError ───────────► Failure
```

Chỉ khi repository trả `Found(note)` trong **phiên được phép truy cập**, ViewModel mới phát dữ liệu có nội dung. Những màn hình lỗi không được mang theo tiêu đề, body, email chủ ghi chú hay metadata riêng tư từ lần mở trước.

## 3. Ma trận quyết định cho liên kết bất thường

| Tình huống | Kết quả/hợp đồng | UI phù hợp | Hành động |
| --- | --- | --- | --- |
| Ghi chú tồn tại và tài khoản được đọc | `Found(note)` | `Ready` hiển thị nội dung. | Xem, quay về danh sách. |
| ID không có bản ghi | `NotFound` (thường 404). | `Unavailable`: “Không thể mở ghi chú này”. | Về danh sách. |
| Có bản ghi nhưng không có quyền đọc | `Forbidden` (có thể 403 hoặc 404 theo chính sách server). | Cũng `Unavailable`, không xác nhận sự tồn tại. | Về danh sách; không hiện metadata. |
| Chưa đăng nhập/phiên không hợp lệ | `NeedSignIn` (thường 401). | `SignInRequired`. | Đăng nhập rồi **kiểm tra lại quyền**. |
| ID rỗng, quá dài hoặc định dạng không hợp lệ | Bị từ chối ở tầng route/ViewModel. | Màn link không hợp lệ/`Unavailable`. | Không query server nếu client đã từ chối. |
| Mất mạng hoặc timeout | `Offline`. | “Chưa thể kiểm tra ghi chú”. | Thử lại; không tự kết luận bị xóa. |
| Server lỗi bất thường | `OtherError`. | Lỗi chung, an toàn. | Thử lại/báo lỗi theo chính sách. |
| Đang xem rồi bị thu hồi quyền | Lượt kiểm tra sau trả `Forbidden`. | Xóa nội dung đang hiển thị, chuyển `Unavailable`. | Không cho thao tác tiếp. |

### 3.1. 401, 403 và 404 không thể tùy tiện đổi nghĩa

- **401** thường phản ánh vấn đề xác thực. UI có thể mời đăng nhập nhưng sau đó phải kiểm tra lại với phiên mới.
- **403** thường phản ánh thiếu quyền sau xác thực; nếu báo “Ghi chú này tồn tại nhưng thuộc người khác”, UI có thể tiết lộ thông tin không được phép.
- **404** có thể nghĩa tài nguyên không có **hoặc** server có chủ đích che giấu tài nguyên mà người dùng không được biết là tồn tại.

Quy tắc chính xác do **hợp đồng API** quyết định. Client có thể giữ các kết quả nội bộ khác nhau để test, nhưng ánh xạ cả `NotFound` và `Forbidden` thành cùng màn an toàn khi chính sách riêng tư yêu cầu. Không dùng nội dung `response.errorBody()` chứa thông tin nhạy cảm làm thông báo hiển thị.

### 3.2. Offline không phải NotFound

`IOException` hoặc timeout chỉ cho thấy client **chưa kiểm tra được**. Nếu có cache Room từ lần xem trước, phải xem tài khoản hiện tại và **chính sách đọc offline** có cho phép dùng cache hay không. Với dữ liệu riêng tư có khả năng bị thu hồi quyền, đặc biệt sau khi đổi tài khoản, không mặc định hiển thị cache của phiên cũ để “vượt lỗi” mạng hoặc 403.

## 4. Cấu hình Android App Link và route Navigation Compose

### 4.1. Manifest chỉ nhận link thuộc miền và đường dẫn dự kiến

Ví dụ khai báo trong `AndroidManifest.xml` cho Activity có `NavHost`:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="notes.example.com"
            android:pathPrefix="/n/" />
    </intent-filter>
</activity>
```

Để App Link được hệ thống **xác minh**, cần dùng miền HTTPS thật, tệp **Digital Asset Links** tại `https://<host>/.well-known/assetlinks.json` và thông tin package/chứng chỉ ký thích hợp. `android:autoVerify="true"` không tự bảo đảm trạng thái verified; trên thiết bị chưa xác minh, link có thể mở trình duyệt hoặc xuất hiện lựa chọn ứng dụng. Dù đã được xác minh, hệ thống Android vẫn **không cấp quyền đọc note**.

### 4.2. Khai báo route, argument và URI pattern

Ví dụ một Activity dùng Navigation Compose:

```kotlin
// NotesNavGraph.kt - rút gọn để tập trung vào deep link
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.navigation.NavType
import androidx.navigation.navArgument
import androidx.navigation.navDeepLink
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

private const val HOME_ROUTE = "home"
private const val NOTE_ROUTE = "note/{noteId}"
private const val NOTE_LINK = "https://notes.example.com/n/{noteId}"

@Composable
fun NotesNavGraph(
    repository: NotesRepository,
    onSignInRequested: () -> Unit
) {
    val navController = rememberNavController()

    NavHost(navController, startDestination = HOME_ROUTE) {
        composable(HOME_ROUTE) {
            // App thật đặt NotesHomeScreen tại đây.
            Text("Danh sách ghi chú")
        }
        composable(
            route = NOTE_ROUTE,
            arguments = listOf(
                navArgument("noteId") { type = NavType.StringType }
            ),
            deepLinks = listOf(navDeepLink { uriPattern = NOTE_LINK })
        ) { entry ->
            val noteId = entry.arguments?.getString("noteId")
            val goHome = {
                if (!navController.popBackStack()) {
                    navController.navigate(HOME_ROUTE) {
                        launchSingleTop = true
                    }
                }
            }
            if (noteId.isNullOrBlank()) {
                NoteUnavailableScreen(onGoHome = goHome)
            } else {
                NoteRoute(
                    noteId = noteId,
                    backStackEntry = entry,
                    repository = repository,
                    onGoHome = goHome,
                    onSignInRequested = onSignInRequested
                )
            }
        }
    }
}
```

Các thành phần `NoteRoute` và `NoteUnavailableScreen` được định nghĩa ở phần 7. `NotesRepository` được truyền từ **composition root**; không tạo database trong body Composable. Mã mẫu chỉ định tuyến một path parameter, không tự động cho phép mọi URI; Android intent filter, host và route cần tương thích.

URI là **đầu vào không đáng tin cậy**: cần kiểm tra ID sau khi Navigation giải mã argument, không nối chuỗi không an toàn vào SQL/URL hoặc tự suy ra quyền từ việc một path match thành công. Khi điều hướng nội bộ với ID chứa ký tự đặc biệt, ưu tiên API typed route/encode tương ứng phiên bản Navigation thay vì ghép đường dẫn thô.

### 4.3. Cold start, warm start và Back

- **Cold start:** Activity chưa chạy; Android khởi tạo app bằng intent link. UI cần hiển thị Loading, rồi một kết quả rõ ràng.
- **Warm start:** app đang mở, có link mới. Kiểm tra intent mới đến đúng destination theo `launchMode` và cách NavController xử lý.
- **Nhiều link liên tiếp:** mở A rồi B không được thoáng hiện nội dung A ở màn B. Mỗi `NavBackStackEntry` nên sở hữu đúng ViewModel/ID.
- **Back:** khi mở từ trình duyệt hoặc thông báo có thể không có destination trước trong back stack nội bộ. Cần một nút **Về danh sách** an toàn.

Nếu Activity dùng `onNewIntent()` hay `launchMode` đặc biệt, kiểm tra cách Navigation xử lý deep link mới trong phiên bản thư viện thực tế. Không gọi xử lý cùng intent nhiều lần dẫn tới điều hướng trùng; cũng không thay đổi `singleTop`/`singleTask` tùy tiện chỉ để làm một bài kiểm thử pass.

## 5. Repository trả kết quả có nghĩa thay vì nullable note

Interface trả `Note?` thường không đủ diễn đạt tại sao không có dữ liệu. Tách các tình huống:

```kotlin
// com/example/notes/domain/NotesRepository.kt
package com.example.notes.domain

data class Note(
    val id: String,
    val title: String,
    val body: String
)

sealed interface NoteLookupResult {
    data class Found(val note: Note) : NoteLookupResult
    data object NotFound : NoteLookupResult
    data object Forbidden : NoteLookupResult
    data object NeedSignIn : NoteLookupResult
    data object Offline : NoteLookupResult
    data object OtherError : NoteLookupResult
}

interface NotesRepository {
    suspend fun lookup(noteId: String): NoteLookupResult
}
```

UI không bắt buộc phải phơi mọi loại kết quả domain. Ví dụ `NotFound`/`Forbidden` có thể cùng thành `Unavailable`, trong khi `NeedSignIn` có hành động đăng nhập và `Offline` có hành động thử lại.

### 5.1. Ví dụ Retrofit ánh xạ HTTP response

```kotlin
// com/example/notes/data/RemoteNotesRepository.kt
package com.example.notes.data

import com.example.notes.domain.Note
import com.example.notes.domain.NoteLookupResult
import com.example.notes.domain.NotesRepository
import java.io.IOException
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException
import retrofit2.http.GET
import retrofit2.http.Path

data class NoteDto(
    val id: String,
    val title: String,
    val body: String
)

interface NotesApi {
    @GET("notes/{noteId}")
    suspend fun getNote(@Path("noteId") id: String): NoteDto
}

class RemoteNotesRepository(
    private val api: NotesApi
) : NotesRepository {
    override suspend fun lookup(noteId: String): NoteLookupResult =
        try {
            val dto = api.getNote(noteId)
            NoteLookupResult.Found(
                Note(dto.id, dto.title, dto.body)
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (http: HttpException) {
            when (http.code()) {
                401 -> NoteLookupResult.NeedSignIn
                403 -> NoteLookupResult.Forbidden
                404 -> NoteLookupResult.NotFound
                else -> NoteLookupResult.OtherError
            }
        } catch (network: IOException) {
            NoteLookupResult.Offline
        }
}
```

Đây là **hợp đồng API minh họa**: server thực tế có thể trả 404 nhằm giấu tài nguyên bị cấm hoặc cần xử lý refresh token trước khi trả 401. Backend phải tự xác thực và ủy quyền cho **mỗi yêu cầu**, không tin rằng ứng dụng chỉ gửi những ID đã hiện trong danh sách. Regex/route ở client không thay thế kiểm tra đó; tránh log token, nội dung ghi chú hoặc lỗi HTTP thô ra UI.

## 6. ViewModel: không tiết lộ dữ liệu trước khi được phép đọc

Trạng thái UI bất biến:

```kotlin
// com/example/notes/ui/NoteUiState.kt
package com.example.notes.ui

import com.example.notes.domain.Note

sealed interface NoteUiState {
    data object Loading : NoteUiState
    data class Ready(val note: Note) : NoteUiState
    data object Unavailable : NoteUiState
    data object SignInRequired : NoteUiState
    data object Offline : NoteUiState
    data object Failure : NoteUiState
}
```

`Unavailable` cố ý không mang tiêu đề, body, owner hay metadata; `Ready` chỉ được tạo sau `Found(note)` cho phiên còn hợp lệ. Nếu người dùng đổi tài khoản hoặc chính sách yêu cầu kiểm tra lại quyền, dữ liệu từ phiên cũ không được tiếp tục ở Ready trong lúc kiểm tra.

### 6.1. Kiểm tra ID, retry và tránh kết quả request cũ ghi đè

```kotlin
// com/example/notes/ui/NoteViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.domain.NoteLookupResult
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteViewModel(
    private val noteId: String,
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow<NoteUiState>(NoteUiState.Loading)
    val uiState: StateFlow<NoteUiState> = _uiState.asStateFlow()

    private var currentJob: Job? = null
    private var generation = 0L

    init { load(force = true) }

    // ID opaque minh họa: chữ/số/gạch dưới/gạch ngang, tối đa 64 ký tự.
    // Định dạng sản phẩm có thể khác; backend vẫn tự kiểm tra đầu vào.
    private fun validId(value: String): Boolean =
        value.matches(Regex("[A-Za-z0-9_-]{1,64}"))

    fun retry() {
        if (_uiState.value == NoteUiState.Offline ||
            _uiState.value == NoteUiState.Failure ||
            _uiState.value == NoteUiState.SignInRequired
        ) {
            load(force = false)
        }
    }

    // App cần gọi khi tài khoản/phiên thay đổi hoặc phải tái kiểm tra quyền.
    fun onSessionChanged() { load(force = true) }

    private fun load(force: Boolean) {
        // Các callback UI được gọi tuần tự trên Main trong ví dụ này.
        if (!force && currentJob?.isActive == true) return
        if (force) currentJob?.cancel()
        val requestGeneration = ++generation

        // Loại Ready của phiên cũ trước khi gọi repository.
        _uiState.value = NoteUiState.Loading

        if (!validId(noteId)) {
            _uiState.value = NoteUiState.Unavailable
            return
        }

        currentJob = viewModelScope.launch {
            try {
                val result = repository.lookup(noteId)
                if (requestGeneration != generation) return@launch

                _uiState.value = when (result) {
                    is NoteLookupResult.Found ->
                        NoteUiState.Ready(result.note)
                    NoteLookupResult.NotFound,
                    NoteLookupResult.Forbidden ->
                        NoteUiState.Unavailable
                    NoteLookupResult.NeedSignIn ->
                        NoteUiState.SignInRequired
                    NoteLookupResult.Offline ->
                        NoteUiState.Offline
                    NoteLookupResult.OtherError ->
                        NoteUiState.Failure
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (unexpected: Exception) {
                if (requestGeneration == generation) {
                    _uiState.value = NoteUiState.Failure
                }
            }
        }
    }
}
```

Giá trị `generation` giúp bỏ kết quả **đến muộn** từ lượt kiểm tra quyền đã lỗi thời, bên cạnh việc `currentJob.cancel()` yêu cầu hủy coroutine cũ. Nếu nhiều nguồn gọi song song từ các thread, cần tuần tự hóa quyền truy cập state/generation; ví dụ này giả định các sự kiện trên Main. Trường `noteId` là dữ liệu nhập không tin cậy, nên regex chỉ là bước lọc cú pháp, không phải chứng nhận quyền.

### 6.2. Thu hồi quyền khi màn hình đã mở

Nếu người dùng đang nhìn thấy ghi chú và backend thu hồi quyền, app phải có chiến lược **tái kiểm tra** khi phiên/quyền thay đổi hoặc refresh theo chính sách. Khi có tín hiệu đó, `onSessionChanged()` đưa state về Loading, bỏ nội dung Ready cũ, rồi kết quả Forbidden/NotFound chuyển sang Unavailable. Chỉ reset state màn hình không tự loại bỏ bản ghi nhạy cảm khỏi cache Room, snapshot hoặc dữ liệu đã tải; các nguồn lưu đó cũng phải tuân theo chính sách tài khoản và quyền đọc offline.

## 7. Route và UI Compose: một destination, một trạng thái an toàn

Một route nên ghép dữ liệu từ Navigation với ViewModel và UI, trong khi UI nhận state/callback mà không tự tải dữ liệu. ViewModel được scope theo **`NavBackStackEntry`**, tránh dùng nhầm cùng một ViewModel cho hai ghi chú khác nhau:

```kotlin
// com/example/notes/ui/NoteRoute.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavBackStackEntry
import com.example.notes.domain.NotesRepository

class NoteViewModelFactory(
    private val noteId: String,
    private val repository: NotesRepository
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(modelClass == NoteViewModel::class.java)
        @Suppress("UNCHECKED_CAST")
        return NoteViewModel(noteId, repository) as T
    }
}

@Composable
fun NoteRoute(
    noteId: String,
    backStackEntry: NavBackStackEntry,
    repository: NotesRepository,
    onGoHome: () -> Unit,
    onSignInRequested: () -> Unit
) {
    val factory = remember(noteId, repository) {
        NoteViewModelFactory(noteId, repository)
    }
    val vm: NoteViewModel = viewModel(
        viewModelStoreOwner = backStackEntry,
        factory = factory
    )
    val state by vm.uiState.collectAsStateWithLifecycle()

    NoteScreen(
        state = state,
        onRetry = vm::retry,
        onGoHome = onGoHome,
        onSignInRequested = onSignInRequested
    )
}
```

Ví dụ dùng `ViewModelProvider.Factory` cơ bản. Nếu dự án sử dụng `CreationExtras`, `SavedStateHandle` hoặc Hilt, hãy tạo ViewModel theo API thích hợp với phiên bản Lifecycle hiện tại; nguyên tắc cần giữ là **ViewModel thuộc entry đang mở và repository được truyền từ ngoài**. Sau đăng nhập, app thật phải gắn kết quả thay đổi phiên với `onSessionChanged()` hoặc một luồng reload tương đương; việc bấm nút Đăng nhập **chưa** phải bằng chứng đã được quyền đọc.

### 7.1. UI hiển thị thông điệp trung tính thay vì nội dung cũ

```kotlin
// com/example/notes/ui/NoteScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteScreen(
    state: NoteUiState,
    onRetry: () -> Unit,
    onGoHome: () -> Unit,
    onSignInRequested: () -> Unit
) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(
            modifier = Modifier.padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            when (state) {
                NoteUiState.Loading -> {
                    CircularProgressIndicator()
                    Text("Đang kiểm tra ghi chú")
                }
                is NoteUiState.Ready -> {
                    Text(
                        state.note.title,
                        style = MaterialTheme.typography.titleLarge
                    )
                    Text(state.note.body)
                    Button(onClick = onGoHome) { Text("Về danh sách") }
                }
                NoteUiState.Unavailable -> {
                    Text("Không thể mở ghi chú này")
                    Text("Liên kết có thể không còn dùng được.")
                    Button(onClick = onGoHome) { Text("Về danh sách") }
                }
                NoteUiState.SignInRequired -> {
                    Text("Hãy đăng nhập để tiếp tục")
                    Button(onClick = onSignInRequested) { Text("Đăng nhập") }
                    Button(onClick = onGoHome) { Text("Về danh sách") }
                }
                NoteUiState.Offline -> {
                    Text("Chưa thể kiểm tra ghi chú khi mất kết nối")
                    Button(onClick = onRetry) { Text("Thử lại") }
                    Button(onClick = onGoHome) { Text("Về danh sách") }
                }
                NoteUiState.Failure -> {
                    Text("Đã xảy ra lỗi khi mở ghi chú")
                    Button(onClick = onRetry) { Text("Thử lại") }
                    Button(onClick = onGoHome) { Text("Về danh sách") }
                }
            }
        }
    }
}

@Composable
fun NoteUnavailableScreen(onGoHome: () -> Unit) {
    NoteScreen(
        state = NoteUiState.Unavailable,
        onRetry = {},
        onGoHome = onGoHome,
        onSignInRequested = {}
    )
}
```

Trạng thái `Unavailable` **không chứa `Note`**, do đó `NoteScreen` không có gì để vô tình đọc title/body từ phiên trước. Trong ứng dụng thực, màn lỗi nên có nhãn rõ cho TalkBack, vùng chạm hợp lý và lối trở về. Nếu link mở trực tiếp từ browser/notification, nút “Về danh sách” là phương án an toàn ngay cả khi không có màn hình nội bộ nào phía dưới trong back stack.

## 8. Đăng nhập, đổi tài khoản và cache Room

Một link tới dữ liệu riêng tư phải xử lý đúng các trường hợp:

1. **Chưa đăng nhập:** lưu mục tiêu mở lại ở nơi thích hợp (chẳng hạn ID/route cần thiết), không đặt access token trong link. Sau khi đăng nhập, **revalidate** bằng tài khoản mới rồi mới hiển thị Ready.
2. **Đã đăng nhập nhưng sai tài khoản:** backend trả kết quả từ chối; không tự chuyển tài khoản hoặc tiết lộ chủ sở hữu ghi chú.
3. **Đổi tài khoản khi đang xem:** lập tức bỏ nội dung Ready của tài khoản cũ, vô hiệu hóa request đang chờ, truy vấn lại với phiên mới.
4. **Quyền bị thu hồi:** không tiếp tục hiển thị dữ liệu từ cache/Flow của phiên cũ chỉ vì từng có quyền.

### 8.1. Khi nào link tự mang quyền?

Trong bài, `noteId` chỉ là **định danh**. Nếu sản phẩm cho phép **liên kết chia sẻ có token/capability**, cần một hợp đồng backend khác: phạm vi quyền, thời hạn, thu hồi, tránh rò qua log, analytics, referrer và thông báo. Không suy rằng mọi liên kết biết ID đều là link chia sẻ hợp lệ.

### 8.2. Room offline cache không được bỏ qua authorization

Nếu Room chứa ghi chú từng xem bằng tài khoản A, sau khi đăng xuất/đổi tài khoản B, một query cache theo `noteId` mà không phân vùng theo account có thể tiết lộ dữ liệu. Những biện pháp tùy chính sách sản phẩm gồm **phân vùng cache theo user**, xóa bản sao khi đăng xuất, mã hóa dữ liệu nhạy cảm và kiểm soát quyền đọc offline. Không dùng cache để vượt qua `Forbidden`:

```kotlin
// CẢNH BÁO: ví dụ anti-pattern, không làm với ghi chú riêng tư.
if (serverResult == NoteLookupResult.Forbidden) {
    // showCachedNoteFromPreviousAccount(noteId) // không an toàn
}
```

**WorkManager** có thể xử lý đồng bộ khi app ở nền, nhưng worker cũng cần hoạt động theo tài khoản/phiên phù hợp. Không tiếp tục tải hoặc đẩy ghi chú bằng token của phiên không còn hợp lệ; khi nhận 403/404 theo hợp đồng backend, không retry vô hạn như lỗi mạng tạm thời.

## 9. Fake repository kiểm thử lỗi mà không cần mạng

Với unit test ViewModel, tạo fake có **các kết quả theo thứ tự**: thành công, không tìm thấy, thiếu quyền, offline hoặc một kết quả chưa hoàn tất. Không cần Room, máy chủ thật hay tài khoản thật.

```kotlin
// src/test/.../ScriptedNotesRepository.kt
package com.example.notes.fakes

import com.example.notes.domain.NoteLookupResult
import com.example.notes.domain.NotesRepository
import java.util.ArrayDeque
import kotlinx.coroutines.CompletableDeferred

sealed interface LookupStep {
    data class Reply(val value: NoteLookupResult) : LookupStep
    data class Wait(
        val gate: CompletableDeferred<NoteLookupResult>
    ) : LookupStep
}

class ScriptedNotesRepository(
    vararg steps: LookupStep
) : NotesRepository {
    private val queue = ArrayDeque<LookupStep>().apply {
        addAll(steps.asList())
    }
    val requestedIds = mutableListOf<String>()

    override suspend fun lookup(noteId: String): NoteLookupResult {
        requestedIds += noteId
        check(queue.isNotEmpty()) {
            "Chưa chuẩn bị kết quả cho lượt lookup này"
        }
        return when (val step = queue.removeFirst()) {
            is LookupStep.Reply -> step.value
            is LookupStep.Wait -> step.gate.await()
        }
    }
}
```

Fake chỉ mô phỏng hợp đồng và không tự đảm bảo backend bảo vệ quyền đúng. `ArrayDeque` và list ghi yêu cầu trong ví dụ được dùng tuần tự theo test scheduler; nếu cố ý kiểm thử truy cập song song đa thread, cần đồng bộ hóa fake riêng. Với test đòi quyền, phải kết hợp thêm kiểm thử backend/integration.

## 10. Unit test cho 404, 403, ID sai và retry

`viewModelScope` dựa trên Main dispatcher. Unit test JVM nên thay `Dispatchers.Main` bằng `TestDispatcher` rồi phục hồi khi test hoàn tất:

```kotlin
// src/test/.../MainDispatcherRule.kt
package com.example.notes.testing

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    private val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Mã test:

```kotlin
// src/test/.../NoteViewModelTest.kt
package com.example.notes.ui

import com.example.notes.domain.Note
import com.example.notes.domain.NoteLookupResult
import com.example.notes.fakes.LookupStep
import com.example.notes.fakes.ScriptedNotesRepository
import com.example.notes.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NoteViewModelTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun missingAndForbiddenBothShowUnavailable() = runTest {
        for (outcome in listOf(
            NoteLookupResult.NotFound,
            NoteLookupResult.Forbidden
        )) {
            val fake = ScriptedNotesRepository(LookupStep.Reply(outcome))
            val vm = NoteViewModel("note-42", fake)

            assertEquals(NoteUiState.Loading, vm.uiState.value)
            runCurrent()
            assertEquals(NoteUiState.Unavailable, vm.uiState.value)
            assertEquals(listOf("note-42"), fake.requestedIds)
        }
    }

    @Test
    fun malformedIdNeverReachesRepository() = runTest {
        val fake = ScriptedNotesRepository()
        val vm = NoteViewModel("../other-note", fake)

        assertEquals(NoteUiState.Unavailable, vm.uiState.value)
        assertEquals(0, fake.requestedIds.size)
    }

    @Test
    fun offlineThenRetryLoadsAuthorizedNoteOnce() = runTest {
        val gate = CompletableDeferred<NoteLookupResult>()
        val fake = ScriptedNotesRepository(
            LookupStep.Reply(NoteLookupResult.Offline),
            LookupStep.Wait(gate)
        )
        val vm = NoteViewModel("note-42", fake)
        runCurrent()
        assertEquals(NoteUiState.Offline, vm.uiState.value)

        vm.retry()
        vm.retry() // Trạng thái đã là Loading: bỏ qua lần này.
        runCurrent()
        assertEquals(2, fake.requestedIds.size)
        assertEquals(NoteUiState.Loading, vm.uiState.value)

        val note = Note(
            id = "note-42",
            title = "Kế hoạch offline",
            body = "Chỉ được xem sau khi đủ quyền"
        )
        gate.complete(NoteLookupResult.Found(note))
        runCurrent()

        assertEquals(NoteUiState.Ready(note), vm.uiState.value)
        assertEquals(2, fake.requestedIds.size)
    }
}
```

**Đã kiểm tra được:** 404 và 403 đều ra `Unavailable`, state không có body; ID hỏng bị từ chối trước lookup; offline có thể retry; nhấn retry lặp lúc Loading không gọi thêm. Những gì **chưa** chứng minh: API thật có chặn tài khoản thiếu quyền hay không, Android có mở URL đúng Activity hay không, và Room cache có được phân vùng theo tài khoản hay không.

### 10.1. Tình huống request cũ trả về sau khi đổi tài khoản

Một bài kiểm thử bổ sung nên tạo hai cổng `CompletableDeferred`: lần lookup của tài khoản A đang chờ, sau đó gọi `onSessionChanged()` để bắt đầu lookup theo tài khoản B. Cho kết quả B là Forbidden và cố hoàn tất kết quả A là Found. Kỳ vọng state cuối vẫn là `Unavailable`. Kiểm tra ngay sau `onSessionChanged()` state đã về Loading và không chứa body từ phiên A. Cơ chế `generation` trong ViewModel là hàng rào tránh response của request cũ ghi đè state mới, nhưng bảo mật thật còn cần repository/header xác thực và backend dùng đúng phiên hiện hành.

## 11. Compose UI test cho màn hình không thể mở

Vì `NoteScreen` là composable chỉ nhận state và callback, có thể kiểm tra UI mà không khởi tạo ViewModel:

```kotlin
// src/androidTest/.../NoteScreenTest.kt
package com.example.notes.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteScreenTest {
    @get:Rule val composeRule = createComposeRule()

    @Test
    fun unavailableHasSafeTextAndWayHome() {
        var homeRequests = 0
        composeRule.setContent {
            MaterialTheme {
                NoteScreen(
                    state = NoteUiState.Unavailable,
                    onRetry = {},
                    onGoHome = { homeRequests++ },
                    onSignInRequested = {}
                )
            }
        }
        composeRule.onNodeWithText("Không thể mở ghi chú này")
            .assertIsDisplayed()
        composeRule.onNodeWithText("Về danh sách").performClick()
        composeRule.runOnIdle { assertEquals(1, homeRequests) }
    }
}
```

Thử thêm `SignInRequired`, `Offline`, `Failure` và `Ready` với dữ liệu test. Unit test mapping state, UI test semantics và **navigation instrumentation test** kiểm tra các mục tiêu khác nhau; không thể dùng một test `NoteScreen` để chứng minh manifest hoặc App Link verified.

## 12. Kiểm tra intent ngoài ứng dụng bằng ADB

Trên thiết bị/emulator thử nghiệm, sau khi cài app đã có intent filter, chạy lệnh **tham khảo** trong Windows PowerShell (không thực thi trong bài viết):

```powershell
adb devices -l

# Thay applicationId, miền và ID bằng dữ liệu của app thử nghiệm.
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/n/note-42" -p com.example.notes
```

`-p com.example.notes` giới hạn intent đến package thử nghiệm; vì vậy lệnh này **không chứng minh** domain đã được Android xác minh là App Link. Kiểm tra thêm bằng cách mở HTTPS link như người dùng thật, xem cài đặt **Open supported links**, kết quả domain association và Digital Asset Links trên thiết bị với miền thực.

Các URI dưới đây chỉ biểu diễn **dữ liệu giả để tạo test fixture**, không khẳng định bản ghi tồn tại trên server:

```text
https://notes.example.com/n/note-42       # ghi chú hợp lệ, tài khoản được đọc
https://notes.example.com/n/missing-999   # ID không có bản ghi
https://notes.example.com/n/private-007   # tài khoản thử không có quyền
https://notes.example.com/n/              # thiếu ID, có thể không match route
https://notes.example.com/n/%2Funsafe     # ID mã hóa bất thường
```

Kiểm thử ở những trạng thái sau:

1. **Cold start:** ứng dụng chưa chạy, nhận một link mới; Activity/route và trạng thái Loading/Unavailable phải hợp lý.
2. **Warm start:** ứng dụng đang mở màn Home hoặc một ghi chú khác; mở link tiếp theo, không bị giữ ID/nội dung cũ.
3. **Chưa đăng nhập:** mở link, đăng nhập và yêu cầu truy vấn lại theo tài khoản mới.
4. **Không có quyền:** nội dung nhạy cảm không xuất hiện dù link có ID hợp lệ.
5. **Mất mạng:** UI là Offline, không hiển thị “Ghi chú đã xóa”.
6. **Back:** cả hệ thống Back và “Về danh sách” đều dẫn tới nơi an toàn, không tạo vòng điều hướng.

Nếu dùng `force-stop` để tạo môi trường cold start, ghi rõ đó là điều kiện kiểm thử đặc biệt, **không tương đương hoàn toàn** với hệ thống tự thu hồi tiến trình nền. Đừng suy ra hành vi back stack từ một lần chạy duy nhất trên một phiên bản Android.

## 13. Ma trận kiểm tra end-to-end và quyền truy cập

| Ca | Đầu vào/trạng thái | Kết quả bắt buộc |
| --- | --- | --- |
| A — Được đọc | Tài khoản A được phép đọc `note-42`. | Loading → Ready, hiển thị đúng title/body. |
| B — Không tồn tại | `missing-999` không có trên backend. | Unavailable, có lối về Home, không crash. |
| C — Thiếu quyền | `private-007` tồn tại nhưng A không được đọc. | UI giống B theo chính sách riêng tư, server không gửi nội dung. |
| D — Chưa đăng nhập | Token thiếu hoặc không hợp lệ. | SignInRequired; sau login có lookup lại, không tự Ready. |
| E — Sai tài khoản | Dữ liệu thuộc B, đang đăng nhập A. | Không lấy nội dung từ Room cache của B. |
| F — ID sai | ID quá dài, ký tự lạ/thiếu path. | UI xử lý an toàn, không truy vấn khi validation đã từ chối. |
| G — Offline | Không kết nối được API. | Offline, có Thử lại, không tự quy thành 404. |
| H — Thu hồi quyền | Vừa xem ghi chú rồi server thu hồi quyền. | Sau tín hiệu refresh/đổi phiên, bỏ Ready cũ và chuyển Unavailable. |
| I — Kết quả cũ đến muộn | Request của phiên A trả sau kết quả của phiên B. | Không hiển thị nội dung A lên phiên B. |
| J — Hai link liên tiếp | Mở A rồi B khi app đang chạy. | Đúng `noteId` của destination mới, không lộ A ở màn B. |
| K — Từ trình duyệt | Cold/warm start qua App Link. | Destination đúng, Back/Về danh sách hợp lý. |
| L — Accessibility | Màn lỗi với TalkBack/font lớn. | Nhãn lỗi, Đăng nhập/Thử lại/Về danh sách có thể sử dụng. |

Kiểm thử **backend** cần ít nhất hai tài khoản khác quyền: gửi cùng một request GET, so sánh HTTP status và **response body** để chứng minh tài khoản thiếu quyền không nhận title/body hoặc metadata bị bảo vệ. Một UI che nút Sửa không ngăn người dùng gửi request API trực tiếp; quyền phải được kiểm tra ở **mọi endpoint/hành động được bảo vệ**.

## 14. Những lỗi triển khai thường gặp

| Sai lầm | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Có ID là mở ngay bản ghi Room. | Lộ dữ liệu tài khoản khác hoặc quyền đã bị thu hồi. | Kiểm tra phiên/quyền và chính sách cache trước khi hiển thị. |
| 403 hiển thị tên chủ sở hữu/tiêu đề. | Xác nhận sự tồn tại và rò metadata. | Thông điệp trung tính khi chính sách yêu cầu. |
| 404 làm app crash hoặc im lặng về Home. | Người dùng không hiểu lý do. | State Unavailable và CTA rõ ràng. |
| IOException được hiểu thành NotFound. | Sai chẩn đoán lúc offline. | State Offline và retry. |
| Đăng nhập xong tự cho phép mở link cũ. | Chưa xác minh quyền tài khoản mới. | Lookup lại và xử lý kết quả server. |
| Reuse ViewModel của ghi chú A cho B. | Hiện tiêu đề/body sai ID. | Scope theo NavBackStackEntry, không giữ stale Ready. |
| Không bỏ kết quả request cũ khi đổi account. | Nội dung phiên trước xuất hiện sau phiên mới. | Cancel job, generation/session key, phân vùng cache. |
| Chỉ bật autoVerify nhưng thiếu assetlinks. | Không mở App Link như dự kiến. | Cấu hình website/chữ ký thật và kiểm tra OS. |
| Chỉ unit test ViewModel. | Bỏ sót intent filter/route/back stack sai. | Instrumentation/ADB test deep link. |
| Log URL đầy đủ chứa token hoặc title note khi lỗi. | Rò bí mật trong logs/analytics. | Giới hạn, chuẩn hóa và bảo vệ thông tin chẩn đoán. |
| Worker nền tiếp tục dùng phiên cũ. | Đồng bộ trái quyền/nhầm user. | Ràng buộc công việc với tài khoản và revalidate trước thao tác. |

## 15. Bài thực hành và tự đối chiếu

**Bối cảnh:** ứng dụng ghi chú có link chia sẻ `https://notes.example.com/n/{noteId}`. Môi trường thử nghiệm có tài khoản A, các trường hợp **độc lập**:

| Ca | ID | Kết quả giả định |
| --- | --- | --- |
| 1 | `note-42` | Có ghi chú “Kế hoạch offline” và A được phép đọc. |
| 2 | `missing-999` | Không có bản ghi: HTTP 404. |
| 3 | `private-007` | Có bản ghi, A thiếu quyền: HTTP 403 (hoặc 404 theo chính sách ẩn sự tồn tại). |
| 4 | `note-42` khi chưa đăng nhập | HTTP 401/NeedSignIn. |
| 5 | `note-42` khi offline | Chưa có kết quả quyền truy cập đáng tin cậy. |

**Yêu cầu:**

1. Vẽ sơ đồ từ `ACTION_VIEW` đến `NavHost`, ViewModel và repository. Chỉ ra vì sao link đúng route **chưa** cho phép đọc.
2. Thiết kế `NoteLookupResult` và `NoteUiState` để hiển thị an toàn 403/404/401/offline/thành công; giải thích vì sao 403 và 404 có thể cùng thông điệp.
3. Tạo fake trả `NotFound` hoặc `Forbidden`; viết test xác nhận state cuối Unavailable và không có title/body.
4. Kiểm tra ID sai định dạng không gọi repository, và offline retry với fake chứa `CompletableDeferred`; nhấn retry lặp không tăng số lookup.
5. Gửi link bằng ADB trên emulator ở cold start/warm start; kiểm tra đúng ID và Back/Về danh sách.
6. Thử đổi sang tài khoản B trong khi request A chưa kết thúc. Nêu cách tránh response của A và cache Room cũ xuất hiện ở màn B.
7. Đề xuất một test backend thực sự xác nhận **tài khoản thiếu quyền không nhận được body/metadata**; giải thích tại sao fake không kiểm tra được điều này.

### Gợi ý tự đối chiếu

| Vấn đề | Kết quả kỳ vọng |
| --- | --- |
| Ghi chú được phép | Loading → Ready, đúng title/body sau backend xác nhận. |
| Ghi chú không có | NotFound → Unavailable, không crash. |
| Ghi chú không được phép | Forbidden → Unavailable, không tiết lộ nội dung hoặc sự tồn tại khi cần. |
| Cần đăng nhập | NeedSignIn → SignInRequired, login xong **revalidate**. |
| Offline | Chưa kết luận ghi chú bị xóa; có Thử lại. |
| ID hỏng | Từ chối trước lookup nếu client đã phát hiện; server vẫn validate khi có request. |
| Đổi tài khoản | Xóa state Ready cũ, bỏ response cũ, cache tách phiên và kiểm tra lại quyền. |
| Kiểm tra đủ tầng | Unit test state mapping; Compose UI test; ADB/instrumentation navigation; backend authorization test. |

**Điều cần nhớ:** deep link chỉ cho biết **người dùng muốn tới đâu**, không phải **người dùng có quyền đọc nội dung hay không**. Khi link trỏ tới ghi chú đã biến mất hoặc bị từ chối, màn hình phải phản hồi an toàn, hữu ích và không rò dữ liệu. Kết hợp Navigation Compose, ViewModel/StateFlow, repository/backend có kiểm tra quyền, cùng ma trận kiểm thử cold/warm start, tài khoản, mất mạng và Room cache sẽ giúp ứng dụng mở link đúng đích mà vẫn bảo vệ ghi chú riêng tư.
