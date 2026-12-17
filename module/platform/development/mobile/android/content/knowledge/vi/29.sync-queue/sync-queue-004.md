# Giữ nguyên nội dung khi gửi lại R1 và cấp mã lệnh mới cho lần sửa tiếp theo

> **Học phần:** Hàng đợi đồng bộ  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; dùng ViewModel/Flow/StateFlow cho UI, Room lưu ghi chú và hàng đợi ngoại tuyến, WorkManager điều phối tác vụ nền khi kết nối mạng phù hợp. Bài tập trung vào **tính bất biến của nội dung lệnh R1 khi retry** và **cấp command ID mới cho R2 khi người dùng sửa tiếp**, nhằm tránh trùng lệnh, gửi sai phiên bản và mất sửa đổi.

## 1. Bài toán: R1 đang gửi, người dùng lại sửa ghi chú

Ứng dụng ghi chú cho phép chỉnh sửa khi offline. Giả sử ghi chú đã tồn tại trên máy chủ:

- `serverId = "note_42"`.
- Nội dung được server xác nhận gần nhất: tiêu đề **“Ôn Kotlin”**, nội dung **“Flow”**.
- Server trả strong ETag `"note-42-v7"`, tương ứng phiên bản đã xác nhận.
- Room có `localRevision = 0`, `lastAckedSequence = 0`. Đây là **mốc minh họa của hàng đợi local**, không phải server version 7.

Người dùng sửa lần thứ nhất, tạo **lệnh logic R1**:

```json
{
  "title": "Ôn Kotlin",
  "body": "Flow và Room"
}
```

R1 được gửi. Server đã nhận và lưu thành công, nhưng kết nối rớt **trước khi Android nhận phản hồi**. Trong lúc đó, người dùng sửa tiếp thành **“Flow, Room và WorkManager”**. Hệ thống phải làm gì?

**Sai:** lấy nội dung mới nhất từ `notes` rồi gửi lại với **command ID của R1**. Khi đó cùng một idempotency key có hai payload khác nhau, khiến server không thể xác định đây là retry của một lệnh cũ hay một thao tác mới.

**Đúng:** giữ nguyên snapshot của **R1**, retry bằng **cùng command ID và cùng request envelope đã đóng băng**. Đồng thời, tạo **R2** với **command ID mới** và payload mới; chờ R1 được xác nhận hoặc giải quyết trước khi gửi R2.

### Kết quả cần đạt

Sau bài, bạn sẽ:

1. Phân biệt `commandId`, `attemptId`, `localRevision`, `server ETag` và `WorkRequest.id`.
2. Thiết kế outbox trong Room với payload snapshot **bất biến qua mọi lần retry**.
3. Lưu **thay đổi của ghi chú + lệnh R1/R2 trong một transaction**.
4. Bảo đảm R2 không thay thế payload của R1 và không được gửi sai thứ tự.
5. Đóng băng `If-Match` trước lần gửi đầu và dùng lại khi retry.
6. Thiết kế giao thức server chống áp dụng trùng bằng `Idempotency-Key`.
7. Cập nhật xác nhận R1 mà **không ghi đè nội dung R2 đang hiển thị**.
8. Dùng WorkManager để khôi phục sau mất mạng, crash và process death.
9. Kiểm thử thứ tự response, phản hồi bị mất, xung đột và đổi tài khoản.

## 2. Ba thực thể khác nhau: lệnh logic, lần gửi và nội dung hiện hành

Một bug rất phổ biến xuất phát từ việc coi “gửi ghi chú” và “lưu ghi chú đang thấy” là cùng một dữ liệu.

| Khái niệm | Ví dụ | Có thay đổi khi retry không? |
|---|---|---|
| **Lệnh logic** | R1 = sửa note_42 thành “Flow và Room”. | **Không**. |
| **Mã lệnh** `commandId` | `cmd-r1-uuid` | **Không**; server dùng để nhận diện retry cùng lệnh. |
| **Snapshot nội dung của lệnh** | JSON title/body của R1, được ghi vào Room. | **Không** sau khi lệnh được tạo. |
| **Lần thử truyền** | R1-attempt-1 rồi R1-attempt-2. | **Có**; mạng có thể hỏng và thử lại. |
| **Nội dung đang hiển thị** | Sau khi sửa tiếp: “Flow, Room và WorkManager”. | **Có**, theo từng thao tác người dùng. |
| **Lệnh mới** | R2 = sửa note_42 thành nội dung mới. | R2 có **ID khác** và snapshot riêng. |
| **WorkRequest ID** | ID do WorkManager cấp cho một job. | Có thể khác nhau qua các lần lập lịch; **không phải command ID**. |

Cần nhớ câu này:

> **Retry là gửi lại cùng một ý định đã đóng băng; chỉnh sửa tiếp là một ý định mới.**

R1 có thể gửi 3 lần, nhưng đó vẫn là **một lệnh logic**. R2 có thể được tạo trước khi R1 nhận ACK, nhưng không được “đội tên R1” để gửi payload mới.

## 3. Dòng thời gian minh họa R1 → retry R1 → R2

Quy ước: các giá trị `cmd-r1`/`cmd-r2` dưới đây là ký hiệu để dễ đọc; trong ứng dụng thật, tạo UUID mới cho từng lệnh.

| Bước | Room: nội dung người dùng | Outbox | Server |
|---|---|---|---|
| 0. Ban đầu | `"Flow"`, local rev 0 | Trống | note_42, ETag v7 |
| 1. Sửa lần 1 | `"Flow và Room"`, rev 1 | **R1**: payload P1, commandId R1, seq 1 | v7 |
| 2. Gửi R1 lần đầu | Vẫn P1 | R1: `READY`, If-Match v7 | Áp dụng R1 → v8 |
| 3. Mất phản hồi | Vẫn P1 | R1 chưa ACK; trạng thái chưa chắc | **Đã** có P1, v8 |
| 4. Người dùng sửa lần 2 | `"Flow, Room và WorkManager"`, rev 2 | R1 giữ P1; thêm **R2** giữ P2, seq 2 | v8 |
| 5. Retry R1 | UI vẫn P2 | R1 gửi lại P1, cùng key/If-Match | Nhận trùng → replay ACK v8 |
| 6. ACK R1 | **UI vẫn P2** | Gỡ R1; R2 còn pending | v8 |
| 7. Gửi R2 | UI P2 | R2: key mới, payload P2, If-Match v8 | Áp dụng R2 → v9 |
| 8. ACK R2 | UI P2 | Outbox rỗng | v9 |

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as ViewModel
    participant DB as Room / outbox
    participant WM as WorkManager
    participant API as Server
    U->>VM: Sửa lần 1: P1
    VM->>DB: Transaction note rev1 + R1(P1)
    WM->>DB: Đọc R1 (snapshot bất biến)
    WM->>API: Attempt 1: R1/P1/If-Match v7
    API->>API: Commit P1, version v8
    Note over API,WM: Phản hồi bị mất
    U->>VM: Sửa lần 2: P2
    VM->>DB: Transaction note rev2 + R2(P2)
    WM->>API: Attempt 2: R1/P1/If-Match v7
    API-->>WM: Replay ACK v8 (không áp dụng lại)
    WM->>DB: ACK R1, giữ note rev2/P2
    WM->>DB: Chuẩn bị R2/If-Match v8
    WM->>API: R2/P2/If-Match v8
    API-->>WM: ACK v9
    WM->>DB: ACK R2
```

Điểm quan trọng ở bước 6: phản hồi R1 có thể chứa body **P1**. Repository không được dùng response đó để thay `NoteEntity.title/body` hiện tại, vì người dùng đã nhập P2 sau khi R1 bắt đầu.

## 4. Đặt tên các mã: đừng trộn commandId với version

Một thiết kế tối thiểu dùng các trường:

| Trường | Ai cấp? | Phạm vi | Vai trò |
|---|---|---|---|
| `noteId` | Client hoặc server theo hợp đồng | Tài nguyên ghi chú | Xác định đối tượng. |
| `commandId` | Android, UUID mới mỗi ý định viết | Lệnh logic; unique trong phạm vi account/server | Server dedup retry. |
| `sequence` | Room/repository | Tăng đơn điệu **theo từng note** | Bảo đảm thứ tự R1 trước R2. |
| `attemptCount` | Worker/outbox | Mỗi lệnh | Theo dõi thử lại; không đổi ý nghĩa command. |
| `attemptId` (tùy chọn) | Transport/logging | Mỗi lần thử | Quan sát request, không dùng để dedup lệnh. |
| `localRevision` | Room | Nội dung local đã nhận | Xác định người dùng đã sửa tới mốc nào. |
| `lastAckedSequence` | Repository sau server ACK | Theo note | Thứ tự cao nhất đã xác nhận. |
| `serverEtag` | Server | Biểu diễn tài nguyên | Dùng `If-Match` chống ghi đè bản khác. |
| `WorkRequest.id` | WorkManager | Công việc nền | Scheduler quản lý, không thay thế commandId. |

**Bẫy A → B → A:** nếu tài khoản đăng xuất rồi đăng nhập lại, `commandId` của R1 vẫn có nghĩa đối với lệnh gốc và account gốc. Không dùng lại command ID đó cho một lần chỉnh sửa mới chỉ vì chuỗi body giống nhau.

### Snapshot bất biến nghĩa là gì?

Ít nhất phải đóng băng:

- **Phương thức và URI logic:** ví dụ `PATCH /v1/notes/note_42`.
- **Payload:** các bytes hoặc biểu diễn canonical ổn định của P1.
- **Idempotency-Key:** command ID của R1.
- **Điều kiện ghi:** ví dụ `If-Match: "note-42-v7"` trước lần gửi đầu.

Access token có thể cần **refresh** vì hết hạn; không lưu access token cũ vĩnh viễn trong outbox. Đổi token hợp lệ của **cùng account** không biến R1 thành lệnh mới. Server phải định nghĩa rõ fingerprint idempotency dựa trên account, method, URI, payload và điều kiện viết; **không dùng nội dung token Bearer thay đổi theo thời gian** làm phần bắt buộc của fingerprint.

## 5. Hai bất biến cốt lõi cần kiểm chứng

**Bất biến 1 — Immutable retry**

Cho một lệnh `C` đã bắt đầu truyền, với request envelope `E(C)` gồm method, URI, payload, idempotency key và điều kiện ghi. Mọi attempt hợp lệ của C phải có cùng `E(C)`.

```text
R1 attempt #1: commandId=R1, body=P1, If-Match=v7
R1 attempt #2: commandId=R1, body=P1, If-Match=v7  ✓
R1 attempt #3: commandId=R1, body=P2, If-Match=v7  ✗
R1 attempt #4: commandId=R1, body=P1, If-Match=v8  ✗
```

Có thể khác thời điểm gửi, request tracing header hoặc credential được làm mới theo đúng account. Nhưng **nội dung/điều kiện ghi của cùng command** không được bị đổi giữa các lần thử.

**Bất biến 2 — New edit, new command**

Một thay đổi mới cần đồng bộ thì tạo `commandId` mới, `sequence` mới và snapshot nội dung mới. Không cập nhật dòng R1 trong outbox thành P2.

```text
R1 = (commandId=C1, sequence=1, payload=P1)
R2 = (commandId=C2, sequence=2, payload=P2)
C1 != C2
P1 != P2
R1 gửi/giải quyết trước khi R2 bắt đầu gửi
```

Đây là chiến lược **bảo toàn từng ý định**. Có hệ thống hỗ trợ gộp lệnh trước khi gửi lần đầu, nhưng gộp phải có **quy tắc rõ**, không sửa ngầm một command **đã từng được gửi** và không dùng lại idempotency key cho nội dung khác.

## 6. Vì sao chỉ lưu “ghi chú hiện tại” trong Room là chưa đủ?

Thiết kế thiếu outbox thường viết:

```kotlin
// Anti-pattern: Worker luôn đọc state mới nhất của note,
// nên retry lệnh cũ có thể vô tình gửi nội dung mới.
suspend fun retry(noteId: String, oldCommandId: String) {
    val note = notesDao.readNote(noteId) ?: return

    api.patchNote(
        id = note.serverId,
        idempotencyKey = oldCommandId,
        body = ReplaceNotePayload(note.title, note.body)
    )
}
```

Ở lần gửi đầu, `oldCommandId` thuộc P1. Sau khi người dùng sửa thành P2, lần retry gửi P2 với **cùng key**. Nếu server có dedup đúng, nó sẽ từ chối fingerprint thay đổi. Nếu server không dedup, có nguy cơ R2 được áp dụng **không theo hàng đợi**, rồi một retry P1 khác lại ghi đè về nội dung cũ.

**Giải pháp:** lưu **ảnh chụp payload của từng command** ngay khi người dùng phát hành thao tác. Worker đọc `OutboxCommandEntity.payloadJson`, **không tái tạo body từ `NoteEntity` hiện hành**.

## 7. Schema Room: ghi chú hiện hành và outbox tách biệt

Ví dụ giả định **một account đang hoạt động** và note đã có `serverId`; phần nhiều tài khoản và note tạo mới sẽ được mở rộng sau. Dùng JSON serialization ổn định cho snapshot.

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val noteId: String,
    val serverId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val lastAckedSequence: Long,
    val serverEtag: String
)

@Entity(
    tableName = "sync_outbox",
    indices = [
        Index(value = ["noteId", "sequence"], unique = true)
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val noteId: String,
    val sequence: Long,
    val payloadJson: String,  // Không sửa sau khi INSERT.
    val state: String,        // NEW / READY; ACK thì DELETE.
    val ifMatch: String?,     // Đóng băng trước first attempt.
    val attemptCount: Int
)
```

Giải thích:

- `NoteEntity` mô tả **bản người dùng đang nhìn thấy**. Nó có thể ở P2 trong khi R1 còn pending.
- `OutboxCommandEntity` là **một lệnh logic**; mỗi dòng có command ID và payload riêng.
- Unique index `(noteId, sequence)` tránh hai lệnh cùng số thứ tự cho một note.
- `state = "NEW"`: lệnh mới, chưa đóng băng điều kiện `If-Match`.
- `state = "READY"`: request envelope đã đủ để gửi; mọi lần retry dùng lại các trường đó.
- ACK được xử lý bằng transaction: cập nhật `serverEtag/lastAckedSequence` rồi **xóa R1** khỏi outbox.

**Vì sao giữ `ifMatch` riêng với payloadJson?** R2 được tạo trong lúc R1 chưa có phản hồi, nên client chưa biết ETag mà server sẽ cấp sau R1. Có thể lưu ngay nội dung R2 và command ID, nhưng `If-Match` chỉ được **đóng băng một lần trước lần gửi đầu của R2**, sau khi R1 đã ACK.

Đây là điểm phân biệt quan trọng:

- **Payload/command ID:** đóng băng lúc enqueue.
- **Điều kiện máy chủ của R2:** có thể chưa xác định lúc enqueue, nhưng **phải đóng băng trước first dispatch** và giữ nguyên khi retry.

Ứng dụng thực tế nên có thêm `accountId`, timestamp, trạng thái lỗi, lease/owner, last error code, dead-letter marker và migration schema. Đừng đưa token bí mật hay body ghi chú vào WorkRequest input hoặc log.

## 8. DTO ghi mạng: serialize một lần, không xây lại từ note hiện tại

Ví dụ hợp đồng API giả định hỗ trợ `PATCH /v1/notes/{serverId}` với JSON chứa hai trường title/body. Server định nghĩa rõ đây là **thay thế hai trường được gửi**, dùng `If-Match` để bảo vệ phiên bản và `Idempotency-Key` để chống áp dụng lại.

```kotlin
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

@Serializable
data class ReplaceNotePayload(
    val title: String,
    val body: String
)

fun freezePayload(
    title: String,
    body: String
): String = Json.encodeToString(
    ReplaceNotePayload(title, body)
)
```

Mỗi lần tạo lệnh gọi `freezePayload(title, body)` đúng **tại thời điểm người dùng phát hành lệnh**. Chuỗi JSON trả về được lưu dưới `payloadJson`. Worker gửi **chuỗi đã lưu** đó, không gọi lại `freezePayload(note.title, note.body)`.

### Tại sao nói “bytes hoặc canonical representation”?

JSON có thể biểu diễn cùng dữ liệu bằng thứ tự field/escaping khác. Nếu server kiểm tra request fingerprint theo **byte stream**, nên gửi lại chính bytes đã lưu hoặc quy tắc canonical hóa mà hai phía thống nhất. Không dựa vào việc serialize lại object bằng một version serializer khác mà hy vọng bytes không đổi.

Với client JSON gửi Retrofit:

```kotlin
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody

fun OutboxCommandEntity.requestBody() =
    payloadJson.toRequestBody(
        "application/json; charset=utf-8".toMediaType()
    )
```

Đoạn code minh họa gửi **payloadJson được lưu từ trước**. Thư viện mạng có thể thêm header truyền tải thay đổi, nhưng method/URI/body/điều kiện logic cần ổn định theo contract.

## 9. Ghi sửa đổi + enqueue R2 nguyên tử trong Room

Một thao tác sửa phải cập nhật note cho UI **và** thêm outbox command. Nếu làm hai bước rời:

1. Note được ghi P2 vào Room.
2. App bị kill trước khi insert R2.
3. UI sau khi mở lại thấy P2, nhưng worker **không biết có gì phải đồng bộ**.

Dùng `@Transaction` để hai bước cùng commit hoặc cùng rollback.

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert

@Dao
interface NotesOutboxDao {

    @Query("SELECT * FROM notes WHERE noteId = :noteId")
    suspend fun note(noteId: String): NoteEntity?

    @Query(
        "SELECT * FROM sync_outbox " +
        "WHERE noteId = :noteId ORDER BY sequence LIMIT 1"
    )
    suspend fun nextCommand(noteId: String): OutboxCommandEntity?

    @Query(
        "SELECT * FROM sync_outbox WHERE commandId = :id"
    )
    suspend fun command(id: String): OutboxCommandEntity?

    @Upsert
    suspend fun upsertNote(note: NoteEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertCommand(command: OutboxCommandEntity)

    @Query(
        "UPDATE sync_outbox " +
        "SET state = 'READY', ifMatch = :etag " +
        "WHERE commandId = :id AND state = 'NEW'"
    )
    suspend fun freezeIfMatch(id: String, etag: String): Int

    @Query("DELETE FROM sync_outbox WHERE commandId = :id")
    suspend fun deleteCommand(id: String): Int

    @Transaction
    suspend fun editAndEnqueue(
        noteId: String,
        newTitle: String,
        newBody: String,
        newCommandId: String
    ): OutboxCommandEntity {
        val old = note(noteId)
            ?: error("Không tìm thấy note đã có serverId")

        val nextSequence = old.localRevision + 1L
        val frozenBody = freezePayload(newTitle, newBody)

        val command = OutboxCommandEntity(
            commandId = newCommandId,
            noteId = noteId,
            sequence = nextSequence,
            payloadJson = frozenBody,
            state = "NEW",
            ifMatch = null,
            attemptCount = 0
        )

        upsertNote(
            old.copy(
                title = newTitle,
                body = newBody,
                localRevision = nextSequence
            )
        )
        insertCommand(command)
        return command
    }
}
```

Ví dụ này giả định `localRevision` và `sequence` dùng chung số tăng **theo từng note**; khi dữ liệu khởi tạo, `localRevision == lastAckedSequence`. Nếu hai khái niệm có thể lệch do một loại thao tác khác, hãy lưu bộ đếm `nextSequence` riêng trong database.

### ID phải được tạo mới trước khi gọi transaction

```kotlin
val r1Id = UUID.randomUUID().toString()
dao.editAndEnqueue(
    noteId = "local-note-42",
    newTitle = "Ôn Kotlin",
    newBody = "Flow và Room",
    newCommandId = r1Id
)

// Lần sửa mới, cấp ID MỚI, không update dòng của R1.
val r2Id = UUID.randomUUID().toString()
dao.editAndEnqueue(
    noteId = "local-note-42",
    newTitle = "Ôn Kotlin",
    newBody = "Flow, Room và WorkManager",
    newCommandId = r2Id
)
```

**Cẩn thận:** `UUID.randomUUID()` được gọi lúc **tạo lệnh logic**. Không tạo UUID mới mỗi lần WorkManager retry, vì server sẽ coi mỗi lần là một command độc lập.

Trong mã thật, repository nên quản lý phương thức này và trigger công việc đồng bộ sau commit; ViewModel không nên tự tạo DAO hoặc serializing JSON.

## 10. Chuẩn bị lệnh trước lần gửi đầu: đóng băng If-Match

Khi R1 được enqueue, ta đã biết `serverEtag = "note-42-v7"`, nhưng khi R2 được enqueue **trước khi R1 ACK**, chưa biết R2 phải dựa trên v8 hay một version khác.

Quy tắc:

1. Chỉ xét lệnh pending có `sequence` nhỏ nhất của note.
2. Nếu lệnh là `NEW` và các lệnh trước đã ACK, lấy `serverEtag` mới nhất do server xác nhận.
3. Ghi `ifMatch` và chuyển `state` sang `READY` **trong cùng transaction Room**.
4. Từ thời điểm này, các lần retry của lệnh dùng đúng `ifMatch` đã lưu, kể cả nếu server đã tăng version.

Bổ sung method có body **bên trong `NotesOutboxDao` ở mục trước**:

```kotlin
@Transaction
suspend fun prepareNext(
    noteId: String
): OutboxCommandEntity? {
    val pending = nextCommand(noteId) ?: return null

    if (pending.state == "READY") {
        // Đã từng chuẩn bị/gửi: giữ nguyên header.
        require(pending.ifMatch != null)
        return pending
    }

    check(pending.state == "NEW")

    val note = note(noteId)
        ?: error("Thiếu note của command")
    check(
        pending.sequence == note.lastAckedSequence + 1L
    ) {
        "Không gửi R2 khi R1 chưa ACK"
    }

    val etag = note.serverEtag
    check(freezeIfMatch(pending.commandId, etag) == 1)

    return pending.copy(
        state = "READY",
        ifMatch = etag
    )
}
```

Ví dụ về giá trị header:

```text
Trước khi R1 gửi:
  R1.ifMatch = v7
  R2.ifMatch = null (NEW)

Trong lúc R1 chưa ACK:
  R1 retry với v7
  R2 vẫn NEW, không gửi

Sau khi ACK R1:
  note.serverEtag = v8
  prepareNext(R2) → R2.ifMatch = v8, READY

R2 timeout:
  retry R2 với v8 (không tự nâng thành v9)
```

**Điểm quan trọng:** ngay khi R1 được gửi lần đầu, server có thể đã xử lý nó dù phản hồi bị mất. Việc Android đọc ETag mới bằng một GET không cho phép sửa `R1.ifMatch` thành v8 rồi “retry lại R1”. Đó sẽ là **một request khác** dưới cùng command ID.

## 11. API client phải dùng envelope đã đóng băng

Hợp đồng HTTP minh họa, server cần hỗ trợ key idempotent:

```http
PATCH /v1/notes/note_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-for-account-A>
Content-Type: application/json
Idempotency-Key: cmd-r1
If-Match: "note-42-v7"

{"title":"Ôn Kotlin","body":"Flow và Room"}
```

Nếu lần đầu thành công, server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-42-v8"

{
  "id": "note_42",
  "version": 8,
  "title": "Ôn Kotlin",
  "body": "Flow và Room"
}
```

Lần retry R1 phải tiếp tục mang `cmd-r1`, `If-Match v7` và **cùng body P1**, ngay cả khi server hiện đã ở v8. Server phải nhận diện đây là duplicate của R1 **trước khi xử lý kiểm tra version của một lệnh mới**, hoặc cung cấp giao thức truy vấn trạng thái lệnh tương đương.

Interface Retrofit cho body đã đóng băng:

```kotlin
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.Path

interface NotesWriteApi {
    @PATCH("v1/notes/{id}")
    suspend fun patchSnapshot(
        @Path("id") serverId: String,
        @Header("Idempotency-Key") commandId: String,
        @Header("If-Match") ifMatch: String,
        @Body body: RequestBody
    ): Response<NoteAckDto>
}

@kotlinx.serialization.Serializable
data class NoteAckDto(
    val id: String,
    val version: Long
)
```

Repository gửi:

```kotlin
val prepared = dao.prepareNext(noteId) ?: return
val note = dao.note(prepared.noteId) ?: return

val response = api.patchSnapshot(
    serverId = note.serverId,
    commandId = prepared.commandId,
    ifMatch = requireNotNull(prepared.ifMatch),
    body = prepared.requestBody()
)
```

Lưu ý: ví dụ dùng `note.serverId` là khóa server ổn định. Nếu note bị xóa/tạo lại hoặc chuyển account, cần kiểm tra điều kiện trước khi gửi. Nếu API có URI thay đổi theo account, **URI cần thuộc snapshot command hoặc cấu hình scope bất biến**, không suy từ account hiện hành mutable.

## 12. Giao thức idempotency phải do server bảo đảm

Thêm `Idempotency-Key` ở Android **không tự tạo idempotency**. Server phải hỗ trợ rõ ràng trong hợp đồng API.

Một thiết kế server có bảng logic:

| Trường server | Vai trò |
|---|---|
| `accountId`/tenant ID | Scope key theo chủ sở hữu được xác thực. |
| `commandId` | Khóa dedup của lệnh. |
| `requestFingerprint` | Method + URI + payload + điều kiện ghi theo quy tắc canonical. |
| `resultStatus`, `resultBody`, `resultEtag` | Kết quả đã ghi nhận để replay. |
| `recordedAt`/retention | Phạm vi thời gian server còn nhận diện retry. |

**Thứ tự xử lý phía server được thiết kế:**

```mermaid
flowchart TD
    A["Nhận PATCH + Idempotency-Key"] --> B["Xác thực account/quyền"]
    B --> C{"Key đã được xử lý?"}
    C -->|Có| D{"Fingerprint có khớp?"}
    D -->|Có| E["Replay kết quả R1 đã lưu"]
    D -->|Không| F["409 Conflict: cùng key, payload khác"]
    C -->|Chưa| G{"If-Match khớp ETag hiện tại?"}
    G -->|Không| H["412 Precondition Failed"]
    G -->|Có| I["Áp dụng thay đổi + tăng version"]
    I --> J["Ghi dedup record và response cùng transaction"]
    J --> K["Trả 200 + ETag mới"]
```

**Hai thao tác “áp dụng thay đổi” và “lưu kết quả dedup” phải được phối hợp nguyên tử** trên server. Nếu server cập nhật note rồi crash trước khi ghi command record, retry vẫn có thể bị áp dụng lần nữa hoặc nhận lỗi khó phân biệt.

### Retention và giới hạn retry

Nếu thiết bị offline 30 ngày nhưng server chỉ giữ idempotency key 24 giờ, một R1 được gửi lại sau 30 ngày có thể bị coi là lệnh mới. Hợp đồng phải chọn **retention >= khoảng retry mà client được phép thực hiện**, hoặc cung cấp truy vấn/trạng thái command bền vững để đối soát.

Không giả định rằng **mọi** server trả lại đúng `200`/ETag khi gặp key trùng. Một API có thể dùng `202` và endpoint `GET /commands/{id}`, hoặc quy tắc khác. Android phải đọc contract thật, không tự đoán rằng `412` của một retry đồng nghĩa thành công.

## 13. Vì sao timeout là trạng thái “không biết”, không phải “thất bại chắc chắn”?

Giả sử Retrofit ném `IOException` khi đang chờ phản hồi R1:

- Request có thể **chưa rời thiết bị**.
- Request có thể đã đến server nhưng server **chưa commit**.
- Server có thể đã **commit P1** rồi response mất.
- Server có thể đã trả response nhưng mạng đứt giữa đường.

Client **không phân biệt chắc chắn** các trường hợp chỉ từ IOException. Vì vậy:

- Giữ R1 ở outbox với **cùng command ID/payload**.
- Nếu hợp đồng server có idempotency, retry R1 theo giới hạn/backoff.
- Nếu **không** có bảo đảm idempotency, không mù quáng đổi key hay phát lại một write có thể tạo dữ liệu trùng. Cần **truy vấn trạng thái lệnh** hoặc giải quyết theo giao thức được thiết kế.
- Không xóa R1 chỉ vì thao tác truyền đã được gọi; chỉ ACK khi có xác nhận có thể tin cậy.

Đây là nguyên nhân queue cần thiết ngay cả khi mạng thường ổn định: không thể dùng trạng thái “coroutine đã chạy xong/chạy lỗi” làm bằng chứng rằng **server đã áp dụng hay chưa**.

## 14. Phân loại phản hồi R1

| Kết quả | Diễn giải | Xử lý |
|---|---|---|
| `200` + body/ETag hợp lệ | R1 được xác nhận theo hợp đồng. | Transaction ACK R1 và cập nhật serverEtag; giữ R2. |
| Duplicate reply thành công (theo contract) | R1 đã xử lý trước đó. | ACK R1 bằng dữ liệu đã replay; **không** áp dụng lần nữa. |
| `202 Accepted` (nếu API chọn async) | Server mới nhận việc, chưa chắc đã hoàn tất. | Poll/truy vấn command status theo contract, không ACK sớm. |
| `400/422` | Request không hợp lệ. | Đánh dấu cần sửa dữ liệu/phiên bản app; không retry y nguyên vô hạn. |
| `401` | Cần auth/refresh phù hợp. | Tạm dừng hoặc làm mới credential **cùng account**; không đổi payload. |
| `403` | Không có quyền. | Chặn lệnh, xử lý quyền; không gửi lại bằng account khác. |
| `409` key fingerprint khác | Cùng commandId nhưng payload khác hoặc xung đột nghiệp vụ. | Điều tra/giải quyết; không thay body rồi retry cùng key. |
| `412` If-Match cũ | Version ở server không phù hợp cho lệnh **mới**. | Xung đột: fetch/rebase/giải quyết; **không tự coi là ACK**. |
| `429` | Rate limit. | Retry có giới hạn, tôn trọng Retry-After nếu có. |
| `5xx` hoặc network exception | Có thể chưa/đã áp dụng. | Giữ nguyên R1, retry theo idempotency policy. |
| `CancellationException` | Coroutine/job bị hủy. | Ném lại; dữ liệu outbox vẫn tồn tại, không coi là ACK. |

Không biến mọi `4xx` thành `Result.retry()`, vì lệnh lỗi vĩnh viễn có thể kẹt queue và gây spam server. Đồng thời, khi R1 cần người dùng giải quyết, **không gửi R2** như thể R1 đã hoàn tất: làm vậy sẽ phá thứ tự phiên bản.

## 15. ACK R1 mà không làm mất R2

Một response thành công R1 có thể chứa body P1 và ETag v8. Nhưng khi nhận response, local `NoteEntity` có thể đã ở rev 2, P2.

**Sai:**

```kotlin
// Sai: response R1 ghi đè cả nội dung user đã sửa tiếp.
dao.upsertNote(
    current.copy(
        title = serverResponse.title,
        body = serverResponse.body,
        serverEtag = responseEtag
    )
)
```

**Đúng:** chỉ cập nhật metadata xác nhận của server và gỡ đúng command đã ACK. Bổ sung method vào `NotesOutboxDao`:

```kotlin
@Transaction
suspend fun acknowledge(
    commandId: String,
    acknowledgedEtag: String
) {
    // ACK trùng sau khi đã DELETE: không làm gì nữa.
    val completed = command(commandId) ?: return
    val current = note(completed.noteId)
        ?: error("Note không còn tồn tại")

    // Bảo đảm ACK theo đúng thứ tự mỗi note.
    check(
        completed.sequence == current.lastAckedSequence + 1L
    )

    upsertNote(
        current.copy(
            lastAckedSequence = completed.sequence,
            serverEtag = acknowledgedEtag
            // KHÔNG đổi title, body, localRevision.
        )
    )
    deleteCommand(commandId)
}
```

### Invariant sau ACK R1

```text
Trước ACK:
  note.title/body = P2, localRevision=2
  lastAckedSequence=0, serverEtag=v7
  outbox = [R1(seq1, P1), R2(seq2, P2)]

Sau ACK R1:
  note.title/body = P2, localRevision=2       ← giữ nguyên
  lastAckedSequence=1, serverEtag=v8
  outbox = [R2(seq2, P2)]                     ← không xóa R2
```

Nếu một lần ACK đến từ **account/session cũ**, còn cần gate theo account trước khi ghi; phần này được mở rộng ở mục nhiều tài khoản.

**Tránh lỗi cực kỳ phổ biến:** khi response về, gọi `notesDao.upsert(serverDto.toEntity())` không có kiểm tra phiên bản local. Nó có thể “quay ngược thời gian” UI từ P2 về P1 dù outbox R2 vẫn còn. Cần merge theo revision/lệnh chứ không phải ghi đè toàn bộ.

Trước khi gọi `acknowledge`, tầng network/repository phải kiểm tra phản hồi hợp lệ cho **đúng command, note và account**, gồm trạng thái thành công theo contract và ETag do server cấp. `acknowledge` chỉ minh họa transaction cục bộ, **không tự xác thực** một response tùy ý do caller đưa vào.

## 16. Chạy R1 trước R2: FIFO theo từng tài nguyên

R1 và R2 cùng sửa **một ghi chú**, nên thứ tự có ý nghĩa.

- **Không** gửi R2 song song với R1 nếu R2 cần ETag mới sinh từ ACK R1.
- **Không** coi `R2.enqueueAt > R1.enqueueAt` là bảo đảm server xử lý theo đúng thứ tự nếu cả hai được gửi đồng thời.
- **Không** cập nhật `lastAckedSequence` thành 2 khi seq 1 vẫn chưa được xác nhận/giải quyết.
- Nếu R1 lỗi tạm thời, giữ R2 pending.
- Nếu R1 lỗi version 412, dừng nhánh sync của note đó, giải quyết conflict trước khi tiếp tục.

**FIFO ở phạm vi một note**, không nhất thiết FIFO cho toàn bộ ứng dụng. Hai ghi chú độc lập có thể đồng bộ song song nếu server contract và quản lý resource cho phép.

### Có thể gộp R1 và R2 không?

Nếu cả R1 và R2 **chưa từng được gửi**, một sản phẩm có thể chọn *coalescing*: gửi snapshot mới nhất để tiết kiệm mạng. Nhưng phải ghi rõ điều kiện:

- Lệnh cũ chưa có attempt nào.
- Không có thao tác phụ thuộc cần lịch sử từng bước.
- Việc gộp được cập nhật **nguyên tử** trong outbox.
- Idempotency key của request đầu tiên thực sự gửi phù hợp **payload được đóng băng sau gộp**.
- Client vẫn có cách theo dõi ack và không mất thay đổi.

**Trong bài này, để dễ kiểm chứng và không đánh tráo R1, ta không gộp.** Đặc biệt, **không bao giờ** sửa payload R1 sau khi server có thể đã thấy nó.

## 17. Worker: một công việc nền có thể xử lý nhiều lệnh logic

`WorkManager` lập lịch/cố gắng chạy công việc bền vững; **outbox Room mới là nơi lưu danh sách lệnh nghiệp vụ**. Một WorkRequest có thể xử lý R1, sau đó R2, hoặc chỉ xử lý R1 rồi retry sau; không phải tạo một WorkRequest riêng cho từng lần gửi HTTP.

Giao diện repository điều phối:

```kotlin
sealed interface DrainOutcome {
    data object Completed : DrainOutcome
    data object RetryLater : DrainOutcome
    data object Blocked : DrainOutcome
}

interface SyncOutboxRepository {
    suspend fun drainPendingForNote(
        noteId: String,
        maxCommands: Int = 20
    ): DrainOutcome
}
```

Worker minh họa, giả định ứng dụng có cấu hình `WorkerFactory`/dependency injection cung cấp repository:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class SyncOutboxWorker(
    context: Context,
    params: WorkerParameters,
    private val sync: SyncOutboxRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val noteId = inputData.getString("noteId")
            ?: return Result.failure()

        return when (sync.drainPendingForNote(noteId)) {
            DrainOutcome.Completed -> Result.success()
            DrainOutcome.RetryLater -> Result.retry()
            DrainOutcome.Blocked -> Result.success()
        }
    }
}
```

**Giới hạn của skeleton:** WorkManager mặc định không tự tạo được Worker có constructor ba tham số; phải có DI/`WorkerFactory` thích hợp. `Blocked -> success()` chỉ có nghĩa **không tự retry vô hạn bằng scheduler**. Lệnh vẫn ở Room với trạng thái chờ giải quyết; khi người dùng/phiên xử lý xong, hệ thống phải chủ động enqueue lại.

### Pseudocode xử lý queue tuần tự

```text
drain(noteId):
  lặp tối đa maxCommands:
    c = dao.prepareNext(noteId) // nhỏ nhất theo sequence
    nếu không có c: COMPLETE
    nếu c cần giải quyết bởi người dùng: BLOCKED

    gửi đúng snapshot của c (không đọc body từ notes)
    nếu ACK có ETag hợp lệ:
      dao.acknowledge(c.commandId, ETag)
      tiếp tục để lấy lệnh kế tiếp
    nếu lỗi tạm thời:
      giữ c chưa ACK; RETRY_LATER
    nếu lỗi xung đột/không hợp lệ:
      đánh dấu blocked; BLOCKED

  RETRY_LATER hoặc enqueue tiếp công việc theo policy
```

Pseudocode bỏ qua nhiều chi tiết vận hành như timeout/lease, account, phân loại response, Retry-After và khóa hai worker; cần giải quyết chúng trước khi xem là triển khai production.

## 18. Enqueue WorkManager: không đánh đồng job với command

Một cách lập lịch sau khi Room commit:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun scheduleSync(
    workManager: androidx.work.WorkManager,
    noteId: String
) {
    val request =
        OneTimeWorkRequestBuilder<SyncOutboxWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setInputData(workDataOf("noteId" to noteId))
            .setBackoffCriteria(
                androidx.work.BackoffPolicy.EXPONENTIAL,
                20L,
                TimeUnit.SECONDS
            )
            .build()

    workManager.enqueueUniqueWork(
        "sync_note_" + noteId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`ExistingWorkPolicy.KEEP` có thể giúp tránh tạo trùng work trong trường hợp phổ biến, **nhưng không tự giải quyết hoàn toàn khoảng đua**: lệnh R2 được enqueue đúng lúc work cũ đang chuẩn bị kết thúc; `KEEP` có thể bỏ qua yêu cầu đặt lịch mới, còn worker vừa đọc thấy queue trống và dừng. Lúc đó R2 vẫn nằm trong Room mà chưa có worker mới.

Để đạt tính tiến triển (liveness) chắc chắn hơn, cần:

- **Nguồn sự thật là outbox Room**; không xem việc `enqueueUniqueWork` thành công là bằng chứng lệnh đã gửi.
- Worker thường **drain cho đến khi hết queue** trong giới hạn hợp lý.
- Cơ chế **reconciliation** lúc app khởi động, khi phiên đăng nhập được phục hồi, hoặc sự kiện sync phù hợp phát hiện pending và enqueue lại.
- Hoặc thiết kế một **chuỗi unique work** với `APPEND_OR_REPLACE`/hàng đợi có giới hạn theo policy, tránh tăng chiều dài vô hạn; cần test khi task lỗi/hủy và nhiều edit liên tiếp.
- Nếu bài toán đòi “không bao giờ bỏ lỡ lần thức dậy” ở mọi race, phải thiết kế scheduler handoff/DB-claim rõ ràng, **không chỉ tin vào `KEEP`**.

Nếu có nhiều ghi chú, cân nhắc một worker theo account duyệt các lệnh pending thay vì một unique work name vô hạn theo note. Scheduler policy là quyết định của ứng dụng, không làm thay đổi bất biến **R1/P1/commandId vẫn giữ nguyên**.

## 19. Không để hai worker gửi một lệnh đồng thời

Một vấn đề khác: app enqueue work hai lần, một WorkManager chưa kết thúc, hoặc service khác cùng đẩy outbox. Hai worker có thể đều đọc R1 = `READY` và cùng gửi.

Server idempotency là hàng rào cuối, nhưng client vẫn nên hạn chế double-send:

1. Dùng unique work để điều phối **một worker theo note hoặc account**.
2. Nếu có nhiều tiến trình/worker, thêm **claim/lease trong database**: lệnh được claim với worker ID và thời điểm hết hạn.
3. Claim phải được ghi **trong transaction**, không phải check rồi update rời nhau.
4. Khi app bị kill, lease phải **hết hạn và có thể thu hồi**; không giữ `IN_FLIGHT` vĩnh viễn.
5. Worker chỉ ACK command mình xử lý theo xác nhận hợp lệ; duplicate ACK phải an toàn.

Ví dụ cấu trúc bổ sung (mô hình khái niệm):

```text
Outbox metadata:
  state: NEW | READY | BLOCKED
  claimOwner: UUID?
  leaseUntilMillis: Long?
  attemptCount: Int
  nextRetryAtMillis: Long?
  lastErrorCode: String?

Bất biến:
  claim/lease được thay đổi khi retry
  payloadJson, commandId, sequence, firstIfMatch không đổi
```

**Không cho lease thay thế idempotency ở server.** Lease giúp giảm trùng request khi client còn hoạt động; nếu process chết sau khi server commit, chỉ server dedup mới tránh áp dụng R1 lần nữa.

## 20. Xử lý race: R2 được nhập khi request R1 vẫn đang chạy

Một cách tổ chức repository:

- `saveEdit` ghi note P2 và thêm R2 **nguyên tử**.
- Worker đang gửi R1 **không bị buộc đổi payload**, vì đã có snapshot R1 trong outbox.
- Phản hồi R1 chỉ cập nhật `lastAckedSequence/serverEtag`, không thay P2.
- Worker lấy R2, chuẩn bị `If-Match` theo ACK R1, rồi mới gửi.
- Compose thu thập Room Flow nên thấy P2 liên tục; nhãn sync có thể là “Đang chờ đồng bộ” đến khi R2 ACK.

```mermaid
flowchart TD
    A["Người dùng sửa P1"] --> B["Room transaction: note=P1 + R1(P1)"]
    B --> C["Worker gửi R1"]
    C --> D["Người dùng sửa tiếp P2"]
    D --> E["Room transaction: note=P2 + R2(P2)"]
    E --> F["UI tiếp tục hiện P2"]
    C --> G["ACK R1 / ETag v8"]
    G --> H["Room transaction: ackSeq=1; giữ title/body P2"]
    H --> I["Chuẩn bị R2 với ETag v8"]
    I --> J["Gửi R2(P2), commandId mới"]
    J --> K["ACK R2 / ETag v9"]
    K --> L["Room ackSeq=2; UI báo đồng bộ"]
```

Nếu trong lúc R2 đang gửi người dùng lại sửa P3, áp dụng cùng quy tắc tạo **R3**, không ghi đè R2. Số lệnh có thể tăng khi người dùng liên tục nhập; đó là lý do cần một chính sách coalescing an toàn **chỉ cho lệnh chưa dispatch**, hoặc debounce sự kiện tạo command ở tầng UX nếu phù hợp. Nhưng không hy sinh tính đúng để giảm số request.

## 21. Ranh giới giao diện: “Đã lưu trên thiết bị” khác “Đã đồng bộ”

UI nên cho người dùng thấy đúng trạng thái:

| Điều kiện | Gợi ý hiển thị |
|---|---|
| User nhập text, form chưa ghi Room | “Đang có thay đổi chưa lưu trên thiết bị” nếu có chính sách draft. |
| Room transaction đã lưu P2 + R2 | “Đã lưu trên thiết bị · Chờ đồng bộ”. |
| R1 chưa ACK nhưng R2 đang chờ | “Đang đồng bộ thay đổi trước đó; bản mới nhất đã lưu trên thiết bị”. |
| R1 ACK, R2 chưa ACK | “Bản mới nhất còn chờ đồng bộ”. |
| R2 ACK và không có R3 | “Đã đồng bộ”. |
| R1/R2 bị conflict 412 | “Cần giải quyết xung đột; nội dung trên thiết bị vẫn được giữ”. |
| Network offline | “Ngoại tuyến · Các thay đổi đã lưu trên thiết bị đang chờ gửi”. |

Không dùng mỗi biến `isLoading` để biểu diễn trạng thái toàn hệ thống. Người dùng cần phân biệt **lưu local**, **xếp hàng** và **server chấp nhận**.

### Gợi ý state từ Room

Với ví dụ này, khi mọi edit đều có một command tương ứng:

```kotlin
data class NoteSyncStatus(
    val localRevision: Long,
    val lastAckedSequence: Long
) {
    val hasPending: Boolean
        get() = localRevision > lastAckedSequence
}
```

Nếu có loại thay đổi không sinh command (ví dụ sửa bản nháp), hoặc queue có dead letter/blocked, công thức phải mở rộng theo domain. Không báo “Đã đồng bộ” chỉ vì WorkManager trả `Result.success()`; hãy kiểm tra trạng thái **đã ACK của lệnh mới nhất** trong Room.

## 22. ViewModel và Compose: một nguồn dữ liệu local

UI ghi chú nên đọc dữ liệu local từ Room qua repository, kể cả khi worker đang gửi. Luồng một chiều:

```mermaid
flowchart TD
    A["Compose TextField / Save"] --> B["ViewModel"]
    B --> C["Repository: editAndEnqueue"]
    C --> D["Room notes + sync_outbox"]
    D --> E["Flow<NoteWithSyncState>"]
    E --> F["ViewModel StateFlow"]
    F --> G["Compose render"]
    C --> H["WorkManager enqueue"]
    H --> I["API + commandId"]
    I --> H
    H --> J["Room ACK transaction"]
    J --> D
```

ViewModel mẫu, giả định repository đã cung cấp interface phù hợp:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

interface NotesEditorRepository {
    val currentNote: StateFlow<NoteEditorUiState>

    suspend fun saveLocalAndQueue(
        title: String,
        body: String
    )
}

data class NoteEditorUiState(
    val title: String,
    val body: String,
    val hasPendingSync: Boolean
)

class NoteEditorViewModel(
    private val repository: NotesEditorRepository
) : ViewModel() {
    val uiState = repository.currentNote

    fun onSave(title: String, body: String) {
        viewModelScope.launch {
            try {
                repository.saveLocalAndQueue(title, body)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                // Phát lỗi local-save bằng UI state riêng.
                // Không khẳng định dữ liệu đã lưu khi transaction lỗi.
            }
        }
    }
}
```

Đoạn code chỉ minh họa ranh giới tầng. Trong form Compose thực, trạng thái **đang nhập** có thể khác Room Flow cho đến khi người dùng bấm Lưu hoặc autosave. Cần tránh việc một emission từ Room **ghi đè text đang gõ** ngoài ý định. Bài này bắt đầu từ thời điểm **người dùng phát hành thao tác lưu**, lúc repository freeze một snapshot của form.

Không cho composable gọi API HTTP hoặc tự tạo `commandId` ở mỗi recomposition. Lệnh mới chỉ được tạo khi một action nghiệp vụ thực sự xảy ra.

## 23. Khi server ACK R1 nhưng bản P2 đang mở trong form

Có hai tầng bảo vệ nội dung:

**Ở Room:** `acknowledge(R1)` chỉ cập nhật ETag/ack sequence, không upsert toàn bộ bản R1 lên note hiện hành.

**Ở form Compose:** nếu người dùng còn đang gõ P3 **chưa nhấn Lưu**, Room có thể vừa phát P2 sau một transaction. Không được gán lại mọi emission vào ô đang nhập; form phải giữ state chỉnh sửa riêng, hoặc dùng draft model có revision.

Một thiết kế editor thường có:

- `formTitle/formBody`: dữ liệu đang nhập.
- `savedLocalRevision`: revision Room đã commit.
- `lastAckedSequence`: revision đã được server xác nhận.
- `isDirty`: form khác bản đã lưu Room.
- `syncState`: derived từ outbox/ack, không từ độ dài string.

**Không dùng serverDto của R1 làm nguồn khởi tạo lại form khi response về.** Nếu form đang ở P3, việc copy R1 từ response vào TextField sẽ làm mất ký tự ngay cả khi Room đã an toàn.

## 24. Mất mạng, app bị kill và các điểm crash

Bảng sau cho thấy điều gì vẫn đúng khi ứng dụng bị kết thúc tại từng thời điểm:

| Điểm bị kill | Dữ liệu Room | Khi khởi động lại |
|---|---|---|
| Trước transaction edit+enqueue | Chưa có edit local/command mới. | Không thể khôi phục thao tác chưa commit chỉ từ Room. |
| Sau transaction tạo R1, trước enqueue WorkManager | Note P1 + R1 bền vững. | Reconciliation tìm R1 và lập lịch worker. |
| Đang gửi R1, trước server xử lý | R1 vẫn pending. | Gửi lại R1 với cùng payload/key/header. |
| Sau server commit R1, trước client nhận ACK | R1 vẫn pending; server ở v8. | Retry/query status theo idempotency contract, không tạo R1 mới. |
| Sau ACK R1, trước gửi R2 | R2 vẫn pending; note local P2. | Chuẩn bị R2 từ ETag v8 rồi gửi. |
| Đang gửi R2, app bị kill | R2 READY với If-Match v8. | Retry R2 **không đổi** envelope. |
| Sau server ACK R2, trước transaction Room ACK | R2 còn pending local. | Retry/query status R2, server dedup; rồi ghi ACK. |
| Sau transaction ACK R2 | Outbox không còn R1/R2; note local P2. | UI hiển thị “Đã đồng bộ” theo metadata. |

### Hai transaction phải nguyên tử

1. **User save:** thay đổi `NoteEntity` và INSERT outbox command.
2. **Server ACK:** cập nhật `lastAckedSequence/serverEtag` và xóa đúng command.

Nếu crash giữa các thao tác trong cùng transaction SQLite, tất cả cùng commit hoặc rollback theo cơ chế Room/SQLite. Điều đó **không** biến thao tác HTTP và Room thành một transaction chung; **idempotency** giải quyết khoảng bất định giữa server commit và local ACK.

## 25. Retry/backoff và ngân sách công việc

`WorkManager.Result.retry()` phù hợp khi còn lỗi tạm thời và request có thể gửi lại an toàn. Nhưng không được retry vô hạn một lệnh lỗi validation.

Ví dụ policy:

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Mất mạng/truy cập DNS lỗi | Giữ R1 READY; backoff theo WorkManager; không thay payload. |
| Timeout sau gửi | Giữ R1, retry với cùng key theo retention server. |
| 429 có Retry-After | Tôn trọng hướng dẫn server khi tính lịch; không spam ngay. |
| 500/503 | Retry có backoff/jitter và budget phù hợp. |
| 401 token hết hạn | Refresh credential cùng account; giữ R1, không đổi commandId. |
| 409 key bị dùng với payload khác | Block để điều tra/giải quyết, không tiếp tục gửi R2. |
| 412 precondition | Block/rebase theo conflict policy, không tự nâng If-Match của R1. |
| 422 validation | Block, UI báo lỗi cần sửa; thao tác sửa **mới** cấp commandId mới. |
| App logout | Ngưng dùng credential và dữ liệu session cũ; xử lý pending theo policy. |

**Lưu ý quan trọng về 412:** có thể server đã nhận R1 trước đó nhưng bảng dedup record hết hạn, nên retry R1 bây giờ gặp ETag khác. Client không thể dựa riêng vào `412` để kết luận R1 đã thành công. Cần API truy vấn trạng thái command, version/history hoặc quy trình hòa giải đã được thiết kế.

### Không thay đổi R1 để “sửa lỗi” rồi giữ cùng key

Nếu R1 có payload sai và bị 422, không được sửa nội dung JSON của dòng R1 thành P2 nhưng vẫn giữ `commandId=R1`. Cần quyết định bỏ/chặn R1 theo chính sách, tạo **lệnh mới** với ID mới và điều kiện base version phù hợp, đồng thời xử lý R2 đang phụ thuộc vào R1.

## 26. Xung đột ETag khi có thiết bị khác sửa note

R1 dựa trên server ETag v7. Trước khi R1 gửi, thiết bị khác sửa note thành v8. Server trả `412` cho R1 (không phải duplicate đã được ghi nhận).

Lúc này:

1. Giữ P1/R1 trong outbox ở trạng thái cần giải quyết; **không xóa lệnh** chỉ vì 412.
2. Đọc phiên bản server mới theo quyền account hiện hành.
3. So sánh nội dung gốc v7, nội dung local đã sửa và nội dung server v8.
4. Chọn merge theo trường nếu chắc chắn độc lập; nếu cả hai sửa cùng field, hỏi người dùng hoặc tạo bản sao xung đột.
5. **Sau khi có ý định mới được xác định**, tạo command mới với ID mới và base ETag tương ứng; quản lý việc kết thúc/bỏ R1 theo giao thức, không đổi giả vờ lệnh R1 đã được server chấp nhận.
6. Các lệnh phụ thuộc R1 như R2 cần được **rebase có chủ đích** hoặc tái tạo theo thứ tự, không gửi mù theo phiên bản cũ.

Không áp dụng **last write wins** như một phản xạ đối với ghi chú quan trọng: nó có thể làm mất thay đổi từ thiết bị khác. Bất biến idempotency chỉ giải quyết **gửi lại cùng lệnh**, không tự động giải quyết **hai người cùng sửa**.

## 27. Tạo ghi chú offline: R1 là POST, R2 là sửa sau tạo

Bài chính dùng note đã có `serverId` để làm rõ ETag và FIFO. Với ghi chú **mới tạo offline**, quy tắc giống nhau nhưng có thêm bước ánh xạ ID.

Ví dụ:

- Người dùng tạo note với `clientId=local-uuid-42` và body P1.
- R1 = `POST /v1/notes`, commandId C1, payload P1 và clientId ổn định.
- Khi R1 đang bay, người dùng sửa body thành P2 → R2 = commandId C2, snapshot P2, **chưa có serverId**.
- Nếu R1 thành công, server cấp `serverId=note_100`; response bị mất thì retry R1 với **cùng C1, clientId, payload P1**.
- Khi ACK R1, Room gắn `serverId=note_100` vào note local **mà không thay body P2**.
- Sau đó R2 dùng `PATCH /v1/notes/note_100` với ETag mới của R1.

```text
Room:
  Note(localId=L42, serverId=null, body=P2)
  R1(C1, POST, clientId=L42, body=P1)  ← retry bất biến
  R2(C2, PATCH, body=P2)               ← chờ serverId + ETag

Sau ACK R1:
  Note(localId=L42, serverId=note_100, body=P2)
  R2 chuẩn bị URI note_100 + If-Match từ ACK R1
```

**Không dùng lại C1 để POST P2.** Nếu server đã tạo P1, một POST C1/P2 mới có thể bị từ chối theo idempotency; nếu server không kiểm soát, có thể tạo trùng hoặc ghi sai nội dung.

Thiết kế production nên dùng ràng buộc unique theo `(accountId, clientId)` phía server và quy tắc idempotency retention đủ dài. Không suy `serverId` bằng cách tìm một title trùng, vì nhiều ghi chú có thể cùng tiêu đề.

## 28. Xóa ghi chú khi còn R1/R2 và tombstone

Một tình huống khó hơn: người dùng sửa P1, rồi P2, sau đó **xóa** ghi chú trước khi cả hai ACK.

Có ít nhất hai chiến lược:

- **Giữ FIFO mọi command:** R1 → R2 → R3 DELETE, chờ đúng các lần ACK. Đơn giản về semantics nhưng có thể gửi các cập nhật mà sau cùng sẽ bị xóa.
- **Coalescing/cancel an toàn:** nếu chưa command nào dispatch, có thể thiết kế bỏ các update chưa gửi và chuyển thành DELETE theo transaction. Nếu R1 **đã từng gửi**, phải đối soát R1, không đơn giản xóa lịch sử đã có thể được server áp dụng.

Một tombstone trong Room lưu `noteId/serverId` và yêu cầu DELETE pending ngay cả khi UI đã ẩn ghi chú. Không xóa hard-delete toàn bộ local record và outbox trước khi server xác nhận, trừ khi chính sách sản phẩm chấp nhận từ bỏ đồng bộ.

**Cần guard version:** DELETE có thể phụ thuộc vào ETag sau R2 ACK. Nếu một thiết bị khác đã thay đổi note, thao tác xóa có thể cần giải quyết xung đột theo hợp đồng.

## 29. Nhiều tài khoản: command ID phải được ràng buộc owner

Nếu người dùng A tạo R1 rồi chuyển sang B, Worker không được:

- Đọc token B rồi dùng nó gửi command A.
- Ghi ACK của A lên dữ liệu Room của B.
- Dùng commandId R1 dưới scope B để thử một thao tác khác.
- Đặt mọi outbox record chung mà không phân vùng quyền truy cập.

Mô hình mở rộng nên có:

```kotlin
data class CommandScope(
    val accountId: String,
    val sessionGeneration: Long,
    val noteId: String
)
```

Server dedup theo **account đã xác thực + commandId**. Room dùng khóa/foreign key có account khi lưu nhiều account, và worker kiểm tra session/credential trước gửi cũng như trước ghi ACK (tốt nhất trong transaction cùng session gate nếu có race đổi account). `sessionGeneration` phân biệt những lần đăng nhập A khác nhau; chính sách cho phép tiếp tục outbox A khi A đăng nhập lại phải có cơ chế tái xác thực và khôi phục hợp lệ, không coi session cũ còn hiệu lực.

**Đừng lưu Bearer token trong outbox.** Command giữ nội dung, định danh và điều kiện nghiệp vụ; credential được cấp khi gửi theo nguồn auth an toàn và account owner.

Nếu logout có quy định xóa dữ liệu local A, phải quyết định điều gì xảy ra với outbox A chưa sync: giữ được trong kho tách biệt có bảo vệ, yêu cầu sync trước logout, hoặc hỏi người dùng có muốn bỏ thay đổi không. Không xóa R1/R2 âm thầm mà vẫn hiển thị “Đã đồng bộ”.

## 30. Kiểm thử tính bất biến của R1 và khác biệt R2

Các phép kiểm thử nên kiểm tra **đúng bytes/request envelope**, không chỉ “cuối cùng server có P2”.

### 30.1. R1 retry phải có payload giống hệt lần gửi đầu

Sử dụng fake HTTP client ghi lại từng attempt. Một cấu trúc test:

```kotlin
data class FrozenRequest(
    val commandId: String,
    val ifMatch: String,
    val body: String
)

fun assertRetriesIdentical(
    attempts: List<FrozenRequest>,
    r1Id: String
) {
    val r1Attempts = attempts.filter {
        it.commandId == r1Id
    }
    require(r1Attempts.size >= 2)

    check(r1Attempts.map { it.body }.distinct().size == 1)
    check(r1Attempts.map { it.ifMatch }.distinct().size == 1)
}
```

Trong test thật, dùng assertion JUnit/Kotest phù hợp thay vì `check` nếu cần thông điệp test chi tiết. Điều quan trọng là fake ghi dữ liệu **được gửi ra HTTP**, không chỉ giá trị hiện có trong database.

Kịch bản:

1. Enqueue R1/P1, fake để lần gửi thứ nhất đi qua và mô phỏng mất phản hồi.
2. Trong lúc R1 pending, cập nhật note P2 + enqueue R2.
3. Retry R1; assert cùng `commandId`, `body` và `If-Match`.
4. Assert R2 có command ID khác, body=P2.
5. Fake server replay ACK R1; assert UI/Room vẫn P2.
6. R2 first dispatch dùng ETag từ ACK R1.

### 30.2. Kiểm thử transaction edit+enqueue

```kotlin
@Test
fun secondEditKeepsFirstCommandImmutable() = runTest {
    val r1 = dao.editAndEnqueue(
        noteId = "local-note-42",
        newTitle = "Ôn Kotlin",
        newBody = "Flow và Room",
        newCommandId = "cmd-1"
    )

    val r2 = dao.editAndEnqueue(
        noteId = "local-note-42",
        newTitle = "Ôn Kotlin",
        newBody = "Flow, Room và WorkManager",
        newCommandId = "cmd-2"
    )

    assertEquals(1L, r1.sequence)
    assertEquals(2L, r2.sequence)
    assertNotEquals(r1.commandId, r2.commandId)
    assertEquals(
        "Flow và Room",
        Json.decodeFromString<ReplaceNotePayload>(
            dao.command("cmd-1")!!.payloadJson
        ).body
    )
    assertEquals(
        "Flow, Room và WorkManager",
        dao.note("local-note-42")!!.body
    )
}
```

Đoạn test giả định `dao` đã được khởi tạo bằng Room in-memory với note đầu vào `localRevision=0, lastAckedSequence=0` và import JUnit, `runTest`, `Json`, cùng extension `kotlinx.serialization.decodeFromString`. Đây là **fragment test**, không phải file test tự biên dịch độc lập khi chưa ghép setup.

### 30.3. ACK R1 không đổi bản local P2

```kotlin
@Test
fun ackR1DoesNotOverwriteR2LocalText() = runTest {
    // Setup: note đang ở localRevision=2, body=P2,
    // outbox chứa R1(seq1) và R2(seq2).
    dao.acknowledge(
        commandId = "cmd-1",
        acknowledgedEtag = "\"note-42-v8\""
    )

    val note = dao.note("local-note-42")!!
    assertEquals(
        "Flow, Room và WorkManager",
        note.body
    )
    assertEquals(2L, note.localRevision)
    assertEquals(1L, note.lastAckedSequence)
    assertNotNull(dao.command("cmd-2"))
    assertNull(dao.command("cmd-1"))
}
```

### 30.4. R2 chỉ chuẩn bị sau ACK R1

- Tạo R1(seq1), R2(seq2).
- Gọi `prepareNext(noteId)` → nhận R1, `ifMatch = v7`.
- Không ACK R1; lần gọi tiếp vẫn trả **R1**, không trả R2.
- ACK R1 với ETag v8.
- Gọi `prepareNext(noteId)` → nhận R2, `ifMatch = v8`.
- Retry R2 → `ifMatch` vẫn v8, không “nâng” lên một giá trị mới.

### 30.5. Lost ACK / server dedup

Tạo fake server với bảng `(accountId, commandId) -> recordedResult`:

1. R1 lần đầu áp dụng P1, tạo server v8, nhưng fake ném IOException sau commit.
2. Android giữ R1 READY.
3. Người dùng tạo R2/P2.
4. R1 retry cùng fingerprint; fake trả **cùng ACK v8**, không tăng version thành v9.
5. Sau ACK R1, R2 áp dụng, server thành v9.
6. Assert có **hai logical writes**, không phải ba, dù có ba HTTP attempts.

### 30.6. Crash ở điểm nhạy cảm

- Kill sau Room edit+enqueue nhưng trước `scheduleSync` → reconciliation vẫn tìm R1.
- Kill sau server commit R1 trước ACK local → retry giữ snapshot và server replay.
- Kill sau ACK R1 trước first send R2 → R2 vẫn ở `NEW` và được chuẩn bị từ ETag v8.
- Kill khi R2 READY → ETag của R2 được giữ trong DB.
- Kill khi `claimOwner` còn lease → sau hết hạn, worker có thể claim lại.

**Phân biệt:** một test unit với fake callback không thể tự chứng minh SQLite transaction bền vững; cần test Room thật/in-memory và một số test khởi động lại bằng file DB trên emulator nếu mục tiêu là process death.

## 31. Test lỗi, đồng thời và tài khoản

| Tình huống | Thiết lập | Assertion quan trọng |
|---|---|---|
| HTTP mất phản hồi | Server áp dụng R1, client timeout. | Retry R1 không đổi payload/key; server không áp dụng thêm. |
| R1 và R2 cùng một note | R1 đang bay, user lưu P2. | R2 có ID mới; R1 giữ P1; P2 không bị ACK R1 ghi đè. |
| Hai worker cùng đọc R1 | Chạy song song bằng fake. | Lease/unique work hạn chế overlap; server dedup vẫn bảo vệ. |
| 412 cho R1 | Server note đổi ngoài thiết bị. | Không gửi R2 theo ETag đoán; R1 được đánh dấu conflict. |
| 409 fingerprint | Cùng ID, payload khác cố tình. | Block, không tiếp tục retry/silent overwrite. |
| 401/403 | Credential hết hạn hoặc mất quyền. | Không dùng token account khác. |
| 429/503 | Fake server báo lỗi tạm thời. | Backoff hợp lý; outbox không bị xóa. |
| Process death | R1 đã gửi, ACK chưa lưu. | Room còn R1; retry an toàn và khôi phục thứ tự. |
| A → B → A | R1 thuộc phiên A cũ, B active. | Không mutate note của B; khôi phục A theo auth/policy. |
| R2 edit rồi R3 edit | R2 đang gửi, R3 enqueue. | R2 snapshot bất biến; ACK R2 không ghi đè P3. |
| Delete khi pending | R1/R2 rồi DELETE. | Không mất tombstone; policy ordering rõ. |
| Tạo ghi chú offline | POST R1 mất response, PATCH R2 chờ serverId. | Một note server; mapping ID đúng; R2 chỉ gửi sau ACK R1. |

Đừng chỉ assert “cuối cùng body = P2”; nếu thử lại R1 bằng P2 với key cũ nhưng fake server không có dedup, test cuối vẫn có thể tình cờ pass và che lỗi contract.

## 32. Quan sát hệ thống và đo hiệu năng

Các chỉ số có ích khi kiểm tra hàng đợi:

- Số command **pending/blocked** theo account (không đưa payload ra log).
- Thời gian từ edit local commit đến ACK server; phần trăm lệnh retry.
- Số attempt trên mỗi command; số response bị mất/timeout.
- Tỷ lệ `409` fingerprint mismatch — **bất thường nghiêm trọng** nếu client đóng băng payload đúng.
- Tỷ lệ `412` cần giải quyết xung đột.
- Tuổi lệnh lâu nhất trong outbox so với retention idempotency server.
- Trạng thái worker bị gián đoạn và khả năng khôi phục pending sau process death.
- Tần suất race khi enqueue trong lúc work cũ kết thúc.
- Tỷ lệ UI thông báo “Đã đồng bộ” khi thực tế còn pending — nên bằng 0.

**Không log `payloadJson`, tiêu đề/body ghi chú, access token hay nội dung response nhạy cảm** trong bản phát hành. Có thể ghi commandId đã che bớt, account scope đã ẩn hóa, trạng thái/HTTP status và số lần attempt.

### Giảm bùng nổ command khi người dùng gõ liên tục

Nếu app tạo R1 cho mỗi ký tự, outbox sẽ rất dài. Có thể:

1. Giữ text đang nhập trong UI/Draft RAM.
2. Checkpoint draft local trong Room theo debounce, riêng với outbox sync.
3. Chỉ tạo **command sync** ở một mốc rõ: người dùng nhấn Lưu, autosave kết thúc đợt nhập, hoặc kỳ coalescing hợp lệ.
4. Nếu gộp pending, chỉ tác động command **chưa từng dispatch** và thực hiện dưới transaction; đừng biến R1 đã gửi thành P2.
5. Đo số command/giây và độ trễ đồng bộ để chọn chính sách thay vì tùy tiện tăng debounce.

Đây là tối ưu lịch gửi; bất biến **R1 retry không đổi nội dung** vẫn giữ nguyên.

## 33. Những lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| R1 retry gửi body P2 | Worker đọc `NoteEntity` mới nhất thay vì command snapshot. | Lưu `payloadJson` trong outbox, gửi đúng bytes cũ. |
| Same key nhưng server trả 409 | Retry sử dụng payload hoặc If-Match khác lần đầu. | Freeze envelope trước first dispatch; kiểm tra test recorded attempts. |
| Retry tạo ghi chú mới | Tạo commandId mới cho mỗi HTTP attempt. | CommandId cấp một lần khi enqueue, server dedup. |
| R2 bị gửi trước R1 | Hai worker gửi song song cùng note. | FIFO theo note, sequence + ACK guard + claim. |
| R1 ACK làm UI về P1 | Upsert server DTO toàn bộ lên note local. | ACK chỉ metadata, giữ localRevision và body P2. |
| Worker chạy xong nhưng còn R2 | Race giữa KEEP enqueue và worker rời queue. | Reconciliation/handoff/unique work policy có test. |
| Worker mãi không chạy lại sau kill | Lệnh chỉ nằm trong RAM/WorkRequest Data. | Lưu outbox trong Room và đối soát lịch. |
| R1 được retry với ETag v8 | Code lấy ETag mới nhất mỗi attempt. | Persist `ifMatch` của command READY. |
| 412 bị coi là ACK | Client đoán server đã áp dụng khi chỉ thấy precondition fail. | Command status/dedup contract hoặc giải quyết conflict. |
| WorkManager retry lỗi 422 vô hạn | Không phân loại lỗi vĩnh viễn/tạm thời. | Block + thông báo người dùng. |
| Ghi note rồi crash trước insert R2 | Không dùng Room transaction. | Update note + insert command nguyên tử. |
| ACK và DELETE tách rời | Crash giữa update ETag và xóa command. | ACK trong transaction. |
| Offline lâu hơn retention | Server quên idempotency key. | Contract retention đủ dài hoặc lookup command. |
| App logout nhưng Worker A dùng token B | Command không có owner/worker đọc currentAccount tùy ý. | Scope theo account, gate/auth trước gửi và ACK. |
| Hai worker cùng lấy R1 | Thiếu claim/lease và unique work. | Serialize per-note; server dedup là fallback. |
| Đổi R1 thành R2 chỉ để giảm request | Coalescing payload đã dispatch. | Chỉ gộp command chưa từng gửi với policy nguyên tử. |
| Đã lưu local nhưng UI báo “Đã đồng bộ” | Dựa vào việc enqueue WorkManager. | Theo dõi `lastAckedSequence`/outbox, không chỉ job state. |

## 34. Bài tập thực hành

### Bài 1 — Nhận diện lệnh và attempt

Cho R1 có commandId `C1`, payload `{"body":"A"}` và `If-Match=v4`. Gửi lần đầu bị timeout. Người dùng sửa body thành “AB” và tạo R2. Lần retry R1 được phép thay những giá trị nào? R2 phải có command ID nào?

### Bài 2 — Lỗi trong hàm retry

```kotlin
suspend fun resend(oldId: String, noteId: String) {
    val latest = noteDao.readNote(noteId)!!
    api.patch(
        commandId = oldId,
        title = latest.title,
        body = latest.body
    )
}
```

Giải thích lỗi nếu người dùng đã sửa tiếp. Đề xuất truy vấn Room và field cần dùng thay cho `latest.title/body`.

### Bài 3 — Kết quả phản hồi bị mất

Server đã áp dụng R1 từ ETag v7 thành v8, nhưng Android không nhận ACK. Trong lúc đó R2 được enqueue. Hãy xác định thứ tự: retry R1, server xử lý duplicate, Room ghi ACK, R2 đóng băng If-Match, R2 first dispatch.

### Bài 4 — ACK không ghi đè

Room đang có body P2, localRevision 2, lastAckedSequence 0, outbox R1(P1)/R2(P2). Server trả ACK của R1 kèm body P1 và ETag v8. Những trường nào được thay trong Room? Những trường nào phải giữ nguyên?

### Bài 5 — Crash trước enqueue WorkManager

Người dùng lưu P1; transaction Room đã ghi note + R1. App chết trước khi gọi `enqueueUniqueWork`. Có mất dữ liệu không? Thiết kế cơ chế nào để R1 được gửi sau khi app khởi động lại?

### Bài 6 — Nguy cơ KEEP race

Worker vừa query thấy outbox rỗng, đồng thời người dùng enqueue R2 và gọi `enqueueUniqueWork(... KEEP ...)`. Vì sao R2 có thể chưa được xử lý? Nêu ít nhất hai cơ chế giúp tiến triển.

### Bài 7 — Idempotency trên server

Server nhận hai request cùng `commandId=C1`. Request thứ nhất có body P1, request thứ hai có body P2. Server nên làm gì? Nếu hai request cùng body P1 nhưng lần đầu đã commit và response mất thì nên làm gì?

### Bài 8 — 412 và phiên bản mới

R1 PATCH với If-Match v7 nhận `412` do thiết bị khác đã sửa thành v8. Có được đổi `R1.ifMatch` thành v8 rồi retry cùng C1 không? Hãy mô tả luồng xử lý đảm bảo không mất sửa đổi.

### Bài 9 — Tạo note offline

R1 là POST tạo ghi chú với `clientId=L1`, response mất sau khi server tạo `serverId=S1`. User sửa tiếp thành P2 và enqueue R2. Hãy nêu khi nào có thể gửi R2, và vì sao R1 retry vẫn phải POST P1 với C1.

### Bài 10 — Thiết kế test có điều khiển

Hãy lập ít nhất sáu assertion kiểm thử R1/R2 bằng Room in-memory và fake API: payload, commandId, If-Match, ACK, local body và phiên bản server cuối cùng.

## 35. Tự đối chiếu và lời giải gợi ý

**Bài 1.** Lần retry R1 giữ **C1, payload A và If-Match v4**. Chỉ thông tin vận hành như attempt count, thời điểm gửi hoặc credential cùng account có thể thay đổi. R2 cần command ID **C2 mới** và payload AB, không tái dùng C1.

**Bài 2.** Hàm dùng nội dung của note mới nhất, có thể là P2, để retry C1 vốn thuộc P1. Cần lấy `OutboxCommandEntity` theo `commandId=oldId` rồi gửi `payloadJson` và `ifMatch` đã đóng băng. Không dựng lại body từ NoteEntity.

**Bài 3.** Retry R1 với C1/P1/v7 → server dedup replay ACK v8 → Room ACK R1 **không đổi nội dung P2** → chuẩn bị R2 với v8 → gửi R2 bằng C2/P2/v8 → server ACK v9.

**Bài 4.** Cập nhật `lastAckedSequence=1` và `serverEtag=v8`; xóa đúng dòng R1. Giữ `title/body=P2`, `localRevision=2` và R2 pending. Không ghi server body P1 đè P2.

**Bài 5.** Edit+command đã commit cùng transaction nên P1/R1 vẫn trong Room. Lần khởi động tiếp theo, reconciliation truy vấn pending command và enqueue lại worker. Nếu không có reconciliation, command có thể bị bỏ quên dù dữ liệu vẫn an toàn.

**Bài 6.** `KEEP` có thể từ chối work mới khi work cũ còn RUNNING, trong lúc worker cũ đã đọc queue rỗng rồi kết thúc. Cách giải: drain/recheck, reconciliation lúc app start/sự kiện thích hợp, handoff có trạng thái DB, hoặc chuỗi unique work theo policy được kiểm thử và có giới hạn.

**Bài 7.** Cùng C1 nhưng P1/P2 khác fingerprint → lỗi `409` (theo contract ví dụ), không áp dụng P2. Cùng C1/P1 với lần đầu đã commit → trả lại kết quả/ACK đã ghi, không áp dụng lại và không tăng version lần nữa.

**Bài 8.** **Không.** R1 đã có envelope cố định; đổi If-Match nhưng giữ C1 vi phạm bất biến. Cần fetch server v8, giải quyết conflict/merge, kết thúc R1 theo policy và tạo lệnh mới với key khác cùng điều kiện version mới; xử lý R2 phụ thuộc R1 có chủ đích.

**Bài 9.** R2 chỉ gửi sau khi R1 được xác nhận và Room đã lưu `serverId=S1` cùng ETag. R1 retry vẫn gửi C1/clientId L1/P1 để server dedup, không tạo note thứ hai. R2 dùng C2 và PATCH vào S1 với ETag do R1 cấp.

**Bài 10.** Ví dụ assert: (1) R1 có snapshot P1; (2) R1 attempt 1 và 2 giống bytes/key/If-Match; (3) R2 có ID khác và P2; (4) R2 chưa gửi trước ACK R1; (5) ACK R1 giữ local body P2; (6) R2 bắt đầu với ETag v8; (7) server chỉ áp dụng hai logical writes, version kết thúc v9; (8) outbox trống và `lastAckedSequence=2` sau ACK cuối.

## 36. Checklist trước khi triển khai

- [ ] Phân biệt **command logic** với **network attempt** và WorkRequest ID.
- [ ] Mỗi lần người dùng phát hành sửa đổi mới có command ID mới.
- [ ] Snapshot payload R1 được ghi bền vững, không dựng lại từ note đang thay đổi.
- [ ] Khi retry R1, giữ nguyên commandId, method/URI, payload và If-Match đã đóng băng.
- [ ] Server bảo đảm dedup theo account/key/fingerprint, có retention hoặc lookup status phù hợp.
- [ ] Room transaction lưu nội dung mới **cùng INSERT outbox command**.
- [ ] R1 và R2 cùng note có sequence tăng, được xử lý đúng thứ tự.
- [ ] R2 chỉ đóng băng If-Match sau khi R1 được xác nhận/giải quyết.
- [ ] ACK R1 cập nhật ETag/ack sequence, **không ghi đè local body P2**.
- [ ] ACK metadata và DELETE command nằm trong một Room transaction.
- [ ] Coroutine cancellation không tự xóa command đã có thể được server nhận.
- [ ] Phân loại lỗi retry được/không được; 412/409 không bị coi là ACK.
- [ ] WorkManager chỉ là scheduler; outbox Room là nguồn lệnh bền vững.
- [ ] Có reconciliation cho lệnh pending khi enqueue bị gián đoạn hoặc rơi vào KEEP race.
- [ ] Có cơ chế tránh hai worker gửi cùng note đồng thời; khi cần có DB lease.
- [ ] Đồng bộ nhiều account có owner/credential/session gate, không gửi A bằng token B.
- [ ] Note mới offline dùng clientId ổn định; ACK POST gắn serverId mà không ghi đè sửa mới.
- [ ] Tác vụ DELETE giữ tombstone và quy tắc thứ tự rõ khi có lệnh pending.
- [ ] UI phân biệt saved local, pending sync, blocked conflict và synced.
- [ ] Test lost ACK, R1 retry identity, R2 new ID, race lúc ACK, restart, account switch.
- [ ] Không log payload ghi chú, token hoặc dữ liệu cá nhân trong bản phát hành.

## 37. Tổng kết

Quy tắc trung tâm của hàng đợi đồng bộ là: **R1 đã được tạo và có thể đã gửi thì retry R1 phải giữ nguyên nội dung, mã lệnh và điều kiện ghi; mỗi lần người dùng sửa tiếp phải tạo R2 với mã lệnh mới.** Nhờ vậy, server nhận biết duplicate của **cùng một ý định** và không nhầm một sửa đổi mới với việc truyền lại gói tin cũ.

Trong ứng dụng Android Kotlin/Jetpack Compose, **Room** lưu note hiện hành và outbox snapshot; **ViewModel/StateFlow** hiển thị nội dung mới ngay sau local commit; **WorkManager** thử gửi lại an toàn khi có mạng; còn **server idempotency + ETag** bảo vệ khỏi áp dụng lệnh trùng hoặc ghi đè sai phiên bản. Các Room transaction và bước kiểm tra ACK bảo đảm khi R1 hoàn tất, nội dung R2 vẫn còn nguyên, được gửi đúng thứ tự và không mất khi mất mạng hay tiến trình bị hủy.

