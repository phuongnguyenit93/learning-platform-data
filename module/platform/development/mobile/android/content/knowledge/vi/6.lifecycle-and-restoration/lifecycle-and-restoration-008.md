# Tái tạo màn sửa từ mã ghi chú và dữ liệu cục bộ

Một người học đang sửa ghi chú trong ứng dụng Android. Họ xoay điện thoại, chuyển sang ứng dụng khác rồi quay lại, hoặc hệ thống giải phóng tiến trình khi thiếu bộ nhớ. Nếu màn sửa chỉ giữ nguyên đối tượng ghi chú trong bộ nhớ của Activity, giao diện có thể quay về trạng thái trống hoặc mất nội dung vừa nhập. Cách thiết kế bền vững hơn là **giữ định danh ghi chú, đọc lại bản ghi từ dữ liệu cục bộ và phục hồi phần chỉnh sửa chưa lưu theo chính sách rõ ràng**.

Bài học thuộc chương **Vòng đời và phục hồi**, trong bối cảnh phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ví dụ sử dụng **ViewModel** và `StateFlow` để tổ chức trạng thái màn hình, **Room** lưu ghi chú, và **WorkManager** đồng bộ với máy chủ khi có mạng. Trọng tâm là câu hỏi: *sau khi Activity hoặc tiến trình được tạo lại, màn sửa biết phải mở ghi chú nào, lấy dữ liệu ở đâu và xử lý bản nháp chưa lưu như thế nào?*

## 1. Xác định đúng những gì cần phục hồi

Giả sử học viên mở ghi chú có mã `note-17` để chỉnh sửa nội dung bài học. Màn sửa đang hiển thị tiêu đề, nội dung ghi chú, vị trí con trỏ và trạng thái đang lưu.

Các dữ liệu này không có cùng trách nhiệm lưu trữ:

| Loại dữ liệu | Ví dụ | Nguồn phù hợp | Khi cần lấy lại |
| --- | --- | --- | --- |
| **Định danh bản ghi** | `noteId = "note-17"` | Đối số điều hướng và `SavedStateHandle` | Sau khi tạo lại màn, để biết phải truy vấn bản ghi nào |
| **Dữ liệu đã lưu bền vững** | Tiêu đề, nội dung, ngày cập nhật | Room qua Repository | Khi vào màn, xoay máy, ứng dụng khởi động lại hoặc không có mạng |
| **Bản nháp chưa lưu** | Tiêu đề vừa sửa, đoạn đang nhập | `SavedStateHandle` cho dữ liệu nhỏ hoặc bảng draft trong Room cho dữ liệu quan trọng/lớn | Khi màn được tạo lại nhưng thao tác Save chưa hoàn tất |
| **Trạng thái UI thuần túy** | Mở hộp thoại, tab đang chọn, vị trí cuộn | `rememberSaveable` hoặc state UI tương ứng | Sau khi Compose/Activity được tạo lại |
| **Tác vụ nền** | Hàng đợi gửi ghi chú đã lưu lên máy chủ | WorkManager cùng trạng thái đồng bộ bền vững ở tầng dữ liệu | Sau khi ứng dụng rời foreground hoặc tiến trình bị kết thúc |

**Nguyên tắc quan trọng:** Màn sửa không nên dựa vào việc giữ sống một đối tượng `Note` trong bộ nhớ. Chỉ cần **mã định danh đủ ổn định** để Repository đọc lại dữ liệu cục bộ; các giá trị người dùng chưa lưu cần một chiến lược riêng để tránh mất.

### Ba tình huống có thể trông giống nhau nhưng khác về vòng đời

| Tình huống | ViewModel hiện có còn không? | `SavedStateHandle` / `rememberSaveable` | Room |
| --- | --- | --- | --- |
| **Thay đổi cấu hình** như xoay máy, đổi ngôn ngữ, chế độ đa cửa sổ | ViewModel đúng phạm vi thường được giữ qua lần tái tạo Activity | Giá trị đã lưu có thể được khôi phục | Bản ghi vẫn còn |
| **Tiến trình bị hệ thống hủy** khi ứng dụng ở nền | ViewModel cũ mất; hệ thống tạo ViewModel mới khi phục hồi | Có thể khôi phục **saved instance state** nếu hệ thống đã lưu trạng thái thích hợp | Bản ghi đã ghi xuống Room vẫn còn |
| **Ứng dụng bị force-stop, người dùng xóa dữ liệu hoặc luồng khởi chạy hoàn toàn mới** | Không thể dựa vào ViewModel cũ | Không được coi saved state là bảo đảm tồn tại | Dữ liệu Room vẫn còn khi chỉ force-stop; xóa dữ liệu ứng dụng thì không còn |

`SavedStateHandle` **không phải kho lưu trữ bền vững** và không bảo đảm cứu mọi ký tự đã nhập trong mọi kiểu tiến trình bị kết thúc. Với nội dung ghi chú có giá trị cao, cần **Save vào Room** hoặc cơ chế **autosave draft vào Room** theo chính sách sản phẩm.

## 2. Luồng tái tạo màn sửa: noteId → Repository → Room → UI

Ứng dụng không cần truyền toàn bộ đối tượng ghi chú khi điều hướng. Thay vào đó, danh sách ghi chú truyền **mã ghi chú** đến màn sửa; ViewModel nhận mã và đăng ký quan sát bản ghi theo mã đó.

~~~mermaid
flowchart TD
    A["Danh sách ghi chú"] --> B["Điều hướng với noteId"]
    B --> C["SavedStateHandle của màn sửa"]
    C --> D["NoteEditorViewModel"]
    D --> E["NoteRepository.observeNote(noteId)"]
    E --> F["Room: bản ghi đã lưu"]
    F --> G["Flow<Note?>"]
    G --> H["EditorUiState"]
    C --> I["Bản nháp nhỏ chưa lưu"]
    I --> H
    H --> J["Compose collectAsStateWithLifecycle"]
    J --> K["Màn sửa được tái tạo"]
    K --> L["Người dùng nhấn Lưu"]
    L --> M["Repository ghi Room"]
    M --> F
~~~

Khi bị tái tạo:

1. Hệ thống hoặc Navigation tạo lại điểm đến của màn sửa với `noteId` đã được lưu trong đối số điều hướng.
2. ViewModel mới nhận `noteId` qua `SavedStateHandle`.
3. Repository quan sát ghi chú tương ứng từ Room. Trong khi truy vấn, UI hiển thị `Loading`.
4. Khi có bản ghi, UI hiển thị bản lưu gần nhất; nếu còn một bản nháp nhỏ được phục hồi, bản nháp **ưu tiên hiển thị** ở những trường người dùng đã chỉnh sửa.
5. Khi người dùng nhấn **Lưu**, Repository ghi bản mới vào Room và phát lại giá trị mới qua `Flow`. Nếu cần đồng bộ, tầng dữ liệu ghi nhận công việc đang chờ và lên lịch WorkManager.
6. Nếu ID không còn tồn tại hoặc người dùng không được phép truy cập, màn hình hiển thị kết quả phù hợp thay vì tạo một ghi chú rỗng rồi lưu nhầm.

**Room là nguồn dữ liệu bền vững trên thiết bị** cho bản đã lưu. Không mạng chỉ ảnh hưởng việc liên hệ máy chủ; đọc bản ghi đã có trong Room không đòi hỏi kết nối.

## 3. Chỉ điều hướng bằng mã ghi chú

Một tuyến điều hướng minh họa với Navigation Compose:

~~~kotlin
// Nằm trong mã điều hướng có NavController.
import android.net.Uri

fun openNoteEditor(navController: NavController, noteId: String) {
    require(noteId.isNotBlank())
    navController.navigate(
        "notes/" + Uri.encode(noteId) + "/edit"
    )
}
~~~

Trong đồ thị điều hướng:

~~~kotlin
// Đoạn minh họa nằm bên trong NavHost(...).
composable("notes/{noteId}/edit") { entry ->
    // ViewModel phải được tạo trong phạm vi NavBackStackEntry của đích này.
    // Cung cấp NoteRepository qua ViewModelFactory hoặc DI.
    // NoteEditorRoute(viewModel = ...)
}
~~~

`Uri.encode(noteId)` giúp một mã có ký tự đặc biệt không vô tình bị hiểu thành dấu phân cách của tuyến đường. Nếu định danh có thể chứa dữ liệu nhạy cảm, tránh gắn bí mật trực tiếp vào URL/route và log; trong ứng dụng thực, thường dùng một mã định danh không chứa thông tin riêng tư.

Khi ViewModel được tạo với owner là **NavBackStackEntry** của đích có `{noteId}`, Navigation cung cấp đối số vào `SavedStateHandle` của ViewModel (tùy cơ chế tạo ViewModel/framework đang dùng). Không nên dùng một singleton ViewModel cho tất cả ghi chú nếu bản nháp và trạng thái của chúng phải tách riêng.

**Không truyền object Room entity qua Intent/Bundle chỉ để khôi phục màn.** Đối tượng có thể lớn, nhanh lỗi thời và khiến việc đồng bộ với dữ liệu cập nhật khó kiểm soát. Truyền `noteId` rồi truy vấn lại giúp màn phản ánh trạng thái hiện có.

## 4. Thiết kế Room entity, DAO và Repository

Ví dụ đơn giản gồm ba trường nội dung và một mốc thời gian. Các annotation của Room chỉ ra cách lưu bản ghi; mã dưới đây tập trung vào dòng dữ liệu, không bao gồm cấu hình database/module hay migration:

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
    val content: String,
    val updatedAtMillis: Long
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM study_notes WHERE id = :noteId")
    fun observeById(noteId: String): Flow<NoteEntity?>

    @Query(
        """
        UPDATE study_notes
        SET title = :title,
            content = :content,
            updatedAtMillis = :updatedAtMillis
        WHERE id = :noteId
        """
    )
    suspend fun updateContent(
        noteId: String,
        title: String,
        content: String,
        updatedAtMillis: Long
    ): Int
}

class NoteRepository(private val noteDao: NoteDao) {
    fun observeNote(noteId: String): Flow<NoteEntity?> =
        noteDao.observeById(noteId)

    suspend fun saveContent(
        noteId: String,
        title: String,
        content: String,
        updatedAtMillis: Long
    ): Boolean =
        noteDao.updateContent(
            noteId = noteId,
            title = title,
            content = content,
            updatedAtMillis = updatedAtMillis
        ) == 1
}
~~~

**Những quyết định được thể hiện trong ví dụ:**

- `@PrimaryKey` dùng mã `id` làm khóa duy nhất; cùng một ID truy vấn đúng bản ghi, dù Activity mới được tạo.
- `Flow<NoteEntity?>` phát bản ghi ban đầu và các lần thay đổi được Room quan sát; `null` sau khi truy vấn xong nghĩa là bản ghi không tồn tại.
- `UPDATE ... WHERE id = :noteId` chỉ sửa bản ghi đang chọn. Kết quả `Int` là số hàng được cập nhật; trả về `false` nếu không có hàng tương ứng, giúp ngăn việc lưu nhầm vào một ghi chú đã bị xóa.
- `updatedAtMillis` thể hiện thời gian lưu cục bộ theo quy ước của ứng dụng. Đồng hồ thiết bị có thể sai; đừng dùng riêng nó để quyết định xung đột đồng bộ đa thiết bị.
- Đoạn này **chưa giải quyết cập nhật đồng thời**. Nếu hai thiết bị cùng sửa một ghi chú, cần bổ sung version/revision, kiểm soát xung đột hoặc quy tắc hợp nhất ở Repository/server, thay vì luôn ghi đè bản cuối.

Trong ứng dụng nhiều tài khoản, truy vấn phải được ràng buộc theo **chủ sở hữu/tài khoản hiện hành** hoặc phân vùng dữ liệu phù hợp, và backend phải kiểm tra quyền. Có `noteId` hợp lệ không đồng nghĩa người dùng được quyền đọc ghi chú.

## 5. Thiết kế state rõ ràng: Loading, NotFound và Ready

Màn sửa cần phân biệt ít nhất ba trạng thái:

~~~kotlin
sealed interface EditorUiState {
    data object Loading : EditorUiState
    data object NotFound : EditorUiState

    data class Ready(
        val id: String,
        val title: String,
        val content: String,
        val isDirty: Boolean,
        val saveStatus: SaveStatus
    ) : EditorUiState
}

enum class SaveStatus {
    IDLE,
    SAVING,
    FAILED
}
~~~

- `Loading`: chưa nhận được kết quả truy vấn Room. Tránh vội xem ghi chú là “không có” trong lúc đang tải.
- `NotFound`: Room đã trả kết quả nhưng không có bản ghi theo mã yêu cầu. UI có thể hiển thị thông báo và nút trở về.
- `Ready`: hiển thị nội dung đã lưu, hoặc bản nháp chưa lưu được phục hồi; `isDirty` cho biết đang khác bản lưu trong Room.
- `SaveStatus`: phân biệt khi đang lưu và lưu thất bại để tránh người dùng nhấn Save lặp liên tục.

Khi Room lỗi I/O hoặc schema/migration, ứng dụng thực cần thêm trạng thái `Error` riêng. **Không biến mọi lỗi đọc Room thành `NotFound`** vì “không truy cập được dữ liệu” và “bản ghi không tồn tại” là hai trường hợp khác nhau.

## 6. ViewModel nhận noteId và phục hồi bản nháp nhỏ

Một cách đơn giản là dùng `SavedStateHandle` giữ **định danh** cùng các **trường người dùng đang sửa**. Các trường draft có kiểu nullable: `null` nghĩa là chưa có thay đổi cục bộ cho trường đó và UI lấy từ Room; chuỗi rỗng `""` vẫn là một bản nháp hợp lệ khi người dùng vừa xóa hết ký tự.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: NoteRepository
) : ViewModel() {

    private val noteId: String =
        requireNotNull(savedStateHandle["noteId"]) {
            "Thiếu noteId trong đối số điều hướng"
        }

    private val draftTitle =
        savedStateHandle.getStateFlow<String?>("draft_title", null)

    private val draftContent =
        savedStateHandle.getStateFlow<String?>("draft_content", null)

    private val saveStatus = MutableStateFlow(SaveStatus.IDLE)

    val uiState: StateFlow<EditorUiState> = combine(
        repository.observeNote(noteId),
        draftTitle,
        draftContent,
        saveStatus
    ) { note, titleDraft, contentDraft, currentSaveStatus ->

        if (note == null) {
            EditorUiState.NotFound
        } else {
            val title = titleDraft ?: note.title
            val content = contentDraft ?: note.content

            EditorUiState.Ready(
                id = note.id,
                title = title,
                content = content,
                isDirty = title != note.title ||
                          content != note.content,
                saveStatus = currentSaveStatus
            )
        }
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = EditorUiState.Loading
    )

    fun onTitleChanged(value: String) {
        if (saveStatus.value == SaveStatus.SAVING) return
        savedStateHandle["draft_title"] = value
        saveStatus.value = SaveStatus.IDLE
    }

    fun onContentChanged(value: String) {
        if (saveStatus.value == SaveStatus.SAVING) return
        savedStateHandle["draft_content"] = value
        saveStatus.value = SaveStatus.IDLE
    }

    fun save() {
        val ready = uiState.value as? EditorUiState.Ready ?: return
        if (!ready.isDirty || saveStatus.value == SaveStatus.SAVING) return

        // Lấy snapshot ngay lúc người dùng chọn Lưu.
        val titleToSave = ready.title
        val contentToSave = ready.content

        viewModelScope.launch {
            saveStatus.value = SaveStatus.SAVING
            try {
                val saved = repository.saveContent(
                    noteId = noteId,
                    title = titleToSave,
                    content = contentToSave,
                    updatedAtMillis = System.currentTimeMillis()
                )

                if (saved) {
                    savedStateHandle["draft_title"] = null
                    savedStateHandle["draft_content"] = null
                    saveStatus.value = SaveStatus.IDLE
                } else {
                    saveStatus.value = SaveStatus.FAILED
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                // Bản nháp vẫn giữ lại để có thể thử lưu lại.
                saveStatus.value = SaveStatus.FAILED
            }
        }
    }
}
~~~

Mẫu trên giả định ViewModel được cấp đúng `NoteRepository` qua factory hoặc dependency injection và `SavedStateHandle` nhận `noteId` từ Navigation. Các import/phiên bản phụ thuộc AndroidX phải được cấu hình trong dự án.

### Vì sao kết hợp dữ liệu Room và SavedStateHandle?

Với `note-17`:

1. Room lưu `title = "Room cơ bản"`.
2. Người học nhập `"Room và Flow"`; `onTitleChanged` ghi một bản nháp ngắn vào `SavedStateHandle`, nên UI dùng `"Room và Flow"` dù Room vẫn là `"Room cơ bản"`.
3. Xoay máy: ViewModel thường vẫn tồn tại; màn Compose quan sát lại cùng luồng.
4. Nếu hệ thống lưu được saved instance state rồi hủy tiến trình nền, ViewModel mới có thể nhận lại `noteId` và `draft_title` từ `SavedStateHandle`, sau đó truy vấn Room để dựng lại màn.
5. Nhấn Save thành công: DAO cập nhật Room rồi ViewModel bỏ giá trị draft nhỏ; các lần mở sau nhận dữ liệu mới từ Room.

**Giới hạn của ví dụ:** `SavedStateHandle` phù hợp với các giá trị nhỏ, ví dụ mã ghi chú, ô tiêu đề hoặc nháp ngắn. Không nên đưa toàn bộ nội dung dài, ảnh, byte array hay danh sách lớn vào saved state vì giới hạn kích thước giao dịch trạng thái Android và vì saved state **không thay thế cơ chế lưu bền vững**. Ví dụ còn đơn giản hóa xử lý lỗi và cập nhật đồng thời; trong sản phẩm cần thêm thông báo lỗi cụ thể và xử lý bất đồng khi dữ liệu Room thay đổi từ nguồn khác trong lúc người dùng sửa.

**Giới hạn đồng thời trong đoạn code:** Trong lúc `saveStatus == SAVING`, thao tác sửa mới bị chặn. UI ở phần sau cũng tắt ô nhập trong lúc lưu. Điều này tránh xóa nhầm bản nháp mới khi save hoàn tất. Tùy trải nghiệm sản phẩm, có thể cho phép nhập tiếp nhưng phải theo dõi snapshot nào được lưu và chỉ xóa những thay đổi tương ứng; không xóa toàn bộ draft một cách vô điều kiện.

Một hiện tượng cần chú ý khi triển khai thực: Room có thể phát snapshot mới **sau** khi hàm ghi trả về. Khi xóa draft ngay, UI có thể thoáng hiển thị bản lưu cũ trước khi quan sát bản mới. Nếu điều đó ảnh hưởng trải nghiệm, duy trì snapshot vừa lưu trong state cho tới khi luồng Room xác nhận, hoặc dùng cơ chế state đồng bộ kết quả ghi một cách có kiểm soát.

## 7. Compose chỉ quan sát state và phát sự kiện

Màn hình Compose thu thập `uiState` theo vòng đời. TextField sử dụng giá trị trong `Ready`, gửi sự kiện nhập liệu lại ViewModel và tắt thao tác khi đang lưu:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        EditorUiState.Loading -> {
            CircularProgressIndicator()
        }

        EditorUiState.NotFound -> {
            Text("Không tìm thấy ghi chú hoặc ghi chú đã bị xóa.")
        }

        is EditorUiState.Ready -> {
            val saving = current.saveStatus == SaveStatus.SAVING

            Column {
                OutlinedTextField(
                    value = current.title,
                    onValueChange = viewModel::onTitleChanged,
                    enabled = !saving,
                    label = { Text("Tiêu đề") }
                )
                OutlinedTextField(
                    value = current.content,
                    onValueChange = viewModel::onContentChanged,
                    enabled = !saving,
                    label = { Text("Nội dung") }
                )
                Button(
                    onClick = viewModel::save,
                    enabled = current.isDirty && !saving
                ) {
                    Text(if (saving) "Đang lưu..." else "Lưu ghi chú")
                }

                if (current.saveStatus == SaveStatus.FAILED) {
                    Text("Lưu chưa thành công. Hãy thử lại.")
                }
            }
        }
    }
}
~~~

`collectAsStateWithLifecycle()` yêu cầu phụ thuộc `androidx.lifecycle:lifecycle-runtime-compose`. Hàm này thu thập `StateFlow` phù hợp với vòng đời Activity/Fragment, tránh duy trì việc thu thập UI không cần thiết khi màn không hoạt động. ViewModel vẫn quản lý đối tượng luồng theo phạm vi của nó; **thu thập theo vòng đời không tự biến dữ liệu chưa lưu thành dữ liệu bền vững**.

Đừng khởi tạo `NoteRepository` và chạy truy vấn Room trực tiếp trong body của Composable mỗi lần recomposition. Compose là nơi **render trạng thái** và gửi hành động; Repository/Room và ViewModel là nơi định tuyến dữ liệu, kiểm soát lưu, lỗi và đồng bộ.

### Xử lý nút Back khi đang có bản nháp

Nếu người dùng rời màn khi `isDirty = true`, cần chính sách rõ ràng:

- **Save rõ ràng:** hỏi "Lưu, bỏ thay đổi hay tiếp tục sửa?" trước khi đóng màn. Nếu bỏ thay đổi, xóa draft của entry; không tự sửa Room.
- **Autosave draft bền vững:** ghi nội dung nháp theo debounce xuống bảng riêng, cho phép rời màn mà không mất; phân biệt nháp với bản ghi đã xác nhận.
- **Lưu tức thì:** mỗi thay đổi hợp lệ được ghi xuống Room theo chiến lược sản phẩm; cần xử lý debounce/giao dịch và các thay đổi đồng thời.

Nếu điều hướng trở lại danh sách làm `NavBackStackEntry` của màn sửa bị pop khỏi stack, ViewModel và saved state scoped với entry đó thường bị hủy. Do vậy **không thể coi nút Back như một cam kết rằng draft trong SavedStateHandle sẽ tồn tại đến lần mở tiếp theo**. Với yêu cầu "đang sửa dở, mai quay lại làm tiếp", phải lưu nháp vào Room hoặc kho bền vững.

## 8. Khi nào cần autosave bản nháp vào Room?

Ghi chú thường dài và có giá trị với người học. Lưu nháp chỉ bằng `SavedStateHandle` có thể đủ cho ví dụ hoặc ô nhập ngắn, nhưng sản phẩm thực thường cần chiến lược bền vững hơn.

Một thiết kế mở rộng:

~~~text
study_notes
- id
- title
- content
- updated_at_millis
- sync_state

note_drafts
- note_id             (khóa tham chiếu tới ghi chú)
- title_draft
- content_draft
- base_revision       (revision của bản lưu lúc bắt đầu sửa)
- last_edited_at_millis
~~~

Đây là **sơ đồ dữ liệu khái niệm**, không phải Room schema đã triển khai. Tùy nghiệp vụ, có thể dùng một bảng với cờ trạng thái hoặc bảng nháp riêng. Không phải lúc nào cũng cần giữ một draft cho mọi ghi chú.

Luồng autosave thường có dạng:

~~~mermaid
flowchart LR
    A["Người dùng nhập"] --> B["StateFlow bản nháp"]
    B --> C["Debounce + kiểm tra"]
    C --> D["Room: lưu draft bền vững"]
    D --> E["Khi khởi động lại: đọc draft theo noteId"]
    E --> F["Hiển thị draft và đánh dấu chưa gửi"]
    F --> G["Lưu/Xác nhận"]
    G --> H["Room: cập nhật ghi chú chính"]
    H --> I["Đưa thay đổi vào hàng đợi đồng bộ"]
~~~

**Debounce** giới hạn tần suất ghi sau khi người dùng tạm ngừng gõ, nhưng không thể bảo đảm mọi ký tự cuối cùng đã được ghi nếu tiến trình bị kết thúc ngay sau thao tác nhập. Nếu yêu cầu không mất nội dung nghiêm ngặt, cần cơ chế commit và trạng thái xác nhận lưu phù hợp; UI nên thể hiện "đang lưu nháp" / "đã lưu nháp" / "lỗi lưu", để người dùng hiểu đâu là dữ liệu bền vững.

Với bản nháp có thể chứa dữ liệu cá nhân, cần kiểm soát quyền truy cập dữ liệu cục bộ, việc đăng xuất/xóa tài khoản và quy tắc dọn các draft cũ. Không tự đồng bộ mọi ký tự nháp lên server nếu đó không phải chính sách người dùng đã biết.

## 9. Phối hợp với WorkManager khi thiết bị offline

Khôi phục màn sửa và đồng bộ lên server là hai trách nhiệm khác nhau:

- **Room** cung cấp bản ghi cục bộ ngay cả lúc không có mạng.
- **ViewModel** dựng màn từ `noteId`, trạng thái Room và bản nháp còn tồn tại.
- **WorkManager** xử lý đồng bộ có thể trì hoãn, thử lại và chịu giới hạn của hệ điều hành; nó không "giữ màn sửa sống" và không phải nơi lưu trạng thái UI.

Ví dụ, người học bấm Save khi offline. Repository nên ghi thay đổi vào Room trước, sau đó đảm bảo thay đổi được **đánh dấu chờ đồng bộ** hoặc ghi vào hàng đợi dữ liệu bền vững. Worker gửi các thay đổi đó lên máy chủ khi mạng đáp ứng ràng buộc. Khi người dùng mở lại màn sau khi bị hệ thống kết thúc tiến trình, UI vẫn thấy bản ghi mới từ Room dù chưa có phản hồi từ server.

Để tránh mất công việc nếu tiến trình kết thúc **giữa lúc ghi Room và enqueue WorkManager**, có thể lưu một **outbox** trong cùng giao dịch với bản ghi, rồi cho Worker hoặc quá trình khởi động rà lại các mục chưa gửi. Worker cần idempotency, thử lại và cách giải quyết xung đột phù hợp. `WorkManager` không bảo đảm tác vụ chạy ngay khi mạng trở lại và cũng không tự giải quyết việc hai thiết bị sửa cùng ghi chú.

## 10. Những trường hợp cạnh và cách xử lý

| Tình huống | Điều có thể xảy ra | Hành vi nên thiết kế |
| --- | --- | --- |
| Mã ghi chú trong route trống hoặc sai định dạng | ViewModel không xác định được bản ghi | Xác thực định dạng tại điểm điều hướng; thể hiện màn lỗi an toàn, không cố tạo ghi chú mới |
| Ghi chú bị xóa ở Room khi màn đang mở | `Flow` phát `null` | Hiển thị `NotFound`, hỏi giữ bản nháp nếu cần, không lưu đè vào ID đã xóa |
| Người dùng đổi tài khoản | ID cũ có thể thuộc tài khoản khác | Thay nguồn dữ liệu theo phiên đăng nhập, lọc Room theo chủ sở hữu và xác thực quyền server |
| Xoay máy nhiều lần trong lúc nhập | Composable được tạo lại | ViewModel đúng scope tiếp tục phát state; con trỏ/scroll lưu bằng cơ chế UI phù hợp |
| Tiến trình bị hệ thống hủy khi ở nền | Đối tượng trong RAM mất | Mở lại từ `noteId`, đọc Room và phục hồi saved state nếu có |
| Force-stop hoặc thoát hẳn rồi mở lại | Saved instance state có thể không còn | Phục hồi bản đã lưu hoặc draft bền vững ở Room |
| Không có mạng | Không thể hỏi server ngay | Hiển thị bản cục bộ và trạng thái đồng bộ; tránh chặn màn sửa chỉ vì offline |
| Hai phiên bản ghi chú được sửa song song | Save cũ có thể đè nội dung mới | Dùng `revision`/ETag hoặc chiến lược giải quyết xung đột |
| Room migration lỗi sau nâng cấp ứng dụng | Không truy vấn được ghi chú | Có migration được kiểm thử; hiển thị lỗi phù hợp, không tự xóa DB để "sửa" |
| Nội dung draft rất lớn | Bundle saved state có thể vượt giới hạn | Lưu draft xuống Room; giữ trong saved state chỉ mã/giá trị nhỏ |
| App khởi tạo lại khi đang có Save | Coroutine của ViewModel cũ có thể bị hủy | Chỉ coi lưu hoàn tất khi Room commit; truy vấn Room lại và hiển thị trạng thái thực |
| Mở hai ghi chú `note-17` và `note-18` trong các entry khác nhau | Draft có thể lẫn nếu dùng state dùng chung | Scope ViewModel/draft theo destination và khóa `noteId` |

Nếu cần theo dõi sửa đổi đồng thời, thêm `revision` vào bản ghi và cập nhật theo điều kiện `WHERE id = :id AND revision = :expectedRevision`. Khi số hàng cập nhật bằng `0`, cần phân biệt ghi chú đã xóa với xung đột phiên bản; không âm thầm ghi đè. Với đồng bộ từ server, nên có version/ETag hoặc metadata đáng tin cậy hơn đồng hồ thiết bị đơn thuần.

## 11. Kiểm thử phục hồi màn sửa

Một bài kiểm thử đúng phải kiểm tra **dữ liệu nào tồn tại sau từng loại sự kiện**, thay vì chỉ xem Activity có crash hay không.

| Kịch bản | Các bước chính | Kết quả mong đợi |
| --- | --- | --- |
| **Vào màn từ danh sách** | Tạo `note-17` trong Room, mở bằng route mang ID | Loading → Ready; hiển thị đúng tiêu đề/nội dung từ Room |
| **ID không tồn tại** | Mở route với `note-missing` | Hiển thị NotFound; không tạo bản ghi rỗng |
| **Xoay màn** | Nhập vài ký tự chưa lưu rồi xoay máy | Nội dung đang nhập còn nhờ ViewModel đúng scope/saved state, không bị ghi thành bản đã lưu |
| **Tạo lại Activity** | Bật "Don't keep activities" trong Developer options, đưa app ra nền rồi quay lại | Đối số ID và trạng thái phù hợp được khôi phục khi nền tảng cung cấp saved state |
| **Tiến trình bị hệ thống hủy** | Đưa app ra nền, mô phỏng/hỗ trợ kiểm thử process death theo công cụ phù hợp | Mở lại đúng ghi chú; dữ liệu đã lưu trong Room còn, draft nhỏ chỉ được kỳ vọng khi saved state tồn tại |
| **Lưu rồi mất mạng** | Save khi offline, rời màn, mở lại | Room vẫn chứa bản mới; trạng thái đồng bộ chờ được duy trì |
| **Save thất bại** | Giả lập lỗi ghi DB | Hiển thị thất bại, giữ draft, không thông báo "đã lưu" sai |
| **Lưu bản đã bị xóa** | Xóa `note-17` rồi nhấn Save | DAO cập nhật 0 dòng; UI không tạo bản ghi sai |
| **Chuyển nhanh hai ghi chú** | Mở `note-17`, nhập draft, chuyển sang `note-18` | Mỗi entry nhận dữ liệu đúng ID; không trộn nội dung |
| **Đăng xuất/đổi tài khoản** | Đang ở màn sửa rồi đổi tài khoản | Không hiện ghi chú thuộc tài khoản trước nếu không được phép |
| **Nâng phiên bản ứng dụng** | Cài bản cũ, tạo ghi chú, nâng bản có Room migration | Ghi chú, ID và nội dung được giữ; mở màn sửa được sau migration |

Một số công cụ giả lập vòng đời:

- Xoay thiết bị/máy ảo để kiểm tra *configuration change*.
- Bật tùy chọn **Don't keep activities** để thử Activity bị hủy khi rời foreground. **Đây không tương đương hoàn toàn với process death**; không dùng kết quả này làm bằng chứng duy nhất.
- Dùng công cụ kiểm thử Android được thiết kế để mô phỏng **system-initiated process death** khi ứng dụng ở nền, đồng thời quan sát trạng thái được hệ thống lưu. Lệnh **force-stop** có hành vi khác, không nên coi là phép thay thế hoàn hảo.
- Kiểm tra dữ liệu trong Room hoặc truy vấn qua Repository sau khi mở lại; đừng chỉ kiểm tra TextField đang hiển thị chữ vì chữ có thể vẫn nằm trong RAM ở lần thử đó.

Với tự động hóa, có thể viết unit test cho lớp chuyển đổi `NoteEntity → EditorUiState`, kiểm thử Room DAO, và kiểm thử Compose UI cho các trạng thái Loading/Ready/NotFound. Kiểm thử nâng cấp DB và quá trình phục hồi thực nên chạy trên thiết bị hoặc emulator.

## 12. Bài thực hành có đáp án tự đối chiếu

**Đề bài.** Một ứng dụng học ngoại tuyến có bản ghi sau trong Room:

| Trường | Giá trị |
| --- | --- |
| `id` | `note-17` |
| `title` | `Room cơ bản` |
| `content` | `Room lưu ghi chú khi mất mạng.` |
| `updatedAtMillis` | `1_700_000_000_000L` |

Người dùng mở `notes/note-17/edit`, đổi tiêu đề thành **"Room và StateFlow"** và nhập thêm nội dung, nhưng **chưa nhấn Lưu**. Sau đó xảy ra các trường hợp độc lập:

1. Người dùng xoay thiết bị.
2. Ứng dụng ra nền; hệ thống lưu trạng thái và sau đó kết thúc tiến trình; người dùng quay lại từ tác vụ cũ.
3. Người dùng force-stop ứng dụng, rồi mở lại từ launcher.
4. Người dùng nhấn Save thành công khi offline, sau đó đóng ứng dụng rồi mở lại.
5. Một tiến trình khác xóa `note-17` khỏi Room trước khi người dùng lưu.

Hãy trả lời:

- Màn cần giữ **mã gì** để truy vấn lại dữ liệu?
- Trong từng tình huống, nguồn dữ liệu nào được ưu tiên: ViewModel còn sống, `SavedStateHandle`, Room hay draft bền vững?
- Điều gì bảo đảm bản nháp chưa lưu vẫn còn sau force-stop?
- Khi `UPDATE ... WHERE id = :noteId` trả về 0, ứng dụng nên xử lý thế nào?
- WorkManager có nên giữ nội dung TextField chưa lưu thay cho Room không?

### Gợi ý tự đối chiếu

1. **Xoay thiết bị:** Giữ `noteId = "note-17"` và ViewModel theo đúng scope; các trường nháp đang giữ trong ViewModel/SavedStateHandle vẫn có thể hiển thị. Room vẫn giữ tiêu đề cũ cho tới khi Save.
2. **System process death sau khi saved state được lưu:** ViewModel được tạo lại; `noteId` và bản nháp **nhỏ đã được đưa vào saved state** có thể khôi phục, kết hợp với Room. Nếu saved state không có hoặc không được lưu kịp, giao diện lấy dữ liệu bền vững từ Room.
3. **Force-stop rồi mở mới:** Không được kỳ vọng saved state còn. Muốn chắc chắn giữ nháp chưa lưu, phải có cơ chế ghi draft bền vững (ví dụ bảng `note_drafts` trong Room). Nếu không có, chỉ bản `title = "Room cơ bản"` đã lưu được đảm bảo có trong Room.
4. **Save thành công khi offline:** DAO đã cập nhật Room thành tiêu đề mới và nội dung tương ứng; mở lại sẽ đọc đúng dữ liệu này dù WorkManager chưa đồng bộ lên server.
5. **Bản ghi bị xóa:** DAO trả về `0`, ViewModel báo lỗi hoặc NotFound và tránh ghi lại bằng ID cũ. Nếu nghiệp vụ cho phép khôi phục bản đã xóa, phải là một thao tác riêng có xác nhận.
6. **WorkManager:** Không giữ state TextField; nó dùng dữ liệu bền vững đã lưu, trạng thái hàng đợi và ràng buộc chạy nền để đồng bộ khi phù hợp.

### Tự mở rộng

Thiết kế thêm trường `revision: Long` trên `NoteEntity`. Đề xuất câu lệnh Room `UPDATE` chỉ chấp nhận ghi khi `revision` hiện tại bằng `expectedRevision` của bản mà người dùng bắt đầu sửa, rồi tăng `revision` một đơn vị. Giải thích vì sao cách này giúp phát hiện người khác đã sửa ghi chú trong lúc màn chỉnh sửa đang mở.

## 13. Tài liệu chính thức nên tra cứu

- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): phân biệt ViewModel, saved instance state và lưu trữ bền vững.
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): nhận đối số và khôi phục trạng thái nhỏ khi tạo lại ViewModel.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): vòng đời và phạm vi của ViewModel.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quản lý, quan sát và lưu UI state.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): truyền ID và điều hướng giữa màn hình.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu bằng entity/DAO, truy vấn bất đồng bộ.
- [Android Developers — Collect flows in a lifecycle-aware manner](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): StateFlow, ViewModel và vòng đời.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room làm dữ liệu cục bộ và đồng bộ qua WorkManager.

**Điểm cần nhớ:** giữ **`noteId`** để biết đang sửa gì, lấy **nội dung đã lưu từ Room** để dựng lại màn và dùng **ViewModel/StateFlow** để phát trạng thái cho Compose. `SavedStateHandle` chỉ phù hợp với lượng nhỏ trạng thái tạm có thể cứu khi hệ thống phục hồi. Nếu bản nháp dài hoặc bắt buộc không mất sau khi ứng dụng thoát và khởi chạy mới, hãy **lưu draft vào Room** theo chính sách rõ ràng, rồi giao việc đồng bộ bền vững cho WorkManager.
