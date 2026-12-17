# Xác minh mở lại sổ tay vẫn có bản nháp và trạng thái chưa đồng bộ

Một người học nhập nội dung mới vào ghi chú khi điện thoại **ngoại tuyến**, quay về danh sách sổ tay, rồi mở lại. Hai lỗi dễ xảy ra: chữ vừa viết biến mất dù trước đó hiện “Đã lưu”, hoặc nội dung vẫn còn nhưng nhãn **“Chưa đồng bộ”** biến mất khiến người học hiểu nhầm máy chủ đã nhận dữ liệu. Một bài test chỉ kiểm tra màn hình ngay sau khi bấm Lưu sẽ bỏ sót cả hai.

Bài **“Xác minh mở lại sổ tay vẫn có bản nháp và trạng thái chưa đồng bộ”** thuộc chương **Kiểm thử giao diện** của dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**. Các ví dụ phối hợp **Kotlin, Jetpack Compose, ViewModel/StateFlow, Room, WorkManager**, Compose UI tests, kiểm thử database và vòng đời Android. Mục tiêu là xác minh **UI sau khi mở lại phản ánh dữ liệu đã lưu bền vững**, không phụ thuộc vào ViewModel còn ở RAM hoặc một lần Worker chạy thành công.

> **Hai điều kiện PASS riêng biệt:** (1) phần nội dung người học đã được thông báo lưu trên máy phải được phục hồi chính xác; (2) nếu server chưa ACK phiên bản local mới nhất, giao diện vẫn báo “Chưa đồng bộ”, kể cả khi mạng bật hoặc Worker vừa kết thúc.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt mở lại màn bằng Navigation, Activity recreation, process death và cold launch.
2. Phân biệt bản nháp **chỉ nằm trong edit buffer** với bản nháp **đã commit vào Room**.
3. Đặt tiêu chí kiểm thử tách **đã lưu trên thiết bị** khỏi **đã đồng bộ lên máy chủ**.
4. Mô hình hóa dữ liệu theo account/notebook/note, local revision, ACK revision và outbox.
5. Thiết kế luồng `TextField → ViewModel → Room transaction → outbox → WorkManager`.
6. Xây UI state cho SAVING, SAVED_ON_DEVICE, PENDING, SENDING, WAITING_AUTH, CONFLICT và SYNCED.
7. Tạo semantics/testTag ổn định, không phụ thuộc vị trí nút và text đã dịch.
8. Viết Compose rendering test và integration test **nhập → lưu local → rời màn → mở lại**.
9. Kiểm tra đường Back nhanh khi autosave chưa hoàn tất.
10. Dùng Room với database file để chứng minh dữ liệu qua process death, không dựa vào in-memory test.
11. Phân biệt `ActivityScenario.recreate()` với việc process thực sự bị kết thúc.
12. Kiểm thử offline deterministically bằng fake backend/network boundary.
13. Kiểm ACK cũ không xóa trạng thái chưa đồng bộ của revision mới.
14. Kiểm Worker retry, status và cancellation mà không suy `WorkInfo.SUCCEEDED` là ACK.
15. Chống lộ dữ liệu khi tài khoản A/B có cùng noteId/notebookId.
16. Viết ma trận test, bài thực hành và checklist phục hồi bản nháp.

## 2. Tình huống và dữ kiện cố định: StudyNotes

Ứng dụng giả định **StudyNotes** cho người học tạo ghi chú trong sổ tay, lưu offline bằng Room và đồng bộ bằng WorkManager khi có mạng. Trong bài, dùng fixture sau:

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản | `A`, session epoch `21` |
| Sổ tay | `A/S12`, tên “Android nâng cao” |
| Ghi chú | `A/N42`, thuộc S12 |
| Nội dung đã ACK gần nhất | “Kotlin Flow: ghi chú ban đầu” |
| Nội dung bản nháp local mới | “Kotlin Flow: ghi chú ban đầu” + dòng “- Ôn lại StateFlow” |
| Local revision | `6` |
| Local revision đã ACK | `5` |
| Server version/ETag đã biết | `"rev-15"` (khác hệ quy chiếu local revision) |
| Outbox | `C6`, UPDATE rev6, `QUEUED` |
| Trạng thái mạng kịch bản chính | **Offline** |
| Worker | Có thể được enqueue, **chưa ACK C6** |
| Tài khoản khác để test cách ly | `B/S12/N42`, text “Không phải bản nháp của A” |

Ký hiệu `A/S12/N42` nghĩa là note N42 trong sổ tay S12 của account A. `B/S12/N42` tồn tại độc lập để kiểm tra không trộn dữ liệu dù notebookId và noteId trùng nhau.

### 2.1. Kịch bản người dùng

~~~mermaid
flowchart TD
    Open["Mở A/S12/N42"] --> Edit["Nhập: - Ôn lại StateFlow"]
    Edit --> Save["Room commit note rev6 + outbox C6"]
    Save --> Saved["UI: Đã lưu trên thiết bị • Chưa đồng bộ"]
    Saved --> Back["Rời màn ghi chú và sổ tay"]
    Back --> Reopen["Mở lại A/S12/N42"]
    Reopen --> Observe["Room Flow đọc rev6 và C6"]
    Observe --> Assert{"Body và nhãn đúng?"}
    Assert -->|Có| Pass["PASS: draft còn, vẫn pending"]
    Assert -->|Không| Fail["FAIL: mất draft hoặc badge sai"]
    Save --> Worker["WorkManager xử lý outbox khi đủ điều kiện"]
    Worker -->|Không có server ACK| Observe
~~~

### 2.2. “Bản nháp” có hai mức

- **Edit buffer chưa commit:** text đang ở TextField/StateFlow, có thể mất nếu process kết thúc. Không được hiện “Đã lưu trên thiết bị”.
- **Draft đã commit local nhưng chưa ACK:** Room chứa body mới, revision6 và C6; đây là bản có thể **phục hồi sau khi mở lại** và vẫn mang trạng thái chưa đồng bộ.

Trong bài kiểm thử chính, user đã thấy “Đã lưu trên thiết bị” **sau khi Room transaction thành công**, rồi mới rời màn. Ca “nhấn Back rất nhanh trước autosave” được test riêng.

### 2.3. Không cộng dồn fixture độc lập

Các ca chuyển account, server ACK, offline, conflict và process death bắt đầu từ fixture được tạo lại. Nếu muốn thử một chuỗi nhiều sự kiện, nêu rõ thứ tự và dữ liệu mỗi bước; không lấy ACK của case này làm đầu vào cho case chưa sync.

## 3. Bốn nghĩa khác nhau của “mở lại”

| Loại | Chuyện xảy ra | Điều được chứng minh |
|---|---|---|
| **Điều hướng ra và trở lại** | Composable có thể rời composition; ViewModel scope tùy graph | UI khi mở lại đọc đúng dữ liệu hiện tại |
| **Tạo lại Activity** | Xoay màn, đổi locale/font scale hoặc recreation chủ động | UI/state đọc lại đúng khi lifecycle đổi |
| **Process death do hệ thống** | RAM, jobs và ViewModel không còn | Bản đã commit trên đĩa phục hồi được |
| **Cold launch sau force-stop/reboot** | App start từ đầu; hệ thống có lịch work riêng | Bootstrap từ Room, không giả định ACK |

### 3.1. Back stack có thể che lỗi persistence

Một test `navigate(back) → navigate(N42)` có thể pass nếu cùng ViewModel vẫn sống và chứa text trong RAM. **Nó không chứng minh Room đã commit.** Thêm assertions database và một test tạo VM/process mới để bảo vệ dữ liệu bền.

### 3.2. ActivityScenario.recreate chưa phải process death

`ActivityScenario.recreate()` được thiết kế để tạo lại Activity; ViewModel thường được giữ qua configuration recreation. Nó có ích nhưng không đủ để nói “bản nháp còn sau khi hệ thống kill process”.

### 3.3. Force-stop khác việc Android thu hồi RAM

`adb shell am force-stop` dừng package và tác động tới jobs/alarms theo chính sách. Nó kiểm **cold launch sau force-stop**, không mô phỏng chính xác saved-state restoration của một process bị hệ thống loại bỏ trong nền.

### 3.4. Tên test phải nêu cấp độ

Dùng tên như `navigateAwayAndReopenRetainsPendingDraft`, `activityRecreationShowsRoomDraft` và `coldLaunchReadsPersistedPendingDraft`; không gộp tất cả thành `reopenWorks`.

## 4. Bốn nguồn dữ liệu không được đánh đồng

| Trạng thái | Nguồn sự thật | Có còn sau process death? |
|---|---|---|
| Ký tự vừa nhập chưa commit | Compose/ViewModel buffer | **Không bảo đảm** |
| Draft đã commit | Room | Có, nếu database file còn nguyên và app không xóa |
| Local revision và outbox | Room | Có |
| Revision đã được server ACK | Room metadata chỉ cập nhật sau ACK hợp lệ | Có |
| `WorkInfo.State` | WorkManager | Work được quản lý bền vững theo policy, **không là server ACK** |
| Server version | Backend | Dùng để kiểm concurrency, không suy từ local revision |
| Active account/session | SessionRepository | Quyết định quyền hiển thị dữ liệu |

### 4.1. Điều kiện “Chưa đồng bộ”

Với `localRevision=6`, `lastAckedLocalRevision=5`, note **chưa đồng bộ**, dù Wi-Fi bật hoặc Worker đang RUNNING/SUCCEEDED. Một lệnh C6 chưa ACK cũng là bằng chứng còn pending.

### 4.2. Điều kiện “Đã đồng bộ”

Theo contract đơn giản trong bài, chỉ khi latest local revision có ACK hợp lệ và **không còn outbox unresolved cho note** mới hiển thị SYNCED. Nếu ACK rev6 đến khi user đã sửa rev7, chưa được clear pending cho rev7.

### 4.3. “Lưu trên máy” và “Đồng bộ server” là hai trục

Trong một thời điểm, UI có thể hiển thị **“Đã lưu trên thiết bị • Đang đồng bộ”**: file Room an toàn nhưng network chưa ACK. Một Boolean `isSaved` không đủ diễn đạt hai trục này.

### 4.4. Không dùng timestamps làm bằng chứng ACK

`lastSyncAt` hoặc `updatedAt` có thể hữu ích để hiển thị thông tin, nhưng không xác định bản nào đã commit ở server. Cần đối chiếu ACK với command/revision thực.

## 5. Sơ đồ kiến trúc kiểm thử

~~~mermaid
flowchart TD
    User["TextField: user sửa"] --> Buffer["ViewModel edit buffer"]
    Buffer --> Repository["Repository.saveDraft()"]
    Repository --> TX["Room transaction"]
    TX --> Note["notes A/N42 rev6"]
    TX --> Outbox["outbox C6 QUEUED"]
    Note --> Flow["Room Flow observe A/S12/N42"]
    Outbox --> Flow
    Flow --> VM["ViewModel: DraftUiState"]
    VM --> UI["Compose editor + sync badge"]
    Outbox --> WM["WorkManager"]
    WM --> API["Backend: conditional write"]
    API -->|ACK C6| Ack["Room transaction: ackedLocalRevision6"]
    Ack --> Flow
    API -->|Offline/timeout| Pending["Giữ note và outbox pending"]
    Pending --> Flow
~~~

### 5.1. Atomicity quan trọng hơn enqueue Worker thành công

Ghi note và outbox phải thuộc **cùng transaction**. Nếu process chết giữa hai thao tác ghi không nguyên tử, có thể có note mới nhưng không có lệnh sync. Enqueue WorkManager có thể được thực hiện sau commit, và cần cơ chế **quét lại pending outbox** khi app khởi động để bù trường hợp chết trước enqueue.

### 5.2. Worker không lấy text trực tiếp từ TextField

C6 chứa snapshot revision6 đã commit. Worker chỉ gửi command bền vững; nếu user đang gõ rev7, nó không thay body C6. Backend dedupe theo command ID/contract, còn repository bảo vệ ACK rev6 khỏi xóa trạng thái rev7.

### 5.3. “Có internet” chưa phải “server đã nhận”

Dùng fake backend trả lỗi mạng hoặc giữ request pending cho unit/integration test. Không dựa vào trạng thái Wi-Fi của máy test để chứng minh pending; connectivity chỉ là một trong nhiều điều kiện đồng bộ.

## 6. Room entities và DAO theo account/notebook/note

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "notebookId"])]
)
data class NoteEntity(
    val accountId: String,
    val notebookId: String,
    val noteId: String,
    val body: String,
    val localRevision: Long,
    val lastAckedLocalRevision: Long,
    val serverVersion: String?
)

@Entity(
    tableName = "note_outbox",
    indices = [Index(
        value = ["accountId", "noteId", "localRevision"],
        unique = true
    )]
)
data class OutboxEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val payloadBody: String,
    val baseServerVersion: String?,
    val status: String
)
~~~

Schema chỉ minh họa; production cần migration, indices, attachment/tombstone metadata, access policy và conflict handling riêng. `serverVersion` là validator server, không được tự tăng theo `localRevision`.

~~~kotlin
@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND notebookId = :notebookId " +
        "AND noteId = :noteId LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        notebookId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    suspend fun getByKey(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(note: NoteEntity)
}

@Dao
interface OutboxDao {
    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND status IN ('QUEUED', 'SENDING', " +
        "'RETRY_PENDING', 'WAITING_AUTH', 'CONFLICT')"
    )
    fun observeUnresolved(
        accountId: String,
        noteId: String
    ): Flow<List<OutboxEntity>>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxEntity)
}
~~~

### 6.1. Không chỉ lọc theo noteId

A/N42 và B/N42 là hai tài nguyên khác nhau. Mọi query dùng trong ViewModel, outbox và Worker cần owner đúng. Repository còn phải xác minh note N42 thuộc sổ tay S12 hiện tại, không lấy note cùng ID ở sổ khác.

### 6.2. Lưu ý lệnh REPLACE

`INSERT OR REPLACE` của SQLite có thể tương tác với foreign keys/triggers không như một UPDATE bình thường. Ở production cân nhắc `@Upsert` hoặc UPDATE trong transaction và kiểm constraint, thay vì thay nguyên row tùy tiện.

### 6.3. Test SQL thực

Một fake DAO đúng account chưa đủ chứng minh SQL của Room đúng. Dùng Room integration test chèn A/S12/N42 và B/S12/N42 với nội dung khác, assert `observeNote("A","S12","N42")` không phát nội dung B.

## 7. Transaction lưu bản nháp và command

~~~kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
)

class DraftRepository(
    private val db: StudyNotesDatabase,
    private val commandIdFactory: () -> String
) {
    suspend fun saveDraft(
        key: NoteKey,
        notebookId: String,
        newBody: String
    ): Long = db.withTransaction {
        val old = db.noteDao().getByKey(
            key.accountId, key.noteId
        ) ?: error("Không tìm thấy ghi chú")

        require(old.notebookId == notebookId) {
            "Không đúng sổ tay"
        }

        val nextRev = old.localRevision + 1L

        db.noteDao().upsert(
            old.copy(
                body = newBody,
                localRevision = nextRev
            )
        )
        db.outboxDao().insert(
            OutboxEntity(
                commandId = commandIdFactory(),
                accountId = key.accountId,
                noteId = key.noteId,
                localRevision = nextRev,
                payloadBody = newBody,
                baseServerVersion = old.serverVersion,
                status = "QUEUED"
            )
        )
        nextRev
    }
}
~~~

**Đây là ví dụ cấu trúc**, cần `StudyNotesDatabase`/DAOs và dependency injection. Production còn phải kiểm session/authorization, serialize edits cùng note, có chiến lược command compaction, lưu attachment metadata và báo lỗi disk full. `commandIdFactory()` chỉ sinh ID mới **một lần khi commit command**, không đổi ID khi Worker retry.

### 7.1. Một thao tác ghi thiếu atomicity

~~~text
SAI:
  UPDATE notes -> thành công.
  Process chết.
  INSERT outbox -> chưa kịp chạy.

Kết quả: bản nháp có thể còn, nhưng không có lệnh sync.
~~~

`db.withTransaction` đảm bảo note và outbox commit/rollback cùng nhau. Nó **không** khiến HTTP transaction nguyên tử với Room.

### 7.2. Ghi “Đã lưu” sau commit

UI không được hiển thị `SAVED_ON_DEVICE` ngay khi `viewModelScope.launch` được gọi. Chỉ hiện khi transaction trả thành công hoặc Room Flow xác nhận generation/body. Nếu storage full hoặc IO thất bại, giữ editor buffer và có hành động Retry/Copy.

### 7.3. Autosave concurrent

Hai edit intents có thể bị ghi đảo thứ tự nếu mở nhiều coroutine save không quản lý. Dùng single-writer queue/actor/mutex hoặc generation xác định thứ tự ý định. Một transaction đảm bảo **mỗi commit nguyên tử**, nhưng không tự quyết định thứ tự các thao tác gõ.

## 8. Rời màn quá nhanh: kiểm riêng điểm lưu bền

Autosave có thể debounce 500ms, nhưng nếu user bấm Back trong 100ms, coroutine screen-scoped có thể bị hủy trước khi ghi.

~~~text
T0: User nhập "- Ôn lại StateFlow".
T1: UI buffer có chữ mới.
T2: Debounce chưa hết 500ms.
T3: User bấm Back, ViewModel bị clear.
T4: Coroutine autosave bị hủy.
T5: Room vẫn revision5.
T6: Mở lại note; chữ vừa nhập biến mất.
~~~

Một test **đợi 2 giây trước khi bấm Back** sẽ che lỗi. Có hai phương án sản phẩm:

- **A – Save-before-leave:** khi bấm Back, flush buffer vào Room; chỉ điều hướng sau khi commit. Nếu lỗi, ở lại màn và cho Retry/Copy. Bài thực hành chọn phương án này.
- **B – Repository-owned durable queue:** edit intent được đưa tới một cơ chế có cam kết bền, vượt đời Composable; app phải chứng minh xử lý được khi process chết, không chỉ dùng coroutine RAM sống lâu.

### 8.1. Không dùng SavedStateHandle thay Room

`rememberSaveable`, `SavedStateHandle` có ích cho UI state nhỏ và recreation, nhưng không phải cơ chế giao dịch bền vững với outbox; không bảo đảm giữ mọi ký tự sau force-stop hay backup. Nội dung được báo đã lưu phải thực sự có trong Room/file bền.

### 8.2. Ba trạng thái nội bộ khác nhau

1. **UNSAVED_IN_MEMORY:** chữ vừa nhập chưa lưu disk.
2. **SAVING:** transaction đang diễn ra.
3. **SAVED_ON_DEVICE:** disk commit thành công.

**PENDING/SENDING/SYNCED** là trục mạng độc lập. Có thể “SAVED_ON_DEVICE + PENDING”, không có gì mâu thuẫn.

## 9. ACK cũ không được biến bản nháp mới thành “Đã đồng bộ”

~~~text
T0: localRevision=6, lastAckedLocalRevision=5.
T1: Worker gửi C6.
T2: Người học sửa thêm localRevision=7, C7 QUEUED.
T3: Server ACK C6.
Expected:
  C6 ACKNOWLEDGED, ACK floor có thể lên 6.
  A/N42 vẫn chứa nội dung revision7.
  C7 vẫn pending.
  UI không được báo “Đã đồng bộ”.
~~~

### 9.1. Anti-pattern

~~~kotlin
// SAI: revision mới bị đánh dấu ACK, có thể sửa nhầm B/N42.
@Query(
    "UPDATE notes SET lastAckedLocalRevision = localRevision " +
    "WHERE noteId = :noteId"
)
suspend fun markEverythingSynced(noteId: String)
~~~

### 9.2. Guard theo owner/generation

~~~kotlin
@Dao
interface NoteAckDao {
    @Query(
        "UPDATE notes SET lastAckedLocalRevision = :acked " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND localRevision >= :acked " +
        "AND lastAckedLocalRevision < :acked"
    )
    suspend fun advanceAckFloor(
        accountId: String,
        noteId: String,
        acked: Long
    ): Int
}
~~~

Đây là ví dụ **cập nhật ACK floor** và không xóa body rev7. Production phải kiểm ACK đúng commandId/revision/server validator, xử lý ACK đảo thứ tự và cập nhật command log trong cùng transaction. Không dùng `rowsAffected=0` để suy server chưa commit; cần reconciliation.

### 9.3. Quy tắc nhãn SYNCED

Theo contract minh họa, chỉ dùng SYNCED nếu `localRevision == lastAckedLocalRevision` và không có unresolved command cho note. WorkManager `Result.success()` hoặc `WorkInfo.SUCCEEDED` không thay server ACK.

## 10. UiState cho hai trục local save và remote sync

Thiết kế state đủ giàu ý nghĩa để Compose không phải đoán từ `WorkInfo`:

~~~kotlin
sealed interface DraftUiState {
    data object Loading : DraftUiState

    data class Ready(
        val accountId: String,
        val notebookId: String,
        val noteId: String,
        val editorText: String,
        val localSave: LocalSavePhase,
        val sync: SyncPhase
    ) : DraftUiState

    data object NotFoundOrUnauthorized : DraftUiState

    data class CannotLoad(
        val message: String
    ) : DraftUiState
}

enum class LocalSavePhase {
    UNSAVED_IN_MEMORY,
    SAVING,
    SAVED_ON_DEVICE,
    FAILED
}

enum class SyncPhase {
    PENDING,
    SENDING,
    WAITING_AUTH,
    CONFLICT,
    SYNCED
}
~~~

### 10.1. Hai trục độc lập

| Local save | Remote sync | Trạng thái người học nhìn thấy |
|---|---|---|
| UNSAVED_IN_MEMORY | PENDING | “Chưa lưu trên thiết bị” |
| SAVING | PENDING | “Đang lưu trên thiết bị” |
| SAVED_ON_DEVICE | PENDING | “Đã lưu trên thiết bị • Chưa đồng bộ” |
| SAVED_ON_DEVICE | SENDING | “Đã lưu trên thiết bị • Đang đồng bộ” |
| SAVED_ON_DEVICE | WAITING_AUTH | “Đã lưu trên thiết bị • Cần đăng nhập để đồng bộ” |
| SAVED_ON_DEVICE | CONFLICT | “Đã lưu trên thiết bị • Có xung đột” |
| SAVED_ON_DEVICE | SYNCED | “Đã lưu trên thiết bị • Đã đồng bộ” |
| FAILED | PENDING | “Lưu trên thiết bị thất bại” và nút Retry/Copy |

Các câu trên là **nhãn UX ví dụ**, có thể dùng string resource/localization trong dự án. `localSave=FAILED` không được bị che bởi `sync=SYNCED` nếu text đang hiển thị chưa commit; ưu tiên thông báo nguy cơ mất chữ.

### 10.2. Bất biến fixture A/S12/N42

~~~text
accountId == "A"
notebookId == "S12"
noteId == "N42"
editorText == "Kotlin Flow: ghi chú ban đầu\n- Ôn lại StateFlow"
localSave == SAVED_ON_DEVICE
sync == PENDING

Trong Room:
  localRevision = 6
  lastAckedLocalRevision = 5
  outbox C6 = QUEUED
~~~

Test Compose chỉ cần xác minh editor và badge; Room integration xác minh revision và command. Tách tầng giúp test không phụ thuộc quá sâu vào implementation UI.

### 10.3. Khi dữ liệu chưa đọc xong

Khi mở lại, `DraftUiState.Loading` có thể hiển thị spinner hoặc skeleton. **Không** vẽ một ô editor trống rồi báo “Đã đồng bộ” trong thời gian Room Flow chưa phát; điều đó vừa gây chớp UI vừa có thể khiến người học tạo một ghi chú trống ghi đè draft cũ.

### 10.4. Không render dữ liệu khi chưa xác thực owner

Nếu session đang Checking hoặc account B active, màn A/S12/N42 phải có lớp gate theo session. `SavedStateHandle` chứa accountId của route không phải giấy phép xem nội dung account đó; repo/backend phải kiểm quyền riêng.

## 11. Compose: màn editor có test semantics rõ ràng

Một Composable thuần nhận state và callbacks, không trực tiếp truy cập Room hoặc WorkManager:

~~~kotlin
@Composable
fun DraftEditorScreen(
    state: DraftUiState,
    onTextChanged: (String) -> Unit,
    onNavigateBack: () -> Unit,
    onRetryLocalSave: () -> Unit
) {
    when (state) {
        DraftUiState.Loading -> {
            CircularProgressIndicator(
                modifier = Modifier.testTag("draft.loading")
            )
        }

        DraftUiState.NotFoundOrUnauthorized -> {
            Text(
                "Không thể mở ghi chú này",
                modifier = Modifier.testTag("draft.unavailable")
            )
        }

        is DraftUiState.CannotLoad -> {
            Text(
                state.message,
                modifier = Modifier.testTag("draft.loadError")
            )
        }

        is DraftUiState.Ready -> {
            Column {
                Text(
                    "Sổ tay " + state.notebookId,
                    modifier = Modifier.testTag("draft.notebook")
                )
                OutlinedTextField(
                    value = state.editorText,
                    onValueChange = onTextChanged,
                    label = { Text("Nội dung ghi chú") },
                    modifier = Modifier.testTag("draft.editor")
                )

                val localLabel = when (state.localSave) {
                    LocalSavePhase.UNSAVED_IN_MEMORY ->
                        "Chưa lưu trên thiết bị"
                    LocalSavePhase.SAVING ->
                        "Đang lưu trên thiết bị"
                    LocalSavePhase.SAVED_ON_DEVICE ->
                        "Đã lưu trên thiết bị"
                    LocalSavePhase.FAILED ->
                        "Lưu trên thiết bị thất bại"
                }

                Text(
                    localLabel,
                    modifier = Modifier.testTag("draft.localSave")
                )

                val syncLabel = when (state.sync) {
                    SyncPhase.PENDING -> "Chưa đồng bộ"
                    SyncPhase.SENDING -> "Đang đồng bộ"
                    SyncPhase.WAITING_AUTH ->
                        "Cần đăng nhập để đồng bộ"
                    SyncPhase.CONFLICT ->
                        "Có xung đột cần xử lý"
                    SyncPhase.SYNCED -> "Đã đồng bộ"
                }

                Text(
                    syncLabel,
                    modifier = Modifier.testTag("draft.syncStatus")
                )

                if (state.localSave == LocalSavePhase.FAILED) {
                    Button(
                        onClick = onRetryLocalSave,
                        modifier = Modifier.testTag("draft.retrySave")
                    ) {
                        Text("Thử lưu lại")
                    }
                }

                Button(
                    onClick = onNavigateBack,
                    modifier = Modifier.testTag("draft.back")
                ) {
                    Text("Quay lại sổ tay")
                }
            }
        }
    }
}
~~~

Đây là Composable tối giản để kiểm thử; production nên dùng `Scaffold`, layout cuộn, WindowInsets, nút Up và xử lý bàn phím. Với hợp đồng **Save-before-leave**, `onNavigateBack` không được chỉ gọi `navController.popBackStack()` nếu buffer chưa commit; ViewModel phải xử lý yêu cầu lưu trước, rồi phát hành động điều hướng sau khi commit.

### 11.1. Vì sao tách localSave và syncStatus thành hai node?

Test có thể assert riêng:

~~~text
draft.localSave  = "Đã lưu trên thiết bị"
draft.syncStatus = "Chưa đồng bộ"
~~~

Một badge duy nhất `"Đã lưu"` vừa thiếu thông tin, vừa dễ tạo bug khi nội dung còn ở RAM. Người dùng cần biết rõ **cái gì đã lưu ở đâu**.

### 11.2. TestTag chỉ là locator, không thay accessibility

`Modifier.testTag` giúp test ổn định khi đổi layout hoặc bản dịch. Người dùng TalkBack cần nội dung/`stateDescription` có nghĩa. Nếu dùng icon trạng thái, nên có text/semantics như “Chưa đồng bộ” thay vì chỉ một chấm màu vàng.

### 11.3. Không đưa revision vào nhãn nếu không cần

Người học thường không cần biết `rev6` hay `C6`. UI hiển thị diễn giải dễ hiểu; test repository/Room kiểm số version. Không cố nhét SQL/WorkInfo vào Composable chỉ để test dễ viết.

## 12. Semantics tree: chọn node theo vai trò

Compose UI Testing làm việc với **semantics tree** chứ không tự đọc tất cả chi tiết layout native theo tọa độ. Khi dùng Material3 `OutlinedTextField`, test có thể tìm theo `testTag` và assert editable text.

~~~kotlin
composeRule.onNodeWithTag("draft.editor")
    .assertExists()

composeRule.onNodeWithTag("draft.syncStatus")
    .assertTextEquals("Chưa đồng bộ")
~~~

### 12.1. Ưu tiên selector ổn định

| Selector | Ưu điểm | Rủi ro |
|---|---|---|
| `onNodeWithTag("draft.editor")` | Ít phụ thuộc bản dịch/layout | Cần quy ước tag và tránh trùng |
| `onNodeWithText("Chưa đồng bộ")` | Kiểm đúng nội dung người dùng thấy | Thay đổi localization/copy |
| `onNodeWithContentDescription(...)` | Phản ánh accessibility | Phải duy trì ngôn ngữ/semantics |
| Tọa độ pixel của nút | Có thể thao tác bất kỳ vùng nào | Flaky khi font scale, screen size, insets |
| Hierarchy theo chỉ số child | Đôi khi dễ viết nhanh | Dễ hỏng khi refactor UI |

### 12.2. Hai loại assert bổ sung nhau

Trong test **hợp đồng nội dung UX**, assert text “Chưa đồng bộ”. Trong test **điều hướng/quy trình**, dùng tag để tìm đúng node sau khi xoay màn hoặc đổi ngôn ngữ. Không dùng tag thay mọi kiểm tra nội dung, vì một node với tag đúng nhưng hiển thị nhãn “Đã đồng bộ” vẫn là lỗi.

### 12.3. Nếu semantics bị merge

Một số layout và Material components merge semantics của children. Khi không tìm thấy node, có thể dùng `useUnmergedTree=true` khi thật sự cần và inspect semantics tree:

~~~kotlin
composeRule.onRoot().printToLog("DRAFT_SEMANTICS")
~~~

Không lạm dụng unmerged tree cho mọi test; ưu tiên cấu trúc semantics ổn định ở các control người dùng có thể tương tác.

### 12.4. Không sử dụng mã note trong testTag

Không cần tạo tag như `"draft_A_N42_secret"` hoặc chứa nội dung người học. Một tag chung `"draft.editor"` cộng test route/account đúng là đủ; dữ liệu riêng tư không nên xuất hiện trong logs/chẩn đoán.

## 13. Compose rendering test: nhìn thấy draft và badge pending

Một test nhanh chỉ kiểm Composable khi đã nhận UiState thích hợp, không cần Room/Worker thật:

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun readyDraftShowsSavedLocallyAndPendingSync() {
    val draftText =
        "Kotlin Flow: ghi chú ban đầu\n- Ôn lại StateFlow"

    composeRule.setContent {
        DraftEditorScreen(
            state = DraftUiState.Ready(
                accountId = "A",
                notebookId = "S12",
                noteId = "N42",
                editorText = draftText,
                localSave = LocalSavePhase.SAVED_ON_DEVICE,
                sync = SyncPhase.PENDING
            ),
            onTextChanged = {},
            onNavigateBack = {},
            onRetryLocalSave = {}
        )
    }

    composeRule.onNodeWithTag("draft.editor")
        .assertTextContains("- Ôn lại StateFlow")
    composeRule.onNodeWithTag("draft.localSave")
        .assertTextEquals("Đã lưu trên thiết bị")
    composeRule.onNodeWithTag("draft.syncStatus")
        .assertTextEquals("Chưa đồng bộ")
}
~~~

Test trên cần Compose UI Test JUnit rule và Material3 runtime tương ứng. `assertTextContains` kiểm nội dung TextField trong semantics; nếu vùng editor hiển thị rich text/custom input, cần điều chỉnh semantics/test matchers đúng với component thực.

### 13.1. Test nhánh SYNCED riêng

~~~kotlin
@Test
fun syncedDraftMustSaySynced() {
    composeRule.setContent {
        DraftEditorScreen(
            state = DraftUiState.Ready(
                accountId = "A",
                notebookId = "S12",
                noteId = "N42",
                editorText = "Kotlin Flow",
                localSave = LocalSavePhase.SAVED_ON_DEVICE,
                sync = SyncPhase.SYNCED
            ),
            onTextChanged = {},
            onNavigateBack = {},
            onRetryLocalSave = {}
        )
    }

    composeRule.onNodeWithTag("draft.syncStatus")
        .assertTextEquals("Đã đồng bộ")
}
~~~

Đây là **test độc lập**, với rule/test fixture mới, không gọi hai lần `setContent` trên cùng Compose rule test như một cách chuyển trạng thái. Muốn test một màn đang hoạt động chuyển từ pending sang synced, dùng observable mutable state/fake repository rồi assert UI update.

### 13.2. Rendering pass chưa chứng minh persistence

Test vừa rồi **tự truyền** draft text và status vào Composable. Nếu production ViewModel không đọc Room khi reopen, rendering test vẫn pass. Vì vậy bắt buộc có thêm **interaction + Room integration**.

## 14. Interaction test: nhập → commit → rời màn → mở lại

**Mục tiêu:** tác động lên UI thật, kiểm cả hai dấu hiệu qua vòng điều hướng, không chỉ render một state đã mock.

### 14.1. Chuẩn bị test fixture

App được chạy trong test host với các dependencies có thể thay thế:

- **Room database của test** có bản A/S12/N42 với body cũ, localRevision5, ackedRevision5.
- **SessionRepository fake** active A/epoch21.
- **Backend fake** luôn trả offline/không ACK trong case này.
- **WorkManager** có thể được test bằng fake scheduler hoặc WorkManager Testing; không để network thật tự nhận C6 giữa test.
- **Navigation** vào sổ tay A/S12/N42.
- **Định danh và test tags** cố định cho các controls.

### 14.2. Kịch bản end-to-end trong cùng process

~~~text
Arrange:
  Room note A/N42 body="Kotlin Flow: ghi chú ban đầu"
  localRevision=5, lastAckedLocalRevision=5
  Fake backend offline; outbox ban đầu không có C6.

Act:
  Mở A/S12/N42.
  Thêm "\n- Ôn lại StateFlow" qua TextField.
  Chờ UI báo "Đã lưu trên thiết bị" sau transaction.
  Xác minh UI báo "Chưa đồng bộ".
  Nhấn "Quay lại sổ tay".
  Từ danh sách sổ tay, mở lại N42.

Assert:
  TextField chứa đúng hai dòng.
  Badge vẫn "Chưa đồng bộ".
  Room note có localRevision=6, ackedRevision=5.
  Outbox C6=QUEUED, không có server ACK.
~~~

### 14.3. Test scaffold với App-specific harness

~~~kotlin
@get:Rule
val composeRule =
    createAndroidComposeRule<MainActivity>()

@Test
fun navigateAwayAndReopenRetainsPendingDraft() {
    testHarness.setOffline(true)
    testHarness.seedNote(
        accountId = "A",
        notebookId = "S12",
        noteId = "N42",
        text = "Kotlin Flow: ghi chú ban đầu",
        localRev = 5L,
        ackedRev = 5L
    )

    testHarness.openNote("A", "S12", "N42")

    composeRule.onNodeWithTag("draft.editor")
        .performTextInput("\n- Ôn lại StateFlow")

    composeRule.waitUntil(timeoutMillis = 5_000L) {
        composeRule.onAllNodesWithTag("draft.localSave")
            .fetchSemanticsNodes()
            .any { node ->
                node.config.getOrNull(SemanticsProperties.Text)
                    ?.any { it.text == "Đã lưu trên thiết bị" }
                    ?: false
            }
    }

    composeRule.onNodeWithTag("draft.syncStatus")
        .assertTextEquals("Chưa đồng bộ")

    composeRule.onNodeWithTag("draft.back")
        .performClick()

    testHarness.openNote("A", "S12", "N42")

    composeRule.onNodeWithTag("draft.editor")
        .assertTextContains("- Ôn lại StateFlow")
    composeRule.onNodeWithTag("draft.syncStatus")
        .assertTextEquals("Chưa đồng bộ")
}
~~~

Đây là **test scaffold**: `testHarness` là fixture/DI navigation API **do dự án triển khai**, không phải AndroidX API sẵn có; `seedNote` cần chạy trước màn Activity đọc dữ liệu (hoặc reset/relaunch qua harness) và hàm `openNote` phải thực hiện điều hướng bằng luồng UI/host test. Đoạn `SemanticsProperties.Text` là cách inspect text semantics; tùy phiên bản Compose có thể thuận tiện hơn dùng matcher `hasText(...)` qua `onAllNodes(...)`. Tránh gọi bất kỳ thao tác network thật trong test này.

### 14.4. Không bắt test đợi một khoảng thời gian tùy ý

Đây là dấu hiệu kém ổn định:

~~~kotlin
Thread.sleep(2_000L) // Không phải bằng chứng Room commit.
~~~

Thay bằng **điều kiện quan sát được** (“Đã lưu trên thiết bị” chỉ sau commit) hoặc chờ DAO/command snapshot trong test harness. Nếu test chỉ ngủ lâu, một autosave bị hủy khi bấm Back nhanh vẫn có thể bị bỏ sót.

### 14.5. Test đóng mở trong navigation graph đúng

Nếu màn chi tiết nằm trong sổ tay, `Back` có thể quay về danh sách note trong sổ tay, sau đó bạn phải mở N42 từ list. `testHarness.openNote` không nên chỉ set trực tiếp `UiState.Ready`, vì như vậy bỏ qua route/viewmodel/DAO cần kiểm.

## 15. Room integration test: dữ liệu thật sau dispose ViewModel

Một test database in-memory hữu ích để kiểm transaction và DAO, dù **không** chứng minh process death:

~~~kotlin
@Test
fun committedDraftAndOutboxAreReadBackTogether() = runTest {
    val db = createInMemoryStudyNotesDbForTest()
    try {
        seedNoteRevisionFive(db)

        val repo = buildDraftRepository(db)
        val revision = repo.saveDraft(
            key = NoteKey("A", "N42"),
            notebookId = "S12",
            newBody =
                "Kotlin Flow: ghi chú ban đầu\n" +
                "- Ôn lại StateFlow"
        )

        assertEquals(6L, revision)

        val note = requireNotNull(
            db.noteDao().getByKey("A", "N42")
        )
        assertEquals(6L, note.localRevision)
        assertEquals(5L, note.lastAckedLocalRevision)
        assertTrue(
            note.body.contains("- Ôn lại StateFlow")
        )

        val commands = db.outboxDao()
            .findCommandsForTest("A", "N42")
        assertEquals(1, commands.size)
        assertEquals(6L, commands.single().localRevision)
        assertEquals("QUEUED", commands.single().status)
    } finally {
        db.close()
    }
}
~~~

`createInMemoryStudyNotesDbForTest`, `seedNoteRevisionFive`, `findCommandsForTest` và repository factory là **fixture do dự án định nghĩa**, không có sẵn trong Room. Với Room, có thể dùng Android instrumentation hoặc Robolectric phù hợp. Một unit test fake repository không thể phát hiện lỗi SQL, transaction hay composite key.

### 15.1. Test trường hợp transaction thất bại giữa chừng

~~~text
Given:
  Note A/N42 rev5.
When:
  Outbox insert giả lập lỗi (ví dụ commandId trùng).
Then:
  Room transaction rollback.
  Note không tự chuyển sang rev6 nếu command không tồn tại.
  UI không hiện "Đã lưu trên thiết bị" cho nội dung mới.
~~~

Cần test rollback bằng DB thực; mock DAO có thể không mô phỏng transaction đúng.

### 15.2. Một test DB cần check cùng account

Chèn B/N42 với text khác, đọc A/N42 rồi assert B không bao giờ xuất hiện. Test dùng dữ liệu giống nhau cho cả A/B khó phát hiện lỗi cross-account.

### 15.3. In-memory Room khác dữ liệu qua reopen process

Sau khi đóng DB in-memory, nội dung biến mất. Vì vậy kết quả test này chứng minh transaction/query/Flow, **không** được đưa vào báo cáo như bằng chứng persistence qua process death. Test đó cần database file và quy trình khởi động lại riêng.

## 16. Activity recreation: giá trị và giới hạn

Một test instrumented với `createAndroidComposeRule<MainActivity>()` có thể gọi:

~~~kotlin
composeRule.activityRule.scenario.recreate()
~~~

Sau đó assert editor text và nhãn sync. Nhưng cần phân tích:

- ViewModel có thể được giữ qua Activity recreation nên dữ liệu có thể còn trong RAM.
- Hệ thống có thể khôi phục `rememberSaveable`, tiếp tục che lỗi Room chưa ghi.
- Một số activity result/permission/navigation state có vòng đời riêng.
- Nếu mục tiêu là dữ liệu bền, dùng thêm Room readback và cold-process test.

### 16.1. Kiểm tra khi rotation xảy ra lúc local save đang chạy

~~~text
T0 UI editor có buffer mới.
T1 Save transaction chưa kết thúc.
T2 Activity recreate.
T3 ViewModel còn nhưng screen mới dựng.
Expected:
  Không tạo hai command C6 khác nhau do lifecycle.
  Editor giữ đúng text theo policy.
  Nếu commit thành công thì localSave=SAVED_ON_DEVICE.
  Badge PENDING cho tới khi server ACK.
~~~

### 16.2. Thay đổi configuration không được tự enqueue lại mỗi lần Compose

Nếu code đặt `enqueueSync()` ngay trong thân Composable, recomposition/recreation có thể tạo nhiều request không cần thiết. WorkManager unique work và command idempotency giúp chống duplicate, nhưng side effect vẫn phải được kích hoạt từ repository/work coordinator, không phải mỗi lần render UI.

### 16.3. Kiểm thử locale và font scale

Nếu nhãn được dịch, test dựa vào stable tags và dùng string resources kỳ vọng theo locale. Với font scale lớn, nội dung/dấu “Chưa đồng bộ” không nên bị cắt hoặc che dưới bàn phím/nút Back; dùng Compose UI test hoặc screenshot/visual QA tùy mục tiêu.

## 17. Process death và cold launch: kiểm đúng ranh giới

**Quy tắc:** khi app khởi động lại từ process mới, nguồn dữ liệu editor phải được tái tạo từ **Room file database** và phiên hợp lệ, không từ một biến đã sống sót tình cờ trong test process.

### 17.1. Test chuẩn bị và quan sát sau restart

~~~text
Phase 1:
  App chạy account A, sổ tay S12, note N42.
  Nhập phần bổ sung.
  Chờ Room commit rev6 + outbox C6.
  Xác minh localSave=SAVED_ON_DEVICE; sync=PENDING.

Phase 2:
  Kết thúc app process theo cơ chế test phù hợp.
  Không xóa app data/Room.
  Giữ fake backend offline, không phát ACK C6.
  Mở lại app/phiên A bằng process mới.

Phase 3:
  Đi đến A/S12/N42.
  Xác minh nội dung hai dòng.
  Xác minh badge Chưa đồng bộ.
  Đọc DB file: rev6, acked5, C6 pending.
~~~

### 17.2. Một script QA cold launch có thể dùng ADB

Ví dụ lệnh thủ công trên môi trường test (thay package name và Activity của ứng dụng):

~~~bash
adb shell am force-stop com.example.studynotes
adb shell monkey -p com.example.studynotes 1
~~~

`force-stop` là **một loại cold start test**, không mô phỏng đầy đủ system-managed process death và không hứa WorkManager tiếp tục chạy giống tình huống user chỉ bấm Home. Test phải xác minh Room file còn, **không chạy `pm clear` giữa hai pha**. Lệnh `monkey` khởi chạy package theo intent launcher phù hợp trên thiết bị test; khi cần điều hướng chính xác, dùng UIAutomator hoặc host test riêng.

### 17.3. Vì sao test runner có thể làm bài test bị sai?

Instrumentation thường chạy cùng/điều khiển process app; nếu chính test tự kill process đang chứa runner, runner có thể chết trước khi assert Phase 3. Giải pháp là **test orchestrator/harness bên ngoài process** chia trước–sau, hoặc dùng một test hạ tầng phục hồi process do hệ thống hỗ trợ. Không gọi `Process.killProcess(Process.myPid())` rồi kỳ vọng cùng JUnit method tiếp tục chạy bình thường.

### 17.4. Phân biệt process death với dữ liệu bị xóa

Nếu người dùng vào Settings → Clear storage hoặc gỡ app, database app-private thường bị xóa. Không được cam kết bản nháp vẫn còn sau khi người dùng **chủ động xóa dữ liệu ứng dụng**, trừ khi backend/backup phục hồi theo chính sách đã công bố.

## 18. Offline deterministically: không phụ thuộc nút Wi-Fi

Một UI test “offline” không nên chỉ bật airplane mode bằng thao tác tay rồi hy vọng backend không nhận C6:

- Một số thiết bị có network policy khác nhau.
- WorkManager scheduling có thể bị trì hoãn ngoài thời điểm test.
- Một request đang bay từ trước có thể đã ACK ngay trước lúc offline.
- CI device dùng network khác máy lập trình.

### 18.1. Fake network boundary

~~~kotlin
interface NotesSyncApi {
    suspend fun upload(
        command: OutboxEntity
    ): UploadResult
}

sealed interface UploadResult {
    data class Acked(
        val commandId: String,
        val localRevision: Long,
        val newServerVersion: String
    ) : UploadResult

    data object Offline : UploadResult
    data object Conflict : UploadResult
    data object WaitingAuth : UploadResult
}
~~~

Trong test chính, fake trả `Offline` hoặc **không thực thi** upload. Assertion quan trọng không phải `isConnected=false`, mà là **không có ACK cho rev6**, Room giữ C6 và UI vẫn PENDING.

### 18.2. Test WorkManager riêng, không cho nó quyết định timing của UI test

Với Compose test, dùng một controllable work scheduler/fake sync boundary để duy trì pending. Dùng AndroidX WorkManager Testing cho behavior của Worker và constraints. Không viết:

~~~kotlin
Thread.sleep(15_000L) // Mong WorkManager chắc chắn chạy xong.
~~~

WorkManager không bảo đảm một thời điểm chạy cụ thể. Cần đợi điều kiện ổn định ở repository/Room và test thời gian riêng khi thật sự cần.

### 18.3. Offline không đồng nghĩa auth revoked

Nếu backend trả IOException do mất mạng, không đổi badge thành “Bạn đã đăng xuất” và không xóa draft. `WAITING_AUTH` chỉ áp dụng khi policy xác thực có bằng chứng, không dùng cho mọi lỗi đồng bộ.

## 19. WorkManager: một lượt work hoàn thành chưa phải server ACK

Giả sử Worker xử lý outbox C6 khi backend offline và có một chiến lược chờ retry.

~~~kotlin
class NotesSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val coordinator: NotesSyncCoordinator
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val owner =
            inputData.getString("account_key")
                ?: return Result.failure()

        return when (coordinator.syncOwner(owner)) {
            SyncRunOutcome.Completed ->
                Result.success()
            SyncRunOutcome.RetryNetwork ->
                Result.retry()
            SyncRunOutcome.NeedsUserAction ->
                Result.success()
        }
    }
}
~~~

Đây là khung sử dụng dependency injection/WorkerFactory; `NotesSyncCoordinator`/`SyncRunOutcome` do dự án định nghĩa. `NeedsUserAction → Result.success()` nghĩa là **lượt work đã ghi trạng thái chờ user vào Room**, không khẳng định mọi note đã đồng bộ.

### 19.1. Worker không được đổi sync state chỉ vì đã khởi chạy

Khi Worker bắt đầu, C6 có thể chuyển từ QUEUED sang SENDING; UI có thể hiển thị “Đang đồng bộ”. Nếu mất mạng, trở lại QUEUED/RETRY_PENDING. Không nên ghi `lastAckedLocalRevision=6` cho tới khi server trả ACK hợp lệ.

### 19.2. APP restart trước enqueue work

Nếu Room đã commit C6 nhưng app chết trước khi gọi `WorkManager.enqueue()`, lần bootstrap sau phải **phát hiện unresolved outbox và lên lịch lại**. Test persistence cần có ca này. WorkManager unique names giảm duplicate scheduling nhưng không thay idempotency ở command/backend.

### 19.3. Không lấy account active B cho work của A

Worker có thể thức sau khi user logout A/login B. Đọc command owner A; không gửi C6 bằng token B, không hiển thị trạng thái C6 trong sổ tay B/S12. Nếu A không còn credential phù hợp, lưu WAITING_AUTH hoặc chính sách tương đương.

### 19.4. Chỉ hiển thị “Đã đồng bộ” khi có ACK revision mới nhất

Test WorkManager cho `WorkInfo.State.SUCCEEDED` nhưng outbox vẫn có C6 là một **negative case** bắt buộc: badge PENDING không được chuyển SYNCED.

## 20. Races: đang sync thì người dùng sửa tiếp

Ngoài ACK rev6 đến khi rev7 tồn tại, còn nhiều thứ tự sự kiện:

| Timeline | Sai lầm dễ gặp | Kết quả đúng |
|---|---|---|
| User gõ rev6, save chưa commit, nhấn Back | Hủy coroutine, mất chữ | Flush before leave hoặc báo chưa lưu |
| C6 gửi, user tạo rev7, ACK C6 về | Clear pending cho rev7 | Rev7 vẫn chưa đồng bộ |
| User mở lại giữa lúc C6 đang gửi | Reset badge về SYNCED từ data cache | Badge SENDING/PENDING theo Room |
| UI process chết trước enqueue work | C6 không bao giờ được gửi | Bootstrap/reconciliation enqueue unresolved |
| C6 timeout sau server commit | Retry bằng command ID mới | Dùng idempotency key bền để đối chiếu ACK |
| User B login khi C6 của A chờ | B thấy text/badge của A | Scope account và session epoch |
| Server trả 409/412 version conflict | Retry liên tục hoặc tự overwrite | CONFLICT, giữ local và yêu cầu giải quyết |
| Room không đủ dung lượng | UI báo “Đã lưu” trước commit | FAILED và giữ buffer/đường sao chép |
| User xóa N42 khi C6 đang gửi | ACK cũ resurrect note | Tombstone/revision guard |

### 20.1. Test race bằng rào chắn, không ngẫu nhiên

Tạo fake repository hoặc `CompletableDeferred` giữ request tại một mốc; cho phép test assert PENDING trước khi fake trả ACK. Không cần chạy hàng nghìn lần và hy vọng timing tự lộ bug.

### 20.2. Flow có conflation

`StateFlow` lưu **snapshot mới nhất**, collector có thể bỏ qua intermediate values. Nếu cần assert “Đang lưu” hoặc “Đang đồng bộ”, fake giữ transaction/network pending đủ lâu để trạng thái quan sát được. Không bắt StateFlow phát từng lần gán khi xảy ra liên tiếp.

### 20.3. Một UI frame không tương đương một Room commit

Compose có thể render text người dùng vừa gõ trước khi transaction hoàn tất; đó là responsiveness tốt, nhưng không có nghĩa dữ liệu trên đĩa đã ghi. Test phải liên hệ nhãn “Đã lưu” với kết quả commit, không chỉ nhìn TextField có nội dung.

## 21. Kiểm tra ở cấp sổ tay, không chỉ trong editor

Đề bài nói **“mở lại sổ tay vẫn có bản nháp và trạng thái chưa đồng bộ”**. Nếu test chỉ mở trực tiếp note N42 qua deep link rồi kiểm TextField, nó bỏ qua một phần hợp đồng: danh sách sổ tay/ghi chú phải cho người học **nhận biết còn nội dung cần đồng bộ** trước khi vào editor.

### 21.1. Hai bề mặt UI cần kiểm

| Bề mặt | Dữ liệu fixture A/S12/N42 | Kỳ vọng |
|---|---|---|
| **Danh sách sổ tay** | S12 có ít nhất 1 note pending | Card S12 có chỉ báo “1 ghi chú chưa đồng bộ” hoặc biểu tượng có semantics tương đương |
| **Danh sách ghi chú trong S12** | N42 local rev6 / ACK5 | N42 còn trong list với excerpt bản nháp và badge “Chưa đồng bộ” |
| **Editor N42** | Body 2 dòng từ Room | TextField có “- Ôn lại StateFlow”, local saved + pending |
| **Sau quay về danh sách** | C6 vẫn QUEUED | Chỉ báo pending chưa mất |
| **Sau mở lại từ danh sách** | Vẫn offline | Mọi chỉ báo nhất quán với editor |

### 21.2. Trạng thái tổng hợp sổ tay

~~~kotlin
data class NotebookSyncSummary(
    val accountId: String,
    val notebookId: String,
    val pendingNotes: Int,
    val conflictNotes: Int
)
~~~

Một truy vấn đơn giản chỉ đếm note hiện có có revision chưa ACK:

~~~kotlin
@Dao
interface NotebookSummaryDao {
    @Query(
        "SELECT COUNT(*) FROM notes " +
        "WHERE accountId = :accountId " +
        "AND notebookId = :notebookId " +
        "AND localRevision > lastAckedLocalRevision"
    )
    fun observeLocallyNewerNoteCount(
        accountId: String,
        notebookId: String
    ): Flow<Int>
}
~~~

Đây là **một phần** của thuật toán tính pending. Production còn phải xét các `outbox` chưa ACK (đặc biệt delete/tombstone không còn row note), WAITING_AUTH/CONFLICT và quy tắc gộp command; không chỉ COUNT này rồi tuyên bố tất cả đã sync. Nếu outbox không lưu notebookId, cần join qua note/tombstone metadata có owner đúng, hoặc mở rộng schema có kiểm soát.

### 21.3. Semantics ổn định cho card sổ tay

~~~kotlin
@Composable
fun NotebookCard(
    notebookId: String,
    title: String,
    pendingCount: Int,
    onOpen: () -> Unit
) {
    Column {
        Text(title)
        if (pendingCount > 0) {
            Text(
                pendingCount.toString() +
                    " ghi chú chưa đồng bộ",
                modifier = Modifier.testTag(
                    "notebook.pending." + notebookId
                )
            )
        }

        Button(
            onClick = onOpen,
            modifier = Modifier.testTag(
                "notebook.open." + notebookId
            )
        ) {
            Text("Mở sổ tay")
        }
    }
}
~~~

Ví dụ rút gọn, chưa có `LazyColumn`/accessibility group/small-screen handling. Test có thể:

~~~kotlin
composeRule.onNodeWithTag("notebook.pending.S12")
    .assertTextEquals("1 ghi chú chưa đồng bộ")

composeRule.onNodeWithTag("notebook.open.S12")
    .performClick()
~~~

Ở màn thật, sổ tay có thể có nhiều ghi chú đang pending. **Số đếm** phải dựa trên distinct note owners và trạng thái nghiệp vụ, không đếm mỗi outbox command như một ghi chú: một note có nhiều edits/commands nhưng chỉ là **một** note chưa đồng bộ.

### 21.4. Không để WorkInfo điều khiển số đếm sổ tay

Một WorkManager job thành công không tự làm `pendingCount=0`. Chỉ khi Room/outbox phản ánh ACK của **mọi revision liên quan** mới được giảm về 0. UI test cần có negative case: `WorkInfo.SUCCEEDED` nhưng `A/N42 rev6/ACK5`, card S12 vẫn báo có pending.

## 22. ViewModel khởi tạo lại từ Room Flow

Một ViewModel có thể kết hợp `observeNote` và `observeUnresolved` để tạo trạng thái màn:

~~~kotlin
class DraftViewModel(
    savedStateHandle: SavedStateHandle,
    noteDao: NoteDao,
    outboxDao: OutboxDao
) : ViewModel() {
    private val accountId: String =
        checkNotNull(savedStateHandle["accountId"])
    private val notebookId: String =
        checkNotNull(savedStateHandle["notebookId"])
    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"])

    val persistedState: StateFlow<DraftUiState> =
        combine(
            noteDao.observeNote(
                accountId, notebookId, noteId
            ),
            outboxDao.observeUnresolved(
                accountId, noteId
            )
        ) { note, unresolved ->
            if (note == null) {
                DraftUiState.NotFoundOrUnauthorized
            } else {
                val hasUnackedRevision =
                    note.localRevision >
                        note.lastAckedLocalRevision

                val syncPhase = when {
                    unresolved.any { it.status == "CONFLICT" } ->
                        SyncPhase.CONFLICT
                    unresolved.any { it.status == "WAITING_AUTH" } ->
                        SyncPhase.WAITING_AUTH
                    unresolved.any { it.status == "SENDING" } ->
                        SyncPhase.SENDING
                    hasUnackedRevision || unresolved.isNotEmpty() ->
                        SyncPhase.PENDING
                    else -> SyncPhase.SYNCED
                }

                DraftUiState.Ready(
                    accountId = accountId,
                    notebookId = notebookId,
                    noteId = noteId,
                    editorText = note.body,
                    localSave = LocalSavePhase.SAVED_ON_DEVICE,
                    sync = syncPhase
                )
            }
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000L),
            DraftUiState.Loading
        )
}
~~~

**Đây là ViewModel chỉ đọc dữ liệu đã commit.** Editor thật còn có edit buffer riêng và handlers `onTextChanged`, save policy, status `UNSAVED_IN_MEMORY/SAVING/FAILED`. Không lấy pipeline `persistedState` trên rồi gắn trực tiếp vào TextField có thể ghi, bởi mỗi lần Room emit từ outbox có thể vô tình **reset chữ đang gõ chưa commit**. Khi triển khai, kết hợp persisted data với edit buffer có generation/request ID và clear buffer đúng khi transaction tương ứng hoàn tất.

### 22.1. Nếu chưa có subscriber, stateIn có thể chưa khởi động

`SharingStarted.WhileSubscribed(5_000)` chỉ collect upstream khi có subscriber. Nếu unit test khởi tạo ViewModel rồi đọc `persistedState.value` ngay, nó có thể là Loading. Dùng Turbine hoặc collector chủ động; trong Compose dùng `collectAsStateWithLifecycle()`.

### 22.2. Cần gate phiên đang hoạt động

Route có `accountId="A"` trong SavedStateHandle không chứng minh user vẫn là A. Khi logout hoặc login B, root protected graph phải ngừng hiển thị A/S12/N42, ngay cả khi Room còn cache A. Repository/session layer cần owner validation, không chỉ copy tham số navigation.

### 22.3. Không xóa trạng thái pending khi Flow ngừng collect

Khi người dùng rời màn, `WhileSubscribed` có thể dừng upstream sau timeout. Outbox và note vẫn trong Room; mở màn lại thì Flow phát snapshot hiện tại. Không đặt logic “hết subscriber → markSynced” hoặc reset pending khi ViewModel onCleared.

### 22.4. Thời gian hiển thị nhãn

Sau reopen, UI có thể ngắn gọn hiển thị Loading trước khi Room phát Ready. Điều quan trọng là **không hiển thị SYNCED sai** trong khoảng chờ. Khi state là Ready, badge phải phản ánh outbox/revision mới nhất và không có “flash” từ cache tài khoản khác.

## 23. Navigation, SavedStateHandle và sai lệch route

Trong Navigation Compose, nên truyền các ID ngắn/ổn định (accountId/notebookId/noteId) thay vì đưa cả bản nháp vào route:

~~~kotlin
@Serializable
data class NoteEditorRoute(
    val accountId: String,
    val notebookId: String,
    val noteId: String
)
~~~

Trong ViewModel dùng `SavedStateHandle.toRoute<NoteEditorRoute>()` khi cấu hình type-safe routes tương thích, rồi xác minh session trước khi query Room. Ghi chú/bản nháp thực tế phải lấy từ repository theo composite key.

### 23.1. Không serialize toàn bộ draft qua Navigation

Một `Parcelable`/JSON body dài có thể stale, tăng Bundle size, không chứa trạng thái pending đồng nhất với Room và tạo nguy cơ vượt Binder transaction. ID ngắn + Room source of truth phù hợp hơn.

### 23.2. Test S12 và S13 có cùng noteId trong cùng account

Nếu domain dùng noteId chỉ unique trong một sổ tay, khóa DB phải gồm cả `notebookId`; ví dụ bài này giả định noteId unique theo account, nhưng vẫn xác minh notebook membership. **Đừng tự dùng một mô hình khóa trong test nếu backend cho phép N42 ở cả S12 và S13.** Thay composite key/schema theo contract thực.

### 23.3. Deep link sau restart

Một deep link mở A/S12/N42 phải qua session gate. Khi chưa đăng nhập A, không render private draft do đường dẫn mang accountId A. Sau xác thực đúng, đọc note Room, badge PENDING từ local metadata; không gán SYNCED chỉ vì deep link chạy sau cold launch.

### 23.4. Không dùng navigation effect để chứng minh lưu thành công

Một sự kiện `NavigateBack` xảy ra không tự bảo đảm Room commit. Với Save-before-leave, test phải kiểm DAO revision/outbox và trạng thái saved trước khi chấp nhận navigation hoàn tất.

## 24. Test rời màn ngay trước autosave deadline

Đây là **negative case** mà nhiều bài test chờ quá lâu sẽ bỏ qua.

### 24.1. Dùng fake save đang chờ để kiểm UI

~~~kotlin
interface DraftSaver {
    suspend fun save(
        key: NoteKey,
        body: String
    ): Long
}

class BlockingDraftSaver : DraftSaver {
    val releaseSave = CompletableDeferred<Long>()
    var callCount: Int = 0

    override suspend fun save(
        key: NoteKey,
        body: String
    ): Long {
        callCount++
        return releaseSave.await()
    }
}
~~~

Giả sử ViewModel thực hiện **Save-before-leave**: bấm Back sẽ gọi `save()` và chỉ phát navigation sau khi save hoàn thành.

~~~text
Arrange:
  Fake save chưa hoàn tất, editor đang chứa chữ mới.

Act:
  User bấm Quay lại ngay sau khi nhập, trước debounce deadline.

Assert trước release:
  Fake save được gọi đúng theo policy.
  Editor chưa bị đóng nếu policy chờ save.
  UI hiển thị SAVING, không báo đã lưu.

Act:
  Test complete releaseSave với revision6.

Assert sau release:
  Màn điều hướng về S12.
  Khi mở N42 lại, body đọc từ Room chứa chữ mới.
  Badge PENDING còn cho tới ACK.
~~~

### 24.2. Nếu save thất bại

~~~text
Given:
  Fake save ném IOException/storage error.

Then:
  Không tự đóng editor nếu save-before-leave là hợp đồng.
  Hiển thị LocalSavePhase.FAILED.
  Người học còn có thể Retry hoặc Copy nội dung.
  Không hiển thị SAVED_ON_DEVICE cho chữ chưa commit.
~~~

### 24.3. Không chỉ test bản nháp sau một khoảng chờ dài

Test bình thường có thể đợi UI xác nhận saved trước Back; test deadline này **cố tình** bấm Back ngay. Hai test bổ sung nhau: một test chứng minh reopen dữ liệu đã commit, một test chứng minh nút Back không làm mất chữ chưa commit trong tình huống thực tế.

### 24.4. Xác minh hủy không phá transaction đang commit

Nếu người dùng rời màn trong lúc lưu, việc hủy coroutine không nên để database nửa vời. Room transaction đảm bảo commit/rollback atomic; UI phải xử lý theo kết quả thật. Nếu repository save dùng scope dài hơn màn, cần policy về cancellation ownership rõ ràng, không chỉ tin vào `GlobalScope`.

## 25. Khi server ACK đến sau khi mở lại

Một test UI có hai phần:

### 25.1. Trước ACK

~~~text
Room A/N42 localRev=6, ackedRev=5, C6=QUEUED.
Mở lại A/S12:
  S12: 1 ghi chú chưa đồng bộ.
Mở N42:
  TextField chứa "- Ôn lại StateFlow".
  Đã lưu trên thiết bị.
  Chưa đồng bộ.
~~~

### 25.2. Sau ACK hợp lệ cho revision6

~~~text
Fake server trả ACK(commandId=C6, localRevision=6).
Repository Room transaction:
  C6 -> ACKNOWLEDGED.
  lastAckedLocalRevision -> 6.
  serverVersion -> validator mới từ server.

Kỳ vọng:
  UI và sổ tay update qua Room Flow.
  Nếu không có command mới, nhãn -> Đã đồng bộ.
  Pending count S12 -> 0.
  Body không đổi.
~~~

### 25.3. Nhánh ACK cũ

~~~text
Trong lúc C6 đang gửi, user tạo C7/revision7.
ACK C6 về.
Expected:
  Note vẫn revision7 với body mới.
  Ack floor chỉ lên 6.
  S12 vẫn có ít nhất 1 ghi chú chưa đồng bộ.
  N42 vẫn PENDING/SENDING theo trạng thái C7.
~~~

### 25.4. Test Flow bằng fake có rào chắn

Có thể dùng Turbine `awaitItem()` và coroutine test scheduler để quan sát PENDING rồi SYNCED sau khi hoàn tất fake ACK. Vì StateFlow conflation, không assert mọi gán nội bộ; giữ backend Deferred ở trạng thái pending trước khi test quyết định release. Room integration cũng phải kiểm transaction metadata để tránh một fake ViewModel tự phát SYNCED thiếu ACK.

## 26. Xử lý lỗi, xung đột và khả năng khôi phục

Khi mở lại sổ tay, “Chưa đồng bộ” có thể do nhiều nguyên nhân cần UX riêng:

| Nguyên nhân | Room/outbox | UI hợp lý |
|---|---|---|
| Chưa có mạng | C6 QUEUED/RETRY_PENDING | “Chưa đồng bộ – sẽ thử lại khi có mạng” |
| Worker đang gửi | C6 SENDING | “Đang đồng bộ” |
| Token A hết hạn | C6 WAITING_AUTH | “Cần đăng nhập để đồng bộ” |
| Server version conflict | C6 CONFLICT | “Có xung đột cần xử lý” |
| Local storage full trước commit | Không có revision6 hợp lệ | “Lưu trên thiết bị thất bại”, giữ buffer |
| Server ACK C6, không có revision mới | C6 ACKNOWLEDGED; localRev6==ACK6 | “Đã đồng bộ” |
| Server ACK C6, localRev7 còn | C7 QUEUED | Vẫn “Chưa đồng bộ” |

### 26.1. Lỗi mạng không làm mất note

Khi offline, Room vẫn là nguồn dữ liệu hiển thị; Worker retry không được thay body bằng nội dung server cũ hoặc xóa draft. Nếu backend phản hồi lỗi vĩnh viễn, UI không nên ẩn ghi chú; hiển thị trạng thái chờ xác thực/xung đột hoặc quyền truy cập theo policy.

### 26.2. Conflict không tự retry vô hạn

Nếu server từ chối `If-Match` vì revision mới hơn, cần lưu conflict data và báo cho người học. Không tự đổi từ PENDING sang SYNCED để làm badge biến mất, cũng không retry mãi một precondition cũ.

### 26.3. Không xóa note khi permission thông báo bị từ chối

Trạng thái ghi chú và sync không phụ thuộc quyền `POST_NOTIFICATIONS`. User tắt thông báo chỉ ảnh hưởng kênh nhắc, không được làm mất Room draft hoặc xóa pending badge trong app.

### 26.4. Logout/đổi account

Sau logout A, protected editor không được render A/N42. Nếu policy cho phép giữ cache A được bảo vệ, mở lại khi A đăng nhập vẫn có draft và C6 pending. Khi B login, B/S12/N42 có text riêng; không được hiển thị pending của A trên card B/S12.

### 26.5. Process chết trong lúc bản nháp đang sync

Nếu Room đã commit rev6/C6, app restart có thể hiển thị PENDING rồi Worker reconcile theo chính sách. Nếu ACK thực ra đã xảy ra nhưng response thất lạc, client cần idempotency key và đối chiếu server; **không** đánh dấu SYNCED chỉ vì đoán request đã thành công.

## 27. Accessibility, localization và màn hình nhỏ

Test “vẫn có trạng thái chưa đồng bộ” không chỉ là assert Boolean; trạng thái phải **đọc được và dễ nhận biết**.

### 27.1. Không chỉ có dấu chấm màu vàng

Một icon màu vàng không đảm bảo người dùng mù màu hoặc TalkBack hiểu. Có text “Chưa đồng bộ” hoặc semantics `stateDescription` có nghĩa. Nếu là icon-only, phải test content description đúng.

### 27.2. Text Field cần label và giữ focus hợp lý

Khi mở lại, TextField chứa bản nháp. App có thể không tự focus để tránh bật bàn phím không mong muốn; nếu restore cursor/scroll state, chúng là UI state có thể dùng `rememberSaveable`/SavedStateHandle, **không phải** bản nháp cần lưu bền.

### 27.3. Font scale lớn

Với font scale 1.5× hoặc 2× trên thiết bị kiểm thử, nội dung badge không nên bị clip, che mất editor hoặc buộc user thao tác vùng quá nhỏ. Compose UI test/visual QA phải kiểm khả năng cuộn, không chỉ assert node tồn tại trong semantics.

### 27.4. Đổi ngôn ngữ/rotation

Nếu dùng string resource, text label có thể đổi theo locale; test locator dùng tag, test nội dung dùng resource theo cấu hình. Khi Activity recreation, không tạo thêm command outbox do Composable chạy lại, cũng không đổi badge sai thành SYNCED.

### 27.5. Dữ liệu riêng tư trong logs test

Để kiểm nội dung, test fixture dùng chuỗi giả định. Không print bản nháp thật của người dùng vào test report/analytics/crash logs. Test tags cũng không cần chứa nội dung hoặc token.

## 28. Các lỗi thực tế cần test âm tính

### 28.1. Chỉ lưu `rememberSaveable(editorText)`

Rotation test có thể pass nhưng sau cold launch chữ mất. Phải có test Room file persistence và test buffer-before-commit riêng.

### 28.2. Hiển thị `SYNCED` theo `WorkInfo.SUCCEEDED`

Một Worker có thể hoàn thành một lượt nhưng C6 vẫn queued/conflict. Test giả WorkInfo SUCCEEDED cùng rev6/ACK5 phải giữ PENDING.

### 28.3. Đếm số command thay số note chưa đồng bộ

Một note có C6/C7 thì card S12 không nên báo “2 ghi chú chưa đồng bộ” nếu chỉ N42 dirty. Test dùng fixture nhiều commands cùng note.

### 28.4. Test chỉ sau khi đợi quá lâu

Autosave bug khi user bấm Back nhanh bị che. Có ca Back ngay trước debounce, fake save pending và lỗi lưu local.

### 28.5. Test chỉ assert editor nhưng không assert badge

UI vẫn có text song nhãn sai “Đã đồng bộ”. Kiểm cả editor và `draft.syncStatus`, đồng thời card sổ tay.

### 28.6. Test chỉ assert badge nhưng không assert text

Outbox C6 pending nhưng body revision6 chưa commit có thể được test giả lập sai. Kiểm đúng text hai dòng và Room localRevision/outbox.

### 28.7. Dùng database in-memory để tuyên bố process death PASS

In-memory test không giữ dữ liệu khi process thật bị dừng. Dùng file DB/khởi động process mới với harness phù hợp.

### 28.8. Dùng navigation không làm mất ViewModel rồi coi là reopen

Mở lại qua cùng ViewModel có thể đọc từ RAM. Thêm kiểm tra tạo lại ViewModel/repository và DB readback.

### 28.9. Test bằng network thật trên CI

ACK có thể về bất kỳ lúc nào làm badge đổi. Dùng fake HTTP/scheduler và chốt fixture không ACK cho case pending; test network thật ở tầng E2E riêng.

### 28.10. Seed data sau khi Activity đã load

UI có thể đọc DB rỗng trước khi seed, gây flash/overwrite. Seed trước launch hoặc dùng test-specific DI/reset/relaunch có điều kiện, chờ DB ổn định.

### 28.11. Không scope owner khi query

A/S12/N42 và B/S12/N42 trùng ID; test với cùng nội dung bỏ lọt lỗi. Dùng title/body khác và assert không lộ B.

### 28.12. Nếu server ACK cũ, clear tất cả pending

Rev7 bị đánh dấu synced vì ACK rev6. Test thứ tự gõ rev7 trước khi fake ACK C6.

### 28.13. Gọi WorkManager.enqueue trong Composable body

Recomposition/recreate có thể enqueue lặp. Repository/coordinator phải quản lý enqueue theo dữ liệu outbox; unique work không thay idempotency command.

### 28.14. Mất ACK rồi tạo command ID mới mỗi retry

Có thể gửi thay đổi trùng hoặc dẫn tới xung đột không cần thiết. Outbox giữ ID/payload cho cùng command, backend hỗ trợ dedupe hoặc reconciliation.

### 28.15. Nhãn “Đã lưu” quá sớm

ViewModel cập nhật state khi bắt đầu save thay vì sau DB commit, khiến user rời màn và mất chữ nếu disk lỗi. Test error injection ở DAO và khẳng định không báo saved.

## 29. Ma trận kiểm thử mở lại sổ tay và trạng thái đồng bộ

Mỗi hàng là một **fixture độc lập** hoặc nêu rõ timeline; không áp trạng thái ACK của hàng này lên hàng khác. Trong nhóm chính, A/S12/N42 bắt đầu với local revision6, lastAcked revision5, C6 QUEUED và backend offline.

| Ca | Điều kiện / thao tác | Kết quả mong đợi |
|---:|---|---|
| 1 | Mở A/S12/N42 lần đầu khi dữ liệu đang load | UI Loading, không báo SYNCED từ giá trị mặc định |
| 2 | Room phát note rev6/C6 QUEUED | Body có “Ôn lại StateFlow”, badge PENDING |
| 3 | Editor có bản nháp đã lưu | LocalSave=SAVED_ON_DEVICE |
| 4 | Đang gõ buffer chưa commit | Không báo SAVED_ON_DEVICE cho phần chữ mới |
| 5 | Transaction save thành công | Note rev6 và C6 commit cùng lúc |
| 6 | Outbox insert fail trong transaction | Note không nửa vời chuyển rev6 |
| 7 | Lưu local disk full | UI FAILED, giữ buffer, có Retry/Copy |
| 8 | User rời màn sau local commit | Điều hướng không làm mất rev6/C6 |
| 9 | Mở lại cùng note bằng Navigation | Text và PENDING còn |
| 10 | Rời cả sổ tay rồi mở S12 lại | Card S12 vẫn có pending indicator |
| 11 | Từ S12 mở N42 | Editor đọc đúng body từ Room |
| 12 | Card S12 chỉ có N42 pending | “1 ghi chú chưa đồng bộ” |
| 13 | C6 và C7 cùng pending cho N42 | Không đếm thành 2 ghi chú pending |
| 14 | S12 có 2 note khác nhau pending | Pending count = 2 |
| 15 | B/S12/N42 có text khác | Không lộ text B trong A |
| 16 | B/S12 có outbox riêng | Không cộng pending của A vào card B |
| 17 | S12 và S13 cùng có noteID trong schema hỗ trợ | Không mở sai sổ tay |
| 18 | Route account A khi UI session B | Không render draft A |
| 19 | Account A logout khi editor mở | Protected graph đóng/ẩn nội dung A |
| 20 | A đăng nhập lại theo offline policy | Đúng draft và C6 pending từ Room |
| 21 | ViewModel screen-scoped bị clear | Reopen vẫn lấy Room body |
| 22 | ViewModel còn trong back stack | Test không dừng ở RAM-only |
| 23 | ActivityScenario.recreate() | UI vẫn đúng nhưng không tuyên bố process death |
| 24 | Xoay khi Room save pending | Không tạo duplicate C6 |
| 25 | Đổi dark mode/locale | Không reset badge thành SYNCED |
| 26 | Font scale lớn | Nhãn và editor không bị che/cắt |
| 27 | App process chết sau Room commit | Cold reopen còn rev6/C6 |
| 28 | App process chết trước Room commit | Không tự báo đã lưu phần chữ chưa commit |
| 29 | Force-stop rồi cold launch | Data file còn; phân biệt loại test |
| 30 | Reboot rồi user mở lại | Không tự gán server ACK |
| 31 | User clear app storage | Không kỳ vọng Room cũ vẫn tồn tại |
| 32 | Offline backend fake không ACK | PENDING ổn định sau reopen |
| 33 | Wi-Fi đang bật nhưng server timeout | Không coi network connected là SYNCED |
| 34 | Worker ENQUEUED | Badge vẫn pending |
| 35 | Worker RUNNING | Badge SENDING nếu command thực đang gửi |
| 36 | Worker SUCCEEDED nhưng C6 QUEUED | Badge vẫn pending |
| 37 | Worker RETRY sau IOException | Giữ body/outbox, không logout |
| 38 | Worker dừng vì WAITING_AUTH | Có nhãn auth, body local vẫn còn |
| 39 | Worker nhận 409/412 | CONFLICT, không tự overwrite local |
| 40 | Server ACK C6 hợp lệ, không có edit mới | Badge SYNCED, S12 pending count giảm |
| 41 | Server ACK C6 khi C7 còn QUEUED | Badge vẫn PENDING |
| 42 | ACK cũ đến sau khi note bị xóa | Không resurrect dữ liệu |
| 43 | ACK đảo thứ tự nếu backend cho song song | Guard không lùi ACK floor |
| 44 | Timeout sau server đã commit C6 | Retry cùng commandId, cần idempotency |
| 45 | Mất mạng rồi reconnect | Worker sync khi đủ điều kiện, không phụ thuộc màn còn mở |
| 46 | App chết sau Room commit nhưng trước enqueue | Bootstrap phát hiện outbox còn lại |
| 47 | Room có note nhưng outbox thiếu do bug giả lập | Test integrity phát hiện, không báo synced mù |
| 48 | Outbox C6 pending nhưng note bị filter khỏi S12 | Notebook summary/owner policy rõ |
| 49 | Pending delete/tombstone không có note row | Count theo outbox/tombstone, không mất indicator |
| 50 | User nhấn Back ngay trước debounce | Save-before-leave flush hoặc giữ màn báo lỗi |
| 51 | Save đang chạy, bấm Back hai lần | Không tạo duplicate navigation/save không kiểm soát |
| 52 | Autosave lỗi, user bấm Back | UI không nói saved, không mất buffer |
| 53 | Retry local save thành công | Chuyển SAVED_ON_DEVICE và còn PENDING |
| 54 | User sửa liên tục hai request save | Không đảo thứ tự khiến text cũ ghi đè |
| 55 | Sync update Room Flow khi user đang gõ | Không reset edit buffer chưa commit |
| 56 | Editor tạm thời unsubscribed | Outbox vẫn tồn tại; reopen Flow phát state |
| 57 | `WhileSubscribed` chưa có subscriber | UI test phải tạo collection đúng |
| 58 | StateFlow emit nhanh nhiều giá trị | Không assert sai mọi intermediate emission |
| 59 | TestTag editor/note khác trùng | Selector đủ riêng để không bấm nhầm |
| 60 | Node merge semantics | Chọn matcher/test tree phù hợp |
| 61 | TalkBack đọc trạng thái pending | Có text/stateDescription rõ |
| 62 | Chỉ icon vàng, không text semantics | Accessibility test phải fail |
| 63 | Rendering test Ready(PENDING) | Editor đúng text, đúng nhãn |
| 64 | Rendering test Ready(SYNCED) | Nhãn SYNCED đúng, độc lập fixture |
| 65 | Room integration account A/B | SQL không trả B khi query A |
| 66 | Test in-memory DB rồi đóng DB | Không coi là process persistence |
| 67 | Test file DB qua restart | Room bản nháp vẫn còn |
| 68 | Test Android runner tự kill process | Dùng external harness, không chờ cùng test method sống |
| 69 | Thông báo bị tắt | Draft và pending badge trong app vẫn hoạt động |
| 70 | Text dài/emoji/Markdown nhiều dòng | Không mất ký tự khi lưu/reopen |
| 71 | File đính kèm chưa upload | Trạng thái attachment pending theo chính sách |
| 72 | Account B mở sổ tay A bằng deep link | Không lộ A |
| 73 | WorkManager chạy dưới session B cho command A | Không dùng token B cho work A |
| 74 | Backend trả 403 cho A/N42 | Không đánh dấu SYNCED, không tự trộn account |
| 75 | User quyết định xóa bản nháp | Tombstone/undo/retention theo policy |
| 76 | App restart khi conflict chưa xử lý | UI vẫn hiển thị dữ liệu và conflict đúng |
| 77 | Đồng bộ mất ACK và retry nhiều lần | Không nhân đôi server command |
| 78 | CI test chạy nhiều lần | Không phụ thuộc Thread.sleep/Wi-Fi/timing ngẫu nhiên |
| 79 | Seed fixture trước Activity launch | Không có flash dữ liệu rỗng do setup sai |
| 80 | Cập nhật title sổ tay khi offline | Vẫn giữ notes/pending đúng owner |

### 29.1. Chia nhóm test theo khả năng chứng minh

| Nhóm | Các ca ví dụ | Công cụ |
|---|---|---|
| **Pure unit** | Derive SyncPhase, ACK guard, local save state | Kotlin/JUnit, coroutines-test |
| **Room/repository** | 5–7, 15–17, 40–49, 65–67 | Room integration |
| **Compose rendering** | 1–4, 59–64 | `createComposeRule` |
| **Compose navigation/integration** | 8–14, 18–26, 50–56 | `createAndroidComposeRule` + test DI |
| **Worker** | 34–46, 73–77 | WorkManager Testing + fake backend |
| **Device/cold process** | 27–31, 67–70 | UIAutomator/external orchestrator/QA devices |

Một dòng có thể cần **hơn một tầng kiểm chứng**. Ví dụ 9 “Reopen giữ draft” cần assertion UI và ít nhất một readback DB để tránh test pass bằng RAM. Không nhồi 80 trường hợp vào một test dài; phân nhóm để dễ xác định nguyên nhân fail.

### 29.2. Định nghĩa FAIL có tính quan sát

Test phải fail khi editor mất “- Ôn lại StateFlow”, nhãn chuyển “Đã đồng bộ” trước ACK, sổ tay S12 không còn pending indicator, Room revision/outbox không khớp, hoặc dữ liệu B xuất hiện trong A. Đừng chỉ kiểm test không crash.

### 29.3. Không dùng dữ liệu người dùng thật trong test

Tạo fixture A/S12/N42 giả định với body tiếng Việt ngắn; không lấy nội dung ghi chú thật vào log/screenshot test. Với screenshot artifacts và test report CI, áp chính sách bảo vệ thông tin phù hợp.

## 30. Bài thực hành: mở lại sổ tay offline và đối chiếu ba tầng

**Bối cảnh:** StudyNotes dùng Android Kotlin/Compose, ViewModel/StateFlow, Room và WorkManager. Người học A có sổ tay S12 và note N42. Ứng dụng được thiết kế **Save-before-leave**: khi rời editor, chữ đang nhập phải được commit vào Room thành công rồi mới điều hướng; nếu thất bại, editor vẫn mở và báo lỗi.

### Dữ liệu đầu vào

| Giá trị | Dữ kiện |
|---|---|
| `accountId` | `A`, session epoch21 |
| `notebookId` | `S12`, “Android nâng cao” |
| `noteId` | `N42` |
| Body ban đầu | “Kotlin Flow: ghi chú ban đầu” |
| Dòng người học thêm | “- Ôn lại StateFlow” |
| Body mong đợi sau save | Hai dòng, nối bằng newline |
| Local revision trước sửa | 5 |
| ACK revision trước sửa | 5 |
| Local revision sau sửa | 6 |
| Outbox sau sửa | C6 QUEUED |
| Server version đã biết | `"rev-15"` |
| Network | Offline theo fake backend |
| Account B | B/S12/N42 = “Không phải bản nháp của A” |

Các ca A–F dưới đây **độc lập**: reset Room, outbox, fake API, ViewModel và session trước mỗi ca. Chỉ trong cùng một ca, các mốc T0–Tn được tính liên tiếp.

### Ca A — Điều hướng ra và mở lại trong cùng process

~~~text
T0 App mở A/S12/N42, rev5 đã ACK.
T1 User nhập thêm "\n- Ôn lại StateFlow".
T2 Repository Room commit note rev6 và C6 QUEUED.
T3 UI hiển thị "Đã lưu trên thiết bị" và "Chưa đồng bộ".
T4 User quay lại danh sách sổ tay.
T5 Card S12 hiển thị có 1 ghi chú chưa đồng bộ.
T6 User mở S12 rồi N42.
Expected:
  TextField đúng body hai dòng.
  LocalSave=SAVED_ON_DEVICE.
  Sync=PENDING.
  Room rev6/ACK5 và C6 QUEUED.
~~~

### Ca B — Back ngay trước autosave

~~~text
T0 User nhập chữ mới; fake save còn pending.
T1 User bấm Back trước khi debounce hết.
Expected trước fake complete:
  Editor còn hiển thị text mới.
  Không hiển thị "Đã lưu" nếu transaction chưa commit.
T2 Fake save hoàn tất thành công.
Expected:
  Màn rời editor theo Save-before-leave.
  Khi mở lại, Room có text mới.
~~~

**Biến thể lỗi riêng:** fake save trả lỗi, editor ở lại, thông báo FAILED và có Retry/Copy; không được tuyên bố saved.

### Ca C — Tạo lại Activity và process

~~~text
T0 Seed Room rev6/C6 QUEUED, backend fake không ACK.
T1 Mở A/S12/N42.
T2 ActivityScenario.recreate().
Expected:
  Body và badge đúng; đồng thời Room readback đúng.
T3 Dùng external test harness tạo app process mới,
   không xóa DB file, vẫn offline.
T4 Cold launch lại tài khoản A, mở S12/N42.
Expected:
  Body và pending vẫn đúng.
~~~

Phân biệt rõ kết quả T2 (**Activity recreation**) và T3–T4 (**persistence qua process mới**). Không gọi T2 là “đã test process death”.

### Ca D — ACK đến muộn

~~~text
T0 Note rev6/ACK5, C6 đang gửi.
T1 User sửa tiếp, note rev7/C7 QUEUED.
T2 Fake server ACK C6.
Expected:
  C6 ACKNOWLEDGED.
  ACK floor lên tối đa 6.
  Note body revision7 còn.
  S12/N42 vẫn “Chưa đồng bộ”.
~~~

### Ca E — Chuyển tài khoản A sang B

~~~text
T0 Note A/S12/N42 có draft rev6 pending.
T1 User logout A, login B.
T2 Mở B/S12/N42.
Expected:
  Không hiển thị draft A.
  B/S12/N42 có body riêng.
  Không cộng C6 của A vào pending badge B.
T3 Nếu offline policy cho phép, login lại A.
Expected:
  A/S12/N42 vẫn có draft rev6/PENDING.
~~~

### Ca F — Nhận ACK hợp lệ và hoàn tất sync

~~~text
T0 Note rev6/ACK5, C6 QUEUED.
T1 Fake server ACK đúng C6/rev6, không có edit mới.
T2 Room transaction đánh dấu C6 ACK và ACK floor6.
Expected:
  Badge N42 thành “Đã đồng bộ”.
  Card S12 hết pending nếu không còn note khác pending.
  Body vẫn là bản có “Ôn lại StateFlow”.
~~~

### Phần A — Thiết kế mô hình

1. Giải thích vì sao `rememberSaveable` không thay Room persistence.
2. Viết `NoteEntity`, `OutboxEntity` và DAO query có account/notebook guard.
3. Nêu điều kiện kết luận localSave=SAVED_ON_DEVICE.
4. Nêu điều kiện sync=SYNCED; so sánh với WorkInfo.SUCCEEDED.
5. Thiết kế PendingNoteCount cho sổ tay khi nhiều revisions/commands cùng note.

### Phần B — Viết code/kiểm thử

1. Viết repository transaction để commit body và C6 nguyên tử.
2. Viết `DraftUiState` gồm hai trục save local và sync remote.
3. Viết Composable với `draft.editor`, `draft.localSave` và `draft.syncStatus`.
4. Viết Compose rendering test cho SAVED_ON_DEVICE + PENDING.
5. Viết interaction test rời màn và reopen, đợi **điều kiện commit** thay vì sleep.
6. Viết Room integration test khẳng định revision6, ACK5 và C6 QUEUED.
7. Viết test Back trước autosave deadline với fake save blocked.
8. Viết test ACK C6 khi local rev7 vẫn pending.
9. Viết test account A/B cùng notebook/note ID.
10. Lập một kế hoạch test process death với database file và external harness.

### Phần C — Phân tích kết quả

Nếu Compose rendering test pass nhưng cold launch fail, lỗi nằm ở đâu? Nếu Room test pass nhưng card S12 không báo pending, cần kiểm tầng nào? Nếu Worker báo SUCCEEDED nhưng UI vẫn PENDING, điều đó có chắc là bug không? Nếu người học rời màn trước commit, ứng dụng có quyền nói “Đã lưu” hay không?

### Hướng tự đối chiếu

| Ca | Kết quả đúng |
|---|---|
| A | Rev6/C6 bền, reopen có body hai dòng và pending ở card + editor |
| B | Back không bỏ mất buffer trước commit; lỗi save không báo saved |
| C | Activity recreation và process mới là hai tầng; Room file phục hồi |
| D | ACK6 không làm rev7 trở thành synced |
| E | B không thấy nội dung/command A; login lại A thấy draft nếu policy cho phép |
| F | Sau ACK rev6 hợp lệ, không còn pending thì badge thành SYNCED |

**Tiêu chí đạt:** bài test phải chứng minh đồng thời **UI đúng**, **Room có dữ liệu bền** và **không có server ACK sai phiên bản**. Nếu chỉ một trong ba đạt, chưa thể kết luận bản nháp và trạng thái chưa đồng bộ được bảo toàn khi mở lại.

## 31. Checklist kiểm thử trước khi chấp nhận

- [ ] Có fixture A/S12/N42 với body, localRevision và ACK revision rõ.
- [ ] Có B/S12/N42 nội dung khác để phát hiện lộ dữ liệu.
- [ ] Test định nghĩa “mở lại” là navigation, Activity recreation hay process restart.
- [ ] Không suy process death từ `ActivityScenario.recreate()`.
- [ ] Có database file test cho persistence qua process mới.
- [ ] Không xóa Room/test app data giữa hai pha persistence.
- [ ] UI phân biệt chưa lưu trong RAM, đang lưu, đã lưu local.
- [ ] UI phân biệt pending, sending, waiting auth, conflict, synced.
- [ ] Nhãn “Đã lưu trên thiết bị” chỉ hiện sau Room commit.
- [ ] Note và outbox được ghi trong một transaction.
- [ ] Có cơ chế schedule lại pending outbox sau crash trước enqueue.
- [ ] Có test Back ngay trước autosave deadline.
- [ ] Có test lỗi save local và đường Retry/Copy.
- [ ] Không mất text khi Activity recreation trong policy được hỗ trợ.
- [ ] Không dùng `rememberSaveable` thay database bền.
- [ ] ViewModel mới đọc note Room thay vì một biến saved grant/status cũ.
- [ ] Room query có account/notebook/note validation.
- [ ] Test giao diện ở cả card sổ tay, danh sách note và editor.
- [ ] Notebook count là **số note**, không phải số command.
- [ ] Pending delete/tombstone được tính theo policy.
- [ ] Compose UI có tags/semantics ổn định và nhãn có thể tiếp cận.
- [ ] Không phụ thuộc tọa độ nút, sleep ngẫu nhiên hoặc Wi-Fi thật.
- [ ] Test network offline qua fake API và không có server ACK.
- [ ] Không mặc định `WorkInfo.SUCCEEDED` nghĩa là đã sync.
- [ ] Có test worker retry, lost ACK và stable commandId.
- [ ] Có test ACK revision cũ khi local revision mới hơn.
- [ ] Có test conflict và WAITING_AUTH không làm mất bản nháp.
- [ ] Có test logout/đổi tài khoản không lộ dữ liệu cũ.
- [ ] Có test font scale, locale, accessibility và màn hình nhỏ.
- [ ] Có test process mới với test orchestrator/harness đúng.
- [ ] Không dùng dữ liệu người dùng thật trong logs/screenshot test.
- [ ] Đọc lại Room sau UI test để tránh pass chỉ vì state RAM.
- [ ] Test PASS chỉ khi đúng body **và** đúng trạng thái pending tại các mốc.
- [ ] Các fixture độc lập, không cộng dồn ACK/các biến thể khác nhau.

## 32. Tài liệu tham khảo chính thức

- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): `createComposeRule`, finders, actions và assertions.
- [Android Developers — Compose semantics](https://developer.android.com/develop/ui/compose/semantics): test tags, accessibility và semantics tree.
- [Android Developers — Synchronize your tests](https://developer.android.com/develop/ui/compose/testing/synchronization): đợi UI rảnh và kiểm điều kiện bất đồng bộ.
- [Android Developers — Android UI Automator](https://developer.android.com/training/testing/other-components/ui-automator): tương tác ngoài app và system UI.
- [AndroidX Test — ActivityScenario](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario): Activity lifecycle/recreation trong test.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): ViewModel, `SavedStateHandle` và saved state.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): ViewModel scope và cấu hình.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): entity, DAO, Flow và transaction.
- [Android Developers — Test a Room database](https://developer.android.com/training/data-storage/room/testing-db): integration test DB.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật local và đồng bộ.
- [Android Developers — UI state production](https://developer.android.com/topic/architecture/ui-layer/state-production): UI state từ repository/Flow.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): hot state và conflation.
- [Android Developers — Test coroutines](https://developer.android.com/kotlin/coroutines/test): TestScheduler/virtual time.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền vững, constraints và retry.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): kiểm worker/constraints.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): route IDs, back stack và lifecycle.
- [Android Developers — Lifecycle in Compose](https://developer.android.com/develop/ui/compose/lifecycle): lifecycle-aware collection.
- [Android Developers — Testing your app](https://developer.android.com/training/testing/fundamentals): phân tầng unit/integration/device test.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): ranh giới UI/data layer và nguồn sự thật.

**Ghi nhớ:** **mở lại sổ tay mà vẫn có bản nháp** phải được chứng minh bằng nội dung đã commit trong **Room**, không chỉ bằng ViewModel hoặc `rememberSaveable`. **Trạng thái chưa đồng bộ** phải được suy từ local revision, command outbox và **ACK đúng phiên bản**, không chỉ từ WorkManager đã chạy. Kiểm tra cả **card sổ tay, danh sách ghi chú và editor**, thử rời màn ngay trước autosave, xác minh qua Activity recreation và process mới, đồng thời bảo vệ owner A/B. Khi UI tiếp tục hiển thị đúng nội dung và đúng trạng thái PENDING sau mọi đường mở lại được hỗ trợ, người học mới có thể tin rằng bản nháp offline của mình không bị mất hoặc được báo đồng bộ sai.



