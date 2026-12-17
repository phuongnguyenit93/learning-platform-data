# Thiết kế hành động widget không phụ thuộc tiến trình ứng dụng đang sống

Một người dùng ghim **widget ghi chú** ra màn hình chính Android. Widget hiển thị một việc cần làm, chẳng hạn **“Đọc lại đề cương”**, cùng nút **“Đánh dấu hoàn tất”**. Sau vài giờ, hệ thống kết thúc tiến trình của ứng dụng để thu hồi bộ nhớ. Người dùng **không mở ứng dụng**, chỉ chạm nút trên widget.

Nếu hành động dựa vào một `ViewModel` đang sống, singleton chứa danh sách ghi chú trong RAM hoặc một `CoroutineScope` của màn hình từng mở, thao tác dễ thất bại. Nhưng nếu hành động được giao cho một thành phần Android có thể được hệ thống **tạo mới khi cần**, đọc dữ liệu bền vững từ **Room**, áp dụng thay đổi bằng **transaction** và lên lịch đồng bộ bằng **WorkManager**, nó không cần tiến trình ứng dụng cũ vẫn tồn tại.

Bài **“Thiết kế hành động widget không phụ thuộc tiến trình ứng dụng đang sống”** thuộc chương **Thông báo và widget**, lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel/StateFlow**, lưu trữ bằng **Room**, đồng bộ khi offline và xử lý tác vụ nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Trọng tâm không phải chỉ tạo một widget trông đẹp, mà là thiết kế **hợp đồng hành động bền vững, an toàn qua cold start, không mất thao tác và không truy cập nhầm tài khoản**.

> **Phân biệt ngay từ đầu:** “Không phụ thuộc tiến trình đang sống” nghĩa là **không giữ logic/dữ liệu bắt buộc trong một instance process cũ**. Nó **không có nghĩa** Android sẽ luôn khởi chạy ứng dụng ngay lập tức trong mọi hoàn cảnh: force-stop, user profile bị khóa, hạn chế nền, widget bị xóa hoặc nhà sản xuất thiết bị có thể ảnh hưởng việc giao sự kiện. Vì vậy, phải có cơ chế phát hiện và khôi phục trạng thái khi ứng dụng hoạt động trở lại.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vòng đời **AppWidgetHost, AppWidgetProvider/GlanceAppWidgetReceiver, ActionCallback, process** và khác biệt với Activity/Compose UI.
2. Mô tả vì sao Android có thể tạo tiến trình mới để nhận thao tác widget sau khi tiến trình cũ bị kết thúc.
3. Chọn **Glance `actionRunCallback`**, `actionStartActivity` hoặc `PendingIntent`/BroadcastReceiver theo hành động.
4. Thiết kế action **ngắn, tự đủ ngữ cảnh, không dựa ViewModel hoặc singleton state trong RAM**.
5. Lưu mapping **widget instance → accountId/noteId** và trạng thái nghiệp vụ trong Room, không tin hoàn toàn extras.
6. Tạo thao tác **idempotent** “đặt hoàn tất” thay cho toggle dễ bị bấm trùng khi phân phối sự kiện lặp.
7. Ghi thay đổi note + outbox trong **một transaction Room**, rồi lên lịch WorkManager để đồng bộ khi đủ điều kiện.
8. Xử lý **khoảng hở giữa Room commit và WorkManager enqueue** bằng reconciliation.
9. Khi callback chưa kịp hoàn thành, biết cách phân biệt các trạng thái **chưa commit**, **đã commit nhưng widget chưa vẽ lại**, **đã gửi nhưng server chưa ACK**.
10. Ngăn widget của tài khoản A bị thao tác bằng phiên/token của tài khoản B.
11. Tránh truyền nội dung bí mật/token trong `ActionParameters`, `Intent` extras hoặc `WorkRequest.Data`.
12. Làm mới widget từ snapshot bền vững mà không phụ thuộc `collectAsStateWithLifecycle` hay Activity foreground.
13. Thiết kế `PendingIntent` an toàn với request code/data identity, flags, exported receiver và kiểm tra quyền.
14. Kiểm thử bằng **cold process start**, Room file-backed, action idempotency, mất mạng, account switch, restore và widget bị xóa.
15. Nhận biết giới hạn của `AppWidgetProviderInfo.updatePeriodMillis`, periodic work, force-stop và cơ chế cập nhật widget của host.

## 2. Widget không phải một màn hình Activity thu nhỏ

Widget ở màn hình chính được **host** (thường là launcher) hiển thị. Ứng dụng của bạn cung cấp nội dung/cập nhật và xử lý sự kiện; nó không sở hữu một Activity đang mở liên tục phía sau widget.

### Các thành phần chính

| Thành phần | Vai trò | Có thể biến mất rồi được tạo lại? |
| --- | --- | --- |
| **AppWidgetHost / launcher** | Chứa widget trên home screen | Có, theo vòng đời host/thiết bị |
| **AppWidgetProvider** | BroadcastReceiver xử lý sự kiện widget của nền tảng | Có; instance có thể được tạo theo mỗi đợt sự kiện |
| **GlanceAppWidgetReceiver** | Receiver kết nối AppWidget nền tảng với Glance | Có |
| **GlanceAppWidget** | Mô tả UI widget bằng Glance, tạo bản hiển thị | Có; không giữ state nghiệp vụ trong trường object |
| **ActionCallback** | Xử lý action từ Glance, có thể chạy sau cold start | Có; không dựa vào object callback cũ |
| **Activity/Compose ViewModel** | Quản lý UI khi màn app đang mở | Có thể bị hủy và không tồn tại khi widget được bấm |
| **Room / DataStore** | Lưu dữ liệu bền vững trong app storage | Còn qua process death theo điều kiện storage/backup |
| **WorkManager** | Lập lịch công việc có thể trì hoãn, dùng cơ chế persistence | Có thể chạy sau khi Activity đóng, theo hệ thống |

### Điều cần hiểu

Từ một lần bấm widget, Android có thể cần **khởi động tiến trình ứng dụng trước khi gọi receiver/callback**. Vì thế mọi đường xử lý sự kiện phải chịu được:

- Object repository từ RAM **chưa từng được tạo** trong process mới.
- Activity và ViewModel **không tồn tại**.
- Trạng thái “người dùng đang đăng nhập” cần được **đọc từ nguồn lưu trữ/credential thật**, không từ một biến.
- Widget đã được pin từ nhiều ngày trước; nội dung callback có thể liên quan một note/account đã thay đổi.
- Event được phát tới đúng một instance widget trong khi có nhiều widget cùng loại.

### Điều không nên hứa

Một widget **không được bảo đảm** bấm là mở callback đúng tức thì dưới mọi trạng thái OS. Người dùng có thể force-stop app, tắt/cấm app, xóa widget hoặc thiết bị bị khóa bởi Direct Boot. Thiết kế cần có màn hình/notification để xem trạng thái khi hoạt động trở lại, không dựa vào lời hứa “bấm một lần là chắc chắn server đã đồng bộ”.

## 3. Yêu cầu nghiệp vụ của ví dụ

Ứng dụng cho phép ghim một ghi chú dạng việc cần làm. Widget có:

- Tiêu đề ngắn: “Việc cần làm”.
- Nội dung tóm tắt: “Đọc lại đề cương”.
- Trạng thái: “Chưa hoàn tất” hoặc “Đã hoàn tất”.
- Nút: **“Đánh dấu hoàn tất”**.
- Chạm vào nội dung: mở màn hình chi tiết ghi chú trong ứng dụng.

### Dữ liệu giả định

```text
Tài khoản: acct-A
Note:       note-42
Revision:   7
completed:  false

Widget instance:
  appWidgetId: 108
  accountId:   acct-A
  noteId:      note-42

WorkManager:
  chưa có lượt đồng bộ đang chạy
```

Sau khi người dùng bấm hoàn tất:

```text
Room notes:
  (acct-A, note-42)
  revision = 8
  completed = true
  syncStatus = PENDING

Room outbox:
  commandId = cmd-unique-8
  accountId = acct-A
  noteId = note-42
  revision = 8
  operation = SET_COMPLETED
  completedSnapshot = true

Widget:
  lần cập nhật tiếp theo hiển thị "Đã hoàn tất"

Server:
  chưa được tuyên bố đã ACK
```

**Điều cốt lõi:** thao tác **cục bộ** hoàn thành khi Room transaction commit, **không phải** khi WorkManager bắt đầu hoặc server đã phản hồi. Giao diện có thể thông báo “Đã lưu trên thiết bị, chờ đồng bộ” nếu đang ngoại tuyến.

## 4. Chuỗi sự kiện khi process cũ đã chết

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Launcher / AppWidgetHost
    participant A as Android process mới
    participant C as Glance ActionCallback
    participant DB as Room
    participant WM as WorkManager
    participant S as Server
    Note over A: Tiến trình ứng dụng trước đó không tồn tại
    U->>H: Bấm "Đánh dấu hoàn tất"
    H->>A: Dispatch PendingIntent/widget action
    A->>A: Application khởi tạo hạ tầng khi cần
    A->>C: onAction(context, glanceId, params)
    C->>DB: Lookup widget binding + active account
    DB-->>C: account A / note-42
    C->>DB: Transaction: note.done=true + outbox
    DB-->>C: Commit thành công
    C->>WM: Yêu cầu sync phù hợp
    C->>H: Yêu cầu Glance update (đọc snapshot mới)
    Note over C,H: Callback kết thúc; không giữ process sống
    WM->>DB: Đọc outbox khi đến lượt
    WM->>S: Request token A + commandId
    S-->>WM: ACK hợp lệ
    WM->>DB: Commit trạng thái SYNCED đúng revision
    WM->>H: Yêu cầu update widget
```

### Những điểm process có thể chết

| Thời điểm | Trạng thái có thể quan sát | Recovery |
| --- | --- | --- |
| Trước callback được gọi | Chưa có thay đổi | Chờ tương tác tiếp theo/khả năng host giao lại, không hứa callback sẽ được phát lại |
| Trong lúc đọc cấu hình | Room không thay đổi | Widget hiển thị snapshot trước; lần sau đọc lại |
| Trước Room commit | Transaction rollback hoặc chưa bắt đầu | Không coi action thành công |
| Sau Room commit, trước enqueue | Note + outbox đã bền vững | Reconciliation đánh thức WorkManager |
| Sau enqueue, trước widget update | Note đã đổi, widget có thể còn UI cũ | Update widget lần sau từ Room |
| Server đã ACK, trước ACK Room | Outbox chưa đánh dấu xong | Retry/reconcile cùng command ID |
| Widget bị xóa sau khi click | Room có thể đã commit hợp lệ | Không cố cập nhật widget ID đã bị xóa; note vẫn đúng |

Một API callback trả về hay một tiến độ UI **không phải** điểm quyết định dữ liệu; **Room commit** và **server ACK** phải được phân biệt.

## 5. Chọn cách xử lý action: ba kiểu thao tác

| Ý định người dùng | Cách phù hợp | Vì sao |
| --- | --- | --- |
| “Đánh dấu hoàn tất” (ngắn, local) | Glance `actionRunCallback` hoặc receiver nhỏ | Đọc Room, transaction, update widget |
| “Mở editor ghi chú” | `actionStartActivity` hoặc `PendingIntent.getActivity` | Cần Activity, Navigation, quyền edit |
| “Đồng bộ lên server ngay khi có mạng” | Callback ghi outbox rồi WorkManager | Callback không chạy HTTP dài |
| “Tải tệp lớn ngay và cần tiến độ liên tục” | Activity/foreground UI → đánh giá UIDT/FGS hoặc WorkManager thích hợp | Không đưa tác vụ dài trực tiếp vào receiver |
| “Refresh nội dung widget” | Action ngắn: đọc repository, yêu cầu cập nhật; nếu network thì schedule work | Tránh giữ callback lâu |
| “Trả lời tin nhắn trực tiếp” | Notification RemoteInput/mutable PendingIntent với contract riêng | Không đánh đồng widget click với remote input |

### Glance hay RemoteViews truyền thống?

**Jetpack Glance** cho phép mô tả app widget bằng cú pháp gần Compose, nhưng **không chạy như một cây Compose Activity thông thường**; nó tạo nội dung tương thích với hệ thống widget. Với app đã dùng View/RemoteViews, có thể xử lý action thông qua `PendingIntent` tới receiver/service/activity theo quy định.

Cả hai hướng phải tuân cùng nguyên tắc: **sự kiện có thể đến sau khi tiến trình app trước đó bị kill; hành động phải cold-start-safe**.

## 6. Anti-pattern: callback giữ ViewModel hoặc singleton state

Sai:

```kotlin
object CurrentWidgetState {
    var openNoteId: String? = null
    var notesViewModel: NotesViewModel? = null
}

fun onWidgetMarkDoneWrong() {
    CurrentWidgetState.notesViewModel
        ?.markDone(CurrentWidgetState.openNoteId)
}
```

`NotesViewModel` là class giả định của app, không phải API widget. Khi process bị hệ thống hủy:

```text
CurrentWidgetState.openNoteId = null
CurrentWidgetState.notesViewModel = null
```

Callback có thể trở thành **no-op âm thầm**: người dùng bấm nhưng không có gì xảy ra.

### Anti-pattern khác: giữ dữ liệu trong field receiver

```kotlin
class BadWidgetReceiver : AppWidgetProvider() {
    private var latestNoteId: String? = null

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        super.onReceive(context, intent)
        // latestNoteId không có bảo đảm tồn tại từ lần gọi cũ.
    }
}
```

Receiver không được thiết kế như một object sống mãi giữa các lần phát broadcast.

### Đúng vai trò của callback

Callback chỉ nên nhận **định danh nhỏ**, tự mở/đọc repository, kiểm quyền và thực hiện transaction. Nó không cần Activity, ViewModel hay một state in-memory từ lần render trước.

## 7. Ba lớp trạng thái cần lưu đúng chỗ

| Trạng thái | Nơi giữ | Có thể phụ thuộc RAM? |
| --- | --- | --- |
| Nội dung/hoàn tất/revision của note | **Room** | Không |
| Ý định chưa đồng bộ + command ID | **Room outbox** | Không |
| Widget nào đang ghim note/account nào | Room hoặc persistent widget configuration store | Không |
| Tài khoản/phiên đang hợp lệ | Persistent session metadata + credential provider, có kiểm quyền | Không chỉ RAM |
| Vị trí cuộn/animation tạm của Activity | ViewModel/Compose state | Có thể |
| Cache render widget | Host/Glance internals | Không dùng làm nguồn sự thật nghiệp vụ |
| Lịch retry | WorkManager + reconciliation | Không chỉ một callback in RAM |

### Không lưu secret vào widget parameters

`ActionParameters`, Intent extras và WorkManager `Data` **không phải kho mật khẩu hay bearer token**. Chỉ truyền selector cần thiết (widget ID, note ID hoặc action type) rồi kiểm tra lại với dữ liệu đã lưu.

Nếu app có nhiều tài khoản, không lấy `accountId` từ widget text/extras như bằng chứng được phép. Quyền và mapping phải được xác minh trong repository và phía server.

## 8. Định danh của một widget instance

Hai widget cùng class có thể ghim **hai ghi chú khác nhau**:

```text
Widget #108 → acct-A / note-42
Widget #109 → acct-A / note-88
Widget #207 → acct-B / note-42
```

Sử dụng một biến `currentNoteId` chung cho mọi widget sẽ khiến chúng hiển thị/chỉnh nhầm note.

### Widget ID và GlanceId

- AppWidget nền tảng dùng `appWidgetId` (số nguyên do host/hệ thống quản lý).
- Glance cung cấp `GlanceId` để định danh instance khi cập nhật.
- Khi cần liên hệ với cấu hình nền tảng, dùng cơ chế chuyển đổi do `GlanceAppWidgetManager` cung cấp cho version đang dùng.
- Widget có thể bị xóa rồi ghim lại với ID mới: mapping là **vòng đời của instance**, không phải ID vĩnh viễn của ghi chú.

### Model binding persisted

```kotlin
import androidx.room.Entity

@Entity(tableName = "widget_bindings")
data class WidgetBindingEntity(
    @androidx.room.PrimaryKey
    val appWidgetId: Int,
    val accountId: String,
    val noteId: String,
    val lastUpdatedAtEpochMillis: Long
)
```

Khi người dùng cấu hình widget:

1. Xác nhận account đang được phép.
2. Cho chọn note của account đó.
3. Ghi `WidgetBindingEntity` vào Room.
4. Chỉ sau commit mới yêu cầu render widget.
5. Nếu widget bị xóa, dọn binding theo callback/reconciliation; **không xóa note gốc hoặc outbox**.

**Lưu ý:** `appWidgetId` là selector được quản lý bởi host, không phải bí mật. Vẫn cần kiểm tính hợp lệ/membership của instance hiện tại.

## 9. Note và outbox cần có account scope

Dữ liệu note minh họa:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val completed: Boolean,
    val localRevision: Long,
    val syncStatus: String
)
```

Hai account có thể có cùng `noteId` mà không cùng dữ liệu:

```text
(acct-A, note-42) → "Đọc lại đề cương"
(acct-B, note-42) → "Gửi báo cáo"
```

Nếu action chỉ truy vấn `WHERE noteId=:noteId` mà không lọc `accountId`, widget A có thể chỉnh note B.

### Outbox command

```kotlin
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = [
            "accountId", "status", "createdAtEpochMillis"
        ]),
        Index(value = [
            "accountId", "noteId", "localRevision"
        ])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val operation: String,
    val completedSnapshot: Boolean,
    val status: String,
    val createdAtEpochMillis: Long
)
```

### Vì sao phải snapshot completed?

Một command “set completed=true” phải giữ ý định logic ổn định qua retry. Nếu user tiếp tục đổi note trước khi WorkManager gửi, command cũ không nên tự lấy payload mới nhất dưới cùng `commandId`.

Trong sản phẩm, nhiều revision cùng note cần chính sách **thứ tự/gộp lệnh** để tránh ghi đè remote không đúng. Bài tập trung vào bảo toàn ý định widget, không thay bài quản lý xung đột đa thiết bị.

## 10. Session metadata cho chính sách single-active-account

Widget ghim note A có thể vẫn hiển thị sau khi người dùng logout A và login B. Action phải kiểm tra **owner của widget** với session hợp lệ trước khi sửa dữ liệu.

Ví dụ session metadata trong Room (chỉ định danh, **không lưu access token**):

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "active_account")
data class ActiveAccountEntity(
    @PrimaryKey val id: Int = 0,
    val accountId: String?,
    val sessionGeneration: Long
)
```

### Vì sao lưu cùng Room database?

Khi đọc binding và active account trong **cùng Room transaction**, thao tác widget và việc ghi session metadata bởi quy trình login/logout có thể được điều phối thống nhất. Nếu active account chỉ là DataStore còn widget binding ở Room, cần xử lý race liên kho riêng; không nên xem một `sessionFlow.value` được cache là bất biến đã xác minh.

### Giới hạn của metadata

`ActiveAccountEntity` **không phải bằng chứng server session còn hiệu lực**. Nó chỉ hỗ trợ chính sách nội bộ “widget của tài khoản nào được phép thao tác trên local DB”. Việc đồng bộ vẫn phải lấy credential hợp lệ theo account và server tiếp tục kiểm quyền tài nguyên.

### Cần thỏa điều kiện bổ sung

- Khi logout/login, cập nhật metadata bằng transaction theo chính sách app.
- Đối với dữ liệu doanh nghiệp nhạy cảm, nếu user bị thu hồi quyền khi offline, cần local authorization/retention policy chặt hơn.
- Không tự chuyển binding widget A sang B chỉ vì session hiện tại là B.
- Nếu app có **multi-account concurrent session** được thiết kế rõ, policy có thể cho widget A hoạt động bằng credential A ngay khi B active; phải triển khai quyền riêng, không tự áp dụng mẫu single-active này.

## 11. Room DAO: đọc binding, session, note và ghi trong transaction

### WidgetBindingDao

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface WidgetBindingDao {
    @Query(
        """
        SELECT * FROM widget_bindings
        WHERE appWidgetId = :widgetId
        LIMIT 1
        """
    )
    suspend fun find(
        widgetId: Int
    ): WidgetBindingEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(
        binding: WidgetBindingEntity
    )

    @Query(
        """
        DELETE FROM widget_bindings
        WHERE appWidgetId = :widgetId
        """
    )
    suspend fun delete(
        widgetId: Int
    ): Int
}
```

### ActiveAccountDao

```kotlin
@Dao
interface ActiveAccountDao {
    @Query(
        "SELECT * FROM active_account WHERE id = 0"
    )
    suspend fun findCurrent(): ActiveAccountEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(value: ActiveAccountEntity)
}
```

### NoteDao

```kotlin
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
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        UPDATE notes
        SET completed = 1,
            localRevision = :newRevision,
            syncStatus = 'PENDING'
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND completed = 0
          AND localRevision = :expectedRevision
        """
    )
    suspend fun markCompletedIfUnchanged(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newRevision: Long
    ): Int

    @Query(
        """
        UPDATE notes
        SET syncStatus = 'SYNCED'
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :ackRevision
        """
    )
    suspend fun markSyncedIfCurrent(
        accountId: String,
        noteId: String,
        ackRevision: Long
    ): Int
}
```

### OutboxDao

```kotlin
@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(
        value: OutboxCommandEntity
    )

    @Query(
        """
        SELECT COUNT(*) FROM outbox_commands
        WHERE accountId = :accountId
          AND status IN ('PENDING', 'IN_FLIGHT')
        """
    )
    suspend fun countUnackedForAccount(
        accountId: String
    ): Int
}
```

**Ý nghĩa:** thao tác “đánh dấu hoàn tất” chỉ chạy với row note có đủ `accountId`, `noteId` và revision. `UPDATE ... completed=0` ngăn bấm lặp tạo revision/outbox mới không cần thiết.

## 12. Khai báo NotesDatabase

Một database minh họa với các entity đã nêu:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        WidgetBindingEntity::class,
        ActiveAccountEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun widgetBindingDao(): WidgetBindingDao
    abstract fun activeAccountDao(): ActiveAccountDao
    abstract fun outboxDao(): OutboxDao
}
```

### Khi áp dụng vào app đã phát hành

Nếu app hiện có Room schema khác, **không dán database version=1 rồi bật destructive migration**. Phải bổ sung entity và tạo migration bảo toàn note/outbox. Widget binding cũng có vòng đời riêng; schema migration không nên tự gán note A cho account B chỉ vì activeAccount thay đổi.

### Chỉ dữ liệu bền vững mới quyết định

Một `ViewModel` có thể giữ `isCompleted=true` để hiển thị tức thì trong Activity, nhưng khi widget được bấm ở process khác/lần chạy khác, **DAO** phải cho biết dữ liệu mới nhất. Không đồng bộ bằng cách gọi method ViewModel qua global reference.

## 13. Một transaction widget action có điều kiện

Hành động “đặt completed=true” cần idempotent: cùng một widget bị bấm hai lần sau cold start chỉ nên tạo **một thay đổi logic** nếu note vẫn completed=true.

### Trả kết quả rõ ràng

```kotlin
sealed interface WidgetMarkDoneResult {
    data class Changed(
        val accountId: String,
        val noteId: String
    ) : WidgetMarkDoneResult

    data object AlreadyDone : WidgetMarkDoneResult
    data object NotConfigured : WidgetMarkDoneResult
    data object AccountMismatch : WidgetMarkDoneResult
    data object NoteMissing : WidgetMarkDoneResult
}
```

### Repository

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class WidgetNotesRepository(
    private val db: NotesDatabase,
    private val newCommandId: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    suspend fun markDoneFromWidget(
        widgetId: Int,
        expectedNoteId: String?,
        now: Long
    ): WidgetMarkDoneResult = db.withTransaction {
        val binding = db.widgetBindingDao().find(
            widgetId
        ) ?: return@withTransaction
            WidgetMarkDoneResult.NotConfigured

        // Action parameter là selector, không phải quyền.
        if (expectedNoteId != null &&
            expectedNoteId != binding.noteId
        ) {
            return@withTransaction
                WidgetMarkDoneResult.NotConfigured
        }

        val currentSession =
            db.activeAccountDao().findCurrent()

        if (currentSession?.accountId !=
            binding.accountId
        ) {
            return@withTransaction
                WidgetMarkDoneResult.AccountMismatch
        }

        val note = db.noteDao().find(
            binding.accountId,
            binding.noteId
        ) ?: return@withTransaction
            WidgetMarkDoneResult.NoteMissing

        if (note.completed) {
            return@withTransaction
                WidgetMarkDoneResult.AlreadyDone
        }

        val nextRevision = note.localRevision + 1L
        val affected =
            db.noteDao().markCompletedIfUnchanged(
                accountId = note.accountId,
                noteId = note.noteId,
                expectedRevision = note.localRevision,
                newRevision = nextRevision
            )

        check(affected == 1) {
            "Note changed while marking completed"
        }

        db.outboxDao().insert(
            OutboxCommandEntity(
                commandId = newCommandId(),
                accountId = note.accountId,
                noteId = note.noteId,
                localRevision = nextRevision,
                operation = "SET_COMPLETED",
                completedSnapshot = true,
                status = "PENDING",
                createdAtEpochMillis = now
            )
        )

        WidgetMarkDoneResult.Changed(
            accountId = note.accountId,
            noteId = note.noteId
        )
    }
}
```

### Điều transaction bảo đảm

- Nếu widget chưa cấu hình, không sửa note.
- Nếu tài khoản B đang active nhưng binding thuộc A, không sửa note A.
- Nếu binding trỏ note đã bị xóa, không tạo lệnh “ảo”.
- Nếu note đã completed, bấm lặp không tạo revision hoặc command mới.
- Nếu note chưa completed, note **và outbox** commit cùng nhau.
- Nếu insert outbox thất bại, update note cũng rollback.
- Callback có thể chết sau commit; lần sau Room vẫn còn thay đổi.

### Cảnh báo về idempotency của thao tác khác

“**Toggle** trạng thái” (`completed = !completed`) không idempotent: bấm hai lần có thể trả về trạng thái ban đầu. Nếu UX bắt buộc toggle, phải thiết kế **action/event ID ổn định**, dedup và version precondition theo từng lần bấm. Ở bài này chọn **set true** để giảm rủi ro trùng sự kiện.

### Cần thêm trong production

- Kiểm overflow/tính tăng đơn điệu của revision.
- Thứ tự các command sửa cùng note.
- Trạng thái account/permission local được quản lý transaction nhất quán.
- Một cơ chế xử lý race nếu user **đánh dấu chưa hoàn tất** đồng thời từ Activity và Widget.
- Cách nhập nguyên trạng thái server và merge khi có xung đột đa thiết bị.

## 14. AppWidgetProvider / Glance receiver được tạo lại thế nào?

Với **AppWidgetProvider** truyền thống, Android có thể instantiate receiver khi cần nhận broadcast, gọi `onReceive()`/`onUpdate()` và các callback liên quan. Với **Jetpack Glance**, `GlanceAppWidgetReceiver` đứng ở ranh giới nền tảng, còn `GlanceAppWidget` cung cấp nội dung và `ActionCallback` xử lý click.

### Không phụ thuộc static singleton state

Một trường:

```kotlin
object WidgetProcessCache {
    var initialized = false
    var pinnedNoteTitle: String? = null
}
```

không thể chứng minh có đúng title sau cold start. Cũng không nên dùng `lateinit var repository` được set bởi Activity `onCreate()`; widget có thể là **entry point đầu tiên** của process.

### Dependency injection cold-start-safe

Phụ thuộc phải có đường tạo từ `applicationContext` hoặc container của `Application` được khởi tạo khi process bắt đầu, không yêu cầu một Activity đã chạy.

Ví dụ contract của dependency graph:

```kotlin
interface WidgetGraph {
    val notesRepository: WidgetNotesRepository
    val widgetSnapshotReader: WidgetSnapshotReader
    val scheduler: OutboxSyncScheduler
}
```

Application cung cấp graph lazily:

```kotlin
import android.app.Application
import android.content.Context

class NotesApplication : Application() {
    val widgetGraph: WidgetGraph by lazy(
        LazyThreadSafetyMode.SYNCHRONIZED
    ) {
        createWidgetGraph(applicationContext)
    }
}

fun createWidgetGraph(
    appContext: Context
): WidgetGraph {
    // Integration point: tạo Room, DAO, scheduler,
    // credential provider bằng DI thật của dự án.
    return TODO("Cấu hình WidgetGraph trong ứng dụng")
}
```

**Điều quan trọng:** `TODO` là chỗ cấu hình DI còn thiếu, không phải implementation có thể đem chạy. Sản phẩm thật dùng Hilt/custom Application container/DAO factory phù hợp, tạo đủ dependency ngay cả khi **widget action là điểm kích hoạt process đầu tiên**.

### Không giữ Activity context

`WidgetGraph` nên dùng `applicationContext` cho Room/WorkManager. Không cache tham chiếu Activity hoặc lifecycle owner của màn hình cũ để tránh leak và crash sau khi UI bị hủy.

## 15. Glance: định nghĩa widget độc lập với Activity

Trong Glance, có thể dùng `GlanceAppWidget` và `GlanceAppWidgetReceiver` để cung cấp widget. Khi render, lấy **snapshot có thể đọc lại** từ repository.

### Model snapshot

```kotlin
sealed interface WidgetSnapshot {
    data object NeedsConfiguration : WidgetSnapshot
    data object NeedsLogin : WidgetSnapshot
    data object NoteUnavailable : WidgetSnapshot

    data class Note(
        val noteId: String,
        val title: String,
        val completed: Boolean,
        val syncPending: Boolean
    ) : WidgetSnapshot
}

interface WidgetSnapshotReader {
    suspend fun snapshotFor(
        appWidgetId: Int
    ): WidgetSnapshot
}
```

Repository xây snapshot từ Room binding, account session, note và trạng thái outbox. Nó **không** tạo từ một `StateFlow.value` trong ViewModel đang sống.

### Glance widget

```kotlin
import android.content.Context
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.LocalContext
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.provideContent
import androidx.glance.layout.Column
import androidx.glance.layout.fillMaxSize
import androidx.glance.text.Text
import androidx.glance.appwidget.Button
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.action.actionParametersOf

class PinnedNoteWidget : GlanceAppWidget() {

    override suspend fun provideGlance(
        context: Context,
        id: GlanceId
    ) {
        val widgetId =
            GlanceAppWidgetManager(context)
                .getAppWidgetId(id)

        val graph =
            (context.applicationContext as NotesApplication)
                .widgetGraph

        // Suspended read trước provideContent; snapshot bền vững.
        val snapshot =
            graph.widgetSnapshotReader.snapshotFor(widgetId)

        provideContent {
            Column(
                modifier = GlanceModifier.fillMaxSize()
            ) {
                when (snapshot) {
                    WidgetSnapshot.NeedsConfiguration ->
                        Text("Hãy cấu hình widget")

                    WidgetSnapshot.NeedsLogin ->
                        Text("Đăng nhập để xem ghi chú")

                    WidgetSnapshot.NoteUnavailable ->
                        Text("Ghi chú không còn khả dụng")

                    is WidgetSnapshot.Note -> {
                        Text(snapshot.title)

                        if (snapshot.completed) {
                            Text("Đã hoàn tất")
                        } else {
                            Button(
                                text = "Đánh dấu hoàn tất",
                                onClick = actionRunCallback<
                                    MarkDoneWidgetAction
                                >(
                                    parameters = actionParametersOf(
                                        NoteIdKey to snapshot.noteId
                                    )
                                )
                            )
                        }

                        if (snapshot.syncPending) {
                            Text("Đã lưu trên thiết bị")
                        }
                    }
                }
            }
        }
    }
}
```

`NoteIdKey` và `MarkDoneWidgetAction` được định nghĩa ở mục kế tiếp. Glance có các composable và modifier **riêng**, không thể tùy ý đưa Material3 `Scaffold`/`ViewModel` như trong màn Compose Activity vào widget.

### Vì sao snapshot nạp trước `provideContent`?

`provideGlance` là suspend function, phù hợp với việc lấy một snapshot từ Room trước khi tạo nội dung hiển thị. Widget không cần một collector `collectAsStateWithLifecycle` gắn Activity luôn sống. Khi dữ liệu thay đổi, ta **yêu cầu cập nhật widget** để đọc snapshot mới.

### Không kết luận render widget = query network xong

Nếu snapshot chỉ có dữ liệu local, widget vẫn hoạt động lúc offline. Tác vụ lấy dữ liệu remote mới nên được thực hiện qua repository/scheduler thích hợp, không nhồi một HTTP request dài vào mỗi lần Glance dựng UI.

## 16. Glance actionRunCallback: callback tự khởi tạo mọi thứ

Khai báo key action chỉ chứa selector note ID:

```kotlin
import androidx.glance.action.ActionParameters

val NoteIdKey = ActionParameters.Key<String>(
    "noteId"
)
```

Action callback:

```kotlin
import android.content.Context
import androidx.glance.GlanceId
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.action.ActionParameters

class MarkDoneWidgetAction : ActionCallback {

    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters
    ) {
        val graph =
            (context.applicationContext as NotesApplication)
                .widgetGraph

        val widgetId =
            GlanceAppWidgetManager(context)
                .getAppWidgetId(glanceId)

        val noteIdFromAction = parameters[NoteIdKey]
        val outcome = graph.notesRepository.markDoneFromWidget(
            widgetId = widgetId,
            expectedNoteId = noteIdFromAction,
            now = System.currentTimeMillis()
        )

        if (outcome is WidgetMarkDoneResult.Changed) {
            // Công việc đã persist, có thể tiếp tục offline.
            // Scheduler tự dùng WorkManager, không network ở đây.
            graph.scheduler.requestSync(outcome.accountId)
        }

        // Bất kể changed/already-done/account-mismatch:
        // render lại snapshot Room thay vì tin UI cũ.
        PinnedNoteWidget().update(
            context,
            glanceId
        )
    }
}
```

### Vì sao code này cold-start-safe?

1. Không dùng Activity hoặc ViewModel hiện tại.
2. Graph có thể khởi tạo từ Application khi process mới.
3. Binding và note được đọc từ Room.
4. Account session được kiểm trong transaction.
5. Update local + outbox được commit trước khi schedule.
6. Glance update lấy snapshot mới.
7. Không cần giữ callback sống cho đến khi server ACK.

### Đừng tự nhận callback là công việc nền dài hạn

`ActionCallback.onAction` là điểm xử lý tương tác của widget. Nó không nên thực hiện upload file hàng trăm MB, sleep chờ mạng hoặc spin đến khi server lên. Với việc kéo dài, **persist ý định** và điều phối qua WorkManager/UIDT/FGS nếu phù hợp.

### Nếu action parameter rỗng?

Ví dụ repository có thể dựa vào binding để xác định note. Tuy nhiên trong production, cần quyết định rõ behavior khi thiếu ID: từ chối hoặc dùng binding đã xác minh, không dùng default `currentNoteId` từ RAM. Một giá trị selector không khớp binding phải bị từ chối.

## 17. GlanceAppWidgetReceiver và AndroidManifest

Receiver Glance tối giản:

```kotlin
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver

class PinnedNoteWidgetReceiver :
    GlanceAppWidgetReceiver() {

    override val glanceAppWidget: GlanceAppWidget =
        PinnedNoteWidget()
}
```

Manifest (trích phần liên quan):

```xml
<application
    android:name=".NotesApplication">

    <receiver
        android:name=".widget.PinnedNoteWidgetReceiver"
        android:exported="true">
        <intent-filter>
            <action
                android:name="android.appwidget.action.APPWIDGET_UPDATE" />
        </intent-filter>
        <meta-data
            android:name="android.appwidget.provider"
            android:resource="@xml/pinned_note_widget_info" />
    </receiver>
</application>
```

Đây chỉ là đoạn Manifest minh họa. Trong app thật, giữ nguyên các thuộc tính `application` khác; tên package của `NotesApplication` và `PinnedNoteWidgetReceiver` phải khớp cấu trúc source. Receiver này là điểm tích hợp với widget host; **không** tự đặt `exported=true` cho mọi receiver action nội bộ khác.

### Metadata widget

Tệp XML do app cung cấp tại `res/xml/pinned_note_widget_info.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="96dp"
    android:updatePeriodMillis="0"
    android:initialLayout="@layout/widget_initial_loading"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
```

`@layout/widget_initial_loading` là layout placeholder mà dự án phải tạo để hỗ trợ lần render đầu. `updatePeriodMillis="0"` thể hiện **không dựa vào periodic update của AppWidgetProvider**; ứng dụng sẽ phát update khi dữ liệu thay đổi và qua cơ chế reconciliation.

### Vì sao dùng explicit receiver?

Hệ thống cần biết widget provider và metadata. Khi launcher pin widget, receiver/Glance có thể được gọi ngay cả khi màn hình ứng dụng không mở, miễn điều kiện hệ điều hành cho phép phân phối sự kiện.

### Chú ý export và quyền

Các receiver có mục đích tích hợp với host có yêu cầu tiếp nhận sự kiện khác receiver chỉ xử lý hành động nội bộ. Với action nội bộ, ưu tiên explicit component và `exported=false` cùng xác minh input. Không tin một broadcast có ID widget bất kỳ là quyền đọc/sửa note.

## 18. Đồng bộ: WorkManager không lấy token từ widget

Sau Room transaction, callback gọi scheduler:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class OutboxSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(accountId: String) {
        val request =
            OneTimeWorkRequestBuilder<NotesOutboxWorker>()
                .setInputData(
                    workDataOf(
                        "accountId" to accountId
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

        workManager.enqueueUniqueWork(
            "outbox-sync:$accountId",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

`NotesOutboxWorker` là Worker của ứng dụng, cần được định nghĩa và tạo bằng WorkerFactory/Hilt nếu có dependency thêm. Hàm chỉ yêu cầu lịch chạy, **không bảo đảm server đồng bộ ngay**.

### Quy tắc Worker

- Đọc **outbox persisted**, không nhận toàn bộ payload qua `Data`.
- Với command của A, lấy credential **cho A**, không dùng token của account B đang active.
- Nếu thiếu credential A, giữ command A ở `NEEDS_AUTH` theo chính sách.
- Retry network tạm bằng backoff khi còn phù hợp, nhưng không retry 401/403/409 vô hạn.
- Server dùng `commandId`/idempotency, version precondition khi cần.
- ACK trong Room với `accountId`, `noteId` và `localRevision`, không biến revision mới thành SYNCED khi ACK revision cũ.
- Có cơ chế reconciliation vì commit Room và enqueue WorkManager không phải một giao dịch phân tán.

### Không đồng nhất “widget bấm xong” với “work đã thành công”

Ngay sau bấm, widget có thể hiện “Đã hoàn tất — đang chờ đồng bộ”. Chỉ khi server ACK đúng command/revision và Room commit SYNCED mới thể hiện “Đã đồng bộ”.

## 19. Khoảng hở giữa Room transaction và enqueue

Vấn đề:

```text
t0 Callback bắt đầu.
t1 db.withTransaction { note.done=true; outbox.insert(...) } COMMIT.
t2 Process chết.
t3 scheduler.requestSync(...) chưa được gọi.
```

Room đã giữ ý định, nhưng WorkManager có thể **chưa có work**.

### Không có cách “transaction chung” đơn giản

`Room.transaction` không bao gồm `WorkManager.enqueue` trong cùng transaction SQLite nghiệp vụ. Nếu app coi enqueue là nơi duy nhất giữ ý định thì sẽ mất work khi process chết giữa hai bước.

### Thiết kế recovery

1. Mỗi thao tác local luôn commit outbox trước.
2. Sau commit, cố enqueue unique work.
3. Khi app mở/foreground, reconcile outbox chưa ACK.
4. Có thể đăng ký periodic reconciliation thích hợp **từ trước** theo chính sách Android.
5. Sau một batch WorkManager, kiểm lại pending và xử lý race lệnh mới đến ngay khi work sắp kết thúc.
6. Khi account xác thực lại, đánh thức queue đúng account.
7. Khi widget được render/nhận sự kiện tiếp theo, có thể kiểm queue pending và đề nghị scheduler theo điều kiện phù hợp.

**Không hứa work chắc chắn được bật lại nếu process chết trước enqueue, không có reconciliation nào đã đăng ký và người dùng không bao giờ mở lại app.** Android không tự suy từ một hàng trong Room rằng ứng dụng muốn thực thi công việc.

## 20. Race: ExistingWorkPolicy.KEEP và lệnh mới

Kịch bản:

```text
A: Worker đang chạy, vừa kiểm tra outbox rỗng.
B: Widget click, transaction tạo command mới.
B: enqueueUniqueWork(... KEEP ...) thấy work A vẫn active,
   nên có thể không tạo work mới.
A: Worker kết thúc ngay sau đó.
```

Nếu không có một nguồn đánh thức khác, command mới có thể chờ lâu hơn mong đợi.

### Cách xử lý

- WorkManager Worker có **drain check** phù hợp khi kết thúc mỗi batch.
- Startup/foreground reconciliation.
- Periodic recovery đã đăng ký từ trước, với hiểu biết về minimum interval/quota.
- Có thể dùng cơ chế queue được quản lý bền vững và lịch lại theo trạng thái pending.
- Có telemetry `oldestPendingAge` để phát hiện command mắc kẹt.

### Đừng sửa bằng cách tạo một request mới mỗi mili giây

Tạo WorkRequest ồ ạt có thể phá quota/hiệu năng, không giải quyết đúng điểm race giữa hai database. Cần **một chính sách điều phối** chứ không phải vòng lặp vô hạn.

## 21. Update widget: chủ động render lại từ nguồn bền vững

Khi một action local đã commit, gọi:

```kotlin
PinnedNoteWidget().update(
    context,
    glanceId
)
```

Glance sẽ dựng lại nội dung. Trong ví dụ, `provideGlance()` đọc snapshot mới từ Room.

### Nếu note được sửa từ Activity thì sao?

Người dùng có thể mở app rồi đổi title note. Widget vẫn cần được cập nhật dù **không có click widget**. Repository/UI event sau commit có thể yêu cầu update những widget đang ghim note đó.

Nếu số widget nhỏ, có thể dùng:

```kotlin
PinnedNoteWidget().updateAll(context)
```

Nhưng hãy cân nhắc performance: `updateAll` có thể khiến nhiều widget đọc DB/rerender cùng lúc. Với lượng widget lớn, tìm các binding chịu ảnh hưởng và cập nhật từng GlanceId khi khả thi.

### Khi server ACK hoặc nhận dữ liệu mới

WorkManager sau khi commit Room cũng có thể yêu cầu cập nhật. UI cần phân biệt:

- Note local đã completed nhưng chưa sync.
- Server ACK revision tương ứng.
- Server cập nhật title/revision do thiết bị khác.
- Conflict cần người dùng chọn (không tự hiển thị “đã đồng bộ”).

**Update widget là một hiệu ứng hiển thị sau commit, không phải transaction bảo đảm dữ liệu.** Nếu process chết trước update, giá trị Room vẫn đúng và lần render tiếp có thể sửa UI.

## 22. Không dùng Flow/collectAsStateWithLifecycle trong widget như Activity

Một màn Compose Activity thường có:

```kotlin
val uiState by viewModel.uiState
    .collectAsStateWithLifecycle()
```

Thực hành này gắn với lifecycle owner và UI của app. **Glance widget không phải Activity Compose tree đang sống liên tục**. Không tự giữ collector vô hạn trong `GlanceAppWidget` để theo dõi Room.

### Cách đúng

- Render widget từ snapshot tại thời điểm update.
- Dùng repository/WorkManager để commit thay đổi.
- Sau commit, yêu cầu widget update.
- Đối với thay đổi từ nhiều nguồn, điều phối update qua service/worker/observer **được quản lý theo lifecycle thật**, không dựa một singleton listener của Activity.
- Chọn tần suất update hợp lý; Android/launcher có thể trì hoãn hoặc giới hạn update.

### Lưu ý Glance state

Glance có cơ chế state cho widget, nhưng **trạng thái UI nhỏ** không thay thế Room outbox hay ràng buộc account/note. Dùng persisted store cho nghiệp vụ và config cần chịu được process restart.

## 23. Widget đã pin nhiều ngày: tham số cũ phải được kiểm lại

Giả sử widget #108 được ghim với note A tại t0:

```text
t0: widget #108 → acct-A/note-42
t1: user xóa note-42 trong app
t2: host vẫn hiển thị snapshot cũ
t3: user bấm "Đánh dấu hoàn tất"
```

Nếu callback tin `NoteIdKey` như bằng chứng note tồn tại, có thể tạo lệnh đồng bộ sai.

### Repository cần kiểm

1. Widget #108 vẫn có binding hợp lệ?
2. Binding thuộc account nào?
3. Active session có cho phép account đó thao tác?
4. Note còn tồn tại trong namespace ấy?
5. Note đang ở trạng thái có thể thay đổi?
6. Action còn mang note ID trùng binding hoặc đã stale?
7. Đã completed chưa?
8. Nếu cần thay đổi, Room transaction có thể commit không?

Khi note bị xóa, trả `NoteMissing` và render “Ghi chú không còn khả dụng”, không tự tạo lại dữ liệu chỉ vì click cũ.

### Không dựa vào time-of-check/time-of-use ngoài transaction

Nếu load binding/note ở callback rồi chờ 10 giây trước khi update, người dùng có thể logout/đổi note trong khoảng đó. Đọc và ghi những dữ liệu liên quan trong **một transaction** để giảm race. Với quyền server, vẫn cần kiểm lại lúc gửi request.

## 24. Nếu dùng AppWidgetProvider và RemoteViews truyền thống

Không phải dự án nào cũng dùng Glance. Với `AppWidgetProvider` truyền thống, giao diện widget được tạo bằng `RemoteViews` và hành động click dùng `PendingIntent`. Bản chất thiết kế **không đổi**: Intent chỉ mang thông tin định tuyến, còn hành động thật phải kiểm từ Room.

### Ví dụ một PendingIntent gửi broadcast nội bộ

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

fun createMarkDonePendingIntent(
    context: Context,
    appWidgetId: Int
): PendingIntent {
    val intent = Intent(
        context,
        WidgetActionReceiver::class.java
    ).apply {
        action = WidgetActionReceiver.ACTION_MARK_DONE
        data = Uri.parse(
            "notes-widget://action/mark-done/$appWidgetId"
        )
        putExtra(
            WidgetActionReceiver.EXTRA_WIDGET_ID,
            appWidgetId
        )
    }

    return PendingIntent.getBroadcast(
        context,
        appWidgetId,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

Sau đó provider có thể gắn PendingIntent lên một view trong RemoteViews:

```kotlin
val pendingIntent =
    createMarkDonePendingIntent(
        context, appWidgetId
    )

val views = RemoteViews(
    context.packageName,
    R.layout.widget_note_legacy
)

views.setOnClickPendingIntent(
    R.id.markDoneButton,
    pendingIntent
)
```

Các resource `R.layout.widget_note_legacy` và `R.id.markDoneButton` phải tồn tại trong dự án. Widget host dùng RemoteViews theo khả năng nền tảng; không tự render mọi Composable AndroidX trong RemoteViews truyền thống.

### Quan trọng: dữ liệu Intent không phải quyền

`appWidgetId` ở URI/extras chỉ xác định **widget nào được click**. Receiver phải đọc binding widget từ Room rồi kiểm account/note trong transaction. Không truyền toàn bộ nội dung note hoặc access token vào Intent.

## 25. Receiver xử lý click phải ngắn và bền vững

Ví dụ dưới chỉ mô tả **cổng vào**, còn nghiệp vụ được đưa vào coroutine/repository.

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class WidgetActionReceiver : BroadcastReceiver() {

    companion object {
        const val ACTION_MARK_DONE =
            "app.action.WIDGET_MARK_DONE"
        const val EXTRA_WIDGET_ID = "appWidgetId"
    }

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != ACTION_MARK_DONE) {
            return
        }

        val widgetId = intent.getIntExtra(
            EXTRA_WIDGET_ID, -1
        )

        if (widgetId <= 0) return

        val pendingResult = goAsync()
        val appContext = context.applicationContext

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val graph =
                    (appContext as NotesApplication)
                        .widgetGraph

                val outcome =
                    graph.notesRepository.markDoneFromWidget(
                        widgetId = widgetId,
                        expectedNoteId = null,
                        now = System.currentTimeMillis()
                    )

                if (outcome is WidgetMarkDoneResult.Changed) {
                    graph.scheduler.requestSync(
                        outcome.accountId
                    )
                }

                // Dự án thật nên gọi updater cho
                // đúng appWidgetId sau commit.
                requestWidgetRender(appContext, widgetId)
            } finally {
                pendingResult.finish()
            }
        }
    }
}
```

`requestWidgetRender` là helper **do ứng dụng định nghĩa**, không phải API Android. Nó có thể chuyển `appWidgetId` sang GlanceId khi dùng Glance hoặc dùng `AppWidgetManager.updateAppWidget(...)` khi dùng RemoteViews.

### Hai cảnh báo đặc biệt về `goAsync()`

**Một:** `goAsync()` giúp receiver hoàn tất công việc bất đồng bộ **trong giới hạn thời gian receiver được hệ thống cho phép**. Nó **không** biến receiver thành foreground service, không cho phép chạy HTTP trong nhiều phút và không bảo đảm coroutine sống nếu process bị kill.

**Hai:** đoạn dùng `CoroutineScope(Dispatchers.IO)` ở đây là skeleton để minh họa `goAsync`. Một triển khai thực cần timeout hợp lý, exception handling và bảo đảm `PendingResult.finish()` được gọi trong mọi kết thúc logic. Đừng dùng `GlobalScope.launch` rồi bỏ qua giới hạn receiver.

### Manifest cho action receiver riêng

```xml
<receiver
    android:name=".widget.WidgetActionReceiver"
    android:exported="false" />
```

Vì đây là receiver action nội bộ do app tạo PendingIntent, thường không cần cho các app khác gửi broadcast trực tiếp. Các receiver chính thức của widget host và các receiver nội bộ **không có cùng nhu cầu exported**.

### Không đưa Room transaction vào main thread

`BroadcastReceiver.onReceive` chạy trong callback ngắn. Không dùng `runBlocking` để đợi query Room/network trên main; hãy dùng coroutine có deadline cho local operation hoặc scheduler phù hợp để persist ý định mà không giữ receiver lâu.

## 26. Khi chọn PendingIntent: identity và các flags

Với nhiều widget instance, cần tránh tình huống:

```text
Widget 108 → note-42
Widget 109 → note-88

Cả hai PendingIntent:
  getBroadcast(requestCode=0)
  action=MARK_DONE
  component=WidgetActionReceiver
  chỉ khác putExtra("appWidgetId", ...)
```

Android so sánh identity của PendingIntent/Intent theo những thành phần như action, data, component, categories, requestCode; **extras không tự tạo identity khác**. Vì vậy hai hành động có thể bị coi là cùng một PendingIntent và `FLAG_UPDATE_CURRENT` làm extras của widget này ghi đè widget kia.

### Cách phân biệt

- Request code riêng cho mỗi `appWidgetId`, khi phù hợp.
- `Intent.data` duy nhất cho action + widget ID.
- Với nhiều action trên cùng widget, thêm action vào URI/identity hoặc request code có phân biệt.
- Không dựa vào extras là yếu tố duy nhất.
- Tránh hash noteId làm request code mà không đánh giá collision.

### FLAG_IMMUTABLE và FLAG_MUTABLE

- Dùng `FLAG_IMMUTABLE` cho click action không cần bên nhận sửa Intent.
- `FLAG_MUTABLE` chỉ dùng khi API thực sự cần mutability, ví dụ trường hợp tương tác có remote input theo yêu cầu, và phải giới hạn phạm vi.
- Với phiên Android yêu cầu chỉ rõ tính mutable/immutable, omission có thể gây lỗi runtime.
- Không để Intent implicit mơ hồ khi có thể chỉ rõ component.
- Không đưa dữ liệu nhạy cảm trong PendingIntent extras; PendingIntent là **ủy quyền thực hiện action trong ngữ cảnh app**, nên càng phải kiểm đầu vào.

### Khả năng stale

PendingIntent của widget cũ có thể còn được host giữ trong một khoảng. Khi người dùng xóa hoặc cấu hình lại widget, receiver phải kiểm mapping hiện hành. Nếu binding không còn, action **không được sửa note cũ**.

## 27. Độ tin cậy: “click đã dispatch” chưa chắc “đã commit”

Cần phân biệt các mức:

| Mức | Điều đã xảy ra | Có được coi lưu thành công? |
| --- | --- | --- |
| Người dùng chạm nút | Host nhận tap | Chưa |
| Host phát PendingIntent | Intent được gửi theo cơ chế hệ thống | Chưa |
| Receiver/ActionCallback bắt đầu | Process/app handler chạy | Chưa |
| Repository bắt đầu transaction | Đang kiểm binding/account/note | Chưa |
| **Room commit thành công** | Note và outbox tồn tại bền vững | **Đã lưu cục bộ** |
| WorkManager enqueue thành công | Có lịch xử lý nền | Chưa đồng bộ server |
| Server ACK + Room ACK | Command được xác nhận đúng revision | **Đã đồng bộ** |

### Tại sao thứ tự quan trọng?

Nếu widget lập tức đổi text thành “Đã xong” chỉ dựa vào click mà Room transaction thất bại (DB đầy, session mismatch, note bị xóa), người dùng nhận thông tin sai. Để UX phản hồi nhanh, có thể hiện trạng thái “Đang lưu” tạm thời, nhưng phải render lại từ snapshot sau commit và xử lý thất bại.

### Có bảo đảm delivery đúng một lần không?

Không nên thiết kế dựa vào giả định rằng tap luôn dẫn đến chính xác một callback thành công hoặc rằng retry framework phát lại toàn bộ sự kiện trong mọi lỗi. Dùng operation **idempotent** và khả năng quan sát trạng thái ở Room.

## 28. Widget update và thay đổi từ Activity/WorkManager

Widget có thể cần làm mới vì **ba nguồn thay đổi**, không chỉ vì click trên widget:

1. Người dùng sửa note trong Compose Activity.
2. Action widget thay đổi note cục bộ.
3. WorkManager đồng bộ, nhận ACK hoặc cập nhật từ server.

### Pipeline nhất quán

```mermaid
flowchart LR
    ACT["Compose Activity"] --> REPO["Repository + Room"]
    WIDGET["Widget ActionCallback"] --> REPO
    WORK["WorkManager"] --> REPO
    REPO --> DB["Room commit"]
    DB --> EVENT["Widget refresh signal"]
    EVENT --> RENDER["GlanceAppWidget.update/updateAll"]
    RENDER --> SNAP["Read snapshot from Room"]
    SNAP --> HOST["Launcher displays widget"]
```

**Render là view của dữ liệu đã commit.** Không cố dùng widget state riêng để thay đổi note mà bỏ qua repository.

### Tránh update storm

Nếu một Worker nhận 500 thay đổi, gọi `updateAll` sau mỗi row có thể làm launcher/app dùng tài nguyên quá mức. Có thể gom update theo batch hoặc theo note/widget IDs bị ảnh hưởng, cùng nhịp thời gian phù hợp.

### Không dựa vào Activity đang foreground

Khi WorkManager hoàn tất trong lúc màn ứng dụng tắt, vẫn có thể yêu cầu widget update từ `applicationContext` nếu điều kiện hệ thống cho phép. Không cần Activity để call `update(context, glanceId)`.

## 29. updatePeriodMillis không bảo đảm “cập nhật liên tục”

Metadata AppWidget có `android:updatePeriodMillis`. Nếu bật giá trị dương, hệ thống có thể phát cập nhật định kỳ nhưng áp **mức tối thiểu và giới hạn**; không dùng nó như một timer chính xác cho tiến độ từng giây.

### Ví dụ ý tưởng sai

```xml
<appwidget-provider
    android:updatePeriodMillis="1000"
    ... />
```

Ý định “mỗi 1 giây vẽ lại widget” không phù hợp với lịch cập nhật AppWidget nền tảng. Android có giới hạn tần suất; host/system có thể trì hoãn.

### Thiết kế phù hợp

- Sau local transaction: request widget update.
- Sau sync ACK/remote data update: request widget update.
- Khi app vào foreground: có thể reconcile các widget đang ghim.
- Với dữ liệu cần cập nhật định kỳ, dùng WorkManager phù hợp khi không yêu cầu chính xác tới giây, và tôn trọng minimum interval/quota.
- Với đồng hồ/cập nhật liên tục đặc biệt, cần API/chức năng phù hợp thay vì ép mạng/DB mỗi giây.

**Một widget ghi chú nên được update khi dữ liệu thay đổi**, không cần vòng lặp bất tận chỉ để chứng minh process đang sống.

## 30. Widget bị xóa: dọn binding, không xóa note

Khi người dùng kéo widget khỏi home screen:

- Host có thể thông báo widget instance đã bị xóa.
- App cần dọn `WidgetBindingEntity(appWidgetId)`.
- Không xóa `NoteEntity` chỉ vì widget không còn.
- Không xóa outbox chưa ACK, vì đó là thay đổi người dùng đã tạo.
- Không tiếp tục gửi update riêng tới widget ID không tồn tại.
- Nếu có job cập nhật chỉ dành cho widget đó, có thể hủy khi không còn consumer.

### Tránh I/O dài trong onDeleted

`AppWidgetProvider.onDeleted(context, appWidgetIds)` là callback trong receiver, không nên chặn bằng hàng loạt thao tác database/network. Lên lịch cleanup ngắn/có kiểm soát hoặc sử dụng cơ chế bất đồng bộ đúng hạn.

### Nếu callback xóa không được giao?

Sau process death, user action hoặc tình trạng launcher riêng, không nên xem callback là nguồn duy nhất để dọn config. Khi app mở/có lịch bảo trì phù hợp, so sánh danh sách widget đang được host quản lý với mapping persisted và dọn những binding stale theo chính sách.

**Không để widget ID mới vô tình kế thừa binding riêng tư của một widget cũ** mà chưa qua xác minh account và note.

## 31. Widget chưa cấu hình và quá trình ghim widget

Một widget mới có thể chưa biết nên hiển thị note nào.

### Luồng đề xuất

1. Người dùng chọn widget từ launcher.
2. Hệ thống tạo `appWidgetId` và gọi bước setup/configuration nếu app yêu cầu.
3. App hiển thị danh sách note **thuộc tài khoản được phép**, không phải mọi note trong Room.
4. Người dùng chọn note-42.
5. App ghi `WidgetBindingEntity(appWidgetId, acct-A, note-42)` vào storage bền vững.
6. App cập nhật widget, trả kết quả cấu hình cho host theo contract tương ứng.
7. Khi widget click lần đầu sau một process kill, callback tra lại binding.

### Trường hợp user đóng configuration

Nếu người dùng hủy trước khi binding được commit, widget cần giữ trạng thái chưa cấu hình hoặc tuân theo hợp đồng hủy của host. Không tạo một binding ngẫu nhiên tới “note gần nhất” của account B chỉ vì thiếu lựa chọn.

### DataStore hay Room cho config?

- Room thuận tiện nếu binding cần join với note/account và transaction với session.
- DataStore có thể phù hợp cho config nhỏ nếu đã có cơ chế nhất quán và xử lý race đa store.
- Không phụ thuộc `rememberSaveable` hoặc field Activity để lưu binding cần sống qua process restart.

## 32. Đổi cấu hình widget khi Activity không còn

Giả sử người dùng đổi widget #108 từ note-42 sang note-88.

```text
Before:
  widget 108 → acct-A/note-42

After configuration commit:
  widget 108 → acct-A/note-88
```

Một PendingIntent cũ có thể còn trỏ note-42 vì launcher chưa nhận bản render mới. Action handler cần kiểm **selector noteId trong action** với binding persisted. Nếu không khớp, **không thực hiện**; yêu cầu render lại note-88.

### Không “sửa cho tiện”

Sai:

```kotlin
val noteId = parameters[NoteIdKey]
    ?: GlobalCache.lastEditedNoteId
```

Đúng: thiếu hoặc không khớp selector thì dùng **policy rõ** (từ chối / resolve qua binding đã xác minh) và kiểm quyền. Không suy ID từ ghi chú người dùng đang mở trước đó.

### Cập nhật giao diện sau đổi cấu hình

Một khi binding commit, render widget từ note-88 mới. Không giữ một object Glance widget đang giữ title note-42 trong field mutable.

## 33. Đổi tài khoản và dữ liệu nhạy cảm trên home screen

Widget có thể hiển thị khi thiết bị đang khóa, ở ngoài màn hình đăng nhập của app. Điều đó có nghĩa dữ liệu local riêng tư của A có thể tiếp tục hiện ở widget dù A đã logout.

### Chính sách tối thiểu cho single-active-account

- Khi A logout, những widget gắn A phải chuyển sang trạng thái **“Đăng nhập để xem ghi chú”** hoặc nội dung đã được redaction theo policy.
- Khi B login, không tự đổi binding A thành B.
- Không render title/body A trong giao diện widget dành cho phiên B.
- Khi A login lại, chỉ hiển thị dữ liệu A khi local authorization policy cho phép.
- Không dùng token B để sync command A.

### Lưu ý quan trọng về bản snapshot của launcher

Ngay cả khi app đã đổi Room trạng thái, **bản RemoteViews/Glance render cũ có thể còn hiển thị ở host cho đến khi cập nhật được giao**. Một tính năng có yêu cầu bảo mật cao không nên dựa **chỉ** vào việc phát update để xóa nội dung nhạy cảm khỏi launcher tức thời. Cần threat model/UX rõ và cân nhắc không hiển thị nội dung nhạy cảm trên widget ngay từ đầu.

### Có cần khóa sinh trắc trước mỗi click?

Một widget không thể coi `BiometricPrompt` là bằng chứng quyền server. Với thao tác thật sự nhạy cảm, lựa chọn an toàn hơn là **mở Activity có local gate/server reauth** thay vì cho phép một action silent trên home screen. Nếu user chỉ đánh dấu việc thông thường, có thể chấp nhận action cục bộ theo chính sách.

## 34. Cơ chế đồng bộ sau khi widget click khi offline

Kịch bản:

```text
t0: Người dùng đang offline.
t1: Widget click Mark Done.
t2: Room commit completed=true, outbox PENDING.
t3: WorkManager request có NetworkType.CONNECTED.
t4: Widget hiện "Đã hoàn tất — chờ đồng bộ".
t5: Nhiều giờ sau mới có mạng.
t6: WorkManager chạy, credential hợp lệ, server ACK.
t7: Room mark SYNCED, widget update.
```

### Điều phải giữ

- Local note đã hoàn tất dù mạng chưa có.
- Outbox command không biến mất trước ACK.
- Callback widget không tự mở vòng lặp retry network ở receiver.
- Nếu account A logout trước t5, worker không dùng token B.
- Nếu server trả 409/412, giữ conflict theo domain thay vì đánh dấu SYNCED.
- Nếu WorkManager bị dừng giữa request, idempotency key cũ vẫn dùng cho retry.

### Không cần một process sống từ t1 đến t7

Chính Room và WorkManager tạo ra đường tiếp tục. Không có `viewModelScope.launch { delay(...) }` nào phải tồn tại suốt nhiều giờ.

## 35. Chú ý với WorkManager khi tài khoản A logout

Một command do widget A tạo có:

```text
commandId=cmd-A-8
accountId=acct-A
noteId=note-42
completedSnapshot=true
status=PENDING
```

Sau khi user login B:

- Widget binding A vẫn có `accountId=A`.
- Worker chỉ có thể gửi command A bằng credential **được phép cho A**, không phải current token B.
- Nếu app single-active-account và A không còn credential, đặt `NEEDS_AUTH(A)` và chờ.
- Khi A đăng nhập lại, re-open đúng command A để WorkManager xử lý.
- Widget của B không được hiện note A hay trạng thái sync A.

### Không xem “đã mở khóa màn hình” là account authorization

Một xác thực sinh trắc local có thể cho xem UI trên thiết bị theo policy nhưng **không tạo access token A**. Server luôn kiểm token/principal/account/resource riêng.

## 36. App bị force-stop khác process death thông thường

Đây là điểm hay bị bỏ qua khi quảng cáo “widget hoạt động cả khi app chết”.

### Process death

Hệ thống có thể kết thúc tiến trình vì thiếu bộ nhớ, sau đó khi được phép có sự kiện widget, Android có thể **tạo process mới và gọi receiver/callback**. Đây là mục tiêu mà kiến trúc cold-start-safe giải quyết.

### Force-stop có chủ đích

Khi người dùng vào Settings và **Force stop** ứng dụng, Android đặt package vào trạng thái stopped với những giới hạn đặc biệt. Việc giao broadcast/job/alarm hoặc hoạt động widget có thể không được tiếp tục như trước cho đến khi người dùng khởi chạy ứng dụng lại hoặc hệ thống cho phép theo quy tắc liên quan.

**Không thể sửa tình huống force-stop bằng cách giữ static singleton, tạo vòng lặp vô hạn hoặc tự khởi một foreground service trái hạn chế.**

### Reboot, update và restore

- Sau reboot, WorkManager/app widget framework có đường khôi phục tùy điều kiện, nhưng không phải lời hứa cập nhật tức thì.
- Sau cập nhật ứng dụng, schema Room/widget metadata có thể thay đổi, cần migration.
- Sau restore sang điện thoại mới, appWidgetId/binding và credential server có thể không còn tương đương, cần cấu hình lại/reauth theo chính sách.
- Khi user profile chưa unlock, credential-encrypted storage thường chưa sẵn sàng; không giả định có thể đọc mọi Room database trước lần unlock đầu.

## 37. Direct Boot và thiết bị chưa được mở khóa sau reboot

Android có phân biệt **device-protected storage** và **credential-protected storage** theo mô hình Direct Boot. Phần lớn dữ liệu ghi chú riêng tư nằm ở credential-protected storage, không nên tự di chuyển sang device-protected storage chỉ để widget mở được trước khi người dùng unlock thiết bị.

### Khi user profile chưa unlock

- Callback có thể không được giao tới component theo cách app mong đợi.
- Dữ liệu Room trong credential-encrypted storage có thể chưa đọc được.
- Token/credential store cũng có thể chưa sẵn sàng.
- Widget nên có trạng thái placeholder/locked thích hợp nếu UI host hiển thị.
- Sau user unlock, có cơ chế refresh từ Room đúng policy.

### Không đòi truy cập ghi chú trước unlock bằng mọi giá

Nếu note chứa dữ liệu riêng tư, làm cho nó readable ở Direct Boot stage có thể hạ mức bảo vệ không cần thiết. Chỉ dùng device-protected storage cho metadata tối thiểu được phép nếu có yêu cầu thật.

## 38. Xử lý lỗi từ widget action có trách nhiệm

Không để mọi lỗi trở thành “bấm không có gì xảy ra”.

| Lỗi | Có thể do đâu | Ứng xử |
| --- | --- | --- |
| Binding không tồn tại | Widget chưa cấu hình/đã xóa | Render “Cấu hình lại widget” nếu còn instance |
| Account mismatch | A logout, B active | Không sửa dữ liệu A, redaction UI |
| Note đã xóa | Widget snapshot cũ | Hiện note unavailable, đưa tới configuration |
| Room full/SQLite exception | Thiết bị thiếu dung lượng hoặc lỗi I/O | Không báo saved; giữ UI phù hợp, có đường mở app |
| Application DI init thất bại | Cấu hình graph lỗi/cơ sở dữ liệu chưa sẵn | Ghi telemetry hạn chế, không nuốt lỗi và báo success |
| WorkManager enqueue thất bại | Scheduler/configuration/error | Room outbox vẫn bền, reconciliation sau |
| Glance update thất bại | Widget đã xóa/host hạn chế | Business commit vẫn đúng, update khi có cơ hội |
| Server 401/403 | Hết phiên/thiếu quyền | Chờ auth/quyền, không lấy token khác |
| Server 409/412 | Xung đột bản ghi | Hợp nhất/chờ user, không resend mù |
| Process chết giữa callback | Không bảo đảm cleanup chạy | Room transaction + outbox + recovery |

### Đừng nuốt lỗi lập trình

```kotlin
try {
    repository.markDoneFromWidget(...)
} catch (error: Exception) {
    // SAI: báo thành công mặc định.
    showWidgetAsCompleted()
}
```

Một ngoại lệ transaction có thể nghĩa **chưa commit**. Giao diện phải render từ nguồn bền vững hoặc hiện lỗi phù hợp, không tuyên bố thành công giả.

### CancellationException

Trong code coroutine, nếu cần catch exception để log, tách `CancellationException` và rethrow. Cancellation của callback/Worker không phải lỗi HTTP retry bình thường và không cho phép xóa outbox chưa ACK.

## 39. Reconciliation: khôi phục khi callback không kịp làm mọi side effect

Một chiến lược thực tế có các điểm đối chiếu sau:

| Điểm kích hoạt | Việc nên làm |
| --- | --- |
| App start sau cold start | Kiểm dữ liệu pending/snapshot widget và policy account |
| User login đúng account | Reopen `NEEDS_AUTH`, enqueue sync hợp lệ |
| Local note transaction commit | Persist outbox, yêu cầu sync và widget refresh |
| Worker hoàn thành batch | Kiểm outbox pending mới và request widget update |
| Periodic reconciliation (nếu đã đăng ký) | Phát hiện pending quá lâu/lease hết hạn |
| Widget render/configure | Đọc binding/note từ Room, không dùng cache RAM |
| Widget removed | Dọn binding không còn consumer |
| App update/migration | Bảo toàn note, outbox và mapping widget khả dụng |

### Periodic work không phải đồng hồ chính xác

Periodic WorkManager có minimum interval và chịu lịch/quota của Android. Nó phù hợp để **giảm rủi ro mắc kẹt**, không để hứa “sau đúng 1 giây tất cả widget sẽ đổi”.

### Giám sát pendingAge

Nếu command quá cũ:

```text
commandId=cmd-A-8
createdAt=09:00
status=PENDING
now=15:00
oldestPendingAge=6h
```

Có thể ghi metric an toàn để điều tra vì sao scheduler chưa chạy. Không tự xóa command khi vượt ngưỡng chỉ để metric trông đẹp hơn.

## 40. Hiệu năng: không thức dậy process chỉ để vẽ lại vô ích

Widget có thể xuất hiện nhiều lần trên các màn home screen. Mỗi `updateAll` có thể đọc Room và dựng nội dung nhiều instance.

### Nguyên tắc tối ưu

1. Chỉ update widget bị ảnh hưởng khi có thể.
2. Gom các thay đổi liên tiếp theo batch.
3. Snapshot DB nhỏ: title, completed, pending status; không tải toàn bộ note body/ảnh.
4. Không phát network query trong mỗi `provideGlance`.
5. Không giữ collector/Service vô hạn chỉ để chờ widget tap.
6. Không chạy SQL trên main thread.
7. Theo dõi thời gian cold-start-to-action-commit.
8. Tránh gọi notification/WorkManager quá thường xuyên cho cùng trạng thái.
9. Nếu host widget bị xóa, không làm render/thông báo vô ích.
10. Test RAM thấp, offline lâu, tệp DB lớn và nhiều widget cùng loại.

### Metric tham khảo

| Metric | Ý nghĩa |
| --- | --- |
| `widget_action_received` | Số action thực sự tới handler |
| `widget_cold_start_action_count` | Các action được xử lý khi graph phải khởi tạo mới |
| `widget_action_commit_ms` | Thời gian từ callback tới Room commit |
| `widget_action_duplicate_count` | Số lần tap không tạo thay đổi vì đã completed |
| `widget_account_mismatch_count` | Callback bị chặn do khác account |
| `widget_binding_missing_count` | Widget ID không còn config |
| `widget_render_error_count` | Số lần update thất bại |
| `outbox_oldest_pending_age_ms` | Lệnh chờ lâu nhất |
| `enqueue_after_commit_error_count` | Room đã commit nhưng scheduler thất bại |
| `widget_delete_cleanup_count` | Dọn binding theo lifecycle |
| `widget_action_sync_ack_latency_ms` | Từ local commit tới server ACK |

Không log note body/title nhạy cảm, token, data URI chứa private data hoặc full extras. Widget ID và command ID có thể là định danh liên kết dữ liệu người dùng, cần cân nhắc redaction khi gửi telemetry.

## 41. Kiểm thử unit: logic không phụ thuộc ViewModel

Tách repository thành logic có thể kiểm thử với database giả hoặc Room thật.

### Ma trận hành động

| Given | When | Then |
| --- | --- | --- |
| Binding 108→A/n42, session A, note chưa completed | Click Mark Done | Note completed=true, revision+1, outbox có một command |
| Lặp click trên cùng widget, note đã completed | Click Mark Done | `AlreadyDone`, không thêm command |
| Binding không tồn tại | Click | `NotConfigured`, không thay DB |
| Binding A, session B | Click | `AccountMismatch`, không thay note A |
| Binding A/n42, parameter n88 | Click stale | Bị từ chối, không sửa n42/n88 |
| Note không tồn tại | Click | `NoteMissing`, không tạo outbox |
| Outbox insert lỗi | Click | Transaction rollback note |
| Room commit xong, enqueue thất bại | Callback | Note/outbox vẫn đúng, recovery sau |
| Note revision cũ được ACK sau khi sửa mới | Worker ACK | Không đánh dấu revision mới SYNCED |
| Widget config đổi sang n88 | Click PendingIntent cũ n42 | Không sửa n42; refresh widget |
| A logout trước khi click | Click | Không tự dùng B/session cache |
| Server trả 403 | Worker | Không tự coi local unlock/Click là quyền |

### Kiểm tra idempotency bằng dữ liệu

Lần click thứ nhất:

```text
before: completed=false, rev=7, outbox=0
after:  completed=true,  rev=8, outbox=1
result: Changed
```

Lần click thứ hai:

```text
before: completed=true, rev=8, outbox=1
after:  completed=true, rev=8, outbox=1
result: AlreadyDone
```

Nếu lần thứ hai sinh command mới không có thay đổi nghiệp vụ, nên xem lại logic dedup.

## 42. Kiểm thử Room instrumentation: transaction thật

Mock DAO có thể không phát hiện câu SQL `WHERE` sai hoặc transaction không rollback. Dùng **Room in-memory** để kiểm logic SQL khi phù hợp, và **Room file-backed** để kiểm dữ liệu sống qua process restart.

### Test A — atomic note + outbox

1. Tạo widget binding 108→A/n42.
2. Tạo activeAccount=A và note chưa completed.
3. Chạy action repository.
4. Xác nhận note revision 8 và outbox command rev 8 cùng tồn tại.
5. Làm `OutboxDao.insert` ném lỗi (ví dụ trùng commandId nếu inject ID cố định đã tồn tại).
6. Xác nhận transaction rollback, note không chuyển completed mà command không được tạo.

### Test B — hai widget cùng note

1. Widget 108 và 109 đều ghim A/n42.
2. Cùng thực hiện Mark Done gần nhau.
3. Room transaction bảo đảm chỉ một thay đổi từ false sang true.
4. Chỉ một command logic tạo từ thao tác hoàn tất, không tạo hai revision vì hai instance cùng bấm.

### Test C — cùng noteId, khác account

1. A/n42 và B/n42 có title khác nhau.
2. Widget 108→A/n42.
3. ActiveAccount=B.
4. Action bị chặn; A và B đều giữ nguyên.
5. Đổi ActiveAccount=A bằng quy trình auth phù hợp.
6. Action chỉ sửa A/n42, không sửa B/n42.

### Test D — process restart

1. Dùng Room database file-backed.
2. Tạo mapping/session/note/command bằng transaction.
3. Đóng DB, mô phỏng mất graph cũ và tạo graph mới từ context.
4. Đọc lại mapping/note/outbox.
5. Action/worker tiếp tục dựa vào persisted state, không cần ViewModel cũ.

**Test đóng/reopen database chưa tương đương 100% với Android process kill**, nên kết hợp instrumentation cold-start ở mục kế tiếp.

## 43. Kiểm thử thật khi process ứng dụng không còn

Một test UI bình thường chỉ bấm widget ngay sau khi mở Activity **chưa đủ**.

### Quy trình kiểm thử trên thiết bị/emulator

1. Cài debug app, đăng nhập account A và tạo note A/n42.
2. Ghim widget, cấu hình cho note A/n42.
3. Xác nhận widget hiển thị pending/không completed.
4. Đưa ứng dụng ra nền, để hệ thống **kết thúc process một cách bình thường** khi có thể (không gộp với Force stop).
5. Từ launcher, bấm **“Đánh dấu hoàn tất”**.
6. Theo dõi process được tạo lại và callback/action có chạy hay không.
7. Mở app/đọc Room: note completed=true và outbox command mới có đúng A/n42/revision.
8. Kiểm widget sau update có hiện trạng thái đã hoàn tất.
9. Để offline, xác nhận command chờ; cấp lại network, kiểm WorkManager sync khi được lên lịch.
10. Kiểm server ACK và Room SYNCED đúng revision.
11. Lặp lại khi hai widget khác account/note cùng loại đang pin.
12. Lặp lại với session A logout/B login để xác nhận không cập nhật nhầm tài khoản.

### Không dùng Force stop làm test duy nhất

Force stop có chính sách đặc biệt với package. Nếu force-stop rồi widget không phản hồi, **không thể kết luận code cold start sai** nếu chưa phân biệt điều kiện giao broadcast của Android. Cần test cả process death bình thường và force-stop như **hai kịch bản độc lập**.

### Không dùng ActivityScenario.recreate thay process kill

`ActivityScenario.recreate()` kiểm Activity recreation. Nó **không chứng minh** process cũ đã bị hủy, graph DI được tạo lại hay widget action hoạt động từ launcher khi Activity không có.

## 44. Kiểm thử truyền thống: PendingIntent và BroadcastReceiver

Các tình huống:

1. Widget #108 và #109 có PendingIntent identity khác.
2. Hành động MarkDone của 108 không dùng extras của 109.
3. Receiver có `exported=false`, explicit target component đúng.
4. Intent từ widget bị xóa không sửa note cũ.
5. Intent không có widget ID bị từ chối.
6. Intent có widget ID sai/not configured bị từ chối.
7. `goAsync()` luôn gọi `finish()` khi hoàn tất logic trong giới hạn.
8. Không chặn main thread để query Room.
9. Receiver không cố khởi Foreground Service tùy tiện từ background.
10. Callback có thể chạy khi `NotesApplication.widgetGraph` chưa từng được init bởi Activity.

### Test “extras không tạo identity”

Tạo hai `PendingIntent.getBroadcast` với cùng request code/action/component và extras khác, rồi xác minh nguy cơ collision trong chính cách tạo đang dùng. Sau đó tách request code/`Intent.data`, kiểm hành động được route tới đúng widget.

### Không mở rộng receiver ra bên ngoài không cần thiết

`WidgetActionReceiver` của app nên là internal component theo hợp đồng. Nếu app thật sự cho ứng dụng khác invoke action, cần permission/caller authentication và threat model mới; không chỉ đổi `exported=true`.

## 45. Kiểm thử mất mạng và process death sau Room commit

### Kịch bản quan trọng nhất

```text
1. Widget click.
2. Room commit note.completed=true và outbox cmd-8.
3. App bị kill trước graph.scheduler.requestSync().
4. Người dùng chưa mở app lại.
5. Sau đó app được mở hoặc periodic reconciliation chạy hợp lệ.
6. Quét outbox tìm cmd-8, enqueue đúng account.
7. Server nhận cmd-8, trả ACK.
8. Room mark SYNCED đúng revision.
9. Widget update từ snapshot Room.
```

### Yêu cầu test

- Command không bị mất khi enqueue chưa chạy.
- Không có thành công giả khi server chưa ACK.
- Scheduler có trigger recovery **đã được thiết kế**, không chỉ được nhắc trong tài liệu.
- Dữ liệu note và command vẫn đúng khi mở lại process.
- Nếu command đã được server xử lý trước khi ACK Room, retry cùng `commandId`/idempotency key.
- Không tạo cùng command với payload khác khi retry.

### Giới hạn

Nếu không có một WorkRequest đã đăng ký và process chết trước enqueue, app không thể bảo đảm tự thức dậy chỉ vì có một row trong SQLite. Đây là khoảng hở kiến trúc cần giải thích rõ cho người học.

## 46. Kiểm thử widget bị xóa, cấu hình lại và restore

| Thay đổi | Rủi ro | Kỳ vọng |
| --- | --- | --- |
| User xóa widget | Mapping còn lưu không cần thiết | Dọn binding; không xóa note/outbox |
| User ghim lại widget mới | ID thay đổi | Cấu hình mới, không lấy state cũ vô điều kiện |
| User đổi widget #108 từ n42 sang n88 | PendingIntent/action params cũ | Reject stale action, render n88 |
| User xóa note được ghim | Host hiển thị snapshot cũ | Click không tự tạo lại note; hiện unavailable |
| App update schema Room | Widget callback chạy phiên mới | Migration giữ note/outbox/binding hợp lệ |
| Restore sang máy mới | ID/key/account không còn tương ứng | Xác minh/reconfigure/reauth, không đổi owner mù |
| User logout A, login B | Launcher vẫn cache title A | Redact update sớm, nhưng không hứa xóa tức thì; cân nhắc không hiển thị sensitive text |
| User force-stop app | Host/OS hạn chế event | Không tuyên bố guaranteed delivery; phục hồi khi app được cho chạy lại |

### Test privacy

Tạo note chứa tiêu đề nhạy cảm, logout A, khóa màn hình và quan sát widget ở home screen. Một bản render cũ có thể tồn tại; sản phẩm phải có chính sách chấp nhận/giảm thiểu phù hợp ngay cả khi update chưa được host áp dụng.

## 47. Kiểm thử Glance: UI không phải Compose Activity

Một Glance widget có thể dùng syntax `@Composable` nhưng không chạy như Compose screen bình thường.

### Các assert hữu ích

- Widget hiển thị title từ snapshot Room đúng account.
- Khi note completed=true, nút Mark Done không còn được hiển thị theo policy.
- Khi account mismatch, hiển thị “Đăng nhập để xem ghi chú”, không hiển thị note A.
- Khi note bị xóa, hiển thị unavailable.
- Khi syncPending=true, nêu trạng thái local đúng.
- Sau action callback, snapshot mới được dùng khi update.
- Không có code `collectAsStateWithLifecycle()`, ViewModel lookup hay long-running Flow collector trong widget rendering.
- Không có HTTP request nằm trong phương thức tạo UI.
- Host resize/theme/font scale không làm mất action semantics.

### Đừng nhầm test snapshot với test process death

Unit/UI rendering test kiểm nội dung widget. Để kiểm cold start thật, cần instrumentation/emulator khi Activity không chạy, graph được tạo lại và broadcast/callback tới đúng component.

## 48. Bài thực hành

### Bài 1 — Vì sao ViewModel không đủ?

Một widget gọi:

```kotlin
GlobalCache.notesViewModel?.markDone("note-42")
```

Ứng dụng chưa được mở kể từ lúc reboot. Giải thích điều gì có thể xảy ra và thay bằng kiến trúc nào.

### Bài 2 — Từ click đến commit

Cho các bước: host nhận click, receiver được tạo, Room transaction, WorkManager enqueue, Glance update, server ACK.

Hãy sắp xếp hợp lý và chỉ rõ **điểm được phép nói đã lưu cục bộ** và **điểm được phép nói đã đồng bộ**.

### Bài 3 — Widget có hai instance

Widget #108 ghim note A/n42, widget #109 ghim note A/n88. Cả hai dùng cùng một `currentNoteId` global.

Hãy sửa bằng metadata/binding nào và nơi nào phải đọc binding khi xử lý action.

### Bài 4 — Idempotency “set” so với “toggle”

Hai click MarkDone đến gần như cùng lúc. Với `completed = !completed`, kết quả có thể khác gì so với `completed = true`? Khi nào cần action ID/version để dedup?

### Bài 5 — Transaction bị lỗi

Repository update note completed=true trước, sau đó insert outbox thất bại. Nếu hai thao tác không nằm cùng transaction thì điều gì có thể sai? Viết đường rollback đúng.

### Bài 6 — A/B và session

Widget #108 thuộc account A. Người dùng logout A và login B; widget còn hiển thị snapshot A. Click MarkDone.

Hành động nào phải bị chặn? Có được gửi command A bằng token B không? UI nên hiển thị gì?

### Bài 7 — PendingIntent collision

Hai widget dùng `PendingIntent.getBroadcast` với cùng request code/action/component, chỉ khác extra `appWidgetId`.

Phân tích lý do collision, sửa `Intent.data` hoặc request code và nêu thêm kiểm tra ở receiver.

### Bài 8 — Process chết giữa commit và enqueue

Callback đã commit note+outbox, nhưng process chết trước WorkManager enqueue.

Dữ liệu nào còn? Có thể phục hồi bằng các trigger nào? Có được hứa tự đồng bộ ngay nếu không có trigger nào đã đăng ký không?

### Bài 9 — Action cũ sau khi cấu hình lại

Widget #108 trước đây trỏ A/n42, đã đổi sang A/n88. Host gửi click có selector n42.

Repository có được áp dụng action cho n42 hoặc n88 tùy tiện không? Đề xuất response/refresh.

### Bài 10 — Launcher hiển thị stale snapshot

Widget vẫn hiển thị “Chưa hoàn tất” dù Room đã commit completed=true vì app chết trước update.

Dữ liệu có bị mất không? Làm gì khi widget được render lại? Tại sao không biến widget cached text thành nguồn sự thật?

### Bài 11 — Widget deletion

Người dùng xóa widget nhưng note vẫn cần tồn tại. OnDeleted không được giao vì một lỗi hệ thống.

Cơ chế nào có thể dọn binding stale? Tại sao không xóa note/outbox?

### Bài 12 — Force stop và process death

So sánh hai tình huống:

1. Hệ thống kill process app vì RAM thấp.
2. Người dùng Force stop app trong Settings.

Widget click có được bảo đảm giao trong cả hai không? Vì sao test phải phân biệt?

### Bài 13 — WorkManager hoạt động khi offline

MarkDone đã commit Room. Worker được enqueue với `NetworkType.CONNECTED` nhưng máy đang offline.

Giao diện và outbox phải ở trạng thái gì? Có cần giữ ActionCallback sống đến khi có mạng không?

### Bài 14 — Kiểm thử 12 kịch bản

Thiết kế tối thiểu 12 test gồm:

- Cold-start action.
- Hai widget instance khác note.
- Bấm lặp hai lần.
- Account A/B mismatch.
- Outbox insert rollback.
- Process death sau commit trước enqueue.
- WorkManager `KEEP` race.
- Server ACK trước Room ACK.
- PendingIntent extras collision.
- Widget cấu hình lại.
- Widget bị xóa.
- User Force stop.
- Reboot trước user unlock.
- Restore backup sang thiết bị mới.

Với mỗi ca, nêu **Room trước/sau**, số request API có thể có, kết quả widget, và dữ liệu nào tuyệt đối không được lộ.

## 49. Tự đối chiếu và hướng giải

**Bài 1:** ViewModel sống theo lifecycle UI, có thể null sau cold start. Receiver/ActionCallback khởi graph từ `applicationContext`, đọc widget binding/note từ Room và ghi transaction; không phụ thuộc Activity.

**Bài 2:** Click → receiver/callback → kiểm binding/session → transaction Room → enqueue WorkManager → update widget; server ACK xảy ra sau khi Worker được chạy. “Đã lưu cục bộ” sau Room commit; “Đã đồng bộ” chỉ sau server ACK và Room commit ACK.

**Bài 3:** Lưu `WidgetBindingEntity(appWidgetId,accountId,noteId)` cho từng instance. Action dùng `glanceId/appWidgetId` để đọc mapping; không dùng global `currentNoteId`.

**Bài 4:** Toggle hai lần có thể đưa false→true→false; set-true idempotent cho cùng một ý định. Nếu có nhiều intent khác nhau hoặc cần toggle, dùng action ID/version và dedup.

**Bài 5:** Nếu update note commit nhưng outbox thất bại, ghi chú có thể không bao giờ lên server. Cả hai phải nằm trong `db.withTransaction` để lỗi insert rollback note.

**Bài 6:** Chặn thao tác local A khi chính sách là single-active-account và B đang active; không gửi A bằng token B; widget redaction/NeedsLogin, nhưng phải nhớ host có thể còn snapshot cũ trong khoảng cập nhật.

**Bài 7:** Extras không tham gia xác định PendingIntent identity. Dùng request code/data URI khác cho từng widget/action, receiver kiểm binding còn tồn tại và account/note thuộc quyền.

**Bài 8:** Room giữ note và outbox. App-start reconciliation, periodic recovery được đăng ký trước, worker drain check, event xác thực lại hoặc render widget có thể đánh thức. Không hứa tự sync nếu không có đường trigger nào tồn tại.

**Bài 9:** Selector cũ không khớp binding persisted nên từ chối action, không đổi n42/n88 mù. Yêu cầu widget update từ config n88 mới.

**Bài 10:** Room vẫn đúng; host có cached UI cũ. Khi render lại, đọc snapshot Room completed=true. Không dùng UI cache làm dữ liệu nghiệp vụ.

**Bài 11:** Dọn binding theo AppWidgetManager/widget IDs trong lần reconciliation phù hợp; không xóa note/outbox vì widget chỉ là cách truy cập dữ liệu.

**Bài 12:** Process death bình thường có thể được Android tạo lại để nhận sự kiện; force-stop có hạn chế phân phối đặc biệt. Không bảo đảm click luôn giao trong mọi trạng thái; test riêng.

**Bài 13:** Note completed=true, outbox PENDING, UI “Đã lưu trên thiết bị, chờ đồng bộ”. Callback kết thúc sau local commit; WorkManager chờ mạng, không cần callback sống.

**Bài 14:** Dùng unit tests cho policy/idempotency, Room tests cho SQL transaction, instrumentation cho Glance/PendingIntent, device cold-start và mock server cho idempotency; assert không có request A bằng token B và không mất outbox chưa ACK.

## 50. Checklist trước khi phát hành

| Kiểm tra | Tiêu chí |
| --- | --- |
| Hành động | Ngắn, có thể tạo lại handler sau process death |
| UI framework | Glance/RemoteViews đúng phạm vi, không giả làm Activity |
| Provider/Receiver | Manifest đúng, xử lý exported phù hợp |
| DI | Application graph cold-start-safe; không cần Activity |
| Dữ liệu | Room là nguồn sự thật note/outbox |
| Widget instance | Mapping `appWidgetId→accountId/noteId` persisted |
| Action parameter | Chỉ selector nhỏ, có kiểm tra lại |
| Account scope | Không thao tác A trong phiên B trái policy |
| Idempotency | Bấm lặp không tạo thêm lệnh vô ích |
| Transaction | Note + outbox commit nguyên tử |
| Enqueue | WorkManager sau commit, có recovery nếu enqueue lỡ |
| Race `KEEP` | Có drain/reconciliation cho command mới |
| Network | Callback không giữ HTTP dài |
| Credentials | Worker lấy theo account, không dùng token hiện tại mù |
| ACK | Server xác nhận và revision guard trước SYNCED |
| Widget update | Sau Room commit, không dùng cached text làm nguồn sự thật |
| Multiple widgets | Không collision ID/PendingIntent |
| Deletion | Dọn binding; không xóa note/outbox |
| Reconfiguration | Action stale bị từ chối |
| Logout | Không lộ dữ liệu trên UI B; có policy với launcher cache |
| Privacy | Không gửi token/note body vào extras/telemetry |
| Direct Boot | Không đọc dữ liệu credential-encrypted trước khi sẵn sàng |
| Force stop | Không hứa sự kiện luôn được giao |
| Reboot/backup | Kiểm restore, ID mapping, account và migration |
| Tests | Có Room rollback, cold start, server/recovery tests |
| Performance | Update đúng widget, không polling/observer bất tận |
| Play | Widget/privacy behavior phù hợp trải nghiệm và chính sách |

## 51. Ghi nhớ

**Hành động widget phải là một request độc lập, có thể thực thi trong tiến trình mới; không được cần ViewModel, Activity hay singleton state từ tiến trình cũ.** Với Jetpack Glance, `ActionCallback` đọc binding widget, session và note từ **Room** thông qua dependency graph khởi tạo từ `Application`. Với RemoteViews truyền thống, `PendingIntent`/BroadcastReceiver cũng chỉ nên mang selector và xác minh dữ liệu qua repository.

**Thứ tự bền vững:** nhận click → xác minh widget/account/note → **Room transaction đổi note + tạo outbox** → enqueue WorkManager → cập nhật widget từ Room → WorkManager đồng bộ và ACK khi server xác nhận. Bấm lặp cần idempotent; đổi cấu hình, xóa widget hoặc đổi account không được làm lệnh sai chủ sở hữu. `PendingIntent` cần identity riêng cho từng instance, còn mỗi đường update phải chấp nhận rằng launcher có thể giữ snapshot cũ một thời gian.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, nền tảng Android có thể tạo process mới để xử lý widget khi app không mở. Đó là lý do mọi dữ liệu và ý định nghiệp vụ phải nằm ở nơi **bền vững**, không phải trong RAM. Tuy vậy, **force-stop và các giới hạn OS không cho phép hứa mọi click luôn được giao ngay**. Thiết kế tốt có retry/reconciliation, UI trung thực và test cold start thật, thay vì cố giữ process sống mãi.

**Kiểm tra then chốt:** khi process trước đó đã chết, bấm **“Đánh dấu hoàn tất”** phải hoặc commit đúng note/account và tạo outbox bền vững, hoặc từ chối rõ ràng theo policy; không được âm thầm thao tác lên dữ liệu sai, gửi note A bằng token B hay tuyên bố đã đồng bộ khi server chưa ACK.
