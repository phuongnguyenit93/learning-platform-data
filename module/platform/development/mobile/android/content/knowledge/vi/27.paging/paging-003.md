# Giữ khóa và thứ tự ổn định khi dữ liệu thay đổi

## 1. Bài toán: đang cuộn danh sách nhưng ghi chú bị lặp hoặc biến mất

Bạn phát triển ứng dụng học tập Android với **Kotlin và Jetpack Compose**. Người học có hàng nghìn ghi chú và bài học lưu trong **Room**; danh sách dùng **Paging 3** để chỉ tải những phần cần hiển thị. Thứ tự mong đợi là **ghi chú mới cập nhật trước**.

Khi người học cuộn, một ghi chú được sửa, mục khác bị xóa, hoặc **WorkManager** đồng bộ dữ liệu từ server xuống Room. Bỗng có những lỗi khó hiểu:

- Một ghi chú xuất hiện ở cả cuối trang trước lẫn đầu trang sau.
- Một ghi chú bị bỏ qua khi có item mới chèn vào đầu danh sách.
- Người học bật checkbox của ghi chú A nhưng sau refresh dấu chọn lại xuất hiện ở ghi chú B.
- Hai bản ghi có timestamp giống nhau đổi vị trí giữa hai lần tải.
- Khi ghi chú đang ở vị trí 30 được sửa và chuyển lên đầu, màn hình hoặc trạng thái item nhảy bất ngờ.
- Người dùng chuyển sang tài khoản khác nhưng yêu cầu tải trang tiếp vẫn dùng cursor của tài khoản cũ.

Những triệu chứng đó có **nhiều nguyên nhân khác nhau**: khóa nhận dạng UI thiếu ổn định, truy vấn có thứ tự chưa xác định, cursor không thuộc đúng query, offset bị lệch khi dữ liệu thay đổi, hoặc phản hồi server cũ ghi đè bản local.

Bài **“Giữ khóa và thứ tự ổn định khi dữ liệu thay đổi”** thuộc chương **Phân trang dữ liệu** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun hướng tới xây dựng ứng dụng Kotlin/Jetpack Compose; tổ chức màn hình qua ViewModel và luồng dữ liệu; lưu Room; đồng bộ offline bằng WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài này tập trung vào đường **Room → PagingSource → Pager/Flow → ViewModel → Compose**, và mở rộng sang **cursor API / RemoteMediator** khi dùng mạng.

**Mục tiêu sau bài:**

1. Phân biệt **primary key**, **sort key**, **PagingSource key**, **RemoteKey** và **UI item key**.
2. Viết `ORDER BY` có khóa phụ phân xử khi giá trị sort trùng nhau.
3. Mô phỏng trường hợp **OFFSET** bị lặp hoặc bỏ sót giữa hai request.
4. Dùng cặp sort key hoặc cursor server để phân trang tiếp, đồng thời hiểu giới hạn với **trường sort có thể thay đổi**.
5. Tạo Room `PagingSource` và `Pager.flow` có invalidation/generation đúng.
6. Truyền `itemKey` ổn định cho LazyColumn và `DiffUtil` trong RecyclerView.
7. Xử lý `refresh`, `append`, `retry` và loading state.
8. Phân vùng RemoteKeys theo account, filter và sort; không làm mất dữ liệu local pending.
9. Kiểm tra bằng test có timestamp trùng, insert/delete, di chuyển item, đổi tài khoản và ACK cũ.
10. Nêu được những bảo đảm của framework và những bảo đảm **phải do backend/ứng dụng thiết kế**.

> **Dữ liệu minh họa:** `account-A` và các ID như `N-42` là ví dụ. Nếu ID chỉ duy nhất trong một tài khoản, identity của note phải xét thêm `accountId`; nếu backend cấp ID toàn cục, cần dùng contract đó nhất quán.

## 2. Có ít nhất năm loại khóa, không được dùng thay nhau

| Loại | Ví dụ | Trách nhiệm | Có nên đổi khi sửa nội dung? |
| --- | --- | --- | --- |
| **Primary key của Room** | `(account-A, N-42)` | Nhận diện bản ghi, cập nhật đúng hàng | **Không** |
| **Sort key** | `(updatedAtMillis=1700, noteId=N-42)` | Xác định vị trí trong một thứ tự | **Có thể**, nếu thời gian sửa đổi |
| **PagingSource load key** | offset 40, page 3, cursor opaque | Xác định trang/đoạn cần tải tiếp | Thường thay theo generation hoặc query |
| **Compose item key** | `account-A:N-42` | Giữ danh tính row và state UI khi vị trí thay đổi | **Không** |
| **RemoteKey** | `(account,queryKey) → nextCursor` | Ghi lại mốc phân trang mạng cho đúng dataset | Có, khi refresh hoặc đổi query |

**Hai bất biến khác nhau:**

- **Identity invariant:** ghi chú N-42 vẫn là N-42 khi nó được sửa và nhảy từ hàng 30 lên hàng 2.
- **Ordering invariant:** trong một snapshot dữ liệu và cùng quy tắc sort, mọi cặp hàng khác nhau phải có thứ tự xác định, kể cả khi thời điểm cập nhật bằng nhau.

Một UI item key đúng **không tự sửa dữ liệu trùng từ server**. Một `ORDER BY` có tie-breaker đúng **không ngăn offset drift khi hai request nhìn thấy hai snapshot khác nhau**. Phải xử lý từng loại rủi ro ở đúng lớp.

## 3. ORDER BY phải có tie-breaker duy nhất

### 3.1. Vì sao chỉ sắp theo timestamp chưa đủ?

Truy vấn ban đầu:

~~~sql
SELECT * FROM notes
WHERE accountId = :accountId
ORDER BY updatedAtMillis DESC;
~~~

Dữ liệu:

| noteId | updatedAtMillis | title |
| --- | ---: | --- |
| N-10 | 1800 | Kotlin |
| N-42 | 1700 | Room |
| N-07 | 1700 | Paging |
| N-99 | 1600 | Compose |

Vì N-42 và N-07 cùng `1700`, hai thứ tự sau đều có thể phù hợp truy vấn thiếu tie-breaker:

~~~text
Lần A: N-10, N-42, N-07, N-99
Lần B: N-10, N-07, N-42, N-99
~~~

SQLite không cam kết một thứ tự ổn định cho các hàng có giá trị ORDER BY bằng nhau. Thứ tự nhìn thấy ở một vài lần chạy **không phải hợp đồng** để client dựa vào.

### 3.2. Giải pháp: kết thúc bằng identity duy nhất

~~~sql
SELECT * FROM notes
WHERE accountId = :accountId
ORDER BY updatedAtMillis DESC, noteId DESC;
~~~

Khi cùng timestamp, `noteId` quyết định: `N-42` trước `N-07`. Trong query này, `noteId` phải **duy nhất trong phạm vi accountId**.

**Nguyên tắc chọn tie-breaker:**

- Chọn ID ổn định, không đổi khi sửa, không có duplicate trong query scope.
- Không chọn `title` vì có thể trùng và có thể đổi.
- Không chọn vị trí `index` vì index không phải thuộc tính của bản ghi.
- Không dùng timestamp đơn lẻ vì thời gian có thể trùng, đồng hồ thiết bị có thể lệch.
- Nếu sort nhiều nhóm, dùng đầy đủ thứ tự, chẳng hạn `ORDER BY isPinned DESC, updatedAtMillis DESC, noteId DESC`.
- Nếu muốn dùng cùng cặp sort key làm cursor ở server và SQLite, phải kiểm tra quy tắc **collation, null handling, timezone và độ chính xác thời gian** của cả hai bên.

### 3.3. Index cho quy mô lớn

Một chỉ mục kết hợp account và sort fields có thể hỗ trợ truy vấn, nhưng cần đo trên dữ liệu thực:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMillis", "noteId"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val isPinned: Boolean,
    val pendingSync: Boolean,
    val localRevision: Long
)
~~~

Schema trên dùng **composite primary key** để hai tài khoản có thể cùng một noteId mà không ghi đè nhau. Nếu ứng dụng dùng ID toàn cục từ server, có thể chọn khóa khác nhưng vẫn cần phân vùng truy vấn và quyền theo account.

Index được mô tả là gợi ý. SQLite query planner có thể chọn cách thực thi khác; kiểm tra `EXPLAIN QUERY PLAN`, số lượng hàng, filter và chi phí ghi/index trước khi tối ưu production.

## 4. OFFSET pagination: vị trí đếm bị dịch giữa hai request

Một API hoặc nguồn thủ công có thể dùng:

~~~sql
SELECT * FROM notes
WHERE accountId = :accountId
ORDER BY updatedAtMillis DESC, noteId DESC
LIMIT :limit OFFSET :offset;
~~~

Với `limit=2` và dữ liệu bất biến:

~~~text
T0: [A, B, C, D, E, F]
Trang 1: OFFSET 0 LIMIT 2 -> [A,B]
Trang 2: OFFSET 2 LIMIT 2 -> [C,D]
Trang 3: OFFSET 4 LIMIT 2 -> [E,F]
~~~

**OFFSET 2** chỉ có nghĩa “bỏ qua hai hàng đầu của **kết quả hiện tại**”, không phải “tiếp tục sau identity B mà client đã thấy”.

### 4.1. Thêm X vào đầu: B bị lặp

~~~text
Trang 1 ở T0: [A,B]
Giữa hai request, thêm X:
T1: [X,A,B,C,D,E,F]
Trang 2 mới: OFFSET 2 LIMIT 2 -> [B,C]
~~~

**B** xuất hiện lần thứ hai. Dù `LazyColumn` có key B ổn định, source **đã trả trùng dữ liệu**, nên sửa mỗi UI key không làm request đúng.

### 4.2. Xóa A trước trang 2: C bị bỏ sót

~~~text
Trang 1 ở T0: [A,B]
Giữa hai request, xóa A:
T1: [B,C,D,E,F]
Trang 2 mới: OFFSET 2 LIMIT 2 -> [D,E]
~~~

**C** bị bỏ qua vì ranh giới offset dịch lên. Lọc duplicate ở UI không giúp tìm lại C.

### 4.3. Trường sort đổi: item di chuyển giữa các trang

~~~text
T0: [A(600),B(500),C(400),D(300),E(200)]
Trang 1: [A,B]
User sửa E, updatedAt=700:
T1: [E(700),A(600),B(500),C(400),D(300)]
Trang 2 OFFSET 2 -> [B,C]
~~~

B lặp, còn E mới chuyển lên đầu **không nằm trong trang 2**. Sửa `ORDER BY` để có tie-breaker là cần thiết nhưng **không giải quyết drift giữa snapshots**.

**Lưu ý công bằng với Paging:** Room PagingSource có cơ chế invalidation và tạo generation mới khi database thay đổi. Ba ví dụ trên mô tả **những OFFSET requests độc lập dựa trên dữ liệu đã thay đổi**, không khẳng định một Room PagingSource hiện hành tất yếu ghép các trang trái generation hệt như client OFFSET ngây thơ.

## 5. Keyset/cursor: dựa vào mốc đã thấy thay vì đếm hàng

Nếu backend hỗ trợ keyset theo sort:

~~~sql
ORDER BY updatedAtMillis DESC, noteId DESC
~~~

và trang đầu là:

~~~text
N-10(1800), N-42(1700)
~~~

thì cursor có thể mang cặp `(1700,"N-42")`. Trang tiếp chỉ lấy bản ghi **sau cặp đó** theo thứ tự DESC:

~~~sql
SELECT * FROM notes
WHERE accountId = :accountId
  AND (
      updatedAtMillis < :cursorTime
      OR (
          updatedAtMillis = :cursorTime
          AND noteId < :cursorNoteId
      )
  )
ORDER BY updatedAtMillis DESC, noteId DESC
LIMIT :limit;
~~~

Nếu dữ liệu là:

~~~text
N-10 1800
N-42 1700
N-07 1700
N-99 1600
N-30 1500
~~~

thì sau N-42 sẽ nhận **N-07, N-99**. Nếu chỉ dùng timestamp `1700` và điều kiện `<1700`, bạn sẽ **bỏ N-07**; còn `<=1700` có thể trả lại N-42.

### 5.1. Lợi thế và giới hạn

Keyset giảm một số lỗi offset do item mới được thêm hoặc xóa **ở trước ranh giới cursor**. Tuy nhiên, nó không mặc nhiên tạo snapshot toàn danh sách:

- Nếu **D** chưa tải được sửa từ timestamp 300 lên 800, trong khi cursor đang ở B(500), D chuyển **lên trước cursor** và có thể không xuất hiện ở APPEND.
- Nếu một item đã tải đổi timestamp từ 600 xuống 200, nó có thể rơi **ra sau cursor** và bị tải lại.
- Nếu sort mode đổi thành TITLE_ASC, cursor cập nhật-desc **không còn phù hợp**.
- Nếu user chuyển account, cursor account A **không được** dùng cho account B.

Muốn bảo đảm “duyệt một snapshot nhất quán”, API cần **hợp đồng snapshot/session/watermark**; chỉ đặt tên biến là cursor chưa tạo được tính nhất quán đó.

### 5.2. Ưu tiên opaque cursor do server phát

Hợp đồng network minh họa:

~~~json
{
  "items": [
    {"id": "N-10", "updatedAtMillis": 1800},
    {"id": "N-42", "updatedAtMillis": 1700}
  ],
  "nextCursor": "opaque-server-generated-token"
}
~~~

Client coi `nextCursor` là **opaque**: không tự bóc timestamp, sửa ký tự hoặc lưu như identity của note. Server có thể gắn cursor với account, filter, sort, snapshot version và thời gian hết hạn. Các thông tin đó phải được quy định trong **contract API**.

Nếu dữ liệu sắp theo `isPinned DESC, updatedAtMillis DESC, noteId DESC`, điều kiện keyset phải mô tả **đủ cả ba trường**; không thể dùng nguyên cặp timestamp/noteId mà bỏ qua pinned group.

## 6. Room PagingSource với ORDER BY đầy đủ

Khi danh sách được lưu trong Room, dùng nguồn `PagingSource` của Room thay vì tải toàn bộ hàng vào UI để tự cắt:

~~~kotlin
import androidx.paging.PagingSource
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
        ORDER BY updatedAtMillis DESC, noteId DESC
        """
    )
    fun pagingNotes(
        accountId: String
    ): PagingSource<Int, NoteEntity>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND (:includeUnpinned = 1 OR isPinned = 1)
        ORDER BY updatedAtMillis DESC, noteId DESC
        """
    )
    fun pagingPinnedNotes(
        accountId: String,
        includeUnpinned: Boolean
    ): PagingSource<Int, NoteEntity>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeOne(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        """
        UPDATE notes
        SET title = :newTitle,
            updatedAtMillis = :updatedAt,
            pendingSync = 1,
            localRevision = localRevision + 1
        WHERE accountId = :accountId AND noteId = :noteId
        """
    )
    suspend fun updateTitle(
        accountId: String,
        noteId: String,
        newTitle: String,
        updatedAt: Long
    ): Int

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
~~~

**Giải thích:**

- `pagingNotes` chọn đúng account và trả data source được Paging hiểu.
- Room quản lý invalidation từ query liên quan và phát cơ chế để Pager lấy **generation mới** khi dữ liệu thay đổi. Không nên giữ một PagingSource instance đã invalidated để dùng mãi.
- `pagingPinnedNotes` chỉ trả pinned khi `includeUnpinned=false`. Đổi filter là đổi **tập dữ liệu**, không chỉ đổi cách render một trang cũ.
- `observeOne` phục vụ màn chi tiết theo ID thay vì theo index trên danh sách.
- `updateTitle` chỉ ghi field nghiệp vụ và metadata liên quan. Nó có thể làm ghi chú đổi vị trí trong list vì updatedAt thay đổi.
- `@Upsert` không phải cơ chế merge magic; đừng upsert toàn entity snapshot cũ của UI khi chỉ sửa một field.

### Về invalidation và “đã thấy trang cũ”

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant P as Pager
    participant DB as Room

    UI->>VM: Thu thập PagingData
    VM->>P: Pager.flow
    P->>DB: Query generation 1
    DB-->>UI: A,B,C,...
    UI->>VM: Sửa title C
    VM->>DB: UPDATE title, updatedAt
    DB-->>P: Query bị invalidated
    P->>DB: Query generation 2
    DB-->>UI: C,A,B,...
~~~

**Không kết luận** Room chỉ phát những cột bị update: invalidation theo bảng/query có thể kích hoạt reload nội dung. Stable ID và UI state phải xử lý data mới, không gắn một menu theo index cũ.

## 7. Repository tạo Pager mới đúng tham số query

~~~kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import kotlinx.coroutines.flow.Flow

class NotesPagingRepository(
    private val dao: NoteDao
) {
    fun pagedNotes(
        accountId: String,
        includeUnpinned: Boolean
    ): Flow<PagingData<NoteEntity>> =
        Pager(
            config = PagingConfig(
                pageSize = 20,
                prefetchDistance = 5,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                dao.pagingPinnedNotes(
                    accountId = accountId,
                    includeUnpinned = includeUnpinned
                )
            }
        ).flow
}
~~~

`pageSize=20` là mức tải mục tiêu, không phải mọi load phải trả đúng 20 hàng; refresh có thể tải hơn một trang. `prefetchDistance=5` giúp Paging dự kiến tải tiếp trước khi chạm đáy. `enablePlaceholders=false` đơn giản hóa ví dụ nhưng vẫn nên xử lý `null` nếu API nhận `LazyPagingItems`.

**Quan trọng:** `pagingSourceFactory` phải tạo **source mới cho mỗi generation**, không return cùng một instance PagingSource đã được cache trong singleton.

### 7.1. Khi account/filter/sort đổi

Một source cho:

~~~text
account-A + ALL + UPDATED_DESC
~~~

không được dùng tiếp cho:

~~~text
account-A + PINNED + UPDATED_DESC
account-B + ALL + UPDATED_DESC
account-A + ALL + TITLE_ASC
~~~

Mỗi cấu hình có dataset, sort và (nếu dùng mạng) remote cursor riêng. Đừng gửi một `PagingData` của tài khoản cũ vào collector của tài khoản mới.

## 8. ViewModel dùng flatMapLatest và cachedIn

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.cachedIn
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest

data class NotesQuery(
    val accountId: String,
    val includeUnpinned: Boolean
)

class NotesViewModel(
    private val repo: NotesPagingRepository,
    initialAccountId: String
) : ViewModel() {

    private val query = MutableStateFlow(
        NotesQuery(initialAccountId, includeUnpinned = true)
    )
    val activeQuery = query.asStateFlow()

    @OptIn(ExperimentalCoroutinesApi::class)
    val notes = query
        .distinctUntilChanged()
        .flatMapLatest { q ->
            repo.pagedNotes(
                accountId = q.accountId,
                includeUnpinned = q.includeUnpinned
            )
        }
        .cachedIn(viewModelScope)

    fun showPinnedOnly(pinnedOnly: Boolean) {
        query.value = query.value.copy(
            includeUnpinned = !pinnedOnly
        )
    }

    fun switchAccount(accountId: String) {
        // Chỉ sau khi tầng phiên đã xác thực account mới.
        query.value = NotesQuery(
            accountId,
            includeUnpinned = true
        )
    }
}
~~~

`distinctUntilChanged` tránh query trùng; `flatMapLatest` thay collection cũ khi query đổi; `cachedIn(viewModelScope)` giúp chia sẻ/cache PagingData theo vòng đời ViewModel. Nó **không** thay Room làm nguồn dữ liệu bền vững và **không** thay bảo vệ quyền khi chuyển account.

Để hỗ trợ sort mode, mở rộng `NotesQuery` với một enum sort và cung cấp DAO query tương ứng. Sau đó tạo generation mới khi sort đổi; không tiếp cursor cũ.

## 9. Compose LazyColumn: dùng itemKey theo ID, không theo index

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun NotesListRoute(
    viewModel: NotesViewModel,
    onOpenNote: (String, String) -> Unit
) {
    val items = viewModel.notes.collectAsLazyPagingItems()
    NotesList(items, onOpenNote)
}

@Composable
fun NotesList(
    pagingItems: LazyPagingItems<NoteEntity>,
    onOpenNote: (String, String) -> Unit
) {
    LazyColumn {
        items(
            count = pagingItems.itemCount,
            key = pagingItems.itemKey { note ->
                note.accountId + ":" + note.noteId
            },
            contentType = pagingItems.itemContentType {
                "note-row"
            }
        ) { index ->
            val note = pagingItems[index]
            if (note == null) {
                Text("Đang tải...")
            } else {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(note.title)
                    Text(note.noteId)
                    Button(
                        onClick = {
                            onOpenNote(note.accountId, note.noteId)
                        }
                    ) {
                        Text("Mở ghi chú")
                    }
                }
            }
        }
    }
}
~~~

### 9.1. Identity đúng phải ổn định và duy nhất

`pagingItems.itemKey { note -> ... }` cho Compose biết row là **cùng bản ghi** khi vị trí đổi. Nếu noteId chỉ duy nhất trong một account, kết hợp account là hợp lý. Chuỗi `accountId + ":" + noteId` trong ví dụ giả định ID không gây va chạm dấu `:`; với production, dùng global ID hoặc encoding không nhập nhằng (ví dụ length-prefix).

`itemContentType` mô tả loại cấu trúc row để tối ưu reuse, **không cần duy nhất cho từng note**. Extension `itemKey` của Paging Compose hỗ trợ placeholder keys khi item chưa tải, tránh dereference null.

`pagingItems[index]` có thể thúc đẩy quá trình tải vùng lân cận. `peek(index)` là API đọc snapshot đã có mà không kích hoạt load, dùng khi có lý do rõ; không thay thế mọi phép lấy item bằng peek.

### 9.2. Hai ví dụ key sai

~~~kotlin
// SAI: index thay đổi khi chèn/xóa ở phía trước.
items(
    count = pagingItems.itemCount,
    key = { index -> index }
) { index ->
    val note = pagingItems[index]
}
~~~

~~~kotlin
// SAI: timestamp có thể trùng và thay đổi.
key = pagingItems.itemKey { note ->
    note.updatedAtMillis
}
~~~

Nếu user mở menu của N-42 khi note ở index 4, rồi một note mới được chèn đầu, N-42 chuyển sang index 5. State gắn với **index 4** có thể bị hiểu là của note khác. Nếu key gắn với timestamp, khi N-42 được sửa timestamp đổi khiến cùng note có key mới; hai note cùng timestamp còn có nguy cơ duplicate key.

**Stable key không phải de-duplication của server.** Nếu data source đưa cùng N-42 vào hai vị trí của cùng dataset, Compose không có trách nhiệm tự sửa lỗi. Cần sửa query/cursor/merge ở data layer.

### 9.3. Navigation phải dùng ID

~~~kotlin
// SAI: index là vị trí tạm, có thể đổi trước khi destination tải.
fun onClickRow(index: Int) {
    navController.navigate("note/index/" + index)
}

// ĐÚNG về ý tưởng: chuyển bằng identity.
fun onClickRow(note: NoteEntity) {
    navController.navigate(
        "note/" + note.accountId + "/" + note.noteId
    )
}
~~~

Dự án thực cần encode route arguments cho đúng, kiểm tra quyền account hiện hành và lấy note qua repository bằng identity. Truyền ID không tự thay server authorization.

## 10. Invalidation, PagingData generation và refresh key

Khi Room ghi một thay đổi, query liên quan có thể invalidated. Pager tạo `PagingSource` mới và phát generation mới. Cần tách các ý sau:

- **APPEND trong generation hiện tại:** tiếp tục bằng `nextKey` của source phù hợp.
- **REFRESH/invalidation:** dữ liệu cũ có thể không còn snapshot hiện tại, cần tải lại.
- **Đổi filter/sort/account:** ngay cả khi database chưa thay đổi, query đã là dataset khác; phải tạo generation mới.
- **Compose key:** vẫn là ID của từng note, **không biến thành page key**.

### 10.1. getRefreshKey là hàm theo loại khóa

Với Room-generated PagingSource, Room/Paging đã sở hữu việc giải quyết refresh; **không viết getRefreshKey thủ công trong DAO**.

Nếu bạn tự viết source keyed theo **số trang tăng 1** (không phải offset/cursor), mẫu tham khảo là:

~~~kotlin
override fun getRefreshKey(
    state: PagingState<Int, NoteEntity>
): Int? {
    val anchor = state.anchorPosition ?: return null
    val page = state.closestPageToPosition(anchor) ?: return null

    return page.prevKey?.plus(1)
        ?: page.nextKey?.minus(1)
}
~~~

Đoạn này **chỉ đúng khi prevKey/nextKey là page number liền kề**. Không copy cho server opaque cursor hoặc offset key có `loadSize` biến thiên. Với cursor source chỉ append và không có cách đặt lại mốc quanh anchor, `getRefreshKey = null` để refresh từ đầu là lựa chọn đơn giản hợp lệ, dù UX có thể thay đổi vị trí scroll.

### 10.2. Stable key không hứa giữ pixel scroll

Khi note N-42 cập nhật và nhảy từ vị trí 30 lên đầu, Compose có identity ổn định tốt hơn, nhưng **không thể bảo đảm mọi kết hợp invalidation, load chưa hoàn tất và sort mới giữ nguyên một pixel anchor**.

Chính sách UI nên được định nghĩa:

- Khi có note mới ở đầu, có thể hiện nhãn “Có cập nhật mới” thay vì cưỡng bức scroll.
- Khi người dùng chủ động đổi sort/filter, thường reset về đầu hoặc khôi phục một anchor ID có chủ đích.
- Khi account đổi, xóa/cô lập state và scroll của account trước.
- Không gọi `scrollToItem(0)` trong mỗi lần Flow Room phát, vì nó làm list luôn nhảy lên đầu.

### 10.3. Giữ draft theo noteId

Nếu một item có text field chỉnh sửa, draft không nên được quản lý trong map `index -> text`. Dùng `noteId` (và account nếu cần) ở ViewModel hoặc saved state phù hợp. Một item bị recycle hoặc chuyển vị trí không được mang draft sang note khác.

**Room là nguồn sự thật của dữ liệu đã commit**; state UI bẩn chưa lưu và response network đang bay cần chiến lược riêng, không thể được “sửa” chỉ bằng itemKey.


## 11. Network PagingSource: khóa tải trang là opaque cursor, không phải ID của item

Nếu dữ liệu chỉ ở server, bạn có thể dùng `PagingSource<String, NoteDto>`. Ví dụ này độc lập với Room source ở mục 6, để thấy **PagingSource key** khác **Compose item key**.

### 11.1. Hợp đồng API

~~~kotlin
data class NoteDto(
    val accountId: String,
    val id: String,
    val title: String,
    val updatedAtMillis: Long
)

data class NotePageResponse(
    val items: List<NoteDto>,
    val nextCursor: String?
)

interface NotesPageApi {
    // cursor null: lấy trang đầu.
    // Backend ràng buộc cursor với account + filter + sort.
    suspend fun getNotes(
        accountId: String,
        cursor: String?,
        limit: Int
    ): NotePageResponse
}
~~~

Trong hợp đồng ví dụ, server trả `nextCursor=null` khi hết dữ liệu; không suy ra `items.size < limit` là hết nếu backend cho phép trang ngắn. Nếu API có `hasMore` riêng hoặc thời hạn cursor, phải dùng đúng hợp đồng đó.

### 11.2. PagingSource chỉ hỗ trợ tải theo chiều append

~~~kotlin
import androidx.paging.PagingSource
import androidx.paging.PagingState
import kotlinx.coroutines.CancellationException
import java.io.IOException
import retrofit2.HttpException

class CursorNotesPagingSource(
    private val api: NotesPageApi,
    private val accountId: String
) : PagingSource<String, NoteDto>() {

    override suspend fun load(
        params: LoadParams<String>
    ): LoadResult<String, NoteDto> {
        return try {
            val page = api.getNotes(
                accountId = accountId,
                cursor = params.key,
                limit = params.loadSize
            )

            LoadResult.Page(
                data = page.items,
                prevKey = null,
                nextKey = page.nextCursor
            )
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            LoadResult.Error(io)
        } catch (http: HttpException) {
            LoadResult.Error(http)
        }
    }

    override fun getRefreshKey(
        state: PagingState<String, NoteDto>
    ): String? = null
}
~~~

**Đọc đúng từng chi tiết:**

- `params.key` là chuỗi **cursor của server** từ trang trước, không phải `NoteDto.id`.
- `params.loadSize` là kích thước yêu cầu; backend có thể giới hạn và trả nhỏ hơn.
- `prevKey=null` nghĩa source này không hỗ trợ PREPEND theo giao thức đã định.
- `nextKey` được lấy trực tiếp từ response; không tự biến item cuối thành cursor nếu backend không định nghĩa như vậy.
- `getRefreshKey=null` khiến refresh quay về đầu; đây là một chính sách đơn giản, không giữ anchor trên dataset đã thay đổi.
- `CancellationException` phải được truyền đi, không bọc thành lỗi mạng có thể retry.
- `LoadResult.Error` giữ khả năng xử lý lỗi trong Paging/Compose; không trả `Page(emptyList(), nextKey=null)` để giả vờ đã hết trang khi bị IOException.

Một điểm khác: `accountId` là tham số **bất biến của một source instance**. Khi đổi account, tạo source mới. Không để một singleton `var currentAccount` được đọc động giữa lúc load một page và xử lý page kế.

### 11.3. Sai lầm với con trỏ toàn cục

~~~kotlin
// SAI: một cursor dùng chung cho mọi account, filter, sort.
object GlobalCursor {
    var nextCursor: String? = null
}
~~~

Khi account A tải trang 2 và account B bắt đầu trang 1, cursor A có thể bị dùng cho request B. Đây không chỉ là lỗi hiển thị; còn là rủi ro trộn dữ liệu khác quyền truy cập.

Trong data layer, mỗi Pager/PagingSource phải gắn với **query scope bất biến**; nếu cache offline, RemoteKeys cũng phải thể hiện scope đó.

## 12. LoadState và hành vi Retry/Refresh

Một UI Paging cần giải thích trạng thái **lần tải đầu**, **tải thêm** và **hết trang**, không chỉ render list.

| Trạng thái | Ý nghĩa | Cách hiển thị thường gặp |
| --- | --- | --- |
| `loadState.refresh is Loading` | Đang tải/khởi tạo generation | Loading toàn màn nếu chưa có item |
| `loadState.refresh is Error` | Tải ban đầu hoặc refresh lỗi | Lỗi kèm Thử lại, không giả danh sách rỗng |
| `loadState.append is Loading` | Đang tải trang tiếp | Footer loading |
| `loadState.append is Error` | Tải trang sau lỗi | Footer Thử lại trang |
| `NotLoading(endOfPaginationReached=true)` | Không còn dữ liệu theo hướng tải đó | Ẩn spinner, có thể hiện cuối danh sách |
| `itemCount==0` sau refresh thành công | Dataset không có item | Empty state; không gọi là lỗi mạng |

Ví dụ composable trạng thái **độc lập** với danh sách mục 9:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.paging.LoadState
import androidx.paging.compose.LazyPagingItems

@Composable
fun NotesLoadStatus(
    notes: LazyPagingItems<NoteEntity>
) {
    when (val refresh = notes.loadState.refresh) {
        is LoadState.Loading -> {
            if (notes.itemCount == 0) {
                CircularProgressIndicator()
            }
        }

        is LoadState.Error -> {
            Column {
                Text("Không tải được danh sách ghi chú.")
                Button(onClick = notes::retry) {
                    Text("Thử lại")
                }
            }
        }

        is LoadState.NotLoading -> {
            if (notes.itemCount == 0) {
                Text("Chưa có ghi chú.")
            }
        }
    }

    when (val append = notes.loadState.append) {
        is LoadState.Loading -> Text("Đang tải trang tiếp...")

        is LoadState.Error -> {
            Button(onClick = notes::retry) {
                Text("Thử lại trang tiếp")
            }
        }

        is LoadState.NotLoading -> {
            if (append.endOfPaginationReached &&
                notes.itemCount > 0
            ) {
                Text("Đã đến cuối danh sách.")
            }
        }
    }

    Button(onClick = notes::refresh) {
        Text("Làm mới")
    }
}
~~~

Ví dụ chưa xử lý việc sắp footer vào `LazyColumn`, semantics, theme, Empty vs disconnected cache. Trong app thật, đưa footer/error vào lazy list để không tạo một cột dọc ngoài list quá dài, và tránh đưa `Throwable.message` chứa dữ liệu server nhạy cảm thẳng vào UI.

### Retry khác Refresh như thế nào?

- `notes.retry()` thử lại những load hiện **đang lỗi** trong thế hệ hiện tại.
- `notes.refresh()` yêu cầu refresh dữ liệu, có thể tạo generation mới và kích hoạt remote mediator tùy cấu hình.
- Không gọi `refresh()` vô điều kiện trong thân `@Composable` vì recomposition sẽ tạo những lần tải ngoài ý định.
- Khi cursor hết hạn, API 401, 403 hoặc dữ liệu query thay đổi, **không retry vô hạn**. Cần policy reload/login/reset query đúng nguyên nhân.
- Với cache Room offline-first, UI có thể vẫn hiển thị dữ liệu local dù remote refresh lỗi. Phân biệt lỗi **source Room** và lỗi **RemoteMediator** bằng trạng thái/telemetry phù hợp.

## 13. RemoteMediator: RemoteKeys phải có query scope

Khi ứng dụng cần **danh sách offline-first**, kiến trúc phổ biến là:

~~~mermaid
flowchart TD
    A["Compose LazyPagingItems"] --> B["Pager / Room PagingSource"]
    B --> C["Room notes, source of truth"]
    D["RemoteMediator"] --> E["HTTPS API: cursor pages"]
    E --> D
    D --> F["Room withTransaction"]
    F --> C
    F --> G["RemoteKeys account+query scoped"]
    C -->|"Invalidation"| B
    H["WorkManager đồng bộ ghi chú pending"] --> C
~~~

Client có thể hiển thị Room source trong khi `RemoteMediator` tải thêm data server vào DB. **Không phải** ghép thủ công hai nguồn UI list rồi lẫn thứ tự/identity.

### 13.1. Hai filter sinh hai cursor khác nhau

~~~text
Q1: account-A, ALL, UPDATED_DESC
    page1: [N-50,N-42,N-35]
    cursor: cursor-A-ALL-2

Q2: account-A, PINNED, UPDATED_DESC
    page1: [N-50,N-07]
    cursor: cursor-A-PINNED-2

Q3: account-B, ALL, UPDATED_DESC
    page1: [N-99,N-25]
    cursor: cursor-B-ALL-2
~~~

Không thể thay cursor Q1 bằng Q2 hoặc Q3. Cursor có thể chứa thông tin ranh giới của **một tập kết quả cụ thể**.

Một entity RemoteKeys khái niệm:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "remote_keys",
    primaryKeys = ["accountId", "queryKey"]
)
data class RemoteKeyEntity(
    val accountId: String,
    val queryKey: String,
    val nextCursor: String?,
    val endOfPaginationReached: Boolean
)
~~~

Ví dụ định danh query:

~~~text
notes:v1:sort=UPDATED_DESC:filter=ALL
notes:v1:sort=UPDATED_DESC:filter=PINNED
notes:v1:sort=TITLE_ASC:filter=ALL
~~~

Nếu có search text, tenant, locale, order direction hay phạm vi thời gian ảnh hưởng đến dataset, chúng phải thuộc identity của query theo cách canonical, không bị bỏ sót. Tên query ở ví dụ không phải token bí mật; **không lưu access token vào RemoteKeys**.

**Phân biệt hai trạng thái**: không có hàng RemoteKey vì **chưa tải lần nào** khác với đã tải hết trang và `nextCursor=null`. Cột `endOfPaginationReached` hoặc kiểu state phù hợp cần phân biệt rõ, tránh coi chưa có key là đã hết data.

### 13.2. Ghi page và remote key phải cùng transaction

Một ví dụ luồng kiến trúc, **pseudocode**, vì DAO/server cụ thể chưa được định nghĩa:

~~~kotlin
// PSEUDOCODE: không phải RemoteMediator đầy đủ.
val page = api.fetchPage(
    accountId = query.accountId,
    queryKey = query.key,
    cursor = requestedCursor
)

database.withTransaction {
    if (loadType == LoadType.REFRESH) {
        // Chỉ reset key/cache đúng query theo policy.
        // Không xóa ghi chú local còn pendingSync.
        remoteKeysDao.deleteForQuery(
            query.accountId,
            query.key
        )
    }

    notesDao.mergeRemoteWithoutOverwritingPending(
        accountId = query.accountId,
        rows = page.items
    )

    remoteKeysDao.upsert(
        RemoteKeyEntity(
            accountId = query.accountId,
            queryKey = query.key,
            nextCursor = page.nextCursor,
            endOfPaginationReached = page.nextCursor == null
        )
    )
}
~~~

**Vì sao cần transaction?** Nếu ghi `nextCursor` thành trang 3 nhưng những item trang 2 chưa được lưu do crash/lỗi, lần APPEND sau có thể **bỏ hẳn trang 2**. Cần commit dữ liệu và mốc tiếp nối nhất quán.

**Lưu ý không thể bỏ qua:**

1. `RemoteMediator.load(REFRESH/APPEND/PREPEND)` nên lấy cursor **đúng account/query**.
2. REFRESH không mặc nhiên có quyền xóa toàn bộ notes/offline drafts; phải tách remote cache và local writes.
3. Nếu local `pendingSync=true` hoặc local revision mới hơn server, `@Upsert` dữ liệu server cũ vô điều kiện **không an toàn**.
4. `initialize()` của RemoteMediator quyết định có cần initial remote refresh hay có thể dùng cache; khác với `PagingSource.getRefreshKey`.
5. Với response đến muộn của generation cũ cùng một query, cần kiểm tra generation/sync epoch hoặc cơ chế serialize phù hợp trước khi ghi RemoteKeys.
6. Với API cursor invalid/expired, cần refresh theo contract; đừng thử mãi cùng cursor đã hết hiệu lực.
7. Phân biệt `MediatorResult.Error` với `MediatorResult.Success(endOfPaginationReached=true)`; lỗi I/O không có nghĩa hết dữ liệu.

### 13.3. Không chỉ dựa vào việc UI hủy collection

`flatMapLatest` có thể dừng collection của query cũ khi đổi filter/account, nhưng request network cũ **có thể đã hoàn thành hoặc đang commit**. Data layer vẫn phải kiểm tra account/query của response trước khi ghi Room và RemoteKeys.

Nếu app logout A rồi login B, source account A không được ghi notes/keys vào account B. Đây vừa là vấn đề **tính đúng của phân trang**, vừa là **cô lập dữ liệu theo quyền truy cập**.

## 14. Khi dữ liệu thay đổi: UI identity, Room revision và WorkManager là ba trách nhiệm riêng

Một ghi chú có thể được sửa rồi đổi `updatedAtMillis`, làm thay đổi vị trí trong query. Ngoài identity ổn định ở UI, data layer phải xử lý **phiên bản bản ghi**.

~~~text
User chỉnh nội dung N-42
   |
   v
ViewModel -> Repository
   |
   v
Room UPDATE body + updatedAt + localRevision++
   |
   +--> Room PagingSource invalidated
   |      -> generation mới, N-42 đổi vị trí
   |
   +--> pendingSync=true -> WorkManager
                |
                v
             Server ACK revision N
                |
                v
       Room chỉ markSynced nếu
       localRevision == N
~~~

### 14.1. ACK cũ không được xóa pending mới

Timeline:

~~~text
T0: N-42 localRevision=5, pendingSync=true
T1: Worker đọc revision 5 và gửi server
T2: User chỉnh tiếp, Room revision=6, pendingSync=true
T3: Server trả ACK cho revision 5
T4: Worker định cập nhật sync status
~~~

Sai:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = :accountId AND noteId = :noteId;
~~~

Đúng về ý tưởng:

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :sentRevision
  AND pendingSync = 1;
~~~

ACK revision 5 ở T3 sẽ cập nhật **0 hàng**, giữ revision 6 chờ đồng bộ. Điều đó bảo vệ **dữ liệu**, không liên quan trực tiếp đến `LazyPagingItems.itemKey` nhưng rất cần cho app có Paging + WorkManager.

### 14.2. Không nâng updatedAt chỉ vì sync status đổi

Nếu `updatedAtMillis` phục vụ thứ tự **bài mới sửa trước**, đừng tăng trường đó vì Worker chỉ đổi `lastSyncAttempt` hoặc `pendingSync`. Nếu làm vậy, nhiều ghi chú có thể nhảy vị trí khi có tác vụ nền, dù người học không chỉnh nội dung.

Nên tách:

- `updatedAtMillis`: thời điểm nội dung nghiệp vụ được sửa.
- `lastSyncAttemptMillis`: thời điểm worker thử đồng bộ.
- `lastSyncedAtMillis`: thời điểm server xác nhận.
- `localRevision/serverRevision`: version để chống stale write.

Hãy ghi rõ các trường thời gian là **client time hay server time**; chúng không tự tương đương nếu đồng hồ lệch.

### 14.3. Không cho server refresh overwrite bản local dirty

Nếu local note N-42 đang `pendingSync=true` nhưng server trả phiên bản cũ, `dao.upsert(serverNote.toEntity())` có thể xóa dữ liệu người học vừa sửa offline. Cần merge theo field, version/ETag hoặc conflict policy, đồng thời commit với remote keys đúng transaction.

**Pagination correctness** và **conflict resolution** liên quan nhau: một bản ghi bị overwrite có thể làm sort key lùi và item thay đổi vị trí sai. Nhưng không nên tuyên bố thêm UI key là giải pháp cho overwrite.

## 15. RecyclerView PagingDataAdapter cũng cần identity nhất quán

Nếu app đang migrate từ Views/XML sang Compose, một màn có thể còn dùng `RecyclerView` và `PagingDataAdapter`. Khóa identity ở đó do `DiffUtil` định nghĩa:

~~~kotlin
import androidx.recyclerview.widget.DiffUtil

val NOTE_DIFF = object : DiffUtil.ItemCallback<NoteEntity>() {
    override fun areItemsTheSame(
        oldItem: NoteEntity,
        newItem: NoteEntity
    ): Boolean =
        oldItem.accountId == newItem.accountId &&
            oldItem.noteId == newItem.noteId

    override fun areContentsTheSame(
        oldItem: NoteEntity,
        newItem: NoteEntity
    ): Boolean = oldItem == newItem
}
~~~

- `areItemsTheSame` so sánh **identity**.
- `areContentsTheSame` so sánh **nội dung** để quyết định rebind.
- Không dùng timestamp hay index trong `areItemsTheSame`.
- `RecyclerView.Adapter.setHasStableIds(true)` là cơ chế riêng; không bắt buộc bật chỉ vì adapter nhận PagingData. Nếu dùng, `getItemId` phải thật sự ổn định/không va chạm.

Compose `itemKey` và RecyclerView `areItemsTheSame` phải dùng cùng định nghĩa bản ghi, không trộn account hoặc sort field.

## 16. Kiểm thử Room: timestamp trùng nhau và thứ tự xác định

### 16.1. Chuẩn bị data với collision

| accountId | noteId | updatedAtMillis |
| --- | --- | ---: |
| account-A | N-10 | 1800 |
| account-A | N-42 | 1700 |
| account-A | N-07 | 1700 |
| account-A | N-99 | 1600 |
| account-B | N-01 | 1900 |

Khi query `pagingNotes("account-A")`, thứ tự phải là:

~~~text
[N-10, N-42, N-07, N-99]
~~~

Không có `account-B:N-01`; N-42 trước N-07 do tie-breaker.

### 16.2. Instrumentation test với in-memory Room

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

~~~kotlin
import android.content.Context
import androidx.paging.PagingSource
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesPagingDaoTest {

    private lateinit var db: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
        dao = db.noteDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    private fun note(account: String, id: String, time: Long) =
        NoteEntity(
            accountId = account,
            noteId = id,
            title = "Note " + id,
            body = "",
            updatedAtMillis = time,
            isPinned = false,
            pendingSync = false,
            localRevision = 1
        )

    @Test
    fun equalTimestampsHaveDeterministicOrder() = runTest {
        dao.upsert(note("account-A", "N-07", 1700))
        dao.upsert(note("account-A", "N-42", 1700))
        dao.upsert(note("account-A", "N-10", 1800))
        dao.upsert(note("account-A", "N-99", 1600))
        dao.upsert(note("account-B", "N-01", 1900))

        val source = dao.pagingNotes("account-A")
        val result = source.load(
            PagingSource.LoadParams.Refresh(
                key = null,
                loadSize = 10,
                placeholdersEnabled = false
            )
        )

        val page =
            result as PagingSource.LoadResult.Page<Int, NoteEntity>

        assertEquals(
            listOf("N-10", "N-42", "N-07", "N-99"),
            page.data.map { it.noteId }
        )
    }
}
~~~

Test trên dùng Room thực trong Android runtime, không chạy bằng JVM thuần nếu thiếu môi trường Android. Dự án cần cấu hình Room, Paging, AndroidX Test và coroutines-test tương thích; ở bài này chưa chạy Gradle hoặc test.

`exportSchema=false` chỉ dành cho ví dụ tối giản; production nên export schema và có migration tests.

### 16.3. Test invalidation khi sort key đổi

Một test tích hợp đầy đủ nên:

1. Seed 50 ghi chú có ID duy nhất, một vài timestamp trùng.
2. Collect PagingData từ Pager với pageSize nhỏ.
3. Tải một vùng dữ liệu đầu; ghi nhận thứ tự và identity.
4. Update note gần cuối thành timestamp lớn nhất bằng DAO.
5. Kiểm tra source cũ invalidated/generation mới phát và note chuyển lên đầu theo truy vấn.
6. Assert mỗi identity xuất hiện một lần trong snapshot mới; click theo noteId đúng.
7. Thử tiếp thao tác xóa gần đầu, insert mới, đổi filter và chuyển account.

Có thể dùng các test utilities của Paging, `PagingDataDiffer` hoặc `asSnapshot` khi phù hợp phiên bản thư viện. Đừng dùng `Thread.sleep` để “chờ có race”; đồng bộ bằng coroutine test dispatcher và điều kiện rõ.

## 17. Test cursor, RemoteKeys và dữ liệu thay đổi giữa hai trang

### 17.1. Fake API kiểm tra load key

~~~text
Query Q1 = account-A / ALL / UPDATED_DESC

load(key=null):
  [N-50,N-42], nextCursor="q1-next-2"

load(key="q1-next-2"):
  [N-30,N-10], nextCursor=null
~~~

Bộ test `CursorNotesPagingSource` cần xác nhận:

- Request đầu `params.key=null` gọi API với cursor null.
- `LoadResult.Page.nextKey` của trang đầu đúng `"q1-next-2"`.
- Trang sau dùng chính cursor đó, không tự đặt nextKey bằng ID của N-42.
- `nextKey=null` ở trang cuối.
- IOException cho `LoadResult.Error` và Retry có đường chạy.
- `getRefreshKey` trả null, refresh bắt đầu lại trang đầu.
- Khi account/filter đổi, tạo source và cursor scope mới.

### 17.2. Hai ca OFFSET độc lập

~~~text
Case O1:
  T0 [A,B,C,D]; đã tải [A,B]
  Chèn X -> [X,A,B,C,D]
  OFFSET 2 LIMIT 2 -> [B,C] (B duplicate)

Case O2:
  T0 [A,B,C,D]; đã tải [A,B]
  Xóa A -> [B,C,D]
  OFFSET 2 LIMIT 2 -> [D] (C skipped)
~~~

Đây là hai **ca độc lập**, không cộng biến đổi O1 vào O2. Test này lý giải lỗi offset request tự viết; nó không nói rằng Room PagingSource luôn trình bày các trang sai theo mô hình đó, vì Room có invalidation/generation.

### 17.3. RemoteKeys account/filter/sort

~~~text
(account-A, Q1 ALL):    cursor-A-all-2
(account-A, Q2 PINNED): cursor-A-pin-2
(account-B, Q1 ALL):    cursor-B-all-2
~~~

Assert:

- APPEND Q2 không dùng cursor Q1.
- Account B không dùng cursor account A.
- REFRESH Q1 không tự xóa toàn bộ Q2/Q3 nếu policy chỉ yêu cầu Q1.
- Lỗi ghi page giữa transaction không khiến cursor tiến.
- Response cũ của một refresh không overwrite key/dữ liệu của generation mới mà app đang dùng.
- Note `pendingSync=true` không bị server page cũ đè mất.

### 17.4. Ma trận lỗi / tương thích

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| R1 | Cùng timestamp, ID khác | ORDER BY xác định |
| R2 | Chèn item trước offset | Mô hình OFFSET gây duplicate |
| R3 | Xóa item trước offset | Mô hình OFFSET gây skip |
| R4 | Sửa một item chưa tải làm nó chuyển lên trước cursor | Phải chấp nhận giới hạn live keyset hoặc có snapshot/refresh |
| R5 | Sửa một item đã tải làm nó chuyển về sau cursor | Có thể duplicate ở keyset live; policy rõ |
| R6 | Đổi account giữa APPEND | Không mang cursor/data account cũ sang account mới |
| R7 | Đổi filter/sort | Generation/cursor mới |
| R8 | API trả lỗi network ở APPEND | Footer Error + retry |
| R9 | API trả 401 | Yêu cầu phiên/refresh theo policy, không giả hết trang |
| R10 | Remote page ghi lỗi transaction | Data và cursor rollback cùng nhau |
| R11 | Worker ACK rev5 trong khi local rev6 | Giữ pending rev6 |
| R12 | Item thay vị trí nhưng vẫn same ID | State/click đi theo item, không theo index |
| R13 | Placeholder chưa tải | UI không dereference null; sử dụng `itemKey` |
| R14 | User chủ động đổi sort | Trải nghiệm scroll theo chính sách đã định |
| R15 | Offline vẫn có Room cache | UI hiển thị cache và remote error rõ ràng |

## 18. Kiểm thử Compose: state theo item, không theo index

Giả sử màn đã tải:

~~~text
index 0 -> A, key account-A:A
index 1 -> B, key account-A:B
index 2 -> C, key account-A:C
~~~

Người dùng mở menu của **B**. Một note **X** vừa insert đầu và Paging phát generation mới:

~~~text
index 0 -> X, key account-A:X
index 1 -> A, key account-A:A
index 2 -> B, key account-A:B
index 3 -> C, key account-A:C
~~~

**Kỳ vọng:** menu/selection gắn B tiếp tục thuộc **B**, không chuyển sang A chỉ vì A giờ ở index 1. Nếu state menu là map theo index hoặc Compose key = index, nguy cơ state đi nhầm item tăng mạnh.

Để kiểm thử:

1. Tạo danh sách fake có identity ổn định.
2. Mở menu của note B.
3. Phát dataset mới có X ở đầu.
4. Assert menu vẫn gắn với B hoặc đóng có chủ đích theo chính sách, **không** mở trên A.
5. Nhấn B và kiểm tra callback chuyển `accountId, noteId` đúng.
6. Lặp với xóa A, đổi timestamp của B, đổi filter và placeholders.

**Quan trọng:** không thể khẳng định một state cục bộ `remember` nhất định sẽ được giữ qua mọi PagingData generation chỉ vì có key. Với state ảnh hưởng nghiệp vụ hoặc cần survive removal/recreation, **hoist theo ID** trong ViewModel/saved state phù hợp; dùng stable key để giúp render identity nhất quán.

## 19. Hiệu năng: đúng key trước, đo rồi tối ưu

Màn phân trang chậm có thể do các nguyên nhân khác nhau:

| Dấu hiệu | Điều cần xem |
| --- | --- |
| Tải trang đầu chậm | Query/SQLite index, network, initialLoadSize |
| Tải trang tiếp chậm | API latency, cursor generation, prefetchDistance |
| Cuộn giật | Compose row quá nặng, recomposition, ảnh không tối ưu |
| Thay một trường nhỏ mà reload nhiều | Invalidation DB, write frequency, query scope |
| Mỗi lần WorkManager sync nhiều item lại nhảy thứ tự | Đang tăng updatedAt cho sync metadata, sort policy chưa đúng |
| Item duplicate | Source/cursor/snapshot, không sửa bằng tăng pageSize |
| Dùng nhiều RAM | Giữ PagingData/lifecycle sai, state row quá rộng |

### Gợi ý xử lý

- Cân nhắc index `(accountId,updatedAtMillis,noteId)`, đo bằng `EXPLAIN QUERY PLAN`.
- Nếu filter theo pinned/search, đánh giá index phụ phù hợp, tránh thêm index thừa.
- Đừng đặt mọi timestamp kỹ thuật làm `updatedAtMillis` nếu thứ tự mong muốn là **lần người học sửa nội dung**.
- Giữ row composable gọn, load ảnh có caching, phân biệt `contentType` theo cấu trúc item.
- Thử `pageSize`, `prefetchDistance` và `initialLoadSize` với dữ liệu đủ lớn; không lấy `20` làm số tối ưu chung.
- Dùng trace/profiler/Macrobenchmark nếu sản phẩm cần chỉ số startup/scroll; đo trên thiết bị và release-like build.
- Trước khi tối ưu, bảo đảm identity và ORDER BY đúng: một UI nhanh nhưng bỏ sót dữ liệu vẫn là lỗi.

## 20. Bảng lỗi thường gặp và quy trình chẩn đoán

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `ORDER BY updatedAtMillis` | Timestamp trùng, thứ tự chưa toàn phần | Thêm ID tie-breaker duy nhất |
| Dùng `index` làm key Compose | Insert/delete đổi vị trí | Dùng accountId/noteId |
| Dùng timestamp làm key | Trùng/đổi khi edit | Dùng ID bất biến |
| Trùng item do hai lần OFFSET | Snapshot dịch trước ranh giới | Cân nhắc cursor/snapshot/invalidation |
| Bỏ sót sau xóa trước OFFSET | Offset bỏ qua hàng mới ở vị trí cũ | Bảo đảm dataset/snapshot đúng |
| Cursor chỉ có timestamp | Các item cùng timestamp ở ranh giới | Dùng bộ sort key đầy đủ/opaque server cursor |
| Cursor giữ ở singleton | Trộn account/query | Scope key theo account/filter/sort |
| `getRefreshKey` số trang cho opaque cursor | Kiểu key không giống contract | Viết theo source, có thể refresh từ đầu |
| Cache một PagingSource instance | Source invalidated vẫn bị dùng | PagingSource factory tạo mới |
| Dùng `refresh()` trong thân Compose | Recomposition lặp request | Gọi theo event |
| Note thay vị trí, click mở sai note | Click dùng index | Truyền primary key |
| Server REFRESH ghi đè local pending | Merge không kiểm tra revision | Merge/version/conditional upsert |
| Worker ACK cũ xóa pending mới | Không guard revision | `WHERE localRevision=:sentRevision` |
| APPEND Q1 dùng remote key Q2 | Khóa remote không phân vùng | RemoteKeys theo query scope |
| UI state menu chuyển sang hàng khác | State theo vị trí | Hoist theo ID, stable itemKey |
| Chỉ test happy path data bất biến | Không tái hiện race | Test insert/delete/update giữa pages |

**Quy trình gỡ lỗi:**

1. Kiểm tra **identity** có bất biến theo note/account không.
2. Kiểm tra **ORDER BY** có tie-breaker duy nhất không.
3. Xác định page key đang là **offset, page index hay opaque cursor**.
4. Ghi rõ hai request có cùng snapshot/query generation không.
5. Với RemoteMediator, kiểm tra account/filter/sort trong RemoteKeys.
6. Kiểm tra Room invalidation, transaction và pendingSync/revision guard.
7. Kiểm tra Compose `itemKey`, click theo ID, trạng thái draft/selection.
8. Chạy test có dữ liệu thay đổi **giữa hai lần load**, không chỉ khi không có ghi.
9. Sau khi đúng về dữ liệu, đo DB query và cuộn để tối ưu hiệu năng.

## 21. Bài thực hành: giữ danh sách đúng trong lúc có thay đổi

### Dữ kiện đề bài

Danh sách ghi chú account `account-A` tại T0:

| noteId | updatedAtMillis | isPinned | title |
| --- | ---: | --- | --- |
| N-60 | 900 | false | Coroutines |
| N-50 | 800 | false | Flow |
| N-40 | 700 | true | Room |
| N-30 | 700 | false | DataStore |
| N-20 | 600 | false | Paging |
| N-10 | 500 | false | WorkManager |

Trang có `pageSize=2`. Thứ tự yêu cầu: `updatedAtMillis DESC,noteId DESC`. UI hiện đang dùng:

~~~kotlin
// CỐ TÌNH SAI: key là index.
items(
    count = pagingItems.itemCount,
    key = { index -> index }
) { index ->
    val note = pagingItems[index]
}
~~~

Backend cũ phân trang bằng OFFSET không giữ snapshot.

### Phần A — thứ tự và khóa UI

1. Sửa SQL `ORDER BY` đúng tie-breaker.
2. Hai ghi chú trang đầu là những ID nào? Hai ghi chú trang kế tiếp?
3. Hãy viết item key ổn định nếu noteId chỉ duy nhất trong account.
4. N-20 được sửa, timestamp đổi thành 950. Nó đi tới vị trí nào, và identity có đổi không?
5. Nếu menu của N-20 đang mở, state nên theo ID hay index?

### Phần B — hai ca OFFSET *độc lập*

Cho dataset **riêng**:

~~~text
T0 = [A,B,C,D,E,F]
pageSize = 2
Đã tải trang đầu [A,B]
~~~

- **B1:** chèn X ở đầu → `[X,A,B,C,D,E,F]`. Tính `OFFSET 2 LIMIT 2`. Item nào trùng?
- **B2:** **bắt đầu lại từ T0**, xóa A → `[B,C,D,E,F]`. Tính `OFFSET 2 LIMIT 2`. Item nào bị bỏ sót?

Không cộng kết quả B1 vào B2.

### Phần C — cursor và timestamp bằng nhau

API server trả:

~~~text
N-60(900), N-50(800)
cursor = (800, "N-50")
~~~

1. Viết điều kiện keyset cho DESC theo `(updatedAtMillis,noteId)`.
2. Vì sao khi tải sâu hơn, có N-40 và N-30 cùng timestamp 700, một cursor **chỉ có timestamp** có thể gây thiếu/trùng?
3. Nếu N-20 chưa tải rồi tăng timestamp từ 600 lên 950 trước lần APPEND, keyset live có chắc luôn trả N-20 không? Nếu không, cần chính sách UX/backend nào?

### Phần D — account/filter và đồng bộ

Có ba query:

~~~text
Q1 = account-A, ALL, UPDATED_DESC
Q2 = account-A, PINNED, UPDATED_DESC
Q3 = account-B, ALL, UPDATED_DESC
~~~

1. RemoteKey cần phân vùng theo những gì?
2. Có thể dùng cursor Q1 cho Q2/Q3 không?
3. Local N-20 có `pendingSync=true`; server REFRESH trả bản cũ. Được `@Upsert` mù không?
4. Worker gửi revision 5; trước ACK người dùng sửa thành revision 6. ACK cho 5 có thể đánh dấu revision 6 synced không?
5. Khi đổi sort thành TITLE_ASC, dùng lại cursor UPDATED_DESC có đúng không?

### Phần E — kiểm thử

Hãy lập ít nhất **sáu test cases** bao gồm: timestamp trùng, insert trước offset, delete trước offset, sửa timestamp làm note chuyển vị trí, đổi account/filter, ACK revision cũ và UI state đi theo identity. Trình bày input, hành động, expected result; không chỉ ghi PASS/FAIL chung chung.

### Tự đối chiếu

**A1.** Dùng:

~~~sql
ORDER BY updatedAtMillis DESC, noteId DESC
~~~

**A2.** T0 có thứ tự `N-60(900),N-50(800),N-40(700),N-30(700),N-20(600),N-10(500)`. Trang đầu **N-60,N-50**; trang sau **N-40,N-30**.

**A3.** Identity có thể là `accountId + ":" + noteId` nếu encoding không gây trùng. Với ID tùy ý, dùng encoding/ID toàn cục không nhập nhằng.

**A4.** N-20 vẫn là **N-20**; timestamp 950 đưa nó lên đầu thứ tự mới, trước N-60(900).

**A5.** Menu state theo **note identity** N-20, không theo index hoặc timestamp.

**B1.** `OFFSET 2 LIMIT 2` trên `[X,A,B,C,D,E,F]` trả **B,C**; **B trùng** với trang trước.

**B2.** Bắt đầu lại từ T0, xóa A còn `[B,C,D,E,F]`, `OFFSET 2 LIMIT 2` trả **D,E**; **C bị bỏ qua**.

**C1.** Truy vấn:

~~~sql
WHERE accountId = :accountId
  AND (
      updatedAtMillis < :cursorTime
      OR (
          updatedAtMillis = :cursorTime
          AND noteId < :cursorNoteId
      )
  )
ORDER BY updatedAtMillis DESC, noteId DESC
LIMIT :limit;
~~~

**C2.** Chỉ timestamp không phân biệt hai ID ở ranh giới 700; `<700` có thể bỏ item 700 còn chưa tải, `<=700` có thể lấy lại item đã thấy.

**C3.** **Không bảo đảm.** N-20 nhảy lên phía trước cursor; APPEND keyset live sau cursor cũ có thể không thấy nó. Có thể refresh, hiển thị “Có ghi chú mới”, hoặc dùng snapshot cursor theo hợp đồng server.

**D1.** Ít nhất **accountId + queryKey(filter,sort)** và các tham số có ảnh hưởng dataset.

**D2.** **Không.** Cursor chỉ hợp lệ với query/sort/account mà nó được tạo.

**D3.** **Không.** Cần merge/version policy bảo vệ local dirty; full upsert từ server có thể overwrite ghi chú offline.

**D4.** **Không.** DAO chỉ clear pending khi `localRevision==sentRevision` tại thời điểm ACK; revision 6 giữ pending khi nhận ACK 5.

**D5.** **Không.** TITLE_ASC là query/sort generation khác, cần cursor và remote keys mới đúng contract.

**E. Các test tiêu biểu:**

| Test | Setup | Expected |
| --- | --- | --- |
| E1 | N-40/N-30 cùng timestamp 700 | N-40 trước N-30 |
| E2 | Trang đầu A,B rồi insert X | Offset trang 2 lặp B |
| E3 | Trang đầu A,B rồi delete A | Offset trang 2 bỏ C |
| E4 | N-20 timestamp 600 → 950 | N-20 giữ ID, nhảy lên đầu generation mới |
| E5 | Q1 → Q2 → Q3 | Không dùng cursor/RemoteKey khác scope |
| E6 | Local rev6, ACK rev5 | pendingSync vẫn true |
| E7 | UI mở menu N-20 rồi insert ở đầu | Menu/callback không chuyển sang note khác |
| E8 | API APPEND IOException | Error và retry phù hợp |
| E9 | Transaction ghi page lỗi | RemoteKey không tiến riêng |
| E10 | Server refresh cũ khi local pending | Local chưa sync không bị mất |

**Chú ý quan trọng:** bài tập B1/B2 mô phỏng những OFFSET requests lấy từ **hai snapshots khác nhau**. Khi dùng Room PagingSource, còn có invalidation/generation để đánh giá; không kết luận Room chắc chắn bị lỗi như một nguồn OFFSET tự viết không quản lý snapshot.

## 22. Tổng kết và nguồn tham khảo

~~~mermaid
flowchart TD
    A["Dữ liệu Paging có thay đổi"] --> B["Identity của bản ghi?"]
    B --> C["Primary key ổn định: accountId + noteId"]
    C --> D["Compose itemKey / RecyclerView DiffUtil"]

    A --> E["Thứ tự query?"]
    E --> F["ORDER BY sort field + ID tie-breaker"]
    F --> G["Room PagingSource / invalidation"]

    A --> H["Khóa tải trang?"]
    H --> I{"Offset hay cursor?"}
    I -->|"Offset"| J["Drift nếu snapshot thay đổi"]
    I -->|"Cursor"| K["Key gắn query/sort/snapshot contract"]

    G --> L["Pager.flow -> ViewModel.cachedIn"]
    K --> M["RemoteMediator + scoped RemoteKeys"]
    M --> N["Room transaction, bảo vệ pending"]
    N --> L
    D --> O["LazyPagingItems UI"]
    L --> O
~~~

### Bảy quy tắc cần nhớ

1. **ID là danh tính:** không dùng index, timestamp hoặc page cursor để nhận diện một item.
2. **ORDER BY phải có tie-breaker duy nhất** trong query scope, kể cả khi các timestamp bằng nhau.
3. **OFFSET có thể lặp/bỏ sót** nếu dataset thay đổi giữa request; chỉ thêm tie-breaker chưa tạo snapshot.
4. **Cursor/keyset** tiếp tục theo mốc sort và giảm drift kiểu offset, nhưng trường sort đổi vẫn cần refresh/snapshot policy.
5. **Room PagingSource** tích hợp invalidation; tạo generation mới qua factory, không tái dùng source đã invalidated.
6. **Compose itemKey / DiffUtil identity** giúp state đi theo item, không tự sửa data duplicate hay conflict từ server.
7. **RemoteKeys** phải đúng account/filter/sort; cập nhật page + key nhất quán và bảo vệ ghi chú local pending trước phản hồi cũ. WorkManager ACK cần guard revision.

### Tài liệu chính thức và nguồn đọc thêm

1. [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview) — mô hình PagingSource, Pager và PagingData.
2. [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data) — Pager, Flow, ViewModel và UI.
3. [Android Developers — Page from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db) — RemoteMediator, Room và RemoteKeys.
4. [Android Developers — PagingSource API](https://developer.android.com/reference/kotlin/androidx/paging/PagingSource) — load key, invalidation và getRefreshKey.
5. [Android Developers — PagingConfig API](https://developer.android.com/reference/kotlin/androidx/paging/PagingConfig) — pageSize, prefetchDistance và placeholders.
6. [Android Developers — LazyPagingItems API](https://developer.android.com/reference/kotlin/androidx/paging/compose/LazyPagingItems) — refresh, retry, itemCount và LoadState.
7. [Android Developers — Paging Compose itemKey / itemContentType](https://developer.android.com/reference/kotlin/androidx/paging/compose/package-summary) — stable item keys và placeholders.
8. [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data) — query, DAO và Room PagingSource.
9. [Android Developers — Lists and grids in Compose](https://developer.android.com/develop/ui/compose/lists) — key ổn định trong lazy layouts.
10. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — dữ liệu local, sync và nguồn sự thật.
11. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — tác vụ nền và network constraints.
12. [Android Developers — Test Paging](https://developer.android.com/topic/libraries/architecture/paging/test-paging) — công cụ kiểm thử Paging flows.

*Ghi chú triển khai:* Đây là bài học tự chứa với ví dụ Kotlin/Room/Paging/Compose. Các đoạn network cursor source, RemoteMediator pseudocode, Room test và UI status là những **mảnh ghép minh họa**, không phải một dự án Android standalone có thể build nguyên trạng. Khi dùng thật, cần cấu hình dependency, Room schema/migrations, account authorization, DI, server cursor contract, transaction, UI semantics và kiểm thử trên thiết bị. **Không chạy Gradle hay Content QA chuyên môn ở bước STEP 4**; nhiệm vụ này chỉ ghi Markdown đúng đề bài và đổi trạng thái YAML sau khi đọc lại toàn văn.
