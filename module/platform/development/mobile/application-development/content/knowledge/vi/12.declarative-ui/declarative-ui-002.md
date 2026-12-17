# Xây dựng component và bố cục bằng Jetpack Compose

> **Chương:** Giao diện khai báo  
> **Phạm vi:** Thiết kế component và bố cục ứng dụng Android native bằng Kotlin và Jetpack Compose, đồng thời kết nối với yêu cầu kiểm thử, quyền truy cập, vòng đời, lưu trữ ngoại tuyến và tác vụ nền của ứng dụng di động. Một số cách đối chiếu với SwiftUI, Flutter và React Native được đưa vào để hỗ trợ lựa chọn công nghệ.

Trong cách xây giao diện mệnh lệnh truyền thống, lập trình viên tạo view rồi thay đổi từng thuộc tính khi dữ liệu đổi: đặt text, ẩn nút, thêm hàng vào danh sách. Với **Jetpack Compose**, lập trình viên mô tả **giao diện cần trông như thế nào tại một trạng thái cụ thể**. Khi trạng thái được Compose quan sát thay đổi, framework có thể tái thực thi những phần cần thiết để cập nhật giao diện.

Bài này lấy ví dụ ứng dụng giả định **FieldNotes**, nơi kỹ thuật viên xem danh sách biên bản, chọn bộ lọc, nhập ghi chú, chụp ảnh và lưu dữ liệu khi ngoại tuyến. Chúng ta sẽ xây dựng các thành phần như thẻ biên bản, nhãn trạng thái, thanh tìm kiếm và danh sách thích ứng nhiều kích thước màn hình. **Giao diện phản hồi đúng không có nghĩa nghiệp vụ đã thành công:** thông điệp “Đã lưu trên thiết bị” chỉ hợp lệ khi repository thực sự xác nhận dữ liệu được lưu bền vững.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Composable function**, composition, recomposition và lý do giao diện được mô tả như hàm của trạng thái.
2. Thiết kế **component tái sử dụng** với tham số rõ ràng, callback sự kiện và quy tắc state hoisting.
3. Dùng **Row, Column, Box, Spacer, Modifier** và các nguyên tắc đo/kích thước để xây bố cục có thể thích ứng.
4. Tổ chức màn hình với **Material 3, Scaffold, theme, window insets** mà không chồng padding hoặc che nội dung.
5. Hiển thị danh sách hiệu quả bằng **LazyColumn/LazyVerticalGrid**, key ổn định, trạng thái rỗng/đang tải/lỗi.
6. Phối hợp Compose với **ViewModel, StateFlow và lifecycle**, đồng thời phân biệt state giao diện với dữ liệu ngoại tuyến cần lưu bền vững.
7. Thiết kế giao diện có **khả năng truy cập**, hỗ trợ cỡ chữ lớn và kiểm thử bằng Preview, Compose UI Test và thiết bị Android thật.

## 1. Giao diện khai báo và cây component

Một **Composable** là một hàm được đánh dấu **@Composable**, có thể mô tả một phần giao diện bằng cách gọi các Composable khác. Các hàm này có thể lồng nhau để biểu đạt cấu trúc UI theo nghiệp vụ.

~~~kotlin
@Composable
fun ReportStatusBadge(isSynced: Boolean) {
    Text(
        text = if (isSynced) "Đã đồng bộ" else "Chờ đồng bộ"
    )
}

@Composable
fun ReportSummary() {
    Column {
        Text("Biên bản R-101")
        ReportStatusBadge(isSynced = false)
    }
}
~~~

Những ví dụ trong bài sử dụng các import thuộc **androidx.compose.runtime**, **androidx.compose.foundation**, **androidx.compose.foundation.layout**, **androidx.compose.material3** và **androidx.compose.ui** tùy đoạn. Để dễ đọc, nhiều đoạn không liệt kê toàn bộ import. API cụ thể phải được đối chiếu với **Compose BOM, Material 3 và Kotlin** đang dùng trong dự án.

### 1.1. Composition và recomposition

~~~mermaid
flowchart TD
    S["UI state: dữ liệu biên bản, bộ lọc, quyền"] --> C["Các hàm @Composable"]
    C --> T["Composition: mô tả cấu trúc UI"]
    T --> L["Layout: đo và đặt các thành phần"]
    L --> D["Draw: hiển thị trên màn hình"]
    E["Sự kiện: chạm nút / nhập text"] --> A["Callback xử lý sự kiện"]
    A --> R["State thay đổi theo kết quả xử lý"]
    R --> S
~~~

**Recomposition** là quá trình Compose chạy lại những phần composable cần thiết khi một state đã được đọc thay đổi hoặc khi input khác đi. Không phải mỗi lần recomposition đều xây lại toàn bộ Android View hierarchy; Compose sử dụng cơ chế riêng để theo dõi composition, state và cập nhật UI.

Ví dụ nhãn trạng thái có thể thay từ **Chờ đồng bộ** sang **Đã đồng bộ** khi repository phát state mới. Lập trình viên không cần tìm một TextView theo ID để tự gọi setText.

### 1.2. Composable không phải một Android View

| Khái niệm | Vai trò | Điều không nên mặc định |
| --- | --- | --- |
| **@Composable function** | Mô tả một phần UI từ các tham số và state quan sát được. | Mỗi lần gọi tương đương tạo một đối tượng View mới. |
| **Composition** | Cấu trúc và sự ghi nhớ những nhóm composable đang tham gia UI. | Một cây cố định không đổi suốt vòng đời Activity. |
| **Modifier** | Bổ sung đặc tính bố cục, vẽ, tương tác, semantics... cho một node. | Thứ tự áp dụng không ảnh hưởng kết quả. |
| **State** | Giá trị được Compose quan sát để quyết định nội dung UI. | Mọi biến Kotlin thông thường tự gây recomposition. |
| **Effect** | Cách phối hợp với hành động ngoài mô tả UI khi cần. | Có thể tùy tiện gửi API trực tiếp trong body. |

Không nên thực hiện side effect như **ghi database, chụp ảnh hoặc gửi HTTP request** trực tiếp trong body một Composable: body có thể được gọi lại, bị bỏ qua hoặc thực thi theo nhịp framework. Hành động nghiệp vụ nên nằm sau **callback**, ViewModel/use case, hoặc một effect có lifecycle được quản lý đúng.

## 2. Thiết lập dự án và Material 3

Để làm việc với Jetpack Compose, dự án Android cần cấu hình **Compose compiler/Kotlin plugin** phù hợp, các dependency Compose và phiên bản Android Gradle Plugin tương thích. **Compose BOM** giúp căn chỉnh phiên bản của nhiều thư viện Compose có tham gia BOM; BOM không tự quản lý mọi dependency như Kotlin compiler, Activity, Lifecycle hoặc thư viện ngoài.

Ví dụ định hướng dependency trong module Android dùng Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.foundation)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.lifecycle.runtime.compose)

    debugImplementation(libs.androidx.compose.ui.tooling)
    implementation(libs.androidx.compose.ui.tooling.preview)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
~~~

**Đây là đoạn minh họa sử dụng version catalog**; các alias **libs.androidx...** phải được khai báo trong version catalog của dự án thật và không phải tên alias mặc định của mọi project. Cấu hình plugin/build khác nhau theo phiên bản Kotlin/Compose và có thể cần dependency bổ sung như activity-compose, lifecycle-viewmodel-compose, navigation hoặc tooling. Không tự gán phiên bản cố định chỉ từ đoạn trích khi chưa kiểm tra toolchain.

### 2.1. Entry point của Compose trong Activity

~~~kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            FieldNotesTheme {
                ReportListScreen(
                    uiState = ReportListUiState(),
                    onSearchChange = {},
                    onReportClick = {},
                    onAddReport = {}
                )
            }
        }
    }
}
~~~

Ví dụ dùng các component và kiểu dữ liệu được định nghĩa ở phần sau; chưa có repository, điều hướng hay hành vi lưu thật. **setContent** đưa nội dung Compose vào giao diện Activity. Activity vẫn tuân thủ **vòng đời Android**; Compose không làm mất nhu cầu xử lý permission, process death hoặc background work.

### 2.2. Theme là hợp đồng thiết kế

**MaterialTheme** thường cung cấp **colorScheme**, **typography** và **shapes** để các component nhất quán. Ví dụ khung theme:

~~~kotlin
@Composable
fun FieldNotesTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = lightColorScheme(),
        typography = Typography(),
        shapes = Shapes(),
        content = content
    )
}
~~~

Đây là theme tối giản: sản phẩm thật cần định nghĩa token thiết kế, chủ đề sáng/tối, màu tương phản đủ, font, kích thước chạm và trạng thái lỗi. Khi Android hỗ trợ và thiết kế cho phép, có thể lựa chọn **dynamic color** thay vì áp đặt một bộ màu cố định.

Một component tốt nên tham chiếu token như **MaterialTheme.colorScheme.primary** và **MaterialTheme.typography.titleMedium** thay vì dùng mã màu/size ngẫu nhiên ở mỗi màn hình.

## 3. Thiết kế component tái sử dụng

### 3.1. API của component phải thể hiện ý định

Ví dụ thẻ biên bản được dùng ở cả danh sách tổng và danh sách chưa đồng bộ:

~~~kotlin
data class ReportCardModel(
    val id: String,
    val title: String,
    val pending: Boolean
)

@Composable
fun ReportCard(
    report: ReportCardModel,
    onClick: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Card(
        onClick = { onClick(report.id) },
        modifier = modifier
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = report.title,
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = if (report.pending) {
                    "Chờ đồng bộ"
                } else {
                    "Đã đồng bộ"
                },
                style = MaterialTheme.typography.bodyMedium
            )
        }
    }
}
~~~

Thẻ có những đặc điểm giúp tái sử dụng:

1. **Đầu vào rõ nghĩa**: model chứa ID, tiêu đề và trạng thái cần hiển thị.
2. **Sự kiện đưa lên cha**: **onClick(id)** thông báo ý định; thẻ không tự biết repository, navigation hoặc endpoint.
3. **modifier được truyền từ ngoài**: màn hình quyết định kích thước, padding ngoài và vị trí của thẻ.
4. **Nội dung hiển thị từ dữ liệu**: không tự truy vấn API trong body của thẻ.
5. **Theme nhất quán**: typography và màu có thể được thay đổi tập trung.

**Modifier ở tham số cuối và mặc định Modifier** là một quy ước Compose phổ biến, không phải quy tắc ngôn ngữ bắt buộc. Giữ tên và vị trí tham số nhất quán giúp component dễ kết hợp và kiểm thử.

### 3.2. Stateless component và stateful wrapper

Một component **stateless** nhận giá trị hiện tại và callback cập nhật, không tự giữ trạng thái nghiệp vụ. Ví dụ:

~~~kotlin
@Composable
fun ReportSearchField(
    query: String,
    onQueryChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = query,
        onValueChange = onQueryChange,
        label = { Text("Tìm biên bản") },
        singleLine = true,
        modifier = modifier
    )
}
~~~

Cha có thể sở hữu state để giữ giá trị khi những component khác cùng cần:

~~~kotlin
@Composable
fun LocalSearchExample() {
    var query by rememberSaveable { mutableStateOf("") }

    ReportSearchField(
        query = query,
        onQueryChange = { query = it },
        modifier = Modifier.fillMaxWidth()
    )
}
~~~

Ví dụ này phù hợp với **chuỗi tìm kiếm ngắn và UI đơn giản**. Khi bộ lọc ảnh hưởng nhiều màn hình, điều hướng hoặc nguồn dữ liệu, state có thể thuộc **ViewModel hoặc SavedStateHandle** theo phạm vi cần thiết. **rememberSaveable không phải database** và không thích hợp lưu toàn bộ ảnh hay hàng nghìn biên bản.

### 3.3. Phân biệt slot API và dữ liệu

Đôi khi một component cần cho màn hình cha tùy biến nội dung mà vẫn giữ bố cục chung. **Slot API** dùng tham số composable để cung cấp vùng tùy biến:

~~~kotlin
@Composable
fun InfoPanel(
    title: String,
    modifier: Modifier = Modifier,
    action: @Composable () -> Unit = {},
    content: @Composable ColumnScope.() -> Unit
) {
    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            action()
        }
        content()
    }
}
~~~

Sử dụng:

~~~kotlin
InfoPanel(
    title = "Biên bản gần đây",
    action = {
        TextButton(onClick = onSeeAllClick) {
            Text("Xem tất cả")
        }
    }
) {
    Text("Danh sách biên bản đã lưu trên thiết bị")
}
~~~

**onSeeAllClick** ở đây là callback do màn hình sở hữu. Slot API giúp xây những bố cục chung như Card, Scaffold hoặc dialog có nội dung tùy chỉnh; tuy nhiên, nếu component có nhiệm vụ đơn giản, truyền một chuỗi và một callback vẫn dễ hiểu hơn việc tạo nhiều slot không cần thiết.

### 3.4. Đừng tạo component quá nhỏ hoặc quá “thông minh”

| Cách thiết kế | Tác hại có thể xảy ra | Hướng cải thiện |
| --- | --- | --- |
| Mỗi Text trở thành một class/component riêng không có ý nghĩa. | Tăng số lớp trừu tượng, khó theo luồng UI. | Tách khi có ý nghĩa thiết kế, hành vi hoặc tái sử dụng thật. |
| Component card tự gọi API và tự điều hướng. | Khó Preview/test, phụ thuộc nhiều tầng, rủi ro side effect lặp. | Đưa state/callback vào component; xử lý nghiệp vụ ở owner. |
| Component nhận hơn 20 tham số rời rạc. | Dễ truyền nhầm, khó bảo trì. | Nhóm thành UI model có ngữ nghĩa, chỉ tách tham số thực sự thuộc API. |
| Component tự đặt padding ngoài cố định mọi nơi. | Màn hình không kiểm soát được layout; padding kép. | Nhận Modifier từ cha; nội dung bên trong tự kiểm soát padding nội bộ. |
| Component quyết định toàn bộ màu bằng literal riêng. | Thiếu nhất quán và khó hỗ trợ dark mode. | Dùng token/theme và semantic color. |

## 4. Row, Column, Box và cách đo bố cục

Compose cung cấp nhiều layout primitive, trong đó ba thành phần phổ biến là:

- **Column**: đặt các phần tử theo trục dọc.
- **Row**: đặt các phần tử theo trục ngang.
- **Box**: có thể chồng lớp hoặc căn chỉnh các phần tử trong cùng một vùng.

### 4.1. Row: thông tin và trạng thái cạnh nhau

~~~kotlin
@Composable
fun ReportHeader(
    title: String,
    status: String,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            text = status,
            style = MaterialTheme.typography.labelMedium
        )
    }
}
~~~

**weight(1f)** yêu cầu phần tử tiêu đề nhận phần chiều rộng còn lại trong Row sau khi các phần tử khác được đo theo chính sách layout. Không nên đưa weight vào vị trí mà layout parent không cung cấp scope tương ứng. Khi text dài hoặc font lớn, cần cân nhắc dòng mới và thiết kế responsive thay vì ép mọi thông tin nằm trên một hàng.

### 4.2. Column: khoảng cách và căn chỉnh

~~~kotlin
Column(
    modifier = Modifier
        .fillMaxWidth()
        .padding(16.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp),
    horizontalAlignment = Alignment.Start
) {
    Text("Chi tiết biên bản")
    Text("Thiết bị: Van A-17")
    HorizontalDivider()
    Text("Trạng thái: Chờ đồng bộ")
}
~~~

**verticalArrangement** bố trí dọc; **horizontalAlignment** căn các con theo chiều ngang. Đối với vùng cuộn, có thể dùng **verticalScroll(rememberScrollState())** cho nội dung ít và cố định; đối với **danh sách lớn hoặc dài động**, ưu tiên LazyColumn để không tạo/bố trí toàn bộ item cùng lúc.

### 4.3. Box: chồng overlay có chủ đích

~~~kotlin
@Composable
fun LoadingPanel(
    loading: Boolean,
    modifier: Modifier = Modifier,
    content: @Composable BoxScope.() -> Unit
) {
    Box(modifier = modifier) {
        content()

        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.align(Alignment.Center)
            )
        }
    }
}
~~~

Box phù hợp để đặt spinner lên nội dung. Tuy nhiên, ví dụ này **chỉ vẽ spinner**, chưa ngăn click ở những control phía dưới. Nếu thao tác không được phép khi đang lưu, cần thiết kế rõ trạng thái disabled, khả năng truy cập và vùng nhận tương tác, không nghĩ rằng lớp phủ nhìn thấy sẽ tự khóa mọi sự kiện.

### 4.4. Spacer và kích thước cố định

~~~kotlin
Row(verticalAlignment = Alignment.CenterVertically) {
    Icon(Icons.Default.Info, contentDescription = null)
    Spacer(Modifier.width(8.dp))
    Text("Chưa có kết nối")
}
~~~

**Spacer** hữu ích cho khoảng cách có chủ đích, nhưng trong một hàng/danh sách đơn giản, **Arrangement.spacedBy** thường tạo khoảng cách nhất quán hơn và giảm số node. Giá trị **dp** là đơn vị kích thước độc lập mật độ dùng cho layout; **sp** dùng trong typography thông qua TextStyle/fontSize theo thiết kế.

### 4.5. Layout constraints đến từ cha

Compose dùng hệ thống **constraints và measurement**: phần tử cha đưa các giới hạn kích thước cho con; con đo trong giới hạn và cha đặt vị trí. Không phải mọi layout có chiều rộng vô hạn hay chiều cao vô hạn.

| Modifier/layout | Ý nghĩa khái quát | Cạm bẫy |
| --- | --- | --- |
| **fillMaxWidth()** | Cố gắng lấp chiều rộng tối đa trong constraints cha. | Trong parent có giới hạn khác, không nhất thiết bằng chiều rộng thiết bị. |
| **fillMaxSize()** | Lấp kích thước khả dụng theo constraints. | Lạm dụng trong item của danh sách gây bố cục khó đo. |
| **wrapContentHeight()** | Đo/đặt chiều cao phù hợp nội dung trong điều kiện được cấp. | Nội dung rất dài có thể vượt mong muốn nếu không cuộn/giới hạn. |
| **size()/width()/height()** | Yêu cầu kích thước trong limits có thể áp dụng. | Kích thước cứng có thể cắt text khi tăng font. |
| **weight()** | Phân bổ phần không gian còn lại trong Row/Column theo scope tương ứng. | Không dùng như một Modifier toàn cục cho mọi layout. |
| **verticalScroll()** | Cho một bố cục có thể cuộn nội dung. | Không phù hợp cho hàng nghìn item và có thể xung đột khi lồng cuộn dọc thiếu bounds. |

Một lỗi thường gặp là **LazyColumn** đặt trong **Column.verticalScroll()** mà không có chiều cao hữu hạn: danh sách lười có thể nhận constraints chiều cao vô hạn và gây lỗi đo. Thay vì lồng hai vùng cuộn cùng hướng tùy tiện, hãy dùng **một LazyColumn** và thêm item header/footer bên trong, hoặc cấp không gian hữu hạn đúng thiết kế.

## 5. Modifier: thứ tự ảnh hưởng hành vi thực tế

**Modifier** là chuỗi các phần tử thay đổi cách composable được đo, bố trí, vẽ, xử lý tương tác và cung cấp semantics. Thứ tự trong chuỗi không phải yếu tố trang trí; với nhiều modifier, đổi thứ tự sẽ tạo ra giao diện khác nhau.

### 5.1. Padding trước hay sau background?

~~~kotlin
// A: nền màu phủ cả vùng 120 x 56 dp; padding nằm bên trong nền.
Box(
    modifier = Modifier
        .size(width = 120.dp, height = 56.dp)
        .background(Color.LightGray)
        .padding(12.dp)
)

// B: nền phủ phần nội dung sau padding; vùng padding không được tô màu.
Box(
    modifier = Modifier
        .size(width = 120.dp, height = 56.dp)
        .padding(12.dp)
        .background(Color.LightGray)
)
~~~

Điều cần nắm là **modifier bên ngoài và bên trong tạo các lớp đo/vẽ khác nhau**. Nếu muốn phần thẻ có nền gồm cả padding nội dung, thường đặt **background trước padding nội dung**. Nếu muốn khoảng cách *ngoài* thẻ, đặt padding bên ngoài vùng có background hoặc đưa padding vào modifier của cha.

### 5.2. clickable trước hay sau padding?

~~~kotlin
// Vùng chạm có thể bao gồm padding nếu padding đứng phía trong clickable.
Text(
    "Mở biên bản",
    modifier = Modifier
        .clickable(onClick = onOpen)
        .padding(16.dp)
)

// Vùng padding ngoài clickable không nằm trong vùng click của node này.
Text(
    "Mở biên bản",
    modifier = Modifier
        .padding(16.dp)
        .clickable(onClick = onOpen)
)
~~~

Các thành phần Material như **Button, Card(onClick), IconButton** đã cung cấp hành vi tương tác cùng semantics cơ bản; nên ưu tiên chúng khi phù hợp thay vì tạo một vùng Text clickable rồi tự xây tất cả trạng thái focus/pressed/disabled. Cần kiểm tra kích thước chạm tối thiểu theo hướng dẫn Material và trợ năng.

### 5.3. clip, background, border và shadow

~~~kotlin
Box(
    modifier = Modifier
        .clip(RoundedCornerShape(16.dp))
        .background(MaterialTheme.colorScheme.surfaceVariant)
        .border(
            width = 1.dp,
            color = MaterialTheme.colorScheme.outlineVariant,
            shape = RoundedCornerShape(16.dp)
        )
        .padding(16.dp)
) {
    Text("Chưa có biên bản")
}
~~~

Đối với Card có nhiều trạng thái elevation, ripple và hình dạng, sử dụng component Material 3 tương ứng có thể nhất quán hơn tự ghép các Modifier. Nếu cần shadow hoặc clipping đặc biệt, kiểm tra thứ tự vẽ/clip trên thiết bị, không suy rằng **border luôn tự clip nội dung**.

### 5.4. Modifier truyền từ cha, Modifier nội bộ

Một quy ước dễ bảo trì:

~~~kotlin
@Composable
fun SectionTitle(
    text: String,
    modifier: Modifier = Modifier
) {
    Text(
        text = text,
        modifier = modifier,
        style = MaterialTheme.typography.titleLarge
    )
}
~~~

**Cha** quyết định SectionTitle nằm ở đâu và có padding/width ngoài thế nào. **Component** quyết định style và hành vi đặc thù của nó. Tránh đặt **fillMaxWidth().padding(24.dp)** cứng trong mọi component tái sử dụng khiến màn hình khó kết hợp.

### 5.5. Kiểm tra thứ tự bằng thí nghiệm thay vì đoán

Khi một phần tử bị cắt hoặc không click được:

1. Bật **Layout Inspector** hoặc tooling được Android Studio hỗ trợ theo phiên bản công cụ.
2. Kiểm tra **constraints của cha**, kích thước thực của node và khu vực nhận chạm.
3. Bỏ bớt Modifier tạm thời hoặc thay đổi thứ tự một cặp và chạy Preview/device.
4. Thử lại với **font scale lớn**, màn hình hẹp, chế độ RTL khi hỗ trợ.
5. Kiểm tra semantics và hành vi người dùng chứ không chỉ ảnh chụp màn hình.

## 6. Material 3 và Scaffold: khung màn hình ứng dụng

**Scaffold** của Material 3 cung cấp các slot thường dùng như **topBar, bottomBar, snackbarHost, floatingActionButton** và một vùng nội dung. Nó giúp tổ chức bố cục màn hình thay vì tự định vị từng phần bằng tọa độ tuyệt đối.

~~~kotlin
@Composable
fun ReportHome(
    modifier: Modifier = Modifier,
    onAddReport: () -> Unit,
    content: @Composable (PaddingValues) -> Unit
) {
    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(title = { Text("Biên bản") })
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onAddReport) {
                Icon(
                    imageVector = Icons.Default.Add,
                    contentDescription = "Tạo biên bản"
                )
            }
        }
    ) { innerPadding ->
        content(innerPadding)
    }
}
~~~

Mã ví dụ giả định có import các icon trong **material-icons** phù hợp. **innerPadding** phản ánh diện tích cần tránh do scaffold bars và insets theo cấu hình; khi sử dụng nó, nội dung bên trong phải được bố trí phù hợp.

### 6.1. Dùng innerPadding đúng cách

~~~kotlin
ReportHome(onAddReport = onAddReport) { innerPadding ->
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = innerPadding,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item {
            Text("Danh sách biên bản")
        }
        items(reports, key = { it.id }) { report ->
            ReportCard(
                report = report,
                onClick = onReportClick,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
~~~

Nếu danh sách cần padding ngang hoặc khoảng cách khác, có thể kết hợp với innerPadding thành một **PaddingValues** tương ứng, thay vì phủ thêm padding ngoài nhiều lần gây lề bất nhất. Với LazyColumn, **contentPadding** làm cho nội dung/đầu-cuối có vùng đệm trong vùng cuộn; đưa padding vào chính Modifier của LazyColumn có thể tạo hành vi khác.

Đoạn ví dụ trên minh họa **cách truyền padding**, chưa phải màn hình hoàn chỉnh với mọi inset hoặc header spacing.

### 6.2. Window insets, thanh hệ thống và bàn phím

Màn hình Android có thể nằm dưới **status bar**, **navigation bar**, vùng cắt màn hình, bàn phím phần mềm và các hệ thống overlay khác. Với giao diện edge-to-edge, bố cục cần xử lý **WindowInsets** theo API Android/Compose tương ứng và chính sách thiết kế.

Các sai lầm thường gặp:

- Tự cộng một khoảng padding cố định cho status bar, trong khi Scaffold/Modifier đã áp dụng inset → **padding kép**.
- Không xử lý inset ở màn hình nhập liệu → nút **Lưu** bị bàn phím che.
- Đưa bottomBar vào vùng không tránh navigation bar → một phần tương tác bị khuất.
- Dùng kích thước tuyệt đối theo chiều cao thiết bị, không xét vùng khả dụng.

**Không có công thức áp insets giống nhau cho mọi component.** Tùy Material 3 component, Scaffold và cấu hình edge-to-edge của Activity, inset có thể được tự xử lý một phần hoặc được truyền lại cho content. Cần kiểm tra phiên bản Material 3, hướng dẫn Android về edge-to-edge và đo thực tế trên thiết bị.

### 6.3. Thông báo Snackbar từ state hoặc hành động

Snackbar thuộc UI nhưng kết quả cần thông báo có thể phát sinh từ thao tác bất đồng bộ. Không gọi **SnackbarHostState.showSnackbar()** trực tiếp trong body mỗi lần Compose recompose. Dùng một coroutine có lifecycle phù hợp, thường bắt đầu từ sự kiện người dùng hoặc effect được quản lý.

~~~kotlin
@Composable
fun SaveReportAction(
    onSave: suspend () -> Boolean
) {
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) }
    ) { innerPadding ->
        Button(
            modifier = Modifier.padding(innerPadding),
            onClick = {
                scope.launch {
                    val success = try {
                        onSave()
                    } catch (_: Exception) {
                        false
                    }

                    snackbar.showSnackbar(
                        if (success) "Đã lưu trên thiết bị"
                        else "Lưu thất bại"
                    )
                }
            }
        ) {
            Text("Lưu biên bản")
        }
    }
}
~~~

Đây là ví dụ **giao diện gọi một hàm suspend**; không tự đảm bảo lưu bền vững. **onSave** chỉ được trả **true** nếu repository thực sự cam kết thành công. Khi Composable rời composition, scope sự kiện có thể bị hủy; công việc lưu quan trọng phải có owner thích hợp ở ViewModel/repository và chính sách bảo đảm dữ liệu, không trông chờ scope giao diện sống mãi.

## 7. LazyColumn, khóa ổn định và dữ liệu danh sách

**LazyColumn** là layout hiển thị danh sách theo nhu cầu, thích hợp cho nhiều item. Các item chỉ được compose/đo khi cần cho vùng hiển thị và các hoạt động prefetch/cache của framework, thay vì bắt buộc tạo tất cả item giống Column đơn giản.

### 7.1. Danh sách cơ bản có key

~~~kotlin
data class ReportRowUi(
    val id: String,
    val title: String,
    val pending: Boolean
)

@Composable
fun ReportRows(
    reports: List<ReportRowUi>,
    onReportClick: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp),
        contentPadding = PaddingValues(16.dp)
    ) {
        items(
            items = reports,
            key = { report -> report.id }
        ) { report ->
            ReportCard(
                report = ReportCardModel(
                    id = report.id,
                    title = report.title,
                    pending = report.pending
                ),
                onClick = onReportClick,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
~~~

**key** dùng để gắn identity ổn định cho mỗi item khi danh sách được cập nhật. Nếu dùng **vị trí/index** làm identity rồi chèn một phần tử vào đầu danh sách, state gắn với vị trí có thể bị quy về item khác; animation, scroll hoặc trạng thái nội bộ có thể sai. Nên dùng **ID nghiệp vụ ổn định và duy nhất**.

### 7.2. Một key tốt cần đạt điều gì?

| Tình huống | Key nên dùng | Không nên dùng |
| --- | --- | --- |
| Biên bản có ID ổn định từ database | report.id | Index vị trí trong danh sách đang lọc/sắp xếp. |
| Draft chưa có server ID | UUID/local ID được tạo và lưu một lần khi draft ra đời. | Random UUID mới mỗi lần recomposition. |
| Dữ liệu trùng ID do bug | Sửa mô hình định danh dữ liệu. | Nối bừa vị trí vào ID chỉ để bỏ cảnh báo, nếu identity cần ổn định qua sắp xếp. |
| Danh sách có nhiều loại item | ID kèm namespace loại khi cần duy nhất trong cùng danh sách. | Text hiển thị có thể trùng hoặc được dịch. |

Keys phải phù hợp với các ràng buộc của Lazy layout và state restoration; không nên đưa object không thể lưu/phục hồi theo môi trường mặc định vào key nếu cần giữ scroll/state qua recreation.

### 7.3. Header, trạng thái rỗng và footer trong cùng danh sách

~~~kotlin
LazyColumn(
    modifier = Modifier.fillMaxSize(),
    contentPadding = PaddingValues(16.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp)
) {
    item(key = "heading") {
        Text("Các biên bản", style = MaterialTheme.typography.titleLarge)
    }

    if (reports.isEmpty()) {
        item(key = "empty") {
            Text("Chưa có biên bản phù hợp")
        }
    } else {
        items(reports, key = { "report:" + it.id }) { report ->
            ReportCard(
                report = report,
                onClick = onReportClick
            )
        }
    }
}
~~~

Một danh sách có **header, empty state và rows** thường dễ quản lý hơn cách đặt một LazyColumn bên trong Column.verticalScroll. Nếu danh sách có các loại nội dung khác nhau, có thể cân nhắc **contentType** để giúp Compose sử dụng lại cấu trúc item hiệu quả hơn khi thích hợp.

### 7.4. Nhớ vị trí cuộn và thay đổi bộ lọc

~~~kotlin
val listState = rememberLazyListState()

LazyColumn(state = listState) {
    items(reports, key = { it.id }) { report ->
        ReportCard(report = report, onClick = onReportClick)
    }
}
~~~

**rememberLazyListState()** quản lý vị trí cuộn trong composition, có cơ chế saver phù hợp với các điều kiện restore được framework hỗ trợ. Khi bộ lọc thay đổi, vị trí cuộn cũ có thể không còn hợp lý; nếu muốn đưa người dùng về đầu danh sách, hãy làm điều đó qua **event/effect có chủ đích**, không gọi scrollToItem trực tiếp trong body.

Ví dụ:

~~~kotlin
LaunchedEffect(selectedFilter) {
    listState.scrollToItem(0)
}
~~~

Effect này có thể chạy khi Composable được đưa vào composition và khi **selectedFilter** đổi; cần cân nhắc liệu lần khởi tạo có nên cuộn về đầu hay không nếu sản phẩm muốn giữ vị trí khi quay lại. Chọn **key theo ý nghĩa nghiệp vụ** và kiểm tra hành vi UX thực tế.

### 7.5. Với dữ liệu lớn nên làm gì?

Khi có hàng nghìn biên bản:

- Dữ liệu có thể được lấy qua **Paging** hoặc repository theo phạm vi cần hiển thị; LazyColumn chỉ giải quyết **layout**, không tự phân trang network/database.
- Tránh lưu một bản sao không giới hạn của toàn bộ danh sách và ảnh bitmap trong Composable state.
- Mỗi row nên nhận **UI model nhỏ**, không đồng thời query Room/API trực tiếp từ từng item.
- Ảnh nên được tải/giải mã theo kích thước cần dùng, có cache và chính sách huỷ phù hợp, qua thư viện hình ảnh hỗ trợ Compose nếu cần.
- Kiểm tra hiệu năng trên thiết bị thật với danh sách thực tế, cuộn nhanh và font scale lớn.

## 8. State hoisting, ViewModel và nguồn dữ liệu ngoại tuyến

**State hoisting** là cách đưa state lên nơi sở hữu phù hợp rồi truyền **giá trị + callback** xuống component con. Một nguyên tắc thường dùng: component nên nhận state tối thiểu cần vẽ và chỉ phát **ý định của người dùng**; ViewModel/use case/repository xử lý dữ liệu nghiệp vụ.

~~~mermaid
flowchart LR
    U["Người dùng"] --> C["Composable: ReportSearchField"]
    C -->|"onQueryChange"| V["ViewModel: UI state"]
    V --> R["Repository: dữ liệu nguồn"]
    R -->|"Flow từ Room / API"| V
    V -->|"StateFlow<UiState>"| C
~~~

### 8.1. Vì sao không lưu mọi thứ trong remember?

Một biến remember được quản lý trong composition và có thể bị mất khi vị trí composable rời cây hoặc Activity bị tạo lại. **rememberSaveable** phù hợp cho **UI state nhỏ có thể serializable/saveable** như từ khóa tìm kiếm. **ViewModel** có thể giữ state qua configuration change theo owner phù hợp nhưng không sống qua process death. **Room/tệp** là nơi dữ liệu nghiệp vụ như ảnh, biên bản và hàng đợi cần được lưu để phục hồi.

| Loại state | Ví dụ | Owner thường phù hợp |
| --- | --- | --- |
| Tương tác rất cục bộ | Đang mở tooltip, component tạm được chọn. | remember hoặc state cục bộ trong View. |
| UI state nhỏ cần khôi phục | Từ khóa tìm, tab/bộ lọc, một vài field ngắn. | rememberSaveable/SavedStateHandle tùy kiến trúc. |
| State màn hình và xử lý dữ liệu | Danh sách biên bản, loading/error, thao tác lưu. | ViewModel + StateFlow/đối tượng state tương đương. |
| Dữ liệu nghiệp vụ bền vững | Biên bản, đường dẫn ảnh đã lưu, hàng đợi đồng bộ. | Repository, Room, file storage, cơ chế persistence phù hợp. |
| Công việc cần thử lại sau UI biến mất | Gửi biên bản khi có mạng. | WorkManager/hàng đợi bền vững, không phải Composable effect. |

### 8.2. Ví dụ UiState bất biến

~~~kotlin
data class ReportListUiState(
    val query: String = "",
    val isLoading: Boolean = false,
    val reports: List<ReportCardModel> = emptyList(),
    val errorMessage: String? = null,
    val pendingCount: Int = 0
)
~~~

UI state nên biểu diễn **trạng thái hiện tại** chứ không trộn lẫn “lệnh điều hướng chỉ cần thực thi một lần” với trạng thái. Khi thay đổi dữ liệu, ưu tiên tạo **snapshot mới** và cập nhật StateFlow, tránh âm thầm sửa list mutable mà Compose không quan sát thay đổi.

### 8.3. ViewModel sở hữu state và sự kiện

Ví dụ cấu trúc tối giản không phụ thuộc database:

~~~kotlin
class ReportListViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(
        ReportListUiState(
            reports = listOf(
                ReportCardModel("R-101", "Kiểm tra van A-17", true),
                ReportCardModel("R-102", "Kiểm tra máy bơm", false)
            ),
            pendingCount = 1
        )
    )

    val uiState: StateFlow<ReportListUiState> =
        _uiState.asStateFlow()

    fun onQueryChange(value: String) {
        _uiState.update { current ->
            current.copy(query = value)
        }
    }
}
~~~

Đoạn này tạo dữ liệu **giả phục vụ thiết kế UI**. Trong app thật, repository phát dữ liệu từ Room hoặc nguồn có kiểm soát; ViewModel chuyển đổi thành UiState và xử lý trạng thái loading/error. Dùng **MutableStateFlow.update** giúp cập nhật theo giá trị hiện hành phù hợp khi có các tác nhân bất đồng bộ.

### 8.4. Collect theo lifecycle trong Compose

~~~kotlin
@Composable
fun ReportRoute(
    viewModel: ReportListViewModel,
    onReportClick: (String) -> Unit,
    onAddReport: () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    ReportListScreen(
        uiState = state,
        onSearchChange = viewModel::onQueryChange,
        onReportClick = onReportClick,
        onAddReport = onAddReport
    )
}
~~~

**collectAsStateWithLifecycle()** (thuộc Lifecycle Compose) giúp tránh collection không cần thiết khi UI không ở trạng thái lifecycle phù hợp. Với app đa nền tảng, cơ chế lifecycle-aware tương ứng phải được cấu hình theo framework/nền tảng. Nó **không tự lưu dữ liệu khi tiến trình bị kết thúc**; điều đó do repository/persistence đảm nhiệm.

Khi màn hình quay lại, StateFlow có thể phát **giá trị hiện tại**; không nên đặt lời gọi **gửi request, mở dialog hoặc điều hướng** tự động trong mọi lần UI nhận lại state nếu yêu cầu nghiệp vụ là chỉ một lần. Các side effect cần có owner và chính sách tiêu thụ rõ.

### 8.5. Quy trình lưu ngoại tuyến đúng ngữ nghĩa

~~~mermaid
flowchart TD
    A["UI: người dùng bấm Lưu"] --> B["ViewModel/use case kiểm tra dữ liệu"]
    B --> C["Repository lưu biên bản + ảnh trong storage thích hợp"]
    C --> D{"Commit thành công?"}
    D -->|Không| E["UI: hiển thị lỗi, giữ bản nháp"]
    D -->|Có| F["DB: Saved locally / Pending sync"]
    F --> G["StateFlow: UI hiển thị Chờ đồng bộ"]
    F --> H["WorkManager đọc hàng đợi khi đủ điều kiện"]
    H --> I{"Server xác nhận?"}
    I -->|Có| J["DB: Synced"]
    I -->|Lỗi| K["DB: vẫn Pending, retry theo chính sách"]
    J --> G
    K --> G
~~~

Compose chỉ **phản ánh trạng thái**; không thể xem một Toast/Snackbar do UI tự hiển thị là bằng chứng lưu hoặc đồng bộ thành công. Nếu ảnh từ camera đang ở URI tạm, tầng dữ liệu cần đảm bảo quyền/đường dẫn lưu và khả năng đọc sau khởi động lại trước khi báo đã lưu.

## 9. Ví dụ tổng hợp: một màn hình danh sách FieldNotes

Phần này kết hợp **MaterialTheme, Scaffold, TopAppBar, TextField, LazyColumn và ReportCard** vào một component màn hình tái sử dụng. Nó có đủ các trạng thái **loading, lỗi, rỗng và có dữ liệu**, nhưng chưa có database hay quyền camera; mục đích là xây kiến trúc UI rõ ràng để sau này kết nối ViewModel.

### 9.1. Hợp đồng màn hình

~~~kotlin
@Composable
fun ReportListScreen(
    uiState: ReportListUiState,
    onSearchChange: (String) -> Unit,
    onReportClick: (String) -> Unit,
    onAddReport: () -> Unit,
    modifier: Modifier = Modifier
) {
    val visibleReports = uiState.reports.filter { report ->
        report.title.contains(uiState.query, ignoreCase = true) ||
            report.id.contains(uiState.query, ignoreCase = true)
    }

    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("FieldNotes") }
            )
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onAddReport) {
                Icon(
                    imageVector = Icons.Default.Add,
                    contentDescription = "Tạo biên bản"
                )
            }
        }
    ) { innerPadding ->
        val contentPadding = PaddingValues(
            start = 16.dp,
            top = innerPadding.calculateTopPadding() + 12.dp,
            end = 16.dp,
            bottom = innerPadding.calculateBottomPadding() + 16.dp
        )

        if (uiState.isLoading) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = contentPadding,
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                item(key = "search") {
                    ReportSearchField(
                        query = uiState.query,
                        onQueryChange = onSearchChange,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("report-search")
                    )
                }

                item(key = "status") {
                    Text(
                        text = "Chờ đồng bộ: " + uiState.pendingCount,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }

                if (uiState.errorMessage != null) {
                    item(key = "error") {
                        Text(
                            text = uiState.errorMessage,
                            color = MaterialTheme.colorScheme.error
                        )
                    }
                }

                if (visibleReports.isEmpty()) {
                    item(key = "empty") {
                        Text(
                            text = "Không có biên bản phù hợp",
                            style = MaterialTheme.typography.bodyLarge
                        )
                    }
                } else {
                    items(
                        items = visibleReports,
                        key = { "report:" + it.id }
                    ) { report ->
                        ReportCard(
                            report = report,
                            onClick = onReportClick,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                }
            }
        }
    }
}
~~~

**Điều đang diễn ra:**

1. **ReportListScreen** chỉ nhận một **UI state snapshot** và ba callbacks; nó không tự tạo ViewModel hoặc biết database.
2. **visibleReports** được suy ra từ reports và query. Với danh sách nhỏ, lọc tại UI minh họa rất dễ hiểu; với danh sách lớn, search nên được triển khai trong ViewModel/repository với debounce và truy vấn phù hợp.
3. **Scaffold** cung cấp top bar, FAB và inner padding.
4. **LazyColumn** tạo header, trạng thái pending, lỗi và các row với **key ổn định**.
5. **onReportClick(id)** đưa ý định điều hướng cho nơi gọi; **onAddReport** đưa yêu cầu tạo biên bản lên router/owner.

Trong ví dụ, nếu **isLoading = true**, chỉ spinner được hiển thị ở vùng nội dung; tùy trải nghiệm sản phẩm, có thể muốn giữ danh sách cũ trong lúc đang refresh và hiển thị progress không chặn. **errorMessage** hiện cùng danh sách nếu có; trong sản phẩm thật, cần xác định rõ lỗi toàn màn hình và lỗi tải thêm dữ liệu khác nhau.

### 9.2. Preview không cần backend thật

~~~kotlin
@Preview(showBackground = true)
@Composable
private fun ReportListPreview() {
    FieldNotesTheme {
        ReportListScreen(
            uiState = ReportListUiState(
                reports = listOf(
                    ReportCardModel(
                        id = "R-101",
                        title = "Kiểm tra van A-17",
                        pending = true
                    ),
                    ReportCardModel(
                        id = "R-102",
                        title = "Kiểm tra máy bơm",
                        pending = false
                    )
                ),
                pendingCount = 1
            ),
            onSearchChange = {},
            onReportClick = {},
            onAddReport = {}
        )
    }
}
~~~

Preview dùng dữ liệu tĩnh để kiểm tra cấu trúc và theme nhanh. Trong Preview, callback rỗng **không có tác dụng nghiệp vụ**; đó là chủ ý của mẫu hiển thị. Test tương tác thực phải cung cấp callback có kiểm chứng và/hoặc kết nối ViewModel.

### 9.3. Preview nhiều trạng thái thay vì chỉ trạng thái đẹp

Nên tạo những bản Preview riêng:

| Preview | UiState nên tạo | Điều cần quan sát |
| --- | --- | --- |
| **Có dữ liệu** | Hai hoặc nhiều biên bản, trạng thái pending khác nhau. | Thẻ, khoảng cách, độ dài tiêu đề, độ tương phản. |
| **Rỗng** | reports trống, query rỗng. | Empty state có hữu ích, có lời kêu gọi tạo biên bản không? |
| **Không khớp tìm kiếm** | Có reports nhưng query không khớp. | Người dùng hiểu rằng đã lọc mà không có kết quả. |
| **Đang tải** | isLoading true. | Progress có rõ nghĩa; có mất nội dung cũ không? |
| **Lỗi** | errorMessage có giá trị. | Có thể đọc lỗi, retry hoặc tiếp tục nếu có cache không? |
| **Tiêu đề dài** | Chuỗi nhiều dòng. | Card không đè nút; hỗ trợ font lớn. |
| **Chế độ tối / font lớn** | Preview cấu hình night/font scale tương ứng. | Không cắt chữ, tương phản hợp lý. |

**Preview không thay thế chạy trên Android thật.** Một số khác biệt hệ thống như bàn phím, permission camera, quyền file, insets và hành vi vòng đời phải được kiểm tra trên emulator hoặc thiết bị phù hợp.

### 9.4. Tách screen và route

Mẫu chia tầng thông dụng:

~~~text
MainActivity
  └── Navigation / destination
       └── ReportRoute (nhận ViewModel, collect state)
            └── ReportListScreen (stateless UI)
                 ├── TopAppBar
                 ├── ReportSearchField
                 ├── Status / Empty / Loading
                 └── LazyColumn
                      └── ReportCard
~~~

**Route** chịu trách nhiệm kết nối lifecycle-aware state, event handler và điều hướng. **Screen** chỉ hiện UI; **component nhỏ** nhận dữ liệu và callback. Phân tách này thuận lợi cho Preview, kiểm thử và sửa giao diện mà không cần chạy database/API.

## 10. Bố cục thích ứng màn hình, cửa sổ và phông chữ

Ứng dụng Android chạy trên điện thoại, thiết bị gập, tablet hoặc ở chế độ nhiều cửa sổ. Giao diện khai báo không tự đảm bảo thích ứng chỉ vì dùng Row/Column: phải **thiết kế theo kích thước vùng khả dụng và cách người dùng tương tác**, không chỉ theo một model máy.

### 10.1. Chiều rộng cửa sổ quan trọng hơn loại thiết bị

**Window Size Classes** và các API thích ứng của Android giúp phân loại không gian màn hình hiện tại. Một tablet có thể chỉ cấp cửa sổ hẹp khi dùng multi-window; một thiết bị gập có thể thay đổi kích thước hoặc có vùng phân cách/hinge. Không nên hỏi đơn giản “có phải tablet không?” rồi cố định một layout.

| Không gian khả dụng | Gợi ý bố cục FieldNotes | Điều phải kiểm tra |
| --- | --- | --- |
| **Hẹp** | Danh sách → điều hướng sang chi tiết, một cột. | Nút chạm đủ lớn, nội dung cuộn, keyboard không che. |
| **Trung bình** | Danh sách rộng hơn hoặc bố cục hai vùng nếu đủ chỗ. | Tiêu đề dài, text scale, thay đổi chiều rộng liên tục. |
| **Rộng** | List-detail hai vùng đồng thời hoặc navigation rail theo thiết kế. | Trạng thái chọn, kích thước vùng chi tiết, hướng focus. |

Chọn breakpoint dựa trên trải nghiệm người dùng và API window size phù hợp, không xem một con số dp là quy tắc cố định cho mọi ứng dụng.

### 10.2. Ví dụ chuyển một cột / hai vùng

Ví dụ ngắn sử dụng **BoxWithConstraints** để giải thích ý tưởng; số **600.dp** chỉ là breakpoint giả định cho layout này:

~~~kotlin
@Composable
fun AdaptiveReports(
    reports: List<ReportCardModel>,
    onReportClick: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier = modifier.fillMaxSize()) {
        if (maxWidth < 600.dp) {
            ReportRows(
                reports = reports.map {
                    ReportRowUi(it.id, it.title, it.pending)
                },
                onReportClick = onReportClick,
                modifier = Modifier.fillMaxSize()
            )
        } else {
            Row(Modifier.fillMaxSize()) {
                ReportRows(
                    reports = reports.map {
                        ReportRowUi(it.id, it.title, it.pending)
                    },
                    onReportClick = onReportClick,
                    modifier = Modifier.weight(1f)
                )
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .padding(24.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Text("Chọn biên bản để xem chi tiết")
                }
            }
        }
    }
}
~~~

**Giới hạn mẫu:** vùng bên phải mới là placeholder; sản phẩm thật cần chọn reportID, tải chi tiết và giữ state hợp lý khi cửa sổ thu nhỏ/mở rộng. Mẫu còn dùng **map** để chuyển UI model cho mỗi lần bố cục; khi dữ liệu lớn hoặc tần suất cập nhật cao, nên chuẩn hóa một UI model hoặc memoization đúng ngữ cảnh để tránh chuyển đổi danh sách không cần thiết. Với UI production, nên xem xét các adaptive composables và API kích thước cửa sổ chính thức thay vì tự lắp mọi hành vi list-detail.

### 10.3. Dynamic Type, RTL và thay đổi cấu hình

Kiểm tra giao diện khi:

- Người dùng tăng **font scale** trong Settings, tiêu đề/trạng thái dài thành nhiều dòng.
- Hệ thống thay đổi hướng hiển thị hoặc ngôn ngữ; với locale RTL, **start/end** khác với left/right.
- Cửa sổ đổi kích thước khi kéo trong multi-window.
- Bàn phím hiện hoặc ẩn, đặc biệt với biểu mẫu dài và nút Lưu ở cuối.
- Thiết bị xoay; danh sách/cuộn và điều hướng cần giữ state phù hợp.

Các API Compose như **Arrangement.Start**, **Alignment.Start** và **PaddingValues(start/end)** thường phù hợp hơn hardcode left/right trong giao diện hỗ trợ cả hai hướng ngôn ngữ. Với thông tin hiển thị bằng tiếng Việt, vẫn cần xem xét tiếng Anh và những locale được sản phẩm hỗ trợ khi phát hành.

### 10.4. Nội dung dài, overflow và cuộn lồng nhau

Một component hiển thị tốt ở font mặc định có thể **tràn hoặc cắt chữ** trên màn hình nhỏ. Không ép **maxLines = 1** và **TextOverflow.Ellipsis** cho mọi nhãn quan trọng. Với trạng thái có tác động nghiệp vụ như “Lưu thất bại”, cần bảo đảm người dùng vẫn hiểu ý nghĩa và có đường xử lý phù hợp.

Khi bố trí biểu mẫu, có thể dùng **Column.verticalScroll** nếu số trường ít và có chiều cao được ràng buộc. Khi có danh sách hàng động, dùng **LazyColumn** để kết hợp header, trường nhập và các item. Tránh nhiều vùng cuộn cùng trục không có ràng buộc kích thước rõ ràng.

## 11. Accessibility: giao diện có thể sử dụng, không chỉ đẹp

Jetpack Compose hỗ trợ **semantics** để các dịch vụ trợ năng như TalkBack hiểu cấu trúc và ý nghĩa của component. Một icon hoặc màu sắc mà người dùng nhìn thấy không tự truyền đầy đủ thông tin cho người dùng dùng screen reader.

### 11.1. Content description và nhãn có nghĩa

~~~kotlin
IconButton(onClick = onOpenSettings) {
    Icon(
        imageVector = Icons.Default.Settings,
        contentDescription = "Mở cài đặt"
    )
}
~~~

Nếu một icon **chỉ trang trí** cạnh một Text đã diễn đạt đầy đủ ý nghĩa, có thể dùng **contentDescription = null** để tránh đọc lặp. Với icon là phương tiện duy nhất để thể hiện hành động, phải cung cấp mô tả dễ hiểu.

### 11.2. Không chỉ dựa vào màu

Sai: trạng thái đồng bộ chỉ phân biệt bằng chấm **xanh/đỏ**, không có nhãn.

Tốt hơn: kèm nhãn **Đã đồng bộ**, **Chờ đồng bộ**, **Đồng bộ thất bại**, có màu/biểu tượng như tín hiệu bổ sung. Khi người dùng tắt màu hoặc có hạn chế thị giác màu, trạng thái vẫn có thể nhận ra.

Một trạng thái “Đã lưu” còn phải **đúng sự thật nghiệp vụ**; accessibility không giải quyết được nếu giao diện báo thành công trước khi dữ liệu được commit.

### 11.3. Semantics trong component tổng hợp

~~~kotlin
@Composable
fun SyncStatusRow(
    pendingCount: Int,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.semantics(mergeDescendants = true) {},
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = Icons.Default.Info,
            contentDescription = null
        )
        Spacer(Modifier.width(8.dp))
        Text("Có " + pendingCount + " biên bản chờ đồng bộ")
    }
}
~~~

Việc **mergeDescendants** có thể giúp nhóm một icon trang trí và text thành một node semantics dễ hiểu. Nhưng nếu bên trong có nhiều **nút tương tác độc lập**, không nên ép gộp tất cả và làm mất khả năng truy cập từng control. Các component Material đã hỗ trợ semantics, nên kiểm tra **merged/unmerged semantics tree** trong Compose UI Test khi kết quả không như dự đoán.

### 11.4. Focus, kích thước chạm và trạng thái loading

- Chạm: vùng nhấn cần đủ lớn và không bị một overlay vô tình che. Dùng **Button/IconButton/FloatingActionButton** thích hợp và kiểm tra touch target thực.
- Focus: bàn phím phần cứng, Switch Access và TalkBack cần thứ tự hợp lý; trong form dài có thể cần **focusRequester** và hành vi IME để chuyển trường.
- Loading: nếu cần thông báo tiến độ cho dịch vụ trợ năng, cung cấp trạng thái/semantics hoặc thông điệp có nghĩa; đừng hiện spinner im lặng mãi.
- Error: thông điệp lỗi nên gần trường liên quan, có cách sửa và không chỉ dùng viền đỏ.
- Text scale: thử cỡ chữ lớn; ưu tiên bố cục co giãn và cho phép cuộn thay vì clip.

Các thuộc tính semantics và cơ chế accessibility cụ thể có thể thay đổi theo phiên bản Compose/Material. Bên cạnh unit/UI test, vẫn cần **thử TalkBack trên thiết bị** và kiểm tra thông báo được đọc đúng như ý định.

## 12. Preview, Compose UI Test và kiểm thử trên thiết bị thật

**Preview** giúp kiểm tra giao diện nhanh ngay trong IDE, còn **Compose UI Test** giúp kiểm tra hành vi tương tác với cây semantics theo một kịch bản. Cả hai không thay thế kiểm thử tích hợp với database, quyền camera, Android lifecycle hoặc thiết bị có cấu hình thực.

### 12.1. Phân loại các lớp kiểm thử

| Loại kiểm thử | Nội dung phù hợp | Không tự chứng minh |
| --- | --- | --- |
| **@Preview** | Bố cục, theme, trạng thái rỗng/lỗi, kích thước màn hình và font. | Callback được kết nối thật với repository; tác vụ lưu thành công. |
| **Unit test** | Hàm lọc dữ liệu, xác thực form, chuyển đổi domain model sang UiState, xử lý event của ViewModel. | Hit target, bố cục thực, insets hoặc quyền hệ điều hành. |
| **Compose UI Test** | Người dùng có thể nhập, bấm, đọc trạng thái, tìm node semantics, tương tác với danh sách. | Máy chủ thực đã nhận dữ liệu khi test dùng fake callback. |
| **Integration test** | ViewModel/repository/Room, điều hướng, lưu cục bộ, retry và trạng thái UI. | Tất cả trường hợp thiếu RAM hay background restriction trên từng thiết bị. |
| **Kiểm thử trên thiết bị thật** | Camera, permission, offline, pin/bộ nhớ, TalkBack, bàn phím, đa cửa sổ, hiệu năng. | Mọi trường hợp hiếm hoặc mọi model máy; cần ma trận thiết bị hợp lý. |

### 12.2. testTag và semantics

Compose UI Test dựa trên **semantics tree**, không dựa vào việc dò trực tiếp Android View ID theo mô hình XML truyền thống. Một node có thể bị merge với cha hoặc ẩn trong cây semantics đã gộp; việc kiểm tra sẽ khác tùy selector.

Trong màn hình mẫu ở mục 9, ô tìm kiếm được gắn:

~~~kotlin
modifier = Modifier
    .fillMaxWidth()
    .testTag("report-search")
~~~

**testTag** hữu ích cho node quan trọng nhưng không nên dùng để che giấu lỗi accessibility. Nếu một nút chỉ có tag mà không có tên dễ đọc, test có thể PASS trong khi TalkBack vẫn không mô tả được hành động. Ưu tiên truy vấn theo text/contentDescription/role khi chúng mang ý nghĩa người dùng; dùng tag khi selector ổn định là cần thiết.

### 12.3. Ví dụ Compose UI Test cho tìm kiếm

Ví dụ Android instrumented test với **createComposeRule()** và một màn hình dùng state hoisting:

~~~kotlin
class ReportSearchTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun filteringShowsEmptyState() {
        composeRule.setContent {
            var state by remember {
                mutableStateOf(
                    ReportListUiState(
                        reports = listOf(
                            ReportCardModel(
                                id = "R-101",
                                title = "Kiểm tra van A-17",
                                pending = true
                            )
                        ),
                        pendingCount = 1
                    )
                )
            }

            FieldNotesTheme {
                ReportListScreen(
                    uiState = state,
                    onSearchChange = { newValue ->
                        state = state.copy(query = newValue)
                    },
                    onReportClick = {},
                    onAddReport = {}
                )
            }
        }

        composeRule.onNodeWithTag("report-search")
            .performTextInput("khong-co-trong-danh-sach")

        composeRule.onNodeWithText("Không có biên bản phù hợp")
            .assertIsDisplayed()
    }
}
~~~

**Đây là mẫu kiểm thử Compose**: cần các import JUnit, AndroidX Compose testing, Material 3 và mã component được kiểm thử trong cùng module/test source set. Test kiểm tra một thay đổi **UI state cục bộ** dẫn tới empty state; nó không kiểm tra một tìm kiếm từ server hoặc Room. Để kiểm tra luồng dữ liệu thật, dùng test repository/integration riêng.

### 12.4. Test sự kiện bấm thẻ

Một test khác có thể dùng **ReportCard** với callback ghi nhận ID. Ví dụ khái niệm:

~~~kotlin
@Test
fun reportCardSendsCorrectId() {
    var clickedId: String? = null

    composeRule.setContent {
        FieldNotesTheme {
            ReportCard(
                report = ReportCardModel(
                    id = "R-101",
                    title = "Kiểm tra van A-17",
                    pending = true
                ),
                onClick = { clickedId = it }
            )
        }
    }

    composeRule.onNodeWithText("Kiểm tra van A-17")
        .performClick()

    composeRule.runOnIdle {
        assertEquals("R-101", clickedId)
    }
}
~~~

Ở một số phiên bản cấu trúc semantics, Text bên trong Card có thể được gộp vào node clickable của cha. Nếu selector không tìm được node click phù hợp, kiểm tra **semantics tree** và đặt testTag trên **Card** có chủ đích, thay vì sửa production code để ép riêng Text thành clickable. Một UI test cần xác nhận hành động xuất phát từ đúng vùng người dùng sẽ bấm.

### 12.5. Ma trận thiết bị và thay đổi cấu hình

| Tình huống | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Điện thoại hẹp | Preview/emulator/thiết bị cỡ nhỏ. | Text không bị cắt nghiêm trọng, nút vẫn bấm được. |
| Tablet/multi-window | Thu nhỏ/mở rộng cửa sổ. | Bố cục chuyển theo vùng khả dụng, state điều hướng hợp lý. |
| Font scale lớn | Tăng cỡ chữ trong hệ điều hành. | Nhãn trạng thái, lỗi và nút quan trọng vẫn đọc được. |
| Chế độ tối | Chuyển theme. | Contrast đủ và icon/trạng thái không bị mất nghĩa. |
| TalkBack | Mở screen reader trên máy thật. | Nhãn, thứ tự focus, mô tả nút và trạng thái đúng. |
| Mất mạng | Tắt mạng phù hợp, nhập và lưu thử. | UI phản ánh **đã lưu cục bộ** chỉ khi storage xác nhận, chờ sync. |
| Activity recreation | Xoay hoặc dùng test recreate. | UI state được bảo toàn đúng mức, không kích hoạt gửi lặp. |
| Process death được kiểm soát | Đưa app nền, tạo tình huống process kết thúc phù hợp rồi khôi phục. | Biên bản đã commit vẫn tồn tại, không dựa vào Composable remember. |
| Camera bị từ chối | Từ chối/thu hồi quyền camera. | Không crash; UI giải thích và có đường phục hồi phù hợp. |

**Không đánh đồng** xoay màn hình, bật tùy chọn **Don't keep activities**, force stop và process death do hệ thống. Mỗi trường hợp kiểm tra những khía cạnh khác nhau của vòng đời.

## 13. Recomposition, hiệu năng và quản lý side effect

Giao diện khai báo thuận tiện, nhưng một màn hình Compose kém tổ chức vẫn có thể giật, tốn bộ nhớ hoặc gửi tác vụ trùng. Cần hiểu khi nào recomposition là **bình thường** và khi nào một side effect bị đặt sai.

### 13.1. Recomposition không tự đồng nghĩa với lỗi hiệu năng

Khi người dùng nhập từng ký tự, TextField cần cập nhật; một số Composable sẽ recompose. Việc thấy nhiều lần recompose trong tooling **không đủ** để kết luận app chậm. Cần đo **frame time, jank, allocation, hoạt động trên main thread và số thành phần cần thực sự cập nhật** trong tình huống cụ thể.

| Triệu chứng | Nguồn nguyên nhân có thể | Bước điều tra |
| --- | --- | --- |
| Gõ text bị giật | Lọc một danh sách rất lớn trên main thread mỗi ký tự. | Đo công việc lọc; chuyển truy vấn sang ViewModel/repository, debounce khi hợp lý. |
| Cuộn LazyColumn chậm | Item phức tạp, decode ảnh lớn, key thiếu ổn định, side effect trong row. | Profile scroll trên thiết bị thật, xem item composition và image loading. |
| Cả màn hình cập nhật quá rộng | State được truyền quá rộng, có nhiều đọc state không cần thiết. | Xem thành phần nào đọc state; tách component theo dữ liệu cần vẽ. |
| API được gọi nhiều lần | Gọi API trong body hoặc effect key đổi ngoài dự kiến. | Log event/effect key/request ID, kiểm tra owner. |
| Leak sau khi rời màn hình | Listener/Task giữ Context hoặc View; Dispose thiếu. | LeakCanary/heap trace và vòng đời effect. |

### 13.2. Side effect phải có phạm vi và key rõ

| API | Mục đích thường gặp | Không nên dùng để |
| --- | --- | --- |
| **LaunchedEffect(key)** | Coroutine gắn với một Composable/key, ví dụ animation hoặc scroll khi bộ lọc đổi. | Bảo đảm upload tồn tại sau khi UI bị hủy; gửi request “đúng một lần toàn ứng dụng”. |
| **DisposableEffect(key)** | Đăng ký listener/callback rồi giải phóng trong onDispose. | Đăng ký mà không hủy, hoặc giữ Activity cũ trong singleton. |
| **rememberCoroutineScope()** | Khởi chạy coroutine bởi sự kiện UI trong lifecycle composition. | Tạo hàng đợi mạng bền vững không phụ thuộc màn hình. |
| **SideEffect** | Đồng bộ một giá trị Compose đã commit tới object bên ngoài theo hợp đồng phù hợp. | Gọi API không idempotent sau mọi composition. |
| **derivedStateOf** | Suy ra một state ít thay đổi hơn từ state đọc rất thường xuyên, khi việc giảm cập nhật có ích. | Bao bọc mọi phép tính nhỏ không cần thiết, gây phức tạp và overhead. |
| **rememberUpdatedState** | Cấp giá trị callback/state mới nhất cho effect lâu sống mà không buộc restart vì callback đổi. | Che đi key thực sự phải restart khi ý nghĩa effect thay đổi. |

Ví dụ không nên:

~~~kotlin
@Composable
fun BadSyncScreen(viewModel: SyncViewModel) {
    // Sai: body có thể được gọi lại; mỗi lần gọi lại có thể enqueue.
    viewModel.enqueueUpload()
    Text("Đang đồng bộ")
}
~~~

Mẫu kiến trúc tốt hơn là đưa **lệnh enqueue** vào một **event handler/use case** rõ ràng:

~~~kotlin
@Composable
fun SyncAction(
    isQueued: Boolean,
    onRequestSync: () -> Unit
) {
    Button(
        onClick = onRequestSync,
        enabled = !isQueued
    ) {
        Text(if (isQueued) "Đã xếp hàng" else "Đồng bộ")
    }
}
~~~

Đây mới là giải pháp ở tầng UI: **disable nút** không thay thế quy tắc chống gửi trùng trong repository/server. WorkManager có thể thực hiện retry; cần **request ID ổn định, trạng thái pending bền vững và idempotency**.

### 13.3. Derived state và tối ưu có chọn lọc

Trong một danh sách cuộn, nếu chỉ cần biết **người dùng đã cuộn qua item đầu tiên hay chưa**, derivedStateOf có thể giúp không buộc những vùng UI phụ thuộc trạng thái thay đổi liên tục theo từng pixel cuộn:

~~~kotlin
@Composable
fun ScrollToTopControl(
    listState: LazyListState,
    onClick: () -> Unit
) {
    val showButton by remember(listState) {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }

    if (showButton) {
        TextButton(onClick = onClick) {
            Text("Lên đầu danh sách")
        }
    }
}
~~~

Trong ví dụ này, **showButton** là boolean có thể thay đổi ít thường xuyên hơn firstVisibleItemScrollOffset. Không nhất thiết cần derivedStateOf cho một hàm lọc danh sách nhỏ chỉ thay đổi khi query đổi; cần **profile trước khi tối ưu**.

### 13.4. Stability và dữ liệu mutable

Compose có những tối ưu liên quan đến **stability** và việc bỏ qua một số lần thực thi khi input không thay đổi theo cơ chế compiler/runtime. Để tránh lỗi logic và thuận lợi cho tối ưu:

- Dùng **UI model bất biến**, tạo snapshot mới khi dữ liệu đổi.
- Không âm thầm sửa một **MutableList** rồi mong mọi Composable phát hiện nếu list không được Compose state quan sát.
- Giữ ID/key của danh sách ổn định, không tạo random key trong body.
- Không tạo object cực lớn hoặc xử lý I/O trong mỗi lần composition.
- Tách component theo trách nhiệm và phạm vi state, không tách quá mức chỉ để tăng số hàm.

**Không tự khẳng định một data class là “stable” trong mọi trường hợp chỉ vì dùng val.** Stability còn phụ thuộc kiểu thuộc tính, container, compiler và cấu hình. Chỉ dùng annotation hoặc kỹ thuật tối ưu stability sau khi hiểu hợp đồng bất biến và có số đo rõ ràng.

### 13.5. Animation và chuyển trạng thái có ý nghĩa

Compose cung cấp các API animation như **AnimatedVisibility**, **animate*AsState**, **updateTransition** tùy nhu cầu. Nên ưu tiên animation phản ánh trạng thái có nghĩa: ví dụ một banner lỗi xuất hiện, một badge thay đổi trạng thái hoặc một panel chi tiết được mở.

Đừng dùng animation để che giấu việc một request được gửi lại hoặc trạng thái nhảy giữa pending/synced sai. Khi kiểm thử, cần cân nhắc animation clock và idling behavior của Compose UI Test; test nên chờ trạng thái kết thúc theo cơ chế framework thay vì dùng sleep tùy tiện.

## 14. Tích hợp phần cứng, vòng đời và tác vụ nền từ UI khai báo

Compose xây lớp tương tác; **Android SDK** quyết định quyền camera, Activity Result API, lưu trữ, foreground/background và các giới hạn hệ điều hành. Trong mô hình native, UI phát yêu cầu rồi quan sát kết quả; không nên để một Composable trực tiếp sở hữu mọi tài nguyên kéo dài.

### 14.1. Quyền và Activity Result API

Ví dụ minh họa launcher xin quyền camera cho một nút:

~~~kotlin
@Composable
fun CameraPermissionAction(
    onCameraReady: () -> Unit
) {
    val context = LocalContext.current
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            onCameraReady()
        }
    }

    Button(
        onClick = {
            val granted = ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.CAMERA
            ) == PackageManager.PERMISSION_GRANTED

            if (granted) {
                onCameraReady()
            } else {
                launcher.launch(Manifest.permission.CAMERA)
            }
        }
    ) {
        Text("Mở camera")
    }
}
~~~

**Điều kiện:** app thật cần cấu hình quyền và hành vi sử dụng camera theo API đã chọn, import AndroidX Activity Compose/ContextCompat và xử lý trường hợp **từ chối**, **không nên hỏi lại**, hoặc phải mở Settings theo hướng dẫn Android. Với một số API chụp/chọn ảnh do hệ thống cung cấp, yêu cầu quyền có thể khác với ví dụ tự truy cập camera; **không xin CAMERA nếu tính năng không cần quyền đó**. Callback trên chỉ báo “đã được cho phép”, chưa mở camera, chưa lưu ảnh và chưa xử lý URI.

### 14.2. Vòng đời Activity và state của Compose

Khi người dùng xoay máy hoặc Activity được hệ thống tạo lại:

- UI state nhỏ có thể được giữ qua **rememberSaveable** hoặc SavedStateHandle khi điều kiện lưu/phục hồi phù hợp.
- **ViewModel** có thể giữ UI state qua configuration change theo owner, nhưng **không sống qua process death**.
- Dữ liệu quan trọng như biên bản, ảnh và hàng đợi cần được ghi vào **Room/tệp** phù hợp.
- Một **LaunchedEffect** có thể bị hủy và chạy lại khi composition được tạo lại; không dùng nó làm cơ chế duy nhất để gửi biên bản.

### 14.3. Công việc nền không thuộc vòng đời Composable

**WorkManager** thường phù hợp cho tác vụ cần lập lịch bền vững và có thể hoãn, như đồng bộ hàng đợi sau khi có mạng. UI chỉ cung cấp thao tác yêu cầu gửi và quan sát trạng thái repository.

~~~text
Composable -> onSyncClick
          -> ViewModel / use case
          -> Room: lưu ý định gửi với requestId bền vững
          -> WorkManager: lên lịch phù hợp
          -> Worker: đọc hàng đợi, thử gửi khi được hệ thống cho phép
          -> Room: cập nhật sau xác nhận từ máy chủ
          -> StateFlow: UI hiển thị trạng thái mới
~~~

**WorkManager không bảo đảm gửi chính xác một thời điểm** và request có thể bị retry. Cần xử lý timeout, idempotency phía server và trạng thái còn pending sau khi app khởi chạy lại. Nếu Android yêu cầu kiểu foreground service hoặc quyền bổ sung theo loại công việc, phải kiểm tra giới hạn SDK/OS mục tiêu; Compose không thay thế những điều kiện đó.

### 14.4. Không phụ thuộc một Activity để giữ resource dùng chung

Một singleton giữ **Activity**, View hoặc callback giao diện có thể gây memory leak sau recreation. Với repository và dịch vụ cần tồn tại trong phạm vi process, sử dụng dependency injection và context phù hợp; những callback gắn với View cần có cleanup/lifecycle owner chính xác. Trong Compose, **DisposableEffect** hữu ích khi phải đăng ký listener trong lúc component hiện diện, nhưng dữ liệu bền vững không nên nằm độc quyền trong một listener của Composable.

## 15. Đối chiếu Compose với SwiftUI, Flutter và React Native

Giao diện khai báo đã trở thành hướng tiếp cận phổ biến trong phát triển di động, nhưng sự tương đồng về cú pháp không xóa được những khác biệt hệ điều hành. Khi chọn một giải pháp đa nền tảng, cần so sánh cả **khả năng tái sử dụng UI**, **SDK gốc**, **vòng đời**, **quyền**, **plugin** và **công cụ kiểm thử/phát hành**.

| Tiêu chí | Jetpack Compose | SwiftUI | Flutter | React Native |
| --- | --- | --- | --- | --- |
| **Ngôn ngữ thường dùng** | Kotlin. | Swift. | Dart. | JavaScript/TypeScript. |
| **Hệ sinh thái chính** | Android và AndroidX; còn có các hướng Compose Multiplatform riêng. | Các nền tảng Apple, tích hợp UIKit/AppKit khi cần. | Framework Flutter và engine; có host native Android/iOS. | React và runtime/native platform integration. |
| **Mô hình UI** | @Composable, state, Modifier, layout composables. | View, property wrappers, modifiers, stacks. | Widget tree, build và layout constraints. | React components, props/state/hooks, native components. |
| **Layout thường dùng** | Row, Column, Box, LazyColumn, Scaffold. | HStack, VStack, ZStack, List, NavigationStack. | Row, Column, Stack, ListView, Scaffold. | View + flexbox và các thành phần scroll/list. |
| **Phối hợp với vòng đời** | Activity/Fragment, Lifecycle, ViewModel và Android APIs. | App/Scene, UIKit lifecycle, state và Apple APIs. | Widget lifecycle cộng lifecycle từ host native/plugin. | React lifecycle/hooks cộng AppState/native modules. |
| **Quyền/camera/tác vụ nền** | Android SDK hoặc thư viện Android thích hợp. | iOS SDK và framework Apple. | Plugin/native bridge vẫn phải tuân thủ Android/iOS. | Native modules vẫn phải tuân thủ Android/iOS. |
| **Kiểm thử** | Compose UI Test, AndroidX Test, Android Studio tooling. | XCTest/SwiftUI previews và công cụ Apple. | Flutter testing và kiểm thử host native khi cần. | React testing, E2E và kiểm thử native khi cần. |

**Không nên chọn framework chỉ vì Row/Column hoặc View/Widget trông giống nhau.** Nếu sản phẩm phụ thuộc camera, offline database, quyền nền, Bluetooth và phát hành trên cả Android lẫn iOS, cần đánh giá **plugin maturity**, tích hợp native, kích thước đội ngũ, yêu cầu bảo trì và khả năng test từng hệ điều hành.

Jetpack Compose có ưu thế tự nhiên khi phát triển **Android native** với Kotlin và AndroidX. Nếu cả Android/iOS phải có UI native riêng và dùng đầy đủ đặc trưng từng nền tảng, có thể chọn Compose cho Android và SwiftUI cho iOS. Nếu cần chia sẻ nhiều giao diện, Flutter/React Native hoặc Compose Multiplatform có thể đáng cân nhắc, nhưng **bản iOS vẫn phải kiểm tra trên iPhone và bản Android vẫn phải kiểm tra trên điện thoại Android thật**.

### 15.1. Component chung và platform-specific code

Một component như **ReportCard** thể hiện tiêu đề, trạng thái và callback có thể tồn tại với ý tưởng tương tự trên nhiều framework. Tuy nhiên:

- Android có **Material 3, WindowInsets, TalkBack, Back navigation, runtime permissions** riêng.
- iOS có **Human Interface Guidelines, safe area, VoiceOver, scene lifecycle và privacy usage descriptions** riêng.
- Một plugin camera hoặc file picker đa nền tảng có thể cung cấp giao diện chung, nhưng luồng permission và quyền truy cập URI/tệp của Android vẫn khác iOS.
- Khi đồng bộ dữ liệu ngoại tuyến, scheduler theo hệ điều hành mới quyết định điều kiện công việc có thể chạy; **UI khai báo không làm nền tảng chạy nền vô hạn**.

Nếu thiết kế hệ thống chia sẻ code, hãy tách **business model, repository contract và UI state** đủ rõ để các lớp UI vẫn có thể hiển thị thông tin nhất quán và xử lý lỗi theo ngôn ngữ thiết kế của từng nền tảng.

## 16. Bài thực hành: hoàn thiện giao diện biên bản ngoại tuyến

**Bối cảnh giả định:** Đội đang tạo màn hình danh sách cho FieldNotes bằng Jetpack Compose. Trước khi backend thật sẵn sàng, repository giả lập có hai biên bản:

| ID | Tiêu đề | Trạng thái ban đầu |
| --- | --- | --- |
| **R-101** | Kiểm tra van A-17 | **Chờ đồng bộ** |
| **R-102** | Kiểm tra máy bơm | **Đã đồng bộ** |

Màn hình cần ô tìm kiếm, số biên bản pending, danh sách thẻ có thể bấm, nút tạo mới và thông điệp phù hợp với trường hợp rỗng/lỗi. Sau đó sẽ mở rộng cho luồng nhập biên bản có **hai ảnh thử nghiệm** khi mạng không khả dụng; đây là dữ liệu bài tập, không phải sản phẩm đã được triển khai.

### 16.1. Nhiệm vụ A — Thiết kế component

Viết hoặc hoàn thiện các Composable:

1. **ReportStatusBadge**: nhận trạng thái, hiển thị cả chữ và tín hiệu màu theo theme, không dựa duy nhất vào màu.
2. **ReportCard**: nhận ReportCardModel, Modifier và callback onClick(reportID); có nhãn đọc được bằng TalkBack.
3. **ReportSearchField**: stateless, nhận query và onQueryChange, có trạng thái lỗi nếu tìm kiếm không hợp lệ theo quy tắc của nhóm.
4. **ReportEmptyState**: giải thích không có biên bản hoặc không khớp bộ lọc; tùy ngữ cảnh có thể có nút Tạo mới.
5. **ReportListScreen**: dùng Scaffold và LazyColumn, có thể Preview độc lập.

Với mỗi component, ghi rõ **state nào thuộc component, state nào được hoist lên cha** và vì sao.

### 16.2. Nhiệm vụ B — Bố cục và Modifier

Tạo một màn hình hẹp có **một cột**, một màn hình rộng có **danh sách và vùng chi tiết**. Giải thích:

- Vì sao trong thẻ có thể dùng **Row** với tiêu đề weight(1f) và trạng thái.
- Thứ tự **background, padding, clickable** ảnh hưởng vùng được tô và vùng tương tác như thế nào.
- Vì sao không lồng LazyColumn không giới hạn chiều cao trong Column.verticalScroll.
- Cách tránh **Scaffold padding** và **WindowInsets** bị tính hai lần.
- Cách bố cục thích ứng khi tăng font scale và thay đổi kích thước cửa sổ.

### 16.3. Nhiệm vụ C — State và sự kiện

Thiết kế một **ReportListUiState** bất biến cùng các callback **onQueryChange**, **onReportClick** và **onAddReport**. Sử dụng dữ liệu giả cho Preview và ViewModel cho màn hình chạy thật.

Với những trạng thái sau, ghi nơi lưu phù hợp:

| Trạng thái | Phạm vi người học cần đề xuất |
| --- | --- |
| Từ khóa tìm kiếm ngắn. | rememberSaveable hoặc SavedStateHandle theo nhu cầu? |
| Vị trí cuộn danh sách. | LazyListState và cơ chế lưu/khôi phục tương ứng? |
| Biên bản R-101 và đường dẫn hai ảnh đã lưu. | Repository/Room/tệp hay remember? |
| Số bản ghi đang chờ gửi. | Nguồn dữ liệu bền vững, ViewModel hay đếm cục bộ theo click? |
| Trạng thái mở sheet chụp ảnh. | State UI theo màn hình và quyền/callback? |
| Ý định đồng bộ cần tiếp tục khi UI biến mất. | WorkManager/hàng đợi hay LaunchedEffect? |

Giải thích vì sao **“một Composable hiển thị Chờ đồng bộ”** không tự chứng minh cơ chế lưu ngoại tuyến đã đúng.

### 16.4. Nhiệm vụ D — Kiểm thử

Viết kế hoạch hoặc code test cho ít nhất **tám trường hợp**:

| Mã | Điều kiện kiểm thử | Tiêu chí đạt |
| --- | --- | --- |
| **C01** | Có R-101 và R-102. | Hiển thị đúng hai card và pendingCount = 1. |
| **C02** | Nhập tìm kiếm “van”. | Chỉ còn R-101, callback query được xử lý. |
| **C03** | Nhập từ khóa không khớp. | Hiện “Không có biên bản phù hợp”, không crash. |
| **C04** | Bấm thẻ R-102. | Callback nhận ID R-102 đúng một lần. |
| **C05** | Tăng font scale, dùng màn hình hẹp. | Nút và nhãn quan trọng vẫn đọc/bấm được. |
| **C06** | Bật TalkBack, chuyển focus qua các thẻ và nút tạo. | Mỗi control có tên và hành động rõ, không đọc lặp vô nghĩa. |
| **C07** | Xoay máy hoặc thay đổi kích thước cửa sổ. | Query/vị trí cuộn được giữ đúng đặc tả, không có API gửi trùng. |
| **C08** | Offline, lưu R-101 với hai ảnh, khởi chạy lại ứng dụng. | Chỉ báo đã lưu sau commit; dữ liệu/ảnh còn đọc được, chờ đồng bộ đúng. |
| **C09** | Mạng trở lại, worker retry sau timeout. | Không tạo biên bản server trùng; UI đổi sang Synced sau xác nhận thực. |
| **C10** | Quyền camera bị từ chối hoặc thu hồi. | UI giải thích phù hợp, không crash, không yêu cầu quyền ngoài nhu cầu. |

Phân loại rõ: C01–C04 có thể bắt đầu từ **Compose UI Test với fake state**; C05–C07 cần kiểm tra UI/configuration trên emulator hoặc thiết bị; C08–C10 đòi hỏi **integration và thiết bị/backend test phù hợp**. Không ghi PASS cho trường hợp chưa có bằng chứng thực hiện.

### 16.5. Gợi ý tự đối chiếu

Một phương án đạt yêu cầu nên có:

- Component nhỏ **stateless** được dùng lại, nhận Modifier và callback.
- **Scaffold** tổ chức top bar/FAB, **LazyColumn** xử lý danh sách với key theo ID biên bản.
- **Màn hình hẹp/rộng** chọn bố cục theo vùng khả dụng, không chỉ theo tên thiết bị.
- **StateFlow** biểu diễn UI state hiện tại và được collect theo lifecycle; dữ liệu business ở repository.
- Tương tác Lưu chỉ báo thành công **sau commit**; đồng bộ là nghiệp vụ độc lập có queue/retry/idempotency.
- Preview và Compose UI Test kiểm tra UI; quyền camera, process death và hạn chế nền được kiểm chứng riêng.
- Semantics/TalkBack và font lớn được xem là yêu cầu chức năng, không phải bước trang trí cuối cùng.

## 17. Checklist và tài liệu tham khảo

### 17.1. Checklist trước khi hoàn tất một màn hình Compose

- [ ] Component có trách nhiệm rõ ràng và tên thể hiện ý nghĩa nghiệp vụ.
- [ ] Stateless UI nhận **state + callback**, không trực tiếp gọi API không idempotent trong body.
- [ ] Modifier được truyền từ cha, và thứ tự padding/background/clickable được kiểm tra.
- [ ] Row/Column/Box/Spacer được chọn phù hợp; constraints, weight và scroll không tạo layout vô hạn.
- [ ] Layout dùng theme Material 3 và semantic tokens thay vì nhiều literal màu/kích thước rời rạc.
- [ ] Scaffold content dùng đúng innerPadding, xử lý window insets, status/navigation bars và bàn phím.
- [ ] LazyColumn có key ổn định, trạng thái rỗng/lỗi/đang tải và giới hạn dữ liệu hợp lý.
- [ ] Màn hình có phương án cho điện thoại hẹp, tablet, multi-window và font lớn.
- [ ] Nội dung và nút có mô tả trợ năng rõ; trạng thái không phụ thuộc chỉ vào màu.
- [ ] UI state nhỏ và dữ liệu nghiệp vụ bền vững được phân tách; không dùng rememberSaveable cho ảnh lớn.
- [ ] ViewModel/repository thực hiện lưu, kiểm tra lỗi và phát snapshot; UI không báo thành công giả.
- [ ] Permission và Activity Result API được dùng đúng; không xin quyền không cần thiết.
- [ ] Side effect có key/lifecycle rõ, listener được cleanup, không tạo network request khi recompose.
- [ ] Công việc cần chạy sau khi rời màn hình không phụ thuộc composition; có retry/idempotency phù hợp.
- [ ] Có Preview ít nhất cho thành công/rỗng/lỗi và Compose UI Test cho các thao tác chính.
- [ ] Đã kiểm tra trên thiết bị Android thật các đường liên quan camera, offline, vòng đời và accessibility.

### 17.2. Tài liệu chính thức nên tra cứu

Các API thay đổi theo phiên bản Kotlin, Compose compiler, AndroidX và Material 3; khi triển khai dự án thực tế, ưu tiên tài liệu phù hợp với **toolchain hiện đang dùng**:

- [Android Developers – Jetpack Compose overview](https://developer.android.com/develop/ui/compose) — khái niệm Compose và hướng dẫn bắt đầu.
- [Android Developers – Thinking in Compose](https://developer.android.com/develop/ui/compose/mental-model) — mô hình khai báo, recomposition và tác dụng phụ.
- [Android Developers – Compose layouts basics](https://developer.android.com/develop/ui/compose/layouts/basics) — Row, Column, Box và các nguyên tắc bố cục.
- [Android Developers – Modifiers](https://developer.android.com/develop/ui/compose/modifiers) — cách kết hợp Modifier và ý nghĩa thứ tự.
- [Android Developers – Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3) — theme và các Material component.
- [Android Developers – Lists and grids](https://developer.android.com/develop/ui/compose/lists) — LazyColumn, keys, lazy grids và tối ưu danh sách.
- [Android Developers – State in Compose](https://developer.android.com/develop/ui/compose/state) và [State hoisting](https://developer.android.com/develop/ui/compose/state-hoisting) — quản lý trạng thái, state holder và luồng dữ liệu.
- [Android Developers – Side-effects](https://developer.android.com/develop/ui/compose/side-effects) — LaunchedEffect, DisposableEffect và các cơ chế liên quan.
- [Android Developers – Window insets](https://developer.android.com/develop/ui/compose/system/insets) và [Adaptive UI](https://developer.android.com/develop/ui/compose/layouts/adaptive) — thiết kế theo vùng màn hình và hệ thống.
- [Android Developers – Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility) — semantics và khả năng truy cập.
- [Android Developers – Testing Compose](https://developer.android.com/develop/ui/compose/testing) — UI tests và cơ chế semantics.
- [Android Developers – Performance](https://developer.android.com/develop/ui/compose/performance) — đo và tối ưu Compose đúng nguyên nhân.
- [Android Developers – Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states), [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — vòng đời, lưu dữ liệu và công việc nền.

**Ghi nhớ:** Xây giao diện bằng Jetpack Compose không chỉ là thay XML bằng Column và Row. Một màn hình tốt cần **component tái sử dụng, Modifier và constraints đúng, state có chủ sở hữu rõ, layout thích ứng, semantics đầy đủ và kiểm thử được**. Compose mô tả trạng thái người dùng nhìn thấy; **repository, Android SDK và cơ chế background phù hợp** mới quyết định dữ liệu có được lưu an toàn, quyền có được xử lý đúng và tác vụ có thể tiếp tục sau khi giao diện biến mất hay không.
