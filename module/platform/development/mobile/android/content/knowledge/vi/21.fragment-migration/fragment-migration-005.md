# Đặt View hiện có trong Compose bằng AndroidView

Một ứng dụng Android đang chuyển từ **Fragment và XML Views** sang **Kotlin + Jetpack Compose** hiếm khi có thể thay toàn bộ giao diện trong một lần phát hành. Ví dụ, màn hình chỉnh sửa ghi chú đã dùng `EditText`, một View nhập liệu tùy biến, bộ chọn ảnh hoặc một SDK chỉ cung cấp Android View. Viết lại tất cả ngay có thể gây lỗi nhập liệu, mất hành vi accessibility hoặc làm tăng rủi ro phát hành.

**`AndroidView`** là cầu nối cho tình huống này: đặt một **View hiện có của hệ Android Views** vào cây UI Compose. Bạn tiếp tục dùng View cũ cho phần cần giữ, đồng thời màn hình Compose quản lý bố cục bên ngoài, đọc `StateFlow` từ ViewModel và điều phối các sự kiện. Cầu nối này giúp **di trú từng phần**, không yêu cầu biến mọi View thành composable ngay lập tức.

Bài thuộc chương **Fragment và chuyển đổi** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/luồng dữ liệu, lưu ghi chú bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **`AndroidView`, cách tạo – cập nhật – giải phóng View và phối hợp trạng thái giữa hai hệ giao diện**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `AndroidView` phù hợp khi **nhúng Android View vào Compose**, và phân biệt nó với `ComposeView` dùng theo chiều ngược lại.
2. Tạo một `TextView`, `EditText` hoặc View tùy biến từ `factory` và gắn kích thước qua `Modifier`.
3. Dùng `update` để áp trạng thái Compose vào View **mà không tạo lại View mỗi lần recomposition**.
4. Đưa sự kiện từ View về ViewModel bằng callback, tránh chu trình vô hạn giữa `TextWatcher`, `setText()` và `StateFlow`.
5. Tái sử dụng layout XML hiện có thông qua `LayoutInflater` hoặc View Binding.
6. Hiểu trách nhiệm về **lifecycle, tài nguyên, listener, focus, bàn phím, window insets, accessibility và saved state**.
7. Biết khi nào và cách dùng `onReset`/`onRelease` với phiên bản Compose UI hỗ trợ, đặc biệt trong danh sách `LazyColumn`.
8. Thiết kế kiểm thử kết hợp Compose UI Test và Espresso cho màn hình có AndroidView.
9. Xác định ranh giới đúng giữa một View cũ, Fragment, Compose, ViewModel, Room và WorkManager.

## 2. Hai hướng tương tác Views và Compose

Trước hết, chọn đúng công cụ cho hướng di trú đang làm:

| Điểm bắt đầu | Muốn nhúng thêm | Công cụ | Ví dụ |
| --- | --- | --- | --- |
| **Màn hình Compose** | **View Android hiện có** | `AndroidView` | Đưa bộ nhập liệu XML cũ vào màn hình ghi chú Compose |
| **Màn hình XML/Fragment Views** | **Composable mới** | `ComposeView` | Thay một vùng hiển thị ghi chú trong Fragment cũ bằng Compose |
| **Màn hình Compose** | **Layout XML dùng View Binding** | `AndroidViewBinding` | Inflate một bố cục XML và cập nhật binding trong composable |
| **Màn hình Compose** | **Một Fragment hiện có** | Tích hợp Fragment được thư viện Fragment Compose hỗ trợ, hoặc chiến lược Fragment container phù hợp | Không coi Fragment đơn thuần là một View có thể chuyển cha tùy ý |

Bài này chủ yếu dùng **`AndroidView`**. `ComposeView` và `AndroidViewBinding` được nhắc đến để so sánh và chọn chiến lược; không thay thế toàn bộ kiến trúc màn hình hoặc back stack của Fragment.

### Sơ đồ ranh giới

```mermaid
flowchart TD
    A["Activity / Compose NavHost"] --> B["Composable màn hình"]
    B --> C["AndroidView"]
    C --> D["Android View cũ: EditText / custom View"]
    E["ViewModel: StateFlow<EditorUiState>"] --> F["collectAsStateWithLifecycle"]
    F --> B
    B -- "update(state)" --> C
    D -- "callback thay đổi" --> G["ViewModel nhận sự kiện"]
    G --> E
    G --> H["Repository / Room"]
    H --> E
    H --> I["Outbox / WorkManager đồng bộ"]
```

**Chỉ có một nguồn sự thật cho dữ liệu nghiệp vụ.** View cũ hiển thị và nhận nhập liệu; ViewModel và repository quyết định giá trị bản nháp, lưu dữ liệu và trạng thái đồng bộ. Không tạo thêm một “database nhỏ” riêng trong `EditText`.

## 3. Cú pháp cơ bản của `AndroidView`

Hàm `AndroidView` thuộc package `androidx.compose.ui.viewinterop`. Một ví dụ tối giản:

```kotlin
import android.widget.TextView
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.foundation.layout.fillMaxWidth

@Composable
fun LegacyLabel(
    text: String,
    modifier: Modifier = Modifier
) {
    AndroidView(
        modifier = modifier.fillMaxWidth(),
        factory = { context ->
            TextView(context)
        },
        update = { view ->
            view.text = text
        }
    )
}
```

Ý nghĩa:

- `factory: (Context) -> View` tạo **View thực** từ Android `Context`. Compose quản lý việc đưa View vào bố cục tương thích.
- `modifier` dùng để bố trí **vùng chứa của AndroidView** trong Compose: `fillMaxWidth`, `height`, `padding`, v.v.
- `update: (View) -> Unit` được gọi sau khi tạo View và khi **Compose state được đọc trong callback này thay đổi**, để đồng bộ thuộc tính mới xuống View.
- Khi `text` thay đổi, View cũ **không nhất thiết được tạo lại**; `update` có thể gán giá trị mới vào cùng `TextView`.

### Một lỗi thường gặp

Không nên xây lại View mỗi lần composable chạy:

```kotlin
@Composable
fun BadLegacyLabel(text: String) {
    val view = TextView(LocalContext.current).apply {
        this.text = text
    }

    // AndroidView mới nên chịu trách nhiệm tạo View
    // trong factory; không truyền một View tự tạo
    // ra ngoài vòng đời của nó như một singleton.
}
```

Đoạn trên chỉ minh họa **anti-pattern tạo View trong thân composable**; không phải ví dụ giao diện hoàn chỉnh. Recomposition có thể xảy ra nhiều lần; tạo View và listener ngoài `factory` hoặc khởi tạo trong body có thể sinh đối tượng không cần thiết, mất focus và state nội bộ.

## 4. `factory` và `update` có hai trách nhiệm khác nhau

Hãy phân biệt điều **chỉ cần làm khi tạo View** với điều **cần phản ánh khi state thay đổi**.

| Công việc | Thường đặt trong | Vì sao? |
| --- | --- | --- |
| Tạo `EditText`/View tùy biến | `factory` | Mỗi instance View được tạo đúng lúc Compose cần |
| Inflate XML hoặc tạo View Binding | `factory` | Khởi tạo cây View một lần cho instance đó |
| Cấu hình các thuộc tính tĩnh | `factory` | Ví dụ input type, khả năng focus mặc định |
| Cài listener ổn định | `factory` | Tránh đăng ký nhiều `TextWatcher` trùng nhau |
| Áp title/body mới từ ViewModel | `update` | Theo Compose state |
| Chuyển trạng thái disabled/loading/error | `update` | Phản ánh state hiện tại |
| Cập nhật callback mới nhất | `update` hoặc tham chiếu cập nhật | Tránh listener giữ lambda cũ |
| Dọn listener, camera, tài nguyên có vòng đời | `onRelease` hoặc lifecycle owner phù hợp | Tránh giữ View/Activity quá lâu |
| Đặt lại trạng thái tạm khi tái sử dụng View | `onReset` nếu hỗ trợ | Tránh dữ liệu của item trước “rò” sang item sau |

### `update` không phải là “chỉ chạy một lần”

`update` là nơi bạn nói với Android View: **“Đây là trạng thái Compose cần hiển thị hiện tại.”** Khi callback đọc giá trị snapshot state, Compose có thể chạy lại update khi những giá trị đó thay đổi. Nó cũng có thể được gọi nhiều hơn số lần bạn dự đoán vì lifecycle/tái sử dụng.

Vì vậy, code `update` cần có tính **idempotent**: gọi hai lần với cùng trạng thái phải đưa View đến cùng kết quả, không đăng ký thêm listener, không gửi request mạng, không cộng thêm padding mỗi lần.

Ví dụ tốt:

```kotlin
update = { textView ->
    if (textView.text.toString() != label) {
        textView.text = label
    }
}
```

Ví dụ không nên làm:

```kotlin
update = { editText ->
    editText.addTextChangedListener { newText ->
        onTextChange(newText.toString())
    }
}
```

Mỗi lần update có thể thêm một listener mới. Sau vài lần recomposition, một ký tự được nhập có thể phát **nhiều callback trùng nhau**, gây lưu nhiều lần hoặc giật lag. Listener nên được cài một lần ở `factory`, hoặc View tùy biến cần có cơ chế thay thế listener cũ trước khi thêm mới.

## 5. Kích thước AndroidView trong cây Compose

`AndroidView` là một phần tử của hệ bố cục Compose bên ngoài, đồng thời chứa một View với cơ chế đo/bố trí của Android Views bên trong.

```kotlin
Column(
    modifier = Modifier.fillMaxSize()
) {
    Text("Chỉnh sửa ghi chú")

    AndroidView(
        factory = { context ->
            EditText(context)
        },
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 120.dp)
    )
}
```

Ở đây, Compose cấp vùng chiều rộng và chiều cao tối thiểu; View được đo trong vùng đó theo constraints của cầu nối. Những thuộc tính như `layout_width="match_parent"` trong một XML **không có cùng ý nghĩa** với `Modifier.fillMaxWidth()` của Compose: XML chỉ nói với **ViewGroup cha** của View về cách bố trí theo LayoutParams, còn modifier điều khiển vùng AndroidView **trong Compose**.

### Các nguyên tắc quan trọng

1. Đặt kích thước và trọng số của AndroidView bằng **modifier ở bên ngoài** khi bố cục Compose cần kiểm soát.
2. Nếu AndroidView dùng `wrap_content` theo nội dung, thử với chữ dài, font scale lớn và màn hình hẹp.
3. Nếu vùng AndroidView cần chiếm phần còn lại trong `Column`, dùng `Modifier.weight(1f)` theo cách phù hợp, thay vì áp một `height(600.dp)` cố định.
4. Nếu View bên trong tự cuộn như `RecyclerView` hoặc `WebView`, cần thiết kế cách **tương tác với cuộn của Compose**; không mặc định hai vùng cuộn lồng nhau sẽ tự hoạt động tốt.
5. Đừng suy rằng kích thước đã khai báo bằng dp là vùng hiển thị không bị che; **system bars/IME insets** của màn hình vẫn cần xử lý.

### Kích thước một icon không phải vùng chạm

Nếu nhúng một `ImageButton` cũ rộng 24 dp, người dùng vẫn có thể khó bấm. Khi di trú, kiểm tra vùng chạm thực tế tối thiểu khoảng **48 × 48 dp** với các hành động chính và kiểm thử TalkBack. `AndroidView` không tự “sửa” toàn bộ vấn đề accessibility của View cũ.

## 6. Ba cách lấy View hiện có

### Cách A — Khởi tạo một View class sẵn có

```kotlin
AndroidView(
    factory = { context ->
        android.widget.ProgressBar(context)
    },
    update = { progress ->
        progress.visibility =
            if (isLoading) View.VISIBLE else View.GONE
    }
)
```

Phù hợp với các View đơn lẻ mà không cần XML. `isLoading` là tham số state do Compose truyền xuống.

### Cách B — Inflate một layout XML

Giả sử dự án cũ có `res/layout/view_legacy_note.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical">

    <TextView
        android:id="@+id/legacy_heading"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/note_heading" />

    <EditText
        android:id="@+id/legacy_body"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:inputType="textCapSentences|textMultiLine"
        android:minLines="4" />
</LinearLayout>
```

Có thể inflate trong `factory`:

```kotlin
@Composable
fun LegacyNoteXml(
    title: String,
    modifier: Modifier = Modifier
) {
    AndroidView(
        modifier = modifier.fillMaxWidth(),
        factory = { context ->
            LayoutInflater.from(context).inflate(
                R.layout.view_legacy_note,
                null,
                false
            )
        },
        update = { root ->
            root.findViewById<TextView>(
                R.id.legacy_heading
            ).text = title
        }
    )
}
```

Bạn cần import `android.view.LayoutInflater`, `android.widget.TextView`, `AndroidView` và `R` đúng package, cũng như định nghĩa `@string/note_heading`. Dùng `inflate(..., null, false)` đơn giản cho ví dụ một layout được AndroidView gắn vào vùng chứa. Nếu layout phụ thuộc `LayoutParams` cụ thể của ViewGroup cha hoặc root là `<merge>`, cần chọn cách inflate với parent thích hợp hoặc một View container wrapper; đừng giả định mọi XML có thể inflate giống hệt như nhau.

**Không đưa một View đang gắn vào Fragment cũ sang Compose bằng cách tháo khỏi parent rồi gắn lại tùy tiện.** Cách an toàn hơn là tạo **instance mới từ class/layout** cho vùng Compose và truyền state, callback vào nó.

### Cách C — Dùng View Binding

Nếu dự án đã bật **View Binding**, bạn có thể truy cập View qua lớp binding được sinh từ XML, tránh gọi `findViewById` lặp lại. `AndroidViewBinding` nằm trong thư viện Compose UI ViewBinding interop và dành riêng cho kiểu tích hợp này.

```kotlin
@Composable
fun LegacyNoteBindingPanel(
    title: String,
    modifier: Modifier = Modifier
) {
    AndroidViewBinding(
        factory = ViewLegacyNoteBinding::inflate,
        modifier = modifier
    ) {
        legacyHeading.text = title
    }
}
```

Đoạn code giả định XML `view_legacy_note.xml` có binding class `ViewLegacyNoteBinding` và field `legacyHeading`, dự án đã bật View Binding, có dependency `androidx.compose.ui:ui-viewbinding` cùng phiên bản tương thích. Đây là **lựa chọn thay thế** `AndroidView` cho layout XML dùng binding, không cần dùng cả hai để bọc cùng một View.

Trong bài này, phần thực hành chính sẽ dùng **`AndroidView` và một custom View đóng gói XML**, nhằm làm rõ lifecycle và chiều dữ liệu từ View về Compose.

## 7. Bài toán mẫu: giữ màn hình nhập ghi chú cũ

Giả sử ứng dụng đang có một giao diện nhập liệu XML, gồm:

- Nhãn “Tiêu đề”.
- `EditText` tiêu đề.
- Nhãn “Nội dung”.
- `EditText` nhiều dòng.
- Dòng thông báo khi đang lưu hoặc có lỗi.
- Nút “Lưu ghi chú”.

Bạn muốn màn hình **Compose** hiển thị phần form XML này, nhưng **ViewModel/StateFlow** vẫn là nguồn UI state; lưu thật xuống **Room**, sau đó WorkManager có thể đồng bộ bản ghi.

### 7.1. Tổ chức lớp

```text
app/
└── ui/
    ├── NoteEditorRoute.kt          ← Compose thu thập StateFlow
    ├── legacy/
    │   └── LegacyNoteEditorView.kt ← View wrapper của form XML
    ├── viewmodel/
    │   └── NoteEditorViewModel.kt  ← Draft, loading, saving
    └── data/
        ├── NoteRepository.kt       ← Ghi vào Room
        └── ...
res/layout/
└── view_legacy_note_editor.xml     ← EditText + Button cũ
```

Tên file chỉ minh họa cách chia trách nhiệm; dự án không bắt buộc dùng các tên package chính xác. Các đoạn Kotlin sau cần thay dòng `package` và import theo vị trí thật.

## 8. Tạo layout XML tái sử dụng

`res/layout/view_legacy_note_editor.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:labelFor="@id/legacy_title_input"
        android:text="@string/note_title_label" />

    <EditText
        android:id="@+id/legacy_title_input"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:inputType="textCapSentences|textMultiLine"
        android:maxLines="3" />

    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="16dp"
        android:labelFor="@id/legacy_body_input"
        android:text="@string/note_body_label" />

    <EditText
        android:id="@+id/legacy_body_input"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="top|start"
        android:inputType="textCapSentences|textMultiLine"
        android:minLines="5" />

    <TextView
        android:id="@+id/legacy_status"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="12dp"
        android:visibility="gone" />

    <Button
        android:id="@+id/legacy_save_button"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:minHeight="48dp"
        android:layout_marginTop="16dp"
        android:text="@string/save_note" />

</LinearLayout>
```

Những resource cần có (thêm vào `res/values/strings.xml` của module):

```xml
<resources>
    <string name="note_title_label">Tiêu đề</string>
    <string name="note_body_label">Nội dung</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="saving_note">Đang lưu ghi chú...</string>
    <string name="save_failed">Lưu thất bại. Vui lòng thử lại.</string>
</resources>
```

Đây là đoạn minh họa các string key. Nếu dự án đã có một tệp `strings.xml`, hãy thêm các `<string>` vào **`<resources>` hiện có**, không tạo nhiều root XML trong cùng file.

### Vì sao giữ nguyên View cũ có ích?

- Bạn có thể giữ định dạng nhập và `inputType` quen thuộc đã được kiểm thử.
- Các nhãn `labelFor` và View semantics tiếp tục hỗ trợ công nghệ đọc màn hình.
- Có thể chuyển đổi **một màn hình hoặc một thành phần** mà không thay đổi cấu trúc Room.
- Dữ liệu nhập sẽ đi qua callback tới ViewModel giống cách một `TextField` trong Compose gọi `onValueChange`.

Tuy nhiên, không phải mọi giá trị UX cũ đều tốt. Khi di trú, vẫn cần kiểm tra khả năng tiếp cận, insets, focus và bàn phím trên Android hiện tại.

## 9. Đóng gói XML thành một custom View có API rõ ràng

Tạo `LegacyNoteEditorView` để bên ngoài chỉ cần gọi:

- `bind(state, onDraftChanged, onSaveClicked)` khi state mới đến.
- `release()` khi View không còn được sử dụng.
- `resetForReuse()` khi dùng trong môi trường tái sử dụng, nếu áp dụng.

### 9.1. UI state

```kotlin
data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val isSaving: Boolean = false,
    val errorMessage: String? = null
)
```

Mẫu đơn giản không chứa ID, trạng thái loading, note version hay sync state; những dữ liệu này có thể nằm ở ViewModel/domain khi ứng dụng mở rộng. Quan trọng là **state được truyền xuống dưới dạng giá trị**, không trả ra một View để ViewModel tự thao tác.

### 9.2. Class custom View quản lý TextWatcher

```kotlin
import android.content.Context
import android.text.Editable
import android.text.TextWatcher
import android.view.LayoutInflater
import android.view.View
import android.widget.FrameLayout
import com.example.notes.databinding.ViewLegacyNoteEditorBinding

class LegacyNoteEditorView(
    context: Context
) : FrameLayout(context) {

    private val binding =
        ViewLegacyNoteEditorBinding.inflate(
            LayoutInflater.from(context),
            this,
            true
        )

    private var applyingModel = false
    private var onDraftChanged: ((String, String) -> Unit)? = null
    private var onSaveClicked: (() -> Unit)? = null

    private val watcher = object : TextWatcher {
        override fun beforeTextChanged(
            s: CharSequence?, start: Int,
            count: Int, after: Int
        ) = Unit

        override fun onTextChanged(
            s: CharSequence?, start: Int,
            before: Int, count: Int
        ) = Unit

        override fun afterTextChanged(s: Editable?) {
            if (applyingModel) return

            onDraftChanged?.invoke(
                binding.legacyTitleInput.text.toString(),
                binding.legacyBodyInput.text.toString()
            )
        }
    }

    init {
        binding.legacyTitleInput.addTextChangedListener(watcher)
        binding.legacyBodyInput.addTextChangedListener(watcher)

        binding.legacySaveButton.setOnClickListener {
            onSaveClicked?.invoke()
        }
    }

    fun bind(
        state: NoteEditorUiState,
        onDraftChanged: (String, String) -> Unit,
        onSaveClicked: () -> Unit
    ) {
        // Callback được cập nhật, không tạo TextWatcher mới.
        this.onDraftChanged = onDraftChanged
        this.onSaveClicked = onSaveClicked

        applyingModel = true
        try {
            val title = binding.legacyTitleInput
            if (title.text.toString() != state.title) {
                title.setText(state.title)
                title.setSelection(title.text.length)
            }

            val body = binding.legacyBodyInput
            if (body.text.toString() != state.body) {
                body.setText(state.body)
                body.setSelection(body.text.length)
            }
        } finally {
            applyingModel = false
        }

        binding.legacyTitleInput.isEnabled = !state.isSaving
        binding.legacyBodyInput.isEnabled = !state.isSaving
        binding.legacySaveButton.isEnabled =
            !state.isSaving && state.title.isNotBlank()

        val message = when {
            state.isSaving -> context.getString(R.string.saving_note)
            state.errorMessage != null -> state.errorMessage
            else -> null
        }

        binding.legacyStatus.text = message.orEmpty()
        binding.legacyStatus.visibility =
            if (message.isNullOrBlank()) View.GONE
            else View.VISIBLE
    }

    fun resetForReuse() {
        // Tùy trường hợp LazyColumn, xóa state tạm
        // và không phát callback trong lúc reset.
        applyingModel = true
        try {
            binding.legacyTitleInput.setText("")
            binding.legacyBodyInput.setText("")
            binding.legacyTitleInput.clearFocus()
            binding.legacyBodyInput.clearFocus()
        } finally {
            applyingModel = false
        }
        onDraftChanged = null
        onSaveClicked = null
    }

    fun release() {
        onDraftChanged = null
        onSaveClicked = null

        binding.legacyTitleInput.removeTextChangedListener(watcher)
        binding.legacyBodyInput.removeTextChangedListener(watcher)
        binding.legacySaveButton.setOnClickListener(null)
    }
}
```

Các import `R` và `ViewLegacyNoteEditorBinding` phải theo package thực. Để binding class được tạo, bật View Binding trong module Android, ví dụ:

```kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
```

### Vì sao dùng `FrameLayout` bao layout XML?

`LegacyNoteEditorView` là một Android `View` có thể đưa cho `AndroidView.factory`. Nó inflate XML **vào chính container** bằng `attachToParent = true`, giúp `LayoutInflater` tạo cây con tương ứng với cha một cách phù hợp. Giao diện XML có root `LinearLayout`, được thêm thành con của `FrameLayout`.

Nếu dự án đã có một lớp custom View tương tự, bạn có thể sử dụng trực tiếp lớp đó thay vì tạo mới. Chỉ cần bảo đảm class có API cập nhật state và callback minh bạch.

### Vì sao chỉ có một `TextWatcher`?

`watcher` được gắn **một lần** trong `init` của View instance. Cả hai EditText dùng cùng watcher, và callback phát **cặp giá trị tiêu đề + nội dung mới nhất** cho ViewModel. Việc gán state mới qua `bind` không thêm watcher nữa.

### Vì sao có `applyingModel`?

Khi code gọi `EditText.setText(...)`, Android có thể kích hoạt `TextWatcher` **ngay cả khi nội dung được thay đổi bởi chương trình**. Nếu listener gửi sự kiện trở lại ViewModel, ViewModel phát state mới, AndroidView update rồi lại setText, bạn có thể tạo vòng lặp hoặc làm con trỏ nhảy.

`applyingModel` cho biết đây là **cập nhật từ model xuống View**, không phải thay đổi do người dùng. Sau khi hoàn tất, flag được trả về `false` trong `finally` kể cả khi có lỗi.

Ngoài ra, chỉ gọi `setText` **khi giá trị thực sự khác** để không làm mất focus/selection không cần thiết. Mẫu này đưa con trỏ về cuối sau khi nhận một giá trị khác; ứng dụng có editor phức tạp cần chiến lược **giữ vị trí selection và composition của IME** phù hợp, không tự ý di chuyển con trỏ mọi lần nhận dữ liệu từ Room.

### Vì sao `release()` dọn listener?

Một View cũ có thể giữ:

- `TextWatcher`.
- Callback do Compose/Route cung cấp.
- Listener click.
- Các tham chiếu tới `Context`/Activity.
- Coroutine, receiver hoặc tài nguyên SDK nếu View cũ tự tạo chúng.

Khi View thật sự bị loại bỏ vĩnh viễn, cần dọn những tài nguyên đã đăng ký. `release()` ở ví dụ gỡ watcher và callback; với `WebView`, camera hay bản đồ, cách giải phóng còn phụ thuộc hợp đồng chính thức của thành phần đó. **Không gọi `release()` mỗi lần recomposition**.

## 10. Đưa custom View vào Compose bằng `AndroidView`

Composable nhận state và callback từ tầng trên:

```kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacyNoteForm(
    state: NoteEditorUiState,
    onDraftChanged: (String, String) -> Unit,
    onSaveClicked: () -> Unit,
    modifier: Modifier = Modifier
) {
    AndroidView(
        modifier = modifier.fillMaxWidth(),
        factory = { context ->
            LegacyNoteEditorView(context)
        },
        onReset = null,
        onRelease = { view ->
            view.release()
        },
        update = { view ->
            view.bind(
                state = state,
                onDraftChanged = onDraftChanged,
                onSaveClicked = onSaveClicked
            )
        }
    )
}
```

Đoạn code sử dụng overload `AndroidView` có `onReset` và `onRelease` trong những phiên bản Compose UI hỗ trợ. Khi `onReset = null`, ta **không bật cơ chế tái sử dụng View** cho các nhóm có khả năng recycle; `onRelease` được gọi khi View bị loại bỏ vĩnh viễn khỏi composition theo hợp đồng API.

Nếu dự án dùng phiên bản Compose UI cũ chưa có các callback này, cần cập nhật dependency tương thích hoặc chọn giải pháp quản lý vòng đời tương ứng, không sao chép overload không tồn tại vào bản thư viện cũ.

### Phân phối trách nhiệm

```text
Compose:
  StateFlow -> Compose State
  modifier = width / padding / scroll parent
  AndroidView.factory -> tạo LegacyNoteEditorView
  AndroidView.update  -> bind(state, callback)
  AndroidView.onRelease -> dọn tài nguyên

Android View:
  EditText, TextWatcher, ViewBinding
  focus, selection, IME và View accessibility

ViewModel:
  dữ liệu bản nháp, validation, trạng thái saving/error
  gọi repository để lưu Room
```

**Không đưa `NavController`, DAO hoặc Worker vào custom View**. View chỉ cần callback dạng `onSaveClicked`; ViewModel/repository sẽ quyết định cách lưu và khi nào được điều hướng.

## 11. ViewModel và StateFlow là nguồn sự thật

Một ViewModel tối giản:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

interface NoteRepository {
    suspend fun save(title: String, body: String)
}

class NoteEditorViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    private val _uiState =
        MutableStateFlow(NoteEditorUiState())

    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun onDraftChanged(title: String, body: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(
                title = title,
                body = body,
                errorMessage = null
            )
        }
    }

    fun save() {
        val current = _uiState.value
        if (current.isSaving || current.title.isBlank()) return

        _uiState.update {
            it.copy(isSaving = true, errorMessage = null)
        }

        viewModelScope.launch {
            try {
                repository.save(
                    title = current.title,
                    body = current.body
                )
                _uiState.update {
                    it.copy(isSaving = false)
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        errorMessage = "Không thể lưu ghi chú"
                    )
                }
            }
        }
    }
}
```

Trong ví dụ này, `NoteRepository.save` là hợp đồng giả định cho thao tác ghi Room. Ứng dụng thực phải triển khai repository/DAO, kiểm tra lỗi dữ liệu và có cách thông báo **lưu thành công**, đồng bộ trạng thái và điều hướng khi cần. Không nên kết luận đã lưu chỉ vì click xảy ra hoặc một coroutine đã được khởi chạy.

### Vì sao ViewModel không giữ `LegacyNoteEditorView`?

Nếu ViewModel giữ instance View/Context của Activity, nó có thể kéo dài vòng đời của UI sau khi Activity được tạo lại, gây rò rỉ hoặc xung đột với cây giao diện mới. ViewModel chỉ giữ **trạng thái và nghiệp vụ**, còn `AndroidView.factory` quản lý instance UI.

Khi hệ thống đổi cấu hình, Activity/Compose có thể tạo lại một Legacy View mới. Nó nhận lại dữ liệu cần hiển thị từ ViewModel/Room, thay vì cố giữ đúng instance EditText cũ.

## 12. Route Compose kết nối ViewModel với form legacy

Dùng `collectAsStateWithLifecycle()` để đọc trạng thái từ ViewModel theo vòng đời màn hình:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorScreen(
        state = state,
        onDraftChanged = viewModel::onDraftChanged,
        onSaveClicked = viewModel::save
    )
}

@Composable
fun NoteEditorScreen(
    state: NoteEditorUiState,
    onDraftChanged: (String, String) -> Unit,
    onSaveClicked: () -> Unit
) {
    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
        ) {
            Text(
                text = "Ghi chú mới",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.padding(16.dp)
            )

            LegacyNoteForm(
                state = state,
                onDraftChanged = onDraftChanged,
                onSaveClicked = onSaveClicked
            )
        }
    }
}
```

Trong một màn hình edge-to-edge có IME, cần bổ sung/chỉnh các insets ở container hoặc vùng có trách nhiệm, ví dụ `imePadding()` và `consumeWindowInsets(innerPadding)` theo cấu trúc thực tế. Ví dụ trên tập trung vào **nối AndroidView với màn hình Compose**; không phải công thức duy nhất cho mọi bàn phím và system bars.

### Điều gì xảy ra sau khi người dùng nhập một ký tự?

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant E as Legacy EditText
    participant W as TextWatcher
    participant V as ViewModel
    participant S as StateFlow
    participant C as Compose AndroidView
    U->>E: Gõ ký tự
    E->>W: afterTextChanged()
    W->>V: onDraftChanged(title, body)
    V->>S: update(copy(...))
    S-->>C: collectAsStateWithLifecycle
    C->>E: update -> bind(state)
    Note over E: Text đã giống state<br/>không gọi setText lặp
```

**Mấu chốt:** chỉ có một chiều ghi dữ liệu nghiệp vụ vào ViewModel. `EditText` phản ánh trạng thái đó và gửi sự kiện thay đổi mới khi người dùng sửa. Việc `update` được gọi lại không nên tạo một “sự kiện người dùng” giả.

## 13. Vòng lặp `setText` – `TextWatcher` – `StateFlow`

Một cách triển khai dễ sai:

```kotlin
// Sai khi không kiểm soát các thay đổi do code gây ra:
AndroidView(
    factory = { context ->
        EditText(context).apply {
            addTextChangedListener {
                viewModel.onTextChanged(it.toString())
            }
        }
    },
    update = { editText ->
        editText.setText(uiState.text)
    }
)
```

Khi `uiState` phát giá trị mới:

1. `update` gọi `setText`.
2. `TextWatcher` chạy dù thay đổi có thể do code.
3. ViewModel nhận callback và phát state mới.
4. `AndroidView` có thể được cập nhật lần nữa.
5. Con trỏ nhảy hoặc các side effect khác bị kích hoạt không cần thiết.

Ngay cả khi `StateFlow` bỏ qua emission “bằng nhau”, không nên coi đó là cơ chế chống mọi side effect. Trong ứng dụng thực, callback còn có thể kích hoạt validation, ghi Room, log hoặc gửi tìm kiếm.

### Nguyên tắc khắc phục

- So sánh `editText.text.toString() != value` trước khi `setText`.
- Phân biệt **cập nhật do model** và **nhập liệu người dùng**, như cờ `applyingModel`.
- Đăng ký listener đúng một lần cho mỗi View instance.
- Cập nhật callback mới nhất mà không gắn nhiều listener.
- Chỉ dùng ViewModel/Repository để thực hiện side effect nghiệp vụ.
- Kiểm thử con trỏ và IME khi state từ Room hoặc server đổi **trong lúc người dùng đang nhập**.

### Đừng ghi đè bản nháp đang sửa bằng dữ liệu đến muộn

Giả sử ViewModel đang tải ghi chú từ Room. Người dùng đã bắt đầu gõ trước khi dữ liệu load xong; một emission Room cũ có thể thay cả title/body trên View, làm mất bản nháp.

Đó là vấn đề **quản lý state và phiên bản dữ liệu**, không chỉ là lỗi interop. Ứng dụng cần:

1. Định nghĩa thời điểm form được phép nhập.
2. Phân biệt baseline đã lưu với draft hiện tại.
3. Không tự lấy mỗi emission Room và áp đè lên draft nếu người dùng đã sửa.
4. Có chính sách xung đột khi đồng bộ cập nhật cùng một bản ghi.
5. Bảo vệ bản nháp trước khi rời màn hình nếu chưa lưu.

Cầu nối `AndroidView` không giải quyết tự động các quyết định này.

## 14. `factory` không đồng nghĩa View được giữ mãi

Một View được tạo ở `factory` thường tồn tại trong thời gian instance `AndroidView` đó được giữ trong composition. Nhưng nó có thể bị giải phóng và tạo lại khi:

- Màn hình rời Navigation back stack.
- Composable bị loại khỏi cây.
- Cấu trúc/key của composition thay đổi khiến instance cũ không còn được giữ.
- Activity/Fragment được tái tạo.
- View nằm trong môi trường tái sử dụng như `LazyColumn` và thư viện có chính sách recycle.

**Không dùng số lần gọi `factory` làm trạng thái nghiệp vụ**. Một Activity mới có thể tạo View mới nhưng vẫn nhận cùng note ID và dữ liệu Room. Nếu View bị tạo lại, phần dữ liệu cần khôi phục nên đến từ ViewModel, `SavedStateHandle` hoặc repository phù hợp.

### Vì sao không giữ View bằng `remember`?

Một mẫu không tốt:

```kotlin
val context = LocalContext.current
val oldView = remember { LegacyNoteEditorView(context) }

AndroidView(
    factory = { oldView }
)
```

View có quan hệ chặt với `Context`, ViewTree owners, parent và lifecycle. Nếu cố giữ nó qua những chỗ không phù hợp, bạn có thể đưa một View đã gắn parent sang container khác, giữ Activity cũ hoặc làm sai state phục hồi. **Ưu tiên tạo View trong `factory`**, còn dữ liệu cần giữ là các giá trị **không phụ thuộc View**.

### Mô hình đúng

```text
Không nên giữ lâu:
  Activity -> LegacyNoteEditorView -> TextWatcher -> lambda / context

Nên giữ:
  ViewModel -> NoteEditorUiState
  Repository / Room -> NoteEntity bền vững
  AndroidView.factory -> instance View khi UI cần
```

## 15. Reuse trong `LazyColumn` với `onReset` và `onRelease`

Nếu nhúng một View cho **mỗi hàng ghi chú** trong một `LazyColumn`, việc tạo/hủy hàng loạt View có thể tốn tài nguyên. Các overload `AndroidView` hiện đại cung cấp:

- `onReset`: cho phép View **đủ điều kiện** được tái sử dụng trong những ngữ cảnh Compose hỗ trợ reuse, ví dụ các nhóm có cấu trúc tương thích trong lazy containers.
- `onRelease`: dọn tài nguyên khi View bị loại bỏ vĩnh viễn, không còn được reuse.

```kotlin
@Composable
fun LegacyNoteRow(
    note: NoteSummary,
    onOpen: (Long) -> Unit
) {
    AndroidView(
        factory = { context ->
            LegacyNoteRowView(context)
        },
        onReset = { row ->
            row.clearTransientState()
        },
        onRelease = { row ->
            row.release()
        },
        update = { row ->
            row.bind(
                note = note,
                onClick = { onOpen(note.id) }
            )
        }
    )
}
```

Ví dụ giả định một `LegacyNoteRowView` hiện có với các hàm `clearTransientState()`, `release()` và `bind(...)`. Nếu class thực của bạn không có các API này, cần bổ sung chúng theo cách quản lý tài nguyên của View, không thể chép nguyên ví dụ rồi biên dịch.

### Những điểm dễ hiểu nhầm

1. `onReset != null` làm AndroidView **đủ điều kiện** để tái sử dụng, không đảm bảo mọi instance sẽ luôn được tái sử dụng.
2. `onReset` có thể xảy ra khi View được chuyển sang trạng thái không hoạt động hoặc chuẩn bị gắn dữ liệu của một vị trí khác; **không được giả định lúc nào nó cũng được theo ngay bởi `update`**.
3. `update` phải **bind đầy đủ dữ liệu của item hiện tại**, không chỉ cập nhật một vài field và để sót màu/selected state của item trước.
4. `onRelease` là kết thúc vòng đời instance theo hợp đồng interop; **không recycle tiếp View đó**.
5. Nếu View không an toàn để reuse vì giữ tài nguyên/lifecycle phức tạp, có thể **không bật onReset** và chấp nhận chi phí tạo mới, hoặc chuyển item đơn giản sang Compose thuần.
6. Với `LazyColumn`, cung cấp **key ổn định** cho mỗi item khi cần để giữ state và tương tác đúng với danh sách thay đổi.

### Đừng mang `EditText` đang focus sang item khác mà không reset

Nếu một hàng chứa EditText và được reuse cho note B sau note A, cần xóa focus, state selection/validation tạm, listener có tham chiếu ID cũ, animation và các dữ liệu View-local liên quan. Chỉ thay text thôi có thể khiến callback gửi thao tác của note B vào ID note A.

Trong một màn hình nhập liệu lớn, đôi khi không nên nhúng cả editor tương tác bên trong một LazyColumn có recycle. Hãy cân nhắc di chuyển chức năng chỉnh sửa sang màn hình riêng hoặc dùng thành phần Compose thuần có chính sách state phù hợp.

## 16. Những trường hợp View có lifecycle riêng

Không phải View nào cũng là `TextView`. Một số View của SDK có vòng đời hoặc tài nguyên riêng:

| Thành phần legacy | Vấn đề thường gặp khi nhúng | Hướng xử lý |
| --- | --- | --- |
| `EditText` | Focus, con trỏ, TextWatcher, IME | State một nguồn, listener ổn định, tránh setText lặp |
| `RecyclerView` | Scroll nested, adapter, recycle | Adapter có lifecycle rõ, cập nhật danh sách theo state |
| `WebView` | JavaScript, điều hướng trang, tài nguyên trình duyệt, bảo mật | Quản lý tải/cleanup theo lifecycle và chính sách WebView |
| Camera/preview View | Camera session/permission, pause/resume | Tuân thủ API lifecycle của thư viện camera |
| Map SDK View | onCreate/onStart/onResume/onPause/onStop/onDestroy tùy SDK | Kết nối chính xác lifecycle owner, không chỉ tạo View |
| Player/Video View | Phát media khi app vào nền, giải phóng decoder | Quản lý vòng đời player, audio focus và release |
| View tùy biến có đăng ký receiver | Có thể giữ Context/Activity sau khi View rời UI | Gỡ receiver/listener ở thời điểm đúng |

`AndroidView` **không tự gọi mọi callback lifecycle đặc thù của SDK**. Nó tạo và đặt View vào Compose; các yêu cầu như `MapView.onStart()` hay camera session phải do code tích hợp xử lý theo tài liệu thư viện cụ thể.

### Gắn lifecycle owner khi cần

Trong Compose Android, có thể lấy lifecycle owner hiện tại qua `LocalLifecycleOwner.current` rồi đăng ký `LifecycleEventObserver` trong `DisposableEffect` để phối hợp một View có yêu cầu lifecycle riêng.

```kotlin
@Composable
fun LifecycleAwareLegacyWidget(
    widget: LegacyMediaView
) {
    val owner = LocalLifecycleOwner.current

    DisposableEffect(owner, widget) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> widget.start()
                Lifecycle.Event.ON_STOP -> widget.stop()
                else -> Unit
            }
        }
        owner.lifecycle.addObserver(observer)

        onDispose {
            owner.lifecycle.removeObserver(observer)
            widget.stop()
        }
    }
}
```

Đây là **mẫu nguyên tắc** giả định `LegacyMediaView` có `start/stop` và đã được tạo trong vòng đời phù hợp. Nếu View được tạo bên trong `AndroidView.factory`, không nên tạo **một instance View thứ hai** chỉ để gọi đoạn mẫu này. Có thể kết hợp View và owner bằng một wrapper có trạng thái/tham chiếu rõ ràng, hoặc quản lý vòng đời ngay trong custom View theo API chính thức của SDK.

Các import gồm `androidx.lifecycle.Lifecycle`, `LifecycleEventObserver`, `LocalLifecycleOwner`, `androidx.compose.runtime.DisposableEffect`. Lưu ý rằng `onDispose` không thay thế mọi thao tác `onDestroy` mà SDK yêu cầu; cần đúng hợp đồng lifecycle cho thành phần đó.

## 17. Focus, bàn phím và window insets

Một `EditText` nằm trong `AndroidView` vẫn dùng hệ thống focus và input method của Android Views. Trong Compose, lớp chứa còn có thể có những `TextField` và thành phần nhận focus của Compose. Bạn cần thử:

- Chạm vào EditText rồi gõ; keyboard hiện đúng.
- Chuyển focus từ TextField Compose sang EditText legacy và ngược lại.
- Nhấn nút Back để đóng bàn phím; không nhầm với rời màn hình.
- Cuộn màn hình khi bàn phím che ô nhập ở cuối.
- Đổi cấu hình, xoay ngang, font scale lớn.
- Dùng TalkBack di chuyển qua cả thành phần Compose và Android Views.

### Phân bổ trách nhiệm IME insets

Ví dụ một container Compose có `Scaffold`:

```kotlin
Scaffold { innerPadding ->
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(innerPadding)
            .consumeWindowInsets(innerPadding)
            .imePadding()
            .verticalScroll(rememberScrollState())
    ) {
        LegacyNoteForm(
            state = state,
            onDraftChanged = onDraftChanged,
            onSaveClicked = onSaveClicked
        )
    }
}
```

Đây là phương án **cho Compose container xử lý IME**. Nếu View cũ hoặc một root Android View khác đã tự thêm padding theo `WindowInsetsCompat.Type.ime()`, phải xác định vùng nào đang được chừa để không **cộng inset hai lần**.

Không hard-code chiều cao bàn phím như 300 dp; tùy loại bàn phím, chế độ ngang và cài đặt hệ thống, chiều cao IME thay đổi.

### Request focus có thể gây hiệu ứng ngoài ý muốn

Không gọi `editText.requestFocus()` vô điều kiện trong `AndroidView.update`: mỗi lần state đổi, View có thể cướp focus từ một ô khác hoặc tự mở bàn phím khi người dùng không yêu cầu.

Chỉ yêu cầu focus khi có **sự kiện rõ ràng** (mở màn hình chỉnh sửa mới, người dùng chọn một field, validation cần chỉ vào lỗi) và tránh lặp mỗi recomposition. Khi cần đồng bộ focus giữa hai hệ, dùng API focus/interop phù hợp với phiên bản Compose và kiểm tra trên thiết bị thật.

## 18. Trạng thái và phục hồi sau đổi cấu hình

Một EditText legacy có thể giữ state nội bộ như selection, cursor và scroll position. Nhưng nếu Compose/AndroidView bị tạo lại, **không nên dựa vào cùng instance View còn tồn tại**.

Hãy phân loại:

| Dữ liệu | Nơi nên thuộc về |
| --- | --- |
| Văn bản bản nháp của người dùng | ViewModel/StateFlow; cân nhắc saved state hoặc Room draft nếu quan trọng |
| Ghi chú đã lưu | Room |
| Trạng thái đồng bộ | Repository/Room, WorkManager theo nghiệp vụ |
| Focus/selection tạm | View/UI state với chính sách khôi phục phù hợp |
| Trạng thái mở menu | State UI cục bộ hoặc ViewModel tùy phạm vi |
| Cấu hình mạng/worker | Không thuộc EditText; quản lý ở data/background layer |

### ViewModel có tồn tại qua process death không?

Không. ViewModel thường được giữ qua một số thay đổi cấu hình trong vòng đời ViewModel owner, nhưng **bị mất khi tiến trình bị hủy**. Với bản nháp quan trọng, chọn chính sách lưu bền vững trong Room hoặc cơ chế autosave. `rememberSaveable`/`SavedStateHandle` chỉ nên giữ state UI nhỏ và phục hồi có điều kiện; không dùng chúng như kho lưu ghi chú dài.

### Không để View tự lưu Room mỗi ký tự nếu chưa có chính sách

Một TextWatcher có thể phát rất nhiều thay đổi. Nếu trong custom View bạn gọi DAO hoặc API trực tiếp cho từng ký tự, sẽ khó kiểm soát debounce, transaction, lỗi và xung đột đồng bộ. Hãy gửi **event thay đổi** lên ViewModel; ViewModel/repository quyết định khi nào ghi bền vững.

## 19. Bố cục cuộn lồng nhau: AndroidView không tự làm mọi thứ đúng

Có thể bạn muốn nhúng `RecyclerView` cũ vào `LazyColumn` hoặc đặt `ScrollView` cũ trong một `Column.verticalScroll()`.

Vấn đề: cả View con và Compose cha đều có thể nhận sự kiện kéo dọc. Nếu cả hai đều muốn cuộn, người dùng có thể gặp hiện tượng giật, đứng cuộn hoặc không đưa được nội dung đến cuối.

### Quy tắc thực hành

1. Tránh đặt **một danh sách lớn cuộn dọc** trong một danh sách Compose cuộn dọc nếu không có nhu cầu thực.
2. Nếu giữ nguyên RecyclerView cũ, cân nhắc cấp cho nó một vùng kích thước **có giới hạn** và để chính RecyclerView quản lý danh sách.
3. Khi tích hợp vào vùng cuộn Compose, kiểm tra hỗ trợ **nested scrolling interop** phù hợp, ví dụ `rememberNestedScrollInteropConnection()` trong những trường hợp View cha/Compose con liên quan đến NestedScrolling.
4. Không sửa bằng cách cấp chiều cao 10.000 dp cho View để tránh cuộn lồng; điều đó làm mất lợi ích tái sử dụng item và tốn bộ nhớ.
5. Với thành phần đơn giản (một TextView, nút hoặc form nhỏ), ưu tiên để Compose container là vùng cuộn chính.

### Một bố cục chủ động chiều cao

```kotlin
Column(Modifier.fillMaxSize()) {
    Text("Danh sách ghi chú")

    AndroidView(
        factory = { context ->
            RecyclerView(context).apply {
                layoutManager = LinearLayoutManager(context)
                adapter = notesAdapter
            }
        },
        modifier = Modifier
            .fillMaxWidth()
            .weight(1f),
        update = { recyclerView ->
            // Adapter nhận dữ liệu từ tầng trên
            // theo API adapter/diff đã thiết kế.
        }
    )
}
```

`notesAdapter` là một adapter được quản lý trong phạm vi phù hợp, không phải biến hệ thống tự cung cấp. Ví dụ chỉ tập trung vào phân bổ **chiều cao còn lại bằng `weight(1f)`**; trong ứng dụng thật cần quản lý adapter/listeners, data submit và giải phóng phù hợp, tránh tạo adapter mới ở mỗi `update`.

## 20. Fragment có thể “đặt vào AndroidView” như một View bình thường không?

**Không nên coi Fragment là View thuần.** Fragment là thành phần có vòng đời, FragmentManager, view lifecycle và back stack riêng. Mặc dù một Fragment có thể tạo View trong `onCreateView()`, không nên:

- Gọi trực tiếp `fragment.onCreateView(...)` để lấy View rồi đưa vào `AndroidView`.
- Tự detach View khỏi Fragment đang hoạt động và gắn vào Compose parent.
- Tự tạo Fragment mới trong mỗi `AndroidView.update`.
- Bỏ qua FragmentManager rồi kỳ vọng lifecycle, saved state và back navigation tự hoạt động.

Nếu vẫn cần **toàn bộ Fragment cũ** trong màn hình Compose, hãy tìm giải pháp interop Fragment do AndroidX hỗ trợ cho phiên bản thư viện đang dùng, ví dụ các API từ `androidx.fragment:fragment-compose`; hoặc giữ Fragment/FragmentContainerView ở cấp Activity/Navigation phù hợp và di trú dần **View bên trong Fragment** trước.

### Ranh giới giữa hai trường hợp

- **Có một custom View nhập liệu độc lập** → `AndroidView` thường phù hợp.
- **Có một Fragment chứa cả navigation, lifecycle và nhiều View** → phải giữ đúng FragmentManager/Fragment lifecycle; `AndroidView` một mình **không thay thế** bộ quản lý Fragment.

Đây là điểm đặc biệt quan trọng trong chương **Fragment và chuyển đổi**. Di trú an toàn không chỉ là làm UI trông giống nhau mà còn giữ đúng back stack, quyền truy cập tài nguyên, lifecycle và phục hồi.

## 21. Kiểm thử một thành phần AndroidView

### 21.1. Kiểm thử theo hướng dữ liệu

Với form ghi chú:

1. Render `NoteEditorUiState(title = "Mua sữa", body = "Hai hộp")`.
2. Xác minh hai EditText legacy hiển thị đúng nội dung.
3. Nhập thêm “Ba hộp” vào EditText.
4. Xác minh callback `onDraftChanged` nhận title/body mới đúng.
5. Cho Compose phát `NoteEditorUiState` mới từ ViewModel.
6. Xác minh View hiện đúng dữ liệu mà **không nhân đôi listener**.
7. Thử lỗi lưu, state disabled và hiển thị thông báo.
8. Xóa khỏi composition; xác minh tài nguyên được dọn khi lifecycle kết thúc.

### 21.2. Compose UI Test cho wrapper

Có thể gắn `testTag` vào AndroidView để kiểm tra vùng composable:

```kotlin
AndroidView(
    factory = { context ->
        LegacyNoteEditorView(context)
    },
    modifier = Modifier
        .fillMaxWidth()
        .testTag("legacy-note-form"),
    update = { view ->
        view.bind(state, onDraftChanged, onSaveClicked)
    }
)
```

Đoạn này minh họa `Modifier.testTag(...)`; khi sử dụng thực tế cần import `androidx.compose.ui.platform.testTag`.

Với Compose UI Test, bạn có thể xác minh node Compose `legacy-note-form` có mặt. Tuy nhiên, các View con `EditText`/`Button` là **Android Views thực**, nên kiểm thử nội dung, focus và thao tác chi tiết có thể phù hợp hơn với **Espresso** hoặc kiểm thử instrumentation có truy cập Android View hierarchy.

Không nên tự kết luận rằng mọi thông tin semantics của View con sẽ luôn được truy cập giống một `TextField` Compose qua `onNodeWithText` trong mọi phiên bản.

### 21.3. Espresso cho EditText legacy

Khi màn hình đang chạy trong Activity instrumentation test:

```kotlin
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.replaceText
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.matcher.ViewMatchers.withText
import org.junit.Test

class LegacyNoteInteropTest {

    @Test
    fun canEditLegacyFieldInsideCompose() {
        onView(withId(R.id.legacy_title_input))
            .perform(replaceText("Mua sữa"))

        onView(withId(R.id.legacy_title_input))
            .check(matches(withText("Mua sữa")))

        onView(withId(R.id.legacy_save_button))
            .perform(click())
    }
}
```

Đây là phần thân test minh họa; test phải dùng `ActivityScenarioRule` hoặc cơ chế tạo Activity phù hợp để hiển thị `NoteEditorRoute`, có fake ViewModel/repository khi cần. `click()` xác minh thao tác nút, không tự chứng minh việc lưu Room thành công; phần đó phải kiểm tra bằng fake repository hoặc integration test.

### 21.4. Đếm số lần callback khi recomposition

Một test quan trọng cho migration:

- Render form với state A.
- Phát nhiều state chỉ đổi trạng thái saving/error rồi quay về bình thường.
- Nhập **một** ký tự vào EditText.
- Xác minh callback xử lý ký tự chỉ chạy **một lần**, không phải nhiều lần tương ứng số lần `update`.
- Xác minh không có nhiều View con/Listener còn sống sau khi đóng và mở lại màn hình.

Nếu test thất bại, hãy kiểm tra callback có được thêm trong `update` hay không, hoặc có listener cũ bị giữ lại khi view bị tạo lại.

## 22. Kiểm thử lifecycle, focus và accessibility

| Kịch bản | Thao tác | Điều cần xác nhận |
| --- | --- | --- |
| Recomposition | Thay `isSaving` nhiều lần | Không tạo lại View tùy ý, không thêm listener trùng |
| Nhập liệu | Gõ và xóa trong `EditText` | TextWatcher phát đúng draft và không có vòng lặp |
| Trạng thái từ Room | ViewModel phát body khác sau load | Bind đúng, không ghi đè draft không hợp lệ |
| Đổi cấu hình | Xoay dọc/ngang | UI nhận lại state hợp lệ, không giữ Activity cũ |
| Rời màn hình | Pop navigation destination | Listener/tài nguyên được dọn đúng vòng đời |
| LazyColumn reuse | Cuộn nhiều item | Không “rò” dữ liệu của item A sang item B |
| Bàn phím | Focus cuối form, mở IME | Có thể cuộn để nhập và nhấn nút Lưu |
| Compose + View focus | Di chuyển giữa hai loại text field | Không cướp focus hoặc mất caret |
| TalkBack | Duyệt form và các nút | Nhãn rõ, thứ tự focus hợp lý, hành động truy cập được |
| Font scale 200% | Phóng to chữ | Không cắt nhãn hoặc ép vùng chạm quá nhỏ |
| Màn hình 320 dp | Tiêu đề/nội dung dài | Không tràn chiều ngang, thao tác còn sử dụng được |
| Không có mạng | Lưu Room và đợi WorkManager | UI phân biệt “Đã lưu cục bộ”/“Chờ đồng bộ” |
| Process death | Hệ thống tạo lại tiến trình | Không kỳ vọng View instance tồn tại, data phục hồi theo chính sách |

### Accessibility không được tự động bảo đảm bởi wrapper

`AndroidView` giúp hiển thị View cũ, nhưng những vấn đề cũ vẫn tồn tại:

- `contentDescription` thiếu hoặc không đúng ngữ nghĩa.
- `labelFor` không được khai báo cho EditText.
- Icon/nút có vùng chạm quá nhỏ.
- Thứ tự focus không hợp lý giữa View và composable.
- Thông báo lỗi chỉ thể hiện bằng màu.
- TalkBack đọc trùng nội dung nếu hai hệ cùng đặt semantics không đúng.

Cần thử **TalkBack thực tế**, không chỉ tin vào màn hình Preview.

## 23. Hiệu năng: khi nào AndroidView có chi phí đáng chú ý?

Mỗi `AndroidView` là một cầu nối giữa hai hệ giao diện. Nó có chi phí tạo Android View, gắn vào hierarchy, đo/bố trí, tương tác và lifecycle. Điều này không đồng nghĩa “AndroidView luôn chậm”, nhưng cũng không nên tạo hàng nghìn instance mà không đo.

Một số dấu hiệu cần tối ưu:

- `factory` tạo View phức tạp quá thường xuyên vì các item có identity không ổn định.
- `update` thực hiện inflate, I/O hoặc thêm listener mỗi lần.
- View cũ tự gọi `requestLayout()` quá nhiều.
- Danh sách chứa rất nhiều AndroidView nặng thay vì dùng Compose tương đương hoặc reuse đúng.
- Có nested scroll không phù hợp, gây giật.
- SDK View giữ camera/media/mạng dù màn hình không còn hoạt động.

### Hướng điều tra

1. Dùng **Layout Inspector** để quan sát cả cấu trúc Compose và Android Views trong phiên bản Android Studio tương ứng.
2. Dùng profiler/frame timeline để kiểm tra jank khi mở, cuộn, nhập và chuyển màn hình.
3. Theo dõi số lần `factory`, `update`, `onReset`, `onRelease` với log debug có giới hạn để hiểu vòng đời thật.
4. Kiểm tra listener count hoặc tài nguyên khi người dùng mở/đóng màn hình nhiều lần.
5. Chỉ thay thế View cũ bằng Compose thuần khi có mục tiêu rõ: giảm chi phí, tăng khả năng truy cập, đơn giản hóa state hay loại bỏ SDK không còn hỗ trợ.

**Không dùng số lần recomposition như thước đo hiệu năng duy nhất.** Một `update` rất nhẹ có thể không đáng kể, trong khi một lần tạo `WebView` hoặc decode bitmap lớn ở main thread có thể tốn nhiều tài nguyên.

## 24. So sánh các chiến lược migration

| Chiến lược | Ưu điểm | Giới hạn | Khi chọn |
| --- | --- | --- | --- |
| Giữ Fragment/XML nguyên trạng | Ít thay đổi, hành vi hiện có ổn định | Khó tận dụng Compose cho UI mới | Màn hình phức tạp cần giữ an toàn trước |
| Compose màn hình + `AndroidView` một custom View | Di trú dần, tái dùng logic View đã kiểm thử | Phải quản lý listener/state/lifecycle giữa hai hệ | View tùy biến hoặc SDK chỉ có View |
| Compose + `AndroidViewBinding` cho XML | Dễ tái dùng layout cũ và binding | Vẫn cần giải quyết sự kiện/cleanup của View | Layout XML hiện có, cần thay ở mức container |
| Fragment/XML + `ComposeView` một phần | Đưa UI Compose mới vào app cũ | Cần quản lý composition theo view lifecycle | Chưa chuyển Navigation toàn màn hình sang Compose |
| Viết lại bằng Compose thuần | State và UI có thể thống nhất hơn | Chi phí viết lại/kiểm thử cao; một số SDK chưa tương thích | Thành phần đơn giản, có lợi ích rõ |
| Nhúng Fragment vào Compose bằng tích hợp chuyên dụng | Giữ FragmentManager/lifecycle đúng cách | Tích hợp phức tạp hơn View thuần | Cần giữ cả Fragment cũ trong giai đoạn chuyển tiếp |

### Thứ tự migration hợp lý

Một tiến trình ít rủi ro:

1. Tách **logic nghiệp vụ khỏi Fragment/View**, chuyển lưu và luồng dữ liệu sang ViewModel/repository.
2. Xác định thành phần nào là **View độc lập** và có thể bọc bằng API `bind(...)`.
3. Dùng `AndroidView` cho thành phần đó trong một màn hình Compose nhỏ.
4. Giữ một nguồn UI state, kiểm thử callback và lifecycle.
5. Thử keyboard, TalkBack, insets, xoay màn hình và process recreation.
6. Chỉ sau khi interop ổn định, chuyển từng thành phần đơn giản sang composable thuần.
7. Giữ chính sách điều hướng/back stack/FragmentManager minh bạch trong suốt quá trình.

## 25. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| View bị tạo lại khi mỗi ký tự được nhập | Tạo View ngoài `factory` hoặc identity composition thay đổi | Khởi tạo trong `factory`, giữ state ở ViewModel |
| Một lần gõ gọi callback nhiều lần | Đăng ký TextWatcher trong `update` | Cài một listener ổn định ở `factory`/custom View |
| Con trỏ nhảy về cuối | Gọi `setText()` vô điều kiện trong update | So sánh text; quản lý selection/IME composition |
| Người dùng vừa gõ thì text cũ từ Room đè lên | Không phân biệt baseline và draft | ViewModel sở hữu draft, không ghi đè tùy tiện |
| Callback dùng tham số cũ | Listener giữ lambda capture từ `factory` | Cập nhật callback mới nhất qua `bind`/state |
| View bị lỗi “already has a parent” | Tái sử dụng cùng View instance đã gắn cha | Tạo View riêng trong factory, không reparent tùy tiện |
| Đóng màn hình vẫn còn listener/receiver | Không dọn khi View hết vòng đời | `onRelease` và lifecycle cleanup phù hợp |
| Item A xuất hiện dữ liệu của item B | Reuse mà chưa reset/bind đủ | `onReset`/`update` phải xử lý toàn bộ state |
| EditText không nhập được | Parent intercept focus/gesture hoặc View bị disable | Kiểm tra focus, inputType, enabled và pointer |
| Bàn phím che nút | Compose/container legacy xử lý insets chưa đúng | Chọn một tầng chừa IME inset, thêm cuộn thích hợp |
| RecyclerView cuộn giật trong Compose scroll | Cuộn lồng cùng hướng không được phối hợp | Giới hạn viewport, dùng nested scrolling interop khi cần |
| TalkBack không đọc nhãn | View cũ thiếu label/semantics | Bổ sung `labelFor`/`contentDescription` và test thật |
| AndroidView không render ở Preview | View/SDK phụ thuộc Activity/services không có trong Preview | Kiểm thử trên emulator/thiết bị, dùng preview fallback |
| Lưu bị trùng sau recomposition | Gọi lưu trong `update` hoặc listener trùng | Gửi sự kiện người dùng lên ViewModel một lần |
| Fragment cũ bị crash khi đưa vào Compose | Coi Fragment như View, bỏ qua FragmentManager | Dùng tích hợp Fragment được hỗ trợ |
| State mất khi đổi cấu hình | Giữ dữ liệu chỉ trong EditText/View instance | ViewModel/saved state/Room theo mức bền vững cần thiết |

## 26. Bài thực hành

### Bài 1 — Phân biệt hai chiều interop

Một ứng dụng đang có toàn bộ màn hình Compose nhưng cần dùng lại bộ chọn ngày được viết dưới dạng Android custom View. Bạn chọn `AndroidView` hay `ComposeView`? Trình bày vai trò của `factory` và `update`.

Một nhóm khác vẫn dùng Fragment với layout XML và chỉ muốn thay khu vực hiển thị thông tin bằng composable mới. Họ nên chọn hướng nào?

### Bài 2 — Sửa code tạo listener trùng

Cho đoạn mã:

```kotlin
AndroidView(
    factory = { EditText(it) },
    update = { editText ->
        editText.addTextChangedListener {
            viewModel.onTextChanged(it.toString())
        }
        editText.setText(uiState.text)
    }
)
```

Hãy xác định **hai vấn đề** và viết lại cấu trúc an toàn: listener ở đâu, cập nhật callback mới nhất bằng cách nào, khi nào gọi `setText`, và làm sao ngăn side effect từ cập nhật model.

### Bài 3 — Suy luận vòng đời

Một `AndroidView` nằm trong màn hình chỉnh sửa ghi chú. Người dùng xoay màn hình, Activity tái tạo. Code cũ đang lưu trực tiếp instance `EditText` trong ViewModel.

Hãy giải thích nguy cơ và thiết kế lại sao cho **dữ liệu ghi chú** vẫn khôi phục được nhưng **View instance** được tạo theo vòng đời UI mới.

### Bài 4 — Reuse một item legacy trong LazyColumn

Một màn hình có 200 ghi chú, mỗi hàng dùng `LegacyNoteRowView`. Người dùng cuộn nhanh, hàng ghi chú 12 hiển thị tạm màu/tiêu đề của ghi chú 4.

Giải thích vì sao cần phân biệt `onReset` và `update`. Hãy liệt kê những trường phải được reset/bind đầy đủ và lý do `onRelease` không được dùng như callback cho mọi lần reuse.

### Bài 5 — Nhập liệu và WorkManager

Người dùng nhập một ghi chú khi ngoại tuyến, rồi bấm Lưu. `EditText` của AndroidView phát callback lên ViewModel.

Hãy mô tả đường đi **View → ViewModel → Room → WorkManager** và nêu rõ tại sao View cũ không nên gọi trực tiếp worker hoặc tự cho rằng “đồng bộ thành công” ngay sau click.

### Bài 6 — Focus và bàn phím

Màn hình Compose có một `TextField` mới ở trên, `EditText` legacy trong `AndroidView` ở dưới. Khi state cập nhật, EditText thường tự giành focus và bàn phím che nút Lưu.

Hãy chỉ ra hai nguyên nhân có thể có trong code interop và đề xuất cách sửa theo tầng **focus** và **insets/scroll**.

### Bài 7 — Kiểm thử hai hệ UI

Thiết kế kịch bản instrumentation test để:

1. Xác nhận EditText legacy hiện state ban đầu.
2. Thay đổi text bằng Espresso.
3. Xác nhận ViewModel nhận đúng sự kiện.
4. Thay đổi state từ ViewModel.
5. Xác nhận giao diện cập nhật nhưng không tạo listener trùng.
6. Rời màn hình và bảo đảm tài nguyên được dọn.

Nêu giới hạn nếu chỉ dùng Compose testTag và không kiểm tra các View con.

### Bài 8 — Không nhầm Fragment với View

Một người học gọi trực tiếp `fragment.onCreateView(...)` rồi đưa View trả về cho `AndroidView.factory` để “nhúng Fragment vào Compose”.

Hãy giải thích vấn đề về FragmentManager, view lifecycle và saved state. Đề xuất hai chiến lược migration đúng hơn nếu cần giữ cả Fragment hoặc chỉ cần một custom View độc lập bên trong nó.

### Tự đối chiếu

**Bài 1:** Compose chứa Views thì dùng `AndroidView`: `factory` tạo View, `update` áp state. Fragment/XML chứa Compose thì dùng `ComposeView` và quản lý composition theo view lifecycle của Fragment.

**Bài 2:** Đăng ký listener trong update gây nhiều listener; gọi `setText` mọi lần có thể gây callback lặp và nhảy con trỏ. Cài listener một lần trong View instance, lưu callback mới nhất qua `bind` hoặc tham chiếu cập nhật, chỉ `setText` nếu khác và chặn callback khi áp model.

**Bài 3:** ViewModel giữ View có thể giữ Activity cũ, gây leak và parent/lifecycle không hợp lệ. Giữ dữ liệu trong `StateFlow`, saved state nhỏ hoặc Room; tạo View mới trong `factory` sau recreation và `update` nhận state.

**Bài 4:** `onReset` dọn state tạm khi reuse, `update` bind đầy đủ note hiện tại, `onRelease` dọn cuối đời View. Xóa focus/selection/animation và callback ID cũ, cập nhật title/color/selected/visibility/ID đúng; `onReset` không bảo đảm được gọi mỗi khi state thay đổi.

**Bài 5:** TextWatcher → ViewModel event → repository ghi Room → outbox/lên lịch WorkManager khi phù hợp. Hiển thị “Đã lưu cục bộ” sau kết quả ghi Room; WorkManager có thể chạy/retry trong nền. Đồng bộ mạng là trạng thái riêng, không phụ thuộc AndroidView còn hiển thị.

**Bài 6:** `requestFocus()` trong `update` hoặc `setText()` vô điều kiện có thể gây focus/caret bất thường; yêu cầu focus theo sự kiện, không theo recomposition. Thêm IME inset và vùng cuộn ở tầng chịu trách nhiệm, tránh hai hệ cùng cộng padding.

**Bài 7:** Compose testTag chứng minh wrapper Compose có mặt, không thay thế kiểm tra mọi EditText Android Views. Espresso có thể dùng `withId` và `replaceText`; fake ViewModel/repository và đếm callback giúp phát hiện listener nhân đôi. Kiểm tra cleanup sau pop navigation.

**Bài 8:** Fragment có FragmentManager, lifecycle và back stack, không thể được tái tạo bằng cách lấy View trực tiếp. Dùng integration Fragment được AndroidX hỗ trợ nếu giữ cả Fragment; hoặc trích xuất View custom độc lập, đưa View mới qua `AndroidView` và chuyển state vào ViewModel.

## 27. Ghi nhớ

**`AndroidView` cho phép đặt một Android View hiện có trong giao diện Jetpack Compose.** Dùng **`factory` để tạo View**, **`update` để áp trạng thái Compose**, và các hook vòng đời như **`onReset`/`onRelease`** khi phiên bản thư viện và ngữ cảnh phù hợp. Tránh tạo lại View hoặc đăng ký `TextWatcher` mỗi recomposition, không gọi `setText` vô điều kiện và không lưu instance View trong ViewModel.

Trong ứng dụng Android dùng **Kotlin, Compose, ViewModel/StateFlow, Room và WorkManager**, phần Views cũ chỉ là **giao diện và nơi phát sự kiện**; dữ liệu bền vững, việc lưu và đồng bộ thuộc các tầng kiến trúc tương ứng. Khi chuyển dần từ Fragment/XML sang Compose, hãy kiểm tra **lifecycle, focus, IME, accessibility, cuộn lồng nhau, khả năng reuse và hiệu năng** trên thiết bị thật. Di trú an toàn là giữ nguyên ý nghĩa dữ liệu và trải nghiệm người dùng trong khi từng phần giao diện được thay thế có kiểm soát.
