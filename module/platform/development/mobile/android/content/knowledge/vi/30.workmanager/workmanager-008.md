# Gắn tác vụ với đúng tài khoản thay vì đọc tài khoản đang mở

Ứng dụng sổ tay Android cho phép một người dùng đăng nhập **hai tài khoản A và B** trên cùng thiết bị. Lúc đang mở tài khoản **A**, người học sửa ghi chú `note-17` trong chế độ offline. Ứng dụng lưu nội dung vào **Room** và tạo một tác vụ đồng bộ bằng **WorkManager**. Trong lúc chờ có mạng, người học chuyển sang tài khoản **B**.

Một lỗi nghiêm trọng có thể xảy ra nếu Worker chạy muộn và gọi `sessionRepository.currentAccount()` để quyết định tài khoản cần đồng bộ. Tác vụ vốn được tạo cho A có thể đọc outbox của B, gửi ghi chú A bằng token B, đưa bản ghi lên sai tài khoản hoặc xóa nhầm hàng chờ. Kể cả khi server từ chối, lỗi vẫn gây retry sai, mất trạng thái đồng bộ và có nguy cơ lộ dữ liệu.

Bài thuộc chương **WorkManager** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức trạng thái với **ViewModel/luồng dữ liệu**, lưu trữ bằng **Room**, đồng bộ khi mất mạng và xử lý nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Chủ đề trọng tâm là **gắn một tác vụ nền với chủ sở hữu tài khoản đã chọn lúc tạo tác vụ**, thay vì đọc tài khoản đang được giao diện hiển thị vào thời điểm Worker thực thi.

> **Bất biến an toàn:** Tác vụ đồng bộ được tạo cho **A** chỉ được đọc dữ liệu thuộc **A** và chỉ được sử dụng danh tính/ủy quyền hợp lệ của **A**. Nếu hiện không thể xác thực A theo chính sách sản phẩm, hãy **giữ công việc chờ và dừng an toàn**, tuyệt đối không mượn token hay dữ liệu của B.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tài khoản đang mở trên UI**, **tài khoản sở hữu lệnh đồng bộ** và **thông tin xác thực được phép dùng**.
2. Giải thích vì sao `WorkManager` có thể chạy sau khi màn Compose đóng, người dùng đổi tài khoản, tiến trình bị hủy hoặc thiết bị khởi động lại.
3. Đặt **`accountScopeKey` ổn định, không chứa thông tin cá nhân trực tiếp** vào `WorkRequest.inputData` ở thời điểm enqueue; không đọc lại `currentAccount` để chọn chủ tác vụ.
4. Dùng **Room query theo scope** cho outbox, ghi chú và receipt; tránh truy vấn chỉ theo `noteId` khi nhiều tài khoản có thể dùng cùng ID.
5. Lấy **credential theo đúng scope đã được gắn**, không lưu Bearer token/nội dung ghi chú trong WorkManager Data hoặc Work tags.
6. Định nghĩa chính sách rõ khi tài khoản A không còn phiên hợp lệ, bị đăng xuất, bị xóa hoặc bị vô hiệu hóa đồng bộ nền.
7. Sử dụng unique work **theo từng account scope**, phối hợp retry/backoff và cơ chế quét lại outbox để tránh bỏ sót lệnh.
8. Viết kiểm thử tình huống **A enqueue → người dùng chuyển sang B → Worker chạy** và chứng minh không có API/DAO của B được dùng.
9. Nhận ra race liên quan đến chuyển phiên, WorkRequest bị hủy muộn, ACK của lệnh cũ và thay đổi người dùng chưa đồng bộ.

## 2. Tình huống A → B: tác vụ thuộc ai?

Dữ kiện minh họa cho toàn bài:

| Thành phần | Tài khoản A | Tài khoản B |
| --- | --- | --- |
| Local scope key | `scope-A` | `scope-B` |
| Tài khoản remote | `account-A` | `account-B` |
| Ghi chú | `note-17` | `note-17` (ID trùng nhưng **khác chủ**) |
| Nội dung cục bộ | “Học Kotlin Flow” | “Lịch học Compose” |
| Outbox | `R1` chờ gửi | Trống |
| Worker đã enqueue | `sync-scope-A` | Chưa có |
| Token phù hợp | Credential **A** | Credential **B** |

**Timeline:**

~~~text
09:00  UI đang ở tài khoản A.
       Repository lưu note-17 của A vào Room.
       Room outbox có R1(accountScopeKey=scope-A).
       WorkManager nhận work input: scope-A.

09:01  Người học chuyển UI từ A sang B.
       Selected account trên UI đổi thành scope-B.
       Outbox R1 của A vẫn tồn tại.

09:05  Mạng trở lại, WorkManager chạy worker cũ.
       Worker ĐỌC input scope-A (không đọc selected scope-B).
       Kiểm tra scope-A có còn được đồng bộ nền không.
       Nếu có credential A hợp lệ: đọc outbox A và gửi bằng A.
       Nếu không: giữ R1, yêu cầu đăng nhập lại A theo policy.

09:06  Worker ghi kết quả ACK của R1 đúng scope-A vào Room.
       Room Flow của màn A sẽ phản ánh khi mở lại.
       Màn B không bị thay đổi bởi kết quả của A.
~~~

**Hai lựa chọn hợp lệ về chính sách sản phẩm:**

- **Hỗ trợ nhiều tài khoản đồng bộ nền:** A vẫn có credential và người dùng đã cho phép; Worker có thể đồng bộ A ngay khi UI đang hiển thị B.
- **Chỉ cho phép đồng bộ tài khoản đang hoạt động/đã đăng nhập:** khi người dùng chuyển sang B, A chuyển trạng thái tạm dừng; Worker của A **không gửi bằng B**, giữ outbox và chỉ tiếp tục khi A lại được xác thực/cho phép.

Cả hai đều bảo vệ chủ sở hữu tác vụ. Điều **không bao giờ hợp lệ** là “A không còn token thì dùng token của tài khoản đang mở B”.

### Nếu làm sai sẽ xảy ra điều gì?

~~~kotlin
// PHẢN VÍ DỤ: chạy nhiều phút sau khi enqueue.
override suspend fun doWork(): Result {
    val account = sessionRepository.currentAccount() // Có thể là B!
    syncRepository.syncFor(account)
    return Result.success()
}
~~~

`currentAccount()` ở đây mô tả **lựa chọn UI tại thời điểm Worker chạy**, không phải chủ của tác vụ đã tạo. Mã này là một lỗi **identity binding**, không đơn thuần là vấn đề coroutine hoặc race nhỏ.

## 3. Ba loại danh tính không được đánh đồng

| Khái niệm | Ví dụ | Nguồn xác định | Có thể thay đổi giữa enqueue và chạy? |
| --- | --- | --- | --- |
| **Selected account** | UI đang mở `scope-B` | Session/UI state hoặc DataStore lựa chọn | **Có** |
| **Work owner** | Worker được tạo cho `scope-A` | `WorkRequest.inputData` đã chốt ở thời điểm enqueue | **Không tự đổi theo UI** |
| **Authorization identity** | Credential server cấp cho `account-A` | Account-scoped credential provider | Có thể hết hạn/thu hồi, nhưng **không được tráo sang B** |
| **Data owner** | Row `notes`/`outbox` có `scope-A` | Room/Repository | Phải nhất quán với Work owner |
| **Server principal** | Token được server kiểm chứng là A | Backend authentication/authorization | Phải tương thích với tài khoản đích |

**Work owner** là một scope cục bộ ổn định liên kết với account A, **không phải chuỗi token**, email hoặc index vị trí trong dropdown tài khoản. Từ scope đó, Worker cần tìm record tài khoản đã được lưu và credential gắn với chính record đó.

**Selected account** phục vụ việc hiển thị và nhận action của người dùng; nó có thể được lưu trong Preferences DataStore để khôi phục lựa chọn UI. Điều đó **không khiến DataStore selected-account trở thành nguồn quyền sở hữu cho background work đã được tạo từ trước**.

### Bất biến cần kiểm ở từng tầng

1. **WorkManager:** `inputScopeKey = A` và không bị thay bằng lựa chọn UI tại runtime.
2. **Room:** mọi truy vấn/UPDATE/DELETE phải giới hạn theo `accountScopeKey = A`.
3. **Credential:** chỉ lấy token của A, hoặc dừng nếu A không khả dụng.
4. **HTTP API:** server xác thực principal A và kiểm tra A có quyền lên ghi chú đích.
5. **ACK:** chỉ đánh dấu outbox và local revision của A khi có receipt phù hợp.
6. **UI:** màn B chỉ quan sát dữ liệu của B; không hiển thị nội dung A trong danh sách B.

Nếu một tầng quên scope, những tầng khác vẫn nên từ chối dữ liệu không phù hợp — đây là **defense in depth**.

## 4. Kiến trúc gắn Work vào account scope

~~~mermaid
flowchart TD
    U["Compose: chọn tài khoản A, sửa ghi chú"] --> VM["ViewModel: Save action(scope-A)"]
    VM --> R["Repository: Room transaction"]
    R --> N[("notes(accountScopeKey, noteId)")]
    R --> Q[("outbox(accountScopeKey, operationId)")]
    R --> S["SyncScheduler.enqueue(scope-A)"]
    S --> W["WorkManager WorkData(scope-A)"]
    X["UI chuyển sang B"] --> Y["SelectedAccount = scope-B"]
    Y -. "không thay đổi WorkData" .-> W
    W --> C["Account registry tìm scope-A"]
    C --> D{"A còn được phép chạy nền?"}
    D -->|"Có"| A["CredentialResolver.forScope(A)"]
    D -->|"Không"| P["Giữ outbox A + pause/reauth"]
    A --> E["DAO chỉ đọc outbox A"]
    E --> H["HTTPS dùng credential A"]
    H --> K["Server xác thực principal A"]
    K --> T["Repository ACK chỉ scope-A"]
    T --> N
    T --> Q
    N --> FA["Room Flow cho UI A"]
    N --> FB["Room Flow cho UI B theo scope-B"]
~~~

**Không cần mỗi Worker có riêng một ViewModel hoặc một Activity.** Worker là tác vụ bền vững thuộc data/domain layer; khi app không hiện UI, nó vẫn có thể thực hiện nhiệm vụ theo WorkManager. ViewModel chỉ đưa action người dùng đến Repository/coordinator, và thu thập Room Flow khi UI đang hiển thị.

Có thể lưu dữ liệu nhiều tài khoản trong **một database có cột scope** hoặc trong **database riêng từng tài khoản**. Cả hai đều khả thi nhưng phải nhất quán. Bài này dùng **một Room database được phân vùng theo `accountScopeKey`** để làm rõ các câu truy vấn bảo vệ dữ liệu.

## 5. Thiết kế accountScopeKey: ổn định nhưng không phải bí mật

`accountScopeKey` là **khóa cục bộ ánh xạ đến tài khoản**. Trong ví dụ học tập dùng `scope-A` và `scope-B`; trong sản phẩm có thể tạo một UUID ngẫu nhiên cho mỗi account profile đã được xác thực, lưu ổn định trong Room hoặc một kho riêng được quản lý.

Các yêu cầu:

- **Ổn định:** Worker được tạo hôm nay và chạy sau nhiều giờ vẫn nhận ra đúng profile.
- **Duy nhất giữa các profile:** không dùng một số thứ tự như `currentAccountIndex = 0`; thứ tự dropdown có thể thay đổi.
- **Không trực tiếp chứa PII:** tránh dùng email/số điện thoại/tên người học làm work name hoặc tag.
- **Không phải credential:** scope key không trao quyền truy cập server; token vẫn cần lấy đúng account và được server kiểm tra.
- **Được quản lý vòng đời:** khi account bị gỡ, cần chính sách với WorkRequest cũ và outbox, không tự map lại scope key sang một account khác.
- **Không tái sử dụng cho principal khác:** nếu tài khoản bị xóa rồi profile mới chiếm “slot” cũ, Work của profile trước tuyệt đối không được chuyển sang profile mới.

**Một UUID không tự bảo đảm ẩn danh tuyệt đối:** nếu scope key được đưa vào hệ thống telemetry và liên kết với lịch sử hoạt động, nó vẫn có thể trở thành định danh giả danh. Chỉ dùng cho ranh giới kỹ thuật cần thiết, giới hạn log/tag/tracking.

### WorkData chỉ giữ thông số định tuyến nhỏ

~~~kotlin
import androidx.work.Data
import androidx.work.workDataOf

private const val KEY_ACCOUNT_SCOPE = "account_scope_key"

fun workInputFor(scopeKey: String): Data {
    require(scopeKey.isNotBlank())
    return workDataOf(KEY_ACCOUNT_SCOPE to scopeKey)
}
~~~

**Không đưa vào `Data`:**

- Access/refresh token hoặc cookie.
- Content/title của ghi chú hoặc dữ liệu đính kèm.
- Raw JSON body để retry.
- Email, tên tài khoản hoặc số điện thoại.
- Danh sách hàng trăm ID ghi chú hay file bytes.

`Data` có giới hạn kích thước và được WorkManager lưu cùng metadata tác vụ. Nó chỉ nên tham chiếu **một scope opaque**, còn dữ liệu cần đồng bộ ở **Room/outbox**. Nếu scope có yếu tố nhạy cảm, cần chọn định danh cục bộ phù hợp và tuân thủ chính sách dữ liệu.

## 6. Room: mọi row được phân vùng theo tài khoản

Đối với ứng dụng có thể chứa cùng `noteId` tại hai tài khoản, **khóa chỉ gồm `noteId` không còn đủ**. Ta dùng khóa chính kết hợp `(accountScopeKey, noteId)` và tương tự cho outbox.

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountScopeKey", "noteId"],
    indices = [Index(value = ["accountScopeKey", "updatedAtMillis"])]
)
data class NoteEntity(
    val accountScopeKey: String,
    val noteId: String,
    val title: String,
    val content: String,
    val updatedAtMillis: Long,
    val localRevision: Long,
    val syncedLocalRevision: Long,
    val serverRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountScopeKey", "operationId"],
    indices = [Index(value = ["accountScopeKey", "state", "createdAtMillis"])]
)
data class OutboxEntity(
    val accountScopeKey: String,
    val operationId: String,
    val noteId: String,
    val payloadJson: String,
    val targetLocalRevision: Long,
    val state: String,             // PENDING, NEEDS_AUTH, BLOCKED
    val createdAtMillis: Long
)
~~~

**Hai điểm thiết kế quan trọng:**

1. `note-17` có thể tồn tại ở cả A và B. Khóa kết hợp bảo vệ chúng khỏi overwrite lẫn nhau trong Room.
2. Outbox chứa snapshot command và operation ID để retry an toàn. Dù mã `R1` có trùng giữa A và B (trong bài học), khóa kết hợp vẫn phân vùng. Trong sản phẩm, operation ID nên là định danh đủ duy nhất, ví dụ UUID.

Mã trên **chưa bao gồm account registry, foreign keys, mã hóa và migrations** để giữ ví dụ tập trung vào binding; hệ thống thật nên bổ sung ràng buộc tham chiếu và bảo đảm một outbox row chỉ trỏ đến note **trong cùng scope**.

### DAO luôn nhận scope tường minh

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotebookDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE accountScopeKey = :scope
        ORDER BY updatedAtMillis DESC
        """
    )
    fun observeNotes(scope: String): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountScopeKey = :scope AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getNote(scope: String, noteId: String): NoteEntity?

    @Query(
        """
        SELECT * FROM note_outbox
        WHERE accountScopeKey = :scope AND state = 'PENDING'
        ORDER BY createdAtMillis, operationId
        LIMIT 1
        """
    )
    suspend fun nextPending(scope: String): OutboxEntity?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOutbox(item: OutboxEntity)

    @Query(
        """
        UPDATE notes
        SET syncedLocalRevision = :revision,
            serverRevision = :serverRevision
        WHERE accountScopeKey = :scope
          AND noteId = :noteId
          AND localRevision = :revision
          AND syncedLocalRevision <= :revision
        """
    )
    suspend fun confirmIfCurrent(
        scope: String,
        noteId: String,
        revision: Long,
        serverRevision: Long
    ): Int

    @Query(
        """
        DELETE FROM note_outbox
        WHERE accountScopeKey = :scope
          AND operationId = :operationId
        """
    )
    suspend fun deleteOutbox(scope: String, operationId: String): Int

    @Query(
        """
        UPDATE note_outbox SET state = 'NEEDS_AUTH'
        WHERE accountScopeKey = :scope AND state = 'PENDING'
        """
    )
    suspend fun pauseForAuthentication(scope: String): Int

    @Query(
        """
        SELECT COUNT(*) FROM note_outbox
        WHERE accountScopeKey = :scope AND state IN ('PENDING','NEEDS_AUTH','BLOCKED')
        """
    )
    fun observeOutstanding(scope: String): Flow<Int>
}
~~~

**Phản ví dụ cần tránh:**

~~~kotlin
// SAI nếu noteId trùng giữa các tài khoản.
@Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
suspend fun getNoteWithoutScope(noteId: String): NoteEntity?

// SAI: xóa R1 mà không kiểm chủ sở hữu.
@Query("DELETE FROM note_outbox WHERE operationId = :operationId")
suspend fun deleteCommandWithoutScope(operationId: String): Int
~~~

Một truy vấn không có scope có thể hoạt động trong demo một tài khoản, rồi trở thành lỗi khi người dùng bổ sung B. Vì vậy đặt account scope trong **DAO contract**, không chỉ kiểm bằng một `if` trên UI.

### Account registry phải giữ ánh xạ ổn định

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "account_scopes")
data class AccountScopeEntity(
    @PrimaryKey val scopeKey: String,
    val remotePrincipalId: String,
    val backgroundSyncAllowed: Boolean
)
~~~

Tài khoản remote ở đây là định danh server do backend cấp/kiểm chứng, không phải “current user email” lấy từ màn hình. Cách lưu registry và credential phải được thiết kế theo bảo mật; **không lưu access token thô trong Entity này**.

## 7. Lưu thay đổi cục bộ và outbox trong cùng transaction

Giả sử người dùng A đang mở ghi chú `note-17`. Khi bấm Save, ViewModel gửi **scope được xác định tại action** và ID note đến Repository. Repository cần bảo đảm **đúng chủ** trong transaction.

~~~kotlin
import androidx.room.withTransaction

class NotebookWriteRepository(
    private val db: NotebookDatabase,
    private val dao: NotebookDao,
    private val nowMillis: () -> Long,
    private val newOperationId: () -> String,
    private val serializeCommand: (SaveNoteCommand) -> String
) {
    suspend fun save(
        scope: String,
        noteId: String,
        newText: String
    ): String = db.withTransaction {
        val note = requireNotNull(dao.getNote(scope, noteId)) {
            "Không tìm thấy ghi chú trong tài khoản này"
        }
        val revision = note.localRevision + 1L
        val operationId = newOperationId()

        val command = SaveNoteCommand(
            operationId = operationId,
            noteId = noteId,
            targetLocalRevision = revision,
            expectedServerRevision = note.serverRevision,
            newContent = newText
        )

        dao.updateNote(
            note.copy(
                content = newText,
                updatedAtMillis = nowMillis(),
                localRevision = revision
            )
        )

        dao.insertOutbox(
            OutboxEntity(
                accountScopeKey = scope,
                operationId = operationId,
                noteId = noteId,
                payloadJson = serializeCommand(command),
                targetLocalRevision = revision,
                state = "PENDING",
                createdAtMillis = nowMillis()
            )
        )
        operationId
    }
}

data class SaveNoteCommand(
    val operationId: String,
    val noteId: String,
    val targetLocalRevision: Long,
    val expectedServerRevision: Long?,
    val newContent: String
)
~~~

DAO có thêm một hàm:

~~~kotlin
@Update
suspend fun updateNote(note: NoteEntity)
~~~

Đặt `updateNote` **bên trong `NotebookDao`**. `NotebookDatabase` là database Room chứa `NoteEntity`, `OutboxEntity` và `AccountScopeEntity`, cung cấp DAO để `db.withTransaction` hoạt động; database class hoàn chỉnh được minh họa ở mục sau.

**Không có việc “ghi xong rồi tự xóa pending vì không có mạng”.** Nếu Room update note thành công nhưng insert outbox lỗi, transaction rollback cả hai. UI chỉ nên báo “Đã lưu trên thiết bị” khi transaction hoàn tất, còn “Đã đồng bộ” chỉ khi server ACK đúng operation và Room cập nhật trạng thái.

### Điều gì xảy ra nếu người dùng đổi tài khoản trong lúc Save?

`scope` được truyền theo **action và bản ghi đang chỉnh**, không đọc lại một biến `currentAccount` giữa transaction. Nếu người dùng đang soạn ghi chú A và điều hướng sang B, Save phải hoặc:

- hoàn tất ở scope A đã được xác định, theo policy lưu bản nháp; hoặc
- bị hủy có kiểm soát trước khi commit, không chuyển note A sang B.

Đây là ranh giới UI/Repository. Một scope có thể được lưu trong ViewModel của màn detail khi màn được mở từ navigation route A; **không dùng singleton “selected account hiện giờ” để đổi chủ note trong lúc Save**.

## 8. Tạo WorkRequest riêng cho từng scope

Mỗi WorkRequest phải có **inputData chứa scope đã chọn**, và unique work name cũng được tách theo scope để không hủy/ghi đè công việc của tài khoản khác.

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

private const val KEY_ACCOUNT_SCOPE = "account_scope_key"

class AccountSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(scopeKey: String) {
        require(scopeKey.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<AccountScopedSyncWorker>()
                .setInputData(
                    workDataOf(KEY_ACCOUNT_SCOPE to scopeKey)
                )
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
            "sync-commands-$scopeKey",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

**Ở mã dự án, chỉ định nghĩa `KEY_ACCOUNT_SCOPE` một lần dùng chung** giữa Scheduler và Worker; hai snippet trong bài đặt gần nhau để dễ học, không khai báo lại constant trong cùng file Kotlin.

### Vì sao không dùng một unique work cho tất cả tài khoản?

~~~kotlin
// PHẢN VÍ DỤ: scope A và B cùng tên work.
workManager.enqueueUniqueWork(
    "sync-all-notes",
    ExistingWorkPolicy.REPLACE,
    request
)
~~~

Tài khoản B có thể thay thế work của A; nếu input scope B được gắn sau đó, R1 của A vẫn trong Room nhưng không còn được lên lịch. **REPLACE** còn có thể hủy Worker đang chạy, tạo race với request đã ra mạng. Cùng tên work cho tất cả tài khoản chỉ phù hợp nếu thiết kế có **một coordinator rõ ràng quản lý từng scope** và mỗi bước luôn kiểm quyền; không thể chỉ đổi input và hy vọng WorkManager tự giải quyết account boundary.

### KEEP cũng chưa đủ bảo đảm hàng đợi được xử lý hết

`ExistingWorkPolicy.KEEP` tránh tạo nhiều work trùng trong lúc một unique work chưa kết thúc. Tuy nhiên:

1. Worker cho A gần kết thúc và đã đọc outbox rỗng.
2. Repository commit R2 mới của A rồi gọi `requestSync(A)`.
3. WorkManager vẫn coi work cũ **đang active**, nên KEEP không tạo work thứ hai.
4. Worker cũ kết thúc ngay sau đó. **R2 có thể bị bỏ lại pending nếu không có lượt quét bổ sung.**

Vì vậy, cần **reconcile/schedule** khi app khởi động, khi phiên được khôi phục, sau các lượt xử lý và theo chính sách nhu cầu dữ liệu. WorkManager là bộ lập lịch, còn **Room outbox** mới là nguồn sự thật của lệnh chưa gửi.

## 9. WorkManager đọc scope từ inputData, không từ UI

Trong `CoroutineWorker`, lấy scope đã gắn khi enqueue:

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class AccountScopedSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: AccountScopedSyncEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val scope = inputData.getString(KEY_ACCOUNT_SCOPE)
            ?: return Result.failure()

        if (scope.isBlank()) {
            return Result.failure()
        }

        return try {
            when (engine.runOneBatch(scope)) {
                ScopedRunResult.AllDone ->
                    Result.success()

                ScopedRunResult.RetryLater ->
                    Result.retry()

                ScopedRunResult.NeedsSignIn,
                ScopedRunResult.Paused ->
                    Result.success()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            // Tình huống mạng mơ hồ; command vẫn ở Room.
            Result.retry()
        }
    }
}

sealed interface ScopedRunResult {
    data object AllDone : ScopedRunResult
    data object RetryLater : ScopedRunResult
    data object NeedsSignIn : ScopedRunResult
    data object Paused : ScopedRunResult
}
~~~

**Giải thích ranh giới:**

- `scope` lấy từ `inputData` và **không bị ghi đè** bằng `sessionRepository.currentAccount()`.
- `Result.success()` ở `NeedsSignIn` hoặc `Paused` chỉ có nghĩa **lượt Worker kết thúc bình thường**; nó **không xác nhận outbox đã đồng bộ**. Engine phải giữ trạng thái PENDING/NEEDS_AUTH; khi người dùng xác thực lại A hoặc bật sync, coordinator mới schedule lại.
- `Result.retry()` dành cho lỗi tạm thời và có backoff; không retry vô hạn cho một account đã bị xóa/không còn credential.
- Missing/blank scope là **lỗi cấu hình WorkRequest**, không được fallback sang B. Khi xử lý lỗi, dùng chẩn đoán enum an toàn; đừng log nội dung ghi chú, token hoặc raw account principal.
- `AccountScopedSyncWorker` dùng constructor tùy biến nên cần **WorkerFactory/DI**. WorkManager mặc định không tự tạo được tham số `engine`; ở dự án Hilt có thể dùng cấu hình WorkerFactory/Hilt Worker tương ứng.

**Quan trọng:** Worker có thể bị hủy khi constraints thay đổi hoặc WorkManager stop. Code network và DAO phải hợp tác với cancellation, không nuốt `CancellationException` rồi tuyên bố thành công. Không có cách đảm bảo việc hủy sẽ thu hồi một HTTP request đã được server commit; vì vậy **idempotency key và outbox ACK** vẫn cần thiết.

## 10. Account-scoped credential resolver: không có “fallback sang tài khoản hiện tại”

Một ứng dụng nhiều tài khoản cần **credential store keyed by account scope**, không chỉ có một thuộc tính toàn cục `currentAccessToken`.

Hợp đồng tối thiểu:

~~~kotlin
sealed interface CredentialResolution {
    class Ready(val credentials: ScopedCredentials) :
        CredentialResolution

    data object NeedsSignIn : CredentialResolution
    data object Disabled : CredentialResolution
}

// Dùng class thay vì data class để tránh tự sinh
// toString() bao gồm accessToken.
class ScopedCredentials(
    val scopeKey: String,
    val remotePrincipalId: String,
    val accessToken: String
)

interface ScopedCredentialResolver {
    suspend fun resolveFor(
        account: AccountScopeEntity
    ): CredentialResolution
}
~~~

**Điều không được làm:** `resolveFor(A)` thất bại rồi lấy `sessionRepository.currentToken()` vì UI đang mở B. Dòng fallback đó đổi chủ request mà không có hành động ủy quyền hợp lệ. Đúng hơn:

- Nếu A đã đăng nhập và sản phẩm cho phép đồng bộ nền A: resolver trả `Ready` với credential **A**.
- Nếu A hết hạn nhưng có refresh credential gắn với A: resolver có thể làm mới **đúng A** theo chính sách; không dùng refresh token B.
- Nếu A đã logout hoặc người dùng tắt đồng bộ nền: resolver trả `NeedsSignIn`/`Disabled`, Worker **không gửi**, outbox còn chờ.
- Nếu account scope bị xóa hoặc không khớp principal đã ghi ở registry: không dùng identity nào khác để thay thế.

**Một scope key là tham số định tuyến, không phải giấy phép truy cập.** Dù code client bị lỗi, server phải kiểm tra Bearer token thuộc principal nào và principal đó có quyền ghi vào tài nguyên đích.

### Tại sao không truyền access token trong WorkRequest?

`WorkManager.Data` được lưu để công việc có thể tồn tại qua process death. Nếu đưa token vào Data, một credential có thể:

- tồn tại lâu hơn phiên đăng nhập hoặc vòng đời rotation;
- xuất hiện khi debug WorkInfo hoặc trong crash/report không được kiểm soát;
- khó cập nhật sau khi token bị revoke/refresh;
- bị giữ ngoài nơi lưu credential do đội bảo mật thiết kế.

**Work chỉ cần biết “được giao cho A”**. Khi nó chạy, credential provider lấy thông tin xác thực còn hợp lệ **cho A** theo chính sách app và backend. Nếu token thay đổi sau lúc enqueue, Worker vẫn là của A, nhưng dùng token A được cấp mới — điều này không phá binding.

Không tự coi DataStore Preferences hay Room là kho “an toàn tuyệt đối” cho token. Cần xem xét mã hóa, Android Keystore và chính sách lưu/thu hồi credential theo threat model của sản phẩm. Trong bài, chi tiết storage của token được ẩn sau `ScopedCredentialResolver` để tập trung vào WorkManager.

## 11. Tầng HTTP nhận danh tính A một cách tường minh

Một `RetrofitService` dùng chung vẫn có thể phục vụ nhiều tài khoản, nhưng **thông tin xác thực phải được truyền theo request/command**, hoặc client phải được cấu hình riêng theo scope. Không để authentication interceptor đọc `currentAccount` mutable singleton.

Ví dụ một endpoint nhận command từ outbox:

~~~kotlin
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class SyncReceiptDto(
    val operationId: String,
    val noteId: String,
    val remotePrincipalId: String,
    val appliedServerRevision: Long
)

interface NoteSyncApi {
    @POST("v1/note-commands")
    suspend fun upload(
        @Header("Authorization") bearer: String,
        @Header("Idempotency-Key") operationId: String,
        @Body body: RequestBody
    ): Response<SyncReceiptDto>
}
~~~

Sender có thể dùng interface riêng:

~~~kotlin
sealed interface UploadOutcome {
    data class Accepted(
        val receipt: SyncReceiptDto
    ) : UploadOutcome

    data object Retryable : UploadOutcome
    data object NeedsSignIn : UploadOutcome
    data object Conflict : UploadOutcome
    data object Rejected : UploadOutcome
}

interface AccountBoundTransport {
    suspend fun send(
        credentials: ScopedCredentials,
        command: OutboxEntity
    ): UploadOutcome
}
~~~

Một triển khai Retrofit dùng đúng credential đã resolve:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody

class RetrofitAccountBoundTransport(
    private val api: NoteSyncApi
) : AccountBoundTransport {

    override suspend fun send(
        credentials: ScopedCredentials,
        command: OutboxEntity
    ): UploadOutcome {
        check(credentials.scopeKey == command.accountScopeKey)

        val payload = command.payloadJson.toRequestBody(
            "application/json; charset=utf-8".toMediaType()
        )

        val response = try {
            api.upload(
                bearer = "Bearer " + credentials.accessToken,
                operationId = command.operationId,
                body = payload
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            // Outcome chưa chắc: server có thể đã commit.
            return UploadOutcome.Retryable
        }

        if (response.isSuccessful) {
            val receipt = response.body()
                ?: return UploadOutcome.Rejected
            return UploadOutcome.Accepted(receipt)
        }

        return when (response.code()) {
            401 -> UploadOutcome.NeedsSignIn
            409 -> UploadOutcome.Conflict
            408, 429, in 500..599 ->
                UploadOutcome.Retryable
            else -> UploadOutcome.Rejected
        }
    }
}
~~~

**Hợp đồng quan trọng:**

- `@Header("Authorization")` nhận token **theo scope của command**; tuyệt đối không dùng token B để gửi command A. Nếu dự án dùng OkHttp interceptor thêm token, nó phải resolve theo **request-scoped auth context**, không dựa vào selected-account singleton.
- `Idempotency-Key` là ID của operation đã lưu bền vững; retry không tạo ID mới. Tình huống server đã commit mà ACK mất vẫn có thể xảy ra.
- Client kiểm `credential.scopeKey == command.accountScopeKey` **trước request**; đồng thời server vẫn phải xác thực principal, quyền ghi note và idempotency scope.
- Nếu server trả 401, không tự đổi credential sang B; đánh dấu A cần đăng nhập/refresh theo policy.
- Nếu server trả 409, phải phân biệt revision conflict với idempotency-key mismatch qua hợp đồng lỗi typed; không cho rằng mọi 409 đều retry được.
- `UploadOutcome.Rejected` trong mã đơn giản biểu thị lỗi cần phân tích. Bản production cần error model được định nghĩa và trạng thái blocked được persist để outbox không lặp vô hạn.
- Một số lỗi serialization/deserialization không phải `IOException`; cần xử lý riêng theo hợp đồng API, không bắt mọi `Exception` rồi thử lại mù.
- **Không bật body/headers logging trên dữ liệu người dùng thật**, không in token, payload hoặc `Throwable.message` tùy ý.

**Server là ranh giới quyết định quyền:** client gửi token A không đủ để ghi vào mọi `noteId`. Backend phải xác minh tài nguyên thuộc A (hoặc A có quyền hợp lệ) và từ chối token B truy cập tài liệu A, bất kể client gắn `accountScopeKey` thế nào.

## 12. SyncEngine luôn ràng buộc registry, outbox, credential và ACK

Có thể thiết kế engine theo thứ tự:

~~~text
Worker.inputData → scope-A
    ↓
AccountRegistry.get(scope-A)
    ↓
A có backgroundSyncAllowed?
    ├─ Không → PAUSED, giữ outbox
    └─ Có
         ↓
CredentialResolver.forScope(account A)
    ├─ Missing/revoked → NEEDS_SIGN_IN, giữ outbox
    └─ Ready → verify scope/principal
         ↓
NotebookDao.nextPending(scope-A)
         ↓
Transport.send(credential A, command của A)
    ├─ Timeout/503 → retry R1 của A
    ├─ 401 → giữ R1 của A, needs auth
    ├─ 409 → giữ R1, xử lý conflict
    └─ Receipt hợp lệ
         ↓
Room transaction:
  ACK đúng scope-A, đúng operationId, đúng noteId,
  chỉ xác nhận localRevision đã gửi
         ↓
Room Flow(scope-A) phát kết quả.
~~~

### DAO bổ sung cho registry và ACK

~~~kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface AccountScopeDao {
    @Query(
        "SELECT * FROM account_scopes WHERE scopeKey = :scope LIMIT 1"
    )
    suspend fun find(scope: String): AccountScopeEntity?

    @Query(
        """
        SELECT backgroundSyncAllowed FROM account_scopes
        WHERE scopeKey = :scope LIMIT 1
        """
    )
    suspend fun isBackgroundAllowed(scope: String): Boolean?
}
~~~

Thêm hai phép truy vấn sau vào **`NotebookDao`** ở mục 6:

~~~kotlin
@Query(
    """
    SELECT * FROM note_outbox
    WHERE accountScopeKey = :scope AND operationId = :operationId
    LIMIT 1
    """
)
suspend fun findOutbox(
    scope: String,
    operationId: String
): OutboxEntity?

@Query(
    """
    UPDATE note_outbox SET state = 'BLOCKED'
    WHERE accountScopeKey = :scope AND operationId = :operationId
    """
)
suspend fun markBlocked(scope: String, operationId: String): Int
~~~

Định nghĩa Room database trong ví dụ:

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxEntity::class,
        AccountScopeEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notebookDao(): NotebookDao
    abstract fun accountScopeDao(): AccountScopeDao
}
~~~

`version = 1` dùng cho một **schema bài học mới**. Nếu sản phẩm đã phát hành database, phải cung cấp Room migration đúng từ schema cũ, không đặt lại version thành 1 và không dùng destructive fallback làm mất pending outbox.

### ACK chỉ cập nhật đúng bản ghi A, đúng revision

~~~kotlin
import androidx.room.withTransaction

class ScopedAcknowledger(
    private val db: NotebookDatabase,
    private val dao: NotebookDao
) {
    suspend fun acknowledge(
        scope: AccountScopeEntity,
        command: OutboxEntity,
        receipt: SyncReceiptDto
    ) {
        require(command.accountScopeKey == scope.scopeKey)
        require(receipt.operationId == command.operationId)
        require(receipt.noteId == command.noteId)
        require(receipt.remotePrincipalId == scope.remotePrincipalId)
        require(receipt.appliedServerRevision > 0L)

        db.withTransaction {
            val stored = dao.findOutbox(
                scope.scopeKey,
                command.operationId
            ) ?: return@withTransaction

            check(stored.accountScopeKey == scope.scopeKey)
            check(stored.payloadJson == command.payloadJson)
            check(
                stored.targetLocalRevision ==
                    command.targetLocalRevision
            )

            // Chỉ xác nhận revision hiện đang đúng với command.
            // Nếu user sửa tiếp (revision lớn hơn), không ghi đè
            // trạng thái synced của nội dung mới.
            dao.confirmIfCurrent(
                scope = scope.scopeKey,
                noteId = command.noteId,
                revision = command.targetLocalRevision,
                serverRevision = receipt.appliedServerRevision
            )

            dao.deleteOutbox(
                scope.scopeKey,
                command.operationId
            )
        }
    }
}
~~~

Đoạn mã minh họa ACK của một command có kết quả thành công. Nếu note đã tăng từ local revision 7 lên 8 trong lúc R1 của A đang gửi, `confirmIfCurrent` không đánh dấu revision 8 là đã đồng bộ. Tuy nhiên, ứng dụng thực cần lưu **metadata server ACK của R1** để quyết định base revision của R2; chỉ xóa outbox R1 mà không cập nhật thông tin phụ có thể khiến R2 dùng revision server lỗi thời. Điều này phải được thiết kế riêng trong data layer, không đẩy vào Compose.

**Một receipt không đúng scope, note ID hay principal không được phép xóa row**, kể cả HTTP code là 200. Backend có thể đã áp dụng thao tác; client cần giữ nguyên command và reconcile theo idempotency key thay vì tạo command mới dưới danh tính khác.

### Engine xử lý một lô hữu hạn

~~~kotlin
class AccountScopedSyncEngine(
    private val scopeDao: AccountScopeDao,
    private val notebookDao: NotebookDao,
    private val credentials: ScopedCredentialResolver,
    private val transport: AccountBoundTransport,
    private val acknowledger: ScopedAcknowledger
) {
    suspend fun runOneBatch(scopeKey: String): ScopedRunResult {
        val owner = scopeDao.find(scopeKey)
            ?: return ScopedRunResult.Paused

        if (!owner.backgroundSyncAllowed) {
            return ScopedRunResult.Paused
        }

        val resolution = credentials.resolveFor(owner)
        val auth = when (resolution) {
            is CredentialResolution.Ready ->
                resolution.credentials

            CredentialResolution.NeedsSignIn -> {
                notebookDao.pauseForAuthentication(scopeKey)
                return ScopedRunResult.NeedsSignIn
            }

            CredentialResolution.Disabled ->
                return ScopedRunResult.Paused
        }

        check(auth.scopeKey == owner.scopeKey)
        check(auth.remotePrincipalId == owner.remotePrincipalId)

        repeat(20) {
            // Không đổi sang scope B nếu UI switch trong lúc chạy.
            if (scopeDao.isBackgroundAllowed(scopeKey) != true) {
                return ScopedRunResult.Paused
            }

            val command = notebookDao.nextPending(scopeKey)
                ?: return ScopedRunResult.AllDone

            check(command.accountScopeKey == scopeKey)

            when (val result = transport.send(auth, command)) {
                is UploadOutcome.Accepted -> {
                    acknowledger.acknowledge(
                        scope = owner,
                        command = command,
                        receipt = result.receipt
                    )
                }

                UploadOutcome.Retryable ->
                    return ScopedRunResult.RetryLater

                UploadOutcome.NeedsSignIn -> {
                    notebookDao.pauseForAuthentication(scopeKey)
                    return ScopedRunResult.NeedsSignIn
                }

                UploadOutcome.Conflict,
                UploadOutcome.Rejected -> {
                    notebookDao.markBlocked(
                        scopeKey,
                        command.operationId
                    )
                    return ScopedRunResult.Paused
                }
            }
        }

        // Có thể còn outbox sau 20 item.
        // Coordinator phải có continuation/scheduling bù.
        return ScopedRunResult.RetryLater
    }
}
~~~

**Đây là ví dụ học thuật để cho thấy account binding xuyên suốt**, không phải sync engine production đầy đủ. Bổ sung thực tế cần có:

- **Kiểm tra account còn quyền theo chính sách ngay trước yêu cầu mạng**, không chỉ trước lô; resolver có thể phải lấy token mới khi hết hạn, và logout có thể làm token bị revoke ngay lúc chạy.
- **Hỗ trợ cancellation**: engine không bắt và nuốt `CancellationException`, transport cũng phải giữ cancellation.
- **Giới hạn concurrent worker**/lease của outbox nếu có nhiều process hoặc lệnh cùng note; bên server vẫn cần idempotency theo operation ID.
- **Sai hợp đồng receipt** phải chuyển thành trạng thái lỗi an toàn và không bị nuốt khiến Worker cứ chạy lại mãi; ở ví dụ `require(...)` có thể ném exception cho lập trình viên thấy bug, bản production cần chuyển thành lỗi typed/monitoring không lộ dữ liệu.
- **Retry concurrency và ACK race:** cần checkpoint operation/revision, xét quan hệ lệnh R1/R2. Nếu Scope bị xóa giữa API và ACK, transaction ACK phải có chính sách an toàn tương ứng.
- **WorkManager continuation sau batch** không nên dựa mãi vào `Result.retry()` với backoff nếu backlog lớn cần xử lý nhanh; có thể lên lịch work mới theo cơ chế điều phối đã kiểm chứng.
- **Thao tác I/O và token:** engine lấy auth ở đầu batch nên token có thể hết hạn giữa lượt; cần refresh A và retry cùng command, không fallback B.
- **NEEDS_AUTH** trong DAO làm lệnh không còn thuộc `nextPending`. Khi A đăng nhập lại, use case phải đổi state `NEEDS_AUTH → PENDING` theo policy rồi schedule A; nếu không nó có thể bị bỏ quên vĩnh viễn.

Nếu `AccountScopeEntity` bị xóa giữa lúc Worker đang chạy và chưa gửi, worker cần dừng. **Không thể thu hồi một HTTP request đã gửi và đã commit ở server** chỉ bằng `cancelUniqueWork`; các yêu cầu bảo mật đăng xuất phải được bảo đảm thêm bởi chính sách token/server.

## 13. Chuyển tài khoản và logout là hai hành động khác nhau

Không phải mọi lần chuyển khỏi màn A đều có nghĩa credential A phải bị thu hồi. Cần định nghĩa chính sách theo sản phẩm và sự đồng ý của người dùng.

| Hành động | Outbox A | Work của A | Credential A | Hành vi hợp lệ |
| --- | --- | --- | --- | --- |
| Chuyển UI từ A sang B, hỗ trợ multi-account background | Giữ | Có thể chạy | A vẫn được phép dùng | Sync A bằng A; B không bị ảnh hưởng |
| Chuyển UI sang B, chính sách chỉ sync tài khoản đang mở | Giữ | Pause/cancel phù hợp | A có thể bị vô hiệu hóa sử dụng nền | Chờ A được chọn/ủy quyền lại |
| Logout A, giữ bản nháp offline theo policy | Giữ với quyền truy cập được kiểm soát | Cancel/pause | Revoke/xóa token A | Chờ A đăng nhập lại, không gửi bằng B |
| Logout A, người dùng chọn xóa dữ liệu cục bộ | Theo xác nhận và chính sách dữ liệu | Hủy work A | Revoke token A | Xóa dữ liệu A có kiểm soát, cảnh báo pending |
| Xóa profile A khỏi app | Theo lựa chọn/retention chính sách | Hủy work A | Xóa credentials A | Không ánh xạ scope-A sang profile mới |
| Token A tự hết hạn | Giữ | Có thể reauth/refresh A hoặc pause | Token A hết hiệu lực | Không dùng token B |
| Account A bị server khóa quyền | Giữ hoặc xử lý theo chính sách quyền/privacy | Dừng request không hợp lệ | A bị từ chối | Hiển thị cần xử lý, không retry vô hạn |

**Logout không nhất thiết đồng nghĩa xóa hết ghi chú**, nhưng cũng không được mặc định giữ dữ liệu nhạy cảm mà không có thông tin và quyền truy cập phù hợp. Phải có chính sách rõ: nếu người dùng chọn xóa tài khoản cục bộ, giải thích **những thay đổi chưa được đồng bộ có thể mất** và thực hiện xóa sau xác nhận thích hợp. Nếu giữ bản nháp để đăng nhập lại, ngăn B truy cập được chúng.

### Hủy đúng unique work của A

~~~kotlin
import androidx.work.WorkManager

fun cancelSyncForScope(
    workManager: WorkManager,
    scopeKey: String
) {
    workManager.cancelUniqueWork(
        "sync-commands-$scopeKey"
    )
}
~~~

**Không dùng `cancelAllWork()`** khi người dùng chỉ logout A, vì có thể làm ngừng công việc B hoặc các tác vụ nền không liên quan. Sau cancel, vẫn cần cập nhật trạng thái account/credential để Worker đang chạy **không được phép gửi tiếp A** theo chính sách.

**Cancellation là best effort đối với request đang thực thi:** nếu A đã gửi command và server commit trước khi logout, cancel local không xóa tác động đã xảy ra. Khi A đăng nhập lại, ứng dụng phải đối chiếu receipt/outbox đúng A, không tạo lệnh mới chỉ vì ACK cũ bị mất.

## 14. Race giữa chọn tài khoản, Worker chạy và thay đổi phiên

Ba race phổ biến:

### Race 1 — UI đổi sang B trước Worker bắt đầu

- WorkData vẫn ghi `scope-A`.
- Registry và credential resolver được hỏi cho `scope-A`.
- Không dùng selected account.
- Nếu A không còn được phép background sync, Worker dừng, outbox A vẫn giữ.

**Kết quả đúng:** Không có request nào dùng token B để xử lý outbox A.

### Race 2 — UI logout A đúng lúc Worker đang upload

- Worker đã lấy credential A trước khi logout.
- Session A bị revoke; nếu request chưa gửi, engine cần kiểm tra permission/session lại.
- Nếu request đã được gửi, WorkManager cancel không đảm bảo server chưa commit.
- Server phải kiểm token/permission, và lệnh phải idempotent.
- Nếu server đã xử lý nhưng client mất ACK, lưu/reconcile đúng operation của A khi quyền lại cho phép.

**Kết quả đúng:** Không chuyển request đang dở sang token B. Khi A bị revoke, không tiếp tục retry vô hạn dưới phiên sai.

### Race 3 — R1 của A được ACK sau khi người học sửa tiếp R2 của A

- R1 có `targetLocalRevision = 7`.
- R2 có `targetLocalRevision = 8`.
- Server ACK R1 không được đặt `syncedLocalRevision = 8`.
- SQL `confirmIfCurrent(... localRevision = 7)` sẽ không chạy khi note đã là revision 8.
- R2 cần tiếp tục theo đúng thứ tự/expected server revision.

**Kết quả đúng:** Binding theo account **và** binding theo operation/revision là hai điều kiện độc lập. Đúng account nhưng xác nhận sai revision vẫn là lỗi mất dữ liệu đồng bộ.

### Race 4 — hai Worker cho cùng account chạy đồng thời

Ngay cả khi dùng unique work name, ứng dụng có thể có migration scheduler, periodic work khác hoặc nhiều process tạo hai workers. Cùng R1 có thể bị gửi hai lần. Cần:

- outbox claim/lease có thời hạn hoặc một coordinator đảm bảo mỗi account/note được xử lý hợp lý;
- server idempotency key và receipt bền vững;
- ACK Room transaction guard;
- phục hồi lease sau crash.

**Unique work theo scope là bước tránh trùng lịch, không phải bảo đảm exactly-once ở server.**

## 15. Quy tắc retry và lỗi ủy quyền cho đúng account

| Kết quả | Account binding có đổi? | Tác vụ và outbox nên làm gì? |
| --- | --- | --- |
| Không có kết nối | **Không** | WorkManager đợi constraint; giữ pending A |
| Timeout/socket reset | **Không** | Retry R1 của A với cùng ID/payload |
| HTTP 503 | **Không** | Backoff; không xóa dữ liệu A |
| HTTP 429 | **Không** | Theo giới hạn tốc độ/Retry-After hợp lệ |
| HTTP 401 cho A | **Không** | Refresh A hoặc chuyển NEEDS_AUTH; không dùng token B |
| HTTP 403 cho A | **Không** | Dừng/đánh dấu quyền cần xử lý theo chính sách |
| HTTP 409 | **Không** | Giải quyết conflict/idempotency lỗi theo mã nghiệp vụ |
| A bị xóa khỏi registry | Không được tìm một account khác | Dừng và dùng quy trình account removal/recovery |
| Credential resolver trả `Ready(B)` cho request A | **Bug nghiêm trọng** | Từ chối trước HTTP; ghi lỗi chẩn đoán an toàn |
| Receipt nhận được thuộc account B | **Không** | Không ACK A; điều tra mismatch |
| HTTP 200 ACK R1 của A, local revision khớp | Không | ACK đúng row A và operation R1 trong Room |
| HTTP 200 ACK R1 của A, A đã sửa R2 | Không | ACK R1, giữ R2 pending |
| Room ACK lỗi sau server commit | Không | R1 vẫn pending; retry idempotent bằng A |

**Chính sách không được đánh đồng “Result.success()” với đã đồng bộ.** `Result.success()` của WorkManager chỉ là trạng thái một WorkRequest đã kết thúc không cần retry tức thì. Nếu tài khoản A đang `NeedsSignIn` thì work có thể kết thúc success trong khi **outbox A vẫn chưa được server ACK**; trạng thái người dùng phải dựa vào Room/outbox, không dựa vào WorkInfo một mình.

## 16. ViewModel/Compose khi đổi tài khoản: không hiển thị lẫn dữ liệu

Binding không chỉ áp dụng cho Worker. Màn Compose cũng phải đổi nguồn đọc Room khi người dùng đổi account, và **không nhấp nháy nội dung A trong màn B** do một `StateFlow` còn giữ snapshot cũ.

Nếu selected account được lưu ở DataStore/SessionStore, ViewModel có thể dùng `flatMapLatest` để chuyển DAO Flow theo scope:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

interface SelectedAccountStore {
    val selectedScope: StateFlow<String>
}

interface ScopedNotesReader {
    fun observeNotes(scope: String): Flow<List<NoteEntity>>
}

data class NoteRowUi(
    val noteId: String,
    val title: String
)

sealed interface ScopedListUiState {
    val scope: String

    data class Loading(
        override val scope: String
    ) : ScopedListUiState

    data class Ready(
        override val scope: String,
        val notes: List<NoteRowUi>
    ) : ScopedListUiState
}

@OptIn(ExperimentalCoroutinesApi::class)
class AccountNotebookViewModel(
    selectedAccountStore: SelectedAccountStore,
    private val reader: ScopedNotesReader
) : ViewModel() {

    val selectedScope: StateFlow<String> =
        selectedAccountStore.selectedScope

    val uiState: StateFlow<ScopedListUiState> =
        selectedScope
            .flatMapLatest { scope ->
                flow<ScopedListUiState> {
                    // Không giữ list của A trong Loading của B.
                    emit(ScopedListUiState.Loading(scope))

                    emitAll(
                        reader.observeNotes(scope).map { notes ->
                            ScopedListUiState.Ready(
                                scope = scope,
                                notes = notes.map {
                                    NoteRowUi(it.noteId, it.title)
                                }
                            )
                        }
                    )
                }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                ScopedListUiState.Loading(
                    selectedScope.value
                )
            )
}
~~~

**Điểm mấu chốt:** `reader.observeNotes(scope)` thực hiện query theo `accountScopeKey`. `flatMapLatest` hủy collection của scope trước khi scope mới được chọn. Một emission đã nằm trong state được chia sẻ có thể còn xuất hiện thoáng qua trong lúc hai StateFlow thay đổi, nên giao diện nên **kiểm scope của dữ liệu với scope đang chọn trước khi render**.

Ví dụ Compose:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AccountNotebookRoute(
    viewModel: AccountNotebookViewModel
) {
    val selected by viewModel.selectedScope
        .collectAsStateWithLifecycle()

    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    if (state.scope != selected) {
        Text("Đang chuyển tài khoản")
        return
    }

    when (val current = state) {
        is ScopedListUiState.Loading ->
            Text("Đang đọc ghi chú đã lưu")

        is ScopedListUiState.Ready -> {
            if (current.notes.isEmpty()) {
                Text("Tài khoản này chưa có ghi chú trên thiết bị")
            } else {
                Text(
                    "Đã tải dữ liệu cục bộ của tài khoản đang chọn"
                )
                // Dự án thật hiển thị LazyColumn với stable noteId keys.
            }
        }
    }
}
~~~

Ví dụ UI tối giản; bản production dùng `stringResource`, hỗ trợ TalkBack, danh sách theo `LazyColumn` và trạng thái lỗi Room. **Không đưa access token vào Compose state** chỉ để hiển thị tài khoản.

### WorkManager không dùng SelectedAccountStore

Cùng một app có thể có:

- **UI:** `selectedScope` là điểm vào để chọn DAO Flow hiển thị.
- **Background job:** `inputData.account_scope_key` là chủ cố định của WorkRequest.
- **Credential:** `ScopedCredentialResolver.resolveFor(scope)` trả auth tương ứng chủ này.

Nếu dùng cùng một biến mutable `selectedScope` cho cả ba nhiệm vụ, luồng nền trở nên phụ thuộc trạng thái người dùng đang nhìn màn nào, đúng điều bài này cần tránh.

## 17. Quan sát tiến độ từng tài khoản mà không nhầm WorkInfo với ACK

WorkManager cung cấp `WorkInfo` (queued, running, succeeded, failed, canceled) giúp theo dõi **trạng thái lập lịch**. Nhưng WorkInfo không phải nguồn sự thật cho việc **server đã xác nhận thay đổi nào**.

Ví dụ:

~~~text
scope-A:
  WorkInfo = SUCCEEDED
  Room outbox = 1 row NEEDS_AUTH
  Kết luận: Lượt Worker kết thúc, A CHƯA đồng bộ.

scope-B:
  WorkInfo = ENQUEUED
  Room outbox = 0 row
  Kết luận: Không có ghi chú B chờ gửi, có thể là
             một work được enqueue trước đó.

scope-A:
  WorkInfo = CANCELLED
  Room outbox = R1 PENDING
  Kết luận: Không được xóa R1; cần policy hủy/khôi phục.
~~~

Do đó một trạng thái đồng bộ hiển thị nên dựa trên:

- Số outbox items của **scope đang chọn**.
- `localRevision` và `syncedLocalRevision` của những note thuộc scope đó.
- Trạng thái `NEEDS_AUTH`/`BLOCKED` được data layer lưu.
- Last-successful-sync metadata **được xác nhận bằng server receipt** theo contract.

`WorkInfo` dùng để chẩn đoán việc lịch nền có được kích hoạt và worker đang chạy; **không được dùng `SUCCEEDED` làm lý do xóa toàn bộ outbox của selected account**.

### Vì sao phải lọc WorkInfo theo scope?

Nếu giao diện B quan sát mọi work của ứng dụng rồi hiển thị “Đang đồng bộ” vì work A đang chạy, người dùng B có thể bị báo nhầm. Tệ hơn, nếu hiển thị tên work/tag chứa email A, ứng dụng có thể rò thông tin về account khác.

Nên tổ chức thông tin UI dưới account-bound repository, không hiển thị tag hoặc raw metadata của WorkManager cho người dùng cuối. Nếu analytics cần đo lường, dùng nhãn loại công việc an toàn như `NOTES_SYNC` và các nhóm kết quả; không log Bearer token, note content hay email.

## 18. Phục hồi sau process death, reboot và schema migration

**WorkManager là cơ chế lập lịch tác vụ bền vững**, nhưng bản thân một WorkRequest không thay thế outbox của Room. Worker có thể được chạy lại sau điều kiện hệ thống thay đổi hoặc tiến trình bị kết thúc. Khi đó:

1. WorkManager đưa `inputData.scopeKey` của WorkRequest đã lưu cho Worker.
2. Worker tìm account record tương ứng trong registry.
3. Worker kiểm scope đó **còn hợp lệ** và được phép đồng bộ theo chính sách.
4. Worker lấy credential **theo scope**, không theo màn mở gần nhất.
5. Worker đọc pending records của cùng scope trong Room.
6. Worker gửi/nhận ACK idempotent và cập nhật Room đúng scope.
7. Khi app mở lại, màn UI chọn account nào sẽ quan sát dữ liệu account đó.

### Trường hợp thiếu hoặc mồ côi scope

Có thể xảy ra khi người dùng xóa profile A, migration chưa hoàn chỉnh, dữ liệu app bị khôi phục không đồng bộ hoặc một WorkRequest cũ tham chiếu tới scope không còn trong registry.

**Không dùng fallback “scope không tìm thấy → dùng tài khoản đang mở”.** Một lối xử lý an toàn là:

- Kết thúc work lỗi cấu hình hoặc pause theo chính sách.
- Không đọc/ghi row của B.
- Đánh dấu an toàn một tình trạng cần sửa nếu vẫn còn dữ liệu thuộc A được phép giữ.
- Cho một coordinator **reconcile account-scoped outbox** sau khi registry đã sẵn sàng, không tự tạo mapping A→B.
- Với trường hợp account đã bị xóa theo yêu cầu người dùng, tuân thủ chính sách xóa/giữ dữ liệu; không âm thầm khôi phục A qua session B.

### Phát hiện work bị bỏ sót

Có một cửa sổ lỗi cổ điển:

~~~text
Room transaction:
  ghi note A + outbox R1 (COMMIT)
                ↓
Ứng dụng bị kill trước khi gọi WorkManager.enqueue
                ↓
Không có Worker mới; R1 vẫn PENDING.
~~~

**Giải pháp:** khi app start hoặc session/credential scope được khôi phục, coordinator đọc **những account scope được phép đồng bộ** và kiểm outbox pending, rồi schedule work cho từng scope đó. Không chỉ schedule “tài khoản đang mở”, nếu chính sách cho phép các tài khoản đã đăng nhập khác chạy nền.

Với một account A vừa đăng nhập lại:

~~~text
A được xác thực và cho phép background sync
  → NEEDS_AUTH của A được xử lý/chuyển PENDING
  → quét outbox A
  → enqueue unique work với input scope-A
  → Worker chỉ lấy credential A
~~~

Không được biến `NEEDS_AUTH` của account khác thành `PENDING` chỉ vì tài khoản B đăng nhập thành công.

### Migration và backup

Khi thêm `accountScopeKey` vào schema Room cũ đang lưu ghi chú, migration phải xác định **mỗi ghi chú và outbox row cũ thuộc tài khoản nào**. Đừng gán tất cả rows cho “selected account lúc migration” nếu app đã từng hỗ trợ nhiều profile hoặc token/phiên thay đổi theo thời gian.

- Bảo toàn quan hệ `(scopeKey, noteId)` và `(scopeKey, operationId)`.
- Xử lý các row cũ không xác định owner bằng chính sách rõ (quarantine/needs-attention), **không gán đoán sang B**.
- Test nâng từ các bản đã phát hành trên dữ liệu có hai tài khoản, ID trùng và pending outbox.
- Không dùng `fallbackToDestructiveMigration` để bỏ qua lỗi migration ở kho chứa bản nháp chưa gửi.
- Backup/restore WorkManager, Room và credential có thể có quy tắc khác nhau. Không giả định restore luôn khôi phục cả token và work với mapping nhất quán; reconcile từ nguồn đã được bảo vệ.

**Lưu ý:** Nếu ứng dụng xóa dữ liệu A theo chính sách logout, phải có quy trình giải quyết công việc chưa đồng bộ với người dùng. Đừng giữ tài khoản A trong nền một cách bí mật; đồng thời không được chuyển outbox A cho B để “đỡ mất dữ liệu”.

## 19. Unit test: đổi selected account không đổi work owner

Một test nhỏ có thể chứng minh **đường dispatch không tham chiếu selected-account**. Fake sau chỉ mô hình hóa account binding, không thay thế WorkManager hoặc Room instrumentation tests.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private class BoundCommandDispatcher(
    private val credentialOwnerFor: (String) -> String?,
    private val recordSend: (String, String) -> Unit
) {
    fun attempt(
        boundWorkScope: String,
        queuedRowScope: String
    ): Boolean {
        // Chặn đọc nhầm row của một tài khoản khác.
        if (queuedRowScope != boundWorkScope) return false

        // Không hề tham chiếu UI/currentAccount.
        val credentialOwner =
            credentialOwnerFor(boundWorkScope) ?: return false

        if (credentialOwner != boundWorkScope) return false

        recordSend(credentialOwner, queuedRowScope)
        return true
    }
}

class AccountBoundDispatchTest {

    @Test
    fun workCreatedForAStillUsesAWhenUiSwitchesToB() {
        var selectedUiScope = "scope-A"

        val recorded = mutableListOf<Pair<String, String>>()
        val dispatcher = BoundCommandDispatcher(
            credentialOwnerFor = { scope ->
                mapOf(
                    "scope-A" to "scope-A",
                    "scope-B" to "scope-B"
                )[scope]
            },
            recordSend = { credentialOwner, rowOwner ->
                recorded.add(credentialOwner to rowOwner)
            }
        )

        // Work đã được tạo trước khi người dùng đổi màn.
        val workInputScope = "scope-A"

        selectedUiScope = "scope-B"
        assertEquals("scope-B", selectedUiScope)

        assertTrue(
            dispatcher.attempt(
                boundWorkScope = workInputScope,
                queuedRowScope = "scope-A"
            )
        )

        assertEquals(
            listOf("scope-A" to "scope-A"),
            recorded
        )
    }

    @Test
    fun missingCredentialForACannotFallBackToB() {
        val recorded = mutableListOf<Pair<String, String>>()
        val dispatcher = BoundCommandDispatcher(
            credentialOwnerFor = { scope ->
                // Chỉ B đang có credential.
                if (scope == "scope-B") "scope-B" else null
            },
            recordSend = { auth, row ->
                recorded.add(auth to row)
            }
        )

        assertFalse(
            dispatcher.attempt(
                boundWorkScope = "scope-A",
                queuedRowScope = "scope-A"
            )
        )
        assertTrue(recorded.isEmpty())
    }

    @Test
    fun cannotSendARowFromBUnderWorkScopeA() {
        val recorded = mutableListOf<Pair<String, String>>()
        val dispatcher = BoundCommandDispatcher(
            credentialOwnerFor = { it },
            recordSend = { auth, row ->
                recorded.add(auth to row)
            }
        )

        assertFalse(
            dispatcher.attempt(
                boundWorkScope = "scope-A",
                queuedRowScope = "scope-B"
            )
        )
        assertTrue(recorded.isEmpty())
    }
}
~~~

**Test đầu** thực sự đổi giá trị selected UI sang B, nhưng dispatcher chỉ nhận `workInputScope = A`, và bản ghi `scope-A` được gửi với credential A. **Test thứ hai** chứng minh không có token A thì không được lấy token B. **Test thứ ba** bắt lỗi một DAO trả row của B dù Worker được giao cho A.

Đây là kiểm thử của một hàm đồng bộ thuần Kotlin, **không chứng minh** WorkManager đã lưu inputData đúng, Room queries đã scope đúng hoặc Retrofit đã gắn đúng Bearer token. Muốn kiểm toàn hệ thống cần thêm các lớp test bên dưới.

## 20. Kiểm thử Room, WorkManager và API theo tình huống nhiều tài khoản

### 20.1. DAO/Room: trùng ID giữa A và B

Dùng Room in-memory hoặc instrumentation database:

~~~text
notes:
  (scope-A, note-17): content="Học Kotlin Flow"
  (scope-B, note-17): content="Lịch học Compose"

note_outbox:
  (scope-A, R1): PENDING
  (scope-B, R1): PENDING, payload KHÁC

Assertions:
  observeNotes("scope-A") chỉ có nội dung A.
  observeNotes("scope-B") chỉ có nội dung B.
  nextPending("scope-A") không trả row B.
  ACK(scope-A, R1) không xóa (scope-B, R1).
  confirmIfCurrent(scope-A, note-17) không đổi note B.
~~~

Vì schema dùng khóa kết hợp, test có thể có `noteId` và `operationId` **trùng về chữ** giữa hai tài khoản nhưng vẫn là hai bản ghi khác nhau. Đây là case nên có trong CI, vì một dữ liệu test chỉ có một account không phát hiện sai query thiếu scope.

### 20.2. WorkManager: inputData không đổi sau switch

Trong instrumentation test hoặc test driver phù hợp:

~~~text
1. UI/account store selected = scope-A.
2. User Save note-17 của A → Room có R1(A).
3. Schedule WorkRequest với inputData.scope = scope-A.
4. Chuyển selected account thành scope-B.
5. Thỏa network constraint, khởi động Worker/test driver.
6. Fake credential resolver ghi nhận đã được hỏi scope-A.
7. Fake API ghi nhận credential principal A.
8. Room xóa/ACK R1(A) sau receipt hợp lệ.
9. Outbox và note thuộc B không đổi.
~~~

WorkManager có công cụ kiểm thử như **WorkManagerTestInitHelper** và các builder/test driver phù hợp với phiên bản dependency. Đoạn trên cố ý là **test scenario**, không giả mạo rằng một test driver mặc định có thể tạo mọi `WorkerFactory` tùy biến mà không cấu hình. Khi dùng DI, bảo đảm test WorkerFactory cung cấp `AccountScopedSyncEngine` fake đúng cách.

### 20.3. API: token A chứ không phải token B

Với **MockWebServer** hoặc server giả có khả năng kiểm header:

~~~text
Input:
  WorkData scope-A
  CredentialResolver(A) → TOKEN_A_CANARY
  CredentialResolver(B) → TOKEN_B_CANARY
  UI selected = scope-B

Assert:
  Request Authorization == "Bearer TOKEN_A_CANARY"
  Idempotency-Key == R1
  Request body là payload R1(A) đã lưu.
  Không có TOKEN_B_CANARY hoặc payload note B.
~~~

Chỉ dùng **canary giả**, không đưa token thật vào test log. Đây là phép kiểm tra đường chọn credential, **không thay thế backend authorization tests**. Server vẫn phải từ chối token B sửa note thuộc A.

### 20.4. ACK muộn và logout

Các test cần có:

- Khi A logout trước lúc request gửi: Worker không được lấy credential B; A outbox giữ theo policy.
- Khi A logout **sau khi** request A đã rời máy: không được tự động kết luận server rollback; retry/reconcile dựa vào receipt của A sau khi có quyền.
- Khi A gửi R1 local revision 7, người học sửa thành local revision 8: ACK R1 không được đánh dấu revision 8 synced.
- Khi account A bị xóa khỏi registry, WorkInput A không tự chọn profile B.
- Khi B đăng nhập lại, chỉ các command B được bỏ `NEEDS_AUTH`, không làm thức dậy/hợp thức hóa command A.
- Khi WorkInfo A = SUCCEEDED nhưng outbox A có `NEEDS_AUTH`: UI A không hiện “Đã đồng bộ”.

### 20.5. Ma trận kiểm thử 28 tình huống

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| T01 | A Save note-17 offline | Room có note A và outbox R1(A) cùng commit |
| T02 | Thêm outbox A lỗi trong transaction | Save A rollback, UI không báo đã lưu |
| T03 | A enqueue Worker rồi UI chuyển B | WorkData vẫn `scope-A` |
| T04 | B cũng có note-17 | DAO A không trả note B |
| T05 | B có R1 trùng operationId với A | ACK A không xóa R1(B) |
| T06 | A còn credential khi UI đang B | Worker A dùng credential A |
| T07 | Chỉ B còn credential hợp lệ | Worker A không dùng credential B |
| T08 | Credential resolver trả nhầm Ready(B) cho A | Chặn trước HTTP, không upload |
| T09 | Scope A mất khỏi registry | Không fallback sang selected account B |
| T10 | InputData bị thiếu/blank | Work thất bại an toàn, không tự chọn B |
| T11 | Mạng mất sau khi enqueue A | A outbox giữ, chờ điều kiện |
| T12 | API A timeout sau server commit | Retry đúng R1(A), không tạo lệnh của B |
| T13 | API trả HTTP 401 cho A | Mark A NEEDS_AUTH, không dùng token B |
| T14 | API trả HTTP 403 cho A | Dừng theo policy, giữ dữ liệu cục bộ A |
| T15 | API trả HTTP 503 cho A | Retry với backoff, giữ scope/payload |
| T16 | Receipt có principal B cho request A | Không ACK R1(A) |
| T17 | Receipt operationId sai | Không xóa bất kỳ row nào |
| T18 | ACK R1(A) trong Room | Chỉ update/delete theo scope A |
| T19 | A đã sửa local revision mới | ACK cũ không đánh dấu bản mới synced |
| T20 | A chuyển sang B trong lúc Worker đang gửi | Không đổi token giữa request |
| T21 | Logout A, hủy work A | Work B và outbox B không bị xóa |
| T22 | Logout A khi HTTP đã rời máy | Có đường reconcile receipt A khi hợp lệ |
| T23 | Account A được đăng nhập lại | Chỉ outbox A được resume theo policy |
| T24 | Process kill giữa Room commit và enqueue | Quét outbox A để schedule bù |
| T25 | Hai Worker xử lý cùng R1(A) | Backend dedup, không áp dụng mutation hai lần |
| T26 | WorkInfo SUCCEEDED nhưng outbox NEEDS_AUTH | UI không báo synced giả |
| T27 | Room migration trên schema nhiều tài khoản | Bảo toàn scope key, note và outbox |
| T28 | Font scale/TalkBack và màn B | Không để lộ nội dung A; trạng thái rõ ràng |

**Quan sát khi kiểm thử:** Một test có thể PASS ở ViewModel nhưng FAIL ở transport nếu HTTP interceptor vẫn dùng token của current account; vì thế phải test **đường đi toàn bộ** từ WorkData đến bearer header và ACK Room.

## 21. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Thay thế an toàn |
| --- | --- | --- |
| Worker đọc `currentAccount()` khi chạy | Tác vụ A có thể chuyển thành B | Gắn owner vào WorkData từ lúc enqueue |
| WorkInput chỉ có `noteId` | ID trùng giữa A và B, không xác định chủ | Có `accountScopeKey` ổn định và check trong DAO |
| Dùng email làm Work name | Có thể lộ PII qua metadata/log | Scope key opaque được quản lý vòng đời |
| Lưu Bearer token trong `WorkManager.Data` | Token tồn tại lâu, khó thu hồi/bảo vệ | Resolve token theo đúng scope lúc chạy |
| Có một token toàn cục cho mọi request | Đổi UI làm đổi chủ HTTP ngoài ý muốn | Scoped credential resolver/per-request auth |
| Resolver A lỗi rồi fallback sang B | Gửi sai danh tính | Dừng, lưu trạng thái A NEEDS_AUTH |
| DAO chỉ query `WHERE noteId = ...` | Dùng nhầm bản ghi của account khác | Query/filter/UPDATE/DELETE theo scope |
| ACK chỉ theo operation ID không kèm scope | Có thể xóa outbox khác tài khoản | Composite primary key và transaction guard |
| UI đổi tài khoản nhưng vẫn giữ list cũ | Thoáng hiển thị dữ liệu A cho B | Flow keyed by scope + guard trước render |
| Unique work dùng tên chung + REPLACE | Work B có thể hủy/ghi đè work A | Scope work names hoặc coordinator có binding rõ |
| Coi KEEP là bảo đảm có work cho mọi pending | Race giữa enqueue và Worker hoàn tất | Outbox reconciliation/schedule bù |
| Logout A gọi `cancelAllWork()` | Dừng cả công việc B và tác vụ khác | Cancel unique work A |
| Logout A chỉ cancel, không revoke token/policy | In-flight work có thể tiếp tục gửi | Đồng bộ policy account, token revocation và backend check |
| Cho B truy cập outbox A để “đồng bộ hộ” | Rò dữ liệu và sai quyền | Không có cross-account fallback |
| Nhìn WorkInfo=SUCCEEDED để đánh dấu synced | Có thể còn R1 NEEDS_AUTH | UI lấy trạng thái xác nhận từ Room/outbox |
| Không lưu receipt/revision khi ACK | R1 ACK muộn có thể đánh dấu R2 đã sync | Operation + local revision guard |
| Gửi lại với operation ID mới | Có thể áp dụng lệnh hai lần | Giữ nguyên ID/payload và server idempotency |
| Khi migration gán owner bằng selected account | Chuyển nhầm dữ liệu của account cũ | Migration xác định nguồn, quarantine khi chưa biết |
| Work tag có note title hoặc email | Dữ liệu riêng tư vào diagnostics | Nhãn loại tác vụ an toàn và scope key tối thiểu |
| Đọc toàn bộ file đính kèm vào WorkData | Vượt giới hạn và lộ dữ liệu | Room/outbox ID + app-specific persistent file |
| Mọi IOException đều được log cả message | Có thể ghi URL hoặc dữ liệu nhạy cảm | Mã lỗi vận hành allowlist, không dump request |
| Coi việc chọn B là quyền xóa dữ liệu A | Mất ghi chú chưa đồng bộ | Chính sách logout rõ và xác nhận khi xóa |

Một review kỹ thuật nên **đọc theo chiều ngang**: từ action trên màn A đến WorkData, DAO, credential resolver, Authorization header và transaction ACK. Chỉ một đoạn trong chuỗi đọc `currentAccount` hoặc bỏ điều kiện `accountScopeKey` cũng có thể phá tính đúng đắn của cả hệ thống.

## 22. Bài thực hành: Worker A chạy khi màn đang ở B

**Tình huống cơ sở** (các dữ liệu là ví dụ giả):

| Dữ kiện | Giá trị |
| --- | --- |
| Tài khoản A | `scope-A`, remote principal `account-A` |
| Tài khoản B | `scope-B`, remote principal `account-B` |
| Ghi chú A | `note-17`, nội dung “Học Kotlin Flow” |
| Ghi chú B | `note-17`, nội dung “Lịch học Compose” |
| Trạng thái ghi chú A trước sửa | local revision 6 đã đồng bộ, server revision 4 |
| Hành động lúc **09:00** | A sửa thành “Flow phát dữ liệu từ Room” |
| Sau Room commit | A local revision 7, outbox `R1(A)` PENDING |
| WorkRequest | `name=sync-commands-scope-A`, `inputData.scope=scope-A` |
| Lúc **09:01** | Người dùng đổi selected UI sang B |
| Credential lúc **09:05** | A và B đều còn hiệu lực, sản phẩm cho phép đồng bộ nền nhiều tài khoản |
| Kết quả API lúc **09:06** | Server account-A xác nhận R1, applied server revision 5 |
| Dữ liệu B | Không có thao tác mới; note-17(B) vẫn nguyên |

Giả định server có **idempotency** theo principal và operation ID; tầng data chỉ ACK sau receipt hợp lệ. Trong **tình huống cơ sở này**, người dùng **không logout A**, chỉ chuyển màn sang B, và không chỉnh sửa R2 sau 09:00.

### Nhiệm vụ

1. Ở 09:05, Worker phải lấy `scope` từ đâu? Nếu `selectedScope` của UI là B, có được thay WorkInput từ A thành B không?
2. Ở 09:05, Worker dùng token của tài khoản nào để gửi R1? Nếu A có credential hợp lệ và background sync được cho phép, chuyện gì xảy ra?
3. Viết ba câu SQL `SELECT` hoặc điều kiện tương đương để bảo đảm: lấy outbox R1(A), đọc note-17(A), không đọc nhầm note-17(B).
4. Vì sao dữ liệu A và B đều có `noteId=note-17` mà vẫn không được dùng `noteId` làm khóa duy nhất trên cả ứng dụng?
5. Sau ACK revision 5 của R1(A), những row nào trong Room được cập nhật/xóa? B có thay đổi không?
6. Nếu UI vẫn ở B khi ACK A được commit, màn B có được hiển thị “Ghi chú A đã đồng bộ” hoặc content A không?
7. Vì sao `WorkInfo.SUCCEEDED` không đủ để nói toàn bộ dữ liệu account A đã đồng bộ?
8. Đề xuất cách tạo WorkRequest bằng `OneTimeWorkRequestBuilder` và `workDataOf` để scope không phụ thuộc UI.
9. Nếu `ExistingWorkPolicy.KEEP` bỏ qua việc enqueue R2 đúng lúc Worker A kết thúc, dữ liệu R2 đã commit có bị mất không? Phải có cơ chế phục hồi nào?
10. Viết hai test: (i) Worker A chạy khi UI selected B và (ii) thiếu credential A nhưng B có token, không có request nào được gửi bằng B cho lệnh A.
11. Chỉ ra ít nhất ba vị trí có thể gây rò dữ liệu chéo tài khoản: DAO, auth interceptor, UI StateFlow, ACK hoặc analytics.
12. Nêu phương án xử lý khi R1(A) đã ra HTTP nhưng user logout A trước khi nhận receipt.

### Đáp án tự đối chiếu cho tình huống cơ sở

| Thời điểm | Work owner | Selected UI | Credential được phép | Trạng thái mong đợi |
| --- | --- | --- | --- | --- |
| 09:00 | `scope-A` | `scope-A` | A | Room A có R1 PENDING |
| 09:01 | `scope-A` | **`scope-B`** | A (vẫn cho phép background sync) | Work vẫn thuộc A |
| 09:05 | `scope-A` | `scope-B` | **A, không phải B** | Chỉ đọc outbox A và gửi R1(A) |
| 09:06 | `scope-A` | `scope-B` | A | Room ACK R1(A), revision A hợp lệ |
| Sau 09:06 | A đã xử lý | B tiếp tục hiển thị | Không liên quan tới UI B | Note B không đổi; khi mở A thấy synced |

Ví dụ điều kiện query:

~~~sql
SELECT *
FROM note_outbox
WHERE accountScopeKey = 'scope-A'
  AND operationId = 'R1';

SELECT *
FROM notes
WHERE accountScopeKey = 'scope-A'
  AND noteId = 'note-17';

-- Khi xem tài khoản B, luôn lọc bằng scope B:
SELECT *
FROM notes
WHERE accountScopeKey = 'scope-B';
~~~

**Lời giải:**

- **Câu 1–2:** `WorkRequest.inputData` đã chốt `scope-A`. UI đổi sang B không sửa được chủ Work. Credential resolver lấy token của A; không dùng B.
- **Câu 3–4:** Dữ liệu cần khóa/phân vùng theo account; note ID có thể trùng nên query thiếu scope không an toàn.
- **Câu 5–6:** Chỉ ACK `(scope-A, R1)` và cập nhật note `(scope-A, note-17)` nếu revision khớp. B không thay đổi và không thấy content A. UI StateFlow cho B chỉ thu thập dữ liệu thuộc B.
- **Câu 7:** WorkInfo báo trạng thái scheduler, không chứng minh không còn outbox/NEEDS_AUTH. Trạng thái synced dựa trên Room + receipt.
- **Câu 8:** Work scheduler truyền `account_scope_key=scope-A` khi enqueue và dùng unique name theo scope.
- **Câu 9:** R2 đã commit trong Room **không mất** nếu transaction đúng; nhưng có thể chưa được gửi. Cần reconciliation/schedule bù khi Work hoàn tất hoặc app/session khôi phục.
- **Câu 10–11:** Test phải kiểm cả selected UI, Worker scope, credential/header và row ACK. Một đoạn code auth interceptor đọc current token có thể phá các tầng Room đã đúng.
- **Câu 12:** Nếu request A đã gửi, cancel/revoke không bảo đảm server chưa commit. Khi có quyền hợp lệ, đối chiếu receipt/outbox của A; không tạo request B và không tự kết luận A đã thất bại.

### Biến thể độc lập A: logout A trước khi Worker chạy

Ở biến thể này **không dùng giả định “A credential còn hợp lệ ở 09:05”** của tình huống cơ sở:

~~~text
09:00  A Save, Room có R1(A).
09:01  Người dùng logout A, chuyển sang B.
09:05  Worker A thức dậy:
       Account registry: backgroundSyncAllowed(A)=false.
       CredentialResolver(A)=NeedsSignIn.
       B có credential, nhưng KHÔNG được dùng.
~~~

Đáp án: Worker dừng/đánh dấu `NEEDS_AUTH` hoặc paused theo thiết kế, giữ R1(A) nếu sản phẩm được phép giữ dữ liệu đó; không ghi ACK, không gửi bằng token B. Nếu người dùng yêu cầu xóa dữ liệu A, app phải có quy trình xác nhận hậu quả với outbox chưa đồng bộ và thực hiện xóa theo chính sách.

### Biến thể độc lập B: R2 của A được tạo lúc R1 đang bay

Trong biến thể B, **A vẫn có quyền đồng bộ nền**, nhưng người dùng sửa lại note A trước khi ACK R1 về:

~~~text
R1(A): targetLocalRevision=7
R2(A): targetLocalRevision=8
Receipt R1(A): appliedServerRevision=5
~~~

Đáp án: ACK R1 chỉ áp dụng cho operation R1 và revision 7. Không được đánh dấu revision 8 đã đồng bộ, kể cả account binding A chính xác. R2 vẫn cần gửi với idempotency key mới và base server revision được xác định theo policy. Biến thể này khác với **logout A** và không được tự động cộng dồn hai tình huống vào một đáp án.

### Bài mở rộng: hai tài khoản có cùng operationId

Thêm một row `R1(B)` thuộc `scope-B`, gửi một lệnh hoàn toàn khác, nhưng cùng chuỗi `operationId = "R1"`. Nếu khóa chính outbox chỉ là `operationId`, chuyện gì xảy ra? Thiết kế lại khóa và các truy vấn ACK bằng `(scopeKey, operationId)` để bảo toàn cả hai. Sau đó giải thích server cũng cần scope dedup theo **principal đã xác thực + operationId**, không dùng chuỗi R1 một mình trên toàn bộ tài khoản.

## 23. Checklist trước khi phát hành qua Google Play

| Hạng mục | Câu hỏi xác minh | Kết quả mong muốn |
| --- | --- | --- |
| Ownership | WorkRequest có một owner bất biến lúc enqueue? | Có |
| WorkData | Chỉ có scope key nhỏ, không token/payload? | Có |
| Work name | Scope theo account, không email/raw PII? | Có |
| Room schema | Note/outbox có key phân vùng account? | Có |
| DAO | Mọi SELECT/UPDATE/DELETE cần thiết đều lọc scope? | Có |
| Credential | Resolver chỉ cấp credential đúng scope? | Có |
| HTTP | Auth interceptor/Retrofit không dùng current token global? | Có |
| Server | Backend kiểm principal có quyền với note đích? | Có |
| ACK | Receipt gắn operation, note và account/revision? | Có |
| Retry | R1 retry không sinh key mới hay đổi payload? | Có |
| Logout | Có chính sách pause/cancel/revoke không lẫn account B? | Có |
| Recovery | Có quét outbox sau crash/enqueue race? | Có |
| Batching | Lượt Worker bounded nhưng không bỏ hàng đợi? | Có |
| UI switch | Không flash notes A khi selected chuyển B? | Có |
| WorkInfo | Không nhầm SUCCEEDED với tất cả đã sync? | Có |
| Migration | Lịch sử schema giữ owner/outbox khi nâng cấp? | Có |
| Privacy | Không log Bearer, note text, principal/URI nhạy cảm? | Có |
| Test | Có test đổi account trước khi Worker chạy? | Có |
| Test | Có test thiếu token A mà token B còn không? | Có |
| Test | Có test trùng noteId/operationId giữa hai account? | Có |
| Thiết bị | Có thử offline, process kill, logout, rotation và reboot? | Có |

## 24. Tài liệu tham khảo

- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): các loại công việc nền, tính bền vững và thời điểm sử dụng.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): `WorkRequest`, constraints, input data, backoff.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, quan sát và hủy WorkManager.
- [Android Developers — Threading in WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager/advanced/coroutineworker): `CoroutineWorker` và coroutine.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestInitHelper, test drivers, Worker test.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Entity, DAO và truy vấn dữ liệu cục bộ.
- [Android Developers — Room transactions](https://developer.android.com/reference/kotlin/androidx/room/package-summary): `withTransaction` và tính nhất quán dữ liệu.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): Repository và xử lý data source.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn đọc cục bộ, outbox và đồng bộ.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel và UI state.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu lựa chọn UI, không phải làm chủ Work nền.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ dữ liệu và thông tin xác thực.
- [Android Developers — Migrate Room database versions](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn dữ liệu nhiều tài khoản qua thay đổi schema.

**Tổng kết:** WorkManager có thể chạy sau khi người học đã chuyển từ tài khoản **A** sang **B**, nên **tài khoản đang mở không được quyết định chủ sở hữu của tác vụ nền**. Hãy gắn `accountScopeKey` ổn định vào WorkRequest **ngay lúc enqueue**, đọc Room outbox theo scope đó, resolve credential **của chính scope**, gửi HTTP dưới principal đúng và ACK trong Room **theo account + operation + local revision**. Nếu A đã logout, bị xóa hoặc không còn credential được phép sử dụng, hãy giữ lệnh chờ và xử lý theo chính sách, **không fallback sang B**. Kết hợp WorkManager với Room, ViewModel/Flow và Compose theo ranh giới này giúp sổ tay ngoại tuyến vừa đồng bộ bền vững, vừa không trộn dữ liệu giữa các tài khoản.







