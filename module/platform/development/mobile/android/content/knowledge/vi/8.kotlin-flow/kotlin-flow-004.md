# Chuyển sang truy vấn mới bằng flatMapLatest

## Mục tiêu bài học

Trong ứng dụng **Android xây dựng bằng Kotlin và Jetpack Compose**, người dùng có thể liên tục thay đổi từ khóa tìm kiếm khi danh sách ghi chú, sản phẩm hoặc bài viết vẫn đang được tải. Nếu mỗi từ khóa tự tạo một tác vụ mạng hoặc một luồng truy vấn Room độc lập, kết quả của từ khóa cũ có thể xuất hiện sau kết quả mới. Giao diện khi đó hiển thị dữ liệu không tương ứng với văn bản đang nhập.

**flatMapLatest** là toán tử **Kotlin Flow** cho trường hợp một giá trị đầu vào mới cần **thay thế việc thu thập Flow bên trong của đầu vào trước**. Bài này tập trung vào việc chuyển sang truy vấn mới, hủy công việc cũ đúng cách và ghép toán tử vào luồng dữ liệu **ViewModel → Repository → Room/API → UI Compose**.

Sau bài học, bạn có thể:

- Mô tả chính xác cách **flatMapLatest** nhận từng giá trị từ Flow nguồn, tạo Flow con và chuyển sang Flow con mới.
- Giải thích bằng dòng thời gian tại sao kết quả truy vấn cũ bị bỏ khi truy vấn mới xuất hiện.
- Kết hợp **debounce**, **distinctUntilChanged**, **flatMapLatest**, **catch** và **stateIn** để tạo màn hình tìm kiếm.
- Phân biệt **flatMapLatest**, **flatMapConcat**, **flatMapMerge**, **mapLatest** và **collectLatest**.
- Tránh hiểu sai rằng hủy Flow luôn hủy được mọi thao tác mạng hoặc đảo ngược dữ liệu đã ghi.
- Kiểm thử trường hợp truy vấn thay đổi giữa lúc tác vụ trước đang chạy, gồm lỗi và cancellation.

> **Phạm vi:** Các ví dụ sử dụng API trong **kotlinx.coroutines.flow**. Một số phiên bản thư viện đánh dấu **flatMapLatest** là API thử nghiệm; có thể cần **@OptIn(ExperimentalCoroutinesApi::class)**. **debounce** có thể yêu cầu **@OptIn(FlowPreview::class)**. Kiểm tra phiên bản dependency thực tế khi biên dịch.

## 1. Tình huống: người dùng gõ nhanh hơn tốc độ truy vấn

Giả sử người dùng nhập tiêu đề ghi chú trong một ô tìm kiếm:

1. Người dùng gõ **"K"**. Ứng dụng bắt đầu tìm ghi chú có tiêu đề phù hợp.
2. Ngay sau đó người dùng gõ **"Ko"**. Yêu cầu trước có thể chưa xong.
3. Người dùng tiếp tục gõ **"Kot"**. Giao diện cần phản ánh từ khóa **"Kot"**.
4. Một yêu cầu cũ hoàn thành chậm hơn. Nếu không quản lý, kết quả **"K"** có thể ghi đè kết quả **"Kot"**.

Đây không đơn thuần là vấn đề “chạy nhiều việc cùng lúc”. Đây là yêu cầu nghiệp vụ **chỉ theo dõi truy vấn hiện tại**. Các Flow tìm kiếm trước không còn hữu ích khi người dùng đã chuyển từ khóa.

Một thiết kế gọi API tự do từ mỗi lần nhập có thể gặp rủi ro:

~~~kotlin
// Ví dụ không nên dùng: mỗi lần nhập tạo một việc độc lập.
fun onSearchTextChangedBad(text: String) {
    viewModelScope.launch {
        val notes = repository.searchOnce(text)
        _notes.value = notes
    }
}
~~~

Nếu gọi hàm nhiều lần, nhiều coroutine chạy trong **viewModelScope** nhưng không tự hủy lẫn nhau. Structured concurrency bảo đảm chúng thuộc scope ViewModel, **không tự quyết định kết quả nào mới nhất**. Một coroutine của truy vấn cũ có thể hoàn thành muộn và ghi **_notes.value**.

Giải pháp theo Flow: biến nội dung tìm kiếm thành **Flow các từ khóa**; mỗi từ khóa tạo một **Flow kết quả**; khi từ khóa mới đến, **flatMapLatest** ngừng thu thập Flow cũ và chuyển sang Flow mới.

~~~mermaid
flowchart LR
    INPUT["TextField<br/>từ khóa"] --> QUERY["MutableStateFlow<String>"]
    QUERY --> NORMALIZE["trim + distinctUntilChanged"]
    NORMALIZE --> DEBOUNCE["debounce"]
    DEBOUNCE --> SWITCH["flatMapLatest"]
    SWITCH --> ROOM["Repository.search(query)<br/>Flow<List<Note>>"]
    ROOM --> STATE["StateFlow<SearchUiState>"]
    STATE --> UI["Compose UI"]
~~~

## 2. Hiểu cơ chế của flatMapLatest

Cú pháp tổng quát:

~~~kotlin
fun <T, R> Flow<T>.flatMapLatest(
    transform: suspend (T) -> Flow<R>
): Flow<R>
~~~

Đây là chữ ký khái quát để hiểu ý nghĩa; chi tiết annotation, tham số và overload có thể khác theo phiên bản thư viện.

Giả sử Flow nguồn phát các giá trị **q1**, **q2**, **q3**:

- Khi nhận **q1**, toán tử gọi **transform(q1)** để tạo **inner Flow 1**, rồi thu thập kết quả của nó.
- Khi nhận **q2**, toán tử **hủy việc thu thập inner Flow 1** và bắt đầu inner Flow 2 do **transform(q2)** trả về.
- Khi nhận **q3**, inner Flow 2 bị hủy và được thay bởi inner Flow 3.
- Khi Flow nguồn kết thúc, toán tử đợi việc thu thập inner Flow cuối cùng kết thúc và hoàn thành nếu không có lỗi.

**Điểm cốt lõi:** “latest” là **giá trị nguồn mới nhất đã đến được flatMapLatest**, không nhất thiết là ký tự mới nhất người dùng vừa gõ nếu phía trước có **debounce**. Và toán tử hủy **luồng con đang được thu thập**, chứ không hoàn tác các giá trị mà nó đã phát ra trước đó.

### Dòng thời gian minh họa

Giả sử không dùng debounce và mọi truy vấn cần 300 ms để trả kết quả:

| Thời điểm | Flow từ khóa phát | Việc đang được thu thập | Kết quả |
|---|---|---|---|
| 0 ms | **"K"** | Tìm **K** bắt đầu | Chưa có |
| 100 ms | **"Ko"** | Hủy truy vấn **K**, tìm **Ko** | **K** chưa kịp trả |
| 180 ms | **"Kot"** | Hủy truy vấn **Ko**, tìm **Kot** | **Ko** chưa kịp trả |
| 480 ms | Không có từ khóa mới | Truy vấn **Kot** hoàn tất | Phát kết quả **Kot** |

Nếu truy vấn cũ đã phát một danh sách trước lúc bị hủy, danh sách đó **có thể đã được collector nhận và hiển thị**. Đổi từ khóa không tự xóa một trạng thái UI trước đó; nên phát trạng thái **Loading(query)** cho truy vấn mới hoặc gắn **query** vào kết quả để UI biết nó thuộc từ khóa nào.

### Mã Kotlin tối giản

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf

@OptIn(ExperimentalCoroutinesApi::class)
fun latestSearch(): Flow<String> {
    val queries = flow {
        emit("K")
        delay(100L)
        emit("Ko")
        delay(80L)
        emit("Kot")
    }

    return queries.flatMapLatest { query ->
        flow {
            delay(300L)
            emit("Kết quả cho: " + query)
        }
    }
}
~~~

Thu thập Flow đến khi hoàn thành sẽ chỉ cho kết quả **"Kết quả cho: Kot"** theo thời gian giả định ở ví dụ. Dòng **delay()** hỗ trợ hủy, nên các inner Flow cũ dừng trước khi phát. **Flow** không tự chạy chỉ vì được tạo; phải có collector (ví dụ **collect()**, **toList()**, hoặc một **stateIn** đang có subscriber) để bắt đầu.

## 3. Flow nguồn lạnh, luồng trạng thái nóng và việc thu thập

Để dùng flatMapLatest đúng, cần phân biệt:

| Khái niệm | Cách hoạt động | Liên hệ với tìm kiếm |
|---|---|---|
| **Cold Flow** | Mỗi collector thường kích hoạt quá trình phát dữ liệu riêng | Flow từ truy vấn Room hoặc hàm **flow { ... }** có thể bắt đầu lại khi được collect |
| **StateFlow** | Hot Flow giữ giá trị mới nhất, có thể có nhiều collector | Giữ văn bản ô tìm kiếm và UiState của ViewModel |
| **SharedFlow** | Hot Flow phát sự kiện/giá trị đến các collector theo cấu hình replay/buffer | Phù hợp với một số luồng sự kiện; cần xác định cách xử lý khi không có collector |
| **flatMapLatest** | Toán tử chuyển từ một Flow nguồn sang Flow con mới nhất | Hủy việc collect Flow tìm kiếm cũ khi query mới đến |
| **stateIn** | Chuyển Flow thành StateFlow chia sẻ kết quả trong một scope | Cho Compose đọc trạng thái và tránh lặp cùng một pipeline cho mọi subscriber |

Khi **flatMapLatest** hủy việc thu thập một Flow lạnh, việc phát dữ liệu thuộc collection đó thường bị hủy nếu API bên dưới hỗ trợ cancellation. Nếu inner Flow lấy dữ liệu từ một **SharedFlow** do một hệ thống khác đã tự khởi chạy, hủy collector **không nhất thiết dừng producer nóng đó**.

Do đó, đừng hiểu “flatMapLatest hủy request” theo nghĩa tuyệt đối. Mức độ hủy socket, công việc blocking hoặc thao tác I/O phụ thuộc API đang sử dụng. Toán tử bảo đảm **quan hệ hủy trong cấu trúc coroutine**; thư viện repository/API cần hợp tác đúng với cancellation.

## 4. Tách các bước xử lý đầu vào: trim, distinctUntilChanged và debounce

Một luồng tìm kiếm thường không nên gọi Room/API sau mỗi ký tự mà người dùng vừa nhập. Ta có thể dùng ba bước chuẩn bị dữ liệu.

### Chuẩn hóa từ khóa

~~~kotlin
val normalizedQueries: Flow<String> = query
    .map { raw -> raw.trim() }
    .distinctUntilChanged()
~~~

Ở đây **query** là **StateFlow<String>** trong ViewModel. **trim()** loại khoảng trắng ở hai đầu; **distinctUntilChanged()** loại những giá trị liên tiếp giống nhau. Ví dụ hai lần nhập **"Room"** và **"Room "** tạo cùng từ khóa sau trim, nên không bắt đầu một truy vấn khác chỉ vì dấu cách cuối.

Chính sách này chỉ là minh họa. Nếu việc tìm kiếm cần phân biệt khoảng trắng ở đầu/cuối hoặc thay đổi case theo yêu cầu nghiệp vụ, không tự áp dụng trim hay lowercase mà không cân nhắc.

### Debounce để đợi người dùng tạm ngừng nhập

~~~kotlin
@OptIn(FlowPreview::class)
fun Flow<String>.queriesAfterPause(): Flow<String> =
    debounce(300L)
~~~

**debounce(300)** chỉ phát một từ khóa sau khi không có từ khóa mới trong khoảng 300 ms; nếu nguồn kết thúc, giá trị chờ cuối cùng có thể được phát ngay khi hoàn tất. Mục tiêu là giảm những truy vấn không cần thiết khi người dùng đang gõ liên tục.

Một cấu hình khác cho phép **xóa toàn bộ từ khóa** được phản ánh ngay, còn từ khóa không rỗng đợi 300 ms:

~~~kotlin
@OptIn(FlowPreview::class)
fun Flow<String>.debounceSearch(): Flow<String> =
    debounce { text ->
        if (text.isEmpty()) 0L else 300L
    }
~~~

Lưu ý: **debounce không phải cancellation của truy vấn trước**. Khi người dùng thay ký tự, thay đổi mới **chưa đến flatMapLatest** trong thời gian debounce. Inner Flow của truy vấn cũ vẫn có thể phát một kết quả trước khi 300 ms trôi qua. Vì vậy, khi hiển thị dữ liệu trên UI, cần kiểm tra **trạng thái kết quả có thuộc truy vấn đang nhập hay không**, hoặc đưa vào chính sách hiển thị dữ liệu cũ có chủ đích.

### Thứ tự toán tử có ý nghĩa

Một chuỗi phù hợp với ví dụ tìm kiếm:

~~~kotlin
query
    .map { it.trim() }
    .distinctUntilChanged()
    .debounce { if (it.isEmpty()) 0L else 300L }
    .flatMapLatest { normalizedQuery ->
        repository.searchNotes(normalizedQuery)
    }
~~~

- **map** trước **distinctUntilChanged** bảo đảm so sánh những giá trị **sau chuẩn hóa**.
- **distinctUntilChanged** trước **debounce** giúp tránh reset thời gian chờ chỉ vì một giá trị tương đương được nhập lại.
- **debounce** trước **flatMapLatest** giúp chỉ tạo Flow con cho những từ khóa đã được chọn để truy vấn.
- **flatMapLatest** làm nhiệm vụ chuyển inner Flow khi từ khóa mới **được phát từ debounce**.

Nếu ứng dụng cần thông báo **đang tìm** ngay khi người dùng gõ, có thể dùng **raw query StateFlow** để xác định trạng thái hiển thị, thay vì đợi kết quả của pipeline debounce.

## 5. Repository với Room: mỗi từ khóa tạo một Flow kết quả

Ví dụ ứng dụng lưu ghi chú bằng Room:

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val updatedAt: Long
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE title LIKE '%' || :query || '%' " +
            "ORDER BY updatedAt DESC"
    )
    fun searchByTitle(query: String): Flow<List<NoteEntity>>
}
~~~

**Room** hỗ trợ trả **Flow** từ DAO, phát dữ liệu khi bắt đầu được collect và có thể phát lại khi bảng liên quan thay đổi. Truy vấn dùng tham số **:query**, không ghép nguyên chuỗi SQL từ người dùng nên tránh lỗi injection kiểu nối SQL trực tiếp. Tuy nhiên, trong cú pháp **LIKE**, các ký tự **%** và **_** bên trong query là wildcard: nếu muốn tìm chúng theo nghĩa ký tự thường, phải escape đúng cú pháp hoặc chọn một chiến lược tìm kiếm khác. Cách so khớp chữ hoa và dấu cũng phụ thuộc SQLite/collation và yêu cầu sản phẩm.

Tầng repository chuyển entity thành model hiển thị:

~~~kotlin
data class Note(
    val id: Long,
    val title: String
)

class NoteRepository(
    private val noteDao: NoteDao
) {
    fun searchNotes(query: String): Flow<List<Note>> =
        noteDao.searchByTitle(query).map { entities ->
            entities.map { row ->
                Note(id = row.id, title = row.title)
            }
        }
}
~~~

Các import Room, **Flow** và toán tử **map** được thêm trong tệp Kotlin thực tế. **searchNotes(query)** không cần tự tạo **CoroutineScope** hay dùng **GlobalScope**. Nó trả Flow cho nơi sở hữu việc thu thập. ViewModel sẽ quyết định **khi nào chuyển query** và **khi nào dừng collection**.

### Cần tách truy vấn Room khỏi nghiệp vụ lưu trữ

- **Room** lưu dữ liệu cục bộ và theo dõi thay đổi bảng, nên một query có thể phát **nhiều danh sách** theo thời gian.
- **WorkManager** phục vụ đồng bộ được lên lịch theo điều kiện mạng; không nên tạo một Worker mới cho **mỗi ký tự người dùng nhập**.
- Việc query mới bằng flatMapLatest **không tự thay đổi dữ liệu trong Room**. Nó chỉ ngừng quan sát kết quả truy vấn cũ.
- Nếu repository cần đọc API mạng, cùng mô hình flatMapLatest vẫn áp dụng với Flow bao quanh lời gọi suspend hoặc Flow từ nguồn mạng.

## 6. ViewModel hoàn chỉnh: StateFlow tìm kiếm và UI state

Một ViewModel nên giữ **nội dung người dùng đang nhập** riêng với **trạng thái kết quả**. Điều này giúp Compose không hiển thị kết quả cũ dưới nhãn truy vấn mới.

Đầu tiên định nghĩa các trạng thái:

~~~kotlin
sealed interface SearchUiState {
    object EmptyQuery : SearchUiState

    data class Loading(
        val query: String
    ) : SearchUiState

    data class Results(
        val query: String,
        val notes: List<Note>
    ) : SearchUiState

    data class Failure(
        val query: String
    ) : SearchUiState
}
~~~

**Results** chứa cả **query** đã tạo ra nó và danh sách **notes**. Nếu người dùng vừa nhập query mới nhưng debounce chưa hoàn tất, UI có thể phát hiện **Results.query != văn bản mới được chuẩn hóa** và hiển thị trạng thái đang chờ, hoặc hiển thị dữ liệu cũ với nhãn rõ ràng tùy thiết kế sản phẩm.

Ví dụ ViewModel (sử dụng **lifecycle-viewmodel-ktx** và **kotlinx-coroutines-core**):

~~~kotlin
class NoteSearchViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query.asStateFlow()

    fun onQueryChanged(text: String) {
        _query.value = text
    }

    @OptIn(
        FlowPreview::class,
        ExperimentalCoroutinesApi::class
    )
    val searchUiState: StateFlow<SearchUiState> = _query
        .map { raw -> raw.trim() }
        .distinctUntilChanged()
        .debounce { normalized ->
            if (normalized.isEmpty()) 0L else 300L
        }
        .flatMapLatest { normalized ->
            if (normalized.isEmpty()) {
                flowOf<SearchUiState>(SearchUiState.EmptyQuery)
            } else {
                repository.searchNotes(normalized)
                    .map<List<Note>, SearchUiState> { notes ->
                        SearchUiState.Results(
                            query = normalized,
                            notes = notes
                        )
                    }
                    .onStart {
                        emit(SearchUiState.Loading(normalized))
                    }
                    .catch { cause ->
                        if (cause is CancellationException) {
                            throw cause
                        }
                        emit(SearchUiState.Failure(normalized))
                    }
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = SearchUiState.EmptyQuery
        )
}
~~~

Với dự án thực tế, thêm import các API từ **androidx.lifecycle.ViewModel**, **androidx.lifecycle.viewModelScope**, **kotlinx.coroutines.CancellationException**, các toán tử **Flow**, **MutableStateFlow**, **StateFlow**, **SharingStarted** và các lớp model.

**Giải thích từng tầng:**

1. **_query** là nguồn sự thật của ô nhập. **StateFlow** chỉ giữ giá trị mới nhất; gọi **onQueryChanged** không tự tạo coroutine mới.
2. **map/ distinctUntilChanged** chuẩn hóa chuỗi và bỏ các thay đổi tương đương liên tiếp.
3. **debounce** giảm số lần tạo query khi người dùng gõ nhanh; xóa rỗng được truyền ngay sau khi đi qua các toán tử phía trước.
4. **flatMapLatest** tạo **Flow** riêng cho mỗi từ khóa còn hiệu lực. Nếu query rỗng, không truy cập Room mà phát **EmptyQuery**.
5. Với query không rỗng, **map** chuyển danh sách ghi chú thành **Results(query, notes)**. **onStart** phát **Loading(query)** trước dữ liệu đầu tiên.
6. **catch** biến lỗi thông thường của Flow con thành **Failure(query)**; **CancellationException** được truyền tiếp để việc hủy công việc cũ vẫn có hiệu lực.
7. **stateIn(viewModelScope, WhileSubscribed(5_000L), ...)** tạo StateFlow cho Compose. Khi không còn subscriber, upstream sẽ ngừng sau thời gian chờ 5 giây; khi có subscriber mới, nó có thể được collect lại. Scope vẫn thuộc ViewModel và bị hủy khi ViewModel bị clear.

**Thận trọng với trạng thái ban đầu:** StateFlow có **initialValue = EmptyQuery** trước khi pipeline xử lý query đầu tiên. Nếu query được khôi phục khác rỗng, UI có thể nhìn thấy giá trị ban đầu trong thời gian ngắn; chọn trải nghiệm loading/restore phù hợp nếu điều này ảnh hưởng UX.

### Vì sao catch đặt bên trong flatMapLatest?

Trong ví dụ, **catch** gắn với Flow kết quả **tương ứng từng query**. Khi một nguồn lỗi, phát **Failure** cho query đó, nhưng **Flow từ khóa bên ngoài** vẫn có thể tiếp tục và nhận một truy vấn mới.

Nếu đặt **catch** ở cuối toàn bộ chuỗi và phát một Failure rồi hoàn tất, pipeline tìm kiếm có thể **ngừng lắng nghe các từ khóa về sau**. Mục tiêu ở đây là cho phép người dùng thử từ khóa khác mà không cần tạo lại ViewModel. Không dùng **catch { emit(emptyList()) }** một cách mù quáng vì sẽ làm lỗi mạng giống hệt “tìm không thấy gì”.

## 7. Hiển thị trong Jetpack Compose

Trong Compose, nên thu thập **StateFlow** theo vòng đời bằng **collectAsStateWithLifecycle()** từ **lifecycle-runtime-compose**, tránh mở một collection mới trong thân Composable mỗi lần recomposition.

~~~kotlin
@Composable
fun NoteSearchScreen(viewModel: NoteSearchViewModel) {
    val rawQuery by viewModel.query.collectAsStateWithLifecycle()
    val result by viewModel.searchUiState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = rawQuery,
            onValueChange = viewModel::onQueryChanged,
            label = { Text("Tìm ghi chú") },
            singleLine = true
        )

        val normalizedInput = rawQuery.trim()
        val stateToShow: SearchUiState =
            if (normalizedInput.isEmpty()) {
                SearchUiState.EmptyQuery
            } else {
                when (val current = result) {
                    is SearchUiState.Results ->
                        if (current.query != normalizedInput) {
                            SearchUiState.Loading(normalizedInput)
                        } else current

                    is SearchUiState.Loading ->
                        if (current.query != normalizedInput) {
                            SearchUiState.Loading(normalizedInput)
                        } else current

                    is SearchUiState.Failure ->
                        if (current.query != normalizedInput) {
                            SearchUiState.Loading(normalizedInput)
                        } else current

                    SearchUiState.EmptyQuery ->
                        SearchUiState.Loading(normalizedInput)
                }
            }

        when (stateToShow) {
            SearchUiState.EmptyQuery ->
                Text("Nhập từ khóa để tìm ghi chú")

            is SearchUiState.Loading ->
                CircularProgressIndicator()

            is SearchUiState.Results -> {
                if (stateToShow.notes.isEmpty()) {
                    Text("Không tìm thấy ghi chú")
                } else {
                    LazyColumn {
                        items(
                            items = stateToShow.notes,
                            key = { note -> note.id }
                        ) { note ->
                            Text(note.title)
                        }
                    }
                }
            }

            is SearchUiState.Failure ->
                Text("Không thể tải kết quả. Hãy thử lại.")
        }
    }
}
~~~

Ví dụ cần import các thành phần Compose **Column**, **OutlinedTextField**, **Text**, **CircularProgressIndicator**, **LazyColumn**, **items**, phép ủy quyền **getValue** và **collectAsStateWithLifecycle()**. Để tập trung vào Flow, các chuỗi giao diện còn đặt trực tiếp trong code; ứng dụng hỗ trợ đa ngôn ngữ nên đưa chúng vào **strings.xml** và dùng **stringResource()**. Màn hình thực tế cũng cần khoảng cách, theme, accessibility và xử lý bàn phím phù hợp.

**Vì sao cần stateToShow?** Khi debounce đang giữ một query mới, pipeline flatMapLatest chưa nhận query đó nên StateFlow có thể còn giữ **Results** của query trước. Đối chiếu **result.query** với **rawQuery.trim()** ngăn gắn nhãn query mới cho dữ liệu cũ. Đoạn ví dụ ưu tiên hiển thị loading trong thời gian chờ; một sản phẩm khác có thể chủ ý giữ kết quả cũ và hiển thị nhãn **Đang cập nhật**.

**Cần chú ý trạng thái rỗng:** Ví dụ xử lý **normalizedInput.isEmpty()** trước khi đọc trạng thái kết quả, nên khi người dùng xóa hết từ khóa, UI hiển thị **EmptyQuery** ngay cả khi StateFlow vẫn đang giữ dữ liệu của truy vấn cũ. Đây là quyết định UX ở Composable, không phải nghĩa vụ của flatMapLatest.

## 8. Dùng flatMapLatest với API mạng

Khi repository trả **Flow** bọc lời gọi suspend đến server, cùng toán tử vẫn dùng được:

~~~kotlin
class RemoteNoteRepository(
    private val api: NotesApi
) {
    fun searchNotes(query: String): Flow<List<Note>> = flow {
        val remote = api.search(query)
        emit(remote)
    }
}
~~~

Nếu **api.search(query)** là suspend function có hỗ trợ cancellation (ví dụ HTTP client được tích hợp đúng với Kotlin coroutines), khi flatMapLatest chuyển query, coroutine đang gọi API cũ được yêu cầu hủy. Tuy nhiên:

- Không thể bảo đảm server chưa nhận hoặc xử lý request cũ. Cancellation cục bộ không có nghĩa hủy thao tác server đã hoàn tất.
- Nếu SDK sử dụng blocking I/O và không đáp ứng interruption/cancellation, tác vụ thực tế có thể vẫn chạy tới khi trả kết quả hoặc timeout.
- Các giá trị đã được gửi đến downstream trước thời điểm chuyển query **không bị hoàn tác**.
- Nếu API trả một **hot Flow** tồn tại độc lập với collector, dừng collect không luôn dừng nhà sản xuất dữ liệu.

Đối với hành động có **tác dụng phụ**, ví dụ **đặt hàng** hoặc **gửi thanh toán**, không nên dùng flatMapLatest để mặc định hủy thao tác cũ khi người dùng nhập mới. Toán tử này thích hợp cho **truy vấn đọc, autocomplete, lọc danh sách, cập nhật chế độ xem** khi kết quả cũ có thể bỏ. Những yêu cầu ghi dữ liệu cần cơ chế xác nhận, idempotency và chính sách riêng.

## 9. So sánh các toán tử chuyển đổi Flow

Các toán tử có tên gần nhau nhưng ý nghĩa khác nhau:

| Toán tử | Khi nguồn phát giá trị mới | Tình huống phù hợp |
|---|---|---|
| **map** | Chuyển một giá trị thành một giá trị khác; không tạo inner Flow tự động | Chuẩn hóa query, đổi model |
| **mapLatest** | Hủy phép biến đổi suspend đang chạy cho giá trị cũ rồi xử lý giá trị mới | Transform tốn thời gian, không cần inner Flow nhiều giá trị |
| **flatMapLatest** | Hủy collection Flow con cũ, thu thập Flow con mới | Tìm kiếm/quan sát Room theo query |
| **flatMapConcat** | Đợi Flow con trước hoàn thành, rồi thu thập Flow con tiếp theo | Các tác vụ cần xử lý theo thứ tự |
| **flatMapMerge** | Có thể thu thập nhiều Flow con cùng lúc theo giới hạn concurrency | Các tác vụ độc lập mà vẫn cần tất cả kết quả |
| **collectLatest** | Hủy khối xử lý giá trị trước khi giá trị mới đến collector | Render/tác vụ cuối pipeline chỉ quan tâm giá trị mới |

### flatMapConcat: giữ từng truy vấn

~~~kotlin
val queries = flowOf("Kotlin", "Compose")

queries.flatMapConcat { keyword ->
    flow {
        delay(100L)
        emit(keyword)
    }
}.collect(::println)
~~~

Kết quả là **Kotlin**, rồi **Compose**, theo thứ tự. Đây thường **không** là mong muốn của autocomplete: người dùng đã chuyển sang query mới nhưng kết quả cũ vẫn phải chạy xong mới đến lượt query mới. Các API trong nhóm **flatMap** có thể yêu cầu annotation opt-in ở phiên bản thư viện đang dùng.

### flatMapMerge: cùng lúc nhiều Flow con

~~~kotlin
queries.flatMapMerge { keyword ->
    flow {
        delay(100L)
        emit(keyword)
    }
}.collect(::println)
~~~

Những Flow con có thể chạy đồng thời, kết quả xen kẽ tùy thời điểm. **flatMapMerge** phù hợp nếu cần kết quả từ cả hai nguồn, nhưng dễ gây **giao diện lẫn dữ liệu của nhiều query** nếu dùng trực tiếp cho ô tìm kiếm liên tục thay đổi.

### mapLatest: chỉ cần một kết quả biến đổi

~~~kotlin
val previewTitles = searchTerms.mapLatest { keyword ->
    loadPreviewTitle(keyword) // Suspend function trả một String.
}
~~~

Nếu mỗi query chỉ cần một kết quả **String** từ một suspend function, **mapLatest** có thể đủ. Khi repository trả **Flow<List<Note>>** và Flow đó còn phát khi bảng Room thay đổi, **flatMapLatest** phù hợp hơn vì cần chuyển sang **một nguồn phát nhiều lần**.

### collectLatest: chặn tác vụ cuối pipeline bị lặp

~~~kotlin
searchTerms.collectLatest { keyword ->
    val result = repository.searchOnce(keyword)
    renderResult(result)
}
~~~

**collectLatest** hủy body của lần collect trước nếu nguồn phát giá trị mới. Nó có tác dụng chuyển việc **xử lý kết quả tại collector**, nhưng không trả một Flow kết quả để các toán tử khác dễ kết hợp với **stateIn**. Đối với kiến trúc dữ liệu theo Flow, **flatMapLatest** thường thể hiện rõ ý định: **query → Flow kết quả**.

## 10. Cancellation, exception và thứ tự sự kiện

Khi flatMapLatest nhận query mới, coroutine đang thu thập inner Flow cũ bị hủy **theo cơ chế hợp tác**. Một suspend function trong Flow cũ thường ném **CancellationException** tại điểm suspend có hỗ trợ hủy. Việc hủy đúng không nên được chuyển thành trạng thái **Lỗi mạng** của người dùng.

Ví dụ lỗi:

~~~kotlin
fun searchBad(query: String): Flow<List<Note>> =
    flow {
        emit(api.search(query))
    }.catch { error ->
        emit(emptyList())  // Có thể che cả cancellation.
    }
~~~

Cách xử lý an toàn hơn:

~~~kotlin
fun search(query: String): Flow<SearchEvent> =
    flow<SearchEvent> {
        emit(SearchEvent.Results(api.search(query)))
    }.catch { error ->
        if (error is CancellationException) throw error
        emit(SearchEvent.Failure(error))
    }
~~~

Trong mã thực tế, **SearchEvent** là sealed interface/class do dự án khai báo. Nên giới hạn các exception có thể phục hồi (như IOException) nếu cần phân biệt lỗi mạng với lỗi lập trình; giữ lại CancellationException để truyền hủy. Với Kotlin **runCatching**, cũng cần thận trọng vì nó bắt **Throwable** và có thể biến cancellation thành một kiểu kết quả thông thường nếu không kiểm tra.

### “Latest wins” có giới hạn gì?

Có ít nhất bốn giới hạn cần phân biệt:

1. **Không hoàn tác dữ liệu đã phát.** Nếu inner Flow cũ đã phát danh sách lúc 100 ms và query mới chỉ đến lúc 150 ms, danh sách lúc 100 ms có thể đã được UI thấy.
2. **Không tự dừng được mã blocking không hợp tác.** Hãy dùng API suspend/cancellable, đặt timeout khi thích hợp, tránh **Thread.sleep()** trong Flow cần hủy nhanh.
3. **Không bảo đảm thứ tự giữa các hệ thống bên ngoài.** Server có thể xử lý request cũ sau khi client đã chuyển query.
4. **Không tự xóa trạng thái đã lưu trong StateFlow.** Khi đổi từ khóa, UI hoặc pipeline cần phát trạng thái Loading/Empty tương ứng.

Một số toán tử có **buffer nội bộ**. Khi cần phân tích thứ tự cực kỳ chính xác giữa thời điểm chuyển query và downstream emission, phải kiểm thử đúng pipeline thực tế, không suy luận rằng không có bộ đệm nào nằm giữa các giai đoạn. Nguyên tắc vẫn là inner Flow trước bị hủy khi giá trị nguồn mới đến toán tử.

## 11. Kết hợp với tìm kiếm Room đang tự cập nhật

Một ưu điểm của **Flow** từ Room là **không chỉ trả một danh sách một lần**. Khi người dùng sửa tiêu đề ghi chú hoặc đồng bộ từ WorkManager ghi dữ liệu mới vào Room, truy vấn hiện tại có thể phát lại danh sách mà không cần nhấn Tìm lần nữa.

Ví dụ:

- Query hiện tại là **"Room"**; DAO phát 4 ghi chú.
- Một tác vụ đồng bộ WorkManager cập nhật bảng **notes**.
- Room invalidation khiến Flow của query **"Room"** được thu thập và phát danh sách mới, ví dụ 5 ghi chú.
- Người dùng đổi thành **"Compose"**; sau bước debounce, **flatMapLatest** dừng thu thập Flow của **"Room"** và bắt đầu Flow của **"Compose"**.
- Sau khi chuyển, những lần ghi dữ liệu tiếp theo không còn khiến collector này tiếp tục nhận kết quả từ truy vấn **"Room"**.

Nên hiểu rằng Room có thể chạy lại truy vấn khi bảng liên quan thay đổi dù **danh sách kết quả thực tế không khác nhau**. Nếu cần giảm render hoặc thao tác tính toán dư thừa, cân nhắc **distinctUntilChanged()** trên **dòng danh sách kết quả** với kiểu dữ liệu có so sánh giá trị phù hợp. Đừng áp dụng bừa bãi vì chi phí so sánh danh sách lớn cũng cần tính đến.

### Trường hợp tìm kiếm không có query

Trong ví dụ ViewModel, **chuỗi rỗng** trả **EmptyQuery** và không gọi DAO. Một sản phẩm khác có thể muốn chuỗi rỗng tương ứng với **danh sách tất cả ghi chú**. Khi đó nhánh rỗng trả **repository.observeRecentNotes()** thay vì **flowOf(EmptyQuery)**. Quy tắc này là quyết định nghiệp vụ; cách dùng flatMapLatest vẫn giữ nguyên.

## 12. Kiểm thử bằng runTest: kết quả của query cũ không được phát

Kiểm thử trực tiếp toán tử không cần Android Emulator. Với **kotlinx-coroutines-test**, có thể sử dụng **runTest**, **delay** theo thời gian ảo và **toList()**.

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FlatMapLatestTest {

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun latestQueryReplacesSlowPreviousQuery() = runTest {
        val queries = flow {
            emit("K")
            delay(50L)
            emit("Ko")
        }

        val results = queries.flatMapLatest { keyword ->
            flow {
                delay(
                    if (keyword == "K") 500L else 100L
                )
                emit("result:" + keyword)
            }
        }.toList()

        assertEquals(listOf("result:Ko"), results)
    }
}
~~~

Với lịch thời gian:

- **K** bắt đầu ở thời điểm 0 ms và định phát sau 500 ms.
- **Ko** xuất hiện ở 50 ms, khiến inner Flow của **K** bị hủy.
- Inner Flow của **Ko** phát sau 100 ms kể từ lúc bắt đầu, tức khoảng 150 ms.
- Kết quả cuối chỉ có **result:Ko**.

**Điều test xác minh:** truy vấn đến sau làm thay thế truy vấn đang chờ và chỉ kết quả sau được phát, trong bối cảnh inner Flow có hỗ trợ cancellation. Đây không phải chứng minh rằng một HTTP client bất kỳ sẽ luôn hủy được TCP request thực tế.

### Test xác minh phần dọn dẹp của truy vấn bị hủy

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class SearchCancellationTest {

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun previousInnerFlowRunsFinallyOnCancellation() = runTest {
        val cancelledQueries = mutableListOf<String>()

        val queries = flow {
            emit("old")
            delay(20L)
            emit("new")
        }

        val actual = queries.flatMapLatest { keyword ->
            flow {
                try {
                    delay(if (keyword == "old") 1_000L else 50L)
                    emit(keyword)
                } finally {
                    if (keyword == "old") {
                        cancelledQueries += keyword
                    }
                }
            }
        }.toList()

        assertEquals(listOf("new"), actual)
        assertEquals(listOf("old"), cancelledQueries)
    }
}
~~~

**finally** chạy khi inner Flow **old** nhận cancellation. Bài test xác nhận cấu trúc hủy trong một ví dụ có delay; không khẳng định mọi thư viện blocking đều dừng đúng lúc.

### Kiểm thử debounce

Nếu ViewModel dùng **debounce(300)**, cần kiểm thử thêm rằng các ký tự được nhập sát nhau không tạo ba Flow con. Có thể dùng **runTest** với Flow nguồn phát **"K"**, **"Ko"**, **"Kot"** cách nhau dưới 300 ms rồi xác nhận chỉ từ khóa cuối được phát sau debounce. Kiểm tra thêm trường hợp **chuỗi rỗng** nếu thiết kế dùng biến thể debounce nhận thời gian bằng 0.

Với ViewModel thật, có thể thay **NoteRepository** bằng fake cung cấp Flow có delay, sử dụng test dispatcher phù hợp cho **viewModelScope** và kiểm tra **SearchUiState.Results.query** tương ứng với query mới nhất. Cần phân biệt **thời gian ảo của runTest** với delay thực khi phân tích; không dùng **Thread.sleep()** để điều khiển test.

## 13. Lỗi phổ biến khi chuyển truy vấn

| Vấn đề | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Kết quả query cũ hiện sau query mới | Mỗi lần nhập tạo **launch** riêng; không hủy yêu cầu cũ | Dùng pipeline query Flow + **flatMapLatest** hoặc quản lý Job có chủ đích |
| Tạo quá nhiều request khi gõ nhanh | Không có debounce | Debounce đầu vào nếu UX cho phép |
| Query có dấu cách cuối khiến gọi lại DAO | So sánh chuỗi trước chuẩn hóa | **map { trim() }** rồi **distinctUntilChanged()** |
| Xóa từ khóa vẫn hiện kết quả trước | Debounce chậm hoặc StateFlow còn giữ state cũ | Xử lý query rỗng ngay trên UI/pipeline; kiểm tra query của kết quả |
| Sau một lỗi API, ô tìm kiếm không chạy nữa | **catch** đặt cuối toàn pipeline và luồng kết thúc | Bắt lỗi trong **inner Flow** của mỗi truy vấn |
| Hủy truy vấn làm hiện thông báo lỗi | Bắt **CancellationException** như lỗi nghiệp vụ | Ném lại cancellation |
| Room query không phát lại khi DB thay đổi | Repository biến Flow thành dữ liệu một lần | Giữ Flow từ DAO nếu cần quan sát liên tục |
| API cũ vẫn xử lý ở server | Cancellation chỉ có hiệu lực phía client hoặc SDK không hợp tác | Chấp nhận giới hạn, dùng timeout/cancel API và kiểm soát idempotency khi cần |
| Hai màn hình collect làm lặp nguồn tốn kém | Mỗi collector chạy Cold Flow riêng | Dùng **stateIn/shareIn** ở scope và chính sách chia sẻ phù hợp |
| Dùng WorkManager cho mỗi lần nhập ký tự | Nhầm tác vụ UI tức thời với công việc nền bền vững | Dùng Flow/ViewModel; WorkManager cho đồng bộ có điều kiện |

**Lưu ý thêm:** **distinctUntilChanged()** chỉ loại các giá trị liên tiếp bằng nhau; nó không phải cơ chế làm mới cùng một query theo nút **Refresh**. Nếu sản phẩm cần tải lại dù từ khóa không đổi, hãy định nghĩa một luồng **refresh trigger** riêng hoặc phiên truy vấn, rồi kết hợp có kiểm soát với query.

## 14. Bài thực hành: tìm ghi chú ngoại tuyến trong Compose

**Bối cảnh:** Một ứng dụng ghi chú Android dùng **Room** lưu các bản ghi. ViewModel có **MutableStateFlow<String>** cho từ khóa, màn hình Compose hiển thị ô nhập và danh sách kết quả. **WorkManager** có thể cập nhật Room khi có mạng.

Giả định dữ liệu ban đầu:

| ID | Tiêu đề |
|---|---|
| 1 | Kotlin cơ bản |
| 2 | Kotlin Flow |
| 3 | Jetpack Compose |
| 4 | Room Database |

**Yêu cầu thực hành:**

1. Tạo DAO trả về **Flow<List<NoteEntity>>** theo từ khóa, sắp xếp theo ID hoặc thời gian cập nhật nhất quán.
2. ViewModel chuẩn hóa từ khóa bằng trim, bỏ các giá trị tương đương liên tiếp, dùng **debounce 300 ms** với từ khóa không rỗng và **flatMapLatest** để chuyển collection DAO.
3. Với từ khóa rỗng, phát **EmptyQuery** (không thực hiện DAO); với từ khóa không rỗng, lần lượt có thể phát **Loading(query)**, **Results(query, rows)** hoặc **Failure(query)**.
4. Màn hình Compose hiển thị từ khóa đang nhập và chỉ gắn một danh sách kết quả với chính query đã tạo danh sách đó.
5. Mô phỏng người dùng nhập **"K"** rồi **"Ko"** rồi **"Kotlin"** với mỗi lần nhập cách nhau dưới 300 ms; sau khi người dùng dừng nhập, truy vấn cuối được đưa đến Room.
6. Sau đó, WorkManager cập nhật thêm ghi chú ID 5 với tiêu đề **"Kotlin Coroutines"**; nếu query hiện tại là **"Kotlin"**, kiểm tra Flow Room có thể phát lại danh sách tương ứng.

### Tự đối chiếu kết quả

Giả sử SQLite LIKE được dùng đúng như DAO trong mục 5, không có wildcard đặc biệt trong từ khóa, và tất cả thao tác đã hoàn tất:

| Trạng thái | Query được xử lý | Tập ID kỳ vọng (không hàm ý thứ tự) |
|---|---|---|
| Người dùng chưa nhập | **""** | EmptyQuery; không yêu cầu danh sách |
| Nhập nhanh **K → Ko → Kotlin** | **Kotlin** sau debounce | ID **1, 2** |
| Dữ liệu mới được thêm vào Room | **Kotlin** giữ nguyên | ID **1, 2, 5** |
| Đổi thành **Room** | **Room** sau debounce | ID **4** |
| Xóa toàn bộ từ khóa | **""** ngay theo cấu hình debounce rỗng | EmptyQuery |

Các ca trong bảng là những trạng thái hoặc thời điểm độc lập của ứng dụng; không cộng dồn kết quả giữa các từ khóa khác nhau. Với ứng dụng thực, cần kiểm tra **ORDER BY** để xác nhận thứ tự trả về chứ không chỉ tập ID.

**Câu hỏi tự suy luận:**

1. Nếu người dùng gõ **"Ro"** rồi ngay sau đó **"Room"**, vì sao kết quả **"Ro"** có thể không bao giờ được phát?
2. Nếu debounce mất 300 ms nhưng Room phát kết quả query cũ trong khoảng chờ, flatMapLatest đã làm sai chưa? UI nên biểu diễn dữ liệu cũ như thế nào?
3. Nếu một lần tải API thất bại nhưng người dùng tiếp tục gõ query mới, đặt **catch** ở đâu để pipeline còn hoạt động?
4. Khi người dùng rời màn hình, **WhileSubscribed(5_000)** và **viewModelScope** ảnh hưởng việc collect upstream như thế nào?
5. Vì sao một lệnh **POST** tạo giao dịch không nên được xem là tác vụ có thể tự do hủy chỉ bằng flatMapLatest?

### Đáp án gợi ý

1. Vì query mới đến trước khi **debounce** phát **"Ro"**, hoặc vì Flow con **"Ro"** bị hủy khi **"Room"** được phát đến **flatMapLatest**.
2. Không. FlatMapLatest chỉ chuyển khi query mới **đến toán tử**; UI có thể hiển thị Loading cho input hiện tại hoặc giữ danh sách cũ với nhãn rõ ràng.
3. Bên trong Flow con của từng query trong **flatMapLatest**, đồng thời ném lại **CancellationException**.
4. Không còn collector thì **WhileSubscribed** chờ 5 giây trước khi dừng upstream; khi ViewModel bị clear, **viewModelScope** hủy công việc thuộc nó. Hai cơ chế liên quan nhưng khác nhau.
5. Vì client cancellation không hoàn tác thao tác đã thực hiện ở máy chủ; tác vụ ghi cần xác nhận và bảo đảm nghiệp vụ riêng.

## 15. Checklist trước khi tích hợp

- [ ] Query nằm trong một nguồn trạng thái rõ ràng như **MutableStateFlow**.
- [ ] Đã xác định chính sách trim, case và input rỗng; không chuẩn hóa ngoài yêu cầu nghiệp vụ.
- [ ] **debounce** có mức trễ phù hợp, và UX chấp nhận thời gian đợi đó.
- [ ] **distinctUntilChanged** áp dụng lên giá trị query đã được chuẩn hóa.
- [ ] **flatMapLatest** nhận Flow con của query hiện tại và dừng thu thập Flow cũ khi query mới đến.
- [ ] Xử lý lỗi ở inner Flow, không để một lỗi thông thường làm dừng toàn bộ luồng tìm kiếm.
- [ ] **CancellationException** được truyền tiếp, không bị đổi thành kết quả rỗng.
- [ ] UiState ghi rõ query mà kết quả thuộc về; UI không gắn kết quả cũ với từ khóa mới.
- [ ] **stateIn** dùng scope và sharing policy phù hợp với vòng đời ViewModel.
- [ ] Compose thu thập StateFlow theo vòng đời bằng **collectAsStateWithLifecycle()**.
- [ ] Với Flow từ Room, hiểu rằng query có thể phát lại khi dữ liệu thay đổi.
- [ ] Đã thử trường hợp nhập nhanh, xóa query, đổi query khi tải chậm, lỗi, rời màn hình và đồng bộ làm thay đổi Room.

## 16. Ghi nhớ

**flatMapLatest** là công cụ để diễn đạt ý định **“khi có truy vấn mới, chuyển sang theo dõi kết quả của truy vấn đó và ngừng theo dõi truy vấn trước”**. Nó đặc biệt phù hợp với tìm kiếm trong Android khi người dùng nhập liên tục và repository trả **Flow** từ Room hoặc API.

Khi ghép với **map/trim**, **distinctUntilChanged**, **debounce**, **catch** và **stateIn**, ViewModel có thể cung cấp một **StateFlow<SearchUiState>** rõ ràng cho Jetpack Compose. Cần nhớ hai giới hạn: query mới chỉ làm inner Flow cũ bị hủy **khi đã đến flatMapLatest**; và cancellation **không thu hồi giá trị đã phát hay tự hoàn tác thao tác ở máy chủ**. Việc xử lý trạng thái UI, vòng đời và chính sách hủy ở repository vẫn quan trọng như việc chọn đúng toán tử.

### Tài liệu tham khảo

- [Kotlin Coroutines — Asynchronous Flow](https://kotlinlang.org/docs/flow.html)
- [kotlinx.coroutines.flow.flatMapLatest API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/flat-map-latest.html)
- [Android Developers — Kotlin flows on Android](https://developer.android.com/kotlin/flow)
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow)
- [Android Developers — Lifecycle-aware collection with repeatOnLifecycle](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Room with Kotlin Flow](https://developer.android.com/training/data-storage/room/async-queries)
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test)

