# Thiết kế lưu bản nháp và thời điểm lưu phù hợp thao tác nhập

> **Học phần:** Room  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và Flow/StateFlow điều phối trạng thái màn hình, Room lưu dữ liệu cục bộ, WorkManager xử lý đồng bộ khi mất mạng. Bài này hướng dẫn thiết kế **bản nháp (draft)**, chọn **thời điểm ghi Room** theo thao tác nhập, và bảo vệ dữ liệu khi người dùng rời màn hình hoặc Android hủy tiến trình.

## 1. Bài toán: người dùng nhập nhanh, khi nào bản nháp thực sự an toàn?

Trong ứng dụng ghi chú, người dùng mở một ghi chú, gõ thêm ba đoạn, chuyển sang ứng dụng khác rồi quay lại. Có ba kỳ vọng khác nhau:

1. **Trong lúc gõ:** chữ xuất hiện ngay trong ô nhập, không bị giật vì I/O.
2. **Chưa bấm “Lưu ghi chú”:** nội dung vẫn có thể phục hồi như **bản nháp cục bộ**, nếu ứng dụng đã cam kết hỗ trợ autosave draft.
3. **Đã bấm “Lưu ghi chú”:** nội dung trở thành bản ghi chính thức trong Room; việc gửi lên máy chủ có thể hoàn tất sau đó.

Một implementation thiếu phân tầng có thể dùng `remember { mutableStateOf(...) }` để giữ nội dung rồi chờ nút Lưu. Cách này làm nhập liệu nhanh nhưng không bảo đảm bản nháp còn sau **process death**. Ngược lại, ghi database đồng bộ trên main thread sau **mỗi ký tự** có thể gây giật khung hình, đòi I/O không cần thiết và làm người dùng nghĩ thao tác đã hoàn tất trước khi transaction thực sự commit.

**Ý chính:** tách ba khái niệm **đang hiển thị trong RAM**, **bản nháp đã ghi bền vững vào Room**, và **ghi chú chính thức đã lưu/đồng bộ**. Mỗi mốc có trạng thái và lời hứa khác nhau.

### Mục tiêu sau bài học

- Phân biệt state của ô nhập, bản nháp trong Room, bản ghi chính thức trong Room và bản đồng bộ trên server.
- Chọn giữa **ghi ngay**, **debounce**, **ghi theo điểm mốc** và **nút Lưu** dựa trên rủi ro mất dữ liệu.
- Thiết kế bảng `notes` và `note_drafts` với ID ổn định, revision và timestamp.
- Dùng `ViewModel`, `StateFlow`, coroutine và Room DAO để lưu bản nháp **không chặn UI**.
- Tránh ghi đè bản mới bởi autosave cũ, tránh mất sửa đổi khi server/WorkManager cập nhật.
- Hiểu ranh giới của `onStop`, `SavedStateHandle` và những gì không thể bảo đảm nếu tiến trình bị kết thúc đột ngột.
- Kiểm thử race, process death, thao tác Back, nhập liệu dài và hiệu năng.

## 2. Bốn trạng thái dữ liệu không được đánh đồng

| Lớp dữ liệu | Ví dụ | Nơi giữ | Độ bền |
|---|---|---|---|
| **Text đang gõ** | `title = "Mua sữa và..."` | State trong ViewModel / Compose | Trong RAM; có thể mất nếu chưa checkpoint. |
| **Bản nháp đã checkpoint** | `draftRevision = 19` | Bảng `note_drafts` trong Room | Sống qua hủy tiến trình nếu transaction đã commit và DB còn. |
| **Ghi chú đã lưu cục bộ** | `note.localRevision = 7` | Bảng `notes` trong Room | Dữ liệu chính thức của ứng dụng offline-first. |
| **Đã đồng bộ máy chủ** | `serverVersion = 12` | Server, metadata được phản ánh về Room | Xác nhận remote, có thể chậm hơn lưu local. |

Ba nhãn UI cần phân biệt:

- **“Đang có thay đổi chưa lưu vào bản nháp”** — thay đổi mới chỉ ở RAM/chưa được Room xác nhận.
- **“Bản nháp đã lưu trên thiết bị”** — transaction lưu draft thành công, nhưng chưa phải ghi chú chính thức.
- **“Ghi chú đã lưu trên thiết bị · Chờ đồng bộ”** — đã commit sang `notes`, chưa được server xác nhận.

Đừng hiện “Đã lưu” ngay trong `onValueChange` nếu việc ghi Room mới chỉ được xếp hàng, vì thao tác có thể bị hủy hoặc thất bại.

```mermaid
flowchart TD
    A["Người dùng nhập vào TextField"] --> B["ViewModel: UI state trong RAM"]
    B --> C{"Chính sách ghi bản nháp"}
    C -->|Autosave| D["Room note_drafts: checkpoint"]
    C -->|Nhấn Lưu| E["Flush draft + transaction commit"]
    D --> E
    E --> F["Room notes: bản chính thức"]
    F --> G["Flow / StateFlow"]
    G --> H["Compose hiện ghi chú"]
    F --> I["WorkManager: sync khi phù hợp"]
    I --> J["Server"]
    J --> I
    I --> F
```

Đường `Autosave` không nhất thiết chờ người dùng nhấn Lưu; nút Lưu thể hiện **ý định hoàn tất phiên chỉnh sửa**, không phải điều kiện duy nhất để lưu một checkpoint dự phòng.

## 3. Thời điểm ghi: chiến lược nào phù hợp?

| Chiến lược | Cách thực hiện | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Mỗi thay đổi** | Ghi Room theo từng sự kiện nhập. | Khoảng có nguy cơ mất dữ liệu nhỏ sau mỗi commit. | Nhiều transaction, cần tránh ghi chồng và bảo vệ hiệu năng. |
| **Debounce 300–800 ms** | Chỉ ghi sau khoảng không có thay đổi. | Ít lần ghi khi gõ nhanh; UX thường mượt. | Có cửa sổ dữ liệu chưa được ghi; kill đột ngột có thể làm mất vài ký tự cuối. |
| **Theo điểm mốc** | Khi rời focus, đổi section, nhấn Back, app sang nền. | Phù hợp lúc người dùng ngừng thao tác. | Callback lifecycle không bảo đảm thời gian hoàn tất I/O khi process chết. |
| **Lưu thủ công** | Nhấn nút Lưu, chờ transaction thành công. | Ngữ nghĩa hoàn tất rõ ràng, dễ giải quyết validation/conflict. | Nếu không có draft autosave, nội dung chưa lưu có thể mất. |
| **Kết hợp** | State RAM tức thì + debounce draft + flush trước Save/Back. | Cân bằng hiệu năng và an toàn. | Cần trạng thái, xử lý race và thông điệp UX nhất quán. |

**Một quyết định mẫu cho ứng dụng ghi chú:** cập nhật TextField tức thì; sau khoảng **500 ms không gõ** thì ghi checkpoint vào `note_drafts`; khi nhấn **Lưu**, luôn flush **snapshot hiện tại** trước khi commit vào `notes`; khi Back có bản nháp chưa commit thì hỏi người dùng muốn **Giữ bản nháp**, **Bỏ thay đổi**, hay tiếp tục sửa.

`500 ms` là **tham số minh họa**, không phải quy chuẩn Android. Với editor dài hoặc người dùng nhập bằng IME tiếng Việt, đo thực tế về tần suất, độ trễ và rủi ro trước khi chọn. Nếu yêu cầu “không mất ký tự nào dù tiến trình bị kill ngay lập tức”, **debounce đơn thuần không thể bảo đảm**.

## 4. Minh họa debounce: chữ trong RAM có thể đi trước dữ liệu Room

Giả sử autosave sau `500 ms` kể từ lần nhập cuối:

| Thời điểm | Thao tác | ViewModel | Room |
|---|---|---|---|
| `0 ms` | Người dùng nhập “R”. | `revision = 1`, text “R”. | Chưa đổi. |
| `120 ms` | Nhập thêm “o”. | `revision = 2`, text “Ro”. | Chưa đổi. |
| `260 ms` | Nhập thêm “o”. | `revision = 3`, text “Roo”. | Chưa đổi. |
| `760 ms` | Không nhập thêm trong 500 ms. | Phát snapshot rev 3 để lưu. | Transaction draft rev 3 bắt đầu. |
| `780 ms` | Room commit thành công. | Trạng thái checkpoint chuyển “Đã lưu bản nháp”. | Draft rev 3 tồn tại. |
| `810 ms` | Người dùng nhập “m”. | `revision = 4`, text “Room”. | Vẫn chỉ có rev 3. |
| `850 ms` | Hệ thống kill tiến trình. | ViewModel biến mất. | Khôi phục được **“Roo”**, không phải “Room”. |

**Điểm quan trọng:** gọi `debounce(500)` không khiến ký tự cuối trở nên bền vững ngay khi được gõ. App chỉ có thể xác nhận bản nháp **sau khi transaction Room commit**. `SavedStateHandle` có thể giúp khôi phục vài state nhỏ theo đường Android restore phù hợp, nhưng không thay thế cơ chế lưu bền vững cho body dài.

### Debounce khác throttle

- **Debounce:** đợi người dùng ngừng nhập trong một khoảng trước khi xử lý giá trị mới nhất.
- **Throttle/sample:** phát giá trị theo nhịp để giới hạn tần suất ngay cả khi người dùng nhập liên tục.

Với một phiên nhập kéo dài hàng phút **không có khoảng nghỉ 500 ms**, debounce thuần có thể không ghi checkpoint nào. Nếu bản nháp quan trọng, có thể thêm giới hạn tối đa như “ghi ít nhất mỗi vài giây” hoặc chính sách ghi tại mốc thao tác. Nhưng mọi quy tắc như vậy vẫn có khoảng thời gian giữa hai commit.

## 5. Thiết kế dữ liệu: note chính thức và draft là hai thực thể

Chúng ta dùng **một `noteId` dạng UUID ổn định do client tạo**, kể cả khi người dùng chưa có mạng; `serverId` là định danh máy chủ được gán sau đồng bộ. Một draft dùng cùng `noteId` để liên kết về bản ghi đang chỉnh.

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val noteId: String,       // UUID local ổn định
    val serverId: String?,                 // null nếu chưa sync create
    val title: String,
    val body: String,
    val localRevision: Long,               // tăng khi commit vào notes
    val lastFinalizedDraftRevision: Long,  // hàng rào chống ghi draft cũ
    val pendingSync: Boolean
)

@Entity(tableName = "note_drafts")
data class NoteDraftEntity(
    @PrimaryKey val noteId: String,
    val title: String,
    val body: String,
    val baseNoteRevision: Long?,    // revision của note lúc bắt đầu sửa
    val draftRevision: Long,        // tăng theo mỗi snapshot chỉnh sửa
    val savedAtMillis: Long         // thời điểm checkpoint được ghi
)
```

Với **ghi chú mới**, `NoteEntity` chưa tồn tại; `NoteDraftEntity.baseNoteRevision = null`. Khi nhấn Lưu, ứng dụng tạo `NoteEntity` có cùng `noteId`. Với ghi chú đã lưu ở `localRevision = 5`, draft được khởi tạo với `baseNoteRevision = 5` để phát hiện việc bản chính thức thay đổi trong lúc người dùng sửa.

### Vì sao có hai trường revision?

- `draftRevision`: thứ tự snapshot của **phiên chỉnh sửa local**, dùng ngăn công việc autosave cũ ghi đè bản nháp mới.
- `localRevision`: phiên bản **ghi chú chính thức** trong Room, dùng phát hiện ghi đè khi lưu.
- `lastFinalizedDraftRevision`: revision draft mới nhất đã được commit vào note; giúp bỏ qua autosave cũ đến sau bước commit.
- `serverVersion/ETag`, nếu có: do **máy chủ** định nghĩa, phục vụ đồng bộ; không đồng nghĩa các số trên.

Các số revision là **quy ước trong ứng dụng minh họa**. Chúng chỉ hoạt động đúng nếu nơi cấp revision có quyền sở hữu rõ ràng. Bài sẽ giả định **một editor hoạt động cho mỗi `noteId`**. Nếu cho phép hai cửa sổ cùng sửa cùng một note, cần cơ chế cấp revision/compare-and-set ở tầng dữ liệu, phiên editor riêng, và quy tắc giải quyết xung đột, không dùng hai biến đếm RAM độc lập.

### Tại sao không dùng timestamp để xác định bản nào mới hơn?

`System.currentTimeMillis()` phục vụ hiển thị “Lưu lúc 10:30”, không phải khóa thứ tự đáng tin vì đồng hồ hệ thống có thể thay đổi. Một **revision được cấp theo quy tắc monotonic** và cập nhật trong transaction phù hợp dễ kiểm tra hơn.

## 6. DAO Room: đọc, ghi và quan sát draft

Tạo hợp đồng DAO với một bản ghi draft cho mỗi note:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
    suspend fun readNote(noteId: String): NoteEntity?

    @Query("SELECT * FROM note_drafts WHERE noteId = :noteId LIMIT 1")
    suspend fun readDraft(noteId: String): NoteDraftEntity?

    @Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
    fun observeNote(noteId: String): Flow<NoteEntity?>

    @Query("SELECT * FROM note_drafts WHERE noteId = :noteId LIMIT 1")
    fun observeDraft(noteId: String): Flow<NoteDraftEntity?>

    @Upsert
    suspend fun upsertNote(note: NoteEntity)

    @Upsert
    suspend fun upsertDraft(draft: NoteDraftEntity)

    @Query(
        "DELETE FROM note_drafts " +
        "WHERE noteId = :noteId AND draftRevision = :revision"
    )
    suspend fun deleteDraftIfRevision(
        noteId: String,
        revision: Long
    ): Int
}
```

`@Upsert` yêu cầu phiên bản Room hỗ trợ API này; cấu hình KSP/KAPT và dependency phải phù hợp với project thực tế. Ví dụ chỉ cung cấp lớp Entity/DAO, không tự sửa Gradle.

**Tại sao lưu draft ở bảng riêng?** Vì một bản nháp chưa xác nhận có thể chứa text không hợp lệ hoặc sửa chưa hoàn tất. Khi UI danh sách đọc `notes`, nó vẫn nhìn thấy bản chính thức; khi mở editor, có thể ưu tiên `note_drafts` để khôi phục những thay đổi chưa commit.

Tùy sản phẩm, vẫn có lựa chọn **tự động commit mọi lần autosave vào `notes`**. Khi đó “Lưu” là một cơ chế nghiệp vụ khác (ví dụ xuất bản), và không cần hai bảng draft/notes. Nhưng đừng dùng cả hai cách mà không định nghĩa rõ **nguồn sự thật** của từng màn hình.

## 7. Ghi draft an toàn: không để autosave cũ ghi đè

Bất đồng bộ có thể tạo ra trình tự:

1. Snapshot `draftRevision=8` được gửi ghi Room.
2. Người dùng nhập thêm; snapshot `draftRevision=9` được gửi.
3. Job rev 9 hoàn thành trước.
4. Job rev 8 được chạy muộn.

Nếu chỉ gọi `upsertDraft` cho mọi snapshot, **rev 8 sẽ ghi đè rev 9**. Ngoài ra, sau khi người dùng nhấn Lưu và app xóa draft, job autosave cũ có thể chạy muộn và **tạo lại draft đã commit**.

Giải pháp minh họa: đặt **hàng rào revision trong transaction Room**.

```kotlin
import androidx.room.Transaction

// Bổ sung trong NotesDao (cùng interface ở mục trước).
@Transaction
suspend fun saveDraftIfNewer(
    incoming: NoteDraftEntity
): Boolean {
    val note = readNote(incoming.noteId)

    // Draft của lần lưu đã commit không được xuất hiện trở lại.
    if (
        note != null &&
        incoming.draftRevision <= note.lastFinalizedDraftRevision
    ) return false

    val currentDraft = readDraft(incoming.noteId)

    // Autosave cũ không được ghi đè snapshot mới hơn.
    if (
        currentDraft != null &&
        incoming.draftRevision <= currentDraft.draftRevision
    ) return false

    upsertDraft(incoming)
    return true
}
```

Phần trên là **method có body thêm vào `NotesDao`**, không phải hàm top-level độc lập có thể gọi ngoài interface mà không có DAO. `@Transaction` yêu cầu các thao tác đọc/đối chiếu/ghi thực hiện trong **một transaction**, nếu không hai coroutine có thể cùng đọc bản cũ rồi ghi sai thứ tự.

**Giới hạn của quy tắc này:** nó giả định `draftRevision` được cấp tăng dần xuyên các phiên chỉnh sửa **của cùng một note**, và không có hai editor cùng dùng revision trùng nhau. Khi mở editor sau process death, cần lấy mốc lớn nhất từ Room, không reset về 0 rồi vô tình bị bỏ qua.

## 8. Commit draft thành ghi chú chính thức trong một transaction

Khi nhấn **Lưu ghi chú**, mục tiêu không chỉ là gọi `upsertNote` rồi `deleteDraft` tách rời. Hai thao tác phải có **ranh giới nguyên tử** để tránh tình huống app bị kết thúc giữa hai bước và trạng thái khó giải thích.

Mẫu kết quả commit:

```kotlin
sealed interface CommitResult {
    data object Saved : CommitResult
    data object MissingDraft : CommitResult
    data object OutdatedDraft : CommitResult
    data object Conflict : CommitResult
}
```

Đặt tiếp method có body trong `NotesDao`:

```kotlin
@Transaction
suspend fun commitDraft(
    noteId: String,
    expectedDraftRevision: Long
): CommitResult {
    val draft = readDraft(noteId)
        ?: return CommitResult.MissingDraft

    if (draft.draftRevision != expectedDraftRevision) {
        // Trong Room đã có snapshot mới hơn snapshot đang lưu.
        return CommitResult.OutdatedDraft
    }

    val currentNote = readNote(noteId)

    if (currentNote?.localRevision != draft.baseNoteRevision) {
        // Ghi chú chính thức đã đổi kể từ khi draft bắt đầu.
        return CommitResult.Conflict
    }

    upsertNote(
        NoteEntity(
            noteId = noteId,
            serverId = currentNote?.serverId,
            title = draft.title,
            body = draft.body,
            localRevision = (currentNote?.localRevision ?: 0L) + 1L,
            lastFinalizedDraftRevision = expectedDraftRevision,
            pendingSync = true
        )
    )

    deleteDraftIfRevision(noteId, expectedDraftRevision)
    return CommitResult.Saved
}
```

Khi transaction trả `Saved`:

- Bản chính thức trong `notes` có title/body được chấp nhận.
- Draft của revision vừa commit đã được xóa.
- `lastFinalizedDraftRevision` ngăn một snapshot autosave cũ ≤ revision đó tạo lại draft.
- `pendingSync = true` cho biết còn việc đồng bộ server, **không có nghĩa lưu Room thất bại**.

Với `Conflict`, **giữ nguyên draft** để người dùng có thể so sánh bản đang sửa với bản chính thức mới. Không xóa sửa đổi chỉ vì note đã thay đổi từ WorkManager hoặc một màn hình khác.

Nếu ứng dụng dùng một phương án schema khác, transaction tương đương có thể được viết qua `RoomDatabase.withTransaction { ... }` tại repository. Quan trọng là **kiểm tra điều kiện và ghi dữ liệu trong cùng transaction**, không phải nhất thiết mọi logic nằm trong DAO.

## 9. Quy trình mở editor: chọn dữ liệu khởi đầu đúng nguồn

Khi mở một note đã có:

1. Đọc `NoteEntity?` và `NoteDraftEntity?` từ repository/Room.
2. Nếu có draft, **ưu tiên đưa draft vào ô nhập** và hiện “Có bản nháp chưa hoàn tất”.
3. Nếu không có draft, đưa title/body của note chính thức vào form.
4. Nếu cả hai đều không có và route là chế độ tạo mới, khởi tạo form rỗng với `noteId` UUID đã được tạo.
5. Nếu route yêu cầu ghi chú đã tồn tại nhưng cả hai không có, hiển thị **NotFound** thay vì âm thầm tạo một note mới khác.
6. Đặt `nextRevision` từ max của `note.lastFinalizedDraftRevision` và `draft.draftRevision`, rồi chỉ tăng **khi người dùng thay đổi input**.

Ví dụ mô hình nạp editor:

```kotlin
data class EditorSeed(
    val note: NoteEntity?,
    val draft: NoteDraftEntity?
)

data class EditorDraft(
    val noteId: String,
    val title: String,
    val body: String,
    val baseNoteRevision: Long?,
    val draftRevision: Long
)

fun EditorSeed.initialRevision(): Long = maxOf(
    note?.lastFinalizedDraftRevision ?: 0L,
    draft?.draftRevision ?: 0L
)

fun EditorSeed.initialTitle(): String =
    draft?.title ?: note?.title.orEmpty()

fun EditorSeed.initialBody(): String =
    draft?.body ?: note?.body.orEmpty()

fun EditorSeed.baseNoteRevision(): Long? =
    draft?.baseNoteRevision ?: note?.localRevision
```

`noteId` là khóa định danh **của ghi chú**, không phải số thứ tự row trong màn danh sách. Nếu route cần khôi phục sau process death, chỉ cần cung cấp lại khóa này; nội dung thực tế lấy từ repository.

**Không làm điều sau:** mỗi lần `Room.observeNote(noteId)` emit dữ liệu mới thì gán thẳng `TextField.value = note.title`. Nếu WorkManager cập nhật note trong lúc người dùng đang gõ, text mới có thể đè lên bản nháp đang sửa. Cần **khởi tạo form một lần cho phiên chỉnh sửa** và dùng chính sách conflict/merge có chủ đích cho những update sau đó.

## 10. Repository: API rõ cho load, checkpoint và commit

ViewModel không nên biết câu SQL hay cách xử lý transaction. Một contract đơn giản:

```kotlin
interface DraftRepository {
    suspend fun loadEditor(noteId: String): EditorSeed

    /** Trả true nếu snapshot này được Room nhận làm draft mới nhất. */
    suspend fun checkpoint(snapshot: EditorDraft): Boolean

    suspend fun commit(
        noteId: String,
        expectedDraftRevision: Long
    ): CommitResult
}
```

Triển khai minh họa với DAO:

```kotlin
class RoomDraftRepository(
    private val dao: NotesDao,
    private val nowMillis: () -> Long
) : DraftRepository {

    override suspend fun loadEditor(noteId: String): EditorSeed =
        EditorSeed(
            note = dao.readNote(noteId),
            draft = dao.readDraft(noteId)
        )

    override suspend fun checkpoint(
        snapshot: EditorDraft
    ): Boolean = dao.saveDraftIfNewer(
        NoteDraftEntity(
            noteId = snapshot.noteId,
            title = snapshot.title,
            body = snapshot.body,
            baseNoteRevision = snapshot.baseNoteRevision,
            draftRevision = snapshot.draftRevision,
            savedAtMillis = nowMillis()
        )
    )

    override suspend fun commit(
        noteId: String,
        expectedDraftRevision: Long
    ): CommitResult =
        dao.commitDraft(noteId, expectedDraftRevision)
}
```

Trong sản phẩm thực tế, `loadEditor()` nên đọc note và draft **nhất quán trong một transaction** nếu có writer đồng thời. Hai lệnh đọc độc lập trong ví dụ giúp dễ nhìn, nhưng có thể quan sát hai phiên bản tại hai thời điểm khác nhau. Có thể thêm DAO method `@Transaction suspend fun readEditorSeed(...)` hoặc gọi `database.withTransaction`.

`nowMillis` được inject để dễ test; timestamp phục vụ hiển thị, không dùng để so sánh thứ tự snapshot. Repository quản lý việc map state của Room ra editor và cho phép thay backend lưu trữ mà không sửa composable.

## 11. ViewModel: cập nhật tức thì, debounce chỉ cho I/O

Phần ViewModel dưới đây mô tả cơ chế: **TextField được cập nhật ngay**, còn mỗi snapshot được phát vào luồng autosave; collector chỉ ghi snapshot mới nhất sau khoảng nghỉ.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class DraftCheckpoint {
    NONE,
    WAITING,
    SAVING,
    SAVED,
    ERROR
}

data class EditorUiState(
    val ready: Boolean = false,
    val title: String = "",
    val body: String = "",
    val revision: Long = 0L,
    val baseNoteRevision: Long? = null,
    val dirty: Boolean = false,
    val checkpoint: DraftCheckpoint = DraftCheckpoint.NONE,
    val savingNote: Boolean = false,
    val message: String? = null
)

@OptIn(FlowPreview::class)
class NoteEditorViewModel(
    private val noteId: String,
    private val repository: DraftRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> = _uiState.asStateFlow()

    private val pendingSnapshot =
        MutableStateFlow<EditorDraft?>(null)

    init {
        // Tải từ Room trước khi cho người dùng chỉnh sửa.
        viewModelScope.launch {
            try {
                val seed = repository.loadEditor(noteId)
                _uiState.value = EditorUiState(
                    ready = true,
                    title = seed.initialTitle(),
                    body = seed.initialBody(),
                    revision = seed.initialRevision(),
                    baseNoteRevision = seed.baseNoteRevision(),
                    dirty = seed.draft != null,
                    checkpoint = if (seed.draft == null) {
                        DraftCheckpoint.NONE
                    } else {
                        DraftCheckpoint.SAVED
                    }
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(message = "Không tải được ghi chú")
                }
            }
        }

        // Không dùng collectLatest để hủy một transaction Room
        // đang chạy. DAO dùng revision guard để bảo vệ thứ tự.
        viewModelScope.launch {
            pendingSnapshot
                .filterNotNull()
                .debounce(500)
                .collect { snapshot ->
                    try {
                        _uiState.update { state ->
                            if (state.revision == snapshot.draftRevision &&
                                state.dirty && !state.savingNote
                            ) {
                                state.copy(checkpoint = DraftCheckpoint.SAVING)
                            } else {
                                state
                            }
                        }

                        val accepted = repository.checkpoint(snapshot)

                        _uiState.update { state ->
                            if (accepted &&
                                state.revision == snapshot.draftRevision &&
                                state.dirty && !state.savingNote
                            ) {
                                state.copy(checkpoint = DraftCheckpoint.SAVED)
                            } else state
                        }
                    } catch (cancelled: CancellationException) {
                        throw cancelled
                    } catch (error: Exception) {
                        _uiState.update { state ->
                            if (state.revision == snapshot.draftRevision &&
                                state.dirty && !state.savingNote
                            ) {
                                state.copy(
                                    checkpoint = DraftCheckpoint.ERROR,
                                    message = "Chưa lưu được bản nháp"
                                )
                            } else state
                        }
                    }
                }
        }
    }

    fun onTitleChanged(value: String) =
        change { copy(title = value) }

    fun onBodyChanged(value: String) =
        change { copy(body = value) }

    private fun change(
        modify: EditorUiState.() -> EditorUiState
    ) {
        val current = _uiState.value
        if (!current.ready || current.savingNote) return

        val next = current.modify().copy(
            revision = current.revision + 1L,
            dirty = true,
            checkpoint = DraftCheckpoint.WAITING,
            message = null
        )

        _uiState.value = next
        pendingSnapshot.value = EditorDraft(
            noteId = noteId,
            title = next.title,
            body = next.body,
            baseNoteRevision = next.baseNoteRevision,
            draftRevision = next.revision
        )
    }

    fun saveNote() {
        val current = _uiState.value
        if (!current.ready || !current.dirty || current.savingNote) {
            return
        }

        // Khóa input cho tới khi transaction hoàn tất.
        _uiState.update { it.copy(savingNote = true, message = null) }
        val snapshot = EditorDraft(
            noteId = noteId,
            title = current.title,
            body = current.body,
            baseNoteRevision = current.baseNoteRevision,
            draftRevision = current.revision
        )

        viewModelScope.launch {
            try {
                // Flush snapshot hiện tại, không đợi debounce.
                repository.checkpoint(snapshot)

                when (repository.commit(
                    noteId = noteId,
                    expectedDraftRevision = snapshot.draftRevision
                )) {
                    CommitResult.Saved -> {
                        _uiState.update {
                            it.copy(
                                dirty = false,
                                // Lần sửa tiếp theo phải dựa vào revision
                                // mới của note vừa commit.
                                baseNoteRevision =
                                    (snapshot.baseNoteRevision ?: 0L) + 1L,
                                checkpoint = DraftCheckpoint.NONE,
                                message = "Đã lưu ghi chú trên thiết bị"
                            )
                        }
                    }
                    CommitResult.Conflict -> {
                        _uiState.update {
                            it.copy(
                                message = "Ghi chú đã thay đổi: cần giải quyết xung đột"
                            )
                        }
                    }
                    CommitResult.OutdatedDraft,
                    CommitResult.MissingDraft -> {
                        _uiState.update {
                            it.copy(
                                message = "Có bản nháp khác; hãy tải lại trước khi lưu"
                            )
                        }
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(message = "Chưa thể lưu ghi chú")
                }
            } finally {
                _uiState.update { it.copy(savingNote = false) }
            }
        }
    }
}
```

### Đọc đúng ý nghĩa của mẫu

- `onTitleChanged`/`onBodyChanged` sửa `StateFlow` tức thì, **không thực hiện DAO I/O trên main thread**.
- `pendingSnapshot` giữ snapshot mới nhất; `debounce(500)` giảm transaction khi nhập nhanh.
- `collect` không hủy checkpoint đang chạy chỉ vì có emission mới; snapshot cũ nếu hoàn tất muộn vẫn không được ghi đè nhờ kiểm tra revision trong Room. Chỉ hiện “Đã lưu bản nháp” khi Room **thật sự chấp nhận** snapshot và phiên chỉnh sửa chưa được commit.
- `saveNote()` **flush chính snapshot đang hiển thị** rồi commit; không chờ `500 ms` để tránh bấm Lưu nhưng mất ký tự cuối.
- Sau `Saved`, note trở thành dữ liệu chính thức local và `baseNoteRevision` được chuyển sang revision mới để người dùng có thể sửa tiếp trong cùng editor. Request đồng bộ remote thuộc repository/WorkManager, không nên gọi trực tiếp trong Compose.
- `dirty` trong mẫu nghĩa là **có sửa đổi chưa commit vào ghi chú chính thức**, ngay cả khi draft đã được lưu vào Room.

### Một số giới hạn của mẫu ViewModel

1. Mẫu giả định **một editor hoạt động cho mỗi note** và callback UI được xử lý tuần tự trên main thread. Muốn hỗ trợ multi-window và nhiều writer, phải mở rộng cấp revision và transaction.
2. Mã tải seed chưa xử lý trường hợp route tới note đã xóa; màn sản phẩm cần `NotFound`/tạo mới rõ ràng thay vì tự tạo ghi chú từ ID bất kỳ.
3. Nếu autosave thất bại một lần rồi người dùng không nhập thêm, `StateFlow` sẽ không tự phát lại snapshot cũ. Cần cơ chế retry checkpoint khi người dùng yêu cầu, khi app quay lại hoặc theo chính sách lỗi.
4. Nếu có validation (tiêu đề bắt buộc, tối đa ký tự), nên kiểm tra **ở bước commit**, vẫn cho phép draft tạm thời không hợp lệ nếu UX yêu cầu. Server sẽ xác thực riêng khi đồng bộ.
5. `saveNote` giữ input disabled trong lúc lưu để tránh một revision mới phát sinh sau snapshot đã freeze. Nếu muốn cho phép gõ tiếp trong lúc lưu, phải so khớp revision và chỉ dọn draft khi phiên được commit, không xóa nội dung mới hơn.

## 12. Điểm tinh vi: đừng để auto-save tạo lại draft sau Commit

Xét trường hợp không có `lastFinalizedDraftRevision`:

```text
rev 10 được queue để autosave
người dùng nhấn Lưu rev 10
Room commit note rev 10 và xóa draft
job debounce cũ rev 10 chạy sau commit
Room INSERT note_drafts rev 10
=> app báo "có draft chưa lưu" dù nội dung đã được commit
```

Trong thiết kế ví dụ:

- `commitDraft` ghi `lastFinalizedDraftRevision = 10` **trong cùng transaction** với upsert note/xóa draft.
- `saveDraftIfNewer` nhìn thấy giá trị 10 và bỏ qua mọi incoming draft có revision ≤ 10.
- Khi mở editor phiên sau, `initialRevision()` lấy mốc ≥ 10; snapshot sửa mới sẽ là 11 trở lên.

**Không chỉ dùng `Mutex` ở ViewModel** để bảo vệ chuyện này. Một transaction cũ có thể thuộc ViewModel khác hoặc một quá trình khôi phục sau process death; điều kiện trên dữ liệu bền vững mới là hàng rào đáng tin hơn trong phạm vi SQLite/local.

### Khi revision bị trùng giữa hai editor

Nếu màn chia đôi mở hai editor cho cùng `noteId`, cả hai có thể bắt đầu tại revision 10 và tạo snapshot 11 khác nội dung. Việc chỉ dùng dấu `>` sẽ bỏ qua một snapshot mà không giải thích cho người dùng. Muốn hỗ trợ đồng thời:

- Cấp revision từ DAO/transaction thay vì RAM, **hoặc** dùng `editSessionId` và compare-and-set rõ ràng.
- Kiểm tra `baseNoteRevision`/ETag và xây dựng UX giải quyết conflict.
- Test hai editor ghi đồng thời, không chỉ test một editor gõ nhanh.

Trong bài này, phạm vi mẫu là **một phiên chỉnh sửa mỗi note**, được ghi rõ để người học không xem `draftRevision++` trong RAM là giải pháp phân tán tổng quát.

## 13. UI Compose: thể hiện tiến trình lưu mà không gắn I/O vào composition

Màn Compose đọc `EditorUiState` từ ViewModel và gửi thao tác nhập/lưu:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    if (!state.ready) {
        Text(state.message ?: "Đang mở ghi chú…")
        return
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.title,
            onValueChange = viewModel::onTitleChanged,
            enabled = !state.savingNote,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = viewModel::onBodyChanged,
            enabled = !state.savingNote,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 6
        )

        Text(
            when (state.checkpoint) {
                DraftCheckpoint.NONE -> "Chưa có bản nháp riêng"
                DraftCheckpoint.WAITING -> "Đang chờ ghi bản nháp…"
                DraftCheckpoint.SAVING -> "Đang lưu bản nháp…"
                DraftCheckpoint.SAVED -> "Bản nháp đã lưu trên thiết bị"
                DraftCheckpoint.ERROR -> "Lưu bản nháp thất bại"
            }
        )

        state.message?.let { Text(it) }

        Button(
            onClick = viewModel::saveNote,
            enabled = state.dirty && !state.savingNote,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (state.savingNote) "Đang lưu…" else "Lưu ghi chú")
        }
    }
}
```

**Không gọi `repository.checkpoint(...)` trong thân `@Composable`**; recomposition có thể xảy ra nhiều lần khi bàn phím, focus hoặc state thay đổi. UI phát action; ViewModel/repository điều phối ghi DB. Khi cần dẫn người dùng về danh sách sau lưu, thiết kế callback/state điều hướng với semantics rõ, không gọi `navigate()` lặp từ thân composable.

Đoạn này dùng `Column.verticalScroll` để nội dung form và nút Lưu vẫn tiếp cận được khi font lớn, màn hình hẹp hoặc bàn phím mở. Với editor rất dài có nhiều thành phần, cần kiểm tra IME insets, focus và performance trên thiết bị.

## 14. Tình huống Back: “Giữ bản nháp”, “Bỏ”, hay “Tiếp tục sửa”?

Khi người dùng nhấn system Back hoặc nút Up trên toolbar, trạng thái `dirty` mới chỉ cho biết **chưa commit ghi chú chính thức**; nó **không** cho biết draft đã checkpoint hay chưa.

Đề xuất UX:

- **Không có sửa đổi:** quay lại bình thường.
- **Có sửa đổi và draft đã checkpoint:** có thể cho rời màn với thông báo rõ “Bản nháp đã lưu trên thiết bị”, hoặc hỏi xác nhận theo sản phẩm.
- **Có sửa đổi nhưng draft đang WAITING/SAVING/ERROR:** nếu muốn cam kết không mất nội dung tại thời điểm rời, **await checkpoint trong coroutine** rồi mới điều hướng; nếu thất bại, hỏi người dùng hoặc giữ màn mở.
- **Chọn “Bỏ thay đổi”:** xóa draft **có điều kiện revision**, giữ note chính thức nguyên vẹn; đừng xóa một draft mới hơn do tác vụ khác vừa tạo.
- **Chọn “Tiếp tục sửa”:** đóng dialog, giữ input và tiếp tục autosave.

**Không chỉ DELETE rồi quay lại:** nếu còn job autosave đang chờ, nó có thể ghi **lại draft vừa bỏ**. Phải vô hiệu hóa luồng autosave của phiên chỉnh sửa, chờ/hủy các tác vụ phù hợp và dùng marker/tombstone revision bền vững để loại bỏ những snapshot của phiên đã bỏ. Với note đã tồn tại, có thể thiết kế một high-watermark cho các revision đã đóng; với note mới chưa có bản chính thức, marker này cần nơi lưu riêng. Mẫu DAO `commitDraft` ở trên chỉ giải quyết đường **Lưu**, chưa triển khai đầy đủ đường **Bỏ**.

**Cảnh báo về BackHandler:** callback không phải chỗ phù hợp để chạy I/O blocking. Handler có thể phát action `RequestLeave`, ViewModel thực hiện flush, UI điều hướng **sau khi nhận kết quả**. Trong lúc đang flush, cần chống nhấn Back trùng và xử lý thất bại.

```mermaid
flowchart TD
    A["System Back / toolbar Up"] --> B{"Có sửa đổi chưa commit?"}
    B -->|Không| N["Điều hướng về màn trước"]
    B -->|Có| C["Chọn hành vi"]
    C --> D["Giữ bản nháp"]
    C --> E["Bỏ bản nháp"]
    C --> F["Tiếp tục sửa"]
    D --> G["Await checkpoint snapshot hiện tại"]
    G --> H{"Room commit thành công?"}
    H -->|Có| N
    H -->|Không| I["Giữ màn + báo lỗi / cho quyết định lại"]
    E --> J["Xóa draft đúng revision"]
    J --> N
    F --> K["Ở lại editor"]
```

Không được gọi `finish()` hoặc `navController.popBackStack()` trước khi đã hoàn tất đường đi mà UX cam kết lưu draft. Và cũng không nên tin rằng `onPause/onStop` luôn được gọi/hoàn tất đủ lâu để bù cho thiếu logic checkpoint.

## 15. App xuống nền, xoay màn hình và process death

| Sự kiện | ViewModel | Room draft | Việc cần lưu ý |
|---|---|---|---|
| **Compose recomposition** | Vẫn là instance đang dùng. | Không thay đổi tự động. | Không gửi lại lệnh lưu vì composable chạy lại. |
| **Xoay màn hình** | Thường được giữ với owner phù hợp. | Giữ các transaction đã commit. | Tránh reset draft từ Room lên TextField khi đang gõ. |
| **Điều hướng pop editor** | Có thể bị clear nếu scope theo entry. | Các bản nháp đã commit vẫn còn. | Flush trước khi pop nếu yêu cầu giữ phần chưa checkpoint. |
| **App vào nền** | Có thể còn sống hoặc bị hủy sau đó. | Giữ bản đã commit. | onStop có thể làm “cơ hội” flush, **không phải bảo đảm**. |
| **Process death** | Instance/coroutine/queue RAM biến mất. | Bản nháp đã commit vẫn tồn tại. | ViewModel mới đọc draft qua repository/Room. |
| **Force-stop/fresh launch** | ViewModel mới. | Room còn nếu dữ liệu ứng dụng chưa bị xóa. | Saved instance state/back stack cũ không được bảo đảm. |
| **Xóa dữ liệu ứng dụng** | Tạo lại từ đầu. | Room bị xóa theo thao tác này. | Không thể phục hồi draft chỉ dựa vào Room cũ. |

**Không có callback lifecycle nào cung cấp bảo đảm “đợi cho Room write xong trước khi process chết” trong mọi trường hợp.** Nếu hệ thống đột ngột kill process hoặc máy hết pin trong cửa sổ debounce, các ký tự chưa checkpoint có thể mất. Chỉ phát biểu “bản nháp đã được lưu” sau commit thành công.

### SavedStateHandle và rememberSaveable có vai trò gì?

- `rememberSaveable` hoặc `SavedStateHandle` hữu ích cho ID note, vị trí con trỏ, tab đang chọn, query ngắn và state UI nhỏ nếu Android có saved state phù hợp.
- Nội dung body dài, bản nháp quan trọng và logic khôi phục sau fresh launch nên dựa vào lưu trữ bền vững như Room.
- Khi dựng lại ViewModel, tải `noteId` từ route/`SavedStateHandle`, rồi lấy draft trước note từ repository.
- Không cất một object Room entity lớn trong saved state để tránh giới hạn kích thước và lệch dữ liệu.

## 16. Không để Flow từ Room ghi đè người đang gõ

Giả sử UI đang sửa title “Bài tập tuần sau” trong khi WorkManager đồng bộ từ server, ghi lại note chính thức với title “Bài tập thứ hai”. Nếu dùng code:

```kotlin
repository.observeNote(noteId).collect { note ->
    // Anti-pattern nếu user đang gõ trong form:
    editorTitle.value = note.title
}
```

Mỗi emission mới có thể ghi đè input chưa commit. Đúng hơn là phân biệt:

1. **Lần khởi tạo editor:** copy draft hoặc note vào form.
2. **Khi đang chỉnh sửa:** form là bản nháp độc lập, không copy đè từ Flow.
3. **Nếu note chính thức đổi:** hiển thị cảnh báo “Ghi chú này đã thay đổi ở nơi khác”; khi nhấn Lưu, transaction so sánh `baseNoteRevision` để báo `Conflict`.
4. **Nếu người dùng chọn reload:** hỏi trước khi bỏ draft, rồi chủ động lấy note mới và tạo phiên chỉnh sửa mới.

Kết quả là UI có thể đồng thời có hai thông tin đúng:

- “Bạn đang sửa bản nháp dựa trên revision 5”.
- “Bản chính thức đã chuyển sang revision 6”.

**Mâu thuẫn phải được giải quyết**, không tự chọn bản vừa phát cuối cùng làm chân lý cho cả ô nhập. Nếu dùng server ETag/version, cần mapping rõ giữa thay đổi remote và `localRevision`.

Khi repository hoặc WorkManager cập nhật một `NoteEntity` có sẵn, phải **giữ nguyên hoặc tăng** `lastFinalizedDraftRevision` (không reset về `0`), đồng thời cập nhật `localRevision` theo chính sách thay đổi nội dung. Nếu vô tình ghi đè watermark bằng giá trị cũ, một autosave đã hoàn tất từ phiên trước có thể được nhận trở lại.

## 17. WorkManager chỉ đồng bộ bản chính thức hay cả draft?

Phải quyết định ở mức sản phẩm:

| Loại dữ liệu | Có tự đưa lên server không? | Giải thích |
|---|---|---|
| Draft chỉ để cứu dữ liệu trong một thiết bị | Thường **không**. | Dùng Room, không tạo request mạng mỗi ký tự. |
| Note chính thức, đã commit ở Room | **Có**, khi sản phẩm có sync. | Pending/outbox được worker xử lý bền vững. |
| Draft cần đồng bộ qua nhiều thiết bị | Có thể, nếu contract server có tài nguyên draft riêng. | Phải định nghĩa revision, xung đột và riêng tư. |
| Trạng thái input focus/con trỏ | Thường không. | Trạng thái UI ngắn hạn, không phải dữ liệu đồng bộ nghiệp vụ. |

Một luồng phổ biến:

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant WM as WorkManager
    participant API as Server
    UI->>VM: Gõ chữ
    VM->>DB: Debounced checkpoint draft
    DB-->>VM: Commit draft thành công
    UI->>VM: Nhấn Lưu
    VM->>DB: Flush + transaction commit vào notes
    DB-->>UI: Flow phát ghi chú chính thức
    VM->>WM: Enqueue sync bền vững
    WM->>DB: Đọc pending notes
    WM->>API: Gửi thay đổi khi có điều kiện
    API-->>WM: Phản hồi thành công
    WM->>DB: Cập nhật sync state
    DB-->>UI: Flow phát trạng thái đã sync
```

**Lưu Room và enqueue WorkManager không tự có transaction chung.** Nếu app chết giữa hai bước, phải giữ `pendingSync`/outbox trong Room và có cơ chế đối soát/lên lịch lại. Không để một coroutine `viewModelScope` làm nơi duy nhất chứa lệnh đồng bộ cần sống qua process death.

Nếu server cập nhật note trong lúc có draft local, worker/repository phải giữ draft và biểu diễn conflict khi phù hợp; không được xóa draft chỉ vì đồng bộ bản chính thức thành công.

## 18. Khôi phục khi mở lại editor: trường hợp có và không có draft

Ví dụ:

```text
notes:
  noteId = local-42
  title = "Bản đã lưu"
  localRevision = 4
  pendingSync = false

note_drafts:
  noteId = local-42
  title = "Bản đang sửa chưa bấm Lưu"
  baseNoteRevision = 4
  draftRevision = 12
  savedAtMillis = 1734200000000
```

Khi ViewModel mới được tạo:

- Chọn text `"Bản đang sửa chưa bấm Lưu"` cho editor.
- Đặt `revision = 12`, lần sửa tiếp theo thành `13`.
- Đặt `dirty = true` vì draft chưa commit vào note.
- Hiện “Bản nháp đã lưu trên thiết bị” nhưng chưa hiện “Ghi chú chính thức đã lưu”.
- Nếu note chính thức chuyển sang `localRevision = 5` trong thời gian app không hoạt động, cần thông báo xung đột trước khi commit draft dựa trên revision 4.

**Đối với ghi chú hoàn toàn mới**, lưu draft với `noteId` UUID trước; UI danh sách chính thức chỉ hiển thị khi người dùng commit. Nếu sản phẩm muốn danh sách hiển thị cả draft, query riêng hoặc mô hình union rõ ràng có nhãn “Bản nháp”, không lẫn với note đã lưu.

## 19. Khi nào phải xóa hoặc giữ draft?

Một chính sách vòng đời:

| Sự kiện | Xử lý draft gợi ý |
|---|---|
| Đang gõ, autosave hoàn tất | Giữ draft trong Room. |
| Nhấn **Lưu**, commit thành công | Xóa draft đúng revision **trong transaction**; note chính thức được cập nhật. |
| Nhấn **Bỏ thay đổi** | Xóa draft có điều kiện; không ảnh hưởng note chính thức. |
| Tạm rời màn hình | Giữ draft hoặc flush snapshot trước điều hướng theo UX. |
| Đăng xuất hoặc đổi tài khoản | Quy định rõ phân vùng/xóa dữ liệu local; tránh lộ draft tài khoản trước. |
| Ghi chú đã bị xóa ở server | Không tự xóa draft đang dirty; yêu cầu xử lý conflict/khôi phục. |
| Dọn dữ liệu sau nhiều tháng | Áp dụng chính sách retention và cảnh báo, không âm thầm xóa draft quan trọng. |

Nếu Room lưu dữ liệu nhiều tài khoản, `noteId` và bảng draft phải thuộc đúng tài khoản hoặc có ràng buộc/partition tương ứng. Khi tài khoản đổi, không hiển thị draft của người dùng trước trong màn mới.

**Chú ý riêng tư:** một draft chưa nhấn Lưu có thể chứa thông tin nhạy cảm hơn bản chính thức. Chỉ lưu trường cần thiết, không in body ra Logcat, áp dụng chính sách xóa khi đăng xuất và xem xét bảo vệ dữ liệu tại thiết bị theo yêu cầu sản phẩm.

## 20. Kiểm thử Room transaction và race condition

Cần test tính đúng thứ tự **không dựa vào may rủi mạng hay tốc độ thiết bị**. Các ca trọng tâm:

### 20.1. Bản nháp cũ không được ghi đè bản mới

```kotlin
@Test
fun olderDraftMustNotOverwriteNewer() = runTest {
    val newer = NoteDraftEntity(
        noteId = "note-1",
        title = "Bản mới",
        body = "body v9",
        baseNoteRevision = null,
        draftRevision = 9L,
        savedAtMillis = 900L
    )
    val older = newer.copy(
        title = "Bản cũ",
        body = "body v8",
        draftRevision = 8L
    )

    assertTrue(dao.saveDraftIfNewer(newer))
    assertFalse(dao.saveDraftIfNewer(older))
    assertEquals(9L, dao.readDraft("note-1")?.draftRevision)
    assertEquals("Bản mới", dao.readDraft("note-1")?.title)
}
```

Ví dụ giả định test đã có `dao` từ Room in-memory, import JUnit và `kotlinx.coroutines.test.runTest`; các bước thiết lập database được lược bỏ. Kiểm thử dùng **DB thật của test**, không chỉ một fake map nếu mục tiêu là bảo đảm `@Transaction`.

### 20.2. Commit không được làm autosave cũ tạo lại draft

```kotlin
@Test
fun committedRevisionRejectsLateAutosave() = runTest {
    val draft = NoteDraftEntity(
        noteId = "note-2",
        title = "Đã hoàn tất",
        body = "Nội dung",
        baseNoteRevision = null,
        draftRevision = 5L,
        savedAtMillis = 100L
    )

    dao.saveDraftIfNewer(draft)
    assertEquals(
        CommitResult.Saved,
        dao.commitDraft("note-2", expectedDraftRevision = 5L)
    )

    // Job debounce cũ chạy lại sau commit.
    assertFalse(dao.saveDraftIfNewer(draft))
    assertNull(dao.readDraft("note-2"))
    assertEquals("Đã hoàn tất", dao.readNote("note-2")?.title)
}
```

### 20.3. Commit không xóa draft mới hơn

1. Ghi draft rev 6.
2. Người dùng gõ thêm, lưu draft rev 7.
3. Một job cố commit rev 6.
4. Kỳ vọng `OutdatedDraft`; draft rev 7 vẫn có trong Room, note chính thức không bị ghi từ rev 6.

### 20.4. Conflict với bản ghi chính thức

1. Note có `localRevision = 2`; draft dựa trên 2.
2. Worker/màn hình khác cập nhật note lên `localRevision = 3`.
3. Commit draft dựa trên 2.
4. Kỳ vọng `Conflict` và draft còn nguyên để người dùng tự giải quyết.

### 20.5. Nhập nhanh và điểm flush

Với `kotlinx-coroutines-test`, có thể dùng virtual time:

- Gõ A ở `t=0`, AB ở `t=120 ms`, ABC ở `t=280 ms`.
- Trước `t=780 ms`: chưa có checkpoint mới do debounce.
- Sau `t=780 ms` và khi dispatcher hoàn tất: repository nhận snapshot ABC một lần.
- Nếu nhấn Lưu ở `t=400 ms`: ViewModel **phải checkpoint ABC và commit** ngay theo đường `saveNote()`, không phải đợi đến 780 ms.

Tách hai test: một test logic debounce bằng fake repository có counter, một test Room transaction bằng in-memory database. Kết hợp test UI để xác nhận trạng thái “Đang lưu” và nút Lưu bị disabled.

### 20.6. Khôi phục sau process death

1. Mở note 7, gõ và chờ checkpoint draft thành công.
2. Đưa app vào nền, cho **tiến trình thật sự bị kết thúc** bằng kịch bản kiểm thử phù hợp.
3. Khởi tạo ViewModel mới từ noteId 7.
4. Xác nhận text của draft đã commit được khôi phục, revision không về 0.
5. Lặp lại bằng cách kill **trước** khi debounce hoàn tất: kỳ vọng chỉ dữ liệu đã commit có bảo đảm. Đừng ghi test pass kiểu “không bao giờ mất chữ” nếu kiến trúc không cung cấp được.

**Không đánh đồng xoay màn hình với process death.** Xoay có thể giữ ViewModel, còn process death buộc tạo ViewModel mới; Room là bằng chứng khôi phục bền vững.

## 21. Hiệu năng và dữ liệu lớn

Một bản nháp văn bản thường không cần transaction theo từng ký tự, nhưng cũng không nên chỉ ghi một lần khi thoát màn hình. Để đo chất lượng:

- **Số transaction/giây** khi gõ liên tục; chọn debounce/coalescing có dữ kiện.
- **Độ trễ từ ký tự cuối đến Room commit** (ví dụ đo phân vị p95).
- **Tỷ lệ autosave thất bại** và số lần app phải khôi phục draft.
- **Số lần bị conflict** khi có nhiều đường cập nhật.
- **Jank/frame timing** trong lúc gõ; xác nhận không có blocking database I/O ở main.
- **Kích thước dữ liệu** của body; tránh sao chép toàn bộ văn bản trong nhiều collector không cần thiết.

### Những tối ưu nên cân nhắc

1. Với nội dung ngắn, snapshot toàn bộ title/body theo debounce thường đơn giản, đủ nhanh và dễ phục hồi.
2. Với tài liệu rất dài, cân nhắc editor chuyên dụng, lưu delta/op-log hoặc mô hình nhiều đoạn để giảm ghi toàn bộ dữ liệu.
3. Bảo vệ cache/Flow: không combine mọi bảng không liên quan vào state của mỗi ký tự.
4. Không mở transaction rồi gọi network; transaction SQLite chỉ nên bao quanh thao tác local ngắn.
5. Dùng Room indexes theo pattern query thực tế; không thêm index cho mọi field để “cải thiện hiệu năng” khi chưa đo.
6. Test cấu hình font lớn, bàn phím tiếng Việt, cửa sổ hẹp và các thao tác dán văn bản dài.

**Debounce không phải một phép tối ưu vô điều kiện:** thời gian chờ dài giảm transaction nhưng tăng cửa sổ mất dữ liệu. Quyết định phải dựa vào kỳ vọng bảo toàn bản nháp, tốc độ nhập thực và mức chi phí I/O đo được.

## 22. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Quay lại editor thấy bản cũ | Draft chỉ trong `remember`/ViewModel RAM. | Checkpoint vào Room, khôi phục từ repository. |
| Gõ nhanh khiến UI lag | Gọi DAO blocking trên main mỗi `onValueChange`. | State RAM tức thì, DAO suspend, debounce hoặc batching hợp lý. |
| Chỉ gõ không nghỉ nên chẳng có checkpoint | Debounce không phát khi người dùng nhập liên tục. | Thêm giới hạn thời gian tối đa/điểm mốc nếu cần. |
| Bấm Lưu mà mất ký tự cuối | Save chỉ dùng draft đã debounce, chưa flush snapshot mới. | Checkpoint snapshot hiện tại trước commit. |
| Auto-save cũ ghi đè mới | Upsert không kiểm tra revision. | `saveDraftIfNewer` trong transaction. |
| Draft xuất hiện lại sau Save | Job autosave cũ chạy sau khi xóa draft. | `lastFinalizedDraftRevision` hoặc hàng rào version bền vững. |
| WorkManager sync làm mất input | Mọi emission note lại gán vào TextField. | Khởi tạo form một lần, giữ draft riêng, phát hiện conflict. |
| App báo “Đã lưu” nhưng DB chưa có | Trạng thái UI cập nhật trước khi Room commit. | Chỉ xác nhận theo kết quả transaction. |
| Rời màn hình thì mất các ký tự vừa nhập | Tin vào `onStop` như điểm flush được bảo đảm. | Await checkpoint trước điều hướng; thông báo rủi ro kill bất ngờ. |
| Có draft nhưng list hiện bản chính thức cũ | Query list chỉ đọc `notes`, trong khi editor đọc `note_drafts`. | Thiết kế UX rõ: list có thể đánh dấu draft, hoặc chỉ hiện note đã commit. |
| Bản nháp mới mở bị bỏ qua vì revision quá thấp | Reset revision về 0 sau process death. | Seed từ revision bền vững trong Room. |
| Hai editor cùng note mất thay đổi | Cấp revision trong RAM ở hai owner độc lập. | Serialize ở DB hoặc CAS theo editSession/revision. |
| Sync lỗi nhưng app xóa note local | Gộp “đã lưu Room” với “đã sync server”. | Tách `pendingSync`, Room/outbox và WorkManager. |
| Body xuất hiện trong log lỗi | Log request/Room state nguyên văn. | Redact thông tin nhạy cảm; log ID đã ẩn hóa và error code. |

## 23. Bài tập thực hành

### Bài 1 — Chọn điểm checkpoint

Một editor có khoảng nhập liên tục 4 giây, người dùng không ngừng quá 200 ms; debounce đặt 500 ms. Có bao nhiêu checkpoint xảy ra **trong lúc nhập**? Nêu một chính sách bổ sung nếu sản phẩm yêu cầu không để bản nháp quá 2 giây không được lưu.

### Bài 2 — Phân loại trạng thái

Cho bốn thông điệp: “Đang gõ”, “Bản nháp đã lưu trên thiết bị”, “Đã lưu ghi chú trên thiết bị” và “Đã đồng bộ”. Mỗi thông điệp tương ứng mốc dữ liệu nào? Vì sao không nên đổi trạng thái sang “Đã đồng bộ” chỉ sau `Room.upsertNote`?

### Bài 3 — Ghi đè do autosave cũ

Autosave rev 8 bắt đầu trước rev 9, nhưng hoàn thành sau rev 9. Hãy mô tả điều kiện transaction để rev 8 bị bỏ qua. Nếu rev 9 đã được commit vào `notes` và xóa draft, cần thêm rào chắn gì để rev 8 không tạo lại draft?

### Bài 4 — Lưu khi chưa hết debounce

Tại `t=100 ms` người dùng nhập title “Room”; app dự kiến checkpoint ở `t=600 ms`. Tại `t=250 ms` họ nhấn Lưu. Hãy vẽ trình tự thao tác từ state đang hiển thị đến Room transaction, nói rõ request autosave cũ có thể chạy muộn thế nào và vì sao revision guard cần thiết.

### Bài 5 — Conflict khi đồng bộ

Draft đang sửa dựa trên `localRevision = 4`. Worker đồng bộ một thay đổi và làm note chính thức có `localRevision = 5`. Người dùng bấm Lưu draft cũ. Nếu muốn tránh mất dữ liệu, repository trả kết quả gì? UI cần giữ thông tin nào?

### Bài 6 — Khôi phục sau process death

Room chứa `NoteEntity(localRevision=6, title="A")` và `NoteDraftEntity(draftRevision=14, baseNoteRevision=6, title="B")`. Android kill tiến trình rồi dựng lại ViewModel. Khi mở editor, nên hiển thị “A” hay “B”? Lần nhập tiếp theo phải dùng revision tối thiểu bao nhiêu?

### Bài 7 — Kiểm thử transactional save

Viết danh sách ít nhất năm assertion cho một test dùng Room in-memory: draft mới ghi đè draft cũ, draft cũ không ghi đè draft mới, commit tạo note, draft bị xóa đúng revision và autosave cũ bị từ chối sau commit.

### Bài 8 — Chiến lược cho editor nhiều thiết bị

Hai cửa sổ cùng mở một note, mỗi bên đều bắt đầu với `draftRevision=10`. Vì sao chỉ dùng `revision++` trong từng ViewModel chưa đủ? Đề xuất phiên edit hoặc revision do DB cấp, cùng quy tắc conflict dựa trên `baseNoteRevision`.

### Gợi ý tự đối chiếu

**Bài 1.** Debounce 500 ms không có khoảng nghỉ đủ dài nên có thể **không có checkpoint nào trong 4 giây nhập**; sau khi ngừng mới phát. Có thể dùng periodic/max-wait checkpoint hoặc lưu tại các mốc rõ, đồng thời giữ thứ tự revision và đo hiệu năng.

**Bài 2.** “Đang gõ” là RAM; “bản nháp đã lưu” là transaction `note_drafts`; “đã lưu ghi chú” là commit `notes`; “đã đồng bộ” là server xác nhận và Room cập nhật metadata. Ghi local không đồng nghĩa HTTP success.

**Bài 3.** Nếu `incoming.draftRevision <= stored.draftRevision` thì bỏ qua. Nếu note có `lastFinalizedDraftRevision >= incoming.draftRevision` thì cũng từ chối, kể cả khi bảng draft đang rỗng.

**Bài 4.** Freeze snapshot đang hiển thị → gọi `checkpoint(snapshot)` và chờ Room commit → trong transaction so khớp expected revision, cập nhật `notes` và xóa draft → UI thông báo lưu local thành công. Autosave rev đó đến sau bị chặn bởi `lastFinalizedDraftRevision`.

**Bài 5.** Trả `Conflict`; giữ draft và nội dung đã sửa, không ghi đè note rev 5. UI có thể hiển thị hai phiên bản và cho người dùng chọn/rebase theo quy tắc nghiệp vụ.

**Bài 6.** Ưu tiên bản nháp “B”; đánh dấu dirty và “Bản nháp đã lưu trên thiết bị”. Lần sửa tiếp theo phải có revision **ít nhất 15** (max 14 với last finalized của note rồi + 1).

**Bài 7.** Assert draft revision tăng, bản cũ bị từ chối, commit trả `Saved`, note có đúng title/body, draft null, `lastFinalizedDraftRevision` khớp, gửi lại rev cũ trả false, `pendingSync=true`.

**Bài 8.** Hai writer có cùng revision nhưng payload khác có thể tranh chấp mà không có cơ chế điều phối. Cần cấp revision atomically theo note hoặc gắn session ID/CAS và chính sách giải quyết xung đột, không tự ghi đè.

## 24. Checklist triển khai

- [ ] Định nghĩa rõ **RAM / draft checkpoint / note commit / remote sync**.
- [ ] UI cập nhật tức thì và không gọi Room blocking trên main thread mỗi ký tự.
- [ ] Chọn debounce/max-wait/điểm mốc theo yêu cầu sản phẩm; không hứa zero-loss khi chưa commit.
- [ ] Có `noteId` ổn định cho cả note mới offline.
- [ ] Draft và note chính thức có nơi lưu/nguồn sự thật rõ ràng.
- [ ] `draftRevision` được khôi phục từ Room, không reset vô điều kiện sau process death.
- [ ] Transaction autosave từ chối snapshot lỗi thời.
- [ ] Transaction commit kiểm tra `expectedDraftRevision` và `baseNoteRevision`.
- [ ] Sau commit, autosave cũ không tạo lại draft.
- [ ] Nút Lưu flush snapshot hiện tại, không phụ thuộc timer debounce.
- [ ] Khi Back/Up có đường Giữ/Bỏ/Tiếp tục với kết quả checkpoint được await khi cần.
- [ ] WorkManager chỉ nhận công việc sync bền vững; pending/outbox nằm trong Room.
- [ ] Room emission mới không tự ghi đè TextField đang dirty.
- [ ] Có chính sách lỗi autosave và retry, không hiện “Đã lưu” khi chưa commit.
- [ ] Đã thử nhập liên tục, dán văn bản dài, font lớn, bàn phím tiếng Việt và offline.
- [ ] Đã test concurrency, process death, multiple windows nếu ứng dụng hỗ trợ.
- [ ] Có kế hoạch đo transaction latency, jank và thời gian từ input đến checkpoint.

## 25. Tổng kết

**Lưu bản nháp hiệu quả không có nghĩa “ghi Room càng thường xuyên càng tốt” hoặc “chỉ ghi khi người dùng ngừng nhập”.** Thiết kế tốt cập nhật TextField ngay trong ViewModel, ghi checkpoint vào Room theo chính sách thời điểm rõ ràng, dùng revision/transaction ngăn các lần ghi cũ làm mất nội dung mới và **flush snapshot hiện tại trước khi xác nhận Lưu**.

Với ứng dụng Kotlin/Jetpack Compose, **Room** giữ bản nháp và bản chính thức bền vững, **ViewModel/StateFlow** nắm thao tác nhập và thông báo kết quả checkpoint, còn **WorkManager** đảm nhiệm đồng bộ khi có mạng. Khi các mốc RAM, autosave, commit local và sync remote được tách biệt, ứng dụng có thể hỗ trợ nhập liệu mượt, khôi phục sau khi tiến trình bị hủy và xử lý xung đột mà không hứa hẹn khả năng bảo toàn dữ liệu vượt quá những gì transaction đã thực sự ghi.

