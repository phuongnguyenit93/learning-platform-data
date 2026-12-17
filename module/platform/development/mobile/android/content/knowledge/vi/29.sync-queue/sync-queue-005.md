# Xác nhận đúng phiên bản đã gửi để giữ sửa đổi mới hơn

## 1. Bài toán: ACK đến muộn có thể làm mất thay đổi chưa đồng bộ

Bạn phát triển ứng dụng học tập Android bằng **Kotlin và Jetpack Compose**. Người học có thể ghi chú trong lúc offline. App lưu nội dung vào **Room**, đánh dấu `pendingSync=true`, rồi để **WorkManager** gửi nội dung lên API khi có mạng. Màn hình dùng **ViewModel + Flow/StateFlow** để phản ánh dữ liệu đã lưu trên thiết bị.

Một lỗi xuất hiện khi Worker đang gửi ghi chú thì người học tiếp tục chỉnh sửa:

| Thời điểm | Sự kiện | Dữ liệu local |
| --- | --- | --- |
| **T0** | Room đã lưu ghi chú số 42 ở `localRevision=7`; còn chờ đồng bộ | Nội dung **Bản A**, `pendingSync=true` |
| **T1** | Worker đọc một **snapshot revision 7** rồi gửi request | Snapshot trên đường truyền là **Bản A / revision 7** |
| **T2** | Người học sửa tiếp và Room commit **revision 8** | Nội dung **Bản B**, `pendingSync=true` |
| **T3** | Server phản hồi **ACK revision 7** | Server mới xác nhận **Bản A** |
| **T4** | Worker đánh dấu đồng bộ ở Room | **Phải giữ Bản B ở trạng thái pending** |

Mẫu sai:

~~~sql
-- SAI: ACK revision 7 nhưng xóa cờ chờ đồng bộ của revision 8.
UPDATE notes
SET pendingSync = 0
WHERE noteId = :noteId;
~~~

Sau T4, Room có **Bản B** nhưng `pendingSync=false`. Giao diện có thể báo **“Đã đồng bộ”** dù server **chưa nhận Bản B**. Hàng đợi không còn thấy công việc phải gửi; bản sửa mới có thể bị bỏ quên lâu dài.

Mẫu đúng phải gắn **ACK với chính phiên bản đã gửi**:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :sentRevision
  AND pendingSync = 1;
~~~

Ở T3, `sentRevision=7` nhưng Room đang `localRevision=8`. Điều kiện không khớp; câu lệnh cập nhật **0 hàng** và giữ `pendingSync=true` cho Bản B.

Bài học **“Xác nhận đúng phiên bản đã gửi để giữ sửa đổi mới hơn”**, thuộc chương **Hàng đợi đồng bộ** trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, tập trung vào tính đúng dữ liệu khi ACK đến chậm, request thất bại, retry, chuyển tài khoản và phản hồi đến khác thứ tự.

Mô-đun hướng tới **xây dựng ứng dụng Android với Kotlin và Jetpack Compose**, tổ chức UI bằng **ViewModel/luồng dữ liệu**, lưu Room, đồng bộ khi mất mạng bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài này nối những mảnh ghép đó thành một chuỗi đồng bộ **offline-first** đáng tin cậy.

**Sau bài học, bạn sẽ:**

1. Phân biệt **local revision**, **phiên bản đã gửi**, **ACK**, **server revision** và **mutation ID**.
2. Nêu bất biến **ACK cũ không được đánh dấu bản mới đã đồng bộ**.
3. Viết Room `UPDATE ... WHERE localRevision=:sentRevision` và kiểm tra số hàng bị ảnh hưởng.
4. Chụp **snapshot bất biến** của payload trước network request, không đọc lại từng trường giữa chừng.
5. Gắn ACK với **account, note ID, revision và operation ID** khi giao thức cho phép.
6. Dùng `WorkManager` xử lý retry/crash mà không xóa trạng thái pending quá sớm.
7. Phân biệt **cập nhật bản ghi mới nhất** với **outbox chứa từng mutation**, khi nào được coalesce.
8. Xử lý **idempotency**, lỗi mạng, 401/403/409 và thứ tự request trên server.
9. Viết kiểm thử race khi người dùng sửa trong lúc Worker chờ phản hồi.
10. Thiết kế bài thực hành và chứng minh Room/Compose không mất sửa đổi mới hơn.

> **Phạm vi:** Tên host, note và revision trong bài là minh họa. Các mẫu cần được điều chỉnh theo hợp đồng xác thực, versioning/idempotency và chính sách lưu trữ của backend thực tế. Chỉ gắn nhãn “Đã đồng bộ” sau một xác nhận **đúng nội dung/phiên bản** theo giao thức, không chỉ vì một request trả 200.

## 2. Vì sao HTTP thành công chưa đủ để xóa pending?

Một thao tác đồng bộ đi qua hai hệ thống độc lập:

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant W as WorkManager
    participant API as Server

    U->>UI: Sửa ghi chú thành Bản A
    UI->>VM: saveBody(A)
    VM->>DB: Commit revision 7, pending=true
    DB-->>UI: Flow hiển thị Đã lưu cục bộ
    W->>DB: Đọc snapshot revision 7
    W->>API: Gửi payload A / revision 7
    U->>UI: Sửa tiếp thành Bản B
    UI->>VM: saveBody(B)
    VM->>DB: Commit revision 8, pending=true
    API-->>W: ACK revision 7
    W->>DB: UPDATE ... WHERE revision=7
    DB-->>W: 0 hàng (Room đã revision 8)
    Note over DB: Bản B vẫn pending
    W->>DB: Lần sau đọc revision 8
    W->>API: Gửi Bản B / revision 8
    API-->>W: ACK revision 8
    W->>DB: UPDATE ... WHERE revision=8
    DB-->>W: 1 hàng, pending=false
~~~

**Ba thời điểm không đồng nhất:**

- **Commit local:** Room đã lưu dữ liệu mới trên thiết bị. Có thể hiển thị **“Đã lưu trên thiết bị”** ngay khi commit hoàn tất.
- **Gửi request:** bytes của một snapshot đã được giao cho tầng HTTP; chưa đồng nghĩa server đã nhận hoặc xử lý.
- **Server ACK:** backend xác nhận **đúng mutation/snapshot theo contract**. Chỉ lúc đó mới được chuyển trạng thái phiên bản tương ứng sang synced.

Nếu backend dùng `202 Accepted` để chỉ “đã nhận vào hàng đợi server, chưa xử lý”, **202 không đương nhiên là ACK cuối**. Phải tuân theo hợp đồng: polling kết quả, job status hoặc event server xác nhận thực sự áp dụng thay đổi.

**Một trường hợp khác:** server đã xử lý thành công nhưng network ngắt trước khi client nhận ACK. Client sẽ retry; vì vậy **idempotency** là yêu cầu riêng, không thể giải bằng mỗi điều kiện SQL.

## 3. Năm giá trị cần phân biệt rõ trong thiết kế

| Giá trị | Ví dụ | Ai tạo/quản lý? | Ý nghĩa |
| --- | --- | --- | --- |
| **`localRevision`** | 8 | Room/data layer trên một thiết bị | Phiên bản cục bộ mới nhất của ghi chú |
| **`sentRevision`** | 7 | Worker chụp từ snapshot trước khi gửi | Chính xác phiên bản payload request |
| **`lastAckedRevision`** | 6 hoặc 8 | Repository cập nhật có điều kiện sau ACK hợp lệ | Phiên bản cục bộ cuối cùng **đã được xác nhận** theo chính sách |
| **`clientMutationId`** | `op-7-abc` | Data layer tạo và lưu bền vững | Nhận diện **một thao tác** qua retry và ACK |
| **`serverRevision` / ETag** | `srv-159` | Backend | Phiên bản theo trật tự/server, dùng xử lý conflict và chống ghi đè từ nhiều thiết bị |

**Không đánh đồng:**

- `localRevision=8` trên điện thoại A **không có nghĩa** serverRevision cũng bằng 8.
- `sentRevision=7` là **giá trị bất biến của request đã gửi**, không được thay bằng `dao.getById(...).localRevision` khi nhận response.
- `lastAckedRevision` không được nhảy lên 8 chỉ vì worker nhận ACK cho 7.
- `clientMutationId` là khóa idempotency/đối chiếu thao tác, không phải token đăng nhập.
- `serverRevision` có thể thay đổi khi thiết bị khác cập nhật; chỉ backend mới quyết định chính sách conflict phân tán.

### 3.1. Vì sao còn cần mutation ID nếu đã có revision?

Phiên bản local thường tăng theo một note trong một phạm vi lưu trữ. Sau khi restore backup, tạo lại account, hoặc có nhiều thiết bị, **revision=7** có thể xuất hiện trong những bối cảnh khác nhau. Một **mutation ID bền vững** làm rõ chính xác lần ghi nào được server xác nhận.

Ví dụ một request có metadata:

~~~json
{
  "accountId": "account-A",
  "noteId": "N-42",
  "clientMutationId": "op-7-abc",
  "clientRevision": 7,
  "title": "Room",
  "body": "Bản A"
}
~~~

Giả sử server trả:

~~~json
{
  "accountId": "account-A",
  "noteId": "N-42",
  "acceptedClientMutationId": "op-7-abc",
  "acceptedClientRevision": 7,
  "serverRevision": "srv-159"
}
~~~

Client **phải đối chiếu** account, note, operation và revision trong ACK (nếu contract có các trường đó), thay vì chỉ kiểm tra HTTP status. Nếu server trả 204 không body, hợp đồng phải quy định rằng thành công của request đó xác nhận **chính payload đã gửi**, không được bịa ACK cho một nội dung bất kỳ.

### 3.2. ID phải được dùng lại khi retry

Nếu request revision 7 bị timeout nhưng server đã xử lý, worker có thể gửi lại **cùng mutation ID** để server nhận biết đây là retry của **cùng một thao tác**. Nếu mỗi lượt retry tạo UUID mới, server có thể coi chúng là hai thao tác khác nhau.

Không đặt mutation ID trong `WorkManager.Data` như nguồn sự thật duy nhất nếu record trong Room còn có thể đổi; lưu nó bền vững trong **outbox hoặc cột pending của note**. Không đưa Bearer token vào work input hoặc database.

## 4. Invariants: điều gì luôn phải đúng?

Đặt ra các quy tắc trước khi viết code:

**I1 — Revision tăng đúng một lần cho mỗi thay đổi local có ý nghĩa.** Khi title/body thay đổi, `localRevision` tăng trong **cùng statement/transaction Room** với dữ liệu mới. Không tính revision từ một object UI cũ rồi ghi toàn entity.

**I2 — Pending không được xóa bởi ACK cũ.** Chỉ được đánh dấu synced khi **revision hiện tại và mutation ID hiện tại** vẫn khớp snapshot đã gửi, đồng thời server đã ACK đúng snapshot đó.

**I3 — ACK không được ghi đè payload.** Phản hồi ACK bản A không được chứa logic `@Upsert(response.toEntity())` làm bản B biến lại thành A. ACK chỉ điều chỉnh **metadata xác nhận**, theo điều kiện.

**I4 — Nếu ACK bị bỏ qua vì stale, việc cần đồng bộ phải còn bền vững.** `pendingSync` không được trở thành false; lần worker sau phải đọc được bản mới.

**I5 — Account/identity là một phần điều kiện.** ACK note N-42 của account A không được sửa metadata note N-42 của account B.

**I6 — Retry không tự biến một mutation thành nhiều side effect.** Operation ID ổn định và server idempotency (hoặc chính sách phù hợp) xử lý trường hợp server đã áp dụng nhưng ACK bị mất.

**I7 — Server phải giải quyết thứ tự khi nhiều request đến khác nhau.** Client conditional ACK bảo vệ **Room**, không tự bảo vệ server khỏi request cũ đến muộn sau request mới.

**I8 — Source of truth:** dữ liệu người học đã commit ở Room không phụ thuộc Compose/Fragment còn sống; WorkManager đọc lại phiên bản đúng từ Room khi chạy.

Một biểu diễn trạng thái đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Synced: Room khớp ACK hiện tại
    Synced --> Pending: Người học sửa và commit revision N
    Pending --> InFlight: Worker chụp snapshot N
    InFlight --> Synced: Server ACK N và Room vẫn N
    InFlight --> Pending: Người học sửa thành N+1
    InFlight --> Pending: Timeout hoặc retryable error
    InFlight --> Conflict: Server báo version conflict
    Pending --> InFlight: Lần gửi/retry tiếp theo
    Conflict --> Pending: Giải quyết conflict, tạo mutation mới
~~~

**Lưu ý:** sơ đồ là **trạng thái logic**; không có nghĩa ta phải lưu cờ `InFlight` và lập tức xóa `Pending` trước khi network hoàn tất. Nếu ghi `pending=false` ngay khi bắt đầu gửi, app crash có thể làm mất dấu công việc. Ví dụ code dưới đây giữ `pendingSync=true` trong suốt lúc in-flight.

## 5. Thiết kế Room entity: revision và mutation ID nằm cùng dữ liệu

Một bảng `notes` cho nhiều tài khoản:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val lastAckedRevision: Long,
    val pendingSync: Boolean,
    val pendingMutationId: String?,
    val updatedAtMillis: Long
)
~~~

Trong ví dụ:

- `localRevision`: revision của **bản ghi local mới nhất**.
- `lastAckedRevision`: revision local cuối đã được xác nhận và ghi nhận, không tự tăng khi chỉ mới gửi.
- `pendingSync=true`: cần WorkManager gửi hoặc gửi lại một snapshot.
- `pendingMutationId`: ID bền vững của **mutation mới nhất đang pending**.
- `updatedAtMillis`: dùng hiển thị/sắp thứ tự nội dung, **không phải** concurrency token chính.
- Khóa kép `(accountId,noteId)`: không nhầm cùng note ID của hai account.

**Giới hạn của mô hình:** đây là **hàng đợi gộp theo bản ghi**, tức chỉ giữ **trạng thái cuối cùng** cần đồng bộ. Nó phù hợp nếu server hỗ trợ cập nhật một **snapshot đầy đủ của note** và cho phép coalesce. Nó **không** phù hợp với những thao tác phải gửi đủ từng event (chuyển tiền, cộng điểm, audit, thông báo, xóa có tombstone), vì xóa các mutation trung gian có thể làm mất ý nghĩa nghiệp vụ. Mục 11 mở rộng sang outbox theo thao tác.

### 5.1. Timeline dữ liệu cụ thể

| Mốc | body | localRevision | lastAckedRevision | pendingSync | pendingMutationId |
| --- | --- | ---: | ---: | --- | --- |
| T0 | Bản A | 7 | 6 | true | `op-7-abc` |
| T1: worker gửi snapshot 7 | Bản A | 7 | 6 | true | `op-7-abc` |
| T2: người dùng lưu B | Bản B | 8 | 6 | true | `op-8-def` |
| T3: ACK 7 đến | Bản B | 8 | 6 | **true** | `op-8-def` |
| T4: gửi và ACK 8 | Bản B | 8 | 8 | **false** | `null` |

Tại T3, việc ACK không hợp lệ cho trạng thái **hiện tại** không đồng nghĩa server chưa nhận revision 7; nó chỉ có nghĩa không thể dùng ACK 7 để đánh dấu revision 8 đã đồng bộ. Với mô hình giữ lịch sử chi tiết, ta có thể ghi nhận ACK 7 **ở một bản ghi outbox riêng** mà vẫn giữ note revision 8 pending.

### 5.2. Lưu dữ liệu nguồn và metadata sync cùng một transaction

Khi người học sửa body, không nên ghi:

~~~kotlin
// CỐ TÌNH SAI: hai bước tách rời, có khoảng trống/crash.
dao.updateBodyOnly(id, newBody)
dao.setPending(id, true)
~~~

Nếu app crash sau bước thứ nhất, nội dung đã đổi nhưng Worker không biết phải đồng bộ. Thay vào đó dùng một `UPDATE` Room cập nhật **body, revision, pending flag và operation ID cùng lúc**.

## 6. DAO Room: cập nhật dữ liệu và ACK có điều kiện

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertInitial(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET body = :newBody,
            localRevision = localRevision + 1,
            pendingSync = 1,
            pendingMutationId = :newMutationId,
            updatedAtMillis = :nowMillis
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun updateBodyLocally(
        accountId: String,
        noteId: String,
        newBody: String,
        newMutationId: String,
        nowMillis: Long
    ): Int

    @Query(
        """
        UPDATE notes
        SET title = :newTitle,
            localRevision = localRevision + 1,
            pendingSync = 1,
            pendingMutationId = :newMutationId,
            updatedAtMillis = :nowMillis
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun updateTitleLocally(
        accountId: String,
        noteId: String,
        newTitle: String,
        newMutationId: String,
        nowMillis: Long
    ): Int

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND pendingSync = 1
          AND pendingMutationId IS NOT NULL
        ORDER BY updatedAtMillis ASC, noteId ASC
        LIMIT :limit
        """
    )
    suspend fun pendingNotes(
        accountId: String,
        limit: Int
    ): List<NoteEntity>

    @Query(
        """
        UPDATE notes
        SET pendingSync = 0,
            pendingMutationId = NULL,
            lastAckedRevision = :sentRevision
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :sentRevision
          AND pendingMutationId = :sentMutationId
          AND pendingSync = 1
        """
    )
    suspend fun acknowledgeIfCurrent(
        accountId: String,
        noteId: String,
        sentRevision: Long,
        sentMutationId: String
    ): Int
}
~~~

Đây là phần cốt lõi:

~~~sql
UPDATE notes
SET pendingSync = 0,
    pendingMutationId = NULL,
    lastAckedRevision = :sentRevision
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :sentRevision
  AND pendingMutationId = :sentMutationId
  AND pendingSync = 1;
~~~

**Số hàng tác động** của Room `@Query UPDATE` trong bài:

| Trả về | Ý nghĩa |
| --- | --- |
| **1** | ACK đã được chấp nhận cho bản ghi **hiện tại** có đúng revision và mutation ID, cờ pending được xóa |
| **0** | Không có hàng khớp điều kiện: có thể đã có sửa đổi mới, mutation ID khác, đã ACK trước, hoặc note không còn tồn tại |

**Không tự suy luận 0 = lỗi database.** Khi người dùng sửa thành revision 8 và ACK revision 7 tới, **0 dòng là kết quả thành công về mặt bảo vệ dữ liệu**.

### 6.1. Tại sao phải làm CAS trong SQL?

Không viết:

~~~kotlin
// CỐ TÌNH SAI: read-then-update có race giữa hai câu lệnh.
val current = dao.getNote(accountId, noteId)
if (current?.localRevision == sentRevision) {
    dao.clearPendingWithoutRevisionCheck(accountId, noteId)
}
~~~

Một coroutine khác có thể cập nhật note **sau dòng if, trước UPDATE**. Câu `UPDATE` thứ hai khi đó xóa pending của revision mới. Điều kiện compare-and-set phải nằm **trong cùng một SQL statement** được SQLite áp dụng nguyên tử.

### 6.2. Vì sao kiểm tra thêm pendingMutationId?

Revision gắn với một note trong một account ở một database, nhưng mutation ID xác nhận **đúng thao tác của snapshot** và hỗ trợ retry. Kiểm tra cả hai là một lớp phòng vệ khi đổi session, restore dữ liệu hoặc khi các bộ phận code vô tình ghép sai kết quả.

Một mutation ID mới được tạo **khi nội dung thay đổi**, không tạo lại mỗi lần thử network. Nếu Worker gửi lại cùng revision sau timeout, nó phải dùng cùng ID đã lưu.

### 6.3. Tại sao không dùng updatedAtMillis?

Timestamp có thể trùng, đồng hồ có thể chỉnh, thiết bị khác có thể lệch. Nó phù hợp cho UI/sắp xếp nếu được định nghĩa rõ, **không tự tạo concurrency token** đáng tin. Dùng revision/mutation ID thay vì `WHERE updatedAtMillis=:time` làm điều kiện chính để xác nhận.

### 6.4. Tại sao không dùng @Upsert toàn entity khi nhận ACK?

Nếu Worker giữ snapshot cũ và thực hiện:

~~~kotlin
// CỐ TÌNH SAI:
dao.upsert(
    sentNote.copy(
        pendingSync = false,
        lastAckedRevision = sentNote.localRevision
    )
)
~~~

nó có thể **ghi đè body/title revision 8** bằng dữ liệu của snapshot 7. `@Upsert` không biết field nào đã thay đổi trong thời gian request đang bay. **ACK chỉ cần cập nhật metadata có điều kiện**, không cần upsert payload.

## 7. Repository: ý định sửa nội dung được lưu trước khi lên lịch đồng bộ

Một hợp đồng repository nên giấu SQL, revision và mutation ID khỏi composable:

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface SyncScheduler {
    fun requestNotesSync(accountId: String)
}

class NoteRepository(
    private val dao: NoteDao,
    private val scheduler: SyncScheduler,
    private val nowMillis: () -> Long,
    private val newMutationId: () -> String
) {
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?> = dao.observeNote(accountId, noteId)

    suspend fun saveBody(
        accountId: String,
        noteId: String,
        newBody: String
    ): Boolean {
        val changed = dao.updateBodyLocally(
            accountId = accountId,
            noteId = noteId,
            newBody = newBody,
            newMutationId = newMutationId(),
            nowMillis = nowMillis()
        )

        if (changed == 1) {
            scheduleBestEffort(accountId)
        }
        return changed == 1
    }

    private fun scheduleBestEffort(accountId: String) {
        try {
            scheduler.requestNotesSync(accountId)
        } catch (cancel: kotlinx.coroutines.CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Room vẫn pending=true. Có thể reconcile và enqueue lại.
            android.util.Log.w(
                "NotesSync",
                "Scheduling failed; local changes remain pending",
                error
            )
        }
    }
}
~~~

`newMutationId` có thể được cung cấp bởi một dịch vụ sinh UUID ngẫu nhiên và **không thay đổi mutation ID của cùng revision khi retry**. Ví dụ dependency:

~~~kotlin
val generateMutationId: () -> String = {
    java.util.UUID.randomUUID().toString()
}
~~~

Trong ví dụ, UUID được sinh khi **tạo một thay đổi local mới** và lưu trong cùng SQL statement với `body`. Khi Worker đọc lại note pending sau restart, nó vẫn dùng ID đó, không gọi `UUID.randomUUID()` cho lần retry.

**Không giao việc sinh mutation ID cho Composable**: UI chỉ phát sự kiện `saveBody(noteId, body)`; data layer chịu trách nhiệm thiết lập revision/pending/mutation ID.

### 7.1. Nếu WorkManager enqueue thất bại sau Room commit?

Room đã có `pendingSync=true`. Nếu lệnh enqueue WorkManager lỗi hoặc process chết giữa commit và enqueue, **dữ liệu không bị mất**, nhưng không được hứa sync sẽ tự xảy ra ngay.

Cần **reconciliation**: khi app khởi động, khi tài khoản đăng nhập lại, hoặc khi có trigger hợp lệ, scheduler quét những note pending và tạo work còn thiếu. Với queue quan trọng, có thể dùng **outbox bền vững ghi cùng transaction**; mục 11 phân biệt hai thiết kế.

Không coi `WorkManager.enqueue(...)` và `Room.UPDATE` là một transaction chung; chúng là các hệ thống lưu trữ/điều phối khác nhau.

### 7.2. Nếu cần lưu hai trường cùng lúc?

Nếu một lệnh người dùng “Thay cả title và body”, hãy cập nhật cả hai field cùng metadata **trong một SQL statement/Room transaction**, dùng một mutation ID và một local revision cho **một thay đổi nghiệp vụ**. Không chia thành hai request riêng rồi kỳ vọng server tự biết chúng tạo thành một mutation nguyên tử.

### 7.3. Revision dùng khi ACK không thay thế CAS khi người dùng cùng sửa một trường

`updateBodyLocally` trong ví dụ được viết để tập trung vào **ACK khi request đang bay**. Nó tăng revision nguyên tử nhưng **chưa so sánh phiên bản của bản nháp người dùng**. Nếu hai editor đều mở body A rồi lần lượt lưu B và C từ các bản nháp cũ, lệnh update không điều kiện vẫn có thể cho lần lưu C ghi đè B.

Nếu sản phẩm cần ngăn cả lỗi đó, bổ sung `expectedBodyVersion` hoặc `expectedLocalRevision` trong điều kiện `WHERE` của lệnh sửa, kiểm tra số dòng cập nhật và hiển thị conflict/merge khi không khớp. Hãy phân biệt hai phép bảo vệ:

- **CAS lúc lưu bản nháp**: ngăn **một thao tác chỉnh sửa cũ** ghi đè nội dung đã đổi.
- **CAS lúc nhận ACK**: ngăn **một xác nhận đồng bộ cũ** đánh dấu bản mới đã đồng bộ.

Hai nơi kiểm tra khác nhau, không thay thế nhau. Có thể dùng version theo trường để giảm conflict giả khi các thao tác sửa những trường độc lập.

## 8. Worker: chụp payload bất biến trước khi gửi

`CoroutineWorker` có thể chạy sau khi Activity đã bị hủy hoặc khi process được tạo lại. Nó **không được** giữ reference tới Compose state, ViewModel, TextField hoặc một entity cũ được lưu trong singleton.

Tạo mô hình payload **bất biến** từ một hàng đã commit:

~~~kotlin
data class NoteUpload(
    val accountId: String,
    val noteId: String,
    val clientRevision: Long,
    val clientMutationId: String,
    val title: String,
    val body: String
)

fun NoteEntity.asUploadOrNull(): NoteUpload? {
    if (!pendingSync) return null
    val operationId = pendingMutationId ?: return null

    return NoteUpload(
        accountId = accountId,
        noteId = noteId,
        clientRevision = localRevision,
        clientMutationId = operationId,
        title = title,
        body = body
    )
}
~~~

**Đây là snapshot đã gửi**. Sau khi tạo `NoteUpload`, không gọi lại `dao.getNote()` để “lấy revision mới nhất” đưa vào `acknowledgeIfCurrent` cho request cũ.

~~~text
SENT:
  NoteUpload(body="Bản A", revision=7, mutationId="op-7-abc")

Sau đó Room:
  body="Bản B", revision=8, mutationId="op-8-def"

ACK:
  Phải so với snapshot SENT (revision 7, op-7-abc).
  KHÔNG lấy current Room revision 8 để hợp thức hóa ACK 7.
~~~

### 8.1. Hợp đồng API và ACK

~~~kotlin
data class NoteUploadAck(
    val accountId: String,
    val noteId: String,
    val acceptedClientRevision: Long,
    val acceptedMutationId: String,
    val serverRevision: String
)

interface NotesSyncApi {
    // API backend giả định: server xác nhận chính mutation gửi.
    suspend fun uploadNote(
        request: NoteUpload
    ): NoteUploadAck
}

class UnexpectedAckException :
    IllegalStateException("Server ACK không khớp request")
~~~

Backend phải định nghĩa rõ `acceptedMutationId` và `acceptedClientRevision`, đặc biệt khi xử lý retry. Các server dùng `204 No Content` có thể áp dụng contract khác; code bên dưới minh họa trường hợp server **echo** metadata của mutation được xác nhận.

### 8.2. Chỉ ACK sau khi đối chiếu response với payload

~~~kotlin
enum class SyncAttemptResult {
    ACKNOWLEDGED_CURRENT,
    ACKED_BUT_NOT_CURRENT,
    NOTHING_TO_SEND
}

class NoteSyncProcessor(
    private val dao: NoteDao,
    private val api: NotesSyncApi
) {
    suspend fun syncOne(
        note: NoteEntity
    ): SyncAttemptResult {
        val sent = note.asUploadOrNull()
            ?: return SyncAttemptResult.NOTHING_TO_SEND

        // Gửi snapshot bất biến, không đọc lại các field giữa chừng.
        val ack = api.uploadNote(sent)

        if (
            ack.accountId != sent.accountId ||
            ack.noteId != sent.noteId ||
            ack.acceptedClientRevision != sent.clientRevision ||
            ack.acceptedMutationId != sent.clientMutationId
        ) {
            throw UnexpectedAckException()
        }

        val changed = dao.acknowledgeIfCurrent(
            accountId = sent.accountId,
            noteId = sent.noteId,
            sentRevision = sent.clientRevision,
            sentMutationId = sent.clientMutationId
        )

        return if (changed == 1) {
            SyncAttemptResult.ACKNOWLEDGED_CURRENT
        } else {
            // ACK hợp lệ cho request đã gửi nhưng local đã đổi
            // (hoặc row không còn tồn tại/đã được ACK trước).
            SyncAttemptResult.ACKED_BUT_NOT_CURRENT
        }
    }
}
~~~

**Chú ý khác biệt rất quan trọng:**

- `UnexpectedAckException`: ACK **không khớp chính request**, không được dùng để đánh dấu synced.
- `ACKED_BUT_NOT_CURRENT`: ACK **khớp request đã gửi** nhưng Room hiện tại không còn khớp điều kiện CAS, nên **không clear pending**. Có thể người học vừa sửa tiếp, bản ghi đã bị xóa hoặc ACK đã được xử lý trước đó; cần đọc trạng thái thực thay vì tự coi mọi kết quả 0 là revision mới hơn.
- `ACKNOWLEDGED_CURRENT`: Room vẫn đang ở snapshot đã gửi, nên câu update tác động 1 hàng và có thể hiển thị synced.
- `NOTHING_TO_SEND`: đây không phải lời xác nhận rằng toàn bộ tài khoản đã hết pending; nó chỉ nói input note này không phải một snapshot hợp lệ để gửi.

### 8.3. Một guard nữa: account hiện hành

Trước khi thực hiện request, Worker cần kiểm tra `note.accountId` tương ứng với account/session đang được phép đồng bộ. Nếu user logout A và login B, **không gửi note A với Bearer token B**.

Nếu request đã bay trước khi logout, cần chính sách response isolation khi xử lý ACK, lưu theo account scope và tránh trộn dữ liệu. Conditional Room update có `accountId` bảo vệ bảng local, nhưng **không thay** authorization server.

## 9. Một ACK stale trả 0 dòng: phải làm gì tiếp?

Giả sử worker gửi rev7; người học đã lưu rev8. `acknowledgeIfCurrent(...7...)` trả 0.

**Không làm:**

~~~kotlin
// SAI: ACK cũ trả 0 thì ép đánh dấu synced.
if (dao.acknowledgeIfCurrent(...) == 0) {
    dao.forceMarkSynced(accountId, noteId)
}
~~~

**Nên làm:**

1. Kiểm tra lại dữ liệu pending theo account ở lượt tiếp theo hoặc lần chạy work tiếp theo.
2. Nếu note hiện hành vẫn `pendingSync=true` và `pendingMutationId` đã đổi, lấy snapshot **revision mới** để gửi.
3. Giữ mutation ID cũ nếu retry **cùng một payload**; chỉ dùng mutation ID mới vì một **edit mới** đã commit.
4. Không tự đồng bộ lại **vô hạn trong một Worker**, nếu người học liên tục sửa; đặt giới hạn số lượt/batch và có cơ chế lên lịch tiếp.
5. Sau khi xử lý hết queue, kiểm tra lại pending một cách cẩn trọng; một edit đồng thời với lần kiểm tra cuối có thể cần trigger/reconciliation bổ sung.
6. Nếu server trả 409 vì version conflict, chuyển sang luồng giải quyết conflict, không xóa pending của note.

### 9.1. Vì sao chỉ return Result.success() có thể làm rơi thay đổi mới?

Một Worker chạy:

~~~text
Worker xử lý snapshot rev7
    -> ACK rev7 về muộn
    -> CAS cập nhật 0 hàng vì Room đã rev8
Worker kết thúc "success" luôn
~~~

Nếu **không có work nào khác** đang được lên lịch, revision 8 có thể ở trạng thái pending mãi. Một số chính sách enqueue unique work như KEEP có thể **bỏ qua yêu cầu enqueue mới khi work cũ còn chạy**, nên không được chỉ dựa vào “mỗi edit có gọi enqueue” để bảo đảm không có khoảng trống.

Thiết kế cần một trong các chiến lược đã được kiểm chứng:

- Worker xử lý **drain loop có giới hạn**, đọc lại pending sau mỗi lượt; nếu vẫn còn pending sau giới hạn, dùng `Result.retry()` theo backoff hoặc một chính sách tiếp tục có kiểm soát.
- Khi công việc hoàn tất, scheduler có quy tắc **reconciliation** các pending rows và enqueue tiếp work còn thiếu.
- Dùng **outbox** và worker/tracker có trạng thái durable với chế độ scheduling phù hợp, thiết kế tránh “lost wake-up”.
- Định kỳ/lúc app khởi động kiểm tra tồn đọng; đây là **lớp phục hồi**, không thay thế thiết kế work chính.

**Không** giải quyết bằng cách xóa cờ pending vì đó là làm mất chứng cứ về thay đổi chưa đồng bộ.

### 9.2. Worker và retry phải chịu được crash ở bất kỳ điểm nào

| Crash ở đâu? | Dữ liệu sau khởi động lại | Worker nên làm gì? |
| --- | --- | --- |
| Trước Room commit | Không có edit mới đã commit | Không tuyên bố đã lưu |
| Sau commit, trước enqueue | Note `pending=true` còn trong Room | Reconciliation tạo công việc |
| Sau khi đọc pending, trước HTTP | Snapshot tồn tại ở DB; chưa ACK | Có thể gửi lại |
| Sau khi server xử lý, trước khi client nhận ACK | Pending vẫn true | Retry **cùng operation ID**, server idempotency |
| Sau khi nhận ACK, trước Room conditional update | Pending vẫn true | Retry/đối chiếu lại cùng mutation |
| Sau khi conditional update thành công | Pending=false cho đúng revision | Không cần gửi lại bản đó |
| Sau ACK cũ nhưng local có edit mới | New revision vẫn pending | Gửi revision mới, không ép clear |

Đây là lý do WorkManager xử lý **tác vụ bền vững**, nhưng chính điều kiện cập nhật Room và idempotency của API mới bảo vệ dữ liệu khi thực thi lặp hoặc không đúng thứ tự.


## 10. WorkManager: lịch gửi, điều kiện mạng và drain loop

WorkManager có thể chạy công việc sau khi giao diện bị hủy, qua khởi động lại tiến trình và theo các constraints do hệ thống quản lý. Nhưng nó **không tự quyết định ACK nào thuộc revision nào**, không tự bảo vệ dữ liệu Room khỏi stale update và cũng không tạo transaction xuyên qua server + database.

### 10.1. Enqueue công việc theo account, không đóng gói token trong work input

~~~kotlin
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder

fun makeNotesSyncRequest(
    accountId: String
) = OneTimeWorkRequestBuilder<NotesSyncWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setInputData(
        Data.Builder()
            .putString("accountId", accountId)
            .build()
    )
    .build()
~~~

**NotesSyncWorker** được định nghĩa ở mức khái niệm bên dưới. Với ứng dụng thật, cần WorkerFactory/DI để cấp DAO, processor, session manager và account policy cho Worker.

**Dữ liệu trong WorkManager.Data** nên chỉ chứa tham số không nhạy cảm đủ để worker **tìm lại record hiện hành trong Room**. Không truyền Bearer token, refresh token, password hoặc toàn bộ nội dung ghi chú nhạy cảm vào worker input. Access token khi thực hiện request phải đến từ session layer hợp lệ tại **thời điểm chạy**.

`NetworkType.CONNECTED` chỉ có nghĩa hệ thống nhận diện có kết nối phù hợp; nó **không bảo đảm** request sẽ thành công hoặc server thật sự có thể truy cập. Vẫn phải xử lý timeout, HTTP error và retry.

### 10.2. Pseudocode của một worker xử lý queue có giới hạn

~~~kotlin
// PSEUDOCODE: mô tả chính sách drain, không phải Worker đầy đủ.
suspend fun drainPendingNotes(accountId: String): DrainResult {
    repeat(4) {
        val batch = dao.pendingNotes(accountId, limit = 20)

        if (batch.isEmpty()) {
            return DrainResult.DONE
        }

        for (note in batch) {
            if (!sessionManager.canSyncAccount(accountId)) {
                // Giữ nguyên dữ liệu pending để đồng bộ sau khi đăng nhập.
                return DrainResult.SIGN_IN_REQUIRED
            }

            // Mỗi item được gửi bằng snapshot đã đọc.
            // Retryable I/O errors được xử lý ở Worker caller.
            processor.syncOne(note)
        }

        // Sau một batch, phải đọc lại: người dùng có thể vừa sửa.
    }

    // Không coi đã xong nếu có thay đổi tiếp trong lúc drain.
    return if (dao.pendingNotes(accountId, limit = 1).isEmpty()) {
        DrainResult.DONE
    } else {
        DrainResult.MORE_WORK
    }
}
~~~

Mẫu chỉ ra sự khác biệt giữa:

- **Queue đã rỗng tại một snapshot:** có thể kết thúc lượt làm.
- **Queue còn dữ liệu sau giới hạn:** cần work tiếp theo, retry có backoff hoặc cơ chế wake-up được thiết kế phù hợp.
- **Chưa có session:** không xóa pending; chờ người dùng đăng nhập bằng account có quyền.
- **Network tạm lỗi:** dùng chính sách retry; không ghi `pending=false`.

**Chú ý khoảng trống cuối lượt:** một edit có thể commit ngay sau lần query “queue rỗng” nhưng trước khi worker kết thúc. Cần cơ chế enqueue/reconciliation phối hợp để không bỏ sót “lost wake-up”. Sử dụng unique work `KEEP` trong lúc worker chạy có thể làm một yêu cầu enqueue mới bị bỏ qua; vì vậy **drain + recovery trigger** phải được kiểm thử như một hợp đồng, không chỉ dựa vào ý định “đã enqueue mỗi lần edit”.

### 10.3. Phân loại kết quả trước khi trả Result

| Trạng thái | Chính sách Worker |
| --- | --- |
| Queue thật sự rỗng, không có vấn đề account | `Result.success()` |
| Lỗi mạng thoáng qua, timeout, backend 5xx phù hợp retry | `Result.retry()` với backoff phù hợp |
| Quá giới hạn xử lý nhưng Room vẫn pending | Lên lịch tiếp/retry có kiểm soát |
| User đã logout hoặc không còn quyền account | Giữ pending, chờ phiên hợp lệ; không retry nóng vô hạn |
| Server 401, refresh có thể thành công | Session layer xử lý refresh có giới hạn |
| Server 403 hoặc refresh credential bị thu hồi | Giữ dữ liệu local, chặn hoặc dừng đồng bộ và yêu cầu đăng nhập/quyền |
| Server 409/412 vì version server thay đổi | Đưa vào trạng thái conflict, không ép clear pending |
| Server trả ACK sai mutation/revision | Không đánh dấu synced, ghi lỗi giao thức an toàn và xử lý riêng |
| Coroutine bị hủy (`CancellationException`) | Truyền cancellation; không fake success hoặc xóa pending |

Đừng biến `IOException` thành `Result.success()` chỉ để hết thông báo lỗi; ngược lại cũng không `Result.retry()` vô hạn mỗi vài giây khi user thực sự cần đăng nhập hoặc cấp quyền.

## 11. Hai thiết kế hàng đợi: trạng thái mới nhất và outbox từng thao tác

Không phải mọi loại thay đổi đều nên được **gộp** thành một snapshot mới nhất. Bài này dùng **pending flag + mutation ID trên NoteEntity** để minh họa dễ thấy phép ACK có điều kiện. Nhưng khi nghiệp vụ yêu cầu gửi đủ từng thao tác, hãy dùng **outbox**.

### 11.1. Thiết kế A — coalesce trạng thái cuối cùng

Một note có:

~~~text
localRevision=7, body=A, pendingMutationId=op7
User sửa B -> localRevision=8, body=B, pendingMutationId=op8
User sửa C -> localRevision=9, body=C, pendingMutationId=op9
~~~

Khi Worker mới chạy, nó **có thể chỉ gửi snapshot C/revision 9** nếu server API cho phép “thay thế toàn bộ trạng thái ghi chú bằng phiên bản mới nhất” và không cần lưu mọi thay đổi trung gian. Tuy nhiên, nếu request op7/op8 **đã ở trên đường truyền**, server vẫn cần cơ chế kiểm soát thứ tự, không đơn giản dựa vào client chỉ gửi op9 sau cùng.

**Ưu điểm:** ít dòng queue, giảm số request khi người dùng gõ liên tục, đơn giản cho note snapshot. **Giới hạn:** không dùng cho thao tác mang side effect riêng hoặc thứ tự bắt buộc như tạo/xóa/phê duyệt.

### 11.2. Thiết kế B — durable outbox theo từng mutation

Một record outbox có thể lưu:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(value = ["accountId", "noteId", "noteRevision"])
    ]
)
data class SyncOutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val noteRevision: Long,
    val operationType: String,
    val immutablePayloadJson: String,
    val state: String,
    val createdAtMillis: Long
)
~~~

**Ý tưởng:** mỗi thay đổi được commit cùng một record `SyncOutboxEntity`, có operation ID riêng và payload **bất biến**. Retry dùng lại operation ID và payload đã ghi; không tự sửa payload của một operation `IN_FLIGHT`.

Trong một repository dùng Room:

~~~kotlin
import androidx.room.withTransaction

// PSEUDOCODE: data layer tạo operation ID và payload rồi
// ghi cả NoteEntity mới lẫn Outbox trong MỘT Room transaction.
database.withTransaction {
    val changed = noteDao.updateBodyLocally(...)
    check(changed == 1)

    val noteAfterUpdate = noteDao.getNote(accountId, noteId)
        ?: error("Note unexpectedly missing")

    outboxDao.insert(
        SyncOutboxEntity(
            accountId = accountId,
            operationId = operationId,
            noteId = noteId,
            noteRevision = noteAfterUpdate.localRevision,
            operationType = "UPSERT_NOTE",
            immutablePayloadJson = encodePayload(noteAfterUpdate),
            state = "PENDING",
            createdAtMillis = nowMillis
        )
    )
}
~~~

`outboxDao`, `encodePayload` và các biến trong đoạn pseudocode là **hợp đồng minh họa**, không phải một ví dụ build-ready đầy đủ. Điểm quan trọng là Room transaction giữ **thay đổi dữ liệu và record queue** cùng commit hoặc cùng rollback; không để nội dung thay đổi mà operation bị mất.

### 11.3. ACK outbox và ACK trạng thái hiện tại là hai thao tác khác

Khi server ACK operation op7 đúng payload revision 7:

- Có thể đánh dấu **outbox op7 = ACKED** với điều kiện `accountId + operationId + noteRevision` đúng.
- **Không** vì thế mà clear `notes.pendingSync` của revision 8.
- Chỉ khi ACK của **revision hiện tại** và mutation ID/current head khớp, mới được chuyển note sang synced.
- Nếu queue giữ cả op7 và op8, cần policy xử lý thứ tự, xóa/compact các operation đã ACK, và truy vết conflict.

Một mẫu SQL cho outbox ACK:

~~~sql
UPDATE sync_outbox
SET state = 'ACKED'
WHERE accountId = :accountId
  AND operationId = :sentOperationId
  AND noteRevision = :sentRevision
  AND state IN ('PENDING', 'IN_FLIGHT');
~~~

Câu này **chỉ xử lý đúng record outbox**, không ảnh hưởng status của note hiện tại. Sau đó, nếu cần đồng bộ cả metadata note, dùng CAS tương ứng trong **cùng transaction**.

### 11.4. Không được coalesce những thao tác có ý nghĩa riêng

Ví dụ:

- **Tăng điểm +10 rồi +20:** hai thao tác cộng không luôn tương đương một phép gán `score=30` khi server có audit/quy định riêng.
- **Tạo rồi xóa note:** nếu server chưa từng nhận create, có thể có cơ chế cancel; nếu đã nhận, delete/tombstone cần được gửi đúng.
- **Gửi một thông báo:** retry phải idempotent; không thể bỏ bớt chỉ vì “trạng thái cuối cùng giống nhau”.
- **Thanh toán/chuyển tiền:** không dùng mô hình snapshot đơn giản mà phải theo giao thức giao dịch chặt chẽ.

Chỉ **coalesce** khi backend và nghiệp vụ cho phép; WorkManager là scheduler, không tự quyết định mutation nào được gộp mà vẫn an toàn.

## 12. Giới hạn bảo vệ ở client: server cũng phải có version và idempotency

Câu SQL có điều kiện bảo vệ **Room**. Nhưng giả sử app có hai HTTP request đang bay:

~~~text
Client đã gửi:
  R7: body=A, clientRevision=7
  R8: body=B, clientRevision=8

Mạng làm R8 đến server trước:
  Server áp dụng B (rev8)

R7 đến sau:
  Nếu server chỉ ghi đè mù, server lại thành A (rev7)!
~~~

Client sau đó có thể bỏ qua ACK R7 vì Room đã revision 8, nhưng **server đã bị lùi về A**. Vì vậy, nếu ứng dụng cho phép nhiều request cùng note đang bay, cần **bảo vệ thứ tự ở server** hoặc đảm bảo chỉ có một in-flight writer per note, cộng với idempotency và version check.

### 12.1. Những lựa chọn thường gặp

**Cách A — Optimistic concurrency phía server**

Client gửi `If-Match: "<server-etag>"` hoặc `expectedServerRevision`. Server chỉ áp dụng update nếu version hiện tại khớp. Nếu khác, trả **409 Conflict** hoặc **412 Precondition Failed** theo contract; client không tự overwrite và phải merge/giải quyết xung đột.

**Cách B — Chuỗi revision của cùng một nguồn có session rõ**

Server ghi nhận `(account, note, device/source, clientRevision)` và từ chối một revision thấp hơn revision đã áp dụng **theo contract đó**. Không dùng `clientRevision` của các thiết bị khác nhau như một số đếm toàn cục.

**Cách C — Serialize per note**

Chỉ có một request update cho một note tại một thời điểm và đảm bảo lần gửi sau được thực hiện sau khi lần trước có kết quả thích hợp. Dù vậy, **timeout không chứng minh server chưa áp dụng**. Retry cần mutation ID/idempotency và quyết định theo response/remote version; serialization client không đủ nếu nhiều thiết bị cùng sửa.

**Cách D — Snapshot server**

API hỗ trợ một transaction/stream/version toàn cục hoặc per-note snapshot contract. Client dùng revision server, cursor/ETag chính xác và giữ conflict state khi remote phát triển độc lập.

### 12.2. Idempotency key giải quyết điều gì?

Nếu server đã ghi revision 7 nhưng response bị mất, client sẽ gửi lại request `op-7-abc`. Server nên nhận biết **cùng ID và cùng payload** là cùng mutation và trả kết quả của lần xử lý trước (theo chính sách lưu trữ idempotency). Nếu một operation ID được dùng với payload khác, server nên từ chối vì vi phạm contract thay vì lặng lẽ coi hai payload tương đương.

**Idempotency ≠ ordering.** Nó giảm side effect trùng khi retry, nhưng không tự ngăn một mutation **khác ID, cũ hơn** đến muộn sau mutation mới.

### 12.3. Nhiều thiết bị cần serverRevision

Điện thoại A có localRevision 8, máy tính bảng B cũng có localRevision 8. Hai số này không xác định “bên nào mới hơn” giữa hai thiết bị. Phải dựa vào server revision, ETag, causal metadata hoặc chính sách conflict của sản phẩm. Không so sánh hai local revisions không cùng nguồn rồi chọn số lớn hơn làm “winner”.

## 13. Xử lý lỗi và hủy đúng cách

| Tình huống | Có đủ căn cứ clear pending? | Hành động |
| --- | --- | --- |
| Request chưa gửi vì offline | **Không** | Giữ pending, WorkManager chờ mạng |
| Timeout, không biết server đã nhận chưa | **Không** | Giữ pending, retry cùng mutation ID |
| Server 200/204 xác nhận **chính payload đã gửi** | **Chỉ nếu Room vẫn khớp revision/op** | So ACK rồi SQL conditional UPDATE |
| Server `202 Accepted` mới chỉ enqueue phía server | **Chưa chắc** | Chờ xác nhận cuối theo API contract |
| Server 401, có refresh hợp lệ | **Không** | Refresh có giới hạn rồi retry |
| Server 403 | **Không** | Giữ pending/conflict, yêu cầu quyền phù hợp |
| Server 409 hoặc 412 version conflict | **Không** | Lấy remote version, merge hoặc hỏi người dùng |
| Server 429 | **Không** | Backoff/Retry-After theo hợp đồng |
| Server 5xx | **Không** | Retry có backoff khi an toàn |
| ACK đúng rev7 nhưng Room đã rev8 | **Không** | CAS trả 0, rev8 tiếp tục pending |
| ACK sai note/account/op ID | **Không** | Báo lỗi giao thức, không cập nhật Room |
| `CancellationException` | **Không** | Truyền cancellation, không fake success |
| Note đã xóa trong lúc request đang bay | **Không** | Dựa vào tombstone/outbox; không dựng lại note từ ACK |

### 13.1. Không bắt mọi lỗi rồi xóa queue

~~~kotlin
// SAI: coi mọi exception là đã xong.
try {
    api.uploadNote(payload)
} catch (error: Exception) {
    dao.clearPending(noteId)
}
~~~

Thao tác này biến lỗi mạng thành **mất tín hiệu đồng bộ**. Với coroutine, còn có nguy cơ nuốt `CancellationException`. Một lớp xử lý lỗi đúng phải phân biệt retryable, auth required, conflict và bug giao thức.

### 13.2. Không tự retry POST/PUT vô hạn

HTTP PUT có ý nghĩa idempotent theo đặc tả khi request giống nhau, nhưng API của bạn có thể tạo side effect khác ngoài tài nguyên, và nhiều endpoint dùng POST có thể cần idempotency key riêng. Hãy kiểm tra **contract server thực**, backoff, retry limit, rate limit và xử lý duplicate. Không đổi payload dưới cùng operation ID trong lúc retry.

### 13.3. Đăng xuất và đổi tài khoản

Nếu dữ liệu note N-42 của account A đang pending khi user đăng nhập account B:

1. Room/outbox vẫn phải biết **owner A**.
2. Worker chỉ dùng phiên được phép đồng bộ cho A.
3. Không tự chuyển bản pending A sang B chỉ vì token B là token mới nhất.
4. Khi account A không có credential, giữ pending theo retention policy và dừng retry nóng.
5. Dữ liệu A có thể được giữ, xóa hoặc mã hóa riêng theo chính sách sản phẩm; không tự kết luận logout luôn xóa mọi dữ liệu.
6. ACK đến muộn phải ràng buộc account, ID, operation và revision, tránh chạm bản ghi của B.

**Account isolation** là bất biến độc lập với revision equality.

## 14. ViewModel và Compose phải hiển thị trạng thái trung thực

UI cần phân biệt **đã lưu cục bộ** với **đã được server xác nhận**. Hãy để Room Flow cấp trạng thái; không dùng một Boolean `synced=true` trong composable ngay khi người dùng nhấn Lưu.

### 14.1. Model trạng thái cho màn ghi chú

~~~kotlin
sealed interface NoteScreenState {
    data object Loading : NoteScreenState

    data class Ready(
        val noteId: String,
        val title: String,
        val body: String,
        val localRevision: Long,
        val isPendingSync: Boolean
    ) : NoteScreenState

    data object Missing : NoteScreenState
}
~~~

ViewModel đọc qua repository:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteScreenViewModel(
    private val accountId: String,
    private val noteId: String,
    private val repository: NoteRepository
) : ViewModel() {

    val uiState = repository
        .observeNote(accountId, noteId)
        .map { stored ->
            if (stored == null) {
                NoteScreenState.Missing
            } else {
                NoteScreenState.Ready(
                    noteId = stored.noteId,
                    title = stored.title,
                    body = stored.body,
                    localRevision = stored.localRevision,
                    isPendingSync = stored.pendingSync
                )
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NoteScreenState.Loading
        )

    fun saveBody(newBody: String) {
        viewModelScope.launch {
            repository.saveBody(accountId, noteId, newBody)
        }
    }
}
~~~

Trong Compose:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSyncBadge(
    viewModel: NoteScreenViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        NoteScreenState.Loading -> {
            Text("Đang đọc ghi chú...")
        }
        NoteScreenState.Missing -> {
            Text("Không tìm thấy ghi chú.")
        }
        is NoteScreenState.Ready -> {
            Text(
                if (current.isPendingSync) {
                    "Đã lưu trên thiết bị, chờ đồng bộ"
                } else {
                    "Đã đồng bộ bản " + current.localRevision
                }
            )
        }
    }
}
~~~

**Ranh giới quan trọng:**

- UI dùng `pendingSync` từ Room, không tự đoán server đã lưu.
- Worker ACK stale làm `0 rows` → Room vẫn pending true → UI **không báo đã đồng bộ sai**.
- Worker ACK current làm `1 row` → Flow phát `pendingSync=false` → UI cập nhật.
- Nếu người dùng chỉnh body nhưng chưa nhấn Lưu, bản **draft** phải được tách với body đã commit. Ví dụ màn này chỉ thể hiện **badge sync**, chưa trình bày TextField/draft.
- ViewModel không nên giữ access token, dùng Room note snapshot thay vì giữ API response trong UI state.
- Với sản phẩm đa ngôn ngữ, dùng `stringResource` thay vì hard-code chuỗi như trong ví dụ.

### 14.2. Không coi “Pending” là “đang gửi”

`pendingSync=true` có thể gồm: mới commit nhưng chưa có mạng, đang chờ WorkManager, đang gửi, bị lỗi retryable hoặc có phiên bản mới hơn bản đang bay. Nếu muốn hiển thị “Đang gửi...”, cần một trạng thái tiến trình riêng từ worker/session layer. Đừng suy ra chỉ từ pending flag.

**Pending không có nghĩa dữ liệu chưa lưu.** Room đã commit, nên người dùng có thể yên tâm rằng **bản cục bộ** đang được giữ (trong điều kiện lưu trữ bình thường), dù server chưa nhận.


## 15. Kiểm thử Room: ACK cũ trả 0, ACK đúng trả 1

### 15.1. Database test

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

`exportSchema=false` là lựa chọn ví dụ; production nên export schema và kiểm thử migrations. Test DAO dùng Room **in-memory** trên Android runtime, không giả lập bằng một map Kotlin nếu muốn chứng minh SQL CAS thật.

### 15.2. Instrumentation tests với dữ liệu cố định

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteAckDaoTest {

    private lateinit var database: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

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

    private fun initial(
        accountId: String = "account-A",
        noteId: String = "N-42"
    ) = NoteEntity(
        accountId = accountId,
        noteId = noteId,
        title = "Room",
        body = "Bản A",
        localRevision = 7L,
        lastAckedRevision = 6L,
        pendingSync = true,
        pendingMutationId = "op-7-abc",
        updatedAtMillis = 1000L
    )

    @Test
    fun staleAckNeverClearsNewerRevision() = runTest {
        dao.insertInitial(initial())

        val sent = requireNotNull(
            dao.getNote("account-A", "N-42")
        )
        assertEquals(7L, sent.localRevision)

        // Người học sửa Bản A thành Bản B khi request 7 đang bay.
        val changed = dao.updateBodyLocally(
            accountId = "account-A",
            noteId = "N-42",
            newBody = "Bản B",
            newMutationId = "op-8-def",
            nowMillis = 2000L
        )
        assertEquals(1, changed)

        // Server chỉ ACK đúng request revision 7 đã gửi.
        val ackedRows = dao.acknowledgeIfCurrent(
            accountId = sent.accountId,
            noteId = sent.noteId,
            sentRevision = sent.localRevision,
            sentMutationId = requireNotNull(
                sent.pendingMutationId
            )
        )
        assertEquals(0, ackedRows)

        val current = requireNotNull(
            dao.getNote("account-A", "N-42")
        )

        assertEquals("Bản B", current.body)
        assertEquals(8L, current.localRevision)
        assertEquals(6L, current.lastAckedRevision)
        assertEquals("op-8-def", current.pendingMutationId)
        assertTrue(current.pendingSync)
    }

    @Test
    fun matchingAckClearsOnlyCurrentRevision() = runTest {
        dao.insertInitial(initial())

        val result = dao.acknowledgeIfCurrent(
            accountId = "account-A",
            noteId = "N-42",
            sentRevision = 7L,
            sentMutationId = "op-7-abc"
        )
        assertEquals(1, result)

        val note = requireNotNull(
            dao.getNote("account-A", "N-42")
        )
        assertFalse(note.pendingSync)
        assertEquals(7L, note.lastAckedRevision)
        assertEquals(null, note.pendingMutationId)

        // ACK bị giao lặp không được làm gì thêm.
        assertEquals(
            0,
            dao.acknowledgeIfCurrent(
                "account-A", "N-42", 7L, "op-7-abc"
            )
        )
    }

    @Test
    fun wrongOperationIdDoesNotClearPending() = runTest {
        dao.insertInitial(initial())

        assertEquals(
            0,
            dao.acknowledgeIfCurrent(
                "account-A", "N-42", 7L, "wrong-operation"
            )
        )
        assertTrue(
            requireNotNull(
                dao.getNote("account-A", "N-42")
            ).pendingSync
        )
    }

    @Test
    fun ackIsIsolatedByAccount() = runTest {
        dao.insertInitial(initial("account-A", "N-42"))
        dao.insertInitial(initial("account-B", "N-42"))

        assertEquals(
            1,
            dao.acknowledgeIfCurrent(
                "account-A", "N-42", 7L, "op-7-abc"
            )
        )

        assertFalse(
            requireNotNull(
                dao.getNote("account-A", "N-42")
            ).pendingSync
        )
        assertTrue(
            requireNotNull(
                dao.getNote("account-B", "N-42")
            ).pendingSync
        )
    }
}
~~~

**Những gì được chứng minh:**

1. **Test stale:** edit revision 8 commit trước khi ACK 7; SQL trả 0, body B vẫn còn, pending true, mutation ID revision 8 vẫn giữ.
2. **Test current:** ACK đúng revision 7/op7 trả 1; lặp ACK cũ lần hai trả 0 và không thay đổi gì.
3. **Test mutation mismatch:** ACK đúng revision nhưng sai operation ID không được xóa pending.
4. **Test account isolation:** ACK A không ảnh hưởng note trùng ID ở account B.

**Giới hạn:** Các test này xác minh DAO SQL, chưa chứng minh backend thật có idempotency hoặc server version guard. Chúng cũng chưa chạy trong quy trình STEP 4; cần cấu hình dependencies AndroidX Test, Room và coroutines-test trước khi tích hợp.

## 16. Kiểm thử race thực với Fake API giữ ACK

Một test với DAO + Fake API có thể điều khiển chính xác thời điểm Worker gửi và người dùng chỉnh sửa, thay vì dùng `Thread.sleep(...)` cầu may.

### 16.1. Fake API có điểm chờ

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

class PausedNotesSyncApi : NotesSyncApi {

    val requestArrived =
        CompletableDeferred<NoteUpload>()

    val releaseResponse =
        CompletableDeferred<NoteUploadAck>()

    override suspend fun uploadNote(
        request: NoteUpload
    ): NoteUploadAck {
        requestArrived.complete(request)
        return releaseResponse.await()
    }
}
~~~

### 16.2. Kịch bản chạy test

~~~kotlin
// Trích đoạn nằm trong runTest sau khi tạo DAO và seed initial().
val api = PausedNotesSyncApi()
val processor = NoteSyncProcessor(dao, api)

val noteAtSend = requireNotNull(
    dao.getNote("account-A", "N-42")
)

val sending = async {
    processor.syncOne(noteAtSend)
}

// Chờ request revision 7 đến fake server.
val sent = api.requestArrived.await()
assertEquals(7L, sent.clientRevision)
assertEquals("Bản A", sent.body)

// Trong lúc HTTP đang chờ, user lưu Bản B vào Room.
dao.updateBodyLocally(
    accountId = "account-A",
    noteId = "N-42",
    newBody = "Bản B",
    newMutationId = "op-8-def",
    nowMillis = 2000L
)

// Fake server ACK đúng revision 7, không phải revision 8.
api.releaseResponse.complete(
    NoteUploadAck(
        accountId = sent.accountId,
        noteId = sent.noteId,
        acceptedClientRevision = sent.clientRevision,
        acceptedMutationId = sent.clientMutationId,
        serverRevision = "srv-159"
    )
)

assertEquals(
    SyncAttemptResult.ACKED_BUT_NOT_CURRENT,
    sending.await()
)

val current = requireNotNull(
    dao.getNote("account-A", "N-42")
)
assertEquals("Bản B", current.body)
assertEquals(8L, current.localRevision)
assertTrue(current.pendingSync)
~~~

Khi tích hợp snippet vào test thật, cần import `kotlinx.coroutines.async`, `org.junit.Assert.assertEquals`, `assertTrue` và các API DAO/test đã định nghĩa. Với `runTest`, coroutine gửi request và test sẽ đồng bộ ở `CompletableDeferred`, không phụ thuộc sleep hay tốc độ emulator. Test có thể bổ sung kiểm tra UI Flow vẫn báo “chờ đồng bộ” sau stale ACK.

### 16.3. Những test còn thiếu nếu chỉ kiểm tra một request

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| **C1** | ACK revision 7, Room vẫn 7/op7 | SQL 1 row, pending=false |
| **C2** | ACK revision 7, Room đã 8/op8 | SQL 0 row, pending=true |
| **C3** | ACK revision 8, Room đã 9/op9 | SQL 0 row, pending=true |
| **C4** | Hai ACK giống nhau cho cùng revision | Lần đầu 1 row, lần sau 0 |
| **C5** | ACK đúng revision, sai operation ID | Không clear pending |
| **C6** | ACK cho account A, noteId trùng B | Chỉ dữ liệu A bị tác động |
| **C7** | Server trả ACK note khác | Exception, không update Room |
| **C8** | Request timeout sau server commit | Retry cùng mutation ID; server không áp dụng side effect hai lần |
| **C9** | Process crash sau Room commit trước enqueue | Reconciliation tìm thấy pending |
| **C10** | Worker đang chạy, edit mới đến, enqueue KEEP bị bỏ | Drain/reconciliation vẫn gửi revision mới |
| **C11** | Server nhận revision 9 trước revision 8 | Server không bị old request overwrite |
| **C12** | Local đang pending, remote refresh có entity cũ | Không upsert mù làm mất edit |
| **C13** | User logout account A rồi login B | Work A không sử dụng token B |
| **C14** | Server 409/412 | Giữ pending và conflict workflow |
| **C15** | 401 không refresh được | Không retry nóng hoặc xóa pending |
| **C16** | Chuyển màn, Compose bị dispose | Room/Work vẫn giữ tiến độ sync |
| **C17** | Xóa note khi request cũ đang bay | Tombstone/outbox xử lý, ACK cũ không tái tạo note |

**Bài kiểm thử đủ mạnh** phải tạo được trạng thái “server ACK một snapshot, Room đã commit snapshot mới hơn” và đo được **số hàng SQL, state pending và nội dung cuối cùng**.

## 17. Quan sát vận hành và chẩn đoán an toàn

Khi lỗi đồng bộ ngoài thực tế, logs giúp tìm đúng điểm sai. Nhưng log **không được chứa token hay nội dung ghi chú nhạy cảm**.

Các trường có thể ghi ở mức metadata (theo policy bảo mật và hạn lưu):

~~~text
sync_attempt_id:       attempt-05
account_scope:         account pseudonym/hash
note_identity:         hashed note ID
sent_revision:         7
sent_mutation_id:      truncated/hashed operation ID
http_status:           200
ack_revision:          7
db_current_revision:   8
cas_updated_rows:      0
outcome:               STALE_ACK_NEWER_LOCAL_PENDING
~~~

**Không** log body ghi chú, Authorization Bearer token, refresh credential hoặc JSON đầy đủ có dữ liệu người dùng. Nếu operation ID hoặc note ID có thể làm lộ quan hệ định danh, chỉ lưu dạng ẩn danh theo chính sách của sản phẩm.

### 17.1. Phân biệt những triệu chứng gần giống nhau

| Triệu chứng | Chẩn đoán có khả năng | Cách điều tra |
| --- | --- | --- |
| UI báo synced dù người dùng vừa sửa | ACK cũ clear pending không có guard revision | Xem DAO `UPDATE` và `sentRevision` |
| Nội dung Room bị lùi về bản cũ sau ACK | Upsert entity/response cũ | ACK chỉ sửa metadata với CAS |
| Pending không bao giờ hết | Worker không đọc lại sau stale ACK, lost wake-up hoặc server conflict | Kiểm tra queue reconciliation, retry policy, last error |
| Một note bị gửi lại nhiều lần sau timeout | Server ACK mất, client retry | Kiểm tra idempotency key cố định |
| Server đang có bản A nhưng local là B | Request cũ đến server sau request mới | Kiểm tra server version/ETag và per-note ordering |
| Worker gửi ghi chú A bằng tài khoản B | Session/account scope không khớp | Kiểm tra account trong row, work input và gateway |
| Worker ACK nhầm note trùng ID | Điều kiện chỉ có noteId | Khóa theo account+noteId |
| App crash khi sync 409 | Không có conflict state/policy | Giữ pending, hiển thị xung đột |
| Người dùng sửa liên tục khiến worker không dừng | Drain loop vô hạn | Batch limit, backoff và scheduling rõ ràng |
| Tắt mạng làm app báo lưu thất bại | Ghép local commit với server ACK | Phân biệt SavedLocally/PendingSync/Synced |
| Có lỗi sau đăng xuất nhưng app retry mãi | Worker không phân biệt auth-required | Dừng retry nóng, chờ session đúng |
| Server response body ghi đè local dirty | Blind merge hoặc @Upsert toàn entity | Merge theo revision/field/conflict policy |
| Xóa note rồi ACK cũ làm nó sống lại | Không có tombstone và identity guard | Xử lý delete như mutation cần ACK riêng |

### 17.2. Các chỉ số chất lượng nên theo dõi

- Số pending notes/outbox operations theo account (không log nội dung).
- Tuổi pending lâu nhất và phân bố độ trễ từ local commit tới ACK.
- Tỉ lệ ACK CAS cập nhật 0 hàng vì revision đã đổi.
- Số retries theo lỗi network/401/409/5xx.
- Số lần server từ chối stale revision hoặc duplicate operation.
- Số lần mất wake-up được reconciliation phát hiện.
- Jank và tính phản hồi Compose khi Room phát cập nhật đồng bộ.
- Tỉ lệ note còn pending sau app restart hoặc sau khi có mạng lại.

ACK stale trả 0 hàng có thể là **tình huống bình thường** khi người dùng sửa tiếp, không nhất thiết báo lỗi đỏ. Điều cần cảnh báo là pending mới **không bao giờ được gửi**, hoặc backend có dữ liệu cũ hơn do reordering.

## 18. Bài thực hành: ACK phải đúng phiên bản đã gửi

### Đề bài — dữ liệu cố định

Ứng dụng học tập của bạn có Room note:

~~~text
accountId           = account-A
noteId              = N-42
title               = Room
body                = Bản A
localRevision       = 7
lastAckedRevision   = 6
pendingSync         = true
pendingMutationId   = op-7-abc
~~~

Server chấp nhận `NoteUpload` và trả ACK chứa account, note ID, mutation ID, client revision. Một Worker đọc snapshot, gửi request và gọi DAO `acknowledgeIfCurrent`.

**Diễn biến liên tục của ca chính:**

1. **T0:** Worker W1 chụp snapshot revision 7/op-7-abc, body A.
2. **T1:** W1 bắt đầu HTTP request, đang chờ ACK.
3. **T2:** Người học sửa body thành **Bản B**. Room commit revision **8**, mutation ID **op-8-def**, pending true.
4. **T3:** Server ACK chính request W1: revision **7**, mutation **op-7-abc**.
5. **T4:** Worker W2 đọc snapshot **revision 8**, bắt đầu gửi Bản B/op-8-def.
6. **T5:** Trong lúc W2 đang gửi, người học sửa body thành **Bản C**. Room commit revision **9**, mutation **op-9-ghi**, pending true.
7. **T6:** Server ACK W2 đúng revision **8**, mutation **op-8-def**.
8. **T7:** Worker W3 gửi snapshot revision **9**, mutation **op-9-ghi**, body C; server ACK chính mutation đó.
9. **T8:** UI đọc lại Room sau ACK W3.

**Yêu cầu:**

1. Viết bất biến cần thỏa để một ACK được quyền clear `pendingSync`.
2. Ở T3, `acknowledgeIfCurrent` phải cập nhật **mấy hàng**? Giải thích.
3. Ở T6, kết quả là bao nhiêu hàng?
4. Ở T7, khi không còn edit mới và ACK đúng rev9/op9, kết quả là bao nhiêu?
5. Lập bảng `body/localRevision/lastAckedRevision/pendingMutationId/pendingSync` từ T0 tới T8.
6. Nếu W1 retry vì timeout, `clientMutationId` phải giữ giá trị nào? Vì sao?
7. Vì sao `UPDATE notes SET pendingSync=0 WHERE noteId=:id` là sai, dù server đã trả HTTP 200?
8. Vì sao không dùng `dao.upsert(sentNote.copy(pendingSync=false))` sau ACK?
9. Nếu W2 nhận một ACK có `acceptedClientRevision=8` nhưng `acceptedMutationId="other-op"`, có được clear không?
10. Nếu người học đăng xuất A và đăng nhập B trước khi W3 chạy, Worker cần kiểm tra gì?
11. Nếu server nhận rev9 **trước** rev8 do mạng, riêng Room CAS có ngăn server bị lùi về rev8 không?
12. Nếu ứng dụng dùng outbox từng thao tác, có được đánh dấu outbox op7 đã ACK nhưng vẫn giữ note revision 8 pending không?
13. Chỉ ra **hai điểm crash** cần retry/recovery và giải thích dữ liệu pending còn hay mất.
14. Thiết kế ít nhất **sáu tests**, trong đó có ACK stale, duplicate ACK, sai mutation ID, account switch, server reordering và lost wake-up.

**Đầu ra mong đợi:** SQL CAS, bảng state với con số rõ ràng, sequence diagram ngắn và ma trận kiểm thử. Tự giải trước khi xem đáp án.

### Tự đối chiếu — bất biến và số hàng

**1.** Chỉ clear pending khi ACK xác nhận **đúng request đã gửi**, đồng thời Room vẫn có `accountId, noteId, localRevision, pendingMutationId` tương ứng và `pendingSync=true`.

**2.** T3: **0 hàng**, vì Room ở revision 8/op-8-def trong khi ACK thuộc rev7/op-7-abc.

**3.** T6: **0 hàng**, vì Room đã lên rev9/op-9-ghi trong khi ACK thuộc rev8/op-8-def.

**4.** T7: **1 hàng**, nếu không có sửa đổi mới và ACK khớp rev9/op-9-ghi.

**5. Bảng state**

| Mốc | body trong Room | localRevision | lastAckedRevision | pendingSync | pendingMutationId |
| --- | --- | ---: | ---: | --- | --- |
| T0: W1 chụp | A | 7 | 6 | true | op-7-abc |
| T1: W1 đang gửi | A | 7 | 6 | true | op-7-abc |
| T2: user lưu B | B | 8 | 6 | true | op-8-def |
| T3: ACK W1 rev7 | B | 8 | 6 | **true** | op-8-def |
| T4: W2 chụp rev8 | B | 8 | 6 | true | op-8-def |
| T5: user lưu C | C | 9 | 6 | true | op-9-ghi |
| T6: ACK W2 rev8 | C | 9 | 6 | **true** | op-9-ghi |
| T7/T8: ACK W3 rev9 | C | 9 | 9 | **false** | null |

Các ca đều giả định mỗi chỉnh sửa **commit thành công**, mỗi request được server ACK đúng payload đã gửi và không có xung đột server ngoài những điểm đã nêu. ACK cũ **không** nâng `lastAckedRevision` trong mô hình note-head đơn giản, vì lệnh ack head không chạy khi có revision mới; nếu cần lưu lịch sử ACK cũ, dùng outbox riêng.

**6.** Retry W1 vẫn dùng **op-7-abc** với cùng payload revision 7. Không tạo mutation ID mới mỗi lần timeout.

**7.** Vì khi Room đã revision 8 hoặc 9, câu UPDATE không điều kiện sẽ gắn “đã đồng bộ” cho một bản mà server chưa xác nhận.

**8.** `@Upsert` snapshot gửi cũ có thể ghi đè body C mới thành A/B; ACK chỉ cập nhật metadata có điều kiện, không ghi lại nội dung.

**9.** **Không.** ACK sai operation ID là sai contract; không thể hợp thức hóa chỉ vì số revision trùng.

**10.** Kiểm tra owner account của pending note và session hiện hành; không gửi dữ liệu A với token B. Đồng thời bảo vệ Room result theo account.

**11.** **Không.** CAS của Room chỉ bảo vệ database local. Server cần idempotency, version/ETag/conditional writes hoặc per-note ordering để không áp dụng request cũ sau request mới.

**12.** **Có.** ACK op7 xử lý record outbox op7; note head rev8 vẫn pending cho operation tiếp. Phải phân biệt ACK của từng event và trạng thái mới nhất của note.

**13.** Hai ví dụ: crash sau Room commit trước WorkManager enqueue → Room vẫn pending, reconciliation enqueue lại; crash sau server áp dụng trước khi client nhận ACK → pending vẫn true, retry cùng mutation ID để tránh side effect trùng.

**14. Ví dụ bộ test**

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| E1 | Room rev8, ACK rev7/op7 | 0 rows, pending=true |
| E2 | Room rev7/op7, ACK rev7/op7 | 1 row; ACK lặp lần sau 0 |
| E3 | Room rev8/op8, ACK rev8/sai ID | 0 rows, không clear |
| E4 | Account A và B cùng noteId N-42 | ACK A không sửa B |
| E5 | Server nhận rev9 rồi rev8 | Server chặn stale write, không lùi về rev8 |
| E6 | Work chạy, edit mới enqueue bị bỏ bởi KEEP | Drain/reconciliation vẫn gửi edit mới |
| E7 | Server commit nhưng ACK bị mất | Retry cùng operation ID, không side effect hai lần |
| E8 | Server 409 khi remote revision mới hơn | Giữ pending và conflict state |
| E9 | Crash sau Room commit trước enqueue | Reconciliation tạo work |
| E10 | UI nhận ACK stale sau khi body C commit | Badge vẫn báo pending |
| E11 | Delete note khi request cũ đang bay | Không tái tạo note từ ACK cũ |
| E12 | Offline suốt một giờ | Room giữ dữ liệu, work chờ mạng hoặc state thích hợp |

### Sơ đồ đối chiếu

~~~mermaid
flowchart TD
    A["Worker gửi snapshot N + operation X"] --> B["Server xác nhận đúng N/X?"]
    B -->|"Không"| C["Không ACK local, xử lý lỗi/contract"]
    B -->|"Có"| D["Room CAS WHERE revision=N AND operation=X"]
    D --> E{"Updated rows?"}
    E -->|"1"| F["Head hiện tại đã synced"]
    E -->|"0"| G["Head thay đổi/đã ACK/xóa; KHÔNG clear mới"]
    G --> H["Đọc lại pending / schedule tiếp"]
~~~

## 19. Tổng kết và tài liệu tham khảo

### Sơ đồ ghi nhớ

~~~text
Người dùng sửa ghi chú:
    ViewModel -> Repository
    -> Room UPDATE payload + localRevision++ + pendingSync=true
       + pendingMutationId mới
    -> WorkManager được enqueue / reconciliation tìm pending

Worker:
    Đọc Room snapshot (N, operation X, payload P)
    -> kiểm tra đúng account/session
    -> gửi P với N/X qua network
    -> server ACK đúng N/X
    -> Room UPDATE metadata
       WHERE accountId, noteId, localRevision=N,
             pendingMutationId=X, pendingSync=1

Kết quả:
    1 row  -> bản hiện hành đã được server xác nhận
    0 rows -> bản cũ đã nhận ACK nhưng local có thể đã mới hơn
              => KHÔNG xóa pending của bản mới

Server:
    Phải có idempotency và version/ordering policy,
    vì client CAS không tự ngăn request cũ đến server muộn.
~~~

### Tám nguyên tắc quan trọng

1. **ACK đúng cái đã gửi, không phải trạng thái đang có lúc nhận response.** Giữ `sentRevision` và `clientMutationId` từ snapshot bất biến.
2. **CAS ngay trong Room SQL**; không dùng `SELECT` rồi `UPDATE` không điều kiện.
3. **ACK stale phải giữ newer pending.** `0 rows` là một kết quả bảo vệ dữ liệu, không phải lý do ép update.
4. **Không upsert entity cũ khi ACK.** Chỉ cập nhật metadata của phiên bản khớp.
5. **Retry cùng mutation ID và payload.** Server cần idempotency; WorkManager không bảo đảm exactly-once của side effects.
6. **Giữ queue bền vững và tránh lost wake-up.** Room pending/outbox là dấu công việc; Worker drain/reconciliation và scheduler phải xử lý race lúc work đang chạy.
7. **Cô lập account và quản lý server ordering.** Room localRevision không phải serverRevision; server phải xử lý stale write và multi-device conflicts.
8. **UI phân biệt SavedLocally/PendingSync/Synced.** Chỉ báo đã đồng bộ sau ACK đúng revision, dù kết nối mạng hoặc Worker đã chạy xong.

### Tài liệu chính thức và nguồn đọc thêm

1. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth, queues, write strategies và xử lý conflict.
2. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — công việc nền bền vững và retry.
3. [Android Developers — Manage Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — unique work, policy, cancel và quan sát.
4. [Android Developers — Room persistence](https://developer.android.com/training/data-storage/room) — Entity, DAO, transactions.
5. [Android Developers — Accessing data with Room](https://developer.android.com/training/data-storage/room/accessing-data) — `@Query UPDATE`, DAO suspend và Flow.
6. [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions) — cập nhật note và outbox nguyên tử.
7. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer) — phân tách repository, dữ liệu cục bộ và nguồn mạng.
8. [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow) — quan sát dữ liệu local từ ViewModel.
9. [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state) — UI state, recomposition và state hoisting.
10. [Android Developers — Testing](https://developer.android.com/training/testing) — unit và instrumented tests.
11. [RFC 9110 — HTTP idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods) — khái niệm idempotency của HTTP; API nghiệp vụ vẫn phải định nghĩa semantics phù hợp.

*Ghi chú tích hợp:* Các code block minh họa một kiến trúc đồng bộ Room/WorkManager/Compose, không phải một app Android đầy đủ build-ready. `NoteSyncProcessor`, DAO, ViewModel và một số test là các mảnh ghép có thể triển khai; phần drain/Remote API/outbox có pseudocode được đánh dấu rõ để người học hoàn thiện theo hợp đồng backend. Khi áp dụng thật, cần chọn versions Room/Lifecycle/WorkManager/Retrofit tương thích, DI/WorkerFactory, migrations, schema indexes, auth/account isolation, TLS, idempotency, server versioning, monitoring và instrumentation tests. **Bước STEP 4 chỉ viết Markdown và cập nhật status YAML sau readback; Content QA chuyên môn thuộc STEP 6, chưa chạy.**
