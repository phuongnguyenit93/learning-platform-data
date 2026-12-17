# Lưu khóa phân trang theo tài khoản và truy vấn

## Mục tiêu học tập

Trong chương **Phân trang dữ liệu** của chương trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn cách lưu **remote key/cursor** cho một feed lớn được tải qua Retrofit, cache bằng Room và hiển thị qua Paging 3. Điểm cốt lõi là **khóa phân trang phải thuộc đúng tài khoản và đúng truy vấn**: người dùng chuyển tài khoản, nhập từ khóa mới, bật bộ lọc hoặc đổi thứ tự sắp xếp thì không được vô tình sử dụng cursor cũ.

Hoàn thành bài học, bạn có thể:

1. Phân biệt `PagingSource`, `Pager`, `PagingData`, `RemoteMediator`, `LoadType`, `LoadState` và remote key.
2. Giải thích lỗi khi chỉ dùng một biến `nextCursor` toàn cục cho nhiều tài khoản/truy vấn.
3. Tạo danh tính feed theo cặp **`(accountId, queryKey)`**; chuẩn hóa query từ search, filter, sort, locale và page size theo hợp đồng API.
4. Thiết kế Room gồm ba bảng: **cache ghi chú**, **membership của ghi chú trong mỗi truy vấn**, và **cursor của từng feed**.
5. Triển khai `RemoteMediator.load(REFRESH / APPEND / PREPEND)` với transaction Room, xử lý hết trang, key thiếu, trang rỗng và cursor lặp.
6. Tạo `Pager` mới khi account/query đổi; cô lập response cũ và xử lý session hết hạn.
7. Giữ cache có thể đọc offline khi REFRESH lỗi, nhưng không đánh đồng cursor và trạng thái đồng bộ bản nháp WorkManager.
8. Kiểm thử hai tài khoản cùng note ID, một ghi chú thuộc hai query, refresh/append, lỗi mạng, đổi account và kết quả trả về muộn.
9. Giải bài tập tính cụ thể bảng membership/cursor sau nhiều lượt tải.

**Tình huống:** ứng dụng **Sổ tay học tập** hiển thị các ghi chú có thể tìm kiếm, lọc “Đã ghim”, sắp xếp “Mới nhất” hoặc “Theo tiêu đề”. Tài khoản A và B có thể có những ghi chú cùng ID `42` nhưng khác nội dung. Room lưu cache để màn hình vẫn xem được khi mất mạng; các bản nháp và mutation offline đang chờ WorkManager đồng bộ phải tiếp tục được bảo vệ.

---

## 1. Lỗi thường gặp: dùng chung một nextCursor

Một API phân trang bằng cursor trả:

~~~http
GET /v1/notes?q=room&sort=UPDATED_DESC&limit=2

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": 42, "title": "Room DAO", "preview": "Flow"},
    {"id": 43, "title": "Room Migration", "preview": "Schema"}
  ],
  "nextCursor": "room-c2"
}
~~~

Trong request kế tiếp của **cùng một feed**, client gửi lại `cursor=room-c2`.

Sai lầm điển hình:

~~~kotlin
// SAI: shared mutable state không biết account hoặc query nào.
var nextCursor: String? = null

suspend fun loadMore(query: String) {
    val page = api.fetchPage(
        searchText = query,
        cursor = nextCursor
    )
    nextCursor = page.nextCursor
}
~~~

Nếu người dùng gõ “room” rồi chuyển sang “compose”, token `room-c2` có thể được gửi cho trang 2 của “compose”. Nếu logout A, login B, rủi ro lớn hơn: ứng dụng có thể lấy hoặc hiển thị dữ liệu sai người dùng.

### 1.1. Luồng tái hiện

| Thời điểm | Tài khoản | Truy vấn | Thao tác | Token giữ trong biến sai |
|---|---|---|---|---|
| T0 | A | room | REFRESH | `room-c2` |
| T1 | A | compose | Đổi search | Vẫn `room-c2` |
| T2 | A | compose | APPEND | Gửi nhầm `room-c2` |
| T3 | B | compose | Chuyển tài khoản | Có thể vẫn chứa token A |

Một backend tốt nên từ chối cursor không đúng account/query, nhưng **client vẫn phải thiết kế đúng scope**. Không dựa vào server để “chữa” một mô hình cache sai.

### 1.2. Invariant của bài

~~~text
FeedScope = (accountId, queryKey)

Mỗi FeedScope có:
  - Danh sách note và vị trí theo chính truy vấn đó
  - Cursor trang tiếp theo của truy vấn đó
  - Cờ đã hết trang
  - Metadata độ mới của cache
~~~

Các thao tác **đọc cursor, gọi API, ghi membership, ghi cursor và refresh** phải cùng phạm vi. **Không** dùng cursor A/room cho A/compose hoặc B/room.

### 1.3. Remote key không phải là ID ghi chú

`noteId=42` xác định **một ghi chú trong account**, còn `nextCursor="room-c2"` xác định **một vị trí trong danh sách kết quả đã sắp xếp**. Cùng note 42 có thể thuộc hai feed:

~~~text
A / query="room"    -> note 42 ở position 0
A / query="compose" -> note 42 ở position 5
B / query="room"    -> note 42 của B, không phải note của A
~~~

Gắn một `nextCursor` vào chính object ghi chú 42 mà không có query/account có thể làm lẫn thông tin của ba feed này.

---

## 2. Vai trò của Paging 3, Room và Retrofit

~~~mermaid
flowchart TD
    UI[Compose LazyPagingItems] --> VM[ViewModel]
    VM --> Pager[Pager]
    Pager --> Source[Room PagingSource]
    Pager --> Mediator[RemoteMediator]
    Mediator --> API[Retrofit Notes API]
    API --> Mediator
    Mediator --> TX[Room transaction]
    TX --> Notes[(cached_notes)]
    TX --> Entries[(note_query_entries)]
    TX --> Keys[(note_query_cursors)]
    Entries --> Source
    Notes --> Source
    Source --> UI
~~~

| Thành phần | Nhiệm vụ | Lỗi cần tránh |
|---|---|---|
| `PagingSource<Int, CachedNoteEntity>` | Đọc các trang **đã cache** theo scope từ Room | Tự suy cursor HTTP từ index local |
| `RemoteMediator` | Tải trang từ mạng, ghi cache và remote keys | Trả DTO trực tiếp cho UI, bỏ transaction |
| `Pager` | Phối hợp source/mediator và phát `Flow<PagingData>` | Thay đổi query mutable giữa một thế hệ |
| `PagingData` | Snapshot một thế hệ data phân trang | Giữ như danh sách mutable toàn cục |
| `LoadState` | Loading/Error/NotLoading của refresh/append/prepend | Coi append error là lỗi toàn màn hình |
| `LazyPagingItems` | Bind từng item, retry/refresh | Tự thay token account/query |
| **Remote key** | Giữ cursor để tải phần tiếp theo trên API | Lưu một biến toàn app |

### 2.1. Hai cách lưu remote key

Một số API dùng trang số hoặc key gắn theo item. Khi ấy mô hình phổ biến là `RemoteKeys(itemId, prevKey, nextKey)`; với dữ liệu nhiều account/query vẫn phải đưa **account/query** vào danh tính key.

Bài này chọn **một cursor cho cả feed** vì API minh họa trả `nextCursor` sau **mỗi trang** và chỉ tải theo một chiều APPEND. Đối với API hai chiều hoặc refresh quanh vị trí anchor, cần thiết kế prevKey/anchor riêng, không lấy ví dụ một chiều áp dụng máy móc.

### 2.2. Ba kiểu phiên bản không nên nhầm

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `queryKey` | `notes:v1:...` | Danh tính một tập kết quả |
| `nextCursor` | `opaque-c2` | Điểm tiếp tục tải **trong tập kết quả đó** |
| `serverRevision`/ETag của ghi chú | `"note-42-r8"` | Phát hiện thay đổi đồng thời khi sửa ghi chú |
| `localRevision` | `15` | Nhận diện lần chỉnh sửa cục bộ chưa đồng bộ |

Phân trang không thay thế cơ chế optimistic concurrency của nội dung. WorkManager đồng bộ bản nháp theo phiên bản dữ liệu riêng, không theo `nextCursor` của danh sách.

---

## 3. Tạo queryKey chuẩn hóa, ổn định và có phiên bản

Một truy vấn không chỉ có từ khóa. Nó có thể được thay đổi bởi:

- Search text.
- Chỉ hiển thị ghi chú đã ghim.
- Sort theo thời điểm hay tiêu đề.
- Locale nếu server sort/filter theo locale.
- Page size nếu token backend phụ thuộc giới hạn số item.
- Ngữ nghĩa feed/endpoint sau một bản nâng cấp.

### 3.1. QuerySpec có kiểu

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
enum class NoteSort {
    UPDATED_DESC,
    TITLE_ASC
}

@Serializable
data class NoteQuery(
    val searchText: String = "",
    val onlyPinned: Boolean = false,
    val sort: NoteSort = NoteSort.UPDATED_DESC,
    val locale: String = "vi"
) {
    fun normalized(): NoteQuery = copy(
        searchText = searchText.trim(),
        locale = locale.trim()
    )
}
~~~

Chỉ gọi `trim()` nếu backend cũng coi khoảng trắng đầu/cuối không có ý nghĩa. **Không** tự lower-case/bỏ dấu/gộp khoảng trắng trong một query nếu backend phân biệt các trường hợp đó; canonical key phải cùng ngữ nghĩa với server.

### 3.2. Encode key bằng serializer

~~~kotlin
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

private val canonicalJson = Json {
    encodeDefaults = true
}

fun NoteQuery.toQueryKey(pageSize: Int = 20): String {
    require(pageSize > 0)
    val encoded = canonicalJson.encodeToString(normalized())
    return "notes-feed-v1:size=$pageSize:$encoded"
}
~~~

Ví dụ khái niệm:

~~~text
notes-feed-v1:size=20:{"searchText":"room",
"onlyPinned":false,"sort":"UPDATED_DESC","locale":"vi"}
~~~

Chuỗi thực tế serializer tạo **một dòng**; xuống dòng chỉ để minh họa. JSON escape những ký tự như dấu nháy kép và dấu phân cách trong search text, tránh trùng key do nối string tùy tiện.

### 3.3. Đưa gì vào và không đưa gì vào key?

| Giá trị | Vị trí | Lý do |
|---|---|---|
| Search/filter/sort/page size/locale phù hợp | `queryKey` | Thay tập kết quả hoặc thứ tự |
| Version ngữ nghĩa feed | `queryKey` | Tránh reuse key theo logic cũ |
| Account ID ổn định | **Cột riêng** trong composite key | Cách ly giữa tài khoản |
| Access token/JWT | **Không lưu trong key** | Bí mật; có thể đổi mà không đổi account |
| Remote cursor | **Cột nextCursor** | Vị trí của một trang, không phải danh tính feed |
| Timestamp hiện tại | **Không nằm trong queryKey** | Nếu có sẽ khiến cache không bao giờ reuse |
| Vị trí cuộn màn hình | State UI của LazyList/Paging | Không liên quan điều kiện lọc backend |

Nếu search text có thể là dữ liệu nhạy cảm, ứng dụng thật có thể lưu hash ổn định của canonical JSON thay vì raw queryKey. Dù hash, vẫn dùng `accountId` riêng, không ghi raw query vào telemetry và áp dụng chính sách bảo vệ database/backup.

### 3.4. Ba truy vấn với cùng từ khóa vẫn là ba scope

~~~text
Q1: search=room, pinned=false, sort=UPDATED_DESC
Q2: search=room, pinned=true,  sort=UPDATED_DESC
Q3: search=room, pinned=false, sort=TITLE_ASC
~~~

Ba query khác nhau về tập hoặc thứ tự kết quả. Khóa của chúng **phải khác nhau** dù tất cả có chữ “room”. Nếu backend coi danh sách category filter là **tập** không có thứ tự, hãy sort/deduplicate category trước khi encode; nếu thứ tự filter có nghĩa, không tự sort.

---

## 4. Thiết kế Room: tách note, membership, cursor

Giả sử note 42 có mặt trong cả query “room” và “compose”. Nếu chỉ lưu `queryKey` trong một hàng note, khi đổi query sẽ ghi đè thông tin query trước. Vì vậy ta tách thành ba bảng.

~~~mermaid
erDiagram
    CACHED_NOTES {
      string accountId PK
      long noteId PK
      string title
      string preview
    }
    NOTE_QUERY_ENTRIES {
      string accountId PK
      string queryKey PK
      long noteId PK
      long position
    }
    NOTE_QUERY_CURSORS {
      string accountId PK
      string queryKey PK
      string nextCursor
      boolean endReached
      long lastFetchedAtMillis
    }
    CACHED_NOTES ||--o{ NOTE_QUERY_ENTRIES : "has matches"
    NOTE_QUERY_CURSORS ||--o{ NOTE_QUERY_ENTRIES : "describes feed"
~~~

### 4.1. CachedNoteEntity: cùng noteId ở hai account là hai hàng

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "cached_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class CachedNoteEntity(
    val accountId: String,
    val noteId: Long,
    val title: String,
    val preview: String
)
~~~

`(A,42)` và `(B,42)` là hai row khác nhau. **`cached_notes` trong ví dụ là read model tóm tắt feed**, không phải bảng bản nháp nghiệp vụ. Đừng `REPLACE` response mạng cũ vào bảng chứa nội dung local chưa đồng bộ.

### 4.2. Membership cho từng query

~~~kotlin
import androidx.room.Index

@Entity(
    tableName = "note_query_entries",
    primaryKeys = ["accountId", "queryKey", "noteId"],
    indices = [
        Index(value = ["accountId", "queryKey", "position"])
    ]
)
data class NoteQueryEntryEntity(
    val accountId: String,
    val queryKey: String,
    val noteId: Long,
    val position: Long
)
~~~

Ví dụ:

| accountId | queryKey rút gọn | noteId | position |
|---|---|---:|---:|
| A | room | 42 | 0 |
| A | room | 43 | 1 |
| A | compose | 42 | 5 |
| B | room | 42 | 0 |

Lưu ý `position` là thứ tự item **trong feed** do server trả; nó không phải khóa chính của ghi chú và có thể khác giữa Q1/Q2.

### 4.3. Cursor riêng cho cặp account/query

~~~kotlin
@Entity(
    tableName = "note_query_cursors",
    primaryKeys = ["accountId", "queryKey"]
)
data class NoteQueryCursorEntity(
    val accountId: String,
    val queryKey: String,
    val nextCursor: String?,
    val endReached: Boolean,
    val lastFetchedAtMillis: Long
)
~~~

Tách `endReached` khỏi `nextCursor` là quan trọng:

- **Có cursor row**, `endReached=true`, `nextCursor=null`: server đã xác nhận hết trang.
- **Không có cursor row**: chưa từng REFRESH hoặc metadata bị thiếu; không thể tự khẳng định đã hết.
- **Có row**, `endReached=false` và `nextCursor!=null`: có thể APPEND.
- **Có row**, `endReached=false` nhưng `nextCursor=null`: state sai, cần phát hiện.

### 4.4. RoomDatabase phiên bản ví dụ

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        CachedNoteEntity::class,
        NoteQueryEntryEntity::class,
        NoteQueryCursorEntity::class
    ],
    version = 4,
    exportSchema = true
)
abstract class NotesPagingDatabase : RoomDatabase() {
    abstract fun pagingDao(): NotesPagingDao
}
~~~

`version=4` chỉ là **giả định schema của ví dụ**. Với dự án đã lưu ghi chú cũ, phải tăng version thật, viết migration tạo các bảng và test **giữ toàn bộ dữ liệu chưa đồng bộ**. Tuyệt đối không dùng destructive fallback chỉ để bảng cursor được sinh lại.

---

## 5. DAO chỉ đọc và ghi theo scope

### 5.1. Khai báo DAO

~~~kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface NotesPagingDao {

    @Query(
        """
        SELECT n.*
        FROM cached_notes AS n
        INNER JOIN note_query_entries AS e
            ON e.accountId = n.accountId
           AND e.noteId = n.noteId
        WHERE e.accountId = :accountId
          AND e.queryKey = :queryKey
        ORDER BY e.position ASC, e.noteId ASC
        """
    )
    fun pagingSource(
        accountId: String,
        queryKey: String
    ): PagingSource<Int, CachedNoteEntity>

    @Query(
        """
        SELECT * FROM note_query_cursors
        WHERE accountId = :accountId AND queryKey = :queryKey
        LIMIT 1
        """
    )
    suspend fun cursorFor(
        accountId: String,
        queryKey: String
    ): NoteQueryCursorEntity?

    @Query(
        """
        SELECT COALESCE(MAX(position) + 1, 0)
        FROM note_query_entries
        WHERE accountId = :accountId AND queryKey = :queryKey
        """
    )
    suspend fun nextPosition(
        accountId: String,
        queryKey: String
    ): Long

    @Query(
        """
        SELECT noteId
        FROM note_query_entries
        WHERE accountId = :accountId
          AND queryKey = :queryKey
          AND noteId IN (:noteIds)
        """
    )
    suspend fun existingNoteIds(
        accountId: String,
        queryKey: String,
        noteIds: List<Long>
    ): List<Long>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertNotes(notes: List<CachedNoteEntity>)

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insertEntries(
        entries: List<NoteQueryEntryEntity>
    )

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertCursor(cursor: NoteQueryCursorEntity)

    @Query(
        """
        DELETE FROM note_query_entries
        WHERE accountId = :accountId AND queryKey = :queryKey
        """
    )
    suspend fun deleteEntriesForQuery(
        accountId: String,
        queryKey: String
    )
}
~~~

**Vì sao JOIN phải dùng `accountId`?** Nếu chỉ JOIN theo `noteId` thì entry A:42 có thể ghép vào cached note B:42. Điều kiện `WHERE e.accountId=:accountId AND e.queryKey=:queryKey` bảo đảm PagingSource đưa đúng feed tới UI. Không query tất cả notes rồi filter account ở Composable.

`nextPosition()` tính điểm tiếp theo **trong đúng scope**. `existingNoteIds` kiểm tra ID đã có từ các trang trước, hỗ trợ tránh lặp membership khi backend trả trang chồng nhau. Với page size lớn vượt giới hạn tham số SQLite, cần chunk hoặc giải pháp khác.

### 5.2. Không xóa toàn bộ cache khi REFRESH

Mẫu sai:

~~~sql
-- SAI: xóa cả các query/tài khoản khác.
DELETE FROM cached_notes;
DELETE FROM note_query_entries;
DELETE FROM note_query_cursors;
~~~

Đúng cho refresh một feed:

~~~sql
DELETE FROM note_query_entries
WHERE accountId = :accountId
  AND queryKey = :queryKey;
~~~

Sau đó chèn membership mới và **upsert cursor của cùng scope trong một transaction**. Các cached note không còn thuộc query nào có thể được dọn bởi cache eviction có policy riêng. Không dọn nhầm nội dung người dùng chưa sync.

### 5.3. Vì sao không dùng một bảng remote key chỉ theo noteId?

~~~kotlin
// Sai đối với một note có nhiều query hoặc nhiều account:
data class WrongRemoteKey(
    val noteId: Long,
    val nextCursor: String?
)
~~~

`noteId=42` có thể ở Q1 position 0, Q2 position 5, và đồng thời là note khác ở B. Nếu API trả cursor của **một feed**, không có quan hệ 1:1 giữa noteId và cursor. Entity `NoteQueryCursorEntity(accountId, queryKey)` mô tả chính xác hợp đồng API hơn.

---

## 6. Hợp đồng HTTP: nextCursor là opaque

### 6.1. DTO và endpoint

~~~kotlin
data class RemoteNoteDto(
    val id: Long,
    val title: String,
    val preview: String
)

data class NotePageDto(
    val items: List<RemoteNoteDto>,
    val nextCursor: String?
)
~~~

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Query

interface NotesFeedApi {
    @GET("v1/notes")
    suspend fun fetchPage(
        @Query("q") searchText: String,
        @Query("pinned") onlyPinned: Boolean,
        @Query("sort") sort: String,
        @Query("locale") locale: String,
        @Query("limit") limit: Int,
        @Query("cursor") cursor: String?
    ): NotePageDto
}
~~~

`accountId` lưu để định danh cache local; API lấy danh tính được phép truy cập **từ session/credential đã xác thực**, không tin accountId do client tự gán. Ví dụ giả định Retrofit có converter JSON và cơ chế xác thực HTTPS phù hợp.

### 6.2. Những quy ước phải được API công bố

| Response | Nghĩa trong ví dụ | Hành vi client |
|---|---|---|
| `items=[42,43], nextCursor="c2"` | Có thêm trang | Lưu c2 của scope |
| `items=[44], nextCursor=null` | Đã hết | Lưu row `endReached=true` |
| `items=[], nextCursor=null` | Kết quả rỗng/hết | Kết thúc bình thường |
| `items=[], nextCursor="c2"` | **Không hỗ trợ trong hợp đồng ví dụ** | Protocol error (backend khác có thể cho phép) |
| Token trả lại y hệt token vừa gửi | Không tiến triển, nguy cơ lặp | Phát hiện lỗi trước khi ghi |
| HTTP 503/timeout | Mạng/server tạm lỗi | Giữ cache và báo lỗi retry |
| HTTP 401/403 | Xác thực/quyền | Auth flow, không dùng token account khác |
| Cursor expired do backend báo | Token không còn hợp lệ | Refresh scope, không đoán token |

Nếu backend thật cho phép **trang rỗng trung gian có nextCursor khác**, hãy sửa logic cho đúng hợp đồng và thêm giới hạn chống lặp. Không áp dụng điều kiện rỗng của ví dụ như quy luật của mọi API.

### 6.3. Không parse cursor

Sai:

~~~kotlin
// Sai: cursor là opaque token, không phải page number.
val next = cursor.toInt() + 1
~~~

Đúng:

~~~kotlin
val next: String? = response.nextCursor
~~~

Cursor có thể là token được ký, có thời hạn hoặc mã hóa offset/filter/sort. Backend cần xác minh nó thuộc đúng người dùng và đúng tập kết quả.

---

## 7. RemoteMediator: dùng cursor của đúng feed

### 7.1. Session snapshot và đồng bộ request

~~~kotlin
data class SessionSnapshot(
    val accountId: String,
    val epoch: Long
)

interface SessionGuard {
    fun isCurrent(snapshot: SessionSnapshot): Boolean
}

data class FeedScope(
    val accountId: String,
    val queryKey: String
)
~~~

`epoch` là số thế hệ **phiên đăng nhập** do session layer quản lý, tăng khi logout/login/đổi user. A-login-lần-1 và A-login-lần-2 có thể dùng cùng cache A, nhưng response của lần 1 không được tự chèn sau khi phiên đã kết thúc.

Để tránh hai mediator cùng scope đọc một cursor rồi đồng thời ghi hai page trùng nhau, repository cung cấp `Mutex` **dùng chung theo `FeedScope`**. Ví dụ giữ lock xuyên suốt request mạng + DB transaction; điều này dễ kiểm chứng nhưng có thể khiến request chậm chặn load khác trong cùng scope. Production có thể dùng generation/CAS thay vì lock xuyên mạng nếu cần.

### 7.2. Mã mediator có thể đọc và chỉnh sửa để tích hợp

~~~kotlin
import androidx.paging.ExperimentalPagingApi
import androidx.paging.LoadType
import androidx.paging.PagingState
import androidx.paging.RemoteMediator
import androidx.room.withTransaction
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class SessionChangedException : IllegalStateException(
    "Session changed during paging request"
)

@OptIn(ExperimentalPagingApi::class)
class NotesFeedRemoteMediator(
    private val api: NotesFeedApi,
    private val db: NotesPagingDatabase,
    private val session: SessionSnapshot,
    private val guard: SessionGuard,
    private val query: NoteQuery,
    private val queryKey: String,
    private val pageSize: Int,
    private val scopeMutex: Mutex,
    private val nowMillis: () -> Long
) : RemoteMediator<Int, CachedNoteEntity>() {

    override suspend fun initialize(): InitializeAction =
        InitializeAction.LAUNCH_INITIAL_REFRESH

    override suspend fun load(
        loadType: LoadType,
        state: PagingState<Int, CachedNoteEntity>
    ): MediatorResult = try {
        scopeMutex.withLock {
            if (!guard.isCurrent(session)) {
                return@withLock MediatorResult.Error(
                    SessionChangedException()
                )
            }

            if (loadType == LoadType.PREPEND) {
                return@withLock MediatorResult.Success(
                    endOfPaginationReached = true
                )
            }

            val accountId = session.accountId
            val dao = db.pagingDao()
            val stored = dao.cursorFor(accountId, queryKey)

            val cursor: String? = when (loadType) {
                LoadType.REFRESH -> null

                LoadType.APPEND -> {
                    if (stored == null) {
                        return@withLock MediatorResult.Error(
                            IllegalStateException(
                                "Remote cursor is missing"
                            )
                        )
                    }

                    if (stored.endReached) {
                        return@withLock MediatorResult.Success(
                            endOfPaginationReached = true
                        )
                    }

                    stored.nextCursor
                        ?: return@withLock MediatorResult.Error(
                            IllegalStateException(
                                "Inconsistent cursor state"
                            )
                        )
                }

                LoadType.PREPEND -> error("Already handled")
            }

            val request = query.normalized()
            val page = api.fetchPage(
                searchText = request.searchText,
                onlyPinned = request.onlyPinned,
                sort = request.sort.name,
                locale = request.locale,
                limit = pageSize,
                cursor = cursor
            )

            require(
                page.nextCursor == null ||
                    page.nextCursor != cursor
            ) { "Cursor did not advance" }

            require(
                page.items.isNotEmpty() ||
                    page.nextCursor == null
            ) { "Unexpected empty nonterminal page" }

            require(
                page.items.map { it.id }.distinct().size ==
                    page.items.size
            ) { "Duplicate IDs in one page" }

            // HTTP có thể về sau khi người dùng đã logout.
            if (!guard.isCurrent(session)) {
                throw SessionChangedException()
            }

            db.withTransaction {
                if (!guard.isCurrent(session)) {
                    throw SessionChangedException()
                }

                if (loadType == LoadType.APPEND) {
                    check(
                        dao.cursorFor(accountId, queryKey) == stored
                    ) { "Cursor changed during APPEND" }
                }

                if (loadType == LoadType.REFRESH) {
                    dao.deleteEntriesForQuery(
                        accountId,
                        queryKey
                    )
                }

                dao.upsertNotes(
                    page.items.map { remote ->
                        CachedNoteEntity(
                            accountId = accountId,
                            noteId = remote.id,
                            title = remote.title,
                            preview = remote.preview
                        )
                    }
                )

                val existingIds = if (page.items.isEmpty()) {
                    emptySet<Long>()
                } else {
                    dao.existingNoteIds(
                        accountId,
                        queryKey,
                        page.items.map { it.id }
                    ).toSet()
                }

                val freshItems = page.items.filter {
                    it.id !in existingIds
                }

                val firstPosition = dao.nextPosition(
                    accountId,
                    queryKey
                )

                dao.insertEntries(
                    freshItems.mapIndexed { index, remote ->
                        NoteQueryEntryEntity(
                            accountId = accountId,
                            queryKey = queryKey,
                            noteId = remote.id,
                            position = firstPosition + index
                        )
                    }
                )

                dao.upsertCursor(
                    NoteQueryCursorEntity(
                        accountId = accountId,
                        queryKey = queryKey,
                        nextCursor = page.nextCursor,
                        endReached = page.nextCursor == null,
                        lastFetchedAtMillis = nowMillis()
                    )
                )
            }

            MediatorResult.Success(
                endOfPaginationReached =
                    page.nextCursor == null
            )
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        MediatorResult.Error(error)
    }
}
~~~

**Đọc đúng mã:**

1. `RemoteMediator<Int,CachedNoteEntity>` nhận PagingSource Room có key `Int`. API server dùng cursor `String?`, **không cần đồng kiểu** vì cursor được lưu ở Room.
2. `initialize()` luôn `LAUNCH_INITIAL_REFRESH`. Nếu mạng lỗi, transaction chưa chạy nên cache Room vẫn còn.
3. `PREPEND` trả end=true **chỉ vì API ví dụ không hỗ trợ lấy trang ở phía trước**.
4. `REFRESH` gửi cursor=null, thay **membership của đúng scope** khi đã tải page hợp lệ.
5. `APPEND` đọc cursor row của đúng account/query; thiếu key là lỗi metadata, **không đồng nghĩa hết trang**.
6. `endReached=true` tránh gửi request APPEND vô hạn.
7. Response được kiểm tra token không lặp, ID không trùng trong trang, và contract trang rỗng.
8. Trước khi ghi, kiểm tra session hiện hành. Kết quả từ phiên cũ bị bỏ.
9. `withTransaction` ghi cached preview, membership và cursor nhất quán. Một lỗi SQL sẽ rollback thay vì để cursor trỏ đến trang không tồn tại.
10. `existingNoteIds` + khóa duy nhất membership hạn chế duplicate giữa các page (cursor backend cần thứ tự ổn định).
11. `CancellationException` được ném lại, không biến việc ViewModel/route bị hủy thành lỗi network giả.
12. `Mutex` scope bảo vệ hai request cùng feed khi repository có thể sinh nhiều mediator; không đủ nếu có một writer khác cố ý bỏ qua cùng mutex.

**Giới hạn cần triển khai thêm ở ứng dụng thật:** logout/clear account cache phải được **đồng bộ với thao tác ghi** ở cấp session/repository. Chỉ kiểm tra `guard.isCurrent()` trước khi commit mà không phối hợp với thao tác logout không tạo một transaction nguyên tử chung giữa session manager và Room. Cần đảm bảo response phiên cũ **không tái tạo cache sau khi chính sách logout đã xóa dữ liệu**.

### 7.3. REFRESH, APPEND, PREPEND qua một ví dụ

| Load | Cursor gửi | Page response | Entries sau transaction | Cursor row |
|---|---|---|---|---|
| REFRESH | `null` | `[42,43]`, next=c2 | `[42@0,43@1]` | c2/end=false |
| APPEND | `c2` | `[44,45]`, next=c3 | `[42@0,43@1,44@2,45@3]` | c3/end=false |
| APPEND | `c3` | `[46]`, next=null | `[42@0,43@1,44@2,45@3,46@4]` | null/end=true |
| APPEND tiếp | Không gọi API | Không | Giữ nguyên | null/end=true |
| PREPEND | Không gọi API | Không | Giữ nguyên | Không đổi |

Không đọc `state.pages.lastOrNull()?.nextKey` để làm cursor HTTP: `PagingState` mô tả local PagingSource, không phải nơi giữ token backend trong thiết kế này.

### 7.4. Không có cursor row khác cursor hết trang

Nếu `APPEND` phát hiện `cursorFor(A,Q1)==null`, có thể feed chưa từng refresh hoặc metadata bị hỏng do migration/cache bug. Trả `Success(end=true)` sẽ khiến UI tưởng đã tải xong vĩnh viễn. Theo ví dụ, báo error và cho phép **REFRESH đúng scope** để tạo cursor mới. Đừng tự đoán cursor dựa trên số hàng hiện có.

### 7.5. Ghi một cursor server cũ có thể làm mất trang

Nếu hai APPEND cùng dùng c2, hai response có thể đến không theo thứ tự; nếu một REFRESH mới đã bắt đầu, APPEND cũ có thể ghi vào generation mới. Repository dùng mutex per scope hoặc transaction CAS/generation để tránh ghi lùi. Khóa SQL primary key **không tự xử lý thứ tự các response**.

---

## 8. Tạo Pager đúng với SessionSnapshot và NoteQuery

Một `RemoteMediator` gắn với **một session và một query cố định**. Khi người dùng đổi account, search, filter hoặc sort, hãy tạo một thế hệ `Pager` mới. Không thay `queryKey` bằng biến mutable trong một mediator đang chạy.

### 8.1. Lock registry theo FeedScope

~~~kotlin
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.sync.Mutex

class FeedScopeLocks {
    private val locks =
        ConcurrentHashMap<FeedScope, Mutex>()

    fun lockFor(scope: FeedScope): Mutex =
        locks.getOrPut(scope) { Mutex() }
}
~~~

Nếu repository dùng **cùng một instance** `FeedScopeLocks`, hai mediator cho A/Q1 chia sẻ mutex, còn A/Q2 và B/Q1 dùng mutex khác. Đây là ví dụ đơn giản; sản phẩm có hàng nghìn query cần dọn registry hoặc dùng transaction/generation để tránh giữ lock không giới hạn.

### 8.2. Repository kết hợp PagingSource và mediator

~~~kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import kotlinx.coroutines.flow.Flow

class NotesFeedRepository(
    private val api: NotesFeedApi,
    private val db: NotesPagingDatabase,
    private val guard: SessionGuard,
    private val locks: FeedScopeLocks,
    private val clock: () -> Long
) {
    fun feed(
        session: SessionSnapshot,
        query: NoteQuery
    ): Flow<PagingData<CachedNoteEntity>> {
        val normalized = query.normalized()
        val pageSize = 20
        val queryKey = normalized.toQueryKey(pageSize)

        val mutex = locks.lockFor(
            FeedScope(session.accountId, queryKey)
        )

        return Pager(
            config = PagingConfig(
                pageSize = pageSize,
                initialLoadSize = pageSize,
                prefetchDistance = 5,
                enablePlaceholders = false
            ),
            remoteMediator = NotesFeedRemoteMediator(
                api = api,
                db = db,
                session = session,
                guard = guard,
                query = normalized,
                queryKey = queryKey,
                pageSize = pageSize,
                scopeMutex = mutex,
                nowMillis = clock
            ),
            pagingSourceFactory = {
                db.pagingDao().pagingSource(
                    accountId = session.accountId,
                    queryKey = queryKey
                )
            }
        ).flow
    }
}
~~~

**Đọc đúng hợp đồng:** `pagingSourceFactory` và `remoteMediator` nhận cùng `accountId`, cùng `queryKey` và cùng `pageSize`. Không tạo key riêng ở hai nơi bằng các cách normalize khác nhau.

### 8.3. Dependency và version

Các API minh họa dùng Paging 3, Room, Kotlin Coroutines, Retrofit và Kotlin Serialization. Dự án cần version tương thích:

~~~kotlin
// Đặt trong dependencies của module Android đã cấu hình Gradle.
dependencies {
    implementation(
        "androidx.paging:paging-runtime:<pagingVersion>"
    )
    implementation(
        "androidx.paging:paging-compose:<pagingVersion>"
    )
    implementation(
        "androidx.room:room-runtime:<roomVersion>"
    )
    implementation(
        "androidx.room:room-paging:<roomVersion>"
    )
    implementation(
        "androidx.room:room-ktx:<roomVersion>"
    )
}
~~~

`<pagingVersion>`/`<roomVersion>` chỉ là placeholder, phải thay bằng phiên bản thực. Với Room mới hơn, artifact và cơ chế `withTransaction`/SQLite driver có thể khác; mã ví dụ là cấu trúc giảng dạy, không phải toàn bộ build script. Cần thêm Room compiler qua KSP/KAPT, Kotlin Serialization plugin, Retrofit JSON converter và cấu hình Compose phù hợp dự án.

---

## 9. Đổi account hoặc query: hủy generation cũ

### 9.1. ViewModel nhận một nguồn session duy nhất

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

interface SessionRepository {
    val current: Flow<SessionSnapshot?>
}

@OptIn(ExperimentalCoroutinesApi::class)
class NotesListViewModel(
    private val sessions: SessionRepository,
    private val feeds: NotesFeedRepository
) : ViewModel() {

    private val query = MutableStateFlow(NoteQuery())

    val notes: Flow<PagingData<CachedNoteEntity>> =
        combine(
            sessions.current,
            query
        ) { session, request ->
            session to request.normalized()
        }
            .distinctUntilChanged()
            .flatMapLatest { (session, request) ->
                if (session == null) {
                    flowOf(PagingData.empty())
                } else {
                    feeds.feed(session, request)
                }
            }
            .cachedIn(viewModelScope)

    fun setSearchText(text: String) {
        query.value = query.value.copy(searchText = text)
    }

    fun setPinnedOnly(enabled: Boolean) {
        query.value = query.value.copy(onlyPinned = enabled)
    }

    fun setSort(value: NoteSort) {
        query.value = query.value.copy(sort = value)
    }
}
~~~

- `combine` đổi scope khi account hoặc bất kỳ field nào của query đổi.
- `flatMapLatest` hủy việc thu thập generation trước và chuyển sang Pager mới.
- `cachedIn(viewModelScope)` cache PagingData trong vòng đời ViewModel, **không** phải cache bền vững thay cho Room.
- Khi `session==null`, không tạo Pager với credential cũ. UI nên có trạng thái riêng “chưa đăng nhập”, không nhầm với feed hợp lệ rỗng.
- Khi user quay lại Q1, cache Q1 có thể còn để hiển thị nhanh; remote key Q1 **không được** dùng cho Q2.

### 9.2. Debounce tìm kiếm nhưng không debounce logout

Gõ “r”, “ro”, “roo”, “room” có thể tạo nhiều Pager. Có thể debounce text tìm kiếm vài trăm mili giây theo UX trước khi đưa vào query hiệu lực. Tuy nhiên **đừng trì hoãn logout/đổi account** bằng debounce dùng chung cho session, vì có thể khiến UI hiển thị dữ liệu account cũ thêm một khoảng không cần thiết.

Cần phân biệt **refresh access token của cùng account** với **đổi session**. Token có thể được thay mà không đổi queryKey; session epoch/generation vẫn hữu ích để chặn response cũ sau một chu kỳ logout/login.

---

## 10. Compose: hiển thị load state của từng hướng

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.paging.LoadState
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemKey

@Composable
fun NotesFeedRoute(viewModel: NotesListViewModel) {
    val items = viewModel.notes.collectAsLazyPagingItems()
    NotesFeedScreen(items)
}

@Composable
fun NotesFeedScreen(
    items: LazyPagingItems<CachedNoteEntity>
) {
    Column {
        val refresh = items.loadState.refresh

        if (refresh is LoadState.Loading &&
            items.itemCount == 0
        ) {
            CircularProgressIndicator()
        }

        if (refresh is LoadState.Error) {
            Text("Chưa làm mới được ghi chú.")
            Button(onClick = { items.retry() }) {
                Text("Thử lại")
            }
        }

        if (refresh is LoadState.NotLoading &&
            items.itemCount == 0
        ) {
            Text("Chưa có ghi chú phù hợp.")
        }

        LazyColumn(modifier = Modifier.fillMaxSize()) {
            items(
                count = items.itemCount,
                key = items.itemKey {
                    "${it.accountId}:${it.noteId}"
                }
            ) { index ->
                val note = items[index]
                if (note != null) {
                    Text(note.title)
                }
            }

            when (items.loadState.append) {
                is LoadState.Loading -> item {
                    Text("Đang tải thêm ghi chú…")
                }
                is LoadState.Error -> item {
                    Button(onClick = { items.retry() }) {
                        Text("Tải thêm lỗi. Thử lại")
                    }
                }
                is LoadState.NotLoading -> Unit
            }
        }
    }
}
~~~

**Điều cần quan sát:**

- REFRESH lỗi nhưng `itemCount>0`: **vẫn có cache** và thông báo chưa làm mới.
- APPEND lỗi: giữ những item đang có, hiển thị retry ở cuối list.
- REFRESH hoàn tất với 0 item: trạng thái rỗng hợp lệ nếu API trả empty terminal và Room cập nhật feed.
- `items.retry()` retry các load thất bại trong generation hiện tại.
- `items.refresh()` dùng khi có sự kiện làm mới chủ động, **không gọi mỗi recomposition**.
- `itemKey` dùng `accountId` và `noteId`, không dùng index của hàng khi có thể reorder.

Ví dụ tập trung vào phân trang; app thực cần text từ resources, màn hình chi tiết, khả năng tiếp cận và ràng buộc bảo mật khi account đổi. Với dữ liệu riêng, host route còn cần xóa state presentation cũ ngay khi logout, không trông chờ duy nhất một lần invalidation.

---

## 11. Offline-first: cache vẫn còn khi mạng lỗi

### 11.1. REFRESH không được xóa cache trước request

~~~text
Trước khi mất mạng:
  A/Q1 membership = [42@0, 43@1, 44@2]
  A/Q1 cursor = "q1-c3", end=false

REFRESH:
  GET cursor=null -> IOException

Vì transaction chưa chạy:
  membership vẫn [42@0,43@1,44@2]
  cursor vẫn "q1-c3"
  UI có thể hiển thị cache và refresh Error.
~~~

Nếu xóa entries trước khi gọi API, chỉ một lỗi mạng cũng làm mất các trang đã cache. Trong mediator mẫu, chỉ sau HTTP response hợp lệ mới vào transaction thay membership của đúng scope.

### 11.2. nextCursor hết hạn khác đã hết trang

Backend có thể trả `CURSOR_EXPIRED` hoặc `CURSOR_QUERY_MISMATCH`. Không tự biến nó thành `endReached=true`, và không retry cùng token sai vô hạn.

Nên:

1. Phân loại error code theo hợp đồng backend.
2. Giữ cache đang có.
3. Làm mới **đúng account/query** từ cursor=null khi kết nối và session hợp lệ.
4. Có giới hạn retry/backoff.
5. Đọc token mới từ response thành công, không tự cộng số/giải mã opaque cursor.

`lastFetchedAtMillis` nằm trong cursor entity có thể hỗ trợ TTL theo scope; A/Q1 vừa refresh **không làm B/Q1 tươi**. `SKIP_INITIAL_REFRESH` chỉ phù hợp nếu đã xác định đúng chính sách cache, expiry và error handling; ví dụ chọn `LAUNCH_INITIAL_REFRESH` cho đơn giản.

### 11.3. Remote cursor không phải trạng thái đồng bộ ghi chú

- `cached_notes` trong bài là **read model tóm tắt server** cho feed.
- Bản nháp đã lưu Room và outbox pending cần dữ liệu/transaction riêng.
- WorkManager gửi mutation dựa vào local revision/ETag, **không dựa vào nextCursor của list**.
- REFRESH không được REPLACE dữ liệu editor local chưa đồng bộ bằng body server cũ.
- Note mới tạo offline có thể chưa có server ID, cần chính sách ánh xạ khi ACK.

Đừng bật `fallbackToDestructiveMigration()` trên database chứa notes/drafts chỉ vì muốn đặt lại cache cursor. Có thể dọn **một query cache** theo chính sách rõ, nhưng không xóa dữ liệu của người dùng.

---

## 12. Logout khi HTTP còn chạy: dữ liệu và quyền truy cập

### 12.1. Sequence diagram

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant Auth as Session
    participant Med as Mediator A
    participant API as Server
    participant DB as Room

    UI->>Med: APPEND A/Q1 epoch=7
    Med->>API: GET cursor=a-q1-c2
    UI->>Auth: Logout A, login B epoch=8
    Auth-->>UI: Scope B/Q1
    API-->>Med: Response A đến muộn
    Med->>Auth: isCurrent(A,epoch=7)?
    Auth-->>Med: false
    Note over Med: Không ghi response A vào scope B
    UI->>DB: PagingSource B/Q1
    DB-->>UI: Chỉ note B
~~~

**Chỉ dựa vào hủy coroutine chưa đủ** trong mọi tích hợp: có thể có callback hoặc code không hợp tác cancellation. Cần session epoch/generation validation và hủy Pager cũ.

### 12.2. Logout và cache cleanup cần phối hợp nguyên tử

Chính sách thường gồm:

1. Session state chuyển sang logged-out ngay; UI không tiếp tục hiển thị account A.
2. Hủy các request A và tăng epoch.
3. Nếu app xóa cache A, xóa **theo accountId=A**, không xóa B, và phối hợp cleanup cùng cơ chế khóa/giao dịch với writer.
4. Không để response epoch cũ tái tạo row sau khi cache A đã được clear.
5. Các WorkManager jobs của A không được gửi bằng credential của B.
6. Với draft chỉ có trên thiết bị, cần chính sách retention/consent rõ, không mặc định xóa cùng cache.

`SessionGuard.isCurrent` trong transaction là một lớp bảo vệ; để tránh race **giữa chính lần kiểm tra và thao tác logout**, production phải đồng bộ thêm với session transition/clear account data. Không coi một phép đọc Boolean là giao dịch bảo mật xuyên các subsystem.

### 12.3. Account ID không chứng minh authorization

Composite key ở Room bảo vệ dữ liệu local. Backend vẫn phải xác thực tài khoản và quyền của từng note. Không chấp nhận một accountId tự gửi bằng query param như giấy phép đọc nội dung tài khoản khác.

---

## 13. Dữ liệu lặp và request chạy song song

### 13.1. Một ghi chú thuộc nhiều truy vấn

~~~text
A/Q1 (UPDATED_DESC): [42@0, 43@1, 44@2]
A/Q2 (PINNED):       [43@0, 42@1]
~~~

Hai feed có membership/position riêng; refresh Q2 không được xóa Q1. `cached_notes` dùng chung read model của cùng note A:42, vì vậy thay đổi title từ server có thể phản ánh ở cả hai feed.

**Rủi ro dữ liệu cũ:** response của Q1 có thể chứa title phiên bản cũ hơn response Q2. Nếu cache chứa dữ liệu cần nhất quán theo version, phải upsert dựa trên server revision hoặc cơ chế version-aware, không ghi lùi bằng một `REPLACE` mù. Remote key chỉ bảo vệ **phân trang**, không tự giải quyết phiên bản nội dung.

### 13.2. Duplicate IDs

- Trùng ID trong cùng page: code minh họa báo lỗi contract.
- Trùng ID qua hai page: `existingNoteIds` + composite membership PK tránh chèn hai entry cho một note trong cùng feed.
- Tuy nhiên, backend cần hỗ trợ cursor theo thứ tự đủ ổn định; de-dup ở client không giải quyết triệt để việc **bỏ sót** khi dữ liệu thay đổi mạnh giữa hai request.

### 13.3. Hai APPEND cạnh tranh

~~~text
APPEND X đọc cursor c2
APPEND Y cũng đọc cursor c2
Cả hai gọi API và định ghi page 2
~~~

Có thể xuất hiện duplicate hoặc ghi lùi cursor. Ví dụ dùng **mutex per FeedScope** xuyên request+transaction. Một thiết kế hiệu năng cao hơn có thể lưu request generation rồi compare-and-swap trong Room khi commit. Dù chọn cách nào, transaction và constraint cần bảo vệ dữ liệu khi có nhiều Pager/multiple collectors.

Không dùng một mutex toàn ứng dụng nếu các scope độc lập có thể tải song song. Không để Worker bên ngoài viết `note_query_cursors` nếu nó không tham gia cùng protocol đồng bộ.

### 13.4. Đổi sort mà không tạo query mới

Với Q1 sort UPDATED_DESC, hai trang đầu có `[42,43,44]`. Không thể chỉ sort ba item local theo TITLE_ASC và coi đó là **toàn bộ feed sắp xếp theo tiêu đề**: các note chưa tải có thể đứng trước chúng khi sort mới. Muốn sort theo server, tạo Q3, cursor và Pager riêng.

---

## 14. Room migration cho schema mới

Khi thêm `cached_notes`, `note_query_entries` và `note_query_cursors` vào app cũ, cần tăng version Room có chủ đích:

~~~text
Room v3: notes, drafts, pending_changes
    ↓ Migration(3,4)
Room v4: notes, drafts, pending_changes
         + ba bảng cache phân trang
~~~

Một bản nâng cấp an toàn phải:

- Có migration SQL/auto migration phù hợp với schema thực.
- Giữ bản nháp và outbox WorkManager chưa gửi.
- Duy trì `exportSchema=true` và lưu lịch sử schema JSON.
- Dùng `MigrationTestHelper` kiểm thử đường nâng cấp từ các version đã phát hành.
- Kiểm tra cả **schema mới mở được** lẫn **note/draft/pending còn dữ liệu**.
- Không xóa database chỉ vì thiếu migration hoặc key.
- Không vô tình đổi tên file database khiến app tạo DB mới rỗng.

Cursor cache có thể được reset theo policy nếu thực sự chỉ là cache, nhưng **không reset bảng nghiệp vụ chứa nội dung người dùng**.

---

## 15. Unit test cho queryKey

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class NoteQueryKeyTest {

    @Test
    fun normalizedSearchHasStableKey() {
        assertEquals(
            NoteQuery(searchText = " room ").toQueryKey(),
            NoteQuery(searchText = "room").toQueryKey()
        )
    }

    @Test
    fun pinnedOrSortChangeKey() {
        val q = NoteQuery(searchText = "room")

        assertNotEquals(
            q.toQueryKey(),
            q.copy(onlyPinned = true).toQueryKey()
        )

        assertNotEquals(
            q.toQueryKey(),
            q.copy(sort = NoteSort.TITLE_ASC).toQueryKey()
        )
    }

    @Test
    fun pageSizeIsIncluded() {
        val q = NoteQuery(searchText = "room")
        assertNotEquals(
            q.toQueryKey(pageSize = 20),
            q.toQueryKey(pageSize = 40)
        )
    }
}
~~~

Đây là unit test **query key**, chưa kiểm tra cách ly account. `accountId` được lưu riêng trong composite PK nên cần Room test.

---

## 16. Test Room và RemoteMediator

### 16.1. Account A/B cùng noteId 42

Seed in-memory Room:

~~~text
cached_notes:
  A,42,"Note A"
  B,42,"Note B"

note_query_entries:
  A,Q1,42,position=0
  B,Q1,42,position=0

note_query_cursors:
  A,Q1,next="a-next",end=false
  B,Q1,next="b-next",end=false
~~~

Assert:

1. `pagingSource(A,Q1)` trả **Note A**, không trả B.
2. `pagingSource(B,Q1)` trả **Note B**, không trả A.
3. `cursorFor(A,Q1)` là `a-next`, B là `b-next`.
4. Refresh A/Q1 không xóa membership/cursor B/Q1.
5. Nếu A/Q2 cũng có note 42, refresh A/Q1 không xóa membership A/Q2.

Có thể kiểm thử bằng `PagingSource.load(LoadParams.Refresh(...))` hoặc công cụ test Paging tương ứng. Không chỉ assert số hàng trong một bảng mà bỏ qua kết quả JOIN thực tế.

### 16.2. Test mediator bằng PagingState và fake API

~~~kotlin
import androidx.paging.LoadType
import androidx.paging.PagingConfig
import androidx.paging.PagingState

val state = PagingState<Int, CachedNoteEntity>(
    pages = emptyList(),
    anchorPosition = null,
    config = PagingConfig(pageSize = 20),
    leadingPlaceholderCount = 0
)

// Gọi mediator.load(LoadType.REFRESH, state)
// Đọc cursor/membership từ DAO sau commit.
// Gọi mediator.load(LoadType.APPEND, state) và
// xác minh fake API nhận đúng cursor.
~~~

Kịch bản Q1:

~~~text
REFRESH:
  request cursor=null
  response ids=[42,43], next="q1-c2"
  DAO entries=[42@0,43@1]; cursor="q1-c2"

APPEND:
  request cursor="q1-c2"
  response ids=[44], next=null
  DAO entries=[42@0,43@1,44@2]; end=true

APPEND kế:
  Không gọi API; trả endOfPaginationReached=true.
~~~

### 16.3. Test query độc lập

Sau Q1 có `[42,43,44]`, tạo Q2 với `onlyPinned=true`:

- Q2 REFRESH **gửi cursor=null**, không dùng `q1-c2`.
- API trả `[43]`, next=null; Q2 có `[43@0]`.
- Q1 giữ `[42,43,44]`, không bị xóa khi Q2 refresh.

### 16.4. Test logout với response về muộn

- Tạo mediator A với `SessionSnapshot(A, epoch=7)`.
- Fake API treo ở APPEND bằng `CompletableDeferred`.
- Logout A, login B epoch=8.
- Cho API A trả dữ liệu.
- Verify response A **không xuất hiện trong query B**; session gate chặn stale generation.
- Với policy xóa cache A, assert old response **không tái tạo cache A** sau cleanup.
- Test thêm A epoch=7 → logout → A epoch=9, dù accountId giống nhau response cũ vẫn bị chặn.

### 16.5. Test offline và terminal key

| Input | Kỳ vọng |
|---|---|
| REFRESH IOException, Room đã có entries | Giữ entries/cursor, `MediatorResult.Error` |
| APPEND 503 | Các item trước vẫn hiển thị |
| REFRESH items=[], next=null | Cursor row có end=true, membership rỗng |
| APPEND khi end=true | Không gọi API |
| Cursor row không tồn tại khi APPEND | Phát hiện thiếu metadata, không tự end |
| API lặp cursor | Lỗi protocol, không loop |
| API cùng ID hai lần trong page | Phát hiện lỗi contract |
| Hai page trùng note | Không tạo hai membership giống nhau |
| Query sort/filter khác | Không dùng token sai query |

Test với Retrofit/MockWebServer có thể xác nhận request HTTP thực và codes; UI Test xác nhận `LoadState` và retry. Không dùng `Thread.sleep` để đợi mạng: dùng fake deferred/dispatcher test/IdlingResource phù hợp.

---

## 17. Ma trận kiểm thử nghiệm thu

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| P-01 | A/room REFRESH | Cursor A/room được tạo |
| P-02 | A/room APPEND | Request dùng cursor của A/room |
| P-03 | A đổi room→compose | Compose REFRESH cursor=null |
| P-04 | A bật pinned | QueryKey khác |
| P-05 | A đổi sort | QueryKey và thứ tự khác |
| P-06 | B mở cùng query room | Không dùng cursor A |
| P-07 | A/B cùng noteId 42 | Cache/Join trả đúng account |
| P-08 | Note 42 nằm Q1 và Q2 | Membership khác nhau |
| P-09 | Refresh Q1 | Không xóa Q2 |
| P-10 | Append thành công | Position tăng đúng scope |
| P-11 | nextCursor=null | end=true, không tải tiếp |
| P-12 | Thiếu cursor row | Lỗi metadata, không giả end |
| P-13 | Cursor lặp | Báo lỗi |
| P-14 | Trang rỗng terminal | Empty state hợp lệ |
| P-15 | APPEND server 503 | Giữ các trang cũ |
| P-16 | REFRESH offline | Giữ cache |
| P-17 | Cursor expired | REFRESH đúng scope có giới hạn |
| P-18 | Logout trong lúc request | Không ghi response stale |
| P-19 | Logout/login lại cùng account | Epoch mới chặn response cũ |
| P-20 | Hai mediator cùng scope | Không chèn lặp/ghi lùi cursor |
| P-21 | Room upgrade | Không mất drafts/pending |
| P-22 | Worker đồng bộ ghi chú offline | Không dùng remote cursor như ACK |
| P-23 | Paging source query account B | Không thấy item A |
| P-24 | Refresh/append trong Compose | LoadState đúng vị trí |
| P-25 | Cache TTL cho query Q1 | Không áp dụng TTL Q1 cho Q2/B |

---

## 18. Bài thực hành: hai tài khoản, ba query và bốn cursor

### 18.1. Dữ kiện

API trang kích thước **2**. Giả định các query key viết tắt để dễ tính:

- `Q1`: search “room”, pinned=false, sort=UPDATED_DESC.
- `Q2`: search “room”, pinned=true, sort=UPDATED_DESC.
- `Q3`: search “room”, pinned=false, sort=TITLE_ASC.

Server giả định trả kết quả:

| Request | IDs | nextCursor |
|---|---|---|
| A/Q1 REFRESH | `[42,43]` | `"A-Q1-C2"` |
| A/Q1 APPEND | `[44,45]` | `null` |
| A/Q2 REFRESH | `[43]` | `null` |
| B/Q1 REFRESH | `[42,90]` | `"B-Q1-C2"` |
| B/Q1 APPEND | `[91]` | `null` |
| A/Q3 REFRESH | `[43,42]` | `"A-Q3-C2"` |

**ID 42 của A khác ID 42 của B**. Trong code thật, queryKey bao gồm canonical JSON/page size; accountId là cột riêng.

Người học thực hiện:

1. Đăng nhập A, mở Q1 và REFRESH.
2. Cuộn cuối Q1 và APPEND.
3. Bật lọc pinned để mở Q2 và REFRESH.
4. Logout A, login B, mở Q1 và REFRESH.
5. APPEND Q1 của B.
6. Login lại A bằng epoch mới, chuyển sort TITLE_ASC và REFRESH Q3.

### 18.2. Câu hỏi

1. Sau bước 2, A/Q1 có note nào và position bao nhiêu?
2. Sau bước 2, cursor A/Q1 là `"A-Q1-C2"` hay `null`? `endReached` là gì?
3. Q2 có được dùng token của Q1 không?
4. REFRESH Q2 có được xóa membership Q1 không?
5. REFRESH đầu của B/Q1 gửi cursor nào?
6. Sau bước 5, B/Q1 có note nào, cursor thế nào?
7. Hai note ID 42 của A/B có được lưu chung một hàng `CachedNoteEntity` không?
8. Q3 có thể dùng cursor Q1 vì cùng từ khóa “room” không?
9. Viết bảng cursor sau sáu bước, giả định **giữ cache A qua logout** và không eviction.
10. Nếu APPEND A/Q1 về sau logout, cách xử lý đúng?
11. Row terminal next=null khác gì **không có cursor row**?
12. Nêu ít nhất bốn test quan trọng từ tình huống.

### 18.3. Đáp án membership

Sau bước 2:

~~~text
A/Q1:
  noteId=42, position=0
  noteId=43, position=1
  noteId=44, position=2
  noteId=45, position=3
  nextCursor=null, endReached=true
~~~

Sau bước 3:

~~~text
A/Q2:
  noteId=43, position=0
  nextCursor=null, endReached=true

A/Q1 vẫn:
  [42@0,43@1,44@2,45@3]
~~~

Sau bước 5:

~~~text
B/Q1:
  noteId=42, position=0  // Note của B.
  noteId=90, position=1
  noteId=91, position=2
  nextCursor=null, endReached=true
~~~

Sau bước 6:

~~~text
A/Q3:
  noteId=43, position=0
  noteId=42, position=1
  nextCursor="A-Q3-C2", endReached=false
~~~

### 18.4. Bảng remote cursor cuối

| accountId | queryKey | nextCursor | endReached |
|---|---|---|---|
| A | Q1 | `null` | `true` |
| A | Q2 | `null` | `true` |
| B | Q1 | `null` | `true` |
| A | Q3 | `"A-Q3-C2"` | `false` |

Đáp án giả định app **giữ cache A khi logout**. Nếu chính sách chọn xóa cache A, các row A có thể không còn; trong mọi trường hợp **không được dùng key của A cho B**.

### 18.5. Giải thích các câu còn lại

- Q2 khác filter, Q3 khác sort: phải có queryKey/cursor riêng, không reuse token Q1.
- B/Q1 REFRESH đầu tiên gửi `cursor=null`.
- PK `(accountId,noteId)` bảo vệ A:42 khác B:42.
- Kết quả request cũ từ epoch A trước logout phải bị hủy hoặc loại bởi session gate.
- Cursor row `end=true` là xác nhận hết trang; **không có row** là thiếu metadata/chưa refresh.
- Các test chính: cùng note ID khác account, query khác không reuse cursor, REFRESH không xóa scope khác, APPEND đúng cursor, offline giữ cache, logout với response muộn.

### 18.6. Thử thách nâng cao: CURSOR_QUERY_MISMATCH

Server trả lỗi khi client cố lấy token Q1 cho Q2:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "code": "CURSOR_QUERY_MISMATCH",
  "message": "Cursor is not valid for this query."
}
~~~

Không retry lại **cùng token** vô hạn và không đặt end=true. Cần sửa cách chọn queryKey/cursor, bỏ request sai generation, rồi **REFRESH Q2 với cursor=null** khi scope hợp lệ. Nếu backend vẫn lỗi, giữ cache và thông báo rõ trạng thái chưa cập nhật.

---

## 19. Checklist hoàn thành

- [ ] Đã chọn đúng mô hình cursor một chiều hay item-level keys theo API.
- [ ] Cursor lưu theo `(accountId,queryKey)`, không có biến toàn cục.
- [ ] QueryKey phản ánh search, filter, sort, locale, page size nếu có ảnh hưởng.
- [ ] Query normalize đúng ngữ nghĩa backend; version và encode ổn định.
- [ ] JWT/access token không dùng làm query key; accountId riêng.
- [ ] Cached note có composite PK accountId + noteId.
- [ ] Membership có key accountId + queryKey + noteId, position theo feed.
- [ ] Cursor có composite PK accountId + queryKey và endReached.
- [ ] PagingSource JOIN theo accountId + noteId, lọc đúng queryKey.
- [ ] REFRESH chỉ thay membership/cursor đúng scope trong transaction.
- [ ] APPEND đọc cursor đúng scope, không đoán bằng position/ID.
- [ ] Phân biệt không có cursor row với row end=true/next=null.
- [ ] Không parse/cộng opaque token; phát hiện token lặp hoặc trang sai contract.
- [ ] PREPEND end=true chỉ khi backend không hỗ trợ tải phía trước.
- [ ] Pager được tái tạo khi account/session epoch/query đổi.
- [ ] Session/logout hủy request cũ và điều phối cleanup chống response stale.
- [ ] Server xác thực quyền, không dựa vào accountId client tự truyền.
- [ ] Lỗi mạng REFRESH/APPEND không xóa cache đã có.
- [ ] LoadState được xử lý cho refresh/append, có retry đúng trạng thái.
- [ ] Room migration giữ notes/drafts/outbox; không destructive fallback.
- [ ] WorkManager và local revisions không bị trộn với remote cursor.
- [ ] Có test A/B trùng noteId, Q1/Q2/Q3, refresh, append, end, lỗi mạng và logout.
- [ ] Policy TTL/cache eviction theo đúng scope và không xóa nhầm dữ liệu offline.

**Kết luận:** remote key là trạng thái của **một feed cụ thể**, không chỉ token để gọi trang thứ hai. Khi thiết kế composite scope `(accountId,queryKey)`, tách membership với bản ghi cache, dùng `RemoteMediator` và transaction Room, ứng dụng có thể cache nhiều truy vấn song song, tiếp tục đọc ngoại tuyến và tránh trộn dữ liệu khi người dùng đổi tài khoản hoặc một request cũ đến muộn.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data)
- [Android Developers — Page from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db)
- [Android Developers — RemoteMediator](https://developer.android.com/reference/kotlin/androidx/paging/RemoteMediator)
- [Android Developers — PagingData](https://developer.android.com/reference/kotlin/androidx/paging/PagingData)
- [Android Developers — PagingConfig](https://developer.android.com/reference/kotlin/androidx/paging/PagingConfig)
- [Android Developers — LoadState](https://developer.android.com/reference/kotlin/androidx/paging/LoadState)
- [Android Developers — Paging with Compose](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data#compose)
- [Android Developers — Test PagingData flows](https://developer.android.com/topic/libraries/architecture/paging/test-paging)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions)
- [Android Developers — Room database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Retrofit — HTTP API declarations](https://square.github.io/retrofit/)
