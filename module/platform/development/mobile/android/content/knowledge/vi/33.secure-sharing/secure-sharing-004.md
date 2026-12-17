# Thiết kế ContentProvider khi cần cấp dữ liệu có cấu trúc cho ứng dụng khác

> **Học phần:** Chia sẻ an toàn  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; màn hình lấy dữ liệu từ ViewModel/StateFlow; ghi chú được lưu trong Room, đồng bộ offline bằng WorkManager; ứng dụng được kiểm thử trên thiết bị và phát hành qua Google Play. Bài này giải quyết **việc cấp quyền có kiểm soát cho ứng dụng khác đọc một tập dữ liệu có cấu trúc qua ContentProvider**, không biến toàn bộ database hoặc phiên đăng nhập thành tài nguyên công khai.

## 1. Tình huống: gửi bảng ghi chú đã chọn sang ứng dụng đối tác

Ứng dụng ghi chú lưu hàng nghìn bản ghi trong Room, có nhiều tài khoản A/B trên cùng thiết bị. Người dùng A muốn chọn **ba ghi chú** và chuyển thông tin tóm tắt sang một ứng dụng đối tác có chức năng lập kế hoạch.

Dữ liệu được phép chia sẻ trong ví dụ:

| _id (trong tập chia sẻ) | title | updated_at_ms |
|---:|---|---:|
| 1 | Tìm hiểu Kotlin | 1730000000000 |
| 2 | Ôn Jetpack Compose | 1730100000000 |
| 3 | Thiết kế đồng bộ | 1730200000000 |

Ứng dụng **không** muốn chia sẻ `body`, `accessToken`, `pendingSync`, remote keys, đường dẫn file nội bộ hoặc ghi chú khác của A. Ứng dụng B trên cùng máy **không được** nhìn thấy dữ liệu của tài khoản A chỉ vì trùng `noteId`.

Yêu cầu sản phẩm:

1. Người dùng chủ động chọn đúng ba ghi chú và bấm **Chia sẻ**.
2. Android cấp quyền đọc tạm thời một `content://` URI cho ứng dụng nhận.
3. Ứng dụng nhận gọi `ContentResolver.query()` để đọc **các cột có hợp đồng cố định**.
4. Provider chỉ trả snapshot đã phê duyệt, từ chối cột/query/thao tác không hỗ trợ.
5. Hết hạn, người dùng hủy chia sẻ hoặc đăng xuất A thì không được phát thêm dữ liệu.
6. Chia sẻ dữ liệu không thay đổi Room/outbox của A, không yêu cầu server API key.

Đây là một tình huống **hai ứng dụng Android trên cùng thiết bị**. ContentProvider không phải một endpoint HTTP hay giải pháp chia sẻ cloud qua Internet.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định khi nào cần `ContentProvider` cho dữ liệu cấu trúc và khi nào nên chọn `FileProvider`, SAF hoặc backend.
- Thiết kế contract gồm **authority, URI, MIME type, projection, kiểu cột, hành vi lỗi**.
- Cấu hình manifest để provider **không xuất bản toàn bộ dữ liệu** ra mọi ứng dụng.
- Tạo một share snapshot và URI chỉ cấp quyền cho phạm vi được chọn.
- Implement `query()` trả `Cursor` theo allowlist, giới hạn hàng và không cho ghi.
- Chia sẻ quyền đọc qua `Intent.FLAG_GRANT_READ_URI_PERMISSION` và `ClipData`.
- Viết phía nhận dùng `ContentResolver.query()` đúng cách, đóng Cursor và xử lý quyền hết hạn.
- Phối hợp Room, phiên tài khoản, thay đổi dữ liệu, hủy quyền và process death.
- Kiểm thử cấp quyền, từ chối truy cập, projection không hợp lệ, race logout và tương thích ứng dụng nhận.

## 3. Khi nào thực sự cần ContentProvider?

`ContentProvider` là một thành phần Android cung cấp giao diện truy cập dữ liệu bằng **content URI** cho `ContentResolver`. Nó có thể hỗ trợ `query`, `insert`, `update`, `delete`, `getType` và truy cập stream tùy implementation.

| Nhu cầu | Cách thường phù hợp | Vì sao |
|---|---|---|
| Ứng dụng đối tác cần đọc **các hàng/cột**, có schema rõ | **ContentProvider đọc có giới hạn** | App nhận truy vấn `Cursor` qua URI. |
| Người dùng muốn gửi một PDF, ảnh, CSV hoặc ZIP | **FileProvider + share intent** | Chia sẻ một file/stream, không cần contract Cursor. |
| Người dùng muốn chọn/mở/lưu tài liệu ngoài app | **Storage Access Framework** | User chọn tài liệu hoặc nơi lưu qua system UI. |
| Hai màn hình trong **cùng ứng dụng** cần dữ liệu ghi chú | Repository + Room + Flow | Không cần IPC provider chỉ để truyền dữ liệu nội bộ. |
| Dữ liệu cần gửi tới thiết bị khác hoặc trình duyệt | Backend được xác thực + API | ContentProvider chỉ là giao diện nội bộ hệ sinh thái Android trên thiết bị. |
| Ứng dụng khác cần **truy cập lâu dài** vào kho tài liệu do user quản lý | SAF/DocumentsProvider nếu đúng use case | URI grant tạm của provider tự viết không mặc định persist được. |

**Không chọn ContentProvider chỉ vì đã có Room.** Room là lớp lưu trữ của app; ContentProvider là **biên giới truy cập liên ứng dụng**. Có thể dùng Room ở phía sau provider mà không mở quyền SQL trực tiếp.

### Một cảnh báo về tính tương thích

Android share sheet không khiến **mọi ứng dụng nhận** tự hiểu custom MIME type và cột của bạn. Ứng dụng đối tác phải biết contract, đăng ký xử lý intent phù hợp, và gọi `ContentResolver.query()`. Nếu mục tiêu là chia sẻ sang bất kỳ app spreadsheet nào, xuất **CSV qua FileProvider** thường dễ tương thích hơn.

## 4. Ranh giới tin cậy khi chia sẻ

```mermaid
flowchart TD
    U["Người dùng A chọn 3 note"] --> UI["Compose + ViewModel"]
    UI --> R["Repository: tạo snapshot đã lọc"]
    R --> DB["Room: share grant + snapshot rows"]
    R --> URI["content://.../shared/{token}"]
    URI --> I["ACTION_VIEW + read grant + ClipData"]
    I --> APP["Ứng dụng đối tác"]
    APP --> CR["ContentResolver.query"]
    CR --> P["ContentProvider: kiểm URI, grant, TTL, owner"]
    P --> DB
    DB --> C["Cursor chỉ có _id/title/updated_at_ms"]
    C --> APP
```

Có **hai tầng quyền** khác nhau:

1. **Quyền do Android cấp:** ứng dụng khác chỉ truy cập được provider khi thỏa manifest permission hoặc được cấp quyền URI cụ thể. Với thiết kế ví dụ, provider không exported công khai và app chủ động grant URI đọc.
2. **Quyền nghiệp vụ do provider thực thi:** URI hợp lệ nhưng snapshot đã hết hạn, đã thu hồi hoặc session A không còn được phép chia sẻ thì provider vẫn từ chối.

Một token khó đoán **không thay thế** Android URI permission; ngược lại, cờ `FLAG_GRANT_READ_URI_PERMISSION` **không thay thế** việc kiểm tra danh sách ghi chú người dùng đã chọn.

## 5. Quy ước ví dụ và các giới hạn bảo mật

Ví dụ áp dụng chính sách đơn giản, có thể kiểm thử:

- Một lần chia sẻ cấp quyền đọc tối đa **50 hàng**.
- Các cột công khai trong contract: `_id`, `title`, `updated_at_ms`.
- `title` có thể là dữ liệu nhạy cảm; chỉ đưa vào snapshot khi người dùng xác nhận.
- Mỗi snapshot có token ngẫu nhiên và **thời hạn sử dụng 10 phút**.
- Snapshot chứa **bản sao cố định** của các cột được chọn; sửa note sau khi tạo không tự làm thay đổi dữ liệu đã chia sẻ.
- Khi logout/chuyển tài khoản theo policy minh họa, snapshot của phiên cũ bị vô hiệu hóa.
- Không cấp quyền ghi. Không cho `selection`, `selectionArgs` và `sortOrder` tùy ý từ bên nhận.
- Không tạo khả năng query toàn bộ notes; chỉ một route `/shared/{token}`.
- Dữ liệu ví dụ không chứa access token, nội dung note đầy đủ hay ID database toàn cục.

**10 phút và 50 hàng là lựa chọn bài học**, không phải giới hạn chung do Android bắt buộc.

## 6. Contract: URI, authority, MIME và cột

Một provider cần có hợp đồng đủ để app nhận biết cách sử dụng:

```text
Content URI mẫu:
  content://com.example.notes.sharednotes/shared/<opaque-token>

MIME:
  vnd.android.cursor.dir/vnd.example.sharednote

Các cột:
  _id            INTEGER / Long (duy nhất trong snapshot)
  title          TEXT / String
  updated_at_ms  INTEGER / Long (milliseconds since Unix epoch)

Query:
  projection = null => cả 3 cột theo thứ tự mặc định
  projection chọn tập con các cột cho phép
  selection, selectionArgs, sortOrder phải null
  không hỗ trợ INSERT/UPDATE/DELETE
```

Không chia sẻ `file://` URI trỏ thẳng tới private file hay đường dẫn DB. `content://` là interface để Android cấp quyền theo URI và gọi provider, không phải đường dẫn vật lý tới SQLite.

Lớp contract có thể dùng ở ứng dụng phát dữ liệu; ứng dụng nhận cần một bản contract tương thích về URI schema và tên cột.

```kotlin
import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.provider.BaseColumns

object SharedNotesContract {
    const val AUTHORITY_SUFFIX = ".sharednotes"
    const val PATH_SHARED = "shared"

    const val MIME_DIR =
        "vnd.android.cursor.dir/vnd.example.sharednote"

    const val COL_ID = BaseColumns._ID
    const val COL_TITLE = "title"
    const val COL_UPDATED_AT = "updated_at_ms"

    val ALL_COLUMNS = arrayOf(
        COL_ID, COL_TITLE, COL_UPDATED_AT
    )

    fun authority(context: Context): String =
        context.packageName + AUTHORITY_SUFFIX

    fun uri(context: Context, token: String): Uri =
        Uri.Builder()
            .scheme(ContentResolver.SCHEME_CONTENT)
            .authority(authority(context))
            .appendPath(PATH_SHARED)
            .appendPath(token)
            .build()
}
```

**Lưu ý về authority:** khi ứng dụng có application ID khác theo build flavor, code và manifest phải dùng **cùng một authority thực tế**. Không hardcode authority của debug trong code release.

## 7. Manifest: không export dữ liệu rộng ra toàn thiết bị

Một cấu hình cho trường hợp **chỉ chia sẻ sau hành động người dùng**, không cho app bất kỳ query provider:

```xml
<application ...>
    <provider
        android:name=".sharing.SharedNotesProvider"
        android:authorities="${applicationId}.sharednotes"
        android:exported="false"
        android:grantUriPermissions="true" />
</application>
```

Ý nghĩa:

- `android:authorities` phải khớp `SharedNotesContract.authority(context)`.
- `android:exported="false"`: provider **không mở truy cập chung** cho app khác như một API public.
- `android:grantUriPermissions="true"`: chủ sở hữu có thể cấp **quyền tạm thời theo URI** bằng Intent hoặc API grant.
- Không đặt `android:writePermission` công khai; toàn bộ write methods trong ví dụ sẽ từ chối.
- Không tự thêm `android:permission="android.permission.INTERNET"` để kiểm soát truy cập. Permission INTERNET không phải là quyền truy cập ghi chú.

**Quan trọng:** `grantUriPermissions=true` cho phép hệ thống grant URI trong provider theo policy cấp quyền. Nếu một provider còn có nhiều route khác, hãy cân nhắc giới hạn grant path bằng cấu hình phù hợp và đặc biệt bảo đảm các route riêng tư **không được chia sẻ nhầm**. Ví dụ an toàn nhất là provider chuyên biệt chỉ có một route chia sẻ đã kiểm soát.

### Cấu hình sai nguy hiểm

```xml
<!-- KHÔNG DÙNG cho private notes nếu chưa có permission model. -->
<provider
    android:name=".sharing.UnsafeNotesProvider"
    android:authorities="${applicationId}.notes"
    android:exported="true" />
```

Một provider exported mà không bảo vệ đầy đủ có thể tạo bề mặt truy cập ngoài app. **Không dựa vào URI khó đoán hoặc tên class nội bộ** như một biện pháp duy nhất khi provider đã mở rộng quyền.

## 8. Thiết kế snapshot: không query trực tiếp toàn bảng notes

Tạo một tập dữ liệu chia sẻ bất biến, tách biệt với note hiện hành:

```kotlin
data class SharedNoteRow(
    val rowId: Long,
    val title: String,
    val updatedAtMillis: Long
)

data class SharedSnapshot(
    val rows: List<SharedNoteRow>
)

interface SharedNotesStore {
    /**
     * Trả snapshot chỉ khi token còn hạn, chưa revoke,
     * owner/session hợp lệ; không query toàn bộ notes.
     * Hàm synchronous dành cho ContentProvider.query trên
     * Binder/background thread; không dùng blocking trên main.
     */
    fun readAuthorizedSnapshot(
        token: String
    ): SharedSnapshot?
}
```

Đây là interface riêng của ứng dụng; không phải Android SDK API có sẵn.

Một snapshot giúp phân biệt:

- **Nội dung ghi chú hiện hành trong Room:** có thể thay đổi sau khi app đối tác được cấp quyền.
- **Nội dung đã được chọn để chia sẻ:** có chủ ý, có thời hạn và chỉ chứa các cột cho phép.

Nếu sản phẩm yêu cầu app nhận luôn xem **dữ liệu mới nhất**, cần một contract live-data với bộ lọc account/resource và cơ chế re-authorization mỗi lần query. Không âm thầm đổi từ snapshot sang live DB trong khi UX vẫn nói “chỉ chia sẻ ba ghi chú được chọn”.

## 9. Lưu metadata grant và snapshot vào Room

Một schema minh họa để sống qua việc process bị hủy trong thời hạn còn lại:

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "share_grants",
    primaryKeys = ["tokenHash"],
    indices = [Index(value = ["ownerAccountId", "expiresAtMillis"])]
)
data class ShareGrantEntity(
    val tokenHash: String,
    val ownerAccountId: String,
    val sessionGeneration: Long,
    val expiresAtMillis: Long,
    val revoked: Boolean
)

@Entity(
    tableName = "share_rows",
    primaryKeys = ["tokenHash", "rowId"],
    foreignKeys = [
        ForeignKey(
            entity = ShareGrantEntity::class,
            parentColumns = ["tokenHash"],
            childColumns = ["tokenHash"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [Index(value = ["tokenHash"])]
)
data class ShareRowEntity(
    val tokenHash: String,
    val rowId: Long,
    val title: String,
    val updatedAtMillis: Long
)
```

**Vì sao `tokenHash`?** URI chứa token ngẫu nhiên; cơ sở dữ liệu có thể chỉ lưu hash của token để giảm việc để lộ token dùng trực tiếp khi trích một bản ghi DB. Đây chỉ là defense-in-depth: hash **không thay thế** URI permission, expiration và auth. Tạo token có đủ entropy; không dùng mã PIN 6 chữ số rồi hash và nghĩ đã an toàn.

Cần implementation của `SharedNotesStore` để:

- Hash token URI bằng SHA-256 hoặc cơ chế nhận diện phù hợp với token ngẫu nhiên.
- Lấy grant theo hash, kiểm tra `revoked == false`, thời gian hết hạn và session owner.
- Đọc các hàng snapshot ứng với hash, có giới hạn số hàng.
- Thực hiện kiểm tra grant và đọc hàng dưới cùng một transaction/read snapshot nhất quán khi cần.
- Nếu không có quyền, trả null hoặc một kết quả lỗi rõ, **không fallback tới các ghi chú khác**.

Không lưu các trường `body`, `accessToken`, `workManagerId` và `pendingSync` trong `share_rows` nếu contract không cho phép chia sẻ chúng.

## 10. Tạo grant từ hành động người dùng

Luồng phù hợp với Compose:

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant REP as ShareRepository
    participant DB as Room
    participant OS as Android
    participant PARTNER as App đối tác
    UI->>VM: Chọn 3 note -> Chia sẻ
    VM->>REP: createShare(scope, selectedIds)
    REP->>DB: Kiểm quyền owner, chép 3 row và grant trong transaction
    DB-->>REP: Commit snapshot + tokenHash
    REP-->>VM: content URI với random token
    VM->>OS: ACTION_VIEW, ClipData, grant read
    OS->>PARTNER: Intent có URI/quyền tạm
    PARTNER->>OS: ContentResolver.query(uri)
    OS->>REP: Provider.query -> readAuthorizedSnapshot
    REP-->>PARTNER: Cursor chỉ cột được cho phép
```

Người dùng chọn note A không đồng nghĩa được chia sẻ **mọi** note A: repository phải kiểm tra từng ID đã chọn thuộc tài khoản A và số lượng nằm trong giới hạn.

Ví dụ interface:

```kotlin
data class AccountScope(
    val accountId: String,
    val sessionGeneration: Long
)

interface ShareRepository {
    suspend fun createShareUri(
        scope: AccountScope,
        selectedNoteIds: Set<String>
    ): Uri

    suspend fun revokeAccountShares(accountId: String)
}
```

Ở implementation:

1. Nhận `scope` bất biến từ session controller đã xác thực.
2. Xác nhận số note trong khoảng `1..50`.
3. Đọc note bằng `WHERE accountId = :owner AND noteId IN (...)`, kiểm số row khớp, không lấy note của B.
4. Chỉ ánh xạ ba cột hợp đồng, không đọc rồi vô tình serialize cả entity.
5. Tạo token ngẫu nhiên khó đoán, lưu hash/expiry và snapshot rows trong transaction.
6. Bảo đảm session gate vẫn là `scope` khi commit, không tạo grant A sau logout.
7. Trả `content://.../shared/{token}` cho mã điều khiển chia sẻ.

Không lưu URI/token trong analytics, crash report hoặc notification text. URI có token là một giá trị nhạy cảm về khả năng truy cập, dù **không tự thay thế** quyền do Android cấp.

## 11. DAO đọc snapshot và kiểm soát giao dịch

Room có thể cung cấp synchronous DAO cho `ContentProvider.query`, nhưng phải tránh I/O dài và không gọi từ main thread. Một thiết kế DAO minh họa:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction

@Dao
interface ShareDao {
    @Query(
        "SELECT * FROM share_grants WHERE tokenHash = :hash LIMIT 1"
    )
    fun grant(hash: String): ShareGrantEntity?

    @Query(
        "SELECT * FROM share_rows WHERE tokenHash = :hash " +
        "ORDER BY rowId LIMIT 50"
    )
    fun rows(hash: String): List<ShareRowEntity>

    @Query(
        "UPDATE share_grants SET revoked = 1 " +
        "WHERE ownerAccountId = :accountId"
    )
    suspend fun revokeForAccount(accountId: String): Int

    @Query(
        "DELETE FROM share_grants WHERE expiresAtMillis <= :now"
    )
    suspend fun deleteExpired(now: Long): Int
}
```

DAO có thể được bọc trong repository để kiểm `expiresAtMillis`, token hash, `revoked` và session gate **dưới một transaction**, ví dụ với `RoomDatabase.runInTransaction` trong phần đọc đồng bộ. Chỉ gọi `grant()` rồi sau một khoảng lâu mới gọi `rows()` ngoài cùng transaction có thể gặp một thời điểm revoke giữa hai bước.

**Giới hạn của hai đoạn code trên:** đây là schema/DAO lõi để minh họa, **chưa** là implement đầy đủ `SharedNotesStore`. Muốn chạy cần AppDatabase, các DAO để tạo snapshot, token generator, hàm hash, clock và session gate. Quan trọng nhất là thiết kế các điều kiện chấp nhận truy cập trước khi phát Cursor, không rút gọn thành “token đúng là được”.

### Đồng hồ và TTL

`expiresAtMillis` có thể dựa trên đồng hồ wall-clock của thiết bị; đồng hồ này có thể bị chỉnh. TTL 10 phút là lớp hạn chế rủi ro, **không phải hàng rào an ninh chống thiết bị bị thao túng**. Dùng quyền URI hệ thống, revoke và auth/owner làm kiểm soát chính; với yêu cầu bảo mật cao hơn, cần chính sách phát hành snapshot chặt chẽ và sự tham gia của backend.

## 12. ContentProvider đọc một route duy nhất

Ví dụ dưới đây triển khai phần **IPC contract**. `SharedNotesStore` được cung cấp bởi lớp `Application`/dependency graph, không được tự tạo database mới mỗi lần có query.

```kotlin
import android.content.ContentProvider
import android.content.ContentValues
import android.content.UriMatcher
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri

interface SharedNotesStoreOwner {
    val sharedNotesStore: SharedNotesStore
}

class SharedNotesProvider : ContentProvider() {

    companion object {
        private const val SHARED_LIST = 1
    }

    private lateinit var matcher: UriMatcher
    private lateinit var store: SharedNotesStore

    override fun onCreate(): Boolean {
        val ctx = context ?: return false

        matcher = UriMatcher(UriMatcher.NO_MATCH).apply {
            addURI(
                SharedNotesContract.authority(ctx),
                "shared/*",
                SHARED_LIST
            )
        }

        store = (
            ctx.applicationContext as SharedNotesStoreOwner
        ).sharedNotesStore

        return true
    }

    override fun getType(uri: Uri): String? =
        if (matcher.match(uri) == SHARED_LIST) {
            SharedNotesContract.MIME_DIR
        } else {
            null
        }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?
    ): Cursor {
        if (matcher.match(uri) != SHARED_LIST) {
            throw IllegalArgumentException("Unsupported share URI")
        }

        require(
            selection == null &&
            selectionArgs == null &&
            sortOrder == null
        ) { "Filtering and sorting are not supported" }

        val allowed =
            SharedNotesContract.ALL_COLUMNS.toSet()

        val columns =
            projection?.toList()
                ?: SharedNotesContract.ALL_COLUMNS.toList()

        require(
            columns.isNotEmpty() &&
            columns.size <= allowed.size &&
            columns.toSet().size == columns.size &&
            columns.all { it in allowed }
        ) { "Unsupported projection" }

        val token = uri.pathSegments.getOrNull(1)
            ?: throw IllegalArgumentException("Missing token")

        val snapshot = store.readAuthorizedSnapshot(token)
            ?: throw SecurityException("Share is unavailable")

        // Giới hạn thêm ở biên IPC, kể cả khi store bị cấu hình sai.
        val rows = snapshot.rows.take(50)
        val cursor = MatrixCursor(
            columns.toTypedArray(),
            rows.size
        )

        rows.forEach { row ->
            cursor.addRow(
                columns.map { column ->
                    when (column) {
                        SharedNotesContract.COL_ID ->
                            row.rowId
                        SharedNotesContract.COL_TITLE ->
                            row.title
                        SharedNotesContract.COL_UPDATED_AT ->
                            row.updatedAtMillis
                        else -> error("Unexpected column")
                    }
                }
            )
        }
        return cursor
    }

    override fun insert(
        uri: Uri, values: ContentValues?
    ): Uri = throw UnsupportedOperationException(
        "This share is read-only"
    )

    override fun update(
        uri: Uri, values: ContentValues?,
        selection: String?, selectionArgs: Array<out String>?
    ): Int = throw UnsupportedOperationException(
        "This share is read-only"
    )

    override fun delete(
        uri: Uri, selection: String?,
        selectionArgs: Array<out String>?
    ): Int = throw UnsupportedOperationException(
        "This share is read-only"
    )
}
```

### Giải thích các quyết định

- `UriMatcher` chỉ nhận `shared/*`, không có `notes`, `drafts` hoặc `all`.
- `getType()` trả MIME của tập hàng có cấu trúc, không lộ tên note/token.
- `query()` kiểm tra route và projection trước khi đọc dữ liệu.
- `selection`, `selectionArgs`, `sortOrder` không hỗ trợ, nên reject rõ ràng.
- `MatrixCursor` chứa **tối đa 50 hàng đã lọc** từ snapshot; provider cũng áp giới hạn phòng vệ bằng `take(50)`, không trả Cursor trực tiếp tới bảng Room gốc.
- `insert/update/delete` luôn từ chối, kể cả khi bên gọi có thể thử qua `ContentResolver`.
- `SharedNotesStoreOwner` minh họa cách đưa dependency vào provider, **không** phải một interface SDK bắt buộc.

**Không copy nguyên ví dụ và gọi là production-ready.** Cần implement store/transaction, đảm bảo permissions và một số trường hợp Binder/size/error/test. Mã cố ý tách phần IPC dễ học khỏi backend dữ liệu để người học nhìn thấy ranh giới trách nhiệm.

## 13. Kiểu cột và Cursor contract cần ổn định

Ứng dụng nhận nhìn thấy một bảng:

```text
content URI: content://.../shared/tkn...

Cursor:
  _id            | title               | updated_at_ms
  ---------------+---------------------+---------------
  1              | Tìm hiểu Kotlin     | 1730000000000
  2              | Ôn Jetpack Compose  | 1730100000000
  3              | Thiết kế đồng bộ    | 1730200000000
```

Quy tắc:

1. `_id` dùng Long ổn định **trong snapshot**, không nhất thiết phơi bày primary key Room toàn hệ thống.
2. `title` là String; trong contract ví dụ không có null. Nếu app thực có null, document và xử lý tương ứng.
3. `updated_at_ms` là Long milliseconds since Unix epoch, **không phải giây** và không phải chuỗi theo locale.
4. Tên cột là API contract; thay tên không có migration có thể làm app nhận crash.
5. `projection=null` trả đủ cột theo thứ tự mặc định; có projection thì giữ thứ tự caller yêu cầu.
6. Đừng thêm cột `body` hoặc `accountId` chỉ vì chúng tồn tại trong Room.

Với một contract dùng giữa hai nhóm phát triển, hãy phát hành tài liệu schema, MIME, ví dụ input/output, phiên bản API và cách xử lý lỗi. Có thể version path như `/v1/shared/{token}` khi cần thay đổi không tương thích, nhưng phải sửa đồng bộ `UriMatcher` và contract.

## 14. Tạo URI ngẫu nhiên và giữ snapshot có giới hạn

Dùng UUID v4 hoặc token CSPRNG để URI khó đoán. Một đoạn code minh họa:

```kotlin
import java.util.UUID

fun newOpaqueShareToken(): String =
    UUID.randomUUID().toString()
```

Một UUID v4 có entropy lớn cho tình huống demo nhưng **không được coi là credential duy nhất**. Android permission và kiểm soát grant/owner/expiry vẫn cần.

Ví dụ trình tự từ ViewModel:

```kotlin
class ShareNotesViewModel(
    private val repository: ShareRepository,
    private val sessions: SessionController
) : ViewModel() {

    suspend fun createShare(
        selectedNoteIds: Set<String>
    ): Uri {
        val active = sessions.state.value
            as? SessionState.Active
            ?: error("Chưa có phiên đăng nhập")

        return repository.createShareUri(
            scope = active.scope,
            selectedNoteIds = selectedNoteIds
        )
    }
}
```

Đoạn này giả định lớp `SessionController`, `SessionState`, `ViewModel` và các import đã được khai báo. Ở app thật gọi suspend function từ event coroutine phù hợp; **không gọi trực tiếp trong body Composable**. Repository còn phải xác thực session gate trong transaction tạo grant, vì session có thể đổi sau khi ViewModel đọc `state.value`.

**Một quy tắc tránh race:** nếu user vừa bấm Share A mà chuyển sang B trong lúc snapshot được tạo, transaction của A phải từ chối hoặc bị revoke trước khi URI được mở. Không chụp owner từ `currentAccount` **sau khi** đã await Room.

## 15. Gửi intent cấp quyền đọc tạm thời

Sau khi snapshot đã commit, app tạo Intent. Custom structured provider thường phù hợp với app nhận đã tích hợp contract; dùng `ACTION_VIEW` cho URI có MIME mà app nhận đăng ký xử lý.

```kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.net.Uri

fun launchStructuredShare(
    context: Context,
    uri: Uri
) {
    val view = Intent(Intent.ACTION_VIEW).apply {
        setDataAndType(
            uri,
            SharedNotesContract.MIME_DIR
        )
        clipData = ClipData.newUri(
            context.contentResolver,
            "Shared note rows",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(
            view,
            "Chọn ứng dụng nhận danh sách"
        )
    )
}
```

**Lưu ý:** ví dụ giả định được gọi trong ngữ cảnh Activity; nếu dùng application context ngoài Activity, cần xử lý task flags phù hợp với Android. Gửi intent từ Activity và xử lý lỗi không có ứng dụng tương thích là cách UX thường phù hợp hơn.

### Vì sao thêm ClipData?

Gắn URI vào `data`, đồng thời `ClipData` và cờ read giúp cơ chế truyền quyền URI qua Intent được rõ ràng, nhất là khi ứng dụng dùng chooser/forwarding và các cách giải quyết intent. Điều quan trọng là **URI phải thuộc danh sách URI được grant** và receiver cần được hệ thống cấp quyền tương ứng.

**Không nhầm `EXTRA_TEXT` chứa URI String với một URI grant.** Gửi chuỗi `content://...` trong text không tự tạo quyền Binder cho app nhận. Gửi nguyên token trong log/text cũng làm tăng bề mặt lộ thông tin.

## 16. Ứng dụng nhận phải biết custom MIME type

Một ứng dụng đối tác có thể đăng ký xử lý:

```xml
<activity
    android:name=".importing.SharedNotesReceiverActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <data
            android:scheme="content"
            android:mimeType="vnd.android.cursor.dir/vnd.example.sharednote" />
    </intent-filter>
</activity>
```

`android:exported="true"` ở đây áp dụng cho **Activity nhận intent** có `intent-filter`, **khác** provider private bên gửi. Bên nhận vẫn phải:

- Kiểm tra URI scheme là `content`, MIME và contract mình hiểu.
- Không giả định mọi URI có MIME đó đều đáng tin; bên gửi khác cũng có thể tạo provider cùng MIME.
- Xử lý dữ liệu như input không đáng tin: giới hạn độ dài title, số hàng, hiển thị bằng component escape đúng, không diễn giải title thành SQL/HTML/script.
- Nếu cần xác thực danh tính ứng dụng gửi, xác định authority/package/signature theo một trust policy riêng và hiểu giới hạn việc tự kiểm tra URI.
- Không có quyền tự động truy cập mọi nội dung của app gửi, chỉ được dùng URI đã grant.

**MIME type là mô tả định dạng, không phải bằng chứng xuất xứ hay chữ ký số.**

## 17. Bên nhận đọc dữ liệu với ContentResolver.query

Code mẫu phía app đối tác:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.BaseColumns
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class ImportedNoteSummary(
    val id: Long,
    val title: String,
    val updatedAtMillis: Long
)

suspend fun readSharedNotes(
    resolver: ContentResolver,
    uri: Uri
): List<ImportedNoteSummary> = withContext(Dispatchers.IO) {
    require(uri.scheme == ContentResolver.SCHEME_CONTENT)

    val projection = arrayOf(
        BaseColumns._ID,
        "title",
        "updated_at_ms"
    )

    val cursor = resolver.query(
        uri,
        projection,
        null,
        null,
        null
    ) ?: return@withContext emptyList()

    cursor.use { rows ->
        val idCol = rows.getColumnIndexOrThrow(BaseColumns._ID)
        val titleCol = rows.getColumnIndexOrThrow("title")
        val timeCol = rows.getColumnIndexOrThrow("updated_at_ms")

        val result = mutableListOf<ImportedNoteSummary>()
        while (rows.moveToNext()) {
            if (result.size >= 50) break

            result += ImportedNoteSummary(
                id = rows.getLong(idCol),
                title = rows.getString(titleCol)
                    ?: "",
                updatedAtMillis = rows.getLong(timeCol)
            )
        }
        result
    }
}
```

**Cẩn thận:** code receiver không xử lý hết các exception. Trong app thật nên bắt `SecurityException` khi grant đã hết/revoked, `IllegalArgumentException` nếu contract sai, lỗi transport/Binder/provider không sẵn sàng, và hiển thị “Nguồn chia sẻ không còn truy cập được”. Đừng coi mọi exception là danh sách trống rồi báo đã nhập thành công.

Giới hạn 50 hàng ở bên nhận là lớp bảo vệ **input từ một provider bất kỳ**; provider bên gửi cũng phải có giới hạn riêng.

### Không thực hiện query nặng trên main thread

`ContentResolver.query()` là thao tác IPC có thể blocking; đọc trên `Dispatchers.IO` hoặc coroutine background phù hợp, đóng `Cursor` bằng `use`. App gửi cũng phải tránh thực hiện database query tốn thời gian hoặc gọi network trong `ContentProvider.query()`.

## 18. Temporary URI grant khác quyền truy cập vĩnh viễn

Trong mô hình ví dụ:

- `exported=false` ngăn mở provider chung.
- Intent kèm `FLAG_GRANT_READ_URI_PERMISSION` trao quyền đọc **URI được nêu** cho ứng dụng nhận theo vòng đời do Android quản lý.
- `ClipData` giúp định danh URI được cấp quyền.
- Permission grant **có phạm vi và vòng đời**, không nên được giả định tồn tại vĩnh viễn sau khi Activity/job nhận kết thúc.
- Provider vẫn kiểm tra token TTL/owner/revoked mỗi query.
- Khi hết hạn, app nhận cần xin người dùng tạo lần chia sẻ mới.

**Không gọi `takePersistableUriPermission()` và mong nó hoạt động với mọi ContentProvider tự viết.** Quyền persistable URI được cấp theo cơ chế phù hợp, thường gặp với SAF/DocumentsProvider; URI grant tạm từ custom provider không mặc định persist được.

### Nếu app nhận cần dữ liệu lâu dài?

Có thể:

1. Đọc snapshot ngay trong thời gian còn được phép.
2. Copy các hàng được phép vào kho riêng của app nhận sau khi người dùng đồng ý.
3. Giữ provenance/time và chính sách riêng tư của bên nhận.

Việc revoke URI về sau **không thể xóa bản sao bên nhận đã lưu**. Đây là giới hạn tự nhiên của chia sẻ dữ liệu, phải phản ánh trong UX/điều khoản khi dữ liệu nhạy cảm.

## 19. Grant quyền đúng đối tượng, không dựa vào package name mù quáng

Nếu chỉ có một đối tác đáng tin, app có thể hướng Intent tới package xác định:

```kotlin
val partnerView = Intent(Intent.ACTION_VIEW).apply {
    setDataAndType(uri, SharedNotesContract.MIME_DIR)
    setPackage("com.example.partner")
    clipData = ClipData.newUri(
        context.contentResolver,
        "Shared notes",
        uri
    )
    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
```

`setPackage` chỉ **giới hạn cách hệ thống resolve Intent theo tên package**, không chứng minh app nhận là đối tác hợp pháp hoặc vẫn do đúng nhà phát triển phát hành. Nếu tích hợp B2B chặt chẽ, xem xét xác minh signing identity, quản trị package allowlist và chính sách cập nhật, không dựa vào một String package name tự nhập.

Nếu dùng `grantUriPermission(packageName, uri, flags)` để cấp trực tiếp, phải chỉ cấp cho app đã xác thực danh tính, theo dõi revoke rõ ràng và không cấp rộng nhiều URI. Với share sheet do người dùng chủ động chọn, sử dụng Intent flags thường dễ quản lý hơn.

**Không dùng `FLAG_GRANT_WRITE_URI_PERMISSION`** trong use case chỉ đọc.

## 20. Hủy quyền, hết hạn và giới hạn của việc thu hồi

Khi hết hạn hoặc người dùng chọn “Ngừng chia sẻ”:

1. Repository đánh dấu `revoked=true` trong Room, hoặc xóa snapshot grant.
2. Nếu ứng dụng đã cấp permission bằng cơ chế Android và còn quản lý URI đó, có thể gọi `revokeUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)` theo quyền của chủ provider.
3. Xóa snapshot/rows theo chính sách lưu trữ và cleanup.
4. UI hiển thị chia sẻ đã hết hạn; yêu cầu tạo link/URI mới khi chia sẻ lại.
5. App nhận nếu query lại phải nhận thông báo không truy cập được.

Ví dụ ở Activity/controller:

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun revokeShareReadPermission(
    context: Context,
    uri: Uri
) {
    context.revokeUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
}
```

**Điểm quan trọng:** quyền Android có thể kết thúc theo vòng đời, nhưng provider **không được chỉ dựa vào** việc grant “chắc đã hết”. Token bị revoke/expired phải được kiểm tra tại `query()`.

Một bản sao đã được app nhận đọc/xuất ra tệp không thể thu hồi chỉ bằng `revokeUriPermission`. Nếu yêu cầu chỉ xem mà không được sao chép, cần xem lại kiến trúc/chính sách; việc đưa dữ liệu tới thiết bị/app khác vốn không thể bảo đảm ngăn sao chép tuyệt đối.

## 21. Cô lập tài khoản A/B tại repository và provider

Trong ứng dụng nhiều tài khoản, những sai lầm dễ xảy ra:

- Share grant được tạo ở A, nhưng sau await query lại lấy `currentAccountId=B` và gắn notes A sang B.
- App B nhìn thấy note ID 42 của A vì SQL chỉ có `WHERE noteId=42`.
- Khi logout A, token snapshot A vẫn còn hợp lệ cho đến TTL dù chính sách yêu cầu thu hồi ngay.
- WorkManager vẫn ghi dữ liệu A vào Room sau logout, rồi snapshot provider đọc nhầm.
- URI/token của A được lưu như preference toàn app và xuất hiện khi B bấm Share.

Thiết kế an toàn:

```text
ShareGrant:
  tokenHash
  ownerAccountId = A
  sessionGeneration = 41
  expiresAt
  revoked

ShareRows:
  tokenHash
  rowId (local-to-share)
  title
  updated_at_ms

Current session gate:
  Active(B,42) => A/41 không hợp lệ

Provider query(A/41 token):
  Android read grant có thể còn
  nhưng repository từ chối vì session owner không còn hợp lệ
```

**Không chỉ lọc account khi tạo snapshot:** phải định nghĩa rõ chính sách hiệu lực của một share khi account logout. Nếu lựa chọn “chia sẻ đã tạo vẫn truy cập tới khi hết hạn”, đó là **quyết định sản phẩm khác** và phải được thông báo; bài này chọn revoke khi rời phiên để bảo vệ thiết bị dùng chung.

## 22. Race giữa share, logout và query đến muộn

Xét chuỗi:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as SessionController
    participant DB as Room
    participant P as Provider
    participant R as App đối tác
    U->>S: Chia sẻ 3 note A/gen41
    S->>DB: Tạo grant + snapshot A/gen41
    S-->>R: Intent grant URI đọc
    U->>S: Đăng xuất A
    S->>DB: Transaction invalidate session/grants A
    R->>P: query URI A (muộn)
    P->>DB: Kiểm grant + session trong read transaction
    DB-->>P: Không hợp lệ
    P-->>R: SecurityException / unavailable
```

Để đảm bảo ranh giới database:

- Tạo share grant kiểm session trong transaction **cùng lúc insert snapshot**.
- Logout/invalidate cập nhật session gate + grant status bằng transaction Room.
- `readAuthorizedSnapshot` kiểm grant/expiry/owner và đọc snapshot trong transaction nhất quán.
- Nếu query **đã kết thúc và dữ liệu đã được trao** trước logout, không thể “lấy lại” các rows đã rời provider. Chỉ có thể chặn các lần truy cập sau thời điểm revoke commit.
- Nếu client giữ Cursor đã nhận và đọc nó sau khi logout, **MatrixCursor chứa bản sao dữ liệu**; revoke không thể thu hồi bytes đã phát. Vì vậy cần giải thích giới hạn này thay vì hứa bảo mật tuyệt đối theo từng nanosecond.

**Đơn vị kiểm soát là lúc quyết định query/trao dữ liệu**, không phải thời điểm người dùng quyết định chuyển account ở phía UI mà chưa commit điều kiện vào DB.

## 23. Tránh SQL injection và lọt dữ liệu qua projection/selection

Một anti-pattern:

```kotlin
// KHÔNG LÀM: ghép selection/sortOrder từ app khác
// vào SQL rồi mở toàn bảng.
val sql = "SELECT " + projection!!.joinToString(",") +
    " FROM notes WHERE " + selection +
    " ORDER BY " + sortOrder
```

Đây là nguy cơ SQL injection, query nặng, đọc cột không được phép và bỏ điều kiện account.

**Trong thiết kế snapshot này, giải pháp đơn giản nhất:** không hỗ trợ selection/sort tùy ý; chỉ nhận projection thuộc allowlist ba cột và lấy dữ liệu từ bảng `share_rows` đã giới hạn.

Nếu cần filter/sort cấu trúc thật:

1. Định nghĩa **các filter được cho phép** trong contract, ví dụ `sort=updated_desc` hoặc `only_recent=true`.
2. Parse thành enum/giá trị đã validate, không ghép SQL string thô từ tham số ngoài.
3. Dùng SQL query cố định/parameter binding trong Room, kèm predicate owner.
4. Giới hạn số dòng và chi phí truy vấn.
5. Test input dài, cột lạ, sorting sai, selection injection và đòi đọc account khác.

**Dù provider không exported**, app đã được grant URI vẫn là đầu vào **không đáng tin**. Một app đối tác có bug/bị xâm nhập có thể gửi projection và selection ngoài contract.

## 24. Chỉ export dữ liệu đã được xem là có thể chia sẻ

Ngay cả `title` cũng có thể chứa thông tin nhạy cảm: “Mã khôi phục tài khoản”, “Bệnh án”, “Kế hoạch cá nhân”. App phải cho người dùng xem trước chính xác các dòng/cột được đưa ra, không chỉ một nút “Chia sẻ tất cả”.

Gợi ý UX:

- Màn xem trước 3 ghi chú, hiển thị tên ứng dụng nhận khi biết.
- Chọn rõ “Chỉ chia sẻ tiêu đề và thời gian sửa”, không lén thêm body.
- Chỉ chia sẻ theo một lần hành động; nếu cần auto-share liên tục, yêu cầu permission model riêng.
- Có nhãn thời hạn: “Ứng dụng nhận có thể đọc dữ liệu được cấp trong thời gian giới hạn”.
- Không hứa revoke sẽ xóa dữ liệu đã được app nhận copy.
- Nếu không có ứng dụng hỗ trợ MIME/contract, gợi ý export CSV/PDF an toàn thay vì silent failure.

**Không để selection từ màn Compose là nguồn quyền cuối**: repository còn phải kiểm tra note đã chọn thuộc owner và session vẫn hợp lệ.

## 25. ContentProvider có đồng nghĩa stream/file không?

`ContentProvider` cũng có thể hỗ trợ `openFile` hoặc `openAssetFile`, nhưng use case hiện tại chỉ cần `query`. Với file lớn, nên cân nhắc `FileProvider` hoặc một provider chuyên stream.

Không nên:

- Đóng gói hàng trăm MB PDF vào một cột `Cursor`.
- Đưa toàn bộ nội dung note lớn/ảnh Base64 vào `MatrixCursor`.
- Giữ hàng nghìn object trong RAM khi có thể xuất file/stream có kiểm soát.
- Mở đường dẫn `file://` cho app bên ngoài đọc trực tiếp.
- Cấp URI file rộng hơn file được người dùng chọn.

Một bảng Cursor phù hợp để truyền **metadata có cấu trúc**, không phải container vạn năng cho mọi loại dữ liệu.

## 26. Giới hạn Binder, số hàng và hiệu năng

`ContentResolver.query` đi qua cơ chế Binder/IPC, vì thế thiết kế cần chú ý dữ liệu lớn và latency.

Biện pháp:

- Giới hạn 50 hàng như contract, tránh hàng trăm nghìn bản ghi.
- Chỉ ba cột cho phép, không đưa BLOB ảnh/video.
- Trả dữ liệu dưới dạng Cursor và đóng ở client; nếu lớn, xem xét API phân trang/stream chuyên biệt.
- `query` không tải ảnh từ mạng, không chờ sync WorkManager hoàn tất.
- Có index Room cho `share_rows.tokenHash` và grant owner/expiry.
- Không để `ContentProvider.query` mở một transaction SQLite kéo dài vì tác vụ I/O mạng.
- Không log toàn bộ Cursor hoặc token.
- Xử lý thiết bị ít RAM và phía app nhận ngừng giữa chừng.

`MatrixCursor` tạo nội dung đã materialize trong RAM. Với vài chục hàng ngắn thì dễ hiểu và đủ dùng; nếu cần dữ liệu cấu trúc lớn, thiết kế Cursor backed by database truy vấn đã giới hạn hoặc một định dạng file tiêu chuẩn cho tiêu thụ dạng batch.

## 27. Threading và lifecycle của ContentProvider

`ContentProvider.onCreate()` được hệ thống gọi khi provider được khởi tạo, có thể trước Activity đầu tiên. Vì vậy:

- Không phụ thuộc Activity đã mở hoặc ViewModel đã tạo.
- Dependency graph của app phải sẵn sàng cho provider, hoặc provider phải có cách khởi tạo an toàn, có kiểm soát.
- Không đọc `currentAccountId` từ UI state chưa có; repository kiểm tra session gate bền vững.
- `query` là phương thức đồng bộ có thể được gọi đồng thời bởi nhiều thread qua Binder; store phải thread-safe và transaction rõ ràng.
- Không chạy `runBlocking` trên main thread để đợi network hoặc Room I/O.
- Giao diện nhận dùng background dispatcher vì `ContentResolver.query` có thể block.
- Nếu provider process bị kết thúc rồi khởi tạo lại, grant/snapshot còn sống theo policy phải đọc được từ Room thay vì chỉ từ một `mutableMapOf` RAM.

Lưu ý `SharedNotesStoreOwner` trong ví dụ là cách cung cấp dependency. Nếu `Application` chưa implements interface đó hoặc DI không khởi tạo kịp, provider không hoạt động; phải kiểm thử startup không qua Activity.

## 28. Process death, revoke và dữ liệu snapshot bền vững

Bảng hành vi:

| Tình huống | Kỳ vọng |
|---|---|
| User tạo share rồi app gửi bị kill | Snapshot/grant đã commit ở Room có thể còn trong TTL; Android URI grant phụ thuộc vòng đời intent/receiver, không được tự giả định sống mãi. |
| User logout A | Session gate và grant A bị invalidate; truy cập mới bị từ chối. |
| App đối tác query sau TTL | Provider từ chối, không trả dữ liệu default của account hiện tại. |
| Android khôi phục Activity A từ saved state | Kiểm tra session hợp lệ trước khi tạo grant mới; không tự phục hồi quyền từ URI cũ. |
| User đã copy dữ liệu vào app đối tác | Dữ liệu đã copy nằm ngoài khả năng revoke của provider. |
| User đổi từ A sang B | Không trỏ token A vào snapshot B, không dùng cùng note ID để lấp dữ liệu. |
| Share snapshot trước khi note đổi | Snapshot vẫn là dữ liệu tại lúc tạo, trừ khi bị revoke theo policy. |

Việc đăng xuất đồng bộ nhiều nơi (auth, Room, file, work) không phải một transaction phân tán. UI nên ẩn dữ liệu cũ ngay; DB commit invalidation là hàng rào cho các query sau; cleanup khác có thể đối soát và retry.

## 29. Quyền signature cho đối tác cố định: một mô hình khác

Nếu nhà phát triển kiểm soát **cả hai ứng dụng** cùng signing certificate và cần hợp tác lâu dài, có thể dùng custom permission cấp `protectionLevel="signature"`, kết hợp exported provider và kiểm tra quyền:

```xml
<permission
    android:name="com.example.notes.permission.READ_SHARED_NOTES"
    android:protectionLevel="signature" />

<application ...>
    <provider
        android:name=".sharing.TrustedPartnerProvider"
        android:authorities="${applicationId}.trustednotes"
        android:exported="true"
        android:readPermission=
            "com.example.notes.permission.READ_SHARED_NOTES" />
</application>
```

Ứng dụng nhận được ký phù hợp khai báo `uses-permission` tương ứng. Đây là **mô hình tin cậy riêng**, không phải code mẫu thay thế trực tiếp cho provider share tạm ở mục 7.

So sánh:

| Mô hình | Phù hợp với | Cần chú ý |
|---|---|---|
| `exported=false` + URI read grant | User chọn dữ liệu cụ thể rồi cấp tạm cho app nhận. | Kiểm URI, TTL, revoke, không cho write. |
| `exported=true` + signature permission | Các ứng dụng tin cậy có cùng điều kiện chữ ký. | Permission phải thực sự được khai báo/áp dụng; query vẫn hạn chế owner/scope. |
| Exported public không permission | Dữ liệu công khai thật sự theo contract. | Không dùng cho ghi chú private hoặc row nhạy cảm. |

Không tự coi permission `normal` do app khai báo là tương đương quyền signature. Nếu API có nhiều mức quyền, cần phân loại read/write rõ và áp dụng cả ở manifest lẫn implementation.

## 30. So sánh với FileProvider và Storage Access Framework

| Tiêu chí | Custom ContentProvider | FileProvider | SAF/DocumentsProvider |
|---|---|---|---|
| Dữ liệu | Hàng/cột, CRUD có contract, hoặc stream nếu implement. | Chia sẻ URI của file đã có. | File/tài liệu người dùng chọn qua system UI. |
| Ứng dụng nhận | Phải biết schema/MIME custom khi dùng Cursor. | Nhiều app đã hiểu ảnh/PDF/CSV. | App dùng API mở/lưu tài liệu tiêu chuẩn. |
| Quyền | Manifest permission và/hoặc URI grants. | URI read/write grant có kiểm soát. | Grants do system picker cấp theo contract; một số quyền persistable. |
| Lưu trữ | Room/repository hoặc backend được provider bọc. | File nội bộ được chọn qua path mapping. | Provider tài liệu và URI. |
| Trường hợp tốt | App đối tác nhận các bản ghi cấu trúc. | Xuất CSV/PDF/ảnh để chia sẻ rộng. | Chọn file nguồn/đích và truy cập tài liệu theo user. |

Ví dụ: nếu nhóm chỉ cần gửi ba tiêu đề cho một app bảng tính bất kỳ, cách dễ tương thích là tạo **CSV** trong cache riêng, chia sẻ bằng `FileProvider`, và cấp URI read. Còn nếu app đối tác muốn query các cột theo schema ổn định, ContentProvider phù hợp.

**Không tự viết provider chỉ để thay FileProvider chuẩn khi mục tiêu là chia sẻ một tệp.**

## 31. Xử lý lỗi với contract rõ ràng

Dữ liệu riêng tư không nên phát ngược lại trong thông báo lỗi.

| Lỗi | Phía provider | Phía app nhận |
|---|---|---|
| URI không có route | `IllegalArgumentException` hoặc lỗi unsupported rõ. | Báo nguồn không hỗ trợ, không fallback query toàn DB. |
| Projection chứa cột `body` | Từ chối, không “âm thầm trả thêm body”. | Cập nhật contract/phiên bản app nhận. |
| Token hết hạn/revoked | `SecurityException` hoặc trạng thái unavailable theo contract. | Yêu cầu người dùng chia sẻ lại. |
| Không có Android URI grant | Hệ thống có thể từ chối truy cập trước khi provider xử lý. | Không retry bằng quyền rộng hơn; xin lại user-initiated share. |
| Snapshot đã bị xóa | Từ chối hoặc trả trạng thái not found theo contract. | Phân biệt với snapshot hợp lệ chứa 0 hàng. |
| Provider chưa sẵn sàng/DB I/O lỗi | Báo lỗi và log đã redact. | Cho thử lại khi hợp lệ, không coi “nhập thành công”. |
| App nhận không hỗ trợ MIME | Không có handler thích hợp. | Hiển thị lựa chọn khác như CSV/PDF. |

Không nên gọi `emptyCursor` cho mọi lỗi security: nó làm app nhận không phân biệt “không có hàng” với “không có quyền”. Trong contract bài học, snapshot được tạo từ `1..50` note nên kết quả 0 hàng thường là tình huống cần kiểm tra, không phải mặc định của lỗi permission.

## 32. Test unit: contract, projection và mapping

Có thể tách hàm chọn cột để test không cần Android framework:

```kotlin
data class ShareProjection(
    val columns: List<String>
)

fun checkProjection(
    requested: List<String>?,
    allowed: List<String>
): ShareProjection {
    val result = requested ?: allowed

    require(result.isNotEmpty())
    require(result.size <= allowed.size)
    require(result.distinct().size == result.size)
    require(result.all { it in allowed })

    return ShareProjection(result)
}
```

Test:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class ShareProjectionTest {
    private val allowed =
        listOf("_id", "title", "updated_at_ms")

    @Test
    fun nullProjectionUsesDocumentedColumns() {
        val p = checkProjection(null, allowed)
        assertEquals(allowed, p.columns)
    }

    @Test
    fun titleOnlyProjectionIsAllowed() {
        val p = checkProjection(listOf("title"), allowed)
        assertEquals(listOf("title"), p.columns)
    }

    @Test
    fun bodyIsNeverAllowed() {
        assertThrows(IllegalArgumentException::class.java) {
            checkProjection(listOf("title", "body"), allowed)
        }
    }

    @Test
    fun duplicateColumnsAreRejected() {
        assertThrows(IllegalArgumentException::class.java) {
            checkProjection(listOf("title", "title"), allowed)
        }
    }
}
```

Những test này chỉ chứng minh **quy tắc projection**, chưa chứng minh manifest permission, Room ownership, Android grant hay Binder. Dùng test instrumentation/host Android phù hợp cho những điều đó.

Ví dụ `assertThrows` dùng API của JUnit 4.13 trở lên; nếu project dùng bản khác, chọn assertion/runner tương ứng. Không cần thêm quyền Android chỉ để chạy unit test cho hàm projection thuần Kotlin.

## 33. Test ContentProvider.query với snapshot giả

Một test Android có thể tạo fake `SharedNotesStore` và provider được khởi tạo bằng `ProviderTestRule` hoặc test infrastructure phù hợp:

```text
GIVEN snapshot token T có 3 hàng A đã phê duyệt
WHEN query(T, projection=["title","_id"])
THEN Cursor có đúng 2 cột, đúng thứ tự, 3 hàng
AND không có "body", "accountId", "accessToken"

WHEN query(T, projection=["body"])
THEN bị từ chối

WHEN query(T, selection="1=1")
THEN bị từ chối

WHEN insert/update/delete(T)
THEN bị từ chối

WHEN query(T đã revoked/hết TTL)
THEN bị từ chối
```

**Quan trọng:** fake store chỉ kiểm `query contract`. Để khẳng định cách ly account và revoke bền vững, test bằng **Room thật** với bảng share grant/rows và session gate.

### AndroidX test provider

Có thể dùng thư viện AndroidX Test với `ProviderTestRule` trong môi trường mà phiên bản AndroidX của dự án hỗ trợ. Test factory phải inject fake store thay vì vô tình mở Room production. Nếu phụ thuộc cụ thể khác nhau, giữ mục tiêu test như bảng trên và cấu hình lifecycle provider phù hợp, không sao chép fragment mà bỏ qua setup.

## 34. Test permission thực sự bằng **hai ứng dụng**

Đây là kiểm thử bảo mật quan trọng mà unit test một app không thể thay thế.

Chuẩn bị:

- **App A (provider):** có ba note đã chọn, thêm một note chưa chọn và một note của account B.
- **App R (receiver):** một ứng dụng Android test có package riêng và không có signature permission đặc biệt.
- Cả hai cài trên emulator/device, dùng manifest thực và build type phù hợp.

Các ca cần assert:

1. App R tự đoán URI `content://authority/shared/random` nhưng **chưa có grant** → không đọc được.
2. App A tạo token T, gửi `ACTION_VIEW` với read flag/ClipData → App R đọc được đúng ba hàng.
3. App R gọi `query` với cột `body` → provider từ chối.
4. App R gọi `insert/update/delete` → bị từ chối.
5. App R cố dùng URI route ngoài `shared/*` → không có dữ liệu/private route.
6. Khi token T hết hạn, truy vấn lại không còn được phép ở tầng nghiệp vụ.
7. App A logout/chuyển account → truy vấn T bị từ chối nếu policy revoke-on-switch.
8. App R không thể dùng grant cho T để query toàn bộ bảng notes hoặc token T2 không được grant.
9. App R không thể dùng `FLAG_GRANT_WRITE_URI_PERMISSION` do tự gắn để đạt quyền ghi.
10. App R đã copy một số title trước revoke → xác nhận **bản sao đó vẫn nằm ở R**, và UX không được hứa có thể xóa từ xa.

Một instrumentation test chỉ chạy trong app A thường có quyền của **cùng UID**, vì vậy có thể đọc provider dù chưa nhận grant. Nó **không chứng minh** Android chặn truy cập từ một UID khác. Bài test hai app mới kiểm soát được ranh giới này.

## 35. Test logout và query đến muộn bằng Room

Kịch bản:

```mermaid
sequenceDiagram
    participant T as Test
    participant DB as Room
    participant P as Provider
    T->>DB: Active A/gen41, tạo grant T1
    T->>P: Bắt đầu query T1 (có điều khiển)
    T->>DB: Logout A: invalidate session/grant
    T->>P: Query mới T1
    P->>DB: Kiểm token/grant/session
    DB-->>P: Invalid
    P-->>T: Không phát Cursor dữ liệu
```

Tách ba assertion:

- **Trước logout:** cùng token và grant hợp lệ đọc được snapshot ba hàng.
- **Sau transaction logout commit:** query mới không thể lấy hàng cũ.
- **Query đã hoàn tất trước logout:** nếu một Cursor/bản copy đã được phát, không khẳng định có thể thu hồi bytes.

Cần test thêm A → B → A với `sessionGeneration` mới: grant của A/gen41 không tự sống lại chỉ vì A đăng nhập lại ở gen43.

**Không chỉ dựa vào một cờ `isLoggedIn` trong Activity**: provider có thể được gọi khi Activity không chạy, nên nguồn session gate phải được xác minh tại repository/DB.

## 36. Bảo mật dữ liệu ở các hệ thống liên quan

Tuy bài học tập trung vào provider, ứng dụng Android còn có Room, WorkManager và token:

- **Room:** nguồn ghi chú được filter theo account; không đưa DAO `allNotes()` ra provider.
- **ViewModel/Compose:** UI chỉ gửi selection đã xác thực; không giữ token share trong `SavedStateHandle` nếu không có lý do và policy.
- **DataStore:** có thể lưu preference “cho phép chia sẻ tóm tắt”, nhưng không được dùng preference này để cấp quyền tự động cho mọi note.
- **WorkManager:** có thể dọn các grant hết hạn hoặc snapshot cũ; worker phải kiểm owner nếu thao tác theo account.
- **HTTP:** nếu note sync về trong lúc tạo share, snapshot/transaction phải có semantics nhất quán.
- **File cache:** nếu app chọn CSV/FileProvider, đường dẫn cache và URI permission cũng cần scope/TTL/cleanup.
- **Backup:** share grants/tokens trên đĩa có thể xuất hiện trong backup nếu không loại trừ; cần cân nhắc không backup snapshot nhạy cảm và chính sách restore.
- **Logs/analytics:** không ghi token share, URI đầy đủ, title hoặc danh sách note được chọn nếu không có yêu cầu và biện pháp bảo vệ.

Token trên URI là một vật có thể được ghi lại ở log nếu developer log intent. Dù Android grant còn là điều kiện nữa, hãy đối xử với token như **định danh nhạy cảm** và không công bố trong telemetry.

## 37. Những lỗi thiết kế phổ biến

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| App bất kỳ query toàn bộ note | `exported=true` không bảo vệ hoặc route `/notes` rộng. | Dùng provider private + URI grant, contract chỉ snapshot được chọn. |
| Provider trả cả `body` dù UI chỉ chọn title | Mapping từ Room entity toàn bộ. | DTO snapshot chỉ có cột cho phép, allowlist projection. |
| URI gửi trong EXTRA_TEXT nhưng receiver không đọc được | Chuỗi URI không mang grant tự động. | Đưa vào data/ClipData và `FLAG_GRANT_READ_URI_PERMISSION`. |
| Người nhận gọi `takePersistableUriPermission` thất bại | Custom grant tạm không phải SAF persistable grant. | Import/copy khi còn quyền hoặc thiết kế SAF nếu cần lâu dài. |
| B thấy note A cùng noteId | Share repository query thiếu account predicate. | Kiểm owner trong transaction; composite PK. |
| Logout rồi URI cũ vẫn đọc được | Không revoke grant/không kiểm session, chỉ dựa vào Activity. | Grant TTL/revoked + session gate tại mỗi query. |
| Tưởng revoke xóa dữ liệu bên đối tác | Dữ liệu đã copy rời khỏi provider. | UX và policy nêu rõ giới hạn chia sẻ. |
| Projection lạ truy cập private column | Ghép SQL trực tiếp từ projection/selection. | Cột allowlist, filter enum/SQL cố định. |
| App nhận không thấy mục Chia sẻ | Không có app xử lý MIME custom/intent action. | Tích hợp rõ receiver hoặc export CSV/FileProvider. |
| Query làm app lag | I/O blocking trên main, Cursor quá lớn. | Giới hạn số row, chạy background và query nhẹ. |
| Provider crash khi Activity chưa mở | DI chỉ khởi tạo trong Activity. | Bootstrap qua Application/lazy an toàn. |
| Cùng một provider có route private được grant nhầm | Cấp quyền quá rộng và không phân route. | Provider chia sẻ riêng, restrict grant paths, test từ UID khác. |
| File backup khôi phục token share cũ | Snapshot/grant không có policy backup/expiry/owner. | Loại trừ/revalidate sau restore, revoke theo session. |
| Test pass nhưng app khác vẫn đọc được | Test chạy cùng UID nên không kiểm quyền hệ thống. | Test hai app/UID với manifest thật. |
| UI hiển thị “đã ngừng chia sẻ hoàn toàn” | Không xét bản sao dữ liệu đã nhận. | Thông báo giới hạn thu hồi ngay khi user chia sẻ. |
| Bên nhận tạo SQL từ title | Dữ liệu nhận là input không đáng tin. | Chuẩn hóa/escape và dùng parameter binding bên receiver. |

## 38. Bài tập thực hành

### Bài 1 — Chọn giải pháp chia sẻ

Với bốn yêu cầu: (A) app đối tác cần query 3 cột của 20 note, (B) gửi PDF cho bất kỳ trình xem, (C) người dùng chọn thư mục xuất qua system UI, (D) xem note trên laptop khác, hãy chọn ContentProvider, FileProvider, SAF hoặc backend và giải thích.

### Bài 2 — Thiết kế contract

Viết authority, path URI, MIME directory và ba cột `_id/title/updated_at_ms` cho provider chỉ đọc. Nêu kiểu và đơn vị của `updated_at_ms`, cùng hành vi khi `projection=null`.

### Bài 3 — Kiểm tra manifest

Một provider ghi chú có `android:exported="true"` và không có permission. Nó trả mọi dòng trong bảng notes. Hãy nêu rủi ro và thiết kế lại bằng URI grant giới hạn.

### Bài 4 — Cấp quyền đọc

Một developer chỉ gọi `Intent.EXTRA_TEXT` chứa chuỗi `content://.../shared/T1`. App nhận thấy URI nhưng `query()` báo không có quyền. Hãy sửa cách tạo Intent; vì sao cờ đọc và ClipData quan trọng?

### Bài 5 — Cột lạ

App đối tác gọi `query(uri, ["title","body"], "1=1", null, "title")`. Provider trong bài nên làm gì? Có nên âm thầm bỏ cột body rồi chạy selection từ client không?

### Bài 6 — Thời điểm snapshot

User A chọn 3 note, tạo snapshot, rồi sửa title note thứ hai trước khi app đối tác query. Theo policy **snapshot cố định**, đối tác đọc title cũ hay mới? Nếu sản phẩm cần live update, phải thay đổi contract/authorization nào?

### Bài 7 — Thu hồi

A chia sẻ T1 cho ứng dụng R. R đọc và copy ba dòng. A chọn “Ngừng chia sẻ” sau 2 phút. Những gì có thể revoke, và những gì không thể thu hồi bằng ContentProvider?

### Bài 8 — Tài khoản

A/gen41 tạo token T1 rồi logout, sau đó A/gen43 đăng nhập lại. Token T1 nên được chấp nhận không? Vì sao chỉ so `accountId` là chưa đủ?

### Bài 9 — Room schema

Thiết kế bảng `share_grants` và `share_rows` để tránh một token được trỏ sang hàng khác sau khi account B active. Nêu ít nhất ba field kiểm soát và cơ chế transaction cần có.

### Bài 10 — SQL injection

Một provider nối `selection` và `sortOrder` trực tiếp vào SQL. Nếu app nhận cố ý gửi query lạ, rủi ro là gì? Viết chính sách projection/filter an toàn hơn.

### Bài 11 — Hai ứng dụng

Tại sao kiểm thử `ContentResolver.query` từ cùng ứng dụng phát dữ liệu không đủ để chứng minh URI permission hoạt động? Nêu ba ca bắt buộc với một app nhận có UID khác.

### Bài 12 — Thời hạn

Snapshot có TTL 10 phút, nhưng đồng hồ thiết bị có thể bị đổi. TTL có vai trò gì và tại sao không thể coi token+expiry là cơ chế auth duy nhất?

### Bài 13 — Hiệu năng

Một nhóm muốn chia sẻ 100.000 note với body và 10 ảnh/note bằng `MatrixCursor`. Nêu các vấn đề memory/Binder/privacy và đề xuất giải pháp phù hợp hơn.

### Bài 14 — Quyền chữ ký

Hai ứng dụng cùng một tổ chức và ký bằng certificate phù hợp cần trao đổi dữ liệu cấu trúc thường xuyên, không qua share sheet. Khi nào cân nhắc `signature permission` thay cho one-off URI grant? Dù vậy provider còn cần kiểm gì?

### Bài 15 — Test process death

App gửi snapshot bằng URI, sau đó tiến trình bị kill và được khởi tạo lại. Thiết kế test cho provider bootstrapping, dữ liệu Room, TTL và giới hạn grant Android; không giả định điều gì về quyền qua mọi vòng đời?

## 39. Lời giải gợi ý

**Bài 1.** A: ContentProvider có contract Cursor; B: FileProvider cho PDF; C: SAF qua system picker; D: backend với xác thực/quyền mạng. Không dùng ContentProvider như endpoint Internet.

**Bài 2.** Ví dụ authority `com.example.notes.sharednotes`, URI `content://com.example.notes.sharednotes/shared/T1`, MIME `vnd.android.cursor.dir/vnd.example.sharednote`; `_id` Long, `title` String, `updated_at_ms` Long tính bằng milliseconds; projection null trả ba cột mặc định.

**Bài 3.** `exported=true` không bảo vệ cho phép app khác có thể đọc dữ liệu tùy implementation. Dùng provider chuyên chia sẻ `exported=false`, `grantUriPermissions=true`, route `shared/{token}`, read-only, snapshot + owner/TTL và test app nhận không có grant.

**Bài 4.** Dùng `Intent.ACTION_VIEW`, `setDataAndType(uri,MIME)`, `ClipData.newUri`, `addFlags(FLAG_GRANT_READ_URI_PERMISSION)` và chooser/Activity nhận hỗ trợ MIME. URI String trong EXTRA_TEXT không tự cấp quyền đọc.

**Bài 5.** Từ chối vì `body` ngoài allowlist và `selection/sortOrder` không hỗ trợ. Không thực thi SQL tự do từ bên ngoài; không trả dữ liệu rộng hơn.

**Bài 6.** Theo chính sách bài: đối tác đọc **snapshot lúc tạo**, nên giữ title cũ. Live-data cần permission/owner guard mỗi query, xác định consistency và nội dung được phép share, không tự đổi semantics.

**Bài 7.** Revoke Android read grant khi phù hợp, đánh dấu revoked/xóa snapshot trong Room để chặn query mới. Không thể xóa bản sao R đã đọc trước đó.

**Bài 8.** Không. Gen41 đã bị đóng; gen43 là phiên mới dù cùng A. Kiểm scope và revoke-on-logout, không để share sống lại bằng trùng account ID.

**Bài 9.** Grant gồm tokenHash, ownerAccountId, sessionGeneration, expiresAtMillis, revoked; rows khóa theo tokenHash/rowId. Tạo grant+rows và kiểm session trong transaction; query kiểm grant/rows/session cùng read transaction; logout invalidate grant với gate.

**Bài 10.** Nguy cơ SQL injection, bỏ owner filter, query nặng và đọc cột private. Dùng projection allowlist, fixed query/SQL parameters, filter enum và giới hạn hàng.

**Bài 11.** App cùng UID thường có quyền truy cập riêng, không mô phỏng permission giữa app. Test không grant bị từ chối, có read grant đúng URI đọc được, grant T1 không cho đọc T2 hay ghi.

**Bài 12.** TTL giảm thời gian phơi bày theo policy, không bảo vệ tuyệt đối nếu đồng hồ bị thao túng. Android URI permission, quyền nghiệp vụ và revoke vẫn là các hàng rào chính.

**Bài 13.** Cursor chứa rất nhiều rows/BLOB có thể tăng bộ nhớ, độ trễ và nguy cơ rò toàn bộ nội dung. Chọn export định dạng file/stream có user consent hoặc paging/contract batch giới hạn; tách ảnh qua file URI cần quyền riêng.

**Bài 14.** Signature permission phù hợp khi kiểm soát các app và signing identity, cần trao đổi thường xuyên. Dù exported có permission, vẫn kiểm owner, projection, phạm vi dữ liệu, version contract và auth.

**Bài 15.** Room có thể giữ snapshot/grant qua process death, provider phải bootstrap từ Application, query lại kiểm TTL/session. Không giả định grant Intent ngắn hạn còn hiệu lực vô điều kiện sau mọi thay đổi vòng đời hoặc app nhận còn chạy.

## 40. Checklist trước khi triển khai

- [ ] Đã chọn đúng ContentProvider thay vì FileProvider/SAF/backend chỉ khi cần trao đổi hàng/cột.
- [ ] Có tài liệu contract authority/URI/MIME/columns/types/nullability/version.
- [ ] Provider dùng `exported=false` khi chỉ chia sẻ theo một lần user consent.
- [ ] `grantUriPermissions` và các route được thiết kế hẹp, không mở toàn bộ note DB.
- [ ] Chỉ cấp `FLAG_GRANT_READ_URI_PERMISSION`; không cấp quyền ghi.
- [ ] Intent chứa URI đúng `data/ClipData` và MIME app nhận hỗ trợ.
- [ ] Snapshot được tạo sau user selection và kiểm owner/giới hạn trong transaction.
- [ ] Snapshot chỉ có cột dữ liệu được phép, không có body/token/outbox.
- [ ] Token ngẫu nhiên đủ entropy; không log URI/token nhạy cảm.
- [ ] Grant có ownerAccountId/sessionGeneration/expiry/revoked rõ ràng.
- [ ] Provider kiểm token/TTL/revoke/session ở mỗi query theo chính sách.
- [ ] `query` chỉ nhận projection allowlist, không ghép SQL từ selection/sortOrder tự do.
- [ ] `insert/update/delete` bị từ chối và có test.
- [ ] Có giới hạn số hàng/size; Cursor được đóng bởi bên nhận.
- [ ] Không thực hiện network hoặc Room I/O tốn thời gian trên main/UI thread.
- [ ] ContentProvider khởi tạo được khi chưa có Activity, dependency graph sẵn sàng.
- [ ] App nhận xử lý lỗi permission/expired/unavailable đúng, không báo thành công giả.
- [ ] Không cho URI grant tạm bị hiểu nhầm là persistable như SAF.
- [ ] Khi revoke/logout, chặn query mới; UX giải thích không thể xóa dữ liệu đã copy.
- [ ] Room/WorkManager/cache/account scope không làm dữ liệu A rò qua B.
- [ ] Khi switch account A→B→A, grant cũ gen41 không được tự phục hồi.
- [ ] File/cache/backup có chính sách cho snapshot đã chia sẻ và cleanup.
- [ ] Có test contract/projection và Android instrumentation hai ứng dụng khác UID.
- [ ] Có test grant/no grant, read-only, TTL, logout, process death, query đến muộn.
- [ ] Không coi một MIME type hoặc package name đơn thuần là bằng chứng danh tính ứng dụng nhận.

## 41. Tổng kết

**Thiết kế ContentProvider khi cần cấp dữ liệu có cấu trúc cho ứng dụng khác** là thiết kế một **API dữ liệu có quyền truy cập**, chứ không phải “mở Room ra ngoài”. Ứng dụng Android cần contract rõ URI/MIME/projection; provider đọc một snapshot nhỏ được người dùng chọn; Android cấp **URI read grant tạm thời**; repository kiểm owner/session/TTL/revoked và provider từ chối những cột hay thao tác ngoài hợp đồng.

Trong ứng dụng Kotlin/Jetpack Compose, **ViewModel** thu nhận hành động chia sẻ, **Room** lưu snapshot/metadata bền vững, **ContentProvider** trả Cursor qua `ContentResolver`, còn **WorkManager** có thể dọn dữ liệu hết hạn theo policy. Kết hợp test **hai ứng dụng khác UID**, các ca logout A → B → A, process death và quyền bị thu hồi giúp tránh lộ dữ liệu ghi chú sang ứng dụng khác — đồng thời thừa nhận giới hạn cơ bản: **dữ liệu đã được bên nhận sao chép không thể thu hồi chỉ bằng revoke URI**.

