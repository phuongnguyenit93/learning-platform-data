# Thiết kế interface và generic cho nguồn dữ liệu có thể thay thế

Một ứng dụng Android thường đọc và ghi cùng một loại dữ liệu ở nhiều môi trường. Khi phát triển tính năng ghi chú, bạn có thể muốn lưu dữ liệu bằng **Room** trên thiết bị, dùng bộ nhớ tạm để chạy kiểm thử và sau này đồng bộ với máy chủ. Nếu màn hình Compose gọi trực tiếp từng API lưu trữ, mỗi lần đổi cách lưu dữ liệu sẽ kéo theo sửa ViewModel và giao diện.

Trong chương **Kotlin thực hành** của lộ trình **Android Application Development**, bài này hướng dẫn thiết kế **interface** để quy định hành vi và **generic** để tái sử dụng hợp đồng cho nhiều kiểu dữ liệu. Ta đi từ một mô hình nhỏ đến triển khai trong bộ nhớ, adapter Room, ViewModel, kiểm thử và cách đặt hợp đồng này vào kiến trúc offline-first có WorkManager.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Xác định phần hành vi chung của các nguồn dữ liệu và biểu diễn bằng `interface` Kotlin.
- Dùng tham số kiểu `ID`, `T` để đảm bảo an toàn kiểu ở thời điểm biên dịch.
- Viết một triển khai trong bộ nhớ và một triển khai Room tuân thủ cùng hợp đồng.
- Truyền triển khai phù hợp vào ViewModel mà không sửa code xử lý màn hình.
- Phân biệt nguồn dữ liệu, repository và tác vụ đồng bộ; chọn mức độ tổng quát hóa vừa đủ.
- Kiểm tra rằng các triển khai thay thế nhau không làm thay đổi hành vi đã cam kết.

## 2. Tình huống: cùng một ứng dụng, nhiều cách lưu ghi chú

Giả sử ứng dụng cho phép xem danh sách ghi chú, thêm/sửa ghi chú và xóa ghi chú. Các thao tác này cần hoạt động khi mất mạng.

| Môi trường | Nguồn lưu trữ | Mong muốn của code phía trên |
| --- | --- | --- |
| Chạy thật | Room, lưu trong SQLite trên thiết bị | Dữ liệu còn sau khi đóng và mở lại ứng dụng. |
| Kiểm thử logic | Bộ nhớ tạm | Tạo dữ liệu nhanh, không cần thiết bị hay cơ sở dữ liệu thật. |
| Xem thử UI | Bộ nhớ tạm với dữ liệu mẫu | Xem Compose và thay đổi trạng thái thuận tiện. |
| Đồng bộ | API mạng phối hợp với dữ liệu cục bộ | UI vẫn hiển thị từ dữ liệu cục bộ khi offline. |

Nếu ViewModel tự viết mã gọi `NoteDao` hoặc tự quản lý `MutableMap`, mọi môi trường đòi hỏi một nhánh triển khai riêng. Giải pháp là đặt một **hợp đồng** ở giữa:

```mermaid
flowchart TD
    UI[Compose UI] --> VM[NotesViewModel]
    VM --> C["DataSource<String, Note>"]
    C -. "ứng dụng thực" .-> ROOM[RoomNoteDataSource]
    C -. "kiểm thử / preview" .-> MEM[InMemoryDataSource]
    ROOM --> DAO[NoteDao]
    DAO --> DB[(Room / SQLite)]
```

Mũi tên nét đứt thể hiện lựa chọn triển khai lúc khởi tạo. Ở mỗi lần chạy, ViewModel nhận một đối tượng cụ thể có cùng kiểu hợp đồng; không phải cứ gọi phương thức là ứng dụng đồng thời đọc cả hai nguồn.

## 3. Thiết kế hợp đồng trước khi chọn công nghệ lưu trữ

### 3.1. Mô hình dữ liệu của nghiệp vụ

Ví dụ ghi chú đơn giản dùng một đối tượng Kotlin bất biến:

```kotlin
data class Note(
    val id: String,
    val title: String,
    val updatedAtEpochMs: Long
)
```

`id` là định danh ổn định, `title` là nội dung tiêu đề, còn `updatedAtEpochMs` là thời điểm cập nhật tính bằng mili giây từ Unix epoch. Ở ứng dụng thực tế có thể cần nội dung ghi chú, cờ chờ đồng bộ hoặc phiên bản bản ghi, nhưng chúng chưa cần thiết để hiểu interface và generic.

Đối tượng `Note` là **mô hình nghiệp vụ**. Nó không cần mang `@Entity` của Room hoặc thông tin giao thức HTTP. Nhờ đó, code sử dụng ghi chú không phụ thuộc công nghệ lưu trữ.

### 3.2. Interface có hai tham số kiểu

```kotlin
import kotlinx.coroutines.flow.Flow

interface DataSource<ID : Any, T : Any> {
    fun observeAll(): Flow<List<T>>
    suspend fun getById(id: ID): T?
    suspend fun upsert(item: T)
    suspend fun delete(id: ID)
}
```

Ý nghĩa từng thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `interface` | Định nghĩa các thao tác mà mọi triển khai phải hỗ trợ. |
| `ID : Any` | Kiểu khóa định danh không nullable, ví dụ `String` hoặc `Long`. |
| `T : Any` | Kiểu bản ghi không nullable, ví dụ `Note` hoặc `Task`. |
| `observeAll()` | Trả luồng danh sách để UI quan sát các thay đổi. |
| `getById(id)` | Tìm một bản ghi; trả `null` khi không tồn tại. |
| `upsert(item)` | Thêm mới hoặc cập nhật bản ghi có cùng ID. |
| `delete(id)` | Xóa bản ghi theo ID. |
| `suspend` | Cho phép triển khai thực hiện công việc bất đồng bộ mà không buộc nơi gọi phải biết chi tiết. |

Dùng generic giúp một hợp đồng áp dụng cho nhiều đối tượng:

```kotlin
data class Task(val id: Long, val description: String)

// Nguồn ghi chú: khóa String, dữ liệu Note
val noteSource: DataSource<String, Note> =
    InMemoryDataSource(Note::id)

// Nguồn công việc: khóa Long, dữ liệu Task
val taskSource: DataSource<Long, Task> =
    InMemoryDataSource(Task::id)
```

Ở đây `InMemoryDataSource` sẽ được xây dựng trong phần kế tiếp. Compiler sẽ từ chối những cách dùng sai kiểu, chẳng hạn gọi `noteSource.getById(12L)` hay `taskSource.upsert(Note(...))`.

**Hợp đồng phải nói rõ ngữ nghĩa, không chỉ chữ ký hàm.** Trong bài này, các triển khai cần tuân thủ những quy ước sau:

1. `getById` trả `null` nếu không có bản ghi.
2. `upsert` dùng ID của phần tử để thêm hoặc thay thế bản ghi tương ứng.
3. `delete` với ID không tồn tại được xem là thao tác không làm thay đổi dữ liệu.
4. Khi dữ liệu thay đổi thành công, người đang thu thập `observeAll()` có thể nhận danh sách mới; các phiên bản không cam kết phát ra một sự kiện cho mỗi lần ghi giống hệt nhau.
5. `observeAll()` **không cam kết thứ tự**. Code sử dụng cần sắp xếp nếu màn hình yêu cầu.
6. Lỗi đọc/ghi thực tế có thể phát sinh qua exception hoặc Flow; ứng dụng xử lý ở tầng phù hợp. Không được âm thầm coi một lỗi I/O là danh sách rỗng thành công.

Nếu một nguồn mạng không thể cung cấp luồng thay đổi đúng ngữ nghĩa như trên, không nên gán nó vào hợp đồng chỉ vì các hàm có tên tương tự.

## 4. Triển khai thứ nhất: dữ liệu trong bộ nhớ

Ta cần lớp có thể lưu nhiều loại `T` mà không đoán ID bằng reflection. Constructor nhận hàm `idOf: (T) -> ID` để biết cách lấy khóa.

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update

class InMemoryDataSource<ID : Any, T : Any>(
    private val idOf: (T) -> ID
) : DataSource<ID, T> {

    private val records = MutableStateFlow<Map<ID, T>>(emptyMap())

    override fun observeAll(): Flow<List<T>> =
        records.map { snapshot -> snapshot.values.toList() }

    override suspend fun getById(id: ID): T? =
        records.value[id]

    override suspend fun upsert(item: T) {
        val id = idOf(item)
        records.update { current ->
            current + (id to item)
        }
    }

    override suspend fun delete(id: ID) {
        records.update { current ->
            current - id
        }
    }
}
```

`MutableStateFlow` giữ bản chụp dữ liệu hiện tại; `update` thay thế bản chụp bằng phép cập nhật nguyên tử. Hàm `map` biến mỗi bản chụp dạng `Map<ID, T>` thành `List<T>` mà người dùng giao diện cần. Với `StateFlow`, các cập nhật quá nhanh có thể được gộp khi collector chậm: mục tiêu là quan sát **trạng thái**, không đếm từng sự kiện ghi.

```kotlin
val source: DataSource<String, Note> =
    InMemoryDataSource(Note::id)

source.upsert(
    Note(
        id = "n-01",
        title = "Tìm hiểu generic Kotlin",
        updatedAtEpochMs = 1_700_000_000_000L
    )
)

val saved = source.getById("n-01")
println(saved?.title) // Tìm hiểu generic Kotlin
```

Đoạn thao tác trên cần nằm trong hàm `suspend` hoặc coroutine vì `upsert` và `getById` là hàm suspend.

Đặc điểm của nguồn trong bộ nhớ:

- Dễ tạo, không yêu cầu Android Context hoặc Room.
- Không lưu dữ liệu qua lần khởi động lại tiến trình.
- Phù hợp cho unit test, demo hoặc dữ liệu mẫu.
- Giả định `idOf(item)` luôn tạo cùng ID cho một thực thể; không tự kiểm tra hợp lệ của ID hoặc quyền truy cập.
- Không tự mô phỏng lỗi đĩa, lỗi mã hóa hay transaction. Khi cần kiểm thử tình huống đó, nên tạo fake có thể chủ động báo lỗi.

## 5. Triển khai thứ hai: dùng Room nhưng vẫn giữ cùng interface

Room lưu dữ liệu bằng entity và DAO. Ta viết **adapter** để chuyển đổi giữa `Note` của nghiệp vụ và `NoteEntity` do Room quản lý.

### 5.1. Entity và DAO

```kotlin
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
    val updatedAtEpochMs: Long
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes")
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun getById(id: String): NoteEntity?

    @Upsert
    suspend fun upsert(entity: NoteEntity)

    @Query("DELETE FROM notes WHERE id = :id")
    suspend fun delete(id: String)
}
```

`@Entity` xác định bảng, `@PrimaryKey` định nghĩa khóa và `@Dao` tập hợp thao tác truy vấn. Với cách dùng Room hiện đại, `Flow` cho phép theo dõi kết quả truy vấn khi bảng bị thay đổi; `@Upsert` được Room xử lý thành thao tác chèn hoặc cập nhật thích hợp.

DAO và entity còn cần được đăng ký trong lớp cơ sở dữ liệu:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1
)
abstract class NoteDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Các ví dụ trong bài tập trung vào thiết kế mã. Để biên dịch trong dự án thật, bạn cần cấu hình dependency, trình sinh mã Room (KSP hoặc công cụ tương thích), plugin và import theo phiên bản đang sử dụng.

### 5.2. Adapter biến Room thành nguồn dữ liệu có thể thay thế

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private fun NoteEntity.toDomain(): Note =
    Note(
        id = id,
        title = title,
        updatedAtEpochMs = updatedAtEpochMs
    )

private fun Note.toEntity(): NoteEntity =
    NoteEntity(
        id = id,
        title = title,
        updatedAtEpochMs = updatedAtEpochMs
    )

class RoomNoteDataSource(
    private val dao: NoteDao
) : DataSource<String, Note> {

    override fun observeAll(): Flow<List<Note>> =
        dao.observeAll().map { entities ->
            entities.map { it.toDomain() }
        }

    override suspend fun getById(id: String): Note? =
        dao.getById(id)?.toDomain()

    override suspend fun upsert(item: Note) {
        dao.upsert(item.toEntity())
    }

    override suspend fun delete(id: String) {
        dao.delete(id)
    }
}
```

Điểm then chốt: `RoomNoteDataSource` nhận biết `NoteDao`, còn ViewModel chỉ nhận biết `DataSource<String, Note>`. Nếu thay database hoặc cách tổ chức bảng, phần adapter là nơi gánh thay đổi; giao diện và hợp đồng nghiệp vụ vẫn có thể giữ nguyên.

Trong triển khai này, `upsert` thay thế nội dung bản ghi theo khóa chính. Những yêu cầu như cập nhật một số cột, migration schema, transaction nhiều bảng hay xử lý xung đột đồng bộ cần thiết kế riêng; interface đơn giản ở trên chưa thể biểu diễn tất cả.

## 6. Truyền nguồn dữ liệu vào ViewModel

Trong kiến trúc Android dùng Jetpack Compose, ViewModel quản lý trạng thái màn hình. ViewModel không cần quan tâm Room hay bộ nhớ tạm đang được dùng.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NotesViewModel(
    private val source: DataSource<String, Note>
) : ViewModel() {

    val notes: StateFlow<List<Note>> =
        source.observeAll()
            .map { items ->
                items.sortedByDescending { it.updatedAtEpochMs }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )

    fun save(note: Note) {
        viewModelScope.launch {
            source.upsert(note)
        }
    }

    fun remove(id: String) {
        viewModelScope.launch {
            source.delete(id)
        }
    }
}
```

`stateIn` chuyển Flow thành `StateFlow` để UI có trạng thái hiện tại; `WhileSubscribed(5_000)` cho phép duy trì việc thu thập một thời gian ngắn khi không còn subscriber. Việc sắp xếp được thực hiện ở ViewModel vì contract không bảo đảm thứ tự. Ví dụ rút gọn chỉ minh họa đường đi dữ liệu; ứng dụng thật nên bổ sung trạng thái đang tải, thông báo lỗi và xử lý ngoại lệ khi lưu/xóa.

Ở màn hình Compose:

```kotlin
@Composable
fun NotesScreen(viewModel: NotesViewModel) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()

    LazyColumn {
        items(notes, key = { it.id }) { note ->
            Text(text = note.title)
        }
    }
}
```

Ví dụ giả định đã import các API Compose và `collectAsStateWithLifecycle`, đồng thời có dependency lifecycle Compose tương ứng. Màn hình nhận ViewModel đã được khởi tạo từ bên ngoài; trong ứng dụng thật, hãy sử dụng `ViewModelProvider.Factory`, Hilt hoặc cơ chế dependency injection tương đương để tạo và quản lý vòng đời ViewModel. Không khởi tạo một ViewModel mới tùy tiện mỗi lần Compose recomposition.

Bất kể nguồn nào được truyền vào, hợp đồng của ViewModel không thay đổi:

```kotlin
// Khi chạy thật, giả sử "database" đã được khởi tạo đúng cách:
val productionSource: DataSource<String, Note> =
    RoomNoteDataSource(database.noteDao())

// Trong unit test hoặc preview:
val previewSource: DataSource<String, Note> =
    InMemoryDataSource(Note::id)
```

Hai biến có **cùng kiểu tĩnh**. Việc chọn biến nào để truyền vào ViewModel thuộc về composition root hoặc cấu hình DI của ứng dụng, thay vì viết `if (isTesting)` nằm rải rác trong mã giao diện.

## 7. Generic giúp tái sử dụng đến đâu?

### 7.1. An toàn kiểu ở thời điểm biên dịch

`DataSource<String, Note>` nói rõ ID phải là `String` và bản ghi phải là `Note`. Nhờ vậy, compiler phát hiện lỗi đưa `Task` vào nguồn ghi chú, thay vì đợi tới lúc đọc database mới thấy lỗi ép kiểu.

Kotlin dùng **type erasure** cho phần lớn generic trên JVM: tại runtime, đối tượng thường không còn lưu đầy đủ tham số kiểu `T`. Vì vậy, bên trong một lớp generic thông thường bạn không thể tự kiểm tra `item is T` hoặc tự tạo bản ghi `T()` chỉ dựa trên tham số kiểu. Hãy cung cấp những phụ thuộc cần thiết một cách tường minh, như `idOf`, mapper hoặc serializer.

### 7.2. Vì sao không viết `out T` ngay trong interface?

Kotlin cho phép khai báo quan hệ biến thiên:

```kotlin
interface Reader<out T> {
    suspend fun read(): T
}

interface Writer<in T> {
    suspend fun write(item: T)
}
```

- `out T` phù hợp với đối tượng **chỉ sản sinh** giá trị `T`.
- `in T` phù hợp với đối tượng **chỉ tiêu thụ** giá trị `T`.
- `DataSource<ID, T>` của bài vừa trả `T` qua `getById`/`observeAll`, vừa nhận `T` qua `upsert` nên để **bất biến (invariant)** là phù hợp.

Tránh thêm variance chỉ để cú pháp trông tổng quát hơn. Thiết kế sai variance có thể làm API không biên dịch được hoặc che đi các yêu cầu kiểu thực sự của nghiệp vụ.

### 7.3. Khi nào nên dùng interface chuyên biệt?

Không phải mọi lớp lưu trữ đều cần generic. Nếu chỉ có ghi chú, tên rõ ràng như sau có thể dễ hiểu hơn:

```kotlin
interface NoteRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun saveNote(note: Note)
    suspend fun deleteNote(id: String)
}
```

Chọn generic khi **nhiều thực thể thực sự dùng chung ngữ nghĩa**. Chọn interface nghiệp vụ khi quy tắc khác nhau, ví dụ `publishDraft()`, `archiveCompletedTask()` hoặc `markAsRead()`. Bạn cũng có thể dùng typealias để rút gọn cách gọi:

```kotlin
typealias NoteDataSource = DataSource<String, Note>
```

`typealias` chỉ tạo tên thay thế cho kiểu hiện có; nó không tạo một kiểu dữ liệu độc lập mới.

## 8. Nguồn dữ liệu có thể thay thế và offline-first là hai lớp trách nhiệm

Trong ứng dụng ngoại tuyến, người dùng phải đọc được ghi chú đã lưu kể cả khi không có mạng. Vì vậy, màn hình thường quan sát **Room như nguồn dữ liệu cục bộ đáng tin cậy**, còn một repository điều phối việc gửi và nhận thay đổi với API.

```mermaid
flowchart TD
    A[Compose UI] --> B[NotesViewModel]
    B --> C[NotesRepository]
    C --> L["DataSource<String, Note>"]
    L --> D[RoomNoteDataSource]
    D --> DB[(SQLite)]
    W[SyncWorker / WorkManager] --> C
    C <--> R[API từ xa]
```

Sơ đồ này mở rộng cách tổ chức của ví dụ trước: khi có đồng bộ, ViewModel có thể phụ thuộc vào `NotesRepository` thay vì gọi trực tiếp `DataSource`. Repository dùng interface cục bộ và gateway mạng để phối hợp quy trình dữ liệu.

Cần phân biệt:

| Vấn đề | Trách nhiệm thường nằm ở đâu |
| --- | --- |
| Đọc/ghi bản ghi cục bộ, quan sát thay đổi | `DataSource<ID, T>` và adapter Room. |
| Chuyển entity/DTO thành mô hình nghiệp vụ | Mapper/adapter tương ứng. |
| Phối hợp local và remote, quyết định ưu tiên dữ liệu | Repository nghiệp vụ. |
| Hàng đợi thay đổi chưa gửi, giải quyết xung đột, retry | Repository và logic đồng bộ. |
| Chạy đồng bộ khi có điều kiện mạng, sau khi app rời foreground | Worker do WorkManager lên lịch. |
| Hiển thị danh sách, sự kiện người dùng, trạng thái màn hình | ViewModel và Compose UI. |

**Đừng mặc định API mạng và Room có thể hoán đổi hoàn toàn.** Một API thường trả về bản chụp ở thời điểm gọi và có thể mất kết nối; Room có thể cung cấp Flow phản ánh dữ liệu cục bộ. Chúng chỉ là những triển khai thay thế nhau nếu **thật sự đáp ứng cùng hợp đồng và cùng ngữ nghĩa**. Nếu khác, hãy tách `LocalNoteDataSource` và `RemoteNoteGateway`, rồi phối hợp qua repository.

WorkManager không tự giải quyết trùng bản ghi hoặc xung đột. Một quy trình đồng bộ thực tế cần chiến lược ID ổn định, các thay đổi chưa gửi, idempotency, điều kiện kết nối, phân biệt lỗi tạm thời với lỗi vĩnh viễn và quy tắc giải quyết xung đột. Bài này chưa triển khai các cơ chế đó; mục đích là xác định đúng ranh giới để sau này thêm chúng mà không buộc Compose UI biết chi tiết mạng.

## 9. Kiểm thử hợp đồng thay vì kiểm thử tên lớp

Một nguồn có thể thay thế khi mọi triển khai giữ đúng hành vi đã cam kết. Unit test với nguồn trong bộ nhớ là điểm bắt đầu nhanh:

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class InMemoryDataSourceTest {

    @Test
    fun upsertAndDeleteFollowTheContract() = runTest {
        val store: DataSource<String, Note> =
            InMemoryDataSource(Note::id)
        val note = Note(
            id = "n-01",
            title = "Học interface",
            updatedAtEpochMs = 1_700_000_000_000L
        )

        store.upsert(note)
        assertEquals(note, store.getById("n-01"))
        assertEquals(listOf(note), store.observeAll().first())

        val edited = note.copy(title = "Học interface và generic")
        store.upsert(edited)
        assertEquals(edited, store.getById("n-01"))

        store.delete("n-01")
        assertNull(store.getById("n-01"))
        assertTrue(store.observeAll().first().isEmpty())

        // Xóa ID không tồn tại không gây lỗi theo hợp đồng.
        store.delete("khong-ton-tai")
    }
}
```

Ví dụ cần dependency kiểm thử coroutine và JUnit phù hợp. Với Room, nên chạy các trường hợp tương tự bằng cơ sở dữ liệu thử nghiệm, có thể sử dụng Room in-memory database trong instrumented test. Việc kiểm thử cả adapter Room giúp phát hiện lỗi mapper, câu truy vấn, khóa chính hoặc quan sát Flow mà fake thuần Kotlin không thể phát hiện.

Các trường hợp nên kiểm tra thêm:

1. `getById` với ID chưa tồn tại trả `null`.
2. Ghi hai lần cùng ID chỉ giữ bản ghi mới nhất.
3. Ghi hai ID khác nhau không ghi đè lẫn nhau.
4. Xóa một ID không làm mất các ID còn lại.
5. Collector đang quan sát nhận trạng thái mới sau các thay đổi thực sự.
6. Tầng xử lý phía trên nhận lỗi ghi/đọc đúng cách khi triển khai báo lỗi.
7. Kết quả hiển thị được sắp xếp như yêu cầu, kể cả khi dữ liệu nguồn trả về thứ tự khác nhau.

Không nên viết test chỉ để xác nhận hai lớp đều có phương thức `upsert`: compiler đã kiểm tra điều đó qua `implements interface`. Test có giá trị khi xác nhận **hành vi và dữ liệu**.

## 10. Bài thực hành: tự mở rộng hợp đồng

Hãy xây dựng một nguồn dữ liệu trong bộ nhớ cho danh sách công việc. Dùng mô hình:

```kotlin
data class Task(
    val id: Long,
    val description: String,
    val completed: Boolean
)
```

**Yêu cầu:**

1. Khai báo `DataSource<Long, Task>` bằng `InMemoryDataSource(Task::id)`.
2. Ghi hai công việc có ID `101L` và `102L`.
3. Đọc lại `101L`, kiểm tra đúng mô tả.
4. Cập nhật `101L` từ `completed = false` sang `true` bằng `copy` và `upsert`.
5. Thu thập `observeAll().first()`, kiểm tra vẫn chỉ có hai ID riêng biệt.
6. Xóa `102L` và kiểm tra `getById(102L) == null`.
7. Giải thích vì sao mã bên trên không cần biết dữ liệu được giữ trong `Map` hay SQLite.

<details>
<summary>Gợi ý tự đối chiếu</summary>

```kotlin
val tasks: DataSource<Long, Task> =
    InMemoryDataSource(Task::id)

val first = Task(101L, "Viết màn hình Compose", false)
val second = Task(102L, "Kiểm tra ViewModel", false)

tasks.upsert(first)
tasks.upsert(second)

check(tasks.getById(101L)?.description == "Viết màn hình Compose")

tasks.upsert(first.copy(completed = true))

val all = tasks.observeAll().first()
check(all.size == 2)
check(all.map { it.id }.toSet() == setOf(101L, 102L))
check(tasks.getById(101L)?.completed == true)

tasks.delete(102L)
check(tasks.getById(102L) == null)
```

Đoạn mã chạy trong coroutine/hàm suspend và cần import `kotlinx.coroutines.flow.first`. Các thao tác chỉ dùng `DataSource<Long, Task>`, vì thế có thể thay nguồn trong bộ nhớ bằng adapter Room cùng hợp đồng mà không đổi các lệnh gọi này.

</details>

## 11. Những lỗi thiết kế cần tránh

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho ViewModel gọi DAO trực tiếp ở khắp nơi | Khó thay nguồn dữ liệu và cô lập kiểm thử. | Inject repository hoặc interface nguồn dữ liệu. |
| Dùng `Any` và ép kiểu trong lớp lưu trữ | Lỗi kiểu chỉ phát hiện lúc chạy. | Dùng `DataSource<ID, T>` rõ kiểu. |
| Tự giả định mọi nguồn phát Flow giống Room | Thay nguồn làm thay đổi hành vi UI. | Đặc tả và kiểm thử ngữ nghĩa trước khi áp dụng. |
| Trả Entity hoặc DTO của tầng lưu trữ xuyên suốt UI | Giao diện phụ thuộc schema/cấu trúc API. | Chuyển sang mô hình nghiệp vụ tại adapter. |
| Đưa đồng bộ mạng vào mọi thao tác `upsert` | Không thể ghi khi offline, khó retry. | Ghi local và tách chính sách đồng bộ vào repository/worker. |
| Để hai triển khai sắp xếp khác nhau nhưng UI dựa vào thứ tự | Cùng màn hình hiển thị khác ở test và production. | Quy định thứ tự trong hợp đồng hoặc sắp xếp ở tầng sử dụng. |
| Tổng quát hóa mọi repository thành CRUD | Không diễn đạt được quy tắc nghiệp vụ riêng. | Chỉ dùng generic cho thao tác có cùng ý nghĩa. |
| Bỏ qua coroutine cancellation hoặc nuốt mọi lỗi | Tác vụ không hủy được, lỗi bị che giấu. | Để cancellation lan truyền; xử lý lỗi có chủ đích ở tầng phù hợp. |

**Ghi nhớ:** Interface giúp bạn thay **cách thực hiện**, generic giúp tái sử dụng **hợp đồng an toàn kiểu**. Trong Android với Kotlin và Jetpack Compose, kết hợp hai công cụ này cùng dependency injection giúp ViewModel kiểm thử được, Room có thể được thay bằng fake, còn thiết kế offline-first vẫn có chỗ riêng để phát triển logic đồng bộ và tác vụ nền.
