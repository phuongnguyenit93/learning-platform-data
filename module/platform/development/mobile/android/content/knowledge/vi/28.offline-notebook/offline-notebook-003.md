# Phân biệt dữ liệu chưa gửi, đã xác nhận và đang xung đột

Một ứng dụng **sổ tay ngoại tuyến** phải cho phép người dùng viết ghi chú ngay cả khi không có mạng. Với **Kotlin và Jetpack Compose**, giao diện có thể cập nhật tức thì từ **Room** thông qua **ViewModel/StateFlow**; **WorkManager** sẽ đồng bộ sau khi có điều kiện thích hợp. Nhưng khi người dùng bấm **Lưu**, điều gì đã thật sự xảy ra? Ghi chú chỉ nằm trong database trên thiết bị, đã được gửi lên server, hay đã được server **xác nhận lưu thành công**? Nếu thiết bị khác sửa cùng ghi chú trong lúc offline, bản nào được giữ?

Ba tình huống **chưa gửi**, **đã xác nhận** và **đang xung đột** phải có ý nghĩa rõ ràng trong mô hình dữ liệu và trên giao diện. Không thể dựa vào màu spinner, thời gian gần nhất nhấn nút Lưu hoặc việc WorkManager đã được enqueue để suy ra server đã ghi nhận thay đổi. Bài thuộc chương **Sổ tay ngoại tuyến** trình bày một vòng đời đồng bộ có thể phục hồi, dùng **Room + outbox bền vững + WorkManager + API có phiên bản** để không mất bản nháp và không ghi đè dữ liệu từ thiết bị khác một cách âm thầm.

## 1. Mục tiêu và giả định của tình huống

Sau bài học, bạn có thể:

1. Phân biệt **đã lưu cục bộ**, **chưa gửi**, **đang gửi**, **đã được server xác nhận** và **xung đột**, bao gồm trường hợp lỗi mạng nhưng không biết server đã nhận hay chưa.
2. Thiết kế `NoteEntity` cùng **outbox operation** để một lần sửa ghi chú và yêu cầu đồng bộ được ghi trong **cùng transaction Room**.
3. Dùng `localRevision` và `acknowledgedRevision` để không đánh dấu “đã đồng bộ” cho phiên bản mới khi server mới xác nhận phiên bản cũ.
4. Áp dụng **serverVersion/ETag**, `If-Match` và một **operation ID ổn định** để giảm nguy cơ ghi đè khi cập nhật đồng thời hoặc retry.
5. Xử lý lỗi HTTP 409/412 như **xung đột cần hòa giải**, phân biệt với timeout, offline, 401/403 và các lỗi không thể retry tự động.
6. Tổ chức UI Compose nhận state từ ViewModel, không thông báo “Đã đồng bộ” chỉ vì bản ghi Room đã được cập nhật.
7. Kiểm thử chuỗi mất mạng, server nhận yêu cầu nhưng client mất phản hồi, hai thiết bị sửa cùng ghi chú, đổi tài khoản và app bị hủy giữa chừng.

**Giả định học tập:** ghi chú `note-42` đã tồn tại trên server của tài khoản `acct-A`, hiện có `serverVersion = "v7"`. Thiết bị A đã tải ghi chú này vào Room, có `localRevision = 0`, `acknowledgedRevision = 0` và trạng thái `CONFIRMED`. Thiết bị B có thể sửa cùng bản ghi trên server bằng một phiên được phép khác. Các giá trị `v7`, `v8` là token phiên bản **minh họa**, không nhất thiết là số có thể tự tăng ở client. Trong bài, **chỉ cập nhật một ghi chú đã tồn tại**; tạo ghi chú mới cần một hợp đồng riêng cho ID mới và điều kiện tạo, được nêu ở phần mở rộng.

## 2. “Đã lưu” khác “đã đồng bộ”: đặt tên trạng thái chính xác

Người dùng có thể nhấn **Lưu** khi máy đang ở chế độ máy bay. Lệnh ghi Room thành công nghĩa là nội dung đã được **lưu trên thiết bị**, chứ không chứng minh server có bản đó. Một tác vụ WorkManager bắt đầu chạy cũng không đồng nghĩa HTTP request đã tới server. Ngay cả khi request được gửi, nếu timeout xảy ra sau khi server commit thì client **chưa biết kết quả** cho tới khi retry/đối soát.

| Trạng thái UI/nghiệp vụ | Sự thật có thể khẳng định | Điều chưa được khẳng định |
| --- | --- | --- |
| **Đã lưu trên thiết bị — Chưa gửi** (`PENDING`) | Room đã commit nội dung và outbox; có ý định đồng bộ. | Server chưa được xác nhận có thay đổi này. |
| **Đang gửi** (`SENDING`) | Một operation đã được worker nhận xử lý; HTTP có thể đang chạy. | Server có commit hay không, response có về hay không. |
| **Đã xác nhận** (`CONFIRMED`) | Server đã xác nhận **revision hiện tại** theo hợp đồng API; Room đã ghi nhận ACK phù hợp. | Không bảo đảm máy khác sẽ không sửa sau đó; không phải bảo đảm backup vĩnh viễn. |
| **Đang xung đột** (`CONFLICT`) | Server cho biết update dựa trên một phiên bản cũ/không đáp ứng điều kiện cập nhật; bản local cần hòa giải. | Không thể tự kết luận bản local hoặc bản server luôn đúng hơn. |
| **Tạm ngừng cần đăng nhập** | Operation chưa được gửi tiếp vì phiên không hợp lệ. | Không đồng nghĩa nội dung local đã mất hoặc có xung đột phiên bản. |
| **Lỗi tạm thời/chờ thử lại** | Thao tác đồng bộ chưa có ACK chắc chắn. | Không thể xem như “đã xác nhận” hoặc “xung đột”. |

Trong bài, bốn nhãn cốt lõi `PENDING, SENDING, CONFIRMED, CONFLICT` biểu diễn **tiến trình đồng bộ của thay đổi hiện tại**. Các lý do phụ như `OFFLINE`, `NEEDS_AUTH`, `RATE_LIMITED` có thể thuộc một trạng thái **vận chuyển/hoạt động worker** riêng, không bị ép thành `CONFLICT`. Trạng thái lỗi chỉ nên hiện khi có bằng chứng phù hợp.

### 2.1. Bốn bất biến quan trọng

1. **Local save là bước bền vững trước:** thay đổi ghi chú và ý định gửi (outbox) phải được commit cùng nhau. Nếu không có mạng, UI vẫn có thể nói **“Đã lưu trên thiết bị — Chờ đồng bộ”** sau khi transaction thành công.
2. **Không có ACK thì không xác nhận:** enqueue WorkManager, `Result.success()` của một worker chưa thực sự cập nhật server, hoặc timeout không thể tự nâng ghi chú lên `CONFIRMED`.
3. **ACK phải gắn với một revision cụ thể:** khi server xác nhận revision 1 nhưng người dùng đã sửa tiếp lên revision 2, state phải tiếp tục là `PENDING`, không được hiển thị “đã đồng bộ hết”.
4. **Conflict không xóa local draft:** khi backend trả 409/412 theo hợp đồng, ứng dụng phải giữ nội dung người dùng nhập và đưa ra lựa chọn hòa giải, không mặc định `@Upsert` dữ liệu server lên bản local rồi xóa phần chưa gửi.

### 2.2. Một sơ đồ trạng thái thực dụng

```text
          Người dùng sửa / Room commit
CONFIRMED ──────────────────────────────► PENDING
    ▲                                      │
    │                             Worker lấy operation
    │                                      ▼
    │                                   SENDING
    │                                      │
    │                        ┌─────────────┼─────────────┐
    │                        │             │             │
    │                    ACK thành      Lỗi mạng      409/412
    │                       công       / timeout     conflict
    │                        │             │             ▼
    │                        │             └──► Chờ retry / CONFLICT
    │                        │                    chưa ACK     │
    │                        ▼                                 │
    └──── nếu KHÔNG còn thay đổi mới                       Hòa giải
               │                                            │
               └── nếu có revision mới: PENDING ◄────────────┘
```

Hình trên giản lược các đường riêng cho lỗi đăng nhập, lỗi quyền đọc/ghi và tạo/xóa ghi chú. Sau khi hòa giải, một thao tác **mới** có thể vào `PENDING` với version nền mới; không phát lại một request xung đột cũ như thể điều kiện `If-Match` vẫn đúng.

## 3. Dòng thời gian: hai lần sửa offline, một ACK đến muộn

Khởi đầu server và Room đều chứa tiêu đề **“Kế hoạch”** với server version `v7`; localRevision và acknowledgedRevision đều bằng 0.

| Thời điểm | Hành động | Room | Outbox / Server | Nhãn UI đúng |
| --- | --- | --- | --- | --- |
| T0 | Bắt đầu có mạng, dữ liệu giống server. | rev=0, ack=0, base=v7 | Không có pending. | **Đã xác nhận** |
| T1 | Mất mạng; người dùng sửa thành “Kế hoạch A”. | rev=1, ack=0 | Operation `op-1` pending. | **Đã lưu trên thiết bị — Chưa gửi** |
| T2 | Người dùng sửa tiếp thành “Kế hoạch A bổ sung”. | rev=2, ack=0 | `op-1` và `op-2` pending. | **Chưa gửi** |
| T3 | Có mạng; worker gửi snapshot rev 1 với `If-Match: v7`. | rev=2, ack=0 | `op-1` sending. | **Còn thay đổi chờ đồng bộ** |
| T4 | Server xác nhận `op-1` và trả version `v8`. | rev=2, ack=1, base=v8 | Xóa `op-1` sau ACK; `op-2` vẫn pending. | **Chưa gửi** — không phải Confirmed |
| T5 | Worker gửi `op-2` với base version mới `v8`. | rev=2, ack=1 | `op-2` sending. | **Đang gửi** |
| T6 | Server xác nhận `op-2`, trả `v9`; Room commit ACK. | rev=2, ack=2, base=v9 | Không còn operation đang chờ. | **Đã xác nhận** |

**Không được cộng dồn các tình huống độc lập:** nếu thiết bị B sửa ghi chú trên server từ `v7` sang `v8` **trước T3**, thì việc A gửi `If-Match: v7` phải được server từ chối theo hợp đồng; A đi vào **CONFLICT**, không tự tiếp tục chuỗi T4–T6 như thể đã được ACK. Nếu API không hỗ trợ precondition/phiên bản đáng tin cậy, app chưa có bảo đảm chống ghi đè và cần bổ sung hợp đồng server.

### 3.1. Hai revision khác hai token server

- `localRevision` là số tăng đơn điệu **trong một bản ghi cục bộ** khi người dùng sửa.
- `acknowledgedRevision` là revision local cao nhất mà server **đã xác nhận** theo đúng chuỗi operation.
- `serverVersion` (hoặc strong ETag) do **server cấp** sau một cập nhật thành công, dùng làm điều kiện cho cập nhật kế tiếp.
- `operationId` là định danh **ổn định của một hành động đồng bộ**, phục vụ retry an toàn; không đồng nghĩa note ID hoặc revision.

Không tự suy `serverVersion = "v8"` bằng cách cộng 1 trong ứng dụng. Server có thể dùng ETag opaque, số nguyên, UUID hoặc định danh revision có cấu trúc riêng. Client lưu và gửi lại đúng token mà hợp đồng server trả.

## 4. Hợp đồng HTTP: version, điều kiện cập nhật và idempotency

Một API cập nhật ghi chú đã tồn tại có thể dùng:

```http
PATCH /v1/notes/note-42 HTTP/1.1
Authorization: Bearer <access-token-for-acct-A>
If-Match: "v7"
Idempotency-Key: op-1
Content-Type: application/json

{
  "title": "Kế hoạch A",
  "body": "Nội dung tại local revision 1"
}
```

Trong ví dụ, `"v7"` là ETag/conditional version **server đã cấp** từ lần đọc trước. Request cần được xác thực và ủy quyền cho tài khoản `acct-A`; trường account nếu có trong client **không thay** việc kiểm tra quyền ở backend.

Phản hồi sau khi server **đã commit** và xử lý operation:

```http
HTTP/1.1 200 OK
ETag: "v8"
Content-Type: application/json

{
  "id": "note-42",
  "serverVersion": "v8",
  "title": "Kế hoạch A"
}
```

**Hợp đồng backend phải ghi rõ:** khi nào response là bằng chứng commit, ý nghĩa của ETag và cách server xử lý `Idempotency-Key`. Nếu server trả **202 Accepted** cho một tác vụ bất đồng bộ, đó mới là **đã tiếp nhận yêu cầu**, chưa phải xác nhận ghi chú đã lưu; client cần endpoint/trạng thái kết quả cuối trước khi đánh dấu Confirmed.

### 4.1. Ánh xạ kết quả HTTP

| Kết quả | Ý nghĩa cho operation | Hành vi đề xuất |
| --- | --- | --- |
| `200/204` với hợp đồng xác nhận commit và server version mới | Đã được server nhận và áp dụng, hoặc là kết quả lặp được idempotency xác nhận. | Ghi ACK cho **operationId + localRevision** trong Room, không ghi đè draft mới. |
| `202` nếu server xử lý bất đồng bộ | Chưa biết đã commit cuối cùng. | Chờ/đối soát trạng thái operation, chưa Confirmed. |
| `409 Conflict` hoặc `412 Precondition Failed` | Version nền không khớp theo API. | Dừng tự động ghi đè, giữ local, đánh dấu CONFLICT, tải bản server để hòa giải. |
| `401 Unauthorized` | Phiên hết hạn/chưa xác thực. | Dừng đến khi có phiên phù hợp, không đổi thành Conflict. |
| `403 Forbidden` | Tài khoản không có quyền ghi. | Dừng, giữ bản local theo chính sách và hiển thị vấn đề quyền. |
| `404 Not Found` | Tài nguyên có thể đã xóa/không được nhìn thấy. | Đối soát theo chính sách quyền/xóa, không tự tạo lại bản ghi. |
| `429/503` | Tạm quá tải/không sẵn sàng. | Retry/backoff có kiểm soát, tôn trọng `Retry-After` khi API quy định. |
| `IOException`/timeout | Không biết request có tới/được commit chưa. | Retry **cùng operationId/payload/baseVersion**, dựa vào idempotency. |

HTTP 409/412 chỉ trở thành trạng thái **xung đột** khi server định nghĩa chúng là lỗi phiên bản/cạnh tranh dữ liệu. Một API có thể dùng mã khác; client cần bám sát **hợp đồng thực tế**. Không hiển thị response body chứa dữ liệu riêng tư khi người gọi không có quyền.

### 4.2. Server phải hỗ trợ lặp request an toàn

Tình huống nguy hiểm:

```text
Worker gửi op-1 (If-Match v7)
             │
             ▼
Server commit thành công, chuyển v7 → v8
             │
             X phản hồi bị mất / client timeout
             │
             ▼
Worker retry op-1 cùng payload, If-Match v7
             │
             ▼
Nếu server KHÔNG nhớ operationId, có thể trả 412
→ client hiểu nhầm là xung đột dù chính mình đã ghi thành công.
```

Để xử lý được, backend cần quy ước **idempotency**: một `operationId` được ràng buộc với danh tính, tài nguyên, nội dung và phạm vi thời gian lưu kết quả; retry cùng operation trả lại **kết quả đã commit** (hoặc trạng thái đối soát tương đương) thay vì thực thi lần nữa. Nếu cùng key nhưng payload khác, server phải từ chối. Thời gian giữ key và cách đối soát sau khi hết hạn là một phần của hợp đồng.

Nếu backend chưa hỗ trợ idempotency/tra cứu operation, app **không thể suy an toàn** giữa timeout sau commit và thay đổi của thiết bị khác chỉ bằng một ETag cũ. Khi đó cần bổ sung API hoặc quy trình đối soát có bằng chứng (ví dụ server lưu clientMutationId trong lịch sử thay đổi), không âm thầm kết luận đã đồng bộ.

## 5. Room: bản ghi hiện tại và outbox là hai đối tượng khác nhau

Một bảng `notes` chứa **nội dung mới nhất mà người dùng đang nhìn thấy trên thiết bị**. Một bảng `note_outbox` chứa **ảnh chụp từng thay đổi cần gửi**. Không chỉ lưu một boolean `isSynced` rồi cho worker đọc nội dung mới nhất không có version: nếu người dùng sửa lần nữa giữa lúc HTTP đang chạy, ta không còn biết **bản nào** đã được server xác nhận.

### 5.1. Entity ghi chú và các trường trạng thái

```kotlin
// com.example.notes.data.local.NoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index

object NoteSyncStatus {
    const val PENDING = "PENDING"
    const val SENDING = "SENDING"
    const val CONFIRMED = "CONFIRMED"
    const val CONFLICT = "CONFLICT"
}

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "syncState"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val acknowledgedRevision: Long,
    val serverVersion: String?,
    val syncState: String,
    val lastLocalEditMs: Long
)
```

Ý nghĩa mỗi trường:

- `(accountId, noteId)` là **khóa chính ghép**. Hai tài khoản có cùng `noteId` vẫn là hai bản ghi khác nhau; mọi DAO và worker phải dùng đủ cả cặp.
- `title/body` là **nội dung local mới nhất**; nếu đang pending hoặc conflict, không tự coi nó giống bản server.
- `localRevision` tăng mỗi khi người dùng sửa và Room commit thay đổi, không phụ thuộc đã có mạng hay chưa.
- `acknowledgedRevision` chỉ được nâng sau khi server xác nhận một operation tương ứng. Khi `localRevision > acknowledgedRevision`, vẫn còn thay đổi local chưa được ACK.
- `serverVersion` là **token phía server**, dùng cho lần cập nhật có điều kiện tiếp theo; một bản nháp local không tự thay token này.
- `syncState` phục vụ trạng thái toàn bản ghi. Cần kết hợp với outbox và trạng thái kết nối/ủy quyền để diễn đạt đầy đủ.
- `lastLocalEditMs` dành cho hiển thị/sắp xếp local, **không dùng thay** serverVersion hoặc quyết định bản chỉnh sửa nào có quyền ghi đè.

**Bất biến dữ liệu:** `0 <= acknowledgedRevision <= localRevision`. Khi `syncState = CONFIRMED`, phải có `acknowledgedRevision == localRevision` và **không còn operation chưa giải quyết** cho ghi chú. Hướng ngược lại không luôn đúng nếu dữ liệu metadata bị lỗi hoặc đang hòa giải; không đơn giản suy Confirmed chỉ từ việc hai số bằng nhau.

### 5.2. Outbox chứa snapshot của operation

```kotlin
// com.example.notes.data.local.NoteOutboxEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

object OutboxStatus {
    const val PENDING = "PENDING"
    const val SENDING = "SENDING"
    const val CONFLICT = "CONFLICT"
}

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(
            value = ["accountId", "noteId", "localRevision"],
            unique = true
        ),
        Index(value = ["accountId", "status"])
    ]
)
data class NoteOutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val status: String = OutboxStatus.PENDING,
    val baseServerVersion: String? = null
)
```

Đây là **snapshot nội dung lúc người dùng nhấn Lưu**, không phải tham chiếu tới `NoteEntity.title` có thể đổi sau đó. `operationId` được tạo một lần và giữ ổn định qua retry, crash/restart. `baseServerVersion` được điền khi operation chuẩn bị gửi lần đầu và phải **giữ nguyên nếu chính operation đó được retry**.

Ví dụ sau hai lần sửa:

| Bảng | Khóa | Giá trị |
| --- | --- | --- |
| `notes` | `(acct-A,note-42)` | title “Kế hoạch A bổ sung”, localRevision=2, acknowledgedRevision=0, serverVersion=v7 |
| `note_outbox` | `op-1` | localRevision=1, snapshot “Kế hoạch A”, status=PENDING |
| `note_outbox` | `op-2` | localRevision=2, snapshot “Kế hoạch A bổ sung”, status=PENDING |

Trong ví dụ **chưa có thao tác xóa**; vì vậy outbox không khai báo foreign key `CASCADE` tới `notes`. Nếu cần hỗ trợ xóa, hãy định nghĩa tombstone/operation delete riêng, tránh xóa bản ghi cha kéo theo việc **xóa luôn lệnh cần gửi lên server**.

### 5.3. DAO luôn giữ phạm vi tài khoản

```kotlin
// com.example.notes.data.local.NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun find(accountId: String, noteId: String): NoteEntity?

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    fun observe(accountId: String, noteId: String): Flow<NoteEntity?>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Update
    suspend fun update(note: NoteEntity): Int
}
```

```kotlin
// com.example.notes.data.local.NoteOutboxDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update

@Dao
interface NoteOutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: NoteOutboxEntity)

    @Update
    suspend fun update(operation: NoteOutboxEntity): Int

    @Query("""
        SELECT * FROM note_outbox
        WHERE accountId = :accountId AND noteId = :noteId
        ORDER BY localRevision ASC
        LIMIT 1
    """)
    suspend fun oldest(
        accountId: String,
        noteId: String
    ): NoteOutboxEntity?

    @Query("""
        SELECT * FROM note_outbox
        WHERE operationId = :operationId
        LIMIT 1
    """)
    suspend fun find(operationId: String): NoteOutboxEntity?

    @Query("""
        DELETE FROM note_outbox
        WHERE operationId = :operationId
    """)
    suspend fun remove(operationId: String): Int
}
```

Sắp theo `localRevision ASC` để gửi lần lượt **các snapshot theo đúng thứ tự cục bộ**. Đây là lựa chọn đơn giản và dễ đối chiếu; một sản phẩm có thể **gộp các thao tác pending chưa gửi** để tiết kiệm mạng, nhưng không được tùy tiện thay nội dung của operation **đã bắt đầu gửi** rồi tái sử dụng operationId cũ.

### 5.4. Database và transaction

```kotlin
// com.example.notes.data.local.NotebookDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, NoteOutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): NoteOutboxDao
}
```

Trong ứng dụng thật, database được tạo tại **application/DI scope**, không tạo trong Composable. Các thay đổi schema sau phát hành phải tăng version, xuất/lưu schema Room và có migration phù hợp để không mất dữ liệu offline. Đây là schema ví dụ mới, không có ý định chuyển đổi một database đang tồn tại trên máy người dùng.

## 6. Lưu offline trước, enqueue sau: một transaction nguyên tử

Khi người dùng sửa ghi chú, repository cần thực hiện **hai thao tác bất khả phân** trong Room: (1) cập nhật bản local và localRevision, (2) thêm outbox operation tương ứng. Không được lưu ghi chú xong rồi đợi mạng mới tạo operation, vì app có thể bị hệ thống hủy ở giữa và quên gửi thay đổi.

```kotlin
// com.example.notes.data.LocalEditsRepository.kt
package com.example.notes.data

import androidx.room.withTransaction
import com.example.notes.data.local.NoteOutboxEntity
import com.example.notes.data.local.NoteSyncStatus
import com.example.notes.data.local.NotebookDatabase
import java.util.UUID

class LocalEditsRepository(
    private val db: NotebookDatabase
) {
    suspend fun saveOffline(
        accountId: String,
        noteId: String,
        newTitle: String,
        newBody: String,
        nowMs: Long
    ): Long = db.withTransaction {
        require(accountId.isNotBlank() && noteId.isNotBlank())
        val notes = db.noteDao()
        val old = checkNotNull(notes.find(accountId, noteId)) {
            "Unknown note in current account"
        }
        val nextRevision = Math.addExact(old.localRevision, 1L)

        val changed = old.copy(
            title = newTitle,
            body = newBody,
            localRevision = nextRevision,
            lastLocalEditMs = nowMs,
            syncState = if (old.syncState == NoteSyncStatus.CONFLICT) {
                // Không âm thầm xóa conflict nếu người dùng gõ tiếp.
                NoteSyncStatus.CONFLICT
            } else {
                NoteSyncStatus.PENDING
            }
        )
        check(notes.update(changed) == 1)

        db.outboxDao().insert(
            NoteOutboxEntity(
                operationId = UUID.randomUUID().toString(),
                accountId = accountId,
                noteId = noteId,
                localRevision = nextRevision,
                titleSnapshot = newTitle,
                bodySnapshot = newBody
            )
        )
        nextRevision
    }
}
```

Nếu insert outbox ném lỗi, `withTransaction` rollback cả cập nhật note. UI **chỉ** hiển thị “Đã lưu trên thiết bị — Chưa gửi” sau khi hàm kết thúc thành công; nếu transaction thất bại (ví dụ hết dung lượng), phải báo **chưa lưu thành công** và giữ draft trong giao diện để người dùng thử lại.

**Lưu ý gọi WorkManager:** sau khi transaction hoàn thành, app có thể enqueue **unique work** để tiêu thụ outbox. Hai lời gọi enqueue gần nhau không được tạo thao tác server trùng vì outbox chứa operationId ổn định. Nếu app chết giữa lúc commit Room và enqueue WorkManager, **outbox vẫn còn**; cần một cơ chế khởi động lại/enqueue khi app mở hoặc một lịch đồng bộ định kỳ có điều kiện để không bỏ quên các operation pending.

### 6.1. “Đã lưu trên thiết bị” chỉ đúng sau khi Room commit

Một TextField Compose có thể phản ánh ký tự mới qua `remember` hoặc `StateFlow` ngay khi người dùng nhập, nhưng việc UI đã vẽ chữ **không phải bằng chứng dữ liệu bền**. Hãy phân biệt:

- **Draft trên màn hình:** đang nhập, chưa chắc đã ghi database.
- **Local saved/pending:** Room transaction của note + outbox đã commit.
- **Server confirmed:** operation đã có ACK và bản ghi Room đã được cập nhật trạng thái xác nhận.

Trong app có autosave, UI cần thể hiện `SavingLocally`/`LocalSaveFailed` bên cạnh sync state nếu người dùng có thể thoát màn ngay sau khi gõ. Không chỉ đổi text “Đã lưu” dựa vào callback của ô nhập.

## 7. Worker lấy operation, giữ điều kiện phiên bản và ACK đúng revision

Với một ghi chú, worker nên xử lý **từng operation theo localRevision tăng dần**. Lần đầu gửi `op-1` dùng serverVersion hiện đã được xác nhận là `v7`. Khi ACK `op-1` tạo serverVersion `v8`, worker mới gửi `op-2` dựa trên `v8`. Nếu server không cho phép hai update cùng bản ghi chạy song song, không được bắn đồng thời hai request cùng mang `If-Match: v7`.

### 7.1. Chuẩn bị operation trong transaction trước khi gửi HTTP

Một thao tác `prepareNext()` nên:

1. Truy vấn outbox **cũ nhất** của đúng cặp `(accountId,noteId)`.
2. Nếu không có operation, kết thúc chuỗi gửi (và chỉ đánh dấu Confirmed nếu các bất biến của note thỏa mãn).
3. Nếu operation có trạng thái `CONFLICT`, dừng cho tới khi người dùng hòa giải.
4. Nếu operation là `PENDING`, ghi `baseServerVersion` từ `NoteEntity.serverVersion` **và** đổi sang `SENDING` trong cùng transaction, trước khi mở kết nối.
5. Nếu operation đã ở `SENDING` do một worker cũ chết hoặc timeout, **reuse chính operationId, snapshot và baseServerVersion đã lưu**; không tạo lại operation ID hoặc lấy baseServerVersion mới tùy tiện.
6. Cập nhật trạng thái tổng của note thành `SENDING` chỉ khi operation đang gửi cũng là **revision local mới nhất**. Nếu người dùng đã sửa thêm, trạng thái note vẫn là `PENDING` vì còn thay đổi mới chưa gửi.

Mẫu mã cho bước chuẩn bị:

```kotlin
// com.example.notes.data.NoteSyncRepository.kt — phần chuẩn bị
package com.example.notes.data

import androidx.room.withTransaction
import com.example.notes.data.local.NoteOutboxEntity
import com.example.notes.data.local.NoteSyncStatus
import com.example.notes.data.local.NotebookDatabase
import com.example.notes.data.local.OutboxStatus

sealed interface NextOperation {
    data object Empty : NextOperation
    data object BlockedByConflict : NextOperation
    data class Ready(val operation: NoteOutboxEntity) : NextOperation
}

class NoteSyncRepository(
    private val db: NotebookDatabase
) {
    suspend fun prepareNext(
        accountId: String,
        noteId: String
    ): NextOperation = db.withTransaction {
        val outbox = db.outboxDao()
        val operation = outbox.oldest(accountId, noteId)
            ?: return@withTransaction NextOperation.Empty

        if (operation.status == OutboxStatus.CONFLICT) {
            return@withTransaction NextOperation.BlockedByConflict
        }

        val note = checkNotNull(db.noteDao().find(accountId, noteId))
        val prepared = when (operation.status) {
            OutboxStatus.PENDING -> {
                checkNotNull(note.serverVersion) {
                    "Update needs a known server version"
                }
                val updated = operation.copy(
                    status = OutboxStatus.SENDING,
                    baseServerVersion = note.serverVersion
                )
                check(outbox.update(updated) == 1)
                updated
            }
            OutboxStatus.SENDING -> {
                // Dùng chính request cũ để retry có idempotency.
                checkNotNull(operation.baseServerVersion)
                operation
            }
            else -> error("Unexpected operation state")
        }

        // Nếu người dùng đã tạo revision mới thì note vẫn PENDING.
        if (note.syncState != NoteSyncStatus.CONFLICT &&
            note.localRevision == prepared.localRevision
        ) {
            check(db.noteDao().update(
                note.copy(syncState = NoteSyncStatus.SENDING)
            ) == 1)
        }
        NextOperation.Ready(prepared)
    }

    // Hàm xác nhận/đánh dấu conflict sẽ được bổ sung ở mục 8 và 9.
}
```

**Lưu ý thực thi đồng thời:** mã này minh họa transition của **một consumer duy nhất cho mỗi ghi chú**. Nếu hai worker khác nhau gọi `prepareNext()` cùng lúc, chỉ đổi trạng thái thành `SENDING` chưa tạo một **lease/ownership lock** đủ để ngăn cả hai cùng gửi. Ứng dụng thật cần điều phối **unique work theo account+note**, tuần tự hóa tiêu thụ operation, và nếu có nhiều process/worker cạnh tranh thì một cơ chế claim/lease nguyên tử có owner, hạn dùng và recovery. Unique work giảm trùng lịch nhưng không thay mọi yêu cầu an toàn đồng thời; backend idempotency vẫn là hàng rào cuối cho retry.

### 7.2. Retrofit: request dùng snapshot chứ không đọc title mới nhất

```kotlin
// com.example.notes.data.remote.NotesApi.kt
package com.example.notes.data.remote

import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.Path

data class UpdateNoteRequest(
    val title: String,
    val body: String
)

data class UpdatedNoteResponse(
    val id: String,
    val serverVersion: String
)

interface NotesApi {
    @PATCH("v1/notes/{noteId}")
    suspend fun updateNote(
        @Path("noteId") noteId: String,
        @Header("If-Match") versionCondition: String,
        @Header("Idempotency-Key") operationId: String,
        @Body payload: UpdateNoteRequest
    ): UpdatedNoteResponse
}
```

Với ETag minh họa `"v7"`, header `If-Match` cần biểu diễn đúng **cú pháp ETag HTTP**, bao gồm dấu ngoặc kép nếu token server trả ở dạng đó. Không truyền một số revision local vào `If-Match`. Token có thể đã chứa định dạng header; việc serialize/deserialze phải dựa trên hợp đồng API. Ví dụ này giả định backend trả version token riêng trong JSON; một backend khác có thể lấy ETag ở **header response** và dùng Retrofit `Response<...>` để đọc header đó.

Tầng authentication phải chọn đúng credential cho **accountId của operation** và backend phải kiểm tra quyền. Không chỉ vì client có URI/noteId mà có quyền sửa ghi chú của tài khoản khác.

### 7.3. WorkManager xử lý các lỗi khác nhau

Worker nên gọi một use case đồng bộ có kết quả được phân loại, thay vì bắt mọi `Exception` rồi trả `Result.retry()`:

```kotlin
// com.example.notes.data.PushOneNoteChange.kt
package com.example.notes.data

// Hợp đồng use case minh họa; triển khai sẽ dùng repository + NotesApi.
sealed interface PushStepResult {
    data object AllDone : PushStepResult
    data object MorePending : PushStepResult
    data object RetryLater : PushStepResult
    data object ConflictNeedsResolution : PushStepResult
    data object SignInRequired : PushStepResult
    data object PermissionDenied : PushStepResult
}

interface PushOneNoteChange {
    suspend fun pushOne(
        accountId: String,
        noteId: String
    ): PushStepResult
}
```

Khi xử lý một request:

- Thành công có ACK: gọi transaction `confirmOperation()` ở mục 8 rồi trả `MorePending` nếu còn revision mới.
- Mất mạng/timeout: **giữ operation ở trạng thái có thể phục hồi với cùng operationId**, trả `RetryLater` cho WorkManager; UI vẫn phải biểu thị chưa được xác nhận.
- 409/412: gọi bước `markConflict()`, trả `ConflictNeedsResolution` và **không** retry vô hạn cùng precondition cũ.
- 401: ghi trạng thái chờ xác thực/refresh token, không cứ lặp một request với token hết hạn.
- 403: dừng và thông báo lỗi quyền; không được tự đổi account ID để gửi tiếp.
- Không có outbox: chỉ trả `AllDone` sau khi kiểm tra bất biến của note; không suy server đã được cập nhật từ việc queue rỗng nếu metadata đang bất nhất.

### 7.4. Một CoroutineWorker làm nhiệm vụ điều phối

```kotlin
// com.example.notes.sync.PushNoteWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.example.notes.data.PushOneNoteChange
import com.example.notes.data.PushStepResult
import kotlinx.coroutines.CancellationException

class PushNoteWorker(
    context: Context,
    parameters: WorkerParameters,
    private val push: PushOneNoteChange
) : CoroutineWorker(context, parameters) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()
        val noteId = inputData.getString("noteId")
            ?: return Result.failure()

        return try {
            when (push.pushOne(accountId, noteId)) {
                PushStepResult.AllDone -> Result.success()
                PushStepResult.MorePending,
                PushStepResult.RetryLater -> Result.retry()
                PushStepResult.ConflictNeedsResolution,
                PushStepResult.SignInRequired,
                PushStepResult.PermissionDenied -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

**Đây là khung giải thích**, chưa phải Worker cắm vào app để chạy trực tiếp: `WorkerFactory`/DI cần tạo `PushNoteWorker` vì constructor có dependency `push`; phương thức `pushOne` phải được triển khai, có cơ chế xử lý HTTP và ghi Room. Một Worker thực tế thường **xử lý nhiều operation liên tiếp trong cùng lần chạy** (giới hạn thời gian/số lượng hợp lý), hoặc enqueue công việc kế tiếp sau ACK. Ví dụ trả `Result.retry()` cả khi `MorePending` là cách đơn giản để không bỏ quên operation, nhưng có thể gây backoff không cần thiết; production nên xử lý tiếp ngay hoặc thiết kế nối công việc, tránh retry mãi mà không có tiến triển.

**Không báo `Result.success()` ngay sau enqueue hoặc sau một HTTP 202 chưa commit.** Thành công của một Worker chỉ nên nói rằng **phạm vi công việc được định nghĩa đã hoàn tất**. UI hiển thị Confirmed phải dựa trên ACK đã được ghi bền theo revision, không dựa trực tiếp vào trạng thái WorkManager.

## 8. Xử lý ACK: cập nhật serverVersion mà không xóa thay đổi mới

Đây là thao tác dễ làm sai nhất. Khi `op-1` (revision 1) được xác nhận, người dùng có thể đã sửa tiếp lên revision 2. Server version cần được cập nhật thành `v8` để gửi `op-2`, nhưng title/body mới nhất trong Room **phải giữ nguyên revision 2**.

### 8.1. Transaction xác nhận đúng operation

Đoạn sau là **hàm thành viên bổ sung** vào `NoteSyncRepository` ở mục 7; chỉ gọi khi response đã đáp ứng hợp đồng ACK:

```kotlin
// Bên trong class NoteSyncRepository
suspend fun confirmOperation(
    operationId: String,
    newServerVersion: String
): Boolean = db.withTransaction {
    require(newServerVersion.isNotBlank())
    val outbox = db.outboxDao()
    val operation = outbox.find(operationId)
        ?: return@withTransaction false // Đã xử lý/làm sạch.

    // Chỉ xác nhận operation thực sự đã gửi.
    check(operation.status == OutboxStatus.SENDING)
    val notes = db.noteDao()
    val current = checkNotNull(
        notes.find(operation.accountId, operation.noteId)
    )
    check(operation.localRevision <= current.localRevision)

    // Mô hình gửi TUẦN TỰ cho mỗi note, nên ACK đi đúng thứ tự.
    val newAcknowledged = maxOf(
        current.acknowledgedRevision,
        operation.localRevision
    )

    // Xóa operation đã ACK, vẫn giữ operation revision cao hơn.
    check(outbox.remove(operationId) == 1)
    val nothingLeft = outbox.oldest(
        operation.accountId, operation.noteId
    ) == null

    val fullyConfirmed =
        current.localRevision == newAcknowledged && nothingLeft

    check(notes.update(
        current.copy(
            serverVersion = newServerVersion,
            acknowledgedRevision = newAcknowledged,
            syncState = when {
                current.syncState == NoteSyncStatus.CONFLICT ->
                    NoteSyncStatus.CONFLICT
                fullyConfirmed -> NoteSyncStatus.CONFIRMED
                else -> NoteSyncStatus.PENDING
            }
        )
    ) == 1)
    true
}
```

Hàm chỉ thay **metadata ACK và trạng thái**, không copy `titleSnapshot/bodySnapshot` của operation cũ đè lên bản local hiện thời. Vì phần commit note/outbox nằm trong `db.withTransaction`, app chết giữa chừng thì cả hai thay đổi được rollback hoặc commit cùng nhau.

Giả sử:

```text
Trước ACK op-1:
    Room title="Kế hoạch A bổ sung"
    localRevision=2, acknowledgedRevision=0, serverVersion=v7
    Outbox=[op-1(rev1, SENDING), op-2(rev2, PENDING)]

Sau ACK op-1 (server trả v8):
    Room title="Kế hoạch A bổ sung"   ← KHÔNG bị ghi đè
    localRevision=2, acknowledgedRevision=1, serverVersion=v8
    syncState=PENDING
    Outbox=[op-2(rev2, PENDING)]

Sau ACK op-2 (server trả v9):
    Room localRevision=2, acknowledgedRevision=2
    serverVersion=v9, syncState=CONFIRMED
    Outbox=[]
```

Trong hệ thống có nhiều worker xử lý cùng note, cần bảo đảm ACK được áp **đúng thứ tự** hoặc có một giao thức mạnh hơn; không dùng `maxOf` như cách “chữa” response đến sai thứ tự. Nếu có thể nhận ACK ngoài thứ tự, thiết kế sequence/causal dependency và kiểm tra server version tương ứng từng operation thay vì giả định này.

### 8.2. Vì sao chỉ so sánh timestamp không đủ?

Một cách dễ nhầm là:

```kotlin
// Không đủ để xác nhận đồng bộ!
// if (note.updatedAtMs <= lastSyncFinishedAtMs) status = CONFIRMED
```

Đồng hồ thiết bị có thể sai, thời gian hoàn tất Worker khác thời điểm server commit, và người dùng có thể sửa nhiều lần trong cùng một mili giây. Chỉ một **ACK gắn operation ID/revision** mới đủ để đưa ra kết luận “thay đổi này đã được server nhận”.

### 8.3. Nếu app chết sau HTTP success nhưng trước Room ACK

Room chưa kịp lưu `newServerVersion`, outbox vẫn còn `op-1(SENDING,base=v7)`. Ở lần chạy kế tiếp, worker **gửi lại chính op-1** và backend idempotency trả lại kết quả v8. Khi đó client có thể commit ACK an toàn. Nếu tự tạo `op-1-new` với một operationId mới, server có thể coi đó là cập nhật mới, trả lỗi version hoặc áp thao tác lặp — vì thế tính ổn định của operationId là quan trọng.

**Không xóa outbox trước khi server commit/ACK được ghi bền**. Outbox chính là bằng chứng app còn việc phải làm sau một lần dừng đột ngột.

## 9. Đang xung đột: giữ cả bản local lẫn thông tin từ server

Giả sử cùng một ghi chú đang có version `v7` trên hai thiết bị:

```text
Server: "Kế hoạch", version=v7
          │
          ├── Thiết bị B sửa thành "Kế hoạch của B"
          │       Server chấp nhận → version=v8
          │
          └── Thiết bị A đang offline sửa thành "Kế hoạch A"
                  Outbox op-1, base=v7
                  Khi online gửi If-Match: "v7"
                             │
                             ▼
                  Server hiện là v8 → 412 Precondition Failed
                             │
                             ▼
                  Room giữ "Kế hoạch A", state=CONFLICT
                  Không tự thay bằng nội dung của B
```

Khi server báo lỗi điều kiện phiên bản, client **chưa nhận ACK cho operation local**. Đừng tăng `acknowledgedRevision` và đừng xóa outbox chỉ để “làm cho sạch hàng đợi”. Đánh dấu operation hiện tại và ghi chú là Conflict; các operation mới hơn của cùng ghi chú cũng phải **tạm dừng** cho tới khi giải quyết xong.

### 9.1. Ghi dấu conflict trong transaction Room

Hàm minh họa sau được thêm vào `NoteSyncRepository`. Nó không nạp dữ liệu server đè lên draft:

```kotlin
// Bên trong class NoteSyncRepository
suspend fun markVersionConflict(
    operationId: String
): Boolean = db.withTransaction {
    val outbox = db.outboxDao()
    val operation = outbox.find(operationId)
        ?: return@withTransaction false
    check(operation.status == OutboxStatus.SENDING)

    check(outbox.update(
        operation.copy(status = OutboxStatus.CONFLICT)
    ) == 1)

    val notes = db.noteDao()
    val current = checkNotNull(
        notes.find(operation.accountId, operation.noteId)
    )
    check(notes.update(
        current.copy(syncState = NoteSyncStatus.CONFLICT)
    ) == 1)
    true
}
```

Nếu người dùng tiếp tục gõ trong lúc Conflict, `LocalEditsRepository.saveOffline()` vẫn giữ state Conflict và có thể thêm snapshot mới vào outbox; **worker không gửi tiếp** cho đến khi có hành động hòa giải. Việc UI cho sửa tiếp hay chuyển thành read-only là quyết định sản phẩm, nhưng nội dung chưa đồng bộ không được bị mất.

### 9.2. Phải đọc bản server hiện tại để hòa giải

Sau khi phát hiện conflict, app cần gọi API đọc ghi chú với **phiên được phép** để nhận nội dung server và `serverVersion` mới. Tại thời điểm này cần phân biệt:

- **Bản local mới nhất:** `notes.title/body` trong Room, có thể đã gồm nhiều lần sửa khi offline.
- **Bản server hiện tại:** dữ liệu lấy qua API được xác thực, ví dụ title “Kế hoạch của B”, version `v8`.
- **Bản nền chung cuối cùng:** snapshot ở thời điểm `v7` nếu ứng dụng đã lưu phiên bản này. Dữ liệu nền giúp làm **three-way merge**, nhưng không tự có chỉ vì còn một ETag.

Không dùng `@Upsert(serverNote)` trực tiếp vào bản Room đang Conflict; hành động đó có thể xóa mất thay đổi local. Có thể lưu **ConflictSnapshot** ở bảng riêng hoặc trong một cơ chế bền vững nếu cần giữ trạng thái so sánh sau process death. Không nhầm server snapshot với `NoteEntity` đang chứa bản local chưa gửi.

### 9.3. Các lựa chọn hòa giải có chủ đích

| Người dùng chọn | Cách xử lý an toàn | Điều phải tránh |
| --- | --- | --- |
| **Giữ bản trên server** | Xác nhận bỏ bản local chưa gửi; dừng worker/operation liên quan, xóa outbox đã bị bỏ có kiểm soát, thay nội dung local bằng snapshot server và thiết lập **baseline revision mới**. | Đánh dấu “server đã ACK revision local bị bỏ”; thực tế người dùng đã **discard**, không phải sync. |
| **Giữ bản local** | Nạp server version hiện hành, tạo **operation mới và operationId mới**, nội dung local được người dùng xác nhận, điều kiện cập nhật dựa trên server version mới. | Gửi lại operationId cũ đang Conflict hoặc bỏ `If-Match` để cưỡng bức ghi đè. |
| **Hợp nhất** | Cho xem hai (hoặc ba) bản, người dùng chọn cách kết hợp; lưu kết quả hợp nhất thành **thay đổi local mới**, tạo operation mới dựa trên version server hiện tại. | Ghép chuỗi tự động gây mất đoạn văn mà không thông báo. |
| **Để sau** | Giữ nguyên local draft, outbox và conflict metadata; UI vẫn nhắc chưa đồng bộ. | Tiếp tục retry cùng phiên bản cũ không giới hạn. |

**Làm rõ khái niệm baseline:** nếu người dùng **bỏ** các thay đổi chưa gửi để nhận bản server v8, ứng dụng có thể tạo **lineage/baseline mới** (ví dụ reset cặp revision local/ack của phiên bản mới sau khi xóa outbox và ngừng worker cũ). Việc reset đó phải được ghi nhận là **discard có chủ đích**, không phải chứng cứ server đã ACK các revision bị bỏ. Nếu cần audit lâu dài, giữ lịch sử discard/lineage riêng. Với phương án merge/giữ local, những operation cũ xung đột phải được đóng hoặc thay bằng operation mới dưới một quy trình có transaction; worker cũ không được còn chạy song song.

### 9.4. Xóa ở server cũng cần hòa giải

Server có thể trả 404 vì ghi chú đã bị xóa, vì tài khoản không có quyền nhìn thấy hoặc theo chính sách che giấu tài nguyên. Không tự **tạo lại** ghi chú trên server chỉ vì local còn một snapshot. Có thể hiển thị thông báo “Không thể đồng bộ ghi chú này”, cho phép người dùng giữ/xuất bản local hoặc chọn tạo bản ghi mới **bằng hành động rõ ràng** với ID/hợp đồng tạo thích hợp. Chính sách quyền đọc/ghi do backend quyết định.

## 10. ViewModel và Compose: hiển thị điều đã biết, không suy diễn

UI cần diễn đạt **trạng thái lưu cục bộ** tách khỏi **trạng thái đồng bộ**. Một trạng thái `PENDING` không phải lỗi nếu người dùng đang offline; một trạng thái `CONFIRMED` cũng không có nghĩa người dùng vừa gõ ký tự mới đã được lưu nếu local save còn đang chạy.

### 10.1. Ánh xạ trạng thái domain thành thông báo

```kotlin
// com.example.notes.ui.NoteSyncLabel.kt
package com.example.notes.ui

import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NoteSyncStatus

data class NoteSyncLabel(
    val text: String,
    val needsResolution: Boolean
)

fun syncLabel(note: NoteEntity): NoteSyncLabel =
    when (note.syncState) {
        NoteSyncStatus.CONFIRMED ->
            if (note.localRevision == note.acknowledgedRevision) {
                NoteSyncLabel("Đã xác nhận trên máy chủ", false)
            } else {
                // Metadata bất nhất: không tự khẳng định đã xác nhận.
                NoteSyncLabel("Còn thay đổi chưa được xác nhận", false)
            }
        NoteSyncStatus.PENDING ->
            NoteSyncLabel("Đã lưu trên thiết bị — Chờ đồng bộ", false)
        NoteSyncStatus.SENDING ->
            NoteSyncLabel("Đang đồng bộ — Chưa được xác nhận", false)
        NoteSyncStatus.CONFLICT ->
            NoteSyncLabel("Có xung đột — Cần xem hai phiên bản", true)
        else ->
            NoteSyncLabel("Chưa xác định trạng thái đồng bộ", false)
    }
```

Đây là mapping **được dùng sau khi Room đã ghi metadata đáng tin cậy**. Nếu UI thu thập `Flow` của note mà còn có một outbox không được khôi phục do lỗi metadata, cần có bước kiểm tra lại bất biến từ repository; không biến một trường string đơn lẻ thành bằng chứng server đã nhận tất cả.

### 10.2. Trạng thái màn hình đến từ Room Flow

```kotlin
// com.example.notes.ui.NoteDetailViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.LocalEditsRepository
import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NotebookDatabase
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteDetailViewModel(
    private val accountId: String,
    private val noteId: String,
    db: NotebookDatabase,
    private val edits: LocalEditsRepository,
    private val scheduleSync: suspend (String, String) -> Unit
) : ViewModel() {
    val note: StateFlow<NoteEntity?> =
        db.noteDao().observe(accountId, noteId)
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                null
            )

    private val _saveMessage = MutableStateFlow<String?>(null)
    val saveMessage: StateFlow<String?> = _saveMessage.asStateFlow()

    fun saveTitleAndBody(title: String, body: String) {
        viewModelScope.launch {
            try {
                _saveMessage.value = "Đang lưu trên thiết bị"
                edits.saveOffline(
                    accountId, noteId, title, body,
                    System.currentTimeMillis()
                )
                _saveMessage.value =
                    "Đã lưu trên thiết bị; chưa được máy chủ xác nhận"
                try {
                    scheduleSync(accountId, noteId)
                } catch (schedulingError: Exception) {
                    // Outbox vẫn còn bền trong Room.
                    // App cần cơ chế reconcile để enqueue lại.
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (saveError: Exception) {
                _saveMessage.value =
                    "Không lưu được trên thiết bị; hãy thử lại"
            }
        }
    }
}
```

ViewModel nhận `accountId` từ **phiên đã xác thực**, không từ một tham số tùy ý trong deep link. Nếu account đổi, cần **hủy owner/stream cũ và tạo scope mới**, không giữ ViewModel tài khoản A cho B chỉ vì hai ghi chú có cùng `noteId`. Tầng thực tế cần xử lý lỗi scheduler với ghi log an toàn và cơ chế tái enqueue outbox; catch rồi bỏ qua chỉ là bước minh họa việc không làm mất local save.

### 10.3. Component Compose không nắm quyền quyết định ACK

```kotlin
// com.example.notes.ui.NoteSyncStatusCard.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSyncStatusCard(
    viewModel: NoteDetailViewModel,
    onResolveConflict: () -> Unit
) {
    val note by viewModel.note.collectAsStateWithLifecycle()
    val saveMessage by viewModel.saveMessage.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (note == null) {
            Text("Đang tải ghi chú hoặc ghi chú không tồn tại")
        } else {
            val label = syncLabel(note!!)
            Text(
                note!!.title,
                style = MaterialTheme.typography.titleLarge
            )
            Text(label.text)
            if (label.needsResolution) {
                Text("Bản trên thiết bị vẫn được giữ.")
                Button(onClick = onResolveConflict) {
                    Text("Xem và giải quyết xung đột")
                }
            }
        }
        saveMessage?.let { Text(it) }
    }
}
```

Trong app hoàn chỉnh, màn hình Editor còn cần ô nhập, hành động Lưu và nút thử đồng bộ; card này cố ý chỉ minh họa **nhãn trạng thái**. Cần phân biệt state `Loading` với `NotFound` thay vì gộp chung như snippet nhỏ; với tệp riêng tư, cần quản lý quyền và session trước khi hiển thị nội dung.

### 10.4. Thông điệp nào không nên dùng?

| Câu thông báo dễ gây hiểu lầm | Vì sao sai | Câu phù hợp hơn |
| --- | --- | --- |
| “Đã đồng bộ” ngay sau `Room.insert/update`. | Chỉ mới lưu local. | “Đã lưu trên thiết bị — Chờ đồng bộ”. |
| “Đã gửi thành công” sau `WorkManager.enqueue`. | Work chưa chạy. | “Đã lên lịch đồng bộ”. |
| “Server đã nhận” khi HTTP timeout. | Có thể commit hoặc chưa; chưa có ACK. | “Chưa xác nhận được kết quả; sẽ thử lại an toàn”. |
| “Đã đồng bộ hết” sau ACK rev1 khi local rev2. | Vẫn còn rev2 pending. | “Đã xác nhận bản trước; còn thay đổi mới”. |
| “Lỗi mạng” khi nhận 412. | Đây là lỗi version/concurrent edit. | “Có xung đột với bản trên máy chủ”. |
| “Đã cập nhật lên bản mới nhất” sau khi tự overwrite local bằng server. | Có thể xóa bản nháp người dùng. | “Cần chọn bản giữ lại hoặc hợp nhất”. |

## 11. Vòng đời nhiều tài khoản, nhiều cửa sổ và các loại thay đổi khác

### 11.1. Outbox phải mang phạm vi tài khoản

Nếu tài khoản `acct-A` và `acct-B` đều có ghi chú tên `note-42`, chỉ một `noteId` là không đủ để chọn dữ liệu cần gửi. Các entity Room, key của work và session phải xét đến **cả tài khoản lẫn ghi chú**:

```text
Room:
    Note(acct-A, note-42)  → outbox của acct-A
    Note(acct-B, note-42)  → outbox của acct-B

WorkManager:
    operation A cần credential/quyền của acct-A
    operation B cần credential/quyền của acct-B

Backend:
    authorization thực thi MỖI request theo identity thực tế
```

Khi người dùng đăng xuất A và chuyển sang B:

1. **Không** gửi operation của A bằng token B chỉ vì biến `currentAccount` đã đổi.
2. Nếu A không còn phiên hợp lệ, dừng hoặc trì hoãn công việc A cho tới khi người dùng đăng nhập lại/cho phép theo chính sách; không coi đây là version conflict.
3. Không xóa mù Room/outbox của A nếu còn ghi chú chỉ tồn tại offline và người dùng chưa được cảnh báo về nguy cơ mất dữ liệu.
4. Cần đổi phạm vi ViewModel/Flow/Compose để B không thấy bản nháp, lỗi hoặc trạng thái đồng bộ của A.
5. Tên unique work và operation metadata nên tách theo account, nhưng không đưa token truy cập hoặc nội dung ghi chú vào tên work, log và analytics.

**Backend vẫn phải xác thực và ủy quyền**, ngay cả khi ứng dụng đã lọc dữ liệu trong Room. Khóa chính ghép chỉ bảo vệ tính nhất quán cục bộ và làm giảm lỗi truy vấn nhầm, không phải hàng rào bảo mật cuối cùng.

### 11.2. Hai màn hình cùng sửa một ghi chú

Trong chế độ nhiều cửa sổ, có thể có hai ViewModel cùng mở `(acct-A,note-42)`. Mỗi màn có bản nháp riêng nhưng cùng quan sát bản commit Room. Khi cả hai bấm Lưu:

- `saveOffline()` dùng Room transaction để tăng revision theo dữ liệu vừa đọc; hai lần ghi sẽ được tuần tự hóa theo transaction database.
- Không dùng một `localRevision` chỉ giữ trong ViewModel rồi cả hai cùng tính `old+1` từ snapshot stale.
- UI nên hiển thị thay đổi đã commit từ cửa sổ kia và hỏi xử lý nếu draft đang nhập dựa trên dữ liệu cũ.
- **Xung đột cục bộ giữa hai editor** và **xung đột server giữa hai thiết bị** là hai vấn đề khác nhau. Local revision/outbox giúp nhận diện lịch sử cục bộ; serverVersion/If-Match giúp tránh ghi đè phiên bản server.

Nếu ứng dụng cần tránh overwriting giữa hai cửa sổ ngay tại bước lưu Room, có thể bổ sung `expectedLocalRevision` vào thao tác `UPDATE ... WHERE localRevision = :expectedRevision` và trả kết quả xung đột UI. Transaction không tự quyết định bản nháp nào có ưu tiên nếu cả hai ViewModel cùng sửa dựa trên một baseline.

### 11.3. Tạo và xóa ghi chú cần hợp đồng riêng

Bài dùng `PATCH` trên ghi chú **đã tồn tại**, vì vậy `prepareNext()` yêu cầu `serverVersion` khác null. Với một ghi chú mới tạo hoàn toàn offline, serverVersion có thể chưa tồn tại; cần thiết kế:

- **CREATE** có client-generated ID/operationId ổn định và điều kiện chống trùng (ví dụ PUT + `If-None-Match: *` khi API hỗ trợ, hoặc POST + idempotency key).
- Phản hồi xác nhận server ID/version và quy tắc ánh xạ ID local nếu server cấp ID mới.
- **DELETE** có tombstone/outbox operation riêng; không xóa hàng Room cùng outbox bằng cascade trước khi server xác nhận thao tác xóa.
- Nếu CREATE đã gửi thành công nhưng response thất lạc, retry cùng operationId phải đối soát được kết quả tạo; không tạo ra hai bản ghi trùng trên server.

Những operation này có thể cùng dùng triết lý **PENDING → SENDING → CONFIRMED/CONFLICT**, nhưng cần snapshot/hợp đồng API tương ứng với loại hành động; không đổi code PATCH của bài thành DELETE/CREATE chỉ bằng cách sửa URL.

### 11.4. Đồng bộ đẩy và đồng bộ kéo không thể thay nhau

Outbox xử lý chiều **thiết bị → server**. Sau khi server xác nhận, người dùng có thể tiếp tục sửa ghi chú trên một thiết bị khác. Để nhận dữ liệu từ **server → thiết bị**, app cần một luồng pull/refresh/delta sync riêng có version, tombstone và quy tắc ghép với local pending:

- Nếu local không còn thay đổi pending, có thể áp bản server mới hợp lệ theo transaction và reset baseline đồng bộ.
- Nếu local có outbox chưa xác nhận, **không upsert bản server trực tiếp lên note local**; kiểm tra version và hòa giải/merge nếu cần.
- Pagination cursor của danh sách ghi chú **không mặc nhiên** là change token cho delta sync; một feed đồng bộ cần hợp đồng thể hiện cập nhật, xóa và thứ tự thay đổi riêng.
- WorkManager chỉ điều phối chạy theo điều kiện hệ thống, không bảo đảm dữ liệu server luôn mới nhất khi UI được vẽ.

## 12. Kiểm thử Room: ACK revision cũ không xác nhận revision mới

Unit test quy tắc hiển thị nên được bổ sung bằng **instrumented test Room** để chứng minh transaction và outbox thực sự giữ dữ liệu khi các sự kiện xen nhau. Ví dụ test tạo database in-memory độc lập với database người dùng:

```kotlin
// src/androidTest/.../NotebookSyncStateTest.kt
package com.example.notes.data

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NoteSyncStatus
import com.example.notes.data.local.NotebookDatabase
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookSyncStateTest {
    private lateinit var db: NotebookDatabase
    private lateinit var edits: LocalEditsRepository
    private lateinit var sync: NoteSyncRepository

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()
        edits = LocalEditsRepository(db)
        sync = NoteSyncRepository(db)
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun oldAckDoesNotConfirmNewerLocalEdit() = runTest {
        db.noteDao().insert(
            NoteEntity(
                accountId = "acct-A",
                noteId = "note-42",
                title = "Kế hoạch",
                body = "",
                localRevision = 0,
                acknowledgedRevision = 0,
                serverVersion = "v7",
                syncState = NoteSyncStatus.CONFIRMED,
                lastLocalEditMs = 0
            )
        )

        edits.saveOffline(
            "acct-A", "note-42",
            "Kế hoạch A", "Nội dung rev 1", 1000
        )
        edits.saveOffline(
            "acct-A", "note-42",
            "Kế hoạch A bổ sung", "Nội dung rev 2", 2000
        )

        val first = sync.prepareNext("acct-A", "note-42")
            as NextOperation.Ready
        assertEquals(1L, first.operation.localRevision)
        assertEquals("v7", first.operation.baseServerVersion)
        assertTrue(sync.confirmOperation(
            first.operation.operationId, "v8"
        ))

        val afterFirst = db.noteDao()
            .find("acct-A", "note-42")!!
        assertEquals(2L, afterFirst.localRevision)
        assertEquals(1L, afterFirst.acknowledgedRevision)
        assertEquals("Kế hoạch A bổ sung", afterFirst.title)
        assertEquals("v8", afterFirst.serverVersion)
        assertEquals(NoteSyncStatus.PENDING, afterFirst.syncState)

        val second = sync.prepareNext("acct-A", "note-42")
            as NextOperation.Ready
        assertEquals(2L, second.operation.localRevision)
        assertEquals("v8", second.operation.baseServerVersion)
        assertTrue(sync.confirmOperation(
            second.operation.operationId, "v9"
        ))

        val final = db.noteDao().find("acct-A", "note-42")!!
        assertEquals(2L, final.acknowledgedRevision)
        assertEquals("v9", final.serverVersion)
        assertEquals(NoteSyncStatus.CONFIRMED, final.syncState)
        assertEquals(null, db.outboxDao().oldest(
            "acct-A", "note-42"
        ))
    }
}
```

Điểm kiểm tra then chốt: sau ACK rev 1, `acknowledgedRevision=1` trong khi `localRevision=2` và Room vẫn giữ title của rev 2; **không** có trạng thái Confirmed sớm. Sau ACK rev 2, outbox rỗng và state mới là Confirmed. Bài test chỉ mô phỏng việc **server đã trả ACK hợp lệ** bằng cách gọi `confirmOperation()`; nó không xác minh backend thực tế có kiểm tra `If-Match`/idempotency đúng hay không.

### 12.1. Test conflict không làm mất bản local

Bổ sung một test độc lập:

```kotlin
@Test
fun conflictKeepsLocalDraftAndOutbox() = runTest {
    db.noteDao().insert(
        NoteEntity(
            "acct-A", "note-42", "Bản gốc", "",
            0, 0, "v7", NoteSyncStatus.CONFIRMED, 0
        )
    )
    edits.saveOffline(
        "acct-A", "note-42", "Bản sửa trên máy A",
        "Chưa gửi", 1000
    )
    val pending = sync.prepareNext("acct-A", "note-42")
        as NextOperation.Ready

    assertTrue(sync.markVersionConflict(
        pending.operation.operationId
    ))
    val note = db.noteDao().find("acct-A", "note-42")!!
    assertEquals("Bản sửa trên máy A", note.title)
    assertEquals(NoteSyncStatus.CONFLICT, note.syncState)
    assertEquals(0L, note.acknowledgedRevision)
    assertEquals("v7", note.serverVersion)
    assertEquals(
        NextOperation.BlockedByConflict,
        sync.prepareNext("acct-A", "note-42")
    )
}
```

Đây là một method **thêm vào lớp `NotebookSyncStateTest`** (nơi có `db/edits/sync` và các import trên), không phải một tệp chạy độc lập. Với test thực tế cần dùng version Room, AndroidX Test và coroutines-test tương thích, cũng như cấu hình runner/Gradle của project.

### 12.2. Test trạng thái UI bằng hàm thuần

Vì `syncLabel()` là hàm thuần, có thể unit test với một `NoteEntity` đại diện:

```kotlin
// src/test/.../NoteSyncLabelTest.kt
package com.example.notes.ui

import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NoteSyncStatus
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteSyncLabelTest {
    @Test
    fun pendingCannotBePresentedAsConfirmed() {
        val note = NoteEntity(
            "acct-A", "note-42", "Bản nháp", "",
            2, 1, "v8", NoteSyncStatus.PENDING, 1000
        )
        assertFalse(syncLabel(note).text.contains("Đã xác nhận"))
    }

    @Test
    fun conflictMustOfferResolution() {
        val note = NoteEntity(
            "acct-A", "note-42", "Bản máy A", "",
            1, 0, "v7", NoteSyncStatus.CONFLICT, 1000
        )
        assertTrue(syncLabel(note).needsResolution)
    }
}
```

Test UI thuần không cần server/WorkManager, nhưng cũng không đủ để kết luận các transaction và API đúng. Một bộ kiểm thử tốt có **nhiều tầng**: hàm mapping, Room transaction/outbox, HTTP contract với fake server, backend authorization/concurrency, rồi kiểm thử Android thực tế.

## 13. Ma trận kiểm thử các tình huống đồng bộ thực tế

| Ca | Điều kiện ban đầu và sự kiện | Kỳ vọng chính |
| --- | --- | --- |
| A — Offline lần đầu | Server v7, local rev 0; sửa thành rev 1 khi airplane mode. | Room lưu và outbox có op-1; UI **Pending**. |
| B — Hai lần sửa offline | Tạo rev 1 và rev 2 trước khi gửi. | Hai snapshot riêng, thứ tự rõ, không mất bản rev 2. |
| C — ACK cũ về muộn | Server ACK rev 1 khi local đã rev 2. | ack=1, local=2, base server mới; **không Confirmed**. |
| D — ACK cuối | Sau C, server ACK rev 2. | ack=2, local=2, outbox rỗng, **Confirmed**. |
| E — Timeout trước khi server nhận | Worker không có ACK. | Giữ operationId/snapshot, retry có idempotency, vẫn chưa xác nhận. |
| F — Server commit nhưng response mất | Server đã chuyển v7→v8, client timeout. | Retry **cùng operationId** trả ACK cũ, không tạo cập nhật kép. |
| G — Thiết bị B sửa trước | Server v8 của B, A gửi If-Match v7. | Backend 412/409, Room A **Conflict**, giữ local. |
| H — Người dùng chọn giữ server | A đang Conflict, user xác nhận bỏ local. | Dừng tác vụ cũ, rebaseline từ bản server, không ghi nhận ACK giả. |
| I — Người dùng giữ local | A đang Conflict, xem bản server v8. | Tạo operation **mới** dựa version v8; chỉ Confirmed sau ACK mới. |
| J — 401 khi worker chạy | A đã logout hoặc token hết hạn. | Chờ phiên phù hợp, không gửi với token B, không gọi là Conflict. |
| K — 403 khi worker chạy | Tài khoản A bị thu hồi quyền ghi. | Dừng, giữ bản local cho xử lý phù hợp, không retry vô hạn. |
| L — Xóa trên server | A pending, note bị xóa trên server. | Không tự tạo lại; yêu cầu quyết định nghiệp vụ và quyền. |
| M — Process chết sau commit Room | Đã lưu outbox nhưng chưa enqueue WorkManager. | Khi app khởi động lại, outbox được phát hiện và enqueue lại. |
| N — Process chết sau HTTP ACK | Server đã commit, Room chưa lưu ACK. | Reuse operationId/base/snapshot để đối soát, không ghi đè local mới. |
| O — Hai worker trùng | Hai worker cố xử lý cùng op. | Điều phối/lease và idempotency chống nhân đôi; không ACK sai thứ tự. |
| P — Hai cửa sổ cùng sửa | Hai ViewModel cùng note trên một thiết bị. | Ghi local có thứ tự/kiểm tra local revision, không mất draft âm thầm. |
| Q — Đổi tài khoản | Outbox A còn pending, UI chuyển sang B. | Không rò dữ liệu A, không sync A bằng credential B. |
| R — Mạng ổn nhưng server trả 202 | Tác vụ được nhận, chưa commit. | Không Confirmed trước khi đối soát hoàn thành. |
| S — App được cài bản mới | Room có outbox từ version schema trước. | Migration bảo toàn note, operationId và trạng thái pending/conflict. |

### 13.1. Test HTTP contract bằng fake server

Với một test server (hoặc kiểm thử integration backend), nên xác nhận:

1. PATCH với `If-Match: "v7"` khi server đang v7 sẽ được áp **một lần**, server trả version mới.
2. Gửi lại **cùng Idempotency-Key**, cùng account/note/payload/baseVersion sẽ được đối soát và trả **kết quả commit cũ** hoặc một xác nhận tương đương, dù server đã lên v8.
3. Gửi cùng Idempotency-Key nhưng **payload khác** phải bị từ chối; không được coi là retry hợp lệ.
4. PATCH từ một thiết bị khác bằng `If-Match: "v7"` khi server đã v8 phải báo precondition conflict, không ghi đè v8.
5. Dùng token tài khoản B cho operation của A phải bị từ chối theo authorization backend, dù hai tài khoản có cùng noteId.
6. Với response 202, test quy trình truy vấn/nhận kết quả cuối; không chuyển app Confirmed trước khi server hoàn tất.

Fake server kiểm tra client mapping; cần thêm **backend test thật** cho ràng buộc idempotency, lưu operation/result và điều kiện ETag nguyên tử ở datastore phía server. Nếu chỉ giả lập API trả 200, chưa thể kết luận server chống ghi đè đúng.

### 13.2. Test phục hồi trên emulator/thiết bị

Một ca manual/instrumented kiểm thử luồng thật có thể làm:

1. Đăng nhập tài khoản thử A, tải ghi chú server v7, xác minh Room Confirmed.
2. Bật chế độ máy bay; sửa nội dung và nhấn Lưu, thấy nhãn “Đã lưu trên thiết bị — Chờ đồng bộ”.
3. Đóng Activity, làm ứng dụng mất process qua phương pháp thử nghiệm phù hợp; mở lại và kiểm tra outbox/nội dung local còn.
4. Bật mạng, để WorkManager chạy theo điều kiện; kiểm tra bằng **response backend và Room ACK** chứ không chỉ nhãn UI.
5. Từ một client/thiết bị B sửa cùng ghi chú trong khi A offline, rồi cho A đồng bộ. Xác minh màn Conflict giữ bản A, có đường hòa giải.
6. Đổi tài khoản trong lúc operation A còn pending, xác minh không gửi bằng phiên B và không hiển thị ghi chú A ở màn B.

**Cẩn trọng với `force-stop`:** lệnh force-stop có ảnh hưởng đặc biệt đến lịch công việc, không đồng nhất với việc Android tự thu hồi process khi thiếu bộ nhớ. Ghi chính xác môi trường/API level, trạng thái mạng, cơ chế tạo process death và kết quả server. Không tuyên bố WorkManager luôn chạy ngay lập tức khi mạng vừa bật; hệ thống điều phối còn phụ thuộc constraints, pin và giới hạn nền.

## 14. Những sai lầm thường gặp trong sổ tay ngoại tuyến

| Sai lầm | Hậu quả | Cách thiết kế/kiểm tra đúng |
| --- | --- | --- |
| Đổi `isSynced=true` ngay khi `Room.update` thành công. | Người dùng nghĩ server đã có dữ liệu, trong khi mới lưu local. | Tách LocalSaved/Pending và Confirmed, đợi ACK. |
| Chỉ dùng một boolean `isSynced`. | Không phân biệt sending, conflict, cần đăng nhập, timeout. | State machine và lý do vận chuyển/error riêng. |
| Worker đọc note mới nhất để gửi nhưng ACK lại ghi cho operation cũ. | Không biết snapshot nào server đã nhận. | Outbox chứa snapshot + localRevision + operationId. |
| Ghi note Room rồi mới tạo outbox ngoài transaction. | App chết giữa hai bước khiến thay đổi không bao giờ được gửi. | Commit note + operation cùng transaction. |
| Xóa outbox ngay sau khi enqueue WorkManager. | Không thể phục hồi khi work chưa chạy hoặc crash. | Chỉ xóa operation sau ACK được ghi bền. |
| Hiển thị Confirmed khi Worker bắt đầu hoặc nhận 202. | Phát biểu vượt quá bằng chứng server đã commit. | Theo dõi xác nhận cuối cùng và transaction ACK. |
| ACK rev1 làm `syncState=CONFIRMED` khi local rev2. | Dữ liệu đang chờ bị che mất. | So `localRevision`, `acknowledgedRevision` và outbox còn lại. |
| Lấy giờ trên thiết bị để quyết định bên nào mới nhất. | Clock lệch, thời điểm không phản ánh causal order. | ServerVersion/ETag và chính sách hòa giải. |
| Retry timeout bằng **operationId mới**. | Server có thể áp thay đổi hai lần hoặc coi là request mới. | Giữ nguyên operationId/payload/base khi retry, server idempotency. |
| Mỗi retry đổi sang `If-Match` mới nhất. | Vô tình vượt conflict, ghi đè bản của người khác. | Retry cùng request cũ; chỉ rebase sau đối soát/hòa giải. |
| 409/412 được xử lý như IOException. | Retry vô hạn một điều kiện version chắc chắn đã sai. | Dừng, đánh dấu Conflict và cho người dùng xử lý. |
| Lỗi mạng bị coi là conflict. | Người dùng phải hòa giải trong khi server chưa hề từ chối version. | Phân biệt không có ACK với chứng cứ lỗi precondition. |
| Server trả 401, worker dùng token tài khoản đang đăng nhập khác. | Gửi nội dung nhầm tài khoản, rò dữ liệu. | Scope operation/session theo account và backend authorization. |
| Gọi `@Upsert` bản remote khi local có draft pending. | Bản remote có thể xóa nội dung local chưa đồng bộ. | Merge/version check; giữ conflict snapshot riêng. |
| Xung đột thì xóa note local và lấy bản mới nhất. | Mất công sức người dùng khi offline. | Giữ local, hiện lựa chọn giữ/so sánh/hợp nhất. |
| Dùng `Result.retry()` mãi cho 403 hoặc conflict. | Tiêu tốn pin/mạng mà không có cách thành công. | Tách trạng thái chờ người dùng, không retry mù. |
| Có hai worker cùng xử lý một outbox mà không phối hợp. | ACK thứ tự sai, có thể ghi đè cursor/version mới. | Điều phối theo note, claim/lease khi cần và idempotency server. |
| User sửa trong hai cửa sổ nhưng ViewModel tự tính localRevision từ state cũ. | Hai thao tác tranh cùng revision/ghi đè draft. | Tăng revision trong Room transaction, kiểm tra baseline local nếu cần. |
| Dùng noteId làm khóa toàn app, bỏ accountId. | Hai tài khoản cùng ID trộn ghi chú/outbox. | Khóa ghép accountId + noteId và credential đúng phiên. |
| Nâng schema Room bằng destructive migration để hết lỗi. | Có thể xóa ghi chú chỉ tồn tại offline và các operation pending. | Xuất schema, viết/test migration giữ note + outbox. |

## 15. Bài thực hành và tự đối chiếu

**Bối cảnh:** ứng dụng Android Kotlin/Compose có Room (`notes` và `note_outbox`), ViewModel và WorkManager. Một ghi chú `note-42` thuộc tài khoản `acct-A` đã tồn tại trên server với title **“Kế hoạch”**, version `v7`. Trên thiết bị A, bản Room ban đầu là:

```text
accountId = acct-A
noteId = note-42
title = "Kế hoạch"
localRevision = 0
acknowledgedRevision = 0
serverVersion = v7
syncState = CONFIRMED
outbox = []
```

Các ca bên dưới **độc lập**: với ca B và C hãy **quay lại dữ liệu ban đầu**, không nối tiếp kết quả ca A nếu đề bài không yêu cầu.

### 15.1. Ca A — Hai lần sửa offline, rồi lần lượt ACK

1. Tắt mạng. Người dùng sửa thành “Kế hoạch A”, gọi `saveOffline()`; tiếp tục sửa thành “Kế hoạch A bổ sung”, lưu lần nữa. Hãy ghi `localRevision`, `acknowledgedRevision`, số operation trong outbox và status UI.
2. Bật mạng, worker chuẩn bị gửi `op-1` (rev 1) với baseVersion v7. Người dùng đã lưu rev 2, nên UI hiện gì trong lúc `op-1` đang gửi?
3. Server xác nhận `op-1`, trả v8. Điền trạng thái Room (title, local/ack revisions, serverVersion, syncState) **ngay sau ACK đầu**.
4. Worker gửi `op-2` (rev 2). Vì sao baseVersion của request này nên là v8 thay vì v7?
5. Server xác nhận `op-2`, trả v9. Đến thời điểm nào mới được hiển thị “Đã xác nhận trên máy chủ”?

### 15.2. Ca B — Thiết bị khác đã sửa trước

Độc lập với ca A, reset về v7/local rev0/ack0. Thiết bị A offline sửa thành “Kế hoạch A” (rev1). Trong khi đó, thiết bị B có quyền sửa ghi chú này thành “Kế hoạch của B” và server lên v8. Sau đó thiết bị A gửi request với `If-Match: "v7"`:

1. Backend đúng hợp đồng phải trả gì và có nên ghi đè “Kế hoạch của B” không?
2. Room trên A phải giữ title/localRevision/acknowledgedRevision như thế nào khi phát hiện conflict?
3. Đề xuất UI hiển thị ba hành động **Giữ bản server**, **Giữ bản local**, **Hợp nhất**. Chọn một hành động và mô tả cách tạo baseline/operation mới an toàn.
4. Nếu người dùng chưa muốn quyết định, WorkManager có nên retry không giới hạn `op-1` không? Vì sao?

### 15.3. Ca C — Server đã commit nhưng phản hồi mất

Độc lập với A/B, reset về v7. Thiết bị A lưu rev1 và gửi `op-1`. Server **đã commit v8** nhưng kết nối bị ngắt trước khi response tới ứng dụng.

1. Client có đủ bằng chứng để chuyển sang Confirmed ngay không?
2. Ở lần chạy worker tiếp theo, cần giữ những trường nào của operation cũ?
3. Backend phải hỗ trợ quy tắc idempotency nào để retry cùng `op-1` mà không ghi đè dữ liệu sai?
4. Nếu app chết sau khi server commit nhưng trước transaction ACK Room, dữ liệu/outbox còn giúp phục hồi thế nào?

### 15.4. Ca D — Kiểm thử nhiều tài khoản và lỗi điều phối

Tài khoản B cũng có một ghi chú tên `note-42` nhưng **khác bản ghi của A**. Outbox A đang Pending. Người dùng đăng xuất A và đăng nhập B.

1. Worker có được gửi operation A bằng token B không?
2. Nếu không có phiên hợp lệ cho A, trạng thái nào nên được duy trì để không đánh mất bản local?
3. Viết một test xác minh hai khóa `(acct-A,note-42)` và `(acct-B,note-42)` không bị đọc/ghi trộn.
4. Giả sử WorkManager enqueue thất bại sau khi Room đã commit local edit và outbox. App cần cơ chế nào để khởi động lại đồng bộ sau đó?

### 15.5. Gợi ý tự đối chiếu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| A, sau lần sửa thứ nhất | rev1, ack0, `op-1` pending, UI “Đã lưu trên thiết bị — Chờ đồng bộ”. |
| A, sau lần sửa thứ hai | rev2, ack0, `op-1` và `op-2` pending; bản Room là “Kế hoạch A bổ sung”. |
| A, ACK `op-1` v8 | rev2, ack1, serverVersion=v8, còn `op-2`; **PENDING**, chưa Confirmed. |
| A, ACK `op-2` v9 | rev2, ack2, serverVersion=v9, outbox rỗng, **CONFIRMED**. |
| B, server v8 nhưng A gửi If-Match v7 | Backend từ chối điều kiện 409/412 theo contract; không ghi đè server. |
| B, bản A sau conflict | Title local vẫn “Kế hoạch A”, ack0, outbox chưa được ACK; state **CONFLICT**. |
| C, timeout sau server commit | Client **chưa biết**; retry chính operationId/snapshot/base, server trả kết quả cũ qua idempotency/đối soát. |
| D, đổi A sang B | Không chạy operation A bằng credential B; không để B thấy cache A trái quyền. |
| Enqueue sau local commit bị lỗi | Outbox vẫn bền và có quy trình khởi động lại tiêu thụ pending operations. |
| Thông điệp “Đã xác nhận” | Chỉ đúng khi có ACK cho revision hiện tại và không còn operation chưa xử lý. |
| “Xung đột” | Cần bằng chứng version/precondition không khớp, **không** suy ra từ một timeout. |

**Kết luận:** trong sổ tay ngoại tuyến, **lưu trên thiết bị** không đồng nghĩa **đã gửi**, và **đã gửi** chưa phải **đã xác nhận**. Đừng rút gọn các trạng thái đó thành một boolean. Ghi note và outbox cùng transaction Room, gắn mỗi operation với snapshot/localRevision/operationId bền vững, gửi có điều kiện bằng serverVersion và cập nhật ACK đúng revision sẽ bảo vệ thay đổi mới ngay cả khi network và process không ổn định. Khi server phát hiện xung đột, hãy giữ bản local, cho người dùng hòa giải, rồi chỉ xác nhận trạng thái đồng bộ sau khi có bằng chứng server thật sự đã chấp nhận thay đổi.
