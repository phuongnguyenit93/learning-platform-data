# Thu thập Flow theo viewLifecycleOwner trong màn XML

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Fragment có vòng đời riêng** và **View của Fragment có vòng đời riêng**, từ đó chọn đúng owner khi cập nhật giao diện XML.
2. Thu thập `Flow` hoặc `StateFlow` bằng `viewLifecycleOwner.lifecycleScope` kết hợp `repeatOnLifecycle(Lifecycle.State.STARTED)`.
3. Tổ chức một màn hình **XML + ViewBinding + RecyclerView + ViewModel + Room Flow** để hiển thị trạng thái đang tải, rỗng, có dữ liệu và lỗi.
4. Nhận diện các lỗi như thu thập bằng `fragment.lifecycleScope`, tạo collector trong `onStart()`, dùng `launchWhenStarted` cho công việc không phù hợp hoặc giữ reference đến binding sau `onDestroyView()`.
5. Phân biệt lifecycle-aware collection trong Fragment XML với `collectAsStateWithLifecycle()` trong Jetpack Compose khi chuyển đổi giao diện từng phần.
6. Kiểm thử việc dừng/khởi động lại collector khi người dùng rời màn hình, tái tạo view, xoay thiết bị và dữ liệu Room đổi do WorkManager đồng bộ.

## 1. Bối cảnh: ứng dụng Compose vẫn có những màn hình Fragment XML

Ứng dụng Android hiện đại có thể được xây bằng **Kotlin và Jetpack Compose**, nhưng một số màn hình cũ vẫn sử dụng **Fragment + layout XML**, `RecyclerView` và `ViewBinding`. Khi chuyển đổi dần, ViewModel/Repository thường được dùng chung bởi cả màn hình XML lẫn các màn hình Compose.

Giả sử ứng dụng sổ tay có:

- `NotesFragment` hiển thị ghi chú bằng `RecyclerView`.
- `NotesViewModel` phát `StateFlow<NotesUiState>`.
- Repository quan sát dữ liệu ghi chú trong **Room** thông qua `Flow`.
- Một **WorkManager** đồng bộ ghi chú khi có mạng và ghi kết quả về Room.
- Các màn hình mới viết bằng Compose, nhưng màn hình danh sách cũ vẫn dùng XML.

Khi người dùng mở danh sách, Flow cần cập nhật các thành phần XML. Khi Fragment bị đưa vào back stack và **View bị hủy**, việc cập nhật `TextView` hay `RecyclerView` cũ không còn hợp lệ. Khi quay lại, Android có thể tạo **View mới** cho cùng một instance Fragment, nên collector cũng phải gắn với View mới đó.

**Nguyên tắc trung tâm:** nếu Flow được thu thập để **cập nhật view của một Fragment**, hãy gắn collector với **`viewLifecycleOwner`**, không chỉ với lifecycle của Fragment.

## 2. Fragment lifecycle khác View lifecycle như thế nào?

Một Fragment có hai vòng đời cần phân biệt:

1. **Fragment lifecycle** — theo instance Fragment: `onCreate()`, `onStart()`, `onStop()`, `onDestroy()`...
2. **Fragment view lifecycle** — theo instance của cây View: tạo trong `onCreateView()` hoặc qua layout ID, sẵn sàng trong `onViewCreated()`, cuối cùng bị hủy trong `onDestroyView()`.

Một Fragment có thể **vẫn tồn tại** sau khi cây View của nó đã bị loại bỏ, ví dụ khi được đưa vào back stack trong một luồng điều hướng. Sau đó Fragment có thể tạo một cây View mới mà không tạo lại ViewModel của chính Fragment.

### Minh họa hai vòng đời

```mermaid
sequenceDiagram
    participant FM as FragmentManager
    participant F as NotesFragment
    participant V as View lifecycle
    participant C as Flow collector

    FM->>F: onCreate()
    FM->>F: Tạo view
    F->>V: onViewCreated()
    V->>C: STARTED → bắt đầu collect
    C->>V: Cập nhật RecyclerView
    FM->>F: Rời màn hình / đưa vào back stack
    V->>C: Dưới STARTED → hủy block collect
    FM->>F: onDestroyView()
    V->>C: DESTROYED → hủy view lifecycleScope
    FM->>F: Quay lại màn hình
    F->>V: Tạo view mới, onViewCreated()
    V->>C: STARTED → collector mới cho view mới
```

Sơ đồ diễn tả một tình huống phổ biến. Trình tự chính xác của các callback phụ thuộc Navigation/FragmentManager và thao tác điều hướng; không phải mỗi lần rời màn hình đều gây `onDestroyView()` ngay.

| Đối tượng | Thường tồn tại đến khi nào? | Phù hợp giữ gì? |
| --- | --- | --- |
| **Fragment instance** | Tới khi Fragment thực sự bị loại bỏ | Điều phối màn hình, tham chiếu ViewModel |
| **Fragment View** | Tới `onDestroyView()` | ViewBinding, RecyclerView, click listeners |
| **viewLifecycleOwner** | Một owner **mới cho mỗi cây View** | Coroutine cập nhật giao diện của View đó |
| **Fragment.lifecycleScope** | Theo lifecycle **Fragment** | Tác vụ liên quan Fragment, không nắm giữ View cũ |
| **ViewModel** | Theo `ViewModelStoreOwner` được chọn | State và logic trình bày, có thể sống qua việc tái tạo View |
| **Room** | Dữ liệu đã lưu bền vững trên thiết bị | Bản ghi ghi chú và trạng thái đồng bộ |

Từ bảng này, lỗi rất dễ thấy: một coroutine thuộc `Fragment.lifecycleScope` có thể **vẫn còn sống sau `onDestroyView()`** và tiếp tục gọi hàm cập nhật binding cũ.

## 3. Vì sao Flow không tự ngừng chỉ vì view đã biến mất?

Kotlin `Flow` là một luồng bất đồng bộ. Với nhiều Flow lạnh (*cold flow*), công việc upstream bắt đầu khi có collector và kết thúc khi việc collect bị hủy hoặc Flow hoàn tất. `StateFlow` là hot flow và luôn giữ giá trị gần nhất.

Nếu viết:

```kotlin
// Sai khi block này cập nhật Fragment View:
lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        render(state)
    }
}
```

`lifecycleScope` ở đây thuộc Fragment nếu được gọi trực tiếp trong `Fragment`. Scope chỉ tự hủy khi **Fragment DESTROYED**, không phải ngay khi **Fragment View DESTROYED**.

Hậu quả có thể là:

- `render()` gọi `binding` sau khi `_binding = null`, dẫn đến exception.
- Nếu lambda giữ binding cũ, View/Activity context có thể bị giữ không cần thiết.
- Khi View mới được tạo và collector mới xuất hiện, có nguy cơ hai collector cập nhật hai cây View khác nhau.
- Collector tiếp tục làm công việc UI khi màn hình không còn STARTED, gây tiêu tốn tài nguyên.

**Giải pháp:** vòng đời dùng để thu thập UI Flow phải là **view lifecycle**, và collection chỉ chạy trong khoảng trạng thái UI cần quan sát.

## 4. Mẫu khuyến nghị: viewLifecycleOwner + repeatOnLifecycle

Đây là mẫu cốt lõi của bài:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)

    val owner = viewLifecycleOwner

    owner.lifecycleScope.launch {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.uiState.collect { state ->
                render(state)
            }
        }
    }
}
```

### Từng API đóng vai trò gì?

- **`viewLifecycleOwner`:** owner đại diện cho View đang tồn tại. Đọc trong `onViewCreated()` là thời điểm thích hợp vì cây View đã được tạo.
- **`owner.lifecycleScope.launch`:** coroutine cha bị hủy khi lifecycle của **View** đến DESTROYED.
- **`repeatOnLifecycle(STARTED)`:** chạy block khi lifecycle đạt tối thiểu STARTED; **hủy block** khi xuống dưới STARTED; khi trở lại STARTED, block được chạy lại.
- **`viewModel.uiState.collect`:** chỉ cập nhật UI từ những giá trị phát trong giai đoạn collector đang hoạt động. Với `StateFlow`, collector mới nhận giá trị hiện hành ngay khi thu thập lại.

**Không cần tự gọi `job.cancel()` trong `onStop()` cho mẫu này.** Chính `repeatOnLifecycle` và view lifecycle scope đã điều phối việc hủy/khởi động lại theo vòng đời.

### Tại sao dùng STARTED?

`Lifecycle.State.STARTED` là lựa chọn thường dùng khi thu thập dữ liệu để **cập nhật view hiển thị**. Khi màn hình không còn đạt STARTED, collection dừng, giảm các cập nhật không cần thiết.

Nếu một nghiệp vụ đặc biệt chỉ muốn cập nhật khi người dùng thực sự tương tác với màn hình ở foreground, có thể cân nhắc `RESUMED`. Nhưng hãy chọn trạng thái theo yêu cầu UI và kiểm thử thực tế, không mặc định mọi collector đều phải RESUMED.

**Cần phân biệt:** collection UI bị hủy khi STOPPED, nhưng **Room, ViewModel hoặc WorkManager không vì thế mà bị dừng vĩnh viễn**. Các nguồn dữ liệu này có vòng đời riêng.

## 5. Không tạo collector trong onStart rồi quên dọn

Một cách viết thường gây lỗi:

```kotlin
override fun onStart() {
    super.onStart()

    lifecycleScope.launch {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

Mỗi lần Fragment vào `onStart()`, đoạn trên tạo **coroutine mới**. `lifecycleScope` của Fragment không tự hủy khi `onStop()`, nên các collector trước có thể vẫn sống. Sau nhiều lần đi tới/quay lại, số collector có thể tăng.

Một cách viết sai khác:

```kotlin
override fun onViewCreated(view: View, state: Bundle?) {
    super.onViewCreated(view, state)

    viewLifecycleOwner.lifecycleScope.launch {
        viewModel.uiState.collect { value ->
            render(value)
        }
    }
}
```

Cách này **an toàn hơn về việc hủy khi View DESTROYED**, nhưng vẫn thu thập khi View ở trạng thái thấp hơn STARTED, vì `viewLifecycleOwner.lifecycleScope` đơn lẻ **không tự pause/hủy collector ở STOPPED**. Nó không đáp ứng yêu cầu dừng công việc UI khi view không hiển thị.

Vì vậy hãy dùng **cả hai**: `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle(Lifecycle.State.STARTED)`.

## 6. Chuẩn bị một màn hình XML dùng ViewBinding

Ví dụ thực hành hiển thị danh sách ghi chú, trạng thái tải/rỗng/lỗi và nút thử lại. Giả sử dự án đã bật **ViewBinding** trong cấu hình Android Gradle, có RecyclerView và các thư viện AndroidX Lifecycle phù hợp.

Ví dụ `res/layout/fragment_notes.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <ProgressBar
        android:id="@+id/loadingIndicator"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center_horizontal"
        android:visibility="gone" />

    <TextView
        android:id="@+id/message"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:padding="8dp"
        android:visibility="gone" />

    <Button
        android:id="@+id/retryButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Thử lại"
        android:visibility="gone" />

    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/notesList"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

</LinearLayout>
```

Tên XML `fragment_notes.xml` sinh ra lớp `FragmentNotesBinding` khi ViewBinding bật.

### Mẫu ViewBinding đúng cho Fragment

```kotlin
private var _binding: FragmentNotesBinding? = null

private val binding: FragmentNotesBinding
    get() = requireNotNull(_binding) {
        "Fragment view chưa sẵn sàng hoặc đã bị hủy."
    }
```

**Không khai báo binding là field `lateinit` rồi giữ nguyên vô thời hạn**. Mỗi lần View được tạo, cần bind cây View mới. Khi `onDestroyView()`, xóa tham chiếu binding để Fragment không giữ cây View đã bị hủy.

## 7. Room trả về Flow, Repository không biết chi tiết XML

Một ví dụ nguồn dữ liệu cục bộ:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes ORDER BY updatedAtMillis DESC"
    )
    fun observeAllNotes(): Flow<List<NoteEntity>>
}
```

Repository biến entity thành model hiển thị:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

data class NoteRowUi(
    val id: Long,
    val title: String,
    val preview: String
)

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteRowUi>>
}

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {
    override fun observeNotes(): Flow<List<NoteRowUi>> =
        dao.observeAllNotes().map { entities ->
            entities.map { entity ->
                NoteRowUi(
                    id = entity.id,
                    title = entity.title,
                    preview = entity.body.take(80)
                )
            }
        }
}
```

Khi một ghi chú được thêm, sửa hoặc đồng bộ từ server về Room, query quan sát có thể phát danh sách mới. Repository **không giữ reference đến Fragment, ViewBinding hoặc RecyclerView**.

**Quan trọng với WorkManager:** worker đồng bộ ghi dữ liệu mới vào Room; UI cập nhật khi Flow phát thay đổi, không vì Fragment giữ một coroutine chạy nền mãi mãi. Đồng bộ bền vững không nên được điều phối bằng collector UI trong `viewLifecycleOwner`.

## 8. ViewModel biến Flow Room thành StateFlow UI

Xây dựng `NotesUiState` rõ ràng để Fragment không phải suy đoán màn hình đang tải hay đã rỗng:

```kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState
    data object Empty : NotesUiState

    data class Content(
        val notes: List<NoteRowUi>
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}
```

Một ViewModel minh họa nguồn dữ liệu Room. Nút **Thử lại** làm **đăng ký lại stream** nếu việc đọc dữ liệu đã lỗi; nó không tự thực hiện refresh từ mạng:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {

    private val reloadVersion = MutableStateFlow(0L)

    @OptIn(ExperimentalCoroutinesApi::class)
    val uiState: StateFlow<NotesUiState> =
        reloadVersion
            .flatMapLatest {
                repository.observeNotes()
                    .map<List<NoteRowUi>, NotesUiState> { notes ->
                        if (notes.isEmpty()) {
                            NotesUiState.Empty
                        } else {
                            NotesUiState.Content(notes)
                        }
                    }
                    .onStart {
                        emit(NotesUiState.Loading)
                    }
                    .catch {
                        emit(
                            NotesUiState.Error(
                                "Không đọc được ghi chú đã lưu."
                            )
                        )
                    }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState.Loading
            )

    fun retryLocalRead() {
        reloadVersion.update { it + 1L }
    }
}
```

### Đọc chính xác luồng trên

- `repository.observeNotes()` là nguồn sự thật từ Room.
- `map` biến list thành `Empty` hoặc `Content`.
- `onStart` hiển thị `Loading` khi một lượt theo dõi mới bắt đầu.
- `catch` xử lý lỗi từ upstream và phát `Error` mà không làm collector UI bị crash.
- `reloadVersion` cho phép **resubscribe** sau lỗi đọc dữ liệu cục bộ. `flatMapLatest` thay lần thu cũ bằng lần thu mới.
- `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), ...)` biến luồng thành `StateFlow` với giá trị hiện hành. Khi không còn subscriber, upstream có thể dừng sau khoảng chờ 5 giây, nhưng **không dừng ngay lập tức ở STOPPED**.
- `retryLocalRead()` **không đồng nghĩa gọi API mạng**. Làm mới từ server cần một use case/Repository riêng, có trạng thái chạy/lỗi riêng và chính sách offline phù hợp.

**Giới hạn:** ở code này, một danh sách Room mới rỗng sau khi thành công được coi là Empty; dữ liệu ban đầu Loading chỉ phản ánh việc chưa có emission từ nguồn hiện tại. Một màn hình với cache offline và đồng bộ mạng cần có thêm trạng thái làm mới phụ để không xóa danh sách đang xem chỉ vì mạng lỗi.

### Vì sao không để Fragment tự thu Flow từ Room?

Nếu Fragment vừa truy vấn DAO vừa gắn quyền mạng và tự điều khiển request, logic khó chia sẻ khi màn hình được chuyển sang Compose. Đặt quy tắc ở Repository/ViewModel để Fragment XML chỉ nhận **state đã sẵn sàng hiển thị**, phù hợp kiến trúc nhiều màn hình.

## 9. RecyclerView: ListAdapter và ID ổn định

Để hiển thị ghi chú từ `StateFlow`, dùng `RecyclerView` với `ListAdapter` và `DiffUtil.ItemCallback`, thay vì tạo một adapter mới mỗi lần Flow phát.

Ví dụ layout một hàng `res/layout/row_note.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="12dp">

    <TextView
        android:id="@+id/title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <TextView
        android:id="@+id/preview"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
```

Adapter:

```kotlin
import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

class NotesAdapter(
    private val onOpen: (Long) -> Unit
) : ListAdapter<NoteRowUi, NotesAdapter.Holder>(DIFF) {

    class Holder(
        private val binding: RowNoteBinding,
        private val onOpen: (Long) -> Unit
    ) : RecyclerView.ViewHolder(binding.root) {

        fun bind(note: NoteRowUi) {
            binding.title.text = note.title
            binding.preview.text = note.preview
            binding.root.setOnClickListener {
                onOpen(note.id)
            }
        }
    }

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): Holder {
        val binding = RowNoteBinding.inflate(
            LayoutInflater.from(parent.context),
            parent,
            false
        )
        return Holder(binding, onOpen)
    }

    override fun onBindViewHolder(
        holder: Holder,
        position: Int
    ) {
        holder.bind(getItem(position))
    }

    companion object {
        private val DIFF = object : DiffUtil.ItemCallback<NoteRowUi>() {
            override fun areItemsTheSame(
                oldItem: NoteRowUi,
                newItem: NoteRowUi
            ): Boolean = oldItem.id == newItem.id

            override fun areContentsTheSame(
                oldItem: NoteRowUi,
                newItem: NoteRowUi
            ): Boolean = oldItem == newItem
        }
    }
}
```

`DiffUtil` dùng ID để xác định **cùng bản ghi** và so sánh nội dung để cập nhật hàng. Cơ chế này tương ứng về mặt ý nghĩa với việc đặt key theo ID trong `LazyColumn` của Compose, dù API triển khai khác nhau.

**Lưu ý:** trong UI thực, mọi thay đổi của `NoteRowUi` nên tạo object/list bất biến mới để `ListAdapter` có thể tính diff chính xác. Không cập nhật cùng một list mutable rồi gửi lại reference đó một cách tùy tiện.

## 10. Ví dụ hoàn chỉnh: NotesFragment thu StateFlow theo viewLifecycleOwner

Sau khi có `fragment_notes.xml`, `row_note.xml`, `NotesAdapter` và ViewModel, Fragment có thể được viết:

```kotlin
import android.os.Bundle
import android.view.View
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import kotlinx.coroutines.launch

class NotesFragment : Fragment(R.layout.fragment_notes) {

    // Dự án thực cần ViewModelProvider.Factory hoặc DI nếu VM có Repository.
    private val viewModel: NotesViewModel by viewModels()

    private var _binding: FragmentNotesBinding? = null
    private val binding: FragmentNotesBinding
        get() = requireNotNull(_binding)

    private val notesAdapter = NotesAdapter { noteId ->
        openNote(noteId)
    }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        _binding = FragmentNotesBinding.bind(view)

        binding.notesList.apply {
            layoutManager = LinearLayoutManager(requireContext())
            adapter = notesAdapter
        }

        // Đăng ký click listener một lần trên View mới.
        binding.retryButton.setOnClickListener {
            viewModel.retryLocalRead()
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

    private fun render(state: NotesUiState) {
        val b = binding

        b.loadingIndicator.isVisible =
            state is NotesUiState.Loading

        b.notesList.isVisible =
            state is NotesUiState.Content

        b.retryButton.isVisible =
            state is NotesUiState.Error

        b.message.isVisible =
            state is NotesUiState.Empty ||
                state is NotesUiState.Error

        when (state) {
            NotesUiState.Loading -> Unit

            NotesUiState.Empty -> {
                b.message.text = "Chưa có ghi chú."
                notesAdapter.submitList(emptyList())
            }

            is NotesUiState.Content -> {
                notesAdapter.submitList(state.notes)
            }

            is NotesUiState.Error -> {
                b.message.text = state.message
                notesAdapter.submitList(emptyList())
            }
        }
    }

    private fun openNote(noteId: Long) {
        // Điều hướng bằng ID ghi chú qua Navigation hoặc callback thích hợp.
        // Ví dụ: findNavController().navigate(... noteId ...)
    }

    override fun onDestroyView() {
        // Gỡ adapter để không giữ RecyclerView của cây View cũ.
        binding.notesList.adapter = null
        _binding = null

        super.onDestroyView()
    }
}
```

### Những điểm cần kiểm tra trong ví dụ

1. `Fragment(R.layout.fragment_notes)` để FragmentManager tạo view từ XML; `FragmentNotesBinding.bind(view)` dùng **chính View đã tạo**.
2. `onViewCreated()` là điểm thiết lập adapter, listener và collector cho cây View mới.
3. `viewLifecycleOwner.lifecycleScope` hủy khi view lifecycle kết thúc.
4. `repeatOnLifecycle(STARTED)` dừng và chạy lại khối collect theo trạng thái hiển thị.
5. `render()` không chạy trong một coroutine thu bằng Fragment lifecycle độc lập; nó gắn với collector của View.
6. `onDestroyView()` gỡ adapter và xóa binding cũ.
7. ViewModel không giữ `FragmentNotesBinding`, `TextView` hoặc `RecyclerView`.

**Giả định tích hợp:** vì `NotesViewModel` nhận `NotesRepository` qua constructor, `by viewModels()` cần một factory hoặc DI đã cấu hình (ví dụ Hilt, một `ViewModelProvider.Factory` thích hợp). Đoạn Fragment tập trung vào lifecycle collection chứ không phải cách wiring DI. Không thêm constructor rỗng chỉ để làm ví dụ “chạy” rồi che mất dependency thật.

**Về chuỗi:** bản sản phẩm phải chuyển các nhãn “Thử lại”, “Chưa có ghi chú”, lỗi… sang `strings.xml` và thiết kế accessibility, dark mode theo guideline Android; chuỗi hardcode ở đây dùng để minh họa logic màn hình.

## 11. Điều gì xảy ra khi người dùng chuyển màn hình?

Giả sử người dùng mở danh sách ghi chú rồi vào màn hình chi tiết:

```text
NotesFragment [STARTED]
    |
    +-- collect(uiState)
    |
    +-- Người dùng mở NoteDetails
            |
            +-- NotesFragment view xuống dưới STARTED
            |      |
            |      +-- repeatOnLifecycle hủy block collect
            |
            +-- Nếu View bị hủy:
            |      |
            |      +-- viewLifecycleScope bị hủy
            |      +-- _binding = null
            |
            +-- Khi quay lại:
                   |
                   +-- View mới được tạo nếu cần
                   +-- onViewCreated gắn collector mới
                   +-- StateFlow phát state mới nhất
```

**Đừng gọi `viewModel.refresh()` chỉ vì `onResume()` chạy**, trừ khi có yêu cầu nghiệp vụ và điều kiện tránh tải lặp. Room Flow thường đã có khả năng phát dữ liệu mới nhất khi màn hình thu thập lại.

Nếu khi rời màn hình View chưa bị hủy, `repeatOnLifecycle` vẫn hủy collector khi lifecycle xuống dưới STARTED. Khi quay lại STARTED, collector được chạy lại với cây View hiện có.

### StateFlow và dữ liệu cập nhật khi Fragment đang STOPPED

Giả sử WorkManager đồng bộ ba ghi chú mới vào Room lúc Fragment ở nền. ViewModel có `stateIn` để lưu trạng thái hiện hành, nhưng `SharingStarted.WhileSubscribed(5_000)` có thể dừng upstream sau thời gian không còn subscriber.

Khi màn hình quay lại STARTED, UI collector hoạt động trở lại và `StateFlow` phát giá trị hiện hành, rồi upstream Room có thể được thu lại. Người dùng sẽ thấy dữ liệu mới sau khi nguồn Room phát. Không nên cho rằng **view collector ở nền vẫn phải chạy** để ứng dụng đồng bộ được.

## 12. Khi có nhiều Flow: thu song song, không thu nối tiếp

Giả sử ViewModel cung cấp:

- `uiState: StateFlow<NotesUiState>` cho nội dung danh sách.
- `syncStatus: StateFlow<SyncUiState>` cho trạng thái đồng bộ.

Cách sai:

```kotlin
owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    viewModel.uiState.collect { render(it) }

    // Hầu như không bao giờ đến được dòng này,
    // vì StateFlow không tự kết thúc:
    viewModel.syncStatus.collect { renderSync(it) }
}
```

Thay bằng các coroutine con độc lập trong **cùng block repeatOnLifecycle**:

```kotlin
owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        launch {
            viewModel.uiState.collect { render(it) }
        }

        launch {
            viewModel.syncStatus.collect { renderSync(it) }
        }
    }
}
```

Với cách này, cả hai collector cùng hoạt động khi view đạt STARTED và đều bị hủy khi view xuống dưới STARTED. `renderSync()` ở đây chỉ là hàm minh họa cập nhật một nhãn đồng bộ.

**Tùy chọn khác:** nếu hai Flow cần tạo **một trạng thái UI nhất quán**, có thể dùng `combine` trong ViewModel/Repository rồi phát một `UiState` thống nhất; Fragment chỉ cần một collector.

### Khi nào dùng flowWithLifecycle?

Với một Flow đơn, bạn cũng có thể dùng `flowWithLifecycle()`:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.flowWithLifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

owner.lifecycleScope.launch {
    viewModel.uiState
        .flowWithLifecycle(owner.lifecycle, Lifecycle.State.STARTED)
        .collect { state ->
            render(state)
        }
}
```

`flowWithLifecycle` hữu ích cho pipeline đơn. Khi có **nhiều Flow** cần thu theo lifecycle, `repeatOnLifecycle` với các coroutine con thường dễ kiểm soát hơn. Vị trí của operator trước/sau `flowWithLifecycle` có thể ảnh hưởng upstream và hiệu năng; cần hiểu pipeline trước khi bố trí.

## 13. ViewBinding và DataBinding: đừng nhầm lifecycleOwner

Hai công nghệ có tên gần nhau nhưng xử lý khác nhau:

**ViewBinding** tạo lớp cho bạn truy cập view theo ID. Nó **không** có thuộc tính `lifecycleOwner` để tự thu `Flow`. Bạn cần thu Flow bằng `repeatOnLifecycle` rồi cập nhật các view hoặc adapter.

**DataBinding** (Android Data Binding Library) có thể gắn `lifecycleOwner` để các binding expressions quan sát `LiveData` theo lifecycle. Ví dụ mẫu:

```kotlin
// Chỉ dành cho DataBinding binding phù hợp, KHÔNG phải ViewBinding.
binding.lifecycleOwner = viewLifecycleOwner
binding.viewModel = viewModel
```

Điều này **không có nghĩa DataBinding tự thu mọi Kotlin Flow** trong XML như LiveData. Nếu đang dùng `StateFlow`, cần cơ chế quan sát tương thích: thu ở Fragment bằng `repeatOnLifecycle`, hoặc chuyển thành LiveData khi có lý do và hiểu vòng đời tương ứng.

### Màn hình XML có sẵn LiveData thì sao?

Cách quan sát LiveData đã đúng theo View owner thường là:

```kotlin
viewModel.notesLiveData.observe(viewLifecycleOwner) { notes ->
    notesAdapter.submitList(notes)
}
```

Nếu chuyển dần từ LiveData sang StateFlow, thay đoạn quan sát bằng collector lifecycle-aware. **Không giữ đồng thời cả LiveData observer và Flow collector cập nhật cùng một adapter** nếu không có quy tắc, vì dễ gây cập nhật trùng hoặc state nhảy liên tục.

| Nguồn | Cách kết nối UI XML phù hợp |
| --- | --- |
| `LiveData<T>` | `observe(viewLifecycleOwner) { ... }` |
| `Flow<T>` | `viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle` |
| `StateFlow<T>` | Giống Flow; nhận giá trị hiện hành khi collector chạy lại |
| DataBinding expression với LiveData | `binding.lifecycleOwner = viewLifecycleOwner` |
| ViewBinding | Cần cập nhật view thủ công từ collector/observer |

## 14. Không dùng launchWhenStarted như lựa chọn mặc định cho Flow UI

Bạn có thể bắt gặp mẫu cũ:

```kotlin
// Không nên chọn làm mặc định khi thay thế repeatOnLifecycle:
viewLifecycleOwner.lifecycleScope.launchWhenStarted {
    viewModel.uiState.collect { render(it) }
}
```

Các API `launchWhenStarted` / `whenStarted` từng được sử dụng để tạm dừng coroutine khi lifecycle không còn đạt trạng thái yêu cầu. Nhưng **tạm dừng coroutine** không giống **hủy block collection và chạy lại**. Với những Flow có upstream cần điều phối tài nguyên, việc chỉ suspend có thể làm upstream tiếp tục hoạt động không như mong muốn.

**Mẫu được khuyến nghị để thu Flow phục vụ UI là `repeatOnLifecycle`.** Nó hủy block khi xuống dưới trạng thái yêu cầu và khởi động lại khi vào trạng thái đó.

### Một số điểm dễ hiểu sai

- `repeatOnLifecycle` **không tự tạo lại ViewModel** mỗi lần STARTED.
- Hủy collector UI không đồng nghĩa dữ liệu Room hoặc backend bị xóa.
- Với `StateFlow`, khi collector chạy lại, nó nhận **giá trị mới nhất**, không nhất thiết nhận lại mọi giá trị trung gian phát khi STOPPED.
- Với `SharedFlow` dạng sự kiện không replay, event phát khi UI STOPPED có thể không đến UI; không nên mặc định nó có cơ chế queue.
- Nếu upstream là hot flow đang chạy ở một scope khác, việc hủy collector UI **không buộc hot producer dừng**. `stateIn/shareIn` và chính sách SharingStarted sẽ quyết định vòng đời upstream.

## 15. Phân biệt StateFlow hiển thị và event một lần

**StateFlow** phù hợp cho những gì UI có thể đọc lại để dựng trạng thái: danh sách, tiến độ, lỗi hiển thị bền cho tới khi người dùng xử lý, thông báo đồng bộ.

Nhưng những event như **“Mở màn hình chi tiết ngay”** hoặc **“Hiện Snackbar một lần”** có đặc tính khác.

Ví dụ:

- Người dùng nhấn một hàng → Fragment gọi callback điều hướng ngay từ click listener, không cần một Flow dùng lại.
- Một lỗi tải dữ liệu cần tồn tại khi quay lại màn hình → thể hiện nó bằng UI state hoặc state có thể khôi phục.
- Một Snackbar không quan trọng phát trong lúc view STOPPED → sản phẩm có thể chấp nhận bỏ qua, nhưng cần quyết định rõ.

Không dùng `SharedFlow(replay = 0)` rồi kỳ vọng chắc chắn nhận được **mọi** sự kiện khi Fragment STOPPED; collector đã bị hủy nên một event không có replay có thể mất.

Ngược lại, không biến một lệnh điều hướng thành `StateFlow` được phát lại vô hạn mà không có quy tắc tiêu thụ: khi view quay lại STARTED, bạn có thể điều hướng **lần nữa**.

**Nguyên tắc:** mô hình hóa những gì phải tiếp tục thấy khi quay lại màn hình dưới dạng **state**, còn tác dụng phụ cần cơ chế điều phối một lần, gắn với owner thích hợp và yêu cầu UX.

## 16. Phần nào nên chạy trong Fragment, phần nào thuộc ViewModel/WorkManager?

| Công việc | Nơi phù hợp | Vì sao |
| --- | --- | --- |
| Cập nhật `TextView`, `RecyclerView`, visibility | Fragment, từ view-lifecycle collector | Chỉ hợp lệ khi view tồn tại và hoạt động |
| Xử lý click listener trên View XML | Fragment `onViewCreated()` | Gắn với cây view cụ thể |
| Biến Room Flow thành UI state | ViewModel/Repository | Tách logic khỏi XML và dễ tái sử dụng với Compose |
| Lưu một ghi chú | Repository, được gọi từ ViewModel | Không phụ thuộc tuổi thọ RecyclerView |
| Đồng bộ bản ghi ngoại tuyến | WorkManager + Repository/Room | Cần bền vững khi rời màn hình |
| Khôi phục state tìm kiếm nhỏ | ViewModel + SavedStateHandle khi phù hợp | Sống qua tái tạo cấu hình, có cơ chế khôi phục giới hạn |
| Hiển thị dữ liệu ghi chú đã lưu lâu dài | Room | ViewModel không phải database |
| Điều hướng theo click | Route/Fragment hoặc event được điều phối rõ | Không giữ NavController trong Repository |

**Không gọi WorkManager từ collector mỗi lần Room phát danh sách.** Nếu việc lên lịch work là tác dụng phụ nghiệp vụ, hãy thực hiện khi người dùng tạo/sửa ghi chú hoặc trong Repository/domain flow thích hợp, có cơ chế unique work/idempotency. Nếu không, mỗi lần collector chạy lại STARTED có thể vô tình lên lịch lặp.

### Dữ liệu offline khi màn hình không tồn tại

Mất mạng không làm Room ngừng phát những gì đã lưu. Khi Fragment quay lại, collector mới có thể đọc danh sách cập nhật từ Room; worker đồng bộ hoạt động độc lập. Không nên dùng một coroutine trong `Fragment.lifecycleScope` để “giữ đồng bộ còn chạy” chỉ vì người dùng có thể rời màn hình.

## 17. Di chuyển từng màn hình từ XML sang Compose

Trong quá trình chuyển đổi, các màn hình cũ và mới có thể cùng dùng một ViewModel/Repository. Điều khác biệt chủ yếu là **cách UI kết nối tới state**.

### Với Fragment XML

```kotlin
val owner = viewLifecycleOwner

owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

### Với composable Compose

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(state = state)
}
```

`NotesScreen` là composable hiển thị state do ứng dụng định nghĩa. `collectAsStateWithLifecycle()` thu state theo lifecycle thích hợp cho Compose trên Android; không cần đặt `viewLifecycleOwner.repeatOnLifecycle` thủ công trong chính phần thân composable.

### Khi nhúng ComposeView trong Fragment XML

Nếu chuyển **một phần** layout XML sang Compose bằng `ComposeView`, cần chọn chiến lược dispose composition phù hợp với **vòng đời View của Fragment**, chẳng hạn:

```kotlin
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy

// Trong onViewCreated, khi đã có tham chiếu ComposeView:
composeView.setViewCompositionStrategy(
    ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
)

composeView.setContent {
    NotesRoute(viewModel)
}
```

Ở Fragment, `ViewTreeLifecycleOwner` được thiết lập cho cây view phù hợp; chiến lược trên giúp composition gắn với vòng đời View thay vì bị giữ lại sau khi view bị loại bỏ.

**Không tạo một collector XML thứ hai để cập nhật cùng những composable đã tự đọc StateFlow** nếu không cần: tránh hai đường phản ánh cùng state và khó truy lỗi.

## 18. Kiểm thử lifecycle: quan sát khi STARTED, ngừng khi STOPPED

Một unit test Flow ở ViewModel có thể kiểm tra danh sách được ánh xạ đúng, nhưng nó **không chứng minh** Fragment hủy collector khi view không hiển thị. Bạn cần thêm kiểm thử lifecycle ở tầng UI/instrumentation.

### Ma trận kiểm thử

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Tạo View, đưa view lifecycle tới STARTED | Collector bắt đầu; UI nhận `StateFlow.value` hiện hành |
| Flow phát danh sách mới khi STARTED | Adapter hiển thị item mới |
| View lifecycle xuống dưới STARTED | Block collect bị hủy, không tiếp tục render vào view không hoạt động |
| Quay lại STARTED với View còn tồn tại | Block collect chạy lại; StateFlow phát state hiện hành |
| `onDestroyView()` | Scope của View bị hủy; binding gán null; adapter được tháo |
| Fragment tạo cây View mới | onViewCreated gắn collector mới cho View mới |
| WorkManager cập nhật Room khi UI STOPPED | Dữ liệu vẫn bền; khi STARTED lại UI thấy giá trị mới |
| Flow phát lỗi đọc Room | ViewModel phát Error, UI hiển thị thông báo/Thử lại |
| Nhấn Thử lại | ViewModel resubscribe luồng đọc local; không gọi network ngoài ý muốn |
| Xoay thiết bị | Không giữ binding cũ; ViewModel theo owner được khôi phục phù hợp |
| Quay lại từ back stack nhiều lần | Không tăng số collector trùng trên cùng view |
| Màn hình Compose thay thế XML | State/Repository vẫn dùng được, không cần sao chép logic nguồn dữ liệu |

### Test logic ViewModel bằng fake Repository

Có thể tạo một fake phát dữ liệu thay đổi:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow

class FakeNotesRepository : NotesRepository {
    private val source =
        MutableStateFlow<List<NoteRowUi>>(emptyList())

    override fun observeNotes(): Flow<List<NoteRowUi>> = source

    fun setNotes(notes: List<NoteRowUi>) {
        source.value = notes
    }
}
```

Với `kotlinx-coroutines-test` và dispatcher thử nghiệm, có thể kiểm tra:

1. UI state ban đầu là Loading theo giá trị khởi tạo.
2. Khi có subscriber và fake phát danh sách rỗng, state chuyển Empty.
3. Fake phát một ghi chú ID 42, state chuyển Content chứa đúng ID.
4. Fake phát dữ liệu mới, state cập nhật qua Flow.
5. Lỗi giả phát từ upstream có thể được chuyển thành Error; `retryLocalRead()` cho phép đăng ký lại theo quy tắc ví dụ.

**Nhớ:** `SharingStarted.WhileSubscribed` chỉ chạy upstream khi có subscriber. Trong unit test, cần tạo collector hoặc chủ động cấu hình SharingStarted phù hợp; nếu không bạn có thể thấy UI state vẫn là Loading và hiểu sai nguyên nhân.

### Kiểm thử Fragment

Có thể dùng **FragmentScenario** trong Android instrumentation (và `FragmentFactory` thích hợp nếu cần inject fake ViewModel/Repository) để tạo Fragment, đưa nó qua những trạng thái lifecycle và quan sát UI.

Để kiểm tra đúng chuyện **View bị hủy nhưng Fragment còn**, cần tạo tình huống điều hướng/back stack thực tế hoặc một test điều khiển vòng đời phù hợp; chỉ gọi `moveToState()` tùy ý không phải lúc nào cũng mô phỏng đúng `onDestroyView()` trong một graph. Theo dõi số lần subscribe/unsubscribe từ fake Flow và việc binding được reset để xác minh.

Không chạy kiểm thử bằng `Thread.sleep()` chờ Flow. Dùng cơ chế đồng bộ của test framework, test dispatcher và idling resources khi cần.

## 19. Những sai lầm thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thu Flow cập nhật UI bằng `Fragment.lifecycleScope` | Collector có thể còn khi View đã bị hủy | Dùng `viewLifecycleOwner.lifecycleScope` |
| Chỉ dùng `viewLifecycleOwner.lifecycleScope.launch { collect }` | Collector chạy cả khi view dưới STARTED | Bọc trong `repeatOnLifecycle(STARTED)` |
| Tạo `lifecycleScope.launch` mỗi `onStart()` | Dễ tạo nhiều collector trùng | Đăng ký một lần trong `onViewCreated()` |
| Dùng `launchWhenStarted` mà nghĩ upstream bị hủy | Có thể chỉ suspend công việc và giữ upstream sống | Ưu tiên `repeatOnLifecycle` cho Flow UI |
| Giữ binding không clear ở `onDestroyView()` | Giữ cây view/Context cũ | `_binding = null`, dọn adapter/listener khi phù hợp |
| Tạo lại adapter mỗi emission | Mất trạng thái cuộn, tốn tài nguyên | Tạo adapter theo vòng đời thích hợp và `submitList` |
| Thu hai StateFlow nối tiếp trong một coroutine | Collector thứ hai không bao giờ chạy | Dùng hai `launch` con hoặc combine |
| Hiểu StateFlow là hàng đợi mọi emission | Bỏ qua bản chất latest-state | Dùng StateFlow cho UI state; event cần mô hình riêng |
| Coi event SharedFlow replay=0 luôn tới khi STOPPED | Event có thể mất khi collector bị hủy | Xác định chính sách event/state |
| Dùng DataBinding `lifecycleOwner` cho ViewBinding | ViewBinding không có API đó | Thu Flow và cập nhật view thủ công |
| ViewModel giữ View/Binding | Dễ giữ UI ngoài vòng đời | ViewModel chỉ giữ data/state |
| Nút retry XML tự gọi thẳng API từ Fragment | Trộn UI với mạng và lỗi | Callback tới ViewModel/Repository |
| Tạo work từ collector khi Fragment STARTED | Mỗi lần trở lại có thể lên lịch trùng | Lên lịch WorkManager từ nghiệp vụ, có unique work |
| Không kiểm tra lỗi offline | UI hiển thị rỗng hoặc treo khi mạng yếu | Giữ Room làm nguồn dữ liệu, tách lỗi refresh |
| Cho rằng Compose và XML cần ViewModel khác nhau | Lặp logic và bất nhất dữ liệu | Chia sẻ Repository/ViewModel contract; UI dùng collector riêng |

## 20. Bài thực hành: chuyển màn danh sách sổ tay từ LiveData sang StateFlow

Giả sử ứng dụng hiện có một `NotesFragment` dạng XML, hiển thị:

- `RecyclerView` chứa ghi chú theo thời điểm cập nhật mới nhất.
- `ProgressBar` khi chưa có dữ liệu.
- `TextView` “Chưa có ghi chú” nếu Room trả danh sách rỗng.
- `Button` “Thử lại” nếu đọc dữ liệu local bị lỗi.
- Repository quan sát **Room Flow**; khi có mạng, WorkManager có thể ghi dữ liệu mới vào Room.

Người dùng mở màn hình với **2 ghi chú** ID 101 và 102, sau đó mở chi tiết 101. Trong lúc danh sách ở nền, WorkManager thêm ghi chú ID 103. Người dùng quay lại màn danh sách.

### Đề bài

**A.** Ở `onViewCreated()`, viết đoạn mã thu `viewModel.uiState` để chỉ cập nhật UI khi view lifecycle đạt STARTED. Giải thích vì sao không dùng `Fragment.lifecycleScope`.

**B.** Nếu Fragment bị đưa vào back stack và `onDestroyView()` xảy ra, binding và collector của View phải ra sao? Khi quay lại, cần tự tạo ViewModel mới không?

**C.** Trong lúc Fragment STOPPED, WorkManager ghi ghi chú 103 vào Room. Có cần giữ một collector UI chạy liên tục để cập nhật dữ liệu không? Khi trở lại STARTED, StateFlow/Room sẽ hoạt động thế nào?

**D.** Một Fragment có hai StateFlow `notes` và `syncStatus`. Đoạn mã sau có gì sai?

```kotlin
owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    viewModel.notes.collect { renderNotes(it) }
    viewModel.syncStatus.collect { renderSync(it) }
}
```

**E.** Trong màn XML dùng ViewBinding, có thể chỉ gán `binding.lifecycleOwner = viewLifecycleOwner` để Flow tự cập nhật không? Nếu đang dùng LiveData + DataBinding, cần phân biệt thế nào?

**F.** Người dùng chuyển sang màn Compose mới. Cách thu `StateFlow` trong composable là gì? Có cần đưa `RecyclerView` vào ViewModel không?

**G.** Nêu ít nhất năm trường hợp nên kiểm thử khi chuyển từ LiveData sang Flow trong Fragment XML.

### Đáp án tự đối chiếu

**A.** Mẫu đúng:

```kotlin
val owner = viewLifecycleOwner

owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

Scope của view bị hủy khi View DESTROYED; block repeatOnLifecycle bị hủy khi view xuống dưới STARTED. Fragment lifecycle có thể sống lâu hơn View nên không phải owner phù hợp cho việc cập nhật binding.

**B.** Khi `onDestroyView()`, hủy collector cùng view lifecycle, tháo adapter nếu cần và đặt `_binding = null`. Khi View mới tạo, `onViewCreated()` gắn binding và collector mới. **Không tự tạo ViewModel mới chỉ vì view được tạo lại**; ViewModel được quản lý theo đúng ViewModelStoreOwner.

**C.** **Không cần** giữ collector UI liên tục. WorkManager làm việc độc lập, cập nhật Room. Khi view quay lại STARTED, collector nhận state hiện hành của `StateFlow`, upstream Room có thể tiếp tục/được thu lại rồi phát danh sách mới có ID 103.

**D.** `collect` trên một StateFlow thường không hoàn tất, nên dòng thu `syncStatus` phía sau không chạy. Dùng hai coroutine con:

```kotlin
owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    launch {
        viewModel.notes.collect { renderNotes(it) }
    }
    launch {
        viewModel.syncStatus.collect { renderSync(it) }
    }
}
```

**E.** **Không.** ViewBinding không có `lifecycleOwner` tự quan sát Flow. Với LiveData + DataBinding, có thể gán `binding.lifecycleOwner = viewLifecycleOwner` để expression quan sát LiveData. Flow trong XML Fragment vẫn cần thu theo lifecycle hoặc chuyển nguồn theo kiến trúc có chủ đích.

**F.** Trong Compose, dùng `val state by viewModel.uiState.collectAsStateWithLifecycle()`. ViewModel chỉ nắm data/state và nghiệp vụ; không được giữ RecyclerView hoặc ViewBinding.

**G.** Tối thiểu: tạo View và STARTED, STOPPED, quay lại STARTED, `onDestroyView()` rồi tạo view mới, xoay màn hình, Room phát dữ liệu khi UI nền, lỗi local/retry, hai Flow thu song song và không lặp collector sau nhiều lần quay lại.

### Bài tập nâng cao

Cho một luồng `StateFlow<NotesUiState>` được phát từ Repository với trạng thái `Content(101,102)`. Chạy một test điều hướng từ Fragment danh sách sang chi tiết rồi trở lại:

1. Ghi lại thời điểm collector của View được tạo.
2. Khi danh sách xuống dưới STARTED, kiểm tra block collect đã bị hủy.
3. Cho fake Repository phát `Content(103,101,102)` trong lúc danh sách ở nền.
4. Quay lại STARTED và kiểm tra adapter hiển thị đủ ba ghi chú.
5. Lặp lại hai lần để bảo đảm không tạo nhiều collector đồng thời trên cùng View.
6. Nếu back stack hủy View, kiểm tra binding cũ không còn được Fragment giữ và cây View mới hoạt động bình thường.

## 21. Ghi nhớ

- **Fragment lifecycle và Fragment View lifecycle là hai vòng đời khác nhau**; một Fragment còn trên back stack vẫn có thể đã mất View cũ.
- Khi Flow phục vụ **cập nhật View XML**, dùng **`viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle(Lifecycle.State.STARTED)`** trong `onViewCreated()`.
- **repeatOnLifecycle** hủy block collect khi xuống dưới trạng thái yêu cầu và chạy lại khi đạt trạng thái đó; `lifecycleScope` của view tự hủy khi View DESTROYED.
- Với **nhiều Flow**, thu song song bằng các `launch` con trong cùng block hoặc kết hợp Flow ở ViewModel.
- Với **ViewBinding**, dọn `_binding` trong `onDestroyView()`. **DataBinding lifecycleOwner** dành cho expression/LiveData, không thay thế việc thu Flow tự động.
- **Room/Repository** là nguồn dữ liệu cục bộ, **ViewModel/StateFlow** cung cấp UI state, còn **WorkManager** điều phối đồng bộ ngoại tuyến ngoài vòng đời Fragment.
- Khi chuyển sang **Jetpack Compose**, dùng **`collectAsStateWithLifecycle()`** tại tầng composable, giữ nguyên kiến trúc dữ liệu và quy tắc trạng thái.
- Kiểm thử **STARTED/STOPPED, back stack, tái tạo View, xoay màn hình, lỗi và Room cập nhật khi UI không hoạt động** để bảo đảm không giữ binding cũ hoặc tạo collector trùng.

### Tài liệu tham khảo

- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle): vòng đời Fragment và vòng đời View của Fragment.
- [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): `lifecycleScope`, `repeatOnLifecycle` và `flowWithLifecycle`.
- [Android Developers — Kotlin Flows on Android](https://developer.android.com/kotlin/flow): tạo/thu Flow và chuyển luồng.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): hành vi state, hot flow và lifecycle.
- [Android Developers — View binding](https://developer.android.com/topic/libraries/view-binding): binding trong Fragment và dọn view.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và luồng sự kiện.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu cục bộ dưới dạng Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): chuyển UI sang Compose và thu state theo lifecycle.
