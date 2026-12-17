# Khôi phục bản nháp đã lưu sau khi mở lại ứng dụng

Người dùng mở một ứng dụng sổ tay Android, nhập tiêu đề **“Kế hoạch cuối tuần”** và vài đoạn nội dung, nhưng chưa nhấn nút **Lưu ghi chú chính thức**. Họ chuyển sang ứng dụng khác; hệ thống có thể hủy tiến trình vì thiếu bộ nhớ, điện thoại khởi động lại hoặc người dùng đóng ứng dụng rồi mở lại. Khi trở về trình chỉnh sửa, họ mong **bản nháp đã được lưu trên thiết bị** còn nguyên, ngay cả khi hoàn toàn không có mạng.

Để thực hiện đúng, ứng dụng phải phân biệt **văn bản đang nằm trong bộ nhớ của UI** với **bản nháp đã được commit vào kho lưu trữ bền vững**. `remember`, `ViewModel` hay một ô `TextField` có thể giữ dữ liệu khi màn hình còn hoạt động, nhưng **không phải bằng chứng rằng dữ liệu đã được ghi xuống thiết bị**. Với ứng dụng ngoại tuyến, Room có thể lưu bản nháp như một thực thể riêng và tải lại bản đã commit khi mở màn hình.

Bài thuộc chương **Sổ tay ngoại tuyến** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức UI bằng **ViewModel và StateFlow**, lưu dữ liệu với **Room**, đồng bộ khi mất mạng và xử lý việc nền qua **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm của bài là **khôi phục bản nháp đã lưu sau khi mở lại ứng dụng**, không phải tái tạo nguyên xi mọi trạng thái tạm trong bộ nhớ.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **bản nháp đang nhập**, **bản nháp đã commit vào Room** và **ghi chú đã lưu chính thức/đã đồng bộ**.
2. Giải thích điều gì được giữ và mất khi **recomposition, xoay màn hình, hệ thống hủy tiến trình, đóng/mở lại ứng dụng hoặc cài lại**.
3. Thiết kế `DraftEntity` và khóa ổn định để nhận diện một bản nháp qua nhiều phiên mở app, có **account scope** nếu app hỗ trợ đăng nhập.
4. Viết DAO Room lưu, đọc và liệt kê các bản nháp của đúng tài khoản.
5. Tải bản nháp đã commit **trước khi cho phép thao tác nhập**, tránh trạng thái UI rỗng vô tình ghi đè dữ liệu cũ.
6. Tự lưu thay đổi theo **debounce** nhưng không hứa những ký tự chưa kịp commit cũng được khôi phục.
7. Có thao tác **lưu ngay rồi mới rời màn hình**, phản hồi lỗi lưu một cách trung thực.
8. Chống ghi đè bản nháp mới bởi một tác vụ lưu **phiên bản cũ** chạy đến muộn.
9. Khôi phục từ màn hình **Danh sách bản nháp** ngay cả khi Navigation back stack cũ không được hệ thống phục hồi.
10. Xử lý việc xuất bản ghi chú, xóa bản nháp, đổi tài khoản, tệp đính kèm, migration và WorkManager mà không làm mất dữ liệu.
11. Viết các ca kiểm thử với Room thật/in-memory, tái tạo Activity và kiểm tra cold start/process death trên thiết bị.
12. Diễn đạt rõ giới hạn phục hồi với người dùng trước khi phát hành.

## 2. Một kịch bản đầy đủ

Ta dùng sổ tay ngoại tuyến với hai loại thao tác:

- **Lưu bản nháp**: lưu nội dung hiện đang soạn vào Room. Chưa nhất thiết tạo bản ghi chính thức hoặc gửi lên server.
- **Lưu ghi chú chính thức**: thực hiện thao tác nghiệp vụ hoàn tất ghi chú, có thể ghi vào bảng `notes` cùng lệnh chờ đồng bộ trong outbox để WorkManager gửi sau.

Dữ kiện minh họa:

| Thời điểm | Sự kiện | Nội dung |
| --- | --- | --- |
| 10:00 | Người dùng mở bản nháp `draft-17` | “Kế hoạch cuối tuần” |
| 10:01 | Nhập thêm “Mua đồ ăn” | UI giữ thay đổi chưa chắc đã ghi DB |
| 10:01 + debounce | Room commit revision 4 | Bản nháp rev 4 có thể khôi phục |
| 10:02 | Gõ tiếp “Đi bộ buổi sáng” | UI revision 5, có thể còn đang chờ lưu |
| 10:02 + rất ngắn | Hệ thống hủy tiến trình trước khi commit rev 5 | Rev 5 **chưa được bảo đảm** |
| 10:10 | Mở app và chọn `draft-17` | Tải rev 4 từ Room, không tự bịa rev 5 |

**Lời hứa chính xác:** “Khôi phục phiên bản bản nháp gần nhất **đã lưu thành công trên thiết bị**.” Không phải “khôi phục chắc chắn mọi ký tự vừa nhập bất kể tiến trình bị dừng vào thời điểm nào”.

### Một nguồn dữ liệu bền vững

```mermaid
flowchart TD
    A["Compose TextField: văn bản đang nhập"] --> B["ViewModel: EditorUiState"]
    B --> C["Debounce hoặc nút Lưu bản nháp"]
    C --> D["Repository ghi Room"]
    D --> E["DraftEntity đã commit"]
    F["Ứng dụng mở lại"] --> G["ViewModel mới"]
    G --> H["Repository đọc DraftEntity"]
    H --> E
    E --> I["Nạp dữ liệu vào UI khi ready"]
    I --> A
```

Hãy phân biệt **hướng ghi** `UI → ViewModel → Room` và **hướng khôi phục** `Room → ViewModel → UI`. Hai hướng phải có quy tắc điều phối để không tạo vòng lặp hoặc ghi đè sai thời điểm.

## 3. Bản nháp đã lưu có nghĩa gì?

Các tầng dữ liệu trong một trình chỉnh sửa:

| Trạng thái | Nơi tồn tại | Có thể khôi phục sau tiến trình mới? | Cần lưu ý |
| --- | --- | --- | --- |
| Ký tự đang nằm trong `TextField` hoặc `remember` | Composition/UI memory | **Không bảo đảm** | Recomposition có thể giữ state, process death thì không |
| State đang ở `ViewModel` | RAM của tiến trình/owner | **Không bảo đảm** | ViewModel thường sống qua đổi cấu hình, không sống qua process death |
| `rememberSaveable`/`SavedStateHandle` | Saved instance state | Có thể qua một số tình huống hệ thống tái tạo, **không phải kho bền vững** | Phải nhỏ, có hạn chế và không bảo đảm sau force-stop/cài lại |
| Bản nháp đã commit trong `Room` | SQLite app-private storage | **Có thể**, khi dữ liệu ứng dụng còn nguyên và DB đọc được | Không tự tồn tại qua uninstall/clear data |
| Ghi chú đã đồng bộ và được server lưu | Máy chủ theo tài khoản | Có thể tải lại sau xác thực theo hợp đồng | Không đồng nghĩa bản nháp chưa publish đã có server copy |
| File xuất thủ công mã hóa | Vị trí người dùng chọn | Có thể nhập lại nếu còn file và khóa | Cần verify, quyền sở hữu, schema và mã hóa đúng |

**Không dùng `rememberSaveable` thay cho Room** để giữ toàn bộ một ghi chú dài. Saved instance state có giới hạn dung lượng và vòng đời; đưa hàng trăm kilobyte văn bản vào Bundle có thể gây lỗi hoặc hành vi bất ổn.

### Phân biệt những sự kiện đóng ứng dụng

- **Recomposition:** Compose gọi lại composable theo thay đổi state; không tạo lại database hay đồng nghĩa mất bản nháp.
- **Thay đổi cấu hình:** Activity có thể được tạo lại; ViewModel được giữ theo owner nếu đúng phạm vi, nhưng đừng dựa vào điều này như cơ chế lưu lâu dài.
- **Hệ thống hủy tiến trình ở nền:** RAM và ViewModel mất; Room đã commit vẫn có thể đọc lại khi tiến trình mới mở.
- **Người dùng vuốt ứng dụng khỏi Recent hoặc force-stop:** không nên hứa lifecycle callback nào cũng được gọi; những bản nháp đã commit trong Room vẫn là nguồn khôi phục sau khi người dùng tự mở app lại, trong điều kiện dữ liệu chưa bị xóa.
- **Khởi động lại điện thoại:** Room app-private vẫn tồn tại thông thường; công việc nền có thể bị trì hoãn đến khi hệ thống cho chạy.
- **Gỡ cài đặt, Clear storage hoặc thiết bị hỏng:** dữ liệu Room không tự còn; muốn phục hồi cần backup/sync/export được thiết kế riêng.

## 4. Những bất biến quan trọng

Khi thiết kế khôi phục bản nháp, cần giữ:

1. **Đọc trước khi sửa:** chưa nạp xong bản nháp thì không được để một ô rỗng vô tình ghi đè row cũ.
2. **Đúng khóa:** mở `draft-17` phải truy vấn đúng draft ID và đúng tài khoản.
3. **Không báo lưu sớm:** UI chỉ nói “Đã lưu bản nháp trên thiết bị” khi Room đã commit tương ứng với phiên bản hiện tại.
4. **Không ghi lùi:** một thao tác lưu snapshot revision 4 đến muộn không được ghi đè revision 5.
5. **Lỗi có thể phục hồi:** lưu lỗi không khiến UI xóa text; cho người dùng thử lại trước khi rời màn hình.
6. **Không trộn tài khoản:** bản nháp của account A không xuất hiện khi đã chuyển sang account B.
7. **Không tự publish:** lưu draft local không tự động đưa bản nháp riêng tư lên server nếu sản phẩm chưa xác định như vậy.
8. **Xóa có chủ đích:** Back, đóng màn hình và hủy bản nháp là các hành động khác nhau.
9. **Không mất việc đã commit:** nếu app bị dừng sau commit, lần mở lại đọc lại row đó.
10. **Khôi phục không nhân bản vô hạn:** cold start và back stack restore không tạo thêm nhiều bản nháp cùng nội dung khi không có ý định tạo mới.

Các bất biến này dẫn dắt thiết kế Room, ViewModel, Navigation và kiểm thử.

## 5. Thiết kế khóa bản nháp ổn định

Mỗi bản nháp cần một **draft ID** ổn định. Khi app hỗ trợ nhiều tài khoản, dùng khóa ghép:

```text
(accountId, draftId)
```

Ví dụ:

```text
(account_A, draft-17) → "Kế hoạch cuối tuần"
(account_B, draft-17) → "Danh sách tài liệu"
```

Hai row khác nhau vì account scope khác nhau.

### Draft ID khác note ID

- `draftId`: định danh một **phiên bản nháp** mà người dùng có thể mở lại.
- `targetNoteId`: tùy chọn; nếu đang sửa một ghi chú đã tồn tại, đây là note đích.
- `noteId` chính thức: định danh thực thể ghi chú trong bảng `notes`.

Một ghi chú có thể có bản nháp sửa đổi chưa publish. Nếu mỗi lần mở editor đều tạo draftId mới mà không lưu/tra lại ID trước đó, danh sách nháp sẽ phình lên và người dùng khó tìm bản soạn dở.

### Khi tạo bản nháp mới

Một quy trình đơn giản:

1. Repository/use case tạo `draftId` bằng UUID ổn định.
2. Đưa draft ID vào Navigation destination, ví dụ `draft/{draftId}`.
3. Nếu muốn một **bản nháp trống cũng xuất hiện trong danh sách**, ghi một row khởi tạo revision 0 vào Room **trước khi điều hướng**.
4. Nếu chỉ lưu khi có nội dung, chấp nhận editor trống chưa chắc có row để khôi phục.
5. Sau đó dùng lại **cùng draftId** cho mọi lần lưu.

Không sinh UUID mới mỗi lần `@Composable` recomposition. Danh tính bản nháp không phải thuộc tính trang trí của UI.

## 6. Model Room cho bản nháp

Ví dụ thực hành dùng một bảng `note_drafts`, tách với `notes` chính thức. Tại sao tách?

- Người dùng có thể chưa muốn xuất bản/sync bản nháp.
- Bản nháp có thể chứa nội dung chưa hoàn chỉnh hoặc validation chưa đạt.
- Có thể mở danh sách các nháp đang viết dở.
- Một draft có thể tham chiếu note gốc và server revision để giải quyết xung đột khi publish.
- Việc xóa bản nháp không đồng nghĩa xóa ghi chú đã lưu.

### Entity

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "draftId"],
    indices = [
        Index(value = ["accountId", "updatedAtEpochMillis"])
    ]
)
data class NoteDraftEntity(
    val accountId: String,
    val draftId: String,
    val targetNoteId: String?,
    val title: String,
    val body: String,
    val editRevision: Long,
    val updatedAtEpochMillis: Long
)
```

| Trường | Ý nghĩa |
| --- | --- |
| `accountId` | Người sở hữu bản nháp theo phạm vi tài khoản cục bộ |
| `draftId` | ID ổn định để mở lại chính bản nháp này |
| `targetNoteId` | ID ghi chú đích khi chỉnh sửa ghi chú có sẵn; `null` khi tạo mới |
| `title` và `body` | Văn bản **đã commit** |
| `editRevision` | Phiên bản chỉnh sửa cục bộ tăng sau mỗi thay đổi |
| `updatedAtEpochMillis` | Thời điểm của snapshot gần nhất được ghi để sắp xếp danh sách |

### Tại sao có revision?

Timestamp từ đồng hồ thiết bị không bảo đảm luôn tăng: đồng hồ có thể đổi, hai lần sửa có thể cùng mili giây. `editRevision` là số thứ tự do editor tăng theo mỗi thay đổi, giúp phát hiện **snapshot cũ đến muộn**.

Tuy nhiên, trong mẫu đơn giản, revision được sinh từ một editor đang hoạt động. Nếu app có **nhiều editor cùng sửa một draft** (đa cửa sổ, hai ViewModel, background writer), phải thiết kế thêm đồng bộ phiên bản và conflict handling; revision local một nguồn không tự trở thành global version.

## 7. DAO truy vấn đúng bản nháp và danh sách đã lưu

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDraftDao {

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
          AND draftId = :draftId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        draftId: String
    ): NoteDraftEntity?

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
        ORDER BY updatedAtEpochMillis DESC, draftId ASC
        """
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NoteDraftEntity>>

    @Upsert
    suspend fun upsert(
        entity: NoteDraftEntity
    )

    @Query(
        """
        DELETE FROM note_drafts
        WHERE accountId = :accountId
          AND draftId = :draftId
          AND editRevision = :revision
        """
    )
    suspend fun deleteIfRevisionMatches(
        accountId: String,
        draftId: String,
        revision: Long
    ): Int
}
```

**Lưu ý:** `find(...)` là một truy vấn một lần, phù hợp để nạp snapshot ban đầu. `observeForAccount(...)` phát danh sách nháp khi Room có thay đổi, phù hợp màn hình **“Bản nháp của tôi”**. Không dùng query chỉ theo `draftId` trong ứng dụng đa tài khoản.

### Vì sao xóa có điều kiện revision?

Giả sử người dùng vừa nhấn **Lưu ghi chú chính thức** khi draft ở revision 8, nhưng một editor khác đã tạo revision 9. Nếu code xóa draft chỉ theo ID, có thể xóa revision 9 chưa được publish. Câu `DELETE ... AND editRevision = :revision` tránh xóa vô điều kiện một bản mới hơn.

Điều kiện revision **không tự giải quyết mọi thao tác cạnh tranh**; nó chỉ giúp phát hiện rằng snapshot lúc xác nhận và row hiện tại không còn khớp.

## 8. Khai báo RoomDatabase

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteDraftEntity::class],
    version = 1,
    exportSchema = true
)
abstract class DraftsDatabase : RoomDatabase() {
    abstract fun noteDraftDao(): NoteDraftDao
}
```

Đây là **database độc lập cho ví dụ học tập**, không có nghĩa app sản xuất phải tạo database mới. Nếu ứng dụng đã có `NotesDatabase`, thường nên **bổ sung `NoteDraftEntity` và DAO vào database hiện có**, tăng database version và viết migration để giữ nguyên ghi chú cũ.

### Tạo một instance database

```kotlin
import androidx.room.Room

val draftsDb = Room.databaseBuilder(
    applicationContext,
    DraftsDatabase::class.java,
    "drafts.db"
).build()
```

Trong ứng dụng thật, tạo/sở hữu DB ở phạm vi app thông qua dependency injection hoặc singleton phù hợp. **Không** tạo database trong thân composable, mỗi lần điều hướng hoặc mỗi lần bấm lưu.

### Phạm vi transaction

Nếu thao tác chỉ cập nhật một row `note_drafts`, `@Upsert` tự thực hiện thao tác ghi theo hợp đồng DAO của Room. Nếu publish đồng thời ghi `notes`, `outbox_commands` và xóa `note_drafts`, hãy đặt **các thay đổi cần nguyên tử trong cùng một Room database** và dùng `withTransaction`. Hai database khác nhau không tự có một transaction chung.

## 9. Snapshot: lưu đúng nội dung tại thời điểm nào?

Tách snapshot cần lưu khỏi mutable UI state:

```kotlin
data class DraftSnapshot(
    val accountId: String,
    val draftId: String,
    val targetNoteId: String?,
    val title: String,
    val body: String,
    val editRevision: Long,
    val updatedAtEpochMillis: Long
)
```

Một snapshot là một **giá trị bất biến** đại diện phiên bản người dùng đã nhập tại một thời điểm. Khi gọi save, hãy chụp cả `title`, `body` và `editRevision` cùng nhau.

### Ví dụ thay đổi liên tục

```text
t0: UI rev 4, title = "Kế hoạch"
t1: Lên lịch ghi rev 4 (debounce)
t2: UI rev 5, title = "Kế hoạch cuối tuần"
t3: Lên lịch ghi rev 5
t4: Ghi rev 5 hoàn tất
t5: Tác vụ rev 4 đến muộn
```

Nếu repository chỉ gọi `@Upsert` mà không so phiên bản, tác vụ cũ có thể khiến Room kết thúc ở rev 4 và mất nội dung mới. Đây là lỗi **ghi lùi phiên bản**, khác với lỗi “không lưu kịp”.

Cách tốt: **so revision ngay trong transaction** để quyết định có được ghi snapshot đó không.

## 10. Repository chống ghi đè phiên bản cũ

Dưới đây là một mẫu đơn giản, rõ hành vi với một nguồn editor chính. Nó dùng `withTransaction` để kiểm tra row hiện tại và upsert một cách nguyên tử.

### Kết quả lưu

```kotlin
sealed interface PersistDraftResult {
    data object Written : PersistDraftResult
    data object AlreadyPresent : PersistDraftResult
    data object RejectedStale : PersistDraftResult
    data object RevisionConflict : PersistDraftResult
}
```

- `Written`: snapshot mới đã được commit vào Room.
- `AlreadyPresent`: cùng revision **và cùng nội dung**, nên không cần ghi lại.
- `RejectedStale`: DB đã có revision mới hơn, không ghi đè.
- `RevisionConflict`: cùng revision nhưng nội dung khác; có thể có hai writer cạnh tranh hoặc bug phát hành revision.

### Repository

```kotlin
import androidx.room.withTransaction

class DraftRepository(
    private val db: DraftsDatabase
) {
    private val dao = db.noteDraftDao()

    suspend fun load(
        accountId: String,
        draftId: String
    ): NoteDraftEntity? =
        dao.find(accountId, draftId)

    fun observeDrafts(
        accountId: String
    ): Flow<List<NoteDraftEntity>> =
        dao.observeForAccount(accountId)

    suspend fun persist(
        snapshot: DraftSnapshot
    ): PersistDraftResult = db.withTransaction {
        require(snapshot.accountId.isNotBlank())
        require(snapshot.draftId.isNotBlank())
        require(snapshot.editRevision >= 0L)

        val old = dao.find(
            snapshot.accountId,
            snapshot.draftId
        )

        when {
            old != null &&
                old.editRevision > snapshot.editRevision ->
                PersistDraftResult.RejectedStale

            old != null &&
                old.editRevision == snapshot.editRevision &&
                old.title == snapshot.title &&
                old.body == snapshot.body &&
                old.targetNoteId == snapshot.targetNoteId ->
                PersistDraftResult.AlreadyPresent

            old != null &&
                old.editRevision == snapshot.editRevision ->
                PersistDraftResult.RevisionConflict

            else -> {
                dao.upsert(
                    NoteDraftEntity(
                        accountId = snapshot.accountId,
                        draftId = snapshot.draftId,
                        targetNoteId = snapshot.targetNoteId,
                        title = snapshot.title,
                        body = snapshot.body,
                        editRevision = snapshot.editRevision,
                        updatedAtEpochMillis =
                            snapshot.updatedAtEpochMillis
                    )
                )
                PersistDraftResult.Written
            }
        }
    }
}
```

Các import `Flow`, Room Entity/DAO và các kiểu cùng package phải được thêm theo dự án. `data object` cần phiên bản Kotlin hỗ trợ; với Kotlin cũ hơn, dùng `object`.

### Chính xác transaction đang bảo vệ gì?

Trong một `db.withTransaction`:

1. Đọc revision hiện tại của một draft.
2. So revision và nội dung.
3. Chỉ ghi khi snapshot có revision lớn hơn hoặc draft chưa tồn tại.
4. Commit một row nguyên vẹn nếu hợp lệ; trả kết quả sau khi thao tác hoàn tất.

Nếu hai coroutine ghi trên cùng database, câu kiểm tra và cập nhật nằm trong cùng transaction, giảm khả năng interleave gây lost update. Nếu có nhiều process/database writer hoặc cần versioning toàn cục, cần cấu hình/mô hình bổ sung; không dựa vào ví dụ như một cơ chế đồng bộ đa thiết bị.

### Vì sao `AlreadyPresent` là kết quả thành công?

Autosave có thể đã commit revision 7, rồi người dùng nhấn “Lưu bản nháp” để thoát. Save lần thứ hai thấy **revision 7 cùng nội dung**. Không cần ghi lại; editor vẫn có thể xem đây là bản đã lưu.

Ngược lại, nếu revision 7 trong DB có **nội dung khác**, không được nói “Đã lưu” chỉ vì số revision bằng nhau.

### Không xử lý lỗi bằng cách nuốt trong transaction

Nếu SQLite ném exception do đầy bộ nhớ, schema lỗi hoặc I/O, đừng catch rồi trả `Written`. Exception phải đi ra caller để UI biết **đã lưu thất bại**, cho phép giữ nội dung trong RAM và thử lại khi có thể.

## 11. Trạng thái màn hình: LOADING khác SAVED

Trước khi nạp bản nháp, ViewModel không biết bản nháp có tiêu đề rỗng hay không. Nếu Compose render một form trống và cho sửa ngay, người dùng có thể gõ trước khi Room load xong, rồi kết quả load đến muộn **ghi đè những ký tự vừa nhập**.

Dùng trạng thái rõ ràng:

```kotlin
enum class EditorPhase {
    LOADING,
    READY,
    LOAD_FAILED
}

enum class DraftSaveState {
    SAVED,
    UNSAVED,
    SAVING,
    FAILED
}

data class DraftEditorUiState(
    val phase: EditorPhase = EditorPhase.LOADING,
    val title: String = "",
    val body: String = "",
    val targetNoteId: String? = null,
    val editRevision: Long = 0L,
    val persistedRevision: Long = 0L,
    val saveState: DraftSaveState =
        DraftSaveState.SAVED,
    val errorMessage: String? = null,
    val leaving: Boolean = false
) {
    val hasUnpersistedChanges: Boolean
        get() = editRevision > persistedRevision
}
```

### Đọc ba trạng thái lưu

- `UNSAVED`: màn hình đã thay đổi nhưng bản snapshot hiện tại chưa được xác nhận commit.
- `SAVING`: đang thực hiện write cụ thể cần người dùng biết, ví dụ lưu trước khi thoát.
- `SAVED`: revision hiện tại đã có trong Room và nội dung khớp.
- `FAILED`: một thao tác lưu xảy ra lỗi; **không được** tự điều hướng và làm như đã lưu xong.

`EditorPhase.LOADING` không phải `UNSAVED`. Ở pha này, **không cho phép ghi** vì chưa biết baseline. Với load lỗi, hiển thị “Thử tải lại” hoặc thông tin sửa lỗi, không hiển thị một form rỗng như thể database không có nội dung.

## 12. Nạp bản nháp trong ViewModel trước khi cho nhập

Một ViewModel nhận `draftId` qua `SavedStateHandle`/Navigation và lấy account ID từ nguồn phiên được ứng dụng kiểm soát.

### Định danh editor

```kotlin
interface ActiveAccountProvider {
    fun requireAccountId(): String
}

class DraftEditorViewModel(
    private val repository: DraftRepository,
    private val accountProvider: ActiveAccountProvider,
    savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val draftId: String =
        checkNotNull(savedStateHandle["draftId"])

    private val accountId: String =
        accountProvider.requireAccountId()

    // Những hàm còn lại được trình bày ở mục kế tiếp.
}
```

Đây là **khung class** để nêu cách lấy identity. Mã hoàn chỉnh ở mục 13 sẽ triển khai lại class với các trường còn thiếu; không dán cả hai định nghĩa `DraftEditorViewModel` vào cùng package.

**Không tin rằng một draft ID trong deep link cấp quyền đọc dữ liệu của người khác.** Repository/DAO phải scope theo account; server nếu có cũng cần kiểm tra quyền.

### Quy trình mở editor

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as DraftEditorViewModel
    participant DB as Room
    UI->>VM: Mở route draft-17
    VM->>UI: phase = LOADING
    VM->>DB: find(accountId, draftId)
    DB-->>VM: NoteDraftEntity rev 4 hoặc null
    VM->>UI: phase = READY, title/body/revision
    UI->>UI: Hiển thị TextField và cho nhập
```

Nếu DB trả `null`, đây có thể là bản nháp mới hợp lệ. Chỉ khi **truy vấn đã hoàn tất thành công** mới được quyết định trạng thái rỗng là trạng thái khởi tạo, thay vì “đang tải”.

## 13. ViewModel: nạp, chỉnh sửa, debounce và lưu khi thoát

Ví dụ sau thể hiện các phần quan trọng trong một class để người học thấy cách chúng phối hợp. Nó giả định chỉ có **một editor writer đang hoạt động cho mỗi draft**; ứng dụng nhiều cửa sổ phải bổ sung chính sách conflict.

### Code ViewModel

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class DraftEditorViewModel(
    private val repository: DraftRepository,
    private val accountProvider: ActiveAccountProvider,
    savedStateHandle: SavedStateHandle
) : ViewModel() {

    private val draftId: String =
        checkNotNull(savedStateHandle["draftId"])

    // Chụp danh tính cho editor này.
    // Khi đổi tài khoản, host phải đóng editor cũ.
    private val accountId: String =
        accountProvider.requireAccountId()

    private val _uiState =
        MutableStateFlow(DraftEditorUiState())
    val uiState: StateFlow<DraftEditorUiState> =
        _uiState.asStateFlow()

    private var debounceJob: Job? = null

    init {
        viewModelScope.launch {
            loadInitial()
        }
    }

    private suspend fun loadInitial() {
        try {
            val stored = repository.load(
                accountId = accountId,
                draftId = draftId
            )

            _uiState.update {
                it.copy(
                    phase = EditorPhase.READY,
                    title = stored?.title.orEmpty(),
                    body = stored?.body.orEmpty(),
                    targetNoteId = stored?.targetNoteId,
                    editRevision = stored?.editRevision ?: 0L,
                    persistedRevision =
                        stored?.editRevision ?: 0L,
                    saveState = DraftSaveState.SAVED,
                    errorMessage = null
                )
            }
        } catch (error: CancellationException) {
            throw error
        } catch (error: Exception) {
            _uiState.update {
                it.copy(
                    phase = EditorPhase.LOAD_FAILED,
                    errorMessage =
                        "Không đọc được bản nháp đã lưu."
                )
            }
        }
    }

    fun retryLoad() {
        if (_uiState.value.phase !=
            EditorPhase.LOAD_FAILED
        ) return

        _uiState.update {
            it.copy(
                phase = EditorPhase.LOADING,
                errorMessage = null
            )
        }
        viewModelScope.launch {
            loadInitial()
        }
    }

    fun onTitleChanged(value: String) {
        val current = _uiState.value
        edit(title = value, body = current.body)
    }

    fun onBodyChanged(value: String) {
        val current = _uiState.value
        edit(title = current.title, body = value)
    }

    private fun edit(title: String, body: String) {
        val current = _uiState.value
        if (current.phase != EditorPhase.READY ||
            current.leaving
        ) return

        if (current.title == title &&
            current.body == body
        ) return

        val changed = current.copy(
            title = title,
            body = body,
            editRevision = current.editRevision + 1,
            saveState = DraftSaveState.UNSAVED,
            errorMessage = null
        )
        _uiState.value = changed

        // Hủy lượt debounce cũ.
        // Chỉ phiên bản mới nhất cần được gửi đi.
        debounceJob?.cancel()

        val snapshot = toSnapshot(changed)
        debounceJob = viewModelScope.launch {
            delay(800L)
            persistSnapshot(snapshot)
        }
    }

    private fun toSnapshot(
        state: DraftEditorUiState
    ): DraftSnapshot =
        DraftSnapshot(
            accountId = accountId,
            draftId = draftId,
            targetNoteId = state.targetNoteId,
            title = state.title,
            body = state.body,
            editRevision = state.editRevision,
            updatedAtEpochMillis =
                System.currentTimeMillis()
        )

    private suspend fun persistSnapshot(
        snapshot: DraftSnapshot
    ): Boolean {
        return try {
            when (repository.persist(snapshot)) {
                PersistDraftResult.Written,
                PersistDraftResult.AlreadyPresent -> {
                    _uiState.update { current ->
                        val persisted = maxOf(
                            current.persistedRevision,
                            snapshot.editRevision
                        )
                        current.copy(
                            persistedRevision = persisted,
                            saveState =
                                if (current.editRevision ==
                                    persisted
                                ) DraftSaveState.SAVED
                                else DraftSaveState.UNSAVED,
                            errorMessage = null
                        )
                    }
                    true
                }

                PersistDraftResult.RejectedStale,
                PersistDraftResult.RevisionConflict -> {
                    _uiState.update { current ->
                        current.copy(
                            saveState = DraftSaveState.FAILED,
                            errorMessage =
                                "Bản nháp đã được sửa ở phiên khác."
                        )
                    }
                    false
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            _uiState.update { current ->
                current.copy(
                    saveState = DraftSaveState.FAILED,
                    errorMessage =
                        "Không lưu được bản nháp trên thiết bị."
                )
            }
            false
        }
    }

    fun saveBeforeLeaving(
        onCommitted: () -> Unit
    ) {
        val current = _uiState.value
        if (current.phase != EditorPhase.READY ||
            current.leaving
        ) return

        _uiState.update {
            it.copy(
                leaving = true,
                saveState = DraftSaveState.SAVING
            )
        }

        val snapshot = toSnapshot(current)

        viewModelScope.launch {
            // Đợi lượt trước dừng để tránh xử lý đồng thời
            // từ chính ViewModel này.
            debounceJob?.cancelAndJoin()

            val success = persistSnapshot(snapshot)
            if (success) {
                onCommitted()
            } else {
                _uiState.update {
                    it.copy(leaving = false)
                }
            }
        }
    }
}
```

### Đoạn nào thực sự tạo cơ chế khôi phục?

- `loadInitial()` đọc `repository.load(accountId, draftId)` từ Room khi ViewModel mới được tạo.
- `phase = LOADING` giữ editor chưa sẵn sàng cho đến khi truy vấn hoàn thành.
- `editRevision` khởi đầu từ revision **đã lưu**, không luôn reset 0.
- `edit(...)` tăng revision của snapshot mới.
- `debounceJob` trì hoãn autosave để không ghi DB liên tục mỗi ký tự.
- `persistSnapshot` chỉ chuyển trạng thái `SAVED` khi repository trả `Written` hoặc `AlreadyPresent`.
- `saveBeforeLeaving` hủy chờ debounce và thực hiện lưu ngay trước khi cho màn hình rời đi.

### Giới hạn của ví dụ cần biết

Đây là một ViewModel **mẫu học tập**, không phải giải pháp xử lý mọi cạnh tranh production:

- `accountId` được chụp lúc tạo ViewModel. Khi logout/login, host phải hủy editor cũ và không cho worker/editor dùng phiên đã hết quyền.
- Callback `onCommitted` là ví dụ cho điều hướng sau khi lưu; ứng dụng lớn có thể phát một **one-shot navigation effect** từ tầng UI thay vì giữ lambda do Activity/NavController cung cấp trong một coroutine dài.
- Với form nặng, cần giữ selection/IME composition bằng state phù hợp và giảm số lần rerender không cần thiết.
- Khi một autosave đã bắt đầu, `cancel()` chỉ yêu cầu hủy; nếu transaction đã commit trước lúc bị hủy, row có thể đã lưu nhưng UI chưa kịp nhận tín hiệu. **Lần mở lại Room vẫn là căn cứ**.
- Trong ứng dụng đa cửa sổ, hai editor cùng `draftId` có thể sinh revision giống nhau; phải giới hạn một editor writer hoặc thiết kế conflict/version toàn cục.

## 14. Debounce làm gì, và không làm gì?

Khi người dùng gõ liên tục:

```text
0ms    nhập K
120ms  nhập Kế
260ms  nhập Kế hoạch
...
800ms  không có thay đổi mới
       → ghi snapshot gần nhất vào Room
```

Nếu mỗi ký tự đều gọi `@Upsert`, ứng dụng có thể gây nhiều I/O, phát nhiều Flow emission và tốn pin, đặc biệt với ghi chú dài. **Debounce** gom những thao tác diễn ra gần nhau thành một lượt lưu.

### Nhưng debounce có “khoảng mất dữ liệu” không?

Có:

```text
t0: Nhập thêm "đi bộ"
t1: Debounce đang đếm 800ms
t2: Hệ thống hủy tiến trình trước thời điểm ghi
t3: Mở lại → Room chỉ có bản commit cũ
```

Đây là hành vi **đúng với cam kết “khôi phục bản nháp đã lưu”**, dù không khớp kỳ vọng “khôi phục mọi ký tự đang gõ”. Để giảm rủi ro:

1. Chọn debounce đủ ngắn theo UX/hiệu năng đã đo.
2. Cung cấp **nút Lưu bản nháp** hoặc thao tác lưu ngay.
3. Khi người dùng chủ động Back/đóng editor, **flush và đợi commit** trước khi điều hướng.
4. Có thể yêu cầu lưu khi app ra nền, nhưng không coi lifecycle callback là bảo đảm tuyệt đối.
5. Hiển thị trạng thái “Chưa lưu”/“Đang lưu”/“Đã lưu” chính xác.
6. Với nội dung đặc biệt quan trọng, cân nhắc phương án lưu từng thay đổi hoặc journal có bảo đảm cao hơn, kèm đánh giá hiệu năng.

### Không dùng WorkManager cho từng ký tự

WorkManager dành cho **công việc nền có yêu cầu bền vững và điều kiện chạy**, chẳng hạn đồng bộ outbox. Không tạo `OneTimeWorkRequest` cho từng lần nhấn phím để lưu bản nháp cục bộ. Room với coroutine/transaction đáp ứng công việc local write nhanh hơn và tránh hàng nghìn work request.

## 15. Lưu ngay khi người dùng chủ động rời màn hình

Các thao tác Back có thể xảy ra khi bản nháp chưa commit. Không gọi:

```kotlin
navController.popBackStack()
viewModel.saveDraft()
```

rồi giả định `saveDraft()` chắc chắn hoàn thành, bởi ViewModel có thể bị clear khi destination bị pop; coroutine `viewModelScope` có thể bị hủy.

### Thứ tự đúng

```mermaid
flowchart TD
    A["Người dùng chọn Thoát editor"] --> B{"Có thay đổi chưa được commit?"}
    B -- "Không" --> C["Điều hướng ra"]
    B -- "Có" --> D["Hiển thị lựa chọn lưu/ở lại"]
    D --> E["Người dùng chọn Lưu bản nháp và thoát"]
    E --> F["ViewModel flush snapshot"]
    F --> G{"Room commit thành công?"}
    G -- "Có" --> C
    G -- "Không" --> H["Ở lại, giữ text và báo lỗi"]
```

Trong ViewModel mẫu, `saveBeforeLeaving(onCommitted)` chỉ gọi callback sau khi `repository.persist(...)` xác nhận snapshot; nếu lỗi, màn hình giữ nguyên văn bản để người dùng thử lại.

### Còn nút “Bỏ thay đổi” thì sao?

Cần phân biệt:

- **Bỏ thay đổi chưa lưu của phiên hiện tại:** có thể rời màn hình và khi mở lại nhận **bản nháp đã commit trước đó**.
- **Xóa bản nháp đã lưu:** thực hiện thao tác xóa row draft có chủ đích trong Room, không chỉ đóng editor.
- **Xóa ghi chú chính thức:** là nghiệp vụ khác, có thể cần tombstone và outbox DELETE khi offline.

Không đặt một nút “Hủy” rồi vừa pop màn hình vừa xóa toàn bộ draft mà không giải thích. Điều đó làm người dùng tưởng mình chỉ hủy lần chỉnh sửa hiện tại.

## 16. Màn hình Compose khôi phục bản nháp

Màn hình đọc `uiState` theo lifecycle và chỉ hiển thị form khi `phase == READY`.

```kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DraftEditorRoute(
    viewModel: DraftEditorViewModel,
    navigateUp: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var confirmLeave by rememberSaveable {
        mutableStateOf(false)
    }

    BackHandler(enabled = true) {
        if (state.leaving) return@BackHandler

        if (state.phase == EditorPhase.READY &&
            state.hasUnpersistedChanges
        ) {
            confirmLeave = true
        } else {
            navigateUp()
        }
    }

    when (state.phase) {
        EditorPhase.LOADING -> {
            CircularProgressIndicator()
        }

        EditorPhase.LOAD_FAILED -> {
            Column(Modifier.padding(16.dp)) {
                Text("Không mở được bản nháp đã lưu.")
                Button(onClick = viewModel::retryLoad) {
                    Text("Thử tải lại")
                }
            }
        }

        EditorPhase.READY -> {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(16.dp)
            ) {
                OutlinedTextField(
                    value = state.title,
                    onValueChange = viewModel::onTitleChanged,
                    enabled = !state.leaving,
                    label = { Text("Tiêu đề") }
                )

                OutlinedTextField(
                    value = state.body,
                    onValueChange = viewModel::onBodyChanged,
                    enabled = !state.leaving,
                    label = { Text("Nội dung") },
                    modifier = Modifier.weight(1f)
                )

                Text(
                    when (state.saveState) {
                        DraftSaveState.SAVED ->
                            "Đã lưu bản nháp trên thiết bị"

                        DraftSaveState.UNSAVED ->
                            "Có thay đổi chưa lưu"

                        DraftSaveState.SAVING ->
                            "Đang lưu bản nháp"

                        DraftSaveState.FAILED ->
                            state.errorMessage
                                ?: "Không lưu được bản nháp"
                    }
                )

                Button(
                    onClick = {
                        viewModel.saveBeforeLeaving(navigateUp)
                    },
                    enabled = !state.leaving
                ) {
                    Text("Lưu bản nháp và thoát")
                }
            }
        }
    }

    if (confirmLeave) {
        AlertDialog(
            onDismissRequest = { confirmLeave = false },
            title = { Text("Bản nháp chưa được lưu") },
            text = {
                Text(
                    "Lưu thay đổi hiện tại vào thiết bị " +
                    "trước khi rời màn hình?"
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmLeave = false
                        viewModel.saveBeforeLeaving(navigateUp)
                    }
                ) {
                    Text("Lưu và thoát")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { confirmLeave = false }
                ) {
                    Text("Tiếp tục chỉnh sửa")
                }
            }
        )
    }
}
```

### Điểm cần chú ý trong ví dụ UI

- `collectAsStateWithLifecycle()` quan sát `StateFlow` theo lifecycle màn hình.
- `EditorPhase.LOADING` **không cho nhập liệu** trước khi load Room xong.
- `OutlinedTextField` nhận `value` từ ViewModel; không tự ghi Room trong thân composable.
- `BackHandler` kiểm soát trường hợp thay đổi chưa commit.
- Khi chọn **Lưu và thoát**, `navigateUp()` chỉ được gọi sau khi ghi Room được xác nhận.
- `state.leaving` chặn thao tác Back/nhập liệu khi đang flush.
- `rememberSaveable` chỉ lưu trạng thái nhỏ của dialog; nội dung bản nháp bền vững nằm ở Room.

### Giới hạn UX của mẫu

Ví dụ ưu tiên logic phục hồi, chưa thêm `Scaffold`, `WindowInsets`/`imePadding()`, kiểm soát chiều cao bàn phím, nút lưu khi đang tải, hỗ trợ accessibility đầy đủ và tài nguyên `strings.xml`. Khi phát hành, cần xử lý các phần đó phù hợp với màn hình và dải Android hỗ trợ.

**Một điều phải tinh chỉnh:** ví dụ cho phép rời editor khi `editRevision == persistedRevision`. Nếu không có thao tác sửa, draft có thể chưa có row trong DB; đây là trạng thái hợp lệ cho một draft trống. Nếu sản phẩm muốn phục hồi **cả draft trống**, hãy tạo row khởi tạo trước khi mở editor (mục 5).

## 17. Mở lại ứng dụng: không chỉ dựa vào Navigation back stack

Sau khi hệ thống hủy tiến trình, Android có thể phục hồi một số state của Activity/Navigation trong điều kiện phù hợp. Nhưng điều đó **không bảo đảm mọi lần cold start, force-stop hoặc bấm icon app** đều mở đúng editor đang soạn trước đó.

Vì thế, app nên có **danh sách bản nháp đã lưu** như một điểm phục hồi độc lập.

### Danh sách bản nháp từ Room

```kotlin
class DraftListViewModel(
    repository: DraftRepository,
    accountId: String
) : ViewModel() {

    val drafts: StateFlow<List<NoteDraftEntity>> =
        repository.observeDrafts(accountId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    5_000L
                ),
                initialValue = emptyList()
            )
}
```

Cần các import `ViewModel`, `viewModelScope`, `Flow`, `StateFlow`, `stateIn`, `SharingStarted`. `accountId` phải đến từ identity/session đáng tin và ViewModel list cần được tạo lại/đổi scope khi người dùng chuyển tài khoản.

### Hiển thị danh sách bằng Compose

```kotlin
@Composable
fun DraftListScreen(
    drafts: List<NoteDraftEntity>,
    onOpenDraft: (String) -> Unit
) {
    LazyColumn {
        items(
            items = drafts,
            key = { draft ->
                "${draft.accountId}:${draft.draftId}"
            }
        ) { draft ->
            ListItem(
                headlineContent = {
                    Text(
                        draft.title.ifBlank {
                            "Bản nháp chưa đặt tiêu đề"
                        }
                    )
                },
                supportingContent = {
                    Text(
                        draft.body.take(80)
                    )
                },
                modifier = Modifier.clickable {
                    onOpenDraft(draft.draftId)
                }
            )
        }
    }
}
```

Cần import Compose Foundation `LazyColumn`, `items`, `clickable` và Material3 `ListItem/Text`. Với key cho LazyColumn, **chuỗi ghép bằng dấu ":" chỉ là ví dụ đơn giản**; nếu ID có thể chứa dấu phân tách, nên dùng khóa ổn định không nhập nhằng như một ID duy nhất được chuẩn hóa hoặc cấu trúc được mã hóa an toàn. Vì danh sách đã lọc theo account, đôi khi `draftId` đủ làm key trong một account nếu bảo đảm duy nhất.

### Khi người dùng mở lại

1. App xác định account đã đăng nhập.
2. Màn hình danh sách quan sát `observeForAccount(accountId)`.
3. Người dùng thấy những draft đã **thực sự được commit**.
4. Chọn một draft → Navigation truyền `draftId`.
5. Editor mới đọc `find(accountId, draftId)` rồi mới cho nhập.

Không cần giữ nguyên instance ViewModel cũ hoặc “khôi phục Activity bằng tay” để đọc văn bản đã lưu.

## 18. Không ghi đè snapshot mới khi kết quả load cũ đến muộn

Một anti-pattern phổ biến:

```kotlin
// Sai khi callback có thể chạy sau lúc người dùng đã nhập.
viewModelScope.launch {
    repository.observeDraft(draftId).collect { stored ->
        uiState.value = uiState.value.copy(
            title = stored.title,
            body = stored.body
        )
    }
}
```

Nếu một luồng Room phát lại phiên bản cũ ngay khi người dùng đang gõ, code này có thể ghi đè nội dung mới. Vấn đề càng rõ khi:

- Autosave có debounce.
- Room Flow phát sự kiện sau lần ghi trước.
- Một nguồn đồng bộ server cập nhật ghi chú gốc.
- Hai editor đang mở cùng một draft.
- App thay đổi tài khoản nhưng collector cũ chưa được vô hiệu.

### Hai chiến lược thường dùng

**Chiến lược A — tải một lần rồi editor sở hữu bản nháp đang chỉnh sửa.**

- Lúc mở: `find(accountId,draftId)`.
- Sau READY: người dùng sửa `EditorUiState`.
- Autosave ghi ngược về Room.
- Không áp mọi emission DB lên text editor.
- Khi phát hiện external change, đưa ra conflict UI hoặc chính sách merge.

Đây là chiến lược dùng trong ViewModel mẫu của bài.

**Chiến lược B — quan sát Room liên tục, nhưng có kiểm soát phiên bản/dirty state.**

- Snapshot Room kèm revision/source.
- Chỉ áp lên editor khi người dùng **không có thay đổi chưa commit** hoặc khi phiên bản dữ liệu phù hợp.
- Nếu có thay đổi đồng thời, hiển thị thông báo giải quyết thay vì ghi đè.
- Phân biệt baseline, draft và remote revision.

Chiến lược B hữu ích cho ứng dụng hợp tác/multi-window, nhưng cần logic phức tạp hơn. Với ứng dụng ngoại tuyến một editor, **A thường dễ kiểm chứng**.

## 19. Tại sao không chỉ dùng `SavedStateHandle`?

`SavedStateHandle` hữu ích khi giữ dữ liệu nhỏ phục vụ việc Android tái tạo UI, chẳng hạn:

- `draftId` hiện đang mở.
- Tab đang chọn.
- Bộ lọc hoặc vị trí item.
- Một số giá trị UI nhỏ theo chính sách.

Nhưng nó **không thay** một dữ liệu bền vững khi người dùng đóng hẳn ứng dụng, force-stop, cài lại hoặc khi bản nháp quá lớn.

### Sự khác biệt

| Yêu cầu | `SavedStateHandle`/`rememberSaveable` | Room |
| --- | --- | --- |
| Giữ ID draft khi Activity tái tạo | Phù hợp | Có thể hỗ trợ |
| Giữ một toggle/dialog nhỏ | Phù hợp | Thường không cần |
| Lưu vài nghìn ký tự trong thời gian dài | Không ưu tiên | Phù hợp |
| Liệt kê draft sau cold start | Không phải kho truy vấn bền vững | Phù hợp |
| Khôi phục draft đã commit sau process death | Có thể giúp điều hướng nhưng không là nguồn dữ liệu chính | **Đúng vai trò** |
| Giữ dữ liệu sau Clear data/uninstall | Không | Không, cần backup/server |
| Truy vấn/khóa theo account | Khó làm kho chính | Entity/DAO hỗ trợ |

**Quy tắc:** Saved state giữ **vị trí và ngữ cảnh UI**, Room giữ **nội dung bản nháp đã lưu**.

## 20. Bản nháp sửa ghi chú cũ phải có baseline

Nếu người dùng đang sửa một ghi chú đã tồn tại, editor nên phân biệt:

- **Baseline:** nội dung và phiên bản ghi chú khi bắt đầu sửa.
- **Draft:** những thay đổi chưa publish.
- **Persisted draft:** snapshot bản nháp đã ghi Room.
- **Canonical note:** bản ghi chính thức trong `notes`, có thể đã đồng bộ hoặc đang chờ đồng bộ.

Ví dụ:

```text
notes/n-42:
    title = "Mua sữa"
    serverRevision = 8

drafts/draft-17:
    targetNoteId = "n-42"
    title = "Mua sữa và bánh"
    editRevision = 5
    baseServerRevision = 8  (nếu sản phẩm lưu)
```

Nếu trong thời gian offline thiết bị khác đã cập nhật n-42 lên server revision 9, lúc người dùng bấm **Lưu chính thức**, app có thể cần giải quyết conflict. Đừng tự ghi đè bản mới chỉ vì draft có timestamp mới hơn trên một thiết bị.

### Khi ứng dụng khôi phục bản nháp

Ưu tiên hiển thị **nội dung draft đã lưu**, không tự động tải `notes` canonical về rồi gán lên cả hai TextField. Nếu có baseline/server change, hiển thị thông báo “Ghi chú gốc đã thay đổi” và một đường merge/compare riêng.

**Trọng tâm bài:** khôi phục đúng những gì **đã lưu thành draft**, không quyết định tự động nội dung nào “mới nhất toàn hệ thống”.

## 21. Lưu ghi chú chính thức và xóa draft trong một transaction

Khi người dùng chọn **Lưu ghi chú** thay vì chỉ giữ bản nháp, ứng dụng có thể:

1. Kiểm tra dữ liệu hợp lệ.
2. Ghi/cập nhật `NoteEntity` chính thức.
3. Tạo outbox command để đồng bộ về sau.
4. Xóa bản nháp nếu draft revision vẫn khớp với snapshot đã publish.

Nếu các bước đó ghi trong cùng một Room database, chúng nên nằm **trong một transaction** khi nghiệp vụ yêu cầu all-or-nothing.

### Mô hình transaction

```kotlin
db.withTransaction {
    // 1. Kiểm tra draft hiện hành/phiên bản.
    // 2. Upsert NoteEntity chính thức.
    // 3. Insert OutboxCommandEntity cùng thay đổi.
    // 4. Xóa draft nếu revision được publish còn khớp.
}
```

Đây là **pseudocode có chú thích**, vì `NoteEntity` và `OutboxCommandEntity` phụ thuộc schema Room của ứng dụng. Nó minh họa thứ tự và ranh giới transaction; không phải đoạn code tự biên dịch khi chưa có DAO tương ứng.

### Vì sao cần cùng transaction?

Nếu ghi note xong nhưng app bị dừng trước khi xóa draft, người dùng có thể thấy lại draft đã publish (có thể xử lý được nhưng cần chính sách). Nguy hiểm hơn: nếu xóa draft trước khi ghi note, rồi lưu note thất bại, nội dung đã soạn có thể mất. Transaction cho phép commit note/outbox/xóa draft **cùng nhau**.

### Nếu không thể publish vì đang offline?

Một ứng dụng offline-first có thể xem “Lưu ghi chú” là **commit note + outbox trong Room**, không cần chờ server. Sau đó UI hiển thị **Đã lưu trên thiết bị, chờ đồng bộ**. WorkManager xử lý riêng.

Đừng biến “đợi mạng mới cho lưu” thành điều kiện bắt buộc nếu yêu cầu sản phẩm là có thể ghi chú ngoại tuyến.

## 22. Khi nào xóa bản nháp?

Các tình huống cần chính sách riêng:

| Hành động | Có xóa draft? | Giải thích |
| --- | --- | --- |
| Người dùng chỉ Back rồi chọn Lưu bản nháp | **Không** | Draft cần mở lại |
| Người dùng đóng app sau khi autosave đã commit | **Không** | Giữ để phục hồi |
| Người dùng nhấn “Xóa bản nháp” và xác nhận | **Có** | Hành động xóa có chủ đích |
| Publish thành công vào note/outbox | **Có thể** | Xóa cùng transaction nếu snapshot chưa thay đổi |
| Publish thất bại | **Không** | Giữ nội dung để thử lại |
| Đăng xuất | Tùy chính sách, **không tự gộp sang tài khoản khác** | Có thể cách ly và yêu cầu xác thực lại |
| Draft quá cũ | Chỉ theo retention có thông báo/chính sách | Tránh xóa mất văn bản chưa publish |
| App cập nhật phiên bản | **Không được mặc định xóa** | Cần Room migration |

### Không tự xóa draft chỉ vì nội dung trống

Một draft có thể cố ý có body trống trong giai đoạn đầu. Nếu sản phẩm muốn dọn draft trống, phải định nghĩa rõ “trống” và khi nào người dùng được thông báo. Không để một tác vụ cleanup xóa nhầm draft đang được editor sử dụng.

## 23. Dữ liệu nhiều tài khoản: không phục hồi nhầm

Nếu app hỗ trợ đăng nhập:

```text
Account A:
  draft-17 → "Kế hoạch cuối tuần"

Account B:
  draft-17 → "Ghi chú công việc"
```

DAO phải truy vấn bằng **`accountId` và `draftId`**, không chỉ draftId.

### Đổi tài khoản giữa lúc autosave đang chờ

Một race có thể xảy ra:

1. User A đang nhập; debounce job chuẩn bị ghi.
2. Người dùng logout A và login B.
3. UI B được mở.
4. Job cũ của A vẫn hoàn thành sau vài mili giây.

Yêu cầu:

- Snapshot của A mang **accountId A** cố định; không tự đọc “current account” lại vào phút cuối rồi ghi sang B.
- Khi session thay đổi, đóng/hủy editor thuộc A hoặc yêu cầu xác thực lại theo chính sách.
- UI của B **không được render state của A** từ Flow replay.
- Nếu Worker đồng bộ những thay đổi A, không dùng credential của B.
- Khi quyền truy cập A không còn, app phải có chính sách lưu, cách ly hoặc xóa dữ liệu của A phù hợp, không tùy tiện lộ dữ liệu.

**Chụp accountId trong ViewModel** là một lớp bảo vệ tính nhất quán, nhưng production nên kiểm tra phiên còn hợp lệ tại điểm thao tác nhạy cảm. Token hoặc accountID từ deep link không phải chứng cứ quyền sở hữu.

## 24. Bản nháp và khả năng khôi phục sau cài lại

Room lưu trong vùng ứng dụng, không tự bảo đảm tồn tại sau khi người dùng:

- Gỡ cài đặt.
- Dùng **Clear storage**.
- Đổi điện thoại.
- Làm hỏng/mất thiết bị.
- Phục hồi bản sao lưu cũ không chứa draft.

### Ba chiến lược sản phẩm

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Draft chỉ lưu cục bộ | Riêng tư, đơn giản, offline | Có thể mất khi gỡ app/mất máy |
| Draft được đồng bộ server | Có thể khôi phục đa thiết bị | Cần quyền riêng tư, account và conflict policy; “draft” có thể không còn local-only |
| Xuất bản sao lưu mã hóa theo lựa chọn | Người dùng giữ bản dự phòng | Cần format, khóa recovery, xử lý file và import an toàn |

Bài này giả định **bản nháp được lưu cục bộ trong Room**, chỉ publish khi người dùng chọn. Nếu sản phẩm chọn đồng bộ draft, phải **nêu rõ cho người dùng** nội dung chưa hoàn tất cũng sẽ rời thiết bị và thiết kế trạng thái sync riêng.

### Không khẳng định đã khôi phục sau khi cài lại nếu không có nguồn

Nếu không có backup/server copy, app không thể suy ra nội dung bản nháp trước đó từ tên tài khoản, timestamp hay thông tin Navigation cũ. Hãy hiển thị lời giải thích trung thực, không tự tạo bản nháp rỗng dưới cùng ID rồi báo “Đã khôi phục”.

## 25. Tệp đính kèm và URI trong bản nháp

Một bản nháp có thể tham chiếu ảnh, tài liệu hoặc âm thanh. Không chỉ lưu `Uri.toString()` rồi xem file đã được bảo đảm tồn tại.

### Những trường hợp thường gặp

- `content://...` từ file picker: cần quyền truy cập theo mô hình Storage Access Framework.
- File nằm trong cache tạm: có thể bị xóa khi app đóng hoặc bộ nhớ thấp.
- Ảnh chưa upload: chỉ tồn tại cục bộ và cần chính sách lưu bền vững.
- File trên bộ nhớ ngoài/app-specific: cần kiểm tra đường dẫn/permission khi mở lại.
- URI của provider bên ngoài: tài nguyên có thể bị xóa hoặc quyền bị thu hồi.

### Cách thiết kế

1. Khi người dùng chọn tệp cần giữ lâu, dùng URI/permission phù hợp với SAF hoặc copy dữ liệu vào kho app-private bền vững theo chính sách.
2. Lưu metadata/định danh tệp cùng draft bằng quan hệ Room phù hợp.
3. Khi khôi phục, kiểm tra **tệp còn đọc được**; không chỉ kiểm tra URI string khác null.
4. Nếu tệp thiếu, giữ text draft và thông báo tệp đính kèm không còn thay vì xóa cả ghi chú.
5. Nếu cần publish offline-first, lệnh outbox/file upload phải quản lý trạng thái riêng.

### Quyền URI lưu qua restart

Một số URI từ `ACTION_OPEN_DOCUMENT` có thể cho phép app gọi `takePersistableUriPermission(...)` **khi intent và provider cấp quyền phù hợp**. Không coi mọi URI đều cho phép giữ quyền vĩnh viễn. Nếu không có grant thích hợp, cần sao chép nội dung vào vùng lưu riêng hoặc xin lại quyền khi người dùng mở draft.

## 26. Lỗi tải bản nháp không có nghĩa tạo một draft trống

Một sai lầm nguy hiểm:

```kotlin
suspend fun loadDraftBad(
    accountId: String,
    draftId: String
): NoteDraftEntity? =
    try {
        dao.find(accountId, draftId)
    } catch (error: Exception) {
        null
    }
```

Đoạn này biến **không đọc được database** thành **không có bản nháp**. Nếu ViewModel sau đó cho người dùng gõ và `upsert` cùng khóa, app có thể tạo hành vi khó khôi phục và che mất lỗi storage.

### Phân biệt rõ

- `find(...) == null` khi query hoàn tất thành công → chưa có row.
- Room ném exception → không đọc được, giữ `LOAD_FAILED`.
- Row tồn tại nhưng account không hợp lệ → từ chối truy cập.
- Schema migration thất bại → không dùng destructive fallback để mở bằng DB rỗng.
- File attachment thiếu → báo lỗi attachment, không kết luận toàn bộ draft không tồn tại.

**Không catch mọi lỗi rồi trả empty state**, đặc biệt khi đang giữ dữ liệu người dùng chưa publish.

## 27. Tránh I/O nặng và thao tác chặn UI

Room suspend DAO thường được gọi qua coroutine. Không dùng:

```kotlin
// Không làm ở main thread:
Thread.sleep(1000)
saveWholeDatabaseSynchronously()
```

để “chờ dữ liệu chắc chắn được lưu”. `Thread.sleep` chặn UI, còn gọi I/O đồng bộ có thể gây ANR. Dùng `suspend`, coroutine và transaction phù hợp.

### Một số điểm hiệu năng

- Không tạo một transaction cho mỗi recomposition.
- Không trigger Room save từ thân `@Composable`.
- Debounce thay đổi văn bản lớn để giảm số lượt ghi.
- Chỉ đưa những trường cần thiết vào entity/DAO.
- Dùng index trên `(accountId, updatedAtEpochMillis)` nếu màn hình danh sách sắp xếp theo những trường đó thường xuyên.
- Không lưu ảnh bitmap lớn trực tiếp vào field String/JSON của bản nháp.
- Không chuyển toàn bộ nội dung dài qua navigation argument hoặc saved-state Bundle.
- Nếu render hàng trăm draft, dùng `LazyColumn` với key ổn định, tách preview ngắn khỏi body toàn phần khi phù hợp.

**Không khẳng định “Room luôn nhanh” hay “debounce 800 ms tối ưu”.** Hãy đo commit latency, thời gian khôi phục và frame jank trên thiết bị mục tiêu.

## 28. WorkManager nằm ở đâu trong hành trình bản nháp?

Bản nháp local không bắt buộc phải lên lịch WorkManager. Trong mẫu ứng dụng:

```text
Nhập bản nháp
    ↓
ViewModel + debounce
    ↓
Room note_drafts
    ↓
Mở lại app → đọc Room → khôi phục UI

Khi người dùng chọn "Lưu ghi chú":
    ↓
Room transaction:
  notes + outbox_commands + dọn draft phù hợp
    ↓
WorkManager gửi outbox khi có mạng
    ↓
Server ACK → Room cập nhật sync state
```

Phân biệt:

- **Lưu draft:** bảo vệ văn bản đã soạn trên thiết bị.
- **Publish/commit note:** công nhận dữ liệu là ghi chú chính thức.
- **Sync:** cố gửi thay đổi chính thức ra server và xử lý ACK/retry.

Đừng báo draft “đã đồng bộ” chỉ vì Room autosave thành công. Đừng tạo Worker cho từng ký tự nếu bản nháp vẫn chưa có yêu cầu sync.

### Khi publish bị lỗi mạng

Nếu app đã commit note + outbox vào Room, người dùng có thể nhận “Đã lưu trên thiết bị, chờ đồng bộ”. Nếu transaction Room thất bại, **giữ draft**, không xóa nó. Nếu server trả HTTP 409/422, xử lý xung đột/validation theo nghiệp vụ; không xóa bản nháp như thể mọi thứ đã hoàn tất.

## 29. Kiểm thử DAO và repository bằng Room in-memory

Một kiểm thử có giá trị phải xác nhận **nội dung được ghi thật**, không chỉ việc ViewModel gọi hàm save.

### Fixture instrumentation test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DraftRepositoryTest {

    private lateinit var db: DraftsDatabase
    private lateinit var repository: DraftRepository

    @Before
    fun setUp() {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            DraftsDatabase::class.java
        ).build()

        repository = DraftRepository(db)
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun persistedDraftCanBeLoadedAgain() = runTest {
        val snapshot = DraftSnapshot(
            accountId = "acct-A",
            draftId = "draft-17",
            targetNoteId = null,
            title = "Kế hoạch cuối tuần",
            body = "Mua đồ ăn",
            editRevision = 4L,
            updatedAtEpochMillis = 1000L
        )

        assertEquals(
            PersistDraftResult.Written,
            repository.persist(snapshot)
        )

        val loaded = repository.load(
            accountId = "acct-A",
            draftId = "draft-17"
        )

        assertNotNull(loaded)
        assertEquals(
            "Kế hoạch cuối tuần",
            loaded?.title
        )
        assertEquals("Mua đồ ăn", loaded?.body)
        assertEquals(4L, loaded?.editRevision)
    }

    @Test
    fun olderWriteDoesNotReplaceNewerRevision() = runTest {
        val base = DraftSnapshot(
            accountId = "acct-A",
            draftId = "draft-17",
            targetNoteId = null,
            title = "Tiêu đề mới",
            body = "Phiên bản 5",
            editRevision = 5L,
            updatedAtEpochMillis = 2000L
        )

        repository.persist(base)

        val older = base.copy(
            title = "Tiêu đề cũ",
            body = "Phiên bản 4",
            editRevision = 4L,
            updatedAtEpochMillis = 1500L
        )

        assertEquals(
            PersistDraftResult.RejectedStale,
            repository.persist(older)
        )
        assertEquals(
            "Tiêu đề mới",
            repository.load("acct-A", "draft-17")?.title
        )
    }

    @Test
    fun draftIsIsolatedBetweenAccounts() = runTest {
        val a = DraftSnapshot(
            "acct-A",
            "draft-17",
            null,
            "Của A",
            "Nội dung A",
            1L,
            3000L
        )
        repository.persist(a)

        assertNull(
            repository.load("acct-B", "draft-17")
        )

        val b = a.copy(
            accountId = "acct-B",
            title = "Của B",
            body = "Nội dung B"
        )
        repository.persist(b)

        assertEquals(
            "Của A",
            repository.load("acct-A", "draft-17")?.title
        )
        assertEquals(
            "Của B",
            repository.load("acct-B", "draft-17")?.title
        )
    }
}
```

Đây là **instrumentation test**, cần Room, AndroidX Test, coroutine test và các dependencies phù hợp. Nó không tự mô phỏng **tiến trình bị Android hủy**; nó chỉ chứng minh các thao tác Room bền vững trong một instance DB test.

### Vì sao in-memory không đủ cho cold start?

Database in-memory biến mất khi instance DB được đóng hoặc process kết thúc. Do đó, muốn chứng minh **đóng/mở lại ứng dụng** cần test với **file-backed Room database** trên thiết bị/emulator: ghi và commit, đóng database/app/process theo kịch bản, mở lại cùng file và đọc snapshot.

Không suy từ `Room.inMemoryDatabaseBuilder(...)` rằng dữ liệu sẽ tồn tại sau reboot.

## 30. Kiểm thử xung đột revision bằng hai writer

Ngoài stale revision, cần thử **cùng revision nhưng khác nội dung**.

```kotlin
@Test
fun sameRevisionWithDifferentTextIsConflict() = runTest {
    val original = DraftSnapshot(
        "acct-A",
        "draft-21",
        null,
        "Bản 1",
        "Nội dung gốc",
        3L,
        10L
    )
    val competing = original.copy(
        title = "Bản 2",
        body = "Nội dung khác"
    )

    repository.persist(original)

    assertEquals(
        PersistDraftResult.RevisionConflict,
        repository.persist(competing)
    )

    assertEquals(
        "Bản 1",
        repository.load("acct-A", "draft-21")?.title
    )
}
```

Đặt test vào class `DraftRepositoryTest` đã cung cấp fixture `db/repository` ở mục 29. Khi app thực sự hỗ trợ multi-window, đây mới là bước đầu: cần định nghĩa **ai có quyền ghi**, cách tăng revision và UX giải quyết conflict, không chỉ từ chối mà không cho người dùng khôi phục bản của họ.

## 31. Test ViewModel nạp trước khi cho nhập

Các case cần kiểm thử:

| Case | Dữ liệu ban đầu | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| Draft tồn tại rev 4 | Room có title/body | Mở editor | Hiện LOADING rồi READY với đúng rev 4 |
| Draft không tồn tại | Query thành công trả null | Mở editor | READY với form trống |
| Room đọc lỗi | DAO ném exception | Mở editor | LOAD_FAILED; không ghi rỗng đè |
| Nhập khi LOADING | Chưa có baseline | Gọi `onTitleChanged` | Không ghi; chờ READY |
| Nhập sau READY | Rev 4 | Sửa tiêu đề | UI rev 5, UNSAVED |
| Debounce kết thúc | Rev 5 | Repo commit thành công | persistedRevision 5, SAVED |
| Debounce bị ngắt trước write | Rev 5 chưa commit | Hủy job/process | Room giữ rev 4 |
| Save lỗi | Repo ném exception | Nhấn Lưu và thoát | Không navigate; giữ title/body |
| Save xong mới Back | Rev 5 đã commit | Thoát và mở lại | Tải rev 5 |
| Snapshot cũ đến muộn | Room rev 6, job rev 5 | Gọi persist | Bị từ chối, Room vẫn rev 6 |
| Account đổi | Draft chỉ ở A | Mở B | Không hiển thị draft của A |

### Dùng `kotlinx-coroutines-test` cho debounce

Trong unit test ViewModel, dùng `runTest` và các công cụ điều khiển virtual time như `advanceTimeBy(...)` và `runCurrent()` trong cấu hình dispatcher thích hợp. Kiểm tra:

- Trước mốc debounce, repository chưa nhận snapshot mới.
- Sau mốc debounce, chỉ nhận snapshot cuối.
- Nếu nhập thêm, job cũ bị hủy.
- Lỗi persist không xóa text hiện tại.
- Save ngay có thể flush mà không đợi đủ 800 ms.

Không dùng `Thread.sleep(800)` trong test; vừa chậm, vừa dễ flake. Nếu repository suspend Room thật, test coroutine và DB ở tầng phù hợp; unit test ViewModel có thể dùng fake repository với state/hoàn tất có kiểm soát.

## 32. Test mở lại Activity chưa đủ cho process death

### Những thao tác cần phân biệt

- `ActivityScenario.recreate()`: chủ yếu kiểm tra **recreation do Activity/configuration**, không chứng minh process death thật.
- Đổi hướng màn hình: kiểm tra lifecycle/restore UI, nhưng ViewModel có thể vẫn còn.
- Đưa app vào nền rồi để hệ thống hủy process: gần với trường hợp cần phục hồi từ Room.
- Force-stop rồi mở lại: kiểm tra cold start từ dữ liệu đã commit; không nên dùng nó làm giả định về cách hoạt động của mọi callback lifecycle.
- Reinstall/clear data: là kịch bản khác, không được kỳ vọng Room còn dữ liệu nếu không có backup.

### Quy trình thử thủ công trên thiết bị/emulator

1. Mở app và tạo draft `draft-17`.
2. Nhập nội dung, đợi UI hiện **Đã lưu bản nháp trên thiết bị**.
3. Đưa ứng dụng ra nền, cho tiến trình kết thúc bằng công cụ kiểm thử phù hợp.
4. Mở lại ứng dụng từ icon hoặc launcher.
5. Vào **Danh sách bản nháp**, chọn `draft-17`.
6. Kiểm tra text, revision và các attachment có thể truy cập.
7. Lặp lại, nhưng lần này hủy process **trước khi debounce commit**; kỳ vọng chỉ phiên bản cũ được khôi phục.
8. Lặp lại với mạng tắt để chứng minh restore không phụ thuộc API.
9. Lặp lại với account B để xác nhận draft A không bị hiển thị.
10. Lặp lại sau khi chỉnh sửa rồi chọn **Lưu và thoát**; mở lại phải thấy bản vừa commit.

**Quan trọng:** không dựa vào việc app “còn giữ màn hình editor” để kết luận Room đã lưu đúng. Trước mỗi vòng test, xác định bản nào thực sự đã commit.

## 33. Test UI Compose cho trạng thái khôi phục

Một Compose UI test có thể cung cấp fake state nhằm xác nhận màn hình:

- Khi LOADING: chỉ hiện progress, không có TextField có thể nhập.
- Khi READY: hiển thị title/body từ Room (qua ViewModel).
- Khi UNSAVED: có thông báo và Back yêu cầu lưu.
- Khi FAILED: thông báo lỗi và người dùng vẫn thấy văn bản.
- Khi SAVED: hiển thị trạng thái **đã lưu trên thiết bị**, không ghi “đã đồng bộ”.
- Khi load FAILED: có nút Thử tải lại, không xuất hiện form trống ghi đè.

### Không chỉ test rằng TextField hiện đúng chữ

Một test màn hình thành công chưa chứng minh DB đã commit. Khi chạy tích hợp, kiểm tra **repository/Room snapshot sau thao tác UI**, và sau khi tạo lại editor/instance app.

Với locale, font scale, IME và màn hình hẹp, kiểm tra người dùng vẫn đọc được trạng thái saved/unsaved và chạm được nút lưu. Một banner lưu lỗi bị bàn phím che có thể khiến người dùng rời màn hình và tưởng ghi thành công.

## 34. Room migration khi thêm bảng draft vào app cũ

Nếu app đã có Room database `NotesDatabase(version=3)`, bổ sung `NoteDraftEntity` không chỉ là thêm annotation. Khi người dùng cập nhật từ bản cũ:

1. Tăng version database.
2. Viết migration tạo bảng `note_drafts` đúng tên cột, primary key, index.
3. Đăng ký migration vào Room builder.
4. Export schema và viết `MigrationTestHelper` test từ phiên bản đã phát hành.
5. Giữ nguyên mọi bảng `notes/outbox_commands` cũ.
6. Không bật destructive migration để “đơn giản hóa” quá trình cập nhật.

### SQL minh họa cho bảng mới

```sql
CREATE TABLE IF NOT EXISTS note_drafts (
    accountId TEXT NOT NULL,
    draftId TEXT NOT NULL,
    targetNoteId TEXT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    editRevision INTEGER NOT NULL,
    updatedAtEpochMillis INTEGER NOT NULL,
    PRIMARY KEY(accountId, draftId)
);

CREATE INDEX IF NOT EXISTS
    index_note_drafts_accountId_updatedAtEpochMillis
ON note_drafts(accountId, updatedAtEpochMillis);
```

SQL phải khớp Room Entity của ứng dụng, bao gồm tên index và nullability. Với database cũ có cột/tên khác, viết migration theo schema **đã phát hành**, không suy từ demo.

### Còn draft cũ trong SharedPreferences/file?

Nếu phiên bản app trước đã lưu bản nháp ở DataStore, SharedPreferences hoặc file:

- Đọc dữ liệu cũ bằng đúng format.
- Xác định account/draft identity có đáng tin không.
- Chuyển dữ liệu sang Room bằng transaction phù hợp.
- Chỉ dọn nguồn cũ khi đã xác nhận nội dung được lưu đủ.
- Test trường hợp dữ liệu bị cắt/hỏng và bản cũ chưa xác định chủ sở hữu.

Một migration không được **im lặng xóa bản nháp** vì phiên bản mới chuyển sang Room.

## 35. Backup và giới hạn của lời hứa khôi phục

Sau khi triển khai Room, nên hiển thị chính sách dữ liệu rõ:

| Trường hợp | Có thể khôi phục? | Điều kiện |
| --- | --- | --- |
| Đóng/mở editor trong cùng app | Có, với bản draft đã commit | Cùng database, ID đúng |
| App bị hệ thống hủy process | Có, với bản đã commit | Room còn nguyên |
| Restart điện thoại | Thường có | Storage app còn nguyên, DB đọc được |
| Force-stop rồi mở lại | Bản đã commit vẫn là nguồn phục hồi | Không phụ thuộc callback trước stop |
| Gỡ cài đặt hoặc Clear data | Không tự bảo đảm | Cần backup/sync/export |
| Đổi máy | Không tự bảo đảm | Phụ thuộc chính sách backup và khóa phục hồi |
| Ghi chú đã sync | Có thể tải lại | Server giữ dữ liệu, người dùng xác thực |
| Draft chưa kịp commit | **Không có bảo đảm** | Chưa tồn tại ở Room |
| File attachment URI bị thu hồi | Text có thể còn nhưng file thiếu | Cần chính sách lưu file/quyền riêng |

**Room commit** là một cơ chế lưu cục bộ, không phải một bản backup chống hỏng/mất thiết bị. Đừng quảng bá “không bao giờ mất bản nháp” nếu sản phẩm chưa có bảo đảm phù hợp.

### Dữ liệu nhạy cảm

Nội dung draft có thể là dữ liệu riêng tư. Trước khi tự động backup database hoặc đồng bộ bản nháp, cần xem:

- Quyền riêng tư của nội dung chưa publish.
- Việc dùng khóa Android Keystore và khả năng giải mã sau restore.
- Account scope khi người dùng đăng xuất/đổi tài khoản.
- Khả năng xóa dữ liệu theo yêu cầu.
- Chính sách cloud backup/device transfer hoặc encrypted export.
- Bản backup có outbox chưa ACK: tránh phát lại mù và nhân đôi dữ liệu.

## 36. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Đóng app mở lại mất nội dung | Chỉ giữ trong `remember`/ViewModel | Ghi Room và đọc lại |
| Đợi app ra nền mới lưu thì đôi lúc mất | Lifecycle callback không được gọi chắc chắn trước kill | Autosave sớm + flush khi người dùng chủ động thoát |
| UI báo “Đã lưu” trước khi DAO hoàn thành | Đổi trạng thái ngay khi gọi `launch` | Chờ kết quả commit |
| Bản nháp bị trở về text cũ | Save revision thấp đến muộn | Transaction check revision |
| Mở editor thấy form rỗng rồi text đổi | Không có pha LOADING | Chờ load trước khi cho nhập |
| Người dùng gõ, Room emission đến làm mất chữ | Gán mọi emission vào TextField | Tách baseline/current draft; guard dirty/version |
| Save thất bại nhưng app vẫn pop Back | Navigate trước commit | Save rồi mới navigate; giữ UI khi lỗi |
| Tạo hàng chục draft giống nhau | Sinh ID mới mỗi lần mở/recomposition | ID ổn định, danh sách persisted drafts |
| Đóng app xóa mất draft đã lưu | Back bị hiểu là Discard/Delete | Tách hành động đóng và xóa |
| Account B thấy draft của A | DAO thiếu `accountId` | Composite key, account-scoped repository/UI |
| Autosave cũ của A ghi bằng account B | Lấy session hiện tại lại trong job muộn | Snapshot account identity, đóng editor khi đổi tài khoản |
| Bản nháp sửa note bị ghi đè bởi bản server | Không tách baseline/draft | Hiện conflict, không auto replace |
| Gỡ app rồi không thấy draft | Room không tự backup mọi trường hợp | Giải thích giới hạn, có backup/export nếu cần |
| File ảnh đính kèm không mở sau restart | URI mất quyền hoặc file tạm bị xóa | SAF persistable permission khi được cấp hoặc copy bền vững |
| Lưu draft mỗi ký tự gây lag | Quá nhiều I/O trên main hoặc thiếu debounce | Suspend DAO, debounce theo UX và đo thực tế |
| Worker được tạo cho mỗi ký tự | Nhầm local persistence với background sync | Chỉ dùng Worker cho tác vụ cần thiết |
| Publish thất bại rồi draft biến mất | Xóa draft trước note/outbox commit | Transaction và xóa có điều kiện revision |
| Thêm bảng mới làm mất DB cũ | Destructive migration | Viết và test Room migration |
| Test in-memory PASS nhưng cold start mất dữ liệu | In-memory DB không có độ bền qua process | Test file-backed database và process restart |
| Crash sau load lỗi làm reset text | Catch exception rồi trả null | LOAD_FAILED, không ghi đè row cũ |
| Đo “độ bền” bằng thời gian in-memory | Không test file/transaction | Kiểm tra committed state trong Room và device restart |

## 37. Bài thực hành

### Bài 1 — Phân biệt dữ liệu đang nhập và đã commit

Người dùng gõ năm ký tự mới vào `TextField`. Debounce 800 ms chưa kết thúc thì Android hủy tiến trình. Room trước đó lưu revision 3.

Sau khi mở lại, nội dung nào được phép tuyên bố đã khôi phục? Vì sao không được hứa khôi phục năm ký tự mới nếu chưa có bằng chứng commit?

### Bài 2 — Thiết kế khóa bản nháp

Hai tài khoản A và B đều có draft ID `draft-17`. Viết Entity/DAO query đảm bảo A không đọc, sửa hoặc xóa bản nháp của B.

Vì sao dùng `draftId` riêng lẻ trong query là không đủ?

### Bài 3 — Ngăn ghi lùi phiên bản

Room đang có:

```text
draft-17, editRevision = 5
title = "Kế hoạch cuối tuần"
```

Một coroutine autosave cũ gửi snapshot revision 4 với title `"Kế hoạch"`. Hãy mô tả cách repository xử lý và kết quả trả về. Tại sao chỉ so timestamp chưa đủ?

### Bài 4 — Load xong muộn

Editor mở với `phase=LOADING`. Trong khi Room đang đọc, người dùng bấm vào ô nhập trống và gõ chữ. Sau đó kết quả Room rev 7 mới đến.

Đề xuất chiến lược UI/VM để không làm mất dữ liệu rev 7 và không làm mất nội dung người dùng vừa nhập một cách âm thầm. Vì sao trạng thái READY là điều kiện quan trọng?

### Bài 5 — Back trước khi debounce

Một draft đang rev 8 trên UI và rev 7 trong Room. Người dùng bấm Back ngay sau một lần nhập. Code hiện tại gọi `popBackStack()` rồi mới chạy `viewModelScope.launch { save() }`.

Giải thích rủi ro và sửa thứ tự thao tác, kèm hành vi khi Room trả lỗi.

### Bài 6 — Restore sau cold start

Sau khi tắt app, Navigation không mở lại editor cũ mà về màn hình danh sách. Người dùng muốn tìm lại bản nháp `draft-17`.

Cần API Room nào, route nào và thứ tự thao tác nào để mở đúng draft? Vì sao không cần giữ nguyên instance ViewModel trước đó?

### Bài 7 — Publish và dọn bản nháp

Draft revision 12 đã được commit. Người dùng chọn “Lưu ghi chú”, app cần upsert `notes`, insert outbox UPSERT và xóa draft rev 12.

Đề xuất ranh giới transaction. Nếu trong lúc publish có revision 13 mới, làm sao tránh xóa nhầm phiên bản chưa publish?

### Bài 8 — Hai editor cùng sửa một draft

Hai cửa sổ cùng mở draft revision 3. Editor A gõ “Mua sữa”, Editor B gõ “Mua bánh”. Cả hai tạo snapshot revision 4 nhưng nội dung khác nhau.

`PersistDraftResult` nên phản hồi ra sao? Tại sao không thể tự chọn “bản mới hơn” chỉ từ revision bằng nhau?

### Bài 9 — Account đổi giữa lúc lưu

A đang sửa draft; debounce job đang chờ. Người dùng logout A rồi login B.

Nêu ba quy tắc để tránh dữ liệu draft A xuất hiện hoặc được lưu/sync với danh tính B. Bảo đảm ở tầng DAO nào vẫn phải có dù UI đã ẩn đúng?

### Bài 10 — Tệp đính kèm sau khi mở lại

Draft lưu URI từ một file picker. Sau process restart, TextField còn nhưng ảnh không đọc được.

Hãy phân biệt lỗi quyền URI, provider/file bị xóa và file cache tạm. Đề xuất cơ chế lưu URI hoặc nội dung bền vững trước khi báo đã lưu draft có đính kèm.

### Bài 11 — Lập kế hoạch kiểm thử

Tạo bảng ít nhất tám test gồm:

- Ghi Room thành công và mở lại.
- Room load trả null hợp lệ.
- Room load ném exception.
- Save lỗi.
- Debounce bị hủy trước commit.
- Snapshot cũ ghi đến sau.
- Xoay màn hình.
- Kill process/cold start dùng DB file.
- Đổi tài khoản.
- Publish thất bại hoặc xung đột.

Với mỗi test, nêu **Room trước/sau**, **UI state**, **điều người dùng nhìn thấy**.

### Bài 12 — Thông điệp sản phẩm

Viết ba thông báo ngắn, dễ hiểu cho:

1. **Có thay đổi chưa lưu**.
2. **Bản nháp đã lưu trên thiết bị, chưa phải ghi chú đồng bộ**.
3. **Không thể đọc bản nháp do lỗi lưu trữ**.

Không nói “Đã đồng bộ” chỉ vì Room commit và không nói “không có bản nháp” chỉ vì DAO ném exception.

### Tự đối chiếu

**Bài 1:** Chỉ revision 3 đã commit có cơ sở khôi phục. Năm ký tự ở RAM/chờ debounce chưa có cam kết, có thể mất khi process death; UI nên báo trạng thái saved/unsaved theo revision thực.

**Bài 2:** Dùng `primaryKeys=["accountId","draftId"]`; DAO query và delete có `WHERE accountId=:accountId AND draftId=:draftId`. Account được xác thực từ nguồn đáng tin, không chỉ lấy từ deep link.

**Bài 3:** Repository trong transaction thấy DB rev 5 lớn hơn snapshot rev 4, trả `RejectedStale` và không upsert. Timestamp thiết bị có thể bằng nhau hoặc đi lùi.

**Bài 4:** Hiển thị LOADING, không cho nhập trước khi Room load hoàn tất; chỉ khi truy vấn thành công mới chuyển READY. Nếu thiết kế cho phép nhập trước, phải có baseline/draft merge rõ, không gán dữ liệu muộn đè lên text vô điều kiện.

**Bài 5:** Pop trước có thể clear ViewModel và hủy coroutine. Hiển thị lựa chọn lưu/ở lại, flush snapshot, đợi Room commit rồi mới pop. Nếu lỗi, giữ màn hình và text, cho thử lại.

**Bài 6:** `observeForAccount(accountId)` để liệt kê persisted drafts; route `draft/{draftId}`; editor mới gọi `find(accountId,draftId)` và chỉ render READY sau khi load. ViewModel cũ không cần tồn tại.

**Bài 7:** Đặt `notes` + outbox + delete draft revision 12 trong một Room transaction, kiểm tra revision trước khi xóa. Nếu draft đã rev 13, không được dọn row mới; tùy nghiệp vụ, dừng publish hoặc giữ rev 13.

**Bài 8:** Nếu DB đã lưu rev 4 với nội dung A, snapshot rev 4 nội dung B phải trả `RevisionConflict`; không tự ghi đè. Cần một chiến lược concurrent writer/merge hoặc một writer duy nhất.

**Bài 9:** Chụp account identity đúng của draft trong snapshot, đóng editor A khi session thay đổi, không render A trong B, và DAO luôn scope bằng accountId. Worker không dùng credential B xử lý lệnh A.

**Bài 10:** Kiểm tra grant URI và provider; `ACTION_OPEN_DOCUMENT` có thể cấp persistable permission nếu điều kiện phù hợp, hoặc copy file cần giữ vào storage bền vững. Không xóa toàn bộ text draft nếu attachment thiếu.

**Bài 11:** Unit/instrumentation Room kiểm chứng revision/commit, fake repo kiểm chứng ViewModel, DB file-backed và thử process restart cho cold start; `ActivityScenario.recreate()` chỉ chứng minh recreation, không thay test process death.

**Bài 12:** Có thể dùng “Có thay đổi chưa lưu”, “Bản nháp đã lưu trên thiết bị”, “Không mở được bản nháp đã lưu. Hãy thử lại.” Phân biệt lưu cục bộ, đồng bộ và lỗi đọc.

## 38. Ghi nhớ

**Khôi phục bản nháp đã lưu sau khi mở lại ứng dụng là một bài toán dữ liệu bền vững.** `ViewModel` và `rememberSaveable` hỗ trợ vòng đời UI nhưng **không thay cho bản nháp đã commit vào Room**. Mỗi draft cần khóa ổn định, đúng account scope và revision; editor phải **đọc snapshot Room trước khi cho nhập** rồi mới tự lưu thay đổi. Debounce giảm I/O nhưng có khoảng thời gian dữ liệu chưa commit, vì vậy người dùng phải nhìn thấy trạng thái lưu thật và có cách **lưu ngay trước khi rời màn hình**.

Khi mở lại app sau process death hoặc cold start, ứng dụng đọc `note_drafts` và mở lại đúng `draftId`, không phụ thuộc instance ViewModel trước đó. Snapshot cũ không được ghi đè snapshot mới; khi publish, cần ghi note/outbox và dọn draft trong **transaction thích hợp**. **WorkManager phục vụ đồng bộ nền, không bảo đảm mỗi ký tự trong editor đã được lưu**. Sau cùng, test cả Room thật, lỗi I/O, revision race và **mở lại với database trên đĩa** để bảo đảm lời hứa với người dùng chỉ là những gì ứng dụng đã thực sự lưu.
