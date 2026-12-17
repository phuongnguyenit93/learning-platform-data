# Kết hợp dữ liệu ghi chú, bộ lọc và trạng thái tài khoản

Trong ứng dụng Android học tập, màn hình **Ghi chú của tôi** thường cần hiển thị dữ liệu lưu trong Room, phản hồi ngay khi người học nhập từ khóa hoặc bật bộ lọc và thay đổi theo trạng thái đăng nhập. Ba nguồn thông tin có vòng đời khác nhau: bảng ghi chú có thể thay đổi khi lưu hoặc đồng bộ, bộ lọc có thể đổi sau mỗi thao tác UI, còn phiên đăng nhập có thể chuyển từ người dùng A sang B hoặc sang trạng thái đăng xuất.

Nếu chỉ đọc từng nguồn một lần rồi gọi hàm `refresh()` ở nhiều vị trí, màn hình dễ hiển thị dữ liệu cũ, bỏ lỡ thay đổi hoặc làm lộ ghi chú của tài khoản trước. **Kotlin Flow** cho phép mô tả mối quan hệ giữa các nguồn dữ liệu dưới dạng một luồng trạng thái quan sát được: nguồn thay đổi thì kết quả kết hợp được tính lại và gửi đến UI.

Bài thuộc chương **Flow** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Kiến thức cũng gắn với ViewModel/StateFlow, Room, chế độ ngoại tuyến và WorkManager: giao diện được cập nhật từ dữ liệu cục bộ, trong khi đồng bộ nền có thể diễn ra độc lập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Flow`, `StateFlow` và luồng dữ liệu lạnh/nóng trong tình huống ghi chú.
2. Dùng `combine` để kết hợp dữ liệu ghi chú với bộ lọc và tạo danh sách hiển thị.
3. Giải thích vì sao `combine` khác `zip` khi nguồn phát có tốc độ khác nhau.
4. Dùng `flatMapLatest` để **chuyển sang nguồn ghi chú của tài khoản hiện tại** khi phiên đăng nhập đổi.
5. Đưa kết quả vào `StateFlow` của ViewModel bằng `stateIn` và thu thập trong Compose theo vòng đời.
6. Xử lý loading, danh sách trống, lỗi, tìm kiếm, đăng xuất và các thay đổi đồng bộ từ Room.
7. Nhận diện vấn đề về quyền truy cập, dữ liệu tài khoản cũ, hiệu năng lọc và khả năng hủy công việc.
8. Kiểm thử các chuỗi thay đổi đồng thời mà không phụ thuộc vào việc bấm nút tải lại thủ công.

## 2. Bối cảnh: ba nguồn dữ liệu, một màn hình

Giả sử ứng dụng học tập hỗ trợ nhiều tài khoản trên cùng thiết bị. Người học có thể ghi chú cho bài giảng, ghim ghi chú quan trọng và tìm kiếm theo tiêu đề/nội dung.

| Nguồn | Ví dụ dữ liệu | Khi nào thay đổi? | Vai trò |
|---|---|---|---|
| Ghi chú cục bộ | Danh sách các `Note` từ Room | Tạo/sửa/xóa ghi chú; WorkManager đồng bộ về dữ liệu mới | Cung cấp nội dung |
| Bộ lọc | Từ khóa, chỉ xem ghi chú ghim | Người dùng nhập, xóa từ khóa, bật/tắt công tắc | Quyết định mục nào được hiển thị |
| Tài khoản | Chưa đăng nhập hoặc `SignedIn(userId)` | Đăng nhập, đăng xuất, đổi tài khoản, phiên hết hạn | Xác định chủ sở hữu dữ liệu được phép hiển thị |

Một vài kịch bản cần xử lý đúng:

- Người A đăng nhập, có 12 ghi chú; bật “Chỉ mục ghim” còn 3 ghi chú.
- WorkManager nhận thay đổi từ máy chủ và cập nhật Room; danh sách ghim tự đổi thành 4 mục.
- Người A xóa từ khóa tìm kiếm; giao diện hiện lại các ghi chú phù hợp.
- Người A đăng xuất; màn hình phải bỏ dữ liệu A, ngay cả khi một truy vấn cũ còn đang chạy.
- Người B đăng nhập; chỉ hiển thị ghi chú của B, không dùng nhầm kết quả từ bộ lọc/truy vấn của A.

Một kiến trúc phù hợp:

~~~mermaid
flowchart LR
    Room["Room DAO<br/>Flow danh sách ghi chú theo ownerId"] --> Repository["NotesRepository"]
    Auth["AccountRepository<br/>Flow trạng thái tài khoản"] --> Switch["flatMapLatest<br/>chọn nguồn theo tài khoản"]
    Repository --> Switch
    Filter["MutableStateFlow<br/>bộ lọc"] --> Combine["combine"]
    Switch --> Combine
    Combine --> VM["ViewModel: StateFlow UiState"]
    VM --> UI["Jetpack Compose<br/>collectAsStateWithLifecycle"]
    Worker["WorkManager<br/>đồng bộ nền"] --> Room
~~~

Lưu ý rằng WorkManager thay đổi dữ liệu Room theo quy tắc nghiệp vụ, không trực tiếp ra lệnh cho Compose vẽ lại. Khi DAO phát dữ liệu mới, luồng hợp nhất sẽ tính lại kết quả.

## 3. Hai đặc tính nền tảng của Flow

### 3.1. `Flow<T>` là luồng phát giá trị theo thời gian

Một hàm trả về `List<Note>` cung cấp **một ảnh chụp dữ liệu** tại thời điểm gọi. Một hàm trả về `Flow<List<Note>>` có thể phát nhiều danh sách theo thời gian:

~~~kotlin
interface NotesRepository {
    fun observeNotes(ownerId: String): Flow<List<Note>>
}
~~~

Trong ứng dụng dùng Room, repository thường lấy nguồn từ DAO có `Flow`. Khi nội dung bảng liên quan thay đổi và Room thực hiện truy vấn lại, người thu thập có thể nhận danh sách mới.

Một `Flow` thông thường được tạo bằng `flow { ... }` là **cold flow**: thao tác upstream chỉ bắt đầu khi có collector. Hai collector độc lập có thể kích hoạt hai lần thực thi upstream. `StateFlow` và `SharedFlow` là các luồng **hot**: chúng tồn tại như đối tượng phát và có thể được nhiều collector theo dõi.

Đừng coi mọi Flow đều tự động có dữ liệu mới khi bảng thay đổi. Điều đó phụ thuộc nguồn: Room DAO `Flow` hỗ trợ quan sát truy vấn; một `flow { emit(file.readText()) }` đơn giản chỉ phát một lần khi được thu thập.

### 3.2. `StateFlow` phù hợp cho lựa chọn lọc hiện tại

Bộ lọc là một **trạng thái tại thời điểm hiện tại**. Ta cần biết từ khóa và lựa chọn ghim mới nhất ngay cả khi UI bắt đầu thu thập sau đó.

~~~kotlin
data class NotesFilter(
    val query: String = "",
    val pinnedOnly: Boolean = false
)

private val filterState = MutableStateFlow(NotesFilter())
~~~

Mỗi lần cập nhật `filterState.value`, người thu thập có thể nhận trạng thái mới. `StateFlow` giữ giá trị gần nhất và không phát liên tiếp các giá trị được coi bằng nhau theo `equals`. Đây là lựa chọn tự nhiên cho các control như ô tìm kiếm và công tắc bộ lọc.

`StateFlow` có tính chất **conflation**: người nhận chậm có thể bỏ qua các giá trị trung gian và chỉ thấy giá trị mới nhất. Điều này phù hợp với trạng thái UI; nếu bạn cần xử lý từng sự kiện nghiệp vụ riêng biệt (mỗi lần người dùng nhấn “Gửi”), đừng tự động thay chúng bằng một Boolean trong StateFlow.

## 4. `combine`: lấy giá trị mới nhất từ nhiều nguồn

Toán tử `combine` rất phù hợp khi kết quả phụ thuộc **đồng thời** vào các giá trị gần nhất của nhiều nguồn:

~~~kotlin
val notesFlow: Flow<List<Note>> = repository.observeNotes(userId)

val visibleNotes: Flow<List<Note>> =
    combine(notesFlow, filterState) { notes, filter ->
        applyNotesFilter(notes, filter)
    }
~~~

Khi bắt đầu thu thập, `combine` chờ các nguồn cung cấp giá trị ban đầu. Sau đó, mỗi lần một nguồn phát giá trị mới, phép kết hợp chạy với **giá trị mới nhất** đã nhận từ nguồn còn lại.

Giả sử truy vấn Room cung cấp các danh sách và người dùng thay đổi bộ lọc:

| Thời điểm | Room phát | Bộ lọc phát | Kết quả `combine` |
|---|---|---|---|
| T0 | 5 ghi chú | `query=""`, không chỉ ghim | 5 ghi chú |
| T1 | Chưa thay đổi | `query="Room"` | Danh sách khớp từ “Room” |
| T2 | Có thêm ghi chú mới | Chưa thay đổi | Lọc lại trên danh sách mới nhất |
| T3 | Chưa thay đổi | `pinnedOnly=true` | Chỉ các ghi chú ghim khớp từ khóa |

Không cần gọi `repository.loadAgain()` chỉ vì bộ lọc thay đổi nếu toàn bộ tập dữ liệu đang dùng đã có trong bộ nhớ và được quan sát.

### 4.1. So sánh `combine` với `zip`

`zip` ghép **phần tử thứ nhất** của nguồn A với **phần tử thứ nhất** của nguồn B, rồi phần tử thứ hai với phần tử thứ hai, v.v. Nó phù hợp với các tình huống cần ghép cặp từng phát xạ theo thứ tự.

`combine` lại lấy các **giá trị gần nhất**. Với dữ liệu ghi chú và bộ lọc, hai nguồn phát không đồng nhịp: người dùng có thể gõ năm ký tự trong khi bảng Room không thay đổi. Nếu dùng `zip`, bộ lọc có thể phải chờ một phát xạ Room mới để ghép tiếp. Vì vậy `combine` là lựa chọn đúng cho màn hình phản ứng theo trạng thái.

### 4.2. `combine` ba nguồn có thể dùng trực tiếp, nhưng cần hiểu rủi ro

Về cú pháp, có thể viết:

~~~kotlin
combine(
    notesFlow,
    filterState,
    accountState
) { notes, filter, account ->
    // Tạo dữ liệu hiển thị từ ba giá trị mới nhất.
}
~~~

Cú pháp này hữu ích khi cả ba nguồn đã được giới hạn phạm vi đúng. Nhưng nếu `notesFlow` hiện đang chứa dữ liệu người A, còn `accountState` vừa chuyển sang người B, một phép `combine` độc lập có thể tạm nhìn thấy tổ hợp **tài khoản B + ghi chú A**.

Không nên chữa tình huống này chỉ bằng việc ẩn giao diện khi kiểm tra một vài điều kiện ở Composable. Nên **gắn nguồn ghi chú với tài khoản** ngay trong pipeline trước khi kết hợp bộ lọc. Đây là nhiệm vụ của `flatMapLatest`.

## 5. Mô hình dữ liệu ví dụ

Ta dùng một mô hình vừa đủ cho phần thực hành:

~~~kotlin
data class Note(
    val id: Long,
    val ownerId: String,
    val title: String,
    val body: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

data class NotesFilter(
    val query: String = "",
    val pinnedOnly: Boolean = false
)

sealed interface AccountState {
    object SignedOut : AccountState

    data class SignedIn(
        val userId: String
    ) : AccountState
}
~~~

`ownerId` là danh tính chủ sở hữu dùng để giới hạn truy vấn. `pendingSync` cho biết ghi chú đã được lưu cục bộ nhưng đang chờ đồng bộ; nó không phải trạng thái đăng nhập.

Trong hệ thống thực tế, không dùng một tham số `ownerId` do client tự gửi làm cơ chế phân quyền duy nhất. API máy chủ phải kiểm tra quyền với token/session đã xác thực. Việc tách dữ liệu cục bộ giữa các tài khoản cũng cần quy tắc bảo vệ dữ liệu, dọn cache và đăng xuất phù hợp với yêu cầu sản phẩm.

### 5.1. DAO Room chỉ quan sát chủ sở hữu đang chọn

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val ownerId: String,
    val title: String,
    val body: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE ownerId = :ownerId " +
        "ORDER BY updatedAtMillis DESC"
    )
    fun observeByOwner(ownerId: String): Flow<List<NoteEntity>>
}
~~~

Để đoạn mã chạy trong dự án thật, cần import Room, Flow, khai báo entity trong RoomDatabase và cung cấp NoteDao. `id` ở ví dụ là khóa duy nhất toàn bảng; nếu ID chỉ duy nhất trong từng tài khoản, hãy thiết kế khóa ghép hoặc khóa nội bộ phù hợp để không ghi đè dữ liệu giữa người A và B.

Repository có thể chuyển entity thành mô hình domain:

~~~kotlin
class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeNotes(
        ownerId: String
    ): Flow<List<Note>> =
        dao.observeByOwner(ownerId).map { entities ->
            entities.map { entity ->
                Note(
                    id = entity.id,
                    ownerId = entity.ownerId,
                    title = entity.title,
                    body = entity.body,
                    isPinned = entity.isPinned,
                    updatedAtMillis = entity.updatedAtMillis,
                    pendingSync = entity.pendingSync
                )
            }
        }
}
~~~

Với `@Query` trả về `Flow`, Room đã có cơ chế thực thi truy vấn và quan sát bảng. Không bắt buộc bọc toàn bộ `dao.observeByOwner()` bằng `withContext(Dispatchers.IO)` chỉ vì nó liên quan database. Nếu phép biến đổi sau truy vấn đủ nặng, có thể cân nhắc `flowOn(Dispatchers.Default)` cho upstream thích hợp sau khi đo hiệu năng.

### 5.2. Tách nguồn trạng thái phiên đăng nhập

~~~kotlin
interface AccountRepository {
    val accountState: Flow<AccountState>
}
~~~

Hợp đồng này cho phép ViewModel quan sát thay đổi tài khoản. Một triển khai có thể dựa trên phiên đăng nhập được quản lý ở tầng xác thực, nhưng không nên tự dựng `AccountState.SignedIn` chỉ từ việc tìm thấy bản ghi trong Room: dữ liệu cục bộ tồn tại **không chứng minh phiên đăng nhập còn hợp lệ**.

## 6. Viết hàm lọc thuần trước khi ghép luồng

Hàm lọc nên nhận dữ liệu và cấu hình lọc, trả về kết quả mà không tự gọi Room hoặc cập nhật UI:

~~~kotlin
fun applyNotesFilter(
    notes: List<Note>,
    filter: NotesFilter
): List<Note> {
    val term = filter.query.trim()

    return notes
        .asSequence()
        .filter { note ->
            !filter.pinnedOnly || note.isPinned
        }
        .filter { note ->
            term.isEmpty() ||
                note.title.contains(term, ignoreCase = true) ||
                note.body.contains(term, ignoreCase = true)
        }
        .toList()
}
~~~

Hàm trên:

- Duy trì thứ tự do Room trả về vì không gọi `sortedBy()` sau lọc.
- Dùng phép so khớp không phân biệt chữ hoa/chữ thường theo cơ chế `String.contains(ignoreCase=true)` của Kotlin.
- Coi từ khóa trắng sau `trim()` là “không lọc”.
- Áp dụng điều kiện ghim và từ khóa đồng thời.
- Không chỉnh sửa danh sách nguồn.

Cách so khớp này **không phải tìm kiếm tiếng Việt bỏ dấu**. Nếu sản phẩm muốn “lap trinh” khớp “lập trình”, cần chính sách chuẩn hóa dấu hoặc công cụ tìm kiếm riêng và test với dữ liệu đa ngôn ngữ.

### 6.1. Vì sao tách hàm thuần có ích?

Hàm thuần dễ kiểm thử với dữ liệu cố định mà không phải tạo Room, ViewModel hoặc coroutine. Nó cũng phân tách trách nhiệm: `combine` điều phối nguồn, `applyNotesFilter` thực thi quy tắc lọc.

Đối với vài chục hoặc vài trăm ghi chú, cách lọc tại bộ nhớ có thể đủ nhanh. Với hàng chục nghìn mục, mỗi lần gõ đều lọc toàn bộ danh sách có thể gây tải CPU và tăng sử dụng bộ nhớ; phần 12 trình bày cách chuyển bộ lọc xuống Room.

## 7. Chuyển nguồn ghi chú khi tài khoản thay đổi bằng `flatMapLatest`

`flatMapLatest` nhận mỗi giá trị từ luồng ngoài rồi tạo một luồng mới tương ứng. Khi giá trị ngoài đổi, nó **hủy việc thu thập luồng trước** và chuyển sang luồng mới.

Với trạng thái tài khoản:

~~~kotlin
val notesForActiveAccount: Flow<List<Note>> =
    accountRepository.accountState
        .distinctUntilChanged()
        .flatMapLatest { account ->
            when (account) {
                AccountState.SignedOut ->
                    flowOf(emptyList())

                is AccountState.SignedIn ->
                    notesRepository.observeNotes(account.userId)
            }
        }
~~~

Khi người A đăng xuất, nhánh `SignedOut` phát danh sách rỗng. Khi người B đăng nhập, luồng ghi chú theo `ownerId = B` được thu thập. Mã dùng `flatMapLatest` thay vì giữ mã chủ sở hữu trong biến mutable rồi hy vọng DAO sẽ tự hiểu thay đổi.

**Giới hạn cần hiểu:** hủy thu thập Flow cũ không bảo đảm chấm dứt tức thì mọi thao tác I/O chặn nằm bên trong nó. Những API blocking tự viết vẫn phải có cơ chế cancellation/timeout phù hợp. Với Room Flow thông thường, collector cũ được hủy theo cơ chế coroutine và nguồn mới được thu thập.

### 7.1. Vì sao không dùng `map` cho nguồn Flow bên trong?

Ví dụ:

~~~kotlin
val wrongShape: Flow<Flow<List<Note>>> =
    accountRepository.accountState.map { account ->
        when (account) {
            AccountState.SignedOut -> flowOf(emptyList())
            is AccountState.SignedIn ->
                notesRepository.observeNotes(account.userId)
        }
    }
~~~

`map` chỉ biến một giá trị tài khoản thành **một Flow khác** nên kết quả là `Flow<Flow<List<Note>>>`. Nó không tự thu thập các luồng con để phát danh sách.

`flatMapLatest` thực hiện việc chuyển giữa các nguồn phát theo giá trị tài khoản mới. Nếu cần xử lý lần lượt tất cả nguồn con đến khi hoàn tất, `flatMapConcat` có semantics khác; nếu cần đồng thời thu thập nhiều nguồn con, `flatMapMerge` có semantics khác. Với phiên đăng nhập loại trừ nhau, **latest** thường là lựa chọn đúng.

### 7.2. Tránh trạng thái dữ liệu cũ ngay khi chuyển phiên

Nếu nguồn Room của tài khoản B chưa phát danh sách đầu tiên, UI có thể tạm giữ giá trị trước đó do StateFlow ở tầng trình bày vẫn còn nhớ snapshot gần nhất. Để làm rõ trạng thái chuyển phiên, hãy phát `Loading(ownerId)` ở đầu mỗi nhánh mới, thay vì đợi danh sách mới mới tạo state:

~~~kotlin
sealed interface NotesSource {
    object SignedOut : NotesSource

    data class Loading(val ownerId: String) : NotesSource

    data class Ready(
        val ownerId: String,
        val notes: List<Note>
    ) : NotesSource

    data class Failed(val ownerId: String) : NotesSource
}
~~~

Từ đây, giao diện có thể xử lý “đang tải dữ liệu của B” riêng với “đã có ghi chú của A”. Khi yêu cầu cách ly phiên nghiêm ngặt, lớp điều phối đăng nhập còn phải **vô hiệu hóa ngay nội dung của phiên cũ khi phiên thay đổi**, không chỉ chờ vòng thu thập Flow và recomposition. Cần đảm bảo UI, cache và cơ sở dữ liệu tuân thủ cùng chính sách bảo vệ dữ liệu.

## 8. Pipeline kết hợp hoàn chỉnh trong ViewModel

Dưới đây là phiên bản đủ ý nghĩa cho một màn hình ghi chú: phiên đăng nhập xác định nguồn Room; dữ liệu nguồn kết hợp với bộ lọc; kết quả trở thành `StateFlow` dùng cho Compose.

Để đơn giản hóa, ví dụ giả định các kiểu `Note`, `NotesFilter`, `AccountState`, `NotesRepository` và `AccountRepository` đã được khai báo như các mục trước.

### 8.1. Các trạng thái UI

~~~kotlin
sealed interface NotesUiState {
    object Loading : NotesUiState
    object SignedOut : NotesUiState

    data class Content(
        val notes: List<Note>,
        val totalCount: Int,
        val filter: NotesFilter
    ) : NotesUiState

    object Error : NotesUiState
}
~~~

Trong ví dụ, `Content(notes = emptyList())` là trạng thái hợp lệ: có thể người dùng chưa có ghi chú hoặc bộ lọc không tìm thấy mục nào. `totalCount` cho phép phân biệt hai trường hợp này ở tầng trình bày.

### 8.2. ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update

class NotesViewModel(
    private val notesRepository: NotesRepository,
    accountRepository: AccountRepository
) : ViewModel() {

    private val _filter = MutableStateFlow(NotesFilter())
    val filter: StateFlow<NotesFilter> = _filter.asStateFlow()

    private val activeNotes: Flow<NotesSource> =
        accountRepository.accountState
            .distinctUntilChanged()
            .flatMapLatest { account ->
                when (account) {
                    AccountState.SignedOut ->
                        flowOf(NotesSource.SignedOut)

                    is AccountState.SignedIn ->
                        notesRepository.observeNotes(account.userId)
                            .map<List<Note>, NotesSource> { notes ->
                                NotesSource.Ready(
                                    ownerId = account.userId,
                                    notes = notes
                                )
                            }
                            .onStart {
                                emit(NotesSource.Loading(account.userId))
                            }
                            .catch { error ->
                                if (error is CancellationException) {
                                    throw error
                                }
                                emit(NotesSource.Failed(account.userId))
                            }
                }
            }

    val uiState: StateFlow<NotesUiState> =
        combine(activeNotes, _filter) { source, currentFilter ->
            when (source) {
                NotesSource.SignedOut ->
                    NotesUiState.SignedOut

                is NotesSource.Loading ->
                    NotesUiState.Loading

                is NotesSource.Failed ->
                    NotesUiState.Error

                is NotesSource.Ready ->
                    NotesUiState.Content(
                        notes = applyNotesFilter(
                            source.notes,
                            currentFilter
                        ),
                        totalCount = source.notes.size,
                        filter = currentFilter
                    )
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState.Loading
        )

    fun onQueryChanged(value: String) {
        _filter.update { current ->
            current.copy(query = value)
        }
    }

    fun onPinnedOnlyChanged(enabled: Boolean) {
        _filter.update { current ->
            current.copy(pinnedOnly = enabled)
        }
    }

    fun clearFilter() {
        _filter.value = NotesFilter()
    }
}
~~~

Giải thích các bước:

1. `accountRepository.accountState` phát phiên đăng nhập hiện tại.
2. `distinctUntilChanged()` tránh dựng lại nguồn khi trạng thái tài khoản liên tiếp bằng nhau theo `equals`.
3. `flatMapLatest` chọn đúng Flow Room theo `userId` hoặc phát `SignedOut`.
4. `onStart` báo đang tải mỗi khi bắt đầu theo dõi tài khoản mới.
5. `catch` chuyển lỗi nguồn ghi chú thành nhánh lỗi; vẫn cho phép coroutine cancellation lan truyền.
6. `combine` lấy snapshot nguồn và bộ lọc mới nhất.
7. `stateIn` chia sẻ kết quả trong ViewModel dưới dạng StateFlow có giá trị hiện tại.
8. Hai callback `onQueryChanged` và `onPinnedOnlyChanged` chỉ thay bộ lọc, không trực tiếp gọi Room.

**Lưu ý về phiên bản thư viện:** `flatMapLatest` có thể cần opt-in với `ExperimentalCoroutinesApi` ở một số phiên bản kotlinx.coroutines. Hãy dùng phiên bản thư viện phù hợp và khai báo `@OptIn(ExperimentalCoroutinesApi::class)` tại phạm vi cần thiết nếu compiler yêu cầu.

### 8.3. Vì sao `SharingStarted.WhileSubscribed(5_000)`?

`stateIn` chuyển Flow lạnh thành StateFlow chia sẻ. Với `WhileSubscribed(5_000)`, upstream tiếp tục trong một khoảng ngắn sau khi collector cuối cùng ngừng theo dõi; điều này giúp giảm khởi động lại ngay lập tức khi màn hình thay đổi lifecycle trong thời gian ngắn.

Con số 5.000 là ví dụ về **thời gian dừng chia sẻ tính bằng mili giây**, không phải timeout của truy vấn Room hoặc phiên đăng nhập. Cấu hình khởi động `Lazily`, `Eagerly` hay `WhileSubscribed` phụ thuộc vào vòng đời và chi phí nguồn.

StateFlow vẫn giữ giá trị gần nhất khi upstream không hoạt động, nên nếu dữ liệu có yêu cầu riêng tư cao, không được mặc định “không có collector thì thông tin đã biến mất”. Cần chính sách phiên đăng nhập và xoá cache đúng tầng.

### 8.4. Hai đường dẫn tài khoản không tạo hai luồng nội dung song song

Trong ViewModel này, bộ lọc không trực tiếp chọn tài khoản. Nguồn ghi chú đi từ `activeNotes` đã được xác định owner. Vì vậy việc gõ từ khóa không thể tự động thay `ownerId` hoặc kích hoạt truy vấn tài khoản khác.

Tuy nhiên, kiến trúc UI **không thay thế kiểm tra phân quyền** ở phía máy chủ. Nếu API nhận `ownerId`, backend phải xác thực chủ sở hữu thực sự của yêu cầu.

## 9. Kết nối với Jetpack Compose

Composable có thể thu thập StateFlow của ViewModel bằng `collectAsStateWithLifecycle()` từ AndroidX lifecycle-compose:

~~~kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onQueryChange = viewModel::onQueryChanged,
        onPinnedOnlyChange = viewModel::onPinnedOnlyChanged
    )
}
~~~

`NotesRoute` nhận ViewModel được cung cấp bởi hệ thống tạo ViewModel/DI của ứng dụng. Không tự khởi tạo ViewModel mới trong mỗi lần recomposition.

### 9.1. Màn hình thuần trạng thái

~~~kotlin
@Composable
fun NotesScreen(
    state: NotesUiState,
    onQueryChange: (String) -> Unit,
    onPinnedOnlyChange: (Boolean) -> Unit
) {
    when (state) {
        NotesUiState.Loading -> {
            CircularProgressIndicator()
        }

        NotesUiState.SignedOut -> {
            Text("Đăng nhập để xem ghi chú của bạn")
        }

        NotesUiState.Error -> {
            Text("Chưa tải được ghi chú. Hãy thử lại.")
        }

        is NotesUiState.Content -> {
            Column {
                OutlinedTextField(
                    value = state.filter.query,
                    onValueChange = onQueryChange,
                    label = { Text("Tìm ghi chú") },
                    modifier = Modifier.fillMaxWidth()
                )

                Row {
                    Text("Chỉ ghi chú ghim")
                    Switch(
                        checked = state.filter.pinnedOnly,
                        onCheckedChange = onPinnedOnlyChange
                    )
                }

                if (state.notes.isEmpty()) {
                    Text(
                        if (state.totalCount == 0) {
                            "Bạn chưa có ghi chú"
                        } else {
                            "Không có ghi chú phù hợp bộ lọc"
                        }
                    )
                } else {
                    LazyColumn {
                        items(
                            items = state.notes,
                            key = { note -> note.id }
                        ) { note ->
                            Text(note.title)
                        }
                    }
                }
            }
        }
    }
}
~~~

Đoạn UI trên lược bỏ các `import` Compose và giả định khóa `Note.id` duy nhất trong danh sách hiện tại. Trong ứng dụng thực tế, nên đặt chuỗi giao diện trong `strings.xml`, bổ sung accessibility, khoảng cách, trạng thái retry và thiết kế cuộn/bàn phím phù hợp.

Cần đặc biệt kiểm tra cách bố trí: một `LazyColumn` được đặt trong `Column` cùng các control nên nhận phần không gian thích hợp, ví dụ `Modifier.weight(1f)` khi toàn màn hình có ràng buộc chiều cao; ví dụ cố ý chỉ minh họa trạng thái và các callback.

### 9.2. Dữ liệu chạy theo một hướng

~~~mermaid
sequenceDiagram
    participant User as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant Room as Room DAO
    User->>UI: Nhập từ khóa
    UI->>VM: onQueryChanged("Flow")
    VM->>VM: filterState phát giá trị mới
    Room-->>VM: Flow ghi chú mới nhất
    VM->>VM: combine + applyNotesFilter
    VM-->>UI: uiState.Content mới
    UI-->>User: Danh sách đã lọc
~~~

UI không sửa trực tiếp danh sách Room trong Composable. Một thao tác tạo/sửa/xóa ghi chú sẽ đi theo hướng **UI event → ViewModel → repository → Room**, rồi kết quả query từ Room đi ngược về luồng hiển thị.

## 10. Phân biệt ba kiểu trạng thái “không có ghi chú”

Một danh sách rỗng không nói đủ về nguyên nhân. Có ít nhất ba tình huống:

| Tình huống | Nguồn thực tế | Trình bày phù hợp |
|---|---|---|
| Chưa đăng nhập | `AccountState.SignedOut` | Yêu cầu đăng nhập, không hiển thị ghi chú |
| Đăng nhập, Room trả danh sách rỗng | `Ready(ownerId, emptyList())`, tổng = 0 | “Bạn chưa có ghi chú” |
| Room có ghi chú, bộ lọc cho kết quả rỗng | `Ready` có dữ liệu, kết quả lọc rỗng | “Không có ghi chú phù hợp bộ lọc” |
| Chưa nhận dữ liệu đầu tiên | `Loading(ownerId)` | Hiện tiến trình hoặc skeleton |
| Truy vấn thất bại | `Failed(ownerId)` | Hiện lỗi và hành động thử lại |

Sự phân biệt này quan trọng khi sản phẩm hỗ trợ ngoại tuyến. Người học có thể đang offline nhưng vẫn có đầy đủ ghi chú đã lưu trong Room; việc không có mạng **không đồng nghĩa** “không có ghi chú”.

Một thiết kế mở rộng có thể giữ nội dung cũ trong lúc tải lại và cho biết trạng thái làm mới riêng. Nếu cần bảo mật khi đổi tài khoản, **không giữ nội dung của tài khoản cũ như dữ liệu chờ tải**.

## 11. Cập nhật bộ lọc mà không tạo công việc thừa

Một số lưu ý về `MutableStateFlow`:

~~~kotlin
fun onQueryChanged(query: String) {
    _filter.value = _filter.value.copy(query = query)
}
~~~

Cách viết này ngắn, nhưng nếu nhiều tác vụ có thể cập nhật những thuộc tính khác nhau của cùng state, hãy ưu tiên `update { current -> ... }` để phép cập nhật dựa trên giá trị mới nhất một cách nguyên tử:

~~~kotlin
fun onQueryChanged(query: String) {
    _filter.update { it.copy(query = query) }
}

fun onPinnedOnlyChanged(onlyPinned: Boolean) {
    _filter.update { it.copy(pinnedOnly = onlyPinned) }
}
~~~

Đừng tạo một luồng chỉ để gắn trực tiếp vào `TextField` rồi phát truy vấn mạng ở mỗi ký tự, nếu việc truy vấn có chi phí đáng kể. Hãy phân biệt trạng thái nhập **cần cập nhật tức thời** với luồng tác vụ tìm kiếm **có thể được debounce**.

### 11.1. `debounce` nên đặt tại nhánh công việc tìm kiếm

Ví dụ khi chuyển từ lọc bộ nhớ sang truy vấn Room theo từ khóa:

~~~kotlin
val queryForSearch: Flow<String> =
    filterState
        .map { it.query.trim() }
        .debounce(300)
        .distinctUntilChanged()
~~~

Ô nhập vẫn đọc `filterState.value.query` ngay lập tức, còn công việc tìm kiếm nhận từ khóa đã ổn định trong khoảng ngắn. 300 ms chỉ là giá trị ví dụ, nên điều chỉnh theo trải nghiệm thực tế.

**Không đặt debounce lên toàn bộ trạng thái tài khoản** khi cần xử lý đăng xuất tức thời. Nếu kết hợp account và filter rồi debounce toàn bộ, việc bỏ nội dung của tài khoản đã đăng xuất có thể vô tình bị trì hoãn. Cách an toàn hơn là để thay đổi phiên đi qua nhánh chuyển nguồn ngay, còn debounce chỉ áp dụng cho truy vấn tìm kiếm tốn kém.

### 11.2. `distinctUntilChanged` dùng ở đâu?

`StateFlow` đã không phát các giá trị liên tiếp được coi là bằng nhau. Vì vậy gọi `distinctUntilChanged()` trực tiếp lên một `StateFlow` thường không bổ sung hiệu quả đáng kể. Toán tử này vẫn hữu ích sau `map` hoặc trên một Flow bình thường, khi nhiều giá trị khác nhau của nguồn tạo ra cùng tham số truy vấn.

Ví dụ nhiều bộ lọc có thể thay đổi cờ `pinnedOnly`, nhưng kết quả `map { it.query.trim() }` vẫn giữ nguyên từ khóa. `distinctUntilChanged()` sau `map` có thể ngăn thực hiện lại truy vấn theo từ khóa không đổi.

## 12. Hai chiến lược lọc: bộ nhớ hay Room?

Không có một cách phù hợp cho mọi bộ dữ liệu.

### 12.1. Lọc danh sách nhỏ trong bộ nhớ

Pipeline ở mục 8 dùng:

~~~kotlin
combine(activeNotes, filterState) { source, filter ->
    // Áp dụng applyNotesFilter cho danh sách đang giữ.
}
~~~

**Ưu điểm:** dễ hiểu, cập nhật bộ lọc ngay, không tạo truy vấn SQL mới cho mỗi ký tự và dễ unit test. **Nhược điểm:** phải giữ toàn bộ danh sách trong bộ nhớ, lọc lại nhiều lần và có thể chậm khi danh sách quá lớn.

Phù hợp với danh sách ghi chú cá nhân có số lượng vừa phải, khi DAO trả toàn bộ dữ liệu của người dùng trong phạm vi hợp lý.

### 12.2. Đẩy điều kiện lọc xuống truy vấn Room

Với dữ liệu lớn, DAO có thể nhận từ khóa và cờ ghim:

~~~kotlin
@Dao
interface SearchableNoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE ownerId = :ownerId " +
        "AND (:pinnedOnly = 0 OR isPinned = 1) " +
        "AND (title LIKE '%' || :query || '%' " +
        "OR body LIKE '%' || :query || '%') " +
        "ORDER BY updatedAtMillis DESC"
    )
    fun observeFiltered(
        ownerId: String,
        query: String,
        pinnedOnly: Boolean
    ): Flow<List<NoteEntity>>
}
~~~

Room bind tham số theo cơ chế SQL, giúp tránh việc nối trực tiếp nội dung người dùng thành câu lệnh SQL. Tuy nhiên, ký tự `%` và `_` trong `LIKE` là wildcard; nếu yêu cầu khớp đúng chuỗi nhập theo nghĩa literal, cần escape phù hợp. Cách `LIKE '%query%'` cũng có giới hạn hiệu năng trên bảng lớn; có thể cân nhắc chỉ mục và Full-Text Search (FTS) tùy nhu cầu.

Khi truy vấn phụ thuộc cả account và filter, có thể dựng:

~~~kotlin
val source: Flow<NotesSource> =
    accountRepository.accountState.flatMapLatest { account ->
        when (account) {
            AccountState.SignedOut -> flowOf(NotesSource.SignedOut)

            is AccountState.SignedIn ->
                filterState
                    .debounce(300)
                    .distinctUntilChanged()
                    .flatMapLatest { filter ->
                        repository.observeFilteredNotes(
                            ownerId = account.userId,
                            query = filter.query.trim(),
                            pinnedOnly = filter.pinnedOnly
                        )
                    }
                    .map<List<Note>, NotesSource> { notes ->
                        NotesSource.Ready(account.userId, notes)
                    }
                    .onStart {
                        emit(NotesSource.Loading(account.userId))
                    }
        }
    }
~~~

Ví dụ này giả định repository có `observeFilteredNotes()` trả `Flow<List<Note>>`, không phải hàm đã định nghĩa ở mục 5. Đó là **phương án thay thế**, không chép hai triển khai có cùng mục đích vào cùng ViewModel.

Khi account đổi, `flatMapLatest` bên ngoài chuyển phiên; nhánh bộ lọc của tài khoản trước bị hủy. Khi bộ lọc đổi, `flatMapLatest` bên trong chuyển truy vấn theo tham số mới.

**Giới hạn UX của đoạn trên:** debounce cả `NotesFilter` khiến thao tác bật/tắt ghim cũng bị trễ 300 ms và không phát trạng thái “đang tìm” cho mỗi từ khóa. Để trải nghiệm tinh tế hơn, tách trạng thái nhập tức thời khỏi tham số truy vấn đã debounce, chỉ debounce trường tìm kiếm và điều phối loading/cached results rõ ràng.

## 13. Đăng xuất, đổi tài khoản và dữ liệu riêng tư

Việc kết hợp Flow phải nhất quán với ranh giới phiên đăng nhập.

### 13.1. Những lỗi thường gặp khi chuyển tài khoản

**Giữ một collector Room cũ chạy suốt vòng đời ứng dụng.** Khi người B đăng nhập, danh sách A vẫn có thể tiếp tục phát và được ghép với trạng thái B. Cần chuyển nguồn theo session hoặc cô lập dữ liệu theo kiến trúc khác có bảo đảm tương đương.

**Dùng cùng cache toàn cục cho mọi tài khoản.** Nếu cache không được key theo `userId` hoặc không được xóa đúng lúc, dữ liệu có thể bị lẫn dù DAO đã truy vấn đúng.

**Chỉ ẩn nội dung trong Compose khi đã đăng xuất.** Dữ liệu cũ vẫn có thể tồn tại trong `StateFlow` hoặc lớp cache; cần quản lý vòng đời dữ liệu và quyền truy cập ở tầng nghiệp vụ/storage.

**Đổi phiên nhưng giữ nguyên bộ lọc nhạy cảm.** Từ khóa tìm kiếm có thể là thông tin riêng tư. Tùy chính sách sản phẩm, khi đăng xuất hoặc đổi account nên reset `NotesFilter` và trạng thái UI liên quan.

**Tin rằng lọc client là phân quyền.** Server phải xác nhận quyền truy cập ghi chú; local DB cũng phải được cấu hình an toàn cho ứng dụng nhiều tài khoản. Không lấy `userId` ở UI làm bằng chứng xác thực.

### 13.2. Chặn dữ liệu sai tài khoản từ nguồn ngoài

Giả sử một tác vụ WorkManager đang đồng bộ tài khoản A, sau đó người dùng đổi sang B. Worker cần gắn dữ liệu đang xử lý với định danh chủ sở hữu và chính sách phiên hợp lệ; không ghi kết quả A vào bản ghi B. Việc cập nhật Room theo `ownerId` giúp những Flow đang quan sát B không lấy nhầm bản ghi A.

Với ứng dụng có yêu cầu dữ liệu riêng tư cao, cần xác định thêm:

- Có giữ ghi chú offline sau đăng xuất hay xóa toàn bộ?
- Ghi chú có được mã hóa cục bộ không, khóa thuộc người dùng nào?
- Nếu phiên đăng nhập hết hạn, UI chuyển sang signed-out ngay hay có trạng thái re-auth?
- Nếu người dùng B đăng nhập khi đồng bộ A còn chờ, công việc đó được hủy, tiếp tục độc lập hay chỉ chạy khi có token phù hợp?

Đây là quyết định kiến trúc, không có một toán tử Flow tự giải quyết toàn bộ.

## 14. Kết hợp với WorkManager và trải nghiệm ngoại tuyến

Trong ứng dụng học tập, Room thường đóng vai trò **nguồn sự thật cục bộ** cho dữ liệu đã lưu. Khi ngoại tuyến, người dùng vẫn có thể tìm kiếm và lọc ghi chú. WorkManager xử lý việc gửi các thay đổi đang chờ khi điều kiện mạng cho phép.

Ví dụ một trình tự:

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant DB as Room
    participant W as WorkManager
    participant API as Máy chủ
    UI->>DB: Lưu ghi chú mới (pendingSync=true)
    DB-->>UI: Room Flow phát danh sách mới
    W->>DB: Đọc ghi chú đang chờ đồng bộ
    W->>API: Gửi ghi chú
    API-->>W: Xác nhận thành công
    W->>DB: Cập nhật pendingSync=false
    DB-->>UI: Room Flow phát dữ liệu đã đồng bộ
~~~

Một ghi chú đã lưu trên thiết bị có thể xuất hiện ngay trong `Content` và mang cờ `pendingSync = true`. UI có thể hiện biểu tượng “Chưa đồng bộ” mà không cần ngăn người học xem hoặc lọc ghi chú.

Không coi `Result.retry()` của WorkManager là tín hiệu xóa dữ liệu. Worker phải xử lý retry và lỗi server theo hợp đồng đồng bộ, tránh gửi trùng, giữ thay đổi cục bộ và kiểm tra xác nhận từ server trước khi đánh dấu đã đồng bộ.

### 14.1. Có nên đưa trạng thái đồng bộ vào `combine`?

Nếu UI hiển thị một banner “Đang đồng bộ”, có thể bổ sung luồng trạng thái đồng bộ theo tài khoản:

~~~kotlin
data class SyncStatus(
    val inProgress: Boolean,
    val pendingCount: Int
)
~~~

Một cách tổ chức là `combine(notesSource, filterState, syncStatusFlow)` khi **cả notesSource và syncStatusFlow đã gắn đúng chủ sở hữu**. Nếu chúng có thể phát dữ liệu tài khoản khác nhau, cần gắn `userId` hoặc tạo chúng cùng bên trong nhánh tài khoản; tránh tổ hợp “ghi chú B + số lượng chờ đồng bộ của A”.

Điểm khác biệt quan trọng: **đang hiển thị ghi chú** và **đang đồng bộ nền** không phải hai trạng thái loại trừ nhau. UI có thể đồng thời hiển thị ghi chú và spinner đồng bộ. Đừng biến toàn bộ `NotesUiState.Content` thành `Loading` mỗi khi WorkManager bắt đầu gửi dữ liệu.

## 15. Loading, lỗi và khả năng thu thập lại

### 15.1. `onStart` tạo trạng thái chờ cho nguồn mới

Trong ví dụ ViewModel:

~~~kotlin
notesRepository.observeNotes(account.userId)
    .map<List<Note>, NotesSource> { notes ->
        NotesSource.Ready(account.userId, notes)
    }
    .onStart {
        emit(NotesSource.Loading(account.userId))
    }
~~~

`onStart` phát Loading trước khi bắt đầu thu thập upstream. Nếu dữ liệu Room gần như lập tức phát danh sách, trạng thái Loading có thể rất ngắn; đây là hành vi bình thường.

Nếu cần **giữ danh sách cũ khi truy vấn lại trong cùng một tài khoản**, có thể thiết kế `Content(notes, isRefreshing=true)` thay cho Loading. Nhưng khi đổi chủ tài khoản, phải ưu tiên cách ly dữ liệu: không giữ danh sách của phiên cũ.

### 15.2. `catch` đặt ở đúng nơi

~~~kotlin
repository.observeNotes(userId)
    .map<List<Note>, NotesSource> { notes ->
        NotesSource.Ready(userId, notes)
    }
    .catch { error ->
        if (error is CancellationException) throw error
        emit(NotesSource.Failed(userId))
    }
~~~

`catch` xử lý ngoại lệ ở **upstream** trước toán tử đó; nó không phải cơ chế bắt mọi lỗi trong collector hoặc mọi lỗi xảy ra ngoài pipeline. Khi một nhánh nguồn kết thúc bằng `Failed`, UI có thể hiển thị lỗi và cung cấp cách thử lại.

Để thực hiện thử lại, phải định nghĩa cách khởi tạo lại luồng hoặc trigger làm mới; **chỉ có một nút “Thử lại” trong UI không khiến cold Flow tự bắt đầu lại**. Có thể dùng trigger trong ViewModel, `retryWhen` cho lỗi tạm thời theo chính sách hoặc tạo lại một nguồn từ repository. Tránh retry vô hạn với lỗi phân quyền hoặc dữ liệu bị từ chối.

### 15.3. Cancellation không phải lỗi nghiệp vụ

Khi người dùng đăng xuất hoặc chuyển sang tài khoản khác, `flatMapLatest` hủy quá trình thu thập cũ. Không chuyển `CancellationException` thành `Failed` hay “không có mạng”, vì đây có thể là một chuyển đổi bình thường theo vòng đời.

`Flow.catch` có semantics tôn trọng cancellation, nhưng việc truyền `CancellationException` lên rõ ràng trong ví dụ cũng giúp người đọc tránh viết nhánh bắt lỗi tổng quát nuốt hủy.

## 16. Những toán tử cần nhận biết thêm

| Toán tử | Vai trò | Khi nào liên quan đến màn hình ghi chú |
|---|---|---|
| `map` | Chuyển từng giá trị phát | Entity → Note, filter → query |
| `combine` | Kết hợp giá trị mới nhất | Room notes + filter + trạng thái khác |
| `zip` | Ghép cặp theo thứ tự phát | Ít phù hợp cho trạng thái UI thay đổi độc lập |
| `flatMapLatest` | Chuyển sang nguồn mới nhất | Đổi userId hoặc truy vấn tìm kiếm |
| `distinctUntilChanged` | Bỏ các phát xạ liên tiếp bằng nhau | Tránh tạo truy vấn khi tham số không đổi |
| `debounce` | Chờ nguồn ổn định trong một khoảng | Giảm truy vấn tìm kiếm khi gõ |
| `onStart` | Phát dữ liệu/điều khiển lúc bắt đầu thu thập | Hiển thị Loading cho một nguồn mới |
| `catch` | Xử lý lỗi upstream | Chuyển lỗi truy vấn thành trạng thái |
| `stateIn` | Chia sẻ Flow thành StateFlow có giá trị hiện tại | Cấp UiState từ ViewModel cho Compose |
| `flowOn` | Đổi context của phần upstream | Xử lý map nặng nếu thực sự cần |
| `retryWhen` | Quyết định retry sau lỗi | Khôi phục nguồn lỗi tạm thời có giới hạn |

Một sơ đồ quyết định đơn giản:

~~~mermaid
flowchart TD
    A["Có nhiều nguồn thay đổi độc lập?"] -->|Có| B["combine"]
    A -->|Không| C["map / stateIn theo yêu cầu"]
    B --> D{"Một giá trị quyết định phải theo dõi nguồn Flow nào?"}
    D -->|Có| E["flatMapLatest"]
    D -->|Không| F["Kết hợp giá trị mới nhất"]
    E --> G["Chặn dữ liệu sai phiên và xử lý loading/error"]
    F --> G
    G --> H["stateIn trong ViewModel"]
    H --> I["collectAsStateWithLifecycle trong Compose"]
~~~

Không cần dùng tất cả các toán tử trong mọi màn hình. Chọn toán tử dựa trên cách dữ liệu phải thay đổi theo thời gian, thay vì thêm nhiều bước vì muốn pipeline “đẹp”.

## 17. Hiệu năng và các ràng buộc thực tế

### 17.1. Đừng đọc toàn bộ bảng không giới hạn

Nếu một tài khoản có hàng trăm nghìn ghi chú, giữ mọi bản ghi cùng một lúc rồi `combine` lọc ở bộ nhớ có thể làm UI chậm và tốn RAM. Cân nhắc phân trang bằng Paging 3, truy vấn có chỉ mục hoặc tìm kiếm FTS theo nhu cầu. `Flow` giải quyết **truyền thay đổi**, không tự giải quyết kích thước dữ liệu.

### 17.2. Tránh xử lý CPU nặng trên Main

Trong ví dụ `applyNotesFilter()` tương đối nhẹ. Nếu cần chuẩn hóa chữ phức tạp, tính điểm tìm kiếm hoặc sắp xếp dữ liệu lớn, hãy đo hiệu năng và cân nhắc đưa biến đổi upstream sang `Dispatchers.Default`/`flowOn` hoặc tối ưu truy vấn Room. Không tùy tiện thay context của `emit()` bên trong `flow { ... }`; tuân thủ quy tắc context của Flow.

### 17.3. Tránh nhiều collector độc lập cho cùng thao tác tốn kém

Nếu hai Composable mỗi nơi tự gọi repository và thu thập một cold Flow giống nhau, có thể kích hoạt nhiều lần công việc upstream. ViewModel dùng `stateIn` giúp chia sẻ nguồn trong phạm vi màn hình và cung cấp state thống nhất.

### 17.4. Kiểm tra tính ổn định của khóa và thứ tự

Khi Room thêm/xóa ghi chú, Compose `LazyColumn` cần khóa ổn định để tránh trạng thái item nhảy sang phần tử khác. Nếu ID chỉ duy nhất trong từng tài khoản, màn hình phải ràng buộc khóa và trạng thái item vào tài khoản hiện hành hoặc bảo đảm cây UI cũ bị loại bỏ khi đổi phiên.

### 17.5. Phân biệt phản hồi tức thời và truy vấn thực tế

Ở bộ lọc cục bộ, người dùng gõ một ký tự thì kết quả có thể đổi ngay. Ở bộ lọc SQL có debounce, ô nhập nên phản hồi tức thời nhưng kết quả có thể theo sau vài trăm mili giây. Thiết kế UI phải giải thích được trạng thái “đang tìm” khi cần, tránh khiến người dùng nghĩ bàn phím không nhận thao tác.

## 18. Kiểm thử kết hợp nhiều nguồn

Điểm mạnh của Flow là có thể mô phỏng một chuỗi thay đổi theo thời gian. Khi kiểm thử, cần xác minh **những trạng thái cuối và trình tự quan trọng**, thay vì chỉ kiểm tra một danh sách cố định.

### 18.1. Các kịch bản bắt buộc

| Kịch bản | Sự kiện mô phỏng | Kết quả mong đợi |
|---|---|---|
| Chưa đăng nhập | `SignedOut` | UI hiện yêu cầu đăng nhập, không hiển thị ghi chú |
| Đăng nhập A | `SignedIn("A")`, Room A có dữ liệu | Chỉ hiển thị ghi chú A |
| Từ khóa đổi | Bộ lọc “Flow” → “Room” | Danh sách được tính lại dù Room không phát giá trị mới |
| Ghim được bật | `pinnedOnly=true` | Chỉ các ghi chú ghim khớp từ khóa |
| Thêm ghi chú cục bộ | Room phát thêm một bản ghi | UI cập nhật và giữ bộ lọc hiện hành |
| Đăng xuất | A → SignedOut | Nội dung A bị loại khỏi UI |
| Đổi tài khoản | A → B khi DAO A còn đang tải | Kết quả A không được xuất hiện trong giao diện B |
| Danh sách rỗng | Room có 0 ghi chú | Hiện trạng thái chưa có dữ liệu, không báo lỗi |
| Bộ lọc không khớp | Room có ghi chú nhưng kết quả lọc rỗng | Hiện “không có ghi chú phù hợp” |
| DAO lỗi | Flow Room phát exception | UI hiển thị trạng thái lỗi phù hợp |
| WorkManager đồng bộ | Room đổi `pendingSync=true → false` | UI cập nhật trạng thái đồng bộ mà không cần refresh |
| Đổi lifecycle | App vào nền rồi quay lại | StateFlow được thu thập lại theo vòng đời; không mất dữ liệu Room |

### 18.2. Unit test cho hàm lọc

Có thể kiểm thử riêng hàm thuần không cần coroutine:

~~~kotlin
@Test
fun pinnedFilterMatchesTitleOrBody() {
    val notes = listOf(
        Note(
            id = 1,
            ownerId = "A",
            title = "Flow cơ bản",
            body = "",
            isPinned = true,
            updatedAtMillis = 1,
            pendingSync = false
        ),
        Note(
            id = 2,
            ownerId = "A",
            title = "Room",
            body = "Có thể dùng Flow",
            isPinned = false,
            updatedAtMillis = 2,
            pendingSync = false
        ),
        Note(
            id = 3,
            ownerId = "A",
            title = "Kotlin",
            body = "StateFlow",
            isPinned = true,
            updatedAtMillis = 3,
            pendingSync = true
        )
    )

    val actual = applyNotesFilter(
        notes,
        NotesFilter(query = "flow", pinnedOnly = true)
    )

    assertEquals(listOf(1L, 3L), actual.map { it.id })
}
~~~

Ví dụ dùng `@Test`, `assertEquals` và lớp `Note` ở mục 5, cần import framework test tương ứng. Nó kiểm tra đúng hai điều kiện: từ khóa có thể khớp tiêu đề hoặc nội dung và cờ ghim loại bỏ mục không ghim.

### 18.3. Kiểm thử Flow bằng nguồn giả

Một fake repository có thể phát danh sách theo tài khoản từ các `MutableStateFlow` riêng, còn fake account repository phát `SignedOut`/`SignedIn`. Sau đó thực hiện tuần tự:

~~~text
1. Account = SignedIn("A"), Room A = [A1, A2]
2. Filter.query = "Flow"
3. Room A phát [A1, A2, A3]
4. Account = SignedOut
5. Account = SignedIn("B"), Room B = [B1]
6. Room A lại phát [A1, A2, A3, A4]
7. Xác minh UI chỉ hiển thị nội dung của B.
~~~

Có thể dùng `kotlinx-coroutines-test` với `runTest` và test dispatcher để điều khiển thứ tự phát; thư viện Turbine có thể giúp kiểm tra các phát xạ Flow.

**Chú ý khi test `stateIn(WhileSubscribed)`:** phải có collector đang hoạt động thì upstream mới bắt đầu. Test chỉ đọc `uiState.value` trước khi thu thập có thể chỉ nhìn thấy `initialValue`. Điều này phản ánh semantics chia sẻ, không chứng minh Room không phát dữ liệu.

Với các toán tử như `combine` và `flatMapLatest`, không nên ép test khẳng định số lượng chính xác mọi phát xạ trung gian khi conflation/lập lịch có thể khác nhau; tập trung vào trạng thái và chuyển đổi mà sản phẩm thực sự bảo đảm.

## 19. Lỗi thường gặp và cách khắc phục

**Dùng `zip` để kết hợp ghi chú với ô tìm kiếm.** Bộ lọc không đổi nếu Room chưa phát thêm dữ liệu. Chuyển sang `combine` để mỗi nguồn độc lập đều kích hoạt tính toán mới.

**Thu thập một lần trong `init` rồi sao chép danh sách vào biến thường.** UI có thể bỏ lỡ cập nhật Room hoặc bộ lọc. Giữ pipeline thành Flow và công khai StateFlow ở ViewModel.

**Đổi tài khoản nhưng vẫn dùng Flow của A.** Dùng `flatMapLatest` theo session, phát trạng thái chuyển phiên và kiểm soát dữ liệu/cache theo chủ sở hữu.

**Giữ toàn bộ ghi chú trong `SavedStateHandle`.** `SavedStateHandle` phù hợp với thông số UI nhỏ như từ khóa; dữ liệu ghi chú cần được lưu trong Room, không nên sao chép cả bảng sang saved state.

**Đưa mọi trạng thái vào một Boolean `isLoading`.** Điều này không diễn đạt được chưa đăng nhập, danh sách rỗng, đang tải tài khoản mới và lỗi. Dùng kiểu trạng thái có nhánh rõ ràng.

**Gộp “không có mạng” với “không có ghi chú”.** Ứng dụng offline-first vẫn có thể hiển thị dữ liệu Room. Xử lý trạng thái mạng/đồng bộ riêng khi cần.

**Lọc dữ liệu A trên giao diện nhưng để backend tin vào `ownerId` từ UI.** Đó không phải cơ chế phân quyền an toàn. Máy chủ xác thực người gọi và xác minh chủ sở hữu; local cache cần cách ly theo phiên.

**Debounce toàn bộ `combine(account, filter)`.** Đăng xuất có thể bị chậm; tách chính sách tìm kiếm khỏi thay đổi phiên.

**Bắt mọi exception thành danh sách rỗng.** Người dùng không phân biệt được lỗi tải với thực sự không có ghi chú. Chuyển lỗi thành trạng thái được định nghĩa, giữ nguyên cancellation.

**Dùng `stateIn` nhưng không xem `SharingStarted`.** Flow có thể chưa bắt đầu nếu không có collector, hoặc chạy liên tục tốn tài nguyên nếu chọn chế độ chia sẻ không phù hợp.

## 20. Bài thực hành: xây dựng “Ghi chú học tập”

**Bối cảnh.** Một ứng dụng học tập bằng Kotlin và Jetpack Compose lưu ghi chú trong Room. Mỗi ghi chú có `id`, `ownerId`, `title`, `body`, `isPinned` và `pendingSync`. Giao diện có ô tìm kiếm, công tắc “Chỉ ghi chú ghim” và hiển thị khi người dùng chưa đăng nhập. Một Worker đồng bộ các ghi chú chờ gửi với máy chủ khi có mạng.

**Đề bài:**

1. Định nghĩa `NotesFilter` với từ khóa và trạng thái chỉ ghim. Dùng `MutableStateFlow` trong ViewModel.
2. Khai báo DAO Room quan sát ghi chú theo `ownerId` và sắp xếp theo thời điểm chỉnh sửa.
3. Viết `applyNotesFilter()` để tìm trong tiêu đề hoặc nội dung, kết hợp điều kiện ghim.
4. Dùng `flatMapLatest` cho trạng thái tài khoản để chọn nguồn Room phù hợp, phát một trạng thái `SignedOut` khi chưa đăng nhập.
5. Dùng `combine` để tạo `UiState` từ ghi chú và bộ lọc; công khai `StateFlow` bằng `stateIn`.
6. Tạo màn hình Compose thu thập trạng thái theo vòng đời, hiển thị loading, signed-out, danh sách rỗng, danh sách lọc và lỗi.
7. Giải thích điều gì phải xảy ra khi người A đăng xuất trong lúc một truy vấn Room của A chưa trả về và người B bắt đầu đăng nhập.
8. Mô tả vì sao WorkManager cập nhật Room đủ để UI nhìn thấy `pendingSync` mới, không cần Worker gọi trực tiếp vào Composable.
9. Viết ít nhất năm trường hợp kiểm thử bao gồm thay bộ lọc, cập nhật ghi chú, đăng xuất, đổi tài khoản và lỗi nguồn.

### Tự đối chiếu

Một pipeline cơ bản hợp lệ có cấu trúc:

~~~kotlin
val accountNotes: Flow<NotesSource> =
    accountRepository.accountState.flatMapLatest { account ->
        when (account) {
            AccountState.SignedOut ->
                flowOf(NotesSource.SignedOut)

            is AccountState.SignedIn ->
                repository.observeNotes(account.userId)
                    .map<List<Note>, NotesSource> { notes ->
                        NotesSource.Ready(account.userId, notes)
                    }
                    .onStart {
                        emit(NotesSource.Loading(account.userId))
                    }
        }
    }

val uiState: StateFlow<NotesUiState> =
    combine(accountNotes, filterState) { source, filter ->
        // Đổi nguồn thành UiState; lọc khi source là Ready.
        mapToUiState(source, filter)
    }.stateIn(
        viewModelScope,
        SharingStarted.WhileSubscribed(5_000),
        NotesUiState.Loading
    )
~~~

`mapToUiState()` là hàm do người học định nghĩa; cần xử lý đủ `SignedOut`, `Loading`, `Ready` và lỗi nếu có. Đây là dàn ý để tự triển khai, không phải file Kotlin có thể biên dịch độc lập ngay.

**Câu hỏi mở rộng:** Nếu người học có 100.000 ghi chú, cách lọc tại bộ nhớ còn phù hợp không? Hãy so sánh lợi ích/chi phí của việc đưa tìm kiếm xuống SQL, sử dụng FTS, debounce từ khóa, phân trang kết quả và ràng buộc truy vấn theo tài khoản. Bạn sẽ kiểm tra gì để bảo đảm không hiển thị dữ liệu tài khoản cũ khi người dùng chuyển phiên giữa một truy vấn tìm kiếm đang chạy?

## 21. Tài liệu tham khảo chính thức

- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html): cold Flow, toán tử trung gian, flowOn, catch, cancellation và kết hợp luồng.
- [kotlinx.coroutines — combine](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/combine.html): lấy giá trị mới nhất từ nhiều upstream.
- [kotlinx.coroutines — flatMapLatest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html): chuyển luồng con theo giá trị mới nhất.
- [kotlinx.coroutines — StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): trạng thái chia sẻ và conflation.
- [kotlinx.coroutines — stateIn](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/state-in.html): chuyển Flow thành StateFlow.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): chia sẻ luồng trạng thái trong ứng dụng Android.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): quan sát dữ liệu cục bộ bằng DAO và Flow.
- [Android Developers — Collect Flow in Compose](https://developer.android.com/develop/ui/compose/state#collectAsStateWithLifecycle): thu thập trạng thái theo lifecycle.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): tổ chức trạng thái và luồng dữ liệu UI.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ và tác vụ nền bền vững.

**Ghi nhớ:** dùng `flatMapLatest` để xác định **nguồn ghi chú hợp lệ cho tài khoản hiện tại**; dùng `combine` để tính **kết quả hiển thị từ dữ liệu và bộ lọc mới nhất**; dùng `stateIn` và `collectAsStateWithLifecycle` để đưa dữ liệu tới Compose. Room là nguồn sự thật của ghi chú cục bộ, WorkManager cập nhật dữ liệu nền, còn chính sách xác thực và cách ly dữ liệu phải được áp dụng xuyên suốt các tầng ứng dụng.
