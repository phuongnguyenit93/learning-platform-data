# Phân biệt vòng đời Fragment với vòng đời View của Fragment

**Chương:** Fragment và chuyển đổi  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển Android bằng Kotlin và Jetpack Compose; tổ chức ViewModel, luồng dữ liệu, Room và tác vụ nền bằng WorkManager.  
**Trọng tâm:** Phân biệt vòng đời của **đối tượng Fragment** với vòng đời của **cây View mà Fragment tạo ra**, chọn LifecycleOwner đúng khi cập nhật UI và giải phóng tham chiếu khi View kết thúc.

Trong một ứng dụng học Android, người dùng mở danh sách bài học, chuyển sang chi tiết rồi bấm Back. Fragment hiển thị danh sách có thể còn được FragmentManager giữ trong back stack, **nhưng View của nó đã bị hủy**. Nếu đoạn code vẫn giữ ViewBinding cũ hoặc một coroutine tiếp tục gọi vào TextView của View đã bị hủy, ứng dụng có thể rò rỉ bộ nhớ, hiển thị dữ liệu sai hoặc crash.

Nguyên tắc xuyên suốt bài: **Một công việc thuộc về đối tượng nào và khi nào đối tượng đó không còn hợp lệ?** Fragment, View của Fragment và ViewModel có những vòng đời liên quan nhưng **không đồng nhất**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một Fragment có `fragment.lifecycle` và một `viewLifecycleOwner.lifecycle` riêng.
2. Nêu thứ tự của `onCreateView`, `onViewCreated`, `onViewStateRestored`, `onStart`, `onStop`, `onDestroyView` và `onDestroy`.
3. Nhận biết trường hợp Fragment còn sống sau khi View đã bị destroy.
4. Dùng `viewLifecycleOwner` cho LiveData observer và coroutine cập nhật Views.
5. Dùng `viewLifecycleOwner.lifecycleScope` kết hợp `repeatOnLifecycle(STARTED)` để collect Flow.
6. Quản lý ViewBinding nullable và xóa nó trong `onDestroyView()`.
7. Chọn đúng scope cho logic tải dữ liệu ở ViewModel, phân biệt với scope của View.
8. Dùng `ComposeView` và `DisposeOnViewTreeLifecycleDestroyed` khi di chuyển một màn hình Fragment sang Compose.
9. Kiểm tra vòng đời và Activity recreation bằng `FragmentScenario`, tránh nhầm lẫn giữa thử nghiệm tạo lại Activity và giữ nguyên một Fragment trong back stack.

**Điều kiện thực hành:** Có dự án Android Studio dùng Kotlin và **AndroidX Fragment** (`androidx.fragment.app.Fragment`), biết XML Views, ViewModel/StateFlow và coroutine cơ bản. Bài tập có thể chạy trên emulator; không yêu cầu API mạng hoặc Room thật.

## 2. Hai LifecycleOwner: Fragment và View

Một Fragment là `LifecycleOwner` và có property `lifecycle`. Khi Fragment tạo một root View **khác null**, AndroidX Fragment còn tạo một `LifecycleOwner` cho **chính View đó**, truy cập qua `viewLifecycleOwner`.

| Đặc điểm | Fragment lifecycle | View lifecycle |
| --- | --- | --- |
| Chủ sở hữu | Instance Fragment | Một lượt tạo root View của Fragment |
| Lấy qua | `lifecycle`; Fragment chính là LifecycleOwner | `viewLifecycleOwner.lifecycle` |
| Bắt đầu | Theo FragmentManager, trước hoặc không phụ thuộc vào View | Chỉ khi Fragment tạo View không null |
| Kết thúc | Khi Fragment thực sự bị hủy | Trước callback `onDestroyView()` |
| Có thể tồn tại khi View không còn? | **Có** | **Không** |
| Scope coroutine | `lifecycleScope` của Fragment | `viewLifecycleOwner.lifecycleScope` |
| Trách nhiệm thường gặp | Lifecycle của Fragment và nghiệp vụ không truy cập View | Hiển thị UI, observer, adapter, callback gắn với View |

**Không kết luận** rằng khi Fragment ở trạng thái `CREATED` thì View chắc chắn tồn tại. Fragment có thể đã được tạo nhưng chưa tạo View, hoặc đã kết thúc vòng đời View trong lúc Fragment vẫn được FragmentManager giữ.

### 2.1. Hình dung mối quan hệ

```text
Fragment instance
│
├── onAttach()
├── onCreate()                   Fragment đang sống
│
├── onCreateView() ──┐
├── onViewCreated()  │  View #1 + viewLifecycleOwner #1
├── onStart()        │
├── onResume()       │
├── onPause()        │
├── onStop()         │
├── onDestroyView() ─┘  View #1 đã kết thúc
│
│  Fragment có thể vẫn còn trong back stack
│
├── onCreateView() ──┐
├── onViewCreated()  │  View #2 + viewLifecycleOwner #2
├── ...              │
├── onDestroyView() ─┘
│
├── onDestroy()                 Fragment kết thúc
└── onDetach()
```

Đây là một **kịch bản có thể xảy ra**, không phải bảo đảm mọi transaction đều tái sử dụng cùng instance Fragment. Tùy `replace`, `remove`, `detach`, back stack và recreation của Activity, hệ thống có thể tạo Fragment mới thay vì chỉ tái tạo View trên cùng instance.

### 2.2. Khi nào nên dùng owner nào?

Quy tắc thực hành:

- **Đọc StateFlow/LiveData để cập nhật TextView, RecyclerView, ViewBinding:** dùng `viewLifecycleOwner`.
- **Chạy animation hay callback chỉ có nghĩa khi View đang hiển thị:** dùng lifecycle của View hoặc cơ chế UI tương ứng.
- **Một công việc liên quan đến Fragment nhưng hoàn toàn không truy cập View:** cân nhắc Fragment lifecycle khi thật sự muốn công việc sống lâu như Fragment.
- **Tải nội dung màn hình, xử lý event và công bố state:** đặt trong ViewModel/`viewModelScope`.
- **Đồng bộ dữ liệu cần tiếp tục sau khi giao diện và tiến trình không còn:** không dùng hai scope UI; dùng lưu trữ bền vững và WorkManager nếu bài toán phù hợp.

## 3. Thứ tự callback và Lifecycle.State

### 3.1. Đường đi từ tạo đến hiển thị

Đường đi phổ biến với Fragment tạo View:

```text
onAttach()
  └─ onCreate()
       └─ onCreateView()            Tạo View khác null
            └─ onViewCreated()      View owner hiện có, INITIALIZED
                 └─ onViewStateRestored()
                        View lifecycle chuyển đến CREATED
                     └─ onStart()   Fragment/View: STARTED
                          └─ onResume()
                                Fragment/View: RESUMED
```

Theo AndroidX Fragment, View lifecycle owner được tạo khi có root View khác null. `onViewCreated()` là nơi thích hợp thiết lập adapter, click listener, LiveData observer hoặc coroutine hiển thị. Sau khi trạng thái của View được khôi phục ở `onViewStateRestored()`, View lifecycle mới tiến đến `CREATED`.

Điều này làm rõ một nhầm lẫn: **tên callback `onViewCreated` không đồng nghĩa View lifecycle đã ở `CREATED`** ngay từ đầu callback.

### 3.2. Đường đi xuống khi rời màn hình

```text
Đang RESUMED
    │
  onPause()
    │   Fragment và View đi xuống STARTED
  onStop()
    │   Fragment và View đi xuống CREATED
    │
  View lifecycle phát ON_DESTROY
    │
  onDestroyView()
    │   Dọn ViewBinding, listener và những tham chiếu View
    │
    ├── Fragment có thể vẫn tồn tại trong back stack
    │
    └── Nếu Fragment bị hủy thực sự:
           onDestroy()
           onDetach()
```

**Thứ tự quan trọng:** sự kiện `ON_DESTROY` của **View lifecycle** được phát **trước** khi Fragment gọi `onDestroyView()`. Coroutine thuộc `viewLifecycleOwner.lifecycleScope` đã bị yêu cầu hủy khi owner đạt `DESTROYED`; còn `fragment.lifecycleScope` có thể vẫn sống nếu Fragment chưa bị hủy.

### 3.3. Bảng liên hệ callback với hành động

| Callback/trạng thái | Điều đã biết | Mã nên làm |
| --- | --- | --- |
| `onCreate` | Fragment tồn tại; chưa chắc có View | Chuẩn bị logic không cần View, không đọc binding |
| `onCreateView` | Tạo hoặc inflate root View | Trả về View khác null nếu Fragment có UI |
| `onViewCreated` | View đã sẵn sàng | Bind Views, gắn listener, observer và lifecycle-aware collectors |
| `onViewStateRestored` | Trạng thái View được khôi phục | Kiểm tra state UI cần khôi phục bổ sung |
| `STARTED` | View có thể hiển thị | Thu thập Flow phục vụ UI bằng `repeatOnLifecycle(STARTED)` |
| `RESUMED` | View sẵn sàng tương tác | Những công việc thực sự cần focus/IME |
| `STOPPED` | View có thể vẫn tồn tại | Ngừng collect khi dùng `repeatOnLifecycle`; chưa cần xóa binding |
| `onDestroyView` | View hiện tại kết thúc | `_binding = null`, dọn tài nguyên View |
| `onDestroy` | Fragment kết thúc thật | Dọn những thứ thuộc riêng Fragment, không chờ đến đây mới dọn View |

**`STOPPED` không phải `DESTROYED`.** Một View có thể đi từ STARTED → STOPPED → STARTED mà không bị inflate lại. Ngược lại, một Fragment ở CREATED có thể **không còn View**.

## 4. Vì sao back stack dễ lộ lỗi?

Một ứng dụng có Fragment A (danh sách bài) và Fragment B (chi tiết). Khi A được thay khỏi container và transaction được thêm vào back stack:

1. FragmentManager điều phối vòng đời A và B.
2. Trong nhiều tình huống, **View của A** được hủy để giải phóng tài nguyên.
3. Fragment A hoặc thông tin trạng thái của nó có thể còn trong back stack.
4. Người dùng bấm Back, View của A được tạo lại hoặc Fragment A được khôi phục theo cơ chế của FragmentManager.

Nếu A lưu một field `lateinit var binding` và không xóa tham chiếu lúc `onDestroyView()`, cây View cũ có thể bị giữ lại. Nếu mỗi `onViewCreated()` mở một collector thuộc **Fragment lifecycle**, nhiều collector có thể cùng tồn tại sau khi quay lại.

### 4.1. Ví dụ có lỗi chủ sở hữu

```kotlin
class WrongLessonFragment : Fragment(R.layout.fragment_lesson) {
    private lateinit var binding: FragmentLessonBinding

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        binding = FragmentLessonBinding.bind(view)

        // SAI: coroutine thuộc Fragment, không thuộc View.
        lifecycleScope.launch {
            viewModel.uiState.collect { state ->
                binding.statusText.text = state.message
            }
        }
    }
}
```

`viewModel` ở đoạn lỗi là một dependency giả định; đoạn này **cố ý không phải ví dụ hoàn chỉnh**. Khi View biến mất nhưng Fragment còn sống, collector có thể tiếp tục. Nếu nó giữ reference View cũ trong closure, khả năng memory leak càng rõ.

**Sửa đúng bản chất:** dùng `viewLifecycleOwner.lifecycleScope`, thu thập theo `STARTED` và xóa binding trong `onDestroyView()`. Kiểm tra `_binding != null` đơn thuần **không thay thế** được lifecycle ownership.

## 5. ViewBinding phải gắn với vòng đời View

Android ViewBinding tạo binding class từ XML layout. Một Fragment có thể tạo nhiều View qua các lượt điều hướng, vì thế binding phải được **tạo lại mỗi khi View xuất hiện** và **giải phóng mỗi khi View kết thúc**.

### 5.1. Mẫu nullable

```kotlin
private var _binding: FragmentLessonBinding? = null

private val binding: FragmentLessonBinding
    get() = checkNotNull(_binding) {
        "Chỉ được đọc ViewBinding khi View của Fragment còn tồn tại"
    }
```

Trong `onViewCreated()`:

```kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentLessonBinding.bind(view)
    binding.refreshButton.setOnClickListener {
        viewModel.refresh()
    }
}
```

Trong `onDestroyView()`:

```kotlin
override fun onDestroyView() {
    _binding?.refreshButton?.setOnClickListener(null)
    _binding = null
    super.onDestroyView()
}
```

Chúng là các đoạn minh họa từ **cùng một Fragment**, không chép hai override trùng nhau vào cùng file khi tích hợp với ví dụ đầy đủ bên dưới.

### 5.2. Vì sao không đợi đến onDestroy?

Fragment có thể sống lâu hơn View. Khi vẫn giữ binding, Fragment giữ tham chiếu tới root View và các View con, có thể kéo theo listener, drawable hoặc Activity context của View cũ. Đợi `onDestroy` mới xóa là quá muộn trong những trường hợp Fragment còn ở back stack.

### 5.3. Khi có callback không được lifecycle tự quản lý

```kotlin
// Không an toàn nếu callback tiếp tục chạy sau khi View mất:
someSdk.registerListener {
    binding.statusText.text = "Hoàn thành"
}
```

`someSdk` chỉ là API minh họa. Khi triển khai thật, cần **unregister** trong `onDestroyView()` hoặc đăng ký theo một `LifecycleOwner` hỗ trợ tự dọn. Cách khác là đưa kết quả callback vào ViewModel/StateFlow và chỉ render qua collector UI theo vòng đời View.

Không chuyển `ViewBinding`/`View` vào ViewModel hoặc singleton. ViewModel có thể được giữ qua thay đổi cấu hình, còn View/Activity cũ phải được thu gom.

## 6. Bài thực hành chính: ViewModel + StateFlow + ViewBinding

**Bối cảnh:** Màn hình danh sách bài học đang tải dữ liệu giả lập trong **700 ms**. Người dùng bấm **Tải lại** rồi nhanh chóng chuyển sang chi tiết; nếu View của danh sách bị hủy, nó không được nhận cập nhật UI nữa. ViewModel có thể tiếp tục công việc và View mới khi quay lại sẽ đọc **state hiện tại**.

### 6.1. XML và ViewBinding

Trong module app, bật:

```kotlin
// app/build.gradle.kts, trong android { ... }
android {
    buildFeatures {
        viewBinding = true
    }
}
```

Tạo `res/layout/fragment_lesson.xml`:

```xml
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
        android:layout_height="wrap_content"
        android:text="@string/lesson_status_placeholder"/>

    <Button
        android:id="@+id/refreshButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/refresh_lessons"/>
</LinearLayout>
```

Trong `res/values/strings.xml` thêm các phần tử bên trong `<resources>`:

```xml
<string name="lesson_status_placeholder">Chưa tải bài học</string>
<string name="refresh_lessons">Tải lại</string>
```

Sau khi xử lý resource, ViewBinding tạo `FragmentLessonBinding`. Nếu layout đổi tên, class sinh ra cũng đổi tương ứng.

### 6.2. ViewModel: chỉ giữ state và logic

Tạo `LessonViewModel.kt` trong package ví dụ `com.example.learning`:

```kotlin
package com.example.learning

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class LessonUiState(
    val message: String = "Chưa tải bài học",
    val isLoading: Boolean = false,
    val completedLoads: Int = 0
)

class LessonViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(LessonUiState())
    val uiState: StateFlow<LessonUiState> = _uiState.asStateFlow()
    private var refreshJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        refreshJob?.cancel()
        refreshJob = viewModelScope.launch {
            _uiState.update {
                it.copy(isLoading = true, message = "Đang tải...")
            }

            delay(700) // Giả lập API suspend, không block main thread.

            _uiState.update {
                it.copy(
                    isLoading = false,
                    message = "Đã tải danh sách bài học",
                    completedLoads = it.completedLoads + 1
                )
            }
        }
    }
}
```

ViewModel này:

- **không giữ TextView, Fragment, Activity hoặc ViewBinding**;
- dùng `viewModelScope` cho tác vụ phục vụ trạng thái màn hình;
- phát trạng thái mới qua `StateFlow`, bất kể có View đang thu thập hay không;
- chỉ hủy Job tải cũ khi có yêu cầu tải mới, không khởi động request từ mỗi lần View inflate lại.

Đây là bản mô phỏng trong RAM. Dữ liệu phải tồn tại qua process death cần Room, DataStore hoặc backend; ViewModel không phải hệ thống lưu trữ bền vững.

### 6.3. Fragment: cập nhật giao diện chỉ khi View hợp lệ

Tạo `LessonFragment.kt`:

```kotlin
package com.example.learning

import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.example.learning.databinding.FragmentLessonBinding
import kotlinx.coroutines.launch

class LessonFragment : Fragment(R.layout.fragment_lesson) {
    private var _binding: FragmentLessonBinding? = null

    private val binding: FragmentLessonBinding
        get() = checkNotNull(_binding) {
            "Binding không tồn tại ngoài vòng đời View"
        }

    private val viewModel: LessonViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentLessonBinding.bind(view)

        binding.refreshButton.setOnClickListener {
            viewModel.refresh()
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    val current = _binding ?: return@collect
                    current.statusText.text =
                        state.message + " (" + state.completedLoads + " lần)"
                    current.refreshButton.isEnabled = !state.isLoading
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding?.refreshButton?.setOnClickListener(null)
        _binding = null
        super.onDestroyView()
    }
}
```

**Đọc theo luồng:**

1. `Fragment(R.layout.fragment_lesson)` tạo root View của XML.
2. `onViewCreated` gắn `FragmentLessonBinding` với View hiện tại.
3. `viewLifecycleOwner.lifecycleScope` tạo coroutine chỉ sống theo **View**.
4. `repeatOnLifecycle(STARTED)` thu thập khi View ít nhất `STARTED`, dừng block collect khi xuống dưới STARTED.
5. Khi View chuyển `DESTROYED`, scope bị hủy; collector cũ không “đi theo” View mới.
6. `onDestroyView` xóa binding và listener; không cần chờ Fragment bị destroy.
7. Khi View được tạo lại trong lúc ViewModel còn sống, một collector mới nhận giá trị hiện hành từ StateFlow.

Đoạn `_binding ?: return@collect` thêm một lớp phòng vệ, **không** phải giải pháp thay thế lifecycle-aware collection. Phần render thực hiện trên main thread; nếu phải xử lý dữ liệu nặng, thực hiện ở repository/use case trên dispatcher phù hợp rồi phát state nhẹ cho UI.

### 6.4. Hiển thị Fragment trong Activity

Một Activity có `FragmentContainerView`:

```xml
<androidx.fragment.app.FragmentContainerView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/fragmentContainer"
    android:layout_width="match_parent"
    android:layout_height="match_parent"/>
```

Đặt trong layout Activity. Trong `FragmentActivity.onCreate()`, sau khi gọi `setContentView`:

```kotlin
if (savedInstanceState == null) {
    supportFragmentManager.beginTransaction()
        .replace(R.id.fragmentContainer, LessonFragment())
        .commit()
}
```

Đây là **đoạn chèn vào Activity có sẵn**, không phải một file Kotlin đầy đủ. `savedInstanceState == null` tránh thêm Fragment trùng với những Fragment mà FragmentManager đã tự khôi phục. Nếu ứng dụng dùng Navigation Component, ưu tiên để NavHost quản lý Fragment thay vì điều hướng thủ công ở nhiều nơi.

### 6.5. Trình tự kiểm tra thực tế

1. Mở Fragment lần đầu: ViewModel khởi động `refresh()` trong `init`, UI hiện “Đang tải...”.
2. Chờ khoảng 700 ms: UI đổi thành “Đã tải danh sách bài học”.
3. Bấm **Tải lại** rồi chuyển sang một Fragment khác bằng back stack transaction.
4. Nếu FragmentManager hủy View cũ, `onDestroyView` được gọi, binding bị xóa; collector theo view owner kết thúc.
5. Nếu ViewModel còn sống, tác vụ của nó có thể hoàn tất và cập nhật StateFlow, **không cập nhật TextView cũ**.
6. Bấm Back: View mới thu thập state hiện có; không cần tải thêm chỉ vì `onViewCreated` chạy lại.

Không giả định bấm Home/đưa Activity xuống `STOPPED` luôn khiến View bị destroy. Hãy xem callback thật hoặc chạy transaction theo back stack để xác nhận.

## 7. LiveData: observe(viewLifecycleOwner) thay cho observe(this)

Trong ứng dụng XML/Fragment cũ, ViewModel có thể công bố state qua LiveData. Khi observer cập nhật UI:

```kotlin
viewModel.liveDataState.observe(viewLifecycleOwner) { state ->
    binding.statusText.text = state.message
}
```

`liveDataState` trong đoạn này là property minh họa của một ViewModel dùng LiveData (khác với ViewModel StateFlow ở mục 6). Đặt đoạn trên trong `onViewCreated` **sau khi tạo binding**.

Ngược lại, đoạn sau có nguy cơ không phù hợp:

```kotlin
viewModel.liveDataState.observe(this) { state ->
    binding.statusText.text = state.message
}
```

`this` là Fragment. Nếu Fragment còn sống sau khi View đã bị hủy, observer vẫn có thể tồn tại theo Fragment và cập nhật View đã mất. Khi View được tạo lại, một observer mới có thể được gắn thêm, dẫn đến nhiều callback.

**Quy tắc:** Với observer phục vụ **View**, dùng `observe(viewLifecycleOwner)`. Khi owner cũ `DESTROYED`, LiveData tự loại observer đó. Nếu callback thật sự chỉ xử lý logic Fragment không phụ thuộc View, dùng Fragment owner có thể hợp lý — nhưng cần xác định rõ chủ sở hữu.

### 7.1. viewLifecycleOwnerLiveData

`viewLifecycleOwner` không khả dụng khi Fragment không có View. Để nhận sự kiện khi View owner được tạo/xóa từ một thành phần theo dõi ở ngoài `onViewCreated`, có thể quan sát `viewLifecycleOwnerLiveData`:

```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    viewLifecycleOwnerLiveData.observe(this) { owner ->
        if (owner != null) {
            // View của lượt mới đã có LifecycleOwner.
        }
    }
}
```

Với màn hình thông thường, **`onViewCreated` đơn giản và đủ dùng**. Đừng gọi `viewLifecycleOwner` trong `onCreate` hoặc sau `onDestroyView`; khi không có View hợp lệ, getter có thể ném `IllegalStateException`.

## 8. Coroutine: lifecycleScope khác repeatOnLifecycle

Một hiểu nhầm thường gặp: `lifecycleScope.launch { flow.collect { ... } }` tự động dừng collect khi UI không nhìn thấy. Thực tế, scope gắn với owner thường hủy khi owner **`DESTROYED`**, không tự hủy khi owner xuống `STOPPED`.

### 8.1. Cách chưa tối ưu

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        render(state)
    }
}
```

Đoạn này gắn đúng **owner của View**, nhưng vẫn có thể collect khi View `STOPPED`, dù việc render lúc đó không cần thiết.

### 8.2. Thu thập tại STARTED

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

`render(state)` là hàm minh họa cập nhật View. Với `repeatOnLifecycle`:

| Trạng thái View | Collector |
| --- | --- |
| `INITIALIZED` hoặc `CREATED` | Chờ đạt STARTED |
| `STARTED` / `RESUMED` | Block được chạy |
| Dưới `STARTED` | Block bị hủy, không collect tiếp |
| Trở lại `STARTED` | Block được khởi chạy lại |
| `DESTROYED` | Coroutine bên ngoài kết thúc |

**Điểm dễ bỏ sót:** Block `repeatOnLifecycle` có thể chạy **nhiều lần** qua các chu kỳ STOP/START. Vì thế **không đặt thao tác lưu/ghi không được lặp** ở đầu block. Chỉ thu thập và cập nhật UI; yêu cầu lưu phải xuất phát từ event và logic nghiệp vụ riêng.

### 8.3. Nhiều Flow cần thu thập song song

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        launch {
            viewModel.uiState.collect { state ->
                render(state)
            }
        }
        launch {
            viewModel.noticeFlow.collect { notice ->
                showNotice(notice)
            }
        }
    }
}
```

`noticeFlow`/`showNotice` là ví dụ cho một luồng bổ sung. Đặt hai `collect` dài hạn **nối tiếp** trong cùng coroutine có thể khiến collector thứ hai không bao giờ được thực hiện. Với nhiều Flow, dùng các `launch` con trong block; khi View xuống dưới STARTED, các collector con đều bị hủy.

Nếu chỉ có **một** Flow, có thể cân nhắc `flowWithLifecycle`:

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewModel.uiState
        .flowWithLifecycle(
            viewLifecycleOwner.lifecycle,
            Lifecycle.State.STARTED
        )
        .collect { state -> render(state) }
}
```

Thêm import `androidx.lifecycle.flowWithLifecycle`. `flowWithLifecycle` và `repeatOnLifecycle` là **hai cách** thu thập theo lifecycle; không đồng thời gắn cả hai đường cho một UI và một Flow nếu không có chủ đích.

## 9. Fragment lifecycle, View lifecycle và viewModelScope

Ba scope này có chủ sở hữu khác nhau:

| Công việc | Owner phù hợp | Khi nào kết thúc? |
| --- | --- | --- |
| Gọi repository tải bài và cập nhật StateFlow của màn hình | `viewModelScope` | Khi ViewModel được clear |
| Thu thập StateFlow để hiển thị TextView/RecyclerView | `viewLifecycleOwner.lifecycleScope` | Khi View hiện tại bị destroy |
| Theo dõi một tài nguyên chỉ liên quan Fragment, không truy cập View | `fragment.lifecycleScope` khi có lý do | Khi Fragment bị destroy |
| Animation của một ComposeView | Composition/LaunchedEffect | Khi effect/Composition bị hủy |
| Công việc đồng bộ phải sống qua process death | WorkManager và lưu dữ liệu bền vững | Theo chính sách công việc, không theo màn hình |

```text
LessonViewModel
  viewModelScope ─── repository.load() ───► StateFlow
                                             │
Fragment A                                   │
   View #1 + viewLifecycleOwner #1 ──────────┤──► TextView #1
       onDestroyView() -> binding=null        │
                                             │
   View #2 + viewLifecycleOwner #2 ──────────┘──► TextView #2
```

`StateFlow` phát giá trị cuối cùng cho collector mới, nên View mới có thể tiếp tục hiển thị dữ liệu mà ViewModel đã tải. ViewModel **không được giữ reference** đến ViewBinding, Fragment hoặc Activity cũ.

### 9.1. ViewModelStoreOwner không phải LifecycleOwner của View

`by viewModels()` trong Fragment dùng Fragment làm `ViewModelStoreOwner`. Muốn chia sẻ ViewModel giữa nhiều Fragment trong cùng Activity, có thể chọn `by activityViewModels()`; nếu dùng Navigation Component, có thể scope theo graph.

Lựa chọn ViewModel owner quyết định **ViewModel sống đến khi nào**. Nó không thay đổi vòng đời của ViewBinding; dù ViewModel có sống qua thay đổi cấu hình hay back stack, **View root cũ vẫn phải được giải phóng** đúng lúc.

Nếu Fragment hoặc Activity bị hệ điều hành tái tạo sau process death, các object `ViewModel`/`Job` cũ không sống lại; những state quan trọng phải được khôi phục từ `SavedStateHandle` hoặc Room/backend tùy yêu cầu.

## 10. Chuyển một Fragment sang ComposeView theo đúng vòng đời

Khi chuyển dần ứng dụng từ XML/Fragment sang Jetpack Compose, không nhất thiết viết lại toàn bộ navigation trong một lần. Bạn có thể đặt **`ComposeView`** vào màn hình Fragment hiện có; FragmentManager tiếp tục quản lý điều hướng trong khi UI bên trong được mô tả bằng composable.

Tuy nhiên, `ComposeView` chứa một **Composition** — nó cần được dispose khi **View của Fragment** không còn tồn tại, kể cả khi Fragment vẫn sống trong back stack.

### 10.1. ViewCompositionStrategy có ý nghĩa gì?

`ViewCompositionStrategy` quy định **khi nào Composition kết thúc**.

| Strategy | Điều kiện dispose | Phù hợp với |
| --- | --- | --- |
| `DisposeOnDetachedFromWindowOrReleasedFromPool` | Khi View detach, hoặc container pooling giải phóng item theo điều kiện của strategy; là default của ComposeView trong nhiều ngữ cảnh | ComposeView trong Views thông thường, RecyclerView/pooling container |
| `DisposeOnLifecycleDestroyed(lifecycle)` | Khi lifecycle được truyền vào đạt DESTROYED | ComposeView có lifecycle owner cụ thể đã biết |
| `DisposeOnViewTreeLifecycleDestroyed` | Khi owner của View tree tương ứng đạt DESTROYED | **ComposeView trong Fragment** và những View gắn với lifecycle của View tree |

Đối với Fragment, tài liệu Android hướng dẫn dùng:

```kotlin
setViewCompositionStrategy(
    ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
)
```

Đừng mặc định chiến lược dispose dựa trên `Fragment.lifecycle`, vì nó có thể sống **lâu hơn** Composition của View đang được hiển thị.

### 10.2. Fragment chỉ có UI Compose

Ví dụ sau **thay thế**, không chép chung với `LessonFragment` XML ở mục 6. Nó dùng lại `LessonViewModel` từ mục 6:

```kotlin
package com.example.learning

import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.unit.dp
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class ComposeLessonFragment : Fragment() {
    private val viewModel: LessonViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            setViewCompositionStrategy(
                ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
            )
            setContent {
                val state by viewModel.uiState.collectAsStateWithLifecycle()

                MaterialTheme {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(state.message)
                        Text("Đã tải " + state.completedLoads + " lần")
                        Button(
                            onClick = viewModel::refresh,
                            enabled = !state.isLoading
                        ) {
                            Text("Tải lại")
                        }
                    }
                }
            }
        }
    }
}
```

Khi Fragment tạo ComposeView, strategy gắn Composition với `ViewTreeLifecycleOwner`. Khi **View lifecycle** bị destroy, Composition được dispose; khi tạo View mới, một Composition mới có thể đọc `StateFlow` từ ViewModel đang sống.

`collectAsStateWithLifecycle()` trong môi trường View tree được thiết lập đúng sẽ thu thập Flow theo lifecycle owner của Composition. Fragment vẫn chịu trách nhiệm tạo và loại bỏ **View root**, còn Compose quản lý trạng thái render và những hiệu ứng trong Composition.

### 10.3. Còn cần onDestroyView không?

Nếu một Fragment chỉ trả về ComposeView và **không giữ** ViewBinding, adapter, listener hay reference View nào trong property của Fragment, bạn có thể không cần override `onDestroyView()` chỉ để xóa một binding không tồn tại. Tuy nhiên:

- nếu còn field giữ một View, vẫn phải dọn nó;
- nếu đăng ký callback của SDK không lifecycle-aware, vẫn phải unregister;
- nếu Fragment kết hợp XML/RecyclerView/ComposeView, ViewBinding và adapter vẫn theo quy tắc ở mục 5;
- không đặt tác vụ cần tiếp tục sau View lifecycle trong Composition của View.

### 10.4. Khi có nhiều ComposeView

Nếu một layout XML có **nhiều ComposeView**, mỗi View cần có **ID duy nhất và ổn định** để cơ chế saved state không dùng nhầm cùng khóa. Ví dụ XML:

```xml
<androidx.compose.ui.platform.ComposeView
    android:id="@+id/lessonHeaderCompose"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"/>

<androidx.compose.ui.platform.ComposeView
    android:id="@+id/lessonActionsCompose"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"/>
```

Hai phần tử trên chỉ là **các child đặt vào một layout cha hợp lệ**, không phải một file XML có nhiều root. Trong Fragment, áp strategy disposal phù hợp cho từng ComposeView khi tích hợp vào View tree.

## 11. Compose recomposition không phải Fragment recreation

Khi ViewModel phát state mới, Compose có thể **recompose** nội dung trong cùng Composition. Điều đó **không có nghĩa** Fragment đã chạy `onCreateView()` hoặc View owner đã được tạo mới.

| Tình huống | Fragment | View | Compose |
| --- | --- | --- | --- |
| StateFlow phát state mới, màn hình đang mở | Không nhất thiết đổi trạng thái | Có thể là cùng root View | Recomposition để hiển thị |
| Activity đi từ RESUMED xuống STOPPED | Fragment chuyển lifecycle tương ứng | View có thể vẫn tồn tại | Lifecycle-aware collection tạm dừng |
| Fragment mất View khi chuyển back stack | Fragment có thể còn sống | View owner DESTROYED | Composition gắn View bị dispose |
| Quay lại Fragment có View mới | Có thể cùng Fragment instance | View owner mới | Composition mới |
| Activity recreate do đổi cấu hình | Fragment và View có thể được tạo lại | View cũ kết thúc | Composition mới hoặc được khởi tạo lại |

**Rủi ro migration:** Một đoạn code chuyển từ `onViewCreated` sang `LaunchedEffect(Unit)` nhưng vẫn tự động lưu dữ liệu vào server mỗi khi UI xuất hiện. Nếu Composition bị dispose do View cũ bị destroy, effect của Composition mới có thể chạy lại, **dù người dùng không bấm Lưu lần nữa**.

Ví dụ không phù hợp:

```kotlin
@Composable
fun WrongSaveOnScreen(viewModel: NoteViewModel) {
    LaunchedEffect(Unit) {
        viewModel.saveNote() // Sai nếu nghiệp vụ chỉ lưu khi người dùng yêu cầu.
    }
    Text("Ghi chú")
}
```

`NoteViewModel` là kiểu minh họa cho logic lưu ghi chú. Với hành động một lần từ người dùng:

```kotlin
@Composable
fun SaveNoteButton(onSave: () -> Unit) {
    Button(onClick = onSave) {
        Text("Lưu ghi chú")
    }
}
```

Composable có thể được chạy lại nhiều lần; **chỉ callback tương tác** tạo yêu cầu lưu. ViewModel quản lý lưu qua coroutine/repository và có thể dùng Room để giữ dữ liệu bền vững. `LaunchedEffect` vẫn hữu ích cho những hiệu ứng thực sự gắn với Composition và key — điều quan trọng là chọn đúng điều kiện kích hoạt.

## 12. Trường hợp biên thường làm hiểu nhầm vòng đời

### 12.1. Fragment không tạo View

Một Fragment có thể không tạo UI và trả về `null` từ `onCreateView()`. Khi đó **không có View lifecycle owner hợp lệ**, dù Fragment vẫn có `lifecycle` riêng. Gọi `viewLifecycleOwner` khi không tồn tại View sẽ gây `IllegalStateException`.

Không dùng `viewLifecycleOwnerLiveData` hoặc `viewLifecycleOwner` như thể nó luôn tồn tại trên mọi Fragment. Với Fragment không có View, chọn owner khác theo trách nhiệm thật của công việc.

### 12.2. View STOPPED nhưng chưa DESTROYED

`onStop` không đồng nghĩa `onDestroyView`. Với `repeatOnLifecycle(STARTED)`, block thu thập dừng khi View xuống dưới STARTED, nhưng ViewBinding **không cần xóa trong onStop**. Nếu UI quay lại mà View chưa bị destroy, binding vẫn trỏ vào root View cũ.

### 12.3. detach/replace/back stack

`FragmentTransaction.detach` và một số transaction có `addToBackStack` có thể dẫn đến việc **View bị hủy trước Fragment**. Nhưng `replace`/`remove` có nhiều đường điều phối tùy back stack và state manager. Không khẳng định mọi lệnh điều hướng đều tái sử dụng cùng Fragment instance.

Khi muốn chứng minh tình huống “Fragment còn sống sau onDestroyView”, cần **kiểm thử transaction và back stack thực tế**, không chỉ nhìn trạng thái sau xoay Activity.

### 12.4. Process death

Sau khi hệ thống kết thúc tiến trình, tất cả instance Fragment, ViewBinding, ComposeView, ViewModel và Job trong tiến trình cũ đều biến mất. Android có thể khôi phục saved state nếu điều kiện vòng đời cho phép, nhưng **không thể tiếp tục coroutine cũ**.

Trong ứng dụng học Android:

- tiến độ/bài đã lưu: Room, DataStore hoặc backend;
- state giao diện nhỏ cần khôi phục: `SavedStateHandle`, `rememberSaveable` hoặc saved instance state phù hợp;
- đồng bộ offline cần tồn tại ngoài màn hình: WorkManager cùng nguồn dữ liệu lưu bền vững;
- cập nhật Views: chỉ khi owner của View hiện tại hợp lệ.

### 12.5. ViewModelStoreOwner khác View LifecycleOwner

`viewLifecycleOwner` là chủ sở hữu **vòng đời quan sát UI**. `ViewModelStoreOwner` là chủ sở hữu **lưu giữ ViewModel**. Fragment hoặc navigation graph có thể giữ một ViewModel qua một vài lần tạo/hủy View; đừng tự tạo ViewModel mới chỉ vì `onViewCreated` được gọi lại.

## 13. Kiểm thử bằng FragmentScenario

AndroidX `FragmentScenario` là công cụ kiểm thử Fragment trong một Activity thử nghiệm. Nó có thể khởi chạy Fragment ở trạng thái được chọn, `moveToState()` và `recreate()`. Test giao diện cần chạy dưới `androidTest` trên thiết bị/emulator, với AndroidX Fragment Testing, JUnit và AndroidX Test phù hợp.

### 13.1. Xác minh View owner cũ bị destroy sau recreation

Đặt test trong `src/androidTest/java/com/example/learning/LessonFragmentLifecycleTest.kt`:

```kotlin
package com.example.learning

import androidx.fragment.app.testing.launchFragmentInContainer
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNotSame
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LessonFragmentLifecycleTest {
    @Test
    fun viewLifecycleOwnerIsReplacedAfterActivityRecreation() {
        val scenario = launchFragmentInContainer<LessonFragment>()
        lateinit var oldOwner: LifecycleOwner

        scenario.onFragment { fragment ->
            assertNotNull(fragment.view)
            oldOwner = fragment.viewLifecycleOwner
        }

        scenario.recreate()

        scenario.onFragment { fragment ->
            assertNotNull(fragment.view)
            assertNotSame(oldOwner, fragment.viewLifecycleOwner)
            assertEquals(
                Lifecycle.State.DESTROYED,
                oldOwner.lifecycle.currentState
            )
        }
    }
}
```

Test trên chứng minh **owner của View cũ** kết thúc và một **owner mới** xuất hiện khi Activity/Fragment được recreate. Đây **không phải** test chứng minh cùng một instance Fragment được giữ trong back stack; với `scenario.recreate()`, Fragment cũng có thể là một instance mới.

Nếu app dùng theme đặc biệt (ví dụ MaterialComponents), truyền `themeResId` phù hợp vào `launchFragmentInContainer` để tránh crash do theme thiếu thuộc tính.

### 13.2. Kiểm tra STARTED và RESUMED

Đoạn sau nằm **bên trong một hàm test** và dùng các import của ví dụ trước:

```kotlin
val scenario = launchFragmentInContainer<LessonFragment>(
    initialState = Lifecycle.State.STARTED
)

scenario.onFragment { fragment ->
    assertEquals(
        Lifecycle.State.STARTED,
        fragment.viewLifecycleOwner.lifecycle.currentState
    )
}

scenario.moveToState(Lifecycle.State.RESUMED)
scenario.onFragment { fragment ->
    assertEquals(
        Lifecycle.State.RESUMED,
        fragment.viewLifecycleOwner.lifecycle.currentState
    )
}
```

Đoạn này kiểm tra sự thay đổi lifecycle ở các state hiển thị. Nó **không tự chứng minh** collector đã bị hủy khi STOPPED hoặc View đã bị destroy; để kiểm tra những điều đó, bổ sung fake Flow có bộ đếm số subscriber hoặc quan sát `ON_DESTROY` của View owner.

### 13.3. Theo dõi callback với Logcat

Để kiểm tra các transaction có back stack, ghi log trong Fragment:

```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    Log.d("LessonLifecycle", "Fragment onCreate")
}

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    Log.d("LessonLifecycle", "View onViewCreated")
}

override fun onDestroyView() {
    Log.d("LessonLifecycle", "View onDestroyView")
    super.onDestroyView()
}

override fun onDestroy() {
    Log.d("LessonLifecycle", "Fragment onDestroy")
    super.onDestroy()
}
```

**Lưu ý:** Những callback này là mã **minh họa để gộp vào Fragment debug đang có**. Không tạo hai `onViewCreated` hoặc hai `onDestroyView` cùng chữ ký trong một lớp; khi gộp phải giữ cả bước cleanup `_binding = null` của ví dụ mục 6. Import `android.util.Log`.

Ví dụ thứ tự log có thể quan sát trong kịch bản giữ Fragment trong back stack:

```text
Fragment onCreate
View onViewCreated
...
View onDestroyView
[Không nhất thiết có Fragment onDestroy tại đây]
...
View onViewCreated
```

Đây là **một trình tự có thể xảy ra**, không phải thứ tự bắt buộc của mọi loại transaction. Với `FragmentScenario.recreate()`, bạn thường thấy Fragment cũ bị destroy rồi Fragment mới được tạo.

### 13.4. Ma trận kiểm thử

| Ca kiểm tra | Vòng đời cần quan sát | Kết quả mong đợi |
| --- | --- | --- |
| Mở Fragment lần đầu | `onViewCreated` | Binding khác null, UI nhận state |
| Bấm Tải lại, chuyển sang B trên back stack | `onStop`, có thể `onDestroyView` | Không cập nhật root View đã destroy |
| Quay lại từ B | `onViewCreated` nếu View được tạo mới | Collector mới, dữ liệu StateFlow mới nhất |
| Fragment STOPPED rồi STARTED | `repeatOnLifecycle` | Block collect dừng rồi chạy lại |
| Activity recreation | `FragmentScenario.recreate` | Old view owner DESTROYED, new owner hợp lệ |
| Fragment không tạo View | `onCreateView` trả null | Không gọi `viewLifecycleOwner` |
| ComposeView thay XML | `onDestroyView` và Compose strategy | Composition dispose đúng lúc |
| Process death theo quy trình kiểm thử thích hợp | Tái tạo process/saved state | Dữ liệu quan trọng nạp lại từ storage |
| Chuyển A ↔ B nhiều lần | Log callback và Flow subscribers | Không tăng số collector tồn tại không chủ đích |

## 14. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `IllegalStateException` khi đọc `viewLifecycleOwner` | Gọi trước khi View được tạo hoặc sau khi View bị hủy | Dùng trong `onViewCreated` và các đoạn còn owner hợp lệ |
| `_binding!!` null khi callback trả về | Callback sống lâu hơn View | Gắn callback với view owner hoặc unregister trong `onDestroyView` |
| Memory leak Activity/View cũ | Fragment còn trong back stack nhưng giữ binding hoặc listener | Xóa binding và tài nguyên Views đúng hạn |
| Flow phát một state nhưng UI nhận hai callback | Collector trong `fragment.lifecycleScope` được tạo qua nhiều lượt View | Dùng scope của View và tránh đăng ký trùng |
| Vẫn cập nhật UI khi Fragment STOPPED | Chỉ dùng `lifecycleScope.launch { collect }` | `repeatOnLifecycle(STARTED)` hoặc `flowWithLifecycle` |
| Gọi API tải lại liên tục khi quay lại | Tải ở `onViewCreated` mà không xét owner | Điều phối trong ViewModel, theo event hoặc key có chủ đích |
| UI không thấy dữ liệu sau Back | Lưu state chỉ trong View cũ | Dùng StateFlow/VM làm nguồn state; render lại View mới |
| Dùng `observe(this)` cho LiveData hiển thị | Observer gắn Fragment, không gắn View | `observe(viewLifecycleOwner)` |
| Xóa binding trong `onStop` | Nhầm STOPPED với DESTROYED | Xóa trong `onDestroyView` |
| ComposeView còn hiệu ứng không mong muốn | Disposal strategy không phù hợp với Fragment View | `DisposeOnViewTreeLifecycleDestroyed` |
| Fragment mới nhưng ViewModel khác mong đợi | Chọn `ViewModelStoreOwner` sai | Xác định scope Fragment/Activity/navigation graph |
| Dữ liệu mất sau kill process | Giữ dữ liệu duy nhất trong RAM | Room/DataStore/backend; saved state cho dữ liệu UI nhỏ |
| Bấm Lưu một lần nhưng sau recreation lưu tiếp | Đặt `save()` trong composition/observer | Chỉ lưu theo event người dùng hoặc tác vụ có idempotency |
| Test chưa tái tạo View nhưng khẳng định đã test leak | Dùng trạng thái không thực sự gọi `onDestroyView` | Kiểm tra transaction và log/lifecycle thật |

Quy trình chẩn đoán nên bắt đầu từ **owner đang hoạt động**, rồi kiểm tra nơi coroutine/observer đăng ký, thời điểm ViewBinding được xóa và bước tạo lại View. Đừng chữa lỗi bằng `try/catch IllegalStateException` rồi bỏ qua callback, vì nó che cấu trúc vòng đời sai.

## 15. Bài tập: cải tạo Fragment danh sách bài học

**Tình huống:** Ứng dụng học Android có Fragment A là **Danh sách bài học**, Fragment B là **Chi tiết bài**. Dữ liệu danh sách đến từ Room dưới dạng Flow; người dùng nhấn bài trong A để mở B và có thể xoay màn hình ở B rồi quay lại.

**Dữ kiện cho bài thực hành:**

- Fragment A có `RecyclerView`, một `TextView` hiển thị trạng thái và nút **Tải lại**.
- Repository giả lập trả kết quả sau **800 ms**; bản thật có Room Flow.
- ViewModel giữ `isLoading`, `lessons` và `message`.
- UI chỉ cần collect khi View đạt `STARTED` trở lên.
- Hai màn hình có Navigation/back stack; Fragment A **không được giả định có cùng lifetime với View của A**.
- Có thể chạy emulator thường, không yêu cầu thiết bị đặc biệt.

### Yêu cầu thực hiện

1. Vẽ timeline Fragment và View, đánh dấu rõ `onCreateView`, `onDestroyView`, `onDestroy` và đoạn Fragment có thể sống mà View không tồn tại.
2. Tạo `LessonsFragment` dùng ViewBinding nullable, property getter hợp lệ và cleanup trong `onDestroyView`.
3. Trong `onViewCreated`, tạo adapter và gắn listener; không giữ adapter/View ngoài thời gian cần thiết.
4. Thu thập `StateFlow` bằng `viewLifecycleOwner.lifecycleScope` với `repeatOnLifecycle(STARTED)`.
5. Nếu dùng thêm một Flow thông báo, dùng `launch` con để thu thập song song, không gọi hai `collect` dài hạn nối tiếp.
6. Chuyển thao tác tải từ View sang ViewModel; tránh gọi lại chỉ do View được inflate lại.
7. Dùng FragmentManager/Navigation để mở B, thêm vào back stack. Theo dõi log khi View A bị destroy và khi View A xuất hiện lại.
8. Viết một test `FragmentScenario.recreate()` xác minh owner cũ `DESTROYED` và owner mới khác.
9. Chuyển một phần XML sang ComposeView, cấu hình `DisposeOnViewTreeLifecycleDestroyed` và kiểm tra không giữ Composition của View cũ.
10. Giải thích cách giữ dữ liệu quan trọng sau process death và khi nào WorkManager thích hợp.

### Bảng tự đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu vòng đời | Nêu được hai owner và thời điểm View chết trước Fragment |
| ViewBinding | Chỉ tồn tại khi View hợp lệ; `_binding = null` khi `onDestroyView` |
| Flow | Collector theo View owner và `STARTED`, không tích lũy sau Back |
| ViewModel | Không giữ Views; giữ state theo owner riêng |
| Back stack | Không crash/leak nếu View được tạo lại |
| Compose | Composition dispose cùng View tree lifecycle |
| Test | Có bằng chứng owner cũ đạt DESTROYED sau recreation |
| Lưu trữ | Phân biệt state UI, ViewModel và dữ liệu bền vững |

### Gợi ý sau khi tự làm

```kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentLessonBinding.bind(view)

    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.uiState.collect { state ->
                val current = _binding ?: return@collect
                current.statusText.text = state.message
            }
        }
    }
}

override fun onDestroyView() {
    _binding = null
    super.onDestroyView()
}
```

Khung trên chỉ minh họa phần lifecycle, **chưa** cài adapter, listener và tình huống UI lỗi. Hãy hoàn thành theo đề rồi mở/đóng màn hình liên tiếp nhiều lần để phát hiện collector trùng hoặc reference View cũ.

## 16. Câu hỏi tự kiểm tra

**1. Fragment có hai LifecycleOwner nào?**  
Fragment là một LifecycleOwner; nếu nó tạo View, root View có `viewLifecycleOwner` riêng.

**2. Fragment có thể còn tồn tại sau onDestroyView không?**  
Có, đặc biệt trong một số trường hợp FragmentManager giữ nó trên back stack. View cũ đã kết thúc dù Fragment chưa bị hủy.

**3. View lifecycle phát ON_DESTROY trước hay sau callback onDestroyView?**  
**Trước** callback `onDestroyView`.

**4. Có nên gọi viewLifecycleOwner trong onCreate của Fragment không?**  
Không. Tại đó View chưa chắc tồn tại; thường đọc owner trong `onViewCreated`.

**5. lifecycleScope của Fragment có tự hủy khi View bị destroy không?**  
Không nhất thiết; nó phụ thuộc **Fragment lifecycle**, có thể dài hơn View.

**6. viewLifecycleOwner.lifecycleScope có tự tạm dừng collect tại STOPPED không?**  
Không. Cần `repeatOnLifecycle(STARTED)` hoặc `flowWithLifecycle` để collect theo trạng thái hiển thị.

**7. Vì sao xóa ViewBinding trong onDestroyView?**  
Để Fragment không giữ cây View đã bị hủy và gây memory leak hoặc callback UI sai.

**8. observe(this) khác observe(viewLifecycleOwner) như thế nào?**  
`this` gắn observer với Fragment; `viewLifecycleOwner` gắn observer với một lượt sống của View, phù hợp cập nhật UI.

**9. Dùng ComposeView trong Fragment nên chọn disposal strategy nào?**  
Thông thường `DisposeOnViewTreeLifecycleDestroyed` để Composition kết thúc theo lifecycle của View tree.

**10. View bị tạo lại có buộc ViewModel được tạo lại?**  
Không. ViewModel có `ViewModelStoreOwner` riêng và có thể sống qua một hoặc nhiều lượt tạo View.

**11. FragmentScenario.recreate có chứng minh một Fragment instance vẫn tồn tại sau onDestroyView?**  
Không. Nó tái tạo host Activity/Fragment; để kiểm tra cùng instance Fragment trong back stack, phải mô phỏng transaction phù hợp và quan sát chính xác identity/lifecycle.

**12. Dữ liệu đã ghi vào Room có mất khi View của Fragment bị hủy không?**  
Không. View lifecycle chỉ quyết định tồn tại của UI; dữ liệu bền vững trong Room có vòng đời riêng.

**13. WorkManager có giúp giữ ViewBinding sau khi Activity mất không?**  
Không. WorkManager quản lý tác vụ nền, không quản lý Views. Không giữ reference View/Activity trong worker.

## 17. Tài liệu tham khảo chính thức

- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle): vòng đời Fragment, vòng đời View và thứ tự callback.
- [Android Developers — Fragment API, getViewLifecycleOwner](https://developer.android.com/reference/kotlin/androidx/fragment/app/Fragment): khi nào owner của View có thể truy cập và khi nào hết hiệu lực.
- [Android Developers — View binding](https://developer.android.com/topic/libraries/view-binding): mẫu nullable ViewBinding và dọn trong `onDestroyView()`.
- [Android Developers — Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/views/coroutines-views): `repeatOnLifecycle`, `flowWithLifecycle` và `viewLifecycleOwner.lifecycleScope`.
- [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView`, `ViewCompositionStrategy` và chuyển đổi dần.
- [Android Developers — Test your fragments](https://developer.android.com/guide/fragments/test): `FragmentScenario`, `moveToState` và `recreate`.
- [Android Developers — Fragment transactions](https://developer.android.com/guide/fragments/transactions): `replace`, `detach`, `addToBackStack` và FragmentManager.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): ViewModelStoreOwner, state và thay đổi cấu hình.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): tách UI, data layer, repository và nguồn dữ liệu.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền cần lập lịch và lưu bền vững.

**Điều cần ghi nhớ:** **Fragment còn sống không có nghĩa View của Fragment vẫn tồn tại.** Gắn quan sát và coroutine cập nhật giao diện với `viewLifecycleOwner`, dùng `repeatOnLifecycle(STARTED)` khi collect Flow, xóa ViewBinding ở `onDestroyView` và để ViewModel/repository quản lý dữ liệu. Khi chuyển sang ComposeView, dispose Composition cùng vòng đời View tree; kiểm tra cả recreation và back stack thực tế để tránh callback lặp hoặc giữ Views cũ.
