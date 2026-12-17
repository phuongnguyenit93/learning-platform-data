# Đưa Compose vào Fragment bằng ComposeView

Một ứng dụng Android đang dùng **Fragment, XML layout và ViewBinding** có thể muốn chuyển dần sang **Jetpack Compose** mà không viết lại toàn bộ hệ thống điều hướng. Ví dụ, màn hình chi tiết ghi chú hiện là một `NoteDetailFragment`, phần tiêu đề vẫn là `TextView`, nhưng nhóm muốn thay vùng chỉnh sửa bằng `OutlinedTextField` và nút **Lưu** của Material 3.

**`ComposeView` là cầu nối để hiển thị composable bên trong cây Android View.** Bạn có thể đặt nó trong XML cùng các widget cũ, hoặc trả một `ComposeView` làm root của Fragment để chuyển hẳn một màn hình sang Compose mà vẫn giữ Fragment làm đơn vị điều hướng. Khi làm vậy, điểm dễ sai nhất không phải cú pháp `setContent`, mà là **vòng đời View của Fragment**, cách quản lý trạng thái, dependency và việc điều hướng trở lại.

Bài này thuộc chương **Fragment và chuyển đổi** của module **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel và luồng dữ liệu; lưu ghi chú qua Room; hỗ trợ offline-first và WorkManager; kiểm thử trước khi phát hành Google Play. Nội dung hướng dẫn hai chiến lược di trú, ví dụ từng bước, quy tắc xử lý lifecycle và một kế hoạch kiểm thử thực tế.

> **Lưu ý về phạm vi:** `ComposeView` là giải pháp tương thích trong giai đoạn chuyển đổi ứng dụng **Views + Fragments**. Với ứng dụng mới hoàn toàn dùng Compose, kiến trúc một Activity cùng hệ thống điều hướng Compose/Navigation 3 thường phù hợp hơn. Bài không yêu cầu xóa Fragment ngay hoặc đồng thời dùng hai hệ điều hướng.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Giải thích `ComposeView` nằm ở đâu trong cây Android View và gọi `setContent` để dựng UI Compose như thế nào.
2. Chọn giữa **thêm ComposeView vào XML hiện có** và **dùng ComposeView làm root trong `onCreateView`**.
3. Thiết lập `ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed` cho ComposeView được Fragment sở hữu.
4. Phân biệt **vòng đời Fragment**, **vòng đời View**, **composition**, **ViewModel** và **dữ liệu đã lưu**.
5. Kết nối UI Compose với `StateFlow` của ViewModel và callback theo nguyên tắc **state đi xuống, sự kiện đi lên**.
6. Tương tác với ViewBinding/Android View mà không tạo hai nguồn dữ liệu mâu thuẫn.
7. Giữ trạng thái có chủ đích khi xoay màn hình, chuyển Fragment vào back stack hoặc phục hồi tiến trình.
8. Hiểu vì sao nhiều `ComposeView` trong cùng một layout cần **ID duy nhất** để hỗ trợ lưu state.
9. Phối hợp Fragment Navigation và callback Back/Up mà không vô tình tạo hai bộ back stack.
10. Viết Compose Preview, unit test và kiểm thử Fragment lifecycle/interop trên emulator hoặc thiết bị.

**Kiến thức cần có:** Kotlin cơ bản, `Fragment`, XML layout, `onCreateView`/`onViewCreated`, `@Composable`, `StateFlow` và ViewModel. Ví dụ sử dụng Material 3. Các đoạn minh họa tách theo trách nhiệm để có thể ghép vào dự án đã cấu hình dependency phù hợp.

## 2. Tình huống: chuyển màn hình ghi chú theo từng phần

Ứng dụng sổ tay đang có:

```text
MainActivity
└── FragmentContainerView / NavHostFragment
    ├── NotesListFragment
    └── NoteDetailFragment
        └── fragment_note_detail.xml
            ├── TextView: tiêu đề
            ├── TextView: nội dung
            └── Button: Lưu
```

Nhóm muốn viết vùng nhập ghi chú mới bằng Compose nhưng chưa thể di chuyển tất cả màn hình, vì các chức năng khác vẫn phụ thuộc Fragment/Navigation Component cũ.

Có hai lựa chọn:

| Chiến lược | Cấu trúc | Phù hợp khi |
| --- | --- | --- |
| **A. Compose trong XML** | Fragment inflate XML; một phần layout chứa `ComposeView`. | Chỉ thay một card, form hoặc khu vực màn hình; vẫn giữ toolbar, RecyclerView hay ViewBinding. |
| **B. Compose làm root của Fragment** | `onCreateView` trả trực tiếp `ComposeView`. | Toàn bộ nội dung một Fragment đã chuyển sang Compose, nhưng Activity/Fragment navigation vẫn giữ. |

**Không cần đổi hệ điều hướng trước khi thay UI.** Bạn có thể giữ một `NoteDetailFragment` được mở bằng Navigation Component của Fragment, trong khi phần thân của Fragment dùng toàn bộ composable.

### 2.1. Những gì cần giữ ổn định trong lúc di trú

- ID ghi chú đang xem/sửa.
- ViewModel và quy tắc validation/lưu dữ liệu.
- Repository/Room và nguồn sự thật cho nội dung.
- Đường điều hướng Danh sách → Chi tiết → Back.
- Thông báo lỗi, trạng thái đang lưu/đã lưu và dữ liệu chưa lưu.
- Quyền truy cập/tài khoản khi ứng dụng có đồng bộ.
- Khả năng dùng bàn phím, TalkBack và chế độ font lớn.

**Thay UI toolkit không có nghĩa phải thay domain model hoặc DAO.** Nếu repository đã trả `Flow<Note>`, màn hình Compose mới có thể tiếp tục sử dụng qua ViewModel.

## 3. `ComposeView` hoạt động như thế nào?

`ComposeView` thuộc package `androidx.compose.ui.platform` và là một **Android View**. Nó được đo, bố trí và gắn vào cửa sổ như các View khác, nhưng hiển thị nội dung được cung cấp bởi một hàm `@Composable`.

```mermaid
flowchart TD
    A["Activity / Fragment View hierarchy"] --> B["LinearLayout hoặc FrameLayout"]
    B --> C["TextView / RecyclerView cũ"]
    B --> D["ComposeView"]
    D --> E["Composition"]
    E --> F["MaterialTheme"]
    F --> G["NoteEditorContent()"]
    G --> H["StateFlow/ViewModel callbacks"]
```

Khi gọi:

```kotlin
composeView.setContent {
    MaterialTheme {
        Text("Xin chào Compose")
    }
}
```

`ComposeView` tạo hoặc cập nhật composition theo cơ chế của Compose, còn các thao tác tương tác được xử lý qua UI bên trong nó. **Recomposition** có thể xảy ra khi state đổi, mà không cần inflate lại cả XML.

### 3.1. Những thứ không giống nhau

| Thành phần | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| `ComposeView` | View chứa nội dung Compose. | Toàn bộ Fragment hoặc ViewModel. |
| **Composition** | Cây UI Compose đang được quản lý/render. | Dữ liệu Room đã lưu. |
| **Recomposition** | Đánh giá lại UI Compose khi state phù hợp thay đổi. | `onCreateView` phải chạy lại. |
| **Fragment lifecycle** | Vòng đời đối tượng Fragment. | Vòng đời của View Fragment. |
| **Fragment View lifecycle** | Vòng đời cây View được tạo bởi Fragment. | Vòng đời Activity hay tiến trình. |
| **ViewModel** | State/logic có scope theo owner phù hợp. | Một composable sống mãi. |
| **Room** | Lưu bền vững dữ liệu cục bộ. | `remember` hoặc `rememberSaveable`. |

Đặt `ComposeView` vào Fragment đúng cách cần xử lý **khi composition được hủy**, vì Fragment có thể vẫn tồn tại sau khi cây View của nó bị hủy.

## 4. Chuẩn bị dependency Compose trong dự án Fragment

Dự án cần cấu hình Android/Compose/Kotlin đúng với phiên bản đang sử dụng, kể cả Compose compiler plugin và Compose BOM nếu dự án dùng BOM.

Ví dụ Kotlin Gradle DSL — **mang tính cấu trúc**, không cố định version để tránh mâu thuẫn với version catalog hiện có:

```kotlin
android {
    buildFeatures {
        compose = true
        viewBinding = true // nếu còn dùng ViewBinding
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.material3)

    implementation(libs.androidx.fragment.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
}
```

Các alias `libs...` là **ví dụ**: bạn phải khai báo tương ứng trong `libs.versions.toml` của dự án, hoặc dùng Maven coordinates đúng phiên bản. Với Kotlin 2.x, Compose Compiler Gradle plugin được cấu hình phù hợp theo hướng dẫn Compose/Kotlin; đoạn trên **không đại diện cho toàn bộ Gradle setup**.

Nhu cầu thực tế của bài:

- **`ComposeView`:** thư viện Compose UI.
- **Material 3:** `MaterialTheme`, `Text`, `Button`, `OutlinedTextField`.
- **Fragment KTX:** `by viewModels()` và các tiện ích Fragment.
- **Lifecycle Compose:** `collectAsStateWithLifecycle`.
- **ViewBinding:** chỉ cần nếu layout cũ đang dùng nó.
- **Room/Coroutines:** chỉ cần khi bạn thực sự kết nối dữ liệu bền vững.

**Không tạo ứng dụng Compose-only mới** chỉ để làm một bài chuyển đổi Fragment. Mục tiêu là tích hợp Compose vào kiến trúc View/Fragment đang hoạt động.

## 5. Chiến lược A: đặt `ComposeView` trong XML hiện có

Giả sử `fragment_note_detail.xml` đang hiển thị tiêu đề bằng View truyền thống; bạn muốn thêm một card Compose hiển thị thông tin tóm tắt.

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/legacy_title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textAppearance="?attr/textAppearanceHeadline6" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/note_compose_view"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

</LinearLayout>
```

`ComposeView` có **ID riêng** như các View bình thường và có thể được truy cập bằng `findViewById` hoặc ViewBinding. Tên `textAppearanceHeadline6` chỉ là thuộc tính minh họa cho theme Views cũ; nếu theme thực tế không cung cấp, thay bằng thuộc tính Material Views tương ứng.

### 5.1. Composable có thể xem Preview riêng

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteSummaryCard(
    title: String,
    bodyPreview: String,
    modifier: Modifier = Modifier
) {
    Column(modifier.padding(12.dp)) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            text = bodyPreview,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}
```

Hàm này là **stateless UI**: nó nhận dữ liệu hiển thị từ bên ngoài, không biết Fragment, Room hoặc `Context`. Nhờ vậy bạn có thể dùng cùng composable trong Preview, UI test hay một màn hình Compose mới sau này.

### 5.2. Fragment inflate XML và gọi `setContent`

```kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment

class NoteSummaryFragment : Fragment() {

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return inflater.inflate(
            R.layout.fragment_note_detail,
            container,
            false
        )
    }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        view.findViewById<ComposeView>(
            R.id.note_compose_view
        ).apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                MaterialTheme {
                    NoteSummaryCard(
                        title = "Họp nhóm Android",
                        bodyPreview = "Chuẩn bị bản demo Compose."
                    )
                }
            }
        }
    }
}
```

**Điểm chính của đoạn code:**

1. Fragment vẫn **inflate layout XML** như trước.
2. `findViewById<ComposeView>` truy xuất vùng mới theo ID.
3. `setViewCompositionStrategy` được gọi **trước `setContent`**.
4. `setContent` dựng composable bên trong vùng đó.
5. Cây View của Fragment quyết định phạm vi lifecycle của composition.

Đây là **mẫu UI tĩnh để hiểu interop**, chưa có ViewModel hoặc lưu Room. Chuyển dữ liệu qua state có thể quan sát được được thực hiện ở mục sau.

## 6. Dùng ViewBinding để truy cập `ComposeView`

Khi dự án đang dùng ViewBinding, bạn không cần bỏ nó chỉ vì thêm Compose. Với layout `fragment_note_detail.xml`, lớp binding được sinh có thể là `FragmentNoteDetailBinding`.

```kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment

class NoteDetailFragment : Fragment() {

    private var _binding: FragmentNoteDetailBinding? = null
    private val binding get() = requireNotNull(_binding)

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        _binding = FragmentNoteDetailBinding.inflate(
            inflater,
            container,
            false
        )
        return binding.root
    }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        binding.legacyTitle.text = "Chi tiết ghi chú"

        binding.noteComposeView.apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                MaterialTheme {
                    NoteSummaryCard(
                        title = "Họp nhóm Android",
                        bodyPreview = "Kiểm tra Fragment và Compose."
                    )
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
```

### 6.1. Vì sao phải xóa `_binding`?

`Fragment` có thể tồn tại sau khi **View** của nó bị hủy, ví dụ khi chuyển sang Fragment khác và Fragment cũ nằm trên back stack. Nếu field `_binding` tiếp tục giữ root View, nó có thể giữ các View/bối cảnh liên quan lâu hơn cần thiết.

- `_binding` chỉ hợp lệ từ lúc tạo View tới `onDestroyView`.
- `viewLifecycleOwner` cũng chỉ hợp lệ khi View đã được tạo.
- Không giữ binding trong ViewModel, singleton hoặc một coroutine vượt vòng đời View.
- `ComposeView` được cấp chiến lược dispose theo View lifecycle để không giữ composition của View cũ.

**Không gọi `setContent` mỗi lần `onResume`.** Gắn nội dung ở một điểm khởi tạo View thích hợp như `onViewCreated`; Compose sẽ tự phản ứng với thay đổi state mà không cần dựng lại toàn bộ composition từ Fragment.

### 6.2. Nên cập nhật TextView cũ và Compose mới ra sao?

Nếu XML vẫn có một TextView hiển thị tiêu đề trong khi Compose cũng có vùng tóm tắt, cả hai nên **đọc cùng một nguồn state**. Đừng để `legacyTitle` tự lấy từ biến riêng còn Compose lấy từ repository khác, vì chúng có thể hiển thị hai phiên bản không nhất quán.

Có thể dùng ViewModel/StateFlow:

- `TextView` được cập nhật trong `viewLifecycleOwner.repeatOnLifecycle`.
- `ComposeView` dùng `collectAsStateWithLifecycle`.
- Cả hai nhận state từ **cùng một ViewModel**, không có hai bản sao nghiệp vụ.

Ví dụ chi tiết ở mục 11.

## 7. Chiến lược B: trả trực tiếp `ComposeView` từ Fragment

Nếu toàn bộ giao diện một Fragment đã chuyển sang Compose, bạn có thể bỏ XML cho **Fragment đó** nhưng giữ hệ thống Fragment/Navigation cũ.

```kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment

class ComposeNoteFragment : Fragment() {

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            id = R.id.note_compose_root

            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                MaterialTheme {
                    NoteSummaryCard(
                        title = "Ghi chú Compose",
                        bodyPreview = "Fragment vẫn quản lý đích."
                    )
                }
            }
        }
    }
}
```

Vì `ComposeView` được trả về như **root View** của Fragment, hệ thống Fragment vẫn có thể:

- Quản lý vòng đời Fragment và View.
- Đặt Fragment trong `FragmentContainerView`.
- Điều hướng bằng `NavController` hoặc `FragmentManager` theo kiến trúc hiện có.
- Khôi phục Fragment/arguments theo cơ chế Android.
- Kết hợp màn hình Compose mới với màn hình XML cũ trong cùng ứng dụng.

### 7.1. `R.id.note_compose_root` được khai báo ở đâu?

Khi dùng ComposeView tạo bằng code, bạn có thể khai báo ID trong `res/values/ids.xml`:

```xml
<resources>
    <item name="note_compose_root" type="id" />
</resources>
```

ID ổn định giúp quản lý lưu/khôi phục trạng thái theo cơ chế View/Compose, đặc biệt quan trọng khi có nhiều ComposeView. Tài liệu Android chính thức yêu cầu **mỗi ComposeView trong cùng layout có ID riêng** để `savedInstanceState` hoạt động phù hợp.

Đối với Fragment chỉ có một ComposeView, ID vẫn là một thực hành rõ ràng để định danh root View. Đừng tạo ID ngẫu nhiên mới sau mỗi lần `onCreateView` nếu cần phục hồi trạng thái.

### 7.2. Không cần `ComponentActivity.setContent`

Trong mô hình này:

- `Activity` giữ `FragmentContainerView` và hệ thống Fragment.
- `Fragment` trả `ComposeView`.
- `ComposeView` gọi `setContent`.

Không gọi thêm `activity.setContent { ... }` chỉ để chèn một composable trong Fragment; điều đó có thể thay thế nội dung của Activity hoặc tạo cấu trúc ngoài ý định. `ComponentActivity.setContent` là API thích hợp **khi Activity sở hữu trực tiếp nội dung Compose**, không phải bước bắt buộc cho mọi Fragment chứa ComposeView.

## 8. Vòng đời: điểm khó nhất của ComposeView trong Fragment

**Fragment lifecycle và Fragment View lifecycle không giống nhau.** Một Fragment có thể còn trong back stack, trong khi View của nó đã bị hủy.

```text
Fragment instance:  ───────────── còn tồn tại ─────────────
Fragment View #1:   [onCreateView → onViewCreated → onDestroyView]
Fragment View #2:                                      [View mới → ...]
ComposeView #1:       [Composition] → dispose
ComposeView #2:                                      [Composition mới]
ViewModel (scope Fragment): ───────── có thể còn tồn tại ───────
Room database:       ───────── tồn tại độc lập với View ─────────
```

Một tình huống rất thực tế:

1. Mở `NoteDetailFragment` và hiển thị một `ComposeView`.
2. Điều hướng sang màn hình khác; Fragment cũ có thể được giữ trên back stack.
3. `onDestroyView` của Fragment cũ chạy và View được loại khỏi hierarchy.
4. Khi Back, Fragment tạo **View và ComposeView mới**.
5. ViewModel có thể còn state, nhưng composition cũ đã bị dispose.

Vì vậy nếu để nội dung bản nháp quan trọng **chỉ trong `remember` của ComposeView cũ**, nó có thể biến mất khi View bị hủy. Cách xử lý chi tiết ở mục 13.

### 8.1. `ViewCompositionStrategy` làm gì?

`ViewCompositionStrategy` quyết định thời điểm **dispose Composition** gắn với `ComposeView`. Việc dispose dừng UI Composition và các effect phụ thuộc nó, không đồng nghĩa hủy Fragment, ViewModel hoặc dữ liệu Room.

| Strategy | Ý nghĩa chính | Ngữ cảnh sử dụng |
| --- | --- | --- |
| `DisposeOnDetachedFromWindowOrReleasedFromPool` | Mặc định hiện hành: dispose khi View rời cửa sổ nếu không ở pooling container; trong pool sẽ theo chính sách của container/pool. | View thông thường, nội dung trong container tái sử dụng như RecyclerView. |
| `DisposeOnDetachedFromWindow` | Dispose khi View detach; là lựa chọn cũ đã được thay thế bằng policy xử lý pooling phù hợp hơn. | Hiểu code cũ; không phải đề xuất mặc định cho Fragment migration. |
| `DisposeOnLifecycleDestroyed(lifecycle)` | Dispose khi một `Lifecycle` cụ thể bị hủy. | Chỉ dùng khi cung cấp đúng **View lifecycle** cho Fragment. |
| `DisposeOnViewTreeLifecycleDestroyed` | Dispose theo LifecycleOwner được tìm trong View tree ở lần gắn vào window thích hợp. | **Đề xuất rõ ràng cho ComposeView bên trong Fragment View.** |

Tài liệu chính thức: [Using Compose in Views — ViewCompositionStrategy](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views).

### 8.2. Vì sao chọn `DisposeOnViewTreeLifecycleDestroyed`?

Với Fragment, View tree được gắn với `viewLifecycleOwner`. Khi View lifecycle kết thúc, composition của vùng UI đó nên được dispose, tránh tiếp tục giữ UI/effect không còn hiển thị.

```kotlin
composeView.setViewCompositionStrategy(
    ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
)
```

Điểm mạnh:

- Phù hợp cả ComposeView được tạo trong `onCreateView` khi View tree lifecycle chưa thể truy cập trực tiếp.
- Gắn sự sống của composition với **View đang hiển thị**, không kéo dài tới lúc Fragment instance bị hủy.
- Hữu ích khi Fragment nằm trong back stack và View có thể được tạo lại.

### 8.3. Cẩn thận với `DisposeOnLifecycleDestroyed`

Nếu bạn chọn strategy nhận Lifecycle tường minh, **đừng nhầm**:

```kotlin
// Có thể giữ composition quá lâu so với Fragment View:
ViewCompositionStrategy.DisposeOnLifecycleDestroyed(
    lifecycle // Fragment lifecycle, không phải View lifecycle
)
```

Với Fragment, lifecycle của Fragment có thể dài hơn View. Nếu thiết lập sau khi View đã tạo và muốn dùng Lifecycle tường minh, hãy cân nhắc:

```kotlin
// Trong onViewCreated, nơi viewLifecycleOwner hợp lệ:
composeView.setViewCompositionStrategy(
    ViewCompositionStrategy.DisposeOnLifecycleDestroyed(
        viewLifecycleOwner.lifecycle
    )
)
```

Đây là **một phương án hợp lệ**, nhưng bài ưu tiên `DisposeOnViewTreeLifecycleDestroyed` vì giúp tránh nhầm lifecycle owner khi di trú.

### 8.4. Default strategy có đủ không?

Default hiện hành xử lý detach/pooling theo chính sách chung của ComposeView. Đó không phải mặc định tối ưu cho mọi tình huống Fragment, đặc biệt khi View tạm detach rồi attach hoặc Fragment view được tái tạo. Android Developers hướng dẫn chọn strategy theo lifecycle cho ComposeView bên trong Fragment.

**Không thể chỉ nhìn màn hình render đúng lần đầu để kết luận vòng đời ổn.** Cần kiểm tra vào back stack rồi Back, thay đổi cấu hình và số lần collector/effect chạy.

## 9. Chu trình sự kiện Compose trong Fragment

Khi người dùng nhập ghi chú:

```mermaid
flowchart LR
    A["Compose OutlinedTextField"] -->|"onValueChange"| B["ViewModel"]
    B --> C["StateFlow<EditorUiState>"]
    C --> D["collectAsStateWithLifecycle"]
    D --> A
    A -->|"Bấm Lưu"| E["ViewModel.save()"]
    E --> F["Repository"]
    F --> G[("Room")]
    G --> F
    F --> B
```

**Nguyên tắc:** `ComposeView` chỉ là ranh giới hiển thị. Một composable không cần biết nó nằm trong Fragment hay Activity, nếu giao diện đã nhận state và callback qua tham số.

Có thể để Fragment:

1. Nhận `noteId` từ arguments hoặc Navigation Safe Args.
2. Sở hữu/khởi tạo ViewModel bằng factory/DI thích hợp.
3. Tạo `ComposeView` và `setContent`.
4. Bên trong `setContent` thu thập StateFlow theo lifecycle.
5. Truyền dữ liệu xuống composable trình bày.
6. Nhận callback điều hướng quay lại hoặc mở màn hình khác.

Không nên đưa cả `Fragment` hay `FragmentManager` vào ViewModel chỉ để ViewModel có thể gọi `popBackStack`.

## 10. Model UI cho trình soạn thảo ghi chú

Định nghĩa state đơn giản, không phụ thuộc Android View:

```kotlin
enum class EditorSaveStatus {
    IDLE,
    SAVED_LOCALLY,
    FAILED
}

data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val titleRequired: Boolean = false,
    val isSaving: Boolean = false,
    val saveStatus: EditorSaveStatus = EditorSaveStatus.IDLE
)

data class NoteDraft(
    val id: String,
    val title: String,
    val body: String
)

interface NotesRepository {
    suspend fun save(note: NoteDraft)
}
```

Ví dụ tối giản dùng một lỗi validation `titleRequired` để tập trung vào **interop/lifecycle**, không nhằm bao quát mọi quy tắc kiểm tra ghi chú. Với sản phẩm thật, cần giới hạn độ dài, lỗi từng field, chính sách bản nháp và xử lý ghi trùng.

`NotesRepository` là một interface thuần Kotlin; implementation có thể gọi Room DAO, API hoặc cả hai qua chính sách offline-first. Nó **không cần biết ComposeView tồn tại**.

## 11. ViewModel giữ state qua View recreation

ViewModel có thể sống qua thay đổi cấu hình hoặc Fragment View recreation khi được scope đúng. Ví dụ:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NotesRepository,
    private val noteId: String
) : ViewModel() {

    private val _uiState = MutableStateFlow(NoteEditorUiState())

    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChanged(title: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(
                title = title,
                titleRequired = false,
                saveStatus = EditorSaveStatus.IDLE
            )
        }
    }

    fun onBodyChanged(body: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(
                body = body,
                saveStatus = EditorSaveStatus.IDLE
            )
        }
    }

    fun save() {
        val snapshot = _uiState.value
        if (snapshot.isSaving) return

        val title = snapshot.title.trim()
        if (title.isEmpty()) {
            _uiState.update {
                it.copy(
                    titleRequired = true,
                    saveStatus = EditorSaveStatus.IDLE
                )
            }
            return
        }

        _uiState.update {
            it.copy(
                isSaving = true,
                saveStatus = EditorSaveStatus.IDLE
            )
        }

        viewModelScope.launch {
            try {
                repository.save(
                    NoteDraft(
                        id = noteId,
                        title = title,
                        body = snapshot.body
                    )
                )
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        saveStatus = EditorSaveStatus.SAVED_LOCALLY
                    )
                }
            } catch (cancel: CancellationException) {
                _uiState.update { it.copy(isSaving = false) }
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        saveStatus = EditorSaveStatus.FAILED
                    )
                }
            }
        }
    }
}
```

**Những quyết định cần quan sát:**

- Hàm `onTitleChanged`/`onBodyChanged` chỉ cập nhật state, không ghi Room mỗi phím bấm.
- Khi `save()`, ViewModel kiểm tra tiêu đề và đánh dấu đang lưu **trước** khi tạo coroutine; mẫu giả định callback UI được xử lý tuần tự trên Main.
- Repository được gọi bằng **một bản chụp dữ liệu xác định**.
- Chỉ báo `SAVED_LOCALLY` sau khi repository ghi thành công.
- Khi lỗi ghi, nội dung đang nhập **không bị xóa**.
- `CancellationException` được ném lại, không nhầm hủy coroutine với lỗi lưu bình thường.
- ViewModel không nhận `ComposeView`, binding, Fragment hoặc Activity.

**Giới hạn ví dụ:** ViewModel ban đầu có tiêu đề/nội dung rỗng. Màn hình sửa ghi chú đã tồn tại cần **tải dữ liệu ban đầu từ Room theo noteId** và tránh ghi đè bản nháp khi Flow phát giá trị. Việc đó là trách nhiệm dữ liệu/editing state, không phải trách nhiệm của `ComposeView`.

### 11.1. ViewModel cần factory hoặc DI

ViewModel có constructor gồm `repository` và `noteId` nên **không thể dùng `by viewModels()` mặc định** nếu chưa có factory/dependency injection tương ứng.

Có thể sử dụng:

- `ViewModelProvider.Factory` nhận repository và noteId.
- Hilt với cấu hình `@AndroidEntryPoint`/`@HiltViewModel` và `SavedStateHandle` thích hợp.
- DI framework khác với scope rõ.
- Fragment arguments hoặc Navigation Safe Args cho note id.

Trong các ví dụ Fragment phía dưới, giả định dự án cung cấp một factory hợp lệ qua hàm `editorViewModelFactory(...)`. Đây là **điểm nối phụ thuộc của ứng dụng**, không phải hàm của Android SDK.

## 12. Viết composable trình bày có thể Preview

`NoteEditorContent` chỉ nhận state và callback. Nó không khởi tạo ViewModel hay tự truy vấn database.

```kotlin
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorContent(
    state: NoteEditorUiState,
    onTitleChanged: (String) -> Unit,
    onBodyChanged: (String) -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Soạn ghi chú",
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChanged,
            label = { Text("Tiêu đề") },
            singleLine = true,
            isError = state.titleRequired,
            supportingText = {
                if (state.titleRequired) {
                    Text("Vui lòng nhập tiêu đề.")
                }
            },
            enabled = !state.isSaving,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChanged,
            label = { Text("Nội dung") },
            minLines = 5,
            enabled = !state.isSaving,
            modifier = Modifier.fillMaxWidth()
        )

        when (state.saveStatus) {
            EditorSaveStatus.SAVED_LOCALLY ->
                Text("Đã lưu trên thiết bị.")

            EditorSaveStatus.FAILED ->
                Text(
                    text = "Không thể lưu. Hãy thử lại.",
                    color = MaterialTheme.colorScheme.error
                )

            EditorSaveStatus.IDLE -> Unit
        }

        Button(
            onClick = onSave,
            enabled = !state.isSaving
        ) {
            Text(
                if (state.isSaving) "Đang lưu..."
                else "Lưu ghi chú"
            )
        }
    }
}
```

Đây là **controlled UI**: `value` của field đến từ `state`; sự kiện nhập phát lên ViewModel bằng callback. Nó sẽ không bị “đóng băng” miễn là callback cập nhật `uiState` và Compose thực sự thu thập state đó.

### 12.1. Một Preview độc lập với Fragment

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Form ghi chú",
    showBackground = true,
    widthDp = 360,
    heightDp = 700
)
@Composable
private fun NoteEditorPreview() {
    MaterialTheme {
        NoteEditorContent(
            state = NoteEditorUiState(
                title = "Họp nhóm Android",
                body = "Thử đưa Compose vào Fragment."
            ),
            onTitleChanged = {},
            onBodyChanged = {},
            onSave = {}
        )
    }
}

@Preview(name = "Form lỗi", showBackground = true)
@Composable
private fun NoteEditorErrorPreview() {
    MaterialTheme {
        NoteEditorContent(
            state = NoteEditorUiState(
                titleRequired = true,
                saveStatus = EditorSaveStatus.FAILED
            ),
            onTitleChanged = {},
            onBodyChanged = {},
            onSave = {}
        )
    }
}
```

Preview cho bạn xem bố cục và trạng thái lỗi, nhưng callback rỗng **không chứng minh lưu Room hoạt động**. Việc ComposeView được tạo/dispose đúng trong Fragment cũng cần kiểm thử runtime riêng.

## 13. Kết nối ViewModel vào ComposeView của Fragment

Với màn hình đã chuyển hoàn toàn sang Compose, Fragment có thể làm **container** và ViewModel owner, còn composable trình bày giữ logic UI.

Ví dụ tích hợp:

```kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class NoteEditorFragment : Fragment() {

    private val noteId: String
        get() = requireArguments().getString("noteId")
            ?: error("Thiếu noteId")

    private val viewModel: NoteEditorViewModel by viewModels {
        editorViewModelFactory(noteId)
    }

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            id = R.id.note_compose_root

            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                val state by viewModel.uiState
                    .collectAsStateWithLifecycle()

                MaterialTheme {
                    NoteEditorContent(
                        state = state,
                        onTitleChanged = viewModel::onTitleChanged,
                        onBodyChanged = viewModel::onBodyChanged,
                        onSave = viewModel::save
                    )
                }
            }
        }
    }
}
```

**Các điều kiện để đoạn này chạy trong dự án thực:**

1. `editorViewModelFactory(noteId)` là hàm **do dự án cung cấp**; factory đó phải tạo `NoteEditorViewModel(repository, noteId)` và trả đúng `ViewModelProvider.Factory`.
2. `R.id.note_compose_root` được định nghĩa trước (xem `ids.xml` ở mục 7).
3. Fragment nhận `"noteId"` qua arguments/NavArgs; đảm bảo id ổn định.
4. `collectAsStateWithLifecycle` có dependency `lifecycle-runtime-compose` tương thích.
5. Màn hình phải được gắn trong Activity/Fragment infrastructure có ViewTree owners thích hợp — Fragment/ComponentActivity hiện đại thường cung cấp cơ chế này.

**Không cần gọi `viewModel.uiState.collect { ... }` thủ công trong Fragment chỉ để chạy `setContent` nhiều lần.** Compose sẽ đọc StateFlow thông qua `collectAsStateWithLifecycle` và recomposition khi có dữ liệu mới.

### 13.1. Vì sao `collectAsStateWithLifecycle` phù hợp?

Nó thu thập `StateFlow` theo trạng thái lifecycle thích hợp, tránh liên tục cập nhật UI khi host không ở trạng thái hoạt động được yêu cầu. Trong cây View của Fragment, lifecycle owner của vùng Compose có thể được lấy từ View tree.

Khi Fragment View bị hủy:

- Composition theo strategy sẽ được dispose.
- Việc thu thập state trong composition dừng theo lifecycle của nó.
- ViewModel scope Fragment **có thể** còn tồn tại nếu Fragment còn trong back stack.
- Khi View mới được tạo, `setContent` chạy lại và thu thập **StateFlow hiện tại**.

**Không nhầm:** việc dừng collection khi View không hiện không có nghĩa ViewModel tự dừng mọi tác vụ I/O. Tác vụ trong `viewModelScope` có vòng đời theo ViewModel; cần thiết kế hủy/tiếp tục phù hợp.

### 13.2. Nếu Fragment dùng XML + ComposeView cùng ViewModel

Bạn có thể tiếp tục dùng ViewBinding và gắn `setContent` vào `binding.noteComposeView`. Bên trong:

```kotlin
binding.noteComposeView.setContent {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    MaterialTheme {
        NoteEditorContent(
            state = state,
            onTitleChanged = viewModel::onTitleChanged,
            onBodyChanged = viewModel::onBodyChanged,
            onSave = viewModel::save
        )
    }
}
```

**Cần gọi `setViewCompositionStrategy` trước block này**, như mẫu ở mục 6. Nếu còn TextView legacy, cập nhật nó từ cùng ViewModel nhưng thông qua `viewLifecycleOwner`.

## 14. Thu thập StateFlow cho View truyền thống cùng lúc

Khi một màn hình đang chứa cả XML và Compose, có thể:

- Compose dùng `collectAsStateWithLifecycle` trong `setContent`.
- TextView trong XML được cập nhật bằng `repeatOnLifecycle` của **Fragment View**.

Ví dụ trong `onViewCreated`:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            binding.legacyTitle.text =
                if (state.title.isBlank()) {
                    "Ghi chú chưa có tiêu đề"
                } else {
                    state.title
                }
        }
    }
}
```

Điểm quan trọng:

1. Code này thuộc phạm vi **`onViewCreated`** và giả định binding đã hợp lệ.
2. `viewLifecycleOwner.lifecycleScope` bị hủy khi View lifecycle kết thúc.
3. `repeatOnLifecycle(STARTED)` dừng và khởi động lại collection khi trạng thái View thay đổi.
4. Không dùng `fragment.lifecycleScope` để giữ cập nhật ViewBinding sau `onDestroyView`.
5. Hai nhánh XML và Compose đang đọc **cùng `uiState`**.

### 14.1. Có bị “thu thập Flow hai lần” không?

Đúng là có hai collector UI: một cho TextView, một cho Compose. Điều này **không tự sai** nếu cả hai chỉ quan sát một `StateFlow` từ ViewModel. StateFlow giữ giá trị state hiện tại và cho nhiều subscriber đọc.

Nhưng cần phân biệt:

- **StateFlow chia sẻ state:** nhiều UI collector thông thường chấp nhận được.
- **Cold Flow trực tiếp mở network/DB ở mỗi collector:** có thể lặp công việc nếu ViewModel không chuyển sang state chia sẻ thích hợp.

Với nguồn Room `Flow`, ViewModel thường biến đổi/thành `StateFlow` dùng `stateIn` hoặc cách chia sẻ phù hợp, để UI không tự tạo các pipeline dữ liệu độc lập không cần thiết.

### 14.2. Tránh vòng lặp đồng bộ hai chiều

Một lỗi thường gặp là:

1. XML `EditText` đặt text từ Flow.
2. `TextWatcher` phát event update ViewModel.
3. ViewModel phát lại Flow.
4. XML đặt text thêm lần nữa, làm nhảy con trỏ hoặc vòng lặp.

Trong giai đoạn di trú, nên chọn **một thành phần sở hữu việc nhập liệu** cho cùng trường. Nếu Compose đã sở hữu ô Tiêu đề, XML có thể là TextView **chỉ đọc**. Khi buộc phải giữ hai editor, cần thiết kế chống vòng lặp và quản lý selection rõ ràng; tốt hơn là không duy trì hai đường chỉnh sửa cùng một field.

## 15. State: `remember`, `rememberSaveable`, ViewModel và Room

Việc hủy Composition ảnh hưởng trực tiếp tới state đặt bên trong composable.

| Nơi lưu | Giữ được qua recomposition? | Giữ khi Fragment View bị hủy? | Bền vững qua process death? |
| --- | --- | --- | --- |
| `remember { mutableStateOf(...) }` | Có trong composition đang sống. | **Không mặc định** nếu composition bị dispose. | Không. |
| `rememberSaveable` | Có. | Có thể phục hồi nhờ saved state khi đúng owner/ID và điều kiện restore. | Không bảo đảm như database; phụ thuộc saved state và giới hạn dữ liệu. |
| ViewModel scope Fragment | Có, độc lập composition. | **Thường có** nếu Fragment instance/scope còn tồn tại. | Không tự giữ toàn bộ RAM sau process death. |
| `SavedStateHandle` | Có qua ViewModel. | Có thể khôi phục state nhỏ khi điều kiện saved state phù hợp. | Có điều kiện; không thay thế lưu bền vững. |
| Room database | Không liên quan recomposition. | Có. | Dữ liệu đã commit tồn tại theo cơ chế lưu trữ và chính sách dữ liệu của app. |

### 15.1. Khi Fragment vào back stack

Nếu bạn chỉ viết:

```kotlin
@Composable
fun FragileEditor() {
    var body by remember { mutableStateOf("") }

    OutlinedTextField(
        value = body,
        onValueChange = { body = it }
    )
}
```

khi Fragment View bị hủy và ComposeView bị dispose, biến `body` thuộc Composition cũ không còn. Khi Fragment quay lại, nội dung có thể trở về rỗng.

Giải pháp cho trình soạn thảo:

- Giữ giá trị trong ViewModel/draft state, không chỉ trong ComposeView.
- Khi người dùng cần đảm bảo không mất bản nháp, ghi bản nháp xuống Room hoặc nguồn bền vững theo chính sách.
- Dùng `rememberSaveable` cho UI state nhỏ như tab đang chọn, bộ lọc, expanded/collapsed hoặc vị trí tạm thời.
- Không lưu cả nội dung dài hoặc dữ liệu nhạy cảm như một Bundle lớn chỉ vì muốn tránh viết repository.

### 15.2. `rememberSaveable` không đồng nghĩa “luôn tồn tại”

`rememberSaveable` dựa vào hệ thống lưu/khôi phục state của host khi điều kiện phù hợp; có giới hạn kích thước và phụ thuộc owner/ID. Nó không bảo đảm phục hồi sau mọi kiểu force-stop hoặc khi app bị xóa dữ liệu.

Đối với dữ liệu nghiệp vụ **ghi chú đang soạn**, Room hoặc cơ chế lưu bản nháp bền vững là giải pháp thực tế hơn.

### 15.3. Vòng đời ViewModel được gắn vào đâu?

Với `by viewModels()` trong Fragment, ViewModel có scope của **Fragment**. Nếu dùng `activityViewModels()`, ViewModel có scope **Activity** và có thể được chia sẻ giữa các Fragment — cần cân nhắc xem đó có phải ý định sản phẩm hay không.

- Editor của một ghi chú thường cần một ViewModel theo Fragment/destination.
- State danh sách dùng chung nhiều màn hình có thể dùng ViewModel scope rộng hơn nếu cần.
- Không tạo ViewModel chỉ bằng `remember { ... }` trong composable rồi xem như tự động có ViewModelStoreOwner phù hợp.

## 16. Nhiều ComposeView trong cùng layout

Khi màn hình XML có **hai ComposeView** — ví dụ thanh trạng thái và form nhập — mỗi View cần ID ổn định, **khác nhau**, để state saving hoạt động đúng.

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/note_status_compose"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/note_editor_compose"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

</LinearLayout>
```

Trong Fragment, thiết lập strategy và nội dung cho từng View:

```kotlin
binding.noteStatusCompose.apply {
    setViewCompositionStrategy(
        ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
    )
    setContent {
        MaterialTheme {
            Text("Trạng thái ghi chú")
        }
    }
}

binding.noteEditorCompose.apply {
    setViewCompositionStrategy(
        ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
    )
    setContent {
        MaterialTheme {
            // Nội dung form ghi chú...
        }
    }
}
```

Những code này giả định layout/binding và import `setContent`/Material 3 tương ứng. Nếu tạo View bằng code, khai báo hai ID trong `ids.xml` rồi gán `id = R.id...`.

**Không gán cùng một ID cho hai ComposeView**. Trạng thái saveable có thể bị ảnh hưởng hoặc va chạm khi hệ thống lưu/khôi phục View state. Android Developers nhấn mạnh yêu cầu ID duy nhất trong layout có nhiều ComposeView.

### 16.1. Khi nào không nên tách quá nhiều ComposeView?

Một layout có rất nhiều đảo Compose nhỏ có thể tăng độ phức tạp:

- Nhiều composition riêng.
- Theme và layout boundary cần quản lý riêng.
- State/semantics/focus đi qua ranh giới XML–Compose nhiều lần.
- Khó kiểm tra thứ tự đọc và thứ tự Tab.
- Có thể làm performance profiling phức tạp hơn.

Trong giai đoạn đầu, tách một hoặc hai vùng để di trú là hợp lý. Về lâu dài, khi phần lớn màn hình đã là Compose, thường đơn giản hơn nếu **một ComposeView bao phần UI Compose chính của Fragment** thay vì hàng chục ComposeView rời rạc.

## 17. Theme và tài nguyên khi Views + Compose cùng tồn tại

Compose `MaterialTheme` **không tự nhận đầy đủ mọi cấu hình style của View XML**. Một ứng dụng có thể đang dùng theme Material Components ở View layer và Material 3 cho Compose.

Trong `setContent`, hãy bọc nội dung bằng theme Compose của app:

```kotlin
composeView.setContent {
    NotebookComposeTheme {
        NoteEditorContent(
            state = state,
            onTitleChanged = onTitleChanged,
            onBodyChanged = onBodyChanged,
            onSave = onSave
        )
    }
}
```

`NotebookComposeTheme` ở đây là composable theme **do dự án định nghĩa**, ví dụ dùng `MaterialTheme` với colorScheme/typography tương ứng. Đoạn trên minh họa vị trí sử dụng, không phải một API thư viện có sẵn.

### 17.1. Cần đối chiếu gì với XML?

| Thuộc tính | Vùng Views/XML | Vùng Compose |
| --- | --- | --- |
| Màu nền/chữ | `?attr/color...` theo theme View | `MaterialTheme.colorScheme` |
| Typography | `TextAppearance` | `MaterialTheme.typography` |
| Bo góc/khoảng cách | Drawable/style/dimen | `Shape`, `Modifier.padding`… |
| Dark mode | Theme/resource theo cấu hình | `MaterialTheme`/colorScheme theo cấu hình |
| Chuỗi đa ngôn ngữ | `getString(R.string...)` | `stringResource(R.string...)` |
| Drawable/icon | `AppCompatResources`, drawable XML | `painterResource`/Compose Icon phù hợp |

Khi chuyển từng phần, nên có một bảng ánh xạ design tokens hoặc chủ đề cho app để màu nút Lưu, lỗi và trạng thái selected không khác nhau vô lý giữa hai nửa màn hình.

### 17.2. Không lưu Context/Theme trong ViewModel

ViewModel có thể phát `isSaving`, `titleError` hoặc `SaveStatus`; UI tự quyết định màu đỏ, màu nền và chuỗi được dịch. Tránh truyền `requireActivity()` vào ViewModel chỉ để gọi `getString` — có thể làm khó test và giữ tham chiếu Activity quá vòng đời.

### 17.3. Inset và bàn phím

Trong màn hình hỗn hợp, cần kiểm tra:

- Root XML đã xử lý system bar insets hay chưa?
- Compose bên trong có đang dùng `statusBarsPadding`/`imePadding` nữa không?
- Có bị **padding hai lần** khi cả cha và con đều xử lý cùng inset không?
- Bàn phím có che nút Lưu hoặc vùng nhập không?
- Khi layout rất thấp, người dùng có thể cuộn tới hành động quan trọng không?

**Không thêm `imePadding` ở mọi cấp** để “chữa” một layout bị che. Chọn một chiến lược xử lý insets thống nhất và thử trên emulator/thiết bị.

## 18. Focus, TalkBack và sự liên tục của màn hình

Một `ComposeView` nằm giữa các View truyền thống khiến thứ tự focus/semantics vượt qua hai toolkit. Điều cần kiểm tra:

1. Tab/Shift+Tab từ `TextView` hoặc EditText cũ tới `OutlinedTextField` mới.
2. D-pad/keyboard điều hướng đến nút Lưu.
3. TalkBack có đọc label của các trường Compose và nội dung XML đúng thứ tự không?
4. Lỗi validation có thông báo bằng chữ/semantics, không chỉ viền đỏ không?
5. Khi Fragment bị thay View rồi quay lại, focus có chuyển tới vị trí hợp lý không?
6. Khi xoay màn hình hoặc đổi cỡ chữ, các điều khiển còn sử dụng được không?

### 18.1. Tránh can thiệp focus quá mức

`FocusRequester` có thể dùng để đưa input focus tới trường sau hành động của người dùng, nhưng không nên yêu cầu focus vô điều kiện ở mỗi lần `setContent` hoặc recomposition. Điều đó có thể bật bàn phím ngay khi Fragment trở lại, làm người dùng mất ngữ cảnh.

**Keyboard focus và accessibility focus khác nhau.** `FocusRequester` không phải công cụ trực tiếp điều khiển mọi thao tác của TalkBack. Nếu cần thứ tự đọc/semantics phức tạp, hãy kiểm tra từng loại focus bằng thiết bị hỗ trợ thật.

### 18.2. Tránh trình soạn thảo trùng lặp

Nếu XML có một `EditText` “Nội dung” và Compose có một `OutlinedTextField` cùng sửa body, người dùng có thể thấy hai điểm nhập dữ liệu giống nhau. Điều này không chỉ làm state khó đồng bộ mà còn gây khó khăn cho TalkBack.

Trong một bước di trú, nên **thay vùng EditText cũ bằng ComposeView** thay vì để hai editor đang hoạt động đồng thời. Nếu phải giữ một bản nhìn cũ, dùng thành phần **chỉ đọc**.

## 19. Fragment Navigation, Back và callback Compose

Khi ứng dụng vẫn dùng **Fragment Navigation Component**, Fragment vẫn là đích điều hướng. Nút bên trong Compose có thể phát callback để Fragment thực hiện điều hướng.

Ví dụ composable trình bày:

```kotlin
@Composable
fun NoteDetailsContent(
    title: String,
    onBack: () -> Unit
) {
    Column {
        TextButton(onClick = onBack) {
            Text("Quay lại danh sách")
        }
        Text(title)
    }
}
```

Fragment có thể cung cấp:

```kotlin
composeView.setContent {
    MaterialTheme {
        NoteDetailsContent(
            title = "Họp nhóm",
            onBack = {
                findNavController().popBackStack()
            }
        )
    }
}
```

Đoạn thứ hai giả định `composeView` đang được cấu hình trong Fragment và import `androidx.navigation.fragment.findNavController`. Fragment vẫn điều hướng theo graph XML/NavController cũ; composable chỉ gọi callback.

### 19.1. Có cần tạo thêm `NavHost` Compose bên trong Fragment không?

**Không mặc định.** Nếu ứng dụng đã có một Fragment NavHost, việc nhúng thêm Compose NavHost/Navigation 3 bên trong một ComposeView chỉ để thay một màn hình có thể tạo **hai back stack lồng nhau**. Khi đó Back, Up, deep link và trạng thái đích cần phối hợp phức tạp hơn.

Trong giai đoạn di trú:

- Giữ Navigation Component/FragmentManager làm chủ điều hướng cấp màn hình.
- Dùng callback từ Compose tới Fragment để pop/navigate.
- Khi đa số app đã chuyển Compose và có kế hoạch migration rõ, hãy cân nhắc chuyển điều hướng cấp ứng dụng sang kiến trúc Compose phù hợp (ví dụ Navigation 3).

### 19.2. Không để ViewModel tự giữ Fragment

Một cách không nên:

```kotlin
class BadNoteViewModel(
    private val fragment: Fragment
) : ViewModel() {
    fun goBack() {
        fragment.findNavController().popBackStack()
    }
}
```

ViewModel có thể sống lâu hơn View và trong một số trường hợp lâu hơn instance UI được tạo cho nó. Giữ `Fragment` dễ tạo coupling/lifetime issue. Thay vào đó, UI/Fragment nhận sự kiện và gọi điều hướng; ViewModel phát state hoặc event có ý nghĩa nghiệp vụ khi cần.

### 19.3. Trường hợp có bản nháp chưa lưu

Nếu người dùng nhấn Back trong khi đang sửa ghi chú:

- Có thể cần hiển thị xác nhận rời mà chưa lưu.
- Có thể lưu bản nháp vào Room rồi cho rời màn hình.
- Có thể giữ state của Editor nếu quay lại sau đó.
- Không tự coi Back là yêu cầu “Lưu” khi chưa có chính sách.

Bảo vệ dữ liệu do người dùng nhập là yêu cầu nghiệp vụ, không được giải quyết chỉ bằng việc đổi ViewBinding thành ComposeView.

## 20. Room và WorkManager không phụ thuộc UI toolkit

Một repository có thể được dùng bởi cả Fragment XML và Compose UI. Ví dụ hợp đồng:

```kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String
)

interface NotesDataSource {
    fun observeNote(id: String): Flow<Note?>
    suspend fun upsert(note: Note)
}
```

`Flow` cần import `kotlinx.coroutines.flow.Flow`. Ở tầng data, Room DAO và repository hiện thực hợp đồng; ở tầng presentation, ViewModel đổi dữ liệu thành UI state.

**Điểm cần giữ khi chuyển UI:**

- **Không khởi tạo Room trong `setContent`**.
- Không tạo một DAO riêng mỗi lần Fragment `onCreateView`.
- Không chạy truy vấn/ghi trực tiếp ở thân composable vì recomposition có thể xảy ra nhiều lần.
- Thao tác lưu phải có id ổn định, validation, trạng thái đang lưu và xử lý lỗi.
- WorkManager dùng cho tác vụ nền cần bền vững (ví dụ đồng bộ), **không phải** để thay thế vòng đời ComposeView.
- “Đã lưu trên thiết bị” chỉ đúng sau khi Room commit; không dùng thông báo “Đã đồng bộ” khi server chưa xác nhận.

### 20.1. Nếu ViewModel đang thu thập Flow từ Room

Giả sử màn hình XML cũ đã có một ViewModel biến `repository.observeNote(noteId)` thành `StateFlow`. Khi bạn thay TextView bằng ComposeView, **đừng tạo một flow dữ liệu song song** nếu không cần. Chỉ thay adapter UI:

```text
Room/Repository
     │
     ▼
NoteViewModel.uiState: StateFlow
     │
     ├── XML TextView collector (nếu còn dùng)
     │
     └── Compose collectAsStateWithLifecycle
             │
             ▼
        NoteEditorContent
```

Cùng một state, hai cách render. Khi di trú xong, loại bỏ phần XML collector không còn dùng để đơn giản hóa màn hình.

### 20.2. Offline-first và process death

Người dùng có thể bắt đầu nhập ghi chú khi không có mạng. Nếu app lưu cục bộ qua Room, việc chuyển View XML → Compose không cần thay đổi tính năng lưu ngoại tuyến. Nhưng **bản nháp chưa commit** vẫn có nguy cơ mất khi tiến trình bị hủy.

Sản phẩm cần quyết định lưu bản nháp theo sự kiện, debounce hoặc khoảng thời gian thích hợp và thông báo trạng thái chính xác. Đừng nghĩ `DisposeOnViewTreeLifecycleDestroyed` có khả năng lưu dữ liệu — nó chỉ xác định **thời điểm hủy Composition**.

## 21. Kiểm thử sau khi nhúng ComposeView

### 21.1. Các mức kiểm thử

| Mức kiểm thử | Mục tiêu | Môi trường gợi ý |
| --- | --- | --- |
| Unit test ViewModel/validation | Quy tắc xử lý nhập, chống submit lặp, thông báo lỗi. | JVM, fake repository, coroutines-test. |
| Compose UI test riêng `NoteEditorContent` | Ô nhập, nút Lưu, trạng thái lỗi/đang lưu. | Compose test rule phù hợp. |
| Fragment integration test | ComposeView được dựng, ViewLifecycleOwner đúng, Back/Up hợp lý. | Instrumented test/FragmentScenario/host Activity. |
| ViewBinding integration | XML và Compose nhận cùng state, binding được giải phóng. | Fragment/Activity instrumentation. |
| Lifecycle test | Vào back stack rồi quay lại, rotate/recreate. | Emulator/thiết bị. |
| Room integration | Ghi/đọc đúng id, migration, offline. | Android/Room test thích hợp. |
| Accessibility & keyboard | Focus traversal qua XML/Compose, TalkBack đọc nhãn. | Thiết bị/emulator với dịch vụ hỗ trợ. |
| Hiệu năng | Số lần composition, frame pacing, thời gian mở Fragment. | Android Studio profiling/Macrobenchmark theo phạm vi. |

### 21.2. Compose UI test cho nội dung thuần

Vì `NoteEditorContent` là composable không cần Fragment, có thể kiểm tra hành vi UI độc lập. Ví dụ:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class NoteEditorContentTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveButtonInvokesCallback() {
        var invoked = false

        rule.setContent {
            NoteEditorContent(
                state = NoteEditorUiState(
                    title = "Ghi chú test",
                    body = "Nội dung test"
                ),
                onTitleChanged = {},
                onBodyChanged = {},
                onSave = { invoked = true }
            )
        }

        rule.onNodeWithText("Lưu ghi chú")
            .assertExists()
            .performClick()

        rule.runOnIdle {
            assertTrue(invoked)
        }
    }
}
```

Test này chứng minh callback được gọi từ UI, **không** chứng minh Fragment lifecycle hay Room save. Khi cần kiểm tra ViewModel thật, cung cấp fake repository và theo dõi state sau coroutine hoàn tất.

### 21.3. Kiểm thử vòng đời Fragment

Kịch bản quan trọng nhất cho bài này:

1. Mở Fragment chứa ComposeView.
2. Kiểm tra composable hiển thị đúng.
3. Nhập vào field và tạo state có ý nghĩa.
4. Điều hướng sang Fragment khác để View cũ bị hủy.
5. Quay lại Fragment trước bằng Back.
6. Kiểm tra ComposeView mới dựng đúng và state được phục hồi theo nguồn đã chọn.
7. Xoay màn hình; kiểm tra không có lỗi `LifecycleOwner` hoặc binding cũ.
8. Lặp lại vài lần; kiểm tra không có collector/effect chạy trùng bất thường.

Nếu Fragment chỉ còn View mới nhưng callback giữ tham chiếu tới binding cũ, đó là **lỗi vòng đời**. Nếu UI mất dữ liệu mà chưa từng được lưu ở ViewModel/Room, đó là **lỗi chính sách state**, không nhất thiết là lỗi ComposeView.

### 21.4. Test khi có hai ComposeView

Tạo layout hai ComposeView, mỗi View có `android:id` riêng. Đặt một trạng thái nhỏ bằng `rememberSaveable` trong từng vùng và kiểm tra phục hồi khi có saved state hợp lệ. Nếu trùng ID hoặc thiếu ID, test có thể phát hiện state saving không đúng.

### 21.5. Test RecyclerView khác Fragment thông thường

Nếu một `ComposeView` được dùng bên trong item của `RecyclerView`, chế độ mặc định xử lý pooling container có ý nghĩa riêng. Đừng áp dụng máy móc cùng một strategy cho mọi item chỉ vì parent screen là Fragment: lifecycle của từng ViewHolder trong pooling container khác với lifecycle root View của Fragment.

Bài này tập trung **ComposeView là vùng trong Fragment layout/root**. Khi chuyển item của RecyclerView sang Compose, hãy xem riêng tài liệu interoperability/pooling, ID/state holder, item keys và hiệu năng.

## 22. Ma trận kiểm thử điện thoại, tablet và vòng đời

| Mã | Bối cảnh | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| T01 | Fragment XML + ComposeView | Mở màn hình. | TextView cũ và Compose card cùng hiển thị. |
| T02 | Fragment XML + ComposeView | Đổi state trong ViewModel. | TextView và Compose phản ánh cùng giá trị. |
| T03 | Fragment root ComposeView | Mở màn hình. | Compose chiếm vùng Fragment, không cần XML của Fragment đó. |
| T04 | Fragment vào back stack | Điều hướng sang đích khác rồi Back. | Không crash; composition cũ dispose theo View lifecycle, View mới dựng. |
| T05 | Có bản nháp trong ViewModel | Gõ, sang Fragment khác rồi Back. | State giữ được theo scope ViewModel và chính sách sản phẩm. |
| T06 | Chỉ dùng `remember` | Hủy Fragment View rồi dựng lại. | Không mặc định giữ state cũ; nhận ra giới hạn. |
| T07 | `rememberSaveable` | Xoay màn hình khi owner/ID phù hợp. | UI state nhỏ phục hồi theo cơ chế saved state. |
| T08 | Room | Lưu, hủy tiến trình, mở lại. | Ghi chú đã commit đọc lại được. |
| T09 | App offline | Lưu vào Room không có mạng. | Có thể lưu cục bộ, không báo đã đồng bộ. |
| T10 | Hai ComposeView | Cùng layout, ID khác nhau. | Không va chạm state saving. |
| T11 | Bàn phím mở | Nhập nội dung và cuộn. | Nút Lưu vẫn tới được; không double inset. |
| T12 | TalkBack | Duyệt từ XML sang Compose. | Nhãn và hành động có thể tiếp cận. |
| T13 | Tablet/window nhỏ | Resize/thay cấu hình. | Layout ổn, dữ liệu không bị reset vì View recreation. |
| T14 | Back/Up | Từ chi tiết về danh sách. | Fragment NavController xử lý nhất quán, không hai back stack cạnh tranh. |
| T15 | Repository báo lỗi | Bấm Lưu. | Giữ nội dung và hiển thị lỗi, có thể retry. |
| T16 | Xóa ghi chú từ nguồn | Tải lại detail theo id. | Missing/fallback, không ép non-null gây crash. |
| T17 | ViewBinding | onDestroyView được gọi. | Binding được xóa; không giữ View cũ trong callback sống lâu. |
| T18 | Multiple collectors | Tạo/hủy View nhiều lần. | Không còn collector của View cũ; không cập nhật binding đã chết. |

**Không kết luận một bài migration đã đạt chỉ vì chạy được `setContent` lần đầu.** Các lỗi khó thường chỉ xuất hiện sau khi View bị hủy rồi tạo lại, bàn phím mở hoặc ứng dụng bị thu hồi tiến trình.

## 23. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Fragment hiển thị vùng trắng thay vì Compose | Chưa gọi `setContent` hoặc ComposeView không có kích thước hợp lệ. | Kiểm tra XML/layout params, vị trí setup, lỗi runtime/logcat. |
| Không tìm thấy `R.id.note_compose_view` | ID XML không khớp hoặc Fragment inflate nhầm layout. | Dùng đúng layout/binding; xác nhận ID. |
| UI còn sống sau `onDestroyView` | Dispose strategy gắn vào Fragment lifecycle hoặc giữ View cũ. | Dùng `DisposeOnViewTreeLifecycleDestroyed`; xóa binding. |
| Mất text khi quay lại từ Fragment khác | Nội dung chỉ lưu trong `remember` của composition đã dispose. | Hoist vào ViewModel; lưu bản nháp bền vững khi cần. |
| Xoay màn hình mất toàn bộ form | State không có owner phục hồi, không có ID, hoặc chỉ trong RAM. | Phân biệt `rememberSaveable`/ViewModel/Room; đặt ID thích hợp. |
| Hai ComposeView phục hồi state lẫn nhau | Trùng ID hoặc thiếu ID trong cùng layout. | Cấp ID duy nhất, ổn định cho mỗi View. |
| XML và Compose hiển thị hai tiêu đề khác nhau | Hai nguồn state độc lập. | Dùng cùng ViewModel/StateFlow làm nguồn sự thật. |
| Compose field gõ nhưng không hiện chữ | `onValueChange` không cập nhật state được đọc. | Dùng controlled field và callback ViewModel đúng. |
| TextView cũ bị update sau View destroyed | Thu thập Flow bằng `fragment.lifecycleScope` rồi giữ binding. | Thu thập bằng `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle`. |
| `by viewModels()` báo lỗi tạo ViewModel | Constructor có repository/noteId nhưng thiếu factory. | Cấu hình ViewModel factory hoặc DI/Hilt đúng scope. |
| Room bị tạo lại nhiều lần | Khởi tạo DB trong composable/Fragment View. | Tạo DB ở application/data container bằng application context. |
| Bấm Lưu nhiều lần tạo bản ghi trùng | Không chặn submit hoặc sinh id mới mỗi lần. | Dùng id ổn định và chính sách `isSaving`/upsert. |
| Button Back ở Compose không hoạt động | Callback không được chuyển tới Fragment NavController. | Hoist `onBack`; gọi `findNavController().popBackStack()` ở boundary. |
| Back nhảy qua hai đích | Fragment Navigation và Compose Navigation cùng xử lý. | Chọn một chủ sở hữu điều hướng cấp màn hình trong giai đoạn migration. |
| Màu Compose lệch so với XML | Chưa đồng bộ Material theme/tokens. | Bọc `MaterialTheme` và ánh xạ màu, typography phù hợp. |
| Keyboard che nút Lưu | Insets/scroll chưa xử lý hoặc padding bị nhân đôi. | Kiểm tra IME insets ở cả root XML và Compose. |
| TalkBack đọc các phần tử lộn xộn | Ranh giới semantics/focus giữa XML và Compose chưa kiểm thử. | Kiểm tra trên thiết bị, label, traversal và hành động. |
| Preview ổn nhưng Fragment crash | Preview không chạy Fragment lifecycle/DI/Room. | Bổ sung instrumented integration test. |
| ComposeView trong RecyclerView hành xử khác | Pooling container có disposal behavior riêng. | Đọc tài liệu ViewCompositionStrategy cho RecyclerView/pooling. |

### 23.1. Cách gỡ lỗi theo thứ tự

1. Đúng Fragment và đúng XML/layout root chưa?
2. `ComposeView` có nằm trong View hierarchy, nhận kích thước hợp lệ không?
3. Đã gọi `setViewCompositionStrategy` trước `setContent` chưa?
4. View tree có LifecycleOwner/owners đúng cho host không?
5. Composable có render được bằng Preview độc lập không?
6. ViewModel factory/DI có tạo được ViewModel và lấy đúng noteId không?
7. `uiState` có phát giá trị và được `collectAsStateWithLifecycle` đọc không?
8. Có collector legacy nào giữ binding sau `onDestroyView` không?
9. Khi View recreation, state quan trọng nằm ở `remember`, ViewModel hay Room?
10. Back/Up có cùng một chủ sở hữu điều hướng không?
11. Nếu lỗi chỉ xảy ra khi keyboard/resize, root Views và Compose có double insets không?
12. Nếu bug sau process death, dữ liệu đã commit vào Room chưa?

Cách này giúp phân biệt lỗi **View integration**, **lifecycle**, **state** và **data**, thay vì gộp mọi vấn đề thành “Compose không tương thích Fragment”.

## 24. Bài thực hành: di trú một màn hình ghi chú

**Bối cảnh:** Ứng dụng đang có `NoteDetailFragment` dùng XML. Nhóm muốn thay phần nhập ghi chú bằng Compose Material 3 mà vẫn giữ Fragment NavController và repository Room. Bạn sẽ làm theo **hai giai đoạn**, nhưng chỉ viết một chức năng ghi chú.

### 24.1. Giai đoạn A — nhúng Compose vào XML

**Đầu vào:** `fragment_note_detail.xml` có một TextView tiêu đề và vùng form cũ.

Thực hiện:

1. Thêm một `ComposeView` vào XML với id `@+id/note_compose_view`.
2. Viết `NoteEditorContent` nhận `NoteEditorUiState` và callback.
3. Trong `onViewCreated`, lấy ComposeView qua ViewBinding hoặc `findViewById`.
4. Thiết lập `DisposeOnViewTreeLifecycleDestroyed`.
5. Gọi `setContent { MaterialTheme { ... } }`.
6. Dùng ViewModel state để cập nhật cả Compose UI và TextView chỉ-đọc cũ.
7. Xóa binding trong `onDestroyView`.
8. Chạy app, nhập tiêu đề và bấm Lưu qua callback ViewModel.
9. Điều hướng sang Fragment khác rồi Back, kiểm tra View mới hoạt động.

### 24.2. Giai đoạn B — chuyển toàn bộ root sang ComposeView

Khi giai đoạn A ổn định:

1. Tạo một Fragment khác hoặc chuyển `NoteDetailFragment` để `onCreateView` trả `ComposeView(requireContext())`.
2. Gán `R.id.note_compose_root` được khai báo trong `ids.xml`.
3. Thiết lập disposal strategy như giai đoạn A.
4. Hiển thị `NoteEditorContent` với cùng ViewModel/repository.
5. Giữ Fragment làm navigation destination; không bắt buộc tạo một Compose NavHost mới.
6. Kiểm tra Back/Up từ composable về Fragment Navigation.
7. Xoay màn hình, thử keyboard, font lớn, TalkBack.
8. Lưu vào Room rồi mở lại app để phân biệt state RAM và dữ liệu bền vững.

**Không cần bắt buộc duy trì hai biến thể trong bản phát hành.** Chúng là các bước luyện tập/di trú cùng một chức năng.

### 24.3. Dữ liệu kiểm thử

| Ca | Tiêu đề | Nội dung | Kỳ vọng |
| --- | --- | --- | --- |
| A | `"  Họp nhóm Android  "` | `"Thử ComposeView."` | UI nhập được, validation/save theo quy tắc ViewModel. |
| B | `"   "` | `"Có nội dung."` | Lỗi tiêu đề; không ghi Room. |
| C | `"Kế hoạch kiểm thử"` | `"Thử Back rồi quay lại Fragment."` | State giữ đúng theo scope/persistence. |
| D | `"Ghi chú ngoại tuyến"` | `"Lưu cục bộ không cần mạng."` | Lưu Room; không báo đã đồng bộ. |
| E | `"Màn hình hẹp"` | Nhiều dòng văn bản | Có thể cuộn đến nút Lưu khi bàn phím mở. |
| F | Bản ghi bị xóa | Dữ liệu không tồn tại trong Room | Hiển thị empty/missing rõ, không crash. |

Các ca độc lập: không ghép dữ liệu hoặc kết quả của ca này vào ca khác nếu chưa yêu cầu.

### 24.4. Bảng ghi nhận

| Mục kiểm tra | Giai đoạn A: XML + ComposeView | Giai đoạn B: ComposeView root | PASS/FAIL |
| --- | --- | --- | --- |
| Render UI | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Nhập tiêu đề/nội dung | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Thu thập ViewModel state | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Không giữ binding sau onDestroyView | [Ghi nhận] | Không dùng binding | [Điền] |
| Dispose theo View lifecycle | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Back vào Fragment cũ | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Xoay màn hình | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Khôi phục dữ liệu đã lưu | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Bàn phím và cuộn | [Ghi nhận] | [Ghi nhận] | [Điền] |
| Accessibility/TalkBack | [Ghi nhận] | [Ghi nhận] | [Điền] |

### 24.5. Tiêu chí hoàn thành

- Fragment mở được và hiển thị UI Compose từ `ComposeView`.
- Có một nguồn state từ ViewModel; không sao chép logic lưu giữa XML và Compose.
- Composition dispose theo View lifecycle, không kéo dài ngoài View cũ.
- ViewBinding được xóa khi View bị hủy.
- Khi Fragment View được tạo lại, UI lấy đúng state theo chính sách ViewModel/Room.
- Không tạo Room trong composable.
- Back/Up không bị hai hệ điều hướng cạnh tranh.
- Người dùng thao tác được qua bàn phím, font lớn và công nghệ hỗ trợ phù hợp.
- Đã kiểm thử state sau rotate, Back và process death riêng biệt.

### 24.6. Câu hỏi tự kiểm tra

1. `ComposeView` là một Fragment, một View hay một composable?
2. Khi muốn thêm một card Compose vào XML, bạn dùng `ComposeView` trong XML hay bắt buộc viết lại cả Fragment?
3. Khi toàn màn hình đã là Compose, có thể trả `ComposeView` từ `onCreateView` mà vẫn giữ Fragment không?
4. Vì sao composition phải dispose theo **Fragment View lifecycle** chứ không chỉ Fragment lifecycle?
5. `DisposeOnViewTreeLifecycleDestroyed` giúp giải quyết điều gì?
6. `onDestroyView` có luôn đồng nghĩa Fragment instance đã bị hủy không?
7. Một biến `remember { mutableStateOf(...) }` có chắc giữ được khi Fragment View bị hủy rồi tạo lại không?
8. Vì sao nhiều ComposeView cùng layout phải có ID duy nhất?
9. ViewModel có constructor nhận repository/noteId thì `by viewModels()` cần thêm gì?
10. Khi XML TextView và Compose cùng hiển thị tiêu đề, chúng nên nhận dữ liệu từ đâu?
11. Vì sao không nên thu thập Flow cho ViewBinding bằng `fragment.lifecycleScope` lâu hơn View?
12. `collectAsStateWithLifecycle` có thay thế việc lưu ghi chú vào Room không?
13. Khi dùng Fragment Navigation, nút Back bên trong composable nên thông báo ai?
14. `MaterialTheme` trong Compose có tự đồng nhất mọi `TextAppearance` XML đang dùng không?
15. Tại sao một Preview đúng không chứng minh việc vào/ra Fragment back stack đã an toàn?
16. Vì sao không nên dùng `DisposeOnViewTreeLifecycleDestroyed` máy móc cho mọi `ComposeView` trong RecyclerView item?
17. Khi server chưa xác nhận đồng bộ, UI có nên nói “Đã đồng bộ” chỉ vì Room save đã thành công không?

### 24.7. Gợi ý tự đối chiếu

1. `ComposeView` là một **Android View** chứa UI được dựng bằng composable.
2. Đặt ComposeView vào XML và gọi `setContent` trong Fragment; không cần viết lại mọi thứ.
3. Có. Fragment vẫn là đơn vị điều hướng/lifecycle.
4. Fragment có thể sống sau khi View đã bị hủy; composition phải theo View đang hiển thị.
5. Dispose composition khi ViewTreeLifecycleOwner của vùng View bị hủy.
6. Không. Fragment trong back stack có thể còn, View đã mất.
7. Không. State local của composition không mặc định sống sau dispose.
8. Để lưu/khôi phục state của từng ComposeView không bị va chạm.
9. Factory/DI có khả năng cấp dependency đúng scope.
10. Cùng `StateFlow`/ViewModel làm nguồn sự thật.
11. Collector có thể tiếp tục giữ binding/View đã chết; dùng `viewLifecycleOwner` và `repeatOnLifecycle`.
12. Không. Lifecycle collection và data persistence là hai việc khác nhau.
13. Fragment/navigation owner qua callback, ví dụ `findNavController().popBackStack()`.
14. Không mặc định. Cần ánh xạ theme/tokens và kiểm tra thực tế.
15. Preview không chạy toàn bộ Fragment lifecycle, navigation, DI hoặc database.
16. Pooling container có chính sách detach/disposal riêng, cần đọc tài liệu cho RecyclerView.
17. Không. “Đã lưu trên thiết bị” và “Đã đồng bộ” khác nhau.

## 25. Ghi nhớ

- **`ComposeView` cho phép thêm Compose vào Fragment mà không bắt buộc di trú cả ứng dụng cùng lúc.**
- Khi chỉ thay một vùng UI, dùng **ComposeView trong XML**; khi thay trọn màn hình, có thể **trả ComposeView từ `onCreateView`**.
- **Luôn quan tâm vòng đời của Fragment View**, không nhầm với Fragment lifecycle: `DisposeOnViewTreeLifecycleDestroyed` là lựa chọn rõ ràng cho ComposeView thuộc Fragment View.
- **ComposeView và ViewModel có vòng đời khác nhau.** Composition có thể bị dispose trong khi ViewModel còn sống; dữ liệu Room tồn tại độc lập.
- **State đi xuống, event đi lên**: Compose UI chỉ hiển thị `UiState` và gọi callback, còn ViewModel/repository xử lý logic và lưu dữ liệu.
- **ViewBinding phải được xóa trong `onDestroyView`**; collector cập nhật View truyền thống nên theo `viewLifecycleOwner`.
- **ID ComposeView phải ổn định và duy nhất**, đặc biệt khi có nhiều ComposeView trong cùng layout và dùng saved state.
- **Không tạo Room, ViewModel hoặc điều hướng mới trong mỗi recomposition**. Trong giai đoạn migration, giữ Fragment Navigation làm chủ đường đi nếu chưa có kế hoạch chuyển đổi toàn diện.
- **Preview không thay thế runtime test**: phải kiểm tra Back, rotate, recreation, bàn phím, TalkBack, dữ liệu offline và bản nháp.
- Bản lưu Room chỉ là **đã lưu trên thiết bị**; đồng bộ bằng WorkManager/server là một quy trình riêng.

### Tài liệu tham khảo chính thức

- [Android Developers — Using Compose in Views (ComposeView/Fragments)](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views).
- [Android Developers — Migration strategy for Jetpack Compose](https://developer.android.com/develop/ui/compose/migrate/strategy).
- [Android Developers — Using Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose).
- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle).
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
- [Android Developers — Collect Flow with lifecycle](https://developer.android.com/develop/ui/compose/state#use-other-types-of-state-in-jetpack-compose).
- [Android Developers — Navigation with Fragments](https://developer.android.com/guide/navigation/use-graph/navigate).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — Testing Compose UI](https://developer.android.com/develop/ui/compose/testing).
