# Chia sẻ theme và trạng thái khi hai hệ giao diện cùng tồn tại

Chuyển một ứng dụng Android từ **Views/XML** sang **Jetpack Compose** thường là quá trình nhiều giai đoạn. Một Fragment có thể vẫn dùng `TextView`, `Button` và layout XML, nhưng thẻ thông báo trạng thái, bộ lọc hoặc biểu mẫu mới đã được viết bằng Compose. Ngược lại, một màn Compose mới có thể nhúng widget View cũ bằng `AndroidView`.

Một màn lai như vậy đặt ra hai câu hỏi quan trọng:

- **Giao diện có nhất quán không?** Phần XML nhận màu và kiểu chữ từ theme của Activity; phần Compose sử dụng `MaterialTheme` của riêng cây Composable. Nếu không ánh xạ, cùng một màn có thể hiện hai màu nền hoặc hai bộ typography không ăn khớp.
- **Trạng thái có thống nhất không?** Nút XML có thể hiện “Ghim”, trong khi Switch Compose báo “Đã ghim” nếu mỗi phần tự giữ một biến boolean riêng.

Bài học thuộc chương **Fragment và chuyển đổi** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi là ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức dữ liệu bằng **ViewModel/StateFlow**, lưu bền vững trong **Room**, đồng bộ ngoại tuyến và tác vụ nền bằng **WorkManager**. Trọng tâm bài là cách **chia sẻ theme, dữ liệu và vòng đời** khi hai hệ giao diện còn cùng tồn tại.

## 1. Kết quả cần đạt

Sau khi học, bạn sẽ có thể:

1. Phân biệt theme của Android View với `MaterialTheme` của Compose; xây một bộ **design tokens dùng chung** cho light/dark mode.
2. Nhúng `ComposeView` trong Fragment XML và đặt `ViewCompositionStrategy` theo vòng đời **View** thay vì đoán theo Fragment.
3. Cho XML và Compose cùng thu thập **một `StateFlow<UiState>`**, không nhân đôi nguồn dữ liệu.
4. Chuyển sự kiện từ cả `Button` XML lẫn `Switch` Compose vào **cùng ViewModel**, để Repository/Room quyết định giá trị đã lưu.
5. Nhúng View cũ trong một màn Compose bằng `AndroidView`, hiểu khác biệt giữa `factory` và `update`.
6. Kiểm tra dark mode, configuration change, back stack, process death, TalkBack, lỗi lưu và đồng bộ nền.

**Ví dụ xuyên suốt:** người học mở ghi chú `note-17`. Fragment XML còn hiển thị tiêu đề và nút **Ghim/Bỏ ghim**; một Compose island bên dưới hiển thị trạng thái lưu và Switch ghim. Cả hai điều khiển phải phản ánh cùng dữ liệu từ Room.

~~~text
Activity: XML DayNight theme
└── MixedNoteFragment
    └── fragment_mixed_note.xml
        ├── TextView: Tiêu đề note-17
        ├── Button: Ghim / Bỏ ghim
        └── ComposeView
            └── StudyComposeTheme
                ├── Text: Đã lưu trên thiết bị / chờ đồng bộ
                └── Switch: trạng thái ghim

XML collector ──┐
                ├── NoteDetailViewModel.uiState (StateFlow)
Compose collector┘                │
                                  ▼
                          NotesRepository
                                  │
                               Room Flow
                                  ▲
                         WorkManager cập nhật
~~~

## 2. Phân chia trách nhiệm của từng hệ

| Vấn đề | Views/XML | Compose | Nguồn chung nên dùng |
| --- | --- | --- | --- |
| Màu, nền, kiểu chữ | Activity theme, `styles.xml`, `colors.xml`, text appearance | `MaterialTheme`, `ColorScheme`, `Typography` | Design tokens/Android resources được ánh xạ rõ |
| Tạo và vẽ phần tử | XML inflate, ViewBinding, `TextView.text` | Hàm `@Composable` nhận state | Model hiển thị bất biến |
| Dữ liệu hiển thị | Fragment collect `StateFlow` rồi render | `collectAsStateWithLifecycle()` | ViewModel giữ `StateFlow<UiState>` |
| Sự kiện người dùng | `setOnClickListener` | `onClick`, `onCheckedChange` | Callback ViewModel |
| Dữ liệu đã lưu | Không lưu ở View | Không lưu ở Composable | Repository/Room |
| Đồng bộ khi mất mạng | Không điều phối trong Fragment render | Không điều phối trong recomposition | Outbox/WorkManager |
| Vòng đời | `viewLifecycleOwner`, `repeatOnLifecycle` | Composition, Lifecycle-aware collection | Vòng đời View của Fragment |

Điểm cốt lõi là **hai cách render, một nguồn sự thật**. XML và Compose không cần gửi giá trị qua lại trực tiếp. Cả hai chỉ gửi hành động vào ViewModel, còn ViewModel cung cấp snapshot mới từ Repository.

## 3. Theme XML không tự trở thành Compose MaterialTheme

Với Android Views, một Activity có thể sử dụng một theme kế thừa `Theme.MaterialComponents.DayNight.NoActionBar`. Các widget XML tra cứu màu, text appearance, shape và thuộc tính từ `Context` hoặc Android resources.

Trong Compose Material 3, `MaterialTheme` là hệ giá trị được cung cấp cho cây Composable qua CompositionLocal: `colorScheme`, `typography`, `shapes`. **Chỉ nhúng `ComposeView` vào một Activity có theme XML không bảo đảm toàn bộ MaterialTheme của Compose tự khớp**.

| Token | Android Views/XML | Compose Material 3 |
| --- | --- | --- |
| Màu chính | `colorPrimary` hoặc `@color/...` | `MaterialTheme.colorScheme.primary` |
| Màu chữ trên nền chính | `colorOnPrimary`/textColor | `MaterialTheme.colorScheme.onPrimary` |
| Màu bề mặt | `colorSurface`, drawable hoặc `@color/...` | `MaterialTheme.colorScheme.surface` |
| Màu chữ nội dung | TextAppearance, `android:textColor` | `MaterialTheme.colorScheme.onSurface` |
| Cỡ/kiểu chữ | `TextAppearance`, `fontFamily`, `sp` | `MaterialTheme.typography` |
| Spacing | `@dimen/...` | `Modifier.padding(dimensionResource(...))` |
| Góc bo | shape drawable hoặc Material shape appearance | `MaterialTheme.shapes` |
| Dark mode | DayNight, `values-night`, `uiMode` | light/dark `ColorScheme` theo cấu hình |

**Ba lựa chọn hợp lý:** dùng một bộ resource chung trong giai đoạn migration; duy trì hai bộ token có bảng ánh xạ và kiểm thử visual; hoặc dùng dynamic color cho cả hai hệ theo chiến lược thiết kế thống nhất. Không tự bật dynamic color ở Compose rồi mặc định XML đã dùng cùng palette.

### Vì sao một cái tên giống nhau chưa đủ?

`Theme.Material3.DayNight` của thư viện Material Components (Views) và `MaterialTheme` của Compose Material 3 không phải hai API cùng giữ một đối tượng theme. Tên gần nhau không có nghĩa mọi màu, shape, elevation, component default sẽ bằng nhau. Cần kiểm thử **kết quả hiển thị thực tế**, không chỉ kiểm tra tên thư viện.

## 4. Tạo color tokens chung cho light và dark

Ví dụ `res/values/colors.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="study_primary">#FF355DA8</color>
    <color name="study_on_primary">#FFFFFFFF</color>
    <color name="study_surface">#FFFFFBFF</color>
    <color name="study_on_surface">#FF1C1B20</color>
</resources>
~~~

Biến thể `res/values-night/colors.xml` dùng **cùng tên** nhưng giá trị phù hợp khi tối:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="study_primary">#FFADC6FF</color>
    <color name="study_on_primary">#FF102F67</color>
    <color name="study_surface">#FF121318</color>
    <color name="study_on_surface">#FFE3E2E9</color>
</resources>
~~~

Android chọn resource theo cấu hình hiện hành. Nếu ứng dụng cho phép ép Dark/Light bằng AppCompat hoặc tính năng riêng, hãy kiểm tra `uiMode` và cả XML/ComposeView nhận cùng cấu hình; không dùng một boolean dark riêng của Compose rồi không cập nhật Activity theme.

Trong `res/values/styles.xml`, ví dụ XML theme (cần thư viện Material Components phù hợp):

~~~xml
<resources>
    <style
        name="Theme.StudyNotes"
        parent="Theme.MaterialComponents.DayNight.NoActionBar">
        <item name="colorPrimary">@color/study_primary</item>
        <item name="colorOnPrimary">@color/study_on_primary</item>
        <item name="colorSurface">@color/study_surface</item>
        <item name="android:colorBackground">@color/study_surface</item>
    </style>
</resources>
~~~

Theme này phải được gắn cho Activity/ứng dụng theo cấu hình Manifest hoặc cơ chế theme hiện có. Các snippet chỉ hiển thị phần liên quan; khi tích hợp, hợp nhất chúng vào resource files thật, không ghi đè vô tình các style khác.

### Ánh xạ color resources sang Compose

~~~kotlin
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.colorResource

@Composable
fun StudyComposeTheme(content: @Composable () -> Unit) {
    val primary = colorResource(R.color.study_primary)
    val onPrimary = colorResource(R.color.study_on_primary)
    val surface = colorResource(R.color.study_surface)
    val onSurface = colorResource(R.color.study_on_surface)

    val scheme = if (isSystemInDarkTheme()) {
        darkColorScheme(
            primary = primary,
            onPrimary = onPrimary,
            surface = surface,
            onSurface = onSurface
        )
    } else {
        lightColorScheme(
            primary = primary,
            onPrimary = onPrimary,
            surface = surface,
            onSurface = onSurface
        )
    }

    MaterialTheme(colorScheme = scheme, content = content)
}
~~~

**Những điều phải kiểm chứng khi đưa vào sản phẩm:**

- `colorResource` lấy màu từ **cùng resource** mà XML dùng; nếu Android chuyển đúng `values-night`, hai phần cùng nhận token dark.
- `isSystemInDarkTheme()` dựa trên cấu hình Android mà composition đang thấy. Khi app có lựa chọn theme độc lập với hệ thống, phải đồng bộ giá trị DayNight của host và cơ chế chọn scheme; không coi đoạn này là toàn bộ trình quản lý theme.
- Ví dụ mới ánh xạ **bốn token**. `ColorScheme` còn nhiều trường như `secondary`, `outline`, `error`, `surfaceContainer`; các thành phần khác có thể vẫn dùng màu mặc định không khớp XML. Hoàn thiện bộ token theo design system thực.
- XML Material Components và Compose Material3 có thể khác **typography, shape, elevation** dù bốn màu giống nhau.
- `StudyComposeTheme` nên bao quanh **vùng Compose của feature**, không đặt một Theme riêng trong từng nút không cần thiết.

## 5. Chia sẻ spacing, chuỗi và typography

### Kích thước và khoảng cách

Trong `res/values/dimens.xml`:

~~~xml
<resources>
    <dimen name="study_spacing_m">16dp</dimen>
    <dimen name="study_spacing_s">8dp</dimen>
</resources>
~~~

XML tham chiếu `android:padding="@dimen/study_spacing_m"`. Compose dùng `dimensionResource`:

~~~kotlin
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.dimensionResource

@Composable
fun ExampleSpacing() {
    val spacing = dimensionResource(R.dimen.study_spacing_m)
    val modifier = Modifier.padding(spacing)
    // Truyền modifier này vào vùng nội dung muốn đặt padding.
}
~~~

`dimensionResource` trả về giá trị Dp trong Compose, nên tránh quy đổi lại bằng pixel một lần nữa. Thiết kế vẫn cần cân nhắc màn nhỏ, font scale và IME; chỉ chia sẻ con số không tự bảo đảm layout thích ứng.

### Chuỗi được bản địa hóa

Ví dụ `res/values/strings.xml`:

~~~xml
<resources>
    <string name="note_pin">Ghim ghi chú</string>
    <string name="note_unpin">Bỏ ghim</string>
    <string name="note_sync_waiting">Đã lưu trên thiết bị, chờ đồng bộ</string>
    <string name="note_saved_locally">Đã lưu trên thiết bị</string>
    <string name="note_loading">Đang tải ghi chú</string>
    <string name="note_not_found">Không tìm thấy ghi chú</string>
    <string name="note_load_failed">Không thể tải ghi chú</string>
</resources>
~~~

Fragment dùng `getString(R.string.note_pin)`, Compose dùng `stringResource(R.string.note_pin)`. Cả hai cùng resource và locale. Trong ứng dụng đa ngôn ngữ, dịch resource theo `values-xx`, không hardcode một bản ở Kotlin XML và bản khác trong Composable.

### Typography và shapes

`TextAppearance` của Views và `MaterialTheme.typography.bodyLarge` của Compose không nhất thiết có cùng font, cỡ hoặc line height. Chọn một **design spec** gồm font family, size (sp), weight, line height, letter spacing và shapes; ánh xạ tương ứng. Kiểm thử cả font scale lớn. Không đặt cỡ chữ bằng px hoặc cố ép một tỉ lệ font cố định để hai hệ “trông giống”.

## 6. Khai báo dependencies và bật ViewBinding

Ví dụ `app/build.gradle.kts` ở mức định hướng (phiên bản lấy từ version catalog của dự án):

~~~kotlin
android {
    buildFeatures {
        compose = true
        viewBinding = true
    }
}

dependencies {
    implementation("com.google.android.material:material:<version>")
    implementation("androidx.compose.ui:ui:<version>")
    implementation("androidx.compose.material3:material3:<version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<version>")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:<version>")
    implementation("androidx.fragment:fragment-ktx:<version>")
}
~~~

`<version>` là placeholder, **không phải phiên bản có thể copy nguyên để build**. Dự án phải cấu hình Compose compiler/plugin tương ứng phiên bản Kotlin/AGP và cơ chế quản lý phụ thuộc hiện hành. Room, WorkManager, Navigation và DI có dependency riêng theo tính năng.

**ViewBinding** sẽ sinh `FragmentMixedNoteBinding` từ `fragment_mixed_note.xml`. Nó giúp truy cập TextView/Button/ComposeView an toàn về tên View; ViewBinding **không tự thu thập StateFlow hay chia sẻ theme**.

## 7. Nhúng ComposeView vào layout Fragment XML

Tạo `res/layout/fragment_mixed_note.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:background="@color/study_surface"
    android:padding="@dimen/study_spacing_m">

    <TextView
        android:id="@+id/noteTitle"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/note_loading"
        android:textColor="@color/study_on_surface"
        android:textSize="20sp" />

    <Button
        android:id="@+id/pinButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/note_pin"
        android:enabled="false" />

    <TextView
        android:id="@+id/errorMessage"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/note_load_failed"
        android:visibility="gone" />

    <ProgressBar
        android:id="@+id/loadingIndicator"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/composeStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

`ComposeView` là một Android View thật trong cây XML, nhưng nội dung bên trong nó được vẽ qua Compose composition. **Theme Compose cần được cung cấp bằng `setContent { StudyComposeTheme { ... } }`**; chỉ khai báo class `ComposeView` trong XML chưa tạo MaterialTheme của bạn.

Ví dụ này cố ý giữ hai điều khiển ghim để kiểm tra state từ hai phía. Trong sản phẩm thật, nên cân nhắc bỏ một điều khiển trùng chức năng nếu nó gây nhiễu TalkBack; không nhất thiết phải để Button và Switch cùng hiện mãi.

## 8. Thiết kế một UiState chung cho XML và Compose

Không tạo `var pinnedInXml` và `var pinnedInCompose` độc lập. Thay vào đó, ViewModel phát một snapshot:

~~~kotlin
data class NoteUiState(
    val noteId: String,
    val title: String = "",
    val isPinned: Boolean = false,
    val pendingSync: Boolean = false,
    val isLoading: Boolean = true,
    val exists: Boolean = false,
    val pinUpdating: Boolean = false,
    val errorMessage: String? = null
)
~~~

Ý nghĩa:

| Trường | XML dùng như thế nào? | Compose dùng như thế nào? |
| --- | --- | --- |
| `title` | TextView hiển thị tên ghi chú | Có thể hiển thị thêm nếu cần |
| `isPinned` | Nút “Ghim/Bỏ ghim” | `Switch.checked` |
| `pendingSync` | Badge nếu màn có | Text trạng thái lưu |
| `isLoading` | `ProgressBar.visibility` | Spinner/placeholder |
| `exists` | Chặn click nếu ID đã bị xóa | Chặn Switch và thông báo NotFound |
| `pinUpdating` | Vô hiệu Button khi đang ghi | Vô hiệu Switch khi đang ghi |
| `errorMessage` | Hiển thị vùng lỗi | Hiển thị lỗi theo UX của pane |

**UiState bất biến không phải kho dữ liệu vĩnh viễn.** `NoteUiState` mô tả thứ đang hiển thị; nguồn dữ liệu đã Save phải ở Room. Nếu tiến trình kết thúc, ViewModel được tạo lại và đọc Repository theo `noteId` để dựng state mới.

### Hợp đồng Repository không phụ thuộc UI toolkit

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class NoteRecord(
    val id: String,
    val title: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)

interface NotesRepository {
    fun observeNote(noteId: String): Flow<NoteRecord?>

    suspend fun setPinned(noteId: String, pinned: Boolean)
}
~~~

Sử dụng `setPinned(id, desiredValue)` giúp diễn đạt **trạng thái mong muốn**, rõ hơn một `toggle()` mù khi hai điều khiển có thể cùng phát action. Repository/Room vẫn phải xử lý concurrency, quyền dữ liệu, trường hợp ID không tồn tại và transaction khi cập nhật trạng thái cần đồng bộ.

## 9. Một ViewModel làm nguồn state của cả hai renderer

ViewModel đọc ID từ `SavedStateHandle`, quan sát Repository và gộp thêm trạng thái thao tác ngắn hạn. Nó không giữ tham chiếu `TextView` hay `ComposeView`.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {

    private val noteId: String =
        requireNotNull(savedStateHandle["noteId"]) {
            "Thiếu noteId"
        }

    private val updating = MutableStateFlow(false)
    private val actionError = MutableStateFlow<String?>(null)

    private val recordState = repository.observeNote(noteId)
        .map { note ->
            if (note == null) {
                NoteUiState(
                    noteId = noteId,
                    isLoading = false,
                    errorMessage = "Ghi chú không còn tồn tại"
                )
            } else {
                NoteUiState(
                    noteId = note.id,
                    title = note.title,
                    isPinned = note.isPinned,
                    pendingSync = note.pendingSync,
                    isLoading = false,
                    exists = true
                )
            }
        }
        .catch { error ->
            if (error is CancellationException) throw error
            emit(
                NoteUiState(
                    noteId = noteId,
                    isLoading = false,
                    errorMessage = "Không thể đọc ghi chú"
                )
            )
        }

    val uiState: StateFlow<NoteUiState> =
        combine(recordState, updating, actionError) {
            record, busy, error ->
            record.copy(
                pinUpdating = busy,
                errorMessage = error ?: record.errorMessage
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NoteUiState(noteId = noteId)
        )

    fun setPinned(desired: Boolean) {
        val snapshot = uiState.value
        if (snapshot.isLoading || !snapshot.exists) return
        if (updating.value) return

        updating.value = true
        actionError.value = null

        viewModelScope.launch {
            try {
                repository.setPinned(noteId, desired)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                actionError.value = "Không thể đổi trạng thái ghim"
            } finally {
                updating.value = false
            }
        }
    }
}
~~~

Vài lưu ý thực tế:

1. `StateFlow` giữ **một giá trị UI hiện tại** và cho nhiều collector đăng ký; `stateIn` chia sẻ pipeline upstream trong `viewModelScope` thay vì để mỗi renderer tự mở Repository riêng.
2. Với `SharingStarted.WhileSubscribed(5_000)`, upstream bắt đầu khi có subscriber và có thể dừng khi cả hai không còn thu thập. Room không mất dữ liệu vì collector UI dừng.
3. `pinUpdating` chặn thao tác lặp trong khoảng Repository xử lý. Khi nhiều cửa sổ/thiết bị cùng sửa, logic concurrency và idempotency vẫn thuộc data layer.
4. Sau action hợp lệ, giá trị `isPinned` **đến từ snapshot Repository mới**. Không tự cập nhật boolean thứ hai ở Fragment hoặc Compose.
5. `errorMessage` trong ví dụ chỉ là chuỗi minh họa; ứng dụng đa ngôn ngữ nên giữ mã lỗi/kiểu lỗi trong ViewModel và ánh xạ sang resource theo locale trong UI.
6. Cần factory/DI để tạo ViewModel có `NotesRepository`. `SavedStateHandle` phải được cung cấp `noteId` theo route.

Khi muốn hỗ trợ thao tác lưu có thể kéo dài và mất mạng, đừng coi `viewModelScope` như hệ thống công việc nền bền vững; đoạn này mới điều phối thao tác UI tới Repository.

## 10. ComposeView phải gắn với lifecycle của Fragment View

Fragment có hai vòng đời liên quan: vòng đời **Fragment** và vòng đời **View được tạo bởi Fragment**. Fragment có thể còn nằm trong back stack sau `onDestroyView`, nên nếu collector hoặc composition vẫn giữ binding cũ, rất dễ rò View hoặc cập nhật giao diện đã bị hủy.

Ví dụ Fragment giữ XML và nhúng ComposeView:

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch

class MixedNoteFragment : Fragment(R.layout.fragment_mixed_note) {

    // ViewModelFactory/DI phải cung cấp Repository.
    private val viewModel: NoteDetailViewModel by viewModels()

    private var _binding: FragmentMixedNoteBinding? = null
    private val binding get() = requireNotNull(_binding)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentMixedNoteBinding.bind(view)

        binding.pinButton.setOnClickListener {
            val latest = viewModel.uiState.value
            viewModel.setPinned(!latest.isPinned)
        }

        binding.composeStatus.apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
            )
            setContent {
                StudyComposeTheme {
                    val state by viewModel.uiState.collectAsStateWithLifecycle()
                    NoteStatusPanel(
                        state = state,
                        onPinnedChange = viewModel::setPinned
                    )
                }
            }
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    renderLegacy(state)
                }
            }
        }
    }

    private fun renderLegacy(state: NoteUiState) {
        binding.loadingIndicator.isVisible = state.isLoading
        binding.noteTitle.text = when {
            state.isLoading -> getString(R.string.note_loading)
            !state.exists -> getString(R.string.note_not_found)
            else -> state.title
        }
        binding.pinButton.text = getString(
            if (state.isPinned) R.string.note_unpin
            else R.string.note_pin
        )
        binding.pinButton.isEnabled =
            state.exists && !state.isLoading && !state.pinUpdating

        binding.errorMessage.text = state.errorMessage
        binding.errorMessage.isVisible =
            !state.errorMessage.isNullOrBlank()
    }

    override fun onDestroyView() {
        // Composition được dispose theo ViewTree lifecycle strategy.
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Điểm cần thiết để chạy ví dụ trong dự án:**

- `FragmentMixedNoteBinding` do ViewBinding sinh từ layout đã tạo; không tự viết class binding.
- `NoteDetailViewModel` có constructor nhận Repository nên `by viewModels()` phải có factory/DI thích hợp; factory mặc định không tự cung cấp dependency nghiệp vụ.
- Navigation/Fragment arguments phải cung cấp `noteId` cho `SavedStateHandle`.
- `NoteStatusPanel` được định nghĩa ở phần tiếp theo.
- Dự án cần thư viện Fragment KTX, Lifecycle runtime KTX/Compose, Compose UI/Material 3 và ViewBinding phù hợp.

### Hai collector không có nghĩa hai nguồn dữ liệu

Fragment có một collector **render sang View**, Compose có một collector **render sang Composable**. Chúng đều **chỉ đọc** `viewModel.uiState`. Không có `mutableStateOf(isPinned)` thứ hai tự quyết định nghiệp vụ. Khi data layer phát snapshot mới, cả hai cập nhật.

### Vì sao dùng DisposeOnViewTreeLifecycleDestroyed?

`ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed` phù hợp với ComposeView nằm trong View tree của Fragment: composition được dispose khi `ViewTreeLifecycleOwner` bị destroyed. Nếu dùng strategy chỉ dispose khi View detach, một số tình huống detach/re-attach có thể làm mất state không đúng lúc, hoặc một host đặc biệt cần strategy khác.

Đối với ComposeView nằm trong hàng RecyclerView được **pool/recycle**, cơ chế tái sử dụng khác với Fragment View thông thường. Không áp dụng một strategy cho mọi chỗ nhúng mà không xét lifecycle và pooling. Khi có **nhiều ComposeView cần khôi phục `rememberSaveable`**, gán cho chúng **ID View duy nhất và ổn định**.

**Chức năng hiển thị này không sở hữu dữ liệu ghi chú.**

## 11. Composable render cùng UiState mà XML đang dùng

Thẻ trạng thái Compose nhận snapshot `NoteUiState` và callback; không truy cập DAO hay tạo ViewModel riêng. Có thể dùng chính thành phần này khi chuyển toàn màn Fragment sang Compose về sau.

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.dimensionResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteStatusPanel(
    state: NoteUiState,
    onPinnedChange: (Boolean) -> Unit
) {
    val spacing = dimensionResource(R.dimen.study_spacing_m)
    val pinLabel = stringResource(R.string.note_pin)

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(spacing)
    ) {
        if (state.isLoading) {
            CircularProgressIndicator()
        } else if (!state.exists) {
            Text(stringResource(R.string.note_not_found))
        } else {
            val syncLabel = if (state.pendingSync) {
                stringResource(R.string.note_sync_waiting)
            } else {
                stringResource(R.string.note_saved_locally)
            }

            Text(
                text = syncLabel,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.testTag("compose_sync_status")
            )

            Row(
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(pinLabel)

                Switch(
                    checked = state.isPinned,
                    onCheckedChange = onPinnedChange,
                    enabled = !state.pinUpdating,
                    modifier = Modifier
                        .testTag("compose_note_pin")
                        .semantics {
                            contentDescription = pinLabel
                        }
                )
            }
        }
    }
}
~~~

Khi nhấn Switch, `onPinnedChange` gọi `viewModel.setPinned(desiredValue)`. Khi nhấn Button XML, `setOnClickListener` gọi **cùng ViewModel**. Trạng thái ghim không được “đẩy” trực tiếp từ View sang Compose hoặc ngược lại.

**Kiểm thử tiếp cận:** `Switch` của Material cung cấp vai trò và giá trị bật/tắt; tên thao tác phải rõ bằng TalkBack. Trong ví dụ, mô tả cho Switch lấy từ resource tiếng Việt. Nếu Text bên cạnh bị đọc lặp, cải thiện semantics theo thiết kế sản phẩm. Một nút XML và một Switch Compose làm cùng một việc là lựa chọn **để học khả năng chia sẻ state**, không nhất thiết là UX cuối cùng.

### Đừng đặt side effect vào phần render

Hai trường hợp sai:

~~~kotlin
// Sai: mỗi lần ViewModel phát state hoặc Fragment render lại
// đều có thể gây một lần ghi nghiệp vụ mới.
fun renderLegacyBad(state: NoteUiState) {
    if (state.isPinned) repository.setPinned(state.noteId, true)
}

@Composable
fun NoteBadgeBad(state: NoteUiState) {
    // Sai: recomposition có thể xảy ra nhiều lần.
    requestSyncFromNetwork()
    Text(state.title)
}
~~~

Đoạn trên là **phản ví dụ khái niệm**, chưa xét kiểu trả về `suspend` của Repository. Một renderer chỉ nên **đọc state và trình bày**. Khi người dùng có hành động, UI gửi action một lần; data layer xác định có phải ghi hay không. Không gọi Save hay enqueue WorkManager trong thân `@Composable` hoặc trong `renderLegacy(state)`.

## 12. Hướng ngược lại: AndroidView bên trong Compose

Trong quá trình migration, đôi khi màn mới dùng Compose nhưng vẫn cần một widget View cũ như trình xem tài liệu đặc thù hoặc điều khiển bản đồ chưa chuyển sang Compose. Dùng `AndroidView` để tạo và cập nhật widget từ state Compose:

~~~kotlin
import android.util.TypedValue
import android.widget.TextView
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacyStatusText(label: String) {
    AndroidView(
        modifier = Modifier.fillMaxWidth(),
        factory = { context ->
            TextView(context).apply {
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            }
        },
        update = { view ->
            view.text = label
        }
    )
}
~~~

Ví dụ dùng `TextView` chỉ để làm rõ API: nếu màn thuần Compose, thông thường `Text` là đủ. Với một custom View chưa thay thế được:

- `factory` tạo View và thiết lập tài nguyên cần có một lần cho instance hiện tại.
- `update` đưa **giá trị đang có** vào View. Nó có thể chạy sau recomposition; đừng mở database hoặc gửi mạng mỗi lần update.
- Nếu custom View đăng ký listener/callback, cần quy ước xử lý và gỡ tài nguyên; xem các API reuse/release của `AndroidView` theo phiên bản Compose.
- Android View tạo bằng `AndroidView` sử dụng `Context` của host, nên có thể hưởng theme XML; Compose bao quanh vẫn sử dụng `MaterialTheme` riêng. Chúng cần được đồng bộ bằng token/ánh xạ như các mục trước.

### Tránh vòng lặp khi cập nhật EditText

Khi legacy control có `TextWatcher`, việc UI gọi `EditText.setText(...)` có thể kích hoạt watcher. Watcher lại gửi action vào ViewModel và tạo một vòng:

~~~text
ViewModel.uiState.title
    ↓
AndroidView.update → EditText.setText(title)
    ↓
TextWatcher.onTextChanged
    ↓
ViewModel.onTitleChanged(title)
    ↓
StateFlow phát lại
    ↓
AndroidView.update ...
~~~

Một hướng kiểm soát là **so sánh nội dung hiện tại trước khi gán**, và nếu cần có cờ phân biệt cập nhật do người dùng so với cập nhật do render:

~~~kotlin
if (editText.text.toString() != state.title) {
    editText.setText(state.title)
}
~~~

Dòng trên hạn chế gán không cần thiết nhưng chưa giải quyết hoàn toàn vị trí cursor, IME composition hoặc xung đột khi hai vùng nhập cùng sửa một draft. Với biểu mẫu thực, cần một **hợp đồng ownership của draft**, xử lý selection và tránh tạo feedback loop. Dữ liệu nhập quan trọng chỉ nên có **một state holder** rõ ràng.

## 13. Vòng đời của hai cây giao diện

Fragment có thể còn tồn tại trên back stack dù View của nó đã bị hủy. ComposeView nằm trong View đó cần được dispose thích hợp; những coroutine đang giữ binding không được tiếp tục cập nhật View cũ.

| Sự kiện | Legacy Views | Compose island | ViewModel / Room |
| --- | --- | --- | --- |
| Fragment tạo View | Inflate XML, ViewBinding | `ComposeView.setContent` tạo composition | ViewModel được scope theo owner |
| `STARTED` | `repeatOnLifecycle(STARTED)` bắt đầu collect | `collectAsStateWithLifecycle` bắt đầu collect | StateFlow phát snapshot hiện tại |
| `STOPPED` | Collector XML ngừng | Collector lifecycle-aware Compose ngừng | Bản ghi Room vẫn tồn tại |
| `onDestroyView` | Bỏ binding, View cũ được giải phóng | Dispose theo ViewTree strategy | ViewModel có thể vẫn tồn tại |
| Xoay thiết bị | Inflate lại View | Tạo lại composition | ViewModel thường tồn tại khi config change và scope đúng |
| Process death | View và Fragment instance cũ mất | Composition cũ mất | Khôi phục ID từ state hợp lệ rồi đọc Room |
| Quay lại sau force-stop | Dựng màn mới | Dựng composition mới | Không bảo đảm UI stack cũ; bản ghi Room còn nếu app data chưa xóa |

**`LaunchedEffect` không tự ngừng chỉ vì Activity chuyển sang `STOPPED`** nếu composition vẫn tồn tại. Khi theo dõi sự kiện chỉ cần lúc foreground, dùng `repeatOnLifecycle` bên trong coroutine hoặc API lifecycle-aware phù hợp. Đối với dữ liệu render, `collectAsStateWithLifecycle` là lựa chọn thông dụng.

### Vì sao không tạo thêm LiveData làm cầu nối bắt buộc?

Một Fragment XML có thể collect `StateFlow` trực tiếp nên **không bắt buộc chuyển StateFlow thành LiveData** rồi đồng bộ hai nguồn. Nếu dự án cũ có API chỉ nhận LiveData, bạn có thể tạo adapter **một chiều** cho phần đó, nhưng không để LiveData và StateFlow cùng là nơi được ghi state và phải reconcile lẫn nhau.

### Vị trí ViewModel owner

Nếu Fragment đã sở hữu `private val viewModel by viewModels<...>()`, truyền cùng instance vào nội dung Compose bằng callback/state, như ví dụ. Tự gọi một hàm lấy ViewModel ở cây Compose với owner khác có thể vô tình tạo **instance thứ hai**, khiến hai hệ không còn cùng state. Khi cần chia sẻ với nhiều Fragment, chọn owner/Navigation scope phù hợp (Activity hoặc NavBackStackEntry) từ kiến trúc; không đổi scope chỉ vì có ComposeView.

## 14. Navigation, saved state và bản nháp

Một ComposeView nhúng trong Fragment **không cần tự tạo NavHost thứ hai** nếu chỉ hiển thị thẻ trạng thái hoặc một phần form. Navigation cấp ứng dụng vẫn do graph hiện hành quản lý. Truyền ID nhỏ qua route/arguments rồi dùng `SavedStateHandle`/Repository tải lại dữ liệu; không truyền cả Room Entity lớn vào SavedState.

Phân biệt:

| Thông tin | Nơi lưu phù hợp |
| --- | --- |
| Đích Fragment/route đang mở, `noteId` | Navigation state/arguments, SavedStateHandle |
| Nội dung đã Save | Room/Repository |
| Trạng thái UI hiện tại để render | ViewModel StateFlow |
| Menu mở, vị trí cuộn ngắn hạn | Compose `rememberSaveable` hoặc View saved state |
| Draft nhỏ cần cứu qua một số lần Activity recreation | SavedStateHandle/rememberSaveable tùy owner |
| Draft dài phải sống qua đóng ứng dụng | Room draft/nguồn lưu trữ bền vững |
| Đồng bộ còn chờ | Room outbox và WorkManager |

Nếu cả một ComposeView và legacy EditText cùng sửa draft, không tạo **hai text field state** không liên kết. Định nghĩa một `titleDraft` ở ViewModel rồi cho hai renderer đọc/dispatch action; xử lý cẩn thận `TextWatcher` và selection/cursor. Khi đổi layout hoặc theme, không được tự động gọi Save.

**Lưu ý:** `rememberSaveable` và `SavedStateHandle` dựa vào saved state mà Android cung cấp; không phải kho bền vững tuyệt đối, không bảo đảm giữ bản nháp dài sau mọi dạng đóng ứng dụng/force-stop.

## 15. Ghi Room và đồng bộ WorkManager không thuộc các renderer

Khi người học ghim `note-17` lúc offline:

1. Nút XML hoặc Switch Compose gọi `viewModel.setPinned(true)`.
2. ViewModel gửi **ý định** cho Repository.
3. Repository ghi trạng thái ghim vào Room, đồng thời đánh dấu pending/outbox khi cần đồng bộ.
4. Room phát dữ liệu mới; ViewModel cập nhật StateFlow.
5. Cả XML lẫn Compose render `isPinned = true` và thông báo chờ đồng bộ.
6. WorkManager đọc outbox bền vững khi có điều kiện mạng, thực hiện retry/idempotency và cập nhật Room khi có kết quả thực.
7. Nếu người dùng chuyển màn hoặc Fragment bị hủy, bản ghi đã commit vẫn còn.

~~~mermaid
sequenceDiagram
    participant X as XML Button
    participant C as Compose Switch
    participant V as ViewModel
    participant R as Repository / Room
    participant W as WorkManager
    X->>V: setPinned(true)
    V->>R: setPinned(note-17, true)
    R-->>V: Flow: pinned=true, pendingSync=true
    V-->>X: render UiState
    V-->>C: render UiState
    W->>R: Đọc pending/outbox khi có điều kiện
    R-->>W: Công việc cần đồng bộ
    W->>R: Ghi kết quả server sau retry
    R-->>V: Flow trạng thái mới
    V-->>X: Cập nhật nhãn
    V-->>C: Cập nhật trạng thái
~~~

**Không enqueue WorkManager trong `ComposeView.setContent`, `LaunchedEffect(Unit)` của một badge hay `Fragment.onViewCreated` chỉ để “chắc chắn đồng bộ”**. Những điểm này có thể chạy lại do dựng View/recomposition. Data layer cần bảo đảm cập nhật/outbox bằng transaction phù hợp; scheduling có thể cần rà soát lại outbox nếu tiến trình kết thúc giữa lúc commit Room và enqueue work.

**Không đồng nhất “đã lưu trên thiết bị” với “đã đồng bộ lên server”.** `pendingSync = false` trong ví dụ chỉ nói không có pending theo model tối giản; muốn thông báo “Đã đồng bộ” cần dữ liệu xác nhận server riêng.

## 16. Ma trận kiểm thử màn lai XML và Compose

| Mã | Tình huống | Kết quả phải xác nhận |
| --- | --- | --- |
| T01 | Room có `note-17` chưa ghim | XML Button ghi “Ghim”, Compose Switch off |
| T02 | Nhấn Button XML | Repository nhận đúng `note-17` và `true`; Switch chuyển on |
| T03 | Tắt Switch Compose | Repository nhận đúng `note-17` và `false`; Button trở về “Ghim” |
| T04 | Room phát cập nhật pending sync | Badge Compose cập nhật không cần click |
| T05 | Chuyển light → dark | XML/Compose dùng đúng token dark, chữ đủ tương phản |
| T06 | App dùng theme Light cưỡng bức | Hai renderer vẫn cùng mode theo quy ước app |
| T07 | Xoay màn đang ở note-17 | Không mất ID; cả hai đọc state hiện tại từ Repository |
| T08 | Fragment rời back stack và View bị hủy | Không cập nhật binding cũ, composition dispose |
| T09 | Quay lại Fragment | View/ComposeView mới hiển thị cùng dữ liệu đã lưu |
| T10 | Có nhiều ComposeView với saved state | Mỗi View có ID duy nhất, không khôi phục nhầm |
| T11 | Repository báo lỗi | Có thông báo, không nhận nhầm “đã lưu thành công” |
| T12 | Nhấn XML/Compose nhanh liên tiếp | Không gửi hai thao tác sai thứ tự ngoài hợp đồng |
| T13 | Mất mạng khi ghim | Ghi Room và pending/outbox; UI vẫn phản ánh thay đổi cục bộ |
| T14 | WorkManager đồng bộ hoàn tất | Hai renderer nhận trạng thái mới từ Room |
| T15 | Process recreation | Dựng lại từ ID/saved state hợp lệ và bản ghi Room |
| T16 | Font scale lớn + TalkBack | Nhãn, vai trò Switch/Button và vùng chạm vẫn dùng được |
| T17 | Bật bàn phím và edge-to-edge | Insets không bị áp dụng hai lần gây che nội dung |
| T18 | Di chuyển sang màn Compose hoàn chỉnh | Repository/ViewModel không cần viết lại |

### Unit test cho cùng StateFlow

Một fake Repository có thể cung cấp luồng dữ liệu có thể điều khiển:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeNotesRepository(initial: NoteRecord?) : NotesRepository {
    private val current = MutableStateFlow(initial)
    val calls = mutableListOf<Pair<String, Boolean>>()

    override fun observeNote(noteId: String): Flow<NoteRecord?> =
        current.map { note -> note?.takeIf { it.id == noteId } }

    override suspend fun setPinned(noteId: String, pinned: Boolean) {
        calls += noteId to pinned
        val previous = current.value
            ?: error("Bản ghi không còn tồn tại")
        check(previous.id == noteId)
        current.value = previous.copy(
            isPinned = pinned,
            pendingSync = true
        )
    }
}
~~~

Với `runTest`, `MainDispatcherRule` và một collector đang hoạt động, kiểm tra:

- `viewModel.setPinned(true)` gọi fake Repository một lần với `noteId` đúng.
- Fake phát snapshot mới; `uiState.isPinned` chuyển thành true.
- Khi fake ném lỗi, `pinUpdating` quay về false và UI có thông báo.
- Có **hai collectors** cùng nghe StateFlow nhưng chỉ **một action** thì Repository chỉ nhận **một lệnh ghi**.
- Khi không có collector, `stateIn(WhileSubscribed)` có thể chưa chạy upstream; test phải tạo collector trước khi kỳ vọng giá trị không còn là initial state.

Đây là **unit test logic**, không chứng minh Room DAO, migration hay WorkManager thật đúng. Những thành phần đó cần kiểm thử riêng.

### Kiểm thử tích hợp Espresso + Compose UI Test

Có thể dùng Espresso cho View XML và Compose test API cho ComposeView trong cùng một Activity chứa Fragment. Khung sau giả định một `TestHostActivity` đã được dự án xây để mở Fragment `note-17` với fake Repository:

~~~kotlin
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.matcher.ViewMatchers.withId
import org.junit.Rule
import org.junit.Test

class MixedFragmentUiTest {
    @get:Rule
    val rule = createAndroidComposeRule<TestHostActivity>()

    @Test
    fun clickInXmlUpdatesCompose() {
        onView(withId(R.id.pinButton)).perform(click())

        // Fixture phải bảo đảm fake đã phát bản ghi mới.
        rule.waitForIdle()

        rule.onNodeWithTag("compose_note_pin")
            .assertIsOn()
    }
}
~~~

Đây là **khung kiểm thử**, chưa thể chạy nếu chưa có `TestHostActivity`, test runner, DI/fixture và Fragment setup. `waitForIdle()` chỉ đồng bộ phần Compose theo khả năng của test framework, **không tự chờ toàn bộ IO, Room hay WorkManager**. Khi chạy test tích hợp dữ liệu bất đồng bộ, dùng fake có lịch điều khiển hoặc cơ chế idling/đợi điều kiện rõ ràng.

Chiều ngược lại cần test `Switch` Compose bằng `performClick()` rồi xác minh văn bản nút XML bằng Espresso. Test dark mode cần cả kiểm tra theme/token và quan sát UI thực, vì so một `StateFlow<Boolean>` không chứng minh màu/chữ hiển thị đúng.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Chỉ đặt XML DayNight theme, không bọc Compose MaterialTheme | Màu thành phần Compose khác XML | Ánh xạ design tokens và cung cấp theme cho island |
| Chỉ bật dynamic color trong Compose | Hai vùng cùng màn dùng palette khác | Đồng bộ chính sách dynamic color với Views |
| Hardcode màu hex trong Composable | Dark mode không theo resources | Dùng token/color scheme, kiểm tra values-night |
| Giữ hai `mutableStateOf` độc lập | Nút XML và Switch Compose lệch | Cùng đọc một `StateFlow<UiState>` |
| XML tự đảo ghim rồi ghi DB sau | Tạm hiển thị sai khi Repository lỗi | Render từ state nguồn, hoặc optimistic update có rollback |
| Mỗi renderer tự mở Room query không phối hợp | Trùng công việc, sai ownership | Repository/VM dùng state chia sẻ |
| Collect XML theo vòng đời Fragment thay vì View | View đã hủy nhưng collector còn giữ binding | Dùng `viewLifecycleOwner.repeatOnLifecycle` |
| Quên dispose composition đúng host | Rò hoặc mất state khi detach | Chọn ViewCompositionStrategy theo lifecycle |
| Hai ComposeView có cùng ID | Saved state có thể bị nhầm | Gán ID duy nhất/ổn định |
| Tạo một ViewModel khác bên trong Compose | Hai bộ state không đồng nhất | Truyền ViewModel/UiState/callback của owner đúng |
| Gọi Save trong render hoặc `setContent` | Recomposition/tạo lại View gây ghi lặp | Save chỉ từ action nghiệp vụ |
| AndroidView.update luôn tạo network request | Mỗi recomposition tăng side effect | Update chỉ gán trạng thái UI |
| TextWatcher phát lại khi setText | Vòng lặp cập nhật hoặc mất cursor | So giá trị, phân biệt user/programmatic updates |
| Adapter hoặc UI lên lịch worker trong bind | Enqueue trùng, không bền vững | Repository/outbox + WorkManager |
| Chỉ test Compose, bỏ qua XML | Màn lai vẫn có lỗi ở legacy View | Kết hợp Espresso, Compose test, TalkBack |
| Insets bị cộng hai lần | Nội dung bị đẩy/cắt | Chỉ định trách nhiệm xử lý Insets theo vùng |

## 18. Lộ trình chuyển đổi an toàn

1. **Giữ data layer hiện tại:** Repository, Room DAO, hợp đồng đồng bộ và ViewModel nếu đã ổn định.
2. **Chốt design tokens:** các giá trị light/dark, typography, spacing và string resources.
3. **Tách sự kiện khỏi renderer:** XML nhận click → ViewModel, Compose nhận click → cùng ViewModel.
4. **Nhúng một ComposeView nhỏ:** một badge hoặc vùng lọc độc lập để xác minh lifecycle/theme.
5. **Thiết lập StateFlow chung:** cả XML và Compose đọc một nguồn snapshot; không tạo bản sao mutable.
6. **Kiểm tra lifecycle:** ViewTree composition disposal, `viewLifecycleOwner`, navigation back stack.
7. **Tăng phạm vi Compose từng phần:** chuyển một vùng UI rồi kiểm thử click, state, theme, accessibility và layout.
8. **Đánh giá mức trùng lặp:** không giữ hai điều khiển làm cùng chức năng nếu không có ích cho UX.
9. **Chuyển cả màn khi phù hợp:** thay XML host bằng Compose nếu nhóm đã đủ test; giữ Repository/Room, không nhất thiết rewrite data layer.
10. **Đo và xác minh bản phát hành:** profiler, startup, jank, font scale, tablet, offline và release build trước Google Play.

Trong mỗi giai đoạn, cần có điểm rollback rõ ràng. Không nên vừa thay toàn bộ navigation, vừa đổi schema Room, vừa chuyển theme và đồng bộ server trong một thay đổi quá lớn nếu chưa có bộ kiểm thử đáng tin.

## 19. Bài thực hành: một ghi chú, hai hệ giao diện

Giả sử Room đang lưu đúng một ghi chú:

| Trường | Giá trị ban đầu |
| --- | --- |
| `noteId` | `note-17` |
| `title` | “Room ngoại tuyến” |
| `isPinned` | `false` |
| `pendingSync` | `true` |
| Chế độ giao diện | Light |
| Màn | XML Fragment chứa một ComposeView |

**Đề bài:**

1. XML hiển thị tiêu đề “Room ngoại tuyến” và nút “Ghim ghi chú”.
2. Compose hiển thị “Đã lưu trên thiết bị, chờ đồng bộ” và Switch ở trạng thái off.
3. Nhấn nút XML, ViewModel gọi `setPinned("note-17", true)`. Khi Repository phát trạng thái đã lưu, cả XML Button đổi “Bỏ ghim” và Compose Switch chuyển on.
4. Tắt Switch Compose, cả hai vùng về trạng thái chưa ghim. Mọi action vẫn nhắm đúng `note-17`.
5. Đổi sang dark mode. XML và Compose cùng lấy giá trị dark từ bộ token `study_primary`, `study_surface` và `study_on_surface`.
6. Xoay màn rồi quay lại; hai vùng vẫn hiển thị dữ liệu từ Room, không tự tạo bản ghi khác.
7. Ghim khi offline. Room giữ thay đổi và outbox; WorkManager xử lý về sau, không phụ thuộc ComposeView còn tồn tại.
8. Kiểm tra TalkBack, chữ lớn và tương tác từ cả hai phía.

**Thực hành tự làm:** tạo layout Fragment, bật ViewBinding, viết Composable thẻ trạng thái, ánh xạ XML/Compose theme, định nghĩa `NoteUiState` và `NotesRepository`, thu thập StateFlow theo `viewLifecycleOwner` và `collectAsStateWithLifecycle`, sau đó viết ít nhất **bốn test** cho click hai chiều, dark mode và offline.

### Gợi ý tự đối chiếu

- **Một nguồn dữ liệu:** Room/Repository cho dữ liệu đã commit; ViewModel giữ `StateFlow<NoteUiState>`; cả hai renderer chỉ đọc snapshot.
- **Theme dùng chung:** XML dùng `@color/study_*`, Compose dùng `colorResource(R.color.study_*)` bên trong `MaterialTheme`; muốn đúng hoàn toàn phải ánh xạ thêm typography, shapes và các màu đang dùng.
- **Ghim hai chiều:** không cần lệnh “sao chép nút XML sang Switch”. Cả hai gọi cùng ViewModel, Repository ghi, Room phát, rồi UI tự render.
- **Lifecycle:** Fragment View bị hủy thì collector XML dừng, binding được giải phóng; ComposeView dispose theo ViewTree. View mới sẽ nhận state hiện tại.
- **Offline:** bản ghi đã commit tồn tại trong Room; WorkManager đọc pending/outbox và không dựa vào màn hình.
- **Lỗi nếu giữ cờ riêng:** hai UI lệch sau click, lệch sau xoay, bỏ sót bản cập nhật Room/Worker, hoặc action bị xử lý lặp.
- **Kiểm thử:** unit test fake Repository cho state/action, UI test Espresso/Compose cho tương tác, theme test cho light/dark và instrumented test cho vòng đời.

### Tự mở rộng

Thay `TextView` tiêu đề XML bằng một `EditText`, đồng thời thêm `TextField` Compose cùng sửa tiêu đề. Thiết kế **một `titleDraft` của ViewModel**, ngăn vòng `TextWatcher → UiState → EditText.setText → TextWatcher` và đảm bảo con trỏ/IME không nhảy. Khi người học chưa Save nhưng ứng dụng bị đóng hẳn, phân biệt giới hạn của `SavedStateHandle` với **autosave draft vào Room**.

## 20. Tài liệu chính thức

- [Android Developers — Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): ComposeView, setContent, CompositionStrategy và Fragment.
- [Android Developers — Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): AndroidView, cập nhật View và tái sử dụng.
- [Android Developers — Migrate to Compose](https://developer.android.com/develop/ui/compose/migrate/migration-strategy): chuyển đổi từng phần và kiểm soát biên hệ thống.
- [Android Developers — Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): MaterialTheme, ColorScheme, typography và shapes.
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding): truy cập XML View và giải phóng binding trong Fragment.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): repeatOnLifecycle, View lifecycle.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): trạng thái dùng chung và collection.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): giới hạn state restoration.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu cục bộ và Flow.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room/outbox, trạng thái đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền độc lập UI.
- [Android Developers — Test Compose](https://developer.android.com/develop/ui/compose/testing): kiểm thử ngữ nghĩa và tương tác.

**Tổng kết:** Khi **Views/XML và Jetpack Compose cùng tồn tại**, có ba ranh giới phải thống nhất: **theme**, **trạng thái** và **vòng đời**. Theme XML và Compose `MaterialTheme` cần **ánh xạ design tokens**, không tự đồng bộ; cả hai renderer nên đọc **cùng ViewModel/StateFlow**, không tạo hai nguồn ghim/bản nháp; `ComposeView` và XML collectors phải theo **lifecycle của View trong Fragment**. Dữ liệu đã lưu thuộc **Room/Repository**, còn **WorkManager** phụ trách công việc bền vững khi ứng dụng không còn hiển thị màn đó.

