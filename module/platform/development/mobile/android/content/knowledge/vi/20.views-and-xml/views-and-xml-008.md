# So sánh hai cách hiển thị ghi chú để chọn phạm vi bảo trì

Một ứng dụng Android học tập đã phát hành có màn hình **Ghi chú của tôi** viết bằng **Views và XML**. Danh sách sử dụng `RecyclerView`; người học có thể tìm kiếm, ghim ghi chú, mở màn sửa và xem trạng thái đồng bộ. Nhóm phát triển bắt đầu xây các màn mới bằng **Kotlin và Jetpack Compose**. Có nên chuyển ngay toàn bộ màn ghi chú sang Compose, tiếp tục sửa XML, hay chỉ thay phần danh sách trước?

Đây không chỉ là câu hỏi cú pháp. Một bản viết lại có thể trông ngắn hơn nhưng còn kéo theo việc giữ trạng thái, kiểm thử hồi quy, tương thích với Fragment/Navigation cũ, khả năng tiếp cận, chi phí đào tạo và rủi ro phát hành. Ngược lại, giữ toàn bộ Views/XML trong một sản phẩm đã dần chuyển sang Compose cũng có thể làm đội ngũ phải bảo trì hai cách tổ chức UI trong thời gian dài.

Bài học thuộc chương **Views và XML** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Ta sẽ triển khai hai cách hiển thị cùng dữ liệu ghi chú, so sánh ưu và nhược điểm ở **phạm vi bảo trì**, rồi thiết kế một lộ trình chuyển đổi có thể kiểm soát. ViewModel, StateFlow, Room và WorkManager tiếp tục làm nhiệm vụ của chúng, độc lập với việc giao diện được vẽ bằng Views hay Compose.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả khác biệt giữa **XML Views + RecyclerView** và **Compose + LazyColumn** khi hiển thị danh sách ghi chú.
2. Thiết kế một hợp đồng `UiState` và các callback để **hai cách hiển thị dùng cùng ViewModel/repository**, tránh so sánh hai kiến trúc nghiệp vụ khác nhau.
3. Hiểu cách Views cập nhật UI bằng View Binding, `ListAdapter`/`DiffUtil` và `repeatOnLifecycle()`.
4. Hiểu cách Compose đọc `StateFlow` bằng `collectAsStateWithLifecycle()` và vẽ danh sách bằng `LazyColumn` cùng stable keys.
5. So sánh chi phí khi thêm trường, đổi thiết kế, sửa lỗi focus/scroll, xử lý empty/error/loading, hỗ trợ accessibility và kiểm thử.
6. Chọn giữa **giữ Views**, **thay từng phần** và **viết màn mới bằng Compose** dựa trên bằng chứng, không chỉ sở thích công nghệ.
7. Dùng `ComposeView` trong XML/Fragment và `AndroidView` trong Compose khi cần tương tác hai hệ UI.
8. Xác định phạm vi thay đổi, tiêu chí hoàn thành, kế hoạch rollback và phép đo trước khi phát hành qua Google Play.
9. Giải thích tại sao Room, ViewModel và WorkManager nên được giữ ổn định khi chỉ đang chuyển đổi lớp hiển thị.

## 2. Hai cách hiển thị đang được so sánh

Trong bài này, **cách A** và **cách B** được định nghĩa rõ:

| | Cách A — Views/XML | Cách B — Jetpack Compose |
|---|---|---|
| Định nghĩa giao diện | Tệp layout XML và View hierarchy | Hàm `@Composable` viết bằng Kotlin |
| Danh sách | `RecyclerView` + Adapter/ViewHolder | `LazyColumn` + `items` |
| Tạo row | Inflate `item_note.xml` | Gọi `NoteRow()` |
| Cập nhật row | `submitList()`, `DiffUtil`, bind | Compose đọc state và recomposition có chọn lọc |
| Nhập tìm kiếm | `EditText` và listener | `OutlinedTextField` và `onValueChange` |
| Theo dõi Flow | Collector theo lifecycle của View/Fragment | `collectAsStateWithLifecycle()` |
| Quản lý view | Fragment view lifecycle, View Binding | Composition, state và lifecycle |
| Tương tác với UI khác | `ComposeView` để nhúng Compose | `AndroidView` để nhúng View |
| Dữ liệu lâu dài | Room qua repository | **Cùng Room**, không phải kho riêng |
| Đồng bộ offline | WorkManager qua repository | **Cùng WorkManager**, không phải scheduler riêng |

Ta không so sánh **Views với Room** hoặc **Compose với WorkManager**: chúng thuộc các tầng khác nhau. Đây là so sánh **hai cách biểu diễn cùng một chức năng giao diện**.

### 2.1. Tình huống ghi chú dùng chung

Giả định người học có các ghi chú:

| ID | Tiêu đề | Ghim | Chờ đồng bộ |
|---:|---|---|---|
| 101 | Coroutine cơ bản | Có | Không |
| 102 | StateFlow và UI state | Không | Có |
| 103 | Room ngoại tuyến | Không | Có |

Yêu cầu giao diện:

- Hiển thị tiêu đề và tóm tắt ghi chú.
- Hiển thị nhãn **Chờ đồng bộ** nếu cờ tương ứng là true.
- Cho phép lọc theo từ khóa.
- Bấm vào một ghi chú để điều hướng bằng **ID**, không truyền cả object lớn.
- Có trạng thái **Đang tải**, **Không có ghi chú**, **Không khớp bộ lọc** và **Không tải được**.
- Giữ nội dung cục bộ khi mất mạng; WorkManager đồng bộ khi đủ điều kiện.
- Không để ghi chú của tài khoản A xuất hiện trong phiên của tài khoản B.

Cả hai cách hiển thị phải đáp ứng **cùng một hợp đồng**, nếu không kết quả so sánh về bảo trì sẽ thiếu công bằng.

## 3. Ranh giới kiến trúc: chỉ thay lớp UI

Một kiến trúc phù hợp cho cả hai lựa chọn:

~~~mermaid
flowchart TB
    Account["Phiên đăng nhập / account scope"] --> Repo["NotesRepository"]
    Room["Room DAO / Flow"] --> Repo
    Worker["WorkManager sync"] <--> Room
    Worker --> Api["Máy chủ"]
    Repo --> VM["NotesListViewModel<br/>StateFlow UiState"]
    VM --> A["Views/XML<br/>Fragment + RecyclerView"]
    VM --> B["Compose<br/>Screen + LazyColumn"]
    A -->|"Sự kiện người dùng"| VM
    B -->|"Sự kiện người dùng"| VM
~~~

Hai nhánh A và B là **các cách triển khai thay thế** cho cùng chức năng, không phải mặc định cả hai cùng hiển thị trên màn hình sản phẩm.

### 3.1. Những gì nên giữ nguyên khi đổi UI

Trừ khi có bằng chứng riêng cho việc tái cấu trúc, hãy giữ:

- Room entity, DAO, migration và transaction đã ổn định.
- Repository, phân quyền theo tài khoản và hợp đồng Flow.
- Các use case nghiệp vụ: ghim, tìm kiếm, tạo/xóa/sửa ghi chú.
- WorkManager, ràng buộc mạng, retry và quy tắc xác nhận đồng bộ.
- Phân tích lỗi, logging phù hợp và chính sách bảo vệ dữ liệu.
- Hợp đồng điều hướng bằng ID.
- Unit test cho domain/repository/ViewModel đã có.

Nếu đội ngũ đồng thời đổi database schema, luồng sync và framework UI, khi có lỗi sẽ khó biết nguyên nhân. **Giảm phạm vi thay đổi** giúp rủi ro và công sức kiểm thử dễ kiểm soát hơn.

### 3.2. Những gì chắc chắn cần đánh giá lại

- Bố cục, tài nguyên màu/chữ/khoảng cách.
- Adapter/ViewHolder hoặc Composable row.
- Cách đọc StateFlow theo lifecycle.
- State cục bộ như scroll position, vùng mở rộng và focus.
- Test UI, accessibility semantics, screenshot baseline.
- Tương tác với Fragment, Navigation và màn hình cũ.
- Theme Material 3 và khả năng tái sử dụng thành phần.

Đừng coi việc “đã có chung ViewModel” là tự động hoàn tất migration. Hợp đồng dữ liệu chung là điểm xuất phát, còn **hành vi tương tác và chất lượng UI** vẫn phải được xác minh.

## 4. Mô hình dữ liệu dùng chung cho hai bản UI

Tạo một model trình bày gọn, không để cả hai UI phụ thuộc trực tiếp vào entity Room:

~~~kotlin
data class NoteListItem(
    val noteId: Long,
    val title: String,
    val preview: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)

sealed interface NotesListUiState {
    data object Loading : NotesListUiState

    data class Ready(
        val query: String,
        val visibleNotes: List<NoteListItem>,
        val totalCount: Int,
        val pendingSyncCount: Int
    ) : NotesListUiState

    data class Error(
        val messageKind: NotesLoadError
    ) : NotesListUiState
}

enum class NotesLoadError {
    STORAGE,
    UNKNOWN
}
~~~

Nếu dự án dùng Kotlin cũ không hỗ trợ `data object`, có thể đổi thành `object Loading`. Đây là lựa chọn cú pháp, không ảnh hưởng ý nghĩa.

`Ready` có thể có danh sách rỗng. UI cần phân biệt:

- `totalCount == 0`: Room đã có snapshot rỗng — người dùng chưa có ghi chú.
- `totalCount > 0 && visibleNotes.isEmpty()`: có ghi chú nhưng bộ lọc không khớp.
- `pendingSyncCount > 0`: có ghi chú lưu cục bộ đang chờ đồng bộ; **không phải đồng nghĩa lỗi ghi Room**.

### 4.1. Repository cung cấp Flow

Một interface độc lập framework UI:

~~~kotlin
interface NotesRepository {
    fun observeNotes(
        ownerId: String
    ): Flow<List<NoteListItem>>
}
~~~

Trong implementation thực, repository lấy dữ liệu từ Room và chuyển entity sang `NoteListItem`. Nếu muốn tính tổng số pending từ nguồn lớn, có thể dùng query tổng hợp thay vì đưa cả danh sách vào bộ nhớ chỉ để đếm.

**Bảo mật:** `ownerId` không phải một chuỗi đáng tin chỉ vì nó đến từ navigation. Repository/API phải kiểm tra phiên và quyền truy cập hiện hành. Khi đổi account, nguồn dữ liệu và UI phải được scope theo phiên; không để state tài khoản cũ sống sót trong màn mới.

### 4.2. Một ViewModel cho cả Views và Compose

Ví dụ dùng `SavedStateHandle` giữ từ khóa nhỏ và Room làm nguồn dữ liệu:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

class NotesListViewModel(
    private val repository: NotesRepository,
    private val savedStateHandle: SavedStateHandle,
    ownerId: String
) : ViewModel() {

    private val query = savedStateHandle.getStateFlow(
        "notes_query",
        ""
    )

    private val readyStates: Flow<NotesListUiState> =
        combine(
            repository.observeNotes(ownerId),
            query
        ) { allNotes, search ->
            val term = search.trim()
            val visible = allNotes.filter { note ->
                term.isEmpty() ||
                    note.title.contains(term, ignoreCase = true) ||
                    note.preview.contains(term, ignoreCase = true)
            }

            NotesListUiState.Ready(
                query = search,
                visibleNotes = visible,
                totalCount = allNotes.size,
                pendingSyncCount = allNotes.count { it.pendingSync }
            )
        }

    val uiState: StateFlow<NotesListUiState> =
        readyStates
            .onStart { emit(NotesListUiState.Loading) }
            .catch { error ->
                if (error is CancellationException) throw error

                emit(
                    NotesListUiState.Error(
                        NotesLoadError.STORAGE
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesListUiState.Loading
            )

    fun onQueryChanged(value: String) {
        savedStateHandle["notes_query"] = value
    }
}
~~~

Đoạn này là phiên bản tối giản để so sánh UI, chưa có cơ chế retry sau lỗi và chưa giải quyết đầy đủ việc thay phiên tài khoản khi ViewModel đang sống. Với ứng dụng nhiều account, `ownerId` phải được kiểm tra với session hiện hành và ViewModel/destination cần bị hủy hoặc tái scope khi đổi tài khoản. Không giữ một ID A trong ViewModel rồi tiếp tục dùng nó sau khi session đã chuyển sang B.

Trong hai bản UI dưới đây, ViewModel giữ nguyên về mặt hợp đồng. Nếu thấy khác biệt thời gian phát triển, đó chủ yếu đến từ **cách hiển thị** và hệ thống test, không phải do một bên viết lại repository.

## 5. Cách A: màn ghi chú bằng Views và XML

Với Views, layout thường nằm trong tệp `fragment_notes.xml`. Fragment inflate layout, lấy View Binding, tạo Adapter và cập nhật các View khi nhận UiState.

Ví dụ một layout tối giản:

~~~xml
<!-- res/layout/fragment_notes.xml -->
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <EditText
        android:id="@+id/searchInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/search_notes"
        android:inputType="text"
        android:importantForAutofill="no" />

    <ProgressBar
        android:id="@+id/loading"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center_horizontal"
        android:visibility="gone" />

    <TextView
        android:id="@+id/statusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:visibility="gone" />

    <androidx.recyclerview.widget.RecyclerView
        android:id="@+id/noteList"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

</LinearLayout>
~~~

Các nhãn đang lấy qua `@string/search_notes` chứ không hard-code. Trong ứng dụng thật cần bổ sung theme, kích thước chạm, trạng thái lỗi/empty phù hợp, khoảng cách, accessibility và xử lý IME.

### 5.1. XML cho mỗi hàng ghi chú

~~~xml
<!-- res/layout/item_note.xml -->
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:minHeight="72dp"
    android:padding="12dp"
    android:clickable="true"
    android:focusable="true">

    <TextView
        android:id="@+id/title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textAppearance="?android:attr/textAppearanceMedium" />

    <TextView
        android:id="@+id/preview"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:maxLines="2"
        android:ellipsize="end" />

    <TextView
        android:id="@+id/pendingStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/pending_sync"
        android:visibility="gone" />

</LinearLayout>
~~~

Mỗi row tạo thành một View hierarchy với hai dòng văn bản chính và nhãn trạng thái pending. `RecyclerView` tái sử dụng ViewHolder khi cuộn; Adapter phải bind **đầy đủ những thuộc tính có thể thay đổi** để tránh trạng thái của row cũ “dính” sang row mới.

### 5.2. Ưu điểm khi tiếp tục dùng XML

- Dự án đang có Fragment, View Binding, style, custom View và hệ thống test ổn định.
- Đội ngũ đã quen tối ưu RecyclerView, DiffUtil và lifecycle.
- Một sửa đổi nhỏ như đổi khoảng cách, sửa text, thêm nhãn có thể không cần xây lại màn.
- Các thành phần UI cũ còn phụ thuộc mạnh vào Android View APIs hoặc thư viện bên thứ ba.
- Không phải đưa thêm rủi ro migration khi sprint đang tập trung vào sửa lỗi sản phẩm.

### 5.3. Giới hạn về bảo trì của XML trong một ứng dụng dần chuyển sang Compose

- Cấu trúc một row thường trải qua **XML + Adapter + ViewHolder + Fragment**.
- Nếu thêm tương tác mới, cần đồng bộ thao tác binding, listener và trạng thái View.
- Cần xem kỹ vòng đời view của Fragment và dọn binding đúng lúc.
- Trong một app phần lớn đã dùng Compose, cùng một quy tắc theme hoặc component có thể phải duy trì theo **hai hệ**.
- Chuyển đổi layout nhiều trạng thái có thể cần quản lý `visibility`, constraint và listener thủ công.

Những điều này **không chứng minh XML luôn đắt hơn Compose**. Trong một mã nguồn đang dùng XML rộng rãi, thay đổi nhỏ có thể ít rủi ro và ít công hơn viết lại.

## 6. RecyclerView và ListAdapter: phần bảo trì cần hiểu

`RecyclerView` không tự biết một list mới khác list cũ ở đâu. Với tập dữ liệu bất biến theo snapshot, `ListAdapter` kết hợp `DiffUtil.ItemCallback` giúp tính khác biệt và chỉ cập nhật các row cần thiết.

~~~kotlin
import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.core.view.isVisible
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

class NotesAdapter(
    private val onNoteClicked: (Long) -> Unit
) : ListAdapter<NoteListItem, NotesAdapter.NoteHolder>(
    Diff
) {

    object Diff : DiffUtil.ItemCallback<NoteListItem>() {
        override fun areItemsTheSame(
            oldItem: NoteListItem,
            newItem: NoteListItem
        ): Boolean = oldItem.noteId == newItem.noteId

        override fun areContentsTheSame(
            oldItem: NoteListItem,
            newItem: NoteListItem
        ): Boolean = oldItem == newItem
    }

    inner class NoteHolder(
        private val binding: ItemNoteBinding
    ) : RecyclerView.ViewHolder(binding.root) {

        fun bind(item: NoteListItem) {
            binding.title.text = item.title
            binding.preview.text = item.preview
            binding.pendingStatus.isVisible = item.pendingSync

            binding.root.setOnClickListener {
                onNoteClicked(item.noteId)
            }
        }
    }

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): NoteHolder {
        val binding = ItemNoteBinding.inflate(
            LayoutInflater.from(parent.context),
            parent,
            false
        )
        return NoteHolder(binding)
    }

    override fun onBindViewHolder(
        holder: NoteHolder,
        position: Int
    ) {
        holder.bind(getItem(position))
    }
}
~~~

`ItemNoteBinding` được sinh từ `item_note.xml` khi bật View Binding trong module.

### 6.1. Vì sao phải bind cả thuộc tính false?

Một row trước đó có `pendingSync = true` nên `pendingStatus` hiện. Khi ViewHolder được tái sử dụng cho một item mới có `pendingSync = false`, nếu mã chỉ viết:

~~~kotlin
if (item.pendingSync) {
    binding.pendingStatus.isVisible = true
}
~~~

mà không đặt false, nhãn cũ có thể **còn hiển thị sai**. Đúng hơn:

~~~kotlin
binding.pendingStatus.isVisible = item.pendingSync
~~~

Đây là một chi phí bảo trì đặc trưng của ViewHolder: khi thêm thuộc tính biểu diễn mới, cần nhớ đặt lại mọi trạng thái liên quan trong `bind()`.

### 6.2. Khóa định danh trong ListAdapter

`areItemsTheSame()` so sánh `noteId`. Điều này chỉ đủ nếu Adapter đang hiển thị **một phạm vi owner có noteId duy nhất**. Nếu trộn item từ nhiều tài khoản trong một list, phải tính identity từ `ownerId + noteId` hoặc thiết kế khóa thống nhất.

`areContentsTheSame()` dùng equality của data class để phát hiện thay đổi tiêu đề, preview hoặc cờ pending. Không sửa một `MutableList` tại chỗ rồi `submitList` lại cùng instance và kỳ vọng DiffUtil chắc chắn nhận ra thay đổi.

### 6.3. Các điểm vẫn cần kiểm soát

- Animation thay đổi item/position của RecyclerView.
- Stable identity và khôi phục vị trí cuộn.
- Listener không giữ tham chiếu Fragment bị hủy.
- Tạo/bind ViewHolder nhanh, không thực hiện xử lý nặng trong `onBindViewHolder()`.
- Kiểm thử focus khi bàn phím mở và row thay đổi thứ tự.
- Accessibility của toàn hàng và các nút hành động độc lập trong hàng.

Những thứ này tồn tại dù UI đang nhận dữ liệu đúng từ ViewModel.

## 7. Fragment thu thập StateFlow theo view lifecycle

Với Views, một Fragment thường thu thập trạng thái bằng `viewLifecycleOwner.repeatOnLifecycle()`, không thu thập mãi từ `lifecycleScope` của Fragment mà bỏ qua vòng đời **view**.

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.core.view.isVisible
import androidx.core.widget.addTextChangedListener
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import kotlinx.coroutines.launch

class NotesFragment : Fragment(R.layout.fragment_notes) {

    private var _binding: FragmentNotesBinding? = null
    private val binding get() = requireNotNull(_binding)

    private val viewModel: NotesListViewModel by viewModels()
    // Dự án thực cần factory/DI để cấp repository, ownerId và
    // SavedStateHandle vào constructor ViewModel.

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNotesBinding.bind(view)

        val adapter = NotesAdapter { noteId ->
            // Điều hướng chỉ bằng accountId/noteId qua navigator.
            openNoteById(noteId)
        }

        binding.noteList.layoutManager =
            LinearLayoutManager(requireContext())
        binding.noteList.adapter = adapter

        binding.searchInput.addTextChangedListener { editable ->
            viewModel.onQueryChanged(
                editable?.toString().orEmpty()
            )
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    render(state, adapter)
                }
            }
        }
    }

    private fun render(
        state: NotesListUiState,
        adapter: NotesAdapter
    ) {
        binding.loading.isVisible =
            state is NotesListUiState.Loading

        when (state) {
            NotesListUiState.Loading -> {
                binding.statusText.isVisible = false
                binding.noteList.isVisible = false
            }

            is NotesListUiState.Error -> {
                binding.noteList.isVisible = false
                binding.statusText.isVisible = true
                binding.statusText.setText(
                    R.string.load_notes_failed
                )
            }

            is NotesListUiState.Ready -> {
                binding.noteList.isVisible = true

                if (binding.searchInput.text.toString() !=
                    state.query
                ) {
                    binding.searchInput.setText(state.query)
                    binding.searchInput.setSelection(
                        binding.searchInput.text.length
                    )
                }

                adapter.submitList(state.visibleNotes)

                val empty = state.visibleNotes.isEmpty()
                binding.statusText.isVisible = empty
                if (empty) {
                    binding.statusText.setText(
                        if (state.totalCount == 0) {
                            R.string.no_notes_yet
                        } else {
                            R.string.no_matching_notes
                        }
                    )
                }
            }
        }
    }

    private fun openNoteById(noteId: Long) {
        // Gọi navigator của ứng dụng với accountId và noteId.
    }

    override fun onDestroyView() {
        binding.noteList.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

Ví dụ có một phương thức điều hướng placeholder và constructor ViewModel cần factory/DI phù hợp. Nó minh họa ranh giới **Fragment + View Binding + lifecycle collection**, không phải một module ứng dụng hoàn chỉnh có thể build độc lập.

### 7.1. Vì sao dùng viewLifecycleOwner?

Fragment có thể tồn tại lâu hơn view của nó, ví dụ khi view bị hủy và tạo lại. View Binding giữ tham chiếu tới hierarchy đã hủy nếu không dọn đúng. Thu thập Flow theo `viewLifecycleOwner.repeatOnLifecycle(STARTED)` giúp công việc UI ngừng khi view không hoạt động và bắt đầu lại khi nó trở về trạng thái phù hợp.

Nếu dùng Fragment `lifecycleScope` sai chỗ rồi giữ binding đến sau `onDestroyView()`, callback async có thể cố ghi vào View không còn thuộc màn hình.

### 7.2. Render code có thể tăng nhanh

Chỉ ba pha Loading/Error/Ready đã cần nhiều nhánh `isVisible`, `setText` và `submitList`. Khi thêm refresh, bộ lọc, snackbar và nhiều vùng nội dung, hàm render có thể lớn. Giải pháp không chỉ là “đổi sang Compose”: ngay trong Views, có thể tách component, dùng binding adapter hợp lý và giữ state model rõ để giảm phức tạp.

### 7.3. Vấn đề focus khi đồng bộ TextField từ state

Đoạn `render()` chỉ gọi `setText()` khi giá trị thực sự khác `state.query`. Điều này giảm việc đặt lại con trỏ sau mỗi phát xạ StateFlow.

Nếu màn tìm kiếm cần bảo toàn selection/IME composing phức tạp, triển khai thật còn phải xử lý vùng chọn và nguồn cập nhật từ bên ngoài. Không dùng `setText()` vô điều kiện cho mọi kết quả Room, vì một phát xạ dữ liệu mới không phải lý do để phá thao tác nhập đang diễn ra.

## 8. Cách B: màn ghi chú bằng Jetpack Compose

Trong Compose, UI là các hàm mô tả kết quả dựa trên `UiState`. Mỗi trạng thái được thể hiện bằng cấu trúc Composable tương ứng, không cần giữ một tập tham chiếu View và đặt `isVisible` cho từng thành phần.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource

@Composable
fun NotesListScreen(
    state: NotesListUiState,
    onQueryChanged: (String) -> Unit,
    onNoteClicked: (Long) -> Unit
) {
    when (state) {
        NotesListUiState.Loading -> {
            CircularProgressIndicator()
        }

        is NotesListUiState.Error -> {
            Text(stringResource(R.string.load_notes_failed))
        }

        is NotesListUiState.Ready -> {
            Column(modifier = Modifier.fillMaxSize()) {
                OutlinedTextField(
                    value = state.query,
                    onValueChange = onQueryChanged,
                    label = {
                        Text(stringResource(R.string.search_notes))
                    },
                    modifier = Modifier.fillMaxWidth()
                )

                when {
                    state.totalCount == 0 -> {
                        Text(stringResource(R.string.no_notes_yet))
                    }

                    state.visibleNotes.isEmpty() -> {
                        Text(
                            stringResource(
                                R.string.no_matching_notes
                            )
                        )
                    }

                    else -> {
                        LazyColumn(modifier = Modifier.weight(1f)) {
                            items(
                                items = state.visibleNotes,
                                key = { note -> note.noteId }
                            ) { note ->
                                NoteRow(
                                    note = note,
                                    onClick = {
                                        onNoteClicked(note.noteId)
                                    }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
~~~

`NoteRow` sẽ được định nghĩa ngay dưới. `R.string` cần có trong resource của ứng dụng.

### 8.1. Row bằng Material 3 Compose

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

@Composable
fun NoteRow(
    note: NoteListItem,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(note.title)
            Text(note.preview, maxLines = 2)

            if (note.pendingSync) {
                Text(stringResource(R.string.pending_sync))
            }
        }
    }
}
~~~

Trong sản phẩm thật, nên dùng một biến thể Card hỗ trợ callback click trực tiếp khi phiên bản Material 3 cung cấp API phù hợp, hoặc bảo đảm role/semantics cho vùng `clickable`. Ví dụ trên chỉ minh họa cấu trúc row.

### 8.2. Route thu thập ViewModel

~~~kotlin
@Composable
fun NotesListRoute(
    viewModel: NotesListViewModel,
    onNoteClicked: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesListScreen(
        state = state,
        onQueryChanged = viewModel::onQueryChanged,
        onNoteClicked = onNoteClicked
    )
}
~~~

`collectAsStateWithLifecycle()` thuộc `androidx.lifecycle:lifecycle-runtime-compose` và cần import `androidx.lifecycle.compose.collectAsStateWithLifecycle` cùng `androidx.compose.runtime.getValue`. ViewModel được cung cấp bởi DI/factory của destination, không tạo lại trong mỗi lần recomposition.

### 8.3. Điểm giảm mã bảo trì dễ thấy

So với XML/RecyclerView:

- Không cần `item_note.xml` cùng ViewHolder binding riêng.
- Không phải tự đặt `visibility = GONE/VISIBLE` cho từng nhãn của row khi state thay đổi.
- Các nhánh Loading/Error/Ready xuất hiện trực tiếp trong cùng cấu trúc UI.
- Row là hàm nhận dữ liệu và callback, dễ Preview và test với nhiều UiState.
- Có thể chia thành các Composable nhỏ để tái sử dụng theme/spacing.

Đó là **lợi thế tiềm năng của UI khai báo**. Nó không có nghĩa Compose tự bảo đảm tốt hơn về vòng đời, performance, focus hoặc khả năng tiếp cận. Các rủi ro và chi phí mới vẫn tồn tại.

## 9. LazyColumn không phải RecyclerView có cú pháp khác

Cả hai đều hỗ trợ hiển thị danh sách có thể cuộn mà không nhất thiết dựng toàn bộ row cùng lúc, nhưng mô hình thay đổi UI khác nhau.

| Chủ đề | RecyclerView + ListAdapter | Compose LazyColumn |
|---|---|---|
| Đơn vị tái sử dụng | ViewHolder/View hierarchy | Composition/layout của item theo cơ chế Lazy |
| Cập nhật dữ liệu | `submitList()` và DiffUtil | Danh sách trong state + recomposition |
| Định danh item | `areItemsTheSame`, tùy chọn stable IDs | `key` trong `items` |
| Phần tử phụ | Nhiều view type hoặc layout riêng | Composable có điều kiện hoặc loại item khác |
| Nội dung item | Gán text/visibility vào view | Mô tả UI từ tham số |
| Vị trí cuộn | LayoutManager state, Adapter changes | `LazyListState` |
| Animation thay đổi thứ tự | ItemAnimator và diff notifications | API item animation phù hợp của Compose |
| Test | Espresso/View assertions | Compose UI testing/semantics |

### 9.1. Stable key là điều kiện phải thiết kế

Với Compose:

~~~kotlin
LazyColumn {
    items(
        items = notes,
        key = { note -> note.noteId }
    ) { note ->
        NoteRow(note, onClick = { onOpen(note.noteId) })
    }
}
~~~

Nếu người học ghim một item và danh sách đổi thứ tự, key ổn định giúp Compose duy trì danh tính item và state liên quan theo đúng bản ghi. Nếu cùng một `noteId` có thể xuất hiện nhiều lần trong một list, phải dùng khóa duy nhất hơn.

Với RecyclerView, `DiffUtil.areItemsTheSame()` có nhiệm vụ tương tự ở mức xác định item. Đây là điểm bảo trì chung: **một framework khác không sửa được dữ liệu có identity sai**.

### 9.2. State cục bộ trong row cần được cân nhắc

Ví dụ một row có trạng thái mở rộng:

~~~kotlin
@Composable
fun ExpandableNoteRow(note: NoteListItem) {
    var expanded by rememberSaveable {
        mutableStateOf(false)
    }

    Column {
        Text(note.title)
        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem thêm")
        }

        if (expanded) {
            Text(note.preview)
        }
    }
}
~~~

Dùng `rememberSaveable` có thể giúp giữ state UI nhỏ trong các tình huống có saved state phù hợp, đặc biệt khi kết hợp stable keys trong Lazy list. Nhưng nếu muốn ghi nhớ trạng thái mở rộng theo **ID giữa nhiều màn hoặc phiên**, cần xác định owner state rõ ràng; một state cục bộ không hứa tồn tại vô hạn sau khi item ra khỏi composition hoặc bị xóa.

Trong Views, state mở rộng cũng cần thiết kế chứ không nên chỉ lưu trong ViewHolder vì holder bị tái sử dụng. Hai framework đều cần **nguồn sự thật cho trạng thái có ý nghĩa**.

### 9.3. Nội dung lớn: cân nhắc Paging ở cả hai phía

Khi có hàng chục nghìn ghi chú, lấy toàn bộ vào `List<NoteListItem>` và lọc trong bộ nhớ có thể không phù hợp. Room có thể kết hợp Paging 3:

- RecyclerView: `PagingDataAdapter`.
- Compose: `collectAsLazyPagingItems()` cùng LazyColumn.

So sánh bảo trì lúc đó phải xét **hai giải pháp Paging đầy đủ**, không lấy bản XML có Paging tối ưu để so với bản Compose đọc toàn bộ dữ liệu vào RAM.

## 10. Trạng thái chung và khả năng hiển thị đúng khi offline

Giả sử người học có ba ghi chú trong Room, hai ghi chú đang chờ WorkManager gửi lên server. Internet tạm ngắt.

Hợp đồng UiState có thể là:

~~~text
NotesListUiState.Ready
  totalCount = 3
  visibleNotes = [101, 102, 103]
  pendingSyncCount = 2
~~~

**Cả Views và Compose đều phải tiếp tục hiển thị danh sách**. Nếu chỉ vì `pendingSyncCount > 0` mà thay toàn màn bằng thông báo lỗi, đó là lỗi mô hình UX, không phải tính chất của XML hay Compose.

Khi WorkManager đồng bộ thành công và Room cập nhật `pendingSync = false`, Flow phát snapshot mới:

~~~text
pendingSyncCount: 2 -> 1 -> 0
~~~

Ở Views, Fragment nhận UiState mới và cập nhật Adapter/nhãn. Trong Compose, StateFlow đổi làm các Composable đọc giá trị cần thiết cập nhật. **Không cần gửi sự kiện trực tiếp từ Worker tới RecyclerView hoặc Composable.**

### 10.1. Không đưa WorkManager vào lớp render

Một ví dụ không đúng hướng:

~~~kotlin
@Composable
fun NotesScreenIncorrect() {
    // Không enqueue WorkManager mỗi lần màn hình recomposition.
    // WorkManager.getInstance(context).enqueue(...)
}
~~~

Tương tự, đừng gọi `enqueue()` mỗi lần Fragment `render()` chạy. UI render là nơi **phản ánh trạng thái**, không phải nơi phát công việc nền theo từng frame hoặc phát xạ Flow.

WorkManager được điều phối từ repository/use case hoặc hành động rõ ràng, với chính sách unique work và idempotency thích hợp.

### 10.2. Một nguồn dữ liệu đúng hơn hai cache UI khác nhau

Khi duy trì hai phiên bản UI trong giai đoạn migration, tránh:

- Bản XML giữ một `MutableList<Note>` riêng không quan sát Room.
- Bản Compose giữ một cache khác trong `remember`.
- Hai nơi tự xử lý xung đột đồng bộ.

Hãy dùng chung repository và ViewModel contract. **Tầng dữ liệu là một nguồn sự thật**, UI chỉ có những state cần thiết cho tương tác, ví dụ vị trí cuộn.

## 11. So sánh công sức sửa lỗi và thêm tính năng

Giả sử nhóm cần thêm trường **Đã ghim** cạnh mỗi ghi chú.

### 11.1. Nếu giữ Views/XML

Những thay đổi thường cần:

1. Thêm `TextView` hoặc `ImageView` vào `item_note.xml`.
2. Thêm string resource, content description và trạng thái ẩn/hiện.
3. Cập nhật `NoteListItem` hoặc mapping từ Room.
4. Bổ sung binding trong `ViewHolder.bind()`, bao gồm trạng thái false.
5. Bảo đảm `DiffUtil.areContentsTheSame()` nhận thay đổi.
6. Cập nhật Espresso test, screenshot, accessibility.
7. Kiểm tra RecyclerView recycling và các view type khác nếu có.

### 11.2. Nếu dùng Compose

Những thay đổi tương ứng:

1. Bổ sung phần UI có điều kiện trong `NoteRow()`.
2. Thêm string resource và semantics.
3. Cập nhật model hoặc mapping nếu cần.
4. Kiểm tra key/state, Compose UI tests và screenshot.
5. Kiểm thử khi danh sách đổi thứ tự/ghim, focus và cuộn.

Số bước có thể ít hơn vì UI nằm trong Kotlin, nhưng điều đó **không thay thế yêu cầu kiểm thử**. Nếu chức năng ghim thay đổi thứ tự danh sách và cần lưu Room, tầng nghiệp vụ vẫn phải sửa trong cả hai lựa chọn.

### 11.3. Nếu chỉ sửa một chuỗi

Một thay đổi **“Chờ đồng bộ” → “Đang đợi đồng bộ”** ở `strings.xml` có thể tốn công **như nhau** trong Views và Compose nếu cả hai cùng dùng resources. Không nên viết lại màn hình chỉ để thay một nhãn.

### 11.4. Nếu thay đổi cả kiến trúc UI

Khi sản phẩm yêu cầu nhiều trạng thái mới, animation chuyển đổi item, adaptive layout trên tablet và chia sẻ design system Compose, việc tiếp tục mở rộng một Fragment cũ nhiều mã `isVisible` có thể tốn công bảo trì dài hạn hơn. Đây là lúc migration **có thể** có lợi, nhưng cần có bằng chứng về nhu cầu tương lai và khả năng làm chủ công nghệ của đội ngũ.

## 12. Ma trận quyết định phạm vi bảo trì

Không chọn giải pháp bằng câu “Compose mới hơn nên luôn tốt hơn” hoặc “XML ổn rồi nên không bao giờ chuyển”. Hãy đánh giá trên các tiêu chí liên quan tới sản phẩm đang bảo trì.

| Tiêu chí | Giữ Views/XML | Chuyển từng phần | Chuyển màn sang Compose |
|---|---|---|---|
| Mức thay đổi yêu cầu | Rất ít, sửa cục bộ | Một vùng thay đổi mạnh | Phần lớn màn chuẩn bị thiết kế lại |
| Phụ thuộc custom View | Nhiều, khó thay | Có thể giữ bằng AndroidView | Ít hoặc đã có tương đương |
| Đội ngũ | Quen Views, ít Compose | Có người hiểu cả hai | Có năng lực Compose và test |
| Hệ thống test | Espresso ổn định | Test hỗn hợp theo ranh giới | Compose tests được đầu tư |
| Design system | XML style là chuẩn hiện tại | Đang chuyển design tokens | Compose Material 3 là hướng chính |
| Rủi ro phát hành | Thường thấp nhất cho sửa nhỏ | Có thể khoanh vùng | Có thể cao nếu rewrite toàn màn |
| Chi phí hai framework | Không phát sinh mới | Có chi phí interop trong giai đoạn chuyển | Giảm về lâu dài nếu hoàn tất chuyển |
| Thời gian và khả năng rollback | Sửa nhỏ nhanh | Có thể bật/tắt theo phạm vi | Cần kế hoạch migration đủ nguồn lực |

**Không có cột thắng cho mọi dự án.** Chi phí phụ thuộc số lượng màn, chất lượng mã hiện hữu, đội ngũ, thư viện và mức chấp nhận rủi ro.

### 12.1. Bằng chứng cần thu thập trước khi chấm

- Trong ba tháng gần đây, màn ghi chú có bao nhiêu lỗi, tập trung ở tầng nào?
- Có bao nhiêu dòng/mảnh mã adapter, view state hoặc binding trùng lặp?
- Yêu cầu sắp tới là sửa nhãn, đổi cả trải nghiệm hay mở rộng tablet?
- Test coverage hiện tại có bắt được các lỗi focus, recycling, offline và Back không?
- Nhóm có thể duy trì Compose Material 3 và tooling của phiên bản đang dùng không?
- Có custom View mà Compose chưa thay thế đầy đủ không?
- Thời gian release và giới hạn thiết bị tối thiểu là gì?
- Có đường rollback nếu phát hiện lỗi trong staged rollout không?

Các câu trả lời này quan trọng hơn việc so số dòng XML với số dòng Kotlin một cách cô lập.

### 12.2. Cách dùng bảng điểm mà không biến nó thành kết luận giả

Có thể cho mỗi tiêu chí một trọng số theo mức quan trọng của sản phẩm, chấm mỗi phương án theo bằng chứng và tính tổng. Ví dụ:

~~~text
Điểm phương án = tổng(trọng số tiêu chí × điểm phù hợp thực tế)
~~~

Nhưng phải công bố:

1. Tiêu chí và trọng số do nhóm thống nhất.
2. Điểm là **đánh giá có bằng chứng** hoặc giả định cần xác minh.
3. Rủi ro bảo mật, mất dữ liệu hoặc khả năng tiếp cận có thể là **điều kiện bắt buộc**, không nên bù bằng điểm đẹp ở tiêu chí khác.
4. Sau một thử nghiệm nhỏ, bảng điểm được cập nhật theo kết quả thực tế.

Không dùng con số giả định để tuyên bố Compose sẽ giảm 40% chi phí hoặc XML luôn chậm hơn; cần đo trên chính mã nguồn đang bảo trì.

## 13. Ba chiến lược có thể chọn

### 13.1. Giữ Views/XML và giảm nợ kỹ thuật

Phù hợp khi màn ghi chú đã ổn định, thay đổi ít, nhóm đang cần sửa lỗi hoặc hoàn thành phát hành gấp.

Công việc cụ thể có thể gồm:

- Chuẩn hóa `NotesListUiState` và repository/StateFlow.
- Dùng `ListAdapter + DiffUtil` thay cho cập nhật thủ công không nhất quán.
- Dùng View Binding và `viewLifecycleOwner.repeatOnLifecycle()`.
- Tách code `render()` thành các hàm rõ trách nhiệm.
- Đặt string resources và content description đầy đủ.
- Viết thêm test cho offline, trạng thái rỗng và recycler reuse.

**Giữ XML không có nghĩa không được cải tiến.** Nếu việc bảo trì dài hạn chủ yếu là sửa bug nhỏ, cách này có thể là lựa chọn hợp lý.

### 13.2. Chuyển từng phần bằng ComposeView

Phù hợp khi muốn bắt đầu xây lại **một phần UI có nhiều thay đổi**, nhưng chưa muốn thay toàn bộ Fragment, Navigation, hoặc custom View còn ổn định.

Ví dụ:

- Giữ Fragment và navigation graph hiện có.
- Giữ ViewModel/Room/WorkManager.
- Thay vùng danh sách và thẻ ghi chú bằng Compose trong một `ComposeView`.
- Giữ app bar hoặc những thành phần custom View chưa cần chuyển.
- Dùng feature flag nội bộ, test A/B kỹ thuật hoặc staged rollout nếu có cơ chế triển khai tương ứng.

Ưu điểm là phạm vi hẹp, có thể so sánh hai cách hiển thị từ cùng dữ liệu. Nhược điểm là tạm thời phải bảo trì **cả View hierarchy lẫn Compose composition**, theme và hai kiểu test.

### 13.3. Chuyển toàn màn sang Compose

Phù hợp hơn khi màn chuẩn bị được thiết kế lại đáng kể, Compose là design system chính, đội ngũ có khả năng kiểm thử và có thời gian xác nhận hành vi trước phát hành.

Cần lập kế hoạch:

- Chuyển toàn bộ layout, row, trạng thái loading/empty/error.
- Chuyển các tương tác focus, IME, dialog, snackbar và animation.
- Bảo toàn back stack, navigation arguments, draft và saved state.
- Đổi UI tests, screenshot tests và kiểm tra accessibility.
- Kiểm tra hiệu năng trên thiết bị đại diện.
- Có chiến lược bỏ code XML/Adapter cũ **sau khi** bản mới được chấp nhận.

**Đừng vừa migrate UI vừa thay schema Room và thuật toán đồng bộ** nếu không có lý do bắt buộc. Một lần đổi lớn khó rollback hơn và có thể tạo lỗi không liên quan framework UI.

## 14. Interop theo hướng XML chứa Compose: ComposeView

Giả sử Fragment cũ muốn giữ thanh tìm kiếm XML nhưng thay phần danh sách bằng Compose. Tệp XML có thể chứa `ComposeView`:

~~~xml
<!-- res/layout/fragment_notes_hybrid.xml -->
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <EditText
        android:id="@+id/searchInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/search_notes" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/notesCompose"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

</LinearLayout>
~~~

Trong Fragment, cấu hình chiến lược disposal phù hợp với view lifecycle:

~~~kotlin
class HybridNotesFragment :
    Fragment(R.layout.fragment_notes_hybrid) {

    private val viewModel: NotesListViewModel by viewModels()
    // Cần ViewModel factory/DI tương ứng.

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val composeView: ComposeView =
            view.findViewById(R.id.notesCompose)

        composeView.setViewCompositionStrategy(
            ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
        )

        composeView.setContent {
            MaterialTheme {
                val state by viewModel.uiState
                    .collectAsStateWithLifecycle()

                NotesListBodyWithoutSearch(
                    state = state,
                    onNoteClicked = { noteId ->
                        openNote(noteId)
                    }
                )
            }
        }
    }

    private fun openNote(noteId: Long) {
        // Navigator hiện hữu, truyền accountId + noteId.
    }
}
~~~

`NotesListBodyWithoutSearch` là Composable cần xây theo các nhánh đã có, nhưng **không chứa ô tìm kiếm**; ô tìm kiếm vẫn ở XML. Cần nối listener của `searchInput` vào `viewModel.onQueryChanged()` và đồng bộ query đã khôi phục với EditText một cách an toàn. Các import `ComposeView`, `ViewCompositionStrategy` và những thành phần Compose phải được bổ sung.

### 14.1. Vì sao quan trọng chọn ViewCompositionStrategy?

Fragment có hai vòng đời liên quan: vòng đời của chính Fragment và vòng đời của **view được tạo bởi Fragment**. Nếu composition tồn tại quá lâu sau khi view bị hủy, nó có thể giữ state, collector hoặc tham chiếu không còn cần thiết.

`DisposeOnViewTreeLifecycleDestroyed` giúp composition được dọn khi view tree lifecycle tương ứng kết thúc, phù hợp nhiều trường hợp nhúng Compose trong Fragment. Cần đặt chiến lược trước khi dựng content và xác minh với cấu trúc view tree thực.

### 14.2. Vấn đề khi có nhiều ComposeView

Nếu một XML layout chứa nhiều `ComposeView` độc lập, mỗi view cần identity hợp lý. Đối với saveable state, ID của view và cách lưu/khôi phục được tổ chức đúng có thể ảnh hưởng trạng thái; hãy cung cấp ID ổn định và kiểm thử Activity recreation, nhất là khi thêm/ẩn view động.

### 14.3. Không nhân đôi bộ lọc giữa hai bên

Nếu EditText nằm trong Views nhưng list nằm trong Compose, không tạo một `rememberSaveable { mutableStateOf(query) }` khác trong Compose để lọc riêng. Cả hai nên dựa vào **cùng query trong ViewModel**:

~~~text
EditText -> onQueryChanged -> ViewModel.query
                              |
                              v
                      StateFlow UiState
                              |
                              v
                        Compose list
~~~

Nếu người dùng đổi locale hoặc Activity được tái tạo, việc khôi phục query phải đi qua một owner, không để View và Compose mỗi nơi giữ một bản có thể lệch nhau.

## 15. Interop theo hướng Compose chứa Android View: AndroidView

Đôi khi màn mới đã là Compose nhưng một custom View cũ vẫn có giá trị, ví dụ bộ hiển thị tài liệu, biểu đồ hoặc một thành phần chuyên biệt chưa có bản Compose tương đương.

Có thể bọc View bằng `AndroidView`:

~~~kotlin
import android.widget.TextView
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun NotesWithLegacyView(
    title: String,
    preview: String
) {
    Column {
        Text(title)

        AndroidView(
            factory = { context ->
                TextView(context)
            },
            update = { view ->
                view.text = preview
            }
        )
    }
}
~~~

Ví dụ dùng `TextView` để minh họa lifecycle factory/update. Trong sản phẩm thật, `AndroidView` thường đáng giá hơn khi bọc một **custom View** đã có chức năng đáng giữ; nếu chỉ cần một đoạn text, `Text()` thuần Compose đơn giản hơn.

### 15.1. Những điều phải kiểm thử khi dùng AndroidView

- View có giữ `Context`, listener hoặc resource lâu hơn vòng đời mong muốn không?
- Việc `update` chạy lại có gây đặt lại selection, scroll hoặc dữ liệu đã nhập không?
- Focus và IME có chuyển mượt giữa View và Composable không?
- Semantics accessibility có đọc đúng nội dung từ cả hai hệ không?
- Lồng scroll trong RecyclerView/Compose hoặc AndroidView có gây xung đột gesture không?
- View được tạo lại hoặc tái sử dụng theo cơ chế interop có làm rò rỉ listener không?

Một custom View khó thay có thể giữ lại, nhưng **interop cũng là mã cần bảo trì**. Không dùng AndroidView hoặc ComposeView chỉ để tạo thêm một tầng bao quanh mà không có lợi ích thực sự.

## 16. So sánh quản lý trạng thái và vòng đời

Một số vấn đề tồn tại ở cả hai framework, nhưng công cụ xử lý khác nhau.

| Vấn đề | Views/XML | Compose |
|---|---|---|
| Quan sát ViewModel StateFlow | `repeatOnLifecycle()` trong `viewLifecycleOwner` | `collectAsStateWithLifecycle()` |
| Thay đổi text | Gán `TextView.text` | `Text(value)` đọc tham số |
| Hiện/ẩn UI | `isVisible` | Nhánh `if`/`when` |
| Vị trí cuộn | `LayoutManager` state | `LazyListState` |
| Giá trị input nhỏ | View state, ViewModel, SavedStateHandle | `rememberSaveable`, ViewModel, SavedStateHandle |
| Cleanup View | `onDestroyView`, dọn binding/listener | Composition disposal và lifecycle-aware effects |
| Item identity | DiffUtil/stable IDs | Lazy list keys |
| Dữ liệu bền vững | Room | Room |

### 16.1. ViewModel không thay thế saved state bền vững

ViewModel thường sống qua nhiều thay đổi cấu hình, nhưng không tự tồn tại sau khi tiến trình bị hủy. Nếu người dùng đang nhập ghi chú dài, nội dung quan trọng cần cơ chế lưu nháp vào Room hoặc tầng bền vững phù hợp, dù UI được viết bằng XML hay Compose.

`rememberSaveable` là cơ chế UI state nhỏ, không phải database. Tương tự, `EditText` có thể hỗ trợ lưu trạng thái view trong một số điều kiện, nhưng cũng không thay thế lưu ghi chú đã chỉnh sửa.

### 16.2. Lỗi của cả hai bên thường bắt nguồn từ owner state không rõ

- EditText có query riêng, ViewModel có query khác → kết quả không đúng nội dung người dùng nhập.
- Composable nhớ query riêng, SavedStateHandle giữ query khác → hai nguồn sự thật.
- Worker sửa Room, UI vẫn hiển thị cache thủ công → không nhận cập nhật.
- Khi đổi account, destination cũ vẫn giữ danh sách của phiên A → nguy cơ lộ dữ liệu.

Đó là **lỗi kiến trúc**, không phải vấn đề có thể chữa bằng cách đổi framework UI đơn thuần.

## 17. So sánh khả năng tiếp cận và bản địa hóa

Hai phương án đều phải hỗ trợ:

- Nhãn, gợi ý, trạng thái rỗng/lỗi bằng Android string resources.
- `plurals` cho số ghi chú và số mục chờ đồng bộ theo locale.
- Kích thước chữ hệ thống lớn, layout một/đa cột và màn hình hẹp.
- TalkBack, điều hướng bằng bàn phím, focus và vùng nhấn đủ lớn.
- Chế độ sáng/tối, tương phản và trạng thái chỉ báo không phụ thuộc màu.
- Ngôn ngữ RTL khi sản phẩm hỗ trợ.

### 17.1. Views: text và contentDescription

~~~kotlin
binding.pendingStatus.text = resources.getQuantityString(
    R.plurals.pending_notes_count,
    pendingCount,
    pendingCount
)
binding.pendingStatus.isVisible = pendingCount > 0
~~~

Nếu `pendingStatus` là vùng thông báo tổng cho danh sách, nên dùng resource thể hiện **số lượng toàn danh sách**, không phải chữ “Đang chờ” không có ngữ cảnh.

### 17.2. Compose: cùng resource, khác API

~~~kotlin
@Composable
fun PendingNotesText(pendingCount: Int) {
    if (pendingCount > 0) {
        Text(
            pluralStringResource(
                R.plurals.pending_notes_count,
                pendingCount,
                pendingCount
            )
        )
    }
}
~~~

Định dạng theo locale là trách nhiệm của cả hai bên. Di chuyển sang Compose không tự dịch văn bản hard-code trong một Composable.

### 17.3. Focus khác với việc “thấy được ô nhập”

Khi người học đang tìm kiếm và danh sách đổi do Room phát kết quả mới, TextField nên còn focus và không bị reset. Ở Views, hạn chế `setText()` lặp, giữ đúng View lifecycle. Trong Compose, giữ cùng một TextField ở vị trí logic ổn định, không thay cả nó bằng một nhánh `Loading` mỗi khi sync nền.

Kiểm thử với bàn phím ảo đang mở, font scale lớn và TalkBack. Nếu mất focus, hãy xác định **node bị thay, trạng thái input bị reset hay tương tác người dùng đã chuyển focus hợp lệ**, không kết luận framework này tốt hơn framework kia chỉ vì một demo.

## 18. Kiểm thử hồi quy: cùng hợp đồng, hai loại UI test

### 18.1. Unit test dùng chung

Các thành phần sau nên được kiểm thử một lần ở tầng thích hợp và tái sử dụng:

- Hàm lọc từ khóa từ `List<NoteListItem>`.
- `NotesListViewModel` phát Loading/Ready/Error.
- Khi total > 0 nhưng lọc còn 0, UI state phân biệt filtered empty.
- Room DAO truy vấn ghi chú đúng owner.
- WorkManager cập nhật cờ pending sau server ack.
- Hủy nguồn cũ khi đổi tài khoản.
- Điều hướng bằng `accountId/noteId`.

Đừng viết lại toàn bộ tập test repository chỉ vì đổi RecyclerView thành LazyColumn. Cần ưu tiên **test đúng ranh giới thay đổi**.

### 18.2. Espresso/View test cho bản XML

Một test có thể:

1. Khởi chạy Fragment với fake ViewModel/repository.
2. Nhập `"Room"` vào ô tìm kiếm.
3. Xác nhận Adapter chỉ hiển thị ghi chú khớp.
4. Thay đổi dữ liệu từ repository fake.
5. Kiểm tra row thay đổi đúng mà không mất query/focus.
6. Bấm item, xác nhận navigator nhận đúng ID.

Với RecyclerView, kiểm tra cả trường hợp cuộn và tái sử dụng ViewHolder. Một nhãn pending cần biến mất khi holder được bind cho item khác có `pendingSync=false`.

### 18.3. Compose UI test cho bản mới

Vì `NotesListScreen` nhận state và callback, có thể kiểm thử từng pha trực tiếp:

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun emptySourceShowsEmptyState() {
    composeRule.setContent {
        NotesListScreen(
            state = NotesListUiState.Ready(
                query = "",
                visibleNotes = emptyList(),
                totalCount = 0,
                pendingSyncCount = 0
            ),
            onQueryChanged = {},
            onNoteClicked = {}
        )
    }

    composeRule.onNodeWithText(
        "Bạn chưa có ghi chú nào"
    ).assertExists()
}
~~~

Đây là ví dụ test với locale tiếng Việt và resource tương ứng; cần import Compose Test, JUnit và thiết lập Activity/theme đúng. Trong dự án đa ngôn ngữ, không nên hard-code kỳ vọng tiếng Việt trong một test chạy dưới locale bất kỳ.

Thêm test cho `Ready(totalCount=3, visibleNotes=emptyList())` để xác nhận hiện **Không có ghi chú phù hợp bộ lọc**, không phải “chưa có ghi chú”.

### 18.4. Ma trận kiểm thử tối thiểu trước migration

| Kịch bản | XML | Compose | Điều cần xác nhận |
|---|---|---|---|
| Đang tải dữ liệu | Có | Có | Không hiển thị 0 ghi chú giả |
| Room trả danh sách rỗng | Có | Có | Empty state đúng |
| Bộ lọc không khớp | Có | Có | Giữ từ khóa và hiện filtered empty |
| 500 ghi chú, cuộn | Có | Có | Item đúng, không giật nghiêm trọng |
| Ghim khiến đổi thứ tự | Có | Có | Không lẫn item state |
| Đồng bộ khi mất mạng | Có | Có | Vẫn xem Room, hiển thị pending |
| Worker hoàn thành | Có | Có | Badge pending cập nhật |
| Mất quyền/đổi tài khoản | Có | Có | Không lộ ghi chú tài khoản cũ |
| Xoay màn hình | Có | Có | Query và scroll theo chính sách |
| Process recreation có saved state | Có | Có | Tải lại Room, không dựa object UI lớn |
| Font scale/locale/RTL | Có | Có | Không cắt hoặc đọc sai thông điệp |
| TalkBack và bàn phím ngoài | Có | Có | Focus, role và nhãn rõ |
| Back từ màn sửa | Có | Có | Dữ liệu đã lưu hiển thị lại |
| Lỗi Room | Có | Có | Lỗi và hành động retry phù hợp |

Không cần hai cách hiển thị **trông giống hệt từng pixel** nếu sản phẩm đồng thời nâng cấp thiết kế, nhưng phải thống nhất **chức năng, bảo vệ dữ liệu và mức chất lượng**.

## 19. Đo hiệu năng để quyết định, không dựa vào cảm giác

Một bản Compose có mã nguồn ngắn hơn không mặc nhiên nhanh hơn trên mọi thiết bị; bản RecyclerView có nhiều lớp hơn cũng không mặc nhiên chậm hơn. Hiệu năng phụ thuộc kích thước dữ liệu, cấu trúc UI, cách đọc state, image loading và thiết bị.

Cần đo các tình huống có ý nghĩa:

- Thời gian từ mở màn đến lúc hiện ghi chú từ Room.
- Độ mượt khi cuộn danh sách dài.
- Số lần reload/cập nhật row khi pending status đổi.
- Phản hồi khi nhập từ khóa liên tục.
- Tình trạng CPU/main thread khi WorkManager đồng bộ và Room phát nhiều thay đổi.
- Bộ nhớ của danh sách và hình ảnh preview.
- Trạng thái focus/IME khi load dữ liệu.
- Thời gian tạo UI khi quay lại từ back stack.

### 19.1. Công cụ kiểm tra

Tùy phiên bản dự án và thiết bị, có thể dùng:

- Android Studio Profiler và System Trace/Frame Timeline.
- Macrobenchmark cho tương tác mở màn/cuộn/khởi động có thể tái lập.
- Baseline Profiles nếu ứng dụng cần tối ưu đường chạy khởi động/điều hướng phù hợp.
- Layout Inspector và công cụ quan sát recomposition cho Compose.
- Traces và logging thời điểm repository phát dữ liệu.
- Android vitals và crash/ANR monitoring sau phát hành.

**Cách đo công bằng:** cùng tập dữ liệu, cùng thiết bị, cùng build type/điều kiện thử nghiệm, cùng đường đi người dùng. Nếu test Compose debug build trên emulator mới và XML release build trên thiết bị yếu, kết quả không so sánh trực tiếp được.

### 19.2. Những tối ưu không thuộc framework UI

Một query Room thiếu index, tải ảnh lớn trên main thread, bộ lọc chạy O(n) mỗi ký tự trên danh sách rất lớn hoặc retry mạng không kiểm soát có thể gây chậm **trong cả hai bản**. Đừng dùng migration như phương án thay thế việc đo và sửa nút thắt dữ liệu.

Với danh sách lớn, cân nhắc Paging 3 trước khi kết luận framework UI là nguyên nhân chính.

## 20. Kế hoạch chuyển đổi theo từng bước

Một lộ trình thận trọng có thể chia thành các mốc có kết quả kiểm chứng được.

### Giai đoạn A — Chuẩn hóa hợp đồng

1. Viết/tinh chỉnh `NotesListUiState` và callback trong ViewModel.
2. Bảo đảm repository trả Flow dữ liệu theo tài khoản, không hard-code UI framework.
3. Chuẩn hóa resource, mapping và các logic lọc/dữ liệu.
4. Kiểm thử trạng thái loading/empty/error/offline ở tầng ViewModel.

**Điều kiện hoàn thành:** màn Views hiện tại dùng hợp đồng này ổn định trước khi mở nhánh Compose.

### Giai đoạn B — Thử một vùng Compose nhỏ

1. Tạo `NoteRow()` và Preview cho dữ liệu đại diện.
2. Dựng một `LazyColumn` hoặc một phần nội dung trong `ComposeView`.
3. Nối **cùng** ViewModel và callback, không tạo repository thứ hai.
4. Kiểm tra focus, Back, query, scroll, item keys và accessibility.
5. Chạy screenshot test/UI test trên thiết bị đại diện.

**Điều kiện hoàn thành:** tính năng tương đương với row XML, không phát sinh lỗi dữ liệu hoặc tương tác.

### Giai đoạn C — Mở rộng phạm vi nếu có lợi

Dựa vào kết quả thử nghiệm:

- Giữ bản hybrid nếu custom View và navigation XML vẫn được bảo trì tốt.
- Chuyển cả màn khi nhu cầu thiết kế thay đổi lớn và đội ngũ có đủ năng lực.
- Dừng migration và tiếp tục sửa XML nếu thử nghiệm không mang lại giá trị đủ rõ hoặc rủi ro cao.

Không có yêu cầu nhất thiết phải chuyển toàn bộ các màn trong một sprint. **Quyết định từng phạm vi** dựa trên chi phí và kết quả thực tế.

### Giai đoạn D — Dọn mã cũ sau khi xác nhận

Chỉ xóa `item_note.xml`, Adapter, binding và test cũ **khi** màn thay thế được kiểm chứng và không còn đường chạy dùng tới chúng.

Kiểm tra:

- Có feature flag hoặc flow cũ nào còn dùng Adapter không?
- Có deep link hoặc destination vẫn mở màn XML không?
- Có style/resource chỉ dùng bởi View cũ không?
- Có thư viện dependency có thể gỡ mà không ảnh hưởng màn khác?
- Crash, ANR và phản hồi người dùng có ổn định sau rollout không?

Không xóa code cũ quá sớm rồi làm mất khả năng rollback.

## 21. Chọn phạm vi bảo trì trong ba tình huống minh họa

Các tình huống dưới đây là **giả định học tập**, không phải số liệu thật của dự án.

### Tình huống 1 — Sửa nhỏ trên màn XML ổn định

Một ứng dụng có 12 màn hình XML, màn ghi chú đã được kiểm thử tốt. Yêu cầu chỉ thay nhãn, bổ sung badge pending và sửa lỗi hiển thị khi ViewHolder được tái sử dụng.

**Lựa chọn hợp lý:** giữ Views/XML, sửa Adapter, resource và test tương ứng. Viết lại toàn màn để xử lý ba sửa đổi nhỏ làm tăng phạm vi rủi ro không cần thiết.

### Tình huống 2 — Màn ghi chú thay đổi thiết kế thường xuyên

Màn ghi chú phải hỗ trợ thẻ nhiều trạng thái, adaptive layout, nội dung mở rộng và đồng bộ theme Material 3 với nhiều màn Compose mới. ViewModel và Room đã được tách tốt.

**Lựa chọn nên đánh giá:** thử chuyển phần row/danh sách sang Compose trước; nếu test và đo đạt yêu cầu, mới quyết định chuyển cả màn. Giữ dữ liệu/WorkManager không đổi.

### Tình huống 3 — Có custom View chuyên biệt chưa có bản thay thế

Màn ghi chú gắn một custom View hiển thị nội dung phức tạp; nó có nhiều test và được dùng bởi nhiều tính năng. Các thành phần còn lại đơn giản.

**Lựa chọn phù hợp:** hybrid. Dùng `ComposeView` cho vùng cần thiết kế mới hoặc `AndroidView` giữ custom View trong màn Compose. Không bắt buộc viết lại custom View chỉ để đạt “100% Compose”.

### 21.1. Phạm vi bảo trì không đồng nghĩa phạm vi mã bị thay

Một dự án có thể thay một màn nhưng phải cập nhật:

- UI test/screenshot baseline.
- Design tokens và resources.
- Lifecycle collection và saved state.
- Thao tác điều hướng và accessibility.
- Tài liệu vận hành, QA matrix và theo dõi phát hành.

Do đó khi ước lượng công việc, hãy tính cả **kiểm chứng và hỗ trợ sau release**, không chỉ số file Kotlin/XML cần xóa hoặc thêm.

## 22. Phát hành và rollback có kiểm soát

Sau khi chọn migration, việc phát hành qua Google Play cần có tiêu chí ổn định tương ứng với sản phẩm.

### 22.1. Tín hiệu trước khi rollout

- Test tầng domain/repository/ViewModel vẫn đạt.
- UI test của màn mới đạt theo ma trận hành vi.
- Dữ liệu Room không thay đổi ngoài yêu cầu và migration schema an toàn nếu có.
- Không có dòng chảy dữ liệu giữa hai tài khoản.
- Thiết bị API tối thiểu, font scale lớn, chế độ sáng/tối và locale được kiểm tra.
- Kịch bản offline/save/retry/WorkManager hoạt động độc lập với màn.
- Có số liệu đo startup/scroll/ANR phù hợp và không có hồi quy đáng kể.

### 22.2. Có đường quay lại nếu bản mới gặp lỗi

Nếu sản phẩm sử dụng feature flag, có thể chuyển về màn XML đã được giữ lại trong một thời gian. Nhưng feature flag không tự động làm việc trên mọi phiên bản ứng dụng và cần bảo đảm cùng schema dữ liệu, route, navigation và repository.

Nếu không có runtime flag, rollback có thể cần phát hành một phiên bản sửa chữa. Vì vậy nên tránh đổi hạ tầng dữ liệu đồng thời với đổi UI; giữ hợp đồng ổn định giúp đường quay lại khả thi hơn.

### 22.3. Theo dõi sau khi phát hành

Quan sát các chỉ số có thể quy về màn ghi chú:

- Crash/ANR liên quan màn danh sách và màn sửa.
- Thời gian mở danh sách, giật khung hình khi cuộn.
- Lỗi mất nội dung nháp hoặc thao tác Back sai.
- Số lần người dùng phải thử lại do lỗi UI.
- Báo cáo accessibility, focus và bàn phím.
- Sự cố khi đổi tài khoản hoặc khôi phục tiến trình.

Không tuyên bố migration thành công chỉ vì app build và mở được màn. **Đặc tính hành vi và chất lượng sau rollout** mới trả lời liệu phạm vi bảo trì đã được chọn đúng.

## 23. Lỗi thường gặp khi so sánh hai cách hiển thị

### 23.1. So sánh hai bản khác yêu cầu

Bản XML có tìm kiếm, offline, lỗi và accessibility đầy đủ, còn bản Compose chỉ hiện 10 item đẹp mắt. Kết luận “Compose ngắn hơn rất nhiều” từ phép so sánh này không có ý nghĩa. Hai bản phải thỏa **cùng acceptance criteria**.

### 23.2. Viết lại Room/WorkManager trong cùng lần đổi UI

Lỗi dữ liệu, sync hoặc migration schema bị trộn với lỗi render. Giữ tầng dữ liệu chung nếu mục tiêu chỉ là chọn framework hiển thị.

### 23.3. Chọn framework dựa trên số dòng code

Số dòng ít không tự bảo đảm dễ test, dễ mở rộng hoặc ít bug. Cần xem xét ownership state, tập test, khả năng đọc hiểu, interop và công sức vận hành.

### 23.4. Adapter không đặt lại trạng thái row

RecyclerView tái sử dụng ViewHolder; nhãn pending có thể xuất hiện ở ghi chú không pending nếu chỉ bind nhánh true. Bind đầy đủ tất cả thuộc tính động.

### 23.5. LazyColumn không có stable key

Khi danh sách ghim/sắp xếp lại, state item có thể gắn nhầm vị trí. Dùng key ổn định tương đương với việc định nghĩa identity đúng trong DiffUtil.

### 23.6. Tạo hai nguồn sự thật khi hybrid

EditText XML giữ query riêng, Compose lại có query khác. Kết quả không khớp input. Dùng ViewModel làm owner hoặc cơ chế một nguồn sự thật phù hợp.

### 23.7. Bỏ qua vòng đời của ComposeView

Không lựa chọn disposal strategy trong Fragment có thể khiến composition giữ tài nguyên sai vòng đời. Thiết lập chiến lược theo view tree lifecycle và kiểm thử khi Fragment view bị hủy.

### 23.8. Đồng nhất “chờ đồng bộ” với “chưa lưu”

Room đã ghi thành công nhưng server chưa xác nhận; cả hai UI phải phản ánh đúng “đã lưu trên thiết bị, chờ đồng bộ”, không báo mất dữ liệu.

### 23.9. Không kiểm thử accessibility vì screenshot trông đẹp

Một row có thể đẹp nhưng thiếu nhãn TalkBack hoặc thứ tự focus không đúng. Phải test semantics ở cả Views và Compose/hybrid.

### 23.10. Xóa bản XML trước khi đủ bằng chứng

Khi migration chưa qua hết test, loại bỏ toàn bộ Adapter/XML khiến rollback khó và có thể phá màn hình khác đang dùng lại component đó.

## 24. Bài thực hành: quyết định phạm vi bảo trì cho màn ghi chú

**Tình huống giả định.** Một nhóm Android đang bảo trì ứng dụng học tập bằng Kotlin. Dữ liệu ghi chú lưu ở Room; ViewModel công khai `StateFlow<NotesListUiState>`, WorkManager gửi thay đổi offline khi đủ điều kiện mạng. Nhóm có một màn ghi chú cũ viết bằng XML/RecyclerView và đang dùng Compose ở một số màn mới.

Màn ghi chú hiện có các yêu cầu:

1. Tìm kiếm theo tiêu đề và preview.
2. Hiển thị ít nhất ba trạng thái chính: Loading, Ready, Error.
3. Phân biệt nguồn rỗng với bộ lọc không khớp.
4. Hiển thị ghi chú đang chờ đồng bộ.
5. Bấm vào ghi chú để mở bằng `accountId` và `noteId`.
6. Hỗ trợ offline, thay đổi thứ tự khi ghim và đổi tài khoản.
7. Không mất focus ô tìm kiếm khi Room phát bản ghi mới.
8. Đáp ứng TalkBack, font scale lớn và giao diện sáng/tối.

Nhóm có ba lựa chọn:

- **A:** Tiếp tục dùng XML/RecyclerView, refactor ViewModel/Adapter ở những chỗ cần.
- **B:** Giữ Fragment, thay vùng danh sách bằng `ComposeView`.
- **C:** Chuyển cả màn sang Compose với `LazyColumn`.

### Yêu cầu thực hành

1. Viết bảng so sánh A/B/C theo phạm vi code thay đổi, số loại test phải cập nhật, interop, rủi ro, khả năng rollback và mức thay đổi thiết kế tương lai.
2. Định nghĩa `NoteListItem` và `NotesListUiState` dùng chung cho cả XML và Compose.
3. Viết Adapter sử dụng `ListAdapter + DiffUtil`; giải thích vì sao cần bind false cho nhãn pending.
4. Viết Composable `LazyColumn` dùng `items(key = ...)` và callback mở note bằng ID.
5. Chỉ ra điểm dùng `repeatOnLifecycle(STARTED)` ở Fragment và `collectAsStateWithLifecycle()` ở Compose.
6. Đề xuất cách nhúng Compose bằng `ComposeView` vào Fragment hiện có; giải thích lifecycle disposal.
7. Xây dựng kế hoạch test cho Loading, Ready, Error, offline, ghim và query/focus.
8. Nêu cách xác minh một account không hiển thị note của account khác.
9. Nếu màn có 10.000 ghi chú, đề xuất phương án Room/Paging thay vì tải toàn bộ vào list.
10. Chọn phạm vi bảo trì cho **hai bối cảnh khác nhau**: một thay đổi nhỏ có deadline sát và một thiết kế lại đáng kể trong vài đợt phát hành.

### Gợi ý tự đối chiếu

Một hợp đồng dữ liệu chung:

~~~kotlin
data class NoteListItem(
    val noteId: Long,
    val title: String,
    val preview: String,
    val isPinned: Boolean,
    val pendingSync: Boolean
)

sealed interface NotesListUiState {
    object Loading : NotesListUiState
    data class Ready(
        val query: String,
        val visibleNotes: List<NoteListItem>,
        val totalCount: Int,
        val pendingSyncCount: Int
    ) : NotesListUiState
    object Error : NotesListUiState
}
~~~

Một UI XML dùng:

~~~text
Fragment + View Binding
  -> repeatOnLifecycle(STARTED)
  -> render(UiState)
  -> adapter.submitList(visibleNotes)
  -> RecyclerView + DiffUtil
~~~

Một UI Compose dùng:

~~~text
Route Composable
  -> collectAsStateWithLifecycle()
  -> NotesListScreen(UiState)
  -> LazyColumn(items(key = noteId))
  -> NoteRow(...)
~~~

Một bản hybrid dùng:

~~~text
Fragment XML chứa ComposeView
  -> ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
  -> setContent { MaterialTheme { NotesListContent(...) } }
  -> cùng ViewModel / Room
~~~

Ba sơ đồ khác nhau ở tầng UI nhưng không có lý do phải định nghĩa ba repository hoặc ba kiểu Note khác nhau.

### Câu hỏi mở rộng

Nhóm quyết định dùng Compose cho danh sách nhưng giữ EditText tìm kiếm trong XML. Sau khi xoay thiết bị, EditText hiển thị `"Room"`, trong khi Compose lọc theo query rỗng. Vấn đề xuất phát từ đâu và bạn sẽ sửa owner state thế nào? Nếu nhóm đồng thời đổi schema Room để hỗ trợ đa tài khoản, vì sao rất khó kết luận lỗi phát sinh do Compose, XML hay migration dữ liệu? Hãy đề xuất một cách chia release để giữ khả năng xác minh và rollback.

## 25. Checklist trước khi chốt lựa chọn

- [ ] Tôi đã mô tả rõ **hai cách hiển thị** có cùng yêu cầu chức năng.
- [ ] ViewModel, repository, Room và WorkManager không bị nhân đôi vì migration UI.
- [ ] Có bảng đánh giá bảo trì dựa trên nhu cầu thay đổi thực tế và kỹ năng đội ngũ.
- [ ] Đã xem xét giữ XML, hybrid và Compose toàn màn thay vì mặc định một cách.
- [ ] RecyclerView dùng DiffUtil/identity đúng; item được bind đầy đủ.
- [ ] LazyColumn dùng stable keys và state holder phù hợp.
- [ ] Views thu thập Flow theo view lifecycle, Compose thu thập theo lifecycle-aware API.
- [ ] Với ComposeView, đã xác định disposal strategy và owner state.
- [ ] Với AndroidView, đã kiểm tra listener, focus, lifecycle và accessibility.
- [ ] Tìm kiếm, empty/filter empty, lỗi, offline và pending sync có hành vi tương đương.
- [ ] Không đưa dữ liệu ghi chú lớn vào route hoặc saved state để thay thế Room.
- [ ] Việc đổi tài khoản không làm lộ ghi chú của phiên trước.
- [ ] Có UI tests, screenshot tests, test offline và test Back/phục hồi.
- [ ] Đã đo trên thiết bị đại diện thay vì dựa vào tốc độ của Preview.
- [ ] Có tiêu chí go/no-go và đường rollback trước khi xóa mã cũ.
- [ ] Phạm vi công việc bao gồm cả test, tài liệu và theo dõi sau Google Play rollout.

## 26. Tài liệu tham khảo

- [Android Developers — Views overview](https://developer.android.com/develop/ui/views/layout/declaring-layout): khai báo layout XML và View hierarchy.
- [Android Developers — RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview): Adapter, ViewHolder và danh sách.
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding): truy cập View theo layout một cách an toàn hơn.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines#restart): `repeatOnLifecycle()` và thu thập Flow trong Views.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state, sự kiện và recomposition.
- [Android Developers — Lazy lists](https://developer.android.com/develop/ui/compose/lists): `LazyColumn`, keys và cách cập nhật item.
- [Android Developers — Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView` và chiến lược dispose.
- [Android Developers — Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): `AndroidView` và xử lý tương tác.
- [Android Developers — Incrementally migrate to Compose](https://developer.android.com/develop/ui/compose/migrate/migration-strategy): di chuyển từng phần và chiến lược migration.
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing): kiểm thử semantics và hành vi Composable.
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): phân trang danh sách lớn trong RecyclerView và Compose.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): nguồn dữ liệu cục bộ và Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền và đồng bộ offline.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hiệu năng tương tác và khởi động.
- [Android Developers — App quality and Android vitals](https://developer.android.com/topic/performance/vitals): theo dõi hiệu năng và độ ổn định sau phát hành.

**Ghi nhớ:** bảo trì màn ghi chú bằng **Views/XML + RecyclerView** hay **Compose + LazyColumn** không chỉ là lựa chọn cách viết layout. Hãy giữ cùng **UiState, ViewModel, Room và WorkManager**, so sánh trên cùng yêu cầu và tập kiểm thử, rồi quyết định phạm vi thay đổi dựa trên nợ kỹ thuật, khả năng đội ngũ, chi phí interop và rủi ro phát hành. Một bản hybrid có thể là bước chuyển tốt; một màn XML ổn định cũng có thể nên giữ lại. Mục tiêu cuối cùng là **dữ liệu đúng, UI dễ sửa và hành vi người học đáng tin cậy**, không phải đạt tỷ lệ Compose cao bằng mọi giá.
