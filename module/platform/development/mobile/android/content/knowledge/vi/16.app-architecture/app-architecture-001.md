# Phân chia UI layer và data layer theo trách nhiệm

Một màn hình danh sách ghi chú trong ứng dụng Android có thể bắt đầu rất đơn giản: Composable vẽ vài hàng, nút ghim thay đổi biểu tượng và nút Lưu đưa văn bản vào cơ sở dữ liệu. Nhưng nếu mọi việc đều nằm trong một Composable — mở Room, kiểm tra dữ liệu, gọi mạng, bắt lỗi và lên lịch WorkManager — mã nhanh chóng trở nên khó kiểm thử, khó giữ trạng thái qua thay đổi cấu hình và dễ làm mất dữ liệu khi màn hình đóng.

Giải pháp nền tảng là **kiến trúc phân lớp**: **UI layer** chịu trách nhiệm hiển thị và tương tác; **data layer** chịu trách nhiệm cung cấp, lưu và thay đổi dữ liệu theo các quy tắc ứng dụng. Trong Android hiện đại, **ViewModel** thường giữ trạng thái cấp màn, còn **Repository** là giao diện chính mà các lớp phía trên dùng để làm việc với dữ liệu.

Bài học thuộc chương **Kiến trúc ứng dụng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel và luồng dữ liệu**, lưu ghi chú bằng **Room**, xử lý tác vụ nền bằng **WorkManager**, sau đó kiểm thử, đo hiệu năng và chuẩn bị phát hành trên **Google Play**. Chúng ta sẽ dùng tình huống ứng dụng ghi chú học tập để trả lời cụ thể: **logic nào nằm ở UI, logic nào nằm ở data và vì sao?**

## 1. Hai lớp tối thiểu và domain layer tùy chọn

Android khuyến nghị kiến trúc có ít nhất hai lớp:

- **UI layer** (*presentation layer*): lấy dữ liệu đã được chuẩn bị để hiển thị, render giao diện và chuyển hành động người dùng thành yêu cầu. Thành phần tiêu biểu là **Composable** và **ViewModel**.
- **Data layer**: cung cấp dữ liệu ứng dụng, thực thi các quy tắc tạo/đọc/cập nhật dữ liệu, phối hợp nguồn cục bộ và nguồn khác. Thành phần thường gặp là **Repository**, **Room DAO** và các **data source**.
- **Domain layer** (*tùy chọn*): chứa những **use case** khi một quy tắc nghiệp vụ phức tạp cần được tái sử dụng bởi nhiều ViewModel hoặc giúp chia nhỏ trách nhiệm. Không cần thêm use case cho mọi phép gọi đơn giản chỉ để đủ “ba tầng”.

Sơ đồ phụ thuộc cơ bản:

~~~mermaid
flowchart TB
    U["UI layer: Compose"] --> V["UI layer: ViewModel"]
    V -->|gọi hợp đồng| R["Data layer: NoteRepository"]
    R --> D["Room / DAO"]
    R --> N["Remote data source nếu có"]
    R --> Q["Outbox / trạng thái đồng bộ"]
    W["WorkManager Worker"] -->|gọi cùng Repository| R
    D -->|Flow dữ liệu| R
    R -->|Flow dữ liệu| V
    V -->|StateFlow UI state| U
    U -->|Sự kiện người dùng| V
~~~

Các mũi tên *gọi hợp đồng* thể hiện **phụ thuộc** từ lớp bên trên xuống lớp bên dưới. Các mũi tên `Flow` thể hiện **dữ liệu phát ngược lên** cho màn hình. Không nên hiểu sơ đồ là Repository “biết” Compose hoặc DAO “biết” ViewModel.

Nếu có domain layer, đường gọi có thể là `ViewModel → UseCase → Repository`. Use case không phải một nơi mới để mở `NavController` hoặc chứa `SnackbarHostState`; nó là chỗ đặt một quy tắc nghiệp vụ có thể chạy và được kiểm thử mà không cần giao diện Android.

### Tách lớp không nhất thiết đồng nghĩa tách Gradle module

Ở dự án nhỏ, các lớp có thể ở các package như `ui/` và `data/` trong cùng một module `app`. Khi quy mô lớn, có thể tách thành nhiều Gradle module như `:core:data`, `:feature:notes`, nhưng việc tách file/module là **quyết định tổ chức mã**. Điều quan trọng hơn là **hướng phụ thuộc và giới hạn trách nhiệm**.

## 2. Bảng phân công trách nhiệm thực tế

Giả sử màn ghi chú có thao tác mở danh sách, ghim, sửa tiêu đề, lưu và đồng bộ. Bảng dưới đây chỉ ra nơi đặt từng trách nhiệm:

| Công việc | UI layer (Compose/ViewModel) | Data layer (Repository/Data source) |
| --- | --- | --- |
| Vẽ danh sách, placeholder, thanh tải | **Compose** quyết định thành phần hiển thị từ `UiState` | Không biết màu sắc, layout hay Composable |
| Nhận sự kiện nhấn ghim | **Compose** gọi `viewModel.onPinClicked(id)` | Không biết người dùng nhấn vào vị trí nào trên màn |
| Chuyển dữ liệu thành trạng thái màn | **ViewModel** tạo `Loading/Ready/Error`, định dạng nội dung phù hợp hiển thị | Cung cấp dữ liệu/định danh/lỗi miền dữ liệu |
| Đọc danh sách ghi chú | ViewModel **quan sát Repository**, không gọi DAO trực tiếp | Repository mở luồng từ Room DAO và ánh xạ entity |
| Kiểm tra quy tắc dữ liệu không được để trống | UI có thể báo lỗi sớm để hỗ trợ nhập liệu | Repository/use case **vẫn phải kiểm tra** bất biến khi ghi |
| Cập nhật trạng thái ghim | ViewModel gửi lệnh dựa trên ID; hiển thị kết quả | Repository điều phối cập nhật dữ liệu; DAO thực thi truy vấn |
| Quyết định nguồn dữ liệu cục bộ/remote | UI chỉ cần dữ liệu nhất quán | Repository quyết định chính sách đọc, ghi, cache, conflict |
| Lưu bản ghi vào Room | UI phát hành động `Save`, hiển thị trạng thái | Repository và DAO thực hiện ghi/giao dịch |
| Lên lịch đồng bộ bền vững | ViewModel có thể yêu cầu lưu; không phải điều phối nền | Repository/coordinator ghi outbox; WorkManager/Worker thực thi |
| Xử lý thay đổi cấu hình | ViewModel duy trì state màn, Compose dựng lại UI | Dữ liệu đã commit trong Room không phụ thuộc Activity |
| Thông báo lỗi thân thiện | ViewModel chuyển lỗi kỹ thuật thành state hiển thị | Data layer phân biệt lỗi đọc/ghi, nguồn và nguyên nhân |
| Kiểm thử | Test state, sự kiện và semantics Compose | Test quy tắc, fake Repository, DAO/migration, retry |

**Phân biệt quy tắc nghiệp vụ và quy tắc trình bày:**

- Quy tắc “tiêu đề ghi chú đã lưu không được rỗng” là **bất biến của dữ liệu**, không chỉ là điều kiện bật/tắt nút Save.
- Quy tắc “khi đang tải thì hiển thị `CircularProgressIndicator`” thuộc **UI**.
- Quy tắc “khi hai thiết bị cùng sửa, phải phát hiện xung đột revision” thuộc **data/domain**, không thuộc một Composable.
- Quy tắc “trên cửa sổ rộng đặt danh sách và chi tiết cạnh nhau” thuộc **UI**, không thuộc Repository.

## 3. Unidirectional Data Flow: dữ liệu đi xuống, sự kiện đi lên

Kiến trúc giao diện hiện đại thường áp dụng **Unidirectional Data Flow (UDF)**:

1. **Data layer** cung cấp dữ liệu ứng dụng, ví dụ danh sách ghi chú từ Room.
2. **ViewModel** ánh xạ dữ liệu thành `UiState` phù hợp cho màn.
3. **Compose** thu thập trạng thái và vẽ giao diện tương ứng.
4. Người dùng thực hiện hành động, ví dụ nhấn **Ghim**.
5. Compose chuyển hành động lên ViewModel qua một callback.
6. ViewModel yêu cầu Repository thay đổi dữ liệu.
7. Repository cập nhật Room; `Flow` từ Room phát dữ liệu mới, tạo vòng cập nhật tiếp theo.

~~~mermaid
sequenceDiagram
    participant P as Người dùng
    participant U as Compose UI
    participant V as NotesViewModel
    participant R as NotesRepository
    participant D as Room DAO
    P->>U: Nhấn Ghim note-17
    U->>V: onPinClicked("note-17")
    V->>R: togglePinned("note-17")
    R->>D: UPDATE theo ID
    D-->>R: Số hàng được sửa
    D-->>R: Flow dữ liệu thay đổi
    R-->>V: Danh sách ghi chú mới
    V-->>U: NotesUiState.Ready(...)
    U-->>P: Hàng ghi chú hiển thị Đã ghim
~~~

Đây là một **luồng dữ liệu có hướng rõ ràng**, không có chuyện Compose trực tiếp thay đổi một `NoteEntity` và hi vọng Room tự biết.

### Vì sao không sửa state ở hai nơi?

Một thiết kế nguy hiểm là để Compose giữ `var pinned by remember { mutableStateOf(false) }`, trong khi ViewModel giữ một cờ `pinned` khác và Room lưu cờ thứ ba. Khi thao tác thất bại hoặc màn hình tái tạo, ba giá trị dễ lệch nhau.

Quy ước tốt hơn:

- **Nguồn sự thật cho giá trị đã lưu:** Room/Repository.
- **Trạng thái màn hiện tại:** ViewModel chuyển từ nguồn dữ liệu, có thể kết hợp với trạng thái tạm như `isSaving`.
- **Trạng thái thuần UI:** Compose có thể tự giữ việc mở/đóng menu, animation hoặc vị trí cuộn nếu không ảnh hưởng quy tắc dữ liệu.

Với **optimistic update** (cập nhật UI trước khi Room hoàn tất), ViewModel phải có chiến lược hoàn tác hoặc đồng bộ lại khi thao tác thất bại, chứ không được coi biến UI là dữ liệu bền vững.

## 4. Thiết kế hợp đồng giữa hai lớp

Thành phần UI không nên nhận `NoteDao`, `AppDatabase` hoặc `RetrofitService` trực tiếp. Nó nên làm việc qua một **Repository contract**, ví dụ:

~~~kotlin
import kotlinx.coroutines.flow.Flow

// Mô hình dữ liệu cho nghiệp vụ, không chứa annotation của Room.
data class StudyNote(
    val id: String,
    val title: String,
    val isPinned: Boolean
)

interface NotesRepository {
    /** Quan sát các ghi chú được lưu; phát lại khi nguồn thay đổi. */
    fun observeNotes(): Flow<List<StudyNote>>

    /** Đổi cờ ghim của bản ghi; false khi không tìm thấy ID. */
    suspend fun togglePinned(noteId: String): Boolean
}
~~~

Hợp đồng này có ba lợi ích:

1. ViewModel chỉ biết **dữ liệu cần dùng và hành động nghiệp vụ**; không biết tên bảng hoặc câu SQL.
2. Trong unit test, có thể thay bằng `FakeNotesRepository` không cần Android context, Room hoặc thiết bị.
3. Khi chiến lược lưu trữ thay đổi (ví dụ thêm remote source, cache hoặc outbox), màn hình vẫn dùng cùng hợp đồng nếu nhu cầu nghiệp vụ không đổi.

Không phải ứng dụng nào cũng cần tạo interface cho **tất cả** lớp. Một interface có ích khi giúp thay thế triển khai, kiểm thử hoặc xác định ranh giới phụ thuộc. Nếu Repository cụ thể đủ đơn giản, có thể inject lớp đó vào ViewModel; điều cốt lõi vẫn là **UI không truy cập data source trực tiếp**.

### Domain model, database entity và UI model có giống nhau không?

Chúng có thể có nhiều trường trùng nhau, nhưng mục đích khác nhau:

| Kiểu | Sống ở đâu? | Chứa gì? |
| --- | --- | --- |
| `NoteEntity` | Data layer / Room | Cột và cấu trúc dữ liệu lưu trong database |
| `StudyNote` | Data contract/domain | Giá trị nghiệp vụ mà phần còn lại của ứng dụng sử dụng |
| `NoteItemUi` | UI layer | Dữ liệu đã sẵn sàng để hiển thị một hàng, ví dụ tên đã chuẩn hóa và cờ ghim |

Ứng dụng nhỏ đôi khi dùng chung model giữa Repository và UI mà vẫn rõ ràng. Khi database có trường kỹ thuật (ví dụ `syncRevision`, `tombstone`, khóa ngoại) hoặc UI cần dữ liệu tổng hợp, tách các model và dùng mapper sẽ tránh rò chi tiết lưu trữ lên giao diện.

## 5. Data layer: Room là data source, Repository quản lý truy cập

Ví dụ lưu ghi chú học tập bằng Room. Đoạn mã dưới đây minh họa ba thành phần: **entity**, **DAO** và **Repository implementation**.

### Entity và DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "study_notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val pinned: Boolean,
    val updatedAtMillis: Long
)

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM study_notes ORDER BY updatedAtMillis DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Query(
        """
        UPDATE study_notes
        SET pinned = CASE WHEN pinned = 1 THEN 0 ELSE 1 END
        WHERE id = :noteId
        """
    )
    suspend fun togglePinned(noteId: String): Int
}
~~~

Đặc điểm:

- `observeAll()` trả về **cold Flow** theo API Room: khi được collect, DAO có thể phát kết quả truy vấn hiện tại, sau đó những thay đổi mà Room theo dõi được. Không có giả định “mỗi thao tác SQL luôn tương ứng đúng một UI emission”.
- `UPDATE ... WHERE id = :noteId` chỉ thay đổi bản ghi theo mã ổn định, không theo vị trí đang hiển thị trong list.
- Giá trị trả về `Int` là số hàng cập nhật; nếu bằng 0 thì không có bản ghi tương ứng.
- Câu SQL đảo `pinned` được thực thi tại cơ sở dữ liệu, tránh đọc một cờ cũ ở UI rồi ghi đè khi có thao tác đồng thời đơn giản. Với quy tắc phức tạp hoặc xung đột nhiều thiết bị vẫn cần kiểm soát revision/giao dịch riêng.

### Repository triển khai từ DAO

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class LocalNotesRepository(
    private val dao: NotesDao
) : NotesRepository {

    override fun observeNotes(): Flow<List<StudyNote>> {
        return dao.observeAll().map { entities ->
            entities.map { entity ->
                StudyNote(
                    id = entity.id,
                    title = entity.title,
                    isPinned = entity.pinned
                )
            }
        }
    }

    override suspend fun togglePinned(noteId: String): Boolean {
        require(noteId.isNotBlank()) {
            "noteId không được rỗng"
        }
        return dao.togglePinned(noteId) == 1
    }
}
~~~

`LocalNotesRepository` là một triển khai đơn giản chỉ có Room. Repository **không cần biết** nó đang phục vụ danh sách một cột, hai pane, Activity nào hoặc màu được dùng để tô ghim. Nó chỉ biết quy tắc kiểm tra ID và cập nhật dữ liệu.

**Ví dụ chưa phải một ứng dụng Room hoàn chỉnh:** cần lớp `RoomDatabase`, migration khi schema thay đổi, cấu hình dependency injection, quy tắc quyền và giải quyết xung đột khi dự án có nhiều nguồn dữ liệu. Những phần đó thuộc các bài triển khai liên quan, không làm thay đổi ranh giới kiến trúc.

### Vì sao Repository hữu ích dù hiện chỉ có một DAO?

Về sau nhóm có thể thêm:

- Bộ nhớ đệm trong tiến trình để tránh một phép biến đổi đắt tiền;
- DataStore cho một tùy chọn người dùng độc lập;
- Nguồn dữ liệu mạng để gửi thay đổi ghi chú;
- Luật hợp nhất dữ liệu và cơ chế lưu outbox;
- Kiểm tra bản ghi thuộc về tài khoản đăng nhập hiện tại.

Nếu ViewModel trực tiếp gọi từng data source, mỗi màn có thể thực hiện luật khác nhau. Repository là nơi **tập trung hợp đồng truy cập dữ liệu** để các màn không phải tự chọn SQL, API và quy tắc ghi.

## 6. UI layer: ViewModel tạo trạng thái màn và nhận hành động

ViewModel chuyển danh sách `StudyNote` thành mô hình phù hợp cho UI. Trạng thái màn có thể được biểu diễn bằng một `sealed interface`:

~~~kotlin
data class NoteItemUi(
    val id: String,
    val title: String,
    val pinned: Boolean
)

sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Ready(
        val items: List<NoteItemUi>,
        val message: String? = null
    ) : NotesUiState

    data class Failure(
        val message: String
    ) : NotesUiState
}
~~~

**Loading** khác **Ready với danh sách rỗng**. Nếu Room đọc thành công và không có ghi chú, đó là trạng thái `Ready(emptyList())` để UI có thể hiện “Chưa có ghi chú”, không phải vòng quay vô hạn.

Một ViewModel minh họa:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val mutableUiState =
        MutableStateFlow<NotesUiState>(NotesUiState.Loading)

    val uiState: StateFlow<NotesUiState> =
        mutableUiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.observeNotes()
                .catch { cause ->
                    if (cause is CancellationException) throw cause
                    mutableUiState.value =
                        NotesUiState.Failure(
                            "Không thể tải danh sách ghi chú"
                        )
                }
                .collect { notes ->
                    mutableUiState.value = NotesUiState.Ready(
                        items = notes.map {
                            NoteItemUi(
                                id = it.id,
                                title = it.title,
                                pinned = it.isPinned
                            )
                        }
                    )
                }
        }
    }

    fun onPinClicked(noteId: String) {
        viewModelScope.launch {
            try {
                val changed = repository.togglePinned(noteId)
                if (!changed) {
                    showMessage("Ghi chú không còn tồn tại")
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                showMessage("Không thể đổi trạng thái ghim")
            }
        }
    }

    private fun showMessage(text: String) {
        mutableUiState.update { current ->
            if (current is NotesUiState.Ready) {
                current.copy(message = text)
            } else {
                current
            }
        }
    }
}
~~~

Mẫu này nhấn mạnh ranh giới giữa các lớp:

- **ViewModel** không biết `NotesDao`, `SQLiteDatabase` hoặc `WorkManager` cụ thể; nó chỉ biết `NotesRepository`.
- **ViewModel** điều khiển coroutine theo `viewModelScope`. Xoay máy không nhất thiết làm mất ViewModel nếu nó được scope đúng, nhưng khi ViewModel bị xóa thì coroutine của scope này bị hủy.
- `catch` chuyển lỗi khi **quan sát** Repository thành trạng thái màn. Các lỗi thao tác `togglePinned` được xử lý riêng; không đưa stack trace hoặc nội dung nhạy cảm lên UI.
- Khi Repository phát danh sách mới sau update, ViewModel tạo **snapshot UI mới**. Composable vẽ lại từ `NotesUiState.Ready`.
- Nếu Repository không tìm thấy bản ghi, ViewModel có thể hiển thị một thông báo; đây là cách trình bày kết quả, còn ý nghĩa `false` được định nghĩa bởi Repository.

**Giới hạn của ví dụ:** `message` là một thông báo đơn giản gắn trong state; lần Room phát giá trị tiếp theo sẽ tạo một `Ready` mới và có thể làm nó biến mất. Với sản phẩm thực, nên mô hình hóa kết quả thao tác thành trạng thái rõ ràng có cơ chế xác nhận/tiêu thụ phù hợp, nhất là khi thông tin quan trọng phải đọc lại sau tái tạo màn. Không coi một `SharedFlow(replay = 0)` là nơi lưu các kết quả bắt buộc không được mất.

### Vì sao ViewModel không tự lưu xuống Room trong init vì màn xuất hiện?

`init` có thể quan sát dữ liệu hoặc khởi tạo trạng thái, nhưng việc **ghi** phải xuất phát từ sự kiện nghiệp vụ rõ ràng. Khi Activity/đích điều hướng được tạo lại, ViewModel mới có thể được tạo; nếu `init` tự gọi “tạo ghi chú mẫu” hoặc “đã hoàn thành bài học”, thao tác có nguy cơ bị lặp. Những hành động phải đúng một lần cần có ràng buộc idempotency/giao dịch ở Repository hoặc backend.

## 7. UI layer: Composable chỉ render và chuyển sự kiện

Màn Compose nhận `NotesUiState` đã đủ thông tin để vẽ. Nó không mở Room database, không khởi tạo Retrofit và không thay đổi dữ liệu lưu chỉ vì recomposition.

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        NotesUiState.Loading -> {
            CircularProgressIndicator()
        }

        is NotesUiState.Failure -> {
            Text(current.message)
        }

        is NotesUiState.Ready -> {
            Column {
                current.message?.let { Text(it) }

                if (current.items.isEmpty()) {
                    Text("Chưa có ghi chú")
                } else {
                    LazyColumn {
                        items(
                            items = current.items,
                            key = { it.id }
                        ) { note ->
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement =
                                    Arrangement.SpaceBetween
                            ) {
                                Text(note.title)
                                Switch(
                                    checked = note.pinned,
                                    onCheckedChange = {
                                        viewModel.onPinClicked(note.id)
                                    }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
~~~

Ở đây:

1. `collectAsStateWithLifecycle()` thu thập `StateFlow` theo lifecycle, giúp tránh thu thập dữ liệu UI không cần thiết khi màn không hoạt động. Cần thêm phụ thuộc `androidx.lifecycle:lifecycle-runtime-compose` trong dự án.
2. `when` render từng trạng thái Loading/Failure/Ready. Không có `RoomDatabase` hoặc `NotesDao` trong Composable.
3. `Switch` dùng giá trị `pinned` của snapshot hiện tại; callback chỉ thông báo **ý định đổi trạng thái** tới ViewModel. Nó không tự ghi cờ vào một nguồn sự thật khác.
4. `LazyColumn` dùng `note.id` làm key ổn định; thay đổi vị trí/sắp xếp không làm nhầm ghi chú.
5. Compose có thể recomposition nhiều lần. Vì code chỉ vẽ state và phát sự kiện từ callback, một lần recomposition không gây thêm một phép ghi bất ngờ.

**Ghi chú về accessibility và layout:** Để công tắc ghim có nhãn đầy đủ khi dùng TalkBack, hãy bổ sung semantics liên kết với tiêu đề hoặc làm cả hàng thành một vùng toggle có nhãn rõ ràng. Điều chỉnh spacing, kích thước chạm, danh sách dài và bố cục thích ứng trong mã UI. Các chi tiết này **thuộc presentation**, không làm thay đổi Repository.

### Tách Route và Screen khi dự án lớn hơn

Khi cần UI có thể preview/test dễ hơn, tách thêm:

- `NotesRoute(viewModel)`: kết nối lifecycle, lấy `UiState`, chuyển callback.
- `NotesScreen(state, onPinClicked)`: Composable thuần nhận tham số và render.

Cách tách này giúp Preview có thể chạy với `NotesUiState.Ready` giả lập, không cần khởi tạo Room. Nhưng **không bắt buộc** mọi Composable nhỏ đều có thêm lớp Route nếu chỉ làm mã dài và khó hiểu hơn.

## 8. Quy tắc đưa logic vào đúng lớp

Có những đoạn mã dễ gây nhầm “UI logic” và “business logic”:

### Ví dụ A: chuẩn hóa tiêu đề trước khi lưu

Người dùng nhập `"   Room cơ bản   "` và nhấn Save. UI có thể hiển thị cảnh báo tức thì nếu tiêu đề rỗng để người dùng sửa; nhưng Repository/use case vẫn phải bảo đảm không ghi tiêu đề rỗng:

~~~kotlin
// Ví dụ hợp đồng data layer cho một thao tác Save.
suspend fun validateAndSave(
    noteId: String,
    rawTitle: String,
    repository: NoteWriteRepository
) {
    val title = rawTitle.trim()
    require(title.isNotBlank()) {
        "Tiêu đề không được rỗng"
    }
    repository.saveTitle(noteId, title)
}

interface NoteWriteRepository {
    suspend fun saveTitle(noteId: String, title: String)
}
~~~

Để không làm lộ chi tiết kỹ thuật, data layer/use case có thể trả về một kết quả nghiệp vụ `ValidationError` rõ ràng thay vì chỉ ném `IllegalArgumentException`. ViewModel sẽ ánh xạ thành chuỗi lỗi có thể bản địa hóa cho Compose.

Tính đúng đắn của dữ liệu không được phụ thuộc việc nút Save đã bị vô hiệu ở UI; nguồn ghi có thể được gọi từ màn khác, Worker hoặc kiểm thử.

### Ví dụ B: định dạng ngày cập nhật

Nếu giao diện cần chuỗi `"Hôm nay, 09:30"`, ViewModel hoặc một formatter cho UI có thể chuyển từ `updatedAtMillis` sang chuỗi theo locale và múi giờ. Repository nên ưu tiên cung cấp timestamp có nghĩa nghiệp vụ, không hardcode chuỗi tiếng Việt vào entity Room.

### Ví dụ C: quy tắc quyền xem ghi chú

Nếu `noteId` thuộc tài khoản khác, kiểm tra quyền không phải trách nhiệm của một `if` trong Composable. Backend và data/domain layer phải thực hiện kiểm tra quyền tương ứng. UI chỉ hiển thị trạng thái `NoAccess`/`NotFound` theo kết quả hợp lệ.

### Ví dụ D: nhắc lưu bản nháp trước khi thoát màn

Quyết định hiển thị hộp thoại “Lưu, bỏ thay đổi hay tiếp tục sửa?” là **UI flow**. Nhưng nếu người dùng chọn Save, quy tắc ghi và xử lý conflict thuộc Repository. Nếu cần giữ nháp qua process death, lưu bản nháp bền vững trong Room chứ không chỉ dùng `remember`.

## 9. Khi nào thêm domain layer/use case?

**Domain layer là lựa chọn, không phải điều kiện để gọi một ứng dụng là có kiến trúc tốt.** Nó có ích khi:

1. Một quy tắc xuất hiện ở **nhiều ViewModel**, chẳng hạn “đánh dấu hoàn thành bài và cập nhật tiến độ khóa học”.
2. Một thao tác phối hợp **nhiều Repository**, chẳng hạn lưu ghi chú rồi cập nhật thống kê học tập theo quy tắc xác định.
3. ViewModel đang chứa nhiều chi tiết **không phụ thuộc UI** như kiểm tra eligibility, áp dụng quota hay quy tắc hợp nhất dữ liệu.
4. Cần kiểm thử quy tắc phức tạp bằng Kotlin thuần, không khởi chạy Android UI.

Ví dụ use case lấy ghi chú đã ghim:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class ObservePinnedNotesUseCase(
    private val repository: NotesRepository
) {
    operator fun invoke(): Flow<List<StudyNote>> =
        repository.observeNotes().map { notes ->
            notes.filter { it.isPinned }
        }
}
~~~

Tuy nhiên, nếu chỉ có một màn cần lọc danh sách nhỏ, phép `filter` trong ViewModel cũng có thể đủ. Không tạo `GetNotesUseCase` chỉ để bọc duy nhất `repository.observeNotes()` mà không mang ý nghĩa hay tái sử dụng nào, trừ khi quy ước kiến trúc cụ thể của nhóm yêu cầu.

**Hướng phụ thuộc:** UI gọi use case, use case gọi Repository, Repository gọi data source. Không cho use case import `NavController`, `SnackbarHostState` hoặc `@Composable` vì sẽ làm quy tắc nghiệp vụ bị phụ thuộc UI.

## 10. WorkManager nằm ở đâu trong cấu trúc lớp?

`WorkManager` là cơ chế Android điều phối **công việc nền có thể trì hoãn, cần được hệ thống quản lý**, không phải một cách giữ Composable hoặc ViewModel sống mãi. Khi ứng dụng có cơ chế đồng bộ ghi chú sau khi lưu:

- **UI** phát sự kiện Save và hiển thị trạng thái.
- **Repository** cập nhật Room và đánh dấu bản ghi cần đồng bộ; tốt hơn nên có **outbox** bền vững để tránh mất nhiệm vụ nếu tiến trình kết thúc.
- **Work scheduling coordinator** hoặc data/background infrastructure lên lịch Worker với ràng buộc phù hợp.
- **CoroutineWorker** được hệ thống tạo và gọi nghiệp vụ đồng bộ qua Repository/UseCase, **không gọi một ViewModel**.
- Khi đồng bộ thành công/thất bại, dữ liệu trạng thái trong Room thay đổi; ViewModel nhận trạng thái mới từ Repository/Flow.

~~~mermaid
flowchart TD
    A["UI: người dùng nhấn Lưu"] --> B["ViewModel: onSave"]
    B --> C["Repository: giao dịch lưu note + outbox"]
    C --> D["Room: bản ghi cục bộ"]
    C --> E["Room: pending_sync"]
    E --> F["WorkManager: enqueue công việc"]
    F --> G["CoroutineWorker gọi SyncRepository"]
    G --> H{"Server xác nhận?"}
    H -->|Có| I["Đánh dấu outbox đã xử lý trong Room"]
    H -->|Lỗi tạm thời| J["Result.retry + backoff"]
    H -->|Lỗi không thể khắc phục| K["Ghi trạng thái lỗi để xử lý"]
    I --> L["Repository Flow phát trạng thái"]
    J --> L
    K --> L
    L --> M["ViewModel → Compose"]
~~~

### Lên lịch công việc nền

Ví dụ Kotlin minh họa cách cấu hình yêu cầu mạng:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueNotesSync(workManager: WorkManager) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncPendingNotesWorker>()
        .setConstraints(constraints)
        .build()

    workManager.enqueueUniqueWork(
        "sync_pending_notes",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Đoạn trên giả định dự án có class `SyncPendingNotesWorker : CoroutineWorker` được cấu hình đúng. Worker đó cần nhận Repository theo WorkManager `WorkerFactory` hoặc cơ chế dependency injection hỗ trợ; **không truyền RoomDatabase, token bí mật hoặc toàn bộ nội dung ghi chú qua WorkManager input data**.

`ExistingWorkPolicy.KEEP` tránh enqueue thêm một phiên cùng tên khi phiên trước chưa kết thúc, nhưng không tự giải quyết trường hợp một ghi chú mới được ghi **đúng lúc worker hiện tại đang kết thúc**. Sản phẩm cần cơ chế rà soát outbox và lên lịch lại thích hợp, ví dụ trên thao tác ghi tiếp theo hoặc khi khởi động ứng dụng. Worker cũng cần **idempotency** để việc thử lại không nhân đôi thao tác từ phía server.

### Vì sao không enqueue trực tiếp trong Composable?

Một Composable có thể recomposition hoặc bị tạo lại. Nếu `enqueue` chạy trong thân Composable, cùng một công việc có thể được lên lịch nhiều lần chỉ vì UI thay đổi. Với Save, hãy gọi ViewModel từ callback người dùng rồi giao cho Repository/coordinator thực thi các bước dữ liệu. Việc chuyển sang một pane khác hoặc đóng màn không được làm mất bản ghi đã commit.

Đối với yêu cầu offline-first nghiêm ngặt, **ghi bản cập nhật và outbox trong cùng một Room transaction** giúp đảm bảo tiến độ được lưu và có thể được gửi sau này. Lên lịch WorkManager không nằm trong transaction SQLite đó; vì vậy vẫn cần cơ chế phát hiện outbox còn pending nếu tiến trình bị kết thúc giữa hai bước.

## 11. Xử lý lỗi, coroutine và luồng dữ liệu đúng ranh giới

### Không chặn main thread

API DAO `suspend` và `Flow` của Room có cách thực thi bất đồng bộ thích hợp cho các thao tác database mà chúng hỗ trợ. Nhưng nếu Repository tự đọc tệp lớn hoặc chạy phép tính blocking nặng, **data layer** phải tự chuyển sang dispatcher phù hợp (ví dụ qua `withContext(ioDispatcher)`), để caller ở ViewModel không cần biết nhiệm vụ đó có chặn main hay không.

Quy tắc thường gọi là **main-safe**: có thể gọi các API data layer từ main thread mà không làm treo UI vì công việc blocking. Đừng rải `withContext(Dispatchers.IO)` ở mọi Composable để che một Repository thiết kế sai.

### Không nuốt cancellation

Coroutine được hủy khi ViewModel hết scope hoặc người dùng chuyển truy vấn. `CancellationException` phải được cho phép lan truyền, không xem là lỗi tải dữ liệu thông thường:

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun loadWithFailureMapping(
    repository: OneShotNotesReader
): Result<List<StudyNote>> {
    return try {
        Result.success(repository.loadOnce())
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        Result.failure(error)
    }
}

interface OneShotNotesReader {
    suspend fun loadOnce(): List<StudyNote>
}
~~~

Đoạn này chỉ minh họa ranh giới lỗi của một thao tác đọc một lần; **không khuyến nghị chuyển mọi luồng Room thành one-shot**. Danh sách được quan sát liên tục vẫn phù hợp với `Flow`.

### Không đưa ngoại lệ nội bộ thẳng lên giao diện

Đây là hai nhu cầu khác nhau:

- **Data layer** ghi nhận/đại diện lỗi kỹ thuật theo cách có thể xử lý: không có mạng, dữ liệu không tồn tại, lỗi quyền truy cập, lỗi ghi hoặc conflict.
- **UI layer** quyết định người dùng nên thấy gì: “Không lưu được ghi chú. Thử lại” hoặc “Bạn không có quyền xem ghi chú này”.

Nếu lỗi có thể phục hồi bằng retry, ViewModel có thể cung cấp sự kiện `onRetryClicked`; Repository quyết định cách thử lại. Đừng log nội dung ghi chú riêng tư hoặc token vào thông báo lỗi hiển thị cho người dùng.

## 12. Dependency injection: tạo và chia sẻ đối tượng ở rìa ứng dụng

Một ViewModel cần `NotesRepository`; Repository cần `NotesDao`. Ai tạo các đối tượng này?

Sơ đồ **composition root** đơn giản:

~~~text
Application / DI container
  ├─ AppDatabase
  │    └─ NotesDao
  ├─ NotesRepository = LocalNotesRepository(NotesDao)
  ├─ NotesViewModel factory
  │    └─ NotesRepository
  └─ SyncPendingNotesWorker factory
       └─ Repository / SyncUseCase
~~~

Với ứng dụng nhỏ, nhóm có thể cấu hình thủ công các dependency bằng factory. Khi ứng dụng mở rộng, **Hilt** hoặc một DI framework khác giúp quản lý vòng đời và cung cấp object.

Những nguyên tắc không phụ thuộc framework:

1. **ViewModel được nhận Repository**, không tự gọi `Room.databaseBuilder(...)`.
2. **Repository được nhận DAO**, không tự tìm Activity hiện hành hay Composable.
3. **Worker được cung cấp dependency qua WorkerFactory/DI**, không tự gọi ViewModel hoặc giữ tham chiếu Activity.
4. Database/repository có phạm vi chia sẻ phù hợp để các màn quan sát cùng dữ liệu.
5. Fake Repository dễ dàng thay thế trong test mà không dựng toàn bộ hạ tầng Android.

Không sử dụng singleton tùy tiện để giấu phụ thuộc. Nếu một class âm thầm gọi `GlobalRepository.instance`, unit test khó thay thế nguồn dữ liệu và không nhìn thấy quan hệ phụ thuộc từ constructor.

## 13. Kiểm thử theo ranh giới của từng lớp

Khi các lớp tách đúng trách nhiệm, mỗi nhóm test có mục tiêu rõ ràng:

| Loại kiểm thử | Đối tượng | Điều nên xác nhận |
| --- | --- | --- |
| **Unit test data rules** | Repository/use case với fake DAO | Kiểm tra noteId, chính sách ghi, cập nhật, không tìm thấy bản ghi |
| **Room DAO test** | DAO với database test thật | Câu SQL, số hàng cập nhật, Flow và transaction |
| **Migration test** | Room schema cũ → mới | Không xóa dữ liệu ghi chú sau cập nhật ứng dụng |
| **ViewModel test** | ViewModel với fake Repository | Loading → Ready/Error; nhận sự kiện nhấn ghim; không gọi DAO trực tiếp |
| **Compose UI test** | Screen nhận UiState và callback giả | Hiển thị loading/empty/error, gọi đúng callback với ID |
| **Worker test** | Worker hoặc use case đồng bộ với fake source | Retry, idempotency, xử lý pending và thành công/thất bại |
| **Integration/E2E** | Ứng dụng trên thiết bị/emulator | Lưu Room, đóng/mở màn, chạy nền, xoay máy, mất mạng |
| **Performance/release test** | Bản build phù hợp phát hành | Khởi động, cuộn list, query Room và worker không gây giật UI |

### Ví dụ fake Repository kiểm tra nghiệp vụ mà không cần Android

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

class FakeNotesRepository : NotesRepository {
    private val mutableNotes = MutableStateFlow(
        listOf(
            StudyNote("note-17", "Kotlin và Flow", false),
            StudyNote("note-18", "Room offline", false)
        )
    )

    override fun observeNotes(): Flow<List<StudyNote>> =
        mutableNotes.asStateFlow()

    override suspend fun togglePinned(noteId: String): Boolean {
        val old = mutableNotes.value
        if (old.none { it.id == noteId }) return false

        mutableNotes.value = old.map { note ->
            if (note.id == noteId) {
                note.copy(isPinned = !note.isPinned)
            } else {
                note
            }
        }
        return true
    }
}
~~~

Kiểm thử logic Repository contract bằng `runTest`:

~~~kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesRepositoryContractTest {
    @Test
    fun togglingPinUpdatesOnlyRequestedNote() = runTest {
        val repository = FakeNotesRepository()

        assertTrue(repository.togglePinned("note-17"))
        val notes = repository.observeNotes().first()

        assertEquals(true, notes.first { it.id == "note-17" }.isPinned)
        assertEquals(false, notes.first { it.id == "note-18" }.isPinned)

        assertFalse(repository.togglePinned("note-missing"))
    }
}
~~~

Đây là **contract/unit test với fake**, không phải bằng chứng Room SQL đã đúng. Cần test DAO riêng với Room database test để kiểm tra câu `UPDATE` thực thi chính xác và migration không gây mất dữ liệu.

Với **ViewModel**, dùng fake Repository để kiểm tra nó tạo `NotesUiState.Ready` và gọi `togglePinned(noteId)` đúng một lần. Vì `viewModelScope` gắn `Dispatchers.Main`, unit test thuần Kotlin thường cần **MainDispatcherRule** hoặc setup `Dispatchers.setMain` phù hợp; kiểm soát scheduler bằng `kotlinx-coroutines-test`, không dùng `Thread.sleep`. Trong UI test Compose, kiểm tra callbacks và cây semantics thay vì khởi động database thật cho mọi testcase.

### Kiểm thử ranh giới thay vì kiểm thử mọi dòng getter

Một Repository pass-through rất đơn giản không cần một núi mock test chỉ để khẳng định `dao.observeAll()` được gọi. Ưu tiên test những chỗ có **quy tắc và nguy cơ sai**: mapping, validation, conflict, transaction, retry, lỗi và state chuyển tiếp.

## 14. Các phản ví dụ kiến trúc và cách sửa

### Phản ví dụ 1: Composable mở Room trực tiếp

~~~kotlin
// Không nên tổ chức như thế này:
@Composable
fun BadNotesScreen(context: Context) {
    val db = Room.databaseBuilder(
        context,
        AppDatabase::class.java,
        "notes.db"
    ).build()

    // Gọi DAO, tự quản lý coroutine và vẽ UI tại đây...
}
~~~

Một lần recomposition có thể tạo thêm kết nối hoặc khiến lifecycle phụ thuộc vào cây UI. Đoạn trên chỉ là **phản ví dụ khái niệm**; những kiểu `Context`, `Room`, `AppDatabase` cần import/định nghĩa nếu muốn chuyển thành mã biên dịch. Cách sửa là tạo database trong hạ tầng ứng dụng, inject DAO vào Repository và để ViewModel quan sát contract của Repository.

### Phản ví dụ 2: ViewModel trả về Room Entity rồi để UI chỉnh sửa

~~~text
Compose lấy NoteEntity từ ViewModel
  → sửa entity mutable ở TextField
  → ghi entity thẳng bằng dao.update(...)
~~~

Hậu quả: UI biết schema database, thay đổi schema lan lên các Composable, và nhiều màn có thể ghi theo những quy tắc khác nhau. Cách sửa: ViewModel giữ **draft UI**, gửi `SaveNote(noteId, title, content)` qua Repository/use case; Repository xác thực và cập nhật data source.

### Phản ví dụ 3: Repository giữ NavController hoặc SnackbarHostState

Repository không nên biết đang ở màn nào, có snackbar nào hoặc back stack ra sao. Nếu lưu thất bại, Repository trả về lỗi/kết quả; **ViewModel** chuyển nó thành state; **Compose** quyết định thông báo hoặc điều hướng.

### Phản ví dụ 4: Sử dụng ViewModel như data source chung cho WorkManager

Worker chạy khi không có Activity, thậm chí sau khi tiến trình được tạo lại. Vì vậy Worker phải đọc dữ liệu bền vững qua Repository/DAO; không nhận ViewModel làm dependency. ViewModel có vòng đời màn hình, không phải nguồn dữ liệu dài hạn.

### Phản ví dụ 5: Tạo domain layer chỉ để mọi phương thức đi qua ba lớp

~~~text
NotesViewModel.getNotes()
   → GetNotesUseCase.execute()
      → NotesRepository.getNotes()
         → NotesDao.getNotes()
~~~

Nếu `GetNotesUseCase` chỉ gọi tiếp mà không thêm quy tắc, đó có thể là lớp trừu tượng không cần thiết ở ứng dụng nhỏ. Domain layer chỉ thật sự có giá trị khi rút ngắn sự phức tạp hoặc tái sử dụng được nghiệp vụ.

## 15. Ranh giới và vòng đời: dữ liệu nào sống được bao lâu?

| Thành phần/trạng thái | Vòng đời chính | Sau xoay máy | Sau process death |
| --- | --- | --- | --- |
| `remember` trong Compose | Khi Composable còn ở composition | Thường mất nếu composition bị tạo lại | Mất |
| `rememberSaveable` | UI state nhỏ được lưu qua cơ chế saved state | Có thể khôi phục khi nền tảng hỗ trợ | Có thể khôi phục trong trường hợp hệ thống lưu state thích hợp, **không bảo đảm với force-stop** |
| `ViewModel` | Theo ViewModelStoreOwner | Thường sống qua cấu hình đổi | Instance cũ mất; tạo mới khi cần |
| `SavedStateHandle` | State nhỏ của ViewModel theo saved state | Hỗ trợ phục hồi | Chỉ khôi phục được khi có saved state hợp lệ |
| `Room` | Dữ liệu đã commit ở vùng lưu trữ của app | Còn | Còn khi app data không bị xóa |
| `WorkManager` | Công việc bền vững do hệ thống điều phối | Tiếp tục theo chính sách | Có thể tiếp tục/được lên lịch lại tùy tình huống và ràng buộc; force-stop có quy tắc riêng |

Đây là lý do **không** dùng `remember` hay `StateFlow` trong ViewModel để thay cho Room. Một trạng thái `isPinned` đã lưu phải trở lại đúng sau khi ứng dụng được tạo lại. Với bản nháp chưa nhấn Save, sản phẩm cần quyết định rõ: chỉ cứu qua cấu hình/process recreation thích hợp hay **autosave draft bền vững** vào Room.

## 16. Quy trình đưa ứng dụng ghi chú từ bản thử nghiệm thành kiến trúc phân lớp

Bắt đầu với một màn ghi chú đang bị “dồn mọi logic vào Compose”. Có thể refactor từng bước:

1. **Viết hợp đồng dữ liệu:** loại dữ liệu UI cần quan sát, thao tác người dùng có thể yêu cầu và các lỗi nghiệp vụ.
2. **Đưa truy cập Room vào DAO/Repository:** không để Composable biết SQL hoặc cách mở database.
3. **Tạo UiState:** phân biệt Loading, Empty/Ready, Error và trạng thái thao tác khi cần.
4. **Đưa xử lý sự kiện vào ViewModel:** gọi Repository từ `viewModelScope`, kiểm soát lỗi và cancellation.
5. **Thu thập state theo lifecycle:** Compose dùng `collectAsStateWithLifecycle`, render và gửi callback.
6. **Tách UI state thuần túy:** dialog đang mở có thể ở Composable; ID ghi chú và bản nháp quan trọng cần phạm vi phù hợp.
7. **Nếu có đồng bộ nền:** lưu pending/outbox trong Room và cho Worker đọc Repository; không dùng Composable làm scheduler.
8. **Thiết lập DI/factory:** cùng một hợp đồng Repository có thể được cung cấp cho ViewModel và Worker.
9. **Kiểm thử theo lớp:** fake Repository cho VM, Room DAO test thật cho SQL, UI test cho Compose, worker test cho retry.
10. **Kiểm thử phát hành:** chạy trên thiết bị và bản tối ưu/đã ký phù hợp trước khi lên Google Play.

**Đừng refactor chỉ để đổi tên package.** Thành công là khi các màn **không còn phụ thuộc trực tiếp vào nguồn dữ liệu** và logic nghiệp vụ có thể được kiểm thử độc lập với vòng đời giao diện.

## 17. Bài thực hành: quyết định trách nhiệm cho ứng dụng ghi chú

**Tình huống.** Ứng dụng học Kotlin có ba ghi chú lưu trong Room:

| ID | Tiêu đề | Đã ghim |
| --- | --- | --- |
| `note-17` | Kotlin và Flow | Không |
| `note-18` | Room cơ bản | Có |
| `note-19` | WorkManager | Không |

Yêu cầu sản phẩm:

- Compose hiển thị danh sách cùng nút ghim bên mỗi hàng.
- Chọn **Ghim** trên `note-17` phải cập nhật **đúng bản ghi** trong Room.
- Xoay thiết bị không được làm mất trạng thái ghim đã lưu.
- Khi không có mạng, người dùng vẫn đọc và sửa ghi chú cục bộ; công việc đồng bộ được xử lý nền khi đủ điều kiện.
- Nếu người dùng mở một ID đã bị xóa, UI hiển thị “Ghi chú không còn tồn tại”, không tạo lại bản ghi ngầm.
- Danh sách cần có Loading/Ready/Failure; quá trình phát hành phải kiểm tra Room migration, tác vụ nền và hiệu năng cuộn.

**Nhiệm vụ:**

1. Xác định thành phần của **UI layer** và **data layer**. Dùng một bảng có cột “Thành phần”, “Trách nhiệm”, “Phụ thuộc được phép”.
2. Vẽ mũi tên cho luồng nhấn `Ghim note-17` từ Compose → ViewModel → Repository → DAO → Room và dữ liệu trả về qua Flow.
3. Đề xuất interface Repository có `observeNotes()` và `togglePinned(noteId)`.
4. Phân biệt **nơi lưu trạng thái đã ghim** với **nơi giữ trạng thái dialog đang mở**.
5. Giải thích vì sao không nên gọi `WorkManager.enqueue()` trong thân Composable khi ứng dụng recomposition.
6. Nêu tối thiểu **sáu testcase** kiểm tra ranh giới kiến trúc; có ít nhất một test với fake Repository và một test với Room thật.
7. Nếu nghiệp vụ cần ghim tối đa năm ghi chú, bạn đặt quy tắc này ở UI, Repository hay use case? Giải thích lựa chọn khi nhiều màn đều có thể ghim.

### Gợi ý tự đối chiếu

| Thành phần | Trách nhiệm | Phụ thuộc được phép |
| --- | --- | --- |
| `NotesScreen` | Hiển thị list, loading, lỗi, nút ghim | `NotesUiState`, callback |
| `NotesViewModel` | Nhận click, tạo state, xử lý lỗi hiển thị | `NotesRepository` hoặc use case |
| `NotesRepository` | Hợp đồng dữ liệu, kiểm tra và điều phối thao tác ghi | DAO, data source, quy tắc nghiệp vụ liên quan |
| `NotesDao` | Câu SQL, entity, transaction | Room |
| `SyncPendingNotesWorker` | Đọc pending/outbox và retry theo ràng buộc | Repository/SyncUseCase, WorkManager |
| `RoomDatabase` | Lưu bền vững entity và bản ghi chờ đồng bộ | Thành phần lưu trữ, không phụ thuộc Composable |

Với click ghim `note-17`, chỉ Room là **nguồn sự thật của `pinned` đã lưu**; ViewModel nhận dữ liệu mới từ Repository và Compose vẽ lại. Trạng thái hộp thoại đang mở có thể là `rememberSaveable` nếu quy mô nhỏ; không cần ghi mọi lần đóng/mở dialog vào Room.

Với luật **tối đa năm ghi chú ghim**, kiểm tra ngay ở UI có thể giúp người dùng nhận thông báo sớm, nhưng **không đủ**: thao tác từ màn khác hoặc Worker vẫn có thể vượt luật. Repository hoặc một use case được dùng chung nên bảo đảm bất biến bằng giao dịch/kiểm tra phù hợp, tránh race condition khi hai thao tác ghim xảy ra gần nhau.

Bộ test tham khảo:

- Repository fake đảo ghim đúng ID và trả `false` nếu không tồn tại.
- DAO Room thật phát dữ liệu mới sau `UPDATE` và không sửa hàng khác.
- ViewModel hiển thị Loading rồi Ready theo fake Flow.
- Compose hiển thị đúng ba hàng và truyền `noteId` khi nhấn ghim.
- Xoay máy: trạng thái đã commit trong Room còn sau Activity recreation.
- Khi Room lỗi, UI hiển thị Failure thay vì đứng ở Loading.
- Khi không có mạng, ghi Room thành công; outbox còn pending và Worker retry theo chính sách.
- Khi nâng ứng dụng, Room migration không làm mất ghi chú.
- Khi có hai yêu cầu ghim đồng thời dưới giới hạn năm, giao dịch không cho phép vượt quy tắc.

### Tự mở rộng

Bổ sung chức năng **“Hoàn thành bài học và ghi lại ghi chú ôn tập”** yêu cầu cập nhật hai bảng trong Room theo cùng một hành động. Hãy quyết định có cần use case không, nên dùng Room transaction ra sao và vì sao không thể thực hiện hai câu ghi độc lập trong `onClick` rồi hy vọng chúng luôn cùng thành công. Đề xuất một trạng thái UI hiển thị lỗi khi giao dịch thất bại và cách thử lại không tạo trùng dữ liệu.

## 18. Tài liệu chính thức

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): nguyên tắc UI layer, data layer và domain layer tùy chọn.
- [Android Developers — Architecture recommendations](https://developer.android.com/topic/architecture/recommendations): phân lớp, Repository, UDF và cách thu thập UI state theo lifecycle.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): state holder, ViewModel và luồng dữ liệu một chiều.
- [Android Developers — State holders and UI state](https://developer.android.com/topic/architecture/ui-layer/stateholders): phân biệt UI state và trách nhiệm chuyển dữ liệu thành thông tin cho màn.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): Repository, data source, threading và main-safe.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room làm nguồn dữ liệu cục bộ và xử lý pending work.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): giữ trạng thái theo vòng đời màn.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): cập nhật trạng thái qua luồng.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity, DAO, Flow và kiểm thử database.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững và các ràng buộc.
- [Android Developers — Hilt and Jetpack](https://developer.android.com/training/dependency-injection/hilt-jetpack): cung cấp dependency cho ViewModel và Worker theo DI.
- [Android Developers — Testing Kotlin flows](https://developer.android.com/kotlin/flow/test): kiểm thử các nguồn và collector dựa trên coroutine.

**Tổng kết:** Phân chia **UI layer** và **data layer** không phải một sơ đồ trang trí. UI nhận state và phát hành động; **ViewModel** chuyển dữ liệu thành `UiState` và xử lý logic cấp màn; **Repository** là ranh giới cung cấp dữ liệu và thực thi quy tắc ứng dụng; **Room DAO** xử lý lưu trữ, còn **WorkManager Worker** thực hiện công việc nền độc lập với sự tồn tại của màn. Giữ hướng phụ thuộc rõ ràng, dùng **Flow/StateFlow** cho luồng dữ liệu một chiều, lưu nguồn sự thật ở tầng dữ liệu và kiểm thử từng trách nhiệm riêng biệt sẽ giúp ứng dụng Kotlin/Compose dễ phát triển, mở rộng và phát hành an toàn hơn.
