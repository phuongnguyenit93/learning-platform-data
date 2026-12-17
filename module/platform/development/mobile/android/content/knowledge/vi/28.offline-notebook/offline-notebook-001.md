# Dùng nguồn cục bộ làm nguồn đọc chính của giao diện

Người học mở ứng dụng sổ tay Android trên tàu điện không có mạng. Các ghi chú đã từng được lưu vẫn phải xuất hiện, người học vẫn đọc và sửa được chúng. Khi mạng trở lại, ứng dụng gửi những thay đổi còn chờ lên máy chủ và cập nhật những thay đổi từ thiết bị khác. Nếu màn hình chỉ gọi API mỗi khi được mở, người dùng sẽ thấy spinner, lỗi kết nối hoặc danh sách rỗng giả ngay cả khi dữ liệu đã nằm trong điện thoại.

Đối với ứng dụng **offline-first**, một lựa chọn kiến trúc cốt lõi là: **giao diện đọc từ nguồn cục bộ đã được lưu bền vững**, điển hình là **Room**, thay vì dùng phản hồi HTTP trực tiếp làm dữ liệu hiển thị. Repository và WorkManager có trách nhiệm đưa thay đổi từ mạng vào nguồn cục bộ, còn ViewModel và Jetpack Compose chỉ quan sát nguồn đó.

Bài thuộc chương **Sổ tay ngoại tuyến** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel và luồng dữ liệu**, lưu bằng **Room**, đồng bộ khi mất mạng và xử lý nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Trọng tâm bài này là **dùng nguồn cục bộ làm nguồn đọc chính của giao diện**. Thiết kế hàng đợi, retry và xử lý xung đột được đưa vào để giải thích cách bảo toàn lựa chọn ấy, không phải để biến màn hình thành một trình quản lý giao thức mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác ý nghĩa của **local source of truth cho các lượt đọc UI** và phân biệt với quyền quyết định cuối cùng của server về xung đột nhiều thiết bị.
2. Vẽ luồng **Room DAO → Repository Flow → ViewModel StateFlow → Compose** và luồng đồng bộ **API → Repository → Room**.
3. Tạo các Entity, DAO và Repository Kotlin tối giản để danh sách/chi tiết ghi chú có thể hiển thị ngay khi không có kết nối mạng.
4. Ghi một thay đổi nội bộ và **outbox** trong cùng Room transaction, không phụ thuộc HTTP thành công mới hiển thị bản đã lưu.
5. Phân biệt **Loading ban đầu**, **Ready rỗng thật**, **dữ liệu cache cũ**, **đang đồng bộ**, **lỗi mạng** và **lỗi đọc database**.
6. Hiểu vì sao Worker cần kiểm tra phiên bản bản ghi, sửa/xóa ngoại tuyến và tránh ghi đè thay đổi chưa đồng bộ bằng dữ liệu server cũ.
7. Kiểm thử việc đọc ngay khi offline, khi mạng thất bại, khi đồng bộ thành công, khi xoay màn, và khi có xung đột.
8. Nhận ra các dấu hiệu kiến trúc sai như màn Compose tự gọi Retrofit rồi thay toàn bộ danh sách, hoặc xóa Room trước khi fetch API.

## 2. “Nguồn cục bộ làm nguồn đọc chính” nghĩa là gì?

Trong bài, **nguồn cục bộ** là dữ liệu đã được ứng dụng lưu trên thiết bị (Room database). **Nguồn đọc chính của UI** nghĩa là: khi màn danh sách hoặc chi tiết cần dữ liệu, nó quan sát Room qua Repository thay vì chờ một lần gọi server để lấy danh sách mới.

~~~mermaid
flowchart TD
    A["Jetpack Compose"] -->|"collectAsStateWithLifecycle"| B["ViewModel StateFlow<UiState>"]
    B -->|"observeNotes()"| C["NotesRepository"]
    C -->|"Flow từ DAO"| D[("Room: notes + outbox")]
    E["Sync / WorkManager"] -->|"đọc pending và ghi kết quả"| D
    E <-->|"HTTPS API"| F["Máy chủ"]
    A -->|"Save / Retry action"| B
    B -->|"ghi cục bộ qua Repository"| C
~~~

Hướng truyền dữ liệu quan trọng:

- **Đọc:** `Room → DAO Flow → Repository → ViewModel → Compose`.
- **Ghi nội bộ:** `UI action → ViewModel → Repository → Room transaction → DAO Flow → UI`.
- **Đồng bộ:** `WorkManager/Repository ↔ API`, nhưng **kết quả phải được kiểm tra và ghi vào Room** trước khi trở thành dữ liệu chính được UI render.

Điều đó không có nghĩa Room là cơ sở dữ liệu “luôn đúng tuyệt đối” trên mọi thiết bị. Trong một ứng dụng nhiều thiết bị, **server có thể là nơi xác nhận revision, quyền truy cập và giải quyết xung đột**. Room là **điểm tập trung nhất quán để UI đọc trên thiết bị hiện tại**. Khi server xác nhận hay từ chối một thay đổi, Repository chuyển kết quả thành trạng thái cục bộ có kiểm soát.

### Bốn bất biến cần giữ

| Bất biến | Ý nghĩa kiểm chứng |
| --- | --- |
| **UI không phụ thuộc mạng để đọc nội dung đã lưu** | Tắt mạng vẫn xem được ghi chú có trong Room |
| **Một đường cập nhật hiển thị** | Cập nhật nội bộ hay từ server đều đi qua Room Flow |
| **Lỗi đồng bộ không được làm mất cache** | API 503/timeout không biến Ready có dữ liệu thành danh sách rỗng |
| **Dữ liệu mới không ghi đè thay đổi cục bộ chưa gửi** | Đồng bộ có chính sách revision/conflict/outbox, không upsert mù |

Chỉ chuyển một `List<NoteDto>` từ Retrofit vào `mutableStateOf` rồi lưu Room *sau đó* **chưa tạo được bất biến thứ hai**: UI vẫn có đường đọc độc lập với database và dễ lệch khi refresh, xoay màn hoặc offline.

## 3. Vì sao không đọc trực tiếp Retrofit trên mỗi màn?

Hãy so sánh hai thiết kế.

### Thiết kế phụ thuộc mạng

~~~text
Compose mở màn
  └─ ViewModel.fetchNotes()
      └─ Retrofit GET /notes
          ├─ 200 → gán notes vào state của màn
          └─ IOException → state=Error hoặc notes=[]
~~~

Hệ quả thường gặp:

- Có dữ liệu đã tải hôm qua nhưng hôm nay offline vẫn bị **spinner hoặc màn lỗi**.
- Khi mạng chậm, danh sách chưa xuất hiện dù Room đã có hàng.
- Một lần refresh thất bại có thể thay thế nội dung cũ bằng thông báo lỗi.
- Nếu vừa sửa ghi chú ở thiết bị, phản hồi HTTP đến muộn có thể **ghi đè state đang chỉnh**.
- Nhiều màn/collector khác nhau tự gọi API, tạo bản sao dữ liệu không nhất quán.

### Thiết kế local-first

~~~text
Compose mở màn
  └─ ViewModel.observeNotes()
      └─ Repository → Room Flow
          ├─ Room có ghi chú → hiển thị ngay
          └─ Room thật sự trống → empty state

Song song:
  WorkManager / SyncCoordinator → API
      ├─ trả về dữ liệu hợp lệ → merge vào Room
      └─ timeout / 503 → giữ Room và pending state
~~~

Như vậy, **refresh mạng có thể thành công hoặc thất bại mà UI không phải đổi nguồn đọc**. Nếu dữ liệu từ server được ghi hợp lệ vào Room, Room phát snapshot mới và UI tự cập nhật.

### Chỉ dựa vào “có Wi-Fi” không đủ

`ConnectivityManager` có thể báo một loại kết nối đang tồn tại, nhưng kết nối đó chưa chắc truy cập được server (captive portal, DNS, 401, lỗi TLS hoặc máy chủ gián đoạn). Trạng thái mạng **chỉ là tín hiệu**; không được dùng làm điều kiện duy nhất để cho phép đọc ghi chú đã lưu.

## 4. Phân biệt dữ liệu nguồn, cache và trạng thái hiển thị

Cùng là một hàng trong Room, nhưng mỗi trường phục vụ một ý nghĩa khác nhau:

| Thành phần | Chứa gì? | Được UI đọc từ đâu? |
| --- | --- | --- |
| `notes` | ID, title, content, pin, revision, trạng thái xóa | Room DAO |
| `note_outbox` | Thao tác còn chờ gửi server | Room DAO / Worker |
| Metadata đồng bộ | Số pending, lần thành công cuối, lỗi cần xử lý | Room hoặc nguồn bền vững tương ứng |
| `UiState` của ViewModel | Hàng đã ánh xạ thành text/mô hình màn, loading/error | Repository Flow kết hợp state UI |
| Retrofit DTO | Biểu diễn request/response tại ranh giới network | **Không đưa thẳng vào màn Compose** |
| Trạng thái tạm của widget | Menu mở, dialog, vị trí cuộn | Compose `rememberSaveable` hoặc state holder thích hợp |

**Cache cục bộ** trong cách nói offline-first không có nghĩa `cacheDir` — thư mục hệ thống có thể tự xóa. Ghi chú quan trọng phải ở **Room** hoặc kho bền vững phù hợp. Cũng không cần sao chép cả danh sách ghi chú vào Preferences DataStore: DataStore dành cho tùy chọn nhỏ, còn Room hỗ trợ bảng, truy vấn, index, transaction và Flow.

### Các trạng thái cần tránh trộn lẫn

- **Chưa đọc xong Room:** lúc đầu có thể hiển thị Loading.
- **Room trả danh sách rỗng:** sau khi query thành công, mới hiển thị “Chưa có ghi chú”.
- **Room có dữ liệu nhưng server đang refresh:** vẫn giữ list, có thể thêm nhãn “Đang đồng bộ”.
- **Room có dữ liệu nhưng mạng lỗi:** giữ list và hiển thị thông tin thử lại *riêng*.
- **Room không đọc được vì schema/disk lỗi:** đây là lỗi storage khác hẳn timeout mạng; cần trạng thái lỗi và xử lý phù hợp.
- **Có thay đổi chưa upload:** hiển thị “Đã lưu trên thiết bị, chờ đồng bộ”, không phải “Đã đồng bộ”.

## 5. Ví dụ nhất quán: sổ tay note-17

Dữ liệu ban đầu trên thiết bị A:

| ID | Tiêu đề | Nội dung | Ghim | Trạng thái |
| --- | --- | --- | --- | --- |
| `note-17` | Kotlin Flow | Quan sát luồng dữ liệu | Chưa ghim | Đã đồng bộ |
| `note-18` | Room cơ bản | Truy vấn ghi chú | Đã ghim | Đã đồng bộ |

Máy chủ có cùng các bản ghi. Sau đó:

1. Người học tắt mạng.
2. Họ mở danh sách: **cả hai ghi chú vẫn xuất hiện từ Room**.
3. Họ sửa nội dung `note-17` thành **“Flow của Room phát dữ liệu mới”**.
4. Repository ghi nội dung mới vào Room và thêm một thao tác pending/outbox.
5. Màn chi tiết và danh sách cập nhật **ngay sau commit cục bộ**, không phải chờ server.
6. Worker thử mạng, gặp lỗi tạm thời; Room vẫn giữ nội dung mới.
7. Khi mạng trở lại và server xác nhận revision phù hợp, Worker cập nhật trạng thái đã đồng bộ trong Room.
8. UI đổi từ “Chờ đồng bộ” sang “Đã đồng bộ” **mà không cần gọi một API đọc riêng từ Compose**.

Nếu thiết bị B đã sửa `note-17` trong lúc A offline, bước 7 **không còn đơn giản**: cần xử lý conflict dựa trên revision/ETag hoặc chính sách nghiệp vụ, không cho kết quả cũ tự xóa nội dung đang chờ của A.

## 6. Tổ chức Room: notes và outbox

Mẫu cấu trúc dưới đây minh họa cơ sở dữ liệu cục bộ. Để tập trung vào đường đọc, ví dụ bỏ qua account ID, encryption, tags, attachments và migration; với ứng dụng nhiều tài khoản phải bổ sung phân vùng dữ liệu và chính sách quyền truy cập rõ ràng.

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["updatedAtMillis"]),
        Index(value = ["isDirty"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String,
    val pinned: Boolean,
    val updatedAtMillis: Long,
    val isDirty: Boolean,
    val isDeleted: Boolean,
    val serverRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    indices = [Index(value = ["noteId"])]
)
data class NoteChangeEntity(
    @PrimaryKey val operationId: String,
    val noteId: String,
    val changeKind: String,
    val createdAtMillis: Long
)
~~~

**Giải thích ý nghĩa:**

- `id`: khóa ổn định trên thiết bị và server, không phải vị trí trong danh sách.
- `content`: giá trị đã lưu cục bộ mà màn detail cần đọc.
- `updatedAtMillis`: dùng hiển thị/sắp xếp theo quy tắc sản phẩm; **không tự đủ để giải quyết mọi conflict** vì đồng hồ giữa các thiết bị có thể lệch.
- `isDirty`: ghi chú có thay đổi local chưa được xác nhận; bản thực tế có thể cần local revision, trạng thái lỗi, conflict và mapping từng operation.
- `isDeleted`: **tombstone** giúp giữ thông tin xóa ngoại tuyến trước khi server xác nhận; không hard delete ngay nếu vẫn cần gửi tác vụ xóa.
- `serverRevision`: phiên bản server đã biết để thực hiện conditional update/merge.
- `note_outbox`: thao tác pending có `operationId` ổn định, dùng cho retry/idempotency; không dùng thời gian làm ID duy nhất.

**Không coi hai Entity này là schema production hoàn chỉnh.** `changeKind` bằng String trong ví dụ cần tập giá trị hợp lệ/serializer; để đồng bộ chính xác khi có nhiều lần sửa liên tiếp, cần định nghĩa payload, local revision hoặc cách tái tạo thao tác từ dữ liệu hiện tại. Nếu chỉ giữ `operationId + noteId`, Worker phải có chính sách đọc snapshot mới nhất và gộp thao tác; không thể mặc định biết chính xác từng nội dung cũ đã gửi gì.

### DAO phát Flow cho màn danh sách và chi tiết

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE isDeleted = 0
        ORDER BY pinned DESC, updatedAtMillis DESC
        """
    )
    fun observeVisibleNotes(): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes WHERE id = :noteId LIMIT 1"
    )
    fun observeNote(noteId: String): Flow<NoteEntity?>

    @Query(
        """
        UPDATE notes
        SET content = :newContent,
            updatedAtMillis = :updatedAtMillis,
            isDirty = 1
        WHERE id = :noteId AND isDeleted = 0
        """
    )
    suspend fun updateContent(
        noteId: String,
        newContent: String,
        updatedAtMillis: Long
    ): Int

    @Query(
        "SELECT * FROM notes WHERE isDirty = 1"
    )
    suspend fun getDirtyNotes(): List<NoteEntity>

    @Upsert
    suspend fun upsert(note: NoteEntity)
}

@Dao
interface NoteOutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun enqueue(item: NoteChangeEntity)

    @Query(
        "SELECT * FROM note_outbox ORDER BY createdAtMillis ASC"
    )
    suspend fun pending(): List<NoteChangeEntity>

    @Query("SELECT COUNT(*) FROM note_outbox")
    fun observePendingCount(): Flow<Int>
}
~~~

`observeVisibleNotes()` và `observeNote()` là **Flow**: khi Room nhận ra bảng liên quan thay đổi, truy vấn sẽ được chạy lại và phát snapshot tương ứng. Room có thể phát lại ngay cả khi dữ liệu hiển thị không đổi; ViewModel có thể dùng `distinctUntilChanged()` trên mô hình UI thích hợp để giảm xử lý không cần thiết.

`getDirtyNotes()` là truy vấn **một lần** dành cho đồng bộ, không phải nguồn mà Compose phải collect. `upsert(note)` có thể dùng cho dữ liệu local được kiểm soát; **đừng dùng nó một cách mù quáng cho dữ liệu server** nếu `note.isDirty` đang true và bản server cũ hơn.

### Database class

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, NoteChangeEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
    abstract fun noteOutboxDao(): NoteOutboxDao
}
~~~

Ví dụ dùng `version = 1` cho một database **mới của bài học**. Dự án thật đã phát hành schema khác cần **migration và lịch sử schema**, không thay version về 1 hoặc dùng destructive fallback khi đang có ghi chú thật.

## 7. Repository: UI chỉ nhận model nghiệp vụ

Repository là ranh giới giữa DAO/HTTP/Worker và UI. ViewModel không nên giữ `NoteEntity` hay `Response<NoteDto>` và tự gọi SQL/HTTP.

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class NoteRecord(
    val id: String,
    val title: String,
    val content: String,
    val pinned: Boolean,
    val updatedAtMillis: Long,
    val isDirty: Boolean
)

interface NotebookRepository {
    fun observeNotes(): Flow<List<NoteRecord>>

    fun observeNote(noteId: String): Flow<NoteRecord?>

    fun observePendingCount(): Flow<Int>

    suspend fun editContent(
        noteId: String,
        newContent: String
    )
}
~~~

**Cùng một hợp đồng** có thể phục vụ màn danh sách, màn chi tiết và các phần UI viết bằng Views/XML trong giai đoạn chuyển sang Compose. Không cần mỗi màn tự tạo Retrofit service hoặc copy Room DAO vào ViewModel.

### Implement các đường đọc chỉ từ DAO Flow

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomFirstNotebookRepository(
    private val database: NotebookDatabase,
    private val notesDao: NotesDao,
    private val outboxDao: NoteOutboxDao,
    private val nowMillis: () -> Long,
    private val newOperationId: () -> String
) : NotebookRepository {

    private fun NoteEntity.asRecord() = NoteRecord(
        id = id,
        title = title,
        content = content,
        pinned = pinned,
        updatedAtMillis = updatedAtMillis,
        isDirty = isDirty
    )

    override fun observeNotes(): Flow<List<NoteRecord>> =
        notesDao.observeVisibleNotes().map { entities ->
            entities.map { it.asRecord() }
        }

    override fun observeNote(noteId: String): Flow<NoteRecord?> =
        notesDao.observeNote(noteId).map { entity ->
            entity
                ?.takeUnless { it.isDeleted }
                ?.asRecord()
        }

    override fun observePendingCount(): Flow<Int> =
        outboxDao.observePendingCount()

    override suspend fun editContent(
        noteId: String,
        newContent: String
    ) {
        require(noteId.isNotBlank())
        val operationId = newOperationId()

        database.withTransaction {
            val changed = notesDao.updateContent(
                noteId = noteId,
                newContent = newContent,
                updatedAtMillis = nowMillis()
            )
            check(changed == 1) {
                "Ghi chú không còn tồn tại"
            }

            outboxDao.enqueue(
                NoteChangeEntity(
                    operationId = operationId,
                    noteId = noteId,
                    changeKind = "EDIT_CONTENT",
                    createdAtMillis = nowMillis()
                )
            )
        }
    }
}
~~~

Để biên dịch lớp trên, cần import `androidx.room.withTransaction` và các định nghĩa DAO/database ở phần 6; ví dụ sử dụng `nowMillis` và `newOperationId` được inject để kiểm thử dễ hơn, chẳng hạn giờ hệ thống và UUID do tầng khởi tạo cung cấp.

#### Tại sao phải có transaction?

Giả sử app chỉ ghi nội dung mới vào `notes`, nhưng bị tắt trước khi thêm outbox. UI sẽ hiện nội dung mới từ Room nhưng **không có công việc đồng bộ**. Ngược lại, nếu thêm outbox trước nhưng ghi nội dung thất bại, Worker có thể gửi một dữ liệu không tồn tại.

`database.withTransaction { ... }` giúp hai thao tác **cùng commit hoặc cùng rollback** trong Room. Điều này không bảo đảm request HTTP và transaction Room là một giao dịch phân tán, nên còn cần **idempotency, retry và trạng thái xác nhận server**.

#### Chú ý về outbox trong ví dụ

Nếu người dùng sửa cùng một ghi chú ba lần trước khi có mạng, bảng `note_outbox` có thể có ba operation ID nhưng **không chứa ba snapshot nội dung riêng**. Một cách triển khai thực tế phải chọn một chính sách:

- **Gộp thành trạng thái mới nhất theo `noteId`:** Worker gửi snapshot đang lưu trong Room, chỉ một phiên bản cuối, có checkpoint local revision để không nhầm “đã gửi” với “đã cập nhật lại”.
- **Giữ từng thao tác theo thứ tự:** outbox phải chứa payload/version cần thiết cho từng operation, bảo toàn ngữ nghĩa action, thứ tự và idempotency key.

Không thể vừa đọc snapshot cuối cùng cho cả ba operation, vừa tuyên bố server đã áp dụng chính xác ba lần chỉnh sửa lịch sử. Đây là chi tiết quan trọng khi chuyển ví dụ giáo dục thành hệ đồng bộ thật.

## 8. Khi ghi offline, người dùng nhìn thấy thay đổi lúc nào?

Đối với lệnh Save do người dùng chủ động thực hiện:

~~~mermaid
sequenceDiagram
    participant U as Compose UI
    participant V as ViewModel
    participant R as Repository
    participant D as Room
    participant W as WorkManager
    participant S as Server
    U->>V: Save note-17 nội dung mới
    V->>R: editContent(note-17, text)
    R->>D: Transaction: UPDATE note + INSERT outbox
    D-->>R: Commit cục bộ
    D-->>V: DAO Flow phát note mới
    V-->>U: UiState mới, đang chờ sync
    R-->>W: Trigger đồng bộ sau commit
    W->>S: Gửi khi có mạng
    S-->>W: Thành công / lỗi / conflict
    W->>D: Cập nhật status nếu hợp lệ
    D-->>V: DAO Flow phát status mới
    V-->>U: Render lại
~~~

**“Đã lưu trên thiết bị”** chỉ nên hiện sau khi transaction Room thành công. **“Đã đồng bộ”** chỉ nên hiện sau khi có xác nhận đúng hợp đồng server và ghi trạng thái xác nhận vào Room. Chúng là hai mốc khác nhau.

Trong ví dụ `editContent` ở mục 7, hàm **chưa gọi scheduler**. Đây là thiết kế cố ý để tách một thao tác transaction khỏi cơ chế scheduling. Tầng use case/coordinator sau khi `editContent` hoàn tất có thể yêu cầu enqueue Worker, đồng thời có cơ chế **quét/reconcile outbox khi app khởi động** để sửa tình huống ứng dụng bị kết thúc sau commit nhưng trước enqueue. Không đặt WorkManager trong DAO hoặc render của Compose.

### Khi đang offline thì Save có thất bại không?

Nếu storage trên máy vẫn ghi được, **Save cục bộ không cần HTTP**, vì thế mất Wi-Fi không phải lỗi Save. Trạng thái đúng là:

- `isDirty = true`, có bản ghi chờ trong outbox;
- UI hiển thị nội dung mới;
- trạng thái đồng bộ báo “Chờ đồng bộ”;
- Worker được lên lịch theo điều kiện mạng để gửi sau.

Nếu Room không ghi được (hết dung lượng, lỗi transaction, ID bị xóa), đó là **lỗi lưu trên thiết bị**; UI phải thông báo riêng, không khẳng định đã lưu thành công. Không che mọi lỗi database thành “không có Internet”.

## 9. ViewModel chỉ chuyển đổi DAO Flow thành UI state

Đường đọc trong ViewModel có thể phân biệt **đang đợi dữ liệu cục bộ**, **đã có danh sách** và **lỗi kho dữ liệu**.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class NoteRowUi(
    val id: String,
    val title: String,
    val preview: String,
    val pendingSync: Boolean
)

sealed interface NotesListUiState {
    data object Loading : NotesListUiState

    data class Ready(
        val items: List<NoteRowUi>
    ) : NotesListUiState

    data object LocalStorageError : NotesListUiState
}

class NotebookViewModel(
    private val repository: NotebookRepository
) : ViewModel() {

    val notesUiState: StateFlow<NotesListUiState> =
        repository.observeNotes()
            .map<List<NoteRecord>, NotesListUiState> { notes ->
                NotesListUiState.Ready(
                    items = notes.map { note ->
                        NoteRowUi(
                            id = note.id,
                            title = note.title,
                            preview = note.content.take(100),
                            pendingSync = note.isDirty
                        )
                    }
                )
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(NotesListUiState.LocalStorageError)
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesListUiState.Loading
            )

    val pendingCount: StateFlow<Int?> =
        repository.observePendingCount()
            .map<Int, Int?> { it }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(null) // Không giả rằng pending = 0 khi đọc DB lỗi.
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = null
            )
}
~~~

**Điểm đáng chú ý:**

- `notesUiState` không có nhánh `NetworkError`. Lỗi API không được biến danh sách có dữ liệu thành `LocalStorageError`; API chưa hề nằm trong pipeline đọc này.
- `Ready(emptyList())` là kết quả **Room đã truy vấn thành công và không có ghi chú hiển thị**, không phải dấu hiệu “mạng đang mất”.
- `pendingCount == null` có nghĩa chưa có kết quả count hoặc đọc thất bại; đừng hiện “Đã đồng bộ” khi không biết dữ liệu pending.
- `isDirty` giúp hàng có thể hiển thị một badge chờ đồng bộ. Với sản phẩm thật, trạng thái sync cần phân biệt pending/retrying/conflict/auth required/synced, không chỉ một boolean.
- `SharingStarted.WhileSubscribed(5_000)` giúp chia sẻ Flow upstream và có khoảng đệm khi không còn subscriber. Nó không thay thế database và không bảo đảm ViewModel tồn tại sau process death.
- Ánh xạ `NoteRecord → NoteRowUi` có thể bổ sung định dạng ngày theo locale, nhãn ghim và business validations; không làm I/O mạng hoặc đọc file lớn trong mỗi collector.

Trong ứng dụng nhiều màn, **màn detail cũng nên quan sát `repository.observeNote(noteId)`**. Không dùng chính danh sách UI như nguồn dữ liệu để mở chi tiết: hàng có thể bị lọc/không còn trong viewport, và dữ liệu detail cần Flow theo ID ổn định.

## 10. Compose thu thập StateFlow cục bộ theo vòng đời

Màn Jetpack Compose dùng `collectAsStateWithLifecycle()` để nhận StateFlow từ ViewModel. Nó không gọi Retrofit trong thân `@Composable`, không tự giữ một `MutableList` rồi cập nhật sau mỗi request.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookRoute(viewModel: NotebookViewModel) {
    val listState by viewModel.notesUiState
        .collectAsStateWithLifecycle()

    val pendingCount by viewModel.pendingCount
        .collectAsStateWithLifecycle()

    Column(modifier = Modifier.fillMaxSize()) {
        pendingCount?.let { count ->
            if (count > 0) {
                Text("Đã lưu trên thiết bị, còn công việc chờ đồng bộ")
            }
        }

        when (val state = listState) {
            NotesListUiState.Loading -> {
                CircularProgressIndicator()
            }

            is NotesListUiState.Ready -> {
                if (state.items.isEmpty()) {
                    Text("Chưa có ghi chú trên thiết bị")
                } else {
                    LazyColumn {
                        items(
                            items = state.items,
                            key = { note -> note.id }
                        ) { note ->
                            Column {
                                Text(note.title)
                                Text(note.preview)
                                if (note.pendingSync) {
                                    Text("Chờ đồng bộ")
                                }
                            }
                        }
                    }
                }
            }

            NotesListUiState.LocalStorageError -> {
                Text("Không thể đọc ghi chú đã lưu trên thiết bị")
            }
        }
    }
}
~~~

**Ví dụ UI tối giản** để nhấn mạnh nguồn dữ liệu. Với sản phẩm thật, chuỗi nên chuyển vào `stringResource` để đa ngôn ngữ; thêm retry/button, accessibility semantics, khả năng phóng to chữ, trạng thái đang đồng bộ và bố cục thích ứng tablet.

Những nguyên tắc quan trọng:

1. `collectAsStateWithLifecycle()` thu thập khi vòng đời cho phép, hạn chế làm việc thừa khi màn không hiển thị.
2. `LazyColumn` dùng `key = note.id` để giữ identity ổn định khi danh sách được sắp xếp lại bởi thay đổi ghim/sync.
3. Không lấy `ConnectivityManager.isOnline` làm điều kiện `if (online) showNotes() else emptyList()`.
4. Không gọi `viewModel.refresh()` từ thân Composable mỗi lần render; recomposition có thể chạy nhiều lần. Việc refresh/scheduling phải có tác nhân cụ thể và chính sách idempotent.
5. Danh sách được tạo bằng snapshot bất biến mới từ Room/Repository; không sửa mutable list đang được Compose sử dụng tại chỗ rồi hi vọng Compose phát hiện.

Khi người học tắt mạng, **không cần thao tác gì đặc biệt để giữ danh sách**. Room đã phát snapshot; Compose vẫn render giá trị đó. Nếu Worker có lỗi, thông báo đồng bộ có thể thay đổi **riêng**, chứ list không được xóa.

## 11. Không nhầm “màn trống” với “đang tải” hoặc “offline”

Một bug UX phổ biến là tạo state có mặc định `notes = emptyList()` rồi hiển thị “Chưa có ghi chú” trước khi Room phát kết quả. Khi dữ liệu xuất hiện sau vài mili giây, màn nhấp nháy từ “rỗng” sang “có dữ liệu”. Với database lớn hơn hoặc thiết bị chậm, hiện tượng rõ hơn.

Hãy phân biệt:

| Sự kiện | Nội dung chính | Thông tin phụ |
| --- | --- | --- |
| Màn vừa tạo, Room chưa emit | Loading cục bộ hoặc placeholder | Chưa suy luận dữ liệu rỗng |
| Room emit danh sách 0 hàng | Empty state thật | Cho tạo ghi chú mới |
| Room emit 2 hàng, có Wi-Fi | Hiển thị 2 ghi chú | Có thể đang đồng bộ |
| Room emit 2 hàng, không có mạng | **Vẫn hiển thị 2 ghi chú** | Chờ đồng bộ nếu có pending |
| Worker nhận HTTP 503 | **Vẫn hiển thị dữ liệu Room** | Retry/backoff và cảnh báo không chặn |
| Máy chủ có ghi chú mới | Khi merge hợp lệ vào Room thì list mới xuất hiện | Không render trực tiếp JSON API |
| Room query lỗi | Không thể tin tưởng kết quả đọc | Lỗi storage riêng, có hướng xử lý |
| Người dùng chọn “Refresh” | Giữ list cũ trong lúc đồng bộ | Progress/banner không thay thế toàn màn |

### “Có dữ liệu nhưng chưa mới nhất” khác “không có dữ liệu”

Ứng dụng offline-first thường chấp nhận **stale data** trong thời gian mạng không khả dụng. Hãy diễn đạt đúng với người dùng: “Dữ liệu đã lưu trên thiết bị; lần đồng bộ cuối...” khi có thông tin tin cậy, thay vì một nhãn “Đã cập nhật” chỉ dựa trên việc vừa mở màn.

Mốc `lastSuccessfulSyncAt` cần phản ánh **lần dữ liệu được server xác nhận theo hợp đồng**, không phải thời điểm Worker được enqueue hay API bắt đầu chạy. Nếu metadata đó được lưu, bảo vệ việc cập nhật nó khỏi lần sync thất bại.

## 12. Đồng bộ nền: thay đổi nguồn cục bộ, không thay đường đọc

Khi người dùng nhấn “Thử đồng bộ” hoặc sau khi Repository đã commit một thay đổi, ứng dụng có thể yêu cầu **WorkManager** thực hiện công việc có thể trì hoãn. Worker chịu trách nhiệm phối hợp với server và cập nhật Room; **UI không cần chờ HTTP mới được thấy thay đổi đã lưu trên máy**.

Một scheduler tối giản:

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class NotebookSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request =
            OneTimeWorkRequestBuilder<NotebookSyncWorker>()
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        workManager.enqueueUniqueWork(
            "notebook-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

Đoạn này yêu cầu WorkManager được khai báo trong Gradle và có Worker tên `NotebookSyncWorker`. `ExistingWorkPolicy.KEEP` tránh enqueue hàng loạt request trùng nhau khi một work cùng tên đã có trong trạng thái được WorkManager quản lý, nhưng **không tự bảo đảm tất cả chỉnh sửa được thực hiện trong lúc Worker đang chạy sẽ được gửi**.

Một triển khai sản phẩm cần kết hợp:

- **Outbox bền vững:** mọi thay đổi local được lưu trước, không phụ thuộc có Worker đang đợi.
- **Work có thể chạy lại an toàn:** đọc các mục pending mới nhất và chỉ xác nhận item đã xử lý thật sự.
- **Cơ chế scheduling khi có pending:** sau commit của thao tác Save, khi app khởi động/lấy lại phiên và khi một lượt xử lý kết thúc còn pending cần xử lý, bảo đảm có lượt đồng bộ tiếp theo phù hợp.
- **Idempotency/retry:** gửi cùng operation nhiều lần không được tạo hai ghi chú hoặc áp dụng xóa hai lần ngoài ý muốn.
- **Điều kiện mạng:** `NetworkType.CONNECTED` hạn chế chạy khi không có kết nối phù hợp, **không hứa server luôn truy cập được**.

### Worker được tạo bằng DI/Factory

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

enum class SyncRunResult {
    ALL_ACKNOWLEDGED,
    RETRY_LATER,
    NEEDS_USER_ACTION
}

interface NotebookSyncEngine {
    suspend fun runOnce(): SyncRunResult
}

class NotebookSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val syncEngine: NotebookSyncEngine
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            when (syncEngine.runOnce()) {
                SyncRunResult.ALL_ACKNOWLEDGED ->
                    Result.success()

                SyncRunResult.RETRY_LATER ->
                    Result.retry()

                SyncRunResult.NEEDS_USER_ACTION ->
                    Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        }
    }
}
~~~

Vì constructor nhận `NotebookSyncEngine`, ứng dụng cần **WorkerFactory/DI** để WorkManager tạo Worker; mặc định WorkManager không tự cung cấp đối tượng nghiệp vụ cho constructor này.

`Result.failure()` trong ví dụ không có nghĩa xóa outbox hay ẩn ghi chú. Nếu người dùng cần đăng nhập lại hoặc giải quyết conflict, engine phải **lưu trạng thái cần xử lý vào Room**, rồi kết thúc lượt work phù hợp. Sau khi người dùng giải quyết, scheduler mới yêu cầu một lượt khác. Không retry vô hạn 401 bằng token cũ.

**Không đặt `enqueueUniqueWork` trong thân `@Composable` hoặc `onBindViewHolder`.** Recomposition hoặc tái sử dụng holder có thể kích hoạt mã nhiều lần, không phải một hành động nghiệp vụ mới.

## 13. Worker gửi thay đổi trước, tải dữ liệu sau — nhưng phải merge có kiểm soát

Một chiến lược đồng bộ phổ biến là **push các thay đổi local chưa gửi**, rồi **pull thay đổi remote** theo cursor/server revision. Nhưng thứ tự và cách merge phụ thuộc API, xung đột và yêu cầu sản phẩm; đây là mô hình, không phải quy tắc bắt buộc mọi backend phải làm giống nhau.

~~~text
WorkManager / Sync Engine
    │
    ├─ Bước 1: đọc outbox từ Room
    │    └─ Gửi operationId + dữ liệu cần thiết + serverRevision dự kiến
    │
    ├─ Bước 2: xử lý kết quả server
    │    ├─ Đã xác nhận: ghi ack vào Room
    │    ├─ Conflict: lưu cờ conflict và giữ bản local
    │    ├─ 401/403: lưu trạng thái cần xử lý
    │    └─ 429/503/IO: retry theo chính sách
    │
    ├─ Bước 3: lấy delta/snapshot remote hợp lệ
    │    └─ Trong Room transaction: merge theo ID và revision
    │
    └─ Bước 4: Room phát Flow mới
         └─ Compose tự render từ Room, không dùng response DTO
~~~

Ở bước push, engine có thể gửi payload từ outbox hoặc ảnh chụp trạng thái cục bộ được đóng dấu local revision. Ở bước pull, mọi dữ liệu remote phải được kiểm tra account/permission, ID, schema và revision trước khi ghi xuống Room.

### Pseudocode để không ghi đè local chưa đồng bộ

~~~text
for remoteNote in response.notes:
    local = dao.findById(remoteNote.id)

    if local == null:
        insertValidatedRemoteNote(remoteNote)
    else if local.isDirty:
        compareRevisionsAndRecordConflictOrDefer(remoteNote)
        # Không thay content local bằng response cũ.
    else if remoteNote.serverRevision > local.serverRevision:
        updateLocalFromValidatedRemote(remoteNote)

database.transaction {
    saveOnlyAcceptedChangesAndSyncCursor()
}
~~~

**Đây là pseudocode**: `findById`, logic revision, conflict và cursor phải được triển khai trong data layer, không đưa trực tiếp vào ViewModel. Nếu muốn áp dụng atomically, các bước đọc/so sánh/ghi của mỗi bản ghi phải được đặt trong transaction thích hợp, tránh trạng thái local thay đổi giữa lúc kiểm tra và ghi.

`Room.upsert(remoteEntity)` không phải phép “merge thông minh” tự phát hiện xung đột. Nó có thể thay thế giá trị của bản ghi đang dirty nếu ứng dụng không kiểm tra. Cần phân biệt **insert bản mới từ server** với **replace bản local đang chờ upload**.

### Không dùng timestamp thiết bị như đồng hồ chân lý

Một thiết bị có giờ sai có thể ghi `updatedAtMillis` lớn hơn server dù nội dung chưa mới hơn. Nếu API hỗ trợ **revision, ETag, version vector hoặc conditional update**, dùng chúng làm một phần chính sách conflict. `updatedAtMillis` vẫn hữu ích cho hiển thị và sort, nhưng không tự giải quyết mọi tranh chấp.

## 14. Thời điểm nhận ACK khi người dùng tiếp tục sửa

Một race quan trọng:

| Thời điểm | Trạng thái note-17 | Điều đang xảy ra |
| --- | --- | --- |
| 10:00:00 | Local revision 4, content “A” | Worker bắt đầu upload revision 4 |
| 10:00:01 | Local revision 5, content “B” | Người dùng sửa tiếp khi upload chưa kết thúc |
| 10:00:02 | Server ACK revision 4 | Response mạng về sau thay đổi revision 5 |
| 10:00:03 | Local revision 5, content “B” | Không được ghi `isDirty = false` chỉ vì rev 4 thành công |

Nếu Worker sau ACK gọi đơn giản:

~~~sql
-- PHẢN VÍ DỤ: có thể làm mất tín hiệu về chỉnh sửa mới.
UPDATE notes
SET isDirty = 0
WHERE id = 'note-17';
~~~

thì bản ghi `content = "B"` có thể bị đánh dấu đã đồng bộ dù server mới chỉ nhận `"A"`.

Cần mở rộng schema production bằng **local revision** và **outbox operation revision**, rồi chỉ xác nhận đúng revision đã gửi:

~~~sql
-- Minh họa ý tưởng khi schema THỰC có localRevision.
UPDATE notes
SET isDirty = 0,
    serverRevision = :ackServerRevision
WHERE id = :noteId
  AND localRevision = :uploadedLocalRevision;
~~~

Không copy SQL trên vào schema mục 6 khi chưa thêm cột `localRevision`. Khi không còn khớp vì có chỉnh sửa mới, **giữ dirty**, đồng thời xử lý ack/cursor cho operation cũ và lịch gửi bản mới. Đó là lý do dữ liệu cục bộ không chỉ là “cache trả về từ mạng”; nó chứa **trạng thái ghi có giá trị cần bảo toàn**.

## 15. Xóa ngoại tuyến cần tombstone, không xóa mất dấu

Người học xóa `note-18` lúc không có mạng. Nếu Repository `DELETE FROM notes WHERE id = :id` ngay và không giữ một sự kiện nào khác, WorkManager có thể **không biết phải xóa gì trên server**. Khi pull snapshot từ server, note-18 có thể được chèn lại như thể chưa từng bị xóa.

Giải pháp thường dùng là **tombstone**:

1. Transaction cục bộ đặt `isDeleted = true` và thêm một thao tác `DELETE_NOTE` vào outbox.
2. DAO danh sách `WHERE isDeleted = 0` nên giao diện ẩn note-18 ngay.
3. Worker gửi delete với `operationId` và revision/ETag phù hợp.
4. Server ACK hoặc trả conflict theo hợp đồng.
5. Repository cập nhật Room; có thể dọn tombstone chỉ sau khi chắc chắn không cần nó để ngăn remote cũ “làm sống lại” ghi chú, theo chính sách sync.

~~~text
Offline DELETE note-18
        ↓
Room transaction:
  notes.note-18.isDeleted = true
  note_outbox += DELETE_NOTE(note-18, operationId)
        ↓
Room Flow danh sách mới không còn note-18
        ↓
WorkManager gửi khi có mạng
        ↓
Server xác nhận hoặc yêu cầu giải quyết conflict
~~~

**Tombstone không đồng nghĩa phải giữ dữ liệu mãi mãi.** Hệ thống cần chính sách giữ/dọn rõ, nhất là khi có nhiều thiết bị, pagination, xóa tài khoản và yêu cầu riêng tư. Nếu backend cũng có tombstone/cursor, việc xóa phải thống nhất với giao thức của server.

## 16. Lỗi đồng bộ cần được lưu/hiển thị mà không xóa dữ liệu

Phân loại một số kết quả thường gặp:

| Kết quả | Dữ liệu Room đã lưu | Cách phản ứng phù hợp |
| --- | --- | --- |
| Không có mạng | Giữ nguyên | Đợi network constraint/retry |
| Timeout/DNS/TLS transport | Giữ nguyên | Retry có giới hạn và quan sát lỗi vận chuyển |
| HTTP 429 | Giữ nguyên | Tôn trọng backoff/Retry-After nếu hợp lệ |
| HTTP 5xx | Giữ nguyên | Retry với backoff |
| HTTP 401 | Giữ nguyên | Yêu cầu xác thực lại/refresh token theo policy |
| HTTP 403 | Giữ nguyên về mặt kỹ thuật, đánh dấu quyền | Không retry mù; kiểm tra quyền truy cập |
| HTTP 409 | Giữ bản local và thông tin conflict | Giải quyết revision trước khi ghi đè |
| HTTP 2xx hợp lệ | Cập nhật ack và trạng thái trong Room | Chỉ đánh dấu đồng bộ khi đúng operation/revision |
| Room đọc/ghi thất bại | Không coi dữ liệu đã commit | Báo lỗi storage; không hiển thị Save thành công |

**Không lưu raw token, request body hay nội dung ghi chú vào log để chẩn đoán retry.** Với ứng dụng có dữ liệu cá nhân, chẩn đoán mạng nên sử dụng mã thao tác, nhóm HTTP và metadata đã được cho phép. Nếu cần nhìn payload, tái hiện bằng fixture giả ở môi trường kiểm thử.

### UI nên phản ánh hai chiều độc lập

- **Nội dung:** theo `NoteEntity` từ Room.
- **Tình trạng đồng bộ:** theo outbox/metadata của Room hoặc một nguồn state có chủ đích (được hợp nhất vào UI state).

Tránh mô hình `NetworkError → NotesUiState.Failure → ẩn hết mọi note` nếu lỗi chỉ xảy ra khi đồng bộ mạng. Nếu mạng lỗi nhưng Room vẫn đọc được, danh sách chính vẫn là **Ready với nội dung đã lưu**.

## 17. Lần cài mới, dữ liệu cache ban đầu và giới hạn local-first

Điểm người học thường hỏi: **nếu chưa từng tải ghi chú về thiết bị, offline-first có hiện được danh sách không?**

**Không.** Một thiết bị mới với Room còn trống **không có nội dung để hiển thị khi offline**. Kiến trúc local-first không tạo ra dữ liệu từ hư không. Vì vậy cần phân biệt:

- **Cài mới, không có mạng, Room rỗng:** hiển thị empty state cục bộ và giải thích chưa có dữ liệu tải về nếu UX cần; cho phép tạo ghi chú offline.
- **Cài mới, có mạng:** sync tải các ghi chú hợp lệ xuống Room; UI tự nhận snapshot mới.
- **Thiết bị đã từng đồng bộ, nay offline:** giữ ghi chú được lưu trong Room.
- **Người dùng xóa dữ liệu ứng dụng hoặc cài lại mà không có backup:** Room cũ có thể mất; cần sync/restore mới.
- **Dữ liệu remote được tải theo từng trang:** local-first vẫn áp dụng, nhưng UI chỉ có phần đã được cache; không được hứa tất cả ghi chú server đang có đều offline.

Nếu app muốn người học biết “đã tải đủ sổ tay chưa”, phải có **trạng thái đồng bộ dữ liệu ban đầu (initial sync)** hoặc coverage metadata rõ ràng, không kết luận chỉ bằng `notes.isEmpty()`.

### Nút “Refresh” có cần thiết?

Có thể. Nút đó nên **yêu cầu đồng bộ**; nó không được thay nguồn danh sách thành network callback. Tương tự, một lời gọi refresh lúc mở app có thể hữu ích, nhưng phải đặt tại use case/coordinator, kiểm soát tần suất và tránh enqueue trên mọi recomposition. Thông báo “Đang cập nhật” nên là **progress không chặn** khi Room đã có dữ liệu.

## 18. Đọc danh sách lớn bằng Paging, vẫn giữ Room là nguồn dữ liệu

Khi người dùng có vài chục ghi chú, `Flow<List<NoteEntity>>` và `LazyColumn` thường đủ. Với hàng chục nghìn ghi chú, query toàn bảng và map toàn danh sách mỗi lần thay đổi có thể gây chi phí bộ nhớ, diff và công việc trên main thread.

Một hướng mở rộng là **Paging 3 với Room `PagingSource`**:

~~~kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query

@Dao
interface PagedNotesDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE isDeleted = 0
        ORDER BY pinned DESC, updatedAtMillis DESC
        """
    )
    fun pagingSource():
        PagingSource<Int, NoteEntity>
}
~~~

Repository có thể tạo `Pager` dựa trên `PagingSource` của Room; ViewModel đưa `Flow<PagingData<NoteRowUi>>` qua `cachedIn(viewModelScope)`; Compose dùng `collectAsLazyPagingItems()`. **Nguồn page mà UI đọc vẫn là Room**, không phải JSON trả trực tiếp mỗi lần list cuộn.

Nếu cần tải thêm dữ liệu từ backend theo trang, có thể cân nhắc **RemoteMediator**: phối hợp dữ liệu remote và ghi vào local database, còn `PagingSource` của Room vẫn cung cấp dữ liệu cho UI. RemoteMediator phải xử lý khóa phân trang, invalidation và dữ liệu chưa sync; nó không tự giải quyết conflict local dirty.

### Tối ưu dựa trên số đo

- Tạo index cho trường filter/order được dùng thường xuyên.
- Không tải nội dung file đính kèm lớn vào mỗi hàng danh sách; Room lưu metadata, file bytes ở app-specific storage có kiểm soát.
- Dùng stable key `note.id` trong `LazyColumn`.
- Đo bằng Android Studio Profiler, trace và thiết bị thật; không chỉ nhìn kết quả trên emulator.
- Khi Room Flow phát, tránh thực hiện mã định dạng nặng hoặc gọi network ngay trong hàm `map` của UI.
- Ưu tiên đọc dữ liệu cần cho danh sách, chi tiết tải theo ID khi vào màn phù hợp.

**Điểm quan trọng:** Paging không thay đổi bất biến cốt lõi. **UI đọc dữ liệu cục bộ trước**; API cập nhật database, không đẩy thẳng dữ liệu mới vào một `MutableList` bên ngoài Room rồi hy vọng mọi màn nhất quán.

## 19. Vòng đời, lưu bền vững và bảo mật dữ liệu

### ViewModel không phải nơi lưu bền vững

`ViewModel` sống qua nhiều lần recreation do thay đổi cấu hình, nhưng có thể bị xóa khi navigation scope kết thúc hoặc tiến trình bị kết thúc. `StateFlow` trong ViewModel chỉ giữ trạng thái hiện tại trong bộ nhớ; sau khi app khởi động lại, Repository phải đọc lại Room.

`collectAsStateWithLifecycle()` giúp thu thập đúng lúc màn hiển thị; nó **không biến StateFlow thành database**. Các thay đổi nội dung quan trọng chỉ được coi “đã lưu trên thiết bị” sau khi transaction Room thành công.

### Nhiều tài khoản trên cùng một thiết bị

Nếu người dùng A đăng xuất và người dùng B đăng nhập, database của A không được mặc nhiên hiển thị cho B. Một app offline-first cần quy định:

- Phân vùng theo account ID hoặc database/account riêng.
- Đảm bảo Repository quan sát đúng account đang hoạt động.
- Dừng/đổi phạm vi Worker và outbox theo tài khoản, không gửi thao tác của A bằng token B.
- Chính sách giữ/xóa dữ liệu ngoại tuyến khi đăng xuất phải minh bạch với người dùng.
- Khi server thay đổi quyền truy cập, ứng dụng phải xử lý dữ liệu cached có thể không còn được phép xem, theo yêu cầu bảo mật.

**Local source of truth cho UI không có nghĩa local cache được quyền vượt qua xác thực hoặc chính sách dữ liệu**. Quyền truy cập và chính sách giữ dữ liệu phải được kiểm tra ở tầng data và session.

### Room và backup

Room thường nằm trong dữ liệu riêng của app, có thể chịu chính sách sao lưu/khôi phục tùy backup rules và thiết bị. Không hứa dữ liệu cục bộ luôn tồn tại sau gỡ cài đặt, Clear data hoặc lỗi thiết bị. Nếu sản phẩm cam kết không mất ghi chú, phải có cơ chế đồng bộ/backup được kiểm thử; tệp preview/cache không phải bản sao lưu. **Đặc biệt bảo vệ bản ghi đang chờ sync**, vì chúng có thể chưa bao giờ lên server.

### Migration schema

Khi đổi schema `notes`, `note_outbox` hoặc revision metadata, phải cung cấp **Room migration** phù hợp và kiểm thử từ các phiên bản đã phát hành. `fallbackToDestructiveMigration` có thể xóa ghi chú và outbox; không dùng như một cách che migration thiếu đối với sổ tay có dữ liệu người dùng.

## 20. Kiểm thử nguồn đọc cục bộ: không chỉ thử có mạng

Một kiến trúc offline-first phải chứng minh được **không có kết nối vẫn đọc được dữ liệu đã lưu**, và **lỗi network không làm mất dữ liệu**. Nên chia test thành DAO/Repository, ViewModel/Compose và WorkManager integration.

### Test Room DAO: đọc được khi không có API

Đây là ví dụ instrumented test dùng Room in-memory trong môi trường Android test. Nó không gọi Retrofit hay WorkManager nên chứng minh đường đọc cục bộ độc lập mạng.

~~~kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookLocalReadTest {

    private lateinit var db: NotebookDatabase

    @Before
    fun setUp() {
        db = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            NotebookDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun existingNoteIsReadableWithoutNetwork() = runBlocking {
        val dao = db.notesDao()
        dao.upsert(
            NoteEntity(
                id = "note-17",
                title = "Kotlin Flow",
                content = "Quan sát dữ liệu cục bộ",
                pinned = false,
                updatedAtMillis = 1_000L,
                isDirty = false,
                isDeleted = false,
                serverRevision = 1L
            )
        )

        val visible = withTimeout(3_000L) {
            dao.observeVisibleNotes().first()
        }

        assertEquals(1, visible.size)
        assertEquals("note-17", visible.single().id)
        assertEquals(
            "Quan sát dữ liệu cục bộ",
            visible.single().content
        )
    }
}
~~~

Đoạn này cần các dependency `room-testing`, AndroidX test runner/core phù hợp; chạy trong test instrumentation hoặc môi trường Room tương ứng, **không phải một unit test JVM không có Android**. Kết quả này kiểm DAO query và lưu/đọc; chưa kiểm logic merge server.

### Test transaction: ghi note và outbox cùng commit

Trong môi trường test, giả lập Repository với `nowMillis` và `newOperationId` cố định, đưa một note vào Room rồi gọi `editContent`. Assert:

- `notes.content` đổi thành nội dung mới.
- `notes.isDirty` thành true.
- `note_outbox` có đúng `operationId` và `noteId`.
- Nếu cố tình làm `enqueue` thất bại trong transaction, `UPDATE` của notes bị rollback và nội dung cũ còn nguyên.

**Đừng dùng một DAO test đọc được note làm bằng chứng outbox đã an toàn**. Cần kiểm transaction và đường lỗi, không chỉ đường thành công.

### Test ViewModel: API lỗi nhưng danh sách vẫn Ready

Dùng Fake Repository phát Flow từ một `MutableStateFlow<List<NoteRecord>>`. Test chạy với `runTest` và Main dispatcher test rule phù hợp cho `viewModelScope`. Trong test có `SharingStarted.WhileSubscribed`, cần một subscriber hoạt động để upstream bắt đầu phát.

Ví dụ một Fake Repository tối giản để điều khiển kết quả:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeNotebookRepository : NotebookRepository {
    private val notes =
        MutableStateFlow<List<NoteRecord>>(emptyList())
    private val pending = MutableStateFlow(0)

    override fun observeNotes(): Flow<List<NoteRecord>> = notes

    override fun observeNote(noteId: String): Flow<NoteRecord?> =
        notes.map { rows -> rows.firstOrNull { it.id == noteId } }

    override fun observePendingCount(): Flow<Int> = pending

    override suspend fun editContent(
        noteId: String,
        newContent: String
    ) {
        notes.value = notes.value.map { row ->
            if (row.id == noteId) {
                row.copy(
                    content = newContent,
                    isDirty = true
                )
            } else row
        }
        pending.value += 1
    }

    fun seed(rows: List<NoteRecord>) {
        notes.value = rows
    }
}
~~~

Một test có thể:

1. Seed `note-17` vào fake, khởi tạo ViewModel.
2. Thu thập `notesUiState` trong test scope và đợi `Ready`.
3. Giả lập lỗi HTTP 503 ở một **fake sync coordinator khác**; **không thay đổi Room/FakeRepository Flow**.
4. Assert `NotesListUiState.Ready` vẫn chứa `note-17`.
5. Gọi `editContent` rồi fake phát record mới; UI đổi content mà không cần HTTP thành công.

Lưu ý `FakeNotebookRepository.editContent` ở đây không dùng transaction, chỉ mô phỏng phản ứng UI. Nó **không thay thế test Room transaction** và không phải triển khai production. Việc giả lập lỗi network nằm ngoài FakeRepository này theo đúng phân chia trách nhiệm.

### Ma trận kiểm thử bắt buộc

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Cài mới, Room chưa phát dữ liệu | Loading cục bộ, không báo “rỗng” quá sớm |
| T02 | Room emit 0 note | Empty state thật, có thể tạo mới |
| T03 | Room có 2 ghi chú và tắt mạng | UI vẫn hiển thị đủ 2 note |
| T04 | Sửa note-17 offline | Room content đổi, outbox có pending; UI cập nhật |
| T05 | Save vào Room thất bại | Không báo đã lưu thành công |
| T06 | Mất mạng trước lúc Worker chạy | Outbox vẫn còn, công việc đợi theo constraint |
| T07 | HTTP 503 trong khi Room có dữ liệu | Giữ list, hiển thị retry riêng |
| T08 | HTTP 401 | Giữ dữ liệu local theo policy, yêu cầu đăng nhập lại |
| T09 | HTTP 409/revision conflict | Không ghi đè nội dung dirty bằng bản remote cũ |
| T10 | Server ACK revision 4 khi local đã thành revision 5 | Không xóa dirty của revision 5 |
| T11 | Server gửi một ghi chú mới | Merge vào Room rồi Flow phát, Compose tự xuất hiện note |
| T12 | Server gửi ghi chú cũ hơn dirty local | Không overwrite local; áp dụng conflict policy |
| T13 | Người học xóa note-18 offline | Tombstone + outbox; UI ẩn, Worker còn dấu xóa |
| T14 | Worker retry cùng operationId | Server/data layer tránh áp dụng trùng ngoài ý muốn |
| T15 | App tắt giữa commit Room và enqueue Worker | Có cơ chế quét outbox/schedule bù |
| T16 | Quay lại màn, đổi cấu hình | ViewModel/Room Flow cung cấp state hiện tại |
| T17 | Process death rồi mở lại | Đọc dữ liệu đã commit từ Room; state RAM không phải nguồn bền |
| T18 | WorkManager kết thúc khi UI đã đóng | Room cập nhật, mở lại màn thấy trạng thái mới |
| T19 | Danh sách vài chục nghìn ghi chú | Đo frame/memory, dùng Paging khi cần |
| T20 | Đăng xuất account A và đăng nhập B | Không hiển thị hoặc gửi dữ liệu A dưới session B |
| T21 | Room schema nâng cấp | Dữ liệu ghi chú và outbox sống qua migration |
| T22 | Tệp đính kèm chưa gửi bị xóa cache | Thiết kế không dựa vào cache cho dữ liệu duy nhất |
| T23 | Không có internet nhưng ConnectivityManager báo connected | UI vẫn đọc Room, sync xử lý lỗi transport |
| T24 | Người dùng nhấn Refresh nhiều lần | Không tạo vô hạn Worker trùng hoặc xóa list |
| T25 | TalkBack/font scale lớn/offline banner | Đọc được ghi chú và thông báo pending rõ ràng |

**Tách bằng chứng:** DAO test chứng minh đường đọc Room; Repository test chứng minh transaction; ViewModel/UI test chứng minh render; Worker/network integration test chứng minh retry/merge/idempotency. Một test đơn lẻ không thay thế được cả bốn.

## 21. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| UI gọi Retrofit rồi gán response trực tiếp vào list | Mất nội dung khi offline/refresh lỗi | UI chỉ quan sát Room Flow |
| Mạng lỗi thì `notes = emptyList()` | Báo rỗng giả, che nội dung đã lưu | Tách lỗi sync khỏi nội dung |
| Đợi server ACK mới hiển thị bản Save | Không sửa được offline | Commit Room trước, hiển thị pending |
| Ghi note và outbox ở hai transaction rời | Mất tác vụ chờ khi app tắt giữa chừng | `Room.withTransaction` |
| Cho Worker ghi đè mọi bản ghi theo response | Mất local dirty và sửa ngoại tuyến | So revision, xử lý conflict |
| Đánh dấu isDirty=false theo ID khi ACK cũ đến | Bỏ sót chỉnh sửa mới trong lúc upload | Gắn ack với local revision/operation |
| Xóa hẳn note offline, không outbox | Server khôi phục lại note khi pull | Tombstone và delete operation |
| Dựa timestamp thiết bị để chọn ai “mới nhất” | Đồng hồ lệch dẫn đến mất nội dung | Revision/ETag/merge policy |
| Save từ `LaunchedEffect` mỗi recomposition | Ghi lặp hoặc tạo outbox trùng | Save theo action người dùng |
| Enqueue Worker trong DAO query/bind | Lặp lịch nền khi danh sách refresh | Scheduler ở use case/coordinator |
| Dùng `cacheDir` cho bản nháp duy nhất | Có thể bị hệ thống xóa | Room/app-specific persistent |
| Dùng Preferences DataStore lưu hàng nghìn note | Khó query, transaction và phân trang | Room |
| Coi Wi-Fi connected là server reachable | Báo synced sai | ACK thực + trạng thái Room |
| Bỏ qua tài khoản khi truy vấn Room | Rò ghi chú của người dùng khác | Account-scoped data/queries |
| Không test direct upgrade Room | Bản nâng cấp lỗi/mất outbox | Migration tests từ phiên bản đã phát hành |
| Coi ViewModel StateFlow là lưu trữ vĩnh viễn | Process death làm mất nội dung chưa commit | Lưu Room trước khi báo thành công |
| Đọc cả attachment bytes trong item LazyColumn | Tốn RAM, giật màn | File riêng + metadata Room, tải khi cần |
| Biến mọi HTTP 4xx thành retry | 401/403/409 kéo dài vô nghĩa | Phân loại auth/permission/conflict |

## 22. Bài thực hành: chứng minh “Room là nguồn đọc của UI”

**Dữ liệu bài tập độc lập:** Thiết bị A đã lưu hai ghi chú trong Room, đều thuộc cùng tài khoản đã đăng nhập:

| ID | Tiêu đề | Nội dung ban đầu | isDirty | serverRevision |
| --- | --- | --- | --- | ---: |
| `note-17` | Kotlin Flow | Quan sát luồng dữ liệu | false | 4 |
| `note-18` | Room cơ bản | Truy vấn ghi chú | false | 2 |

**Timeline và giả định:**

- **09:00**: thiết bị A offline, mở màn danh sách. Room đọc được cả hai note.
- **09:01**: người dùng sửa nội dung `note-17` thành **“Flow của Room phát dữ liệu mới”**. Repository commit Room và thêm một operation `op-101` vào outbox.
- **09:02**: WorkManager chưa thể gửi do chưa có mạng.
- **09:05**: mạng trở lại, Worker thử gửi `op-101` nhưng API trả **HTTP 503**.
- **09:08**: Worker thử lại sau backoff, server xác nhận `op-101` và trả revision **5**.
- **09:09**: backend trả thêm `note-19` hợp lệ, không có xung đột. Repository ghi note-19 vào Room.
- **09:10**: người học tắt app rồi mở lại.

Đây là **một ca giả định dùng để học**; phút và revision do bài đặt ra, không phải mô tả một API có thật. Bài chính không giả định có thao tác sửa khác xen giữa ACK 09:08; bài mở rộng mới xét trường hợp đó.

### Nhiệm vụ

1. Vẽ hai đường: `Room → UI` và `Worker/API → Room`; chỉ ra thành phần không bao giờ lấy JSON response làm danh sách chính.
2. Ở **09:00**, màn hình nên hiển thị mấy ghi chú? Có nên gọi HTTP để quyết định “không có dữ liệu” không?
3. Ở **09:01**, người học thấy nội dung nào của `note-17`? Trạng thái sync hợp lý là gì?
4. Nếu bước thêm outbox thất bại trong cùng transaction, `notes.content` có được commit không? Vì sao?
5. Ở **09:05**, HTTP 503 có làm `note-17` biến mất hay trở về nội dung cũ không?
6. Ở **09:08**, lúc nào có thể đánh dấu `op-101` hoàn tất và `isDirty=false`?
7. Ở **09:09**, `note-19` vào UI theo con đường nào? Có cần `Compose.mutableStateListOf` nhận DTO trực tiếp không?
8. Ở **09:10**, dữ liệu nào giúp app dựng lại màn sau khi ViewModel cũ không tồn tại?
9. Thiết kế ít nhất bốn test: đọc offline, rollback transaction, HTTP 503 giữ cache và ACK đúng revision.
10. Giải thích vì sao bảng outbox phải tồn tại qua Room migration; vì sao không dùng `fallbackToDestructiveMigration` nếu người học còn pending edits.

### Gợi ý tự đối chiếu

| Thời điểm | Nội dung Room của note-17 | Pending/đồng bộ | Điều UI nên thấy |
| --- | --- | --- | --- |
| 09:00 | “Quan sát luồng dữ liệu” | false | Hai ghi chú từ Room |
| 09:01 | “Flow của Room phát dữ liệu mới” | true, outbox `op-101` | Nội dung mới, chờ đồng bộ |
| 09:02 | Nội dung mới | true | Vẫn có 2 ghi chú, không phụ thuộc mạng |
| 09:05 | Nội dung mới | true; đã có lỗi 503 tạm thời | Giữ list và thông báo retry riêng |
| 09:08 | Nội dung mới | ACK `op-101`, revision 5; hết pending nếu không có edit mới | Nội dung không đổi, badge synced khi đã ghi Room |
| 09:09 | Nội dung mới + note-19 trong database | Theo trạng thái từ Room | Danh sách có thêm note-19 |
| 09:10 | Dữ liệu đã commit còn trong Room | Theo bản ghi đã lưu | App dựng lại từ DAO Flow, không dựa ViewModel cũ |

**Lời giải trọng tâm:**

- **09:00:** Room trả hai hàng dù HTTP không khả dụng. Không dùng lỗi mạng làm lý do hiển thị danh sách rỗng.
- **09:01:** transaction gồm UPDATE note-17 và INSERT outbox `op-101`. Nếu một câu lệnh thất bại thì toàn transaction rollback, không báo Save thành công.
- **09:05:** lỗi 503 chỉ ảnh hưởng **trạng thái đồng bộ**, không xóa nội dung cục bộ.
- **09:08:** ACK phải tương ứng `operationId` và revision đã gửi; nếu không có chỉnh sửa mới, có thể cập nhật serverRevision và trạng thái synced trong Room.
- **09:09:** Repository merge note-19 theo ID/revision vào Room; DAO Flow phát snapshot mới; ViewModel/Compose render. Không có một “danh sách mạng” song song.
- **09:10:** sau khi tiến trình hoặc ViewModel bị tạo lại, Room vẫn là nguồn để đọc nội dung đã commit; WorkManager không thay thế Room.
- **Test:** mỗi test cần một invariant cụ thể. Chạy bằng fake API/MockWebServer, Room test database và test dispatcher phù hợp; không cần mạng thật.

### Bài mở rộng: ACK đến sau một thay đổi mới

Giả sử sau khi Worker gửi nội dung local revision 4, lúc **09:07** người học sửa tiếp thành **“Flow được thu thập theo vòng đời”** (local revision 5), rồi server chỉ ACK revision 4 ở 09:08. Trả lời:

- Có được đặt `isDirty=false` ở 09:08 không? **Không.**
- Có được ghi ngược nội dung của revision 4 từ server vào Room không? **Không**, nếu nó sẽ ghi đè local revision 5 chưa gửi.
- Cần thông tin gì để xử lý? **Local revision, operation ID, server revision/ETag**, trạng thái operation đã gửi và chính sách merge.
- Worker nên làm gì? Ghi nhận ACK revision 4 đúng phạm vi, **giữ revision 5 pending** và bảo đảm có lượt gửi tiếp theo.

Bài mở rộng minh họa một race **riêng**, không được cộng dồn nó vào timeline cơ bản khi giải các câu trước.

## 23. Tài liệu tham khảo chính thức

- [Android Developers — Build an offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguyên tắc nguồn cục bộ là nguồn đọc chuẩn của UI, quy tắc đọc/ghi và đồng bộ.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): Repository, data sources và phân tách trách nhiệm.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, Entity, query, transaction và Flow.
- [Android Developers — Room withTransaction](https://developer.android.com/reference/kotlin/androidx/room/package-summary#withTransaction(androidx.room.RoomDatabase,kotlin.coroutines.SuspendFunction1)): giao dịch Room trong coroutine.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): state holder, ViewModel và UI state.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): state và collector.
- [Android Developers — Lifecycle-aware collection](https://developer.android.com/topic/libraries/architecture/coroutines): lifecycle và coroutine.
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state): render theo state và xử lý sự kiện.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): điều kiện mạng, tác vụ nền và retry.
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): nguồn phân trang từ Room và RemoteMediator.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ schema/dữ liệu qua nâng cấp.
- [Android Developers — Test Android apps](https://developer.android.com/training/testing): unit, instrumented và integration tests.

**Tổng kết:** Trong sổ tay ngoại tuyến, **Compose và ViewModel không đọc thẳng API để quyết định nội dung chính**. Hãy để **Room DAO Flow** làm điểm đọc ổn định qua Repository; action Save được ghi vào **Room và outbox cùng transaction** trước khi UI báo đã lưu; **WorkManager/Repository** cập nhật Room sau những kết quả server hợp lệ và retry khi mạng lỗi. Ghi chú đã được lưu vẫn hiển thị khi offline hoặc HTTP 503, còn revision, tombstone và conflict policy bảo vệ các chỉnh sửa chưa gửi. Nhờ một đường đọc cục bộ duy nhất, UI có thể đơn giản, nhất quán giữa các màn và kiểm thử được cả khi không có Internet.


