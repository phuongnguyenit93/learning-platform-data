# Đối chiếu bản nháp và hàng đợi trước và sau khi hệ thống hủy tiến trình

Người dùng đang sửa ghi chú **N01** trên Android. Màn hình Compose vẫn hiển thị đúng phần văn bản mới nhập; ứng dụng đã tạo yêu cầu đồng bộ; WorkManager đang chuẩn bị gửi thay đổi. Người dùng chuyển sang ứng dụng khác. Hệ thống cần bộ nhớ và **kết thúc tiến trình** của ứng dụng ghi chú. Khi người dùng mở lại, điều gì được phép mất, điều gì nhất thiết phải còn và điều gì chưa thể xác định nếu một request đã được gửi nhưng chưa nhận được xác nhận?

Câu trả lời không thể chỉ là “WorkManager sẽ chạy lại” hoặc “ViewModel tự khôi phục”. Cần **đối chiếu dữ liệu đã commit trước khi tiến trình biến mất với dữ liệu đọc lại sau khi ứng dụng khởi động bằng một process mới**, đồng thời phân biệt tình trạng bản nháp, mutation hàng đợi, sequence, lease, kết quả server và phiên tài khoản.

Bài **“Đối chiếu bản nháp và hàng đợi trước và sau khi hệ thống hủy tiến trình”** nằm trong chương **Kiểm thử dữ liệu** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng Kotlin/Jetpack Compose, điều phối màn hình bằng ViewModel/Flow, lưu trữ Room, hỗ trợ offline và WorkManager. Ta dùng một tình huống xuyên suốt, bảng expected-state rõ ràng, Kotlin/Room tests, quy trình thử nghiệm hai pha trên emulator, ADB và bộ câu hỏi thực hành có lời giải.

> **Bất biến trung tâm:** Một thao tác đã được báo **“Đã lưu trên thiết bị”** phải có bằng chứng commit bền vững. Hàng đợi chưa ACK không được biến mất chỉ vì process chết. Một mutation đã gửi nhưng chưa biết server commit hay chưa phải được **đối soát**, không được tự động coi là thành công hay chắc chắn chưa gửi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **recomposition**, **Activity recreation**, **configuration change**, **system-initiated process death**, **user force-stop**, **app crash**, **reboot** và **clear data**.
2. Giải thích vì sao ViewModel, `StateFlow`, biến RAM và một `CoroutineScope` không phải nguồn dữ liệu bền.
3. Phân biệt `rememberSaveable`/`SavedStateHandle` với Room; hiểu saved state gắn với task stack và giới hạn thời điểm được ghi.
4. Xác định ranh giới **“chưa commit”** và **“Room transaction đã commit”** trước khi mô phỏng process death.
5. Thiết kế sơ đồ bản nháp chứa revision, `lastQueuedRevision`, `lastAckedRevision`.
6. Thiết kế outbox có accountId, noteId, sequence, mutationId, payload snapshot, state và lease.
7. Ghi bản nháp và enqueue thay đổi theo đúng nghiệp vụ, dùng `RoomDatabase.withTransaction` khi cần cập nhật nhiều bảng.
8. Kiểm thử idempotent enqueue, tránh nhấn Lưu hai lần tạo duplicate mutation cho cùng revision.
9. Chụp **snapshot bền vững** trước khi kill, đóng và mở lại database, so sánh theo khóa nghiệp vụ.
10. Phân biệt kiểm thử Room in-memory, file-backed reopen, process kill hai pha, migration và WorkManager testing.
11. Tái hiện các điểm kill **trước commit**, **sau commit nhưng trước enqueue WorkManager**, **đang gửi HTTP**, **sau server ACK nhưng trước local ACK commit**.
12. Đọc `PENDING/IN_FLIGHT/UNCERTAIN/NEEDS_AUTH/CONFLICT` đúng nghĩa sau restart.
13. Giữ đúng thứ tự sequence per note và không phát DELETE/UPDATE mới khi mutation trước chưa ACK.
14. Hiểu vì sao `WorkInfo.State.SUCCEEDED` không chứng minh hết mutation trong Room.
15. Giữ dữ liệu **A:N01** và **B:N01** độc lập khi có nhiều tài khoản.
16. Viết các test kiểm tra lỗi transaction rollback, duplicate, cursor/ACK cũ, sửa mới đến muộn và queue không bị quên.
17. Xử lý attachment nằm trên private storage hoặc URI grant có thể hết hiệu lực sau restart.
18. Dùng `adb shell am kill` phù hợp, xác minh PID thực sự thay đổi, không đánh đồng với `force-stop`.
19. Thiết kế một **test harness ngoài process** vì instrumentation tự kill process của chính mình có thể làm test runner chết.
20. Đề xuất ma trận nghiệm thu và giải bài tập đối chiếu dữ kiện trước/sau theo từng ca độc lập.

## 2. Câu chuyện dữ liệu xuyên suốt: A và B cùng có N01

Ứng dụng **Notes Offline** dùng hai account:

- **A** có ghi chú `N01`. User A nhập “Bản A v1”, nhấn Lưu, tạo mutation `a-101`.
- **B** cũng có ghi chú tên `N01`, nhưng nội dung “Bản B riêng”. Đây là một record hoàn toàn khác nhờ khóa ghép `(accountId,noteId)`.
- Sau đó A sửa thành “Bản A v2”, tạo `a-102`; một worker có thể đang gửi `a-101` khi hệ thống kết thúc process.
- Mỗi mutation có **một snapshot bất biến** của dữ liệu đúng thời điểm enqueue; không được gửi nội dung v2 dưới ID của mutation v1.
- Server hỗ trợ kiểm tra/trả ACK theo **mutationId** và quy tắc idempotency khi cần retry; trong test, API là fake hoặc local server có điều khiển.
- Không có giả định app sẽ được Android đánh thức ngay sau khi process bị kill.
- Mỗi bài tập tình huống ở phần cuối là **độc lập**, không lấy kết quả của ca trước làm đầu vào ca sau.

### 2.1. Ba trạng thái của một bản sửa

```text
A đang gõ "Bản A v2"
   |
   +-- Chỉ nằm trong TextField/StateFlow
   |     -> Chưa có bằng chứng bền vững.
   |
   +-- Draft revision 2 đã commit vào Room
   |     -> Draft sống qua process kill.
   |
   +-- Outbox mutation a-102 đã commit
         -> Thay đổi revision 2 đã được xếp hàng.
         -> Có thể chờ WorkManager.
         -> Chưa có nghĩa server đã ACK.
```

Không dùng một nhãn **“Đã lưu”** cho cả ba. Tối thiểu cần phân biệt **Chưa lưu trên thiết bị**, **Đã lưu bản nháp**, **Đang chờ đồng bộ** và **Đã được máy chủ xác nhận**.

### 2.2. Tại sao phải giữ payload snapshot?

Giả sử:

```text
t1  A:N01 draftRev=1, body="A-v1".
t2  Enqueue a-101 seq1 payload="A-v1".
t3  A sửa bản nháp thành "A-v2" draftRev=2.
t4  Worker nhận a-101.
```

Worker phải gửi **A-v1**, không query draft mới nhất rồi gửi **A-v2** dưới `mutationId=a-101`. Nếu server đã lưu a-101 và client timeout, retry bằng ID cũ nhưng payload mới phá vỡ hợp đồng idempotency.

## 3. Các sự kiện thường bị gọi nhầm là “process death”

| Tình huống | Điều thực sự xảy ra | Điều có thể kết luận |
| --- | --- | --- |
| **Recomposition** | Compose gọi lại hàm UI | Process, Activity có thể vẫn còn |
| **Activity recreation** do xoay màn | Activity bị tạo lại; process thường vẫn sống | ViewModel có thể được giữ trong scope thích hợp |
| **Developer option “Don't keep activities”** | Activity bị destroy khi rời màn | **Không phải bảo đảm process đã chết** |
| **System-initiated process death** | Hệ thống giết process khi app ở background | RAM/ViewModel mất, dữ liệu đã commit đĩa còn |
| `adb shell am kill <package>` | Yêu cầu kill process nền nếu hệ thống cho phép | Cần xác minh PID biến mất; có thể không có hiệu lực |
| `adb shell am force-stop <package>` | Đưa package vào stopped state, chặn nhiều hoạt động nền | **Không** tương đương system memory reclaim |
| `adb shell pm clear <package>` | Xóa dữ liệu ứng dụng | Room bị xóa; **không** dùng để test độ bền Room |
| App crash | Process lỗi, có thể bị kết thúc đột ngột | Không bảo đảm callback cleanup được gọi |
| Reboot | Thiết bị khởi động lại | Room/private files thường còn; saved UI state không nhất thiết còn |
| User gỡ app | Dữ liệu app có thể bị xóa theo hệ thống/policy | Không phải tình huống process recovery |

### 3.1. Quy tắc của `onDestroy()`

Khi system kill process, **không có bảo đảm** Android gọi `Activity.onDestroy()` hoặc code cleanup của app để “lưu nốt” dữ liệu. Do đó:

```kotlin
// KHÔNG ĐÚNG nếu đây là con đường lưu duy nhất:
override fun onDestroy() {
    persistImportantDraft() // Không bảo đảm được gọi.
    super.onDestroy()
}
```

Tương tự, không dựa vào `Application.onTerminate()` để thực hiện việc lưu cuối trong production Android.

### 3.2. Trạng thái bền nằm ở đâu?

| Nơi chứa | Xoay màn | System process kill | Force-stop rồi mở app | Dùng cho |
| --- | --- | --- | --- | --- |
| `remember` / RAM field | Có thể mất nếu component bị tạo lại | Mất | Mất | Trạng thái UI tạm |
| `ViewModel` / `StateFlow` ở RAM | Thường giữ theo scope | Mất | Mất | Điều phối UI |
| `rememberSaveable` | Có thể khôi phục | Có điều kiện và gắn task saved state | **Không bảo đảm** | Selection, scroll, text nhỏ |
| `SavedStateHandle` | Có thể khôi phục | Có điều kiện và gắn task saved state | **Không bảo đảm** | ID/route/filter nhỏ |
| Room/SQLite đã commit | Còn | Còn | Còn, trừ xóa data | Draft, outbox, business state |
| App-private file đã ghi xong | Còn | Còn | Còn | Attachment đã import |
| WorkManager request đã lưu | Thường còn | Có cơ chế reschedule | Có giới hạn force-stop; khởi chạy lại app để reconcile | Scheduling |
| Remote server state | Không phụ thuộc Activity | Không tự biết chỉ nhờ client restart | Phải query/ACK | Thành công remote |

**Ngoại lệ:** Dữ liệu local có thể mất khi user xóa dữ liệu app, uninstall, thiết bị hỏng, dữ liệu bị app chủ động dọn hoặc migration sai. “Room sống qua process kill” không phải lời hứa backup chống mọi mất mát.

## 4. SavedStateHandle và rememberSaveable không thay database

Tài liệu Android khuyên lưu trạng thái UI **nhỏ, đơn giản** vào `SavedStateHandle` hoặc `rememberSaveable`, chẳng hạn `noteId`, tab hiện tại, lựa chọn filter, vị trí cuộn. **Bản nháp có giá trị nghiệp vụ** và hàng đợi sync cần lưu bền trên đĩa.

### 4.1. Một ví dụ đúng phạm vi

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class NoteEditorViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    val noteId: String =
        checkNotNull(savedStateHandle["noteId"])
}
```

`noteId` là khóa để ViewModel **đọc lại draft từ Room**. Không nhét danh sách 200 ảnh, object Room entity khổng lồ hay toàn bộ outbox vào SavedStateHandle.

### 4.2. Cảnh báo thời điểm ghi saved state

Theo tài liệu Android, `SavedStateHandle`/saved instance state được **chụp khi Activity chuyển sang stopped**. Ghi thêm vào handle trong lúc Activity đã stopped không bảo đảm bản mới được lưu nếu không có vòng `onStart → onStop` tiếp theo. Ngoài ra, nếu task stack biến mất, saved state cũng có thể không được khôi phục.

Vì vậy một test cần kiểm tra:

```text
User sửa N01 -> Room commit -> UI thông báo lưu xong
         |
         +-- System kill trong background:
             Room phải phục hồi N01.
             SavedStateHandle chỉ cần giữ noteId
             nếu navigation/task cho phép.
         |
         +-- User force-stop/đóng task:
             Mở app có thể trở về launcher.
             Room vẫn phải chứa draft/outbox.
```

Không xác nhận tính đúng của Room bằng cách thấy TextField tự khôi phục từ `rememberSaveable`; test phải **đọc bản ghi DB**.

## 5. Bản chất kiểm thử “trước–sau”: snapshot + invariant

Một test process-death đúng cần **hai tập bằng chứng**: snapshot trước khi kill và snapshot **sau khi đọc từ một process/database instance mới**.

| Nhóm | Trước | Sau | Bất biến |
| --- | --- | --- | --- |
| Draft | Owner, noteId, body, revision | Đọc lại từ Room | Không mất revision đã commit |
| Queue | mutationId, sequence, payload hash, state | Đọc lại từ Room | Không mất mutation chưa ACK |
| Cursor | allocated/acked sequence | Đọc lại từ Room | Không nhảy số, không ACK giả |
| Attachment | URI grant/private file ID | Kiểm tra file sau restart | Không giả file/URI còn truy cập |
| Account | A/B, generation | Kiểm tra scope theo row và phiên mới | Không dùng token B cho A |
| Work | WorkRequest ID và state nếu có | WorkInfo từ WorkManager | Không suy WorkInfo là ACK |
| Remote | Server log theo mutation ID | Query server/mock | Phân biệt đã commit/unknown |
| UI | Text user nhìn thấy | Render từ Room | Không hiển thị nhầm dữ liệu cũ |

### 5.1. Không so sánh nguyên xi timestamp/lease

Sau restart, những trường được phép thay đổi nếu đồng bộ thực sự được chạy: `attempts`, `leaseId`, `updatedAt`, `notBeforeMillis`, `WorkInfo`. Test nên **đóng băng backend/network và không khởi chạy worker** trong ca “persistence thuần”, hoặc đặt tập biến đổi cho phép có kiểm soát. Nếu không, snapshot có thể khác vì công việc hợp lệ đã chạy, chứ không phải dữ liệu bị mất.

### 5.2. Snapshot có phiên bản và khóa rõ

Một bản ghi kiểm thử nên có:

```text
checkpointId = "C01"
accountId    = "A"
noteId       = "N01"
draftRev     = 2
bodySha256   = SHA256(UTF-8 draft body)
queuedIds    = ["a-101", "a-102"]
cursor       = allocated=2, acked=0
serverAcked  = []
workState    = ENQUEUED  (nếu test có WorkManager)
phase        = AFTER_COMMIT_BEFORE_KILL
```

**Không cần lưu nội dung note nhạy cảm vào log CI.** Dùng dữ liệu giả trong test, hoặc hash/IDs tổng quát; không in token, ảnh, vị trí hoặc payload user thật. Snapshot phục vụ kiểm thử có thể lưu ở nơi do **harness ngoài app quản lý**, vì nếu lưu chỉ trong biến static của app, nó sẽ mất khi process chết.

## 6. Các cửa sổ hỏng khi hệ thống kết thúc process

```mermaid
flowchart TD
    A[User nhập bản nháp] --> B{Draft đã commit Room?}
    B -- Chưa --> C[Chỉ RAM: không được báo đã lưu]
    B -- Rồi --> D[Draft bền ở Room]
    D --> E{Outbox enqueue transaction đã commit?}
    E -- Chưa --> F[Draft còn, lệnh chưa xếp hàng]
    E -- Rồi --> G[Draft và mutation bền]
    G --> H[WorkManager được đánh thức]
    H --> I[Worker claim mutation]
    I --> J[Gửi API ngoài transaction]
    J --> K{Có ACK xác thực?}
    K -- Không rõ --> L[IN_FLIGHT/UNCERTAIN, cần đối soát]
    K -- Có --> M[Room transaction ACK + cursor + delete]
    M --> N[Đã ACK bền, chưa chắc draft mới nhất đã ACK]
    C --> O[System kill]
    F --> O
    G --> O
    I --> O
    J --> O
    M --> O
```

| Điểm kill | Snapshot trước kill | Kỳ vọng sau restart |
| --- | --- | --- |
| P0 — trước draft commit | Chỉ buffer UI chưa commit | Không bảo đảm buffer còn |
| P1 — sau draft commit, trước enqueue | Draft revision mới bền; queue chưa có | Draft còn, UI “chưa xếp hàng” hoặc resume enqueue theo policy |
| P2 — đang trong transaction enqueue | Chưa biết commit hay rollback | **Tất cả hoặc không có** các thay đổi cùng transaction |
| P3 — sau enqueue commit, trước WorkManager schedule | Draft + outbox bền | Mutation còn và có đường schedule/reconcile |
| P4 — worker vừa claim | Row IN_FLIGHT/lease | Row không biến mất, có recovery |
| P5 — HTTP đã gửi, client chưa nhận response | Server có thể đã commit | Không xóa/ACK giả; idempotency/reconcile |
| P6 — server ACK về, trước local ACK transaction | Server ACK nhưng local chưa ghi | Đối soát/ACK lại an toàn, không gửi mutation ID khác |
| P7 — sau ACK transaction commit | Cursor đã tiến, row ACKed/xóa | Không tái gửi mutation đã xác nhận |
| P8 — user sửa rev2 khi ACK rev1 về | Draft rev2 và mutation rev2 | ACK rev1 không đè rev2 hoặc báo toàn note đã synced |

**Điểm quan trọng:** Không thể có transaction duy nhất trải từ Android Room qua Internet tới server và WorkManager scheduler. Mỗi ranh giới phải có cơ chế bền vững/đối soát độc lập.

## 7. Quy ước thiết kế data model cho bài thực hành

Để ví dụ Kotlin nhất quán, ta tách ba bảng:

1. **`note_drafts`**: nội dung bản nháp đang sửa, `draftRevision`, `lastQueuedRevision`, `lastAckedRevision`.
2. **`note_queue_cursors`**: sequence cuối đã cấp và cuối đã ACK theo `(accountId,noteId)`.
3. **`note_outbox`**: một immutable mutation payload cho mỗi sequence; trạng thái pending/in-flight/uncertain.

### 7.1. Các giá trị kiểm thử

```text
accountId: "A", "B"                 (chỉ ID thử nghiệm)
noteId: "N01", "N02"
mutationId: "a-101", "a-102", "b-201"
sequence: 1, 2, ...
draftRevision: 1, 2, ...
nowMillis: 10_000, 13_000, ...
leaseId: "lease-a-1", "lease-a-2"
```

Không tạo `mutationId` bằng `noteId` đơn thuần, vì A và B có thể cùng N01. Hợp đồng idempotency của server cần đúng scope account/user và tránh trùng mutation ID toàn hệ thống.

### 7.2. Quy ước state

| State | Ý nghĩa | Có tự xóa sau process kill không? |
| --- | --- | --- |
| `PENDING` | Chưa gửi hoặc được phép gửi lại sau defer | Không |
| `IN_FLIGHT` | Worker đã claim, request có thể đã gửi | Không |
| `UNCERTAIN` | Chưa biết remote side effect | Không |
| `NEEDS_AUTH` | Không có credential đúng account | Không |
| `CONFLICT` | Cần giải quyết xung đột | Không |
| `ACKED` (logic) | ACK server đã được xác minh và commit local | Có thể xóa outbox row trong cùng transaction cập nhật cursor |
| `CANCELLED` | User hủy theo nghiệp vụ, có quyết định rõ | Không tự suy từ process kill |

Nếu production xóa row ngay sau ACK, `lastAckedSequence` ở cursor và các metadata cần thiết vẫn phải bền; test không được coi “outbox rỗng” là mất dữ liệu khi **đã có bằng chứng ACK**.

## 8. Room entity cho bản nháp

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "noteId"]
)
data class DraftEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val draftRevision: Long,
    val lastQueuedRevision: Long,
    val lastAckedRevision: Long,
    val updatedAtMillis: Long
)
```

Ý nghĩa các trường:

- `draftRevision`: mỗi bản sửa **đã commit draft** tăng số này.
- `lastQueuedRevision`: revision mới nhất đã được enqueue thành mutation.
- `lastAckedRevision`: revision mới nhất đã được server ACK và đã commit ACK local.
- Một draft được xem còn thay đổi chưa được server xác nhận khi `draftRevision > lastAckedRevision`.
- **Không** sửa `lastAckedRevision` khi WorkManager chỉ start hoặc server request timeout.
- Khi ACK rev1 về muộn và user đang sửa rev2, chỉ tiến `lastAckedRevision` tương ứng; **không** ghi đè `title/body` của rev2.

Giới hạn: Đây là mô hình **save snapshot** cho bài học. Dự án có thể có local event log hoặc conflict resolution phức tạp hơn, nhưng vẫn cần phân biệt *đã lưu local*, *đã enqueue* và *đã ACK*.

## 9. Room entity cho cursor và mutation outbox

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "note_queue_cursors",
    primaryKeys = ["accountId", "noteId"]
)
data class QueueCursorEntity(
    val accountId: String,
    val noteId: String,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long
)

@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountId", "noteId", "sequence"],
    indices = [
        Index(
            value = ["mutationId"],
            unique = true
        ),
        Index(
            value = [
                "accountId", "state", "notBeforeMillis"
            ]
        )
    ]
)
data class OutboxEntity(
    val accountId: String,
    val noteId: String,
    val sequence: Long,
    val mutationId: String,
    val draftRevision: Long,
    val payloadJson: String,
    val state: String = "PENDING",
    val notBeforeMillis: Long = 0L,
    val leaseId: String? = null,
    val leaseUntilMillis: Long = 0L
)
```

Cấu trúc này cho phép:

- A:N01 seq1 và B:N01 seq1 cùng tồn tại.
- `payloadJson` là snapshot của đúng `draftRevision`.
- `sequence == cursor.lastAckedSequence+1` là lệnh **đủ thứ tự** trong cùng note.
- Một row có `state=IN_FLIGHT` và lease là dấu vết request có thể đã bắt đầu, không được tự gửi lại mù sau restart.
- `notBeforeMillis` có thể chặn retry cho tới thời điểm server cho phép.

**Không coi lease hết hạn đồng nghĩa server chưa nhận request**. Lease chỉ kiểm soát claim cục bộ; nếu HTTP đã gửi rồi process chết, remote outcome có thể đã xảy ra.

## 10. DAO cho draft

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface DraftDao {
    @Query(
        "SELECT * FROM note_drafts " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): DraftEntity?

    @Upsert
    suspend fun upsert(row: DraftEntity)

    @Query(
        "SELECT * FROM note_drafts " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "LIMIT 1"
    )
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<DraftEntity?>

    @Query(
        """
        UPDATE note_drafts
        SET lastAckedRevision=:revision
        WHERE accountId=:accountId
          AND noteId=:noteId
          AND draftRevision>=:revision
          AND lastAckedRevision<:revision
        """
    )
    suspend fun advanceAckedRevision(
        accountId: String,
        noteId: String,
        revision: Long
    ): Int
}
```

**Lưu ý:** `advanceAckedRevision` không sửa body/title. Tình huống ACK rev1 về khi draft rev2 đã lưu sẽ có `draftRevision=2`, `lastAckedRevision=1`; bài test phải xác minh body rev2 vẫn nguyên.

## 11. DAO cho cursor và outbox

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface QueueCursorDao {
    @Query(
        "SELECT * FROM note_queue_cursors " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): QueueCursorEntity?

    @Upsert
    suspend fun upsert(row: QueueCursorEntity)
}

@Dao
interface OutboxDao {
    @Insert
    suspend fun insert(row: OutboxEntity)

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId=:accountId " +
        "ORDER BY noteId, sequence"
    )
    suspend fun listForAccount(
        accountId: String
    ): List<OutboxEntity>

    @Query(
        "SELECT * FROM note_outbox " +
        "WHERE accountId=:accountId AND noteId=:noteId " +
        "AND sequence=:sequence LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String,
        sequence: Long
    ): OutboxEntity?

    @Query(
        """
        SELECT o.* FROM note_outbox o
        INNER JOIN note_queue_cursors c
          ON o.accountId=c.accountId
         AND o.noteId=c.noteId
        WHERE o.accountId=:accountId
          AND o.sequence=c.lastAckedSequence+1
          AND o.state='PENDING'
          AND o.notBeforeMillis<=:nowMillis
        ORDER BY o.noteId,o.sequence
        LIMIT 1
        """
    )
    suspend fun nextEligible(
        accountId: String,
        nowMillis: Long
    ): OutboxEntity?

    @Query(
        """
        UPDATE note_outbox
        SET state='IN_FLIGHT',
            leaseId=:leaseId,
            leaseUntilMillis=:leaseUntilMillis
        WHERE accountId=:accountId
          AND noteId=:noteId
          AND sequence=:sequence
          AND state='PENDING'
          AND notBeforeMillis<=:nowMillis
        """
    )
    suspend fun tryClaim(
        accountId: String,
        noteId: String,
        sequence: Long,
        leaseId: String,
        leaseUntilMillis: Long,
        nowMillis: Long
    ): Int

    @Query(
        """
        DELETE FROM note_outbox
        WHERE accountId=:accountId
          AND noteId=:noteId
          AND sequence=:sequence
          AND mutationId=:mutationId
          AND state='IN_FLIGHT'
          AND leaseId=:leaseId
        """
    )
    suspend fun deleteAckedClaim(
        accountId: String,
        noteId: String,
        sequence: Long,
        mutationId: String,
        leaseId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
        "WHERE accountId=:accountId"
    )
    fun observeOutstanding(
        accountId: String
    ): Flow<Int>

    @Query(
        "SELECT COUNT(*) FROM note_outbox " +
        "WHERE accountId=:accountId"
    )
    suspend fun countForAccount(
        accountId: String
    ): Int
}
```

Câu `nextEligible` **không** chọn `IN_FLIGHT` hoặc `UNCERTAIN`. Vì vậy sau restart cần thành phần **recovery** riêng: đọc các lease cũ, đối soát mutationId và quyết định có thể replay hay chưa. Đừng sửa query thành “mọi row không phải ACKED” rồi gửi hết.

## 12. NotesDatabase cho ví dụ

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        DraftEntity::class,
        QueueCursorEntity::class,
        OutboxEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun drafts(): DraftDao
    abstract fun cursors(): QueueCursorDao
    abstract fun outbox(): OutboxDao
}
```

`version=1` minh họa **schema mới** cho bài tự chứa. Khi thêm các bảng này vào ứng dụng đang tồn tại, phải nâng database version và tạo **migration** giữ nguyên dữ liệu cũ; không dùng `fallbackToDestructiveMigration()` cho dữ liệu offline quan trọng chỉ để test xanh.

### 12.1. Giới hạn của ví dụ entity/DAO

Ví dụ chưa mô hình hóa:

- Credential và server revision/ETag.
- Conflict resolution giữa client/server.
- Logical delete/tombstone.
- Multipart attachment metadata.
- Mọi kiểu retry và thẩm quyền thay đổi account.
- Recovery của lease `IN_FLIGHT`/`UNCERTAIN`.

Những phần đó được phân tích ở các tình huống sau; không nên giả định class mẫu là production-ready chỉ vì có thể tạo được Room schema.

### 12.2. Điều kiện để tích hợp những đoạn Kotlin vào dự án

- Các entity, DAO và `NotesDatabase` được trình bày theo từng khối; khi đưa vào ứng dụng thật, cần đặt chúng trong package/import nhất quán, khai báo Room runtime, compiler/KSP và API `withTransaction` tương ứng phiên bản thư viện.
- Ví dụ `NoteUpsertPayload` sử dụng `@Serializable` và `Json.encodeToString`: cần cấu hình plugin/dependency kotlinx.serialization của dự án hoặc thay bằng serializer đang dùng.
- Những ví dụ `@Test` xuất hiện ở phần 19, 20 và 23 là **method của một JUnit test class** (chẳng hạn `DraftOutboxFileBackedTest` hoặc một class AndroidJUnit4 riêng), không phải hàm test top-level độc lập.
- Đối với các phép thử file-backed/in-memory có `ApplicationProvider`, cần AndroidX Test và thiết bị/emulator. Không gọi những đoạn instrumentation là test JVM thuần chỉ vì chúng dùng `runTest`.
- Worker `NotesSyncWorker` ở phần 26 chỉ là tên lớp đại diện cần implementation và `WorkerFactory`/DI thực tế; không tự giả định constructor được WorkManager inject.
- Không chạy schema test với destructive migration để che lỗi. Với sản phẩm đã có dữ liệu, thiết kế migration theo schema gốc và kiểm tra file-backed database thực.

## 13. Ghi bản nháp **trước** khi tạo outbox

Nhiều UI dùng `TextField` và `StateFlow` để giảm số lần ghi database. Tuy nhiên, với một yêu cầu bảo đảm không mất **bản sửa đã được thông báo lưu**, hệ thống phải có một ranh giới commit rõ.

### 13.1. Hàm persistDraft có revision tăng dần

```kotlin
import androidx.room.withTransaction

interface TimeSource {
    fun nowMillis(): Long
}

class DraftWriter(
    private val db: NotesDatabase,
    private val clock: TimeSource
) {
    suspend fun persistDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    ): DraftEntity =
        db.withTransaction {
            require(accountId.isNotBlank())
            require(noteId.isNotBlank())

            val previous =
                db.drafts().find(accountId, noteId)

            val revision =
                if (previous == null) {
                    1L
                } else {
                    check(
                        previous.draftRevision <
                            Long.MAX_VALUE
                    )
                    previous.draftRevision + 1L
                }

            val updated = DraftEntity(
                accountId = accountId,
                noteId = noteId,
                title = title,
                body = body,
                draftRevision = revision,
                lastQueuedRevision =
                    previous?.lastQueuedRevision ?: 0L,
                lastAckedRevision =
                    previous?.lastAckedRevision ?: 0L,
                updatedAtMillis = clock.nowMillis()
            )

            db.drafts().upsert(updated)
            updated
        }
}
```

`persistDraft` không tự tạo outbox. Nó tạo một **checkpoint bản nháp cục bộ**. UI chỉ hiển thị **“Đã lưu bản nháp trên thiết bị”** sau khi `suspend` function hoàn tất thành công. Nếu app bị kill **trước khi transaction trả kết quả**, không được hứa thay đổi mới nhất đã commit, kể cả khi người dùng vẫn nhìn thấy ký tự trong TextField.

### 13.2. Debounce không phải durability guarantee

Ví dụ khi user gõ:

```text
t=0 ms    user sửa "A" -> "A1"
t=100 ms  user sửa "A1" -> "A12"
t=200 ms  user sửa "A12" -> "A123"
t=250 ms  process chết
t=500 ms  debounce mới định commit
```

Nếu bản sửa chưa commit ở `t=250`, nó **không được bảo đảm sống** qua process death. Điều này không có nghĩa debounce sai; nó có nghĩa **UI/UX phải nói đúng mức bảo đảm**. Có thể debounce để tiết kiệm I/O, nhưng phải có cơ chế flush/cam kết save cụ thể và kiểm thử ranh giới. Không dựa duy nhất vào `onStop`/`onDestroy` để “lưu nốt” mọi thứ khi OS kill.

## 14. Enqueue snapshot bằng Room transaction

Khi user nhấn **Lưu và đồng bộ**, repository cần cấp sequence, snapshot payload, cập nhật cursor và đánh dấu draft revision đã xếp hàng **trong cùng transaction**.

### 14.1. Payload có phiên bản và dữ liệu bất biến

```kotlin
import kotlinx.serialization.Serializable

@Serializable
data class NoteUpsertPayload(
    val noteId: String,
    val title: String,
    val body: String,
    val draftRevision: Long
)
```

Production có thể dùng kotlinx.serialization `Json`, Moshi hoặc serializer khác, nhưng **payload đã enqueue phải ổn định**. Không để Worker tự query title/body mới nhất rồi tạo payload dưới mutationId cũ.

### 14.2. EnqueueUseCase

```kotlin
import androidx.room.withTransaction
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.util.UUID

class EnqueueDraftUseCase(
    private val db: NotesDatabase,
    private val json: Json = Json,
    private val nextId: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    suspend fun queueCurrentDraft(
        accountId: String,
        noteId: String
    ): String? = db.withTransaction {
        val draft = db.drafts().find(
            accountId,
            noteId
        ) ?: error("Không có bản nháp cần lưu")

        // Nhấn Lưu lặp lại trên cùng revision
        // không tạo mutation thứ hai.
        if (
            draft.draftRevision <=
            draft.lastQueuedRevision
        ) {
            return@withTransaction null
        }

        val cursor = db.cursors().find(
            accountId,
            noteId
        ) ?: QueueCursorEntity(
            accountId = accountId,
            noteId = noteId,
            lastAllocatedSequence = 0L,
            lastAckedSequence = 0L
        )

        check(
            cursor.lastAllocatedSequence <
                Long.MAX_VALUE
        )
        val seq = cursor.lastAllocatedSequence + 1L
        val id = nextId()

        val payload = json.encodeToString(
            NoteUpsertPayload(
                noteId = noteId,
                title = draft.title,
                body = draft.body,
                draftRevision = draft.draftRevision
            )
        )

        db.outbox().insert(
            OutboxEntity(
                accountId = accountId,
                noteId = noteId,
                sequence = seq,
                mutationId = id,
                draftRevision =
                    draft.draftRevision,
                payloadJson = payload
            )
        )

        db.cursors().upsert(
            cursor.copy(
                lastAllocatedSequence = seq
            )
        )

        db.drafts().upsert(
            draft.copy(
                lastQueuedRevision =
                    draft.draftRevision
            )
        )

        id
    }
}
```

Nếu insert outbox hoặc update cursor lỗi, transaction sẽ rollback **cả ba thao tác**. Không có trạng thái “draft.lastQueuedRevision đã tăng mà mutation mới không tồn tại” sau một transaction thất bại.

### 14.3. Thứ tự commit và schedule WorkManager

```text
1. persistDraft(...) -> commit Room
2. queueCurrentDraft(...) -> commit Room
3. enqueue WorkManager work
4. Worker đọc Room và gửi mutation
```

Giữa **bước 2 và bước 3**, process có thể chết. Mutation vẫn còn trong Room nhưng **không có WorkRequest mới** nếu nó chưa được enqueue. Vì vậy cần **reconciliation/wake-up path** khi app mở lại, khi đăng nhập lại hoặc cơ chế quét bền khác phù hợp; `WorkManager.enqueueUniqueWork(KEEP)` cũng có race với Worker gần kết thúc, không là trigger transactionally coupled với Room.

### 14.4. Một thiết kế khác: lưu bản nháp và queue cùng transaction

Nếu yêu cầu UX của nút **Lưu** là “bản sửa hiện tại đã được lưu bền và sẵn sàng đồng bộ” thì có thể kết hợp **persistDraft + queueCurrentDraft** trong **một `db.withTransaction`** với text snapshot từ UI. Cách tách làm hai transaction ở trên cố ý để người học kiểm tra được cửa sổ **draft saved but not queued**. Dù chọn cách nào, phải định nghĩa rõ ràng thông điệp UI và invariant tương ứng.


## 15. Tạo snapshot có thể đối chiếu sau một process mới

Một snapshot test tốt lấy dữ liệu bằng **DAO**, không đọc object `DraftEntity` đang giữ trong ViewModel. Nó chứa đúng những trường cần cho invariant và có thể serialization ra ngoài process đang test.

### 15.1. DTO snapshot

```kotlin
data class PersistedNoteSnapshot(
    val accountId: String,
    val noteId: String,
    val draftRevision: Long?,
    val lastQueuedRevision: Long?,
    val lastAckedRevision: Long?,
    val title: String?,
    val body: String?,
    val lastAllocatedSequence: Long,
    val lastAckedSequence: Long,
    val queuedMutations: List<QueuedMutationSnapshot>
)

data class QueuedMutationSnapshot(
    val sequence: Long,
    val mutationId: String,
    val draftRevision: Long,
    val payloadJson: String,
    val state: String,
    val notBeforeMillis: Long
)
```

Với production chứa dữ liệu riêng tư, test chỉ sử dụng **fixture giả** và không gửi raw `body`/`payloadJson` lên log/CI. Nếu cần thu thập telemetry, dùng hash/length; **không coi hash là thay thế tuyệt đối cho so sánh nội dung trong test cô lập**.

### 15.2. Đọc snapshot từ Room

```kotlin
suspend fun readPersistedSnapshot(
    db: NotesDatabase,
    accountId: String,
    noteId: String
): PersistedNoteSnapshot {
    val draft = db.drafts().find(
        accountId, noteId
    )

    val cursor = db.cursors().find(
        accountId, noteId
    )

    val queue = db.outbox()
        .listForAccount(accountId)
        .filter { it.noteId == noteId }

    return PersistedNoteSnapshot(
        accountId = accountId,
        noteId = noteId,
        draftRevision = draft?.draftRevision,
        lastQueuedRevision =
            draft?.lastQueuedRevision,
        lastAckedRevision =
            draft?.lastAckedRevision,
        title = draft?.title,
        body = draft?.body,
        lastAllocatedSequence =
            cursor?.lastAllocatedSequence ?: 0L,
        lastAckedSequence =
            cursor?.lastAckedSequence ?: 0L,
        queuedMutations = queue.map {
            QueuedMutationSnapshot(
                sequence = it.sequence,
                mutationId = it.mutationId,
                draftRevision = it.draftRevision,
                payloadJson = it.payloadJson,
                state = it.state,
                notBeforeMillis =
                    it.notBeforeMillis
            )
        }
    )
}
```

Trong một test **persistence-only** khi không cho Worker chạy, có thể so sánh nguyên DTO trước/sau reopen. Trong test có Worker, chỉ so sánh các bất biến tương ứng: payload/ID/owner/sequence của mutation chưa ACK không đổi; state có thể chuyển đúng quy tắc.

### 15.3. Snapshot giữa nhiều câu query

Ở ví dụ trên, `DraftDao.find`, `QueueCursorDao.find`, `OutboxDao.listForAccount` là **ba query riêng**. Nếu worker được phép chạy đồng thời, một snapshot có thể bắt trúng các thời điểm khác nhau và không nhất quán.

Đối với snapshot so sánh chặt chẽ, bọc đọc trong transaction:

```kotlin
suspend fun readAtomicSnapshot(
    db: NotesDatabase,
    accountId: String,
    noteId: String
): PersistedNoteSnapshot =
    db.withTransaction {
        readPersistedSnapshot(
            db, accountId, noteId
        )
    }
```

`withTransaction` cung cấp một transaction Room nhất quán cho các query thuộc cùng database. Nó **không** đóng băng server remote hoặc scheduler bên ngoài database. Muốn so sánh snapshot trước/sau không bị biến đổi ngoài dự kiến, test harness phải kiểm soát worker/backend.

## 16. Định nghĩa rõ các điều được phép mất

Trong test process death, không phải mọi thứ biến mất đều là bug.

| Thứ | Trước khi kill | Kỳ vọng |
| --- | --- | --- |
| Ký tự mới gõ chưa commit | Chỉ `TextField`/RAM | Có thể mất; UI không được báo bền |
| Draft đã commit | Room row | **Phải còn** |
| Mutation đã enqueue/commit | Room row | **Phải còn** cho tới ACK/cancel có căn cứ |
| WorkRequest chưa enqueue | Chưa có bằng chứng scheduling | Không thể yêu cầu nó tồn tại; cần recovery từ Room |
| WorkRequest đã enqueue | WorkManager lưu request | Có cơ chế reschedule, không bảo đảm chạy ngay |
| Mutation IN_FLIGHT | HTTP có thể đã gửi | Row/trạng thái phục hồi còn, không ACK giả |
| Kết quả callback RAM chưa commit | Chỉ RAM | Có thể mất; đối soát với server |
| ACK/cursor đã commit | Room | **Phải còn** |
| `ViewModel` current | RAM | Bị tạo lại |
| `rememberSaveable` | Saved state theo task | Khôi phục có điều kiện |
| File private đã ghi hoàn tất | Storage app | **Phải còn** nếu không có cơ chế xóa dữ liệu |
| Token in-memory | Session memory | Phải xử lý reauth/credential source hợp lệ |
| Session generation cũ | RAM-only nếu thiết kế vậy | Không được dùng để xác định account sau restart |

**Một test yêu cầu “mọi ký tự trong TextField sống qua kill ngay lập tức” phải chỉ ra rằng app đã có commit guarantee trước khi kill.** Nếu không, đó là một kỳ vọng chưa được thiết kế chứ không phải lỗi Room.

## 17. Unit test và instrumentation test không cùng trả lời một câu hỏi

| Cấp kiểm thử | Môi trường | Chứng minh được | Không chứng minh |
| --- | --- | --- | --- |
| Kotlin/JVM unit | Fake clock/store/transport | Thứ tự policy, retries/ACK, state transitions | SQLite trên Android hoặc process death thật |
| Room in-memory | Instrumentation/driver phù hợp | SQL, mapping, transaction, khóa ghép | Bền sau process chết |
| Room file-backed reopen | Instrumentation và file test | Data đã commit còn sau DB close/reopen | Hệ thống thật có kill process hay không |
| Two-phase process kill | App + harness ngoài process | Khả năng khôi phục bằng process mới | Mọi race mạng/OS/OEM |
| WorkManager test driver | Test runner/WorkerFactory | Constraints/work behavior giả lập | Thời điểm JobScheduler thật chạy |
| MockWebServer | Local HTTP | Header/idempotency/mapping lỗi | Internet/server thật và Android quotas |
| Device system tests | Emulator/thiết bị thật | Lifecycle, background/job scheduling thực tế | Bao phủ mọi OEM/điều kiện |

**Không** gọi Room in-memory test là “đã kiểm tra process death”. Nó biến mất khi đóng connection; chỉ chứng minh transaction/query khi database còn tồn tại.

## 18. Room file-backed reopen: bài test nền tảng

### 18.1. Dùng database test riêng, không đụng database production

Một test AndroidJUnit4 tạo database tên riêng, ghi dữ liệu, đóng, mở **instance khác** và so sánh DTO. Thao tác này có thể chạy trong **cùng process** nhưng vẫn kiểm tra SQLite persistence thay vì cache JVM.

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class DraftOutboxFileBackedTest {

    @Test
    fun committedDraftAndQueueRemainAfterReopen() =
        runTest {
            val context =
                ApplicationProvider
                    .getApplicationContext<Context>()

            val name =
                "test-note-" + UUID.randomUUID() +
                    ".db"

            fun open(): NotesDatabase =
                Room.databaseBuilder(
                    context,
                    NotesDatabase::class.java,
                    name
                ).build()

            var db = open()

            try {
                val clock = object : TimeSource {
                    override fun nowMillis() = 10_000L
                }
                val writer = DraftWriter(db, clock)

                writer.persistDraft(
                    accountId = "A",
                    noteId = "N01",
                    title = "Ghi chú",
                    body = "Bản A v1"
                )

                val queue = EnqueueDraftUseCase(
                    db = db,
                    nextId = { "a-101" }
                )
                assertEquals(
                    "a-101",
                    queue.queueCurrentDraft("A", "N01")
                )

                val before = readAtomicSnapshot(
                    db,
                    "A",
                    "N01"
                )
                assertEquals(1L, before.draftRevision)
                assertEquals(1, before.queuedMutations.size)

                db.close()
                db = open()

                val after = readAtomicSnapshot(
                    db,
                    "A",
                    "N01"
                )
                assertEquals(before, after)

                assertEquals("Bản A v1", after.body)
                assertEquals(
                    "a-101",
                    after.queuedMutations.single()
                        .mutationId
                )
            } finally {
                db.close()
                context.deleteDatabase(name)
            }
        }
}
```

**Tại sao có ích?** Nó kiểm tra **đã commit thì dữ liệu còn sau khi connection/database instance được tạo lại**. Nhưng test này không giết process Android: đó là một bước riêng. Với SQLite WAL, Room/SQLite tự xử lý các file journal; **không** tự xóa file `-wal`/`-shm` bên ngoài quy trình lifecycle nếu không hiểu rủi ro dữ liệu.

### 18.2. Kiểm tra database đã trống trước test

Tên DB ngẫu nhiên giúp giảm trùng với lần chạy khác, nhưng không thay fixture cleanup. Nếu test bị kill giữa chừng, file test có thể còn; CI nên dùng môi trường app test riêng hoặc quy trình dọn test DB an toàn **chỉ trong package test**. Không đặt `deleteDatabase("notes.db")` của người dùng thật trong test hạ tầng chạy ở production variant.

## 19. Test rollback: transaction không được commit nửa chừng

Một quá trình có thể chết ngay khi enqueue. Ta không thể đảm bảo kill xảy ra đúng câu SQL mong muốn bằng sleep, nhưng có thể **inject lỗi trong transaction** để kiểm tra tính nguyên tử.

### 19.1. Lỗi sau ghi draft, trước ghi cursor/outbox

```kotlin
import androidx.room.withTransaction
import org.junit.Assert.assertNull
import org.junit.Assert.assertEquals

class InjectedCrashForTest : RuntimeException()

suspend fun simulateFailureDuringTransaction(
    db: NotesDatabase
) {
    db.withTransaction {
        db.drafts().upsert(
            DraftEntity(
                accountId = "A",
                noteId = "N01",
                title = "Nháp sẽ rollback",
                body = "Không được commit",
                draftRevision = 1L,
                lastQueuedRevision = 0L,
                lastAckedRevision = 0L,
                updatedAtMillis = 10_000L
            )
        )

        throw InjectedCrashForTest()
    }
}
```

Test:

```kotlin
@Test
fun failedTransactionDoesNotPersistDraft() =
    runTest {
        val db = Room.inMemoryDatabaseBuilder(
            ApplicationProvider
                .getApplicationContext(),
            NotesDatabase::class.java
        ).build()

        try {
            try {
                simulateFailureDuringTransaction(db)
                error("Test phải ném lỗi")
            } catch (_: InjectedCrashForTest) {
                // Đúng lỗi test đã cài.
            }

            assertNull(
                db.drafts().find("A", "N01")
            )
            assertEquals(
                0,
                db.outbox().countForAccount("A")
            )
        } finally {
            db.close()
        }
    }
```

**Giới hạn:** Exception injection chứng minh Room transaction rollback trong điều kiện test, **không** thay thế thử kill process đúng giữa I/O và kiểm chứng filesystem recovery. Để kiểm tra crash vào nhiều điểm khác nhau, cần fault-injection hooks trong build test hoặc harness có checkpoint; không đưa “kill random thread” vào production.

### 19.2. Đừng làm hai commit rồi giả đó là một transaction

```kotlin
// PHẢN VÍ DỤ: draft và queue commit riêng.
// drafts.upsert(newDraft)
// outbox.insert(newMutation)
// cursors.upsert(newCursor)

// Kill giữa các dòng có thể tạo state nửa vời.
```

`db.withTransaction` giúp đảm bảo hoặc tất cả cập nhật thuộc transaction được commit, hoặc rollback. Khi kết hợp với WorkManager và server, **không** có transaction xuyên cả các hệ thống — cần recovery như phần 6.

## 20. Kiểm tra không nhân đôi mutation khi nhấn Lưu nhiều lần

Sau process recreation, có thể user không nhớ lần trước đã bấm Lưu. Nếu UI tự enqueue lại cùng bản nháp mà tạo ID mới, server có thể nhận hai side effects.

### 20.1. Tính idempotent theo revision

`queueCurrentDraft` dùng:

```kotlin
if (
    draft.draftRevision <= draft.lastQueuedRevision
) {
    return@withTransaction null
}
```

Nên test:

1. Tạo draft A:N01 rev1.
2. Enqueue một lần: `a-101`.
3. Enqueue lại khi chưa sửa: nhận `null`, queue vẫn có đúng một row.
4. Sửa draft thành rev2.
5. Enqueue: tạo `a-102 seq2`.
6. Reopen DB; queue vẫn đúng hai row với payload khác nhau.
7. Khác account B:N01 không bị ảnh hưởng.

### 20.2. Một instrumentation test

```kotlin
@Test
fun repeatedSaveOfSameRevisionDoesNotDuplicate() =
    runTest {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context, NotesDatabase::class.java
        ).build()

        try {
            val writer = DraftWriter(
                db,
                object : TimeSource {
                    override fun nowMillis() = 1_000L
                }
            )
            writer.persistDraft(
                "A", "N01", "Tiêu đề", "Bản 1"
            )

            var ids = 0
            val queue = EnqueueDraftUseCase(
                db = db,
                nextId = {
                    ids++
                    "a-10" + ids
                }
            )

            assertEquals(
                "a-101",
                queue.queueCurrentDraft("A", "N01")
            )
            assertNull(
                queue.queueCurrentDraft("A", "N01")
            )
            assertEquals(
                1,
                db.outbox().countForAccount("A")
            )

            writer.persistDraft(
                "A", "N01", "Tiêu đề", "Bản 2"
            )
            assertEquals(
                "a-102",
                queue.queueCurrentDraft("A", "N01")
            )
            assertEquals(
                2,
                db.outbox().countForAccount("A")
            )
        } finally {
            db.close()
        }
    }
```

### 20.3. Điểm phân biệt quan trọng

Test `queueCurrentDraft` hai lần trên **cùng revision** không tạo duplicate. Nhưng nếu nút Lưu đồng thời **gọi `persistDraft` hai lần** với nội dung không đổi, implementation trên vẫn tăng revision, nên có thể tạo hai mutation cho hai revision mới dù body giống nhau. Nếu UX cần idempotent theo **nội dung/ý định user** xuyên nhiều callback, phải thiết kế request key hoặc so sánh snapshot/canonical hash; không tuyên bố mọi double-click đã được xử lý chỉ vì `queueCurrentDraft` có guard theo revision.

## 21. Claim mutation: giữ dấu vết trước khi gửi HTTP

Sau khi WorkManager thức dậy, Worker không nên tự gọi HTTP rồi mới đánh dấu row đang gửi. Trước tiên cần **claim bền vững**, sau đó gửi HTTP **ngoài transaction**.

### 21.1. Claim trong Room transaction

```kotlin
data class ClaimedOutbox(
    val row: OutboxEntity,
    val leaseId: String
)

suspend fun claimNextOutbox(
    db: NotesDatabase,
    accountId: String,
    nowMillis: Long,
    newLeaseId: () -> String
): ClaimedOutbox? =
    db.withTransaction {
        val candidate = db.outbox().nextEligible(
            accountId,
            nowMillis
        ) ?: return@withTransaction null

        val lease = newLeaseId()
        val updated = db.outbox().tryClaim(
            accountId = candidate.accountId,
            noteId = candidate.noteId,
            sequence = candidate.sequence,
            leaseId = lease,
            leaseUntilMillis =
                nowMillis + 60_000L,
            nowMillis = nowMillis
        )

        if (updated == 1) {
            ClaimedOutbox(candidate, lease)
        } else {
            null
        }
    }
```

**Ý nghĩa:** Chỉ một claim hợp lệ lấy row `PENDING` trong thời điểm đã đến hạn. Tuy nhiên, lease 60 giây chỉ là ví dụ; timeout/cancel và hệ thống dừng Worker có thể khiến một remote side effect đã xảy ra dù Room chưa ACK.

### 21.2. Vì sao cần lưu IN_FLIGHT bền?

```text
Room: PENDING
   |
   +-- claim -> IN_FLIGHT, leaseId=L1 -> COMMIT
   |
   +-- HTTP request đã gửi (không trong Room tx)
   |
   +-- process chết
   |
   +-- Room sau restart vẫn IN_FLIGHT/L1
         -> Recovery có thể nhận biết
            request từng được bắt đầu.
```

Nếu app giữ `inFlight=true` chỉ trong RAM, sau restart mất dấu vết và có thể replay request không idempotent như lần đầu.

## 22. ACK: thay đổi cursor, draft và outbox atomically

Server có thể trả ACK cho `a-101` khi user đã sửa A:N01 rev2. ACK của rev1 chỉ xác nhận **rev1**, không được ghi đè bản nháp mới nhất.

### 22.1. AckResult có bằng chứng mutation

```kotlin
data class RemoteMutationAck(
    val accountId: String,
    val noteId: String,
    val mutationId: String
)
```

Transport production phải xác minh response qua kết nối đúng server/account/session; không tin các trường này nếu chúng đến từ một nguồn chưa được xác thực.

### 22.2. Commit ACK vào Room

```kotlin
suspend fun commitAck(
    db: NotesDatabase,
    claimed: ClaimedOutbox,
    ack: RemoteMutationAck
): Boolean = db.withTransaction {
    val row = claimed.row
    val current = db.outbox().find(
        row.accountId,
        row.noteId,
        row.sequence
    ) ?: return@withTransaction false

    val cursor = db.cursors().find(
        row.accountId,
        row.noteId
    ) ?: return@withTransaction false

    val valid =
        current.state == "IN_FLIGHT" &&
        current.leaseId == claimed.leaseId &&
        current.mutationId == row.mutationId &&
        ack.accountId == row.accountId &&
        ack.noteId == row.noteId &&
        ack.mutationId == row.mutationId &&
        cursor.lastAckedSequence + 1L ==
            row.sequence

    if (!valid) {
        return@withTransaction false
    }

    db.cursors().upsert(
        cursor.copy(
            lastAckedSequence = row.sequence
        )
    )

    db.drafts().advanceAckedRevision(
        row.accountId,
        row.noteId,
        row.draftRevision
    )

    check(
        db.outbox().deleteAckedClaim(
            accountId = row.accountId,
            noteId = row.noteId,
            sequence = row.sequence,
            mutationId = row.mutationId,
            leaseId = claimed.leaseId
        ) == 1
    )

    true
}
```

Đây là ranh giới **local ACK transaction**. Nếu process chết trước commit, transaction rollback và row vẫn cần đối soát. Nếu commit xong, cursor và trạng thái draft sẽ khớp, mutation row đã được xóa atomically.

### 22.3. Không đánh dấu draft rev2 đã synced do ACK rev1

```text
Trước ACK:
  draftRevision = 2, lastQueuedRevision = 2,
  lastAckedRevision = 0
  outbox seq1(rev1, IN_FLIGHT)
  outbox seq2(rev2, PENDING)

Sau ACK seq1:
  draftRevision = 2
  lastQueuedRevision = 2
  lastAckedRevision = 1
  outbox seq1 đã xóa
  outbox seq2 vẫn PENDING

UI:
  "Còn thay đổi chưa đồng bộ"
  KHÔNG hiển thị "Đã đồng bộ hết".
```

Test cần assert cả **body rev2** và **cursor acked seq1**. Chỉ kiểm tra outbox count giảm từ 2 xuống 1 không đủ để bắt lỗi overwrite draft.

## 23. Test ACK cũ không đè bản nháp mới

### 23.1. Dựng fixture rev1 và rev2

```kotlin
@Test
fun ackOldRevisionKeepsLatestDraft() = runTest {
    val context =
        ApplicationProvider
            .getApplicationContext<Context>()
    val db = Room.inMemoryDatabaseBuilder(
        context, NotesDatabase::class.java
    ).build()

    try {
        val writer = DraftWriter(
            db,
            object : TimeSource {
                override fun nowMillis() = 1_000L
            }
        )
        var id = 100
        val enqueue = EnqueueDraftUseCase(
            db,
            nextId = {
                id++
                "a-" + id
            }
        )

        writer.persistDraft(
            "A", "N01", "Title", "A-v1"
        )
        enqueue.queueCurrentDraft("A", "N01")

        writer.persistDraft(
            "A", "N01", "Title", "A-v2"
        )
        enqueue.queueCurrentDraft("A", "N01")

        val claimed = claimNextOutbox(
            db = db,
            accountId = "A",
            nowMillis = 2_000L,
            newLeaseId = { "lease-1" }
        )!!
        assertEquals(1L, claimed.row.sequence)

        assertTrue(
            commitAck(
                db, claimed,
                RemoteMutationAck(
                    accountId = "A",
                    noteId = "N01",
                    mutationId = "a-101"
                )
            )
        )

        val after = readAtomicSnapshot(
            db, "A", "N01"
        )
        assertEquals("A-v2", after.body)
        assertEquals(2L, after.draftRevision)
        assertEquals(1L, after.lastAckedRevision)
        assertEquals(1L, after.lastAckedSequence)
        assertEquals(
            listOf("a-102"),
            after.queuedMutations.map {
                it.mutationId
            }
        )
    } finally {
        db.close()
    }
}
```

**Kết quả:** Response cũ chỉ cập nhật progress của revision đã ACK, không thay body mới. Với quy trình đồng bộ có server revision/conflict, cần kiểm tra thêm response update không ghi đè local với một snapshot đã lỗi thời.

### 23.2. ACK sai lease phải thất bại

Nếu Worker A gửi xong nhưng lease L1 đã bị thay bằng lease L2 do recovery, response của L1 không được xóa mutation L2 khi không có cơ chế reconcile xác minh. `commitAck` so khớp `leaseId` và `mutationId`. Cần test callback cũ và mới đến đảo thứ tự.

## 24. Test cùng noteId ở hai tài khoản khác nhau

Trường hợp đa tài khoản phải xuất hiện trong **mọi lớp** test dữ liệu:

```text
A:N01 draft "A-v1", queue a-101 seq1
B:N01 draft "B-v1", queue b-201 seq1

System kill -> app restart.

Expected:
  A:N01 vẫn "A-v1", a-101 còn khi chưa ACK
  B:N01 vẫn "B-v1", b-201 còn khi chưa ACK
  Không có row bị ghép/sửa/xóa chỉ theo noteId=N01.
```

Một test SQL phải dùng DAO thật, không chỉ in-memory fake. Các cặp `(accountId,noteId)` nên là primary key ở draft và cursor; outbox thêm `sequence`. Nếu user chuyển sang B, Worker A **không được dùng token B** chỉ vì đó là active account mới. Nếu không còn credential của A, giữ mutation A là `NEEDS_AUTH`/blocked theo policy.

## 25. Test lỗi khi process chết sau enqueue nhưng trước schedule

Trong thiết kế:

```kotlin
suspend fun saveAndSchedule(
    writer: DraftWriter,
    enqueue: EnqueueDraftUseCase,
    scheduler: SyncScheduler,
    accountId: String,
    noteId: String,
    title: String,
    body: String
) {
    writer.persistDraft(
        accountId, noteId, title, body
    )
    val mutationId = enqueue.queueCurrentDraft(
        accountId, noteId
    )
    if (mutationId != null) {
        scheduler.requestSync(accountId)
    }
}
```

`SyncScheduler` là một interface nhỏ để test:

```kotlin
fun interface SyncScheduler {
    fun requestSync(accountId: String)
}
```

Có một race không thể loại bỏ bằng `try/catch`:

```text
Room COMMIT -> process death -> WorkManager.enqueue chưa chạy
```

### 25.1. Kiểm thử bằng scheduler giả không gọi thật

```kotlin
class RecordingScheduler : SyncScheduler {
    val requested = mutableListOf<String>()

    override fun requestSync(accountId: String) {
        requested += accountId
    }
}
```

Test có thể inject một scheduler ném `InjectedCrashForTest` ngay trước enqueue. Dữ liệu đã commit **vẫn phải nằm trong Room**. Bài test liveness khác phải chứng minh sau khi mở app lại, một **reconcile path** đọc outbox và yêu cầu schedule.

### 25.2. Reconciliation sau khi app foreground

Một hướng chủ động:

```kotlin
interface PendingSyncAccounts {
    suspend fun listWithPendingOrRecoverableWork():
        List<String>
}

class SyncOnStartupReconciler(
    private val accounts: PendingSyncAccounts,
    private val scheduler: SyncScheduler
) {
    suspend fun reconcile() {
        accounts
            .listWithPendingOrRecoverableWork()
            .forEach { accountId ->
                scheduler.requestSync(accountId)
            }
    }
}
```

Điều này là **khung kiến trúc**; implementation `PendingSyncAccounts` phải đọc Room đúng trạng thái và policy account/credential, không quét token không được phép. Không hứa app sẽ được hệ thống đánh thức khi user đã force-stop nó; khi mở lại thì reconciliation có thể kích hoạt.

### 25.3. Unique Work `KEEP` có race cần test

`enqueueUniqueWork("sync-A", KEEP, request)` giảm trùng work request, nhưng không làm Room insert trở thành event tự động. Nếu Worker cũ gần hoàn tất, yêu cầu mới có thể bị `KEEP` bỏ qua. Cần test tình huống:

```text
Worker cũ query Room: không thấy row ready
User tạo mutation mới và commit Room
enqueueUniqueWork(KEEP) thấy work cũ RUNNING
Work cũ kết thúc
New mutation vẫn PENDING
```

Đảm bảo có đường wake-up/reconcile khác hoặc thiết kế durable scheduling protocol; **không đánh dấu “đã sync”** chỉ vì WorkRequest cũ đã thành công.

## 26. WorkManager không quyết định độ bền bản nháp

Một WorkRequest là scheduler của công việc nền, **không** là chỗ lưu nội dung ghi chú.

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync(accountId: String) {
        val work =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setInputData(
                    workDataOf("accountId" to accountId)
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        workManager.enqueueUniqueWork(
            "note-sync-" + accountId,
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
```

`NotesSyncWorker` là Worker production cần được viết và tiêm dependency theo `WorkerFactory`/Hilt. `InputData` chỉ chứa account routing ID; **không** đưa payload note, access token hoặc URI session tạm thời vào đó.

### 26.1. Khi process chết trong Worker

WorkManager có cơ chế lưu work và reschedule theo hệ thống trong nhiều tình huống, nhưng:

- Không bảo đảm Worker sẽ chạy ngay khi có mạng.
- Coroutine bị cancel/OS stop có thể không chạy cleanup theo ý muốn.
- Room `IN_FLIGHT` vẫn phải có lease recovery.
- Remote request có thể đã commit khi app chưa nhận ACK.
- WorkInfo `SUCCEEDED` mô tả request, không phải trạng thái mọi mutation.

### 26.2. Chạy lại WorkManager không có nghĩa đã xử lý queue đúng

Test phải đọc Room outbox sau Worker và so sánh:

| WorkInfo | Outbox | Kết luận UI |
| --- | --- | --- |
| `SUCCEEDED` | Không còn pending/uncertain và cursor đã ACK | Có thể báo đã sync cho phạm vi đã kiểm chứng |
| `SUCCEEDED` | Có row PENDING chưa đến hạn | “Đã lưu, chờ đồng bộ tiếp” |
| `SUCCEEDED` | Có row UNCERTAIN | “Đang đối soát kết quả” |
| `RETRY`/`ENQUEUED` | Row còn | Chưa ACK; chờ điều kiện |
| `FAILED` | Row còn | Cần xử lý lỗi, không xóa row |
| Không có work mới sau crash window | Row PENDING còn | Reconciler phải đánh thức khi phù hợp |

## 27. Điểm kill giữa HTTP send và ACK: bất định không phải lỗi SQLite

Một request HTTP có thể có bốn chuỗi sự kiện:

```text
A. Client send -> server không nhận -> client bị kill
B. Client send -> server commit -> client bị kill
C. Client send -> server ACK -> local DB chưa commit -> kill
D. Client send -> server ACK -> local DB commit -> kill
```

Sau restart, từ Room `IN_FLIGHT` **không đủ** để phân biệt A, B và C. Tầng network phải có cơ chế:

- **Idempotency key** ổn định và được server thực thi theo đúng account/operation.
- Hoặc endpoint **query mutation status**/server revision có thể đối soát.
- Payload snapshot không thay giữa các lần gửi lại.
- ACK phải chứa/được liên kết với đúng mutation/account/note.
- Nếu server không hỗ trợ retry an toàn, giữ trạng thái cần người dùng/hỗ trợ xử lý thay vì replay mù.

### 27.1. Replay cùng mutation không đồng nghĩa exactly-once từ WorkManager

WorkManager có thể chạy cùng request theo một số điều kiện retry/reschedule. **Exactly-once side effect** là vấn đề giao thức backend và idempotency/reconciliation. Không thay `mutationId` ở mỗi lượt retry, không coi `Result.retry()` tự ngăn server tạo hai bản ghi.

### 27.2. Timeout và CancellationException

Nếu process chết hoặc Worker bị cancel, một `CancellationException` có thể cắt coroutine, nhưng không “rút lại” một HTTP request đã tới server. Để row đang `IN_FLIGHT`, sau đó recovery/đối soát khi app có cơ hội hoạt động. Không bắt `CancellationException` rồi tự xóa outbox hoặc trả kết quả ACK giả.

## 28. Recovery lease sau process restart

Giả sử `a-101`:

```text
state=IN_FLIGHT
leaseId="lease-a-1"
leaseUntilMillis=70_000
process killed at t=20_000
app restarted at t=90_000
```

Lease đã hết, nhưng **server outcome chưa rõ**. Việc chuyển `IN_FLIGHT → PENDING` mà không kiểm tra sẽ tạo replay không an toàn nếu mutation không có idempotency contract.

### 28.1. Đưa lease hết hạn vào trạng thái có thể đối soát

Bổ sung DAO:

```kotlin
@Query(
    """
    UPDATE note_outbox
    SET state='UNCERTAIN',
        leaseId=NULL,
        leaseUntilMillis=0
    WHERE accountId=:accountId
      AND state='IN_FLIGHT'
      AND leaseUntilMillis<=:nowMillis
    """
)
suspend fun quarantineExpiredLeases(
    accountId: String,
    nowMillis: Long
): Int
```

Đây là **phương thức cần thêm vào `OutboxDao`**; ví dụ tách riêng để dễ đọc. Sau đó một reconciler có thể kiểm tra server bằng `mutationId`, hoặc replay **cùng ID/payload** nếu server đã bảo đảm idempotency trong phạm vi/thời hạn hợp lệ.

### 28.2. Test sau restart không được bỏ quên UNCERTAIN

```text
Before:
  A:N01 seq1 a-101 IN_FLIGHT lease expired
After restart, after recovery:
  A:N01 seq1 a-101 UNCERTAIN
  cursor.acked = 0
  draft.lastAckedRevision = 0
  A:N01 seq2 PENDING không eligible
```

Nếu server ACK được xác minh sau đó, cập nhật cursor và xóa row trong transaction đúng. Không dùng `state=UNCERTAIN` để báo “đã đồng bộ” hoặc “có thể gửi seq2 ngay”.

## 29. UI Compose và ViewModel sau khi process được tạo lại

Một lỗi dễ bỏ sót: Room đúng nhưng màn editor sau restart lại hiển thị **một StateFlow cũ** hoặc một saved text buffer cũ che nội dung đã commit.

### 29.1. ViewModel khởi tạo từ khóa, không từ singleton RAM

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class EditorUiState(
    val isLoading: Boolean,
    val title: String,
    val body: String,
    val draftRevision: Long,
    val lastQueuedRevision: Long,
    val lastAckedRevision: Long
)

class DraftEditorViewModel(
    savedStateHandle: SavedStateHandle,
    private val accountId: String,
    private val drafts: DraftDao
) : ViewModel() {

    private val noteId: String =
        checkNotNull(
            savedStateHandle["noteId"]
        )

    val uiState: StateFlow<EditorUiState> =
        drafts.observe(accountId, noteId)
            .map { row ->
                if (row == null) {
                    EditorUiState(
                        isLoading = false,
                        title = "",
                        body = "",
                        draftRevision = 0L,
                        lastQueuedRevision = 0L,
                        lastAckedRevision = 0L
                    )
                } else {
                    EditorUiState(
                        isLoading = false,
                        title = row.title,
                        body = row.body,
                        draftRevision =
                            row.draftRevision,
                        lastQueuedRevision =
                            row.lastQueuedRevision,
                        lastAckedRevision =
                            row.lastAckedRevision
                    )
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000L
                ),
                initialValue = EditorUiState(
                    isLoading = true,
                    title = "",
                    body = "",
                    draftRevision = 0L,
                    lastQueuedRevision = 0L,
                    lastAckedRevision = 0L
                )
            )
}
```

Đây là **mẫu luồng đọc lại Room**, chưa xử lý buffer đang nhập có thể chưa commit. Trong editor thật cần phối hợp:

- `TextField` buffer trong UI.
- Chỉ hiển thị “Đã lưu bản nháp” khi `DraftWriter.persistDraft` commit xong.
- Không tự ghi text saved-state cũ vào Room khi ViewModel mới mở, đặc biệt khi Room đã có revision mới hơn.
- Khi route/account thay đổi, dùng `flatMapLatest` hoặc tạo ViewModel scope theo đúng account/note, tránh emit A dưới B.
- Không dùng `stateIn(WhileSubscribed)` rồi kết luận datasource rỗng chỉ vì test không có collector.

### 29.2. Compose render theo dữ liệu đã đọc

```kotlin
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun DraftStatusContent(
    state: EditorUiState
) {
    when {
        state.isLoading ->
            CircularProgressIndicator()

        state.draftRevision == 0L ->
            Text("Chưa có bản nháp lưu trên thiết bị")

        state.draftRevision >
            state.lastQueuedRevision ->
            Text("Bản nháp đã lưu, chưa xếp hàng")

        state.draftRevision >
            state.lastAckedRevision ->
            Text("Đã lưu trên thiết bị, chờ đồng bộ")

        else ->
            Text("Bản đã lưu được máy chủ xác nhận")
    }
}
```

**Khi còn `UNCERTAIN`**, UI nên có state/query outbox riêng để ưu tiên thông báo **“Đang kiểm tra kết quả đồng bộ”** thay vì chỉ nhìn `draftRevision/lastAckedRevision`. Đây là Composable đơn giản hóa **trạng thái draft**, không phải một nguồn sự thật đầy đủ của mọi lỗi sync.

### 29.3. Không để `rememberSaveable` che Room đã có bản mới

Ví dụ user quay lại task stack và TextField tự khôi phục text cũ v1 từ saved state, trong khi Room đã commit v2 ở background. Một implementation thực tế cần **quy tắc hợp nhất** theo revision/generation: nếu text trong buffer chưa commit, hiển thị rõ trạng thái và tránh ghi đè Room v2; nếu buffer đã commit, render Room v2. Không tự phát lại `onValueChange` với text saved state cũ khi màn được tạo lại.

## 30. Tại sao “Don't keep activities” không đủ?

Bật Developer options → **Don't keep activities** thường làm Activity bị hủy khi không còn foreground. Nó rất hữu ích để kiểm tra:

- `rememberSaveable`/`SavedStateHandle`;
- UI recreation;
- Navigation/route state;
- ViewModel scope và loading state;
- Compose state restoration.

Nhưng process và singleton/Room connection **có thể vẫn tồn tại**. Vì vậy test có thể PASS dù app đang vô tình giữ queue trong một `object SingletonQueue` ở RAM. Muốn chứng minh process death, cần **xác nhận PID cũ không còn** và đọc lại dữ liệu từ process mới.


## 31. Kiểm thử process death thật theo mô hình hai pha

Không nên viết một bài test instrumentation duy nhất:

```kotlin
@Test
fun testProcessDeath() {
    // adb shell kill process của app đang chứa
    // chính InstrumentationTestRunner.
    // Test runner có thể chết theo và không assert được.
}
```

Thay vào đó, một **orchestrator ở ngoài process đang bị kill** quản lý hai pha:

1. **Pha 1 — Prepare:** Khởi động app debug/test; dùng màn test có kiểm soát hoặc Android instrumentation **không bị kill trong pha này** để ghi dữ liệu fixture vào Room; đợi commit; xuất snapshot/checkpoint ra harness ngoài app.
2. **Ranh giới kill:** Đưa app xuống background, ghi lại PID; dùng công cụ hệ thống yêu cầu kill; xác minh PID cũ biến mất và process không còn tồn tại.
3. **Pha 2 — Verify:** Khởi động app thành **process mới**, đợi Room mở lại; kiểm tra draft/outbox/cursor bằng DAO mới; đối chiếu với snapshot ban đầu; chỉ cho Worker chạy sau khi trạng thái persistence đã được xác minh (hoặc khai rõ nếu test đang kiểm tra recovery).

Điều quan trọng là **harness tồn tại bên ngoài app process**, không phải một coroutine hoặc singleton trong ứng dụng đang bị kill.

### 31.1. Một sơ đồ test harness

```mermaid
sequenceDiagram
    participant CI as External test harness
    participant A as App process P_old
    participant DB as Room on disk
    participant OS as Android OS
    participant N as App process P_new

    CI->>A: Seed fixture A:N01, B:N01
    A->>DB: Commit draft + outbox + cursor
    DB-->>A: Transaction completed
    A-->>CI: Durable checkpoint + expected snapshot
    CI->>OS: Send app to background
    CI->>OS: Request kill background process
    OS-->>CI: PID old gone (verified)
    CI->>N: Relaunch app
    N->>DB: Open new Room instance
    DB-->>N: Persisted draft + outbox + cursor
    N-->>CI: Actual snapshot
    CI->>CI: Compare invariants + verify account scope
```

Trong test nguyên trạng (*persistence-only*), không cho worker/network tự chuyển queue giữa lúc chụp snapshot. Có thể dùng build debug/instrumentation inject fake transport dừng trước khi gửi hoặc chế độ test disable scheduling; **không** thay đổi logic production để giả ACK.

### 31.2. Cách tổ chức một harness

| Thành phần | Nơi sống | Vai trò |
| --- | --- | --- |
| Test orchestrator | Host CI/ADB script hoặc test service bên ngoài app process | Gọi các pha, giữ expected snapshot, kiểm tra PID |
| Debug-only fixture endpoint | App debug/test variant, không nằm release | Seed dữ liệu đúng tài khoản, chụp snapshot sau commit |
| Application process | Có thể bị kill | Chứa ViewModel, Room, Worker |
| Disk | App-private Room | Chứa draft/outbox bền |
| Fake backend/MockWebServer | Host/test fixture độc lập | Giữ response/ACK, tránh race ngoài ý muốn |
| Verifier | Host test hoặc process mới | Đọc snapshot sau cold start |

**An toàn:** Không xuất exported debug ContentProvider hoặc endpoint seed/đọc dữ liệu người dùng vào bản release. Trong CI, dùng app/test package cô lập và các fixture không chứa dữ liệu thật.

## 32. ADB để kiểm tra process death, không nhầm loại tác động

Những lệnh sau là **hướng dẫn thực hành**, chưa được chạy lên máy trong công việc viết bài này. Thay `com.example.notes` và tên Activity bằng package/component của ứng dụng test. Với Windows PowerShell và bash, cú pháp điều phối/parse có thể khác.

### 32.1. Xác định package, thiết bị và process

```bash
adb devices
adb shell getprop ro.build.version.sdk

# Chạy khi app đang mở:
adb shell pidof com.example.notes
```

Nếu có PID, ghi nó là `PID_OLD`. Một số app có **nhiều process** (`:remote`, multiprocess WorkManager); phải xác định tiến trình nào sở hữu Room/Worker cần kiểm tra, không chỉ nhìn process chính.

### 32.2. Đưa app về background bằng Home

```bash
adb shell input keyevent KEYCODE_HOME
```

Để hệ thống có thể kết thúc background process, app phải thực sự ở điều kiện tương ứng: không có foreground service/Activity visible buộc giữ foreground. Dùng `adb shell dumpsys activity processes` hoặc công cụ tương đương khi cần kiểm tra trạng thái.

### 32.3. Yêu cầu kill background process

Android Developers có ví dụ:

```bash
adb shell am kill com.example.notes
```

**Không lấy exit code 0 làm bằng chứng đã kill.** `am kill` chỉ yêu cầu hệ thống kết thúc background processes; nếu app vẫn foreground hoặc không thuộc điều kiện, có thể không xảy ra. Sau lệnh phải kiểm tra:

```bash
adb shell pidof com.example.notes
```

Nếu PID cũ **vẫn tồn tại**, test không được tự báo PASS cho process death. Nếu PID mới đã xuất hiện do service auto-start, cần ghi lại timing và xác minh có một lượt process creation mới thực sự.

### 32.4. Mở lại app và xác minh process mới

```bash
adb shell monkey -p com.example.notes -c android.intent.category.LAUNCHER 1
adb shell pidof com.example.notes
```

Lệnh `monkey` là ví dụ khởi động từ launcher; có thể thay bằng `adb shell am start -n <package>/<activity>` khi biết component thật. Sau relaunch, **không** so sánh biến RAM cũ; gọi verifier đọc Room/DAO mới.

### 32.5. `force-stop` là một test riêng

```bash
adb shell am force-stop com.example.notes
```

`force-stop` có thể đưa package vào stopped state; nhiều broadcast/jobs sẽ không đánh thức app như bình thường cho đến khi người dùng mở lại. Tuy nhiên, **Room/private files thường vẫn còn**. Khi test force-stop cần:

1. Xác minh dữ liệu Room sau người dùng chủ động relaunch.
2. Không yêu cầu WorkManager tự thực thi trong stopped state.
3. Sau relaunch, kiểm tra reconciliation/rescheduling nếu sản phẩm dựa vào nó.
4. Ghi rõ ca này là **force-stop**, không dùng kết quả làm bằng chứng của *system-initiated memory reclaim*.

### 32.6. Không dùng những lệnh này để test durability

```bash
# CẢNH BÁO: xóa dữ liệu app, không phải process kill.
adb shell pm clear com.example.notes
```

Sau `pm clear`, Room bị xóa do chính lệnh test; “không còn draft/outbox” **không** là bug process-death recovery. Tương tự, uninstall test app thường làm dữ liệu ứng dụng bị xóa. Chỉ dùng khi **thử xóa dữ liệu và reinstall**, không phải so sánh dữ liệu đã commit sau kill.

### 32.7. Crash và kill -9

Có thể có test fault-injection thực sự làm process crash hoặc gửi tín hiệu kill, nhưng quyền shell/OEM, foreground state và thiết lập process có thể khác. Nếu dùng `kill -9 <PID>` trên emulator test kiểm soát, phải bảo đảm đúng UID/PID, tránh kill nhầm system process, và xác minh process mới; không viết script generic chạy trên thiết bị cá nhân. Trong bài này, `am kill` cho background cùng các test transaction injection đã bao phủ cách tiếp cận chính; crash injection là lớp mở rộng khi cần.

## 33. Kiểm thử force-stop khác system-initiated kill ra sao?

| Thuộc tính | System/background `am kill` thành công | `am force-stop` |
| --- | --- | --- |
| Mục tiêu | Mô phỏng process bị hệ thống kết thúc | Mô phỏng người dùng/OS đưa package vào stopped state |
| RAM/ViewModel | Mất | Mất |
| Room/private files | Còn nếu đã commit | Còn nếu không xóa app data |
| Saved-state/task restoration | Có thể khôi phục nếu task saved state hợp lệ | Không được hứa khôi phục |
| WorkManager được chạy lại | Theo hệ thống/constraints sau khi có thể | Bị giới hạn khi package stopped; cần app được mở lại |
| Có thể kiểm tra queue durability | Có | Có, sau khi relaunch |
| Chứng minh logic cùng một loại process death? | Không, đây là ca riêng | Không, đây là ca riêng |

**Một bài test có thể PASS với force-stop nhưng vẫn FAIL ở process death do lifecycle:** nếu code chỉ enqueue lại WorkManager ở Activity launcher, trong tình huống app bị kill khi background và hệ thống wake Worker mà người dùng chưa mở Activity, đường này có thể không hoạt động đúng. Ngược lại, force-stop thay đổi khả năng scheduling mà process kill thông thường không nhất thiết làm như vậy.

## 34. WorkManager và Room: đối chiếu hai nguồn khác nhau

WorkManager quản lý WorkRequests trong storage/scheduler riêng. Room nghiệp vụ chứa `note_drafts` và `note_outbox`. Hai thứ này không cùng một transaction ứng dụng.

### 34.1. Ma trận checkpoint có WorkManager

| Tại kill | Room | WorkManager | Kỳ vọng khi mở lại |
| --- | --- | --- | --- |
| Sau enqueue DB, trước schedule | PENDING tồn tại | Chưa có request mới | Reconciler nhận thấy queue còn |
| Schedule thành công | PENDING tồn tại | ENQUEUED | Không tạo duplicate business mutation |
| Worker bắt đầu | IN_FLIGHT lease tồn tại | RUNNING hoặc được reschedule sau stop | Recovery phù hợp |
| Worker đã gửi, chưa ACK | IN_FLIGHT/UNCERTAIN | RUNNING/STOPPED/ENQUEUED tùy hệ thống | Không ACK giả |
| Local ACK commit | Cursor ACKed, outbox row xóa | Có thể vẫn RUNNING/ENQUEUED tới khi Worker kết thúc | Không tái gửi |
| Worker trả success khi queue deferred | PENDING còn | SUCCEEDED | UI vẫn “Chờ đồng bộ” |

### 34.2. WorkRequest ID không phải mutationId

Một mutation `a-101` có thể được xử lý qua nhiều WorkRequests do lịch lại/retry. WorkRequest ID có thể đổi, nhưng **mutationId phải ổn định** qua các lần gửi lại. Không dùng WorkManager's request ID làm business idempotency key nếu app thay WorkRequest lúc retry.

### 34.3. Worker có thể bị stop do quota/constraints

Trên Android mới, JobScheduler/WorkManager chịu quota, Doze, App Standby và background restrictions. Test nên kiểm tra:

- Không mất mutation khi Worker bị stop hoặc bị cancel;
- Có cách đối soát `IN_FLIGHT/UNCERTAIN`;
- Không báo đã sync vì một WorkRequest không chạy;
- Không cố chạy service/worker vô hạn để “chống” hệ thống kill;
- Không hứa một ETA cố định mà Android không cung cấp.

## 35. Kiểm thử dữ liệu đính kèm và URI hết quyền

Bản nháp có thể chứa ảnh được chọn bằng Photo Picker, tài liệu qua Storage Access Framework hoặc ghi âm lưu trong app-private storage.

### 35.1. Lưu chuỗi `content://` chưa chứng minh có quyền lâu dài

```text
t0 User chọn ảnh URI
t1 App lưu URI string vào Room
t2 App xuống background, grant URI hết hạn
t3 Process bị kill
t4 Worker mở URI để upload
   -> SecurityException/FileNotFoundException
```

Đây là một lỗi quyền/truy cập tệp, **không phải lỗi Room mất draft**. Cần thử độc lập:

- URI được cấp và import vào private file thành công trước kill;
- URI grant chỉ tạm thời, chưa import;
- URI đã được persist đúng contract nếu provider/picker hỗ trợ;
- File private bị user/app xóa, không phải process kill;
- File import đang dang dở lúc kill.

### 35.2. Phương án bền cho attachment

1. Mở URI khi còn quyền.
2. Copy stream sang **private temp file** với size/MIME validation.
3. Khi copy hoàn tất, chuyển/rename thành file app quản lý theo tài khoản.
4. Ghi metadata file + mutation vào Room theo thứ tự và transaction/compensation phù hợp.
5. Worker đọc file private, không tự yêu cầu Photo Picker/camera permission trong background.
6. Nếu process bị kill giữa copy và Room commit, dọn orphan temp file bằng cơ chế kiểm soát, không xóa nhầm file đang được tham chiếu.
7. Khi account A bị xóa và policy yêu cầu, xóa file A đúng owner, không xóa file B chỉ vì cùng noteId.

**Không** có transaction chung giữa filesystem và SQLite chỉ nhờ `withTransaction`. Test cần kiểm tra **cả file và row**, có cleanup bù trừ khi một nửa thao tác đã hoàn tất.

## 36. Migration và nâng phiên bản app trong lúc outbox chưa ACK

Một bản cập nhật Android app có thể tăng schema version khi outbox vẫn đang PENDING. Nếu migration sai hoặc dùng `fallbackToDestructiveMigration()`, mọi test process kill ở phiên bản mới đều vô ích.

### 36.1. Test migration phải giữ điều gì?

- AccountId/noteId/sequence/mutationId.
- Payload snapshot, format/version hoặc khả năng decoder tương thích.
- Cursor `lastAllocatedSequence/lastAckedSequence`.
- State `PENDING/IN_FLIGHT/UNCERTAIN` và retry metadata.
- Draft body/title/revisions.
- Các chỉ mục/khóa ghép giúp A và B độc lập.
- File metadata/URI grant theo retention policy.

### 36.2. MigrationTestHelper

AndroidX Room cung cấp `MigrationTestHelper` để tạo schema cũ và kiểm tra khi migrate sang schema mới. Khi thay đổi cấu trúc bảng outbox, phải có **fixture database ở version cũ chứa mutation chưa ACK**. Sau migration, query Room thật, so khớp snapshot theo khóa nghiệp vụ và chạy một lần recovery hợp lệ.

**Không** chỉ test migration từ database rỗng. Một migration “thành công” nhưng xóa mọi hàng PENDING không phù hợp với offline-first app.

## 37. Hướng dẫn phân tách test flaky do lifecycle

Một test process-death dễ bị flaky nếu:

- Chụp expected state **trước khi Room transaction thực sự complete**;
- Dùng `delay(500)` đoán worker đã chạy thay vì barrier;
- Chưa đưa Activity background mà đã gọi `am kill`;
- Không kiểm tra PID cũ, lệnh kill có thể no-op;
- Có Worker chạy ngoài ý muốn giữa before/after snapshots;
- Khởi động lại nhưng vẫn đọc một singleton cached snapshot thay vì DAO mới;
- MockWebServer nằm **trong process bị kill**, khiến backend giả cũng biến mất;
- Hệ thống tự restart process trước khi harness quan sát PID;
- Dùng `pm clear` làm mất database rồi coi là crash;
- Thử force-stop nhưng yêu cầu WorkManager tự chạy trước khi relaunch;
- Snapshot chứa timestamp/lease/WorkInfo vốn được phép thay đổi, so sánh không có policy;
- Fixture account A/B còn từ ca trước hoặc worker đang sử dụng token account khác.

### 37.1. Sử dụng barrier/ack rõ

```text
Harness -> App: Seed fixture C01.
App -> Room: withTransaction { write draft + outbox }.
Room -> App: commit complete.
App -> Harness: DURABLE_CHECKPOINT(C01, snapshotHash).
Harness: chỉ từ đây mới background/kill.
```

Nếu app chưa báo `DURABLE_CHECKPOINT` sau commit, test **không được kết luận** một bản ghi đáng lẽ phải tồn tại khi process chết. Nếu kill được cài đúng giữa transaction, test expected phải cho phép rollback/commit nguyên khối, không cho trạng thái nửa vời.

## 38. Ma trận nghiệm thu dữ liệu trước/sau process death

| Mã | Điểm can thiệp | Điều cần kiểm tra sau |
| --- | --- | --- |
| PD01 | Chỉ gõ TextField, chưa commit | Không báo “đã lưu”; ký tự có thể mất |
| PD02 | Draft commit, chưa enqueue | Draft còn, queue chưa có |
| PD03 | Lỗi trong Room transaction | Rollback toàn bộ, không nửa chừng |
| PD04 | Draft + mutation enqueue commit | Cả hai cùng còn sau reopen |
| PD05 | Sau enqueue, trước WorkManager schedule | Queue còn và startup reconcile |
| PD06 | WorkManager ENQUEUED rồi process kill | Request/storage có thể được reschedule hợp lệ |
| PD07 | Worker claim IN_FLIGHT rồi kill | Không xóa/ACK giả |
| PD08 | Lease hết hạn sau restart | Đưa vào UNCERTAIN và đối soát |
| PD09 | HTTP gửi nhưng timeout/kill | Không replay bằng ID khác |
| PD10 | Server commit trước local ACK | Đối soát/idempotency |
| PD11 | Local ACK transaction đã commit | Cursor/row nhất quán, không gửi lại |
| PD12 | ACK rev1 về khi draft rev2 | Draft rev2 không bị đè, lastAckedRev1 |
| PD13 | Nhấn Lưu cùng revision hai lần | Chỉ một mutation |
| PD14 | Save liên tiếp hai revision | Hai payload snapshot đúng |
| PD15 | A:N01 và B:N01 cùng tồn tại | Không trộn owner, queue riêng |
| PD16 | Session đổi A→B | Worker A không dùng token B |
| PD17 | Logout A khi queue pending | Queue giữ theo policy, chờ A reauth |
| PD18 | N01 seq2 chưa ACK, seq3 pending | Seq3 không gửi sớm |
| PD19 | N01 defer, N02 ready | N02 có thể tiến độc lập |
| PD20 | Worker trả SUCCEEDED nhưng queue deferred | UI vẫn pending |
| PD21 | Process kill trong Composer editor | ViewModel mới đọc Room |
| PD22 | SavedStateHandle chỉ chứa noteId | Rehydrate bằng Room, không nhét payload lớn |
| PD23 | Don't keep activities | Test Activity recreation, không kết luận process death |
| PD24 | `am kill` background + PID verified | App process mới, Room data đối chiếu |
| PD25 | `force-stop` rồi relaunch | Room còn, work startup reconcile |
| PD26 | `pm clear` | Đây là data reset, không dùng làm persistence PASS/FAIL |
| PD27 | File-backed close/reopen | Draft/outbox tồn tại |
| PD28 | Room in-memory close/reopen | Không kỳ vọng persistence |
| PD29 | Migration có outbox chưa ACK | Giữ ID/sequence/payload/state |
| PD30 | Attachment private import xong | File còn sau process kill |
| PD31 | URI picker grant hết | NEEDS_RESELECT, không network retry mù |
| PD32 | Kill giữa file copy/metadata | Orphan cleanup, không mất note text |
| PD33 | A/B cùng noteId và ảnh riêng | Không đọc file/URI sai account |
| PD34 | Thay target Android/API level | Lifecycle/background policy test lại |
| PD35 | Worker bị quota stop | Queue recovery, không báo synced sai |
| PD36 | Lần đầu relaunch sau kill | Không tự gọi request trùng ID mới |
| PD37 | Reconciler chạy lại nhiều lần | Không sinh duplicate business mutation |
| PD38 | Fake backend ACK sai mutation | Không commit local ACK |
| PD39 | Room Flow sau DB reopen | Collector thấy draft revision đúng |
| PD40 | UI khôi phục với font lớn/TalkBack | Tình trạng save/sync dễ hiểu |

**Nguyên tắc PASS:** Kiểm tra **snapshot theo owner/note/mutationId và ranh giới commit**, không chỉ assert Activity đã được mở lại hoặc WorkInfo đã đổi.

## 39. Chẩn đoán khi test thất bại

| Triệu chứng | Khả năng | Bước xác minh đầu tiên |
| --- | --- | --- |
| Bản nháp mất sau kill | Chưa commit, chỉ RAM/debounce, hoặc clear data | Thời điểm commit, DAO readback trước kill |
| Draft có nhưng outbox rỗng | Kill sau draft commit trước enqueue, hoặc transaction không cùng phạm vi | Kiểm tra ranh giới và policy enqueue |
| Draft lastQueuedRevision tăng nhưng không có mutation | Vi phạm atomicity/bug migration | Transaction/SQL/assert expected |
| Outbox trống sau Worker chạy | Có ACK thật hay bug xóa sớm? | Cursor/remote ACK/transaction logs an toàn |
| Outbox còn IN_FLIGHT mãi | Không có lease recovery | Đọc lease, đối soát server |
| DELETE seq3 được gửi trước UPDATE seq2 ACK | Query không theo cursor | Room SQL join và ACK semantics |
| A:N01 biến mất khi xóa B:N01 | SQL thiếu accountId | DAO integration test hai tài khoản |
| A:N01 dùng token B | Worker lấy active account hiện tại | Scoped credential provider |
| UI hiện rev1 dù Room rev2 | Saved UI buffer override Room | Restore strategy, Flow/Compose lifecycle |
| WorkManager không chạy khi app force-stopped | Stopped state/rules hệ thống | Mở app lại, kiểm tra work/reconciler |
| Lệnh `am kill` trả OK nhưng process vẫn sống | App foreground, lệnh no-op | PID trước/sau, trạng thái process |
| Room migration chạy nhưng mất outbox | Destructive migration/SQL migration bug | MigrationTestHelper fixture |
| Attachment URI không đọc được | Grant hết, provider file mất | ContentResolver và private copy |
| Test PASS chỉ trên máy tác giả | Sleep-based timing, backend/OS race | Barrier, seeded fake, external harness |


## 40. Bài thực hành: đối chiếu trước và sau khi hệ thống hủy tiến trình

### 40.1. Dữ kiện gốc cho **mỗi ca độc lập**

Notes Offline đang lưu trong Room, trước mọi thay đổi của ca:

| Row | Giá trị |
| --- | --- |
| Draft `A:N01` | title=“Ghi chú A”, body=“A-v1”, draftRev=1, lastQueuedRev=1, lastAckedRev=0 |
| Cursor `A:N01` | lastAllocatedSeq=1, lastAckedSeq=0 |
| Outbox `A:N01` | `a-101`, seq=1, draftRev=1, payload=“A-v1”, state=PENDING |
| Draft `B:N01` | title=“Ghi chú B”, body=“B-v1”, draftRev=1, lastQueuedRev=1, lastAckedRev=0 |
| Cursor `B:N01` | lastAllocatedSeq=1, lastAckedSeq=0 |
| Outbox `B:N01` | `b-201`, seq=1, draftRev=1, payload=“B-v1”, state=PENDING |

**Định nghĩa thêm:**

- `T0=10_000 ms`; các thời gian được nêu đều tính bằng **milliseconds giả lập**, không theo đồng hồ Android thật.
- Server chưa ACK mutation nào trong dữ kiện gốc.
- Dữ liệu chỉ tồn tại trong **app-private Room file-backed database** và đã commit, trừ khi ca nêu riêng “chỉ RAM” hoặc “transaction chưa commit”.
- Worker/scheduler và server mock **bị tạm dừng** để đối chiếu persistence thuần, trừ khi ca cho phép một request/ACK cụ thể.
- MutationId, sequence, payload snapshot và accountId **ổn định** sau restart.
- Nhấn Lưu ở cùng revision dùng `queueCurrentDraft` theo phần 14; sửa draft tạo revision mới.
- Mỗi ca **A–L độc lập**, bắt đầu lại từ dữ kiện gốc; tuyệt đối **không** mang ACK/revision/lease từ ca trước sang ca sau.
- “App process mới” nghĩa PID cũ đã được xác minh biến mất và app đã được relaunch; “reopen DB” không tự đồng nghĩa PID đổi.

### 40.2. Ca A — ký tự cuối chỉ nằm trong TextField

```text
T0      A:N01 đã có "A-v1" ở Room.
T0+10   User gõ "A-v2" vào TextField.
         TextField/StateFlow đã hiển thị "A-v2".
         Debounce persistDraft chưa chạy.
T0+20   App vào background, system kill thành công.
T0+100  User relaunch, Room được đọc lại.
```

**Hỏi:** (1) Có thể yêu cầu Room chứa A-v2 không? (2) Draft A:N01 sau restart chắc chắn có revision/body nào theo dữ kiện? (3) Nếu UI đã hiện “Đã lưu A-v2” trước kill, lỗi thuộc lớp nào?

### 40.3. Ca B — draft đã commit, outbox chưa enqueue

```text
T0      A:N01 như bảng gốc.
T0+10   persistDraft(A,N01,"Ghi chú A","A-v2")
         hoàn tất, draftRev=2.
T0+20   queueCurrentDraft chưa được gọi.
T0+30   System kill, sau đó relaunch.
```

**Hỏi:** (4) Draft, lastQueuedRev, lastAckedRev của A là gì? (5) Queue A có những mutation nào? (6) UI phải diễn đạt trạng thái thế nào?

### 40.4. Ca C — queue đã commit, WorkManager chưa schedule

```text
T0      Bảng gốc.
T0+10   A commit draft rev2 body "A-v2".
T0+20   A queueCurrentDraft(A,N01) commit:
         a-102 seq2 draftRev2 payload="A-v2".
T0+21   Process kill trước khi gọi
         WorkManager.enqueueUniqueWork(...).
T0+100  App relaunch.
```

**Hỏi:** (7) Sau restart có được mất a-102 không? (8) Cursor của A là gì? (9) Điều gì bảo đảm công việc không bị để quên dù WorkManager chưa enqueue?

### 40.5. Ca D — lỗi bên trong Room transaction enqueue

```text
T0      Bảng gốc.
T0+10   A đã persistDraft rev2 body "A-v2".
T0+20   Transaction queue rev2 bắt đầu:
         - INSERT a-102 vào outbox
         - chưa update cursor/lastQueuedRev
         - throw InjectedCrashForTest
         - Room rollback
T0+30   Reopen DB.
```

**Hỏi:** (10) Outbox có a-102 không? (11) Cursor có được tăng lên 2 không? (12) Draft rev2 có còn không, vì sao? (13) Nếu code tạo ra lastQueuedRev=2 mà outbox không có a-102, đó là bug gì?

### 40.6. Ca E — Worker claim và HTTP kết quả chưa rõ

```text
T0      Bảng gốc.
T0+10   Worker claim a-101 seq1,
         state=IN_FLIGHT, lease=L1,
         leaseUntil=70_000.
T0+20   Client gửi a-101 tới server.
         Không có response ACK quan sát được.
T0+30   System kill.
T=90_000 App mới mở lại.
```

**Hỏi:** (14) Room ban đầu sau restart chứa row nào và state gì? (15) Lease hết hạn có chứng minh server chưa commit không? (16) Có được gửi seq2 của N01 ngay không? (17) Recovery cần làm gì với a-101?

### 40.7. Ca F — ACK rev1 đến khi draft rev2 đã tồn tại

```text
T0      Bảng gốc.
T0+10   A sửa/commit draftRev2 body "A-v2",
         enqueue a-102 seq2.
T0+20   Worker claim a-101 seq1.
T0+30   Server trả ACK hợp lệ a-101.
T0+40   commitAck(a-101) hoàn tất Room transaction.
T0+50   Process kill, relaunch.
```

**Hỏi:** (18) Draft body/revisions của A sau restart là gì? (19) Cursor và outbox của A còn gì? (20) Có được hiển thị “Đã đồng bộ hết” không?

### 40.8. Ca G — server ACK nhưng client chưa commit ACK local

```text
T0      Bảng gốc.
T0+10   Worker claim a-101, lease=L1.
T0+20   Server COMMIT a-101 và gửi ACK.
T0+21   Process kill TRƯỚC commitAck local.
T0+100  App relaunch.
```

**Hỏi:** (21) Dựa Room có thể kết luận server chưa commit không? (22) Có được xóa a-101 chỉ vì test backend cho biết có ACK trước kill không? (23) Làm sao sửa local cursor/outbox an toàn khi khôi phục?

### 40.9. Ca H — chuyển A sang B sau kill

```text
T0      Bảng gốc.
T0+10   A enqueue thêm a-102 seq2.
T0+20   System kill thành công.
T0+100  User relaunch và đăng nhập B.
         Active session chỉ có token B.
         WorkManager đọc cả account A và B.
```

**Hỏi:** (24) Có được dùng token B gửi a-101/a-102 không? (25) A:N01 và B:N01 có bị nhập chung không? (26) Khi chỉ credential B hợp lệ, xử lý queue A thế nào?

### 40.10. Ca I — force-stop vs process kill bình thường

```text
T0      Bảng gốc; WorkRequest cho A đã ENQUEUED.
T0+10   adb shell am force-stop com.example.notes
T0+100  Không có user mở app.
T0+200  User chủ động relaunch.
```

**Hỏi:** (27) Room có bị xóa vì force-stop không? (28) Có nên đòi worker chạy ngay khi package vẫn stopped không? (29) Sau user relaunch, cần kiểm tra hai loại dữ liệu nào?

### 40.11. Ca J — attachment import chưa xong

```text
T0      Bảng gốc.
T0+10   User chọn ảnh content://... qua Photo Picker.
T0+20   App lưu URI string nhưng chưa copy file private
         và chưa có persisted URI grant phù hợp.
T0+30   Process kill.
T0+100  Worker mở URI và gặp SecurityException.
```

**Hỏi:** (30) Đây có chắc là lỗi Room mất dữ liệu không? (31) Có nên Result.retry vô hạn không? (32) Hai cách giảm rủi ro trước khi enqueue attachment là gì?

### 40.12. Ca K — database in-memory

```text
T0      Dựng Room.inMemoryDatabaseBuilder.
T0+10   Seed và commit A:N01, a-101.
T0+20   Đóng database, mở in-memory instance mới.
```

**Hỏi:** (33) Có thể yêu cầu a-101 xuất hiện trong DB mới không? (34) Nếu test này FAIL do row không tồn tại, có chứng minh app thật mất dữ liệu khi process death không? (35) Chọn lại loại database/test nào?

### 40.13. Ca L — WorkInfo thành công nhưng mutation vẫn chờ

```text
T0      Bảng gốc.
T0+10   A:N01 a-101 PENDING có notBefore=13_000.
T=12_000 Worker chạy, không thấy mutation ready.
         Worker trả Result.success().
T=12_100 Process kill.
T=13_000 User relaunch.
```

**Hỏi:** (36) WorkInfo SUCCEEDED có nghĩa A:N01 đã sync không? (37) a-101 sau restart phải ở trạng thái gì? (38) Cần cơ chế nào để mutation được gửi khi deadline tới?

### 40.14. Câu hỏi tổng hợp

39. Vì sao cần **harness ngoài app process** cho test kill hai pha?
40. Phân biệt `am kill`, `am force-stop`, `Don't keep activities` và `pm clear` bằng một câu mỗi loại.
41. Trình bày tối thiểu **10 ca** bắt buộc có trong test matrix của chức năng offline-first.
42. Vì sao chỉ so sánh số lượng row trước/sau là chưa đủ?
43. Nếu Android kill giữa file copy và Room insert, có thể dùng một `withTransaction` để rollback bytes filesystem không?
44. Nếu UI đã khôi phục text bằng `rememberSaveable`, còn cần kiểm tra Room không?
45. Một thử nghiệm chỉ chứng minh “Room reopen thành công” có chứng minh OS đã thật sự kill app không?
46. Sau ACK mutation seq1, vì sao cursor, draft acked revision và xóa row phải commit atomically?

## 41. Đáp án bài thực hành

<details>
<summary>Đối chiếu kết quả cho 12 tình huống độc lập</summary>

**1.** Không. Bản A-v2 chưa commit vào Room; TextField/StateFlow chỉ là RAM. Nếu có saved UI state thì việc phục hồi cũng có điều kiện, không phải bằng chứng đã lưu nghiệp vụ.

**2.** A:N01 vẫn body **A-v1**, `draftRevision=1`, `lastQueuedRevision=1`, `lastAckedRevision=0`, vì đây là row đã commit duy nhất.

**3.** Lỗi về **hợp đồng UX/durability**: UI tuyên bố đã lưu khi chưa có commit. Nếu user cần bảo đảm, phải đợi transaction hoàn tất trước khi hiện thông báo.

**4.** A:N01 body A-v2, `draftRevision=2`, `lastQueuedRevision=1`, `lastAckedRevision=0`.

**5.** Chỉ còn `a-101 seq1` từ dữ kiện gốc, vì ca B không enqueue bản rev2.

**6.** “Bản nháp đã lưu trên thiết bị nhưng chưa xếp hàng đồng bộ”; có thể có hành động thử lại enqueue. Không hiển thị “Đã đồng bộ”.

**7.** Không. `a-102` đã commit vào Room; process kill sau đó không được tự xóa row PENDING.

**8.** Cursor A:N01 là `lastAllocatedSequence=2`, `lastAckedSequence=0`; draft `lastQueuedRevision=2`, `lastAckedRevision=0`. Queue chứa `a-101 seq1` và `a-102 seq2`.

**9.** App cần **startup/login reconciliation** hoặc cơ chế schedule bền phù hợp để đọc PENDING từ Room và enqueue WorkManager. Không dựa vào WorkRequest mà process chưa kịp tạo.

**10.** Không. Transaction enqueue rollback, nên `a-102` không có.

**11.** Không. Cursor vẫn `allocated=1, acked=0`. Không được tồn tại cursor seq2 nếu insert seq2 rollback trong cùng transaction.

**12.** Có. Draft rev2 đã commit **trước** transaction enqueue riêng của ca D, nên vẫn còn với `lastQueuedRevision=1`.

**13.** Bug atomicity: update `lastQueuedRevision` và insert outbox không cùng transaction hoặc migration/query sai. Kiểm tra đúng DAO/transaction và test rollback.

**14.** A:N01 `a-101 seq1` vẫn có `state=IN_FLIGHT`/lease L1 nếu chưa có bước recovery; B:N01 `b-201` vẫn PENDING. Nếu recovery đã chạy, a-101 có thể ở `UNCERTAIN` thay vì IN_FLIGHT; test phải ghi rõ phase.

**15.** Không. Lease hết hạn chỉ nói client không còn tin claim local là active; không chứng minh server chưa commit.

**16.** Không. Seq2 của cùng N01 bị chặn khi seq1 chưa ACK, dù seq2 được enqueue.

**17.** Quarantine `IN_FLIGHT` hết hạn thành `UNCERTAIN` hoặc theo state machine tương đương; query server theo mutationId/remote revision hoặc replay cùng ID/payload **chỉ khi server bảo đảm idempotency**; cập nhật ACK local có căn cứ.

**18.** A:N01 body **A-v2**, `draftRevision=2`, `lastQueuedRevision=2`, `lastAckedRevision=1`.

**19.** Cursor A:N01 `allocated=2, acked=1`; `a-101` đã xóa sau ACK, `a-102 seq2 PENDING` còn. B không đổi.

**20.** Không. Draft rev2 chưa ACK; UI phải hiện “Chờ đồng bộ”.

**21.** Không. Local Room vẫn giữ a-101 IN_FLIGHT; trạng thái local không thể tự cho biết server commit. Ca G có **mock backend** cho biết server đã commit, nhưng app cần bằng chứng đó được tra/xác minh sau restart.

**22.** Không được xóa row chỉ vì một callback ACK **chưa commit local** đã từng chạy trong process cũ. Recovery phải lấy ACK từ server/replay protocol an toàn rồi commit cursor/xóa row transactionally.

**23.** Dùng mutationId `a-101`/remote revision tra backend hoặc replay đúng idempotency contract, sau đó `commitAck` với owner/sequence/lease tương ứng; nếu lease đã hết cần quy trình claim/reconcile hợp lệ, không giả claim còn sống.

**24.** Không. Mutation A phải dùng credential A hợp lệ hoặc chờ A reauth. Token B không cấp quyền cho A.

**25.** Không. Khóa là `(accountId,noteId)` và outbox còn thêm sequence; B:N01 không được bị xóa/sửa bởi ACK A:N01.

**26.** Giữ a-101/a-102 theo policy như `NEEDS_AUTH` hoặc blocked/pending cho A, trong khi queue B có thể sync bằng credential B nếu được phép. Không dùng accountId lấy từ foreground lúc gửi thay cho owner của row.

**27.** Không. Force-stop không phải lệnh xóa dữ liệu app; Room đã commit phải tồn tại sau relaunch (trừ xóa data/uninstall/migration sai).

**28.** Không. Trong stopped state, hệ thống hạn chế scheduling/broadcast/work; không hứa WorkManager tự đánh thức package khi user chưa mở lại.

**29.** Đọc Room drafts/outbox/cursors và WorkManager state/reconciler; kiểm tra queue chưa ACK còn, không tạo duplicate mutation và có đường schedule mới sau app restart.

**30.** Không. Room có thể giữ URI string đúng, nhưng quyền URI đã hết; đây là vấn đề access grant/tệp, không chứng minh SQL bị mất.

**31.** Không. Lỗi permission không chữa bằng network backoff; ghi `NEEDS_RESELECT`/tương đương, hướng dẫn user chọn lại ở foreground.

**32.** Copy file vào app-private storage khi URI grant còn hợp lệ, rồi enqueue; hoặc persist URI grant khi picker/provider hỗ trợ, và vẫn xử lý file bị xóa/hết hiệu lực.

**33.** Không. Room in-memory là dữ liệu RAM theo instance/connection; mở một DB in-memory khác không còn row là điều bình thường.

**34.** Không. Đây không phải file-backed Room và cũng chưa kill process; không chứng minh durability của database production.

**35.** Dùng Room **file-backed** reopen/migration test, sau đó two-phase harness để test actual system process kill.

**36.** Không. WorkInfo `SUCCEEDED` chỉ chứng minh WorkRequest kết thúc lượt, không phải `a-101` đã ACK.

**37.** Row `a-101` vẫn `PENDING` với `notBeforeMillis=13_000`, cursor chưa ACK; có thể chưa được gửi vì ở t=12_000 nó chưa eligible.

**38.** Cần durable wake-up/reconciler hoặc schedule lại đúng hạn và constraints phù hợp. Không chắc worker tự chạy vào đúng t=13_000 vì WorkManager còn chịu quota/scheduling của Android.

**39.** Vì kill app có thể giết **instrumentation runner** trong cùng process và xóa mọi expected state chỉ lưu RAM. Harness ngoài app quản lý snapshot và bước Verify bằng process khác.

**40.** `am kill`: yêu cầu kill background process, cần xác minh PID; `force-stop`: stopped package, hạn chế jobs/broadcasts tới khi mở lại; “Don't keep activities”: Activity recreation không bảo đảm kill process; `pm clear`: xóa dữ liệu app, không là test durability.

**41.** Ít nhất: trước draft commit; sau draft commit; rollback enqueue transaction; sau outbox commit trước schedule; duplicate Save; IN_FLIGHT lease expiry; HTTP timeout uncertain; server ACK trước local ACK; local ACK commit; ACK rev1 khi draft rev2; A/B cùng noteId; WorkManager deferred; force-stop relaunch; file-backed reopen; migration; attachment URI mất quyền.

**42.** Hai snapshot có cùng count có thể **khác owner, mutation ID, payload, sequence hoặc revision**. Test phải so sánh khóa/giá trị và trạng thái đúng semantic.

**43.** Không. SQLite/Room transaction không rollback bytes đã copy trên filesystem. Cần temp file, rename, metadata commit và cleanup/compensation khi process chết giữa các bước.

**44.** Có. `rememberSaveable` có thể khôi phục text UI nhưng Room/outbox đã commit mới là nguồn nghiệp vụ. UI có thể còn stale snapshot làm che dữ liệu mới trong Room.

**45.** Không. File-backed reopen xác nhận storage, nhưng PID Android có thể vẫn là process cũ; cần test harness kill/relaunch và PID verification.

**46.** Nếu commit cursor ACK rồi process chết trước xóa row, Worker có thể còn thấy mutation; nếu xóa row trước cursor ACK, sequence có thể kẹt hoặc nhảy. Room transaction phải ghi **cursor + lastAckedRevision + delete row** như một hành động atomic.

</details>

## 42. Checklist triển khai và nghiệm thu

### 42.1. Lưu bản nháp

- [ ] Có định nghĩa rõ “đã nhập” khác “đã lưu trên thiết bị”.
- [ ] Không báo save success trước khi Room commit.
- [ ] Bản nháp có khóa `(accountId,noteId)` và revision bền.
- [ ] Không dùng `onDestroy` làm cơ chế duy nhất lưu bản sửa.
- [ ] Với debounce, UI hiển thị đúng khoảng dữ liệu chưa commit.
- [ ] SavedStateHandle chỉ giữ ID/trạng thái nhỏ, không giữ toàn bộ outbox.
- [ ] Sau process recreation, ViewModel mới đọc lại Room.
- [ ] Không để saved UI buffer cũ ghi đè draft revision mới hơn.

### 42.2. Hàng đợi và transaction

- [ ] Mutation chứa immutable payload snapshot và mutationId ổn định.
- [ ] Cursor lưu `lastAllocatedSequence/lastAckedSequence` theo account/note.
- [ ] Enqueue/cursor/lastQueuedRevision được commit atomically.
- [ ] Nhấn Lưu cùng revision hai lần không tạo duplicate mutation.
- [ ] Nếu yêu cầu idempotent theo nội dung/ý định, có thêm request key thích hợp.
- [ ] A:N01 và B:N01 không bị trộn do SQL thiếu accountId.
- [ ] Seq2 không được gửi khi seq1 chưa ACK.
- [ ] Mutation IN_FLIGHT/UNCERTAIN không bị tự xóa sau restart.
- [ ] Lease hết hạn không tự là bằng chứng server chưa xử lý.
- [ ] ACK được xác thực đúng owner/mutation/lease trước khi commit.
- [ ] ACK cursor, draft revision và outbox delete là một Room transaction.
- [ ] ACK rev1 không ghi đè draft rev2.
- [ ] Không dùng WorkInfo SUCCEEDED thay bằng chứng ACK server.

### 42.3. Worker và recovery

- [ ] Sau commit, WorkManager được schedule với account routing ID tối thiểu.
- [ ] Có recovery cho gap giữa Room commit và WorkManager enqueue.
- [ ] Có phân tích race `ExistingWorkPolicy.KEEP`.
- [ ] WorkRequest retry không đổi mutationId business.
- [ ] Worker không dựa vào token foreground của account khác.
- [ ] HTTP timeout có idempotency/reconciliation policy.
- [ ] Worker bị cancel/stop giữ dấu vết để recovery.
- [ ] Không hứa JobScheduler/WorkManager chạy ngay ở một timestamp cố định.
- [ ] User force-stop được kiểm thử riêng với system process kill.
- [ ] App relaunch có đường quét pending/recoverable queue.

### 42.4. Kiểm thử process death thật

- [ ] Test harness tồn tại ngoài process bị kill.
- [ ] Snapshot before được tạo **sau commit**, không trước.
- [ ] Có tên checkpoint/fixture rõ và account scope.
- [ ] Activity đã background trước `am kill` khi phù hợp.
- [ ] PID cũ được ghi và xác minh không còn.
- [ ] Verifier đọc Room từ process/DB instance mới.
- [ ] Không dùng `pm clear` cho durability test.
- [ ] Không coi “Don't keep activities” là process kill.
- [ ] Test persistence-only không để Worker làm thay đổi dữ liệu ngoài ý muốn.
- [ ] Nếu worker được chạy, định nghĩa rõ allowed state transitions.
- [ ] Có test file-backed DB reopen và test system kill riêng.
- [ ] Có test Room transaction rollback và concurrent claim.
- [ ] Có test migration với outbox chưa ACK.
- [ ] Có test server ACK trước/sau local commit.
- [ ] Có test mất URI permission và private file orphan.
- [ ] Không log token/nội dung note thật vào CI.
- [ ] Test chạy lặp không phụ thuộc thứ tự hoặc trạng thái emulator từ lần trước.
- [ ] Có test trên nhiều API/device theo phạm vi minSdk/targetSdk sản phẩm.
- [ ] Giao diện sau khôi phục rõ ràng, truy cập được bằng TalkBack/font lớn.

## 43. Tài liệu tham khảo

Tài liệu nền tảng liên quan trực tiếp đến **saved state, process death, Room và WorkManager**:

- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): so sánh ViewModel, saved state và persistent storage; giới hạn theo task/lifecycle.
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): `SavedStateHandle`, khôi phục khi system-initiated process death và thời điểm save.
- [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): process importance và trường hợp hệ thống hủy tiến trình.
- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): Activity recreation và giới hạn callback lifecycle.
- [Android Developers — Lifecycle-aware components codelab](https://developer.android.com/codelabs/android-lifecycles): ví dụ dùng `adb shell am kill` sau khi đưa app xuống background.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): entity, DAO và DB.
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): atomic operations bằng transaction.
- [Android Developers — Test and debug Room database](https://developer.android.com/training/data-storage/room/testing-db): Room in-memory, device/instrumented tests, migration.
- [Android Developers — Migrate Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): cập nhật schema không mất dữ liệu.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work, constraints và rescheduling.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): test driver và cấu hình Worker.
- [Android Developers — WorkManager release notes](https://developer.android.com/jetpack/androidx/releases/work): thay đổi behavior/recovery theo library version.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth và hàng đợi đồng bộ.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): `remember`, `rememberSaveable` và UI state.
- [Android Developers — Collect lifecycle-aware Flow in Compose](https://developer.android.com/develop/ui/compose/state#other-supported-types-of-state): `collectAsStateWithLifecycle`.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): kiểm soát dispatcher/timing, tránh flaky test.
- [Android Developers — Testing strategies](https://developer.android.com/training/testing/fundamentals/strategies): unit/integration/instrumentation tests.
- [Kotlin — Coroutines cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): cancellation đúng nghĩa, không nuốt kết quả chưa biết.

**Ghi nhớ:** **Trước khi kill**, phải biết điều gì đã commit. **Sau khi khởi động bằng process mới**, phải đọc lại từ **Room trên đĩa** và đối chiếu accountId, noteId, revision, mutationId, sequence, payload, cursor, state — không chỉ nhìn TextField hay WorkInfo. Dữ liệu chưa commit trong RAM không được hứa là bền; draft và mutation đã commit phải còn cho tới khi có ACK/cancel hợp lệ. Nếu system kill diễn ra giữa HTTP send và local ACK, **remote outcome là bất định**, nên cần idempotency/reconciliation. Cuối cùng, hãy tách **Activity recreation**, **system-initiated process death**, **force-stop** và **clear data** thành những test khác nhau; một bộ test đáng tin ghi nhận chính xác nó đã mô phỏng tình huống nào.

