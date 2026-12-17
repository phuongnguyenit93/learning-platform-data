# View binding và xử lý tương tác trong giao diện Android truyền thống

> **Chương:** UIKit và Android Views  
> **Phạm vi:** Phát triển giao diện Android bằng XML và hệ thống View với Kotlin, Activity/Fragment, View Binding, listener, RecyclerView và các thành phần AndroidX. Trọng tâm là tổ chức tương tác dễ kiểm thử, tránh memory leak theo vòng đời, và nối UI với lưu trữ ngoại tuyến, quyền truy cập cùng các tác vụ nền. Bài học có đối chiếu với Compose và vai trò của lớp Android native trong ứng dụng đa nền tảng.

Không phải mọi màn hình Android đều được viết bằng Jetpack Compose. Nhiều ứng dụng thực tế dùng **XML layout, Activity, Fragment, ViewGroup, TextView, EditText, Button, RecyclerView** và các thư viện UI truyền thống. Trong cách xây dựng này, một phần giao diện tồn tại như **cây các đối tượng View**, còn mã Kotlin/Java tìm các View cần thiết, lắng nghe tương tác và cập nhật nội dung.

Để truy cập View từ mã một cách an toàn hơn, Android cung cấp **View Binding**: công cụ sinh lớp binding từ layout XML, cho phép truy cập View bằng thuộc tính có kiểu thay cho nhiều lệnh **findViewById**. Nhưng View Binding không tự xử lý điều hướng, không lưu dữ liệu, không ngăn lỗi double-click và không tự giải phóng một Fragment view cũ. Giá trị của nó xuất hiện khi được kết hợp với **vòng đời đúng**, **listener đúng chủ sở hữu** và **nguồn trạng thái đáng tin**.

Tình huống xuyên suốt: ứng dụng giả định **FieldNotes** cho kỹ thuật viên nhập biên bản **R-101**, ghi mã thiết bị, mô tả, chọn ảnh minh chứng, lưu ngoại tuyến và đồng bộ khi mạng trở lại. Người học sẽ tạo một form XML có thể tương tác, xây danh sách biên bản và kiểm tra việc giao diện phản ánh **đã lưu trên thiết bị** khác với **đã được server xác nhận**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách **View, ViewGroup, XML layout, Activity, Fragment và View Binding** phối hợp; phân biệt View Binding với Data Binding và Jetpack Compose.
2. Cấu hình **buildFeatures.viewBinding**, tạo layout XML hợp lệ và sử dụng lớp binding được sinh mà không phải tự tạo mã binding.
3. Khởi tạo binding trong Activity và Fragment đúng thời điểm; giải phóng binding Fragment khi view bị hủy.
4. Sử dụng **click listener, TextWatcher/doAfterTextChanged, focus/IME, checkbox/switch** và validation mà không tạo side effect hoặc listener lặp.
5. Tách **sự kiện UI → ViewModel/use case → repository** và quan sát state theo lifecycle, tránh cập nhật một View đã bị hủy.
6. Dùng **RecyclerView.Adapter, ViewHolder và DiffUtil/ListAdapter** với View Binding, truyền sự kiện item đúng định danh.
7. Xử lý **quyền truy cập, lưu ngoại tuyến, trạng thái khôi phục, accessibility, localization, window insets** và các lỗi leak hay gặp ở Android Views.
8. Thiết lập ca kiểm thử với **Espresso, ActivityScenario/FragmentScenario**, Logcat và công cụ profiler trước khi phát hành.

## 1. Giao diện Android truyền thống hoạt động như thế nào?

Một Activity có thể chứa một cây View, trong đó các **ViewGroup** như ConstraintLayout, LinearLayout hoặc FrameLayout sắp xếp các View con. Activity quản lý vùng nội dung và tham gia vòng đời của Android; Fragment có thể đóng góp một phần cây View được tạo và hủy theo **view lifecycle** riêng.

~~~mermaid
flowchart TD
    A["Activity / Fragment"] --> L["Layout XML: mô tả cây View"]
    L --> I["LayoutInflater: tạo các View thật"]
    I --> B["Generated ViewBinding: tham chiếu có kiểu"]
    B --> H["Controller/UI: lắng nghe sự kiện và render state"]
    H --> M["ViewModel / use case"]
    M --> R["Repository: Room / file / API"]
    R -->|"UI state mới"| M
    M -->|"Lifecycle-aware observe"| H
~~~

| Thành phần | Trách nhiệm | Ví dụ FieldNotes |
| --- | --- | --- |
| **XML layout** | Khai báo view type, ID, style, constraints và tài nguyên. | Màn hình có mã thiết bị, ghi chú, nút Lưu. |
| **ViewGroup** | Đo và bố trí cây view con. | ConstraintLayout đặt TextInputLayout và nút. |
| **Activity** | Điểm nhận lifecycle/input, chứa giao diện hoặc host các Fragment. | MainActivity chứa màn hình danh sách. |
| **Fragment** | Thành phần giao diện có lifecycle riêng và view lifecycle riêng. | ReportEditorFragment cho form biên bản. |
| **View Binding** | Tạo tham chiếu có kiểu tới những View được đặt ID trong layout. | FragmentReportEditorBinding.deviceCodeInput. |
| **Listener/callback** | Chuyển tương tác thành sự kiện ứng dụng. | Người dùng nhấn Save, gõ tìm kiếm, chọn ảnh. |
| **ViewModel** | Giữ và điều phối trạng thái màn hình trong phạm vi phù hợp. | Đang lưu, lỗi validation, dữ liệu form. |
| **Repository** | Cung cấp nguồn sự thật nghiệp vụ và lưu dữ liệu bền vững. | Room lưu R-101 và hàng đợi đồng bộ. |

### 1.1. View Binding giải quyết vấn đề gì?

Cách thủ công thường gặp:

~~~kotlin
val saveButton = findViewById<Button>(R.id.saveButton)
saveButton.setOnClickListener { /* xử lý */ }
~~~

Nếu sử dụng sai ID hoặc cast không phù hợp, lỗi có thể chỉ lộ ra khi chạy. View Binding tạo một lớp tương ứng với layout, có các thuộc tính kiểu cụ thể cho những View được định danh:

~~~kotlin
binding.saveButton.setOnClickListener {
    // Gửi sự kiện cho nơi xử lý.
}
~~~

Lớp binding được sinh ra trong quá trình build từ layout; đây **không phải một bản sao của View trong bộ nhớ**. binding chỉ giữ các tham chiếu tới **cây View thật đã inflate**. Vì vậy nếu giữ binding khi view đã bị hủy, các View cũ vẫn có thể bị giữ và gây leak.

### 1.2. View Binding, Data Binding và Compose

| Công nghệ | Cách hoạt động | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **findViewById** | Tìm View theo resource ID ở runtime. | Có thể dùng trực tiếp; hữu ích cho một số view tạo động. | Dễ nhầm ID/type, nhiều mã lặp. |
| **View Binding** | Sinh lớp binding cho XML layout, truy cập View theo type. | Gọn, an toàn kiểu hơn, không cần biểu thức binding trong XML. | Không tự observe state, không tự gọi setter khi dữ liệu đổi. |
| **Data Binding Library** | Hỗ trợ biểu thức trong layout XML, binding adapters, quan hệ với observable data. | Hữu ích với dự án chủ động thiết kế XML reactive. | Công cụ và biểu thức phức tạp hơn, cần hiểu lifecycle/observable. |
| **Jetpack Compose** | Composable khai báo UI dựa trên state, recomposition theo cơ chế Compose. | Tạo giao diện hiện đại bằng Kotlin, state hoisting và previews. | Không phải lớp binding cho XML; tích hợp legacy views cần API interop. |

**Không bật View Binding rồi mặc định TextView sẽ tự đổi khi StateFlow phát giá trị.** Cần viết hàm render/observer cập nhật thuộc tính View hoặc dùng Data Binding/Compose theo thiết kế khác. Trong nhiều codebase, View Binding là lựa chọn thực dụng để **duy trì XML hiện hữu** mà không phải chuyển đổi toàn bộ giao diện sang Compose.

## 2. Bật View Binding và tạo layout XML

### 2.1. Cấu hình trong module Android

Trong **build.gradle.kts** của module Android cần dùng View Binding:

~~~kotlin
android {
    buildFeatures {
        viewBinding = true
    }
}
~~~

Ví dụ này là đoạn nằm trong cấu hình module đã áp dụng **Android Gradle Plugin** thích hợp; nó không phải toàn bộ file Gradle. Nếu dự án dùng Groovy DSL, cú pháp khác. Sau khi Gradle đồng bộ/build, Android Gradle Plugin tạo các lớp binding từ layout XML theo quy ước.

Những điều cần phân biệt:

- **View Binding được bật theo module**. Bật ở một module không tự bật ở mọi module khác.
- Lớp binding sinh từ XML layout của module; **không viết thủ công** lớp tên giống lớp được sinh.
- Khi tạo, đổi tên hoặc sửa ID View trong XML, cần build/sync để IDE nhận diện lớp và thuộc tính mới.
- Không thể khẳng định mọi layout đều tạo binding nếu có khai báo bỏ qua sinh binding theo quy tắc của công cụ.
- Version Android Gradle Plugin, Kotlin và dependency Material Components cần tương thích với dự án thật.

### 2.2. Tên layout chuyển thành tên binding

| Tên tệp trong res/layout | Lớp binding thông thường |
| --- | --- |
| **activity_main.xml** | **ActivityMainBinding** |
| **fragment_report_editor.xml** | **FragmentReportEditorBinding** |
| **item_report.xml** | **ItemReportBinding** |
| **dialog_report_filter.xml** | **DialogReportFilterBinding** |

Theo quy tắc, các từ trong tên file viết snake_case được chuyển thành PascalCase và thêm **Binding**. Các thuộc tính của View với android:id được sinh từ tên ID, ví dụ **@+id/saveButton → binding.saveButton**.

### 2.3. Layout form biên bản

Một ví dụ XML tối giản có thể đặt tại **res/layout/fragment_report_editor.xml**. Để tránh làm đoạn mã quá dài, ví dụ dùng **LinearLayout** trong **ScrollView**; dự án thật có thể thay bằng **ConstraintLayout**, TextInputLayout của Material Components và các thành phần bố cục khác.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<ScrollView xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical"
        android:padding="20dp">

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/report_editor_title"
            android:textSize="22sp" />

        <EditText
            android:id="@+id/deviceCodeInput"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/device_code_hint"
            android:inputType="textCapCharacters"
            android:singleLine="true" />

        <EditText
            android:id="@+id/noteInput"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/report_note_hint"
            android:inputType="textCapSentences|textMultiLine"
            android:minLines="3" />

        <CheckBox
            android:id="@+id/urgentCheck"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/urgent_report_label" />

        <TextView
            android:id="@+id/statusText"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:accessibilityLiveRegion="polite"
            android:paddingTop="12dp"
            android:text="@string/not_saved_yet" />

        <Button
            android:id="@+id/saveButton"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/save_on_device" />
    </LinearLayout>
</ScrollView>
~~~

Các chuỗi dùng **@string** phải được khai báo trong **res/values/strings.xml** của dự án. Ví dụ:

~~~xml
<resources>
    <string name="report_editor_title">Biên bản kiểm tra thiết bị</string>
    <string name="device_code_hint">Mã thiết bị</string>
    <string name="report_note_hint">Mô tả hiện trạng</string>
    <string name="urgent_report_label">Cần xử lý khẩn</string>
    <string name="not_saved_yet">Chưa lưu biên bản</string>
    <string name="save_on_device">Lưu trên thiết bị</string>
</resources>
~~~

**Lưu ý:** EditText có hint giúp người dùng hiểu mục đích trường nhưng với form có yêu cầu trợ năng cao, nên cân nhắc **nhãn luôn nhìn thấy** (ví dụ TextInputLayout hoặc TextView label) thay vì chỉ trông chờ hint biến mất khi nhập. Khi dùng Material Components, theme và các resource hỗ trợ phải phù hợp.

### 2.4. Binding chỉ trỏ tới những View của layout được inflate

Khi gọi **FragmentReportEditorBinding.inflate(inflater, container, false)**, hệ thống tạo một cây View theo layout đó và trả về binding tham chiếu tới cây vừa tạo. Nếu trong Activity đã gọi **setContentView** từ một cây khác rồi dùng binding mới, mã có thể đang cập nhật **cây không được hiển thị**.

Một lỗi khác: ID **saveButton** tồn tại trong layout A, nhưng code khởi tạo binding của layout B. View Binding giúp phát hiện nhiều sai lệch ở compile time; tuy nhiên, hành vi chọn nhầm layout hoặc chọn view của bundle sai vẫn có thể gây lỗi logic. Đọc đúng **root**, **owner** và đường inflate trước khi gắn listener.

## 3. Sử dụng View Binding trong Activity

Một Activity chủ động tạo giao diện XML có thể dùng binding dạng thuộc tính được khởi tạo khi Activity tạo:

~~~kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import com.example.fieldnotes.databinding.ActivityMainBinding

class MainActivity : ComponentActivity() {
    private lateinit var binding: ActivityMainBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.saveButton.setOnClickListener {
            // Ví dụ minh họa: gửi event; không lưu dữ liệu tại đây.
            onSaveClicked()
        }
    }

    private fun onSaveClicked() {
        // Kết nối ViewModel/use case ở ứng dụng thật.
    }
}
~~~

**Ví dụ giả định activity_main.xml cũng có ID saveButton**; khác với fragment_report_editor.xml ở trên. Nếu Activity chỉ làm host cho Fragment, không cần tạo thêm một nút Lưu tại Activity để giải quyết cùng tác vụ. Không sao chép nguyên đoạn vào một Activity có layout khác rồi mong code biên dịch.

Vì **binding là thuộc tính của Activity**, nó sống cùng instance Activity. Khi Android tạo Activity mới do configuration change, sẽ có một binding và cây View mới. **Không** đưa binding vào singleton hoặc ViewModel để giữ nó sau khi Activity cũ bị hủy.

### 3.1. Nên tạo binding ở đâu?

| Cách | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| **Binding.inflate(layoutInflater)** rồi **setContentView(binding.root)** | Activity tự sở hữu root XML layout. | Không đồng thời inflate một bản khác làm nội dung hiển thị. |
| **Binding.bind(existingRoot)** | Đã có cây View được inflate/được cung cấp đúng layout cần bind. | Root phải chứa những View tương ứng; sai layout có thể báo lỗi runtime. |
| **Fragment binding.inflate(inflater, container, false)** | Fragment tạo View trong onCreateView. | Không attach root hai lần; để FragmentManager gắn vào container. |
| **ViewHolder binding.inflate(inflater, parent, false)** | RecyclerView tạo một hàng XML. | Giữ binding theo ViewHolder, không giữ mọi hàng trong Activity. |

Trong Activity hoặc Fragment, **không dùng findViewById với ID của một layout chưa được inflate**. View Binding giúp gắn việc tham chiếu View với **một instance layout cụ thể**.

## 4. Sử dụng View Binding đúng vòng đời Fragment

Fragment có thể tồn tại khi **cây View của Fragment đã bị hủy**. Ví dụ Fragment được giữ trong back stack: **onDestroyView()** chạy để giải phóng giao diện, nhưng instance Fragment vẫn có thể tồn tại và tạo lại View trong một lần hiển thị sau.

~~~mermaid
flowchart LR
    F["Fragment instance"] --> V1["onCreateView: View 1 + Binding 1"]
    V1 --> D["onDestroyView: bỏ Binding 1"]
    D --> V2["onCreateView: View 2 + Binding 2"]
    F --> S["ViewModel: state không giữ View cũ"]
~~~

### 4.1. Mẫu binding khuyến nghị

~~~kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.fragment.app.Fragment
import com.example.fieldnotes.databinding.FragmentReportEditorBinding

class ReportEditorFragment : Fragment() {
    private var _binding: FragmentReportEditorBinding? = null
    private val binding: FragmentReportEditorBinding
        get() = requireNotNull(_binding) {
            "Không truy cập binding ngoài vòng đời Fragment view"
        }

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        _binding = FragmentReportEditorBinding.inflate(
            inflater, container, false
        )
        return binding.root
    }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        binding.saveButton.setOnClickListener {
            // Chuyển intent sang ViewModel sau khi validation phù hợp.
        }
    }

    override fun onDestroyView() {
        // Tháo các reference/listener gắn với view nếu owner lâu hơn view.
        _binding = null
        super.onDestroyView()
    }
}
~~~

Điểm quan trọng:

- **_binding** có thể nil; getter **binding** chỉ hợp lệ trong khoảng thời gian view đã được tạo và chưa bị hủy.
- **onCreateView** inflate binding và trả **binding.root**.
- **onViewCreated** là nơi phù hợp để gắn listener, adapter và quan sát state có liên quan đến view.
- **onDestroyView** ngắt tham chiếu binding. Không truy cập **binding** trong async callback chạy sau thời điểm này.
- Nếu adapter, listener hoặc library khác đang giữ View/Fragment lâu hơn view lifecycle, chỉ đặt binding về null **chưa chắc đủ**; còn phải giải phóng liên kết bên ngoài.

**Tuyệt đối không giữ _binding từ Fragment trong ViewModel**. ViewModel có thể sống qua configuration change hoặc qua việc view bị tạo lại; giữ cây View cũ gây memory leak và cập nhật sai màn hình.

### 4.2. Vì sao không dùng Fragment.lifecycleScope cho thao tác cập nhật view?

Coroutine gắn với **Fragment lifecycleScope** có thể tồn tại trong thời gian **Fragment còn sống nhưng view đã bị hủy**. Nếu collector truy cập binding sau onDestroyView sẽ có nguy cơ crash; nếu giữ binding cũ ngoài getter cũng có nguy cơ memory leak. Khi collect để hiển thị UI, ưu tiên **viewLifecycleOwner** và cơ chế lặp theo trạng thái:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Ví dụ này nằm trong **onViewCreated** và giả định ViewModel có **uiState: StateFlow<ReportEditorUiState>** cùng hàm render. **repeatOnLifecycle** hủy block collect khi view thấp hơn STARTED, bắt đầu lại khi view đủ điều kiện, và công việc ngoài cùng bị hủy khi view bị destroy. Điều đó giúp tránh collector cũ chạy cùng collector mới.

**Không nên xem việc collector bắt đầu lại như lỗi chạy trùng mặc định**: StateFlow có thể phát giá trị hiện tại mỗi lần collect. Lỗi xuất hiện khi render state bị dùng để **lặp một hành động nghiệp vụ không idempotent** như upload hoặc điều hướng thay vì chỉ cập nhật view.

## 5. Xử lý tương tác người dùng với View Binding

View Binding giúp truy cập đối tượng View bằng kiểu cụ thể, nhưng bản thân logic xử lý tương tác vẫn dựa trên **listeners, callbacks, các thuộc tính View** và state của màn hình. Hãy phân biệt ba bước:

1. **Nhận ý định:** người dùng nhấn Lưu, gõ mã thiết bị hoặc đánh dấu “Khẩn”.
2. **Diễn giải và kiểm tra:** UI/VM xác định thao tác có hợp lệ, có cần xác nhận hoặc quyền truy cập không.
3. **Thực thi và phản hồi:** use case/repository xử lý bất đồng bộ; View render trạng thái trả về.

~~~mermaid
flowchart TD
    U["Người dùng"] --> V["EditText / Button / CheckBox"]
    V --> L["Listener: sự kiện UI"]
    L --> VM["ViewModel: event + validation"]
    VM --> UC["Use case / repository"]
    UC --> RES{"Kết quả"}
    RES -->|Thành công| ST["UiState: Saved locally"]
    RES -->|Thất bại| ERR["UiState: Error"]
    ST --> R["Fragment render qua binding"]
    ERR --> R
~~~

### 5.1. Click listener và double-click

~~~kotlin
binding.saveButton.setOnClickListener {
    val code = binding.deviceCodeInput.text?.toString().orEmpty()
    val note = binding.noteInput.text?.toString().orEmpty()
    val urgent = binding.urgentCheck.isChecked

    viewModel.onSaveRequested(
        deviceCode = code,
        note = note,
        urgent = urgent
    )
}
~~~

Đoạn này minh họa **thu thập giá trị input hiện tại** rồi gọi một API ViewModel giả định. **Button.setOnClickListener** không tự ngăn click hai lần, nên nếu việc lưu không được phép chạy song song, ViewModel/use case phải có cơ chế chống gửi trùng phù hợp; có thể đồng thời disable nút trong UI để phản hồi nhanh.

**Không chỉ dựa vào disable Button.** Hai click liên tiếp, một lần retry nền hoặc hai màn hình đều có thể tạo cùng ý định nghiệp vụ. Với thao tác gửi biên bản lên máy chủ, cần request ID/idempotency hoặc transaction/claim trong repository, không chỉ kiểm tra thuộc tính isEnabled của một View.

### 5.2. TextWatcher và callback cập nhật sau khi nhập

Android EditText cung cấp TextWatcher. Android KTX hỗ trợ các extension như **doAfterTextChanged** (yêu cầu dependency/import tương ứng):

~~~kotlin
import androidx.core.widget.doAfterTextChanged

binding.deviceCodeInput.doAfterTextChanged { editable ->
    viewModel.onDeviceCodeChanged(editable?.toString().orEmpty())
}
~~~

Callback trên được gọi sau khi nội dung EditText thay đổi. Nó phù hợp để cập nhật trạng thái form hoặc đánh dấu dữ liệu đã được sửa. Nhưng khi ViewModel phát state rồi UI lại gọi **setText** không điều kiện, có thể tạo vòng phản hồi:

~~~text
Người dùng gõ -> TextWatcher -> ViewModel state đổi
                 -> UI render gọi setText
                 -> TextWatcher chạy lại -> ViewModel...
~~~

Khi render state về EditText, chỉ đặt text nếu **giá trị thực sự khác** và xem xét giữ selection/cursor đúng:

~~~kotlin
private fun renderDeviceCode(value: String) {
    val current = binding.deviceCodeInput.text?.toString().orEmpty()
    if (current != value) {
        binding.deviceCodeInput.setText(value)
        binding.deviceCodeInput.setSelection(
            binding.deviceCodeInput.text?.length ?: 0
        )
    }
}
~~~

Đây là phương án tối giản: đưa con trỏ về cuối có thể gây khó chịu khi người dùng đang sửa giữa chuỗi hoặc dùng IME phức tạp. Với form production, cân nhắc nguồn state/selection, composition của IME, chính sách áp dụng dữ liệu từ server, và không ghi đè nội dung khi người dùng đang nhập.

**Debounce** có thể phù hợp cho tìm kiếm từ xa, nhưng **không nên dùng debounce như bảo đảm dữ liệu form đã được lưu**. Nếu người dùng bấm Lưu rồi Activity bị kết thúc, debounce chưa chạy có thể làm mất dữ liệu. Save phải có hợp đồng commit rõ ràng.

### 5.3. CheckBox, Switch, lựa chọn và công tắc

~~~kotlin
binding.urgentCheck.setOnCheckedChangeListener { _, checked ->
    viewModel.onUrgentChanged(checked)
}
~~~

Nếu cần render state trở lại CheckBox:

~~~kotlin
if (binding.urgentCheck.isChecked != state.urgent) {
    binding.urgentCheck.isChecked = state.urgent
}
~~~

Một số **checked change listener có thể được gọi cả khi đổi trạng thái bằng mã**, không chỉ khi người dùng thao tác. Nếu ứng dụng cần phân biệt ý định người dùng, cần thiết kế guard hoặc lựa chọn API/kiến trúc phù hợp; không mặc định checked callback luôn là một click.

### 5.4. Focus, bàn phím và IME actions

Với các form có nhiều trường:

- Đặt **inputType** phù hợp để hệ thống chọn bàn phím và xử lý nhập liệu.
- Đặt **imeOptions** và **singleLine** thích hợp khi một trường có hành động Next/Done.
- Dùng **setOnEditorActionListener** nếu cần xử lý hành động IME.
- Bảo đảm nội dung/nút Lưu không bị bàn phím che; kiểm tra window insets và bố cục cuộn.
- Không lưu mật khẩu, token hoặc dữ liệu bí mật vào log khi theo dõi TextWatcher.

Ví dụ bắt hành động Done cho một EditText một dòng:

~~~kotlin
binding.deviceCodeInput.setOnEditorActionListener { _, actionId, _ ->
    if (actionId == EditorInfo.IME_ACTION_DONE) {
        binding.deviceCodeInput.clearFocus()
        true
    } else {
        false
    }
}
~~~

Tương ứng, layout có thể khai báo **android:imeOptions="actionDone"** và input là single line. Hành vi thực tế của IME/keyboard thay đổi theo bàn phím và thiết bị; không nên coi mọi bàn phím luôn gửi đúng một action theo cùng chuỗi.

### 5.5. Listener được quản lý theo vòng đời

Đa số listener gắn trực tiếp vào View sẽ được giải phóng nếu toàn bộ view được giải phóng và không còn tham chiếu khác. Nhưng khi listener được đăng ký vào **đối tượng sống lâu hơn view**, chẳng hạn một service global, LocationManager, callback registry hoặc TextWatcher được giữ bên ngoài, phải **hủy đăng ký đúng lúc**.

| Nguồn đăng ký | Phạm vi mong muốn | Cleanup cần xem xét |
| --- | --- | --- |
| Button.setOnClickListener trên view thuộc Fragment | Chừng nào view còn tồn tại. | Thường đi theo lifecycle của View, miễn không có owner bên ngoài giữ View. |
| TextWatcher thêm thủ công rồi được đối tượng khác giữ | Theo view/form. | removeTextChangedListener nếu tiếp tục có owner ngoài view. |
| BroadcastReceiver đăng ký động | Theo lifecycle đã thiết kế. | unregisterReceiver tại điểm tương ứng. |
| Network/sensor/location callback | Theo phạm vi màn hình hoặc dịch vụ nghiệp vụ. | Unregister theo API và lifecycle phù hợp. |
| Flow/LiveData observer cập nhật UI | Theo viewLifecycleOwner của Fragment. | Dùng lifecycle-aware collection; hủy cùng view. |

Không đặt mọi callback vào **onResume** nếu không có cleanup tương ứng, vì mỗi lần quay lại có thể tạo thêm một observer và xử lý cùng sự kiện nhiều lần.

## 6. Validation, trạng thái nút và thông điệp lỗi

Form FieldNotes cần kiểm tra mã thiết bị và nội dung biên bản trước khi lưu. Ta có thể dùng **TextInputLayout.error**, EditText.error hoặc một TextView thông báo lỗi tùy thư viện thiết kế đang dùng. Cần tách **validation thuần túy** khỏi việc thay đổi View để có thể unit test.

### 6.1. Hàm validation không phụ thuộc Android UI

~~~kotlin
data class ReportDraftInput(
    val deviceCode: String,
    val note: String,
    val urgent: Boolean
)

data class ReportValidation(
    val deviceCodeError: String? = null,
    val noteError: String? = null
) {
    val isValid: Boolean
        get() = deviceCodeError == null && noteError == null
}

fun validateReport(input: ReportDraftInput): ReportValidation {
    return ReportValidation(
        deviceCodeError = when {
            input.deviceCode.isBlank() -> "Cần nhập mã thiết bị"
            input.deviceCode.length > 30 -> "Mã thiết bị quá dài"
            else -> null
        },
        noteError = when {
            input.note.isBlank() -> "Cần nhập mô tả"
            input.note.length > 1000 -> "Mô tả quá dài"
            else -> null
        }
    )
}
~~~

Giới hạn **30** và **1.000 ký tự** là **quy tắc giả định của bài thực hành**, không phải giới hạn Android hay yêu cầu của sản phẩm thật. Nếu backend có hợp đồng validation riêng, cần đồng bộ quy tắc client/server. Server vẫn phải kiểm tra lại đầu vào vì validation ở UI có thể bị bỏ qua.

### 6.2. Hiển thị lỗi bằng binding

~~~kotlin
private fun showValidation(result: ReportValidation) {
    binding.deviceCodeInput.error = result.deviceCodeError
    binding.noteInput.error = result.noteError

    if (!result.isValid) {
        binding.statusText.text = "Vui lòng kiểm tra các trường được báo lỗi"
    }
}
~~~

Đây là một **phương thức đặt trong ReportEditorFragment**, dùng getter binding chỉ khi view còn tồn tại. Sản phẩm dùng Material TextInputLayout có thể hiển thị lỗi qua chính wrapper layout để giữ nhãn và thông tin trợ năng dễ hiểu hơn.

### 6.3. Loading khác với disabled vĩnh viễn

Khi đang lưu, UI có thể:

~~~kotlin
private fun renderSaving(isSaving: Boolean) {
    binding.saveButton.isEnabled = !isSaving
    binding.statusText.text = if (isSaving) {
        "Đang lưu trên thiết bị..."
    } else {
        "Sẵn sàng"
    }
}
~~~

Chỉ gọi **renderSaving(false)** không đủ để kết luận thành công. Trong ViewModel, trạng thái nên phân biệt **idle, saving, saved locally, failed**; nút được mở lại khi nghiệp vụ kết thúc hợp lệ. Đối với yêu cầu giữ bản nháp, khi lưu thất bại phải giữ nội dung người dùng đã nhập và cung cấp đường thử lại.

### 6.4. Kiểm tra và lưu là hai hành động khác nhau

~~~mermaid
flowchart TD
    A["Nhấn Lưu"] --> B["Lấy dữ liệu từ form"]
    B --> C["validateReport"]
    C --> D{"Hợp lệ?"}
    D -->|Không| E["Hiện lỗi tại đúng trường"]
    D -->|Có| F["ViewModel: isSaving = true"]
    F --> G["Repository: transaction local"]
    G --> H{"Commit thành công?"}
    H -->|Không| I["Giữ form, báo lỗi và retry"]
    H -->|Có| J["UiState: Đã lưu trên thiết bị / Chờ đồng bộ"]
    J --> K["WorkManager/worker: đồng bộ khi đủ điều kiện"]
~~~

Một UI test chỉ nhìn thấy dòng chữ **“Đã lưu trên thiết bị”** chưa chứng minh repository đã thực sự commit. Muốn xác nhận tính năng offline, phải kiểm tra dữ liệu trong Room/tệp và tình huống khởi tạo lại tiến trình.

## 7. RecyclerView: View Binding trong từng hàng danh sách

**RecyclerView** tái sử dụng ViewHolder khi người dùng cuộn. Mỗi ViewHolder thường sở hữu binding của **một item view**; mã **onBindViewHolder** đổ dữ liệu mới vào các View được tái sử dụng.

### 7.1. XML item row

Tạo **res/layout/item_report.xml**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp"
    android:background="?attr/selectableItemBackground"
    android:clickable="true"
    android:focusable="true">

    <TextView
        android:id="@+id/reportTitle"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="18sp" />

    <TextView
        android:id="@+id/reportStatus"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

Nếu dùng **MaterialComponents theme** và đúng resource tương ứng, selectableItemBackground có thể cung cấp phản hồi tương tác. Trong app thật, cần xét accessibility, focus, ripple, kích thước chạm, item divider và trạng thái được chọn. Không chỉ vẽ màu trạng thái mà không có chữ.

### 7.2. ViewHolder giữ đúng item binding

~~~kotlin
data class ReportRow(
    val id: String,
    val title: String,
    val synced: Boolean
)

class ReportAdapter(
    private val onReportClick: (String) -> Unit
) : ListAdapter<ReportRow, ReportAdapter.ReportHolder>(DIFF) {

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int
    ): ReportHolder {
        val inflater = LayoutInflater.from(parent.context)
        val itemBinding = ItemReportBinding.inflate(inflater, parent, false)
        return ReportHolder(itemBinding, onReportClick)
    }

    override fun onBindViewHolder(holder: ReportHolder, position: Int) {
        holder.bind(getItem(position))
    }

    class ReportHolder(
        private val binding: ItemReportBinding,
        private val onReportClick: (String) -> Unit
    ) : RecyclerView.ViewHolder(binding.root) {

        fun bind(item: ReportRow) {
            binding.reportTitle.text = item.title
            binding.reportStatus.text = if (item.synced) {
                "Đã đồng bộ"
            } else {
                "Chờ đồng bộ"
            }
            binding.root.setOnClickListener {
                onReportClick(item.id)
            }
        }
    }

    companion object {
        private val DIFF = object : DiffUtil.ItemCallback<ReportRow>() {
            override fun areItemsTheSame(
                oldItem: ReportRow,
                newItem: ReportRow
            ): Boolean = oldItem.id == newItem.id

            override fun areContentsTheSame(
                oldItem: ReportRow,
                newItem: ReportRow
            ): Boolean = oldItem == newItem
        }
    }
}
~~~

Mẫu trên giả định dự án có **RecyclerView, ListAdapter, DiffUtil**, import Kotlin/AndroidX và lớp binding được sinh. Nó minh họa các ranh giới:

- **onCreateViewHolder** inflate layout một lần cho mỗi ViewHolder được tạo.
- **onBindViewHolder** gắn nội dung của item hiện tại; không chỉ cập nhật một vài trường nếu những trường khác có thể còn dữ liệu của item cũ.
- Click listener nhận **item.id từ dữ liệu bind gần nhất**, không dựa vào **position** cũ được capture lúc ViewHolder tạo.
- **DiffUtil.ItemCallback** dùng ID ổn định và so sánh nội dung để RecyclerView cập nhật danh sách hiệu quả hơn.

### 7.3. Lỗi “click nhầm dòng” do giữ position

Không nên lưu một **position** lúc bind rồi dùng nó sau khi danh sách đã được cập nhật hoặc sắp xếp. Nếu chèn một item đầu danh sách, position cũ có thể trỏ tới biên bản khác. Có thể truyền **ID ổn định** từ item vừa bind, như mẫu trên. Nếu cần truy vấn vị trí ở thời điểm click, kiểm tra vị trí binding adapter hiện tại và **RecyclerView.NO_POSITION** trước khi sử dụng.

### 7.4. RecyclerView và lifecycle của Fragment

Trong Fragment:

~~~kotlin
private var reportAdapter: ReportAdapter? = null

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    val adapter = ReportAdapter(onReportClick = ::openReport)
    reportAdapter = adapter
    binding.reportRecyclerView.adapter = adapter
}

override fun onDestroyView() {
    binding.reportRecyclerView.adapter = null
    reportAdapter = null
    _binding = null
    super.onDestroyView()
}
~~~

Đây là đoạn **minh họa cho Fragment có layout chứa reportRecyclerView**, không phải tiếp nối nguyên trạng của **fragment_report_editor.xml** ở mục 2. Tách **ReportListFragment** và **ReportEditorFragment** theo trách nhiệm thực tế. Nếu adapter được giữ ngoài vòng đời View, cần cắt mọi tham chiếu không còn dùng tới RecyclerView/Activity để tránh leak.

### 7.5. ListAdapter, dữ liệu bất biến và trạng thái item

Khi repository phát danh sách mới:

~~~kotlin
adapter.submitList(reports)
~~~

Hãy đưa **snapshot danh sách phù hợp**, thường là một list không bị sửa ngầm sau khi submit. Nếu mutating cùng instance List hoặc cùng các item mutable, DiffUtil có thể không phát hiện thay đổi như mong đợi. Với dữ liệu lớn, cân nhắc **Paging** và các adapter tương ứng, thay vì tự nạp hàng nghìn ảnh full-size vào ViewHolder.

**RecyclerView tái sử dụng view không phải memory leak.** Việc có một số ViewHolder ngoài vùng nhìn thấy là bình thường theo cơ chế cache/recycling; leak được xác định khi object không còn cần nhưng vẫn bị giữ ngoài lifetime và có đường tham chiếu không mong muốn.

## 8. Kết nối View Binding với ViewModel và StateFlow

Ở ứng dụng truyền thống, View Binding không tự biết lúc nào dữ liệu đổi. Màn hình cần **quan sát trạng thái** từ ViewModel rồi cập nhật những thuộc tính của View phù hợp. Một thiết kế dễ kiểm thử thường gồm:

~~~mermaid
flowchart LR
    UI["ReportEditorFragment: ViewBinding"] -->|"onSaveRequested(input)"| VM["ReportEditorViewModel"]
    VM -->|"suspend saveOnDevice"| R["ReportRepository"]
    R --> DB["Room + file storage"]
    DB -->|"Kết quả commit / Flow"| R
    R --> VM
    VM -->|"StateFlow<UiState>"| UI
~~~

### 8.1. UI state phân biệt rõ các pha

~~~kotlin
data class ReportEditorUiState(
    val isSaving: Boolean = false,
    val savedReportId: String? = null,
    val validation: ReportValidation = ReportValidation(),
    val errorMessage: String? = null
)

interface ReportRepository {
    suspend fun saveOnDevice(input: ReportDraftInput): String
}
~~~

Giả định **saveOnDevice** chỉ trả về ID biên bản khi transaction lưu cục bộ hoàn tất và các file ảnh liên quan đã được xử lý theo hợp đồng. Đây là interface phục vụ bài học, không phải API có sẵn của Android SDK.

### 8.2. ViewModel xử lý một ý định lưu

~~~kotlin
class ReportEditorViewModel(
    private val repository: ReportRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(ReportEditorUiState())
    val uiState: StateFlow<ReportEditorUiState> =
        _uiState.asStateFlow()

    fun onSaveRequested(
        deviceCode: String,
        note: String,
        urgent: Boolean
    ) {
        // Giả định sự kiện từ UI được gọi trên main thread.
        if (_uiState.value.isSaving) return

        val input = ReportDraftInput(
            deviceCode = deviceCode.trim(),
            note = note.trim(),
            urgent = urgent
        )
        val result = validateReport(input)
        if (!result.isValid) {
            _uiState.value = _uiState.value.copy(
                validation = result,
                errorMessage = "Thông tin chưa hợp lệ",
                savedReportId = null
            )
            return
        }

        _uiState.value = ReportEditorUiState(isSaving = true)
        viewModelScope.launch {
            try {
                val id = repository.saveOnDevice(input)
                _uiState.value = ReportEditorUiState(
                    savedReportId = id
                )
            } catch (error: Exception) {
                _uiState.value = ReportEditorUiState(
                    errorMessage = "Lưu thất bại; vui lòng thử lại"
                )
            }
        }
    }
}
~~~

Trong ứng dụng thật, sử dụng **dependency injection/factory** để cung cấp repository cho ViewModel. Ví dụ chỉ minh họa chống hai lần nhấn nút trong cùng ViewModel và việc chỉ báo thành công sau khi coroutine trả về; **không đủ** để đảm bảo đúng một lần gửi lên máy chủ khi process restart, retry hoặc có nhiều màn hình.

**Cần bổ sung cho sản phẩm thật:** phân loại lỗi, trạng thái lưu nháp, kiểm soát thay đổi form trong lúc đang lưu, coroutine cancellation, tránh callback thuộc phiên lưu cũ ghi đè phiên bản mới, và các hợp đồng idempotency nếu có đồng bộ server. Với việc user có thể nhập liệu qua nhiều coroutine/thread, cần rõ **main-thread confinement hoặc cơ chế đồng bộ** thay vì cho nhiều thread cùng gọi onSaveRequested.

### 8.3. Fragment render state vào view hiện hành

Trong ReportEditorFragment, có thể định nghĩa:

~~~kotlin
private fun render(state: ReportEditorUiState) {
    binding.saveButton.isEnabled = !state.isSaving
    binding.deviceCodeInput.error = state.validation.deviceCodeError
    binding.noteInput.error = state.validation.noteError
    binding.statusText.text = when {
        state.isSaving -> "Đang lưu trên thiết bị..."
        state.savedReportId != null ->
            "Đã lưu trên thiết bị; chờ đồng bộ"
        state.errorMessage != null -> state.errorMessage
        else -> "Chưa lưu biên bản"
    }
}
~~~

Rồi trong onViewCreated:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Điều quan trọng là **render không tự gọi lại onSaveRequested**. StateFlow có thể phát state hiện tại khi Fragment quay lại STARTED; việc render lặp thường vô hại nếu chỉ đặt text/enabled/error. Nhưng nếu render state savedReportId rồi tự **navigate** mỗi lần collect, việc recreate hoặc quay lại foreground có thể thực hiện điều hướng trùng.

Nếu có **one-time navigation**, hãy đưa nó về nơi nhận **sự kiện có ngữ cảnh** hoặc luồng effect có chính sách tiêu thụ rõ; đừng dùng một boolean “đã lưu” như mệnh lệnh phải chạy vô hạn lần. Với màn hình chi tiết, hiển thị trạng thái đã lưu là **state cần đọc lại**, còn đóng editor là **quyết định điều hướng** của caller/coordinator.

### 8.4. Việc cập nhật UI phải diễn ra đúng luồng

Android Views được thiết kế để được thao tác trên **main thread**. Nếu callback network hoặc repository chạy từ worker thread, không gọi trực tiếp:

~~~kotlin
// Không nên nếu callback hiện đang ở background thread:
binding.statusText.text = "Đã lưu"
~~~

Với **lifecycleScope** trên main và StateFlow/LiveData được xử lý theo API phù hợp, việc render có thể được điều phối về main. Trong code dùng coroutine riêng, có thể chuyển qua **Dispatchers.Main** hoặc API main dispatcher tương thích. Không chạy thao tác database hoặc giải mã ảnh nặng trên main thread chỉ để dễ truy cập binding.

### 8.5. LiveData cũng là một lựa chọn

Nếu dự án đang dùng **LiveData**, một Fragment có thể observe theo đúng viewLifecycleOwner:

~~~kotlin
viewModel.uiStateLiveData.observe(viewLifecycleOwner) { state ->
    render(state)
}
~~~

Mẫu này giả định ViewModel có **uiStateLiveData** kiểu phù hợp. Không cần chuyển toàn bộ ứng dụng từ LiveData sang Flow chỉ để dùng View Binding; quan trọng là **observable state**, **lifecycle owner** và **nguồn dữ liệu** được tổ chức rõ.

## 9. Khôi phục trạng thái khi Activity/Fragment bị tạo lại

Android có nhiều tình huống khiến UI bị hủy hoặc tiến trình bị kết thúc. View Binding chỉ giữ tham chiếu tới view hiện tại; **nó không phải hệ thống lưu trạng thái**. Cần phân biệt:

| Tình huống | Những gì có thể tồn tại | Thiết kế cần có |
| --- | --- | --- |
| **Reconfiguration** như xoay hoặc thay đổi kích thước cửa sổ | View bị tạo lại; ViewModel có thể tiếp tục sống theo owner. | View tạo lại binding; render UI state từ ViewModel, không giữ View cũ. |
| **Fragment vào back stack rồi view bị hủy** | Fragment có thể còn nhưng view/binding cũ không còn. | _binding = null trong onDestroyView; đăng ký collector mới ở viewLifecycleOwner khi view mới tạo. |
| **Process death do hệ thống thu hồi** | View, Activity và ViewModel trong RAM đều mất. | SavedStateHandle/saved instance state cho dữ liệu nhỏ khi được hỗ trợ; Room/tệp cho biên bản thật. |
| **Force stop/xóa dữ liệu ứng dụng** | Có chính sách khác với process death; xóa data có thể làm mất dữ liệu. | Không coi là cùng đường khôi phục; kiểm tra điều kiện thử và yêu cầu sản phẩm. |

### 9.1. ViewModel không giữ nguyên ViewBinding

ViewModel có thể giúp giữ UI state khi Activity bị tạo lại do configuration change. Nhưng nếu ViewModel giữ chính **binding** hoặc một Activity Context, nó có thể vô tình giữ Activity cũ sau recreation. Lưu **deviceCode, note, selectedReportId, isSaving** và domain data qua trạng thái/nguồn dữ liệu; không lưu TextView, EditText hoặc binding object trong ViewModel.

### 9.2. Khi nào dùng onSaveInstanceState hoặc SavedStateHandle?

Saved instance state phù hợp với **giá trị nhỏ và có thể khôi phục** như ID biên bản đang mở, lựa chọn tab, một số nội dung text có giới hạn. Hệ thống Android View đôi khi tự lưu state của các input có ID khi điều kiện phù hợp, nhưng không nên phụ thuộc ngầm vào điều đó cho toàn bộ biểu mẫu nghiệp vụ.

~~~kotlin
override fun onSaveInstanceState(outState: Bundle) {
    outState.putString(
        "selectedReportId",
        currentReportId
    )
    super.onSaveInstanceState(outState)
}
~~~

Đoạn này chỉ minh họa khi **currentReportId** là một biến trạng thái có trong component; nơi nhận giá trị ở onCreate/onViewCreated cần được tổ chức theo lifecycle và hợp đồng của app. Với ViewModel có **SavedStateHandle**, có thể giữ ID trong đó rồi truy vấn lại repository sau process recreation.

Không lưu **Bitmap, file ảnh vài MB, token đăng nhập hoặc danh sách khổng lồ** vào Bundle/SavedStateHandle. Android có giới hạn kích thước dữ liệu qua cơ chế saved state; dữ liệu nhị phân và nghiệp vụ quan trọng phải dùng storage phù hợp. Nếu app hứa “đã lưu cục bộ”, hãy **thử đọc lại sau process restart**, không chỉ xoay màn hình.

### 9.3. Mô hình lưu ngoại tuyến

Ví dụ một biên bản FieldNotes có:

~~~text
Report R-101
  deviceCode: A-17
  note: Đã kiểm tra van
  localPhotoUris: [URI đã quản lý và có thể đọc lại]
  localVersion: 2
  syncState: QUEUED
  requestId: stable-id-for-R101-v2
~~~

Biên bản, đường dẫn ảnh đã lưu và hàng đợi có thể được quản lý trong **Room/SQLite và vùng tệp ứng dụng**. Việc ghi ảnh/tệp và row database cần **thiết kế giao dịch hoặc cơ chế bù trừ** thích hợp vì thao tác hệ thống tệp và transaction database thường không nằm trong một transaction ACID đơn giản chung.

Các trạng thái nên rõ:

~~~mermaid
flowchart LR
    I["EDITING"] --> S["SAVING_LOCAL"]
    S --> Q["QUEUED: đã lưu cục bộ"]
    S --> E["SAVE_FAILED"]
    Q --> U["UPLOADING"]
    U --> Y["SYNCED: server đã xác nhận"]
    U --> Q
~~~

UI chỉ render **QUEUED** sau khi repository xác nhận dữ liệu đã được lưu đủ để phục hồi. WorkManager/worker có thể đọc hàng đợi khi nền tảng cho phép; **không chạy một yêu cầu mạng trực tiếp từ onPause/onStop** rồi hy vọng hoàn tất.

### 9.4. Tránh gọi API lặp do observer

Một lỗi phổ biến khi áp dụng kiến trúc reactive lên Android Views là:

~~~text
onStart -> observe state
          -> thấy state QUEUED
          -> gọi upload()
onStop -> onStart
          -> lại thấy state QUEUED
          -> gọi upload() lần nữa
~~~

StateFlow/LiveData có thể phát state hiện tại khi observer hoạt động lại. Vì thế collector nên **hiển thị trạng thái**; thao tác đồng bộ cần một **scheduler/repository** quản lý riêng với unique work khi phù hợp, request ID ổn định và idempotency phía server. Một bản ghi có thể bị retry hợp lệ, nhưng không được biến thành hai biên bản do cùng một thao tác nghiệp vụ.

## 10. Quyền truy cập và API hệ điều hành trong màn hình Views

Một form biên bản có thể cần camera, ảnh và vị trí. View Binding chỉ đưa người dùng tới đúng nút; **quyền và tài nguyên Android** phải tuân thủ API/manifest và vòng đời thật.

### 10.1. Xin quyền khi tính năng thật sự cần

Ví dụ Activity Result API để yêu cầu quyền camera trong Fragment:

~~~kotlin
private val cameraPermissionLauncher =
    registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            openCameraFlow()
        } else {
            showCameraPermissionExplanation()
        }
    }

private fun onCameraButtonClicked() {
    val permission = Manifest.permission.CAMERA
    val granted = ContextCompat.checkSelfPermission(
        requireContext(),
        permission
    ) == PackageManager.PERMISSION_GRANTED

    if (granted) {
        openCameraFlow()
    } else {
        cameraPermissionLauncher.launch(permission)
    }
}
~~~

Đoạn này là **một phần Fragment mẫu**; giả định đã định nghĩa **openCameraFlow()** và **showCameraPermissionExplanation()**, khai báo/import ActivityResultContracts và ContextCompat, và ứng dụng thực sự cần quyền CAMERA theo camera API đang dùng. Không phải mọi cách **chọn ảnh** hoặc dùng ứng dụng camera ngoài đều yêu cầu app tự xin CAMERA; hãy kiểm tra API cụ thể và đừng xin quyền vượt nhu cầu.

Khi quyền bị từ chối, cần giải thích rõ mục đích, cung cấp lối tiếp tục phù hợp và xem xét trạng thái người dùng đã chọn không hỏi lại. Nếu người dùng đổi quyền trong Settings rồi quay về, UI cần kiểm tra trạng thái lại ở thời điểm thích hợp.

### 10.2. Activity Result và URI của ảnh

Với các API chụp/chọn ảnh hỗ trợ AndroidX Activity Result:

1. Đăng ký launcher ở scope Activity/Fragment phù hợp, theo hợp đồng API.
2. Chuẩn bị URI đích hoặc cơ chế nhận kết quả theo loại contract; **TakePicture** cần URI có thể ghi phù hợp.
3. Nếu dùng **FileProvider**, cấu hình provider, đường dẫn được cho phép và cấp quyền URI đúng hướng dẫn hệ thống.
4. Khi nhận kết quả, kiểm tra thao tác thực sự thành công rồi sao chép/quản lý URI và quyền truy cập cần thiết.
5. Lưu tham chiếu bền vững và trạng thái biên bản qua repository trước khi UI báo đã lưu.

Một URI tạm của ảnh **không đương nhiên tồn tại hoặc có thể truy cập vĩnh viễn**. Cách lưu cần căn cứ vào loại nguồn ảnh, quyền persistable URI nếu API cho phép, hoặc sao chép vào vùng dữ liệu thuộc ứng dụng. Không lưu trực tiếp một object **Bitmap** vài MB vào Bundle/saved state.

### 10.3. Runtime permission khác trạng thái UI

Một nút “Thêm ảnh” có thể ở trạng thái enabled dù quyền bị từ chối, nếu sản phẩm muốn người dùng mở hướng dẫn quyền. Ngược lại, UI không được vẽ icon “được phép” chỉ dựa vào một biến Boolean cũ khi người dùng có thể đổi quyền trong Settings.

Permission nên được kiểm tra tại **thời điểm thao tác hoặc khi cần refresh state**; việc giải thích và định tuyến về Settings phải do UI hiện tại thực hiện. Kết quả lưu ảnh cuối cùng được quản lý bởi repository và vòng đời component phù hợp, không giữ độc quyền trong một TextView/ImageView.

### 10.4. Background work không gắn với Fragment

Nếu biên bản cần gửi khi mạng trở lại, sử dụng một mô hình hàng đợi **bền vững**, được xử lý bằng cơ chế nền tảng như **WorkManager** khi phù hợp. Worker đọc dữ liệu repository, không giữ tham chiếu tới binding/Activity để cập nhật thanh tiến độ. View hiện tại có thể quan sát Flow trạng thái từ Room.

**WorkManager không bảo đảm chạy chính xác thời điểm hoặc exactly-once ở máy chủ.** Lần gửi có thể được retry; server cần idempotency hoặc hợp đồng tương đương. Một notification trong ứng dụng hay Toast trên màn hình không thay thế được bản ghi đã lưu/response xác nhận.

## 11. Layout phức tạp: include, merge, ViewStub và cấu hình tài nguyên

Trong các dự án lớn, XML thường không nằm trong một file đơn lẻ. Có thể tách header/footer hoặc một vùng trạng thái thành layout được **include**, tối ưu một tầng hierarchy bằng **merge**, tạo nội dung khi cần bằng **ViewStub**, hoặc dùng tài nguyên khác nhau theo kích thước màn hình.

### 11.1. Dùng include cho layout có thể chia sẻ

Giả sử file **res/layout/view_sync_status.xml** chứa:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="horizontal">

    <TextView
        android:id="@+id/syncStatusText"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/not_saved_yet" />
</LinearLayout>
~~~

Từ **res/layout/fragment_report_list.xml**, có thể include:

~~~xml
<include
    android:id="@+id/syncStatusSection"
    layout="@layout/view_sync_status"
    android:layout_width="match_parent"
    android:layout_height="wrap_content" />
~~~

Với các layout và quy tắc View Binding phù hợp, binding của layout cha có thể cung cấp một thuộc tính kiểu binding con, chẳng hạn **binding.syncStatusSection.syncStatusText**. Cấu trúc thuộc tính thực sự phụ thuộc cách ID, root và layout được khai báo; cần **xem lớp binding được sinh** thay vì đoán rằng mọi include đều có kiểu và tên giống nhau.

Không chỉnh trực tiếp mã trong generated binding; nếu mapping sai, sửa XML hoặc cấu hình build.

### 11.2. merge để giảm tầng ViewGroup không cần thiết

Một file layout dùng root **merge** có thể chèn các View con trực tiếp vào container được cung cấp khi inflate. Nó hữu ích khi muốn tái sử dụng một cụm view nhưng tránh tạo thêm tầng layout.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<merge xmlns:android="http://schemas.android.com/apk/res/android">
    <TextView
        android:id="@+id/sectionTitle"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/report_editor_title" />
</merge>
~~~

Với **merge**, việc inflate và cách View Binding nhận parent/attachToParent có **quy tắc khác** layout có root ViewGroup thông thường. Khi áp dụng, cần cung cấp parent thật theo hợp đồng inflater và dùng API binding được sinh tương ứng; không thay một root LinearLayout thành merge rồi copy nguyên code inflate cũ mà không kiểm tra lại.

### 11.3. ViewStub tạo view khi thật sự cần

**ViewStub** là một view giữ chỗ nhẹ, có thể inflate một layout khác khi cần. Phù hợp với những phần giao diện ít sử dụng, chẳng hạn vùng hướng dẫn lỗi chi tiết chỉ xuất hiện khi báo cáo đồng bộ thất bại.

Ví dụ XML:

~~~xml
<ViewStub
    android:id="@+id/errorDetailsStub"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:layout="@layout/view_sync_error_details" />
~~~

Khi **ViewStub.inflate()** chạy, stub được thay bởi cây View mới. Không nên giả định thuộc tính binding của một View chưa được inflate đã trỏ tới toàn bộ nội dung. Có thể bind cây vừa tạo theo layout tương ứng và chỉ dùng kết quả khi view đã tồn tại.

**Không tạo ViewStub chỉ vì nghĩ mọi View đều nặng**. Cần đo/đánh giá mức tiết kiệm so với độ phức tạp trong lifecycle, layout và điều khiển trạng thái. Một vùng UI nhỏ luôn xuất hiện thường dễ quản lý hơn khi đặt trực tiếp trong XML.

### 11.4. Layout variants: ID và kiểu View phải nhất quán

Android có thể chọn tài nguyên theo cấu hình, chẳng hạn **res/layout/** cho mặc định và **res/layout-land/** cho landscape. Nếu cùng một tên file layout có các biến thể khác nhau, lớp binding vẫn cần có chiến lược gõ kiểu phù hợp.

Ví dụ:

~~~text
res/
├── layout/fragment_report_list.xml
├── layout-land/fragment_report_list.xml
├── layout-sw600dp/fragment_report_list.xml
└── values/strings.xml
~~~

Những điểm cần kiểm tra:

- Một **ID** có mặt ở biến thể này nhưng vắng ở biến thể khác có thể dẫn đến thuộc tính nullable trong binding được sinh; code phải xử lý khả năng không tồn tại.
- Cùng ID nhưng **kiểu View khác nhau** giữa các cấu hình có thể gây type mismatch hoặc kiểu tổng quát không tiện dùng. Trong những trường hợp phù hợp, View Binding hỗ trợ hướng dẫn gõ kiểu qua **tools:viewBindingType** theo tài liệu công cụ, nhưng dùng sai type vẫn có thể tạo runtime error.
- Một biến thể tablet không nên tùy tiện xóa nút Lưu mà Fragment vẫn giả định luôn có; thay vào đó thiết kế layout/logic tương thích hoặc tách navigation đúng.
- Khi đổi resource qualifiers, kiểm tra trên cấu hình thật (hướng màn hình, kích thước cửa sổ, locale, night mode) chứ không chỉ xem bản mặc định.

### 11.5. Bỏ qua lớp binding cho một layout

Nếu một layout XML không nên sinh lớp binding, cơ chế View Binding có hỗ trợ tùy chọn bỏ qua ở phần root XML, chẳng hạn:

~~~xml
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools"
    tools:viewBindingIgnore="true"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical" />
~~~

**Ví dụ chỉ minh họa cú pháp khai báo trên một layout không cần binding**. Đừng áp dụng lên layout mà Activity/Fragment/Adapter đang import lớp binding từ nó; khi đó lớp tương ứng có thể không được sinh và build sẽ thất bại.

## 12. Bố cục, theme, localization và accessibility

Một giao diện Android Views tốt phải hiển thị đúng trên điện thoại, tablet, thiết bị gập và nhiều cấu hình, cũng như sử dụng được với trình đọc màn hình và bàn phím.

### 12.1. ConstraintLayout, LinearLayout và ScrollView

| Layout | Phù hợp khi | Cạm bẫy |
| --- | --- | --- |
| **LinearLayout** | Form đơn giản, vài view xếp theo hàng/cột. | Lồng nhiều tầng và dùng weight thiếu cân nhắc có thể gây layout khó đo. |
| **ConstraintLayout** | Ràng buộc tương quan giữa nhiều view trong một bố cục. | Thiếu constraint hoặc constraint vòng/lệch gây vị trí không như mong muốn. |
| **FrameLayout** | Container một nội dung chính, overlay hoặc vùng host Fragment. | Các View có thể chồng lên nhau và cản tương tác. |
| **ScrollView/NestedScrollView** | Nội dung tương đối nhỏ cần cuộn khi màn hình/keyboard hẹp. | Không bọc RecyclerView với kích thước vô hạn mà không có thiết kế rõ. |
| **RecyclerView** | Danh sách động dài, tái sử dụng row và cập nhật bằng adapter. | Không phải kho dữ liệu, cần key/ID và lifecycle phù hợp. |

Một **ScrollView** chỉ nên có **một view con trực tiếp**, thường là một ViewGroup chứa nhiều thành phần. Nếu dùng form dài trong ScrollView, cần kiểm tra việc bàn phím xuất hiện có làm nút cuối mất khả năng truy cập; sử dụng window insets, focus/scroll và layout phù hợp.

### 12.2. Window insets và edge-to-edge

Trên Android hiện đại, giao diện có thể cần vẽ dưới status/navigation bar và áp dụng **WindowInsets** để phần nội dung quan trọng không bị che. Không hardcode một khoảng padding 24dp rồi tin mọi thiết bị đều có cùng thanh hệ thống.

Những câu hỏi cần trả lời:

1. Activity/theme hiện tại có bật **edge-to-edge** theo API/vị trí nào?
2. View nào chịu trách nhiệm nhận **status bar, navigation bar, display cutout, IME insets**?
3. Có áp dụng inset một lần duy nhất tại đúng vùng hay bị **padding kép** giữa parent/child?
4. Bàn phím mở làm thay đổi chiều cao khả dụng ra sao, ScrollView có thể cuộn tới nút Lưu không?
5. Khi thiết bị xoay hoặc chuyển multi-window, những giới hạn cũ còn đúng không?

**Không sao chép một công thức WindowInsets từ API cũ vào mọi bản Android.** Với AndroidX, kiểm tra các API WindowInsetsCompat, ViewCompat và hướng dẫn edge-to-edge theo SDK/targetSdk đang dùng, sau đó thử trên máy thật.

### 12.3. strings.xml và bản địa hóa

Các nhãn UI nên dùng **string resource** để hỗ trợ đa ngôn ngữ và giữ nội dung nhất quán:

~~~xml
<string name="sync_pending_message">Có %1$d biên bản chờ đồng bộ</string>
~~~

Trong Kotlin:

~~~kotlin
binding.statusText.text = getString(
    R.string.sync_pending_message,
    pendingCount
)
~~~

Đoạn Kotlin trên giả định code đang ở Fragment/Activity có phương thức **getString** và biến pendingCount phù hợp. Với ngôn ngữ có quy tắc số nhiều khác nhau, nên xem xét **plurals resources** thay vì nối số và chuỗi một cách thủ công. Không hardcode thông điệp lỗi bằng tiếng Việt trong ViewModel nếu sản phẩm cần bản địa hóa rõ ràng; cân nhắc dùng mã lỗi/UI text model và chuyển thành resource tại lớp UI.

### 12.4. Accessibility: control phải có tên và trạng thái

- **EditText** nên có nhãn rõ, hint hợp lý và báo lỗi mà TalkBack có thể nhận biết. Với Material TextInputLayout, có thể dùng label/error/helperText.
- **ImageButton** chỉ có biểu tượng phải có contentDescription thể hiện hành động, ví dụ “Chụp ảnh minh chứng”, không phải “camera icon”.
- **CheckBox/Switch** nên có tên đủ nghĩa và biểu diễn trạng thái checked rõ; đừng dùng màu một mình để phân biệt.
- **RecyclerView row** clickable cần có vùng chạm đủ lớn, semantics/click action phù hợp và thứ tự focus hợp lý.
- **Text** hỗ trợ font scaling, tương phản đủ, không bị cắt hết khi tăng cỡ chữ.
- Trạng thái **Đang lưu → Đã lưu/Lỗi** cần được thông báo hợp lý qua UI, không spam screen reader khi state đổi liên tục.

Ví dụ layout:

~~~xml
<ImageButton
    android:id="@+id/addPhotoButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:src="@drawable/ic_camera"
    android:contentDescription="@string/add_photo_description" />
~~~

Đây là ví dụ **độc lập**: cần có drawable **ic_camera** và string **add_photo_description** trong dự án. Kích thước 48dp là một mốc tối thiểu tham khảo thường gặp cho vùng chạm; cần kiểm tra yêu cầu thiết kế và không bỏ qua padding/cỡ thực của icon. TalkBack và kích thước chạm nên được thử trên thiết bị, không chỉ qua ảnh chụp màn hình.

### 12.5. Kích thước và tư duy responsive

Một layout truyền thống không tự tương thích với tablet vì dùng match_parent. Khi biên bản có phần danh sách và chi tiết:

- Màn hình hẹp có thể điều hướng **danh sách → chi tiết**.
- Cửa sổ rộng có thể bố trí hai panel qua **layout variants, fragments hoặc adaptive navigation**.
- Thiết bị gập/multi-window có thể đổi vùng khả dụng trong lúc app chạy; tránh phân biệt chỉ bằng model máy.
- Khi hỗ trợ nhiều kích thước, phải kiểm thử **state** có được giữ đúng qua recreation và navigation, không chỉ xem layout không vỡ.

Với iOS, khái niệm tương tự là UIKit Auto Layout/safe area, nhưng View Binding của Android **không phải cùng công cụ** với IBOutlet/Storyboard ở iOS. Mỗi nền tảng có API và lifecycle riêng dù cả hai đều sử dụng mô hình Views.

## 13. Debugging và memory leak liên quan View Binding

### 13.1. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| **Unresolved reference: ...Binding** | Chưa bật View Binding ở module, tên layout khác, Gradle chưa sinh code hoặc XML lỗi. | Kiểm tra buildFeatures, tên file, build output, resource errors. |
| **Unresolved reference: saveButton** | XML thiếu ID hoặc thuộc binding của layout khác. | Mở XML đúng module/biến thể và generated binding. |
| **IllegalStateException trong Fragment khi callback tới** | Truy cập binding sau onDestroyView. | Log lifecycle, trace callback, kiểm tra viewLifecycleOwner/cancellation. |
| **Leak một Fragment view cũ** | Fragment giữ _binding, adapter, listener hoặc callback bên ngoài view lifecycle. | LeakCanary/Memory Profiler và đường tham chiếu GC root. |
| **Nút bấm hai lần gửi hai request** | Click lặp, listener đăng ký trùng, render state phát side effect. | Log event/request IDs và số subscription. |
| **Một row RecyclerView hiển thị sai dữ liệu** | Binding không reset đủ trạng thái khi recycle, list bị mutate, ID không ổn định. | Scroll nhanh, thay đổi filter/sort, kiểm tra onBind. |
| **Form mất text khi xoay máy** | Chỉ giữ giá trị ở View cũ mà không có state restoration theo đặc tả. | Activity recreation, ViewModel/SavedStateHandle/saved instance state. |
| **View không nhận click** | View bị che, disabled, sai root layout, touch target quá nhỏ hoặc overlay chặn. | Layout Inspector, bounds, listener và tree hiện tại. |
| **UI không làm mới sau lưu offline** | Observer không collect ở trạng thái phù hợp hoặc repository không phát state sau commit. | Log DB/Flow, lifecycle logs và render. |
| **Hình chụp biến mất sau restart** | Chỉ giữ URI tạm/Bitmap trong RAM, chưa copy/quản lý quyền. | Kiểm tra storage và quyền URI sau process restart. |

### 13.2. View Binding giữ tham chiếu tới cây View thật

Sơ đồ đường leak:

~~~mermaid
flowchart LR
    GC["GC root: service/singleton còn sống"] --> CB["Listener hoặc coroutine"]
    CB --> F["Fragment đã rời màn hình"]
    F --> B["Binding cũ không được null"]
    B --> V["Cây View/Activity Context cũ"]
    V --> IMG["Bitmap / resources"]
~~~

Sau khi Fragment gọi onDestroyView, nó cần bỏ binding và bất kỳ adapter/listener nào đang giữ view không cần thiết. Đối với callback bất đồng bộ, kiểm tra lifecycle trước khi định cập nhật UI hoặc cho ViewModel/repository giữ trạng thái rồi để view mới tự render lại.

**Không mặc định mọi đối tượng còn trong heap là leak.** Garbage Collector có thể chưa chạy, thư viện có cache hợp lệ, và RecyclerView giữ một số ViewHolder để tái sử dụng. Dùng **retained heap/reference chain** và lặp kịch bản mở/đóng mới xác định liệu tài nguyên còn bị giữ ngoài lifetime mong muốn.

### 13.3. Công cụ chẩn đoán

| Công cụ | Dùng khi | Dữ kiện cần thu |
| --- | --- | --- |
| **Android Studio Logcat** | Theo callback lifecycle, listener và request. | instance ID, thời gian, event/request ID; không log dữ liệu nhạy cảm. |
| **Layout Inspector** | View thiếu, sai bounds, overlay, constraint hoặc tương tác. | Cây View, thuộc tính/visibility, layout bounds và thứ tự hiển thị. |
| **Memory Profiler** | RAM tăng sau nhiều lần mở/đóng form hoặc camera. | Allocations, heap dump, retained objects/reference paths. |
| **LeakCanary** | Nghi Activity/Fragment/view bị giữ sau lifecycle. | Leak trace từ GC root tới object đáng lẽ được giải phóng. |
| **Network Inspector/server logs** | Gửi trùng hoặc event callback khó phân loại. | requestId, reportID/version, retry attempt và response. |
| **Room/database inspection phù hợp** | Lưu/khôi phục offline không đúng. | Bản ghi đã commit, ảnh/URI, trạng thái pending/synced. |

Khi ghi log:

~~~kotlin
Log.d(
    "ReportEditor",
    "onSaveClicked reportId=" + reportId +
        " instance=" + System.identityHashCode(this)
)
~~~

Đoạn minh họa giả định có biến **reportId** và code nằm trong một component. **identityHashCode** chỉ là nhãn hỗ trợ phân biệt instance, không phải ID bền vững hay không thể trùng. Không ghi access token, ảnh khách hàng, nội dung ghi chú hoặc ID cá nhân nhạy cảm vào Logcat.

### 13.4. Thực nghiệm mở/đóng màn hình

Một kịch bản gợi ý:

1. Chạy bản Debug, ghi baseline memory sau khi ứng dụng ổn định.
2. Mở và đóng ReportEditorFragment **10 vòng** trong cùng điều kiện thiết bị.
3. Theo dõi số lần **onCreateView/onDestroyView**, số listener/collector và các callback đang hoạt động.
4. Thu heap dump hoặc dùng LeakCanary trong môi trường debug.
5. Xác định có bao nhiêu instance Fragment/view cũ được giữ, do **đường tham chiếu nào**.
6. Sửa từng nguyên nhân: null binding, hủy listener, điều chỉnh coroutine scope, adapter reference.
7. Lặp lại cùng phép thử; so sánh số retained objects và khả năng tiếp tục dùng UI.

**Một lần RAM tăng không chứng minh leak**; runtime có cache, heap pool và hoạt động GC. Chỉ kết luận khi có evidence phù hợp về object sống quá lifetime và tác động thực.

## 14. Kiểm thử giao diện Views, binding và luồng nghiệp vụ

Không phải mọi lỗi đều cần instrumented test; cũng không phải unit test của validation đủ để chứng minh form thật dùng được. Hãy đặt kiểm thử vào lớp phù hợp:

| Loại kiểm thử | Phù hợp nhất với | Điều còn thiếu |
| --- | --- | --- |
| **Unit test Kotlin/JVM** | Validation thuần túy, chuyển đổi UI state, logic ViewModel khi đã cô lập dependency. | Không xác minh XML layout, bàn phím hay cây View Android thực. |
| **Espresso instrumented UI test** | Tìm View theo ID, nhập text, click, assert text/error, điều hướng form. | Không chứng minh server đã nhận khi repository là fake. |
| **ActivityScenario/FragmentScenario** | Tạo hoặc recreate component, kiểm tra tương tác với lifecycle. | Không đồng nhất với process death thật hoặc force stop. |
| **Integration với Room/server giả lập** | Lưu biên bản, retry, idempotency, khôi phục dữ liệu. | Một test với fake backend không chứng minh mọi điều kiện mạng ngoài đời. |
| **Thiết bị thật và trợ năng** | Quyền camera, ảnh, bàn phím, TalkBack, đa cửa sổ, memory, background restrictions. | Không đảm bảo mọi thiết bị nếu chỉ thử một model. |

### 14.1. Unit test validation không cần Android

Mã ở mục 6 có thể được test độc lập:

~~~kotlin
import org.junit.Assert.*
import org.junit.Test

class ReportValidationTest {
    @Test
    fun blankCodeIsRejected() {
        val result = validateReport(
            ReportDraftInput(
                deviceCode = "  ",
                note = "Đã kiểm tra thiết bị",
                urgent = false
            )
        )

        assertFalse(result.isValid)
        assertNotNull(result.deviceCodeError)
    }

    @Test
    fun validInputIsAccepted() {
        val result = validateReport(
            ReportDraftInput(
                deviceCode = "A-17",
                note = "Đã kiểm tra van",
                urgent = true
            )
        )

        assertTrue(result.isValid)
        assertNull(result.deviceCodeError)
        assertNull(result.noteError)
    }
}
~~~

Hai test chứng minh **quy tắc validation giả định** hoạt động, không chứng minh giao diện đã hiển thị đúng lỗi hoặc database có ghi biên bản. Khi quy tắc domain phức tạp hơn, nên kiểm tra cả ranh giới độ dài, ký tự Unicode, khoảng trắng và những dữ liệu không hợp lệ theo hợp đồng nghiệp vụ.

### 14.2. Espresso kiểm tra tương tác XML View

Espresso cung cấp các thao tác như **onView, withId, perform, typeText, click, matches** để tự động thao tác với View. Ví dụ khung kiểm thử:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class ReportEditorUiTest {

    @Test
    fun emptyFormShowsRequiredCodeError() {
        ActivityScenario.launch(ReportEditorTestActivity::class.java).use {
            onView(withId(R.id.saveButton))
                .perform(click())

            onView(withId(R.id.deviceCodeInput))
                .check(matches(hasErrorText("Cần nhập mã thiết bị")))
        }
    }
}
~~~

**Đây là test skeleton**: cần một **ReportEditorTestActivity** (test host) đặt đúng Fragment/UI đã thiết kế, gắn ViewModel với repository giả phù hợp và sử dụng các imports/dependencies của AndroidX Test/Espresso. Nếu UI sử dụng **TextInputLayout.error** thay vì EditText.error, matcher phải đổi theo cấu trúc thực; không cố giữ hasErrorText khi lỗi được hiển thị ở wrapper.

Khi kiểm thử kết quả từ coroutine/repository, dùng cơ chế **đồng bộ/idling** phù hợp để test chờ UI thật sự đạt trạng thái, không dùng **Thread.sleep(5000)** làm cách giải quyết chung. Với ActivityScenario, quản lý tài nguyên của scenario theo API tương ứng; **FragmentScenario** hữu ích để tái tạo Fragment và kiểm tra binding view được tạo lại khi phù hợp.

### 14.3. Kiểm thử lifecycle và process recreation

Một bộ test nên bao gồm:

- **ActivityScenario.recreate()**: sau khi nhập dữ liệu, tạo lại Activity; xác minh những trạng thái cần khôi phục theo đặc tả.
- **Fragment view recreation**: đi ra/vào Fragment hoặc dùng FragmentScenario theo kịch bản; xác minh không có binding cũ và không có nhiều collector đồng thời.
- **Process death**: thử trên emulator/thiết bị theo điều kiện nền tảng với app ở nền; sau khi mở lại, đọc được biên bản đã commit và ảnh.
- **Permission**: từ chối camera, cấp quyền, đổi trong Settings rồi quay lại; UI không crash và không hiển thị sai trạng thái.
- **RecyclerView**: thêm/xóa/sắp xếp item sau khi cuộn, bấm hàng cần chọn; assert đúng **reportID** chứ không chỉ vị trí.

**Force stop, Activity recreation và process death là những thí nghiệm khác nhau.** Đừng ghi “đã kiểm thử process death” nếu chỉ gọi recreate().

### 14.4. Ma trận thử trên thiết bị

| Mã | Kịch bản | Thao tác | Bằng chứng đạt |
| --- | --- | --- | --- |
| **V01** | Màn hình XML được inflate đúng. | Mở Activity/Fragment. | Các View ID cần thiết xuất hiện, không crash do binding sai. |
| **V02** | Input hợp lệ. | Nhập A-17 và ghi chú, bấm Lưu. | Event đi vào ViewModel; kết quả UI phản ánh đúng repository. |
| **V03** | Input thiếu mã thiết bị. | Để trống, bấm Lưu. | Hiển thị lỗi tại đúng trường, không gửi yêu cầu lưu. |
| **V04** | Hai lần nhấn liên tiếp. | Click Lưu nhanh hai lần. | Không commit/send trùng theo business rule; có log requestId. |
| **V05** | Fragment view bị hủy rồi tạo lại. | Điều hướng rời/đến Fragment. | Binding mới dùng đúng; observer/listener không tăng mỗi vòng. |
| **V06** | Xoay và thay đổi kích thước. | Xoay thiết bị, thử chế độ multi-window. | Form không vỡ; trạng thái được khôi phục theo chính sách. |
| **V07** | Bàn phím hiện. | Tập trung trường cuối, mở IME. | Nút Lưu vẫn có thể truy cập bằng cuộn/điều hướng. |
| **V08** | Danh sách đổi thứ tự. | Chèn R-103 vào đầu rồi click R-101. | Callback trả ID R-101, không phải vị trí cũ. |
| **V09** | Không có mạng. | Lưu biên bản cùng ảnh ở chế độ offline thực. | Có bản ghi/ảnh đã commit; UI hiển thị chờ đồng bộ. |
| **V10** | Khởi động lại sau lưu. | Thử process recreation có kiểm soát. | R-101 và ảnh còn có thể đọc lại. |
| **V11** | Mạng trở lại, server timeout. | Cho server ghi rồi giả lập response thất lạc. | Retry không tạo bản ghi trùng khi có idempotency hợp lệ. |
| **V12** | Quyền camera bị từ chối. | Từ chối rồi thử mở camera. | Có xử lý lỗi/giải thích phù hợp, không crash. |
| **V13** | TalkBack và font lớn. | Bật trợ năng, tăng font scale. | Label và trạng thái đọc được, nút có vùng chạm đủ. |
| **V14** | Kiểm tra leak. | Mở/đóng editor và danh sách 10 vòng. | Không giữ các Fragment view cũ ngoài lifetime mong muốn. |

Trước khi khẳng định PASS, ghi rõ **loại thiết bị, Android API level, phiên bản app, cách tạo điều kiện thử và bằng chứng**. Simulator có thể hỗ trợ nhiều trường hợp layout, nhưng camera, xử lý quyền, pin và hạn chế nền vẫn cần kiểm chứng trên phần cứng phù hợp.

## 15. Bài thực hành: form biên bản và danh sách offline

**Tình huống giả định:** Nhóm phát triển FieldNotes bằng Kotlin, có một màn hình danh sách và một màn hình sửa biên bản xây bằng **XML + View Binding**. Mỗi biên bản có **ID**, mã thiết bị, ghi chú, nhãn ưu tiên và trạng thái đồng bộ. Dữ liệu thử:

| ID | Thiết bị | Ghi chú | Trạng thái |
| --- | --- | --- | --- |
| **R-101** | **A-17** | Kiểm tra van | Chờ đồng bộ |
| **R-102** | **B-04** | Kiểm tra bơm | Đã đồng bộ |

Biên bản mới được lưu cục bộ và có thể đính kèm **hai ảnh thử nghiệm**; số ảnh và ID trong bài là dữ liệu minh họa, không có backend thực. Khi app không có mạng, phải tiếp tục cho phép **lưu trên thiết bị** nhưng không được báo **đã đồng bộ**.

### 15.1. Nhiệm vụ A — Cấu hình View Binding

Thực hiện trên một module Android đã có Kotlin, XML resources và các AndroidX dependencies phù hợp:

1. Bật **buildFeatures.viewBinding** trong Gradle của module.
2. Tạo layout **fragment_report_editor.xml** có deviceCodeInput, noteInput, urgentCheck, saveButton, statusText.
3. Tạo layout **item_report.xml** có reportTitle và reportStatus.
4. Build và xác minh lớp **FragmentReportEditorBinding** cùng **ItemReportBinding** được sinh.
5. Chỉ ra vì sao không cần viết thủ công findViewById cho các View đã có ID trong binding và trong trường hợp nào vẫn có thể cần truy cập View động.

**Bằng chứng:** ảnh chụp Project/Generated Binding trong IDE hoặc build log đúng; không gửi file log chứa thông tin bí mật.

### 15.2. Nhiệm vụ B — Xử lý tương tác

Trong ReportEditorFragment:

- Gắn click listener cho nút Lưu; thu **deviceCode, note, urgent**, gọi ViewModel/use case.
- Gắn TextWatcher cho mã thiết bị để cập nhật validation; giải thích cách tránh vòng **setText → TextWatcher → render**.
- Hiển thị lỗi nếu mã thiết bị rỗng hoặc dài quá 30 ký tự, ghi chú rỗng hoặc dài quá 1.000 ký tự (quy tắc giả định).
- Khi đang lưu, hiển thị tiến độ và tránh click lặp; sau lỗi giữ nguyên nội dung để người dùng thử lại.
- Khi repository cam kết, mới hiển thị **Đã lưu trên thiết bị — Chờ đồng bộ**.

**Không coi việc nút đã bị disable là chiến lược idempotency duy nhất.** Với dữ liệu gửi lên server, cần xét retry và response đến muộn.

### 15.3. Nhiệm vụ C — RecyclerView danh sách

Tạo **ReportAdapter** có ViewHolder giữ ItemReportBinding. Dùng **ListAdapter/DiffUtil** theo ID và hiển thị hai trạng thái:

- **R-101:** “Chờ đồng bộ”
- **R-102:** “Đã đồng bộ”

Thêm một item mới **R-103** vào đầu danh sách rồi click R-101. Chứng minh callback vẫn trả **R-101**, không dựa vào position cũ. Cuộn qua lại và xác minh các hàng được recycle **không giữ lại text/trạng thái của item trước**.

### 15.4. Nhiệm vụ D — Lifecycle và lưu bền vững

Giả sử người dùng đang sửa R-101 thì xoay điện thoại hoặc chuyển ứng dụng vào nền:

1. Xác định những field nên được giữ trong **UI state/ViewModel/SavedStateHandle**.
2. Xác định dữ liệu nào phải được commit trong **Room/tệp**, gồm ảnh, trạng thái hàng đợi và mã yêu cầu đồng bộ.
3. Thiết kế **viewLifecycleOwner.repeatOnLifecycle** để render StateFlow; **_binding = null trong onDestroyView**.
4. Mô tả lý do không dùng **onDestroyView/onStop** làm thời điểm duy nhất để lưu dữ liệu đã hứa an toàn.
5. Thử process recreation và xác nhận bản ghi đã lưu vẫn tồn tại; nêu phần chưa thử nếu chưa có thiết bị/tooling.

### 15.5. Nhiệm vụ E — Quyền và trợ năng

Thiết kế luồng người dùng bấm **Thêm ảnh**: chọn đúng Activity Result API, xin quyền chỉ khi camera API yêu cầu, xử lý từ chối và lưu URI/ảnh đủ bền vững. Bảo đảm người dùng vẫn có thể lưu biên bản khi tính năng ảnh không bắt buộc và quyền bị từ chối.

Kiểm tra:

- Input có nhãn dễ hiểu khi TalkBack hoạt động.
- ImageButton có contentDescription và vùng chạm đủ lớn.
- Bàn phím không che nút Lưu.
- Trạng thái sync có chữ, không dựa duy nhất vào màu.
- Font lớn, night mode, xoay màn hình và tablet không làm mất thông tin.

### 15.6. Nhiệm vụ F — Xây ma trận kiểm thử

Chọn tối thiểu **tám trường hợp** từ ma trận V01–V14 ở mục 14. Với mỗi trường hợp, ghi:

| Trường dữ liệu báo cáo | Nội dung cần nêu |
| --- | --- |
| **Điều kiện đầu vào** | Thiết bị/OS, trạng thái form, mạng, quyền. |
| **Thao tác** | Các bước tái hiện theo thứ tự. |
| **Kết quả kỳ vọng** | UI, database, requestId hoặc vòng đời được kiểm chứng. |
| **Bằng chứng** | Assertion UI test, dữ liệu Room, log đã ẩn thông tin, trace hoặc response giả lập. |
| **Kết quả thực** | PASS/FAIL/NOT RUN, không tự đánh dấu PASS khi chưa thực thi. |

Trong đó phải có ít nhất một test **lifecycle view**, một test **RecyclerView bị reorder**, một test **offline qua restart**, một test **permission bị từ chối**, và một test **trợ năng/font lớn**.

### 15.7. Gợi ý tự đối chiếu

Một thiết kế có cơ sở sẽ có **Activity/Fragment giữ binding trong đúng lifecycle**, form validation được tách thành hàm thuần túy, ViewModel xử lý event bất đồng bộ, repository chịu trách nhiệm cam kết dữ liệu, RecyclerView dùng ID ổn định và item binding riêng, còn UI hiển thị snapshot mới từ Flow/LiveData. Với Fragment, **binding không sống qua onDestroyView**; với dữ liệu quan trọng, **Room/tệp phải sống qua process death**. Không phát hành tính năng camera/offline chỉ dựa vào một screenshot UI đẹp.

## 16. Checklist và tài liệu tham khảo

### 16.1. Checklist triển khai

- [ ] View Binding bật ở **đúng module**, lớp binding khớp layout XML và ID.
- [ ] Activity dùng binding.root của **chính cây View đang hiển thị**.
- [ ] Fragment chỉ truy cập binding trong **view lifecycle** và đặt **_binding = null** khi onDestroyView.
- [ ] Không giữ binding, Activity, View hoặc Context giao diện trong ViewModel/singleton sống lâu.
- [ ] Click listener phát **ý định**; nghiệp vụ lưu/gửi do ViewModel/use case/repository quản lý.
- [ ] TextWatcher/checkbox/IME được xử lý rõ, không tạo vòng cập nhật khi render.
- [ ] Validation có thể unit test, lỗi hiển thị tại field, không gửi dữ liệu sai lên backend.
- [ ] UiState phân biệt **đang lưu, đã lưu cục bộ, thất bại, chờ đồng bộ, đã đồng bộ**.
- [ ] Flow/LiveData collector gắn với **viewLifecycleOwner** để không cập nhật View đã bị hủy.
- [ ] RecyclerView ViewHolder giữ binding item, bind đầy đủ nội dung và click theo **ID ổn định**.
- [ ] Layout variants/include/merge/ViewStub được dùng đúng; các ID và kiểu View phù hợp với generated binding.
- [ ] Form xử lý bàn phím, window insets, font scale, dark mode và nhiều kích thước màn hình.
- [ ] Chuỗi UI lấy từ resources phù hợp; control có nhãn và trải nghiệm TalkBack có thể dùng được.
- [ ] Quyền camera/ảnh chỉ được xin đúng API/tính năng, có luồng xử lý từ chối.
- [ ] Ảnh/biên bản/hàng đợi đã lưu là dữ liệu bền vững; không lưu trong binding hoặc Bundle lớn.
- [ ] Đồng bộ nền không phụ thuộc Activity/Fragment; retry có requestId/idempotency.
- [ ] Không có listener/coroutine/adapter giữ cây View cũ sau khi màn hình bị hủy.
- [ ] Đã unit test validation và test UI bằng Espresso, cùng kiểm thử trên thiết bị thật các phần cần phần cứng/lifecycle.
- [ ] Có kết quả readback/kiểm thử theo trạng thái thực; không tuyên bố đã chạy một phép thử chưa thực hiện.

### 16.2. Tài liệu chính thức

Các liên kết dưới đây nên được đối chiếu với **phiên bản Android Gradle Plugin, Kotlin, AndroidX và Android SDK** thực tế:

- [Android Developers – View Binding](https://developer.android.com/topic/libraries/view-binding) — cấu hình, generated binding và các trường hợp Activity/Fragment/include.
- [Android Developers – Build a responsive UI with ConstraintLayout](https://developer.android.com/develop/ui/views/layout/constraint-layout) — bố cục tương đối và constraints.
- [Android Developers – Android Views overview](https://developer.android.com/develop/ui/views) — nền tảng View, XML và các thành phần Android UI.
- [Android Developers – Fragments](https://developer.android.com/guide/fragments) và [Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle) — vòng đời Fragment/view lifecycle.
- [Android Developers – RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview) và [ListAdapter](https://developer.android.com/reference/androidx/recyclerview/widget/ListAdapter) — adapter, ViewHolder và cập nhật danh sách.
- [Android Developers – LiveData](https://developer.android.com/topic/libraries/architecture/livedata) và [StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — mô hình quan sát trạng thái.
- [Android Developers – Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — ViewModel/SavedStateHandle và khôi phục.
- [Android Developers – Activity Result APIs](https://developer.android.com/training/basics/intents/result) và [Request permissions](https://developer.android.com/training/permissions/requesting) — xử lý tương tác với API hệ thống.
- [Android Developers – App-specific storage](https://developer.android.com/training/data-storage/app-specific), [Room](https://developer.android.com/training/data-storage/room) và [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — lưu ngoại tuyến và công việc bền vững.
- [Android Developers – Accessibility](https://developer.android.com/guide/topics/ui/accessibility) — nhãn, focus, tương tác và trợ năng.
- [Android Developers – Espresso](https://developer.android.com/training/testing/espresso) và [Test your app](https://developer.android.com/training/testing) — UI/instrumentation test.
- [Android Developers – Memory Profiler](https://developer.android.com/studio/profile/memory-profiler) — chẩn đoán tham chiếu và tiêu thụ bộ nhớ.

**Ghi nhớ:** View Binding giúp mã Kotlin làm việc an toàn và rõ hơn với những View được khai báo trong XML, nhưng **không tự giải quyết lifecycle, state, persistence hay concurrency**. Một màn hình Android truyền thống đáng tin cần binding đúng vòng đời, listener không lặp, validation tách bạch, RecyclerView cập nhật theo dữ liệu, ViewModel/repository là nơi xử lý nghiệp vụ và các ca kiểm thử trên thiết bị. Khi ứng dụng phải lưu ngoại tuyến và đồng bộ nền, hãy để **storage và cơ chế nền tảng** bảo vệ dữ liệu thay vì đặt trách nhiệm đó lên cây View hiện tại.
