# Đưa state lên chủ sở hữu phù hợp để composable có thể dùng lại

## Mục tiêu học tập

Trong ứng dụng **Android phát triển bằng Kotlin và Jetpack Compose**, trạng thái (state) quyết định điều gì đang hiển thị và cách giao diện phản hồi khi người dùng thao tác. Một ô tìm kiếm giữ chuỗi đang nhập, một checkbox giữ trạng thái chọn, màn hình ghi chú hiển thị danh sách từ Room và một nút đồng bộ phản ánh công việc WorkManager. Nếu mỗi composable tự giữ mọi giá trị cần thiết, các thành phần khó phối hợp, khó kiểm thử và khó tái sử dụng ở màn hình khác.

**State hoisting** là kỹ thuật **đưa trạng thái lên chủ sở hữu thích hợp** rồi truyền **giá trị** và **callback sự kiện** xuống composable cần hiển thị hoặc chỉnh sửa giá trị đó. Chủ sở hữu có thể là một composable cha gần nhất, một state holder của giao diện hoặc ViewModel; không phải mọi state đều cần đưa vào ViewModel.

Bài học thuộc chương **Trạng thái Compose** tập trung vào việc quyết định **state nằm ở đâu** để composable dùng lại được. Sau bài học, bạn có thể:

- Giải thích **state**, **state hoisting**, **stateful/stateless composable** và **unidirectional data flow (UDF)**.
- Chọn chủ sở hữu phù hợp theo **nơi state được đọc**, **nơi state được sửa**, **vòng đời** và **mức độ cần lưu lại**.
- Chuyển một composable tự giữ state thành API nhận **value** và **onValueChange**.
- Nâng state lên **composable cha chung gần nhất** khi nhiều thành phần cần đồng bộ.
- Phân biệt **remember**, **rememberSaveable**, **ViewModel/StateFlow**, **SavedStateHandle** và dữ liệu bền vững trong Room.
- Kết nối giao diện Compose với trạng thái màn hình, Flow từ Room và tác vụ đồng bộ qua WorkManager.
- Kiểm thử composable độc lập nhờ truyền trạng thái và callback từ bên ngoài.

## 1. State là gì và vì sao quyền sở hữu quan trọng?

Một composable là hàm mô tả UI dựa trên tham số và trạng thái mà nó đọc. Khi trạng thái mà Compose quan sát thay đổi, Compose có thể lên lịch **recomposition** cho những vùng đọc trạng thái đó. Recomposition là việc chạy lại phần logic mô tả UI để cập nhật giao diện, không đồng nghĩa vẽ lại toàn bộ cây giao diện từ đầu.

Ví dụ ô nhập liệu:

~~~kotlin
@Composable
fun SearchInput() {
    var keyword by remember { mutableStateOf("") }

    OutlinedTextField(
        value = keyword,
        onValueChange = { keyword = it },
        label = { Text("Tìm ghi chú") }
    )
}
~~~

Biến **keyword** là state vì giá trị mới ảnh hưởng đến nội dung ô nhập. **remember** giữ đối tượng MutableState giữa các lần recomposition của cùng vị trí composable; khi composable rời composition và không có cơ chế giữ khác, state đó có thể mất.

Đoạn code trên **hợp lý khi ô nhập chỉ phục vụ chính nó**. Nhưng nếu màn hình cần gửi keyword vào repository để lọc danh sách từ Room, hiển thị từ khóa ở thanh tiêu đề hoặc mở lại màn hình từ vị trí khác, composable cha không biết trạng thái đang nằm bên trong SearchInput. Khi đó, state cần có một chủ sở hữu cao hơn.

**Câu hỏi cốt lõi:** Ai cần **đọc** keyword, ai có quyền **thay đổi** keyword và keyword phải sống **bao lâu**?

## 2. Nguyên tắc state hoisting và luồng dữ liệu một chiều

Một thành phần có thể nhận state và phát sự kiện mà không sở hữu state:

~~~kotlin
@Composable
fun SearchInput(
    keyword: String,
    onKeywordChange: (String) -> Unit
) {
    OutlinedTextField(
        value = keyword,
        onValueChange = onKeywordChange,
        label = { Text("Tìm ghi chú") }
    )
}
~~~

Trong ví dụ này:

- **keyword** là giá trị đi **từ chủ sở hữu xuống UI**.
- **onKeywordChange** là sự kiện đi **từ UI lên chủ sở hữu**.
- SearchInput **không quyết định** lưu keyword ở đâu, có ghi vào database hay không, và có cần gọi API không.
- Cùng SearchInput có thể hiển thị ở nhiều màn hình và nhận state khác nhau.

Sơ đồ luồng dữ liệu một chiều:

~~~mermaid
flowchart TD
    OWNER["Chủ sở hữu state<br/>Composable cha / ViewModel"]
    CHILD["SearchInput<br/>hiển thị giá trị"]
    OWNER -- "keyword: String" --> CHILD
    CHILD -- "onKeywordChange(newValue)" --> OWNER
    OWNER -- "state mới → recomposition" --> CHILD
~~~

Kỹ thuật này thường được tóm bằng **value + event**. Tên tham số không bắt buộc phải là onValueChange, nhưng nên rõ nghĩa và nhất quán, ví dụ **selectedTab/onTabSelected** hoặc **checked/onCheckedChange**.

### Vì sao cần một nguồn sự thật duy nhất?

Nếu composable con tự giữ một biến **keyword**, còn ViewModel giữ một biến **keyword** khác, có thể xuất hiện hai giá trị không đồng bộ. Người dùng gõ **"Room"** nhưng kết quả tìm kiếm vẫn dựa trên **"Kotlin"** nếu chỉ một trong hai biến được cập nhật. Với **single source of truth (SSOT)**, một chủ sở hữu chịu trách nhiệm cho giá trị hiện hành và các composable khác chỉ nhận giá trị hoặc phát yêu cầu đổi nó.

SSOT **không có nghĩa** mọi dữ liệu đều chỉ tồn tại ở một biến duy nhất. Ví dụ Room lưu danh sách ghi chú bền vững, còn ViewModel tạo **UiState** để trình bày. Điều cần tránh là **hai chủ sở hữu độc lập cùng tự coi mình là nơi quyết định cuối cùng** cho một giá trị.

## 3. Tách thành composable stateful và stateless

Một cách tổ chức thường thấy là có **một composable stateless dùng lại** và **một wrapper stateful dành cho tình huống đơn giản**.

### Thành phần stateless

~~~kotlin
@Composable
fun FavoriteFilter(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(modifier = modifier) {
        Text(
            text = "Chỉ hiện yêu thích",
            modifier = Modifier.weight(1f)
        )
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange
        )
    }
}
~~~

**FavoriteFilter** không tự tạo **remember { mutableStateOf(false) }**. Chủ sở hữu có thể đổi **checked** sau một thao tác trên UI, sau khi đọc cài đặt từ DataStore hoặc sau khi khôi phục trạng thái.

### Wrapper stateful cho demo hoặc Preview

~~~kotlin
@Composable
fun StatefulFavoriteFilter() {
    var onlyFavorites by rememberSaveable {
        mutableStateOf(false)
    }

    FavoriteFilter(
        checked = onlyFavorites,
        onCheckedChange = { onlyFavorites = it }
    )
}
~~~

Wrapper **StatefulFavoriteFilter** tiện dùng thử, Preview và những màn hình nhỏ không cần chia sẻ state. Nó giữ state tại vị trí composable của wrapper, còn **FavoriteFilter** có thể được tái sử dụng trong bất kỳ màn hình nào có sẵn giá trị Boolean và callback.

| Thành phần | Sở hữu trạng thái? | Phù hợp khi nào? |
|---|---|---|
| **FavoriteFilter(checked, onCheckedChange)** | Không | Dùng chung nhiều màn hình, tích hợp ViewModel hoặc test độc lập |
| **StatefulFavoriteFilter()** | Có, trong composition | Demo, Preview, hoặc UI đơn giản chỉ cần state tại chỗ |
| **NotesScreen(viewModel)** | Đọc state của ViewModel và chuyển xuống | Tích hợp nghiệp vụ, điều phối nhiều thành phần và luồng dữ liệu |
| **ViewModel** | Có thể là chủ sở hữu state màn hình | State cần sống qua thay đổi cấu hình, phối hợp repository và nhiều composable |

**Lợi ích chính của stateless composable:** ở Preview, bạn truyền **checked = true** để xem trạng thái chọn; ở test, bạn truyền callback giả để ghi nhận thao tác; ở ứng dụng thật, bạn nối callback với ViewModel. Không cần sửa FavoriteFilter theo từng hoàn cảnh.

## 4. Đưa state lên tổ tiên chung gần nhất

Quy tắc quyết định quan trọng nhất: **state nên được hoist tới chủ sở hữu chung thấp nhất có thể quản lý mọi nơi cần đọc và mọi thao tác làm thay đổi state**.

Giả sử màn hình có hai thành phần:

- **SearchInput** cho phép nhập từ khóa.
- **SearchSummary** hiển thị từ khóa hiện hành.

Nếu **SearchInput** tự giữ state, SearchSummary không thể biết từ khóa. Ta đưa keyword lên **SearchSection** là cha chung:

~~~kotlin
@Composable
fun SearchSummary(keyword: String) {
    Text(
        text = if (keyword.isBlank()) {
            "Chưa nhập từ khóa"
        } else {
            "Đang tìm: " + keyword
        }
    )
}

@Composable
fun SearchSection() {
    var keyword by rememberSaveable { mutableStateOf("") }

    Column {
        SearchInput(
            keyword = keyword,
            onKeywordChange = { keyword = it }
        )
        SearchSummary(keyword = keyword)
    }
}
~~~

Khi người dùng nhập **"Compose"**, SearchInput phát **onKeywordChange("Compose")**; SearchSection cập nhật state; Compose có thể chạy lại các composable cần thiết; SearchSummary hiển thị **"Đang tìm: Compose"**.

~~~mermaid
flowchart TD
    P["SearchSection<br/>keyword state"]
    P --> A["SearchInput<br/>đọc và phát sự kiện"]
    P --> B["SearchSummary<br/>chỉ đọc"]
    A -- "onKeywordChange" --> P
~~~

### Không cần đưa state lên quá cao

Nếu một nút chỉ quản lý việc hiện tooltip trong thời gian ngắn và không ai khác cần biết, state có thể ở ngay nút. Đưa tooltip visibility lên ViewModel thường chỉ làm API phức tạp hơn và buộc ViewModel hiểu một chi tiết trình bày không cần thiết.

Ngược lại, nếu từ khóa tìm kiếm quyết định nội dung danh sách, kết quả rỗng, thanh tiêu đề và các request tới Room/API, trạng thái đó có thể thuộc **chủ sở hữu màn hình** hoặc **ViewModel**. Chủ sở hữu cần bao phủ những chức năng sử dụng cùng một dữ liệu, không chỉ nơi đầu tiên tạo ra state.

### Bảng chọn chủ sở hữu

| State | Ai cần đọc hoặc sửa? | Chủ sở hữu gợi ý | Cách lưu |
|---|---|---|---|
| Tooltip đang hiện | Một icon hoặc thành phần nhỏ | Composable chứa icon | **remember** |
| Tab đang chọn, chỉ dùng trong một nhóm tab | Tab bar và nội dung cùng một cụm UI | Composable cha chung | **rememberSaveable** nếu muốn khôi phục |
| Từ khóa lọc chỉ có trong một màn hình đơn giản | Ô nhập và danh sách cùng cha | Composable cha của cả hai | **rememberSaveable** |
| Từ khóa tìm kiếm cần phối hợp API, loading/error và nhiều thành phần | Toàn màn hình, repository | **ViewModel** hoặc state holder màn hình | **StateFlow**; **SavedStateHandle** nếu cần khôi phục |
| Danh sách ghi chú đã lưu | Nhiều màn hình, đồng bộ nền và ứng dụng sau khi mở lại | **Repository/Room** là nguồn dữ liệu bền vững; ViewModel chuyển thành UiState | **Room Flow**, **StateFlow** để hiển thị |
| Trạng thái một job đồng bộ dài hạn | WorkManager, repository và màn hình trạng thái | **WorkManager/repository**; ViewModel quan sát | **WorkInfo Flow** hoặc mô hình trạng thái liên quan |
| Mở/đóng một popup tạm thời trong một composable | Chỉ popup và nút kích hoạt | Composable hoặc state holder gần đó | **remember** |

Bảng là gợi ý. Một tab được dùng trong điều hướng nhiều màn hình có thể cần chủ sở hữu cấp navigation; một biến UI cục bộ đôi khi cần phục hồi sau cấu hình. Hãy quyết định bằng **phạm vi chia sẻ và vòng đời** thay vì đặt mọi state vào cùng một lớp.

## 5. remember, rememberSaveable, ViewModel và dữ liệu bền vững

Các cơ chế thường bị nhầm vì đều giúp “giữ state”, nhưng phạm vi bảo vệ rất khác nhau.

| Cơ chế | Sống qua recomposition? | Sống qua thay đổi cấu hình? | Có bảo đảm sau process death? |
|---|---|---|---|
| Biến cục bộ thường bên trong Composable | Không giữ giá trị giữa các lần chạy lại | Không | Không |
| **remember { mutableStateOf(...) }** | Có, khi vị trí trong composition còn tồn tại | Thường không | Không |
| **rememberSaveable { mutableStateOf(...) }** | Có | Có thể được khôi phục qua cơ chế Saved Instance State khi điều kiện phù hợp | Có thể khôi phục nếu trạng thái đã được lưu; không phải lưu trữ bền vững |
| **ViewModel** | Có trong vòng đời ViewModel | Thường có | Bản thân ViewModel không sống sót sau process death |
| **SavedStateHandle** trong ViewModel | Có khi ViewModel còn sống | Hỗ trợ khôi phục trạng thái nhỏ | Có thể phục hồi từ saved state khi hệ thống đã lưu thành công |
| **Room/DataStore** | Có | Có | Có, vì dữ liệu được lưu bền vững; vẫn cần xét thao tác xóa, sao lưu và lỗi lưu trữ |

### remember

~~~kotlin
@Composable
fun ExpandableHint() {
    var expanded by remember { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(if (expanded) "Ẩn gợi ý" else "Hiện gợi ý")
    }
    if (expanded) {
        Text("Nhấn vào tên ghi chú để xem chi tiết.")
    }
}
~~~

**expanded** chỉ quyết định cách trình bày tại chỗ. Dùng **remember** là hợp lý nếu việc mất trạng thái mở/đóng khi tái tạo màn hình không ảnh hưởng trải nghiệm.

### rememberSaveable

~~~kotlin
@Composable
fun DraftTitleInput() {
    var title by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = title,
        onValueChange = { title = it },
        label = { Text("Tiêu đề bản nháp") }
    )
}
~~~

**rememberSaveable** phù hợp với trạng thái nhỏ có thể đưa vào cơ chế lưu trạng thái của Android như chuỗi, Boolean hoặc giá trị được hỗ trợ bởi **Saver** thích hợp. Nó không thay thế Room cho một bản nháp dài, ảnh bitmap, tài liệu đính kèm hoặc đối tượng lớn; trạng thái saved instance thường đi qua **Bundle** và có giới hạn kích thước. Một trạng thái tạm có thể không được khôi phục nếu hệ thống chưa kịp lưu, nếu người dùng chủ động kết thúc ứng dụng theo cách đặc biệt hoặc nếu màn hình không còn trong vùng lưu trạng thái.

### ViewModel

**ViewModel** thích hợp khi state thuộc logic màn hình, có nhiều composable phụ thuộc, cần gọi repository hoặc cần sống qua configuration change. ViewModel **không có nhiệm vụ giữ tất cả chi tiết giao diện**, chẳng hạn hover, animation frame hoặc trạng thái mở một icon tooltip.

Nếu ViewModel có UI state quan trọng cần phục hồi sau process death, hãy dùng **SavedStateHandle** cho dữ liệu đầu vào nhỏ (ví dụ query hoặc ID ghi chú), rồi **tải lại** bản ghi từ Room. Không đẩy toàn bộ danh sách Room vào SavedStateHandle.

### Nguyên tắc lưu lại state

Hãy phân biệt hai câu hỏi:

1. **Ai sở hữu state tại thời điểm chạy?** Composable cha, ViewModel hoặc repository?
2. **Dữ liệu nào cần khôi phục sau khi Android tạo lại màn hình/tiến trình?** Thông tin nhập tạm qua saved state, hay dữ liệu nghiệp vụ qua Room/DataStore?

**Hoisting** trả lời chủ yếu câu hỏi thứ nhất; **persistence/restoration** trả lời câu hỏi thứ hai. Một ViewModel có thể sở hữu query, nhưng vẫn phải sử dụng SavedStateHandle nếu sản phẩm yêu cầu khôi phục query sau khi tiến trình bị hệ thống kết thúc và có saved state phù hợp.

## 6. API của composable dễ tái sử dụng

Một composable stateless thường nên nhận:

- **State tối thiểu nó cần đọc**, chẳng hạn **query: String** và **onlyFavorites: Boolean**.
- **Sự kiện có ý nghĩa**, như **onQueryChange(String)** và **onOnlyFavoritesChange(Boolean)**.
- **modifier: Modifier = Modifier** để cha điều chỉnh bố cục và giao diện bên ngoài.
- **Slot composable** nếu thiết kế cần thay một phần nội dung linh hoạt, không phải lúc nào cũng cần.

Ví dụ một thành phần vừa tìm kiếm vừa lọc:

~~~kotlin
@Composable
fun NoteFilters(
    query: String,
    onlyFavorites: Boolean,
    onQueryChange: (String) -> Unit,
    onOnlyFavoritesChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChange,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )
        Row(
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                text = "Chỉ hiện yêu thích",
                modifier = Modifier.weight(1f)
            )
            Switch(
                checked = onlyFavorites,
                onCheckedChange = onOnlyFavoritesChange
            )
        }
    }
}
~~~

**NoteFilters** không import ViewModel, không thu thập Flow và không tạo request Room. Thành phần này chỉ hiển thị giá trị do cha cung cấp. Vì vậy có thể dùng nó ở màn hình danh sách, bảng tìm kiếm nổi, Preview hoặc bài test.

### Không chuyển cả ViewModel vào một thành phần dùng lại

Ví dụ API khó tái sử dụng:

~~~kotlin
@Composable
fun NoteFiltersBad(viewModel: NotesViewModel) {
    // Composable biết và phụ thuộc trực tiếp vào ViewModel cụ thể.
}
~~~

Nếu NoteFilters yêu cầu một ViewModel cụ thể, rất khó dùng ở một màn hình khác không có ViewModel đó hoặc trong Preview. Hãy đặt **ViewModel ở tầng route/screen**, thu thập state rồi truyền **value + event** cho các UI component bên dưới.

### Khi nào truyền một UiState object?

Nếu một màn hình cần hàng chục giá trị liên quan, có thể truyền một **immutable UI model** như **NotesUiState** để tránh danh sách tham số quá dài. Nhưng một component nhỏ chỉ cần **query** và **checked** thì không cần cả đối tượng chứa trạng thái mạng, điều hướng, danh sách ghi chú và quyền truy cập. API tối thiểu thường dễ dùng lại và dễ kiểm thử hơn.

### Sự kiện theo mục đích hoặc theo giá trị?

- **onQueryChange(String)** phù hợp khi con biết giá trị mới.
- **onFavoriteClick(noteId)** phù hợp khi con phát một hành động nghiệp vụ và chủ sở hữu quyết định cách cập nhật.
- **onSaveClick()** thường phù hợp hơn callback truyền cả ViewModel hay repository xuống button.

Đừng đặt logic gọi API trực tiếp trong **onValueChange** của một component dùng chung. Composable chỉ nên báo sự kiện; chủ sở hữu chọn có debounce, có lưu hay có đồng bộ hay không.

## 7. Ví dụ hoàn chỉnh: state được hoist trong cùng một màn hình

Giả sử ta có dữ liệu danh sách ghi chú mẫu và muốn lọc bằng **NoteFilters**. Trước tiên định nghĩa dữ liệu:

~~~kotlin
data class Note(
    val id: Long,
    val title: String,
    val isFavorite: Boolean
)
~~~

Một màn hình đơn giản có thể sở hữu cả từ khóa và lựa chọn yêu thích bằng **rememberSaveable**:

~~~kotlin
@Composable
fun NotesDemoScreen(
    notes: List<Note>,
    modifier: Modifier = Modifier
) {
    var query by rememberSaveable { mutableStateOf("") }
    var onlyFavorites by rememberSaveable { mutableStateOf(false) }

    val visibleNotes = notes.filter { note ->
        val matchesText = note.title.contains(
            other = query.trim(),
            ignoreCase = true
        )
        matchesText && (!onlyFavorites || note.isFavorite)
    }

    Column(modifier = modifier) {
        NoteFilters(
            query = query,
            onlyFavorites = onlyFavorites,
            onQueryChange = { query = it },
            onOnlyFavoritesChange = { onlyFavorites = it }
        )

        LazyColumn {
            items(
                items = visibleNotes,
                key = { note -> note.id }
            ) { note ->
                Text(text = note.title)
            }
        }
    }
}
~~~

**Giả định:** file chứa các import Compose cho **rememberSaveable**, **mutableStateOf**, **getValue/setValue**, các thành phần layout, LazyColumn và **items**. Với danh sách nhỏ, phép lọc cục bộ trong ví dụ đủ rõ ràng. Với dữ liệu lớn, việc lọc/sắp xếp có thể cần chuyển sang repository/Room hoặc tính toán ở tầng phù hợp để tránh thao tác tốn CPU trên Main.

Ở đây cả **NoteFilters** và **LazyColumn** đều phụ thuộc state lọc, nên **NotesDemoScreen** là chủ sở hữu chung hợp lý. Thành phần NoteFilters không cần biết danh sách ghi chú hay cách Room lưu dữ liệu.

**Không nhất thiết thêm remember cho visibleNotes**: phép tính rất nhỏ và phụ thuộc vào ba đầu vào đã rõ. Chỉ tối ưu bằng **remember** hoặc **derivedStateOf** khi có lý do về chi phí và hành vi recomposition, không mặc định bọc mọi giá trị dẫn xuất.

### Dòng sự kiện của ví dụ

~~~mermaid
flowchart TD
    U["Người dùng nhập hoặc gạt Switch"] --> F["NoteFilters<br/>phát callback"]
    F --> S["NotesDemoScreen<br/>query / onlyFavorites"]
    S --> FILTER["Tính visibleNotes"]
    S -- "giá trị mới" --> F
    FILTER --> LIST["LazyColumn<br/>hiển thị danh sách"]
~~~

Một lượt thao tác đơn giản:

1. Người dùng gõ **"Room"**.
2. **onQueryChange("Room")** được gọi từ NoteFilters.
3. NotesDemoScreen cập nhật **query** và Compose tính lại các phần cần hiển thị.
4. visibleNotes chỉ gồm ghi chú có tiêu đề phù hợp với "Room".
5. Người dùng gạt **onlyFavorites = true**; danh sách được lọc thêm một điều kiện mà ô nhập không cần biết.

## 8. Khi state cần ViewModel và Room

Trong ứng dụng thật, danh sách ghi chú không phải một hằng số truyền từ Preview. **Room** giữ dữ liệu bền vững, repository cung cấp **Flow**, còn **ViewModel** giữ trạng thái điều khiển màn hình và phơi bày một **StateFlow<UiState>**.

### Mô hình dữ liệu và nguồn từ repository

Giả sử repository có giao diện:

~~~kotlin
interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>
}
~~~

Triển khai thực tế có thể lấy dữ liệu từ DAO Room trả **Flow**. Đặc tính quan trọng là Flow có thể phát lại khi dữ liệu thay đổi, ví dụ sau khi WorkManager đồng bộ ghi dữ liệu mới vào bảng.

### ViewModel sở hữu trạng thái của màn hình

~~~kotlin
data class NotesUiState(
    val query: String = "",
    val onlyFavorites: Boolean = false,
    val visibleNotes: List<Note> = emptyList()
)

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val query = MutableStateFlow("")
    private val onlyFavorites = MutableStateFlow(false)

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes().onStart {
                emit(emptyList())
            },
            query,
            onlyFavorites
        ) { notes, currentQuery, favoritesOnly ->
            val normalizedQuery = currentQuery.trim()
            val filtered = notes.filter { note ->
                note.title.contains(
                    normalizedQuery,
                    ignoreCase = true
                ) && (!favoritesOnly || note.isFavorite)
            }

            NotesUiState(
                query = currentQuery,
                onlyFavorites = favoritesOnly,
                visibleNotes = filtered
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = NotesUiState()
        )

    fun onQueryChange(value: String) {
        query.value = value
    }

    fun onOnlyFavoritesChange(checked: Boolean) {
        onlyFavorites.value = checked
    }
}
~~~

Đây là ví dụ kiến trúc, cần import **ViewModel**, **viewModelScope**, **Flow**, **MutableStateFlow**, **StateFlow**, **combine**, **onStart**, **stateIn**, **SharingStarted** và các model liên quan.

**Cách phân chia quyền sở hữu:**

- **NotesRepository/Room** sở hữu dữ liệu ghi chú bền vững. ViewModel quan sát nó, không sao chép danh sách như một nguồn dữ liệu độc lập rồi tự lưu thủ công.
- **NotesViewModel** sở hữu trạng thái bộ lọc của toàn màn hình và quy tắc lọc.
- **NotesUiState** là ảnh chụp trạng thái đã sẵn sàng để Compose hiển thị.
- **NoteFilters** chỉ nhận giá trị và callback; **NotesList** chỉ nhận danh sách hiển thị.

**onStart { emit(emptyList()) }** cung cấp một giá trị danh sách ban đầu để pipeline có thể kết hợp ngay với query và onlyFavorites, thay vì phải đợi Room phát lần đầu mới cập nhật trạng thái nhập. Ví dụ này đánh đổi việc chưa có dữ liệu với danh sách rỗng; ứng dụng thật nên bổ sung **Loading/Error** để phân biệt **chưa tải xong** với **đã tải xong nhưng không có ghi chú**.

Nếu số ghi chú lớn, truy vấn lọc có thể được đẩy xuống **Room** bằng query tham số hóa, hoặc tách phần tính toán nặng sang dispatcher phù hợp. Mục tiêu bài này là mô hình hoisting và quyền sở hữu, không tối ưu chiến lược truy vấn.

### Route kết nối ViewModel với component stateless

~~~kotlin
@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onQueryChange = viewModel::onQueryChange,
        onOnlyFavoritesChange = viewModel::onOnlyFavoritesChange
    )
}

@Composable
fun NotesScreen(
    state: NotesUiState,
    onQueryChange: (String) -> Unit,
    onOnlyFavoritesChange: (Boolean) -> Unit
) {
    Column {
        NoteFilters(
            query = state.query,
            onlyFavorites = state.onlyFavorites,
            onQueryChange = onQueryChange,
            onOnlyFavoritesChange = onOnlyFavoritesChange
        )

        LazyColumn {
            items(
                items = state.visibleNotes,
                key = { note -> note.id }
            ) { note ->
                Text(note.title)
            }
        }
    }
}
~~~

**NotesRoute** biết ViewModel và cách thu thập theo vòng đời; **NotesScreen** chỉ biết dữ liệu và callback. Bạn có thể dùng NotesScreen cho Preview hay test bằng cách truyền NotesUiState mẫu mà không dựng Room, WorkManager hoặc dependency injection.

**collectAsStateWithLifecycle()** là API AndroidX hỗ trợ thu thập StateFlow theo vòng đời ở Compose. Khi màn hình không ở trạng thái lifecycle phù hợp, việc thu thập có thể ngừng; **stateIn(WhileSubscribed)** quyết định khi nào pipeline upstream được dừng/khởi động lại. **viewModelScope** vẫn thuộc vòng đời ViewModel.

## 9. Lưu state màn hình sau khi hệ thống tạo lại tiến trình

Ví dụ ViewModel ở mục 8 dùng **MutableStateFlow** bình thường. ViewModel thường được giữ qua thay đổi cấu hình như xoay màn hình, nhưng bị tạo lại sau process death. Nếu từ khóa bộ lọc cần khôi phục, dùng **SavedStateHandle**:

~~~kotlin
class RestorableFilterViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val query: StateFlow<String> =
        savedStateHandle.getStateFlow("search_query", "")

    fun onQueryChange(value: String) {
        savedStateHandle["search_query"] = value
    }
}
~~~

Đoạn trên minh họa **cách lưu một giá trị nhỏ**. Để tích hợp vào ViewModel lớn hơn, chọn nguồn query duy nhất: dùng Flow từ **SavedStateHandle** thay cho MutableStateFlow nội bộ, rồi kết hợp nó với repository. Không cập nhật hai biến query khác nhau mà không có quy tắc đồng bộ.

Một số nguyên tắc:

- **SavedStateHandle** dành cho đầu vào/định danh nhỏ: chuỗi tìm kiếm, tab, ID bản ghi. Không lưu bitmap, lượng lớn danh sách hoặc toàn bộ entity Room.
- Khôi phục saved state phụ thuộc Android đã kịp lưu trạng thái và ngữ cảnh điều hướng/tiến trình; **không bảo đảm** khôi phục trong mọi cách ứng dụng bị kết thúc.
- Dữ liệu nghiệp vụ cần giữ lâu dài nên lưu trong **Room/DataStore** hoặc đồng bộ với máy chủ theo chính sách sản phẩm.
- Nếu cần phục hồi một ghi chú đang chỉnh sửa chưa được lưu, phải xác định rõ yêu cầu về mất dữ liệu và chọn chiến lược lưu nháp bền vững tương ứng; SavedStateHandle không thay thế chức năng lưu bản nháp.

## 10. State của tác vụ nền và sự kiện một lần

Hoisting quan tâm quyền sở hữu state và callback, nhưng không có nghĩa mọi tác vụ bất đồng bộ đều phải chạy trong composable.

### Đồng bộ bằng WorkManager

Khi người dùng nhấn **Đồng bộ**, sự kiện có thể đi từ button stateless lên ViewModel, rồi ViewModel yêu cầu một tầng điều phối enqueue WorkManager. Trạng thái **ENQUEUED/RUNNING/SUCCEEDED/FAILED** được WorkManager quản lý; repository hoặc ViewModel có thể quan sát WorkInfo để xây dựng **SyncUiState**.

~~~mermaid
flowchart TD
    B["SyncButton<br/>onSyncClick()"] --> VM["ViewModel<br/>nhận sự kiện"]
    VM --> S["SyncCoordinator<br/>enqueue WorkManager"]
    S --> WM["WorkManager<br/>trạng thái work"]
    WM --> FLOW["Flow/LiveData WorkInfo"]
    FLOW --> VM
    VM -- "SyncUiState" --> B
~~~

Nếu tác vụ phải tiếp tục được hệ thống lên lịch ngay cả khi người dùng rời màn hình, **WorkManager** là chủ sở hữu thực thi phù hợp hơn **LaunchedEffect** hoặc một coroutine của composable. Không chuyển logic retry mạng vào button chỉ vì button có sự kiện onClick.

### Event khác với state

Ví dụ **hiển thị snackbar** sau khi lưu thành công là sự kiện tạm thời. Có thể:

- Hoist **SnackbarHostState** đến composable cha chứa SnackbarHost rồi gọi **showSnackbar** thông qua một coroutine có vòng đời UI phù hợp.
- Để ViewModel gửi **một sự kiện hoặc trạng thái kết quả**; route chịu trách nhiệm kích hoạt snackbar và tránh hiển thị lặp nếu vòng đời khởi động lại.
- Với kết quả quan trọng cần tồn tại qua tái tạo màn hình, biểu diễn thành **state được xác nhận/đã xử lý** thay vì một event có thể mất khi không có collector.

Không dùng một **Boolean showSnackbar** chung mà không xác định ai đặt về false và khi nào, vì dễ lặp thông báo khi recomposition.

## 11. Những lỗi state hoisting thường gặp

| Lỗi | Hệ quả | Hướng khắc phục |
|---|---|---|
| Composable con giữ keyword, ViewModel giữ keyword khác | Hai nguồn sự thật khác nhau | Chỉ một chủ sở hữu quyết định giá trị; truyền xuống bằng tham số |
| Mọi checkbox, tooltip đều đưa lên ViewModel | ViewModel phình to, gắn với chi tiết trình bày | Để state thuần UI ở composable gần nhất khi không cần chia sẻ |
| Truyền nguyên ViewModel cho mỗi item của LazyColumn | Item khó tái sử dụng/Preview/test | Truyền **NoteUiModel** và callback **onFavoriteClick(id)** |
| Composable tự collect Room Flow | UI component phụ thuộc tầng dữ liệu | Route/ViewModel quan sát Flow, truyền dữ liệu vào component stateless |
| Dùng biến Kotlin thường không có Compose state cho dữ liệu cần hiển thị | Compose không được thông báo thay đổi phù hợp | Dùng **mutableStateOf**, **StateFlow** và collect đúng cách |
| Sửa trực tiếp một MutableList được giữ trong MutableState mà không phát state mới | Thay đổi có thể không kích hoạt recomposition | Dùng list immutable và tạo bản mới, hoặc container state như SnapshotStateList |
| Gọi API ngay trong thân Composable | Recomposition có thể gây gọi API nhiều lần | Xử lý sự kiện ở ViewModel hoặc dùng side-effect API đúng trường hợp |
| Dùng remember cho dữ liệu phải sống qua cấu hình | State có thể mất khi Activity tái tạo | Dùng rememberSaveable/ViewModel theo nhu cầu |
| Dùng ViewModel để bảo đảm dữ liệu tồn tại sau process death | ViewModel bị tạo mới sau process death | SavedStateHandle cho đầu vào nhỏ, Room cho dữ liệu bền vững |
| Lưu cả danh sách Room trong SavedStateHandle | Trùng nguồn dữ liệu và vượt giới hạn saved state | Lưu ID/query và tải lại từ Room |
| Callback thay đổi state nhưng giá trị truyền xuống không cập nhật | Thành phần nhìn như không phản hồi | Kiểm tra cha cập nhật state và phát value mới xuống UI |

### Cẩn thận với danh sách mutable

Đoạn sau dễ gây hiểu nhầm:

~~~kotlin
var items by remember { mutableStateOf(mutableListOf("A")) }

Button(onClick = {
    items.add("B")
}) {
    Text("Thêm")
}
~~~

**items.add()** thay đổi nội dung cùng một đối tượng danh sách; Compose state holder không nhận một lần gán mới và không nhất thiết kích hoạt recomposition. Cách đơn giản:

~~~kotlin
var items by remember { mutableStateOf(listOf("A")) }

Button(onClick = {
    items = items + "B"
}) {
    Text("Thêm")
}
~~~

Hoặc chọn **mutableStateListOf()** nếu thực sự muốn container danh sách hỗ trợ quan sát thay đổi. Với dữ liệu từ Room, luồng Flow danh sách do repository cung cấp thường là nguồn sự thật phù hợp hơn việc sao chép sang list mutable độc lập ở UI.

## 12. Kiểm thử một composable stateless

Khi NoteFilters nhận giá trị và callback, có thể kiểm thử mà không khởi tạo ViewModel hay thiết bị thật của người dùng. Với **Compose UI test**, sử dụng một Composable test host giữ state để phản hồi các sự kiện.

Ví dụ kiểm tra ô tìm kiếm phát sự kiện:

~~~kotlin
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteFiltersTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun typingCallsParentCallback() {
        var latestQuery = ""

        composeRule.setContent {
            var query by remember { mutableStateOf("") }

            NoteFilters(
                query = query,
                onlyFavorites = false,
                onQueryChange = { typed ->
                    latestQuery = typed
                    query = typed
                },
                onOnlyFavoritesChange = {}
            )
        }

        composeRule.onNode(hasSetTextAction())
            .performTextInput("Room")

        composeRule.runOnIdle {
            assertEquals("Room", latestQuery)
        }
    }
}
~~~

Đây là ví dụ kiểm thử Compose cần dependency **ui-test-junit4**, runner/instrumentation hoặc môi trường thử nghiệm Compose phù hợp với cấu hình dự án. Bộ test chọn ô nhập bằng **hasSetTextAction()**, với giả định màn hình thử chỉ có một thành phần cho phép nhập văn bản; nó kiểm tra **sự kiện thực sự đi lên cha** mà không phụ thuộc vào Room hoặc WorkManager.

Nếu muốn viết test ổn định hơn khi giao diện đổi nhãn hoặc hỗ trợ đa ngôn ngữ, có thể gắn **Modifier.testTag("queryInput")** ở OutlinedTextField và truy vấn bằng **onNodeWithTag("queryInput")**. Test UI vẫn cần xét semantics của TextField và việc nhập liệu trong môi trường chạy cụ thể.

### Test ViewModel là trách nhiệm riêng

Các phép biến đổi như **query + onlyFavorites → visibleNotes** có thể kiểm tra bằng unit test cho ViewModel/repository với dữ liệu mẫu và coroutine test dispatcher khi cần. UI test kiểm tra rendering và callback, không nhất thiết phải khởi tạo Room thật. Cách chia tách này tránh những bài test lớn dễ lỗi do đồng thời kiểm tra keyboard, database, mạng và state hoisting trong cùng một lần chạy.

## 13. Bài tập thực hành: hoist bộ lọc từ hai composable con

**Bối cảnh:** Một ứng dụng ghi chú Compose có danh sách hiển thị từ Room. Trên màn hình có **KeywordField**, **FilterSummary** và **NoteList**. Ban đầu, KeywordField tự giữ state:

~~~kotlin
@Composable
fun KeywordFieldBefore() {
    var keyword by remember { mutableStateOf("") }

    OutlinedTextField(
        value = keyword,
        onValueChange = { keyword = it },
        label = { Text("Từ khóa") }
    )
}
~~~

**Yêu cầu:**

1. Sửa thành **KeywordField(keyword: String, onKeywordChange: (String) -> Unit)**, không có mutableStateOf riêng cho keyword.
2. Tạo **NotesFilterContainer** làm composable cha chung: sở hữu keyword bằng rememberSaveable, truyền keyword xuống KeywordField và FilterSummary.
3. Cho FilterSummary hiển thị **"Không có bộ lọc"** khi từ khóa chỉ là khoảng trắng, còn khi có nội dung hiển thị **"Lọc theo: <từ khóa>"**.
4. Cho danh sách mẫu có ba tiêu đề **"Kotlin Flow"**, **"Jetpack Compose"**, **"Room Database"**; lọc bằng **contains(trimmedKeyword, ignoreCase = true)**.
5. Kiểm tra khi nhập **"room"**, chỉ ghi chú **"Room Database"** hiện ra; khi xóa từ khóa, cả ba ghi chú hiện ra.
6. Giải thích cách thay rememberSaveable bằng ViewModel/StateFlow khi bộ lọc phải phối hợp với truy vấn Room hoặc lưu lại query qua vòng đời màn hình.

### Gợi ý tự đối chiếu

~~~kotlin
@Composable
fun KeywordField(
    keyword: String,
    onKeywordChange: (String) -> Unit
) {
    OutlinedTextField(
        value = keyword,
        onValueChange = onKeywordChange,
        label = { Text("Từ khóa") }
    )
}

@Composable
fun FilterSummary(keyword: String) {
    val normalized = keyword.trim()
    Text(
        if (normalized.isEmpty()) {
            "Không có bộ lọc"
        } else {
            "Lọc theo: " + normalized
        }
    )
}

@Composable
fun NotesFilterContainer() {
    val allNotes = listOf(
        "Kotlin Flow",
        "Jetpack Compose",
        "Room Database"
    )
    var keyword by rememberSaveable { mutableStateOf("") }
    val normalized = keyword.trim()

    val filteredNotes = allNotes.filter { title ->
        title.contains(normalized, ignoreCase = true)
    }

    Column {
        KeywordField(
            keyword = keyword,
            onKeywordChange = { keyword = it }
        )
        FilterSummary(keyword = keyword)

        filteredNotes.forEach { title ->
            Text(text = title)
        }
    }
}
~~~

Với **keyword = "room"**, **FilterSummary** hiển thị **"Lọc theo: room"**, danh sách có **Room Database**. Với keyword rỗng, **"Không có bộ lọc"** và ba tiêu đề xuất hiện. Với **keyword = "  Kotlin  "**, việc lọc dùng chuỗi đã trim nhưng ô nhập vẫn giữ văn bản gốc người dùng đang sửa.

**Điểm tự kiểm:** Có đúng **một biến keyword có thể thay đổi**, nằm trong NotesFilterContainer; KeywordField chỉ nhận state và callback; FilterSummary chỉ đọc state. Không cần ViewModel cho ví dụ thuần UI nhỏ này.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Một nút **Hiện mật khẩu** chỉ thay đổi cách hiển thị trong chính trường mật khẩu. Có cần đẩy Boolean này lên ViewModel không?

**Câu 2.** Hai composable con độc lập cùng cần đọc và chỉnh sửa một bộ lọc. State nên nằm ở từng con hay ở đâu?

**Câu 3.** Nếu stateless composable nhận **checked = false** nhưng callback **onCheckedChange** không khiến chủ sở hữu cập nhật state và truyền lại giá trị mới, khi nhấn Switch sẽ xảy ra điều gì?

**Câu 4.** Vì sao có thể dùng **rememberSaveable** cho chuỗi ô nhập nhưng không nên dùng nó để thay Room lưu hàng nghìn bản ghi?

**Câu 5.** Một ghi chú đang được đồng bộ bằng WorkManager trong lúc màn hình bị đóng. Ai nên sở hữu vòng đời của tác vụ đồng bộ?

### Gợi ý trả lời

1. Không nhất thiết. Nếu chỉ trường mật khẩu cần dùng, state cục bộ ở composable/state holder gần đó có thể đủ.
2. Hoist lên **tổ tiên chung gần nhất** đáp ứng mọi nơi đọc và sửa state.
3. Switch sẽ không có giá trị mới được phản ánh ổn định; thành phần bị **điều khiển bằng value** nên chủ sở hữu phải cập nhật value.
4. rememberSaveable phù hợp trạng thái UI nhỏ được hệ thống lưu/khôi phục theo điều kiện; Room là lưu trữ bền vững cho dữ liệu nghiệp vụ và khối lượng dữ liệu lớn.
5. **WorkManager** quản lý công việc được lên lịch; ViewModel quan sát trạng thái và UI hiển thị. Một composable không nên giữ coroutine đồng bộ dài hạn chỉ bằng rememberCoroutineScope.

## 15. Checklist áp dụng vào dự án Android

- [ ] Xác định **ai đọc, ai sửa và vòng đời** của mỗi state trước khi chọn vị trí lưu.
- [ ] Các giá trị chia sẻ giữa nhiều composable con có **chủ sở hữu chung thấp nhất**.
- [ ] Thành phần có khả năng dùng lại nhận **value + callback**, không phụ thuộc trực tiếp vào ViewModel/repository.
- [ ] State thuần UI không bị đẩy lên ViewModel chỉ vì “mọi state đều phải hoist”.
- [ ] Các tham số callback được đặt tên rõ nghĩa; thao tác ở child đi qua callback đến chủ sở hữu.
- [ ] **remember** chỉ giữ state theo vị trí composition; **rememberSaveable** dùng cho giá trị nhỏ cần khôi phục khi phù hợp.
- [ ] ViewModel dùng **StateFlow/UiState** cho trạng thái màn hình cần phối hợp repository và nhiều vùng UI.
- [ ] ViewModel dùng **SavedStateHandle** cho đầu vào nhỏ cần khả năng phục hồi; dữ liệu thật ở Room/DataStore.
- [ ] Compose thu thập StateFlow theo lifecycle bằng **collectAsStateWithLifecycle()**.
- [ ] Tác vụ đồng bộ cần hệ thống lên lịch do WorkManager sở hữu, không gắn trực tiếp vòng đời vào component.
- [ ] Các collection thay đổi bằng cách Compose có thể quan sát, tránh sửa nội dung list mutable trong một state mà không phát thay đổi.
- [ ] Preview/UI test có thể truyền state giả và callback giả để kiểm tra component độc lập.

## 16. Tổng kết

**Đưa state lên chủ sở hữu phù hợp** giúp composable được tái sử dụng vì nó chỉ cần biết **giá trị cần hiển thị** và **sự kiện cần gửi đi**. Với state được dùng ở nhiều nhánh, hãy tìm **tổ tiên chung gần nhất**; với chi tiết UI độc lập, có thể giữ **remember/rememberSaveable** ở ngay thành phần hoặc wrapper; với logic màn hình và dữ liệu từ Room, đặt việc điều phối ở **ViewModel**, giữ dữ liệu lâu dài tại repository; với tác vụ nền cần retry, để **WorkManager** quản lý vòng đời.

Mẫu thiết kế phổ biến trong Android là **ViewModel/Repository → UiState → Composable stateless → callback → ViewModel**, còn những state thuần UI vẫn có thể sống cục bộ. Phân chia như vậy giữ luồng dữ liệu dễ theo dõi, tạo điều kiện kiểm thử và giúp các thành phần Compose không bị trói vào một màn hình hay một cách lưu dữ liệu.

### Tài liệu chính thức để đọc thêm

- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — State hoisting in Compose](https://developer.android.com/develop/ui/compose/state-hoisting)
- [Android Developers — Save UI states](https://developer.android.com/develop/ui/compose/state-saving)
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — Architecture recommendations](https://developer.android.com/topic/architecture/recommendations)
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)

