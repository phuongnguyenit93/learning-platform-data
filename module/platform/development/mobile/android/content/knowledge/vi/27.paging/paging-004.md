# Kết hợp Paging với bộ lọc và truy vấn tìm kiếm trong Android

## Mục tiêu học tập

Một ứng dụng **Android viết bằng Kotlin và Jetpack Compose** có thể chứa hàng chục nghìn ghi chú được lưu trong **Room**. Người dùng muốn gõ từ khóa, chỉ xem ghi chú yêu thích, lọc theo tag và tiếp tục cuộn mà không tải toàn bộ dữ liệu vào RAM. Nếu UI gọi một query mới sau từng ký tự, lọc danh sách ở Composable rồi tự nối các trang bất đồng bộ, kết quả có thể giật, bị trùng và lẫn dữ liệu của những truy vấn cũ đã kết thúc muộn.

Bài học thuộc chương **Phân trang dữ liệu** hướng dẫn **kết hợp Paging với bộ lọc và truy vấn tìm kiếm**. Trọng tâm là phân tách trách nhiệm: **Room PagingSource** thực hiện WHERE/ORDER BY, **Pager** quản lý các trang, **Flow** ổn định điều kiện tìm kiếm, **ViewModel** sở hữu trạng thái, **Compose** quan sát PagingData; **RemoteMediator** và **WorkManager** có thể bổ sung đồng bộ khi ứng dụng hỗ trợ offline-first.

Sau bài, bạn có thể:

- Mô hình hóa một criteria bất biến gồm từ khóa, cờ yêu thích, tag và thứ tự sắp xếp.
- Viết DAO **PagingSource<Int, NoteEntity>** có tham số SQL an toàn và thứ tự ổn định.
- Dùng **debounce + distinctUntilChanged + combine + flatMapLatest** để chuyển Pager khi criteria thay đổi.
- Đặt **cachedIn(viewModelScope)** đúng nơi và hiểu giới hạn của cache Paging.
- Render **LazyPagingItems** bằng **LazyColumn**, stable keys, refresh/append load state, empty/error/retry UI.
- Phân biệt việc đổi criteria, **retry**, **refresh** và invalidation khi Room thay đổi.
- Xử lý dữ liệu remote với **RemoteMediator**, khóa phân trang tách theo query/account và những điều kiện offline.
- Tránh các lỗi khi người dùng đổi filter giữa lúc tải, xóa nội dung search, xoay máy hoặc đăng xuất.
- Viết test cho SQL filtering, criteria Flow, PagingSource, query generation và lỗi tải trang.

> **Ví dụ xuyên suốt:** một ứng dụng ghi chú có 30.000 bản ghi trong Room, người dùng tìm tiêu đề chứa “Flow”, chọn tag Kotlin và bật chỉ yêu thích. Room là local source of truth; máy chủ đồng bộ qua WorkManager khi cần. Các đoạn Kotlin dùng tên bảng/ID và dữ liệu giả lập để học, cần thêm import/dependency/DI/resource trước khi tích hợp thành ứng dụng đầy đủ.

## 1. Vì sao lọc và phân trang phải được thiết kế cùng nhau?

Giả sử danh sách mặc định đang hiển thị ghi chú mới nhất; người dùng cuộn tới phần tử thứ 100, sau đó gõ “Flow”.

~~~text
Ban đầu: tất cả note, mới nhất
        ↓ query = "Flow"
Trang đầu: chỉ note khớp Flow, mới nhất
        ↓ bật Favorites
Trang đầu: chỉ note khớp Flow VÀ yêu thích
        ↓ chọn tag Kotlin
Trang đầu: chỉ note khớp Flow VÀ yêu thích VÀ tag Kotlin
        ↓ cuộn
Nạp trang tiếp theo của CÙNG bộ lọc hiện tại
~~~

Nếu dùng một MutableList chung cho mọi query, có thể xảy ra race:

~~~text
Pager A (query rỗng) gửi request trang 3
Người dùng gõ "Flow"
Pager B (query Flow) gửi request trang 1
Request A kết thúc muộn
Code tự append kết quả A vào danh sách B
→ UI có note không khớp "Flow"
~~~

**Ba yêu cầu không thể bỏ qua:**

1. **Tính đúng tập kết quả:** trang nào cũng phải thuộc đúng query, filter, account và sort hiện hành.
2. **Tính đúng generation:** khi criteria đổi, không thêm trang cũ vào dữ liệu mới.
3. **Hiệu năng:** không tải toàn bộ 30.000 note rồi lọc Kotlin mỗi lần người dùng gõ.

~~~mermaid
flowchart TD
    UI["Compose: query / favorites / tag"] --> VM["ViewModel: StateFlow của controls"]
    VM --> COMB["debounce + combine + distinct"]
    COMB --> SWITCH["flatMapLatest(criteria)"]
    SWITCH --> REPO["Repository: Pager(criteria)"]
    REPO --> DAO["Room: PagingSource WHERE / ORDER BY"]
    DAO --> PAGE["Flow<PagingData<NoteItem>>"]
    PAGE --> CACHE["cachedIn(viewModelScope)"]
    CACHE --> LAZY["collectAsLazyPagingItems + LazyColumn"]
    WORK["WorkManager cập nhật Room"] --> DAO
~~~

**Tầng UI nên quan sát Room**, không cần nhận trực tiếp mọi HTTP response. Nếu server gửi thay đổi mới, Room query được invalidated và Paging có cơ chế load lại dữ liệu cần thiết.

## 2. Mô hình trạng thái truy vấn và bộ lọc

Cần phân biệt **giá trị người dùng đang nhập** với **giá trị đã đủ ổn định để thực thi query**.

| Điều kiện | Ví dụ | Tần suất đổi | Chính sách gợi ý |
|---|---|---|---|
| Raw query | “F”, “Fl”, “Flo”, “Flow” | Mỗi phím | Debounce khoảng vài trăm ms |
| Favorites only | true/false | Khi chọn checkbox | Phát ngay |
| Tag | null, tag-kotlin | Khi chọn chip | Phát ngay |
| Sort | NEWEST/TITLE_ASC | Khi chọn menu | Phát ngay |
| Account | user-A/user-B | Khi chuyển session | Che dữ liệu cũ ngay, không debounce |
| Scroll position | item thứ 100 | Khi cuộn | Paging và LazyListState quản lý |

Model cơ bản:

~~~kotlin
data class NoteCriteria(
    val query: String = "",
    val favoritesOnly: Boolean = false,
    val tagId: String? = null
)
~~~

**data class** có phép so sánh equals thích hợp cho **distinctUntilChanged()**. Đừng thêm một timestamp hiện tại vào NoteCriteria hay giữ danh sách mutable làm một trường của criteria: những yếu tố ấy có thể khiến Pager khởi tạo lại ngoài ý muốn.

Mở rộng thứ tự:

~~~kotlin
enum class NoteSort {
    NEWEST,
    TITLE_ASC
}

data class NoteCriteriaWithSort(
    val query: String,
    val favoritesOnly: Boolean,
    val tagId: String?,
    val sort: NoteSort
)
~~~

Phần chính dùng **NEWEST** cố định; ở mục 10 sẽ mô tả cách thêm sort khác.

## 3. Thiết kế Entity và index Room

Giả sử noteId là **ID toàn cục không trùng giữa các account**. Nếu ứng dụng dùng ID chỉ duy nhất trong một account, phải thay bằng composite primary key và mọi bảng liên quan đều có scope.

~~~kotlin
@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["accountId", "updatedAt", "id"]),
        Index(value = ["accountId", "isFavorite", "updatedAt"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val accountId: String,
    val title: String,
    val body: String,
    val updatedAt: Long,
    val isFavorite: Boolean,
    val deleted: Boolean = false
)
~~~

Quan hệ tag:

~~~kotlin
@Entity(
    tableName = "note_tags",
    primaryKeys = ["noteId", "tagId"],
    indices = [
        Index(value = ["tagId", "noteId"])
    ]
)
data class NoteTagCrossRef(
    val noteId: String,
    val tagId: String
)
~~~

Database:

~~~kotlin
@Database(
    entities = [
        NoteEntity::class,
        NoteTagCrossRef::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun searchNoteDao(): SearchNoteDao
}
~~~

Bản production nên thêm **foreign key**, scope, migration và index theo query plan thực tế. Ví dụ chỉ tập trung vào điều kiện lọc/Paging. Khi xóa note, bảng note_tags phải được dọn/cascade theo thiết kế; nếu không những liên kết mồ côi có thể tích tụ.

**Tại sao dùng index?** Để hỗ trợ một số trường hợp WHERE/ORDER BY. Tuy nhiên **OR, EXISTS, LIKE** có thể ảnh hưởng cách SQLite dùng index. Phải dùng **EXPLAIN QUERY PLAN** với dữ liệu lớn, không giả định hai index trên sẽ tối ưu mọi filter.

## 4. DAO trả PagingSource với WHERE/ORDER BY

DAO nên thực hiện lọc ở SQLite thay vì tải toàn bộ List lên Kotlin:

~~~kotlin
@Dao
interface SearchNoteDao {

    @Query(
        """
        SELECT n.*
        FROM notes AS n
        WHERE n.accountId = :accountId
          AND n.deleted = 0
          AND (:favoritesOnly = 0 OR n.isFavorite = 1)
          AND (
              :tagId IS NULL
              OR EXISTS (
                  SELECT 1 FROM note_tags AS nt
                  WHERE nt.noteId = n.id
                    AND nt.tagId = :tagId
              )
          )
          AND (
              :pattern = '%'
              OR n.title LIKE :pattern ESCAPE '\'
          )
        ORDER BY n.updatedAt DESC, n.id DESC
        """
    )
    fun pagingSourceNewest(
        accountId: String,
        favoritesOnly: Boolean,
        tagId: String?,
        pattern: String
    ): PagingSource<Int, NoteEntity>
}
~~~

**Những điểm mấu chốt:**

- **accountId** ràng buộc phạm vi tài khoản; tuyệt đối không chỉ dựa vào lọc ở Compose.
- **deleted=0** ẩn tombstone.
- **favoritesOnly=false** cho qua mọi note; true yêu cầu isFavorite=1.
- **tagId=null** nghĩa không lọc; nếu có tag, **EXISTS** chỉ nhận note có quan hệ tag đó.
- **pattern='%'** bỏ điều kiện text; khi có từ khóa thì so LIKE.
- **updatedAt DESC, id DESC** tạo thứ tự ổn định khi hai note có timestamp bằng nhau.

**Thứ tự ổn định rất quan trọng:** nếu chỉ ORDER BY updatedAt DESC mà 100 note trùng thời gian, vị trí giữa các load có thể không xác định, tăng nguy cơ cảm giác nhảy/trùng khi thay đổi dữ liệu. Sử dụng khóa phụ duy nhất như id.

### Escape wildcard trong LIKE

Trong LIKE, ký tự **%** đại diện nhiều ký tự, **_** đại diện một ký tự. Nếu người dùng gõ literal “100%”, ta không nên âm thầm coi dấu % của họ là wildcard.

~~~kotlin
fun toLikePattern(query: String): String =
    buildString {
        append('%')
        for (ch in query) {
            if (
                ch == '%' ||
                ch == '_' ||
                ch == '\\'
            ) {
                append('\\')
            }
            append(ch)
        }
        append('%')
    }
~~~

Kotlin literal **'\\'** là một ký tự backslash. SQL dùng **ESCAPE '\'** để chỉ backslash được dùng để escape ký tự LIKE. Trong **raw triple-quoted Kotlin SQL** phía trên, ký tự gạch chéo ngược được giữ nguyên.

**Bind parameter khác escape wildcard:** Room bind **:pattern** giúp không nối input vào SQL string; nhưng wildcard vẫn có ý nghĩa nếu không được escape. Nếu app muốn hỗ trợ wildcard có chủ đích thì nên định nghĩa rõ hành vi tìm kiếm và test.

### Tìm kiếm tiếng Việt và toàn văn

SQLite LIKE thông thường **không tự hỗ trợ tìm kiếm không dấu**: “dien thoai” không đương nhiên khớp “điện thoại”. Khi cần tìm kiếm nhiều trường, token, xếp hạng, hoặc không dấu, hãy cân nhắc **Room FTS** kết hợp normalization/diacritics theo yêu cầu; vẫn phân trang kết quả bằng PagingSource. **FTS không thay thế Pager**.

### Projection DTO cho danh sách

Trong ví dụ, DAO trả NoteEntity để dễ theo dõi. Với body/attachment lớn, danh sách chỉ cần id, title, updatedAt và isFavorite. Một **data class projection** và SELECT các cột cần hiển thị sẽ giảm I/O so với **SELECT n.***. Chỉ tải body khi mở chi tiết note.

## 5. Repository tạo Pager theo criteria

Domain list item:

~~~kotlin
data class NoteItem(
    val id: String,
    val title: String,
    val updatedAt: Long,
    val isFavorite: Boolean
)

fun NoteEntity.toItem(): NoteItem =
    NoteItem(
        id = id,
        title = title,
        updatedAt = updatedAt,
        isFavorite = isFavorite
    )
~~~

Contract:

~~~kotlin
interface NotesSearchRepository {
    fun pagedNotes(
        accountId: String,
        criteria: NoteCriteria
    ): Flow<PagingData<NoteItem>>
}
~~~

Implementation:

~~~kotlin
class RoomNotesSearchRepository(
    private val dao: SearchNoteDao
) : NotesSearchRepository {

    override fun pagedNotes(
        accountId: String,
        criteria: NoteCriteria
    ): Flow<PagingData<NoteItem>> =
        Pager(
            config = PagingConfig(
                pageSize = 30,
                initialLoadSize = 60,
                prefetchDistance = 10,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                dao.pagingSourceNewest(
                    accountId = accountId,
                    favoritesOnly =
                        criteria.favoritesOnly,
                    tagId = criteria.tagId,
                    pattern = toLikePattern(
                        criteria.query
                    )
                )
            }
        ).flow.map { data ->
            data.map(NoteEntity::toItem)
        }
}
~~~

Cần import **Pager, PagingConfig, PagingData, PagingSource, androidx.paging.map**, Flow/map, Room. Cài đặt dependencies Room/Paging/Kotlin serialization khác tùy dự án, không giả định đã có trong runtime.

**pageSize=30** là kích thước gợi ý; **initialLoadSize=60** giúp tải ban đầu đủ nội dung; **prefetchDistance=10** bắt đầu load thêm khi gần cuối phần đã có. Số item mỗi load thực tế tùy PagingSource và trạng thái dữ liệu, không nhất thiết cố định đúng pageSize.

**pagingSourceFactory phải tạo PagingSource mới khi Paging yêu cầu**, không trả mãi một instance cũ. Với Room, query trả PagingSource mới và Room/Paging theo dõi invalidation khi bảng thay đổi.

**Repository không tự cachedIn bằng GlobalScope.** Tầng ViewModel có vòng đời hợp lý hơn để cache PagingData.

## 6. ViewModel: debounce text, combine filter, flatMapLatest Pager

~~~kotlin
@OptIn(
    FlowPreview::class,
    ExperimentalCoroutinesApi::class
)
class NotesSearchViewModel(
    private val repository: NotesSearchRepository,
    private val accountId: String
) : ViewModel() {

    private val rawQuery = MutableStateFlow("")
    private val favoritesOnly = MutableStateFlow(false)
    private val selectedTagId =
        MutableStateFlow<String?>(null)

    val queryText: StateFlow<String> =
        rawQuery.asStateFlow()

    val favorites: StateFlow<Boolean> =
        favoritesOnly.asStateFlow()

    val tagId: StateFlow<String?> =
        selectedTagId.asStateFlow()

    private val debouncedQuery: Flow<String> =
        rawQuery
            .debounce { input ->
                if (input.isBlank()) 0L else 300L
            }
            .map { it.trim() }
            .distinctUntilChanged()

    private val criteria: Flow<NoteCriteria> =
        combine(
            debouncedQuery,
            favoritesOnly,
            selectedTagId
        ) { query, favorites, tag ->
            NoteCriteria(
                query = query,
                favoritesOnly = favorites,
                tagId = tag
            )
        }.distinctUntilChanged()

    val pagedNotes: Flow<PagingData<NoteItem>> =
        criteria
            .flatMapLatest { current ->
                repository.pagedNotes(
                    accountId = accountId,
                    criteria = current
                )
            }
            .cachedIn(viewModelScope)

    fun onQueryChanged(text: String) {
        rawQuery.value = text
    }

    fun onFavoritesChanged(enabled: Boolean) {
        favoritesOnly.value = enabled
    }

    fun onTagSelected(tagId: String?) {
        selectedTagId.value = tagId
    }
}
~~~

**Import chính:** ViewModel, viewModelScope, **MutableStateFlow/StateFlow/asStateFlow**, **combine/debounce/map/distinctUntilChanged/flatMapLatest**, FlowPreview/ExperimentalCoroutinesApi, **androidx.paging.cachedIn**.

**Tại sao debounce chỉ cho text?** Gõ liên tiếp “F”, “Fl”, “Flo”, “Flow” không cần khởi tạo bốn Pager. Khi dừng nhập khoảng 300 ms, dòng debouncedQuery phát “Flow”. **Xóa trắng** truy vấn được phát ngay với thời gian 0 ms. Bật favorite hoặc chọn tag phát criteria mới mà không đợi thêm một cửa sổ debounce riêng.

**Giới hạn chính sách:** Nếu người dùng vừa gõ nhưng từ khóa mới chưa hết debounce, sau đó đổi tag, **combine** có thể phát một criteria chứa tag mới nhưng query cũ rồi lại phát criteria với query mới. Điều này hợp lệ theo pipeline đang định nghĩa. Nếu sản phẩm không cho phép hiển thị “kết quả cũ” trong cửa sổ debounce, cần thêm trạng thái chờ tìm kiếm hoặc một pipeline đồng bộ criteria toàn phần.

### flatMapLatest thực sự giúp gì?

~~~text
criteria A: query="" → Pager A / PagingData A
criteria B: query="Flow" → hủy collection A, Pager B
criteria C: query="Flow", favoritesOnly=true
          → hủy collection B, Pager C
~~~

**flatMapLatest** thay dòng PagingData hiện hành khi criteria đổi; UI không cần tự append dữ liệu của Pager A vào B. Hủy collection không có nghĩa server tự rollback HTTP GET đã nhận; đó là lý do tìm kiếm phải là thao tác đọc **không có side effect nghiệp vụ**.

### cachedIn nên đặt sau flatMapLatest

**cachedIn(viewModelScope)** áp dụng cho luồng PagingData cuối cùng, chia sẻ/cache dữ liệu theo vòng đời ViewModel. Khi Compose collector được tái tạo vì xoay máy, PagingData hiện hành có thể được sử dụng lại mà không khởi tạo lại mọi load không cần thiết.

**cachedIn không lưu bền vững sau process death** và không thay cho Room database hay cache máy chủ. Không đặt nó trong GlobalScope hoặc tự giữ PagingData trong biến mutable không rõ ownership.

## 7. Không tạo Pager mỗi lần Composable recomposition

Một anti-pattern:

~~~kotlin
@Composable
fun BadSearchScreen(
    dao: SearchNoteDao,
    query: String
) {
    val pagedFlow = Pager(
        config = PagingConfig(pageSize = 30),
        pagingSourceFactory = {
            dao.pagingSourceNewest(
                accountId = "example",
                favoritesOnly = false,
                tagId = null,
                pattern = toLikePattern(query)
            )
        }
    ).flow

    val pagingItems =
        pagedFlow.collectAsLazyPagingItems()
    // ...
}
~~~

Khi Composable recompose, một Flow/Pager mới có thể được tạo không cần thiết. Hardcode accountId ở UI cũng làm khó kiểm tra phạm vi dữ liệu. Hãy để ViewModel sở hữu criteria, repository sở hữu Pager và chỉ expose Flow<PagingData<NoteItem>> cho Compose.

**Không thêm LaunchedEffect(query) rồi mỗi lần gõ lại gọi refresh trên cùng PagingData** nếu việc thay criteria đã làm tạo Pager mới. Gọi refresh thừa có thể làm tải lại hai lần và khó quan sát LoadState.

## 8. Compose: LazyPagingItems, LazyColumn và stable keys

Route nhận ViewModel:

~~~kotlin
@Composable
fun NotesSearchRoute(
    viewModel: NotesSearchViewModel,
    onOpenNote: (String) -> Unit
) {
    val query by viewModel.queryText
        .collectAsStateWithLifecycle()
    val favorites by viewModel.favorites
        .collectAsStateWithLifecycle()
    val notes = viewModel.pagedNotes
        .collectAsLazyPagingItems()

    Column(modifier = Modifier.fillMaxSize()) {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChanged,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        Row(
            verticalAlignment =
                Alignment.CenterVertically
        ) {
            Checkbox(
                checked = favorites,
                onCheckedChange =
                    viewModel::onFavoritesChanged
            )
            Text("Chỉ yêu thích")
        }

        NotesPagedList(
            notes = notes,
            onOpenNote = onOpenNote,
            modifier = Modifier.weight(1f)
        )
    }
}
~~~

Ở đoạn này **tag filter** chưa render; menu/chip sẽ gọi **viewModel.onTagSelected(id)** ở mục 9. Chuỗi UI cần đưa vào string resources để hỗ trợ đa ngôn ngữ.

Danh sách phân trang:

~~~kotlin
@Composable
fun NotesPagedList(
    notes: LazyPagingItems<NoteItem>,
    onOpenNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier = modifier) {
        items(
            count = notes.itemCount,
            key = notes.itemKey { item -> item.id },
            contentType = notes.itemContentType {
                "note"
            }
        ) { index ->
            val item = notes[index]
            if (item != null) {
                ListItem(
                    headlineContent = {
                        Text(item.title)
                    },
                    supportingContent = {
                        Text(item.updatedAt.toString())
                    },
                    modifier = Modifier.clickable {
                        onOpenNote(item.id)
                    }
                )
            }
        }

        if (notes.loadState.append is LoadState.Loading) {
            item(key = "append-loading") {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}
~~~

**Cần import:** Material3 components, Compose Foundation **LazyColumn**, layout/Modifier/weight, Lifecycle Compose **collectAsStateWithLifecycle**, **Paging Compose LazyPagingItems/collectAsLazyPagingItems/itemKey/itemContentType**, và **LoadState**.

**Stable key** nên là note ID, không phải vị trí index. Khi kết quả thay đổi thứ tự hoặc note mới được chèn ở đầu, key ổn định giúp state item không vô tình gắn sang note khác. Nếu bật **enablePlaceholders=true**, cần chính sách skeleton và xử lý null; ví dụ dùng false nhưng vẫn check item != null.

**Không gọi runBlocking hoặc DAO trong thân mỗi ListItem** để lấy body/tag; điều đó tạo truy vấn N+1 trong lúc cuộn. Projection/Room query nên cung cấp dữ liệu cần thiết cho list item.

## 9. Bộ lọc tag và reset vị trí cuộn

Một bộ tag ít phần tử có thể được biểu diễn bằng FilterChip:

~~~kotlin
data class TagUiModel(
    val id: String,
    val label: String
)

@Composable
fun TagFilterChips(
    tags: List<TagUiModel>,
    selectedTagId: String?,
    onSelected: (String?) -> Unit
) {
    Row(
        horizontalArrangement =
            Arrangement.spacedBy(8.dp)
    ) {
        FilterChip(
            selected = selectedTagId == null,
            onClick = { onSelected(null) },
            label = { Text("Tất cả") }
        )

        tags.forEach { tag ->
            FilterChip(
                selected = selectedTagId == tag.id,
                onClick = { onSelected(tag.id) },
                label = { Text(tag.label) }
            )
        }
    }
}
~~~

Mẩu route:

~~~kotlin
val selectedTagId by viewModel.tagId
    .collectAsStateWithLifecycle()

TagFilterChips(
    tags = tagsFromState,
    selectedTagId = selectedTagId,
    onSelected = viewModel::onTagSelected
)
~~~

**tagsFromState** là danh sách đã được repository/ViewModel cung cấp. Với hàng trăm tag, nên dùng LazyRow hoặc picker riêng thay vì một Row chứa hết mọi chip.

Khi người dùng đang ở note thứ 100 rồi chọn tag mới, danh sách mới có thể chỉ còn 12 item. Thường nên **scroll về đầu** khi criteria thay đổi, nhưng không scroll lại chỉ vì Room Flow cập nhật một note trong cùng criteria. Cần thiết kế một **criteriaKey hoặc query-generation version** cho hiệu ứng reset; không gắn reset với mỗi lần recomposition hoặc item append.

**Giữ query và filter khi xoay máy:** StateFlow trong ViewModel sống qua configuration change. Sau process death, ViewModel được tạo lại; để khôi phục query/filter cần **SavedStateHandle** hoặc một cơ chế state restoration phù hợp với mức độ quan trọng của lựa chọn, không xem cachedIn là persistence.

### Hiển thị kết quả trong lúc debounce

Vì ô nhập đổi ngay còn query SQL được debounce, khoảng 300 ms sau khi gõ có thể vẫn hiển thị các note từ query trước. Đó là tác dụng của debounce, không nhất thiết là lỗi race. UX có thể hiển thị “Đang tìm…” hoặc che kết quả cũ tạm thời nếu yêu cầu rõ ràng. **Đổi tài khoản/logout** thì bắt buộc che dữ liệu account cũ lập tức, không trì hoãn như query.

## 10. Thêm sort order một cách an toàn

Nếu có sort **NEWEST** hoặc **TITLE_ASC**, thêm trường sort vào criteria và để thay đổi ấy tạo Pager generation mới.

~~~kotlin
data class NoteCriteriaWithSort(
    val query: String,
    val favoritesOnly: Boolean,
    val tagId: String?,
    val sort: NoteSort
)
~~~

Hai method Room có thể dùng **cùng WHERE** nhưng khác **ORDER BY**:

- NEWEST: **ORDER BY n.updatedAt DESC, n.id DESC**.
- TITLE_ASC: **ORDER BY n.title COLLATE NOCASE ASC, n.id ASC**.

Ở repository, chọn DAO theo một enum whitelist:

~~~kotlin
val sourceFactory = {
    when (criteria.sort) {
        NoteSort.NEWEST ->
            dao.pagingSourceNewest(
                accountId,
                criteria.favoritesOnly,
                criteria.tagId,
                toLikePattern(criteria.query)
            )

        NoteSort.TITLE_ASC ->
            dao.pagingSourceTitleAsc(
                accountId,
                criteria.favoritesOnly,
                criteria.tagId,
                toLikePattern(criteria.query)
            )
    }
}
~~~

**Đây là đoạn mở rộng**, cần định nghĩa method **pagingSourceTitleAsc** với cùng WHERE và ORDER BY n.title COLLATE NOCASE ASC, n.id ASC; đưa sourceFactory vào **Pager(pagingSourceFactory=...)** và thêm sort state vào combine ViewModel. Không đặt đồng thời hai Pager lên cùng danh sách.

Không nhận một tên cột tùy ý từ UI rồi nối thẳng vào SQL ORDER BY. Tên cột không phải tham số giá trị có thể bind thông thường; nên chọn trong các query tĩnh đã được kiểm tra. Một câu SQL dùng **CASE WHEN :sort** có thể hoạt động nhưng đôi khi làm SQLite khó dùng index cho sắp xếp.

**COLLATE NOCASE** không tự bảo đảm sort theo ngôn ngữ tiếng Việt (có dấu, chuẩn hóa Unicode). Nếu sản phẩm yêu cầu thứ tự locale đúng, thiết kế sort key/collator phù hợp và kiểm thử riêng thay vì mặc định dùng thứ tự ASCII.

## 11. LoadState: refresh, append, empty và error

Một màn hình Paging cần phân biệt **đang tải lần đầu**, **nạp trang tiếp**, **kết quả rỗng** và **lỗi có thể thử lại**. Paging 3 cung cấp **LoadState** theo hướng:

| Hướng | Khi xảy ra | UX gợi ý |
|---|---|---|
| **refresh** | Generation mới hoặc làm mới dữ liệu | Spinner toàn màn hình khi chưa có item |
| **append** | Người dùng cuộn gần cuối danh sách | Footer loading hoặc retry |
| **prepend** | Nạp phía đầu khi nguồn cho phép | Header loading; thường không dùng trong danh sách chỉ cuộn xuống |
| **NotLoading** | Tác vụ tương ứng không đang tải | Render item/empty tùy itemCount |
| **Error** | Load của hướng tương ứng thất bại | Error và nút thử lại, giữ dữ liệu cache khi có |

**Không đồng nhất itemCount=0 với lỗi**. Nếu refresh đã thành công nhưng không có kết quả, hiển thị “Không tìm thấy ghi chú”. Nếu refresh lỗi và không có cache, hiện thông báo lỗi thay vì khẳng định không có ghi chú.

### Một phiên bản UI xử lý đầy đủ

Đây là **biến thể thay thế** của NotesPagedList đơn giản ở mục 8, không render cả hai danh sách cùng một lúc.

~~~kotlin
@Composable
fun NotesResults(
    notes: LazyPagingItems<NoteItem>,
    onOpenNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val refresh = notes.loadState.refresh

    when {
        refresh is LoadState.Loading &&
            notes.itemCount == 0 -> {
            Box(
                modifier = modifier,
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        }

        refresh is LoadState.Error &&
            notes.itemCount == 0 -> {
            Column(modifier = modifier) {
                Text("Không tải được ghi chú")
                Button(
                    onClick = { notes.retry() }
                ) {
                    Text("Thử lại")
                }
            }
        }

        refresh is LoadState.NotLoading &&
            notes.itemCount == 0 -> {
            Box(
                modifier = modifier,
                contentAlignment = Alignment.Center
            ) {
                Text("Không có ghi chú phù hợp")
            }
        }

        else -> {
            Column(modifier = modifier) {
                if (refresh is LoadState.Error) {
                    Row {
                        Text("Không thể làm mới")
                        TextButton(
                            onClick = { notes.retry() }
                        ) {
                            Text("Thử lại")
                        }
                    }
                }

                LazyColumn(
                    modifier = Modifier.weight(1f)
                ) {
                    items(
                        count = notes.itemCount,
                        key = notes.itemKey { it.id }
                    ) { index ->
                        val note = notes[index]
                        if (note != null) {
                            ListItem(
                                headlineContent = {
                                    Text(note.title)
                                },
                                modifier = Modifier.clickable {
                                    onOpenNote(note.id)
                                }
                            )
                        }
                    }

                    when (
                        val append = notes.loadState.append
                    ) {
                        is LoadState.Loading -> {
                            item(key = "append-loading") {
                                LinearProgressIndicator(
                                    modifier =
                                        Modifier.fillMaxWidth()
                                )
                            }
                        }

                        is LoadState.Error -> {
                            item(key = "append-error") {
                                Row {
                                    Text("Lỗi tải thêm")
                                    TextButton(
                                        onClick = {
                                            notes.retry()
                                        }
                                    ) {
                                        Text("Thử lại")
                                    }
                                }
                            }
                        }

                        is LoadState.NotLoading -> Unit
                    }
                }
            }
        }
    }
}
~~~

Khi có dữ liệu cache nhưng **refresh** lỗi, đoạn code giữ danh sách và hiện banner. Khi **append** lỗi, chỉ footer hiển thị Retry. Các chuỗi văn bản cần đưa vào string resources khi tích hợp ứng dụng nhiều ngôn ngữ.

**RemoteMediator:** Paging kết hợp trạng thái **source** (Room) và **mediator** (mạng) thành **loadState**. Để chẩn đoán cần phân biệt **loadState.source** và **loadState.mediator**. Khi offline nhưng Room đã có item, không nên ẩn toàn bộ dữ liệu chỉ vì mediator làm mới thất bại.

### append đã đến cuối có nghĩa gì?

**LoadState.NotLoading** có thể mang **endOfPaginationReached=true**. Đây là thông tin đã đến cuối tập dữ liệu hiện hành, **không có nghĩa sau này sẽ không còn dữ liệu mới**. Không cần tự gọi API mỗi khi index == itemCount - 1; Paging đã có prefetch hints. Nếu nguồn hoàn tất sớm vì filter chỉ có 12 item dù pageSize là 30, đó là kết quả hợp lệ.

## 12. retry, refresh, invalidate và đổi criteria khác nhau

| Hành vi | Ý nghĩa | Dùng khi |
|---|---|---|
| **notes.retry()** | Thử lại các load thất bại trong generation hiện tại | Người dùng bấm Thử lại sau lỗi |
| **notes.refresh()** | Yêu cầu generation mới cho tiêu chí hiện tại | Pull-to-refresh hoặc nút làm mới |
| **PagingSource.invalidate()** | Đánh dấu source cũ không còn hợp lệ | Room/Paging nhận ra dữ liệu underlying thay đổi |
| **Đổi NoteCriteria** | flatMapLatest thay Pager/Flow tương ứng | Từ khóa/favorites/tag/sort đổi |

**Đừng gọi cả bốn cùng lúc chỉ vì muốn “chắc chắn” làm mới.** Đổi bộ lọc vốn đã khiến Pager mới được tạo. Gọi refresh và invalidate thêm có thể làm tải lại thừa.

### Room thay đổi mà query không đổi

Ví dụ query hiện hành là “Flow” và favorites=true. WorkManager đồng bộ note mới có tên “Flow nâng cao”, isFavorite=true:

~~~text
WorkManager -> Room upsert
       ↓
Room invalidates PagingSource liên quan
       ↓
Paging tải generation/segment phù hợp
       ↓
Ghi chú mới xuất hiện đúng WHERE / ORDER BY
~~~

UI không cần tự reload cả database. **Room là nguồn dữ liệu local mà UI quan sát**.

### Retry không thay bộ lọc

Nếu APPEND lỗi khi đang lọc tag Kotlin, **notes.retry()** phải thử tải tiếp cùng generation hiện hành; không xóa tag để tải tất cả. Nếu người dùng đã đổi criteria trước lúc bấm nút, LazyPagingItems đã chuyển sang generation mới, vì vậy UI chỉ nên gọi retry trên instance đang được render.

### refresh không chứng minh server đã đồng bộ

Với **Room-only PagingSource**, gọi refresh chỉ đọc lại SQLite. Nó không tự gọi một endpoint HTTP hoặc enqueue WorkManager. Nếu app có RemoteMediator, refresh có thể kích hoạt Mediator theo contract. Với luồng sync riêng WorkManager, cần một hành động sync riêng có lifecycle và retry phù hợp.

## 13. Đổi query khi các trang cũ còn đang tải

Một chuỗi sự kiện:

~~~text
t=0ms:     query="Ro"
t=100ms:   query="Room"
t=180ms:   favoritesOnly=true
t=450ms:   tagId="tag-database"
t=700ms:   người dùng xóa query
~~~

Trong lúc debounce, có thể có vài criteria trung gian. **Mỗi criteria phải có dòng PagingData/Pager chính xác**, không dùng một MutableList chung tự nối các response đến sau.

**flatMapLatest** thay collection cũ khi criteria mới phát. Nhưng:

- Một HTTP GET có thể đã tới server trước khi client cancel; không được thiết kế endpoint tìm kiếm GET gây side effect nghiệp vụ.
- Room update từ Worker khác có thể hoàn tất sau khi criteria đổi và khiến một PagingSource invalidate; đó là cập nhật database hợp lệ.
- Một repository tự chia sẻ MutableList không có query key có thể làm lẫn dữ liệu dù dùng flatMapLatest; sự cố nằm ở cache tự viết sai quy tắc.
- Chuyển account là vấn đề bảo mật: phải che dữ liệu cũ ngay, không debounce như query text.

Anti-pattern:

~~~kotlin
// Không nên dùng một list chung cho mọi query generation.
val loadedNotes = mutableListOf<NoteItem>()

fun appendPage(page: List<NoteItem>) {
    loadedNotes.addAll(page)
}
~~~

Đoạn này không biết page thuộc query nào, đã retry trùng chưa, hay dữ liệu có bị invalidated không. Với Paging 3, **LazyPagingItems** quản lý snapshot của generation hiện hành; không cần tự nối list thủ công.

## 14. RemoteMediator: phân trang kết quả khi server cũng tìm kiếm

Các ví dụ trước dùng Room PagingSource nên **tìm kiếm trên dữ liệu đã nằm trong SQLite**. Khi server giữ hàng triệu ghi chú và thiết bị chỉ cache một phần, phải chọn rõ chiến lược thay vì âm thầm trình bày cache như toàn bộ kết quả.

### Chiến lược A — Sync chung và lọc local

~~~mermaid
flowchart LR
    SERVER["Server delta sync"] --> WORK["WorkManager"]
    WORK --> DB["Room: ghi chú local"]
    DB --> SOURCE["Room PagingSource theo criteria"]
    SOURCE --> UI["Compose"]
~~~

Phù hợp khi app ghi chú offline-first giữ đủ dữ liệu quan trọng trong Room. Ưu điểm: có thể lọc/sắp xếp khi mất mạng, không cần remote key riêng cho từng query. Nhược điểm: nếu cache chỉ một phần dữ liệu server, thông báo kết quả phải nêu rõ **chỉ trong dữ liệu đã tải về**.

### Chiến lược B — Server search có phân trang và cache theo query

~~~mermaid
flowchart TD
    CRIT["account + query + filter + sort"] --> PAGER["Pager(queryKey)"]
    PAGER --> MED["RemoteMediator"]
    MED --> API["Server search endpoint"]
    MED --> ROOM["Room: note + membership + remote keys"]
    ROOM --> SOURCE["PagingSource theo queryKey"]
    SOURCE --> UI["Compose Paging"]
~~~

**RemoteMediator** nhận **LoadType.REFRESH, APPEND, PREPEND**, gọi server và ghi dữ liệu vào Room; Room vẫn là nguồn PagingData cho UI. Nếu server trả kết quả theo **relevance rank**, client phải lưu thứ tự/rank này thay vì sắp xếp lại bằng updatedAt một cách tùy ý.

### Vì sao cần query membership?

Nếu server mới trả trang 1 của query “Flow”, trong Room có thể đã có một note “Flow” được tải qua query “Kotlin” trước đó. Chạy SQLite LIKE trên toàn bảng và coi kết quả là **những mục server đã trả cho query Flow** sẽ sai. Có thể cần một bảng **membership** xác định note nào thuộc kết quả server query hiện hành.

~~~kotlin
@Entity(
    tableName = "search_membership",
    primaryKeys = [
        "accountId",
        "queryKey",
        "noteId"
    ],
    indices = [
        Index(
            value = [
                "accountId",
                "queryKey",
                "position"
            ]
        )
    ]
)
data class SearchMembershipEntity(
    val accountId: String,
    val queryKey: String,
    val noteId: String,
    val position: Long
)

@Entity(
    tableName = "search_remote_keys",
    primaryKeys = ["accountId", "queryKey"]
)
data class SearchRemoteKeyEntity(
    val accountId: String,
    val queryKey: String,
    val nextCursor: String?,
    val endReached: Boolean
)
~~~

**queryKey** định danh ổn định của account, query đã chuẩn hóa, favorites, tag, sort và contract version. Nó **khác** nextCursor: cursor là token do server cấp cho đúng query, có thể opaque và hết hạn. Không lưu raw query/cursor nhạy cảm vào telemetry tùy tiện.

### LoadType theo đúng queryKey

| LoadType | Cách lấy dữ liệu | Ghi Room |
|---|---|---|
| REFRESH | Request trang đầu hoặc refresh anchor đúng contract | Xóa/cập nhật **membership và remote key của queryKey hiện tại**, ghi trang mới |
| APPEND | Dùng nextCursor của **chính queryKey hiện tại** | Upsert note, membership và nextCursor |
| PREPEND | Nếu API chỉ có cuộn xuống, thường không cần request | Trả Success(endOfPaginationReached=true) theo chính sách |

**Không dùng một global nextCursor** cho tất cả bộ lọc. Cursor của “Flow” không được dùng để APPEND “Room”.

Skeleton ở repository:

~~~kotlin
@OptIn(ExperimentalPagingApi::class)
fun pagedServerSearch(
    accountId: String,
    criteria: NoteCriteria,
    queryKey: String
): Flow<PagingData<NoteItem>> =
    Pager(
        config = PagingConfig(pageSize = 30),
        remoteMediator = NoteSearchRemoteMediator(
            accountId = accountId,
            criteria = criteria,
            queryKey = queryKey,
            database = database,
            api = api
        ),
        pagingSourceFactory = {
            searchResultDao.pagingForQuery(
                accountId = accountId,
                queryKey = queryKey
            )
        }
    ).flow.map { page ->
        page.map { it.toItem() }
    }
~~~

**Lớp/method NoteSearchRemoteMediator, searchResultDao.pagingForQuery, database, api là thành phần ứng dụng phải triển khai**, không phải API mặc định của Paging. DAO thường JOIN membership với notes và ORDER BY position theo queryKey.

Bất biến của mediator:

1. Đọc remote key gắn với đúng account/queryKey/load type.
2. HTTP diễn ra **ngoài** transaction SQLite.
3. Validate quyền, response, cursor, sort/ranking theo contract.
4. Trong **Room.withTransaction** áp note, membership, remote key.
5. Commit xong mới trả MediatorResult.Success.
6. Nếu IOException, trả MediatorResult.Error; không tiến key.
7. **REFRESH query A không xóa toàn bộ bảng notes** dùng chung với query B hoặc các bản nháp local dirty.

Đối với API không hỗ trợ PREPEND, đừng dùng nextCursor APPEND để giả lập PREPEND. Với dữ liệu bị thu hồi quyền, phải xử lý xóa/ẩn cache theo chính sách truy cập chứ không chỉ thay membership hiển thị.

## 15. Offline và kết quả tìm kiếm chưa đầy đủ

Nếu mất mạng khi server search đang tải:

- **Có cache:** tiếp tục hiển thị dữ liệu Room và thông báo có thể chưa mới.
- **Không có cache nhưng chưa thể truy vấn server:** hiển thị lỗi mạng hoặc “Chưa thể xác minh kết quả”, không khẳng định server có 0 note.
- **Local search trên tập đồng bộ hoàn chỉnh:** có thể hiển thị empty state khi query Room trả rỗng.
- **Server search chưa đủ trang:** itemCount chỉ đại diện snapshot có thể quan sát được, không nhất thiết là totalCount trên server.

**Không lọc chỉ trên trang đã tải rồi suy ra kết quả toàn cục.** Nếu server trả 30 note đầu không chứa “Flow” nhưng trang thứ 20 có hàng trăm note phù hợp, lọc bằng Kotlin trên 30 note đầu cho kết quả rỗng sai. Điều kiện tìm kiếm cần được áp **trước khi xác định page boundaries**: trên SQL Room cho local Paging hoặc trên endpoint server cho remote Paging.

### WorkManager khác search tương tác

WorkManager phù hợp cho đồng bộ delta, đồng bộ khi mạng có trở lại hoặc tải xuống dữ liệu phải tồn tại qua vòng đời UI. Không enqueue một Worker mới sau mỗi ký tự tìm kiếm. UI search tương tác thường thuộc Paging/RemoteMediator với cancellation/load state riêng; WorkManager sync có constraints, retry và checkpoint bền vững.

**Room source of truth:** Khi Worker ghi thêm note, PagingSource có thể invalidate và query hiện tại tải lại đúng tập kết quả.

## 16. Chuyển account phải ngăn dữ liệu cũ ngay

Đổi account **không phải** một filter được phép debounce. Khi user-A logout và user-B login:

1. Ẩn kết quả Paging của A tức thì.
2. Tạo/khôi phục ViewModel, Pager đúng scope B; không dùng PagingData A đã cachedIn để render cho B.
3. DAO Room luôn có accountId filter và các bảng note/tag/membership/remote key phân vùng đúng.
4. Nếu noteId có thể trùng giữa hai account, dùng composite key hoặc database tách biệt; không tin id là global khi backend không bảo đảm.
5. API xác thực quyền server-side cho mỗi request, không coi cursor/queryKey là token cho phép đọc.
6. Worker hay HTTP response của A trả về muộn không được commit vào projection B.
7. Tag ID cũ cần xác minh lại hoặc reset vì có thể không thuộc B.

**Với dữ liệu nhạy cảm**, cần policy xóa/ẩn cache và điều phối WorkManager khi logout. Chỉ check accountId trong một Composable không đủ để bảo vệ dữ liệu nếu repository/DAO trộn scope.

## 17. Khôi phục criteria và scroll qua vòng đời

ViewModel thường sống qua configuration change, nhưng không sống qua process death. **cachedIn(viewModelScope)** không lưu bền vững PagingData. Để khôi phục những lựa chọn nhỏ, dùng **SavedStateHandle** hoặc route parameters; không đưa toàn bộ note list/cursor vào SavedStateHandle.

~~~kotlin
class SearchStateHolder(
    private val savedState: SavedStateHandle
) {
    val query: StateFlow<String> =
        savedState.getStateFlow("query", "")

    val favorites: StateFlow<Boolean> =
        savedState.getStateFlow(
            "favorites",
            false
        )

    fun onQueryChanged(text: String) {
        savedState["query"] = text
    }

    fun onFavoritesChanged(value: Boolean) {
        savedState["favorites"] = value
    }
}
~~~

Đây là **biến thể state holder**: khi tích hợp, thay MutableStateFlow tương ứng trong ViewModel ở mục 6 thay vì tạo hai nguồn state cạnh tranh. Tag ID cũng có thể được lưu nếu còn hợp lệ trong account hiện hành.

### Reset scroll khi criteria thực sự thay đổi

~~~kotlin
val listState = rememberLazyListState()
var previousKey by rememberSaveable {
    mutableStateOf<String?>(null)
}

LaunchedEffect(appliedCriteriaKey) {
    val old = previousKey
    if (old != null && old != appliedCriteriaKey) {
        listState.scrollToItem(0)
    }
    previousKey = appliedCriteriaKey
}
~~~

**Đây là snippet đặt trong Composable**; cần truyền listState vào LazyColumn và **appliedCriteriaKey** từ criteria đã qua debounce. Đừng reset theo rawQuery ở mỗi phím hoặc vì Room có note mới. Khi đổi account, key phải có scope hoặc route mới để không giữ vị trí list của user cũ.

## 18. Kiểm thử từ DAO đến ViewModel và Compose

Để chứng minh rằng **Paging + filter + search** đúng, cần kiểm ở nhiều tầng. Một test thấy 10 item hiển thị không chứng minh người dùng đổi query giữa lúc APPEND có kết quả đến muộn sẽ không bị lẫn dữ liệu.

| Tầng | Kiểu test | Mục tiêu |
|---|---|---|
| **Room DAO** | In-memory Room/instrumentation | WHERE, tag EXISTS, favorites, LIKE literal, ORDER BY |
| **Repository** | Fake DAO hoặc Room integration | Pager tạo PagingSource mới, PagingData mapping |
| **ViewModel Flow** | Kotlin coroutines test | Debounce, distinct, combine, flatMapLatest |
| **Compose UI** | Compose UI test với PagingData.from | Search field, chip, loading, empty, retry |
| **RemoteMediator** | Fake API + Room DB thực | Query key, REFRESH/APPEND, transaction rollback |
| **End-to-end** | Emulator/thiết bị | Offline, mạng yếu, cuộn, logout, process recreation |

### 18.1. Test Room PagingSource

Sau khi tạo một **Room in-memory database**, upsert dữ liệu bài tập ở mục 19 và đưa quan hệ note–tag vào bảng note_tags, ta có thể tải trang đầu:

~~~kotlin
val source = dao.pagingSourceNewest(
    accountId = "user-A",
    favoritesOnly = true,
    tagId = "tag-kotlin",
    pattern = toLikePattern("Flow")
)

val result = source.load(
    PagingSource.LoadParams.Refresh(
        key = null,
        loadSize = 20,
        placeholdersEnabled = false
    )
)

val page =
    result as PagingSource.LoadResult.Page<Int, NoteEntity>

assertEquals(
    listOf("note-1", "note-5", "note-6"),
    page.data.map { it.id }
)
~~~

**Giả định:** chạy trong coroutine của instrumentation/test Room, có dữ liệu fixture đã ghi, import PagingSource/JUnit đầy đủ. Khi kiểm thử lỗi query, cần xét khả năng LoadResult.Error, không ép mọi kết quả phải là Page. Test SQL cần chạy trên SQLite thật, không chỉ fake một List từ repository.

Những case bổ sung:

- Query rỗng, favorites=false, tagId=null trả toàn bộ note chưa xóa của user-A theo thứ tự mới nhất.
- Query “Flow”, favorites=false, tagId=tag-kotlin trả note khớp tag bất kể favorite.
- Query “100%” xử lý dấu % như literal theo chính sách.
- Note thuộc user-B tuyệt đối không xuất hiện trong query user-A.
- Khi note isFavorite chuyển từ true sang false, query favorites invalidated và không còn hiển thị note ấy.
- Với hai note cùng updatedAt, tie-breaker id quyết định thứ tự ổn định.

### 18.2. Test debounce với thời gian ảo

~~~kotlin
@OptIn(FlowPreview::class)
@Test
fun rapidTypingEmitsFinalQuery() = runTest {
    val raw = MutableStateFlow("")
    val emitted = mutableListOf<String>()

    backgroundScope.launch {
        raw.debounce(300).collect { emitted += it }
    }

    runCurrent()
    raw.value = "F"
    advanceTimeBy(100)
    raw.value = "Fl"
    advanceTimeBy(100)
    raw.value = "Flow"
    advanceTimeBy(300)
    runCurrent()

    assertEquals("Flow", emitted.last())
}
~~~

Import **kotlinx.coroutines.test.runTest/advanceTimeBy/runCurrent**, MutableStateFlow/debounce/collect, FlowPreview, coroutine launch và JUnit. Dùng test scheduler thay vì Thread.sleep khiến test nhanh và có tính xác định. Nếu test ViewModel với **viewModelScope**, hãy dùng MainDispatcherRule hoặc TestDispatcher phù hợp cho Main.

### 18.3. Test phân biệt request cũ và mới

Một fake repository có thể ghi lại mọi criteria được gọi:

~~~kotlin
class FakeSearchRepository : NotesSearchRepository {

    val requests = mutableListOf<NoteCriteria>()

    override fun pagedNotes(
        accountId: String,
        criteria: NoteCriteria
    ): Flow<PagingData<NoteItem>> {
        requests += criteria

        return flowOf(
            PagingData.from(
                listOf(
                    NoteItem(
                        id = criteria.query,
                        title = criteria.query,
                        updatedAt = 1L,
                        isFavorite = false
                    )
                )
            )
        )
    }
}
~~~

Test bằng một collector phù hợp để pipeline ViewModel thật sự được thu thập; **Flow<PagingData> là lazy**, chỉ đọc property không làm phát request. Với fake delayed Flow, đưa criteria A rồi criteria B và xác minh snapshot cuối cùng phản ánh B, không tự append A. Có thể dùng **AsyncPagingDataDiffer** trong unit test hoặc Compose UI test tùy cấu hình dependency.

**Fake không kiểm chứng SQL hoặc atomicity của Room/RemoteMediator**. Những tầng đó cần integration tests riêng.

### 18.4. Test RemoteMediator

- APPEND “Flow” không được đọc nextCursor của “Room”.
- REFRESH query A không xóa membership query B hoặc local dirty notes.
- Nếu API lỗi trước transaction, không tiến remote key.
- Nếu DAO ném lỗi trong Room transaction, upsert/membership/key cùng rollback.
- Nếu server trả một trang trùng sau retry, primary key và revision policy không tạo bản sao sai.
- Nếu server trả ranking khác, thứ tự membership/DAO phải khớp server.
- Nếu session A bị thu hồi trong khi request đang bay, response A không được ghi vào projection của B.
- Offline mà Room có cache: item vẫn hiển thị, kèm thông báo kết quả có thể chưa mới.

### 18.5. Ma trận 24 tình huống kiểm thử độc lập

| Mã | Điều kiện kiểm thử | Kết quả mong đợi |
|---|---|---|
| T01 | Query rỗng, không filter | Chỉ note đúng account, deleted=false, sắp mới nhất |
| T02 | Gõ F → Fl → Flow nhanh | Chỉ giá trị ổn định được phát sau debounce |
| T03 | Xóa trắng query | Criteria trống áp nhanh theo chính sách 0 ms |
| T04 | Bật favorites | SQL chỉ lấy isFavorite=true |
| T05 | Chọn tag Kotlin | SQL EXISTS trả note có quan hệ tag Kotlin |
| T06 | Chọn lại tag đang chọn | distinctUntilChanged không tạo Pager thừa |
| T07 | Hai ghi chú có updatedAt bằng nhau | Thứ tự vẫn ổn định theo id |
| T08 | Tìm literal 100% | Dấu % được escape, không tự làm wildcard |
| T09 | Query có dấu tiếng Việt | Theo đúng quy tắc normalization đã thiết kế |
| T10 | Query kết quả rỗng, load hoàn tất | Empty state, không báo lỗi |
| T11 | Refresh lỗi khi chưa có cache | Full-screen error và retry |
| T12 | Refresh lỗi khi đã có cache | Giữ cache và hiện banner thông báo |
| T13 | APPEND đang tải | Có footer Loading, giữ item hiện có |
| T14 | APPEND lỗi | Footer Retry, không xóa item đã có |
| T15 | APPEND endOfPaginationReached=true | Dừng nạp thêm đúng phạm vi |
| T16 | User đổi query trong khi load cũ còn chạy | Không trộn trang generation cũ vào mới |
| T17 | Room được WorkManager upsert note phù hợp | PagingSource invalidated, kết quả cập nhật |
| T18 | User đổi filter ở item 100 | Scroll reset đúng chính sách, không giật mỗi recomposition |
| T19 | Xoay màn hình | State/scroll hợp lý, không tạo Pager vô cớ |
| T20 | Process death | Khôi phục query/filter nhỏ nếu thiết kế; PagingData tải lại |
| T21 | RemoteMediator REFRESH query A | Không xóa nhầm membership query B hoặc local dirty |
| T22 | RemoteMediator APPEND query B | Dùng nextCursor của B, không dùng cursor A |
| T23 | Offline và server cache chưa đủ | Không tuyên bố kết quả rỗng là toàn bộ server |
| T24 | Logout A và login B lúc request A đang bay | Che ngay dữ liệu A và không commit A sang B |

Mỗi hàng là **một ca độc lập** có trạng thái ban đầu, account, query và điều kiện mạng xác định. Không cộng dồn T11 vào T12 hoặc T21 vào T22: các tình huống kiểm tra những nhánh khác nhau của LoadState hay remote key.

## 19. Bài thực hành: tìm kiếm ghi chú có filter và Paging

### Dữ liệu độc lập

Giả sử toàn bộ các note dưới đây thuộc **user-A**, **deleted=false**, có updatedAt là số lớn hơn nghĩa là mới hơn. Danh sách được sắp xếp **updatedAt DESC, id DESC**. Tag chỉ có **Kotlin**, **Room** hoặc **Compose**.

| ID | Tiêu đề | updatedAt | Yêu thích | Tag |
|---|---|---:|---|---|
| note-1 | Flow Kotlin | 600 | Có | Kotlin |
| note-2 | Room Paging | 550 | Có | Room |
| note-3 | Flow cơ bản | 500 | Không | Kotlin |
| note-4 | Compose Flow | 470 | Có | Compose |
| note-5 | Flow nâng cao | 430 | Có | Kotlin |
| note-6 | Kotlin StateFlow | 390 | Có | Kotlin |
| note-7 | Flow và Room | 350 | Có | Room |
| note-8 | Kotlin UI | 310 | Không | Kotlin |

**Quy tắc giả định của bài tập:** Query LIKE khớp các ký tự “Flow” trong tiêu đề tương ứng như đã viết; không xét bỏ dấu tiếng Việt vì từ khóa là ASCII. Page size dùng trong bài tập là **2 item cho mỗi page**, dù code production ở mục 5 đề xuất 30.

### Phần A — Lọc và phân trang

1. Query ban đầu rỗng, favorites=false, tag=null: ghi ra 4 trang kết quả theo thứ tự.
2. Query “Flow”, favorites=false, tag=null: ghi danh sách các note khớp.
3. Query “Flow”, favorites=true, tag=null: ghi danh sách các note khớp.
4. Query “Flow”, favorites=true, tag=Kotlin: ghi các note khớp và chia theo page size 2.
5. Từ kết quả bước 4, user chọn tag Room: liệt kê các note mới. Có nên append chúng vào trang cũ không?
6. User gõ “100%”: giải thích cách SQLite LIKE hiểu dấu % và cách thoát ký tự đó.

### Phần B — ViewModel và lifecycle

7. Thiết kế rawQuery, favoritesOnly, selectedTagId bằng MutableStateFlow hoặc SavedStateHandle.
8. Debounce từ khóa 300 ms, còn favorites/tag phát ngay.
9. Dùng combine để tạo NoteCriteria; dùng distinctUntilChanged để tránh Pager thừa.
10. Dùng flatMapLatest để tạo Pager mới khi criteria thay đổi.
11. Đặt cachedIn(viewModelScope) ở dòng cuối và giải thích điều gì xảy ra sau process death.
12. Khi đang cuộn tới item thứ 100 rồi đổi tag, quyết định có đưa danh sách về đầu không và phải tránh reset khi nào.

### Phần C — UI và dữ liệu từ server

13. Trong Compose, dùng collectAsLazyPagingItems và LazyColumn với key theo note.id.
14. Viết UI cho refresh Loading, refresh Error, empty, append Loading và append Error.
15. Giải thích khác nhau giữa notes.retry() và notes.refresh().
16. Nếu server chỉ cache được một phần, vì sao không thể khẳng định “Không có kết quả trên server” khi Room trả rỗng?
17. Thiết kế queryKey và remote key cho hai từ khóa “Flow”, “Room”.
18. Nếu user đổi account từ A sang B, nêu cách ngăn thấy dữ liệu A.
19. Nêu ba trường hợp test để chứng minh kết quả không lẫn generation.
20. Đề xuất cách tìm kiếm tiếng Việt không dấu khi LIKE không đáp ứng yêu cầu.

### Tự đối chiếu — tập kết quả và các trang

| Truy vấn độc lập | Kết quả theo thứ tự |
|---|---|
| query rỗng, favorites=false, tag=null | note-1, note-2, note-3, note-4, note-5, note-6, note-7, note-8 |
| query=Flow, favorites=false, tag=null | note-1, note-3, note-4, note-5, note-6, note-7 |
| query=Flow, favorites=true, tag=null | note-1, note-4, note-5, note-6, note-7 |
| query=Flow, favorites=true, tag=Kotlin | **note-1, note-5, note-6** |
| query=Flow, favorites=true, tag=Room | **note-7** |

Với **query=Flow, favorites=true, tag=Kotlin** và **pageSize=2**:

~~~text
Trang 1 = [note-1, note-5]
Trang 2 = [note-6]
Hết tập kết quả của criteria này
~~~

Đổi sang tag Room tạo criteria/generation mới:

~~~text
Trang đầu mới = [note-7]
Không nối [note-7] vào [note-1, note-5, note-6]
~~~

**Từng hàng trong bảng tự đối chiếu là một ca độc lập**, không cộng dồn state từ hàng trước. Kết quả của bước 4 không phải trạng thái khởi đầu cho bước 3.

### Đáp án gợi ý về cơ chế

- **SQL WHERE** áp các điều kiện trước khi phân trang, không lọc List sau khi nạp.
- **flatMapLatest** đổi dòng PagingData khi criteria đổi; không tự nối request cũ.
- **cachedIn** cache trong vòng đời ViewModel, không lưu qua process death.
- **retry** dùng cho load bị lỗi, **refresh** làm mới generation của criteria hiện tại.
- **Empty** cần load hoàn tất và nguồn dữ liệu đủ chứng minh phạm vi; offline server search có thể chưa đủ.
- **Remote key** phải ràng buộc với account/queryKey/sort, không chia sẻ vô điều kiện.
- **Đổi account** cần ẩn dữ liệu cũ ngay, phân vùng Room/remote keys và xác thực server.
- **Tìm không dấu** cần chiến lược normalization/FTS/index phù hợp, không dựa vào LIKE mặc định.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tải toàn bộ notes rồi filter bằng Kotlin | Tốn RAM/CPU, mất ý nghĩa paging | Đưa WHERE vào Room PagingSource |
| Chỉ filter 30 item vừa tải của server | Tuyên bố rỗng sai dù trang sau có match | Server lọc trước khi phân trang |
| Tạo Pager trong Composable | Recomposition có thể tạo nguồn mới | Repository + ViewModel |
| Gọi refresh mỗi lần rawQuery đổi | Truy vấn quá nhiều, không phải criteria mới | Debounce + flatMapLatest |
| Debounce luôn cả favorites/tag/account | Chậm phản hồi, account cũ có thể lộ | Chỉ debounce text theo UX |
| Không distinct criteria | Tạo Pager khi giá trị không đổi | distinctUntilChanged |
| Tự append nhiều query vào MutableList | Dữ liệu generation cũ lẫn vào mới | PagingData/LazyPagingItems |
| Không tie-break trong ORDER BY | Item có timestamp bằng nhau thiếu thứ tự ổn định | ORDER BY updatedAt, id |
| Ghép SQL từ raw query | Injection hoặc ký tự không hợp lệ | Bind parameter + escape LIKE |
| Tin LIKE hỗ trợ tìm tiếng Việt không dấu | Kết quả tìm kiếm sai kỳ vọng | FTS/normalization phù hợp |
| Dùng index làm Compose item key | State UI có thể gắn sai note | Key theo note.id |
| itemCount=0 luôn là empty | Che lỗi mạng/remote incomplete | Xem LoadState và phạm vi cache |
| Một global nextCursor cho mọi query | Bỏ sót/trộn trang giữa filters | Query-scoped remote keys |
| REFRESH xóa tất cả notes | Mất cache query khác và local dirty | Reset membership/key đúng query |
| Lưu remote key trước data transaction | Crash bỏ trang chưa áp | Room withTransaction |
| cachedIn GlobalScope hoặc cache qua user | Rò rỉ lifecycle/scope | cachedIn(viewModelScope) đúng ownership |
| Query filter thay đổi nhưng giữ scroll 100 | UI trống hoặc nhảy khó hiểu | Reset có chủ đích theo criteria |
| Worker đồng bộ nhưng UI luôn gọi refresh thủ công | Load thừa, khó theo dõi | Room invalidation tự kích hoạt |
| Đổi tài khoản mà giữ PagingData cũ | Hiển thị dữ liệu sai quyền | Che kết quả ngay, tạo lại owner |
| Chỉ test happy path | Không thấy lỗi APPEND, logout hoặc race | Unit/integration/UI test matrix |

## 21. Checklist nghiệm thu

- [ ] Criteria có query, favorites, tag và sort phù hợp; không chứa state mutable tùy tiện.
- [ ] Query text được trim/debounce theo yêu cầu; filter control phát ngay.
- [ ] Account/scope change không bị debounce như một input tìm kiếm.
- [ ] Room DAO trả PagingSource, WHERE được áp trước khi phân trang.
- [ ] Query bind parameter, wildcard LIKE có chính sách escape rõ.
- [ ] ORDER BY có thứ tự ổn định và được kiểm tra với timestamp trùng.
- [ ] SQL query có index/projection/Paging phù hợp và được đo bằng query plan.
- [ ] Repository tạo Pager đúng criteria, không giữ một PagingSource instance cố định.
- [ ] Flow combine + distinctUntilChanged + flatMapLatest tạo dòng PagingData mới đúng lúc.
- [ ] cachedIn đặt ở viewModelScope sau pipeline PagingData.
- [ ] Compose dùng collectAsLazyPagingItems và stable keys theo note.id.
- [ ] UI phân biệt refresh Loading/Error, append Loading/Error và empty.
- [ ] retry và refresh được gọi đúng mục đích, không tải lại thừa khi đổi filter.
- [ ] Khi Room ghi dữ liệu mới, PagingSource được invalidated và UI phản ánh dữ liệu.
- [ ] Vị trí scroll được reset/khôi phục theo criteria và vòng đời hợp lý.
- [ ] Nếu server search theo query, remote keys và membership được phân vùng theo account/queryKey.
- [ ] RemoteMediator dùng Room transaction để ghi data/membership/key cùng nhau.
- [ ] Không xóa local dirty hoặc cache query khác khi refresh một query.
- [ ] Khi offline, UI không tuyên bố kết quả server là đầy đủ nếu chưa thể xác minh.
- [ ] Khi logout/chuyển account, không hiển thị cache/PagingData scope cũ.
- [ ] Có test DAO WHERE/ORDER BY, Flow debounce, load errors và query switch race.
- [ ] Có test remote key theo query, retry/transaction rollback và offline behavior.

## 22. Tổng kết

Để **kết hợp Paging với bộ lọc và truy vấn tìm kiếm** đúng, hãy đặt **WHERE/ORDER BY tại nguồn phân trang**: Room PagingSource cho dữ liệu local hoặc server search endpoint cho remote. Đừng tải một phần dữ liệu rồi dùng Kotlin filter như thể đó là toàn bộ dataset. Mô hình criteria bất biến gồm query, favorites, tag và sort giúp mọi trang thuộc một điều kiện xác định.

Ở tầng Kotlin, **debounce** giảm query theo mỗi phím, **combine/distinctUntilChanged** tạo điều kiện tìm kiếm ổn định, **flatMapLatest** thay dòng Pager khi criteria mới đến, và **cachedIn(viewModelScope)** quản lý cache theo vòng đời màn hình. Ở Compose, **collectAsLazyPagingItems** cùng **LazyColumn/stable keys/LoadState** tạo giao diện phản hồi đúng loading, lỗi, retry và empty.

Nếu ứng dụng đồng bộ offline-first, **Room** là nguồn local UI quan sát, **WorkManager** cập nhật Room theo chính sách. Với server-side search, **RemoteMediator** cần remote keys/membership theo đúng account/query và transaction bền vững; không trộn cursor của hai bộ lọc hoặc xóa local dirty khi refresh. Kiểm thử các trường hợp **đổi criteria khi request cũ còn chạy, itemCount=0 lúc mạng lỗi, tie-break ORDER BY, process recreation và logout** mới bảo đảm trải nghiệm thật sự đáng tin cậy.

### Tài liệu tham khảo

- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
- [Android Developers — Load and display paged data](https://developer.android.com/topic/libraries/architecture/paging/v3-paged-data)
- [Android Developers — Page from network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db)
- [Android Developers — PagingSource API](https://developer.android.com/reference/kotlin/androidx/paging/PagingSource)
- [Android Developers — PagingData API](https://developer.android.com/reference/kotlin/androidx/paging/PagingData)
- [Android Developers — RemoteMediator API](https://developer.android.com/reference/kotlin/androidx/paging/RemoteMediator)
- [Android Developers — Paging Compose](https://developer.android.com/reference/kotlin/androidx/paging/compose/package-summary)
- [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow)
- [Android Developers — Collect flows with lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)






