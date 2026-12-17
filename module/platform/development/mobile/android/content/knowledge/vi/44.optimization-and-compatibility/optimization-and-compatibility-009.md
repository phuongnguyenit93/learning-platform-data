# Kiểm tra thiết bị ít bộ nhớ và tình huống ứng dụng bị tạo lại

Trên điện thoại có ít RAM, người dùng đang chỉnh sửa ghi chú, chuyển sang ứng dụng khác rồi quay lại. Android có thể đã **hủy tiến trình (process)** của ứng dụng sổ tay để giải phóng bộ nhớ. Khi mở lại, `Application`, `Activity`, `ViewModel`, Compose runtime và mọi biến trong RAM đều có thể được tạo mới. Nếu ứng dụng chỉ dựa vào `remember`, một `MutableStateFlow` trong ViewModel hoặc một singleton chứa bản nháp, người dùng có thể thấy màn hình trắng, mất nội dung chưa lưu, mở nhầm ghi chú hoặc gửi lại một tác vụ đồng bộ bằng khóa mới.

Bài này thuộc chương **Tối ưu và tương thích** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức UI với **ViewModel và Flow**, lưu trữ bằng **Room**, đồng bộ khi mất mạng và chạy tác vụ nền với **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **kiểm tra thiết bị ít bộ nhớ và tình huống ứng dụng bị tạo lại**, không chỉ đo RAM hoặc viết một `onSaveInstanceState` đơn lẻ.

> **Nguyên tắc xuyên suốt:** Trạng thái UI nhỏ được lưu qua saved state khi thích hợp; **dữ liệu người dùng đã cam kết lưu** và tác vụ đồng bộ chờ xử lý phải bền vững bằng lưu trữ phù hợp. Mọi phép thử cần phân biệt rõ **Activity recreation**, **system-initiated process death**, **force-stop**, **xóa dữ liệu** và **thiết bị thật bị thiếu bộ nhớ**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vòng đời `Activity`, vòng đời process, vòng đời `ViewModel` và vòng đời của một composition.
2. Giải thích vì sao `onDestroy()` không phải callback chắc chắn khi Android giết tiến trình trong nền.
3. Phân biệt **configuration change**, **system process death**, **force-stop**, **task removal** và **clear app data**.
4. Mô tả giới hạn độ bền của `remember`, `rememberSaveable`, `SavedStateHandle`, `ViewModel`, `Room` và `DataStore`.
5. Xác định dữ liệu nào chỉ cần giữ khi xoay màn hình, dữ liệu nào phải còn qua process death và dữ liệu nào phải còn sau mở app mới.
6. Thiết kế màn hình ghi chú có **note ID, draft state, UI selection, scroll position** và dữ liệu Room rõ ràng.
7. Lưu ghi chú và bản nháp bằng transaction/DAO phù hợp, không dựa vào biến RAM.
8. Nêu thời điểm nào UI được phép hiển thị **“Đã lưu trên thiết bị”**.
9. Khôi phục ViewModel từ `SavedStateHandle`/route ID và truy vấn lại Room khi process mới được tạo.
10. Dùng `collectAsStateWithLifecycle` trong Compose mà không đặt repository/network side effect trực tiếp trong composition.
11. Kiểm tra danh sách ghi chú, vị trí cuộn và deep link không mở sai note sau recreation.
12. Kiểm tra Account A logout/Account B login không làm lộ bản nháp hoặc tác vụ của A.
13. Giữ outbox/idempotency key của đồng bộ khi Worker bị dừng hoặc process bị kill.
14. Giải thích vì sao WorkManager **không** bảo đảm một lần chạy duy nhất hay tiến độ tức thì.
15. Dùng `ActivityManager.isLowRamDevice`, `getMemoryClass`, `MemoryInfo` và profiler như tín hiệu, không làm phép đo giả.
16. Đọc `ApplicationExitInfo` trên API 30+ và các giới hạn của báo cáo `REASON_LOW_MEMORY`.
17. Tối ưu bộ nhớ của bitmap, thumbnail, cache, collector, listener và đối tượng có vòng đời sai.
18. Chọn cách kiểm thử `ActivityScenario.recreate()`, Compose `StateRestorationTester`, Room file-backed và thử nghiệm black-box process restart đúng mục đích.
19. Biết vì sao “Don't keep activities”, `am force-stop` và `pm clear` không phải mô phỏng tương đương low-memory kill.
20. Kiểm thử trên thiết bị/AVD ít RAM với dữ liệu cố định, xác minh process thực sự đã thay đổi.
21. Tách lỗi **mất dữ liệu**, **không khôi phục UI**, **độ trễ khởi tạo**, **OOM** và **ANR**.
22. Lập ma trận nghiệm thu, báo cáo **PASS/FAIL/NOT RUN** theo bằng chứng; không coi code snippet là test đã chạy.

## 2. Dữ liệu và giả định của tình huống sổ tay

Các giá trị sau chỉ là **fixture học tập**, không có tài khoản hoặc thiết bị người dùng thật:

| Thuộc tính | Giá trị | Mục đích kiểm thử |
| --- | --- | --- |
| App package | `com.example.notebook` | Package giả định khi mô tả ADB/trace. |
| Tài khoản ban đầu | `user-a` | Chủ sở hữu note và bản nháp A. |
| Tài khoản thứ hai | `user-b` | Kiểm tra không trộn trạng thái người dùng. |
| Ghi chú đang mở | `note-a-042` | Note ID ổn định dùng để khôi phục. |
| Nội dung đã lưu | `Kế hoạch tuần – bản 1` | Nội dung có trong Room trước khi thử. |
| Bản nháp chưa cam kết | `Bổ sung lịch hẹn thứ Sáu` | Phân biệt UI state và durable draft. |
| Outbox pending | `op-a-042-v2` | Một thao tác sync chưa được xác nhận. |
| Remote revision đã biết | `R1` | ACK của phiên bản trước; không có nghĩa bản v2 đã sync. |
| Danh sách | 500 notes của `user-a` | Kiểm thử restore list, không dùng production data. |
| Search query | `lịch` | UI state nhỏ có thể lưu. |
| Vị trí cuộn | Note `note-a-120` đang là item đầu tiên | Cần xem index/key và thay đổi sort. |
| Màn hình | Android API 35, một AVD 1 GB RAM | **Giả định thử nghiệm**, phải ghi thiết bị/OS thật khi chạy. |
| Mạng | Offline trong phép thử D1 | Không thể dựa vào server để khôi phục bản nháp. |

**Dữ liệu bắt buộc vẫn có sau khi ứng dụng khởi tạo lại:** note đã commit trong Room, draft đã commit trong Room, outbox pending (cùng operation ID/payload), quyền truy cập đúng account. **Những gì có thể khôi phục bằng saved state** khi task còn được hệ thống hỗ trợ: search query, selected tab, note ID, một số vị trí/caret/scroll nhỏ. Nếu bản nháp mới chỉ có trong RAM và chưa được ghi bền vững, **không được hứa chắc nó còn** sau process death.

### 2.1. Ba trường hợp nền tảng

- **C1 — Activity recreation:** Xoay thiết bị/đổi cấu hình. Process thường còn, ViewModel gắn với owner có thể còn; composition mới.
- **P1 — System-initiated process death:** Người dùng đưa app xuống nền, hệ thống kết thúc process vì thiếu RAM, task/back stack có thể được khôi phục khi user quay lại.
- **P2 — Cold launch/task không còn:** App bị force-stop, xóa task, reboot hoặc user mở mới tùy hệ thống. Không bảo đảm saved instance state còn; **Room vẫn bền vững nếu app data chưa bị xóa**.

Đừng gom C1, P1 và P2 vào một kịch bản chỉ vì cả ba đều tạo Activity mới.

## 3. Process bị hệ thống hủy không đồng nghĩa ứng dụng crash

Một thiết bị ít RAM có thể ưu tiên giữ foreground process. Khi người dùng chuyển app, tiến trình sổ tay trở thành background/cached và có thể bị Android chấm dứt để thu hồi bộ nhớ. Trường hợp này **không nhất thiết có `FATAL EXCEPTION`** và không đồng nghĩa app đã có memory leak.

### 3.1. Các trạng thái dễ nhầm

| Hiện tượng | Điều có thể thay đổi | Điều không tự được bảo đảm |
| --- | --- | --- |
| Recomposition | Composable function chạy lại. | Không mặc nhiên tạo Activity/ViewModel mới. |
| Activity recreation | Activity và composition được tạo lại. | Không mặc nhiên mất process. |
| Process death | Singleton, ViewModel, in-memory cache, coroutine scopes đều mất. | Không có callback cleanup cuối cùng bắt buộc. |
| App force-stop | Process bị kết thúc, package vào stopped state. | Không tương đương kill vì low memory hoặc restore task. |
| Người dùng gỡ app/xóa dữ liệu | Room/DataStore có thể mất theo thao tác. | Không thể dựa vào dữ liệu cũ để recover. |
| Thiết bị thiếu RAM nhưng chưa kill app | GC/trim/performance có thể thay đổi. | Không chứng minh process death đã xảy ra. |
| OOM/Java crash | Có exception/error và crash reporting. | Không suy đó là `REASON_LOW_MEMORY` của hệ thống. |

### 3.2. Điều ứng dụng **không** được giả định

- `Application.onCreate()` chỉ gọi một lần trong suốt “phiên người dùng” dài nhiều ngày.
- `ViewModel` sẽ sống khi người dùng sang app khác rồi quay lại.
- `onStop()`/`onDestroy()` luôn được gọi kịp để lưu mọi ký tự mới.
- Toàn bộ Compose `remember` sống sau process restart.
- WorkManager sẽ tiếp tục chính xác ở dòng Kotlin đang chạy khi process chết.
- Một biến `isLoggedIn` trong singleton vẫn còn sau khởi động mới.
- Việc user không thấy crash nghĩa note đã được đồng bộ.

### 3.3. Ba nguồn sự thật khác nhau

**Nguồn sự thật của note/draft:** Room bền vững và có owner. **Nguồn sự thật của session:** kho phiên xác thực/cơ chế auth của ứng dụng theo policy. **Nguồn sự thật của thao tác sync pending:** outbox trong Room. Saved UI state chỉ giúp **dựng lại màn hình**, không là nguồn chính cho những dữ liệu này.

## 4. Bảng sống còn của các loại trạng thái

| Cách giữ state | Recomposition | Configuration change | System process death có restore task | Task dismissal/cold launch mới | Dữ liệu lớn? |
| --- | --- | --- | --- | --- | --- |
| Biến local không `remember` | Không đảm bảo | Không | Không | Không | Không khuyến nghị |
| `remember` | Thường giữ khi composition còn | Không | Không | Không | Không |
| `rememberSaveable` | Có | Có khi saved-state pipeline hoạt động | **Có thể** khôi phục nếu hệ thống đã lưu và task được restore | Không nên dựa vào | Chỉ nhỏ |
| `ViewModel` | Có trong vòng đời owner | Thường có | **Không** | Không | Không dùng làm lưu bền |
| `SavedStateHandle` | Có qua ViewModel/UI | Có | **Có thể** khôi phục với saved state hợp lệ | Không được bảo đảm | Chỉ nhỏ |
| `Room`/file storage | Có | Có | Có khi app data còn | Có khi app data còn | Có giới hạn disk/quota |
| `DataStore` | Có | Có | Có khi app data còn | Có khi app data còn | Cho cấu hình nhỏ/phù hợp |
| Remote server | Độc lập process local | Độc lập | Độc lập | Độc lập | Theo backend |

Đây là bảng **hành vi theo hợp đồng chung**, không hứa rằng saved state sẽ tồn tại sau `am force-stop`, task removal, reboot, app data clear, hoặc khi hệ thống không có cơ hội lưu state đúng thời điểm.

### 4.1. `rememberSaveable` không phải database

Saved instance state được serialize và quản lý với task/owner. Nó phù hợp với giá trị nhỏ như query/filter/tab/selection, không phù hợp để nhét cả `List<Note>`, bitmap, hàng nghìn dòng hoặc một bản nháp rất dài. SavedStateHandle cũng có giới hạn và semantics tương tự.

### 4.2. `ViewModel` không sống qua process death

Khi Activity được recreate vì cấu hình trong cùng process, ViewModel có thể được giữ. Khi process bị giết, instance ViewModel mất; Android/DI tạo **instance mới** khi giao diện được dựng lại. Instance mới cần lấy noteId từ route/`SavedStateHandle`, truy vấn Room và khôi phục UI state theo session hiện tại.

### 4.3. `Room` bền nhưng không tự thay cho transaction đúng

Database file tồn tại qua process restart **nếu dữ liệu đã commit** và không bị xóa. Nếu code chỉ đang ghi trong coroutine RAM chưa hoàn tất, không thể giả định note đã ở Room. Nếu dự án có nhiều bảng note/draft/outbox, những thay đổi cần nguyên tử phải nằm trong `withTransaction`.

## 5. Sơ đồ thời gian: tạo lại Activity và tạo lại process

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose / Activity
    participant VM as ViewModel
    participant DB as Room
    participant OS as Android
    U->>UI: Mở note-a-042
    UI->>VM: noteId = note-a-042
    VM->>DB: Observe note/draft theo user-a
    DB-->>VM: Note đã commit + draft bền
    VM-->>UI: UI state Ready
    U->>UI: Lưu bản nháp
    UI->>VM: Save
    VM->>DB: Commit draft + outbox nếu cần
    DB-->>VM: Commit hoàn tất
    VM-->>UI: Đã lưu trên thiết bị
    U->>OS: Chuyển sang ứng dụng khác
    OS--xUI: Process bị kill khi app ở nền
    Note over UI,VM: Activity, ViewModel, singleton RAM đều mất
    U->>OS: Quay lại sổ tay
    OS->>UI: Tạo process + Activity + composition mới
    UI->>VM: ViewModel mới, noteId được restore/điều hướng lại
    VM->>DB: Truy vấn lại theo session user-a
    DB-->>VM: Draft/note/outbox đã commit
    VM-->>UI: Ready, chưa sync nếu outbox còn
```

**Hai mốc không thể nhập làm một:** `UI_DISPLAYS_SAVED` chỉ được xảy ra **sau** `ROOM_COMMIT_COMPLETED`. `SYNCED_WITH_SERVER` đòi hỏi điều kiện ACK/server policy riêng. Sau khi process chết, UI không được hồi phục bản nháp bằng cách đọc một biến singleton đã mất.

## 6. Lập bản đồ state trước khi tối ưu

| State cụ thể | Nơi lưu chính | Bản sao/khôi phục UI | Quy tắc |
| --- | --- | --- | --- |
| Note title/body đã lưu | Room `notes` | `Flow` phát lại | Không lấy từ saved state. |
| Draft quan trọng chưa gửi server | Room `note_drafts` | ViewModel load lại | UI chỉ báo lưu sau commit. |
| Note ID đang mở | Route argument/`SavedStateHandle` | Navigation restore | Validate owner sau restart. |
| Search query vài ký tự | `rememberSaveable` hoặc `SavedStateHandle` | Saved state | Chỉ giữ nhỏ; không duplicate vô ích. |
| Cursor/selected tab | `rememberSaveable` | Saved state | Chấp nhận fallback nếu không restore. |
| Lazy list scroll | `rememberLazyListState` với saveable saver phù hợp | Saved state + ID anchor nếu cần | Không mở note bằng index. |
| ID người dùng hiện tại | Session/auth repository | Query lại sau restart | Không tin stale saved userId làm quyền. |
| Outbox operation ID | Room `sync_outbox` | Worker đọc lại | Retry cùng key. |
| Remote revision/ACK | Room `notes` hoặc sync metadata | Flow refresh | Không coi WorkInfo thành ACK. |
| Cache thumbnail | Memory/disk cache phù hợp | Reload khi thiếu | Có thể bị evict, không phải nguồn thật. |
| Worker scheduling state | WorkManager DB + Room outbox | Reconcile nếu cần | Không giả định job đang chạy vẫn sống. |

### 6.1. Không lưu hai nguồn sự thật mâu thuẫn

Nếu UI giữ draft body trong `SavedStateHandle` và Room cũng có draft, sau process restart hai bản có thể khác nhau. Cần policy rõ: **Room là nội dung đã lưu**, saved state chỉ chứa ID/caret/query hoặc một chỉnh sửa UI rất nhỏ có thể khôi phục; nếu dùng snapshot chưa ghi từ saved state cần dấu version/timestamp và hợp đồng merge, tránh ghi đè draft mới hơn.

### 6.2. Dữ liệu ngoại tuyến có thể “chưa đồng bộ” nhưng vẫn đã lưu

Người dùng đang offline, Room commit thành công → có thể báo **“Đã lưu trên thiết bị, chờ đồng bộ”**. Không báo **“Đã đồng bộ”** nếu Worker chưa nhận và ghi ACK. Trên thiết bị ít bộ nhớ, Worker có thể bị gián đoạn; Room outbox bảo đảm retry đúng khi đủ điều kiện.

## 7. Anti-pattern: dựa vào RAM rồi cố “cứu” khi hủy

Ví dụ:

```kotlin
class BadEditorViewModel : ViewModel() {
    var draftTitle = ""
    var draftBody = ""
}

// Chỉ lưu khi Fragment/Activity bị destroy:
override fun onDestroy() {
    // Không bảo đảm được gọi khi process bị kill.
    saveDraftToDatabase()
    super.onDestroy()
}
```

Đoạn trên là **minh họa anti-pattern**, không phải file Kotlin hoàn chỉnh: method `onDestroy()` thuộc `Activity`/`Fragment` chứ không nằm trong ViewModel body. Dữ liệu không bền nếu người dùng đã thấy “đã lưu” nhưng hàm save chưa commit, hoặc process chết mà không có callback cuối.

### 7.1. Không ghi DB trong `Composable` body

```kotlin
@Composable
fun BadEditor(
    viewModel: EditorViewModel
) {
    // Sai: recomposition có thể lặp nhiều lần.
    viewModel.saveDraft()
}
```

`EditorViewModel` và `saveDraft()` là type/method giả định. Tác dụng phụ phải gắn với **event hoặc lifecycle effect có key phù hợp**, và nội dung quan trọng phải bền khi process không còn.

### 7.2. Không tin `DisposableEffect.onDispose` cho lưu bền cuối cùng

`onDispose` giúp hủy listener/subscription đúng vòng đời composition. Nhưng Android có thể kết thúc process **không chạy cleanup trong code app**, nên không biến `onDispose` thành chỗ **duy nhất** ghi nội dung quan trọng xuống disk.

### 7.3. Không bắt `OutOfMemoryError` rồi tuyên bố đã recovery

OOM thường cần điều tra allocation/leak/bitmap và giảm memory pressure. Bắt `Throwable` rồi tiếp tục dùng app ở trạng thái thiếu bộ nhớ có thể để lại dữ liệu/UI không nhất quán; không coi đây là chiến lược phục hồi chung.

## 8. Thiết kế Room cho note, bản nháp và outbox

Ví dụ sử dụng Kotlin và Room 2.x-style entities/DAO. Đây là **schema demo độc lập**, không phải migration áp dụng trực tiếp cho app đã phát hành.

### 8.1. Entities có owner/account

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteRow(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localVersion: Long,
    val ackedLocalVersion: Long,
    val remoteRevision: String?
)

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "noteId"]
)
data class DraftRow(
    val accountId: String,
    val noteId: String,
    val draftTitle: String,
    val draftBody: String,
    val editedAtMillis: Long
)

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(
            value = ["accountId", "noteId", "localVersion"],
            unique = true
        )
    ]
)
data class OutboxRow(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val localVersion: Long,
    val requestJson: String,
    val createdAtMillis: Long
)
```

- `NoteRow` là dữ liệu đã được lưu local.
- `DraftRow` lưu một bản nháp chưa nhất thiết được commit thành phiên bản note mới hoặc chưa sync.
- `OutboxRow` lưu snapshot operation đủ để retry với **cùng operation ID và payload**.
- Mọi key có `accountId` để giảm khả năng trộn dữ liệu A/B. Việc authorize request vẫn thuộc authentication/data boundary; chỉ có composite key chưa là toàn bộ security.

### 8.2. DAO đọc Flow và trạng thái tạm lưu

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotebookDao {
    @Upsert
    suspend fun upsertNote(note: NoteRow)

    @Upsert
    suspend fun upsertDraft(draft: DraftRow)

    @Upsert
    suspend fun upsertOperation(op: OutboxRow)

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
    ): Flow<NoteRow?>

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeDraft(
        accountId: String,
        noteId: String
    ): Flow<DraftRow?>

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getDraft(
        accountId: String,
        noteId: String
    ): DraftRow?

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
    ): NoteRow?

    @Query(
        """
        SELECT * FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        LIMIT 1
        """
    )
    suspend fun getOperation(
        accountId: String,
        operationId: String
    ): OutboxRow?

    @Query(
        """
        DELETE FROM note_drafts
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun deleteDraft(
        accountId: String,
        noteId: String
    )
}
```

`Flow` từ Room phát lại khi collector được subscribe trên process mới. Không cần giữ collector cũ sống qua process death; chỉ cần **tạo lại** observer đúng account/note khi UI trở lại.

### 8.3. Database demo

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteRow::class,
        DraftRow::class,
        OutboxRow::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDb : RoomDatabase() {
    abstract fun notebookDao(): NotebookDao
}
```

`version=1` là **chỉ cho ví dụ database mới**. App thật phải giữ lịch sử schema và migrations khi nâng version; đừng gán version 1 hoặc bật destructive migration để “sửa” lỗi sau restart.

## 9. Ghi bản nháp bằng thao tác có kết quả xác nhận

### 9.1. Repository dùng Room transaction

```kotlin
import androidx.room.withTransaction

class NotebookRepository(
    private val db: NotebookDb,
    private val nowMillis: () -> Long
) {
    suspend fun saveDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    ) {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())

        db.withTransaction {
            db.notebookDao().upsertDraft(
                DraftRow(
                    accountId = accountId,
                    noteId = noteId,
                    draftTitle = title,
                    draftBody = body,
                    editedAtMillis = nowMillis()
                )
            )
        }
    }
}
```

Hàm `saveDraft()` chỉ thành công sau khi `Room.withTransaction` hoàn tất. UI có thể báo **“Bản nháp đã lưu trên thiết bị”** khi lời gọi trở về bình thường. Nếu coroutine đang chạy và process bị kill **trước commit**, không bảo đảm body mới đã được ghi.

### 9.2. Autosave có một khoảng cửa sổ rủi ro

Nếu app debounce 500 ms mới ghi draft, quá trình kết thúc sau 200 ms có thể làm mất **những ký tự mới nhất**, dù các lần autosave trước đã bền. Đây là **trade-off**, không phải bug không thể xảy ra vì có Room.

Có ba lựa chọn rõ:

1. **Nút Lưu**: người dùng thấy xác nhận sau DB commit; xác định ranh giới durable rõ.
2. **Autosave ngắn/định kỳ**: hiển thị “Đang lưu…” cho đến khi commit; chấp nhận/tài liệu hóa cửa sổ mất dữ liệu chưa commit.
3. **Saved-state bổ sung nhỏ**: giữ text ngắn nếu policy cho phép; nhưng không bảo đảm với draft lớn hoặc mọi dạng restart.

Không nói “không bao giờ mất một ký tự” nếu code chỉ gọi `debounce` rồi hy vọng `onStop` chạy trước kill.

### 9.3. Cần đảm bảo thứ tự writes

Nếu người dùng gõ nhanh và hai autosave chạy song song, một phiên bản draft **cũ** có thể commit **sau** bản mới hơn. Production nên serialize writes hoặc dùng `draftVersion`/updated timestamp có kiểm tra tại SQL boundary. `editedAtMillis` đơn thuần không tránh race nếu thời gian được cấp không đơn điệu hoặc code upsert vô điều kiện.

### 9.4. Tránh lưu thông tin cá nhân vào log

Bản nháp là nội dung người dùng. Không log `draftBody`, không đưa body vào telemetry benchmark hoặc trace label. Nếu note nhạy cảm, tuân thủ yêu cầu bảo mật lưu trữ/backup/session; tránh lấy từ tài khoản production để làm fixture low-memory.

## 10. Tạo operation đồng bộ bền vững trước khi enqueue Worker

Lưu note + operation trong cùng DB transaction:

```kotlin
import androidx.room.withTransaction

suspend fun commitNoteVersion(
    db: NotebookDb,
    note: NoteRow,
    operation: OutboxRow
) {
    require(note.accountId == operation.accountId)
    require(note.noteId == operation.noteId)
    require(note.localVersion == operation.localVersion)

    db.withTransaction {
        val dao = db.notebookDao()
        dao.upsertNote(note)
        dao.upsertOperation(operation)
        dao.deleteDraft(note.accountId, note.noteId)
    }
}
```

**Tiền điều kiện:** `operationId`, `localVersion` và `requestJson` phải được tạo **một lần khi commit nghiệp vụ**, không tạo trong mỗi `Worker.doWork()`. Nếu process chết sau DB commit nhưng trước khi enqueue, app khởi động lại phải có **outbox reconciliation/enqueue** để operation không bị bỏ quên.

### 10.1. Trạng thái trong tình huống bài

- Note local `note-a-042` đã ở phiên bản v2.
- Remote revision đã biết: `R1` từ v1.
- Outbox `op-a-042-v2` còn `pending`.
- Process chết khi Worker đang gửi v2.
- Sau restart, Worker mới đọc lại `op-a-042-v2`, gửi **cùng key và payload**.
- Không đánh dấu v2 đã synced vì WorkManager đã chạy xong một lần; chỉ cập nhật sau ACK hợp lệ theo protocol.

### 10.2. Tại sao phải atomic?

Nếu note v2 commit nhưng outbox chưa tạo, worker mới không biết cần sync. Nếu outbox đã tạo nhưng note v2 chưa commit, worker có thể gửi trạng thái không nhất quán. Transaction Room giúp đảm bảo phần dữ liệu **trên thiết bị** cùng commit/rollback, không gộp transaction của backend server vào Room.

### 10.3. Nếu server đã ghi nhưng ACK bị mất

Retry có thể gửi request lần thứ hai. Backend cần idempotency ledger/server contract để tránh tạo note hoặc revision trùng. **WorkManager cung cấp scheduling, không cung cấp exactly-once business commit**; tính đúng phụ thuộc outbox + stable key + backend.

## 11. Model hóa UI state của màn hình ghi chú

```kotlin
sealed interface EditorUiState {
    data object Loading : EditorUiState

    data class Ready(
        val noteId: String,
        val title: String,
        val body: String,
        val hasUnsavedChanges: Boolean
    ) : EditorUiState

    data object NotFound : EditorUiState
    data object SignInRequired : EditorUiState
    data object AccessDenied : EditorUiState

    data class SaveFailed(
        val reason: String
    ) : EditorUiState
}
```

**Không lưu `EditorUiState.Ready` với body lớn vào saved instance state.** Sau process restart, state mới nên bắt đầu bằng `Loading`, kiểm tra session/owner, truy vấn Room rồi dựng `Ready`. Nếu note bị xóa hoặc tài khoản không đúng, hiển thị `NotFound/AccessDenied/SignInRequired` thay vì dùng `!!` trên note null.

### 11.1. Ưu tiên state minh bạch

| Tình huống | UI đúng |
| --- | --- |
| Room chưa tải lại sau restart | Loading, không flash note của user trước. |
| Đọc được note A trong session A | Ready với nội dung vừa commit. |
| Có durable draft của A | Hiển thị draft theo policy, đánh dấu đã lưu local. |
| Note đã bị xóa | NotFound, không crash hoặc mở note khác. |
| A logout, B active | Không hiển thị cached body/draft của A. |
| Sync pending, offline | Local saved, chờ sync. |
| Room query lỗi/migration fail | Trạng thái lỗi phù hợp, không giả “không có note”. |

### 11.2. Cẩn thận nguồn dữ liệu đồng thời

Room `observeNote` và `observeDraft` có thể phát ở những thời điểm khác nhau. Nếu kết hợp hai flows, chọn policy source-of-truth rõ (draft hay committed note) và tránh chớp UI từ note cũ sang draft mới một cách gây mất nội dung. Một repository có thể combine hai flows thành `EditorUiState`, nhưng test phải kiểm tra trạng thái khi một flow chưa emit xong.

## 12. `SavedStateHandle` giữ ID, không giữ toàn bộ note

Một ViewModel mới có thể nhận route argument `noteId` qua `SavedStateHandle`. Ví dụ:

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val dao: NotebookDao,
    private val activeAccount: () -> String?
) : ViewModel() {

    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"]) {
            "Navigation must supply noteId"
        }

    fun observe(): Flow<EditorUiState> {
        val account = activeAccount()
            ?: return kotlinx.coroutines.flow.flowOf(
                EditorUiState.SignInRequired
            )

        return dao.observeNote(account, noteId).map { note ->
            if (note == null) {
                EditorUiState.NotFound
            } else {
                EditorUiState.Ready(
                    noteId = note.noteId,
                    title = note.title,
                    body = note.body,
                    hasUnsavedChanges = false
                )
            }
        }
    }
}
```

**Đây là một mẫu đơn giản**, không phải production auth solution. `activeAccount()` được đọc **một lần tại lúc gọi `observe()`**; trong ứng dụng cho phép logout/login khi màn hình đang mở, hãy dùng `Flow<Session>` và `flatMapLatest` theo session, **kiểm soát cache/queries theo owner**. Nếu không, collector cũ có thể còn phát note A khi B active.

### 12.1. Missing route ID không nên crash vô ích

`checkNotNull` ở đây thể hiện invariant điều hướng; với deep link/notification từ nguồn ngoài, cần validate argument và chuyển sang state `InvalidLink/NotFound` thay vì để unhandled exception. **Đừng đặt default note ID giả**, vì có thể mở nhầm ghi chú của user.

### 12.2. Khi process bị kill

Mọi instance ViewModel cũ đã mất. `SavedStateHandle` có thể được khôi phục **nếu saved state còn hợp lệ**. Note/draft phải được đọc lại từ Room; không cố deserialize cả note body từ Handle khi không cần.

### 12.3. Hướng đúng cho session động

```kotlin
// Ý tưởng trong repository/ViewModel:
// sessionFlow.flatMapLatest { session ->
//     if (session == null) flowOf(SignInRequired)
//     else observeNoteAndDraft(
//         accountId = session.accountId,
//         noteId = noteId
//     )
// }
//
// Không reuse Flow của account A cho account B.
```

`flatMapLatest` hủy collector cũ theo thay đổi session, nhưng **không thay thế authorization thực** ở repository/DB/backend; mọi write và access cần owner/account scope.

## 13. Compose state: UI nhỏ lưu, dữ liệu nặng đọc lại

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun NoteSearchControls() {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    Column {
        Text("Tìm ghi chú")
        TextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Từ khóa") }
        )
    }
}
```

Trong trường hợp Android lưu và khôi phục state của activity/task, `query` có thể trở lại sau rotation hoặc system process death. Nhưng **không bảo đảm** trong mọi loại cold launch, user task dismissal hay force-stop.

### 13.1. Không gửi toàn bộ list vào saved state

`rememberSaveable { mutableStateOf(notes) }` với 500–5.000 note có thể vượt dung lượng Bundle/IPC, gây chi phí serialization và thậm chí `TransactionTooLargeException`. Danh sách nên đọc từ Room/Paging; saved state chỉ giữ query/filter, một anchor ID hoặc lựa chọn nhỏ.

### 13.2. `rememberLazyListState` và scroll

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState

@Composable
fun SavedNoteList(
    notes: List<NoteRow>,
    onOpen: (String) -> Unit
) {
    val listState = rememberLazyListState()

    LazyColumn(state = listState) {
        items(
            items = notes,
            key = { note -> note.noteId }
        ) { note ->
            Text(
                text = note.title,
                modifier = Modifier.clickable {
                    onOpen(note.noteId)
                }
            )
        }
    }
}
```

Đoạn Compose này cần imports `Modifier`, `clickable`, `Text` theo Compose BOM. `rememberLazyListState` dùng saver để hỗ trợ lưu các thông số scroll qua cơ chế saved state khi owner còn khả năng restore. **Không** dùng saved scroll index làm identity nghiệp vụ: nếu Room sort thay đổi, index cũ có thể trỏ note khác. Khi cần giữ đúng note `note-a-120`, cân nhắc lưu **anchor note ID + offset nhỏ**, kiểm tra nó còn tồn tại rồi cuộn tới index tương ứng sau khi list load.

### 13.3. Phục hồi scroll mà không làm sai tài khoản

Nếu A đang ở note index 120 rồi B đăng nhập, không dùng `SavedStateHandle["scrollIndex"]=120` để tự động trỏ tới note thứ 120 của B như thể đó là cùng note. Scroll state có thể reset theo account hoặc được scope theo owner; **không dùng vị trí UI làm cơ sở kiểm soát quyền**.

### 13.4. Đừng khởi động load/sync trực tiếp mỗi recomposition

Dùng ViewModel/repository và `LaunchedEffect(noteId, ...)` khi thực sự cần lifecycle-triggered effect, nhưng tránh mỗi recomposition làm lại request hoặc tạo outbox ID mới. Room `Flow` và `collectAsStateWithLifecycle` phù hợp hơn việc tự polling danh sách trong body composable.


## 14. Lifecycle: lưu đúng lúc thay vì chờ callback cuối

Một app có thể đi qua `onPause`/`onStop` khi người dùng chuyển tác vụ. Nhưng nếu hệ thống kết thúc process trong nền, **không có bảo đảm `onDestroy()` sẽ được gọi**. Saved state cũng không phải một transaction database tự động. Do đó, các thao tác quan trọng phải **được lưu khi chúng xảy ra hoặc khi user xác nhận**.

### 14.1. Vai trò của các callback

| Điểm vòng đời | Việc phù hợp | Điều không nên giả định |
| --- | --- | --- |
| `onCreate` | Khởi tạo view/container, observe Room, nhận route. | Không chỉ xảy ra một lần trong cả phiên người dùng. |
| `onStart`/`onResume` | Bắt đầu quan sát/tiếp tục thao tác phù hợp. | Không cần requery dữ liệu nếu đã dùng Flow là sai. |
| `onPause`/`onStop` | Tạm dừng camera/sensor, ngừng collector khi cần, lưu best-effort. | Đây là lần cuối chắc chắn app chạy. |
| `onSaveInstanceState` | Lưu **UI state nhỏ** để Android có thể restore. | Dùng làm database cho note, bitmap, payload lớn. |
| `onDestroy` | Cleanup khi lifecycle diễn ra bình thường. | Được gọi trước system process death. |
| `onTrimMemory` | Giảm cache khi OS yêu cầu, nếu callback tới. | Luôn được gọi trước low-memory kill. |
| `ViewModel.onCleared` | Hủy resource gắn với VM owner. | Luôn chạy khi process bị kill. |

### 14.2. Tình huống mất ký tự cuối

1. Người dùng gõ `"Bổ sung lịch hẹn thứ Sáu"`.
2. UI update `MutableStateFlow` ngay.
3. Autosave debounce 700 ms chưa hoàn thành.
4. User nhấn Home sau 200 ms.
5. OS giết process trong nền sau đó.
6. Khi mở lại, Room chỉ có nội dung từ lần commit trước.

Đó là **mất phần edit chưa durable**, không phải Room làm mất dữ liệu đã commit. Cần làm rõ trên UI thời điểm `Saving` và `SavedLocally`, lưu bản nháp ở những mốc hợp lý, có thể hỗ trợ thao tác Lưu tường minh. Bất kỳ policy autosave nào cũng phải tài liệu hóa khoảng thời gian có nguy cơ mất thay đổi chưa ghi.

### 14.3. Sửa lỗi bằng “ghi đồng bộ mọi phím” có hợp lý?

Không tự chuyển mọi keyboard event sang synchronous disk write trên main thread vì gây giật và ANR. Dùng repository coroutine/IO, DB transaction, kiểm soát thứ tự writes, UI state pending/saved; cân bằng UX và durability. Tùy yêu cầu sản phẩm có thể có hàng đợi commit/snapshot, nhưng **không hứa đã lưu trước khi transaction thực sự hoàn tất**.

## 15. Các tín hiệu bộ nhớ từ Android: dùng đúng câu hỏi

**Thiết bị có ít RAM** là một thuộc tính của thiết bị; **đang thiếu bộ nhớ** là trạng thái runtime; **app dùng quá nhiều bộ nhớ** là một vấn đề profile riêng. Không dùng một API duy nhất để trả lời cả ba.

### 15.1. `ActivityManager` và `MemoryInfo`

```kotlin
import android.app.ActivityManager
import android.content.Context

data class DeviceMemorySnapshot(
    val lowRamClass: Boolean,
    val appMemoryClassMb: Int,
    val availableSystemMb: Long,
    val lowMemoryNow: Boolean,
    val systemLowThresholdMb: Long
)

fun readDeviceMemory(
    context: Context
): DeviceMemorySnapshot {
    val manager = context.getSystemService(
        Context.ACTIVITY_SERVICE
    ) as ActivityManager

    val memoryInfo =
        ActivityManager.MemoryInfo()

    manager.getMemoryInfo(memoryInfo)

    val bytesPerMb = 1024L * 1024L
    return DeviceMemorySnapshot(
        lowRamClass = manager.isLowRamDevice,
        appMemoryClassMb = manager.memoryClass,
        availableSystemMb =
            memoryInfo.availMem / bytesPerMb,
        lowMemoryNow = memoryInfo.lowMemory,
        systemLowThresholdMb =
            memoryInfo.threshold / bytesPerMb
    )
}
```

Đây là **snapshot tại một thời điểm**, không đo mọi quá trình cấp phát và không thể dự đoán chính xác khi nào OS kill process.

### 15.2. Đọc từng chỉ số

- `isLowRamDevice`: Android phân loại thiết bị RAM thấp; hữu ích cho strategy, **không cho biết process sắp bị kill**.
- `memoryClass`: lớp giới hạn heap ứng dụng (MB) cho app bình thường, không phải tổng RAM vật lý.
- `MemoryInfo.availMem`: bộ nhớ hệ thống đang có thể cấp theo mô hình hệ thống, không đồng nghĩa memory của app.
- `MemoryInfo.lowMemory`: cờ đánh giá pressure tại thời điểm query.
- `MemoryInfo.threshold`: ngưỡng hệ thống cho tình trạng low memory, không phải ngưỡng riêng của Room hay Compose.

### 15.3. Không nên quyết định xóa dữ liệu từ snapshot

Ví dụ sai: nếu `lowMemoryNow=true` thì `db.clearAllTables()` để giải phóng RAM. Room data là dữ liệu bền của người dùng; xóa database không phải dọn cache, có thể làm mất note chưa sync. Chỉ eviction **cache có thể tái tạo** hoặc giảm công việc không cần thiết.

### 15.4. `largeHeap` không phải cách sửa leak phổ quát

Có thể khai báo `android:largeHeap` cho một số use case đặc biệt, nhưng xin thêm heap **không sửa** resource leak, bitmap full-resolution hoặc việc giữ Activity cũ. Chỉ dùng khi có lý do được đo và chính sách Android phù hợp; không coi nó là cách bảo đảm app sẽ sống lâu hơn dưới memory pressure.

## 16. Xác định nguyên nhân lần thoát trước bằng `ApplicationExitInfo`

Từ **Android 11/API 30**, `ActivityManager.getHistoricalProcessExitReasons(...)` có thể trả các bản ghi lý do process đã kết thúc. Đây là dữ liệu **lịch sử**, không phải thông báo realtime trước khi OS kill.

### 16.1. Ví dụ Kotlin đọc dữ liệu exit

```kotlin
import android.app.ActivityManager
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build

data class PreviousExit(
    val processName: String,
    val reason: Int,
    val timestampMillis: Long,
    val lastSampledPssKb: Long
)

fun latestPreviousExit(
    context: Context
): PreviousExit? {
    if (Build.VERSION.SDK_INT <
        Build.VERSION_CODES.R
    ) {
        return null
    }

    val manager = context.getSystemService(
        Context.ACTIVITY_SERVICE
    ) as ActivityManager

    val info = manager
        .getHistoricalProcessExitReasons(
            context.packageName,
            0,
            1
        )
        .firstOrNull()
        ?: return null

    return PreviousExit(
        processName = info.processName,
        reason = info.reason,
        timestampMillis = info.timestamp,
        lastSampledPssKb = info.pss
    )
}
```

### 16.2. Cách hiểu `reason`

| Reason (API hỗ trợ) | Diễn giải | Lưu ý |
| --- | --- | --- |
| `REASON_LOW_MEMORY` | Hệ thống ghi nhận low-memory kill. | **Không phải mọi thiết bị hỗ trợ** báo mã này. |
| `REASON_CRASH` | Process chết do Java/Kotlin uncaught exception. | Cần stack trace để tìm nguyên nhân. |
| `REASON_CRASH_NATIVE` | Native crash. | Cần tombstone/native symbols khi có. |
| `REASON_ANR` | Process liên quan ANR. | Cần ANR/thread traces. |
| `REASON_USER_REQUESTED` | Kết thúc do yêu cầu của user/OS policy tương ứng. | Không nhầm low-memory kill. |
| `REASON_SIGNALED` | Process nhận signal; có thể là SIGKILL. | Không khẳng định là low-RAM chỉ từ SIGKILL. |
| `REASON_UNKNOWN` | Không có lý do xác định. | Không tự điền “low memory” bằng suy đoán. |

`ApplicationExitInfo.REASON_LOW_MEMORY` có thể **không được báo trên một số thiết bị**. Khi được OS kill dưới memory pressure, có thiết bị chỉ báo `REASON_SIGNALED` với `SIGKILL`. Android có `ActivityManager.isLowMemoryKillReportSupported()` để kiểm tra khả năng hỗ trợ khi API thích hợp. **Không gán mọi SIGKILL thành low-memory kill**: một process có thể bị signal do lý do khác.

### 16.3. Những giới hạn của exit history

- Ring buffer chỉ giữ **một số bản ghi gần đây**, có thể bị ghi đè.
- `getPss()` là **lần lấy mẫu gần nhất**, không phải RAM chính xác ngay trước thời điểm chết; có thể bằng 0.
- Query với `packageName`/PID phải đúng process liên quan.
- Trên Android API 29 trở xuống, API này không có.
- Telemetry gửi đi phải hạn chế process/user identifiers và tuân thủ chính sách riêng tư.
- Nếu test `am force-stop`, lý do không phải bằng chứng hệ thống đã thiếu RAM.

**Không coi một trường reason là root cause memory leak.** Nó cho biết điều kiện kết thúc process; muốn tìm allocation/leak cần memory profiling.

## 17. `onTrimMemory`: dọn cache tái tạo được, không cứu dữ liệu ở phút cuối

Android có thể báo memory pressure qua `ComponentCallbacks2.onTrimMemory(level)`. Callback là **gợi ý tối ưu** và có thể không đến trong mọi tình huống kill. Không phụ thuộc vào nó để ghi note/draft/outbox.

### 17.1. Skeleton dọn cache thumbnail

```kotlin
import android.app.Application

interface ThumbnailCache {
    fun evictNonVisibleThumbnails()
    fun clearAllInMemory()
}

class NotebookApplication : Application() {
    // Production: inject hoặc khởi tạo đúng ở app container.
    lateinit var thumbnailCache: ThumbnailCache

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)

        // Chỉ khi cache đã được khởi tạo và có thể tái tạo.
        if (!::thumbnailCache.isInitialized) return

        if (level >= TRIM_MEMORY_UI_HIDDEN) {
            thumbnailCache.evictNonVisibleThumbnails()
        }
    }
}
```

**Cảnh báo version:** Mẫu dùng `TRIM_MEMORY_UI_HIDDEN` để giải phóng thumbnail không còn hiển thị, **không** đợi các mức `TRIM_MEMORY_RUNNING_LOW`/`RUNNING_CRITICAL` (những mức này không còn được gửi cho ứng dụng trên Android API 34+ và đã bị deprecated ở API 35). Dù vậy, không có bảo đảm callback được gọi trước khi process chết. Nếu image loader có cơ chế lifecycle/cache riêng, ưu tiên hook được khuyến nghị của thư viện thay vì clear cache tùy tiện.

### 17.2. Cache nào có thể bỏ?

| Dữ liệu | Có thể evict khi pressure? | Vì sao |
| --- | --- | --- |
| Bitmap thumbnail trong RAM | Có nếu load lại an toàn. | Dữ liệu gốc ở file/cache có chính sách. |
| Kết quả text layout/mapping cache | Có nếu tái tạo nhanh và chính xác. | Không là nguồn dữ liệu nghiệp vụ. |
| Danh sách note trong Room | **Không** xóa DB. | Dữ liệu user phải bền vững. |
| Draft đang soạn chưa commit | Không có phương án bảo toàn qua eviction RAM. | Phải có durable save từ trước. |
| Outbox operation pending | **Không** xóa DB. | Cần retry đúng key sau restart. |
| Session secret | Không lưu/duy trì tùy tiện chỉ vì cache. | Theo chính sách auth/secure storage. |

### 17.3. Đừng flush quá nhiều trong callback

Ghi đồng bộ hàng nghìn notes hoặc decode lại mọi ảnh trong `onTrimMemory` có thể làm tình hình pressure xấu đi. Trim callback nên ngắn, không block main, dọn **cache dễ tái tạo**, không là điểm duy nhất quản lý dữ liệu.

## 18. Tìm memory leak và allocation churn

Một app có thể bị kill bình thường do hệ thống thiếu RAM mà không có leak. Nhưng nếu PSS/heap tăng liên tục khi ra-vào editor, có thể có **tham chiếu giữ Activity, View, Bitmap, listener hoặc collector cũ**.

### 18.1. Các dấu hiệu cần quan sát

- Sau mỗi lần mở/đóng editor, số instance Activity/Fragment/View cũ **không giảm** khi GC hợp lý.
- Bitmap/thumbnails tăng mãi dù màn hình ảnh đã đóng.
- Coroutine `GlobalScope`/singleton giữ `Context`/Activity.
- Flow collector được tạo thêm mỗi recomposition và không hủy.
- Listener camera/BLE/location giữ owner cũ qua navigation.
- Large text/attachment bị nhét vào saved state cùng nhiều bản copy.

### 18.2. Dùng Memory Profiler đúng cách

1. Chạy app trên thiết bị mục tiêu hoặc thiết bị test tương đương.
2. Ghi baseline sau app ổn định, không còn initial load.
3. Mở/đóng editor 10 lần bằng cùng fixture.
4. Quan sát managed heap/native allocations và GC.
5. Nếu nghi leak, thu heap dump ở test environment và xem **reference path tới GC roots**.
6. So before/after object counts/retained size.
7. Tái hiện process recreation và kiểm tra owner cũ có bị giữ không.
8. Test lại khi có thumbnail/background workers.

`Android Studio Memory Profiler` và các công cụ heap analysis có overhead; dùng cho chẩn đoán. Không lấy memory snapshot từ emulator rồi kết luận mọi thiết bị 1 GB đều dùng đúng lượng RAM như vậy.

### 18.3. PSS khác heap size

- **Java/Kotlin managed heap**: bộ nhớ quản lý bởi runtime.
- **Native allocations**: có thể chứa buffer/graphics/codec.
- **Graphics memory**: textures và tài nguyên đồ họa.
- **PSS**: ước tính bộ nhớ vật lý phân bổ cho process theo chia sẻ.
- **`getMemoryClass`**: lớp heap limit, không phải PSS thực tế.

Các metric trả lời **những câu hỏi khác nhau**. Một bản nháp string nhỏ có thể không phải nguyên nhân RAM cao; ảnh full-resolution hoặc reference leak có thể quan trọng hơn.

## 19. Thumbnail, Compose LazyColumn và màn hình ít RAM

Danh sách 500 ghi chú có ảnh thumbnail có thể tạo pressure dù `LazyColumn` chỉ compose items nhìn thấy và vùng prefetch. App nên:

1. Decode ảnh ở kích thước cần hiển thị, không lấy ảnh gốc nhiều megapixel cho thumbnail 64dp.
2. Dùng image loader có memory/disk cache theo khả năng và ownership.
3. Không tạo `Bitmap` mới ngay trong body composable mỗi recomposition.
4. Dùng stable item key, đặt kích thước hàng/placeholder phù hợp.
5. Không giữ `List<Bitmap>` cho toàn bộ 500 notes trong ViewModel.
6. Chỉ preload vừa đủ; cân nhắc giảm prefetch khi low-RAM nếu có bằng chứng đo.
7. Hủy/cleanup request theo lifecycle khi item rời màn hình.
8. Test danh sách rất dài, fontScale lớn, tablet multi-pane và trường hợp quay về sau process restart.

### 19.1. Một bitmap có thể lớn hơn tưởng tượng

Một ảnh ARGB_8888 2.000×2.000 pixel có thể cần xấp xỉ:

\[
2000 \times 2000 \times 4 \text{ byte} = 16\,000\,000 \text{ byte}
\]

Tương đương khoảng **15,26 MiB** (chia `1024²`), **chưa tính** overhead/cache/native/GPU allocations. Đối với thumbnail, decode theo kích thước thực phù hợp có thể giảm áp lực đáng kể.

### 19.2. Cùng một hình có thể xuất hiện ở nhiều nơi

Nếu thumbnail được giữ trong memory cache và một biến singleton khác, hoặc dùng hai image loaders với cache độc lập, bộ nhớ có thể bị giữ trùng. Trace heap/reference owners thay vì tự động cắt hết ảnh khiến UI mất chức năng.

### 19.3. Không dùng “tắt ảnh trên low-RAM” như một giải pháp mặc định

Có thể chọn layout tối giản, thumbnail nhỏ hoặc ít prefetch trên thiết bị low-RAM **nếu đo và đáp ứng UX**. Nhưng phân loại thiết bị low-RAM chỉ là tín hiệu, không thay thế benchmark/trải nghiệm accessibility; chính sách sản phẩm phải ghi rõ những thay đổi giao diện.

## 20. Lifecycle-aware Flow và tránh collector nhân đôi

`Room Flow` có thể phát sau khi process mới được tạo. Việc này bình thường. Rủi ro là collector không tuân owner, hoặc mỗi lần composition chạy lại tạo một subscription khác.

### 20.1. Trong Compose

```kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteRoute(
    viewModel: NoteRouteViewModel
) {
    val state =
        viewModel.uiState.collectAsStateWithLifecycle()

    // Render dựa trên state.value; mỗi state có nhánh
    // Loading, Ready, NotFound, SignInRequired, Error.
}
```

`NoteRouteViewModel` là type app cần định nghĩa. `collectAsStateWithLifecycle` giúp tôn trọng lifecycle state khi collect, nhưng **không** tự lưu `uiState` vào disk hoặc giúp ViewModel sống qua process death. ViewModel phải rehydrate từ Room/session khi mới khởi tạo.

### 20.2. Trong Fragment dùng lifecycle của View

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

Đây là **đoạn trong Fragment sau khi view được tạo**, cần imports `Lifecycle`, `lifecycleScope`, `repeatOnLifecycle` và coroutine `launch/collect`. Nếu dùng `fragment.lifecycleScope` nhưng update binding đã bị destroy, callback có thể giữ view cũ. `repeatOnLifecycle` hủy/tạo collector theo state, không giữ resource khi UI không hoạt động.

### 20.3. `viewModelScope` có thể bị hủy

Khi VM owner bị clear, coroutine bị cancel theo scope. Khi process chết, scope cũng mất mà không có “resume” tại dòng `suspend` cũ. **Công việc cần bảo đảm chạy về sau** (sync) nên dùng WorkManager + Room outbox, không dùng `viewModelScope.launch` thay thế durable scheduling.

## 21. WorkManager và process death: retry có thể chạy lại

WorkManager lưu thông tin lịch công việc trong DB riêng và dùng các cơ chế scheduling để làm tiếp khi điều kiện phù hợp. Nhưng:

- WorkManager không bảo đảm chạy tức thì sau process restart.
- `Worker.doWork()` có thể bị stop/cancel/re-execute.
- Một operation có thể được xử lý nhiều lần ở tầng transport.
- Không được dùng `WorkRequest.id` hay `runAttemptCount` làm **business idempotency key**.
- WorkInfo `SUCCEEDED` không tự là bằng chứng server đã ACK nếu business code sai.
- Nếu WorkManager chưa kịp được enqueue trước process death, **outbox reconcile** sau khởi tạo app là đường khôi phục cần thiết.
- Nếu người dùng force-stop app, lịch chạy lại chịu chính sách hệ thống/stopped state và cơ chế reschedule; **không khẳng định task vẫn chạy trong stopped state**.

### 21.1. Scheduling từ operation đã lưu

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun scheduleNoteSync(
    manager: WorkManager,
    accountId: String,
    operationId: String
) {
    val work =
        OneTimeWorkRequestBuilder<SyncNoteWorker>()
            .setInputData(
                workDataOf(
                    "accountId" to accountId,
                    "operationId" to operationId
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
        "sync:" + accountId + ":" + operationId,
        ExistingWorkPolicy.KEEP,
        work
    )
}
```

`SyncNoteWorker` phải được app định nghĩa và inject/use Room repository đúng cách. Đây là **đoạn scheduler**, không phải Worker hoàn chỉnh.

### 21.2. Worker skeleton

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SyncNoteWorker(
    context: Context,
    params: WorkerParameters,
    private val sync: SyncPendingOperation
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val account =
            inputData.getString("accountId")
                ?: return Result.failure()
        val operation =
            inputData.getString("operationId")
                ?: return Result.failure()

        return try {
            sync.execute(account, operation)
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
```

`SyncPendingOperation` là use case của ứng dụng. Constructor có dependency bổ sung **cần custom WorkerFactory/Hilt assisted injection**, WorkManager không tự tạo được chỉ từ `Context` và `WorkerParameters`. `sync.execute` phải validate account/outbox, gửi request có idempotency key, xác nhận ACK và cập nhật Room transaction **trước** khi coi là thành công.

### 21.3. Nguyên tắc kiểm tra khi process chết giữa network

1. Room outbox `op-a-042-v2` đã commit.
2. Worker lấy snapshot của cùng operation.
3. OS có thể giết process **trước request**, **sau khi server commit nhưng trước ACK** hoặc **sau ACK nhưng trước DB transaction**.
4. Sau khôi phục, work/reconciliation lấy **cùng operation ID và payload**.
5. Backend idempotency xử lý trùng requests.
6. Client ghi ACK đúng note/localVersion và xóa outbox bằng Room transaction.
7. Nếu local user đã sửa tiếp v3, ACK v2 không được đặt toàn note thành “đã synced”.

**Không** viết `Result.success()` ngay sau khi HTTP đã send nhưng chưa đọc/validate ACK; việc đó biến mất phản hồi thành giả thành công.

## 22. Tài khoản, quyền truy cập và state sau restart

Một lỗi nghiêm trọng trên thiết bị ít RAM là:

```text
A đang mở note-a-042, cache chứa body của A
  → A logout, B login
  → Activity/process bị tạo lại
  → ViewModel mới khôi phục noteId của A
  → UI tin stale saved accountId hoặc singleton
  → Hiển thị body A cho B
```

### 22.1. Thứ tự cần thực hiện

- Xác định **current authenticated session** bằng nguồn đáng tin cậy.
- Chỉ dùng restored noteId như **yêu cầu tìm dữ liệu**, không như quyền truy cập.
- Query Room theo `accountId` từ session và noteId.
- Nếu session đổi, hủy collectors/callbacks cũ và clear UI content trước khi load account mới.
- ACK/outbox của A không được gửi bằng token B.
- Nội dung note A chưa sync cần policy giữ/xóa local rõ ràng, không xóa nhầm khi user B đăng nhập.
- Mọi tài nguyên attachment/cache cũng cần owner isolation, không chỉ table notes.

### 22.2. Test account A/B bắt buộc

| Kịch bản | Kết quả cần |
| --- | --- |
| A → process death → A restore | Note A đọc được từ Room/session A. |
| A logout → B login → mở link A | B không đọc/ghi được note A. |
| A logout → B login khi Worker A pending | Không gửi op A bằng token B. |
| A logout → B login trong lúc Room Flow A đang emit | UI không flash body A dưới session B. |
| Session hết hạn sau process death | SignInRequired/reauth, local drafts giữ theo policy. |
| B có cùng `noteId` trong namespace riêng | Chỉ truy vấn row của B, không lẫn owner. |

### 22.3. SavedStateHandle không phải bằng chứng xác thực

Một field `savedStateHandle["accountId"]` có thể đã cũ. Dùng nó để phục hồi UX state/route nếu thích hợp, nhưng **server authorization và repository access** dựa trên session hiện tại. Đừng giả mạo quyền bằng việc restore một String.

## 23. Navigation, deep link và back stack khi task được khôi phục

Sau process death, Android có thể khôi phục Activity/task và Navigation state, nhưng repository/VM lại mới. Một deep link hoặc PendingIntent cũ có thể trỏ note đã bị xóa hoặc owner khác.

### 23.1. Những bất biến cần kiểm tra

1. Đúng account/scope ngay cả khi route ID được restore.
2. Không tạo hai destination giống nhau khi `NavHost` khôi phục back stack và `LaunchedEffect` lại navigate.
3. Không tự chọn một note ID mặc định khi route thiếu/sai.
4. Nếu note không tồn tại → NotFound, không `!!` hoặc crash.
5. Nếu cần login → SignInRequired, sau login mới trả về route hợp lệ nếu policy cho phép.
6. Sau app process restart, Back trở về đúng destination dự kiến, không loop login/detail.
7. Màn list không tự mở detail bởi side effect chạy lại không có guard.
8. Không phụ thuộc saved scroll index để nhận diện note.

### 23.2. Khi nào cần reset giao diện?

Nếu người dùng chủ ý mở app mới từ launcher sau task dismissal, ứng dụng có thể hiển thị màn hình mặc định thay vì khôi phục vị trí cũ — điều này có thể **đúng sản phẩm**. Nhưng phải test quyền và dữ liệu đã commit trong Room còn, chứ không yêu cầu mọi cold launch trả chính xác màn editor cũ.

### 23.3. Android 12+ PendingIntent

Trong ứng dụng có notification actions, dùng flags mutable/immutable theo contract API và target SDK, requestCode/Intent identity phù hợp để không mở nhầm note. Tuy nhiên, đây là **một nhánh kiểm thử notification/navigation riêng**; không quy mọi lỗi restore thành thiếu RAM.

## 24. Tương thích schema Room sau upgrade và process restart

Process restart cũng có thể xảy ra ngay sau người dùng nâng app. Nếu database được tạo với schema v3, app mới dùng v4 thì **migrations** phải hợp lệ. Màn editor không thể khôi phục dữ liệu nếu khởi tạo Room thất bại.

### 24.1. Kiểm tra hai điều khác nhau

| Tình huống | Câu hỏi | Test phù hợp |
| --- | --- | --- |
| App v4 cold install DB rỗng | Schema mới có tạo được không? | Room create test. |
| App v3 đã có note/draft/outbox → upgrade v4 | Migration giữ dữ liệu và owner không? | Room MigrationTestHelper + data assertions. |
| Process bị giết khi v4 đang chạy | DB đã commit còn qua reopen? | File-backed Room persistence. |
| Network sync đang pending lúc upgrade | Operation/key/payload có còn sau migrate? | Migration + Worker reconciliation integration. |

**Không dùng `fallbackToDestructiveMigration()`** chỉ để tránh crash nếu hệ quả là xóa note/draft/outbox chưa đồng bộ. Chính sách nâng schema phải bảo toàn dữ liệu theo hợp đồng sản phẩm.

### 24.2. Room không tự bảo vệ khỏi logic xóa dữ liệu sai

Một app có thể mở DB hoàn toàn hợp lệ sau restart nhưng code `onCreate` lại gọi `clearAllTables()` để “reset cache”. Đây là bug của ứng dụng, không phải hệ thống low-memory; data persistence test phải bắt được việc này.

## 25. Thiết lập thiết bị thử ít RAM và mức áp lực bộ nhớ

### 25.1. Ba lớp môi trường

| Môi trường | Có ích cho | Giới hạn |
| --- | --- | --- |
| **AVD cấu hình RAM thấp** | Test lifecycle/reopen, lỗi giả định thiếu state, giới hạn bộ nhớ tương đối. | Host emulator/đường cấp phát khác máy thật. |
| **Thiết bị Android RAM thấp thật** | Kiểm tra quy trình tái hiện, responsiveness, memory pressure và process lifecycle. | OS/OEM chính sách khác, kill không deterministic. |
| **Thiết bị trung bình/cao RAM** | Control case để so comportamento. | Không thay được low-RAM coverage. |

**Chọn AVD RAM chẳng hạn 1–2 GB** chỉ là gợi ý lab, không có ý nghĩa mọi AVD chạy y hệt thiết bị bán ra với mức RAM đó. Nếu một AVD không khởi động ở cấu hình quá thấp, tăng RAM để chạy được và ghi rõ cấu hình thực, không mặc định đó là app bug.

### 25.2. Tạo AVD thấp RAM

Qua Android Studio Device Manager:

1. Tạo AVD với system image/Android API phù hợp mục tiêu hỗ trợ.
2. Mở Advanced Settings/Memory khi phiên bản IDE cho phép.
3. Chọn RAM thấp hơn máy tham chiếu nhưng hệ thống vẫn có thể boot ổn định.
4. Ghi `deviceName`, API, RAM cấu hình, resolution, ABI và refresh rate.
5. Cài bản app test **vẫn có Room và navigation thật**, không mock mọi thứ.
6. Seed 500 note và một draft đã commit.
7. Thử các ca C1/P1/P2 tách biệt.
8. Nếu AVD không tái hiện low-memory kill, **không báo đã kiểm thử LMK**; chỉ báo thử restore/relaunch.

### 25.3. Test với ảnh/đa cửa sổ

Trên low-RAM class, thử danh sách 500 notes có thumbnails, mở editor, chuyển giữa hai app, xoay màn hình, split-screen/window resize và thay đổi fontScale. Các biến thể là **testcase riêng** để khoanh vùng nguyên nhân, không cộng dồn trạng thái trừ khi cần mô phỏng hành trình thực.

### 25.4. Tránh stress gây hại

Không chạy script tạo hàng nghìn process/bitmap vô hạn trên thiết bị cá nhân hoặc môi trường đang chứa dữ liệu thật. Nếu dùng workload để tạo memory pressure, chỉ thực hiện trên thiết bị/AVD test được phép, có giới hạn, đo/tháo dỡ sau thử nghiệm và không giả tạo số liệu.


## 26. Test thiết bị: process restart khác low-memory kill thật

Không có một công tắc hoặc lệnh ADB phổ quát tái tạo **đầy đủ** low-memory killer (LMK) trên mọi thiết bị/OEM. Vì vậy cần tách:

1. **Deterministic restore:** kiểm `rememberSaveable`, `ActivityScenario.recreate()`, Room file reopen, WorkManager test mode.
2. **Black-box process restart:** đưa app xuống nền, chủ động yêu cầu kill, xác minh PID đã đổi, mở lại và kiểm data/UI.
3. **Low-memory device test:** trên thiết bị ít RAM, tạo workload phù hợp, quan sát OS thực sự kết thúc app và lý do nếu có.
4. **Cold/task dismissal:** force-stop, swipe khỏi Recents hoặc clear data — có hợp đồng khác, không thay thế P1.

### 26.1. Trình tự đo trên thiết bị

- Tạo dữ liệu note/draft/outbox trong **Room file**, chờ transaction commit.
- Ghi process PID hiện tại.
- Đưa app xuống nền qua Home.
- Thử kịch bản process restart có kiểm soát, hoặc workload thấp RAM được phép.
- Xác minh process cũ không còn bằng PID/logcat; nếu không kill, báo đúng.
- Mở lại qua Recents nếu cần test khôi phục task; nếu task mất, test cold launch riêng.
- Đọc lại note/draft/outbox đúng account và ID.
- Kiểm saved UI state chỉ theo phạm vi task/Bundle còn hợp lệ.
- Nếu API 30+, xem `ApplicationExitInfo` cho exit reason có hỗ trợ.
- Cho network trở lại, kiểm WorkManager retry cùng idempotency key.
- Ghi rõ **mô phỏng process restart** hay **OS-confirmed LMK**, không hoán đổi nhãn.

### 26.2. Lệnh ADB để kiểm tra PID

Các lệnh dưới đây **là ví dụ** chạy từ máy có Android SDK/ADB; không được thực thi trong lúc viết bài.

```bash
adb devices

# Ghi PID ban đầu của đúng app process.
adb shell pidof com.example.notebook

# Đưa app đang ở foreground xuống nền.
adb shell input keyevent KEYCODE_HOME

# Yêu cầu kết thúc process ở background nếu đủ điều kiện.
adb shell am kill com.example.notebook

# Kiểm tra đã bị kill chưa (có thể không có output).
adb shell pidof com.example.notebook
```

`am kill` **không bảo đảm** process bị kết thúc (có thể app chưa được coi là background hoặc bị service khởi lại). Ngay cả khi PID thay đổi, **đây không phải bằng chứng bị LMK vì thiếu RAM**. Lúc test restore task, dùng Recents/đường quay về tương ứng thay vì ép tạo task mới bằng Intent khác. Không copy lệnh trên sang thiết bị production của người dùng nếu không được phép.

### 26.3. Đừng dùng sai công cụ

| Hành động | Điều kiểm thử được | Không tự chứng minh |
| --- | --- | --- |
| Xoay màn hình | Configuration/activity recreation. | Process đã chết. |
| Developer option **Don't keep activities** | Activity được destroy khi không còn visible. | OS low-memory kill. |
| `ActivityScenario.recreate()` | Activity mới với saved Bundle theo Test API. | `Application`/ViewModel process được tạo lại hoàn toàn. |
| `StateRestorationTester` | Compose `rememberSaveable` restore logic. | Android OS kill hoặc Room durability. |
| `adb shell am kill` | Background process restart nếu OS cho phép. | LMK reason. |
| `adb shell am force-stop` | Stopped-state/cold re-entry behavior. | Task/saved instance state còn như OS kill. |
| `adb shell pm clear` | Test reset data/first run. | Room data còn qua process death. |
| Swipe app khỏi Recents | User task dismissal/OEM behavior. | Mọi máy đều xử lý như low memory. |

**Không dùng `pm clear` trong bài test “Room tồn tại sau khi process chết”**: nó xóa app data có chủ đích, làm mất database là đúng theo thao tác.

## 27. Compose test: `StateRestorationTester`

Test dưới đây xác minh state search query ngắn được Compose save/restore khi test giả lập saved-state pipeline. Đây **không** phải OS process death.

```kotlin
import androidx.compose.material3.TextField
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.StateRestorationTester
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextInput
import org.junit.Rule
import org.junit.Test

class NoteSearchRestoreTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun querySurvivesEmulatedRestore() {
        val tester = StateRestorationTester(rule)

        tester.setContent {
            var query by rememberSaveable {
                mutableStateOf("")
            }
            TextField(
                value = query,
                onValueChange = { query = it },
                modifier = Modifier.testTag("search")
            )
        }

        rule.onNodeWithTag("search")
            .performTextInput("lịch")

        tester.emulateSavedInstanceStateRestore()

        rule.onNodeWithTag("search")
            .assertTextContains("lịch")
    }
}
```

**Bằng chứng nếu chạy PASS:** Compose saved state giữ `query`. Không thể từ test này suy rằng draft body đã được commit vào Room, ViewModel sống qua process death hay UI tự restore sau force-stop.

### 27.1. Khi giá trị cần lưu lớn

Đừng đặt 500 note rows/bitmaps vào `rememberSaveable` để thử sức chịu đựng của Bundle trên thiết bị có dữ liệu người dùng. Thiết kế đúng là **lưu note vào Room**, saved state chỉ giữ ID/scroll position/query nhỏ, rồi test theo đúng tầng.

## 28. Test `ActivityScenario.recreate()`

`ActivityScenario` trong AndroidX Test cho phép tạo lại Activity và hồi phục trạng thái bằng Bundle. Test này kiểm lifecycle/configuration-change logic, **không giết process**.

### 28.1. Test skeleton có assertion UI

```kotlin
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import androidx.test.espresso.matcher.ViewMatchers.withText
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookActivityRecreationTest {
    @Test
    fun noteRemainsVisibleAfterActivityRecreate() {
        // Điều kiện trước do fixture của app chuẩn bị:
        // user-a đăng nhập, note-a-042 trong DB;
        // app mở đúng màn note detail.
        ActivityScenario.launch(
            MainActivity::class.java
        ).use { scenario ->
            onView(
                withText("Kế hoạch tuần – bản 1")
            ).check(matches(isDisplayed()))

            scenario.recreate()

            onView(
                withText("Kế hoạch tuần – bản 1")
            ).check(matches(isDisplayed()))
        }
    }
}
```

Đây là **test mẫu cần wiring fixture/navigation của app** (type `MainActivity` và màn hình note-a-042 là của ứng dụng), không thể copy như một project độc lập. Nếu Compose dùng semantics merge khác, có thể dùng Compose testing APIs để assert. Không báo PASS nếu app chưa mở đúng note trước `recreate()`.

### 28.2. Nên kiểm thêm

- Không tạo duplicate navigation destination khi Activity mới.
- ViewModel không bắt đầu sync lại bằng một operation ID mới vì `onCreate`.
- Fragment/View binding cũ không bị callback đến muộn giữ lại.
- UI vẫn dùng session/owner chính xác.
- Search query/scroll state theo saved-state policy.

### 28.3. Test này KHÔNG bảo đảm

`Application` được tạo mới, singleton reset, process bị OS kill, Worker resume sau restart, hoặc task tồn tại sau force-stop. Những ranh giới này cần test khác.

## 29. Test Room file-backed qua reopen

Dùng DB trên đĩa để xác minh note, draft, operation đã commit còn sau khi đóng và mở lại **database instance**. In-memory Room database không phù hợp bài này.

### 29.1. Instrumented test Kotlin

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookDiskPersistenceTest {

    @Test
    fun noteDraftOutboxSurviveReopen() = runBlocking {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()
        val name = "restore-test.db"

        context.deleteDatabase(name)

        fun open(): NotebookDb =
            Room.databaseBuilder(
                context, NotebookDb::class.java, name
            ).build()

        try {
            open().use { first ->
                val dao = first.notebookDao()

                dao.upsertNote(
                    NoteRow(
                        accountId = "user-a",
                        noteId = "note-a-042",
                        title = "Kế hoạch tuần – bản 1",
                        body = "Nội dung đã commit",
                        localVersion = 2,
                        ackedLocalVersion = 1,
                        remoteRevision = "R1"
                    )
                )
                dao.upsertDraft(
                    DraftRow(
                        accountId = "user-a",
                        noteId = "note-a-042",
                        draftTitle = "Kế hoạch tuần",
                        draftBody =
                            "Bổ sung lịch hẹn thứ Sáu",
                        editedAtMillis = 1000L
                    )
                )
                dao.upsertOperation(
                    OutboxRow(
                        accountId = "user-a",
                        operationId = "op-a-042-v2",
                        noteId = "note-a-042",
                        localVersion = 2,
                        requestJson =
                            """{"noteId":"note-a-042","version":2}""",
                        createdAtMillis = 1000L
                    )
                )
            }

            // Đã đóng Room instance đầu.
            open().use { restored ->
                val dao = restored.notebookDao()

                val note = dao.getNote(
                    "user-a", "note-a-042"
                )
                assertEquals(2L, note?.localVersion)
                assertEquals("R1", note?.remoteRevision)

                val draft = dao.getDraft(
                    "user-a", "note-a-042"
                )
                assertEquals(
                    "Bổ sung lịch hẹn thứ Sáu",
                    draft?.draftBody
                )

                val op = dao.getOperation(
                    "user-a", "op-a-042-v2"
                )
                assertNotNull(op)
                assertEquals(
                    "op-a-042-v2", op?.operationId
                )

                // Dữ liệu A không lộ cho B ở SQL boundary.
                assertEquals(
                    null,
                    dao.getDraft(
                        "user-b", "note-a-042"
                    )
                )
            }
        } finally {
            context.deleteDatabase(name)
        }
    }
}
```

**Test này chứng minh persistence qua close/reopen DB trong cùng process**, không chứng minh process thật chết. Nếu dự án dùng SQLCipher/backup/migration nhiều phiên bản, cần fixture tương ứng. Tên test database riêng giúp không xóa note của người dùng thật.

### 29.2. Kiểm tra transaction riêng

Các `upsert` ở ví dụ trên được gọi lần lượt để minh họa persistence; để test tính nguyên tử của note+outbox phải dùng `db.withTransaction` và cố ý ném lỗi giữa chúng rồi assert rollback. Một bảng có dữ liệu khi reopen không chứng minh hai bảng được commit nguyên tử.

### 29.3. Nếu DB in-memory

`Room.inMemoryDatabaseBuilder` xóa dữ liệu khi DB đóng là hành vi đúng. Đừng report mất dữ liệu “do process death” nếu test thực ra đang tạo lại in-memory DB mỗi lần.

## 30. Black-box process restart: hành trình người dùng

Một bài test trên AVD/thiết bị được kiểm soát có thể làm theo thứ tự:

1. Cài bản test app có fixture setup rõ; login `user-a`.
2. Seed 500 notes, note `note-a-042` và outbox `op-a-042-v2`.
3. Mở editor, sửa title/body, nhấn **Lưu bản nháp**.
4. Chờ UI báo saved **sau khi Room commit**.
5. Chuyển về list, nhập query `lịch`, cuộn đến note `note-a-120`.
6. Tắt mạng để outbox vẫn pending; ghi PID.
7. Đưa app xuống background, yêu cầu kill bằng ADB hoặc tạo memory pressure test có giới hạn.
8. Xác minh PID cũ không còn, ghi trạng thái process/exit reason nếu có.
9. Mở lại bằng **Recents** nếu task còn và test yêu cầu state restoration.
10. Kiểm note/draft/outbox đã commit, không cần Internet.
11. Kiểm query/scroll theo hợp đồng saved task; nếu task mất, UI state có thể reset nhưng Room data không được mất.
12. Kiểm hiện tại là user A trước khi đọc note A.
13. Cho mạng hoạt động lại, Worker retry cùng operation ID/payload.
14. Nếu dùng backend giả, xác minh ACK và server dedupe.
15. Ghi chính xác điều đã quan sát và test nào chưa chạy.

**Một lần thử này không tự có năm kết quả PASS.** Nên tách oracle:

| Oracle | PASS khi | Không chứng minh |
| --- | --- | --- |
| Durability | Room note/draft/outbox còn nguyên sau reopen. | OS exit vì low-memory. |
| Process restart | PID khác, app tạo container/Activity mới. | Saved task state chắc còn. |
| Task UI restoration | Query/route/scroll đúng trong case task được restore. | Cold launch phải nhớ mọi UI state. |
| Account security | B không đọc/ghi/đồng bộ note A. | Backend auth an toàn nếu chỉ fake DB. |
| Sync recovery | Retry cùng key, ACK đúng revision, Room transaction cập nhật. | WorkManager chạy lập tức mọi OEM. |
| LMK classification | Có bằng chứng OS report đáng tin cậy với thiết bị hỗ trợ. | App có leak gây LMK nếu chưa profile. |

### 30.1. Không pha testcase

P1 restore khi A đăng nhập; P2 logout A/login B; P3 force-stop; P4 xóa data — **từng ca nên reset fixture**. Nếu cố ý mô phỏng chuỗi nhiều bước, mô tả đầy đủ thứ tự, không để account/DB state phụ thuộc test trước một cách ngầm định.

## 31. Khôi phục danh sách lớn mà không đốt hết RAM

Sau process mới, Room Flow có thể phát 500 notes; điều này không đòi Compose render hết 500 row cùng lúc. Các lỗi dễ gặp:

- Load/giải mã 500 bitmap full-res trong `Application.onCreate`.
- Giữ list of bitmaps trong ViewModel/singleton thay vì image cache có budget.
- Gọi `runBlocking` query/sort DB trên main thread để “restore nhanh”.
- Tạo WorkRequest mới cho mọi item trong mỗi lần `onResume`.
- Không dùng Paging khi dataset lớn và UI chỉ cần một trang.
- Recreate navigation destinations do side effect chạy lại.
- Restore scroll index 120 khi sort order đổi, dẫn tới note khác.
- Show stale note A trước khi session mới xác thực.

### 31.1. Hướng phục hồi hợp lý

1. UI vào Loading; không flash dữ liệu account cũ.
2. Auth repository cung cấp session hiện tại.
3. Room query note theo owner, index phù hợp; dùng Paging khi cần.
4. Compose LazyColumn render theo viewport, thumbnail size phù hợp.
5. Khôi phục query/filter/anchor UI nhỏ nếu saved state còn.
6. Lấy noteId qua route, query lại thay vì đọc cached object từ RAM.
7. Enqueue/reconcile outbox qua WorkManager, không block UI.
8. Chỉ báo SavedLocally sau durable commit; Synced sau ACK.
9. Nếu draft thiếu/corrupt, hiển thị trạng thái rõ, không mở nhầm note.

### 31.2. Giữ đúng note khi index cũ đã thay

Nếu note `note-a-120` từ index 120 được update và chuyển lên đầu list, saved scroll index 120 có thể trỏ note khác. Muốn UX ổn định theo item, lưu **anchor ID** và offset nhỏ (nếu chính sách cho phép); sau query tìm index mới, nếu note đã xóa thì fallback hợp lý. Scroll index **không phải identity hoặc authorization**.

## 32. Attachment URI và dữ liệu ngoại vi sau process restart

Nếu ghi chú có file đính kèm từ `content://`, URI và quyền truy cập có lifetime riêng. Sau process death, file vẫn ở provider nhưng grant có thể không còn theo API/type Intent/contract.

### 32.1. Các câu hỏi bắt buộc

- URI lấy từ **Storage Access Framework**, Photo Picker hay FileProvider?
- Nếu `ACTION_OPEN_DOCUMENT` cho phép, đã lưu URI và gọi `takePersistableUriPermission` với flags thích hợp khi cần chưa?
- Nếu là grant tạm, sau cold launch có cần hỏi người dùng chọn lại file không?
- Đã xử lý `SecurityException`/`FileNotFoundException` với UI state thay vì crash chưa?
- Đã decode thumbnail đúng kích thước, tránh bitmap full-resolution trên main chưa?
- Có account security khi user B mở note A chứa attachment không?

Không biến URI thành file path tuyệt đối tự ghép, hoặc tự cho rằng mọi picker đều hỗ trợ persistable permission giống nhau.

### 32.2. Không lấy thumbnail cache làm nguồn dữ liệu

Thumbnail RAM có thể biến mất bất cứ lúc nào; nếu URI/permission hợp lệ có thể tải lại. Nếu dữ liệu gốc không còn, UI cần trạng thái attachment missing/relink phù hợp, không crash vì null bitmap.

## 33. Hiệu năng khôi phục và nhận thức người dùng

Một app có thể giữ đủ note/draft sau process death nhưng mất nhiều giây để load UI vì query main thread, decode ảnh hoặc enqueue quá nhiều jobs. Đây là **restore/startup performance** khác với durability.

| Kịch bản | Metric thích hợp | Không tự chứng minh |
| --- | --- | --- |
| Process cold start | `StartupTimingMetric`, TTID/TTFD theo mục tiêu. | Note/draft đúng. |
| Editor restore | Thời gian từ Activity ready tới Room state Ready. | Server đã ACK. |
| List restore | Time to list ready, frame jank lúc cuộn. | Owner isolation. |
| Room file reopen | Data assertions, schema/migration validation. | Tốc độ trên low-RAM device. |
| OS LMK | Exit reason/PID và trace liên quan. | Root cause leak nếu chưa profile. |
| WorkManager recovery | WorkInfo/outbox/ACK, thời gian đến hoàn thành. | Job chạy tức thì trên mọi OEM. |

### 33.1. Build variant cũng ảnh hưởng

Với metric hiệu năng, đo release-like build và thiết bị vật lý khi khả thi; debug/profiler có overhead. Với correctness, dùng instrumented tests là phù hợp. **Không so một lần chạy debug trên emulator với một số Play vitals rồi kết luận code nhanh/chậm**.

## 34. Chọn đúng tầng kiểm thử

| Bằng chứng | Test | Giới hạn |
| --- | --- | --- |
| UI saved query | Compose `StateRestorationTester` | Không kill process. |
| Activity lifecycle | `ActivityScenario.recreate()` | Không low-memory kill. |
| ViewModel reducer/session policy | JVM unit/coroutine test | Không Room disk. |
| Note/draft/outbox disk | Room file-backed instrumentation | Chưa test task/UI restore. |
| WorkManager constraints/retry | WorkManager test driver | Không bảo đảm OS schedule theo thời gian thật. |
| Process đổi PID | UiAutomator/ADB black-box | Không chứng minh nguyên nhân LMK. |
| OS low-memory exit | Physical low-RAM, exit history/logs | Phụ thuộc OEM và availability. |
| Memory leak | Memory Profiler/heap dump GC roots | Không tự chứng minh sau fix UI đúng. |
| Migrations qua upgrade | `MigrationTestHelper` + data assertions | Không thay test process recreation. |
| Android UX cuối | Device E2E with account, attachment and WorkManager | Một device không đại diện mọi thiết bị. |

### 34.1. API/phiên bản cần nhớ

- **API 30+** có `ApplicationExitInfo` (khả năng báo `REASON_LOW_MEMORY` có thể thiếu).
- **API 34+** không còn gửi các mức `TRIM_MEMORY_RUNNING_*` cũ như trước; không phụ thuộc chúng.
- **Device low-RAM classification** là thuộc tính thiết bị, không đồng nghĩa memory pressure hiện tại.
- **Tablet/foldable/multi-window** có thể recreate UI dù RAM còn đủ; cần test với cùng logic state.
- **Task/saved state** có thể biến mất khi user dismissal/force-stop/reboot; durable data có semantics khác.


## 35. Bảng triệu chứng và hướng chẩn đoán

| Triệu chứng sau khi app được tạo lại | Giả thuyết cần xác minh | Bằng chứng/phép sửa |
| --- | --- | --- |
| Xoay màn hình mất ô tìm kiếm. | Chỉ dùng `remember` hoặc biến local. | Test `rememberSaveable`. |
| Xoay màn hình giữ draft, restart process mất. | Draft chỉ trong ViewModel RAM. | File-backed Room persistence test. |
| Thiếu ký tự vừa gõ. | Debounced autosave chưa commit. | Đo save window và UI Saving/Saved policy. |
| UI báo “đã lưu” nhưng Room không có bản nháp. | Báo success trước transaction commit. | Unit/use case + DB failure injection. |
| Note còn nhưng outbox biến mất. | Outbox chỉ ở memory hoặc xóa sớm. | Room transaction/outbox test. |
| Retry tạo remote note trùng. | Mỗi retry sinh operation ID mới; server thiếu dedupe. | Same key/payload + server physical-write assertions. |
| B thấy body A sau login. | Stale saved state/singleton/Flow. | Account scope + UI security E2E. |
| Mở nhầm note sau restore. | List index cũ thay cho note ID. | Stable key/anchor + reorder test. |
| Mở notification cũ rồi crash. | Note đã xóa hoặc session khác, dùng `!!`. | NotFound/Denied + deep-link E2E. |
| Load mãi sau process restart. | Collector/query không được tạo lại, thiếu Loading→Ready. | Lifecycle + Room Flow integration. |
| Restart lâu trên điện thoại RAM thấp. | Decode ảnh/cache/DB query hoặc sync startup quá lớn. | Trace/Memory Profiler và startup benchmark. |
| Heap tăng mỗi lần mở editor. | Activity/View/listener bị giữ. | Heap dump/path to GC roots. |
| Không thấy `onTrimMemory` trước kill. | Callback không chắc đến/OS version khác. | Bền dữ liệu mà không cần callback. |
| `REASON_SIGNALED`, status SIGKILL. | Chưa chắc là LMK. | Kiểm API support, event context/logs. |
| `pm clear` làm note mất. | Lệnh đã xóa app data. | Không dùng làm process-death test. |
| Activity recreation PASS, P1 FAIL. | Process death khác Activity recreation. | Restart thực, disk/session/DI test. |
| Sau app upgrade thiếu note pending. | Migration hoặc startup xóa dữ liệu. | MigrationTestHelper data assertions. |
| Worker không chạy khi app force-stopped. | OS stopped-state policy. | Test user reentry riêng. |
| Memory class thấp nhưng không có kill. | Classification không phải runtime LMK. | PID + OS reason; không overclaim. |
| File ảnh không mở sau restart. | URI grant/provider state hết hiệu lực. | Permission/relink test. |

### 35.1. Quy trình debug ngắn

1. Có bằng chứng process mới, hay chỉ Activity mới?
2. Đây là saved task restore, force-stop hay fresh launch?
3. Data đã **commit Room** trước khi background chưa?
4. Note/draft/outbox còn trên disk không?
5. Session đã được xác thực lại hay đọc stale owner?
6. Compose/Navigation có khôi phục route ID đúng không?
7. Worker có dùng lại operationId/payload cũ không?
8. Các bitmap, listener, collector có leak không?
9. Có evidence OS báo low-memory kill không?
10. Test nào PASS, FAIL, NOT RUN và tại sao?

## 36. Ma trận 40 tình huống nghiệm thu

Mỗi ca dưới đây là **một fixture độc lập** trừ khi chính dòng mô tả chuỗi nhiều bước. Không để dữ liệu A/B hoặc kết quả kill từ case khác trở thành tiền điều kiện ẩn.

| Mã | Hành động/điều kiện | Kết quả cần thấy | Tầng |
| --- | --- | --- | --- |
| **LM-01** | Compose recompose khi đang nhập query. | Query không tự mất. | Compose UI. |
| **LM-02** | `StateRestorationTester` khôi phục query `lịch`. | Query còn theo saved state. | Compose restoration. |
| **LM-03** | `ActivityScenario.recreate()` ở note A42. | Note đúng, không crash. | Activity. |
| **LM-04** | Xoay màn hình nhưng process còn. | Không báo sai “process death PASS”. | Classification. |
| **LM-05** | Kill app trong nền trên thiết bị test. | PID đổi nếu kill thành công, Room còn. | Process restart. |
| **LM-06** | AVD RAM thấp nhưng OS không kill. | LMK phải NOT RUN/NOT OBSERVED. | Test validity. |
| **LM-07** | ViewModel mới nhận note ID qua route. | Query lại Room, không dùng singleton cũ. | ViewModel. |
| **LM-08** | Force-stop rồi cold launch. | Room còn; saved task UI không bảo đảm. | Lifecycle. |
| **LM-09** | `pm clear` trên dữ liệu test. | DB mất theo thao tác, không là lỗi persistence. | Test validity. |
| **LM-10** | Draft đã commit trước process restart. | Body/title còn chính xác. | Room persistence. |
| **LM-11** | Draft mới chỉ pending autosave. | UI chưa được báo đã lưu; ký tự có thể mất. | Save semantics. |
| **LM-12** | Note commit nhưng chưa tạo outbox. | Test phát hiện thiếu atomic/reconciliation. | Room + sync. |
| **LM-13** | Note v2 + outbox v2 được commit nguyên tử. | Cả hai cùng commit/rollback. | Transaction. |
| **LM-14** | Worker đang gửi thì process bị kill. | Outbox operation giữ nguyên. | WorkManager. |
| **LM-15** | Server commit nhưng ACK mất. | Retry cùng key, không remote duplicate. | HTTP/server. |
| **LM-16** | ACK v2 đến khi local đã v3. | v3 vẫn pending. | Revision guard. |
| **LM-17** | A logout/B login sau restore. | B không xem draft A. | Account isolation. |
| **LM-18** | Worker A chạy khi B active. | Không dùng B token để gửi op A. | Security + worker. |
| **LM-19** | Flow A emit sau khi session chuyển B. | UI không flash body A. | Session Flow. |
| **LM-20** | Deep link tới note đã xóa. | NotFound, không crash. | Navigation. |
| **LM-21** | Note chuyển vị trí trong list. | Restore theo stable ID/anchor nếu policy yêu cầu. | LazyColumn. |
| **LM-22** | 500 rows kèm thumbnails. | Không decode toàn bộ bitmap full-res. | Memory. |
| **LM-23** | Memory cache bị evict. | Thumbnail reload đúng khi nguồn còn quyền. | Cache. |
| **LM-24** | Mở/đóng editor 10 lần. | Không giữ Activity cũ qua GC. | Heap profiling. |
| **LM-25** | Có `onTrimMemory` callback. | Dọn cache, không xóa note/draft/outbox. | Memory hints. |
| **LM-26** | Không có trim callback trước kill. | Đã commit dữ liệu vẫn bền. | Durability. |
| **LM-27** | OS báo `REASON_LOW_MEMORY` trên máy hỗ trợ. | Gắn đúng process/timestamp, không suy thêm leak. | Exit info. |
| **LM-28** | OS báo `REASON_SIGNALED`. | Không tự kết luận LMK. | Exit info. |
| **LM-29** | API 29 không có `ApplicationExitInfo`. | Guard API, không crash. | Compatibility. |
| **LM-30** | API 34+ không gửi running trim levels cũ. | App không dựa chúng để lưu dữ liệu. | Compatibility. |
| **LM-31** | Upgrade Room schema v3→v4. | Note/draft/outbox/owner giữ. | Migration. |
| **LM-32** | Cold launch DB 500 rows. | Loading→Ready, main không bị block. | Recovery UX. |
| **LM-33** | WorkManager reschedule sau restart. | Không hứa job chạy tức thì. | Scheduling. |
| **LM-34** | Mở lại URI attachment sau restart. | Grant hợp lệ hoặc fallback relink. | Content URI. |
| **LM-35** | Tablet đổi kích thước/multi-window. | UI recreate vẫn giữ durable data. | Adaptive. |
| **LM-36** | FontScale lớn trên thiết bị yếu. | UI vẫn đọc/điều khiển được. | Accessibility. |
| **LM-37** | Test chỉ trên emulator. | Report emulator scope, không nói hardware LMK. | QA. |
| **LM-38** | So `memoryClass` giữa hai máy. | Không coi đây là tổng RAM vật lý. | Interpretation. |
| **LM-39** | Performance trace chứa user note body/token. | FAIL privacy; bỏ dữ liệu nhạy cảm. | Security. |
| **LM-40** | Chưa chạy E2E nhưng đã báo PASS. | Đổi NOT RUN với lý do. | Reporting. |

### 36.1. Những ca không thể bỏ qua

**Dữ liệu:** LM-10–16. **Bảo mật:** LM-17–20, LM-39. **Phân loại low-RAM/process:** LM-03–09, LM-25–30, LM-37. **Độ mượt/tài nguyên:** LM-21–24, LM-32, LM-35–36. **Chất lượng chứng cứ:** LM-40.

### 36.2. Không cộng dồn kết quả

`ActivityScenario.recreate()` PASS và Room reopen FAIL vẫn là **durability FAIL**. Process restart PASS mà không có LMK reason vẫn là **LMK NOT RUN**. App không crash nhưng B đọc được note A vẫn là **security FAIL**.

## 37. Bài thực hành: sổ tay sống sót trên máy RAM thấp

### 37.1. Đề bài và fixture

Ứng dụng test dùng `user-a`, `note-a-042`, note đã lưu `Kế hoạch tuần – bản 1`, draft đã commit `Bổ sung lịch hẹn thứ Sáu`, pending operation `op-a-042-v2`, remote revision đã biết `R1`, 500 notes, search query `lịch`, scroll anchor `note-a-120`. Có thể dùng AVD 1 GB RAM hoặc máy RAM thấp thật **khi môi trường hỗ trợ và được phép**. Network offline ở phần đầu.

Tất cả dữ liệu này **là fixture học tập**, không lấy note hoặc credential người dùng thật. Ghi chính xác OS/API, thiết bị, account test, build variant và sự có mặt của server/WorkManager fixture.

### 37.2. Nhiệm vụ T1 — Sửa bản đồ state

1. Chỉ ra nơi lưu của note body, draft, current noteId, search query, scroll, session và outbox.
2. Bỏ lưu dữ liệu lớn trong Bundle hoặc singleton RAM.
3. Có `Saving` và `SavedLocally` sau transaction commit.
4. Lưu note v2 + outbox v2 cùng transaction; giữ operation key.
5. Tạo ViewModel mới truy vấn Room theo session sau restart.
6. Viết unit test NotFound/SignInRequired/AccessDenied và ACK version guard.

**Nghiệm thu T1:** Sau DB reopen, data đã commit đủ; nếu chưa save xong, UI không tuyên bố saved.

### 37.3. Nhiệm vụ T2 — Tách các kiểu khôi phục

1. `StateRestorationTester` cho query `lịch`.
2. `ActivityScenario.recreate()` cho route A42.
3. Room file-backed reopen cho note/draft/outbox.
4. Background kill simulation bằng ADB/UI Automator, ghi PID.
5. Nếu task còn, thử quay qua Recents và kiểm route/search.
6. Force-stop và cold launch **trong testcase riêng**.
7. Nếu OS không kill, báo restart testcase chưa thành công.
8. Không dùng `pm clear` để chứng minh Room persistence.

**Nghiệm thu T2:** Mỗi kết quả có đúng tên phép thử và giới hạn, không gộp Activity recreation thành LMK.

### 37.4. Nhiệm vụ T3 — Bảo mật và sync

1. A có outbox `op-a-042-v2` khi offline.
2. Kill/reopen app, xác minh key/payload chưa đổi.
3. Retry dùng đúng principal/account A.
4. Khi server đã ghi nhưng ACK mất, backend dedupe để không remote duplicate.
5. ACK v2 không đánh dấu v3 đã đồng bộ.
6. A logout/B login, test không lộ nội dung A hoặc gửi A bằng B token.
7. Test deep link cũ và attachment permission khi có.
8. Phân biệt WorkManager scheduler test và server contract test.

**Nghiệm thu T3:** Tính đúng của account/operation/revision có assertion, không chỉ xem app sống.

### 37.5. Nhiệm vụ T4 — Giảm RAM và kiểm OS

1. Đọc `isLowRamDevice`, `memoryClass`, `MemoryInfo`.
2. Ghi baseline Memory Profiler khi app ổn định.
3. Mở/đóng editor 10 lần, kiểm Activity/View references.
4. Thử danh sách 500 notes có thumbnail với cache hợp lý.
5. Bật/quan sát trim callback, nhưng không dùng để lưu note.
6. Kiểm `ApplicationExitInfo` API 30+ khi có.
7. Thử low-RAM AVD và nếu có physical device, ghi cả hai.
8. Phân loại exit là LMK **chỉ khi có bằng chứng đủ**.
9. Đo thời gian phục hồi UI với build gần release.
10. Báo các bước chưa chạy là NOT RUN, không bịa RAM/PSS.

**Nghiệm thu T4:** Bảng số liệu/trace có điều kiện đo, limitation và phân biệt emulator/hardware.

## 38. Phiếu nghiệm thu 18 mục

| Mã | Bằng chứng phải quan sát | Kết quả |
| --- | --- | --- |
| **E01** | Compose query giữ qua emulated saved-state restore. | PASS/FAIL/NOT RUN |
| **E02** | Activity recreate vẫn mở đúng A42. | PASS/FAIL/NOT RUN |
| **E03** | Room note tồn tại sau file DB reopen. | PASS/FAIL/NOT RUN |
| **E04** | Draft đã commit còn đúng body. | PASS/FAIL/NOT RUN |
| **E05** | Outbox giữ key/payload v2. | PASS/FAIL/NOT RUN |
| **E06** | UI chỉ báo SavedLocally sau DB commit. | PASS/FAIL/NOT RUN |
| **E07** | Process restart có PID/exit evidence. | PASS/FAIL/NOT RUN |
| **E08** | UI saved state theo đúng task-restore contract. | PASS/FAIL/NOT RUN |
| **E09** | Account B không xem được note/draft A. | PASS/FAIL/NOT RUN |
| **E10** | Worker retry cùng operation ID. | PASS/FAIL/NOT RUN |
| **E11** | ACK cũ không làm phiên bản mới synced sai. | PASS/FAIL/NOT RUN |
| **E12** | Memory caches được giới hạn/evict phù hợp. | PASS/FAIL/NOT RUN |
| **E13** | Không thấy reference leak của Activity cũ. | PASS/FAIL/NOT RUN |
| **E14** | Exit reason được diễn giải đúng API/device. | PASS/FAIL/NOT RUN |
| **E15** | OS LMK được xác nhận hoặc ghi không quan sát. | PASS/FAIL/NOT RUN |
| **E16** | Room migration giữ dữ liệu qua upgrade. | PASS/FAIL/NOT RUN |
| **E17** | Có low-RAM device/AVD và cấu hình đã ghi. | PASS/FAIL/NOT RUN |
| **E18** | Không log user note body/token. | PASS/FAIL/NOT RUN |

**Cách ghi:** Nếu chỉ có `am kill`/PID mới nhưng không có bằng chứng OS LMK, E07 có thể PASS còn **E15=NOT RUN — LMK_NOT_OBSERVED**. Nếu không có physical low-RAM device, ghi thiếu thiết bị thật; kết quả AVD không biến thành hardware coverage.

## 39. Hướng dẫn tự đối chiếu

### 39.1. T1 — Mô hình lưu dữ liệu

- Note/draft/outbox cần bền: Room transactions.
- Search query, tab, selection: saved state nhỏ.
- NoteId: route/`SavedStateHandle`, đọc note từ Room.
- Session: auth repository, không lấy saved accountId làm quyền.
- Thumbnail cache: có thể bỏ/reload.
- Không báo đã lưu trước commit.
- Debounce autosave có thể mất ký tự chưa commit; UI/UX phải diễn đạt đúng.

### 39.2. T2 — Phân loại lifecycle

- Compose `StateRestorationTester`: chỉ Compose saved-state logic.
- `ActivityScenario.recreate()`: Activity mới với Bundle restore, không kill process.
- File-backed Room reopen: dữ liệu trên disk.
- `am kill`: background kill **nếu thành công**, không mặc định LMK.
- Force-stop/task dismissal: saved instance state không được bảo đảm.
- `pm clear`: xóa app data; không phải process persistence test.

### 39.3. T3 — Công việc nền và quyền

- WorkManager có thể stop/retry; outbox key phải ổn định.
- Server phải idempotent theo operation key để không ghi trùng.
- ACK v2 không xác nhận v3.
- Không dùng token B gửi operation A.
- Flow/Navigation khôi phục sau process mới phải kiểm owner và session.
- File attachment URI cần policy permission lifecycle.

### 39.4. T4 — Bộ nhớ và telemetry

- `isLowRamDevice`: phân loại máy; `memoryClass`: heap class; `MemoryInfo`: snapshot.
- `onTrimMemory` không chắc gọi; cache eviction không thay durable save.
- `ApplicationExitInfo` API 30+ là lịch sử exit và có limitations.
- Một `SIGKILL` chưa chắc là LMK.
- Heap profile cần tìm đường reference tới GC roots, không chỉ xem tổng RAM.
- Benchmark kết quả lab/emulator phải tách performance người dùng thật.
- Không kiểm thử được OS LMK thì ghi NOT RUN, không suy diễn.

## 40. Câu hỏi tự kiểm tra

1. Android kill Activity hay process khi thu hồi RAM?
2. ViewModel còn sau system process death không?
3. `remember` có sống qua Activity recreation không?
4. `rememberSaveable` được khôi phục trong những trường hợp nào?
5. `SavedStateHandle` nên giữ ID hay body vài MB?
6. Room có tồn tại qua cold launch khi app data còn không?
7. `onDestroy()` có chắc chạy trước LMK không?
8. Vì sao không dùng `onTrimMemory` là nơi duy nhất lưu draft?
9. `ActivityScenario.recreate()` có kill process không?
10. “Don't keep activities” kiểm thử điều gì?
11. `am kill` có chứng minh OS thiếu RAM không?
12. Force-stop có đồng nghĩa system process death không?
13. `pm clear` ảnh hưởng tới DB thế nào?
14. Cần bằng chứng gì cho một lần process restart?
15. `isLowRamDevice` có đồng nghĩa đang thiếu RAM không?
16. `memoryClass` có phải total RAM không?
17. `MemoryInfo.availMem` là gì?
18. `ApplicationExitInfo` có từ API nào?
19. `REASON_LOW_MEMORY` luôn được báo trên mọi thiết bị không?
20. `REASON_SIGNALED`/SIGKILL có luôn là LMK không?
21. `getPss()` có là exact memory ngay trước kill không?
22. Draft chỉ có trong ViewModel có bền không?
23. Tại sao UI báo đã lưu phải đợi DB transaction?
24. Autosave debounce có cửa sổ mất dữ liệu nào?
25. Vì sao không ghi đồng bộ mọi phím trên main?
26. Note và outbox nên được ghi cùng nhau như thế nào?
27. Worker retry có sinh operationId mới không?
28. WorkInfo SUCCEEDED có nghĩa đã có server ACK không?
29. Tại sao server cần idempotency cho lost ACK?
30. Saved accountId có là quyền đọc note không?
31. Vì sao UI có thể lộ note A cho B sau restart?
32. Saved list index có thể sai khi nào?
33. `collectAsStateWithLifecycle` có lưu state ra disk không?
34. LazyColumn có phải tạo đủ 500 Bitmap một lúc không?
35. Ảnh ARGB_8888 2.000×2.000 pixel chiếm khoảng bao nhiêu MiB, chưa tính overhead?
36. Vì sao in-memory Room test không đủ?
37. Migration test khác Activity recreation test ở đâu?
38. Khi URI permission bị mất, UI nên làm gì?
39. Nếu PID khác nhưng không có LMK reason, báo cáo thế nào?
40. Chưa test physical low-RAM device có thể nói mọi máy đều PASS không?

### 40.1. Đáp án ngắn

1. Kill process, các Activity trong process cũng mất.
2. Không, instance ViewModel mới.
3. Không, chỉ sống theo composition.
4. Khi saved-state pipeline/task được khôi phục hợp lệ.
5. Note ID nhỏ; body lớn lưu Room.
6. Có, sau commit và nếu không bị xóa dữ liệu.
7. Không.
8. Callback có thể không được gọi.
9. Không; chỉ recreate Activity.
10. Destroy Activities khi không visible, không xác nhận LMK.
11. Không; là yêu cầu kill background process.
12. Không, stopped/task semantics khác.
13. Xóa app data/Room.
14. PID thay đổi cùng dấu vết app start mới.
15. Không; đó là phân loại thiết bị.
16. Không, đó là app heap class.
17. Snapshot available system memory theo OS.
18. API 30.
19. Không, phụ thuộc hỗ trợ thiết bị.
20. Không, signal có nhiều nguyên nhân.
21. Không, lần sampling gần nhất, có thể bằng 0.
22. Không sau process death.
23. Vì chỉ dữ liệu commit mới bảo đảm durable local.
24. Các ký tự sau lần commit gần nhất có thể mất.
25. Gây main blocking/jank/ANR.
26. Trong một Room transaction.
27. Không; reuse key cho cùng operation.
28. Không; code cần đọc/validate và ghi ACK.
29. Để retry không tạo side effects trùng.
30. Không, phải kiểm session đang xác thực.
31. Stale cache/Flow/route thiếu kiểm owner.
32. Khi list reorder/insert/delete.
33. Không; collector mới đọc lại Room.
34. Không; UI lazy + image cache có budget.
35. Khoảng 15,26 MiB chưa tính overhead.
36. Dữ liệu RAM mất khi DB đóng.
37. Schema/data upgrade vs UI lifecycle/Bundle.
38. Missing/relink/permission state thay vì crash.
39. Restart PASS; LMK NOT RUN/UNCONFIRMED.
40. Không, nêu rõ coverage/giới hạn.

## 41. Ghi nhớ và tài liệu tham khảo

- **ViewModel/`remember` không sống qua process death.** Saved state nhỏ có cơ hội khôi phục khi task/owner còn hợp lệ.
- **Room giữ dữ liệu đã commit:** note, draft và outbox pending; không dựa vào RAM singleton/Bundle làm kho bền.
- **Đừng đợi `onDestroy`/`onTrimMemory` để cứu bản nháp.** Chỉ báo SavedLocally khi commit thực sự xong.
- **Kiểm lại session/account khi restore.** Saved note ID không phải quyền truy cập note A.
- **WorkManager có thể retry và chạy lại.** Stable operation ID, outbox và server idempotency ngăn sync trùng.
- **Thiết bị low-RAM khác runtime pressure.** `isLowRamDevice`/`MemoryInfo`/`memoryClass`/exit reason có ý nghĩa khác.
- **Cache có thể dọn, dữ liệu user thì không.** Thumbnails, listener, Flow collectors cần quản lý lifecycle/memory budget.
- **Tách các bài test:** Compose saveable state, Activity recreation, disk reopen, process restart, force-stop và OS LMK.
- **Không đánh đồng ADB kill với LMK.** Xác minh PID, context/exit reason khi có.
- **Tối ưu không được làm sai chức năng.** Owner, offline sync, URI permission, scroll identity và accessibility phải được kiểm tra.
- **Báo cáo theo bằng chứng:** Test chưa chạy là `NOT RUN`, một AVD không đại diện mọi low-RAM phone.

### Tài liệu chính thức

- [Android Developers — Saving UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle).
- [Android Developers — Memory allocation among processes](https://developer.android.com/topic/performance/memory-management).
- [Android Developers — Overview of memory management](https://developer.android.com/topic/performance/memory-overview).
- [Android Developers — Memory analysis](https://developer.android.com/topic/performance/memory).
- [Android Developers — ActivityManager](https://developer.android.com/reference/android/app/ActivityManager).
- [Android Developers — ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo).
- [Android Developers — ComponentCallbacks2](https://developer.android.com/reference/android/content/ComponentCallbacks2).
- [Android Developers — ActivityScenario](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario).
- [Android Developers — Compose StateRestorationTester](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/junit4/StateRestorationTester).
- [Android Developers — Room](https://developer.android.com/training/data-storage/room).
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- [Android Developers — Testing Android apps](https://developer.android.com/training/testing).
- [Android Developers — Benchmark overview](https://developer.android.com/topic/performance/benchmarking/overview).

> **Giới hạn:** Các thiết bị, RAM, note IDs, account, revision và dữ liệu trong bài là fixture sư phạm. Các snippets và lệnh ADB chỉ mô tả cách thực hiện phép thử; **không** có bản APK, thiết bị thật, Android test, Gradle build hoặc OS LMK nào được chạy khi soạn Markdown. Kết luận production cần kết quả đo và khôi phục trên build/thiết bị mục tiêu, đồng thời ghi rõ các phép thử chưa thể thực hiện.
