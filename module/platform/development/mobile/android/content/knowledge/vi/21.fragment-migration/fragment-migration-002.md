# Giải phóng binding và observer khi View bị hủy

> **Chương:** Fragment và chuyển đổi  
> **Ngữ cảnh:** Ứng dụng Android dùng Kotlin có thể đang chuyển dần từ Fragment/XML sang Jetpack Compose. Trong quá trình đó, một màn hình ghi chú vẫn sử dụng ViewBinding, ViewModel và Room/Flow. Khi điều hướng, Android có thể hủy **View của Fragment** nhưng giữ **đối tượng Fragment**. Nếu binding hoặc observer tiếp tục giữ View cũ, ứng dụng có nguy cơ rò rỉ bộ nhớ, cập nhật giao diện đã bị hủy hoặc đăng ký callback trùng lặp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vòng đời của **Fragment** và **View thuộc Fragment**, kể cả khi Fragment nằm trong back stack.
2. Tạo ViewBinding trong **onViewCreated()**, giải phóng đúng thời điểm **onDestroyView()**.
3. Dùng **LiveData.observe(viewLifecycleOwner)** để tự động gỡ observer cập nhật View.
4. Thu thập **StateFlow/Flow** bằng **viewLifecycleOwner.lifecycleScope** kết hợp **repeatOnLifecycle(STARTED)**.
5. Dọn TextWatcher, RecyclerView listener, adapter và callback đăng ký thủ công khi View kết thúc.
6. Nhận diện các lỗi do **observe(this)**, **Fragment.lifecycleScope**, **observeForever** và tham chiếu binding còn sót.
7. Tích hợp **ComposeView** đúng vòng đời khi chuyển đổi dần sang Compose.
8. Kiểm thử việc tạo lại View, đổi cấu hình và nhận dữ liệu từ Room/Flow khi Fragment không hiển thị.

**Tình huống:** Người dùng nhập bản nháp trong Fragment A, mở Fragment B và quay lại. Fragment A có thể vẫn còn trong back stack nhưng View A1 đã bị hủy. Khi quay lại, View A2 phải nhận state hiện tại từ ViewModel mà không cần giữ binding hay observer của A1.

## 2. Fragment và View có vòng đời khác nhau

Fragment có lifecycle riêng. View do Fragment tạo ra lại có một LifecycleOwner riêng, được truy cập qua **viewLifecycleOwner** sau khi View đã tồn tại.

~~~text
Fragment A hiển thị
    │
    ├── onCreate()
    ├── onCreateView() / onViewCreated()
    │       └── View A1 + ViewLifecycleOwner A1
    ├── onStart() / onResume()
    │
Chuyển sang Fragment B, giữ A trong back stack
    │
    ├── Fragment A dừng hiển thị
    ├── onDestroyView()
    │       └── View A1 và ViewLifecycleOwner A1 kết thúc
    │       └── Fragment A vẫn có thể còn tồn tại
    │
Quay về Fragment A
    │
    ├── onCreateView() / onViewCreated()
    │       └── View A2 + ViewLifecycleOwner A2 mới
    └── onStart() / onResume()
~~~

Đây là kịch bản phổ biến khi thao tác FragmentManager **replace + addToBackStack**. Không phải kiểu chuyển màn hình nào cũng hủy View: một Fragment chỉ bị **hide()** có thể giữ nguyên View. Vì vậy, khi kiểm thử, phải kiểm tra thực tế **onDestroyView()** có xảy ra.

| Đối tượng | Vòng đời sở hữu | Trách nhiệm |
| --- | --- | --- |
| **Fragment** | Có thể sống trước/sau nhiều lần tạo View. | Điều phối giao diện, tham chiếu ViewModel, nhận điều hướng. |
| **View và ViewBinding** | Chỉ từ lúc View được tạo đến khi bị hủy. | Hiển thị TextView, EditText, RecyclerView và thao tác tương tác. |
| **viewLifecycleOwner** | Riêng cho View hiện tại, thay mới khi View được tạo lại. | Là owner cho observer và coroutine cập nhật View. |
| **ViewModel** | Theo scope Fragment/Activity/NavGraph; có thể sống qua thay đổi cấu hình. | Giữ UI state, xử lý sự kiện, gọi repository; không giữ View. |
| **Room/Repository** | Độc lập với View. | Lưu dữ liệu bền vững và cung cấp Flow. |
| **WorkManager** | Công việc nền độc lập với màn hình. | Đồng bộ theo điều kiện; không cập nhật một View đã bị hủy. |

**Nguyên tắc cốt lõi:** ViewModel sống lâu hơn một lần tạo View không có nghĩa ViewBinding cũng được phép sống lâu như ViewModel.

## 3. Vì sao giữ binding cũ có thể gây lỗi?

Một cách viết dễ mắc lỗi:

~~~kotlin
class IncorrectNoteFragment : Fragment(R.layout.fragment_note_editor) {
    private lateinit var binding: FragmentNoteEditorBinding

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        binding = FragmentNoteEditorBinding.bind(view)
    }

    // Không giải phóng binding khi View bị hủy.
}
~~~

ViewBinding giữ root View và các View con. Nếu Fragment vẫn ở back stack sau **onDestroyView()**, trường binding vẫn giữ toàn bộ cây View cũ. Các View có thể giữ Context, listener, adapter hoặc tài nguyên đồ họa liên quan.

Hậu quả có thể là:

- View cũ không được giải phóng khi cần.
- Observer của lần hiển thị trước vẫn cố cập nhật TextView cũ.
- Mỗi lần quay về lại thêm observer mới, khiến một thay đổi state kích hoạt nhiều callback.
- Nội dung hiển thị sai hoặc lỗi khi truy cập View ngoài thời gian nó tồn tại.
- Bộ nhớ tăng theo số lần chuyển màn hình dù người dùng chỉ đang xem một màn hình.

**Không sửa lỗi bằng cách bắt mọi Exception rồi bỏ qua.** Cần điều chỉnh chủ sở hữu observer và thời điểm giải phóng tham chiếu.

## 4. Mẫu ViewBinding an toàn

~~~kotlin
class NoteEditorFragment : Fragment(R.layout.fragment_note_editor) {
    private var _binding: FragmentNoteEditorBinding? = null

    private val binding: FragmentNoteEditorBinding
        get() = requireNotNull(_binding) {
            "Không được truy cập binding ngoài vòng đời View"
        }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNoteEditorBinding.bind(view)

        binding.saveButton.setOnClickListener {
            // Gửi sự kiện về ViewModel.
        }
    }

    override fun onDestroyView() {
        binding.saveButton.setOnClickListener(null)
        _binding = null
        super.onDestroyView()
    }
}
~~~

**_binding** là biến nullable được gán cho mỗi View mới. Thuộc tính **binding** giúp code trong lúc View còn sống dễ đọc và báo lỗi rõ khi bị dùng sai. Ở **onDestroyView()**, loại bỏ listener cần dọn rồi đặt **_binding = null** để Fragment không giữ View cũ.

**Không dùng lazy theo Fragment** để giữ ViewBinding, vì lazy chỉ khởi tạo một lần trong vòng đời đối tượng Fragment và không tự biết khi View đã được tạo lại.

Nếu callback bất đồng bộ có thể chạy lúc View vừa bị hủy, đừng dựa vào việc **binding getter** ném lỗi làm cơ chế điều khiển. Hãy chọn API theo lifecycle và, khi thực sự cần, lấy binding an toàn bằng **_binding ?: return** trong callback.

### ViewBinding khác với DataBinding

Với DataBinding cũ, có thể đặt **binding.lifecycleOwner = viewLifecycleOwner** cho LiveData được dùng trong XML. Nhưng Fragment vẫn phải giải phóng tham chiếu binding ở onDestroyView. DataBinding quan sát đúng lifecycle **không tự chứng minh** rằng một trường binding trong Fragment đã được giải phóng.

## 5. LiveData: dùng viewLifecycleOwner, không dùng Fragment làm owner của View

Khi màn hình còn dùng LiveData, cách thông dụng là:

~~~kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteEditorBinding.bind(view)

    viewModel.noteUiState.observe(viewLifecycleOwner) { state ->
        binding.statusText.text = state.status
    }
}
~~~

LiveData quản lý observer theo owner. Khi **ViewLifecycleOwner** đạt **DESTROYED**, observer được tự gỡ. Khi Fragment tạo View mới, observer mới sẽ được đăng ký vào owner mới.

| Cách đăng ký | Hệ quả khi View bị hủy | Khuyến nghị |
| --- | --- | --- |
| **observe(viewLifecycleOwner)** | Tự gỡ observer khi lifecycle của View bị hủy. | Dùng để cập nhật View trong Fragment. |
| **observe(this)** trong onViewCreated | Observer gắn với Fragment, có thể sống qua việc hủy View và bị đăng ký trùng ở lần tạo mới. | Tránh khi callback truy cập binding/View. |
| **observeForever(observer)** | Không được tự gỡ theo vòng đời View/Fragment. | Phải gọi removeObserver bằng đúng instance đã đăng ký. |

### Lỗi đăng ký với this

~~~kotlin
// Không nên làm trong onViewCreated:
viewModel.noteUiState.observe(this) { state ->
    binding.statusText.text = state.status
}
~~~

Fragment có thể gọi onViewCreated nhiều lần nhưng vẫn là cùng owner **this**. Observer cũ tồn tại tới khi Fragment bị hủy, không phải khi View của nó bị hủy. Khi View mới tạo, thêm một observer nữa là nguồn callback trùng.

**Không cần removeObservers(viewLifecycleOwner) thủ công** với observer đã đăng ký đúng owner; LiveData tự xử lý việc đó. Nếu dùng **observeForever**, phải giữ reference observer và chủ động unregister theo phạm vi trách nhiệm.

## 6. StateFlow/Flow: thu thập theo vòng đời View

Trong một ứng dụng Room → Repository Flow → ViewModel StateFlow, nguồn dữ liệu có thể tiếp tục đổi khi Fragment không nhìn thấy. Điều nguy hiểm là **collector** còn chạy và cập nhật View đã bị hủy.

### Mẫu không phù hợp

~~~kotlin
// Scope thuộc Fragment, có thể sống lâu hơn View.
lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        binding.statusText.text = state.status
    }
}
~~~

### Mẫu nên dùng

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteEditorBinding.bind(view)

    val owner = viewLifecycleOwner
    owner.lifecycleScope.launch {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.uiState.collect { state ->
                render(state)
            }
        }
    }
}
~~~

**owner.lifecycleScope** bị hủy khi ViewLifecycleOwner bị hủy. **repeatOnLifecycle(STARTED)** bắt đầu thu thập khi View đạt STARTED, hủy phần thu thập khi xuống dưới STARTED rồi khởi chạy lại khi View bắt đầu lần nữa.

StateFlow giữ giá trị hiện tại nên khi View mới đăng ký collector, nó nhận state mới nhất để dựng UI. Không cần để collector cũ giữ View cũ chỉ để “không bỏ lỡ dữ liệu”.

**Lưu ý:** repeatOnLifecycle là hàm suspend, cần gọi từ coroutine như ví dụ. **collectLatest** có thể hữu ích nếu xử lý mỗi giá trị là công việc suspend hủy được, nhưng không thay thế việc gắn collector vào đúng vòng đời.

## 7. Ví dụ thực hành: màn hình ghi chú XML + ViewBinding + StateFlow

Ví dụ có một EditText, một nút Lưu và dòng trạng thái. Mục tiêu chính là quản lý vòng đời View, không phải xây dựng đầy đủ ứng dụng sổ tay. ViewModel trong demo chỉ giữ state trong bộ nhớ; phần lưu bền vững vào Room được giải thích ở mục sau.

### 7.1. Bật ViewBinding

Trong khối android của build.gradle.kts ở module ứng dụng:

~~~kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
~~~

Đây chỉ là phần cấu hình liên quan; dự án còn cần các dependency AndroidX Fragment, Lifecycle ViewModel/Runtime KTX và Kotlin Coroutines phù hợp. Khi bật ViewBinding, Gradle sẽ sinh lớp **FragmentNoteEditorBinding** dựa trên tên layout.

### 7.2. Layout XML: res/layout/fragment_note_editor.xml

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Chỉnh sửa ghi chú"
        android:textSize="22sp" />

    <EditText
        android:id="@+id/draftInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="Nội dung ghi chú"
        android:inputType="textMultiLine"
        android:minLines="4" />

    <Button
        android:id="@+id/saveButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Lưu bản nháp" />

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Chưa lưu" />
</LinearLayout>
~~~

Đây là layout học tập tối giản. Khi phát triển thật, hãy dùng hệ thống theme Material phù hợp, đưa chuỗi giao diện vào resources để bản địa hóa và kiểm tra khả năng tiếp cận.

### 7.3. ViewModel không giữ binding hoặc View

~~~kotlin
package com.example.fragmentmigration

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class NoteEditorUiState(
    val draft: String = "",
    val status: String = "Chưa lưu"
)

class NoteEditorViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(NoteEditorUiState())
    val uiState: StateFlow<NoteEditorUiState> = _uiState.asStateFlow()

    fun updateDraft(text: String) {
        _uiState.update { current ->
            if (current.draft == text) current
            else current.copy(
                draft = text,
                status = "Bản nháp đang chỉnh sửa"
            )
        }
    }

    fun saveDemo() {
        _uiState.update {
            it.copy(status = "Đã nhận yêu cầu lưu (demo, chưa ghi Room)")
        }
    }
}
~~~

ViewModel chỉ quản lý **String/UI state**, không giữ Fragment, Activity, Context của Activity, TextView, binding hoặc ViewLifecycleOwner. Sau khi View bị hủy, ViewModel vẫn có thể giữ bản nháp trong phạm vi của nó; nhưng không được coi là kho dữ liệu bền vững khi tiến trình kết thúc.

### 7.4. Fragment quản lý đúng binding, TextWatcher và Flow

~~~kotlin
package com.example.fragmentmigration

import android.os.Bundle
import android.text.TextWatcher
import android.view.View
import androidx.core.widget.doAfterTextChanged
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.example.fragmentmigration.databinding.FragmentNoteEditorBinding
import kotlinx.coroutines.launch

class NoteEditorFragment : Fragment(R.layout.fragment_note_editor) {

    private var _binding: FragmentNoteEditorBinding? = null

    private val binding: FragmentNoteEditorBinding
        get() = requireNotNull(_binding) {
            "Binding không hợp lệ sau khi View đã bị hủy"
        }

    private val viewModel: NoteEditorViewModel by viewModels()
    private var draftWatcher: TextWatcher? = null

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNoteEditorBinding.bind(view)

        draftWatcher = binding.draftInput.doAfterTextChanged { editable ->
            viewModel.updateDraft(editable?.toString().orEmpty())
        }

        binding.saveButton.setOnClickListener {
            viewModel.saveDemo()
        }

        val owner = viewLifecycleOwner
        owner.lifecycleScope.launch {
            owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    render(state)
                }
            }
        }
    }

    private fun render(state: NoteEditorUiState) {
        val currentBinding = _binding ?: return
        val currentText =
            currentBinding.draftInput.text?.toString().orEmpty()

        if (currentText != state.draft) {
            currentBinding.draftInput.setText(state.draft)
            currentBinding.draftInput.setSelection(
                currentBinding.draftInput.text?.length ?: 0
            )
        }

        currentBinding.statusText.text = state.status
    }

    override fun onDestroyView() {
        val currentBinding = _binding
        if (currentBinding != null) {
            draftWatcher?.let { watcher ->
                currentBinding.draftInput.removeTextChangedListener(watcher)
            }
            currentBinding.saveButton.setOnClickListener(null)
        }
        draftWatcher = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

Đặt Fragment này vào FragmentContainerView hoặc NavHostFragment của một Activity. Khi View A1 bị hủy, **onDestroyView()** giải phóng binding và TextWatcher; collector gắn với ViewLifecycleOwner A1 cũng bị hủy. Khi View A2 được tạo lại, collector mới nhận state hiện tại từ ViewModel.

Đoạn **render()** kiểm tra dữ liệu trước khi setText để tránh cập nhật lại EditText và dịch chuyển con trỏ không cần thiết sau mỗi lần StateFlow phát. **saveDemo()** không lưu Room, vì vậy trạng thái “Đã nhận yêu cầu” không được quảng bá là bản nháp đã lưu bền vững.

### 7.5. Vì sao không bị nhân đôi callback sau khi quay lại?

Với một View và owner cụ thể:

- TextWatcher được đăng ký ở **onViewCreated()** và gỡ bằng đúng instance tại **onDestroyView()**.
- Collector được khởi chạy qua **owner.lifecycleScope**. Khi lifecycle của View bị hủy, scope bị hủy, chứ không chờ Fragment bị hủy.
- **repeatOnLifecycle(STARTED)** chỉ cho collector hoạt động khi View ở trạng thái phù hợp, và ngừng thu thập khi View dừng.
- **_binding = null** làm Fragment không còn giữ View cũ khi việc thu thập đã dừng.
- Một lần **onViewCreated()** mới tạo binding, listener và collector mới cho chính View mới.

**ViewModel sống qua thay đổi cấu hình không phải lỗi**; đó là cách state được khôi phục trong trường hợp thích hợp. Lỗi xảy ra khi ViewModel hoặc observer giữ reference tới **View cũ**.

### 7.6. Lưu ý về onDestroyView và super

Trong ví dụ, listener được dọn và binding được đặt null trước lời gọi **super.onDestroyView()**. Một số mẫu code khác gọi super trước rồi đặt binding null. Yêu cầu không đổi là **giải phóng reference đúng lúc View bị hủy** và không truy cập binding nữa sau cleanup. Nếu bạn có thư viện cần unregister theo một thứ tự cụ thể, hãy tôn trọng hợp đồng của thư viện đó và không gọi code cập nhật UI sau khi binding đã bị xóa.

## 8. Các loại observer và tài nguyên khác cần dọn

Không phải tất cả cơ chế quan sát đều tự quản lý vòng đời. Hãy ghi rõ **ai đăng ký**, **ai sở hữu** và **ai gỡ**.

| Tài nguyên | Nơi thường đăng ký | Cách dọn phù hợp |
| --- | --- | --- |
| **LiveData.observe(viewLifecycleOwner)** | Trong onViewCreated | LiveData tự gỡ observer khi ViewLifecycleOwner DESTROYED. |
| **Flow collector trong viewLifecycleOwner.lifecycleScope** | Trong onViewCreated | Scope bị hủy khi View bị hủy; repeatOnLifecycle điều khiển STARTED/STOPPED. |
| **TextWatcher** trên EditText | Trong onViewCreated | removeTextChangedListener với cùng watcher instance. |
| **RecyclerView.OnScrollListener** | Khi cấu hình danh sách | removeOnScrollListener với listener đã đăng ký. |
| **ClickListener** chỉ nằm trên View bị giải phóng | Khi cấu hình nút | Thường biến mất cùng View nếu không có holder ngoài; dọn rõ khi tham chiếu còn có thể bị giữ. |
| **RecyclerView.Adapter** và callback liên quan | Khi gắn RecyclerView | Cân nhắc detach adapter và giải phóng các tham chiếu adapter/view thuộc lần tạo View. |
| **observeForever(observer)** | Khi cần observer không có owner | Gọi removeObserver bằng đúng observer; không tự được gỡ. |
| **Listener của SDK/service/singleton** | Đăng ký cho màn hình đang hiển thị | Unregister tại thời điểm kết thúc vòng đời đăng ký, thường onDestroyView nếu callback cập nhật View. |
| **Runnable, Handler, timer** giữ View | Khi bắt đầu công việc bất đồng bộ | Hủy callback, hoặc chuyển sang coroutine thuộc ViewLifecycleOwner. |
| **Animator** giữ View hoặc callback | Khi chạy animation trên View | Dừng/cancel theo đúng hợp đồng nếu animation còn giữ View sau lúc màn hình đóng. |

### 8.1. RecyclerView có cần đặt adapter = null?

Nếu Fragment giữ adapter trong một trường, adapter có thể gián tiếp giữ observer hoặc các tham chiếu đến RecyclerView/ViewHolder. Một chiến lược rõ ràng khi View bị hủy là detach adapter và bỏ trường reference được sở hữu bởi View:

~~~kotlin
private var notesAdapter: NotesAdapter? = null

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNotesBinding.bind(view)

    val adapter = NotesAdapter()
    notesAdapter = adapter
    binding.notesRecyclerView.adapter = adapter
}

override fun onDestroyView() {
    _binding?.notesRecyclerView?.adapter = null
    notesAdapter = null
    _binding = null
    super.onDestroyView()
}
~~~

Đây là ví dụ **riêng** cho một Fragment danh sách, giả định **FragmentNotesBinding** và **NotesAdapter** đã được định nghĩa. Nó không dùng chung XML với màn hình EditText mục 7.

**Không phải mọi adapter đều bắt buộc được tạo lại**, và detach adapter không tự động gỡ mọi callback đến SDK ngoài. Hãy kiểm tra xem adapter có được giữ ngoài View tree hay không, có lifecycle riêng không và có giữ ViewHolder/Context không. Dọn những tài nguyên mà Fragment thật sự sở hữu.

### 8.2. Listener đăng ký ở bên ngoài View

Một API không nhận LifecycleOwner có thể yêu cầu:

~~~kotlin
// Minh họa API giả định: source.addListener/removeListener.
private val externalListener = object : ExternalListener {
    override fun onUpdate(text: String) {
        _binding?.statusText?.text = text
    }
}

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteEditorBinding.bind(view)
    source.addListener(externalListener)
}

override fun onDestroyView() {
    source.removeListener(externalListener)
    _binding = null
    super.onDestroyView()
}
~~~

**ExternalListener** và **source** chỉ là các kiểu giả định, không phải Android API sẵn có. Lưu chính instance listener để gỡ đúng instance; tạo một lambda mới trong removeListener sẽ không chắc khớp callback đã thêm.

Nếu API có thể gọi callback từ thread nền, hãy xử lý cập nhật UI trên main thread theo quy tắc của Android, đồng thời xác định rõ việc unregister có đợi callback đang chạy kết thúc hay không. Chỉ kiểm tra **_binding != null** không bảo đảm an toàn trước mọi race giữa luồng nền và lúc hủy View.

### 8.3. Listener ở Fragment scope có thể là đúng khi nào?

Một observer chỉ xử lý **dữ liệu nghiệp vụ** mà không tham chiếu View, chẳng hạn cập nhật repository hay state của một thành phần có lifecycle Fragment, có thể được sở hữu bởi Fragment nếu thiết kế thật sự đòi hỏi. Nhưng nếu mục đích là **vẽ UI**, phạm vi mặc định nên là ViewLifecycleOwner.

Đừng chuyển mọi listener sang **onDestroy()** theo thói quen. Mỗi lần quyết định cleanup, hãy hỏi: **tài nguyên này có thuộc về View hiện tại không?** Nếu có, onDestroyView thường là ranh giới đúng.

## 9. Lifecycle, callback và những lỗi do bất đồng bộ

### 9.1. Coroutine thuộc Fragment và coroutine thuộc View khác nhau

~~~text
Fragment.lifecycleScope
   └── Có thể sống khi Fragment còn trong back stack
         └── Không thích hợp để liên tục cập nhật View đã bị hủy

viewLifecycleOwner.lifecycleScope
   └── Kết thúc theo View hiện tại
         └── Phù hợp để cập nhật UI thuộc View đó

ViewModel.viewModelScope
   └── Sống theo ViewModel
         └── Phù hợp với nghiệp vụ, repository và state;
             không nên giữ tham chiếu trực tiếp tới View
~~~

Với thao tác lưu ghi chú, ViewModel có thể tiếp tục xử lý save trong **viewModelScope** khi View đang được tái tạo. Khi View mới bắt đầu thu thập, nó nhận state kết quả. Nếu bạn khởi chạy thao tác lưu quan trọng chỉ trong **viewLifecycleOwner.lifecycleScope**, việc hủy View có thể hủy luôn thao tác đang chạy; cần phân biệt **công việc nghiệp vụ** và **công việc trình bày**.

### 9.2. Không tự lưu dữ liệu khi render được gọi

Sai lầm khác là gọi repository mỗi khi collector nhận state:

~~~kotlin
viewModel.uiState.collect { state ->
    binding.statusText.text = state.status
    repository.saveDraft(state.draft) // Không nên ở render UI.
}
~~~

StateFlow có thể phát lại giá trị khi View mới bắt đầu thu thập; hành vi đó đúng với việc vẽ UI nhưng có thể gây ghi trùng nếu gắn một side effect nghiệp vụ vào render.

Hãy để sự kiện người dùng đi vào ViewModel, và ViewModel/repository quyết định quy tắc lưu nháp, debounce, lỗi và kết quả. Collector trong Fragment chỉ dựng giao diện từ state.

### 9.3. LiveData và Flow có tự xử lý event một lần không?

Không. Các API trên giúp **quan sát dữ liệu theo lifecycle**, không tự bảo đảm một sự kiện UI như Snackbar chỉ hiển thị một lần. Nếu StateFlow giữ **status = Success**, View mới nhận giá trị Success là đúng; đừng biến mỗi lần render thành một lệnh phát Snackbar mới.

Với thông báo ngắn hạn, chọn mô hình event theo chính sách hiển thị phù hợp; với kết quả nghiệp vụ quan trọng, giữ trạng thái có thể đọc lại. Đó là vấn đề khác với rò rỉ ViewBinding, dù cả hai đều lộ rõ khi xoay hoặc điều hướng.

### 9.4. Đừng nuốt CancellationException

Một collector trong repeatOnLifecycle sẽ bị hủy khi View xuống dưới STARTED hoặc bị hủy hẳn. Nếu có code xử lý lỗi trong coroutine, đừng bắt mọi ngoại lệ rồi nuốt luôn **CancellationException**, vì làm vậy có thể phá cơ chế hủy cấu trúc của coroutine.

~~~kotlin
// Minh họa ranh giới xử lý lỗi ở tầng thích hợp:
try {
    repository.refreshNotes()
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: IOException) {
    // Chuyển thành UI state lỗi có thể thử lại.
}
~~~

Đây là đoạn xử lý lỗi minh họa, không phải vị trí bắt buộc đặt trong Fragment. Với ứng dụng thực tế, trách nhiệm gọi repository thường nằm trong ViewModel và cần import loại ngoại lệ, API repository phù hợp.

## 10. Chuyển đổi từng phần sang ComposeView

Ứng dụng đang chuyển từ Fragment/XML sang Compose có ba lựa chọn phổ biến:

1. **Fragment + XML + ViewBinding:** duy trì mẫu onDestroyView và observer theo viewLifecycleOwner.
2. **Fragment + ComposeView:** giữ Fragment làm nơi chứa, nhưng composition của Compose phải được hủy theo vòng đời View tree.
3. **Màn hình Compose hoàn toàn:** thu thập ViewModel state trong composable theo lifecycle, không còn ViewBinding của màn hình đó.

### 10.1. ComposeView nằm trong Fragment XML

Giả sử layout có một **ComposeView** tên **composePanel**, hãy cấu hình chiến lược:

~~~kotlin
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.lifecycle.compose.collectAsStateWithLifecycle

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentHybridBinding.bind(view)

    binding.composePanel.setViewCompositionStrategy(
        ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
    )

    binding.composePanel.setContent {
        val state by viewModel.uiState.collectAsStateWithLifecycle()
        NoteEditorContent(
            state = state,
            onDraftChanged = viewModel::updateDraft,
            onSave = viewModel::saveDemo
        )
    }
}

override fun onDestroyView() {
    _binding = null
    super.onDestroyView()
}
~~~

Đây là đoạn minh họa **cho một Fragment lai khác**, giả định lớp **FragmentHybridBinding** được sinh từ XML chứa ComposeView và composable **NoteEditorContent** có ba tham số tương ứng đã được định nghĩa. Nó không thể thay trực tiếp vào ví dụ Fragment XML mục 7 mà không chuẩn bị layout và composable.

**DisposeOnViewTreeLifecycleDestroyed** gắn việc dispose composition với LifecycleOwner của View tree. Với ComposeView được đặt trong Fragment, đây thường là lựa chọn phù hợp vì composition không nên giữ UI sau khi View đã bị hủy.

Trong nội dung Compose, **collectAsStateWithLifecycle()** đảm nhiệm collection theo lifecycle. Không cần đồng thời tự viết thêm một observer Flow bên ngoài Compose chỉ để cập nhật cùng state. Nếu Fragment vẫn có các TextView XML, các observer cập nhật TextView đó vẫn phải theo **viewLifecycleOwner**.

### 10.2. Màn hình Compose hoàn toàn

~~~kotlin
@Composable
fun NoteEditorRoute(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorContent(
        state = state,
        onDraftChanged = viewModel::updateDraft,
        onSave = viewModel::saveDemo
    )
}
~~~

Trong một màn hình đã chuyển sang Compose, trách nhiệm quản lý ViewBinding biến mất, nhưng trách nhiệm **lifecycle, state và cleanup của hiệu ứng** không biến mất. ViewModel vẫn không được giữ View hoặc Context của Activity.

### 10.3. Có phải gọi disposeComposition() trong onDestroyView?

Nếu ComposeView đã dùng **DisposeOnViewTreeLifecycleDestroyed**, composition được dispose theo vòng đời View tree. Không cần gọi disposeComposition() thủ công chỉ để “cho chắc” trong mọi Fragment. Nếu dự án dùng chiến lược khác vì một lý do đặc biệt, hãy hiểu rõ ai sở hữu việc dispose và kiểm tra tránh thực hiện sai thời điểm.

## 11. Liên hệ với Room, Flow và WorkManager

Trong ứng dụng ghi chú có dữ liệu thực, luồng dữ liệu nên nằm ngoài View:

~~~text
Người dùng sửa ghi chú
        │
        ▼
Fragment/Compose gửi sự kiện
        │
        ▼
ViewModel
        │
        ▼
Repository ↔ Room
        │
        ▼
Flow<List<Note>> hoặc Flow<Note?>
        │
        ▼
ViewModel StateFlow<NoteUiState>
        │
        ├── View A1 đang STARTED → cập nhật UI A1
        │
        ├── View A1 bị hủy → collector A1 kết thúc
        │
        └── View A2 được tạo → collector A2 nhận state mới

WorkManager đồng bộ khi có mạng → ghi Room → Flow phát dữ liệu mới
~~~

**Room không phụ thuộc vào ViewLifecycleOwner.** Nếu WorkManager tải thêm ghi chú trong lúc Fragment ở back stack, Room vẫn cập nhật theo hợp đồng giao dịch. Khi quay về, collector của View mới có thể nhận giá trị hiện tại mà không cần giữ RecyclerView cũ.

### Nên để trạng thái nào ở ViewModel?

| Thông tin | Vị trí nên cân nhắc | Lý do |
| --- | --- | --- |
| Danh sách ghi chú/ghi chú đang mở | Repository/Room và ViewModel UI state | Cần hiển thị lại sau khi View tạo mới; dữ liệu có thể được lưu bền vững. |
| Nội dung bản nháp cần tiếp tục nhập | ViewModel và nơi lưu bền vững thích hợp | ViewModel giúp qua đổi cấu hình; Room/DataStore khi cần giữ qua đóng ứng dụng. |
| Tham chiếu EditText, RecyclerView | View/Fragment binding trong thời gian View còn sống | Là tài nguyên của cây View, không thuộc ViewModel. |
| Trạng thái đang lưu/lỗi cần xử lý | UI state của ViewModel | Cho View mới dựng giao diện đúng. |
| Công việc đồng bộ chờ mạng | WorkManager và repository | Có thể tiếp tục khi màn hình đóng; không nắm giữ View. |

**Không gọi dữ liệu trong ViewModel là lưu bền vững.** ViewModel có thể sống qua thay đổi cấu hình thông thường nhưng không được bảo đảm qua việc kết thúc task/process. Nếu người dùng cần giữ nội dung lâu dài, phải ghi xuống Room hoặc kho phù hợp.

## 12. Ma trận kiểm thử vòng đời View

| Tình huống | Binding | Observer/collector và kết quả |
| --- | --- | --- |
| onViewCreated lần đầu | Binding hiện tại khác null. | Đăng ký observer/collector theo owner A1. |
| View STARTED | Binding hợp lệ. | Flow collector trong repeatOnLifecycle hoạt động. |
| View STOPPED nhưng chưa hủy | Binding có thể vẫn tồn tại. | Khối thu thập STARTED được hủy/tạm ngừng; sẽ thu thập lại khi STARTED. |
| onDestroyView nhưng Fragment còn back stack | Binding được đặt null. | Observer LiveData theo owner A1 bị gỡ; lifecycleScope A1 bị hủy; listener thủ công được gỡ. |
| onViewCreated lần kế tiếp | Binding mới trỏ tới View A2. | Owner A2/collector mới; không giữ View A1. |
| Xoay màn hình | View cũ được hủy và View mới được tạo theo cấu hình. | UI state phù hợp được khôi phục qua ViewModel/repository; không tạo observer trùng. |
| WorkManager cập nhật Room khi màn hình khác đang mở | Không giữ View cũ để nhận dữ liệu. | View mới thu thập state hiện tại khi bắt đầu. |
| Process bị hệ thống kết thúc | ViewModel/binding cũ không tồn tại. | Dữ liệu bền vững phải được đọc lại từ Room/kho lưu. |

### 12.1. Kịch bản điều hướng qua back stack

1. Mở **NoteEditorFragment**, nhập **“Nháp Android A17”**.
2. Mở một Fragment B khác bằng thao tác thực sự hủy View A1, ví dụ **replace + addToBackStack** theo cấu hình FragmentManager.
3. Kiểm tra bằng debugger/Logcat **onDestroyView()** của A đã chạy.
4. Khi B đang hiển thị, thay đổi dữ liệu repository hoặc ViewModel bằng dữ liệu thử phù hợp.
5. Nhấn Back quay lại A, khiến View A2 được tạo.
6. Xác minh chỉ A2 hiện state mới, bản nháp vẫn đúng và một giá trị phát ra không bị xử lý bởi nhiều observer cũ.

Nếu dùng **hide()** và View không bị hủy, đừng kết luận code đã vượt qua phép thử onDestroyView: bạn chưa tạo điều kiện cần kiểm tra.

### 12.2. Xoay màn hình liên tục

Xoay thiết bị từ dọc sang ngang và ngược lại vài lần sau khi đã nhập bản nháp. Quan sát:

- Không crash vì truy cập binding sau khi View bị hủy.
- Dữ liệu đang nhập đúng theo chiến lược khôi phục UI.
- Không có hai callback nhấn Lưu cho một lần chạm.
- Không có hai observer LiveData hoặc Flow collector cập nhật cùng một TextView.
- View của Activity cũ không bị giữ mãi bởi Fragment/adapter.

### 12.3. Đo rò rỉ bộ nhớ

Có thể dùng **Android Studio Memory Profiler** và một công cụ phân tích tham chiếu như **LeakCanary** ở bản debug khi dự án cho phép. Lặp lại nhiều lượt điều hướng rồi xem các View/Activity/adapter cũ có còn bị giữ hay không.

**Không khẳng định leak chỉ vì một View vừa hủy vẫn xuất hiện ngay trong heap**: bộ gom rác có thể chưa chạy. Hãy xem đường tham chiếu giữ đối tượng và kết quả kiểm tra có thể tái hiện.

### 12.4. Kiểm thử tự động

**FragmentScenario** và một host FragmentManager có thể giúp kiểm thử trạng thái vòng đời. Tuy nhiên, **FragmentScenario.recreate()** không tự động chứng minh tình huống **Fragment còn cùng instance nhưng View được tạo lại**, vì recreate có thể tạo lại cả Fragment.

Một quy trình kiểm thử có giá trị:

~~~text
1. Khởi tạo Fragment A, kiểm tra UI nhận state.
2. Thực hiện giao dịch tạo back stack sao cho View A1 bị hủy.
3. Xác nhận onDestroyView() và cleanup qua dấu vết test-only.
4. Phát state mới khi A1 không còn.
5. Pop back stack để tạo View A2.
6. Kiểm tra TextView mới và callback chỉ xử lý một lần.
7. Xác minh không có tham chiếu View A1 từ observer/listener của Fragment.
~~~

Đừng chỉ kiểm tra trường **_binding == null** bằng reflection. Nên kiểm tra thêm hành vi nhìn thấy được và các callback đã bị hủy như mong đợi.

## 13. Sai lầm thường gặp và cách sửa

### Sai lầm 1 — Chỉ đặt binding = null trong onDestroy

Fragment có thể tồn tại sau khi View đã bị hủy. **Sửa:** giải phóng binding tại **onDestroyView()**; không đợi Fragment kết thúc hẳn.

### Sai lầm 2 — Tái sử dụng ViewBinding cũ cho View mới

Binding cũ trỏ tới View của lần hiển thị trước. **Sửa:** tạo binding từ **view** hiện tại trong mỗi lần **onViewCreated()** và dọn nó khi View bị hủy.

### Sai lầm 3 — Dùng observe(this) trong onViewCreated

Observer theo Fragment có thể tích lũy sau nhiều lần View được tạo. **Sửa:** dùng **observe(viewLifecycleOwner)** nếu callback cập nhật View.

### Sai lầm 4 — Thu thập Flow trong Fragment.lifecycleScope

Coroutine có thể sống lâu hơn View. **Sửa:** dùng **viewLifecycleOwner.lifecycleScope** và **repeatOnLifecycle(STARTED)**.

### Sai lầm 5 — Nghĩ rằng StateFlow tự ngừng mọi collector

StateFlow không tự biết collector đang cập nhật TextView nào. **Sửa:** đặt collector vào đúng lifecycle của nơi dùng state; không dựa vào loại Flow để giải quyết ownership.

### Sai lầm 6 — ObserveForever mà không gỡ

Observer không được tự gỡ khi View bị hủy. **Sửa:** giữ đúng instance và removeObserver hoặc chuyển sang API observe có LifecycleOwner.

### Sai lầm 7 — Dọn binding nhưng quên listener bên ngoài

Một SDK singleton hoặc adapter có thể giữ callback liên quan View dù binding đã null. **Sửa:** unregister các callback và detach tài nguyên mà View sở hữu.

### Sai lầm 8 — Giữ View trong ViewModel

ViewModel có thể sống lâu hơn Activity/View. **Sửa:** chỉ giữ dữ liệu thuần, state và nghiệp vụ; UI tự dựng lại View từ state.

### Sai lầm 9 — Lưu ghi chú trong render

Khi View mới nhận state cũ, lệnh lưu có thể chạy lại ngoài ý muốn. **Sửa:** chỉ render state; để ViewModel/repository xử lý thao tác lưu do sự kiện hoặc chính sách autosave.

### Sai lầm 10 — Chuyển sang ComposeView nhưng để composition tồn tại quá lâu

Composition có thể giữ các callback/đối tượng UI lâu hơn dự kiến nếu dùng chiến lược dispose không phù hợp. **Sửa:** trong Fragment thường dùng **DisposeOnViewTreeLifecycleDestroyed**, và không giữ ComposeView trong ViewModel.

## 14. Bài tập thực hành

### Bài 1 — Xác định vòng đời sở hữu

Hãy phân loại trách nhiệm cho các thành phần sau: **TextView**, **TextWatcher**, **LiveData observer cập nhật RecyclerView**, **ViewModel StateFlow**, **Room DAO**, **WorkManager**, **ViewBinding** và **bản nháp cần tồn tại sau khi mở lại ứng dụng**. Nêu lý do không đưa binding vào ViewModel.

### Bài 2 — Sửa một observer lỗi

~~~kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteEditorBinding.bind(view)

    viewModel.status.observe(this) { value ->
        binding.statusText.text = value
    }
}
~~~

Hãy sửa owner của observe. Nếu Fragment tạo View ba lần mà vẫn là cùng một instance, code cũ có thể tạo vấn đề gì?

### Bài 3 — Chọn scope phù hợp

~~~kotlin
// A: Fragment scope
lifecycleScope.launch {
    viewModel.uiState.collect { render(it) }
}

// B: View scope
val owner = viewLifecycleOwner
owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { render(it) }
    }
}
~~~

Đoạn nào phù hợp khi **render()** cập nhật TextView? Giải thích thời điểm kết thúc của từng coroutine.

### Bài 4 — Thực hành back stack

Sử dụng ví dụ ở mục 7, nhập ghi chú, chuyển sang Fragment khác và quay lại. Ghi số lần gọi **onViewCreated()**, **onDestroyView()**, số collector hoạt động và sự thay đổi của **_binding**. Kiểm tra bản nháp có còn trong ViewModel không.

### Bài 5 — Dọn danh sách ghi chú

Một Fragment có RecyclerView, Adapter, OnScrollListener và LiveData observer. Hãy trình bày callback nào tự được gỡ theo lifecycle, callback nào phải gỡ thủ công; đặt việc detach adapter vào đâu nếu Fragment đang giữ reference tới adapter?

### Bài 6 — Chuyển sang ComposeView

Fragment cũ có một TextView và một ComposeView. Hãy viết đoạn tạo composition bằng **DisposeOnViewTreeLifecycleDestroyed**, dùng **collectAsStateWithLifecycle()** trong composable và cho biết những thành phần XML nào vẫn phải được cleanup ở **onDestroyView()**.

### Bài 7 — Cập nhật dữ liệu khi màn hình không tồn tại

Màn hình A có 40 ghi chú; khi A trong back stack, WorkManager đồng bộ thêm ba bản ghi vào Room. Hãy mô tả luồng Room → Flow → ViewModel → View A2 khi người dùng quay lại để hiển thị 43 ghi chú mà không giữ RecyclerView A1 trong bộ nhớ.

### Gợi ý tự đối chiếu

- **Bài 1:** TextView, TextWatcher, observer cập nhật UI và binding thuộc View; ViewModel quản lý UI state; Room/repository giữ dữ liệu bền vững; WorkManager độc lập với View. Bản nháp quan trọng cần lưu bền vững.
- **Bài 2:** đổi thành **observe(viewLifecycleOwner)**. Code cũ có thể tích lũy observer theo Fragment và giữ View cũ sau mỗi lần tạo lại.
- **Bài 3:** chọn **B** vì collector được sở hữu bởi View và chỉ hoạt động khi STARTED; A có thể tồn tại tới khi Fragment bị hủy.
- **Bài 4:** onDestroyView dọn watcher/binding; onViewCreated mới tạo chúng và thu thập state hiện tại. Không được có observer cũ cùng cập nhật View mới.
- **Bài 5:** LiveData observe(viewLifecycleOwner) tự gỡ; OnScrollListener thủ công phải remove; cân nhắc đặt recyclerView.adapter = null và bỏ adapter reference khi View bị hủy.
- **Bài 6:** composition được dispose theo ViewTreeLifecycleOwner; TextView/những View XML còn lại vẫn tuân theo quy tắc binding/observer của Fragment.
- **Bài 7:** Room cập nhật ở repository, ViewModel nhận state mới, View A1 đã bị dọn đúng lifecycle, View A2 nhận giá trị mới khi collector STARTED. Không cần giữ adapter/observer cũ.

## 15. Ghi nhớ

**Fragment còn sống không có nghĩa View còn sống.** Trong màn hình XML, hãy tạo binding cho View hiện tại và đặt **_binding = null trong onDestroyView()**. Dùng **LiveData.observe(viewLifecycleOwner)** hoặc **viewLifecycleOwner.lifecycleScope + repeatOnLifecycle** để bảo đảm observer/collector cập nhật UI chỉ sống cùng View; dọn những listener thủ công bằng đúng instance đã đăng ký.

Khi chuyển dần sang Compose, vẫn giữ ViewModel không phụ thuộc View, dùng **DisposeOnViewTreeLifecycleDestroyed** cho ComposeView trong Fragment, và để **Room/Flow** cung cấp state cùng **WorkManager** thực hiện đồng bộ nền. Việc kiểm thử back stack, xoay màn hình, phục hồi state và rò rỉ bộ nhớ trên thiết bị là nền tảng để đánh giá hiệu năng và phát hành ứng dụng Android an toàn qua Google Play.
