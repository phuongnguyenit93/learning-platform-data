# Dùng View Binding thay cho tìm View rải rác

## 1. Vấn đề: nhiều lệnh tìm View làm mã giao diện khó kiểm soát

Trong một ứng dụng học Android viết bằng **Kotlin và Jetpack Compose**, bạn có thể gặp các màn hình cũ được xây dựng bằng **Android Views và XML**: form ghi chú, màn đăng nhập, danh sách bài học dùng `RecyclerView`, hoặc một Fragment chưa được chuyển sang Compose.

Một Activity xử lý nút **Lưu ghi chú** có thể đang chứa code:

~~~kotlin
class OldNoteEditorActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_note_editor)

        val title = findViewById<EditText>(R.id.titleInput)
        val body = findViewById<EditText>(R.id.bodyInput)
        val save = findViewById<Button>(R.id.saveButton)

        save.setOnClickListener {
            val currentTitle =
                findViewById<EditText>(R.id.titleInput).text.toString()
            val currentBody =
                findViewById<EditText>(R.id.bodyInput).text.toString()

            // Chưa có thao tác lưu thật; chỉ minh họa việc đọc View.
        }
    }
}
~~~

Ở một màn hình nhỏ, việc tìm View từng lần có vẻ đơn giản. Khi màn hình lớn lên, các câu lệnh `findViewById` lại xuất hiện trong nhiều callback, observer, lớp helper và cả adapter. Người bảo trì phải nhớ View nào thuộc layout nào; ID có thể bị đổi khi cập nhật XML; tên biến và vị trí tìm View phân tán.

**View Binding** giúp tạo một **lớp truy cập View có kiểu rõ ràng từ tệp XML layout**. Thay vì liên tục viết `findViewById<EditText>(R.id.titleInput)`, bạn có thể dùng `binding.titleInput`. Một lớp binding gom các View có ID thuộc cùng layout, làm code dễ đọc và giúp compiler phát hiện nhiều lỗi tham chiếu.

Bài học thuộc chương **Views và XML** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun hướng tới Kotlin/Jetpack Compose, ViewModel và luồng dữ liệu, Room để lưu dữ liệu, WorkManager để đồng bộ offline, kiểm thử thiết bị, đo hiệu năng và phát hành qua Google Play. View Binding đặc biệt hữu ích khi **duy trì Views/XML hiện có** hoặc **chuyển dần sang Compose**.

**Sau bài này**, bạn có thể:

1. Giải thích View Binding giải quyết vấn đề gì và giới hạn của nó.
2. Bật View Binding bằng Gradle Kotlin DSL và hiểu quy tắc sinh tên lớp/field.
3. Thay `findViewById` bằng binding trong **Activity**.
4. Quản lý binding trong **Fragment** theo **vòng đời View**, tránh giữ tham chiếu sau `onDestroyView`.
5. Dùng binding trong **`RecyclerView.ViewHolder`** và phân biệt nó với `ListAdapter`/`DiffUtil`.
6. Kết nối Views/XML với **ViewModel, StateFlow và Room**, không nhầm binding với state holder hoặc persistence.
7. Làm việc an toàn với `include`, biến thể layout, Compose interoperability và một số lỗi phổ biến.
8. Kiểm thử bằng unit test, Espresso và công cụ trên thiết bị, đồng thời xác định phạm vi nên chuyển đổi.

## 2. View Binding là gì và không phải là gì?

Khi tính năng **View Binding** được bật cho một Android module, hệ thống build tạo một **binding class** cho các layout XML phù hợp. Lớp đó cung cấp:

- Một thuộc tính `root` đại diện cho root View của layout.
- Các thuộc tính tương ứng những View có `android:id`, với kiểu View phù hợp.
- Các phương thức thường dùng như `inflate(...)` để tạo layout và `bind(view)` để gắn binding với một View tree đã được inflate.

Ví dụ:

~~~text
res/layout/activity_note_editor.xml
                   |
                   | Android Gradle Plugin / View Binding generator
                   v
ActivityNoteEditorBinding
    .root
    .titleInput
    .bodyInput
    .saveButton
    .savingProgress
    .feedbackText
~~~

View Binding **không phải** một thư viện thay thế mọi thành phần của giao diện:

| Công cụ | Trách nhiệm | Không làm thay |
| --- | --- | --- |
| **View Binding** | Truy cập View đã khai báo trong một XML layout bằng API có kiểu | Không tự quản lý state, validation, lifecycle hoặc truy vấn DB |
| **Data Binding** | Ngoài truy cập View, hỗ trợ binding expressions và cơ chế cập nhật dựa trên dữ liệu trong XML | Không bắt buộc phải dùng khi chỉ muốn thay `findViewById` |
| **Jetpack Compose** | Mô tả UI theo state qua composable, không cần XML cho màn Compose thuần | Không cần View Binding cho một cây composable thuần |
| **ViewModel / StateFlow** | Quản lý state và luồng sự kiện ở cấp màn hình | Không tham chiếu trực tiếp tới View, Activity hoặc binding |
| **Room / Repository** | Lưu và truy vấn dữ liệu bền vững | Không cần biết layout XML hoặc tên Button |
| **WorkManager** | Điều phối công việc nền cần tồn tại ngoài màn hình | Không được điều khiển từ binding khi UI đã bị hủy |

Với một app có nhiều màn Compose và vài Fragment XML, bạn có thể dùng **cả Compose và View Binding** trong cùng một module. Không cần chuyển toàn bộ app sang một công nghệ chỉ để sửa cách tham chiếu View.

### So sánh ngắn với `findViewById`

~~~kotlin
// Cách cũ: người viết code phải chỉ định ID và kiểu.
val button: Button = findViewById(R.id.saveButton)

// View Binding: kiểu được tạo dựa trên XML của layout.
val button: Button = binding.saveButton
~~~

Ở cách cũ, bạn có thể vô tình dùng một ID thuộc layout khác, hoặc yêu cầu kiểu không tương thích; một số lỗi chỉ xuất hiện khi chạy. Ở cách mới, nếu đổi ID `saveButton` thành `submitButton` trong layout, code `binding.saveButton` thường sẽ gây **lỗi biên dịch**, buộc bạn cập nhật chỗ dùng.

**Giới hạn quan trọng:** View Binding không chứng minh mọi chương trình sẽ an toàn lúc runtime. `bind(view)` với cây View sai, thay đổi layout ở các cấu hình không nhất quán hoặc giữ binding quá vòng đời View vẫn có thể gây crash/leak.

## 3. Bật View Binding trong Gradle Kotlin DSL

Trong **module Android** chứa layout Views/XML, bật tính năng:

~~~kotlin
// app/build.gradle.kts — trích đoạn cấu hình của Android module.
android {
    buildFeatures {
        viewBinding = true
    }
}
~~~

Sau khi đồng bộ project và build bằng Android Gradle Plugin, lớp binding được sinh từ các layout phù hợp. Bạn **không phải** tự viết `ActivityNoteEditorBinding.kt`, và tính năng này **không cần bật Data Binding** hay thêm một annotation processor chỉ để truy cập View.

Với project nhiều module, bật `viewBinding` ở **module sở hữu các layout XML cần binding**. Bật trong module `app` không mặc nhiên sinh binding cho layout nằm trong một thư viện Android khác.

### Khi đã bật mà không tìm thấy lớp binding

Kiểm tra lần lượt:

1. Tệp XML có thực sự nằm trong `src/main/res/layout/` hoặc source set layout tương ứng?
2. Tệp có parse/build hợp lệ không?
3. Đã **Gradle Sync / build** để generator chạy chưa?
4. Đã import lớp binding theo đúng **namespace của module** chưa?
5. Tệp layout có đặt `tools:viewBindingIgnore="true"` ở root để cố ý bỏ qua sinh binding không?
6. Tên layout và tên class kỳ vọng có theo quy tắc chuyển đổi chính xác không?
7. Có đang nhầm giữa module chứa XML và module đang viết mã không?

Thông thường lớp được import từ package:

~~~kotlin
import com.example.learning.databinding.ActivityNoteEditorBinding
~~~

`com.example.learning` chỉ là **namespace minh họa**. Package lớp binding dựa trên cấu hình namespace của module, không nhất thiết là `applicationId` sau khi thêm suffix debug.

### Quy tắc đặt tên

| Tệp XML trong `res/layout` | Tên lớp binding |
| --- | --- |
| `activity_note_editor.xml` | `ActivityNoteEditorBinding` |
| `fragment_lesson_status.xml` | `FragmentLessonStatusBinding` |
| `item_lesson.xml` | `ItemLessonBinding` |
| `view_note_preview.xml` | `ViewNotePreviewBinding` |

ID trong XML thường được truy cập bằng tên camelCase:

~~~xml
<EditText
    android:id="@+id/titleInput"
    ... />
~~~

~~~kotlin
binding.titleInput
~~~

Nếu XML dùng ID `@+id/save_note_button`, field thông thường là `binding.saveNoteButton`. Hãy kiểm tra lớp sinh ra hoặc IDE completion khi tên không đúng kỳ vọng.

**Quy tắc tốt:** đặt tên layout và ID mang nghĩa nghiệp vụ, thống nhất snake_case cho file và một kiểu đặt tên ID trong module; không cần thêm ID cho mọi View trang trí nếu code không tham chiếu nó.

## 4. Thực hành 1: layout XML cho form ghi chú

Xây dựng một layout tối giản để người dùng nhập tiêu đề, nội dung và nhấn **Lưu**. Tệp:

~~~text
app/src/main/res/layout/activity_note_editor.xml
~~~

Nội dung XML:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<ScrollView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical"
        android:padding="16dp">

        <EditText
            android:id="@+id/titleInput"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/note_title_hint"
            android:inputType="textCapSentences"
            android:maxLines="2" />

        <EditText
            android:id="@+id/bodyInput"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/note_body_hint"
            android:inputType="textCapSentences|textMultiLine"
            android:minLines="5" />

        <Button
            android:id="@+id/saveButton"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/save_note" />

        <ProgressBar
            android:id="@+id/savingProgress"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:visibility="gone" />

        <TextView
            android:id="@+id/feedbackText"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:paddingTop="12dp" />
    </LinearLayout>
</ScrollView>
~~~

Chuỗi tương ứng trong `res/values/strings.xml`:

~~~xml
<resources>
    <string name="note_title_hint">Tiêu đề ghi chú</string>
    <string name="note_body_hint">Nội dung ghi chú</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="title_required">Hãy nhập tiêu đề.</string>
    <string name="ready_to_save">Dữ liệu hợp lệ, sẵn sàng lưu.</string>
    <string name="saving_note">Đang lưu trên thiết bị…</string>
    <string name="saved_locally">Đã lưu trên thiết bị.</string>
    <string name="save_failed">Chưa lưu được ghi chú. Hãy thử lại.</string>
    <string name="lesson_status_idle">Sẵn sàng tải bài học.</string>
    <string name="lesson_status_loading">Đang tải bài học…</string>
    <string name="lesson_status_success">Đã tải bài học.</string>
    <string name="lesson_status_error">Không tải được bài học.</string>
    <string name="retry">Thử lại</string>
    <string name="lesson_done">Đã hoàn thành</string>
    <string name="lesson_not_done">Chưa hoàn thành</string>
</resources>
~~~

Các chuỗi trên phục vụ những ví dụ ở các mục sau. Với ứng dụng đa ngôn ngữ, hãy đặt bản dịch trong `res/values-vi`, `res/values-en` hoặc các qualifier phù hợp; **View Binding không tự dịch text**, Android resources đảm nhiệm việc đó.

Lớp được sinh từ layout này:

~~~text
ActivityNoteEditorBinding
    root: ScrollView
    titleInput: EditText
    bodyInput: EditText
    saveButton: Button
    savingProgress: ProgressBar
    feedbackText: TextView
~~~

Nếu bạn đổi ID `feedbackText` thành `statusLabel`, field `binding.feedbackText` không còn theo layout mới. Lỗi tham chiếu sẽ dễ được IDE và compiler phát hiện hơn so với việc tìm ID qua nhiều callback.

## 5. Thực hành 2: thay `findViewById` trong Activity

Một Activity dùng View Binding:

~~~kotlin
package com.example.learning

import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import com.example.learning.databinding.ActivityNoteEditorBinding

class NoteEditorActivity : AppCompatActivity() {

    private lateinit var binding: ActivityNoteEditorBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        binding = ActivityNoteEditorBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.saveButton.setOnClickListener {
            val title = binding.titleInput.text.toString().trim()
            val body = binding.bodyInput.text.toString()

            if (title.isBlank()) {
                binding.titleInput.error =
                    getString(R.string.title_required)
                return@setOnClickListener
            }

            // Bước đầu chỉ kiểm tra đầu vào để học View Binding.
            // Khi tích hợp thật, chuyển title/body tới ViewModel.
            binding.feedbackText.text =
                getString(R.string.ready_to_save)
        }
    }
}
~~~

### Ba dòng quyết định

~~~kotlin
binding = ActivityNoteEditorBinding.inflate(layoutInflater)
setContentView(binding.root)
binding.saveButton.setOnClickListener { /* ... */ }
~~~

- `inflate(layoutInflater)` **tạo cây View** và đối tượng binding tương ứng.
- `setContentView(binding.root)` gắn root View đó thành nội dung Activity. Chỉ inflate mà không setContentView thì màn hình không tự được hiển thị.
- `binding.saveButton` truy cập đúng Button thuộc layout; các View khác được truy cập thống nhất qua binding.

**Không tiếp tục gọi** `setContentView(R.layout.activity_note_editor)` sau khi đã inflate binding. Nếu inflate một cây View rồi lại setContentView bằng layout resource, bạn có thể vô tình tạo **hai cây View khác nhau** và tương tác với cây không được hiển thị.

### Khai báo `lateinit` có phù hợp?

Với Activity, `private lateinit var binding` được dùng phổ biến vì Activity có một View root cho vòng đời thông thường từ `onCreate`. Tuy nhiên, chỉ được truy cập binding **sau khi** đã inflate trong `onCreate` và không chuyển binding vào một singleton, static field hoặc object sống lâu hơn Activity.

Khi Activity bị hủy do rotate hoặc configuration change, instance Activity cũ cùng binding của nó cần được thu gom. Vấn đề không nằm ở việc khai báo `lateinit`, mà ở chỗ một đối tượng bên ngoài **vẫn giữ tham chiếu** tới Activity/binding sau khi Activity hết vòng đời.

### Cần phân biệt validation và lưu thật

Ví dụ vừa rồi **chỉ kiểm tra tiêu đề**; nó **không ghi Room** và tuyệt đối không nên hiện nhãn “Đã lưu trên thiết bị”. Trong ứng dụng thực, hãy để ViewModel gọi repository/DAO và chỉ hiện thông báo lưu khi có kết quả từ transaction Room. Phần tích hợp đó được triển khai ở mục 9.

## 6. Một số lỗi trước và sau chuyển đổi

| Mã cũ hoặc tình huống | Lỗi dễ xảy ra | Mẫu với binding |
| --- | --- | --- |
| `findViewById<Button>(R.id.titleInput)` | Kiểu Button không đúng với EditText trong XML; có thể lỗi lúc runtime | `binding.titleInput` có kiểu từ XML |
| Gọi `findViewById` trước `setContentView` | View tree chưa tồn tại | Inflate binding rồi `setContentView(binding.root)` |
| Tìm ID từ layout khác | Trả null hoặc fail khi dùng | Class binding gắn với layout cụ thể |
| Gọi `findViewById` trong mọi lần click | Logic truy cập View bị phân tán | Tập trung qua `binding.saveButton`, `binding.titleInput` |
| Đổi ID trong XML nhưng không sửa Kotlin | Lỗi ở runtime hoặc khi truy cập không có kiểm tra kiểu | Field bị đổi khiến code cũ dễ fail lúc compile |
| Tạo binding rồi quên set root | UI trống hoặc còn layout khác | `setContentView(binding.root)` |
| Tạo nhiều binding cho cùng một màn rồi cập nhật sai cây | Dữ liệu vào View không hiển thị | Mỗi View tree có binding tương ứng, dùng một nguồn rõ ràng |
| Giữ Fragment binding sau `onDestroyView` | Rò rỉ View và references tới Activity | `_binding = null` trong `onDestroyView` |
| Cập nhật View từ worker nền | Sai luồng hoặc View đã bị hủy | Worker cập nhật Room; UI collect state theo lifecycle |

**View Binding không cấm tuyệt đối `findViewById`.** Với View tạo động, một thư viện trả sẵn root View hoặc những trường hợp đặc thù, phép tìm thủ công vẫn có chỗ dùng. Mục tiêu là **giảm các lookup lặp và rải rác của các View đã khai báo cố định trong XML**, không phải tạo quy định cấm một API của Android.

## 7. Fragment: phải phân biệt vòng đời Fragment và vòng đời View

Đây là phần quan trọng nhất khi chuyển màn Views/XML theo Fragment.

Một Fragment có thể **còn tồn tại khi View của nó đã bị hủy**, ví dụ sau khi chuyển màn và back stack giữ Fragment. Vì vậy binding giữ tham chiếu tới View tree phải được giải phóng tại `onDestroyView`, **không chờ `onDestroy`**.

Vòng đời rút gọn:

~~~mermaid
sequenceDiagram
    participant F as Fragment instance
    participant V as Fragment View
    participant B as View Binding
    F->>V: onCreateView: inflate
    V->>B: tạo FragmentLessonStatusBinding
    F->>V: onViewCreated: listener / collect
    Note over F,V: Người dùng chuyển màn
    F->>V: onDestroyView
    F->>B: _binding = null
    Note over F: Fragment có thể còn trong back stack
    F->>V: onCreateView lần sau
    V->>B: binding mới cho View mới
~~~

### 7.1. Layout Fragment tối thiểu

`res/layout/fragment_lesson_status.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <Button
        android:id="@+id/retryButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/retry" />
</LinearLayout>
~~~

### 7.2. State và ViewModel đơn giản

Để minh họa StateFlow, dùng một ViewModel tối thiểu:

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

enum class LessonStatus {
    Idle, Loading, Success, Error
}

class LessonStatusViewModel : ViewModel() {

    private val _uiState = MutableStateFlow(LessonStatus.Idle)
    val uiState = _uiState.asStateFlow()

    fun retry() {
        // Chỉ biểu diễn event trong demo, chưa gọi network thật.
        _uiState.value = LessonStatus.Loading
    }
}
~~~

State dùng enum, không chứa một chuỗi tiếng Việt hard-code từ ViewModel. Fragment sẽ chuyển enum thành `stringResource`/`getString` phù hợp locale và ngữ cảnh UI.

### 7.3. Gắn binding vào đúng vòng đời View

~~~kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.example.learning.databinding.FragmentLessonStatusBinding
import kotlinx.coroutines.launch

class LessonStatusFragment : Fragment() {

    private var _binding: FragmentLessonStatusBinding? = null

    private val binding: FragmentLessonStatusBinding
        get() = requireNotNull(_binding) {
            "Binding chỉ hợp lệ giữa onCreateView và onDestroyView."
        }

    private val viewModel: LessonStatusViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        _binding = FragmentLessonStatusBinding.inflate(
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

        binding.retryButton.setOnClickListener {
            viewModel.retry()
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    // Đọc binding của View hiện hành; không giữ
                    // tham chiếu vào View đã bị hủy.
                    _binding?.let { current ->
                        current.statusText.setText(
                            when (state) {
                                LessonStatus.Idle ->
                                    R.string.lesson_status_idle

                                LessonStatus.Loading ->
                                    R.string.lesson_status_loading

                                LessonStatus.Success ->
                                    R.string.lesson_status_success

                                LessonStatus.Error ->
                                    R.string.lesson_status_error
                            }
                        )
                        current.retryButton.isEnabled =
                            state != LessonStatus.Loading
                    }
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Giải thích các mốc:**

1. `onCreateView` dùng `inflate(inflater, container, false)` vì FragmentManager quản lý việc gắn View vào container. Nếu gắn vào container ở đây rồi FragmentManager gắn thêm lần nữa, có thể gặp lỗi parent.
2. Binding tồn tại trong phạm vi **View của Fragment**.
3. `onViewCreated` là nơi kết nối listener và UI state sau khi View đã sẵn sàng.
4. `viewLifecycleOwner.lifecycleScope` là scope theo **View lifecycle**, không theo cả Fragment instance.
5. `repeatOnLifecycle(STARTED)` bắt đầu thu thập khi View ở trạng thái STARTED và hủy phần thu thập khi View xuống dưới STARTED; khi View trở lại STARTED, nó có thể thu thập lại.
6. `_binding?.let { ... }` tránh truy cập một View tree đã bị giải phóng. Việc collection thuộc `viewLifecycleOwner` vẫn là cơ chế bảo vệ chính.
7. `onDestroyView` đặt `_binding = null`; khi Fragment tạo View mới, binding mới được inflate.

### Vì sao dùng `fragment.lifecycleScope` dễ nguy hiểm hơn?

Một coroutine gắn với **vòng đời Fragment instance** có thể tiếp tục tồn tại khi Fragment **không còn View**, đặc biệt khi Fragment ở back stack. Nếu coroutine đó giữ binding, nó có thể giữ cả cây View cũ, context và listeners, dẫn tới memory leak hoặc cập nhật UI không còn hợp lệ.

**Không sửa bằng cách chỉ đặt `_binding = null` nhưng tiếp tục giữ `val oldBinding = binding` trong một coroutine sống lâu**. Giải pháp phải đồng thời xét scope và thời điểm hủy collection.

### Hai cách inflate Fragment khác nhau

Một số app dùng `Fragment(R.layout.fragment_lesson_status)` để framework tự inflate layout. Khi View đã có sẵn, có thể gọi:

~~~kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentLessonStatusBinding.bind(view)
    // Thiết lập listener/collector theo viewLifecycleOwner.
}
~~~

Cách `bind(view)` hợp lý khi cây View **đã được tạo đúng từ layout**. Không gọi `bind()` trên root thuộc layout khác; binding sẽ không tìm thấy View bắt buộc, có thể ném lỗi runtime.

**Chọn một trong hai mô hình inflate** cho mỗi Fragment: `onCreateView + inflate` **hoặc** framework inflate rồi `bind(view)`. Không vô tình inflate hai lần.

## 8. RecyclerView: ViewHolder cũng có thể dùng View Binding

Một danh sách bài học trong Android Views thường dùng `RecyclerView.Adapter` và `ViewHolder`. Thay vì `itemView.findViewById` mỗi lần bind, ViewHolder có thể giữ binding của **item layout**.

### 8.1. Layout item

`res/layout/item_lesson.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="12dp">

    <TextView
        android:id="@+id/titleText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

### 8.2. Adapter + ListAdapter + DiffUtil

~~~kotlin
import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView
import com.example.learning.databinding.ItemLessonBinding

data class LessonRow(
    val id: Long,
    val title: String,
    val completed: Boolean
)

class LessonAdapter(
    private val onLessonClick: (Long) -> Unit
) : ListAdapter<LessonRow, LessonAdapter.LessonViewHolder>(DIFF) {

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): LessonViewHolder {
        val binding = ItemLessonBinding.inflate(
            LayoutInflater.from(parent.context),
            parent,
            false
        )
        return LessonViewHolder(binding)
    }

    override fun onBindViewHolder(
        holder: LessonViewHolder,
        position: Int
    ) {
        holder.bind(getItem(position))
    }

    inner class LessonViewHolder(
        private val binding: ItemLessonBinding
    ) : RecyclerView.ViewHolder(binding.root) {

        fun bind(item: LessonRow) {
            binding.titleText.text = item.title
            binding.statusText.setText(
                if (item.completed) {
                    R.string.lesson_done
                } else {
                    R.string.lesson_not_done
                }
            )

            binding.root.setOnClickListener {
                onLessonClick(item.id)
            }
        }
    }

    companion object {
        private val DIFF =
            object : DiffUtil.ItemCallback<LessonRow>() {
                override fun areItemsTheSame(
                    old: LessonRow,
                    new: LessonRow
                ): Boolean = old.id == new.id

                override fun areContentsTheSame(
                    old: LessonRow,
                    new: LessonRow
                ): Boolean = old == new
            }
    }
}
~~~

Đọc mã:

- `ItemLessonBinding.inflate(inflater, parent, false)` tạo View item mà chưa tự gắn vào RecyclerView; RecyclerView sẽ quản lý việc đó.
- `RecyclerView.ViewHolder(binding.root)` dùng root View được binding tạo.
- `binding.titleText` và `binding.statusText` là các field đã được tạo từ XML.
- `ListAdapter` cùng `DiffUtil` xử lý khác biệt giữa các danh sách bất biến. **View Binding không tự tính diff**, cũng không quyết định item nào đã đổi.
- Lambda click nhận `item.id` của item được bind hiện tại, không dựa vào một `position` có thể lỗi thời nếu danh sách thay đổi.

**Giới hạn:** item ViewHolder có thể được tái sử dụng; logic `bind` phải cập nhật đầy đủ các thuộc tính UI. Nếu chỉ đặt text khi `completed == true` rồi bỏ qua trường hợp false, một ViewHolder được tái chế có thể hiển thị state cũ. View Binding không sửa lỗi tái sử dụng ViewHolder thay cho bạn.

## 9. Tách việc truy cập View khỏi logic lưu: ViewModel + StateFlow + Room

View Binding chỉ là cách **đọc/ghi thuộc tính View**. Trong ứng dụng học tập, nút **Lưu ghi chú** cần kết nối với logic nghiệp vụ, lưu bền vững và đồng bộ offline.

Đường đi khuyến nghị:

~~~mermaid
flowchart TD
    A["Button trong XML"] --> B["binding.saveButton.setOnClickListener"]
    B --> C["ViewModel.saveDraft(title, body)"]
    C --> D["Repository.save"]
    D --> E["Room DAO: transaction/upsert"]
    E --> F["Room COMMIT"]
    F --> G["ViewModel StateFlow: SavedLocally"]
    G --> H["Activity/Fragment collect theo lifecycle"]
    H --> I["binding.feedbackText hiển thị kết quả"]
    F --> J["Pending sync/outbox"]
    J --> K["WorkManager khi có mạng"]
    K --> L["Server xác nhận"]
    L --> M["Room cập nhật sync status"]
    M --> H
~~~

**Lưu cục bộ** và **đã đồng bộ server** là hai sự kiện khác nhau. Chỉ thông báo “Đã lưu trên thiết bị” sau khi repository/Room thực sự xác nhận. WorkManager không trực tiếp giữ một `ActivityNoteEditorBinding` hay gọi `binding.feedbackText.text` từ worker.

### 9.1. Hợp đồng dữ liệu

~~~kotlin
interface NoteRepository {
    // Chỉ trả về khi ghi cục bộ thực sự hoàn tất.
    suspend fun saveNote(
        noteId: String,
        title: String,
        body: String
    )
}
~~~

Khi dùng Room, repository hiện thực lời gọi này bằng DAO; trạng thái ghi bền vững có thể được quan sát thêm qua `Flow`. Để giữ trọng tâm của bài, contract ở đây không ép một schema DB hay chiến lược sync cụ thể.

### 9.2. State và ViewModel không chứa tham chiếu View

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface SaveState {
    data object Idle : SaveState
    data object Saving : SaveState
    data object SavedLocally : SaveState
    data object Failed : SaveState
}

class NoteEditorViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    private val _saveState = MutableStateFlow<SaveState>(
        SaveState.Idle
    )
    val saveState = _saveState.asStateFlow()

    fun saveDraft(
        noteId: String,
        title: String,
        body: String
    ) {
        if (_saveState.value == SaveState.Saving) {
            return
        }

        _saveState.value = SaveState.Saving

        viewModelScope.launch {
            try {
                repository.saveNote(noteId, title, body)
                _saveState.value = SaveState.SavedLocally
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _saveState.value = SaveState.Failed
            }
        }
    }
}
~~~

Đây là một ViewModel minh họa. Cần cấp `NoteRepository` bằng ViewModel factory/DI phù hợp. Ví dụ **chưa có** bảo vệ chỉnh sửa cùng note ở nhiều luồng hoặc những lần lưu song song: app sản xuất nên quản lý draft/version, tránh gắn kết quả của lượt lưu cũ với phiên bản người dùng vừa sửa tiếp.

**Không bao giờ đưa `ActivityNoteEditorBinding` hoặc `FragmentLessonStatusBinding` vào constructor ViewModel.** ViewModel có thể sống qua Activity recreation, còn binding phải gắn với đúng cây View hiện tại.

### 9.3. Activity quan sát state và render qua binding

Trong Activity đã inflate ở mục 5, có thể điều chỉnh listener:

~~~kotlin
// Trích đoạn trong NoteEditorActivity đã có binding,
// viewModel được tạo đúng bằng factory hoặc dependency injection.

binding.saveButton.setOnClickListener {
    val title = binding.titleInput.text.toString().trim()
    val body = binding.bodyInput.text.toString()

    if (title.isBlank()) {
        binding.titleInput.error = getString(R.string.title_required)
        return@setOnClickListener
    }

    viewModel.saveDraft(
        noteId = "note-42",
        title = title,
        body = body
    )
}
~~~

Thu thập với lifecycle của Activity:

~~~kotlin
import androidx.core.view.isVisible
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.saveState.collect { state ->
            binding.savingProgress.isVisible =
                state == SaveState.Saving

            binding.saveButton.isEnabled =
                state != SaveState.Saving

            binding.feedbackText.text = when (state) {
                SaveState.Idle -> ""
                SaveState.Saving -> getString(R.string.saving_note)
                SaveState.SavedLocally -> getString(R.string.saved_locally)
                SaveState.Failed -> getString(R.string.save_failed)
            }
        }
    }
}
~~~

Đây là **hai trích đoạn để ghép vào Activity có ViewModel đã được cung cấp**, không phải một file Activity độc lập thứ hai. `lifecycleScope` và `repeatOnLifecycle(STARTED)` giới hạn việc cập nhật UI khi Activity ở vòng đời phù hợp. Với Fragment, thay bằng **`viewLifecycleOwner.lifecycleScope`** và `viewLifecycleOwner.repeatOnLifecycle` như mục 7.

**Quan trọng:** Ví dụ dùng `SaveState` cho **kết quả lưu cục bộ**, không tự coi như kết quả đồng bộ. Với Room + WorkManager thật, nên có thêm trạng thái `PendingSync/Synced/SyncFailed` từ nguồn dữ liệu thích hợp.

### 9.4. Một chi tiết khi thu thập nhiều lần

`StateFlow` giữ giá trị mới nhất. Khi màn hình quay lại foreground, collector có thể nhận lại `SavedLocally` và hiển thị nhãn lần nữa. Điều này là đúng nếu UI đang hiển thị **trạng thái hiện tại**. Nếu yêu cầu một hiệu ứng một lần như snackbar hay điều hướng sau lưu, hãy thiết kế luồng sự kiện riêng có chủ đích hoặc logic idempotent, tránh phát lại hiệu ứng không mong muốn khi lifecycle thay đổi.

## 10. Views/XML và Compose có thể cùng tồn tại

Dự án có thể chuyển dần màn hình từ XML sang Compose. View Binding hữu ích trong đoạn chuyển tiếp này.

### Dùng View Binding bên trong Compose với `AndroidViewBinding`

Giả sử một layout nhỏ:

~~~xml
<!-- res/layout/view_note_preview.xml -->
<?xml version="1.0" encoding="utf-8"?>
<TextView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/previewText"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:padding="12dp" />
~~~

Trong một màn Compose, bạn có thể dùng API interoperability:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidViewBinding
import com.example.learning.databinding.ViewNotePreviewBinding

@Composable
fun LegacyPreviewInCompose(
    title: String,
    modifier: Modifier = Modifier
) {
    AndroidViewBinding(
        factory = ViewNotePreviewBinding::inflate,
        modifier = modifier
    ) {
        previewText.text = title
    }
}
~~~

API `AndroidViewBinding` được cung cấp bởi tích hợp Compose–View Binding (thường từ `androidx.compose.ui:ui-viewbinding`). Khối update chạy khi dữ liệu Compose mà nó đọc thay đổi, nên bạn có thể phản ánh `title` mới lên `TextView` đã được inflate.

**Không liên tục inflate một layout mới trong thân composable thông thường.** Dùng API interoperability để quản lý vòng đời View khi cần. Với layout phức tạp có `FragmentContainerView` hoặc nhiều listeners, cần cân nhắc cơ chế riêng, state và disposal.

### Nhúng Compose trong một Fragment XML

Khi một Fragment Views đang chuyển dần sang Compose, XML có thể chứa `ComposeView` với ID và View Binding có thể truy cập:

~~~xml
<androidx.compose.ui.platform.ComposeView
    android:id="@+id/composeContainer"
    android:layout_width="match_parent"
    android:layout_height="wrap_content" />
~~~

Trong Fragment có binding hợp lệ:

~~~kotlin
import androidx.compose.ui.platform.ViewCompositionStrategy

binding.composeContainer.apply {
    setViewCompositionStrategy(
        ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
    )
    setContent {
        // Nội dung Compose theo state của ViewModel.
        // Ví dụ: LessonSummary(viewModelState)
    }
}
~~~

Đây là trích đoạn sử dụng với layout Fragment **có ComposeView tương ứng**, không phải đoạn thêm trực tiếp vào `fragment_lesson_status.xml` ở mục 7 khi chưa bổ sung View. Chiến lược disposal giúp composition gắn với vòng đời View tree; không giữ reference tới ComposeView/binding trong ViewModel.

### Lựa chọn công nghệ theo màn hình

| Màn hình | Công cụ UI | Có dùng View Binding? |
| --- | --- | --- |
| Màn hoàn toàn Compose | `@Composable` và state | **Không cần** |
| Activity/Fragment với XML layout | Android Views | **Có**, nên cân nhắc View Binding |
| RecyclerView sử dụng item XML | Views/RecyclerView | **Có**, cho ViewHolder item |
| Compose nhúng một layout View cũ | `AndroidViewBinding` | **Có**, ở phần XML |
| Fragment XML chứa ComposeView | View Binding + `ComposeView` | **Có** cho container XML, Compose cho phần nội dung mới |

Không nên cố viết `binding.someComposeText` nếu text chỉ tồn tại trong composable và không có ID View XML. Compose dùng state làm đầu vào, còn View Binding xử lý cây Views/XML.

## 11. Các trường hợp XML cần chú ý: include, merge và biến thể layout

### 11.1. Layout được include

Một layout có thể dùng `<include>` để tái sử dụng toolbar, footer hoặc trạng thái loading.

~~~xml
<include
    android:id="@+id/loadingPanel"
    layout="@layout/view_loading_panel" />
~~~

Nếu `view_loading_panel.xml` cũng có generated binding, binding của layout cha có thể cung cấp **binding lồng** tương ứng cho include, tùy cấu trúc root/ID. Hãy xem đúng kiểu sinh ra trong IDE thay vì đoán `binding.loadingPanel` là View hay binding class ở mọi trường hợp.

Một lưu ý khác: ID của `<include>` có thể ảnh hưởng việc tìm root View của layout con. Khi migrate, cần kiểm tra các tên và thuộc tính được sinh thật từ cả hai tệp.

### 11.2. Root `<merge>`

`<merge>` được dùng để tránh một cấp ViewGroup không cần thiết khi include vào parent, nhưng cách inflate sẽ khác vì cần **parent thật** làm root nhận children. Đừng sao chép máy móc `inflate(inflater, parent, false)` từ item RecyclerView cho mọi layout có `<merge>`; hãy dùng overload/attachment phù hợp với generated binding và container.

`bind(existingView)` chỉ dùng khi cây View đúng đã được tạo. Truyền một View bất kỳ vào `bind` có thể khiến binding không tìm thấy các ID bắt buộc.

### 11.3. Các biến thể cấu hình

Ví dụ bạn có:

~~~text
res/layout/activity_note_editor.xml
res/layout-land/activity_note_editor.xml
res/layout-sw600dp/activity_note_editor.xml
~~~

Các file có cùng tên là **biến thể tài nguyên** của một layout. Nếu portrait có `@+id/saveButton` nhưng landscape lại thiếu, cấu trúc binding có thể thay đổi hoặc field có thể nullable theo cấu hình generator/biến thể. Nếu cùng ID nhưng hai biến thể dùng những **loại View khác nhau**, kiểu field chung có thể bị suy rộng.

**Khuyến nghị:** giữ các ID được code dùng nhất quán về tên và kiểu View tương thích giữa các biến thể. Không giả định mọi field có cùng kiểu cụ thể nếu XML dùng những thành phần khác nhau.

Đối với trường hợp View biến đổi loại giữa các layout qualifier, Android có hướng dẫn `tools:viewBindingType` để chỉ định kiểu binding chung khi phù hợp. Chỉ dùng khi kiểu được chỉ định **thực sự là superclass/interface tương thích** với tất cả biến thể. Đặt kiểu sai có thể làm code lỗi ở runtime.

### 11.4. Bỏ qua sinh binding cho layout không cần thiết

Một layout đặc thù có thể được loại khỏi cơ chế sinh binding bằng thuộc tính tools trên root:

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    tools:viewBindingIgnore="true">
    <!-- Nội dung layout -->
</LinearLayout>
~~~

Chỉ dùng khi có lý do rõ ràng, chẳng hạn layout thuộc một cơ chế khác và không cần binding class. Nếu một layout không sinh binding như mong đợi, kiểm tra thuộc tính này trước khi tìm lỗi trong Kotlin.

### 11.5. Layout có ViewStub hoặc View tạo động

View Binding không tự bảo đảm một `ViewStub` đã được inflate tại thời điểm bạn muốn truy cập các View con của nó. Với nội dung tạo động hoặc lazy inflate, cần lấy đúng root sau khi inflate và dùng binding phù hợp với layout của phần đó. Không giả định mọi View sẽ tồn tại ngay từ lúc `Activity.onCreate`.

## 12. Chẩn đoán lỗi thường gặp khi chuyển sang View Binding

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Unresolved reference: ActivityNoteEditorBinding` | Chưa bật View Binding, chưa build/sync hoặc sai namespace | Kiểm tra `buildFeatures.viewBinding`, source set và import |
| `Unresolved reference: saveButton` | ID XML đã đổi, không có ID hoặc layout khác | Xem lại `android:id` của layout tương ứng |
| `NullPointerException` khi `bind(view)` | Truyền sai root, thiếu ID bắt buộc hoặc cấu trúc variant khác | Bind đúng View tree, kiểm tra XML variants |
| UI trống dù binding đã inflate | Chưa gọi `setContentView(binding.root)` hoặc trả sai root Fragment | Gắn root đúng nơi |
| Cập nhật TextView không hiện | Tạo hai cây View hoặc sửa binding thuộc cây không hiển thị | Chỉ dùng binding của View đang gắn |
| Fragment mở nhiều lần rồi tăng memory | Giữ binding sau `onDestroyView` | `_binding = null`, dừng collector theo viewLifecycleOwner |
| Click của item RecyclerView trả ID sai | Dùng position cũ trong click listener | Bind ID của item hiện tại; xử lý DiffUtil đúng |
| Đổi ngôn ngữ còn string cũ | Hard-code/cached text, binding gắn với View tree cũ | Dùng resources; cho Activity/Fragment cập nhật theo configuration |
| Nút Lưu hiện thành công dù Room fail | Thông báo ở callback trước khi repository xác nhận | Render kết quả SaveState từ ViewModel |
| Worker crash khi truy cập binding | Worker không có vòng đời UI | Worker chỉ cập nhật data/Room, UI thu thập state |
| Layout landscape crash nhưng portrait ổn | ID hoặc kiểu View không nhất quán giữa variants | Kiểm tra `layout-land`/qualifiers và binding field |
| Màn Compose không có generated binding | Không có XML layout tương ứng | Dùng Compose state; không cần View Binding |

### Quy trình xử lý sự cố

1. **Xác định layout** nào chứa View cần tham chiếu.
2. **Xác nhận tên class binding** được generator tạo cho layout đó.
3. **Kiểm tra XML ID** và import đúng namespace.
4. **Xác nhận inflate/bind đúng root** và không tạo hai cây View.
5. Với Fragment, **log `onCreateView/onDestroyView`** và kiểm tra `_binding` được xóa.
6. Nếu lỗi chỉ ở landscape/tablet, rà các tệp layout variants tương ứng.
7. Nếu UI không đổi dù View đã cập nhật, xem có một **binding khác** đang trỏ vào cây View không hiển thị.
8. Nếu thao tác nghiệp vụ sai, quay lại luồng **ViewModel → repository → Room** thay vì chỉ sửa binding.
9. Kiểm tra trường hợp **Home/Back/rotation**, rồi mới coi thay đổi hoàn chỉnh.

## 13. Kiểm thử View Binding và hành vi UI

### Unit test cho logic thuần

View Binding bản thân phụ thuộc cây View Android. Những quy tắc nghiệp vụ có thể tách ra thành hàm Kotlin thuần để test JVM:

~~~kotlin
data class NoteInput(
    val title: String,
    val body: String
)

fun validateNote(input: NoteInput): Boolean =
    input.title.isNotBlank()
~~~

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteValidationTest {

    @Test
    fun rejectsBlankTitle() {
        assertFalse(
            validateNote(NoteInput(title = "  ", body = "Nội dung"))
        )
    }

    @Test
    fun acceptsNonBlankTitle() {
        assertTrue(
            validateNote(NoteInput(title = "Flow", body = "Nội dung"))
        )
    }
}
~~~

Truy cập `binding.titleInput` trong Activity là chi tiết UI; kiểm thử trên JVM không cần dựng Activity cho các phép kiểm tra chuỗi độc lập.

### Instrumented UI test với Espresso

Một phép thử trên emulator/thiết bị có thể nhập text và kiểm tra thông báo, dùng `Espresso` với `R.id`. Việc dùng `withId` trong **test** không có nghĩa code sản xuất phải quay về `findViewById` rải rác; đây là công cụ định vị View phục vụ kiểm thử.

~~~kotlin
import androidx.test.ext.junit.rules.ActivityScenarioRule
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.action.ViewActions.replaceText
import androidx.test.espresso.action.ViewActions.closeSoftKeyboard
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.matcher.ViewMatchers.withText
import org.junit.Rule
import org.junit.Test

class NoteEditorActivityTest {

    @get:Rule
    val activityRule =
        ActivityScenarioRule(NoteEditorActivity::class.java)

    @Test
    fun validTitleShowsReadyMessage() {
        onView(withId(R.id.titleInput))
            .perform(replaceText("Ghi chú Room"), closeSoftKeyboard())

        onView(withId(R.id.saveButton)).perform(click())

        onView(withId(R.id.feedbackText)).check(
            matches(withText(R.string.ready_to_save))
        )
    }
}
~~~

Test này áp dụng cho **Activity validation demo** mục 5, không phải bản lưu Room ở mục 9. Cần khai báo Activity trong manifest ứng dụng, cấu hình AndroidX Test/Espresso và chạy trong `androidTest`.

### Kiểm thử vòng đời Fragment

Bên cạnh kiểm thử click, cần:

- Mở Fragment, chuyển sang Fragment khác làm View của Fragment cũ bị hủy, rồi quay lại.
- Xác nhận `onCreateView` tạo binding mới và không truy cập binding cũ.
- Xoay thiết bị nhiều lần, theo dõi memory; đừng xem absence of crash là bằng chứng không có leak.
- Giả lập `StateFlow` phát khi View đã ở dưới STARTED; kiểm tra collector không cập nhật View cũ.
- Khi View được tạo lại, collector nhận state hiện tại và render đúng nội dung.

**Không cần tự chạy leak detector trong bài học này**, nhưng khi dự án có LeakCanary hoặc profiler, có thể dùng để phát hiện View/Activity bị giữ sau khi đóng màn.

### Kiểm thử RecyclerView

- Danh sách có hai bài với trạng thái hoàn thành khác nhau; cuộn để ViewHolder bị tái sử dụng.
- Cập nhật danh sách mới qua `submitList`; xác nhận status text mỗi item đúng.
- Chạm một bài sau khi reorder; click listener gửi đúng **ID**.
- Kiểm tra item text với cỡ chữ lớn, bản dịch dài và layout landscape.
- Không gọi `adapter.notifyDataSetChanged()` vô điều kiện nếu đã dùng `ListAdapter`/`DiffUtil` cho dữ liệu bất biến.

## 14. Ghi nhận hiệu năng và chất lượng chuyển đổi

Mục tiêu chính của View Binding là **dễ đọc, kiểm soát kiểu và giảm mã truy cập View lặp**, không phải bảo đảm app chạy nhanh hơn một tỉ lệ cố định.

Tài liệu chính thức mô tả View Binding là cách an toàn và thuận tiện để truy cập các View trong layout. Tuy nhiên:

- Lớp binding được sinh ra vẫn cần tìm/gắn các View khi inflate/bind. **Không suy luận** rằng mọi lookup bên trong nó đều biến mất khỏi runtime.
- `findViewById` gọi một lần và giữ reference hợp lệ có thể đã đủ nhanh; vấn đề chính là **khả năng bảo trì và lỗi tham chiếu**.
- Không đặt việc inflate các layout lớn trong vòng lặp thường xuyên hoặc trong nhiều lần recomposition Compose.
- Trong RecyclerView, tối ưu đúng bằng cách dùng ViewHolder, view recycling và DiffUtil; View Binding chỉ giúp truy cập các View con.
- Với form lớn, yếu tố chi phí đáng đo có thể nằm ở inflation, đo/layout/draw, input handling, hoặc gọi DB trên main thread, không phải cú pháp tên field.

Nếu cần đánh giá tác động, hãy đo trên thiết bị thích hợp bằng Android Studio Profiler, traces hoặc Macrobenchmark theo quy trình có so sánh. Không dùng một lần quan sát debug build để kết luận View Binding tăng/giảm hiệu năng bao nhiêu phần trăm.

### Accessibility và localization

View Binding không thêm nhãn trợ năng hoặc bản dịch. Màn hình XML vẫn cần:

- `android:hint`, `contentDescription` cho View cần mô tả, và labels đúng ngữ cảnh.
- Chuỗi giao diện trong Android resources, kể cả trạng thái báo lỗi.
- Touch targets phù hợp, text không bị cắt khi font scale lớn.
- Hiển thị đúng khi đổi locale, xoay màn hình hoặc chuyển dạng window size.
- Các thông báo save/failure có thể được người dùng nhận biết ngay cả khi tắt hoạt ảnh.

## 15. Bài thực hành tổng hợp: chuyển màn lưu ghi chú

### Đề bài

Bạn được giao chuyển một màn hình **Ghi chú bài học** đang dùng XML. Màn có những View:

| ID trong layout | Loại View | Chức năng |
| --- | --- | --- |
| `titleInput` | `EditText` | Nhập tiêu đề |
| `bodyInput` | `EditText` | Nhập nội dung |
| `saveButton` | `Button` | Gửi thao tác lưu |
| `savingProgress` | `ProgressBar` | Chỉ hiện khi đang lưu |
| `feedbackText` | `TextView` | Hiển thị trạng thái |

Tệp layout: `res/layout/activity_note_editor.xml`. Một phiên bản code cũ:

~~~kotlin
setContentView(R.layout.activity_note_editor)

findViewById<Button>(R.id.saveButton).setOnClickListener {
    val title =
        findViewById<EditText>(R.id.titleInput).text.toString()
    val body =
        findViewById<EditText>(R.id.bodyInput).text.toString()

    // Thao tác nghiệp vụ được đặt rải rác tại đây.
}
~~~

**Yêu cầu A — Activity**

1. Bật View Binding bằng Gradle Kotlin DSL.
2. Nêu tên lớp binding được sinh.
3. Inflate layout và gắn root đúng thứ tự.
4. Thay các lookup của `titleInput`, `bodyInput` và `saveButton` bằng field binding.
5. Giữ validation khi tiêu đề rỗng, **chưa báo Đã lưu** trước khi repository thành công.

**Yêu cầu B — Fragment**

Tưởng tượng màn này chuyển thành `NoteEditorFragment` với file `fragment_note_editor.xml` (chứa các ID tương tự).

1. Khai báo `_binding` và getter `binding`.
2. Inflate đúng overload trong `onCreateView`.
3. Trong `onDestroyView`, thao tác cần làm là gì?
4. Nếu có `StateFlow` từ ViewModel, chọn scope/lifecycle collector nào?
5. Nếu Fragment vào back stack và View bị hủy, có nên để ViewModel giữ binding không?

**Yêu cầu C — RecyclerView**

Danh sách ghi chú có `item_note.xml` với `titleText` và `statusText`.

1. Tên binding được sinh từ tệp này?
2. `onCreateViewHolder` phải dùng `inflate(inflater, parent, true)` hay `false`?
3. Tại sao adapter nên lấy ID từ item được bind thay vì ghi nhớ position có thể thay đổi?
4. View Binding có thay thế `DiffUtil` không?

**Yêu cầu D — Lưu offline**

Ứng dụng có ViewModel, Room và WorkManager.

1. Vẽ đường đi sau khi nhấn Lưu.
2. Điều kiện nào cho phép UI hiển thị “Đã lưu trên thiết bị”?
3. Khi không có mạng, worker nên đọc bản nháp từ View Binding hay dữ liệu đã commit trong Room?
4. Điều gì xảy ra với binding Fragment sau `onDestroyView`?
5. Thiết kế một UI test và một kiểm thử lifecycle có thể chứng minh cách chuyển đổi không gây lỗi.

Tự giải trước khi xem đáp án.

### Tự đối chiếu

**A. Activity**

~~~kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
~~~

~~~kotlin
private lateinit var binding: ActivityNoteEditorBinding

override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)

    binding = ActivityNoteEditorBinding.inflate(layoutInflater)
    setContentView(binding.root)

    binding.saveButton.setOnClickListener {
        val title = binding.titleInput.text.toString().trim()
        val body = binding.bodyInput.text.toString()

        if (title.isBlank()) {
            binding.titleInput.error =
                getString(R.string.title_required)
            return@setOnClickListener
        }

        // viewModel.saveDraft(...) khi tích hợp repository.
    }
}
~~~

Bản trên là **trích đoạn** của Activity. Lớp được sinh là `ActivityNoteEditorBinding`. Chỉ render “Đã lưu” sau khi ViewModel nhận thành công từ repository/Room.

**B. Fragment**

Tên binding mới là `FragmentNoteEditorBinding`. Dạng phổ biến:

~~~kotlin
private var _binding: FragmentNoteEditorBinding? = null
private val binding get() = requireNotNull(_binding)

override fun onCreateView(
    inflater: LayoutInflater,
    container: ViewGroup?,
    savedInstanceState: Bundle?
): View {
    _binding = FragmentNoteEditorBinding.inflate(
        inflater, container, false
    )
    return binding.root
}

override fun onDestroyView() {
    _binding = null
    super.onDestroyView()
}
~~~

Collector nên thuộc `viewLifecycleOwner.lifecycleScope` và dùng `repeatOnLifecycle(STARTED)` hoặc API tương đương. Không cho ViewModel giữ binding, Activity, Fragment hay View tree.

**C. RecyclerView**

`item_note.xml` sinh `ItemNoteBinding`. `onCreateViewHolder` dùng `inflate(inflater, parent, false)` để RecyclerView tự gắn View vào container. Click callback sử dụng **ID của item hiện hành**, tránh position cũ. View Binding **không thay** `DiffUtil` hoặc quy tắc tái sử dụng ViewHolder.

**D. Offline**

~~~mermaid
flowchart TD
    A["binding.saveButton onClick"] --> B["ViewModel.saveDraft"]
    B --> C["Repository"]
    C --> D["Room COMMIT"]
    D --> E["ViewModel/StateFlow SavedLocally"]
    E --> F["binding.feedbackText"]
    D --> G["WorkManager chờ mạng"]
    G --> H["Server ACK"]
    H --> I["Room cập nhật sync status"]
    I --> E
~~~

Lệnh Save chỉ được xác nhận **lưu cục bộ** sau Room COMMIT. Worker đọc dữ liệu đã commit từ Room/outbox, không đọc `binding.bodyInput` vì UI có thể đã bị hủy. Sau `onDestroyView`, `_binding=null`. UI test kiểm tra text/validation/click; lifecycle test mở–đóng Fragment và quay lại, xác minh binding mới và không crash/leak.

## 16. Kết luận và nguồn tham khảo

**Công thức ghi nhớ:**

~~~text
Views/XML có layout cố định
  -> Bật buildFeatures.viewBinding
  -> generated XxxBinding
  -> inflate/bind đúng View root
  -> Activity: setContentView(binding.root)
  -> Fragment: giữ binding từ onCreateView đến onDestroyView
  -> RecyclerView: ViewHolder giữ binding của item
  -> ViewModel/StateFlow/Room/WorkManager vẫn tách khỏi cây View
~~~

Bốn nguyên tắc:

1. **View Binding thay thế nhiều `findViewById` rải rác** bằng field có kiểu sinh ra từ XML, nhưng không thay logic nghiệp vụ.
2. **Binding phải theo đúng vòng đời View tree.** Activity gắn root đúng; Fragment xóa binding ở `onDestroyView`; ViewHolder chỉ giữ binding của item đang được quản lý.
3. **UI chỉ truyền sự kiện và hiển thị state.** ViewModel xử lý save, repository/Room quyết định khi nào dữ liệu đã lưu; WorkManager đồng bộ nền độc lập.
4. **Kiểm thử trên View thực.** Chạy test validation, item recycling, lifecycle/rotation, offline và accessibility để phát hiện vấn đề mà việc đổi cú pháp chưa đủ giải quyết.

Nguồn chính thức:

1. [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding): bật tính năng, generated binding, Activity/Fragment usage và `viewBindingIgnore`.
2. [Android Developers — Data Binding Library](https://developer.android.com/topic/libraries/data-binding): khi nào cần biểu thức dữ liệu trong XML và khác biệt với View Binding.
3. [Android Developers — Fragments and lifecycle](https://developer.android.com/guide/fragments/lifecycle): vòng đời Fragment/View và giới hạn cập nhật UI.
4. [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): `viewLifecycleOwner` và `repeatOnLifecycle`.
5. [Android Developers — RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview): ViewHolder, adapter và cách tái sử dụng item Views.
6. [Android Developers — Using Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): `AndroidViewBinding` và ứng dụng lai Compose/Views.
7. [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView` và disposal strategy.
8. [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): phân chia UI/data layer, ViewModel, repository và luồng dữ liệu một chiều.
9. [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ và quan sát Flow.
10. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): công việc đồng bộ bền vững, điều kiện mạng và retry.
11. [Android Developers — Test your app](https://developer.android.com/training/testing): unit test và instrumented UI test.

*Ghi chú triển khai:* Ví dụ gồm nhiều trích đoạn độc lập dành cho các màn Views/XML hoặc màn lai Compose. Để ghép thành ứng dụng thật, cần cấu hình dependency AndroidX AppCompat/Fragment, Lifecycle, RecyclerView, Compose interoperability và AndroidX Test phù hợp; khởi tạo ViewModel bằng factory/DI; tạo schema Room và WorkManager theo nghiệp vụ. Bài chỉ thực hiện bước soạn Markdown, **chưa chạy Content QA chuyên môn** của quy trình.
