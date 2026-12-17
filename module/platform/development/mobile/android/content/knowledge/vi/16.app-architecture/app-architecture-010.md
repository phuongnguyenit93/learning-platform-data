# Vẽ đường đi của thao tác lưu ghi chú trong kiến trúc sổ tay

## 1. Bài toán: nhấn “Lưu ghi chú” thì điều gì xảy ra?

Bạn đang xây dựng **ứng dụng sổ tay học tập** trên Android bằng **Kotlin và Jetpack Compose**. Người học mở ghi chú `note-42`, sửa tiêu đề, gõ nội dung và nhấn **Lưu**. Thiết bị có thể đang mất mạng. Một thao tác nhỏ ở giao diện thực tế liên quan đến nhiều tầng:

- **Compose** nhận thao tác nhấn, hiển thị trạng thái đang lưu và phản hồi kết quả.
- **ViewModel** giữ bản nháp của màn hình, điều phối coroutine và chuyển sự kiện thành lời gọi nghiệp vụ.
- **Repository** cung cấp một hợp đồng lưu ghi chú, quyết định dữ liệu phải được ghi ở đâu.
- **Room** ghi dữ liệu bền vững trên thiết bị và phát thay đổi qua `Flow`.
- **WorkManager** thực hiện đồng bộ với máy chủ khi có mạng, nếu ứng dụng có yêu cầu đồng bộ offline-first.

Bài này thuộc chương **Kiến trúc ứng dụng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, với bối cảnh phát triển Android bằng Kotlin/Compose, tổ chức UI bằng ViewModel và luồng dữ liệu, dùng Room cho dữ liệu cục bộ, WorkManager cho tác vụ nền, kiểm thử thiết bị, quan sát hiệu năng và phát hành qua Google Play.

**Mục tiêu của bài học không chỉ là viết hàm `save()`, mà là vẽ được đường đi của một thao tác xuyên qua các tầng, chỉ rõ thời điểm dữ liệu bền vững, nguồn thông báo kết quả, cách xử lý lỗi và điểm bắt đầu đồng bộ.**

Sau bài này, bạn có thể:

1. Vẽ **đường lệnh** từ nhấn nút đến Room và **đường dữ liệu** từ Room Flow quay lại Compose.
2. Phân biệt kết quả **đã lưu cục bộ** với kết quả **đã đồng bộ lên server**.
3. Chỉ ra trách nhiệm của UI, ViewModel, repository, DAO, database, scheduler và worker.
4. Thiết kế state, ID và phiên bản ghi chú để tránh ghi đè sai khi người dùng sửa liên tiếp.
5. Nêu cách bảo toàn dữ liệu khi mất mạng, xoay màn hình và hệ thống kết thúc tiến trình.
6. Kiểm thử từng ranh giới kiến trúc và giải thích một sơ đồ sequence diagram cho toàn bộ thao tác.

## 2. Bắt đầu bằng hợp đồng nghiệp vụ, không bắt đầu bằng tên lớp

Trước khi vẽ, chốt yêu cầu rõ ràng cho thao tác **Lưu**:

- Người học nhập **tiêu đề** và **nội dung** của ghi chú đã có ID ổn định.
- Khi nhấn Lưu, ứng dụng ghi **bản nội dung được chốt tại thời điểm nhấn** vào Room.
- Chỉ sau khi giao dịch Room thành công, UI mới được nói **“Đã lưu trên thiết bị”**.
- Nếu mạng không khả dụng, dữ liệu vẫn phải ở Room; việc đồng bộ được để ở trạng thái **chờ gửi**.
- Nếu kết nối trở lại, WorkManager thực hiện đồng bộ theo ràng buộc và chính sách retry.
- Nếu người dùng tiếp tục sửa trong lúc đang lưu, phiên bản cũ hoàn thành **không được xóa trạng thái chưa lưu của phiên bản mới**.
- Nếu tiến trình bị hệ thống kết thúc sau khi Room đã commit, ghi chú vẫn còn khi ứng dụng mở lại.
- Không có yêu cầu phải chờ server xác nhận trước khi người dùng tiếp tục soạn thảo.

Những điều trên xác định **nghĩa của từ “đã lưu”**. Trong bài này:

| Nhãn UI | Điều kiện thực sự |
| --- | --- |
| **Chưa lưu** | Nội dung đang chỉnh khác nội dung đã lưu bền vững |
| **Đang lưu** | Một lệnh ghi Room đang được xử lý |
| **Đã lưu trên thiết bị** | Giao dịch Room thành công cho bản nháp đã gửi |
| **Chờ đồng bộ** | Room đã lưu nhưng chưa được server xác nhận cho phiên bản hiện tại |
| **Đã đồng bộ** | Server xác nhận phiên bản tương ứng và trạng thái Room được cập nhật hợp lệ |
| **Lưu thất bại** | Bản nháp chưa được ghi thành công vào Room; UI phải giữ bản nháp và cho phép thử lại |

**Không** hiển thị “Đã đồng bộ” chỉ vì `dao.upsert()` không ném lỗi. Cũng **không** dùng animation checkmark hoặc callback đóng bàn phím làm bằng chứng lưu dữ liệu.

## 3. Phân vai các tầng trong kiến trúc sổ tay

| Thành phần | Trách nhiệm chính | Không nên làm |
| --- | --- | --- |
| **`NoteEditorScreen` (Compose)** | Render state; chuyển `onTitleChange`, `onBodyChange`, `onSaveClick` thành event | Tạo Room database hoặc tự enqueue Worker trong composable |
| **`NoteEditorViewModel`** | Giữ draft và trạng thái màn hình; gọi repository trong `viewModelScope`; xử lý lỗi UI | Chứa câu lệnh SQL hoặc tự dùng HTTP client trực tiếp |
| **Use case (tùy chọn)** | Gom quy tắc nghiệp vụ chung nếu thao tác nhiều bước/được tái sử dụng | Thêm lớp chỉ để chuyển tiếp từng lời gọi mà không có giá trị |
| **`NoteRepository`** | Hợp đồng quan sát và lưu; điều phối nguồn dữ liệu theo chính sách offline-first | Phụ thuộc vào `@Composable` hoặc giữ tham chiếu Activity |
| **`NoteDao`** | Lệnh đọc/ghi cụ thể đối với bảng notes, trả `Flow` cho truy vấn quan sát | Quyết định text trên nút hoặc thứ tự điều hướng |
| **Room `NotesDatabase`** | Transaction và persistence cục bộ | Hứa rằng API server đã nhận dữ liệu |
| **`NoteSyncScheduler`** | Đề nghị WorkManager chạy công việc đồng bộ | Tự biến thao tác lưu cục bộ thành mạng bắt buộc |
| **`SyncNotesWorker`** | Đọc hàng đợi pending, gửi API và ghi nhận ack hợp lệ | Chạm trực tiếp vào state Compose hoặc giữ ViewModel |
| **Server/API** | Lưu bản từ thiết bị, xác nhận và giải quyết phiên bản/xung đột theo hợp đồng | Được giả định luôn sẵn sàng hoặc luôn xử lý mỗi request đúng một lần |

Đó là **ranh giới trách nhiệm**, không phải yêu cầu bắt buộc mọi ứng dụng phải có đúng số lớp này. Với một chức năng nhỏ, UI → ViewModel → repository → DAO là đủ. Khi thêm đồng bộ bền vững, scheduler và worker xuất hiện vì chúng có **vòng đời khác** với màn hình.

### Hai chiều di chuyển khác nhau

- **Command path (đường lệnh):** sự kiện người dùng đi **xuống** tầng dữ liệu để thay đổi trạng thái.
- **Data/observation path (đường quan sát):** thay đổi ở dữ liệu đi **lên** tầng UI thông qua `Flow` và `StateFlow`.

Ngoài ra có **background sync path** chạy độc lập với Activity.

Một lưu ý về cách vẽ: **Không phải tất cả mũi tên đều là lời gọi hàm đồng bộ.** Mũi tên Room Flow biểu thị **emission khi dữ liệu thay đổi**; mũi tên enqueue WorkManager biểu thị **đề nghị lên lịch**, không có nghĩa worker chạy ngay.

## 4. Sơ đồ tổng quan: đường lệnh, đường dữ liệu và đường đồng bộ

~~~mermaid
flowchart TD
    A["Người học nhấn Lưu"] --> B["Compose: onSaveClick()"]
    B --> C["ViewModel: save() trong viewModelScope"]
    C --> D["Repository: saveLocally(noteId, draft)"]
    D --> E["Room transaction: đọc revision, upsert pending=true"]
    E --> F["Room DB: COMMIT"]
    F --> G["Repository trả kết quả lưu cục bộ"]
    G --> H["ViewModel: trạng thái đã lưu trên thiết bị"]
    H --> I["Compose: hiển thị phản hồi"]

    F --> J["Room DAO observeNote(): Flow"]
    J --> K["Repository map sang Note"]
    K --> L["ViewModel: StateFlow"]
    L --> I

    F --> M["Scheduler: enqueue WorkManager"]
    M --> N["Worker chờ điều kiện mạng"]
    N --> O["Server/API: gửi ghi chú"]
    O --> P["Server xác nhận"]
    P --> Q["Room: ack đúng revision"]
    Q --> J
~~~

Đọc sơ đồ từ **lệnh lưu** đến **commit** trước. Sau commit, có **hai luồng kết quả**:

1. Kết quả trực tiếp từ lời gọi `saveLocally()` giúp UI biết **ghi cục bộ đã thành công hay thất bại**.
2. `Room Flow` phát **nguồn dữ liệu hiện tại**, gồm trạng thái `pendingSync`; Worker sau này cập nhật dữ liệu này khi server xác nhận.

Không nên tự tạo hai “nguồn sự thật” không đồng bộ cho cùng một ghi chú. Trong mô hình này, **Room là nguồn sự thật bền vững cho nội dung ghi chú đã lưu**; ViewModel chỉ giữ **draft chưa commit** và các cờ điều khiển tương tác.

### Sequence diagram của một lượt lưu thành công

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Compose UI
    participant VM as NoteEditorViewModel
    participant R as NoteRepository
    participant DB as Room / NoteDao
    participant WM as WorkManager
    participant API as Server API

    U->>UI: Nhấn Lưu bản nháp
    UI->>VM: save()
    VM->>VM: Chốt snapshot title/body/editSequence
    VM->>R: saveLocally(id, title, body)
    R->>DB: Transaction: đọc revision hiện tại
    R->>DB: Upsert(note, revision+1, pendingSync=true)
    DB-->>R: COMMIT thành công
    R->>WM: requestSync() sau COMMIT
    R-->>VM: localRevision mới
    VM-->>UI: Lưu cục bộ thành công
    DB-->>R: Flow phát bản note mới
    R-->>VM: Observe note + pendingSync=true
    VM-->>UI: StateFlow cập nhật trạng thái
    WM->>WM: Chờ network constraints
    WM->>API: Gửi note + revision
    API-->>WM: Xác nhận hợp lệ
    WM->>DB: markSyncedIfRevisionMatches(...)
    DB-->>VM: Flow: pendingSync=false
    VM-->>UI: Hiển thị Đã đồng bộ
~~~

**Mũi tên API đến sau**: Room đã commit trước khi worker hoàn tất. Một ngày không có mạng vẫn là một lượt **lưu cục bộ thành công**, dù trạng thái sync còn Pending.

## 5. Xác định dữ liệu và định danh trước khi viết code

Trong sơ đồ cần một **ID ổn định** cho ghi chú, không dựa vào vị trí item trong danh sách hay tiêu đề người dùng có thể sửa.

Ví dụ:

~~~text
noteId       = "note-42"
title        = "Ghi chú về Kotlin Flow"
body         = "Flow phát dữ liệu theo thời gian..."
localRevision = 7
pendingSync  = true
updatedAt    = timestamp lưu trong Room
~~~

Ta dùng hai nhóm dữ liệu:

**Bản nháp UI** chứa nội dung chưa chắc đã lưu:

~~~kotlin
data class NoteDraft(
    val title: String,
    val body: String
)
~~~

**Bản ghi bền vững** chứa thêm thông tin đồng bộ:

~~~kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
~~~

`localRevision` tăng sau mỗi lần ghi cục bộ thành công. Nó giúp phân biệt bản note worker đang gửi với bản note người dùng có thể sửa trong lúc chờ mạng. Đây là **số thứ tự cục bộ**, không mặc nhiên là phiên bản toàn cục của server.

### Vì sao không dùng tiêu đề làm khóa?

Nếu note `"Bài Flow"` đổi tên thành `"Bài Kotlin Flow"`, ID vẫn phải giữ nguyên. Nếu khóa là tiêu đề, repository có thể vô tình tạo ghi chú mới, WorkManager gửi trùng hoặc UI điều hướng vào ID không còn tồn tại.

Với ghi chú tạo mới, sinh một ID ổn định tại bước **tạo note hoặc tạo route** (ví dụ UUID), rồi giữ ID đó trong navigation argument/`SavedStateHandle`. Đừng gọi `UUID.randomUUID()` trong thân composable ở mỗi lần recomposition để quyết định ID lưu.

## 6. Định nghĩa dữ liệu Room và DAO theo đường mũi tên

Ví dụ Room dưới đây dùng một bảng `notes`. Để tập trung vào kiến trúc, dữ liệu sync đơn giản hóa thành `pendingSync` và `localRevision`; sản phẩm thật có thể cần thêm server version, deleted flag, conflict status và bảng outbox.

### 6.1. Entity và DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeOne(id: String): Flow<NoteEntity?>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
            "WHERE pendingSync = 1 " +
            "ORDER BY updatedAtMillis LIMIT :limit"
    )
    suspend fun findPending(limit: Int): List<NoteEntity>

    @Query(
        "UPDATE notes SET pendingSync = 0 " +
            "WHERE id = :id AND localRevision = :expectedRevision"
    )
    suspend fun markSyncedIfRevisionMatches(
        id: String,
        expectedRevision: Long
    ): Int
}
~~~

Mỗi hàm ứng với một mũi tên hoặc một điều kiện bảo vệ trong sơ đồ:

| DAO method | Mũi tên | Vai trò |
| --- | --- | --- |
| `findById(id)` | Repository → Room | Lấy revision hiện tại để tính revision tiếp theo |
| `upsert(entity)` | Repository → Room | Ghi bản note mới; đặt `pendingSync=true` |
| `observeOne(id)` | Room → Repository (Flow) | Quan sát note hiện tại và các lần cập nhật tiếp theo |
| `findPending(limit)` | Worker → Room | Lấy bản đang cần đồng bộ |
| `markSyncedIfRevisionMatches` | Worker → Room | Chỉ xóa pending nếu revision chưa bị người dùng thay đổi |

`@Upsert` dùng trong Room phiên bản hỗ trợ annotation này; cập nhật dependency dự án tương ứng. Trong database production, phải quản lý schema migration và export schema, không tự xóa database để né lỗi migration.

### 6.2. RoomDatabase

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

`exportSchema = false` dùng để rút gọn ví dụ học tập. Trong ứng dụng phát hành, nên cấu hình **xuất schema và kiểm thử migration** phù hợp. Database thường được tạo qua dependency injection và dùng chung theo vòng đời ứng dụng, **không tạo lại trong từng composable**.

### 6.3. Tại sao cần transaction cho read–modify–write?

Nếu hai yêu cầu lưu cùng note xảy ra gần nhau:

~~~text
Lượt A đọc localRevision = 7
Lượt B đọc localRevision = 7
A ghi revision = 8
B cũng ghi revision = 8  <-- mất khả năng phân biệt phiên bản
~~~

Vì vậy, **đọc revision và ghi bản mới phải ở trong cùng một transaction** hoặc dùng một phép cập nhật nguyên tử tương đương. Chỉ để ViewModel tự tăng `revision++` trong bộ nhớ không đủ khi có Worker và nhiều nguồn cập nhật.

## 7. Repository: nơi thực hiện thao tác lưu cục bộ

Tầng repository đưa ra một hợp đồng đơn giản cho ViewModel:

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface NoteRepository {
    fun observeNote(id: String): Flow<Note?>

    // Trả revision của bản đã commit vào Room.
    suspend fun saveLocally(
        id: String,
        title: String,
        body: String
    ): Long
}

interface NoteSyncScheduler {
    fun requestSync()
}
~~~

Đây là **API theo nghiệp vụ**, không để ViewModel cần biết bảng SQLite hay cấu hình WorkManager.

### Cài đặt Room repository

~~~kotlin
import android.util.Log
import androidx.room.withTransaction
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private fun NoteEntity.toDomain() = Note(
    id = id,
    title = title,
    body = body,
    localRevision = localRevision,
    updatedAtMillis = updatedAtMillis,
    pendingSync = pendingSync
)

class RoomNoteRepository(
    private val database: NotesDatabase,
    private val dao: NoteDao,
    private val syncScheduler: NoteSyncScheduler,
    private val clockMillis: () -> Long
) : NoteRepository {

    override fun observeNote(id: String): Flow<Note?> =
        dao.observeOne(id).map { it?.toDomain() }

    override suspend fun saveLocally(
        id: String,
        title: String,
        body: String
    ): Long {
        // Bước 1: ghi dữ liệu bền vững với revision tăng nguyên tử.
        val revision = database.withTransaction {
            val previous = dao.findById(id)
            val nextRevision =
                (previous?.localRevision ?: 0L) + 1L

            dao.upsert(
                NoteEntity(
                    id = id,
                    title = title,
                    body = body,
                    localRevision = nextRevision,
                    updatedAtMillis = clockMillis(),
                    pendingSync = true
                )
            )

            nextRevision
        }

        // Bước 2: trigger đồng bộ sau khi đã commit.
        // Nếu lên lịch gặp lỗi, dữ liệu vẫn đã nằm trong Room.
        try {
            syncScheduler.requestSync()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            Log.w(
                "NoteSync",
                "Không lên lịch được; note vẫn pending trong Room",
                error
            )
            // Cần cơ chế reconciliation / schedule lại về sau.
        }

        return revision
    }
}
~~~

**Lý do đặt transaction trước scheduler:**

- Nếu ghi Room thất bại, không được báo “Đã lưu” và không nên gửi một bản note chưa tồn tại.
- Nếu Room commit thành công nhưng scheduler không hoạt động ngay, **`pendingSync=true` vẫn là dấu vết bền vững** để khôi phục công việc.
- Lệnh enqueue WorkManager **không phải một phần của transaction Room**. Bạn không thể mặc định hai thao tác này thành công hoặc thất bại nguyên tử.

**Lỗ hổng cần nhận diện:** sau commit, tiến trình có thể bị kill **trước khi** `requestSync()` chạy, hoặc enqueue có thể báo thành công trước khi toàn bộ work được lưu xong. Vì vậy một hệ thống offline-first thực tế cần **reconciliation**: quét các note đang pending lúc khởi động/sự kiện thích hợp, hoặc dùng một **outbox** bền vững được tạo **trong cùng transaction** với thay đổi ghi chú rồi lên lịch gửi. Đừng chỉ dựa vào một lần gọi scheduler duy nhất để bảo đảm eventual sync.

### Use case là tùy chọn

Khi có nghiệp vụ “chỉ cho lưu nếu tiêu đề không rỗng” hoặc “giới hạn số ký tự”, bạn có thể thêm `SaveNoteUseCase` để kiểm tra và gọi repository. Tuy nhiên **ViewModel → repository** đã là một kiến trúc hợp lệ cho trường hợp đơn giản; không bắt buộc thêm use case chỉ để có thêm mũi tên trên sơ đồ.

## 8. ViewModel: nhận event, chốt bản nháp và tránh ghi đè lần sửa mới

ViewModel chịu trách nhiệm **điều phối thao tác từ UI**, không quản lý SQL.

Giả sử route là `note/{noteId}`. `SavedStateHandle` cung cấp ID ổn định cho ViewModel được scoped đúng destination.

### 8.1. State màn hình

~~~kotlin
data class NoteEditorUiState(
    val noteId: String,
    val title: String = "",
    val body: String = "",
    val loaded: Boolean = false,
    val dirty: Boolean = false,
    val isSaving: Boolean = false,
    val savedRevision: Long? = null,
    val pendingSync: Boolean = false,
    val editSequence: Long = 0L,
    val errorMessage: String? = null
)
~~~

`dirty` nghĩa là **draft hiện tại có thay đổi chưa được lưu**, không phải “chưa sync”. Hai cờ `dirty` và `pendingSync` có thể cùng bằng `true` khi người học vừa có bản note đã lưu chờ gửi, vừa tiếp tục sửa bản nháp mới.

`editSequence` chỉ là **số phiên bản của lần sửa trên UI**; nó khác `localRevision` của bản đã commit vào Room. Không dùng editSequence như một server revision.

### 8.2. ViewModel minh họa

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NoteRepository
) : ViewModel() {

    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"])

    private val _uiState = MutableStateFlow(
        NoteEditorUiState(noteId = noteId)
    )
    val uiState = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.observeNote(noteId).collect { stored ->
                _uiState.update { current ->
                    when {
                        stored == null ->
                            current.copy(loaded = true)

                        // Không đè lên bản nháp chưa lưu.
                        current.dirty || current.isSaving ->
                            current.copy(
                                loaded = true,
                                pendingSync = stored.pendingSync,
                                savedRevision = stored.localRevision
                            )

                        else ->
                            current.copy(
                                loaded = true,
                                title = stored.title,
                                body = stored.body,
                                pendingSync = stored.pendingSync,
                                savedRevision = stored.localRevision
                            )
                    }
                }
            }
        }
    }

    fun onTitleChange(text: String) {
        _uiState.update { state ->
            state.copy(
                title = text,
                dirty = true,
                editSequence = state.editSequence + 1L
            )
        }
    }

    fun onBodyChange(text: String) {
        _uiState.update { state ->
            state.copy(
                body = text,
                dirty = true,
                editSequence = state.editSequence + 1L
            )
        }
    }

    fun save() {
        val draft = _uiState.value

        if (!draft.loaded || !draft.dirty || draft.isSaving) {
            return
        }

        // Đánh dấu đồng bộ trước khi launch để tránh nhấn Lưu hai lần.
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }

        viewModelScope.launch {
            try {
                val revision = repository.saveLocally(
                    id = noteId,
                    title = draft.title,
                    body = draft.body
                )

                _uiState.update { current ->
                    // Nếu người học đã sửa tiếp trong lúc lưu,
                    // bản nháp mới vẫn phải được đánh dấu chưa lưu.
                    val unchangedDraft =
                        current.editSequence == draft.editSequence

                    current.copy(
                        isSaving = false,
                        dirty = if (unchangedDraft) false else current.dirty,
                        savedRevision = revision,
                        pendingSync = true,
                        errorMessage = null
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        errorMessage = "Chưa lưu được ghi chú. Hãy thử lại."
                    )
                }
            }
        }
    }
}
~~~

**Điểm quan trọng của ví dụ:**

1. `onTitleChange`/`onBodyChange` chỉ sửa **draft state**; không tự động coi đã lưu bền vững.
2. `save()` chốt một **snapshot** gồm `title`, `body`, `editSequence` tại lúc người dùng nhấn.
3. `viewModelScope.launch` quản lý công việc theo vòng đời ViewModel. Nó không được dùng thay WorkManager cho tác vụ cần sống qua process death.
4. `repository.saveLocally()` chỉ trả khi transaction Room đã thành công, nên lúc ấy mới có căn cứ nói **“Đã lưu trên thiết bị”**.
5. Nếu người dùng gõ thêm khi save còn đang chạy, `editSequence` thay đổi; khi kết quả cũ đến, `dirty` **không bị xóa nhầm**.
6. DAO Flow cập nhật `pendingSync` khi Worker nhận được ack; UI không cần thăm dò database liên tục.
7. `CancellationException` được truyền tiếp, không bị trình bày thành lỗi lưu.

**Giới hạn cần xử lý khi mở rộng:** Đây là mẫu học tập với một lượt save đang chạy tại một thời điểm. Nếu hỗ trợ autosave song song, thay note ID giữa chừng hoặc hai màn cùng chỉnh một ghi chú, bạn cần thiết kế thêm serialization, optimistic concurrency, hợp nhất nội dung và chính sách giải quyết xung đột. Khi editor có draft không được phép mất qua **process death**, cần thêm lưu nháp có chủ đích; ViewModel trong bộ nhớ **không tự sống qua process death**.

### Vì sao `observeNote` không được đè lên text người dùng đang nhập?

Nếu Room Flow phát một bản cũ trong lúc người dùng đang gõ, việc thực hiện `state.title = stored.title` vô điều kiện có thể xóa những ký tự chưa lưu. ViewModel ở trên chỉ thay text từ Room khi draft không dirty và không đang saving; khi dirty, nó chỉ cập nhật metadata đồng bộ.

Với ứng dụng cộng tác nhiều thiết bị, lựa chọn này chỉ là bước đầu: nếu server có thay đổi mới, phải hiển thị conflict hoặc đề xuất merge, không âm thầm đè lên bản đang soạn.

## 9. Compose: hiển thị state và gửi đúng event

Ở tầng giao diện, Compose không cần biết SQLite hay WorkManager.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorScreen(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        if (!state.loaded) {
            Text("Đang mở ghi chú...")
            return@Column
        }

        OutlinedTextField(
            value = state.title,
            onValueChange = viewModel::onTitleChange,
            label = { Text("Tiêu đề") }
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = viewModel::onBodyChange,
            label = { Text("Nội dung ghi chú") }
        )

        Button(
            onClick = viewModel::save,
            enabled = state.dirty && !state.isSaving
        ) {
            Text(if (state.isSaving) "Đang lưu..." else "Lưu ghi chú")
        }

        when {
            state.isSaving ->
                Text("Đang lưu trên thiết bị...")

            state.errorMessage != null ->
                Text(state.errorMessage)

            state.dirty ->
                Text("Có thay đổi chưa lưu")

            state.savedRevision != null && state.pendingSync ->
                Text("Đã lưu trên thiết bị – chờ đồng bộ")

            state.savedRevision != null ->
                Text("Đã đồng bộ phiên bản đã lưu")

            else ->
                Text("Ghi chú mới, chưa lưu")
        }
    }
}
~~~

Khi tích hợp thật, truyền ViewModel từ navigation entry bằng factory hoặc dependency injection thay vì trực tiếp khởi tạo trong composable. Các nhãn tiếng Việt ở đây chỉ minh họa; với sản phẩm đa ngôn ngữ cần dùng `stringResource`, xử lý accessibility và kích thước cửa sổ thích ứng.

**Chú ý ngữ nghĩa trạng thái:** Sau lỗi save, UI ưu tiên hiển thị lỗi. Phần text vẫn còn trong `_uiState` để người học sửa và thử lại. Khi WorkManager hoàn tất, `pendingSync=false` và UI cập nhật tự nhiên qua Flow, **không có callback WorkManager gọi trực tiếp vào composable**.

### Vì sao không gọi `viewModel.save()` trong thân composable?

Compose có thể recomposition nhiều lần. Nếu lời gọi lưu nằm ngoài sự kiện hay effect được quản lý đúng key, mỗi lần vẽ có thể tạo thêm request, gây ghi trùng hoặc mất phiên bản. Nút **`onClick`** là ranh giới rõ của một thao tác lưu theo yêu cầu người dùng.

## 10. Đường đồng bộ nền: Room → WorkManager → Server → Room

**Lưu cục bộ** đã đủ để kết thúc thao tác Save UI trong yêu cầu này. Đồng bộ là một công việc khác, cần hoạt động khi ứng dụng xuống nền hoặc thiết bị mất mạng.

### 10.1. WorkManager scheduler

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class WorkManagerNoteSyncScheduler(
    private val workManager: WorkManager
) : NoteSyncScheduler {

    override fun requestSync() {
        val request =
            OneTimeWorkRequestBuilder<SyncNotesWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-sync",
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
~~~

Ví dụ dùng `APPEND_OR_REPLACE` để lượt sync mới được xếp sau một chuỗi công việc chưa hoàn tất, thay vì bỏ qua mọi yêu cầu enqueue mới khi công việc cũ đang chạy. Đây là **một chính sách minh họa**, không phải lựa chọn đúng cho mọi ứng dụng:

- Nếu người dùng lưu rất nhiều lần liên tục, enqueue một work request trên mỗi lần lưu có thể làm **chuỗi công việc dài**; cân nhắc gom thay đổi, debounce và quét một outbox chung.
- `KEEP`, `REPLACE`, `APPEND`, `APPEND_OR_REPLACE` có hậu quả khác nhau khi work đang chạy hoặc đã thất bại; cần chọn và kiểm thử theo hợp đồng nghiệp vụ.
- WorkManager **không bảo đảm worker chạy ngay** khi enqueue. Nó tuân theo scheduler, ràng buộc, pin, mạng và chính sách hệ thống.
- WorkManager tự lưu trạng thái request bền vững nhưng **việc enqueue không phải một phần transaction Room**; vẫn cần cơ chế khôi phục các note pending nếu crash giữa hai bước.

### 10.2. Worker xử lý ghi chú pending

~~~kotlin
import android.content.Context
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface NoteApi {
    suspend fun upsertNote(
        id: String,
        title: String,
        body: String,
        clientRevision: Long
    )
}

class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val dao: NoteDao,
    private val api: NoteApi
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            while (true) {
                currentCoroutineContext().ensureActive()
                val pending = dao.findPending(limit = 25)

                if (pending.isEmpty()) {
                    break
                }

                for (note in pending) {
                    currentCoroutineContext().ensureActive()

                    api.upsertNote(
                        id = note.id,
                        title = note.title,
                        body = note.body,
                        clientRevision = note.localRevision
                    )

                    // ACK chỉ xóa pending khi đúng bản đã gửi.
                    dao.markSyncedIfRevisionMatches(
                        id = note.id,
                        expectedRevision = note.localRevision
                    )
                }
            }

            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            Result.retry()
        } catch (error: Exception) {
            // Phải phân loại 401, 409, 4xx, 5xx theo API thật.
            Result.failure()
        }
    }
}
~~~

**Ví dụ là skeleton tích hợp**: WorkManager thông thường tạo Worker bằng constructor `Context, WorkerParameters`. Muốn inject thêm `dao` và `api` như trên, phải cấu hình **custom WorkerFactory/HiltWorkerFactory hoặc cơ chế DI tương đương**. Không copy nguyên class vào dự án rồi kỳ vọng WorkManager tự tạo được các dependency bổ sung.

Điểm quan trọng của đường đồng bộ:

1. Worker lấy **bản note đã commit** từ Room, không đọc draft trong ViewModel.
2. Server API phải được thiết kế có cơ chế **idempotency** hoặc giải quyết xung đột thích hợp; WorkManager có thể retry và gửi cùng request nhiều lần.
3. Sau khi server xác nhận, DAO chỉ xóa pending cho **đúng `localRevision` đã gửi**.
4. Nếu mạng lỗi tạm thời, WorkManager retry theo ràng buộc/backoff; không làm mất nội dung Room.
5. Nếu API báo lỗi xác thực hoặc xung đột, không nên retry mãi như lỗi mạng; lưu/trình bày trạng thái cần người dùng xử lý.

Với workload lớn, worker phải giới hạn thời gian chạy, phân trang, lưu cursor hoặc chia batch theo chính sách phù hợp. Vòng `while` ở đây chỉ giúp người học thấy **đường dữ liệu**; một worker sản xuất cần bảo đảm giới hạn work duration, xử lý cancellation và có cơ chế reschedule khi vẫn còn pending.

### 10.3. Vì sao cần kiểm tra revision trước khi ACK?

Giả sử worker đã đọc phiên bản 7:

~~~text
T0: Room chứa note-42, localRevision=7, pendingSync=true.
T1: Worker gửi revision=7 lên server.
T2: Người học sửa tiếp; Room commit revision=8, pendingSync=true.
T3: Server xác nhận revision=7.
T4: Worker gọi markSyncedIfRevisionMatches(id, 7).
    UPDATE 0 dòng vì Room hiện là revision=8.
T5: Revision=8 vẫn pending, chờ gửi lần mới.
~~~

Nếu worker thực hiện `UPDATE notes SET pendingSync=false WHERE id=:id` **không có điều kiện revision**, nó sẽ đánh dấu sai rằng **phiên bản 8 đã đồng bộ** dù server mới chỉ nhận phiên bản 7.

**Lưu ý khác:** so sánh localRevision trong Room chỉ giải quyết việc không xóa pending **sai phiên bản cục bộ**. Nó **không tự giải quyết** tranh chấp giữa nhiều thiết bị. Server cần hợp đồng version/ETag/If-Match, merge hoặc chính sách last-write-wins được lựa chọn có ý thức. Không giả định clientRevision từ hai thiết bị là thứ tự toàn cục.

## 11. Sơ đồ lỗi: điều gì xảy ra khi từng tầng thất bại?

Một sơ đồ kiến trúc tốt phải có cả **nhánh thành công** lẫn **nhánh lỗi**.

~~~mermaid
flowchart TD
    A["UI: Nhấn Lưu"] --> B["ViewModel gọi Repository"]
    B --> C{"Room COMMIT thành công?"}
    C -->|"Không"| D["Giữ draft trong VM<br/>Hiện Lưu thất bại / Thử lại"]
    C -->|"Có"| E["UI báo Đã lưu trên thiết bị"]
    E --> F["pendingSync=true trong Room"]
    F --> G{"Network khả dụng?"}
    G -->|"Không"| H["WorkManager chờ mạng<br/>Dữ liệu vẫn ở Room"]
    G -->|"Có"| I["Worker gửi API"]
    I --> J{"Server xác nhận?"}
    J -->|"Lỗi tạm thời"| K["Backoff + Retry"]
    K --> I
    J -->|"Xác nhận thành công"| L["ACK nếu localRevision<br/>chưa thay đổi"]
    J -->|"401/409/xung đột"| M["Trạng thái lỗi cần xử lý<br/>Không retry vô hạn"]
    L --> N["Room Flow phát pendingSync=false"]
    N --> O["Compose: Đã đồng bộ"]
~~~

### Ba lỗi cần phân biệt

**Lỗi A — Database không ghi được:** Room ném exception hoặc transaction không commit. Không được báo “Đã lưu”. ViewModel giữ nội dung đang nhập để người học thử lại; logging cần tránh ghi nội dung nhạy cảm.

**Lỗi B — Đã commit nhưng chưa enqueue được work:** thao tác Save **đã thành công cục bộ**. Hàng pending trong Room cần được **quét và enqueue lại** khi app khởi động hoặc một trigger hệ thống phù hợp xảy ra. Một outbox trong DB có thể làm ranh giới này đáng tin hơn.

**Lỗi C — WorkManager gửi thất bại:** dữ liệu vẫn nằm trong Room, `pendingSync=true`; worker có thể trả `Result.retry()` cho lỗi tạm thời. Không đưa exception của worker trực tiếp về callback `onClick` đã kết thúc từ trước.

Nếu sản phẩm cần cho người dùng biết **vì sao** đồng bộ chưa thành công, mô hình dữ liệu thực có thể mở rộng thêm `syncState`, `lastSyncErrorKind`, `lastAttemptAt`, `serverVersion`, nhưng phải tránh lưu thông điệp lỗi quá kỹ thuật hoặc thông tin nhạy cảm vào dữ liệu hiển thị.

## 12. Gắn nhãn mũi tên: loại tương tác và điểm nào phải chờ?

Để người đọc không nhầm luồng, nên gắn **loại thao tác** cho từng mũi tên:

| Từ → đến | Loại tương tác | Có phải chờ để xác nhận **lưu cục bộ**? |
| --- | --- | --- |
| Compose → ViewModel | Event callback | Sự kiện khởi đầu |
| ViewModel → Repository | Lời gọi `suspend` trong coroutine | Có |
| Repository → DAO/Room | Giao dịch DB `suspend` | **Có**, đợi commit hoặc exception |
| Repository → ViewModel | Kết quả `localRevision` hoặc lỗi | **Có**, cơ sở cho nhãn “Đã lưu trên thiết bị” |
| Room → Repository | `Flow` emissions | Không phải một request một lần; tiếp tục quan sát |
| Repository/ViewModel → StateFlow | Stream/state update | UI nhận dữ liệu theo lifecycle |
| Repository → WorkManager | Enqueue/schedule | **Không** phải chờ server để báo đã lưu cục bộ |
| WorkManager → Server | HTTP/network request | Có nếu muốn xác nhận **đã đồng bộ** |
| Worker → Room | Update ACK theo revision | Có, để phản ánh sync thực sự |
| Room Flow → Compose | Observation path | Không yêu cầu UI polling liên tục |

Trong hệ thống offline-first, dấu **COMMIT** là **ranh giới bền vững của thao tác lưu cục bộ**. Dấu **ACK server** là **ranh giới của đồng bộ từ xa**. Hai sự kiện này có thể cách nhau hàng phút hoặc hàng giờ.

## 13. Vòng đời, Navigation và phục hồi khi ứng dụng bị gián đoạn

Người học có thể nhấn Home, xoay màn hình, đổi ngôn ngữ hoặc hệ thống có thể kết thúc tiến trình trong nền. Đường dữ liệu cần có ý nghĩa trong từng tình huống.

| Sự kiện | Draft chưa lưu | Ghi chú đã commit Room | Công việc sync |
| --- | --- | --- | --- |
| Recomposition Compose | Còn nếu cùng state holder | Còn | Không phụ thuộc UI |
| Home rồi trở lại cùng Activity | Thường còn trong ViewModel/composition | Còn | Theo WorkManager |
| Activity recreation do cấu hình | ViewModel thường được giữ; UI-only state cần `rememberSaveable` nếu thích hợp | Còn | Theo WorkManager |
| Process death, có saved state | ViewModel cũ mất; chỉ phục hồi phần đã được lưu qua SavedStateHandle/saved state hoặc persistence riêng | Còn | WorkManager tiếp tục theo điều kiện/chính sách |
| Người dùng xóa dữ liệu ứng dụng | Không bảo đảm | Dữ liệu riêng app có thể bị xóa | Công việc và DB riêng app có thể bị xóa |

**Không dùng `onDestroy()` làm nơi duy nhất gọi `save()`**, vì Android không bảo đảm callback này sẽ chạy trước mọi trường hợp process death. Nếu bản nháp có giá trị cao, cân nhắc **autosave có debounce** hoặc lưu nháp vào Room theo chính sách rõ ràng, ngoài nút Lưu thủ công.

### Chọn ID note qua route

Một route có thể là `note/{noteId}`. `SavedStateHandle` giữ **ID tối thiểu** để ViewModel khôi phục note, thay vì cố nhét toàn bộ nội dung note vào navigation arguments.

~~~text
Nav route: note/note-42
            |
            v
SavedStateHandle["noteId"] -> NoteEditorViewModel
            |
            v
Repository.observeNote("note-42") -> Room Flow
            |
            v
UI dựng lại nội dung đã lưu
~~~

Nếu cho phép người dùng viết nội dung **chưa lưu** rồi thoát app, cần quy tắc bảo vệ draft riêng: cảnh báo mất thay đổi, autosave hoặc saved state có giới hạn. `SavedStateHandle` không phải kho lưu vô hạn cho body ghi chú dài.

## 14. Theo dõi thao tác xuyên tầng: log và điểm quan sát

Muốn chứng minh sơ đồ đúng, ta cần nhìn thấy từng ranh giới. Có thể gắn **một mã correlation ID không nhạy cảm** cho mỗi lần Save và ghi log sự kiện quan trọng:

~~~text
12:00:00.000  NOTE_SAVE_CLICK       request=q91 note=hash-42 editSeq=8
12:00:00.003  NOTE_SAVE_START       request=q91
12:00:00.028  NOTE_DB_COMMITTED     request=q91 localRevision=12
12:00:00.029  NOTE_UI_LOCAL_SAVED   request=q91 pendingSync=true
12:00:00.034  NOTE_SYNC_REQUESTED   request=q91
12:00:05.110  NOTE_WORKER_START     work=sync-5
12:00:05.280  NOTE_SERVER_ACK       work=sync-5 localRevision=12
12:00:05.289  NOTE_SYNC_MARKED      work=sync-5 rowsUpdated=1
12:00:05.292  NOTE_UI_SYNCED       pendingSync=false
~~~

Đây là **nhật ký minh họa**, không phải thời gian bảo đảm. Thứ tự hiển thị UI và thời điểm enqueue có thể đan xen theo dispatcher, Flow và scheduler; điều bắt buộc theo hợp đồng là **Room commit trước khi báo đã lưu cục bộ**, và **ACK hợp lệ trước khi báo đã đồng bộ**.

**Không log nội dung ghi chú, token, thông tin cá nhân, dữ liệu xác thực hoặc toàn bộ payload HTTP.** Nếu cần ID phục vụ debug, dùng ID giả hoặc dạng hash/ẩn danh phù hợp với chính sách riêng tư. Log sản xuất phải được giới hạn mức độ và thời gian lưu.

### Công cụ quan sát hữu ích

- **Logcat:** lần theo event → coroutine → repository → database → worker.
- **Android Studio Database Inspector:** xem bản note và `pendingSync` trong môi trường debug phù hợp.
- **WorkManager diagnostics/WorkInfo:** biết trạng thái `ENQUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `RETRY` theo bản work; đừng nhầm trạng thái work với ACK của từng note.
- **Android Studio Profiler/trace:** xác định thao tác lưu có chặn main thread, DB có chậm, hay UI jank.
- **Network inspector/log ở môi trường test:** xác nhận số request, mã trả lời, không lộ nội dung người dùng.

Đo hiệu năng nên tách **thời gian phản hồi local save** và **thời gian đồng bộ từ xa**. Một tốc độ server chậm không nên làm UI bị khóa nếu chính sách sản phẩm đã chọn offline-first.

## 15. Kiểm thử đường đi theo từng ranh giới

Không cần tích hợp tất cả tầng mới biết thao tác có đúng. Kiểm thử phù hợp với từng ranh giới giúp tìm lỗi dễ hơn.

| Cấp kiểm thử | Bằng chứng mong muốn |
| --- | --- |
| **ViewModel unit test** | Nhấn Lưu → gọi `saveLocally` đúng ID và snapshot; thành công → `dirty=false` nếu draft không đổi |
| **ViewModel race test** | Người học sửa tiếp trong lúc lưu → kết quả save cũ không xóa `dirty` của draft mới |
| **Room DAO test** | Upsert, query Flow và transaction hoạt động; dữ liệu còn sau mở lại DB |
| **Revision guard test** | ACK revision 7 khi DB đã là revision 8 → **0 dòng** được chuyển sang synced |
| **Repository integration test** | Room commit thành công trước khi trả kết quả; pending=true; xử lý lỗi DB đúng |
| **WorkManager test** | Worker gửi pending rows, retry lỗi mạng, đánh dấu đúng revision sau ACK |
| **Compose UI test** | Gõ text → nhấn Lưu → nhãn state đổi; khi lỗi, draft còn và có thể thử lại |
| **Offline end-to-end test** | Không mạng vẫn lưu được; bật mạng sau đó đồng bộ theo chính sách |
| **Lifecycle test** | Xoay/Home/khôi phục process không làm mất dữ liệu đã commit |
| **Security/privacy test** | Log không có nội dung ghi chú và token; API có xác thực/authorization |

### 15.1. Kiểm thử quan trọng: ACK cũ không xóa pending mới

Ví dụ instrumented test dùng **Room in-memory database** với DAO ở mục 6, JUnit 4 và coroutine test phù hợp:

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoRevisionTest {

    private lateinit var db: NotesDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun staleAckCannotMarkNewerRevisionAsSynced() = runTest {
        val dao = db.noteDao()

        dao.upsert(
            NoteEntity(
                id = "note-42",
                title = "Bản 7",
                body = "Nội dung cũ",
                localRevision = 7,
                updatedAtMillis = 1000,
                pendingSync = true
            )
        )

        // Người học lưu bản mới trong khi bản 7 đang gửi.
        dao.upsert(
            NoteEntity(
                id = "note-42",
                title = "Bản 8",
                body = "Nội dung mới",
                localRevision = 8,
                updatedAtMillis = 2000,
                pendingSync = true
            )
        )

        // ACK muộn của bản 7 phải không sửa bản 8.
        val staleCount =
            dao.markSyncedIfRevisionMatches("note-42", 7)

        assertEquals(0, staleCount)
        assertTrue(dao.findById("note-42")!!.pendingSync)

        // ACK đúng bản 8 mới được đánh dấu hoàn tất.
        val currentCount =
            dao.markSyncedIfRevisionMatches("note-42", 8)

        assertEquals(1, currentCount)
        assertFalse(dao.findById("note-42")!!.pendingSync)
    }
}
~~~

Test này chứng minh một **bất biến dữ liệu** rất cụ thể:

> Không được chuyển `pendingSync` thành `false` cho một revision chưa được server xác nhận.

Đây mới là kiểu yêu cầu nên đưa vào sơ đồ và test, thay vì chỉ assert “Worker chạy không crash”.

### 15.2. Kiểm thử ViewModel khi người học sửa tiếp

Dùng fake `NoteRepository` có thể tạm dừng `saveLocally` qua một `CompletableDeferred`. Quy trình:

1. ViewModel đang hiện draft có `editSequence=3`.
2. Người học nhấn Lưu; fake repository ghi nhận snapshot version 3 nhưng chưa trả kết quả.
3. Người học gõ thêm; UI tăng lên `editSequence=4`, `dirty=true`.
4. Fake hoàn tất save version 3.
5. Assert UI **vẫn dirty**, `isSaving=false`, `savedRevision` được cập nhật nhưng text mới không bị thay bằng text cũ.
6. Nhấn Lưu lần nữa để commit version 4.

Khi viết test coroutine, hãy tiêm/điều khiển dispatcher phù hợp với `viewModelScope` và `Main`; dùng `kotlinx-coroutines-test`/scheduler test. Không dựa vào `Thread.sleep(...)` hoặc thời gian máy thật để chứng minh không có race.

### 15.3. Kiểm thử Compose

Dùng Compose UI Test để:

- Nhập tiêu đề/nội dung.
- Nhấn nút **Lưu**.
- Kiểm tra state “Đang lưu”, “Đã lưu trên thiết bị” hoặc lỗi.
- Nhấn nhanh hai lần; bảo đảm không tạo hai giao dịch ngoài chính sách.
- Xoay thiết bị giữa lúc lưu; dữ liệu đã commit phải đọc lại được từ Room.
- Kiểm tra TalkBack semantics và khả năng truy cập thông báo trạng thái.

Với app đa ngôn ngữ, dùng `stringResource` và testTag ổn định khi cần; không lấy chuỗi tiếng Việt hard-code của demo làm hợp đồng toàn hệ thống.

## 16. Checklist đọc và tự vẽ một đường đi

Khi nhìn bất kỳ sơ đồ lưu ghi chú nào, hãy tự trả lời:

1. **Event xuất phát ở đâu?** Nút `onClick` trên Compose hay autosave?
2. **Ai giữ draft?** Composable, state holder hay ViewModel?
3. **Ai sở hữu coroutine?** `viewModelScope`, scope tác vụ độc lập hay Worker?
4. **Hợp đồng lưu là gì?** `saveLocally(id, title, body)` hoặc use case?
5. **Điểm commit nằm ở đâu?** Transaction Room nào được coi là lưu thành công?
6. **Ai phát dữ liệu mới?** DAO `Flow`, repository mapping, `StateFlow`, Compose collector?
7. **Nếu lỗi DB?** Có giữ draft và thông báo “Chưa lưu” không?
8. **Nếu offline?** Bản đã commit có `pendingSync=true` không?
9. **Ai schedule công việc?** WorkManager được enqueue sau commit bằng policy nào?
10. **Nếu crash giữa commit/enqueue?** Có outbox hoặc reconciliation không?
11. **Nếu worker gửi bản cũ?** Có guard revision khi ACK không?
12. **Nếu server nhận lặp request?** Có hợp đồng idempotency/concurrency không?
13. **UI phân biệt local save với remote sync ở đâu?**
14. **Nếu process chết?** Dữ liệu đã commit có được khôi phục từ Room không?
15. **Có test nào xác minh từng bất biến thay vì chỉ kiểm tra màn hình?**

Một sơ đồ đạt yêu cầu phải thể hiện tối thiểu **hai đường dữ liệu và một nhánh lỗi**, có điểm **COMMIT** và **server ACK**, đồng thời ghi rõ **lời gọi, emission hay enqueue** trên từng loại mũi tên.

## 17. Bài thực hành: vẽ đường đi cho sổ tay học tập

### Đề bài

Hãy vẽ sơ đồ hoạt động và sequence diagram cho ứng dụng có các thành phần:

~~~text
NoteEditorScreen (Compose)
NoteEditorViewModel
NoteRepository
NoteDao / Room
WorkManager SyncNotesWorker
Notes API server
~~~

**Dữ kiện tình huống** (đây là một ca liên tục, không cộng với tình huống khác):

- Người học đang sửa ghi chú có ID `note-42`.
- Bản đã lưu gần nhất ở Room có `localRevision=5`, `pendingSync=false`.
- Người học đổi tiêu đề thành **“Kiến trúc Android”**, rồi nhấn **Lưu** lúc thiết bị offline.
- Repository phải commit bản mới với `localRevision=6` và `pendingSync=true`.
- Trong lúc worker đang chờ mạng, người học sửa tiếp nội dung và nhấn Lưu lần nữa; Room tạo `localRevision=7`, vẫn `pendingSync=true`.
- Mạng trở lại. Một worker có thể đang giữ bản revision 6; server xác nhận revision 6 trước khi worker xử lý revision 7.
- Cuối cùng server xác nhận revision 7 theo hợp đồng không xung đột, và Room phải phản ánh `pendingSync=false` cho bản này.

**Yêu cầu:**

1. Vẽ command path từ nút Lưu đến Room transaction cho revision 6.
2. Vẽ data path từ Room `observeOne("note-42")` qua repository, ViewModel tới Compose.
3. Vẽ nhánh WorkManager khi offline và quá trình gửi sau khi có mạng.
4. Ghi rõ tại thời điểm nào UI được phép nói **“Đã lưu trên thiết bị”** và thời điểm nào được nói **“Đã đồng bộ”**.
5. Tại ACK revision 6, `markSyncedIfRevisionMatches("note-42", 6)` phải cập nhật bao nhiêu dòng khi Room đã là revision 7?
6. Nếu Room commit revision 7 thất bại, UI có được báo “Đã lưu” cho bản revision 7 không? Draft mới phải được xử lý thế nào?
7. Nếu app bị kill sau commit revision 7 nhưng trước khi enqueue worker, thiết kế cần có cơ chế nào để đồng bộ được về sau?
8. Nếu người học đang gõ tiếp trong lúc save revision 7 chưa xong, ViewModel phải giữ trạng thái nào?
9. Phân biệt vai trò của `viewModelScope` và `CoroutineWorker`.
10. Viết ít nhất ba ca kiểm thử chứng minh từng ranh giới.

**Đầu ra mong đợi:** một sơ đồ có mũi tên và tên API/tác vụ, kèm bảng trạng thái qua các thời điểm và giải thích ngắn về ít nhất một nhánh lỗi.

### Tự đối chiếu

Sơ đồ tối thiểu:

~~~mermaid
flowchart TD
    A["Click Save"] --> B["ViewModel chốt draft"]
    B --> C["Repository.saveLocally"]
    C --> D["Room COMMIT rev=6, pending=true"]
    D --> E["UI: Đã lưu cục bộ"]
    D --> F["Room Flow -> StateFlow -> UI"]
    D --> G["WorkManager: chờ mạng"]
    H["Người học lưu lần nữa"] --> I["Room COMMIT rev=7, pending=true"]
    I --> F
    I --> G
    G --> J["Gửi rev=6, server ACK"]
    J --> K["guard rev=6: 0 dòng"]
    G --> L["Gửi rev=7, server ACK"]
    L --> M["guard rev=7: 1 dòng"]
    M --> N["Room pending=false -> Flow -> UI Đã đồng bộ"]
~~~

Giải thích:

1. **Lưu revision 6:** `onClick → ViewModel.save → NoteRepository.saveLocally → Room transaction`. UI nhận thành công cục bộ sau COMMIT.
2. **Luồng quan sát:** `NoteDao.observeOne → Repository.observeNote → ViewModel.StateFlow → collectAsStateWithLifecycle → Compose`.
3. **Offline:** worker được enqueue/chờ ràng buộc mạng; note vẫn ở Room với `pendingSync=true`.
4. **“Đã lưu trên thiết bị”** chỉ sau Room commit; **“Đã đồng bộ”** chỉ sau server xác nhận đúng revision và Room ghi nhận ACK hợp lệ.
5. **ACK revision 6:** cập nhật **0 dòng** vì bản hiện tại là revision 7, nên `pendingSync` vẫn true.
6. **Commit revision 7 lỗi:** UI **không** báo đã lưu bản mới; phải giữ draft chưa lưu và cho phép thử lại.
7. **Crash sau commit:** có **pending row/outbox bền vững** và cơ chế **reconciliation/enqueue lại** khi thích hợp, không chỉ hy vọng lệnh scheduler cũ đã chạy.
8. **Sửa trong khi lưu:** giữ `dirty=true` cho draft mới hơn, không xóa state vì ACK của bản trước.
9. **Scope:** `viewModelScope` dành cho công việc liên quan vòng đời màn hình; Worker dành cho công việc nền có thể trì hoãn và phải tồn tại sau khi rời màn hình.
10. **Test đề xuất:** test Room commit + pending; test revision guard ACK cũ; test UI không mất draft khi save lỗi; test offline rồi online worker; test khôi phục dữ liệu Room sau process recreation.

Bảng trạng thái cuối:

| Sự kiện | Revision trong Room | `pendingSync` | Trạng thái UI hợp lệ |
| --- | ---: | --- | --- |
| Trước khi sửa | 5 | false | Đã đồng bộ rev 5 |
| Commit lần 1 | 6 | true | Đã lưu trên thiết bị, chờ đồng bộ |
| Commit lần 2 | 7 | true | Đã lưu trên thiết bị, chờ đồng bộ |
| Server ACK rev 6 | 7 | true | **Vẫn chờ đồng bộ rev 7** |
| Server ACK rev 7 + Room ACK đúng | 7 | false | Đã đồng bộ rev 7 |

Đây là kết quả phù hợp với **đường đi của dữ liệu và bất biến về phiên bản**, không phụ thuộc người dùng có đang mở màn hình hay không.

## 18. Tổng kết và nguồn đọc thêm

Hãy ghi nhớ ba đường riêng biệt:

~~~text
ĐƯỜNG LỆNH:
  Compose.onClick -> ViewModel.save -> Repository
  -> Room transaction COMMIT -> local save result

ĐƯỜNG DỮ LIỆU:
  Room DAO Flow -> Repository -> ViewModel StateFlow
  -> Compose.collectAsStateWithLifecycle -> UI

ĐƯỜNG ĐỒNG BỘ:
  Room pending/outbox -> WorkManager -> Server ACK
  -> Room guard revision -> Flow -> UI
~~~

**Điểm nhấn của kiến trúc sổ tay:**

- **Room commit** là thời điểm xác nhận dữ liệu đã lưu cục bộ.
- **WorkManager** điều phối gửi khi có mạng, không bảo đảm gửi ngay và không đồng nhất với thao tác nút Save.
- **ViewModel** quản lý draft/hiển thị, nhưng không thay thế persistence; **Compose** chỉ phát event và render state.
- **Đường ngược qua Flow** giúp UI luôn nhận trạng thái từ dữ liệu đã lưu, không cần gọi thủ công `refresh()` sau mọi `UPDATE`.
- **Revision guard, outbox và idempotency** là những điểm quan trọng để xử lý tình huống offline và ghi chú được sửa liên tiếp.
- **Kiểm thử** phải chứng minh bất biến ở các ranh giới, không chỉ xác nhận UI hiện dấu check.

Tài liệu Android Developers chính thức:

1. [Guide to app architecture](https://developer.android.com/topic/architecture) — phân tầng, luồng dữ liệu một chiều, UI/data layer và repository.
2. [UI layer](https://developer.android.com/topic/architecture/ui-layer) — ViewModel, UI state và event.
3. [Data layer](https://developer.android.com/topic/architecture/data-layer) — repository và nguồn dữ liệu.
4. [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — lựa chọn local source of truth và chiến lược đồng bộ.
5. [Room persistence library](https://developer.android.com/training/data-storage/room) — Entity, DAO, Flow và database.
6. [Kotlin Flow in Android](https://developer.android.com/kotlin/flow) — truyền dữ liệu liên tục từ repository đến UI.
7. [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state, event và recomposition.
8. [WorkManager overview](https://developer.android.com/develop/background-work/background-tasks/persistent) — tác vụ nền bền vững, network constraints và retry.
9. [Testing Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines/test) — kiểm thử coroutine và điều phối dispatcher.
10. [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — ViewModel, SavedStateHandle và giới hạn saved state.

*Ghi chú tích hợp:* Các đoạn code là ví dụ học tập có mô tả các ranh giới kiến trúc, không phải một dự án Android standalone. Khi ghép vào dự án cần cấu hình Room/KSP hoặc KAPT, Lifecycle/Compose, WorkManager, dependency injection/WorkerFactory, database migrations, xử lý lỗi mạng/authorization, chính sách conflict và kiểm thử theo phiên bản thư viện đang sử dụng. Bài không thực hiện vòng Content QA chuyên môn của quy trình, vốn thuộc bước kiểm tra riêng.
