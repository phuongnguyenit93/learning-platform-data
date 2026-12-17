# Chọn chiến lược giải phóng Composition theo chủ sở hữu

## 1. Bối cảnh: chuyển một Fragment XML sang Compose mà không làm mất state hoặc giữ View cũ

Bạn đang chuyển dần một ứng dụng học Android từ **Fragments và Views/XML** sang **Kotlin + Jetpack Compose**. Người học mở một Fragment **Chi tiết bài học**, đánh dấu một bài đã hoàn thành, rồi điều hướng tới màn khác. Fragment cũ có thể vẫn còn trong **back stack**, nhưng **View của Fragment cũ đã bị hủy**. Khi quay lại, Android tạo một View mới cho chính Fragment đó.

Nếu Compose được nhúng qua `ComposeView` mà Composition vẫn sống theo vòng đời **Fragment instance** thay vì **Fragment View**, nó có thể tiếp tục giữ đối tượng UI cũ, listeners, state và tham chiếu đến Activity. Ngược lại, nếu Composition bị hủy quá sớm mỗi lần một View tạm rời cửa sổ, bạn có thể mất state cục bộ hoặc tạo lại composition tốn kém.

Trong một danh sách `RecyclerView` có mỗi hàng được dựng bằng `ComposeView`, vấn đề lại khác: item rời màn hình có thể **được đưa vào pool để tái sử dụng**, nên việc hủy Composition ngay ở mọi sự kiện detach không phải lúc nào cũng phù hợp.

Bài thuộc chương **Fragment và chuyển đổi** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun phát triển ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu tiến độ bằng Room, đồng bộ offline với WorkManager, kiểm thử trên thiết bị, đánh giá hiệu năng và phát hành qua Google Play. Trong quá trình chuyển đổi từng màn hình, việc chọn **`ViewCompositionStrategy`** đúng giúp Compose và View system chia sẻ vòng đời một cách an toàn.

**Mục tiêu sau bài học:**

1. Phân biệt vòng đời của **Fragment**, **Fragment View**, **ComposeView** và **Composition**.
2. Giải thích ý nghĩa của bốn chiến lược `ViewCompositionStrategy` phổ biến và mặc định hiện hành.
3. Chọn **`DisposeOnViewTreeLifecycleDestroyed`** cho `ComposeView` do Fragment View sở hữu.
4. Chỉ dùng **`DisposeOnLifecycleDestroyed(owner)`** khi biết rõ LifecycleOwner có vòng đời tương ứng với cây View.
5. Giữ chiến lược **Default** cho item `ComposeView` trong `RecyclerView` và pooling container phù hợp.
6. Nhận biết khi Composition bị dispose thì `remember`, effects và coroutine gắn với Composition bị ảnh hưởng thế nào.
7. Giữ state nghiệp vụ trong ViewModel/Room, kiểm thử vòng đời Fragment, back stack, rotate và pool.
8. Vẽ được sơ đồ ra quyết định và giải thích vì sao một lựa chọn tưởng an toàn có thể gây leak hoặc mất state.

## 2. Composition, ComposeView và LifecycleOwner là những thứ khác nhau

### 2.1. ComposeView là cầu nối giữa hai hệ thống UI

`ComposeView` là một Android `View` có thể chứa nội dung Compose:

~~~kotlin
import android.content.Context
import androidx.compose.material3.Text
import androidx.compose.ui.platform.ComposeView

fun createLessonView(context: Context): ComposeView =
    ComposeView(context).apply {
        setContent {
            Text("Chi tiết bài học")
        }
    }
~~~

Đoạn code tạo một View có khả năng hiển thị Compose. Nó **chưa giải quyết** khi nào Composition bên trong phải được giải phóng. Quyết định đó phụ thuộc cách View được sở hữu và đặt trong cây View.

**Composition** là phần trạng thái và cấu trúc nội bộ Compose theo dõi các lời gọi composable, state đọc trong composition và effects. Nó có vòng đời riêng và **không đồng nghĩa** với object `ComposeView` hoặc object `Fragment`.

### 2.2. Bốn vòng đời cần tách biệt

| Đối tượng | Thời gian sống | Điểm kết thúc liên quan |
| --- | --- | --- |
| **Fragment instance** | Có thể tồn tại trên back stack ngay cả khi View không còn | `onDestroy()` / Fragment lifecycle `DESTROYED` |
| **Fragment View tree** | Được tạo ở `onCreateView()` hoặc bằng layout Fragment, có thể bị hủy và tạo lại | View lifecycle `DESTROYED` ngay trước/trong chu kỳ `onDestroyView()` |
| **ComposeView** | Một View cụ thể trong cây View được inflate/tạo ra | Bị loại khỏi cây View, giải phóng reference và có thể tạo object mới |
| **Composition trong ComposeView** | Được tạo khi `setContent` có đủ điều kiện tạo composition; sở hữu `remember` và effects | Bị dispose theo `ViewCompositionStrategy` hoặc khi explicit `disposeComposition()` trong trường hợp đặc biệt |

Với một Fragment ở back stack:

~~~text
Fragment instance A
  ├── View tree A1
  │     └── ComposeView A1
  │           └── Composition A1
  │
  ├── onDestroyView: View tree A1 không còn
  │                  Composition A1 phải được giải phóng
  │
  └── quay lại từ back stack:
        View tree A2 mới
          └── ComposeView A2 mới
                └── Composition A2 mới

Fragment instance A có thể vẫn là object cũ trong toàn bộ quá trình.
~~~

Nếu gắn Composition vào `fragment.lifecycle`, bạn có thể giữ **Composition A1** lâu hơn **View tree A1**. Nếu gắn vào **viewLifecycleOwner** thì thời gian sống phù hợp hơn.

### 2.3. Hai câu hỏi cần hỏi trước khi chọn chiến lược

1. **Ai sở hữu cây View chứa ComposeView?** Activity, Fragment View, Dialog View, RecyclerView pool hay một owner đặc thù?
2. **Sự kiện nào thực sự kết thúc quyền sở hữu cây View đó?** Detach tạm thời, pool release, View lifecycle `DESTROYED` hay một Lifecycle cụ thể?

Câu trả lời quan trọng hơn tên của class đang gọi `setContent`.

## 3. `ViewCompositionStrategy` quyết định thời điểm giải phóng

AndroidX Compose cung cấp `ViewCompositionStrategy` thông qua `ComposeView.setViewCompositionStrategy(...)`. Khi Composition bị giải phóng, Compose ngừng theo dõi cây composable đó, hủy những effects gắn với composition và không tiếp tục vẽ UI của Composition cũ.

Các chiến lược chính:

| Chiến lược | Khi nào Composition được dispose? | Trường hợp phù hợp |
| --- | --- | --- |
| **`ViewCompositionStrategy.Default`** | Mặc định hiện hành là `DisposeOnDetachedFromWindowOrReleasedFromPool`; behavior phụ thuộc việc View có thuộc pooling container không | ComposeView thông thường và item của RecyclerView |
| **`DisposeOnDetachedFromWindowOrReleasedFromPool`** | Khi detach khỏi window nếu **không ở pool**; trong pooling container, khi container detach hoặc item bị loại khỏi pool theo quy tắc pooling | Pooling container như RecyclerView |
| **`DisposeOnDetachedFromWindow`** | Mỗi khi View detach khỏi window | Legacy/đặc thù; đã có strategy mới thay thế cho phần lớn nhu cầu |
| **`DisposeOnLifecycleDestroyed(lifecycle/owner)`** | Khi **Lifecycle được truyền vào** đạt `DESTROYED` | Khi biết chính xác LifecycleOwner gắn 1:1 với View |
| **`DisposeOnViewTreeLifecycleDestroyed`** | Khi LifecycleOwner tìm từ **View tree của cửa sổ kế tiếp mà View được attach** đạt `DESTROYED` | ComposeView trong Fragment View; cây View chưa biết owner khi cấu hình |

**Thông tin về Default:** Tài liệu Android Developers mô tả `Default` hiện là `DisposeOnDetachedFromWindowOrReleasedFromPool`. Đây là **chi tiết triển khai có thể thay đổi ở phiên bản tương lai**; không tự coi mọi Compose UI phiên bản cũ luôn có cùng hành vi.

### 3.1. Dòng thời gian của DisposeOnDetachedFromWindow

~~~text
ComposeView được attach
    -> Composition hoạt động
    -> View detach khỏi window
    -> DisposeOnDetachedFromWindow: dispose ngay
~~~

Cách này hợp lý khi detach có nghĩa **View không được dùng nữa**. Nhưng trong một container có cơ chế recycle, detach có thể chỉ là **tạm đưa View ra khỏi màn hình**; dispose ngay dẫn tới tạo/hủy Composition không cần thiết.

### 3.2. Dòng thời gian của Default trong pooling container

~~~text
RecyclerView hiển thị item
    -> ComposeView + Composition hoạt động
    -> Item rời viewport, đưa vào pool
    -> Có thể giữ Composition để tái sử dụng
    -> Item bị loại khỏi pool hoặc pooling container detach
    -> Dispose theo chiến lược mặc định của Compose UI
~~~

Hành vi cụ thể phụ thuộc Compose UI và pooling container hỗ trợ đúng contract. Tránh tự áp dụng các quy tắc cũ từ những phiên bản trước khi RecyclerView/pooling được tích hợp.

### 3.3. Dòng thời gian của DisposeOnViewTreeLifecycleDestroyed

~~~text
Fragment tạo View tree
    -> ComposeView có ViewTreeLifecycleOwner của Fragment View
    -> Composition hoạt động
    -> Fragment View lifecycle chuyển DESTROYED
    -> Composition được dispose
    -> onDestroyView và giải phóng tham chiếu View
    -> Fragment instance vẫn có thể tồn tại
~~~

Chiến lược này đặc biệt hữu ích khi gọi `setViewCompositionStrategy` **trước lúc View được attach**: nó tìm lifecycle owner từ **cây View ở lần attach tiếp theo**, thay vì đòi bạn lấy `viewLifecycleOwner` quá sớm.

## 4. Ma trận chọn chiến lược theo chủ sở hữu

| Vị trí ComposeView | Owner cần theo | Chiến lược nên cân nhắc | Vì sao? |
| --- | --- | --- | --- |
| **Trong Fragment XML layout** | **Fragment View lifecycle** | **`DisposeOnViewTreeLifecycleDestroyed`** | View có thể bị hủy trong khi Fragment vẫn còn |
| **ComposeView làm root của Fragment** | **Fragment View lifecycle** | **`DisposeOnViewTreeLifecycleDestroyed`** | Không cần biết owner ngay khi `onCreateView` đang dựng cây |
| **Fragment có viewLifecycleOwner sẵn** | Chính `viewLifecycleOwner` đó | `DisposeOnLifecycleDestroyed(viewLifecycleOwner)` | Gắn rõ lifecycle nếu biết owner chính xác |
| **ComposeView trong Activity/View thuần** | Thường là View/window | Default | Dispose theo detach nếu không thuộc pooling container |
| **View gắn 1:1 với một LifecycleOwner rõ ràng** | LifecycleOwner riêng của cây View | `DisposeOnLifecycleDestroyed(owner)` | Dispose khi owner tương ứng kết thúc |
| **RecyclerView item ComposeView** | Pooling container và ViewHolder | **Default** | Tránh dispose mọi lần item tạm detach |
| **ComposeView trong DialogFragment có View được Fragment quản lý** | DialogFragment **View** lifecycle nếu có View tree owner hợp lệ | `DisposeOnViewTreeLifecycleDestroyed` | Phải theo View thực, không suy đoán mỗi dialog giống nhau |
| **ComposeView trong dialog tự tạo, không có ViewTreeLifecycleOwner phù hợp** | Owner được cung cấp thủ công hoặc View/window | Default hoặc explicit lifecycle được thiết lập đúng | Xác minh owner thực; không áp dụng mẫu Fragment một cách máy móc |

**Quy tắc lựa chọn:** xác định owner **của View tree**, rồi chọn sự kiện dispose phù hợp. Không dùng `fragment.lifecycle` chỉ vì file Kotlin đang là một Fragment.

## 5. Ví dụ sai: ComposeView sống theo Fragment instance

Một Fragment có thể giữ View ở back stack nhưng sau đó bị destroy View. Ví dụ sau **cố tình sai**:

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment

class WrongLessonFragment : Fragment(R.layout.fragment_lesson_detail) {

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val composeView =
            view.findViewById<ComposeView>(R.id.lessonCompose)

        composeView.setViewCompositionStrategy(
            // SAI: Fragment instance có thể sống lâu hơn View của nó.
            ViewCompositionStrategy.DisposeOnLifecycleDestroyed(
                lifecycle
            )
        )
        composeView.setContent {
            LessonDetailContent(
                title = "Bài 42",
                completed = false,
                onComplete = {}
            )
        }
    }
}
~~~

**Vì sao sai?** `lifecycle` bên trong Fragment là lifecycle của **Fragment instance**, không phải `viewLifecycleOwner.lifecycle`. Fragment được đặt vào back stack có thể giữ instance nhưng phá hủy View; nếu composition sống tới `Fragment.onDestroy()`, nó có thể vô tình giữ callback, state hoặc cây View không còn được dùng.

**Không chỉ là vấn đề memory:** khi quay lại, Fragment tạo một View mới trong khi Composition cũ chưa được giải phóng; việc theo dõi state, callbacks và cấu trúc UI có thể trở nên khó giải thích.

### Không sửa bằng `onDestroy()`

Việc gọi `composeView.disposeComposition()` chỉ trong `Fragment.onDestroy()` vẫn quá muộn cho View đã bị hủy ở `onDestroyView()`. Nếu đã dùng đúng strategy gắn View lifecycle, bạn **không cần** tự dispose trong callback đó chỉ để “cho chắc”.

## 6. Mẫu đúng A: Fragment dùng XML và ComposeView

Đây là tình huống chuyển đổi phổ biến: phần khung cũ vẫn là XML, nội dung chi tiết mới viết bằng Compose.

### 6.1. Layout Fragment

Tạo `res/layout/fragment_lesson_detail.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<FrameLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/lessonCompose"
        android:layout_width="match_parent"
        android:layout_height="match_parent" />
</FrameLayout>
~~~

### 6.2. ViewModel có state màn hình minh họa

Ví dụ gọn giúp tập trung vào lifetime. Dữ liệu ban đầu là state in-memory để thử nghiệm; ở sản phẩm thật, tiến độ phải lấy từ Room/repository.

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class LessonUiState(
    val lessonId: Long = 42L,
    val title: String = "Vòng đời Fragment và Compose",
    val completed: Boolean = false
)

class LessonDetailViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(LessonUiState())
    val uiState = _uiState.asStateFlow()

    fun completeLesson() {
        _uiState.update { current ->
            current.copy(completed = true)
        }
    }
}
~~~

**Giới hạn:** `completeLesson()` chỉ đổi state bộ nhớ; **không phải ghi tiến độ bền vững**. Phần tích hợp Room/WorkManager ở mục sau giải thích cách thay bằng logic thật.

### 6.3. Composable hiển thị nội dung

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun LessonDetailContent(
    title: String,
    completed: Boolean,
    onComplete: () -> Unit
) {
    Column(modifier = Modifier.padding(16.dp)) {
        Text(title)

        Text(
            if (completed) {
                "Đã hoàn thành"
            } else {
                "Chưa hoàn thành"
            }
        )

        Button(
            onClick = onComplete,
            enabled = !completed
        ) {
            Text("Hoàn thành bài học")
        }
    }
}
~~~

Các chuỗi ở ví dụ là tiếng Việt để dễ đọc; dự án đa ngôn ngữ nên đặt text trong Android resources và dùng `stringResource`.

### 6.4. Fragment gắn Composition theo View tree

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class LessonDetailFragment :
    Fragment(R.layout.fragment_lesson_detail) {

    private val viewModel: LessonDetailViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val composeView =
            view.findViewById<ComposeView>(R.id.lessonCompose)

        // Chọn strategy TRƯỚC setContent.
        composeView.setViewCompositionStrategy(
            ViewCompositionStrategy
                .DisposeOnViewTreeLifecycleDestroyed
        )

        composeView.setContent {
            val state by viewModel.uiState.collectAsStateWithLifecycle()

            MaterialTheme {
                LessonDetailContent(
                    title = state.title,
                    completed = state.completed,
                    onComplete = viewModel::completeLesson
                )
            }
        }
    }
}
~~~

**Điểm đúng:**

1. `LessonDetailFragment` có View do `Fragment(R.layout...)` inflate.
2. `ComposeView` nằm trong **cây View của Fragment**, nên lifecycle owner đúng là **Fragment View**.
3. `DisposeOnViewTreeLifecycleDestroyed` theo `ViewTreeLifecycleOwner` ở cây View sau khi attach.
4. `setContent` được gọi sau khi đã đặt strategy.
5. `collectAsStateWithLifecycle()` thu thập `StateFlow` theo lifecycle có sẵn trong composition, **không có một coroutine không owner**.
6. `viewModel` thuộc scope Fragment, có thể giữ dữ liệu khi View được tạo lại theo vòng đời thông thường; Composition cũ **vẫn phải dispose** khi View cũ kết thúc.

**Không cần** giữ `composeView` như field lâu dài của Fragment trong mẫu này. Nó chỉ được truy cập trong `onViewCreated`. Điều đó giảm nguy cơ Fragment giữ View cũ trong back stack.

### Khi quay lại Fragment từ back stack

Cần phân biệt:

- Fragment **instance** có thể vẫn tồn tại.
- View cũ có thể được hủy → Composition cũ dispose.
- Android tạo View mới → `onViewCreated` chạy lại → `setContent` tạo Composition mới.
- ViewModel của Fragment có thể vẫn giữ state mới nhất nếu instance/owner được giữ.
- State đã ghi Room sẽ được khôi phục dù có process death, theo data layer.

Vì vậy, **Composition mới không nhất thiết làm mất dữ liệu nghiệp vụ**. Nó chỉ kết thúc state/effects cục bộ của Composition cũ.

## 7. Mẫu đúng B: ComposeView làm root của Fragment, không cần XML

Khi đã chuyển toàn bộ nội dung của một Fragment sang Compose, bạn có thể trả trực tiếp `ComposeView` trong `onCreateView`.

~~~kotlin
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

class ComposeOnlyLessonFragment : Fragment() {
    private val viewModel: LessonDetailViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )

            setContent {
                val state by viewModel.uiState.collectAsStateWithLifecycle()

                MaterialTheme {
                    LessonDetailContent(
                        title = state.title,
                        completed = state.completed,
                        onComplete = viewModel::completeLesson
                    )
                }
            }
        }
    }
}
~~~

Đây là kiểu ví dụ được Android Developers dùng để hướng dẫn đưa Compose vào Fragment không có XML. `DisposeOnViewTreeLifecycleDestroyed` phù hợp ở `onCreateView` vì ComposeView có thể **chưa được attach vào cây có LifecycleOwner** ngay lúc strategy được thiết lập; owner sẽ được tìm khi View được attach vào window liên quan.

### Nếu cần state được lưu qua View hierarchy

`rememberSaveable` có thể tận dụng saved-state machinery phù hợp, nhưng với `ComposeView` làm root hoặc nhiều ComposeView, nên cung cấp **View ID ổn định** khi cần lưu/khôi phục state.

Bạn có thể khai báo trong `res/values/ids.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <item name="lesson_compose_root" type="id" />
</resources>
~~~

Sau đó trong `ComposeView(requireContext()).apply { ... }` đặt:

~~~kotlin
id = R.id.lesson_compose_root
~~~

ID `R.id.lesson_compose_root` ổn định hơn một ID được tạo ngẫu nhiên mỗi lần tạo View. Nếu bạn nhúng **hai ComposeView độc lập** trong cùng XML, mỗi View cần **ID riêng** để tránh trùng trạng thái lưu/khôi phục.

**Không đánh đồng `rememberSaveable` với database.** Nó chỉ phù hợp state UI nhỏ được cơ chế saved state hỗ trợ. Nội dung bài đã học, tiến độ và ghi chú đã lưu vẫn nên nằm trong Room.

## 8. Mẫu đúng C: biết trước LifecycleOwner của cây View

Nếu bạn thiết lập `ComposeView` trong `onViewCreated`, lúc đó `viewLifecycleOwner` đã có thể truy cập ổn định. Bạn có thể gắn strategy trực tiếp với owner này:

~~~kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)

    val composeView =
        view.findViewById<ComposeView>(R.id.lessonCompose)

    composeView.setViewCompositionStrategy(
        ViewCompositionStrategy.DisposeOnLifecycleDestroyed(
            viewLifecycleOwner
        )
    )

    composeView.setContent {
        // Content gắn với vòng đời View của Fragment.
        LessonDetailContent(
            title = "Bài 42",
            completed = false,
            onComplete = {}
        )
    }
}
~~~

`DisposeOnLifecycleDestroyed(viewLifecycleOwner)` là lựa chọn có chủ đích: **Lifecycle truyền vào phải đại diện cho View tree đang được ComposeView hiển thị**, không phải Fragment instance.

Hai cách tương đương về ý đồ trong Fragment thường gặp:

- `DisposeOnViewTreeLifecycleDestroyed`: **hệ thống tìm owner từ cây View** khi attach; tiện khi chưa có owner tại thời điểm tạo ComposeView.
- `DisposeOnLifecycleDestroyed(viewLifecycleOwner)`: **bạn cung cấp owner cụ thể**; phù hợp khi lifecycle owner chắc chắn tồn tại và có quan hệ 1:1 với View.

**Chú ý khi gọi quá sớm:** `viewLifecycleOwner` thường được lấy an toàn sau khi Fragment đã tạo một View hợp lệ. Để ví dụ dễ kiểm soát, gọi trong `onViewCreated`. Không cất `viewLifecycleOwner` vào một field của Fragment và tái sử dụng nó sau khi View được tạo lại.

**Không chọn:**

~~~kotlin
ViewCompositionStrategy.DisposeOnLifecycleDestroyed(
    this@LessonDetailFragment.lifecycle
)
~~~

Lifecycle của Fragment instance có thể vượt quá View lifecycle, nên đây **không** phải owner tương ứng của ComposeView trong Fragment.

## 9. Nếu Fragment dùng View Binding cùng ComposeView

Khi màn hình XML gồm một số EditText/TextView và một `ComposeView`, View Binding vẫn là công cụ hợp lý để truy cập các View.

Giả sử `fragment_lesson_detail.xml` có ComposeView với ID `lessonCompose` như mục 6:

~~~kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment
import com.example.learning.databinding.FragmentLessonDetailBinding

class BindingLessonFragment : Fragment() {

    private var _binding: FragmentLessonDetailBinding? = null

    private val binding: FragmentLessonDetailBinding
        get() = requireNotNull(_binding)

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        _binding = FragmentLessonDetailBinding.inflate(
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

        binding.lessonCompose.apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )
            setContent {
                LessonDetailContent(
                    title = "Ghi chú Compose",
                    completed = false,
                    onComplete = {}
                )
            }
        }
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Hai thao tác giải phóng khác nhau:**

- `DisposeOnViewTreeLifecycleDestroyed` giải phóng **Composition** khi View lifecycle kết thúc.
- `_binding = null` bỏ tham chiếu **Kotlin → View tree** để Fragment instance không giữ cây View cũ.

Chỉ làm một trong hai có thể chưa đủ. Binding có thể giữ View sau `onDestroyView` nếu không xóa; còn Composition có thể sống lâu hơn nếu gắn sai owner.

Với fragment XML/Compose thực, nên xem xét View Binding, `Fragment(R.layout...)`, ViewModel và lifecycle-aware Flow là **những mảnh ghép bổ sung**, không phải những giải pháp thay thế nhau.

## 10. RecyclerView: để pooling container quyết định, đừng ép Fragment strategy

Giả sử một màn danh sách bài học vẫn dùng `RecyclerView`, nhưng mỗi item hiển thị nội dung bằng Compose. Item `ComposeView` thường **không có lifecycle riêng cho từng bài học**. RecyclerView có quyền detach, recycle và đưa ViewHolder vào pool.

### 10.1. Vì sao DisposeOnDetachedFromWindow gây churn?

~~~text
Người dùng cuộn:
  Item #10 xuất hiện
     -> tạo Composition của ComposeView
  Item #10 tạm rời viewport
     -> detach
  RecyclerView đưa ViewHolder vào pool
  Item #11 cần ViewHolder
     -> attach ViewHolder đã tái sử dụng
~~~

Nếu strategy luôn dispose ở **mọi detach**, một hoạt động cuộn bình thường có thể liên tục hủy/tạo Composition. Trong khi đó, `Default` hiện hành hiểu được pooling container tương thích và chỉ dispose theo điều kiện pool/container thích hợp.

**Không nên** tự áp dụng `DisposeOnViewTreeLifecycleDestroyed` cho mọi item chỉ vì RecyclerView nằm bên trong Fragment. Điều đó có thể giữ Composition của item lâu hơn khi item bị loại khỏi pool, vì Fragment View lifecycle chưa kết thúc. Với item được tái sử dụng, hãy ưu tiên **Default** và quản lý state theo **ID item**, không dựa vào đời sống của ViewHolder.

### 10.2. Adapter minh họa có ComposeView trong ViewHolder

~~~kotlin
import android.view.ViewGroup
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.unit.dp
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

data class LessonRow(
    val id: Long,
    val title: String,
    val completed: Boolean
)

@Composable
private fun LessonRowContent(
    row: LessonRow
) {
    Column(modifier = Modifier.padding(12.dp)) {
        Text(row.title)
        Text(
            if (row.completed) {
                "Đã học"
            } else {
                "Chưa học"
            }
        )
    }
}

class ComposeLessonAdapter :
    ListAdapter<LessonRow, ComposeLessonAdapter.Holder>(DIFF) {

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): Holder {
        val composeView = ComposeView(parent.context).apply {
            layoutParams = RecyclerView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )

            // Giữ ViewCompositionStrategy.Default.
            // RecyclerView hỗ trợ pool; không ép dispose ở mọi detach.
        }
        return Holder(composeView)
    }

    override fun onBindViewHolder(
        holder: Holder,
        position: Int
    ) {
        holder.bind(getItem(position))
    }

    inner class Holder(
        private val composeView: ComposeView
    ) : RecyclerView.ViewHolder(composeView) {

        private var row by mutableStateOf<LessonRow?>(null)

        init {
            // setContent một lần cho ViewHolder, không cần gọi lại
            // setContent trong mỗi onBindViewHolder.
            composeView.setContent {
                val current = row
                if (current != null) {
                    key(current.id) {
                        LessonRowContent(current)
                    }
                }
            }
        }

        fun bind(newRow: LessonRow) {
            row = newRow
        }
    }

    companion object {
        val DIFF = object : DiffUtil.ItemCallback<LessonRow>() {
            override fun areItemsTheSame(
                old: LessonRow,
                new: LessonRow
            ) = old.id == new.id

            override fun areContentsTheSame(
                old: LessonRow,
                new: LessonRow
            ) = old == new
        }
    }
}
~~~

**Giải thích:**

1. `ComposeView` thuộc item của `RecyclerView`, nên ưu tiên **Default** theo tài liệu Compose UI hiện đại.
2. `Holder.row` là Compose state của **ViewHolder hiện tại**, chỉ dùng để render item mà holder đang đại diện.
3. `onBindViewHolder` cập nhật object bất biến mới; composition đọc state đó và có thể recomposition.
4. `key(current.id)` giúp xác định phạm vi state con theo ID khi holder được tái dùng cho item khác. Với state quan trọng, vẫn nên **hoist theo ID** lên ViewModel/repository, không trông chờ vào lifetime của holder.
5. `ListAdapter` và `DiffUtil` quyết định dữ liệu nào thay đổi; ViewCompositionStrategy không thay thế logic danh sách.

**Giới hạn tích hợp:** Project cần AndroidX RecyclerView, Compose UI/Material 3 và phiên bản thư viện có hỗ trợ pooling. Adapter trên chỉ minh họa nội dung item; với sản phẩm cần thêm callback click, semantics, accessibility, key ổn định, policy đồng bộ và test tái sử dụng ViewHolder.

### 10.3. Không dùng viewLifecycleOwner cho từng item?

`viewLifecycleOwner` của **Fragment bao toàn bộ RecyclerView**, không phải một lifecycle độc lập cho mỗi hàng. Gắn mọi item vào lifecycle của Fragment View khiến item bị loại khỏi pool vẫn có thể giữ Composition cho tới khi cả màn hình kết thúc. Đó là sự đánh đồng **owner màn hình** với **owner item**.

Nếu pooling container tùy biến không tuân theo contract chuẩn, cần đánh giá API và cách xử lý release của container đó; không suy luận mọi ViewGroup có khả năng reuse đều được Compose tự nhận biết.

## 11. Disposal ảnh hưởng đến `remember`, effects và coroutine như thế nào?

Khi một Composition bị dispose, nhiều thứ xảy ra trong phạm vi Composition:

| Thành phần | Khi Composition bị dispose |
| --- | --- |
| `remember { ... }` | Giá trị nhớ thuộc Composition đó không còn được giữ |
| `DisposableEffect` | Hàm `onDispose` được gọi khi effect rời Composition |
| `LaunchedEffect` | Coroutine của effect bị hủy khi rời Composition |
| `rememberCoroutineScope()` | Scope gắn với Composition bị hủy khi Composition kết thúc |
| `collectAsStateWithLifecycle()` | Collection trong composition này được hủy; UI mới có thể tạo collector mới |
| ViewModel được cấp từ Activity/Fragment/NavBackStackEntry | **Không tự bị clear chỉ vì Composition dispose**; phụ thuộc owner của ViewModel |
| Room / dữ liệu đã commit | **Không bị xóa** vì Composition dispose |
| WorkManager request đã enqueue | **Không bị hủy** chỉ vì Fragment View biến mất |

**Composition disposed ≠ process killed ≠ ViewModel cleared ≠ database deleted.** Phân biệt bốn chuyện này sẽ giúp bạn tránh lưu dữ liệu sai chỗ.

### 11.1. Dùng DisposableEffect để quan sát tạo/hủy

~~~kotlin
import android.util.Log
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect

@Composable
fun TraceableLesson(lessonId: Long) {
    DisposableEffect(lessonId) {
        Log.d("ComposeOwner", "ENTER lessonId=" + lessonId)

        onDispose {
            Log.d("ComposeOwner", "DISPOSE lessonId=" + lessonId)
        }
    }

    Text("Bài học " + lessonId)
}
~~~

Gắn `TraceableLesson(42)` trong `setContent` của Fragment để quan sát Logcat:

~~~text
OPEN  Fragment View -> ENTER lessonId=42
BACK  Fragment View mới -> ENTER lessonId=42
      Fragment View cũ -> DISPOSE lessonId=42
~~~

Thứ tự hai dòng cuối có thể phụ thuộc điều hướng, transition, lịch chạy và log. Điều cần xác minh là **effect của Composition thuộc View cũ được dispose khi View lifecycle kết thúc**, không chỉ lúc Fragment instance bị hủy.

**Cảnh báo:** `DisposableEffect(lessonId)` cũng gọi `onDispose` nếu **lessonId thay đổi** trong cùng Composition, vì key của effect đổi. Vì vậy đừng lấy mỗi dòng `DISPOSE` làm bằng chứng chắc chắn `Fragment.onDestroyView` đã chạy; cần kết hợp log lifecycle hoặc instrumentation test.

### 11.2. Cleanup tài nguyên thực trong effect

Nếu một composable đăng ký listener cho một tài nguyên bên ngoài, cần hủy đăng ký khi effect rời Composition. Ví dụ giả lập hợp đồng listener:

~~~kotlin
interface NoteSelectionSource {
    fun addListener(listener: (Long) -> Unit)
    fun removeListener(listener: (Long) -> Unit)
}

@Composable
fun SelectedNoteListener(
    source: NoteSelectionSource,
    onSelected: (Long) -> Unit
) {
    val latestCallback by rememberUpdatedState(onSelected)

    DisposableEffect(source) {
        val listener: (Long) -> Unit = { id ->
            latestCallback(id)
        }

        source.addListener(listener)

        onDispose {
            source.removeListener(listener)
        }
    }
}
~~~

Cần import `DisposableEffect` và `rememberUpdatedState` từ `androidx.compose.runtime`. Khi `source` thay đổi hoặc Composition kết thúc, listener cũ được gỡ. `rememberUpdatedState` giúp effect dùng callback mới nhất mà không bắt buộc đăng ký lại chỉ vì lambda được tạo mới.

Trong ứng dụng thật, không nên đưa một đối tượng có vòng đời quá dài trỏ tới `Activity` hoặc `ComposeView` vào listener mà không cleanup. Và với luồng dữ liệu ViewModel/Room thông thường, **không cần tự viết listener** nếu đã có `StateFlow` và `collectAsStateWithLifecycle`.

### 11.3. LaunchedEffect không phải WorkManager

~~~kotlin
LaunchedEffect(lessonId) {
    // Chỉ làm việc gắn với Composition hiện tại.
    // Ví dụ animation hoặc yêu cầu nhẹ gắn với màn hình.
}
~~~

`LaunchedEffect` bị hủy khi Composition bị dispose hoặc key đổi. Vì vậy, **không** dùng nó làm cơ chế duy nhất cho công việc đồng bộ tiến độ cần tồn tại sau khi người dùng rời màn hình.

- **`LaunchedEffect`:** công việc gắn với composition hiện tại.
- **`viewModelScope`:** công việc quản lý theo vòng đời ViewModel.
- **`CoroutineWorker` / WorkManager:** công việc nền có thể trì hoãn, có ràng buộc và cần được hệ thống quản lý sau khi UI biến mất.

## 12. State gì nên sống qua lần tạo View mới?

Một màn **Chi tiết bài học** có nhiều mức state:

| Loại state | Ví dụ | Nơi sở hữu phù hợp | Sau Fragment View recreation |
| --- | --- | --- | --- |
| Hiệu ứng thuần UI, không cần giữ | Có ripple đang chạy hay không | Composition/`remember` | Có thể bắt đầu lại |
| State UI nhỏ | Tab hiện tại, chuỗi tìm kiếm | `rememberSaveable`/`SavedStateHandle` theo scope | Có thể được phục hồi khi có saved state hợp lệ |
| State của màn | Bài ID 42, loading/error, filter | ViewModel / StateFlow | Có thể tiếp tục khi owner ViewModel còn; có thể dựng lại khi process chết |
| Tiến độ đã học | `completed=true` | Repository/Room | Còn nếu đã commit thành công |
| Ghi chú đã lưu | Nội dung ghi chú đã ghi Room | Room | Còn khi View bị hủy |
| Yêu cầu đồng bộ | Bài 42 đang chờ mạng | WorkManager + dữ liệu pending bền vững | Tiếp tục theo chính sách scheduler |
| Đối tượng View tạm | `ComposeView`, Fragment binding | Fragment View | **Không được giữ lại** khi onDestroyView |

### 12.1. `remember` không phải nơi giữ tiến độ

Ví dụ:

~~~kotlin
@Composable
fun LocalOnlyCompletion() {
    var completed by remember {
        mutableStateOf(false)
    }

    Button(onClick = { completed = true }) {
        Text(if (completed) "Đã học" else "Chưa học")
    }
}
~~~

Nếu Composition bị dispose rồi tạo mới, `completed` có thể trở về `false`. Đây là hành vi bình thường với state thuần Composition. Không sửa bằng cách cố giữ Composition của Fragment đã mất View.

Giải pháp đúng với tiến độ thật: đưa trạng thái vào ViewModel/Room và truyền thành tham số cho Composable; Composition mới **thu thập lại** trạng thái đúng.

### 12.2. `rememberSaveable` có điều kiện

`rememberSaveable` có thể phục hồi state UI nhỏ thông qua saved-state infrastructure khi có owner phù hợp và state được lưu. Nhưng đừng hứa khôi phục mọi tình huống:

- Phục hồi phụ thuộc cách View hierarchy và SavedStateRegistry được cấu hình.
- `ComposeView` cần ID ổn định khi dựa vào View saved state, đặc biệt khi có nhiều ComposeView.
- Không phải mọi đối tượng lớn hoặc custom đều serialize được.
- Không đồng nghĩa dữ liệu tồn tại sau force-stop, xóa dữ liệu hoặc mọi kiểu process death.

Cần lưu ghi chú quan trọng vào Room theo hợp đồng nghiệp vụ, không “giữ sống” UI bằng một lifecycle owner sai.

## 13. Kiểm thử disposal đúng khi chuyển màn, xoay và tái sử dụng View

### 13.1. Ma trận kiểm thử thủ công

| Ca | Thao tác | Mong đợi |
| --- | --- | --- |
| **F1 – Fragment vào back stack** | Mở bài 42 → điều hướng sang màn khác bằng transaction back stack | Composition cũ dispose khi View lifecycle kết thúc; Fragment instance có thể còn |
| **F2 – Quay lại Fragment** | Back từ màn khác → bài 42 | Composition mới tạo, UI lấy lại state từ ViewModel/Room, không trỏ tới View cũ |
| **F3 – Xoay thiết bị** | Mở màn rồi xoay dọc/ngang nhiều lần | Không crash/leak, state đã lưu đúng |
| **F4 – Home rồi quay lại** | Đưa app xuống nền, trở lại | Không suy luận phải dispose vì Activity tạm Stopped; UI cập nhật đúng |
| **F5 – RecyclerView cuộn** | Cuộn danh sách dài, item rời/đến pool | Không tạo mới Composition vô cớ ở mỗi detach khi pooling support phù hợp |
| **F6 – RecyclerView tái sử dụng item** | Cập nhật/reorder list và cuộn lại | Item hiện dữ liệu đúng ID, không giữ state của item cũ |
| **F7 – Thay Fragment nhiều lần** | Mở và đóng màn 20 lượt | Số composition còn hoạt động không tăng không giới hạn; không giữ View cũ |
| **F8 – Lưu progress offline** | Đánh dấu bài đã học rồi rời màn khi mất mạng | Room vẫn có progress, WorkManager chờ mạng |
| **F9 – Process được khôi phục** | Hệ thống kết thúc process sau khi Room commit, app được khôi phục | Data Room tồn tại, UI tái dựng theo ID; không phụ thuộc Composition cũ |
| **F10 – Dialog/overlay** | Mở/đóng UI phụ chứa ComposeView | Dispose đúng owner của View/dialog thật; không gắn nhầm Fragment instance nếu không có View lifecycle |

### 13.2. Log lifecycle Fragment và composition cùng lúc

Trong Fragment:

~~~kotlin
override fun onDestroyView() {
    Log.d("ComposeOwner", "Fragment onDestroyView")
    super.onDestroyView()
}
~~~

Trong content:

~~~kotlin
DisposableEffect(Unit) {
    Log.d("ComposeOwner", "Composition ENTER")

    onDispose {
        Log.d("ComposeOwner", "Composition DISPOSE")
    }
}
~~~

**Đọc Logcat đúng cách:** các log giúp suy luận quan hệ thời điểm, nhưng không chứng minh không có memory leak. Có thể kết hợp Android Studio Memory Profiler hoặc LeakCanary trong môi trường kiểm thử để xem View/Activity cũ còn bị giữ bất thường không.

Không cố tạo số lượng Composition tồn tại bằng cách đếm thủ công mọi lần recomposition: **recomposition không đồng nghĩa tạo Composition mới**. `DisposableEffect(Unit)` thường không dispose chỉ vì state thay đổi và UI recomposition.

### 13.3. Kiểm thử tự động cho DisposableEffect

Đây là **Compose UI test** kiểm tra nguyên tắc effect được cleanup khi rời Composition. Nó **không thay thế** test Fragment view lifecycle tích hợp.

~~~kotlin
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.atomic.AtomicInteger

class CompositionDisposalTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun effectIsDisposedWhenContentLeavesComposition() {
        var showContent by mutableStateOf(true)
        val disposals = AtomicInteger(0)

        rule.setContent {
            if (showContent) {
                DisposableEffect(Unit) {
                    onDispose {
                        disposals.incrementAndGet()
                    }
                }
            }
        }

        rule.runOnIdle {
            showContent = false
        }
        rule.waitForIdle()

        assertEquals(1, disposals.get())
    }
}
~~~

Đây là test trên runtime Compose. Để kiểm tra **chính chiến lược ViewCompositionStrategy** trong app, cần test instrumented với Fragment/Activity thực, đặc biệt ca **Fragment tồn tại nhưng View bị hủy**.

### 13.4. Test tích hợp với FragmentManager

Một quy trình instrumentation đáng tin:

1. Mở `LessonDetailFragment` trong một Activity test.
2. Xác nhận Logcat/counter của `DisposableEffect` đã ghi **ENTER**.
3. Thực hiện `FragmentTransaction.replace(...).addToBackStack(...).commit()`, chờ FragmentManager và UI ổn định; đảm bảo Fragment A vào back stack với View lifecycle bị hủy.
4. Kiểm tra `onDestroyView` của A đã diễn ra và có đúng một lần **DISPOSE** cho Composition của View cũ.
5. Quay lại back stack, kiểm tra `onCreateView` tạo cây mới và Composition có **ENTER** mới.
6. Kiểm tra ViewModel/Room vẫn hiển thị tiến độ bài 42 đúng; không tự động tạo công việc sync trùng khi chỉ mở lại View.
7. Lặp nhiều lượt và đo tham chiếu View/Activity cũ bằng memory tool nếu muốn kiểm tra leak.

Một test đơn thuần gọi `FragmentScenario.moveToState(...)` chỉ phù hợp khi bạn biết chắc trạng thái cụ thể trong phiên bản Fragment đang dùng làm View lifecycle `DESTROYED`. Đừng suy luận từ tên trạng thái Fragment rằng View đã bị hủy; kiểm tra callback và viewLifecycleOwner thực tế.

### 13.5. Test riêng cho pooling

Trong màn RecyclerView:

- Gắn dấu log hoặc counter ở `DisposableEffect` của mỗi holder.
- Cuộn để holder bị detach nhưng vẫn nằm trong pool; với Default phù hợp, không kỳ vọng mọi detach đều dispose.
- Thu nhỏ pool hoặc cho container detach/release, quan sát disposal theo quy tắc container.
- Cập nhật dữ liệu item, kiểm tra ID và nội dung sau khi holder được tái sử dụng.
- Không dùng test “số lần dispose luôn bằng số lần scroll” vì nó trái bản chất pooling.

## 14. Những lỗi phổ biến và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Fragment vào back stack, View cũ còn bị giữ | Gắn `DisposeOnLifecycleDestroyed(fragment.lifecycle)` thay vì View lifecycle | Dùng `DisposeOnViewTreeLifecycleDestroyed` hoặc `viewLifecycleOwner` |
| Màn quay lại nhưng trạng thái bài mất | Giữ dữ liệu nghiệp vụ trong `remember` | Dùng ViewModel/Room; state nhỏ dùng saved state phù hợp |
| Composition bị dispose khi item chỉ rời viewport | Ép `DisposeOnDetachedFromWindow` cho item RecyclerView | Dùng Default trong pooling container tương thích |
| RecyclerView item hiển thị nhầm bài sau recycle | State UI bị gắn vào ViewHolder thay vì ID item | Truyền immutable model, `key(item.id)`, hoist state theo ID |
| Fragment dùng View Binding và vẫn leak | `_binding` không được xóa trong `onDestroyView` | `_binding = null` và lifecycle đúng cho Composition |
| `ComposeView` không hiển thị | Root chưa được attach hoặc `setContent`/host chưa đúng | Kiểm tra inflate/attach và ViewTreeLifecycleOwner |
| Lỗi “no ViewTreeLifecycleOwner” | ComposeView nằm trong container thiếu lifecycle owner | Cung cấp owner hợp lệ hoặc dùng cấu trúc host tương thích |
| `DisposeOnLifecycleDestroyed` không chạy như mong đợi | Truyền sai lifecycle hoặc lifecycle chưa tới DESTROYED | Xác định owner 1:1 với View thực |
| Snackbar/animation chạy hai lần sau Back | Side effect gắn sai key/owner, điều hướng lặp | Điều phối event trong VM, kiểm tra LaunchedEffect và back stack |
| WorkManager dừng khi đóng Fragment | Tác vụ được chạy bằng scope của Composition thay vì work đã enqueue | Enqueue Worker đúng từ data layer |
| Listener nhận callback sau khi màn đóng | Quên gỡ listener hoặc effect giữ reference cũ | Dùng `DisposableEffect` cleanup, không giữ View trong singleton |
| Test chỉ kiểm tra recomposition | Chưa kiểm tra View lifecycle và disposal | Thêm instrumentation replace/backstack + log effect |
| Dialog custom leak dù dùng Fragment strategy | Dialog không có owner tương ứng với giả định | Kiểm tra lifecycle thực của dialog/content view |
| Đặt strategy sau `setContent` rồi thay đổi nhiều lần | Lifetime composition không được thiết kế nhất quán | Chọn strategy một lần, trước khi setContent |

### Quy trình điều tra nhanh

1. Ghi **owner của View tree**, không chỉ tên màn hình.
2. Ghi **strategy hiện tại** và lifecycle nó đang theo.
3. Xác minh sự kiện gây vấn đề là **detach, onDestroyView hay onDestroy**.
4. Dùng `DisposableEffect(Unit)` ghi ENTER/DISPOSE và log Fragment callbacks.
5. Kiểm tra có lưu **dữ liệu nghiệp vụ** vào `remember` không.
6. Nếu có RecyclerView, kiểm tra pooling support và có bị ép strategy sai không.
7. Kiểm tra subscriptions, listeners, View Binding và references tới Activity.
8. Test cùng luồng navigation sau khi thay đổi strategy.
9. Đo memory/scroll nếu vấn đề là hiệu năng hoặc leak; đừng kết luận chỉ từ một log.

## 15. Kiến trúc ứng dụng không phụ thuộc vào sự sống của Composition

Trong một ứng dụng học tập offline-first, sau khi người dùng đánh dấu hoàn thành bài, luồng dữ liệu nên là:

~~~mermaid
flowchart TD
    A["Compose Button: Hoàn thành"] --> B["ViewModel nhận sự kiện"]
    B --> C["Repository cập nhật tiến độ"]
    C --> D["Room COMMIT"]
    D --> E["Room DAO Flow"]
    E --> F["ViewModel StateFlow"]
    F --> G["Compose hiển thị Đã học"]
    D --> H["Pending sync/outbox bền vững"]
    H --> I["WorkManager chờ mạng"]
    I --> J["Server ACK"]
    J --> K["Room cập nhật sync status"]
    K --> E
    L["Fragment View DESTROYED"] --> M["Composition DISPOSE"]
    M -.-> N["Không xóa Room và<br/>không hủy work đã enqueue"]
~~~

Điều này trả lời một câu hỏi thường gặp: **“Nếu Composition bị hủy khi người dùng rời màn hình, có mất tiến độ không?”**

**Không, nếu tiến độ đã được ghi bền vững đúng cách.** Dữ liệu đã commit trong Room và công việc WorkManager đã enqueue không sống nhờ Composition của Fragment. Ngược lại, một biến `remember { mutableStateOf(false) }` chưa từng được lưu sẽ mất cùng Composition.

### StateFlow và thu thập theo lifecycle

Khi một Fragment tạo ComposeView mới, composable đọc dữ liệu từ ViewModel/StateFlow:

~~~kotlin
composeView.setContent {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    LessonDetailContent(
        title = state.title,
        completed = state.completed,
        onComplete = viewModel::completeLesson
    )
}
~~~

Đây là đường **quan sát**. Đừng gọi lại repository network trong thân composable để “khôi phục trạng thái” mỗi khi Composition mới xuất hiện. ViewModel/repository phải điều phối việc tải và cache; `collectAsStateWithLifecycle` đọc state theo lifecycle, không tự đảm bảo rằng mọi thao tác network chỉ thực hiện một lần.

### Phân biệt lifecycle các coroutine

| Coroutine/scope | Gắn với | Có bị hủy khi Fragment View Composition bị dispose? |
| --- | --- | --- |
| `LaunchedEffect` | Composition hiện tại | **Có** |
| `rememberCoroutineScope()` | Composition hiện tại | **Có** |
| `viewLifecycleOwner.lifecycleScope` | View lifecycle của Fragment | Hủy khi View lifecycle DESTROYED |
| `fragment.lifecycleScope` | Fragment instance lifecycle | Không nhất thiết khi chỉ View bị hủy |
| `viewModelScope` | ViewModel | Không nhất thiết; chỉ khi ViewModel được clear |
| `CoroutineWorker` | WorkManager work | Không phụ thuộc Composition; vẫn chịu ràng buộc/cancellation riêng |

**Không dùng scope “sống lâu hơn” để cố giữ UI.** Dùng scope đúng owner, còn công việc lâu dài chuyển sang data layer/WorkManager.

## 16. Bài thực hành: chọn chiến lược cho ba chủ sở hữu

### Đề bài — một ứng dụng, ba vùng UI

Ứng dụng học tập đang chuyển dần từ XML sang Compose, có:

**Vùng A – Fragment Chi tiết bài học**

- `LessonDetailFragment` dùng XML chứa một `ComposeView`.
- Người học có thể mở bài 42, rồi chuyển sang màn Ghi chú và để Fragment bài 42 trong back stack.
- Lúc chuyển màn, **View của Fragment bài 42 bị hủy**, nhưng **Fragment instance có thể còn tồn tại**.
- Tiến độ bài 42 đã được lưu trong Room.

**Vùng B – Danh sách bài học RecyclerView**

- `LessonListFragment` có `RecyclerView`.
- Mỗi ViewHolder chứa một `ComposeView` để hiển thị tên và trạng thái bài học.
- Khi cuộn, một item có thể rời viewport nhưng ViewHolder còn nằm trong pool.
- ViewHolder có thể được dùng lại cho **bài khác với ID khác**.

**Vùng C – Màn tổng quan Activity**

- Một Activity có một `ComposeView` làm nội dung chính.
- View không nằm trong Fragment hoặc RecyclerView.
- Nếu View detach khỏi window vì màn hình kết thúc, nó không được chủ sở hữu giữ lại để tái sử dụng.

**Hãy trả lời:**

1. Với A, nên chọn `ViewCompositionStrategy` nào? Chỉ ra owner được theo dõi.
2. Vì sao `DisposeOnLifecycleDestroyed(fragment.lifecycle)` là lựa chọn có nguy cơ sai cho A?
3. Có thể dùng `DisposeOnLifecycleDestroyed(viewLifecycleOwner)` cho A không? Cần lấy owner tại thời điểm nào?
4. Khi Back quay lại A, Composition cũ hay mới được dùng? Tiến độ Room có mất không?
5. Với B, strategy nào phù hợp? Vì sao không chọn `DisposeOnDetachedFromWindow` cho mọi row?
6. Nếu holder hiển thị ID 101 rồi tái sử dụng cho ID 205, làm sao tránh item 205 giữ state UI của item 101?
7. Với C, Default có hợp lý không? Khi nào cần một lifecycle strategy explicit hơn?
8. Xác định tác động khi dispose lên `DisposableEffect`, `LaunchedEffect`, `ViewModel`, `Room` và `WorkManager`.
9. Nêu ít nhất **ba phép kiểm thử** chứng minh lựa chọn strategy là đúng.
10. Nếu A cũng dùng View Binding, khi nào phải đặt `_binding = null`? Điều này thay thế strategy của Composition không?

**Đầu ra mong đợi:** bảng “vùng UI → owner → strategy → sự kiện dispose”, một sơ đồ lifecycle đơn giản và giải thích ngắn về nhánh rủi ro mất state/leak.

### Tự đối chiếu

| Vùng | Owner | Strategy thích hợp | Sự kiện dispose |
| --- | --- | --- | --- |
| **A – Fragment XML** | **Fragment View lifecycle** | **`DisposeOnViewTreeLifecycleDestroyed`**; hoặc `DisposeOnLifecycleDestroyed(viewLifecycleOwner)` nếu owner đã có | View lifecycle đạt `DESTROYED` |
| **B – RecyclerView item** | Pooling container/ViewHolder | **`Default`** hiện dùng `DisposeOnDetachedFromWindowOrReleasedFromPool` | Theo điều kiện detach/pool release của container |
| **C – Activity View thuần** | View/window | **`Default`** thường phù hợp | Detach khi không thuộc pooling container |

**A.** Fragment instance có thể tồn tại trên back stack sau khi View bị hủy, nên dùng `fragment.lifecycle` có thể giữ Composition vượt quá View. Khi quay lại, Composition mới được tạo cho cây View mới. Tiến độ **đã commit Room** vẫn còn và ViewModel/repository có thể cung cấp lại qua Flow. `DisposeOnLifecycleDestroyed(viewLifecycleOwner)` cũng hợp lý nếu lấy owner khi View đã tồn tại, ví dụ `onViewCreated`.

**B.** RecyclerView có cơ chế pooling; Default tích hợp hành vi release phù hợp. Ép dispose mọi detach làm Composition có thể bị tạo lại thường xuyên khi cuộn. Dữ liệu row truyền vào Compose phải cập nhật theo ID; với state gắn item cần dùng key ổn định hoặc hoist lên ViewModel/repository.

**C.** Default hợp lý cho View không thuộc pool và không có yêu cầu lifetime đặc thù. Nếu View thuộc một chủ sở hữu có Lifecycle 1:1 rõ ràng, có thể dùng `DisposeOnLifecycleDestroyed(owner)`; không được chọn ngẫu nhiên lifecycle sống lâu hơn View.

**D.** Khi Composition dispose, `DisposableEffect.onDispose` chạy, `LaunchedEffect` và `rememberCoroutineScope` bị hủy. ViewModel, Room và WorkManager không bị clear/xóa chỉ vì Composition biến mất. Với Fragment View Binding, phải đặt `_binding = null` ở `onDestroyView` **và** bảo đảm Composition dispose theo View lifecycle; đó là hai trách nhiệm khác nhau.

**E. Ba kiểm thử tiêu biểu:**

1. Replace Fragment A bằng Fragment khác và đưa A vào back stack; kiểm tra View A bị hủy, effect Composition A được dispose, Fragment instance có thể còn.
2. Quay lại A; kiểm tra Composition mới hiển thị đúng bài 42 từ ViewModel/Room, không crash hoặc leak.
3. Cuộn RecyclerView và tái sử dụng holder; kiểm tra state đi theo **ID bài**, không đi theo object holder cũ; quan sát dispose theo pooling behavior.
4. (Thêm) Xoay Activity, đổi ngôn ngữ, Home → quay lại; kiểm tra state bền vững và số listeners không tăng bất thường.

Sơ đồ ngắn:

~~~mermaid
flowchart LR
    A["Fragment View A1"] --> B["Composition A1"]
    C["Back stack: View A1 destroyed"] --> D["Dispose Composition A1"]
    C --> E["Fragment instance có thể còn"]
    E --> F["View A2 được tạo lại"]
    F --> G["Composition A2"]
    H["ViewModel / Room"] --> G
~~~

## 17. Tổng kết và tài liệu tham khảo

**Công thức ghi nhớ:**

~~~text
Bắt đầu từ owner của View tree:

Fragment View
    -> DisposeOnViewTreeLifecycleDestroyed
       hoặc DisposeOnLifecycleDestroyed(viewLifecycleOwner)

RecyclerView / pooling item
    -> Default = DisposeOnDetachedFromWindowOrReleasedFromPool
       (theo behavior Compose UI hiện hành)

ComposeView thông thường thuộc Activity/View
    -> Default, trừ khi có owner/lifetime riêng cần kiểm soát

Composition bị dispose
    -> remember/effects/coroutines theo Composition kết thúc
    -> KHÔNG xóa ViewModel, Room data hay WorkManager work
~~~

**Những điều cần làm khi migrate:**

1. Xác định màn nào còn dùng Fragment Views/XML và View tree của nó được tạo/hủy khi nào.
2. Chọn strategy theo **View owner**, không theo tên Kotlin class.
3. Đặt `setViewCompositionStrategy(...)` **trước `setContent { ... }`**.
4. Với Fragment, test **back stack khiến View bị hủy khi Fragment instance còn**.
5. Với RecyclerView, giữ pooling behavior; đừng tự dispose mọi detach khi chưa có lý do.
6. Giữ state quan trọng ở ViewModel/Room, lưu UI state nhỏ theo saved state phù hợp.
7. Dùng `DisposableEffect` và test instrumentation để quan sát, không suy luận chỉ từ việc UI vẫn vẽ đúng.
8. Kiểm tra listener cleanup, Fragment binding, leak và work offline ở môi trường thật.

**Tài liệu Android Developers chính thức:**

1. [Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views) — cách nhúng ComposeView và bảng chọn ViewCompositionStrategy trong Activity/Fragment/RecyclerView.
2. [ViewCompositionStrategy API reference](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/ViewCompositionStrategy) — Default và các strategy.
3. [DisposeOnDetachedFromWindowOrReleasedFromPool API](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/ViewCompositionStrategy.DisposeOnDetachedFromWindowOrReleasedFromPool) — pooled Views và điều kiện giải phóng.
4. [DisposeOnLifecycleDestroyed API](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/ViewCompositionStrategy.DisposeOnLifecycleDestroyed) — explicit LifecycleOwner.
5. [DisposeOnViewTreeLifecycleDestroyed API](https://developer.android.com/reference/kotlin/androidx/compose/ui/platform/ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed) — lifecycle owner lấy từ View tree.
6. [Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle) — tách Fragment lifecycle và Fragment View lifecycle.
7. [Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects) — `DisposableEffect`, `LaunchedEffect` và cleanup.
8. [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — saved state, ViewModel và process death.
9. [Using Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose) — nhúng View cũ vào Compose để phân biệt hai chiều migration.
10. [Kotlin Flow in Android](https://developer.android.com/kotlin/flow) — quan sát nguồn dữ liệu qua ViewModel và Flow.
11. [Room persistence](https://developer.android.com/training/data-storage/room) và [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — dữ liệu bền vững và đồng bộ nền.

*Ghi chú triển khai:* Các code block là ví dụ sư phạm để phân biệt owner/lifetime; khi ghép vào ứng dụng thật cần đồng bộ dependency Compose UI/Material 3, Fragment, Lifecycle Compose, RecyclerView, Room/WorkManager và theme. Một số ví dụ dùng ViewModel in-memory để cô lập vấn đề disposal, không thay thế thao tác lưu Room; các ví dụ Fragment/ViewHolder là các lựa chọn triển khai độc lập chứ không phải toàn bộ một dự án. Phạm vi bước này là soạn Markdown, **chưa thực hiện vòng Content QA chuyên môn** của quy trình.
