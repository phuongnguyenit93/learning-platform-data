# Cho phép người dùng đọc và sửa khi mạng mất liên tục

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích nguyên tắc **offline-first**: người dùng đọc và chỉnh sửa ghi chú từ dữ liệu bền vững trên thiết bị; Internet chỉ là điều kiện để đồng bộ, không phải điều kiện để gõ hoặc mở ghi chú đã lưu.
2. Phân biệt **kết nối mạng khả dụng**, **máy chủ có thể phục vụ**, **đã lưu vào Room** và **đã được server xác nhận**; không dùng một Boolean `isOnline` để thay thế bốn trạng thái này.
3. Thiết kế **Room Notes + Outbox** và giao dịch lưu ghi chú cùng lệnh đồng bộ; tránh trường hợp đã báo lưu nhưng không còn lệnh để gửi sau.
4. Sử dụng **Repository, ViewModel, StateFlow, Jetpack Compose** để hiện dữ liệu local, cho sửa khi mạng chập chờn và hiển thị tiến trình đồng bộ chính xác.
5. Dùng **WorkManager** với ràng buộc mạng, retry/backoff và cơ chế **idempotency** để xử lý lệnh có thể được server tiếp nhận dù client mất phản hồi.
6. Nhận diện và xử lý **401/403, 409/412, 429/503, timeout, mất kết nối** mà không xóa bản sửa ngoại tuyến hoặc gửi lặp thiếu kiểm soát.
7. Kiểm thử những chuyển trạng thái liên tiếp **online → offline → online → offline**, đa tài khoản, nhiều lệnh cập nhật cùng ghi chú và xung đột giữa thiết bị.

## 1. Bài toán: Internet mất giữa lúc đang sửa ghi chú

Bạn xây dựng ứng dụng sổ tay Android bằng **Kotlin và Jetpack Compose**. Dữ liệu chính lưu trong **Room**; màn hình lấy trạng thái từ **ViewModel + StateFlow**; **WorkManager** xử lý đồng bộ khi có mạng. Người dùng có thể soạn ghi chú trên xe, trong thang máy hoặc ở khu vực Wi-Fi yếu.

Ví dụ với ghi chú **42**:

1. 09:00 — người dùng mở ghi chú trong lúc có mạng.
2. 09:01 — mạng mất; người dùng sửa tiêu đề thành **“Ôn Compose và Flow”**.
3. 09:02 — nhấn **Lưu**. Ứng dụng phải ghi vào **Room ngay**, không chờ server.
4. 09:03 — mạng trở lại trong vài giây rồi mất lần nữa, đúng lúc Worker gửi request.
5. 09:05 — người dùng mở lại màn danh sách. Tiêu đề mới **vẫn phải có**, dù server chưa chắc đã nhận request trước.
6. Sau đó — khi kết nối ổn định, Worker tiếp tục, giải quyết retry hoặc xung đột và cập nhật trạng thái từ **Chờ đồng bộ** sang **Đã đồng bộ** chỉ khi server đã xác nhận.

Đây không đơn thuần là hiển thị một banner “Không có Internet”. Thách thức chính là **tính bền vững của thao tác sửa**, **thứ tự xử lý** và **phản hồi trung thực** khi kết nối thay đổi giữa một request.

### Tiêu chí hoàn thành bài toán

- Người dùng đọc được **dữ liệu đã có trong Room** khi không có mạng.
- Có thể sửa và lưu bản ghi vào Room; ứng dụng không tạo **hai lệnh nghiệp vụ** chỉ vì nhấn Lưu lặp hoặc một request bị retry.
- Nếu app chết sau khi Room commit nhưng trước khi gửi, dữ liệu và lệnh outbox vẫn còn.
- Không đánh dấu server đã đồng bộ khi chỉ thấy thiết bị có mạng, HTTP request bắt đầu hoặc Worker trả về chưa chắc chắn.
- Server từ chối quyền/xung đột không khiến bản sửa local tự biến mất.
- Khi đổi tài khoản, dữ liệu và công việc của tài khoản cũ không được lộ hoặc gửi bằng token tài khoản mới.

## 2. Offline-first không có nghĩa tất cả dữ liệu luôn có sẵn

**Offline-first** nghĩa là các thao tác cốt lõi được thiết kế để dùng được khi kết nối không tin cậy. Nó **không** đảm bảo thiết bị tự có một ghi chú chưa từng tải về.

| Tình huống | Có thể làm ngay khi offline? | Điều kiện |
| --- | --- | --- |
| Đọc ghi chú đã lưu trong Room | **Có** | Bản ghi còn trong kho cục bộ của đúng tài khoản |
| Sửa ghi chú đã lưu | **Có** | Lưu thành công vào Room và tạo lệnh đồng bộ |
| Tạo ghi chú mới | **Có** | Tạo ID cục bộ ổn định, không phụ thuộc ID server tức thì |
| Xem ghi chú chỉ tồn tại trên server | **Chưa chắc** | Cần tải về ít nhất một lần hoặc có bản cache phù hợp |
| Gửi ảnh đính kèm lên server | **Chưa** | Có thể nhập bản sao nội bộ và xếp hàng đợi |
| Xác nhận thay đổi đã lên server | **Không** | Phải có xác nhận server và kiểm dữ liệu phản hồi |
| Đăng nhập mới khi không có phiên hợp lệ | **Phụ thuộc sản phẩm** | Không tự mở dữ liệu riêng tư bằng cách đoán quyền |

**Nguồn sự thật cho nội dung trên màn hình:** **Room**. Server là nguồn xác nhận và phối hợp giữa thiết bị, nhưng UI không cần đợi một request mạng để đọc lại những gì người dùng đã lưu cục bộ.

### Khác với “online-first kèm cache”

Cách online-first dễ gặp:

```text
Bấm Lưu → gọi API → nếu thành công mới ghi Room → cập nhật UI
```

Nếu Internet mất đúng lúc bấm Lưu, người dùng không lưu được. Khi request timeout sau khi server đã nhận, ứng dụng còn khó xác định tác vụ đã hoàn tất hay chưa.

Cách offline-first:

```text
Bấm Lưu → ghi Room + outbox trong cùng transaction
         → UI báo "Đã lưu trên thiết bị"
         → WorkManager gửi lệnh khi phù hợp
         → server xác nhận
         → Room cập nhật "Đã đồng bộ"
```

**Lưu local không phải sync thành công.** Hai trạng thái đó phải có ngôn ngữ UI và mốc ghi dữ liệu khác nhau.

## 3. Kiến trúc cho mạng chập chờn

```mermaid
flowchart LR
    U["Người dùng"] --> C["Compose<br/>đọc StateFlow"]
    C --> VM["ViewModel"]
    VM --> R["Repository"]
    R -->|Transaction local| DB[("Room: notes + outbox")]
    DB -->|Flow query| R
    R -->|StateFlow UI| VM
    R -->|Yêu cầu lập lịch| WM["WorkManager<br/>network constraint + backoff"]
    WM -->|Đọc queue| DB
    WM -->|HTTP API| API["Máy chủ"]
    API -->|ACK / conflict / retry| WM
    WM -->|Cập nhật trạng thái| DB
```

Các lớp có trách nhiệm tách bạch:

| Lớp | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Compose | Hiển thị ghi chú từ StateFlow, nhận sự kiện sửa/lưu | Gọi API trực tiếp trong mỗi recomposition |
| ViewModel | Giữ form state, gọi use case lưu, phản ánh lỗi local | Giữ Activity/SQLite cursor hoặc quyết định worker sống bao lâu |
| Repository | Ghi dữ liệu chính + outbox **nguyên tử**, merge kết quả server | Gọi mạng trước khi được phép lưu local |
| Room | Giữ ghi chú, định danh, lệnh chờ, trạng thái sync | Tự gọi API hay phát thông báo thành công server |
| WorkManager | Gửi lệnh có thể trì hoãn, áp dụng network constraint/retry | Truy cập View hoặc giữ token của phiên đã hết hiệu lực |
| HTTP API | Xác thực, kiểm quyền, xử lý idempotency/version | Được giả định chắc chắn đã nhận request chỉ vì thiết bị có Wi-Fi |

### Hai chiều dữ liệu

**Đọc UI:** Room → Flow → Repository → ViewModel → Compose.

**Ghi UI:** Compose → ViewModel → Repository → Room transaction (note + outbox) → WorkManager → API → Room.

Không nên để API remote response đi thẳng vào `LazyColumn` rồi thay một bản ghi chưa đồng bộ trong Room bằng dữ liệu cũ trên server. Repository phải có **quy tắc merge/conflict**, đặc biệt khi người dùng chỉnh sửa offline.

## 4. Kết nối mạng chỉ là một tín hiệu, không phải xác nhận server

Hãy phân biệt:

1. **Network transport available:** thiết bị có một mạng mà hệ thống cho biết có thể sử dụng.
2. **Network validated:** Android xác định mạng có kết nối Internet theo phép kiểm hệ thống; điều này không bảo đảm server của ứng dụng đang hoạt động.
3. **API reachable:** request tới đúng backend thật sự nhận được response.
4. **Request accepted:** backend trả kết quả phù hợp và đã xác nhận thao tác nghiệp vụ.
5. **Local sync metadata committed:** ứng dụng đã lưu xác nhận đó xuống Room.

Một Wi-Fi có captive portal, một mạng đang chuyển 4G ↔ Wi-Fi, token hết hạn hoặc server trả 503 cho thấy **`isOnline=true` không phải bằng chứng đồng bộ**.

### Khi mạng chập chờn

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant DB as Room
    participant WM as Worker
    participant N as Mạng
    participant S as Server

    U->>DB: Lưu bản sửa local + outbox
    DB-->>U: Đã lưu trên thiết bị
    N->>WM: Có kết nối
    WM->>S: Gửi command cmd-7
    N--xWM: Rớt mạng khi chờ response
    Note over WM,S: Server có thể đã xử lý hoặc chưa
    WM->>DB: Giữ command, ghi trạng thái chưa chắc chắn
    N->>WM: Có kết nối trở lại
    WM->>S: Đối soát / retry cùng idempotency key
    S-->>WM: Xác nhận cùng thao tác
    WM->>DB: Đánh dấu lệnh hoàn tất sau commit
    DB-->>U: Đã đồng bộ
```

**Điểm quan trọng:** khi không nhận được HTTP response, không tự kết luận server đã từ chối, và không tạo `commandId` mới cho cùng một thao tác retry.

### Có nên vô hiệu hóa nút Lưu khi offline?

**Không**, nếu đây là chức năng sửa ghi chú offline-first. Nút Lưu chỉ nên bị khóa trong những tình huống như nội dung không hợp lệ, một thao tác lưu local đang chạy, thiếu quyền ghi vào dữ liệu được phép, hoặc tài nguyên local không khả dụng. Kết nối mạng không phải điều kiện tiên quyết cho việc lưu vào Room.

## 5. Đặt ra các bất biến dữ liệu trước khi viết code

Một kiến trúc dùng được khi mạng mất liên tục cần cam kết rõ:

- **Bất biến A — đọc local:** không cần API để render bản ghi đã lưu trong Room.
- **Bất biến B — lưu nguyên tử:** một bản sửa được công bố “Đã lưu trên thiết bị” chỉ sau khi ghi **note và outbox** thành công trong cùng transaction.
- **Bất biến C — ID ổn định:** ghi chú mới có một **local ID** không đổi khi server cấp remote ID.
- **Bất biến D — retry cùng command:** mọi lần thử lại của **một lệnh** phải dùng cùng `commandId`/idempotency key theo hợp đồng server.
- **Bất biến E — quyền sở hữu:** mọi hàng ghi chú và outbox thuộc đúng `accountId`; worker không gửi bằng token tài khoản khác.
- **Bất biến F — không ghi đè bản chưa gửi:** dữ liệu server đến muộn không được thay thế bản sửa local đang PENDING mà không kiểm tra revision/conflict.
- **Bất biến G — ACK đúng hàng:** chỉ đánh dấu lệnh hoàn tất sau khi backend xác nhận và transaction Room cập nhật chính xác command/note.
- **Bất biến H — không mất lệnh khi scheduling lỗi:** nếu enqueue WorkManager thất bại hoặc app chết ngay sau transaction, outbox trong Room vẫn tồn tại và có đường phục hồi lập lịch.
- **Bất biến I — UI thật:** “Đã lưu trên thiết bị” khác “Đã đồng bộ”, lỗi kết nối khác “Không có ghi chú”.

### Suy luận từ một tình huống

Nếu transaction đã commit nhưng người dùng đóng ứng dụng **trước khi gọi `enqueueUniqueWork()`**, lệnh outbox vẫn được giữ. Khi app khởi động lại hoặc có cơ chế reconciliation, ứng dụng phát hiện outbox chưa xử lý và lên lịch. Đây là lý do bảng outbox là **nguồn sự thật của tác vụ đồng bộ**, còn WorkManager là **bộ lập lịch chạy tác vụ**.

## 6. Thiết kế Room schema tối thiểu: ghi chú và outbox

Ví dụ sử dụng **local ID dạng UUID**, giữ ổn định ngay cả trước khi server cấp ID.

### 6.1. Entity ghi chú

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["accountId", "updatedAtMillis"]),
        Index(value = ["accountId", "remoteId"])
    ]
)
data class NoteEntity(
    @PrimaryKey val localId: String,
    val accountId: String,
    val remoteId: String?,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val serverRevision: Long?,
    val syncState: String,   // PENDING, SYNCED, CONFLICT, ...
    val isArchived: Boolean = false
)
```

**Vì sao có `localId` riêng?** Khi tạo ghi chú mới trong lúc offline, không có remote ID. App có thể tạo UUID và dùng nó làm khóa Room/Navigation ngay. Sau khi server trả remote ID, chỉ cập nhật `remoteId` trên hàng cũ, không đổi local ID khiến màn hình mất tham chiếu.

**Vì sao không dùng `updatedAtMillis` làm khóa?** Hai thao tác có thể trùng thời điểm, đồng hồ thiết bị có thể thay đổi. Một timestamp dùng sắp xếp không phải định danh bền vững.

### 6.2. Entity lệnh đồng bộ

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = ["commandId"], unique = true),
        Index(value = ["accountId", "sequence"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey(autoGenerate = true)
    val sequence: Long = 0L,

    val commandId: String,       // idempotency key
    val accountId: String,
    val noteLocalId: String,
    val commandType: String,     // CREATE, UPDATE, ARCHIVE
    val payloadVersion: Int,
    val payloadJson: String,     // snapshot của thao tác
    val status: String,          // PENDING, SENDING, RECONCILE, DONE, CONFLICT
    val createdAtMillis: Long,
    val attemptCount: Int = 0
)
```

Phân biệt `sequence` và `commandId`:

- `sequence` do Room cấp khi insert, giúp xác định **thứ tự lệnh cục bộ**.
- `commandId` là UUID ổn định theo **một thao tác nghiệp vụ**, có thể dùng làm idempotency key với server. Retry **không tạo commandId mới**.
- `payloadJson` là snapshot nội dung ở thời điểm người dùng lưu; `payloadVersion` cho phép Worker phiên bản mới tiếp tục đọc lệnh cũ sau migration.
- `status` cho biết WorkManager có thể gửi, cần đối soát hoặc đã hoàn tất. Không suy ra `DONE` chỉ từ việc một Worker đã được lập lịch.
- `attemptCount` hỗ trợ chẩn đoán, **không** thay thế cơ chế lease/recovery hoặc tính idempotent của backend.

**Lưu ý thiết kế:** ví dụ dùng `String` cho trạng thái để minh họa SQL, nhưng bản sản phẩm nên dùng kiểu trạng thái có kiểm soát/TypeConverter và migration rõ ràng. `commandId` không được tạo lại khi retry một hàng cũ.

### Không bỏ bảng outbox khi Room nâng cấp

Nếu ứng dụng cập nhật schema, migration cần bảo toàn **notes, outbox và bản nháp nếu có**; nếu xóa queue ngoại tuyến để database mở được, người dùng có thể mất thao tác chưa gửi. Không bật `fallbackToDestructiveMigration()` làm giải pháp mặc định cho dữ liệu thật.

## 7. DAO: quan sát UI và lấy lệnh chờ

### 7.1. DAO ghi chú

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, localId ASC
        """
    )
    fun observeActiveNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND localId = :localId
        LIMIT 1
        """
    )
    suspend fun getNote(
        accountId: String,
        localId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET remoteId = :remoteId,
            serverRevision = :revision
        WHERE accountId = :accountId
          AND localId = :localId
        """
    )
    suspend fun updateRemoteIdentity(
        accountId: String,
        localId: String,
        remoteId: String,
        revision: Long
    ): Int

    @Query(
        """
        UPDATE notes
        SET syncState = :newState
        WHERE accountId = :accountId
          AND localId = :localId
        """
    )
    suspend fun setSyncState(
        accountId: String,
        localId: String,
        newState: String
    ): Int
}
```

`observeActiveNotes()` chỉ truy vấn một account; màn hình Compose thu Flow qua ViewModel. Khi Worker cập nhật syncState hoặc ID server trong Room, UI nhận snapshot mới mà không cần gọi API từ màn hình.

### 7.2. DAO hàng đợi

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface OutboxDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxCommandEntity)

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId
          AND status = 'PENDING'
        ORDER BY sequence ASC
        LIMIT :limit
        """
    )
    suspend fun listPending(
        accountId: String,
        limit: Int
    ): List<OutboxCommandEntity>

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'SENDING',
            attemptCount = attemptCount + 1
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'PENDING'
        """
    )
    suspend fun claimPending(
        accountId: String,
        commandId: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM outbox_commands
        WHERE accountId = :accountId
          AND noteLocalId = :localId
          AND status IN ('PENDING','SENDING','RECONCILE','CONFLICT')
        """
    )
    suspend fun countUnresolvedForNote(
        accountId: String,
        localId: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM outbox_commands
        WHERE accountId = :accountId
          AND status IN ('PENDING','SENDING','RECONCILE','CONFLICT')
        """
    )
    fun observeUnresolvedCount(accountId: String): Flow<Int>

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'DONE'
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'SENDING'
        """
    )
    suspend fun markDone(
        accountId: String,
        commandId: String
    ): Int
}
```

**Điểm giới hạn của DAO minh họa:** `listPending()` chỉ sắp xếp, chưa kiểm **lệnh trước cùng ghi chú đang SENDING/RECONCILE/CONFLICT**. Một Worker đúng phải bảo đảm thứ tự/phụ thuộc trước khi claim, hoặc có quy tắc tạm chặn queue. Mục 17 sẽ xác định việc này.

`claimPending()` là một bước chuyển có điều kiện, nhưng **`listPending → claimPending` ở hai lần gọi riêng chưa phải chọn–claim nguyên tử**. Khi có nhiều Worker hoặc process cùng chạy, cần transaction/khóa lease và ràng buộc unique work phù hợp.

### Quan sát outbox thay vì tự dựng trạng thái bằng biến RAM

Nếu chỉ lưu `isPendingSync` trong một `mutableStateOf(false)`, thông tin có thể mất khi app bị kết thúc. Trạng thái chờ đồng bộ phải xuất phát từ **Room**, ví dụ `observeUnresolvedCount()` và `notes.syncState` được cập nhật theo quy tắc.

## 8. Database và transaction: lưu ghi chú cùng lệnh

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

Trong bài này, version 1 là **version của schema ví dụ**, không phải version mặc định của dự án đang dùng. Khi đã có file Room thật, phải chọn version và migration tương ứng, không tự reset dữ liệu về 1.

### Ghi một bản sửa offline

Repository dùng `withTransaction()` để cập nhật note và insert command trong cùng một transaction:

```kotlin
import androidx.room.withTransaction
import org.json.JSONObject
import java.util.UUID

class LocalNotesWriter(
    private val database: NotebookDatabase
) {
    suspend fun saveExistingNote(
        accountId: String,
        localId: String,
        title: String,
        body: String,
        nowMillis: Long
    ): String {
        require(accountId.isNotBlank())
        require(title.isNotBlank())

        val commandId = UUID.randomUUID().toString()

        database.withTransaction {
            val note = requireNotNull(
                database.noteDao().getNote(accountId, localId)
            ) {
                "Không tìm thấy ghi chú trong tài khoản hiện tại."
            }

            val payload = JSONObject()
                .put("title", title.trim())
                .put("body", body)
                .toString()

            database.noteDao().upsert(
                note.copy(
                    title = title.trim(),
                    body = body,
                    updatedAtMillis = nowMillis,
                    syncState = "PENDING"
                )
            )

            database.outboxDao().insert(
                OutboxCommandEntity(
                    commandId = commandId,
                    accountId = accountId,
                    noteLocalId = localId,
                    commandType = "UPDATE",
                    payloadVersion = 1,
                    payloadJson = payload,
                    status = "PENDING",
                    createdAtMillis = nowMillis
                )
            )
        }

        // Đã commit Room: gọi scheduler sau transaction.
        return commandId
    }
}
```

### Hai mốc cần hiểu

**Mốc 1: Room commit** — `saveExistingNote()` trả về `commandId` thành công. Ghi chú và lệnh đồng bộ đều được lưu. Lúc này có thể báo **“Đã lưu trên thiết bị · Chờ đồng bộ”**.

**Mốc 2: Server ACK và cập nhật Room** — Worker thực hiện request, nhận xác nhận và commit trạng thái của lệnh/ghi chú. Chỉ lúc đó mới có thể báo **“Đã đồng bộ”**, và phải xét **còn lệnh nào chưa giải quyết cho ghi chú không**.

**Không gọi API trực tiếp trong `database.withTransaction()`.** Request mạng có thể timeout khi mạng chập chờn, làm giữ SQLite transaction lâu và chặn tác vụ khác.

### Nếu bấm Lưu liên tiếp thì sao?

Mỗi lời gọi `saveExistingNote()` tạo **một command mới**. Điều này đúng nếu người dùng thực sự thực hiện hai thao tác lưu khác nhau, nhưng không nên để một lần double-click vô ý tạo hai command.

ViewModel/UI cần khóa nút Lưu trong lúc local transaction chưa hoàn tất hoặc áp dụng quy tắc chống trùng hành động. Sau khi commit, người dùng vẫn có thể sửa tiếp; lệnh mới được thêm **sau** lệnh cũ, không viết đè payload của lệnh đang SENDING.

**Không tự hợp nhất các lệnh đang SENDING hoặc RECONCILE.** Chỉ có thể coalesce các lệnh **chưa gửi** khi hiểu rõ semantics và bảo toàn thứ tự, idempotency và điều kiện kiểm soát version.

## 9. Tạo ghi chú mới khi không có mạng

Tạo mới offline cần khác cập nhật một ghi chú đã có remote ID.

Ví dụ:

```kotlin
suspend fun createLocalNote(
    database: NotebookDatabase,
    accountId: String,
    title: String,
    body: String,
    nowMillis: Long
): String {
    require(accountId.isNotBlank())
    require(title.isNotBlank())

    val localId = UUID.randomUUID().toString()
    val commandId = UUID.randomUUID().toString()

    database.withTransaction {
        database.noteDao().upsert(
            NoteEntity(
                localId = localId,
                accountId = accountId,
                remoteId = null,
                title = title.trim(),
                body = body,
                updatedAtMillis = nowMillis,
                serverRevision = null,
                syncState = "PENDING"
            )
        )

        database.outboxDao().insert(
            OutboxCommandEntity(
                commandId = commandId,
                accountId = accountId,
                noteLocalId = localId,
                commandType = "CREATE",
                payloadVersion = 1,
                payloadJson = JSONObject()
                    .put("title", title.trim())
                    .put("body", body)
                    .toString(),
                status = "PENDING",
                createdAtMillis = nowMillis
            )
        )
    }

    return localId
}
```

Người dùng có thể điều hướng ngay tới ghi chú theo **localId**, không phải đợi server cấp remoteId.

### Nếu người dùng sửa tiếp trước khi CREATE được gửi

Hàng đợi có thể là:

```text
sequence 101 — CREATE local-42, cmd-A
sequence 102 — UPDATE local-42, cmd-B
sequence 103 — UPDATE local-42, cmd-C
```

Worker phải **gửi CREATE trước** và ghi remoteId/serverRevision về Room, rồi mới gửi UPDATE theo ID server đó. Không được tự tạo thêm một CREATE mỗi lần ghi chú còn `remoteId=null`.

Ở phía server, nên hỗ trợ **Idempotency-Key** cho CREATE: nếu kết nối mất sau khi server đã tạo note nhưng trước khi client nhận 201, retry cùng `cmd-A` không tạo note thứ hai.

### Vì sao không gửi snapshot cuối cùng rồi bỏ mọi lệnh?

Với **cùng một ghi chú**, nếu chỉ thay tiêu đề/body và các lệnh chưa từng gửi, có thể cân nhắc coalesce để giảm network. Nhưng nếu chuỗi có CREATE, thêm ảnh, xóa, thay revision, thao tác thuộc nhiều đối tượng hoặc lệnh đã bắt đầu gửi, coalesce không còn đơn giản. Bài sử dụng **queue theo thứ tự** để giữ semantics dễ kiểm chứng.

## 10. Dữ liệu UI phải phản ánh lưu local và đồng bộ riêng biệt

Một model hiển thị:

```kotlin
data class NoteRowUi(
    val id: String,
    val title: String,
    val isPendingSync: Boolean,
    val hasConflict: Boolean
)

data class NotesListUiState(
    val notes: List<NoteRowUi> = emptyList(),
    val isLocalLoading: Boolean = true,
    val isRefreshingRemote: Boolean = false,
    val refreshWarning: String? = null
)
```

Đây là trạng thái đơn giản cho danh sách. Trong UI thực, cần thêm trạng thái đăng nhập, lỗi Room, dữ liệu chưa từng đồng bộ, kiểm soát phân trang và dấu hiệu worker đang gửi nếu sản phẩm yêu cầu.

### Repository quan sát Room

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class NotesReader(
    private val dao: NoteDao
) {
    fun observeRows(accountId: String): Flow<List<NoteRowUi>> =
        dao.observeActiveNotes(accountId).map { notes ->
            notes.map { note ->
                NoteRowUi(
                    id = note.localId,
                    title = note.title,
                    isPendingSync = note.syncState != "SYNCED",
                    hasConflict = note.syncState == "CONFLICT"
                )
            }
        }
}
```

### ViewModel chia sẻ trạng thái

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

sealed interface NotesScreenState {
    data object Loading : NotesScreenState
    data class Content(
        val rows: List<NoteRowUi>
    ) : NotesScreenState
    data class LocalReadError(
        val message: String
    ) : NotesScreenState
}

class NotesListViewModel(
    reader: NotesReader,
    accountId: String
) : ViewModel() {

    val uiState: StateFlow<NotesScreenState> =
        reader.observeRows(accountId)
            .map<List<NoteRowUi>, NotesScreenState> { rows ->
                NotesScreenState.Content(rows)
            }
            .onStart {
                emit(NotesScreenState.Loading)
            }
            .catch { error ->
                if (error is CancellationException) throw error

                emit(
                    NotesScreenState.LocalReadError(
                        "Không thể đọc ghi chú đã lưu."
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesScreenState.Loading
            )
}
```

**Quan trọng:** `Content(rows = emptyList())` có thể là danh sách Room rỗng. Nếu thiết bị mới cài và chưa từng đồng bộ, **Room rỗng không chứng minh server rỗng**. Ứng dụng có thể lưu thêm `hasCompletedInitialSync` hoặc `lastSuccessfulSync` trong metadata bền vững để quyết định nhãn Empty chính xác.

### Vì sao giữ dữ liệu trong Room?

Nếu mạng mất khi màn hình đang mở, `StateFlow` có thể vẫn phát dữ liệu cục bộ đã lưu. Không chuyển toàn bộ state sang Error chỉ vì một lời gọi mạng khác trả 503. **Lỗi đọc local** và **lỗi refresh remote** là hai đường lỗi khác nhau.

## 11. Jetpack Compose: vẫn mở được danh sách khi offline

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onOpenNote: (String) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        NotesScreenState.Loading ->
            CircularProgressIndicator()

        is NotesScreenState.LocalReadError ->
            Text(current.message)

        is NotesScreenState.Content -> {
            if (current.rows.isEmpty()) {
                Text("Chưa có ghi chú trên thiết bị.")
            } else {
                LazyColumn(modifier = Modifier.fillMaxSize()) {
                    items(
                        items = current.rows,
                        key = { it.id }
                    ) { note ->
                        ListItem(
                            headlineContent = {
                                Text(note.title)
                            },
                            supportingContent = {
                                Text(
                                    when {
                                        note.hasConflict ->
                                            "Cần xử lý xung đột"

                                        note.isPendingSync ->
                                            "Đã lưu trên thiết bị · Chờ đồng bộ"

                                        else -> "Đã đồng bộ"
                                    }
                                )
                            },
                            modifier = Modifier.clickable {
                                onOpenNote(note.id)
                            }
                        )
                    }
                }
            }
        }
    }
}
```

Trong Compose, `collectAsStateWithLifecycle()` gắn việc thu UI state với lifecycle. Khi màn hình bị đưa vào nền, UI có thể dừng thu mà **Room vẫn giữ dữ liệu**, và WorkManager vẫn có thể xử lý queue độc lập.

### Những gì UI không nên làm

- Không gọi `api.getNotes()` ngay trong thân composable mỗi lần recompose.
- Không biến `networkConnected == false` thành lệnh xóa danh sách.
- Không dùng `isPendingSync = false` như bằng chứng backend đã xử lý nếu nó chỉ do UI tự gán.
- Không tự ẩn nút Lưu khi không có Wi-Fi.
- Không cho nhãn “Đã đồng bộ” xuất hiện chỉ vì `WorkManager.enqueue()` trả thành công.

**Lưu ý triển khai:** chuỗi hiển thị trong snippet là text minh họa; sản phẩm phải chuyển sang `stringResource()` để hỗ trợ localization, accessibility và kiểm thử UI ổn định.

## 12. Editor: lưu ngay vào Room và giữ dữ liệu form khi lưu lỗi

Một màn Editor cần hai loại state:

- **Form state:** người dùng đang gõ, có thể khác bản ghi Room trước khi nhấn Lưu.
- **Save state:** `Idle`, `SavingLocal`, `SavedOnDevice` hoặc `SaveFailed`.

```kotlin
sealed interface LocalSaveStatus {
    data object Idle : LocalSaveStatus
    data object SavingLocal : LocalSaveStatus
    data object SavedOnDevice : LocalSaveStatus

    data class Failed(
        val message: String
    ) : LocalSaveStatus
}
```

Ví dụ ViewModel:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val writer: LocalNotesWriter,
    private val syncScheduler: SyncScheduler,
    private val accountId: String,
    private val localId: String
) : ViewModel() {

    private val mutableSaveState = MutableStateFlow<LocalSaveStatus>(
        LocalSaveStatus.Idle
    )
    val saveState = mutableSaveState.asStateFlow()

    fun save(title: String, body: String, nowMillis: Long) {
        if (mutableSaveState.value == LocalSaveStatus.SavingLocal) {
            return
        }

        if (title.isBlank()) {
            mutableSaveState.value = LocalSaveStatus.Failed(
                "Tiêu đề không được để trống."
            )
            return
        }

        mutableSaveState.value = LocalSaveStatus.SavingLocal

        viewModelScope.launch {
            try {
                writer.saveExistingNote(
                    accountId = accountId,
                    localId = localId,
                    title = title,
                    body = body,
                    nowMillis = nowMillis
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                mutableSaveState.value = LocalSaveStatus.Failed(
                    "Không lưu được trên thiết bị. Dữ liệu form vẫn còn."
                )
                return@launch
            }

            // Mốc local commit đã thành công, độc lập với mạng.
            mutableSaveState.value = LocalSaveStatus.SavedOnDevice

            try {
                // Enqueue tách khỏi transaction: nếu thất bại, bản ghi
                // và command vẫn nằm trong Room để lập lịch lại.
                syncScheduler.requestSync(accountId)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                // KHÔNG đổi SavedOnDevice thành Failed:
                // chỉ khâu lên lịch đồng bộ cần thử lại.
            }
        }
    }
}
```

**Điểm cốt lõi của ví dụ:** lời gọi `writer.saveExistingNote()` và `syncScheduler.requestSync()` thuộc **hai hệ thống lưu trữ độc lập**, nên có **hai try/catch riêng**. Sau khi Room commit, lỗi đồng bộ/lập lịch không được gán lại thành “Không lưu được trên thiết bị”. Phần tiếp theo sẽ bổ sung chiến lược phục hồi nếu lệnh đã nằm trong outbox nhưng chưa được lên lịch thành công.

### Đừng làm mất bản đang gõ

Nếu Room ghi lỗi (hết dung lượng, lỗi database), UI cần **giữ nội dung form** để người dùng thử lại hoặc sao chép, không tự xóa trường TextField. Dữ liệu quan trọng chưa lưu có thể cần `SavedStateHandle` cho state nhỏ hoặc **bảng draft** khi phải bền vững qua việc đóng/mở app; không xem `remember` là kho lưu lâu dài.


## 13. Lập lịch đồng bộ nhưng không đặt cược dữ liệu vào scheduler

Sau khi Room commit, Repository/ViewModel cần **đề nghị WorkManager** gửi outbox khi có mạng. Tuy nhiên, Room và database nội bộ của WorkManager **không nằm trong một transaction chung**.

### Định nghĩa ranh giới lập lịch

```kotlin
interface SyncScheduler {
    fun requestSync(accountId: String)
}
```

Một triển khai dùng WorkManager:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerSyncScheduler(
    private val workManager: WorkManager
) : SyncScheduler {

    override fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request =
            OneTimeWorkRequestBuilder<OutboxSyncWorker>()
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30L,
                    TimeUnit.SECONDS
                )
                .setInputData(
                    workDataOf("accountId" to accountId)
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-outbox-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Đọc kỹ:**

- `NetworkType.CONNECTED` là **ràng buộc lập lịch**; nó không bảo đảm mạng không đứt giữa request hoặc API backend luôn sẵn sàng.
- `BackoffPolicy.EXPONENTIAL` áp dụng khi Worker thực sự trả `Result.retry()`; nó không tự xử lý mọi lỗi HTTP, không tự tuân thủ chính xác `Retry-After`.
- `ExistingWorkPolicy.KEEP` giảm việc nhiều lần save tạo nhiều work trùng **khi một work chưa kết thúc**. Nó **không chứng minh** mọi lệnh được xử lý đúng hoặc không có race.
- `enqueueUniqueWork()` trả về một đối tượng `Operation` để theo dõi kết quả lập lịch bất đồng bộ; phương thức `requestSync()` ở ví dụ chỉ **gửi yêu cầu**, chưa đợi Operation xác nhận đã lưu. Muốn kiểm tra kết quả enqueue thực tế, phải quan sát/await Operation theo API và dependency WorkManager đang dùng.
- WorkManager input `accountId` chỉ là **định danh chọn queue**, không phải chứng chỉ cấp quyền. Không đưa access token hoặc bí mật vào `Data`.
- Một Worker có constructor thêm dependency cần **WorkerFactory/Hilt** hoặc cơ chế tạo Worker tương ứng; xem mục 16.

### Race khi KEEP bỏ qua yêu cầu mới

Giả sử Worker gần xử lý hết queue. Người dùng thêm command mới khi work cũ đang chạy, nên lần `enqueueUniqueWork(KEEP)` bị bỏ qua. Worker cũ có thể kiểm tra queue rỗng ngay trước khi command mới commit, rồi hoàn tất. Command mới vẫn nằm trong Room nhưng không có work đang chạy.

Đây là lý do cần **cơ chế hòa giải lịch (reconciliation)**:

- Khi ứng dụng khởi động/đăng nhập lại, kiểm Room có outbox chưa giải quyết, rồi đề nghị lên lịch.
- Sau khi một đợt xử lý hoàn tất, kiểm còn command chờ và có đường kích hoạt work tiếp theo theo chính sách.
- Nếu cần phục hồi khi không còn người dùng mở app, cân nhắc **periodic reconciliation** phù hợp với giới hạn nền của Android và yêu cầu sản phẩm, không coi nó là đồng hồ chính xác.
- Không xóa command chỉ vì một request enqueue bị từ chối hoặc lệnh WORK đang ở trạng thái finished.

**Bất biến:** WorkManager có thể bị hoãn, hủy hoặc không chạy đúng lúc mong muốn; **outbox Room mới là dữ liệu bền vững cần giữ**.

## 14. Đừng nhầm theo dõi kết nối với điều khiển nghiệp vụ lưu

Android cung cấp `ConnectivityManager` và `NetworkCallback` để theo dõi thay đổi mạng. Một ứng dụng có thể hiển thị banner “Bạn đang ngoại tuyến” từ tín hiệu này, nhưng **không dùng nó làm điều kiện duy nhất để cho phép sửa ghi chú**.

### Có thể dùng ConnectivityManager để làm gì?

- Hiển thị thông điệp *gợi ý* “Mạng hiện có vẻ không khả dụng”.
- Tránh bắt đầu một thao tác phụ không cần thiết khi không có mạng.
- Đưa ra giải thích vì sao đồng bộ chưa diễn ra.
- Kết hợp với WorkManager để điều phối tải lên/tải xuống dài hạn.

### Những điều callback mạng không bảo đảm

- `onAvailable()` không có nghĩa HTTPS request tới server chắc chắn thành công.
- `NET_CAPABILITY_VALIDATED` không phải phép kiểm đăng nhập, phân quyền hoặc khả dụng của endpoint.
- `onLost()` có thể xảy ra trong quá trình chuyển từ Wi-Fi sang mạng di động; ứng dụng vẫn phải giữ thao tác local.
- Có thể có captive portal, DNS lỗi, máy chủ đang bảo trì hoặc timeout dù mạng được hệ thống xem là “đã kết nối”.

Nếu xây Flow từ NetworkCallback, nhớ **unregister callback** khi không còn thu theo lifecycle, xử lý nhiều network và không giữ callback/Context của Activity trong singleton. Trong thiết kế bài này, WorkManager đảm nhiệm điều kiện mạng cho đồng bộ; UI không cần giữ một callback mạng sống vô thời hạn để dữ liệu được đồng bộ.

### Không gọi “Thử lại” mỗi lần nhận onAvailable

Một thiết bị di chuyển giữa các vùng sóng yếu có thể phát nhiều tín hiệu thay đổi. Nếu cứ enqueue/tạo command mới ở mỗi callback, mạng càng yếu thì queue càng phình to.

**Đúng:** request đồng bộ chỉ kích hoạt việc **xử lý các command đã có**; không tạo command nghiệp vụ mới. WorkManager/network constraints và chính sách retry quyết định thời điểm thử.

## 15. Mạng chập chờn và HTTP: phải phân loại kết quả

Khi Worker gửi request, có ba nhóm kết quả độc lập:

```mermaid
flowchart TD
    SEND["Gửi command đã claim"] --> GOT{"Nhận HTTP response?"}
    GOT -->|"Không"| LOST["Timeout / disconnect / IOException"]
    GOT -->|"Có"| CODE{"HTTP status"}
    CODE -->|"2xx"| VERIFY["Kiểm ACK: ID, revision, requestId"]
    CODE -->|"401/403"| AUTH["Cần xác thực / bị từ chối quyền"]
    CODE -->|"409/412"| CONFLICT["Không tự ghi đè: xử lý xung đột"]
    CODE -->|"422"| INVALID["Dữ liệu sai: cần người dùng hoặc sửa bug"]
    CODE -->|"429/503/5xx"| RETRY["Backoff, tôn trọng Retry-After"]
    VERIFY -->|"Hợp lệ"| COMMIT["Transaction đánh dấu DONE"]
    VERIFY -->|"Sai/thiếu"| PROTO["Lỗi hợp đồng, không đánh dấu DONE"]
    LOST --> UNKNOWN["Trạng thái server chưa chắc chắn"]
```

| Kết quả | Phản ứng với dữ liệu local | Tự gửi lại? |
| --- | --- | --- |
| **200/201 ACK hợp lệ** | Commit remoteId/revision và đánh dấu lệnh DONE | Không |
| **401 token hết hạn** | Giữ note/outbox; xác thực lại theo chính sách có giới hạn | Không retry mãi bằng token cũ |
| **403 không có quyền** | Không làm lộ dữ liệu của tài khoản khác; giữ bản chưa gửi và báo rõ | Thường không |
| **409/412 conflict** | Giữ bản sửa local; ghi trạng thái cần giải quyết | Không tự ghi đè |
| **422 validation** | Giữ nội dung để sửa; ghi lỗi theo command/field | Chỉ gửi lại sau khi sửa dữ liệu |
| **429 rate limit** | Giữ command, chờ theo chính sách | Có thể sau Retry-After/backoff |
| **503 server tạm ngừng** | Giữ cache Room và queue | Có thể theo backoff |
| **Timeout/disconnect** | Không biết chắc server đã nhận hay chưa | Chỉ retry an toàn nếu có idempotency/đối soát |
| **2xx body thiếu xác nhận** | Không xóa pending hoặc tự tạo remote ID | Đối soát/lỗi hợp đồng |
| **Lỗi parse response** | Giữ command và bản sửa | Chưa thể coi là ACK |

### Vì sao timeout khi POST đặc biệt nguy hiểm?

```text
T1: client gửi POST tạo note với cmd-A
T2: server đã tạo remote note 731
T3: mạng mất trước khi client nhận 201
T4: client chỉ thấy IOException
T5: mạng có lại
```

Nếu client gửi **POST mới với commandId mới**, server có thể tạo một bản ghi trùng. Thiết kế đúng cần backend thỏa thuận:

1. Cùng thao tác nghiệp vụ dùng **cùng idempotency key** mỗi lần thử.
2. Server ghi nhận/tra cứu key theo account và endpoint.
3. Khi nhận lại cùng key và payload, server trả kết quả cũ hoặc kết quả tương đương theo contract.
4. Nếu key đã được dùng cho payload khác, server từ chối theo quy tắc rõ ràng.
5. Khi không thể biết trạng thái, client có đường tra cứu/đối soát thay vì nhân đôi.

Một request minh họa:

```http
POST /v1/notes HTTP/1.1
Authorization: Bearer <test-token>
Idempotency-Key: cmd-A
Content-Type: application/json

{"clientNoteId":"local-42","title":"Ôn Compose","body":"StateFlow"}
```

**Idempotency-Key không phải cơ chế tự có của mọi server.** Nếu API thực tế không hỗ trợ, cần thay đổi hợp đồng backend hoặc thiết kế phương thức có thể retry an toàn (ví dụ PUT tài nguyên theo client-generated ID, kết hợp điều kiện phù hợp). Chỉ đặt header trong OkHttp không tạo ra tính idempotent phía server.

### Với UPDATE và If-Match

`PUT /v1/notes/{remoteId}` có thể dùng `If-Match` để chống ghi đè revision mới. Nếu request thành công ở server nhưng mất phản hồi, gửi lại cùng `If-Match` có thể nhận **412**, vì revision đã đổi. Vì vậy cần **idempotency cho thao tác update** hoặc bước đối soát; **412 không luôn chứng minh lần gửi trước thất bại**.

## 16. Worker: xử lý outbox theo lô có giới hạn

Tầng Worker không được điều khiển UI trực tiếp. Nó đọc queue từ Room và gọi một **OutboxProcessor** đã đóng gói logic claim, HTTP, auth, retry, ACK và ghi trạng thái.

### Contract của processor

```kotlin
sealed interface ProcessNextResult {
    data object ProcessedOne : ProcessNextResult
    data object QueueEmpty : ProcessNextResult
    data object RetryLater : ProcessNextResult
    data object WaitingForUser : ProcessNextResult
    data object NeedsReconciliation : ProcessNextResult
}

interface OutboxProcessor {
    suspend fun processNext(
        accountId: String
    ): ProcessNextResult
}
```

Ví dụ một `CoroutineWorker`:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val processor: OutboxProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData
            .getString("accountId")
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        // Có giới hạn để không giữ một Worker chạy vô hạn.
        repeat(30) {
            when (processor.processNext(accountId)) {
                ProcessNextResult.ProcessedOne -> Unit

                ProcessNextResult.QueueEmpty ->
                    return Result.success()

                ProcessNextResult.RetryLater ->
                    return Result.retry()

                ProcessNextResult.WaitingForUser ->
                    return Result.success()

                ProcessNextResult.NeedsReconciliation ->
                    return Result.success()
            }
        }

        // Có thể vẫn còn lệnh; đợt sau tiếp tục theo chính sách.
        return Result.retry()
    }
}
```

**Đây là ví dụ kiến trúc:** vì constructor có tham số `processor`, WorkManager cần một **WorkerFactory có DI** để khởi tạo nó. Không thể chỉ khai báo class như trên rồi mặc định WorkManager sẽ tự biết cách tạo `OutboxProcessor`.

### Vì sao WaitingForUser lại trả Result.success?

`Result.success()` ở đây nghĩa là **lượt Worker đã hoàn tất việc xử lý và lưu trạng thái cần người dùng**, **không** có nghĩa tất cả ghi chú đã được đồng bộ. Processor phải ghi trạng thái bền vững trong Room **trước khi trả** `WaitingForUser`. Khi người dùng đăng nhập lại/giải quyết xung đột, ứng dụng mới lên lịch một work mới.

Nếu trả `Result.retry()` vô hạn cho 401/403/412 hoặc dữ liệu sai, ứng dụng sẽ tốn pin, mạng và server mà không có tiến triển.

### Nếu Worker bị hủy giữa request?

Khi WorkManager dừng một worker, coroutine có thể bị hủy. **Không nuốt `CancellationException`** rồi báo thành công. Nếu lệnh đã được claim thành `SENDING`, cần có cơ chế phục hồi **sau crash/cancellation**, không giả định mọi code trong `finally` đều chạy sau khi tiến trình bị kill.

**Thiếu trong snippet có chủ đích:** cách claim nguyên tử, policy cho các lệnh phụ thuộc, cơ chế lease/reconcile và các DAO cập nhật ACK. Các phần sau chỉ rõ bất biến để xây chúng; đừng copy riêng Worker và coi đã có hệ thống đồng bộ exactly-once.

## 17. Giữ thứ tự lệnh và không bỏ qua lệnh đã gửi dở

Giả sử người dùng thay đổi một ghi chú ba lần khi offline:

| sequence | commandId | commandType | Payload title | Status |
| ---: | --- | --- | --- | --- |
| 101 | cmd-A | CREATE | “Ôn Kotlin” | PENDING |
| 102 | cmd-B | UPDATE | “Ôn Kotlin và Flow” | PENDING |
| 103 | cmd-C | UPDATE | “Ôn Compose và Flow” | PENDING |

Worker cần xử lý theo thứ tự vì `cmd-B` và `cmd-C` phụ thuộc `remoteId` và revision do lệnh trước tạo ra.

Một chiến lược đơn giản, **bảo thủ**, là chọn lệnh PENDING đầu tiên của tài khoản mà không có lệnh chưa giải quyết nằm trước nó:

```kotlin
// Phương thức bổ sung vào OutboxDao ở mục 7.
// Đừng khai báo interface OutboxDao thứ hai trong dự án.
@Query(
    """
    SELECT * FROM outbox_commands AS candidate
    WHERE candidate.accountId = :accountId
      AND candidate.status = 'PENDING'
      AND NOT EXISTS (
          SELECT 1 FROM outbox_commands AS earlier
          WHERE earlier.accountId = candidate.accountId
            AND earlier.sequence < candidate.sequence
            AND earlier.status IN (
                'PENDING','SENDING','RECONCILE','CONFLICT'
            )
      )
    ORDER BY candidate.sequence ASC
    LIMIT 1
    """
)
suspend fun findOldestRunnable(
    accountId: String
): OutboxCommandEntity?
```

Đoạn truy vấn trên **chặn cả queue của tài khoản** khi có lệnh SENDING/RECONCILE/CONFLICT chưa giải quyết trước lệnh mới. Đây là đánh đổi có chủ đích: có thể chậm với các ghi chú độc lập, nhưng dễ giữ thứ tự cho ví dụ học tập.

### Không coi null là QueueEmpty nếu có RECONCILE

Nếu `findOldestRunnable()` trả null, có thể là:

- **Thật sự không có command cần xử lý**, hoặc
- Có `RECONCILE`/`CONFLICT` chắn phía trước, hoặc
- Có command `SENDING` thuộc Worker khác hoặc phiên cũ.

Vì vậy Processor cần kiểm tổng trạng thái queue để trả **`QueueEmpty` hoặc `NeedsReconciliation/WaitingForUser`** đúng, không đơn giản xem null là đã đồng bộ hết.

### Claim phải được bảo vệ trước cạnh tranh

`claimPending()` ở DAO chuyển một hàng từ PENDING sang SENDING **chỉ khi status vẫn đúng**. Processor phải kiểm số hàng cập nhật là **1** rồi mới gửi. Nếu bằng 0, không gửi request cho hàng đã bị Worker khác claim.

Tuy vậy, chọn `findOldestRunnable()` và `claimPending()` trong hai bước riêng vẫn cần một **transaction chọn–claim** hoặc thiết kế tránh concurrency phù hợp. Nếu có nhiều process/worker, cần cơ chế claim có lease và bảo vệ ở database. `ExistingWorkPolicy.KEEP` chỉ giảm duplicate scheduler, không phải khóa phân tán cho backend.

### Sau khi gửi mất phản hồi thì làm gì?

Có hai thiết kế an toàn, cần chọn theo khả năng backend:

- **Có idempotency được server bảo đảm:** cho phép chuyển cùng commandId từ SENDING trở về PENDING để retry **cùng key và cùng payload**, sau khi bảo đảm không có worker khác còn gửi request đó.
- **Không có idempotency đáng tin:** chuyển thành RECONCILE, kiểm server theo commandId, remote ID/revision hoặc yêu cầu xử lý theo nghiệp vụ; không tự tạo một command mới.

Với app bị kill khi status còn SENDING, một cơ chế **recovery** cần biết request cũ đã hết lease/worker sở hữu hay chưa; không đặt lại mọi SENDING thành PENDING ngay lúc app mở nếu có khả năng một worker hợp lệ vẫn đang chạy.

## 18. Xác nhận ACK trong Room mà không làm mất bản sửa mới hơn

Sau khi server xác nhận lệnh `cmd-A`, Worker cần cập nhật:

1. Lệnh `cmd-A` từ SENDING → DONE.
2. Ghi `remoteId` và `serverRevision` nếu đây là CREATE/UPDATE có ACK hợp lệ.
3. Chỉ chuyển ghi chú sang **SYNCED** nếu không còn lệnh/chỉnh sửa chưa giải quyết.
4. Không ghi đè `title`/`body` của note bằng snapshot cũ nếu người dùng đã sửa tiếp trong lúc Worker chạy.

Một transaction khung:

```kotlin
import androidx.room.withTransaction

suspend fun recordServerAck(
    db: NotebookDatabase,
    accountId: String,
    localId: String,
    commandId: String,
    remoteId: String,
    revision: Long
) {
    require(revision > 0L)

    db.withTransaction {
        val marked = db.outboxDao()
            .markDone(accountId, commandId)

        if (marked != 1) {
            // Đã xử lý hoặc hàng không còn SENDING:
            // không cập nhật metadata dựa trên ACK trễ.
            return@withTransaction
        }

        val updated = db.noteDao().updateRemoteIdentity(
            accountId = accountId,
            localId = localId,
            remoteId = remoteId,
            revision = revision
        )

        check(updated == 1) {
            "Không còn bản ghi thuộc tài khoản/ID của ACK."
        }

        val unresolved = db.outboxDao()
            .countUnresolvedForNote(accountId, localId)

        if (unresolved == 0) {
            db.noteDao().setSyncState(
                accountId, localId, "SYNCED"
            )
        }
        // Nếu vẫn có lệnh chờ, giữ PENDING/CONFLICT hiện tại.
        // Không thay title/body bằng response snapshot cũ.
    }
}
```

**Đây là đoạn minh họa một phần của ACK handler.** Trong hệ thống thật cần kiểm rõ:

- Response thuộc **đúng accountId, localId, commandId**, loại lệnh và phiên bản payload.
- `remoteId` trả về có đúng resource server đã tạo/cập nhật theo hợp đồng không.
- Với 409/412, không gọi `recordServerAck()`.
- Nếu note đã có `syncState='CONFLICT'`, cần quy tắc ưu tiên conflict và không được tự đổi thành SYNCED vì một ACK cũ.
- Nếu nhận ACK trễ của lần thử trước sau khi đã có revision mới, cần tránh **lùi `serverRevision`**; cơ chế xử lý tuần tự và validation phải giữ revision nhất quán.
- Không coi `markDone()==0` là lý do để xóa/outbox lại dữ liệu một cách mù quáng.

### Tình huống khó: người dùng sửa trong khi Worker đang gửi

Room note có title **“Bản sửa mới”**, còn `cmd-A` đang mang payload **“Bản sửa cũ”**. Khi `cmd-A` ACK, Repository **chỉ cập nhật thông tin server và trạng thái command**, không dùng response cũ để overwrite title đang hiện trong Room.

Sau đó `cmd-B` gửi bản sửa mới theo revision mà server vừa xác nhận. Nếu server của thiết bị khác cũng đã sửa, 412 phải được đưa vào luồng conflict; không tự xóa bản sửa local.

## 19. Xử lý xung đột giữa hai thiết bị

Một ứng dụng hoạt động offline lâu có thể nhận **409 Conflict** hoặc **412 Precondition Failed** khi ghi chú đã bị chỉnh sửa trên thiết bị khác.

Ví dụ:

```text
Thiết bị A có ghi chú revision 7, đang offline.
Thiết bị B sửa và server lên revision 8.
Thiết bị A sửa nội dung local, lưu PENDING.
Khi A online, gửi If-Match: "v7".
Server trả 412.
```

**Đây không phải lỗi mất mạng.** Request đã đến backend và backend từ chối vì điều kiện phiên bản không còn hợp lệ.

### Mô hình xung đột

Có thể bổ sung một bảng snapshot server hoặc state bền vững gồm:

- `localId`, `accountId` và `commandId` gây xung đột.
- Bản chỉnh sửa local chưa gửi (Room vẫn giữ).
- `serverRevision` mới hoặc ETag mới.
- Nội dung server mới được tải về **nếu đã xác thực và có quyền**.
- Trạng thái `NEEDS_RESOLUTION`.

UI có thể cho người dùng **xem cả hai phiên bản**, tự hợp nhất hoặc chọn một phiên bản theo quyền và quy tắc nghiệp vụ. Sau khi quyết định, tạo **thao tác mới với commandId mới** cho một hành động được người dùng xác nhận, không tái sử dụng nhầm lệnh cũ có payload khác.

### Vì sao không tự gửi lại bỏ If-Match?

Bỏ điều kiện phiên bản có thể ghi đè bản sửa của thiết bị B. Với ứng dụng ghi chú cá nhân, bạn có thể chọn chính sách last-write-wins trong một số tình huống, nhưng phải **quy định rõ** và chấp nhận rủi ro mất sửa đổi. Không dùng last-write-wins như một cách che lỗi mạng khi chưa có đồng thuận sản phẩm.

### Đọc từ Room trong lúc conflict

Ghi chú local **vẫn hiển thị**. UI nên báo **“Có phiên bản khác trên server — cần giải quyết xung đột”**, chứ không xóa note hay chuyển sang Empty. Khi người dùng mở lại màn hình ở chế độ offline, thông tin conflict đã ghi trong Room vẫn phải còn.

## 20. Đăng nhập, đổi tài khoản và quyền truy cập khi đồng bộ

Thiết bị có thể chứa dữ liệu cho nhiều tài khoản; cùng một remote note ID có thể có ngữ nghĩa khác nhau theo account.

**Quy tắc bắt buộc:**

- DAO đọc ghi chú với **`accountId` từ phiên đáng tin**, không dùng một tham số ID từ deep link làm bằng chứng ủy quyền.
- Outbox command lưu `accountId` tại **thời điểm tạo**, không thay theo tài khoản hiện đang active.
- Worker phải lấy token cho **chính accountId sở hữu command**. Nếu không có phiên/token hợp lệ, **park command** ở trạng thái cần xác thực theo chính sách; không dùng token của người dùng khác.
- Khi người dùng đăng xuất A rồi đăng nhập B, màn hình B không được nhìn thấy dữ liệu Room của A, kể cả khi API B đang lỗi.
- Khi request của A đã gửi trước khi đăng xuất, callback/ACK đến muộn phải được scope đúng A và không hiển thị trên màn B. Tùy chính sách bảo mật, request cũng cần bị hủy khi logout.
- Nếu tài khoản A được xóa cục bộ theo yêu cầu người dùng, phải có chiến lược rõ cho nội dung local chưa đồng bộ trước khi thực hiện xóa không thể hoàn tác.

### 401, 403 và mạng lỗi là ba nhóm khác nhau

**401:** cần refresh hoặc đăng nhập lại theo chính sách, không retry vô hạn bằng token cũ.

**403:** tài khoản đã được nhận diện nhưng không có quyền thao tác; không chuyển sang token của tài khoản khác để thử.

**IOException/timeout:** không có phản hồi HTTP chắc chắn. Đây là lỗi transport, không thể suy ra lỗi xác thực hoặc xung đột.

### Server vẫn phải kiểm quyền

Việc Android lưu `accountId` trong Room/WorkData chỉ giúp app lọc đúng local. Backend vẫn phải xác minh **object-level authorization** cho từng note và command. Không có ID nào do client gửi tự chứng minh quyền truy cập.

## 21. Làm mới dữ liệu từ server mà không xóa bản sửa local

Offline-first vẫn cần tải dữ liệu server để người dùng thấy thay đổi từ các thiết bị khác. Nhưng **refresh** không nên trực tiếp thay toàn bộ Room bằng response mới nhất nếu có bản sửa chưa gửi.

### Quy tắc merge tối thiểu

| Trạng thái note local | Response server | Hướng xử lý |
| --- | --- | --- |
| Chưa có note local | Có note được phép xem | Insert dữ liệu server vào Room |
| Local SYNCED, server revision mới | Có bản server mới | Update Room theo revision hợp lệ |
| Local PENDING | Server trả bản cũ hoặc mới | **Giữ bản sửa local**; xem xét revision, merge/đánh dấu conflict |
| Local CONFLICT | Server thay đổi tiếp | Giữ bản sửa và thông tin conflict; không tự overwrite |
| Server trả 503/timeout | Local có dữ liệu | Giữ nội dung Room, phát cảnh báo refresh |
| Server trả 200 danh sách rỗng | Local có note PENDING | Không xóa note PENDING vì chưa thấy trên server |
| Server cho biết note đã bị xóa | Local cũng đã SYNCED | Áp dụng chính sách tombstone/xóa đồng bộ |
| Server cho biết note đã bị xóa | Local có sửa chưa gửi | Xử lý delete-vs-edit conflict, không tự xóa bản sửa |

**Không dùng phép `DELETE FROM notes` toàn bộ trước khi insert response mỗi lần refresh.** Hành vi đó phá offline-first nếu API thất bại giữa chừng hoặc local còn thay đổi chưa gửi.

### Cập nhật nhiều bảng phải nhất quán

Nếu API trả danh sách 100 ghi chú cùng metadata lần đồng bộ thành công, Repository có thể ghi trong transaction để:

- Upsert các note hợp lệ không xung đột.
- Cập nhật revision và metadata cần thiết.
- Ghi mốc `lastSuccessfulSyncMillis` sau khi dữ liệu được áp dụng thành công.
- Giữ nguyên notes/drafts/outbox chưa được server xác nhận.

Nếu request timeout, **không cập nhật `lastSuccessfulSyncMillis`** như thể đã refresh thành công. Nếu server API có phân trang, chỉ áp dụng quy tắc hoàn tất đồng bộ sau khi các trang cần thiết đã xử lý theo giao thức.

### Lần đầu cài app khi offline

Một cơ sở dữ liệu Room rỗng có thể mang hai nghĩa:

1. Người dùng **chưa từng tải ghi chú** xuống máy.
2. Server đã xác nhận **không có ghi chú nào** và app lưu kết quả đó.

Để phân biệt, lưu metadata như `hasCompletedInitialSync` theo tài khoản. UI có thể hiển thị:

- “Chưa có ghi chú trên thiết bị. Bạn vẫn có thể tạo ghi chú mới.”
- “Bạn chưa tải dữ liệu từ server trên thiết bị này.”
- “Danh sách đã được đồng bộ và hiện đang trống.”

**Một lỗi mạng không biến Empty thành NotFound.** Giữ sự khác nhau giữa chưa tải, danh sách trống đã xác nhận và không đọc được Room.

## 22. Bảo vệ bản đang gõ và bản nháp khi app bị kết thúc

Việc **sửa khi không có Internet** gồm ít nhất hai tình huống:

- Người dùng **nhấn Lưu**, transaction Room đã commit và outbox đã lưu: dữ liệu bền vững.
- Người dùng **đang gõ** nhưng chưa nhấn Lưu: phần nội dung mới có thể chỉ ở form state.

Không nên tuyên bố “ứng dụng không bao giờ mất bản sửa offline” nếu chỉ lưu dữ liệu khi người dùng nhấn Lưu và không bảo vệ nội dung đang gõ.

### Ba cấp độ giữ state

| Cấp | Ví dụ | Độ bền |
| --- | --- | --- |
| Compose `remember` | TextField trong composition | Không bảo đảm qua việc tạo lại màn hình/process |
| `rememberSaveable` hoặc `SavedStateHandle` | Giá trị form nhỏ, tình trạng đang sửa | Hỗ trợ một số trường hợp khôi phục saved state, không thay database |
| Room `note_drafts` | Nội dung bản nháp quan trọng đã commit | Bền vững sau process death/đóng mở app thông thường, theo chính sách lưu trữ ứng dụng |

### Autosave draft khác enqueue outbox mỗi phím gõ

Nếu TextField phát onValueChange 30 lần, không nên tạo ngay 30 request update tới server. Một chiến lược hợp lý:

1. Khi người dùng gõ, cập nhật UI state ngay.
2. Sau một khoảng ngừng gõ có kiểm soát (debounce), ghi bản nháp vào **Room**.
3. Khi người dùng nhấn **Lưu** hoặc chế độ auto-commit theo sản phẩm kích hoạt, chuyển nội dung thành note chính và outbox **trong một transaction**.
4. Nếu ứng dụng đóng giữa hai lần autosave, chỉ hứa khôi phục đến mốc draft đã commit.
5. Khi draft/sửa note có thay đổi ở thiết bị khác, không tự thay toàn bộ form người dùng đang nhập bằng response đến muộn.

Một ví dụ ý tưởng:

```text
TextField → form state trong ViewModel
          → debounce → Room note_drafts
          → Bấm Lưu → Room notes + outbox (transaction)
          → WorkManager gửi khi có mạng
```

Với tài liệu lớn hoặc dữ liệu quan trọng, cân nhắc nút Lưu rõ ràng và chỉ báo “Bản nháp đã được lưu trên thiết bị”, không phụ thuộc hoàn toàn vào debounce nếu người dùng có thể đóng ứng dụng ngay sau khi gõ.

### Khi lưu draft thất bại

Nếu storage đầy hoặc Room lỗi, UI cần báo **“Chưa lưu được bản nháp”**, giữ nội dung đang có trong form và cho phép thử lại hoặc sao chép. Không tự xóa TextField khi một query Room thất bại. Trạng thái lỗi local này khác lỗi HTTP 503 của server.

## 23. Giới hạn dữ liệu, pin và băng thông khi kết nối chập chờn

Mạng yếu có thể khiến ứng dụng liên tục bắt đầu rồi hủy request. Một thiết kế tốt cần cân bằng tính kịp thời với giới hạn tài nguyên.

### Nguyên tắc tối ưu

- **Không polling mỗi giây** chỉ để biết server có mạng. Dùng Room Flow cho dữ liệu local và cơ chế refresh có chính sách.
- **Không enqueue WorkManager khi mỗi emission của Room Flow xuất hiện.** Lệnh được tạo ở đường ghi nghiệp vụ; scheduler chỉ xử lý chúng.
- **Không upload ảnh lớn nếu chưa lưu bản sao cục bộ ổn định.** URI tạm có thể hết quyền khi Worker chạy.
- **Không tạo request mới vô hạn** khi server trả 429/503; dùng backoff và giới hạn.
- **Không lấy mọi ghi chú từ server sau mỗi lần Activity `onResume()`.** Dùng thông tin freshness, TTL và các thao tác refresh rõ ràng khi cần.
- **Không chạy một Worker vô hạn** nếu queue tiếp tục có lệnh mới. Xử lý theo lô, có checkpoint, sau đó lên lịch đợt tiếp theo.
- **Không xóa command DONE quá sớm** nếu backend idempotency retention và cơ chế đối soát còn cần thông tin đó. Có thể dọn theo chính sách lưu trữ.
- **Không coi mobile data luôn miễn phí.** Ràng buộc `NetworkType.UNMETERED` có thể được áp dụng cho upload lớn nếu sản phẩm cho phép trì hoãn.
- **Không tự giải mã dữ liệu quá lớn trên main thread.** Room/Repository/Worker chịu trách nhiệm xử lý I/O theo dispatcher phù hợp.
- **Không log token hoặc nội dung ghi chú riêng tư** trong thông báo mạng, lỗi worker hay telemetry.

### Có cần backoff ở cả HTTP client và WorkManager?

Nếu một interceptor OkHttp tự retry request nhiều lần và WorkManager lại retry nhiều lần, số request thực tế có thể tăng nhanh. Cần chọn chính sách rõ ràng:

- Retry rất ngắn trong HTTP client **chỉ** khi an toàn và được kiểm soát.
- Retry dài hơn/đợi điều kiện mạng qua WorkManager.
- Mọi retry của cùng thao tác giữ **commandId** và payload.
- Đếm và ghi nhận attempt thực tế ở tầng phù hợp để điều tra mà không mất quyền riêng tư.

**Retry-After** do backend trả có thể yêu cầu trì hoãn theo số giây hoặc HTTP-date. WorkManager backoff thông thường không tự bảo đảm tôn trọng thời điểm này chính xác; nếu contract đòi hỏi, cần mô hình hóa điều kiện thời gian trong bộ điều phối.

## 24. Kiểm thử Room transaction thật: mất mạng không chặn lưu

Một bài test tích hợp DAO nên bắt đầu với **Room in-memory database**, không cần server. Nó xác minh cả bản ghi note **và** command được lưu trong một giao dịch.

Ví dụ Android instrumentation:

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LocalOfflineSaveTest {

    private lateinit var db: NotebookDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun savesNoteAndOutboxWithoutNetwork() = runBlocking {
        db.noteDao().upsert(
            NoteEntity(
                localId = "local-42",
                accountId = "A",
                remoteId = "remote-731",
                title = "Ôn Kotlin",
                body = "",
                updatedAtMillis = 1_000L,
                serverRevision = 7L,
                syncState = "SYNCED"
            )
        )

        val commandId = LocalNotesWriter(db)
            .saveExistingNote(
                accountId = "A",
                localId = "local-42",
                title = "Ôn Compose và Flow",
                body = "Room + WorkManager",
                nowMillis = 2_000L
            )

        val saved = db.noteDao()
            .getNote("A", "local-42")

        assertNotNull(saved)
        assertEquals("Ôn Compose và Flow", saved?.title)
        assertEquals("PENDING", saved?.syncState)

        val commands = db.outboxDao().listPending(
            accountId = "A",
            limit = 10
        )

        assertEquals(1, commands.size)
        assertEquals(commandId, commands.single().commandId)
        assertEquals("UPDATE", commands.single().commandType)
        assertEquals("local-42", commands.single().noteLocalId)
    }
}
```

**Kết luận của bài test:** ghi local thành công **không cần Internet**. Nó kiểm hai hàng dữ liệu đúng sau commit, nhưng chưa kiểm rollback khi insert outbox thất bại hay hành vi Worker.

### Test rollback là bắt buộc

Để chứng minh transaction nguyên tử, tạo một tình huống **insert command thất bại có kiểm soát**:

1. Bắt đầu với note có title “Cũ”.
2. Gọi một phiên bản hàm save cho phép truyền commandId cố định đã tồn tại trong index unique.
3. Thử cập nhật title thành “Mới” và insert command trùng commandId trong cùng `withTransaction`.
4. Xác nhận hàm ném lỗi.
5. Đọc lại Room: title vẫn **“Cũ”**, không có command mới.

Ví dụ ở mục 8 tự tạo UUID, nên để test lỗi trùng commandId một cách xác định, bạn có thể **inject commandId generator** hoặc tách hàm transaction nhận commandId. Đừng viết test chỉ mong hai UUID ngẫu nhiên tự trùng nhau.

### Test Flow cập nhật sau lưu

Thu `dao.observeActiveNotes("A")` bằng **Turbine** (hoặc công cụ kiểm soát emission) rồi thực hiện save. Kỳ vọng collector nhận title mới và syncState PENDING. Nếu test dùng `distinctUntilChanged()`, so sánh đối tượng danh sách theo giá trị để tránh nhầm thay đổi không liên quan.

## 25. Kiểm thử mạng chập chờn bằng MockWebServer và test Worker

Một unit/integration test mạng nên chạy được lặp lại, không cần ngắt Wi-Fi thật mỗi lần.

**OkHttp MockWebServer** có thể mô phỏng:

- HTTP 201/200 hợp lệ.
- 401, 403, 409/412, 429/503.
- Request timeout hoặc socket ngắt giữa giao tiếp.
- Server trả lại cùng ACK cho hai request có chung idempotency key.
- Hai lần request cùng lệnh với header/payload đúng.
- Response 200 nhưng thiếu remoteId/revision — không được coi là ACK hợp lệ.

### Ví dụ hai response, một command

Giả sử contract server bảo đảm idempotency cho `commandId=cmd-A`:

```kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer

val server = MockWebServer()

// Lượt đầu: server tạm quá tải, client giữ command.
server.enqueue(
    MockResponse()
        .setResponseCode(503)
        .setHeader("Retry-After", "5")
        .setBody(
            """{"error":{"code":"SERVICE_UNAVAILABLE"}}"""
        )
)

// Lượt sau: server xác nhận cùng thao tác.
server.enqueue(
    MockResponse()
        .setResponseCode(201)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "remoteId": "remote-731",
              "revision": 8,
              "commandId": "cmd-A"
            }
            """.trimIndent()
        )
)
```

**Đây chỉ là fixture**, không tự làm ứng dụng retry. Test thật cần tạo Retrofit/OkHttp với `server.url("/")`, gọi processor hai lần theo chính sách rồi dùng `server.takeRequest()` để xác nhận **cùng Idempotency-Key** và payload. Server test phải được `start()` và `shutdown()` theo vòng đời test.

### Test matrix cho điều kiện mạng biến động

| Tình huống | Điều phải xác minh |
| --- | --- |
| Offline ngay trước khi bấm Lưu | Room có note mới và command; UI báo SavedOnDevice |
| Mạng có lại sau khi đã lưu | WorkManager bắt đầu xử lý queue theo điều kiện |
| Rớt mạng trong request POST CREATE | Không tạo commandId mới; server có thể đã tạo note |
| 503 rồi 201 | Command không mất; ACK hợp lệ được commit một lần |
| 429 Retry-After | Không retry dồn dập |
| 401 token hết hạn | Không retry vô hạn; giữ queue và yêu cầu auth đúng account |
| 403 truy cập sai tài khoản | Không tự gửi bằng tài khoản khác hoặc tiết lộ nội dung |
| 412 revision đã đổi | Giữ sửa local, trạng thái CONFLICT |
| ACK cũ đến sau khi người dùng sửa lần hai | Không ghi đè title/body mới bằng snapshot cũ |
| App bị kết thúc sau local transaction, trước enqueue | Outbox còn và được scheduling reconciliation phát hiện |
| App bị kết thúc khi command là SENDING | Recovery theo lease/reconcile, không tự gửi trùng thiếu kiểm soát |
| Room đang có Content, GET refresh trả 503 | UI giữ Content, thêm warning |
| WorkManager kết thúc với WaitingForUser | WorkInfo có thể success nhưng note vẫn chưa SYNCED |
| Chuyển A sang B khi request A đang chạy | Không hiển thị/đồng bộ dữ liệu A theo phiên B |
| Hai lệnh cho cùng một note | Được gửi đúng thứ tự, không bỏ qua bản tạo ban đầu |
| Bấm Lưu hai lần khi local transaction đang chạy | ViewModel không tạo hai lệnh cho cùng một click |
| Chưa từng tải cache, đang offline | UI báo chưa có dữ liệu local chứ không xác nhận server rỗng |

### Test bằng emulator/thiết bị thật

MockWebServer không mô phỏng hoàn toàn radio, DNS, Doze, process death và thay đổi mạng của Android. Trước phát hành, bổ sung kiểm thử trên emulator/thiết bị:

1. Tắt mạng, mở note đã cache và lưu thay đổi.
2. Mở lại app sau khi force-stop hoặc để hệ thống kết thúc tiến trình theo công cụ test phù hợp; kiểm dữ liệu Room còn.
3. Bật Wi-Fi rồi chuyển sang mạng di động trong lúc sync.
4. Xác minh các bản ghi không bị tạo trùng trên backend.
5. Đăng xuất A, đăng nhập B và xem đúng dữ liệu B.
6. Đổi hướng màn hình, quay về danh sách, kiểm StateFlow không mất trạng thái pending.

**Đừng dùng `Thread.sleep()` như cơ chế đồng bộ chính của test.** Với coroutine, dùng test dispatcher/virtual time khi phù hợp; với network socket thật của MockWebServer, dùng timeout và tín hiệu chờ có giới hạn. WorkManager có testing library để điều khiển worker/constraints trong bài test riêng.

## 26. Bài thực hành: ghi chú khi mạng mất liên tục

Giả sử một ứng dụng sổ tay đã có các dữ kiện **ban đầu**:

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản hiện tại | **A** |
| Ghi chú | `localId="local-42"`, `remoteId="remote-731"` |
| Tiêu đề Room ban đầu | **“Ôn Kotlin”** |
| `serverRevision` | **7** |
| `syncState` | **SYNCED** |
| Outbox của tài khoản A | **Rỗng** |
| Kết nối | **Đang online nhưng có thể rớt bất cứ lúc nào** |
| Backend | Hỗ trợ `If-Match` và `Idempotency-Key` theo hợp đồng của bài |

**Các tình huống A–H dưới đây là độc lập**, mỗi câu bắt đầu từ trạng thái ban đầu này trừ khi có dữ kiện riêng trong câu. Không cộng dồn số lệnh hay revision giữa các câu.

### Câu A — mất mạng trước khi nhấn Lưu

Mạng mất, người dùng đổi tiêu đề thành **“Ôn Compose và Flow”** rồi bấm Lưu. Transaction Room thành công. Hỏi UI hiển thị gì và trong Room/outbox cần còn những gì?

### Câu B — rớt mạng giữa request

Worker gửi `cmd-A` với payload sửa note 42, rồi kết nối mất trước khi client nhận phản hồi. Có thể xóa cmd-A hay tạo cmd-B để retry ngay không?

### Câu C — mạng có lại rồi mất tiếp

Sau khi Room có một command PENDING, mạng bật trong 2 giây rồi tắt. WorkManager chưa kịp hoàn tất. Có được đổi `syncState` sang SYNCED khi phát hiện `NetworkType.CONNECTED` không?

### Câu D — ACK cũ và bản sửa mới

User lưu **“Bản 1”** thành cmd-A, rồi tiếp tục lưu **“Bản 2”** thành cmd-B trước khi cmd-A ACK. Khi server trả thành công cmd-A, Room đang hiển thị “Bản 2”. Sau ACK, title trong Room phải là gì?

### Câu E — xung đột revision

Thiết bị B đã sửa note trên server từ revision 7 lên 8. Thiết bị A gửi `If-Match: "v7"` và nhận 412. Có nên bỏ If-Match rồi gửi lại không? UI phải bảo vệ điều gì?

### Câu F — tạo note mới offline

Người dùng tạo ghi chú mới khi không có mạng, localId do app sinh là `local-new-9`. Server chưa có remoteId. Người dùng sửa thêm hai lần trước khi WorkManager chạy. Queue nên có thứ tự logic gì và cần tránh hành vi nào?

### Câu G — lỗi auth khi đổi tài khoản

Outbox của A có cmd-A đang chờ. Người dùng đăng xuất A và đăng nhập B. Worker của A không còn token A. Có được dùng token B để gửi cmd-A không?

### Câu H — Room đã lưu nhưng scheduler thất bại

Transaction ghi note + command hoàn tất, nhưng `enqueueUniqueWork()` không được xác nhận thành công. Giao diện có nên báo “Không lưu được ghi chú” không? Hệ thống cần cơ chế nào để tiếp tục?

### Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | Room lưu title mới, `syncState=PENDING`; outbox có một command UPDATE ổn định. UI báo **“Đã lưu trên thiết bị · Chờ đồng bộ”**, không báo SYNCED. |
| **B** | Không biết chắc server đã xử lý chưa. Giữ **cùng commandId và payload**; retry cùng idempotency key nếu server bảo đảm, hoặc RECONCILE trước. Không xóa command khi chưa có ACK. |
| **C** | **Không.** CONNECTED chỉ là điều kiện mạng, không phải ACK. Lệnh ở queue vẫn cần xử lý. |
| **D** | **“Bản 2”**; chỉ cập nhật metadata/revision và trạng thái cmd-A. Còn cmd-B chưa xử lý nên ghi chú chưa SYNCED. |
| **E** | Không tự bỏ `If-Match`; giữ bản sửa local, lưu thông tin conflict, tải bản server mới khi có quyền và cho người dùng giải quyết. |
| **F** | **CREATE trước, UPDATE thứ nhất, UPDATE thứ hai** theo localId ổn định. Không tạo CREATE mới mỗi lần sửa, không gửi UPDATE trước khi có remoteId từ CREATE ACK, không đổi idempotency key của lần retry. |
| **G** | **Không**. Queue thuộc tài khoản A; phải có token/quyền tương ứng hoặc park cho tới khi A đăng nhập lại. Không trộn dữ liệu A vào B. |
| **H** | **Không**. Room đã commit nên local save thành công. Outbox vẫn bền vững; reconciliation khi app mở lại hoặc bộ lập lịch theo chính sách sẽ enqueue lại, và UI vẫn báo chờ đồng bộ. |

### Bài tập coding mở rộng

Dựa trên Entity và DAO ở mục 6–8, hoàn thiện các phần còn khuyết:

1. **OutboxProcessor:** chọn–claim một lệnh theo đúng thứ tự, kiểm account và payloadVersion.
2. **Retry:** với timeout, giữ commandId; có idempotency contract thì retry an toàn, nếu không có thì RECONCILE.
3. **ACK:** update remoteId/revision và đánh dấu DONE trong một transaction, không ghi đè bản sửa local mới.
4. **Conflict:** lưu snapshot/revision server riêng, giữ bản sửa local và phát trạng thái CONFLICT.
5. **Scheduler recovery:** khi app khởi động, phát hiện queue chưa giải quyết và đề nghị lên lịch WorkManager.
6. **UI:** hiển thị ba nhãn khác nhau: **Đã lưu trên thiết bị**, **Đang đồng bộ**, **Cần giải quyết xung đột**; không dùng `isOnline` làm state duy nhất.

**Kiểm tra đạt yêu cầu khi:** tắt/bật kết nối nhiều lần không làm mất ghi chú, không tạo note trùng và không báo “Đã đồng bộ” trước khi backend ACK được ghi về Room.

## 27. Những lỗi thường gặp

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Disable nút Lưu khi offline | Người dùng không thể sửa ghi chú đã cache | Lưu Room trước, sync sau |
| Chỉ lưu form trong `remember` | Dễ mất bản đang gõ khi UI bị tạo lại | Saved state cho nhỏ, Room drafts cho dữ liệu bền |
| Gọi API trước rồi mới lưu Room | Mạng rớt làm người dùng tưởng mất nội dung | Local transaction + outbox |
| Lưu note và command ở hai transaction khác nhau | Có note PENDING nhưng không có lệnh | Một `withTransaction()` |
| Coi enqueue work là server đã nhận | Báo SYNCED sai | Chỉ báo sau ACK và Room commit |
| Tin `isOnline=true` là backend hoạt động | Lỗi khi captive portal, 503, auth | Xử lý HTTP response và IOException thật |
| Tạo commandId mới mỗi lần retry | Server có thể tạo thao tác trùng | Reuse idempotency key |
| Biến mọi SENDING sau crash thành PENDING vô điều kiện | Có thể gửi trùng request chưa rõ kết quả | Lease/reconcile hoặc idem contract |
| Gửi UPDATE trước CREATE ACK | Chưa có remoteId/revision | Giữ thứ tự theo local note |
| Xóa Room khi GET trả 503 | Mất dữ liệu offline | Giữ cache, lỗi refresh riêng |
| Xóa note PENDING vì không thấy trong response GET | Mất bản chưa đồng bộ | Merge theo trạng thái/revision |
| Retry vô hạn khi 401/403/412 | Tốn pin, không tiến triển | Park auth/conflict cần xử lý |
| Nhầm 412 với lỗi mạng | Bỏ qua xung đột và ghi đè | Đọc precondition, giữ local |
| ACK cũ ghi đè title mới | Mất bản sửa người dùng | ACK chỉ cập nhật metadata/queue |
| Dùng token B cho command A | Rò rỉ dữ liệu chéo tài khoản | Account scope và xác minh quyền |
| `KEEP` được coi là bảo đảm không bỏ lệnh | Race lúc worker kết thúc | Reconciliation queue sau scheduling |
| Worker quá nhiều lệnh không có giới hạn | Giữ công việc chạy quá lâu | Xử lý lô, checkpoint/retry |
| Room Flow được dùng làm audit log từng save | Có thể thiếu emission trung gian | Outbox/event log riêng |
| Test chỉ khi mạng ổn định | Không phát hiện mất ACK/duplicate | Mock timeout, 503, process death |
| Hardcode trạng thái "Đã đồng bộ" sau lưu | Thông tin sai cho người dùng | State SYNCED chỉ từ xác nhận server |

## 28. Checklist trước khi phát hành

- [ ] Đọc ghi chú đã cache trong Room mà không gọi mạng.
- [ ] Sửa/lưu được nội dung khi mạng không khả dụng.
- [ ] Room có transaction ghi note + outbox, lỗi một phần thì rollback.
- [ ] Ghi chú tạo mới có localId ổn định, remoteId có thể null.
- [ ] Mỗi command có commandId/idempotency key ổn định và payload version.
- [ ] Có quy tắc thứ tự cho CREATE và UPDATE của cùng ghi chú.
- [ ] Có cơ chế recovery khi command còn SENDING sau crash.
- [ ] Không retry request tạo/sửa thiếu idempotency khi không biết server đã xử lý hay chưa.
- [ ] WorkManager có network constraint, backoff và giới hạn xử lý theo lô.
- [ ] Lỗi enqueue WorkManager không xóa command vừa commit trong Room.
- [ ] Có reconciliation khi queue còn command mà không có work đang chạy.
- [ ] 401/403/409/412/422/429/503/timeout được phân loại riêng.
- [ ] UI phân biệt local save, pending, syncing, synced, conflict và local error.
- [ ] Server refresh không ghi đè bản sửa local PENDING.
- [ ] Cùng account/note ID được kiểm quyền ở cả local và backend.
- [ ] Không dùng token của account khác khi Worker gửi lệnh.
- [ ] Form state và draft có chính sách khôi phục khi app bị kết thúc.
- [ ] Không xóa file đính kèm local khi chưa có xác nhận upload và chính sách cleanup.
- [ ] Không dùng WorkManager/Room Flow để tạo command mới từ mỗi emission.
- [ ] Test trên Room thật với rollback và quan sát Flow.
- [ ] Test mạng chập chờn, ACK bị mất, retry cùng ID, xung đột, logout và process death.
- [ ] Test trên emulator/thiết bị với mạng chuyển trạng thái thực tế.
- [ ] String hiển thị qua resources, UI có accessibility và thông điệp không gây hiểu nhầm.
- [ ] Telemetry/nhật ký không chứa token hoặc nội dung ghi chú nhạy cảm.

## 29. Ghi nhớ

- **Offline-first = lưu và đọc từ Room trước; mạng phục vụ đồng bộ về sau.** Không chặn người dùng sửa chỉ vì Internet mất.
- **Room là nguồn sự thật của UI; outbox là nguồn sự thật của các thao tác cần gửi.** WorkManager chỉ là bộ lập lịch/thi hành, không thay bảng lệnh nghiệp vụ.
- **Lưu note và outbox trong cùng transaction** trước khi báo “Đã lưu trên thiết bị”. Nếu scheduling hỏng, command vẫn còn để phục hồi.
- **Mạng CONNECTED không phải server ACK.** Timeout hoặc mất kết nối có thể xảy ra sau khi server đã xử lý request.
- **Retry cùng idempotency key và payload**, hoặc đối soát trạng thái server nếu không có bảo đảm idempotency. Không tự tạo request mới sau mỗi lần mất mạng.
- **CREATE → UPDATE có thứ tự**, nhất là ghi chú mới chưa có remoteId. Worker phải xử lý claim, crash recovery và lệnh RECONCILE có kiểm soát.
- **Không overwrite bản sửa local bởi response server cũ**; 409/412 là tình huống xung đột cần giải quyết, không phải lý do retry vô hạn.
- **Compose + StateFlow** phản ánh dữ liệu cục bộ và trạng thái đồng bộ; Room vẫn bền khi người dùng rời màn hình hoặc Worker chạy sau.
- **Dữ liệu ngoại tuyến có quyền sở hữu**: không đọc/sync ghi chú A bằng phiên B.
- Chỉ công bố **“Đã đồng bộ”** sau khi phản hồi server hợp lệ được xác nhận và commit về Room.

### Tài liệu tham khảo

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguyên tắc local source of truth, đồng bộ và xử lý xung đột.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): UI layer, data layer và repository.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): dữ liệu local, DAO, transaction và Flow.
- [Android Developers — Kotlin Flow on Android](https://developer.android.com/kotlin/flow): quan sát dữ liệu và xử lý bất đồng bộ.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): chia sẻ state và lifecycle.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): collectAsStateWithLifecycle và hiển thị state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có điều kiện, retry và backoff.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/testing): kiểm thử work và constraints.
- [Android Developers — Network connectivity](https://developer.android.com/develop/connectivity/network-ops/reading-network-state): tín hiệu mạng và NetworkCallback.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): định nghĩa status và điều kiện HTTP.
- [OkHttp MockWebServer](https://square.github.io/okhttp/): kiểm thử HTTP request và phản hồi giả theo phiên bản OkHttp đang dùng.
