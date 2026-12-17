# Thiết kế UiState mô tả đầy đủ một màn hình

Một màn hình Android không chỉ có “danh sách dữ liệu”. Khi người học mở **Ghi chú của tôi**, ứng dụng có thể đang tải dữ liệu từ Room, chưa có ghi chú, có ghi chú nhưng bộ lọc không khớp, mất kết nối mạng, đang đồng bộ bằng WorkManager hoặc gặp lỗi đọc dữ liệu. Người học cũng có thể đăng xuất, đổi tài khoản, tìm kiếm và ghim ghi chú ngay trong lúc màn hình mở.

Nếu dùng một vài Boolean như `isLoading`, `isError` và `isEmpty` mà không có hợp đồng rõ ràng, giao diện dễ rơi vào tổ hợp vô nghĩa: **đang tải, đã tải thành công và có lỗi toàn màn hình cùng lúc**. Một số màn hình còn hiện dữ liệu của tài khoản cũ sau khi người dùng đổi phiên vì trạng thái chưa được ràng buộc với chủ sở hữu.

**UiState** (UI state) là mô hình mô tả **những gì giao diện cần biết để hiển thị đúng ở một thời điểm**. Trong chương **ViewModel và UI state** của lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**, bài học này hướng dẫn thiết kế UiState đầy đủ, có thể kiểm thử, dễ mở rộng và phù hợp với dữ liệu từ Room, coroutine/Flow, ViewModel, lưu offline và WorkManager.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái màn hình**, **sự kiện người dùng**, **hiệu ứng một lần** và **dữ liệu nghiệp vụ**.
2. Liệt kê các trạng thái có thể xảy ra trước khi viết Composable hoặc ViewModel.
3. Chọn `sealed interface` cho các pha **loại trừ nhau** và `data class` cho các chiều trạng thái **có thể cùng tồn tại**.
4. Mô tả chính xác `Loading`, `Ready`, `Empty`, `Error` và trạng thái đăng xuất.
5. Dùng `StateFlow<UiState>` làm hợp đồng giữa ViewModel và Jetpack Compose.
6. Kết hợp Room Flow với bộ lọc, trạng thái tài khoản và thông tin đồng bộ mà không tạo tổ hợp dữ liệu sai.
7. Giữ logic tải, làm mới, lỗi và hủy công việc ở tầng phù hợp thay vì đặt trong Composable.
8. Quyết định dữ liệu nào cần `SavedStateHandle`, Room hoặc WorkManager thay vì chỉ giữ trong bộ nhớ của màn hình.
9. Kiểm thử cả chuyển trạng thái, tình huống rỗng, lỗi, offline, đổi phiên và khả năng tiếp cận.

## 2. UiState là hợp đồng của toàn màn hình

Giả sử một màn hình có các thành phần:

- Tiêu đề và thanh tìm kiếm ghi chú.
- Công tắc **Chỉ xem ghi chú ghim**.
- Danh sách ghi chú lưu trên thiết bị.
- Nhãn **Có ghi chú chờ đồng bộ**.
- Nút **Thử lại** khi tải lỗi.
- Thông điệp **Đăng nhập để xem ghi chú** khi chưa có phiên.
- Trạng thái **Đang làm mới** khi đã có dữ liệu và đang nhận bản mới.

Một UiState tốt phải trả lời đủ các câu hỏi mà **UI cần để vẽ**:

| Câu hỏi của UI | Thông tin cần có |
|---|---|
| Có thể xem ghi chú không? | Đã đăng nhập hay chưa; dữ liệu thuộc người nào |
| Dữ liệu chính đã sẵn sàng chưa? | `Loading`, `Ready`, `LoadFailed` |
| Đang có những mục nào? | Danh sách đã lọc, khóa item ổn định |
| Vì sao danh sách rỗng? | Không có dữ liệu gốc hay bộ lọc không khớp |
| Người học đang tìm gì? | Từ khóa, công tắc ghim |
| Room đã lưu, nhưng máy chủ đã đồng bộ chưa? | Số lượng pending và trạng thái đồng bộ |
| Đang làm mới nền hay không? | Trạng thái refresh độc lập với việc đã có nội dung |
| Có lỗi nào cần thông báo? | Loại lỗi, khả năng thử lại, có giữ dữ liệu cũ không |

**UiState không cần chứa mọi object của hệ thống.** Nó không nên giữ DAO, HTTP client, coroutine scope, WorkManager instance hoặc `Context`. Đây là những phụ thuộc để **tạo** ra trạng thái, không phải thông tin trình bày.

## 3. Phân biệt State, Event, Effect và Data

Bốn khái niệm thường bị nhầm:

| Khái niệm | Ví dụ | Đặc điểm |
|---|---|---|
| **UiState** | Đang tải; danh sách ghi chú; từ khóa; lỗi tải | Mô tả màn hình **hiện tại**, có thể đọc lại |
| **User event** | Bấm Thử lại; nhập từ khóa; bật lọc ghim | Hành động đầu vào làm ViewModel xử lý |
| **One-off effect** | Điều hướng sang màn sửa; yêu cầu mở snackbar một lần | Không nên tự lặp mỗi lần UI thu thập lại state |
| **Domain/data state** | Bản ghi Note trong Room, `pendingSync` | Nguồn sự thật của dữ liệu nghiệp vụ |

Ví dụ luồng dữ liệu một chiều:

~~~mermaid
flowchart LR
    User["Người học"] --> UI["Compose"]
    UI -->|onQueryChanged| VM["ViewModel"]
    VM -->|Gọi repository| Repo["Repository"]
    Repo <--> Room["Room / mạng"]
    Room -->|Flow| Repo
    Repo -->|Dữ liệu| VM
    VM -->|StateFlow UiState| UI
~~~

Composable **nhận** `UiState` và **gửi** callback. Nó không tự gọi Room trong thân hàm rồi hy vọng lần recomposition nào đó sẽ hoàn thành tải dữ liệu.

Một snackbar là ví dụ cần cân nhắc: thông điệp lỗi **vẫn cần hiện cho đến khi người dùng xử lý** thường thuộc UiState; hành động “hiện snackbar đúng một lần” có thể là effect với cơ chế tiêu thụ phù hợp. Đừng biến mọi thay đổi state thành hiệu ứng một lần.

## 4. Bắt đầu từ bảng trạng thái, không bắt đầu từ Boolean

Trước khi tạo lớp Kotlin, liệt kê các **pha chính**:

| Pha | Dữ liệu chính | UI gợi ý | Có thể làm gì? |
|---|---|---|---|
| Chưa đăng nhập | Không cấp quyền xem ghi chú | Thông điệp và nút đăng nhập | Đăng nhập |
| Đang tải lần đầu | Chưa có snapshot đáng tin cậy | Spinner hoặc skeleton | Có thể chờ/hủy theo UX |
| Tải thất bại, chưa có nội dung | Không có dữ liệu có thể hiển thị | Lỗi và nút Thử lại | Thử tải lại |
| Đã sẵn sàng, chưa có ghi chú | Snapshot được xác nhận rỗng | Empty state | Tạo ghi chú |
| Đã sẵn sàng, bộ lọc rỗng | Có dữ liệu gốc nhưng không khớp | Gợi ý bỏ lọc | Đổi bộ lọc |
| Đã sẵn sàng, có ghi chú | Danh sách đã lọc | LazyColumn | Xem/sửa/ghim |
| Đang làm mới khi đã có ghi chú | Nội dung cũ vẫn dùng được | Danh sách và spinner nhỏ | Tiếp tục xem |
| Chờ đồng bộ khi đã có ghi chú | Nội dung Room đã lưu | Badge hoặc banner pending | Vẫn đọc/sửa offline |

Nhận xét quan trọng:

- **Đang tải lần đầu** và **đã có nội dung nhưng đang làm mới** không phải cùng một trải nghiệm.
- **Không có dữ liệu** khác **không có dữ liệu khớp bộ lọc**.
- **Đã lưu trên thiết bị** và **chờ đồng bộ lên máy chủ** có thể cùng đúng.
- **Đang làm mới** và **đang đồng bộ** là hai tiến trình có thể cùng tồn tại.
- **Chưa đăng nhập** khác **đã đăng nhập nhưng không có ghi chú**.

Nếu chỉ tạo `data class UiState(val isLoading: Boolean, val isError: Boolean, val isEmpty: Boolean)`, việc mã hóa những quan hệ trên có thể rất khó kiểm soát.

## 5. Sealed type cho các pha loại trừ nhau

Một cách tạo hợp đồng mức cao là:

~~~kotlin
sealed interface NotesUiState {
    object Loading : NotesUiState
    object SignedOut : NotesUiState

    data class LoadFailed(
        val reason: LoadFailure
    ) : NotesUiState

    data class Ready(
        val ownerId: String,
        val visibleNotes: List<NoteRow>,
        val totalCount: Int,
        val filter: NotesFilter,
        val pendingSyncCount: Int
    ) : NotesUiState
}

enum class LoadFailure {
    STORAGE,
    UNEXPECTED
}
~~~

Mỗi thời điểm, màn hình ở **một pha cấp cao**: `Loading`, `SignedOut`, `LoadFailed` hoặc `Ready`. Không thể đồng thời là một object `Loading` và một object `Ready`.

`Ready` có thể giữ danh sách rỗng. Điều đó không mâu thuẫn: **Ready nghĩa là nguồn dữ liệu đã đủ để trình bày**, không có nghĩa chắc chắn có ghi chú.

### 5.1. Khi nào nên tạo nhánh Empty riêng?

Hai phương án phổ biến:

**Phương án A — Empty nằm trong Ready:**

~~~kotlin
data class Ready(
    val visibleNotes: List<NoteRow>,
    val totalCount: Int
) : NotesUiState
~~~

UI tự phân biệt:

~~~kotlin
when {
    state.totalCount == 0 ->
        // Người dùng chưa có ghi chú.

    state.visibleNotes.isEmpty() ->
        // Có ghi chú nhưng không khớp bộ lọc.

    else ->
        // Hiển thị danh sách.
}
~~~

**Phương án B — Empty là một pha riêng:**

~~~kotlin
sealed interface LoadResult {
    object Loading : LoadResult
    object Empty : LoadResult
    data class Content(val notes: List<NoteRow>) : LoadResult
    data class Error(val reason: LoadFailure) : LoadResult
}
~~~

Hai cách đều có thể hợp lệ. Nếu `Empty` và `Content` có UI/hành vi riêng rất rõ, nhánh Empty có ích. Nếu bộ lọc có thể làm danh sách rỗng nhiều lần và màn hình vẫn giữ các control giống nhau, `Ready` với danh sách rỗng thường đơn giản hơn.

**Không chép hai kiểu trên vào cùng file mà không điều chỉnh tên**, vì đây là các ví dụ mô hình hóa thay thế.

### 5.2. Lợi ích của when đầy đủ nhánh

~~~kotlin
@Composable
fun NotesBody(state: NotesUiState) {
    when (state) {
        NotesUiState.Loading ->
            CircularProgressIndicator()

        NotesUiState.SignedOut ->
            Text("Đăng nhập để xem ghi chú")

        is NotesUiState.LoadFailed ->
            Text("Không tải được ghi chú")

        is NotesUiState.Ready ->
            Text("Đang hiển thị " + state.visibleNotes.size + " ghi chú")
    }
}
~~~

Với `sealed interface`, compiler biết tập subtype được khai báo; nếu sau này thêm `PermissionRequired`, các biểu thức `when` cần đầy đủ nhánh có thể được compiler yêu cầu cập nhật.

Tránh thêm `else` một cách máy móc để che mọi nhánh mới. Dùng các nhánh cụ thể giúp thay đổi hợp đồng được phản ánh trong mã UI.

## 6. Data class cho các chiều trạng thái độc lập

Không phải mọi yếu tố màn hình đều loại trừ nhau. Khi đã có ghi chú, ứng dụng vẫn có thể đồng thời:

- Hiển thị nội dung cũ.
- Đang làm mới nội dung từ server.
- Có 3 ghi chú chưa đồng bộ.
- Có bộ lọc `pinnedOnly = true`.
- Hiện cảnh báo đồng bộ tạm thời thất bại.

Nếu tạo một sealed type khổng lồ:

~~~text
Content
ContentRefreshing
ContentSyncing
ContentRefreshingAndSyncing
ContentSyncFailed
ContentRefreshingAndSyncFailed
ContentFiltered
...
~~~

số trường hợp tăng nhanh, khó bảo trì. Nên để **Ready** chứa các trạng thái con độc lập.

~~~kotlin
data class NotesFilter(
    val query: String = "",
    val pinnedOnly: Boolean = false
)

enum class RefreshStatus {
    IDLE,
    REFRESHING,
    FAILED
}

data class SyncUiState(
    val pendingCount: Int = 0,
    val isRunning: Boolean = false,
    val lastFailure: SyncFailure? = null
)

enum class SyncFailure {
    NETWORK,
    REJECTED
}

data class NotesReadyUiState(
    val ownerId: String,
    val visibleNotes: List<NoteRow>,
    val totalCount: Int,
    val filter: NotesFilter,
    val refresh: RefreshStatus,
    val sync: SyncUiState
)
~~~

Ở đây `refresh` và `sync` là những trục độc lập. Có thể render nội dung cùng lúc `refresh == REFRESHING` và `sync.pendingCount > 0`.

Đừng chỉ vì dữ liệu đang sync mà thay toàn màn hình thành `Loading` nếu người dùng vẫn xem được ghi chú từ Room. **Loading toàn màn hình** nên có nghĩa là chưa có nội dung có thể hiển thị, không phải bất kỳ công việc nền nào đang chạy.

### 6.1. Nhưng đừng biến UiState thành túi Boolean vô tổ chức

Một data class có 20 cờ không liên quan cũng khó hiểu. Hãy nhóm theo ý nghĩa:

- `filter: NotesFilter` — lựa chọn của người dùng.
- `refresh: RefreshStatus` — tải lại dữ liệu.
- `sync: SyncUiState` — trạng thái đưa dữ liệu lên máy chủ.
- `visibleNotes` và `totalCount` — nội dung màn hình.

Nếu hai cờ **không được phép** cùng true, hãy cân nhắc thay chúng bằng một enum hoặc sealed type cho riêng chiều trạng thái đó.

## 7. Thiết kế dữ liệu hiển thị: dữ liệu gốc, bản lọc và empty state

Một số model tối giản cho màn hình:

~~~kotlin
data class NoteRow(
    val id: Long,
    val title: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)

data class NotesFilter(
    val query: String = "",
    val pinnedOnly: Boolean = false
)
~~~

Một hàm lọc thuần:

~~~kotlin
fun filterNotes(
    source: List<NoteRow>,
    filter: NotesFilter
): List<NoteRow> {
    val term = filter.query.trim()

    return source.filter { note ->
        val matchesPinned =
            !filter.pinnedOnly || note.isPinned

        val matchesQuery =
            term.isEmpty() ||
                note.title.contains(
                    term,
                    ignoreCase = true
                )

        matchesPinned && matchesQuery
    }
}
~~~

Hàm này không gọi Room, không phát sự kiện và không cập nhật UiState. Nó chỉ nhận dữ liệu và trả danh sách đã lọc; vì vậy dễ unit test.

### 7.1. Phân biệt “chưa có ghi chú” với “không khớp bộ lọc”

Giả sử từ Room có 12 ghi chú, bộ lọc ghim trả về 0. Nếu UI chỉ nhìn `visibleNotes.isEmpty()` thì có thể hiện câu **Bạn chưa có ghi chú nào** — một thông báo sai.

Giữ ít nhất hai số:

- `totalCount = source.size`: số mục trong snapshot nguồn của chủ sở hữu hiện tại.
- `visibleNotes.size`: số mục sau lọc.

Logic:

~~~kotlin
val emptyMessage = when {
    state.totalCount == 0 ->
        "Bạn chưa có ghi chú nào"

    state.visibleNotes.isEmpty() ->
        "Không có ghi chú phù hợp bộ lọc"

    else -> null
}
~~~

Nên dùng Android string resources cho các câu hiển thị này trong ứng dụng thật, thay vì hard-code tiếng Việt. Các đoạn mã ở đây tập trung vào mô hình trạng thái; khi xây sản phẩm đa ngôn ngữ, dùng `stringResource()` và `pluralStringResource()` trong Compose.

### 7.2. Cần bảo đảm dữ liệu trong Ready nhất quán

Nếu UI state giữ cả `visibleNotes` và `totalCount`, các giá trị phải được tính từ **cùng snapshot nguồn**. Nếu code cập nhật số tổng và danh sách bằng hai thao tác độc lập, UI có thể tạm thấy số lượng không khớp.

Tốt hơn là tạo `Ready` bằng một phép biến đổi thuần từ một snapshot + bộ lọc, hoặc cung cấp một mô hình snapshot từ repository. Khi có nhiều truy vấn Room độc lập, nếu yêu cầu nghiệp vụ cần một ảnh chụp nguyên tử, cân nhắc query tổng hợp/transaction phù hợp.

## 8. StateFlow là hợp đồng quan sát của ViewModel

Một `StateFlow<NotesUiState>` có ba đặc tính quan trọng:

1. Luôn có **giá trị hiện tại**, nên Compose có thể đọc ngay khi bắt đầu thu thập.
2. Phát giá trị khi trạng thái thay đổi theo semantics của StateFlow.
3. Có thể được nhiều collector theo dõi mà vẫn thống nhất hợp đồng trạng thái ở ViewModel.

Ví dụ tối giản:

~~~kotlin
class SimpleNotesViewModel : ViewModel() {
    private val _uiState =
        MutableStateFlow<NotesUiState>(NotesUiState.Loading)

    val uiState: StateFlow<NotesUiState> =
        _uiState.asStateFlow()
}
~~~

Trong kiến trúc thực, ViewModel nhận repository, lắng nghe Flow và phát UiState thay vì gán `Ready` tùy tiện.

### 8.1. Vì sao cần private mutable và public read-only?

Nếu Composable có thể gọi `uiState.value = ...`, nó có thể chuyển thẳng sang `Saved` hoặc `Ready` mà repository chưa trả kết quả. Dùng:

~~~kotlin
private val _uiState = MutableStateFlow<NotesUiState>(
    NotesUiState.Loading
)

val uiState = _uiState.asStateFlow()
~~~

Tầng UI chỉ được **đọc**; thay đổi phải đi qua các callback như `onQueryChanged()`, `onRetry()`, `onNoteClicked()`.

### 8.2. Bất biến giúp state đáng tin

Ưu tiên `val` trong model và copy khi cần thay đổi:

~~~kotlin
data class SearchOptions(
    val query: String,
    val pinnedOnly: Boolean
)

val newer = previous.copy(query = "Compose")
~~~

Đừng lưu một `MutableList<NoteRow>` rồi sửa tại chỗ mà kỳ vọng StateFlow chắc chắn phát lại. StateFlow dựa vào `equals` để loại phát xạ bằng nhau và Compose cần các dữ liệu được tổ chức có thể quan sát chính xác. Ưu tiên snapshot danh sách bất biến theo quy ước sử dụng và tạo giá trị mới khi dữ liệu thay đổi.

## 9. Tách dữ liệu cục bộ và tài khoản hiện hành

Trong ứng dụng nhiều tài khoản, một ghi chú chỉ nên hiển thị cho đúng chủ sở hữu. Đây không chỉ là câu chuyện UI: Room, cache, WorkManager và server đều cần ràng buộc danh tính phù hợp.

Hợp đồng ví dụ:

~~~kotlin
sealed interface AccountSession {
    object SignedOut : AccountSession

    data class SignedIn(
        val userId: String
    ) : AccountSession
}

interface AccountRepository {
    val session: Flow<AccountSession>
}

interface NotesRepository {
    fun observeNotes(
        ownerId: String
    ): Flow<List<NoteRow>>
}
~~~

Một ViewModel cần theo dõi thay đổi tài khoản. Nếu người A đăng xuất và người B đăng nhập, không nên giữ một collector Room cố định theo A rồi chỉ thay nhãn tiêu đề sang B.

`flatMapLatest` phù hợp để chọn nguồn ghi chú mới nhất:

~~~kotlin
val source: Flow<NotesSource> =
    accountRepository.session.flatMapLatest { session ->
        when (session) {
            AccountSession.SignedOut ->
                flowOf(NotesSource.SignedOut)

            is AccountSession.SignedIn ->
                notesRepository.observeNotes(session.userId)
                    .map<List<NoteRow>, NotesSource> { notes ->
                        NotesSource.Loaded(
                            ownerId = session.userId,
                            notes = notes
                        )
                    }
                    .onStart {
                        emit(NotesSource.Loading(session.userId))
                    }
        }
    }
~~~

Ví dụ trên cần kiểu `NotesSource`, được khai báo ở mục 10. `flatMapLatest` hủy thu thập nguồn cũ khi phiên thay đổi. Tuy nhiên **hủy Flow không thay thế kiểm tra phân quyền** hoặc cách ly dữ liệu ở tầng storage/backend; cũng không bảo đảm một API blocking tùy ý sẽ dừng ngay.

### 9.1. Không để Ready của người A xuất hiện dưới nhãn người B

Nguồn nên mang `ownerId` cùng dữ liệu để nhận diện snapshot thuộc ai. Khi phiên thay đổi, cần xử lý trạng thái chuyển tiếp cho tài khoản mới, và nếu có dữ liệu nhạy cảm cần **vô hiệu hóa ngay khả năng hiển thị snapshot cũ** theo chính sách phiên.

Chú ý `StateFlow` lưu giá trị gần nhất và `stateIn(WhileSubscribed)` có thể tạm ngừng upstream khi không có collector. Vì vậy chỉ một `flatMapLatest` chưa phải lời hứa “không bao giờ nhìn thấy dữ liệu cũ trong một frame” trên mọi đường đi. Hãy kiểm tra ranh giới owner khi render, reset dữ liệu theo sự kiện đăng xuất và bảo đảm cache theo phiên; nếu cần an toàn nghiêm ngặt, thiết kế một lớp kiểm soát phiên ở cấp ứng dụng.

## 10. Mô hình nguồn dữ liệu trước khi biến đổi sang UiState

Thay vì lấy trực tiếp Flow từ Room rồi phân biệt loading/error trong Composable, có thể tạo một kiểu trung gian:

~~~kotlin
sealed interface NotesSource {
    object SignedOut : NotesSource

    data class Loading(
        val ownerId: String
    ) : NotesSource

    data class Loaded(
        val ownerId: String,
        val notes: List<NoteRow>
    ) : NotesSource

    data class Failed(
        val ownerId: String,
        val reason: LoadFailure
    ) : NotesSource
}
~~~

`NotesSource` chỉ mô tả nguồn dữ liệu dành cho tài khoản. `NotesUiState` sẽ kết hợp nó với bộ lọc và quyết định những gì màn hình cần hiển thị.

Mỗi nhánh tải có `ownerId` giúp việc log/test và kiểm soát dữ liệu đúng phiên rõ hơn. Không dùng các giá trị này như bằng chứng phân quyền server; API máy chủ phải kiểm tra phiên đăng nhập thật.

## 11. Ví dụ ViewModel tổng hợp: Flow → UiState

Đoạn sau là triển khai mang tính minh họa nhưng có thể làm nền để mở rộng thành dự án thật. Nó:

- Theo dõi phiên đăng nhập hiện hành.
- Chuyển Flow ghi chú Room bằng `flatMapLatest`.
- Dùng `SavedStateHandle` giữ tham số bộ lọc nhỏ.
- Dùng `combine` tạo UiState mô tả toàn màn hình.
- Dùng `stateIn` công khai StateFlow cho Compose.

Giả định các kiểu `AccountSession`, `AccountRepository`, `NotesRepository`, `NoteRow`, `NotesFilter`, `NotesSource`, `NotesUiState` và `LoadFailure` đã được khai báo như các mục trước.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    private val notesRepository: NotesRepository,
    accountRepository: AccountRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val query: StateFlow<String> =
        savedStateHandle.getStateFlow(
            key = "notes_query",
            initialValue = ""
        )

    private val pinnedOnly: StateFlow<Boolean> =
        savedStateHandle.getStateFlow(
            key = "notes_pinned_only",
            initialValue = false
        )

    private val filters: Flow<NotesFilter> =
        combine(query, pinnedOnly) { q, pinned ->
            NotesFilter(
                query = q,
                pinnedOnly = pinned
            )
        }

    private val source: Flow<NotesSource> =
        accountRepository.session
            .distinctUntilChanged()
            .flatMapLatest { session ->
                when (session) {
                    AccountSession.SignedOut ->
                        flowOf(NotesSource.SignedOut)

                    is AccountSession.SignedIn ->
                        notesRepository
                            .observeNotes(session.userId)
                            .map<List<NoteRow>, NotesSource> { notes ->
                                NotesSource.Loaded(
                                    ownerId = session.userId,
                                    notes = notes
                                )
                            }
                            .onStart {
                                emit(
                                    NotesSource.Loading(
                                        session.userId
                                    )
                                )
                            }
                            .catch { error ->
                                if (error is CancellationException) {
                                    throw error
                                }

                                emit(
                                    NotesSource.Failed(
                                        session.userId,
                                        LoadFailure.STORAGE
                                    )
                                )
                            }
                }
            }

    val uiState: StateFlow<NotesUiState> =
        combine(source, filters) { data, filter ->
            when (data) {
                NotesSource.SignedOut ->
                    NotesUiState.SignedOut

                is NotesSource.Loading ->
                    NotesUiState.Loading

                is NotesSource.Failed ->
                    NotesUiState.LoadFailed(data.reason)

                is NotesSource.Loaded ->
                    NotesUiState.Ready(
                        ownerId = data.ownerId,
                        visibleNotes = filterNotes(
                            data.notes,
                            filter
                        ),
                        totalCount = data.notes.size,
                        filter = filter,
                        pendingSyncCount = data.notes.count {
                            it.pendingSync
                        }
                    )
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState.Loading
        )

    fun onQueryChanged(value: String) {
        savedStateHandle["notes_query"] = value
    }

    fun onPinnedOnlyChanged(value: Boolean) {
        savedStateHandle["notes_pinned_only"] = value
    }
}
~~~

Một số ghi chú để dùng đúng:

1. `SavedStateHandle` giữ **từ khóa và cờ lọc** qua những tình huống khôi phục được Android hỗ trợ; nó không lưu toàn bộ Room snapshot.
2. `onStart` phát trạng thái đang tải khi nhánh của người dùng mới được bắt đầu thu thập.
3. `catch` biến lỗi của Flow nguồn thành nhánh tải lỗi. Hệ thống thực cần phân biệt lỗi dữ liệu, lỗi quyền và lỗi bất ngờ; không chuyển mọi lỗi thành “mất mạng”.
4. `CancellationException` được truyền lên để hủy luồng cũ khi đổi tài khoản hoặc dừng màn hình.
5. `combine` bảo đảm bộ lọc thay đổi sẽ tạo UiState mới từ snapshot ghi chú gần nhất.
6. `stateIn` chia sẻ kết quả và giữ trạng thái hiện tại trong ViewModel.
7. Một số phiên bản `kotlinx.coroutines` có thể yêu cầu opt-in cho `flatMapLatest`; kiểm tra compiler và thêm `@OptIn(ExperimentalCoroutinesApi::class)` khi phiên bản yêu cầu.
8. Ví dụ chưa thêm thao tác **Thử lại**, làm mới mạng và phân loại thông tin đồng bộ chi tiết. Chúng được thảo luận ở các mục sau, thay vì tạo một khối code quá lớn khó theo dõi.

### 11.1. Vì sao không giữ cả danh sách bằng SavedStateHandle?

Danh sách ghi chú là dữ liệu lớn có thể cập nhật khi Room thay đổi. Saved instance state có giới hạn dung lượng và không phải cơ sở dữ liệu. Nếu Activity bị tạo lại, ViewModel/Flow có thể thu thập lại dữ liệu từ Room; chỉ những tham số UI nhỏ như từ khóa, ID bài đang chọn mới phù hợp để khôi phục từ SavedStateHandle.

### 11.2. SharingStarted.WhileSubscribed(5_000) có ý nghĩa gì?

`stateIn` cần một chiến lược bắt đầu và dừng upstream. `WhileSubscribed(5_000)` tiếp tục upstream trong một khoảng ngắn sau khi collector cuối ngừng thu thập, giúp giảm việc khởi động lại Flow khi lifecycle đổi rất nhanh.

Con số 5.000 là **mili giây thời gian dừng chia sẻ**, không phải timeout của truy vấn Room hoặc thời gian dữ liệu được bảo mật. Khi không có collector, StateFlow **vẫn giữ snapshot gần nhất**; ứng dụng cần bảo vệ ranh giới tài khoản ở cấp phiên, không dựa vào việc ngừng thu thập để xóa dữ liệu nhạy cảm.

## 12. Màn hình Compose chỉ đọc state và phát sự kiện

Một route của màn hình:

~~~kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onQueryChanged = viewModel::onQueryChanged,
        onPinnedOnlyChanged = viewModel::onPinnedOnlyChanged
    )
}
~~~

`collectAsStateWithLifecycle()` đến từ AndroidX lifecycle-compose. Việc thu thập tự điều chỉnh theo trạng thái lifecycle phù hợp, tránh bắt buộc Composable phải giữ một coroutine vô hạn khi màn hình không hoạt động.

### 12.1. UI ở mỗi nhánh rõ ràng

~~~kotlin
@Composable
fun NotesScreen(
    state: NotesUiState,
    onQueryChanged: (String) -> Unit,
    onPinnedOnlyChanged: (Boolean) -> Unit
) {
    when (state) {
        NotesUiState.Loading -> {
            CircularProgressIndicator()
        }

        NotesUiState.SignedOut -> {
            Text("Đăng nhập để xem ghi chú")
        }

        is NotesUiState.LoadFailed -> {
            Text("Không tải được ghi chú")
            // Thêm nút Thử lại và callback thực tế.
        }

        is NotesUiState.Ready -> {
            NotesReadyContent(
                state = state,
                onQueryChanged = onQueryChanged,
                onPinnedOnlyChanged = onPinnedOnlyChanged
            )
        }
    }
}
~~~

`NotesReadyContent` là Composable được định nghĩa ngay dưới đây. Các ví dụ UI dùng chuỗi tiếng Việt trực tiếp cho dễ đọc; ứng dụng đa ngôn ngữ nên chuyển sang Android string resources, và dùng plural resource cho số lượng.

~~~kotlin
@Composable
fun NotesReadyContent(
    state: NotesUiState.Ready,
    onQueryChanged: (String) -> Unit,
    onPinnedOnlyChanged: (Boolean) -> Unit
) {
    Column(modifier = Modifier.fillMaxSize()) {
        OutlinedTextField(
            value = state.filter.query,
            onValueChange = onQueryChanged,
            label = { Text("Tìm ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        Row {
            Text("Chỉ ghi chú ghim")
            Switch(
                checked = state.filter.pinnedOnly,
                onCheckedChange = onPinnedOnlyChanged
            )
        }

        if (state.pendingSyncCount > 0) {
            Text(
                "Có " + state.pendingSyncCount +
                    " ghi chú đang chờ đồng bộ"
            )
        }

        when {
            state.totalCount == 0 ->
                Text("Bạn chưa có ghi chú nào")

            state.visibleNotes.isEmpty() ->
                Text("Không có ghi chú phù hợp bộ lọc")

            else ->
                LazyColumn(
                    modifier = Modifier.weight(1f)
                ) {
                    items(
                        items = state.visibleNotes,
                        key = { note -> note.id }
                    ) { note ->
                        Text(note.title)
                    }
                }
        }
    }
}
~~~

Các đoạn code cần thêm import Compose UI, Material 3, Foundation lazy và modifier tương ứng; có thể chia Composable nhỏ hơn và dùng `stringResource()`, `pluralStringResource()` cho giao diện thật.

### 12.2. Vì sao cùng một Ready cho cả nội dung và empty?

Giao diện có chung bộ lọc, tiêu đề và thông tin đồng bộ. Chỉ phần vùng danh sách đổi thành một thông điệp rỗng. Nếu tạo một `Empty` loại trừ `Content`, phải quyết định bộ lọc và thông báo chờ đồng bộ nằm ở đâu để không bị nhân đôi.

Với ví dụ này, giữ một nhánh `Ready` và xử lý hai loại empty bằng `totalCount` cùng `visibleNotes` là đủ rõ.

### 12.3. LazyColumn cần khóa ổn định

Khóa `key = { note.id }` giúp Compose nhận biết đúng từng item khi dữ liệu thay đổi thứ tự. Nếu ID chỉ duy nhất trong một tài khoản, phải bảo đảm danh sách được cách ly theo chủ sở hữu hoặc sử dụng khóa kết hợp thích hợp.

Không lấy vị trí list làm identity khi ghi chú có thể bị ghim, xóa, tìm kiếm hoặc sắp xếp lại. Nếu không, state cục bộ của item có thể xuất hiện ở bản ghi khác.

## 13. Trạng thái tải lần đầu khác làm mới khi đã có dữ liệu

Nếu lần đầu mở màn hình chưa có snapshot đáng tin cậy, `Loading` toàn màn hình là hợp lý.

Nhưng nếu Room đã có 20 ghi chú và người dùng kéo xuống làm mới từ máy chủ, xóa cả danh sách để hiện spinner có thể làm giật UI và khiến ứng dụng trông như mất dữ liệu. Nên thể hiện **refresh** trong nhánh `Ready`:

~~~kotlin
enum class RefreshStatus {
    IDLE,
    REFRESHING,
    FAILED
}

data class NotesReadyContentState(
    val notes: List<NoteRow>,
    val refresh: RefreshStatus
)
~~~

UI có thể đồng thời hiển thị:

~~~kotlin
if (state.refresh == RefreshStatus.REFRESHING) {
    LinearProgressIndicator()
}

NotesList(state.notes)
~~~

`NotesList()` là thành phần ứng dụng. Không phải mọi thao tác “làm mới” đều cần spinner toàn màn hình.

### 13.1. Lỗi làm mới không nhất thiết là lỗi toàn màn hình

Nếu người học vẫn đọc được ghi chú cục bộ trong Room, một lần refresh HTTP lỗi có thể dẫn tới:

- Danh sách Room vẫn hiện.
- Banner “Chưa thể làm mới, bạn đang xem dữ liệu trên thiết bị”.
- Nút thử lại hoặc cơ chế retry phù hợp.

Đó là **Ready + RefreshFailed**, không nhất thiết là `LoadFailed` toàn màn hình. Cần giữ sự khác biệt giữa **không có dữ liệu để vẽ** và **có dữ liệu nhưng một tác vụ bổ sung thất bại**.

### 13.2. Cơ chế retry thực sự cần được thiết kế

Chỉ tạo nút “Thử lại” trong Composable không làm Flow tự chạy lại. ViewModel cần có một event `retry()` để gọi lại repository hoặc tạo lại nhánh nguồn bị lỗi theo chính sách.

Nếu muốn dùng `retryWhen`, phải giới hạn hoặc phân loại trường hợp được retry, tránh tự thử lại vô hạn với lỗi phân quyền hay dữ liệu không hợp lệ. Đừng xóa dữ liệu cũ chỉ để khởi tạo một vòng retry cho kết quả mới.

## 14. Đồng bộ ngoại tuyến là một chiều trạng thái khác

Ứng dụng học tập thường cho phép người học sửa ghi chú khi không có mạng. Một lần lưu Room thành công có nghĩa nội dung đã được ghi cục bộ, không đồng nghĩa máy chủ đã nhận dữ liệu.

Trong model ghi chú:

~~~kotlin
data class NoteRow(
    val id: Long,
    val title: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)
~~~

Giả sử người học có 8 ghi chú, trong đó 3 ghi chú có `pendingSync = true`. `NotesUiState.Ready` có thể chứa:

~~~text
totalCount = 8
pendingSyncCount = 3
visibleNotes = [danh sách theo bộ lọc]
~~~

Việc lọc theo tiêu đề **không nên thay đổi số ghi chú chờ đồng bộ** nếu badge nói về toàn bộ dữ liệu của tài khoản. Do đó trong ViewModel mẫu, `pendingSyncCount` được tính trên **danh sách nguồn**, không phải chỉ `visibleNotes`.

### 14.1. WorkManager thực hiện việc bền vững, UiState mô tả kết quả

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant Room as Room
    participant W as WorkManager
    participant API as Máy chủ
    UI->>VM: Lưu ghi chú
    VM->>Room: Ghi bản nháp pendingSync=true
    Room-->>VM: Flow phát snapshot mới
    VM-->>UI: Ready: pendingSyncCount tăng
    W->>Room: Đọc bản ghi cần đồng bộ
    W->>API: Gửi dữ liệu
    API-->>W: Xác nhận
    W->>Room: pendingSync=false
    Room-->>VM: Flow cập nhật
    VM-->>UI: Ready: pendingSyncCount giảm
~~~

Worker phải chỉ đánh dấu đồng bộ thành công sau khi đạt mốc xác nhận phù hợp của máy chủ. Nếu mất mạng, WorkManager có thể retry theo chính sách, nhưng dữ liệu Room vẫn có thể hiển thị.

**Đừng đưa WorkManager instance vào UiState**. Màn hình chỉ cần trạng thái đủ để hiển thị: số pending, đang chạy hay không, lỗi gần nhất và hành động phù hợp.

### 14.2. Đồng thời “đã có nội dung” và “đang đồng bộ”

Một `Ready` có thể chứa:

~~~kotlin
data class SyncUiState(
    val pendingCount: Int,
    val isRunning: Boolean,
    val lastFailure: SyncFailure?
)
~~~

Khi `isRunning = true`, không cần chuyển `Ready` thành `Loading`. Người học vẫn xem nội dung.

Nếu dùng nhiều Flow Room/WorkManager để xây `SyncUiState`, phải gắn chúng với **cùng tài khoản** hoặc phiên đồng bộ, tránh hiển thị ghi chú B cùng `pendingCount` của A.

## 15. One-off effect không thay thế UiState

Một màn hình có thể phát sinh:

- `onNoteClicked(id)` → điều hướng sang màn sửa.
- `onDeleteClicked(id)` → yêu cầu xác nhận xóa.
- `onSaveCompleted` → thông báo một lần.
- `onQueryChanged(text)` → thay trạng thái bộ lọc liên tục.

Không phải tất cả đều cần lưu vào `NotesUiState`.

Ví dụ một hợp đồng hiệu ứng:

~~~kotlin
sealed interface NotesEffect {
    data class OpenNote(val noteId: Long) : NotesEffect
    object ShowSavedSnackbar : NotesEffect
}
~~~

Trong một số kiến trúc, ViewModel phát hiệu ứng bằng `Channel` hoặc `SharedFlow`; route Compose thu thập trong một `LaunchedEffect` gắn với lifecycle. Nhưng cần quyết định semantics khi **UI ngừng thu thập**, Activity tạo lại hay tác vụ điều hướng chưa hoàn tất.

Cần tránh nhầm `SharedFlow(replay = 0)` với một hệ thống hàng đợi bảo đảm giao mọi sự kiện khi UI tạm dừng. Nếu sự kiện có hậu quả quan trọng phải được xử lý chắc chắn, hãy mô hình hóa nó dưới dạng **state đang chờ xử lý và cơ chế xác nhận đã tiêu thụ** hoặc tầng điều phối phù hợp.

### 15.1. Vì sao không điều hướng trong thân Composable theo state?

Không nên thực hiện:

~~~kotlin
@Composable
fun Example(state: EditorState) {
    if (state.saved) {
        navController.popBackStack() // Side effect trong composition.
    }
}
~~~

Composable có thể recomposition nhiều lần. Nếu cần điều hướng sau lưu, dùng cách xử lý effect hoặc sự kiện có vòng đời/khóa tiêu thụ rõ ràng.

Một trạng thái `SaveStatus.Saved` có thể vẫn cần hiện ở UI khi người dùng còn trên màn hình; việc **điều hướng** là một quyết định riêng, không nên mặc định mọi `Saved` lập tức đóng màn hình.

## 16. Hạn chế của ViewModel và vai trò SavedStateHandle

ViewModel thường sống qua thay đổi cấu hình (ví dụ xoay màn hình trong kiến trúc Activity được tái tạo), nhưng **không tự tồn tại sau khi tiến trình ứng dụng bị hủy**.

Khi cần khôi phục một tham số nhỏ như từ khóa hoặc tab đã chọn:

~~~kotlin
val searchQuery: StateFlow<String> =
    savedStateHandle.getStateFlow(
        key = "search_query",
        initialValue = ""
    )

fun onQueryChanged(value: String) {
    savedStateHandle["search_query"] = value
}
~~~

Lợi ích:

- ViewModel vẫn là nơi sở hữu lựa chọn lọc.
- Tham số nhỏ có thể được khôi phục qua saved instance state trong những trường hợp Android hỗ trợ.
- Dữ liệu ghi chú vẫn lấy từ Room sau khi ViewModel được tạo lại.

Không lưu danh sách `List<NoteRow>` lớn vào `SavedStateHandle` chỉ để tránh query Room. Saved state có giới hạn dung lượng và không phải kho dữ liệu bền vững.

### 16.1. rememberSaveable hay SavedStateHandle?

| Trường hợp | Nơi thường phù hợp |
|---|---|
| Tooltip mở/đóng chỉ ảnh hưởng UI cục bộ | `remember` |
| Tab, từ khóa nhỏ chỉ do Composable sở hữu | `rememberSaveable` |
| Từ khóa cần kết hợp Room Flow trong ViewModel | `SavedStateHandle` |
| Ghi chú đã lưu và cờ pendingSync | Room |
| Công việc cần chạy lại khi đủ điều kiện mạng | WorkManager |

Không giữ hai bản `query` độc lập ở `rememberSaveable` và SavedStateHandle rồi để cả hai cùng là nguồn sự thật. Nếu ViewModel sở hữu query, UI chỉ gửi callback thay đổi.

### 16.2. Bản nháp và điều hướng

Một màn sửa ghi chú có bản nháp cần quy tắc riêng: có thể giữ state nhập ở ViewModel và lưu nháp bền vững theo yêu cầu sản phẩm. Khi người học rời màn hình, không được mặc định “còn trong StateFlow nên dữ liệu sẽ không mất”. StateFlow chỉ sống theo vòng đời tương ứng; Room mới là nơi lưu cục bộ bền vững.

## 17. Invariant: các quy tắc UiState phải giữ đúng

UiState không chỉ là tập property; nó còn có **invariant** (điều kiện luôn đúng) để bảo đảm UI không bị mâu thuẫn.

Các quy tắc cho màn hình ghi chú ví dụ:

1. `Loading` không chứa danh sách cũ được giả định đã sẵn sàng.
2. `SignedOut` không cho phép hiển thị ghi chú cá nhân.
3. `Ready.ownerId` phải ứng với tài khoản mà phiên hiện hành cho phép xem.
4. `Ready.totalCount >= Ready.visibleNotes.size` khi danh sách hiển thị là tập con của snapshot nguồn.
5. `Ready.pendingSyncCount` được tính theo dữ liệu cùng owner và quy tắc nghiệp vụ, không lấy từ tài khoản khác.
6. `LoadFailed` toàn màn hình chỉ dùng khi không có nội dung dùng được; lỗi refresh bổ sung thuộc trạng thái khác.
7. Filter thay đổi không được tự xóa ghi chú Room hoặc phát lệnh WorkManager.
8. Một kết quả async từ yêu cầu cũ không được ghi đè state của yêu cầu mới trái với thứ tự nghiệp vụ.

### 17.1. Sealed type không tự áp đặt mọi invariant

Dù `sealed interface` chặn hai pha cấp cao cùng tồn tại, Kotlin vẫn cho phép tạo:

~~~kotlin
NotesUiState.Ready(
    ownerId = "A",
    visibleNotes = listOf(/* ... */),
    totalCount = 0,
    filter = NotesFilter(),
    pendingSyncCount = -1
)
~~~

Nếu mã cho phép, data class vẫn có thể chứa số lượng không hợp lệ. Khi cần bảo vệ chặt chẽ, dùng factory/reducer, validation hoặc constructor có kiểm tra tương ứng. Đừng suy luận rằng chỉ cần sealed type là mọi trạng thái hợp lệ.

Ví dụ factory thuần:

~~~kotlin
fun toReadyState(
    ownerId: String,
    allNotes: List<NoteRow>,
    filter: NotesFilter
): NotesUiState.Ready =
    NotesUiState.Ready(
        ownerId = ownerId,
        visibleNotes = filterNotes(allNotes, filter),
        totalCount = allNotes.size,
        filter = filter,
        pendingSyncCount = allNotes.count { it.pendingSync }
    )
~~~

Một điểm tạo trạng thái thống nhất giảm nguy cơ cập nhật các property lệch nhau ở nhiều nơi.

## 18. Sai lầm thường gặp

### 18.1. Dùng một Boolean isLoading cho mọi công việc

Một lần refresh server hoặc sync nền không nên che cả danh sách đang xem được. Phân biệt tải ban đầu với những tác vụ bổ sung trên Ready.

### 18.2. Trộn validation, tải dữ liệu và lưu vào một lỗi chung

“Không tải được ghi chú”, “Tiêu đề trống” và “Chưa đồng bộ lên server” là các tình huống có hành động khắc phục khác nhau. Hãy có mô hình lỗi đúng giai đoạn.

### 18.3. Coi danh sách rỗng là lỗi

Room trả về danh sách rỗng có thể là kết quả thành công. Hiển thị empty state nếu đã biết nguồn trả dữ liệu hợp lệ.

### 18.4. Tính tổng số từ danh sách đã lọc

Nếu người học lọc “Compose” còn 2 trong 15 ghi chú, `visibleNotes.size` là 2 nhưng `totalCount` của nguồn là 15. Không dùng hai giá trị thay thế nhau khi nhãn UI có ý nghĩa khác nhau.

### 18.5. Tạo UiState mới trong mọi Composable con

Nếu ô tìm kiếm và danh sách mỗi nơi có một bản filter không liên kết, UI dễ hiển thị một từ khóa nhưng lọc theo từ khác. Chọn owner state phù hợp, thường ViewModel khi bộ lọc ảnh hưởng truy vấn/danh sách.

### 18.6. Dùng MutableList và thay đổi tại chỗ

StateFlow có thể không phát trạng thái như mong đợi khi object giữ nguyên mà nội dung bị sửa tại chỗ. Tạo snapshot mới, dùng model bất biến theo quy ước và cập nhật bằng giá trị mới.

### 18.7. Bắt CancellationException thành lỗi nghiệp vụ

Khi tài khoản hoặc yêu cầu tải đổi, coroutine cũ có thể bị hủy. Không chuyển cancellation thành “mất mạng” hay “không tải được”. Cho hủy lan truyền.

### 18.8. Giữ dữ liệu tài khoản cũ khi login đổi

Dù Flow mới đã bắt đầu, `stateIn` có thể còn nhớ snapshot trước đó. Cần ràng buộc owner và xóa/ẩn nội dung cũ theo chính sách phiên, không chỉ đổi tên tài khoản trong UI.

### 18.9. Đưa exception kỹ thuật trực tiếp vào Compose

Thông báo `SQLException` hoặc URL nội bộ không nên hiển thị cho người học. Dùng mã lỗi UI phù hợp, log kỹ thuật an toàn ở tầng xử lý và cung cấp thông điệp có thể hành động.

### 18.10. Phát one-off event bằng một trường Boolean không tiêu thụ

Một `showSnackbar = true` giữ mãi có thể làm snackbar xuất hiện lại khi Activity được tạo lại. Quy định rõ hiệu ứng một lần hoặc state đang chờ xác nhận.

### 18.11. Tái thực hiện thao tác mạng trong thân Composable

Composable có thể chạy lại nhiều lần. Đặt tải dữ liệu trong ViewModel/repository, sử dụng Flow và callback; đừng gọi API chỉ vì Compose render state.

### 18.12. Định dạng chuỗi UI trong domain model

Tránh để repository phát `"Có 3 ghi chú"` như dữ liệu nghiệp vụ. Phát số lượng và để Compose chọn `stringResource()`/`pluralStringResource()` theo locale.

## 19. Kiểm thử UiState như một hợp đồng

Nếu chỉ kiểm tra màn hình có `CircularProgressIndicator`, ta chưa biết logic đã xử lý đúng tất cả chuyển trạng thái. Nên kiểm thử **trình tự** dữ liệu và các invariant.

### 19.1. Ma trận kiểm thử

| Kịch bản | Đầu vào | Kỳ vọng |
|---|---|---|
| Chưa có phiên | `SignedOut` | Màn hình đăng nhập; không có ghi chú cá nhân |
| Đăng nhập và chưa có dữ liệu | Tài khoản A, Flow chưa phát | `Loading` |
| Room phát danh sách rỗng | A có 0 ghi chú | `Ready`, total=0, empty state đúng |
| Có 5 ghi chú, lọc còn 0 | Room A có 5, query không khớp | `Ready`, total=5, visible=0 |
| Lọc thay đổi | Filter đổi mà Room không đổi | Danh sách hiện lại theo filter mới |
| Room phát cập nhật | Thêm/sửa/xóa một ghi chú | `Ready` tính lại số lượng và item |
| Tải lỗi trước khi có nội dung | DAO phát exception | `LoadFailed`, không hiển thị danh sách giả |
| Refresh HTTP lỗi sau khi đã có nội dung | Đã có snapshot Room | Nội dung vẫn thấy, trạng thái refresh báo lỗi |
| Đồng bộ khi offline | Có pendingSync | `Ready` có pending, không coi là lưu thất bại |
| Worker đồng bộ xong | pendingCount giảm | UiState cập nhật từ Room |
| Đăng xuất | A → SignedOut | Không còn hiển thị dữ liệu A |
| Đổi tài khoản | A → B khi A còn tải | Chỉ hiển thị dữ liệu của B khi Ready(B) |
| Hủy yêu cầu cũ | A có kết quả muộn sau khi đổi B | Kết quả cũ không ghi đè |
| Cấu hình thay đổi | Xoay hoặc thay kích thước cửa sổ | Filter nhỏ khôi phục theo chính sách; Room tải lại đúng |
| Locale thay đổi | Việt → Anh | Dữ liệu không đổi; văn bản UI đổi |
| Font scale lớn | Cỡ chữ lớn | Loading/empty/error vẫn đọc được |

### 19.2. Unit test hàm chuyển đổi state

Một hàm thuần `toReadyState()` dễ test mà không cần khởi động Activity:

~~~kotlin
@Test
fun filterCanBeEmptyWhileSourceIsNotEmpty() {
    val notes = listOf(
        NoteRow(
            id = 1L,
            title = "Kotlin",
            isPinned = true,
            pendingSync = true
        ),
        NoteRow(
            id = 2L,
            title = "Room",
            isPinned = false,
            pendingSync = false
        )
    )

    val state = toReadyState(
        ownerId = "A",
        allNotes = notes,
        filter = NotesFilter(query = "Compose")
    )

    assertEquals(2, state.totalCount)
    assertTrue(state.visibleNotes.isEmpty())
    assertEquals(1, state.pendingSyncCount)
    assertEquals("A", state.ownerId)
}
~~~

Cần import JUnit và các assertion tương ứng. Test xác nhận: filter rỗng **không có nghĩa** nguồn không có dữ liệu; số pending phải phản ánh source.

### 19.3. Test Flow với fake repository

Có thể tạo fake `AccountRepository` phát `MutableStateFlow<AccountSession>` và fake `NotesRepository` lưu một `MutableStateFlow<List<NoteRow>>` cho từng userId. Trình tự:

~~~text
1. Session = SignedIn("A"), Room A = [A1, A2]
2. UI nhận Ready(ownerId="A", total=2)
3. Filter.query = "Kotlin"
4. UI tính lại danh sách từ hai ghi chú A
5. Session = SignedOut
6. UI chuyển SignedOut, không hiện A
7. Session = SignedIn("B"), Room B = [B1]
8. Room A lại phát [A1, A2, A3]
9. UI Ready phải thuộc B, không có A3
~~~

Dùng `kotlinx-coroutines-test` với `runTest` và test dispatcher để điều khiển lịch chạy. Có thể dùng thư viện kiểm thử Flow như Turbine để quan sát những phát xạ quan trọng.

**Lưu ý quan trọng:** với `stateIn(SharingStarted.WhileSubscribed(...))`, upstream có thể chưa chạy nếu không có collector. Test chỉ đọc `uiState.value` trước khi bắt đầu thu thập có thể thấy giá trị `Loading` mặc định. Phải thiết lập collector hoạt động hoặc điều chỉnh chiến lược test phù hợp.

Do StateFlow có thể gộp các giá trị phát nhanh, đừng buộc test khẳng định mọi pha trung gian sẽ được collector nhận đủ nếu đó không phải hợp đồng sản phẩm. Hãy kiểm tra trạng thái cuối và những chuyển đổi cần được bảo đảm.

### 19.4. Compose UI test cho từng nhánh

Vì `NotesScreen()` nhận UiState thuần, có thể truyền trực tiếp:

~~~kotlin
composeRule.setContent {
    NotesScreen(
        state = NotesUiState.SignedOut,
        onQueryChanged = {},
        onPinnedOnlyChanged = {}
    )
}

composeRule.onNodeWithText(
    "Đăng nhập để xem ghi chú"
).assertExists()
~~~

Cần các import Compose Test tương ứng và cách tạo `composeRule`. Tiếp tục viết test cho `Loading`, `LoadFailed`, `Ready(empty)`, `Ready(filtered-empty)` và `Ready(with-data)`.

Dùng resource thay cho hard-code trong dự án thật có thể khiến assertion theo văn bản phụ thuộc locale; chọn locale test xác định hoặc so sánh theo resource tương ứng.

## 20. Hiệu năng và tác vụ dài trên Android

Một UiState đầy đủ không nhất thiết phải đưa tất cả dữ liệu vào một object cực lớn.

### 20.1. Danh sách lớn và Paging 3

Nếu người học có hàng chục nghìn ghi chú, giữ toàn bộ trong `List<NoteRow>` có thể tốn RAM. Khi đó nên cân nhắc Paging 3 với `PagingData` và `collectAsLazyPagingItems()`, đồng thời thiết kế trạng thái tải riêng của Paging.

Một kiến trúc Paging có thể vẫn có **UiState** cho bộ lọc, quyền truy cập và các thành phần ngoài danh sách. Không cần cố ép toàn bộ paging load states vào cùng một sealed type khổng lồ; hãy thống nhất hợp đồng trình bày và tránh hiển thị hai loại loading mâu thuẫn.

### 20.2. Chuyển xử lý nặng khỏi Main

Room suspend DAO đã hỗ trợ cơ chế thực thi bất đồng bộ phù hợp. Nhưng một phép lọc/sắp xếp cực lớn trong `combine` vẫn có thể tiêu tốn CPU trên context đang thu thập. Khi đo thấy chậm, đưa việc xử lý CPU nặng sang `Dispatchers.Default` bằng cách chuyển Flow upstream phù hợp hoặc chuyển việc tính toán sang hàm suspend main-safe.

Đừng bọc máy móc mọi Room Flow bằng `withContext(Dispatchers.IO)`. Hãy phân biệt blocking I/O, API suspend có cơ chế async và CPU-bound computation.

### 20.3. Tránh UiState cập nhật theo từng frame không cần thiết

Animation và việc cuộn danh sách có state riêng ở Compose. Không phải vị trí cuộn từng pixel đều cần đi qua ViewModel/StateFlow nếu chỉ là state trình bày cục bộ. Ưu tiên `rememberLazyListState()` và các API Compose phù hợp. ViewModel quản lý những lựa chọn có ý nghĩa nghiệp vụ hoặc cần phối hợp nhiều thành phần.

### 20.4. Đo trạng thái chứ không chỉ đo số lần recomposition

Khi tối ưu, kiểm tra bằng Android Studio Profiler, Layout Inspector và các phép đo phù hợp:

- Có bao nhiêu query Room thực sự chạy?
- Có collector Flow trùng lặp không?
- Có phép lọc lớn chạy mỗi lần người học gõ?
- Có dữ liệu cũ của tài khoản trước tồn tại quá lâu?
- UiState chứa bản sao dữ liệu lớn không cần thiết?
- Animation bị kích hoạt lại do UI state thay đổi không liên quan?

Một UiState rõ ràng giúp nhìn ra nguyên nhân, nhưng chưa tự đảm bảo hiệu năng nếu nguồn dữ liệu hoặc xử lý quá nặng.

## 21. Bài thực hành: xây dựng UiState của màn “Ghi chú của tôi”

**Bối cảnh giả định:** bạn đang xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Người học đăng nhập để xem ghi chú. Ghi chú được lưu trong Room để sử dụng offline; WorkManager đồng bộ khi đủ điều kiện mạng. Màn hình có ô tìm kiếm, công tắc chỉ ghi chú ghim và nút làm mới dữ liệu. Người học có thể đổi tài khoản khi màn hình đang mở.

Một ghi chú có:

~~~kotlin
data class NoteRow(
    val id: Long,
    val title: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)
~~~

**Yêu cầu thực hành:**

1. Liệt kê các pha màn hình cần có, nêu rõ `SignedOut`, tải ban đầu, tải lỗi và đã có dữ liệu.
2. Định nghĩa `NotesUiState` bằng sealed type cho các pha loại trừ nhau.
3. Thiết kế `Ready` chứa `ownerId`, danh sách hiển thị, số ghi chú gốc, bộ lọc và số pendingSync.
4. Bổ sung trạng thái làm mới độc lập với việc đã có dữ liệu để người học vẫn đọc được ghi chú cũ.
5. Viết hàm lọc thuần, kiểm tra từ khóa và điều kiện ghim.
6. Dùng `flatMapLatest` để chuyển nguồn Room theo tài khoản; cho biết phải làm gì nếu người A đăng xuất trong khi query cũ còn chạy.
7. Dùng `combine` và `stateIn` đưa kết quả về `StateFlow<NotesUiState>`.
8. Xây dựng Compose UI đủ các nhánh và hai loại empty.
9. Phân biệt “Room đã lưu, WorkManager đang gửi” với “đang tải dữ liệu lần đầu”.
10. Thiết kế các callback người dùng, gồm `onQueryChanged()`, `onPinnedOnlyChanged()`, `onRefresh()` và `onNoteClicked(id)`.
11. Giải thích state nào thuộc `SavedStateHandle`, state nào nằm trong Room và công việc nào thuộc WorkManager.
12. Viết ít nhất sáu ca kiểm thử gồm đăng xuất, đổi tài khoản, filter rỗng, refresh lỗi, offline và pendingSync giảm sau đồng bộ.

### Tự đối chiếu

Một mô hình hợp lệ có hình dạng:

~~~kotlin
sealed interface NotesUiState {
    object Loading : NotesUiState
    object SignedOut : NotesUiState
    data class LoadFailed(val reason: LoadFailure) : NotesUiState

    data class Ready(
        val ownerId: String,
        val visibleNotes: List<NoteRow>,
        val totalCount: Int,
        val filter: NotesFilter,
        val pendingSyncCount: Int,
        val refreshStatus: RefreshStatus = RefreshStatus.IDLE
    ) : NotesUiState
}
~~~

Trong `Ready`, khi `visibleNotes.isEmpty()` và `totalCount > 0`, **đây là kết quả bộ lọc không khớp**, không phải người dùng chưa từng tạo ghi chú.

Các chuyển đổi hợp lệ:

~~~text
SignedOut
  -> Loading(A) khi đăng nhập A
  -> Ready(A) khi Room A trả snapshot
Ready(A)
  -> Ready(A, refresh=REFRESHING) khi làm mới
  -> Ready(A, refresh=FAILED) nếu server lỗi nhưng Room còn dữ liệu
Ready(A)
  -> SignedOut khi người A đăng xuất
SignedOut
  -> Loading(B) khi đăng nhập B
  -> Ready(B) khi Room B trả snapshot
~~~

Sơ đồ trên là **mô tả khái niệm**, không phải các constructor Kotlin đầy đủ; `Loading(A)` nghĩa là đang tải dữ liệu của A nếu mô hình của bạn có owner trong trạng thái Loading.

Một lời giải tốt không cần đúng y hệt tên class, nhưng phải giữ được invariant: không hiển thị dữ liệu sai tài khoản, không báo empty khi đang tải, không biến sync thành loading toàn màn hình và không dùng danh sách đã lọc để tính tổng ghi chú của tài khoản.

### Câu hỏi mở rộng

Người học có 100.000 ghi chú, vừa đổi bộ lọc vừa đăng xuất trong khi WorkManager đang đồng bộ tài khoản cũ. Thiết kế ban đầu dùng `List<NoteRow>` còn phù hợp không? Bạn sẽ đưa phần tìm kiếm vào Room/Paging, phân tách trạng thái đồng bộ theo `ownerId` và bảo vệ cached UiState ra sao? Khi truy vấn A trả kết quả muộn, kết quả đó có được phép thay thế màn `Ready(B)` không, và tại sao?

## 22. Checklist rà soát khi triển khai

- [ ] UiState có thể mô tả đầy đủ các màn hình hợp lệ của tính năng.
- [ ] Các pha loại trừ nhau được biểu diễn bằng sealed type hoặc cấu trúc tương đương có invariant rõ.
- [ ] Các chiều độc lập như filter, refresh và sync không bị ép thành một state machine khổng lồ.
- [ ] `Loading` lần đầu khác làm mới trong khi nội dung đã sẵn sàng.
- [ ] Empty state của nguồn khác empty state do bộ lọc.
- [ ] `SignedOut` và đổi tài khoản không để lộ snapshot của người dùng trước.
- [ ] UiState chỉ giữ dữ liệu trình bày, không chứa DAO, Context, HTTP client hoặc WorkManager.
- [ ] ViewModel phát `StateFlow` chỉ đọc; UI gửi callback và không tự sửa state tùy ý.
- [ ] Dữ liệu quan trọng nằm trong Room, tham số UI nhỏ có thể dùng SavedStateHandle.
- [ ] WorkManager đồng bộ nền; UI không coi sync pending là mất dữ liệu cục bộ.
- [ ] Coroutine cancellation được truyền tiếp; yêu cầu cũ không ghi đè dữ liệu mới.
- [ ] Danh sách dùng stable key, không lẫn item sau khi sắp xếp/đổi bộ lọc.
- [ ] One-off effect có cơ chế xử lý riêng, không phát lặp do recomposition.
- [ ] Error state có thông điệp và hành động đúng; không lộ exception kỹ thuật.
- [ ] Đã kiểm thử cả pha loading, ready, empty, error, offline và thay đổi phiên.
- [ ] Đã kiểm tra accessibility, locale, font scale và hiệu năng trên thiết bị đại diện.

## 23. Tài liệu tham khảo

- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): mô hình UI state, sự kiện và luồng dữ liệu một chiều.
- [Android Developers — UI events](https://developer.android.com/topic/architecture/ui-layer/events): sự kiện người dùng và cách chúng tác động đến trạng thái.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): phạm vi, trách nhiệm và vòng đời ViewModel.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): luồng trạng thái và chia sẻ dữ liệu.
- [Android Developers — Collect Flow in Compose](https://developer.android.com/develop/ui/compose/state#collectAsStateWithLifecycle): quan sát StateFlow theo lifecycle.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): UiState, SavedStateHandle và lưu trữ bền vững.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): quan sát dữ liệu cục bộ và DAO.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc đồng bộ nền.
- [Android Developers — Paging](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): dữ liệu lớn và phân trang.
- [Kotlin — Sealed classes and interfaces](https://kotlinlang.org/docs/sealed-classes.html): biểu diễn các khả năng loại trừ nhau.
- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html): Flow, combine, cancellation và toán tử kết hợp.

**Ghi nhớ:** UiState là **hợp đồng về những gì một màn hình có thể hiển thị**. Dùng sealed type để diễn đạt các pha loại trừ nhau như `Loading`, `SignedOut`, `LoadFailed` và `Ready`; dùng các thuộc tính có kiểu rõ ràng để diễn đạt những trạng thái có thể cùng tồn tại như bộ lọc, làm mới và đồng bộ nền. Giữ ViewModel làm nơi kết hợp dữ liệu, Room làm nguồn sự thật cục bộ, WorkManager quản lý công việc bền vững và Compose chỉ vẽ từ `StateFlow<UiState>` cùng các sự kiện do người dùng phát ra.
