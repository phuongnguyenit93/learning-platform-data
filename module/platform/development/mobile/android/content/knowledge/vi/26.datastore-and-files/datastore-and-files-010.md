# Xử lý tệp đính kèm bị xóa hoặc quyền URI không còn hiệu lực

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tệp đính kèm bị xóa**, **quyền đọc URI bị thu hồi**, **nhà cung cấp nội dung không khả dụng** và **bản sao nội bộ bị mất/hỏng** trên Android.
2. Giải thích phạm vi quyền của `content://` URI khi chọn bằng **Photo Picker, GetContent hoặc Storage Access Framework (OpenDocument)**; biết tại sao lưu chuỗi URI vào Room không bảo đảm đọc được mãi.
3. Xây dựng mô hình trạng thái **khả dụng của tệp** tách biệt với **trạng thái đồng bộ server** để hiển thị thông báo chính xác trong Jetpack Compose.
4. Dùng `ContentResolver` đọc tệp an toàn, xử lý `SecurityException`, `FileNotFoundException`, `IOException`, kết quả null và coroutine cancellation mà không xóa dữ liệu người dùng.
5. Chọn chiến lược lưu trữ: **nhập bản sao vào app-private storage** hoặc **giữ liên kết tới tài liệu ngoài** cùng persistable URI permission phù hợp.
6. Phục hồi bằng cách **chọn lại tệp** hoặc tải bản sao server đã được xác nhận, kiểm tra tài khoản/ghi chú và tránh tự gắn nhầm tệp khác chỉ vì trùng tên.
7. Phối hợp **Room, ViewModel, StateFlow, DataStore và WorkManager** để giữ trạng thái lỗi, cho người dùng khắc phục và không retry vô hạn khi mất quyền.
8. Thiết kế các bài kiểm thử lỗi thật và giả lập, bao gồm quyền URI bị thu hồi, provider bị xóa, file nội bộ mất, chuyển tài khoản và kết quả bất đồng bộ đến muộn.

## 1. Bài toán: ghi chú vẫn còn nhưng ảnh không mở được

Ứng dụng sổ tay Android của bạn dùng **Kotlin và Jetpack Compose**. Ghi chú được lưu trong **Room**, ViewModel phát UI state bằng Flow/StateFlow, còn **WorkManager** gửi các tệp và thay đổi chờ đồng bộ khi có mạng.

Người dùng tạo ghi chú **42** và đính kèm một ảnh. Lần đầu mở, ảnh hiển thị bình thường. Một tuần sau, ứng dụng có thể gặp các tình huống:

- Ảnh ban đầu nằm trong `Downloads` và đã bị người dùng xóa.
- Người dùng đã chọn ảnh qua trình chọn nội dung; **quyền truy cập tạm thời** không còn hiệu lực khi Worker chạy.
- Tài liệu thuộc một cloud provider đang offline hoặc tài khoản cloud bị đăng xuất.
- Người dùng thu hồi quyền của ứng dụng đối với tài liệu.
- Ứng dụng chỉ lưu file trong **cacheDir**, sau đó hệ thống dọn cache.
- Ảnh đã từng được đồng bộ thành công lên server, nhưng bản sao cục bộ bị mất.
- Ảnh chưa bao giờ được đồng bộ, và bản sao duy nhất trên thiết bị đã bị xóa.

Nếu chỉ lưu `attachmentUri = "content://..."` và gọi `File(uri.path)` mỗi khi mở màn hình, ứng dụng sẽ khó phân biệt nguyên nhân và có thể báo “Đã đồng bộ” sai.

**Mục tiêu:** ghi chú và metadata của tệp vẫn phải tồn tại, người dùng thấy trạng thái trung thực, ứng dụng chỉ tự phục hồi khi thật sự có nguồn dữ liệu đáng tin cậy.

## 2. Ba khái niệm phải tách riêng: tham chiếu, quyền và dữ liệu

Một tệp đính kèm có ít nhất ba lớp thông tin:

| Lớp | Ví dụ | Điều không được tự kết luận |
| --- | --- | --- |
| **Tham chiếu** | `content://provider/document/123`, tên file, attachmentId | Có URI không đồng nghĩa file vẫn tồn tại |
| **Quyền truy cập** | Grant đọc tạm, persisted grant từ SAF | Có grant không đồng nghĩa provider đang online hoặc tệp còn |
| **Dữ liệu thực** | Bytes ảnh/PDF có thể đọc; bản sao trong `filesDir`; bản sao server | File có đường dẫn không đồng nghĩa bytes hợp lệ hoặc đã sync |

Ví dụ: Room lưu `content://com.example.cloud/document/123`. Sau khi người dùng xóa tài liệu trên cloud, **chuỗi URI vẫn nằm nguyên trong Room**. Ngay cả khi quyền đọc đã được giữ, gọi mở stream vẫn có thể thất bại.

Một ví dụ khác: ứng dụng đã **copy ảnh vào filesDir**, nhưng bản sao server chưa có. Nếu người dùng xóa cache từ hệ thống, `filesDir` thông thường không bị dọn theo cách tương tự `cacheDir`; tuy nhiên người dùng có thể xóa dữ liệu ứng dụng hoặc tệp nội bộ có thể bị mất/hỏng vì nguyên nhân khác. Vì vậy không tuyên bố bất kỳ đường dẫn local nào tồn tại vĩnh viễn.

### Hai câu hỏi độc lập khi hiển thị

**Có thể mở nội dung bây giờ không?** Đây là trạng thái **availability**.

**Nội dung đã được server xác nhận lưu chưa?** Đây là trạng thái **sync**.

Một tệp có thể vừa **không mở được local** vừa **đã đồng bộ server**; trường hợp đó có thể tải lại. Một tệp khác **không mở được local** và **chưa từng đồng bộ** có nguy cơ không thể khôi phục tự động.

## 3. Các trạng thái khả dụng và đồng bộ

Một mô hình rõ ràng giúp UI không trộn lỗi permission với mất mạng:

```kotlin
sealed interface AttachmentAvailability {
    data object Checking : AttachmentAvailability
    data object ReadyLocal : AttachmentAvailability
    data object PermissionRequired : AttachmentAvailability
    data object SourceUnavailable : AttachmentAvailability
    data object LocalCopyMissing : AttachmentAvailability
    data object InvalidContent : AttachmentAvailability
    data object RemoteDownloadAvailable : AttachmentAvailability
}

sealed interface AttachmentSyncState {
    data object LocalOnly : AttachmentSyncState
    data object Queued : AttachmentSyncState
    data object Uploading : AttachmentSyncState
    data object Synced : AttachmentSyncState
    data object Conflict : AttachmentSyncState
    data object NeedsUserAction : AttachmentSyncState
}
```

**`AttachmentAvailability` là kết quả kiểm tra tại thời điểm cụ thể**, không phải thuộc tính vĩnh viễn. Ví dụ, `ReadyLocal` hôm nay không chứng minh tệp còn tồn tại một tháng sau. `Synced` chỉ nên được ghi khi server xác nhận đúng tệp/attachmentId theo hợp đồng.

| Availability | Sync | UI nên giải thích |
| --- | --- | --- |
| ReadyLocal | Queued | “Đã lưu trên thiết bị · Chờ đồng bộ” |
| PermissionRequired | LocalOnly | “Không còn quyền đọc tệp · Chọn lại tệp” |
| SourceUnavailable | Queued | “Không thể truy cập nguồn · Kiểm tra nguồn hoặc chọn lại” |
| LocalCopyMissing | Synced | “Bản sao trên thiết bị không còn · Tải lại từ server” |
| LocalCopyMissing | LocalOnly | “Bản sao chưa được đồng bộ đã mất · Cần chọn lại tệp” |
| InvalidContent | Queued | “Tệp không hợp lệ · Không thể gửi lên server” |
| ReadyLocal | Synced | “Có thể mở trên thiết bị · Đã đồng bộ” |

**Đừng tự đổi `PermissionRequired` sang `Synced` sau khi người dùng cho phép lại.** Được phép đọc chỉ giúp bắt đầu nhập/đọc nội dung, còn đồng bộ là bước riêng.

## 4. Luồng xử lý tổng quát

```mermaid
flowchart TD
    A["Mở tệp đính kèm"] --> B{"Nguồn lưu trữ?"}
    B -->|"App-private file"| C{"File tồn tại và đọc được?"}
    B -->|"URI của provider"| D["Thử đọc bằng ContentResolver"]
    C -->|"Có"| E["Kiểm tra nội dung phù hợp"]
    C -->|"Không"| F{"Có bản sao server được xác nhận?"}
    D -->|"Đọc được"| E
    D -->|"SecurityException"| P["Thiếu/thu hồi quyền"]
    D -->|"FileNotFound / IOException"| U["Nguồn không khả dụng<br/>cần phân loại thêm"]
    F -->|"Có"| R["Tải lại khi có quyền, mạng và account hợp lệ"]
    F -->|"Không"| S["Báo mất bản sao; yêu cầu chọn lại"]
    P --> T["Giải thích và mở lại picker bằng thao tác người dùng"]
    U --> V{"Provider tạm lỗi hoặc nội dung đã bị xóa?"}
    V -->|"Tạm lỗi"| W["Retry có giới hạn"]
    V -->|"Đã xóa / không xác nhận"| T
    E --> X["Hiển thị nội dung và kiểm tra sync riêng"]
```

**Lưu ý:** không thể luôn phân biệt chính xác “người dùng đã xóa file” với “cloud provider tạm offline” chỉ từ một exception. Hãy thiết kế trạng thái `SourceUnavailable` trung thực thay vì tuyên bố tệp đã bị xóa khi chưa đủ bằng chứng.

## 5. Content URI không phải đường dẫn tệp

Một URI do provider trả về thường có dạng:

```text
content://com.example.documents/document/primary%3ADownload%2Fnote-photo.jpg
```

Các thành phần:

- Scheme `content` nói rằng dữ liệu được cung cấp qua một **ContentProvider**.
- Authority xác định provider, không phải thư mục của app.
- Path là địa chỉ theo **quy ước provider**, không có nghĩa là đường dẫn filesystem có thể mở bằng `java.io.File`.
- Dữ liệu có thể nằm trong bộ nhớ thiết bị, cloud hoặc hệ thống quản lý tài liệu.

**Không làm:**

```kotlin
val source = File(uri.path ?: "")
// Sai: content:// URI không tương đương một File path.
```

**Làm đúng:**

```kotlin
val stream = context.contentResolver.openInputStream(uri)
stream?.use { input ->
    // Đọc các byte khi quyền và provider cho phép.
}
```

`openInputStream()` có thể trả **null** hoặc ném ngoại lệ. Đừng chỉ viết `!!` rồi coi crash là trường hợp hiếm.

### Quyền URI có thể còn, dữ liệu vẫn mất

Danh sách persisted grants của Android chỉ cho biết những quyền mà app từng yêu cầu giữ thành công và vẫn được hệ thống ghi nhận. Nó **không kiểm tra nội dung tài liệu còn tồn tại** hoặc provider hoạt động bình thường.

Ngược lại, **không thấy URI trong persisted grants** không đủ chứng minh app chắc chắn không đọc được nó: app có thể còn một quyền tạm hợp lệ trong ngữ cảnh hiện hành.

**Phép thử cuối cùng cho việc đọc là một lần mở nội dung thật**, có xử lý lỗi, trên luồng I/O phù hợp.

## 6. Chọn contract phù hợp khi người dùng đính kèm

| Nhu cầu | Activity Result contract | Cách sử dụng lâu dài |
| --- | --- | --- |
| Chọn một ảnh/video theo quyền hẹp | `PickVisualMedia` | Ưu tiên copy bản sao nội bộ nếu cần upload ở thời điểm khác |
| Chọn nội dung bất kỳ để nhập ngay | `GetContent` | Đọc/copy khi quyền còn hợp lệ |
| Giữ liên kết tới tài liệu có thể mở lại | `OpenDocument` | Xin persistable grant nếu được hỗ trợ, vẫn xử lý lỗi mở về sau |
| Tạo tài liệu để ghi ra provider | `CreateDocument` | Xử lý quyền đọc/ghi và trạng thái provider riêng |
| Chụp ảnh vào URI app chuẩn bị | `TakePicture` | Kiểm tra URI đích, nội dung thật và chính sách giữ bản sao |

Khi chỉ chọn ảnh/video, **Photo Picker** thường là lựa chọn phù hợp hơn việc yêu cầu quyền đọc toàn bộ thư viện ảnh. Không xin `READ_MEDIA_IMAGES` mặc định nếu luồng chọn đã đáp ứng mà không cần quyền rộng.

### Điểm dễ nhầm về grant

- **GetContent:** thường thích hợp để **nhập dữ liệu ngay**; không tự giả định URI đọc được về sau.
- **OpenDocument:** sử dụng Storage Access Framework, hỗ trợ cơ chế xin giữ quyền đọc theo contract/provider thích hợp.
- **PickVisualMedia:** quyền đọc và khả năng giữ quyền phụ thuộc cơ chế picker/nền tảng được sử dụng; không được đối xử mọi URI trả về như một SAF document đã persist. Với file cần WorkManager tải lên về sau, **copy vào app-private storage** là đường ổn định và dễ kiểm soát hơn.
- **TakePicture:** ứng dụng cung cấp URI đầu ra; nếu đây là file trong cacheDir, vẫn cần chuyển đến vùng lưu trữ lâu dài khi muốn giữ tệp.

## 7. Hai chiến lược lưu tệp: sao chép và liên kết ngoài

### Chiến lược A — nhập bản sao vào app-private storage

Quy trình:

1. Người dùng chọn ảnh/tài liệu.
2. Ứng dụng dùng `ContentResolver.openInputStream()` trong khi có quyền.
3. Copy nội dung vào file do app sở hữu, ví dụ trong `filesDir/attachments/`.
4. Xác minh kích thước/định dạng cơ bản, ghi metadata vào Room.
5. WorkManager chỉ đọc **bản sao trong app**, không giữ stream mở hoặc phụ thuộc trực tiếp vào URI nguồn.

Ưu điểm: phù hợp offline, upload trì hoãn, giảm phụ thuộc provider, quyền truy cập tạm và đường dẫn ngoài.

Giới hạn: tốn dung lượng; cần dọn file không còn tham chiếu và xử lý file nội bộ bị mất/hỏng. File trong `filesDir` không phải một bản sao server và không bảo đảm sống sót sau **Clear storage/Uninstall**.

### Chiến lược B — giữ liên kết tới tài liệu provider

Quy trình:

1. Người dùng chọn tài liệu bằng `OpenDocument`.
2. Ứng dụng xin `takePersistableUriPermission()` khi có quyền phù hợp.
3. Lưu URI cùng metadata cần thiết ở Room.
4. Mỗi lần cần đọc lại, mở bằng `ContentResolver` và xử lý grant bị thu hồi, tài liệu bị xóa hoặc provider lỗi.

Ưu điểm: không cần nhân đôi dữ liệu lớn, phản ánh nguồn tài liệu mà người dùng quản lý.

Giới hạn: tài liệu có thể di chuyển/xóa, provider bị vô hiệu hoặc cloud offline; **persisted permission không phải hợp đồng lưu trữ bất biến**.

### Chọn theo nghiệp vụ sổ tay

Với tệp cần tồn tại trong ghi chú, có thể được WorkManager đồng bộ về sau, **mặc định đề xuất bản sao app-private**. Nếu sản phẩm cố ý hỗ trợ “đính kèm dưới dạng liên kết đến tài liệu ngoài”, phải nêu rõ rằng liên kết có thể ngừng hoạt động và cung cấp nút **Chọn lại tệp**.

## 8. Lưu metadata trong Room, không biến DataStore thành bảng tệp

**Room** phù hợp với một tập lớn bản ghi tệp có khóa, quan hệ ghi chú, trạng thái đồng bộ và khả năng truy vấn/Flow.

Ví dụ entity:

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "attachments",
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "syncState"])
    ]
)
data class AttachmentEntity(
    @PrimaryKey val attachmentId: String,
    val accountId: String,
    val noteId: Long,
    val displayName: String,
    val storageKind: String, // PRIVATE_COPY | DOCUMENT_LINK
    val localFileName: String?,
    val sourceUriText: String?,
    val remoteId: String?,
    val syncState: String,    // LOCAL_ONLY | QUEUED | SYNCED | ...
    val lastAvailabilityError: String?,
    val updatedAtMillis: Long
)
```

**Quy tắc ví dụ:**

- `attachmentId` là ID ổn định của bản đính kèm trong ứng dụng.
- `accountId` + `noteId` ràng buộc tài nguyên với đúng người dùng/ghi chú.
- `storageKind=PRIVATE_COPY`: `localFileName` là **tên file do app tạo**, không phải đường dẫn nguồn ngoài.
- `storageKind=DOCUMENT_LINK`: `sourceUriText` có thể lưu URI để mở lại; không coi URI là bằng chứng quyền hoặc tồn tại.
- `remoteId` chỉ có khi server đã xác nhận tài nguyên theo hợp đồng.
- `syncState` độc lập với `lastAvailabilityError`. Đã sync vẫn có thể mất file local.

Trong hệ thống thật, nên dùng enum/TypeConverter hoặc kiểu có kiểm soát thay vì chuỗi tùy ý; khi thay schema phải viết migration để giữ dữ liệu. Ví dụ trên chưa khai báo khóa ngoại tới notes vì ứng dụng offline có thể có tài liệu gắn với bản ghi cục bộ chưa có remote ID; thiết kế quan hệ cần hoàn thiện theo mô hình dữ liệu của sản phẩm.

**Không lưu access token, password hoặc file bytes lớn trong Preferences DataStore.** Tệp nội dung nằm trong storage/file hoặc nguồn từ provider; metadata nhiều bản ghi ở Room. DataStore phù hợp với **tùy chọn nhỏ** của người dùng, sẽ được minh họa ở phần sau.

## 9. Trạng thái lỗi phải có nguyên nhân gần đúng và đường khắc phục

Không nên gom mọi exception thành một thông báo “Tệp đã bị xóa”.

| Dấu hiệu | Điều biết chắc ở client | Khắc phục phù hợp |
| --- | --- | --- |
| `SecurityException` khi đọc URI | Không được phép đọc trong ngữ cảnh hiện tại hoặc provider từ chối | Yêu cầu chọn lại qua picker; không cố xin quyền nền ngoài luồng người dùng |
| `FileNotFoundException` | Provider không mở được nội dung theo URI | Có thể tệp đã xóa/di chuyển hoặc provider tạm không có nội dung; kiểm tra nguồn/chọn lại |
| `IOException` | Có lỗi I/O khi mở/đọc | Thử lại có kiểm soát nếu có thể là lỗi tạm; không đánh dấu đã xóa ngay |
| `openInputStream() == null` | Không nhận được stream | Thông báo nguồn không khả dụng, đề nghị chọn lại |
| `File.exists() == false` với bản sao nội bộ | File được tham chiếu không có ở đường dẫn app đang kiểm tra | Nếu server có bản sao, tải lại; nếu chưa có, yêu cầu người dùng cung cấp lại |
| Bytes trả về rỗng | Không có dữ liệu có thể dùng | Từ chối import/upload, báo tệp rỗng |
| Bytes không khớp định dạng cần hỗ trợ | Dữ liệu không hợp lệ theo hợp đồng | Không decode/upload như ảnh; hướng dẫn đổi tệp |
| Cloud provider offline | Chưa đọc được lúc này; không nhất thiết đã xóa | Chờ/kết nối nguồn rồi thử lại; có đường chọn tệp khác |

**Điều chưa biết:** exception từ provider không cung cấp một mã nguyên nhân thống nhất cho mọi nhà cung cấp. Với lỗi tạm, có thể giữ `SourceUnavailable` và một lần retry giới hạn; nếu người dùng xác nhận đã xóa, UX có thể hiển thị “Tệp nguồn đã bị xóa”.

### Khi nào cần kiểm tra hash?

Nếu lưu checksum của bản sao sau khi nhập, sau này có thể kiểm tra nội dung còn đúng khi cần mở/upload. Tuy nhiên việc một file tồn tại và checksum khớp **không chứng minh đó là ảnh an toàn**; vẫn cần xác minh định dạng/giới hạn và dùng decoder an toàn phù hợp.

## 10. Thử mở URI bằng ContentResolver và phân loại kết quả

Hàm dưới đây **chỉ kiểm tra khả năng mở stream và có ít nhất một byte**. Nó không tự kết luận định dạng hợp lệ, không chứng minh nội dung đã sync và không đảm bảo URI vẫn đọc được ở lần tiếp theo.

```kotlin
import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.FileNotFoundException
import java.io.IOException

sealed interface UriProbeResult {
    data object Accessible : UriProbeResult
    data object Empty : UriProbeResult
    data object PermissionRequired : UriProbeResult
    data object Unavailable : UriProbeResult
    data object IoFailure : UriProbeResult
}

suspend fun probeUri(
    resolver: ContentResolver,
    uri: Uri
): UriProbeResult = withContext(Dispatchers.IO) {
    try {
        val stream = resolver.openInputStream(uri)
            ?: return@withContext UriProbeResult.Unavailable

        stream.use { input ->
            if (input.read() == -1) {
                UriProbeResult.Empty
            } else {
                UriProbeResult.Accessible
            }
        }
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (denied: SecurityException) {
        UriProbeResult.PermissionRequired
    } catch (missing: FileNotFoundException) {
        UriProbeResult.Unavailable
    } catch (io: IOException) {
        UriProbeResult.IoFailure
    }
}
```

**Tại sao catch theo thứ tự?**

- `FileNotFoundException` là một subtype của `IOException`, nên phải bắt **trước** `IOException` nếu muốn xử lý riêng.
- `CancellationException` phải được ném lại để cancellation của coroutine vẫn có hiệu lực.
- `SecurityException` báo sự cố quyền, không được chuyển thành “đã xóa” theo mặc định.
- `openInputStream()` trả null là trường hợp có thể xảy ra; không dùng `!!`.

**Giới hạn:** một provider có thể ném lỗi runtime khác tùy cách triển khai. Tầng Repository nên có xử lý/log chẩn đoán an toàn ở biên, nhưng không nên bắt mọi `Throwable` rồi báo “file missing”, vì như vậy che cả lỗi lập trình.

### Vì sao probe không đủ cho upload?

Một lần `probeUri()` thành công **không bảo đảm** lần gọi `openInputStream()` sau đó cũng thành công. Người dùng có thể thu hồi quyền hoặc file bị xóa giữa hai lần.

Với upload/copy, hãy **mở và đọc nội dung trong chính thao tác đang thực hiện**; kiểm tra lỗi ở đó. Probe chỉ phục vụ xác định trạng thái ban đầu/UX, không phải khóa giao dịch với provider.

## 11. Lấy quyền bền vững từ OpenDocument khi thật sự cần liên kết ngoài

Ví dụ màn Compose để người dùng chọn một tài liệu qua Storage Access Framework:

```kotlin
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun LinkDocumentButton(
    onDocumentLinked: (Uri) -> Unit,
    onGrantFailed: (Uri) -> Unit
) {
    val resolver = LocalContext.current.contentResolver

    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            val grantOk = try {
                resolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
                true
            } catch (error: SecurityException) {
                false
            }

            if (grantOk) {
                onDocumentLinked(uri)
            } else {
                onGrantFailed(uri)
            }
        }
        // URI null: người dùng hủy, không tự tạo metadata.
    }

    Button(
        onClick = {
            launcher.launch(arrayOf("application/pdf", "image/*"))
        }
    ) {
        Text("Liên kết tài liệu")
    }
}
```

Trong ví dụ:

- `OpenDocument()` trả URI đã được người dùng chọn.
- `takePersistableUriPermission()` cố xin giữ **quyền đọc**; việc này phải dựa trên URI và grant do hệ thống cấp, không gọi cho URL bất kỳ từ server.
- Nếu thành công, lưu URI và metadata cần thiết vào Room rồi vẫn phải **kiểm tra khi mở lại**.
- Nếu thất bại, không báo đã tạo liên kết dài hạn. Có thể đề xuất **nhập một bản sao ngay** nếu ứng dụng còn quyền đọc tạm, hoặc yêu cầu chọn lại theo luồng được hỗ trợ.
- Nếu người dùng hủy, callback nhận `null` và không phát thành công giả.

### Persistable grant không phải chứng chỉ tệp còn tồn tại

Dù có `takePersistableUriPermission()` thành công:

- Tài liệu có thể đã bị xóa hoặc đổi vị trí theo cách làm URI không còn hợp lệ.
- Ứng dụng cloud có thể tạm thời không cung cấp dữ liệu.
- Nhà cung cấp có thể từ chối hoặc người dùng có thể thu hồi quyền.
- Nếu thiết bị/xóa dữ liệu ứng dụng mất state quyền, không được dựa vào URI lưu cũ để tự cho phép truy cập.

Việc lưu `sourceUriText` trong Room cần được coi là **tham chiếu có thể thất bại**, không phải đường dẫn chắc chắn có dữ liệu.

### Cách kiểm tra persisted grants để hỗ trợ chẩn đoán

```kotlin
import android.content.ContentResolver
import android.net.Uri

fun hasPersistedReadGrant(
    resolver: ContentResolver,
    uri: Uri
): Boolean = resolver.persistedUriPermissions.any { grant ->
    grant.uri == uri && grant.isReadPermission
}
```

Kết quả `true` **chỉ nói về bản ghi grant**, không kiểm tra file còn tồn tại. Kết quả `false` **không loại trừ** quyền tạm còn hiệu lực. Không dùng một Boolean này làm nhánh duy nhất quyết định nội dung sẵn có hay mất.

Khi ứng dụng không còn cần giữ grant, có thể gọi `releasePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)` khi grant tương ứng tồn tại; xử lý `SecurityException` hoặc tình huống grant đã không còn. Chỉ release khi không còn attachment nào phụ thuộc URI đó.

## 12. Nhập bản sao vào vùng tệp riêng của ứng dụng

Với ảnh cần hiển thị trong ghi chú offline và tải lên bằng WorkManager sau đó, **copy nội dung thật** thay vì chỉ lưu URI.

### Một bộ quy tắc nhập file

- Đọc qua `ContentResolver` khi còn quyền.
- Dùng **tên tệp do app sinh**, ví dụ UUID, không dùng trực tiếp `DISPLAY_NAME` của provider làm đường dẫn.
- Dùng thư mục thuộc **filesDir** cho dữ liệu cần lưu lâu dài; tránh coi `cacheDir` là nơi lưu duy nhất.
- Copy trong coroutine trên `Dispatchers.IO`, không khóa main thread.
- Có giới hạn kích thước tổng số byte **đã thực sự đọc**, không chỉ tin thông tin MIME/kích thước do provider tự khai.
- Copy vào file tạm rồi đổi tên sang file cuối trong **cùng thư mục**, giảm nguy cơ đọc một file mới ghi được một nửa.
- Nếu copy thất bại hoặc coroutine bị hủy, xóa file tạm và **không ghi metadata “READY”**.
- Sau copy, xác thực loại nội dung theo chính sách rồi mới cho preview/upload.
- Metadata Room chỉ được đánh dấu “đã lưu trên thiết bị” khi bản sao cuối và bước ghi Room cần thiết đã thành công.

### Mô hình kết quả nhập tệp

```kotlin
data class ImportedLocalFile(
    val fileName: String,
    val byteCount: Long
)

sealed interface CopyFileResult {
    data class Copied(
        val file: ImportedLocalFile
    ) : CopyFileResult

    data object PermissionRequired : CopyFileResult
    data object SourceUnavailable : CopyFileResult
    data object EmptyFile : CopyFileResult
    data object TooLarge : CopyFileResult
    data object IoFailure : CopyFileResult
}

private class TooLargeFileException : Exception()
private class EmptySourceFileException : Exception()
```

### Code copy có xử lý lỗi cụ thể

```kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException
import java.util.UUID
import kotlin.coroutines.coroutineContext

suspend fun copySelectedFile(
    context: Context,
    sourceUri: Uri,
    maxBytes: Long = 10L * 1024L * 1024L
): CopyFileResult = withContext(Dispatchers.IO) {
    require(maxBytes > 0L)

    val folder = File(
        context.filesDir,
        "attachments"
    )

    if (!folder.exists() && !folder.mkdirs()) {
        return@withContext CopyFileResult.IoFailure
    }

    val id = UUID.randomUUID().toString()
    val temp = File(folder, id + ".part")
    val target = File(folder, id + ".bin")

    try {
        val source = context.contentResolver.openInputStream(sourceUri)
            ?: return@withContext CopyFileResult.SourceUnavailable

        var total = 0L

        source.use { input ->
            temp.outputStream().use { output ->
                val buffer = ByteArray(8 * 1024)

                while (true) {
                    coroutineContext.ensureActive()

                    val count = input.read(buffer)

                    if (count < 0) break
                    if (count == 0) continue

                    if (total + count > maxBytes) {
                        throw TooLargeFileException()
                    }

                    output.write(buffer, 0, count)
                    total += count
                }

                output.flush()
            }
        }

        if (total == 0L) {
            throw EmptySourceFileException()
        }

        if (!temp.renameTo(target)) {
            throw IOException("Không thể hoàn tất bản sao.")
        }

        CopyFileResult.Copied(
            ImportedLocalFile(
                fileName = target.name,
                byteCount = total
            )
        )
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (error: SecurityException) {
        CopyFileResult.PermissionRequired
    } catch (error: FileNotFoundException) {
        CopyFileResult.SourceUnavailable
    } catch (error: TooLargeFileException) {
        CopyFileResult.TooLarge
    } catch (error: EmptySourceFileException) {
        CopyFileResult.EmptyFile
    } catch (error: IOException) {
        CopyFileResult.IoFailure
    } finally {
        // Nếu có lỗi trước khi đổi tên, không để lại tệp tạm.
        temp.delete()
    }
}
```

**Chú thích về tên file:** mã dùng `UUID + ".bin"` do ứng dụng sinh và trả `target.name`, thay vì dùng tên từ provider hoặc ghi đường dẫn tuyệt đối của thiết bị vào metadata. Tên này không phụ thuộc file extension gốc; nếu cần hiển thị loại file, phải lưu và xác minh MIME/định dạng riêng.

**Điểm cố ý chưa làm:** ví dụ chưa ghi Room, chưa xử lý xác minh định dạng thực và chưa kiểm tra dung lượng còn trống. Kết quả `Copied` chỉ xác nhận đã tạo được file cục bộ, **không đồng nghĩa một attachment đã được đăng ký thành công trong Room hoặc đồng bộ server**.

**Không nuốt cancellation:** nếu scope của ViewModel/WorkManager bị hủy, đoạn code ném lại `CancellationException`. `finally` dọn file `.part`, nhưng nếu quá trình đã đổi tên sang file cuối trước khi Room ghi metadata thì có thể còn **orphan file**. Phần sau thiết kế bước đối soát.

## 13. Ghi metadata sau khi copy: hai tài nguyên không có chung transaction

Hàm `copySelectedFile()` mới trả về `ImportedLocalFile`. Để ghi chú biết có tệp, Repository cần tạo `AttachmentEntity` trong Room.

Một DAO tối giản:

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface AttachmentDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(attachment: AttachmentEntity)

    @Query(
        """
        SELECT * FROM attachments
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND attachmentId = :attachmentId
        LIMIT 1
        """
    )
    fun observeAttachment(
        accountId: String,
        noteId: Long,
        attachmentId: String
    ): Flow<AttachmentEntity?>

    @Query(
        """
        SELECT localFileName FROM attachments
        WHERE storageKind = 'PRIVATE_COPY'
          AND localFileName IS NOT NULL
        """
    )
    suspend fun listReferencedFiles(): List<String>

    @Query(
        """
        UPDATE attachments
        SET lastAvailabilityError = :reason,
            updatedAtMillis = :timeMillis
        WHERE accountId = :accountId
          AND attachmentId = :attachmentId
        """
    )
    suspend fun markAvailabilityError(
        accountId: String,
        attachmentId: String,
        reason: String?,
        timeMillis: Long
    ): Int
}
```

Ứng dụng nên có một Repository chịu trách nhiệm ghi metadata và bảo đảm user/note tồn tại đúng ngữ cảnh. Luồng ghi điển hình:

```mermaid
flowchart TD
    P["Picker trả URI"] --> C["Copy file vào *.part"]
    C --> V{"Byte count/format hợp lệ?"}
    V -->|"Không"| E["Dọn *.part<br/>không tạo attachment"]
    V -->|"Có"| F["Đổi tên thành *.bin trong filesDir"]
    F --> D["Thêm AttachmentEntity vào Room"]
    D --> S{"Room commit thành công?"}
    S -->|"Có"| O["Hiển thị 'Đã lưu trên thiết bị'"]
    S -->|"Không hoặc process death"| R["Quy trình rà orphan file<br/>không báo đã lưu"]
```

### Không thể có một transaction SQLite bao trùm cả tệp ngoài database

`Room.withTransaction()` chỉ bảo vệ các thao tác cơ sở dữ liệu. Nó không rollback `File.renameTo()`, `openInputStream()`, tệp trong `filesDir` hay request HTTP.

Do đó:

- Nếu **copy thất bại** trước khi tạo file cuối: dọn `.part`, không ghi metadata READY.
- Nếu **file cuối đã tạo nhưng ghi Room thất bại**: có thể còn **orphan file**, tức file không được metadata nào tham chiếu.
- Nếu **Room đã commit nhưng tiến trình chết trước khi UI nhận kết quả**: bản ghi và file vẫn có thể tồn tại; khi mở lại, đọc Room để khôi phục UI thay vì cố tạo attachment khác.
- Nếu **file cuối bị xóa sau khi Room đã commit**: metadata vẫn còn, nhưng lần kiểm tra truy cập sẽ cho biết file mất.

### Không xóa file cuối một cách mù quáng khi catch cancellation

Một coroutine có thể bị hủy **sau khi Room commit** nhưng trước khi ViewModel quan sát được kết quả. Nếu phần `catch` luôn xóa file cuối, metadata Room có nguy cơ trỏ vào file đã bị xóa.

Lựa chọn thận trọng: giữ file cuối đã tạo; có một tác vụ **reconcile orphan** chạy sau theo quy tắc thời gian và đối chiếu **danh sách file đang được Room tham chiếu**. Các file tạm `.part` già có thể được xử lý riêng.

### Khi cleanup có thể gây mất dữ liệu

Không xóa ngay một file `.bin% chỉ vì tại thời điểm quét bạn chưa thấy record trong Room:

- Có thể một thao tác import **đang trong tiến trình ghi Room**.
- Có thể transaction vừa bắt đầu nhưng chưa commit.
- Có thể file có dữ liệu duy nhất còn lại sau một lần crash.

Một chính sách an toàn cần **grace period**, tránh tranh chấp với importer đang chạy và chỉ dọn file sau khi xác minh không có metadata tham chiếu. Với dữ liệu nhạy cảm, cần cân bằng thời gian lưu orphan và quyền riêng tư; không đồng nhất “orphan” với “vô giá trị”.

## 14. Kiểm tra bản sao app-private bị mất

Với `storageKind=PRIVATE_COPY`, URI nguồn có thể không còn quan trọng; dữ liệu chính là bản sao tại `filesDir/attachments/<fileName>`.

Không nên đọc mọi đường dẫn tùy ý từ database như một file bên ngoài. Chỉ chấp nhận **tên file do app sinh** và xác nhận file nằm trong thư mục đã định.

Ví dụ:

```kotlin
import android.content.Context
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException

sealed interface LocalFileResult {
    data object Present : LocalFileResult
    data object Missing : LocalFileResult
    data object InvalidPath : LocalFileResult
    data object Unreadable : LocalFileResult
    data object Empty : LocalFileResult
}

fun inspectPrivateCopy(
    context: Context,
    savedFileName: String?
): LocalFileResult {
    if (savedFileName.isNullOrBlank()) {
        return LocalFileResult.Missing
    }

    // Tên từ metadata phải là một component, không phải đường dẫn.
    if (
        savedFileName.contains('/') ||
        savedFileName.contains('\\') ||
        savedFileName == "." ||
        savedFileName == ".."
    ) {
        return LocalFileResult.InvalidPath
    }

    return try {
        val folder = File(
            context.filesDir,
            "attachments"
        ).canonicalFile
        val file = File(folder, savedFileName).canonicalFile

        // Chặn path traversal hoặc symlink trỏ ra ngoài.
        if (file.parentFile != folder) {
            return LocalFileResult.InvalidPath
        }

        if (!file.isFile) {
            return LocalFileResult.Missing
        }

        file.inputStream().use { input ->
            if (input.read() == -1) {
                LocalFileResult.Empty
            } else {
                LocalFileResult.Present
            }
        }
    } catch (missing: FileNotFoundException) {
        LocalFileResult.Missing
    } catch (io: IOException) {
        LocalFileResult.Unreadable
    } catch (denied: SecurityException) {
        LocalFileResult.Unreadable
    }
}
```

**Giới hạn:** hàm chỉ probe một byte, không chứng minh file là ảnh/PDF hợp lệ. Cần chạy ngoài main thread nếu gọi trong đường UI; mã minh họa là hàm đồng bộ để tập trung vào đường kiểm tra. Trước upload hoặc decode vẫn phải mở file thật và bắt lỗi lần nữa.

### Khi file không còn, có những phương án nào?

1. **Có `remoteId` và server xác nhận tài khoản hiện tại được phép tải:** lấy lại file từ server, ghi bản sao mới qua file tạm, kiểm hash/size, cập nhật Room.
2. **Chỉ có `sourceUriText` còn hợp lệ:** có thể nhập lại từ provider bằng quyền hiện hành; vẫn cần xác minh đúng tệp.
3. **Không có remote copy hoặc quyền nguồn:** báo người dùng rằng bản sao không còn khả dụng và cho phép chọn lại nếu họ vẫn giữ bản gốc.
4. **Tệp đã xóa khỏi mọi nơi và chưa từng đồng bộ:** không thể tự phục hồi bytes từ URI/metadata. Phải thông báo giới hạn này một cách trung thực.

**Không sửa `syncState` sang `Synced` chỉ vì UI tìm lại được file local.** Cần chờ xác nhận từ server.

## 15. Phân biệt “bị xóa” và “không có quyền đọc”

Hai trạng thái này có cùng triệu chứng: người dùng bấm thumbnail nhưng ảnh không hiện. Tuy nhiên hướng xử lý khác nhau.

### A. Quyền URI bị thu hồi

Dấu hiệu thường gặp: `ContentResolver.openInputStream(uri)` ném `SecurityException`. Ứng dụng cần:

1. Giữ `AttachmentEntity` và liên kết tới ghi chú.
2. Ghi nhận availability cần quyền, **không xóa metadata**.
3. Hiển thị “Không còn quyền truy cập tài liệu. Chọn lại tệp để tiếp tục.”
4. Chỉ mở picker bằng thao tác hợp lệ của người dùng.
5. Khi người dùng chọn URI mới, xác nhận đúng note/account/attachment trước khi thay đổi liên kết.

**Không tự gọi `requestPermissions()` để lấy quyền cho một URI SAF tùy ý.** Quyền URI cụ thể phải được cấp theo cơ chế chia sẻ/chọn tài liệu phù hợp; quyền storage rộng không phải cách sửa mặc định.

### B. Nội dung bị xóa hoặc nhà cung cấp không còn mở được

Có thể gặp `FileNotFoundException`, stream null hoặc IOException. Những lỗi này có thể do:

- Tệp thực sự bị xóa.
- Tệp đã được di chuyển làm URI cũ không còn hợp lệ.
- Cloud provider không có mạng.
- Provider bị vô hiệu hóa/gỡ cài đặt.
- Nội dung đang bị khóa hoặc không tải được ở thời điểm hiện tại.

Ứng dụng nên hiển thị **“Không thể truy cập tệp nguồn”** nếu chưa xác định được nguyên nhân. Có thể có nút **Thử lại** và **Chọn lại tệp**. Không báo chắc chắn “Người dùng đã xóa tệp” chỉ dựa trên exception.

### C. Bản sao trong filesDir bị mất

Đây là trường hợp khác: app tự quản lý file nhưng không còn file theo metadata. Một URI SAF cũ **không tự cứu được** bản sao nếu người dùng đã thu hồi quyền. Cần xem server có bản xác nhận hay yêu cầu chọn lại.

## 16. Chọn lại tệp: không dùng tên giống nhau làm bằng chứng

Một lỗi tinh vi: người dùng mất quyền đọc `photo.jpg`, sau đó chọn một file **khác** cũng tên `photo.jpg`. Nếu ứng dụng tự coi đó là cùng attachment, người dùng có thể vô tình thay nội dung ghi chú hoặc đồng bộ nhầm bản.

### Các mức xác nhận khi liên kết lại

- **Đúng ngữ cảnh:** attachmentId, noteId và accountId vẫn khớp **phiên hiện hành**.
- **Đúng ý định:** người dùng đang “khôi phục liên kết cũ” hay “thay tệp bằng nội dung mới”?
- **Đúng nội dung:** nếu đã lưu hash/kích thước đáng tin của bản gốc, kiểm tra bản chọn mới; nếu khác, không tự thay mà không thông báo.
- **Đúng quyền:** picker mới đã cấp quyền phù hợp; nếu chỉ có quyền tạm và file cần upload sau, nhập bản sao ngay.
- **Đúng thời điểm:** người dùng có thể chuyển tài khoản trong khi picker mở hoặc đang copy, cần kiểm tra lại session trước khi ghi Room.

**Tên hiển thị, URI string và thời gian sửa do provider trả về không phải bằng chứng định danh nội dung có độ tin cậy cao.**

### Composable để chọn lại có chủ đích

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ReselectAttachmentButton(
    onUriChosen: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        uri?.let(onUriChosen)
    }

    Button(
        onClick = {
            picker.launch(
                arrayOf("image/*", "application/pdf")
            )
        }
    ) {
        Text("Chọn lại tệp")
    }
}
```

Callback này **chỉ báo URI đã chọn**, chưa coi đã khôi phục thành công. ViewModel/Repository phải kiểm tra ngữ cảnh, đọc/copy, xác minh nội dung và commit Room rồi mới chuyển UI sang trạng thái khả dụng.

### Không gọi picker trong recomposition

Sai:

```kotlin
@Composable
fun WrongRecoveryScreen() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { /* ... */ }

    // Sai: launch khi dựng UI có thể gọi lại nhiều lần.
    // launcher.launch(arrayOf("image/*"))
}
```

Dùng callback từ nút hoặc side effect được kiểm soát chặt khi nghiệp vụ thực sự yêu cầu, không launch trực tiếp trong thân composable.

## 17. Giữ liên kết cũ cho đến khi bản thay thế thực sự hợp lệ

Giả sử attachment `att-7` của ghi chú 42 đang ở trạng thái `PermissionRequired`. Người dùng chọn một tệp mới:

**Không nên:**

```text
Nhận URI mới
  → lập tức ghi đè sourceUriText
  → xóa file local cũ (nếu có)
  → thử đọc URI mới
  → phát hiện lỗi
  → không còn dữ liệu cũ để phục hồi
```

**Nên:**

```text
Nhận URI mới
  → xác minh account/note/attachmentId và session hiện tại
  → copy/đọc tệp mới vào vùng staging
  → kiểm kích thước, định dạng và nội dung theo chính sách
  → nếu thay đổi nội dung, yêu cầu người dùng xác nhận
  → commit metadata mới trong Room
  → chỉ sau đó lên lịch dọn bản sao cũ/grant cũ
```

Các thao tác file và Room không có chung transaction, nên cần **bước đối soát file thừa** thay vì tin rằng một chuỗi lệnh không bao giờ bị gián đoạn.

### Khi người dùng đổi tài khoản trong lúc đang chọn lại

Một request có thể được tạo cho `accountId=A, noteId=42, attachmentId=att-7`. Nếu picker trả kết quả sau khi người dùng đăng nhập B, không được gắn file vào note 42 của B chỉ vì cùng noteId.

Có thể lưu **operation token** gồm attachmentId, accountId, noteId và sessionRevision trong ViewModel/coordinator. Sau mọi thao tác `suspend` (copy, đọc hash, ghi file) phải kiểm tra lại danh tính trước khi commit. Nếu không còn khớp, hủy yêu cầu/đưa file staging vào cleanup, không thay metadata của tài khoản mới.

## 18. Tách Repository và ViewModel để tránh false success

ViewModel không nên trực tiếp xử lý `FileInputStream` hoặc `ContentResolver` trong Composable. Thay vào đó, tầng dữ liệu cung cấp kết quả có kiểu:

```kotlin
sealed interface AttachmentOpenResult {
    data class Ready(
        val attachmentId: String
    ) : AttachmentOpenResult

    data object NeedsReselection : AttachmentOpenResult
    data object SourceUnavailable : AttachmentOpenResult
    data object LocalFileMissing : AttachmentOpenResult
    data object InvalidFile : AttachmentOpenResult
    data object UnexpectedFailure : AttachmentOpenResult
}

interface AttachmentRepository {
    suspend fun checkCanOpen(
        accountId: String,
        noteId: Long,
        attachmentId: String
    ): AttachmentOpenResult
}
```

`AttachmentRepository` sẽ đọc metadata Room, kiểm đúng account/note, probe local file hoặc provider URI theo `storageKind`, rồi trả kết quả. Các hàm `probeUri()` và `inspectPrivateCopy()` đã xây ở phần trước là những thành phần cấp thấp có thể được gọi bên trong Repository trên dispatcher I/O.

### State của một hàng đính kèm

```kotlin
sealed interface AttachmentRowUiState {
    data object Checking : AttachmentRowUiState
    data object Available : AttachmentRowUiState

    data class NeedsAction(
        val message: String,
        val canReselect: Boolean
    ) : AttachmentRowUiState

    data object TemporarilyUnavailable : AttachmentRowUiState
}
```

Một ViewModel minh họa:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class AttachmentViewModel(
    private val repository: AttachmentRepository,
    private val accountId: String,
    private val noteId: Long,
    private val attachmentId: String
) : ViewModel() {

    private val mutableState = MutableStateFlow<AttachmentRowUiState>(
        AttachmentRowUiState.Checking
    )
    val state = mutableState.asStateFlow()

    fun checkAttachment() {
        viewModelScope.launch {
            mutableState.value = AttachmentRowUiState.Checking

            try {
                val result = repository.checkCanOpen(
                    accountId = accountId,
                    noteId = noteId,
                    attachmentId = attachmentId
                )

                mutableState.value = when (result) {
                    is AttachmentOpenResult.Ready ->
                        AttachmentRowUiState.Available

                    AttachmentOpenResult.NeedsReselection ->
                        AttachmentRowUiState.NeedsAction(
                            "Không còn quyền đọc tệp.",
                            canReselect = true
                        )

                    AttachmentOpenResult.LocalFileMissing ->
                        AttachmentRowUiState.NeedsAction(
                            "Bản sao trên thiết bị không còn.",
                            canReselect = true
                        )

                    AttachmentOpenResult.SourceUnavailable ->
                        AttachmentRowUiState.TemporarilyUnavailable

                    AttachmentOpenResult.InvalidFile ->
                        AttachmentRowUiState.NeedsAction(
                            "Tệp không hợp lệ. Hãy chọn lại.",
                            canReselect = true
                        )

                    AttachmentOpenResult.UnexpectedFailure ->
                        AttachmentRowUiState.TemporarilyUnavailable
                }
            } catch (cancel: CancellationException) {
                throw cancel
            }
        }
    }
}
```

**Giới hạn cần lưu ý:** mẫu ViewModel trên gắn với một attachment và tài khoản cố định. Trong ứng dụng thực, nếu người dùng đổi tài khoản, phải hủy/đóng scope cũ hoặc đối chiếu auth revision trước khi phát state và khi thực hiện thao tác sau đó. Không coi constructor `accountId` là bằng chứng phiên đăng nhập còn hợp lệ mãi.

### Compose thu state theo lifecycle

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AttachmentStatus(
    viewModel: AttachmentViewModel,
    onReselect: () -> Unit
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    when (val current = state) {
        AttachmentRowUiState.Checking ->
            CircularProgressIndicator()

        AttachmentRowUiState.Available ->
            Text("Có thể mở tệp")

        AttachmentRowUiState.TemporarilyUnavailable ->
            Text("Tệp tạm thời không khả dụng. Hãy thử lại.")

        is AttachmentRowUiState.NeedsAction -> {
            Text(current.message)

            if (current.canReselect) {
                Button(onClick = onReselect) {
                    Text("Chọn lại tệp")
                }
            }
        }
    }
}
```

Nút trong ví dụ chỉ gọi `onReselect` do màn route cung cấp; không tự kết luận hành động chọn lại thành công. Màn hình đầy đủ nên có nút **Thử lại** cho lỗi tạm, chỉ báo đồng bộ độc lập, nội dung accessibility và string resources thay vì hardcode nhãn.

**Một khía cạnh bổ sung:** `AttachmentStatus` là component nhận một ViewModel để minh họa. Trong kiến trúc Compose được khuyến nghị, màn route thường nhận ViewModel/Flow, rồi truyền **UI state và callback thuần** cho component con để dễ preview/test và tránh nhiều ViewModel cho từng hàng `LazyColumn`.

## 19. DataStore chỉ giữ chính sách nhỏ, không giữ nguồn sự thật của attachment

**Preferences DataStore** phù hợp cho các tùy chọn nhỏ, ví dụ: người dùng có muốn **chỉ tự tải lại tệp đã đồng bộ khi có Wi-Fi** hay không. Nó không phù hợp để lưu bytes của hàng trăm ảnh hoặc thay thế bảng attachment của Room.

Ví dụ tùy chọn khôi phục:

```kotlin
import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

private val Context.attachmentDataStore by preferencesDataStore(
    name = "attachment_settings"
)

private val WIFI_ONLY_RESTORE =
    booleanPreferencesKey("wifi_only_restore_attachments")

class AttachmentSettings(
    private val appContext: Context
) {
    val restoreOnWifiOnly: Flow<Boolean> =
        appContext.attachmentDataStore.data
            .catch { error ->
                if (error is IOException) {
                    emit(emptyPreferences())
                } else {
                    throw error
                }
            }
            .map { preferences ->
                preferences[WIFI_ONLY_RESTORE] ?: true
            }

    suspend fun setRestoreOnWifiOnly(enabled: Boolean) {
        appContext.attachmentDataStore.edit { preferences ->
            preferences[WIFI_ONLY_RESTORE] = enabled
        }
    }
}
```

**Phân tích:**

- `DataStore` phát thay đổi tùy chọn qua Flow.
- `true` là mặc định cho thiết lập ví dụ; không phải một quy tắc bắt buộc của Android.
- `catch(IOException)` cung cấp giá trị dự phòng **khi đọc preference**, nhưng không được xóa/ghi đè dữ liệu nhạy cảm theo kiểu đoán mò.
- `edit()` là thao tác ghi bất đồng bộ có kiểm soát; phía gọi vẫn nên xử lý lỗi khi không thể lưu cài đặt.
- WorkManager/Repository có thể đọc chính sách này để quyết định ràng buộc tải lại. Nhưng cần nhớ **Wi-Fi** và **mạng không đo phí** không luôn đồng nghĩa; dùng `NetworkType.UNMETERED` khi chính sách thật sự là “không dùng mạng tính phí”, không coi đó là phép kiểm Wi-Fi tuyệt đối.

**Không dùng DataStore để lưu `attachmentId → URI` thành một map JSON lớn.** Room phù hợp hơn cho dữ liệu có quan hệ, truy vấn, transaction và xử lý migration của bảng attachment.

### Một DataStore instance cho mỗi file

Dùng delegate `preferencesDataStore()` ở vị trí cấp top-level/owner phù hợp để không vô tình tạo nhiều DataStore instance đồng thời ghi cùng file. Một ứng dụng có dependency injection có thể cung cấp một repository cài đặt dùng chung.

## 20. WorkManager: phải dừng retry vô hạn khi nguồn đã mất

Một Worker upload được lên lịch khi người dùng chọn ảnh offline. Nếu Worker chỉ lưu URI nguồn rồi chạy sau một ngày, `SecurityException` có thể xuất hiện vì quyền tạm hết hiệu lực. **Retry ngay sẽ không tự cấp lại quyền.**

### Quy tắc phân loại khi Worker chạy

| Kết quả kiểm tra | Hành động dữ liệu | Hành động WorkManager |
| --- | --- | --- |
| Bản sao app-private còn đọc được, account đúng | Thực hiện upload theo idempotency key, kiểm xác nhận server | Success nếu công việc đã hoàn tất theo hợp đồng |
| PermissionRequired đối với nguồn ngoài | Ghi trạng thái “cần người dùng chọn lại” trong Room | Không retry liên tục; kết thúc lượt xử lý, chờ sự kiện người dùng |
| App-private file mất và chưa có remote copy | Giữ metadata và lỗi bền vững, không giả đồng bộ | Không retry vô hạn; chờ người dùng phục hồi |
| File mất local nhưng có remote copy đã xác nhận | Chọn luồng tải lại nếu auth/mạng hợp lệ | Work tải lại riêng, giới hạn retry lỗi tạm |
| Cloud provider tạm không đọc được | Giữ metadata, thử lại theo chính sách | Retry/backoff có giới hạn nếu có cơ sở coi là tạm |
| HTTP 401 khi upload | Không dùng token tài khoản khác | Đưa vào trạng thái cần xác thực và chờ hành động hợp lệ |
| HTTP 409/412 | Giữ bản chưa đồng bộ và thông tin xung đột | Không gửi lại mù |
| HTTP 429/503 | Giữ queue, tôn trọng chính sách retry | Retry/backoff hợp lệ |
| Server xác nhận asset upload | Ghi `remoteId`, trạng thái SYNCED đúng account/file | Đánh dấu thành công sau Room commit |

### Một mô hình kết quả cho công việc

```kotlin
sealed interface UploadAttempt {
    data object UploadedAndRecorded : UploadAttempt
    data object RetryLater : UploadAttempt
    data object ParkedForUserAction : UploadAttempt
    data object PermanentFailureRecorded : UploadAttempt
}
```

Phân loại kết quả:

```kotlin
import androidx.work.ListenableWorker.Result

fun mapUploadAttemptToWorkerResult(
    attempt: UploadAttempt
): Result = when (attempt) {
    UploadAttempt.UploadedAndRecorded ->
        Result.success()

    UploadAttempt.RetryLater ->
        Result.retry()

    UploadAttempt.ParkedForUserAction ->
        Result.success()

    UploadAttempt.PermanentFailureRecorded ->
        Result.failure()
}
```

**Tại sao ParkedForUserAction lại có thể là `Result.success()`?** Bởi vì **lượt Worker hiện tại đã xử lý xong việc phát hiện và lưu trạng thái chờ người dùng**. Nó không nói file đã upload thành công. Sự thành công nghiệp vụ của attachment phải được đọc từ Room, không được suy diễn chỉ từ `WorkInfo.State.SUCCEEDED`.

Nếu một Worker xử lý **nhiều tệp**, cần có chính sách riêng: một tệp đòi chọn lại không được vô tình làm các tệp khác bị bỏ qua hoặc cả queue biến thành success giả. Có thể lưu trạng thái cho từng attachment và lên lịch lại khi người dùng phục hồi.

### Đừng giữ Activity/ContentResolver stream trong Worker inputData

Worker nhận **attachmentId/accountId** hoặc một ID công việc bền vững, rồi tra metadata Room. Không truyền stream, Bitmap lớn, token hoặc raw bytes qua `Data` của WorkManager.

Nếu app đã import bản sao vào filesDir, Worker đọc file đó khi chạy, kiểm lại tồn tại/nội dung. Nếu không tìm thấy, cập nhật trạng thái cần phục hồi; **không xóa toàn bộ note hay đánh dấu SYNCED**.

### Tính idempotent khi upload bị ngắt kết nối

Server có thể đã nhận tệp nhưng client mất response. Khi retry cần **upload operation ID hoặc idempotency key ổn định** theo contract, hoặc cơ chế tra cứu kết quả theo `attachmentId`. Không tự tạo một attachment server mới vô hạn khi request trước có thể đã thành công.

## 21. Tải lại tệp đã đồng bộ: chỉ khi server thật sự có bản sao

Một bản sao app-private bị mất không phải luôn là mất dữ liệu vĩnh viễn. Nếu metadata có `remoteId` **đã được server xác nhận**, ứng dụng có thể đề xuất **Tải lại**.

Luồng gợi ý:

```text
Room: attachmentId + remoteId đã xác nhận
   |
   v
Xác minh phiên account hiện tại và quyền xem ghi chú
   |
   v
GET nội dung từ server qua kết nối xác thực
   |
   v
Tải vào file tạm trong filesDir
   |
   v
Kiểm kích thước / MIME / checksum nếu có
   |
   v
Đổi tên file tạm thành file chính thức
   |
   v
Cập nhật metadata Room, giữ remoteId
   |
   v
UI hiển thị "Đã tải lại trên thiết bị"
```

### Phân loại lỗi tải lại

- **401:** phiên cần đăng nhập lại. Không tự dùng token của B cho attachment của A.
- **403:** tài khoản không có quyền tải. Đừng hiển thị nội dung cache cũ sang người dùng khác.
- **404:** server không có asset (hoặc cố ý không công bố sự tồn tại); không hứa tải lại được.
- **429/503 hoặc timeout:** giữ trạng thái còn metadata và thử lại có giới hạn.
- **Checksum không khớp:** không đưa file vào trạng thái READY; xóa/stage lại hoặc báo lỗi integrity.
- **Không đủ dung lượng:** báo lý do và cho lựa chọn dọn dung lượng, không coi là lỗi quyền URI.

**Không coi `remoteId != null` là bằng chứng tuyệt đối server còn lưu file.** Nó là cơ sở để **thử phục hồi**, vẫn cần request được xác nhận ở thời điểm đó.

## 22. Các trường hợp đặc biệt với bộ nhớ, provider và file ảnh

### CacheDir khác FilesDir

- `cacheDir` dành cho file có thể tạo lại, hệ thống có thể dọn khi cần không gian. Không dùng làm **bản sao duy nhất** của một attachment chưa upload.
- `filesDir` thuộc storage private của app, phù hợp dữ liệu app cần giữ; nhưng không sống sót khi người dùng xóa dữ liệu ứng dụng hoặc gỡ cài đặt, và có thể bị hỏng nếu app xử lý file sai.

### External app-specific storage

`getExternalFilesDir()` là thư mục app-specific trên external storage, có tính sẵn có phụ thuộc bộ nhớ ngoài. Nếu user tháo thiết bị lưu trữ hoặc hệ thống không mount, file có thể tạm không khả dụng. Trường hợp này cần phân loại khác với “file đã bị xóa”.

### FileProvider và ảnh do camera chụp

Nếu dùng `ActivityResultContracts.TakePicture()` với URI từ `FileProvider`, callback trả `Boolean`, còn bytes ảnh nằm ở URI output **đã được app tạo trước khi launch**. Khi `true`, vẫn nên kiểm tra file thực sự có dữ liệu và chuyển từ cache sang filesDir nếu cần giữ lâu dài.

Không chia sẻ `file://` từ file private với ứng dụng khác; dùng cơ chế chia sẻ URI và quyền thích hợp.

### Không tin hoàn toàn DISPLAY_NAME, SIZE hoặc MIME

Provider có thể trả metadata sai, thiếu hoặc không nhất quán. Dùng tên an toàn do app sinh để lưu, giới hạn số byte thực đọc, kiểm định dạng bằng decoder/sniffing phù hợp. Không sử dụng `DISPLAY_NAME` từ provider để nối trực tiếp vào filesystem path của ứng dụng.

### Ảnh preview không phải bản sao để upload

Một library tải ảnh có thể cache thumbnail để hiển thị. Thumbnail cache không thay thế file gốc; không tự coi việc ảnh vẫn hiển thị ở UI là bằng chứng có thể upload bytes gốc.

## 23. Kiểm thử ở tầng logic: fake reader và nguồn dữ liệu

Không cần luôn xóa một tệp thật để test mọi nhánh. Có thể tách giao diện đọc nguồn để sinh lỗi có kiểm soát.

```kotlin
import android.net.Uri

interface AttachmentSourceProbe {
    suspend fun probe(uri: Uri): UriProbeResult
}

class FakeAttachmentSourceProbe(
    private val result: UriProbeResult
) : AttachmentSourceProbe {
    override suspend fun probe(uri: Uri): UriProbeResult = result
}
```

Một mapper thuần cho kết quả đọc thử. Nó **không tạo AttachmentOpenResult.Ready** chỉ vì đọc được một byte; Repository thật còn phải đối chiếu metadata, loại tệp và phiên hiện hành:

```kotlin
sealed interface ProbeDecision {
    data object ReadableNow : ProbeDecision
    data object NeedsReselection : ProbeDecision
    data object SourceUnavailable : ProbeDecision
    data object InvalidFile : ProbeDecision
}

fun mapProbeToDecision(
    result: UriProbeResult
): ProbeDecision = when (result) {
    UriProbeResult.Accessible ->
        ProbeDecision.ReadableNow

    UriProbeResult.Empty ->
        ProbeDecision.InvalidFile

    UriProbeResult.PermissionRequired ->
        ProbeDecision.NeedsReselection

    UriProbeResult.Unavailable ->
        ProbeDecision.SourceUnavailable

    UriProbeResult.IoFailure ->
        ProbeDecision.SourceUnavailable
}
```

**Lưu ý:** `ReadableNow` chỉ có nghĩa là stream đọc thử được tại thời điểm kiểm tra. Nó **không** xác nhận nội dung hợp lệ hoặc upload thành công. Mapper này chỉ dùng để test quyết định UX; không dùng để điều khiển upload trực tiếp.

JUnit test logic:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class AttachmentFailureMappingTest {

    @Test
    fun revokedGrantRequiresReselection() {
        val result = mapProbeToDecision(
            UriProbeResult.PermissionRequired
        )

        assertEquals(
            ProbeDecision.NeedsReselection,
            result
        )
    }

    @Test
    fun missingProviderDoesNotPretendFileIsDeleted() {
        val result = mapProbeToDecision(
            UriProbeResult.Unavailable
        )

        assertEquals(
            ProbeDecision.SourceUnavailable,
            result
        )
    }

    @Test
    fun emptyStreamIsNotAccepted() {
        assertEquals(
            ProbeDecision.InvalidFile,
            mapProbeToDecision(UriProbeResult.Empty)
        )
    }
}
```

**Đây là test logic thuần**, không kiểm tra ContentResolver thật hay quyền hệ thống. Cần thêm instrumentation test với provider/URI giả do test kiểm soát để kiểm tra `openInputStream()`, lifecycle và grant.

## 24. Kiểm thử trên thiết bị/emulator: ma trận lỗi cần có

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Chọn ảnh qua Photo Picker, nhập bản sao thành công | Room có metadata, file trong filesDir, UI báo đã lưu local |
| 2 | Người dùng hủy picker | Không tạo attachment hoặc báo đã lưu |
| 3 | Chọn PDF bằng OpenDocument, persist grant thành công | Có thể thử đọc lại sau khi ứng dụng khởi động lại |
| 4 | Grant bị thu hồi | UI báo cần chọn lại; metadata không bị xóa |
| 5 | Provider trả FileNotFoundException | Hiển thị nguồn không khả dụng; không khẳng định chắc đã xóa |
| 6 | Provider trả stream null | Không crash; thông báo/chọn lại |
| 7 | Provider trả stream rỗng | Không tạo bản sao READY |
| 8 | Provider trả tệp quá giới hạn | Copy bị từ chối, file .part được dọn |
| 9 | Import thành công nhưng ghi Room thất bại | Không báo đã đính kèm; orphan cleanup có thể xử lý file còn dư |
| 10 | Ứng dụng chết sau khi tạo file cuối trước Room commit | Không ghi nhận thành công giả; có quy trình dọn orphan |
| 11 | Bản sao trong filesDir bị xóa, remote chưa có | UI báo mất bản sao, yêu cầu chọn lại |
| 12 | Bản sao trong filesDir bị xóa, remote đã sync | Cho tải lại; xác minh quyền và hash |
| 13 | Người dùng đổi A → B khi đang copy | Không gắn file vào ghi chú của B |
| 14 | Tên tệp giống nhau nhưng bytes khác | Không âm thầm coi là cùng nội dung |
| 15 | Worker chạy sau khi temporary URI grant hết | Ghi trạng thái cần người dùng; không retry vô hạn |
| 16 | Cloud provider tạm offline | Giữ metadata; thử lại có giới hạn |
| 17 | Server trả 401 hoặc 403 khi tải lại | Không dùng phiên người khác/không hiển thị nội dung trái quyền |
| 18 | Server xác nhận upload thành công | Chỉ khi đó đánh dấu SYNCED/remoteId |
| 19 | Thao tác chọn lại bị hủy | Giữ attachment cũ cùng lỗi, không làm mất dữ liệu |
| 20 | Màn bị tái tạo hoặc app vào nền khi đang kiểm tra | Không giữ View cũ; state có thể được phục hồi qua Room |
| 21 | Người dùng đổi cài đặt DataStore tải lại qua Wi-Fi | Tùy chọn được đọc đúng; không sửa metadata attachment |
| 22 | Tệp được đổi chỗ trên provider ngoài | URI cũ có thể lỗi; cần chọn lại hoặc phục hồi qua nguồn hợp lệ |

### Kiểm thử revoke quyền thật

Để kiểm grant:

1. Dùng `OpenDocument` chọn tài liệu do provider hỗ trợ.
2. Thử `takePersistableUriPermission()` và ghi nhận kết quả.
3. Kiểm app có thể mở URI khi còn quyền.
4. Thu hồi quyền bằng thao tác hệ thống/provider hoặc dùng một test provider có thể chủ động từ chối đọc.
5. Mở lại attachment; xác nhận app không crash, không xóa metadata và yêu cầu chọn lại.

Việc thu hồi grant qua Settings có giao diện và hành vi khác nhau theo Android/API/provider, vì vậy instrumentation test **không nên phụ thuộc vào một đường menu cố định**. Với fake provider hoặc test seam, có thể kiểm riêng logic lỗi một cách xác định.

### Kiểm thử WorkManager

Có thể kiểm quyết định `ParkedForUserAction` qua unit test và WorkManager testing library. Kiểm WorkInfo ở tầng scheduler không thay thế việc xem attachment row trong Room đã được ghi trạng thái **NEEDS_USER_ACTION**.

## 25. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Lưu `content://` trong Room rồi tin mở mãi được | Provider hoặc grant có thể mất | Dùng copy app-private, hoặc persist grant hợp lệ + fallback |
| Dùng `File(uri.path)` | Path của content URI không phải đường dẫn file thực | Dùng ContentResolver |
| Coi persist grant nghĩa là file vẫn tồn tại | File có thể bị xóa/cloud offline | Kiểm tra mở stream thực |
| Không thấy persisted grant thì kết luận mất quyền | Quyền tạm vẫn có thể hợp lệ | Thử đọc thực trong ngữ cảnh hợp lệ |
| Bắt mọi exception và báo “đã xóa tệp” | Che lỗi permission/I/O/provider | Phân loại nguyên nhân và dùng thông báo thận trọng |
| Gọi `openInputStream(uri)!!` | Stream null gây crash | Xử lý null |
| Chỉ kiểm `exists()` rồi tự tin upload | File có thể mất sau đó | Mở/đọc trong thao tác thật, bắt lỗi lần nữa |
| Cho Worker retry vô hạn khi thiếu quyền | Không tự tạo được grant; tốn pin/mạng | Ghi NEEDS_USER_ACTION, dừng lượt retry |
| Báo SYNCED sau khi chọn URI | Trạng thái server không được xác nhận | Chỉ sync thành công sau backend ACK |
| Lưu tệp duy nhất ở cacheDir | File dễ bị hệ thống dọn | Dùng filesDir cho bản sao lâu dài |
| Dùng tên từ provider làm file path | Path traversal, tên xung đột | Sinh UUID, kiểm đường dẫn nội bộ |
| Xóa file cuối ngay khi coroutine bị hủy | Có thể Room đã commit | Cleanup có điều kiện sau đối soát |
| Thay URI cũ trước khi kiểm URI mới | Mất khả năng khôi phục | Stage, verify, commit rồi dọn cũ |
| Coi tên file giống là đúng nội dung | Có thể đính nhầm file | So sánh hash/size nếu có, yêu cầu xác nhận |
| Tự chuyển tệp A sang note B khi đổi account | Rò rỉ dữ liệu | Scope theo account/note/session revision |
| Lưu dữ liệu ảnh trong Preferences DataStore | Không phù hợp với file lớn/quan hệ | Room metadata + filesDir data |
| Dùng cache thumbnail làm file gốc | Upload thiếu/hỏng dữ liệu | Giữ bản sao full content |
| Xóa attachment record khi remote download lỗi | Mất lịch sử và khả năng thử lại | Giữ metadata, ghi lỗi và retry hợp lý |
| Chọn lại file khác mà tự ghi đè remoteId cũ | Sai ngữ nghĩa attachment | Phân biệt phục hồi và thay nội dung |
| Chỉ test happy path | Không thấy lỗi quyền/cloud/process death | Test matrix đa tầng |

## 26. Bài thực hành: phục hồi tệp đính kèm trong sổ tay ngoại tuyến

Giả sử ứng dụng có hai tài khoản **A** và **B**, mỗi tài khoản có thể có ghi chú `noteId = 42`. Để đơn giản, **mọi tình huống A–H là độc lập**, được xét từ trạng thái mô tả ngay trong từng câu; không cộng dồn giữa các câu.

Các tệp có metadata:

| Attachment | Account/note | Storage kind | Đồng bộ server | Hiện tượng |
| --- | --- | --- | --- | --- |
| `att-1` | A / 42 | DOCUMENT_LINK | Chưa đồng bộ | `SecurityException` khi mở URI |
| `att-2` | A / 42 | DOCUMENT_LINK | Chưa đồng bộ | `FileNotFoundException` từ cloud provider |
| `att-3` | A / 42 | PRIVATE_COPY | Đã sync, có `remoteId` | File trong filesDir mất |
| `att-4` | A / 42 | PRIVATE_COPY | Chưa sync | File trong filesDir mất |
| `att-5` | B / 42 | PRIVATE_COPY | Đã sync | File còn nguyên |
| `att-6` | A / 42 | DOCUMENT_LINK | Chưa sync | persisted grant còn, provider đang offline |

**Giả định:** `att-1` đã từng chọn qua OpenDocument; `att-3` có bản server đủ quyền tải về khi A đăng nhập. Các tệp chưa đồng bộ **không có bản server được xác nhận**. Khi gọi lại nguồn ngoài, mọi lần đọc cần đi qua ContentResolver.

### Câu A — mất quyền URI

Người dùng mở `att-1`, ContentResolver ném `SecurityException`. Có được xóa attachment khỏi Room không? Nên hiển thị thao tác nào?

### Câu B — FileNotFound từ cloud

`att-2` trả `FileNotFoundException`. Có thể kết luận chắc file bị người dùng xóa chưa? Nêu hai nguyên nhân khác nhau và cách UI xử lý.

### Câu C — file local mất nhưng có server

`att-3` đã đồng bộ, có `remoteId`, nhưng file local không còn. Phương án khôi phục nào hợp lý? Điều kiện cần xác minh?

### Câu D — file local duy nhất mất

`att-4` chưa đồng bộ và file local đã mất. Ứng dụng có thể tự tải lại từ server không? UI nên nói gì?

### Câu E — hai tài khoản cùng noteId

Người dùng đang chọn lại file cho `att-1` của A nhưng đổi sang B. Picker trả URI sau khi đổi tài khoản. Có được dùng URI đó gắn vào ghi chú 42 của B không?

### Câu F — persisted grant và file không có

`att-6` vẫn xuất hiện trong `persistedUriPermissions`, nhưng provider cloud không đọc được file khi mất mạng. Có thể coi availability là ReadyLocal không? Có nên xóa persisted grant ngay không?

### Câu G — WorkManager

Worker chuẩn bị upload `att-1`, nhưng quyền URI đã bị thu hồi. Nên retry mỗi phút không giới hạn, hay ghi trạng thái chờ người dùng? Vì sao `Result.success()` của một lượt Worker có thể khác `attachment.syncState=SYNCED`?

### Câu H — hai chiến lược lưu file

So sánh lợi/hại giữa lưu liên kết `content://` bằng `OpenDocument` và nhập một bản sao vào `filesDir` khi người dùng cần gửi file bằng WorkManager vào ngày hôm sau.

### Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | Không xóa metadata. Báo **cần chọn lại tệp** bằng picker phù hợp; chỉ thay nguồn sau khi kiểm tra URI và đúng account/note. |
| **B** | Chưa thể kết luận chắc đã xóa. Có thể file bị xóa/di chuyển **hoặc** provider tạm offline/không cung cấp nội dung. Báo “nguồn không khả dụng”, cho Thử lại/Chọn lại. |
| **C** | Có thể tải lại bằng `remoteId` đã xác nhận sau khi kiểm phiên A, quyền truy cập, mạng, dung lượng, integrity và ghi file/Room. Không coi remoteId tự bảo đảm file còn. |
| **D** | Không có bản server xác nhận nên không thể tự tải lại. Báo bản sao chưa đồng bộ bị mất, đề nghị người dùng chọn lại tệp gốc nếu còn. |
| **E** | **Không.** Attachment thuộc A; phải đối chiếu account, noteId, attachmentId và session revision trước khi commit. |
| **F** | Không. Grant còn không chứng minh provider mở được. Giữ metadata/grant nếu còn nhu cầu liên kết; xử lý nguồn tạm không khả dụng và retry hợp lý. |
| **G** | Ghi **NEEDS_USER_ACTION** trong Room, không retry vô hạn. `Result.success()` có thể chỉ là “đã xử lý xong lượt Worker và ghi trạng thái chờ người dùng”, không phải upload thành công. |
| **H** | Liên kết ngoài ít tốn storage nhưng chịu rủi ro grant/provider. Bản sao filesDir tốn storage nhưng phù hợp offline và upload trì hoãn; vẫn cần xử lý file mất/hỏng và dọn orphan. |

### Bài tập lập trình

Hãy xây dựng ba thành phần:

1. **Repository:** hàm nhận `attachmentId`, `accountId`, `noteId`, đọc metadata Room rồi trả `AttachmentOpenResult` phù hợp khi URI thiếu quyền, provider không có nội dung hoặc file private mất.
2. **ViewModel:** chuyển kết quả thành `AttachmentRowUiState` có thông báo người dùng hiểu được; không gộp sync state và availability.
3. **WorkManager:** nếu thiếu quyền URI, ghi lỗi bền vững vào Room rồi kết thúc lượt xử lý không retry vô hạn. Nếu file đã đồng bộ trên server nhưng local mất, lên lịch tải lại theo ràng buộc mạng của người dùng.

**Kiểm tra đạt yêu cầu khi:** không trường hợp nào đánh dấu `SYNCED` trước server xác nhận, không xóa metadata khi nguồn ngoài lỗi, không lấy dữ liệu A sang B và không mất file cũ chỉ vì người dùng hủy chọn lại.

## 27. Checklist trước khi phát hành

- [ ] Phân biệt lưu liên kết ngoài với lưu bản sao app-private.
- [ ] Không dùng `File(uri.path)` cho `content://` URI.
- [ ] Đọc URI qua ContentResolver, xử lý null/SecurityException/FileNotFoundException/IOException.
- [ ] Không mặc định persisted grant chứng minh file vẫn còn.
- [ ] Không mặc định URI tạm còn quyền khi WorkManager chạy sau nhiều giờ.
- [ ] Chỉ lưu bytes file trong nơi phù hợp; metadata theo attachment/account/note ở Room.
- [ ] Thư mục lưu file có chính sách tên an toàn, giới hạn kích thước và kiểm định dạng.
- [ ] Import dùng file tạm, tránh hiển thị READY khi đang copy dở.
- [ ] Có quy trình dọn orphan không gây mất file import đang chạy.
- [ ] Có đường **Chọn lại tệp** khi mất quyền hoặc file nguồn không còn.
- [ ] Kiểm account/session revision khi callback picker hoặc copy trả kết quả muộn.
- [ ] Không tự thay nội dung chỉ vì file mới cùng tên với file cũ.
- [ ] Có đường **Tải lại** khi server thật sự có bản sao được xác nhận.
- [ ] WorkManager phân loại lỗi vĩnh viễn, lỗi tạm và lỗi cần người dùng.
- [ ] Không retry vô hạn khi thiếu quyền, không dùng token B cho tệp A.
- [ ] Không coi `Result.success()` là attachment đã đồng bộ.
- [ ] DataStore chỉ giữ các tùy chọn nhỏ; Room giữ metadata và hàng đợi.
- [ ] Test quyền bị thu hồi, file bị xóa, provider offline, file rỗng/quá lớn, process death.
- [ ] Test không hiển thị hoặc upload tệp của tài khoản khác.
- [ ] Không log access token, URI nhạy cảm hoặc nội dung tệp ra telemetry công khai.

## 28. Ghi nhớ

- **URI là tham chiếu, grant là quyền, bytes là dữ liệu**: chúng không đồng nhất và có thể mất hiệu lực ở những thời điểm khác nhau.
- **SecurityException** thường dẫn tới luồng cần quyền/chọn lại; **FileNotFoundException/IOException** không luôn đủ chứng minh file đã bị xóa.
- **persistedUriPermissions** chỉ giúp chẩn đoán trạng thái cấp quyền, không chứng minh tài liệu vẫn tồn tại.
- Tệp cần dùng trong công việc nền nên được **nhập vào app-private storage** khi còn quyền hoặc phải dựa trên một cơ chế quyền bền vững đã được hỗ trợ, vẫn kiểm tra mỗi lần mở.
- **Room** lưu attachment metadata, trạng thái khả dụng/đồng bộ và quan hệ ghi chú; **DataStore** lưu tùy chọn nhỏ; **WorkManager** xử lý upload/tải lại khi có điều kiện.
- Nếu bản sao local mất nhưng đã có **bản server xác nhận**, có thể tải lại sau khi kiểm quyền; nếu chưa sync và không còn bản gốc, **không được hứa phục hồi tự động**.
- **Chọn lại tệp** phải xác minh tài khoản, ghi chú và nội dung; không dùng cùng tên file làm bằng chứng.
- **Không xóa dữ liệu còn giá trị khi lỗi đọc**: giữ metadata, bản nháp, trạng thái queue và cung cấp đường sửa phù hợp.
- Kiểm thử cả **thu hồi quyền, provider offline, file rỗng, file quá lớn, xóa file, app bị kết thúc và callback muộn** để tránh mất dữ liệu.

### Tài liệu tham khảo

- [Android Developers — Access documents and other files from shared storage](https://developer.android.com/training/data-storage/shared/documents-files): Storage Access Framework, OpenDocument và URI.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video, quyền đọc và vòng đời quyền truy cập.
- [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result): Activity Result API và lifecycle.
- [Android Developers — Save files on device storage](https://developer.android.com/training/data-storage): app-specific files, internal và external storage.
- [Android Developers — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): đọc stream và quyền URI.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): metadata có quan hệ, Flow và transaction.
- [Android Developers — Preferences DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu tùy chọn nhỏ bất đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững và ràng buộc mạng.
- [Android Developers — Security tips](https://developer.android.com/privacy-and-security/security-tips): bảo vệ dữ liệu và truy cập vào tài nguyên.
