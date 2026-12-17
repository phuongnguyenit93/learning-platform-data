# Chuyển từng màn của sổ tay sang Compose mà vẫn giữ điều hướng

Một ứng dụng sổ tay Android đang hoạt động ổn định với **Activity + Fragment + XML** thường đã có nhiều hành vi quan trọng: người dùng chọn sổ tay, mở ghi chú, chỉnh sửa, quay lại bằng cử chỉ Back, đi theo liên kết và tiếp tục công việc khi mất mạng. Khi bắt đầu chuyển sang **Kotlin và Jetpack Compose**, mục tiêu không phải chỉ thay `TextView` bằng `Text`, mà còn phải **giữ nguyên những hợp đồng điều hướng và dữ liệu đang hoạt động**.

Nếu thay đồng loạt mọi Fragment và navigation graph, lỗi của bố cục mới có thể trộn với lỗi Back stack, deep link, vòng đời ViewModel hay trạng thái ghi chú. Một cách tiếp cận an toàn là **chuyển từng màn hình**: giữ `NavHostFragment` và **Fragment Navigation** làm bộ điều hướng hiện tại, thay nội dung View của từng Fragment bằng `ComposeView`, truyền sự kiện điều hướng ra Fragment, sau đó đánh giá việc chuyển toàn bộ sang **Navigation Compose** khi các đích đã sẵn sàng.

Bài **“Chuyển từng màn của sổ tay sang Compose mà vẫn giữ điều hướng”** thuộc chương **Fragment và chuyển đổi** trong lộ trình **Android Application Development**. Chúng ta xây dựng ứng dụng sổ tay có danh sách sổ tay, màn hình chi tiết và trình chỉnh sửa ghi chú; dùng **ViewModel và StateFlow** cho trạng thái, **Room** làm nguồn dữ liệu cục bộ, **WorkManager** để đồng bộ khi có mạng, đồng thời kiểm tra Back, Up, deep link, khôi phục trạng thái và kiểm thử trong quá trình chuyển đổi.

> **Nguyên tắc chính:** Trong mỗi giai đoạn chỉ nên có **một bộ điều hướng sở hữu Back stack** của cùng luồng màn hình. Khi Fragment Navigation còn đang quản lý các đích, Compose chỉ đảm nhiệm nội dung UI và gửi **callback điều hướng**; không dựng thêm một `NavHost` Compose cạnh tranh với `NavHostFragment`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuyển giao diện Fragment sang Compose** với **chuyển hệ thống điều hướng từ Fragment Navigation sang Navigation Compose**.
2. Lập lộ trình chuyển đổi từng màn, duy trì tính năng cũ và khả năng rollback.
3. Gắn `ComposeView` vào Fragment với `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed`.
4. Giữ nguyên action ID, arguments, deep link và Back stack trong navigation graph hiện hữu.
5. Dùng `collectAsStateWithLifecycle` và ViewModel để Compose quan sát dữ liệu từ Room.
6. Chuyển sự kiện click trên Composable thành callback, để Fragment gọi `findNavController().navigate(...)`.
7. Giữ ID ghi chú, bản nháp và trạng thái form qua việc tạo lại Fragment view.
8. Tránh tạo hai navigation controller, xử lý navigation hai lần và phát sự kiện trùng do recomposition.
9. Kiểm thử các màn hình ở nhiều giai đoạn: XML → Compose, Compose → XML, Compose → Compose.
10. Đánh giá thời điểm phù hợp để chuyển hoàn toàn sang Navigation Compose, không làm thay đổi hành vi người dùng ngoài ý muốn.

## 2. Bối cảnh: sổ tay đang dùng Fragment và XML

Giả sử ứng dụng hiện tại có một Activity chính:

```text
MainActivity
└── NavHostFragment
    ├── NotebookListFragment      (danh sách sổ tay)
    ├── NotebookDetailFragment    (chi tiết một sổ tay)
    └── NoteEditorFragment        (chỉnh sửa một ghi chú)
```

Luồng thông thường:

```text
Danh sách
  → Chọn sổ tay "Học Android"
      → Chi tiết sổ tay
          → Mở ghi chú "Kotlin Flow"
              → Màn hình sửa
                  → Lưu vào Room
                  → Quay về chi tiết
```

Ngoài ra, người dùng có thể mở một link dẫn thẳng đến sổ tay, quay lại ứng dụng sau khi chuyển sang trình duyệt, hoặc làm việc ngoại tuyến.

### 2.1. Các hành vi phải giữ nguyên

| Hợp đồng hiện tại | Kết quả cần giữ sau khi chuyển giao diện |
| --- | --- |
| Chọn một sổ tay | Đúng ID được mở, không nhầm mục có tiêu đề giống nhau. |
| Chuyển danh sách → chi tiết → trình sửa | Các đích vẫn nằm trong đúng luồng điều hướng. |
| System Back từ trình sửa | Trở về chi tiết theo Back stack, không tạo màn hình mới. |
| Nút Up trong app bar | Thực hiện chính sách điều hướng cấp cha hợp lý. |
| Link đến sổ tay | Mở đúng sổ tay và kiểm tra quyền truy cập. |
| Xoay màn hình | Không mất dữ liệu đã lưu; bản nháp được khôi phục theo chính sách. |
| Không có mạng | Đọc được bản sao Room nếu có, hiển thị trạng thái chờ đồng bộ. |
| WorkManager hoàn tất | UI cập nhật theo dữ liệu mới mà không cần tự refresh thủ công. |
| Công nghệ hỗ trợ | Nhãn, focus, thứ tự đọc, kích thước chạm vẫn phù hợp. |

**Định nghĩa thành công:** người dùng không cần biết màn hình nào đang được viết bằng XML hay Compose. Màn hình mới có thể được thiết kế lại, nhưng **ý nghĩa của hành động và việc điều hướng** không bị thay đổi âm thầm.

## 3. Hai cuộc chuyển đổi không nên gộp làm một

Có hai quyết định kỹ thuật khác nhau.

| Việc thay đổi | Giữ gì? | Thay gì? | Rủi ro chính |
| --- | --- | --- | --- |
| **Fragment View → Compose UI** | Fragment, navigation XML graph, `NavController`, action ID, Back stack. | XML layout/ViewBinding thành `ComposeView` và Composable. | Vòng đời composition, state UI, callbacks. |
| **Fragment Navigation → Navigation Compose** | Quy tắc màn hình, ID, repository/ViewModel và hành vi cần bảo toàn. | Navigation graph, cách khai báo route/arguments, chủ sở hữu navigation. | Deep link, Back/Up, scoped ViewModel, khôi phục Back stack. |

**Lộ trình khuyến nghị cho ứng dụng đang dùng Fragment Navigation:**

```mermaid
flowchart TD
    A[Toàn bộ màn XML trong Fragment] --> B[Danh sách: ComposeView]
    B --> C[Chi tiết: ComposeView]
    C --> D[Trình sửa: ComposeView]
    D --> E{Có cần bỏ Fragment Navigation?}
    E -- Chưa --> F[Giữ Fragment NavHost, giao diện đã dùng Compose]
    E -- Có, mọi màn đã sẵn sàng --> G[Chuyển graph sang Navigation Compose]
    G --> H[Kiểm thử lại Back, Up, deep link và state]
```

Đây là **lộ trình minh họa**, không phải yêu cầu mọi dự án phải chuyển navigation ngay khi hết XML. Nếu Fragment Navigation vẫn đáp ứng nhu cầu và nhóm chưa có lý do thay đổi, giữ nó là một phương án hợp lệ.

### 3.1. Vì sao không nên tạo hai bộ điều hướng cho cùng luồng?

Giả sử `MainActivity` đã có `NavHostFragment`, nhưng `NotebookListFragment` lại tạo:

```kotlin
@Composable
fun ProblematicNotebookList() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "list"
    ) {
        // Một graph nội bộ thứ hai...
    }
}
```

Điều này tạo ra **hai Back stack**:

- Fragment Navigation nghĩ rằng bạn đang ở `NotebookListFragment`.
- Navigation Compose bên trong lại nghĩ rằng bạn đã đi tới `detail`.

Khi người dùng nhấn Back, hành vi phụ thuộc controller nào nhận sự kiện; deep link của Fragment graph không nhất thiết đồng bộ với graph Compose. Những sự cố như Back thoát app thay vì về danh sách hoặc hai lần render màn chi tiết dễ xuất hiện.

**Quy tắc giai đoạn chuyển đổi:** Compose render; Fragment điều hướng. Một graph Compose lồng trong Fragment chỉ có thể hợp lý khi đó là một **luồng con có ranh giới và quy tắc Back được thiết kế riêng**, không phải cách thay tạm toàn bộ Fragment Navigation mà không lập kế hoạch.

## 4. Chụp lại baseline trước khi sửa màn hình

Trước khi thay XML bằng Compose, ghi lại những luồng đang đúng để có tiêu chí nghiệm thu.

| Trường hợp | Các bước | Kỳ vọng ban đầu |
| --- | --- | --- |
| A | Mở launcher → chọn `nb-42` | Hiển thị chi tiết `nb-42`. |
| B | Từ chi tiết chọn ghi chú `note-7` | Mở trình sửa đúng ghi chú. |
| C | Từ trình sửa bấm Back | Trở về chi tiết, không tạo lại danh sách dư. |
| D | Từ chi tiết bấm Up | Trở về Thư viện theo chính sách sản phẩm. |
| E | Mở deep link `/notebooks/nb-42` | Mở đúng sổ tay và quyền. |
| F | Xoay khi nhập ghi chú | Nội dung chưa lưu được bảo vệ theo chính sách hiện tại. |
| G | Mất mạng, mở ghi chú đã cache | Room hiển thị nội dung cục bộ. |
| H | Đồng bộ sau khi có mạng | Trạng thái thay đổi từ nguồn dữ liệu, không bị nhân đôi. |
| I | Chọn hai lần rất nhanh một item | Không tạo hai đích trùng ngoài ý muốn. |

Nếu có thể, lưu test/screenshot baseline ở công cụ kiểm thử của dự án **trước khi migration**; trong phạm vi bài học này, chúng ta mô tả kỳ vọng và mã ví dụ, không thực hiện thay đổi ngoài bài được giao.

### 4.1. Các nguồn thay đổi phải được liệt kê

Một màn hình có thể phụ thuộc:

- `Fragment.arguments` và Safe Args;
- `NavController` hoặc fragment results;
- `activityViewModels()` hay `navGraphViewModels()`;
- `ViewBinding` và lifecycle owner của Fragment view;
- `RecyclerView.Adapter`, listeners, saved scroll state;
- Room DAO/Repository/Flow;
- các nút ActionBar/Toolbar và xử lý system Back;
- một worker đồng bộ hay phản hồi của Activity Result API.

Không chỉ tìm những lời gọi `setText` trong Fragment. Cần hiểu màn hình đang nhận **trạng thái và sự kiện** từ đâu để chuyển đúng trách nhiệm sang Compose.

## 5. Navigation graph XML vẫn là nguồn điều hướng trong giai đoạn trung gian

Một graph ví dụ gồm ba đích:

```xml
<?xml version="1.0" encoding="utf-8"?>
<navigation
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/notes_graph"
    app:startDestination="@id/notebookListFragment">

    <fragment
        android:id="@+id/notebookListFragment"
        android:name="org.example.notebooks.ui.NotebookListFragment"
        android:label="Thư viện">

        <action
            android:id="@+id/action_list_to_detail"
            app:destination="@id/notebookDetailFragment" />
    </fragment>

    <fragment
        android:id="@+id/notebookDetailFragment"
        android:name="org.example.notebooks.ui.NotebookDetailFragment"
        android:label="Chi tiết sổ tay">

        <argument
            android:name="notebookId"
            app:argType="string" />

        <deepLink
            app:uri="https://notebooks.example.org/notebooks/{notebookId}" />

        <action
            android:id="@+id/action_detail_to_editor"
            app:destination="@id/noteEditorFragment" />
    </fragment>

    <fragment
        android:id="@+id/noteEditorFragment"
        android:name="org.example.notebooks.ui.NoteEditorFragment"
        android:label="Chỉnh sửa ghi chú">

        <argument
            android:name="noteId"
            app:argType="string" />
    </fragment>
</navigation>
```

Tên package/ID và domain ở đây là **ví dụ**, không đại diện một ứng dụng đã tồn tại. Graph minh họa ba Fragment cùng các action cần giữ trong quá trình chuyển đổi.

### 5.1. Activity chủ chứa NavHostFragment

Một layout Activity thông thường:

```xml
<androidx.fragment.app.FragmentContainerView
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/nav_host_fragment"
    android:name="androidx.navigation.fragment.NavHostFragment"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    app:defaultNavHost="true"
    app:navGraph="@navigation/notes_graph" />
```

`defaultNavHost="true"` giúp `NavHostFragment` tham gia xử lý Back mặc định trong cấu hình thông thường. Khi Fragment A chuyển sang dùng `ComposeView`, layout Activity và graph trên **không cần đổi**.

### 5.2. Vì sao giữ cùng ID/action?

Nếu destination vẫn là `notebookDetailFragment`, các action như `action_list_to_detail` tiếp tục được Navigation Component quản lý. Điều này bảo vệ:

- Back stack từ danh sách sang chi tiết;
- argument `notebookId`;
- hành vi deep link do graph quy định;
- các cấu hình transition hoặc toolbar hiện có;
- các integration test đã sử dụng navigation graph.

Đổi tên mọi destination ngay trong lúc thay layout sẽ làm phạm vi thay đổi lớn hơn cần thiết. Ưu tiên **migrating the view, not the route**.

## 6. Chuẩn bị các dependency đúng tầng

Một dự án Fragment chuyển dần sang Compose thường cần:

| Thư viện / công cụ | Mục đích |
| --- | --- |
| Kotlin và Compose compiler tương thích | Biên dịch `@Composable`. |
| Compose BOM và Compose UI | Sử dụng `ComposeView`, layout, runtime. |
| Material 3 | Thành phần giao diện Compose. |
| `androidx.lifecycle:lifecycle-runtime-compose` | `collectAsStateWithLifecycle`. |
| `androidx.fragment:fragment-ktx` | Fragment Kotlin extensions, `viewModels` và lifecycle hỗ trợ. |
| `androidx.navigation:navigation-fragment-ktx` | Giữ Navigation Component cho Fragment. |
| `androidx.navigation:navigation-ui-ktx` | Tích hợp Up/Toolbar nếu ứng dụng đang dùng. |
| Room | Source of truth cục bộ, Flow từ DAO. |
| WorkManager | Đồng bộ nền có kiểm soát. |

Khi app vẫn dùng Fragment Navigation, **không bắt buộc** thêm `navigation-compose` chỉ để nhúng Compose UI. Thư viện `navigation-compose` chỉ cần khi bạn thực sự dùng các API `NavHost`/`composable` của Navigation Compose.

Ví dụ build configuration **mang tính cấu trúc**:

```kotlin
android {
    buildFeatures {
        compose = true
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.lifecycle.runtime.compose)

    implementation(libs.androidx.fragment.ktx)
    implementation(libs.androidx.navigation.fragment.ktx)
    implementation(libs.androidx.navigation.ui.ktx)
}
```

Các alias `libs.*` yêu cầu bạn định nghĩa tương ứng trong **version catalog của dự án**; đây không phải đoạn copy-paste độc lập. Compose compiler plugin và các phiên bản Kotlin/AGP phải được cấu hình theo bộ công cụ hiện tại. Đừng thêm đồng thời các phiên bản thủ công mâu thuẫn với BOM.

**Mục tiêu migration:** thêm khả năng render Compose cho từng Fragment **mà không thay hệ thống routing** trong bước này.

## 7. ComposeView trong Fragment: quản lý composition theo vòng đời View

Điểm kỹ thuật quan trọng nhất khi thay XML bằng Compose là vòng đời:

- **Fragment instance** có thể sống lâu hơn **view của Fragment**.
- Fragment view có `viewLifecycleOwner` riêng.
- Compose composition không nên tiếp tục giữ tham chiếu đến view đã bị hủy.

### 7.1. Cấu trúc Fragment mới

```kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment

class NotebookListFragment : Fragment() {

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View =
        ComposeView(requireContext()).apply {
            id = R.id.notebook_list_compose_content
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                MaterialTheme {
                    NotebookListContent(
                        state = NotebookListUiState(),
                        onOpenNotebook = { /* callback ở phần 8 */ }
                    )
                }
            }
        }
}
```

Ở phần sau, chúng ta sẽ thay state giả bằng ViewModel và callback điều hướng thực. Với `ComposeView` tạo bằng Kotlin như trên, `R.id.notebook_list_compose_content` là ID **ổn định** cần được định nghĩa trong tài nguyên, chẳng hạn `res/values/ids.xml`:

```xml
<resources>
    <item
        name="notebook_list_compose_content"
        type="id" />
</resources>
```

Không tạo ID ngẫu nhiên mới mỗi lần view được dựng lại nếu màn hình cần cơ chế khôi phục state gắn với ID của `ComposeView`. Nếu sử dụng layout XML có `android:id="@+id/notebook_compose_content"`, resource ID đã được khai báo ngay trong layout.

### 7.2. Tại sao DisposeOnViewTreeLifecycleDestroyed?

Với Fragment, khi người dùng điều hướng sang màn hình khác, **view của Fragment có thể bị hủy** mặc dù Fragment vẫn còn trong back stack. `DisposeOnViewTreeLifecycleDestroyed` gắn việc hủy composition với lifecycle của **view tree**, giúp tránh giữ composition và các tài nguyên UI lâu hơn vòng đời view.

Không đơn giản dùng vòng đời Fragment instance hoặc một `lifecycleScope` cấp Fragment cho toàn bộ quan sát view, vì Fragment instance có thể tồn tại trong khi view cũ đã mất.

**Phân biệt hai vòng đời:**

| Thành phần | Vòng đời liên quan |
| --- | --- |
| Fragment object | `Fragment.lifecycle`. |
| Fragment view | `viewLifecycleOwner.lifecycle`. |
| Compose composition nằm trong view | Phù hợp với ViewTreeLifecycleOwner của Fragment view. |
| ViewModel scope | Phụ thuộc owner: Fragment, Activity hoặc navigation graph. |
| StateFlow của repository | Được collect theo lifecycle của UI hoặc state holder. |

Nếu bạn dùng `ComposeView` trong một layout XML thay vì trả trực tiếp từ `onCreateView`, nguyên tắc chiến lược hủy composition vẫn tương tự.

### 7.3. Đặt ID ổn định khi dùng ComposeView trong XML

Một màn hình chuyển đổi có thể vẫn có XML với một `ComposeView`:

```xml
<androidx.compose.ui.platform.ComposeView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/notebook_compose_content"
    android:layout_width="match_parent"
    android:layout_height="match_parent" />
```

Trong Fragment:

```kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)

    val composeView = view.findViewById<ComposeView>(
        R.id.notebook_compose_content
    )

    composeView.setViewCompositionStrategy(
        ViewCompositionStrategy
            .DisposeOnViewTreeLifecycleDestroyed
    )

    composeView.setContent {
        MaterialTheme {
            NotebookListContent(
                state = NotebookListUiState(),
                onOpenNotebook = {}
            )
        }
    }
}
```

XML `ComposeView` có ID ổn định giúp các hệ thống lưu/khôi phục view state có thể nhận diện nó; đặc biệt quan trọng khi có **nhiều ComposeView** trong cùng cây View. `rememberSaveable` vẫn phải được sử dụng đúng loại dữ liệu/trạng thái và không thay thế persistence cho bản nháp quan trọng.

**Không gọi `setContent` lặp lại trong mỗi emission Flow hoặc trong `onResume`.** Gọi một lần khi thiết lập view, sau đó Compose tự recompose khi state thay đổi.

## 8. Màn hình 1: chuyển danh sách sổ tay trước

Màn danh sách là điểm khởi đầu phù hợp vì:

- Có layout lặp lại dễ thay bằng `LazyColumn`.
- Tương tác chủ yếu là chọn item → navigate.
- Không có form draft phức tạp.
- Dễ so sánh danh sách cũ và mới bằng screenshot/UI test.

### 8.1. State dùng cho Compose

```kotlin
data class NotebookRowUi(
    val id: String,
    val title: String,
    val noteCount: Int,
    val waitingForSync: Boolean
)

data class NotebookListUiState(
    val items: List<NotebookRowUi> = emptyList(),
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)
```

Không cần truyền nguyên Room entity vào Composable; UI model có ID, tiêu đề, số lượng ghi chú và trạng thái đồng bộ vừa đủ để render.

### 8.2. Composable danh sách không biết NavController

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NotebookListContent(
    state: NotebookListUiState,
    onOpenNotebook: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    when {
        state.isLoading -> {
            CircularProgressIndicator()
        }

        state.errorMessage != null -> {
            Text(state.errorMessage)
        }

        state.items.isEmpty() -> {
            Text("Chưa có sổ tay")
        }

        else -> {
            LazyColumn(modifier = modifier.fillMaxSize()) {
                items(
                    items = state.items,
                    key = { it.id }
                ) { item ->
                    ListItem(
                        headlineContent = {
                            Text(item.title)
                        },
                        supportingContent = {
                            Column {
                                Text(
                                    "Số ghi chú: " + item.noteCount
                                )
                                if (item.waitingForSync) {
                                    Text("Chờ đồng bộ")
                                }
                            }
                        },
                        modifier = Modifier.clickable {
                            onOpenNotebook(item.id)
                        }
                    )
                }
            }
        }
    }
}
```

Các chuỗi cứng được dùng để ví dụ dễ đọc; khi triển khai sản phẩm, đưa chuỗi sang `strings.xml` và dùng `stringResource` để hỗ trợ bản địa hóa. Những icon trạng thái bổ sung không nên là kênh duy nhất thể hiện việc chờ đồng bộ.

**Ranh giới rõ:** `NotebookListContent` không import `Fragment`, `NavController`, `R.id.action_*` hay `Context.startActivity`. Nó chỉ phát callback `onOpenNotebook(id)`.

### 8.3. Fragment kết nối ViewModel với NavController cũ

Giả sử dự án đã cấu hình ViewModel factory/dependency injection để lấy `NotebookListViewModel`:

```kotlin
import androidx.compose.runtime.getValue
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.fragment.findNavController
import androidx.core.os.bundleOf

class NotebookListFragment : Fragment() {

    private val viewModel: NotebookListViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View =
        ComposeView(requireContext()).apply {
            id = R.id.notebook_list_compose_content
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                val state by viewModel.uiState
                    .collectAsStateWithLifecycle()

                MaterialTheme {
                    NotebookListContent(
                        state = state,
                        onOpenNotebook = { notebookId ->
                            findNavController().navigate(
                                R.id.action_list_to_detail,
                                bundleOf(
                                    "notebookId" to notebookId
                                )
                            )
                        }
                    )
                }
            }
        }
}
```

Mã ví dụ giả định có `NotebookListViewModel`, layout IDs đúng graph phần 5 và các import Compose/View phù hợp. `viewModels()` cần factory được dự án cung cấp nếu constructor ViewModel có dependency; có thể dùng Hilt hoặc factory của riêng ứng dụng.

**Quan trọng:** callback `onOpenNotebook` được gọi khi người dùng **nhấn item**, không chạy khi Composable recompose. `findNavController()` vẫn dùng controller của `NavHostFragment` hiện tại nên Back stack từ danh sách sang chi tiết không bị thay đổi.

### 8.4. Safe Args và Bundle

Nếu dự án đang dùng **Safe Args** cho Fragment Navigation, có thể giữ lớp direction được sinh tự động:

```kotlin
onOpenNotebook = { notebookId ->
    val direction =
        NotebookListFragmentDirections
            .actionListToDetail(notebookId)

    findNavController().navigate(direction)
}
```

Mã trên áp dụng khi **Safe Args plugin** đã được cấu hình và graph có action/argument tạo ra đúng tên direction. Nếu tên action trong graph khác, tên hàm generated cũng khác. Không bắt buộc chuyển sang typed Navigation Compose routes chỉ vì UI đã dùng Compose.

**Giữ argument nhỏ:** truyền `notebookId`, không truyền toàn bộ sổ tay, ảnh, danh sách ghi chú hay đối tượng Room lớn qua Bundle.

### 8.5. Chặn điều hướng lặp nhanh theo yêu cầu sản phẩm

Nếu người dùng nhấn hai lần rất nhanh, hai lệnh navigate có thể xảy ra trước khi giao diện đổi. Một cách phòng vệ có thể là kiểm tra current destination hoặc dùng chính sách single-click hợp lý ở boundary navigation.

Ví dụ một guard **chỉ dành cho action xuất phát từ danh sách**:

```kotlin
onOpenNotebook = { notebookId ->
    val controller = findNavController()

    if (controller.currentDestination?.id ==
        R.id.notebookListFragment
    ) {
        controller.navigate(
            R.id.action_list_to_detail,
            bundleOf("notebookId" to notebookId)
        )
    }
}
```

Guard này minh họa tránh gọi action sai destination trong tình huống click lặp; không phải biện pháp tổng quát cho mọi điều hướng bất đồng bộ. Đừng tạo global Boolean `navigatedOnce` rồi chặn luôn những lần mở notebook tiếp theo sau khi người dùng quay lại danh sách.

## 9. ViewModel và Room: không thay nguồn dữ liệu chỉ vì thay giao diện

Trong migration, một mục tiêu tốt là **UI cũ và UI mới sử dụng cùng repository/Room**. Khi đó lỗi về dữ liệu và lỗi về bố cục dễ được tách riêng.

### 9.1. Entity, DAO và domain model minh họa

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notebooks")
data class NotebookEntity(
    @PrimaryKey val id: String,
    val title: String,
    val noteCount: Int,
    val hasPendingSync: Boolean
)

@Dao
interface NotebookDao {
    @Query(
        "SELECT * FROM notebooks ORDER BY title"
    )
    fun observeNotebooks(): Flow<List<NotebookEntity>>

    @Query(
        "SELECT * FROM notebooks WHERE id = :id LIMIT 1"
    )
    fun observeNotebook(
        id: String
    ): Flow<NotebookEntity?>
}
```

Ví dụ giữ `noteCount` trong entity để đơn giản hóa màn hình. Với ứng dụng thật, con số có thể được lấy bằng query JOIN/aggregate hoặc projection từ bảng ghi chú, tùy thiết kế database.

### 9.2. Repository giữ hợp đồng mà cả XML lẫn Compose đều dùng

```kotlin
data class Notebook(
    val id: String,
    val title: String,
    val noteCount: Int,
    val pendingSync: Boolean
)

interface NotebookRepository {
    fun observeNotebooks(): Flow<List<Notebook>>
    fun observeNotebook(id: String): Flow<Notebook?>
}
```

Một implementation Room có thể map `NotebookEntity` thành `Notebook` tại data layer. Không bắt Composable biết tên cột SQLite hoặc tự tạo Room DAO.

### 9.3. ViewModel đưa Flow thành StateFlow

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NotebookListViewModel(
    repository: NotebookRepository
) : ViewModel() {

    val uiState: StateFlow<NotebookListUiState> =
        repository.observeNotebooks()
            .map { notebooks ->
                NotebookListUiState(
                    items = notebooks.map { notebook ->
                        NotebookRowUi(
                            id = notebook.id,
                            title = notebook.title,
                            noteCount = notebook.noteCount,
                            waitingForSync = notebook.pendingSync
                        )
                    }
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotebookListUiState(
                    isLoading = true
                )
            )
}
```

Đây là phần chính của ViewModel, chưa có xử lý lỗi cụ thể; với ứng dụng production nên thêm `catch`/sealed state để chuyển lỗi từ upstream thành thông báo hoặc trạng thái thử lại phù hợp.

**Không tạo ViewModel bằng cách gọi constructor trực tiếp trong Composable**. Dùng Fragment ViewModel factory, Hilt hoặc cơ chế lifecycle-aware có sẵn để ViewModel tồn tại đúng scope.

### 9.4. Vì sao dùng collectAsStateWithLifecycle?

`collectAsStateWithLifecycle()` chuyển `Flow`/`StateFlow` thành Compose state và thu thập theo trạng thái lifecycle phù hợp. Khi composition bị hủy cùng Fragment view, thu thập gắn với view sẽ không tiếp tục cập nhật một UI không còn tồn tại.

Không dùng:

```kotlin
// Phản ví dụ: chạy coroutine thu thập và giữ
// tham chiếu tới view cũ mà không quản lý vòng đời view.
fragment.lifecycleScope.launch {
    repository.observeNotebooks().collect { list ->
        oldBinding.title.text = list.size.toString()
    }
}
```

Với XML ViewBinding cũ, thu thập theo `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle` là lựa chọn thường phù hợp. Với Compose UI, dùng `collectAsStateWithLifecycle` ở composition là đường tích hợp tự nhiên.

## 10. Màn hình 2: chuyển chi tiết sổ tay nhưng giữ route/argument

Sau khi danh sách Compose hoạt động, chuyển `NotebookDetailFragment`. **Không tạo một đích mới** chỉ để màn hình được vẽ bằng Compose: vẫn dùng ID đích `notebookDetailFragment` trong graph.

### 10.1. Nhận notebookId từ Fragment arguments

```kotlin
class NotebookDetailFragment : Fragment() {

    private val notebookId: String by lazy {
        requireArguments()
            .getString("notebookId")
            ?.takeIf { it.isNotBlank() }
            ?: error("Thiếu notebookId hợp lệ")
    }
}
```

Đoạn code chỉ minh họa việc lấy argument. Khi dữ liệu đến từ **deep link/Intent không tin cậy**, thay vì làm app crash bằng `error(...)`, màn hình thực tế cần trả trạng thái **liên kết không hợp lệ** và kiểm tra quyền truy cập; cũng nên giới hạn ký tự/độ dài ID.

Khi dùng Safe Args:

```kotlin
private val args: NotebookDetailFragmentArgs by navArgs()

private val notebookId: String
    get() = args.notebookId
```

Nhớ import `androidx.navigation.fragment.navArgs` và đảm bảo plugin Safe Args tạo đúng lớp argument. **Lựa chọn một cách nhất quán**, không cần đọc cùng argument bằng nhiều cơ chế ở các nơi khác nhau.

### 10.2. UI state cho màn chi tiết

```kotlin
sealed interface NotebookDetailUiState {
    data object Loading : NotebookDetailUiState
    data object NotFound : NotebookDetailUiState
    data object AccessDenied : NotebookDetailUiState

    data class Content(
        val notebookId: String,
        val title: String,
        val noteCount: Int,
        val pendingSync: Boolean
    ) : NotebookDetailUiState

    data class Error(
        val message: String
    ) : NotebookDetailUiState
}
```

Phân biệt:

- **NotFound**: nguồn đáng tin xác nhận sổ tay không còn tồn tại.
- **AccessDenied**: người dùng hiện tại không có quyền.
- **Loading**: chưa có quyết định.
- **Content**: đã được phép hiển thị.
- **Error**: lỗi tạm thời hoặc lỗi hệ thống.

Nếu đang offline và chưa có bản cached, không tự suy kết luận `NotFound` khi chưa đủ thông tin từ server. Nên có một trạng thái `NoCachedCopy` riêng nếu tính năng yêu cầu phân biệt trường hợp này.

### 10.3. Composable chi tiết chỉ phát callback

```kotlin
@Composable
fun NotebookDetailContent(
    state: NotebookDetailUiState,
    onEditNote: (String) -> Unit,
    onUp: () -> Unit
) {
    Column {
        TextButton(onClick = onUp) {
            Text("Về Thư viện")
        }

        when (state) {
            NotebookDetailUiState.Loading ->
                CircularProgressIndicator()

            NotebookDetailUiState.NotFound ->
                Text("Không tìm thấy sổ tay")

            NotebookDetailUiState.AccessDenied ->
                Text("Bạn không có quyền xem sổ tay")

            is NotebookDetailUiState.Error ->
                Text(state.message)

            is NotebookDetailUiState.Content -> {
                Text(
                    text = state.title,
                    style = MaterialTheme.typography.titleLarge
                )

                Text(
                    "Số ghi chú: " + state.noteCount
                )

                if (state.pendingSync) {
                    Text("Có thay đổi chờ đồng bộ")
                }

                TextButton(
                    onClick = {
                        // noteId này minh họa ID một ghi chú thật
                        // sẽ được người dùng chọn trong danh sách.
                        onEditNote("note-7")
                    }
                ) {
                    Text("Chỉnh sửa ghi chú minh họa")
                }
            }
        }
    }
}
```

Trong ứng dụng thật, `note-7` phải đến từ danh sách ghi chú thuộc sổ tay được tải qua repository và người dùng chọn; không hardcode ID từ dữ liệu minh họa. Màn chi tiết phải kiểm tra quyền theo người dùng hiện tại trước khi phát dữ liệu riêng tư.

### 10.4. Fragment thực hiện navigation bằng action hiện tại

```kotlin
onEditNote = { noteId ->
    findNavController().navigate(
        R.id.action_detail_to_editor,
        bundleOf("noteId" to noteId)
    )
},
onUp = {
    findNavController().navigateUp()
}
```

Lưu ý `navigateUp()` trong Navigation Component là một thao tác phân cấp và có thể khác **system Back** khi mở màn hình từ deep link hoặc task khác. Khi yêu cầu sản phẩm là “Up về Thư viện”, cần xem xét graph và xử lý phù hợp; không thay Back bằng Up trong mọi tình huống.

**Mọi điều hướng vẫn đi qua cùng `findNavController()` của Fragment.** Chính điểm này giúp migration riêng màn chi tiết không làm thay đổi cách các màn hình khác hoạt động.

## 11. Màn hình 3: chuyển trình sửa ghi chú, bảo toàn bản nháp

Màn hình chỉnh sửa có nhiều rủi ro hơn màn danh sách, vì người dùng có thể nhập dữ liệu khi:

- Chuyển sang app ngoài rồi quay lại;
- Xoay thiết bị;
- Fragment view bị hủy khi điều hướng;
- Room phát thay đổi cũ;
- WorkManager cập nhật trạng thái đồng bộ;
- Process bị hủy.

Vì vậy **không chỉ chuyển TextInputEditText thành OutlinedTextField**. Cần quyết định nơi nào sở hữu bản nháp và lúc nào nó được lưu bền vững.

### 11.1. State biểu mẫu

```kotlin
data class NoteEditorUiState(
    val noteId: String,
    val title: String = "",
    val body: String = "",
    val isSaving: Boolean = false,
    val isDirty: Boolean = false,
    val saveError: String? = null
) {
    val canSave: Boolean
        get() = title.isNotBlank() &&
            isDirty &&
            !isSaving
}
```

`isDirty` ở đây đại diện cho khác biệt giữa bản nháp và dữ liệu đã lưu gần nhất theo chính sách của ViewModel. Trong sản phẩm thực tế, có thể suy ra từ bản snapshot và revision thay vì duy trì một Boolean phải cập nhật thủ công; đặc biệt khi có autosave và nhiều kết quả save đến muộn.

### 11.2. Composable trình sửa

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorContent(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onUp: () -> Unit
) {
    Column(
        modifier = Modifier
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        TextButton(onClick = onUp) {
            Text("Về chi tiết")
        }

        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        state.saveError?.let { message ->
            Text(message)
        }

        Button(
            onClick = onSave,
            enabled = state.canSave,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                if (state.isSaving) {
                    "Đang lưu"
                } else {
                    "Lưu ghi chú"
                }
            )
        }
    }
}
```

Cần import `TextButton` và các thành phần Material 3 tương ứng. Đây là UI **stateless**; `ViewModel` cung cấp `state` và xử lý callback. Không tự gọi DAO, enqueue WorkManager hay navigate trong phần thân Composable.

### 11.3. ViewModel giữ bản nháp và lưu vào Room

Một giao diện repository:

```kotlin
data class NoteDraft(
    val id: String,
    val title: String,
    val body: String
)

interface NoteEditorRepository {
    fun observeSavedNote(
        noteId: String
    ): Flow<NoteDraft?>

    suspend fun saveLocal(
        draft: NoteDraft
    )
}
```

ViewModel có thể quản lý dữ liệu đang nhập độc lập với bản đã lưu:

```kotlin
class NoteEditorViewModel(
    private val repository: NoteEditorRepository,
    private val noteId: String
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        NoteEditorUiState(noteId = noteId)
    )

    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun changeTitle(value: String) {
        _uiState.update {
            it.copy(
                title = value,
                isDirty = true,
                saveError = null
            )
        }
    }

    fun changeBody(value: String) {
        _uiState.update {
            it.copy(
                body = value,
                isDirty = true,
                saveError = null
            )
        }
    }

    fun save() {
        val current = _uiState.value

        if (!current.canSave) return

        val snapshot = NoteDraft(
            id = current.noteId,
            title = current.title,
            body = current.body
        )

        viewModelScope.launch {
            _uiState.update {
                it.copy(isSaving = true)
            }

            try {
                repository.saveLocal(snapshot)

                _uiState.update { latest ->
                    latest.copy(
                        isSaving = false,
                        isDirty = (
                            latest.title != snapshot.title ||
                            latest.body != snapshot.body
                        )
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        saveError = "Không lưu được ghi chú"
                    )
                }
            }
        }
    }
}
```

Ví dụ cần import `ViewModel`, `viewModelScope`, `MutableStateFlow`, `StateFlow`, `asStateFlow`, `update`, `launch` và `CancellationException`. Nó chủ yếu minh họa **tách UI khỏi Room**, chưa bao gồm quy tắc phục hồi dữ liệu ban đầu từ `observeSavedNote` và bảo vệ hoàn chỉnh trước thao tác lưu đồng thời.

**Một vấn đề nghiệp vụ cần giải quyết trong production:** khi người dùng sửa A → lưu A → sửa tiếp B trong lúc save A đang chạy, ACK A không được xóa B. Mẫu dùng snapshot giúp tránh gán nội dung A lại vào form, nhưng cần cơ chế **revision/serialized save** nếu muốn chống double-save và writer cũ ghi đè dữ liệu mới. Không coi ví dụ ngắn này là giao thức autosave/đồng bộ hoàn chỉnh.

### 11.4. Không để quan sát Room ghi đè form đang sửa

Một phản ví dụ:

```kotlin
repository.observeSavedNote(noteId).collect { note ->
    // Sai nếu người dùng có bản nháp chưa lưu:
    _uiState.update {
        it.copy(
            title = note?.title.orEmpty(),
            body = note?.body.orEmpty()
        )
    }
}
```

Khi Room emit sau một sync hoặc một save cũ, việc chép lại vào form có thể làm mất ký tự người dùng vừa nhập.

Một cách tiếp cận rõ hơn:

- Khi form chưa dirty: nhận dữ liệu mới từ Room.
- Khi form dirty: không gán nội dung cũ vào input; có thể cập nhật metadata hoặc báo xung đột.
- Khi save thành công: chỉ xác nhận snapshot đã lưu; giữ bản sửa mới nếu đã phát sinh.
- Nếu dữ liệu quan trọng phải sống qua process death: lưu bản nháp trong Room/saved state thích hợp thay vì chỉ giữ ở RAM.

Những quy tắc này **không thay đổi** khi màn hình chuyển từ XML sang Compose.

## 12. Giữ Back, Up và xác nhận bỏ bản nháp

Một lỗi thường gặp khi migrate là thay nút XML Back bằng:

```kotlin
Button(onClick = { activity.finish() }) {
    Text("Quay lại")
}
```

Cách này **bỏ qua Fragment Navigation Back stack** và có thể đóng cả Activity khi người dùng chỉ muốn quay từ trình sửa về chi tiết. Với app đang dùng `NavHostFragment`, hãy gọi đúng navigation controller:

```kotlin
onUp = {
    findNavController().navigateUp()
}
```

Còn **system Back** được `NavHostFragment` xử lý theo back stack. Nếu màn chỉnh sửa có bản nháp chưa lưu, cần một chính sách nhất quán cho cả Back và Up.

### 12.1. BackHandler trong Compose có thể chặn Back

Compose cung cấp `BackHandler`:

```kotlin
import androidx.activity.compose.BackHandler

@Composable
fun EditorBackGuard(
    isDirty: Boolean,
    onAskDiscard: () -> Unit
) {
    BackHandler(enabled = isDirty) {
        onAskDiscard()
    }
}
```

Đặt `EditorBackGuard(...)` trong `NoteEditorContent` khi cần cảnh báo bỏ thay đổi. Khi `isDirty = false`, BackHandler không chiếm Back và Fragment Navigation có thể xử lý như bình thường.

**Đừng đăng ký hai Back handler độc lập** (một trong Fragment, một trong Compose) cùng xử lý cùng trạng thái không thống nhất. Việc này có thể mở hai dialog hoặc chặn Back không mong muốn.

### 12.2. Confirm dialog giữ logic ở UI

```kotlin
@Composable
fun DiscardChangesDialog(
    visible: Boolean,
    onDismiss: () -> Unit,
    onDiscard: () -> Unit
) {
    if (visible) {
        AlertDialog(
            onDismissRequest = onDismiss,
            title = { Text("Bỏ thay đổi?") },
            text = {
                Text(
                    "Những chỉnh sửa chưa lưu sẽ bị mất."
                )
            },
            confirmButton = {
                TextButton(onClick = onDiscard) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(onClick = onDismiss) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
```

Dialog chỉ quyết định tương tác. Khi người dùng xác nhận, callback từ Fragment thực hiện `findNavController().popBackStack()` hoặc logic Up phù hợp, không gọi `activity.finish()` bừa bãi.

### 12.3. Giữ state dialog đúng phạm vi

Trạng thái mở dialog có thể là state cục bộ `rememberSaveable` nếu chỉ là trình bày nhỏ, hoặc state trong ViewModel khi có quy tắc nghiệp vụ. Không đặt trong Room chỉ vì đang dùng Compose. Bản nháp ghi chú mới là dữ liệu cần bảo vệ bền vững.

## 13. ViewModel scopes khi Fragment và Compose cùng tồn tại

Một màn hình XML và một màn hình Compose có thể cùng quan sát ViewModel, nhưng phải xác định đúng **owner**.

| Phạm vi | API thường gặp trong Fragment | Khi dùng |
| --- | --- | --- |
| Fragment | `by viewModels()` | State riêng của một màn hình. |
| Activity | `by activityViewModels()` | State thật sự cần chia sẻ ở toàn Activity. |
| Navigation graph | `by navGraphViewModels(R.id.notes_graph)` | State chia sẻ trong một graph/flow. |

Màn danh sách có thể có `NotebookListViewModel` riêng, màn trình sửa có `NoteEditorViewModel` riêng. Nếu cần giữ việc chọn nhiều mục xuyên danh sách → chi tiết trong cùng graph, graph-scoped ViewModel có thể hợp lý.

### 13.1. Vì sao không dùng activityViewModels cho tất cả?

Nếu tất cả màn hình dùng một ViewModel toàn Activity chứa:

- `selectedNotebookId`;
- `editingNoteId`;
- `editorTitle`, `editorBody`;
- `searchQuery`;
- `isEditing`;
- `snackbarMessage`;

thì Back stack và vòng đời từng màn sẽ trở nên khó quản lý, có nguy cơ mở ghi chú A nhưng còn dữ liệu từ ghi chú B. Chia ViewModel theo **destination hoặc flow thực sự cần chia sẻ**, không gom vì mọi màn đều ở cùng Activity.

### 13.2. Khi nào state bị mất lúc Fragment view được tạo lại?

Khi `onDestroyView` chạy:

- Composition từ `ComposeView` bị dispose theo chiến lược đã chọn.
- `remember` state của composition đó không còn.
- `rememberSaveable` có thể được khôi phục nếu được hỗ trợ đúng saved state registry và ID ổn định.
- Fragment-scoped ViewModel có thể vẫn còn nếu Fragment instance/back stack scope vẫn sống.
- Room vẫn giữ dữ liệu đã commit.

**Không chuyển nội dung bản nháp quan trọng từ ViewModel/Room sang một `remember { mutableStateOf(...) }` duy nhất** chỉ vì code Compose trông ngắn hơn.

### 13.3. SavedStateHandle cho argument nhỏ

Ví dụ màn trình sửa nhận `noteId` từ Fragment arguments; ViewModel có thể dùng `SavedStateHandle` để lấy ID trong factory được cấu hình thích hợp:

```kotlin
class NoteEditorViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NoteEditorRepository
) : ViewModel() {

    private val noteId: String =
        checkNotNull(savedStateHandle["noteId"])

    // Tải ghi chú theo ID từ repository.
}
```

Đây là mẫu **thay thế** cho constructor nhận trực tiếp `noteId` ở phần 11. Không dùng đồng thời cả hai class trùng tên trong cùng source file. Cần đảm bảo owner và factory thực sự đưa Fragment arguments vào `SavedStateHandle`; nếu không, phải truyền ID qua factory có kiểm tra rõ.

Truyền ID nhỏ qua saved state phù hợp hơn việc đặt toàn bộ note body, ảnh hoặc danh sách vào Bundle.

## 14. Fragment Results và Activity Results khi chuyển UI

Ứng dụng cũ có thể dùng `FragmentResultListener` hoặc `ActivityResultLauncher` để nhận kết quả nhập/sửa. Khi chuyển giao diện sang Compose, phải xác định:

1. Kết quả là dữ liệu nghiệp vụ hay chỉ là một sự kiện UI?
2. Ai là chủ sở hữu đăng ký listener?
3. Listener gắn với Fragment lifecycle hay `viewLifecycleOwner`?
4. Có nguy cơ kết quả bị gửi/lắng nghe hai lần sau khi UI Compose được dựng lại không?

### 14.1. Giữ Fragment Result API nếu hai đích vẫn là Fragment

Ví dụ sau khi trình sửa đóng, chi tiết muốn cuộn đến ghi chú vừa chỉnh sửa:

```kotlin
// Bên trình sửa, trước khi pop:
parentFragmentManager.setFragmentResult(
    "note_edit_result",
    bundleOf("edited_note_id" to noteId)
)

// Bên màn chi tiết, đăng ký trong onViewCreated:
parentFragmentManager.setFragmentResultListener(
    "note_edit_result",
    viewLifecycleOwner
) { _, bundle ->
    val editedId =
        bundle.getString("edited_note_id")

    // Có thể cập nhật lựa chọn/cuộn theo ID;
    // nội dung thật vẫn đến từ Room Flow.
}
```

Đây là **mẫu API**, cần xác nhận hai Fragment tương tác với cùng `FragmentManager`. Không nên đẩy lại toàn bộ `NoteEntity` qua Fragment result nếu Room đã là nguồn dữ liệu. Dùng ID hoặc một kết quả nhỏ làm tín hiệu.

### 14.2. Tính đúng đắn trước tính thuận tiện

Room thay đổi sau lưu thường tự phát `Flow`. Nếu chi tiết chỉ cần hiển thị nội dung mới, có thể **không cần Fragment result** vì quan sát Room đã đủ. Fragment result thích hợp với hành vi một lần như cuộn tới item vừa sửa hoặc truyền kết quả chọn.

Không dùng cả Fragment result **và** observer Room để append cùng một item vào danh sách theo hai đường, nếu không sẽ dễ hiện bản ghi trùng.

### 14.3. Activity Result API trong màn Compose

Khi màn trình sửa cần chọn ảnh từ thư viện hoặc chọn tài liệu, có thể dùng `rememberLauncherForActivityResult` trong Composable và chuyển URI được chọn đến ViewModel/use case qua callback. Không bắt buộc giữ một Activity result listener riêng trong Fragment cho cùng thao tác nếu Compose đã sở hữu launcher.

Nhưng **không chuyển toàn bộ Activity Result logic cùng lúc** nếu mục tiêu của vòng migration đầu chỉ là thay layout. Giữ một chủ sở hữu rõ ràng và chuyển từng ranh giới có test.

## 15. Deep link: giữ route hiện tại, không điều hướng hai lần

Nếu graph cũ đã có:

```xml
<deepLink
    app:uri="https://notebooks.example.org/notebooks/{notebookId}" />
```

thì trong giai đoạn ComposeView **vẫn dùng chính graph đó**. Màn `NotebookDetailFragment` nhận `notebookId` như trước, rồi render bằng Compose. Bạn không cần tạo thêm một deep link của Navigation Compose để tới cùng đích.

```mermaid
flowchart TD
    A[Launcher] --> B[MainActivity + NavHostFragment]
    X[HTTPS link] --> B
    B --> G[Fragment Navigation Graph]
    G --> L[NotebookListFragment: ComposeView]
    G --> D[NotebookDetailFragment: ComposeView]
    G --> E[NoteEditorFragment: XML hoặc ComposeView]
    D --> VM[ViewModel / Repository / Room]
```

### 15.1. Bẫy xử lý hai lần

Sai hướng:

1. `NavHostFragment` xử lý deep link và chuyển đến `NotebookDetailFragment`.
2. Trong `onResume` của Activity hoặc `LaunchedEffect` của Composable, code lại đọc `intent.data`.
3. Code gọi `navigate(R.id.notebookDetailFragment, ...)` thêm lần nữa.

Kết quả có thể là hai đích chi tiết trong Back stack. Hãy để **Fragment Navigation graph** xử lý link ở giai đoạn trung gian và chỉ dùng code bổ sung nếu có một yêu cầu thực sự chưa được graph xử lý.

### 15.2. Cần xác thực URL và quyền

Một HTTPS link có thể chứa ID sai định dạng hoặc trỏ đến sổ tay không thuộc quyền người dùng. Không dựa vào việc link được xác minh bởi Android App Links để bỏ qua authorization.

Lớp dữ liệu phải phân biệt:

- ID/URL không hợp lệ;
- chưa đăng nhập;
- không có quyền;
- offline và chưa có bản cached;
- sổ tay bị xóa;
- lỗi tải tạm thời.

Compose mới và XML cũ nên tuân cùng quy tắc này vì cùng sử dụng Repository/ViewModel.

## 16. WorkManager và offline-first không thuộc UI Fragment hay Composable

Khi một Fragment cũ có code:

```kotlin
override fun onResume() {
    super.onResume()
    syncEverything()
}
```

một migration tốt không đơn giản chuyển nó thành:

```kotlin
@Composable
fun NotebookListContent() {
    // Sai: mỗi recomposition có thể gọi lại.
    syncEverything()
}
```

Thay vào đó:

- **Repository** là ranh giới của dữ liệu Room và remote;
- **Use case / sync scheduler** quyết định có cần đồng bộ hay không;
- **WorkManager** thực hiện công việc bền vững theo điều kiện và chính sách retry;
- **ViewModel** expose trạng thái;
- **Compose** quan sát và phát callback người dùng.

Ví dụ người dùng nhấn “Đồng bộ ngay”:

```kotlin
@Composable
fun SyncButton(
    isSyncing: Boolean,
    onSyncRequest: () -> Unit
) {
    TextButton(
        enabled = !isSyncing,
        onClick = onSyncRequest
    ) {
        Text(
            if (isSyncing) {
                "Đang đồng bộ"
            } else {
                "Đồng bộ ngay"
            }
        )
    }
}
```

Callback đi lên Fragment/route rồi đến ViewModel/use case. Scheduler nên có chính sách tránh enqueue trùng khi hai sự kiện tới gần nhau, ví dụ **unique work** theo tài khoản/sổ tay khi phù hợp. Dữ liệu cập nhật từ Room Flow sẽ tới cả XML và Compose mà không cần reload thủ công theo nguồn màn hình.

### 16.1. Không trộn “đã lưu” và “đã đồng bộ”

Nếu người dùng sửa ghi chú, việc Room commit thành công chỉ cho phép hiển thị **“Đã lưu trên thiết bị”**. Khi WorkManager chưa xác nhận server, UI có thể tiếp tục hiển thị **“Chờ đồng bộ”**.

Dù UI được viết bằng XML hay Compose, **nguồn thông tin trạng thái** phải giống nhau. Đừng để Fragment cũ báo “Đã lưu” còn màn Compose mới báo “Đã đồng bộ” chỉ vì hai màn dùng các cờ khác nhau.

## 17. Hành vi của app bar, Back và gesture sau migration

Một màn hình XML cũ có thể dùng `Toolbar` được NavigationUI kết nối với `NavController`. Khi thay nó bằng Compose `TopAppBar`, cần giữ ý nghĩa tương đương:

```kotlin
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotebookTopBar(
    title: String,
    onUp: () -> Unit
) {
    TopAppBar(
        title = { Text(title) },
        navigationIcon = {
            IconButton(onClick = onUp) {
                Icon(
                    imageVector =
                        Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "Quay lại"
                )
            }
        }
    )
}
```

Mã cần import Material Icons, `TopAppBar`, `IconButton`, `Icon` và `ExperimentalMaterial3Api`. Nút hiển thị một **ý định Up**, còn Fragment callback quyết định cách gọi `findNavController().navigateUp()` theo graph.

### 17.1. Đừng mất cử chỉ Back do thêm BackHandler

Không cần thêm `BackHandler` vào mọi màn Compose. Với màn không có trạng thái cần chặn, `NavHostFragment` đã quản lý Back. Chỉ dùng `BackHandler(enabled = true)` khi có lý do rõ như **xác nhận bỏ bản nháp**, đồng thời bảo đảm hành vi khi hết dirty được trả lại cho navigation mặc định.

Nếu app target phiên bản Android có **predictive back**, cần thử cử chỉ thật và cấu hình navigation tương ứng. Không suy rằng nút Up hoạt động đồng nghĩa predictive back cũng ổn.

### 17.2. Quay về màn trước khác với tạo mới màn trước

Sai:

```kotlin
onUp = {
    findNavController().navigate(
        R.id.notebookListFragment
    )
}
```

Mã đó có thể **thêm** một màn danh sách mới vào stack dù danh sách cũ đã có. Khi chỉ muốn quay về, `navigateUp()` hoặc `popBackStack()` theo graph thường thích hợp hơn. Nếu màn được mở qua deep link và không có màn cha trong stack, cần một chính sách Up có chủ đích; không thay bằng navigate mù quáng.

## 18. Kiểm thử từng giai đoạn thay vì chờ chuyển xong cả ứng dụng

Mỗi lần chuyển một Fragment, kiểm tra cả **giao diện** lẫn **điều hướng kết hợp XML và Compose**.

### 18.1. Ma trận migration ba màn

| Giai đoạn | Danh sách | Chi tiết | Trình sửa | Luồng cần kiểm thử |
| --- | --- | --- | --- | --- |
| 0 | XML | XML | XML | Baseline. |
| 1 | **ComposeView** | XML | XML | Compose → XML, Back → Compose. |
| 2 | **ComposeView** | **ComposeView** | XML | Compose → Compose → XML, Back từng bước. |
| 3 | **ComposeView** | **ComposeView** | **ComposeView** | Toàn UI Compose nhưng graph vẫn Fragment. |
| 4 (tùy chọn) | Compose destination | Compose destination | Compose destination | Chuyển riêng sang Navigation Compose, test lại deep links/Back. |

Một lợi ích của bảng này: ở giai đoạn 1, nếu Back từ XML chi tiết về Compose danh sách bị lỗi, bạn biết phạm vi hẹp hơn nhiều so với khi đã thay cả ba màn và graph.

### 18.2. Test Composable riêng bằng fake state

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotebookListContentTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun clickingRowPassesCorrectNotebookId() {
        var clickedId: String? = null

        composeRule.setContent {
            MaterialTheme {
                NotebookListContent(
                    state = NotebookListUiState(
                        items = listOf(
                            NotebookRowUi(
                                id = "nb-42",
                                title = "Học Android",
                                noteCount = 3,
                                waitingForSync = false
                            )
                        )
                    ),
                    onOpenNotebook = { id ->
                        clickedId = id
                    }
                )
            }
        }

        composeRule.onNodeWithText("Học Android")
            .assertExists()
            .performClick()

        assertEquals("nb-42", clickedId)
    }
}
```

Test này **không cần NavController thật** vì Composable chỉ có callback. Nó xác nhận đúng ID được gửi khi nhấn dòng. Nếu semantics tree của `ListItem` được gộp khác theo phiên bản thư viện, có thể tìm ancestor click hoặc gắn `testTag` cho dòng.

### 18.3. Test navigation với FragmentScenario/Navigation testing

Một test integration cần kiểm tra:

1. `NotebookListFragment` render ComposeView.
2. Click một item tạo `navigate(action_list_to_detail, notebookId)` đúng.
3. Destination được chuyển thành `NotebookDetailFragment`.
4. Back quay lại danh sách; không tạo Activity mới.
5. Deep link vẫn vào đúng destination ID.
6. Nếu view bị hủy/tạo lại, state đến từ ViewModel/Room chứ không mất dữ liệu đã lưu.

Với `FragmentScenario` và `TestNavHostController`, có thể gắn controller giả bằng API Navigation testing thích hợp, hoặc chạy instrumented test trên Activity có `NavHostFragment` thật. Cần xem cách thiết lập NavigationUI/Fragment trong phiên bản AndroidX của dự án; một Composable UI test **không tự chứng minh** Fragment graph có action hợp lệ.

### 18.4. Kiểm tra Room và ViewModel riêng

- DAO phát `Flow` khi thêm/cập nhật sổ tay.
- ViewModel ánh xạ đúng `NotebookRowUi`.
- Người dùng chuyển màn, Room tiếp tục có dữ liệu.
- Lưu bản nháp thành công cập nhật repository; màn chi tiết nhận thay đổi qua Flow.
- Offline và sync pending hiển thị nhất quán ở XML và Compose.
- Nếu WorkManager đồng bộ thất bại, UI báo đúng trạng thái mà không mất dữ liệu local.

### 18.5. Kiểm tra lifecycle và accessibility

Thử:

- Xoay dọc/ngang khi đang ở màn ComposeView.
- Chuyển đi rồi Back về một Fragment mà view đã được tạo lại.
- Chuyển app vào nền và quay lại.
- Mở/đóng bàn phím ở form.
- Font lớn, dark theme, TalkBack, vùng chạm icon.
- Đưa app qua process death trong môi trường thử; xác nhận dữ liệu đã lưu và ID được khôi phục.

Nếu màn ComposeView có `rememberSaveable`, kiểm tra khôi phục state nhỏ; nếu bản nháp quan trọng, **kiểm tra persistence của bản nháp** riêng.

## 19. Khi nào mới chuyển Navigation Component sang Navigation Compose?

Sau giai đoạn 3, UI đã dùng Compose nhưng vẫn tồn tại Fragment chỉ làm wrapper. Lúc này có thể cân nhắc chuyển sang Navigation Compose **như một thay đổi độc lập**.

### 19.1. Điều kiện nên có trước khi quyết định

- Mọi destination trong flow đã là Composable hoặc có kế hoạch chuyển phần còn lại.
- Không còn phụ thuộc không được xử lý vào Fragment result, Fragment lifecycle callbacks hoặc graph-scoped ViewModel theo API cũ.
- Đã ghi lại deep link, action, arguments, Back/Up và các luồng auth.
- Composable đã nhận state/callback, ít phụ thuộc trực tiếp Fragment.
- Có test cho từng luồng quan trọng và các trạng thái lỗi/offline.

**Không bắt buộc phải chuyển:** ứng dụng có thể tiếp tục dùng Compose UI bên trong Fragment Navigation lâu dài nếu hợp lý.

### 19.2. Đừng đổi graph mà vẫn gọi findNavController từ Composable

Khi chuyển hoàn toàn sang Navigation Compose, boundary điều hướng thường chuyển thành callback dùng `NavHostController` của Compose.

Ví dụ mô tả cấu trúc mới:

```kotlin
@Serializable
data object LibraryRoute

@Serializable
data class NotebookRoute(
    val notebookId: String
)

@Serializable
data class EditorRoute(
    val noteId: String
)

@Composable
fun NotebookComposeNavHost() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = LibraryRoute
    ) {
        composable<LibraryRoute> {
            NotebookListContent(
                state = NotebookListUiState(),
                onOpenNotebook = { notebookId ->
                    navController.navigate(
                        NotebookRoute(notebookId)
                    )
                }
            )
        }

        composable<NotebookRoute> { entry ->
            val route = entry.toRoute<NotebookRoute>()

            NotebookDetailContent(
                state = NotebookDetailUiState.Loading,
                onEditNote = { noteId ->
                    navController.navigate(
                        EditorRoute(noteId)
                    )
                },
                onUp = { navController.navigateUp() }
            )
        }

        composable<EditorRoute> { entry ->
            val route = entry.toRoute<EditorRoute>()

            // Ở sản phẩm thật: ViewModel theo back stack entry
            // dùng noteId từ route để nạp dữ liệu.
            Text("Trình sửa ghi chú: " + route.noteId)
        }
    }
}
```

Đây là sơ đồ Kotlin **minh họa chuyển trách nhiệm routing**. Các `UiState` giả chỉ giúp nhìn thấy cấu trúc; khi triển khai thật phải gắn Repository/ViewModel và điều kiện quyền phù hợp. Cần dependency `navigation-compose` phiên bản hỗ trợ typed routes, Kotlin serialization, cùng các import `@Serializable`, `NavHost`, `composable`, `rememberNavController`, `toRoute` tương ứng.

Sau khi chuyển navigation:

- Không còn `NavHostFragment` quản lý cùng luồng.
- Fragment action IDs được thay bằng typed routes.
- ViewModel scope theo `NavBackStackEntry` của Navigation Compose.
- Deep links được khai báo lại theo cơ chế của graph mới và manifest.
- Cần test Back, Up, deep link, process death và task behavior **lần nữa**.

**Không chỉ thêm `navigation-compose` rồi cho rằng migration đã hoàn tất.** Đây là một dự án thay routing riêng với những yêu cầu nghiệm thu của nó.

### 19.3. Tránh dựng hai nguồn sự thật navigation trong một Activity

Không để cả `FragmentContainerView` chứa `NavHostFragment` **và** một `NavHost` Compose full-screen đều tự quyết định màn hình hiển thị cho cùng luồng. Nếu cần một giai đoạn giao thoa đặc biệt, phải thiết kế rõ router nào chịu trách nhiệm cho phần nào, cách chuyển quyền điều hướng và back dispatch, rồi kiểm thử. Với đa số ứng dụng sổ tay vừa và nhỏ, chuyển UI bằng ComposeView trước là con đường ít rủi ro hơn.

## 20. Kế hoạch rollout theo từng bước

Một migration tốt không chỉ viết code mà còn giúp nhóm **phát hiện lỗi sớm và có thể quay lại màn hình cũ** khi cần.

| Bước | Thay đổi | Kiểm tra bắt buộc | Điều kiện hoàn thành |
| --- | --- | --- | --- |
| 0. Baseline | Chưa đổi UI | Back/Up/deep link, dữ liệu Room, XML test. | Có kịch bản so sánh. |
| 1. Danh sách | `NotebookListFragment` trả `ComposeView`. | Chọn sổ tay, Back từ chi tiết XML, loading/empty/error. | Không thay action/route. |
| 2. Chi tiết | `NotebookDetailFragment` dùng Compose UI. | ID, deep link, quyền, mở editor XML, Up. | Cùng Repository, không lộ data. |
| 3. Trình sửa | `NoteEditorFragment` dùng Compose UI. | Nhập/lưu, dirty draft, IME, Back, lifecycle. | Không mất dữ liệu, Room cập nhật đúng. |
| 4. Theo dõi | Giám sát crash, ANR, navigation behavior. | Cold/warm start và thiết bị nhiều kích thước. | Rủi ro có thể chấp nhận. |
| 5. Tùy chọn | Đổi sang Navigation Compose. | Toàn bộ test navigation và deep link. | Không còn hai controller cho cùng flow. |

### 20.1. Có cần feature flag?

Với màn hình rủi ro cao như trình sửa, có thể giữ hai implementation UI trong giai đoạn thử nghiệm, chọn theo build variant hoặc feature flag. Tuy nhiên:

- Flag chỉ chọn **renderer** (`XML` hoặc `ComposeView`), không nên đổi dữ liệu nghiệp vụ.
- Không tạo hai navigation graph độc lập cùng điều hướng đến màn ghi chú rồi cho rằng hai bản tương đương.
- Người dùng đang trong session cần hành vi ổn định, tránh đổi renderer giữa lúc có bản nháp chưa lưu.
- Khi migration đã ổn định, loại bỏ implementation cũ để giảm chi phí bảo trì.

### 20.2. Đo những gì để biết migration an toàn?

- Crash/ANR theo màn hình;
- Lỗi `IllegalArgumentException` do action navigate sai destination;
- Lỗi Back stack hoặc navigation lặp;
- Thời gian hiển thị màn danh sách;
- Mức độ giật khi cuộn danh sách lớn;
- Mất state khi tạo lại view;
- Lỗi ghi dữ liệu, số lần sync WorkManager bất thường;
- Phản hồi accessibility và các tình huống form trên màn hình nhỏ.

Việc UI dùng Compose không tự bảo đảm nhanh hơn hoặc ít lỗi hơn; số liệu cần được đo trên workload và thiết bị thực tế.

## 21. Bài thực hành: chuyển ba Fragment của sổ tay mà không đổi hành vi

### 21.1. Dữ kiện

Ứng dụng có ba đích trong `notes_graph`:

| Destination | Đầu vào | UI hiện tại | Action ra |
| --- | --- | --- | --- |
| `notebookListFragment` | Không có ID | XML + RecyclerView | `action_list_to_detail` |
| `notebookDetailFragment` | `notebookId: String` | XML + TextViews | `action_detail_to_editor` |
| `noteEditorFragment` | `noteId: String` | XML + EditTexts | Back/Up, Lưu Room |

Room có:

```text
notebookId = "nb-42"
title      = "Học Android"
noteId     = "note-7"
noteTitle  = "Jetpack Compose"
syncState  = PENDING
```

App có deep link giả định:

```text
https://notebooks.example.org/notebooks/nb-42
```

WorkManager thực hiện đồng bộ khi có mạng. Dữ liệu trong Room là nguồn hiển thị cục bộ. **Giả định** người dùng hiện tại có quyền đọc sổ tay `nb-42` và ghi chú `note-7`; các ID là dữ liệu minh họa, không phải ID ngoài đời thật.

### 21.2. Nhiệm vụ

1. Giải thích vì sao nên **giữ `NavHostFragment` và graph XML** khi chuyển riêng màn danh sách.
2. Viết một `ComposeView` trong `NotebookListFragment` và chọn chiến lược dispose thích hợp.
3. Viết Composable danh sách nhận `NotebookListUiState` và callback `onOpenNotebook(id)`.
4. Khi bấm `nb-42`, chỉ rõ Fragment cần gọi action nào và truyền argument nào.
5. Chuyển màn chi tiết sang Compose, vẫn dùng argument `notebookId` từ Fragment Navigation; nêu cách kiểm tra ID/quyền.
6. Khi bấm sửa `note-7`, gọi action nào, truyền argument nào?
7. Ở trình sửa, bản nháp nên do `remember`, ViewModel hay Room sở hữu? Phân biệt dữ liệu tạm với dữ liệu cần giữ sau process death.
8. Khi người dùng nhấn Back từ trình sửa, điều gì nên xảy ra nếu có bản nháp dirty? Nếu không dirty thì sao?
9. Nếu Room phát ghi chú vừa đồng bộ, cả màn XML chưa chuyển và màn Compose đã chuyển phải cập nhật qua cơ chế nào?
10. Nếu deep link `nb-42` đến khi màn chi tiết đã là ComposeView, bạn có cần thêm một Navigation Compose `NavHost` nữa không?
11. Liệt kê tối thiểu sáu ca kiểm thử cho giai đoạn danh sách Compose, chi tiết Compose, editor XML.
12. Khi nào mới nên chuyển hệ thống điều hướng sang Navigation Compose và phải kiểm tra lại những gì?

### 21.3. Tự đối chiếu

<details>
<summary>Hướng giải tham khảo</summary>

**1.** Giữ `NavHostFragment` để action IDs, arguments, deep link và Back stack vẫn do một bộ điều hướng quản lý. Chỉ thay phần View của từng Fragment.

**2.** Trong `onCreateView`, trả về `ComposeView(requireContext())`, gọi `setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed)` và `setContent { ... }`. Nếu dùng XML ComposeView, dùng ID ổn định và thiết lập content một lần cho view.

**3.** Composable nhận `state` và `onOpenNotebook`; không import NavController, Fragment hay Room DAO. Danh sách dùng `LazyColumn` và key ổn định theo ID.

**4.** Fragment gọi `findNavController().navigate(R.id.action_list_to_detail, bundleOf("notebookId" to "nb-42"))` hoặc Safe Args tương ứng.

**5.** Fragment vẫn nhận `notebookId` từ args/Safe Args, ViewModel tải dữ liệu qua repository/Room; kiểm tra ID và quyền trước khi hiển thị nội dung riêng tư. Compose chỉ render state.

**6.** `findNavController().navigate(R.id.action_detail_to_editor, bundleOf("noteId" to "note-7"))`.

**7.** State biểu mẫu thuộc ViewModel theo destination/flow phù hợp; `rememberSaveable` dành cho state UI nhỏ; Room dùng cho bản nháp quan trọng cần tồn tại bền vững. Không lưu note body dài chỉ trong `remember` nếu có yêu cầu khôi phục.

**8.** Nếu dirty, theo yêu cầu sản phẩm hãy xác nhận bỏ thay đổi hoặc lưu bản nháp; nếu không dirty, Back mặc định của Fragment Navigation có thể pop về chi tiết. Không gọi `activity.finish()` khi muốn quay một đích.

**9.** XML và Compose đều quan sát cùng repository/Room `Flow`; XML thu thập theo `viewLifecycleOwner`/`repeatOnLifecycle`, Compose dùng `collectAsStateWithLifecycle`.

**10.** Không. Giữ deep link trong Fragment graph cũ; chuyển sang Navigation Compose là một dự án riêng sau này.

**11.** Test Compose list click ID, Compose → XML navigation, Back XML → Compose, detail argument đúng, deep link vào Compose detail, editor lưu Room, draft khi xoay, WorkManager sync state, font lớn và TalkBack.

**12.** Khi các destination đã là Composable, các phụ thuộc Fragment đã có phương án xử lý, và test đã đủ để bảo vệ hệ thống. Sau khi chuyển phải kiểm thử lại routes, arguments, scope của ViewModel, deep link, Up/Back, Recents, process death và dữ liệu offline.

</details>

## 22. Sai lầm thường gặp trong chuyển đổi từng màn

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đổi Fragment graph cùng lúc với layout mọi màn | Không biết lỗi đến từ UI hay navigation. | Chia bước: UI trước, navigation sau. |
| Tạo `rememberNavController()` trong Fragment ComposeView đang có NavHostFragment | Hai Back stack cạnh tranh. | Compose gửi callback; Fragment điều hướng. |
| Gọi `findNavController().navigate(...)` ngay trong composition | Recomposition làm navigate lặp. | Gọi trong callback sự kiện thật. |
| Dùng `activity.finish()` để quay về chi tiết | Đóng task thay vì pop destination. | Dùng `navigateUp()`/`popBackStack()` đúng graph. |
| Giữ composition đến `Fragment.onDestroy` thay vì view lifecycle | Có thể giữ view cũ khi back stack đổi. | `DisposeOnViewTreeLifecycleDestroyed`. |
| Gọi lại `setContent` khi mỗi Flow emit | Tái tạo composition, mất state và overhead. | setContent một lần; để state-driven recomposition. |
| Thu thập Flow theo lifecycle của Fragment khi đang cập nhật binding view | Cập nhật view đã hủy. | Dùng `viewLifecycleOwner` hoặc Compose lifecycle collection. |
| Chuyển toàn bộ Room Entity qua navigation Bundle | Phụ thuộc schema, IPC lớn, khó khôi phục. | Truyền ID nhỏ, lấy dữ liệu ở repository. |
| Đổi ViewModel scope không đánh giá | Dữ liệu form lẫn giữa các màn. | Scope theo destination/graph có chủ đích. |
| Coi Room emission mới nhất là luôn được ghi đè dirty form | Mất nội dung đang sửa. | Phân biệt draft đang nhập và dữ liệu đã commit. |
| Sync WorkManager trực tiếp trong Composable | Recomposition có thể tạo việc trùng. | Scheduler/use case quản lý công việc. |
| Tạo thêm Navigation Compose deep link khi Fragment graph còn xử lý | Mở hai màn chi tiết hoặc hai lần xử lý. | Chỉ một nơi sở hữu link/navigation. |
| Sử dụng BackHandler vô điều kiện | Chặn system Back mặc định. | Chỉ bật khi cần xác nhận/flow riêng. |
| Chỉ test giao diện Compose không test Fragment actions | Click callback đúng nhưng action graph có thể sai. | Thêm navigation integration tests. |
| Chuyển XML → Compose nhưng bỏ quên accessibility | Các nhãn, focus, touch target có thể thay. | Test TalkBack/font lớn/light-dark theme. |
| Dùng feature flag đổi renderer giữa lúc đang nhập | Có thể mất bản nháp và trạng thái focus. | Chọn renderer ổn định theo phiên, giữ draft đúng tầng. |
| Chuyển Navigation Compose khi còn nhiều Fragment chưa có phương án | Không thể đơn giản thay mọi Fragment bằng composable destination. | Lập kế hoạch riêng, hoàn thành/chuyển luồng trước. |

## 23. Checklist nghiệm thu bài học

- [ ] Đã ghi baseline chọn sổ tay, mở ghi chú, Back/Up, deep link.
- [ ] Migration có các giai đoạn độc lập cho danh sách, chi tiết và trình sửa.
- [ ] Khi dùng Fragment Navigation, chỉ có `NavHostFragment` sở hữu navigation của cùng flow.
- [ ] `ComposeView` có `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed`.
- [ ] Nếu đặt ComposeView trong XML, có ID ổn định và setup đúng một lần.
- [ ] Composable chỉ nhận UI state/callback, không tự truy cập DAO/NavController cũ.
- [ ] Fragment xử lý `findNavController().navigate(...)` từ callback onClick.
- [ ] Action IDs, arguments và deep links của Fragment graph được giữ ở giai đoạn UI migration.
- [ ] ID được truyền thay vì toàn bộ entity/danh sách lớn.
- [ ] ViewModel có scope thích hợp với destination/graph.
- [ ] Room/Repository vẫn cung cấp cùng dữ liệu cho cả XML và Compose.
- [ ] Compose dùng `collectAsStateWithLifecycle` hoặc tương đương lifecycle-aware.
- [ ] Không xử lý deep link hai lần và không navigate từ thân composition.
- [ ] Nút Up không làm stack thêm màn hình dư; system Back hoạt động đúng.
- [ ] Dirty form được xử lý rõ khi Back/Up hoặc đổi màn.
- [ ] Bản nháp cần tồn tại bền vững được lưu đúng nguồn, không phụ thuộc View instance.
- [ ] WorkManager được lập lịch ở tầng phù hợp, không theo mỗi lần recompose.
- [ ] Trạng thái “đã lưu cục bộ” và “đã đồng bộ server” được phân biệt.
- [ ] Có test UI Composable và integration test Fragment Navigation.
- [ ] Có test deep link, cold/warm start, rotation, process death và offline.
- [ ] Đã kiểm tra accessibility, font lớn, IME, Back gesture.
- [ ] Chỉ chuyển sang Navigation Compose khi có kế hoạch graph/arguments/scope riêng.
- [ ] Mỗi giai đoạn có thể xác minh và rollback renderer mà không đổi dữ liệu nghiệp vụ.

## 24. Tài liệu tham khảo chính thức

- [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView`, view composition strategy, interoperability.
- [Android Developers — Migrate existing View-based apps to Compose](https://developer.android.com/develop/ui/compose/migrate/migration-strategy): chiến lược chuyển đổi theo từng phần.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): routes và navigation sau khi các màn đã dùng Compose.
- [Android Developers — Navigation component](https://developer.android.com/guide/navigation): navigation graph, actions, back stack.
- [Android Developers — Migrate Navigation to Compose](https://developer.android.com/develop/ui/compose/migrate/migration-scenarios/navigation): chuyển từ Navigation Fragment sang Compose và các điều kiện.
- [Android Developers — Lifecycle-aware state collection](https://developer.android.com/develop/ui/compose/state#other-supported-types-of-state): thu thập `Flow` theo lifecycle trong Compose.
- [Android Developers — ViewModel scope](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý trạng thái theo vòng đời.
- [Android Developers — Fragment communication](https://developer.android.com/guide/fragments/communicate): Fragment results, ViewModel dùng chung.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): `SavedStateHandle` và khôi phục state.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu trữ local và Flow.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn sự thật và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững.

**Ghi nhớ:** **Chuyển từng màn của sổ tay sang Compose** không đồng nghĩa phải đổi Navigation ngay. Khi ứng dụng đang có `NavHostFragment` và graph XML, hãy giữ một controller điều hướng, nhúng `ComposeView` vào từng Fragment, hủy composition theo vòng đời **Fragment view**, truyền callback từ Composable để Fragment navigate, và để ViewModel/Room/WorkManager tiếp tục sở hữu state/nghiệp vụ. Chỉ sau khi UI mới đã được nghiệm thu và các đích đã sẵn sàng, hãy cân nhắc chuyển toàn bộ routing sang Navigation Compose như một thay đổi riêng có kiểm thử Back, Up và deep link.
