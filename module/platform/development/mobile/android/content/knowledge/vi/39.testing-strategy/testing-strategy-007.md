# Chọn tình huống hồi quy từ rủi ro mất dữ liệu và gửi lặp

## 1. Bối cảnh: một ghi chú đã được “Lưu” nhưng biến mất hoặc gửi hai lần

Một ứng dụng học tập Android có màn **Ghi chú bài học** bằng **Kotlin và Jetpack Compose**. Người học nhập nội dung, bấm “Lưu”; **ViewModel** gọi Repository để ghi vào **Room**. Khi chưa có mạng, thay đổi được xếp hàng chờ; **WorkManager** gửi tới API HTTPS khi điều kiện mạng cho phép. Màn hình quan sát Room bằng **Flow/StateFlow** và hiển thị trạng thái “Đã lưu trên thiết bị” hoặc “Đã đồng bộ”.

Trong một đợt phát hành, QA nhận hai phản ánh:

1. Người học lưu một ghi chú khi mất mạng, mở lại ứng dụng thì thấy **bản cũ**. Máy từng hiện thông báo “Lưu thành công”.
2. Một ghi chú được gửi hai lần sau khi mạng chập chờn; server ghi thành **hai bản ghi hoặc hai sự kiện** thay vì áp dụng một thay đổi duy nhất.

Nhóm có hàng trăm bài test nhưng chỉ còn thời gian chạy một nhóm hồi quy trước release. Câu hỏi không phải “chạy lại mọi test có tên Sync”, mà là:

> **Chọn những tình huống nào có khả năng phát hiện mất dữ liệu hoặc áp dụng lặp, kiểm tra ở lớp nào, và dùng bằng chứng gì để quyết định bản build có thể phát hành?**

Bài **“Chọn tình huống hồi quy từ rủi ro mất dữ liệu và gửi lặp”** thuộc chương **Chiến lược kiểm thử** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/luồng dữ liệu, lưu Room, đồng bộ khi mất mạng và thực hiện tác vụ nền bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

**Phạm vi:** xây dựng *bộ kiểm thử hồi quy dựa trên rủi ro* cho thao tác lưu/đồng bộ ghi chú. Đây không phải lời hứa “network delivery exactly once”, không thay kiểm thử server, và không yêu cầu triển khai toàn bộ backend ngay trong bài.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **mất dữ liệu**, **gửi request lặp**, **áp dụng thay đổi lặp**, **ACK chậm** và **UI hiển thị sai**.
2. Chỉ ra ranh giới nơi một thao tác có thể rơi mất: UI → transaction Room → enqueue Worker → HTTP → server commit → ACK → cập nhật Room.
3. Chọn tình huống theo **mức độ thiệt hại, khả năng xảy ra, khó phát hiện và đường code bị thay đổi**.
4. Xác định bất biến dữ liệu cần kiểm tra, không chỉ assert `WorkInfo.State.SUCCEEDED` hoặc HTTP 200.
5. Thiết kế **transaction nguyên tử** lưu nội dung và outbox mutation.
6. Dùng `mutationId` ổn định qua retry và idempotency phía server để chống **áp dụng lặp**.
7. Dùng điều kiện **revision + mutationId** khi xử lý ACK để không làm mất sửa đổi mới.
8. Nhận ra crash window **Room commit → WorkManager enqueue** và race **Worker đang chạy → có mutation mới**.
9. Tạo fake server mô phỏng “server commit nhưng ACK bị mất”, 409 conflict, retry và duplicate requests.
10. Viết unit/integration/device tests cho DAO, Repository, WorkManager và Compose theo mỗi rủi ro.
11. Chọn bộ test P0/P1/P2 có thể chạy trong ngân sách thời gian cụ thể, với lý do rõ.
12. Lập bảng truy vết **thay đổi → rủi ro → test → oracle → release gate**.

## 2. Trước khi chọn test: xác định chính xác “mất” và “lặp” ở lớp nào

| Hiện tượng | Dấu hiệu | Tác động | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Mất ghi chú trước khi commit** | UI báo thành công nhưng Room chưa có bản mới | Dữ liệu người học biến mất | Save chỉ báo thành công sau Room transaction thành công |
| **Mất việc cần gửi** | Room có ghi chú mới nhưng outbox không có mutation | Thay đổi không đến server | Note + outbox được ghi nguyên tử |
| **Mất cơ hội chạy Worker** | Room đã commit, process chết trước `enqueue` | Đồng bộ bị bỏ quên lâu | Có cơ chế reconciliation đọc lại outbox |
| **Gửi request lặp** | Một `mutationId` xuất hiện trong nhiều lần HTTP attempt | Không nhất thiết là lỗi | Server xử lý cùng ID theo idempotency contract |
| **Áp dụng thay đổi lặp** | Server tạo hai note/event cho một thao tác | Sai dữ liệu/nghiệp vụ | Dedupe/atomic idempotency tại server |
| **ACK cũ xóa pending mới** | User sửa rev9 khi rev8 đang gửi; ACK rev8 đến muộn | Rev9 bị đánh dấu synced dù chưa gửi | Conditional update (CAS) theo revision + ID |
| **ACK bị mất** | Server đã commit, client timeout | Retry có thể gửi lại | Same idempotency key, server trả cùng kết quả |
| **Worker thành công giả** | WorkInfo SUCCEEDED nhưng pending sai | Người dùng bị đánh lừa | Assert Room + server + UI, không chỉ WorkInfo |
| **Đếm trùng sự kiện phụ** | Một mutation tạo hai notification/email/billing events | Hậu quả bên ngoài | Idempotent side effects/correlation ID |
| **Hiển thị nhầm tài khoản** | Account B thấy ghi chú A sau chuyển user | Mất tính riêng tư và tính đúng | Scope account và hủy công việc cũ đúng lúc |

**Điểm quan trọng:** **Hai HTTP requests cùng `Idempotency-Key` không tự là hai lần áp dụng thay đổi.** Mạng không cam kết exactly-once delivery. Thiết kế tốt có thể cần **at-least-once attempts** nhưng cung cấp **effectively-once effect** nhờ idempotency và đối chiếu trạng thái. Trái lại, một HTTP request duy nhất cũng có thể gây mất dữ liệu nếu client xóa outbox trước ACK.

### 2.1. Ba mức “đã lưu” phải được nói chính xác

1. **Đã lưu cục bộ:** transaction Room thành công; dữ liệu có thể được đọc sau khi UI/Activity tạo lại.
2. **Đang chờ đồng bộ:** mutation đã vào outbox; Worker có thể gửi sau theo constraints, không hứa thời điểm.
3. **Đã đồng bộ:** server xác nhận đúng **mutation/revision** và Room đã cập nhật trạng thái tương ứng. Nếu user sửa lần nữa, nhãn quay về **chờ đồng bộ**.

Một response HTTP 200 chưa đủ nếu ACK thiếu đúng account, note, mutation ID, revision hoặc server không xác thực request. Một trạng thái Worker SUCCEEDED cũng không thay kết quả nghiệp vụ.

### 2.2. Các ranh giới cần test riêng

~~~mermaid
flowchart LR
    User["Người học bấm Lưu"] --> UI["Compose / ViewModel"]
    UI --> T["Room transaction"]
    T --> N["Note revision N"]
    T --> O["Outbox mutation ID ổn định"]
    O --> S["WorkManager schedule"]
    S --> R["HTTPS request/retry"]
    R --> B["Server idempotent commit"]
    B --> A["ACK chứa ID/revision"]
    A --> C["Room conditional ACK"]
    C --> V["Room Flow → Compose"]
~~~

Mỗi mũi tên là một điểm có thể **crash, timeout, duplicate, reorder hoặc unauthorized access**. Không một bài test UI duy nhất có thể mô phỏng đầy đủ các trạng thái đó một cách đáng tin.

## 3. Hợp đồng dữ liệu mẫu để mọi test cùng dùng một nghĩa

Để không suy đoán kết quả, bài dùng một **mô hình giả lập được định nghĩa rõ**:

~~~text
accountId          = account-A
noteId             = N-42
body               = "Bản A"
localRevision      = 7
pendingSync        = false
pendingMutationId  = null
serverRevision     = 51

Khi người học sửa:
  save("Bản B") -> localRevision=8,
    mutationId=op-8, pendingSync=true.

Nếu sửa tiếp trước ACK:
  save("Bản C") -> localRevision=9,
    mutationId=op-9, pendingSync=true.

Outbox giữ các snapshots:
  op-8: account-A / N-42 / rev8 / body="Bản B"
  op-9: account-A / N-42 / rev9 / body="Bản C"

Server contract:
  - Idempotency theo (accountId, mutationId).
  - Cùng ID + cùng payload -> không apply lại.
  - Cùng ID nhưng payload khác -> reject mismatch.
  - ACK ghi đúng accountId, noteId, mutationId,
    acceptedLocalRevision và serverRevision.
  - Server xử lý/reconcile thứ tự hoặc tiền điều kiện
    version; không mặc định last-arriving-wins.
~~~

**Mỗi tình huống, trừ khi ghi rõ nối tiếp, bắt đầu từ fixture riêng.** Không dùng trạng thái sau bài thử timeout để tính cho bài thử conflict khác. Hai mutation `op-8` và `op-9` biểu diễn **hai thay đổi khác nhau**; mỗi mutation có thể có nhiều HTTP attempts nhưng **chỉ một effect nghiệp vụ** nếu server tuân hợp đồng.

### 3.1. Các bất biến cần bảo vệ

| Mã | Bất biến | Cách quan sát |
| --- | --- | --- |
| **INV-01** | Save thành công → note và outbox tương ứng đều tồn tại | Room transaction/DAO |
| **INV-02** | Save thất bại → không có trạng thái nửa vời | Room rollback |
| **INV-03** | Retry cùng mutation không đổi identity và payload | Fake server request log |
| **INV-04** | Mỗi mutation chỉ được server **áp dụng một lần** | Server operation ledger/effect count |
| **INV-05** | ACK cũ không clear pending của revision mới | Room CAS affected row count |
| **INV-06** | Không xóa outbox trước ACK hợp lệ | Room outbox sau timeout/401/409 |
| **INV-07** | App/Worker đọc lại thay đổi chưa ACK sau process death | Database reopening + reconcile |
| **INV-08** | Không gửi dữ liệu account A bằng session B | Fake network auth + account-scoped query |
| **INV-09** | UI “Đã đồng bộ” chỉ khi note hiện tại sạch | Compose semantics/Flow |
| **INV-10** | 409/conflict không được âm thầm ghi đè hoặc bỏ thay đổi | Server revision + conflict state |
| **INV-11** | Một enqueue bị bỏ không làm pending biến mất | Room, WorkManager và recovery |
| **INV-12** | DB migration/upgrade bảo tồn note, outbox và identity | Migration test với fixture cũ |

**Bất biến** mạnh hơn một lời dự đoán timer. “Sau 3 giây phải có request” dễ sai do scheduler; “khi chưa có ACK thì dữ liệu vẫn pending, và sau khi đủ điều kiện + retry hợp lệ cuối cùng đúng revision được xác nhận” mới là oracle nghiệp vụ.

## 4. Chọn tình huống theo rủi ro, không theo số lượng test

Khi deadline cận kề, ưu tiên test dựa trên **thiệt hại nếu sai** và xác suất đường code bị tác động, không chỉ số file test sẵn có.

### 4.1. Một mô hình điểm đơn giản, có thể điều chỉnh

Đặt thang 1–5:

- **S — Severity:** tác hại nếu lỗi xảy ra (1: ít ảnh hưởng, 5: mất dữ liệu hoặc sai quyền nghiêm trọng).
- **L — Likelihood:** khả năng lỗi được kích hoạt theo tần suất mạng yếu, sửa liên tiếp, crash hay code change (1: hiếm, 5: thường).
- **D — Detection difficulty:** lỗi khó bị phát hiện sớm đến đâu (1: dễ thấy và có cảnh báo, 5: dễ lọt tới sản xuất).
- **R = S × L × D:** **điểm ưu tiên tương đối** trong bộ giả định này, không phải xác suất hay chuẩn công nghiệp bắt buộc.

Đổi điểm khi có telemetry, lịch sử bug, thay đổi module hoặc người dùng thực. Hai test cùng R có thể khác hẳn về thời gian chạy và phạm vi phát hiện, nên còn phải xét **chi phí và mức trùng lặp**.

### 4.2. Ví dụ bảng rủi ro cho release có thay đổi sync

| Mã | Tình huống hỏng | S | L | D | R | Vì sao đưa vào hồi quy |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| R01 | Lưu note nhưng không tạo outbox | 5 | 4 | 4 | **80** | Mất đường đồng bộ |
| R02 | Server commit, client mất ACK rồi retry | 5 | 4 | 5 | **100** | Gửi lặp dễ tạo effect lặp |
| R03 | ACK rev8 tới sau khi user sửa rev9 | 5 | 4 | 5 | **100** | Dữ liệu mới bị “đồng bộ giả” |
| R04 | Crash sau Room commit trước enqueue | 5 | 4 | 4 | **80** | Lost wake-up kéo dài |
| R05 | Hai Worker cùng gửi một mutation | 5 | 3 | 5 | **75** | Gửi trùng/đánh dấu sai |
| R06 | User đổi account khi Worker chờ retry | 5 | 3 | 5 | **75** | Rò dữ liệu/ghi nhầm |
| R07 | 409 server version conflict | 5 | 3 | 4 | **60** | Có thể ghi đè bản từ thiết bị khác |
| R08 | DB migration làm mất outbox | 5 | 2 | 5 | **50** | Chỉ lộ sau nâng cấp |
| R09 | UI báo “Đã đồng bộ” khi còn pending | 4 | 4 | 3 | **48** | Tạo niềm tin sai |
| R10 | Người dùng bấm Lưu hai lần | 4 | 3 | 4 | **48** | Có thể tạo hai mutation vô ý |
| R11 | Process bị kill giữa một lần gửi | 4 | 4 | 4 | **64** | Cần recover và retry an toàn |
| R12 | WorkManager bị hoãn vì Doze | 2 | 4 | 2 | **16** | Thường là độ trễ, không phải mất dữ liệu |

Các điểm là **giả định của ví dụ**, không phải kết quả đo của một app có thật. Release nào đổi SQL transaction/CAS thì **R01/R03/R08** tăng ưu tiên; release nào sửa HTTP retry hoặc header idempotency thì **R02/R05/R11** tăng; release đổi luồng login/logout thì **R06** thành gate bắt buộc.

### 4.3. Xếp P0/P1/P2 theo tác động, không chỉ ngưỡng R

- **P0 — chặn phát hành nếu fail:** mất note, mất outbox, double-apply side effect, ACK cũ clear note mới, nhầm account/authorization, dữ liệu bị phá hủy khi migration.
- **P1 — hồi quy trọng tâm:** retry sau process death, xếp hàng khi có mạng, recovery sau conflict, UI hiển thị đúng trạng thái, chống race enqueue.
- **P2 — mở rộng và đo độ trễ:** Doze, launcher/task switching, một số tổ hợp API/thiết bị chưa chạm đường code đổi, performance dưới tải lớn.

**Không** có nghĩa tất cả rủi ro có R thấp đều bỏ: một lỗi bảo mật account-switch nghiêm trọng vẫn có thể P0 dù xác suất nhỏ. **Cảnh báo pháp lý/bảo mật/thiệt hại dữ liệu** có thể là gate theo policy độc lập với điểm.

### 4.4. Một test được chọn vì nó phát hiện *cái gì*?

Không viết “test sync offline” như một nhóm mơ hồ. Viết một test case cụ thể:

~~~text
ID:    REG-SYNC-ACK-STALE
Risk:  R03 / INV-05
Given: Room rev8/op-8 pending, W8 gửi và đứng trước ACK.
When:  User sửa note thành rev9/op-9; sau đó ACK rev8.
Then:  Room body="Bản C", rev9, pending=true, op-9;
       ACK rev8 không clear rev9.
       Outbox op-8 đã được xử lý theo ACK, op-9 vẫn tồn tại.
Layer: Room integration + fake server orchestration.
Gate:  P0.
~~~

Đó là một phép kiểm thử có **fixture, sự kiện, oracle và lý do ưu tiên**. Tên test không đủ thay cho bốn phần này.


## 5. Mô hình Room và outbox: tạo cơ sở để kiểm thử mất dữ liệu

### 5.1. Hai bảng, hai trách nhiệm

- **`notes`:** trạng thái ghi chú đang hiển thị, gồm bản mới nhất ở local.
- **`note_outbox`:** các **mutation snapshots** phải được gửi hoặc đối soát; mỗi thao tác có `mutationId` ổn định và revision của riêng nó.

Trong cách thiết kế ở bài này, nhiều lần sửa một note có thể sinh nhiều mutation: `op-8` rồi `op-9`. Hai mutations **không** cùng identity, nhưng **một mutation có thể được HTTP retry nhiều lần cùng ID**.

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val body: String,
    val localRevision: Long,
    val pendingSync: Boolean,
    val pendingMutationId: String?,
    val lastAckedLocalRevision: Long,
    val lastServerRevision: Long?
)

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["mutationId"], unique = true),
        Index(
            value = ["accountId", "noteId", "localRevision"],
            unique = true
        )
    ]
)
data class NoteMutationEntity(
    @PrimaryKey(autoGenerate = true)
    val sequenceId: Long = 0L,
    val mutationId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val bodySnapshot: String,
    val createdAtMillis: Long
)
~~~

**Vì sao cần cả `sequenceId` và `mutationId`?**

- `sequenceId` là thứ tự enqueue **cục bộ** do SQLite cấp, dùng để lấy mutation theo thứ tự. Không dùng nó làm idempotency key khi có migration/cài lại app.
- `mutationId` là **identity bền vững của thao tác**, truyền tới server; không tạo lại khi retry.
- `localRevision` là phiên bản sửa trong **một note**; không phải server revision. Khi user sửa nhiều lần, nó tăng đơn điệu trong tài khoản/note đó.
- `bodySnapshot` là payload chính xác của mutation. Nếu chỉ đọc `notes.body` ở thời điểm retry, `op-8` có thể bị gửi với body của **rev9**, phá idempotency.
- `lastAckedLocalRevision` và `lastServerRevision` giúp theo dõi trạng thái xác nhận. Trong ví dụ, server revision là số tăng đơn điệu theo note; app thật phải tuân contract server.

Các bảng trên là **mô hình giản lược để học**. Production cần xử lý phân vùng tài khoản, mã hóa/backup theo chính sách, indexing, schema migrations và backend auth. Không lưu token/session vào hàng outbox.

### 5.2. DAO có ranh giới được kiểm thử rõ

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDao {

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsertNote(note: NoteEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertMutation(
        mutation: NoteMutationEntity
    )

    @Query("""
        SELECT * FROM note_outbox
        WHERE accountId = :accountId
        ORDER BY sequenceId ASC
        LIMIT 1
    """)
    suspend fun oldestPending(
        accountId: String
    ): NoteMutationEntity?

    @Query("""
        SELECT EXISTS(
            SELECT 1 FROM note_outbox
            WHERE accountId = :accountId
        )
    """)
    suspend fun hasPending(
        accountId: String
    ): Boolean

    @Query("""
        DELETE FROM note_outbox
        WHERE sequenceId = :sequenceId
          AND mutationId = :mutationId
          AND accountId = :accountId
    """)
    suspend fun deleteAcknowledgedMutation(
        sequenceId: Long,
        mutationId: String,
        accountId: String
    ): Int

    @Query("""
        UPDATE notes
        SET pendingSync = 0,
            pendingMutationId = NULL,
            lastAckedLocalRevision = :localRevision
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :localRevision
          AND pendingMutationId = :mutationId
          AND pendingSync = 1
    """)
    suspend fun clearPendingOnlyIfUnchanged(
        accountId: String,
        noteId: String,
        localRevision: Long,
        mutationId: String
    ): Int

    @Query("""
        UPDATE notes
        SET lastServerRevision = :serverRevision
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND (
             lastServerRevision IS NULL
             OR lastServerRevision < :serverRevision
          )
    """)
    suspend fun advanceKnownServerRevision(
        accountId: String,
        noteId: String,
        serverRevision: Long
    ): Int
}
~~~

**Ý nghĩa của số hàng được update:**

- `clearPendingOnlyIfUnchanged(...) = 1`: Room vẫn có **đúng revision + mutationId** được ACK, nên có thể đánh dấu sạch.
- `= 0`: note có thể đã được user sửa tiếp, bị xóa, đổi account hoặc ACK đã được xử lý; **không được** ép pending thành false.
- `deleteAcknowledgedMutation(...) = 1` chỉ khi đúng hàng outbox có identity đó.
- Hai tác động **xóa mutation đã ACK + clear note nếu còn đúng phiên bản** phải ở **một transaction**, không được gọi rời để tránh crash làm dữ liệu nửa vời.
- `advanceKnownServerRevision` lưu revision server đã được xác nhận ngay cả khi current note đã ở rev9. Điều này hữu ích khi gửi tiếp op9 với precondition server phù hợp; hợp đồng version thực tế phải được xác minh với backend.

**Không dùng `REPLACE` trong insert mutation để xóa hàng có cùng key rồi ghi mới:** duplicate identity với payload khác phải bị phát hiện, không bị lặng lẽ overwrite. `ABORT` khiến transaction thất bại và có thể rollback.

### 5.3. RoomDatabase cho test

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        NoteMutationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Bản thật có thể có thêm DAOs/entities. Các ví dụ dưới đây giả định database đã được inject đúng vòng đời và đóng lại sau test.

## 6. Ghi chú và mutation phải commit cùng transaction

### 6.1. Hợp đồng thao tác save

~~~kotlin
data class SavedMutation(
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val mutationId: String
)
~~~

Repo code (minh họa dependency injection cho ID/clock để test deterministic):

~~~kotlin
import androidx.room.withTransaction

class OfflineNoteWriter(
    private val database: NotesDatabase,
    private val dao: NoteDao,
    private val createMutationId: () -> String,
    private val nowMillis: () -> Long
) {
    suspend fun save(
        accountId: String,
        noteId: String,
        newBody: String
    ): SavedMutation {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())

        return database.withTransaction {
            val previous = dao.getNote(accountId, noteId)
            val nextRevision =
                (previous?.localRevision ?: 0L) + 1L
            val mutationId = createMutationId()

            dao.upsertNote(
                NoteEntity(
                    accountId = accountId,
                    noteId = noteId,
                    body = newBody,
                    localRevision = nextRevision,
                    pendingSync = true,
                    pendingMutationId = mutationId,
                    lastAckedLocalRevision =
                        previous?.lastAckedLocalRevision ?: 0L,
                    lastServerRevision =
                        previous?.lastServerRevision
                )
            )

            dao.insertMutation(
                NoteMutationEntity(
                    mutationId = mutationId,
                    accountId = accountId,
                    noteId = noteId,
                    localRevision = nextRevision,
                    bodySnapshot = newBody,
                    createdAtMillis = nowMillis()
                )
            )

            SavedMutation(
                accountId = accountId,
                noteId = noteId,
                localRevision = nextRevision,
                mutationId = mutationId
            )
        }
    }
}
~~~

**Điểm cần xác minh:**

- Nếu `insertMutation` ném lỗi (ví dụ trùng ID), **cả thay đổi note lẫn insert mutation rollback**.
- Nếu transaction thành công, **cả hai** được commit, dù mạng không tồn tại.
- UI không báo “Đã lưu trên thiết bị” trước khi `save` trả về **thành công**.
- `createMutationId` cần tạo ID không trùng (ví dụ UUID) **một lần trong thao tác**; transaction rollback/outer retry có thể tạo thao tác mới nếu user yêu cầu save lại, còn HTTP retry **không được tạo mutationId mới**.
- `nowMillis` chỉ dùng sắp xếp/log thời gian; **không** dùng timestamp trên nhiều thiết bị làm concurrency control tuyệt đối.
- Save cục bộ **không** đợi HTTP; user vẫn có thể tiếp tục offline.
- Nếu user sửa hai lần, outbox có `op-8` và `op-9` theo trình tự; `notes` chỉ giữ body/revision mới nhất.

### 6.2. Vì sao không gọi WorkManager trong Room transaction?

Trong Repository:

~~~text
Room transaction:
    update notes + insert outbox
COMMIT
    -> schedule WorkManager sync
~~~

`WorkManager.enqueue` có database/scheduler riêng, **không chung transaction SQLite** của app. Không tạo cảm giác sai rằng một lời gọi WorkManager bên trong `withTransaction` sẽ là atomic commit giữa hai hệ thống.

Có một khoảng rủi ro:

~~~text
T0  Room commit note rev8 + outbox op8 thành công.
T1  Process crash trước khi gọi WorkManager.enqueue().
T2  Khởi động lại, không có Worker mới.
~~~

**Dữ liệu chưa mất khỏi Room**, nhưng cơ hội gửi lên server có thể **bị mất** nếu app không có đường recovery. Điều này là lý do phải chọn tình huống **R04** vào bộ hồi quy.

### 6.3. Reconciliation được thiết kế để đóng crash window

Thiết kế ứng dụng có thể gọi một hàm **`reconcilePendingWork`**:

- Khi app vào phiên mới (sau khi repository/WorkManager được khởi tạo).
- Sau mỗi save thành công.
- Khi login/network/auth state cho phép retry.
- Khi một Worker kết thúc có dữ liệu mới cần xử lý.
- Qua lịch nền phù hợp nếu sản phẩm yêu cầu và platform cho phép.

Hàm này **kiểm tra outbox thật**, sau đó enqueue unique work nếu còn pending. Nó phải hoạt động khi app process đã bị hủy trước đó.

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class NoteSyncScheduler(
    private val context: Context,
    private val dao: NoteDao
) {
    suspend fun reconcileAccount(
        accountId: String
    ) {
        if (!dao.hasPending(accountId)) return

        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .setInputData(
                    androidx.work.workDataOf(
                        "accountScope" to accountId
                    )
                )
                .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "notes-sync-" + accountId,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
~~~

**Giới hạn snippet:** `NotesSyncWorker` cần được triển khai và có dependency injection. Dùng accountId trong unique work name/Data chỉ để biểu diễn scope; trong sản phẩm thật cân nhắc **opaque account key** không chứa PII, bảo vệ WorkManager DB, và luôn kiểm tra account/session **lúc Worker chạy**. Code trên có thể tạo chuỗi Work dài nếu gọi quá thường xuyên; cần throttling/coalescing hoặc cơ chế drain với recovery.

**Vì sao `APPEND_OR_REPLACE`?** Giả sử W8 đang chạy và vừa đọc xong outbox. User lưu rev9 và gọi reconcile; nếu dùng `KEEP`, yêu cầu W9 có thể bị bỏ vì W8 vẫn RUNNING. Nếu W8 kết thúc sau lần kiểm tra cuối, rev9 có thể nằm chờ mà **không có Worker khác**. `APPEND_OR_REPLACE` có thể xếp một lượt kiểm tra nữa sau W8. Cần test race này, không coi enum tự bảo đảm tính đúng cho mọi thiết kế.

### 6.4. Tại sao không chỉ dùng ExistingWorkPolicy.KEEP?

`KEEP` không sai mọi nơi: nếu có một **consumer bảo đảm drain** và cơ chế wake-up/reconciliation loại trừ lost wake-up, nó có thể giảm enqueue thừa. Nhưng chỉ có đoạn:

~~~kotlin
workManager.enqueueUniqueWork(
    "notes-sync",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

thì **chưa chứng minh** mọi mutation mới khi Worker đang chạy sẽ được gửi. Khi dùng `KEEP`, test phải cố ý tạo cửa sổ “Worker đọc hết queue → mutation mới commit → enqueue bị bỏ vì Worker vẫn RUNNING → Worker return”.

### 6.5. Định nghĩa ranh giới save trong Compose

~~~text
User bấm Lưu
  -> ViewModel gọi OfflineNoteWriter.save(...)
  -> Room transaction COMMIT thành công
  -> UI hiện "Đã lưu trên thiết bị · Chờ đồng bộ"
  -> Scheduler reconcile
  -> Worker gửi khi đủ điều kiện
  -> Sau ACK hiện "Đã đồng bộ"
~~~

Nếu scheduler lỗi ngay sau Room commit, **không** được đổi trạng thái UI thành “Không lưu được” rồi đánh mất ý nghĩa đã commit. Nên báo trung thực: “Đã lưu trên thiết bị, đang chờ đồng bộ” và có đường reconcile. **Hai hành động commit và schedule có hai trạng thái lỗi khác nhau.**


## 7. Xử lý ACK phải có điều kiện, không xóa pending mù

### 7.1. Hợp đồng ACK từ server

~~~kotlin
data class NoteUploadAck(
    val accountId: String,
    val noteId: String,
    val mutationId: String,
    val acceptedLocalRevision: Long,
    val serverRevision: Long
)
~~~

**ACK hợp lệ** phải khớp ít nhất: account, note, mutation ID và local revision đã gửi. Ngoài match dữ liệu, response còn phải đến từ backend tin cậy qua HTTPS và tuân auth/session hiện tại. Server revision dùng cho concurrency control theo contract backend; không coi timestamp client là server version.

### 7.2. Transaction áp dụng ACK: xóa một mutation, giữ bản mới

~~~kotlin
import androidx.room.withTransaction

sealed interface AckApplyResult {
    data object CleanCurrentNote : AckApplyResult
    data object NewerEditStillPending : AckApplyResult
    data object AlreadyProcessed : AckApplyResult
    data object InvalidAck : AckApplyResult
}

class NoteAckApplier(
    private val database: NotesDatabase,
    private val dao: NoteDao
) {
    suspend fun applyAck(
        sent: NoteMutationEntity,
        ack: NoteUploadAck
    ): AckApplyResult {
        val matches =
            ack.accountId == sent.accountId &&
            ack.noteId == sent.noteId &&
            ack.mutationId == sent.mutationId &&
            ack.acceptedLocalRevision == sent.localRevision &&
            ack.serverRevision > 0L

        if (!matches) return AckApplyResult.InvalidAck

        return database.withTransaction {
            val deleted = dao.deleteAcknowledgedMutation(
                sequenceId = sent.sequenceId,
                mutationId = sent.mutationId,
                accountId = sent.accountId
            )

            if (deleted == 0) {
                return@withTransaction AckApplyResult.AlreadyProcessed
            }

            dao.advanceKnownServerRevision(
                accountId = sent.accountId,
                noteId = sent.noteId,
                serverRevision = ack.serverRevision
            )

            val cleaned = dao.clearPendingOnlyIfUnchanged(
                accountId = sent.accountId,
                noteId = sent.noteId,
                localRevision = sent.localRevision,
                mutationId = sent.mutationId
            )

            if (cleaned == 1) {
                AckApplyResult.CleanCurrentNote
            } else {
                AckApplyResult.NewerEditStillPending
            }
        }
    }
}
~~~

**Giải thích điều kiện CAS:**

- Khi ACK rev8 về, nếu Room vẫn rev8/op8 thì update **1 hàng**, clean note và xóa op8.
- Nếu Room đã rev9/op9, update note **0 hàng**; vẫn xóa **op8 đã được server ACK**, còn `op9` trong outbox và note **pending=true**.
- Nếu ACK sai identity/revision, **không** xóa mutation hoặc clean note.
- Nếu ACK đã được áp dụng và op8 không còn, xử lý lại kết quả `AlreadyProcessed`; không làm lại nghiệp vụ.
- Server revision được đưa vào dữ liệu đã biết khi ACK hợp lệ; ví dụ mặc định revision server **tăng đơn điệu theo note**. Phải kiểm tra contract backend trước khi dùng max revision.

### 7.3. Các điểm đáng kiểm tra kỹ trong code ACK

1. **Xóa đúng outbox row**, không `DELETE FROM note_outbox WHERE noteId=:id` vì có thể xóa op9 chưa ACK.
2. **Match mutationId + revision**; không dùng điều kiện `WHERE noteId=:noteId` đơn lẻ.
3. **Transaction bao quanh cả delete + conditional update**, để process crash không tạo trạng thái nửa vời.
4. **Check row count = 0/1** và quyết định hành vi khác nhau.
5. **Không dùng ACK cũ để ghi đè body** (ACK chỉ xác nhận mutation, không phải local edit mới).
6. **Không nhận ACK sai account** dù token HTTP hiện tại có thể đã đổi.
7. **Không đặt pending=false chỉ vì đã gửi HTTP**, vì timeout sau server commit có thể khiến client không biết kết quả.
8. **Nếu ACK báo conflict**, không tự cho là đã thành công; đưa vào conflict resolution đúng contract.

### 7.4. Bảng các trường hợp ACK dễ kiểm thử

| Room trước ACK | ACK | CAS rows | Outbox còn | Kết quả |
| --- | --- | ---: | --- | --- |
| rev8/op8 pending | rev8/op8 | **1** | Không còn op8 | Note clean |
| rev9/op9 pending; op8,op9 queued | rev8/op8 | **0** | **op9** | Note vẫn pending |
| rev9/op9 pending, op8 đã ACK | rev9/op9 | **1** | Không còn op9 | Note clean |
| rev8/op8 pending | ACK sai mutationId | Không chạy CAS | **op8** | InvalidAck, pending |
| rev8/op8 pending | ACK sai accountId | Không chạy CAS | **op8** | InvalidAck, pending |
| rev8 đã clean | ACK rev8 được replay ở client | Không update | Không còn op8 | AlreadyProcessed |
| rev8/op8 pending | HTTP timeout chưa thấy ACK | Không chạy CAS | **op8** | Chờ retry |

**Không dùng “server đã có body B” để suy op8 có thể xóa** nếu không có cách xác nhận identity/version an toàn của thao tác tương ứng. Có thể query idempotency status hoặc retry cùng key theo hợp đồng server.

## 8. Request gửi nhiều lần không có nghĩa server được áp dụng nhiều lần

### 8.1. Tại sao exactly-once network delivery không phải invariant thực tế?

~~~mermaid
sequenceDiagram
    participant Client as Android Worker
    participant Network as Network
    participant Server as API + database
    Client->>Network: PUT note, key=op-8, rev8
    Network->>Server: Request #1
    Server->>Server: Commit op-8 một lần
    Server-->>Network: ACK rev8/op8
    Network--xClient: ACK bị mất / timeout
    Client->>Client: Không biết server đã commit?
    Client->>Network: Retry SAME key=op-8, SAME payload
    Network->>Server: Request #2
    Server->>Server: Tìm idempotency result đã lưu
    Server-->>Client: ACK rev8/op8 trước đó
    Client->>Client: Room CAS + xóa op-8
~~~

Khi client timeout, không thể phân biệt chắc chắn chỉ từ exception giữa **request chưa tới server** và **server đã commit nhưng ACK mất**. Vì vậy một hướng an toàn là **retry cùng identity/payload** với idempotency contract.

### 8.2. Idempotency phải được thực hiện phía server

Client gửi:

~~~http
PUT /v1/notes/N-42
Authorization: Bearer <token>
Idempotency-Key: op-8
Content-Type: application/json

{"noteId":"N-42","localRevision":8,"body":"Bản B"}
~~~

**Lưu ý:** Ví dụ HTTP dùng placeholder `<token>`, không chứa credential thật. `Idempotency-Key` là ví dụ một giao ước API; **không có phép màu tự động** chỉ vì client gửi header. Backend phải **lưu kết quả theo key và kiểm tra payload**, đồng thời bảo đảm side effect không được commit hai lần.

Mẫu logic server:

~~~text
Transaction server:
  key = (authenticatedAccount, mutationId)
  Nếu key đã có với payload fingerprint trùng:
      trả lại ACK đã lưu, KHÔNG ghi note/sự kiện lần hai
  Nếu key đã có với payload khác:
      từ chối vì dùng lại ID sai
  Nếu key chưa có:
      kiểm tra version/precondition + authorization
      áp dụng mutation đúng một lần
      lưu idempotency result/ACK cùng transaction
COMMIT
~~~

**Điều cần kiểm thử:** nếu server lưu idempotency record **sau** khi commit business change bằng một transaction khác, crash đúng khoảng đó vẫn có thể tạo duplicate effect. Idempotency record và **mọi side effects cần at-most-once** phải được phối hợp nguyên tử hoặc bằng transactional outbox ở backend.

### 8.3. Retention của idempotency keys là một giới hạn thật

Server có thể giữ idempotency result trong một khoảng retention do API định nghĩa. Nếu client retry **sau khi key đã hết hạn** mà server coi như request mới, có nguy cơ áp dụng lại. Do đó:

- Client không tự nghĩ key tồn tại vĩnh viễn.
- Server có chính sách version/precondition hoặc lookup/ledger bền vững phù hợp để ngăn double-apply sau TTL.
- Test nên có ca retry **sau thời gian giữ key** nếu sản phẩm cần offline lâu.
- Không retry vô hạn với payload khác dưới cùng key.
- Nếu side effects như gửi email hoặc tạo hóa đơn, cơ chế dedupe phải bảo vệ **cả side effect**, không chỉ ghi note.

### 8.4. Không lẫn idempotency với conflict resolution

- **Idempotency:** cùng `op-8` gửi hai lần, **áp dụng một lần**.
- **Order/sequence:** `op-8` và `op-9` là **hai thay đổi khác nhau**, có thể cần xử lý đúng thứ tự.
- **Concurrency conflict:** thiết bị khác sửa server revision trong lúc client offline; server có thể trả `409 Conflict` hoặc `412 Precondition Failed`.
- **Merge policy:** quyết định giữ bản nào, tạo xung đột cho user xử lý hoặc áp business rules.

Một idempotency key đúng **không tự giải quyết** việc op9 đến server trước op8, hoặc hai thiết bị cùng sửa note. Backend/Repository phải có version precondition, sequential drain hoặc conflict protocol.

### 8.5. Retry thay đổi những gì?

| Thuộc tính | Retry **cùng** một mutation | Tạo mutation mới khi user sửa tiếp |
| --- | --- | --- |
| `accountId` | Không đổi | Thuộc account hợp lệ hiện hành |
| `noteId` | Không đổi | Thường cùng note nếu user sửa |
| `mutationId` | **Giữ nguyên** | **Tạo ID mới** |
| `localRevision` | **Giữ nguyên** | Tăng 8→9 |
| `bodySnapshot` | **Giữ nguyên** | Bản B→Bản C |
| Server idempotency result | Trả cùng ACK nếu đã commit | Xử lý new mutation |
| Room pending | Chỉ clean sau ACK đúng | New edit đặt pending=true |

**Điểm hồi quy P0:** nếu lập trình viên đổi Worker để tạo `UUID.randomUUID()` trong `doWork()` mỗi lần retry, contract idempotency bị phá, dù vẫn còn log “đã gửi thành công”.


## 9. Worker và bộ máy đồng bộ: test quyết định trên dữ liệu, không trên lịch

### 9.1. Phân loại kết quả HTTP thành domain outcomes

~~~kotlin
sealed interface UploadOutcome {
    data class Accepted(
        val ack: NoteUploadAck
    ) : UploadOutcome

    data object Retryable : UploadOutcome
    data object NeedsAuthentication : UploadOutcome
    data object Conflict : UploadOutcome
    data object InvalidRequest : UploadOutcome
}

interface NoteGateway {
    suspend fun upload(
        mutation: NoteMutationEntity
    ): UploadOutcome
}

interface ActiveAccount {
    fun activeAccountScope(): String?
}
~~~

`NoteGateway` được triển khai bằng HTTP client (ví dụ Retrofit/OkHttp), còn interface cho phép kiểm thử qua fake. Phân loại phải dựa trên backend contract:

| Tình huống | Domain outcome điển hình | Có xóa outbox không? |
| --- | --- | --- |
| ACK hợp lệ cùng mutation/revision | `Accepted` | **Có**, trong transaction với CAS |
| Network timeout, reset, 503, một số 429 | `Retryable` | **Không** |
| HTTP 401/token không hợp lệ | `NeedsAuthentication` | **Không** |
| HTTP 409 hoặc 412 precondition fail | `Conflict` | **Không**, chờ resolution |
| 400 payload vô hiệu | `InvalidRequest` | **Không**; báo lỗi cần sửa |
| Server ACK sai account/note/ID | `InvalidAck` khi kiểm tra | **Không**, điều tra |
| Worker bị cancel do OS | Coroutine cancellation | **Không** tự coi thành công |

**Lưu ý:** HTTP status chỉ là gợi ý. Một API có thể dùng 200 trả body báo conflict, 202 có processing pending, hoặc 409 kèm mã riêng; hãy dựa vào **hợp đồng API thật**. `IOException` sau server commit phải được coi là **kết quả không chắc chắn**, retry **cùng key**.

### 9.2. Một sync engine được tách khỏi WorkManager

~~~kotlin
enum class DrainResult {
    Drained,
    RetryLater,
    NeedsLogin,
    ConflictNeedsResolution,
    InvalidServerResponse,
    MorePending
}

class NotesSyncEngine(
    private val dao: NoteDao,
    private val gateway: NoteGateway,
    private val ackApplier: NoteAckApplier,
    private val accountSession: ActiveAccount
) {
    suspend fun drain(
        accountScope: String
    ): DrainResult {
        // Giới hạn batch để tránh chiếm tài nguyên vô hạn.
        repeat(100) {
            if (
                accountSession.activeAccountScope() !=
                accountScope
            ) {
                return DrainResult.NeedsLogin
            }

            val mutation =
                dao.oldestPending(accountScope)
                    ?: return DrainResult.Drained

            val outcome = try {
                gateway.upload(mutation)
            } catch (canceled: kotlinx.coroutines.CancellationException) {
                throw canceled
            } catch (io: java.io.IOException) {
                return DrainResult.RetryLater
            }

            // Một HTTP request có thể hoàn tất SAU logout.
            if (
                accountSession.activeAccountScope() !=
                accountScope
            ) {
                return DrainResult.NeedsLogin
            }

            when (outcome) {
                is UploadOutcome.Accepted -> {
                    when (
                        ackApplier.applyAck(
                            sent = mutation,
                            ack = outcome.ack
                        )
                    ) {
                        AckApplyResult.InvalidAck ->
                            return DrainResult.InvalidServerResponse

                        AckApplyResult.CleanCurrentNote,
                        AckApplyResult.NewerEditStillPending,
                        AckApplyResult.AlreadyProcessed -> {
                            // Có thể còn mutation khác.
                        }
                    }
                }

                UploadOutcome.Retryable ->
                    return DrainResult.RetryLater

                UploadOutcome.NeedsAuthentication ->
                    return DrainResult.NeedsLogin

                UploadOutcome.Conflict ->
                    return DrainResult.ConflictNeedsResolution

                UploadOutcome.InvalidRequest ->
                    return DrainResult.InvalidServerResponse
            }
        }

        return DrainResult.MorePending
    }
}
~~~

**Giới hạn demo:**

- Engine gửi **tuần tự** theo `sequenceId` để `op-8` không bị vượt bởi `op-9` trong cùng luồng. Nó giả định backend có thứ tự/version contract phù hợp.
- Code **chưa có lock liên process**. Worker thứ hai có thể đọc cùng mutation. Server idempotency bảo vệ kết quả; production có thể cần **lease/claim row** hoặc một consumer có quyền sở hữu và cơ chế phục hồi lease sau crash.
- `activeAccountScope` phải ánh xạ tới session/auth hợp lệ; không đưa account ID từ WorkData vào header rồi mặc nhiên tin nó. Nếu user chuyển account trong khi request chạy, **không áp ACK dưới session mới**.
- `repeat(100)` là giới hạn batch minh họa. Khi còn outbox, Worker trả trạng thái cần chạy tiếp, không báo sạch.
- Không tự xử lý conflict bằng `DELETE outbox` hoặc ghi đè note. Cần policy merge/user intervention được kiểm thử riêng.
- Nếu backend hỗ trợ batch/parallel uploads, bài test phải mở rộng thứ tự và race. **Đây không phải implementation bảo đảm exactly-once delivery.**

### 9.3. Adapter WorkManager là lớp mỏng

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class NotesSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val engine: NotesSyncEngine
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountScope = inputData.getString(
            "accountScope"
        ) ?: return Result.failure()

        return when (engine.drain(accountScope)) {
            DrainResult.Drained ->
                Result.success()

            DrainResult.RetryLater,
            DrainResult.MorePending ->
                Result.retry()

            DrainResult.NeedsLogin,
            DrainResult.ConflictNeedsResolution,
            DrainResult.InvalidServerResponse ->
                Result.failure()
        }
    }
}
~~~

Worker có tham số `engine` cần **WorkerFactory/DI**, và WorkManager phải được cấu hình theo contract. `Result.retry()` dùng WorkManager backoff, không bảo đảm chạy ngay hoặc số lần cố định. `Result.failure()` không có nghĩa “xóa pending”: outbox còn nguyên, cần đường **resume từ thao tác user, đăng nhập lại hoặc conflict resolution**.

**Vì sao `MorePending` cũng retry?** Batch chạm ngưỡng 100 vẫn còn hàng cần gửi; `retry` đưa request trở lại scheduler nhưng có thể bị chậm vì backoff. Production có thể enqueue work kế tiếp hoặc chia batch có fairness; test phải kiểm tra cả tình huống >100 mutations.

### 9.4. Một unique work không thay server idempotency

`WorkManager.enqueueUniqueWork` giúp phối hợp những WorkRequests của **app**, nhưng không ngăn mọi duplicate ở mạng:

- WorkManager có thể retry một Worker sau crash/timeout.
- Process chết ngay **sau server commit nhưng trước client ACK**.
- Hai thiết bị có scheduler độc lập.
- Network/proxy có thể lặp request theo cách client không điều khiển.
- Một Worker cũ có thể chạy cạnh Worker mới nếu orchestration/cancellation sai.

Bởi vậy test cần **hai oracle độc lập**: số HTTP attempts và số lần server **áp dụng mutation**.

## 10. Fake server mô phỏng ACK bị mất nhưng mutation đã commit

Đây là **ca hồi quy có giá trị cao** khi muốn bắt lỗi gửi lặp: không chỉ fake một HTTP 500, mà fake đúng “server đã thành công và client không nhận được ACK”.

### 10.1. Fake idempotent gateway lưu ledger

~~~kotlin
import java.io.IOException

class FakeIdempotentGateway : NoteGateway {

    private val acknowledged =
        mutableMapOf<Pair<String, String>, Pair<String, NoteUploadAck>>()

    var requestAttempts: Int = 0
        private set

    var appliedEffects: Int = 0
        private set

    var dropNextAckAfterCommit: Boolean = false

    override suspend fun upload(
        mutation: NoteMutationEntity
    ): UploadOutcome {
        requestAttempts += 1

        val key = mutation.accountId to mutation.mutationId
        val payloadFingerprint =
            mutation.noteId + "|" +
            mutation.localRevision + "|" +
            mutation.bodySnapshot

        val cached = acknowledged[key]

        val ack = if (cached != null) {
            check(cached.first == payloadFingerprint) {
                "Mutation ID tái dùng với payload khác"
            }
            cached.second
        } else {
            appliedEffects += 1

            NoteUploadAck(
                accountId = mutation.accountId,
                noteId = mutation.noteId,
                mutationId = mutation.mutationId,
                acceptedLocalRevision = mutation.localRevision,
                serverRevision = 51L + appliedEffects
            ).also {
                acknowledged[key] = payloadFingerprint to it
            }
        }

        if (dropNextAckAfterCommit) {
            dropNextAckAfterCommit = false
            // Server đã lưu ledger, nhưng client chỉ thấy timeout.
            throw IOException("Simulated lost ACK")
        }

        return UploadOutcome.Accepted(ack)
    }
}
~~~

**Giới hạn fake:** Đây là simulation **tuần tự trong một test**, không phải server thread-safe. `requestAttempts` có thể bằng 2, nhưng `appliedEffects` **phải bằng 1** đối với cùng mutation. Backend phải có **atomic idempotency ledger và business commit**; concurrent-requests test thuộc lớp server riêng.

### 10.2. Kịch bản kiểm thử rõ oracle

~~~text
Given:
  Note rev8/op8 pending trong Room.
  Fake gateway.dropNextAckAfterCommit = true.

When:
  SyncEngine.drain(account-A) lần 1.
Then:
  Fake appliedEffects = 1.
  Fake requestAttempts = 1.
  Room rev8/op8 vẫn pending; outbox op8 còn.
  Result = RetryLater.

When:
  SyncEngine.drain(account-A) lần 2.
Then:
  Fake appliedEffects vẫn = 1.
  Fake requestAttempts = 2.
  ACK match rev8/op8, Room pending=false.
  Outbox không còn op8; Result = Drained.
~~~

**Test này phân biệt được** “đã gửi HTTP hai lần” và “server ghi hai lần”. Nếu sau retry `appliedEffects=2`, hệ thống vi phạm bất biến `INV-04` dù user cuối có thể chỉ thấy một note.

### 10.3. Negative test: mutationId mới khi retry

Nếu code sai biến retry của `op-8` thành `op-8-retry-2`, fake gateway sẽ thấy key mới và `appliedEffects` tăng lên 2. **Bộ hồi quy phải bắt được điều đó.**

Nếu server dedupe chỉ dựa vào `noteId`, nó có thể **bỏ nhầm op9** (thay đổi hợp lệ sau op8). Vì vậy idempotency scope là **mutation**, không phải “mọi request đến cùng note đều là trùng”.

### 10.4. Vì sao chỉ fake HTTP 500 là chưa đủ?

HTTP 500 có thể xảy ra **trước** server commit; retry sau đó chỉ là attempt mới hợp lệ. Để bắt duplicate effect, fake phải hỗ trợ cả:

- **Lỗi trước commit:** server chưa apply mutation.
- **Lỗi sau commit trước ACK:** server đã apply, client không biết.
- **ACK thành công:** client có bằng chứng để clear local.
- **Same key/different payload:** server reject mismatch.
- **Concurrent duplicate requests:** backend test chứng minh atomic dedupe.

Với client, ca “lỗi sau commit” là bắt buộc. Với backend, cần test **hai HTTP requests cùng key đến đồng thời**—fake một luồng không chứng minh được tính nguyên tử.


## 11. Hồi quy từ những interleavings dễ bỏ sót

### 11.1. ACK rev8 đến sau edit rev9

~~~mermaid
sequenceDiagram
    participant UI as Compose/ViewModel
    participant DB as Room
    participant W as Worker
    participant S as Server
    UI->>DB: Save "Bản B", rev8/op8
    W->>DB: Load outbox op8
    W->>S: Send op8/rev8
    UI->>DB: Save "Bản C", rev9/op9
    S-->>W: ACK op8/rev8
    W->>DB: Transaction delete op8 + CAS rev8
    Note over DB: CAS returns 0 because current rev9/op9
    W->>DB: Load op9
    W->>S: Send op9/rev9
    S-->>W: ACK op9/rev9
    W->>DB: Delete op9 + CAS rev9 -> 1
~~~

**Oracle tại ACK đầu:** body C, revision 9, `pendingSync=true`, `pendingMutationId=op-9`, outbox **op9 tồn tại**. Một kiểm thử chỉ nhìn ACK đầu HTTP 200 có thể bỏ lỡ bug nguy hiểm này.

### 11.2. Hai consumers đọc cùng outbox row

~~~text
T0  W1 SELECT oldestPending() -> op8
T1  W2 SELECT oldestPending() -> op8
T2  W1 upload op8
T3  W2 upload op8
T4  Server ledger áp dụng op8 một lần
T5  W1 applyAck -> xóa op8 + clean rev8
T6  W2 applyAck -> AlreadyProcessed, không clean lại
~~~

Trong demo DAO, hai Workers có thể cùng đọc; server dedupe và `DELETE ... WHERE sequenceId + mutationId` giúp client **không xóa nhầm**. Để giảm redundant requests và bảo vệ ordering trong production, dùng **atomic claim/lease** trên outbox hoặc một consumer độc quyền, kèm timeout/recovery nếu process chết giữa lease.

### 11.3. Không dùng Thread.sleep để tạo race

Muốn giữ Worker đúng lúc W8 đã đọc op8 và chờ ACK, hãy dùng gate điều khiển được:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

class PausedGateway(
    private val delegate: NoteGateway
) : NoteGateway {
    val entered = CompletableDeferred<Unit>()
    val release = CompletableDeferred<Unit>()

    override suspend fun upload(
        mutation: NoteMutationEntity
    ): UploadOutcome {
        entered.complete(Unit)
        release.await()
        return delegate.upload(mutation)
    }
}
~~~

Test có thể:

~~~text
1. Seed rev7 sạch.
2. Save rev8/op8.
3. Launch sync async.
4. Await PausedGateway.entered.
5. Save rev9/op9 trong Room transaction.
6. PausedGateway.release.complete(Unit).
7. Await sync completion.
8. Assert Room/outbox/server theo INV-05.
~~~

Không đợi “500 ms để chắc request đã đi”; thời gian trên CI không ổn định và test dễ flaky. Gate `CompletableDeferred` khiến thứ tự sự kiện rõ ràng.

### 11.4. Crash sau commit trước enqueue

~~~text
T0  Room transaction save rev8/op8 COMMIT.
T1  Tiêm crash trước WorkManager.enqueue.
T2  Khởi tạo lại process/database ở test instance mới.
T3  Reconcile gọi hasPending(account-A) -> true.
T4  Enqueue WorkManager sync.
T5  Gateway ACK op8/rev8.
T6  Room note clean, outbox trống, server applied=1.
~~~

Đây là tình huống **khác** process death giữa request. Cần test cả hai vì **cửa sổ mất work** khác nhau.

### 11.5. Logout giữa request và ACK

~~~text
T0  Account A login, Worker A gửi op8.
T1  Request đang bay qua mạng.
T2  User logout A và login B.
T3  Server ACK cho A trở về.
T4  Worker phải kiểm tra session/account scope lại.
~~~

Expected: không dùng session B để tiếp tục gửi op9 của A; không hiển thị note A trong UI B; không clear hoặc hiển thị ACK sai account. Nếu server đã commit cho A, khi A đăng nhập lại vẫn có thể retry op8 với **cùng key** để hoàn tất trạng thái local theo chính sách.

**Không suy rằng cancel WorkManager đủ để rollback request đã tới server.** Logout/cancel không hoàn nguyên một commit mạng đã xảy ra. Account authorization và idempotency vẫn cần kiểm thử ở backend.

### 11.6. Cửa sổ giữa “queue rỗng” và Worker return

~~~text
W8: SELECT oldestPending() -> null (queue trống).
UI: Save rev9/op9 commit thành công.
UI: enqueueUniqueWork(KEEP, W9).
WorkManager: W8 vẫn RUNNING -> bỏ W9.
W8: return Result.success().
Room: op9 vẫn pending; không còn work kế tiếp.
~~~

Đây là **lost wake-up** ngay cả khi Worker có vòng `while(queue not empty)`. “Worker luôn drain” **không đủ** chứng minh đã đóng race quanh lần query cuối cùng. `APPEND_OR_REPLACE` có thể xếp lần check sau; hoặc dùng protocol consumer generation/claim bền vững và reconciliation.

### 11.7. HTTP 409 do hai thiết bị cùng sửa

Giả sử:

~~~text
Server N-42: serverRevision=51, body=A.
Phone A offline: rev8/op8, body=B, baseServerRevision=51.
Tablet B online: serverRevision tăng thành 52, body=D.
Phone A online: gửi op8 với If-Match=51.
Server: 409 Conflict hoặc 412 Precondition Failed.
~~~

**Oracle:** Phone A không xóa op8; local body B vẫn tồn tại; server body D còn nguyên đến khi user/merge policy quyết định. **Không** retry vô hạn `409` với cùng precondition rồi gọi `Result.success`; cần trạng thái conflict rõ và thử merge/resolve riêng.

### 11.8. Double tap không giống network retry

~~~text
Một thao tác Lưu hợp lệ -> tạo một mutation ID.

Người dùng nhấn Lưu hai lần trong 100 ms:
  - App có thể vô tình tạo hai thao tác khác nhau.
  - Sản phẩm có thể chủ ý cho hai lưu độc lập.
  - Nút có thể cần disable đến khi transaction xong.
~~~

Kiểm thử phải có **hợp đồng UX**: một lần nhấn tạo một mutation; hai taps cùng intention được debounce/serialize nếu sản phẩm yêu cầu. Đừng dùng idempotency server để thay quy tắc tạo operation ID phía client.


## 12. Chọn lớp kiểm thử theo rủi ro và oracle

### 12.1. Mỗi rủi ro cần đúng nơi quan sát

| Lớp | Test phù hợp | Không chứng minh được một mình |
| --- | --- | --- |
| **Kotlin unit** | Mapping retry, permission/account guard, policy, điểm ưu tiên | SQLite rollback |
| **Room integration** | Atomic note+outbox, unique keys, CAS 0/1, migration | Server dedupe hoặc scheduler |
| **Repository + fake gateway** | Lost ACK, stale ACK, conflict, snapshot identity | HTTP header/serialization thật |
| **HTTP client + MockWebServer** | `Idempotency-Key`, auth, body, timeout, parsing | Server atomic idempotency ledger |
| **WorkManager integration** | Unique work, constraints, retry, worker cancellation | Chính xác giờ chạy trên mọi thiết bị |
| **Compose UI** | Nhãn saved/pending/synced, nút Lưu/click behavior | Database/server end-to-end correctness |
| **Device/end-to-end** | Offline, process recreation, network reconnect, upgrade, account switch | Mọi race hiếm, mọi server partition |
| **Backend integration** | Dedupe ledger, concurrent duplicate requests, preconditions, side effects | Local Room/UI state |

Một test kết thúc ở `assertEquals(WorkInfo.State.SUCCEEDED)` **không bảo vệ được** bất biến `INV-05` nếu Worker đã vô tình clear pending của rev9.

### 12.2. Test pyramid dựa trên rủi ro

~~~mermaid
flowchart TB
    EndToEnd["E2E thiết bị: ít ca, xuyên lớp, chi phí cao"]
    Integration["Room/Repository/WorkManager/API integration: transaction + race trọng yếu"]
    Unit["Unit: nhiều ca policy, mapping, side-effect rules"]
    Unit --> Integration
    Integration --> EndToEnd
~~~

Đặt phần lớn kiểm thử **gần nơi lỗi sinh ra**, rồi có một số ca xuyên hệ thống để bắt lỗi ghép nối. Không cần biến mọi biến thể timeout thành một E2E test 5 phút.

### 12.3. Vì sao fake DAO chưa đủ cho transaction?

Một fake Repository có thể giả “toàn bộ hoặc không gì” mà **không** thực thi SQLite unique constraints, foreign keys, transaction rollback hoặc query SQL. Với `INV-01/INV-02/INV-05/INV-12`, cần Room trên SQLite thật (in-memory để test nhanh hoặc file DB cho migration/restart). Fake DAO chỉ phù hợp khi mục tiêu là UI/ViewModel.

### 12.4. Vì sao MockWebServer chưa đủ cho tính đúng server?

MockWebServer ghi nhận header/body và mô phỏng response/connection loss, nhưng **không tự thực thi** server transaction/idempotency. Để chứng minh mỗi mutation apply một lần, cần fake ledger có contract rõ và **backend integration test** với hai requests cùng key đến đồng thời.

### 12.5. Đừng biến test scheduler thành đồng hồ bấm giây

WorkManager dùng constraints, standby, Doze và retry backoff. Kiểm thử scheduling nên dùng **WorkManagerTestInitHelper/TestDriver**, quan sát điều kiện hợp lệ, không `Thread.sleep` và không suy rằng WorkManager chạy chính xác 1 giây sau enqueue.

Một ca device thực tế có thể **đo độ trễ** để phát hiện regression hiệu năng, nhưng chậm vài phút **khác** với mất note nếu dữ liệu vẫn pending bền vững.

## 13. Room integration tests: rollback, CAS, outbox không bị xóa nhầm

### 13.1. Thiết lập SQLite in-memory qua Android instrumentation

Ví dụ lớp test:

~~~kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteRoomRegressionTest {

    private lateinit var database: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun openDatabase() {
        val context =
            ApplicationProvider.getApplicationContext<
                android.content.Context
            >()

        database = Room.inMemoryDatabaseBuilder(
            context, NotesDatabase::class.java
        ).build()

        dao = database.noteDao()
    }

    @After
    fun closeDatabase() {
        database.close()
    }

    @Test
    fun insertOutboxFailureRollsBackNoteRevision() = runBlocking {
        val writer = OfflineNoteWriter(
            database = database,
            dao = dao,
            // Cố tình trả cùng ID ở cả hai lần save.
            createMutationId = { "op-dup" },
            nowMillis = { 1_000L }
        )

        val first = writer.save(
            "account-A", "N-42", "Bản B"
        )
        assertEquals(1L, first.localRevision)

        var secondSaveFailed = false
        try {
            writer.save("account-A", "N-42", "Bản C")
        } catch (_: Exception) {
            secondSaveFailed = true
        }

        assertTrue(secondSaveFailed)

        val note = checkNotNull(
            dao.getNote("account-A", "N-42")
        )
        assertEquals("Bản B", note.body)
        assertEquals(1L, note.localRevision)
        assertEquals("op-dup", note.pendingMutationId)

        val stillPending = checkNotNull(
            dao.oldestPending("account-A")
        )
        assertEquals("op-dup", stillPending.mutationId)
        assertEquals("Bản B", stillPending.bodySnapshot)
    }
}
~~~

**Vì sao test này bắt lỗi mất dữ liệu?** Ở lần save thứ hai, `upsertNote` có thể chạy **trước** khi `insertMutation` bị unique constraint chặn. `database.withTransaction` phải rollback cả lần save thứ hai, nên note vẫn là Bản B và outbox vẫn op-dup.

**Phạm vi:** Đây là instrumented test thực thi Room/SQLite, không phải JVM unit test thuần. Cần cấu hình AndroidX Test/Room đúng versions và không dùng `allowMainThreadQueries` chỉ để giấu lỗi production.

### 13.2. Test ACK cũ không clear revision mới

Trong cùng lớp test, mỗi test bắt đầu với một **in-memory DB mới** từ `@Before`. Không cộng dữ liệu với test trên.

~~~kotlin
@Test
fun staleAckDoesNotClearNewerEdit() = runBlocking {
    // Seed note rev7 sạch (server rev51).
    dao.upsertNote(
        NoteEntity(
            accountId = "account-A",
            noteId = "N-42",
            body = "Bản A",
            localRevision = 7L,
            pendingSync = false,
            pendingMutationId = null,
            lastAckedLocalRevision = 7L,
            lastServerRevision = 51L
        )
    )

    val generatedIds = ArrayDeque(
        listOf("op-8", "op-9")
    )
    val writer = OfflineNoteWriter(
        database, dao,
        createMutationId = { generatedIds.removeFirst() },
        nowMillis = { 1_000L }
    )

    writer.save("account-A", "N-42", "Bản B")
    val sent = checkNotNull(
        dao.oldestPending("account-A")
    )
    assertEquals("op-8", sent.mutationId)

    writer.save("account-A", "N-42", "Bản C")

    val applier = NoteAckApplier(database, dao)
    val result = applier.applyAck(
        sent,
        NoteUploadAck(
            accountId = "account-A",
            noteId = "N-42",
            mutationId = "op-8",
            acceptedLocalRevision = 8L,
            serverRevision = 52L
        )
    )

    assertEquals(
        AckApplyResult.NewerEditStillPending,
        result
    )

    val current = checkNotNull(
        dao.getNote("account-A", "N-42")
    )
    assertEquals("Bản C", current.body)
    assertEquals(9L, current.localRevision)
    assertTrue(current.pendingSync)
    assertEquals("op-9", current.pendingMutationId)
    assertEquals(52L, current.lastServerRevision)

    val next = checkNotNull(
        dao.oldestPending("account-A")
    )
    assertEquals("op-9", next.mutationId)
    assertEquals(9L, next.localRevision)
}
~~~

**Oracle quan trọng:** `ACK rev8` đã xóa `op-8` nhưng **không** đánh dấu note rev9 đã đồng bộ. Một test chỉ assert “ACK thành công” là yếu hơn nhiều.

### 13.3. Test ACK sai identity không xóa outbox

~~~kotlin
@Test
fun wrongMutationAckKeepsPending() = runBlocking {
    val writer = OfflineNoteWriter(
        database, dao,
        createMutationId = { "op-8" },
        nowMillis = { 1_000L }
    )
    writer.save("account-A", "N-42", "Bản B")
    val sent = checkNotNull(
        dao.oldestPending("account-A")
    )

    val result = NoteAckApplier(
        database, dao
    ).applyAck(
        sent,
        NoteUploadAck(
            accountId = "account-A",
            noteId = "N-42",
            mutationId = "op-WRONG",
            acceptedLocalRevision = 1L,
            serverRevision = 52L
        )
    )

    assertEquals(AckApplyResult.InvalidAck, result)
    assertNotNull(dao.oldestPending("account-A"))
    assertTrue(
        checkNotNull(
            dao.getNote("account-A", "N-42")
        ).pendingSync
    )
}
~~~

Case này phải được mở rộng với **sai accountId**, **sai noteId** và **sai revision**; không một trường hợp nào được xóa pending. Nếu remote API trả ACK sai, Worker dừng/gắn lỗi cần điều tra thay vì tự tiếp tục một cách mù quáng.

### 13.4. Test rev9 ACK cuối cùng clean note

Sau ACK rev8 và khi outbox còn `op-9`, gửi `op-9`, nhận ACK đúng rev9, CAS nên ảnh hưởng **1 hàng**. Test cần assert:

~~~text
Room N-42:
  body="Bản C"
  localRevision=9
  pendingSync=false
  pendingMutationId=null
  lastAckedLocalRevision=9
  lastServerRevision=53

Outbox account-A:
  không còn op8 hay op9
~~~

Chú ý: `lastServerRevision=53` là số của fixture giả lập. Không tự giả định server ở sản phẩm thật luôn cộng đúng 1 trong mọi request nếu không có contract tương ứng.

### 13.5. Room in-memory khác file-based persistence test

`Room.inMemoryDatabaseBuilder` giỏi kiểm tra SQL/transaction nhưng **không** kiểm chứng reopen file sau process death. Để kiểm tra recovery:

1. Dùng file database trong test storage, có tên riêng cho từng ca.
2. Ghi note+outbox rồi **đóng database instance**.
3. Tạo database instance mới trỏ **cùng file** mà không xóa dữ liệu.
4. Xác nhận revision/mutation ID còn nguyên.
5. Chạy reconciliation và sync với fake server.
6. Cleanup file test sau khi hoàn tất.

Không gọi `close()` của in-memory DB rồi tạo mới và nghĩ đó là một process death test—**in-memory database không lưu qua reopen**.

### 13.6. Migration regression là một loại mất dữ liệu khác

Nếu release tăng Room schema từ version 5 lên 6, lập **MigrationTestHelper**/instrumentation test dùng schema exported:

~~~text
Fixture DB v5:
  note N-42 rev8/op8 pending
  outbox op8 có bodySnapshot "Bản B"

Upgrade lên v6 bằng migration chính thức.

Oracle:
  note vẫn có body B, rev8 pending;
  outbox vẫn đúng mutationId, payload, account;
  không tự chuyển pending=false;
  không phá unique constraints hay thứ tự gửi;
  reconcile ở v6 vẫn có thể upload op8.
~~~

Không dùng `fallbackToDestructiveMigration()` để “cho test xanh” đối với dữ liệu ghi chú người học quan trọng. Cần kiểm thử cả **readback after migration** và đường sync sau upgrade; chỉ thấy version tăng mà không throw exception là chưa đủ.

### 13.7. Trường hợp SQLite transaction thành công nhưng process chết

Một local Room `withTransaction` commit thành công có ý nghĩa khác “đã flush lên remote”. Dữ liệu có thể tồn tại trên đĩa nhưng WorkManager chưa được enqueue, hoặc server chưa phản hồi. **Test phải phân biệt ba bề mặt**: local DB, WorkManager DB và server ledger, không chỉ gọi chung là “đã lưu”.


## 14. Kiểm thử WorkManager, HTTP client và UI không lẫn oracle

### 14.1. WorkManagerTestInitHelper và TestDriver

Theo Android Developers, artifact `androidx.work:work-testing` hỗ trợ `WorkManagerTestInitHelper` và `TestDriver` để mô phỏng constraints/initial delays/periodic conditions mà không phải chờ theo đồng hồ thực.

Ví dụ minh họa **integration scheduling** với Worker thử đơn giản:

~~~kotlin
import androidx.test.core.app.ApplicationProvider
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.impl.utils.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper

fun enqueueAndReleaseNetworkConstraintForTest() {
    val context =
        ApplicationProvider.getApplicationContext<
            android.content.Context
        >()

    val configuration = Configuration.Builder()
        .setExecutor(SynchronousExecutor())
        .build()

    WorkManagerTestInitHelper.initializeTestWorkManager(
        context,
        configuration
    )

    val request =
        OneTimeWorkRequestBuilder<FakeMarkerWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

    val wm = WorkManager.getInstance(context)
    wm.enqueue(request).result.get()

    val driver = checkNotNull(
        WorkManagerTestInitHelper.getTestDriver(context)
    )
    driver.setAllConstraintsMet(request.id)

    // Tiếp tục quan sát WorkInfo/marker của FakeMarkerWorker.
}
~~~

**Cần hiểu:**

- `FakeMarkerWorker` là Worker giả lập được định nghĩa trong test project, **không phải class có sẵn** trong AndroidX; snippet minh họa cấu trúc dùng TestDriver.
- `SynchronousExecutor` từ WorkManager giúp test executor đồng bộ, nhưng Worker dùng suspend/coroutines có semantics riêng.
- Test có constraints không cần thực sự bật Wi-Fi hay chờ mạng máy; TestDriver đánh dấu điều kiện **trong WorkManager test mode**.
- Test integration phải đảm bảo WorkManager được **khởi tạo một lần** theo cấu hình test; nếu app đã khởi tạo WorkManager production trước, cần isolated test runner/application.
- Không dùng TestDriver để giả vờ HTTP sẽ thành công: HTTP result thuộc fake gateway/MockWebServer riêng.

### 14.2. Kiểm thử CoroutineWorker implementation

Android Developers đề xuất `TestListenableWorkerBuilder` cho những Worker implementation, nhất là `CoroutineWorker`, khi muốn test `doWork()` với fake dependencies mà không dựng cả scheduler. Một test implementation nên kiểm tra:

~~~text
Given:
  fake sync engine kết thúc với DrainResult.Drained.
When:
  NotesSyncWorker.doWork().
Then:
  Result.success.

Given:
  fake engine trả RetryLater hoặc MorePending.
Then:
  Result.retry.

Given:
  fake engine trả NeedsLogin, ConflictNeedsResolution
  hoặc InvalidServerResponse.
Then:
  Result.failure; outbox không bị xóa.
~~~

Đây là **test mapping** ở adapter; vẫn cần test engine/Room để chứng minh giữ dữ liệu. Vì `NotesSyncWorker` dùng custom constructor injection, test phải cung cấp `WorkerFactory` hoặc tạo factory phù hợp với builder và dependency của dự án. Không tự đưa `engine` thành static singleton chỉ để làm test dễ hơn.

### 14.3. Unique work KEEP vs APPEND_OR_REPLACE

Thiết lập race có kiểm soát:

~~~text
T0  W8 RUNNING; test giữ W8 ngay sau khi nó đọc queue rỗng.
T1  UI transaction commit rev9/op9.
T2  Scheduler enqueue work cho account-A.
T3  Cho W8 return.
T4  Quan sát WorkInfo + Room/outbox + fake server.
~~~

**Với KEEP** và không có recovery: yêu cầu W9 có thể bị bỏ; sau T4 op9 còn pending mãi. Test negative phải bắt được.

**Với APPEND_OR_REPLACE**: một yêu cầu W9 mới có thể được xếp sau W8. Test positive phải chứng minh sau khi work tiếp theo chạy **op9 được ACK**, không chỉ chứng minh `enqueue` trả success.

Chú ý `APPEND` có thể khiến work nối thêm vào một chain đã **FAILED/CANCELLED** bị fail/cancel theo prerequisite. `APPEND_OR_REPLACE` tránh kế thừa terminal failure kiểu này; vẫn cần hạn chế chuỗi lớn. `REPLACE` hủy work cũ, nhưng hủy client không thu hồi request đã đến server. Phải có test idempotency ngay cả khi dùng REPLACE.

### 14.4. MockWebServer kiểm tra HTTP contract

Với client Retrofit/OkHttp, dùng MockWebServer ở lớp network integration để xác nhận header và body:

~~~kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import java.util.concurrent.TimeUnit

fun verifyIdempotencyHeader(
    client: YourNoteHttpClient
) {
    val server = MockWebServer()

    try {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """{"accountId":"account-A",
                       "noteId":"N-42",
                       "mutationId":"op-8",
                       "acceptedLocalRevision":8,
                       "serverRevision":52}"""
                )
        )
        server.start()

        // Trong test project, cấu hình client.baseUrl
        // thành server.url("/"). Không gọi backend thật.
        client.sendMutationToTestServer(
            baseUrl = server.url("/").toString(),
            mutationId = "op-8"
        )

        val request = server.takeRequest(
            3, TimeUnit.SECONDS
        )
        assertNotNull(request)
        assertEquals(
            "op-8",
            request!!.getHeader("Idempotency-Key")
        )
        assertEquals("PUT", request.method)
    } finally {
        server.shutdown()
    }
}
~~~

`YourNoteHttpClient` và `sendMutationToTestServer` là **test adapter do ứng dụng định nghĩa**, không phải API OkHttp. Snippet minh họa cách kiểm tra HTTP contract, cần khớp phiên bản MockWebServer đang dùng; không coi code standalone có thể build. Trong test thật còn assert path, payload snapshot, token scope (không log token), timeout và error mapping.

**Hai điều cần tách:**

- MockWebServer chứng minh **client gửi cùng `Idempotency-Key` và payload** qua retry.
- Backend integration chứng minh **server dedupe và transaction** trong nhiều request concurrent/after crash.

### 14.5. Compose test trạng thái “Đã lưu cục bộ” không đồng nghĩa “Đã đồng bộ”

Một component thuần UI:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

data class NoteCardUi(
    val body: String,
    val pendingSync: Boolean
)

@Composable
fun NoteSyncStatus(note: NoteCardUi) {
    Text(
        text = if (note.pendingSync) {
            "Đã lưu trên thiết bị · Chờ đồng bộ"
        } else {
            "Đã đồng bộ"
        },
        modifier = Modifier.testTag("note-sync-status")
    )
}
~~~

Compose instrumentation test:

~~~kotlin
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Rule
import org.junit.Test

class NoteSyncStatusTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun pendingNoteNeverClaimsSynced() {
        composeTestRule.setContent {
            NoteSyncStatus(
                NoteCardUi(
                    body = "Bản C",
                    pendingSync = true
                )
            )
        }

        composeTestRule.onNodeWithTag(
            "note-sync-status"
        ).assertTextEquals(
            "Đã lưu trên thiết bị · Chờ đồng bộ"
        )
    }
}
~~~

Test này chỉ xác minh **render từ state**. Để kiểm tra UI thực sự cập nhật sau Room transaction, thêm ViewModel/repository instrumentation test với Flow và state transitions `pending=true → false` sau ACK đúng. Không dùng UI test để thay SQL CAS test.

### 14.6. UI double tap cần quy tắc rõ

Nếu sản phẩm coi hai taps gần nhau là **một intention**, test nên:

1. Seed note rev7.
2. Render màn Compose, nhập Bản B.
3. Bấm Lưu hai lần khi event xử lý chưa xong.
4. Kiểm tra Repository nhận **một** save intention hợp lệ và Room/outbox chỉ có op8.
5. Nếu sản phẩm cho phép hai thao tác độc lập, thì mỗi thao tác phải có mutationId/revision riêng, không reuse ID với payload khác.

Không chỉ kiểm tra nút có `enabled=false` ở một frame rồi kết luận race đã đóng. Các event callbacks có thể chạy trước recomposition; guard/reentrancy ở ViewModel/Repository hoặc event owner vẫn cần đúng.

### 14.7. Test với process death, không nhầm force-stop

| Thao tác thử | Ý nghĩa | Không suy ra |
| --- | --- | --- |
| Hủy Activity/rotate | UI lifecycle/restore | Process đã chết |
| Kill process bằng cơ chế test phù hợp | App instance RAM mất, DB trên đĩa còn | Force-stop semantics |
| `adb shell am force-stop` | App vào trạng thái stopped do người dùng/hệ thống | WorkManager phải chạy ngay khi force-stop |
| Xóa app data/reinstall | Database cục bộ có thể bị xóa | Outbox chắc chắn còn như process death |
| Toggle Airplane/Wi-Fi | Thay đổi đường mạng | Request đã tới server hay chưa |
| Server disconnect-after-commit | ACK ambiguity | Mọi timeout đều sau commit |

`Force-stop` có semantics scheduling riêng; WorkManager có cơ chế xử lý khi app được khởi chạy lại, nhưng **không hứa tự đánh thức app ngay trong stopped state**. Test process-recreation cần dùng cách tạo/kill process phù hợp trên device/emulator; test recovery local DB có thể chạy file-based, không cần kill thật mỗi lần.

## 15. Tập hồi quy có thể thực thi: test IDs, fixtures và release gates

### 15.1. Chia ba tầng test theo chi phí

**Nhóm P0:** chạy sau mọi thay đổi đường ghi/sync/DB/auth; luôn chặn phát hành nếu fail.

| Test ID | Rủi ro | Fixture + trigger | Oracle cuối |
| --- | --- | --- | --- |
| **REG-01** | R01 | Room save, force unique constraint failure | Rollback note và outbox nhất quán |
| **REG-02** | R01 | Offline save rev8/op8 | Room body B, rev8 pending, op8 tồn tại |
| **REG-03** | R03 | ACK rev8 sau edit rev9 | CAS 0; body C rev9/op9 pending |
| **REG-04** | R02 | Server commit, ACK lost, retry | 2 attempts, 1 server effect, Room sạch sau ACK |
| **REG-05** | R05 | Hai requests concurrent cùng ID | Server 1 effect; client không mất outbox |
| **REG-06** | R06 | Logout A khi request A pending, login B | Không gửi/hiển thị dữ liệu A dưới B |
| **REG-07** | R07 | Server 409 sau edit thiết bị khác | Outbox và local body giữ; server không bị ghi đè |
| **REG-08** | R08 | Upgrade DB v5→v6 với pending outbox | Revision/mutation/payload còn; có thể reconcile |
| **REG-09** | R03 | ACK sai note/account/ID/revision | InvalidAck, outbox giữ nguyên |
| **REG-10** | R04 | Crash sau Room commit trước enqueue | Reopen + reconcile cuối cùng gửi op8 |
| **REG-11** | R02 | Retry same ID nhưng payload khác | Server reject, không double apply |
| **REG-12** | R01 | UI báo success sau save transaction fail | UI không báo đã lưu khi rollback |

**Nhóm P1**: chọn theo phần code đổi và môi trường; gồm concurrency, recovery và quan sát UI.

| Test ID | Tình huống | Oracle |
| --- | --- | --- |
| **REG-13** | W8 sắp return, save rev9 và enqueue KEEP | Phát hiện lost wake-up nếu không recovery |
| **REG-14** | APPEND_OR_REPLACE cùng timeline | Rev9 cuối cùng được xử lý |
| **REG-15** | 100+ pending mutations | Không bỏ hàng, giới hạn batch/retry hợp lệ |
| **REG-16** | Retry sau process recreation | Stable mutation ID/payload, không double effect |
| **REG-17** | WorkManager network constraint chưa thỏa | Room pending không bị clear |
| **REG-18** | Worker bị cancel giữa network | Outbox vẫn tồn tại trừ khi ACK hợp lệ đã commit |
| **REG-19** | UI pending và clean transitions | Không hiển thị “Đã đồng bộ” trước ACK đúng |
| **REG-20** | User double tap Save | Một intention hoặc hai hợp lệ theo UX contract |
| **REG-21** | 401 login expired | Không xóa outbox, yêu cầu login; không retry nóng |
| **REG-22** | Chuyển background/rotate | ViewModel/Room không mất note đã commit |
| **REG-23** | Server idempotency key TTL hết hạn | Không apply trùng nhờ contract/version policy |
| **REG-24** | ACK lặp hoặc out-of-order | Không clear nhầm revision mới |
| **REG-25** | Hết mạng giữa nhiều mutations | Giữ những mutation chưa ACK, resume đúng thứ tự |

**Nhóm P2**: exploratory/device matrix, đo latency/performance/UX sau các thay đổi không trực tiếp ảnh hưởng dữ liệu.

| Test ID | Tình huống | Oracle |
| --- | --- | --- |
| **REG-26** | Doze/App Standby trì hoãn sync | Không mất outbox; trạng thái UI trung thực |
| **REG-27** | Room có 10.000 mutations | Index/query không quá chậm; memory bounded |
| **REG-28** | Mất mạng nhiều ngày rồi reconnect | Retry/backoff và dedupe đúng contract |
| **REG-29** | Thiết bị Android API thấp nhất được support | Không crash do API/permissions |
| **REG-30** | Thiết bị API mới + battery optimization | Không nhầm hoãn lịch với mất dữ liệu |
| **REG-31** | App UI đổi theme/localization khi pending | Nhãn nghĩa đúng, không báo synced nhầm |
| **REG-32** | Server trả 429 Retry-After | Backoff theo contract, không flood request |


### 15.2. Bảng truy vết thay đổi đến test: cách ra quyết định trước merge

| Khu vực thay đổi | Rủi ro được kích hoạt mạnh | Test **phải** xem xét lại |
| --- | --- | --- |
| Room DAO, `@Upsert`, indices, `withTransaction` | Mất note, outbox không nguyên tử, phá identity | REG-01, 02, 03, 08, 09 |
| Logic ACK/CAS | ACK cũ clear revision mới | REG-03, 09, 24 |
| HttpClient/Retrofit, retry/backoff | Timeout sau commit, key/payload sai | REG-04, 05, 11, 16, 23 |
| WorkManager unique policy/constraints | Lost wake-up, bỏ việc, retry chậm | REG-10, 13, 14, 17, 18 |
| Login/logout, multi-account | Lộ dữ liệu, gửi bằng session sai | REG-06, 21 |
| API server idempotency ledger | Double effect sau retry/concurrency | REG-04, 05, 11, 23 |
| API server 409/precondition policy | Ghi đè mutation từ thiết bị khác | REG-07, 25 |
| Schema migration/backup | Xóa outbox, hỏng account scope | REG-08, 16, 20 |
| Compose/ViewModel save UI | “Đã đồng bộ” giả, duplicate user intention | REG-12, 19, 20, 22 |
| Target SDK/background execution | Hoãn schedule, process lifecycle | REG-17, 18, 26, 29, 30 |

**Không chỉ chọn theo file đổi trực tiếp.** Một thay đổi của endpoint HTTP có thể ảnh hưởng WorkManager và Room ACK; thay đổi DAO có thể làm UI báo sai. Từ một diff, hãy vẽ đường đi dữ liệu và chỉ ra các bất biến bị đụng tới.

### 15.3. Ví dụ ngân sách 40 phút cho smoke gate trước merge

Giả định thời gian dưới đây chỉ là **số minh họa**, không phải benchmark dự án:

| Mã lựa chọn | Test | Thời gian giả định | Điều phát hiện nổi bật |
| --- | --- | ---: | --- |
| **A** | REG-01 | 4 phút | Atomic transaction/rollback |
| **B** | REG-03 | 6 phút | ACK cũ không clear rev mới |
| **C** | REG-04 | 7 phút | Lost ACK, duplicate effect |
| **D** | REG-06 | 6 phút | Account switch an toàn |
| **E** | REG-10 | 5 phút | Crash commit→enqueue recovery |
| **F** | REG-14 | 6 phút | APPEND_OR_REPLACE không mất wake-up |
| **G** | REG-19 | 3 phút | UI nhãn đúng khi pending |
| **H** | REG-08 | 9 phút | DB migration giữ outbox |
| **I** | REG-26 | 15 phút | Doze/standby device behavior |

**Kịch bản 1 — Release chỉ sửa scheduler, ACK và HTTP retry; không đổi schema:**

~~~text
Chọn A + B + C + D + E + F + G
= 4 + 6 + 7 + 6 + 5 + 6 + 3
= 37 phút (còn 3 phút buffer).
~~~

**Kịch bản 2 — Release có DB migration quan trọng:**

~~~text
Chọn A + B + C + D + E + G + H
= 4 + 6 + 7 + 6 + 5 + 3 + 9
= 40 phút.
~~~

**Điểm quyết định:** Đây chỉ là **fast feedback/smoke gate**. Nó không thay bộ **P0 release gate đầy đủ**, vì vẫn còn test P0 khác như server concurrent dedupe, conflict, migration thật trên nhiều schema và ACK mismatch. Nếu một ca P0 cần thiết chưa chạy, **không** tuyên bố bản build đủ điều kiện phát hành chỉ vì nhóm 37/40 phút xanh. Đưa test còn lại vào release pipeline hoặc chặn phát hành theo chính sách.

### 15.4. Nguyên tắc khi hai test phát hiện cùng một rủi ro

Nếu hai test đều kiểm tra “ACK rev8 sau edit rev9”:

- Room integration chạy nhanh phát hiện **SQL CAS sai**.
- End-to-end chạy chậm phát hiện **ghép UI, Worker, HTTP, DB** sai.

Chúng **không hoàn toàn trùng nhau**. Nhưng ba E2E tests cùng hành vi, chỉ khác nội dung note A/B/C, thường không tăng detection coverage đáng kể so với một E2E và một data-driven unit/DAO test. Giữ **test đại diện có oracle mạnh** trong fast gate, mở rộng biến thể ở nightly/release suite.

### 15.5. Ghi nhận quyết định bỏ hoãn rủi ro

Nếu không đủ thời gian chạy một test P1/P2, ghi lại:

~~~text
Risk: R12 / Doze delay
Test deferred: REG-26
Reason: Không đổi scheduler/targetSdk trong bản này.
Existing coverage: WorkManager constraints integration REG-17 pass.
Residual risk: Thiết bị OEM có thể hoãn sync lâu hơn.
Owner: Mobile QA
Next trigger: Nightly device matrix.
Release impact: Không làm giảm yêu cầu P0.
~~~

Đừng ghi “bỏ vì không quan trọng” khi chưa đánh giá ảnh hưởng. Rủi ro có thể tăng khi release kế tiếp đổi target SDK, WorkManager version hoặc hành vi network.

## 16. Bài thực hành tổng hợp: chọn và chứng minh test trước release

### Dữ kiện cố định cho toàn bài

Một app Android dùng **Compose/ViewModel → Room → WorkManager → HTTPS API**. Mỗi mutation có identity riêng và backend giữ idempotency ledger đủ lâu theo hợp đồng. Để dễ kiểm tra, các ca sau đều sử dụng note N-42 của account-A nhưng **độc lập**, trừ khi đề nêu một timeline nối tiếp.

~~~text
Baseline:
  accountId           = account-A
  noteId              = N-42
  body                = "Bản A"
  localRevision       = 7
  pendingSync         = false
  pendingMutationId   = null
  serverRevision      = 51

Save 1:
  new body            = "Bản B"
  localRevision       = 8
  mutationId          = op-8

Save 2 (nếu tình huống có):
  new body            = "Bản C"
  localRevision       = 9
  mutationId          = op-9

Server ACK format:
  accountId, noteId, mutationId,
  acceptedLocalRevision, serverRevision

Rule:
  Room CAS chỉ clear pending khi revision và
  pendingMutationId khớp ACK.
  HTTP retry cùng mutation giữ ID và payload.
  Backend cùng (accountId,mutationId)+same payload
  áp dụng một effect, trả cùng ACK.
~~~

### Phần A — tính điểm và chọn rủi ro

Dùng công thức `R = S × L × D` của mục 4:

| Ca | Rủi ro | S | L | D |
| --- | --- | ---: | ---: | ---: |
| A1 | Server commit nhưng ACK mất | 5 | 4 | 5 |
| A2 | ACK rev8 đến sau edit rev9 | 5 | 4 | 5 |
| A3 | Crash sau Room commit trước enqueue | 5 | 4 | 4 |
| A4 | Account switch trong request | 5 | 3 | 5 |
| A5 | UI báo synced khi còn pending | 4 | 4 | 3 |
| A6 | WorkManager bị Doze hoãn | 2 | 4 | 2 |

Câu hỏi:

1. Tính R cho A1–A6.
2. Xếp giảm dần, xử lý đồng điểm như thế nào?
3. Chọn **4 rủi ro đầu** cho cuộc họp triage, nhưng giải thích vì sao điểm số **không** thay security/release gate.
4. Nếu release chỉ đổi Compose localization, cần chạy nguyên E2E battery/Doze trước mỗi commit không? Có test nào vẫn bắt buộc do policy?

### Phần B — server commit rồi ACK mất

**Ca độc lập** bắt đầu baseline rev7 sạch:

~~~text
T0  Save "Bản B" -> Room rev8/op8 pending.
T1  Worker gửi op8 lần thứ nhất.
T2  Server áp dụng op8 đúng một lần, serverRevision=52.
T3  ACK bị mất; client nhận IOException.
T4  Worker retry CÙNG op8 và payload B.
T5  Server trả lại ACK rev8/op8/serverRev52.
T6  Client apply ACK vào Room.
~~~

Câu hỏi:

1. Ở T3, Room đang có body/revision/pending/outbox thế nào?
2. Ở T4, requestAttempts bao nhiêu? mutationId/payload có đổi không?
3. Ở T5, `appliedEffects` của server là mấy? Nếu là 2, sai bất biến nào?
4. Ở T6, CAS ảnh hưởng mấy hàng? Note/outbox cuối cùng ra sao?
5. Nếu server chỉ trả 200 không chứa ID/revision thì có đủ cơ sở clear outbox không?
6. Test client và test backend cần những oracle nào khác nhau?

### Phần C — ACK rev8 đến sau khi đã sửa rev9

**Ca độc lập** bắt đầu baseline rev7 sạch:

~~~text
T0  Save B -> rev8/op8 pending.
T1  Worker lấy snapshot op8 và đang gửi.
T2  User Save C -> rev9/op9 pending;
    outbox chứa op8 + op9.
T3  Server ACK op8/rev8/serverRev52.
T4  NoteAckApplier.applyAck(op8, ACK8).
T5  Worker gửi op9, server ACK rev9/serverRev53.
T6  NoteAckApplier.applyAck(op9, ACK9).
~~~

Câu hỏi:

1. Sau T2, note hiện tại và các hàng outbox thế nào?
2. T4 CAS update bao nhiêu hàng, `AckApplyResult` nào?
3. T4 có được xóa cả op8 và op9 không?
4. T5 phải gửi snapshot body nào và mutationId nào?
5. Sau T6, note có pending không, lastAckedLocalRevision bằng bao nhiêu?
6. Nếu app chỉ kiểm tra `WHERE noteId=:id` để clear pending thì sai ở mốc nào?

### Phần D — transaction và lost wake-up

**D1: Transaction failure** — từ baseline rev7 sạch, Save B làm `upsertNote` thành công trong transaction nhưng `insertMutation` ném exception vì vi phạm unique constraint.

**D2: Crash window** — từ baseline riêng, Save B COMMIT note+op8, process chết ngay trước `enqueueUniqueWork`; mở lại app, Room còn op8 nhưng không có Worker pending.

**D3: KEEP race** — từ baseline riêng, W8 đang RUNNING và đã đọc queue rỗng; ngay sau đó Save C commit rev9/op9, scheduler enqueue bằng `KEEP` (bị bỏ vì W8 còn RUNNING), W8 return success.

Câu hỏi:

1. Trong D1, Room có giữ body B không? UI có được báo đã lưu không?
2. Trong D2, dữ liệu có bị mất khỏi Room không? Cần một trigger/phép kiểm tra nào để gửi op8?
3. Trong D3, tại sao WorkInfo SUCCEEDED vẫn không chứng minh sync hoàn tất?
4. Nếu đổi sang `APPEND_OR_REPLACE`, điều gì phải quan sát để kết luận D3 đã được sửa?
5. Vì sao `Thread.sleep(1000)` không phải cách đáng tin để kiểm thử D3?

### Phần E — chuyển account và server conflict

**E1 — Account switch:** A có op8 pending, Worker A đang gửi; user logout A và login B trước khi ACK A trở về.

**E2 — Conflict:** Account A và thiết bị Tablet B cùng có note N-42; server ban đầu revision 51. Tablet B đã tạo server revision 52/body D, trong khi Phone A offline tạo op8/body B với base revision 51. Khi Phone A gửi điều kiện version cũ, server trả 409/412.

Câu hỏi:

1. Ở E1, Worker A có được dùng token/session B để gửi op8 của A không?
2. Nếu server của A đã commit trước logout, cancel WorkManager có tự đảo commit đó không?
3. Ở E2, local body B và op8 có được xóa khi nhận 409 không?
4. Có nên retry 409 vô hạn bằng cùng precondition rồi đánh dấu WorkManager SUCCEEDED không?
5. Chọn các test IDs hồi quy phù hợp để chứng minh E1/E2.

### Phần F — chọn smoke gate 40 phút

Dùng bảng chi phí mục 15.3. Hai tập thay đổi là **hai trường hợp độc lập**:

- **F1:** Thay đổi ACK/CAS, HTTP retry và scheduler; **không** có DB migration. Chọn A+B+C+D+E+F+G.
- **F2:** Có DB migration; chọn A+B+C+D+E+G+H.

Câu hỏi:

1. Tính tổng thời gian F1 và phần còn lại của ngân sách 40 phút.
2. Tính tổng thời gian F2.
3. Vì sao test `REG-26` 15 phút không nhất thiết nằm trong fast gate nếu không đổi target SDK/background policy?
4. F1/F2 đã đủ tuyên bố phát hành được chưa? Còn thiếu bằng chứng loại nào?
5. Nếu REG-04 fail nhưng tất cả test UI đều xanh, có được publish không?

### Phần G — tự thiết kế test plan

Viết ít nhất **12 test cases** có cấu trúc:

~~~text
ID:
Risk / Invariant:
Given:
When:
Then (Room, outbox, server attempts/effects, UI nếu liên quan):
Test layer:
Priority P0/P1/P2:
Release gate:
~~~

Bắt buộc có: atomic rollback; ACK lost/server commit; stale ACK; duplicate concurrent requests; wrong ID ACK; crash after commit before enqueue; KEEP race; APPEND_OR_REPLACE recovery; logout/auth switch; conflict 409; DB migration; UI false-synced.

**Tách Given/When/Then và nêu expected row count/identity.** Không viết chung “chạy sync rồi kiểm tra đúng” vì câu đó không thể bảo vệ rủi ro cụ thể.


## 17. Đáp án bài thực hành và bảng đối chiếu

### Đáp án A — tính điểm rủi ro

| Ca | Phép tính | Điểm R | Mức ưu tiên trong ví dụ |
| --- | --- | ---: | --- |
| **A1** | 5 × 4 × 5 | **100** | Cao nhất, cùng A2 |
| **A2** | 5 × 4 × 5 | **100** | Cao nhất, cùng A1 |
| **A3** | 5 × 4 × 4 | **80** | Tiếp theo |
| **A4** | 5 × 3 × 5 | **75** | Tiếp theo |
| **A5** | 4 × 4 × 3 | **48** | Ưu tiên sau nhóm dữ liệu/account |
| **A6** | 2 × 4 × 2 | **16** | Chủ yếu là latency/điều kiện thiết bị |

**A1.** Điểm là `R = S × L × D`; không cộng ba tiêu chí thành “độ nguy hiểm”.

**A2.** Thứ tự giảm dần: **A1 = A2 (100), A3 (80), A4 (75), A5 (48), A6 (16)**. Khi cùng điểm, xét đường code bị sửa, lịch sử sự cố, test nào bắt được nhiều invariant, chi phí và hậu quả người dùng; không cần tạo thứ hạng giả.

**A3.** Bốn rủi ro cao nhất là **A1/A2/A3/A4**. Nhưng một trường hợp rò account có thể bị đánh giá là P0 **ngay cả nếu điểm đo được thấp**. Điểm chỉ hỗ trợ triage; chính sách release data/security vẫn là gate.

**A4.** Nếu chỉ đổi Compose localization, không nhất thiết chạy toàn bộ test Doze ở mỗi commit. Nên chạy test UI ngữ nghĩa nhãn `REG-19/REG-31` và tập P0 bắt buộc theo policy. **Full P0 release gate** và những ca E2E quy định vẫn phải hoàn tất trước phát hành; triage nhanh không miễn trách nhiệm này.

### Đáp án B — server commit nhưng ACK bị mất

**B1.** Sau T3 (HTTP attempt đầu thất bại từ góc nhìn client), Room giữ:

~~~text
account-A / N-42:
  body="Bản B"
  localRevision=8
  pendingSync=true
  pendingMutationId=op-8

Outbox:
  op-8 rev8 bodySnapshot="Bản B"

Server:
  serverRevision=52
  appliedEffects=1
~~~

Client chưa có ACK nên **không được xóa outbox** hay báo “Đã đồng bộ”.

**B2.** Khi T4 **đã gửi lại** request, tổng attempts là **2**: request đầu ở T1, retry ở T4. Retry giữ nguyên `mutationId=op-8`, `localRevision=8`, `bodySnapshot="Bản B"` và đúng account/note. Không tạo `op-8-retry-2`.

**B3.** Server nhận 2 attempts nhưng **`appliedEffects=1`** nhờ ledger. Nếu bằng 2, vi phạm **INV-04** và thiết kế idempotency có lỗi.

**B4.** Ở T6, nếu current note vẫn rev8/op8 như đề cho, CAS update **1 hàng**, outbox op8 được xóa trong cùng transaction. Note cuối có body B, rev8, `pendingSync=false`, `pendingMutationId=null`, `lastAckedLocalRevision=8`, `lastServerRevision=52`.

**B5.** Một HTTP 200 **không có identity/version được kiểm tra theo contract** chưa đủ để client suy ra đúng mutation được xác nhận. Cần ACK cụ thể hoặc cách đối soát an toàn của API.

**B6.** Test client phải assert same key/payload trên attempts và Room pending→clean chỉ sau ACK. Test server phải assert **atomic one-effect** cho cùng key (kể cả concurrent), payload mismatch bị reject, result lặp được trả nhất quán, side effects không lặp.

### Đáp án C — ACK rev8 sau edit rev9

**C1.** Sau T2:

~~~text
Room note:
  body="Bản C"
  localRevision=9
  pendingSync=true
  pendingMutationId=op-9

Outbox:
  op-8, rev8, bodySnapshot="Bản B"
  op-9, rev9, bodySnapshot="Bản C"
~~~

**C2.** ACK8 khớp `op-8/rev8`, nhưng current Room là `rev9/op-9`. CAS **0 hàng**, trả `AckApplyResult.NewerEditStillPending`. Mốc xác nhận server rev52 có thể được cập nhật trong trường `lastServerRevision` theo contract.

**C3.** **Không.** Chỉ xóa **op8 đã ACK**, giữ **op9**. Nếu `DELETE FROM outbox WHERE noteId=N-42` sẽ xóa cả op9, gây mất dữ liệu.

**C4.** Worker phải gửi **`op-9`**, `localRevision=9`, `bodySnapshot="Bản C"`. Không gửi body hiện tại của op9 dưới key op8.

**C5.** Sau T6, nếu không có sửa đổi mới hơn rev9, CAS **1 hàng**; note body C, rev9, `pendingSync=false`, `pendingMutationId=null`, `lastAckedLocalRevision=9`, `lastServerRevision=53`; outbox trống.

**C6.** SQL chỉ dùng `WHERE noteId=:id` sẽ đánh dấu note sạch tại **T4** khi ACK rev8 về, dù op9 chưa được server ACK. Đây là vi phạm **INV-05**.

### Đáp án D — rollback, crash window và KEEP race

**D1.** `withTransaction` rollback toàn bộ lần save khi `insertMutation` ném lỗi. Room giữ baseline **Bản A/rev7/pending=false**, không có outbox mới; UI **không** được báo đã lưu Bản B.

**D2.** Note B/rev8 và outbox op8 **không mất khỏi Room** vì transaction đã commit. Nhưng chưa có Worker được schedule. Cần **reconciliation** đọc `hasPending` khi app mở lại hoặc ở sự kiện nền hợp lệ, enqueue lại để gửi op8 với ID cũ. Test file-based DB + reopen, không dùng in-memory DB mới trống.

**D3.** W8 có thể `Result.success` sau khi đã đọc queue rỗng; yêu cầu W9 bị `KEEP` bỏ, còn op9 trong outbox. `WorkInfo.SUCCEEDED` chỉ nói W8 kết thúc, **không** nói dữ liệu local đã được server ACK.

**D4.** Với `APPEND_OR_REPLACE`, test cần quan sát **một lượt work kế tiếp** đọc op9, server ACK đúng, Room rev9 clean/outbox không còn op9. Chỉ assert “có WorkRequest trong database” chưa đủ.

**D5.** `Thread.sleep(1000)` không đảm bảo Worker đạt đúng vị trí race; CI nhanh/chậm khác nhau. Dùng `CompletableDeferred` hoặc test scheduler/fake gate, chờ đúng event cần tạo và assert trạng thái cuối.

### Đáp án E — account switch và conflict

**E1.** **Không.** Worker A không được gửi mutation account-A với token/session account-B. Sau request bất đồng bộ, kiểm tra account scope trước khi áp ACK và trước request kế tiếp. Không lộ UI/cached note A trong phiên B.

**E2.** **Không.** Cancel WorkManager chỉ dừng việc ở phía client theo semantics hiện hành; server commit đã xảy ra không tự được đảo ngược. Khi A login lại có thể reconcile op8 bằng **cùng idempotency key** nếu policy cho phép.

**E3.** **Không.** Với 409/412, giữ local body B/rev8, outbox op8 và trạng thái conflict; server body D/revision52 vẫn cần được tôn trọng. Không `DELETE` outbox hoặc ghi đè server một cách im lặng.

**E4.** **Không.** Retry mãi với cùng precondition đã stale gây lỗi lặp/tiêu tài nguyên. Cần bước resolve/merge, có thể yêu cầu user; Worker dừng theo trạng thái không retry nóng, giữ bằng chứng conflict.

**E5.** Test hồi quy phù hợp: `REG-06` (account switch), `REG-21` (auth expired), `REG-07` (409), `REG-25` (nhiều mutation/network), và backend authorization/precondition tests. Các test đều phải đo Room/outbox **và** server; không chỉ kiểm tra screen toast.

### Đáp án F — ngân sách 40 phút

**F1.** `4 + 6 + 7 + 6 + 5 + 6 + 3 = 37 phút`. Buffer **3 phút**.

**F2.** `4 + 6 + 7 + 6 + 5 + 3 + 9 = 40 phút`. Buffer **0 phút**.

**F3.** `REG-26` (Doze/standby) phù hợp nightly/device matrix hoặc khi sửa target SDK/background scheduling. Nó không phát hiện trực tiếp một lỗi ACK CAS hay atomic outbox, trong khi chi phí 15 phút. Tuy nhiên, nếu sản phẩm có cam kết chạy nền quan trọng hoặc thay đổi scheduler, tăng ưu tiên theo rủi ro thật.

**F4.** **Chưa đủ phát hành.** Đây chỉ là smoke gate. Trước release cần P0 suite đầy đủ và các integration/e2e/server contract tests liên quan, kiểm tra account isolation, version conflict, migration và app trên API devices được hỗ trợ.

**F5.** **Không publish.** `REG-04` fail nghĩa server apply trùng hoặc client không bảo vệ pending khi ACK mất; đây là P0 data integrity, dù UI test đều xanh.

### Đáp án G — 12 test cases mẫu có oracle độc lập

| ID | Given → When | Then cần assert | Layer / Priority |
| --- | --- | --- | --- |
| **G01** | Baseline rev7 → save B nhưng insert outbox lỗi | Room vẫn rev7/A; không mutation rác | Room / P0 |
| **G02** | Save rev8/op8 → offline | B/rev8 pending + op8 snapshot B tồn tại | Room / P0 |
| **G03** | Server commit op8 rồi ACK mất → retry | Attempts 2, effects 1, same key, Room clean sau ACK | Engine + fake server / P0 |
| **G04** | W8 gửi op8 → save rev9/op9 → ACK8 | CAS0, C/rev9 pending, outbox op9 còn | Room + gate / P0 |
| **G05** | Hai uploads cùng key op8 concurrently | Server ledger/effect count đúng 1 | Backend / P0 |
| **G06** | ACK của op8 ghi mutationId khác | InvalidAck; pending và outbox không đổi | Room / P0 |
| **G07** | Room rev8/op8 commit → crash trước enqueue | File DB còn op8; reconcile xếp work; cuối cùng ACK | File DB + WorkManager / P0 |
| **G08** | W cũ RUNNING, đã query rỗng → save op9 + KEEP | Test phát hiện op9 bị orphan nếu thiếu recovery | WorkManager / P1 |
| **G09** | Timeline G08 nhưng APPEND_OR_REPLACE | Work kế tiếp gửi op9; Room sạch sau ACK | WorkManager / P1 |
| **G10** | Session A gửi op8 → user login B → ACK A | Không dùng session B; không lộ cache A | Engine/UI + backend / P0 |
| **G11** | Server rev52 do thiết bị khác, client gửi If-Match 51 | Conflict 409/412; local body B/op8 giữ | API + Room / P0 |
| **G12** | DB v5 có op8 pending → migration v6 | Giữ revision, outbox, identity, không destructive | Migration / P0 |

**Cách tự đánh giá đáp án:** Mỗi ca phải có *fixture* rõ, *điểm tiêm lỗi* cụ thể, *bằng chứng mong đợi* ở ít nhất một lớp và *lý do phát hiện một invariant*. Nếu test chỉ assert `Result.success` hoặc HTTP 200, nó chưa trả lời câu hỏi về **mất dữ liệu và áp dụng lặp**.

## 18. Chẩn đoán hồi quy theo triệu chứng

| Triệu chứng | Khả năng lỗi gốc | Điều cần kiểm tra ngay |
| --- | --- | --- |
| User thấy toast “Đã lưu”, DB không có note | UI báo trước commit hoặc rollback bị bỏ qua | Transaction result, error mapping, REG-01/12 |
| Room có note nhưng server không bao giờ có | Outbox thiếu, schedule lost wake-up | Room note/outbox, REG-02/10/13 |
| Server có hai bản ghi từ một thao tác | Retry đổi key, server dedupe không atomic | Request IDs, ledger, REG-04/05/11 |
| Server đã lưu nhưng app vẫn retry | ACK timeout, response mapping/transaction fail | Retained op ID, fake lost ACK, REG-04 |
| App báo synced sau khi user sửa mới | CAS chỉ match noteId | Revision/mutationId, REG-03/09 |
| 401 bị retry vô hạn | Auth error bị coi là transient | `DrainResult.NeedsLogin`, REG-21 |
| 409 bị ghi đè tự động | Không có conflict resolution | Remote base version, REG-07 |
| App A logout nhưng Worker tiếp tục gửi bằng token B | Account/session scope không được kiểm tra lại | REG-06, backend authorization |
| Sửa N-42 ở hai thiết bị rồi mất một bản | Sai version/precondition hoặc blind upsert | 409/412, merge tests |
| WorkManager báo SUCCEEDED nhưng vẫn pending | Worker chỉ đọc queue một lần trước mutation mới | Lost wake-up test REG-13/14 |
| Đổi schema, old notes còn mà pending outbox mất | Migration bỏ queue/identity | REG-08, exported schema tests |
| Process bị kill và app không tiếp tục sync | State chỉ ở RAM, không reconcile | File DB reopening/REG-10/16 |
| Fake DAO xanh, release SQLite fail | Fake không có constraints/transaction | Room real SQLite REG-01/03 |
| Test flaky trên CI | Sleep/race không điều khiển | Deferred gates, TestDriver |
| Biểu tượng đang đồng bộ xuất hiện mãi khi offline | Chưa phân biệt pending với running | UI state từ Room + WorkInfo |
| Một note gửi hàng trăm request khi server 503 | Retry không backoff, chain không coalesce | Retry policy, work queue, rate limits |
| Work bị cancel nhưng server vẫn đổi dữ liệu | HTTP đã tới server trước cancel | Idempotency/saga semantics |
| Dữ liệu account A hiện sau login B | Không clear cache/ViewModel/query scope | REG-06/UI account switch |
| Last sync timestamp mới nhưng body cũ | Dùng thời gian làm oracle thay revision | ACK body/version, Room current mutation |
| Giảm hiệu năng khi hàng chục nghìn pending | Outbox thiếu index, batch không bounded | Query plan, REG-27 |

### 18.1. Log correlation ID thay vì log nội dung ghi chú

Một trace kỹ thuật giả lập:

~~~text
accountScope:           opaque-scope-A
noteId:                 N-42
mutationId:             op-8
localRevision:          8
attemptNumber:          2
workerId:               worker-xyz
remoteStatus:           accepted-idempotent-replay
serverRevision:         52
ackApplyResult:         CleanCurrentNote
outboxRowsRemaining:    0
uiSyncState:            synced
bodyPayload:            NOT_LOGGED
authToken:              NOT_LOGGED
~~~

Trong production, noteId/accountScope cũng có thể là dữ liệu nhận dạng; cần pseudonymization/retention theo chính sách. **Không** log nội dung note thật, token, full HTTP body, email hoặc dữ liệu người học vào Logcat/analytics chỉ để debug một test.

### 18.2. Tại sao “sửa bằng retry nhiều hơn” có thể làm tình hình tệ?

Nếu lỗi gốc là server áp dụng mutation hai lần, tăng retry từ 3 lên 10 **tăng cơ hội kích hoạt double effect**. Nếu lỗi là CAS clear nhầm rev9, retry không phục hồi note đã mất khỏi outbox. Nếu lỗi là migration xóa pending, một Worker mới không thể gửi payload đã mất.

Vì vậy luôn xác định **lớp đang phá invariant** trước khi chỉnh policy retry. Với một lỗi dữ liệu, recovery đúng phải bảo vệ identity, payload và quyền truy cập trước khi tăng tần suất gửi.


## 19. Checklist nghiệm thu trước khi chọn bộ hồi quy và phát hành

### 19.1. Kiểm tra hợp đồng nghiệp vụ

- [ ] Đã phân biệt **đã lưu cục bộ**, **chờ đồng bộ** và **đã đồng bộ thật** trên UI.
- [ ] Một lần Save hợp lệ tạo **một local revision/mutation identity** theo UX contract.
- [ ] Note và outbox mutation được commit trong **một Room transaction**.
- [ ] Retry giữ `mutationId`, `localRevision`, `accountId` và `bodySnapshot`.
- [ ] Server ghi idempotency result **cùng business commit** hoặc có cơ chế tương đương chống double effect.
- [ ] Cùng ID/payload retry có thể lặp request nhưng **không** lặp effect.
- [ ] Cùng ID với payload khác bị phát hiện/reject.
- [ ] ACK có đủ identity/revision và được xác thực theo backend contract.
- [ ] CAS với `revision + mutationId`, không clear pending mù theo noteId.
- [ ] Outbox chỉ xóa mutation đã ACK hợp lệ, không xóa các revision mới.
- [ ] 409/412 conflict giữ local changes cho tới khi resolution hợp lệ.
- [ ] Khi logout/account switch, Worker không gửi/đối soát bằng session của người khác.

### 19.2. Kiểm tra bền vững và điều phối

- [ ] Transaction fail rollback note và outbox cùng nhau.
- [ ] Crash sau commit trước enqueue được recovery bằng reconciliation.
- [ ] Process recreation không làm mutation ID/payload biến mất.
- [ ] WorkManager constraint/retry được kiểm thử bằng test helper và fake gateway.
- [ ] `KEEP` chỉ được dùng nếu đã đóng được lost wake-up; nếu dùng `APPEND_OR_REPLACE`, đã xét coalescing/backlog.
- [ ] Nếu có hai Worker đồng thời, backend idempotency và local claim/ACK xử lý được.
- [ ] Không giữ note/pending mutations chỉ trong ViewModel, Singleton hoặc `WorkManager.Data`.
- [ ] WorkInfo `SUCCEEDED` không được dùng làm nguồn sự thật cho tất cả notes sạch.
- [ ] Dữ liệu offline được giữ khi HTTP 401/409/429/503, timeout hoặc Worker cancellation theo đúng policy.
- [ ] Tác vụ >batch size có kế hoạch tiếp tục, không cắt mất phần còn lại.
- [ ] Khi app bị force-stop không hứa tiếp tục ngay; có cơ chế khi app được mở lại.
- [ ] Chỉ xóa dữ liệu khi user thật sự yêu cầu hoặc theo retention phù hợp, không thông qua migration phá hủy.

### 19.3. Kiểm tra bộ regression thực tế

- [ ] Mỗi test có **risk ID, invariant ID, Given, When, Then, layer và priority**.
- [ ] Test có oracle ở **Room/outbox/server** phù hợp, không chỉ HTTP code hoặc UI text.
- [ ] Có **negative tests**: wrong ACK, same key/different payload, missing auth, 409.
- [ ] Có **controlled races**: ACK old vs edit new, commit vs enqueue, two consumers.
- [ ] Có một test **server commit → lost ACK → retry same key**.
- [ ] Có migration test với **pending outbox từ schema cũ** nếu đổi schema.
- [ ] Có account-switch test khi request đang chạy.
- [ ] Có Compose UI test pending/synced semantic và save failure.
- [ ] Có WorkManager test unique policy/constraints phù hợp phiên bản thư viện.
- [ ] Có server-side integration test cho concurrent requests cùng idempotency key.
- [ ] Test độc lập, dữ liệu test được reset; không cộng trạng thái các ca độc lập.
- [ ] Không dùng `Thread.sleep` làm phương pháp chính để tạo race.
- [ ] Có đường chạy trên thiết bị/emulator cho các vấn đề process/background thật.
- [ ] Không log token, nội dung ghi chú hoặc account identity nhạy cảm trong CI artifacts.
- [ ] Có thống kê test flaky, thời gian chạy, test ownership và quyết định bỏ hoãn rủi ro.

### 19.4. Release gate khi một ca P0 fail

Quy tắc mặc định của bài:

~~~text
IF bất kỳ P0 data-loss / duplicate-effect / wrong-account test FAIL:
    STOP RELEASE
    xác định invariant bị phá
    sửa đúng layer
    chạy lại test lỗi
    chạy regression lân cận / affected change impact
    xác minh Room + server ledger + UI (nếu liên quan)
ELSE:
    kiểm tra full P0 release suite và các test P1 bắt buộc
    kiểm tra migration/device matrix áp dụng
    review residual risk và policy
    mới cân nhắc phát hành
~~~

Không áp “retry CI tới khi xanh” để che một test race flaky có thể đang phát hiện bug thật. Nếu test thiết kế sai, sửa test với **evidence**; nếu sản phẩm có race không xác định, thiết kế đồng bộ và oracle tốt hơn. Một test P0 không có khả năng lặp lại **không tự biến mất khỏi danh sách rủi ro**.

### 19.5. Câu hỏi review PR trước khi gộp

Reviewer có thể đặt năm câu hỏi:

1. **Sự kiện gì có thể nằm giữa hai dòng code vừa đổi?** Ví dụ user sửa note giữa HTTP send và ACK.
2. **Điều gì sống qua process death?** Note, outbox, mutation ID và scheduler state có được lưu không?
3. **Điều gì ngăn server áp dụng lặp?** Có idempotency ledger đồng bộ với business commit không?
4. **Một ACK cũ có thể xóa trạng thái mới không?** SQL `WHERE` đã match revision + mutation ID chưa?
5. **Test nào sẽ fail nếu cố tình thêm bug này?** Có negative test hoặc mutation testing chứng minh không?

Câu hỏi thứ năm đặc biệt quan trọng: nếu sửa `clearPendingOnlyIfUnchanged` để bỏ điều kiện `localRevision` mà toàn bộ suite vẫn xanh, bộ regression **chưa bảo vệ được** yêu cầu then chốt.

### 19.6. Mutation testing thủ công cho invariant nguy hiểm

Trong môi trường test branch (không đưa thay đổi lỗi vào release), thử **cố tình phá** một điều kiện rồi xác minh test bắt được:

| Mutation cố ý | Test nào phải fail? |
| --- | --- |
| Bỏ `localRevision` khỏi SQL CAS | REG-03, REG-24 |
| Sinh `mutationId` mới mỗi lần HTTP retry | REG-04, REG-11 |
| Xóa outbox trước khi nhận ACK | REG-04, REG-18 |
| Ghi note và outbox ngoài transaction | REG-01 |
| Dùng `ExistingWorkPolicy.KEEP` không có reconciliation | REG-13/REG-14 |
| Tự clear pending khi nhận 409 | REG-07 |
| Trộn account scope vào token của account khác | REG-06 |
| Dùng destructive migration | REG-08 |

Nếu test không fail khi bug được đưa vào, phải sửa **oracle/fixture** trước khi tin vào tỷ lệ coverage số dòng. Đừng để các biến thể cố tình sai tồn tại trên nhánh chính.

## 20. Tổng kết và nguồn đọc thêm

### 20.1. Sơ đồ lựa chọn một test hồi quy

~~~mermaid
flowchart TD
    A["Diff hoặc báo lỗi của app Android"] --> B["Xác định luồng dữ liệu bị ảnh hưởng"]
    B --> C["Liệt kê dữ liệu có thể mất/gửi trùng"]
    C --> D["Chọn invariant INV-xx"]
    D --> E["Ước lượng Severity/Likelihood/Detectability"]
    E --> F{"P0 data/security gate?"}
    F -->|"Có"| G["Test bắt buộc trước release"]
    F -->|"Không"| H["Chọn P1/P2 theo risk và thời gian"]
    G --> I["Given/When/Then với fault injection"]
    H --> I
    I --> J["Chọn layer gần bug nhất"]
    J --> K["Oracle Room/outbox/server/UI"]
    K --> L["Run deterministic tests"]
    L --> M{"Invariant pass?"}
    M -->|"Không"| N["Block, phân tích root cause, sửa"]
    M -->|"Có"| O["Review coverage & residual risk"]
~~~

### 20.2. Mười nguyên tắc chốt

1. **Đánh giá hồi quy từ rủi ro mất dữ liệu/áp dụng lặp**, không chỉ từ tên file hoặc số test đã có.
2. **Một HTTP request gửi lặp không nhất thiết là duplicate business effect**; test phải quan sát cả `requestAttempts` và `appliedEffects`.
3. **Room note + outbox cùng transaction**, nếu một nửa thất bại phải rollback cả hai.
4. **MutationId và payload giữ nguyên qua retry**; server cần atomic idempotency, không chỉ một header trang trí.
5. **ACK phải match identity/revision**; CAS update 0 nếu user đã sửa bản mới, không clean nhầm.
6. **WorkManager không thay persistence**: process có thể chết giữa DB commit và enqueue, cần reconciliation.
7. **Đừng tin KEEP hay APPEND_OR_REPLACE mà không thử race**; WorkManager unique work điều phối jobs, không bảo đảm exactly-once server effect.
8. **Tạo các interleavings bằng gate/fake**, không dùng sleep tùy tiện.
9. **Test đúng lớp rồi ghép end-to-end có chọn lọc:** Room test transaction, gateway test request identity, server test idempotency, UI test trạng thái.
10. **Smoke gate nhanh khác release gate:** một P0 về data-loss/duplicate-effect/wrong-account fail phải chặn phát hành, dù UI/test coverage bề ngoài xanh.

### 20.3. Tài liệu chính thức và mở rộng

1. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth, writes, synchronization và conflict resolution.
2. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer) — phân chia Repository và data sources.
3. [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room) — Entities, DAOs, transactions và schema.
4. [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data) — query, insert/update semantics và asynchronous data access.
5. [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions) — exported schema, migrations và MigrationTestHelper.
6. [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — constraints, retry/backoff và periodic work.
7. [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — unique work, `KEEP/REPLACE/APPEND/APPEND_OR_REPLACE`.
8. [Android Developers — Chain work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/chain-work) — dependencies và behavior khi prerequisite fail/cancel.
9. [Android Developers — Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — `work-testing`, `WorkManagerTestInitHelper` và `TestDriver`.
10. [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl) — `TestListenableWorkerBuilder` cho `CoroutineWorker`.
11. [Android Developers — Test Jetpack Compose UI](https://developer.android.com/develop/ui/compose/testing) — semantics, test rules, synchronization và UI assertions.
12. [Android Developers — ViewModel and Kotlin coroutines](https://developer.android.com/topic/libraries/architecture/coroutines) — scope/cancellation, StateFlow và lifecycle-aware collection.
13. [Android Developers — Test your app](https://developer.android.com/training/testing) — test strategy, local và instrumentation test.
14. [Android Developers — Network operations](https://developer.android.com/develop/connectivity/network-ops/connecting) — asynchronous network và errors.
15. [OkHttp — MockWebServer project](https://github.com/square/okhttp/tree/master/mockwebserver) — giả lập HTTP server để kiểm tra request/response contract.
16. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — HTTP method semantics, 409 Conflict, preconditions và response status.
17. [Android Developers — App architecture guide](https://developer.android.com/topic/architecture) — phân lớp UI/data, state management và nguồn sự thật.
18. [Android Developers — WorkManager overview](https://developer.android.com/develop/background-work/background-tasks/persistent) — công việc bền vững, constraints và lifecycle.

### 20.4. Ghi chú triển khai

Các Kotlin/Room/WorkManager/HTTP code snippets trong bài nhằm minh họa **cách thiết kế regression test**, chưa phải một ứng dụng standalone có thể build ngay: cần version AndroidX phù hợp, KSP/Room setup, DI WorkerFactory, Retrofit/OkHttp adapter, auth/session handler, backend idempotency ledger, error mapping, server precondition contract, Android test runner và dependency test. Các ID `account-A`, `N-42`, `op-8` và body B/C là **dữ liệu giả**. Không dùng thông tin người học thật trong test, log hoặc crash report.

Bài được tạo trong **STEP 4**: chỉ ghi đúng tệp Markdown và sau khi readback sẽ đổi duy nhất field `status` trong YAML. **Chưa chạy Gradle, instrumentation tests hoặc vòng Content QA chuyên môn của STEP 6.**
