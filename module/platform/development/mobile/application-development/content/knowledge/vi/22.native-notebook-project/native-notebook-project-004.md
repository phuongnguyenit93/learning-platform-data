# Lưu bản nháp vào Room và SwiftData rồi mở lại sau khi tiến trình đã kết thúc

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xây dựng một **sổ tay native trên Android và iOS** cho phép tạo, sửa, lưu, đóng rồi mở lại ghi chú.
- Phân biệt **state tạm của giao diện**, **ghi chú đã commit trong cơ sở dữ liệu** và **trạng thái điều hướng có thể khôi phục**.
- Lưu ghi chú trong **Room/SQLite trên Android** và **SwiftData trên iOS** bằng API phù hợp, không chỉ dựa vào bộ nhớ của Activity, ViewModel, SwiftUI View hay scene.
- Dùng **ID ổn định** để mở lại cùng một ghi chú sau khi app bị hệ điều hành kết thúc tiến trình.
- Thiết kế trải nghiệm **Dirty → Saving → Saved / SaveFailed**, với mốc “Đã lưu” chỉ xuất hiện sau khi thao tác ghi bền vững thành công.
- Xử lý tạo ghi chú trùng, revision cũ, lưu chồng lấn, lỗi đĩa, vòng đời ứng dụng, background/force-quit và migration.
- Kiểm chứng bằng **kiểm thử database có tệp thật và thử nghiệm kết thúc tiến trình**, phân biệt với xoay màn hình hay chỉ đóng view.

## 1. Đề bài thực hành: sổ tay dùng được sau khi app bị kết thúc

Ta xây một ứng dụng tên **Native Notebook**. Nó phục vụ học phần phát triển ứng dụng Android/iOS bằng SDK gốc. Mặc dù bài tập không cần đăng nhập, cách tổ chức dữ liệu sẽ có thể mở rộng cho ghi chú ngoại tuyến, tác vụ nền, đồng bộ và quyền truy cập trong những sản phẩm thật.

### 1.1. Tiêu chí sản phẩm

Người dùng:

1. Mở ứng dụng, thấy danh sách ghi chú đã lưu.
2. Chọn **Tạo ghi chú**; ứng dụng cấp một ID ổn định.
3. Nhập tiêu đề và nội dung nhiều dòng.
4. Bấm **Lưu**; khi ghi thành công, ứng dụng hiển thị **“Đã lưu trên thiết bị”**.
5. Rời màn hình, thoát app hoặc để hệ điều hành kết thúc process.
6. Mở lại app, chọn ghi chú theo ID trong danh sách.
7. Thấy đúng tiêu đề và nội dung **đã được commit**.
8. Khi thay đổi nhưng chưa lưu, ứng dụng không nói rằng dữ liệu mới đã bền vững.

Ví dụ:

~~~text
noteId:            2b8d884a-6a39-4fbb-89ac-1f18cc2dc086
title:             Kiểm tra thiết bị EQ-204
body:              Đã kiểm tra ổ trục. Cần đo độ rung.
localRevision:     3
createdAt:         thời điểm tạo
updatedAt:         thời điểm lần lưu cuối
saveState:         Saved (UI, không phải cột bắt buộc)
~~~

**Dữ kiện trên là dữ liệu ví dụ độc lập cho bài học.** UUID chỉ làm định danh ổn định của ghi chú; không phải token xác thực hay một bảo đảm phân quyền.

### 1.2. Điều kiện nghiệm thu quan trọng

| Tình huống | Kết quả đúng |
| --- | --- |
| Lưu thành công rồi đóng editor | Ghi chú đọc lại được từ database |
| Lưu thành công rồi process bị kill | Mở lại đọc được nội dung đã commit |
| Sửa thêm nhưng chưa lưu rồi process bị kill | Không được nói nội dung sửa mới đã lưu; giá trị cuối cùng đã commit vẫn có |
| Đang lưu thì app bị kill | Kết quả theo commit thực tế; khi mở lại đọc database để xác định |
| Database ghi thất bại | UI báo lỗi, không hiển thị Saved |
| Hai nơi cùng sửa revision cũ | Phát hiện conflict hoặc áp chính sách merge rõ, không overwrite mù |
| App nâng version schema | Ghi chú cũ không bị xóa vì thiếu migration |

### 1.3. “Kết thúc tiến trình” không có nghĩa “xóa dữ liệu”

- **Android Activity recreation**: Activity có thể bị tạo lại do cấu hình; ViewModel có thể tồn tại hoặc được tái tạo tùy tình huống. Đây **không phải** bài test process death đầy đủ.
- **Android process death**: hệ điều hành dừng process, các biến RAM/Job biến mất; dữ liệu database đã commit vẫn nằm ở app storage theo hợp đồng.
- **iOS scene/view lifecycle**: SwiftUI View có thể được dựng lại nhiều lần; @State không thay thế kho ghi chú đã commit.
- **iOS app termination**: app process kết thúc; khi người dùng mở lại, một tiến trình mới đọc persistent store.
- **Force-stop/force-quit** có những hậu quả riêng đối với **công việc nền**, nhưng không đồng nghĩa dữ liệu cục bộ bị xóa.
- **Clear storage, uninstall, reset simulator, destructive migration hoặc restore** là những thao tác khác hẳn; chúng có thể làm dữ liệu biến mất. Không dùng chúng làm cách kiểm thử “process death” khi muốn chứng minh độ bền.

**Luận điểm chính:** khi người dùng thấy “Đã lưu trên thiết bị”, nội dung cần đã vượt qua ranh giới **persistent commit**. `remember`, `@State` và các biến ViewModel/Observable chỉ quản lý trải nghiệm hiện tại; không tự thực hiện lời hứa này.

## 2. Kiến trúc của hai phiên bản native

~~~mermaid
flowchart LR
    subgraph ANDROID["Android"]
      AU["Compose UI"] --> AV["ViewModel"]
      AV --> AR["NoteRepository"]
      AR --> AD["Room DAO"]
      AD --> AS[("SQLite notebook.db")]
    end
    subgraph IOS["iOS"]
      IU["SwiftUI View"] --> IM["Editor state/coordinator"]
      IM --> IR["SwiftData note repository"]
      IR --> IC["ModelContext / ModelContainer"]
      IC --> IS[("Persistent store")]
    end
~~~

Hai cách triển khai có cú pháp khác nhau, nhưng dùng cùng các quy tắc:

1. **Một định danh ghi chú ổn định** làm đầu vào cho màn hình editor.
2. **Một nguồn dữ liệu bền vững** là nơi lưu nội dung được coi là Saved.
3. **Buffer đang gõ** riêng với dữ liệu đã commit; thay đổi buffer không tự được công bố là Saved.
4. Khi người dùng bấm Lưu, **chụp snapshot**, validate, ghi vào storage, chờ receipt.
5. Chỉ sau commit mới cập nhật trạng thái Saved cho **đúng snapshot**.
6. Sau process death, tạo lại repository/store, tìm ghi chú theo ID từ database, dựng lại UI.

### 2.1. Ba lớp trạng thái cần phân biệt

| Lớp | Android | iOS | Vòng đời |
| --- | --- | --- | --- |
| Raw editor input | Compose state hoặc StateFlow trong ViewModel | SwiftUI @State / observable editor model | Có thể mất khi process chết nếu chưa commit |
| Persisted note | Room Entity trong SQLite | SwiftData @Model trong persistent store | Tồn tại qua process death sau commit |
| Navigation identity | Route `notes/{noteId}` / SavedStateHandle | NavigationStack value với UUID hoặc mở từ list | Giúp tìm lại đúng object, không chứa toàn bộ body |

**Không đặt toàn bộ nội dung dài trong navigation route hay SavedStateHandle chỉ để “lưu nháp”.** Chúng có trách nhiệm khác, giới hạn kích thước và vòng đời khác.

### 2.2. Dòng sự kiện khi lưu

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Editor UI
    participant VM as Editor state owner
    participant R as Repository
    participant DB as Persistent database
    U->>UI: Sửa tiêu đề/nội dung
    UI->>VM: Update raw buffer, Dirty
    U->>UI: Bấm Lưu
    UI->>VM: SaveRequested
    VM->>VM: Chụp snapshot + editGeneration
    VM->>R: save(noteId, expectedRevision, snapshot)
    R->>DB: Transaction / context save
    DB-->>R: Commit OK hoặc lỗi
    R-->>VM: SavedReceipt(newRevision) hoặc Conflict/Error
    VM->>VM: Chỉ đánh dấu Saved cho snapshot đã commit
    VM-->>UI: Hiển thị trạng thái
    Note over UI,DB: Sau process death, app đọc lại DB bằng noteId
~~~

### 2.3. Không đồng nhất việc lưu với đồng bộ mạng

Trong bài này ghi chú được lưu **trên thiết bị**, không có API server. Nhãn **Đã lưu** chỉ có nghĩa local commit thành công. Nếu sau này thêm backup cloud hoặc đồng bộ đa thiết bị, cần một trạng thái **PendingSync/Synced** riêng cùng outbox/idempotency; không tự nâng nghĩa của Saved thành “đã có trên cloud”.

## 3. Mô hình dữ liệu của một ghi chú

Để đối chiếu hai nền tảng, ta thống nhất contract:

~~~text
Note
  id:             UUID (stable)
  title:          text, can be empty for untitled note
  body:           text, can be empty
  revision:       nonnegative integer, increments on successful edit commit
  createdAt:      timestamp
  updatedAt:      timestamp
~~~

| Trường | Mục đích | Quy tắc |
| --- | --- | --- |
| `id` | Tìm lại đúng ghi chú qua những lần mở app | Tạo một lần, không đổi mỗi lần save |
| `title` | Tên hiển thị | Có thể để trống; UI hiển thị “Chưa đặt tiêu đề” |
| `body` | Văn bản nhiều dòng | Không biến mọi lần gõ thành lệnh database nếu chưa thiết kế autosave |
| `revision` | Phát hiện snapshot cũ | Tăng khi một lần cập nhật được commit |
| `createdAt` | Thời điểm tạo | Không bị reset khi chỉnh sửa |
| `updatedAt` | Sắp xếp danh sách theo lần lưu | Cập nhật theo commit có ý nghĩa, không theo mỗi lần render |

### 3.1. Vì sao không dùng index của danh sách làm ID?

Danh sách có thể sắp lại khi một ghi chú được sửa. Nếu app dùng **vị trí hàng số 3** làm khóa điều hướng, sau khi ghi chú khác được thêm hoặc xóa, vị trí 3 có thể trỏ tới object khác.

Đúng hơn:

~~~text
List row -> note.id (stable)
Editor route -> note.id
Repository fetch -> note.id
~~~

### 3.2. Tạo ghi chú một lần, rồi sửa bằng ID hiện có

Một lỗi thường gặp là mỗi lần bấm **Lưu** lại tạo UUID mới:

~~~text
Save #1 -> Note A
Save #2 -> Note B
Save #3 -> Note C
~~~

Kết quả là ba ghi chú gần giống nhau, không phải ba revision của cùng một ghi chú. Cần:

- Sự kiện **Create** cấp ID và insert record **một lần**.
- Sự kiện **Edit/Save** cập nhật record **theo cùng ID**.
- Nếu người dùng nhấn Create/Save liên tiếp, có chính sách chống kích hoạt trùng hoặc local idempotency.

### 3.3. Cấu trúc trạng thái editor

~~~text
Loading
  -> Ready / Clean
      -> Dirty
          -> Saving(snapshotGeneration=N)
              -> Saved(revision=R, savedGeneration=N)
              -> Dirty (nếu có edit mới trong lúc chờ save)
              -> SaveFailed (giữ buffer)
              -> Conflict (bản ghi đã thay đổi ở nơi khác)
  -> Missing / LoadFailed
~~~

Với demo sổ tay đơn giản, người dùng chủ động nhấn Lưu nên dễ quan sát ranh giới commit hơn. Tự động lưu có thể bổ sung sau khi hiểu được snapshot generation, debounce và lifecycle.

## 4. Kế hoạch triển khai và kết quả cần quan sát

| Giai đoạn | Android | iOS | Kết quả kiểm chứng |
| --- | --- | --- | --- |
| Khởi tạo database | RoomDatabase + SQLite file | ModelContainer + persistent store | Cùng máy, mở lại vẫn có dữ liệu |
| Tạo ghi chú | DAO INSERT qua repository | ModelContext insert + save | Danh sách có ID mới |
| Sửa và lưu | DAO UPDATE có revision guard | Fetch @Model, cập nhật rồi explicit save | Nội dung đã commit, revision tăng |
| Quan sát danh sách | DAO Flow → ViewModel → Compose | SwiftData @Query → SwiftUI List | UI cập nhật khi dữ liệu commit |
| Mở lại | Truy vấn bằng noteId sau cold start | FetchDescriptor theo UUID sau cold start | Đúng nội dung và metadata |
| Test process death | Kết thúc process không clear app data | Terminate app process không xóa container | Đã lưu còn, chưa lưu không bị quảng cáo là còn |

Các đoạn code tiếp theo là **một mẫu học tập có thể ghép thành project**, với các điểm dependency injection/navigation được diễn giải rõ. Không nên hiểu những đoạn trích rời là một repository build được chỉ bằng paste tất cả vào cùng một file.

## 5. Android: chọn Room, cấu hình project và persistent database

Trên Android, **Room** tạo lớp truy cập dữ liệu trên nền **SQLite**. Ta dùng **Room 2.x API** (namespace `androidx.room`) cho ví dụ Kotlin, vì nó vẫn phổ biến trong nhiều dự án. Room 3.x có namespace `androidx.room3` và thay đổi ở transaction, driver, compiler; nếu project đang dùng Room 3 thì phải áp dụng migration API tương ứng, **không đổi import một cách máy móc**.

### 5.1. Dependencies cơ bản

Ví dụ `build.gradle.kts` mang tính cấu trúc:

~~~kotlin
plugins {
    // Android + Kotlin plugin của project.
    id("com.google.devtools.ksp")
}

dependencies {
    val roomVersion = "<room-2.x-compatible-version>"
    implementation("androidx.room:room-runtime:$roomVersion")
    implementation("androidx.room:room-ktx:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")

    // Các dependency Compose, lifecycle/ViewModel, coroutine
    // và navigation được khai báo theo version catalog của project.
}
~~~

**Không copy nguyên placeholder version vào build thật.** Cần chọn Room 2.x, Kotlin, KSP và AGP **tương thích nhau** theo tài liệu của project. Nếu dự án mới dùng Room 3.x, xác minh `room3-runtime`, SQLiteDriver, APIs mới và exported schema.

### 5.2. Định nghĩa entity ghi chú

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [Index(value = ["updated_at_ms"])]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val revision: Long,
    @ColumnInfo(name = "created_at_ms")
    val createdAtMs: Long,
    @ColumnInfo(name = "updated_at_ms")
    val updatedAtMs: Long
)
~~~

**Lưu ý:** timestamp là **epoch milliseconds** theo hợp đồng ví dụ, không phải ngày local dạng text. UUID lưu dạng chuỗi ổn định; Room không bắt buộc phải biết kiểu `UUID` nhờ converter khi ta chỉ lưu `String`.

### 5.3. Định nghĩa DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "ORDER BY updated_at_ms DESC, id DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :noteId LIMIT 1")
    suspend fun findById(noteId: String): NoteEntity?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        "UPDATE notes SET " +
        "title = :newTitle, " +
        "body = :newBody, " +
        "revision = revision + 1, " +
        "updated_at_ms = :updatedAtMs " +
        "WHERE id = :noteId AND revision = :expectedRevision"
    )
    suspend fun updateIfCurrent(
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        newBody: String,
        updatedAtMs: Long
    ): Int
}
~~~

DAO sử dụng **SQL bind parameters**, không nối input của người dùng vào câu SQL. Phương thức `updateIfCurrent` trả **số hàng thực sự được cập nhật**: thường là 1 nếu snapshot đúng revision, 0 nếu ghi chú đã bị xóa hoặc có revision khác.

**Vì sao `ABORT` thay vì `REPLACE`?** Nhấn Tạo ghi chú hai lần với cùng ID nên được xử lý bằng event/idempotency đúng nghĩa. `REPLACE` có thể mang semantics xóa rồi insert row khi conflict, làm mất revision và gây hệ quả tới quan hệ; không dùng nó chỉ để ẩn lỗi trùng ID.

### 5.4. RoomDatabase: lưu bằng file thật

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notes(): NoteDao
}
~~~

Tạo **named database** trong application scope:

~~~kotlin
import android.content.Context
import androidx.room.Room

fun createNotebookDatabase(context: Context): NotebookDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotebookDatabase::class.java,
        "notebook.db"
    ).build()
~~~

Tên `notebook.db` là tệp SQLite nằm trong vùng riêng của ứng dụng. Không dùng `Room.inMemoryDatabaseBuilder` cho dữ liệu người dùng nếu mục tiêu là **khôi phục sau process death**; in-memory DB sẽ mất khi process kết thúc.

**Không tạo database mới trong mỗi Composable hoặc Activity recreation**. Một provider/DI owner ở mức application cung cấp một instance phù hợp, repository và DAO được chia sẻ giữa các ViewModels.

### 5.5. Export schema và migration

Khi bật `exportSchema = true`, cần cấu hình Room compiler/schema export vào đường dẫn version control theo **Room/KSP version** đang dùng. Khi thêm cột, đổi index hoặc đổi bảng:

1. Tăng schema `version`.
2. Cung cấp migration hoặc auto-migration phù hợp.
3. Kiểm thử nâng cấp từ những bản đã phát hành.
4. Không dùng `fallbackToDestructiveMigration` cho ghi chú quan trọng chỉ vì thiếu migration.

Một lần app cập nhật phiên bản **không nên xóa ghi chú đã lưu**.

## 6. Android: repository là ranh giới nghiệp vụ của thao tác lưu

DAO biết SQL, nhưng **repository** quyết định thế nào là tạo mới, cập nhật, conflict và receipt.

### 6.1. Kết quả thao tác rõ kiểu

~~~kotlin
sealed interface NoteSaveResult {
    data class Saved(
        val noteId: String,
        val revision: Long
    ) : NoteSaveResult

    data object ConflictOrMissing : NoteSaveResult
}

data class NoteSnapshot(
    val id: String,
    val title: String,
    val body: String,
    val revision: Long
)
~~~

**ConflictOrMissing** có ý nghĩa cụ thể: `UPDATE ... WHERE id AND revision` tác động 0 hàng. Để UI phân biệt đã xóa với bị sửa ở nơi khác, có thể truy vấn lại bằng ID; đừng đoán dựa vào một exception không liên quan.

### 6.2. Tạo ghi chú lần đầu

~~~kotlin
import java.util.UUID

class NotebookRepository(
    private val dao: NoteDao
) {
    fun observeNotes() = dao.observeAll()

    suspend fun read(noteId: String): NoteEntity? =
        dao.findById(noteId)

    suspend fun createEmpty(nowMs: Long): NoteSnapshot {
        val noteId = UUID.randomUUID().toString()
        val note = NoteEntity(
            id = noteId,
            title = "",
            body = "",
            revision = 0L,
            createdAtMs = nowMs,
            updatedAtMs = nowMs
        )
        dao.insert(note)
        return NoteSnapshot(noteId, "", "", 0L)
    }

    suspend fun saveExisting(
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        newBody: String,
        nowMs: Long
    ): NoteSaveResult {
        require(expectedRevision >= 0L)
        val affected = dao.updateIfCurrent(
            noteId = noteId,
            expectedRevision = expectedRevision,
            newTitle = newTitle,
            newBody = newBody,
            updatedAtMs = nowMs
        )
        return if (affected == 1) {
            NoteSaveResult.Saved(
                noteId,
                expectedRevision + 1
            )
        } else {
            NoteSaveResult.ConflictOrMissing
        }
    }
}
~~~

Đoạn này là **một file Kotlin repository hoàn chỉnh về mặt trách nhiệm chính**, nhưng việc dựng ViewModel, DI và xử lý lỗi vẫn nằm ở các phần sau. Với `UUID.randomUUID()`, ID mới được cấp khi **Create**; khi người dùng bấm **Save**, `saveExisting` giữ nguyên ID.

### 6.3. Trường hợp user tạo mới và process chết ngay sau đó

Quy trình ở trên:

~~~text
Người dùng bấm Tạo ghi chú
  -> INSERT ghi chú rỗng
  -> commit thành công
  -> mở editor bằng noteId
~~~

Nếu app chết sau INSERT nhưng trước khi editor mở, một ghi chú rỗng vẫn nằm trong database; đó là **kết quả có thể dự đoán**. Khi mở lại sẽ thấy “Chưa đặt tiêu đề”.

Nếu sản phẩm không muốn lưu ghi chú rỗng, một thiết kế khác là giữ draft UI với **provisional note ID** rồi chỉ insert lần đầu khi người dùng bấm Lưu. Khi đó, màn hình mới chưa lưu **không có dữ liệu bền vững**; cần ghi rõ sự khác biệt trong UX và cơ chế điều hướng.

### 6.4. Lỗi khi insert/update

Thao tác ghi có thể ném lỗi do:

- Thiếu dung lượng hoặc lỗi I/O.
- Database bị khóa/không truy cập được.
- Ràng buộc dữ liệu hoặc lỗi schema.
- Transaction bị hủy.
- Migration bị thiếu hoặc không tương thích.

Repository không được **bắt mọi exception rồi trả Saved**. UI cần giữ buffer, hiển thị lỗi, cho thử lại hoặc xuất dữ liệu nếu sản phẩm hỗ trợ. **CancellationException** trong coroutine thường nên được ném tiếp để giữ semantics cancellation, không biến thành một lỗi người dùng bình thường.

### 6.5. Revision guard quan trọng ở đâu?

~~~text
Editor A đọc revision 3
Editor B đọc revision 3
A lưu -> UPDATE ... WHERE revision=3 -> 1 row, thành 4
B lưu -> UPDATE ... WHERE revision=3 -> 0 row
~~~

Nếu dùng `@Update` toàn bộ entity mà không xét revision, B có thể âm thầm ghi đè nội dung A. Conditional UPDATE giúp hiện ra **conflict cần giải quyết**.

Trong ví dụ này DB tạo revision mới bằng phép `revision + 1` trong một câu SQL và repository trả expectedRevision + 1 khi affected=1; không có khoảng trống giữa kiểm tra version và cập nhật.

## 7. Android: luồng danh sách và điều hướng bằng noteId

### 7.1. Room Flow trong danh sách

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class NoteListViewModel(
    repository: NotebookRepository
) : ViewModel() {
    val notes: StateFlow<List<NoteEntity>> =
        repository.observeNotes().stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            emptyList()
        )
}
~~~

Room `Flow` quan sát truy vấn, khi dữ liệu liên quan thay đổi nó có thể phát snapshot mới. Không hiểu Flow là **persistent queue của từng sự kiện**; nó không thay database và có thể được collect lại nhiều lần.

### 7.2. Compose list minh họa

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteListContent(
    viewModel: NoteListViewModel,
    onOpenNote: (String) -> Unit
) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()

    LazyColumn {
        items(notes, key = { it.id }) { note ->
            Column(
                modifier = Modifier.clickable {
                    onOpenNote(note.id)
                }
            ) {
                Text(
                    text = note.title.ifBlank {
                        "Chưa đặt tiêu đề"
                    }
                )
                Text(text = note.body.take(80))
            }
        }
    }
}
~~~

Ví dụ chỉ là **list content**. Một màn hình hoàn chỉnh còn cần nút Tạo ghi chú, trạng thái Loading/Error/Empty, accessibility và cơ chế DI. `emptyList()` làm initial value cho Flow không chứng minh database đã tải xong và thật sự rỗng.

### 7.3. Route chỉ cần ID

~~~text
List
  ├─ note A -> route "notes/{id_A}"
  ├─ note B -> route "notes/{id_B}"
  └─ note C -> route "notes/{id_C}"

Editor("notes/{id_B}")
  -> repository.read(id_B)
  -> hiển thị title/body/revision từ DB
~~~

Với Jetpack Navigation, route argument có thể được lưu/khôi phục qua `SavedStateHandle` theo contract; nhưng **luôn truy vấn database khi mở editor**, không dùng một bản NoteEntity dài nằm trong Bundle làm nguồn sự thật.

### 7.4. Back stack và cold start

Khi process bị kill, hệ điều hành có thể khôi phục task/navigation state trong một số tình huống, nhưng **không bảo đảm mọi trạng thái UI/back stack được giữ**. Tiêu chí tối thiểu và bền vững của demo là:

1. Mở app từ launcher.
2. Danh sách đọc từ database.
3. Chọn đúng note ID.
4. Editor đọc nội dung đã commit.

Đây là **khôi phục dữ liệu**, không đòi hệ điều hành phải mở lại chính xác vị trí con trỏ hoặc route trước khi process kết thúc.

## 8. Android: ViewModel quản lý Dirty, Saving, Saved

### 8.1. Vì sao không chỉ dùng Boolean isSaved?

Người dùng lưu snapshot A, rồi tiếp tục gõ snapshot B ngay khi repository đang commit A:

~~~text
t0: UI có title="A", editGeneration=4
t1: user nhấn Save -> gửi snapshot A / generation 4
t2: user thêm chữ -> raw UI="AB", editGeneration=5
t3: repository xác nhận snapshot A đã commit
~~~

Nếu ở t3 ViewModel chỉ đặt `isSaved=true`, UI nói sai rằng **AB đã lưu**. Đúng phải là:

~~~text
Database:  title="A" đã commit
UI raw:    title="AB" chưa commit
UI status: Dirty (vẫn có thay đổi chưa lưu)
~~~

### 8.2. Data class trạng thái editor

~~~kotlin
enum class EditorPhase {
    Loading, Clean, Dirty, Saving, Saved,
    SaveFailed, Conflict, Missing, LoadFailed
}

data class NoteEditorUiState(
    val noteId: String = "",
    val title: String = "",
    val body: String = "",
    val persistedRevision: Long = 0L,
    val editGeneration: Long = 0L,
    val savedGeneration: Long = 0L,
    val isSaving: Boolean = false,
    val phase: EditorPhase = EditorPhase.Loading,
    val message: String? = null
)
~~~

`persistedRevision` là revision mà editor đã đọc/được xác nhận bởi repository. `editGeneration` tăng mỗi khi raw input đổi; `savedGeneration` chỉ được cập nhật sau một save receipt hợp lệ. Cả ba đều có nghĩa khác nhau.

### 8.3. Editor ViewModel theo event

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NotebookRepository,
    savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"])

    private val mutableState = MutableStateFlow(
        NoteEditorUiState(noteId = noteId)
    )
    val state: StateFlow<NoteEditorUiState> = mutableState

    private var saveJob: Job? = null

    init {
        viewModelScope.launch {
            try {
                val note = repository.read(noteId)
                mutableState.update { old ->
                    if (note == null) {
                        old.copy(
                            phase = EditorPhase.Missing,
                            message = "Không tìm thấy ghi chú"
                        )
                    } else {
                        old.copy(
                            title = note.title,
                            body = note.body,
                            persistedRevision = note.revision,
                            phase = EditorPhase.Clean,
                            message = null
                        )
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                mutableState.update {
                    it.copy(
                        phase = EditorPhase.LoadFailed,
                        message = "Không thể đọc ghi chú đã lưu"
                    )
                }
            }
        }
    }

    fun editTitle(value: String) {
        mutableState.update { old ->
            if (old.phase == EditorPhase.Loading ||
                old.phase == EditorPhase.Missing ||
                old.phase == EditorPhase.LoadFailed
            ) {
                old
            } else if (old.title == value) {
                old
            } else {
                old.copy(
                    title = value,
                    editGeneration = old.editGeneration + 1,
                    phase = if (old.phase == EditorPhase.Conflict)
                        EditorPhase.Conflict else EditorPhase.Dirty,
                    message = if (old.phase == EditorPhase.Conflict)
                        old.message else null
                )
            }
        }
    }

    fun editBody(value: String) {
        mutableState.update { old ->
            if (old.phase == EditorPhase.Loading ||
                old.phase == EditorPhase.Missing ||
                old.phase == EditorPhase.LoadFailed
            ) {
                old
            } else if (old.body == value) {
                old
            } else {
                old.copy(
                    body = value,
                    editGeneration = old.editGeneration + 1,
                    phase = if (old.phase == EditorPhase.Conflict)
                        EditorPhase.Conflict else EditorPhase.Dirty,
                    message = if (old.phase == EditorPhase.Conflict)
                        old.message else null
                )
            }
        }
    }

    fun save() {
        if (saveJob?.isActive == true) return

        val snapshot = mutableState.value
        if (snapshot.phase in setOf(
                EditorPhase.Loading,
                EditorPhase.Missing,
                EditorPhase.LoadFailed,
                EditorPhase.Conflict
            )
        ) return
        if (snapshot.editGeneration == snapshot.savedGeneration) return

        saveJob = viewModelScope.launch {
            mutableState.update {
                it.copy(
                    isSaving = true,
                    phase = EditorPhase.Saving,
                    message = null
                )
            }
            try {
                val result = repository.saveExisting(
                    noteId = noteId,
                    expectedRevision = snapshot.persistedRevision,
                    newTitle = snapshot.title,
                    newBody = snapshot.body,
                    nowMs = System.currentTimeMillis()
                )
                when (result) {
                    is NoteSaveResult.Saved ->
                        mutableState.update { latest ->
                            latest.copy(
                                persistedRevision = result.revision,
                                savedGeneration =
                                    snapshot.editGeneration,
                                phase = if (
                                    latest.editGeneration ==
                                        snapshot.editGeneration
                                ) EditorPhase.Saved
                                  else EditorPhase.Dirty,
                                message = null
                            )
                        }

                    NoteSaveResult.ConflictOrMissing ->
                        mutableState.update {
                            it.copy(
                                phase = EditorPhase.Conflict,
                                message =
                                    "Ghi chú đã đổi ở nơi khác. " +
                                    "Hãy xem lại trước khi ghi đè."
                            )
                        }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                mutableState.update {
                    it.copy(
                        phase = EditorPhase.SaveFailed,
                        message =
                            "Không thể lưu vào thiết bị; " +
                            "nội dung đang nhập vẫn còn trong màn hình."
                    )
                }
            } finally {
                mutableState.update {
                    it.copy(isSaving = false)
                }
            }
        }
    }
}
~~~

Đây là **một mẫu event/state ViewModel tương đối đầy đủ**, cần được tạo bằng ViewModel factory/DI để nhận `repository` và `SavedStateHandle`. Những điểm có chủ ý:

1. **Đọc DB bằng noteId ở init**. Không phụ thuộc màn hình trước còn sống.
2. **Tách raw input khỏi NoteEntity**; gõ chữ không tự viết DB.
3. Chụp `snapshot` trước khi gửi save, kèm revision/generation.
4. **Không cho chạy hai save jobs đồng thời** trong cùng ViewModel.
5. Nếu người dùng gõ thêm trong khi save, kết quả cũ chỉ cập nhật `savedGeneration` và `persistedRevision`; phase vẫn Dirty.
6. Nếu bị conflict, **không thay buffer của người dùng bằng dữ liệu DB mới** trước khi họ quyết định.
7. Khi lỗi I/O, giữ buffer trong RAM và báo lỗi. Nếu process chết lúc này, những thay đổi chưa commit **không được bảo đảm phục hồi**.

### 8.4. Một chi tiết nhỏ của trạng thái Saved ban đầu

Sau khi load, cả `editGeneration` và `savedGeneration` đều là 0. Khi chưa sửa gì, bấm Save không cần tạo revision mới. Mẫu này gọi trạng thái đó là `Clean`. Sau lần sửa và commit, phase chuyển `Saved`.

Với bản nháp mới rỗng đã insert, lần tạo bản ghi **đã được commit** dù editor chưa có thao tác sửa; có thể hiển thị **“Bản nháp rỗng đã được tạo”** để tránh người dùng hiểu rằng văn bản chưa gõ đã được lưu.

### 8.5. Tại sao không tự save khi ViewModel bị clear?

`onCleared()` có thể được gọi khi ViewModel bị dọn, nhưng **không được bảo đảm trước mọi process death**. Coroutine chạy tại thời điểm đó cũng có thể bị hủy. Muốn bảo đảm dữ liệu đã lưu, phải thực hiện commit **khi người dùng đang làm việc**, theo event Save/autosave phù hợp, không phụ thuộc callback hủy cuối cùng.

## 9. Android: Compose editor và trạng thái có thể quan sát

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorContent(viewModel: NoteEditorViewModel) {
    val ui by viewModel.state.collectAsStateWithLifecycle()

    val editable = ui.phase !in setOf(
        EditorPhase.Loading,
        EditorPhase.Missing,
        EditorPhase.LoadFailed
    )

    Column {
        OutlinedTextField(
            value = ui.title,
            onValueChange = viewModel::editTitle,
            label = { Text("Tiêu đề") },
            enabled = editable,
            modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = ui.body,
            onValueChange = viewModel::editBody,
            label = { Text("Nội dung") },
            enabled = editable,
            minLines = 6,
            modifier = Modifier.fillMaxWidth()
        )
        Button(
            onClick = viewModel::save,
            enabled = editable &&
                !ui.isSaving &&
                ui.phase != EditorPhase.Conflict &&
                ui.editGeneration != ui.savedGeneration
        ) {
            Text("Lưu vào thiết bị")
        }
        Text(
            when (ui.phase) {
                EditorPhase.Loading -> "Đang mở ghi chú…"
                EditorPhase.Clean -> "Chưa có thay đổi mới"
                EditorPhase.Dirty -> "Có thay đổi chưa lưu"
                EditorPhase.Saving -> "Đang lưu trên thiết bị…"
                EditorPhase.Saved -> "Đã lưu trên thiết bị"
                EditorPhase.SaveFailed -> "Lưu chưa thành công"
                EditorPhase.Conflict -> "Có xung đột dữ liệu"
                EditorPhase.Missing -> "Không tìm thấy ghi chú"
                EditorPhase.LoadFailed -> "Không thể mở ghi chú"
            }
        )
        ui.message?.let { Text(it) }
    }
}
~~~

**Giới hạn UI minh họa:** khi người dùng tiếp tục gõ trong lúc save, `editTitle/editBody` đặt phase Dirty dù `isSaving=true`. Nút Lưu vẫn bị vô hiệu hóa do `isSaving`, nên không phát sinh save chồng lấn. Khi save hiện tại trả về, phase được xác định theo snapshot generation.

Trong sản phẩm thật cần thêm:

- Layout cuộn, keyboard insets, focus/IME, test font scaling.
- Snackbar/trạng thái accessibility để người dùng biết save thành công hay thất bại.
- Nút **Xem bản mới / Giữ nội dung của tôi** khi conflict.
- Guard khi nhấn Back mà còn Dirty/SaveFailed/Saving.
- Loading/error/empty UI hoàn chỉnh và xử lý user rời màn hình khi write đang chạy.

### 9.1. Guard trước khi rời editor

~~~text
Nếu Clean/Saved -> cho phép Back
Nếu Dirty -> hỏi Lưu / Tiếp tục chỉnh sửa / Bỏ thay đổi
Nếu Saving -> cho chờ commit, hoặc điều hướng với policy rõ
Nếu SaveFailed -> giữ buffer và cho retry/xuất nội dung nếu hỗ trợ
Nếu Conflict -> giải quyết trước khi ghi đè hoặc bỏ bản thay đổi
~~~

Trong Compose có thể dùng `BackHandler` theo lifecycle của màn hình, nhưng dialog không được tự gọi `save()` rồi đóng ngay nếu chưa nhận receipt. Muốn “Lưu rồi quay lại”, một use case cần đợi result và chỉ navigate sau Saved.

### 9.2. Bàn phím và Accessibility

Với sổ tay, hai TextFields có thể dài, đặc biệt khi font của người dùng lớn:

- Chia rõ nhãn **Tiêu đề** và **Nội dung**, không chỉ dùng placeholder biến mất khi gõ.
- Bảo đảm TalkBack đọc được trạng thái **Đã lưu** và **Lưu chưa thành công** khi chúng thay đổi.
- Không dùng mỗi màu xanh/đỏ để biểu diễn Saved/Error.
- Tránh tự autofocus vào body khi ghi chú đang tải, có thể gây nhảy scroll/keyboard.
- Có affordance rõ rằng **Lưu vào thiết bị** không đồng nghĩa sao lưu trực tuyến.

## 10. Android: nối Navigation và dependency injection

Trên Android, màn hình danh sách không nên truyền cả một `NoteEntity` qua navigation route.

Ví dụ route:

~~~kotlin
// Route định nghĩa bởi app.
const val NOTE_EDITOR_ROUTE = "notes/{noteId}"

fun editorRoute(noteId: String): String = "notes/$noteId"
~~~

Sau khi bấm một hàng:

~~~text
onOpenNote(note.id)
  -> navController.navigate(editorRoute(note.id))
  -> Editor ViewModel nhận SavedStateHandle["noteId"]
  -> repository.read(noteId)
  -> UI render snapshot đã commit
~~~

**Không lưu body vào route** vì nội dung có thể dài, chứa ký tự cần encode, có nguy cơ xuất hiện trong log/navigation arguments và đã có database quản lý.

### 10.1. Tạo mới và điều hướng sau INSERT

~~~kotlin
viewModelScope.launch {
    val nowMs = System.currentTimeMillis()
    try {
        val created = repository.createEmpty(nowMs)
        // Gửi một navigation event được UI tiêu thụ một lần:
        openEditor(created.id)
    } catch (failure: Exception) {
        // Hiển thị lỗi, không điều hướng tới ID chưa commit.
        showCreateError()
    }
}
~~~

`openEditor` và `showCreateError` là **placeholder của event/navigation coordinator**, không phải hàm có sẵn của Android. Đoạn này minh họa **đợi INSERT commit trước khi điều hướng**. Nếu dùng coroutine scope khác, vẫn phải kiểm tra lifecycle và hành vi khi user double-tap.

### 10.2. Tại sao không mở thẳng editor ngay khi tạo UUID?

Có thể mở editor ngay sau khi cấp ID nhưng trước INSERT nếu sản phẩm dùng mô hình **draft chưa lưu**, song phải hiển thị chính xác:

~~~text
ID có trong UI ≠ ghi chú đã tồn tại trong database
~~~

Trong bài này ta chọn **insert ghi chú rỗng trước**, rồi mới navigate. Lựa chọn đó làm test mở lại sau process death dễ quan sát và giảm trường hợp route trỏ tới bản ghi chưa từng tồn tại.

### 10.3. Application singleton không thay phạm vi tài khoản

Khi notebook trở thành sản phẩm dùng nhiều tài khoản, chỉ dùng một `RoomDatabase` instance không tự bảo đảm isolation. Cần tenant/account scope trên row và query, hoặc chiến lược database riêng được quản lý đúng. Bài demo không có account, nhưng không nên suy diễn ghi chú local luôn thuộc bất cứ user đăng nhập nào sau này.

## 11. iOS: SwiftData là gì và giới hạn phiên bản

Trên iOS, **SwiftData** là framework persistence có model dựa trên macro, được tích hợp với SwiftUI và hệ thống lưu trữ của Apple. Nó có thể giữ các bản ghi trên thiết bị qua những lần app process kết thúc, miễn là ứng dụng dùng **persistent ModelContainer**, save đúng hợp đồng và không xóa store.

SwiftData được giới thiệu cho **iOS 17 trở lên**. Nếu ứng dụng phải hỗ trợ iOS 16 hay cũ hơn, **không thể dùng SwiftData như một dependency bắt buộc cho toàn bộ deployment target**; cần thiết kế khác, ví dụ Core Data hoặc giải pháp persistence phù hợp.

### 11.1. SwiftData không phải một mảng @State

~~~text
@State var title = "..."
    -> SwiftUI giữ state cho View
    -> không cam kết ghi persistent store

@Model NoteRecord + ModelContext.save()
    -> lưu vào ModelContainer được cấu hình bền vững
    -> lần mở app mới có thể fetch lại model
~~~

**Điểm đặc biệt của SwiftData:** framework có cơ chế theo dõi thay đổi và có thể tự động lưu ở những thời điểm nhất định theo cấu hình. Vì bài học muốn **xác định mốc lưu chính xác**, ví dụ sẽ dùng **buffer @State riêng + explicit save**; không dựa vào autosave để quyết định khi nào hiển thị “Đã lưu”.

### 11.2. SwiftData và Core Data

| Tiêu chí | SwiftData | Core Data |
| --- | --- | --- |
| Mô hình | Swift `@Model` types | Managed object model |
| SwiftUI | `@Query`, modelContainer, environment | `@FetchRequest`, context integration |
| Mức hệ điều hành | iOS 17+ theo khả năng hiện hành | Hỗ trợ nhiều phiên bản iOS cũ hơn |
| Save | `ModelContext.save()` và policy autosave | `NSManagedObjectContext.save()` |
| Chống ghi đè từ nhiều context | Cần thiết kế concurrency/merge rõ | Cũng cần merge policy/constraint/concurrency |
| Quan hệ với server | Không tự là dịch vụ đồng bộ xuyên thiết bị | Không tự là dịch vụ đồng bộ xuyên thiết bị |

**Không nhầm SwiftData với CloudKit Sync:** muốn dữ liệu có trên nhiều thiết bị cần cấu hình sync capability/storage/cloud policy riêng, không chỉ đặt `@Model` là xong.

## 12. iOS: định nghĩa model NoteRecord

~~~swift
import Foundation
import SwiftData

@Model
final class NoteRecord {
    var id: UUID
    var title: String
    var body: String
    var revision: Int
    var createdAt: Date
    var updatedAt: Date

    init(
        id: UUID = UUID(),
        title: String = "",
        body: String = "",
        revision: Int = 0,
        createdAt: Date = Date(),
        updatedAt: Date = Date()
    ) {
        self.id = id
        self.title = title
        self.body = body
        self.revision = revision
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }
}
~~~

Ta dùng ID là `UUID` ổn định. Chưa thêm `@Attribute(.unique)` để tránh nhầm lẫn: tùy schema/SwiftData behavior, **unique/upsert/merge** có thể tạo semantics khác với việc “insert trùng phải fail” đang mong đợi. Với nhiều writer, cần thiết kế unique/duplicate handling được kiểm thử theo store thật.

### 12.1. Vì sao không dùng @Model làm trực tiếp editor buffer?

Nếu SwiftUI tạo `@Bindable var note: NoteRecord` và TextField sửa thẳng `note.title`, model sẽ bị mutate ngay khi người dùng gõ. Vì SwiftData quản lý change tracking và có thể autosave, UX **“chỉ lưu khi nhấn Save”** sẽ khó được bảo đảm.

Ở bài này, ta chọn:

~~~text
SwiftData NoteRecord (persisted)
     |
     v  fetch snapshot
Editor @State title/body (raw input)
     |
     v  user Save
Repository fetch -> validate revision -> modify @Model -> context.save()
~~~

Như vậy **Dirty** không tự biến thành một mutation của persistent model. Khi cần autosave sau này, phải thêm debounce/cancellation và thử process death thật.

### 12.2. Một snapshot truyền qua UI/repository

~~~swift
import Foundation

struct NoteValue: Sendable {
    let id: UUID
    let title: String
    let body: String
    let revision: Int
    let createdAt: Date
    let updatedAt: Date
}

enum NoteStoreSaveOutcome: Sendable {
    case saved(newRevision: Int)
    case conflict(currentRevision: Int)
    case missing
}
~~~

`NoteValue` là một **value snapshot**, không phải SwiftData live model object. Nó giúp ranh giới giữa persistence và editor rõ, tránh truyền một object context-bound qua actor/scene rồi mutate tùy tiện.

## 13. iOS: tạo persistent ModelContainer

Ở một ứng dụng SwiftUI tối giản:

~~~swift
import SwiftUI
import SwiftData

@main
struct NativeNotebookApp: App {
    var body: some Scene {
        WindowGroup {
            NotebookListView()
        }
        .modelContainer(for: NoteRecord.self)
    }
}
~~~

Modifier `.modelContainer(for:)` tạo/cung cấp một ModelContainer cho những model đã đăng ký, mặc định dùng cơ chế lưu bền vững thích hợp của framework khi không yêu cầu in-memory. Màn hình con truy cập context qua:

~~~swift
@Environment(\.modelContext) private var modelContext
~~~

**Không cấu hình in-memory store cho phiên bản production** nếu mục tiêu là khôi phục dữ liệu:

~~~swift
// Chỉ phù hợp test hoặc demo tạm thời, không cho dữ liệu thực.
ModelConfiguration(isStoredInMemoryOnly: true)
~~~

Trong môi trường thật, có thể cấu hình rõ schema, vị trí store, cloud sharing, migration policy và error handling của `ModelContainer`. Nếu khởi tạo store lỗi, app phải báo lỗi/đường phục hồi; **không tự thay bằng in-memory container** rồi vẫn hứa dữ liệu sẽ tồn tại qua process death.

### 13.1. Tại sao một persistent ModelContainer quan trọng?

~~~text
App process #1
  -> ModelContainer
  -> insert NoteRecord N
  -> ModelContext.save()
  -> terminate process

App process #2
  -> ModelContainer mới trỏ cùng persistent store
  -> FetchDescriptor(id=N)
  -> có title/body đã commit
~~~

Nếu ở process #2 lại tạo một **in-memory container** khác, chắc chắn sẽ không đọc được dữ liệu của process #1. Nếu vô tình đổi app bundle ID/container location, kết quả cũng có thể như “mất dữ liệu” dù mỗi store riêng vẫn có nội dung.

### 13.2. Không tạo container mới ở mỗi lần SwiftUI body chạy

SwiftUI body có thể được đánh giá nhiều lần. Đừng đặt logic tạo container tùy tiện trong body của list row/editor. Owner ở `App` hoặc DI/factory được quản lý rõ ràng chịu trách nhiệm tạo, chia sẻ và test container.

### 13.3. Phân biệt ModelContainer và ModelContext

- **ModelContainer** giữ cấu hình schema, store và khả năng tạo context.
- **ModelContext** là ngữ cảnh làm việc với model: fetch, insert, delete, save.
- Một context có **unsaved changes**, chúng chưa được đồng nhất với một commit bền vững.
- Một model instance gắn với context không nên được chuyển qua các concurrency domains như một value snapshot tự do.

Trong ví dụ phía dưới, repository tạo **ModelContext riêng cho mỗi thao tác đọc/ghi trên main actor**, tắt autosave ở context đó, rồi gọi save rõ ràng. Cách này giảm nguy cơ rollback một editor làm ảnh hưởng các object chưa lưu từ một màn hình khác dùng context chung. Nó vẫn **không tự tạo optimistic CAS nguyên tử giữa nhiều process/context**; phần concurrency sẽ phân tích riêng.

## 14. iOS: repository SwiftData với explicit save

### 14.1. Repository nhất quán với contract ghi chú

~~~swift
import Foundation
import SwiftData

@MainActor
final class SwiftDataNoteRepository {
    private let container: ModelContainer

    init(container: ModelContainer) {
        self.container = container
    }

    func load(id: UUID) throws -> NoteValue? {
        let context = ModelContext(container)
        context.autosaveEnabled = false

        let descriptor = FetchDescriptor<NoteRecord>(
            predicate: #Predicate<NoteRecord> {
                $0.id == id
            }
        )
        guard let record = try context.fetch(descriptor).first else {
            return nil
        }
        return NoteValue(
            id: record.id,
            title: record.title,
            body: record.body,
            revision: record.revision,
            createdAt: record.createdAt,
            updatedAt: record.updatedAt
        )
    }

    func createEmpty() throws -> NoteValue {
        let context = ModelContext(container)
        context.autosaveEnabled = false

        let newRecord = NoteRecord()
        context.insert(newRecord)
        try context.save()

        return NoteValue(
            id: newRecord.id,
            title: newRecord.title,
            body: newRecord.body,
            revision: newRecord.revision,
            createdAt: newRecord.createdAt,
            updatedAt: newRecord.updatedAt
        )
    }

    func saveExisting(
        id: UUID,
        expectedRevision: Int,
        title: String,
        body: String
    ) throws -> NoteStoreSaveOutcome {
        let context = ModelContext(container)
        context.autosaveEnabled = false

        let descriptor = FetchDescriptor<NoteRecord>(
            predicate: #Predicate<NoteRecord> {
                $0.id == id
            }
        )
        guard let record = try context.fetch(descriptor).first else {
            return .missing
        }
        guard record.revision == expectedRevision else {
            return .conflict(
                currentRevision: record.revision
            )
        }

        record.title = title
        record.body = body
        record.revision += 1
        record.updatedAt = Date()
        try context.save()
        return .saved(newRevision: record.revision)
    }
}
~~~

**Ý nghĩa của repository:**

1. `load(id:)` fetch bằng ID, tạo **value snapshot** trước khi kết thúc context.
2. `createEmpty()` insert rồi **`try context.save()`**, chỉ trả NoteValue sau khi save thành công.
3. `saveExisting` tạo context mới, đọc revision, sửa model, **save rõ ràng**, trả receipt.
4. Nếu save ném lỗi, repository **không trả `.saved`**.
5. Context được tạo cho từng thao tác, không kéo một `@Model` live reference từ editor qua process death.

### 14.2. Lưu ý về optimistic concurrency trong SwiftData

Đoạn Swift trên có logic:

~~~text
fetch revision R
if current.revision != R -> conflict
modify record
save()
~~~

**Không được tuyên bố đoạn kiểm tra rồi save này là một atomic compare-and-swap ở tầng SQL khi có nhiều ModelContext hoặc process cùng ghi.** Hai contexts có thể cùng đọc revision R và cùng được phép lưu tùy merge/concurrency behavior, vì `ModelContext` API không tự thể hiện `UPDATE ... WHERE revision=R` như Room DAO ở Android.

Đối với **demo một editor/single-writer**, đây là guard hữu ích để phát hiện revision đã thay đổi trước lúc fetch. Nếu sản phẩm có **hai scene iPad đồng thời, extension hoặc sync nền** và yêu cầu chống lost update chặt chẽ, phải:

- Định nghĩa **một write coordinator/actor** theo phạm vi có thể bảo vệ.
- Kiểm thử merge behavior và phát hiện conflict giữa contexts.
- Cân nhắc backend/server version khi có nhiều thiết bị.
- Khi cần **database-level CAS thật sự**, chọn persistence/API hỗ trợ conditional update/transaction tương ứng thay vì coi SwiftData check-before-save là tuyệt đối an toàn.

### 14.3. Không bắt lỗi rồi vẫn báo Saved

Sai:

~~~swift
do {
    try context.save()
} catch {
    print(error)
}
showSaved = true  // Sai: có thể save đã thất bại.
~~~

Đúng: UI chỉ chuyển `Saved` sau khi repository trả `.saved(newRevision:)`. Với lỗi, giữ raw editor state và báo cho người dùng. **Không hiển thị toàn bộ error description/đường dẫn database** trong UI công khai nếu có dữ liệu nhạy cảm.

### 14.4. Vì sao không rollback context chung một cách tùy tiện?

Nếu nhiều màn hình cùng dùng `@Environment(\.modelContext)` và editor A gọi `rollback()` sau lỗi, rollback có thể làm mất các thay đổi chưa save của editor B trong context đó. Ví dụ trên tạo **context riêng cho mỗi write**, giảm phạm vi của lỗi; khi có transaction nhiều model cùng sửa, cần quản lý context ownership và rollback cụ thể.

### 14.5. Context riêng có đồng nghĩa UI @Query cập nhật tức thời không?

Không được hứa mọi thay đổi từ một context độc lập sẽ lập tức hiện trong mọi context/UI ở cùng một tick. SwiftData có cơ chế observation/invalidation, nhưng cần kiểm thử **màn hình danh sách, hai scene, context merge và version OS** của ứng dụng. Sau khi save, UI điều hướng và danh sách có thể dùng `@Query`, refresh theo contract và kiểm tra case cập nhật trễ khi hai contexts cùng hoạt động.

## 15. iOS: hiển thị danh sách ghi chú bằng @Query

### 15.1. SwiftUI List và NavigationStack

~~~swift
import SwiftUI
import SwiftData

struct NotebookListView: View {
    @Environment(\.modelContext) private var modelContext
    @Query(sort: \NoteRecord.updatedAt, order: .reverse)
    private var notes: [NoteRecord]

    @State private var path: [UUID] = []
    @State private var createError: String?

    var body: some View {
        NavigationStack(path: $path) {
            VStack {
                if let createError {
                    Text(createError)
                        .foregroundStyle(.red)
                }

                List(notes) { note in
                    NavigationLink(value: note.id) {
                        VStack(alignment: .leading) {
                            Text(
                                note.title.isEmpty
                                    ? "Chưa đặt tiêu đề"
                                    : note.title
                            )
                            Text(note.body)
                                .lineLimit(2)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .navigationTitle("Sổ tay")
            .toolbar {
                Button("Tạo ghi chú") {
                    createNewNote()
                }
            }
            .navigationDestination(for: UUID.self) { noteID in
                NoteEditorView(noteID: noteID)
            }
        }
    }

    @MainActor
    private func createNewNote() {
        let repository = SwiftDataNoteRepository(
            container: modelContext.container
        )
        do {
            let created = try repository.createEmpty()
            createError = nil
            path.append(created.id)
        } catch {
            createError =
                "Không thể tạo ghi chú trên thiết bị."
        }
    }
}
~~~

Đây là **list UI có thể ghép với NoteRecord và repository đã khai báo**, chạy trong SwiftUI app có `.modelContainer(for: NoteRecord.self)`.

**Các điểm quan trọng:**

- `@Query` lấy ghi chú từ persistent store và kết hợp với SwiftUI observation.
- `List(notes)` dùng danh tính model ổn định; `NavigationLink(value: note.id)` truyền UUID, không truyền một live model reference của context.
- Khi bấm **Tạo ghi chú**, repository **save xong mới append ID vào NavigationStack**.
- Nếu save thất bại, không mở editor của một bản ghi không tồn tại.
- Dữ liệu trong list là snapshot do SwiftData cung cấp; **đừng đưa logic network/DB write vào body của mỗi row**.

### 15.2. Những màn hình còn thiếu của ứng dụng thương mại

Ví dụ chưa có:

- Nút xóa hoặc lưu trữ ghi chú.
- Trạng thái list loading/error đầy đủ.
- Tìm kiếm, phân trang hoặc giới hạn chiều dài bản preview.
- Xử lý người dùng bấm Create quá nhanh trong khi một create khác đang chạy.
- Chính sách khi hai scene tạo, xóa hoặc chỉnh cùng ghi chú.

Đó là phần mở rộng có chủ đích; mục tiêu chính của bài là **create/save/read-after-process-death**.

## 16. iOS: SwiftUI editor tách raw input khỏi @Model

### 16.1. Khai báo phase có nghĩa rõ

~~~swift
enum IOSNoteEditorPhase {
    case loading
    case clean
    case dirty
    case saving
    case saved
    case saveFailed
    case conflict
    case missing
    case loadFailed
}
~~~

### 16.2. Editor code dùng explicit save

~~~swift
import Foundation
import SwiftUI
import SwiftData

struct NoteEditorView: View {
    let noteID: UUID

    @Environment(\.modelContext) private var modelContext

    @State private var title = ""
    @State private var noteBody = ""
    @State private var expectedRevision = 0
    @State private var editGeneration = 0
    @State private var savedGeneration = 0
    @State private var loadedNoteID: UUID?
    @State private var phase: IOSNoteEditorPhase = .loading
    @State private var isSaving = false
    @State private var message: String?

    private var canEdit: Bool {
        phase != .loading &&
        phase != .missing &&
        phase != .loadFailed
    }

    private var canSave: Bool {
        canEdit &&
        !isSaving &&
        phase != .conflict &&
        editGeneration != savedGeneration
    }

    var body: some View {
        VStack(alignment: .leading) {
            TextField(
                "Tiêu đề",
                text: Binding(
                    get: { title },
                    set: { newValue in
                        if title != newValue {
                            title = newValue
                            markDirty()
                        }
                    }
                )
            )
            .textFieldStyle(.roundedBorder)
            .disabled(!canEdit)

            TextEditor(
                text: Binding(
                    get: { noteBody },
                    set: { newValue in
                        if noteBody != newValue {
                            noteBody = newValue
                            markDirty()
                        }
                    }
                )
            )
            .disabled(!canEdit)

            Button("Lưu vào thiết bị") {
                save()
            }
            .disabled(!canSave)

            Text(statusText)
            if let message {
                Text(message)
                    .foregroundStyle(.red)
            }
        }
        .padding()
        .navigationTitle("Chỉnh sửa ghi chú")
        .task(id: noteID) {
            loadIfNeeded()
        }
    }

    @MainActor
    private func loadIfNeeded() {
        guard loadedNoteID != noteID else { return }

        let repository = SwiftDataNoteRepository(
            container: modelContext.container
        )
        do {
            guard let note = try repository.load(id: noteID) else {
                phase = .missing
                message = "Không tìm thấy ghi chú"
                return
            }
            title = note.title
            noteBody = note.body
            expectedRevision = note.revision
            editGeneration = 0
            savedGeneration = 0
            loadedNoteID = noteID
            phase = .clean
            message = nil
        } catch {
            phase = .loadFailed
            message = "Không thể mở ghi chú đã lưu"
        }
    }

    @MainActor
    private func markDirty() {
        editGeneration += 1
        if phase != .conflict {
            phase = .dirty
            message = nil
        }
    }

    @MainActor
    private func save() {
        guard canSave else { return }
        let snapshotTitle = title
        let snapshotBody = noteBody
        let snapshotGeneration = editGeneration
        let snapshotRevision = expectedRevision

        isSaving = true
        phase = .saving
        defer { isSaving = false }

        let repository = SwiftDataNoteRepository(
            container: modelContext.container
        )
        do {
            let result = try repository.saveExisting(
                id: noteID,
                expectedRevision: snapshotRevision,
                title: snapshotTitle,
                body: snapshotBody
            )
            switch result {
            case .saved(let newRevision):
                expectedRevision = newRevision
                savedGeneration = snapshotGeneration
                phase = editGeneration == snapshotGeneration
                    ? .saved
                    : .dirty
                message = nil
            case .conflict:
                phase = .conflict
                message =
                    "Ghi chú đã thay đổi ở nơi khác. " +
                    "Hãy xem lại trước khi lưu tiếp."
            case .missing:
                phase = .missing
                message = "Ghi chú đã bị xóa"
            }
        } catch {
            phase = .saveFailed
            message =
                "Lưu chưa thành công. " +
                "Nội dung đang nhập chưa được xác nhận."
        }
    }

    private var statusText: String {
        switch phase {
        case .loading: return "Đang mở…"
        case .clean: return "Chưa có thay đổi mới"
        case .dirty: return "Có thay đổi chưa lưu"
        case .saving: return "Đang lưu trên thiết bị…"
        case .saved: return "Đã lưu trên thiết bị"
        case .saveFailed: return "Lưu chưa thành công"
        case .conflict: return "Có xung đột dữ liệu"
        case .missing: return "Không tìm thấy ghi chú"
        case .loadFailed: return "Không thể mở ghi chú"
        }
    }
}
~~~

### 16.3. Những quyết định quan trọng trong code

1. **Không dùng `@Bindable` trực tiếp lên NoteRecord** để cập nhật nội dung khi gõ. `@State` giữ editor buffer, repository chỉ mutate model khi save.
2. `loadIfNeeded()` fetch bằng UUID. `loadedNoteID` ngăn tự reload và ghi đè raw input khi view hiện lại với cùng ID.
3. Khi người dùng gõ, `editGeneration` tăng và phase chuyển Dirty; nhưng nếu đang Conflict, không âm thầm xóa cảnh báo conflict.
4. `save()` lấy snapshot trước khi gọi repository và chỉ đánh dấu Saved cho snapshot nhận receipt.
5. Lỗi save giữ nguyên raw input, không reset title/body.
6. Nút Save bị khóa trong lúc đang save hoặc khi snapshot chưa thay đổi.
7. Trong sample, `ModelContext.save()` và việc cập nhật phase diễn ra đồng bộ trên main actor; điều này dễ hiểu cho ghi chú nhỏ. Với payload lớn hoặc I/O nặng, cần tách công việc nền hợp lệ và xử lý race/cancellation đầy đủ.

### 16.4. Vì sao có editGeneration nếu save hiện tại đồng bộ?

Trong mẫu iOS trên, `saveExisting` là một hàm đồng bộ thực hiện nhanh; người dùng không thể gõ thêm trong khi main actor đang chạy toàn bộ hàm. Nhưng generation giúp contract editor rõ và cần thiết khi hệ thống phát triển sang:

- Save bất đồng bộ qua một actor/model executor.
- Mã hóa/format nội dung trước commit.
- Ghi attachment/file.
- Tác vụ xác minh dữ liệu mất nhiều thời gian.
- Lưu theo debounce từ nhiều events.

Không nên **giữ main thread bị khóa** trong các thao tác nặng chỉ vì sample có synchronous save.

### 16.5. Một caveat quan trọng về SwiftData và process death

`@State` tồn tại theo vòng đời SwiftUI view, không phải một bản nháp bền vững. Nếu người dùng gõ nhưng chưa Save rồi process bị kill:

~~~text
Editor buffer: "Bổ sung chưa lưu" -> mất hoặc không được bảo đảm
SwiftData store: nội dung lần save gần nhất -> vẫn đọc lại
~~~

Nếu sản phẩm muốn **không mất một chữ nào khi app bị kill**, cần thêm cơ chế autosave có commit, không thể chỉ đổi tên biến thành `@State` hoặc dựa vào callbacks lifecycle.

## 17. iOS: mở lại ghi chú sau khi process được tạo mới

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as NativeNotebookApp
    participant C as ModelContainer
    participant L as NotebookListView
    participant E as NoteEditorView
    participant R as SwiftDataNoteRepository
    U->>A: Mở lại app sau process termination
    A->>C: Tạo persistent container cho NoteRecord
    C-->>L: @Query trả danh sách đã commit
    U->>L: Chạm ghi chú có UUID N
    L->>E: NavigationStack chuyển UUID N
    E->>R: load(id=N)
    R->>C: FetchDescriptor theo N
    C-->>R: title/body/revision đã commit
    R-->>E: NoteValue snapshot
    E-->>U: Hiển thị đúng nội dung ghi chú N
~~~

### 17.1. Không phụ thuộc khôi phục NavigationStack

SwiftUI có thể hỗ trợ khôi phục một phần navigation/scene state tùy cấu hình, nhưng **đề bài không cần hứa rằng app luôn quay về đúng màn hình trước khi bị kill**. Tiêu chí có thể kiểm chứng:

- Danh sách tự đọc ghi chú từ persistent store.
- Ghi chú vẫn có cùng UUID.
- Người dùng chạm note và editor fetch đúng data.

### 17.2. Multiple scenes trên iPad

Nếu iPad hỗ trợ hai cửa sổ:

~~~text
Scene A mở Note N, revision 3
Scene B mở Note N, revision 3
Scene A lưu, revision 4
Scene B còn buffer revision 3
~~~

Đây là xung đột thật. SwiftData repository demo có check revision **khi fetch**, nhưng không phải atomic CAS cho mọi scene/process. Với yêu cầu sản phẩm nhiều cửa sổ, cần kiểm thử merge behavior, thiết kế writer serialization/đọc lại context; không đơn giản lấy một kết quả từ `@Query` để kết luận không thể mất cập nhật.

### 17.3. Không giả định onDisappear luôn chạy

Một ý tưởng sai:

~~~swift
.onDisappear {
    // Cứ rời màn hình là lưu, nên chắc chắn không mất dữ liệu.
    save()
}
~~~

`onDisappear` không phải một transaction checkpoint được hệ điều hành bảo đảm trước mọi kill/suspend/crash. Nó cũng có thể được gọi vì những thay đổi điều hướng không phải ý định Save. Có thể dùng làm **best effort**, nhưng lời hứa LocalSaved phải gắn với commit đã xảy ra trước đó.

## 18. Thử nghiệm kết thúc process: phân biệt dữ liệu đã lưu và chưa lưu

Đây là phần **quan trọng nhất để nghiệm thu**. Ta không chỉ kiểm tra quay về màn hình danh sách, mà còn kiểm tra persistence qua một tiến trình mới.

### 18.1. Kịch bản chung cho cả hai nền tảng

1. Cài và mở bản debug của Native Notebook.
2. Tạo ghi chú mới, ghi lại **noteId** nếu có màn hình debug hoặc từ công cụ kiểm thử.
3. Nhập tiêu đề **“Sổ tay sau process death”** và body **“Phiên bản đã lưu A”**.
4. Bấm **Lưu**, chờ hiện **Đã lưu trên thiết bị**.
5. Rời editor rồi mở lại; xác nhận đúng A.
6. Bây giờ sửa body thành **“Phiên bản chưa lưu B”** nhưng **không bấm Lưu**.
7. Kết thúc **process** mà **không xóa application data**.
8. Mở lại app từ launcher; chọn ghi chú theo ID.
9. Xác nhận body đã commit là **A**. Không được tuyên bố B chắc chắn còn, trừ khi sản phẩm đã có cơ chế autosave riêng.
10. Sửa body thành **“Phiên bản đã lưu C”**, bấm Lưu, chờ receipt; kill process lần nữa và mở lại, xác nhận C.

| Điểm kiểm tra | Giá trị kỳ vọng |
| --- | --- |
| Sau bước 4 | Bản ghi A có revision tăng và dữ liệu đã commit |
| Sau bước 5 | A còn khi chỉ rời editor |
| Sau bước 7–9 | A còn sau process death, B không được quảng cáo là đã lưu |
| Sau bước 10 | C còn sau một process death khác |
| Trong mọi bước | ID không đổi khi sửa cùng ghi chú |

**Chú ý:** hệ thống có thể khôi phục một số UI raw input bằng state restoration; test cần phân biệt **nội dung UI hiện lên** với **nội dung thực sự fetch từ persistent store**. Có thể xóa/đóng editor route rồi mở từ danh sách để xác minh cùng repository.

### 18.2. Android: thao tác thử bằng thiết bị/emulator

Một thử nghiệm thủ công có thể dùng **ADB** trên bản debug đã cài:

~~~bash
# Gõ package ID thật của app. Ví dụ:
adb shell am force-stop com.example.nativenotebook

# Sau đó khởi chạy app bằng launcher trên thiết bị,
# hoặc qua lệnh launch phù hợp với manifest của app.
~~~

**Force-stop không tương đương hoàn toàn OS-initiated process death.** Nó là phép thử mạnh để chắc process cũ không còn và app data vẫn giữ, nhưng có tác động riêng tới scheduling/broadcast/background work. Để kiểm thử hành vi lifecycle thực của hệ điều hành, còn cần thử:

- Đưa app xuống background và tạo áp lực bộ nhớ/terminate process khi được phép.
- Android Studio/thiết bị ở trạng thái process không còn.
- Cold launch từ launcher và khôi phục list từ Room.
- Xoay màn hình **riêng** để kiểm tra Activity recreation.

**Không dùng**:

~~~bash
# Không dùng để test process death của dữ liệu đã lưu:
adb shell pm clear com.example.nativenotebook
~~~

Lệnh clear data **xóa app storage**; khi ghi chú mất, đó không chứng minh Room không bền vững qua process death.

### 18.3. iOS: thao tác thử trên simulator hoặc thiết bị

Ví dụ dùng Simulator trên máy phát triển, sau khi đã bấm Save:

~~~bash
# Bundle ID chỉ là ví dụ; thay bằng ID thật.
xcrun simctl terminate booted com.example.NativeNotebook

# Mở lại app từ SpringBoard hoặc công cụ launch phù hợp.
~~~

Trên thiết bị thật có thể dùng Xcode để dừng process/debug session, sau đó mở lại từ biểu tượng ứng dụng. Cần phân biệt:

- **Terminate app** giữ persistent data.
- **Force-quit từ app switcher** có ảnh hưởng tới một số background task, không được dùng để kết luận scheduler chắc chạy khi app đóng.
- **Erase simulator / uninstall/reinstall / thay bundle ID** có thể ảnh hưởng dữ liệu app/container; không dùng làm process-death test mặc định.

### 18.4. Test khi process chết đúng lúc commit

Kịch bản khó hơn:

~~~text
t0: user bấm Save
t1: repository bắt đầu ghi
t2: process chết trong khoảng có thể trước/sau commit
t3: app mới mở lại
~~~

Trong trường hợp này, không thể kết luận bằng việc nút đã bấm. **Phải đọc database**:

- Nếu transaction chưa commit, dữ liệu cũ còn.
- Nếu transaction đã commit, dữ liệu mới còn.
- Một operation **UPDATE một row** phải có kết quả nhất quán theo SQLite/persistent store contract.
- Với thao tác ghi nhiều row, phải dùng transaction phù hợp nếu yêu cầu tất cả cùng commit.

UI không được hiển thị Saved “từ lần trước” như bằng chứng cho một thao tác chưa có receipt khi process đã kết thúc. Ghi chú khôi phục cần được kiểm chứng qua store hiện tại.

### 18.5. Test xem có bị ghi từ state restoration không

Giả sử một `rememberSaveable` hoặc `@SceneStorage` khôi phục raw text B chưa lưu, trong khi database vẫn chứa A. Ứng dụng phải có quy tắc:

- Hiển thị rõ **“Bản khôi phục chưa lưu”** nếu sản phẩm hỗ trợ.
- Không tự ghi đè A bằng B mà không có sự kiện/lý do hợp lệ.
- Không đặt phase Saved chỉ vì raw input xuất hiện sau restoration.
- Có thể cho người dùng chọn **Khôi phục bản chưa lưu** hoặc **Dùng bản đã lưu**, tùy UX.

Một bản UI state được khôi phục không tự trở thành một DB commit.

## 19. Thiết kế autosave nếu muốn giảm rủi ro mất bản nháp

Phiên bản demo dùng Save rõ ràng. Nhưng một ứng dụng sổ tay thực tế có thể cần **autosave** để giảm khả năng mất những thay đổi đang gõ.

### 19.1. Debounce là công cụ giảm write, không phải lời hứa bền vững

~~~text
Người dùng gõ:      t0  t1  t2  t3
Debounce 700ms:                 ----
Repository save:                    commit
UI Saved:                           sau receipt
~~~

Nếu process chết **trong khoảng 700 ms chưa commit**, nội dung mới có thể mất. Debounce cần được mô tả là **best-effort autosave có độ trễ**, không phải bảo đảm lưu từng ký tự tức thời.

### 19.2. Điều phối snapshot/generation

~~~mermaid
flowchart TD
    INPUT["Raw input đổi, generation tăng"] --> DIRTY["UI Dirty"]
    DIRTY --> DEBOUNCE["Debounce / điều kiện autosave"]
    DEBOUNCE --> SNAP["Chụp snapshot generation G, revision R"]
    SNAP --> WRITE["Repository conditional save"]
    WRITE --> RESULT{"Commit thành công?"}
    RESULT -->|Không| ERROR["SaveFailed; giữ buffer, có retry"]
    RESULT -->|Có| CHECK{"Current generation == G?"}
    CHECK -->|Có| SAVED["Saved, revision mới"]
    CHECK -->|Không| STILL["Vẫn Dirty, lên lịch lưu snapshot mới"]
~~~

Quan trọng: sau khi snapshot G commit, nếu người dùng đã gõ generation G+1, phải tiếp tục lưu **snapshot mới** nếu policy là autosave liên tục. Không chỉ dừng vì một receipt cũ đã đến.

### 19.3. Chọn trigger save có trách nhiệm

| Trigger | Ưu điểm | Rủi ro / chính sách |
| --- | --- | --- |
| Nút Save rõ ràng | Mốc commit dễ hiểu | Có thể quên bấm |
| Debounced autosave | Giảm số lần ghi, trải nghiệm mượt | Có cửa sổ mất dữ liệu trước commit |
| Mất focus khỏi TextField | Phù hợp một số form | Không được bảo đảm trong mọi process death |
| App chuyển background | Cơ hội save bổ sung | Callback/lifetime không bảo đảm; phải làm nhanh và đúng API |
| Timer cố định | Có thể checkpoint định kỳ | Hao pin và vẫn có thể chết giữa hai tick |
| Save mỗi ký tự | Cửa sổ mất dữ liệu ngắn hơn | Nhiều transactions, có thể ảnh hưởng performance |

Đối với ghi chú dài hoặc dữ liệu quan trọng, một chiến lược kết hợp **debounce ngắn + explicit Save/Done + background checkpoint best effort** có thể hợp lý; vẫn cần test I/O lỗi và process death.

### 19.4. Không dùng cancel job để giả rollback

Nếu coroutine/task save được cancel nhưng database đã commit, cancel không làm dữ liệu “chưa lưu”. Ngược lại, nếu chưa commit thì không thể coi là Saved.

Sau một kết quả bất định vì app bị kill, lần mở lại **đọc bản ghi từ database**. Không tự tạo revision mới chỉ vì app nhớ “lần trước đã nhấn Save”.

### 19.5. Lỗi khi autosave xảy ra liên tục

Nếu disk full, autosave mỗi lần gõ có thể phát nhiều lỗi liên tiếp, gây spam thông báo và hao pin. Cần:

- Thử lại có giới hạn khi có lý do phục hồi.
- Giữ raw input và trạng thái SaveFailed rõ.
- Không xóa nội dung đang nhập để làm lỗi biến mất.
- Nếu ứng dụng cho phép xuất nháp ra tệp tạm an toàn, phải phân biệt tệp đó với ghi chú đã commit.
- Không liên tục tăng revision khi nội dung thực không đổi.

## 20. Vòng đời Android: Activity, ViewModel và process

### 20.1. Những dữ liệu nào nên nằm ở đâu?

| Dữ liệu | Nơi thích hợp | Lý do |
| --- | --- | --- |
| Bản ghi ghi chú | Room DB | Bền vững sau commit |
| ID đang mở | Navigation argument / SavedStateHandle | Nhẹ và có thể dùng để fetch lại |
| Văn bản đang gõ | ViewModel StateFlow hoặc Compose state | Phục vụ UI và events |
| Cursor/focus/scroll | UI state / rememberSaveable khi phù hợp | Không phải dữ liệu nghiệp vụ đã commit |
| Nút Save enabled | Derived UI state | Tính từ dirty/saving/conflict |
| Error dialog hiện tại | UI state | Có thể dựng lại khi cần |

### 20.2. Configuration change không kiểm chứng persistence

Một ViewModel có thể sống qua việc xoay màn hình. Nếu người dùng xoay máy và thấy notes còn, **chưa chứng minh Room đã lưu**. Phải kiểm thử khi process thực sự biến mất, không phụ thuộc ViewModel còn sống.

### 20.3. SavedStateHandle không phải bảng ghi chú

`SavedStateHandle` có thể giữ ID và một số state nhỏ; dữ liệu được Android lưu theo chính sách vòng đời, có hạn chế kích thước, và không phải một hợp đồng lưu toàn bộ bản nháp lớn qua mọi hình thức kết thúc app.

Không để body 50.000 ký tự hoặc file ảnh vào `Bundle`/navigation route. Khi cần bền vững, ghi vào Room/database hoặc file store.

### 20.4. onStop/onDestroy không bảo đảm điểm save cuối

- `onStop` có thể là nơi **yêu cầu best-effort checkpoint**, nhưng không là bảo đảm cuối cùng.
- `onDestroy` không phải lúc nào cũng được gọi trước process death.
- WorkManager phù hợp tác vụ nền đủ điều kiện, nhưng **không phải nơi giữ raw TextField chưa bao giờ commit**.
- Nếu ứng dụng cần lưu khi đi background, nên commit trước/lúc còn có cơ hội, không dời toàn bộ công việc sang “sau khi Activity chết”.

### 20.5. Android process bị kill giữa DAO call

Room/SQLite quản lý transaction theo cấu hình database. Khi một câu UPDATE hoặc transaction bị ngắt trước commit, lần mở lại sẽ quan sát phiên bản trước hoặc sau commit, không nên suy ra một half-saved UI snapshot do Android lifecycle.

**Tuy vậy**, đừng tuyên bố thiết bị luôn chống được mọi kiểu **sudden power loss / hardware corruption**. Đây là lớp bảo đảm khác với process death và phụ thuộc filesystem/journal/sync settings.

## 21. Vòng đời iOS: SwiftUI View, scene và process

### 21.1. SwiftUI View không phải đối tượng lưu trữ bền vững

SwiftUI views là mô tả giao diện được dựng lại. `@State` có thể được framework giữ trong một khoảng lifecycle, nhưng **không là persistence store cho ghi chú**. `@SceneStorage` có phạm vi state restoration, không thay model container.

### 21.2. ScenePhase và best-effort save

Một ứng dụng có thể quan sát `scenePhase`:

~~~swift
@Environment(\.scenePhase) private var scenePhase
~~~

và quyết định checkpoint khi chuyển background. Nhưng không giả định mọi lần process bị kết thúc đều có một callback scenePhase mới đủ thời gian để hoàn tất save. **Explicit commit khi còn active** vẫn là ranh giới chính.

### 21.3. SwiftData autosave không thay explicit receipt

SwiftData có cơ chế autosave theo context/configuration. Với UI yêu cầu một mốc Saved rõ ràng:

1. Giữ raw buffer riêng.
2. Gọi repository.`saveExisting`.
3. Đợi `ModelContext.save()` thành công.
4. Chuyển trạng thái Saved theo snapshot.

Đừng lấy việc TextField hiển thị đúng ký tự hoặc @Query phát một object để kết luận một commit đã hoàn tất.

### 21.4. Khi app có nhiều scene

Một cửa sổ iPad có thể xem note N trong khi cửa sổ khác sửa note N. Cần thiết kế transaction/merge policy và kiểm thử SwiftData contexts. Nếu muốn chính sách “ghi cuối thắng” thì phải nói rõ nguy cơ mất chỉnh sửa; nếu không muốn, cần cơ chế conflict có phạm vi bảo vệ thực sự.

### 21.5. BackgroundTasks không nên được dùng để trì hoãn save bản nháp

Một người dùng nhấn **Lưu** và thấy Saved nghĩa là thao tác local đã commit, không phải “BGTask có thể sẽ được chạy để ghi database khi OS rảnh”. **BGTaskScheduler** dùng cho những công việc nền được phép như đồng bộ/maintenance, không phải lời hứa hoàn thành một thao tác lưu nhỏ mà UI chưa commit.

## 22. Migration: thêm trường mới mà không xóa ghi chú cũ

Ứng dụng sổ tay sẽ được cập nhật. Hôm nay chỉ có title/body, ngày mai có **isPinned**, tag hoặc folder. Một ứng dụng cần giữ dữ liệu đã commit khi schema thay đổi.

### 22.1. Android Room: version 1 → 2

Giả sử thêm trường **isPinned** vào `NoteEntity`:

~~~kotlin
@ColumnInfo(name = "is_pinned", defaultValue = "0")
val isPinned: Boolean = false
~~~

Đoạn trên là **field bổ sung vào data class NoteEntity**, không phải class mới. Khi thêm field này, constructor của NoteEntity trong `createEmpty` cũng cần cập nhật hoặc dùng default tương thích. Tăng `@Database(version = 2)`.

Với Room 2.x, ví dụ manual migration:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
            "ADD COLUMN is_pinned INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Đăng ký:

~~~kotlin
Room.databaseBuilder(
    context.applicationContext,
    NotebookDatabase::class.java,
    "notebook.db"
)
    .addMigrations(MIGRATION_1_2)
    .build()
~~~

**Giới hạn phiên bản:** Migration nhận `SupportSQLiteDatabase` là ví dụ **Room 2.x**. Room 3.x có namespace và SQLiteConnection/migration API riêng. Không dùng snippet này nguyên xi với Room 3.

### 22.2. Thử migration thực sự

Quy trình:

1. Tạo database **version 1**.
2. Insert ghi chú N với title/body/revision có giá trị xác định.
3. Đóng database.
4. Mở lại bằng schema version 2 và migration 1 → 2.
5. Đọc N theo **cùng ID**.
6. Xác nhận title/body/revision không đổi, `isPinned=false`.
7. Kiểm tra index/schema/Room validation.

Không gọi `fallbackToDestructiveMigration()` để cho app mở được bằng cách **xóa tất cả ghi chú**.

### 22.3. SwiftData: thay đổi model cần migration plan

SwiftData có cơ chế schema evolution/versioning và migration; các thay đổi đơn giản có thể được framework hỗ trợ, trong khi rename, split, transform hoặc ràng buộc mới thường cần kế hoạch migration cụ thể.

Ví dụ nhu cầu:

~~~text
NoteRecord v1:
  id, title, body, revision, createdAt, updatedAt

NoteRecord v2:
  id, title, body, revision, createdAt, updatedAt, isPinned
~~~

Quy trình:

1. Xác định model/schema version đang được app phát hành.
2. Thiết kế giá trị mặc định hợp lệ cho ghi chú cũ.
3. Chọn SwiftData SchemaMigrationPlan hoặc migration mechanism đúng với thay đổi và deployment target.
4. Tạo store version cũ có dữ liệu thật trong test.
5. Mở bằng app version mới và kiểm tra Note N còn.
6. Kiểm tra bản ghi cũ có giá trị isPinned đúng và không mất ID.
7. Test những thay đổi khó như rename/split riêng, không mặc định mọi đổi kiểu đều tự migration.

Không khai báo một property mới rồi mặc định mọi persistent store đời cũ chắc chắn upgrade thành công trong mọi phiên bản iOS. Cần **fixture migration test trên store có tệp**, không chỉ chạy app lần đầu với empty store.

### 22.4. Dữ liệu lớn cần migration có kiểm soát

Nếu sau này ghi chú chứa ảnh, nested lists hoặc metadata search:

- Không bắt migration đồng thời tải ảnh hàng trăm MB lên RAM.
- Đảm bảo foreign key/reference được kiểm tra khi tách bảng.
- Có chiến lược xử lý lỗi nâng cấp (không xóa store tự động).
- Kiểm tra thiết bị thiếu dung lượng, app bị kill giữa nâng cấp và dữ liệu cũ có Unicode.
- Không thay app bundle ID hoặc đường dẫn store một cách tình cờ khi phát hành.

## 23. Khi thao tác lưu thất bại

### 23.1. Error taxonomy cho notebook

| Loại lỗi | Ví dụ | Hành vi đúng |
| --- | --- | --- |
| **NoteMissing** | Xóa ghi chú ở scene khác | Giữ buffer, cho tạo bản sao hoặc quay lại danh sách |
| **RevisionConflict** | Hai editor cùng sửa revision 3 | So sánh phiên bản, cho merge/giữ bản sao |
| **ValidationError** | Body vượt giới hạn do sản phẩm đặt | Báo field cụ thể, không xóa nội dung |
| **StorageFull** | Ổ đĩa hết chỗ | Không báo Saved, cho dọn dung lượng/thử lại |
| **StorageIOFailure** | Database không ghi được | Giữ input, báo lỗi có kiểm soát |
| **MigrationFailure** | Schema cũ không nâng cấp được | Không reset DB tùy tiện, có hướng phục hồi |
| **PersistenceUnavailable** | File/storage không truy cập được | Chặn ghi, không dựng một in-memory store thay thế mà không báo |
| **CancellationDuringSave** | ViewModel/Task bị cancel | Sau restart, đọc DB để xác định commit thực |

### 23.2. Tại sao không clear editor khi save lỗi?

Sai:

~~~text
try save()
catch:
   title = ""
   body = ""
   showError()
~~~

Điều này làm mất chính dữ liệu mà người dùng đang cố bảo vệ. Đúng hơn:

~~~text
try save()
catch:
   giữ raw title/body
   saveState = SaveFailed
   cho thử lại / sao chép nội dung / báo lỗi
~~~

### 23.3. Không nhầm “không tìm thấy” với “không có ghi chú”

Nếu DB mở lỗi hoặc migration fail, list UI không được hiện **“Bạn chưa có ghi chú nào”**. Có ít nhất ba kết quả:

~~~text
Loading
Ready(notes = [])
LoadFailed(reason)
~~~

Chỉ `Ready(emptyList)` sau đọc thành công mới có nghĩa danh sách rỗng thật. Điều này đặc biệt quan trọng khi người dùng vừa có dữ liệu trước khi app cập nhật phiên bản.

### 23.4. Crash sau save nhưng trước navigation

Giả sử user nhấn **Tạo**, repository insert thành công, app crash trước khi điều hướng. Sau restart, note rỗng đã tồn tại trong database. Đây không phải duplicate:

- Mở list và hiển thị note mới.
- Nếu sản phẩm muốn cleanup draft rỗng, cần chính sách retention riêng.
- Không tự tạo một note mới bằng cùng một event đã commit chỉ để bù điều hướng chưa xảy ra.

### 23.5. Xung đột khi hai bản sửa không đồng nhất

Ví dụ:

~~~text
Revision 2: "Cần kiểm tra tiếng ồn"
Scene A: "Cần đo tiếng ồn"
Scene B: "Cần kiểm tra độ rung"
~~~

Nếu A save trước và làm revision thành 3, B không nên ghi đè bằng cách bỏ điều kiện revision. B có thể:

1. Giữ raw input của mình.
2. Đọc snapshot revision 3 mới nhất.
3. Hiển thị hai phiên bản để so sánh.
4. Cho người dùng chọn merge, tạo note copy hoặc bỏ thay đổi.
5. Save một snapshot hợp lệ ở revision mới theo chính sách.

**Đừng dùng `updatedAt` của đồng hồ thiết bị làm thứ tự tuyệt đối** giữa nhiều process/thiết bị. Revision/commit policy mới là điều bảo vệ dữ liệu.

## 24. Hiệu năng khi sổ tay có nhiều ghi chú

### 24.1. Index cho danh sách

Room sample có:

~~~sql
SELECT * FROM notes
ORDER BY updated_at_ms DESC, id DESC;
~~~

Với vài trăm notes, cách này có thể đủ; với hàng chục nghìn notes, cần đánh giá:

- Projection chỉ chọn `id, title, updatedAt` cho list.
- Index phù hợp với ORDER BY và những điều kiện lọc thực tế.
- Phân trang (Paging hoặc keyset) khi list lớn.
- Không hiển thị toàn bộ body dài trong mỗi list row.
- Cache/preview có giới hạn, không đọc ảnh đính kèm vào mọi hàng.

`EXPLAIN QUERY PLAN` giúp kiểm tra SQLite query plan. **Index có chi phí ghi và dung lượng**, không phải càng nhiều càng tốt.

### 24.2. Tránh ghi DB mỗi lần recomposition

Compose và SwiftUI có thể đánh giá lại UI nhiều lần:

~~~text
render -> observe state
user event -> update raw input
Save event -> write DB
DB changed -> render updated state
~~~

Không làm:

~~~text
render -> write DB -> render -> write DB -> ...
~~~

vì vừa chậm vừa có thể tạo vòng lặp side effects.

### 24.3. Không chặn main thread bởi tác vụ nặng

- Room 2.x ví dụ dùng `suspend` DAO; tránh cho I/O blocking trực tiếp trong Composable.
- SwiftData sample dùng main-actor synchronous save cho văn bản nhỏ; với dữ liệu lớn, encode/attachment hoặc nhiều thao tác, cần thiết kế background processing/context hợp lệ và đồng bộ về UI.
- Không đưa network request vào transaction khi sổ tay bắt đầu hỗ trợ cloud sync.
- Không chạy encryption/compression ảnh lớn trên main thread.

### 24.4. Tìm kiếm toàn văn

Nếu notebook có tìm kiếm văn bản dài, SQLite Full Text Search hoặc hệ thống search index có thể hợp lý trên Android; trên iOS cần đánh giá giải pháp query/index tương ứng của data layer. Không mặc định `title.contains(keyword)` trong RAM sẽ hiệu quả với 100.000 notes.

### 24.5. Autosave và battery

Lưu mỗi ký tự có thể tạo nhiều transactions, invalidation của list và đụng storage liên tục. Với ứng dụng ghi chú:

- Debounce theo tốc độ gõ và độ quan trọng dữ liệu.
- Chỉ lưu khi dữ liệu thực thay đổi.
- Cân nhắc snapshot size/body text.
- Đo save latency, main-thread stalls, memory, startup time và battery trên thiết bị mục tiêu.

## 25. Bảo mật, quyền truy cập và sao lưu

### 25.1. App-private database là lớp bảo vệ, không tự là mã hóa tùy biến

Room/SwiftData giữ dữ liệu trong application storage theo nền tảng. Nhưng không nên suy ra:

- Mọi ghi chú đã được mã hóa bằng khóa riêng của app.
- Mọi thiết bị đều có cùng tính năng bảo vệ hardware.
- Dữ liệu tự được xóa an toàn khi user logout.
- Dữ liệu chắc chắn không được backup/restore.

Nếu ghi chú chứa dữ liệu y tế, khách hàng hay bí mật kinh doanh, cần xem xét **at-rest encryption, backup rules, access control, logging redaction, retention, screenshot policy và app sharing** theo threat model.

### 25.2. Không đặt token vào nội dung ghi chú

Notebook có thể được mở rộng thêm đăng nhập hoặc cloud sync, nhưng:

- Access/refresh token cần secure credential store phù hợp (Android Keystore-backed storage, iOS Keychain theo thiết kế).
- Không lưu token trong `NoteEntity.body`, `NoteRecord.body`, route argument, clipboard hoặc analytics.
- ID ghi chú không là chứng minh quyền; backend phải kiểm tra user/tenant khi thêm sync.

### 25.3. Backup và chuyển thiết bị

Sổ tay **được lưu cục bộ** không tự đồng nghĩa **đã sao lưu lên cloud**. Cần phân biệt:

| Tình huống | Điều cần xác định |
| --- | --- |
| App process chết | Dữ liệu commit vẫn đọc lại trong cùng app storage |
| Máy hết pin đột ngột | Phụ thuộc storage/journal/filesystem; test riêng |
| Người dùng uninstall app | Dữ liệu container có thể bị xóa theo chính sách OS |
| Người dùng cài lại app | Không mặc định ghi chú cũ xuất hiện nếu không restore |
| Android Auto Backup/iOS device backup | Tùy cấu hình và chính sách backup của app/OS |
| Chuyển điện thoại | Cần cơ chế restore/export/sync cụ thể |
| Clear app storage / erase simulator | Không phải process death, có thể xóa data |

### 25.4. Xóa ghi chú có thể là xóa dữ liệu thật

Khi thêm nút Delete, cần quyết định:

- Xóa ngay trong database hay dùng **trash/tombstone** để khôi phục?
- Nếu có attachment, xóa file/metadata như thế nào?
- Nếu có cloud sync, cần operation xóa phía server không?
- Nếu xóa nhầm, có thời hạn hoàn tác không?
- Nếu note đang mở ở scene khác, editor phản ứng thế nào?

**Một DELETE trong DB không tự hoàn thành quy trình retention/backup/sync**, nhất là khi dự án phát triển từ demo thành sản phẩm.

### 25.5. Các tài khoản khác nhau

Nếu notebook thêm multi-account:

~~~text
Account A -> Note N-A
Account B -> Note N-B
~~~

Phải gắn owner/account/tenant với note, query và storage policy phù hợp. Khi user đăng xuất A rồi đăng nhập B, không dùng cùng list query không filter khiến B đọc ghi chú A. Nếu có sync nền, không tự upload dữ liệu A bằng token B.

## 26. Đối chiếu Android Room và iOS SwiftData

Hai nền tảng giải quyết cùng yêu cầu nhưng có contract và lifecycle khác nhau.

| Yêu cầu | Android native | iOS native | Bất biến chung |
| --- | --- | --- | --- |
| Schema note | `@Entity NoteEntity` | `@Model NoteRecord` | ID, title, body, revision, timestamps |
| Kho thực tế | File SQLite do Room quản lý | Persistent store do SwiftData ModelContainer quản lý | Không dùng in-memory cho dữ liệu thật |
| Đọc theo ID | DAO `findById(noteId)` | `FetchDescriptor` theo UUID | Mở lại từ database, không từ ViewModel cũ |
| Tạo ghi chú | DAO `@Insert(ABORT)` | `ModelContext.insert` + save | Chỉ điều hướng sau commit |
| Cập nhật | SQL UPDATE có `WHERE revision` | Fetch/mutate model + explicit save | Không overwrite mù; hiểu giới hạn CAS |
| Quan sát list | `Flow` + StateFlow + Compose | `@Query` + SwiftUI | UI render snapshot, không sinh ghi DB do render |
| Trạng thái editor | ViewModel `MutableStateFlow` | SwiftUI `@State` | Raw input khác nội dung commit |
| Điều hướng | Navigation route và SavedStateHandle ID | NavigationStack với UUID | Không truyền body/token qua route |
| Lifecycle | Activity/ViewModel/process | Scene/View/process | Không dựa onDestroy/onDisappear để chắc save |
| Migration | Room schema version + migration | SwiftData schema evolution/plan | Giữ note ID và dữ liệu cũ |
| Xác minh process death | ADB/thiết bị không clear data | Terminate process không erase container | Đọc dữ liệu từ store sau cold start |
| Lưu trong background | WorkManager cho việc nền thích hợp, không thay local commit | BackgroundTasks cho việc nền thích hợp, không thay local commit | Saved chỉ sau persistent commit |

### 26.1. Hai lựa chọn native không có nghĩa code bắt buộc giống nhau

Trên Android, SQL UPDATE có điều kiện revision cho phép dùng **affected rows** như một compare-and-set ở tầng SQLite. SwiftData sample có kiểm tra revision nhưng **không bảo đảm atomic CAS cho nhiều contexts**. Khi so sánh hai sản phẩm, hãy đối chiếu **ngữ nghĩa**, không chỉ tên API.

### 26.2. Có cần thư viện đa nền tảng cho bài tập này không?

Không bắt buộc. Bài tập cố ý dùng API gốc để học lifecycle và persistence khác nhau. Nếu sau này muốn chia sẻ domain logic qua **Kotlin Multiplatform/Flutter/React Native**, vẫn phải xác định:

- Tầng nào quản lý database thực.
- Native lifecycle và background capabilities.
- Schema migration trên từng nền tảng.
- Đường đưa raw input qua bridge không làm mất generation/revision.
- Bảo mật account/tenant và dữ liệu nếu cần sync.

**Dùng một framework đa nền tảng không tự giải quyết process death persistence**: ranh giới local commit vẫn phải tồn tại.

## 27. Kiểm thử tự động: đúng dữ liệu sau mở store mới

### 27.1. Tầng kiểm thử

| Tầng | Nội dung | Vì sao quan trọng |
| --- | --- | --- |
| Domain/mapper unit test | ID ổn định, validation, status calculation | Chạy nhanh |
| Android Room DAO test | INSERT, read, conditional UPDATE, conflict | Xác minh SQL thực |
| Android repository integration test | Receipt sau commit, lỗi ghi, revision | Kiểm tra contract Save |
| iOS SwiftData repository test | Insert/save/fetch, error mapping, model evolution | Không phụ thuộc chỉ SwiftUI UI |
| UI test | Dirty/Saving/Saved/Error/Back guard | Kiểm tra người dùng thấy đúng |
| Process-death device test | Force-stop/terminate rồi cold-launch | Xác minh persistence thật |
| Migration test | Schema cũ → schema mới | Tránh mất ghi chú sau release |
| Privacy/backup test | Logout, restore, clear app data, multi-account | Phân biệt retention và isolation |

### 27.2. Android: kiểm thử bằng database có file

Một Room in-memory database có thể đủ để unit-test DAO, nhưng **không chứng minh dữ liệu còn sau khi tạo lại process/database instance**. Để kiểm thử persistence:

~~~text
Test setup:
  tạo một file DB riêng của test
  Repository A -> INSERT Note N, save revision 1
  đóng Database A

Test next phase:
  tạo Database B trỏ cùng file path
  Repository B -> findById(N)

Expect:
  title/body/revision/ID giống bản đã commit
~~~

Đối với test tự động, sử dụng một **test database file riêng biệt** trong môi trường app test, cleanup có kiểm soát khi kết thúc test. Không trỏ test xóa dữ liệu tới database thật của người dùng.

### 27.3. Android: kiểm thử conflict bằng DAO thật

~~~text
Given:
  Note N revision=2, body="X"

When:
  updateIfCurrent(N, expectedRevision=2, body="XA") -> 1 row
  updateIfCurrent(N, expectedRevision=2, body="XB") -> 0 row

Expect:
  N revision=3, body="XA"
  Không thấy "XB" bị ghi đè
~~~

Nếu test chỉ dùng fake DAO, nó có thể luôn trả 1 và bỏ sót lỗi SQL WHERE revision trong code production. Cần kiểm thử **câu UPDATE thật**.

### 27.4. iOS: kiểm thử với persistent ModelContainer

Ở mức ý tưởng:

~~~text
Test setup:
  tạo ModelContainer/ModelConfiguration trỏ một store tạm có tên riêng
  repository.createEmpty() -> N
  repository.saveExisting(N, title="A", body="B", expected=0)
  giải phóng contexts/container của phase 1

Test reopen:
  tạo container mới với cùng schema và store URL
  repository.load(N)

Expect:
  N, title="A", body="B", revision=1
~~~

Nếu test chỉ dùng `ModelConfiguration(isStoredInMemoryOnly: true)`, nó có thể chứng minh model mapping nhưng **không chứng minh persistence qua một container/process mới**. Khi setup và teardown trong test, cần đóng/giải phóng store phù hợp trước khi reopen, không đọc cùng một cache instance mà tự coi là khởi động mới.

### 27.5. Không giả lập process death bằng việc xóa toàn bộ state test

Một test làm:

~~~text
viewModel = null
viewModel = NewViewModel(fakeRepository)
~~~

chỉ chứng minh ViewModel mới đọc được **fakeRepository** còn sống. Muốn kiểm thử process death, phải:

- Tạo lại database/repository instance với store bền vững.
- Hoặc chạy kiểm thử end-to-end trên thiết bị sau khi process thật kết thúc.
- Không giữ singleton RAM của process cũ làm nguồn dữ liệu.

### 27.6. Fault injection cho lỗi lưu

Có thể inject **fake repository có khả năng trả lỗi** ở tầng ViewModel để kiểm tra UI giữ buffer; riêng kiểm thử transaction/storage phải tạo lỗi ở tầng DB thật theo cách test được.

~~~text
Given:
  UI title="Lần sửa mới", body="C"

When:
  repository.saveExisting ném lỗi I/O do fake

Expect:
  UI vẫn title="Lần sửa mới", body="C"
  phase=SaveFailed
  không xuất hiện "Đã lưu trên thiết bị"
~~~

### 27.7. Test trường hợp người dùng gõ trong lúc save

~~~text
t0: editor generation 4, raw="A"
t1: save snapshot generation 4 bắt đầu
t2: user gõ "AB", generation 5
t3: repository commit "A", trả revision 5

Expect:
  persistedRevision=5
  savedGeneration=4
  editGeneration=5
  UI vẫn Dirty, raw="AB"
~~~

Đây là phép thử quan trọng khi bổ sung autosave/background write, dù sample SwiftData synchronous đơn giản không có khoảng await trong save.

## 28. Ma trận 52 trường hợp nghiệm thu

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| NB-01 | Cài app lần đầu | Tạo persistent store, list rỗng sau load thành công |
| NB-02 | Tạo ghi chú rỗng | Insert thành công, có ID ổn định |
| NB-03 | Bấm Create liên tiếp | Không tạo duplicate ngoài ý định người dùng |
| NB-04 | Insert gặp lỗi | Không navigate tới ID chưa commit |
| NB-05 | Nhập tiêu đề và body | UI Dirty, database chưa tự đổi nếu đang dùng manual-save |
| NB-06 | Bấm Save thành công | Receipt mới, UI Saved |
| NB-07 | Bấm Save khi không có thay đổi | Không tăng revision vô ích |
| NB-08 | Save đang chạy, người dùng sửa thêm | Receipt snapshot cũ không làm UI Saved sai |
| NB-09 | Save ném exception | Giữ input, UI SaveFailed |
| NB-10 | Mất kết nối mạng | Lưu local vẫn hoạt động, không phụ thuộc API |
| NB-11 | Đóng editor sau khi Saved | Mở lại đúng dữ liệu |
| NB-12 | Process kill sau Saved | Cold start đọc lại đúng ghi chú |
| NB-13 | Process kill khi Dirty chưa Save | Store giữ bản commit gần nhất, không hứa raw mới còn |
| NB-14 | Process kill giữa save | Reopen xác định phiên bản theo commit thật |
| NB-15 | Android xoay màn hình | UI trạng thái hợp lý, không bị coi là test persistence đầy đủ |
| NB-16 | Android cold start từ launcher | List đọc Room DB file, không dựa ViewModel cũ |
| NB-17 | Android tạo database in-memory trong test | Không nhầm test này là chứng minh persistence |
| NB-18 | Android dùng pm clear | Nhận diện đây là clear data, không phải process death |
| NB-19 | Android insert trùng primary key | ABORT/conflict đúng, không REPLACE bất ngờ |
| NB-20 | Android cập nhật revision hiện hành | affectedRows=1, revision tăng một |
| NB-21 | Android cập nhật revision cũ | affectedRows=0, không overwrite |
| NB-22 | Android query ID không tồn tại | Missing, không báo loading vô hạn |
| NB-23 | Android query Flow phát danh sách mới | UI đổi theo snapshot, không tạo DB mới từ render |
| NB-24 | Android navigation route theo noteId | Không truyền body lớn/PII qua route |
| NB-25 | Android SavedStateHandle chỉ giữ ID | Editor fetch database sau ViewModel recreation |
| NB-26 | Android Room schema v1 → v2 | Ghi chú cũ và revision còn, isPinned có default |
| NB-27 | Thiếu Room migration | Không xóa dữ liệu bằng fallback destructive mặc định |
| NB-28 | Android database file full/I/O lỗi | Không báo Saved; giữ raw input |
| NB-29 | iOS persistent ModelContainer | Dữ liệu save xuất hiện sau khi tạo container mới |
| NB-30 | iOS in-memory container | Test biết dữ liệu không có cam kết qua process death |
| NB-31 | iOS @Query list sau insert | Hiển thị ID mới khi store/UI cập nhật |
| NB-32 | iOS tạo mới nhưng save ném lỗi | Không push navigation |
| NB-33 | iOS editor mở theo UUID | FetchDescriptor đọc đúng NoteRecord |
| NB-34 | iOS sửa @State buffer trước Save | SwiftData @Model không bị mutate ngoài ý định |
| NB-35 | iOS ModelContext.save thành công | UI Saved, revision tăng |
| NB-36 | iOS ModelContext.save thất bại | UI báo SaveFailed, không reset buffer |
| NB-37 | iOS terminate process rồi mở lại | Dữ liệu commit còn trong store |
| NB-38 | iOS two-scene cùng sửa note | Phát hiện/thiết kế chính sách lost update đúng phạm vi |
| NB-39 | iOS onDisappear không chạy trước kill | Dữ liệu vẫn đúng theo commit trước đó |
| NB-40 | iOS app nâng model schema | Migration giữ ID, title/body/revision |
| NB-41 | Font lớn trên Android | Nút Save, status và input không bị cắt |
| NB-42 | Dynamic Type trên iOS | Có thể chỉnh sửa/đọc nội dung thuận tiện |
| NB-43 | TalkBack/VoiceOver | Phân biệt Dirty/Saved/Error bằng nhãn |
| NB-44 | Thay đổi thứ tự list sau Save | Link vẫn mở đúng ID, không theo row index |
| NB-45 | Ghi chú có tiếng Việt và emoji | Lưu/đọc đúng Unicode |
| NB-46 | Body dài hàng chục nghìn ký tự | Không bị cắt âm thầm; UI/performance được đo |
| NB-47 | App backup/restore | Kết quả theo policy rõ, không nhầm với process death |
| NB-48 | User uninstall app | Không tự hứa mọi local note được giữ |
| NB-49 | Account A logout rồi B login (mở rộng) | Không để B thấy notes A |
| NB-50 | Schema migration bị lỗi | Không show list rỗng giả; có đường phục hồi |
| NB-51 | Note bị xóa trong editor ở scene khác | UI Missing/Conflict, không tạo note mới âm thầm |
| NB-52 | Test set raw body chưa Save rồi kill | PASS dựa store thực và nhãn UI, không dựa snapshot RAM |

### 28.1. Nguyên tắc đánh giá PASS

Không dùng điều kiện **“app không crash”** làm tiêu chí duy nhất. Với mỗi ca, nên kiểm tra:

- **noteId** vẫn đúng hoặc được báo missing rõ ràng.
- **revision** sau mỗi lần commit có giá trị chính xác.
- **title/body** được đọc từ database mới, không từ UI cache.
- **Save status** không xuất hiện trước receipt.
- **Dữ liệu chưa save** được phân biệt với dữ liệu đã commit.
- **Migration** giữ dữ liệu cũ và không tạo store rỗng giả.

### 28.2. Kiểm thử trên thiết bị thật vẫn cần thiết

Automated unit tests rất hữu ích, nhưng không đủ chứng minh:

- Android bị OS kill khi background trên thiết bị RAM thấp.
- iOS app bị terminate và mở lại với model container hiện hành.
- Tệp DB/backup/permission hoạt động đúng theo thiết bị và OS target.
- Bàn phím, TalkBack/VoiceOver, kích thước font và thao tác Back có UX đúng.

Kết hợp **test repository với persistent store + device/manual lifecycle test** để có bằng chứng đáng tin hơn.

## 29. Những sai lầm thường gặp

**“Ghi chú vẫn còn sau khi xoay màn hình tức là đã lưu bền vững.”** Sai. Xoay màn hình có thể giữ ViewModel; phải thử process death và đọc lại database.

**“`rememberSaveable` là database.”** Sai. Saved UI state có giới hạn khác và không thay một local commit.

**“SwiftUI `@State` sẽ tự lưu mọi chữ vào SwiftData.”** Sai. Chỉ đúng khi có logic persistence phù hợp; @State bản thân không phải store.

**“Dùng SwiftData `@Model` tức là đã commit.”** Sai. Model có thể có unsaved changes; cần biết context save/autosave contract.

**“Room sẽ lưu khi Activity onDestroy.”** Sai. Room lưu khi DAO/transaction được gọi và commit; onDestroy không được bảo đảm trước mọi process death.

**“`onDisappear` trên iOS luôn là điểm save cuối.”** Sai. Callback lifecycle không là giao dịch bền vững và có thể không chạy trước mọi lần terminate.

**“Chỉ cần UUID mới mỗi lần Save.”** Sai. Muốn cập nhật cùng note, phải giữ ID ổn định; UUID mới mỗi lần tạo bản ghi khác.

**“Lưu NoteEntity trong Bundle/nav route là đủ.”** Sai. Dữ liệu lớn, nhạy cảm và state có phạm vi khác. Route chỉ nên giữ ID.

**“Sau khi bấm Save có thể hiện Saved ngay.”** Sai. Cần đợi repository commit trả thành công.

**“Kotlin coroutine được launch nghĩa là write đã xong.”** Sai. Launch chỉ bắt đầu work; có thể bị cancel trước commit.

**“`ModelContext.insert` đã là save bền vững.”** Sai. Cần thực hiện save/đúng policy context.

**“Room `@Update` mặc định phát hiện mọi lost update.”** Sai. Cần conditional revision hoặc cơ chế concurrency rõ.

**“SwiftData check revision rồi save luôn là atomic CAS ở mọi context.”** Sai. Đây là guard ở app layer; nhiều contexts/process cần điều phối/merge đúng.

**“Cứ dùng REPLACE là hết lỗi tạo note trùng.”** Sai. Nó có semantics khác UPDATE và có thể reset revision hoặc ảnh hưởng quan hệ.

**“Ghi chú đã Saved nhưng chưa backup lên cloud nghĩa là đã có ở mọi thiết bị.”** Sai. Local persistence khác cloud backup/sync.

**“Khi save lỗi nên reset editor về ghi chú cũ.”** Không nên mặc định. Điều này có thể xóa raw input chưa lưu; cần giữ buffer/cho người dùng quyết định.

**“Nếu dữ liệu load lỗi thì hiển thị danh sách trống.”** Sai. Phải phân biệt Ready(empty) với LoadFailed.

**“Nếu process chết giữa save, lần sau luôn phải có nội dung mới.”** Không chắc. Phải đọc store để biết transaction đã commit hay chưa.

**“In-memory database test chứng minh dữ liệu sẽ còn qua process death.”** Sai. Cần file-backed store hoặc device test thực.

**“Dùng `adb shell pm clear` để kiểm thử process death.”** Sai. Lệnh đó xóa app data.

**“Android force-stop và OS-initiated kill giống nhau ở mọi thứ.”** Sai. Đặc biệt ảnh hưởng background scheduling; dùng nhiều loại test.

**“iOS force-quit và scene disappear giống nhau.”** Sai. Những đường vòng đời này có semantics khác nhau.

**“Thêm cột Room không cần migration nếu Kotlin có default.”** Không được mặc định. DB schema và generated code phải khớp và có migration.

**“SwiftData tự hiểu mọi đổi tên/xóa cột nên không cần test.”** Sai. Migration cần kế hoạch và fixture theo phiên bản.

**“Có app-private database nghĩa là đã mã hóa phù hợp mọi dữ liệu nhạy cảm.”** Không mặc định. Cần threat model và storage/backup/security policy.

**“Một noteId khó đoán là đủ để cấp quyền cho mọi tài khoản.”** Sai. Phải có owner/tenant/authorization riêng nếu dùng nhiều người dùng.

**“Lưu mỗi ký tự qua database không có chi phí.”** Sai. Có chi phí I/O, invalidation, năng lượng và concurrency.

**“Nếu @Query phát dữ liệu thì phải tự gọi Save lại.”** Sai. Observation không phải event yêu cầu ghi.

**“Khi người dùng sửa trong lúc save, receipt nào cũng cho phép hiển thị Saved.”** Sai. Receipt chỉ áp cho snapshot generation đã gửi.

**“Xóa note khỏi list đồng nghĩa xóa luôn backup và attachment.”** Sai. Cleanup/retention/remote sync cần chính sách riêng.

## 30. Quy trình triển khai và checklist hoàn thành

### 30.1. Quy trình 15 bước

1. **Chốt contract:** Save là local commit; Synced/CloudBackup thuộc chức năng khác.
2. **Thiết kế Note:** ID ổn định, title/body/revision/timestamps.
3. **Chọn persistence đúng nền tảng:** Room file-backed cho Android, SwiftData persistent store cho iOS 17+.
4. **Khai báo schema** và giữ lịch sử migration.
5. **Viết repository** với create/read/update và receipt/error có kiểu rõ.
6. **Dùng ID trong navigation**, không đưa body vào route.
7. **Tách editor buffer khỏi persisted model**; quy định Clean/Dirty/Saving/Saved/Error.
8. **Chụp snapshot khi save**, không đọc nội dung khác mỗi lần callback.
9. **Commit và đợi receipt** trước khi hiển thị Saved.
10. **Chặn save chồng lấn** trong một editor, phát hiện revision conflict.
11. **Guard khi rời màn hình** nếu có nội dung Dirty.
12. **Đọc lại DB sau cold start/process death**, không dựa vào state cũ.
13. **Thử migration từ store có dữ liệu**, không destructive.
14. **Kiểm tra hiệu năng, bảo mật, accessibility** và backup policy.
15. **Nghiệm thu trên emulator/simulator + thiết bị mục tiêu** với các lỗi ghi có kiểm soát.

### 30.2. Checklist Android Room

- [ ] Đúng Room major version, Kotlin/KSP/AGP compatibility.
- [ ] Entity có primary key ổn định và schema version được kiểm soát.
- [ ] DAO INSERT dùng conflict strategy có chủ đích.
- [ ] DAO UPDATE dùng ID + expected revision.
- [ ] Repository trả receipt sau thao tác database thành công.
- [ ] File-backed RoomDatabase, không dùng in-memory cho app thật.
- [ ] DB instance thuộc owner phù hợp, không tạo khi Compose render.
- [ ] Compose list observe Room Flow qua lifecycle.
- [ ] Editor ViewModel nhận noteId và đọc lại DB khi tạo.
- [ ] Editor buffer và editGeneration được tách với persisted revision.
- [ ] Không dùng onDestroy làm cơ chế lưu duy nhất.
- [ ] Có test process death không clear app storage.
- [ ] Có migration test khi thêm cột hoặc sửa schema.

### 30.3. Checklist iOS SwiftData

- [ ] Deployment target hỗ trợ SwiftData (iOS 17+).
- [ ] @Model có stable ID và field semantics rõ.
- [ ] App dùng persistent ModelContainer, không in-memory ngoài test.
- [ ] ModelContext save rõ ràng tại mốc UI hứa dữ liệu đã lưu.
- [ ] Editor raw input dùng @State/value snapshot, không mutate model tùy tiện trước save.
- [ ] Tạo ghi chú thành công rồi mới navigation.
- [ ] Danh sách @Query đọc từ store.
- [ ] Editor fetch bằng UUID trong process mới.
- [ ] Lỗi save giữ nguyên raw editor buffer.
- [ ] Context ownership/concurrency/merge có kiểm thử nếu nhiều scene.
- [ ] Không dùng onDisappear làm bảo đảm cuối cùng.
- [ ] Có persistent store reopen test và migration fixture.

### 30.4. Checklist UX và dữ liệu

- [ ] “Đã lưu trên thiết bị” chỉ xuất hiện sau commit receipt.
- [ ] “Có thay đổi chưa lưu” xuất hiện khi raw buffer khác snapshot commit.
- [ ] Có trạng thái Saving rõ và không gửi hai save cùng lúc.
- [ ] SaveFailed/Conflict/Missing không bị hiển thị như danh sách rỗng.
- [ ] Nhấn Back khi Dirty có guard/UX hợp lý.
- [ ] Tiêu đề/nội dung tiếng Việt, emoji, chuỗi dài được lưu đúng.
- [ ] Nút/nhãn trạng thái có accessibility và font scaling.
- [ ] Không coi local note là đã backup lên cloud.
- [ ] Dữ liệu nhạy cảm có backup/logging/retention policy.
- [ ] Sau process death và mở lại, chính dữ liệu từ DB được xác minh.

## 31. Bài tập thực hành

### Bài tập 1 — Chọn ranh giới bền vững

Ứng dụng có các dữ liệu:

~~~text
A. Ghi chú đã bấm Lưu hôm qua
B. Nội dung người dùng vừa gõ 2 ký tự, chưa Save
C. ID ghi chú đang mở
D. Vị trí con trỏ và scroll trong editor
E. Lịch sử chỉnh sửa cần đọc lại sau restart
F. Trạng thái "Đang lưu..." hiện ở UI
~~~

Hãy chọn **Room/SwiftData**, **ViewModel/@State** hoặc **navigation/saved state** cho từng loại. Vì sao E không nên chỉ nằm trong `rememberSaveable` hay `@State`?

### Bài tập 2 — ID ổn định

Người dùng tạo note N, chỉnh sửa ba lần. Một lập trình viên tạo UUID mới trong hàm Save.

1. Có bao nhiêu bản ghi có nguy cơ tồn tại sau ba lần Save?
2. Khi nào nên cấp ID?
3. Sau cold start, editor tìm đúng ghi chú bằng cách nào?
4. Vì sao không dùng vị trí thứ ba trong danh sách làm identity?

### Bài tập 3 — Viết DAO Room

Hãy viết Room DAO có:

- `insert(note)` với `OnConflictStrategy.ABORT`.
- `findById(id)` dạng suspend.
- `observeAll()` trả Flow, sort theo `updated_at_ms DESC`.
- `updateIfCurrent` chỉ ghi khi `revision = expectedRevision` và tăng revision.

Giải thích affectedRows=0 và lý do không ghép title/body của user trực tiếp vào SQL string.

### Bài tập 4 — Lost update trên Android

~~~text
Note N revision=3, body="A"
Editor 1 đọc revision=3, sửa thành "AB"
Editor 2 đọc revision=3, sửa thành "AC"
Editor 1 commit thành revision=4
Editor 2 cố commit expectedRevision=3
~~~

Hãy xác định kết quả UPDATE của editor 2, trạng thái editor 2 và vì sao không được tự đổi expectedRevision thành 4 rồi overwrite.

### Bài tập 5 — Save snapshot cũ trong lúc đang gõ

~~~text
t0: raw input "A", generation 10
t1: Save snapshot "A", gen=10
t2: user gõ "AB", generation 11
t3: repository trả Saved(revision=6) cho snapshot "A"
~~~

Hỏi:

- `persistedRevision` mới là bao nhiêu?
- `savedGeneration` và `editGeneration` lần lượt là bao nhiêu?
- UI nên hiện Saved hay Dirty?
- Lần lưu tiếp theo phải dùng expected revision nào?

### Bài tập 6 — Process death không phải Activity recreation

Người học thử xoay màn hình Android và ghi chú vẫn còn. Họ kết luận Room lưu đúng.

Hãy thiết kế thử nghiệm **lưu → kết thúc process không xóa data → mở lại** bằng database có tệp và xác minh từ repository mới. Lệnh `pm clear` có phù hợp không? Vì sao force-stop còn có những ý nghĩa khác với OS kill?

### Bài tập 7 — Save lỗi do thiết bị hết dung lượng

Người dùng gõ nội dung mới nhưng Room `UPDATE` ném lỗi I/O. Hãy mô tả:

1. UI status hợp lý.
2. Có được đặt Saved không?
3. Có được xóa editor buffer để làm màn hình trở về bản commit cũ không?
4. Sau khi user dọn dung lượng, làm sao thử lại an toàn?

### Bài tập 8 — Room schema migration

Database version 1 có ghi chú N:

~~~text
id=N
title="Kế hoạch"
body="Ngày mai kiểm tra máy"
revision=5
~~~

Version 2 thêm `isPinned BOOLEAN NOT NULL DEFAULT 0`. Hãy trình bày:

- Entity mới và schema version.
- SQL migration.
- Những dữ liệu nào phải giữ nguyên.
- Cách test migration bằng version 1 DB có tệp.
- Vì sao destructive fallback là lựa chọn nguy hiểm.

### Bài tập 9 — SwiftData @Model và save

Hãy khai báo `NoteRecord` có ID, title, body, revision và timestamps. Sau đó mô tả thứ tự:

~~~text
modelContext.insert(record)
modelContext.save()
list navigation by UUID
~~~

Điểm nào xác nhận bản ghi đã commit? Nếu save thất bại, ứng dụng có nên navigate và nói “Đã lưu” không?

### Bài tập 10 — Vì sao SwiftUI @State không bảo vệ nội dung qua process death?

Một SwiftUI editor có:

~~~swift
@State private var body = ""
~~~

Người dùng nhập “ABC”, sau đó hệ điều hành kết thúc app. Hãy giải thích vì sao không thể hứa “ABC sẽ còn” nếu không có persistent commit. `@SceneStorage` có thể giúp gì và giới hạn của nó là gì?

### Bài tập 11 — Tránh autosave không chủ đích trong SwiftData

Editor dùng `@Bindable var note: NoteRecord` với TextField cập nhật trực tiếp `note.body`. Sản phẩm lại nói “Chỉ lưu khi người dùng bấm Save”.

Hãy chỉ ra mâu thuẫn giữa **model mutation/change tracking/autosave** và contract UI. Thiết kế lại với buffer độc lập, explicit save và receipt.

### Bài tập 12 — Hai ModelContexts cùng ghi

Hai cửa sổ iPad đều fetch note N revision 4, sửa khác nhau rồi gọi save. Một lập trình viên nói: “Tôi đã `guard record.revision == expectedRevision` nên chắc chắn không bao giờ lost update.”

Hãy giải thích vì sao đây chưa phải **atomic database CAS**. Nêu ít nhất hai phương án bổ sung khi ứng dụng cần nhiều writer thật sự.

### Bài tập 13 — Persistent ModelContainer test

Một test SwiftData chỉ dùng `ModelConfiguration(isStoredInMemoryOnly: true)`, insert N rồi đọc lại trong cùng context. Test PASS.

Hãy thiết kế test tốt hơn với **persistent store tạm**, tạo context/container mới và fetch lại theo UUID. Vì sao test in-memory chưa chứng minh dữ liệu qua process death?

### Bài tập 14 — Mở lại sau một lần Save thành công

Cho dữ liệu:

~~~text
noteId: N
title:  "Sổ tay"
body:   "Lần lưu A"
revision: 2
~~~

Người dùng sửa thành **“Lần chưa lưu B”**, process chết, rồi cold start. Hãy chỉ ra:

1. Nội dung nào được phép khẳng định sẽ còn?
2. UI lấy ID từ đâu?
3. Khi mở editor, repository làm gì?
4. Nếu UI state restoration hiện B, có thể coi B đã được commit không?

### Bài tập 15 — Thiết kế autosave bằng debounce

Bạn muốn autosave sau khi người dùng dừng gõ 800 ms.

~~~text
generation 1: "A"     t=0 ms
generation 2: "AB"    t=300 ms
generation 3: "ABC"   t=700 ms
~~~

1. Nếu không có input mới, thời điểm sớm nhất có thể bắt đầu save là khi nào theo debounce?
2. Nếu process chết ở t=1.200 ms, nội dung “ABC” có được bảo đảm đã commit chưa?
3. Nếu save gen=3 bắt đầu, user gõ gen=4, receipt gen=3 phải cập nhật trạng thái thế nào?
4. Cần làm gì khi save gặp lỗi đĩa?

### Bài tập 16 — Phân biệt local save với cloud sync

Notebook sẽ thêm tính năng đồng bộ nhiều thiết bị. Thiết kế các trạng thái:

~~~text
Dirty
LocalSaving
LocalSaved / PendingSync
Uploading
Synced
NeedsAuth
Conflict
~~~

Sự kiện nào cho phép chuyển thành **LocalSaved**, sự kiện nào cho phép chuyển thành **Synced**? Tại sao không được để một nút “Đã lưu” mơ hồ cho cả hai kết quả?

### Bài tập 17 — Privacy và nhiều tài khoản

Ứng dụng có note N của account A. Người dùng logout A rồi login B trên cùng thiết bị.

Hãy thiết kế owner field hoặc database isolation, truy vấn theo tenant/account, chính sách giữ/xóa local notes, backup và quy tắc không đồng bộ N bằng token B.

### Bài tập 18 — Kế hoạch QA

Lập ít nhất 12 test cases chia bốn nhóm:

- Android Room/repository.
- iOS SwiftData/repository.
- Lifecycle/process death và migration.
- UX/accessibility/security.

Mỗi ca ghi **Given–When–Expect**, nêu tầng kiểm thử (unit/integration/device) và xác định rõ **bằng chứng từ database**. Không chấp nhận chỉ nói “Không crash”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** A/E thuộc persistent store nếu cần bền vững; B thuộc UI input state cho đến khi commit; C là navigation identity nhẹ; D là UI state; F là derived/editor UI state. History E cần schema lưu version/revisions, không chỉ state RAM.

**Bài 2:** Có nguy cơ tạo ba records hoặc nhiều hơn tùy cách Save được gọi. Tạo ID một lần khi Create, update theo ID sau đó. Cold start đọc list/route ID rồi repository fetch. Row index không ổn định khi sort/insert/delete.

**Bài 3:** DAO dùng @Insert(ABORT), @Query SELECT theo ID, Flow SELECT ORDER BY, và UPDATE ... WHERE id=:id AND revision=:expectedRevision với revision=revision+1. affectedRows=0 là missing/conflict; bind parameters ngăn SQL injection và encoding lỗi.

**Bài 4:** Editor 2 được affectedRows=0, phải giữ raw input và báo conflict. Nếu tự tăng expectedRevision để overwrite, nội dung AB của editor 1 có thể biến mất không báo trước.

**Bài 5:** persistedRevision=6, savedGeneration=10, editGeneration=11, UI Dirty vì “AB” chưa được commit; lần Save tiếp theo phải dùng expectedRevision=6.

**Bài 6:** Xoay màn hình chỉ test recreation. Cần insert/save vào file-backed DB rồi terminate process, mở app từ launcher và repository mới fetch ID. pm clear xóa data; force-stop ảnh hưởng cơ chế nền khác OS kill, nên cần nhiều kiểu thử.

**Bài 7:** SaveFailed, không Saved, giữ buffer, cho thử lại với revision vẫn hợp lệ sau khi khắc phục nguyên nhân; nếu người khác đã sửa, phải xử lý conflict thay vì overwrite.

**Bài 8:** Version tăng 2, thêm cột/default và manual migration ALTER TABLE, giữ N/title/body/revision, isPinned=false. Dùng exported schema/real DB migration test; destructive fallback có thể xóa ghi chú thật.

**Bài 9:** @Model có UUID, title/body/revision/timestamps. Sau insert cần explicit ModelContext.save() thành công trước khi gọi commit; save thất bại không navigate/hiển thị Saved.

**Bài 10:** @State là UI memory. SceneStorage có thể hỗ trợ một số state restoration nhỏ trong những điều kiện nhất định, không thay store bền vững. Cần explicit save hoặc autosave commit.

**Bài 11:** @Bindable sửa trực tiếp tracked model, framework có thể autosave trước khi người dùng bấm Save. Dùng @State buffer và repository fetch/mutate/save rõ ràng, UI chỉ Saved theo receipt.

**Bài 12:** Hai contexts có thể cùng fetch R rồi save, check-before-write không phải atomic CAS. Có thể thiết kế single-writer coordinator/actor trong phạm vi app, kiểm thử merge policy/context, và dùng persistence có conditional transaction/version hoặc backend revision khi cần concurrency chặt.

**Bài 13:** Tạo store tạm có URL cụ thể, repository A save N; giải phóng A, container B mở cùng store và fetch N. In-memory test có thể chỉ đọc từ dữ liệu RAM trong cùng process.

**Bài 14:** “Lần lưu A” ở revision 2 là nội dung đã commit; B chưa được bảo đảm. ID lấy từ list/database/route; repository fetch theo ID. State restoration hiện B không phải chứng cứ B được commit.

**Bài 15:** Lần gõ cuối ở t=700, nếu debounce 800ms và không có input mới, save có thể bắt đầu **t=1.500ms**. Process chết lúc t=1.200ms nên “ABC” chưa được autosave bởi lịch debounce đó. Receipt gen=3 không làm gen=4 thành Saved; lỗi đĩa giữ raw buffer và báo SaveFailed.

**Bài 16:** LocalSaved sau DB commit thành công; Synced sau ACK/backend reconciliation hợp lệ cho đúng note revision. Một nhãn duy nhất dễ khiến người dùng tưởng dữ liệu đã lên cloud trong khi chưa có mạng.

**Bài 17:** Note có owner account/tenant hoặc store được phân vùng; mọi query và sync kiểm tra scope. Khi logout bảo vệ notes cũ theo retention, không để B đọc hay upload N bằng credential B, dù app local còn database.

**Bài 18:** Room DAO/test migration và SwiftData persistent store test cần storage thực; UI state có thể dùng fake repository; process death, OS routing, keyboard/accessibility cần device/simulator. PASS có ID/revision/title/body trong DB và trạng thái UI đúng.

</details>

## 32. Tài liệu tham khảo và hướng phát triển tiếp

Để triển khai project trên phiên bản công cụ thực tế, nên đối chiếu tài liệu chính thức:

1. **Android Developers — Save data in a local database using Room:** https://developer.android.com/training/data-storage/room
2. **Android Developers — Access data using Room DAOs:** https://developer.android.com/training/data-storage/room/accessing-data
3. **Android Developers — Save UI states:** https://developer.android.com/topic/libraries/architecture/saving-states
4. **Android Developers — Room releases:** https://developer.android.com/jetpack/androidx/releases/room
5. **Apple Developer — SwiftData:** https://developer.apple.com/documentation/swiftdata
6. **Apple Developer — ModelContainer:** https://developer.apple.com/documentation/swiftdata/modelcontainer
7. **Apple Developer — ModelContext:** https://developer.apple.com/documentation/swiftdata/modelcontext
8. **Apple Developer — SwiftUI State:** https://developer.apple.com/documentation/swiftui/state

Khi đối chiếu code, cần kiểm tra:

- Android: **Room 2.x hay Room 3.x**, Kotlin/KSP/AGP, Compose/lifecycle, navigation version, schema migration.
- iOS: **deployment target iOS 17+** cho SwiftData, model schema, ModelContainer configuration, concurrency và device OS.
- Cả hai: **bản ghi đã commit có được đọc lại từ persistent store mới không**, không chỉ liệu màn hình đang mở có giữ cùng một chuỗi ký tự.

### 32.1. Hướng mở rộng của Native Notebook

Sau khi hoàn thành yêu cầu của bài, có thể phát triển thành một app đầy đủ hơn:

1. **Tìm kiếm và sắp xếp:** Room query/index và SwiftData predicate/sort descriptor.
2. **Pinned notes:** migration thêm isPinned, giữ dữ liệu cũ.
3. **Trash/undo:** không xóa dữ liệu vĩnh viễn ngay khi user nhấn Delete.
4. **Autosave:** debounce có generation, retry save lỗi và kiểm thử process death.
5. **Đính kèm ảnh/tệp:** file storage + metadata DB, xử lý file mồ côi sau crash.
6. **Khóa ghi chú:** bảo vệ nội dung nhạy cảm bằng policy mã hóa/thiết bị.
7. **Cloud sync:** tách LocalSaved và Synced, stable operation ID, conflict resolution.
8. **Multiwindow:** kiểm soát nhiều editors/contexts, chính sách merge, không mất ghi chú.
9. **Export/backup:** cho phép người dùng chuyển thiết bị mà không nhầm với process persistence.

Mỗi hướng mở rộng thêm một ranh giới tin cậy mới. Không đánh đồng việc làm ra một màn hình Save đơn giản với việc đã có đầy đủ cơ chế khôi phục, bảo mật và đồng bộ đa thiết bị.

## Tổng kết

**Lưu bản nháp vào Room và SwiftData rồi mở lại sau khi tiến trình đã kết thúc** là bài thực hành về **persistent commit và phân chia trách nhiệm trạng thái**, không chỉ là viết một màn hình nhập văn bản. Trên Android, **Room/SQLite** giữ ghi chú trong database file, DAO đọc/ghi theo ID và **conditional revision update** giúp phát hiện bản sửa cũ; Compose/ViewModel cung cấp raw editor state và chỉ hiển thị **Saved** sau receipt. Trên iOS, **SwiftData @Model, ModelContainer, ModelContext và @Query** giúp tạo, lưu, quan sát và fetch lại ghi chú; **@State buffer riêng và explicit save** giúp xác định thời điểm ứng dụng có thể hứa “Đã lưu trên thiết bị”. Ở cả hai nền tảng, **ID ghi chú phải ổn định qua mọi lần sửa**, navigation chỉ mang định danh, và lần mở app sau process death **đọc lại dữ liệu từ persistent store**, không dựa vào process cũ hoặc một callback vòng đời có thể không xảy ra. Nếu save lỗi hoặc app bị kết thúc khi dữ liệu chưa commit, phải báo/khôi phục đúng theo kết quả thực chứ không giả vờ đã lưu; nếu có nhiều editor, cần thiết kế conflict và giới hạn concurrency rõ. Việc hoàn thành bài được chứng minh bằng **ghi chú giữ nguyên ID, title, body và revision qua một lần kết thúc process rồi mở lại**, cộng với kiểm thử lỗi lưu, migration và UX Dirty/Saved nhất quán.
