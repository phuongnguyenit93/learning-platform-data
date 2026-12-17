# Dùng repository để che cách lấy và lưu dữ liệu

> **Chương:** Kiến trúc ứng dụng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình với ViewModel và Flow, lưu dữ liệu bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager; kiểm thử, đo hiệu năng và phát hành qua Google Play.

Một màn hình ghi chú ban đầu chỉ hiển thị bốn ghi chú giả. Khi bổ sung Room, có người đề xuất gọi DAO ngay trong ViewModel. Khi cần thêm API đồng bộ, ViewModel lại phải biết khi nào đọc database, khi nào gọi HTTP, cách giải quyết mất mạng và cách cập nhật cache. Sau vài thay đổi, UI khó kiểm thử và phụ thuộc ngày càng chặt vào nơi lưu dữ liệu.

**Repository** tạo một ranh giới rõ ràng: lớp trên yêu cầu **dữ liệu hoặc hành động theo ngôn ngữ của ứng dụng**, còn repository quyết định **lấy từ đâu, lưu bằng cách nào, phối hợp nguồn nào**. Trong bài này, giao diện chỉ biết “quan sát ghi chú”, “thêm ghi chú”, “xóa ghi chú”. Việc bên dưới dùng Room, dữ liệu giả hay API đồng bộ có thể thay đổi mà không phải viết lại composable.

> Bài tập xuyên suốt là ứng dụng ghi chú Android. Các đoạn mã được đánh dấu theo tệp và vai trò; mỗi phần là một mảnh của cùng dự án, **không sao chép nhiều định nghĩa trùng tên vào một tệp**. Phần offline-first mở rộng ở cuối bài giải thích chính sách dữ liệu, không tuyên bố một ví dụ Room-only đã tự động có đồng bộ server.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả repository nằm ở đâu trong kiến trúc **UI → ViewModel → Repository → data source** và phân biệt nó với DAO, API client, ViewModel.
2. Thiết kế một **hợp đồng `NoteRepository`** có `Flow` cho dữ liệu quan sát và hàm `suspend` cho hành động ghi.
3. Tạo implementation dùng Room nhưng không để `NoteEntity` hoặc `NoteDao` rò rỉ vào giao diện.
4. Cung cấp repository cho ViewModel bằng dependency injection thủ công và đổi sang fake trong kiểm thử.
5. Dùng `StateFlow`/`collectAsStateWithLifecycle` để Compose quan sát dữ liệu mà không phụ thuộc nguồn lưu.
6. Giải thích **single source of truth**, offline-first, WorkManager, chiến lược đồng bộ và các giới hạn của việc “che” nhiều data source.
7. Phát hiện lỗi kiến trúc thường gặp: repository chỉ chuyển tiếp API vô nghĩa, phân tán quy tắc ghi, nuốt hủy coroutine hoặc làm mất dữ liệu khi đồng bộ.

## 1. Repository giải quyết vấn đề gì?

Repository là điểm truy cập dữ liệu ở **data layer**. Nó trình bày một API nhất quán cho các đối tượng khác sử dụng, đồng thời chịu trách nhiệm phối hợp những nguồn dữ liệu liên quan đến một nhóm dữ liệu như ghi chú, người dùng hoặc giao dịch.

```mermaid
flowchart TD
    U["Jetpack Compose: NotesScreen"] -->|"UiState và sự kiện"| VM["NotesViewModel"]
    VM -->|"Flow, suspend"| R["NoteRepository - hợp đồng dữ liệu"]
    R --> L["RoomNotesRepository - implementation"]
    L --> D["NoteDao / Room database"]
    L -.-> N["RemoteNotesDataSource / API khi cần đồng bộ"]
    W["WorkManager SyncWorker"] -.->|"Gọi đồng bộ qua repository"| L
```

| Thành phần | Có trách nhiệm | Không nên chứa |
| --- | --- | --- |
| `NotesScreen` (Compose) | Vẽ UI, phát sự kiện, xử lý state nhập liệu ngắn hạn. | SQL, truy cập database, HTTP, quyết định giải quyết xung đột server. |
| `NotesViewModel` | Nhận sự kiện UI, tạo `UiState`, gọi nghiệp vụ theo scope màn hình. | Câu SQL, cấu trúc bảng Room, chi tiết Retrofit, việc mở/đóng database. |
| `NoteRepository` | Hợp đồng quan sát/thay đổi ghi chú; ranh giới che nguồn dữ liệu. | Các loại Android View/Composable hoặc navigation. |
| `RoomNotesRepository` | Phối hợp DAO, map model, xác thực theo hợp đồng, quyết định nguồn ghi/đọc. | Logic giao diện như snackbar, màu nút, text resource màn hình. |
| `NoteDao` | Thực hiện truy vấn/ghi các `NoteEntity` cụ thể trong Room. | Trạng thái ViewModel hoặc chính sách hiển thị khi mất mạng. |
| `RemoteNotesDataSource` | Gọi HTTP hoặc API ngoài khi có nguồn mạng. | Quyết định toàn bộ trạng thái UI của màn hình. |
| `SyncWorker` | Chạy đồng bộ bền vững theo ràng buộc hệ thống. | Tham chiếu trực tiếp Activity hoặc Composable đang hiển thị. |

Đây là **phân tách trách nhiệm**, không phải yêu cầu luôn tạo nhiều module Gradle. Ứng dụng nhỏ có thể đặt các phần trong cùng module `:app` nhưng chia package như `data`, `data.local`, `data.remote`, `ui`. Khi dự án phát triển mới cân nhắc module hóa thực tế.

### Vì sao không gọi thẳng DAO từ ViewModel?

Giả sử ViewModel đang gọi:

```kotlin
// Thiết kế phụ thuộc implementation:
class NotesViewModel(private val noteDao: NoteDao) : ViewModel() {
    val notes = noteDao.observeAll()
}
```

Điều này có thể hoạt động ở ví dụ rất nhỏ. Nhưng khi chuyển từ Room sang cache khác hoặc bổ sung đồng bộ, ViewModel phải sửa để biết thêm nguồn dữ liệu. Kiểm thử ViewModel có thể phải dựng Room hoặc viết fake DAO, trong khi thực chất nó chỉ cần **“một nơi cung cấp và lưu ghi chú”**.

Repository tạo ranh giới: `NotesViewModel(private val repository: NoteRepository)`. ViewModel không cần biết repository là `RoomNotesRepository`, `FakeNotesRepository` hay bản phối hợp thêm mạng. Theo hướng dẫn kiến trúc Android, **nên có repository ngay cả khi hiện tại chỉ có một data source**; phần phức tạp chỉ nên tăng theo nhu cầu thật.

## 2. Thiết kế hợp đồng trước khi viết cách lưu

Bắt đầu với model ở mức ứng dụng, **không gắn annotation Room vào model mà UI dùng**:

```kotlin
// model/Note.kt
data class Note(
    val id: Long,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)
```

`updatedAtMillis` là thời gian được biểu diễn bằng epoch milliseconds, phù hợp để sắp xếp hoặc chuyển thành ngày giờ hiển thị. UI có thể format thời gian theo locale và múi giờ phù hợp; không nên dùng chuỗi như “Hôm qua” làm dữ liệu lưu trữ.

Một hợp đồng đơn giản:

```kotlin
// data/NoteRepository.kt
import kotlinx.coroutines.flow.Flow

interface NoteRepository {
    fun observeNotes(): Flow<List<Note>>

    suspend fun createNote(
        title: String,
        content: String
    ): Long

    suspend fun deleteNote(noteId: Long): Boolean
}
```

Chọn tên phương thức diễn đạt ý định:

- `observeNotes()`: dòng dữ liệu ghi chú cập nhật theo thời gian. Lớp trên **không biết** DAO truy vấn bằng `SELECT`, truy vấn JSON hay đọc cache.
- `createNote(...)`: yêu cầu tạo ghi chú; trả `Long` là ID được tạo, không yêu cầu ViewModel tự cấp ID theo database.
- `deleteNote(noteId)`: trả `true` nếu xóa được bản ghi tồn tại, `false` nếu không có bản ghi tương ứng. Đây là **hợp đồng minh họa**; dự án có thể chọn kiểu kết quả phong phú hơn.

Trong app thật có thể thêm `observeNote(id)`, `updateNote`, lọc/sắp xếp có tham số hoặc phương thức đồng bộ. **Không cần định nghĩa cả trăm phương thức trước khi có ca sử dụng**.

### Vì sao Flow cho đọc và suspend cho ghi?

`Flow<List<Note>>` giúp người dùng vẫn thấy dữ liệu thay đổi khi một thao tác ghi khác hoàn tất. ViewModel có thể chuyển Flow thành `StateFlow<NotesUiState>`, còn Compose thu thập theo vòng đời. Hàm `suspend` cho lệnh tạo/xóa mô tả một hành động bất đồng bộ có kết quả, cho phép gọi thuận tiện trong coroutine và truyền lỗi/hủy.

**Không nhầm Flow với việc tự chạy mọi lúc:** cold Flow thường chỉ chạy phần producer khi có collector. Khi chuyển Flow thành `StateFlow` qua `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...))`, logic chia sẻ và phạm vi thu thập thay đổi theo chính sách đã chọn.

### Repository interface có bắt buộc không?

Không phải mọi dự án đều phải tạo interface cho mỗi class chỉ để đủ “các lớp kiến trúc”. Interface đặc biệt hữu ích khi có **nhiều implementation, hợp đồng công khai giữa module, hoặc muốn thay thế bằng fake trong test**. Có thể bắt đầu với class repository cụ thể cho ứng dụng nhỏ, nhưng vẫn nên giữ ViewModel không phụ thuộc trực tiếp vào nguồn dữ liệu.

Bài này chủ động sử dụng interface để làm rõ ý tưởng **che cách lấy và lưu dữ liệu** và thực hành thay thế implementation.

## 3. Dữ liệu cục bộ: entity, DAO và Room database

Room là implementation của **local data source**. Mỗi bảng và truy vấn là chi tiết nội bộ data layer; lớp UI không cần biết.

### 3.1. Entity ghi chú

```kotlin
// data/local/NoteEntity.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)
```

ID `0L` được dùng khi tạo bản ghi mới để Room sinh ID phù hợp theo cấu hình `autoGenerate`. `NoteEntity` được tối ưu theo lưu trữ; về sau có thể thêm `syncStatus`, `serverId`, version hoặc dấu sửa đổi nội bộ mà **không bắt UI phải nhận toàn bộ thông tin đó**.

### 3.2. DAO

```kotlin
// data/local/NoteDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "ORDER BY updatedAtMillis DESC, id DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Insert
    suspend fun insert(note: NoteEntity): Long

    @Query("DELETE FROM notes WHERE id = :noteId")
    suspend fun deleteById(noteId: Long): Int
}
```

DAO biết `NoteEntity`, câu SQL và Room; repository che những chi tiết này. Khi bảng thay đổi, sửa data layer và migration cần thiết, không sửa truy vấn trong composable.

`observeAll()` trả Flow, để Room phát kết quả mới khi bảng liên quan bị invalidated. Với truy vấn phức tạp, Flow có thể được phát sau những thay đổi chưa làm thay đổi kết quả; có thể dùng `distinctUntilChanged()` ở nơi thích hợp nếu việc xử lý dữ liệu lặp gây tốn kém.

### 3.3. Database

```kotlin
// data/local/NotesDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

`exportSchema = true` khuyến khích quản lý lịch sử schema/migration; dự án cần cấu hình thư mục xuất schema tương ứng với công cụ Room/KSP đang dùng. Đừng dựa vào `fallbackToDestructiveMigration()` tùy tiện trong ứng dụng chứa dữ liệu thật: nó có thể gây mất dữ liệu khi migration không được cung cấp.

Để biên dịch các đoạn này, dự án cần Room Runtime, Room KTX (nếu sử dụng các extension tương ứng), annotation processor bằng KSP/KAPT theo cấu hình hỗ trợ và Kotlin/AGP tương thích. Bài **không ghim số phiên bản**; dùng catalog và hướng dẫn tương thích của dự án.

## 4. Implementation repository dùng Room: map model và che nguồn

Giữ việc chuyển `NoteEntity` thành `Note` bên trong data layer:

```kotlin
// data/local/NoteMappers.kt
fun NoteEntity.asNote(): Note =
    Note(
        id = id,
        title = title,
        content = content,
        updatedAtMillis = updatedAtMillis
    )
```

Cài đặt repository:

```kotlin
// data/RoomNotesRepository.kt
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val noteDao: NoteDao,
    private val nowMillis: () -> Long = System::currentTimeMillis
) : NoteRepository {

    override fun observeNotes(): Flow<List<Note>> =
        noteDao.observeAll().map { entities ->
            entities.map { entity -> entity.asNote() }
        }

    override suspend fun createNote(
        title: String,
        content: String
    ): Long {
        val cleanTitle = title.trim()
        require(cleanTitle.isNotEmpty()) {
            "Tiêu đề ghi chú không được để trống"
        }

        return noteDao.insert(
            NoteEntity(
                title = cleanTitle,
                content = content,
                updatedAtMillis = nowMillis()
            )
        )
    }

    override suspend fun deleteNote(noteId: Long): Boolean =
        noteDao.deleteById(noteId) > 0
}
```

Nhờ repository:

1. **ViewModel không thấy `NoteEntity`** hay kiểu `Int` của số dòng bị xóa.
2. Quy tắc tiêu đề không rỗng và cách tạo `updatedAtMillis` có một chỗ tập trung.
3. `nowMillis` được **inject như một hàm** để kiểm thử dễ định giờ; production dùng đồng hồ hệ thống.
4. Nếu mai sau đổi schema, tách dữ liệu nội bộ hoặc thêm cache, có thể sửa implementation mà hợp đồng UI chưa cần đổi.

**Không lạm dụng mapper:** với ví dụ đơn giản, `Note` và `NoteEntity` có vẻ giống nhau. Việc tách vẫn hữu ích khi domain model thực sự cần ổn định trước thay đổi lưu trữ hoặc khi có trường nội bộ không nên lộ ra UI. Nếu chỉ copy từng trường qua nhiều lớp không đem lợi ích và tạo chi phí bảo trì, hãy cân nhắc mức phân tách phù hợp với quy mô dự án.

### Ranh giới và lỗi

`require(...)` phát sinh `IllegalArgumentException` khi dữ liệu đầu vào không hợp lệ. `noteDao.insert(...)` có thể thất bại do lỗi database. **Đừng bắt `Exception` rồi trả một ID giả như `-1L`**, vì ViewModel có thể hiểu nhầm đã lưu thành công.

Một chiến lược lớn hơn là định nghĩa `RepositoryError` hoặc kiểu kết quả tường minh cho các lỗi dự kiến; nếu dùng `Result`, nhớ rằng `runCatching` có thể bắt cả `CancellationException`. Trong các ví dụ coroutine, luôn để tín hiệu hủy được truyền tiếp. Repository không nên tự hiển thị Snackbar hoặc Toast, vì dữ liệu có thể được gọi từ ViewModel, Worker và các tác vụ không có màn hình.

### Repository và “main-safe”

Hàm DAO `suspend`/Room thường cung cấp cơ chế chạy truy vấn tránh chặn main thread; không cần bọc tất cả thao tác Room trong `withContext(Dispatchers.IO)` một cách máy móc. Tuy nhiên nếu repository thực hiện **đọc file blocking, mã hóa nặng hoặc xử lý CPU lớn**, data layer phải chuyển việc đó sang dispatcher phù hợp và được inject/test theo nhu cầu. Mục tiêu là repository **an toàn khi được gọi từ main thread**, không có nghĩa mọi mã phải chạy trên main thread.

## 5. ViewModel chỉ phụ thuộc NoteRepository

Màn hình Compose chỉ cần một danh sách ghi chú và thông tin đang thao tác. ViewModel sẽ chuyển Flow dữ liệu thành `StateFlow` dành cho UI. Ví dụ dưới đây chỉ minh họa trường hợp cơ bản: dữ liệu đọc được từ repository, hành động tạo/xóa và lỗi nhập liệu.

```kotlin
// ui/NotesViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val errorMessage: String? = null
)

class NotesViewModel(
    private val repository: NoteRepository
) : ViewModel() {
    private val operationError = MutableStateFlow<String?>(null)

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes(),
            operationError
        ) { notes, error ->
            NotesUiState(notes = notes, errorMessage = error)
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState()
        )

    fun addNote(title: String, content: String) {
        viewModelScope.launch {
            try {
                repository.createNote(title, content)
                operationError.value = null
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (invalid: IllegalArgumentException) {
                operationError.value = invalid.message
            }
            // Lỗi storage khác được xử lý theo error contract
            // của repository trong dự án hoàn chỉnh.
        }
    }

    fun deleteNote(noteId: Long) {
        viewModelScope.launch {
            repository.deleteNote(noteId)
        }
    }

    fun clearError() {
        operationError.value = null
    }
}
```

Những điểm cần chú ý:

- ViewModel **không** import Room, không thực hiện SQL, không biết database lưu ở đâu.
- `combine` ghép dữ liệu từ repository với lỗi nhập liệu; khi `Flow` mới phát, UI phản ánh danh sách mới.
- `stateIn` giúp biểu diễn dòng dữ liệu thành `StateFlow` có giá trị ban đầu. `SharingStarted.WhileSubscribed(5_000)` cho phép upstream tiếp tục trong một thời gian ngắn sau khi không còn subscriber; **không có nghĩa UI vẫn thu thập khi màn hình đã dừng**.
- `CancellationException` được ném lại, không biến thành lỗi nhập liệu.
- Đoạn ví dụ chưa trình bày đầy đủ `Loading/DatabaseError` và cách nhận diện lỗi ghi cụ thể. Khi sản xuất, cần bổ sung handling theo hợp đồng repository; **không để lỗi dữ liệu ngoài dự kiến thoát ra từ ViewModel mà không được giám sát**.

Nếu lưu ghi chú gặp lỗi database thực sự, ViewModel nên hiển thị trạng thái lỗi phù hợp và giữ nguyên dữ liệu người dùng đã nhập. Có thể bổ sung một kiểu `sealed interface NoteWriteResult` cho kết quả dự kiến, hoặc repository ném ngoại lệ domain cụ thể để ViewModel bắt. Không gắn mọi lỗi bất ngờ với câu “Không có ghi chú”.

### ViewModel không phải repository thứ hai

ViewModel sở hữu `UiState`, các thao tác gắn với màn hình, kiểm tra dữ liệu form ở mức UI và trạng thái loading. Repository sở hữu chiến lược dữ liệu; không đặt hai thuật toán đồng bộ tương tự nhau trong nhiều ViewModel. Nếu một nghiệp vụ phức tạp được dùng chung bởi nhiều màn hình, có thể bổ sung **domain/use-case layer**, nhưng nó không thay thế repository.

## 6. Jetpack Compose chỉ nhận UiState và callback

Ví dụ tuyến màn hình (route) nhận ViewModel được cung cấp từ tầng điều phối, rồi chuyển dữ liệu xuống composable thuần hiển thị:

```kotlin
// ui/NotesRoute.kt
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        notes = state.notes,
        error = state.errorMessage,
        onAdd = viewModel::addNote,
        onDelete = viewModel::deleteNote
    )
}
```

Composable nội dung có thể là:

```kotlin
// ui/NotesScreen.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    notes: List<Note>,
    error: String?,
    onAdd: (title: String, content: String) -> Unit,
    onDelete: (id: Long) -> Unit
) {
    var title by rememberSaveable { mutableStateOf("") }

    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )
        Button(onClick = { onAdd(title, "") }) {
            Text("Thêm ghi chú")
        }
        if (error != null) {
            Text("Không thể tạo ghi chú: $error")
        }

        LazyColumn {
            items(notes, key = { note -> note.id }) { note ->
                Row(modifier = Modifier.fillMaxWidth()) {
                    Text(
                        text = note.title,
                        modifier = Modifier.weight(1f)
                    )
                    TextButton(onClick = { onDelete(note.id) }) {
                        Text("Xóa")
                    }
                }
            }
        }
    }
}
```

Mẫu này cố ý **chưa xóa ô nhập sau khi lưu**: callback `onAdd` không trả tín hiệu hoàn tất, nên UI chưa có cơ sở khẳng định ghi thành công. Trong ứng dụng thực, hãy thêm trạng thái lưu thành công hoặc event được kiểm soát, rồi mới xóa form khi thao tác thật sự hoàn tất. Đây là điểm quan trọng để không đánh đồng “đã bấm nút” với “đã lưu vào Room”.

**Tách route và screen:** `NotesRoute` cần ViewModel và xử lý collect `StateFlow` theo vòng đời, còn `NotesScreen` chỉ dùng danh sách/callback. Do đó có thể Preview `NotesScreen` bằng fake `List<Note>` mà không cần dựng database hoặc Android ViewModel trong Preview.

Lưu ý `collectAsStateWithLifecycle` thuộc dependency `androidx.lifecycle:lifecycle-runtime-compose`. Các Composable trong ví dụ cần được gọi dưới `MaterialTheme` trong ứng dụng thật. `NotesScreen` sử dụng `Modifier.weight` bên trong scope `Row`, nên Kotlin có thể nhận extension thông qua receiver scope của layout (không tự thêm import không phù hợp). Với lỗi form, dùng `supportingText` và `isError` để cải thiện khả năng tiếp cận khi hoàn thiện UI.

## 7. Cung cấp implementation đúng chỗ: dependency injection

Muốn ViewModel chỉ biết interface, phải có **điểm lắp ráp phụ thuộc** (*composition root*) ở biên ứng dụng. Tại đó, tạo Room database, lấy DAO, tạo repository, rồi đưa vào ViewModel. Trong sản phẩm có thể dùng Hilt; bản đơn giản có thể dùng injection thủ công.

Sơ đồ:

```mermaid
flowchart LR
    A["Application / DI container"] --> B["NotesDatabase"]
    B --> C["NoteDao"]
    C --> D["RoomNotesRepository"]
    D -->|"đưa vào constructor"| E["NotesViewModel"]
    E --> F["NotesRoute"]
    G["FakeNotesRepository"] -.->|"thay thế trong test"| E
```

Ví dụ đơn giản, tạo database một lần ở tầng application (không tạo lại mỗi recomposition):

```kotlin
// AppContainer.kt (minh họa phương thức lắp ráp)
class AppContainer(context: Context) {
    private val database = Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    ).build()

    val notesRepository: NoteRepository =
        RoomNotesRepository(database.noteDao())
}
```

Cần import `android.content.Context` và `androidx.room.Room`, khởi tạo `AppContainer` một lần hoặc dùng DI container. Ví dụ không tự trình bày đầy đủ lifecycle của `Application`, `ViewModelProvider.Factory`/Hilt và Navigation vì mục tiêu là ranh giới repository. Khi thêm Hilt, binding implementation của interface nên nằm ở module DI thích hợp; không tự khởi tạo database trong mỗi composable.

**Sai:** `@Composable fun NotesScreen() { val db = Room.databaseBuilder(...).build() }` — database có nguy cơ được tạo lại khi recomposition và giao diện biết quá nhiều về lưu trữ. **Đúng:** DI giữ database/repository ở phạm vi thích hợp, ViewModel nhận qua constructor, UI nhận `UiState`.

## 8. Đổi implementation sang fake mà ViewModel không thay đổi

Một lợi ích rất cụ thể của repository là có thể tạo **fake in-memory** để kiểm thử ViewModel hoặc dựng UI Preview mà không mở database, không có mạng và không cần đồng hồ hệ thống.

```kotlin
// test/FakeNotesRepository.kt
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class FakeNotesRepository(
    private val nowMillis: () -> Long = { 1_000L }
) : NoteRepository {
    private val notes = MutableStateFlow<List<Note>>(emptyList())
    private var nextId = 1L

    override fun observeNotes(): Flow<List<Note>> =
        notes.asStateFlow()

    override suspend fun createNote(
        title: String,
        content: String
    ): Long {
        val cleanTitle = title.trim()
        require(cleanTitle.isNotEmpty()) {
            "Tiêu đề ghi chú không được để trống"
        }
        val id = nextId++
        val note = Note(
            id = id,
            title = cleanTitle,
            content = content,
            updatedAtMillis = nowMillis()
        )
        notes.update { current -> listOf(note) + current }
        return id
    }

    override suspend fun deleteNote(noteId: Long): Boolean {
        val existed = notes.value.any { it.id == noteId }
        notes.update { current ->
            current.filterNot { note -> note.id == noteId }
        }
        return existed
    }
}
```

**Điểm then chốt:** `FakeNotesRepository` và `RoomNotesRepository` đều triển khai cùng interface. Khi ứng dụng gọi `repository.createNote(...)` rồi tiếp tục thu thập `observeNotes()`, bản fake phát trạng thái mới qua `MutableStateFlow`; bản Room phát qua quan sát database.

| Thuộc tính | FakeNotesRepository | RoomNotesRepository |
| --- | --- | --- |
| Nguồn dữ liệu | Bộ nhớ trong tiến trình kiểm thử. | SQLite thông qua Room. |
| Quan sát | `MutableStateFlow`. | Flow từ `NoteDao`. |
| Tạo ID | Đếm đơn giản trong fake. | Room sinh ID theo schema. |
| Tồn tại sau khi đóng tiến trình | Không. | Có, nếu database còn nguyên. |
| Độ phức tạp chạy test | Thấp, không cần emulator nếu test thuần coroutine. | Thường cần Room/instrumentation hoặc Robolectric tùy cấu hình. |
| Khả năng phát hiện lỗi SQL/migration | Không. | Có thể kiểm tra bằng test database thật. |

**Fake không đồng nghĩa production database.** Fake trên chỉ phù hợp test tuần tự, minh họa thuật toán cơ bản. `nextId++` trong fake không bảo đảm an toàn khi có nhiều coroutine ghi đồng thời; test concurrency cần thêm `Mutex` hoặc một cơ chế serialize đáng tin cậy. Fake cũng không mô phỏng transaction, constraint, query invalidation và lỗi disk thực tế, nên không thay thế kiểm thử Room.

Nếu muốn test giao diện Compose thuần hiển thị, thậm chí không cần dựng ViewModel:

```kotlin
@Preview(showBackground = true)
@Composable
fun NotesScreenPreview() {
    MaterialTheme {
        NotesScreen(
            notes = listOf(
                Note(
                    id = 7L,
                    title = "Ghi chú mẫu",
                    content = "Tạo từ dữ liệu giả",
                    updatedAtMillis = 1_000L
                )
            ),
            error = null,
            onAdd = { _, _ -> },
            onDelete = {}
        )
    }
}
```

Đây là một Preview riêng, cần import `Preview`, `Composable` và `MaterialTheme` của Compose. Không khởi tạo Room database chỉ để xem trước một thẻ ghi chú.

## 9. Nhiều data source: repository làm bộ điều phối, không phải nơi cộng dồn dữ liệu tùy ý

Khi ứng dụng hỗ trợ **offline-first**, repo thường có ít nhất local data source (Room) và remote data source (HTTP/API). Hai nguồn có thể không nhất quán trong một khoảng thời gian: ghi chú đã sửa khi offline nhưng server chưa nhận, dữ liệu server thay đổi trên thiết bị khác, hoặc mạng chập chờn trong lúc đồng bộ.

**Đừng để ViewModel tự ghép hai danh sách**:

```kotlin
// Không nên ở ViewModel:
val localNotes = noteDao.observeAll()
val remoteNotes = api.getNotes()
// ...tự merge ở UI hoặc mỗi màn hình tự định nghĩa conflict resolution.
```

Cách này làm mỗi màn hình có thể dùng một quy tắc khác nhau; offline dễ hiện dữ liệu cũ hoặc ghi đè thay đổi chưa đồng bộ.

### Single source of truth (một nguồn sự thật)

Với ứng dụng ghi chú offline-first, chọn **Room làm nguồn sự thật cho dữ liệu UI** là chiến lược phổ biến:

```mermaid
flowchart LR
    U["NotesScreen"] -->|"UiState"| V["NotesViewModel"]
    V -->|"observeNotes()"| R["NoteRepository"]
    R -->|"Flow<List<Note>>"| L["Room: nguồn sự thật"]
    W["SyncWorker"] -->|"sync()"| R
    R -->|"đọc/ghi thay đổi"| A["Remote API"]
    A -->|"dữ liệu mới sau xử lý xung đột"| R
    R -->|"ghi transaction"| L
    L -->|"Room Flow phát lại"| V
```

Luồng đọc:

1. Màn hình mở và thu thập `StateFlow` của ViewModel.
2. Repository cung cấp `Flow<List<Note>>` đến từ **Room**, nên dữ liệu vẫn đọc được khi mất mạng.
3. Một luồng đồng bộ khác tải thay đổi từ API, xử lý xung đột và ghi về Room.
4. Room phát thay đổi qua Flow; ViewModel/Compose nhận danh sách mới **không cần tự gọi refresh UI**.

Luồng ghi:

1. ViewModel gọi `repository.createNote(title, content)`.
2. Repository ghi dữ liệu cục bộ và đánh dấu trạng thái chờ đồng bộ (khi kiến trúc có sync).
3. UI thấy ghi chú trong Room ngay, có thể hiển thị “Đã lưu trên thiết bị”.
4. Worker đồng bộ dữ liệu lên server sau khi có điều kiện; repository cập nhật trạng thái đồng bộ trong Room.
5. Chỉ khi server xác nhận mới báo “Đã đồng bộ”.

**Room là nguồn sự thật** ở đây có nghĩa **UI đọc dữ liệu đã được chuẩn hóa trong Room**, không có nghĩa Room luôn chứa bản mới nhất của server khi đang offline. Repository phải có quy tắc rõ ràng để tiến gần trạng thái đồng bộ và giải quyết xung đột.

### Remote data source là chi tiết implementation

Một interface mạng có thể là:

```kotlin
// data/remote/RemoteNotesDataSource.kt
interface RemoteNotesDataSource {
    suspend fun fetchChanges(sinceCursor: String?): RemoteNotesPage
    suspend fun uploadChanges(changes: List<PendingNoteChange>)
}

data class RemoteNotesPage(
    val items: List<RemoteNote>,
    val nextCursor: String?
)
```

`RemoteNote` và `PendingNoteChange` là các kiểu mô hình mạng **chỉ minh họa**, được định nghĩa theo API cụ thể của sản phẩm. Tương tự, `RemoteNotesPage` ở đây không ngụ ý mọi server đều có pagination hoặc cursor. Điểm cần học là **ViewModel không nhìn thấy những kiểu mạng này**: chỉ repository và data layer làm việc với chúng.

### Đừng giải quyết xung đột bằng cách “replace tất cả”

Một lỗi thường gặp là tải danh sách server rồi `DELETE FROM notes` toàn bộ và chèn lại. Nếu người dùng đã tạo ghi chú offline, cách đó có thể xóa dữ liệu chưa đồng bộ. Trong app thật cần xem xét:

- **Định danh:** ID nội bộ, ID server và cách ánh xạ ổn định.
- **Trạng thái pending:** bản ghi đã sửa local nhưng chưa upload, cờ `isDirty` hoặc một bảng outbox.
- **Xóa:** tombstone hoặc sự kiện xóa, tránh để bản ghi vừa xóa lại “sống dậy” khi đồng bộ.
- **Xung đột:** revision/version, ETag, thời gian server, chính sách chọn bản mới, merge hoặc yêu cầu người dùng quyết định.
- **Tính nguyên tử:** transaction Room khi cập nhật nhiều bảng có liên hệ; tránh UI thấy trạng thái nửa chừng.
- **Khả năng retry:** upload lại phải an toàn, idempotent nếu server/API hỗ trợ; tránh ghi trùng khi mạng mất phản hồi.

`updatedAtMillis` của thiết bị có thể sai do đồng hồ khác nhau. Đừng coi “timestamp lớn hơn” là chiến lược xử lý conflict hoàn hảo nếu chưa có hợp đồng server về tính đúng và thứ tự thay đổi.

## 10. Kết hợp WorkManager mà không làm repository phụ thuộc màn hình

WorkManager phù hợp với **công việc bền vững** như đồng bộ những thay đổi đang chờ, có thể được trì hoãn cho đến khi mạng sẵn sàng. Nó **không phải repository**: Worker là bộ điều phối thời điểm thực hiện; repository quyết định cách lấy/ghi/đồng bộ dữ liệu.

Nếu app có đồng bộ, có thể mở rộng hợp đồng cho phía Worker bằng một interface riêng:

```kotlin
interface SyncableNotesRepository {
    suspend fun syncPendingChanges()
}
```

Một implementation có thể đồng thời triển khai `NoteRepository` cho UI và `SyncableNotesRepository` cho Worker, hoặc để hai interface được điều phối qua một lớp chuyên trách. **Không cần ép UI biết `syncPendingChanges()`** nếu UI chỉ cần quan sát danh sách.

Ví dụ thân Worker, giả sử hệ thống dependency injection đã cung cấp `syncRepository`:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.io.IOException
import kotlinx.coroutines.CancellationException

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncRepository: SyncableNotesRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result =
        try {
            syncRepository.syncPendingChanges()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            Result.retry()
        }
}
```

**Quan trọng:** WorkManager không tự khởi tạo được constructor có tham số repository bổ sung bằng WorkerFactory mặc định. Cần cấu hình **custom WorkerFactory** hoặc cơ chế Hilt/assisted injection tương thích để tạo class này. Đoạn trên minh họa ranh giới trách nhiệm, chưa phải cấu hình Worker chạy hoàn chỉnh.

Khi được phép lập lịch từ tầng điều phối ứng dụng:

```kotlin
val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "notes-sync",
    ExistingWorkPolicy.KEEP,
    request
)
```

Cần import các API WorkManager tương ứng và `Context`. `ExistingWorkPolicy.KEEP` giữ work hiện có chưa kết thúc dưới cùng tên, tránh xếp thêm công việc tương tự trong trường hợp phù hợp. Đây là **một chính sách lựa chọn**, không phải luôn đúng: nếu cần thay thế work hay thực hiện lần lượt mọi job độc lập, phải chọn chính sách khác.

Phía repository phải xử lý retry an toàn. Ví dụ Worker được chạy lại sau khi upload lên server đã thành công nhưng trước khi ghi nhận kết quả vào local: API upload cần idempotency hay phương án chống trùng. `Result.retry()` chỉ phù hợp lỗi có khả năng khôi phục; với lỗi không thể sửa bằng thử lại, cần phân loại kết quả và theo dõi trạng thái phù hợp.

**Đừng gọi `enqueueUniqueWork` trong composable trên mỗi lần recomposition.** Lập lịch từ ViewModel/use case hoặc tầng điều phối có chủ đích theo sự kiện, rồi UI đọc trạng thái WorkInfo qua Flow hoặc repository. Kết quả đồng bộ phải được lưu ở nơi có thể xem lại, không chỉ trong một snackbar có thể biến mất khi người dùng rời màn hình.

## 11. Lỗi, hủy coroutine và ranh giới nghiệp vụ

Repository che **cách lấy dữ liệu**, không có nghĩa che mọi lỗi rồi giả vờ thành công. Lớp trên cần biết điều gì là lỗi đầu vào, điều gì là lỗi lưu trữ/mạng dự kiến và điều gì là yêu cầu hủy.

| Loại tình huống | Cách thiết kế hợp đồng |
| --- | --- |
| Tiêu đề rỗng | Trả lỗi hợp lệ hoặc ném `IllegalArgumentException` có chủ đích; UI giải thích cách sửa. |
| Ghi Room thất bại | Không trả ID giả như `0`/`-1`; đưa ra lỗi dữ liệu hoặc trạng thái Failed phù hợp. |
| API mất mạng | Giữ thay đổi đã lưu local, đánh dấu chờ đồng bộ và retry khi có điều kiện nếu ứng dụng offline-first. |
| Người dùng rời màn hình | Coroutine `viewModelScope` có thể bị hủy khi ViewModel bị clear; để `CancellationException` truyền tiếp. |
| Worker bị hệ thống dừng | Tôn trọng cancellation, không báo “Đã đồng bộ”; giữ dữ liệu pending để đồng bộ sau. |
| Lỗi lập trình | Không bắt rộng rồi biến thành danh sách rỗng khiến lỗi khó phát hiện. |

**Ví dụ wrapper lỗi có chủ đích** khi data layer xác định được một nhóm lỗi lưu trữ:

```kotlin
class NoteStorageFailure(
    message: String,
    cause: Throwable
) : RuntimeException(message, cause)
```

Khi mapping ngoại lệ driver/SQL sang `NoteStorageFailure`, hãy chọn **đúng những ngoại lệ dự kiến** mà Room/SQLite driver phiên bản đang dùng có thể ném; không nên `catch (Throwable)` để gộp `OutOfMemoryError`, `CancellationException` và lỗi hệ thống làm một.

Ví dụ ViewModel xử lý một exception kiểu domain sau khi repository đã map:

```kotlin
viewModelScope.launch {
    try {
        repository.createNote(title, content)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (invalid: IllegalArgumentException) {
        errorState.value = "Tiêu đề không được để trống"
    } catch (storage: NoteStorageFailure) {
        errorState.value = "Chưa thể lưu ghi chú, hãy thử lại"
    }
}
```

`errorState` là state do ViewModel sở hữu trong ví dụ minh họa. Việc mapping cụ thể ở data layer phải được bổ sung trong implementation thực tế; đừng chép đoạn `catch (NoteStorageFailure)` rồi tin rằng mọi lỗi Room đã được xử lý nếu repository chưa có cơ chế mapping đó.

### Không nuốt CancellationException

Hàm `runCatching { ... }` của Kotlin bắt `Throwable`, bao gồm cả `CancellationException`. Nếu dùng nó để bao một lời gọi suspend, phải có chiến lược truyền lại hủy thay vì biến hủy thành `Result.failure` rồi tiếp tục công việc sai vòng đời.

```kotlin
suspend fun <T> catchExpectedFailures(
    block: suspend () -> T
): kotlin.Result<T> =
    try {
        kotlin.Result.success(block())
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (e: NoteStorageFailure) {
        kotlin.Result.failure(e)
    }
```

Bản này chỉ chuyển `NoteStorageFailure` thành kết quả lỗi dự kiến, không che lỗi lập trình. Nếu sản phẩm cần kiểu lỗi có cấu trúc, có thể dùng `sealed interface DataResult<T>` hoặc kiểu tương đương, nhưng tránh dựng thêm trừu tượng chỉ để bao mọi lời gọi bằng `Success/Failure` mà không có ý nghĩa.

### Những gì repository không nên giấu

Repository che **công nghệ** và **chính sách truy cập**, không che các lựa chọn mà UI/nghiệp vụ buộc phải biết. Chẳng hạn, UI cần được cho biết một ghi chú chỉ mới `SavedLocally` và chưa `Synced` nếu trạng thái đó ảnh hưởng kỳ vọng người dùng. Hợp đồng repository có thể chứa `SyncStatus` có ý nghĩa nghiệp vụ, nhưng không nên lộ mã HTTP/`Response`/`Cursor` của API ngoài lên ViewModel.

## 12. Kiểm thử repository theo từng lớp

Repository tốt dễ thay thế bằng fake, nhưng fake không thể xác minh SQL hoặc quá trình đồng bộ. Một kế hoạch kiểm thử nhiều tầng:

| Tầng | Dùng gì | Điều cần chứng minh |
| --- | --- | --- |
| Fake repository | `MutableStateFlow` và đồng hồ cố định. | Tạo/xóa phát đúng trạng thái, ID và nội dung hợp đồng. |
| Room repository | Database Room in-memory trên môi trường test tương thích. | DAO map đúng dữ liệu, truy vấn/sắp xếp, tính chất transaction, xóa theo ID. |
| ViewModel | Fake `NoteRepository` + coroutine test dispatcher. | `StateFlow` cập nhật, input invalid không gọi lưu, trạng thái lỗi đúng. |
| Compose UI | Fake `UiState` và callback/test rule. | Danh sách, nút Thêm/Xóa, trạng thái rỗng/error, không cần database thật. |
| Offline sync | Fake remote + local Room hoặc fake với điều kiện lỗi. | Mất mạng, retry, idempotency, conflict, pending và tombstone không mất dữ liệu. |
| Integration/end-to-end | Emulator/thiết bị, WorkManager test utilities. | Kết nối thật giữa các thành phần, constraints, dừng/khởi động và trạng thái user nhìn thấy. |

### Test hợp đồng bằng fake

Ví dụ Kotlin unit test thuần, dùng `kotlinx-coroutines-test` và `kotlin.test` hoặc JUnit assertions thích hợp:

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FakeNotesRepositoryTest {
    @Test
    fun createAndDeleteChangesObservedNotes() = runTest {
        val repository = FakeNotesRepository(
            nowMillis = { 123L }
        )

        assertTrue(repository.observeNotes().first().isEmpty())

        val id = repository.createNote(
            title = "  Học Repository  ",
            content = "Room và Flow"
        )
        val stored = repository.observeNotes().first().single()

        assertEquals(id, stored.id)
        assertEquals("Học Repository", stored.title)
        assertEquals(123L, stored.updatedAtMillis)

        val deleted = repository.deleteNote(id)
        assertTrue(deleted)
        assertFalse(repository.deleteNote(id))
        assertTrue(repository.observeNotes().first().isEmpty())
    }
}
```

Test này chứng minh fake tuân thủ một phần hợp đồng, **chưa chứng minh Room chạy đúng**. Cần thêm test repository dùng Room in-memory: chèn ghi chú, thu thập Flow, thử xóa, đóng database và kiểm tra migration nếu ứng dụng đã nâng schema.

### Vì sao ViewModel test không cần database?

Đặt `FakeNotesRepository` trong constructor của ViewModel. Khi test gọi `addNote`, theo dõi `uiState` sau khi coroutine test scheduler thực thi. Không cần sửa mã ViewModel để nó “biết đang ở môi trường test”. Nếu ViewModel tự tạo `Room.databaseBuilder(...)` thì gần như không thể làm điều này một cách gọn gàng.

## 13. Dấu hiệu repository đang thiết kế chưa tốt

| Dấu hiệu | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Composable import `NoteDao`, `Retrofit`, `RoomDatabase` | UI phụ thuộc data source cụ thể. | Hoist UI state, đưa thao tác dữ liệu qua ViewModel → Repository. |
| ViewModel kết hợp HTTP response với query SQL | Quy tắc lấy/ghi phân tán, khó test và khó offline. | Đưa phối hợp local/remote xuống data layer. |
| Repository trả `Flow<List<NoteEntity>>` cho UI | Schema database rò rỉ, migration kéo theo thay đổi UI. | Map thành model ổn định như `Note`. |
| Repository chỉ là wrapper 1:1 nhưng không có ranh giới rõ | Tạo trừu tượng vô nghĩa hoặc lệ thuộc DAO. | Thiết kế API theo hành vi ứng dụng; giữ lớp đơn giản khi chưa có nhu cầu nhiều nguồn. |
| Mỗi ViewModel tự mở một database | Tốn tài nguyên, khó quản lý vòng đời và test. | Dùng DI/container, phạm vi database/repository phù hợp. |
| Ghi vào API rồi UI lấy kết quả API, Room không cập nhật | UI dùng nhiều nguồn sự thật, dễ không nhất quán offline. | Chọn single source of truth, chuẩn hóa trước khi phát UI. |
| Mất mạng thì trả `emptyList()` dù Room có dữ liệu | Người dùng bị nhầm “không có ghi chú” với “mạng lỗi”. | Đọc nguồn local và biểu diễn lỗi sync riêng. |
| Đồng bộ server `DELETE` bảng local rồi ghi đè | Có thể mất dữ liệu chưa đồng bộ. | Outbox, revision, tombstone, chính sách conflict và transaction. |
| `runCatching` bắt luôn hủy rồi trả lỗi | Coroutine không kết thúc đúng, trạng thái sai. | Ném lại `CancellationException`, bắt lỗi dự kiến. |
| UI gửi `WorkManager.enqueue` từ mỗi recomposition | Có nguy cơ lập lịch nhiều lần, phân tán orchestration. | Lập lịch ở event handler / use case / tầng app, dùng unique work khi phù hợp. |
| Test fake pass nhưng Room thật lỗi | Fake không mô phỏng SQL và migration. | Bổ sung test DAO/database/integration. |
| Repository có tham chiếu Activity, View hoặc `SnackbarHostState` | Data layer phụ thuộc vòng đời và trình bày UI. | Tách UI callback/state ra ViewModel và composable. |

**Lưu ý kiến trúc:** repository không phải “một class nhận hàng trăm dependency và xử lý toàn bộ ứng dụng”. Mỗi repository nên có phạm vi dữ liệu/khái niệm rõ ràng, API tương đối nhỏ, quy tắc nhất quán. Nếu một thao tác liên quan nhiều repository và được sử dụng ở nhiều màn hình, cân nhắc thêm use case/domain layer thay vì biến mọi thứ thành một `AppRepository`.

## 14. Bài thực hành: che dữ liệu ghi chú và đổi implementation

**Tình huống:** Một ứng dụng Android Kotlin/Jetpack Compose đang hiển thị ghi chú từ `NoteDao` ngay trong ViewModel. Nhóm muốn chuẩn bị thêm đồng bộ offline và test mà không cần mở database ở mỗi ca test. Hiện tại dữ liệu đã có Room, còn API chưa triển khai. Bạn được yêu cầu giữ nguyên hành vi giao diện: đọc danh sách ghi chú mới nhất, thêm ghi chú, xóa ghi chú.

Mã cũ:

```kotlin
class OldNotesViewModel(
    private val dao: NoteDao
) : ViewModel() {
    val notes = dao.observeAll()

    fun add(title: String, content: String) {
        viewModelScope.launch {
            dao.insert(
                NoteEntity(
                    title = title,
                    content = content,
                    updatedAtMillis = System.currentTimeMillis()
                )
            )
        }
    }
}
```

Yêu cầu:

1. Chỉ ra **ba chi tiết lưu trữ** mà ViewModel đang biết và lý do chúng gây phụ thuộc.
2. Định nghĩa interface `NoteRepository` với ít nhất `observeNotes()`, `createNote(...)`, `deleteNote(...)`. Trả model `Note`, **không trả `NoteEntity`**.
3. Viết implementation `RoomNotesRepository` chuyển `NoteEntity` thành `Note`; ID và timestamp nên được tạo ở đâu? Vì sao cần inject đồng hồ khi test?
4. Sửa ViewModel nhận `NoteRepository` qua constructor, dùng `Flow` cho danh sách và `suspend` trong `viewModelScope` cho thêm/xóa.
5. Tạo fake repository lưu trong `MutableStateFlow`, mô tả cách kiểm thử luồng tạo/xóa ghi chú mà không dùng Room.
6. Giả sử sau này có API: thiết kế đường đi của dữ liệu để **UI luôn đọc Room**, WorkManager đồng bộ qua repository, không ghi đè thay đổi pending khi mất mạng.
7. Phân biệt thông điệp “Đã lưu cục bộ” và “Đã đồng bộ lên server”; nếu server đã nhận một request nhưng client mất kết nối trước phản hồi, điều gì cần được thiết kế để retry không tạo bản ghi trùng?
8. Nêu ít nhất bốn kiểm tra để chắc chắn refactor repository không thay đổi hành vi UI và không làm mất dữ liệu khi offline.

### Tự đối chiếu

**1. Phụ thuộc cũ:** `NoteDao`, `NoteEntity`, `System.currentTimeMillis()` cùng quyết định nơi sinh timestamp và cách insert. ViewModel phụ thuộc schema/DAO/chiến lược lưu, thay vì chỉ gọi hành vi “tạo ghi chú”.

**2. Hợp đồng:** 

```kotlin
interface NoteRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun createNote(title: String, content: String): Long
    suspend fun deleteNote(noteId: Long): Boolean
}
```

**3. Implementation Room:** map entity bằng `asNote()`, `observeNotes()` dùng `dao.observeAll().map { ... }`, `createNote()` gọi `dao.insert` với ID tạo tự động, inject `nowMillis: () -> Long` vào repository để test không phụ thuộc giờ thực. **DAO có thể sinh ID**, repository trả ID theo hợp đồng ứng dụng.

**4. ViewModel:** constructor nhận `NoteRepository`; `viewModelScope` gọi phương thức suspend và truyền kết quả lỗi đúng. UI chỉ đọc `NotesUiState`, không import Room.

**5. Fake:** sử dụng `MutableStateFlow<List<Note>>`, sau mỗi thay đổi phát danh sách mới. Kiểm tra `first()` trước/sau thêm/xóa, ID, tiêu đề đã trim và trạng thái khi xóa ID không tồn tại. Fake không thể thay thế test Room migration.

**6. Offline-first:** Room được chọn làm single source of truth. Ghi local trước, lưu pending sync; Worker gọi repository để đẩy/pull dữ liệu, resolve conflict, rồi cập nhật Room. Khi màn hình trở lại, Flow Room phát trạng thái hiện tại, không phụ thuộc việc Worker đã chạy hay chưa.

**7. Thành công khác nhau:** lưu local không đồng nghĩa server nhận thay đổi. Khi retry, dùng ID/revision/idempotency phù hợp và đánh dấu kết quả đã đồng bộ, tránh tạo bản sao vì một request đã được xử lý nhưng mất phản hồi.

**8. Kiểm tra:** một test fake tạo/xóa; một test Room DAO/flow/migration; một test ViewModel `StateFlow` và lỗi; một test UI Compose danh sách rỗng/thêm/xóa; một kịch bản offline→online xem pending không bị mất; kiểm tra Worker retry/unique work và dữ liệu không bị nhân đôi.

## Ghi nhớ

**Repository che cách lấy và lưu dữ liệu bằng một hợp đồng ổn định**, để ViewModel chỉ yêu cầu dữ liệu/hành động của ứng dụng, còn data layer quản lý Room, API, mapping, đồng bộ và lỗi. `Flow` thích hợp cho dữ liệu được quan sát; hàm `suspend` thích hợp cho hành động ghi. Với offline-first, repository thường lấy **Room làm nguồn sự thật cho UI**, còn WorkManager điều phối đồng bộ bền vững ở nền. Một fake repository giúp test ViewModel nhanh, nhưng vẫn phải test database và đồng bộ thật. Không để chi tiết `NoteDao`/`NoteEntity`/HTTP lọt lên composable hoặc ViewModel.

### Tài liệu tham khảo chính thức

- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): vai trò repository, data source, single source of truth và main-safe.
- [Android Developers — Recommendations for Android architecture](https://developer.android.com/topic/architecture/recommendations): ranh giới UI/data, repository, UDF, StateFlow và dependency injection.
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): phối hợp local/remote, chính sách đọc/ghi, conflict và WorkManager.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): Entity, DAO, database và xử lý dữ liệu trong Room.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền vững, constraints, retry và unique work.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, quan sát dữ liệu và UDF.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): ViewModelScope và thu thập StateFlow theo vòng đời.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): giữ nguyên CancellationException khi xử lý lỗi.
