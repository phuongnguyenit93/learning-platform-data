# Quan sát truy vấn Room bằng Flow

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách **Room** phát lại kết quả một truy vấn `SELECT` dưới dạng **Kotlin Flow** khi bảng được quan sát thay đổi.
2. Phân biệt `fun observeNotes(): Flow<List<NoteEntity>>` với `suspend fun getNotes(): List<NoteEntity>`, và chọn đúng cách đọc dữ liệu.
3. Tạo `@Entity`, `@Dao`, `@Database` cùng truy vấn theo tài khoản, thứ tự hiển thị và khóa ghi chú ổn định.
4. Chuyển **DAO Flow → Repository Flow → ViewModel StateFlow → Jetpack Compose UI** mà không dùng `collect` sai vòng đời.
5. Hiểu sự khác nhau giữa **danh sách rỗng**, **đang chờ phát dữ liệu ban đầu**, **lỗi truy vấn** và **lỗi làm mới từ mạng**.
6. Quan sát dữ liệu được thay đổi bởi màn hình khác hoặc **WorkManager**, duy trì hành vi offline-first mà không tự gọi lại API mỗi lần quay về màn hình.
7. Kiểm thử truy vấn phản ứng của Room với ghi/sửa/xóa/ẩn, lọc theo tài khoản và tái đăng ký collector.

## 1. Tình huống: một ghi chú được sửa nhưng danh sách không tự đổi

Bạn đang xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ghi chú lưu cục bộ trong **Room**; ViewModel cung cấp UI state; khi có mạng, **WorkManager** tải các thay đổi lên server và ghi dữ liệu đồng bộ về Room.

Giả sử màn hình danh sách đã hiển thị ba ghi chú:

```text
ID 42 — Ôn Kotlin
ID 17 — Học Compose
ID 8  — Room ngoại tuyến
```

Người dùng mở ghi chú 17, sửa tiêu đề thành “Học Compose và Flow”, rồi quay lại. Nếu màn danh sách chỉ đọc dữ liệu **một lần**, nó có thể còn hiển thị tên cũ cho đến khi người dùng bấm tải lại.

**Giải pháp:** để `Room` trả một `Flow` của kết quả truy vấn. Khi có thay đổi phù hợp trong cơ sở dữ liệu, Room đánh dấu bảng liên quan đã bị thay đổi và truy vấn có thể được thực thi lại, phát kết quả mới tới collector.

```mermaid
flowchart LR
    UI["Compose UI"] -->|Sự kiện sửa| VM["ViewModel"]
    VM --> REPO["Repository"]
    REPO --> DAO["Room DAO"]
    DAO --> DB[("SQLite / Room")]
    DB -->|Invalidation| DAO
    DAO -->|Flow của kết quả query| REPO
    REPO -->|StateFlow UI state| VM
    VM -->|collectAsStateWithLifecycle| UI
    WORK["WorkManager"] -->|Đồng bộ và ghi kết quả| DB
```

**Điều cần hiểu:** Flow không phải một bản sao tự cập nhật bằng phép màu, mà là **một cơ chế phát dữ liệu theo thay đổi** được Room tích hợp với truy vấn. Không cần Fragment hay Composable tự đi dò bảng mỗi giây.

### Kết quả học được dùng ở đâu?

Mẫu này có thể áp dụng cho:

- Danh sách ghi chú được sắp theo lần cập nhật gần nhất.
- Màn chi tiết luôn hiển thị bản ghi mới nhất.
- Bộ lọc “Ghi chú chưa đồng bộ”.
- Badge số lượng ghi chú chờ đồng bộ.
- Màn hình hiển thị dữ liệu offline khi tác vụ nền đang chạy.

## 2. Room Flow là gì?

Một DAO có thể định nghĩa:

```kotlin
@Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
fun observeAllNotes(): Flow<List<NoteEntity>>
```

Phương thức trả **Flow**, không trả danh sách ngay lập tức. Đến khi có collector, Room có thể thực thi truy vấn và phát ra danh sách. Khi bảng `notes` bị thay đổi theo cơ chế theo dõi của Room, truy vấn có thể được chạy lại và phát kết quả tiếp theo.

### Những tính chất quan trọng

- **Flow của query là luồng dữ liệu có thể được thu thập nhiều lần.** Mỗi lần bắt đầu thu thập có thể khởi tạo công việc theo dõi/truy vấn tương ứng.
- **Kết quả là ảnh chụp tại thời điểm truy vấn**, không phải một `MutableList` tự biến đổi. UI nên coi danh sách nhận được là dữ liệu đọc, không sửa trực tiếp.
- **Room theo dõi thay đổi ở mức bảng liên quan**, không theo từng điều kiện `WHERE` hoặc từng hàng chính xác. Ghi vào bảng quan sát có thể làm truy vấn chạy lại dù tập kết quả cuối cùng không đổi.
- **Không có cam kết một emission cho mỗi thao tác ghi.** Nhiều lần cập nhật liên tiếp có thể được gom/đè bởi cơ chế luồng hoặc collector chậm; nếu cần lịch sử từng sự kiện, phải dùng log/sự kiện nghiệp vụ riêng.
- **Flow không có trách nhiệm đồng bộ server.** Nó phản ánh dữ liệu cục bộ khi Repository hoặc Worker ghi xuống Room.
- **StateFlow ở ViewModel** là lớp khác: nó giữ giá trị UI mới nhất và thường có cơ chế chia sẻ upstream.

### Một câu dễ nhớ

**Room Flow trả lời:** “Kết quả truy vấn này bây giờ là gì, và nó đổi thế nào khi dữ liệu Room đổi?”

Nó **không** trả lời trực tiếp: “Request mạng đã thành công chưa?” hoặc “Mỗi lệnh UPDATE đã phát một sự kiện riêng chưa?”.

## 3. So sánh truy vấn một lần với truy vấn quan sát

| Cách khai báo DAO | Kết quả | Sử dụng phù hợp |
| --- | --- | --- |
| `suspend fun getActiveNotes(...): List<NoteEntity>` | Một danh sách tại thời điểm gọi | Kiểm tra/đọc một lần trong worker hoặc transaction cụ thể |
| `fun observeActiveNotes(...): Flow<List<NoteEntity>>` | Luồng phát nhiều snapshot | Danh sách trên UI, badge đang hiển thị |
| `fun observeNote(...): Flow<NoteEntity?>` | Một note hoặc null có thể đổi theo thời gian | Màn chi tiết cần tự cập nhật khi bản ghi bị sửa/xóa |
| `fun countPending(...): Flow<Int>` | Số lượng đang chờ đồng bộ | Badge theo dõi queue |
| `suspend fun upsert(...): Unit` | Kết quả lệnh ghi một lần | Lưu/sửa ghi chú |

Ví dụ hai truy vấn cùng điều kiện:

```kotlin
@Dao
interface ReadNotesDao {
    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
        "AND isArchived = 0 ORDER BY updatedAtMillis DESC"
    )
    suspend fun getActiveNotesOnce(
        accountId: String
    ): List<NoteEntity>

    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
        "AND isArchived = 0 ORDER BY updatedAtMillis DESC"
    )
    fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteEntity>>
}
```

**Không đặt `suspend` cho phương thức chỉ trả `Flow`** nếu không có lý do riêng: bản thân lời gọi trả Flow không đồng nghĩa truy vấn đã chạy xong. Trong ví dụ thông dụng, dùng `fun` cho Flow-returning DAO và `suspend fun` cho truy vấn một lần.

## 4. Thiết kế Entity cho dữ liệu ghi chú offline-first

Ứng dụng có thể cho người dùng chuyển tài khoản. Hai tài khoản khác nhau có thể cùng có `noteId = 42` trên server. Để không ghi đè/hiển thị nhầm, ví dụ này dùng **khóa chính kết hợp** `(accountId, noteId)`.

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMillis"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: Long,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val isArchived: Boolean = false,
    val pendingSync: Boolean = false
)
```

Đọc ý nghĩa:

- `accountId` là danh tính đã được xác minh từ tầng auth; không nhận tùy tiện từ một deep link.
- `noteId` là định danh ghi chú trong phạm vi tài khoản. Cặp hai trường mới là khóa duy nhất.
- `updatedAtMillis` dùng sắp xếp. Bài thực hành dùng số mili giây cố định, không cần kết nối server.
- `isArchived` giúp ẩn ghi chú khỏi danh sách đang hoạt động mà không xóa vật lý ngay.
- `pendingSync` cho biết bản ghi có sửa đổi cục bộ còn chờ đồng bộ.

**Lưu ý về khóa:** khi một ghi chú offline chưa có ID trên server, ứng dụng thực tế có thể cần **ID cục bộ độc lập**, ví dụ UUID, rồi lưu thêm remoteId. Mẫu `(accountId, noteId)` giả định ID đã có và không dùng để mô tả toàn bộ chiến lược cấp ID ngoại tuyến.

### Vì sao cần chỉ mục?

Truy vấn màn danh sách thường lọc `accountId` rồi sắp theo `updatedAtMillis`. Một index có thể cải thiện hiệu năng khi dữ liệu lớn, nhưng index cũng tốn không gian và chi phí ghi. Cần dùng `EXPLAIN QUERY PLAN` và đo thực tế trước khi tối ưu.

Index minh họa chưa bao gồm `isArchived` và không bảo đảm loại bỏ mọi thao tác sort; điều kiện truy vấn, phân phối dữ liệu và phiên bản SQLite còn ảnh hưởng đến kế hoạch thực thi.

## 5. DAO: observe, upsert và archive

DAO cho màn danh sách, chi tiết và badge đồng bộ:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND isArchived = 0
        ORDER BY updatedAtMillis DESC, noteId DESC
        """
    )
    fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeNote(
        accountId: String,
        noteId: Long
    ): Flow<NoteEntity?>

    @Query(
        """
        SELECT COUNT(*) FROM notes
        WHERE accountId = :accountId AND pendingSync = 1
        """
    )
    fun observePendingCount(
        accountId: String
    ): Flow<Int>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND isArchived = 0
        ORDER BY updatedAtMillis DESC, noteId DESC
        """
    )
    suspend fun getActiveNotesOnce(
        accountId: String
    ): List<NoteEntity>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET isArchived = 1, updatedAtMillis = :timeMillis,
            pendingSync = 1
        WHERE accountId = :accountId AND noteId = :noteId
        """
    )
    suspend fun archive(
        accountId: String,
        noteId: Long,
        timeMillis: Long
    ): Int
}
```

### Phân tích từng phương thức

1. **`observeActiveNotes`:** trả danh sách theo một tài khoản, bỏ các note đã lưu trữ. `ORDER BY updatedAtMillis DESC, noteId DESC` giữ thứ tự ổn định khi có hai note cùng timestamp.
2. **`observeNote`:** trả `Flow<NoteEntity?>` vì một note có thể không tồn tại hoặc bị xóa về sau. Null là trạng thái dữ liệu hợp lệ cần xử lý ở UI.
3. **`observePendingCount`:** trả Flow của số lượng đang chờ sync; mỗi thay đổi liên quan có thể khiến badge cập nhật.
4. **`getActiveNotesOnce`:** snapshot một lần, không phải subscription theo lifecycle.
5. **`upsert`:** chèn hoặc cập nhật bản ghi theo khóa chính, tùy kết quả hiện có. `@Upsert` là API của Room hiện đại; bảo đảm dependency Room của dự án hỗ trợ.
6. **`archive`:** cập nhật bản ghi tương ứng tài khoản/ID, đánh dấu chờ đồng bộ và trả số hàng bị ảnh hưởng; `0` cho biết không tìm thấy bản ghi theo điều kiện.

**Cẩn trọng:** `@Upsert` cả entity sẽ cập nhật nhiều cột từ object được truyền. Trong tình huống đồng bộ có sửa cục bộ chờ gửi, không nên nạp object từ server rồi upsert tùy tiện, vì có thể ghi đè `pendingSync` hoặc nội dung cục bộ chưa giải quyết conflict. Repository phải có chính sách merge riêng.

### Vì sao WHERE theo accountId quan trọng?

Nếu chỉ dùng `WHERE noteId = :noteId`, tài khoản B có thể vô tình nhìn hoặc sửa note 42 của A trên thiết bị nhiều tài khoản. DAO cần scope dữ liệu ngay từ truy vấn; backend vẫn phải kiểm tra quyền truy cập trên server.

## 6. Khai báo RoomDatabase và tạo một instance dùng chung

```kotlin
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

Tạo database ở tầng phụ thuộc của ứng dụng, không tạo mỗi lần Compose recomposition:

```kotlin
import android.content.Context
import androidx.room.Room

fun buildNotesDatabase(
    applicationContext: Context
): NotesDatabase = Room.databaseBuilder(
    applicationContext.applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).build()
```

Trong ứng dụng thật, sử dụng dependency injection hoặc một holder được quản lý để **dùng chung database instance** theo vòng đời thích hợp. Không gọi `Room.databaseBuilder(...).build()` bên trong từng hàng `LazyColumn` hay callback mỗi lần mở màn hình.

Room dùng annotation processor qua **KSP hoặc KAPT** (phụ thuộc cấu hình dự án). Thư viện cần có ít nhất runtime, compiler và integration với Kotlin coroutines theo hướng dẫn phiên bản Room được chọn. Không bắt buộc tự viết SQL driver khi dùng API Room chuẩn.

**Không bật `allowMainThreadQueries()` trong bản production.** Dù có Flow, những thao tác xử lý/ánh xạ nặng ở tầng UI vẫn cần được thiết kế để không làm giật khung hình.

## 7. Flow phát dữ liệu khi Room có thay đổi như thế nào?

Giả sử màn danh sách đang collect:

```kotlin
val notesFlow: Flow<List<NoteEntity>> =
    dao.observeActiveNotes(accountId = "A")
```

Dữ liệu ban đầu:

| accountId | noteId | title | isArchived | updatedAtMillis |
| --- | ---: | --- | --- | ---: |
| A | 42 | Ôn Kotlin | false | 3.000 |
| A | 17 | Học Compose | false | 2.000 |
| B | 42 | Ghi chú riêng B | false | 4.000 |

Kết quả của `observeActiveNotes("A")` lúc đầu là **[42, 17]**.

Khi Repository gọi:

```kotlin
dao.upsert(
    NoteEntity(
        accountId = "A",
        noteId = 17L,
        title = "Học Compose và Flow",
        body = "Nhận dữ liệu từ Room",
        updatedAtMillis = 5_000L
    )
)
```

Room đánh dấu bảng `notes` bị thay đổi. Truy vấn được tính lại và có thể phát danh sách **[17, 42]** với title mới. Không cần ViewModel tự gọi `loadNotes()` một lần nữa.

### Có phải mỗi UPDATE tạo đúng một emission?

**Không có bảo đảm như vậy.**

- Room theo dõi invalidation của bảng. Cập nhật note B trong cùng bảng cũng có thể kích hoạt truy vấn của A chạy lại dù kết quả A không đổi.
- Các lần ghi liên tiếp có thể được xử lý theo lịch của SQLite/Room và các collector. Flow/StateFlow hướng tới **trạng thái mới nhất**, không phải audit log.
- Một collector chậm có thể không quan sát tất cả snapshot trung gian.
- Với `distinctUntilChanged()`, các danh sách bằng nhau được lọc bớt **sau khi truy vấn đã chạy**, không làm thay đổi cơ chế invalidation của SQLite.

Vì vậy, nếu ứng dụng phải ghi nhận **từng hành động chỉnh sửa**, cần lưu các sự kiện/nghiệp vụ đó trong bảng hoặc nhật ký riêng; không dùng số lượng emission của Flow như số thao tác ghi.

### Khi nào Room phát sau transaction?

Thông thường, các thay đổi đã commit được cơ chế invalidation thông báo tới những truy vấn quan sát; UI không nên dựa vào dữ liệu chưa commit giữa một transaction. Nếu Repository ghi nhiều bảng cần nhất quán, dùng transaction phù hợp để tránh trạng thái dở dang.

## 8. Repository: chuyển Entity thành model giao diện

Không bắt composable phải biết mọi cột nội bộ của Room. Tạo DTO UI nhẹ:

```kotlin
data class NoteSummary(
    val id: Long,
    val title: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
```

Hợp đồng Repository:

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeActiveNotes(accountId: String): Flow<List<NoteSummary>>

    suspend fun saveLocalNote(note: NoteEntity)

    suspend fun archive(
        accountId: String,
        noteId: Long,
        timeMillis: Long
    ): Boolean
}
```

Triển khai Room:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {

    override fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteSummary>> =
        dao.observeActiveNotes(accountId)
            .map { entities ->
                entities.map { note ->
                    NoteSummary(
                        id = note.noteId,
                        title = note.title,
                        updatedAtMillis = note.updatedAtMillis,
                        pendingSync = note.pendingSync
                    )
                }
            }
            .distinctUntilChanged()

    override suspend fun saveLocalNote(note: NoteEntity) {
        dao.upsert(note)
    }

    override suspend fun archive(
        accountId: String,
        noteId: Long,
        timeMillis: Long
    ): Boolean =
        dao.archive(accountId, noteId, timeMillis) > 0
}
```

### Vì sao đặt distinctUntilChanged ở đây?

Một lần ghi thay đổi `body` nhưng không đổi `title`, `updatedAtMillis` hoặc `pendingSync` có thể không làm danh sách `NoteSummary` đổi về mặt hiển thị. `distinctUntilChanged()` sau `map` có thể bỏ một emission giống trước, giảm cập nhật UI.

Nhưng nó **không có nghĩa Room không chạy lại SQL** và không nên được coi là phương án tối ưu truy vấn thay cho index, projection hoặc mô hình dữ liệu đúng.

### Lợi ích khi chuyển sang Compose

Repository không phụ thuộc vào Fragment, Activity hay Compose. Màn hình XML cũ có thể thu Flow bằng `repeatOnLifecycle()`, còn màn hình Compose dùng `collectAsStateWithLifecycle()` cùng dữ liệu gốc. Điều này cho phép nâng cấp UI mà không viết lại hợp đồng truy vấn Room.

## 9. ViewModel: biến Flow của Room thành StateFlow UI state

Flow DAO chưa biết UI đang Loading hay Empty. ViewModel ánh xạ kết quả truy vấn:

```kotlin
sealed interface NotesListUiState {
    data object Loading : NotesListUiState
    data object Empty : NotesListUiState

    data class Content(
        val notes: List<NoteSummary>
    ) : NotesListUiState

    data class Error(
        val message: String
    ) : NotesListUiState
}
```

ViewModel minh họa:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NotesListViewModel(
    repository: NotesRepository,
    accountId: String
) : ViewModel() {

    val uiState: StateFlow<NotesListUiState> =
        repository.observeActiveNotes(accountId)
            .map<List<NoteSummary>, NotesListUiState> { notes ->
                if (notes.isEmpty()) {
                    NotesListUiState.Empty
                } else {
                    NotesListUiState.Content(notes)
                }
            }
            .onStart {
                emit(NotesListUiState.Loading)
            }
            .catch { error ->
                if (error is CancellationException) throw error

                emit(
                    NotesListUiState.Error(
                        "Không đọc được ghi chú trên thiết bị."
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesListUiState.Loading
            )
}
```

### Vì sao cần stateIn?

- `Room DAO` trả một Flow phục vụ truy vấn.
- `stateIn()` chia sẻ upstream theo scope ViewModel và giữ **UI state gần nhất**.
- `SharingStarted.WhileSubscribed(5_000)` làm upstream tiếp tục ngắn hạn sau khi mất subscriber, rồi có thể dừng để giảm công việc không cần thiết.
- Khi màn hình thu thập lại, `StateFlow` phát giá trị hiện hành; nếu upstream đã dừng, khi được khởi động lại nó tiếp tục quan sát Room.
- `initialValue` giúp UI có trạng thái ngay từ khi ViewModel được tạo.

**Không hiểu sai:** `WhileSubscribed(5_000)` không có nghĩa ViewModel bị hủy sau 5 giây. Nó chỉ điều chỉnh việc thu upstream. ViewModel vẫn theo vòng đời `ViewModelStoreOwner` của màn hình/luồng.

### Tại sao cần catch?

Phần lớn truy vấn Room đơn giản không lỗi trong điều kiện bình thường, nhưng lỗi database/storage/schema vẫn có thể xảy ra. `catch` nên xử lý lỗi upstream phù hợp, không nuốt `CancellationException`, và không làm lỗi lập trình biến thành thông báo “Không có mạng”.

**Lưu ý:** ví dụ trên mới xử lý **lỗi đọc Room**, không phải lỗi làm mới từ server. Trong ứng dụng offline-first, lỗi mạng cần là **trạng thái riêng** để UI vẫn giữ dữ liệu Room cũ.

### Cần factory hoặc dependency injection

ViewModel nhận `NotesRepository` và `accountId` qua constructor. Khi tạo trong Navigation Compose, phải cung cấp `ViewModelProvider.Factory`/DI (ví dụ Hilt hoặc factory tự viết) để tạo đúng instance. Không thêm constructor rỗng chỉ để tránh cấu hình dependency.

## 10. Compose: collectAsStateWithLifecycle để hiện danh sách

Ở tầng route của Jetpack Compose:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onOpenNote: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesListScreen(
        state = state,
        onOpenNote = onOpenNote
    )
}
```

`collectAsStateWithLifecycle()` thu `StateFlow` theo lifecycle phù hợp trên Android và đưa giá trị thành Compose State, giúp màn hình recompose khi state đổi. Nó không tự biến Flow thành request mạng hay lưu dữ liệu.

Phần hiển thị Material 3:

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesListScreen(
    state: NotesListUiState,
    onOpenNote: (Long) -> Unit
) {
    when (state) {
        NotesListUiState.Loading -> {
            CircularProgressIndicator()
        }

        NotesListUiState.Empty -> {
            Text("Chưa có ghi chú nào.")
        }

        is NotesListUiState.Error -> {
            Text(state.message)
        }

        is NotesListUiState.Content -> {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                items(
                    items = state.notes,
                    key = { it.id }
                ) { note ->
                    ListItem(
                        headlineContent = { Text(note.title) },
                        supportingContent = {
                            if (note.pendingSync) {
                                Text("Chờ đồng bộ")
                            }
                        },
                        modifier = Modifier.clickable {
                            onOpenNote(note.id)
                        }
                    )
                }
            }
        }
    }
}
```

**Giới hạn ví dụ:** nhãn tiếng Việt được viết trực tiếp để dễ đọc, nhưng sản phẩm cần chuyển sang `stringResource()` và thiết kế loading/empty/error hoàn chỉnh, nút thử lại, accessibility và bố cục các kích thước màn hình.

### Tại sao dùng key theo ID?

Khi truy vấn `ORDER BY updatedAtMillis DESC` đổi thứ tự item do có ghi chú mới, `LazyColumn` dùng `key = { it.id }` để bảo toàn danh tính từng hàng. Vì danh sách đã lọc theo **một account**, `noteId` duy nhất trong danh sách đó; nếu gộp nhiều account trong một màn, key phải gồm cả accountId.

### Không collect trực tiếp trong thân composable

Sai:

```kotlin
@Composable
fun WrongNotesList(viewModel: NotesListViewModel) {
    // KHÔNG gọi:
    // viewModel.uiState.collect { ... }
}
```

`collect()` là hàm suspend và vòng đời của nó không tự gắn với composition nếu gọi tùy tiện. Trong Compose trên Android, dùng `collectAsStateWithLifecycle()` cho UI state. Với các side effect hoặc sự kiện cần thực thi một lần, phải chọn cơ chế phù hợp khác thay vì nhầm state và event.

## 11. Ghi dữ liệu làm Flow tự cập nhật

Một màn hình Editor có thể gọi ViewModel để lưu ghi chú vào Room qua Repository:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NotesRepository,
    private val accountId: String
) : ViewModel() {

    fun save(
        noteId: Long,
        title: String,
        body: String,
        nowMillis: Long
    ) {
        if (title.isBlank()) return

        viewModelScope.launch {
            repository.saveLocalNote(
                NoteEntity(
                    accountId = accountId,
                    noteId = noteId,
                    title = title.trim(),
                    body = body,
                    updatedAtMillis = nowMillis,
                    pendingSync = true
                )
            )

            // Chỉ sau khi Repository trả thành công mới có thể
            // báo đã lưu trên thiết bị. Sync server là bước khác.
        }
    }
}
```

Khi lệnh `upsert()` commit xong, các collector của truy vấn Room liên quan có thể nhận dữ liệu mới. Màn hình danh sách không cần gọi `refreshList()` thủ công chỉ vì người dùng quay lại.

**Cảnh báo dữ liệu:** đoạn lưu này minh họa việc tạo một entity hoàn chỉnh. Trong sản phẩm có phiên bản server/đính kèm/thẻ, không nên upsert entity mới với các cột mặc định làm mất state cũ. Nên có phương thức update có chủ đích hoặc Repository đọc-merge-ghi trong transaction theo nghiệp vụ.

### Nếu lệnh ghi lỗi thì sao?

- Không phát “Đã lưu” chỉ vì user bấm nút.
- ViewModel cần bắt lỗi I/O/database phù hợp và giữ dữ liệu form.
- UI báo lỗi với khả năng thử lại.
- Không coi `pendingSync = true` là đã đồng bộ server. Nó chỉ đánh dấu cần gửi dữ liệu.


## 12. Theo dõi một ghi chú bằng Flow<NoteEntity?>

Một màn hình chi tiết cần tự cập nhật khi ghi chú bị sửa hoặc bị xóa từ nơi khác. Đó là lý do DAO khai báo:

```kotlin
@Query(
    """
    SELECT * FROM notes
    WHERE accountId = :accountId AND noteId = :noteId
    LIMIT 1
    """
)
fun observeNote(
    accountId: String,
    noteId: Long
): Flow<NoteEntity?>
```

Khi có một bản ghi phù hợp, Flow phát entity. Khi bản ghi **không còn tồn tại** sau một lệnh DELETE đã commit, hoặc chưa có bản ghi nào, snapshot của truy vấn có thể là **null**.

**Đừng tùy ý khai báo `Flow<NoteEntity>` rồi tự giả định SQL luôn tìm được một hàng.** Với truy vấn 0 hoặc 1 bản ghi, kiểu nullable làm trạng thái không tìm thấy rõ ràng; hành vi khi query rỗng còn phụ thuộc kiểu trả và phiên bản Room.

Mô hình màn chi tiết:

```kotlin
sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data object NotFound : NoteDetailUiState

    data class Content(
        val title: String,
        val body: String,
        val pendingSync: Boolean
    ) : NoteDetailUiState

    data class Error(
        val message: String
    ) : NoteDetailUiState
}
```

Ánh xạ Flow:

```kotlin
val detailFlow: Flow<NoteDetailUiState> =
    dao.observeNote(accountId = "A", noteId = 42L)
        .map { entity ->
            if (entity == null) {
                NoteDetailUiState.NotFound
            } else {
                NoteDetailUiState.Content(
                    title = entity.title,
                    body = entity.body,
                    pendingSync = entity.pendingSync
                )
            }
        }
```

Trong snippet trên, `dao` là `NoteDao` đã tạo và `map` đến từ `kotlinx.coroutines.flow.map`; thêm `import kotlinx.coroutines.flow.Flow` và `map` tương ứng khi sử dụng.

### Không tìm thấy khác với chưa có dữ liệu

- **Loading:** chưa có snapshot đầu tiên, hoặc đang khôi phục trạng thái cục bộ.
- **NotFound:** truy vấn đã trả về null, không tìm thấy bản ghi theo accountId + noteId.
- **Content:** có bản ghi hợp lệ.
- **Error:** không truy vấn được Room, ví dụ lỗi storage.

Tách các trạng thái giúp UI không hiển thị “Không tìm thấy” ngay trong lúc truy vấn chưa hoàn tất.

### Dữ liệu cục bộ không tự chứng minh quyền server

Nếu ứng dụng đa tài khoản, phải đảm bảo `accountId` lấy từ phiên đã được xác thực. Việc tìm thấy một entity trong cache không thay thế kiểm tra quyền truy cập của backend khi ứng dụng kết nối trở lại.

## 13. Quan sát số lượng chờ đồng bộ

Badge “Có 3 ghi chú chưa đồng bộ” nên phản ứng khi:

- Người dùng sửa ghi chú offline (`pendingSync = true`).
- WorkManager tải lên thành công rồi cập nhật `pendingSync = false`.
- Người dùng lưu trữ hoặc xóa một bản ghi theo chính sách.
- Tài khoản được chuyển đổi, cần đếm theo account mới.

DAO đã có:

```kotlin
@Query(
    """
    SELECT COUNT(*) FROM notes
    WHERE accountId = :accountId AND pendingSync = 1
    """
)
fun observePendingCount(accountId: String): Flow<Int>
```

Ví dụ trong một ViewModel của màn tổng quan:

```kotlin
class OverviewViewModel(
    dao: NoteDao,
    accountId: String
) : ViewModel() {
    val pendingCount: StateFlow<Int> =
        dao.observePendingCount(accountId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = 0
            )
}
```

Ví dụ trực tiếp dùng DAO để tập trung vào Flow; trong kiến trúc thực, thường đi qua **Repository** để ViewModel không phụ thuộc cấu trúc database.

**Lưu ý về `initialValue = 0`:** số 0 ban đầu **không chứng minh** rằng đã xác nhận không có bản ghi cần đồng bộ. Nếu UI cần phân biệt “chưa tải số lượng” với “đã biết bằng 0”, dùng `Loading/Ready(count)` hoặc giá trị nullable có ý nghĩa rõ ràng.

## 14. Thêm bộ lọc tìm kiếm bằng Flow

Một màn hình có ô tìm kiếm. Người dùng gõ “Room” rồi xóa đi. Có hai hướng triển khai tùy kích thước dữ liệu.

### Cách A: lọc trong bộ nhớ cho danh sách nhỏ

Repository đã cung cấp `Flow<List<NoteSummary>>` của các ghi chú đang hoạt động. Kết hợp với query trong ViewModel:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine

private val searchQuery = MutableStateFlow("")

fun updateSearch(value: String) {
    searchQuery.value = value
}

val filteredNotes: Flow<List<NoteSummary>> =
    combine(
        repository.observeActiveNotes(accountId),
        searchQuery
    ) { notes, query ->
        val term = query.trim()

        if (term.isEmpty()) {
            notes
        } else {
            notes.filter { note ->
                note.title.contains(
                    term,
                    ignoreCase = true
                )
            }
        }
    }
```

Đây là các thành viên minh họa **bên trong một ViewModel** có sẵn `repository` và `accountId`. `combine` phát kết quả mới khi **danh sách Room thay đổi** hoặc **từ khóa tìm kiếm thay đổi**.

Ưu điểm:

- Không phải mở lại truy vấn Room cho mỗi ký tự nhập.
- Kết quả vẫn cập nhật khi Worker sửa dữ liệu trong Room.
- Đơn giản, phù hợp danh sách nhỏ đã tải trong memory.

Giới hạn:

- Dữ liệu lớn bị tải toàn bộ rồi lọc ở client; cần SQL paging, Room FTS hoặc một truy vấn có chỉ mục.
- `String.contains(ignoreCase = true)` chưa phải cơ chế tìm kiếm đầy đủ theo locale, bỏ dấu hay ngữ nghĩa văn bản.
- Phần lọc chạy ở coroutine thu Flow; nếu dữ liệu lớn, cần xử lý hiệu năng và dispatcher phù hợp.

### Cách B: query SQL theo điều kiện

Với dữ liệu lớn, có thể để Room truy vấn theo tham số:

```kotlin
@Query(
    """
    SELECT * FROM notes
    WHERE accountId = :accountId
      AND isArchived = 0
      AND title LIKE '%' || :keyword || '%'
    ORDER BY updatedAtMillis DESC, noteId DESC
    """
)
fun observeNotesMatching(
    accountId: String,
    keyword: String
): Flow<List<NoteEntity>>
```

Sau đó có thể dùng `flatMapLatest` để thay truy vấn khi từ khóa đổi:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.flatMapLatest

@OptIn(ExperimentalCoroutinesApi::class)
val matchedNotes: Flow<List<NoteEntity>> =
    searchQuery.flatMapLatest { keyword ->
        dao.observeNotesMatching(
            accountId = accountId,
            keyword = keyword
        )
    }
```

**Hai điểm quan trọng:**

1. `flatMapLatest` hủy việc collect truy vấn cũ khi từ khóa đổi; không để kết quả lâu của từ khóa trước ghi đè màn tìm kiếm mới.
2. Với `LIKE`, ký tự `%` và `_` trong input có ý nghĩa **wildcard**. Ví dụ đơn giản này **chưa escape wildcard**; nếu muốn tìm chính xác các ký tự đó, phải thiết kế cú pháp escape ở SQL và chuẩn hóa query ở client. Chuỗi được bind bằng `:keyword` chứ không nối raw SQL nên tránh lỗi tự ghép SQL, nhưng vẫn cần xử lý ý nghĩa tìm kiếm.

Để tránh truy vấn dày khi gõ nhanh, có thể thêm `debounce()` ở Flow tìm kiếm theo yêu cầu UX. Với dữ liệu rất lớn, cân nhắc **Paging 3 + Room PagingSource** thay vì `Flow<List<...>>` toàn bộ.

## 15. Các operator Flow thường gặp với Room

| Operator | Mục đích | Ví dụ / chú ý |
| --- | --- | --- |
| `map` | Chuyển entity thành UI model | Tránh làm biến đổi dữ liệu gốc trong DAO |
| `distinctUntilChanged` | Bỏ emission bằng emission liền trước | Không ngăn Room re-query khi bảng invalidated |
| `combine` | Ghép dữ liệu từ nhiều Flow | Dữ liệu Room + từ khóa tìm kiếm |
| `flatMapLatest` | Thay subscription theo tham số mới | Chọn tài khoản, từ khóa truy vấn SQL |
| `catch` | Chuyển lỗi upstream thành state có nghĩa | Không nuốt cancellation |
| `onStart` | Phát Loading khi bắt đầu upstream | Không đồng nghĩa luôn phải hiện spinner khi quay lại |
| `stateIn` | Tạo hot StateFlow có giá trị gần nhất | Phải chọn scope, SharingStarted, initialValue |
| `flowOn` | Chuyển context cho các operator upstream | Dùng khi mapping/transform nặng; kiểm tra thực tế |
| `first` | Lấy emission đầu tiên rồi dừng | Hợp lý cho một số thao tác một lần, nhưng không quan sát dài hạn |

### Đừng dùng first() cho màn hình cần theo dõi liên tục

Sai với màn danh sách:

```kotlin
val notes = repository.observeActiveNotes("A").first()
// Chỉ nhận một snapshot rồi ngừng thu thập.
```

`first()` thích hợp khi cần dữ liệu ở **một thời điểm**. Nó **không tự theo dõi** các thay đổi tiếp theo. Nếu UI muốn cập nhật sau khi lưu từ nơi khác, hãy collect Flow lâu dài theo lifecycle.

### Đừng collect Flow bằng while(true)

Sai:

```kotlin
while (true) {
    val notes = dao.getActiveNotesOnce("A")
    delay(1_000L)
}
```

Polling thủ công gây trễ, tiêu tốn tài nguyên và có thể tạo truy vấn không cần thiết. Khi Room hỗ trợ observable query, ưu tiên Flow; chỉ dùng polling nếu có yêu cầu đặc biệt và đo hiệu năng/thời gian rõ ràng.

## 16. Room invalidation: mức bảng, transaction và hiệu năng

### Room nhận biết bảng nào thay đổi?

Room dựa trên thông tin bảng mà truy vấn quan sát để cập nhật các Flow. Với truy vấn `SELECT ... FROM notes`, thay đổi ghi vào bảng `notes` có thể kích hoạt đọc lại kết quả.

Giả sử màn hình đang quan sát **ghi chú tài khoản A** nhưng một lần đồng bộ chỉ ghi note của B. Bảng `notes` vẫn thay đổi và truy vấn A có thể bị tính lại, dù danh sách A giống cũ. Điều đó là bình thường.

**Hệ quả:** tránh dùng “đã có Flow emission mới” như bằng chứng rằng chính ghi chú A đã thay đổi. Phải so sánh nội dung cần hiển thị hoặc dựa trên ID/phiên bản/thông tin nghiệp vụ.

### Transaction và nhiều bảng

Giả sử một ghi chú có các thẻ tag trong một bảng khác. Đọc một entity và danh sách tag có thể cần truy vấn nhiều bảng. Với DAO có kết quả quan hệ, `@Transaction` có thể cần thiết để dữ liệu được đọc từ một snapshot nhất quán.

Một ví dụ biểu diễn:

```kotlin
data class NoteWithTags(
    @Embedded val note: NoteEntity,
    @Relation(
        parentColumn = "noteId",
        entityColumn = "noteOwnerId"
    )
    val tags: List<TagEntity>
)
```

Đây là ví dụ **ý tưởng cấu trúc**: để dùng thật cần định nghĩa `TagEntity`, các import Room và khóa quan hệ gồm accountId theo cách bảo đảm không ghép nhầm dữ liệu hai tài khoản. Đừng copy ví dụ này như một DAO hoàn chỉnh.

Trong một mô hình khóa tổng hợp, quan hệ cần thiết kế khóa ngoại và join phù hợp với **cả accountId lẫn noteId**. Không dùng một cột noteId chung làm quan hệ nếu cùng ID tồn tại ở nhiều tài khoản.

### Vì sao transaction đáng quan tâm?

Nếu một sự kiện ghi sửa nhiều bảng trong các thao tác độc lập, UI có thể nhìn thấy một trạng thái giữa chừng. Khi chúng thuộc **một thay đổi nghiệp vụ nguyên tử**, nên ghi trong transaction:

```kotlin
database.withTransaction {
    // Ví dụ: cập nhật bản ghi note và các tag liên quan.
    // Chỉ commit khi toàn bộ thao tác nghiệp vụ hợp lệ.
}
```

Cần import `androidx.room.withTransaction` và triển khai các DAO ghi bên trong; ví dụ trên chỉ minh họa ranh giới transaction.

### Không phải mọi trường hợp đều cần @Transaction

Truy vấn đơn bảng như `observeActiveNotes` thường đủ để Room cung cấp kết quả nhất quán của một câu SQL. `@Transaction` đặc biệt có giá trị khi DAO phải thực hiện nhiều truy vấn liên quan để tạo kết quả hoặc khi cần nguyên tử một thao tác ghi nhiều bảng.

## 17. Lifecycle: dừng collector UI, không dừng nguồn dữ liệu bền vững

Trong Navigation Compose, một ViewModel có thể sống khi destination vẫn nằm trong back stack. Nhưng composable có thể dừng thu Flow khi màn hình không đạt trạng thái lifecycle thích hợp.

`collectAsStateWithLifecycle()` giải quyết phần UI collector; `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...))` điều chỉnh phần subscription upstream trong ViewModel.

| Sự kiện | Collector ở Compose | ViewModel / StateFlow | Room/WorkManager |
| --- | --- | --- | --- |
| Recomposition | Tiếp tục theo lifecycle, không tự launch collector mới | Cùng instance/state | Không đổi |
| Đưa màn hình sang nền | Có thể ngừng collect khi lifecycle dưới ngưỡng | Vẫn tồn tại nếu owner còn | Room giữ dữ liệu; Worker hoạt động theo lịch |
| Quay lại màn hình | Thu lại state hiện hành | StateFlow phát giá trị mới nhất và có thể khởi động lại upstream | Truy vấn lại theo cơ chế Room khi collect |
| Pop destination vĩnh viễn | UI collector bị dọn | ViewModel theo entry bị dọn | Dữ liệu Room đã ghi vẫn còn |
| Xoay thiết bị | Composition/View được tạo lại theo trường hợp | ViewModel thường còn theo owner được giữ qua cấu hình | Database còn |
| Hệ thống kết thúc tiến trình | Object cũ không còn | StateFlow object cũ không còn | Dữ liệu đã commit trên đĩa còn; work bền được quản lý riêng |

### Với Fragment XML thì sao?

Trong màn XML dùng Fragment, thu Room/StateFlow từ ViewModel bằng:

```kotlin
val owner = viewLifecycleOwner

owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

Đặt trong `onViewCreated()` khi `viewLifecycleOwner` đã tồn tại. Collector gắn với **View** của Fragment, không phải instance Fragment có thể tồn tại lâu hơn view.

Trong Compose, đoạn tương đương là `collectAsStateWithLifecycle()`, không cần chèn một `repeatOnLifecycle` thủ công vào thân composable.

### Không dùng Flow để giữ worker sống

Nếu một Worker đang đồng bộ, nó không phải đợi màn hình đang collect Flow. WorkManager thực hiện công việc nền theo ràng buộc; khi ghi kết quả vào Room, truy vấn UI sẽ phản ánh dữ liệu mới lúc collector hoạt động.

## 18. Offline-first: Flow Room kết hợp WorkManager

Một luồng offline-first phù hợp:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose
    participant VM as ViewModel
    participant R as Repository
    participant DB as Room
    participant W as WorkManager
    participant API as Server

    U->>UI: Sửa tiêu đề ghi chú 42
    UI->>VM: saveNote(...)
    VM->>R: Lưu local
    R->>DB: UPSERT pendingSync=true
    DB-->>UI: DAO Flow phát danh sách mới
    UI-->>U: Đã lưu trên thiết bị, chờ đồng bộ
    R->>W: Lên lịch đồng bộ theo chính sách
    W->>DB: Đọc pending của đúng tài khoản
    W->>API: Gửi thay đổi khi có mạng
    API-->>W: Thành công / revision mới
    W->>DB: Cập nhật metadata, pendingSync=false
    DB-->>UI: DAO Flow phát thay đổi
    UI-->>U: Trạng thái đã đồng bộ
```

### Khi backend trả 503, Room Flow vẫn hoạt động

Nếu máy chủ tạm ngừng:

- Ghi chú 42 trong Room **không biến mất**.
- `pendingSync` vẫn phải phản ánh rằng thay đổi chưa được server xác nhận.
- WorkManager chọn retry/backoff theo quy tắc phù hợp; không xóa pending khi chưa đồng bộ.
- UI vẫn đọc Room và hiển thị nội dung cục bộ, cùng cảnh báo mạng nếu cần.

Lỗi API mạng không nên bị ném thẳng vào Flow của truy vấn Room rồi làm toàn danh sách thành **Error**. Tốt hơn, Repository cung cấp **dữ liệu local** và **trạng thái refresh/sync** riêng để ViewModel kết hợp cho UI.

### Khi backend trả xung đột 409/412

Giả sử người dùng offline sửa title, nhưng server đã có revision mới. Worker phát hiện conflict:

1. Giữ bản sửa cục bộ.
2. Ghi trạng thái xung đột trong Room theo schema nghiệp vụ.
3. Không tự xóa `pendingSync` hoặc ghi đè note cục bộ.
4. ViewModel quan sát Room và báo cần giải quyết xung đột.

Trong bài này Entity chưa có trường conflict; phần xử lý conflict là **phần mở rộng kiến trúc**, không giả định đã được mã hóa trong các snippet trước.

### Tránh lên lịch WorkManager bên trong Flow collector

Không viết:

```kotlin
dao.observeActiveNotes("A").collect { notes ->
    // Sai nếu không có chính sách:
    // enqueueSyncWork()  // mỗi emission đều lên lịch một job mới
}
```

Mỗi lần collector chạy lại STARTED hoặc bảng bị invalidated có thể enqueue nhiều lần. Tác vụ đồng bộ nên được lên lịch ở **đường ghi nghiệp vụ** hoặc bộ điều phối riêng, có unique work/idempotency theo tài khoản khi phù hợp.

## 19. Loading, Empty, Content và Error: đừng biến lỗi refresh thành Empty

Quan sát Room không tự giải quyết mọi trạng thái UI.

| Tình huống | Dữ liệu Room | Trạng thái UI hợp lý |
| --- | --- | --- |
| Mới mở màn, chưa có emission | Chưa biết | Loading hoặc màn hình skeleton |
| Room phát list rỗng | 0 ghi chú local | Empty local; nếu chưa từng sync, có thể kèm nhãn “Chưa tải từ server” |
| Room phát ba ghi chú | 3 ghi chú | Content |
| Room phát ba ghi chú, API refresh lỗi | 3 ghi chú | Content + warning/thử lại |
| Room phát rỗng, server trả 200 với list rỗng và sync đã xác nhận | 0 ghi chú | Empty được xác nhận |
| DAO truy vấn lỗi | Không biết kết quả mới | Error đọc local; xử lý trạng thái cũ theo thiết kế |
| WorkManager đang gửi pending | Room có bản ghi pending | Content + “Chờ đồng bộ” |
| Tài khoản bị đổi A → B | Cache thuộc A không được phép hiển thị cho B | Reset/scope nguồn theo account B trước khi render |

**Không đồng nhất “Room rỗng” với “server chắc chắn không có ghi chú”.** Một ứng dụng mới cài chưa sync có thể có Room rỗng. Nếu cần phân biệt, lưu metadata như `lastSuccessfulSyncMillis` hoặc `hasCompletedInitialSync` trong một nguồn bền vững đáng tin.

### Làm mới mạng là một luồng khác

Có thể mô hình hóa:

```kotlin
data class NotesScreenModel(
    val notes: List<NoteSummary>,
    val hasLoadedLocal: Boolean,
    val isRefreshing: Boolean,
    val refreshError: String?
)
```

`notes` đến từ Room Flow, trong khi `isRefreshing` và `refreshError` đến từ cơ chế đồng bộ/Repository. Không tạo bản ghi giả “không có ghi chú” chỉ vì API trả lỗi.

## 20. Các lỗi phổ biến khi quan sát Room Flow

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng `suspend getNotesOnce()` để cập nhật màn danh sách | UI cũ sau khi Room thay đổi | DAO trả `Flow<List<...>>`, thu theo lifecycle |
| Mỗi lần quay lại màn hình gọi `fetchAllFromNetwork()` dù Room đã quan sát | Mạng bị gọi thừa, UI giật | Phân biệt làm mới server với dữ liệu local reactive |
| Gọi `first()` rồi kỳ vọng tự cập nhật | Chỉ nhận một snapshot | Collect Flow dài hạn khi cần |
| Thu Flow trong thân composable mà không quản lý lifecycle | Tạo tác vụ không đúng vòng đời | Dùng `collectAsStateWithLifecycle()` |
| Hiểu mỗi emission là một lệnh UPDATE | Đếm sai sự kiện, xử lý lặp side effect | Dùng event log/queue nghiệp vụ riêng |
| Dùng `distinctUntilChanged()` và tin rằng SQL sẽ không chạy lại | Hiểu sai hiệu năng | Profiling/index/projection, operator chỉ lọc output |
| Truy vấn `Flow<NoteEntity>` cho note có thể không tồn tại | Lỗi hoặc thiếu nhánh not-found | Dùng `Flow<NoteEntity?>` |
| Không dùng `ORDER BY` | Danh sách đổi thứ tự khó đoán | Quy định sort và tie-breaker |
| Dùng list mutable rồi sửa trực tiếp | Adapter/Compose không phát hiện thay đổi đúng | Mapping thành danh sách/model bất biến |
| Đưa DB instance vào composable mỗi lần dựng | Tốn tài nguyên, khó đóng/migrate | Tạo và inject theo app scope |
| Bắt lỗi Room bằng “Không có Internet” | Sai nguyên nhân | Phân loại lỗi local và remote |
| API 503 làm xóa cache Room | Mất trải nghiệm offline | Giữ dữ liệu local, tách lỗi refresh |
| Đổi account nhưng không thay truy vấn | Lộ cache giữa tài khoản | DAO lọc account, reset scope ViewModel |
| Upsert remote ghi đè bản local đang pending | Mất sửa đổi ngoại tuyến | Thiết kế merge/conflict và transaction |
| Dùng Flow collect để enqueue WorkManager | Job bị lập lại sau mỗi emission | Enqueue từ hành động ghi/điều phối có unique work |
| Dùng Room query như audit log | Bỏ sót những thay đổi trung gian | Lưu event riêng nếu cần lịch sử chính xác |
| Bỏ qua kiểm thử khi View bị tạo lại | Collector trùng hoặc cập nhật View cũ | Test lifecycle và định danh state |

## 21. Kiểm thử DAO với Room in-memory database

Để xác minh **Flow thật sự phát lại sau khi bảng thay đổi**, nên có test dùng Room thật trong Android instrumentation, không chỉ fake Flow tự phát giá trị.

Một test có thể sử dụng:

- **Room in-memory database** để cô lập dữ liệu.
- **AndroidJUnit4** và `ApplicationProvider` để tạo context test.
- **Turbine** (`app.cash.turbine`) hoặc công cụ thu Flow có timeout để kiểm tra emission.
- `runBlocking` trong test ngắn; test phức tạp có thể cần coroutine-test dispatcher/test scheduler tương ứng.

Ví dụ test nền tảng:

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import app.cash.turbine.test
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoFlowTest {

    private lateinit var database: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()

        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        dao = database.noteDao()
    }

    @After
    fun tearDown() {
        database.close()
    }

    @Test
    fun queryReemitsAfterInsertAndArchive() = runBlocking {
        dao.observeActiveNotes("A")
            .distinctUntilChanged()
            .test {
                // Khi chưa có bản ghi, snapshot là danh sách rỗng.
                assertTrue(awaitItem().isEmpty())

                dao.upsert(
                    NoteEntity(
                        accountId = "A",
                        noteId = 42L,
                        title = "Ôn Kotlin",
                        body = "Room Flow",
                        updatedAtMillis = 1_000L
                    )
                )

                val afterInsert = awaitItem()
                assertEquals(42L, afterInsert.single().noteId)

                val affected = dao.archive(
                    accountId = "A",
                    noteId = 42L,
                    timeMillis = 2_000L
                )

                assertEquals(1, affected)
                assertTrue(awaitItem().isEmpty())

                cancelAndIgnoreRemainingEvents()
            }
    }
}
```

**Những điều test đã xác minh:**

1. Khi bắt đầu collect trên database rỗng, truy vấn phát `emptyList()`.
2. Khi `upsert` thêm ghi chú A/42, Flow phát kết quả có bản ghi.
3. Khi `archive` đặt `isArchived=1`, kết quả `WHERE isArchived=0` trở lại rỗng.
4. Collector vẫn là **một subscription** trong suốt chuỗi thao tác, không gọi lại `observeActiveNotes()` theo cách thủ công sau mỗi lệnh ghi.

**Thư viện cần có:** dependency Room/KSP thích hợp trong project; với test, thêm `androidTestImplementation` cho AndroidX Test và `app.cash.turbine:turbine` phiên bản tương thích. Test này dùng Room thật trên Android, không phải một plain JVM test thiếu Android runtime.

### Test khóa tài khoản

Với cùng `noteId = 42`, tạo hai bản ghi khác `accountId`:

```kotlin
@Test
fun queryDoesNotMixAccounts() = runBlocking {
    dao.upsert(
        NoteEntity(
            accountId = "A",
            noteId = 42L,
            title = "Ghi chú A",
            body = "",
            updatedAtMillis = 2_000L
        )
    )

    dao.upsert(
        NoteEntity(
            accountId = "B",
            noteId = 42L,
            title = "Ghi chú B",
            body = "",
            updatedAtMillis = 3_000L
        )
    )

    val visibleToA =
        dao.observeActiveNotes("A").first()

    val visibleToB =
        dao.observeActiveNotes("B").first()

    assertEquals("Ghi chú A", visibleToA.single().title)
    assertEquals("Ghi chú B", visibleToB.single().title)
}
```

Đoạn test thứ hai nằm trong cùng class trên và cần import `kotlinx.coroutines.flow.first`. Nó xác minh **lọc theo accountId và composite key**; không thay thế test backend về quyền truy cập.

### Vì sao không test chỉ bằng fake Repository?

Fake Repository rất hữu ích để kiểm tra ViewModel có mapping Loading/Content/Empty đúng không. Nhưng fake Flow tự phát dữ liệu **không chứng minh** annotation `@Query` đúng, SQL lọc đúng, trigger invalidation hoạt động hoặc Room phát lại sau `@Upsert`. Cần cả **DAO integration test** lẫn **ViewModel unit test** ở các tầng phù hợp.

## 22. Những kiểm thử bổ sung nên có

| Tình huống | Kỳ vọng |
| --- | --- |
| Database rỗng lúc đầu | `Flow<List<...>>` phát danh sách rỗng; UI phân biệt Loading và Empty |
| Thêm note A/42 | Query account A nhận A/42 |
| Sửa title A/42 | Emission tiếp theo có title mới |
| Archive A/42 | Truy vấn active không còn A/42 |
| Cập nhật pendingSync A/42 | Badge `observePendingCount("A")` đổi phù hợp |
| Thêm note B/42 | Query account A không xuất hiện dữ liệu B |
| Cùng updatedAt cho hai note | Tie-breaker `noteId DESC` cho thứ tự ổn định |
| Hai collector cùng observe một query | Cả hai có thể thấy giá trị mới; không phụ thuộc thứ tự bắt đầu |
| Collector dừng khi view không STARTED | Không cập nhật UI đang ẩn; khi quay lại thấy state gần nhất |
| WorkManager ghi về Room | Màn danh sách hiển thị dữ liệu/trạng thái đã đồng bộ |
| API lỗi 503 khi Room có ba note | Vẫn hiển thị ba note với cảnh báo mạng |
| Lỗi khi truy vấn Room | State Error hợp lệ, không hiển thị Empty giả |
| Tài khoản A → B | Không hiện dữ liệu A trong UI B |
| Ghi nhiều bảng trong một transaction | Không phơi bày trạng thái dữ liệu giữa chừng |
| Ghi chú bị xóa khi detail đang mở | `Flow<NoteEntity?>` báo null; UI chuyển NotFound |

### Kiểm thử StateFlow ở ViewModel

Với `SharingStarted.WhileSubscribed`, upstream thường chỉ bắt đầu khi có collector của ViewModel state. Trong unit test, cần tạo collector hoặc điều chỉnh cơ chế chia sẻ một cách có chủ đích.

Ví dụ kiểm tra logic sau khi Repository giả phát giá trị:

```kotlin
class FakeNotesRepository : NotesRepository {
    private val notesSource =
        MutableStateFlow<List<NoteSummary>>(emptyList())

    override fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteSummary>> = notesSource

    fun emitNotes(items: List<NoteSummary>) {
        notesSource.value = items
    }

    override suspend fun saveLocalNote(note: NoteEntity) = Unit

    override suspend fun archive(
        accountId: String,
        noteId: Long,
        timeMillis: Long
    ): Boolean = true
}
```

Trong bài test ViewModel, dùng dispatcher thử nghiệm đã cấu hình cho `Dispatchers.Main`, bật collector rồi phát một danh sách mới qua `emitNotes()`, kiểm tra UI state chuyển sang `Content`. Không dùng `Thread.sleep()` làm cách đồng bộ mặc định.

**Lưu ý:** fake ở đây chỉ phù hợp kiểm tra mapping state; nó không tự lọc tài khoản như Room Repository thật. Hãy test lọc tài khoản tại DAO integration test hoặc tạo fake có behavior lọc đúng cho các test liên quan.

## 23. Bài thực hành: truy vấn sổ tay với Flow

Xét ứng dụng sổ tay có dữ liệu Room ban đầu (mỗi dòng là một entity độc lập):

| accountId | noteId | title | updatedAtMillis | isArchived | pendingSync |
| --- | ---: | --- | ---: | --- | --- |
| A | 42 | Ôn Kotlin | 3.000 | false | false |
| A | 17 | Học Compose | 2.000 | false | true |
| A | 8 | Room cũ | 1.000 | true | false |
| B | 42 | Ghi chú B | 4.000 | false | false |

DAO đang thu:

```kotlin
dao.observeActiveNotes("A")
```

Với SQL:

```sql
SELECT * FROM notes
WHERE accountId = 'A' AND isArchived = 0
ORDER BY updatedAtMillis DESC, noteId DESC;
```

**Lưu ý:** câu SQL trong bài tập viết literal `'A'` để dễ đọc; code DAO thật dùng **tham số bind `:accountId`**, không nối chuỗi SQL từ input.

Các tình huống **A–G được xét độc lập từ bảng ban đầu**, không cộng dồn thay đổi của câu trước.

### Câu A — giá trị đầu tiên

Collector đầu tiên nhận những note ID nào và theo thứ tự nào? Có nhận note B/42 hoặc A/8 không? Vì sao?

### Câu B — cập nhật tiêu đề

Repository sửa A/17 thành title **“Học Compose và Flow”**, timestamp **5.000**, rồi commit. Kết quả truy vấn có thể phát ra theo thứ tự nào? Màn hình có cần gọi `getActiveNotesOnce()` để làm mới không?

### Câu C — lưu trữ

Repository archive A/42, đặt `isArchived = true`. Snapshot sau cập nhật còn những note nào? Bản ghi A/42 có bị xóa vật lý không?

### Câu D — thay đổi tài khoản khác

Worker sửa title của B/42 nhưng không sửa bất kỳ bản ghi A nào. Vì sao truy vấn A có thể được tính lại? Có bắt buộc UI phải nhận một danh sách khác không?

### Câu E — trạng thái đồng bộ

Worker xác nhận đồng bộ thành công A/17 và cập nhật `pendingSync = false`. Badge `observePendingCount("A")` có thể chuyển từ số nào sang số nào? Tại sao Room Flow quan sát badge phù hợp hơn polling theo giây?

### Câu F — lỗi mạng

Room đang có hai note A hoạt động, nhưng API GET đồng bộ trả 503. UI nên hiển thị Empty hay Content? Có cần hủy Room Flow khi server mất mạng không?

### Câu G — truy vấn một note

Màn chi tiết đang thu `dao.observeNote("A", 42L)`. Một thao tác DELETE xóa bản ghi A/42 khỏi Room. Giá trị mới nên được UI xử lý như thế nào?

### Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **[42, 17]**: lọc account A, bỏ A/8 vì đã archived, không nhận B/42 vì khác account. |
| **B** | **[17, 42]** vì timestamp A/17 mới hơn. DAO Flow có thể phát lại sau commit, không cần gọi truy vấn một lần từ UI. |
| **C** | **[17]** vì A/42 không còn thỏa điều kiện `isArchived=0`. Bản ghi vẫn tồn tại vật lý nếu chỉ update cờ archive. |
| **D** | Room theo dõi invalidation của **bảng notes**, nên có thể re-query dù chỉ thay dòng B. Kết quả A có thể vẫn giống trước; `distinctUntilChanged()` có thể lọc emission bằng nhau. |
| **E** | Từ **1 xuống 0** vì chỉ A/17 có pendingSync=true trong dữ liệu ban đầu. Badge nhận trạng thái khi Room đổi thay vì phải hỏi lại mỗi giây. |
| **F** | **Content** với hai note A đang có và cảnh báo lỗi refresh; không xóa Room cache chỉ vì server 503. Room Flow vẫn hữu ích khi offline. |
| **G** | `Flow<NoteEntity?>` có thể phát **null**. UI cần chuyển sang NotFound hoặc thông điệp “Ghi chú không còn tồn tại”, không crash vì truy cập field trên null. |

### Bài tập coding

Hãy viết ba đoạn:

**1. DAO**: truy vấn số ghi chú A còn chờ đồng bộ dưới dạng `Flow<Int>`.

**2. Repository**: chuyển `Flow<List<NoteEntity>>` thành `Flow<List<NoteSummary>>` và bỏ emission bằng nhau.

**3. Compose**: thu `StateFlow<NotesListUiState>` theo lifecycle, hiển thị LazyColumn với key ổn định.

Có thể tự đối chiếu với các mẫu đầy đủ ở mục 5, 8 và 10 trước khi xem lời giải tối giản dưới đây.

### Lời giải tham khảo

**1. DAO:**

```kotlin
@Query(
    """
    SELECT COUNT(*) FROM notes
    WHERE accountId = :accountId AND pendingSync = 1
    """
)
fun observePendingCount(accountId: String): Flow<Int>
```

**2. Repository:**

```kotlin
override fun observeActiveNotes(
    accountId: String
): Flow<List<NoteSummary>> =
    dao.observeActiveNotes(accountId)
        .map { rows ->
            rows.map { row ->
                NoteSummary(
                    id = row.noteId,
                    title = row.title,
                    updatedAtMillis = row.updatedAtMillis,
                    pendingSync = row.pendingSync
                )
            }
        }
        .distinctUntilChanged()
```

**3. Compose:**

```kotlin
@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onOpenNote: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesListScreen(
        state = state,
        onOpenNote = onOpenNote
    )
}
```

### Bài tập nâng cao

Thêm trường `lastSuccessfulSyncMillis` trong một bảng metadata để phân biệt Room rỗng vì **chưa từng đồng bộ** và Room rỗng vì server xác nhận không có ghi chú. Kết hợp Flow của bảng metadata với Flow danh sách để phát UI state chính xác.

Sau đó kiểm thử:

1. Khởi động lần đầu offline khi Room chưa có ghi chú.
2. Server trả danh sách rỗng thành công, cập nhật metadata đã sync.
3. Người dùng thêm ghi chú offline: Room Flow phát Content, pendingCount tăng.
4. WorkManager đồng bộ thành công: pendingCount giảm và UI không bị làm mới trắng màn hình.
5. Người dùng chuyển A → B: mọi dữ liệu hiển thị và badge được scope theo B, không còn A.

## 24. Checklist triển khai trước khi chuyển sang bước kiểm thử

- [ ] Entity có primary key đúng và không trộn dữ liệu nhiều tài khoản.
- [ ] DAO trả `Flow<List<Entity>>` cho truy vấn danh sách cần theo dõi.
- [ ] DAO trả `Flow<Entity?>` nếu bản ghi có thể không tồn tại.
- [ ] Truy vấn có `WHERE` và `ORDER BY` phản ánh đúng nghiệp vụ, có tie-breaker khi cần.
- [ ] Có `suspend` cho lệnh ghi/đọc một lần, không dùng polling thủ công cho UI.
- [ ] Repository chuyển Entity sang model giao diện và không làm rò rỉ DAO vào composable.
- [ ] ViewModel chia sẻ luồng bằng `stateIn` với scope và SharingStarted có chủ đích.
- [ ] Compose dùng `collectAsStateWithLifecycle()`, không collect trực tiếp trong phần thân composable.
- [ ] UI phân biệt Loading, Empty, Content, lỗi local và lỗi refresh server.
- [ ] `LazyColumn` có item key ổn định theo bản ghi.
- [ ] Dữ liệu đã commit trong Room vẫn hiển thị khi không có mạng.
- [ ] WorkManager cập nhật Room theo tài khoản; không enqueue work từ mỗi emission.
- [ ] Có chính sách merge/conflict để tránh ghi đè bản sửa chưa đồng bộ.
- [ ] Kiểm thử DAO thật với in-memory database, cả upsert và archive.
- [ ] Kiểm thử không hiển thị dữ liệu của tài khoản khác.
- [ ] Kiểm thử lifecycle, ViewModel state, thay đổi thứ tự và kết quả rỗng.
- [ ] Không coi Flow emission là log đầy đủ của mọi thao tác ghi.

## 25. Ghi nhớ

- **Room hỗ trợ truy vấn quan sát bằng Kotlin Flow**; khi bảng liên quan thay đổi, Room có thể chạy lại SQL và phát snapshot kết quả mới.
- **Flow<List<NoteEntity>>** thích hợp cho danh sách; **Flow<NoteEntity?>** thích hợp cho chi tiết có thể bị xóa; **suspend fun** thích hợp cho truy vấn một lần và lệnh ghi.
- **Invalidation ở mức bảng** không đồng nghĩa mỗi lần ghi tạo một emission hoặc query result chắc chắn đổi. `distinctUntilChanged()` có thể lọc kết quả bằng nhau, không ngăn SQL chạy lại.
- Tầng dữ liệu nên đi **Room DAO → Repository → ViewModel StateFlow → Compose**. Composable thu bằng **collectAsStateWithLifecycle** và render trạng thái có nghĩa.
- **Room là nguồn dữ liệu cục bộ bền vững**, không phụ thuộc việc một màn hình còn hoạt động; **WorkManager** có thể cập nhật bảng để UI nhận dữ liệu mới.
- **Lỗi server không được xóa cache Room** hoặc bị coi là danh sách Empty. Tách UI content khỏi refresh/sync error.
- **Định danh tài khoản và khóa ghi chú** phải được kiểm soát; không được hiển thị dữ liệu của A khi người dùng đã chuyển sang B.
- **Đo và kiểm thử**: DAO query thật trong in-memory database, sắp xếp, filter, trạng thái rỗng, lifecycle và nhận dữ liệu sau thay đổi.
- Flow là cơ chế quan sát **trạng thái hiện tại**, không phải lịch sử bất biến của từng lệnh ghi.

### Tài liệu tham khảo chính thức

- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): DAO, observable queries, Flow và các phương thức truy vấn.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): entity, database, migration và cách dùng Room.
- [Android Developers — Kotlin Flows on Android](https://developer.android.com/kotlin/flow): nguyên lý Flow và xử lý dữ liệu bất đồng bộ.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): stateIn, SharedFlow và StateFlow.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): Repository/ViewModel/UI state.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quan sát state trong Compose.
- [Android Developers — Lists and grids](https://developer.android.com/develop/ui/compose/lists): LazyColumn, key và hiển thị danh sách.
- [Android Developers — Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): thu Flow theo vòng đời.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc đồng bộ nền.
