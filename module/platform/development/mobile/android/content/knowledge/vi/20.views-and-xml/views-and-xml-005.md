# Cập nhật danh sách bằng DiffUtil mà vẫn giữ trạng thái cuộn

## Mục tiêu học tập

Trong chương **Views và XML** của lộ trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn cách cập nhật **danh sách ghi chú dùng RecyclerView/XML** mà không làm người học mất vị trí đang đọc mỗi khi dữ liệu từ Room thay đổi.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa `notifyDataSetChanged()` và cơ chế tính chênh lệch bằng `DiffUtil`.
2. Xây dựng `ListAdapter<NoteRowUi, ViewHolder>` với `DiffUtil.ItemCallback`, so sánh đúng **danh tính** và **nội dung** của từng ghi chú.
3. Gửi danh sách mới bằng `submitList()`, giữ các snapshot bất biến và tránh sửa list/item cũ tại chỗ.
4. Dùng `RecyclerView.Adapter.StateRestorationPolicy.PREVENT_WHEN_EMPTY` để **trì hoãn phục hồi scroll** khi dữ liệu nạp bất đồng bộ sau xoay màn hình hoặc tái tạo Fragment.
5. Phân biệt ba nhu cầu: **giữ vị trí khi cập nhật vài dòng**, **phục hồi sau cấu hình thay đổi**, và **neo cùng ghi chú khi danh sách bị sắp xếp/chèn/xóa**.
6. Bảo toàn một anchor bằng **ID ghi chú + khoảng lệch pixel** cho những lần thay đổi thứ tự có chủ đích, không sử dụng `scrollToPosition(0)` sau mỗi emission.
7. Kết nối `RecyclerView` với ViewModel/StateFlow và Room, xử lý vòng đời của View Binding, đồng thời kiểm thử identity, cập nhật và vị trí cuộn.
8. Nhận biết các lỗi: hàng chớp nháy, trùng danh tính, click sai ID, `submitList` callback bị bỏ qua, rỗng lúc loading và mất trạng thái khi quay lại màn hình.

**Tình huống xuyên suốt:** ứng dụng học tập ngoại tuyến có màn hình **Sổ tay** với khoảng 100 ghi chú. Người học đang đọc gần ghi chú số `42`. WorkManager hoàn tất đồng bộ và Room phát danh sách mới: một ghi chú được sửa tiêu đề, một ghi chú được ghim hoặc một bản mới xuất hiện. Màn hình dùng **XML Views + RecyclerView** (không phải `LazyColumn` của Compose) nhưng vẫn lấy dữ liệu từ repository/ViewModel như phần còn lại của ứng dụng.

---

## 1. Định nghĩa trước thế nào là “giữ vị trí cuộn”

Câu “DiffUtil giữ scroll” quá ngắn và dễ gây hiểu nhầm. Có ít nhất ba yêu cầu khác nhau:

| Tình huống | Người học đang làm gì? | Điều muốn giữ |
|---|---|---|
| **A. Dữ liệu đổi, thứ tự hầu như giữ nguyên** | Đang đọc hàng giữa danh sách; Room cập nhật `isPinned`/trích đoạn của một hàng | Danh sách không nhảy về đầu, không nhấp nháy toàn bộ |
| **B. Activity/Fragment được tạo lại** | Xoay máy, thay kích thước cửa sổ hoặc quay lại màn hình khi dữ liệu load chậm | Phục hồi offset/cuộn trước đó **sau khi Adapter có dữ liệu** |
| **C. Danh sách bị chèn/sắp xếp/lọc** | Một ghi chú mới xuất hiện phía trên; đổi “Mới nhất” sang “Theo tên” | Giữ **đúng ghi chú đang đọc** trong viewport nếu còn tồn tại, không chỉ giữ số thứ tự |

**Kết luận quan trọng:** `DiffUtil` chủ yếu trả lời “những dòng nào đã thay đổi?”. Nó **không** tự hứa bảo toàn chính xác ID đang nhìn ở tất cả trường hợp chèn/xóa/sắp xếp lại. `StateRestorationPolicy` giải quyết một vấn đề riêng: thời điểm RecyclerView được phép khôi phục trạng thái của LayoutManager sau khi view được dựng lại.

### 1.1. Dữ liệu thử nhất quán

Sử dụng các bản ghi có **ID ổn định**:

| ID | Tiêu đề ban đầu | Ghim? | Trích đoạn |
|---:|---|---|---|
| `40L` | Lập trình Kotlin | Không | `data class, sealed class` |
| `41L` | ViewModel cơ bản | Không | `UI state và event` |
| `42L` | RecyclerView và DiffUtil | Không | `Cập nhật theo ID` |
| `43L` | Room ngoại tuyến | Không | `DAO và Flow` |
| `44L` | WorkManager | Không | `Tác vụ nền` |

Trong danh sách thật còn nhiều hàng trước và sau. Ở bước kiểm thử, ta giả định ID `42L` đang hiện ở gần phần trên của viewport, cách mép nội dung của RecyclerView **24 px**.

Lưu ý `24 px` ở đây là khoảng lệch **đo bằng pixel** của View, không phải `24.dp`; chúng không tương đương giữa mọi mật độ màn hình.

### 1.2. Tiêu chí đạt

- Sửa `summary` của ghi chú `43`: viewport không tự về `position=0`; ghi chú `42` vẫn đọc được.
- Xoay khi danh sách đang ở khoảng hàng 42, nguồn Room trả dữ liệu sau một khoảng trễ: RecyclerView phục hồi scroll sau khi danh sách sẵn sàng.
- Chèn một ghi chú mới vào trước `42` theo tiêu chí sắp xếp: nếu sản phẩm yêu cầu “giữ đúng hàng đang đọc”, phải dựa vào **ID `42L`** chứ không chỉ vị trí số 42.
- Tắt mạng không khiến danh sách bị xóa và tạo lại liên tục; Room vẫn là nguồn đọc local.

---

## 2. RecyclerView, Adapter và DiffUtil có trách nhiệm gì?

Trong giao diện Views:

- `RecyclerView` tái sử dụng ViewHolder để hiển thị phần danh sách người dùng có thể nhìn và cuộn.
- `LayoutManager` (ví dụ `LinearLayoutManager`) bố trí các hàng, giữ thông tin vị trí/cuộn và hỗ trợ lưu/khôi phục layout state.
- `Adapter` chuyển dữ liệu của một hàng thành những View cụ thể.
- `DiffUtil` so sánh **danh sách cũ và mới**, tạo các cập nhật chi tiết: chèn, xóa, di chuyển hoặc thay đổi nội dung.
- `ListAdapter` là Adapter dựa trên `AsyncListDiffer`, thuận tiện vì nhận list qua `submitList()` và xử lý phần lớn thao tác diff bất đồng bộ.

~~~mermaid
flowchart TD
    DB[(Room: note_records)] --> Repo[NotesRepository]
    Repo --> VM[NotesViewModel: StateFlow]
    VM --> Fragment[NotesFragment]
    Fragment -->|submitList snapshot mới| ListAdapter
    ListAdapter -->|DiffUtil.ItemCallback| Diff[Chèn / xóa / đổi / di chuyển]
    Diff --> RecyclerView
    RecyclerView --> LayoutManager[LinearLayoutManager]
    LayoutManager --> Viewport[Viewport và vị trí cuộn]
~~~

### 2.1. Vì sao không dùng `notifyDataSetChanged()` mọi lần?

Mẫu dễ viết nhưng gây nhiều vấn đề:

~~~kotlin
notes.clear()
notes.addAll(newNotes)
notifyDataSetChanged()
~~~

`notifyDataSetChanged()` báo rằng **toàn bộ tập dữ liệu có thể đã thay đổi**. RecyclerView mất thông tin chi tiết về hàng nào thêm/xóa/sửa; việc rebind và animation có thể không tối ưu, gây nhấp nháy và làm khó việc giữ neo nội dung khi danh sách thay đổi.

Tuy nhiên, phát biểu **“notifyDataSetChanged luôn reset scroll về đầu”** cũng không chính xác. Việc reset còn phụ thuộc việc có thay Adapter/LayoutManager, dữ liệu đang rỗng, cách restore state và các lệnh `scrollToPosition` trong code. `DiffUtil` cải thiện cập nhật có cấu trúc; vấn đề scroll cần kiểm tra riêng.

### 2.2. Trước và sau một lần cập nhật

~~~text
Danh sách trước:
  ID 40 | Lập trình Kotlin
  ID 41 | ViewModel cơ bản
  ID 42 | RecyclerView và DiffUtil   ← người học đang đọc
  ID 43 | Room ngoại tuyến
  ID 44 | WorkManager

Danh sách sau khi Room cập nhật trích đoạn của ID 43:
  ID 40 | Lập trình Kotlin
  ID 41 | ViewModel cơ bản
  ID 42 | RecyclerView và DiffUtil
  ID 43 | Room ngoại tuyến (trích đoạn mới)
  ID 44 | WorkManager

DiffUtil:
  Không chèn/xóa item
  Chỉ có một thay đổi nội dung của ID 43
~~~

Khi adapter nhận cập nhật có phạm vi hẹp, RecyclerView có điều kiện giữ các view và vị trí ổn định hơn so với việc làm mới mù toàn bộ danh sách.

---

## 3. Hai phép so sánh bắt buộc của DiffUtil

`DiffUtil.ItemCallback<T>` có hai phương thức quan trọng:

~~~kotlin
override fun areItemsTheSame(oldItem: T, newItem: T): Boolean

override fun areContentsTheSame(oldItem: T, newItem: T): Boolean
~~~

### 3.1. `areItemsTheSame`: có phải cùng bản ghi?

Với ghi chú có khóa bền vững `id`:

~~~kotlin
override fun areItemsTheSame(
    oldItem: NoteRowUi,
    newItem: NoteRowUi
): Boolean = oldItem.id == newItem.id
~~~

Cùng ID nghĩa là hai snapshot đại diện **cùng một ghi chú**, ngay cả khi title/body/trạng thái ghim đã thay đổi.

**Không dùng vị trí Adapter** làm danh tính: sắp xếp lại danh sách làm vị trí thay đổi dù bản ghi vẫn là một.

### 3.2. `areContentsTheSame`: các thông tin hiển thị có giống nhau?

~~~kotlin
override fun areContentsTheSame(
    oldItem: NoteRowUi,
    newItem: NoteRowUi
): Boolean = oldItem == newItem
~~~

Với data class có các thuộc tính hiển thị bất biến, `==` so sánh nội dung thích hợp. Nếu UI chỉ hiển thị một tập con của entity, nên dùng một `NoteRowUi` đã map đúng các field ảnh hưởng đến giao diện.

**Không dùng** `oldItem === newItem` làm phép kiểm tra nội dung. So sánh tham chiếu không phản ánh trường hiển thị có đổi hay không, và không giải quyết việc object bị sửa tại chỗ.

### 3.3. Bảng dự đoán kết quả

| Cặp cũ/mới | `areItemsTheSame` | `areContentsTheSame` | Ý nghĩa |
|---|---|---|---|
| ID 42, title cũ và mới giống hệt | `true` | `true` | Không cần cập nhật nội dung |
| ID 42, summary thay đổi | `true` | `false` | Cùng bản ghi, cần rebind một phần/toàn phần |
| ID 42 so với ID 43 | `false` | Không gọi cho cặp này | Hai bản ghi khác nhau |
| ID 42 được chuyển lên đầu do ghim | `true` đối với cùng ID 42 | Tùy nội dung | Có thể có move và change |
| ID 42 bị xóa | Không có cặp phù hợp ở list mới | Không áp dụng | Dispatch remove |

`areContentsTheSame` chỉ được gọi cho cặp đã xác định là **cùng item**. Khi identity không ổn định, RecyclerView có thể đối xử với một lần sửa như xóa bản cũ và thêm bản mới, gây biến động viewport/animation.

---

## 4. Chuẩn bị model giao diện bất biến

Dùng một data class rõ ràng cho một hàng:

~~~kotlin
data class NoteRowUi(
    val id: Long,
    val title: String,
    val preview: String,
    val updatedLabel: String,
    val isPinned: Boolean
)
~~~

Dữ liệu thử:

~~~kotlin
val before = listOf(
    NoteRowUi(
        id = 42L,
        title = "RecyclerView và DiffUtil",
        preview = "Cập nhật theo ID",
        updatedLabel = "Hôm nay",
        isPinned = false
    ),
    NoteRowUi(
        id = 43L,
        title = "Room ngoại tuyến",
        preview = "DAO và Flow",
        updatedLabel = "Hôm qua",
        isPinned = false
    )
)

val after = before.map { note ->
    if (note.id == 43L) {
        note.copy(preview = "DAO, Flow và migration")
    } else {
        note
    }
}
~~~

`before` không bị thay đổi. `after` là một list mới; ghi chú `43L` cũng là **object mới** với preview mới.

### 4.1. Vì sao không mutate currentList?

Sai:

~~~kotlin
// Không dùng: ListAdapter không hỗ trợ bạn thay dữ liệu currentList tại chỗ.
val editable = adapter.currentList as MutableList<NoteRowUi>
editable[0] = editable[0].copy(title = "Tiêu đề mới")
adapter.submitList(editable)
~~~

Ngoài khả năng lỗi khi ép kiểu list chỉ đọc, phép so sánh có thể không còn thấy snapshot cũ đúng nghĩa. `ListAdapter.currentList` là list hiện đang hiển thị và **không được mutate**.

Đúng: repository/ViewModel phát ra snapshot mới, hoặc tạo list mới bằng `map`, `filter`, `toList` và truyền vào `submitList(newList)`. Không sửa các object cũ sau khi đã gửi cho differ.

### 4.2. Giữ ID bền vững qua các lần load

Một lỗi nguy hiểm:

~~~kotlin
// Sai: tạo ID dựa trên vị trí hiển thị.
val items = notes.mapIndexed { index, note ->
    NoteRowUi(
        id = index.toLong(),
        title = note.title,
        preview = note.preview,
        updatedLabel = note.updatedLabel,
        isPinned = note.isPinned
    )
}
~~~

Khi chèn một item ở đầu, tất cả ID phía dưới đổi. `DiffUtil` không còn nhận ra cùng một ghi chú nữa. Sử dụng **ID từ Room/nguồn dữ liệu** (hoặc một stable key thuộc domain), không suy ra từ thứ tự.

---

## 5. Tạo giao diện XML cho RecyclerView

Bài này chủ động dùng Views/XML vì nhiều ứng dụng Android phải tiếp tục duy trì RecyclerView trong lúc từng bước chuyển màn hình mới sang Compose. Không cần chuyển toàn bộ ứng dụng sang Compose mới có thể áp dụng ViewModel/Room/WorkManager.

### 5.1. Layout danh sách

Ví dụ `fragment_notes.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.recyclerview.widget.RecyclerView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/notesRecycler"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:clipToPadding="false"
    android:paddingBottom="16dp" />
~~~

Điểm cần chú ý:

- RecyclerView có **ID ổn định** để hệ thống view hierarchy có thể lưu/khôi phục state.
- Chiều cao/chiều rộng cho phép RecyclerView đo và cuộn; không bọc nó trong `ScrollView` dọc chỉ để hiển thị thêm các hàng.
- `clipToPadding="false"` giúp nội dung cuộn vào vùng padding theo thiết kế. Nó không quyết định logic DiffUtil.

### 5.2. Layout một hàng

Ví dụ `item_note.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:minHeight="64dp"
    android:paddingHorizontal="16dp"
    android:paddingVertical="12dp">

    <TextView
        android:id="@+id/title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textAppearance="?attr/textAppearanceTitleMedium"
        android:maxLines="1"
        android:ellipsize="end" />

    <TextView
        android:id="@+id/preview"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:maxLines="2"
        android:ellipsize="end" />

    <TextView
        android:id="@+id/updated"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />

    <TextView
        android:id="@+id/pinBadge"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Đã ghim"
        android:visibility="gone" />
</LinearLayout>
~~~

Layout này tối giản để dễ học. Trong sản phẩm thật, chuyển chuỗi `Đã ghim` sang `strings.xml`, dùng theme Material phù hợp, bổ sung trạng thái pressed/selected, kiểm tra TalkBack và vùng chạm.

### 5.3. View Binding được sinh ra từ XML

Khi bật `viewBinding` trong module Android, các layout trên tạo ra lớp kiểu `FragmentNotesBinding` và `ItemNoteBinding`. Vì lớp sinh tự động phụ thuộc tên file XML, nếu dự án đặt tên khác thì tên binding cũng khác.

Ví dụ bật View Binding trong cấu hình module:

~~~kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
~~~

Đoạn cấu hình dùng trong một module đã có plugin Android và những thiết lập Gradle khác; không phải build script độc lập.

---

## 6. Viết ListAdapter và DiffUtil.ItemCallback

### 6.1. Phiên bản cơ bản: full bind

~~~kotlin
import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.core.view.isVisible
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.ListAdapter
import androidx.recyclerview.widget.RecyclerView

class NotesAdapter(
    private val onOpenNote: (Long) -> Unit
) : ListAdapter<NoteRowUi, NotesAdapter.NoteHolder>(NOTE_DIFF) {

    companion object {
        val NOTE_DIFF = object : DiffUtil.ItemCallback<NoteRowUi>() {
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

    inner class NoteHolder(
        private val binding: ItemNoteBinding
    ) : RecyclerView.ViewHolder(binding.root) {

        init {
            binding.root.setOnClickListener {
                val position = bindingAdapterPosition
                if (position != RecyclerView.NO_POSITION) {
                    onOpenNote(getItem(position).id)
                }
            }
        }

        fun bind(note: NoteRowUi) {
            binding.title.text = note.title
            binding.preview.text = note.preview
            binding.updated.text = note.updatedLabel
            binding.pinBadge.isVisible = note.isPinned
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

Đây là implementation có thể dùng làm điểm khởi đầu khi project đã có XML `item_note.xml`, View Binding và các dependency RecyclerView/Core phù hợp.

**Đọc từng phần:**

1. `NotesAdapter` kế thừa `ListAdapter`, không tự quản lý một `MutableList` riêng.
2. `NOTE_DIFF` xác định bản ghi nào là cùng note, sau đó so sánh các field hiển thị.
3. `onCreateViewHolder` inflate đúng layout của hàng; `onBindViewHolder` lấy item bằng `getItem(position)`.
4. `NoteHolder` đặt click listener **một lần** trong `init`; tại thời điểm người dùng nhấn mới lấy `bindingAdapterPosition`.
5. Nếu `bindingAdapterPosition == RecyclerView.NO_POSITION`, bỏ qua click vì item có thể đã bị remove hoặc đang trong animation.
6. Gọi `onOpenNote(getItem(position).id)` thay vì giữ một `noteId` cũ trong listener.

### 6.2. Vì sao không bắt ID từ lúc bind rồi giữ mãi?

Mẫu dễ sai:

~~~kotlin
fun bind(note: NoteRowUi) {
    binding.root.setOnClickListener {
        // Nếu cấu hình RecyclerView/payload không cập nhật như dự kiến,
        // callback có thể giữ object cũ hoặc gây set listener lặp.
        onOpenNote(note.id)
    }
}
~~~

Việc đặt listener trong `bind` **không mặc định sai** nếu mỗi lần bind đều thay đúng callback và item data là snapshot. Nhưng khi có payload bind, reordering và nhiều loại view, lấy `bindingAdapterPosition` lúc click thường giúp tránh việc listener giữ item không còn tương ứng với hàng đang hiển thị. Dù chọn cách nào, test click sau thao tác move/remove.

---

## 7. Gắn Adapter trong Fragment và thu thập dữ liệu từ ViewModel

Fragment quản lý `RecyclerView` và View Binding. ViewModel/Room giữ dữ liệu; Adapter chỉ vẽ list.

### 7.1. Contract dữ liệu giả định

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    // Trong app thật, mapper có thể chuyển NoteEntity sang NoteRowUi ở ViewModel.
    fun observeNoteRows(): Flow<List<NoteRowUi>>
}
~~~

ViewModel:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<NoteRowUi>> =
        repository.observeNoteRows().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
~~~

Đây là ví dụ ngắn cho đường đi `Room → Repository → StateFlow → Fragment`. Với dữ liệu thực, nên dùng UI state phân biệt **Loading / Ready(emptyList) / Ready(items) / Error**; `emptyList()` mặc định ở ví dụ không cho biết đã tải xong hay chưa.

### 7.2. Fragment sử dụng RecyclerView

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import kotlinx.coroutines.launch

class NotesFragment : Fragment(R.layout.fragment_notes) {
    // Cần ViewModel factory/DI phù hợp để cấp NotesRepository.
    private val viewModel: NotesViewModel by viewModels()

    private var _binding: FragmentNotesBinding? = null
    private val binding get() = requireNotNull(_binding)

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNotesBinding.bind(view)

        val notesAdapter = NotesAdapter(
            onOpenNote = { noteId ->
                // Điều hướng với ID noteId qua Navigation/host của app.
            }
        )

        binding.notesRecycler.layoutManager =
            LinearLayoutManager(requireContext())

        notesAdapter.stateRestorationPolicy =
            RecyclerView.Adapter.StateRestorationPolicy
                .PREVENT_WHEN_EMPTY

        binding.notesRecycler.adapter = notesAdapter

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.notes.collect { rows ->
                    notesAdapter.submitList(rows)
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding?.notesRecycler?.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Những điều đoạn code bảo đảm và không bảo đảm:**

- `repeatOnLifecycle(STARTED)` chỉ thu thập khi vòng đời của **view Fragment** đang ở trạng thái phù hợp.
- `submitList(rows)` gửi snapshot tới differ, không cần `notifyDataSetChanged()`.
- `PREVENT_WHEN_EMPTY` được đặt **trước khi gắn Adapter** vào RecyclerView, giúp hoãn việc khôi phục layout state khi adapter chưa có item. API này có từ RecyclerView 1.2.0; dự án cần dùng một phiên bản AndroidX RecyclerView tương thích.
- `LinearLayoutManager` được tạo khi view của Fragment tạo ra, **không** tạo lại trong mỗi lần Flow phát dữ liệu.
- Không có `scrollToPosition(0)` sau mỗi cập nhật.
- `onDestroyView` giải phóng adapter khỏi RecyclerView của view đã hủy; dữ liệu vẫn thuộc ViewModel/Room.
- `by viewModels()` đòi có constructor/factory/DI hỗ trợ `NotesViewModel(repository)`; không phải đoạn code tự tạo repository.
- Với `emptyList()` ban đầu, người dùng có thể nhìn thấy một danh sách rỗng thoáng qua. UI sản phẩm nên hiển thị loading riêng để không hiểu nhầm “không có ghi chú”.

**Không cố lưu layout state trong ViewModel theo từng đợt Flow.** RecyclerView/LayoutManager đã có cơ chế lưu view state; ưu tiên dùng đúng cơ chế đó rồi bổ sung logic anchor theo ID khi nghiệp vụ yêu cầu.

---

## 8. Phục hồi scroll sau xoay khi danh sách được nạp bất đồng bộ

Đây là một nửa cốt lõi của bài. Một sai lầm phổ biến là RecyclerView cố khôi phục vị trí cuộn **khi Adapter vẫn đang rỗng**, rồi không quay lại đúng vị trí sau khi Room trả dữ liệu.

### 8.1. Chính sách StateRestorationPolicy

RecyclerView Adapter có ba giá trị:

| Chính sách | Khi nào cho phép khôi phục state? | Dùng khi |
|---|---|---|
| `ALLOW` | Ngay khi RecyclerView sẵn sàng layout | Data có sẵn tức thì, adapter không qua giai đoạn chưa nạp |
| `PREVENT_WHEN_EMPTY` | Khi adapter có **ít nhất một item** | Danh sách thường nạp async; loading dùng itemCount=0 |
| `PREVENT` | Chỉ khi code đổi policy sang `ALLOW`/`PREVENT_WHEN_EMPTY` | Cần tự xác định thời điểm dữ liệu thật sẵn sàng; adapter có placeholder/loading item |

Mặc định thường là `ALLOW`. Với app Room/Flow tải bất đồng bộ, đặt:

~~~kotlin
notesAdapter.stateRestorationPolicy =
    RecyclerView.Adapter.StateRestorationPolicy.PREVENT_WHEN_EMPTY
~~~

**Ý nghĩa chính xác:** `PREVENT_WHEN_EMPTY` **không** chụp vị trí cuộn theo ID ghi chú; nó chỉ trì hoãn việc cung cấp saved layout state cho LayoutManager cho tới khi Adapter có item.

### 8.2. Diễn biến khôi phục khi xoay

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant Old as RecyclerView cũ
    participant A as Activity/Fragment mới
    participant RV as RecyclerView mới
    participant Repo as Room/Flow
    U->>Old: Cuộn tới khoảng ID 42
    U->>A: Xoay màn hình
    Note over Old: View hierarchy lưu trạng thái layout
    A->>RV: Tạo view mới, Adapter ban đầu rỗng
    Note over RV: PREVENT_WHEN_EMPTY hoãn restore
    Repo-->>A: Danh sách ghi chú thực
    A->>RV: adapter.submitList(items)
    RV->>RV: Diff/đổi itemCount
    Note over RV: Khi có >=1 item, LayoutManager nhận saved state
    RV-->>U: Hiện gần vị trí cuộn trước đó
~~~

**Điều kiện:** view hierarchy/Fragment thực sự được hệ thống lưu/khôi phục; RecyclerView có ID ổn định; LayoutManager tương thích; Adapter nhận dữ liệu đủ để khôi phục. `PREVENT_WHEN_EMPTY` không thể phục hồi khi app chưa từng có saved state hoặc người dùng xóa dữ liệu ứng dụng.

### 8.3. Khi nào PREVENT_WHEN_EMPTY chưa đủ?

Nếu Adapter thêm một **hàng loading giả** khi dữ liệu thật vẫn chưa đến, `itemCount` đã bằng 1, và policy cho phép restore **quá sớm**. Khi đó chọn `PREVENT` cho tới khi dữ liệu thật được áp dụng.

Ví dụ nguyên tắc:

~~~kotlin
adapter.stateRestorationPolicy =
    RecyclerView.Adapter.StateRestorationPolicy.PREVENT

// Chỉ khi danh sách dữ liệu thật đã sẵn sàng và đã được áp dụng:
adapter.stateRestorationPolicy =
    RecyclerView.Adapter.StateRestorationPolicy.ALLOW
~~~

Đừng chuyển sang `ALLOW` chỉ vì đã **gọi** `submitList` với danh sách không rỗng: quá trình diff có thể chưa commit. Với `ListAdapter`, có thể dùng `onCurrentListChanged(previousList, currentList)` để biết danh sách **đã được áp dụng**, hoặc dùng commit callback cho một request có kiểm soát, với lưu ý callback có thể bị bỏ qua khi request bị thay thế (phần 10).

**Trường hợp Ready(empty):** khi nguồn thật sự đã tải xong nhưng không có hàng nào, không có scroll có ý nghĩa để khôi phục vào danh sách trống. Nếu dùng `PREVENT`, UI cần quyết định khi nào cho phép restore trở lại và tránh giữ policy `PREVENT` vô thời hạn; với `PREVENT_WHEN_EMPTY`, sự phục hồi sẽ đợi tới khi xuất hiện ít nhất một hàng.

### 8.4. Không làm thế này khi nhận Flow

~~~kotlin
viewModel.notes.collect { rows ->
    binding.notesRecycler.layoutManager =
        LinearLayoutManager(requireContext())

    notesAdapter.submitList(rows)

    binding.notesRecycler.scrollToPosition(0)
}
~~~

Dù `DiffUtil` hoạt động đúng, hai dòng tạo LayoutManager mới và cuộn về đầu đã **chủ động xóa trải nghiệm** người dùng. Chỉ thay List, không reset LayoutManager mỗi emission.

### 8.5. Khi chuyển sang màn hình chi tiết rồi quay lại

Nếu Fragment danh sách nằm trong Navigation back stack, khi quay lại, view có thể được dựng lại và khôi phục view hierarchy state theo cơ chế của Fragment/Navigation. `PREVENT_WHEN_EMPTY` hữu ích nếu list từ Room đến muộn.

Tuy nhiên, nếu hành vi điều hướng **pop luôn Fragment danh sách rồi tạo Fragment mới từ đầu**, không có entry/state tương ứng để khôi phục; cần thiết kế navigation đúng hoặc lưu anchor một cách có chủ đích. Giữ một Fragment/entry trên back stack khác với việc mở màn hình danh sách mới bằng `navigate()`.

---

## 9. Khi dữ liệu đổi thứ tự: giữ neo theo ID ghi chú

DiffUtil mô tả các thay đổi từ list cũ sang list mới. Nhưng khi có nhiều item chèn **phía trên vùng nhìn**, người học thường quan tâm tới **cùng ghi chú đang đọc**, không phải “cùng vị trí adapter số 42”.

Giả sử:

~~~text
Trước:
  vị trí 40: ID 40
  vị trí 41: ID 41
  vị trí 42: ID 42  ← anchor, cách mép trên 24 px

Một ghi chú mới được chèn trước vùng này:
  vị trí 40: ID 99
  vị trí 41: ID 40
  vị trí 42: ID 41
  vị trí 43: ID 42  ← vẫn muốn giữ ID 42
~~~

**Lưu vị trí index=42 không đủ:** sau chèn nó chỉ tới ID 41. Ta cần lưu `noteId=42L` và `offsetPx=24`, sau khi list mới được áp dụng tìm lại ID 42 ở `position=43`.

### 9.1. Lấy anchor của viewport

~~~kotlin
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView

data class ScrollAnchor(
    val noteId: Long,
    val offsetPx: Int
)

fun captureAnchor(
    recyclerView: RecyclerView,
    layoutManager: LinearLayoutManager,
    adapter: NotesAdapter
): ScrollAnchor? {
    val position = layoutManager.findFirstVisibleItemPosition()
    val rows = adapter.currentList

    if (position !in rows.indices) return null

    val view = layoutManager.findViewByPosition(position)
        ?: return null

    return ScrollAnchor(
        noteId = rows[position].id,
        offsetPx = view.top - recyclerView.paddingTop
    )
}
~~~

`findFirstVisibleItemPosition()` tìm item nhìn thấy đầu tiên; `view.top - recyclerView.paddingTop` là offset từ mép **nội dung** của RecyclerView, có thể âm khi hàng đầu bị cuộn che một phần.

**Giả định của mẫu:** `LinearLayoutManager` chạy dọc, `reverseLayout=false` và không có sticky header che vùng trên. Nếu dùng RTL/horizontal, `stackFromEnd`, `reverseLayout`, item decoration hoặc ConcatAdapter, cách đo offset phải được điều chỉnh theo cạnh bắt đầu và hệ tọa độ của LayoutManager.

### 9.2. Nhận sự kiện khi ListAdapter thật sự đổi list

Trong `NotesAdapter` có thể thêm:

~~~kotlin
var onListChanged: ((List<NoteRowUi>) -> Unit)? = null

override fun onCurrentListChanged(
    previousList: List<NoteRowUi>,
    currentList: List<NoteRowUi>
) {
    super.onCurrentListChanged(previousList, currentList)
    onListChanged?.invoke(currentList)
}
~~~

Đặt hai thành viên này **bên trong lớp NotesAdapter** đã tạo ở phần 6. `onCurrentListChanged` giúp biết snapshot nào thực sự đang hiển thị sau khi diff được áp dụng. Chỉ dùng callback để **phối hợp UI scroll**, không lưu dữ liệu vào Room ở đây.

### 9.3. Một lần cập nhật có chủ đích và anchor đang chờ

Mẫu dưới đây dành cho **một thao tác sắp xếp/chèn có chủ đích**. Nó giả định bạn có `recyclerView`, `layoutManager` và `adapter` của cùng màn hình; không chạy cho mọi emission bình thường từ Room.

~~~kotlin
data class PendingScrollRestore(
    val anchor: ScrollAnchor,
    val target: List<NoteRowUi>
)

var pendingRestore: PendingScrollRestore? = null

adapter.onListChanged = changed@{ applied ->
    val request = pendingRestore ?: return@changed

    // Chỉ restore cho snapshot đích đã được áp dụng.
    if (applied != request.target) return@changed

    pendingRestore = null
    val newPosition = applied.indexOfFirst {
        it.id == request.anchor.noteId
    }

    if (newPosition >= 0) {
        layoutManager.scrollToPositionWithOffset(
            newPosition,
            request.anchor.offsetPx
        )
    }
}

fun showSortedNotesPreservingAnchor(
    newRows: List<NoteRowUi>
) {
    val snapshot = newRows.toList()
    if (snapshot == adapter.currentList) return

    val anchor = captureAnchor(
        recyclerView,
        layoutManager,
        adapter
    )

    pendingRestore = anchor?.let {
        PendingScrollRestore(it, snapshot)
    }

    adapter.submitList(snapshot)
}
~~~

**Giải thích:**

- Chụp anchor **trước** khi cập nhật.
- Gửi một **snapshot mới** vào `submitList`.
- Chỉ sau khi differ áp dụng danh sách đích, tìm ID cũ trong danh sách mới và dùng `scrollToPositionWithOffset`.
- Nếu ID cũ bị xóa hoặc lọc khỏi list, hàm **không cố cuộn về một ID không tồn tại**. Sản phẩm phải định nghĩa fallback như giữ gần vị trí cũ hoặc chọn hàng kế cận.
- `applied != request.target` bỏ qua các snapshot trung gian chưa phải mục tiêu. Khi nhiều đợt cập nhật liên tiếp, cần quản lý generation và chính sách người dùng thay đổi thao tác.
- Nếu list mới bằng list hiện tại, không chạy restore không cần thiết.

### 9.4. Đừng giành quyền cuộn của người dùng

Giả sử người học vừa thực hiện lệnh sắp xếp rồi **kéo danh sách bằng tay** trong lúc diff đang chạy. Nếu một anchor đã chụp từ trước được khôi phục muộn, màn hình có thể giật trở lại vị trí cũ và gây khó chịu.

Có thể hủy pending khi bắt đầu kéo thủ công:

~~~kotlin
recyclerView.addOnScrollListener(
    object : RecyclerView.OnScrollListener() {
        override fun onScrollStateChanged(
            recyclerView: RecyclerView,
            newState: Int
        ) {
            if (newState == RecyclerView.SCROLL_STATE_DRAGGING) {
                pendingRestore = null
            }
        }
    }
)
~~~

Nếu đăng ký listener trong Fragment, cần gỡ listener khi view bị hủy hoặc tạo nó theo scope của view. Đây là mã bổ sung cho một màn hình có yêu cầu giữ anchor đặc biệt, **không phải** đoạn code phải cài ở mọi RecyclerView.

**Nguyên tắc thực hành:** nếu RecyclerView giữ đúng vị trí mà không can thiệp, **đừng thêm manual restoration**. Chỉ chọn cơ chế theo ID khi test cho thấy thao tác insert/reorder làm người dùng mất đúng hàng đang đọc.

### 9.5. Stable IDs khác với ID dùng trong DiffUtil

RecyclerView Adapter còn có `setHasStableIds(true)` và `getItemId(position)`. Chúng liên quan tới hệ thống nhận diện ViewHolder, animation và một số hành vi RecyclerView.

`DiffUtil.ItemCallback.areItemsTheSame` **không tự động bật stable IDs** và cũng **không yêu cầu** bật stable IDs để hoạt động. Với `ListAdapter` dùng `id` bền vững trong callback, thường có thể bắt đầu **không bật** stable IDs.

Nếu thật sự cần, phải đảm bảo ID duy nhất và không đổi theo thời gian, cài `getItemId(position)` nhất quán và kiểm tra ảnh hưởng với ConcatAdapter/nhiều kiểu item. Không bật chỉ vì nghĩ rằng nó sẽ tự lưu vị trí cuộn theo ID; policy restore của LayoutManager vẫn là khái niệm khác.

---

## 10. Cần hiểu đúng submitList và xử lý cập nhật bất đồng bộ

### 10.1. Khi gọi submitList

~~~kotlin
adapter.submitList(newNotes)
~~~

Nếu danh sách trước đó đã tồn tại, `ListAdapter` dùng `AsyncListDiffer` để tính diff ở background rồi dispatch thay đổi lên main thread. UI không cần tự gọi `DiffUtil.calculateDiff` mỗi lần khi đã dùng `ListAdapter`.

### 10.2. Không mặc định commit callback luôn chạy

Có overload:

~~~kotlin
adapter.submitList(newNotes) {
    // Được gọi khi danh sách này được commit nếu request thực sự được áp dụng.
}
~~~

**Giới hạn quan trọng:** nếu gửi danh sách A rồi lập tức gửi danh sách B, differ có thể bỏ qua kết quả A và chỉ áp dụng B; **callback của A có thể không chạy**. Vì thế không dùng callback này làm **điểm duy nhất** để bỏ loading toàn màn hình, unlock workflow hoặc xác nhận ghi dữ liệu nghiệp vụ.

Với nhu cầu biết “snapshot nào đang hiển thị”, `onCurrentListChanged(previous, current)` thường rõ hơn. Dù vậy, vẫn cần phân biệt **list đã commit** với **RecyclerView đã hoàn thành layout và hiển thị trên màn hình**; nếu test phải đo bounds pixel sau layout, hãy chờ trạng thái UI/idle phù hợp.

### 10.3. Đừng để nhiều nguồn cùng ghi Adapter

Ví dụ xấu:

~~~text
Room Flow -> submitList(roomRows)
Search TextWatcher -> submitList(filteredRows)
WorkManager callback -> submitList(syncRows)
Toolbar filter -> notifyDataSetChanged()
~~~

Các nguồn cập nhật lẫn nhau có thể khiến list “nhảy” theo trạng thái cuối cùng gửi đến, dù DiffUtil không có lỗi.

Thiết kế tốt hơn:

~~~mermaid
flowchart TD
    Room[Room notes Flow] --> VM[NotesViewModel]
    Search[Search query state] --> VM
    Sort[Sort mode state] --> VM
    VM --> Combine[combine/filter/sort thành 1 StateFlow UI list]
    Combine --> Fragment[Fragment collector]
    Fragment -->|1 đường submitList| Adapter[ListAdapter]
~~~

Khi dữ liệu được lọc/sắp xếp, ViewModel tạo snapshot mới. Fragment làm nhiệm vụ **bind state vào Adapter**. Nếu thao tác sort yêu cầu giữ anchor, Fragment có thể áp dụng chính sách giữ ID riêng ở sự kiện UI tương ứng.

### 10.4. Khi có Paging 3

Nếu danh sách rất lớn và nạp theo trang từ Room/network, cân nhắc `PagingDataAdapter`, vốn tích hợp cơ chế diff cho dữ liệu phân trang. Không tự gom toàn bộ hàng trăm nghìn ghi chú vào `ListAdapter` chỉ để sử dụng `DiffUtil`.

Chính sách phục hồi khi paging/load states có khác biệt; áp dụng hướng dẫn Paging 3 tương ứng với version thư viện, không bê nguyên mã xử lý `submitList` của `ListAdapter` vào `PagingDataAdapter`.

---

## 11. getChangePayload: giảm rebind không cần thiết

Với hàng ghi chú, chỉ thay `isPinned` không nhất thiết phải đặt lại cả tiêu đề/trích đoạn. `DiffUtil.ItemCallback.getChangePayload` cho phép mô tả những field hiển thị đã thay đổi.

### 11.1. Mô tả trường thay đổi

~~~kotlin
enum class NoteField {
    TITLE,
    PREVIEW,
    UPDATED,
    PINNED
}
~~~

Bổ sung trong `NOTE_DIFF`:

~~~kotlin
override fun getChangePayload(
    oldItem: NoteRowUi,
    newItem: NoteRowUi
): Any? {
    val fields = buildSet {
        if (oldItem.title != newItem.title) {
            add(NoteField.TITLE)
        }
        if (oldItem.preview != newItem.preview) {
            add(NoteField.PREVIEW)
        }
        if (oldItem.updatedLabel != newItem.updatedLabel) {
            add(NoteField.UPDATED)
        }
        if (oldItem.isPinned != newItem.isPinned) {
            add(NoteField.PINNED)
        }
    }
    return fields.ifEmpty { null }
}
~~~

Kotlin `buildSet` phù hợp dự án sử dụng stdlib hiện đại. Dù `getChangePayload` có thể chạy ngoài main thread khi differ tính diff, nó chỉ nên **so sánh dữ liệu bất biến**; không đụng View/Context và không làm tác vụ phụ.

### 11.2. ViewHolder xử lý payload

Bổ sung trong `NoteHolder`:

~~~kotlin
fun bindPartial(
    note: NoteRowUi,
    fields: Set<NoteField>
) {
    if (NoteField.TITLE in fields) {
        binding.title.text = note.title
    }
    if (NoteField.PREVIEW in fields) {
        binding.preview.text = note.preview
    }
    if (NoteField.UPDATED in fields) {
        binding.updated.text = note.updatedLabel
    }
    if (NoteField.PINNED in fields) {
        binding.pinBadge.isVisible = note.isPinned
    }
}
~~~

Bổ sung overload `onBindViewHolder` vào Adapter:

~~~kotlin
override fun onBindViewHolder(
    holder: NoteHolder,
    position: Int,
    payloads: MutableList<Any>
) {
    val fields = payloads
        .filterIsInstance<Set<*>>()
        .flatMap { it.filterIsInstance<NoteField>() }
        .toSet()

    if (fields.isEmpty() || payloads.any { it !is Set<*> }) {
        holder.bind(getItem(position))
    } else {
        holder.bindPartial(getItem(position), fields)
    }
}
~~~

**Lưu ý quan trọng:**

- Nếu RecyclerView không cung cấp payload, phải **full bind**.
- Payload có thể bị bỏ qua khi ViewHolder không attach hoặc item chưa hiển thị; full bind phải luôn đưa View về trạng thái đúng.
- Không chỉ cập nhật `pinBadge` rồi bỏ qua title mới khi một payload chứa nhiều field thay đổi.
- `getChangePayload` là tối ưu tùy chọn; nếu chưa đo được lợi ích, full bind đơn giản và an toàn hơn.

Trong ứng dụng có edit text trực tiếp nằm trong mỗi ViewHolder, partial bind và recycle phức tạp hơn; phải quản lý TextWatcher/focus/selection cẩn thận để không làm mất dữ liệu đang nhập. Với app sổ tay này, editor là màn hình riêng, danh sách chỉ hiển thị.

---

## 12. Các tình huống dễ làm mất scroll dù đã dùng DiffUtil

### 12.1. Đặt Adapter mới mỗi khi Room phát dữ liệu

Sai:

~~~kotlin
viewModel.notes.collect { notes ->
    recyclerView.adapter = NotesAdapter(::openNote).also {
        it.submitList(notes)
    }
}
~~~

Mỗi emission tạo Adapter mới, mất sự liên tục của differ và state/view holders. Cần tạo **một Adapter theo vòng đời view** rồi chỉ gọi `submitList`.

### 12.2. Đặt LayoutManager mới trong hàm cập nhật list

Sai:

~~~kotlin
fun render(notes: List<NoteRowUi>) {
    recyclerView.layoutManager = LinearLayoutManager(context)
    adapter.submitList(notes)
}
~~~

Điều này có thể reset scroll ngay cả khi diff chỉ đổi một trường. Đặt LayoutManager **một lần** khi view được tạo.

### 12.3. State khôi phục quá sớm

Nếu Adapter chưa nhận dữ liệu nhưng `StateRestorationPolicy.ALLOW`, LayoutManager có thể xử lý state trong lần layout rỗng. Chọn `PREVENT_WHEN_EMPTY` nếu loading chỉ có zero item; dùng `PREVENT` nếu còn hàng placeholder.

### 12.4. Luôn cuộn đến đầu sau submitList

Sai:

~~~kotlin
adapter.submitList(notes)
recyclerView.scrollToPosition(0)
~~~

Dòng thứ hai xóa nỗ lực giữ scroll của RecyclerView. Chỉ cuộn về đầu khi **người dùng chủ động chọn** một thao tác có yêu cầu đó, ví dụ “Lên đầu” hoặc chuyển bộ lọc khiến vị trí cũ không còn ý nghĩa.

### 12.5. ID không ổn định hoặc bị trùng

Nếu các bản ghi khác nhau dùng chung ID `42`, `areItemsTheSame` không phân biệt được, dẫn tới animation và bind sai. ID phải là khóa domain duy nhất và ổn định qua cập nhật. Nếu dữ liệu nhiều loại (note + header), cần thiết kế namespace/kiểu identity phù hợp.

### 12.6. Sắp xếp lại nhưng vẫn giữ index

Ví dụ trước khi chèn: `position=42` là ID 42. Sau chèn, `position=42` là ID 41; `scrollToPositionWithOffset(42, 24)` không giữ đúng ghi chú. Dùng anchor ID và tìm lại index mới nếu đó là hợp đồng UX.

### 12.7. List đang rỗng vì filter, không phải vì loading

`PREVENT_WHEN_EMPTY` chỉ xét số item, không hiểu lý do rỗng. Nếu người dùng lọc danh sách tới kết quả không có item rồi bỏ lọc, việc giữ một saved scroll offset từ context cũ có thể gây kết quả khó đoán. Cần phân biệt **data readiness** với **result empty**, và quyết định filter mới nên về đầu hay giữ anchor cũ.

### 12.8. Điều hướng làm mất toàn bộ danh sách thay vì giữ entry

Nếu từ List chuyển Detail bằng cách replace/drop List rồi tạo List mới khi Back, hệ thống không thể tự khôi phục entry đã bị loại trừ khi bạn lưu state riêng. Dùng Navigation hợp lý và để Fragment View hierarchy quản lý state khi có thể.

### 12.9. Animation và mất focus

Ngay cả khi adapter giữ đúng scroll position, các animation thay đổi chiều cao item có thể tạo chuyển động hoặc chớp nháy, đặc biệt với item `isPinned` chuyển vị trí. Nếu vấn đề xảy ra, kiểm tra `ItemAnimator`, layout change và payload; **không vội tắt mọi animator** khi chưa xác định nguyên nhân.

Với TalkBack hoặc bàn phím, vị trí focus là một loại state **khác** vị trí cuộn. Sau khi reorder, phải kiểm tra cả tiêu điểm trợ năng và hành vi click, không chỉ vị trí đầu viewport.

---

## 13. Kiểm thử DiffUtil, cập nhật và trạng thái cuộn

Một quy trình kiểm thử tốt tách **logic diff**, **logic dữ liệu**, **state restore** và **trải nghiệm viewport trên thiết bị**.

### 13.1. Unit test cho ItemCallback

Vì `NOTE_DIFF` là object có thể gọi trực tiếp, dùng JUnit trên JVM:

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteDiffCallbackTest {

    private fun note(
        id: Long,
        title: String = "Tiêu đề",
        preview: String = "Trích đoạn"
    ) = NoteRowUi(
        id = id,
        title = title,
        preview = preview,
        updatedLabel = "Hôm nay",
        isPinned = false
    )

    @Test
    fun sameIdButChangedContent_isSameItemAndDifferentContent() {
        val old = note(42L, preview = "Bản cũ")
        val updated = old.copy(preview = "Bản mới")

        assertTrue(NotesAdapter.NOTE_DIFF.areItemsTheSame(old, updated))
        assertFalse(
            NotesAdapter.NOTE_DIFF.areContentsTheSame(old, updated)
        )
    }

    @Test
    fun differentId_isDifferentItem() {
        val a = note(42L)
        val b = note(43L)

        assertFalse(NotesAdapter.NOTE_DIFF.areItemsTheSame(a, b))
    }

    @Test
    fun identicalUiData_doesNotNeedContentUpdate() {
        val old = note(42L)
        val sameValue = old.copy()

        assertTrue(
            NotesAdapter.NOTE_DIFF.areContentsTheSame(old, sameValue)
        )
    }
}
~~~

**Test này không đo scroll**; nó bảo vệ định nghĩa identity/content, là điều kiện tiên quyết để RecyclerView có cập nhật đúng.

### 13.2. Unit test payload

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun pinChange_returnsOnlyPinPayload() {
    val old = NoteRowUi(
        id = 42L,
        title = "Ôn Kotlin",
        preview = "Data class",
        updatedLabel = "Hôm nay",
        isPinned = false
    )
    val updated = old.copy(isPinned = true)

    @Suppress("UNCHECKED_CAST")
    val payload = NotesAdapter.NOTE_DIFF.getChangePayload(
        old, updated
    ) as Set<NoteField>

    assertEquals(setOf(NoteField.PINNED), payload)
}
~~~

Đặt test này trong cùng lớp `NoteDiffCallbackTest` hoặc thêm một lớp test khác với imports tương ứng. Test đảm bảo khi chỉ trạng thái ghim đổi, payload không yêu cầu cập nhật title/preview.

### 13.3. Test instrumentation: cập nhật vài hàng không về đầu

Chuẩn bị fixture có ít nhất 100 ghi chú theo ID ổn định và `NotesFragment` dùng Adapter thật. Kịch bản:

1. Khởi động màn hình, chờ Room/adapter hiển thị 100 ghi chú.
2. Cuộn tới ghi chú ID `42L`, kiểm tra nó đang trong viewport.
3. Cập nhật `preview` của `43L` trong Room nhưng **không** thay thứ tự.
4. Chờ Flow phát và `ListAdapter` áp dụng list mới.
5. Đo `findFirstVisibleItemPosition()` hoặc ID của các hàng còn nhìn thấy.
6. **Mong đợi:** không tự về đầu, ID 42 vẫn trong vùng đang đọc.

Ví dụ lệnh Espresso để cuộn tới một vị trí có kiểm soát:

~~~kotlin
import androidx.recyclerview.widget.RecyclerView
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions
import androidx.test.espresso.contrib.RecyclerViewActions
import androidx.test.espresso.matcher.ViewMatchers.withId

onView(withId(R.id.notesRecycler)).perform(
    RecyclerViewActions
        .scrollToPosition<RecyclerView.ViewHolder>(42)
)
~~~

Với fixture giữ thứ tự `id` tăng dần từ 0, position 42 tương ứng ID 42. Nếu fixture không được sắp xếp như vậy, phải tìm position bằng ID, không giả định index 42 bằng ID 42.

**Đừng dùng `Thread.sleep(500)` để chờ diff.** Ưu tiên cơ chế synchronization/idling phù hợp của test, sự kiện adapter list committed hoặc điều kiện viewport cụ thể sau khi update.

### 13.4. Test xoay khi dữ liệu tải chậm

Kịch bản:

1. Nạp 100 ghi chú, cuộn tới ID `42`.
2. Xoay thiết bị hoặc dùng Activity recreation phù hợp với test.
3. Fake repository trì hoãn emission list thật để Adapter ban đầu `itemCount=0`.
4. Xác nhận Adapter đang dùng `PREVENT_WHEN_EMPTY`.
5. Phát list thật, chờ diff/list committed/layout ổn định.
6. **Mong đợi:** hiển thị gần vị trí trước xoay, không về đầu.
7. Làm lại ở hướng ngược; ghi nhận Pixel/ID và hệ thống Android sử dụng.

`ActivityScenario.recreate()` hoặc test orientation không mô phỏng hoàn toàn system-initiated process death. Đây là kiểm thử **configuration change + async restore**, không phải bài thử độ bền dữ liệu Room.

### 13.5. Test chèn item phía trên anchor

1. Cuộn để ID `42` là first visible, offset ≈24 px.
2. Chèn ID `99` vào đầu theo thứ tự hiện hành (fixture do test kiểm soát).
3. Yêu cầu `showSortedNotesPreservingAnchor(...)` với snapshot mới.
4. Chờ list thật sự áp dụng.
5. Xác minh first visible ID vẫn là `42`, offset gần 24 px trong sai số cho phép.
6. Lặp lại với user chủ động kéo trong lúc diff đang chạy: pending anchor phải bị hủy, không giành scroll.

Nếu ID 42 bị xóa, xác minh fallback theo hợp đồng: giữ gần vị trí cũ hoặc chuyển sang hàng kề; không tìm index -1 rồi gọi `scrollToPositionWithOffset(-1, ...)`.

### 13.6. Test click sau khi sắp xếp lại

1. Ban đầu ghi chú 42 nằm dưới ghi chú 41.
2. Chuyển sort theo tên, khiến thứ tự đổi.
3. Nhấn đúng View của ghi chú 42.
4. Assert callback điều hướng nhận `42L`.
5. Không chấp nhận callback nhận ID theo vị trí cũ.

Trường hợp này tìm lỗi click listener giữ tham chiếu item cũ hoặc tính index khi bind, trong khi Adapter đã đổi thứ tự.

### 13.7. Test TalkBack và font scale

- Bật TalkBack, đọc một số hàng ghi chú, sau đó cập nhật `isPinned` của một hàng ở ngoài viewport.
- Xác minh app không tự lấy focus của trình đọc màn hình và nhảy về đầu vô cớ.
- Khi text của hàng đang focus thay đổi, thông tin mới được nhận biết hợp lý, không đọc trùng do animation/payload.
- Tăng font scale 150%–200%, kiểm tra chiều cao hàng, text ellipsis, vùng chạm và scroll.
- Trên split-screen hẹp, kiểm tra list không co bất thường khi XML item wrap content.

---

## 14. Ma trận nghiệm thu theo từng nguyên nhân mất scroll

| Mã | Thao tác | Thành phần kiểm chứng | Kỳ vọng |
|---|---|---|---|
| RV-01 | Cập nhật preview một note | DiffUtil + ListAdapter | Cùng ID, chỉ nội dung đổi; không scroll về 0 |
| RV-02 | Đổi isPinned của note | Payload (nếu dùng) | UI nhãn ghim đúng, không full refresh bắt buộc |
| RV-03 | Thêm note cuối list | Adapter diff | Không giật tới note mới nếu người dùng đang đọc giữa list |
| RV-04 | Chèn note trước viewport | Anchor ID (nếu UX yêu cầu) | Giữ ID và offset khi có thể |
| RV-05 | Xóa note đang là anchor | Chính sách fallback | Không crash, không scroll index âm |
| RV-06 | Xoay khi list load async | StateRestorationPolicy | Scroll được phục hồi khi adapter có dữ liệu |
| RV-07 | Placeholder loading có item | Chính sách PREVENT | Không restore trước khi có dữ liệu thật |
| RV-08 | Room trả danh sách trống thật | Loading/Ready distinction | Hiện empty UI; không treo trạng thái loading |
| RV-09 | Search query đổi và list lọc | ViewModel/UX | Có chính sách rõ: về đầu hoặc giữ ID nếu còn |
| RV-10 | Sắp xếp thay đổi thứ tự | Stable key + anchor | Giữ ghi chú đang đọc nếu đó là yêu cầu |
| RV-11 | Từ Detail quay lại List | Navigation + view state | Phục hồi vị trí khi entry được giữ |
| RV-12 | Hai submitList liên tục | Async differ generation | Không dựa vào callback của request bị bỏ qua |
| RV-13 | Click sau move/remove | bindingAdapterPosition | Mở đúng note ID |
| RV-14 | Offline, WorkManager cập nhật trạng thái | Room Flow | Không tạo lại Adapter/scroll reset |
| RV-15 | Font scale, TalkBack | UX + Accessibility | Không mất focus/khó đọc khi list đổi |

### 14.1. Cách ghi bằng chứng

Một phiếu test có thể ghi:

| Trường | Giá trị ví dụ |
|---|---|
| Android API và bản build | Ghi rõ thiết bị/emulator và version debug |
| Số ghi chú | 100 |
| Hàng đang đọc | ID 42 |
| First visible trước update | ID 42 |
| Offset trước update | +24 px |
| Loại thay đổi | Cập nhật preview ID 43 |
| First visible sau update | [Ghi ID quan sát] |
| Offset sau update | [Ghi pixel đo] |
| Kết quả | PASS/FAIL |
| Log | List size trước/sau, operations DiffUtil nếu có |

Không cần assert offset **chính xác từng pixel** trong mọi lần Activity recreation: font metrics, insets, kích thước cửa sổ và chiều cao hàng có thể thay đổi. Tiêu chí thường là **đúng vùng nội dung** và **không tự nhảy về đầu**. Với test neo ID sau sort trong cùng kích thước view, có thể dùng sai số pixel nhỏ do test xác định.

---

## 15. Bài thực hành: cập nhật danh sách sổ tay mà không mất vị trí

### 15.1. Đề bài

Danh sách hiện tại đang hiển thị theo thứ tự:

~~~text
position 0: ID 40, title "Kotlin"
position 1: ID 41, title "ViewModel"
position 2: ID 42, title "DiffUtil"       ← first visible, offset +24 px
position 3: ID 43, title "Room"
position 4: ID 44, title "WorkManager"
~~~

Bước A: Room cập nhật `preview` của ID 43 từ `"DAO"` thành `"DAO và Flow"`, **không đổi thứ tự**.

Bước B: Ứng dụng chèn ID `99` vào **trước ID 40**, rồi giữ nguyên thứ tự tương đối của các ID còn lại:

~~~text
position 0: ID 99, title "Mới thêm"
position 1: ID 40, title "Kotlin"
position 2: ID 41, title "ViewModel"
position 3: ID 42, title "DiffUtil"
position 4: ID 43, title "Room"
position 5: ID 44, title "WorkManager"
~~~

Bước C: Người học xoay màn hình trong lúc repository chưa phát danh sách từ Room; Adapter mới ban đầu rỗng.

**Yêu cầu:**

1. Viết `areItemsTheSame` và `areContentsTheSame` cho `NoteRowUi`.
2. Dự đoán khác biệt giữa danh sách trước và sau bước A.
3. Sau bước B, nếu lưu **chỉ số 2**, sẽ nhìn ID nào? Nếu giữ **ID 42 + offset 24 px**, cần scroll tới vị trí nào?
4. Chọn `StateRestorationPolicy` phù hợp cho bước C và giải thích tại sao.
5. Nêu hai dòng code không nên có trong collector của Flow vì làm mất scroll.
6. Đặt tên phương thức lấy ID khi click ViewHolder sau khi reorder.
7. Viết ít nhất ba ca kiểm thử bao phủ bước A–C.

### 15.2. Lời giải gợi ý

Hai phép so sánh:

~~~kotlin
override fun areItemsTheSame(
    oldItem: NoteRowUi,
    newItem: NoteRowUi
): Boolean = oldItem.id == newItem.id

override fun areContentsTheSame(
    oldItem: NoteRowUi,
    newItem: NoteRowUi
): Boolean = oldItem == newItem
~~~

Bước A: `areItemsTheSame` của ID 43 vẫn là `true`; `areContentsTheSame` là `false` vì preview mới. DiffUtil có thể dispatch **change** cho item 43, không cần coi nó là note bị xóa và thêm lại.

Bước B: index cũ `2` sau chèn trở thành **ID 41**, không còn là ID 42. Để giữ ghi chú 42, tìm index mới `3` rồi yêu cầu:

~~~kotlin
layoutManager.scrollToPositionWithOffset(
    3,
    24 // px từ mép nội dung, theo giả định layout dọc.
)
~~~

Bước C: khi RecyclerView đang chờ dữ liệu thật từ Flow và Adapter có `itemCount=0`, `PREVENT_WHEN_EMPTY` là lựa chọn gọn. Nó trì hoãn việc phục hồi state cho tới khi có item. Nếu Adapter hiển thị loading placeholder có itemCount>0, nên dùng `PREVENT` cho tới khi dữ liệu thật sẵn sàng, rồi chuyển sang `ALLOW`/`PREVENT_WHEN_EMPTY` ở thời điểm thích hợp.

Những dòng dễ gây mất scroll:

~~~kotlin
recyclerView.layoutManager = LinearLayoutManager(context)
recyclerView.scrollToPosition(0)
~~~

Không lặp hai thao tác đó mỗi lần Room phát list. ID khi click nên được lấy qua `bindingAdapterPosition` ở thời điểm click, kiểm tra `RecyclerView.NO_POSITION` rồi dùng `getItem(position).id`.

Ba test tối thiểu:

- Chỉ sửa preview của ID 43: ID 42 vẫn trong viewport, không reset scroll.
- Chèn ID 99 lên đầu: nếu có anchor ID 42/24px, ID 42 vẫn là hàng đầu nhìn thấy ở offset gần 24 px.
- Xoay khi Adapter trống rồi load data: RecyclerView phục hồi gần vùng ID 42 sau khi list thật đến.

### 15.3. Câu hỏi mở rộng

1. `DiffUtil.ItemCallback` và `RecyclerView.Adapter.StateRestorationPolicy` có làm cùng một việc không?
2. Vì sao `oldItem.id == newItem.id` thích hợp hơn so sánh position?
3. Một lần `submitList(A)` có chắc commit callback chạy nếu ngay sau đó có `submitList(B)` không?
4. Có cần bật `setHasStableIds(true)` để `DiffUtil` hoạt động không?
5. Nếu một ghi chú bị xóa, có nên gọi `scrollToPositionWithOffset(-1, ...)` không?
6. Nếu người dùng tự cuộn trong khi diff chạy, có nên ép về anchor cũ ngay sau đó?
7. Nếu adapter thêm một hàng “Đang tải” vào danh sách, `PREVENT_WHEN_EMPTY` có chờ dữ liệu thật không?
8. Vì sao phải giữ ID và dữ liệu Room ngoài Adapter?
9. Trong ứng dụng đang dùng Compose nhưng có một màn hình RecyclerView cũ, có bắt buộc thay nó bằng LazyColumn mới dùng ViewModel/Room được không?
10. Test chỉ kiểm tra `areItemsTheSame` có chứng minh scroll không bị reset sau xoay chưa?

**Đáp án ngắn:** (1) không; (2) ID ổn định khi đổi thứ tự; (3) không; (4) không; (5) không; (6) không, ưu tiên thao tác người dùng; (7) không, itemCount>0 sẽ cho phép; (8) Adapter là lớp trình bày, không phải nguồn sự thật; (9) không; (10) không, cần test LayoutManager/restore trên thiết bị.

---

## 16. Checklist hoàn thành

- [ ] `NoteRowUi` có ID bền vững và dữ liệu hiển thị bất biến.
- [ ] `areItemsTheSame` so sánh ID, không so sánh vị trí hay title dễ đổi.
- [ ] `areContentsTheSame` phản ánh đúng các thuộc tính UI.
- [ ] Adapter dùng `ListAdapter` và `submitList` với snapshot mới, không mutate `currentList`.
- [ ] ViewHolder click lấy vị trí hợp lệ ở thời điểm click, không dùng position cũ sau reorder.
- [ ] Fragment tạo Adapter và LayoutManager **một lần cho mỗi vòng đời view**.
- [ ] Flow được thu thập bằng `repeatOnLifecycle` trong `viewLifecycleOwner`.
- [ ] Không gọi `notifyDataSetChanged()` và `scrollToPosition(0)` sau mọi emission.
- [ ] RecyclerView có ID phù hợp để khôi phục view hierarchy state.
- [ ] Dùng `PREVENT_WHEN_EMPTY` khi list tải async và bắt đầu rỗng.
- [ ] Nếu dùng placeholder, cân nhắc `PREVENT` đến khi dữ liệu thật sẵn sàng.
- [ ] Phân biệt Loading, Ready(empty), Error; không gộp tất cả thành danh sách rỗng.
- [ ] Chỉ phục hồi anchor ID khi nghiệp vụ thực sự yêu cầu giữ ghi chú đang đọc qua reorder.
- [ ] Anchor lấy cả ID và offset; xử lý anchor bị xóa/lọc và thao tác cuộn tay của người dùng.
- [ ] Không dựa vào `submitList` commit callback của request bị supersede.
- [ ] Payload chỉ là tối ưu; full bind vẫn phải luôn đúng.
- [ ] Đã kiểm tra xoay, Back từ detail, offline, cập nhật giữa list và insert ở đầu.
- [ ] Có test cả DiffUtil identity lẫn viewport scroll/position.
- [ ] Đã kiểm tra font scale, TalkBack và focus sau cập nhật.

**Kết luận:** `DiffUtil` giúp RecyclerView hiểu **danh sách thay đổi ở đâu**, còn `StateRestorationPolicy` và `LinearLayoutManager` giúp xử lý **khi nào và bằng cách nào vị trí cuộn được khôi phục**. Khi dữ liệu thay đổi thứ tự và trải nghiệm yêu cầu giữ đúng ghi chú đang đọc, thêm cơ chế **anchor bằng ID + offset** có chủ đích. Kết hợp ba yếu tố này với snapshot bất biến từ Room/ViewModel giúp màn hình XML cũ cập nhật mượt, giữ ngữ cảnh người học và không bị kéo về đầu danh sách vô cớ.

---

## Tài liệu tham khảo chính thức

- [Android Developers — RecyclerView overview](https://developer.android.com/develop/ui/views/layout/recyclerview)
- [Android Developers — Advanced RecyclerView customization](https://developer.android.com/develop/ui/views/layout/recyclerview-custom)
- [Android Developers — ListAdapter API](https://developer.android.com/reference/androidx/recyclerview/widget/ListAdapter)
- [Android Developers — DiffUtil API](https://developer.android.com/reference/androidx/recyclerview/widget/DiffUtil)
- [Android Developers — DiffUtil.ItemCallback API](https://developer.android.com/reference/androidx/recyclerview/widget/DiffUtil.ItemCallback)
- [Android Developers — RecyclerView.Adapter.StateRestorationPolicy](https://developer.android.com/reference/androidx/recyclerview/widget/RecyclerView.Adapter.StateRestorationPolicy)
- [Android Developers — RecyclerView.Adapter API](https://developer.android.com/reference/androidx/recyclerview/widget/RecyclerView.Adapter)
- [Android Developers — LinearLayoutManager API](https://developer.android.com/reference/androidx/recyclerview/widget/LinearLayoutManager)
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding)
- [Android Developers — Lifecycle-aware Flow collection](https://developer.android.com/topic/libraries/architecture/coroutines#lifecyclescope)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Test UI for Android apps](https://developer.android.com/training/testing/espresso)
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
