# Mở tài liệu qua ContentResolver thay vì suy đoán đường dẫn

Trong ứng dụng học tập Android, người học có thể chọn một tệp PDF bài giảng, tài liệu văn bản, bản ghi chú xuất từ ứng dụng khác hoặc tệp nằm trên dịch vụ lưu trữ đám mây. Sau khi người dùng chọn, hệ thống trả về một **URI** như `content://com.android.providers.downloads.documents/document/42`. Đây **không phải** lời hứa rằng tệp nằm tại `/storage/emulated/0/Download/42`, càng không phải đường dẫn mà ứng dụng có quyền mở bằng `File(uri.path)`.

Cách đúng là dùng **Storage Access Framework (SAF)** hoặc contract picker phù hợp để người dùng cấp quyền cho tài liệu cụ thể, sau đó đọc nội dung qua **`ContentResolver`**: `openInputStream()`, `openFileDescriptor()` hoặc các API truy vấn metadata. Nếu cần xử lý lâu dài, ứng dụng có thể giữ quyền URI theo điều kiện của hệ thống hoặc **sao chép an toàn** sang vùng lưu trữ riêng.

Bài này thuộc chương **Chia sẻ an toàn** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**, liên hệ với ViewModel, Room, đồng bộ offline qua WorkManager và việc bảo vệ nội dung ghi chú khi ứng dụng xử lý tài liệu từ nguồn bên ngoài.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **URI**, **đường dẫn tệp**, **ContentProvider** và **ContentResolver**.
2. Giải thích vì sao `content://` URI thường là một **định danh nội dung kèm quyền truy cập**, không phải tệp có path thông thường.
3. Chọn đúng contract: `OpenDocument`, `GetContent`, `CreateDocument` hoặc Photo Picker theo use case.
4. Dùng `rememberLauncherForActivityResult` trong Compose mà không tạo picker lại mỗi lần recomposition.
5. Đọc tài liệu bằng `ContentResolver.openInputStream(uri)` và đóng luồng bằng `use`.
6. Truy vấn tên hiển thị, kích thước và MIME với `OpenableColumns` / `getType()`, đồng thời hiểu chúng có thể thiếu hoặc không đáng tin.
7. Sử dụng `takePersistableUriPermission()` đúng trường hợp; không giả định mọi picker trả quyền bền vững.
8. Phân biệt quyền đọc tạm thời với việc **nhập bản sao** vào vùng app-private để dùng sau.
9. Xử lý tài liệu cloud, luồng không seek được, tệp bị di chuyển/xóa, provider crash và mất quyền.
10. Hạn chế dung lượng, bộ nhớ và định dạng để tránh đọc tệp khổng lồ hoặc nội dung nguy hiểm.
11. Mở PDF qua luồng hoặc file descriptor phù hợp, hiểu khi nào cần tạo bản sao để seek.
12. Thiết kế repository/UiState, thông báo lỗi và tác vụ WorkManager mà không truyền quyền sai.
13. Kiểm thử với URI thật, provider giả và các ca thu hồi quyền/cancel/offline.
14. Chia sẻ một tài liệu **ra ngoài** bằng FileProvider khi cần, không tiết lộ path app-private.
15. Nhận diện và thay thế những đoạn code dùng `getRealPathFromUri()` hoặc cột `_data`.

## 2. Tình huống: nhập PDF từ ứng dụng Files

Người học đang ở màn “Tài liệu học tập”, nhấn **Thêm tài liệu**, chọn tệp `kotlin-flow.pdf` bằng Android system picker. Tệp có thể nằm tại:

- Bộ nhớ của thiết bị.
- Nhà cung cấp DocumentsProvider trên thẻ SD.
- Ứng dụng lưu trữ đám mây.
- Một provider của ứng dụng khác có khả năng xuất tài liệu.
- Kho được quản lý bởi hệ thống mà app không thể tra path trực tiếp.

Kết quả picker là một URI:

~~~text
content://com.android.providers.downloads.documents/document/42
~~~

URI có cấu trúc:

~~~text
content://<authority>/<provider-defined-path>
          ^           ^
          Provider    Định danh do provider định nghĩa
~~~

Phần `document/42` là một định danh **opaque** thuộc provider. Không được suy luận “42 nghĩa là file số 42 trong Downloads”, hay tự nối path vào `/storage/emulated/0/Download/`.

### 2.1. Điều ứng dụng thực sự nhận được

Ứng dụng nhận **một tham chiếu tới tài nguyên** và **quyền truy cập URI theo phạm vi/hợp đồng của Intent**, không nhận một `java.io.File`. Tầng `ContentResolver` hỏi provider để mở luồng hoặc descriptor; provider tự quyết định cách cung cấp dữ liệu.

### 2.2. Vì sao cloud storage vẫn hoạt động?

Provider có thể tải nội dung từ server khi bạn gọi `openInputStream()`. Nếu bạn ép URI thành local path, path đó không tồn tại hoặc không thể đọc. Nếu bạn dùng ContentResolver, provider có thể trả dữ liệu theo stream, kể cả khi nó không có tệp cục bộ với path ổn định.

### 2.3. Vì sao phải nói về “chia sẻ an toàn”?

Picker cho người dùng chọn **đúng tài liệu** cần mở. Ứng dụng không đòi quyền quét toàn bộ kho lưu trữ chỉ để đọc một tệp. Quyền có thể được cấp theo URI và có thời hạn hoặc được duy trì có chủ đích. Đây là mô hình quyền tối thiểu và kiểm soát bởi người dùng.

## 3. URI, filesystem path và file descriptor không giống nhau

| Khái niệm | Ví dụ | Công dụng |
|---|---|---|
| `Uri` | `content://authority/document/id` | Định danh nội dung do provider quản lý |
| Local file path | `/data/user/0/.../files/a.pdf` | Đường dẫn tệp thực trong filesystem có quyền phù hợp |
| `ContentResolver` | `context.contentResolver` | Giao tiếp với ContentProvider theo URI |
| `InputStream` | `resolver.openInputStream(uri)` | Đọc tuần tự bytes |
| `ParcelFileDescriptor` | `resolver.openFileDescriptor(uri, "r")` | Truy cập descriptor được provider cấp |
| `DocumentsProvider` | Provider của hệ thống/cloud | Triển khai tài liệu, metadata và thao tác hỗ trợ |

Một URI không phải `File`; file descriptor cũng không đồng nghĩa “có path thật”. Provider có thể trả **pipe/socket** cho chế độ chỉ đọc.

### 3.1. File URI và content URI

`file:///...` biểu diễn một path, nhưng việc app có thể mở tệp còn phụ thuộc quyền filesystem, sandbox và phạm vi nguồn. `content://...` biểu diễn một tài nguyên được cấp bởi ContentProvider; không dùng cùng cách `File(uri.path)`.

SAF `ACTION_OPEN_DOCUMENT` trả tài liệu do `DocumentsProvider` quản lý qua `content://` URI.

### 3.2. Quyền URI là quyền đọc/ghi, không phải quyền sở hữu tài liệu

Ứng dụng có thể có quyền đọc một URI nhưng không được sửa hoặc xóa. Quyền cũng không mặc định cho toàn bộ thư mục cha. Nếu muốn duyệt cả cây thư mục, cần use case riêng `ACTION_OPEN_DOCUMENT_TREE` và tuân thủ giới hạn hệ điều hành; không nên đòi quyền rộng khi chỉ cần một PDF.

## 4. Hai anti-pattern phổ biến

### 4.1. Tạo File từ uri.path

~~~kotlin
// SAI với content:// URI:
val file = File(uri.path!!)
val bytes = file.readBytes()
~~~

Nếu URI là `content://.../document/42`, `uri.path` có thể là `/document/42` — **path logic của provider**, không phải tệp có thể mở. Đoạn trên dễ ném `FileNotFoundException`, và còn bỏ qua cơ chế cấp quyền URI.

### 4.2. Tìm “real path” bằng cột _data

~~~kotlin
// Không nên làm:
val projection = arrayOf("_data")
// query rồi dùng giá trị như một đường dẫn bắt buộc
~~~

Cột `_data` không phải hợp đồng bắt buộc cho mọi ContentProvider. Cloud provider không có local path để trả. Các phiên bản Android, scoped storage và cách triển khai provider có thể khiến workaround này lỗi, trả null hoặc trả path mà app không có quyền truy cập.

### 4.3. Bảng quyết định đúng

| Yêu cầu | Không nên | Nên |
|---|---|---|
| Đọc PDF đã chọn | `File(uri.path)` | `ContentResolver.openInputStream(uri)` |
| Đọc văn bản nhỏ | Resolve path bằng `_data` | Stream với limit và decoder phù hợp |
| Đọc tài liệu cloud | Chờ “path local” | Để provider cung cấp stream |
| Xem file lần sau | Lưu raw path do suy đoán | Persist grant hợp lệ **hoặc** copy app-private |
| Gửi file app-private cho app khác | `Uri.fromFile(file)` | FileProvider + URI permission |
| Cần seek/random access | Ép `uri.path` thành File | Kiểm tra descriptor hoặc copy sang file riêng |

## 5. Lựa chọn picker phù hợp

Không phải contract nào cũng có cùng quyền và mục đích.

| Hành động | Mục đích | Quyền và vòng đời |
|---|---|---|
| `ACTION_GET_CONTENT` / `GetContent` | Nhập/chọn nội dung dùng ngắn hạn | Thường grant tạm; **không mặc định persistable** |
| `ACTION_OPEN_DOCUMENT` / `OpenDocument` | Mở tài liệu từ SAF, có thể cần truy cập lại | Có cơ chế **take persistable grant** khi được cấp |
| `ACTION_CREATE_DOCUMENT` / `CreateDocument` | Để người dùng chọn nơi tạo tài liệu mới | URI đích do provider quản lý |
| `ACTION_OPEN_DOCUMENT_TREE` | Chọn một cây tài liệu cho thao tác nhiều file | Quyền rộng hơn, cần có lý do rõ |
| Photo Picker | Người dùng chọn ảnh/video | Ưu tiên cho use case media; semantics riêng |

Nếu người học chỉ muốn nhập văn bản vào Room và sau đó không cần chạm lại tệp gốc, `GetContent` có thể đủ nếu app đọc/copy ngay khi có quyền. Nếu muốn người học “mở lại file PDF đã liên kết” sau reboot, dùng `OpenDocument` và lưu quyền bền vững khi cần.

### 5.1. SAF không yêu cầu xin toàn bộ quyền đọc storage

Khi dùng SAF đúng cách để người dùng tự chọn tài liệu, ứng dụng thường **không cần** `READ_EXTERNAL_STORAGE`, `READ_MEDIA_IMAGES` hoặc quyền truy cập toàn bộ tệp chỉ để mở tài liệu đó.

Không xin `MANAGE_EXTERNAL_STORAGE` chỉ vì một PDF cần import. Đây là quyền rất rộng, bị quản lý chặt và không tương xứng với nhu cầu mở một tài liệu được người dùng chọn.

### 5.2. ACTION_OPEN_DOCUMENT_TREE không phải mặc định tốt hơn

Nếu chỉ cần đọc một ghi chú, yêu cầu chọn nguyên thư mục làm tăng phạm vi truy cập. Với Android 11+ còn có những giới hạn thư mục được chọn, ví dụ các khu vực đặc biệt của hệ thống. Hãy dùng **least privilege**: chọn một file khi chỉ cần một file.

### 5.3. Chọn ảnh/video thì sao?

Android khuyến nghị Photo Picker cho nhiều tình huống chọn ảnh/video vì cung cấp trải nghiệm và quyền phù hợp với media. Nó không thay thế SAF khi người học muốn chọn PDF, TXT, ZIP tài liệu hoặc một loại file khác.

## 6. Mở tài liệu từ Jetpack Compose

Dùng `ActivityResultContracts.OpenDocument` để hiện bộ chọn do hệ thống cung cấp:

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PickLearningDocument(
    onDocumentSelected: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            onDocumentSelected(uri)
        }
    }

    Button(
        onClick = {
            launcher.launch(
                arrayOf(
                    "application/pdf",
                    "text/plain"
                )
            )
        }
    ) {
        Text("Chọn PDF hoặc TXT")
    }
}
~~~

Snippet giả định đã import `android.net.Uri`; `onDocumentSelected` cần chuyển URI tới tầng xử lý có lifecycle và I/O phù hợp. `rememberLauncherForActivityResult` đăng ký contract theo composition, không gọi launcher ngay trong body Composable mỗi lần recomposition.

### 6.1. Khi user bấm Hủy

Callback có thể nhận `null`. Không tạo tài liệu rỗng hay báo lỗi “Không tìm thấy tệp” như thể app đã truy cập provider. Hủy là một hành động người dùng hợp lệ, UI có thể trở lại trạng thái bình thường.

### 6.2. Không coi MIME filter là bộ kiểm tra bảo mật

`launcher.launch(arrayOf("application/pdf", "text/plain"))` giúp picker lọc những loại có nhãn MIME phù hợp, nhưng provider có thể báo MIME sai hoặc dữ liệu không đúng định dạng. Tầng import vẫn phải xác minh file theo parser/định dạng và giới hạn kích thước.

### 6.3. Không yêu cầu quyền lúc nhấn nút theo kiểu cũ

Với SAF picker, người dùng chủ động chọn tài liệu, hệ thống cấp URI grant tương ứng. Không phải gọi runtime permission xin truy cập toàn storage như bước bắt buộc trước OpenDocument.

## 7. Luồng UI, ViewModel và Repository

Chia trách nhiệm:

~~~mermaid
flowchart TD
    UI["Compose: nút Chọn tài liệu"] --> Picker["OpenDocument picker"]
    Picker -->|Uri?| VM["ViewModel.onDocumentSelected(uri)"]
    VM --> Repo["DocumentImportRepository"]
    Repo --> Resolver["ContentResolver"]
    Resolver --> Provider["DocumentsProvider / cloud"]
    Repo --> Storage["Room + app-private storage"]
    Storage --> State["StateFlow UI"]
    State --> UI
    Repo --> Queue["Outbox/WorkManager nếu cần sync"]
~~~

**Compose** chịu trách nhiệm kích hoạt picker và trình bày trạng thái. **ViewModel** quản lý yêu cầu import và lifecycle coroutine. **Repository** quản lý quyền URI, metadata, luồng đọc, kiểm tra dữ liệu và lưu cục bộ. **WorkManager** chỉ dùng khi việc nền phải tiếp tục độc lập với màn hình.

### 7.1. Không đọc stream trong Composable

Sai:

~~~kotlin
@Composable
fun WrongPreview(uri: Uri, resolver: ContentResolver) {
    val text = resolver.openInputStream(uri)
        ?.bufferedReader()
        ?.readText()
    Text(text ?: "Không đọc được")
}
~~~

Đoạn này mở I/O ở đường render, có thể chạy lại khi recomposition, chặn UI, làm rò resource và đọc toàn bộ file không giới hạn.

### 7.2. Hướng đúng: callback -> ViewModel -> suspend repository

~~~kotlin
class ImportDocumentViewModel(
    private val repository: DocumentImportRepository
) : ViewModel() {

    private val _state =
        MutableStateFlow<ImportUiState>(ImportUiState.Idle)

    val state: StateFlow<ImportUiState> =
        _state.asStateFlow()

    fun onDocumentSelected(uri: Uri) {
        viewModelScope.launch {
            _state.value = ImportUiState.Importing
            _state.value = repository.import(uri)
        }
    }
}

sealed interface ImportUiState {
    data object Idle : ImportUiState
    data object Importing : ImportUiState

    data class Imported(
        val title: String
    ) : ImportUiState

    data class Failed(
        val message: String
    ) : ImportUiState
}
~~~

`DocumentImportRepository` là interface/class do ứng dụng triển khai; import Kotlin Flow, coroutines và ViewModel tương ứng. Không cho UI giữ raw bytes hoặc toàn bộ PDF trong `rememberSaveable`. Nếu process bị hủy, ViewModel sẽ mất nhưng nội dung đã commit trong Room/app-private vẫn còn; trạng thái Importing dở dang cần recovery theo chính sách.

### 7.3. Compose collect state theo lifecycle

~~~kotlin
@Composable
fun ImportDocumentRoute(
    viewModel: ImportDocumentViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Column {
        PickLearningDocument(
            onDocumentSelected = viewModel::onDocumentSelected
        )

        when (val current = state) {
            ImportUiState.Idle ->
                Text("Chưa chọn tài liệu")

            ImportUiState.Importing ->
                CircularProgressIndicator()

            is ImportUiState.Imported ->
                Text("Đã nhập: " + current.title)

            is ImportUiState.Failed ->
                Text(current.message)
        }
    }
}
~~~

Đây là các snippet ghép theo kiến trúc mẫu; cần imports Material3/Compose và dependencies `lifecycle-runtime-compose`. Thành phần UI hiển thị **“Đã nhập” chỉ sau khi repository hoàn thành lưu cục bộ**, không dựa vào việc picker vừa trả URI.

## 8. Đọc bytes bằng ContentResolver.openInputStream()

Cốt lõi khi nhận content URI:

~~~kotlin
suspend fun readFirstBytes(
    resolver: ContentResolver,
    uri: Uri,
    maximum: Int = 4_096
): ByteArray = withContext(Dispatchers.IO) {
    require(uri.scheme == ContentResolver.SCHEME_CONTENT) {
        "Cần content:// URI từ picker"
    }

    val input = resolver.openInputStream(uri)
        ?: throw FileNotFoundException(
            "Provider không cung cấp stream"
        )

    input.use { stream ->
        val buffer = ByteArray(maximum.coerceIn(1, 64 * 1024))
        val count = stream.read(buffer)
        if (count <= 0) byteArrayOf()
        else buffer.copyOf(count)
    }
}
~~~

`openInputStream` có thể trả `null` nếu provider vừa crash, có thể ném `FileNotFoundException` và I/O có thể lỗi giữa chừng. Code trên chỉ đọc **một lần** vào buffer để minh họa; InputStream có thể trả ít bytes hơn yêu cầu, nên không dùng nó để bảo đảm đã đọc chính xác N bytes. Để đọc toàn bộ tài liệu cần vòng lặp hoặc `copyTo` có giới hạn.

### 8.1. Vì sao dùng Dispatchers.IO?

Đọc provider có thể liên quan I/O đĩa, Binder IPC hoặc tải file cloud. Không thực hiện trực tiếp trên main thread; dùng `withContext(Dispatchers.IO)` và cho phép coroutine cancellation ở các điểm thích hợp.

### 8.2. Vì sao cần .use?

`InputStream` có thể giữ file descriptor, pipe hoặc kết nối tới provider. `use` đóng stream kể cả khi parser ném exception. Nếu không đóng, app có thể cạn descriptor hoặc giữ tài nguyên provider sau khi người học rời màn.

### 8.3. Không đọc file tùy ý vào ByteArray không giới hạn

Hạn chế dùng:

~~~kotlin
val bytes = resolver.openInputStream(uri)!!.readBytes()
~~~

Đây là **anti-pattern** cho file người dùng chọn: không kiểm tra null, không đóng stream, và có thể đưa file nhiều GB vào RAM. Dùng buffer, giới hạn byte và sao chép vào file riêng hoặc xử lý theo luồng.

## 9. Sao chép an toàn vào vùng app-private với giới hạn dung lượng

Nếu ứng dụng cần nhập PDF để mở offline và cho WorkManager xử lý về sau, một chiến lược tốt là **sao chép nội dung thành tệp app-private** trong lúc còn URI grant. Không dùng tên file do provider trả làm path lưu trực tiếp.

Ví dụ hàm Kotlin đủ hiện thực hóa nguyên tắc:

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID

suspend fun copyPickedDocument(
    resolver: ContentResolver,
    uri: Uri,
    destinationDir: File,
    maxBytes: Long = 20L * 1024 * 1024
): File = withContext(Dispatchers.IO) {
    require(uri.scheme == ContentResolver.SCHEME_CONTENT) {
        "Chỉ nhận content URI trong luồng import này"
    }
    require(maxBytes > 0L)

    check(destinationDir.isDirectory || destinationDir.mkdirs())

    // Không dùng DISPLAY_NAME làm path.
    val target = File(destinationDir, UUID.randomUUID().toString())
    val input = resolver.openInputStream(uri)
        ?: throw FileNotFoundException("Không mở được tài liệu")

    try {
        input.use { source ->
            FileOutputStream(target).use { output ->
                val buffer = ByteArray(16 * 1024)
                var copied = 0L

                while (true) {
                    currentCoroutineContext().ensureActive()
                    val n = source.read(buffer)
                    if (n == -1) break
                    if (n == 0) throw IOException(
                        "Provider trả stream bất thường"
                    )

                    copied += n
                    if (copied > maxBytes) {
                        throw IOException(
                            "Tài liệu vượt giới hạn import"
                        )
                    }

                    output.write(buffer, 0, n)
                }
                output.fd.sync()
            }
        }
        target
    } catch (failure: Exception) {
        target.delete() // Không giữ bản sao chưa hoàn tất.
        throw failure
    }
}
~~~

Đây là **ví dụ thao tác file cơ bản**: ứng dụng thật cần bảo vệ đường dẫn `destinationDir` là thư mục app-private được thiết lập từ `context.filesDir`, xử lý dọn dẹp khi process death, kiểm soát quota, phân tích định dạng và lưu metadata trong Room. Nếu có nhiều imports song song, tạo tên duy nhất; nếu đòi tính nguyên tử mạnh, ghi file tạm rồi commit/đổi tên và Room transaction theo cơ chế có thể recovery.

### 9.1. Chọn thư mục đích

Ví dụ:

~~~kotlin
val destinationDir = File(
    applicationContext.filesDir,
    "imported-documents"
)
~~~

Không ghi tệp vào thư mục shared storage chung chỉ để tạo path “dễ dùng”. Vùng `filesDir` là vùng riêng của app; nếu nội dung rất nhạy cảm, vẫn cần cân nhắc bảo vệ dữ liệu ở trạng thái lưu và chính sách backup.

### 9.2. Tại sao không dùng DISPLAY_NAME cho tên file hệ thống?

Một provider có thể báo tên như `../../secret.txt`, chứa dấu phân cách path hoặc chuỗi rất dài. Tên hiển thị dùng cho UI sau khi làm sạch, **không dùng trực tiếp tạo File(destinationDir, displayName)** để tránh path traversal, ghi đè file hoặc lỗi filesystem.

### 9.3. Khi nào copy không phải lựa chọn tốt?

Nếu file cực lớn, người học muốn sửa trực tiếp tài liệu gốc hoặc ứng dụng chỉ cần preview tạm, copy có thể tiêu tốn dung lượng và pin. Khi đó có thể làm việc trực tiếp qua URI khi còn grant, hoặc lấy quyền persistable phù hợp nếu cần mở lại lâu dài.

### 9.4. Giới hạn không chỉ dựa vào metadata

`OpenableColumns.SIZE` có thể null, 0 không chính xác hoặc khác số bytes đọc được. Dù đã kiểm tra metadata kích thước, **vẫn phải giới hạn bytes thực đọc** như vòng lặp trên.

## 10. Truy vấn tên và kích thước bằng OpenableColumns

Tên, kích thước có thể hữu ích cho màn xác nhận import:

~~~kotlin
data class PickedDocumentInfo(
    val displayName: String?,
    val sizeBytes: Long?,
    val mimeType: String?
)

suspend fun getPickedDocumentInfo(
    resolver: ContentResolver,
    uri: Uri
): PickedDocumentInfo = withContext(Dispatchers.IO) {
    val projection = arrayOf(
        OpenableColumns.DISPLAY_NAME,
        OpenableColumns.SIZE
    )

    var displayName: String? = null
    var size: Long? = null

    resolver.query(
        uri, projection, null, null, null
    )?.use { cursor ->
        if (cursor.moveToFirst()) {
            val nameIndex = cursor.getColumnIndex(
                OpenableColumns.DISPLAY_NAME
            )
            if (nameIndex >= 0 && !cursor.isNull(nameIndex)) {
                displayName = cursor.getString(nameIndex)
            }

            val sizeIndex = cursor.getColumnIndex(
                OpenableColumns.SIZE
            )
            if (sizeIndex >= 0 && !cursor.isNull(sizeIndex)) {
                size = cursor.getLong(sizeIndex)
            }
        }
    }

    PickedDocumentInfo(
        displayName = displayName,
        sizeBytes = size,
        mimeType = resolver.getType(uri)
    )
}
~~~

Cần imports `android.provider.OpenableColumns`, `ContentResolver` và coroutines. Provider không bắt buộc cung cấp mọi cột. Cursor có thể null/rỗng, SIZE có thể null hoặc không xác định, tên có thể không phù hợp làm tên filesystem.

### 10.1. Không query cột _data để truy cập file

`OpenableColumns.DISPLAY_NAME` và `SIZE` là metadata phục vụ hiển thị/đánh giá; chúng **không** chuyển URI thành path có thể mở. Đọc bytes vẫn qua ContentResolver.

### 10.2. MIME type có thể thiếu hoặc sai

`resolver.getType(uri)` có thể trả null, kiểu tổng quát `application/octet-stream` hoặc dữ liệu do provider khai báo. Đừng xác định “đây chắc chắn là PDF an toàn” chỉ từ MIME hoặc extension `.pdf`.

### 10.3. Tên có thể đến từ nguồn không tin cậy

Đừng chèn tên vào SQL bằng nối chuỗi, dùng làm path tương đối, đưa thẳng vào HTML không escape hoặc log cùng thông tin người dùng. UI có thể rút gọn, làm sạch ký tự điều khiển và giới hạn số ký tự để tránh bố cục bị phá.

## 11. openInputStream, openFileDescriptor và openAssetFileDescriptor

Chọn API dựa vào nhu cầu **đọc bytes** hay **truy cập descriptor**.

| API | Nên dùng khi | Chú ý |
|---|---|---|
| `openInputStream(uri)` | Đọc tuần tự, nhập tài liệu, copy/parse | Stream có thể null/lỗi giữa chừng |
| `openFileDescriptor(uri, "r")` | API xử lý cần file descriptor | Descriptor có thể là pipe/socket, không seekable |
| `openAssetFileDescriptor(uri, "r")` | Provider cấp một phần của tài nguyên/offset-length | Cần tôn trọng start offset và length |
| `openOutputStream(uri, mode)` | Ghi vào URI có quyền write | Mode và truncation có thể khác giữa providers |
| `query(uri, projection, ...)` | Metadata | Không thay thế quyền đọc dữ liệu |

### 11.1. Ví dụ đọc ParcelFileDescriptor

~~~kotlin
suspend fun readViaDescriptor(
    resolver: ContentResolver,
    uri: Uri
): Long = withContext(Dispatchers.IO) {
    val pfd = resolver.openFileDescriptor(uri, "r")
        ?: throw FileNotFoundException(
            "Provider không mở descriptor"
        )

    pfd.use { descriptor ->
        FileInputStream(descriptor.fileDescriptor).use { input ->
            val buffer = ByteArray(8 * 1024)
            var count = 0L
            while (true) {
                currentCoroutineContext().ensureActive()
                val n = input.read(buffer)
                if (n == -1) break
                if (n <= 0) throw IOException("Đọc thất bại")
                count += n
            }
            count
        }
    }
}
~~~

Đoạn này **chỉ để minh họa** đọc từ descriptor; cần imports `java.io.FileInputStream` và các dependency. Một số provider không hỗ trợ mọi mode, hoặc chỉ trả một vùng nội dung thông qua asset file descriptor; API phù hợp phải được chọn theo contract/provider.

### 11.2. openFileDescriptor không bảo đảm seek()

Với mode `"r"`, provider có thể trả pipe. Nếu thư viện PDF hoặc parser yêu cầu random-access và tìm vị trí bất kỳ, descriptor dạng pipe sẽ không hoạt động.

Chiến lược an toàn: dùng `openInputStream()` copy có giới hạn vào file app-private, rồi mở descriptor của file riêng để đưa vào parser cần seek.

### 11.3. openOutputStream và quyền write

Nếu chọn tài liệu bằng OpenDocument, có thể có quyền đọc và/hoặc ghi theo grant; không mặc định mọi URI cho phép ghi. Khi dùng `openOutputStream(uri, "w")`, semantics truncate có thể khác giữa providers; nếu cần cắt nội dung cũ, xem mode `"wt"` và contract provider phù hợp. Không bao giờ tự ghi đè tài liệu người dùng chỉ vì đã đọc được.

## 12. PDF và parser cần random access

Một PDF thường cần truy cập ngẫu nhiên để đọc cấu trúc và render trang. Nếu provider trả stream không hỗ trợ seek, một thư viện như `PdfRenderer` có thể yêu cầu **seekable file descriptor**.

Ví dụ sau **giả định đã copy PDF vào app-private** bằng hàm import có giới hạn:

~~~kotlin
suspend fun countPdfPages(
    privatePdfFile: File
): Int = withContext(Dispatchers.IO) {
    val fd = ParcelFileDescriptor.open(
        privatePdfFile,
        ParcelFileDescriptor.MODE_READ_ONLY
    )
    fd.use { descriptor ->
        PdfRenderer(descriptor).use { pdf ->
            pdf.pageCount
        }
    }
}
~~~

Đây chỉ là minh họa cách mở một **file riêng có thể seek**; cần imports `android.graphics.pdf.PdfRenderer`, `android.os.ParcelFileDescriptor`, `File`, coroutines. Nếu PDF được mã hóa/malformed, việc parse có thể lỗi; xử lý exception và giải phóng resource. Không khẳng định có thể trích toàn bộ văn bản PDF bằng `InputStreamReader`.

### 12.1. Không dùng tên file để nhận diện PDF

Một tệp tên `report.pdf` có thể chứa dữ liệu không phải PDF. Tối thiểu nên kiểm tra type/định dạng theo parser thật, hạn chế kích thước, số trang hoặc tài nguyên xử lý theo nhu cầu.

### 12.2. Nếu chỉ muốn gửi file qua API

Không nhất thiết phải render PDF. Có thể stream với dung lượng giới hạn hoặc copy app-private rồi upload. Dù chọn cách nào cũng cần xử lý stream không tồn tại, provider offline và kết nối bị ngắt.

### 12.3. Không lưu bitmap trang PDF hàng trăm MB trong ViewModel

Render từng trang theo kích thước phù hợp, recycle/đóng trang và cache có giới hạn. Với Jetpack Compose, UI chỉ giữ trạng thái trang hiện tại; file/payload và cache raster nên nằm ở tầng dữ liệu/loader thích hợp.

## 13. Persistable URI permission: lúc nào cần?

Sau `ACTION_OPEN_DOCUMENT`, hệ thống có thể cấp quyền đọc/ghi URI và cho phép ứng dụng **take persistable permission** để tiếp tục mở tài liệu sau lần khởi động lại.

Ví dụ khi sử dụng OpenDocument và chỉ cần đọc:

~~~kotlin
fun persistReadAccessIfPossible(
    resolver: ContentResolver,
    uri: Uri
): Boolean = try {
    resolver.takePersistableUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
    true
} catch (failure: SecurityException) {
    false
}
~~~

Đoạn này giả định URI đến từ `ACTION_OPEN_DOCUMENT` có grant phù hợp, `android.content.Intent` đã import. Khi dùng API nhận **Intent kết quả đầy đủ**, chỉ yêu cầu các quyền read/write thực tế đã được cấp (mask từ Intent flags) và không đòi write nếu không cần. `takePersistableUriPermission` có thể ném `SecurityException` nếu không có persistable grant; không gọi bừa với URI từ `GetContent`.

### 13.1. Điều gì được “persist”?

Ứng dụng giữ quyền URI ở cấp Android package/UID để có thể mở lại tài liệu qua `ContentResolver` sau reboot, **không phải** biến URI thành path vĩnh viễn hoặc bảo đảm tài liệu không thay đổi.

### 13.2. Ngay cả persisted grant có thể mất tác dụng

Nếu người dùng xóa, di chuyển, đổi nhà cung cấp hoặc revoke quyền, lần mở sau vẫn có thể ném `FileNotFoundException`/`SecurityException`. Provider cloud cũng có thể offline, thay đổi credential hoặc hết phiên.

### 13.3. Không persist mọi URI nếu chỉ nhập một lần

Nếu ứng dụng copy ngay vào vùng riêng và không còn cần tệp gốc, giữ grant lâu dài làm tăng phạm vi quyền mà không có lợi. Chỉ persist nếu use case thật sự cần mở lại nguồn, ví dụ tài liệu liên kết bên ngoài được người dùng sửa qua nhiều lần.

### 13.4. Giải phóng quyền khi không còn cần

~~~kotlin
fun releaseReadAccess(
    resolver: ContentResolver,
    uri: Uri
) {
    resolver.releasePersistableUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
}
~~~

Hàm chỉ hợp lệ khi ứng dụng thực sự đang giữ grant tương ứng; có thể ném `SecurityException` nếu không. Nên phối hợp quản lý quyền theo owner/use case để không giải phóng grant vẫn cần bởi một tài liệu khác trong app.

## 14. Quyền persistable không thay thế thiết kế dữ liệu offline

Có hai chiến lược thường gặp:

| Chiến lược | Ưu điểm | Hạn chế |
|---|---|---|
| Giữ URI + persistable read grant | Không cần nhân bản file lớn; mở lại nguồn mới nhất | Provider có thể offline/xóa/move/revoke; nội dung nguồn có thể thay đổi |
| Copy sang app-private storage | Chủ động quản lý nội dung và xử lý WorkManager offline | Tốn dung lượng; cần policy cache, backup, xóa và cập nhật nguồn |
| Kết hợp cả hai | Có bản offline và liên kết nguồn | Cần rõ source-of-truth, conflict và dọn dẹp quyền |

### 14.1. Không coi URI string là dữ liệu có thể đọc mãi

Bạn có thể lưu `uri.toString()` trong Room, nhưng chuỗi đó chỉ là **định danh**. Nó không tự giữ grant. Nếu quyền đã hết hoặc bị thu hồi, parse URI rồi `openInputStream()` vẫn thất bại.

### 14.2. Quyền URI của app không tự phân biệt tài khoản A/B

Grant ở cấp ứng dụng, trong khi ứng dụng học tập có account A/B. Nếu A đã chọn một PDF, đăng nhập B không có nghĩa B được xem PDF đó. Metadata liên kết URI và bản sao local phải được **scope theo account**; backend vẫn phải kiểm tra quyền nếu upload/sync.

### 14.3. Nếu cần dùng file trong WorkManager nhiều giờ sau

Hai cách rõ nhất:

1. Với nguồn SAF: chỉ schedule sau khi đã take persistable grant thành công; Worker phải xác minh URI, account scope và vẫn xử lý trường hợp mở không được.
2. Với bản import: copy vào app-private ngay khi còn grant, commit metadata trong Room và chỉ truyền **documentId** vào WorkManager Data; Worker đọc file riêng qua repository.

Không giả định grant tạm từ `ACTION_GET_CONTENT` còn hiệu lực khi Worker chạy sau process death/reboot.

## 15. Khi cần đọc quyền từ Intent kết quả đầy đủ

`ActivityResultContracts.OpenDocument` giúp Compose nhận `Uri?`. Nhưng đôi khi ứng dụng muốn đọc **read/write grant flags** trong `Intent` kết quả để chỉ take những quyền được cấp. Khi đó có thể dùng `StartActivityForResult`.

~~~kotlin
@Composable
fun PickPdfWithGrantFlags(
    onPicked: (Uri, Int) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val data = result.data
            val uri = data?.data
            if (uri != null) {
                val grantMask =
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or
                    Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                val grantedFlags = data?.flags?.and(grantMask) ?: 0
                onPicked(uri, grantedFlags)
            }
        }
    }

    Button(
        onClick = {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/pdf"
            }
            launcher.launch(intent)
        }
    ) {
        Text("Mở PDF")
    }
}
~~~

Cần import `android.app.Activity`, `Intent`, `Uri` và các API Compose/Activity. Đoạn code vẫn dùng **ACTION_OPEN_DOCUMENT**, không đổi sang ACTION_GET_CONTENT để kỳ vọng quyền persistable.

### 15.1. Chỉ persist quyền thực sự đã được cấp

~~~kotlin
fun takeGrantedReadPermission(
    resolver: ContentResolver,
    uri: Uri,
    grantedFlags: Int
): Boolean {
    val read = Intent.FLAG_GRANT_READ_URI_PERMISSION
    if ((grantedFlags and read) == 0) return false

    return try {
        resolver.takePersistableUriPermission(uri, read)
        true
    } catch (_: SecurityException) {
        false
    }
}
~~~

Nếu có read flag nhưng URI không có **persistable grant**, `takePersistableUriPermission` vẫn có thể thất bại. Không mặc định mọi picker có khả năng lưu quyền qua reboot.

### 15.2. Nếu dùng OpenDocument chỉ trả Uri

Có thể thử take quyền chỉ đọc ngay trong callback sau picker:

~~~kotlin
val readFlag = Intent.FLAG_GRANT_READ_URI_PERMISSION
try {
    resolver.takePersistableUriPermission(uri, readFlag)
} catch (_: SecurityException) {
    // Có thể chuyển sang import một bản sao khi grant còn hiệu lực.
}
~~~

Đây là lựa chọn của ứng dụng. Chỉ làm khi URI thật sự đến từ OpenDocument và use case cần mở lại nguồn. Không tự đòi quyền write nếu không cần.

### 15.3. Quan sát persisted grants

~~~kotlin
val held = resolver.persistedUriPermissions
val stillHeld = held.any { permission ->
    permission.uri == uri &&
        permission.isReadPermission
}
~~~

`stillHeld=true` không bảo đảm file vẫn tồn tại hoặc cloud provider có thể cung cấp bytes. Mỗi lần mở lại vẫn phải xử lý lỗi.

## 16. ACTION_GET_CONTENT dùng cho nhập một lần

Nếu mục tiêu chỉ là lấy nội dung để lưu vào Room/app-private ngay, có thể dùng `GetContent`:

~~~kotlin
@Composable
fun PickTextOnce(
    onSelected: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) onSelected(uri)
    }

    Button(
        onClick = { launcher.launch("text/plain") }
    ) {
        Text("Nhập văn bản")
    }
}
~~~

Quyền từ GetContent thường là **grant tạm thời**, không mặc định cho phép persist. Đọc hoặc copy trong lúc còn quyền; không chỉ lưu `uri.toString()` rồi gửi URI này cho WorkManager chạy sau reboot.

### 16.1. Sai lầm khi chỉ lưu URI

~~~text
GetContent -> Lưu uri.toString() vào Room.
App bị hủy hoặc thiết bị reboot.
Worker chạy sau đó, parse URI string rồi openInputStream().
Có thể nhận SecurityException vì grant tạm đã hết.
~~~

Hướng đúng cho import dùng lâu dài:

~~~text
GetContent -> ContentResolver mở stream khi còn grant.
Copy bounded vào file app-private.
Room lưu documentId + tên file app tự quản lý.
WorkManager chỉ nhận documentId và đọc bản sao.
~~~

### 16.2. Nếu muốn liên kết bản gốc lâu dài

Dùng `OpenDocument` và persist grant khi hợp lệ. UX nên phân biệt “Nhập một bản sao” với “Liên kết tài liệu gốc”; liên kết phụ thuộc nguồn cung cấp, nên không bảo đảm offline nếu file chưa được copy.

## 17. Provider đám mây và mạng

Một tài liệu có thể xuất hiện trong system picker dù bytes của nó **chưa tồn tại trên bộ nhớ thiết bị**. Khi gọi `openInputStream`, provider có thể:

- Tải nội dung từ server.
- Trả cache cục bộ.
- Yêu cầu người dùng đăng nhập lại vào dịch vụ cloud.
- Ném lỗi mạng hoặc timeout.
- Trả metadata SIZE là null.
- Trả stream không hỗ trợ seek.

### 17.1. Persist quyền không đồng nghĩa cache bytes

Nếu người học chọn PDF từ provider cloud và app take read permission thành công, quyền đọc có thể tồn tại qua reboot; nhưng khi mạng mất, provider vẫn có thể không tải được nội dung.

Nếu cần đảm bảo **đọc offline**, hãy import/copy bản nội dung thành công vào vùng app-private khi provider còn cung cấp được bytes.

### 17.2. Không dùng path hack khi cloud lỗi

Không có đường dẫn cục bộ chung để đoán cho mọi cloud provider. Dùng ContentResolver và xử lý IOException/permission/availability thay vì thử ghép `/storage/emulated/0` hoặc query `_data`.

### 17.3. Phân loại tình huống lỗi

- Mạng/cloud tạm không sẵn: có thể retry khi điều kiện cho phép.
- URI grant bị thu hồi: người học cần chọn lại hoặc cấp lại quyền.
- Document đã bị xóa/di chuyển: phải chọn lại hoặc khôi phục nguồn.
- Định dạng sai: lỗi parser, không retry mạng vô hạn.
- Provider yêu cầu đăng nhập: xử lý auth của provider phù hợp; không suy tài khoản ứng dụng học tập đã hết hạn.

## 18. Phân loại lỗi khi mở URI

Một sealed type giúp UI phân biệt kết quả:

~~~kotlin
sealed interface OpenDocumentOutcome {
    data class Ready(
        val localDocumentId: String
    ) : OpenDocumentOutcome

    data object Cancelled : OpenDocumentOutcome
    data object AccessDenied : OpenDocumentOutcome
    data object NotFound : OpenDocumentOutcome
    data object ProviderUnavailable : OpenDocumentOutcome
    data object TooLarge : OpenDocumentOutcome
    data object UnsupportedFormat : OpenDocumentOutcome
}
~~~

Ở repository, `SecurityException` của URI khác với HTTP 401 khi gọi backend. Không tự logout tài khoản Android app vì một cloud ContentProvider không cấp quyền.

### 18.1. Không catch mọi Throwable rồi báo “file bị xóa”

~~~kotlin
// Sai:
try {
    resolver.openInputStream(uri)
} catch (failure: Throwable) {
    showMessage("Tệp không tồn tại")
}
~~~

Một `CancellationException` không phải FileNotFoundException. Một provider chậm hoặc mạng lỗi cũng không chứng minh file bị xóa. Hãy phân loại exception và để cancellation lan truyền.

### 18.2. Một helper đọc vài bytes có bắt lỗi rõ ràng

~~~kotlin
suspend fun inspectFirstBytes(
    resolver: ContentResolver,
    uri: Uri
): Result<ByteArray> = withContext(Dispatchers.IO) {
    try {
        val source = resolver.openInputStream(uri)
            ?: throw FileNotFoundException()
        source.use { input ->
            val buffer = ByteArray(16)
            val n = input.read(buffer)
            Result.success(
                if (n <= 0) byteArrayOf()
                else buffer.copyOf(n)
            )
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (denied: SecurityException) {
        Result.failure(denied)
    } catch (notFound: FileNotFoundException) {
        Result.failure(notFound)
    } catch (io: IOException) {
        Result.failure(io)
    }
}
~~~

`Result<ByteArray>` ở đây là Kotlin Result, không phải WorkManager Result. Helper chỉ đọc **một lần**, có thể nhận ít hơn 16 bytes; không dùng kết quả để chứng minh toàn file đã được đọc hoặc an toàn.

### 18.3. Thông báo gợi ý

| Kết quả | Thông báo |
|---|---|
| Picker cancelled | Không cần coi là lỗi |
| AccessDenied | “Không còn quyền đọc. Hãy chọn lại tài liệu.” |
| NotFound | “Tài liệu có thể đã bị xóa hoặc di chuyển.” |
| ProviderUnavailable | “Nguồn lưu trữ chưa sẵn sàng. Vui lòng thử lại.” |
| TooLarge | “Tài liệu vượt giới hạn nhập.” |
| UnsupportedFormat | “Định dạng tài liệu chưa được hỗ trợ.” |

Không hiển thị raw URI, filesystem path riêng tư hoặc exception nội bộ nếu chúng không giúp người học xử lý.

## 19. Bảo mật khi xử lý tài liệu từ nguồn ngoài

Một `content://` URI do system picker trả về không có nghĩa bytes bên trong đã an toàn. Provider có thể đưa:

- PDF lỗi làm parser tốn RAM/CPU.
- Tệp ZIP/DOCX giải nén lớn hơn nhiều lần dữ liệu nén.
- Tên file chứa `../`, ký tự điều khiển hoặc chuỗi quá dài.
- File mang extension `.txt` nhưng dữ liệu nhị phân.
- MIME khai báo không khớp nội dung.
- Metadata SIZE rất nhỏ nhưng stream thực rất lớn.
- HTML/script không phù hợp đưa trực tiếp vào WebView.

### 19.1. Luôn giới hạn bytes thực đọc

Đừng chỉ kiểm tra `OpenableColumns.SIZE` rồi gọi `readBytes()`. Metadata có thể thiếu/sai; vòng đọc phải dừng khi vượt giới hạn và dọn file tạm.

### 19.2. Parser xác định format thực tế

MIME từ `getType` và extension chỉ là **gợi ý**. Với PDF, dùng parser có kiểm soát; với ZIP/DOCX, hạn chế entry count, giải nén tổng cộng và chống zip-slip nếu có bước extract. Header PDF ban đầu đúng cũng không tự bảo đảm file an toàn.

### 19.3. Không đưa HTML thô vào WebView với quyền rộng

Nếu tài liệu do người dùng chọn chứa HTML, việc hiển thị bằng WebView bật JavaScript/bridge hoặc file access không kiểm soát có thể mở bề mặt tấn công. Với văn bản, nên dùng renderer text an toàn và escaping đúng; chỉ hỗ trợ định dạng cần thiết.

### 19.4. Không dùng tên file làm đường dẫn

Dù tên provider trả `../../note.txt` hay `lesson.pdf`, path app-private phải do **ứng dụng tạo**, ví dụ bằng UUID. Dùng DAO với tham số thay vì nối tên vào SQL. Giới hạn chiều dài hiển thị để bảo vệ bố cục UI.

### 19.5. URI có thể chứa dữ liệu nhạy cảm

URI có thể chứa ID của provider, document hoặc account. Hạn chế log raw URI, access token và toàn bộ metadata. Nếu cần telemetry, log mã lỗi, kích thước tổng hợp và ID không nhạy cảm đã được tạo riêng.

## 20. Đọc file văn bản theo luồng và charset

Với TXT, dùng `InputStreamReader` hoặc `BufferedReader`; nhưng cần giới hạn số byte/ký tự. Sau khi **đã copy bounded** thành file riêng:

~~~kotlin
suspend fun readImportedText(
    localFile: File,
    maxChars: Int = 200_000
): String = withContext(Dispatchers.IO) {
    require(maxChars > 0)

    localFile.bufferedReader(Charsets.UTF_8).use { reader ->
        val result = StringBuilder()
        val buffer = CharArray(4_096)

        while (true) {
            currentCoroutineContext().ensureActive()
            val n = reader.read(buffer)
            if (n == -1) break
            if (n == 0) throw IOException(
                "Reader không cung cấp dữ liệu"
            )
            if (result.length + n > maxChars) {
                throw IOException("Văn bản quá dài")
            }
            result.append(buffer, 0, n)
        }
        result.toString()
    }
}
~~~

Ví dụ chỉ hỗ trợ UTF-8; ứng dụng thật có thể cần BOM hoặc cho chọn encoding khi decode lỗi. Không hiểu `readText()` là lựa chọn an toàn với tệp văn bản dài nhiều trăm MB.

### 20.1. Không cần giữ toàn bộ văn bản trong RAM

Nếu định dạng hỗ trợ, đọc theo dòng, phân tích streaming hoặc import thành nhiều batch Room. Với Compose, tránh hiển thị một giant Text gồm hàng triệu ký tự; chia đoạn hoặc phân trang để bảo đảm hiệu năng.

### 20.2. CSV, JSON cũng cần giới hạn

Một file CSV hoặc JSON nhỏ vẫn có thể có hàng bị lỗi, độ sâu lồng quá lớn hoặc số bản ghi khổng lồ. Cần parser đúng format, giới hạn số records/size và xử lý thất bại mà không xóa bản nháp người dùng hiện có.

## 21. Lưu metadata trong Room theo tài khoản

Ứng dụng nhiều tài khoản cần cách ly tài liệu A/B:

~~~kotlin
@Entity(
    tableName = "imported_documents",
    primaryKeys = ["accountId", "documentId"]
)
data class ImportedDocumentEntity(
    val accountId: String,
    val documentId: String,
    val displayName: String?,
    val sourceUri: String?,
    val localRelativeName: String?,
    val mimeType: String?,
    val sizeBytes: Long?,
    val sourceGrantPersisted: Boolean,
    val importState: String
)

@Dao
interface ImportedDocumentDao {
    @Query(
        "SELECT * FROM imported_documents " +
        "WHERE accountId = :accountId " +
        "ORDER BY documentId"
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<ImportedDocumentEntity>>

    @Query(
        "SELECT * FROM imported_documents " +
        "WHERE accountId = :accountId " +
        "AND documentId = :documentId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        documentId: String
    ): ImportedDocumentEntity?
}
~~~

`localRelativeName` phải do app tạo/validate, không lấy từ `DISPLAY_NAME`. Repository quyết định thư mục gốc app-private và không cho dữ liệu từ database tạo path traversal. `sourceUri` chỉ nên lưu nếu còn cần mở nguồn.

### 21.1. File system và Room không có transaction nguyên tử chung

Một `RoomDatabase.withTransaction` chỉ bao phủ database, không tự rollback thao tác FileOutputStream/rename ở filesystem.

Một pipeline nhập bền vững:

~~~text
1. Sinh importId mới.
2. Copy bounded vào file tạm app-private.
3. Kiểm tra content/parser và giới hạn.
4. Chuyển tới tên file riêng do app quản lý.
5. Commit Room metadata importState=READY.
6. Reconciliation dọn file mồ côi nếu app chết giữa 4 và 5.
7. Nếu DB commit thất bại, cleanup file chưa có record.
~~~

Đừng tuyên bố file và SQLite commit atomically nếu không có cơ chế phục hồi riêng. Nếu cần xử lý file lâu, có thể lưu trạng thái IMPORTING và tiếp tục/dọn dẹp theo policy.

### 21.2. Android URI grant không tự gắn với account A/B

Grant thuộc ứng dụng/package, nhưng một tài liệu do A chọn không mặc định có quyền hiển thị cho B. UI, ViewModel, DAO và file repository phải kiểm tra account scope trước khi đọc.

### 21.3. Chính sách logout

Khi A logout, ứng dụng cần chính sách giữ/xóa cache, persisted grants và bản nháp chưa sync. Không tự xóa dữ liệu do một lỗi network không xác định; ngược lại, nội dung nhạy cảm có thể cần khóa/xóa theo yêu cầu sản phẩm và quyền riêng tư.

## 22. WorkManager: truyền khóa bản ghi, không truyền file

Sau khi nhập tài liệu, ứng dụng có thể cần upload hoặc phân tích metadata trong nền. WorkManager nên nhận **ID bản ghi app tự quản lý**, không nhận raw bytes hay token.

~~~kotlin
fun scheduleDocumentUpload(
    workManager: WorkManager,
    accountId: String,
    documentId: String
) {
    val request =
        OneTimeWorkRequestBuilder<UploadDocumentWorker>()
            .setInputData(
                workDataOf(
                    "account_id" to accountId,
                    "document_id" to documentId
                )
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .build()

    workManager.enqueue(request)
}
~~~

`UploadDocumentWorker` là lớp ứng dụng phải triển khai. Nó đọc `ImportedDocumentEntity` theo đúng account/documentId, kiểm tra credential, rồi lấy file app-private từ repository. Nếu chỉ xử lý PDF cục bộ thì không nhất thiết phải đặt constraint mạng.

### 22.1. Nếu vẫn muốn mở URI gốc trong Worker

Cần:

1. URI từ cơ chế có persistable read grant, chẳng hạn OpenDocument.
2. Ứng dụng đã take grant thực sự thành công.
3. Grant vẫn tồn tại, file chưa bị xóa/move và provider còn phục vụ nội dung.
4. URI thuộc đúng account của tài liệu, không tự dùng credential của account khác.
5. Lỗi grant bị thu hồi/mất mạng được phân loại, không retry vô hạn.

Với URI tạm từ `GetContent`, tốt nhất **copy bounded ngay** lúc còn quyền rồi lên lịch Worker đọc bản sao. WorkManager Data có giới hạn kích thước, không phù hợp chứa PDF hoặc access token.

### 22.2. URI gốc có thể thay đổi nội dung

Nếu người dùng mở lại một URI sau vài giờ, provider có thể trả phiên bản mới của file. Nếu lệnh upload phải gửi chính xác **snapshot tại thời điểm người dùng chọn**, hãy copy và giữ checksum/version theo hợp đồng; không coi URI là nội dung immutable.

### 22.3. WorkManager không chạy đúng giờ

Doze, hạn ngạch, mạng và bộ lập lịch Android có thể trì hoãn Worker. UI chỉ nên báo “Đã lưu trên thiết bị; đang chờ xử lý/đồng bộ”, không hứa “30 giây sau sẽ upload xong”.

### 22.4. Retry upload cần idempotency

Một HTTP request có thể commit ở server rồi mất phản hồi. Khi Worker retry, dùng ID lệnh ổn định và idempotency key/contract của backend để không upload thành hai bản ghi nghiệp vụ. Điều này độc lập với Android URI permission.

## 23. Xuất văn bản qua ACTION_CREATE_DOCUMENT

Cùng nguyên tắc áp dụng cho chiều ghi: `CreateDocument` trả **URI đích**, không trả local file path.

~~~kotlin
@Composable
fun ExportTextButton(
    onDestinationSelected: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri: Uri? ->
        uri?.let(onDestinationSelected)
    }

    Button(
        onClick = { launcher.launch("learning-notes.txt") }
    ) {
        Text("Xuất ghi chú TXT")
    }
}
~~~

Repository ghi qua `ContentResolver`:

~~~kotlin
suspend fun writeExportText(
    resolver: ContentResolver,
    destination: Uri,
    text: String
) = withContext(Dispatchers.IO) {
    val stream = resolver.openOutputStream(
        destination, "wt"
    ) ?: throw FileNotFoundException(
        "Không mở được đích ghi"
    )

    stream.bufferedWriter(Charsets.UTF_8).use { writer ->
        writer.write(text)
    }
}
~~~

Chỉ báo xuất thành công khi ghi/đóng stream thành công. Provider có thể lỗi quyền, lưu trữ hoặc cloud network trong khi ghi. Không gọi `File(destination.path).writeText()`.

### 23.1. Quyền read không tự cho quyền write

OpenDocument để đọc một PDF không đồng nghĩa được ghi đè nó. Nếu sửa tài liệu gốc, cần grant write đúng và UI xác nhận. CreateDocument tạo tài liệu mới theo vị trí người dùng chọn; nếu trùng tên, hệ thống/provider có thể thêm hậu tố thay vì overwrite.

### 23.2. Mode ghi phụ thuộc provider

`openOutputStream(uri, "w")` có semantics có thể khác giữa providers; nếu cần cắt dữ liệu cũ, cân nhắc mode `"wt"` theo contract. Không tự suy cloud provider giống local FileOutputStream.

### 23.3. Đúng MIME/định dạng

Nếu MIME là `text/plain`, ghi UTF-8 text có thể phù hợp. Nếu người dùng muốn PDF, phải tạo **PDF hợp lệ** thay vì đổi tên file TXT thành `notes.pdf`.

## 24. Chia sẻ file riêng ra app khác bằng FileProvider

Nếu ứng dụng đã copy PDF vào `filesDir/exports/` và người dùng muốn gửi file cho một app khác, tránh `Uri.fromFile(file)` hoặc đưa ra path riêng của app. `androidx.core.content.FileProvider` tạo content URI cùng quyền tạm.

Manifest:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

`res/xml/file_paths.xml`:

~~~xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="exports" path="exports/" />
</paths>
~~~

Kotlin:

~~~kotlin
fun sharePrivatePdf(
    context: Context,
    pdfFile: File
) {
    val uri = FileProvider.getUriForFile(
        context,
        "${context.packageName}.fileprovider",
        pdfFile
    )

    val sendIntent = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newRawUri("PDF", uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(sendIntent, "Chia sẻ PDF")
    )
}
~~~

Cần imports FileProvider, Context, ClipData, Intent và File. `pdfFile` phải nằm dưới thư mục được khai báo trong XML và được xác minh là file ứng dụng **muốn cho phép chia sẻ**. Không cho input path không tin cậy quyết định file app-private nào được xuất.

### 24.1. Vai trò của hai provider

- **DocumentsProvider:** nguồn từ SAF picker, ứng dụng **nhận** tài liệu và mở qua ContentResolver.
- **FileProvider:** ứng dụng **cấp** quyền đọc tạm cho app khác xem file app-private của mình.

Ứng dụng nhận content URI của FileProvider cũng nên đọc qua ContentResolver, không hỏi filesystem path của ứng dụng nguồn.

### 24.2. Cấp quyền tối thiểu

Với PDF chỉ cần xem, grant `FLAG_GRANT_READ_URI_PERMISSION` thường đủ. Không cấp write nếu bên nhận không cần sửa. Content URI không phải HTTPS URL công khai có thể mở trên mọi thiết bị mãi mãi.

## 25. Virtual documents: khi không có stream trực tiếp

SAF có thể cung cấp **virtual documents**: provider không có một biểu diễn nhị phân trực tiếp, nhưng có thể chuyển tài liệu thành một định dạng khác.

Nếu hỗ trợ chúng, ứng dụng cần:

1. Dùng intent picker phù hợp, **không ép CATEGORY_OPENABLE** nếu muốn người dùng chọn virtual document.
2. Kiểm tra `DocumentsContract.Document.FLAG_VIRTUAL_DOCUMENT` khi thích hợp.
3. Hỏi MIME chuyển đổi bằng `ContentResolver.getStreamTypes(uri, desiredMime)`.
4. Đọc qua `openTypedAssetFileDescriptor()`.
5. Giới hạn bytes và phân loại exception như các nguồn khác.

`ActivityResultContracts.OpenDocument` với CATEGORY_OPENABLE hướng tới các tài liệu có thể đọc dưới dạng stream thông thường. Nếu chỉ cần PDF/TXT, thông thường không cần hỗ trợ virtual documents.

### 25.1. Ví dụ đọc phần đầu dữ liệu đã chuyển đổi

~~~kotlin
suspend fun inspectVirtualDocument(
    resolver: ContentResolver,
    uri: Uri,
    desiredMime: String
): ByteArray = withContext(Dispatchers.IO) {
    val types = resolver.getStreamTypes(
        uri, desiredMime
    ) ?: throw FileNotFoundException()
    val selected = types.firstOrNull()
        ?: throw FileNotFoundException()

    val asset = resolver.openTypedAssetFileDescriptor(
        uri, selected, null
    ) ?: throw FileNotFoundException()

    asset.use { descriptor ->
        descriptor.createInputStream().use { input ->
            val buffer = ByteArray(4_096)
            val count = input.read(buffer)
            if (count <= 0) byteArrayOf()
            else buffer.copyOf(count)
        }
    }
}
~~~

Đây chỉ là ví dụ inspect tối đa một block 4 KiB. Để nhập đầy đủ, dùng vòng đọc bounded như mục 9, xác minh quyền, xử lý loại virtual và MIME thực sự do provider hỗ trợ.

## 26. Hủy import, process death và tài khoản đổi giữa chừng

Giả sử ứng dụng đang copy một tài liệu 18 MiB rồi người dùng đóng màn, process bị dừng hoặc chuyển từ account A sang B.

Các invariant cần giữ:

1. Import chưa hoàn tất không được hiển thị như READY.
2. Nếu coroutine bị hủy, phải đóng stream và dọn file tạm.
3. Nếu process bị kill giữa file copy và Room commit, reconciliation dọn file mồ côi/khôi phục phù hợp.
4. Nếu A logout, kết quả import A đến muộn không được gắn vào B.
5. Nếu quyền URI bị thu hồi, không retry vô hạn khi cần user chọn lại.

### 26.1. CancellationException không phải lỗi nguồn file

~~~kotlin
suspend fun importWithHandling(
    repository: DocumentImportRepository,
    uri: Uri
): ImportUiState = try {
    repository.import(uri)
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (_: SecurityException) {
    ImportUiState.Failed("Không còn quyền đọc tài liệu")
} catch (_: IOException) {
    ImportUiState.Failed("Không đọc được nguồn tài liệu")
}
~~~

Ví dụ giả định repository ném exception và `ImportUiState` được định nghĩa như mục 7. Không nuốt CancellationException rồi làm WorkManager/ViewModel nghĩ import thành công.

### 26.2. Đừng tin grant để phân quyền tài khoản

Android URI grant thuộc UID/package app, không tự ngăn một UI của B đọc file mà A đã chọn. Repository cần kiểm tra owner từ Room và session epoch; dữ liệu A không được xuất hiện trong B chỉ vì ứng dụng vẫn giữ grant.

## 27. Kiểm thử ở tầng stream, repository và ContentProvider

Vì ContentResolver phụ thuộc Android framework và provider, nên chia kiểm thử thành:

- **Unit test:** đọc streaming có giới hạn bytes, cleanup, phân loại lỗi và account scope qua fake source.
- **Instrumented/integration test:** quyền URI, DocumentsProvider, Binder IPC, lifecycle và Android system picker thực tế.

Một abstraction phục vụ unit test:

~~~kotlin
interface UriInputSource {
    suspend fun open(uri: Uri): InputStream?
}

class ResolverUriInputSource(
    private val resolver: ContentResolver
) : UriInputSource {
    override suspend fun open(
        uri: Uri
    ): InputStream? = withContext(Dispatchers.IO) {
        resolver.openInputStream(uri)
    }
}
~~~

Trong unit test, fake có thể trả ByteArrayInputStream, null, stream ném IOException sau vài bytes hoặc stream lớn hơn maxBytes. Fake nguồn stream **không mô phỏng đủ** Android URI grants, vì vậy phải có integration test với provider test hoặc URI chọn thực tế.

### 27.1. Test vượt dung lượng

~~~text
Given:
  Provider trả stream 25 MiB.
  maxBytes=20 MiB.

When:
  Repository đọc theo từng buffer.

Then:
  Từ chối khi số bytes thực vượt 20 MiB.
  Đóng stream và xóa file tạm.
  Room không có record READY sai.
  UI báo tài liệu quá lớn.
~~~

### 27.2. Provider không có local path

Provider test trả:

~~~text
URI: content://test.provider/docs/abc
DISPLAY_NAME: lesson.pdf
SIZE: null
openInputStream: PDF bytes hợp lệ
_data: không có cột
~~~

Ứng dụng phải import được mà **không gọi File(uri.path), query _data hoặc suy /storage/emulated/0**. Đây là test trực tiếp nhất cho mục tiêu bài học.

### 27.3. Test mất quyền

~~~text
Given:
  URI từng đọc thành công.
When:
  User/provider thu hồi grant.
Then:
  ContentResolver ném SecurityException hoặc báo lỗi phù hợp.
  UI cho user chọn lại/cấp quyền.
  Không bypass quyền bằng filesystem path.
~~~

### 27.4. Test cloud stream bị ngắt

Fake stream đọc được 3 MiB rồi ném IOException. Đảm bảo file dở dang được dọn, Room không READY, và app có hành động retry có kiểm soát nếu nguồn còn khả dụng.

### 27.5. Compose và ViewModel tests

Inject fake `DocumentImportRepository` rồi test:

- User hủy picker → không tạo record.
- Importing → trạng thái tiến trình, không báo đã nhập.
- Imported → chỉ sau khi lưu metadata/bản sao hoàn chỉnh.
- Failed → thông điệp phù hợp, bản nháp cũ không bị xóa.
- Đổi từ account A sang B → không hiển thị tài liệu A.
- Process recreation → đọc lại record từ Room, không dựa vào Composable còn nhớ URI.

### 27.6. Test process death khác Activity recreation

Xoay màn hình hoặc tạo lại Composable không chứng minh đã khôi phục sau process death. Kiểm tra trường hợp Android hủy process giữa copy và Room commit: khi app mở lại, reconciliation phát hiện file tạm mồ côi và không hiển thị tài liệu chưa hoàn tất.

## 28. Ma trận kiểm thử URI, quyền và định dạng

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| 1 | OpenDocument trả null | Không thêm record và không báo lỗi giả |
| 2 | URI local content provider | Mở qua ContentResolver |
| 3 | URI cloud không có local path | Không suy path, đọc stream nếu nguồn sẵn |
| 4 | uri.path trông giống filesystem path | Không dùng File(uri.path) |
| 5 | SIZE null | Giới hạn bytes thực đọc |
| 6 | DISPLAY_NAME null | Tên fallback, không crash |
| 7 | MIME PDF nhưng nội dung không phải PDF | Parser từ chối |
| 8 | File vượt 20 MiB | Hủy import, cleanup |
| 9 | Stream ngắt giữa chừng | Không đánh dấu READY |
| 10 | openInputStream trả null | Báo provider không cung cấp stream |
| 11 | FileNotFoundException | Báo file mất hoặc cần chọn lại |
| 12 | SecurityException | Yêu cầu quyền, không bypass |
| 13 | Cloud offline | Xử lý lỗi nguồn, không suy file path |
| 14 | OpenDocument persist hợp lệ | Có thể thử mở lại sau reboot |
| 15 | Persist grant thất bại | Fallback copy hoặc chọn lại |
| 16 | Đã persist nhưng file bị xóa | Vẫn xử lý NotFound |
| 17 | GetContent URI sau reboot | Không mặc định grant còn |
| 18 | Descriptor mode r là pipe | Không gọi seek tùy tiện |
| 19 | PdfRenderer cần seek | Copy bounded app-private |
| 20 | Virtual document | Typed asset theo MIME/provider |
| 21 | Tên có `../secret.txt` | Không dùng làm file path |
| 22 | File có MIME/đuôi sai | Không coi format hợp lệ |
| 23 | User hủy giữa import | Cleanup, không READY |
| 24 | Process bị kill khi copy | Có recovery/dọn file mồ côi |
| 25 | A và B cùng tên notes.pdf | Không lộ dữ liệu chéo account |
| 26 | Worker chạy sau revoke | Không retry mù permission |
| 27 | CreateDocument xuất TXT | Dùng openOutputStream |
| 28 | ACTION_SEND PDF riêng của app | FileProvider + read grant |
| 29 | SIZE báo 1KB, stream thực 30MB | Giới hạn thực đọc phát hiện |
| 30 | PDF/ZIP malformed | Parser an toàn |
| 31 | Tệp gốc được chỉnh sau khi chọn | Phân biệt source link với snapshot |
| 32 | Back/Navigation khi import chưa xong | Không commit dữ liệu sai account |
| 33 | Provider cloud logout | Xử lý unavailable, không coi app session bị revoke |
| 34 | A logout, B login, Worker A thức dậy | Không dùng token B cho lệnh A |
| 35 | FileProvider nhận file ngoài exports/ | Không chia sẻ file chưa whitelist |

### 28.1. Test trên nhiều provider

Chỉ thử với Downloads provider trên emulator có thể che bug getRealPathFromUri. Cần ít nhất một provider test không bao giờ trả local path và một ca cloud/offline nếu sản phẩm hỗ trợ.

### 28.2. Test API levels

SAF có từ Android 4.4 nhưng scoped storage và các giới hạn picker thay đổi qua phiên bản. Kiểm thử các API levels ứng dụng thật hỗ trợ; không thêm quyền truy cập toàn bộ storage để “sửa” lỗi path guessing.

### 28.3. Test WorkManager về tính đúng đắn

Khi job bị trì hoãn do constraints, dữ liệu app-private vẫn phải tồn tại; sau khi quyền account hợp lệ, job xử lý đúng documentId. Không assert Worker chạy đúng giây trên mọi thiết bị, vì Android không cam kết thời điểm thực thi chính xác.

## 29. Bài thực hành: nhập PDF an toàn từ SAF

**Bối cảnh giả định.** Ứng dụng Android dùng Kotlin và Jetpack Compose cho người học nhập PDF bài giảng, lưu metadata trong Room, lưu snapshot app-private và đồng bộ qua WorkManager. Có tài khoản A/B và UI quan sát StateFlow.

### Dữ liệu tình huống

| Trường | Giá trị |
|---|---|
| Account đang mở | A |
| Tài liệu đã chọn | `lesson-flow.pdf` |
| URI mẫu | `content://provider/documents/123` |
| MIME khai báo | `application/pdf` |
| Trường SIZE | null trong một ca |
| Giới hạn import | 20 MiB |
| Thư mục đích | `context.filesDir/imported-documents/` |
| Dữ liệu WorkManager | Chỉ accountId và documentId |
| Offline policy | Có thể đọc bản sao nhập thành công |

Năm ca sau là **những fixture độc lập**:

- **Ca A:** provider trả PDF hợp lệ dung lượng 3 MiB.
- **Ca B:** cloud stream ném IOException sau khi trả 1 MiB.
- **Ca C:** URI bị revoke, openInputStream ném SecurityException.
- **Ca D:** metadata SIZE nói 1 MiB, stream thực 25 MiB.
- **Ca E:** import tài liệu A thành công, sau đó logout A và login B.

### Phần A — Compose/UiState

1. Viết `rememberLauncherForActivityResult(OpenDocument())` cho MIME PDF.
2. Xử lý URI null khi user hủy.
3. Chuyển URI sang ViewModel, không đọc stream trong Composable.
4. Hiển thị Idle/Importing/Imported/Failed.
5. Chỉ hiển thị Imported khi file và metadata hoàn chỉnh.

### Phần B — ContentResolver

1. Dùng openInputStream trong Dispatchers.IO và đóng bằng use.
2. Query DISPLAY_NAME, SIZE và getType; xử lý null.
3. Giải thích tại sao không dùng File(uri.path) và _data.
4. Copy bằng buffer với ngưỡng 20 MiB trên **bytes thực**.
5. Dọn file tạm và không đánh dấu READY khi parse/copy lỗi.
6. Chỉ cho phép PDF thật theo parser và policy.

### Phần C — Quyền, Room và WorkManager

1. Khi nào cần takePersistableUriPermission và khi nào không?
2. Nếu đã persist nhưng file bị xóa, cần xử lý gì?
3. Khác biệt giữa source URI và snapshot app-private?
4. Thiết kế Room entity với accountId/documentId.
5. Giải thích vì sao Room transaction không tự rollback file write.
6. WorkManager nhận key nào; nếu chạy sau reboot, nó có cần URI gốc không?
7. Khi B đăng nhập, làm sao không hiện tài liệu A?

### Phần D — Kiểm thử

1. Unit test stream vượt 20 MiB → cleanup.
2. Integration test provider không có local path → vẫn đọc được.
3. Test Ca B/C/D không tạo READY sai.
4. Test Ca E không rò dữ liệu A/B.
5. Test app chết giữa copy và Room commit.
6. Test WorkManager sau network delay không mất metadata.

### Tự đối chiếu

| Ca | Kết quả |
|---|---|
| A | Import 3 MiB thành công; metadata READY cho A |
| B | IOException; cleanup file dở, có thể retry theo policy |
| C | AccessDenied; yêu cầu cấp quyền/chọn lại |
| D | Vượt 20 MiB thực; từ chối dù SIZE báo nhỏ |
| E | B không xem/sync tài liệu A |

~~~mermaid
flowchart TD
    Picker["Người học chọn PDF"] --> Uri["content:// URI"]
    Uri --> Resolver["ContentResolver.openInputStream"]
    Resolver --> Limit["Copy bounded <=20 MiB"]
    Limit --> Validate["Validate PDF"]
    Validate --> File["App-private snapshot"]
    File --> Db["Room READY, accountId + documentId"]
    Db --> UI["Compose hiển thị"]
    Db --> Worker["WorkManager nhận ID, không bytes"]
~~~

**Tiêu chí đạt:** ứng dụng không cần biết path vật lý của provider, không giữ quyền quá cần thiết, phát hiện dung lượng thực, dọn dữ liệu dở dang và không lộ dữ liệu chéo tài khoản.

## 30. Checklist trước phát hành

- [ ] Dùng picker phù hợp: OpenDocument, GetContent, CreateDocument hoặc Photo Picker.
- [ ] Không dùng File(uri.path) với content URI.
- [ ] Không phụ thuộc cột _data hoặc getRealPathFromUri().
- [ ] Đọc qua ContentResolver ở Dispatchers.IO, không trong Composable render.
- [ ] Dùng use để đóng stream/file descriptor.
- [ ] Xử lý null từ picker, metadata và openInputStream.
- [ ] MIME/name/size là metadata có thể thiếu/sai.
- [ ] File lớn có giới hạn **bytes thực**, không đọc hết vào RAM.
- [ ] Parser được cấu hình cho tài liệu không tin cậy.
- [ ] DISPLAY_NAME không quyết định tên/path app-private.
- [ ] TXT có policy charset và giới hạn số ký tự.
- [ ] Descriptor đọc có thể là pipe, không mặc định seekable.
- [ ] PDF cần seek có chiến lược bản sao riêng.
- [ ] Persist URI grant chỉ khi thực sự cần và được cấp.
- [ ] Không gọi takePersistableUriPermission bừa với GetContent.
- [ ] Xử lý document move/delete/revoke ngay cả khi grant đã persist.
- [ ] Cloud provider có thể không có bytes offline.
- [ ] Phân biệt FileNotFoundException, SecurityException và IOException.
- [ ] Không đưa raw bytes, token hay URI nhạy cảm vào WorkManager Data.
- [ ] Có cleanup/reconciliation khi process chết trong import.
- [ ] Room/file records được scope theo account A/B.
- [ ] Worker không dùng token B để xử lý document A.
- [ ] Xuất tài liệu bằng CreateDocument + openOutputStream.
- [ ] Chia sẻ file riêng bằng FileProvider, không Uri.fromFile.
- [ ] FileProvider chỉ whitelist thư mục cần chia sẻ.
- [ ] Có test provider không local path, cloud, revoke, file lớn, malware-like input.
- [ ] Không log raw URI/credential/nội dung tài liệu riêng tư.

## 31. Tài liệu tham khảo

- [Android Developers — Access documents and other files from shared storage](https://developer.android.com/training/data-storage/shared/documents-files): SAF, quyền URI, metadata, virtual documents.
- [Android Developers — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): openInputStream, openFileDescriptor, query và typed assets.
- [Android Developers — ACTION_OPEN_DOCUMENT](https://developer.android.com/reference/android/content/Intent#ACTION_OPEN_DOCUMENT): grant và hành vi picker.
- [Android Developers — ActivityResultContracts.OpenDocument](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocument): contract chọn file.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result): kết quả Activity và lifecycle.
- [Android Developers — OpenableColumns](https://developer.android.com/reference/android/provider/OpenableColumns): DISPLAY_NAME và SIZE.
- [Android Developers — DocumentsContract](https://developer.android.com/reference/android/provider/DocumentsContract): metadata và tài liệu ảo.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): cơ chế documents provider.
- [Android Developers — Share a file](https://developer.android.com/training/secure-file-sharing/share-file): FileProvider content URI.
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): URI grants cho app-private files.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn media có quyền tối thiểu.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): metadata và import state.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): lưu dữ liệu cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): xử lý nền bền vững.
- [Android Developers — PdfRenderer](https://developer.android.com/reference/android/graphics/pdf/PdfRenderer): parser/render PDF bằng descriptor.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): giảm quyền và xử lý dữ liệu an toàn.
- [OWASP Mobile Application Security](https://mas.owasp.org/): bảo vệ dữ liệu không tin cậy và quyền ứng dụng.

**Ghi nhớ:** `content://` URI là **định danh nội dung do provider quản lý**, không phải một local file path mà ứng dụng được phép suy đoán. Hãy cho người dùng chọn tài liệu bằng SAF phù hợp, đọc qua **ContentResolver**, đóng stream đúng cách, kiểm tra bytes thực, persist URI grant khi thật sự cần và nhập snapshot app-private nếu muốn dùng offline hoặc WorkManager. Kể cả khi có grant, tài liệu vẫn có thể bị move/delete hoặc cloud provider offline. Thiết kế theo mô hình URI và quyền tối thiểu sẽ hoạt động bền hơn với tài liệu local, cloud và ứng dụng khác, đồng thời tránh lộ dữ liệu vượt phạm vi người dùng đã cấp.



