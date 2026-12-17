# Kiểm tra cuộn danh sách khi có ghi chú mới hoặc kết nối bị gián đoạn

Trong một ứng dụng học tập Android, người học đang cuộn đến ghi chú thứ 80 để đọc lại nội dung cũ. Đúng lúc đó, một ghi chú mới được tạo trên thiết bị khác và đồng bộ về. Nếu danh sách tự nhảy lên đầu, người học mất vị trí đang đọc. Nếu ứng dụng đang tải trang tiếp theo qua mạng rồi kết nối bị ngắt, danh sách có thể hiện spinner mãi, mất các mục đã tải hoặc thông báo sai rằng “không có ghi chú”.

Những vấn đề này không chỉ liên quan đến hiệu ứng cuộn. Chúng nằm ở giao điểm của **Paging 3**, **Jetpack Compose**, **Room**, **ViewModel**, **Flow** và, với kiến trúc ngoại tuyến, **RemoteMediator/WorkManager**. Một màn hình tốt phải giữ nội dung đang đọc khi có thể, thông báo về ghi chú mới theo cách không làm gián đoạn, và tách lỗi tải từ xa khỏi dữ liệu đã lưu cục bộ.

Bài học thuộc chương **Phân trang dữ liệu** của lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Ta sẽ dựng danh sách ghi chú từ Room, quan sát qua `Flow<PagingData<...>>`, hiển thị với `LazyColumn`, phân biệt các `LoadState`, xây chiến lược báo ghi chú mới và thiết kế ma trận kiểm thử cuộn trong các điều kiện khó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **danh sách đang có dữ liệu**, **trạng thái tải trang** và **vị trí cuộn**.
2. Tạo `PagingSource` từ Room với thứ tự ổn định và dùng `Pager`/`PagingConfig`.
3. Thu thập `Flow<PagingData<NoteRow>>` trong Compose bằng `collectAsLazyPagingItems()`.
4. Dùng **stable keys** và `LazyListState` để giảm tình trạng nhảy vị trí khi dữ liệu chèn, xóa hoặc đổi thứ tự.
5. Thiết kế chính sách khi **có ghi chú mới ở đầu danh sách**: giữ người học ở vị trí hiện tại hoặc cho chọn quay lại đầu.
6. Phân biệt `refresh`, `prepend` và `append` trong Paging load states.
7. Xử lý mất mạng khi đang tải trang tiếp theo mà vẫn hiển thị dữ liệu Room đã có.
8. Phân biệt `retry()` với `refresh()` và không thực hiện chúng vô hạn do recomposition.
9. Kiểm thử Room invalidation, RemoteMediator, đổi bộ lọc, đổi tài khoản, khôi phục màn hình và đồng bộ nền.
10. Nhận biết các giới hạn của việc giữ vị trí cuộn khi item biến mất, bộ lọc đổi hoặc tập dữ liệu bị thay thế hoàn toàn.

## 2. Tình huống mẫu: danh sách ghi chú theo thời gian

Giả sử mỗi ghi chú có:

~~~kotlin
data class NoteRow(
    val ownerId: String,
    val noteId: String,
    val title: String,
    val createdAtMillis: Long,
    val isPinned: Boolean,
    val pendingSync: Boolean
)
~~~

Ở chế độ đang xét, danh sách sắp xếp:

~~~sql
ORDER BY createdAtMillis DESC, noteId DESC
~~~

Tức ghi chú mới tạo thường đứng trước, còn `noteId` là tiêu chí phụ để có thứ tự ổn định nếu hai bản ghi có cùng thời điểm tạo.

Dữ liệu ví dụ:

| Vị trí trước cập nhật | Mã | Thời điểm tạo (giả định) |
|---:|---|---|
| 0 | N100 | Mới nhất |
| 1 | N099 | Cũ hơn |
| 2 | N098 | Cũ hơn nữa |
| ... | ... | ... |
| 79 | N021 | Đang đọc |
| 80 | N020 | Cũ hơn |

Khi N101 được đồng bộ về Room, N101 có thể được chèn ở vị trí 0:

~~~text
Trước:
N100, N099, N098, ..., N021, N020

Sau:
N101, N100, N099, N098, ..., N021, N020
~~~

Nếu ứng dụng giữ nguyên **chỉ số 79** mà không hiểu identity, người học có thể thấy bản ghi khác. Nếu dùng **khóa item ổn định**, Lazy list có thêm khả năng gắn vị trí nhìn thấy với đúng bản ghi.

Tuy vậy, khóa ổn định **không bảo đảm tuyệt đối** vị trí sẽ giữ nguyên trong mọi tình huống Paging invalidation, đổi query, item bị xóa hay process recreation. Ta phải thiết kế kỳ vọng có thể kiểm thử và có chính sách dự phòng.

## 3. Phân biệt ba thứ thường được gọi chung là “trạng thái danh sách”

Một màn phân trang có ít nhất ba lớp trạng thái:

| Lớp | Ví dụ | Thành phần sở hữu |
|---|---|---|
| **Dữ liệu** | Những Note nào tồn tại, thứ tự, cờ đồng bộ | Room, repository, server |
| **Trạng thái tải** | `refresh` đang chạy, `append` lỗi, hết trang | Paging 3 và nguồn dữ liệu |
| **Trạng thái cuộn/hiển thị** | Item đầu tiên đang thấy, offset, bảng “Có ghi chú mới” | `LazyListState` và UI state phù hợp |

Không đặt tất cả vào một Boolean `isLoading`. Ví dụ: khi `append` lỗi vì mất mạng, dữ liệu hiện có vẫn đọc được, nên **không được** chuyển toàn màn sang một lỗi che danh sách.

Ngược lại, nếu Room chưa từng trả một item nào và truy vấn cục bộ thất bại, màn hình có thể cần trạng thái lỗi toàn trang.

### 3.1. Paging không tự quyết định trải nghiệm cuộn

Paging biết tải và trình bày các trang dữ liệu. Nó không thể tự suy ra người học muốn:

- Giữ vị trí khi có một note mới.
- Tự cuộn lên đầu khi đang ở gần đầu.
- Đọc tiếp nội dung cũ dù dữ liệu vừa cập nhật.
- Đặt mốc “đã xem ghi chú mới”.
- Chuyển về đầu khi bộ lọc hoặc tài khoản thay đổi.

Đó là những **quyết định sản phẩm** cần được hiện thực và kiểm thử trong UI.

## 4. Sơ đồ luồng dữ liệu với Room là nguồn sự thật

Đối với một màn ghi chú có thể làm việc ngoại tuyến, luồng dữ liệu thường là:

~~~mermaid
flowchart TD
    API["Máy chủ ghi chú"] --> Sync["RemoteMediator hoặc WorkManager"]
    Sync --> Room["Room - notes + remote keys"]
    Room --> Source["Room PagingSource"]
    Source --> Pager["Pager / Flow<PagingData<NoteRow>>"]
    Pager --> VM["ViewModel cachedIn"]
    VM --> Compose["LazyPagingItems / LazyColumn"]
    Compose --> User["Người học cuộn danh sách"]
    User -->|"Nhấn tải lại / thử lại"| Compose
    Room -->|"Invalidation khi bảng thay đổi"| Source
~~~

**Hai đường cập nhật khác nhau:**

- **Paging + RemoteMediator:** phù hợp khi danh sách cần nạp trang remote vào Room trong khi người học duyệt. Room là nguồn hiển thị.
- **WorkManager:** phù hợp cho đồng bộ nền bền vững như gửi ghi chú chỉnh sửa, nhận thay đổi khi đáp ứng điều kiện, hoặc cập nhật dữ liệu theo tác vụ được lên lịch.

Có thể dùng cả hai, nhưng phải thống nhất dữ liệu, thứ tự, remote key và quy tắc xung đột. Không để hai cơ chế độc lập cùng xóa/chèn dữ liệu bừa bãi khi `REFRESH`.

### 4.1. Nếu không có backend phân trang

Với danh sách chỉ dùng Room cục bộ, một `Pager` dựa trên Room `PagingSource` là đủ. Không phải ứng dụng nào cũng cần RemoteMediator.

Lỗi mất mạng lúc đó **không phải lỗi của Room PagingSource** nếu mọi dữ liệu đã có trên thiết bị. Đồng bộ nền có thể lỗi, nhưng danh sách cục bộ vẫn tiếp tục hoạt động.

### 4.2. Nếu server phân trang nhưng vẫn muốn xem offline

Một thiết kế thường dùng là:

~~~text
Server page
    -> RemoteMediator tải và ghi transaction vào Room
    -> Room invalidates PagingSource
    -> Pager phát PagingData mới
    -> Compose cập nhật LazyColumn
~~~

Không truyền một list API trả về thẳng vào Composable rồi đồng thời hiển thị Room như hai nguồn sự thật cạnh tranh, trừ khi bạn có chiến lược hợp nhất rõ ràng.

## 5. Room entity và thứ tự ổn định

Ví dụ entity:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["ownerId", "noteId"],
    indices = [
        Index(value = ["ownerId", "createdAtMillis", "noteId"])
    ]
)
data class NoteEntity(
    val ownerId: String,
    val noteId: String,
    val title: String,
    val createdAtMillis: Long,
    val isPinned: Boolean,
    val pendingSync: Boolean
)
~~~

**Khóa chính ghép** cho phép A/N100 và B/N100 tồn tại độc lập khi mã ghi chú chỉ duy nhất trong phạm vi tài khoản. Index giúp hỗ trợ truy vấn theo owner và thứ tự; cần đo kế hoạch query và hiệu năng thực tế để quyết định cấu trúc index tối ưu.

### 5.1. DAO trả PagingSource

~~~kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE ownerId = :ownerId " +
        "ORDER BY createdAtMillis DESC, noteId DESC"
    )
    fun pagingSource(
        ownerId: String
    ): PagingSource<Int, NoteEntity>
}
~~~

Trong Room, `PagingSource` được tạo cho một truy vấn cụ thể. Khi bảng liên quan thay đổi, Room có thể **invalidate** nguồn phân trang hiện hành; Pager tạo một generation mới để thu thập snapshot cập nhật.

Không giữ một instance `PagingSource` rồi dùng lại cho nhiều generation. `pagingSourceFactory` của `Pager` phải tạo ra một source mới khi cần.

### 5.2. Vì sao ORDER BY cần quy tắc phá hòa?

Nếu chỉ dùng:

~~~sql
ORDER BY createdAtMillis DESC
~~~

và hai ghi chú có cùng timestamp, database không cam kết thứ tự giữa chúng khi không có điều kiện phụ. Khi phân trang bằng offset, thứ tự không quyết định có thể tạo item trùng hoặc trôi vị trí sau khi dữ liệu thay đổi.

Dùng cặp:

~~~sql
ORDER BY createdAtMillis DESC, noteId DESC
~~~

cho thứ tự có tính xác định trong phạm vi owner, miễn là `noteId` duy nhất theo owner.

**Thời gian tạo không đồng nghĩa thứ tự máy chủ tuyệt đối.** Đồng hồ các thiết bị có thể sai lệch. Nếu nghiệp vụ cần “mới nhất” theo một thứ tự chuẩn, nên xác định sort key/server sequence thích hợp, đặc biệt khi cùng một danh sách có bản ghi tạo offline.

### 5.3. Đừng tự đổi thứ tự khi chỉ sửa nội dung nếu UX không yêu cầu

Nếu danh sách sắp xếp `updatedAt DESC`, sửa một ghi chú cũ sẽ đẩy nó lên đầu. Điều này khác “có ghi chú mới”. Muốn kiểm tra riêng tình huống ghi chú mới chèn đầu, dùng trường **thời điểm tạo** hoặc khóa thứ tự phù hợp, và tách **bản ghi mới** khỏi **bản ghi cũ cập nhật**.

## 6. ViewModel tạo Pager và cache dữ liệu qua vòng đời

Một ViewModel đơn giản có thể sở hữu Flow phân trang theo một account:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.cachedIn
import androidx.paging.map
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class NotesListViewModel(
    private val dao: NotesDao,
    private val accountId: String
) : ViewModel() {

    val notes: Flow<PagingData<NoteRow>> =
        Pager(
            config = PagingConfig(
                pageSize = 25,
                prefetchDistance = 5,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                dao.pagingSource(accountId)
            }
        )
            .flow
            .map { pagingData ->
                pagingData.map { entity ->
                    NoteRow(
                        ownerId = entity.ownerId,
                        noteId = entity.noteId,
                        title = entity.title,
                        createdAtMillis = entity.createdAtMillis,
                        isPinned = entity.isPinned,
                        pendingSync = entity.pendingSync
                    )
                }
            }
            .cachedIn(viewModelScope)
}
~~~

Các giá trị `25` và `5` chỉ là điểm bắt đầu để thử nghiệm; `pageSize`, `prefetchDistance`, giới hạn cache và kích thước item cần được đo trên thiết bị và dữ liệu thật.

`cachedIn(viewModelScope)` giúp Flow của PagingData được chia sẻ/cache trong phạm vi ViewModel, đặc biệt khi cấu hình thay đổi và UI thu thập lại. Nó **không** biến danh sách thành dữ liệu bền vững sau mọi trường hợp process death, cũng không thay thế Room.

### 6.1. Không tạo Pager trong thân Composable

Không viết:

~~~kotlin
@Composable
fun WrongNotesList(dao: NotesDao, accountId: String) {
    val pagingFlow = Pager(
        PagingConfig(pageSize = 25)
    ) {
        dao.pagingSource(accountId)
    }.flow

    // Tạo Pager mới khi Composable chạy lại là thiết kế không tốt.
}
~~~

Composable có thể recomposition nhiều lần. Tạo Pager mới tùy tiện có thể thay đổi generation, lãng phí tải dữ liệu và gây khó giữ vị trí cuộn. Pager nên nằm trong ViewModel/repository phù hợp và phản ứng với **thay đổi điều kiện truy vấn**, không phản ứng với mọi lần vẽ lại.

### 6.2. Bộ lọc thay đổi cần generation mới có chủ đích

Nếu người học đổi từ khóa hoặc công tắc “Chỉ ghi chú ghim”, query Room có thể cần thay đổi. Khi đó ViewModel có thể kết hợp các StateFlow bộ lọc rồi dùng `flatMapLatest` tạo Pager mới:

~~~kotlin
val pagedNotes: Flow<PagingData<NoteRow>> =
    combine(queryFlow, pinnedOnlyFlow) { query, pinned ->
        NotesFilter(
            query = query.trim(),
            pinnedOnly = pinned
        )
    }
        .distinctUntilChanged()
        .flatMapLatest { filter ->
            repository.pagedNotes(
                ownerId = accountId,
                filter = filter
            )
        }
        .cachedIn(viewModelScope)
~~~

Đây là đoạn minh họa hợp đồng; `NotesFilter`, `queryFlow`, `pinnedOnlyFlow` và `repository.pagedNotes()` cần được định nghĩa. Nếu ô tìm kiếm nhận ký tự liên tục, có thể cân nhắc `debounce()` theo yêu cầu UX để tránh khởi tạo query quá dày. Không dùng `distinctUntilChanged()` như cách thay thế cho validation và quản lý tài khoản.

**Đổi bộ lọc là một tình huống khác chèn ghi chú mới.** Khi người học thay truy vấn, việc cuộn về đầu kết quả mới thường hợp lý; còn khi Room có thêm một note trong cùng truy vấn, cần ưu tiên giữ ngữ cảnh đọc.

## 7. Collect PagingData trong Jetpack Compose

Trong Compose, sử dụng dependency Paging Compose và API:

~~~kotlin
val pagingItems = viewModel.notes.collectAsLazyPagingItems()
~~~

Đừng dùng `collectAsStateWithLifecycle()` trực tiếp cho `Flow<PagingData<...>>` rồi tự xây cơ chế chia page. `collectAsLazyPagingItems()` tạo đối tượng `LazyPagingItems` có `itemCount`, các thao tác truy cập item, trạng thái tải và retry phù hợp với Lazy list.

Một route ví dụ:

~~~kotlin
@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel
) {
    val items = viewModel.notes.collectAsLazyPagingItems()
    val listState = rememberLazyListState()

    NotesPagedList(
        items = items,
        listState = listState
    )
}
~~~

Đây là cấu trúc route/screen. ViewModel phải được cung cấp đúng owner của navigation destination bằng factory/DI; `accountId` phải được xác nhận từ phiên, không lấy một ID route rồi tự coi là có quyền xem.

## 8. LazyColumn với stable item keys

Một phiên bản hiển thị danh sách:

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun NotesPagedList(
    items: LazyPagingItems<NoteRow>,
    listState: LazyListState
) {
    LazyColumn(state = listState) {
        items(
            count = items.itemCount,
            key = items.itemKey { note ->
                stableNoteKey(note)
            },
            contentType = items.itemContentType { "note" }
        ) { index ->
            val note = items[index]

            if (note == null) {
                NotePlaceholderRow()
            } else {
                NoteRowCard(note)
            }
        }
    }
}

fun stableNoteKey(note: NoteRow): String =
    "${note.ownerId.length}:${note.ownerId}:${note.noteId}"
~~~

`NotePlaceholderRow()` và `NoteRowCard()` là các Composable cần tự xây; đoạn ví dụ giả định các import Compose/Paging Compose tương ứng. `itemKey()` hỗ trợ xử lý các vị trí placeholder nếu Paging đang bật placeholders; ví dụ ViewModel ở mục 6 đã chọn `enablePlaceholders = false` nên null thường liên quan dữ liệu đang được tải/chưa sẵn sàng theo generation, không phải số item tổng của cả dataset.

Hàm `stableNoteKey()` mã hóa độ dài accountId cùng hai ID để tránh đụng độ do ký tự phân cách xuất hiện trong accountId. Nếu danh sách chỉ ever hiển thị một owner và phạm vi destination thay đổi rõ ràng, có thể chỉ dùng `note.noteId` khi nó duy nhất trong list; nhưng nhiều tài khoản cần cách ly cả key và state tương ứng.

### 8.1. Tại sao không dùng index làm key?

Một danh sách trước và sau cập nhật:

~~~text
Trước:
index 0 -> N100
index 1 -> N099
index 2 -> N098

Sau khi chèn N101:
index 0 -> N101
index 1 -> N100
index 2 -> N099
index 3 -> N098
~~~

Nếu identity của item là index, state của hàng N100 có thể gắn nhầm sang N101. Điều này đặc biệt nguy hiểm nếu hàng chứa checkbox, vùng nhập nháp hoặc trạng thái mở/đóng.

Dùng key dựa trên định danh bản ghi cho phép Lazy list nhận biết **cùng note N100 dù nó đã đổi chỉ số**.

### 8.2. Stable key hỗ trợ giữ vị trí, nhưng không phải lời hứa tuyệt đối

Trong một số trường hợp, Lazy layout có thể bảo toàn item đầu tiên đang nhìn thấy dựa trên key khi item chèn/xóa trước nó. Nhưng hành vi còn phụ thuộc generation Paging, placeholders, sự hiện diện của item trong snapshot, thứ tự và các thay đổi cấu trúc của LazyColumn.

Vì vậy không được viết requirement “mỗi lần thêm note chắc chắn không bao giờ di chuyển một pixel” chỉ vì đã thêm `itemKey()`. Hãy kiểm tra **identity của item đang đọc** và sai lệch vị trí ở mức chấp nhận được trong các tình huống thực.

### 8.3. Khóa phải ổn định trong vòng đời danh sách

Không dùng:

~~~kotlin
key = { java.util.UUID.randomUUID().toString() }
~~~

Khóa mới trên mỗi lần render khiến Compose coi những item cũ như những item mới. Không dùng title vì title có thể sửa. Nếu account và noteId là khóa nghiệp vụ, tạo key có thể so sánh ổn định qua các lần phát dữ liệu.

## 9. LazyListState và ý nghĩa vị trí cuộn

`rememberLazyListState()` tạo state cho LazyColumn. Hai thuộc tính thường được quan sát:

~~~kotlin
val firstIndex = listState.firstVisibleItemIndex
val firstOffset = listState.firstVisibleItemScrollOffset
~~~

- `firstVisibleItemIndex`: vị trí item đầu tiên trong **cấu trúc LazyColumn hiện tại**, có thể tính cả header/footer nếu chúng được thêm như items.
- `firstVisibleItemScrollOffset`: độ lệch cuộn của item đó.

Hai giá trị này giúp xác định người học đang gần đầu danh sách hay ở rất sâu. Nhưng chúng không tự nhận diện note nào đang ở vị trí đó.

### 9.1. Khác biệt giữa lưu index và lưu item identity

Nếu ghi nhớ “index = 80” rồi chèn một bản ghi trước nó, index 80 có thể trỏ note khác. Nếu ghi nhớ **khóa của note đầu tiên đang thấy**, ta có thể kiểm tra đúng bản ghi khi dữ liệu thay đổi.

Trong nhiều tình huống, Lazy list sẽ tự xử lý dựa trên key. Không cần can thiệp thủ công vào mọi lần Room invalidation; code ép `scrollToItem(oldIndex)` sau mỗi refresh thậm chí có thể gây nhảy vị trí.

### 9.2. rememberLazyListState và khôi phục

`rememberLazyListState()` sử dụng cơ chế lưu state thích hợp của Compose để hỗ trợ khôi phục vị trí qua những trường hợp tái tạo UI được hỗ trợ. Tuy vậy:

- Nó không lưu toàn bộ tập dữ liệu Paging.
- Sau process recreation, Room/Pager có thể đưa ra generation khác.
- Nếu item cũ đã bị xóa hoặc bộ lọc đã đổi, không thể bảo đảm khôi phục đúng nội dung trước đó.
- Nếu người dùng cố ý đổi account, việc tái sử dụng vị trí cũ thường **không hợp lý**.

Đừng sao chép state cuộn của account A sang danh sách B chỉ vì cả hai dùng cùng Composable.

## 10. Chính sách khi có ghi chú mới ở đầu

Một thiết kế thân thiện thường phân biệt **người học đang ở gần đầu** và **đang đọc sâu trong danh sách**.

| Vị trí người học | Ghi chú mới đến | Hành vi đề xuất |
|---|---|---|
| Đang ở đầu, chưa cuộn xuống đáng kể | N101 được thêm ở đầu | Cho phép nội dung mới hiện, có thể giữ ở đầu theo UX |
| Đang đọc N021 ở sâu | N101 được thêm ở đầu | Cố giữ ngữ cảnh N021; hiện banner “Có ghi chú mới” |
| Đang nhập trong một item | N101 được thêm | Không tự cướp focus hoặc kéo màn hình |
| Đang kéo/cuộn động lực | N101 được thêm | Tránh tự gọi `animateScrollToItem(0)` gây gián đoạn |
| Đã đổi bộ lọc | Query kết quả khác | Thường đưa về đầu kết quả mới theo chính sách |
| Đã đổi tài khoản | Dataset thuộc owner mới | Tạo/đặt lại ngữ cảnh cuộn của account mới |

Đây là **gợi ý thiết kế**, không phải quy tắc Paging tự áp đặt.

### 10.1. Vì sao nên có banner “Có ghi chú mới”?

Nếu người học ở sâu trong danh sách, việc tự cuộn lên đầu làm mất điểm đang đọc. Một banner không chặn có thể ghi:

~~~text
Có 3 ghi chú mới
[Đến ghi chú mới]
~~~

Người học chọn khi sẵn sàng. Nội dung mới vẫn được Room/Paging tải vào dataset; banner chỉ biểu thị rằng người học **chưa chủ động trở lại vùng đầu**.

### 10.2. Đếm itemCount tăng không phải cách phát hiện ghi chú mới

Không nên:

~~~kotlin
if (pagingItems.itemCount > previousCount) {
    showNewNotesBanner = true
}
~~~

Vì `itemCount` có thể tăng khi tải `append`, đổi filter, thay placeholder, hoặc nhận một generation khác. Nó không có nghĩa **đã tạo thêm ghi chú mới**.

Ngay cả khi số lượng giữ nguyên, một note mới có thể được chèn đồng thời với một note cũ bị xóa. Cần tín hiệu nghiệp vụ riêng dựa trên **định danh và mốc đã xem**, không dựa vào count thô của Paging.

## 11. Theo dõi ghi chú mới bằng mốc nhìn thấy hoặc sự kiện dữ liệu

Có vài chiến lược:

1. **Tín hiệu từ repository:** repository báo có bản ghi mới của account hiện hành; ViewModel giữ trạng thái thông báo chưa xem.
2. **Mốc thứ tự đã xem:** nếu hệ thống có sequence đơn điệu theo account, truy vấn số note có `sequence > lastSeenSequence`.
3. **Khóa note đầu hiện tại:** so sánh đầu danh sách trước/sau cập nhật, nhưng cần phân biệt insert với reorder, item chưa load và bộ lọc thay đổi.

Chiến lược (2) rõ ràng nếu có **sequence ổn định, đơn điệu và tương thích với thứ tự hiển thị**. Không nên coi timestamp do các thiết bị tự tạo là sequence tuyệt đối khi đồng hồ có thể lệch.

Một kiểu state:

~~~kotlin
data class NewNotesNotice(
    val count: Int = 0,
    val ownerId: String? = null
) {
    val isVisible: Boolean
        get() = count > 0
}
~~~

State này có thể được ViewModel xây từ Flow riêng của repository. Không đặt “đã xem” vào `PagingData` chỉ để điều khiển một banner UI.

### 11.1. Query với lastSeenSequence (giả định)

Nếu schema có sequence do hệ thống bảo đảm:

~~~sql
SELECT COUNT(*)
FROM notes
WHERE ownerId = :ownerId
  AND createdSequence > :lastSeenSequence;
~~~

Cần định nghĩa mốc này theo **tài khoản**, cập nhật khi người dùng thực sự xem phần đầu hoặc bấm **Đến ghi chú mới**, và lưu mốc ở nơi phù hợp với yêu cầu khôi phục.

Đoạn SQL chỉ đúng nếu `createdSequence` là thứ tự đơn điệu của những ghi chú mà sản phẩm coi là mới. Nếu dữ liệu được import/backfill với sequence cũ hoặc note được sắp xếp theo một khóa khác, cần đổi chiến lược.

### 11.2. Không đánh dấu đã xem ngay khi Room nhận note

Mất ý nghĩa nếu repository cập nhật `lastSeenSequence` mỗi lần nhận thay đổi, ngay cả khi người học đang đọc sâu. Hãy để sự kiện “đã xem vùng mới” xuất phát từ hành vi hoặc vị trí giao diện theo chính sách.

### 11.3. Cẩn trọng khi app vừa khởi động

Khi màn hình được mở lần đầu, không nên coi tất cả ghi chú đã có trong Room là “ghi chú mới” rồi hiện banner hàng trăm mục. Cần một mốc baseline hợp lý cho phiên xem hiện tại, hoặc lưu `lastSeenSequence` theo sản phẩm.

Nếu chưa có dữ liệu baseline, hãy phân biệt **tải danh sách lần đầu** với **có ghi chú thêm vào sau khi người học bắt đầu đọc**.

## 12. Banner và hành động “Đến ghi chú mới” trong Compose

Ví dụ component nhận số ghi chú mới và callback:

~~~kotlin
@Composable
fun NewNotesBanner(
    newCount: Int,
    onGoToTop: () -> Unit
) {
    if (newCount <= 0) return

    Row(
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text("Có $newCount ghi chú mới")

        TextButton(onClick = onGoToTop) {
            Text("Đến ghi chú mới")
        }
    }
}
~~~

Trong ứng dụng đa ngôn ngữ, dùng `pluralStringResource()` cho câu phụ thuộc số lượng; `"Có $newCount ghi chú mới"` chỉ là ví dụ ngắn cho logic UI.

Nơi điều phối:

~~~kotlin
@Composable
fun NotesWithNewBanner(
    items: LazyPagingItems<NoteRow>,
    newCount: Int,
    onNewNotesViewed: () -> Unit
) {
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()

    Column {
        NewNotesBanner(
            newCount = newCount,
            onGoToTop = {
                scope.launch {
                    listState.animateScrollToItem(0)
                    onNewNotesViewed()
                }
            }
        )

        Box(modifier = Modifier.weight(1f)) {
            NotesPagedList(
                items = items,
                listState = listState
            )
        }
    }
}
~~~

Đoạn code giả định import Compose layout, Coroutine launch và các component đã định nghĩa trước đó. `onNewNotesViewed()` là event về ViewModel/repository để cập nhật mốc đã xem; mã không tự tính mốc bằng cách tăng count.

**Lưu ý:** dữ liệu mới có thể đã được ghi Room nhưng Paging đang chuyển generation. Bấm “Đến đầu” đưa list về item đầu của snapshot hiện đang được trình bày; không bảo đảm đồng thời mọi cập nhật server đã tới. Nếu UX yêu cầu mốc chính xác, cần gắn event đã xem với **khóa/sequence của ghi chú đầu thực sự nhìn thấy**, không chỉ việc gọi `animateScrollToItem(0)` hoàn thành.

### 12.1. Đừng đặt banner thành một item ở đầu nếu không tính đến index

Có thể đặt banner trong `LazyColumn`:

~~~kotlin
item(key = "new_notes_banner") {
    NewNotesBanner(...)
}
~~~

Nhưng khi banner xuất hiện/biến mất, cấu trúc chỉ số của Lazy list thay đổi. Nếu cũng gọi `animateScrollToItem(0)`, vị trí 0 có thể là banner chứ không phải note mới.

Để giảm rủi ro, ví dụ trên đặt banner **ngoài** LazyColumn. Nếu có header/footer trong list, cần dùng key ổn định cho header và quản lý index theo cấu trúc thực tế.

### 12.2. Không tự cuộn lên đầu khi người dùng đang đọc

Sai:

~~~kotlin
LaunchedEffect(newCount) {
    if (newCount > 0) {
        listState.animateScrollToItem(0)
    }
}
~~~

Cách này có thể kéo người dùng khỏi vị trí hiện tại mỗi lần có note mới. Nếu sản phẩm muốn auto-scroll khi đang ở đầu, chỉ thực hiện có điều kiện rõ ràng và kiểm tra cả trạng thái thao tác của người dùng.

## 13. Khi nào coi là “đang ở gần đầu danh sách”?

Một tiêu chí đơn giản:

~~~kotlin
val nearTop by remember {
    derivedStateOf {
        listState.firstVisibleItemIndex == 0 &&
            listState.firstVisibleItemScrollOffset < 80
    }
}
~~~

`80` ở đây là **pixel** offset trong `LazyListState`, không phải dp; chỉ là ngưỡng thử nghiệm, cần điều chỉnh theo giao diện/thử trên nhiều mật độ màn hình. Nếu cần ngưỡng dp, chuyển đổi bằng `LocalDensity`.

### 13.1. Chỉ số gần đầu không đủ để xác nhận người dùng thực sự thấy note mới

Nếu header che viewport, một item cao bất thường, hoặc list đang chờ cập nhật Paging, có thể `firstVisibleItemIndex == 0` nhưng ghi chú mới chưa hiển thị đầy đủ. Cần cân nhắc `layoutInfo.visibleItemsInfo` và key của item nếu sản phẩm đòi mốc xem chính xác.

Đừng xây một thuật toán nặng kiểm tra từng frame khi UX chỉ cần banner gần đúng; cũng đừng tự công bố người dùng “đã xem” một note nếu chưa có bằng chứng đủ mạnh.

### 13.2. Khi đang kéo, tránh giành quyền scroll

`listState.isScrollInProgress` cho biết đang có hoạt động scroll (kéo, fling hoặc animation do app khởi tạo). Nếu thực hiện auto-scroll, nên tránh lúc người dùng đang thao tác:

~~~kotlin
val canAutoFollowTop =
    nearTop && !listState.isScrollInProgress
~~~

Đây là một điều kiện hỗ trợ, không phải toàn bộ chính sách. Ví dụ việc bắt đầu animation của app cũng làm `isScrollInProgress` trở thành true, nên cần xác định ý định scroll tự động và tương tác của người dùng một cách riêng biệt.

### 13.3. Dùng snapshotFlow cho sự kiện thay đổi vị trí

Nếu ViewModel cần biết người dùng đã tới đầu:

~~~kotlin
LaunchedEffect(listState) {
    snapshotFlow {
        listState.firstVisibleItemIndex == 0 &&
            listState.firstVisibleItemScrollOffset == 0
    }
        .distinctUntilChanged()
        .collect { atTop ->
            if (atTop) {
                onReachedTop()
            }
        }
}
~~~

Đoạn code cần được đặt trong một Composable, với `onReachedTop` ổn định hoặc được xử lý bằng `rememberUpdatedState` khi callback thay đổi. Cần import `snapshotFlow` và Flow operators.

Không gọi `onReachedTop()` để xóa thông báo chưa đọc ngay khi state đầu tiên khởi tạo bằng index 0, nếu yêu cầu của sản phẩm là “đã xem note mới”. Hãy gắn event với một mốc dữ liệu đã tải và một hành vi thực sự.

## 14. Phân biệt LoadState.refresh, prepend và append

Paging 3 dùng `CombinedLoadStates` để mô tả các pha tải:

| Load type | Khi nào | Phản hồi UI thường phù hợp |
|---|---|---|
| `refresh` | Tải generation hoặc làm mới dataset | Có thể là trạng thái toàn trang khi chưa có item |
| `prepend` | Cần trang dữ liệu phía trước phạm vi hiện có | Indicator/lỗi ở phía trước nếu có ý nghĩa |
| `append` | Cần trang dữ liệu phía sau phạm vi hiện có | Spinner/lỗi ở cuối danh sách |
| `NotLoading` | Loại tải tương ứng không đang chạy | Có thể kèm `endOfPaginationReached` |
| `Error` | Lỗi từ nguồn tải tương ứng | Cho retry theo vị trí và nguyên nhân |

Trong danh sách sắp xếp mới → cũ, khi người dùng cuộn xuống phía cuối, thường cần `append` để lấy các ghi chú cũ hơn. **Ghi chú mới được chèn ở đầu** do Room cập nhật không đồng nghĩa Paging bắt buộc thực hiện `prepend` trong mọi cấu hình.

### 14.1. Những trường hợp rất khác nhau

- `refresh Loading`, `itemCount == 0`: màn chưa có dữ liệu có thể vẽ → loading toàn trang.
- `append Loading`, đã có 80 items: giữ 80 items và hiện spinner nhỏ cuối list.
- `append Error`, đã có 80 items: giữ 80 items, hiện lỗi và nút Thử lại ở cuối.
- `refresh Error` nhưng đã có Room items: thường vẫn nên hiển thị items cũ, đồng thời có cảnh báo nguồn từ xa.
- `refresh NotLoading`, `itemCount == 0`: có thể là empty state, **sau khi** nguồn đã xác nhận và không có lỗi cần hiển thị.

## 15. Màn Paging Compose với Loading, Error và retry

Một ví dụ tổ chức UI:

~~~kotlin
import androidx.paging.LoadState

@Composable
fun NotesPagingScreen(
    items: LazyPagingItems<NoteRow>,
    listState: LazyListState
) {
    val refreshState = items.loadState.refresh

    when {
        items.itemCount == 0 &&
            refreshState is LoadState.Loading -> {
            FullScreenLoading()
        }

        items.itemCount == 0 &&
            refreshState is LoadState.Error -> {
            FullScreenError(
                onRetry = { items.retry() }
            )
        }

        items.itemCount == 0 &&
            refreshState is LoadState.NotLoading -> {
            EmptyNotesContent()
        }

        else -> {
            Column {
                if (refreshState is LoadState.Loading) {
                    LinearProgressIndicator()
                }

                if (refreshState is LoadState.Error) {
                    InlineLoadError(
                        onRetry = { items.retry() }
                    )
                }

                Box(modifier = Modifier.weight(1f)) {
                    NotesPagedListWithFooter(
                        items = items,
                        listState = listState
                    )
                }
            }
        }
    }
}
~~~

`FullScreenLoading`, `FullScreenError`, `EmptyNotesContent`, `InlineLoadError` và `NotesPagedListWithFooter` là các thành phần ứng dụng cần định nghĩa. Ví dụ chỉ minh họa **thứ tự ưu tiên hiển thị**; trong sản phẩm có RemoteMediator cần xem thêm trạng thái nguồn dữ liệu/remote và chính sách offline để phân biệt “thật sự rỗng” với “chưa có cache và không thể kết nối”.

### 15.1. Footer cho append loading/error

~~~kotlin
@Composable
fun NotesPagedListWithFooter(
    items: LazyPagingItems<NoteRow>,
    listState: LazyListState
) {
    LazyColumn(state = listState) {
        items(
            count = items.itemCount,
            key = items.itemKey { note -> stableNoteKey(note) }
        ) { index ->
            val note = items[index]
            if (note != null) {
                NoteRowCard(note)
            } else {
                NotePlaceholderRow()
            }
        }

        when (items.loadState.append) {
            is LoadState.Loading -> {
                item(key = "append_loading") {
                    LinearProgressIndicator()
                }
            }

            is LoadState.Error -> {
                item(key = "append_error") {
                    TextButton(onClick = { items.retry() }) {
                        Text("Không tải được trang tiếp. Thử lại")
                    }
                }
            }

            is LoadState.NotLoading -> Unit
        }
    }
}
~~~

Điều quan trọng: **lỗi append không được làm mất những note đã được tải**. Với một `LazyColumn` đã có 80 items, footer lỗi chỉ bổ sung cách retry, không thay nội dung bằng một `ErrorScreen` trống.

### 15.2. Lưu ý về key của footer

Nếu các note có key dạng String có thể trùng với `"append_loading"` hoặc `"append_error"`, Lazy list có thể gặp duplicate keys. Thiết kế stableNoteKey với prefix có namespace riêng (ví dụ `"note:..."`) và footer `"status:append"` để chắc chắn không trùng.

Nếu hai trạng thái footer loại trừ nhau, dùng một key ổn định `"status:append"` cũng có thể phù hợp; thay nội dung trạng thái mà không làm đổi vị trí identity của khu vực footer. Cần cân nhắc cách nó ảnh hưởng scroll offset ở cuối list.

## 16. RemoteMediator và trạng thái nguồn/remote

Khi Paging sử dụng Room làm nguồn dữ liệu và `RemoteMediator` để nạp remote pages, `CombinedLoadStates` có các chiều:

~~~kotlin
val combined = items.loadState

val sourceRefresh = combined.source.refresh
val remoteRefresh = combined.mediator?.refresh

val sourceAppend = combined.source.append
val remoteAppend = combined.mediator?.append
~~~

**Điểm cần hiểu:** `loadState.refresh` và `loadState.append` ở cấp combined cung cấp trạng thái thuận tiện cho UI nhưng không đồng nghĩa “đây là lỗi của Room”. Khi có RemoteMediator, hãy phân biệt **dữ liệu cục bộ đọc được** với **tác vụ mạng thất bại** để tạo phản hồi đúng.

Nếu remote refresh lỗi nhưng Room đang chứa 80 ghi chú, thiết kế offline-first nên:

1. Giữ danh sách Room hiển thị.
2. Báo rằng nội dung có thể chưa được làm mới từ máy chủ.
3. Cho phép retry khi người dùng muốn.
4. Không xóa Room chỉ vì request mạng thất bại.
5. Không tuyên bố “không có ghi chú” khi chỉ biết server tạm thời không truy cập được.

### 16.1. RemoteMediator.load làm gì?

`RemoteMediator` thường điều phối:

~~~text
REFRESH:
  Xác định cách lấy page đầu từ server.
  Nhận response.
  Trong transaction Room:
    Cập nhật bản ghi/remote keys theo chính sách.
  Trả MediatorResult.Success hoặc Error.

APPEND:
  Đọc remote key/cursor của page tiếp theo.
  Nếu đã hết -> Success(endOfPaginationReached=true).
  Nếu còn -> tải page và cập nhật Room/remote key.

PREPEND:
  Quyết định có cần tải phía trước hay không.
  Với nguồn chỉ phân trang về quá khứ có thể báo đã hết phía trước.
~~~

Đây là **giả mã nghiệp vụ**, không phải class `RemoteMediator` có thể biên dịch trực tiếp. Tùy API, server có thể dùng `nextCursor`, page number, timestamp hoặc keyset pagination.

### 16.2. Remote keys phải có scope theo account và filter

Nếu server trả cursor `next="abc"` cho tài khoản A, không được dùng cursor đó để nạp dữ liệu B. Tương tự, remote keys của bộ lọc “ghi chú ghim” không nên trộn với bộ lọc tất cả ghi chú nếu API pagination trả các dãy khác nhau.

Một schema remote key có thể dùng:

~~~kotlin
@Entity(
    tableName = "notes_remote_keys",
    primaryKeys = ["ownerId", "feedKey"]
)
data class NotesRemoteKey(
    val ownerId: String,
    val feedKey: String,
    val nextCursor: String?
)
~~~

`feedKey` đại diện cho nguồn danh sách/bộ lọc mà server định nghĩa; phải được tạo nhất quán, không chứa thông tin riêng tư ngoài yêu cầu.

### 16.3. Không xóa note offline chưa sync khi refresh

Một `REFRESH` không nên tự động:

~~~sql
DELETE FROM notes WHERE ownerId = :ownerId;
~~~

nếu bảng chứa cả những ghi chú chưa đồng bộ do người dùng tạo ở chế độ offline. Thao tác xóa sạch có thể làm mất bản nháp và khiến UI mất anchor cuộn.

Cần chính sách merge:

- Bản ghi đã đồng bộ và không có sửa cục bộ có thể được thay theo server.
- Bản ghi `pendingSync=true` phải được bảo vệ hoặc hợp nhất có kiểm soát.
- Bản ghi bị server xóa cần tombstone hoặc trạng thái hợp lệ.
- Remote keys và dữ liệu được cập nhật transactionally khi phù hợp.
- Quy tắc conflict, revision và owner phải được thống nhất giữa RemoteMediator/WorkManager.

## 17. retry() và refresh() khác nhau ở mục đích

Hai API trên `LazyPagingItems` thường bị gọi nhầm:

| API | Mục đích | Trường hợp sử dụng |
|---|---|---|
| `items.retry()` | Thử lại những tác vụ load đã lỗi trong generation hiện tại | Người dùng nhấn **Thử lại** sau append/refresh error |
| `items.refresh()` | Làm mới PagingData và tạo đường tải lại dữ liệu/generation mới | Người dùng kéo để làm mới; yêu cầu lấy snapshot mới |
| Room invalidation | Nguồn phát thay đổi do dữ liệu Room đổi | Ghi chú mới/xóa/sửa trong Room |
| WorkManager sync | Công việc nền với constraints/retry | Đồng bộ ngoại tuyến không phụ thuộc màn hình |

### 17.1. Khi mất mạng lúc append

Người học có 80 ghi chú đã tải, Paging đang nạp trang 4 nhưng mạng mất:

~~~text
Danh sách: vẫn hiển thị 80 ghi chú trong Room.
Append: Error.
Footer: "Không tải được thêm ghi chú. Thử lại".
Khi kết nối phục hồi: người học có thể nhấn Thử lại.
~~~

Trong tình huống này, `retry()` phản ánh đúng ý định: thử lại thao tác tải bị lỗi.

Không cần gọi `refresh()` chỉ để xử lý một lỗi append nếu điều đó khiến danh sách phải khởi động lại không cần thiết hoặc làm vị trí cuộn khó ổn định hơn.

### 17.2. Khi người dùng chủ động làm mới toàn bộ

Kéo để làm mới hoặc nhấn nút “Làm mới” có thể gọi:

~~~kotlin
items.refresh()
~~~

Với RemoteMediator, việc refresh có thể kích hoạt nạp từ xa theo policy và tạo Paging generation mới. Khi Room invalidation tự xảy ra sau sync, thường không cần thêm một lời gọi refresh thủ công mỗi lần bảng đổi.

### 17.3. Không gọi retry liên tục trong composition

Sai:

~~~kotlin
if (items.loadState.append is LoadState.Error) {
    items.retry() // Side effect trong thân Composable!
}
~~~

Compose có thể recomposition liên tục, dẫn đến retry storm khi mạng chưa trở lại. Đặt retry trong callback nút bấm hoặc trong một effect có điều kiện và vòng đời được kiểm soát thật rõ; mặc định nên để người dùng quyết định hoặc dùng cơ chế retry đã được lập kế hoạch.

### 17.4. Không retry vô hạn khi server trả lỗi không thể tự khỏi

Nếu account không còn quyền (401/403), dữ liệu bị từ chối (validation) hoặc cursor không hợp lệ, lặp retry mà không thay đổi điều kiện không giải quyết nguyên nhân. Tầng RemoteMediator/repository nên phân loại lỗi, cập nhật phiên đăng nhập hoặc tái tạo query hợp lệ theo chính sách.

## 18. Kết nối bị gián đoạn khi có dữ liệu cache và khi chưa có

Hai trường hợp nhìn giống nhau ở mạng nhưng khác nhau ở UI:

### 18.1. Có cache Room

~~~text
Network: offline
Room: 80 ghi chú cũ
Paging source: NotLoading / các trang có thể đọc
Remote mediator: Error khi cần page tiếp
UI: vẫn hiển thị 80 ghi chú + footer lỗi
~~~

Đây là ưu điểm của offline-first: người dùng không mất nội dung đã có trên thiết bị.

### 18.2. Thiết bị mới, chưa có cache

~~~text
Network: offline
Room: không có ghi chú
Remote mediator: Error khi nạp page đầu
UI: không thể tải danh sách, có nút Thử lại
~~~

Không thể kết luận “người dùng chưa có ghi chú nào” khi server không truy cập được và Room chưa có snapshot. Thay vì empty state, báo **“Chưa có dữ liệu trên thiết bị và không thể kết nối. Hãy thử lại khi có mạng.”**

### 18.3. Mạng có nhưng server không phản hồi

`NetworkType.CONNECTED` hoặc trạng thái network callback không bảo đảm request thành công. DNS, timeout, lỗi TLS, server 5xx hoặc captive portal đều có thể khiến nạp trang thất bại.

Không gán mọi lỗi của RemoteMediator thành “thiết bị không có Internet”. Nếu biết chính xác loại lỗi, hiển thị phản hồi phù hợp. Nếu không chắc, dùng thông báo chung “Không tải được thêm ghi chú” an toàn hơn.

### 18.4. Dữ liệu đã hiển thị nhưng có thể cũ

Một banner bổ sung có thể nói:

~~~text
Đang xem ghi chú đã lưu trên thiết bị.
Chưa thể làm mới từ máy chủ.
~~~

Thông điệp cần đúng với kiến trúc dữ liệu thật. Nếu Room đang là nguồn sự thật và có pending changes, đừng đánh đồng “chưa thể làm mới” với “chưa lưu được”.

## 19. WorkManager và Paging khi kết nối trở lại

Giả sử người học tạo ghi chú N101 ở chế độ offline:

1. Repository ghi N101 vào Room với `pendingSync=true`.
2. Room invalidates PagingSource hiện hành.
3. Pager phát generation cập nhật để N101 xuất hiện theo sort key.
4. UI áp dụng chính sách giữ vị trí/banner ghi chú mới.
5. WorkManager gửi N101 lên server khi đủ điều kiện.
6. Server xác nhận, Worker cập nhật `pendingSync=false` và revision theo contract.
7. Room lại phát thay đổi, nhưng N101 **không nên mất identity** chỉ vì cờ đồng bộ đổi.

Đây là một tình huống mà stable key đặc biệt hữu ích: cập nhật cờ đồng bộ không nên tạo một “item mới” trong Lazy list nếu khóa của note không đổi.

### 19.1. Không thay key của item chỉ vì đồng bộ thành công

Nếu key UI được tạo từ `noteId` và server cấp ID khác sau sync, bản ghi có thể “đổi identity” giữa chừng và làm LazyColumn mất điểm neo. Cân nhắc giữ **local stable ID** bất biến và lưu remote ID trong một field riêng, hoặc có chiến lược mapping/migration rõ ràng.

### 19.2. WorkManager không điều khiển cuộn trực tiếp

Worker chạy độc lập với vòng đời màn hình. Nó không nên gọi `scrollToItem(0)` hoặc phát lệnh UI trực tiếp. Nó chỉ cập nhật Room và metadata. ViewModel/Compose diễn giải thay đổi dữ liệu thành banner, trạng thái load và quyết định cuộn.

### 19.3. Đồng bộ nhiều phiên bản khi người học đang sửa

Khi Worker đồng bộ revision 5, người học có thể đã lưu revision 6. Worker chỉ được đánh dấu `pendingSync=false` cho đúng revision đã được máy chủ xác nhận; nếu không, UI có thể nói “đã đồng bộ” sai.

Đây là invariant đồng bộ, độc lập với việc Paging hiện 80 hay 81 ghi chú.

### 19.4. Hai cơ chế tải dữ liệu cần tránh xung đột

Nếu RemoteMediator vừa đang nạp danh sách từ server vừa WorkManager cập nhật ghi chú trong cùng Room, cần thống nhất:

- Ai ghi remote keys?
- Có được ghi đè bản pending không?
- Có transaction bảo vệ snapshot và cursor không?
- ID nào được giữ ổn định sau đồng bộ?
- Ghi chú bị xóa từ server được xử lý bằng tombstone hay delete?

Không cần làm mọi thứ trong một Worker, nhưng cần một hợp đồng dữ liệu nhất quán để danh sách không nhảy hoặc mất nội dung do hai luồng ghi tranh chấp.

## 20. Xử lý đổi bộ lọc, đổi tài khoản và back stack

Có những thay đổi dataset **không nên** giữ nguyên vị trí cũ:

| Sự kiện | Có nên giữ vị trí cũ? | Lý do |
|---|---|---|
| Một ghi chú mới được chèn trước vùng đang đọc | Thường nên giữ | Người dùng đang đọc note cũ |
| Cờ `pendingSync` của item thay đổi | Nên giữ | Identity item không đổi |
| Xóa item không nằm trong viewport | Cố giữ | Không cần gián đoạn |
| Xóa item đang là anchor | Không thể bảo toàn chính xác | Phải chọn điểm neo hợp lý kế tiếp |
| Đổi query “Kotlin” → “Room” | Thường nên về đầu | Dataset và ý nghĩa vị trí đã đổi |
| Đổi tài khoản A → B | Nên reset và cách ly state | Bảo mật và phạm vi dữ liệu khác |
| Quay từ chi tiết note về danh sách | Thường nên khôi phục | Giữ ngữ cảnh duyệt |
| App được Android khôi phục sau process death | Cố khôi phục nếu có dữ liệu | Nhưng dataset có thể đã thay đổi |

### 20.1. Tránh tự scrollToItem(0) trong effect ngay khi tạo màn hình

Ví dụ dễ sai:

~~~kotlin
LaunchedEffect(accountId, query) {
    listState.scrollToItem(0)
}
~~~

Effect cũng chạy khi Composable lần đầu xuất hiện; nó có thể xóa vị trí đã được `rememberLazyListState()` khôi phục khi quay từ màn chi tiết. Cần phân biệt **thay đổi filter thực sự sau khi màn đã được khởi tạo** với lần render đầu.

Một phương án là sở hữu scroll state theo khóa của feed hoặc quản lý event đổi filter từ ViewModel, rồi chỉ cuộn đầu khi người học **thực sự yêu cầu query mới**. Nếu account đổi, navigation thường nên tạo scope màn khác thay vì tái sử dụng state của A.

### 20.2. Trạng thái cuộn và trạng thái bộ lọc có nơi lưu khác nhau

- `rememberLazyListState()`: trạng thái cuộn của một danh sách Compose.
- `SavedStateHandle`: từ khóa nhỏ hoặc filter cần ViewModel giữ/khôi phục.
- Room: ghi chú và pending metadata.
- WorkManager: công việc đồng bộ.
- Navigation back stack: destination và ID/arguments cần thiết.

Không lưu cả danh sách `PagingData` vào SavedStateHandle để “khôi phục cuộn”. Bộ nhớ/saved state có giới hạn và không phải database.

### 20.3. Cẩn thận khi dùng key scoped theo tài khoản

Nếu noteId chỉ duy nhất trong mỗi account, item key phải đủ phạm vi hoặc account-specific destination phải được cách ly thực sự. Với màn hình cùng composition có thể chuyển owner, chỉ key noteId có thể vô tình liên kết state B/N42 với A/N42.

Ngược lại, nếu cùng một account nhưng người dùng đổi filter, key note vẫn giúp giữ identity của item khi nó còn xuất hiện; chính sách scroll có thể chọn reset chủ động vì ngữ cảnh truy vấn đã đổi.

## 21. Kiểm thử cuộn khi có ghi chú mới

Một trường hợp kiểm thử trọng tâm cần tạo đủ dữ liệu để người học đang ở giữa danh sách, sau đó **chèn mới ở đầu**.

### 21.1. Dữ kiện kiểm thử

- Account: A.
- Room có N001 đến N100.
- `ORDER BY createdAtMillis DESC, noteId DESC`.
- `pageSize = 25`, `enablePlaceholders = false`.
- Danh sách đã tải được vùng chứa N021.
- Người học đang nhìn thấy N021, không ở đầu list.
- Ghi N101 với sort key lớn hơn N100.

**Kỳ vọng UX:**

1. Dữ liệu N101 được Room/Paging phản ánh.
2. UI **không tự cuộn lên N101** nếu người dùng đang đọc N021.
3. N021 vẫn là item đang đọc hoặc còn nằm trong vùng nhìn theo ngưỡng chấp nhận.
4. Banner “Có ghi chú mới” xuất hiện theo chiến lược phát hiện note mới của repository.
5. Khi người học nhấn banner, danh sách về vùng đầu, N101 có thể được nhìn thấy sau khi Paging đã nhận dữ liệu mới.
6. Không có item trùng, không mất ghi chú cũ và không sai account.

### 21.2. Test không chỉ assert index

Nếu N021 từ index 79 chuyển sang 80, test yêu cầu `firstVisibleItemIndex == 79` có thể sai dù người dùng vẫn nhìn đúng N021. Nên test **identity của item đang thấy** bằng tag hoặc text ổn định.

Ví dụ:

~~~kotlin
@Composable
fun NoteRowCard(note: NoteRow) {
    Text(
        text = note.title,
        modifier = Modifier.testTag(
            "note:${note.ownerId}:${note.noteId}"
        )
    )
}
~~~

Trong test, dùng matcher theo tag của N021 để kiểm tra item đang tồn tại và đang hiển thị phù hợp. Nếu ID có dấu phân cách, tag chỉ là nhãn test; có thể encode bằng hàm khóa ổn định của dự án.

### 21.3. Test Room/Paging invalidation

Với Room in-memory database:

~~~kotlin
@Test
fun newNoteAppearsInPagingSnapshot() = runTest {
    val pager = Pager(
        PagingConfig(pageSize = 10)
    ) {
        dao.pagingSource("A")
    }

    // Chèn N001 ... N100 trước khi thu thập pager.
    val before = pager.flow.asSnapshot {
        scrollTo(index = 30)
    }

    // Chèn N101 vào Room bằng DAO/transaction thật.
    // Thu thập generation mới và xác minh N101 đứng đầu,
    // các ID vẫn duy nhất và chỉ thuộc A.
}
~~~

Đoạn trên là **khung kiểm thử**, không phải test hoàn chỉnh: cần fixture Room, thao tác insert, import `androidx.paging.testing.asSnapshot` và test dispatcher phù hợp. Với việc kiểm thử generation sau invalidation, phải chủ động kiểm soát thời điểm thu thập và Room emission thay vì giả định một lần `asSnapshot()` luôn đại diện cho cả trước lẫn sau khi chèn.

### 21.4. Test Compose bằng PagingData.from

Trong Compose UI test, có thể dùng một Flow fake phát `PagingData.from(listOf(...))` cho snapshot ban đầu, rồi phát snapshot có N101. Quan trọng là giữ **cùng `LazyListState` và cùng item keys** để kiểm tra điểm neo.

Các bước:

~~~text
1. Set content: LazyColumn nhận Flow<PagingData<NoteRow>> giả.
2. Đưa viewport đến note N021.
3. Xác nhận note N021 đang nhìn thấy.
4. Phát PagingData mới có N101 ở đầu.
5. Đợi UI ổn định.
6. Kiểm tra N021 không bị thay bằng N020 mà không có yêu cầu.
7. Kiểm tra banner xuất hiện.
8. Bấm banner và xác nhận vùng đầu có N101.
~~~

Không chỉ chụp ảnh trước/sau; dùng semantics/tag và assertion theo key. Vị trí pixel có thể khác giữa thiết bị hoặc kích thước font, nên test cả sự ổn định ngữ cảnh hơn là một con số offset cứng.

## 22. Kiểm thử khi kết nối bị ngắt giữa các trang

### 22.1. Ma trận tình huống

| Trạng thái trước lỗi | Sự kiện | Kỳ vọng |
|---|---|---|
| Chưa tải được page đầu, Room rỗng | Remote refresh lỗi | Màn hình báo chưa tải được, có retry |
| Có 80 note Room | Remote append timeout | 80 note vẫn hiển thị; footer lỗi |
| Có 80 note Room | Remote refresh lỗi | Vẫn đọc được cache, banner cảnh báo |
| Đang append | Mạng phục hồi | `retry()` có thể nạp tiếp thành công |
| Có 80 note, đang đọc N021 | Retry append | Không tự cuộn lên đầu |
| Có 80 note, offline | WorkManager chờ mạng | Cờ pending vẫn đúng, danh sách đọc được |
| Server trả 401/403 | User nhấn retry | Không lặp vô hạn; xử lý phiên/quyền |
| Server trả hết trang | `endOfPaginationReached=true` | Không hiện spinner cuối mãi mãi |
| Chuyển tài khoản khi append | A đang load, chuyển sang B | Không có page A chen vào danh sách B |

### 22.2. Test RemoteMediator với fake API

Một fake API có thể trả các page theo cursor hoặc ném `IOException` ở lần yêu cầu thứ tư.

~~~text
Page 1 -> N100..N076
Page 2 -> N075..N051
Page 3 -> N050..N026
Page 4 -> IOException (mất mạng)
Room vẫn có N100..N026.
UI nhận append Error.
User nhấn Thử lại.
Page 4 -> N025..N001.
UI bổ sung dữ liệu, không mất item đã có.
~~~

Số page chỉ minh họa **bốn lô 25 item**, không phải hợp đồng pagination thực tế. Nếu RemoteMediator sử dụng cursor của server, cần kiểm tra các cursor page 1→2→3→4, không chỉ số lần gọi.

### 22.3. Kiểm thử trạng thái tải thực tế

Trong Compose, kiểm tra:

- `items.loadState.append is LoadState.Error` sau khi fake API ném lỗi.
- Footer có nút retry, còn những note cũ vẫn được tìm thấy.
- `items.retry()` không tạo một generation reset tất cả state như một thao tác refresh chủ động.
- Sau khi fake API trả thành công, footer lỗi biến mất và note tiếp theo xuất hiện.

Với RemoteMediator, còn cần kiểm tra `items.loadState.mediator?.append` và `source.append` để xác định nguồn lỗi. Không giả định mọi test có remote mediator; trường hợp chỉ Room phải có trạng thái `mediator == null` hợp lệ.

### 22.4. Test “mạng trở lại” không đồng nghĩa server sẵn sàng

Có thể fake trạng thái network đã connected nhưng API tiếp tục timeout. App không được hiển thị “đã tải xong” chỉ vì hệ điều hành báo có mạng. Kết quả thành công phải đến từ thao tác thực sự hoàn tất theo hợp đồng.

## 23. Kiểm thử vòng đời, tìm kiếm, quyền riêng tư và hiệu năng

### 23.1. Back từ màn chi tiết về danh sách

1. Cuộn tới N021.
2. Mở chi tiết N021 bằng Navigation Compose.
3. Quay lại bằng Back.
4. Xác nhận bộ lọc và ngữ cảnh cuộn được khôi phục khi destination vẫn còn state phù hợp.
5. Nếu Room đã đổi trong lúc ở màn chi tiết, xác nhận danh sách phản ánh dữ liệu mới nhưng không nhảy ngoài chính sách.

Không thể bảo đảm khôi phục nếu destination đã bị `popUpTo` xóa hoặc account đã đổi. Test phải biết cấu trúc back stack thật.

### 23.2. Process recreation

Thử xoay thiết bị hoặc dùng công cụ hệ thống kiểm thử Activity recreation. `LazyListState` có thể khôi phục index/offset theo cơ chế saved state, nhưng PagingData sẽ được phát lại từ Pager/Room.

**Bất biến quan trọng:** không mất ghi chú Room; nếu item đang xem đã bị xóa từ nguồn, UI có hành vi hợp lệ chứ không crash hoặc hiện sai dữ liệu.

### 23.3. Thay bộ lọc khi đang cuộn

- Đang ở N021, query thay từ rỗng sang “Flow”.
- Dataset đổi rõ rệt.
- Nếu sản phẩm quyết định về đầu, app cuộn đầu đúng **một lần theo event đổi bộ lọc**.
- Không tự cuộn đầu lại mỗi khi một note mới được đồng bộ vào Room.
- Nếu query được debounce, không báo empty giữa các ký tự khi dữ liệu đang chuyển query theo cách gây hiểu nhầm.

### 23.4. Đổi tài khoản A sang B

Nếu noteId chỉ duy nhất trong một account, B có thể có N021 khác A. Khi đổi account, không tái sử dụng cache/scroll state hoặc item key của A theo cách khiến nội dung riêng tư A xuất hiện trong UI của B.

Dữ liệu Room và remote keys phải được scope theo owner. Repository/server xác minh quyền truy cập; ID trên route hoặc filter **không chứng minh** người dùng có quyền xem.

### 23.5. Accessibility

- Footer “Không tải được trang tiếp” cần có văn bản và nút rõ ràng, không chỉ icon đỏ.
- Banner “Có ghi chú mới” nên nhận focus theo quy tắc điều hướng, không cưỡng ép focus khỏi ô nhập.
- Nếu thông báo cập nhật dùng semantics live region, tránh phát lại liên tục khi `itemCount` đổi do nạp page.
- Kiểm tra font scale lớn, TalkBack, bàn phím vật lý và chế độ giảm chuyển động.
- Nếu bật giảm chuyển động, có thể dùng `scrollToItem(0)` thay vì `animateScrollToItem(0)` cho hành động tự động/điều hướng thích hợp.

### 23.6. Đo hiệu năng trên thiết bị

Khi danh sách có hàng nghìn note:

- Theo dõi giật khung hình bằng Android Studio Profiler/System Trace/Frame Timeline.
- Không chạy truy vấn network hoặc thao tác database blocking trực tiếp trong thân Composable.
- Đảm bảo Row có key và content type ổn định.
- Kiểm tra thời gian đáp ứng khi Room invalidates một vùng dữ liệu lớn.
- Tránh map toàn bộ danh sách `PagingData` thành một `List` chỉ để đếm item.
- Kiểm tra prefetchDistance và pageSize với kích thước hàng thực.
- Chỉ cho UI đọc dữ liệu đang cần hiển thị; truy vấn count riêng nếu nghiệp vụ cần tổng số chính xác.

Một UI nhìn mượt trên emulator cao cấp chưa bảo đảm trải nghiệm tốt trên thiết bị cấu hình thấp.

## 24. Những lỗi thường gặp và cách sửa

### 24.1. Mỗi lần Room đổi là gọi scrollToItem(0)

Đây là nguyên nhân trực tiếp khiến người học mất vị trí. Chỉ cuộn đầu theo ý định người dùng hoặc chính sách auto-follow khi thật sự ở vùng đầu.

### 24.2. Dùng index làm identity

Chèn note mới ở đầu làm mọi index thay đổi. Dùng stable key dựa trên ID bản ghi; đối với nhiều account, cần tính đến phạm vi owner.

### 24.3. Dùng itemCount để phát hiện note mới

Tải page cũ bằng append cũng làm itemCount tăng. Dùng tín hiệu tạo mới từ dữ liệu hoặc mốc đã xem theo sequence.

### 24.4. Đổi toàn bộ màn hình sang Error khi append lỗi

Người dùng đang đọc 80 note cũ không nên bị che. Hiển thị lỗi tại footer và giữ dữ liệu.

### 24.5. Gọi retry() trong thân Composable

Recomposition có thể khiến request lặp liên tục. Đưa vào click callback hoặc retry policy có điều kiện rõ.

### 24.6. Gọi refresh() sau mọi lần Room invalidation

Room PagingSource đã hỗ trợ invalidation theo dữ liệu. Tạo thêm refresh không cần thiết có thể làm generation và vị trí cuộn khó ổn định.

### 24.7. Dùng ORDER BY không có tiêu chí phá hòa

Các note trùng timestamp có thể đổi thứ tự không xác định. Dùng sort key ổn định và ID làm tie-breaker theo hợp đồng dữ liệu.

### 24.8. RemoteMediator xóa sạch dữ liệu cục bộ khi refresh

Việc xóa toàn bộ notes có thể làm mất bản nháp offline, gây invalidation lớn và mất scroll anchor. Merge theo trạng thái đồng bộ và transaction phù hợp.

### 24.9. Remote cursor không gắn với account/filter

Trang của A hoặc bộ lọc trước có thể được ghép vào B/khung kết quả mới. Remote keys phải scope đúng dữ liệu.

### 24.10. Đếm note mới bằng timestamp từ các thiết bị không đồng bộ giờ

Đồng hồ có thể sai; note được import cũng có thể mang timestamp cũ. Nếu nghiệp vụ yêu cầu mốc mới chính xác, dùng sequence/định danh sự kiện đáng tin và mô hình “đã xem” phù hợp.

### 24.11. Xóa cờ pendingSync chỉ vì request bắt đầu

Chỉ xác nhận đồng bộ khi server chấp nhận đúng bản ghi và revision. Paging là lớp hiển thị; nó không đảm bảo tính nhất quán nghiệp vụ.

### 24.12. Khi mất mạng báo danh sách rỗng

Room không có cache và server không truy cập được **không đồng nghĩa** server không có note. Cần UI phân biệt không có dữ liệu cục bộ với kết quả rỗng đã được xác nhận.

### 24.13. Khôi phục vị trí cuộn A cho tài khoản B

Đây là lỗi UX và có thể thành lỗi riêng tư. Khi account đổi, cách ly state, Pager, keys và source theo phiên.

### 24.14. Lưu toàn bộ PagingData vào SavedStateHandle

PagingData không phải dữ liệu bền vững để serialize vào Bundle. Lưu các tham số UI nhỏ, giữ ghi chú trong Room và để Pager tải lại qua nguồn.

## 25. Bài thực hành: kiểm chứng cuộn và mất mạng trên màn ghi chú

**Bối cảnh giả định.** Bạn xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Room có ghi chú của tài khoản A, sắp xếp theo thời gian tạo giảm dần. Server trả từng trang; RemoteMediator ghi về Room. WorkManager đồng bộ các ghi chú người học tạo offline.

### Dữ liệu bài tập

- Account: **A**.
- Ban đầu có **100 ghi chú** N001 đến N100.
- `N100` mới nhất, `N001` cũ nhất.
- `pageSize = 25`, `prefetchDistance = 5`.
- Danh sách dùng `ORDER BY createdAtMillis DESC, noteId DESC`.
- Người học đang xem **N021** ở sâu trong danh sách.
- Một ghi chú mới **N101** được thêm ở đầu trong lúc người học chưa cuộn về đầu.
- Ở một ca kiểm thử độc lập khác, server trả lỗi mạng khi tải **trang thứ tư** trong khi ba trang trước đã lưu trong Room.

Hai ca **thêm N101** và **mất mạng trang bốn** là hai tình huống kiểm thử độc lập để quan sát hành vi; không cộng dồn kết quả như thể nhất định cùng xảy ra trong một lần chạy.

### Yêu cầu 1 — Dữ liệu và Paging

1. Tạo Room entity có `ownerId`, `noteId`, `createdAtMillis` và `pendingSync`.
2. Tạo DAO `PagingSource<Int, NoteEntity>` với thứ tự ổn định theo account.
3. Viết `Pager(PagingConfig(...))` trong ViewModel, `cachedIn(viewModelScope)`.
4. Thu thập dữ liệu với `collectAsLazyPagingItems()` trong Compose.
5. Tạo `LazyColumn` với stable key theo account + note ID.

### Yêu cầu 2 — Có ghi chú mới

1. Cuộn để N021 xuất hiện.
2. Chèn N101 vào Room, giữ cùng account và thứ tự đúng.
3. Kiểm tra N021 không bị thay nhầm bằng một note khác tại vị trí đang đọc.
4. Không tự cuộn lên đầu.
5. Hiển thị banner “Có ghi chú mới” dựa trên tín hiệu dữ liệu, không dựa trên `itemCount`.
6. Cho người học bấm banner để về vùng đầu và đánh dấu mốc mới đã xem.
7. Thử tạo N102 khi người học vẫn ở sâu, kiểm tra số lượng banner không bị lẫn với số item append.

### Yêu cầu 3 — Mạng bị gián đoạn

1. Fake API trả ba trang đầu, sau đó ném IOException tại trang thứ tư.
2. Xác nhận các ghi chú đã có trong Room vẫn hiển thị.
3. Kiểm tra `append Error` và footer retry.
4. Cho fake API thành công ở lần thử lại.
5. Xác nhận trang thứ tư được ghi vào Room và item cuối xuất hiện.
6. Kiểm tra không có item trùng ID, không lặp request vô hạn, không reset vị trí chỉ vì retry.
7. Thử lại trường hợp Room rỗng ngay từ đầu và remote refresh lỗi: hiển thị lỗi chưa tải được, không báo “không có ghi chú”.

### Yêu cầu 4 — Vòng đời, quyền và đồng bộ

1. Đổi account từ A sang B khi đang nạp trang; kiểm tra dữ liệu không trộn.
2. Mở chi tiết N021 rồi Back, kiểm tra ngữ cảnh cuộn khi destination còn sống.
3. Xoay thiết bị, kiểm tra khôi phục vị trí theo khả năng hệ thống và không mất dữ liệu Room.
4. Tạo một note offline, `pendingSync=true`; Worker đồng bộ sau khi có mạng.
5. Kiểm tra cập nhật `pendingSync=false` không làm hàng note trở thành một item có identity khác.
6. Kiểm thử TalkBack, font lớn và thao tác cuộn đang diễn ra khi ghi chú mới xuất hiện.

### 25.1. Gợi ý tự đối chiếu

Một cấu trúc phù hợp:

~~~kotlin
val notesFlow: Flow<PagingData<NoteRow>> =
    Pager(
        PagingConfig(
            pageSize = 25,
            prefetchDistance = 5,
            enablePlaceholders = false
        )
    ) {
        dao.pagingSource(ownerId)
    }
        .flow
        .map { data ->
            data.map(NoteEntity::toNoteRow)
        }
        .cachedIn(viewModelScope)
~~~

`NoteEntity::toNoteRow` là hàm mapper ứng dụng phải tự định nghĩa; `ownerId` được lấy từ session/route đã xác minh, không tự tin một tham số không kiểm tra.

Bảng kết quả kỳ vọng:

| Hành động | Dữ liệu | Cuộn | Load state/Thông báo |
|---|---|---|---|
| Chèn N101 khi đang đọc N021 | N101 có trong Room | Cố giữ N021 | Banner có note mới |
| Nhấn banner | Không mất note cũ | Về vùng đầu | Mốc mới được xem |
| Lỗi tải trang 4 | Ba trang cache vẫn đọc được | Không reset | Append Error, nút retry |
| Retry thành công | Trang 4 xuất hiện | Tiếp tục từ ngữ cảnh đang đọc | Append NotLoading |
| Room rỗng + remote lỗi | Chưa có cache | Không có anchor để giữ | Lỗi chưa tải được |
| Worker cập nhật pending | Note vẫn cùng identity | Giữ vị trí | Badge đồng bộ đổi |
| Đổi account | Chỉ dữ liệu B | Reset theo policy | Không thấy note A |

### 25.2. Câu hỏi mở rộng

Hãy so sánh hai thiết kế:

**Thiết kế A:** cứ khi nào `itemCount` tăng thì gọi `animateScrollToItem(0)`.

**Thiết kế B:** dùng stable keys; chỉ hiện banner nếu repository xác nhận có ghi chú mới sau mốc đã xem và người học đang đọc sâu; lỗi `append` hiển thị ở cuối mà không che dữ liệu cũ.

Thiết kế nào ít làm người học mất ngữ cảnh hơn, và vì sao? Nếu item đang làm scroll anchor bị xóa hoặc sort order thay đổi do chỉnh sửa, bạn sẽ xử lý thế nào? Với một danh sách 100.000 ghi chú, điều gì cần thay đổi trong chiến lược query/index và kiểm thử hiệu năng?

## 26. Checklist áp dụng vào dự án

- [ ] Đã phân biệt dữ liệu, load state và scroll state.
- [ ] Room PagingSource có phạm vi account và ORDER BY xác định.
- [ ] Pager được tạo ở ViewModel/repository, không tạo lại mỗi recomposition.
- [ ] Dùng `collectAsLazyPagingItems()` và LazyColumn với stable item keys.
- [ ] Không dùng index hoặc title làm identity.
- [ ] Có chính sách rõ khi note mới được chèn phía trên viewport.
- [ ] Không tự cuộn đầu nếu người học đang đọc sâu hoặc đang nhập.
- [ ] Banner ghi chú mới dựa trên dữ liệu/sự kiện đáng tin, không dựa trên itemCount.
- [ ] Nếu có header/footer trong LazyColumn, đã tính đúng key và index.
- [ ] Phân biệt `refresh`, `prepend` và `append` khi xử lý loading/error.
- [ ] Lỗi append giữ lại những item đã tải và có retry hữu ích.
- [ ] Không nhầm Room rỗng do chưa có cache + mất mạng với danh sách được xác nhận rỗng.
- [ ] `retry()` được gọi khi có hành động/chiến lược rõ ràng, không ở thân Composable.
- [ ] `refresh()` không bị lặp không cần thiết sau Room invalidation.
- [ ] Remote keys/cursors được scope theo owner và bộ lọc server.
- [ ] RemoteMediator không xóa nháp offline chưa đồng bộ.
- [ ] WorkManager cập nhật đúng account, note ID và revision đã được xác nhận.
- [ ] Chuyển account không làm lộ note hoặc khôi phục scroll của account cũ.
- [ ] Có kiểm thử thêm note mới, append error, refresh error và retry.
- [ ] Có kiểm thử Back, rotate, process recreation, TalkBack và font scale.
- [ ] Đã đo cuộn và tải trang trên thiết bị thật với tập dữ liệu lớn.

## 27. Tài liệu tham khảo

- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): các thành phần Pager, PagingSource và PagingData.
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data): PagingConfig, Flow và cấu trúc trình bày.
- [Android Developers — Display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data#display-paged-data): Lazy list và load states.
- [Android Developers — Handle loading states](https://developer.android.com/topic/libraries/architecture/paging/load-state): refresh/append/prepend, lỗi và retry.
- [Android Developers — Paging with network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): RemoteMediator, Room source of truth và remote keys.
- [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data): truy vấn và invalidation.
- [Android Developers — Lists and grids in Compose](https://developer.android.com/develop/ui/compose/lists): LazyColumn, stable keys và state cuộn.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): remember, derivedStateOf và snapshotFlow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có constraints và retry.
- [Android Developers — Testing Paging](https://developer.android.com/topic/libraries/architecture/paging/test-paging): asSnapshot và kiểm thử các lớp Paging.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): vòng đời, state và scope.
- [Android Developers — UI architecture](https://developer.android.com/topic/architecture/ui-layer): dữ liệu và sự kiện trong giao diện.

**Ghi nhớ:** khi một ghi chú mới xuất hiện ở đầu danh sách, mục tiêu không phải luôn kéo người học lên xem ngay mà là **giữ ngữ cảnh đang đọc và cho họ lựa chọn**. Dùng Room `PagingSource`, `Pager`, `LazyPagingItems` và stable keys để biểu diễn dữ liệu đúng; dùng `LazyListState` và banner theo sự kiện ghi chú mới để kiểm soát UX. Khi kết nối gián đoạn, phân biệt lỗi `append`/`refresh`, giữ những ghi chú đã có trong Room và cho retry đúng giai đoạn. WorkManager đồng bộ nền, còn Compose quyết định cách hiển thị — không để một lỗi tải trang hay một note mới khiến người học mất dữ liệu hoặc mất vị trí ngoài ý muốn.
