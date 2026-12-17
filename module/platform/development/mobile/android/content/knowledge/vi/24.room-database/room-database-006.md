# Tránh chặn luồng giao diện khi đọc ghi dữ liệu với Room

## Mục tiêu học tập

Trong một ứng dụng **Android viết bằng Kotlin và Jetpack Compose**, người dùng chạm **Lưu ghi chú**, chuyển tab, cuộn danh sách và mong đợi giao diện luôn phản hồi. Ứng dụng có thể lưu thông tin bằng **Room**, dùng **ViewModel/StateFlow** để hiển thị dữ liệu, và **WorkManager** để đồng bộ sau khi có mạng. Nếu truy vấn SQLite, chuyển đổi hàng nghìn bản ghi hoặc chờ một tác vụ dài ngay trên **main thread**, ứng dụng có thể khựng hình, không phản hồi thao tác, thậm chí xuất hiện lỗi **ANR (Application Not Responding)**.

Bài học thuộc chương **Room** hướng dẫn **tránh chặn luồng giao diện khi đọc ghi dữ liệu**. Trọng tâm không phải là chuyển mọi dòng Kotlin sang Dispatchers.IO một cách máy móc, mà là **thiết kế API main-safe** và đặt mỗi loại công việc đúng nơi:

- DAO **suspend** cho thao tác truy vấn một lần hoặc ghi dữ liệu.
- DAO trả về **Flow** để theo dõi dữ liệu thay đổi mà không phải tự polling trên main thread.
- **ViewModel + viewModelScope** điều phối sự kiện; **Compose** chỉ render state và gửi callback.
- **Room transaction** giữ những thao tác liên quan atomic; không thực hiện network hoặc CPU nặng trong transaction.
- **Dispatchers.IO** cho API blocking ngoài Room khi thực sự cần; **Dispatchers.Default** cho xử lý CPU nặng nếu phù hợp.
- **WorkManager** cho công việc nền cần tiếp tục vượt vòng đời màn hình; không xem WorkManager là cách thay thế mọi thao tác Room ngắn.
- **StrictMode, Android Studio Profiler, System Trace và kiểm thử** để nhận diện vấn đề thay vì chỉ suy đoán.

Sau bài, bạn có thể xây một màn hình ghi chú đọc/ghi bằng Room mà không khóa main thread, giải thích các lỗi thường gặp và kiểm tra kết quả trên Emulator/thiết bị.

> **Phạm vi ví dụ:** Sử dụng một ứng dụng ghi chú offline-first với Room, ViewModel, StateFlow và Compose. Các mẩu mã Kotlin/XML/Gradle minh họa kỹ thuật từng lớp; cần ghép package, import, plugin, dependency injection, resources và cấu hình phiên bản thư viện phù hợp để tạo ứng dụng chạy hoàn chỉnh. Không thực hiện build, benchmark hay vòng Content QA ở bước soạn bài.

## 1. Main thread là gì và vì sao không được chặn?

**Main thread** (thường gọi là **UI thread**) xử lý nhiều công việc của giao diện Android:

- Phân phối input như chạm và phím.
- Chạy nhiều callback của Activity, Fragment, View và một số callback vòng đời.
- Phối hợp những công việc vẽ, đo, bố trí và cập nhật state của UI.
- Thực thi composable/callback điều khiển giao diện khi khung hình cần được xử lý.

Khi một callback main thread phải chờ đọc SQLite, mở file lớn, giải mã dữ liệu hoặc xử lý hàng trăm nghìn phần tử, **vòng xử lý sự kiện UI không thể tiếp tục đúng nhịp**.

Ở màn hình 60 Hz, khoảng cách giữa hai khung hình là xấp xỉ **16,7 ms**. Đây không phải ngân sách được cấp riêng cho một câu SQL; cả hệ thống render cùng chia sẻ thời gian này. Thiết bị 90/120 Hz có khoảng thời gian ngắn hơn. Một lần khóa main thread kéo dài có thể tạo nhiều frame bị bỏ, cho dù tổng thời gian vẫn chưa đến ngưỡng ANR.

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant Main as Main thread
    participant DB as SQLite blocking call
    User->>Main: Chạm Lưu
    Main->>DB: Chờ query/transaction đồng bộ
    Note over Main: Không xử lý được input/frame mới
    DB-->>Main: Hoàn tất
    Main-->>User: UI mới phản hồi
~~~

### Jank khác ANR

| Hiện tượng | Biểu hiện | Ví dụ nguyên nhân |
|---|---|---|
| **Jank** | Cuộn không mượt, khựng vài frame | Sắp xếp rất nhiều dữ liệu trực tiếp trong Composable |
| **UI freeze** | Chạm không phản hồi trong một khoảng | Hàm chặn lâu trong click listener |
| **ANR** | Hệ thống xác định app không phản hồi đủ lâu | Main thread bị kẹt khi xử lý input hoặc các thành phần khác vượt timeout tương ứng |

Đừng khẳng định mọi truy vấn trên main thread chắc chắn gây ANR; truy vấn rất ngắn có thể chỉ khiến chậm nhẹ. Tuy nhiên, **độ dài truy vấn biến động** theo dung lượng bảng, I/O, thiết bị và việc tranh chấp lock, nên vẫn phải thiết kế đường đọc/ghi an toàn cho main thread.

### Một callback không nên làm gì?

~~~kotlin
// Sai về kiến trúc: thao tác blocking trong callback UI.
button.setOnClickListener {
    Thread.sleep(2_000)  // Chặn main thread.
    renderResult()
}
~~~

Tương tự, mở một kết nối SQLite đồng bộ rồi quét cả bảng trong click handler cũng có thể chặn main thread. Android mặc định không cho Room chạy các truy vấn đồng bộ trên main thread bằng cách kiểm tra và ném exception trong nhiều tình huống; đó là một **hàng rào an toàn**, không phải lý do để tìm cách tắt cảnh báo.

## 2. Công việc nào cần rời main thread?

Để thiết kế đúng, phân loại công việc theo **đặc tính thực thi** thay vì chỉ theo tên hàm:

| Công việc | Nhóm | Cách tổ chức gợi ý |
|---|---|---|
| Compose đọc UiState và vẽ Text | UI | Chạy trong luồng UI bình thường; tối ưu khi lượng dữ liệu lớn |
| Gọi **suspend DAO** của Room | Database asynchronous API | Gọi từ coroutine trong viewModelScope/repository; Room điều phối truy vấn |
| Thu thập **Flow** từ Room | Reactive database | Collect theo lifecycle; query nền do Room thực hiện |
| Gọi SQLiteDatabase API đồng bộ bên ngoài Room | Blocking I/O | Chuyển khỏi main thread bằng API nền phù hợp |
| Đọc file/stream bằng thư viện blocking | Blocking I/O | Thường **withContext(Dispatchers.IO)** hoặc async API |
| Nén/giải nén, parse dữ liệu rất lớn, xử lý ảnh, sort nặng | CPU | Cân nhắc **withContext(Dispatchers.Default)** |
| Điều phối hiển thị lỗi/loading | UI state | ViewModel phát StateFlow, Compose render |
| Đồng bộ dữ liệu sau khi màn hình đóng hoặc khi mạng xuất hiện | Công việc bền vững | **WorkManager** + repository |
| Ghi nhiều bảng phải cùng thành công/thất bại | Transaction | **Room @Transaction/withTransaction**, tránh giữ quá lâu |

**Phân biệt quan trọng:** **suspend không đồng nghĩa tự động chạy trên background thread**. Một suspend function có thể vẫn chạy code nặng trên Main trước khi suspension đầu tiên. **Room suspend DAO là ngoại lệ có hành vi thread handling riêng**: Room tạo implementation để điều phối query/transaction bằng cơ chế thực thi phù hợp. Với những hàm tự viết, bạn vẫn chịu trách nhiệm về main-safety.

### Cách nghĩ theo ranh giới

Một use case **saveNote** nên cho caller gọi an toàn từ Main mà không block Main:

~~~text
UI click (Main)
    ↓
ViewModel gọi suspend use case
    ↓
Repository gọi Room suspend DAO
    ↓
Room làm việc với SQLite qua executor/coroutine handling
    ↓
Coroutine resume khi ghi xong
    ↓
StateFlow/Room Flow cập nhật UI
~~~

**Không có lý do để tự tạo Thread mới sau mỗi cú click.** Tạo quá nhiều thread, tự quản lý callback và bỏ qua lifecycle thường khiến hệ thống khó kiểm soát hơn coroutines/Room.

## 3. DAO Room: đồng bộ một lần và quan sát liên tục

Room dùng annotation để ánh xạ Entity và DAO thành truy vấn SQLite. Hãy phân biệt **API thực hiện một lần** và **API quan sát nhiều lần**.

Ví dụ Entity:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [Index(value = ["updatedAt"])]
)
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAt: Long,
    val pendingSync: Boolean = false
)
~~~

DAO:

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query(
        "SELECT * FROM notes " +
            "ORDER BY updatedAt DESC LIMIT :limit"
    )
    fun observeLatest(limit: Int): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes WHERE id = :id LIMIT 1"
    )
    suspend fun findById(id: Long): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query("DELETE FROM notes WHERE id = :id")
    suspend fun deleteById(id: Long): Int

    @Query("SELECT COUNT(*) FROM notes")
    suspend fun countNotes(): Long
}
~~~

### Vì sao mỗi signature như vậy?

- **observeLatest(): Flow<List<NoteEntity>>**: Room tạo Flow theo dõi query. Khi bảng liên quan bị invalidated, query có thể được chạy lại và Flow phát giá trị mới.
- **findById(): suspend NoteEntity?**: đọc một bản ghi tại thời điểm gọi; không phải một subscription.
- **upsert(): suspend Unit**: ghi bản ghi; **@Upsert** cho phép thêm hoặc cập nhật tùy trạng thái khóa và database theo contract Room.
- **deleteById(): suspend Int**: giá trị trả về là số hàng bị ảnh hưởng (đối với **@Query DELETE** có trả về Int).
- **countNotes(): suspend Long**: chỉ cần đếm, không tải toàn bộ entity rồi dùng **list.size**.

Room không buộc mọi query phải có cả **suspend** và **Flow**. Trong ví dụ, **Flow** là loại return trực tiếp cho truy vấn có thể quan sát. Tùy kiểu query và phiên bản Room, có những hình thức bất đồng bộ khác; với ứng dụng Kotlin hiện đại, suspend/Flow là lựa chọn dễ kết hợp cùng ViewModel và coroutines.

### Đừng viết DAO đọc đồng bộ rồi gọi từ Composable

~~~kotlin
// Không nên nếu được gọi từ UI:
@Dao
interface BadNoteDao {
    @Query("SELECT * FROM notes")
    fun getAllBlocking(): List<NoteEntity>
}
~~~

Nếu gọi **getAllBlocking()** ở Main, Room thông thường từ chối truy cập database trên main thread. Nếu tắt cơ chế bảo vệ đó bằng **allowMainThreadQueries()**, app có thể bị jank/ANR tùy dữ liệu và tình trạng I/O. **Không dùng allowMainThreadQueries để “sửa” lỗi**; hãy chuyển sang suspend/Flow hoặc thiết kế dispatcher phù hợp.

### Flow của Room không phải dữ liệu bất biến trong RAM

Flow trả từ DAO thường là **cold flow**: khi được thu thập, Room thực thi query và theo dõi invalidation. Nếu có nhiều collector độc lập, số lần query/khả năng sử dụng tài nguyên sẽ phụ thuộc cơ chế chia sẻ và phiên bản thư viện. Không nên tự collect một Flow mới ở mỗi lần recomposition.

**Room phát khi bảng bị invalidated, không phải chỉ khi kết quả hiển thị thực sự thay đổi.** Một transaction sửa row khác trong cùng bảng cũng có thể khiến query được chạy lại. Nếu UI cần tránh xử lý lặp dữ liệu tương đương, dùng **distinctUntilChanged()** tại ranh giới phù hợp, với ý thức về chi phí so sánh danh sách lớn.

## 4. Cấu hình RoomDatabase một lần, không tạo trong Composable

Ví dụ database:

~~~kotlin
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
~~~

Tạo instance với application context:

~~~kotlin
val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).build()

val dao = database.noteDao()
~~~

Đây là **mẫu cấu hình khởi tạo** trong composition root hoặc DI provider; không phải code nên chạy mỗi lần composable render.

**Một instance RoomDatabase dùng chung phù hợp với vòng đời ứng dụng** thường là đủ cho một database. Tạo lại liên tục có thể làm tăng chi phí kết nối, tài nguyên và nguy cơ quản lý sai lifecycle.

### Nên đặt initialization ở đâu?

- **Hilt/Dagger/DI** có thể cung cấp RoomDatabase ở scope ứng dụng.
- Nếu manual DI, dùng một application-level container.
- Tránh dùng **Activity Context** cho singleton database; ưu tiên **applicationContext** để không giữ Activity cũ.
- Không tự dùng **Dispatchers.Main.immediate** để chạy một thao tác mở DB blocking; init và migration thực tế cần được cân nhắc ngoài đường render UI.

### Đừng dùng allowMainThreadQueries()

~~~kotlin
// Chỉ minh họa anti-pattern, KHÔNG dùng trong production.
val unsafeDb = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).allowMainThreadQueries()
    .build()
~~~

Hàm này bỏ rào kiểm tra main-thread access của Room; nó không làm query nhanh hơn. Mục tiêu là **thiết kế API bất đồng bộ**, không hợp pháp hóa truy vấn blocking trong callback UI.

### Version, schema, migration

Khi sửa Entity/DAO có thay đổi schema, cần migration phù hợp và test migration. Không dùng **fallbackToDestructiveMigration** như cách mặc định để khỏi viết migration trên dữ liệu ghi chú người dùng: nó có thể làm mất dữ liệu local và **pendingSync** chưa tải lên server.

**Chú ý:** phần này bàn về main-safety. Thiết kế migration chuyên sâu là chủ đề riêng, nhưng việc migration tốn thời gian trên đường mở database vẫn ảnh hưởng trải nghiệm lần khởi động và phải được đo/kiểm tra.

## 5. Repository là nơi tạo API main-safe cho ViewModel

UI không nên biết Entity, SQL, cách lưu Room hoặc WorkManager. Repository cung cấp API theo ngôn ngữ nghiệp vụ.

Domain model:

~~~kotlin
data class Note(
    val id: Long,
    val title: String,
    val body: String,
    val updatedAt: Long
)
~~~

Mapper:

~~~kotlin
fun NoteEntity.toDomain(): Note =
    Note(
        id = id,
        title = title,
        body = body,
        updatedAt = updatedAt
    )

fun Note.toEntity(): NoteEntity =
    NoteEntity(
        id = id,
        title = title,
        body = body,
        updatedAt = updatedAt,
        pendingSync = true
    )
~~~

Repository contract:

~~~kotlin
interface NotesRepository {
    fun observeLatestNotes(): Flow<List<Note>>
    suspend fun saveNote(note: Note)
    suspend fun loadNote(noteId: Long): Note?
}
~~~

Room implementation:

~~~kotlin
class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeLatestNotes(): Flow<List<Note>> =
        dao.observeLatest(limit = 100)
            .map { entities ->
                entities.map(NoteEntity::toDomain)
            }
            .distinctUntilChanged()

    override suspend fun saveNote(note: Note) {
        dao.upsert(note.toEntity())
    }

    override suspend fun loadNote(noteId: Long): Note? =
        dao.findById(noteId)?.toDomain()
}
~~~

**Điều cần hiểu về Thread:**

- Một caller có thể gọi **saveNote()** từ **viewModelScope** trên Main. Hàm của repository chỉ gọi DAO suspend; Room điều phối thao tác SQLite mà không chặn Main.
- **observeLatestNotes()** trả Flow, không làm toàn bộ truy vấn ngay khi được gọi; query diễn ra khi có collector.
- **map** trên Flow chuyển Entity sang model. Với danh sách tối đa 100 phần tử và mapper đơn giản, chi phí nhỏ; nếu biến đổi thành hàng trăm nghìn object, parse/nén dữ liệu nặng, cần chủ động thiết kế dispatcher phù hợp.
- **distinctUntilChanged()** tránh phát lại danh sách bằng nhau theo phép so sánh Equality. Với danh sách rất lớn, chính phép so sánh cũng có chi phí, nên không tự động áp dụng khắp nơi.

### Chữ ký suspend không tự làm mọi việc non-blocking

Ví dụ sau vẫn chặn Main dù khai báo **suspend**:

~~~kotlin
suspend fun unsafeSave(note: Note) {
    Thread.sleep(2_000) // Blocking; suspend không cứu được.
    // Sau đó mới gọi DAO.
}
~~~

Cần dùng **delay** cho chờ phi chặn trong coroutines, hoặc chuyển một **blocking API thực sự** sang dispatcher I/O. **delay** không phải công cụ để làm SQL nhanh hơn; nó chỉ giải thích khác biệt giữa suspension và chặn thread.

## 6. ViewModel: thực thi sự kiện ghi và phát UI state

**ViewModel** giữ state màn hình, kích hoạt công việc trong **viewModelScope** và chuyển lỗi thành tín hiệu cho UI. ViewModel không giữ Context của Activity và không tạo database mỗi lần người dùng bấm nút.

Model trạng thái:

~~~kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Ready(
        val notes: List<Note>
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}

data class SaveUiState(
    val saving: Boolean = false,
    val errorMessage: String? = null
)
~~~

Một ViewModel:

~~~kotlin
class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    val notesUiState: StateFlow<NotesUiState> =
        repository.observeLatestNotes()
            .map<List<Note>, NotesUiState> { notes ->
                NotesUiState.Ready(notes)
            }
            .catch { error ->
                if (error is CancellationException) {
                    throw error
                }
                emit(
                    NotesUiState.Error(
                        message = "Không tải được ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000L),
                initialValue = NotesUiState.Loading
            )

    private val _saveUiState = MutableStateFlow(
        SaveUiState()
    )
    val saveUiState = _saveUiState.asStateFlow()

    fun save(note: Note) {
        if (_saveUiState.value.saving) return

        viewModelScope.launch {
            if (_saveUiState.value.saving) return@launch
            _saveUiState.value =
                SaveUiState(saving = true)

            try {
                repository.saveNote(note)
                _saveUiState.value = SaveUiState()
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _saveUiState.value = SaveUiState(
                    saving = false,
                    errorMessage = "Không lưu được ghi chú"
                )
            } finally {
                // Nếu coroutine bị cancel, không giữ loading vô hạn.
                _saveUiState.update {
                    it.copy(saving = false)
                }
            }
        }
    }
}
~~~

Các API cần import: **androidx.lifecycle.ViewModel**, **viewModelScope**, **kotlinx.coroutines.launch/CancellationException**, **kotlinx.coroutines.flow.StateFlow/MutableStateFlow/SharingStarted/stateIn/map/catch/asStateFlow/update**.

### Vì sao ViewModel gọi suspend DAO từ Main vẫn an toàn?

**viewModelScope.launch** thường chạy Main dispatcher. Đó là điều thuận lợi khi cập nhật UI state. Trong lúc chờ DAO suspend hoàn thành, coroutine có thể **suspend** và nhường Main; Room thực hiện truy vấn với cơ chế executor tương ứng, sau đó coroutine resume.

Tuy vậy, **chỉ hàm Room suspend mới được tin là đã có cơ chế xử lý database**. Nếu repository chèn một vòng lặp CPU nặng trước khi gọi DAO, đoạn đó vẫn có thể chạy ở Main và gây jank.

### Tránh click lặp không chỉ bằng Boolean

Ví dụ dùng **saving** để giảm số yêu cầu trùng, nhưng kiểm tra Boolean trước khi coroutine chạy không đảm bảo atomic cho mọi nguồn sự kiện/dispatcher. Trong ứng dụng có thể nhận nhiều lệnh đồng thời, cần thêm chính sách như:

- Serialize các lần ghi theo một note ID cụ thể.
- Dùng Mutex hoặc actor theo nghiệp vụ khi phù hợp.
- Ghi với version/transaction để tránh lost update.
- Dùng ID ổn định/idempotency cho những thao tác có thể được retry.

**Main-safe** không tự động có nghĩa **race-free** hoặc **transaction-safe**. Đó là ba yêu cầu khác nhau.

## 7. Compose: render state, không tự gọi query khi recomposition

Một màn hình Compose cơ bản:

~~~kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val notesState by viewModel.notesUiState
        .collectAsStateWithLifecycle()
    val saveState by viewModel.saveUiState
        .collectAsStateWithLifecycle()

    NotesScreen(
        notesState = notesState,
        saveState = saveState,
        onSave = viewModel::save,
        onOpenNote = onOpenNote
    )
}
~~~

Composable nhận state:

~~~kotlin
@Composable
fun NotesScreen(
    notesState: NotesUiState,
    saveState: SaveUiState,
    onSave: (Note) -> Unit,
    onOpenNote: (Long) -> Unit
) {
    Column(modifier = Modifier.fillMaxSize()) {
        when (notesState) {
            NotesUiState.Loading -> {
                CircularProgressIndicator()
            }

            is NotesUiState.Error -> {
                Text(notesState.message)
            }

            is NotesUiState.Ready -> {
                LazyColumn(
                    modifier = Modifier.weight(1f)
                ) {
                    items(
                        items = notesState.notes,
                        key = { it.id }
                    ) { note ->
                        TextButton(
                            onClick = { onOpenNote(note.id) }
                        ) {
                            Text(note.title)
                        }
                    }
                }
            }
        }

        if (saveState.saving) {
            LinearProgressIndicator()
        }
        saveState.errorMessage?.let { message ->
            Text(message)
        }

        // Form trong dự án thật sẽ tạo Note và gọi onSave(note).
    }
}
~~~

Đây là UI minh họa. Các chuỗi và hành vi form thật nên được định nghĩa trong **strings.xml** và state đúng. **LazyColumn** giúp chỉ compose những item cần hiển thị; tuy nhiên, giới hạn danh sách từ DAO vẫn quan trọng để tránh nạp toàn bộ cơ sở dữ liệu vào RAM.

### Không gọi database trong thân Composable

~~~kotlin
// Sai: side effect trong thân Composable có thể chạy lại.
@Composable
fun UnsafeScreen(dao: NoteDao) {
    val note = runBlocking { dao.findById(42L) }
    Text(note?.title.orEmpty())
}
~~~

**runBlocking** chặn thread gọi, nên khi nằm trong Composable hoặc click handler Main, nó biến đường Room suspend thành một thao tác blocking UI. Không làm vậy.

**Không tạo coroutine thủ công trong thân Composable để query mỗi lần recomposition**. Thay vào đó, thu thập **StateFlow** từ ViewModel bằng **collectAsStateWithLifecycle()**. Nếu chỉ là một hiệu ứng có vòng đời composition cụ thể, dùng **LaunchedEffect(key)** có chủ đích, nhưng không thay ViewModel/repository đối với dữ liệu nghiệp vụ cần chia sẻ.

### Đừng gọi save trong onDraw hoặc body Compose

~~~kotlin
// Không nên: có thể chạy lại khi state/layout đổi.
@Composable
fun DangerousUi(repository: NotesRepository, note: Note) {
    // repository.saveNote(note) là suspend nên không gọi
    // trực tiếp được ở đây; tạo runBlocking cũng sai.
    Text(note.title)
}
~~~

Side effect ghi dữ liệu phải xuất phát từ một **sự kiện có ý nghĩa**, ví dụ onClick, hoặc từ use case do ViewModel quản lý; không tự động ghi chỉ vì UI render một bản ghi.

## 8. Khi nào cần withContext(Dispatchers.IO) hoặc Default?

Đây là điểm thường gây hiểu nhầm.

### Room suspend DAO đã hỗ trợ background query

~~~kotlin
suspend fun saveSimpleNote(
    note: Note,
    dao: NoteDao
) {
    dao.upsert(note.toEntity())
}
~~~

**Không bắt buộc** bọc câu gọi này trong **withContext(Dispatchers.IO)** chỉ để tránh main thread: Room đã cung cấp API suspending với cơ chế điều phối database. Bọc thêm IO chỉ để gọi DAO có thể không tăng hiệu năng và tạo phức tạp không cần thiết.

### Một API blocking khác thì cần chuyển khỏi Main

~~~kotlin
class AttachmentRepository(
    private val files: LegacyAttachmentReader
) {
    suspend fun loadBytes(
        attachmentId: String
    ): ByteArray =
        withContext(Dispatchers.IO) {
            files.readAllBlocking(attachmentId)
        }
}
~~~

**LegacyAttachmentReader** là một API blocking giả định (đọc file đồng bộ). Trong trường hợp này, **withContext(IO)** là trách nhiệm của repository để caller có thể gọi main-safe.

**Lưu ý:** đọc toàn bộ file lớn vào **ByteArray** cũng có thể gây áp lực bộ nhớ; với file lớn cần stream/chunk/bộ đệm phù hợp. Chuyển sang IO **không tự giải quyết memory usage**.

### Xử lý CPU nặng nên đặt có chủ đích

~~~kotlin
class NoteImportRepository(
    private val dao: NoteDao
) {
    suspend fun importText(
        raw: String
    ) {
        val parsed: List<NoteEntity> =
            withContext(Dispatchers.Default) {
                parseLargeImport(raw)
            }

        for (batch in parsed.chunked(100)) {
            dao.upsertMany(batch)
        }
    }
}
~~~

**Đây là pseudocode Kotlin theo cấu trúc thực**, giả định có hàm **parseLargeImport(raw)** trả entity và DAO bổ sung **@Upsert suspend fun upsertMany(notes: List<NoteEntity>)**. **Dispatchers.Default** thích hợp với nhiều công việc CPU-bound; phân trang ghi giúp kiểm soát kích thước transaction và tiến độ, nhưng cần thiết kế atomicity tùy bài toán.

### Không nhầm IO dispatcher với WorkManager

**withContext(Dispatchers.IO)** chuyển một phần công việc hiện tại khỏi Main; nó **không làm tác vụ bền vững qua process death**. Nếu cần đồng bộ lúc ứng dụng đóng hoặc mạng khôi phục, dùng WorkManager với unique work, constraint và retry thích hợp.

**WorkManager** có thể dùng CoroutineWorker và gọi **DAO suspend**. Không có lý do đưa mọi thao tác save ngắn vào WorkManager: người dùng nhấn Lưu cần phản hồi kịp thời từ local Room, còn tải lên server có thể thực hiện sau.

## 9. Truy vấn Flow theo lifecycle để tránh cập nhật vô ích

Khi màn hình không hiển thị, không phải lúc nào cũng cần tiếp tục chạy các query phục vụ UI.

- **collectAsStateWithLifecycle()** thu thập Flow/StateFlow theo lifecycle của giao diện Compose.
- Trong Fragment dùng **repeatOnLifecycle(Lifecycle.State.STARTED)** khi thích hợp.
- Trong ViewModel, **stateIn(..., SharingStarted.WhileSubscribed(5_000), ...)** giúp nguồn Flow tiếp tục trong một khoảng ngắn khi subscriber biến mất, tránh việc hủy/tạo lại quá gấp khi chuyển màn hình.

~~~mermaid
flowchart TD
    DAO["Room DAO Flow"] --> REPO["Repository: map + distinct"]
    REPO --> VM["ViewModel: stateIn(viewModelScope)"]
    VM --> UI["Compose: collectAsStateWithLifecycle"]
    UI --> USER["Danh sách và trạng thái"]
~~~

**Flow không phải callback chạy mãi ở main thread**. Room điều phối query; collector xử lý emission trong coroutine phù hợp. Điều quan trọng là phần **map/sort/filter đắt tiền** do bạn viết cũng phải được đo, vì nó có thể chạy trên dispatcher của collector tùy vị trí operator và cấu hình.

### Khi query phát lại dù kết quả giống nhau

~~~kotlin
fun observeTitles(): Flow<List<String>> =
    dao.observeLatest(limit = 100)
        .map { items ->
            items.map { entity -> entity.title }
        }
        .distinctUntilChanged()
~~~

**distinctUntilChanged** giảm emission lặp khi danh sách title bằng nhau, nhưng không ngăn Room chạy query nền. Muốn giảm **thời gian SQL**, cần tối ưu chính query, index, số cột được select, limit, query plan và transaction; Flow operator chỉ điều chỉnh dữ liệu được phát sau query.

## 10. Ghi dữ liệu và transaction: atomic không đồng nghĩa nhanh

Một thao tác đơn như **dao.upsert(note)** thường đủ đơn giản. Khi lưu nhiều bảng cùng lúc, ví dụ note và audit entry, cần **transaction** để không tạo trạng thái nửa vời.

~~~kotlin
@Dao
interface NoteWriteDao {

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Insert
    suspend fun insertAudit(audit: NoteAuditEntity)

    @Transaction
    suspend fun saveWithAudit(
        note: NoteEntity,
        audit: NoteAuditEntity
    ) {
        upsert(note)
        insertAudit(audit)
    }
}
~~~

**NoteAuditEntity** là Entity minh họa cần được khai báo trong **@Database(entities=...)**, cùng các import Room tương ứng. Với DAO interface, Room hỗ trợ những phương thức **@Transaction** có thân mặc định/triển khai phù hợp; cần cấu hình theo phiên bản và mô hình code của dự án.

Hoặc dùng **RoomDatabase.withTransaction** ở repository:

~~~kotlin
suspend fun saveNoteAndAudit(
    db: NotesDatabase,
    noteDao: NoteDao,
    auditDao: NoteAuditDao,
    note: NoteEntity,
    audit: NoteAuditEntity
) {
    db.withTransaction {
        noteDao.upsert(note)
        auditDao.insert(audit)
    }
}
~~~

**Vì sao cần transaction?** Nếu ghi note thành công rồi audit lỗi, transaction rollback cả hai. Không nên báo thao tác đã hoàn tất một phần khi quy tắc nghiệp vụ đòi hỏi all-or-nothing.

**Vì sao transaction vẫn có thể làm chậm giao diện?**

- Một transaction giữ tài nguyên/lock trong thời gian dài có thể chặn truy vấn khác hoặc tăng độ trễ của các coroutine đang chờ database.
- Số lượng row lớn, thiếu index hoặc câu query không hiệu quả vẫn tốn thời gian dù gọi từ background executor.
- Nếu lạm dụng transaction cho cả network request hoặc xử lý CPU nặng, database bị giữ lâu và nhiều màn hình có thể phản hồi chậm khi chờ dữ liệu mới.

**Không gọi Retrofit/HTTP trong withTransaction**. Hãy tải dữ liệu trước, validate, sau đó dùng transaction ngắn để ghi state và checkpoint cùng nhau. Với đồng bộ tải theo trang, commit **data + sync cursor** trong cùng transaction để không mất thay đổi khi app bị dừng.

## 11. Truy vấn không chặn Main nhưng vẫn phải nhanh

**Bất đồng bộ không đồng nghĩa hiệu năng tốt.** Room có thể thực thi câu SQL ngoài UI thread, nhưng một query toàn bảng mất vài giây vẫn tiêu tốn I/O, CPU, bộ nhớ và làm các thao tác database khác phải chờ.

Các nguyên nhân thường gặp:

- **SELECT *** tải cả body lớn khi màn hình chỉ cần title.
- **ORDER BY** trên cột không có index khiến SQLite phải sort nhiều row.
- **LIKE '%keyword%'** trên bảng lớn không tận dụng index B-tree thông thường một cách hiệu quả.
- Không có **LIMIT** hoặc Paging, nạp toàn bộ 100.000 ghi chú để vẽ 20 item.
- Truy vấn N+1: lấy danh sách note rồi chạy một query phụ cho từng row.
- Dùng **Flow** trên query có thể phát lại liên tục, trong khi mapper lại làm biến đổi nặng.
- Transaction lớn giữ tài nguyên database lâu, làm các query khác tăng độ trễ.
- Một màn hình không còn hiển thị vẫn giữ nhiều collector quan sát cùng dữ liệu.

### Chỉ lấy các cột cần dùng

Nếu màn hình danh sách chỉ cần ID, title và updatedAt, tạo projection:

~~~kotlin
data class NoteListRow(
    val id: Long,
    val title: String,
    val updatedAt: Long
)

@Dao
interface NoteListDao {

    @Query(
        "SELECT id, title, updatedAt FROM notes " +
            "ORDER BY updatedAt DESC LIMIT 100"
    )
    fun observeLatestRows(): Flow<List<NoteListRow>>
}
~~~

Room ánh xạ các cột trả về vào lớp **NoteListRow**. Không cần tải **body** của hàng nghìn ghi chú chỉ để hiển thị danh sách tiêu đề. Khi người dùng mở một note, gọi **suspend findById(noteId)** hoặc Flow của note đó ở màn hình chi tiết.

### Index là một lựa chọn theo query thực tế

~~~kotlin
@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["updatedAt"]),
        Index(value = ["title"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAt: Long,
    val pendingSync: Boolean = false
)
~~~

Đây là **biến thể Entity thay cho khai báo ở mục 3**, không phải một class thứ hai có cùng tên cần thêm vào dự án. **Index** có chi phí lưu trữ và cập nhật khi ghi; không phải cứ thấy cột là thêm index. Hãy quan sát query thực tế và dùng **EXPLAIN QUERY PLAN** để kiểm tra SQLite có tận dụng index hay không.

### Tránh N+1 query

Một pattern tốn tài nguyên:

~~~kotlin
val notes = dao.loadAll()
for (note in notes) {
    val tags = tagDao.findTagsForNote(note.id)
    // N query phụ cho N note.
}
~~~

Thay vì truy vấn mỗi note một lần, hãy cân nhắc:

- Dùng **JOIN** nếu chỉ cần một bảng kết quả.
- Query tất cả tag liên quan cho một danh sách ID với giới hạn hợp lý.
- Dùng **@Relation** trong một **@Transaction** nếu phù hợp với model quan hệ và phiên bản Room, đồng thời đo số query thực tế.
- Phân trang để chỉ xử lý số note hiện hữu trong màn hình.

**@Transaction không tự biến N query thành một query tối ưu.** Nó bảo vệ tính nhất quán khi đọc nhiều bảng theo semantics Room; vẫn cần đo SQL.

## 12. Paging 3 cho danh sách ghi chú lớn

Khi ứng dụng có hàng chục nghìn ghi chú, **LIMIT 100** có thể là lựa chọn đầu tiên cho danh sách “gần đây”, nhưng người dùng tìm kiếm toàn bộ lịch sử cần giải pháp duyệt theo trang. AndroidX **Paging 3** có tích hợp Room.

DAO trả PagingSource:

~~~kotlin
@Dao
interface PagedNotesDao {

    @Query(
        "SELECT * FROM notes " +
            "ORDER BY updatedAt DESC, id DESC"
    )
    fun pagingSource(): PagingSource<Int, NoteEntity>
}
~~~

Repository tạo Pager:

~~~kotlin
class PagedNotesRepository(
    private val dao: PagedNotesDao
) {
    fun pagedNotes(): Flow<PagingData<NoteEntity>> =
        Pager(
            config = PagingConfig(
                pageSize = 30,
                prefetchDistance = 10,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                dao.pagingSource()
            }
        ).flow
}
~~~

ViewModel giữ stream paging:

~~~kotlin
class PagedNotesViewModel(
    repository: PagedNotesRepository
) : ViewModel() {

    val pagedNotes = repository.pagedNotes()
        .cachedIn(viewModelScope)
}
~~~

Compose hiển thị dữ liệu theo trang:

~~~kotlin
@Composable
fun PagedNotesScreen(
    viewModel: PagedNotesViewModel
) {
    val notes = viewModel.pagedNotes
        .collectAsLazyPagingItems()

    LazyColumn {
        items(
            count = notes.itemCount
        ) { index ->
            val note = notes[index]

            if (note != null) {
                Text(note.title)
            } else {
                CircularProgressIndicator()
            }
        }
    }
}
~~~

**Phụ thuộc và import cần có:** Room Paging integration, **androidx.paging.Pager**, **PagingConfig**, **PagingData**, **PagingSource**, **cachedIn**, **paging-compose** và **collectAsLazyPagingItems**; thêm Compose Foundation/Material tương ứng.

**Tại sao Paging giúp main-safety?**

- Không đọc tất cả hàng vào một list khổng lồ.
- Giảm chi phí cấp phát object và số thành phần UI phải xử lý.
- Query của Room được thực thi bằng cơ chế asynchronous/Paging phù hợp.
- Khi bảng thay đổi, Room/Paging có thể invalidate source và tải lại dữ liệu cần thiết.

**Paging không thay index/query optimization.** Nếu ORDER BY phải sort toàn bộ bảng lớn, từng trang vẫn có thể chậm. Với dữ liệu thay đổi trong lúc duyệt, cần **ORDER BY có tie-breaker ổn định**, ví dụ **updatedAt DESC, id DESC** như trên. Khi dùng Paging, xử lý **LoadState.Loading/Error** để hiển thị trạng thái tải và retry thay vì màn hình trắng.

## 13. Tìm kiếm ghi chú: debounce truy vấn và bảo vệ Main

Một ô tìm kiếm có thể phát sự kiện sau **mỗi ký tự**. Nếu mỗi lần gõ đều khởi tạo một query lớn, UI có thể không bị chặn trực tiếp nhưng database executor sẽ phải làm nhiều việc không cần thiết.

DAO tìm kiếm:

~~~kotlin
@Dao
interface SearchNotesDao {

    @Query(
        "SELECT id, title, updatedAt FROM notes " +
            "WHERE title LIKE :pattern " +
            "ORDER BY updatedAt DESC LIMIT 50"
    )
    fun searchByTitle(
        pattern: String
    ): Flow<List<NoteListRow>>
}
~~~

ViewModel giữ từ khóa người dùng và đổi query:

~~~kotlin
@OptIn(
    FlowPreview::class,
    ExperimentalCoroutinesApi::class
)
class SearchNotesViewModel(
    private val dao: SearchNotesDao
) : ViewModel() {

    private val query = MutableStateFlow("")

    val results: StateFlow<List<NoteListRow>> =
        query
            .debounce(300)
            .map { text ->
                text.trim()
            }
            .distinctUntilChanged()
            .flatMapLatest { text ->
                val pattern = "%" + text + "%"
                dao.searchByTitle(pattern)
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000L),
                emptyList()
            )

    fun onQueryChanged(text: String) {
        query.value = text
    }
}
~~~

**Ý nghĩa từng operator:**

- **debounce(300)** đợi người dùng tạm ngừng gõ trước khi bắt đầu query mới.
- **distinctUntilChanged** tránh query lại khi từ khóa sau chuẩn hóa không đổi.
- **flatMapLatest** ngừng thu thập kết quả cũ khi từ khóa mới xuất hiện.
- **stateIn** chia sẻ kết quả cho UI theo vòng đời ViewModel.

**Lưu ý kỹ thuật:**

1. **@OptIn** được dùng vì một số phiên bản coroutines đánh dấu các operator tương ứng là preview/experimental.
2. Chuỗi pattern dùng tham số SQL của Room (**:pattern**), tránh ghép trực tiếp văn bản người dùng vào SQL string. Tuy nhiên, ký tự **%** và **_** trong LIKE có ý nghĩa wildcard; nếu cần tìm đúng văn bản literal, phải **escape** theo quy tắc SQL của API.
3. **LIKE '%term%'** trên bảng lớn thường không dùng được B-tree index ở đầu chuỗi. Tính năng tìm kiếm toàn văn nên cân nhắc **SQLite FTS** của Room và thiết kế tokenizer/phạm vi dữ liệu.
4. **debounce** không thay thế query tối ưu: người dùng ngừng gõ vẫn có thể kích hoạt một query nặng.
5. Đây là biến thể cho màn hình tìm kiếm; nếu muốn cùng một UiState tổng thể, có thể kết nối Flow kết quả với loading/error và session policy qua repository thay vì để ViewModel biết DAO trực tiếp.

## 14. Ghi nhiều hàng: batch, transaction và giới hạn thời gian

Một thao tác nhập 10.000 ghi chú khác xa việc lưu một ghi chú. Dù Room xử lý API suspend, chạy hàng chục nghìn câu SQL tuần tự có thể giữ executor/database bận và làm các màn hình khác đợi lâu.

DAO có phương thức batch:

~~~kotlin
@Dao
interface BatchNoteDao {

    @Upsert
    suspend fun upsertMany(
        notes: List<NoteEntity>
    )
}
~~~

Ví dụ nhập từ file:

~~~kotlin
class NoteImportService(
    private val dao: BatchNoteDao
) {
    suspend fun importPrepared(
        entities: List<NoteEntity>
    ) {
        for (batch in entities.chunked(200)) {
            currentCoroutineContext().ensureActive()
            dao.upsertMany(batch)
        }
    }
}
~~~

Đây là ví dụ **những entity đã được chuẩn bị**. Nếu cần đọc file bằng blocking API, parse JSON lớn, giải mã attachment hoặc kiểm tra dữ liệu nặng, những phần ấy cũng phải main-safe bằng dispatcher thích hợp trước khi gọi DAO.

### Batch size có một đánh đổi

- Batch quá nhỏ → nhiều lời gọi/transaction, overhead tăng.
- Batch quá lớn → transaction dài, tiêu thụ bộ nhớ, có thể tăng thời gian các query khác phải chờ.
- Batch theo **200 entity** trong ví dụ là một **giá trị giả định cần đo**, không phải con số tối ưu cố định cho mọi app.
- Với dữ liệu có nhiều quan hệ hoặc các ràng buộc nghiệp vụ, cần xác định **atomicity theo toàn bộ import** hay **theo từng batch**.

Nếu yêu cầu **tất cả 10.000 note phải được nhập hoặc không nhập gì**, commit theo batch độc lập có thể để lại dữ liệu nhập một nửa khi lỗi. Khi đó cần giải pháp như staging table và bước finalize, hoặc một transaction phù hợp được đo kỹ. **Không tự đánh đổi tính đúng đắn chỉ để có thể hiển thị tiến độ từng batch.**

### Giao diện hiển thị tiến độ

Thay vì chờ toàn bộ import trong click handler, tác vụ có thể phát progress theo số phần tử đã xử lý. Nếu công việc phải tiếp tục sau khi UI biến mất, **WorkManager** có thể quản lý công việc và trạng thái retry. UI quan sát progress/các bản ghi đã commit từ nguồn tương ứng.

**Không để UI báo đã nhập thành công chỉ vì đã nhận được callback chạm.** Cần có kết quả từ tác vụ import hoặc Room transaction.

## 15. Các anti-pattern vẫn có thể làm chậm Main dù đã dùng Room

| Anti-pattern | Tác hại | Cách sửa |
|---|---|---|
| **runBlocking** trong Composable/click handler | Chặn Main chờ coroutine | Gọi qua viewModelScope, observe state |
| **Thread.sleep** để chờ ghi Room | Freeze và dễ ANR | Suspend/await tác vụ, không chặn |
| **allowMainThreadQueries()** | Bỏ hàng rào an toàn của Room | DAO suspend/Flow |
| **getAllBlocking()** trên Main | Truy vấn SQLite trực tiếp chặn UI | API async hoặc gọi từ background |
| **sort 100.000 item trong Composable** | CPU nặng ở đường render | ORDER BY/limit/Paging hoặc xử lý CPU ở Default |
| **Tạo RoomDatabase trong Composable** | Tốn tài nguyên và lifecycle khó kiểm soát | Singleton/DI application scope |
| **Gọi DAO mới trong mỗi recomposition** | Đọc/ghi lặp, khó kiểm soát | Repository/StateFlow, event rõ |
| **Ghi dữ liệu trong onDraw** | Side effect lặp theo frame | Ghi trong ViewModel/use case |
| **Query toàn bộ bảng để COUNT** | Tốn I/O và allocation | SELECT COUNT(*) |
| **SELECT * cho list có body dài** | Tải quá nhiều dữ liệu | Projection theo cột cần |
| **Không index cột ORDER BY/filter** | Query chậm khi bảng lớn | Đo query plan, thêm index cần thiết |
| **N+1 query trong danh sách** | Hàng trăm lần SQLite thay vì một vài query | JOIN/batch relations |
| **Thu thập Flow không theo lifecycle** | Query/UI updates khi màn hình không dùng | collectAsStateWithLifecycle/repeatOnLifecycle |
| **Gọi blocking parser bên trong suspend không đổi dispatcher** | Chặn caller Main | withContext(Default/IO) theo đặc tính công việc |
| **Gọi HTTP trong Room transaction** | Giữ tài nguyên database khi chờ mạng | HTTP ngoài transaction, ghi local ngắn |
| **Dùng GlobalScope để “không block UI”** | Không có ownership/cancellation rõ | viewModelScope/WorkManager |
| **Dùng Dispatchers.IO cho mọi thứ kể cả CPU nặng** | Tranh chấp pool I/O, khó kiểm soát CPU | Chọn Default cho CPU, IO cho blocking I/O |
| **Gọi withContext(IO) quanh DAO suspend mà không có mục đích** | Boilerplate, nhầm trách nhiệm dispatcher | Tin DAO Room async; chuyển phần blocking riêng |
| **Đồng bộ WorkManager tạo bởi mọi lần recomposition** | Enqueue lặp, tốn pin | Tạo từ event/use case; unique work policy |

### Vì sao một đoạn code có suspend vẫn có thể gây jank?

~~~kotlin
suspend fun badImport(
    dao: BatchNoteDao,
    input: List<String>
) {
    // Hàm CPU nặng này chạy ngay ở dispatcher của caller.
    val parsed = input.map { veryExpensiveParse(it) }

    dao.upsertMany(parsed)
}
~~~

Nếu caller gọi badImport từ **viewModelScope (Main)**, bước **input.map** có thể chiếm Main rất lâu trước khi DAO suspend được gọi. Sửa bằng cách:

~~~kotlin
suspend fun betterImport(
    dao: BatchNoteDao,
    input: List<String>
) {
    val parsed = withContext(Dispatchers.Default) {
        input.map { veryExpensiveParse(it) }
    }

    dao.upsertMany(parsed)
}
~~~

**veryExpensiveParse** là hàm minh họa do ứng dụng định nghĩa, trả về NoteEntity. Với dữ liệu lớn, còn cần **streaming/chunk** để không giữ toàn bộ input + output đồng thời. Chỉ chuyển dispatcher không tự làm phép parse nhanh hơn; nó giữ Main có cơ hội xử lý UI.

## 16. WorkManager: khi thao tác vượt vòng đời màn hình

**viewModelScope** là lựa chọn tốt cho thao tác mà ViewModel sở hữu: lưu bản nháp ngắn, thực hiện một lệnh một lần, quan sát Room Flow. Nhưng nếu ứng dụng phải:

- Đồng bộ các ghi chú pending lên server sau khi có mạng.
- Tải về hàng nghìn thay đổi theo trang.
- Nhập dữ liệu lớn mà tác vụ cần tiếp tục khi Activity bị đóng.
- Retry có backoff theo điều kiện hệ thống.

thì nên xét **WorkManager**.

Một mô hình worker:

~~~kotlin
class SyncNotesWorker(
    appContext: Context,
    workerParams: WorkerParameters,
    private val syncRepository: NotesSyncRepository
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        return try {
            syncRepository.syncPendingNotes()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            Result.retry()
        } catch (unexpected: Exception) {
            Result.failure()
        }
    }
}
~~~

**Cần lưu ý:** Worker có constructor chứa dependency riêng **không được WorkManager mặc định khởi tạo tùy ý**. Hệ thống thật cần **WorkerFactory**, hoặc Hilt Worker với assisted injection được cấu hình đúng. **NotesSyncRepository** là hợp đồng ứng dụng, không phải API Android.

### Đặt network constraint

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

workManager.enqueueUniqueWork(
    "notes-sync",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

**WorkManager không tự biến query Room đồng bộ thành nhanh.** Bên trong Worker vẫn cần suspend DAO, transaction đúng, retry/idempotency và không ghi dữ liệu nhạy cảm sai scope.

### Offline-first có hai mốc thành công

Khi người dùng bấm Lưu:

1. **Local save succeeded**: Room commit thành công; UI có thể cho biết bản nháp đã lưu trên thiết bị.
2. **Remote sync succeeded**: WorkManager/Repository đã đồng bộ lên server và nhận xác nhận.

Hai mốc **không đồng nghĩa nhau**. Nếu WorkManager chưa chạy vì không có mạng, giao diện vẫn nên cho người dùng biết ghi chú đã được lưu cục bộ nếu điều đó đúng. Ngược lại, không tuyên bố đã đồng bộ server chỉ vì saveNote() suspend return thành công.

### Giữ UI responsive khi cần retry

Đừng viết:

~~~kotlin
// Sai: chờ mạng và chặn Main trong callback click.
while (!networkAvailable()) {
    Thread.sleep(1_000)
}
uploadAllPendingNotes()
~~~

Tác vụ phù hợp là Worker có constraints, backoff và chính sách retry; màn hình chỉ quan sát trạng thái sync từ database/WorkManager khi cần.

## 17. Phát hiện và đo vấn đề thay vì dự đoán

### StrictMode trong bản debug

**StrictMode** có thể phát hiện một số hoạt động đọc/ghi disk hoặc network không phù hợp trên thread được cấu hình. Ví dụ cấu hình thread policy khi đang ở Main trong debug:

~~~kotlin
if (BuildConfig.DEBUG) {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectDiskReads()
            .detectDiskWrites()
            .detectNetwork()
            .penaltyLog()
            .build()
    )
}
~~~

**Cách dùng:** nếu cấu hình chính sách cho Main, những thao tác disk/network blocking trên Main có thể được ghi log. Không mặc định bật tất cả penalty kiểu **penaltyDeath** ở bản phát hành rồi để app crash ngoài ý muốn. Một số truy cập disk hợp lệ từ framework hoặc thư viện có thể tạo tín hiệu cần phân tích; StrictMode không phải bộ kiểm thử chứng minh mọi query của Room đều tối ưu.

**Lưu ý scope của StrictMode:** **setThreadPolicy** áp dụng cho thread gọi. Nếu gọi code trên ở một background thread, nó không tự bật policy cho Main. Trong Application.onCreate thường chạy Main, nhưng vẫn cần kiểm tra chỗ đặt cấu hình.

### Android Studio Profiler

Dùng công cụ profiler để trả lời:

- Main thread có đang chờ một coroutine/lock hoặc làm CPU nặng không?
- Có query SQLite bất thường nào chạy quá lâu?
- Truy vấn có được gọi quá nhiều lần sau những lần UI render/đổi state không?
- CPU time của mapper, JSON parser và sorting lớn đến đâu?
- Có nhiều object allocation hoặc GC trong lúc cuộn danh sách không?

### System Trace/Perfetto và Android vitals

- **System Trace** hỗ trợ quan sát scheduling, frame timeline và những khoảng Main bị bận hoặc đợi.
- **Android vitals** trên Google Play Console có số liệu ANR và hiệu năng từ người dùng thực tế khi sản phẩm đã được phát hành.
- **Macrobenchmark** có thể đo các luồng lớn như mở màn hình, cuộn danh sách, hoặc thời gian khởi động với database đã chứa dữ liệu giả lập.

**Không chỉ đo khi database trống.** Nên thử 10 note, 1.000 note, 20.000 note và một tập dữ liệu lớn phù hợp nhu cầu. Các giá trị này là **cấp thử nghiệm minh họa**, không phải giới hạn hiệu năng Room.

### Đo ba thành phần của một lần tương tác

~~~text
Người dùng chạm Lưu
        ↓
Thời gian cập nhật UI trạng thái "Đang lưu"
        ↓
Thời gian chờ Room transaction commit
        ↓
Thời gian Room Flow phát thay đổi
        ↓
Thời gian chuyển state và render
~~~

Một điểm nghẽn có thể nằm ở query SQL, mapper CPU, collector lifecycle hoặc recomposition quá nặng. Đừng mặc định “Room chậm” khi thực tế main thread đang parse ảnh đính kèm trong ViewModel.

## 18. Kiểm thử: dữ liệu đúng, Main không bị giữ

Chia test theo lớp trách nhiệm:

| Tầng | Test phù hợp | Mục đích |
|---|---|---|
| **DAO** | Instrumented/in-memory Room test | Query, insert/upsert/delete, transaction, Flow invalidation |
| **Repository** | Unit test với fake DAO hoặc integration Room | Mapper, main-safe contract, lỗi |
| **ViewModel** | Unit test dùng fake NotesRepository và coroutine test | Loading/Ready/Error, save event, cancellation |
| **Compose UI** | Compose UI test với state giả | Danh sách, loading, lỗi, click |
| **WorkManager** | Test worker với fake sync repository | Retry/cancel và kết quả đồng bộ |
| **Hiệu năng** | Macrobenchmark, System Trace, profiler | Jank, startup, scroll, ANR evidence |

### DAO test với in-memory Room

Ví dụ instrumented test:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NoteDaoTest {

    private lateinit var db: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        dao = db.noteDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun upsertIsVisibleThroughFlow() = runTest {
        dao.upsert(
            NoteEntity(
                id = 42L,
                title = "Room",
                body = "Ghi chú thử",
                updatedAt = 100L
            )
        )

        val notes = dao.observeLatest(limit = 10).first()

        assertEquals(1, notes.size)
        assertEquals("Room", notes.single().title)
    }
}
~~~

**Đây là test DAO minh họa**; cần import AndroidX Test **AndroidJUnit4**, **ApplicationProvider**, Room, JUnit **@Before/@After/@Test/assertEquals**, Kotlin **runTest**, Flow **first**, **Context** và cấu hình instrumentation runner. Mỗi test tạo DB riêng để không trộn state.

**Lưu ý:** Room có executor riêng, trong một số môi trường test điều phối coroutine có thể yêu cầu thiết lập TestDispatcher/executor thích hợp để test không kẹt. Không dùng **allowMainThreadQueries()** chỉ để làm app production hoạt động; trong môi trường test cần phân biệt mục tiêu kiểm chức năng với mục tiêu bắt lỗi truy cập main thread.

### ViewModel unit test với fake

Có thể dùng fake repository không có Room:

~~~kotlin
class FakeNotesRepository : NotesRepository {
    val items = MutableStateFlow<List<Note>>(emptyList())
    val saved = mutableListOf<Note>()

    override fun observeLatestNotes(): Flow<List<Note>> = items

    override suspend fun saveNote(note: Note) {
        saved += note
        items.value = items.value + note
    }

    override suspend fun loadNote(noteId: Long): Note? =
        items.value.firstOrNull { it.id == noteId }
}
~~~

Trong unit test, dùng **MainDispatcherRule** hoặc thiết lập dispatcher test tương đương để kiểm soát **viewModelScope**. Test:

- Lúc bắt đầu, UI có Loading rồi nhận Ready sau emission.
- Khi save thành công, repository nhận đúng Note và UI cập nhật qua Flow.
- Khi save ném lỗi, UI không bị treo ở Saving và nhận error.
- Khi ViewModel bị clear, các coroutine thuộc viewModelScope được cancel.

**Fake chạy nhanh không thay integration test với Room.** Nó kiểm tra luồng ViewModel, còn Room test kiểm tra SQL/transaction và threading behavior thực.

### Kiểm chứng không chặn Main bằng test/trace

Một assertion kiểu “save trả về đúng title” không chứng minh có jank hay không. Muốn đo cần:

1. Tạo dữ liệu đủ lớn và thiết bị/Emulator có cấu hình rõ.
2. Chạy tương tác UI thật (chạm Lưu, cuộn, tìm kiếm).
3. Đo frame time, main thread samples hoặc trace.
4. So trước/sau khi thay DAO blocking bằng suspend/Flow.
5. Kiểm tra lại khi app ở nền/quay lại và khi nhiều query chạy cạnh nhau.

**Không dùng Thread.sleep trên Main để “mô phỏng database chậm” trong bản demo người học.** Dùng fake repository có **delay** để kiểm trạng thái Loading và cancellation, sau đó chạy integration test cho database thực.

## 19. Ma trận ca lỗi và kết quả mong đợi

| Mã | Điều kiện độc lập | Kết quả mong đợi |
|---|---|---|
| M01 | Mở danh sách 20 ghi chú | DAO Flow trả dữ liệu, UI không block Main |
| M02 | Mở danh sách 20.000 ghi chú | Có limit/Paging; không tải mọi body vào RAM |
| M03 | Chạm Lưu ghi chú | Hiển thị Saving, Room suspend ghi xong rồi cập nhật |
| M04 | Ghi Room thất bại | Error được hiển thị, không nói đã lưu |
| M05 | Nhiều lần chạm Lưu liên tiếp | Không tạo cập nhật trùng sai chính sách |
| M06 | Activity/Fragment tái tạo | Collect lại state, không tạo database mỗi render |
| M07 | Màn hình không STARTED | UI collection dừng theo lifecycle |
| M08 | Có ghi chú mới từ WorkManager | Room Flow phát dữ liệu mới, UI phản ánh |
| M09 | Query ORDER BY trên bảng lớn | Đo EXPLAIN QUERY PLAN/index, không chỉ tin background |
| M10 | Người dùng gõ liên tục trong search | Debounce/flatMapLatest giảm query dư |
| M11 | Import 10.000 ghi chú | Parse không chiếm Main, batch/transaction đúng |
| M12 | Import fail giữa chừng | Đúng atomicity đã thiết kế; không báo hoàn thành |
| M13 | DAO query bị slow do lock | UI vẫn phản hồi nhưng loading lâu; có timeout/UX thích hợp |
| M14 | CPU mapper rất lớn trước DAO | Chuyển phần CPU sang Default, đo lại |
| M15 | WorkManager mất mạng giữa sync | Retry/backoff, dữ liệu pending vẫn bền vững |
| M16 | Worker bị cancel | Không phá transaction/không mất pending |
| M17 | Room migration khi mở app | Kiểm tính đúng schema và ảnh hưởng startup |
| M18 | Composable recomposition nhiều lần | Không phát sinh ghi Room ngoài ý định |
| M19 | ACTION_CANCEL hoặc điều hướng rời màn hình khi đang save | Coroutine/operation theo ownership và chính sách, không block Main |
| M20 | Hai giao dịch cùng sửa một note | Có quy tắc conflict/serialize, tránh lost update |
| M21 | Giao diện đang scroll và dữ liệu Room đổi | Stable keys/Flow cập nhật, đo jank |
| M22 | User đăng xuất/chuyển workspace | Repository/Flow/Room lọc đúng account, không hiện dữ liệu cũ |

**Mỗi ca độc lập với trạng thái ban đầu riêng**; không cộng dồn kết quả của M03 vào M04. “Main không bị chặn” cần được quan sát bằng trace/profiler hoặc kiểm thử thực tế, không thể kết luận chỉ từ kết quả dữ liệu.

## 20. Bài thực hành: màn hình ghi chú không làm treo UI

### Bối cảnh

Bạn đang phát triển ứng dụng Android có màn hình **Danh sách ghi chú** bằng **Jetpack Compose**, **ViewModel** cung cấp StateFlow, và **Room** lưu ghi chú. Khi người dùng nhấn Lưu, app phải ghi bản nháp cục bộ rồi WorkManager có thể đồng bộ khi có mạng.

Bộ dữ liệu giả định:

- Có **20.000 ghi chú** trong database.
- Danh sách chỉ cần **id, title, updatedAt**; body chỉ cần khi mở chi tiết.
- Người dùng nhập bản ghi ID 42, title “Room và coroutine”, body “Không chặn UI”.
- Bảng notes có khóa chính id và cột updatedAt.
- Một đợt import có **1.000 ghi chú** từ file offline; việc parse được giả định cần nhiều CPU hơn ghi một note.
- Khi internet không có, lưu cục bộ vẫn phải hoạt động; tải lên server thuộc luồng đồng bộ riêng.

**Yêu cầu:**

1. Định nghĩa **NoteEntity** và DAO với **suspend fun upsert(...)**, **suspend fun findById(...)** và Flow quan sát danh sách.
2. Chỉ lấy các cột cần cho list, thêm ORDER BY có thứ tự rõ, dùng LIMIT/Paging phù hợp.
3. Giải thích vì sao ViewModel gọi DAO suspend từ viewModelScope không chặn Main.
4. Tạo repository chuyển NoteEntity thành domain Note và phát Flow.
5. Tạo UiState Loading/Ready/Error, StateFlow trong ViewModel và collectAsStateWithLifecycle ở Compose.
6. Khi bấm Lưu, bật Saving, chờ repository.saveNote, báo lỗi nếu Room thất bại, và không gọi runBlocking.
7. Giải thích vì sao **allowMainThreadQueries** không phải cách chữa lỗi.
8. Với import 1.000 ghi chú, chuyển phần parse CPU nặng khỏi Main và chia batch có chủ đích; nói rõ liệu import cần atomic toàn bộ hay cho phép partial.
9. Nếu cần đồng bộ nền lâu dài, dùng CoroutineWorker/WorkManager và network constraint.
10. Dùng StrictMode/profiler để kiểm tra một anti-pattern và so kết quả sau sửa.
11. Đề xuất ba test: DAO Flow phát đúng, ViewModel cập nhật Saving/Error, Compose render danh sách/loading không query trực tiếp.
12. Nếu người dùng rời màn hình, phân biệt tác vụ save ngắn có thể thuộc ViewModel với tác vụ sync phải tiếp tục theo WorkManager.

### Tự đối chiếu cách phân lớp

~~~mermaid
flowchart LR
    TOUCH["Chạm Lưu ở Compose"] --> VM["NotesViewModel<br/>viewModelScope"]
    VM --> REPO["NotesRepository<br/>main-safe"]
    REPO --> DAO["NoteDao suspend"]
    DAO --> ROOM["Room/SQLite executor"]
    ROOM --> FLOW["DAO Flow + StateFlow"]
    FLOW --> UI["collectAsStateWithLifecycle"]
    ROOM --> WORK["WorkManager đồng bộ"]
~~~

### Tự đối chiếu lựa chọn công việc

| Thao tác | Đường xử lý mong đợi |
|---|---|
| Hiển thị 20.000 note ở màn hình list | Paging/limit/projection, không nạp hết body |
| Lưu note 42 | viewModelScope → repository → DAO suspend |
| Parse file nhập 1.000 note | CPU-bound trên Default, sau đó batch DAO suspend |
| Đọc file bằng thư viện blocking | IO dispatcher hoặc async reader |
| Ghi hai bảng có quan hệ cần all-or-nothing | Room transaction ngắn |
| Đồng bộ khi có mạng sau khi UI đóng | WorkManager với retry/constraints |
| Đổi title hiển thị sau khi save | Quan sát Room Flow/StateFlow |
| Đo ứng dụng có bị chặn hay không | StrictMode, profiler, trace/benchmark |

**Giới hạn bài tập:** Không giả định import 1.000 bản ghi luôn phải dùng WorkManager; quyết định dựa vào thời lượng, yêu cầu bền vững và trải nghiệm sản phẩm. Không giả định mọi truy vấn đã chạy nền là đủ nhanh.

### Câu hỏi tự đánh giá

1. Vì sao **suspend** không bảo đảm mọi đoạn code trong hàm đều không chặn Main?
2. Room có xử lý query của DAO suspend ở executor/cơ chế background không?
3. Nếu chỉ hiển thị title thì vì sao không nên SELECT *?
4. Flow Room phát lại khi bảng bị invalidated có nhất thiết nghĩa danh sách kết quả đã đổi không?
5. Tại sao **runBlocking** trong Composable là sai?
6. Khi nào cần withContext(IO), khi nào cần Default?
7. Tại sao Paging vẫn có thể chậm khi ORDER BY không có index?
8. Room transaction dài có ảnh hưởng tới các truy vấn nền khác không?
9. Vì sao không đưa công việc sync dài vào viewModelScope rồi cho rằng nó sẽ sống sau process death?
10. Nếu local save thành công nhưng sync server thất bại, UI nên mô tả kết quả thế nào?
11. Unit test fake repository có chứng minh được SQL query nhanh không?
12. Khi app lên Google Play, có thể dùng tín hiệu nào để theo dõi ANR trên thiết bị người dùng?

**Gợi ý:** Suspend chỉ cho phép suspension, còn CPU/blocking khác có thể chạy ở Main; Room DAO suspend điều phối query; projection giảm bytes; invalidation có thể query lại kết quả giống; runBlocking chặn thread; IO cho blocking I/O, Default cho CPU; index/query plan vẫn cần; transaction dài tăng tranh chấp; WorkManager bền vững hơn lifecycle; phân biệt đã lưu local và đã đồng bộ; cần integration/performance tests cho SQL; Play Console Android vitals cung cấp tín hiệu ANR thực tế.

## 21. Checklist nghiệm thu

- [ ] Không dùng **allowMainThreadQueries()** trong luồng sản phẩm để né lỗi.
- [ ] DAO thực hiện một lần dùng **suspend**, quan sát dùng **Flow** khi phù hợp.
- [ ] Repository cung cấp API **main-safe**, không chứa Thread.sleep/runBlocking.
- [ ] Các API blocking ngoài Room được chuyển ra IO hoặc thay bằng API bất đồng bộ.
- [ ] Các phần CPU nặng được đo và chuyển sang Default hoặc kiến trúc xử lý phù hợp.
- [ ] ViewModel xử lý sự kiện qua viewModelScope, phát StateFlow cho giao diện.
- [ ] Compose collectAsStateWithLifecycle, không gọi query/save trong thân Composable.
- [ ] Giao diện Loading/Error/Success phản ánh kết quả Room thực tế.
- [ ] Database instance có vòng đời phù hợp, không tạo lại mỗi recomposition.
- [ ] Query chỉ lấy cột cần, có index theo kế hoạch truy vấn khi cần.
- [ ] List lớn dùng LIMIT/Paging, không tải toàn bộ body/ảnh đính kèm.
- [ ] Search có cơ chế hạn chế query thừa và xử lý lỗi/loading.
- [ ] Batch insert có kích thước đo được và quy tắc partial/atomic rõ.
- [ ] Các ghi liên quan được bao trong Room transaction khi cần all-or-nothing.
- [ ] Không giữ Room transaction mở khi gọi HTTP hoặc xử lý tác vụ nặng.
- [ ] Worker xử lý đồng bộ vượt vòng đời UI, có retry và network constraints phù hợp.
- [ ] Phân biệt đã lưu cục bộ với đã đồng bộ máy chủ.
- [ ] Đã kiểm thử query/transaction/Flow bằng Room test, ViewModel bằng fake.
- [ ] Đã dùng profiler/trace hoặc benchmark đo jank và hiệu năng với dữ liệu đủ lớn.
- [ ] Đã thử UI khi mất mạng, process recreation, đổi account và background/resume.
- [ ] Không log dữ liệu riêng tư hoặc token chỉ để đo thời gian query.

## 22. Tổng kết

Để **tránh chặn luồng giao diện khi đọc ghi dữ liệu** với **Room**, hãy bắt đầu từ **API main-safe** và phân công trách nhiệm rõ: **DAO suspend** cho đọc/ghi một lần; **DAO Flow** cho dữ liệu phản ứng; **Repository** che chi tiết SQLite; **ViewModel/StateFlow** điều phối sự kiện và trạng thái; **Compose** chỉ quan sát và render; **WorkManager** chạy những công việc đồng bộ cần bền vững qua vòng đời màn hình.

Không cần bọc mọi DAO suspend trong **withContext(Dispatchers.IO)**: Room đã có cơ chế thực thi query phù hợp. Ngược lại, **suspend** tự viết vẫn có thể chặn Main nếu bên trong có Thread.sleep, I/O blocking hoặc tính toán CPU nặng; khi ấy phải dùng API bất đồng bộ hoặc dispatcher thích hợp. **Room transaction** giữ tính nhất quán, nhưng chỉ nên chứa phần database cần atomic và có thời gian hợp lý.

Cuối cùng, **không chặn Main** khác với **truy vấn nhanh và dữ liệu đúng**. Query thiếu index, SELECT * quá rộng, nạp cả bảng và transaction dài vẫn khiến ứng dụng chậm. Dùng projection, Paging, query plan, StrictMode, Android Studio Profiler, System Trace, instrumented test và Android vitals để đánh giá bằng bằng chứng. Một ứng dụng ghi chú offline-first tốt phải vừa phản hồi chạm mượt, vừa không làm mất dữ liệu khi Room hoặc tác vụ đồng bộ gặp lỗi.

### Tài liệu tham khảo

- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room access using DAOs](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — Write asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries)
- [Android Developers — Room and Kotlin coroutines](https://developer.android.com/kotlin/coroutines)
- [Android Developers — Kotlin Flow on Android](https://developer.android.com/kotlin/flow)
- [Android Developers — Collect flows with lifecycle awareness](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
- [Android Developers — Compose lazy lists](https://developer.android.com/develop/ui/compose/lists)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Detect ANRs](https://developer.android.com/topic/performance/vitals/anr)
- [Android Developers — StrictMode](https://developer.android.com/reference/android/os/StrictMode)
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing)
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)



