# Dùng ViewModel và SavedStateHandle giữ mã ghi chú khi Compose dựng lại màn hình

## 1. Bối cảnh dự án: đang xem ghi chú nào sau khi màn hình được dựng lại?

Trong dự án **Sổ tay trên Android và iOS**, người dùng mở danh sách ghi chú và chạm vào ghi chú có mã `NOTE-101`. Ứng dụng Android dùng Jetpack Compose để hiển thị trang chi tiết. Người dùng xoay điện thoại, chuyển sang chế độ chia đôi màn hình hoặc tạm rời ứng dụng; đôi khi Android có thể hủy Activity hoặc tiến trình khi cần tài nguyên. Khi quay lại, người dùng mong muốn **vẫn nhìn thấy đúng NOTE-101**, chứ không phải bị đưa về ghi chú đầu tiên hoặc trang danh sách.

Ba hiện tượng rất dễ bị đánh đồng:

- **Recomposition**: Compose chạy lại một phần các hàm `@Composable` khi state thay đổi. Không đồng nghĩa Activity, navigation entry hay ViewModel bị hủy.
- **Configuration change**: ví dụ xoay máy hoặc thay đổi cấu hình được hệ thống xử lý bằng cách tái tạo Activity. Một `ViewModel` được scope đúng thường vẫn tồn tại qua thay đổi cấu hình.
- **System-initiated process death**: khi ứng dụng ở nền, hệ thống có thể kết thúc process; `ViewModel` trong RAM **không sống qua sự kiện này**. Android có thể tái tạo task/navigation state và cung cấp dữ liệu saved instance state theo điều kiện lifecycle.

Giải pháp không phải lưu **toàn bộ đối tượng Note** vào `Bundle`, cũng không phải tạo một biến `currentNoteId` toàn cục. Mô hình cần đạt là **navigation giữ định danh đích**, **SavedStateHandle phục hồi định danh nhỏ**, **ViewModel dùng mã đó để quan sát repository**, còn **dữ liệu ghi chú thực được lưu tại Room/SQLite hoặc backend**.

Bài thuộc chương **Sổ tay trên Android và iOS** trong module **MOBILE_APPLICATION_DEVELOPMENT**, nơi người học thiết kế, kiểm thử và phát hành ứng dụng di động với SDK Android/iOS, vòng đời ứng dụng, quyền, lưu trữ offline, networking và tác vụ nền. Trọng tâm ở đây là **Android Compose + ViewModel + SavedStateHandle**; phần đối chiếu iOS nhằm làm rõ tư duy kiến trúc, **không áp dụng nhầm API Android cho SwiftUI**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **recomposition, navigation destination recreation, configuration change và process death**.
2. Chọn vị trí lưu `noteId` giữa route, `SavedStateHandle`, `rememberSaveable`, `ViewModel` và local database.
3. Dùng **Navigation Compose route có kiểu** đưa duy nhất định danh ghi chú vào màn hình chi tiết.
4. Tạo `NoteDetailViewModel` nhận `SavedStateHandle`, lấy `noteId` từ route và xây `StateFlow` từ repository.
5. Dùng `collectAsStateWithLifecycle()` trong Compose để render **Loading / Content / NotFound / Error / AccessDenied** mà không khởi tạo request mỗi lần recomposition.
6. Khôi phục đúng mã ghi chú khi hệ thống tạo lại màn hình; biết những trường hợp **saved state không được bảo đảm phục hồi**.
7. Viết test cho mã hợp lệ/không hợp lệ, thiếu ghi chú, hai entry khác nhau, process recreation và đổi tài khoản.
8. Nhận diện khi nào phải lưu **nội dung chỉnh sửa/bản nháp** vào Room thay vì chỉ giữ mã bằng `SavedStateHandle`.

### 1.2. Giả định xuyên suốt

Ứng dụng có hai ghi chú:

| Mã ổn định | Tiêu đề minh họa | Chủ sở hữu |
|---|---|---|
| `NOTE-101` | Kế hoạch kiểm tra bản phát hành | Tài khoản thử `U-17` |
| `NOTE-202` | Ý tưởng cải tiến giao diện | Tài khoản thử `U-17` |

`NOTE-101`, `NOTE-202`, `U-17` là các **mã giả định**. Định dạng mã thực do repository/backend quy định: có thể UUID, ULID hoặc một ID ổn định khác. Bài không yêu cầu tạo backend thật, không có `PRACTICE_CONTEXT` hoặc ghi chú chuyên biệt bổ sung, và không dùng email/token như định danh điều hướng.

## 2. Hiểu chính xác bốn loại “dựng lại màn hình”

| Sự kiện | `@Composable` có thể chạy lại? | `ViewModel` có sống? | `SavedStateHandle` hữu ích thế nào? |
|---|---|---|---|
| **Recomposition** do StateFlow đổi. | Có. | **Có**, nếu destination/owner không đổi. | Không cần phục hồi; `noteId` đang được ViewModel giữ. |
| **Điều hướng đi rồi quay lại cùng back-stack entry**. | Có thể. | Thường **có** khi entry vẫn được giữ trong back stack. | Vẫn chứa navigation argument/giá trị đã lưu. |
| **Pop xóa destination khỏi back stack**, rồi mở lại. | Có, entry mới. | ViewModel cũ **bị clear** khi owner bị hủy. | Route/entry mới phải có `noteId`; không tự hồi sinh entry đã pop. |
| **Configuration change** tái tạo Activity. | Có. | ViewModel thường **được giữ** nếu scope đúng. | Cơ chế saved state là lớp dự phòng; ID vẫn có từ route. |
| **System-initiated process death**, rồi Android khôi phục task. | Có, process mới. | **Không**; tạo ViewModel mới. | Có thể khôi phục `noteId` qua state của navigation entry/`SavedStateHandle`. |
| **Người dùng force-stop/xóa task**, hoặc khởi chạy mới sau điều kiện không bảo lưu task. | Có thể mở app từ đầu. | Không. | **Không được bảo đảm** saved state của màn cũ còn tồn tại. |

Điểm then chốt: **không có lỗi “Compose quên ghi chú vì recomposition” nếu mã ghi chú nằm ở ViewModel/route đúng owner**. Lỗi phổ biến là code vô tình gán lại selection khi màn hình dựng lại, tạo ViewModel sai scope, hoặc giữ mã duy nhất trong state không có cơ chế phục hồi.

### 2.1. ViewModel gắn với owner, không gắn với một lần chạy Composable

`ViewModelStoreOwner` có thể là Activity, Fragment, Navigation back-stack entry hoặc graph. Trong một ứng dụng có Navigation Compose, **ViewModel của màn chi tiết thường nên được scope tới đúng destination/back-stack entry**. Mỗi lần mở một ghi chú khác bằng entry mới, ViewModel có dữ liệu route riêng.

Nếu scope ViewModel ở Activity trong khi nhiều màn chi tiết sử dụng chung instance, `noteId` có thể trôi từ NOTE-101 sang NOTE-202 hoặc cùng một state bị tái dùng không mong muốn. Nếu tạo `ViewModel()` trực tiếp trong hàm Compose, bạn bỏ qua factory, lifecycle và SavedStateHandle injection. Hãy lấy ViewModel từ API hỗ trợ đúng owner, như `hiltViewModel()` ở destination Hilt hoặc `viewModel()` với factory phù hợp.

### 2.2. “Sống qua process death” là nói về dữ liệu, không phải instance

Khi Android tiêu hủy process, object `NoteDetailViewModel` không thể tiếp tục sống. Sau khi hệ thống phục hồi, **một ViewModel mới được tạo**, nhận saved state từ `SavedStateRegistry`/navigation owner. Nó lấy lại **ID nhẹ** và **tái dựng UI state** bằng repository. Nói “ViewModel không chết khi app bị kill” là sai; đúng là **thông tin tối thiểu trong SavedStateHandle có thể được phục hồi** trong đường khôi phục do hệ thống hỗ trợ.

## 3. Chọn nơi đặt từng loại trạng thái

| Dữ liệu/trạng thái | Nơi đặt phù hợp | Vì sao |
|---|---|---|
| `noteId="NOTE-101"` của trang chi tiết. | **Navigation argument → `SavedStateHandle` trong ViewModel**. | ID nhỏ, ổn định, dùng để tải lại ghi chú. |
| `Note(title, content, updatedAt)`. | Repository/Room/backend; ViewModel giữ UI projection. | Là dữ liệu nội dung, có thể lớn/thay đổi. |
| `isLoading`, `NoteUiState`. | ViewModel `StateFlow`, tính lại khi source đổi. | Là kết quả từ data layer, không cần lưu nguyên object vào Bundle. |
| Trạng thái mở/đóng một menu. | `remember` hoặc `rememberSaveable` nếu cần giữ qua recreation. | Thuộc UI element logic; ít liên quan nghiệp vụ. |
| Vị trí scroll của LazyColumn/chi tiết. | `rememberLazyListState`/`rememberSaveable` theo UI. | Trạng thái UI nhỏ do Compose quản lý. |
| Một filter ảnh hưởng truy vấn domain. | `SavedStateHandle.getStateFlow(...)` trong ViewModel nếu filter là input logic. | Khôi phục được input để tính lại dữ liệu. |
| Nội dung chỉnh sửa dài/chưa gửi. | Room/database hoặc draft persistence. | Không được phó mặc cho giới hạn Bundle/process save. |
| Tệp ảnh, audio, attachment. | App file storage với đường dẫn/metadata an toàn trong DB. | Không lưu raw bytes vào `SavedStateHandle`. |
| Access token, mật khẩu, refresh token. | Credential storage được bảo vệ và auth layer. | Không để secrets trong route/Bundle/UI state. |

**Quy tắc thực dụng:** `SavedStateHandle` chỉ giữ **thông tin nhỏ đủ để dựng lại trạng thái**, ví dụ `noteId`; phần nặng để repository tải lại. Cả `SavedStateHandle` lẫn `rememberSaveable` thường dựa vào cơ chế saved state/Bundle với kích thước hạn chế, không phải một database bền vững.

### 3.1. Vì sao chỉ nên truyền mã ghi chú khi điều hướng?

Giả sử người dùng ở danh sách nhận một `NoteEntity` dài, có ảnh, nội dung và cập nhật chưa đồng bộ. Nếu truyền cả entity qua route:

- Route khó serialize/encode, dễ quá giới hạn saved state.
- Bản copy có thể lỗi thời khi repository nhận thay đổi.
- Deep link khó mô tả vì người mở link chưa có object.
- App có nguy cơ lộ dữ liệu riêng tư trong route/log.
- Hai màn có thể nhìn hai **bản sao khác nhau** thay vì một nguồn dữ liệu thống nhất.

Thay vào đó, điều hướng bằng `NOTE-101`; trang chi tiết tự hỏi repository: **“Trong tài khoản hiện hành, ghi chú NOTE-101 đang ở trạng thái nào?”**

## 4. Dòng dữ liệu đúng trong ứng dụng sổ tay

~~~mermaid
flowchart LR
    A[Danh sách ghi chú] -->|navigate NoteDetail NOTE-101| NAV[NavHost / NavBackStackEntry]
    NAV -->|route arguments| HANDLE[SavedStateHandle]
    HANDLE --> VM[NoteDetailViewModel]
    VM -->|observe noteId| REPO[NotesRepository]
    REPO --> LOCAL[(Room / Local DB)]
    REPO --> REMOTE[Remote data source khi cần]
    LOCAL -->|Flow dữ liệu| REPO
    REPO -->|Flow domain state| VM
    VM -->|StateFlow NoteUiState| SCREEN[NoteDetailRoute Compose]
    SCREEN -->|render content và callbacks| UI[NoteDetailScreen]
~~~

Một chuỗi hành động có thể xảy ra:

1. `NotesListScreen` có danh sách `NoteSummary` do repository cung cấp.
2. User chọn NOTE-101: gọi `navController.navigate(NoteDetail(noteId = "NOTE-101"))`.
3. Navigation tạo destination/back-stack entry có argument **noteId**.
4. `NoteDetailViewModel` của entry nhận `SavedStateHandle`; đọc route để lấy noteId.
5. ViewModel dùng `NotesRepository.observeNote(...)`; repository trả dữ liệu thuộc account và state đúng.
6. Compose thu `uiState` theo lifecycle để hiển thị nội dung, lỗi hoặc dữ liệu chưa có.
7. Khi Activity tái tạo hoặc process được khôi phục, navigation args/saved state giúp ViewModel mới biết **vẫn phải tải NOTE-101**.

### 4.1. Cấu trúc thư mục logic

~~~text
presentation/
  NotesListRoute.kt
  NoteDetailRoute.kt
  NoteDetailScreen.kt
  NoteDetailViewModel.kt
  NoteUiState.kt

navigation/
  NoteRoutes.kt
  NotebookNavHost.kt

domain/
  Note.kt
  NotesRepository.kt

data/
  RoomNotesDao.kt
  OfflineFirstNotesRepository.kt
  RemoteNotesDataSource.kt

app/
  NotebookApplication.kt
  MainActivity.kt
  DependencyGraph.kt
~~~

Đây là **bản đồ trách nhiệm**, không phải cấu trúc file bắt buộc. Nếu app nhỏ, một số class có thể nằm cùng file; nhưng nên giữ hướng phụ thuộc **UI → ViewModel → repository interface → local/remote implementations** và không để View truy cập Room/Retrofit trực tiếp.

## 5. Route có kiểu: mã ghi chú là tham số điều hướng

Từ **Navigation Compose 2.8.0** trở đi, API type-safe route dùng Kotlin Serialization cho phép định nghĩa destination bằng class/data class. Ví dụ:

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
data object NotesList

@Serializable
data class NoteDetail(
    val noteId: String
)
~~~

`NoteDetail` là mô hình **route nhỏ**: chỉ chứa mã, không phải entity database. Navigation chịu trách nhiệm serialize/deserialize argument theo cơ chế route có kiểu. Trong màn chi tiết, `SavedStateHandle.toRoute<NoteDetail>()` có thể dựng lại đối tượng route tương ứng. Khi project dùng version Navigation khác hoặc cấu hình Gradle thiếu Kotlin serialization plugin, cần bổ sung dependency/plugin đúng với version, **không kết hợp nửa API type-safe với route string và mong tự hoạt động**.

### 5.1. Ví dụ navigation từ danh sách

~~~kotlin
@Composable
fun NotebookNavHost(
    navController: NavHostController,
    modifier: Modifier = Modifier
) {
    NavHost(
        navController = navController,
        startDestination = NotesList,
        modifier = modifier
    ) {
        composable<NotesList> {
            NotesListRoute(
                onNoteSelected = { note ->
                    navController.navigate(
                        NoteDetail(noteId = note.id)
                    )
                }
            )
        }

        composable<NoteDetail> {
            NoteDetailRoute(
                onBack = { navController.popBackStack() }
            )
        }
    }
}
~~~

`NotesListRoute`, `NoteDetailRoute` và `NoteSummary` là các thành phần dự án tự định nghĩa. Trong đoạn code này, `onNoteSelected` truyền **ID**, không truyền `NoteEntity`. Các import `androidx.navigation.compose.NavHost`, `composable`, `androidx.navigation.NavHostController`, `androidx.navigation.compose.NavHost`, `@Composable`/`Modifier` cần thêm trong project; các phiên bản thư viện phải tương thích. Với một số phiên bản API, cần overload `NavHost`/`composable` đúng cho type-safe destination.

### 5.2. Sơ đồ vòng đời của mã qua navigation

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant LIST as NotesListRoute
    participant NAV as NavController / Entry
    participant H as SavedStateHandle
    participant VM as NoteDetailViewModel
    participant REPO as NotesRepository
    U->>LIST: Chọn NOTE-101
    LIST->>NAV: navigate(NoteDetail(noteId=NOTE-101))
    NAV->>H: Cung cấp argument NOTE-101
    H->>VM: toRoute<NoteDetail>().noteId
    VM->>REPO: observeNote(NOTE-101)
    REPO-->>VM: Flow<Note?>
    VM-->>U: UI state / nội dung NOTE-101
    Note over VM,H: Khi Activity đổi cấu hình: giữ ViewModel đúng owner
    Note over VM,H: Khi process death được khôi phục: ViewModel mới nhận saved state
    H->>VM: Khôi phục NOTE-101
    VM->>REPO: Quan sát/tải lại NOTE-101
~~~

**Từng destination entry có ID riêng.** Nếu người dùng mở NOTE-101, trở về danh sách rồi mở NOTE-202, entry mới được tạo và có `noteId=NOTE-202`. Đừng nhét mã vừa chọn vào một biến static toàn cục vì biến đó có thể vừa không sống qua process death, vừa lẫn state của các destination.

## 6. Domain và repository: lấy ghi chú theo ID, không theo vị trí danh sách

Một mã ổn định là hợp đồng giữa navigation và data layer. ViewModel không cần biết phiếu NOTE-101 đang đứng thứ mấy trong `LazyColumn`; thứ tự có thể thay đổi do sắp xếp, bộ lọc hoặc đồng bộ.

### 6.1. Mẫu domain

~~~kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)

sealed interface NoteLookup {
    data class Found(val note: Note) : NoteLookup
    data object Missing : NoteLookup
    data object Forbidden : NoteLookup
}

interface NotesRepository {
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteLookup>
}

interface SessionReader {
    val activeAccountId: StateFlow<String?>
}
~~~

`Flow`, `StateFlow` được import từ `kotlinx.coroutines.flow`. Các interface là contract dự án, **không phải class Android SDK có sẵn**. `NoteLookup.Missing` khác `Forbidden`: thiếu dữ liệu local khi offline cũng không luôn đồng nghĩa ghi chú không tồn tại trên server. Nếu cần phân biệt `NotCached`, `Deleted` và `OfflineUnknown`, repository nên mở rộng result type theo contract.

### 6.2. Vì sao cần tài khoản trong repository?

Trên một thiết bị có thể có nhiều tài khoản. `NOTE-101` thuộc U-17; nếu người dùng đăng xuất U-17 và đăng nhập U-28, cùng mã `NOTE-101` **không được phép** trở thành cách truy cập dữ liệu U-17. Gọi `observeNote(accountId, noteId)` cho phép repository **phân vùng dữ liệu** và phối hợp backend authorization. ID trong route là input, **không phải bằng chứng user có quyền**.

Nếu ứng dụng chỉ có một tài khoản local và không hỗ trợ đa tài khoản, implementation có thể đơn giản hơn; nhưng server vẫn phải enforce permission. Không nên dựa duy nhất vào việc ẩn nút trong Compose để cấp quyền đọc ghi chú.

### 6.3. Room là nơi giữ nội dung bền vững

Ví dụ DAO tối giản:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND id = :noteId " +
            "LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>
}
~~~

Đây là bảng đơn giản, không trình bày phần migrations, indexing, delete/tombstone, sync status và key protection. `@Entity(primaryKeys=[...])` dùng **khóa ghép** để không lẫn record hai account. `Flow<NoteEntity?>` phát kết quả truy vấn khi DB thay đổi; repository map entity sang domain và kết hợp trạng thái remote/permission/offline trước khi trả cho ViewModel.

**Không đưa NoteEntity hoặc ảnh vào SavedStateHandle.** Khi process được khôi phục, ViewModel chỉ đọc `noteId` và repository lại đọc Room. Việc giữ được nội dung sau khi user đóng app là trách nhiệm của database/file store hoặc backend, không phải `ViewModel`.

### 6.4. Vì sao dùng Flow?

Ghi chú có thể được cập nhật bằng màn chỉnh sửa, sync worker hoặc một thay đổi local khác. Nếu ViewModel `observeNote` từ repository, Compose nhận UI state mới khi dữ liệu thay đổi. Nếu chỉ chụp một `List<Note>` trong ViewModel và không quan sát thay đổi, màn chi tiết có thể hiển thị bản cũ khi user trở về từ màn chỉnh sửa.

Flow không tự giải quyết mọi vấn đề: nếu backend sync thay đổi owner hoặc revision, repository vẫn phải áp dụng transaction, conflict policy và mapping đúng. `Flow` chỉ là **cơ chế quan sát**, không thay business logic.

## 7. NoteDetailViewModel đọc route từ SavedStateHandle

Đây là trọng tâm của bài. Khi dùng **type-safe Navigation Compose**, có thể tái tạo route từ `SavedStateHandle` bằng `toRoute<NoteDetail>()`.

### 7.1. Model trạng thái UI có ngữ nghĩa

~~~kotlin
sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data class Content(
        val note: Note
    ) : NoteDetailUiState
    data object NotFound : NoteDetailUiState
    data object AccessDenied : NoteDetailUiState
    data object RequiresLogin : NoteDetailUiState
    data object InvalidId : NoteDetailUiState
    data object Failure : NoteDetailUiState
}
~~~

Nếu ghi chú chưa được cache và ứng dụng đang offline, một sản phẩm offline-first nên có trạng thái riêng như `NotAvailableOffline` thay vì hiển thị `NotFound` chắc chắn. Ở đây `NoteLookup.Missing` giả định repository đã phân loại “không có theo hợp đồng” thành Missing; **không nên tự map mọi lỗi mạng về Missing**.

### 7.2. ViewModel với Hilt và route có kiểu

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.navigation.toRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

@OptIn(ExperimentalCoroutinesApi::class)
@HiltViewModel
class NoteDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository,
    private val sessionReader: SessionReader
) : ViewModel() {

    // Navigation đã lưu argument cho đúng back-stack entry.
    private val noteId: String =
        savedStateHandle.toRoute<NoteDetail>().noteId

    val uiState: StateFlow<NoteDetailUiState> =
        sessionReader.activeAccountId
            .flatMapLatest { accountId ->
                when {
                    noteId.isBlank() || noteId.length > 100 ->
                        flowOf(NoteDetailUiState.InvalidId)

                    accountId == null ->
                        flowOf(NoteDetailUiState.RequiresLogin)

                    else ->
                        repository.observeNote(accountId, noteId)
                            .map<NoteLookup, NoteDetailUiState> { result ->
                                when (result) {
                                    is NoteLookup.Found ->
                                        NoteDetailUiState.Content(result.note)
                                    NoteLookup.Missing ->
                                        NoteDetailUiState.NotFound
                                    NoteLookup.Forbidden ->
                                        NoteDetailUiState.AccessDenied
                                }
                            }
                            .onStart {
                                emit(NoteDetailUiState.Loading)
                            }
                            .catch { error ->
                                if (error is CancellationException) throw error
                                emit(NoteDetailUiState.Failure)
                            }
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NoteDetailUiState.Loading
            )
}
~~~

**Những gì code thể hiện:**

1. `savedStateHandle.toRoute<NoteDetail>()` đọc **mã ghi chú** từ navigation argument ở đúng destination. Không cần `remember { noteId }` trong Compose để giữ lại.
2. `sessionReader.activeAccountId` buộc việc truy vấn theo tài khoản đang hoạt động, không giữ dữ liệu U-17 khi chuyển sang U-28.
3. `flatMapLatest` chuyển stream repository khi account thay đổi, bỏ collection của owner cũ. **Callback/DB writes đến muộn vẫn cần kiểm tra account/session generation ở data layer**.
4. `onStart` phát `Loading` trước lần đọc mới. `map` chuyển domain result thành UI state, không mang entity hoặc HTTP Response lên View.
5. `stateIn(viewModelScope, ...)` chia sẻ stream thành `StateFlow`, gắn lifecycle ViewModel. `WhileSubscribed(5_000)` là lựa chọn minh họa; có thể thay theo nhu cầu UI và tránh query lặp.
6. `catch` tạo trạng thái lỗi khi repository phát lỗi; không dùng `catch { emit(NotFound) }` để che lỗi mạng hay permission.

**Giới hạn quan trọng:** ví dụ assume phiên đã được phân loại và repository thực thi authorization. `NoteDetailViewModel` không quyết định quyền chỉ từ `noteId`. Một validation `length > 100` chỉ là guard phòng input bất thường; **format ID và policy thực** phải dùng một validator nhất quán ở navigation/data boundary.

### 7.3. Không chọn ghi chú từ danh sách hiện tại

Sai:

~~~kotlin
class BadNoteDetailViewModel(
    private val repo: NotesRepository
) : ViewModel() {
    var selectedIndex = 0

    // SAI: thứ tự list có thể thay đổi, selectedIndex
    // mất khi process bị kill và không chỉ ra identity.
}
~~~

Đúng: màn danh sách truyền `note.id`, màn chi tiết lưu `noteId` trong route. Kể cả danh sách sắp xếp lại hoặc có ghi chú mới, `NOTE-101` vẫn chỉ đúng bản ghi đó, nếu còn tồn tại và user được phép đọc.

### 7.4. Tại sao không cần viết lại noteId vào handle?

Nếu `noteId` đã là **route argument** và ViewModel lấy từ `toRoute()`, navigation đã cung cấp nó trong `SavedStateHandle`. Viết thêm:

~~~kotlin
// Không cần trong flow type-safe có argument noteId:
savedStateHandle["noteId"] = noteId
~~~

thường là **lưu trùng một giá trị**. Thậm chí nếu code bất cẩn ghi đè `noteId` bằng note khác, back-stack destination và ViewModel có thể lệch ý nghĩa. Chọn **route là nguồn định danh của màn chi tiết**. `SavedStateHandle` cũng có thể dùng cho các input người dùng được ViewModel quản lý, nhưng không cần sao chép route arg nhiều chỗ.

## 8. Compose Route thu StateFlow theo lifecycle

Một destination-level composable nhận ViewModel đúng scope, rồi truyền **data và callbacks** cho composable hiển thị:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(
    onBack: () -> Unit,
    viewModel: NoteDetailViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    NoteDetailScreen(
        state = state,
        onBack = onBack
    )
}
~~~

`hiltViewModel()` được gọi **bên trong destination** khi Navigation cung cấp `NavBackStackEntry` làm owner qua CompositionLocal. Với app không dùng Hilt, có thể dùng `viewModel()` và factory tạo ViewModel cùng `SavedStateHandle` bằng CreationExtras. Đừng lấy một ViewModel của Activity rồi dùng chung cho mọi instance NoteDetail nếu thiết kế cần state riêng theo entry.

### 8.1. Composable chỉ render state

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteDetailScreen(
    state: NoteDetailUiState,
    onBack: () -> Unit
) {
    Column(modifier = Modifier.padding(16.dp)) {
        Button(onClick = onBack) {
            Text("Quay lại danh sách")
        }

        when (state) {
            NoteDetailUiState.Loading ->
                CircularProgressIndicator()

            is NoteDetailUiState.Content -> {
                Text(state.note.title)
                Text(state.note.body)
            }

            NoteDetailUiState.NotFound ->
                Text("Không tìm thấy ghi chú.")

            NoteDetailUiState.AccessDenied ->
                Text("Bạn không có quyền xem ghi chú này.")

            NoteDetailUiState.RequiresLogin ->
                Text("Cần đăng nhập để xem ghi chú.")

            NoteDetailUiState.InvalidId ->
                Text("Đường dẫn ghi chú không hợp lệ.")

            NoteDetailUiState.Failure ->
                Text("Không thể tải ghi chú. Hãy thử lại.")
        }
    }
}
~~~

Ví dụ chỉ tập trung vào render và lifecycle; production cần semantic heading, layout responsive, hỗ trợ bàn phím và **TalkBack** trên Android, nút Retry hoạt động, trạng thái offline và localization. Trạng thái `Failure` phải có callback **retry thật** ở state holder (không chỉ text). Không để một spinner `Loading` vô hạn nếu repository offline và không phát trạng thái.

### 8.2. Không gọi repository trong thân Composable

Sai về ý tưởng:

~~~kotlin
@Composable
fun BadNoteDetailScreen(repo: NotesRepository, id: String) {
    // SAI: mỗi recomposition có thể gọi lại đường truy vấn
    // có side effect, tạo subscription / network không owner.
    // val note = repo.fetchNote(id)
}
~~~

`LaunchedEffect(noteId)` có thể dùng cho side effect **gắn UI** khi thật cần, nhưng không làm UI thành data layer. Đối với màn chi tiết, ViewModel nhận ID và chủ động quan sát repository là thiết kế rõ ràng hơn. `collectAsStateWithLifecycle()` thu thập StateFlow theo lifecycle, không tạo ViewModel mới mỗi lần recomposition.

## 9. Legacy string-route: dùng getStateFlow khi phù hợp

Nếu dự án chưa dùng typed navigation, có thể định nghĩa `composable("note/{noteId}")` với `navArgument("noteId") { type = NavType.StringType }`. Màn chi tiết có thể nhận `SavedStateHandle` chứa key `"noteId"`.

~~~kotlin
// Chỉ minh họa API cho legacy route:
val noteIdFromArguments: String? =
    savedStateHandle.get<String>("noteId")

// Nếu cần theo dõi một giá trị có thể đổi trong ViewModel:
val noteIdFlow: StateFlow<String> =
    savedStateHandle.getStateFlow("noteId", "")
~~~

**Không trộn hai cách tiếp cận vô thức.** Với route có kiểu `NoteDetail`, dùng `toRoute<NoteDetail>()`. Với legacy route, cần định nghĩa argument key chính xác, encode path segments và guard input lỗi. `getStateFlow(key, initialValue)` **đọc** state từ handle; muốn cập nhật qua API này thì dùng `savedStateHandle[key] = newValue`. Trong các phiên bản Lifecycle hỗ trợ `getMutableStateFlow`, có thể cập nhật `.value` trực tiếp, nhưng cần kiểm tra version và không dùng đồng thời với LiveData cho cùng key.

### 9.1. Khi nào giữ noteId dưới dạng Flow?

Với một destination `NoteDetail("NOTE-101")`, **ID thường bất biến trong vòng đời entry**. Dùng `String` đọc một lần từ `toRoute()` là đơn giản và đúng. `getStateFlow("noteId", ...)` hữu ích hơn nếu màn hình thực sự cho phép **đổi một tham số nghiệp vụ** do ViewModel quản lý, chẳng hạn `selectedNotebookId` trên một màn hình tổng hợp.

Nếu người dùng chọn từ NOTE-101 sang NOTE-202 như **hai trang chi tiết khác nhau**, hãy navigate đến `NoteDetail("NOTE-202")`, không tự sửa `SavedStateHandle["noteId"]` bên trong ViewModel của NOTE-101 rồi vẫn giữ back-stack route cũ.

### 9.2. Khi nào dùng getMutableStateFlow?

API `SavedStateHandle.getMutableStateFlow` được bổ sung trong Lifecycle **2.9.0**. Ví dụ với filter của màn danh sách:

~~~kotlin
private val filter =
    savedStateHandle.getMutableStateFlow(
        key = "filter",
        initialValue = "all"
    )

fun onFilterChanged(next: String) {
    filter.value = next
}
~~~

Đây là **một bài toán khác với noteId trong route**, nhưng giúp thấy SavedStateHandle có thể giữ **input UI nhỏ được ViewModel dùng để truy vấn**. Với các dự án dùng version cũ, dùng `getStateFlow` kết hợp `set` theo tài liệu tương thích.

## 10. Dòng thời gian khi Compose recomposition: mã ghi chú không bị đọc lại từ một biến tạm

Giả sử trang chi tiết đang hiển thị NOTE-101 và user bật/tắt một menu:

~~~mermaid
sequenceDiagram
    participant USER as Người dùng
    participant CMP as NoteDetailScreen
    participant ROUTE as NoteDetailRoute
    participant VM as NoteDetailViewModel
    participant DB as NotesRepository/Room
    USER->>CMP: Chạm nút mở menu
    CMP->>CMP: Local menu state đổi
    CMP->>CMP: Recomposition cần thiết
    Note over VM: Cùng ViewModel, noteId=NOTE-101
    Note over DB: Không tự fetch lại chỉ vì menu mở
    DB-->>VM: NOTE-101 có thay đổi thực sự
    VM-->>ROUTE: StateFlow emits Content mới
    ROUTE-->>CMP: Render note mới
~~~

Nếu code có `remember { mutableStateOf(noteId) }` ở UI thì `remember` giữ giá trị qua recomposition **khi composable ở cùng vị trí identity**. Tuy vậy `remember` **không phải giải pháp duy nhất/chuẩn cho định danh destination**, vì:

- Khi Composable rời composition, `remember` state có thể bị loại bỏ.
- Sau Activity/process recreation, `remember` thường bắt đầu lại giá trị khởi tạo.
- Nếu route đổi mà key/logic init cũ bị dùng nhầm, UI có thể tiếp tục trỏ tới note trước.
- Dữ liệu nghiệp vụ cần nằm ở ViewModel/repository với owner rõ.

Không cần “chống recomposition” để giữ mã ghi chú; Compose vốn thiết kế để hàm UI được gọi lại. **Đưa identity vào route và business lookup vào ViewModel** giúp recomposition trở thành hoạt động bình thường.

### 10.1. Phân biệt recomposition và recreation bằng log an toàn

Trong môi trường debug, có thể ghi những event không nhạy cảm:

~~~text
destination_created route=note_detail
viewmodel_initialized route=note_detail
note_repository_observed
configuration_recreated
destination_removed
~~~

Không nên log toàn bộ nội dung ghi chú, token hoặc deep link chứa thông tin nhạy cảm. Nếu `noteId` là dữ liệu có thể nhạy cảm hoặc liên kết được với cá nhân, dùng một **correlation ID tạm** hoặc thống kê không nhận dạng thay vì ghi mã raw.

Quan sát nhiều lần `NoteDetailScreen` render **không chứng minh** nhiều ViewModel đã được tạo. Một ViewModel chỉ khởi tạo theo owner/factory; hãy kiểm tra những chỗ tạo owner, navigation entry và repository subscriptions.

## 11. Khi xoay máy: ViewModel thường được giữ, nhưng UI vẫn phải render lại

Giả sử U-17 đang ở NOTE-101:

~~~text
t0  NavBackStackEntry NoteDetail(NOTE-101) đang active.
t1  ViewModel đã đọc noteId=NOTE-101 và quan sát repository.
t2  Người dùng xoay máy; Activity được recreate do config change.
t3  Compose tree dựng lại trong Activity mới.
t4  ViewModel scoped đúng entry vẫn tồn tại trong trường hợp tiêu chuẩn.
t5  NoteDetailRoute collect StateFlow và render NOTE-101.
~~~

Điều này xảy ra khi Activity **không tự xử lý toàn bộ config change theo chính sách đặc biệt** và Navigation/ViewModel owner được cấu hình bình thường. Nếu ứng dụng tự thay NavHost bằng một instance với back stack mới mỗi lần Activity tạo lại, đích có thể bị mất do **cách khởi tạo navigation**, không phải do SavedStateHandle “không hoạt động”.

### 11.1. Activity tối thiểu

~~~kotlin
@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            NotebookTheme {
                val navController = rememberNavController()
                NotebookNavHost(
                    navController = navController
                )
            }
        }
    }
}
~~~

`NotebookTheme` là theme của dự án. Import cần có `ComponentActivity`, `Bundle`, `@AndroidEntryPoint`, `setContent` và `rememberNavController`. Mẫu cho thấy **không cần tự đọc noteId từ Intent rồi gán lại trong `onCreate` khi dùng Navigation Compose thông thường**. `rememberNavController()` dùng cơ chế saving/restoration của navigation; hệ thống sẽ cung cấp state khi điều kiện khôi phục được đáp ứng.

Không khởi tạo NavController bằng một object tự tạo không saveable trong thân composable sau mỗi recomposition hoặc gọi `navigate(NotesList)` vô điều kiện mỗi lần Activity `onCreate`; hai kiểu đó có thể làm mất destination đang mở khi hệ thống dựng lại.

### 11.2. Không mặc định xoay máy là process death

Khi chạy thử xoay máy, bạn thường chỉ kiểm tra **configuration change**. Một test rotation PASS không đủ kết luận `SavedStateHandle` phục hồi sau process death, vì ViewModel có thể **chưa từng bị hủy**. Cần có **test phục hồi sau khi tiến trình thực bị hệ thống kết thúc** trong điều kiện tương thích để kiểm tra đường tạo ViewModel mới.

## 12. Khi process bị hệ thống kết thúc: chỉ phục hồi thứ nhỏ và cần thiết

Android có thể kết thúc process nền. Khi người dùng quay lại, hệ thống có thể phục hồi task/back stack và saved instance state:

~~~mermaid
sequenceDiagram
    participant SYS as Android system
    participant NAV as Nav back stack
    participant H as SavedStateHandle
    participant VM as New NoteDetailViewModel
    participant REPO as Room / NotesRepository
    participant UI as Compose UI
    SYS->>SYS: Process cũ đã bị hủy ở background
    SYS->>NAV: Khôi phục navigation state nếu còn task/snapshot
    NAV->>H: Khôi phục route argument noteId=NOTE-101
    H->>VM: Tạo ViewModel mới với saved state
    VM->>REPO: observeNote(U-17, NOTE-101)
    REPO-->>VM: Note hiện có hoặc trạng thái phù hợp
    VM-->>UI: StateFlow Loading → Content/NotFound/...
    Note over UI: Render lại đúng ID, không cần khôi phục cả Note object
~~~

**Không bảo đảm phục hồi trong mọi kiểu thoát app.** Saved state thường gắn với **task/back stack và lifecycle của host**. User chủ động xóa task, force-stop app, một số đường reboot hoặc task bị loại bỏ có thể khiến state không được phục hồi. Trong các trường hợp đó, app có thể mở destination mặc định hoặc dùng **lưu trữ bền vững có chủ đích** để hỗ trợ “tiếp tục ghi chú lần trước”.

### 12.1. Cơ chế lưu: chỉ ghi vào handle chưa có nghĩa đã ghi xuống đĩa

Tài liệu Android lưu ý `SavedStateHandle`/`SavedStateRegistry` chỉ chụp dữ liệu đã ghi vào saved state vào những **mốc lifecycle saving** phù hợp; cụ thể, các thay đổi khi Activity đã stopped có thể không được capture cho đến khi nó được started rồi stopped lại. Vì thế:

- Không dùng `SavedStateHandle` như một **database luôn được ghi ngay lập tức**.
- Không lưu bản nháp dài duy nhất vào handle rồi tin sẽ không mất khi hệ thống kill process.
- Không dựa vào thao tác ghi mới sau `onStop` để bảo đảm sẽ khôi phục.
- `noteId` là tham số route thường đã được xác định **trước** khi Activity vào nền, nên phù hợp với saved state.
- Nếu cần mở lại ghi chú sau **mọi lần khởi động mới**, hãy xem xét lưu `lastOpenedNoteId` có chủ đích trong persistent store theo account và product policy.

### 12.2. Saved state không sống qua user complete dismissal

So sánh hai mục tiêu:

| Mong đợi sản phẩm | Cơ chế phù hợp |
|---|---|
 “Khi Android khôi phục task sau khi process bị hệ thống kết thúc, quay lại NOTE-101.” | Navigation state + SavedStateHandle + repository. |
 “User force-stop hoặc xóa task, sau đó mở app mới vẫn nhớ ghi chú cuối cùng.” | Cần **persist lựa chọn có chủ đích** (DataStore/DB) nếu chính sách yêu cầu; không dựa vào SavedStateHandle. |
 “Nội dung NOTE-101 không mất sau restart/reinstall.” | Room/backend/backup policy cho content; SavedStateHandle không lưu content. |
 “Draft chưa đồng bộ tồn tại sau thiết bị hết pin.” | Durable DB/file transaction và sync/outbox policy, không phụ thuộc saved instance state. |

Nếu app có dữ liệu riêng tư, việc mở ngay “last note” sau cold start còn phải kiểm tra phiên và quyền trước khi render. **LastOpenedNoteId là một gợi ý điều hướng, không phải authorization.**

### 12.3. Không dùng “Don’t keep activities” như phép thử duy nhất

Developer option **Don’t keep activities** giúp ép Activity bị hủy khi rời foreground, hữu ích để phát hiện nhiều lỗi saving/restoration. Nhưng nó không thay thế một thử nghiệm **process thực sự chết**. Trong thực tế, Activity recreation và system-initiated process death có đường xử lý khác nhau; nên kiểm tra cả hai, kết hợp test bằng unit/instrumentation và thao tác thiết bị.

## 13. noteId khác bản nháp chỉnh sửa: tách hai bài toán khôi phục

Giả sử user mở NOTE-101, chỉnh sửa nội dung và chưa nhấn Lưu:

~~~text
noteId = NOTE-101                 → SavedStateHandle / route
noteBodyEdited = "Nội dung mới"  → Chỉ trong UI nếu chưa persist
noteBodySaved = "Nội dung mới"   → Room/local repository sau commit
pendingUpload = OP-501          → Durable outbox
~~~

Khi app bị hủy, `SavedStateHandle` giúp ViewModel biết **ghi chú nào** cần hiển thị; nó **không tự ghi text editor** xuống database. Nếu sản phẩm hứa “không mất chữ đang gõ”, phải có chính sách lưu nháp:

1. Theo thao tác người dùng, chọn chiến lược **Save** rõ hoặc autosave có debounce.
2. ViewModel gửi thay đổi qua use case/repository.
3. Repository ghi **transaction vào local DB**, gắn account và note ID.
4. Chỉ khi commit thành công, UI mới được hiển thị “Đã lưu trên thiết bị”.
5. Nếu sản phẩm offline-first và có sync, tạo outbox operation riêng; không coi local save là server ACK.

### 13.1. Mã định danh và nội dung có vòng đời khác nhau

| Tình huống | `noteId` có thể được giữ? | Nội dung gõ chưa persist có được bảo đảm? |
|---|---|---|
| Recomposition trong cùng màn. | Có. | Thường có trong UI state còn sống. |
| Configuration change với ViewModel đúng owner. | Có. | Có thể có nếu content đang ở ViewModel; vẫn cần chính sách persist. |
| System process death được khôi phục. | Có thể qua SavedStateHandle. | **Không được bảo đảm** chỉ nhờ ViewModel. |
| App force-stop/xóa task. | Không bảo đảm từ saved state. | Chỉ nội dung đã ghi bền vững mới có thể khôi phục theo policy. |
| Reinstall/chuyển thiết bị. | Phụ thuộc deep link/last viewed policy. | Phụ thuộc server sync/backup, không liên quan trực tiếp SavedStateHandle. |

### 13.2. Tránh lưu editor document trong Bundle

Một text field nhỏ có thể dùng `rememberSaveable` hoặc `SavedStateHandle.saveable` cho **UI element state**, nhưng một nội dung nhiều trang, nhiều hình ảnh hoặc dữ liệu nhạy cảm không nên nằm trong Bundle. Ngoài vấn đề giới hạn kích thước và `TransactionTooLargeException`, saved state không phải giải pháp bảo đảm dữ liệu tồn tại lâu dài. Khi cần autosave, repository/DB nên sở hữu việc lưu.

### 13.3. Khi nhập liệu chưa được lưu thành công

Nếu local database đầy hoặc gặp lỗi, **không xóa text đang hiển thị** rồi thông báo “Đã lưu”. State holder có thể giữ text tạm thời và hiển thị `LocalSaveFailed`, cho user thử lại hoặc giải phóng dung lượng. Trước khi user rời màn, cảnh báo rằng thay đổi chưa được lưu bền vững. Nếu cần đảm bảo khôi phục sau crash ở thời điểm bất kỳ, chỉ có thể đưa ra mức bảo đảm đúng với commit policy và hệ điều hành, không hứa tuyệt đối từ một state memory.

## 14. Màn hình nhiều trạng thái: loading, missing, bị từ chối và offline

Đọc note theo ID có nhiều kết quả:

| Kết quả repository | Ý nghĩa | UX hợp lý |
|---|---|---|
| Đang tải cache/DB ban đầu. | Chưa xác định dữ liệu. | Loading/skeleton, không nháy NotFound. |
| NOTE-101 đã có trong cache đúng owner. | Có nội dung local. | Hiển thị nội dung và nhãn cache/freshness nếu cần. |
| Cache chưa có NOTE-101 nhưng mạng offline. | **Không đủ bằng chứng** ghi chú không tồn tại. | “Ghi chú chưa có sẵn ngoại tuyến”. |
| Server trả 404 có contract xác nhận. | Không tìm thấy hoặc tài nguyên đã bị xóa. | NotFound, đường trở về danh sách. |
| Server trả 403 / owner không khớp. | Không đủ quyền. | AccessDenied, không render cache của tài khoản khác. |
| Phiên chưa xác thực. | Cần đăng nhập theo policy. | RequiresLogin, giữ typed pending destination nếu phù hợp. |
| Mạng/DB lỗi tạm thời. | Chưa tải được. | Failure + Retry và có thể dùng cache. |
| Note vừa bị xóa sau khi màn mở. | Repository phát trạng thái mới. | UI chuyển Deleted/NotFound theo policy, không render bản cũ vô hạn. |

`noteId` sống qua quá trình dựng lại **không đảm bảo bản ghi vẫn tồn tại**. Repository phải là nơi diễn giải dữ liệu hiện tại và quyền. Không dựa vào một `if (noteId.isNotBlank())` rồi gọi `Content(note!!)` khi note có thể null.

### 14.1. Không dùng NotFound để che mọi lỗi

Sai:

~~~kotlin
try {
    repository.fetchNote(noteId)
} catch (e: Exception) {
    // SAI: mạng lỗi, không có quyền, bị hủy và DB corrupt
    // đều bị gộp thành "ghi chú không tồn tại".
    showNotFound()
}
~~~

Trong code async, đặc biệt không được nuốt `CancellationException` của coroutine. Repository nên trả typed error/result, ViewModel map sang trạng thái trình bày. Không tiết lộ “NOTE-101 tồn tại” cho account không có quyền nếu backend cố tình dùng 404 để tránh enumeration.

## 15. Deep link: mở ghi chú từ ngoài ứng dụng

Giả sử ứng dụng hỗ trợ liên kết:

~~~text
https://notes.example.org/notes/NOTE-101
~~~

Đây là domain minh họa. Khi nhấn link, app:

1. Kiểm tra **scheme/host/path** theo cấu hình Android App Links hoặc link parser được phép.
2. Parse `noteId` thành **ID định danh**, kiểm tra format/độ dài; không dùng toàn bộ URL tùy ý làm route.
3. Điều hướng đến `NoteDetail(noteId)` khi phiên và navigation owner sẵn sàng.
4. ViewModel lấy `noteId` từ SavedStateHandle, repository đọc theo **account hiện hành**.
5. Backend vẫn xác minh quyền đọc khi fetch; cache local phải partition đúng account.

### 15.1. Không đưa token/secret vào route

Một `noteId` có thể đủ để định danh dữ liệu, nhưng **không phải vé truy cập**. Tuyệt đối không dùng `accessToken`, refresh token, OTP hoặc password như navigation argument/deep-link path/query. Navigation state có thể được lưu trong Bundle và dễ xuất hiện ở debug/tooling nếu thiết kế cẩu thả.

### 15.2. Chờ đăng nhập không làm mất mã

Nếu người dùng mở NOTE-101 khi chưa đăng nhập:

~~~mermaid
flowchart TD
    LINK[Nhận link NOTE-101] --> PARSE[Validate link và noteId]
    PARSE --> SESSION{Phiên hiện hành}
    SESSION -->|Chưa biết| WAIT[Chờ bootstrap session]
    SESSION -->|Chưa xác thực| LOGIN[Đăng nhập]
    SESSION -->|Đã xác thực| NAV[Điều hướng NoteDetail NOTE-101]
    WAIT --> SESSION
    LOGIN -->|Đăng nhập được| NAV
    NAV --> VM[SavedStateHandle -> ViewModel]
    VM --> REPO[Repository theo account]
    REPO -->|403/404| DENIED[Không đủ quyền/không tìm thấy]
    REPO -->|Được phép| CONTENT[Hiển thị NOTE-101]
~~~

Pending destination có thể là `NoteDetail(noteId)` được parse/validate và quản lý bởi navigation/auth coordinator theo chính sách. Không coi link chứa mã note là bằng chứng user có quyền; sau login bằng tài khoản khác, backend có thể trả 403/404. Nếu login bị hủy, không tự hiện dữ liệu riêng tư từ cache cũ.

### 15.3. URL encoding và route migration

Khi ID có ký tự đặc biệt, route kiểu giúp giảm việc tự nối path; với legacy route, phải encode path segment đúng, không trực tiếp nối input thành `"note/$rawId"`. Nếu sản phẩm thay schema route từ `note/{id}` sang `notes/{noteId}`, cần xem xét deep link cũ, navigation state được khôi phục và backward compatibility. **Đừng biến thay đổi key `"noteId"` thành một migration database**, nhưng cần kiểm tra các đường vào màn hình vẫn tạo đúng argument.

## 16. Scope và factory: vì sao SavedStateHandle đôi khi lại rỗng?

Một lỗi phổ biến là xây đúng `NoteDetailViewModel(savedStateHandle)` nhưng khởi tạo nó bằng factory sai owner. Những điểm cần kiểm tra:

| Tình huống | Kết quả | Cách sửa |
|---|---|---|
| `hiltViewModel()` được gọi tại `composable<NoteDetail>`. | Mặc định dùng owner của NavBackStackEntry tương ứng. | Phù hợp với màn chi tiết cần noteId riêng. |
| Lấy ViewModel ở `MainActivity` rồi truyền xuống mọi trang. | Instance có thể chung cho nhiều NoteDetail destinations, không có args theo entry. | Lấy ở destination; chỉ share khi thực sự muốn scope rộng. |
| `NoteDetailViewModel(...)` tạo thủ công bằng constructor từ Composable. | Thiếu `ViewModelProvider`/`CreationExtras` và lifecycle management. | Dùng `hiltViewModel()` hoặc `viewModel(factory=...)` đúng scope. |
| Custom factory không truyền saved state CreationExtras. | `SavedStateHandle` thiếu route argument hoặc không gắn saved-state registry. | Dùng `viewModelFactory`/`createSavedStateHandle()` theo version, và owner/extras phù hợp. |
| `noteId` trong route tên khác với key legacy đọc. | `get<String>("noteId")` trả null/default. | Kiểm tra `navArgument`/route serialization và key chính xác. |
| Quay về danh sách với `popBackStack()` xóa entry, rồi mong giữ ViewModel cũ. | ViewModel bị clear theo lifecycle entry. | Khi mở lại, navigate với ID mới; nếu cần draft, persist data. |
| NavHost được dựng lại từ start destination mỗi lần Activity tạo. | Back stack cũ bị mất do code navigation. | Dùng `rememberNavController()`/state restoration đúng và không reset stack vô điều kiện. |

### 16.1. Hilt không tự làm navigation đúng

`@HiltViewModel` và `@AndroidEntryPoint` giúp DI tạo ViewModel, nhưng developer vẫn cần đặt lời gọi `hiltViewModel()` **đúng chỗ trong composition**. Nếu cố tình truyền một owner khác vào `hiltViewModel(owner)` để share ViewModel toàn graph, hãy hiểu rõ rằng **SavedStateHandle đi theo owner đó**, không còn tự tương ứng một note detail destination. Đừng áp dụng việc share đó chỉ để “đỡ tạo ViewModel”.

### 16.2. Nếu không dùng Hilt

Một `ViewModelProvider.Factory` tùy chỉnh có thể nhận `CreationExtras` do owner cung cấp và gọi `createSavedStateHandle()` trong `viewModelFactory` DSL (theo phiên bản Lifecycle tương thích):

~~~kotlin
// Pseudocode về trách nhiệm factory, không phải code import đầy đủ:
val factory = viewModelFactory {
    initializer {
        NoteDetailViewModel(
            savedStateHandle = createSavedStateHandle(),
            repository = notesRepository,
            sessionReader = sessionReader
        )
    }
}

// Ở destination, ViewModel nhận đúng factory + owner:
val vm: NoteDetailViewModel = viewModel(factory = factory)
~~~

Đoạn trên là **skeleton**: `viewModelFactory` thuộc Lifecycle ViewModel factory DSL; `createSavedStateHandle()` cần đúng context/CreationExtras. Trong mã production cần import, factory wiring và injection repository/session. **Không** khởi tạo một `SavedStateHandle()` trống rồi đưa vào ViewModel production để “khắc phục” injection lỗi; khi đó bạn đang đánh mất route arguments và saved state.

### 16.3. Cần hiểu khi nào dùng ViewModel chung cho graph

Ví dụ một wizard chỉnh sửa nhiều bước có thể dùng **graph-scoped ViewModel** để chia sẻ draft workflow. Nhưng **định danh ghi chú đang mở** vẫn cần truyền/bind rõ tại điểm bắt đầu flow; không lấy ngẫu nhiên từ fragment/global singleton. Nếu wizard có nhiều ghi chú đang chỉnh song song, thậm chí graph-scoped ViewModel duy nhất có thể không phù hợp.

## 17. Hai ghi chú, hai destination entries: đừng lẫn state

Khi người dùng từ danh sách lần lượt chọn NOTE-101 và NOTE-202:

~~~text
Entry A: NoteDetail(noteId=NOTE-101)
  SavedStateHandle A: noteId = NOTE-101
  NoteDetailViewModel A: observe NOTE-101

Entry B: NoteDetail(noteId=NOTE-202)
  SavedStateHandle B: noteId = NOTE-202
  NoteDetailViewModel B: observe NOTE-202
~~~

Nếu dùng Navigation mặc định và mỗi lần mở tạo một entry mới, hai owner có thể cùng tồn tại trong back stack. ViewModel state phải gắn đúng entry, không lưu `selectedNoteId` trong singleton dùng cho cả hai.

### 17.1. Khi người dùng quay lại

- Từ NOTE-202, `popBackStack()` có thể trả về entry NOTE-101 nếu entry đó vẫn ở trong stack.
- Khi NOTE-101 ở lại back stack, ViewModel có thể còn sống theo lifecycle entry (tùy navigation owner và policy).
- Khi back-stack entry bị pop/hủy hoàn toàn, ViewModel đó được clear; mở lại NOTE-101 tạo entry mới, **ID được truyền lại từ danh sách/deep link**.
- Nếu dữ liệu NOTE-101 thay đổi khi entry inactive, repository Flow/StateFlow sẽ phản ánh giá trị mới khi collection tiếp tục theo lifecycle.

### 17.2. Khi điều hướng tới cùng mã nhiều lần

`navigate(NoteDetail("NOTE-101"))` có thể tạo thêm entry nếu gọi liên tiếp. Quyết định có cần `launchSingleTop` hoặc một policy tránh double tap phải dựa trên UX; **không tự coi nhiều entry cùng ID là một bug của SavedStateHandle**. Trường hợp có nhiều back-stack entries cùng noteId, chúng vẫn có thể có UI state (scroll, menu) độc lập.

### 17.3. Responsive UI và máy tính bảng

Trên tablet, danh sách và chi tiết có thể hiển thị cùng một màn hình adaptive layout. Khi ấy chọn note trong pane có thể chỉ thay đổi selected ID trong một **screen-level state holder** thay vì push destination mới mỗi lần. Nếu ID được chọn ảnh hưởng business lookup, `SavedStateHandle.getStateFlow("selectedNoteId", ...)` có thể phù hợp. Nhưng đừng trộn mô hình đó với route-per-note:

| Kiểu điều hướng | Nguồn ID | Cách khôi phục |
|---|---|---|
| **Mỗi note một destination** | `NoteDetail(noteId)` route arg. | `SavedStateHandle.toRoute<NoteDetail>()`. |
| **Danh sách + pane chi tiết trong một destination** | `selectedNoteId` của pane/screen state holder. | `SavedStateHandle.getStateFlow` hoặc `rememberSaveable` tùy owner và business logic. |

Hai kiểu đều có thể đúng. Trước khi viết code, cần xác định **thế nào là identity của màn hình và owner của UI state**.

## 18. Khi noteId không còn hợp lệ hoặc không còn được phép xem

Một ID có thể được khôi phục chính xác nhưng không còn mang tới một ghi chú hiển thị được:

1. Người dùng xóa NOTE-101 trên thiết bị khác.
2. Repository đã dọn một bản cache khi thiếu dung lượng, nhưng server còn bản ghi.
3. Người dùng U-17 logout, U-28 login, route NOTE-101 vẫn nằm trong task.
4. Ghi chú bị chuyển quyền sang workspace khác.
5. Deep link chứa một ID sai format hoặc đã quá hạn theo business policy.

**SavedStateHandle không đảm bảo sự tồn tại hoặc quyền của một note.** Nó chỉ giúp ViewModel biết “đích mà UI muốn xem”. Repository/session layer phải trả kết quả mới.

### 18.1. State transition sau khi user đổi tài khoản

~~~mermaid
stateDiagram-v2
    [*] --> CheckingSession
    CheckingSession --> LoadingNote: U-17 authenticated
    LoadingNote --> ViewingNote101: Note được phép xem
    ViewingNote101 --> LoginRequired: U-17 logout
    LoginRequired --> LoadingNote: U-28 login và route còn
    LoadingNote --> NoAccess: U-28 không có quyền
    LoadingNote --> NotFound: Ghi chú bị xóa hoặc không tồn tại
    NoAccess --> [*]
~~~

Nếu session thay đổi, `flatMapLatest` ở ViewModel ngừng quan sát stream tài khoản cũ. Tuy nhiên **điểm bắt đầu của repository/worker cũng phải kiểm tra owner**, và việc clear màn hình ngay khi logout nên do auth/navigation coordinator thực hiện. Không tiếp tục render `NoteDetailUiState.Content(U-17)` dưới màn hình U-28 chỉ vì StateFlow giữ giá trị cuối.

**Lưu ý về ví dụ mục 7:** `stateIn(WhileSubscribed)` giữ giá trị gần nhất trong `StateFlow` giữa các lần subscription. Khi chuyển account/unauthenticated, cần thiết kế **gating private content** ở root và/hoặc đặt state trung tính ngay tại session transition trước khi render U-28. Điều này vượt khỏi việc chỉ giữ `noteId`, nhưng là điều kiện an toàn khi dùng dữ liệu có account ownership.

### 18.2. Khi note chưa tải offline

Nếu NOTE-101 chưa từng được cache, việc khôi phục `noteId` sau system process death **không tự làm xuất hiện nội dung** khi điện thoại offline. Repository nên trả `NotAvailableOffline` và cho user biết cần kết nối trước, không gộp thành `NotFound` hoặc lấy NOTE-202 làm mặc định.

### 18.3. Mã ghi chú cần được validate

Tối thiểu: không rỗng, giới hạn độ dài, tập ký tự/định dạng phù hợp, không chứa token/đường dẫn file, và không đưa trực tiếp vào SQL string interpolation. Room query parameter hóa `:noteId` hỗ trợ chống injection ở tầng SQL. Backend vẫn phải kiểm tra quyền và account. Nếu domain dùng UUID, có thể parse `UUID.fromString` hoặc validator phù hợp, nhưng không chấp nhận `UUID` chỉ vì nó parse được như chứng cứ quyền.

## 19. Kiểm thử ViewModel với SavedStateHandle giả lập

Một trong những lợi ích của ranh giới rõ là có thể kiểm tra **ViewModel nhận mã nào**, repository được gọi bằng ID/owner nào và UI state phát ra gì, không cần thiết bị thật cho mọi case.

### 19.1. Bảng unit tests

| Input/điều kiện | Dự kiến |
|---|---|
| `SavedStateHandle` có `noteId=NOTE-101`, session U-17. | Repository được yêu cầu đọc `(U-17, NOTE-101)`. |
| Handle có NOTE-202. | Repository đọc NOTE-202, không tái dùng NOTE-101. |
| Handle thiếu key/malformed typed route. | Không crash vô nghĩa hoặc mở ghi chú khác; navigation layer báo input lỗi/fallback. |
| `noteId=""` hoặc vượt validation. | `InvalidId`, không query DB/network. |
| Repository phát Found. | `Content(note)`. |
| Repository phát Missing. | `NotFound` hoặc trạng thái chưa cache theo contract. |
| Repository phát Forbidden. | `AccessDenied`, không render nội dung cũ. |
| Session chuyển U-17 → null. | `RequiresLogin`/root chặn private UI, không gửi request mới bằng U-17. |
| Session chuyển U-17 → U-28. | Repository truy vấn đúng U-28, không giữ quyền U-17. |
| Repository phát exception tạm thời. | `Failure`/offline-specific state, không che thành Missing. |

### 19.2. Ví dụ test đối với typed route

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.navigation.toRoute
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteRouteStateTest {
    @Test
    fun noteId_canBeReadFromSavedStateHandle() {
        val savedState = SavedStateHandle(
            mapOf("noteId" to "NOTE-101")
        )

        val route = savedState.toRoute<NoteDetail>()
        assertEquals("NOTE-101", route.noteId)
    }
}
~~~

Đoạn test minh họa **cách dựng handle trong test**; nó cần Kotlin serialization plugin và Navigation hỗ trợ `toRoute<NoteDetail>()` ở phiên bản được chọn. Ở unit test trên JVM, phải đảm bảo môi trường dependency phù hợp, vì một số API Android/Parcelable cần Robolectric/instrumentation khi chạm phần SDK thật. **Một test đọc `get<String>("noteId")` không tự chứng minh toàn bộ navigation/owner restore đúng trong Activity**.

### 19.3. Fake repository để kiểm tra ID và trạng thái

~~~kotlin
class RecordingNotesRepository : NotesRepository {
    val observed = mutableListOf<Pair<String, String>>()

    override fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteLookup> {
        observed += accountId to noteId
        return flowOf(
            NoteLookup.Found(
                Note(
                    id = noteId,
                    title = "Ghi chú thử",
                    body = "Nội dung giả lập",
                    updatedAtMillis = 0L
                )
            )
        )
    }
}
~~~

Test tạo `SessionReader` với `MutableStateFlow("U-17")`, tạo ViewModel bằng handle của NOTE-101, **đăng ký collector với `uiState`** và assert:

~~~text
Expected repository.observed contains ("U-17", "NOTE-101")
Expected uiState eventually Content(note.id == "NOTE-101")
After session U-17 -> U-28:
  expected repository.observed contains ("U-28", "NOTE-101")
  expected private UI remains gated until permission is verified
~~~

**Nhớ có collector:** trong ví dụ ViewModel, `stateIn(WhileSubscribed(5_000))` không chủ động subscribe repository nếu không có subscriber. Nếu test chỉ tạo ViewModel rồi assert ngay `repository.observed`, có thể thấy rỗng dù code đúng. Dùng `runTest`/`StandardTestDispatcher` hoặc `UnconfinedTestDispatcher`, cấu hình `Dispatchers.Main` cho `viewModelScope` và điều khiển scheduler; không dùng `Thread.sleep` để đo race.

### 19.4. Test process restoration không giống test constructor

`SavedStateHandle(mapOf(...))` unit test chỉ xác minh **đọc tham số**. Đường phục hồi đầy đủ còn có `NavController`, `SavedStateRegistry`, Activity recreation và Android system. Cần thêm integration/instrumented test để bảo đảm route arguments thật đi vào đúng ViewModel owner sau recreation.

## 20. Ma trận kiểm thử Navigation Compose, thay đổi cấu hình và process death

### 20.1. Những ca bắt buộc cho màn chi tiết

| Ca | Cách tạo điều kiện | Quan sát phải đạt |
|---|---|---|
| **T1 — Recomposition** | Mở NOTE-101, đổi một state UI như menu, theme hoặc trạng thái loading. | Vẫn hiển thị NOTE-101; không tạo back-stack entry mới chỉ do render. |
| **T2 — Xoay máy** | Mở NOTE-101, xoay portrait → landscape → portrait. | Vẫn đúng mã; ViewModel đúng scope; không reset NavHost sang List. |
| **T3 — Đổi cấu hình khác** | Đổi font size/night mode/multiwindow theo device. | Nội dung đúng; UI responsive và focus không bị lẫn note. |
| **T4 — Back stack** | Mở NOTE-101 → quay về List → mở NOTE-202. | Trang mới là NOTE-202; không giữ state NOTE-101. |
| **T5 — Nhiều entry** | Nếu thiết kế cho phép: mở NOTE-101 → NOTE-202 → Back. | Entry NOTE-101 còn thì hiện đúng NOTE-101. |
| **T6 — System process death** | Mở NOTE-101, đưa app nền, cho system hủy process rồi khôi phục task trong đường được hỗ trợ. | ViewModel mới nhận ID NOTE-101; repository tải lại content. |
| **T7 — Không có local note** | Mở route NOTE-999 khi offline và cache chưa có. | Không gán NOTE-101 làm mặc định; trạng thái thiếu cache hợp lý. |
| **T8 — Ghi chú bị xóa** | Repository báo Missing sau khi NOTE-101 đang mở. | NotFound/Deleted, không crash hoặc hiển thị note cũ mãi. |
| **T9 — Invalid route** | Link rỗng/sai định dạng/ID quá dài. | Parse/validation có fallback an toàn, không query tùy ý. |
| **T10 — Đổi account** | Mở NOTE-101 dưới U-17, logout và login U-28. | Không xem cache U-17; repository truy vấn theo owner U-28. |
| **T11 — Draft chưa lưu** | Gõ nội dung dài rồi process kết thúc trước local commit. | App không tuyên bố nội dung đã được bảo toàn; UX đúng local-save policy. |
| **T12 — Local draft đã commit** | Lưu ghi chú vào Room, force-recreate app hợp lệ. | Nội dung đã commit vẫn còn theo DB policy, độc lập với saved state. |
| **T13 — Deep link** | Nhấn link NOTE-202 từ ngoài app trong điều kiện cho phép. | NoteDetail nhận đúng mã; permission được kiểm tra. |
| **T14 — Force-stop/xóa task** | User chủ động xóa task/force-stop rồi mở lại. | App không hứa phục hồi NoteDetail chỉ từ saved state; cold-start UX theo policy. |
| **T15 — Truy cập bằng TalkBack** | Bật TalkBack, tăng cỡ chữ, bấm Back. | Nội dung note và trạng thái lỗi có label rõ, không mất ID. |

### 20.2. Phân biệt công cụ kiểm thử

**Unit test ViewModel** kiểm tra argument, state mapping và owner ở lớp logic. **Compose UI test** kiểm tra render và một phần state recreation trong Compose. **ActivityScenario.recreate()** kiểm tra đường Activity/config recreation. **Thiết bị thật/emulator có đường process death do hệ thống** kiểm tra cơ chế saved state/navigation đầy đủ.

Không nên lấy kết quả **StateRestorationTester** cho `rememberSaveable` rồi tuyên bố đã test xong `SavedStateHandle` + Navigation + process death. `StateRestorationTester` kiểm tra khả năng lưu/khôi phục state của Compose UI trong phạm vi tester, **không phải** một mô phỏng tuyệt đối việc Android hủy process thật.

### 20.3. Một thủ tục test process recreation có thể lặp lại

1. Cài build thử và đăng nhập bằng account test U-17.
2. Mở NOTE-101; xác nhận local DB có note này hoặc backend trả được dữ liệu.
3. Đưa app sang nền để host có cơ hội lưu state theo lifecycle, **không xóa task**.
4. Làm process được hệ thống hủy trong điều kiện test phù hợp (có thể dùng công cụ developer/ADB hoặc thiết lập test fixture). Không dùng **force-stop** rồi mong saved state vẫn còn.
5. Mở lại từ task được khôi phục; xác minh destination là NOTE-101 và ViewModel mới truy vấn đúng ID.
6. Lặp với NOTE-202; nếu lần hai vẫn mở NOTE-101, có thể đang lưu ID trong singleton hoặc ViewModel sai owner.
7. Lặp khi NOTE-101 không có trong cache, khi user đổi account và khi route/deep link malformed.

Việc test process death trên thiết bị có thể khác nhau theo Android version/OEM; **không dùng một thao tác ADB nhất định làm chứng cứ phổ quát**. Hãy ghi rõ cách gây sự kiện, phiên bản OS và các tiền điều kiện. Trong test report chỉ cần event/state không nhạy cảm, không log nội dung note.

### 20.4. Những phép đo giúp tìm lỗi

- Số lần khởi tạo `NoteDetailViewModel` theo **destination identity**, không theo số recomposition.
- `noteId` được repository yêu cầu đọc (có thể dùng mã thử trong test, tránh raw ID của user production).
- Account/tenant của yêu cầu; bảo đảm không chéo giữa U-17 và U-28.
- Thời gian từ recreation đến khi Content/NotFound/Error được hiển thị.
- Số subscription vào Room Flow khi màn chi tiết active/inactive.
- Tỷ lệ crash vì missing navigation argument, invalid route hoặc `TransactionTooLargeException`.

Không lưu raw note body trong telemetry. Nếu production note ID nhạy cảm, thay bằng một mã test hoặc signal không liên kết trực tiếp.

## 21. Đối chiếu Android và iOS trong cùng dự án sổ tay

Tiêu đề bài tập trung Android Compose vì **SavedStateHandle thuộc Jetpack**, không có một đối tượng cùng tên trong SwiftUI/UIKit. Tuy vậy, nguyên tắc **dùng ID nhẹ để dựng lại nội dung từ repository** hữu ích trên cả hai nền tảng.

| Chủ đề | Android / Jetpack Compose | iOS / SwiftUI/UIKit |
|---|---|---|
| Định danh trang chi tiết. | Typed route `NoteDetail(noteId)` hoặc navigation argument. | `NavigationStack` với typed route/value; UIKit có navigation coordinator/view controller state. |
| State holder. | `ViewModel` theo Navigation entry. | `@Observable`/`ObservableObject` model theo owner hoặc controller/view model của ứng dụng. |
| Dữ liệu phục hồi tối thiểu. | `SavedStateHandle` cho noteId/inputs nghiệp vụ nhỏ. | Route/path state và `@SceneStorage` cho một số UI state nhỏ, tùy lifecycle/scene. |
| Dữ liệu ghi chú bền vững. | Room/SQLite/backend. | SwiftData/Core Data/SQLite/backend. |
| UI observe. | `StateFlow` + `collectAsStateWithLifecycle()`. | Observation/`@State`/`@StateObject`/`@Observable` theo deployment target. |
| Khi process bị kết thúc. | Tạo ViewModel mới từ saved state khi task được phục hồi; có giới hạn. | Tạo state holder mới, khôi phục path/state theo app/scene restoration policy; **không có bảo đảm chung trong mọi đường thoát**. |
| Nhiều cửa sổ. | Multiwindow/back-stack owners. | Multiple scenes/window state; selected note per scene. |
| Quyền khi đổi account. | Repository/session gate theo user. | Cùng nguyên tắc repository/session gate. |

### 21.1. Ví dụ route nhẹ trong SwiftUI

~~~swift
import SwiftUI

struct NoteRoute: Hashable, Codable {
    let noteId: String
}

struct NotebookRootView: View {
    @State private var path: [NoteRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            NotesListView(
                onSelect: { noteId in
                    path.append(NoteRoute(noteId: noteId))
                }
            )
            .navigationDestination(for: NoteRoute.self) { route in
                NoteDetailView(noteId: route.noteId)
            }
        }
    }
}
~~~

`NotesListView`/`NoteDetailView` là các views của dự án. Đoạn này cho thấy tư duy **truyền noteId**, không phải là một implementation session/scene restoration hoàn chỉnh. Muốn khôi phục `path` qua lifecycle trên iOS, phải có chiến lược state persistence phù hợp (ví dụ `@SceneStorage` cho giá trị nhỏ với mã hóa phù hợp hoặc persistence rõ ràng hơn theo product policy) và kiểm tra từng scene; `@State` một mình không bảo đảm sống qua process termination.

### 21.2. Không đồng bộ navigation state của hai cửa sổ bằng một singleton

Trên iPadOS, cửa sổ A có thể mở NOTE-101, cửa sổ B mở NOTE-202. Một `selectedNoteId` global sẽ làm chúng ảnh hưởng lẫn nhau. Tương tự trên Android multiwindow, cần đặt state theo đúng destination/owner, chỉ chia sẻ **repository/session ở phạm vi phù hợp**. Nếu user logout trên một cửa sổ, quyền truy cập private của cả hai phải được cập nhật, nhưng **scroll/selection của từng cửa sổ** không nên bị đồng nhất.

### 21.3. Vì sao không sao chép từng dòng Android sang iOS?

`SavedStateHandle`, `ViewModelStoreOwner` và `Navigation Compose` có semantics Android riêng. Trên iOS, vòng đời `NavigationStack`/scene, state property wrappers và persistence khác. Phần có thể chia sẻ trong tư duy hoặc multiplatform module là **stable note identity, repository contracts, error/authorization rules và local draft persistence**; phần UI state restoration cần dùng API đúng từng nền tảng.

## 22. Bài thực hành: giữ đúng mã ghi chú qua ba tình huống

### 22.1. Dữ kiện bắt buộc

Cho một dự án sổ tay Android dùng Navigation Compose type-safe routes và Room. Backend/test data có:

| Mã | Title | Account có quyền |
|---|---|---|
| `NOTE-101` | Ghi chú kiểm thử alpha | `U-17` |
| `NOTE-202` | Ghi chú cải tiến beta | `U-17` |

Một tài khoản khác `U-28` **không được phép** xem hai note này. Người dùng có thể mở danh sách, xem chi tiết, quay lại, xoay điện thoại, đưa app xuống nền và khôi phục. Repository trả Flow và có thể dùng dữ liệu local khi không có mạng. **Không có giả định rằng mọi note đều đã tải offline**.

Ba tình huống chính:

- **A — Recomposition:** U-17 mở NOTE-101; user mở rồi đóng menu, sau đó Room phát bản cập nhật tiêu đề NOTE-101.
- **B — System restoration:** U-17 mở NOTE-202; đưa app xuống nền; hệ thống hủy process và khôi phục task trong đường có saved state.
- **C — Account boundary:** U-17 mở NOTE-101; logout; U-28 login khi route/back stack có thể còn; một callback cũ của repository U-17 đến muộn.

### 22.2. Yêu cầu thiết kế

1. Vẽ đường đi của `noteId` từ `NotesListRoute` tới `NoteDetailViewModel` và repository.
2. Định nghĩa route type-safe `NoteDetail(noteId: String)`.
3. Chỉ ra vì sao `SavedStateHandle.toRoute<NoteDetail>()` phù hợp hơn lưu `NoteEntity` trong Bundle.
4. Định nghĩa `NoteDetailUiState` cho ít nhất Loading, Content, NotFound, AccessDenied, RequiresLogin, Failure.
5. Viết pseudo/ViewModel code lấy noteId, quan sát repository bằng `StateFlow` và render qua `collectAsStateWithLifecycle()`.
6. Mô tả state của tình huống **A** trước/sau recomposition; mã ghi chú có đổi không?
7. Mô tả tình huống **B**: phần nào bị tiêu hủy, phần nào được tái tạo và tại sao nội dung phải đọc lại từ Room?
8. Mô tả tình huống **C**: làm thế nào UI không lộ dữ liệu U-17 cho U-28 mặc dù vẫn còn noteId?
9. Viết test đơn vị cho `noteId=NOTE-101` và `noteId=NOTE-202`; đưa vào matrix ít nhất một test process recreation thật.
10. Nếu NOTE-202 không có trong cache khi thiết bị mất mạng, UI nên hiển thị gì?
11. Nếu user bắt đầu sửa NOTE-101 nhưng chưa persist, có thể hứa phục hồi text sau process death chỉ nhờ SavedStateHandle không?
12. Phân biệt hành vi khi user **xóa task có chủ đích** với việc Android khôi phục process từ task còn lại.
13. Giải thích `rememberSaveable` dùng cho loại UI state nào trên trang chi tiết.
14. Nêu lỗi nếu lấy `NoteDetailViewModel` ở Activity scope rồi mở NOTE-101 và NOTE-202 bằng hai entry.
15. Viết bộ tiêu chí nghiệm thu quan sát được, không chỉ “app không crash”.

### 22.3. Sơ đồ người học có thể nộp

~~~mermaid
flowchart TD
    Select[Chọn NOTE-101 hoặc NOTE-202] --> Route[NoteDetail route chứa noteId]
    Route --> Handle[SavedStateHandle đúng entry]
    Handle --> VM[ViewModel lấy lại noteId]
    VM --> Account{Có phiên và quyền local phù hợp?}
    Account -->|Không| Auth[RequiresLogin / AccessDenied]
    Account -->|Có| DB[Repository theo account, noteId]
    DB --> Found{Kết quả}
    Found -->|Found| Content[Content]
    Found -->|Missing| Missing[NotFound / NotAvailableOffline]
    Found -->|Error| Error[Failure và Retry]
    Content --> UI[Compose render]
    UI --> Recompose[Recomposition không đổi noteId]
    Handle -.-> Restore[Process recreation nếu task/saved state được phục hồi]
    Restore --> VM
~~~

Lưu ý **đường nét đứt restoration** chỉ mang nghĩa dữ liệu cần thiết được khôi phục khi điều kiện hệ thống cho phép, **không** có nghĩa chính ViewModel object sống qua process death.

### 22.4. Tiêu chí đánh giá

| Mục tiêu | PASS khi | FAIL khi |
|---|---|---|
| Định danh đúng. | Mở NOTE-101/NOTE-202 truy vấn đúng ID mỗi lần. | Chỉ dùng index hoặc biến global dẫn tới note khác. |
| Recomposition. | A vẫn ở NOTE-101; nhận title mới từ repository. | Bấm menu làm màn chuyển note/tạo navigation sai. |
| Restoration. | B tạo ViewModel mới và khôi phục NOTE-202 ở đường được hỗ trợ. | B quay về NOTE-101 do hardcode/default. |
| Account safety. | C khóa nội dung U-17 ngay; U-28 không xem cache cũ. | Content U-17 xuất hiện dưới U-28. |
| Empty/offline. | Nói rõ chưa cache/không truy cập được nếu dữ liệu không có. | Chọn note đầu tiên hoặc tuyên bố “không tồn tại” vô căn cứ. |
| Dữ liệu bền vững. | Draft đã commit Room vẫn còn sau restart; chưa commit được cảnh báo. | Dùng Bundle như database và hứa không mất text. |

**Đề và tiêu chí trên là bài tập tư duy/triển khai**, chưa là kết quả đo từ thiết bị thật. Nếu nhóm triển khai test, cần ghi rõ điều kiện Android version/Navigation dependencies và quy trình gây process recreation.

## 23. Hướng giải tham khảo bài thực hành

### 23.1. Đường đi của mã ghi chú

~~~text
NotesListRoute
  user selects NoteSummary(id = "NOTE-101")
    → navController.navigate(NoteDetail(noteId = "NOTE-101"))
    → NavBackStackEntry for NoteDetail(NOTE-101)
    → SavedStateHandle của entry có route args
    → NoteDetailViewModel.toRoute<NoteDetail>().noteId
    → NotesRepository.observeNote("U-17", "NOTE-101")
    → NoteUiState.Content / NotFound / AccessDenied / ...
    → NoteDetailRoute.collectAsStateWithLifecycle()
    → NoteDetailScreen render
~~~

Chỉ có **mã định danh** đi qua navigation. Nội dung note nằm trong Room/repository, không truyền theo route. Nếu user chọn NOTE-202, tạo một route có noteId=NOTE-202 thay vì đổi ID trong singleton của NOTE-101.

### 23.2. Tình huống A — Recomposition

Trước khi user bấm menu, `noteId=NOTE-101` đã được ViewModel đọc từ `SavedStateHandle`. Mở/đóng menu làm local UI state thay đổi và có thể gây recomposition; cùng destination/owner nên **ViewModel không bị tạo lại chỉ vì recomposition**. Khi Room phát một ghi chú NOTE-101 mới, `uiState` đổi sang `Content(noteWithNewTitle)`, Compose render title mới. **ID vẫn là NOTE-101**.

Điểm phân biệt: việc Room phát bản cập nhật khác với việc Compose tái dựng tree; dù cả hai có thể gây render, **một lần render không đồng nghĩa một request mới** nếu repository flow được quản lý đúng ở ViewModel.

### 23.3. Tình huống B — System process restoration

Khi process bị Android kết thúc, instance `NoteDetailViewModel` cũ biến mất. Nếu task/back stack được phục hồi, `SavedStateHandle` ở owner mới cung cấp route arg `NOTE-202`. ViewModel mới gọi repository để lấy NOTE-202 từ Room/server; màn hình phát `Loading`, sau đó `Content` hoặc trạng thái thiếu dữ liệu/lỗi phù hợp. Không lưu nguyên `Note` hoặc ảnh vào Bundle.

**Không suy ra** việc khôi phục NOTE-202 phải hoạt động khi user cố tình force-stop/xóa task; đó là một yêu cầu product riêng cần persistent “last opened note” state nếu thực sự mong muốn.

### 23.4. Tình huống C — Đổi tài khoản

Khi U-17 logout, auth/navigation coordinator phải **khóa dữ liệu riêng tư ngay**, không chỉ đổi màu menu. Session stream chuyển null hoặc account khác, ViewModel/repository ngừng quan sát nguồn U-17; U-28 login thì backend/local partition được kiểm tra lại. Nếu U-28 không có quyền NOTE-101, hiển thị `AccessDenied` hoặc `NotFound` theo backend policy. Callback muộn từ U-17 không được ghi vào UI của U-28; data layer phải kiểm tra owner/session generation.

`SavedStateHandle` vẫn có thể giữ `noteId=NOTE-101`, nhưng **đó không phải lời cấp quyền**. Không xóa/ghi lại noteId thành ghi chú của tài khoản mới chỉ để tránh lỗi; điều hướng đến danh sách hoặc hiển thị từ chối đúng policy.

### 23.5. Trả lời các yêu cầu còn lại

| Yêu cầu | Hướng giải |
|---|---|
| Model UI. | Sealed interface có Loading/Content/NotFound/AccessDenied/RequiresLogin/InvalidId/Failure, thêm OfflineUnavailable khi cần. |
| Test hai note. | Fake handle của hai route; fake repository ghi lại ID; assert NOTE-101/NOTE-202 tương ứng. |
| NOTE-202 chưa cache khi offline. | `NotAvailableOffline`, không chọn note khác, không kết luận chắc chắn 404. |
| Editor text chưa persist. | Không hứa phục hồi sau process death bằng handle; lưu nháp Room/file theo policy. |
| Force-stop/task dismissal. | Saved state không được đảm bảo; nếu cần last-note sau cold start, dùng persistent preference/DB riêng. |
| `rememberSaveable`. | Dùng cho UI element state nhỏ như tab/scroll/menu khi muốn khôi phục trong cơ chế saved state. |
| Activity-scoped ViewModel. | Có thể dùng nhầm một noteId giữa nhiều entry; lấy ViewModel ở destination/owner đúng. |
| Nghiệm thu. | Bao gồm state, owner, ID, dữ liệu bền, route restore và UX lỗi, không chỉ “không crash”. |

### 23.6. Gợi ý mở rộng dành cho người học khá

**Bài toán A:** giả sử hai entry cùng mở NOTE-101 trong back stack hoặc hai pane. Chúng có thể cùng dùng nguồn dữ liệu Note từ repository nhưng **scroll/menu/form state** vẫn có owner riêng. Thiết kế repository có thể chia sẻ Room Flow, còn ViewModels không nên tự đặt state UI của pane này lên pane kia.

**Bài toán B:** giả sử navigation route dùng UUID nhưng backend đổi định dạng ID trong tương lai. Giải pháp là giữ **stable domain ID contract** và migration/redirect rõ; không “sửa” việc mất nội dung bằng cách nhét toàn bộ NoteEntity vào route.

**Bài toán C:** app hỗ trợ deep link NOTE-101 nhưng user chưa login. Có thể giữ typed pending destination qua auth flow, nhưng phải kiểm tra login result, owner và backend permission trước khi render. Deep link không trở thành credential.

## 24. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Cho rằng mỗi recomposition đều tạo ViewModel mới. | Cố né recomposition, dùng singleton sai. | Hiểu ViewModel scope theo owner, không theo render. |
| Giữ `noteId` bằng một biến local trong Composable. | Mất/khác ID khi composition bị loại bỏ hoặc init lại. | Route argument + SavedStateHandle trong destination ViewModel. |
| Dùng `remember` làm nơi duy nhất giữ mã ghi chú. | Không phục hồi qua Activity/process recreation. | Dùng route/SavedStateHandle cho destination identity. |
| Dùng `rememberSaveable` thay mọi repository/data store. | Bundle quá lớn, không bảo đảm dữ liệu bền khi task mất. | Chỉ lưu UI element state nhỏ; Note/draft ở DB. |
| Truyền `NoteEntity` lớn vào `navigate(...)`. | Dữ liệu cũ, serialization tốn kém, Bundle overflow. | Chỉ truyền `noteId`/ID. |
| Dùng vị trí list `index=0` thay ID. | Sắp xếp/filter làm mở nhầm ghi chú. | Stable domain ID. |
| Khi restore mặc định hiển thị ghi chú đầu tiên nếu noteId thiếu. | Mở sai nội dung; có thể rò dữ liệu. | Invalid route/fallback an toàn, không suy diễn ID. |
| Tạo ViewModel bằng constructor trong Compose. | Không có lifecycle/factory/SavedStateHandle đúng. | `hiltViewModel()`/`viewModel()` ở screen-level. |
| Lấy ViewModel chung Activity cho mọi NoteDetail entry. | NOTE-202 vẫn dùng ID NOTE-101 hoặc state bị trộn. | Scope tới NavBackStackEntry; share chỉ khi có thiết kế rõ. |
| Dùng custom factory nhưng không truyền CreationExtras. | SavedStateHandle thiếu route args. | Dùng factory DSL/SavedStateHandle đúng owner. |
| Kết hợp `toRoute<NoteDetail>()` với key legacy khác tên. | Đọc null hoặc crash parse. | Chọn một route schema và thống nhất argument names. |
| Viết lại `savedStateHandle["noteId"]` từ một state UI không đáng tin. | Back stack identity lệch với content. | Xem route arg là identity của destination; navigate khi chọn note khác. |
| Gọi `navigate` ngay trong thân Composable để “khôi phục”. | Navigation lặp sau recomposition, duplicate entries. | Side effect theo event/guard có owner; dùng restore mặc định của NavHost. |
| Khởi tạo lại NavHost tại startDestination trong `onCreate` mỗi lần. | Tắt/bật máy hoặc xoay làm mất trang chi tiết. | `rememberNavController()` và cơ chế save/restore đúng. |
| Cho rằng ViewModel sống qua process death. | Không tạo cơ chế khôi phục ID; crash khi RAM state mất. | ViewModel mới + SavedStateHandle + repository query. |
| Cho rằng SavedStateHandle ghi bền ngay lập tức. | Mất thay đổi ghi khi host stopped/task bị xóa. | Dữ liệu nghiệp vụ vào DB; hiểu checkpoint lifecycle. |
| Test xoay máy rồi tuyên bố đã test process death. | Không kiểm tra đường ViewModel mới. | Test system process restoration riêng. |
| Dùng `StateRestorationTester` để chứng minh hoàn toàn navigation process restore. | Bỏ thiếu Activity/registry/OS behavior. | Kết hợp Compose state test, ActivityScenario và device test. |
| Cho rằng noteId hợp lệ đồng nghĩa note tồn tại. | Crash hoặc dữ liệu sai khi note bị xóa. | UI state NotFound/OfflineUnavailable hợp nghĩa. |
| Catch mọi exception thành NotFound. | 401, 403, network fail thành “không có note”. | Typed error/state; propagate cancellation. |
| Khi đổi account, render cache U-17 tới khi repo U-28 trả kết quả. | Lộ dữ liệu riêng tư. | Auth UI gating và partition theo owner/session epoch. |
| Dùng noteId từ deep link làm authorization. | Người dùng có thể đoán ID và thử truy cập. | Backend ACL/permission và local account isolation. |
| Lưu access token trong SavedStateHandle/route. | Bí mật có thể rò qua saved state/log. | Secure credential store/auth layer. |
| Lưu ảnh hoặc nội dung editor dài trong Bundle. | Quá giới hạn, mất dữ liệu, crash. | DB/file storage và draft autosave. |
| `stateIn(WhileSubscribed)` test không có collector. | Test tưởng repository không được gọi. | Kích hoạt collection và điều khiển coroutine scheduler. |
| Ghi raw note ID/content của user trong telemetry. | Dữ liệu có thể liên kết danh tính hoặc là nội dung riêng tư. | Log status/timing/tên route, redaction theo policy. |
| Đổi ID format nhưng không cập nhật deep link/route. | Crash/không mở được link cũ. | Stable contract và route migration/versioning. |

## 25. Checklist triển khai trước khi gửi code review

### 25.1. Navigation và identity

- [ ] Trang danh sách nhận đúng `NoteSummary.id` của ghi chú được chọn.
- [ ] Route chi tiết **chỉ chứa noteId** và những argument nhỏ thực sự cần thiết.
- [ ] `@Serializable NoteDetail`/Navigation version và Kotlin Serialization plugin được cấu hình phù hợp.
- [ ] `NavHost` dùng `rememberNavController()` và không reset back stack khi Activity recreate.
- [ ] `composable<NoteDetail>` tạo ViewModel đúng `NavBackStackEntry` owner.
- [ ] `SavedStateHandle.toRoute<NoteDetail>()` đọc đúng ID; không ghi đè từ UI state khác.
- [ ] Legacy route nếu có được encode/validate, không tự nối raw input nguy hiểm.
- [ ] Không gửi token, mật khẩu, NoteEntity hoặc file bytes vào route.

### 25.2. ViewModel và state

- [ ] ViewModel chỉ chứa ID và UI state, không giữ `Activity`/`NavController` reference lâu dài.
- [ ] Flow từ repository được biến thành `StateFlow` có owner và strategy rõ.
- [ ] `collectAsStateWithLifecycle()` ở destination route; UI thuần nhận state/callbacks.
- [ ] Có Loading, Content, NotFound, AccessDenied, RequiresLogin, InvalidId, Failure; bổ sung trạng thái offline khi cần.
- [ ] Không gọi HTTP/Room side effect trực tiếp trong thân Composable.
- [ ] Chọn `rememberSaveable` cho UI element state nhỏ, không cho nội dung ghi chú lớn.
- [ ] Không nuốt `CancellationException` trong bất kỳ network/repository handling nào.
- [ ] Có hành động Retry hợp lệ cho lỗi tạm thời, không chỉ màn text.

### 25.3. Data layer và tài khoản

- [ ] `NotesRepository.observeNote` nhận ID ổn định, truy vấn đúng account/tenant.
- [ ] Room schema/DAO có khóa owner+note ID, migration và indexing khi cần.
- [ ] Backend verify authorization cho từng note, không chỉ dựa trên ID.
- [ ] Không lấy dữ liệu cache account cũ khi user login account khác.
- [ ] Draft/editor autosave theo policy vào DB; state saved instance chỉ giữ key/inputs nhỏ.
- [ ] Nếu note chưa cache và offline, UI hiển thị **chưa khả dụng offline**, không giả 404.
- [ ] Khi note bị xóa, repository phát state mới, UI không crash.
- [ ] Worker/update đến muộn kiểm tra account/session generation ở data layer.

### 25.4. Lifecycle và kiểm thử

- [ ] Đã test recomposition độc lập với Activity recreation.
- [ ] Đã test xoay màn/config change mà vẫn mở đúng NOTE-101/NOTE-202.
- [ ] Đã test system process death/restore trong điều kiện hỗ trợ, xác minh **ViewModel mới** đọc lại ID.
- [ ] Đã test user task dismissal/force-stop để **không hứa** saved state ngoài phạm vi.
- [ ] Đã test hai destination entries, pop/reopen và deep link.
- [ ] Đã test missing/invalid ID và 401/403/404/DB error/offline.
- [ ] Đã test U-17 logout, U-28 login, callback cũ không hiện content.
- [ ] Unit test có subscriber nếu `stateIn(WhileSubscribed)`; không dựa `Thread.sleep`.
- [ ] UI test có accessibility/TalkBack, font lớn và kích thước cửa sổ thay đổi.
- [ ] Trước release, kiểm tra thư viện AndroidX/Hilt/Navigation/Kotlin versions và API availability.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Recomposition có đồng nghĩa Activity bị hủy và ViewModel được tạo mới không?

**Câu 2.** Vì sao `ViewModel` có thể giữ NOTE-101 khi xoay máy nhưng không giữ nguyên instance qua system process death?

**Câu 3.** `SavedStateHandle` lưu nội dung Note hay mã Note? Vì sao?

**Câu 4.** Trong Navigation Compose type-safe, cần khai báo `NoteDetail(noteId: String)` bằng gì và lấy route trong ViewModel bằng API nào?

**Câu 5.** Khi danh sách có NOTE-101 và NOTE-202, vì sao không nên truyền `selectedIndex=0` vào trang chi tiết?

**Câu 6.** Nếu `SavedStateHandle.toRoute<NoteDetail>().noteId` trả NOTE-101, app có được kết luận người dùng hiện tại có quyền xem nó không?

**Câu 7.** Khác biệt quan trọng giữa `remember` và `rememberSaveable` là gì? Có nên dùng cái nào để lưu ảnh/nội dung dài?

**Câu 8.** Khi nào dùng `getStateFlow("noteId", initial)`, khi nào nên dùng `toRoute<NoteDetail>()`?

**Câu 9.** `getMutableStateFlow` khác `getStateFlow` ở điểm cập nhật nào và cần chú ý version API ra sao?

**Câu 10.** Vì sao repository nên trả `Flow<NoteLookup>` thay vì cho Composable gọi Retrofit/Room trực tiếp khi mỗi lần dựng lại màn hình?

**Câu 11.** Nếu user mở NOTE-101, sau đó mở NOTE-202 như một destination mới, ViewModel nên scope ở Activity hay destination entry?

**Câu 12.** Nếu NavHost bị reset về startDestination trong Activity `onCreate`, SavedStateHandle có tự sửa được hành vi điều hướng sai đó không?

**Câu 13.** Vì sao test xoay máy không chứng minh đường phục hồi sau process death?

**Câu 14.** Saved state có được bảo đảm khi user force-stop hoặc xóa app khỏi recents không? Nếu sản phẩm muốn nhớ note cuối cùng sau cold start thì cần gì?

**Câu 15.** Vì sao viết `savedStateHandle["noteId"] = ...` khi Activity đã stopped không được coi là một transaction bền vững?

**Câu 16.** Một noteId đúng nhưng Room chưa có dữ liệu và thiết bị offline. Nên hiển thị NotFound hay một trạng thái khác?

**Câu 17.** Khi U-17 logout, U-28 login, handle vẫn có NOTE-101. Làm sao ngăn content U-17 xuất hiện?

**Câu 18.** Tại sao test `stateIn(WhileSubscribed)` cần collector thật?

**Câu 19.** Nếu user chỉnh một trang dài trong NoteDetail nhưng chưa lưu, SavedStateHandle giữ noteId có bảo vệ được nội dung khỏi mất khi process death không?

**Câu 20.** Trên iOS, có nên dùng `SavedStateHandle` giống Android không? Nguyên tắc nào có thể chia sẻ?

**Câu 21.** Deep link `/notes/NOTE-101` có phải credential/authorization grant không?

**Câu 22.** Nêu tối thiểu bốn điều kiện nghiệm thu để xác nhận trang NoteDetail đúng khi Compose dựng lại.

### Đáp án gợi ý

1. **Không.** Recomposition chạy lại hàm Composable theo state; ViewModel còn theo owner khi entry vẫn sống.
2. ViewModel được giữ qua nhiều configuration changes nhờ owner; khi process bị kill, toàn bộ instance RAM mất và phải tạo ViewModel mới.
3. **Mã Note nhỏ**; nội dung nằm repository/Room/backend, có thể nặng, thay đổi và cần bền vững, không nên nhét Bundle.
4. `@Serializable data class NoteDetail(val noteId: String)` và `savedStateHandle.toRoute<NoteDetail>()` khi dùng type-safe Navigation tương thích.
5. Index phụ thuộc thứ tự/filter của list, không phải stable identity; dùng `Note.id`.
6. Không. ID chỉ xác định đích; backend/repository phải kiểm tra account, permission và dữ liệu hiện hành.
7. `remember` giữ state trong composition còn sống; `rememberSaveable` bổ sung cơ chế saved state cho UI element nhỏ. **Không dùng cả hai** để lưu ảnh hoặc draft lớn.
8. `toRoute()` cho route type-safe cố định của destination; `getStateFlow` phù hợp khi cần quan sát key trong handle, nhất là input ViewModel có thể đổi, hoặc legacy navigation schema.
9. `getMutableStateFlow` cho phép cập nhật `.value` và đồng bộ handle, được thêm từ Lifecycle 2.9.0; `getStateFlow` đọc stream còn update qua `savedStateHandle[key]=value`.
10. ViewModel giữ subscription và chuyển domain sang UI state, tránh network side effects phụ thuộc recomposition; repo trừu tượng hóa local/remote/owner.
11. Scope theo **NavBackStackEntry** của từng NoteDetail nếu cần identity và UI state riêng cho mỗi entry.
12. Không. Navigation phải được save/restore đúng; code reset back stack có thể ghi đè destination trước khi ViewModel nhận đúng arg.
13. Rotation thường giữ ViewModel, trong khi process death **tạo ViewModel mới** từ saved state; cần test khác.
14. Không bảo đảm. Nếu muốn nhớ ghi chú cuối qua cold start, phải lưu `lastOpenedNoteId` vào persistent storage theo account/policy, rồi xác minh quyền.
15. SavedStateHandle chụp state ở các mốc host lifecycle phù hợp, không đồng nghĩa DB transaction; thay đổi khi Activity stopped có thể chưa được checkpoint.
16. Trạng thái **NotAvailableOffline/CacheMissing** nếu không đủ bằng chứng server không có note; không tự map thành 404.
17. Root/auth coordinator khóa nội dung cũ; repository phân vùng theo account/session, stream đổi owner và callback cũ không commit UI của account mới.
18. `WhileSubscribed` chỉ bắt đầu upstream khi có subscriber; không subscribe thì repository có thể chưa được gọi.
19. Không. ID chỉ giúp tìm lại ghi chú; text chưa persist cần draft autosave/DB policy để bảo toàn.
20. Không, đó là API Jetpack. iOS dùng `NavigationStack`/scene state/persistence phù hợp, nhưng cùng nguyên tắc **stable ID + repository + owner-aware navigation**.
21. Không. Deep link chỉ là đường vào màn hình; server authorization vẫn bắt buộc.
22. Ví dụ: recomposition không đổi ID; xoay máy giữ đúng note; process recreation tạo ViewModel mới nhận noteId; account switch không lộ note; missing ID có fallback; Room draft đã commit còn sau restart.

## 27. Tài liệu tham khảo và kết luận

### 27.1. ViewModel và SavedStateHandle

- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate) — cơ chế `SavedStateHandle`, saved state theo task, `getStateFlow` và giới hạn khôi phục khi system process death.
- [Android Developers — SavedStateHandle API reference](https://developer.android.com/reference/kotlin/androidx/lifecycle/SavedStateHandle) — `get`, `set`, `getStateFlow`, `getMutableStateFlow` và các loại giá trị được lưu.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — phân biệt ViewModel, saved instance state và persistent storage.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving) — `rememberSaveable`, `SavedStateHandle` và giới hạn Bundle.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel) — ViewModelStoreOwner, lifecycle và thực hành tổ chức UI state.

### 27.2. Navigation Compose và UI

- [Android Developers — Type safety in Kotlin DSL and Navigation Compose](https://developer.android.com/guide/navigation/design/type-safety) — route `@Serializable`, `composable<Route>`, `navigate(route)` và `SavedStateHandle.toRoute<Route>()`.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation) — NavHost, back stack, truyền ID thay vì complex objects.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — recomposition, state hoisting và `remember`.
- [Android Developers — Lifecycle-aware state collection with Compose](https://developer.android.com/develop/ui/compose/state#other-supported-types-of-state) — thu Flow/StateFlow thành Compose state theo lifecycle.
- [Android Developers — Hilt and Jetpack integrations](https://developer.android.com/training/dependency-injection/hilt-jetpack) — ViewModel injection đúng owner.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing) — UI tests và state restoration tests.

### 27.3. Dữ liệu và so sánh iOS

- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer) — repository, local/remote data sources và nguồn dữ liệu.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room) — database, DAO, Flow và persistence.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth và đồng bộ.
- [Apple Developer — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack) — typed navigation state trên iOS.
- [Apple Developer — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage) — lưu một số giá trị UI theo scene.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata) — dữ liệu bền vững cho app iOS khi chọn SwiftData.

### 27.4. Ghi chú về phiên bản và khả năng chạy code

- **Navigation type-safe routes** xuất hiện từ Navigation **2.8.0** trong nhánh API AndroidX Navigation Compose; khi sử dụng `SavedStateHandle.toRoute<NoteDetail>()`, cần kiểm tra phiên bản Navigation, Kotlin Serialization plugin, Kotlin compiler và dependencies dự án thực. Những API mới hơn có thể thêm lựa chọn hoặc thay đổi cách cấu hình.
- `getMutableStateFlow` được thêm vào Lifecycle **2.9.0**. Nếu dự án cũ hơn, dùng `getStateFlow`/`set` hoặc API tương thích thay vì chép đoạn code rồi báo SDK lỗi.
- Các đoạn Kotlin là **mẫu học tập kết hợp theo từng lớp**, có thể lược bỏ import, Gradle coordinates, DI setup, database migrations, Hilt modules, test runner, strings resources và tính năng offline/permission chi tiết. Không khẳng định đã biên dịch hoặc kiểm thử trên thiết bị từ việc đọc nội dung bài.
- Dữ liệu `NOTE-101`, `NOTE-202` và `U-17`/`U-28` là giả định minh họa; trong sản phẩm thật, cần **stable ID, account isolation và backend authorization**.
- Bài này chỉ thực hiện **STEP 4 — soạn Markdown**, chưa thay thế vòng kiểm tra chuyên môn Content QA ở STEP 6 hoặc test release.

### 27.5. Năm nguyên tắc cần nhớ

1. **Recomposition không phải process death.** Compose có thể dựng lại một UI function mà ViewModel/route của destination vẫn nguyên.
2. **Mã ghi chú là identity nhỏ:** truyền `noteId` trong navigation route, đọc nó từ `SavedStateHandle` trong ViewModel có đúng owner.
3. **Content lấy từ repository:** Room/backend mới là nguồn dữ liệu ghi chú, không dùng Bundle/SavedStateHandle như kho nội dung.
4. **System restore có điều kiện:** process cũ chết, ViewModel mới khôi phục mã từ saved state khi task/OS hỗ trợ; không hứa điều đó khi user xóa task/force-stop.
5. **Đúng note chưa đủ — phải đúng account:** ID từ route không cấp quyền; khi session đổi, repository và UI phải chặn nội dung của account cũ.

**Kết luận:** để giữ đúng ghi chú khi Jetpack Compose dựng lại màn hình, hãy xem `noteId` là **định danh điều hướng ổn định**. Màn danh sách gọi `navigate(NoteDetail(noteId))`; `NavBackStackEntry` cung cấp argument cho `SavedStateHandle`; `NoteDetailViewModel` đọc mã bằng `toRoute<NoteDetail>()` và xây `StateFlow` từ repository; `NoteDetailRoute` dùng `collectAsStateWithLifecycle()` để render nội dung. Recomposition không tạo lại ViewModel nếu owner không đổi; configuration change thường giữ ViewModel; còn sau system process death được khôi phục, **ViewModel mới đọc lại ID và truy vấn Room/backend**. Những thứ cần tồn tại thực sự lâu dài — nội dung ghi chú, bản nháp, file ảnh và thao tác chưa đồng bộ — phải được lưu ở tầng dữ liệu, không nhờ một `Bundle`. Khi bổ sung validation, account isolation, deep link và test đúng ba cấp độ **recomposition / Activity recreation / process recreation**, ứng dụng sổ tay có thể đưa người dùng trở lại đúng ghi chú mà không nhầm lẫn state, quyền hay dữ liệu.
