# Chuyển sang B khi A đang lưu ghi chú và còn tác vụ đồng bộ trong hàng đợi

## Mục tiêu học tập và bối cảnh capstone

Trong ứng dụng **Notes**, người dùng A vừa bấm **Lưu** một ghi chú khi mất mạng. Room đang ghi nội dung và một operation vào hàng đợi đồng bộ; WorkManager có thể đang chờ mạng, đang retry hoặc đã gửi một request lên server. Đúng lúc ấy, người dùng chọn **Chuyển sang tài khoản B**. Nếu ứng dụng chỉ thay một biến currentUserId rồi chuyển màn, nhiều lỗi khó thấy có thể xảy ra: ghi chú của A rơi vào danh sách B, outbox A được gửi bằng token B, response từ server A ghi nhầm trạng thái của B, hoặc việc hủy Worker làm mất thay đổi chưa đồng bộ.

Bài thuộc chương **Hoàn thiện sổ tay** của dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**, với đề bài trực tiếp **“Chuyển sang B khi A đang lưu ghi chú và còn tác vụ đồng bộ trong hàng đợi”**. Ứng dụng minh họa xây bằng **Kotlin + Jetpack Compose**, dùng **ViewModel + StateFlow**, **Room** để lưu dữ liệu local/offline-first, **WorkManager** để đồng bộ nền, kiểm thử trên thiết bị, theo dõi hiệu năng và chuẩn bị phát hành Google Play.

Sau bài, người học có thể:

1. Chỉ rõ **trạng thái tại thời điểm chuyển tài khoản**: Save được nhận, Room transaction, outbox Pending, Worker đang chạy, server ACK đang về.
2. Viết **bất biến bảo mật**: mọi note, attachment, operation, token, response và UI state phải thuộc **đúng account/workspace**.
3. Thiết kế **hàng rào lưu local (local-save barrier)** trước khi chuyển từ A sang B; không buộc UI chờ mạng.
4. Phân biệt **cancel/pause Worker**, **giữ outbox A**, **logout và xóa dữ liệu local**, những việc có hậu quả khác nhau.
5. Dùng **immutable request context**, **session generation**, token đúng account và guard tại commit để loại kết quả về muộn.
6. Thiết kế **Room entity/DAO/transaction** với điều kiện accountId + workspaceId + noteId, không chỉ noteId.
7. Dùng **WorkManager unique work và operation idempotency** mà không nhầm tên công việc với ranh giới bảo mật.
8. Xử lý các race như switch lúc Room đang commit, Worker vừa gửi HTTP, response ACK tới sau switch, process death và đăng nhập lại A.
9. Xây **Compose/ViewModel state machine** hiển thị trung thực “Đang lưu A”, “Chuyển tài khoản”, “Chờ đồng bộ A”, không hiển thị dữ liệu A trong B.
10. Tách bài kiểm thử **unit, Room integration, WorkManager/backend, UI, instrumented/device** và đánh giá sự cố dữ liệu.
11. Giải **48 ca độc lập** cùng **30 câu thực hành có đáp án**, hoàn thành checklist nghiệm thu capstone.

> **Giả định và giới hạn:** Bài dùng hai tài khoản thử nghiệm **A/B**, hai workspace riêng **WA/WB**, và cả hai có thể cùng chứa một note có ID văn bản **note-42**. Đây là **hai bản ghi khác nhau vì owner khác nhau**. A đang ở sessionGeneration=7, sau khi đổi B nhận generation=8. Ghi chú đang lưu của A là bản nháp có chỉnh sửa; WorkManager có một hoặc nhiều operation của A chưa ACK. Backend có xác thực và idempotency theo account; tất cả dữ liệu thử đều giả. **SPECIAL_NOTE rỗng**, không có PRACTICE_CONTEXT được giao. Code trong bài là các mảnh minh họa kết nối được bằng lớp/DAO thích hợp; không tuyên bố đã chạy Gradle, kết nối server hay test trên thiết bị.

## 1. Lập hợp đồng hành vi trước khi xử lý coroutine

Người dùng làm hai hành động liên tiếp:

1. **A bấm Lưu** một ghi chú.
2. **A yêu cầu chuyển sang B** trước khi việc lưu và đồng bộ hoàn tất.

Để giải được, phải phân biệt **lưu vào thiết bị** với **đồng bộ lên server**. Chúng không đồng nghĩa và có tốc độ/điều kiện khác nhau.

**Chính sách của capstone (Policy P):**

- Một lần **Save được chấp nhận cho A** phải được xử lý dưới identity A. Trước khi hiển thị nội dung riêng của B, ứng dụng đợi **kết quả ghi Room local của A**. Nếu ghi thành công, A có note mới và outbox Pending; nếu ghi thất bại, **không âm thầm chuyển** khiến draft biến mất—hiển thị lỗi và cho retry/cancel switch hoặc có lựa chọn bỏ nháp rõ ràng.
- Sau khi A đã **SavedLocal**, có thể kích hoạt B **mà không đợi server ACK**. Outbox A vẫn thuộc A.
- Việc đổi tài khoản phát tín hiệu **dừng/không khởi chạy thêm công việc network A** theo chính sách đăng xuất và thu hồi quyền. Hủy WorkManager là **best effort**, không đảo ngược một HTTP request đã tới server.
- Mọi tiến trình/response còn sống của A **chỉ được phép áp dụng vào state A nếu còn quyền phù hợp**, không bao giờ biến thành hành động của B. Nếu không thể cập nhật A an toàn tại thời điểm logout, lưu trạng thái **chưa xác minh ACK** và đối soát khi A đăng nhập lại bằng operation ID ổn định.
- **B chỉ thấy ghi chú, outbox, attachment, error và trạng thái sync của B**. Một callback stale từ A không được mở snackbar/điều hướng trong màn B.
- Nếu chính sách sản phẩm buộc **xóa dữ liệu A trên thiết bị khi logout**, phải có luồng giải quyết dữ liệu A chưa đồng bộ; **không được vừa xóa outbox vừa hứa “sẽ tự đồng bộ sau”**.

Một phương án khác có thể cho Save A chạy tiếp song song sau khi B xuất hiện, nhưng phải chứng minh isolation, độ bền và vòng đời riêng. Bài này chọn **hàng rào lưu local** vì dễ diễn đạt với người dùng và dễ test, không phải vì Android bắt buộc mọi ứng dụng dùng chính sách này.

## 2. Vẽ timeline của một lần chuyển tài khoản

Định nghĩa ban đầu:

| Giá trị | Trước chuyển | Sau chuyển hợp lệ |
|---|---|---|
| activeAccount | A | B |
| sessionGeneration | 7 | 8 |
| activeWorkspace | WA | WB |
| note được chỉnh sửa | (A, WA, note-42) | (B, WB, note-42) hoặc note khác |
| Room Save A | Đang chạy | Đã commit A hoặc có lỗi được xử lý |
| outbox A | Pending/Running | Vẫn của A, không thành B |
| token network | Token A chỉ dành request A | Token B chỉ dành request B |
| UI data source | Flow/DAO scope A | Flow/DAO scope B |
| response A về muộn | Có thể xảy ra | Không tác động state B |

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Compose/VM
    participant G as SessionCoordinator
    participant DB as Room
    participant W as WorkManager A
    participant S as Backend
    U->>UI: A bấm Lưu note-42
    UI->>G: Save(ctx=A, WA, gen=7)
    G->>DB: transaction note A + outbox A
    U->>UI: Yêu cầu chuyển sang B
    UI->>G: Switch(B), chờ local-save barrier
    DB-->>G: COMMIT A / SavedLocal
    G->>G: Khóa lệnh A mới, tăng epoch
    G->>W: Request stop/pause work A (best effort)
    G-->>UI: Activate B, gen=8
    UI->>DB: Subscribe notes WHERE owner=B, WB
    Note over W,S: Request A có thể đã gửi trước khi stop
    W->>S: A operationId có thể tới server
    S-->>W: ACK A hoặc lỗi
    W->>DB: Chỉ xử lý dưới account A, hoặc để pending đối soát
    Note over UI,DB: B không thấy dữ liệu hoặc ACK A
~~~

**Góc quan trọng:** Người dùng chờ **một giao dịch Room local**, không chờ mạng/WorkManager. Nếu chưa lưu được A, ứng dụng phải nói rõ và giữ draft hoặc cho người dùng lựa chọn có chủ đích; một biểu tượng loading ngắn không thể thay việc chứng minh ghi thành công.

### Một lần chuyển có nhiều mốc tuyến tính hóa

- **Save accepted:** một lệnh lưu được đưa vào hàng điều phối của A; chưa có nghĩa đã bền trên đĩa.
- **Local save committed:** note + outbox của A cùng được Room xác nhận.
- **Session activated B:** UI quyền truy cập/Flow chuyển B và epoch tăng.
- **Network A stopped/resolved:** có thể đến *sau* B activated vì hủy work không đồng bộ ngay lập tức.
- **ACK persisted:** chỉ sau response server phù hợp, được đánh dấu cho đúng operation owner hoặc chờ đối soát.

Không đổi chỗ các mốc rồi vẫn gắn nhãn “SavedLocal”/“Synced” như cũ.

## 3. Hai loại bất biến: ownership và thứ tự

### Ownership: đối tượng nào cũng phải có owner

Một key ghi chú chỉ có noteId là **không đủ** nếu có nhiều tài khoản; dùng composite identity:

~~~text
NoteKey = (accountId, workspaceId, noteId)
AttachmentKey = (accountId, workspaceId, noteId, attachmentId)
OutboxKey = (accountId, operationId)
WorkerContext = (accountId, sessionGeneration, operationId)
ResponseContext = (accountId, operationId, requestAttemptId)
UiContext = (accountId, workspaceId, sessionGeneration)
~~~

Bất biến kiểm bằng mọi đường code:

1. Không truy vấn note chỉ bằng noteId không kèm owner.
2. Không tạo outbox của A khi lưu note B (và ngược lại).
3. Một Worker A không được lấy token B dù B đang active.
4. ACK của operation A chỉ được update operation A có server identity phù hợp.
5. StateFlow của editor B không render note/draft/snackbar A.
6. Dữ liệu A không xuất hiện trong search, thumbnail cache hoặc notification của B.
7. Nếu xóa local data A, chính sách phải xử lý pending/outbox A minh bạch.

### Thứ tự: “Save trước Switch” cần một điểm chấp nhận rõ

Không thể suy thứ tự hành động người dùng chỉ từ thứ tự mà các coroutine **bắt đầu thực thi**. Hai lần gọi viewModelScope.launch liên tiếp có thể không bảo đảm toàn bộ phần thân cùng chạy theo thứ tự nếu có dispatcher/suspension. Dùng **một hàng lệnh tuần tự, actor hoặc coordinator có giao thức accepted-command rõ**, và đừng coi Mutex một mình là hàng FIFO theo click nếu command chưa đi vào critical section.

Ở capstone này:

- UI ghi nhận **Save của A** vào command queue theo thứ tự sự kiện.
- Khi nhận **Switch B**, queue đặt một **barrier** sau các Save A đã nhận trước đó.
- Không nhận thêm Save A mới sau khi Switch đã được chấp nhận, trừ khi người dùng hủy chuyển.
- Switch hoàn tất **sau khi mọi local Save trước barrier được commit hoặc trả lỗi**.
- Network Worker không thuộc local-save barrier.

Một command queue **chỉ lưu trong bộ nhớ** vẫn có thể mất lệnh nếu process chết trước Room commit. Vì vậy **không hiển thị “Đã lưu” trước giao dịch thành công**; nếu app đòi autosave khi process death ngay sau tap, cần chiến lược draft journaling/persistence bổ sung.

## 4. Trạng thái UI: không báo “đã đồng bộ” khi chỉ lưu local

Có thể xây UI state:

~~~kotlin
sealed interface EditorStatus {
    data object Ready : EditorStatus
    data object SavingLocally : EditorStatus
    data object SavedLocallyPendingSync : EditorStatus
    data object Synced : EditorStatus
    data class SaveFailed(val message: String) : EditorStatus
}

sealed interface AccountSwitchStatus {
    data object Idle : AccountSwitchStatus
    data class SavingPreviousAccount(
        val displayLabel: String
    ) : AccountSwitchStatus
    data object ActivatingNextAccount : AccountSwitchStatus
    data class NeedsDecision(
        val reason: String
    ) : AccountSwitchStatus
}
~~~

Những kiểu trên chỉ là **domain/UI model**, không phải một API Android có sẵn. Nếu dùng tên người hiển thị trong thông báo “Đang lưu A”, cần cân nhắc privacy trên lock screen/log; trong app đã xác thực có thể hiển thị tên tài khoản nếu phù hợp.

Các thông điệp nên nhất quán:

| Sự kiện | UI hợp lệ |
|---|---|
| A bấm Save, chưa có Room commit | “Đang lưu trên thiết bị…” |
| A yêu cầu switch, Save vẫn chạy | “Đang hoàn tất lưu thay đổi của A…” |
| Room A commit và outbox pending | “Đã lưu trên thiết bị; chờ đồng bộ” |
| Chuyển B hoàn tất | Chỉ render notes + sync của B |
| Worker A trả 429 sau switch | Không hiện snackbar “A sync lỗi” trên màn B |
| A đăng nhập lại | Khôi phục scope A, cho xem pending/retry |
| Room Save A lỗi | Cho retry/giữ draft, không gán “Đã lưu” |
| Server ACK A được xử lý an toàn | Trạng thái operation A chuyển ACK, không thay B |

**Không đưa toàn bộ trạng thái sync vào một global Boolean** như isSynced. Cùng một thiết bị có thể có A.Pending=3 và B.Pending=0; B có thể “Đã đồng bộ” trong khi A vẫn chờ, đó không mâu thuẫn nếu nhãn luôn gắn account.

## 5. Chọn chính sách logout/dữ liệu trước khi lập WorkManager

Đổi “tài khoản đang hiển thị” và “đăng xuất thu hồi local credential” có mức tác động khác nhau:

| Phương án | Dữ liệu A | Token A | Outbox A | Khi B active |
|---|---|---|---|---|
| **Switch profile, A vẫn đăng nhập** | Vẫn lưu, bảo vệ theo A | Credential A có thể hợp lệ | Có thể sync A nếu cho phép theo chính sách | UI B không thấy A |
| **Logout A, giữ offline vault A** | Giữ nhưng khóa/không được truy cập bởi B | Credential A bị xóa/revoke | Giữ Pending, tạm dừng đến A login | UI B không thấy A |
| **Logout A và xóa local A** | Xóa theo policy | Revoke/xóa | **Không thể hứa tiếp tục gửi** nếu đã xóa | Cần cảnh báo chưa sync |
| **Switch và chờ mọi server ACK** | Được giữ | Có thể phải còn token A | Chờ queue rỗng | Không phù hợp offline lâu dài |

**Bài chọn:** hoàn tất local Save A, **giữ outbox và file A dưới scope A**, đóng quyền dùng A khi chuyển B, tạm dừng network A nếu logout/revoke; khi A đăng nhập lại với credential phù hợp, resume/reconcile. Trường hợp app hỗ trợ nhiều account cùng đăng nhập, có thể vẫn sync A ở background nhưng phải bảo đảm token A riêng và chính sách người dùng cho phép; không đánh đồng mô hình đó với logout A.

Nếu chính sách bảo mật yêu cầu **clear A data on logout**, UI phải nói rõ có operation chưa ACK. Có thể cung cấp lựa chọn **đồng bộ trước khi đăng xuất (cần mạng), hủy switch, hoặc bỏ bản chưa đồng bộ sau xác nhận**. Không âm thầm xóa outbox rồi ghi “Sẽ gửi sau”.

## 6. Ranh giới bảo mật: ba lớp thay vì một check ở UI

~~~mermaid
flowchart LR
    UI["Compose: chỉ hiển thị account active"] --> R["Room: mọi query/write owner-scoped"]
    R --> W["Worker: immutable account + token đúng account"]
    W --> API["Backend: xác thực token và quyền resource"]
    API --> ACK["ACK: chỉ đúng account + operationId"]
~~~

- **UI guard** chặn hiển thị nhầm, không thay authorization.
- **Repository/Room guard** bảo vệ dữ liệu local khỏi stale callbacks và truy vấn thiếu WHERE.
- **Backend authorization** phải từ chối yêu cầu token B thao tác resource A, dù app gửi sai accountId.
- **Operation idempotency** chống apply trùng khi timeout/retry.
- **Session generation** giúp nhận ra callback đã lỗi thời, **không thay owner key** và không là cơ chế xác thực server.
- **Cancel WorkManager** giúp giảm xử lý sau logout nhưng **không thể là lớp bảo mật duy nhất**.

Dù màn B không còn collector A, một callback của A vẫn có thể ghi DB B nếu repository dùng “active account” động. Vì vậy **scope identity phải mang xuyên request và được kiểm tại commit**, không đọc một global currentUserId vào phút cuối.

## 7. Đường đi dữ liệu và mô hình một nguồn chân lý

~~~text
Compose NotesEditor(A, WA, note-42)
   |
   | immutable SaveRequest(ctx=A, WA, gen=7, revision=...)
   v
SessionCoordinator / command queue
   |
   | local Save barrier
   v
NoteRepository.saveA()
   |
   | Room transaction: Note(A) + Outbox(A)
   v
Room Flow WHERE account=A and workspace=WA
   |
   | SavedLocally / PendingSync
   +-------------------------------------------+
                                               |
SyncScheduler -> WorkManager unique scope A    |
   |                                           |
   | pending / retry                           |
   v                                           |
Backend A auth + idempotency                   |
   |                                           |
   +---- ACK A / conflict / 401 ---------------+
         |
         v
Room update WHERE account=A AND operationId=id
   |
   v
A-only sync state (B UI never subscribes to it)
~~~

**Nguồn chân lý cho ghi chú local** là Room; **nguồn chân lý việc server đã apply operation** cần ACK/receipt từ backend theo contract. StateFlow chỉ là phép chiếu của nguồn dữ liệu, không tự quyết định thành công chỉ vì một coroutine hoàn thành.

Không giữ danh sách note của A trong global mutable singleton rồi lọc ngoài UI sau khi switch; B có thể nhìn thấy một frame dữ liệu A trước khi filter kịp chạy. Tách repository subscriptions theo **account key**, clear/cancel collectors cũ và áp guard khi phát UI state.

## 8. Room schema: account là một phần khóa, không phải filter tùy chọn

Để truy vấn không lẫn note-42 của A với note-42 của B, khóa chính phải mang ownership rõ ràng. Schema minh họa:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "workspaceId", "noteId"],
    indices = [Index(value = ["accountId", "workspaceId"])]
)
data class NoteEntity(
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val content: String,
    val localRevision: Long,
    val serverRevision: Long,
    val syncState: String
)

@Entity(
    tableName = "outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(value = ["accountId", "workspaceId", "status"])
    ]
)
data class OutboxEntity(
    val accountId: String,
    val workspaceId: String,
    val operationId: String,
    val noteId: String,
    val kind: String,
    val baseServerRevision: Long,
    val payloadSnapshot: String,
    val status: String,
    val createdAtMillis: Long
)
~~~

Đây là **mô hình dữ liệu học tập**; production cần migration, index/foreign key phù hợp, trạng thái tombstone/conflict, bảo vệ storage và transaction tests. Không lưu token trong outbox, không log payloadSnapshot vì có nội dung ghi chú. **operationId phải giữ nguyên qua retries**, không tạo mới mỗi lần Worker chạy.

Ý nghĩa các cột:

- **accountId/workspaceId/noteId:** nhận diện note và ranh giới quyền.
- **localRevision:** chống hai local Save ghi đè nhau ngoài dự kiến.
- **serverRevision:** revision nguồn để dùng optimistic concurrency với backend; không thay localRevision.
- **operationId:** idempotency key của lần Save đã commit.
- **payloadSnapshot:** bản chụp dữ liệu của chính Save đó, không bị thay bằng edit mới.
- **status:** Pending/InFlight/Acked/Conflict theo state machine.
- **createdAtMillis:** thứ tự xử lý, không thể thay điều kiện quyền.

Một hàng outbox tham chiếu note cần cùng account/workspace; có thể dùng foreign key composite hoặc kiểm ràng buộc trong repository. Không tạo outbox A trỏ note B dù cùng noteId.

## 9. DAO luôn truy vấn theo immutable identity

~~~kotlin
@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "AND noteId = :noteId LIMIT 1"
    )
    suspend fun get(
        accountId: String,
        workspaceId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "ORDER BY localRevision DESC"
    )
    fun observeAccountNotes(
        accountId: String,
        workspaceId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "UPDATE notes SET content = :content, " +
            "localRevision = localRevision + 1, " +
            "syncState = 'PENDING' " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "AND noteId = :noteId " +
            "AND localRevision = :expectedRevision"
    )
    suspend fun updateIfRevision(
        accountId: String,
        workspaceId: String,
        noteId: String,
        content: String,
        expectedRevision: Long
    ): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(item: OutboxEntity)

    @Query(
        "SELECT * FROM outbox " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "AND status IN ('PENDING', 'RETRY') " +
            "ORDER BY createdAtMillis, operationId " +
            "LIMIT :limit"
    )
    suspend fun nextPending(
        accountId: String,
        workspaceId: String,
        limit: Int
    ): List<OutboxEntity>

    @Query(
        "UPDATE outbox SET status = 'ACKED' " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "AND operationId = :operationId " +
            "AND status IN ('PENDING', 'RETRY', 'IN_FLIGHT')"
    )
    suspend fun markAcknowledged(
        accountId: String,
        workspaceId: String,
        operationId: String
    ): Int
}
~~~

Các imports Room/Flow và hàm claim/lease/recovery khác được lược bớt để nhấn mạnh điều kiện **owner ở mọi DAO method**. Với Paging, FTS, JOIN attachment và query count, cũng phải giữ owner ở từng bước. Thứ tự ORDER BY localRevision chỉ phục vụ minh họa; app thực cần updatedAt cho thứ tự ghi chú mong muốn.

**Không dùng dao.get(noteId) không có account scope** rồi mới lọc ngoài UI: B có thể đọc note A hoặc ghi vào cùng ID. Một điều kiện WHERE accountId trong danh sách là chưa đủ nếu callback update/ACK lại thiếu nó.

## 10. Save A là một Room transaction: note và outbox cùng thành công

Một Save cục bộ đã nhận phải mang **identity snapshot**, không tự đọc currentAccountId tại thời điểm coroutine hoàn tất:

~~~kotlin
data class AccountScope(
    val accountId: String,
    val workspaceId: String,
    val sessionGeneration: Long
)

data class SaveNoteCommand(
    val context: AccountScope,
    val noteId: String,
    val contentSnapshot: String,
    val operationId: String,
    val requestedAtMillis: Long
)

sealed interface LocalSaveResult {
    data object SavedLocally : LocalSaveResult
    data object StaleLocalRevision : LocalSaveResult
    data object NoteNotFound : LocalSaveResult
}
~~~

Repository:

~~~kotlin
class NoteRepository(
    private val db: NotesDatabase,
    private val notes: NoteDao,
    private val outbox: OutboxDao
) {
    suspend fun saveLocal(
        command: SaveNoteCommand
    ): LocalSaveResult = db.withTransaction {
        val ctx = command.context

        val note = notes.get(
            ctx.accountId,
            ctx.workspaceId,
            command.noteId
        ) ?: return@withTransaction LocalSaveResult.NoteNotFound

        val rows = notes.updateIfRevision(
            accountId = ctx.accountId,
            workspaceId = ctx.workspaceId,
            noteId = command.noteId,
            content = command.contentSnapshot,
            expectedRevision = note.localRevision
        )

        if (rows != 1) {
            return@withTransaction LocalSaveResult.StaleLocalRevision
        }

        outbox.insert(
            OutboxEntity(
                accountId = ctx.accountId,
                workspaceId = ctx.workspaceId,
                operationId = command.operationId,
                noteId = command.noteId,
                kind = "UPDATE",
                baseServerRevision = note.serverRevision,
                payloadSnapshot = command.contentSnapshot,
                status = "PENDING",
                createdAtMillis = command.requestedAtMillis
            )
        )

        LocalSaveResult.SavedLocally
    }
}
~~~

**Giới hạn code:** NotesDatabase là RoomDatabase của app và cần phương thức DAO/DI tương ứng. Đoạn Save giả định note **đã tồn tại**; Create mới cần một nhánh insert với cùng owner/outbox atomic. Nếu insert outbox ném exception, Room transaction rollback cả UPDATE note; ViewModel không được báo SavedLocal.

### Local revision và các lần Save song song

Nếu hai Save đọc localRevision=4 rồi cùng thử ghi, câu UPDATE chỉ cho lần phù hợp đạt rows=1; lần khác trả 0. Không được chèn outbox cho payload **chưa** được lưu hoặc tự gắn status SavedLocal. Giải quyết việc sửa chồng nhau là chính sách nghiệp vụ, không được ghi đè âm thầm.

### File đính kèm không nằm trong Room transaction

Nếu Save A có ảnh copy từ Photo Picker, filesystem và SQLite không có chung transaction. Cần nhập file vào **storage riêng theo account**, dọn orphan khi crash và chỉ commit attachment metadata/outbox khi file hợp lệ. Đổi sang B giữa lúc copy ảnh phải có **barrier tương ứng** hoặc cancellation/recovery theo chính sách; không để thumbnail A hiển thị trong UI B.

## 11. Hàng rào lệnh: Save trước Switch theo thời điểm tiếp nhận

Hai lời gọi viewModelScope.launch riêng rẽ không đủ để khẳng định thứ tự Save rồi Switch chỉ vì người dùng bấm theo thứ tự đó. Cần định nghĩa điểm **Save accepted** trong một command gateway, rồi đặt **Switch command** ở sau. Có thể dùng actor/Channel với **một consumer**:

~~~kotlin
sealed interface SessionCommand {
    data class Save(
        val request: SaveNoteCommand,
        val reply: CompletableDeferred<LocalSaveResult>
    ) : SessionCommand

    data class SwitchTo(
        val targetAccountId: String,
        val reply: CompletableDeferred<SwitchOutcome>
    ) : SessionCommand
}

sealed interface SwitchOutcome {
    data object Switched : SwitchOutcome
    data object BlockedByUnsavedDraft : SwitchOutcome
    data object TargetAccountUnavailable : SwitchOutcome
}

class SessionCommandGate(
    appScope: CoroutineScope,
    private val session: SessionStore,
    private val repository: NoteRepository,
    private val scheduler: SyncScheduler
) {
    private val commands =
        Channel<SessionCommand>(capacity = 64)

    private var unresolvedSaveFailure = false

    init {
        appScope.launch {
            for (command in commands) {
                when (command) {
                    is SessionCommand.Save ->
                        executeSave(command)
                    is SessionCommand.SwitchTo ->
                        executeSwitch(command)
                }
            }
        }
    }

    fun acceptSave(
        request: SaveNoteCommand
    ): Deferred<LocalSaveResult>? {
        val reply = CompletableDeferred<LocalSaveResult>()
        val sent = commands.trySend(
            SessionCommand.Save(request, reply)
        )
        return if (sent.isSuccess) reply else null
    }

    fun requestSwitch(
        accountId: String
    ): Deferred<SwitchOutcome>? {
        val reply = CompletableDeferred<SwitchOutcome>()
        val sent = commands.trySend(
            SessionCommand.SwitchTo(accountId, reply)
        )
        return if (sent.isSuccess) reply else null
    }

    private suspend fun executeSave(
        command: SessionCommand.Save
    ) {
        val active = session.currentScope()

        if (active != command.request.context) {
            unresolvedSaveFailure = true
            command.reply.completeExceptionally(
                IllegalStateException("Stale account context")
            )
            return
        }

        try {
            val outcome = repository.saveLocal(command.request)
            unresolvedSaveFailure =
                outcome != LocalSaveResult.SavedLocally
            command.reply.complete(outcome)
        } catch (cancel: CancellationException) {
            command.reply.cancel(cancel)
            throw cancel
        } catch (failure: Exception) {
            unresolvedSaveFailure = true
            command.reply.completeExceptionally(failure)
        }
    }

    private suspend fun executeSwitch(
        command: SessionCommand.SwitchTo
    ) {
        if (unresolvedSaveFailure) {
            command.reply.complete(
                SwitchOutcome.BlockedByUnsavedDraft
            )
            return
        }

        val old = session.currentScope()
        val next = session.scopeForAuthenticatedAccount(
            command.targetAccountId
        )

        if (next == null) {
            command.reply.complete(
                SwitchOutcome.TargetAccountUnavailable
            )
            return
        }

        scheduler.requestPauseForAccount(old.accountId)
        session.activate(next)
        command.reply.complete(SwitchOutcome.Switched)
    }
}
~~~

**Đoạn code là skeleton giải thích luồng lệnh**, không phải framework quản lý session hoàn chỉnh. SessionStore, SyncScheduler và NotesDatabase cần implementation/DI, kiểm exceptions, process death, generation và xử lý quyết định từ người dùng. Trạng thái unresolvedSaveFailure đơn giản chỉ minh họa chặn switch; bản production cần ràng buộc **request ID, bản nháp chưa lưu và retry thành công** để không khóa nhầm tài khoản khác.

### Những bổ sung bắt buộc khi đưa vào sản phẩm

1. **Submit theo thứ tự ở cùng điểm nhận UI:** gọi acceptSave trước requestSwitch **đồng bộ khi nhận event**, không enqueue hai coroutine cạnh tranh rồi suy FIFO.
2. Khi Switch được **chấp nhận**, **chặn Save A mới** cho tới khi chuyển/hủy; actor state cần được cập nhật atomically tại điểm tiếp nhận.
3. **trySend có thể thất bại** khi Channel đầy; UI báo Busy và giữ draft, không bỏ lệnh Save mà vẫn chuyển B.
4. Chỉ hiển thị SavedLocal **sau Room commit**, không sau acceptSave.
5. Nếu Save fail, chặn Switch theo Policy P và cho retry/cancel/discard có xác nhận.
6. **Không đợi WorkManager/server ACK** trong local barrier.
7. Channel chỉ ở RAM; process chết trước Room commit thì lệnh chưa bền. Với auto-save phải có draft journal/SavedStateHandle nếu muốn phục hồi.
8. Mọi đường ghi khác (notification shortcut, service, editor thứ hai) cần cùng giao thức hoặc DB-level guard; không chỉ nút Save chính.
9. Nếu multi-process, một Channel trong process UI không khóa process khác; cần transaction/lease persisted.

Một giải pháp dùng Mutex cũng được nếu thiết kế **accepted-command ordering** đầy đủ. Bản thân Mutex không bảo đảm coroutine được launch theo thứ tự click sẽ giành lock đúng thứ tự; cần điểm tuyến tính hóa rõ.

## 12. Compose/StateFlow: không render một frame ghi chú A trong B

Khi B active, ViewModel chỉ quan sát Flow thuộc B. Có thể dùng flatMapLatest:

~~~kotlin
data class NotesListUiState(
    val scope: AccountScope?,
    val notes: List<NoteEntity>,
    val isLoading: Boolean
)

val notesUiState: StateFlow<NotesListUiState> =
    sessionStore.activeScopeFlow
        .flatMapLatest { scope ->
            if (scope == null) {
                flowOf(
                    NotesListUiState(
                        null, emptyList(), false
                    )
                )
            } else {
                noteDao.observeAccountNotes(
                    scope.accountId,
                    scope.workspaceId
                ).map { items ->
                    NotesListUiState(
                        scope, items, false
                    )
                }.onStart {
                    emit(
                        NotesListUiState(
                            scope, emptyList(), true
                        )
                    )
                }
            }
        }
        .stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            NotesListUiState(null, emptyList(), true)
        )
~~~

**Đây là property bên trong ViewModel giả định**, có SessionStore/NoteDao inject, imports Flow operators và dependency Lifecycle/Coroutines. Không tự đặt đoạn này ở top-level của một file mà không có viewModelScope.

### StateFlow có thể giữ giá trị A ở thời điểm chuyển

flatMapLatest hủy Flow cũ, nhưng StateFlow có thể giữ **giá trị cuối của A** đến khi emission mới. Một hàng rào render kiểm scope đầy đủ:

~~~kotlin
@Composable
fun NotesListRoute(
    activeScope: AccountScope?,
    state: NotesListUiState
) {
    val sameOwner =
        activeScope != null &&
            activeScope == state.scope

    val visibleNotes =
        if (sameOwner) state.notes else emptyList()

    NotesListContent(
        notes = visibleNotes,
        isLoading = activeScope != null &&
            (!sameOwner || state.isLoading)
    )
}
~~~

**NotesListContent** là Composable ứng dụng cần định nghĩa. Với sản phẩm thực, nên phát **một UiState nhất quán đã đóng dấu account+workspace+generation** hoặc dùng key scope để cô lập màn hình; nếu activeScope và state được collect từ hai Flow khác nhau, có thể có một nhịp lệch. Không được render dữ liệu A khi B đang active chỉ vì cache của StateFlow còn giá trị cũ.

### Route, draft, cache và thông báo theo owner

- Route note-42 của A không được tự đổi thành note-42 của B.
- Back stack/restore/deep link phải được kiểm quyền theo account active, không chỉ noteId.
- Cache thumbnail, search suggestions, file preview và paging keys phải tách A/B.
- Snackbar “Đã lưu A” hay lỗi sync A về muộn không được xuất hiện trên màn B.
- rememberSaveable/SavedStateHandle của editor A không thành bản nháp của editor B.
- ViewModel A có thể bị clear sau navigation; **Room Save đã commit vẫn bền**.
- State PendingSync và conflict luôn có owner, không là một global Boolean dùng chung.

**UI filter chỉ là lớp hiển thị**, không thay WHERE owner ở Room và authorization ở server.

## 13. Process death, nhiều tiến trình và tính bền của hàng đợi A

Android có thể kill app khi đang Save, vừa Switch hoặc lúc Worker chuẩn bị gửi HTTP. **Channel/Mutex/ViewModel chỉ ở RAM**; WorkManager và Room có thể giữ công việc/dữ liệu qua process recreation.

Đường khôi phục cần:

1. Khôi phục account từ **session đã xác thực**, không coi route cũ trong SavedState là nguồn quyền.
2. Save đã accept nhưng chưa Room commit **không được báo SavedLocal**. Nếu cần chống mất draft ngay lúc kill, xây cơ chế autosave/draft journal riêng.
3. Note + outbox A đã commit vẫn thuộc A sau khi B active và app restart.
4. WorkManager inputData chỉ mang **owner/operation context không bí mật**; không mang access token.
5. Worker khi được khôi phục phải kiểm credential và permission của **A**, không lấy token B.
6. Nếu A logout, giữ Pending trong vault theo policy nhưng **không truy cập được A** khi không còn quyền; resume khi A login.
7. Nếu có multi-process, Channel ở UI process không bảo vệ process Worker khác; cần **DB leases/transactions** hoặc giao thức persisted.
8. Back stack, deep link, cache của A phải được xác thực lại trước khi hiển thị sau process death.

**Không suy hủy coroutine đồng nghĩa HTTP đã gửi không tới server.** Nếu server đã apply operation A, client cần replay idempotent hoặc đối soát dưới đúng A.

## 14. Khi Save local thất bại, Switch không được che mất draft

| Điểm lỗi | Điều app biết chắc | Cách xử lý theo Policy P |
|---|---|---|
| Command queue đầy | Save chưa accept | Giữ draft, hiện Busy, chưa Switch |
| DAO UPDATE trả 0 | Revision đổi hoặc note thiếu | Giữ draft, reload/conflict |
| Insert outbox lỗi | Room rollback note | SaveFailed, cho retry |
| SQLiteFull/IOException | Chưa thể nói SavedLocal | Cảnh báo storage, giữ draft nếu có |
| Process chết trước commit | Save chưa chắc bền | Khôi phục draft nếu journal có |
| B chưa xác thực | Không thể activate B | Yêu cầu login B, vẫn bảo vệ A |
| Pause Worker A thất bại | Network A có thể còn chạy | Owner/token/commit guards vẫn bắt buộc |
| ACK A bị mất sau Switch | Không biết server đã apply chưa | Giữ operation ID, retry/reconcile A |
| B active, ACK A tới muộn | Không được đổi UI B | Ghi đúng A nếu được phép hoặc để Pending |
| User xác nhận bỏ draft A | User chọn chấp nhận mất draft chưa commit | Switch rõ ràng, không âm thầm |

Nếu sản phẩm cho phép chuyển B ngay khi Save A còn chạy thì phải chứng minh Save đã accepted **không bị đổi owner** và có recovery khi lỗi. Bài này chọn local-save barrier để trạng thái người dùng rõ hơn.

## 15. WorkManager unique work là cơ chế lịch chạy, không phải phân quyền

WorkManager giữ và retry công việc theo constraints; nó không tự nhận biết phiên người dùng của sản phẩm. Đặt tên unique work theo **opaque account/workspace key** giúp tránh enqueue trùng trong scope, nhưng **không thay server authorization**.

~~~kotlin
object AccountSyncWork {
    const val KEY_ACCOUNT = "account_id"
    const val KEY_WORKSPACE = "workspace_id"

    fun enqueueFor(
        manager: WorkManager,
        accountId: String,
        workspaceId: String,
        opaqueOwnerKey: String
    ) {
        val request =
            OneTimeWorkRequestBuilder<ScopedSyncWorker>()
                .setInputData(
                    workDataOf(
                        KEY_ACCOUNT to accountId,
                        KEY_WORKSPACE to workspaceId
                    )
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        manager.enqueueUniqueWork(
            "notes-sync-" + opaqueOwnerKey,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

Một opaqueOwnerKey ổn định cần phân biệt cả account/workspace khi dùng nhiều workspace. Không ghi email/token vào work name, tags, inputData hoặc logs. **OperationId của outbox khác với workRequest.id**: Worker có thể xử lý nhiều operations và bị thay thế/retry, còn idempotency key phải gắn vào operation cụ thể.

**KEEP không bảo đảm queue sẽ tự được gửi hết**: nếu đã có unique work, request mới có thể bị bỏ qua; worker cần drain queue hoặc có continuation đúng. Nếu work kết thúc do A logout mà A vẫn Pending, khi A login lại phải **enqueue mới** hoặc gọi resume theo workflow, không chờ KEEP tự tạo công việc.

~~~kotlin
fun requestPauseForAccount(
    manager: WorkManager,
    opaqueOwnerKey: String
) {
    manager.cancelUniqueWork(
        "notes-sync-" + opaqueOwnerKey
    )
}
~~~

**Cancel là best effort:** nó yêu cầu dừng, nhưng Worker có thể đã gửi HTTP và server có thể commit trước khi hủy có hiệu lực. Worker phải hợp tác cancellation, kiểm authority trước request và trước local ACK; backend vẫn phải xác thực token. Hủy work **không được xóa outbox Pending**.

Khi dùng WorkManager, cần nhớ constraints, backoff, policy Android cho công việc nền và trạng thái battery/OEM. Một worker được enqueue không đồng nghĩa **đã chạy ngay**; người dùng B không nên thấy “Đã đồng bộ A” chỉ vì thao tác enqueue thành công.

## 16. Worker phải lấy token đúng account của operation

Một Worker của A **không được gọi globalAuth.currentAccessToken()** nếu hàm ấy trả token của account đang mở trên UI. Sau Switch, nó có thể trả **token B**. Worker phải yêu cầu token **cho owner A**, hoặc dừng attempt nếu A đã logout.

~~~kotlin
class ScopedSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val sessions: SessionAuthorizer,
    private val repository: SyncRepository,
    private val api: NoteSyncApi
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            AccountSyncWork.KEY_ACCOUNT
        ) ?: return Result.failure()

        val workspaceId = inputData.getString(
            AccountSyncWork.KEY_WORKSPACE
        ) ?: return Result.failure()

        if (!sessions.canSync(accountId, workspaceId)) {
            // A logout: dừng attempt, outbox A vẫn Pending.
            return Result.success()
        }

        val token = sessions.tokenFor(
            accountId, workspaceId
        ) ?: return Result.success()

        val batch = repository.claimPendingBatch(
            accountId, workspaceId, limit = 20
        )

        try {
            for (item in batch) {
                currentCoroutineContext().ensureActive()

                if (!sessions.canSync(accountId, workspaceId)) {
                    return Result.success()
                }

                val reply = api.applyOperation(
                    bearer = token,
                    accountId = accountId,
                    workspaceId = workspaceId,
                    operationId = item.operationId,
                    payload = item.payloadSnapshot,
                    baseRevision = item.baseServerRevision
                )

                // Account A có thể vừa bị logout trong lúc HTTP.
                if (!sessions.canSync(accountId, workspaceId)) {
                    return Result.success()
                }

                when (reply) {
                    is ApplyReply.Acknowledged ->
                        repository.acknowledgeScoped(
                            accountId,
                            workspaceId,
                            item.operationId,
                            reply.serverRevision
                        )

                    is ApplyReply.Conflict ->
                        repository.recordConflictScoped(
                            accountId,
                            workspaceId,
                            item.operationId,
                            reply.serverRevision
                        )

                    is ApplyReply.Retryable ->
                        return Result.retry()

                    is ApplyReply.Unauthorized ->
                        return Result.success()
                }
            }

            return Result.success()
        } finally {
            repository.releaseExpiredOrUnfinishedClaims(
                accountId, workspaceId
            )
        }
    }
}
~~~

**Đoạn code là pseudocode kiến trúc Kotlin**: SessionAuthorizer, ApplyReply, SyncRepository, NoteSyncApi và dependency injection qua WorkerFactory/Hilt là phần project cần viết. Code minh họa rõ account ownership nhưng không xử lý đầy đủ mọi exception/cancellation/DB lease race. Trong thực tế, cancellation cần được truyền lại; dọn claim phải idempotent và không giải phóng lease đang thuộc Worker khác. **Không dùng finally release tất cả rows của account** mà không có lease owner/token; ví dụ method trên phải chỉ release claim thuộc đúng attempt hoặc đã quá hạn.

### Tránh ba bẫy nghiêm trọng

1. **IN_FLIGHT bị kẹt:** Sau claimPendingBatch, Worker có thể return success vì A logout trước khi ACK. Nếu không release/expire lease, outbox A mắc ở InFlight mãi. Dùng claim owner, lease expiry và repair khi A login.
2. **Mất ACK:** Server có thể đã commit A dù client cancel, vì thế khi retry phải dùng **cùng operationId** và server idempotency.
3. **Token bị thu hồi:** Đừng dùng token B để thay A; 401/403 của A cần pause/re-auth đúng A, không mark failure vĩnh viễn hoặc retry vô hạn không cần thiết.

**Result.success của Worker khi không còn session A** chỉ báo kết thúc **lượt work**, **không có nghĩa outbox A đã ACK**. Khi A đăng nhập lại, scheduler phải nhìn Room Pending và enqueue lại.

## 17. HTTP đã gửi đi không thể được “thu hồi” bằng đổi màn

Xét thao tác op-A-17 đã đến server trước khi B active:

~~~mermaid
sequenceDiagram
    participant W as Worker A
    participant S as Server
    participant DB as Room A
    participant UI as Phiên B
    W->>S: POST token A + op-A-17 + baseRevision 11
    S->>S: Authenticate A, check revision, commit r12
    UI->>UI: B active, generation=8
    S--xW: ACK r12 mất / request bị cancel
    Note over DB: op-A-17 còn Pending hoặc lease
    Note over W,S: Khi A đăng nhập lại
    W->>S: Retry same op-A-17 với token A
    S-->>W: Idempotency receipt r12
    W->>DB: Mark ACK chỉ dưới owner A
~~~

**Server phải bảo đảm:** token subject/permission của A hợp lệ; accountId và workspaceId không được tin chỉ vì client gửi; operationId scoped theo account; compare-and-set theo revision hoặc ETag; retry cùng ID không apply dữ liệu hai lần; receipt có thời hạn và reconciliation khi hết hạn; cùng ID nhưng payload khác bị từ chối.

Nếu ứng dụng tự tạo ID mới mỗi retry, có thể làm note bị ghi đè hai lần hoặc “xóa cạnh tranh” bị phục hồi sai. Khi receipt không còn, cần server delta/revision reconciliation trước khi quyết định gửi lại.

### Nhóm HTTP error và hướng xử lý

| Trường hợp | Cách xử lý hợp đồng A | Tuyệt đối không làm |
|---|---|---|
| 2xx + receipt | ACK scoped A + operationId | Mark operation B |
| 409/412 conflict | Lưu conflict A, bảo toàn draft | Ghi đè server tự động |
| 401 | Re-auth A nếu được phép, tạm dừng A | Mượn token B |
| 403 | Không có quyền, NeedsAttention | Retry vô hạn như 503 |
| 404/410 | Reconcile tombstone/đã xóa theo API | Tạo note mới ở B |
| 408/429/5xx | Retry/backoff cùng operationId | Tạo operationId mới |
| Timeout/mất response | Trạng thái server không chắc, đối soát | Tuyên upload thất bại chắc chắn |
| Local DB write ACK lỗi | Giữ khả năng retry/reconcile A | Báo Synced mà DB chưa lưu |

Status code là gợi ý; nghiệp vụ server cần contract riêng về revision, receipts và error bodies. Nếu HTTP handler nhầm authentication với authorization, bug có thể nghiêm trọng hơn chênh lệch UI.

## 18. ACK A phải được commit vào đúng hàng, đúng revision

Một response server không được cập nhật “operation gần nhất của account active”. ACK có khóa nhận diện:

~~~kotlin
data class SyncAck(
    val accountId: String,
    val workspaceId: String,
    val operationId: String,
    val serverRevision: Long
)

@Dao
interface ScopedAckDao {
    @Query(
        "UPDATE outbox SET status = 'ACKED' " +
            "WHERE accountId = :accountId " +
            "AND workspaceId = :workspaceId " +
            "AND operationId = :operationId " +
            "AND status IN ('PENDING', 'RETRY', 'IN_FLIGHT')"
    )
    suspend fun markAcked(
        accountId: String,
        workspaceId: String,
        operationId: String
    ): Int
}
~~~

Đây là nguyên tắc **compare by full ownership**. Khi cần cập nhật serverRevision của note, cả operation và note phải được tra theo **account/workspace/noteId**, có kiểm revision/op order:

~~~kotlin
suspend fun acknowledgeScoped(
    db: NotesDatabase,
    dao: ScopedAckDao,
    ack: SyncAck
): Boolean = db.withTransaction {
    val affected = dao.markAcked(
        ack.accountId,
        ack.workspaceId,
        ack.operationId
    )

    if (affected != 1) {
        return@withTransaction false
    }

    // Production: cập nhật server revision cho note
    // sau khi xác minh operation -> note mapping,
    // thứ tự pending edits và revision.
    true
}
~~~

**Không tự cập nhật note.syncState='SYNCED' chỉ vì một operation ACK** nếu note có một edit mới trong outbox. Ví dụ op-A-17 đã ACK nhưng op-A-18 cùng note còn Pending: serverRevision và localRevision có thể khác; UI vẫn cần PendingSync. Mọi cập nhật note revision/conflict phải nằm trong transaction với dữ liệu operation tương ứng.

### Có nên ghi ACK A sau khi B active?

Phụ thuộc chính sách:

- **Switch profile, A credential còn hợp lệ:** background sync A có thể tiếp tục nếu app cho phép; ACK A được ghi vào Room A, **không bao giờ vào B**.
- **Logout A, vault A bị khóa:** không truy cập vault/ghi ACK; để operation A pending/in-flight có recovery, đối soát khi A login lại.
- **Server đã apply nhưng response mất:** retry same ID hoặc delta reconciles A. Không coi chưa ghi ACK là bằng chứng server chưa apply.

Điều kiện cần giữ ở mọi chính sách: **kết quả A không được biến thành state B**.

## 19. Đăng nhập lại A: phục hồi queue không tạo thao tác trùng

Một timeline hợp lệ:

~~~text
T0: Session A gen7, note-42 có localRevision 4.
T1: Save A accepted; Room transaction thành công:
    note(A,WA,note-42) localRevision 5;
    op-A-17 PENDING, baseServerRevision=11.
T2: User yêu cầu Switch B, barrier xác nhận A SavedLocal.
T3: Session B gen8 được active; A queue bị pause.
T4: B lưu note-42 riêng và có op-B-01; UI chỉ thấy B.
T5: A đăng nhập lại với credential hợp lệ (gen9).
T6: Load outbox A, release stale lease sau quy trình an toàn.
T7: Retry op-A-17 cùng ID, backend trả ACK r12/receipt.
T8: Room mark ACK của A; không thay note B hoặc op-B-01.
~~~

**gen9** là số ví dụ cho một phiên mới, không có nghĩa lúc đăng nhập lại vẫn được dùng token/owner context cũ gen7. Operation A được tạo bởi gen7 nhưng **ownership vẫn A**; worker mới gen9 có thể gửi op-A-17 sau khi xác thực A/WA và kiểm user còn quyền. Idempotency operationId giữ nguyên qua các generation.

### Khi A đã mất quyền workspace

Nếu A được remove khỏi WA trong lúc logout, đăng nhập lại A **không tự cấp quyền** để upload pending operation WA. Server 403 phải được tôn trọng. UI A có thể cho export bản nháp/local hoặc xử lý theo chính sách nhưng **không được gửi dữ liệu WA bằng token B**.

### Khi pending A có xóa note và cập nhật cạnh tranh

Nếu A offline update note trong khi server đã tombstone note, server có thể trả 409/412. Không phục hồi note im lặng hoặc áp “update wins” không có contract. Lưu conflict scoped A và cho user A xử lý khi đăng nhập lại; không đưa conflict A vào list của B.

## 20. Cách ly cả attachment, cache, thông báo và file trên thiết bị

Nếu note A có ảnh đính kèm, ngoài Room còn có:

- Files trong app-private storage, có thể thuộc thư mục A/WA.
- Thumbnail/image cache, request cache của thư viện ảnh.
- URI grants từ Photo Picker hoặc SAF.
- Media upload progress/WorkManager Data.
- App notification hoặc pending intent để mở note.
- Local search index/FTS/Paging cache, recent-screen state.
- Log và crash diagnostics.

**Ranh giới phải xuyên toàn bộ hệ thống:**

1. File/attachment record có owner A/WA; B không truy xuất path chỉ vì biết filename.
2. Thumbnail của A được clear hoặc key theo owner khi chuyển B.
3. Không đính content URI tạm của A vào WorkRequest của B.
4. PendingIntent mở note phải **xác thực active user và quyền**, không tự navigate vào A từ một notification cũ khi B active.
5. B không thấy notification body chứa nội dung nhạy cảm của A; với logout A cần chặn/suppression theo chính sách.
6. Search và export phải lọc account/workspace ngay tại repository.
7. Khi xóa vault A theo yêu cầu, phải xử lý pending unsynced data và tệp mồ côi; không khẳng định còn có thể sync sau khi file đã xóa.
8. Những dữ liệu session/cache có thể chứa nội dung ghi chú không được đặt trong log/analytics hay shared preferences không được bảo vệ chỉ vì là bản test.

**Backend authorization vẫn bắt buộc.** Ngay cả khi client làm UI isolation hoàn hảo, server phải từ chối token B thao tác note A.

## 21. Giao diện chuyển tài khoản phải giải thích trạng thái thật

Compose có thể hiển thị ba lớp thông tin khác nhau:

- **Local Save A:** “Đang lưu thay đổi của tài khoản A”, chỉ kết thúc sau Room transaction.
- **Switch B:** “Đang chuyển tài khoản” sau barrier, bao gồm kiểm B authenticated và đổi scope UI.
- **Sync A:** “A còn 3 thay đổi chờ đồng bộ” là trạng thái thuộc A; nếu đang ở B thì không đưa nội dung A vào màn hoặc snackbar B. Khi A đăng nhập lại mới hiện chi tiết A theo quyền.

Một contract UI ví dụ:

~~~kotlin
sealed interface SwitchUiState {
    data object Idle : SwitchUiState
    data object WaitingForLocalSave : SwitchUiState
    data object ActivatingTarget : SwitchUiState

    data class CannotSwitch(
        val reason: SwitchBlockReason
    ) : SwitchUiState

    data class Active(
        val scope: AccountScope
    ) : SwitchUiState
}

enum class SwitchBlockReason {
    UNSAVED_DRAFT,
    STORAGE_FAILURE,
    TARGET_NOT_AUTHENTICATED,
    BUSY
}
~~~

Compose render theo state và text resources:

~~~kotlin
@Composable
fun AccountSwitchProgress(
    state: SwitchUiState
) {
    when (state) {
        SwitchUiState.WaitingForLocalSave -> {
            Row {
                CircularProgressIndicator()
                Text(
                    stringResource(
                        R.string.finishing_local_save
                    )
                )
            }
        }

        SwitchUiState.ActivatingTarget -> {
            Text(
                stringResource(
                    R.string.activating_account
                )
            )
        }

        is SwitchUiState.CannotSwitch -> {
            SwitchErrorContent(
                reason = state.reason
            )
        }

        else -> Unit
    }
}
~~~

Resource và composable SwitchErrorContent phải được định nghĩa trong app. **Không cho user nghĩ app bị treo** khi local Save mất thời gian; có trạng thái rõ và cách xử lý khi lỗi. Không dùng nội dung note thật trong message/log/notification.

### Về accessibility và process recreation

- Loading state có semantics/announcement phù hợp, nhưng tránh announce từng frame.
- Nút “Thử lại lưu” và “Hủy chuyển” phải reachable bằng TalkBack và bàn phím.
- Dialog bỏ draft có mô tả hậu quả, đặc biệt khi operation A còn Pending.
- Chuyển B trong font lớn, multi-window, tablet/foldable không làm lộ preview A.
- Khi Activity recreate, UI lấy scope mới từ session đã xác minh; không tự phát lại lệnh Switch chỉ vì composable recomposed.
- Không dùng LaunchedEffect không có guard để enqueue Save/WorkManager nhiều lần.

## 22. Thiết kế kiểm thử race: ép lịch thực thi thay vì ngủ chờ

Lỗi concurrency thường không lặp lại khi chạy bình thường; cần **controlled scheduler và fake barriers**, không dùng Thread.sleep(500) rồi hy vọng worker trả đúng lúc.

Các mốc nên có **latch/CompletableDeferred** để test chủ động dừng ở:

1. Trước khi Room transaction Save A bắt đầu.
2. Sau khi NoteDao.updateIfRevision nhưng **trước** OutboxDao.insert.
3. Sau Room commit và **trước** session.activate(B).
4. Trước khi Worker A lấy token.
5. Sau HTTP A gửi nhưng **trước** response.
6. Sau server đã apply A nhưng **trước** local ACK commit.
7. Sau B active nhưng trước UiState B nhận emission mới.
8. Trong lúc A login lại, lease của Worker cũ chưa hết.

Ví dụ một interface dùng riêng cho test injection:

~~~kotlin
interface LocalSavePort {
    suspend fun saveLocal(
        command: SaveNoteCommand
    ): LocalSaveResult
}

class BlockingSavePort : LocalSavePort {
    val entered = CompletableDeferred<Unit>()
    val release = CompletableDeferred<Unit>()

    override suspend fun saveLocal(
        command: SaveNoteCommand
    ): LocalSaveResult {
        entered.complete(Unit)
        release.await()
        return LocalSaveResult.SavedLocally
    }
}
~~~

Sử dụng test harness coroutine:

~~~kotlin
@Test
fun switchWaitsForAcceptedLocalSave() = runTest {
    val fakeSave = BlockingSavePort()
    val fakeSession = FakeSessionStore(
        initial = AccountScope("A", "WA", 7)
    )
    val gate = createGateForTest(
        scope = backgroundScope,
        savePort = fakeSave,
        session = fakeSession
    )

    val saveReply = gate.acceptSave(
        fakeSaveCommandA()
    ) ?: error("Save queue rejected")

    val switchReply = gate.requestSwitch(
        "B"
    ) ?: error("Switch queue rejected")

    fakeSave.entered.await()
    assertFalse(switchReply.isCompleted)
    assertEquals("A", fakeSession.activeAccountId)

    fakeSave.release.complete(Unit)
    assertEquals(
        LocalSaveResult.SavedLocally,
        saveReply.await()
    )
    assertEquals(
        SwitchOutcome.Switched,
        switchReply.await()
    )
    assertEquals("B", fakeSession.activeAccountId)
}
~~~

**Đây là test pseudocode về contract**, vì createGateForTest, FakeSessionStore, fakeSaveCommandA cần viết và coordinator ở mục 11 phải refactor để inject LocalSavePort. Test nên dùng kotlinx.coroutines.test với dispatcher/scope được cấu hình đúng. Đừng giả đã chạy/biên dịch chỉ từ đoạn minh họa.

### Vì sao kiểm kết quả UI và Room chưa đủ?

Một test thấy màn B cuối cùng đúng vẫn có thể bỏ sót **một frame lộ note A**. Với confidentiality, kiểm mọi emission/render có owner guard; với performance/UX có thể dùng test semantics/recording snapshot theo scope và instrumented navigation. Một test Worker chỉ dùng fake API trả HTTP 200 không chứng minh server có authorization/idempotency; phải có integration test backend hoặc test contract chuyên biệt.

## 23. Ma trận kiểm thử theo tầng

| Tầng | Test cần có | Bằng chứng chính |
|---|---|---|
| **Pure Kotlin/JVM** | Scope equality, stale generation, Save-vs-Switch ordering policy, UI mapper | Deterministic assertions |
| **Room integration** | Transaction note+outbox atomic, owner WHERE, revision compare-and-set | Database thật và rollback |
| **Coroutine integration** | Chặn Save bằng barrier, switch không qua trước commit | Test dispatcher, latches |
| **WorkManager** | Enqueue unique A/B, cancel best effort, re-enqueue khi A login | WorkManager TestDriver / integration |
| **HTTP/backend** | A token chỉ thao tác A, B không được A, retry same op ID | Server authorization/idempotency receipts |
| **Compose UI** | A notes biến mất khi B active; snackbar A không hiện B | Semantics + state emissions |
| **Navigation** | Back stack, deep link, process restore không mở note A từ B | Instrumented navigation tests |
| **Storage/attachments** | Photo URI và file private A không lộ B; orphan cleanup | File/Room integration |
| **Device lifecycle** | Kill/relaunch khi Save/Worker in-flight; WorkManager recovery | Device/emulator scenarios |
| **End-to-end** | A Save offline → B switch → A login → sync ACK | UI, DB, backend logs đã sanitize |

### Assertions cần viết rõ

**Đường lưu:** A Save accepted → A note localRevision tăng 1 và A outbox có đúng một operation; B note không đổi. Nếu outbox insert fail → A note rollback về trước, UI SaveFailed.

**Đường chuyển:** Switch B không trở thành Active(B) trước Save A đã commit; sau chuyển, mọi state dùng owner B. Không chờ ACK khi offline.

**Đường WorkManager:** A logout → Worker A không được dùng token B; op A còn Pending/lease phục hồi; B outbox không bị mark ACK. Nếu A request tới server trước logout, khi A login lại phải reconcile same op ID.

**Đường bảo mật:** token B thao tác A note → server 403 hoặc lỗi authz theo contract; backend không dựa accountId client để bỏ qua kiểm quyền.

## 24. Lỗi thường gặp và hướng sửa ở đúng tầng

| Anti-pattern | Hậu quả | Hướng sửa |
|---|---|---|
| Save coroutine đọc currentUserId vào cuối | Ghi A draft sang B | Immutable owner snapshot |
| DAO get(noteId) không WHERE owner | Lẫn note-42 A/B | Composite key/owner-scoped DAO |
| Outbox không có accountId | Worker gửi nhầm | Scoped operation và FK |
| Chỉ cancel ViewModel job khi switch | DB/HTTP có thể vẫn chạy | Local barrier + scoped commit |
| Chặn switch tới khi server ACK | Không thể đổi khi offline | Chờ local Room commit, không chờ mạng |
| Switch ngay dù Save A lỗi | Mất nháp vô thức | Block/retry/explicit discard |
| App hiện SavedLocally ngay khi enqueue | Process death mất lệnh | Chỉ nói SavedLocal sau commit |
| WorkManager dùng current token | Worker A lấy token B | TokenProvider.forAccount(A) |
| WorkManager cancel coi là rollback | HTTP server có thể đã commit | Same ID/receipt reconciliation |
| Result.success coi là ACK mọi outbox | UI báo Synced sai | Domain ACK theo operation |
| Worker claim rồi logout không release | A queue IN_FLIGHT mắc mãi | Lease + recovery |
| Retry tạo UUID mới | Server apply trùng | Stable client operation ID |
| Server tin accountId từ JSON | Lỗ hổng authz | Verify token subject/resource |
| Callback ACK cập nhật “active note” | ACK A ghi B | WHERE account/workspace/op |
| Một ACK biến note thành Synced | Edit mới vẫn Pending | Kiểm toàn bộ pending và revision |
| Flow của A emit sau Switch B | Lộ một frame A | Owner+epoch scoped UI |
| rememberSaveable giữ draft toàn app | B thấy draft A | SavedState scope key |
| Popup lỗi sync A xuất hiện trên B | Rò trạng thái và nhầm nghĩa | Route snackbars theo owner |
| Thumbnail cache dùng noteId | Ảnh A lộ trong B | Key owner + note |
| PendingIntent note A mở dưới B | Truy cập sai quyền | Re-authz khi mở route |
| Logout xóa A outbox rồi nói sẽ sync sau | Mất thay đổi offline | Policy pending/clear explicit |
| Logging payloadSnapshot | Lộ nội dung note | Redact, enum diagnostics |
| Cancel Worker để “khóa bảo mật” | Không ngăn server acceptance | Server authz + client guards |
| Chỉ test máy có mạng | Bỏ tình huống queue còn Pending | Offline/online E2E |
| Thread.sleep để test race | Flaky, không kiểm đúng interleaving | Controlled deferred barriers |
| Fresh install thay test restore | Không có dữ liệu schema trước | In-place upgrade/process death |
| Chỉ dùng fake API thành công | Không chứng minh backend authz | Integration/contract tests |
| Dùng noteId như accountId | Trùng ID giữa A và B | Composite owner key |
| Xóa dữ liệu A khi logout không cảnh báo | Mất dữ liệu pending | User decision và recovery |
| Filter trên UI thay DAO | DB A vẫn bị đọc/ghi nhầm | Enforce ở tất cả tầng |
| Đánh dấu P0 chỉ khi crash/ANR | Data leak không crash bị bỏ qua | Severity theo dữ liệu/quyền |

**Không sửa một lỗi authz bằng cách chỉ ẩn dòng ghi chú A ở Compose** nếu Worker/backend còn có thể gửi A operation dưới token B. Sửa ranh giới quyền ở repository và server trước, rồi kiểm UI isolation.

## 25. Quan sát sự cố và tiêu chí dừng phát hành

Capstone có nguy cơ **rò nội dung ghi chú giữa tài khoản**, nên severity không thể chỉ dựa trên số crash events. Một lỗi chỉ xuất hiện một lần nhưng làm B đọc được note A vẫn cần điều tra như **incident bảo mật**.

Bộ chỉ số an toàn, theo chính sách privacy/consent:

- **Save local latency** và tỷ lệ Room transaction success/fail theo app version (không có nội dung note).
- **Outbox pending count/oldest age** theo account scope đã được tổng hợp ẩn danh phù hợp.
- **Retry reason**: HTTP_429, NO_NETWORK, AUTH_REQUIRED, CONFLICT...
- **Stale callback discarded count** (counter có giới hạn, không log account raw).
- **Lease recovery** và số pending operation được reschedule khi login lại.
- **Account-mismatch guard rejection count** (không log token/user ID).
- **Data mismatch incidents** với owner, thời gian, ảnh hưởng và phương án khôi phục được quản lý quyền truy cập.
- Crash/ANR của Room/WorkManager theo API, device và version sau phát hành.

### Một incident giả định

~~~text
INC-NOTES-042 (synthetic)
Build: versionCode 212
Case: A gen7 Save → B gen8 Switch
Observed: snackbar về ACK A xuất hiện ở màn B
Data scope: DB B không thay; nhưng UI owner leak
Severity: Needs triage theo chính sách dữ liệu/UX
Action: block rollout progression, fix owner-scoped events
Verification: deterministic late-response UI test
Evidence: sanitized sequence trace, no note content
~~~

Nếu bằng chứng cho thấy **B thực sự đọc nội dung A**, phải xử lý là lỗ hổng data isolation nghiêm trọng, không chỉ dismiss snackbar. Khi bản sửa đã release, phải kiểm đúng cohort A→B với pending Worker và process death, không chỉ xem crash-free sessions.

### Những điều kiện có thể chặn release

1. B thấy note/attachment/draft A trong bất kỳ màn hình nào.
2. Token B có thể áp operation A, hoặc server không xác thực resource owner.
3. Save đã báo SavedLocal nhưng note/outbox A chưa commit hoặc mất khi switch.
4. Outbox A biến mất không có user consent hoặc recovery path.
5. Retry tạo duplicate server mutations vì operation ID không ổn định.
6. Worker kết thúc do logout khiến lease IN_FLIGHT không bao giờ có recovery.
7. Room migration hoặc process restoration làm nội dung A hiển thị B.
8. Không có test khả thi cho cùng giao điểm account-switch × offline × Worker in-flight.

**Chặn phát hành vì lỗi bảo mật/dữ liệu** có thể hợp lý dù Android vitals crash rate thấp; một dashboard crash không đo đầy đủ correctness của Notes.

## 26. Ma trận 48 ca nghiệm thu độc lập

**Quy tắc cách ly test:** Mỗi ca C01–C48 tạo app/session, accounts, Room schema, work queue, server fixture và clock riêng. **Không cộng dồn** number of notes, generations, ACK, retries hoặc token từ ca khác. Nếu trong một hàng có T0/T1/T2, đó là **chuỗi duy nhất của hàng ấy**. Một ca có fake server chỉ chứng minh client logic; muốn xác nhận backend authorization/idempotency cần integration test riêng.

| Mã | Điều kiện độc lập của ca | Hậu điều kiện và bằng chứng |
|---|---|---|
| **C01** | A Save accepted, Room commit, rồi Switch B | A SavedLocal, B active, không chờ network |
| **C02** | A/WA và B/WB cùng noteId note-42 | B note giữ nguyên, không nhìn thấy A |
| **C03** | Room Save A đang giữa UPDATE và INSERT outbox | Switch barrier chưa cho B active |
| **C04** | Outbox insert ném exception | Note A rollback, báo SaveFailed |
| **C05** | localRevision thay đổi giữa hai Save A | Save stale trả conflict, không tạo outbox cho payload lỗi |
| **C06** | Command queue 64 slots đã đầy | Không chấp nhận Save âm thầm; giữ draft |
| **C07** | Hai Save A liên tiếp với snapshot khác | Serial theo order đã nhận, không mất draft không rõ |
| **C08** | Switch B đặt sau Save A, DB cố tình chậm | UI có WaitingForLocalSave, không render B sớm |
| **C09** | Mạng offline từ đầu đến cuối Switch | Switch vẫn hoàn tất sau commit Room |
| **C10** | B active gen8, callback A gen7 về | Không đổi navigation/snackbar/UI B |
| **C11** | Logout A nhưng giữ vault/outbox A | Pending A được giữ, Worker A không mượn token B |
| **C12** | Chính sách clear local A khi còn Pending | Cảnh báo/decision rõ, không hứa tự upload sau khi xóa |
| **C13** | Worker A vô tình lấy token B trong fake | Guard/server từ chối; test FAIL nếu gửi thật |
| **C14** | HTTP A đã gửi ngay trước cancel work | Server có thể apply A, không tự rollback |
| **C15** | ACK op-A-17 đến sau khi B active | Chỉ cập nhật A nếu hợp lệ hoặc deferred |
| **C16** | A HTTP timeout nhưng server đã commit | Retry same op ID nhận receipt, không duplicate |
| **C17** | Receipt đã hết hạn, server không biết op cũ | Reconcile revision/delta, không gửi mù |
| **C18** | Token A hết hạn, token B còn mới | A pause/re-auth, không thay bằng B |
| **C19** | Server 403 khi A mất quyền WA | NeedsAttention, không retry 403 vô hạn |
| **C20** | Server 412 do note server revision đổi | Lưu conflict A, không overwrite tự động |
| **C21** | Server 429/503 khi A còn hợp lệ | Backoff với stable operation ID |
| **C22** | Worker claim IN_FLIGHT rồi A logout | Lease A được release/expire đúng, không kẹt mãi |
| **C23** | Kill process trước Room commit Save A | Không tuyên SavedLocal, draft restore theo policy |
| **C24** | Kill process sau commit nhưng trước Switch B | Room A/outbox A còn bền, startup chọn session an toàn |
| **C25** | Kill process sau B active, Worker A reschedule | Không lấy token B, không render A |
| **C26** | UI process và Worker process riêng | Room/lease phối hợp, Channel riêng không đủ |
| **C27** | A login lại gen9, op-A-17 còn Pending | Retry đúng A bằng ID gốc, không clone |
| **C28** | A login lại nhưng quyền WA bị thu hồi | Không gửi operation trái quyền |
| **C29** | B có outbox op-B-01 riêng | Worker B chỉ dùng B credentials |
| **C30** | ACK B tới trong lúc A đang xem màn A | Không mark ACK A từ response B |
| **C31** | A offline update khi server đã tombstone note | Conflict/tombstone A theo contract, B không liên quan |
| **C32** | A có ảnh đính kèm tên file trùng B | File/cache scoped owner, không dùng chung |
| **C33** | Photo Picker A trả URI sau Switch B | Request stale, không import vào B |
| **C34** | PendingIntent notification A mở khi B active | Kiểm quyền, không mở note A sai phiên |
| **C35** | Snackbar “A đã lưu” tới khi B đang xem | Không hiện message A trên màn B |
| **C36** | Cache StateFlow A còn value cuối sau B active | Render guard full scope ngăn một frame A |
| **C37** | rememberSaveable giữ draft A với key chung | Không hiện draft A trong editor B |
| **C38** | Account A có WA và WX, cùng noteId | Workspace guard đúng, không lẫn nội bộ account |
| **C39** | JOIN FTS/thumbnail thiếu account predicate | Test phát hiện rò dữ liệu, sửa query |
| **C40** | Save A mất 3 giây, user dùng TalkBack | Progress/Retry/Cancel accessible, không báo Synced |
| **C41** | B dùng font lớn và multi-window | Switch UI vẫn có nút/labels phù hợp |
| **C42** | API 33 user deny POST_NOTIFICATIONS | Save A/Room/sync logic không bị chặn |
| **C43** | Low RAM process recreation giữa Switch | Khôi phục scope xác thực, không lộ A |
| **C44** | WorkManager bị OEM hạn chế nền | A Pending tồn tại, không hứa upload ngay |
| **C45** | Nâng version có Room migration A/B | Tất cả owner keys/outbox giữ qua upgrade in-place |
| **C46** | Crash reporter thu payloadSnapshot | Test/privacy review FAIL, phải loại content |
| **C47** | Fix chỉ sửa UI filter, server vẫn chấp nhận token B thao tác A | FAIL security gate, không release |
| **C48** | Các test C01–C47 pass với phạm vi đã chạy, backend authz pass | Có thể xét promotion cùng policy/monitoring, không tự coi published |

### Điều gì quan trọng nhất trong 48 ca?

- **C01–C10:** Save, DB transaction, thứ tự lệnh và switch barrier.
- **C11–C22:** WorkManager, credential owner, idempotency và lease.
- **C23–C31:** Process death, login lại, authz và server conflicts.
- **C32–C39:** File, UI event, cache, notification, workspace isolation.
- **C40–C48:** Accessibility, Android API/OEM, migration, privacy và release gate.

Nếu môi trường không cho test backend 401/403 hoặc Android process death, ghi **NOT_RUN hoặc BLOCKED**, không nâng thành PASS vì một local fake test khác đã xanh. Trong bug dữ liệu/bảo mật, phạm vi coverage là một phần quan trọng của kết luận.

### Mẫu ghi báo cáo một ca

~~~text
Case: C15 — Late ACK A while B active
Version: Notes 1.0-test, build SHA synthetic
Setup:
  A / WA / sessionGeneration=7
  B / WB / sessionGeneration=8
  A operationId=op-A-17, noteId=note-42
T0: HTTP A sent with token A
T1: User requests Switch(B), A local Save already committed
T2: UI B active
T3: HTTP A replies ACK revision=12
Expected:
  B notes/outbox/UI unchanged
  A op ACK if authorized vault access, or Pending to reconcile
Actual: ... fill from test
Status: PASS / FAIL / BLOCKED / NOT_RUN
Evidence: sanitized state + server fixture, no note content
~~~

Đây là mẫu tài liệu, **không phải test đã chạy**. Ngay cả C15 PASS ở fake HTTP cũng chưa tự khẳng định backend production từ chối token B trên note A.

## 27. Bài thực hành capstone: A đang Save, B được chọn, outbox chưa rỗng

### Dữ kiện chung của bài

Ứng dụng Notes dùng Kotlin/Compose, ViewModel/StateFlow, Room và WorkManager. Tài khoản giả **A** ở workspace **WA**, tài khoản giả **B** ở **WB**. Cả hai có noteId **note-42**, nhưng là **hai tài nguyên khác nhau**. Backend xác thực theo token subject và workspace quyền, xử lý operationId idempotent.

| Thuộc tính | A/WA | B/WB |
|---|---|---|
| noteId | note-42 | note-42 |
| Nội dung trước ca | “Dự thảo A” | “Ghi chú B” |
| localRevision trước Save | 4 | 2 |
| serverRevision | 11 | 8 |
| Session | generation **7**, ban đầu active | generation **8**, sau Switch |
| Outbox Pending trước Save A | **op-A-15**, **op-A-16** (2 mục) | **op-B-01** (1 mục) |

**Hành động chung:** A bấm Save nội dung mới “Dự thảo A đã sửa”, tạo operationId cố định **op-A-17**. Khi Save được Room commit, localRevision A đổi **4 → 5**, note và op-A-17 cùng ghi atomically; lúc đó nếu chưa có ACK nào, **A có 3 Pending, B có 1 Pending**. User yêu cầu chuyển B sau Save accepted. Theo **Policy P**, Switch đợi Room Save A commit, không đợi ACK mạng; sau Switch B active, chỉ hiển thị B.

**Mỗi câu A1–E6 là một ca độc lập**, khởi tạo lại từ dữ kiện trên và điều kiện thêm trong câu. Không cộng dồn lỗi, pending count, version, account switch hoặc ACK từ câu trước. Một câu có T0/T1/T2 chỉ mô tả chuỗi bên trong chính câu đó. Tất cả là dữ liệu thực hành giả định, không phải kết quả app chạy thật.

### Phần A — Hợp đồng và thứ tự (6 câu)

**A1.** T0 A bấm Save op-A-17; T1 user yêu cầu Switch B; T2 Room A vẫn đang commit. Theo Policy P, có được render ghi chú B ở T2 không? Vì sao?

**A2.** Save A đã local commit nhưng hoàn toàn offline, còn ba operation A Pending. Switch B có phải chờ ACK server không? Trạng thái chính xác của A là gì?

**A3.** Với dữ liệu chung, Save A commit xong và chưa operation nào ACK thì A Pending có bao nhiêu, B Pending có bao nhiêu?

**A4.** Một coroutine Save đọc currentUserId khi hoàn tất thay vì khi nhận lệnh. Sau Switch B, bug nào có thể xảy ra? Nêu hai ranh giới cần sửa.

**A5.** OutboxDao.insert ném exception sau khi NoteDao.update A thành công trong transaction. App có được báo “Đã lưu” và chuyển B không? Người dùng phải có lựa chọn gì?

**A6.** Vì sao hai lệnh viewModelScope.launch cho Save và Switch không tự đảm bảo thứ tự user tap? Nêu một giao thức phối hợp tốt hơn.

### Phần B — Room, owner keys, idempotency (6 câu)

**B1.** A và B cùng có note-42. DAO get(noteId) có đủ an toàn không? Nêu khóa đúng.

**B2.** Save A thứ nhất nâng localRevision từ 4→5; Save khác vẫn UPDATE WHERE localRevision=4. Save sau nên trả điều gì và có được tạo outbox không?

**B3.** Trong một transaction, NoteDao.update thành công nhưng OutboxDao.insert fail. Sau rollback, localRevision và số Pending của A bằng bao nhiêu theo trạng thái đầu câu?

**B4.** A commit op-A-17 với payload snapshot; sau đó A sửa lần nữa tạo op-A-18. Worker gửi op-A-17 phải dùng ID và payload nào?

**B5.** File đính kèm của A đã copy vào app-private nhưng Room transaction chưa commit thì process chết. Vì sao DB rollback không tự xóa file? Cần cơ chế nào?

**B6.** Một DAO cập nhật ACK chỉ theo operationId mà không kèm accountId/workspaceId. Rủi ro là gì? Nêu các khóa cần bắt buộc kiểm.

### Phần C — WorkManager và backend (6 câu)

**C1.** Worker A đã enqueue nhưng khi thức dậy B active. Có được lấy access token B gửi op-A-17 không? Nếu A không còn credentials thì sao?

**C2.** T0 Worker A gửi op-A-17; T1 server commit revision 12; T2 Switch B; T3 response A mất. A login lại thì retry dùng ID nào và dựa cơ chế gì?

**C3.** Worker A claim op-A-17 thành IN_FLIGHT rồi bị stop khi logout. Không có lease expiry/release dẫn đến gì? Resume lúc nào?

**C4.** Server 412 vì một thiết bị khác đã sửa note của A. Retry mù/overwrite hay tạo conflict A? B có tham gia gì không?

**C5.** Worker A trả Result.success sau khi thấy A logout, nhưng outbox A vẫn Pending. Có được hiển thị Synced không? Phân biệt work result và server ACK.

**C6.** ACK op-A-17 đến sau B active. So sánh chính sách hợp lệ khi A vẫn có credential riêng và khi A đã logout, vault A khóa.

### Phần D — Compose, process death và privacy (6 câu)

**D1.** StateFlow của A còn last value một frame sau Switch B. flatMapLatest có đủ chống rò một frame không? Thêm guard gì?

**D2.** rememberSaveable chỉ dùng noteId key; A/B đều có note-42. Lỗi gì có thể xảy ra? Key phải chứa gì?

**D3.** App bị kill sau Save accepted nhưng trước commit. Có được hứa đã SavedLocal không? Muốn khôi phục nháp phải làm gì?

**D4.** WorkManager bị OEM trì hoãn nhiều giờ. Vì sao app không thể hứa A sync ngay? B nên thấy dữ liệu của ai?

**D5.** Notification A cũ chứa PendingIntent mở note-42 khi đang active B. Khi tap phải xử lý route/permission ra sao?

**D6.** Snackbar “A đồng bộ lỗi HTTP 401” xuất hiện trên màn B nhưng Room B chưa đổi. Đây có là lỗi không? Sửa tại tầng nào?

### Phần E — Kiểm thử và quyết định nghiệm thu (6 câu)

**E1.** Mô tả test dùng barrier tại ba mốc để chứng minh Switch B chờ Save A local commit, nhưng không chờ server ACK. Nêu công cụ kiểm soát coroutine.

**E2.** Trong ca độc lập này sau Save A, A Pending=3, B Pending=1. A đăng nhập lại hợp lệ, server ACK **op-A-15 và op-A-16**; op-A-17 chưa ACK. A Pending và B Pending lúc ấy lần lượt là bao nhiêu?

**E3.** Team chỉ có local JVM TestDispatcher và fake HTTP trả 200, tất cả xanh. Đã chứng minh server từ chối token B thao tác note A chưa? Cần gì thêm?

**E4.** Fix đã chặn note A trong Compose B nhưng backend vẫn cho token B update note A. Gate phát hành PASS hay FAIL? Tại sao?

**E5.** Đội gỡ app cũ rồi cài mới để “kiểm Room migration”. Đây có là bằng chứng migration in-place? Hãy nêu quy trình đúng.

**E6.** Liệt kê ít nhất tám trường của báo cáo nghiệm thu A→B không chứa nội dung note/token thật; bằng chứng nào xác minh A không mất dữ liệu và B không bị rò?

### Yêu cầu làm bài

Ghi **owner đầy đủ account/workspace/note**, operationId và trạng thái Room/outbox thay vì chỉ “note-42”. Với câu số học, ghi phép tính và **tách A/B**. Với Worker, phân biệt **local Save, work attempt, server ACK, session authentication**. Với UI, kiểm account/workspace/generation. Không nhận fake test là bằng chứng backend hoặc device thật.

## 28. Đáp án tự đối chiếu cho 30 câu capstone

### Phần A — Hợp đồng và Save barrier

| Câu | Đáp án |
|---|---|
| **A1** | **Chưa.** Switch B đã được nhận sau Save A nhưng phải chờ Room transaction A commit hoặc lỗi được xử lý. T2 hiển thị “Đang lưu A” thay vì B, theo Policy P. |
| **A2** | **Không chờ server ACK.** A đã **SavedLocallyPendingSync**, các operation A còn Pending. Sau local commit, B có thể active offline và chỉ thấy dữ liệu B. |
| **A3** | A ban đầu 2 Pending + 1 op-A-17 = **3 Pending**; B vẫn **1 Pending** (op-B-01), vì không có ACK nào và không cộng chéo. |
| **A4** | Coroutine có thể ghi nội dung A với owner B hoặc gửi A data bằng token B. Capture **AccountScope A bất biến lúc nhận Save**, enforce owner tại **Room DAO/transaction và backend**; UI guard chỉ là lớp bổ sung. |
| **A5** | **Không.** Outbox insert fail khiến Room rollback UPDATE; local Save chưa thành công. Giữ draft, hiện SaveFailed, cho retry/hủy Switch hoặc bỏ draft có xác nhận. |
| **A6** | Scheduler có thể thực thi phần thân coroutine theo thứ tự khác thời điểm user tap. Dùng **một command queue/actor với điểm accept rõ** hoặc giao thức Mutex đã serialize acceptance trước khi đưa vào critical section. |

### Phần B — Room và operation ownership

| Câu | Đáp án |
|---|---|
| **B1** | Không. Dùng **(accountId, workspaceId, noteId)**, ví dụ (A, WA, note-42) khác (B, WB, note-42). JOIN/FTS/attachment queries cũng giữ ownership. |
| **B2** | UPDATE rows=0 → **StaleLocalRevision**, không thêm outbox cho bản Save thất bại; giữ draft/đề nghị giải quyết conflict. |
| **B3** | Sau rollback, A vẫn **localRevision=4** và **2 Pending operations** op-A-15/op-A-16. Không có op-A-17 được commit. B không đổi. |
| **B4** | Gửi **op-A-17** cùng payloadSnapshot “Dự thảo A đã sửa”, không tự thay bằng nội dung op-A-18 hoặc tạo operationId mới. |
| **B5** | File system không nằm trong transaction SQLite; cần file staging/cleanup-orphan/reconciliation, tránh xóa file đang import. Nếu process kill, finally có thể không chạy. |
| **B6** | Có thể mark ACK nhầm operation khác scope, nhất là ID tái sử dụng theo account hoặc query sai. WHERE phải có **accountId, workspaceId, operationId**, và khi update note phải kiểm noteId/revision/order đầy đủ. |

### Phần C — WorkManager và server

| Câu | Đáp án |
|---|---|
| **C1** | **Không dùng token B.** Worker A chỉ dùng credential A khi được phép; nếu A logout thì dừng/pause attempt, giữ outbox A Pending và reschedule khi A login hợp lệ. |
| **C2** | Retry **cùng op-A-17** sau khi A authenticated; server idempotency receipt/compare-and-set cho biết revision 12 đã apply. Không dùng token B hoặc ID mới. |
| **C3** | Lease IN_FLIGHT có thể kẹt vĩnh viễn, scheduler không chọn lại. Dùng lease owner, expiry/release/recovery; khi A login lại có quyền thì reschedule queue A và reconcile. |
| **C4** | Lưu **conflict scoped A** và giữ draft để giải quyết theo hợp đồng revision/tombstone. Không overwrite/retry mù; B không liên quan. |
| **C5** | **Không.** WorkManager Result.success chỉ kết thúc attempt; **server ACK** mới xác nhận operation. A outbox vẫn Pending; UI A không báo Synced khi chưa ACK. |
| **C6** | Nếu multi-account A còn quyền và policy cho phép, ACK được commit **chỉ vào A**. Nếu logout A/vault khóa, không truy cập A hoặc B bằng callback cũ; để operation Pending/lease recovery, đối soát khi A login lại. |

### Phần D — UI, process và bảo mật

| Câu | Đáp án |
|---|---|
| **D1** | flatMapLatest hủy collector cũ nhưng StateFlow có thể giữ last A cho tới emission B. **Render guard** so accountId+workspaceId+sessionGeneration, phát loading/empty trong lúc scope không khớp. |
| **D2** | B có thể thấy draft A vì state keyed noteId giống nhau. Route/state key cần **AccountScope (accountId, workspaceId, generation) + noteId**; cũng kiểm deep link/back stack. |
| **D3** | **Không.** Accepted chỉ ở RAM; chưa Room commit thì chưa bền. Cần SavedStateHandle/draft journaling/autosave phù hợp, hoặc giữ UX không báo SavedLocal trước commit. |
| **D4** | WorkManager theo constraints, Doze/OEM/battery và network; enqueue không bảo đảm chạy ngay. B chỉ thấy **notes/outbox B**, không thông báo sai là A đã Synced. |
| **D5** | Kiểm active auth và quyền owner của route A, yêu cầu chuyển/xác thực A nếu cần hoặc chặn thông tin. Không tự mở note-42 theo active B với dữ liệu A. |
| **D6** | **Có lỗi UI/state isolation**, có thể rò metadata A và gây nhầm tài khoản. Route transient events bằng account/workspace/generation và bỏ callback stale, ngoài việc bảo vệ repository/backend. |

### Phần E — Test và chất lượng phát hành

| Câu | Đáp án |
|---|---|
| **E1** | Dùng kotlinx.coroutines.test **runTest/TestDispatcher**, CompletableDeferred/latches: (1) Save A đã accept nhưng pause trước transaction, (2) dừng giữa UPDATE và INSERT outbox, (3) pause response HTTP sau commit. Xác minh B chưa active trước Room commit, B active sau commit dù HTTP chưa ACK, B state không bị A response đổi. |
| **E2** | A có **3 − 2 = 1 Pending** là op-A-17; B vẫn **1 Pending** op-B-01. Không trừ ACK A từ outbox B. |
| **E3** | **Chưa.** Fake HTTP chỉ chứng minh client mapping. Cần backend integration/contract test với token A/B thật của môi trường test, assert token B thao tác resource A bị từ chối và không đổi dữ liệu. |
| **E4** | **FAIL/block release.** UI che rò nhưng backend vẫn vi phạm authorization; B có thể gửi request trực tiếp hoặc Worker bug. Sửa server authz và client scope, kiểm lại. |
| **E5** | **Không hợp lệ.** Uninstall thường xóa app data; phải cài bản cũ, seed DB schema trước, **update in-place** bằng versionCode mới, xác minh notes/outbox/attachment sau migration. |
| **E6** | Có thể gồm: case ID, build/versionCode, API/model, account A/B giả, workspace, generation, note composite key, operationId, localRevision, Room commit/result, Pending/ACK counts, WorkManager state, server response, expected/actual, sanitized trace, owner/status. **Đối chiếu Note/Outbox A sau Save và sau A login; assert DB/UI/HTTP B không chứa data/ACK A; kiểm server deny token B→A.** |

### Tự chấm và giới hạn kết luận

Có **30 câu độc lập**, mỗi câu 1 điểm nếu đúng identity, trạng thái, hậu quả và bằng chứng. Gợi ý:

- **26–30 điểm:** phân biệt tốt local Save, session switch, worker, server receipt và test concurrency.
- **20–25 điểm:** xem lại ownership scope, lease/cancellation, stable ID và UI guard.
- **Dưới 20 điểm:** đọc lại mục 1–6, 10–18, 22–26 rồi thực hành từng ca riêng.

Đây là **rubric học tập**, không phải bằng chứng ứng dụng đã được kiểm thử hoặc backend thực đã được xác minh. Một lời giải đúng không tự mở quyền phát hành Google Play.

## 29. Checklist nghiệm thu capstone trước khi tích hợp/phát hành

### Hợp đồng hành vi và trải nghiệm

- [ ] Người dùng hiểu rõ **SavedLocal**, **PendingSync**, **Synced**, **SaveFailed**.
- [ ] Khi A bấm Save rồi Switch B, thứ tự **lệnh được chấp nhận** là rõ ràng.
- [ ] Switch B **chờ local Room Save A** và không đợi server ACK.
- [ ] Khi Save A fail, app **giữ draft**, cho retry/hủy switch hoặc bỏ draft có xác nhận.
- [ ] UI không báo “Đã lưu” trước khi Room transaction commit.
- [ ] Không báo “Đã đồng bộ” chỉ vì WorkManager enqueue/Result.success.
- [ ] Account B active chỉ khi có session B được xác thực hợp lệ.
- [ ] Loading/dialog/Retry/Cancel có text/semantics và dùng được với TalkBack, font lớn.
- [ ] Route/back stack/deep link không mở note của account cũ dưới account mới.
- [ ] Snackbar, notification, error event đều owner-scoped, không để stale A hiện trên B.
- [ ] Nếu app có UI đa cửa sổ, tablet/foldable, mọi màn đều kiểm active scope.

### Room, note, outbox và file

- [ ] Notes có composite identity **accountId + workspaceId + noteId**.
- [ ] Outbox có identity **accountId + operationId**, liên kết đúng note/workspace.
- [ ] Tất cả DAO reads/writes/JOINs/FTS/Paging đều lọc owner ở repository/DB.
- [ ] Local Save ghi Note + Outbox trong **cùng Room transaction**.
- [ ] Local revision compare-and-set trả lỗi khi stale, không tạo outbox sai.
- [ ] OperationId stable và payloadSnapshot immutable sau commit.
- [ ] Outbox error làm rollback note; UI không báo SavedLocal giả.
- [ ] Không xóa Pending A khi B active; policy logout/clear local data được ghi rõ.
- [ ] Nếu xóa dữ liệu A có unsynced changes, user nhận cảnh báo quyết định rõ.
- [ ] Attachment/file/thumbnail/cache được scope A/B, có cleanup orphan.
- [ ] Không chứa token/PII trong outbox, log, WorkManager Data.
- [ ] Có Room migration test in-place giữ note/outbox/owner scope.
- [ ] Nếu dùng persistent draft journal, có recovery cả khi process chết trước Save commit.

### Session coordinator và concurrency

- [ ] UI event handler có **một điểm accept lệnh** và không tranh thứ tự coroutine.
- [ ] Switch barrier xử lý tất cả Save A đã được accept trước đó.
- [ ] Sau accept Switch, Save A mới bị chặn hoặc đưa vào chính sách rõ.
- [ ] Command queue đầy được báo lỗi, không mất Save âm thầm.
- [ ] Coroutine cancellation không làm che exception/dữ liệu chưa lưu.
- [ ] Có kiểm scope **account + workspace + generation** tại UI và trước commit.
- [ ] Session B không tái sử dụng draft/selectedNote/thumbnails của A.
- [ ] Nếu có multi-process, dùng DB-backed guard/lease thay một Mutex RAM đơn lẻ.
- [ ] Startup/process recreation khôi phục session từ quyền hợp lệ.
- [ ] Có test tại các mốc interleaving quyết định, không chỉ Thread.sleep.

### WorkManager, token và backend

- [ ] Unique work được scope theo owner, nhưng không dùng tên work làm authorization.
- [ ] Không đặt access token trong WorkRequest Data, tên/tags/outputs.
- [ ] Worker A chỉ lấy token **đúng account A**, không mượn token current B.
- [ ] Sau Switch/logout, network A bị pause theo policy, **không coi cancel là rollback HTTP**.
- [ ] WorkManager constraints/backoff/retry được kiểm, không hứa chạy ngay.
- [ ] Claim IN_FLIGHT có lease owner/expiry và recovery khi Worker dừng bất ngờ.
- [ ] Result.success khi không được sync **không đổi outbox thành ACK**.
- [ ] HTTP retry giữ operationId/payload bất biến, backend idempotency chống duplicate.
- [ ] Server xác thực token subject và quyền resource, không tin accountId từ client.
- [ ] ACK/Conflict cập nhật theo accountId + workspaceId + operationId.
- [ ] Một ACK không đánh dấu whole-note Synced nếu edit mới còn Pending.
- [ ] 401/403/409/412/429/5xx và timeout có chính sách tách biệt.
- [ ] Sau A login lại, pending/lease A được kiểm và reschedule đúng owner.
- [ ] Nếu A đã mất quyền workspace, không tự upload bằng token B.
- [ ] Khi receipt hết hạn, có delta/server reconciliation theo contract.

### QA và quyền riêng tư

- [ ] Unit test account scope, stale generation, conflict/local revision và command ordering.
- [ ] Room test dùng DB thật để kiểm rollback/atomicity.
- [ ] WorkManager test kiểm pause/resume/lease trong tình huống A→B.
- [ ] Backend integration test token B **không được** đọc/ghi A.
- [ ] UI test xác minh B không có một frame notes/draft/snackbar A.
- [ ] Process death test ở trước/sau commit, và Worker ACK tới sau Switch.
- [ ] Network offline/online/rate-limit được test bằng kịch bản kiểm soát.
- [ ] Cùng noteId ở hai account được test, không dùng noteId làm owner.
- [ ] Các ca C01–C48 có trạng thái PASS/FAIL/BLOCKED/NOT_RUN theo bằng chứng thật.
- [ ] Không thay backend authz test bằng fake HTTP success.
- [ ] Không thu raw note content, token, email hoặc attachment nhạy cảm trong diagnostics.
- [ ] Nếu phát hiện rò account hoặc mất dữ liệu, chặn promotion và xử lý incident.
- [ ] Test trên thiết bị/API/form factor trong phạm vi hỗ trợ trước phát hành.
- [ ] Sau release, theo dõi correctness/outbox và crash/ANR; không coi crash-free là đủ.

## 30. Tổng kết, quy trình nhớ nhanh và nguồn tham khảo

### Một hành vi người dùng, năm lớp bảo vệ

**Chuyển sang B khi A đang lưu ghi chú và còn tác vụ đồng bộ trong hàng đợi** không chỉ là đổi tên tài khoản trên UI. Cần có:

1. **Local Save barrier:** Lệnh Save của A được nhận trước Switch phải hoàn tất Room transaction hoặc được xử lý lỗi minh bạch trước khi B hiển thị.
2. **Room ownership:** Note/outbox/attachments/queries mang account và workspace bất biến; một noteId trùng không bao giờ làm lẫn A/B.
3. **Session/Compose isolation:** Session generation và StateFlow/render guard loại callback cũ, kể cả một frame dữ liệu A.
4. **WorkManager/Backend isolation:** Worker không mượn token B; server kiểm subject/permission; retries theo operationId idempotent; cancellation không thu hồi HTTP đã gửi.
5. **Recovery và QA:** Process death, lease expiry, login lại A, ACK mất, 403, 412, file orphan và quyền riêng tư đều có test/luồng phục hồi.

~~~mermaid
flowchart TD
    A["A bấm Save"] --> B["Capture owner A/WA/gen7 + snapshot/op ID"]
    B --> C["Room transaction: note A + outbox A"]
    C --> D{"Local commit được không?"}
    D -->|Không| E["Giữ draft A; Retry/Cancel/Discard rõ"]
    D -->|Có| F["SavedLocal A; outbox Pending"]
    F --> G["Switch barrier vượt qua, kích hoạt B gen8"]
    G --> H["Compose chỉ query/render B/WB"]
    F --> I["A pending job: pause hoặc allowed sync A"]
    I --> J{"HTTP A đã gửi hoặc server đã ACK?"}
    J -->|Chưa/không rõ| K["Giữ op ID; resume/reconcile khi A login"]
    J -->|Có| L["ACK/conflict scoped A, không ghi B"]
    K --> L
~~~

**Tình huống mẫu:** A có hai Pending, Save thêm op-A-17 thành ba Pending và Room commit. User chuyển B đang offline: B có thể active ngay sau barrier, vẫn giữ một Pending của B. A login lại, nhận hai ACK thì còn một Pending. Không có câu trả lời đúng nào biến operation của A thành operation của B.

### Năm câu hỏi rà soát trước khi kết luận thành công

- Save A **thực sự bền trên đĩa** hay chỉ đã enqueue một coroutine?
- B có thể thấy **bất kỳ state nào thuộc A** sau khi active không?
- Worker A có thể lấy **token B** hoặc server có thể tin owner client không?
- Nếu HTTP đã tới server rồi callback bị cancel, **operationId và receipt** có đủ để phục hồi an toàn không?
- Nếu app chết hoặc A logout trong lúc IN_FLIGHT, **pending work có được tìm và xử lý lại** mà không nhân bản hay mất dữ liệu không?

Nếu thiếu bằng chứng cho một câu hỏi liên quan đến quyền hoặc dữ liệu, **chưa nên gọi tính năng chuyển tài khoản là hoàn chỉnh**, dù màn hình chuyển qua B trông đúng.

### Nguồn Android/Kotlin và giao thức để tra cứu

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room)
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — Room database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Define WorkRequests](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/define-work)
- [Android Developers — Manage Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Save UI states](https://developer.android.com/develop/ui/compose/state-saving)
- [Android Developers — Navigation in Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — App security best practices](https://developer.android.com/topic/security/best-practices)
- [Android Developers — Application-specific data storage](https://developer.android.com/training/data-storage/app-specific)
- [Kotlin — Asynchronous Flow](https://kotlinlang.org/docs/flow.html)
- [Kotlin — Coroutine cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Kotlinx Coroutines — Testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/)
- [Kotlinx Coroutines — flatMapLatest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html)
- [RFC 9110 — HTTP Semantics, conditional requests](https://www.rfc-editor.org/rfc/rfc9110.html)
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals)
- [Android Developers — Publish and monitor your app](https://developer.android.com/studio/publish)











