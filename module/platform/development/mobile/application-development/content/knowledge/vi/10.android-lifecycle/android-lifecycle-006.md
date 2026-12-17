# Quản lý vòng đời Fragment và vòng đời view khi dùng giao diện truyền thống

## 1. Bối cảnh và mục tiêu

Trong ứng dụng Android dùng **Views/XML**, một màn hình thường được xây dựng bằng `Activity`, một hoặc nhiều **`Fragment`**, các view được tạo từ layout XML và các thành phần như RecyclerView, Toolbar, EditText hoặc Dialog. Đây vẫn là một mô hình quan trọng khi duy trì ứng dụng hiện có hoặc tích hợp SDK gốc chưa được thiết kế riêng cho Jetpack Compose.

Vấn đề cốt lõi: **Fragment và cây view mà Fragment hiển thị có hai vòng đời khác nhau**. Fragment có thể còn tồn tại trong `FragmentManager` hoặc back stack khi view trước đó đã bị hủy. Nếu code tiếp tục giữ `ViewBinding`, RecyclerView, callback hoặc observer của view cũ, ứng dụng có thể bị rò rỉ bộ nhớ, cập nhật vào màn hình không còn hiển thị hoặc crash khi truy cập view.

Ví dụ xuyên suốt là ứng dụng **Ghi chú ngoại tuyến**. Fragment danh sách quan sát các ghi chú từ Room, mở Fragment chi tiết, quay lại danh sách, đồng thời hỗ trợ đồng bộ dữ liệu khi mạng xuất hiện. Màn hình có thể bị xoay, chuyển nền hoặc bị hệ điều hành tái tạo. Chúng ta cần giữ **nghiệp vụ và dữ liệu** ổn định, nhưng chỉ giữ **tham chiếu giao diện** trong thời gian view thực sự tồn tại.

### Sau bài học, bạn có thể

1. Mô tả các callback chính của Fragment và phân biệt chúng với vòng đời của Fragment's view.
2. Chọn đúng `Fragment`, `viewLifecycleOwner` hoặc `ViewModelStoreOwner` làm chủ sở hữu khi quan sát dữ liệu.
3. Dùng ViewBinding, LiveData, Flow và coroutine mà không giữ tham chiếu tới view đã bị hủy.
4. Phân biệt cấu hình thay đổi, back stack, process death và trạng thái cần lưu bền vững.
5. Thiết kế Fragment với repository, ViewModel, Navigation, permission và tác vụ nền theo ranh giới rõ ràng.
6. Kiểm thử các chuyển trạng thái vòng đời thay vì chỉ chạy ứng dụng khi màn hình luôn foreground.

## 2. Hai vòng đời, hai phạm vi trách nhiệm

| Đối tượng | Được quản lý bởi | Nên sở hữu | Không nên sở hữu |
|---|---|---|---|
| **Fragment instance** | `FragmentManager`, cùng các callback vòng đời Fragment. | Tham số đầu vào, các tham chiếu ở mức Fragment không trói chặt vào một cây view, logic điều phối lifecycle. | ViewBinding và reference view cũ sau `onDestroyView()`. |
| **View của Fragment** | Cây view trả về từ `onCreateView()`, `viewLifecycleOwner`, vòng đời view. | RecyclerView, adapter gắn view, listener của view, UI observer, collection gắn với giao diện. | Tác vụ nghiệp vụ cần tiếp tục khi view bị hủy. |
| **ViewModel** | `ViewModelStoreOwner` được chọn (Fragment, Activity hoặc navigation graph). | UI state, xử lý event và gọi use case. | Activity/View/Fragment binding, công việc bền vững không được ghi nhận ở repository. |
| **Repository / local database** | Tầng dữ liệu của ứng dụng. | Ghi chú đã lưu, trạng thái đồng bộ, transaction, nguồn dữ liệu có thẩm quyền. | Chỉnh trực tiếp TextView hoặc phụ thuộc callback màn hình. |
| **Background worker** | Android OS và API điều phối công việc phù hợp. | Đồng bộ được trì hoãn theo điều kiện hệ điều hành. | Giữ `Activity`/`Fragment` để cập nhật UI hoặc hứa chạy đúng phút. |

**Mấu chốt:** việc view biến mất **không nhất thiết làm Fragment biến mất ngay**. Chẳng hạn, khi một Fragment được thay thế và đưa vào back stack, view của nó có thể bị hủy để giải phóng tài nguyên; Fragment vẫn được giữ ở mức thích hợp để khi quay lại có thể tạo view mới.

### 2.1. Luồng vòng đời điển hình

~~~mermaid
flowchart TD
    A[onAttach] --> B[onCreate]
    B --> C[onCreateView - tạo View]
    C --> D[onViewCreated]
    D --> E[onViewStateRestored]
    E --> F[onStart]
    F --> G[onResume]
    G --> H[onPause]
    H --> I[onStop]
    I --> J[onDestroyView - hủy View]
    J --> K{Fragment còn được giữ?}
    K -->|Có, ví dụ back stack| C
    K -->|Không| L[onDestroy]
    L --> M[onDetach]
~~~

Đây là **luồng minh họa khi Fragment có view**, không phải cam kết rằng tất cả callback luôn xảy ra trong mọi trường hợp. Fragment có thể không tạo view, có các nhánh do host/FragmentManager quản lý, và những trạng thái như save/restore hoặc lifecycle max state ảnh hưởng thời điểm chuyển tiếp. Đừng dựa vào một chuỗi log duy nhất như một hợp đồng bất biến.

### 2.2. Ý nghĩa từng callback

| Callback | Việc nên làm | Điều cần tránh |
|---|---|---|
| `onAttach(context)` | Nhận thông tin host hoặc kết nối thuộc Fragment khi cần. | Tự cho rằng view đã tồn tại. |
| `onCreate(savedInstanceState)` | Đọc arguments, khởi tạo trạng thái không phụ thuộc vào cây view. | Truy cập binding/XML view. |
| `onCreateView(inflater, container, state)` | Tạo hoặc inflate root view, nếu Fragment không khai báo layout ở constructor. | Khởi chạy observer vĩnh viễn của view rồi quên hủy. |
| `onViewCreated(view, state)` | Binding view, đặt adapter/listener, đăng ký observer gắn `viewLifecycleOwner`. | Dùng Fragment làm lifecycle owner cho observer cập nhật view. |
| `onViewStateRestored(state)` | Tinh chỉnh sau khi trạng thái của view được hệ thống khôi phục. | Tự khôi phục trùng và ghi đè dữ liệu hệ thống đã phục hồi. |
| `onStart()` | Các phần phụ thuộc UI visible/STARTED có thể hoạt động. | Giả định tất cả tương tác đều có focus. |
| `onResume()` | Xử lý yêu cầu chỉ phù hợp khi Fragment tương tác/RESUMED. | Thực hiện I/O nặng trực tiếp trên main thread. |
| `onPause()` / `onStop()` | Giảm hoạt động gắn với visibility/interaction khi thích hợp. | Chỉ chờ những callback này mới lưu dữ liệu quan trọng. |
| **`onDestroyView()`** | Gỡ adapter/listener và **xóa reference tới view/binding**. | Hủy luôn dữ liệu chung chỉ vì màn hình bị hủy. |
| `onDestroy()` | Cleanup thuộc instance Fragment khi nó thực sự bị hủy. | Dùng làm thời điểm duy nhất để clear binding. |
| `onDetach()` | Kết thúc liên kết host. | Trông chờ có thể dùng Context/View sau khi detach. |

Một Fragment khai báo `Fragment(R.layout.fragment_notes)` có thể không cần override `onCreateView()`: thư viện Fragment inflate layout ở cơ chế phù hợp và bạn nhận root view trong `onViewCreated()`. Cách làm này thường làm mã UI đơn giản hơn khi không cần logic inflate tùy biến.

## 3. Vòng đời của view bắt đầu và kết thúc ở đâu?

Khi `onCreateView()` trả về một `View` không null, Fragment tạo một `viewLifecycleOwner` gắn với view đó. Trong quá trình tương ứng, lifecycle của owner tiến qua các trạng thái như **CREATED, STARTED, RESUMED**, sau đó dừng và **DESTROYED** khi view bị hủy.

Các điểm cần nhớ:

- **`viewLifecycleOwner` chỉ hợp lệ khi Fragment có view**. Truy cập quá sớm, khi không có view hoặc sau khi view đã bị hủy có thể ném `IllegalStateException`.
- `onViewCreated()` là điểm phù hợp để làm việc với root view, đăng ký observer và lấy `viewLifecycleOwner`.
- **`viewLifecycleOwner.lifecycle`** là lifecycle của **một thế hệ view cụ thể**, không phải lifecycle của Fragment instance.
- Khi view mới được tạo sau `onDestroyView()`, đó là **một lifecycle owner mới**. Các observer/collection của view cũ không được dùng để tiếp tục cập nhật view mới.
- `viewLifecycleOwnerLiveData` có thể dùng trong những trường hợp cần nhận biết thời điểm owner xuất hiện và biến mất; không nên dùng nó để hợp thức hóa việc giữ view cũ lâu dài.

So sánh trực quan:

~~~mermaid
sequenceDiagram
    participant FM as FragmentManager
    participant F as Fragment instance
    participant V1 as View #1
    participant V2 as View #2
    FM->>F: onCreate
    FM->>F: onCreateView / onViewCreated
    F->>V1: Tạo và quan sát dữ liệu
    FM->>F: Đẩy vào back stack
    F->>V1: onDestroyView / hủy UI owner
    Note over F,V1: Fragment có thể còn tồn tại, View #1 không còn
    FM->>F: Người dùng quay lại
    F->>V2: onCreateView / onViewCreated lần mới
    Note over F,V2: View #2 có owner, binding, observer mới
~~~

**Không đồng nhất back stack với việc cache toàn bộ View.** FragmentManager có thể giữ trạng thái của Fragment/back stack nhưng view phải được tái tạo; công việc khôi phục đúng nằm ở state có thể lưu và nguồn dữ liệu, không ở reference view cũ.

## 4. ViewBinding: tạo theo view, giải phóng khi view bị hủy

**ViewBinding** tạo class binding có kiểu từ layout XML khi tính năng được bật trong Android Gradle Plugin. Đây là cách an toàn kiểu để truy cập các view theo ID trong layout, nhưng **nó không tự dọn reference khỏi Fragment**.

Ví dụ layout `fragment_note_list.xml` giả định có RecyclerView `notesRecyclerView` và ProgressBar `progress`. Class `FragmentNoteListBinding` được tạo từ layout tương ứng.

~~~kotlin
class NoteListFragment : Fragment(R.layout.fragment_note_list) {

    private var _binding: FragmentNoteListBinding? = null
    private val binding: FragmentNoteListBinding
        get() = checkNotNull(_binding) {
            "Binding chỉ hợp lệ giữa onViewCreated và onDestroyView"
        }

    private val viewModel: NoteListViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNoteListBinding.bind(view)

        val notesAdapter = NoteListAdapter(
            onNoteSelected = { id -> viewModel.selectNote(id) }
        )
        binding.notesRecyclerView.adapter = notesAdapter

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch {
                    viewModel.notes.collectLatest { notes ->
                        notesAdapter.submitList(notes)
                    }
                }
                launch {
                    viewModel.isLoading.collect { loading ->
                        binding.progress.isVisible = loading
                    }
                }
            }
        }
    }

    override fun onDestroyView() {
        binding.notesRecyclerView.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

Ví dụ cần import từ `androidx.fragment.app.Fragment`, `fragment-ktx`, `lifecycle-runtime-ktx`, `Lifecycle`, `ViewBinding`, coroutine và `isVisible`; `NoteListAdapter`/`NoteListViewModel` là các lớp do dự án định nghĩa. Mã trên nhằm trình bày **vòng đời binding**, không phải file độc lập có thể biên dịch nếu chưa có layout, dependency, import và cách cấp ViewModel.

**Tại sao đặt `_binding = null` trong `onDestroyView()`?** Vì reference còn trong instance Fragment có thể giữ toàn bộ cây view của Activity cũ, listener, image và Context. Thời điểm `onDestroy()` có thể đến muộn hơn hoặc chưa đến do back stack, nên đợi đến đó là sai phạm vi.

### 4.1. Có cần ngắt RecyclerView adapter?

`binding.notesRecyclerView.adapter = null` cho biết view không còn giữ adapter; hữu ích khi adapter hoặc observer/listener trong RecyclerView có thể giữ reference quá thời hạn. Tùy kiến trúc, adapter có thể có vòng đời riêng; điều cốt lõi là **dọn mọi liên kết view-specific** khi view bị hủy, không phá hủy dữ liệu và state nghiệp vụ đang dùng ở nơi khác.

Nếu tạo listener cho `TextWatcher`, map SDK, camera preview, animation hoặc custom view, hãy xem listener có cần `remove...` hoặc `dispose` trong `onDestroyView()` không. Không phải tất cả API sẽ tự dọn khi reference binding bị đặt null.

### 4.2. Lỗi phổ biến với `lateinit var binding`

Ví dụ rủi ro:

~~~kotlin
private lateinit var binding: FragmentNoteListBinding

override fun onDestroyView() {
    super.onDestroyView()
    // binding vẫn trỏ đến cây View cũ nếu không có cơ chế xóa tham chiếu.
}
~~~

Với `lateinit` không nullable, rất dễ giữ reference quá vòng đời nếu không có cơ chế dọn riêng. Mẫu `_binding: Binding?` và truy cập có kiểm tra giúp **phát hiện sử dụng sai lifecycle** rõ hơn, dù chỉ là một quy ước và vẫn đòi hỏi lập trình viên dọn tài nguyên đúng.

### 4.3. Không truy cập binding trong callback đến muộn

Một callback mạng không gắn lifecycle có thể trả về sau `onDestroyView()`. Đừng viết callback giữ `binding` hoặc `requireView()` rồi cập nhật trực tiếp bất kể view còn hay không. Để dữ liệu về ViewModel/repository, sau đó view mới **quan sát lại state** khi nó ở trạng thái thích hợp.

## 5. LiveData và Flow: chọn đúng lifecycle owner

### 5.1. LiveData dùng `viewLifecycleOwner`

~~~kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteListBinding.bind(view)

    viewModel.notesLiveData.observe(viewLifecycleOwner) { notes ->
        binding.notesRecyclerView.isVisible = notes.isNotEmpty()
    }
}
~~~

`observe(viewLifecycleOwner)` tự gỡ observer khi lifecycle của view đến `DESTROYED`. Nếu thay bằng `observe(this)` với chính Fragment làm owner, observer có thể tồn tại trong khoảng Fragment còn ở back stack **dù view cũ đã bị hủy**, dẫn đến truy cập binding sai thời điểm hoặc giữ tham chiếu view cũ.

LiveData dùng để thể hiện **trạng thái** là phù hợp khi View tái tạo và cần nhận giá trị mới nhất. Với sự kiện một lần (điều hướng, snackbar), không nên tự động coi một LiveData lưu “đã điều hướng” là event mới mỗi khi view quay lại; thiết kế event/consumption và trách nhiệm điều hướng rõ ràng.

### 5.2. Flow / StateFlow cần collection theo lifecycle

Flow không tự ngừng thu thập chỉ vì view không còn hiển thị. `viewLifecycleOwner.lifecycleScope.launch` kết hợp `repeatOnLifecycle` là mẫu phù hợp cho luồng UI:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        launch {
            viewModel.uiState.collect { state ->
                render(state)
            }
        }
        launch {
            viewModel.events.collect { event ->
                handleUiEvent(event)
            }
        }
    }
}
~~~

Khi lifecycle của view **đạt STARTED**, block được chạy và các collector bên trong hoạt động; khi nó rơi xuống dưới STARTED, các child coroutine trong block bị hủy. Nếu lifecycle trở lại STARTED, block có thể được chạy lại. Khi view bị hủy, scope thuộc `viewLifecycleOwner` được hủy, tránh giữ view cũ.

**Lưu ý về sự kiện:** một `SharedFlow` không replay có thể mất event khi UI ở STOPPED; còn stream replay có thể phát lại event không mong muốn. Chọn chiến lược dựa trên yêu cầu: trạng thái lâu dài nên nằm trong `StateFlow`/repository, còn thông báo/điều hướng cần định nghĩa cách tiêu thụ, tồn tại và khôi phục riêng. Không mặc định mọi event đều phải tồn tại qua process death.

### 5.3. Vì sao không gọi `collect` trong `fragment.lifecycleScope`?

Ví dụ dễ sai:

~~~kotlin
lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        binding.progress.isVisible = state.loading
    }
}
~~~

Trong một Fragment có view, `lifecycleScope` trên Fragment gắn với **Fragment lifecycle**, không phải **view lifecycle**. Nếu Fragment nằm trong back stack và view đã bị hủy, coroutine thuộc Fragment có thể còn tồn tại khi điều kiện vòng đời cho phép, hoặc callback ngoài scope vẫn đến. Quan trọng nhất: đoạn code trên **không ràng buộc việc cập nhật UI vào vòng đời view**. Sử dụng `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle`, hoặc một API quan sát tương đương có owner đúng.

### 5.4. STARTED hay RESUMED?

- **STARTED:** phù hợp phần lớn luồng trạng thái hiển thị, vì View có thể quan sát dữ liệu khi nó đã visible.
- **RESUMED:** cân nhắc với hoạt động chỉ nên chạy khi Fragment đang tương tác, như một số tương tác camera/permission hoặc thao tác không phù hợp lúc tạm mất focus.
- **CREATED:** không nên tự chọn làm ngưỡng mặc định cho thu thập UI; `repeatOnLifecycle` không dùng `INITIALIZED` làm trạng thái tối thiểu.

Chọn state dựa trên API/UX cụ thể, không chọn `RESUMED` cho mọi observer nếu điều đó gây trễ cập nhật không cần thiết. Nếu dùng camera preview hoặc animation, hãy gắn việc start/stop thật sự với lifecycle thích hợp của tài nguyên đó.

## 6. ViewModel: giữ UI state nhưng không giữ View

### 6.1. Phạm vi ViewModel phụ thuộc owner

| Cách lấy | Phạm vi | Dùng khi nào? |
|---|---|---|
| `by viewModels()` trong Fragment | ViewModelStore của chính Fragment. | State của một màn hình/Fragment. |
| `by activityViewModels()` | ViewModelStore của Activity. | Chia state giữa các Fragment trong cùng Activity khi thực sự cần. |
| `by navGraphViewModels(R.id.graph)` hoặc cơ chế Navigation tương ứng | ViewModelStore của navigation back-stack entry. | Chia state trong một luồng điều hướng, kết thúc khi graph entry bị pop. |
| ViewModel do factory/DI cấp | Theo owner được cấu hình. | Quản lý phụ thuộc của ViewModel, không làm thay đổi vòng đời owner. |

Các helper thuộc thư viện Fragment/Navigation tương ứng và cần cấu hình đúng. Việc scope Activity **không có nghĩa mọi Fragment nên cùng dùng một ViewModel toàn cục**. Dữ liệu toàn ứng dụng nên được đặt ở repository; UI state chỉ chia sẻ khi thật sự cùng một luồng sử dụng.

### 6.2. Thay đổi cấu hình không giống process death

ViewModel thường **sống qua thay đổi cấu hình** như xoay màn hình khi owner còn hợp lệ, nhưng **không sống qua việc tiến trình bị hệ thống kết thúc**. Điều đó dẫn tới ba loại dữ liệu:

- **View tạm thời:** focus, mở/đóng popover, trạng thái animation — thường do view/UI giữ.
- **State UI có thể khôi phục:** ID ghi chú đang chọn, filter, thông số nhỏ — dùng `SavedStateHandle` hoặc saved instance state khi phù hợp.
- **Dữ liệu cần bền vững:** ghi chú đã lưu, ảnh, hàng đợi sync — dùng Room/file/repository và test migration.

Một ViewModel có thể chứa `StateFlow<NoteUiState>` và gọi use case. Khi tiến trình bị tái tạo, ViewModel mới lấy ID từ state đã lưu và truy vấn lại repository. **Không tuần tự hóa toàn bộ database, Bitmap lớn hay mật khẩu vào Bundle**.

### 6.3. Mã mẫu ở ranh giới nghiệp vụ

~~~kotlin
data class Note(val id: String, val content: String)

interface NoteRepository {
    fun observeNotes(): Flow<List<Note>>
    suspend fun saveLocally(note: Note)
}

class NoteListViewModel(
    private val repository: NoteRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    val notes: StateFlow<List<Note>> =
        repository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )

    val isLoading = MutableStateFlow(false)

    fun selectNote(id: String) {
        savedStateHandle["selectedNoteId"] = id
    }
}
~~~

`NoteRepository` chỉ mô tả hợp đồng, chưa phụ thuộc vào Room. Khi triển khai thật, cần thêm xử lý lỗi, trạng thái loading đúng và cách cấp ViewModel (factory hoặc DI). `initialValue = emptyList()` không có nghĩa dữ liệu đã tải xong; màn hình cần phân biệt **loading**, **kết quả rỗng** và **lỗi** theo yêu cầu sản phẩm.

`SavedStateHandle` phù hợp cho ID nhỏ; khi restore, không tin rằng ID vẫn tồn tại trong database. Luôn xử lý trường hợp ghi chú đã bị xóa, tài khoản thay đổi hoặc quyền truy cập không còn hợp lệ.

## 7. FragmentManager, Navigation và back stack

### 7.1. Thay Fragment không đồng nghĩa hủy instance

Một giao diện truyền thống có thể chuyển từ danh sách sang chi tiết bằng Navigation Component hoặc FragmentTransaction. Khi có back stack, Fragment danh sách có thể mất view nhưng vẫn được giữ ở trạng thái do `FragmentManager` quản lý. Khi người dùng bấm Back, cây view có thể được inflate lại và `onViewCreated()` chạy thêm lần nữa.

Ví dụ thao tác điều hướng bằng FragmentManager (minh họa):

~~~kotlin
parentFragmentManager.commit {
    replace<NoteDetailFragment>(
        R.id.fragmentContainer,
        args = bundleOf("noteId" to selectedId)
    )
    setReorderingAllowed(true)
    addToBackStack("note-detail")
}
~~~

Các API `commit`, `replace` và `bundleOf` thuộc các thư viện AndroidX/Fragment-KTX phù hợp. Trong ứng dụng sử dụng Navigation Component, ưu tiên điều hướng thông qua `NavController` và graph do dự án định nghĩa thay vì vừa dùng NavController vừa tự ý sửa FragmentManager của cùng container.

**Không chuyển trực tiếp cả entity lớn, object DAO hoặc bitmap qua arguments**. Đối với màn hình chi tiết, truyền một `noteId` nhỏ, ổn định rồi lấy nội dung từ repository. Điều này có lợi khi Fragment được tạo lại hoặc tiến trình bị kết thúc.

### 7.2. Tránh mất giao dịch Fragment sau khi state đã lưu

Khi `FragmentManager` đã lưu trạng thái để hệ thống có thể khôi phục, việc cố tạo giao dịch thay đổi back stack không đúng thời điểm có thể gây `IllegalStateException`. `commitAllowingStateLoss()` chỉ nên dùng khi **chấp nhận rõ ràng việc giao dịch có thể không tồn tại sau khôi phục**, không phải cách chữa mặc định mọi crash liên quan vòng đời.

Nếu callback từ server đến khi Fragment không còn STARTED/RESUMED, nên cập nhật **trạng thái nghiệp vụ** ở ViewModel/repository rồi để UI điều hướng trong điều kiện vòng đời phù hợp. Đừng để tầng data tự gọi `FragmentManager.commit()` từ callback bất kỳ.

### 7.3. Khi có Fragment con

Một Fragment làm host cho các Fragment con (ví dụ tab hoặc màn hình chi tiết lồng nhau) thường dùng `childFragmentManager` cho cây con, không mặc định đưa tất cả vào `parentFragmentManager`. Vòng đời của Fragment con bị giới hạn bởi Fragment cha; khi view của cha bị hủy, cần xem quan hệ UI con và listener tương ứng. Thực hành tốt là để Navigation/FragmentManager quản lý chính thức và tránh giữ trực tiếp view của Fragment con trong singleton hoặc ViewModel.

### 7.4. Giao tiếp giữa Fragment

Có thể dùng **shared ViewModel có scope hợp lý**, **Fragment Result API** hoặc Navigation saved-state handle theo yêu cầu. Tránh một Fragment giữ tham chiếu cứng đến view/instance của Fragment khác rồi gọi `setText()` trực tiếp.

Ví dụ đăng ký nhận kết quả **gắn với view**:

~~~kotlin
parentFragmentManager.setFragmentResultListener(
    "note-picker-result",
    viewLifecycleOwner
) { _, result ->
    val selectedId = result.getString("selectedNoteId") ?: return@setFragmentResultListener
    viewModel.selectNote(selectedId)
}
~~~

Đặt đăng ký này trong `onViewCreated()`, vì lúc đó `viewLifecycleOwner` hợp lệ. Fragment Result API giúp chuyển kết quả nhỏ theo hợp đồng; dữ liệu lớn và nguồn nghiệp vụ vẫn thuộc repository. Cần đặt tên key thống nhất và xác định trường hợp Fragment đã được thay thế khi kết quả đến.

## 8. Activity Result API và quyền truy cập theo vòng đời

### 8.1. Đăng ký launcher sớm, sử dụng khi có view

AndroidX Activity Result API giúp đưa kết quả từ hệ thống về Fragment theo cơ chế đăng ký lifecycle-aware. **Đăng ký launcher vô điều kiện ở thời điểm khởi tạo Fragment, trước khi Fragment đến trạng thái CREATED**, thường bằng property initializer; không tạo launcher lần đầu chỉ sau một sự kiện click ở lúc Fragment đã RESUMED.

Ví dụ chọn ảnh có sẵn bằng hợp đồng lấy nội dung:

~~~kotlin
class NoteEditorFragment : Fragment(R.layout.fragment_note_editor) {

    private val pickImage = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            // Giao cho một adapter phù hợp xử lý URI/ảnh.
            // Không giữ reference tới ImageView hoặc binding cũ.
            attachmentCoordinator.handleSelectedUri(uri)
        }
    }

    private var _binding: FragmentNoteEditorBinding? = null
    private val binding get() = checkNotNull(_binding)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentNoteEditorBinding.bind(view)
        binding.attachImageButton.setOnClickListener {
            pickImage.launch("image/*")
        }
    }

    override fun onDestroyView() {
        binding.attachImageButton.setOnClickListener(null)
        _binding = null
        super.onDestroyView()
    }
}
~~~

`attachmentCoordinator` là adapter/đối tượng do ứng dụng cấp; đoạn ví dụ lược bỏ phần khai báo và DI. **Không đưa URI tạm vào database và giả định có thể đọc vĩnh viễn**: nếu cần dùng ảnh sau khi app/thiết bị khởi động lại, có thể phải sao chép nội dung vào tệp do ứng dụng quản lý hoặc dùng cơ chế cấp quyền URI lâu dài được contract/API hỗ trợ. Với Photo Picker, hành vi cấp quyền có thể khác `GetContent` và cần đối chiếu theo API đã chọn.

### 8.2. Quyền được hỏi khi tính năng thật sự cần

Nếu tính năng cần camera, vị trí hoặc Bluetooth, hãy kiểm tra trạng thái quyền, trình bày lý do phù hợp và xử lý **được cấp, bị từ chối, bị thu hồi**. Không xin mọi quyền ngay trong `onCreate()` chỉ vì ứng dụng có SDK. Khi có thể dùng Photo Picker để chọn ảnh, tránh xin quyền toàn thư viện ảnh nếu không cần.

Một kết quả cấp quyền có thể đến sau một thay đổi vòng đời. Callback nên cập nhật trạng thái có kiểm soát và kiểm tra UI hiện tại, không dựa vào reference cũ bị giữ bởi closure. Đồng thời, tránh truy cập `requireContext()` hoặc `requireView()` trong callback khi Fragment có thể đã detach hoặc không có view.

## 9. Coroutine, callback và listener phải gắn đúng chủ sở hữu

### 9.1. Chọn scope theo **mục đích**, không theo sự tiện tay

| Công việc | Scope/chủ sở hữu thường phù hợp | Vì sao |
|---|---|---|
| Thu thập trạng thái để hiển thị TextView, RecyclerView. | `viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle`. | Không cập nhật view cũ sau `onDestroyView()`. |
| Xử lý tương tác màn hình, lấy dữ liệu cho UI. | `viewModelScope` khi phù hợp. | Công việc thuộc ViewModel, không cần giữ View. |
| Lưu một ghi chú vào repository. | Use case/repository với transaction phù hợp; UI có thể khởi động qua ViewModel. | Tránh mất dữ liệu do thao tác lưu chưa được hoàn tất; xác định rõ trạng thái lưu. |
| Đồng bộ dữ liệu cần tiếp tục sau khi đóng màn hình. | Repository + scheduler/WorkManager theo điều kiện OS. | Không phụ thuộc tuổi thọ Fragment/ViewModel. |
| Camera preview, animation hoặc listener chỉ phục vụ View. | Owner của view/tài nguyên và cleanup trong `onDestroyView()` hoặc trạng thái lifecycle phù hợp. | Không giữ Activity, renderer hoặc camera sau khi View mất. |

**Lưu ý:** `viewModelScope` chỉ sống theo ViewModel; khi owner bị loại bỏ vĩnh viễn, công việc trong scope có thể bị hủy. Vì thế không dùng riêng `viewModelScope.launch` để bảo đảm một đợt upload sẽ tiếp tục sau khi người dùng đóng màn hình và hệ điều hành loại bỏ tiến trình.

### 9.2. Ví dụ lỗi: callback giữ binding

~~~kotlin
// Không nên: callback API không gắn lifecycle của view.
networkClient.loadNotes { result ->
    binding.notesRecyclerView.isVisible = result.isSuccess
}
~~~

Nếu người dùng rời Fragment trước khi callback về, `binding` có thể không còn hợp lệ. Giải pháp là chuyển dữ liệu vào **ViewModel/repository**, công bố state bất đồng bộ và để giao diện quan sát bằng `viewLifecycleOwner`. Nếu SDK dùng callback và không hỗ trợ coroutine trực tiếp, viết adapter với cơ chế **hủy đăng ký**/cancellation hoặc kiểm soát callback, không chỉ thêm `if (isAdded)` ở nơi cập nhật UI.

`isAdded` cho biết Fragment đang gắn với Activity, **không bảo đảm cây view còn sống**. Fragment có thể đang attached nhưng view đã bị hủy; vì vậy điều kiện đó không thay thế owner của view.

### 9.3. Race condition khi tìm kiếm và tải dữ liệu

Người dùng nhập `an` rồi tiếp tục `anh`. Request cho `an` xuất phát trước nhưng trở về sau `anh`. Nếu cập nhật UI theo kết quả về cuối cùng, màn hình hiển thị dữ liệu không khớp từ khóa hiện tại.

Có thể xử lý bằng `debounce` + `distinctUntilChanged` + `flatMapLatest` trong luồng tìm kiếm, hoặc gắn `requestId`/phiên bản truy vấn và chỉ chấp nhận kết quả còn hợp lệ. Việc dùng `StateFlow` không tự giải quyết race condition; cần chính sách cập nhật rõ ràng và bài test cố ý đảo thứ tự response.

### 9.4. Các nguồn rò rỉ ngoài ViewBinding

- `TextWatcher` hoặc listener do Fragment đăng ký trên view nhưng không gỡ đúng lúc.
- RecyclerView Adapter/ViewHolder giữ callback tham chiếu Fragment hoặc Activity cũ.
- RxJava subscription, coroutine/Flow, broadcast receiver hoặc SDK listener tồn tại sau `onDestroyView()`.
- Image-loading callback hoặc animation cập nhật view cũ sau khi thay màn hình.
- Dialog/PopupWindow được giữ ngoài vòng đời UI phù hợp.
- Static/singleton giữ Context của Activity hoặc tham chiếu Fragment.

Một số thư viện đã có cơ chế lifecycle-aware và tự hủy; vẫn cần **đọc hợp đồng cụ thể của SDK**. Dọn resource chỉ khi đúng phạm vi; đừng hủy repository dùng chung chỉ vì một view tạm thời bị hủy.

## 10. Lưu và khôi phục trạng thái khi view, Fragment hoặc tiến trình thay đổi

### 10.1. Ba kịch bản không thể đánh đồng

| Kịch bản | Điều có thể xảy ra | Nguồn trạng thái cần dựa vào |
|---|---|---|
| **Đổi cấu hình** như xoay thiết bị. | Activity/Fragment View bị tạo lại, ViewModel theo owner phù hợp thường được giữ. | ViewModel + saved state nhỏ + repository. |
| **Đi vào back stack rồi quay lại.** | Fragment có thể còn tồn tại nhưng view cũ bị hủy; view mới được tạo. | `onViewCreated()` dựng lại UI, observer mới; state từ ViewModel/repository. |
| **Tiến trình bị hệ điều hành kết thúc và sau đó app được mở lại.** | Instance Fragment/ViewModel cũ không còn; hệ thống có thể cung cấp saved state trong những trường hợp được hỗ trợ. | Dữ liệu bền vững, arguments/ID nhỏ, SavedStateHandle/Bundle khi áp dụng. |

**`onSaveInstanceState()` không phải một cơ chế lưu trữ bền vững cho nghiệp vụ.** Callback này không nên là thời điểm duy nhất để ghi ghi chú quan trọng: trường hợp app crash, bị force-stop hoặc kết thúc bất ngờ có thể không cho ứng dụng cơ hội lưu theo cách mong đợi.

### 10.2. Chọn đúng nơi lưu

- `arguments`: đầu vào nhỏ và có thể tuần tự hóa cho Fragment, ví dụ `noteId`. Không dùng để mang DAO, Bitmap lớn, Context hoặc token.
- `SavedStateHandle` hoặc saved instance state: trạng thái UI nhỏ cần khôi phục, ví dụ ID đang chọn, filter, vị trí cuộn khi phù hợp.
- `ViewModel`: state presentation và điều phối use case trong phạm vi owner.
- `Room`/file: nội dung ghi chú, ảnh và hàng đợi đồng bộ cần tồn tại sau khi tiến trình kết thúc; cần migration khi schema thay đổi.
- Kho bảo mật phù hợp: token phiên người dùng nếu cần, với giới hạn quyền và khả năng thu hồi; không lưu credential backend chung trong client.

Android có thể tự khôi phục một số trạng thái View theo ID khi cơ chế lưu view state được sử dụng. Nếu code tùy biến tự gán lại giá trị trong `onViewCreated()` mà không kiểm tra trình tự khôi phục, nó có thể **ghi đè trạng thái hệ thống vừa khôi phục**. Khi cần thao tác sau khôi phục view state, dùng `onViewStateRestored()` hoặc state holder có hợp đồng rõ ràng.

### 10.3. “Đã lưu trên máy” khác “đã đồng bộ server”

Một mẫu trạng thái phù hợp cho ứng dụng offline-first:

| Trạng thái | Ý nghĩa | UI nên hiển thị |
|---|---|---|
| `EDITING` | Người dùng đang sửa nhưng chưa xác nhận lưu. | Bản nháp và nút Lưu hoặc cơ chế autosave. |
| `SAVING_LOCAL` | Đang ghi transaction cục bộ. | Thông báo tiến trình, tránh báo thành công quá sớm. |
| `PENDING_SYNC` | Đã lưu trên thiết bị, chưa được server xác nhận. | “Đã lưu trên thiết bị, chờ đồng bộ”. |
| `SYNCING` | Đang gửi thay đổi theo điều kiện mạng. | Trạng thái đang đồng bộ không khóa UI vô lý. |
| `SYNCED` | Server đã chấp nhận phiên bản cụ thể. | “Đã đồng bộ”. |
| `ERROR` hoặc `AUTH_REQUIRED` | Có lỗi xử lý hoặc phiên đăng nhập không hợp lệ. | Lỗi có thể hiểu, nút thử lại/đăng nhập khi cần. |

**Không để callback của request cũ xóa cờ pending của revision mới.** Tầng data cần dùng transaction và version/idempotency để phân biệt phiên bản đã gửi; điều này quan trọng dù UI dùng Fragment, Compose hay một framework đa nền tảng.

## 11. Tình huống end-to-end: Ghi chú ngoại tuyến với Fragment truyền thống

Giả sử ứng dụng có `NoteListFragment` và `NoteEditorFragment` trong một Activity. Màn hình danh sách dùng RecyclerView; người dùng có thể vào editor, nhập nội dung, lưu khi offline và quay lại danh sách.

~~~mermaid
flowchart TD
    A[NoteListFragment View] -->|Lệnh chọn ghi chú| B[Navigation / EditorFragment]
    A -->|Observe viewLifecycleOwner| VM[ViewModel + StateFlow]
    B -->|Lưu| UC[SaveNote use case]
    UC --> Repo[NoteRepository]
    Repo --> DB[Room: Note + pendingSync]
    DB -->|Flow| VM
    Repo --> Scheduler[SyncScheduler]
    Scheduler --> Worker[WorkManager khi mạng cho phép]
    Worker -->|Dùng repository / API| Repo
~~~

### 11.1. Các bước và kỳ vọng vòng đời

1. **Mở danh sách:** `NoteListFragment.onViewCreated()` tạo binding/adapter và bắt đầu quan sát `notes` bằng owner của view.
2. **Chuyển tới editor:** Fragment danh sách đi vào back stack; view có thể bị hủy. `onDestroyView()` bỏ adapter và binding; repository vẫn có dữ liệu.
3. **Lưu ngoại tuyến:** editor gọi use case, transaction ghi nội dung và `pendingSync` vào Room. UI chỉ báo đã lưu cục bộ sau khi thao tác lưu thành công.
4. **Bấm Back:** editor được loại khỏi luồng, Fragment danh sách có thể tạo view mới; observer mới nhận dữ liệu Room. Không tái sử dụng RecyclerView cũ.
5. **Xoay máy:** Activity/Fragment View có thể được tạo lại; ViewModel và saved state giúp khôi phục UI, còn Room bảo đảm ghi chú đã lưu.
6. **Đưa app xuống nền:** việc đồng bộ được lên lịch bằng cơ chế công việc nền phù hợp, không phụ thuộc binding hay Activity sống.
7. **Mạng trở lại:** worker chỉ cập nhật phiên bản thực sự được server xác nhận; UI quan sát state khi active trở lại.
8. **Tiến trình bị kết thúc:** khi app mở lại, ghi chú và pending sync vẫn được khôi phục từ database theo chính sách; Fragment/ViewModel mới không cần tìm lại instance cũ.

### 11.2. Test case có khả năng bắt lỗi thật

| Thao tác | Kết quả đúng | Dấu hiệu lỗi |
|---|---|---|
| Danh sách → chi tiết → quay lại liên tục. | Danh sách xuất hiện, không crash, không nhân observer. | `IllegalStateException` do binding null, RecyclerView cũ bị giữ. |
| Mở editor, lưu rồi xoay máy. | Draft/ghi chú và trạng thái đã lưu đúng. | Mất dữ liệu do chỉ giữ trong View. |
| Đang tải danh sách thì chuyển màn hình. | Callback không cập nhật view đã hủy. | Crash `requireView()` hoặc listener trỏ view cũ. |
| UI dừng rồi hoạt động lại. | Flow được thu thập lại đúng owner; state nhất quán. | Collector trùng lặp làm animation/snackbar chạy nhiều lần. |
| Lưu offline và đóng màn hình. | Room giữ pending; lịch đồng bộ không lệ thuộc ViewModel. | Công việc mất khi Fragment bị pop. |
| Mạng trả response cũ sau chỉnh sửa mới. | Bản revision mới vẫn pending. | Callback xóa pending và báo sync sai. |
| Khôi phục từ tiến trình mới. | Dữ liệu nghiệp vụ có thể đọc từ disk; state nhỏ được khôi phục khi hỗ trợ. | Phụ thuộc singleton trong RAM hoặc Bundle quá lớn. |

## 12. Kiểm thử Fragment lifecycle

### 12.1. Unit test không cần Fragment khi chỉ kiểm tra nghiệp vụ

Các quy tắc như kiểm tra nội dung rỗng, lựa chọn bản ghi đang chờ đồng bộ hoặc xử lý revision có thể kiểm thử **use case/repository** bằng fake. Không cần khởi động emulator để xác minh một phép validation thuần.

ViewModel test có thể dùng `kotlinx-coroutines-test`, fake repository và Flow kiểm soát thứ tự; cần kiểm tra loading, error, kết quả đến muộn và khả năng khôi phục state cần thiết. **Unit test không chứng minh binding đã được dọn**; đó là trách nhiệm của kiểm thử Fragment/UI hoặc kiểm tra vòng đời cụ thể.

### 12.2. FragmentScenario và kiểm thử chuyển state

AndroidX Fragment testing cung cấp **FragmentScenario**, giúp tạo Fragment trong host kiểm thử và điều khiển một số chuyển đổi lifecycle. Ví dụ khung kiểm thử:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NoteListFragmentLifecycleTest {

    @Test
    fun viewCanBeRecreatedWithoutCrash() {
        val scenario = launchFragmentInContainer<NoteListFragment>(
            themeResId = R.style.Theme_OfflineNotes
        )

        scenario.moveToState(Lifecycle.State.CREATED)
        scenario.moveToState(Lifecycle.State.RESUMED)
        scenario.recreate()

        // Dùng Espresso/UI assertions để kiểm tra dữ liệu đã lưu
        // hoặc việc observer mới hiển thị trạng thái hiện hành.
    }
}
~~~

Đây là **khung minh họa**, cần theme, DI/factory và dependency test được cấu hình. `moveToState(CREATED)` đưa Fragment về trạng thái thấp hơn để thử việc hủy/tạo lại view theo cơ chế của FragmentScenario; `recreate()` thử host được tạo lại. Để test thực chất, cần assertion về adapter/view/observer mới và dữ liệu bền vững, không chỉ chạy lệnh rồi coi như đã chứng minh không rò rỉ.

Không xem `FragmentScenario.recreate()` là phép thử đầy đủ cho **process death trong mọi tình huống**. Cần bổ sung phép thử khôi phục trạng thái từ dữ liệu cục bộ hoặc thiết bị, cùng kiểm tra migration và công việc đang chờ.

### 12.3. Kiểm thử quan sát và vòng đời

Cần có test thực hiện:

- Điều hướng đưa Fragment vào back stack rồi quay lại **nhiều lần**, kiểm tra số collector/observer không tăng theo số lần tạo view.
- Chuyển `RESUMED → STARTED → CREATED → RESUMED` và xác nhận UI cập nhật từ nguồn state hiện tại thay vì callback cũ.
- Chạy response API chậm rồi đóng view để chứng minh không có truy cập binding sau `onDestroyView()`.
- Thay đổi cấu hình khi có text đang nhập hoặc RecyclerView đang cuộn, kiểm tra dữ liệu cần giữ và giá trị không cần giữ.
- Nhập liệu offline, xoay/đóng màn hình, mở lại và bảo đảm bản ghi cùng pending sync tồn tại.
- Chạy test trên Android phiên bản/thế hệ thiết bị mục tiêu vì quản lý tiến trình và giới hạn nền có thể khác theo môi trường.

### 12.4. Kiểm tra memory leak và callback lặp

Không có một assertion lifecycle nào tự chứng minh mọi tham chiếu đã được giải phóng. Có thể dùng **Memory Profiler**, công cụ phát hiện reference leak phù hợp môi trường dự án và quan sát log có kiểm soát để tìm view/Activity cũ bị giữ sau khi màn hình bị thay thế.

Một dấu hiệu rõ ràng là mở và đóng cùng Fragment 10 lần nhưng mỗi lần state thay đổi lại có 10 callback cập nhật UI: observer hoặc listener cũ chưa được dọn đúng chỗ. Kiểm tra cả adapter, SDK callback, event bus và khả năng scope ViewModel quá rộng.

## 13. Những lỗi phổ biến và cách sửa

| Sai lầm | Vì sao sai | Hướng xử lý |
|---|---|---|
| Tạo binding trong `onCreate()`. | Chưa có view để binding; lifecycle của Fragment không đồng nhất vòng đời view. | Binding trong `onViewCreated()` hoặc cơ chế inflate phù hợp. |
| Chỉ clear binding trong `onDestroy()`. | Fragment còn sống ở back stack dù view đã bị hủy. | Dọn trong **`onDestroyView()`**. |
| Dùng `observe(this)` để cập nhật TextView. | Observer thuộc vòng đời Fragment có thể sống lâu hơn một thế hệ view. | Dùng **`observe(viewLifecycleOwner)`**. |
| Collect Flow không giới hạn trạng thái STARTED/RESUMED. | Tốn công khi UI không hiển thị, có thể cập nhật view cũ. | `viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle`. |
| Gọi `requireView()` sau response mạng bất đồng bộ. | View có thể đã bị hủy. | Cập nhật state ở ViewModel/repository; để view hiện hành tự render. |
| Sử dụng `isAdded` để bảo đảm binding hợp lệ. | Attached Fragment vẫn có thể chưa có hoặc không còn view. | Tuân thủ lifecycle view; không giữ view reference quá hạn. |
| Mỗi lần `onStart()` lại add observer không gỡ. | Có thể có nhiều callback trùng sau mỗi lần quay lại. | Đăng ký observer theo owner của view, đúng điểm khởi tạo và cơ chế cleanup. |
| Đưa toàn bộ entity/Bitmap vào Fragment arguments hoặc Bundle. | Tăng chi phí tuần tự hóa, dễ vượt giới hạn dữ liệu và sai trách nhiệm. | Chỉ truyền ID/giá trị nhỏ; lấy dữ liệu từ repository. |
| Lưu dữ liệu quan trọng chỉ khi `onPause()`. | Không bảo đảm đủ thời gian, app có thể bị kết thúc đột ngột. | Autosave/transaction cục bộ, nguồn dữ liệu bền vững. |
| ViewModel giữ binding hoặc Activity Context. | Tham chiếu có thể sống lâu hơn View/Activity và gây leak. | ViewModel chỉ công bố UI state; Context dài hạn cần xem xét application context trong adapter phù hợp. |
| Dùng `commitAllowingStateLoss` để dập lỗi điều hướng. | Có thể mất thao tác điều hướng sau khôi phục. | Điều phối event theo lifecycle và graph, kiểm tra state FragmentManager. |
| Đăng ký Activity Result launcher khi bấm nút. | Vi phạm yêu cầu đăng ký trước thời điểm lifecycle phù hợp. | Đăng ký sớm, ổn định; gọi `launch()` khi người dùng thao tác. |
| Đồng bộ server bằng coroutine thuộc Fragment. | Công việc có thể dừng khi Fragment/view bị hủy. | Repository + nguồn pending bền vững + WorkManager khi phù hợp. |
| Coi đổi cấu hình và process death là giống nhau. | ViewModel có thể giữ được qua một số thay đổi cấu hình nhưng không qua process death. | Dùng saved state nhỏ và Room/file cho dữ liệu cần bền vững. |
| Chỉ chạy test khi Fragment đang RESUMED. | Bỏ sót leak, crash và sai state khi Fragment đi back stack hoặc tạo lại view. | Test chuyển lifecycle, điều hướng, recreate, mất mạng và khôi phục. |

## 14. Quy trình triển khai một Fragment mới

Khi tạo một màn hình dùng Views/XML, có thể áp dụng tuần tự:

1. **Xác định dữ liệu nguồn:** ghi chú đã lưu ở Room/repository, UI state từ ViewModel, arguments chỉ chứa ID cần thiết.
2. **Chọn owner:** Fragment cho hành vi cấp Fragment, `viewLifecycleOwner` cho các thao tác gắn cây view, ViewModel theo owner cần chia sẻ.
3. **Tạo layout XML và ViewBinding:** khai báo `Fragment(R.layout...)` hoặc `onCreateView()` phù hợp; binding trong `onViewCreated()`.
4. **Cấp dependency rõ ràng:** ViewModel nhận use case/repository qua factory/DI; đừng cho Fragment khởi tạo trực tiếp database ở mỗi lần tạo view.
5. **Dựng UI từ state:** RecyclerView adapter, TextView và ProgressBar cập nhật qua Flow/LiveData có owner view.
6. **Đăng ký tương tác:** nút Lưu, chọn ảnh, điều hướng; listener chỉ giữ reference theo vòng đời cần thiết.
7. **Chọn chiến lược save/restore:** dữ liệu quan trọng ghi cục bộ; ID/filter nhỏ dùng saved state; xử lý trường hợp record không còn tồn tại.
8. **Đưa công việc nền ra khỏi view:** đồng bộ thông qua scheduler và repository, có xử lý retry, auth và idempotency.
9. **Dọn UI đúng thời điểm:** trong `onDestroyView()` gỡ các liên kết view-specific, clear binding; không hủy dữ liệu chia sẻ.
10. **Test chuyển trạng thái:** back stack, rotate, background/foreground, process recreation, mạng chậm, quyền bị từ chối và bản nâng cấp dữ liệu.

### Checklist rà soát Pull Request

- [ ] `onViewCreated()` không giả định Fragment instance chỉ tạo view một lần.
- [ ] Mọi reference tới root view/binding được giải phóng trong `onDestroyView()`.
- [ ] Observer LiveData cập nhật UI dùng `viewLifecycleOwner`.
- [ ] Flow UI được collect trong scope của view và lifecycle minimum phù hợp.
- [ ] RecyclerView adapter, TextWatcher, camera/listener/animation không giữ view cũ ngoài ý muốn.
- [ ] ViewModel không giữ `View`, `Activity` hoặc binding; dependency được truyền qua constructor/factory/DI.
- [ ] Back stack/Navigation chỉ truyền ID nhỏ, không truyền dữ liệu lớn hoặc tham chiếu SDK.
- [ ] Sự kiện điều hướng, snackbar và permission có chính sách tiêu thụ/cancellation rõ.
- [ ] `onSaveInstanceState()` không phải đường lưu duy nhất của dữ liệu quan trọng.
- [ ] Ghi chú đã lưu, pending sync và ảnh tồn tại qua tái tạo theo chính sách sản phẩm.
- [ ] Tác vụ đồng bộ bền vững không dựa vào vòng đời Fragment/ViewModel.
- [ ] Test đã đi qua `onDestroyView()`, tạo view mới và trả response bất đồng bộ đến muộn.
- [ ] Test migration, quyền, trạng thái offline và thiết bị Android mục tiêu được bổ sung khi liên quan.

## 15. Câu hỏi vận dụng

**Câu 1.** `NoteListFragment` vẫn nằm trên back stack nhưng `onDestroyView()` đã chạy. Một observer được đăng ký bằng `viewModel.notes.observe(this)` muốn cập nhật RecyclerView. Rủi ro gì và owner nào cần dùng?

**Câu 2.** Đội dùng `lateinit var binding`, không dọn reference và chỉ clear adapter trong `onDestroy()`. Tại sao mở/đóng editor nhiều lần có thể khiến bộ nhớ tăng?

**Câu 3.** Khi người dùng xoay thiết bị, ViewModel có thể còn nhưng UI mới xuất hiện. Khi hệ điều hành kết thúc tiến trình thì khác gì? Nên lưu ghi chú đã xác nhận, ID đã chọn và popup đang mở ở đâu?

**Câu 4.** Một developer dùng `lifecycleScope.launch { flow.collect { binding... } }` trong Fragment và cho rằng như vậy đã lifecycle-aware. Thiết kế còn thiếu điều kiện gì?

**Câu 5.** Một callback API về sau khi Fragment bị pop, gọi `requireContext()` và `requireView()` để hiển thị snackbar. Kiểm tra `isAdded` có đủ không? Nên tổ chức lại thế nào?

**Câu 6.** Trong màn hình editor, người dùng chọn ảnh rồi thay đổi cấu hình trước khi kết quả tới. Vì sao nên đăng ký Activity Result launcher sớm? Với tệp cần upload offline sau này phải xử lý URI như thế nào?

**Câu 7.** Đội dùng ViewModel để gọi HTTP đồng bộ sau khi người dùng bấm Lưu và muốn công việc tiếp tục dù màn hình đã đóng. Kiến trúc cần thay đổi điều gì?

**Câu 8.** Khi chạy `FragmentScenario.recreate()`, ứng dụng không crash. Có thể kết luận không có memory leak, không mất dữ liệu offline và không có lỗi khi process death không?

**Câu 9.** Một callback của lần đồng bộ cũ báo thành công sau khi người dùng đã sửa ghi chú lần nữa. Vì sao `pendingSync` không được đặt false vô điều kiện? Phải lưu phiên bản theo cách nào?

### Gợi ý tự đối chiếu

1. Fragment owner tồn tại lâu hơn view; observer có thể đụng view không còn. Sử dụng **`observe(viewLifecycleOwner)`** khi cập nhật UI.
2. Binding giữ tham chiếu cây view và Context cũ trong khi Fragment có thể còn được giữ ở back stack. Dọn adapter/listener và `_binding = null` trong **`onDestroyView()`**.
3. Đổi cấu hình có thể giữ ViewModel theo owner; process death tạo instance mới. Ghi chú vào Room/file; ID nhỏ có thể dùng SavedStateHandle; popup tạm thời có thể khôi phục hoặc bỏ tùy UX.
4. Scope trên Fragment không đủ để quản lý collector cập nhật view. Dùng **`viewLifecycleOwner.lifecycleScope`** và **`repeatOnLifecycle(STARTED)`** khi thu thập Flow cho UI.
5. Không; attached Fragment chưa chắc có view. Cập nhật state ở repository/ViewModel, phát event UI qua owner hợp lệ, không gọi view/Context từ callback không kiểm soát.
6. Đăng ký trước lifecycle CREATED cho phép nhận kết quả theo cơ chế registry/lifecycle. Với ảnh dùng lâu dài, sao chép vào lưu trữ app hoặc có cơ chế quyền URI bền vững phù hợp; không giữ reference ImageView cũ.
7. Ghi nội dung cùng trạng thái pending vào repository/database và lên lịch bằng WorkManager/cơ chế nền phù hợp; worker không phụ thuộc Fragment/Activity.
8. Không. Cần assertion về dữ liệu, observer, memory, kiểm thử nâng cấp/migration, process recreation và hành vi OS thực.
9. Vì revision mới chưa được server chấp nhận. Dùng transaction và `expectedRevision`/version hoặc idempotency key phù hợp để chỉ xác nhận đúng phiên bản.

## 16. Bài tập thực hành có tiêu chí nghiệm thu

**Bài toán:** xây hai Fragment giao diện XML: `NotesFragment` hiển thị danh sách ghi chú và `EditorFragment` chỉnh sửa nội dung. Chúng dùng một repository cục bộ có thể thay bằng fake trong unit test. Người dùng được phép lưu offline và xem trạng thái đồng bộ.

**Các bước thực hiện:**

1. Thiết kế `NoteRepository` công bố `Flow<List<Note>>` và phương thức lưu cục bộ.
2. Tạo Fragment danh sách dùng ViewBinding và RecyclerView; collection với `viewLifecycleOwner`.
3. Tạo editor nhận `noteId` từ arguments và đọc bản ghi từ repository; dữ liệu draft quan trọng có cơ chế lưu/khôi phục riêng.
4. Điều hướng bằng Navigation hoặc FragmentManager với back stack, không truyền object lớn.
5. Khi lưu, ghi trạng thái `PENDING_SYNC` rồi để UI báo “Đã lưu trên thiết bị”.
6. Tạo một adapter/scheduler công việc đồng bộ khi mạng có sẵn; test trường hợp server trả lỗi và bản ghi được sửa giữa chừng.
7. Viết kiểm thử giả lập đi qua `RESUMED → CREATED → RESUMED`, `recreate()`, back stack, mất mạng và response đến muộn.

**Điều kiện đạt:**

- UI không crash sau khi view cũ bị hủy; không giữ binding tới cây view cũ.
- Không xuất hiện observer/collector lặp khi mở màn hình nhiều lần.
- Ghi chú đã lưu còn sau khi tái tạo Activity/Fragment; trạng thái đồng bộ đúng.
- Không nhầm sự kiện UI với dữ liệu cần lưu bền vững.
- Các phép thử dùng fake xác nhận nghiệp vụ, còn integration test xác nhận DAO/migration thật theo nhu cầu.
- Công việc nền không giữ reference Fragment và có cách xử lý retry/xác thực/xung đột hợp lệ.

## 17. Tài liệu tham khảo chính thức

- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle)
- [Android Developers — Fragment view lifecycle](https://developer.android.com/guide/fragments/view-lifecycle)
- [Android Developers — Fragment state saving](https://developer.android.com/guide/fragments/saving-state)
- [Android Developers — Fragment transactions](https://developer.android.com/guide/fragments/transactions)
- [Android Developers — Communicate with fragments](https://developer.android.com/guide/fragments/communicate)
- [Android Developers — View binding](https://developer.android.com/topic/libraries/view-binding)
- [Android Developers — Lifecycle-aware components and coroutines](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Test your fragments](https://developer.android.com/guide/fragments/test)
- [Android Developers — Navigation](https://developer.android.com/guide/navigation)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)

**Lưu ý phiên bản:** callback và các API hỗ trợ vòng đời thuộc AndroidX Fragment/Lifecycle có thể thay đổi chi tiết theo phiên bản thư viện; code minh họa cần bổ sung import, dependency Gradle, layout, cấu hình factory/DI và test phù hợp. Đối với ứng dụng phải phát hành, hãy kiểm tra tài liệu phiên bản SDK đang dùng và chạy thử trên các thiết bị Android mục tiêu; không suy ra từ một ví dụ rằng mọi cấu hình Fragment đều có chuỗi callback hoàn toàn giống nhau.

**Kết luận:** khi dùng giao diện Android truyền thống, **Fragment lifecycle và View lifecycle là hai phạm vi khác nhau**. Fragment có thể vẫn tồn tại trong back stack khi cây view đã bị hủy, vì vậy binding, adapter, listener và observer UI phải được gắn với **`viewLifecycleOwner`** và dọn trong **`onDestroyView()`**. ViewModel giữ state trình bày theo owner phù hợp; Room/repository giữ dữ liệu bền vững; tác vụ đồng bộ nền cần cơ chế độc lập khỏi UI. Thiết kế theo đúng ranh giới vòng đời và kiểm thử tái tạo view, back stack, process death sẽ làm ứng dụng ổn định hơn khi thay đổi cấu hình, mất mạng và nâng cấp phiên bản.
