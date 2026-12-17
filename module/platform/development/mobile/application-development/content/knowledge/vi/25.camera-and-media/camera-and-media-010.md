# Xử lý ảnh giới hạn quyền, nội dung bị xóa và tệp không hợp lệ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **quyền chọn một số ảnh**, **quyền xem thư viện bị giới hạn**, **quyền truy cập từng URI/tài nguyên** và **quyền đọc toàn thư viện** trên Android/iOS.
- Thiết kế luồng thêm ảnh theo nguyên tắc **ít quyền nhất**, dùng Android Photo Picker, iOS PhotosPicker hoặc API truy cập thư viện theo đúng nhu cầu.
- Xử lý khi ảnh **bị xóa, di chuyển, không còn được cấp quyền, iCloud chưa tải về, provider ngừng hoạt động** hoặc user hủy chọn.
- Xác thực **định dạng thực, kích thước byte, chiều ảnh, số pixel, số frame, metadata**, không tin mỗi extension/MIME type hay lời khai của nhà cung cấp nội dung.
- Phòng tránh **out-of-memory, ảnh nén có kích thước bung cực lớn, dữ liệu hỏng/truncated, path traversal, tên tệp nguy hiểm và lộ EXIF/vị trí**.
- Nhập ảnh vào **vùng lưu trữ do app quản lý** với kích thước và quota giới hạn, xử lý **tệp tạm/commit metadata** và khôi phục sau process death.
- Tổ chức trạng thái nhập ảnh **Selected → Loading → Validating → Importing → Ready / NeedsReselection / Rejected**, đồng thời có UX cho mọi tình huống lỗi.
- Viết được **fake provider/unit tests, emulator/simulator integration tests, device tests và fault-injection tests** cho Android và iOS.
- Đánh giá sự khác nhau giữa **“đã lưu trên thiết bị”** và **“đã đồng bộ lên server”** khi ảnh thuộc một phiếu kiểm tra ngoại tuyến.

## 1. Đề bài xuyên suốt: đính kèm ảnh cho phiếu kiểm tra

Trong phạm vi học phần **MOBILE_APPLICATION_DEVELOPMENT**, ta xây ứng dụng native **Field Inspection** trên Android và iOS. Kỹ thuật viên đi hiện trường, tạo phiếu **EQ-204**, đính kèm ảnh thiết bị, lưu ngoại tuyến và gửi khi có mạng. Vì ảnh có thể chứa người, biển số hoặc vị trí GPS, ứng dụng phải bảo vệ quyền riêng tư và tránh giữ dữ liệu không cần thiết.

Yêu cầu giả định:

1. Mỗi phiếu chọn tối đa **5 ảnh**.
2. Mỗi tệp nhập vào có kích thước tối đa **12 MiB** ở dạng **đã chuẩn hóa để lưu**, không phải giới hạn chung cho mọi sản phẩm.
3. Ảnh đầu ra tối đa **3.000 × 3.000 pixel**, tối đa **9 triệu pixel** và được đưa về định dạng đầu ra được ứng dụng hỗ trợ; đây là **ngân sách ví dụ**, không phải giới hạn của hệ điều hành.
4. Người dùng có thể chọn từ thư viện hoặc chụp ảnh mới; **không cần quyền duyệt tất cả ảnh** chỉ để đính kèm vài ảnh.
5. Nếu ảnh vừa chọn bị xóa hoặc không còn được cấp quyền trước khi sao chép, app báo lỗi rõ và cho chọn lại.
6. Nếu ảnh là HEIC/HEIF hoặc một dạng ảnh khác app hỗ trợ giải mã, cần chuyển đổi/cấp representation phù hợp với backend. Nếu không hỗ trợ, phải báo lý do thay vì gắn extension giả.
7. Bản nháp có thể mở lại sau khi process bị kết thúc, vì tệp ảnh đã được nhập vào vùng app quản lý và metadata đã commit.
8. Không đưa ảnh đầy đủ, EXIF GPS hoặc đường dẫn riêng tư vào crash/analytics SDK.

### 1.1. Ba tình huống phải giải quyết

**Tình huống A — Quyền chỉ giới hạn vài ảnh:** người dùng chọn đúng hai ảnh trong Photo Picker; họ không cấp quyền duyệt toàn bộ thư viện. Ứng dụng vẫn phải nhập được **hai ảnh đã chọn** mà không yêu cầu truy cập toàn thư viện.

**Tình huống B — Nội dung không còn:** người dùng chọn ảnh N, app giữ URI hoặc placeholder, rồi ảnh bị xóa hoặc provider không còn cung cấp nội dung. Khi đọc lại, hệ điều hành trả lỗi hoặc không có dữ liệu. App phải hiển thị **Cần chọn lại** mà không xóa các ảnh khác đã nhập thành công.

**Tình huống C — Tệp không hợp lệ:** một file tên `image.jpg` nhưng thực chất không phải JPEG, hoặc kích thước bung lên hàng trăm megapixel dù byte nén nhỏ. App phải từ chối hoặc xử lý an toàn **trước khi giải mã đầy đủ**.

### 1.2. Ví dụ dữ liệu tự chứa

~~~text
Inspection:       EQ-204
Attachment ID:    716d6c0c-ae88-4c89-a643-e66c64c95eab
Source:           selected photo (system picker)
Provider name:    photo_sample_01.heic (untrusted)
Provider URI:     ephemeral / not business identity
Local file:       app-private/images/716d6c0c-...jpg
Local state:      Ready
Remote state:     PendingSync
Raw byte count:   determined by bounded stream
Output byte count:checked against 12 MiB policy
Pixel dimensions:validated before full decode
~~~

ID và tên tệp trên là dữ liệu **giả định**. `attachmentId` do app cấp, không lấy từ tên do provider trả về. Nếu app còn dùng server, cần thêm định danh operation/idempotency riêng; không dùng URI của thư viện như khóa business lâu dài.

### 1.3. Tiêu chí nghiệm thu

| Given–When | Kết quả đúng |
| --- | --- |
| Chỉ chọn hai ảnh | Nhập được hai ảnh đó, không xin full-library permission |
| Hủy picker | Không tạo attachment rỗng, không báo lỗi nghiêm trọng |
| Mất quyền trong lúc import | Từng item thành NeedsReselection, các ảnh khác không bị mất |
| Ảnh nguồn bị xóa trước khi đọc | Không crash; có nút chọn lại |
| Ảnh chỉ có trên cloud, offline | Loading thất bại có thể phục hồi, không báo file hỏng vô căn cứ |
| File giả JPEG, dữ liệu không phải ảnh | RejectedInvalidFile, không thử upload |
| File có ảnh kích thước bung quá giới hạn | Từ chối trước khi cấp bitmap lớn |
| Process chết trước khi commit | Dọn tệp tạm/orphan theo policy; không báo Ready giả |
| Process chết sau commit | Mở lại hiển thị ảnh local đã nhập, không lệ thuộc thư viện nguồn |
| Tệp local bị xóa/corrupt sau khi commit | Báo LocalMissing/Corrupt, không hiện thumbnail cũ như ảnh hợp lệ |
| Upload thất bại | Ảnh đã lưu local vẫn còn; PendingSync khác LocalSaved |

## 2. Bốn khái niệm cần phân biệt

### 2.1. Quyền, lựa chọn, khả dụng và sở hữu bản sao

| Thuật ngữ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Library authorization** | iOS Photos authorization limited/full | App có phạm vi truy vấn thư viện theo API |
| **Per-item selection/access** | Android Photo Picker URI, iOS PhotosPickerItem | User cung cấp quyền/đối tượng được chọn |
| **Source availability** | URI còn mở được, iCloud representation tải xong | Nguồn **hiện có thể đọc**; có thể thay đổi |
| **App-owned copy** | Tệp ảnh trong app-private storage | App quản lý lifecycle tệp sau khi nhập thành công |

**Có quyền không có nghĩa tài nguyên còn tồn tại.** User có thể xóa ảnh, ngắt đồng bộ cloud, di chuyển tài liệu hoặc provider có lỗi. Ngược lại, **mất quyền truy cập thư viện không nhất thiết xóa bản sao đã nhập hợp lệ** trong vùng riêng của app; việc giữ/xóa bản sao đó phải theo chính sách sản phẩm và yêu cầu của người dùng.

### 2.2. “Selected” không có nghĩa “Ready”

~~~mermaid
flowchart LR
    PICK["User chọn ảnh"] --> HANDLE["URI / PhotosPickerItem"]
    HANDLE --> OPEN{"Có đọc được source?"}
    OPEN -->|Không| RESELECT["NeedsReselection / Retry"]
    OPEN -->|Có| VALIDATE{"Valid, within budget?"}
    VALIDATE -->|Không| REJECT["Rejected + giải thích"]
    VALIDATE -->|Có| COPY["Normalize + app-private copy"]
    COPY --> COMMIT{"File + metadata committed?"}
    COMMIT -->|Không| ERROR["ImportFailed / cleanup"]
    COMMIT -->|Có| READY["LocalReady"]
    READY --> SYNC["PendingSync / Synced (optional)"]
~~~

**URI hoặc `PhotosPickerItem` là một handle đến nội dung**, không phải bản cam kết vĩnh viễn rằng byte của ảnh sẽ ở đó. **Ảnh “đã lưu trên thiết bị”** là sau khi bản sao app quản lý vượt qua các bước validation và được commit.

### 2.3. Local copy và upload là hai giao dịch khác nhau

~~~text
Source / Picker
  -> Import temporary file
  -> Validate + normalize
  -> Atomic file publish + metadata commit
  -> LocalReady / PendingSync
  -> Background upload with stable attachmentId
  -> Server ACK
  -> Synced
~~~

“Đã chọn ảnh” khác “Đã lưu ảnh”. “Đã lưu ảnh” khác “Đã tải ảnh lên server”. Không gộp các trạng thái này thành một Boolean `success`.

### 2.4. Bản sao local có thể cần chính sách xóa riêng

Ví dụ người dùng xóa ảnh trong Photos:

- Nếu app **chưa nhập** và vẫn chỉ giữ handle: ảnh có thể không còn để đọc → hỏi chọn lại.
- Nếu app **đã nhập và người dùng biết rõ là một bản sao đính kèm trong phiếu**: bản sao đó vẫn thuộc phiếu theo chính sách app; xóa ở thư viện nguồn không tự đồng nghĩa yêu cầu xóa khỏi phiếu.
- Nếu người dùng xóa attachment khỏi phiếu: app phải xóa bản sao/local metadata và xử lý server copy theo policy.

Không xóa một cách âm thầm bản ghi công việc đã lưu chỉ vì ảnh gốc không còn; cũng không giữ bản sao vô hạn khi user đã yêu cầu xóa.

## 3. Threat model và các rủi ro kỹ thuật

### 3.1. Nội dung từ picker là đầu vào không tin cậy

Ngay cả hệ thống picker chính thức cũng có thể trả nội dung đến từ cloud provider hoặc ứng dụng khác. App không nên xem **tên tệp, MIME type, kích thước khai báo, metadata EXIF** là sự thật đã được xác minh.

Các rủi ro:

- Tệp bị đổi tên thành `.jpg` nhưng chứa nội dung không phải ảnh.
- File bị cắt (truncated), corrupt header/frames.
- Ảnh nén rất nhỏ nhưng **kích thước giải mã cực lớn**.
- Provider trả size `null`/`-1` hoặc metadata sai.
- Provider ngừng hoạt động, URI mất hiệu lực, media bị xóa/di chuyển.
- Format được hệ điều hành giải mã nhưng backend không nhận.
- EXIF chứa GPS, device model, thời gian và thông tin khác.
- Ảnh có embedded metadata, profile, orientation hoặc nhiều frames làm preview sai.
- Process chết khi đang copy khiến tệp tạm bị bỏ lại.

### 3.2. Hậu quả của xử lý sai

| Rủi ro | Hậu quả |
| --- | --- |
| Giữ URI thay vì bản sao cho tác vụ nền | Worker không đọc được ảnh sau reboot/quyền đổi |
| `BitmapFactory.decodeStream` không kiểm kích thước | OOM/ANR hoặc app bị OS kill |
| Load toàn file bằng `Data(contentsOf:)` không giới hạn | Spike memory, crash |
| Tin `displayName` làm file path | Path traversal/collision, ghi đè dữ liệu |
| Tin header MIME | Upload nội dung không hợp lệ hoặc không tương thích |
| Ghi file và DB không có reconciliation | File orphan hoặc metadata trỏ tới file thiếu |
| Gửi ảnh nguyên bản kèm EXIF | Lộ vị trí và metadata không cần |
| Gộp lỗi cloud offline với “file hỏng” | User bị hướng dẫn sai, phải chọn lại không cần |

### 3.3. Không dùng phân loại lỗi quá mức xác quyết

Nếu `ContentResolver.openInputStream(uri)` ném một lỗi, app **không phải lúc nào cũng biết chắc ảnh đã bị xóa**; có thể là mất quyền, provider lỗi, media offline hoặc file thực sự không còn. Nên phân biệt:

~~~text
PermissionLost
SourceUnavailable
CloudDownloadPendingOrFailed
UnsupportedFormat
InvalidContent
TooLarge
DecodeFailed
StorageFailed
Cancelled
~~~

Thông báo UX tương ứng: **“Không thể đọc ảnh này. Hãy thử lại hoặc chọn ảnh khác.”**; chỉ nói “Ảnh đã bị xóa” khi có bằng chứng đủ rõ.

## 4. Quyết định API theo mục đích

### 4.1. Android

| Nhu cầu | API nên cân nhắc | Phạm vi quyền |
| --- | --- | --- |
| Chọn vài ảnh/video | **Android Photo Picker** qua Activity Result APIs | User chọn từng item, thường không cần quyền media toàn thư viện |
| Chọn tài liệu từ provider | Storage Access Framework `ACTION_OPEN_DOCUMENT` | User chọn từng URI; có cơ chế persistable grant theo contract |
| Trình duyệt toàn bộ thư viện media do app tự làm | MediaStore và quyền media thích hợp | Android 14+ phải xử lý Selected Photos Access/partial access |
| Chụp ảnh mới | CameraX/camera app qua `TakePicture` + `FileProvider` | Phụ thuộc cách dùng camera, URI output và permission contract |
| Dùng ảnh đã nhập cho upload offline | App-private storage + metadata | Không phụ thuộc grant của thư viện gốc nữa |

### 4.2. iOS

| Nhu cầu | API nên cân nhắc | Phạm vi quyền |
| --- | --- | --- |
| User chọn ảnh bằng SwiftUI | **PhotosPicker** (`PhotosUI`) | Truy cập item user chọn; không tự yêu cầu full library authorization |
| User chọn media qua UIKit | `PHPickerViewController` | Quy trình picker cấp selected representations |
| Truy vấn/quản lý thư viện ảnh rộng | `PhotoKit/PHPhotoLibrary` | `authorized`, `limited`, `denied`, `restricted` ... |
| User chọn tệp từ Files/cloud | `fileImporter`/document picker + security-scoped access khi cần | Handle đến document có thể thay đổi/hết quyền |
| Chụp ảnh mới | AVFoundation hoặc system camera UI theo use case | Camera purpose string và quyền thích hợp |
| Dùng ảnh lâu dài sau khi người dùng rời picker | App-container file + metadata | Bản sao đã nhập độc lập hơn với thư viện |

**Không nhầm limited photo-library authorization với việc user chọn ảnh qua PhotosPicker.** Picker có thể cho user chọn một representation theo cơ chế riêng, trong khi `PHPhotoLibrary.authorizationStatus(for: .readWrite) == .limited` mô tả quyền của app khi dùng PhotoKit để truy cập thư viện.

## 5. Kiến trúc giải quyết các trường hợp khó

~~~mermaid
flowchart TB
    A["Android Photo Picker / SAF / Camera"] --> N["Android importer adapter"]
    I["iOS PhotosPicker / fileImporter / Camera"] --> N2["iOS importer adapter"]
    N --> PORT["Read source stream / representation"]
    N2 --> PORT
    PORT --> LIMIT["Bounded bytes + sniff/parse headers"]
    LIMIT --> DECODE["Safe decode + orientation + resize"]
    DECODE --> PRIVATE["App-private temporary output"]
    PRIVATE --> VERIFY["Verify output bytes + hash"]
    VERIFY --> PUBLISH["Publish local file"]
    PUBLISH --> META["Commit metadata DB"]
    META --> UI["LocalReady + preview"]
    META --> QUEUE["Optional durable upload queue"]
    META --> RECON["Orphan cleanup / repair on restart"]
~~~

### 5.1. Những tầng không nên trộn

1. **Picker adapter**: cung cấp handle user đã chọn, không giả định nội dung đọc được.
2. **Source reader**: mở stream/representation và chuyển lỗi OS thành error taxonomy.
3. **Validator/normalizer**: giới hạn bytes, format, pixels, orientation và metadata.
4. **Local file store**: lưu tệp đã được kiểm chứng bằng tên do app tạo.
5. **Repository**: commit attachment metadata và trạng thái xử lý.
6. **UI state owner**: báo loading/error và cho retry/reselect.
7. **Background sync**: chỉ đọc file local đã Ready, không đọc lại URI gốc nếu không cần.

### 5.2. Một bản ghi metadata mẫu

~~~text
AttachmentRecord
  attachmentId:      UUID
  inspectionId:      "EQ-204"
  state:             Importing | Ready | NeedsReselection | Rejected
  localRelativePath: "images/<generated-id>.jpg" (only when Ready)
  outputMime:        "image/jpeg"
  byteLength:        verified output bytes
  widthPx,heightPx:  verified decoded output
  sha256:            hash of normalized output
  createdAt:         timestamp
  sourceType:        PhotoPicker | Camera | Document
  syncState:         PendingSync | Syncing | Synced (optional)
~~~

**Không cần lưu full source URI, original filename hoặc raw EXIF vào database** nếu app đã có bản sao local và không có business requirement. Nếu cần giữ provenance để phục hồi, áp chính sách hạn chế, mã hóa/phân quyền và retention tương ứng.

### 5.3. Các bất biến dữ liệu

- **I1:** `state=Ready` chỉ khi `localRelativePath` trỏ tới file thuộc vùng app quản lý, có output hợp lệ tại thời điểm commit.
- **I2:** Không tạo attachment business từ một picker cancellation.
- **I3:** Không dùng tên tệp, đường dẫn hoặc URI do provider cung cấp làm đích ghi trực tiếp.
- **I4:** Một item lỗi không được xóa/rollback các item khác đã nhập thành công trừ khi UX định nghĩa import nguyên lô atomic.
- **I5:** Sau process death phải có **reconciliation** vì database transaction không bao trùm filesystem.
- **I6:** Một upload nhận file đúng `attachmentId`/revision; ACK cũ không đánh dấu nội dung mới đã sync.
- **I7:** Tệp nguồn quá lớn/không hợp lệ không đi tới trạng thái Ready hoặc backend upload.
- **I8:** Không hiển thị Saved/Synced chỉ vì picker trả URI hoặc preview còn trong memory cache.

## 6. Trạng thái nhập ảnh và cách người dùng phục hồi

### 6.1. Một state machine có nhánh lỗi cụ thể

~~~mermaid
stateDiagram-v2
    [*] --> WaitingForSelection
    WaitingForSelection --> Selected: picker returned item
    WaitingForSelection --> WaitingForSelection: picker cancelled
    Selected --> Reading: start import
    Reading --> Validating: data available
    Reading --> NeedsReselection: access lost / source missing
    Reading --> RetryLater: temporary cloud / provider failure
    Validating --> Rejected: invalid / unsupported / too large
    Validating --> Normalizing: accepted
    Normalizing --> ImportFailed: decoder / storage error
    Normalizing --> Committing: output produced
    Committing --> LocalReady: file and DB committed
    Committing --> ImportFailed: persistence failure
    LocalReady --> [*]
    NeedsReselection --> WaitingForSelection: user reselects
    RetryLater --> Reading: retry with current handle if valid
    Rejected --> WaitingForSelection: select a different file
    ImportFailed --> WaitingForSelection: retry or reselect
~~~

**Chú ý:** nhiều API không cho biết chắc “deleted” hay “permission revoked”; khi không phân biệt được, biểu diễn `SourceUnavailable` cùng nguyên nhân kỹ thuật được giữ nội bộ, UX chọn thông báo tổng quát. Trạng thái `RetryLater` chỉ dùng khi có lý do tin lỗi tạm thời, không chạy retry vô hạn với URI hỏng.

### 6.2. Các thuộc tính trạng thái không nên gộp

~~~text
Local import status:
  NotSelected / Reading / Rejected / Ready / Missing

Cloud upload status:
  NotQueued / Pending / Uploading / Synced / Failed

Permission context:
  PerItemSelected / LimitedLibrary / FullLibrary / Denied / Unknown
~~~

Ba trục này độc lập. Một ảnh có thể `LocalReady + PendingSync` trong khi user đã chuyển Photos permission từ Full sang Limited. Một ảnh đã nhập vẫn có thể mở từ local file, tùy chính sách retention, mà không cần xin lại quyền thư viện.

### 6.3. Tránh mất ảnh khác khi một ảnh lỗi

Giả sử user chọn A, B, C:

~~~text
A: nhập thành công -> LocalReady
B: bị xóa trước khi đọc -> NeedsReselection
C: kích thước bung quá lớn -> RejectedTooLarge
~~~

UI nên giữ A, hiển thị trạng thái riêng của B và C, cho chọn ảnh thay thế trong giới hạn 5. Nếu nghiệp vụ yêu cầu cả lô cùng thành công mới commit, phải **quy định trước UX atomic batch**, bảo vệ tệp đã import trong quá trình rollback và không nói A đã Saved quá sớm.

### 6.4. Chống kết quả bất đồng bộ cũ ghi đè lần chọn mới

~~~text
T0: user chọn ảnh A, importJob=17
T1: user chọn ảnh B thay A, importJob=18
T2: import A trả success muộn
T3: import B vẫn đang chạy
~~~

Nếu UI chỉ lưu một Boolean `loading`, kết quả A có thể được hiển thị như ảnh B. Dùng **selectionGeneration/importJobId/attachmentId** để chỉ áp kết quả đúng lựa chọn hiện tại; đồng thời quyết định có xóa bản local orphan của A không.

## 7. Android: Photo Picker để chọn đúng ảnh, không xin quyền rộng

### 7.1. Luồng chuẩn

Với nhu cầu chỉ đính kèm vài ảnh, dùng **Android Photo Picker** qua AndroidX Activity Result APIs. Hệ thống hiển thị UI chọn media và trả các `Uri` được cấp phạm vi truy cập thích hợp. Phần lớn luồng này **không cần app xin `READ_MEDIA_IMAGES` hoặc quyền truy cập toàn thư viện**.

~~~text
User taps "Thêm ảnh"
  -> Photo Picker displays available images
  -> User selects up to 5 images
  -> App receives list of content Uris
  -> Repository imports/validates each into app-private files
  -> UI shows LocalReady only after commit
~~~

### 7.2. Mẫu Kotlin + Jetpack Compose

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddInspectionPhotos(
    onSelected: (List<Uri>) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickMultipleVisualMedia(5)
    ) { uris ->
        // Empty list = user cancelled or selected nothing.
        if (uris.isNotEmpty()) onSelected(uris.take(5))
    }

    Button(onClick = {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Thêm ảnh")
    }
}
~~~

Ứng dụng vẫn phải **kiểm tra tổng số ảnh đã có + số ảnh mới ≤ 5**; việc `take(5)` trong callback không thay validate business count. Với các fallback pickers/Android versions, hành vi chọn và số lượng cần được kiểm thử trên bản OS mục tiêu. Không tạo `Uri` giả để điền đủ số lượng.

### 7.3. Không đọc nội dung trên main thread

`onSelected` nên chuyển danh sách URI đến ViewModel/repository, rồi chạy import trên dispatcher phù hợp, có progress/cancellation:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun importPickedImage(
    uri: Uri,
    importer: ImageImporter
): ImportResult = withContext(Dispatchers.IO) {
    importer.import(uri)
}
~~~

Đây là **hợp đồng ví dụ**; `ImageImporter`/`ImportResult` được định nghĩa ở phần sau, không phải API hệ điều hành. Nếu người dùng bấm Back trong lúc đang copy, ứng dụng cần quyết định **hủy và dọn temp** hoặc **tiếp tục để lưu nháp**, không tự coi coroutine cancellation là rollback filesystem.

### 7.4. Photo Picker có fallback theo môi trường

AndroidX Photo Picker có thể sử dụng phương án fallback phù hợp với thiết bị và khả năng hệ thống. Không viết code giả định mọi URI luôn có cùng authority/scheme hay mọi phiên bản luôn triển khai picker giống nhau.

Kiểm tra:

- Android phiên bản mới và cũ còn hỗ trợ.
- Device có/không có hỗ trợ picker hiện đại theo tài liệu.
- Ứng dụng picker/cloud provider khác nhau.
- User hủy, chọn trùng, chọn ít hơn tối đa.
- Ảnh trên cloud chưa được tải cục bộ.

### 7.5. Không dùng URI làm tên file hoặc identity

Sai:

~~~kotlin
// Không nên:
// File(context.filesDir, uri.lastPathSegment ?: "photo.jpg")
~~~

`lastPathSegment` có thể chứa giá trị không an toàn/không ổn định, không có nghĩa đó là filename thật và có thể trùng. Đúng hơn:

~~~kotlin
import java.util.UUID

val attachmentId = UUID.randomUUID().toString()
val localName = attachmentId + ".jpg"
~~~

Đích lưu nằm dưới thư mục được app kiểm soát; URI chỉ dùng **để mở source stream**.

## 8. Android 14+: Selected Photos Access khác với system Photo Picker

Android 14 (API 34) giới thiệu **Selected Photos Access** cho những ứng dụng có nhu cầu truy cập media qua quyền của hệ thống. Nếu app duy trì một **gallery riêng** và xin quyền đọc ảnh/video, người dùng có thể chỉ cho phép một phần ảnh thay vì tất cả. Các chi tiết phụ thuộc target SDK, manifest và compatibility mode. Xem [hướng dẫn Android về quyền chọn một phần ảnh](https://developer.android.com/about/versions/14/changes/partial-photo-video-access).

### 8.1. So sánh hai mô hình

| | **System Photo Picker** | **Gallery tự viết, dùng media permissions** |
| --- | --- | --- |
| Ai chọn ảnh? | UI hệ thống | UI của app |
| Nguồn truy cập | Per-selection URI | Query media trong phạm vi OS đã cấp |
| Có cần full media permission chỉ để chọn vài ảnh? | Thường không | Không nên dùng quyền rộng nếu không cần |
| Android 14 Selected Photos Access | Không đồng nghĩa cùng cơ chế permission | Phải xử lý partial access và reselection nếu áp dụng |
| Sau khi quyền thay đổi | URI có thể không còn đọc được tùy grant/source | Query lại MediaStore/permission state |

### 8.2. Ba trạng thái quyền cần thiết cho gallery tự viết

~~~text
FullAccess:
  App được phép query phạm vi media tương ứng theo OS.

PartialAccess:
  App chỉ được đọc media hiện nằm trong phạm vi user chọn.

Denied:
  App không được duyệt media theo permission yêu cầu.
~~~

**Không lưu lâu dài một Boolean `hasAllPhotos` trong SharedPreferences/DataStore** rồi không kiểm lại. Khi app resume, user có thể đã thu hẹp quyền ở Settings, permissions bị reset hoặc danh sách media được chọn thay đổi.

### 8.3. Android 14+ permission liên quan

Với gallery tự viết, app cần đánh giá quyền `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` và `READ_MEDIA_VISUAL_USER_SELECTED` theo Android/target API/compatibility mode. Đừng copy bộ quyền sang Photo Picker chỉ vì muốn “an toàn”; điều đó có thể làm UX xấu hơn và tăng bề mặt quyền.

Nếu app chỉ có chức năng **đính kèm 5 ảnh**, kiến trúc ưu tiên vẫn là **system picker + nhập bản sao local**.

### 8.4. Khi một item biến mất khỏi danh sách cấp quyền

Nếu người dùng thu hẹp từ 20 ảnh xuống 2 ảnh:

- Refresh query từ MediaStore thay vì tin cached list.
- Không hiển thị thumbnail cũ như thể ảnh vẫn được đọc từ source.
- Nếu attachment đã Ready trong app-private storage, có thể tiếp tục dùng bản local theo chính sách sản phẩm.
- Nếu còn handle cần đọc chưa nhập, đánh dấu NeedsReselection/PermissionLost.
- Cung cấp UI **“Chọn thêm ảnh”**, không cố lấy quyền toàn thư viện.

## 9. Android: vòng đời URI grant và nội dung bị xóa

### 9.1. Quyền URI có thể tồn tại ngắn hơn công việc cần làm

Theo [tài liệu Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker), Photo Picker có cơ chế cấp quyền truy cập theo thời hạn; nếu cần long-running work, có thể giữ **persistable URI grant** bằng `takePersistableUriPermission` khi loại URI/grant hỗ trợ. Tuy vậy, **grant lâu dài không bảo đảm nguồn còn tồn tại**: ảnh hoặc tài liệu bị xóa/di chuyển vẫn có thể không đọc được, như [Android Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files) lưu ý.

Ví dụ:

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun tryPersistPhotoReadGrant(
    context: Context,
    uri: Uri
): Boolean = try {
    context.contentResolver.takePersistableUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
    true
} catch (_: SecurityException) {
    false // Grant không còn hoặc URI này không hỗ trợ persist.
} catch (_: IllegalArgumentException) {
    false // Không có persistable grant hợp lệ.
}
~~~

**Không gọi helper này như một bảo đảm vĩnh viễn.** Một số nguồn/contract không cho persist grant, và việc giữ nhiều grants có quota/giới hạn. Nếu đã nhập bản sao local, cân nhắc **releasePersistableUriPermission** đúng URI/flags khi không còn cần, thay vì tích lũy grants không giới hạn.

### 9.2. Quy tắc quyết định copy hay giữ URI

| Nhu cầu | Chiến lược |
| --- | --- |
| Preview ngay vài giây | Có thể đọc trực tiếp bằng URI, xử lý lỗi |
| Upload trong tương lai khi app offline | **Ưu tiên nhập bản sao local** trước khi enqueue |
| Ứng dụng chỉnh sửa tài liệu tại nguồn | Dùng SAF + persistable grant khi đúng use case và provider hỗ trợ |
| Chỉ giữ URI/ID qua process death | Có thể mất truy cập dù handle string còn |
| Người dùng xóa ảnh trong provider | Grant không “phục sinh” tài nguyên đã xóa |

### 9.3. Lỗi khi mở source stream

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.FileNotFoundException
import java.io.IOException

sealed interface ReadSourceError {
    data object LostPermission : ReadSourceError
    data object Unavailable : ReadSourceError
    data object TemporaryIO : ReadSourceError
}

fun classifySourceFailure(error: Throwable): ReadSourceError =
    when (error) {
        is SecurityException -> ReadSourceError.LostPermission
        is FileNotFoundException -> ReadSourceError.Unavailable
        is IOException -> ReadSourceError.TemporaryIO
        else -> ReadSourceError.Unavailable
    }
~~~

**Đây là phân loại thận trọng, không phải chẩn đoán chắc chắn.** `FileNotFoundException` có thể do provider hoặc source bị xóa; `IOException` có thể do lỗi cố định. Lưu nguyên nhân kỹ thuật vào diagnostics đã được làm sạch, dùng thông báo tổng quát trong UX.

### 9.4. Không coi metadata còn nghĩa là byte còn

Một query tới provider có thể trả tên, MIME, size hoặc thumbnail cache, trong khi `openInputStream` không đọc được. Ngược lại, metadata có thể trống mà stream vẫn hợp lệ. **Quyết định import phải dựa vào byte đọc được và decoded output hợp lệ**, không phải chỉ một con trỏ trong MediaStore.

## 10. Android: đọc nguồn thành tệp tạm với giới hạn byte

### 10.1. Vì sao không dùng readBytes() vô giới hạn?

Sai:

~~~kotlin
// Không dùng trực tiếp cho tệp từ nguồn không tin cậy:
// val bytes = contentResolver.openInputStream(uri)!!.readBytes()
~~~

Một provider có thể trả stream hàng trăm MiB hoặc size metadata không chính xác. `readBytes()` cấp bộ nhớ cho toàn bộ nội dung trước khi app kịp kiểm tra, dễ OOM. Cần **đọc từng chunk, đếm tổng byte bằng Long và dừng khi vượt ngân sách**.

### 10.2. Chính sách đầu vào ví dụ

~~~text
MAX_SOURCE_BYTES     = 40 MiB
MAX_DECODE_PIXELS    = 40,000,000
MAX_DECODE_AXIS      = 20,000 px
MAX_OUTPUT_AXIS      = 3,000 px
MAX_OUTPUT_PIXELS    = 9,000,000
MAX_OUTPUT_BYTES     = 12 MiB
MAX_ATTACHMENTS      = 5 per inspection
SUPPORTED_OUTPUT     = image/jpeg
~~~

Các giới hạn trên chỉ minh họa một sản phẩm. Có ảnh nguồn 20–30 MiB được xử lý ra JPEG 2 MiB; cũng có ảnh nén 100 KiB bung thành hàng trăm megapixel nên vẫn phải từ chối. **Giới hạn byte nén và giới hạn pixel giải mã giải quyết hai rủi ro khác nhau**.

### 10.3. Code đọc bounded stream

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

class SourceTooLarge : IOException("Source exceeds limit")
class SourceEmpty : IOException("Source has no bytes")
class SourceNotOpenable : IOException("No source stream")

suspend fun copyUriWithLimit(
    resolver: ContentResolver,
    uri: Uri,
    destination: File,
    maxBytes: Long = 40L * 1024L * 1024L
): Long {
    require(maxBytes > 0)
    var completed = false
    try {
        val input = resolver.openInputStream(uri)
            ?: throw SourceNotOpenable()
        input.use { source ->
            FileOutputStream(destination).use { target ->
                val buffer = ByteArray(64 * 1024)
                var total = 0L
                while (true) {
                    currentCoroutineContext().ensureActive()
                    val n = source.read(buffer)
                    if (n == -1) break
                    if (n == 0) continue
                    total += n.toLong()
                    if (total > maxBytes) throw SourceTooLarge()
                    target.write(buffer, 0, n)
                }
                if (total == 0L) throw SourceEmpty()
                // File durability is separate from Room transaction.
                target.fd.sync()
                completed = true
                return total
            }
        }
    } finally {
        if (!completed) destination.delete()
    }
}
~~~

**Các giả định của mẫu:**

- `destination` là đường dẫn tạm **do app tự tạo trong app-private storage**, không lấy từ filename/URI bên ngoài.
- Gọi hàm từ `Dispatchers.IO`; không giữ UI thread khi provider chậm.
- Source từ `content://` có thể báo SecurityException, FileNotFoundException hoặc IOException. Call site phải phân loại và hiển thị UX có thể phục hồi.
- Có thể cần xử lý trường hợp một provider bất thường liên tục trả `read(...) == 0`; production có thể thêm timeout/no-progress guard, hoặc dùng descriptor API phù hợp. Coroutine cancellation không buộc một provider đang block vô hạn phải thoát ngay.
- `FileDescriptor.sync()` giúp durability cho file theo filesystem, nhưng **không thể biến cặp file+DB thành một giao dịch ACID chung**.
- Giới hạn `40 MiB` là input budget; byte output còn phải kiểm tra riêng.

### 10.4. Không tuyệt đối tin OpenableColumns.SIZE

Provider có thể trả:

~~~text
DISPLAY_NAME = photo.jpg
SIZE         = null
MIME         = image/jpeg
~~~

Hoặc khai size 2 MiB nhưng stream thực là 50 MiB. Metadata chỉ hỗ trợ hiển thị/early rejection; **vòng đọc bounded là chốt chặn cuối** cho byte count.

### 10.5. Nếu provider hỏng giữa chừng

~~~text
read 200 KiB -> read 300 KiB -> IOException
~~~

Tệp `destination` chỉ chứa một phần ảnh, phải được **xóa khỏi tạm**, không đưa vào decoder/upload như Ready. User được xem thông báo:

> Không thể đọc hết ảnh này. Hãy thử lại hoặc chọn ảnh khác.

Nếu provider là cloud storage và có bằng chứng mất mạng tạm thời, có thể hiển thị **“Ảnh chưa tải về được. Hãy thử lại khi có mạng.”** Không suy ra provider đã xóa ảnh chỉ từ một lần IOException.

## 11. Android: kiểm tra header, kích thước và giải mã có giới hạn

### 11.1. Không chỉ dựa vào extension và MIME

Một tệp có tên `portrait.jpg` có thể chứa PNG, HEIC, PDF hoặc bytes ngẫu nhiên. Thứ tự:

1. Dùng provider type/extension **chỉ làm hint**.
2. Dùng decoder/header parser tin cậy của OS trên bytes thật để nhận dạng.
3. Kiểm tra pixel dimensions trước khi cấp bitmap lớn.
4. Giới hạn kích thước output và format đầu ra.
5. Nếu decoder báo không hỗ trợ/hỏng, từ chối an toàn.

**Magic bytes** cũng không là bằng chứng tuyệt đối cho ảnh hợp lệ: một tệp có vài byte đầu đúng nhưng nội dung sau corrupt vẫn có thể thất bại khi giải mã. Không viết một parser nhị phân tự chế cho mọi format nếu OS/SDK tin cậy đã có.

### 11.2. ImageDecoder với header callback

Trên Android API 28+ có `ImageDecoder`. Ví dụ sau chặn ảnh quá lớn **trước khi cấp output bitmap**, chỉ áp dụng cho input file đã copy bounded:

~~~kotlin
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.os.Build
import java.io.File
import java.io.IOException
import kotlin.math.max
import kotlin.math.roundToInt

fun decodeForSafePreview(input: File): Bitmap {
    require(Build.VERSION.SDK_INT >= 28)
    val source = ImageDecoder.createSource(input)

    return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
        val w = info.size.width
        val h = info.size.height

        if (w <= 0 || h <= 0 ||
            w > 20_000 || h > 20_000 ||
            w.toLong() * h.toLong() > 40_000_000L
        ) {
            throw IOException("Image dimensions exceed policy")
        }

        val scale = minOf(
            1.0,
            3_000.0 / max(w, h).toDouble()
        )
        val outW = max(1, (w * scale).roundToInt())
        val outH = max(1, (h * scale).roundToInt())

        decoder.setTargetSize(outW, outH)
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
    }
}
~~~

**Điều kiện:** đoạn code dành cho **API 28+**. Nếu hỗ trợ API cũ hơn, cần một decoder/fallback phù hợp, vẫn phải đọc bounds trước khi full decode (ví dụ BitmapFactory.Options.inJustDecodeBounds và sampled decode). Hãy dùng các API thực tế theo minSdk của sản phẩm.

**Lưu ý:** dù output bị giới hạn 3.000 pixel mỗi chiều, decoder và codec có thể cần thêm bộ nhớ tạm. Cần **đo memory thực trên máy cấu hình thấp**, tránh chạy nhiều decode nặng đồng thời, và có chính sách bảo vệ khi OOM thay vì chỉ tin phép tính pixels.

### 11.3. Tại sao phải dùng Long để tính pixel?

Sai:

~~~kotlin
// val pixels: Int = width * height  // có nguy cơ tràn số
~~~

Đúng:

~~~kotlin
val pixels: Long = width.toLong() * height.toLong()
require(pixels <= 40_000_000L)
~~~

Nếu `width` và `height` đến từ dữ liệu không tin cậy, phép nhân Int có thể overflow thành số nhỏ hoặc âm, làm điều kiện bảo vệ sai.

### 11.4. Kiểm tra animated/multiframe

Nếu app chỉ nhận ảnh tĩnh, GIF/animated WebP hoặc ảnh có nhiều pages/frames phải được:

- Từ chối với thông báo rõ, **hoặc**
- Chọn một frame theo policy và chuẩn hóa thành JPEG tĩnh, có disclosure nếu mất animation.

Không vô tình giải mã tất cả frames vào RAM. `ImageDecoder.decodeBitmap` có thể trả đại diện bitmap theo API, nhưng nhu cầu nhận dạng animated/multiframe vẫn phải được xét bằng thư viện/metadata thích hợp.

### 11.5. Orientation và alpha

- JPEG EXIF orientation có thể làm thumbnail xoay nếu decode/encode không áp chính xác.
- PNG alpha khi chuyển JPEG cần **flatten** trên một màu nền đã chọn; nếu không, vùng trong suốt có thể trở thành đen hoặc có vẻ sai trên một viewer.
- Dải màu HDR/ICC có thể thay đổi khi convert; nếu sản phẩm cần giữ color fidelity, hãy xác định profile/bit depth và test trước khi chuyển đổi.
- Nếu ảnh chụp trên máy có HEIC, không tự đổi extension thành JPG mà không **thật sự encode ra JPEG**.

### 11.6. Encode đầu ra và kiểm tra lại

~~~kotlin
import android.graphics.Bitmap
import java.io.File
import java.io.FileOutputStream
import java.io.IOException

fun encodeJpegBounded(
    bitmap: Bitmap,
    out: File,
    maxOutputBytes: Long = 12L * 1024L * 1024L
): Long {
    var ok = false
    try {
        FileOutputStream(out).use { output ->
            if (!bitmap.compress(
                    Bitmap.CompressFormat.JPEG,
                    85,
                    output
                )
            ) throw IOException("JPEG encode failed")
            output.fd.sync()
        }
        val length = out.length()
        if (length <= 0 || length > maxOutputBytes) {
            throw IOException("Output outside byte budget")
        }
        ok = true
        return length
    } finally {
        if (!ok) out.delete()
    }
}
~~~

Mẫu giả định `bitmap` đã được decode/scaled đúng và đã **flatten alpha khi cần**. Một lần encode JPEG thường không giữ EXIF gốc mặc định, nhưng **cần kiểm tra output metadata thực** nếu chính sách bắt buộc xóa GPS/identifiers; đừng kết luận từ filename. Với production, có thể dùng stream output có quota/codec size adjustment và xác minh file format/metadata sau encode.

### 11.7. Không sử dụng exception như bộ lọc OOM

Không viết:

~~~kotlin
// try { decodeHugeImage() } catch (e: OutOfMemoryError) { retry() }
~~~

OOM có thể làm process không phục hồi ổn định. Phòng tránh bằng **giới hạn input bytes, header dimensions, output size, số jobs song song**, ưu tiên các thư viện decode đã được cập nhật và thử nghiệm trên thiết bị mục tiêu.

## 12. Android: chụp ảnh mới bằng camera, không dùng tên output từ bên ngoài

### 12.1. Chọn CameraX hay camera app hệ thống?

| Trường hợp | Phương án |
| --- | --- |
| Ứng dụng cần camera preview, overlay và kiểm soát khung hình | **CameraX** hoặc Camera2 theo nhu cầu |
| Chỉ muốn mở ứng dụng camera để người dùng chụp một ảnh | **ActivityResultContracts.TakePicture** với URI output do app cấp |
| User chọn ảnh đã chụp | **Photo Picker** |

Không xin camera runtime permission nếu app chỉ dùng một system capture flow mà framework/API contract không yêu cầu app trực tiếp truy cập camera; ngược lại, app dùng CameraX thì phải thực thi permission request và `NSCameraUsageDescription`/Android declaration tương ứng từng nền tảng. Với Android, nếu app **tự khai CAMERA permission**, các API bắt đầu camera app bên ngoài cũng có thể có ràng buộc quyền theo phiên bản. Cần kiểm tra cách triển khai thực.

### 12.2. TakePicture và FileProvider

Một ví dụ có trách nhiệm:

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.File
import java.util.UUID

fun newCameraOutput(context: Context): Pair<File, Uri> {
    val directory = File(context.cacheDir, "camera-staging")
    check(directory.exists() || directory.mkdirs())

    val output = File(
        directory,
        UUID.randomUUID().toString() + ".jpg"
    )
    check(output.createNewFile())

    val uri = FileProvider.getUriForFile(
        context,
        context.packageName + ".fileprovider",
        output
    )
    return output to uri
}
~~~

Ở app thật, cần cấu hình **FileProvider trong manifest và paths XML** chỉ phơi ra thư mục staging cần thiết, cùng URI grant flags phù hợp. Không dùng `file://` cho camera app khác, không xuất toàn bộ app-private directory. Đây là phần cấu hình đi cùng ví dụ, không phải API tự hoạt động khi chưa khai báo provider.

### 12.3. Có kết quả chụp không có nghĩa tệp hợp lệ

~~~kotlin
import androidx.activity.result.contract.ActivityResultContracts

// Đăng ký ở UI/lifecycle owner thích hợp:
// launcher = registerForActivityResult(
//     ActivityResultContracts.TakePicture()
// ) { success ->
//     if (success) {
//         // Validate chính outputFile được app cấp:
//         // size, format, decode bounds, normalize, commit
//     } else {
//         // Dọn tệp staging chưa được người dùng chấp nhận.
//     }
// }
~~~

Ngay cả khi callback `success=true`, tệp có thể rỗng, truncated, sai orientation hoặc ảnh không mong muốn. Đừng đi thẳng tới `Ready` chỉ từ Boolean thành công.

### 12.4. Process death khi camera app đang mở

Nếu muốn khôi phục capture đang chờ:

- Lưu **capture operation ID và URI/file staging path** vào small saved state hoặc persistent pending metadata theo policy.
- Khi callback không đến vì process death, app lần sau phải quyết định **kiểm tra staging, cho user tiếp tục hoặc dọn tệp hết hạn**.
- Không dựa duy nhất vào biến local trong Composable làm identity cho tệp output.
- Không mặc định mọi camera app trả cùng định dạng nếu thiết bị khác nhau; vẫn validate bytes.

### 12.5. Không ghi ảnh gốc vào thư viện khi không cần

Nếu chức năng là **“chụp ảnh để đính kèm phiếu”**, app có thể giữ ảnh trong vùng riêng rồi cho user chọn lưu vào gallery nếu muốn. Tự thêm ảnh vào thư viện chung có thể không phù hợp kỳ vọng riêng tư, tăng bản sao phải quản lý và liên quan permissions/MediaStore.

## 13. Android: xuất bản tệp local và metadata an toàn

### 13.1. Vì sao DB và filesystem không thể commit trong cùng một transaction?

Room/SQLite có transaction cho những row DB, nhưng thao tác `Files.move`/`rename` trên filesystem **không tham gia vào transaction đó**. Hai thứ không thể được xem là một ACID commit duy nhất chỉ vì code nằm trong một `withTransaction`.

~~~text
1. Source URI -> raw temp (bounded)
2. Validate/decode -> normalized temp
3. Verify normalized output
4. Publish file under generated attachmentId
5. DB transaction: create Ready metadata + PendingSync operation
6. Delete raw temp + cleanup
~~~

Nếu process chết **sau bước 4 trước bước 5**, có thể có file **orphan**. Nếu DB commit trước bước 4, lại có thể có record Ready **trỏ file chưa tồn tại**. Thứ tự publish file trước DB và **reconciliation** khi startup giúp tránh ngụy tạo Ready; vẫn phải kiểm tra rollback/recovery.

### 13.2. Trạng thái hai tài nguyên

| Tình huống crash | File | Metadata | Cách khôi phục |
| --- | --- | --- | --- |
| Trước normalized output | Temp một phần | Chưa Ready | Xóa temp cũ theo TTL |
| Sau output, trước publish | Normalized temp | Chưa Ready | Tiếp tục có kiểm tra hoặc xóa |
| Sau publish, trước DB commit | File final tồn tại | Chưa Ready | Reconcile orphan, không báo Saved |
| Sau DB commit | File final + row Ready | Ready | Mở từ app-private copy |
| Sau DB commit nhưng file bị xóa ngoài dự kiến | File thiếu | Ready từ DB cũ | Mark LocalMissing/repair, không upload |

### 13.3. Không overwrite file theo tên do nguồn cấp

File cuối:

~~~text
filesDir/images/<generated-attachment-id>.jpg
~~~

Không dùng:

~~~text
filesDir/images/<DISPLAY_NAME_FROM_PROVIDER>
~~~

Lý do: duplicate name, ký tự bất thường, path traversal, malware-like extensions, cross-account collision. Nếu cần giữ tên người dùng đặt, lưu nó dưới dạng **display metadata đã sanitize**, không dùng như path authority.

### 13.4. Publish chỉ khi output đã được kiểm tra

Phần lõi có thể triển khai theo mô hình:

~~~kotlin
data class ImportedImage(
    val attachmentId: String,
    val localRelativePath: String,
    val widthPx: Int,
    val heightPx: Int,
    val byteLength: Long,
    val sha256: String
)

interface ImageImporter {
    suspend fun import(uri: android.net.Uri): ImportResult
}

sealed interface ImportResult {
    data class Ready(val image: ImportedImage) : ImportResult
    data class Failed(val reason: ImageImportFailure) : ImportResult
}

enum class ImageImportFailure {
    PermissionLost,
    SourceUnavailable,
    TemporaryFailure,
    UnsupportedFormat,
    InvalidContent,
    TooLarge,
    StorageFailed
}
~~~

Đây là **domain contract**, không phải implementation đầy đủ cho FileProvider/Room/codec. Nó giúp UI và unit tests không phụ thuộc `Uri` provider thật.

### 13.5. Local file publish bằng đường app-owned

Với Android có API NIO phù hợp, có thể thử atomic move khi tệp staging và file đích nằm **cùng filesystem**:

~~~kotlin
import android.os.Build
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption

fun publishSameVolume(staged: File, finalFile: File) {
    require(Build.VERSION.SDK_INT >= 26)
    check(staged.canonicalFile.parentFile ==
          finalFile.canonicalFile.parentFile)
    check(!finalFile.exists())

    Files.move(
        staged.toPath(),
        finalFile.toPath(),
        StandardCopyOption.ATOMIC_MOVE
    )
}
~~~

Nếu filesystem không hỗ trợ atomic move, API có thể ném `AtomicMoveNotSupportedException`: **không im lặng đổi sang overwrite một tệp đang có**. Chọn fallback có kiểm soát (copy vào staging trong cùng directory, verify, publish có guard) và thử trên storage của các thiết bị mục tiêu. `Files.move` không là transaction với Room. Trong ví dụ này việc publish được gọi trong dispatcher phù hợp, không chặn main thread.

### 13.6. Atomic DB commit cho metadata và outbox

Nếu app cần upload:

~~~kotlin
import androidx.room.withTransaction

suspend fun commitAttachmentAndOutbox(
    database: InspectionDatabase,
    row: AttachmentEntity,
    operation: UploadOperationEntity
) {
    database.withTransaction {
        database.attachmentDao().insert(row)
        database.uploadOperationDao().insert(operation)
    }
}
~~~

`InspectionDatabase`, `AttachmentEntity` và `UploadOperationEntity` là types thuộc project phải tự khai báo. Ví dụ chỉ nhấn mạnh **metadata Ready + durable upload operation cùng transaction**, không nói filesystem là thành phần của Room transaction.

### 13.7. Không cho user mở attachment của tài khoản khác

Nếu app có nhiều user/tenant, row và đường truy cập local file phải được scope theo identity. Đừng lấy `attachmentId` ngẫu nhiên làm cơ chế cấp quyền đầy đủ. Khi đổi tài khoản, worker không được upload file của account A bằng credentials B.

## 14. Android: lifecycle và công việc nền khi ảnh chưa nhập xong

### 14.1. Đừng enqueue background upload chỉ bằng URI gốc

Sai:

~~~text
onSelected(uri):
  WorkManager.enqueue(upload(uri.toString()))
  show("Ảnh đã lưu")
~~~

Worker có thể chạy **sau khi app bị kill/reboot**, URI không còn grant hoặc ảnh bị xóa. Đúng hơn:

~~~text
onSelected(uri):
  import and validate local copy
  commit file + DB Ready + outbox
  show "Đã lưu trên thiết bị, chờ đồng bộ"
  schedule background upload by attachmentId
~~~

Nếu upload ngay trong foreground và người dùng không cần lưu lâu, vẫn phải xử lý lỗi URI/stream, nhưng business contract có thể khác. Không hứa dữ liệu sống qua process death nếu chưa commit một bản sao.

### 14.2. Dừng/hủy thao tác đúng nghĩa

- Hủy coroutine copy có thể khiến tệp temp còn lại nếu cleanup không nằm trong `finally`.
- Hủy mạng không rollback upload đã commit trên backend.
- Nếu user **xóa ảnh khỏi phiếu**, cần state change và cleanup local/server theo policy.
- Nếu user chỉ **đóng editor** trong lúc import, có thể tiếp tục import dưới một owner bền vững hoặc hủy có xác nhận. Không mặc định ViewModel luôn sống qua process death.

### 14.3. Khi app mở lại sau một tuần

Không giả định:

~~~text
saved Uri string -> still readable forever
~~~

Hãy:

1. Load attachment records từ DB.
2. Với mỗi Ready record, kiểm tra local file theo policy/lúc cần đọc.
3. Với PendingSync, worker mở **app-owned path**, không source URI.
4. Với Importing cũ, chạy recovery/cleanup theo TTL.
5. Nếu Ready file mất, chuyển sang LocalMissing và yêu cầu chọn lại.

### 14.4. Giữ grant có quota và vòng đời

Nếu app dùng `takePersistableUriPermission` cho source vì một lý do chính đáng, cần quản lý:

- Uri nào đang giữ quyền, giữ để làm gì?
- Khi file đã được import xong có thể release grant không?
- Người dùng xóa ảnh trong provider thì hành vi là gì?
- URI grant còn đúng sau update, reset, restore, chuyển tài khoản hay không?

**Persistable grant không phải bản sao dữ liệu, không phải backup và không vượt quyền thu hồi/xóa của provider**.

## 15. iOS: PhotosPicker cho người dùng chọn ảnh riêng lẻ

### 15.1. Luồng SwiftUI dùng PhotosUI

Trên iOS có hỗ trợ `PhotosPicker`, app có thể cho người dùng chọn vài ảnh mà **không yêu cầu quyền PhotoKit đọc toàn bộ thư viện**. Picker trả về các `PhotosPickerItem`, mỗi item là **placeholder/handle tới representation**, không tự là file đã lưu.

~~~swift
import SwiftUI
import PhotosUI

struct InspectionPhotoPicker: View {
    @State private var selectedItems: [PhotosPickerItem] = []
    let onPicked: ([PhotosPickerItem]) -> Void

    var body: some View {
        PhotosPicker(
            selection: $selectedItems,
            maxSelectionCount: 5,
            matching: .images
        ) {
            Label("Thêm ảnh", systemImage: "photo.on.rectangle")
        }
        .onChange(of: selectedItems) { _, newItems in
            if !newItems.isEmpty {
                onPicked(newItems)
            }
        }
    }
}
~~~

Ví dụ dùng overload `onChange` hai tham số có trên iOS 17+; nếu deployment target thấp hơn, dùng API `onChange` phù hợp. Đầu vào `onPicked` chỉ được xem là **selection**, phải chuyển tới import coordinator để tải, validate, chuẩn hóa và commit.

### 15.2. Không dùng thumbnail UI làm output business

~~~swift
// Chỉ phù hợp preview nhỏ/test có kiểm soát,
// không phải pipeline import tệp lớn:
let image = try await item.loadTransferable(type: Image.self)
~~~

Apple lưu ý representation `Image` trong Transferable hỗ trợ các kiểu cụ thể như PNG/JPEG, trong khi thư viện có thể chứa HEIC hoặc các nội dung khác. `loadTransferable` có thể trả `nil` hoặc thất bại khi cần tải ảnh từ **iCloud Photos nhưng không có mạng**. Xem [PhotosPicker documentation](https://developer.apple.com/documentation/photosui/photospicker).

**Không tự kết luận “file hỏng” khi `loadTransferable(type: Image.self)` trả nil**: có thể không có representation phù hợp. Chọn loại Transferable/file representation theo định dạng cần hỗ trợ.

### 15.3. Tránh tải ảnh lớn vào Data vô giới hạn

Mẫu rất ngắn:

~~~swift
// Dễ hiểu nhưng có thể tạo Data rất lớn:
// let bytes = try await item.loadTransferable(type: Data.self)
// guard bytes.count < SOME_LIMIT else { ... }
~~~

**Điểm yếu:** `Data` đã được tạo trước khi kiểm tra `bytes.count`, nên không chặn memory peak của một nội dung khổng lồ. Với ảnh/media lớn, ưu tiên **file-based Transferable/FileRepresentation** và kiểm tra file bằng streaming hoặc FileHandle.

### 15.4. FileRepresentation cho ảnh lớn

Theo tài liệu Apple, `FileRepresentation` thích hợp với dữ liệu lớn, và **tệp tại `ReceivedTransferredFile.file` chỉ được bảo đảm tồn tại bên trong importing closure**. Nếu cần dùng sau đó, phải sao chép trong closure. Xem [Core Transferable FileRepresentation](https://developer.apple.com/documentation/coretransferable/filerepresentation).

~~~swift
import Foundation
import CoreTransferable
import UniformTypeIdentifiers

struct PickedImageFile: Transferable, Sendable {
    let temporaryURL: URL

    static var transferRepresentation: some TransferRepresentation {
        FileRepresentation(importedContentType: .image) { received in
            let tempRoot = FileManager.default.temporaryDirectory
            let destination = tempRoot.appendingPathComponent(
                UUID().uuidString + ".input"
            )

            // Sao chép bên trong closure; file do hệ thống
            // cung cấp không được bảo đảm sống sau callback.
            try FileManager.default.copyItem(
                at: received.file,
                to: destination
            )
            return PickedImageFile(temporaryURL: destination)
        }
    }
}
~~~

**Đây là mẫu minh họa cách giữ file representation, chưa là importer production**:

- `copyItem` không tự có byte quota; với nguồn lớn hoặc không đáng tin, nên tạo hàm **bounded file copy** ở chính importing closure thay cho copy toàn file.
- Nếu phiên bản OS/representation từ Photos Picker không hỗ trợ `UTType.image` theo contract như mong muốn, phải trả lỗi hoặc có representation fallback phù hợp.
- Tệp `temporaryURL` cần **được xóa khi hoàn tất/ thất bại/ hủy**, kể cả khi có nhiều ảnh và process death.
- Vì file có thể là HEIC/PNG/JPEG, extension `.input` cố ý **không tuyên bố định dạng**; decoder xác định nội dung thật.
- Không giữ một `ReceivedTransferredFile` rồi dùng từ background worker ngày hôm sau.

### 15.5. Tải và chuyển vào importer

~~~swift
import PhotosUI

func loadPickedPhotoFile(
    _ item: PhotosPickerItem
) async throws -> URL {
    guard let imported = try await item.loadTransferable(
        type: PickedImageFile.self
    ) else {
        throw ImageSelectionError.noSupportedRepresentation
    }
    return imported.temporaryURL
}

enum ImageSelectionError: Error {
    case noSupportedRepresentation
    case sourceUnavailable
}
~~~

Đây là đường **nhận tệp staging**, không phải đường đánh dấu `Ready`. Sau đó importer còn phải giới hạn bytes, đọc metadata ảnh, decode/normalize và commit. Luồng xử lý cần giới hạn số tác vụ đồng thời để không tải 5 ảnh lớn cùng lúc trên máy RAM thấp.

### 15.6. Chọn ảnh một lần không cam kết lần sau còn đọc được

Trường hợp:

~~~text
T0: PhotosPicker chọn một ảnh iCloud
T1: App bắt đầu loadTransferable
T2: User tắt mạng hoặc asset bị xóa
T3: Import thất bại
~~~

App không nên crash hoặc báo “Bạn đã từ chối truy cập toàn bộ thư viện”. Lựa chọn qua picker và lỗi tải nội dung là **hai vấn đề khác nhau**. Nút phù hợp: **Thử lại**, **Chọn ảnh khác**, hoặc hướng dẫn kết nối mạng khi có bằng chứng.

### 15.7. `PhotosPickerItem.itemIdentifier` không phải khóa lưu trữ ảnh dài hạn

Identifier có thể phục vụ một số use cases nhận diện asset, nhưng **không thay bản sao local hoặc quyền thư viện cần thiết** để truy cập nó về sau. Không ghi item identifier vào DB rồi kỳ vọng asset luôn tồn tại/được cấp quyền vĩnh viễn.

## 16. iOS: PhotoKit limited access không phải PhotosPicker selection

### 16.1. Khi nào cần PhotoKit authorization?

Nếu app thực sự cần **truy vấn thư viện có hệ thống**, quản lý asset, quan sát thay đổi của thư viện hoặc dùng `PHAsset` APIs, cần đánh giá quyền `PHPhotoLibrary` theo mức truy cập thích hợp.

~~~swift
import Photos

func currentPhotoLibraryScope() -> PHAuthorizationStatus {
    PHPhotoLibrary.authorizationStatus(for: .readWrite)
}
~~~

Các trạng thái gồm `notDetermined`, `restricted`, `denied`, `authorized` và `limited`. `limited` có nghĩa user chỉ cho app truy cập một phần thư viện thông qua PhotoKit. Xem [PHAuthorizationStatus](https://developer.apple.com/documentation/photos/phauthorizationstatus).

### 16.2. Tình huống user thu hẹp quyền

~~~text
Day 1: user cấp Full photo library.
Day 2: app ghi metadata về PHAsset N.
Day 5: user đổi quyền thành Limited, không chọn N.
Day 6: app query lại PHAsset N.
~~~

App có thể không còn được phép truy cập asset N. **Không giả định `localIdentifier` hoặc thumbnail cache là nội dung được cấp quyền**. Phải refresh authorization và fetch result, xử lý thiếu asset thay vì dùng reference cũ như bản ghi vĩnh viễn.

### 16.3. Phân biệt MissingAsset và LimitedAccess

Một lần fetch không trả asset có thể vì:

- Asset bị xóa.
- User không còn cấp quyền asset đó.
- Asset/provider chưa sẵn sàng.
- Thư viện thay đổi trong khi app không active.

Nếu không có thêm bằng chứng, UX nên nói **“Không thể truy cập ảnh này”** thay vì chắc chắn “Ảnh đã bị xóa”. Nút **“Chọn lại hoặc chọn ảnh khác”** có ích hơn việc vòng lặp retry vô hạn.

### 16.4. Cho user quản lý các ảnh được cấp quyền

Với use case PhotoKit limited library, iOS cung cấp cơ chế hệ thống để người dùng **chỉnh lựa chọn ảnh được phép** theo API và thời điểm phù hợp, ví dụ limited-library picker khi được hỗ trợ. App không tự mở mọi asset ngoài phạm vi, không ép user chuyển sang Full để hoàn tất một chức năng vốn chỉ cần một vài ảnh.

Nếu sản phẩm chỉ cần user chọn vài ảnh **để nhập bản sao**, đơn giản và ít quyền hơn là **PhotosPicker**, không tự xây gallery rồi yêu cầu `authorized` chỉ vì lập trình viên quen `PHAsset`.

### 16.5. Các case phải test

| Permission state | Nghiệp vụ | Kỳ vọng |
| --- | --- | --- |
| Not determined | Chọn ảnh qua PhotosPicker | Không tự xin PhotoKit full access |
| Limited | App dùng PhotoKit gallery | Chỉ thấy asset trong phạm vi user cấp |
| Authorized → Limited | Asset N bị loại khỏi selection | Refresh query; xử lý không truy cập được |
| Denied | App cần PhotoKit trực tiếp | Giải thích và đưa phương án user-selected picker khi phù hợp |
| Restricted | OS/MDM/parental control giới hạn | Không spam prompts/Settings workaround |
| Asset deleted | Reference còn nhưng nội dung không tồn tại | NeedsReselection / Missing |

### 16.6. Điều kiện riêng của ảnh từ iCloud

`PHAsset` metadata hoặc preview có thể có trong thư viện, nhưng bản full-resolution nằm trên iCloud và cần mạng để tải. Tính khả dụng phải được xử lý **bất đồng bộ** và theo policies cho phép network access; không đồng nhất **asset tồn tại** với **file bytes đã có trong local store**.

## 17. iOS: tệp được chọn qua Files và security-scoped URL

### 17.1. PhotosPicker khác fileImporter

`PhotosPicker` được thiết kế cho media trong hệ sinh thái Photos. Nếu user chọn ảnh/tài liệu từ **Files, iCloud Drive hoặc một document provider khác**, SwiftUI có `fileImporter` hoặc UIKit document picker.

Ví dụ:

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct ImportFromFilesButton: View {
    @State private var showingPicker = false
    let onReceivedURL: (URL) -> Void

    var body: some View {
        Button("Chọn ảnh từ Files") {
            showingPicker = true
        }
        .fileImporter(
            isPresented: $showingPicker,
            allowedContentTypes: [.image],
            allowsMultipleSelection: false
        ) { result in
            switch result {
            case .success(let urls):
                if let url = urls.first {
                    onReceivedURL(url)
                }
            case .failure:
                // Cho user retry; không lộ URL/log provider path.
                break
            }
        }
    }
}
~~~

Một `URL` từ document picker không tự biến thành file app sở hữu. **Không lưu URL đó vào DB rồi giả định đọc lại vĩnh viễn**.

### 17.2. Security-scoped resource

Khi được cung cấp URL cần security scope, app dùng `startAccessingSecurityScopedResource()` khi bắt đầu đọc và cân bằng bằng `stopAccessingSecurityScopedResource()`. Ví dụ:

~~~swift
import Foundation

func importSecurityScopedFile(
    _ externalURL: URL,
    into appStagingURL: URL
) throws {
    let granted = externalURL.startAccessingSecurityScopedResource()
    defer {
        if granted {
            externalURL.stopAccessingSecurityScopedResource()
        }
    }

    // Trong app thật, sử dụng bounded streaming copy,
    // kiểm tra source availability, kích thước và loại file.
    try copyFileBounded(
        from: externalURL,
        to: appStagingURL,
        maxBytes: 40 * 1024 * 1024
    )
}
~~~

Tùy API/provider, `startAccessing...` trả `false` có thể vì URL không cần scope hoặc không cấp scope; không coi mọi false là permission denied tuyệt đối. **Nếu read thực tế báo lỗi, phải xử lý**. Đừng gọi một `URL` từ Files như path vĩnh viễn hoặc giữ security scope mở suốt đời app.

### 17.3. Bounded file copy bằng Foundation

~~~swift
import Foundation

enum BoundedCopyError: Error {
    case empty
    case tooLarge
    case cannotCreateDestination
}

func copyFileBounded(
    from sourceURL: URL,
    to destinationURL: URL,
    maxBytes: Int64
) throws {
    precondition(maxBytes > 0)

    let manager = FileManager.default
    guard manager.createFile(
        atPath: destinationURL.path,
        contents: nil
    ) else {
        throw BoundedCopyError.cannotCreateDestination
    }
    var completed = false
    defer {
        if !completed {
            try? manager.removeItem(at: destinationURL)
        }
    }

    let input = try FileHandle(forReadingFrom: sourceURL)
    defer { try? input.close() }

    let output = try FileHandle(forWritingTo: destinationURL)
    defer { try? output.close() }

    var count: Int64 = 0
    while true {
        try Task.checkCancellation()
        guard let bytes = try input.read(upToCount: 64 * 1024),
              !bytes.isEmpty else {
            break
        }

        count += Int64(bytes.count)
        if count > maxBytes {
            throw BoundedCopyError.tooLarge
        }
        try output.write(contentsOf: bytes)
    }

    if count == 0 {
        throw BoundedCopyError.empty
    }
    try output.synchronize()
    completed = true
}
~~~

**Giả định:** destination là path app-private tạm do app tạo, chưa tồn tại. Nếu source là một cloud provider, `FileHandle(forReadingFrom:)` có thể báo lỗi hoặc chờ nội dung. Test phải có **cloud offline/provider unavailable** và UI retry. Code chỉ giới hạn **độ lớn stream**, chưa kiểm loại ảnh, pixel count hay EXIF.

Trong hệ thống production cần xử lý collision, timeout/progress, file coordination khi provider yêu cầu, không cho copy đồng thời nhiều tệp lớn vô hạn, và kiểm soát thao tác khi Task bị cancel.

### 17.4. Không dùng cùng file URL cho nhiều jobs

Nếu user chọn hai ảnh cùng display name, phải tạo **hai attachment IDs và hai destination file paths** khác nhau. Không lấy `sourceURL.lastPathComponent` làm tên file cuối, không ghi đè file đã Ready.

## 18. iOS: ImageIO đọc kích thước trước, tạo thumbnail có giới hạn

### 18.1. Vấn đề với UIImage(data:)

~~~swift
// Không dùng thẳng cho input chưa có ngân sách byte/pixel:
// let image = UIImage(data: hugeData)
~~~

`UIImage(data:)` có thể làm app phải giữ encoded bytes và decoded bitmap lớn, không cho ta kiểm soát đầy đủ vấn đề trước khi giải mã. **ImageIO** (`CGImageSource`) hỗ trợ đọc thông tin ảnh, kiểm số frame và tạo thumbnail giới hạn chiều/pixel.

### 18.2. Sniff nội dung bằng ImageIO

~~~swift
import Foundation
import ImageIO
import UniformTypeIdentifiers

enum ImageDecodePolicyError: Error {
    case invalidImage
    case tooManyFrames
    case dimensionsExceeded
    case cannotDecode
}

func createBoundedCGImage(
    inputURL: URL
) throws -> CGImage {
    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithURL(
        inputURL as CFURL,
        sourceOptions as CFDictionary
    ) else {
        throw ImageDecodePolicyError.invalidImage
    }

    // Product chỉ nhận ảnh tĩnh một frame.
    guard CGImageSourceGetCount(source) == 1 else {
        throw ImageDecodePolicyError.tooManyFrames
    }

    guard let properties =
            CGImageSourceCopyPropertiesAtIndex(
                source, 0, nil
            ) as? [CFString: Any],
          let width = properties[kCGImagePropertyPixelWidth]
                as? Int,
          let height = properties[kCGImagePropertyPixelHeight]
                as? Int,
          width > 0,
          height > 0,
          width <= 20_000,
          height <= 20_000,
          Int64(width) * Int64(height) <= 40_000_000
    else {
        throw ImageDecodePolicyError.dimensionsExceeded
    }

    let options: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: 3_000,
        kCGImageSourceShouldCacheImmediately: false
    ]
    guard let image = CGImageSourceCreateThumbnailAtIndex(
        source,
        0,
        options as CFDictionary
    ) else {
        throw ImageDecodePolicyError.cannotDecode
    }
    return image
}
~~~

Ví dụ chỉ minh họa **kiểm metadata dimensions và tạo thumbnail hạn chế**, không bảo đảm một codec không có memory overhead khác. Cần kiểm input byte budget trước, chạy ngoài main thread đối với ảnh lớn, giới hạn concurrency và thử trên thiết bị RAM thấp.

### 18.3. Không bỏ qua orientation

`kCGImageSourceCreateThumbnailWithTransform` hướng ImageIO áp dụng orientation/transform khi tạo thumbnail theo metadata. Vẫn cần kiểm tra ảnh portrait/landscape/EXIF rotate 90° trên iPhone thật và khi encode output; không phải mọi ảnh lạ đều có metadata orientation hợp lệ.

### 18.4. Encode JPEG bằng ImageIO, không sao chép EXIF gốc

~~~swift
import Foundation
import ImageIO
import UniformTypeIdentifiers

enum OutputEncodingError: Error {
    case cannotCreate
    case encodeFailed
    case tooLarge
}

func encodeJPEGOutput(
    _ image: CGImage,
    at outputURL: URL
) throws -> Int64 {
    guard let destination = CGImageDestinationCreateWithURL(
        outputURL as CFURL,
        UTType.jpeg.identifier as CFString,
        1,
        nil
    ) else {
        throw OutputEncodingError.cannotCreate
    }

    let properties: [CFString: Any] = [
        kCGImageDestinationLossyCompressionQuality: 0.82
    ]
    CGImageDestinationAddImage(
        destination,
        image,
        properties as CFDictionary
    )

    guard CGImageDestinationFinalize(destination) else {
        throw OutputEncodingError.encodeFailed
    }

    let size = (try FileManager.default.attributesOfItem(
        atPath: outputURL.path
    )[.size] as? NSNumber)?.int64Value ?? 0

    guard size > 0 && size <= 12 * 1024 * 1024 else {
        try? FileManager.default.removeItem(at: outputURL)
        throw OutputEncodingError.tooLarge
    }
    return size
}
~~~

Mẫu output tạo JPEG mới từ `CGImage`, không truyền nguyên khối metadata của source. Tuy nhiên **không tuyên bố xóa hoàn toàn mọi metadata một cách mặc định**: hãy kiểm output để xác nhận GPS/EXIF/identifier không tồn tại theo chính sách. Nếu ảnh có alpha, HDR/wide color hay metadata cần giữ cho nghiệp vụ, cần lựa chọn format và transform thích hợp thay vì tự ép mọi ảnh thành JPEG.

### 18.5. HEIC/HEIF và tương thích backend

iPhone có thể tạo ảnh HEIC/HEIF. Việc hệ điều hành hỗ trợ decode không có nghĩa backend, web client hoặc thư viện thumbnail khác cũng hỗ trợ.

| Đầu vào | Hướng xử lý |
| --- | --- |
| HEIC/HEIF được OS decode | Normalize JPEG nếu product contract yêu cầu |
| JPEG/PNG hợp lệ | Resize/normalize, xử lý alpha khi đổi JPEG |
| GIF nhiều frame | Reject hoặc chọn một frame theo disclosure |
| Unsupported/unknown | RejectedUnsupportedFormat |
| Header có vẻ JPEG nhưng dữ liệu hỏng | RejectedInvalidContent |
| Video được đưa vào chỗ chỉ nhận ảnh | Không giả đổi extension; tách pipeline video |

### 18.6. Không giữ `CGImage` lớn trong SwiftUI @State vô hạn

Sau khi đã tạo thumbnail để preview, chỉ cache kích thước hiển thị hoặc đọc từ local file. Không đưa full-res `UIImage/CGImage` làm shared state qua hàng chục màn hình; phải xem memory lifecycle và cache eviction.

## 19. iOS: chụp ảnh mới và xác minh tệp output

### 19.1. Camera trực tiếp cần quyền và kiểm tra phần cứng

Nếu app dùng `AVCaptureSession`/AVFoundation:

- Có `NSCameraUsageDescription` mô tả đúng mục đích.
- Request permission khi user chọn tính năng.
- Kiểm camera availability, interruptions, background/foreground.
- Capture về file/data được app quản lý.
- Validate file sau capture, không đồng nhất callback thành công với file đã commit.

Nếu app chỉ cần UI camera hệ thống, đánh giá `UIImagePickerController` hoặc phương án hợp lệ theo nhu cầu và deployment target. Với `UIImagePickerController` cần kiểm `isSourceTypeAvailable(.camera)` và lifecycle của delegate. Chất lượng autofocus/exposure vẫn phải test trên iPhone thật.

### 19.2. Đừng đọc toàn bộ ảnh vào bộ nhớ chỉ để hiển thị

Một camera callback có thể trả `UIImage` lớn; nếu app cần lưu ảnh full-res, hãy ưu tiên **file output URL** của API phù hợp và pipeline bounded/normalized. Một ảnh camera 48 MP có thể chiếm bộ nhớ lớn khi giải mã dù tệp HEIC nhỏ.

### 19.3. Khi camera session bị ngắt

User có thể:

- Nhận cuộc gọi.
- Khóa màn hình.
- Chuyển sang ứng dụng khác.
- Từ chối hoặc thu hồi quyền.
- Gặp thiết bị không có camera.
- Hết dung lượng khi ghi ảnh.

App cần state `CaptureCancelled/Failed/Interrupted` và cleanup staging; không tạo row Ready nếu output thiếu hoặc không qua validation.

### 19.4. Ảnh trong app container cũng có thể bị mất

Đừng suy rằng ảnh đã được nhập sẽ tồn tại qua mọi tình huống: uninstall/clear data, destructive migration, file corruption và disk failure khác với process death. Nếu product cần backup hoặc legal retention, phải thiết kế **backup/export/server ACK** riêng và mô tả đúng cho user.

## 20. iOS: lưu metadata vào SwiftData và kiểm soát file ownership

### 20.1. Lưu tệp lớn ngoài database

Với nhiều ảnh hoặc video, một mô hình phổ biến là:

~~~text
Application Support / Documents
  images/<generated-id>.jpg

SwiftData persistent store
  Attachment:
    id, inspectionId, relativePath,
    widthPx, heightPx, byteCount,
    sha256, createdAt, state, syncState
~~~

Không nhất thiết đưa toàn bộ encoded image vào một `@Model` field. Lưu file độc lập cho phép kiểm soát byte quota, streaming, backup policy và cleanup, đồng thời có metadata nhỏ cho danh sách.

### 20.2. @Model cơ bản

~~~swift
import Foundation
import SwiftData

@Model
final class AttachmentRecord {
    var id: UUID
    var inspectionID: String
    var localRelativePath: String
    var widthPx: Int
    var heightPx: Int
    var byteCount: Int64
    var sha256: String
    var createdAt: Date
    var state: String

    init(
        id: UUID,
        inspectionID: String,
        localRelativePath: String,
        widthPx: Int,
        heightPx: Int,
        byteCount: Int64,
        sha256: String
    ) {
        self.id = id
        self.inspectionID = inspectionID
        self.localRelativePath = localRelativePath
        self.widthPx = widthPx
        self.heightPx = heightPx
        self.byteCount = byteCount
        self.sha256 = sha256
        self.createdAt = Date()
        self.state = "ready"
    }
}
~~~

`state` lưu dạng String cho đơn giản; dự án thật cần schema versioning, enum mapping/migration và scope account/tenant nếu có. **Không dùng absolute file path trong DB nếu app directory URL có thể đổi theo sandbox/container lifecycle**; lưu path tương đối đã kiểm soát, dựng URL từ app directory hiện hành.

### 20.3. Chỉ save metadata sau khi file final tồn tại

~~~swift
import SwiftData

@MainActor
func commitAttachmentMetadata(
    in context: ModelContext,
    attachment: AttachmentRecord
) throws {
    context.insert(attachment)
    try context.save()
}
~~~

Đoạn này **không tạo transaction chung với filesystem**. Trước khi gọi:

1. Có file normalized đã được verify.
2. Publish vào đường app-owned cuối cùng có kiểm soát.
3. Gọi `ModelContext.save()`.
4. Nếu save lỗi, dọn file orphan theo chính sách; tránh xóa file khác đang được reference.
5. Sau process death, reconcile file và metadata trước khi hiển thị Ready.

SwiftData có cơ chế autosave tùy context; để định nghĩa rõ mốc người dùng thấy “Đã lưu”, demo cần **explicit save và error handling**. Không hiển thị “Ready” chỉ vì `context.insert` đã được gọi.

### 20.4. Nên dùng thư mục nào?

| Mục đích | Gợi ý lưu | Câu hỏi cần quyết định |
| --- | --- | --- |
| Tệp nguồn/đầu ra đang import | Temporary/staging directory | TTL/cleanup sau crash |
| Ảnh đính kèm user muốn giữ trong bản nháp | App-owned persistent directory | Backup/protection/retention |
| Thumbnail có thể tái tạo từ ảnh gốc | Cache | Có thể xóa khi thiếu dung lượng |
| Dữ liệu chỉ chờ upload rồi có thể xóa | Queue-controlled file store | Chỉ xóa khi đúng backend ACK/policy |

**Cache không dành cho nội dung là bản sao duy nhất** mà user tin là đã lưu. Cache có thể bị OS dọn. Nếu chọn App Support/Documents, cần đánh giá backup flags, file protection classes và khả năng mở khi thiết bị khóa theo dữ liệu sản phẩm.

### 20.5. Khi ảnh local bị xóa ngoài ý muốn

Sau cold start:

~~~text
SwiftData: Attachment N state=ready
Filesystem: images/N.jpg missing
~~~

App phải:

- Hiển thị **“Tệp đính kèm không còn trên thiết bị”**.
- Không render placeholder cũ từ memory cache rồi báo ảnh đã lưu hợp lệ.
- Không enqueue upload từ path thiếu.
- Cho user chọn lại/recover từ server nếu được hỗ trợ.
- Ghi diagnostic có `attachmentId` và status (không log source photo contents/private URL).

Không dùng `try! Data(contentsOf:)` hoặc force unwrap `UIImage(contentsOfFile:)` cho tệp có thể biến mất.

## 21. Xử lý tệp không hợp lệ theo từng lớp kiểm chứng

### 21.1. Ma trận kiểm chứng

| Lớp | Kiểm tra | Lỗi ngăn được |
| --- | --- | --- |
| **Nguồn** | Có mở được stream/file? Có grant còn hợp lệ? | Missing/permission |
| **Raw byte count** | Tổng byte thực đọc ≤ budget | Oversized input |
| **Header/format** | Decoder hỗ trợ nội dung thật? | Fake extension/MIME |
| **Dimensions** | width/height > 0, pixel count trong budget | Decompression bomb/OOM |
| **Frames/pages** | Chỉ chấp nhận format/frame được định nghĩa | Animated/multiframe bất ngờ |
| **Decode** | Codec giải mã thành công | Truncated/corrupt |
| **Normalize** | Orientation, color, alpha, metadata policy | Preview sai/lộ EXIF |
| **Output** | Mime thực, bytes/dimensions/hash đúng | Tệp đầu ra lỗi/quá lớn |
| **Publish/commit** | File app-owned + metadata Ready đồng nhất | Broken attachment after crash |

### 21.2. “Ảnh không hợp lệ” không chỉ có một nguyên nhân

Một tệp có thể bị từ chối vì:

~~~text
Unsupported:
  codec/format hoặc representation không có.

Invalid:
  header/trailer sai, truncated, decoder không thể đọc.

OutOfBudget:
  bytes, pixels, dimensions, frames vượt policy.

Transient:
  provider/network/cloud unavailable khi tải.

Permission:
  user revoked, URI grant không còn.

Storage:
  disk full, file protection, I/O error tại app destination.
~~~

**Giữ lỗi nguyên nhân ở tầng kỹ thuật, nhưng UI không nhất thiết phải phơi chi tiết codec/path nhạy cảm**. Với dữ liệu provider không tin cậy, nên trả thông báo dễ hiểu và hành động phục hồi.

### 21.3. Không kiểm chỉ file extension

~~~text
name:          invoice.jpg
declared MIME: image/jpeg
actual bytes:  %PDF-...
~~~

**Expected:** reject/unsupported, không đổi extension backend thành `image/jpeg` chỉ để upload cho qua. Một số ảnh có magic bytes đúng nhưng phần thân hỏng; vẫn cần decode thành công.

### 21.4. Tệp có ảnh nhiều frame

HEIF có thể có nhiều representations, GIF/animated WebP có animation. Nếu sản phẩm chỉ nhận ảnh tĩnh:

- Định nghĩa có chọn frame đầu hay reject.
- Nếu flatten, thông báo nếu nội dung động sẽ bị mất.
- Không decode tất cả frames vào memory.
- Test frame count và output thực.

Một ảnh **Live Photo** trên iOS có thể mang cả ảnh tĩnh và video liên quan; nếu app chọn chỉ ảnh, cần hiểu representation mà PhotosPicker cung cấp, không giả định toàn bộ asset giống một JPEG.

### 21.5. Những con số phải tính an toàn

Tính decoded memory tối thiểu:

\[
M \approx W \times H \times B_{\text{pixel}}
\]

Với ảnh `12.000 × 8.000` và 4 bytes/pixel:

\[
M = 96.000.000 \times 4
=384.000.000\text{ bytes}\approx366{,}2\text{ MiB}
\]

Đó mới chỉ là **một bitmap**; decoder, color transform, thumbnail và UI có thể dùng thêm memory. Vì vậy giới hạn **source bytes** không ngăn được ảnh có **decoded pixel footprint** cực lớn.

### 21.6. Chỉ nhận ảnh không có nghĩa input không thể gây rủi ro

Image parser/codec là bề mặt xử lý binary phức tạp. Ngoài validation business:

- Ưu tiên decoder/framework hệ điều hành được cập nhật.
- Không tự parse tùy tiện những format phức tạp bằng code chưa được audit.
- Không thêm SDK image processing không cần thiết.
- Chạy decode trong phạm vi resource budget và concurrency có kiểm soát.
- Test malformed/fuzzed files trong môi trường được phê duyệt, không dùng ảnh người dùng thật.

Nếu app xử lý SVG/HTML hay tài liệu có nội dung chủ động khác, cần cơ chế sandbox/content policy riêng; không coi chúng như bitmap tĩnh an toàn chỉ vì tên `.svg` chứa từ “image”.

## 22. Xóa metadata nhạy cảm và bảo vệ quyền riêng tư

### 22.1. EXIF có thể chứa gì?

- GPS location/altitude, đôi khi chính xác.
- Camera model, lens, serial hoặc thông tin thiết bị trong một số định dạng.
- Ngày giờ chụp, timezone/hướng.
- Thumbnail nhúng, orientation.
- Comment, author và metadata từ công cụ chỉnh sửa.

**Không phải mọi ảnh đều có những trường này**, nhưng một ảnh do user chọn có thể chứa dữ liệu ngoài điều app cần cho phiếu EQ-204.

### 22.2. Nguyên tắc bỏ metadata theo nhu cầu

Ví dụ:

~~~text
Product needs:
  - nội dung nhìn thấy trong ảnh
  - width/height
  - attachment ID
  - thời điểm app nhập ảnh

Product does NOT need:
  - GPS gốc trong EXIF
  - camera serial/device identifiers
  - toàn bộ editing history
~~~

Nếu không cần thông tin này, normalize output và **kiểm tra lại metadata thực** trước upload. Đừng chỉ đổi tên file hoặc xóa một field database; EXIF vẫn có thể nằm trong binary output.

### 22.3. Orientation khác metadata không cần thiết

EXIF orientation có thể cần thiết để xoay ảnh đúng. Khi encode normalized image, **áp transform vào pixels** rồi có thể bỏ orientation tag, không chỉ xóa tag để ảnh bị xoay sai.

### 22.4. Ảnh người dùng là dữ liệu nhạy cảm theo bối cảnh

Ảnh thiết bị công nghiệp có thể chứa:

- Khuôn mặt người lao động.
- Biển số xe, số serial, mã tài sản.
- Địa điểm/không gian riêng.
- Sơ đồ bảo mật, nhãn hồ sơ khách hàng.

App cần có:

- Trạng thái lưu local/sync được giải thích rõ.
- Quyền xóa và retention policy.
- Kiểm soát account/tenant.
- Quy tắc ai được xem ảnh ở backend.
- Không đưa full image/thumbnail vào crash analytics nếu không cần.
- Test fixtures giả thay vì chia sẻ ảnh thật của khách hàng.

### 22.5. Không tự upload ảnh ngay sau picker

Một số sản phẩm cho người dùng cơ hội **xem trước, cắt/che thông tin, bỏ ảnh**, rồi mới lưu hoặc upload. Nếu business contract cho phép chỉnh trước, hãy giữ ảnh ở trạng thái **PendingUserReview** cho đến khi user xác nhận. Không tự gửi source bytes lên vendor chỉ vì người dùng đã bấm “Chọn ảnh”.

## 23. UX khi quyền bị giới hạn, ảnh bị xóa hoặc không đọc được

### 23.1. Mỗi lỗi cần một hành động phục hồi

| Trạng thái kỹ thuật | Thông báo người dùng | Hành động |
| --- | --- | --- |
| Picker cancelled | Không cần error toast | Trở lại form |
| Library limited nhưng chọn được ảnh | Không nhắc cấp full permission | Nhập đúng ảnh đã chọn |
| PermissionLost | “Ứng dụng không còn được phép đọc ảnh này.” | **Chọn lại ảnh** |
| SourceUnavailable | “Không thể truy cập ảnh này.” | **Thử lại / chọn ảnh khác** |
| Cloud/offline | “Ảnh chưa tải về được. Hãy kết nối mạng và thử lại.” khi có bằng chứng | Retry có kiểm soát |
| UnsupportedFormat | “Định dạng ảnh chưa được hỗ trợ.” | Chọn ảnh khác hoặc convert trong app nếu cho phép |
| InvalidContent | “Tệp này không phải ảnh hợp lệ hoặc đã bị lỗi.” | Chọn ảnh khác |
| TooLarge | “Ảnh vượt giới hạn xử lý của ứng dụng.” | Chọn ảnh nhỏ hơn/cho resize nếu policy hỗ trợ |
| StorageFull | “Không đủ dung lượng để lưu ảnh.” | Dọn dung lượng/thử lại, giữ các ảnh khác |
| ImportInterrupted | “Quá trình nhập ảnh chưa hoàn tất.” | Retry/reselect |
| LocalMissing | “Tệp đính kèm đã lưu không còn trên thiết bị.” | Chọn lại/tải bản server nếu có |
| SyncFailed | “Ảnh đã lưu trên thiết bị nhưng chưa đồng bộ.” | Thử đồng bộ, không xóa local |

Không dùng một nút **“Cho phép tất cả ảnh”** làm giải pháp mặc định cho mọi lỗi; nhiều lỗi không liên quan quyền và permission rộng hơn không giải quyết cloud offline/corrupt content.

### 23.2. Khi người dùng đã chỉ chọn một vài ảnh

UX đúng:

~~~text
Đính kèm ảnh (2/5)
[ảnh A: Đã lưu]  [ảnh B: Đang nhập...]
[Chọn thêm ảnh]
~~~

Không tự hiện banner:

~~~text
Bạn phải cấp quyền truy cập toàn bộ thư viện ảnh để tiếp tục.
~~~

nếu chức năng chỉ cần đúng những item user chọn và picker đã cung cấp.

### 23.3. Khi ảnh đã chọn bị xóa trước khi import

~~~text
Ảnh B — Không thể truy cập
[Thử lại] [Chọn ảnh thay thế] [Bỏ khỏi phiếu]
~~~

Nếu source đã thực sự bị xóa, retry cùng handle thường không giúp. Nhưng nếu lỗi là cloud offline, retry có thể có ích. UI tránh lời khẳng định nguyên nhân không đủ chứng cứ.

### 23.4. Khi ảnh bị xóa sau import

Nếu user xóa ảnh trong Photos/MediaStore **sau khi app đã tạo bản sao local**:

- Ảnh đính kèm của phiếu có thể vẫn LocalReady theo business rule.
- Không dùng source URI để render khi đã có local copy.
- Không tự xóa bản sao đã được người dùng đưa vào phiếu nếu chưa có yêu cầu.
- Trong màn hình chi tiết, có thể nói rõ **“Ảnh đã lưu trong phiếu”** để user hiểu đây là bản sao.

Ngược lại, khi user bấm xóa ảnh khỏi **phiếu**, app phải xử lý local file/metadata và server state theo chính sách xóa; không chỉ ẩn UI.

### 23.5. Khả năng truy cập cho người dùng

- Dùng nhãn trạng thái bằng **text và accessibility semantics**, không chỉ màu.
- Thông báo lỗi nên gắn đúng ảnh trong danh sách, có action cụ thể.
- Trên Android hỗ trợ TalkBack; trên iOS hỗ trợ VoiceOver/Dynamic Type.
- Không tự đóng màn hình ảnh nếu file hỏng, làm user mất các thay đổi khác của form.
- Khi có 5 ảnh và một ảnh bị Rejected, xác định ảnh lỗi có chiếm slot hay được thay thế, không để user bị kẹt quota vô lý.
- Ở mạng yếu, có progress/cancel và thông báo **đang tải ảnh gốc** thay vì spinner vô hạn.

## 24. Tranh chấp bất đồng bộ: lựa chọn mới, quyền đổi và callback đến muộn

### 24.1. Selection generation

~~~text
T0 selection generation=7, user chọn photo A
T1 import A bắt đầu
T2 user xóa entry A / chọn photo B, generation=8
T3 import A hoàn tất
T4 import B hoàn tất
~~~

App phải định nghĩa **owner của import job**:

- Nếu A đã bị user bỏ, không tự thêm A trở lại UI chỉ vì job kết thúc.
- Nếu A đã được xuất bản ra file cuối nhưng không còn record hợp lệ, dọn orphan theo policy.
- Nếu B thành công, đừng để callback lỗi A gắn message “B hỏng”.
- Nếu user rời editor, có chính sách tiếp tục/cancel và recovery rõ.

### 24.2. Một mô hình state reducer

~~~kotlin
data class ImageSlot(
    val slotId: String,
    val selectionGeneration: Long,
    val status: ImageStatus,
    val attachmentId: String? = null,
    val message: String? = null
)

enum class ImageStatus {
    Loading,
    Validating,
    Importing,
    Ready,
    NeedsReselection,
    Rejected,
    Failed
}

fun applyImportSuccess(
    old: ImageSlot,
    resultGeneration: Long,
    newAttachmentId: String
): ImageSlot =
    if (old.selectionGeneration != resultGeneration) {
        old // Late result belongs to a different selection.
    } else {
        old.copy(
            status = ImageStatus.Ready,
            attachmentId = newAttachmentId,
            message = null
        )
    }
~~~

**Giới hạn:** hàm thuần này chỉ ngăn UI gắn kết quả muộn; nó **không dọn file** của job cũ. File/metadata cleanup phải nằm ở import coordinator/repository, cùng quy tắc về user cancellation.

### 24.3. Không tự gom lỗi từng item vào một Boolean global

Nếu đang import ba ảnh, một cờ `isLoading` không đủ biểu diễn:

~~~text
A: Ready
B: NeedsReselection
C: Validating
~~~

Sử dụng state theo `slotId/attachmentId`, hiển thị các item độc lập, và derived total processing count. UI có thể hiển thị **“1/3 ảnh đã lưu”**, nhưng không nên báo “Đã lưu hết” khi B/C chưa Ready.

### 24.4. Thử race với process death

Các mốc quan trọng:

1. Sau picker trả handle, trước khi mở source.
2. Khi đang copy raw stream.
3. Sau copy, trước header/decode validation.
4. Sau encode output, trước publish.
5. Sau publish, trước DB transaction.
6. Sau DB commit, trước UI nhận receipt.

Sau restart, đọc **tệp và DB thật**, không đoán outcome từ UI state trước khi chết. Nếu đã commit, user thấy Ready; nếu không, hiển thị ImportInterrupted/placeholder hợp lệ hoặc dọn temp, không tạo ghi chú Ready giả.

### 24.5. Cancellation khác với rollback

- Coroutine/Task cancellation có thể dừng logic phía client, nhưng file đã ghi hoặc network upload đã gửi có thể còn.
- Một transaction SQLite đang chạy có cơ chế rollback, nhưng filesystem move đã xảy ra không tự rollback.
- Một ảnh đã upload server cần **operation xóa/bù** riêng nếu user yêu cầu xóa.
- Bấm Cancel trong picker chỉ hủy lựa chọn, **không xóa các ảnh đã nhập thành công ở những lần trước**.

### 24.6. Dùng operation ID để phục hồi import

Nếu muốn import lâu dài:

~~~text
ImportOperation:
  importId: UUID
  inspectionId: EQ-204
  state: Selected/Copying/Normalizing/Ready/Failed
  tempRelativePath: ...
  startedAt: ...
  generation: ...
~~~

**Không nên persist một raw platform picker handle rồi tin nó vẫn hợp lệ vô hạn**. Chỉ persist import operation khi có dữ liệu/nguồn đủ để resume hoặc biết phải chọn lại. Nếu không cần resume từ source, dọn temp và user chọn lại là một lựa chọn đơn giản, trung thực.

## 25. Offline-first: tách bản sao local với server upload

### 25.1. Cấu trúc outbox khi phiếu cần gửi ảnh

~~~text
AttachmentLocalReady
  attachmentId: A-204-01
  localFile: images/A-204-01.jpg
  localRevision: 2

UploadOperation
  operationId: stable UUID
  attachmentId: A-204-01
  expectedLocalRevision: 2
  state: Pending
  attemptCount: 0
  account/tenant: scoped
~~~

Mục tiêu: backend có thể nhận retry nhiều lần mà không tạo attachment trùng; local file phải được giữ đủ lâu để retry. Không dùng một URL cache/source của Photo Picker làm đầu vào worker.

### 25.2. Sau server ACK bị mất

~~~text
Client upload operation X
Server stores file, ACK lost
Client retry X using same idempotency key
Server returns same receipt
Client marks corresponding revision Synced
~~~

**Backend phải có hợp đồng idempotency phù hợp**, không tự suy retry upload lớn sẽ an toàn chỉ nhờ client có operationId.

### 25.3. Ảnh local đã Ready nhưng người dùng chuyển account

Một attachment thuộc account A không được upload bằng credential account B. Ngoài account/tenant scope trên DB/outbox, cần biết local file nào còn được giữ, bảo vệ quyền xem và xóa theo retention policy.

### 25.4. Không xóa file ngay khi request upload được gửi

Chỉ xóa local file sau một **ACK hợp lệ** và khi business policy cho phép không cần bản offline nữa. Nếu response bị mất hoặc server chưa hoàn tất, xóa file sớm sẽ khiến client không retry được. Nếu user vẫn muốn xem attachment offline, có thể phải giữ file lâu hơn cả ACK.

### 25.5. Đính kèm ảnh có dependency với phiếu

~~~text
CreateInspection -> UploadAttachment -> AttachToInspection
                                      -> SubmitInspection
~~~

Nếu file không hợp lệ hoặc bị xóa, không được đánh dấu SubmitInspection completed nếu workflow yêu cầu attachment bắt buộc. Nếu ảnh tùy chọn, cần contract rõ để phiếu vẫn được gửi mà không gửi placeholder không tồn tại.

## 26. Theo dõi vận hành và quyền riêng tư của ảnh

### 26.1. Telemetry nên ghi gì?

Các metrics hữu ích:

- Tỷ lệ user hủy picker (không xem là error).
- Import success/rejection theo **nhóm lỗi**, không log filename.
- SourceUnavailable/PermissionLost/CloudUnavailable counts.
- Output pixel distribution/byte size buckets.
- Import duration/peak memory (đo trong test).
- Orphan cleanup count và LocalMissing count.
- PendingSync oldest age nếu có đồng bộ.

Không gửi raw URI, EXIF GPS, base64 ảnh, username hoặc private file paths vào crash/analytics SDK.

### 26.2. Bằng chứng kỹ thuật phải có phạm vi

Một báo cáo:

~~~text
Case: IMAGE-CORRUPT-05
Build: 2.3.0-rc1 (synthetic)
OS: Android 14 emulator
Fixture: invalid-jpeg-header.bin
Input declared type: image/jpeg
Actual bytes: 128 KiB synthetic data
Expected: RejectedInvalidContent
Actual: RejectedInvalidContent
Memory: within device test budget
Source data: synthetic, no user photos
Result: PASS for emulator/validation logic
Hardware quality: NOT COVERED
~~~

Không biến PASS với một file giả thành khẳng định đã kiểm tra mọi malformed image trên toàn bộ codecs/OS.

### 26.3. Những thông tin cần giữ riêng tư

Khi bug report liên quan ảnh:

- Ưu tiên log error category, attachmentId test và checksum **không thể dùng để tái tạo ảnh**.
- Nếu cần file để tái hiện lỗi, dùng synthetic sample hoặc nhận consent/authorization qua kênh bảo mật và retention rõ.
- Không chia sẻ ảnh khách hàng có con người, biển số hoặc metadata GPS trong issue công khai.
- Hạn chế truy cập/staging của QA fixtures theo nhu cầu.
- Không mở rộng permission chỉ để tiện thu thập file lỗi cho developer.

## 27. Thiết kế kiểm thử: fake source, tích hợp OS và thiết bị thật

### 27.1. Các tầng kiểm thử không thay nhau

| Tầng | Kiểm chứng | Không tự chứng minh |
| --- | --- | --- |
| **Pure unit** | Policy bytes/pixels, state reducer, error mapping, generation | Platform URI/Photos framework thật |
| **Fake provider/transfer integration** | Source mất quyền, IOException, read bị ngắt, nil representation | Hành vi của toàn bộ cloud providers |
| **Android instrumented/emulator** | ActivityResult Photo Picker, URI grants, ContentResolver, permission UX, process death | Camera quality, mọi thiết bị/vendor |
| **iOS simulator/integration** | SwiftUI PhotosPicker khi hỗ trợ, FileRepresentation/SwiftData, error path | iCloud/network mọi thiết bị và camera thật |
| **Máy thật** | Camera focus, HEIC, iCloud/provider variation, memory pressure, permission changes | Mọi nội dung độc hại trên thế giới |
| **Backend contract test** | Upload idempotency, checksum, ACK, deletion | Local photo picker permission behavior |

### 27.2. Fake source nên kiểm được những tình huống gì?

Một interface:

~~~kotlin
interface SourceBytes {
    @Throws(java.io.IOException::class)
    fun open(): java.io.InputStream
}

class InMemorySource(private val bytes: ByteArray) : SourceBytes {
    override fun open(): java.io.InputStream =
        java.io.ByteArrayInputStream(bytes)
}

class DeniedSource : SourceBytes {
    override fun open(): java.io.InputStream {
        throw SecurityException("Synthetic denied")
    }
}
~~~

Với fake, có thể mô phỏng:

- `open()` ném SecurityException.
- `read()` trả lỗi sau 100 KiB.
- Source công bố size 1 MiB nhưng trả 45 MiB.
- File có JPEG magic bytes nhưng thiếu phần thân.
- Decoder báo unsupported/multi-frame/too-large.
- Ảnh đầu ra đạt 12 MiB + 1 byte, phải bị từ chối.
- User chọn lần hai khi job đầu còn chạy.

**Không đưa decoder thật vào unit test thuần nếu mục tiêu là kiểm logic reducer**; dùng fake decoder cho state tests và một bộ malformed image fixtures cho integration tests trên decoder OS thật.

### 27.3. Kiểm thử ContentResolver thực

Trên Android, có thể tạo **test ContentProvider** trong project test riêng để trả URI:

~~~text
content://test.images/photo-1
  openFile -> valid JPEG fixture

content://test.images/photo-2
  openFile -> FileNotFoundException

content://test.images/photo-3
  openFile -> partial read then IOException

content://test.images/photo-4
  query SIZE -> null, actual stream very large
~~~

App/test phải có URI grants phù hợp, không bypass hệ thống quyền trong production. Test provider này giúp chứng minh `ContentResolver` integration và cleanup, nhưng không thay test với cloud provider thật trên thiết bị thật.

### 27.4. Kiểm thử iOS theo adapter

Với iOS, có thể inject:

~~~swift
protocol SelectedPhotoSource {
    func loadToStaging() async throws -> URL
}
~~~

Test double tạo tệp tạm valid/invalid, ném lỗi denied/unavailable, trả tệp lớn hoặc delay có kiểm soát. Test ImageIO dùng **fixture thật** được tạo bằng mã/test tool đã duyệt; test PhotosPicker/PhotoKit permission UI cần simulator/thiết bị phù hợp.

### 27.5. Mô phỏng xóa file đúng thời điểm

~~~text
T0: importer bắt đầu đọc source.
T1: test provider xóa hoặc revoke source.
T2: importer đọc chunk tiếp theo / mở lại source.
T3: expect retry/reselection state, không có Ready.
~~~

Không giả định xóa tệp **khi stream đã mở** chắc làm đọc thất bại trên mọi filesystem/provider: một open file descriptor có thể tiếp tục đọc sau unlink. Vì vậy test riêng hai trường hợp:

1. Xóa/revoke **trước khi mở**.
2. Xóa/revoke **trong lúc đọc**, quan sát semantics thực.

Business rule dựa trên **đọc byte và commit có thành công hay không**, không chỉ event “delete đã xảy ra”.

### 27.6. Crash checkpoint matrix

| Checkpoint | Điều cố ý làm | Điều phải xác nhận sau restart |
| --- | --- | --- |
| C1: trước open source | Kill app | Không có attachment Ready giả |
| C2: giữa bounded copy | Kill app | Temp partial được dọn/đánh dấu |
| C3: sau raw copy, trước decode | Kill app | Không có file final bị xem hợp lệ |
| C4: sau normalized output | Kill app | Temp orphan xử lý theo TTL/recovery |
| C5: sau publish, trước DB commit | Kill app | File orphan được xử lý |
| C6: sau DB commit, trước UI receipt | Kill app | Metadata/file Ready đọc lại được |
| C7: upload commit server nhưng mất ACK | Restart worker | Không upload thành attachment trùng |

**Không cần phá process thật ở mọi unit test**: dùng repository/fault-injection để kiểm logic, sau đó chọn các checkpoint quan trọng kiểm với thiết bị/emulator và persistent storage thật.

### 27.7. Kết quả test phải đọc lại file/DB

Một test:

~~~text
Given:
  Photo A được chọn từ source hợp lệ.
When:
  Importer normalize và DB commit Ready.
  Sau đó process bị kill và app mở mới.
Expect:
  Record A có path tương đối đúng.
  File tồn tại và bytes/hash/format hợp lệ.
  UI hiển thị ảnh từ local file.
  Không cần truy cập source picker.
~~~

Không chấp nhận chỉ một thumbnail vẫn nằm trong Compose/SwiftUI memory cache làm bằng chứng persistence.

## 28. Ma trận 80 ca kiểm thử nghiệm thu

Các mã sau là mẫu cho **Field Inspection**. Cần điều chỉnh giới hạn (5 ảnh, 40 MiB raw, 12 MiB output, 9 MP output) theo cấu hình của sản phẩm. Mỗi ca ghi **tier và build/OS/fixture**, không gọi mọi case là hardware verified.

### 28.1. Chọn ảnh và quyền Android

| Mã | Tình huống | Kết quả PASS |
| --- | --- | --- |
| IMG-01 | Android user hủy Photo Picker | Không có attachment hay lỗi giả |
| IMG-02 | User chọn một ảnh trong thư viện | Không yêu cầu full media permission |
| IMG-03 | Chọn 5 ảnh | Không vượt quota 5 item trong phiếu |
| IMG-04 | Phiếu có 4 ảnh, chọn 3 ảnh | Chặn vượt 5 theo business rule |
| IMG-05 | Photo Picker fallback trên OS khác | App xử lý URI/giới hạn đúng |
| IMG-06 | URI bị revoke trước `openInputStream` | NeedsReselection, không Ready |
| IMG-07 | Source bị xóa trước khi đọc | SourceUnavailable, không crash |
| IMG-08 | Source bị xóa khi stream đã mở | Kết quả theo bytes đọc, không giả định |
| IMG-09 | Provider metadata size null | Bounded read vẫn kiểm được raw byte |
| IMG-10 | Provider khai size nhỏ hơn thực | Chặn sau max source byte |
| IMG-11 | `takePersistableUriPermission` không được hỗ trợ | Xử lý fallback, không tuyên bố vĩnh viễn |
| IMG-12 | URI persist grant nhưng file gốc bị xóa | Không xem grant là nội dung |
| IMG-13 | Android 14 Selected Photos Access partial | Gallery tự viết không coi partial là full |
| IMG-14 | User thu hẹp quyền media trong Settings | Refresh MediaStore/permission khi resume |
| IMG-15 | Chỉ cần Photo Picker | Không tự thêm quyền media rộng không cần |
| IMG-16 | User chọn ảnh cloud offline | Không nhầm với corrupt content, cho retry |

### 28.2. Chọn ảnh và quyền iOS

| Mã | Tình huống | Kết quả PASS |
| --- | --- | --- |
| IMG-17 | iOS PhotosPicker chọn 2 ảnh | Chỉ import 2 representations |
| IMG-18 | PhotosPicker hủy | Không tạo attachment rỗng |
| IMG-19 | `loadTransferable` trả nil | Error/fallback đúng, không crash |
| IMG-20 | PhotosPicker chỉ có representation khác requested | Không kết luận toàn bộ asset hỏng |
| IMG-21 | iCloud image cần download lúc offline | RetryLater/choose another, không ghi Ready |
| IMG-22 | `ReceivedTransferredFile.file` hết hạn sau closure | App dùng staged copy, không giữ URL tạm |
| IMG-23 | FileRepresentation nguồn quá lớn | Bounded copy chặn/cleanup theo policy |
| IMG-24 | PhotoKit `.limited` | Chỉ query assets được cho phép |
| IMG-25 | PhotoKit full → limited, ảnh bị bỏ khỏi selection | Refresh, NeedsReselection nếu chưa imported |
| IMG-26 | PhotoKit denied/restricted | Không ép quyền full, có hướng dẫn hợp lệ |
| IMG-27 | iOS fileImporter security-scoped URL | Start/stop scope cân bằng và file copy hợp lệ |
| IMG-28 | URL Files/cloud bị di chuyển/xóa | Không crash, nguồn unavailable |
| IMG-29 | iOS camera không có/không được cấp quyền | Fallback, không tạo output giả |
| IMG-30 | Camera callback success nhưng output rỗng | Không ghi Ready |
| IMG-31 | SwiftUI view recreated giữa import | Không duplicate import vô tình |
| IMG-32 | iOS process death sau metadata commit | Mở lại từ app container, không lệ thuộc PhotosPickerItem |

### 28.3. Nội dung không hợp lệ và budget

| Mã | Tình huống | Kết quả PASS |
| --- | --- | --- |
| IMG-33 | JPEG hợp lệ dưới mọi budget | Normalize và import thành công |
| IMG-34 | File `.jpg` chứa PDF | RejectedUnsupported/Invalid |
| IMG-35 | MIME báo JPEG nhưng bytes PNG | Xử lý theo content decoder/policy, không tin MIME |
| IMG-36 | JPEG header đúng nhưng bị truncated | Decoder fail có kiểm soát |
| IMG-37 | Input raw = 40 MiB + 1 byte | TooLarge, dọn staging |
| IMG-38 | Input raw = 0 byte | SourceEmpty/Rejected |
| IMG-39 | Width hoặc height bằng 0/bất thường | Reject trước full decode |
| IMG-40 | `width×height` có thể overflow Int | Tính Long/Int64, reject đúng |
| IMG-41 | Ảnh 12.000 × 8.000 | Chặn theo 40 MP budget |
| IMG-42 | Ảnh 6.000 × 4.000 hợp lệ | Resize có kiểm soát trong output budget |
| IMG-43 | Output JPEG > 12 MiB | Không công bố Ready |
| IMG-44 | HEIC được thiết bị hỗ trợ | Decode/normalize đúng MIME thật |
| IMG-45 | HEIC không được decoder hỗ trợ | Unsupported, cho chọn file khác |
| IMG-46 | GIF/animated WebP nhiều frame | Reject/flatten theo policy có UX |
| IMG-47 | PNG có alpha → JPEG | Có nền/đường xử lý alpha rõ |
| IMG-48 | EXIF orientation 90° | Output preview không bị xoay sai |
| IMG-49 | EXIF GPS trong source | Output upload không mang GPS nếu policy bỏ |
| IMG-50 | File hỏng trong encoding output | Không Ready, xóa temp lỗi |
| IMG-51 | Source declared size khác bytes thực | Trust bounded count, không trust metadata |
| IMG-52 | Codec decoder memory stress | Không giải mã không giới hạn, đo máy RAM thấp |

### 28.4. Lifecycle, race và lưu trữ bền vững

| Mã | Tình huống | Kết quả PASS |
| --- | --- | --- |
| IMG-53 | Chọn ảnh A rồi B nhanh | Generation cũ không ghi đè UI mới |
| IMG-54 | User xóa slot A khi import A đang chạy | A không tự quay lại vì callback muộn |
| IMG-55 | Import ba ảnh, B lỗi | A/C hợp lệ không bị mất ngoài policy |
| IMG-56 | User Back khi đang copy | Cancel/continue rõ và cleanup đúng |
| IMG-57 | Process chết giữa raw copy | Temp partial được reconcile |
| IMG-58 | Process chết sau publish trước DB | Orphan file được tìm/dọn |
| IMG-59 | Process chết sau DB commit | Ready local file đọc lại được |
| IMG-60 | File app-owned bị xóa sau commit | LocalMissing, không upload file thiếu |
| IMG-61 | File local bị corrupt sau commit | Hash/decode checks phát hiện theo policy |
| IMG-62 | Hai ảnh cùng tên gốc | Hai attachment IDs/paths riêng |
| IMG-63 | Provider filename chứa path traversal | Không dùng làm output path |
| IMG-64 | Disk full khi normalize | StorageFailed, không Ready |
| IMG-65 | Disk full khi DB commit | Orphan cleanup, không báo Saved |
| IMG-66 | Tệp tạm đã quá TTL | Cleanup an toàn, không xóa file Ready |
| IMG-67 | Tệp cache bị OS dọn | App không mất bản sao duy nhất của bản nháp |
| IMG-68 | App chuyển account A → B | Không lộ file/metadata hoặc upload bằng B |

### 28.5. Đồng bộ, UX và bảo mật

| Mã | Tình huống | Kết quả PASS |
| --- | --- | --- |
| IMG-69 | LocalReady nhưng offline | Hiển thị đã lưu trên thiết bị, chờ sync |
| IMG-70 | Upload failed sau local commit | Local file còn, retry có kiểm soát |
| IMG-71 | Backend commit rồi ACK mất | Retry cùng operation ID, không duplicate |
| IMG-72 | User xóa attachment khỏi phiếu | Local/server cleanup theo policy |
| IMG-73 | Ảnh nguồn bị xóa sau local import | Bản sao local vẫn theo product retention |
| IMG-74 | User cần chọn lại ảnh không truy cập được | UX có action và slot không bị kẹt |
| IMG-75 | Media permission denied nhưng Photo Picker vẫn đủ | Không ép cấp full permission |
| IMG-76 | TalkBack/VoiceOver | Đọc được trạng thái/error/action của từng ảnh |
| IMG-77 | Font scaling/Dynamic Type | Không cắt nút retry/reselect/delete |
| IMG-78 | Crash/analytics logs | Không chứa URI, token, EXIF GPS, full image |
| IMG-79 | Image fixture synthetic | Không trộn vào dữ liệu hiện trường production |
| IMG-80 | Case chưa chạy trên thiết bị cần thiết | NOT_RUN/BLOCKED, không tự PASS |

### 28.6. Một mẫu ghi kết quả Given–When–Expect

~~~text
Case ID: IMG-07
Given:
  Một URI ảnh đã được user chọn qua picker.
  Asset được xóa trước khi importer mở source.
When:
  Importer gọi ContentResolver.openInputStream(uri).
Expect:
  Không có AttachmentRecord Ready mới.
  SourceUnavailable hoặc NeedsReselection.
  Các attachments Ready khác của EQ-204 vẫn tồn tại.
  Không crash, không log URI nhạy cảm.
Evidence:
  DB row count + file directory check + UI state.
~~~

**PASS không phải chỉ “app không crash”**. Cần kiểm tra các invariants về file, metadata, quyền và trạng thái user.

## 29. Những sai lầm thường gặp

**“Đã chọn ảnh tức là đã lưu vào ứng dụng.”** Sai. Picker chỉ trả handle/representation; phải đọc được byte, validate, lưu và commit metadata.

**“Photo Picker cần quyền đọc toàn bộ thư viện.”** Không đúng với luồng chọn vài ảnh thông thường; đó là một lợi ích của system picker.

**“Android Photo Picker và Android 14 Selected Photos Access là cùng một permission.”** Sai. Chúng giải quyết hai loại access khác nhau.

**“User cấp quyền hôm qua thì hôm nay vẫn chắc chắn truy cập toàn bộ ảnh.”** Sai. Quyền có thể bị thu hồi/thu hẹp khi app background hoặc sau reset.

**“Nếu URI còn là chuỗi trong DB thì ảnh chắc chắn còn.”** Sai. URI không phải file copy; content provider có thể đã mất source.

**“Persistable URI grant bảo đảm file không bao giờ bị xóa.”** Sai. Grant không hồi sinh nội dung đã bị xóa/di chuyển.

**“Mọi IOException chứng minh ảnh bị xóa.”** Sai. Có thể là cloud offline, provider lỗi, dữ liệu tạm không có sẵn.

**“Nếu PhotosPicker trả nil thì user đã từ chối thư viện.”** Sai. Có thể representation requested không phù hợp hoặc chưa tải được.

**“PhotosPickerItem là đường dẫn tệp ổn định.”** Sai. Nó là handle/placeholder để yêu cầu transfer representation.

**“ReceivedTransferredFile có thể dùng sau importing closure tùy ý.”** Sai. Cần copy trong closure nếu muốn giữ.

**“iOS PhotosPicker selection đòi PHPhotoLibrary authorized.”** Không phải mặc định; không gộp hai cơ chế này.

**“PhotoKit limited là người dùng không được chọn ảnh nào nữa.”** Sai. App chỉ được truy cập asset theo phạm vi cấp, và có thể cung cấp lựa chọn lại qua UI thích hợp.

**“PHAsset localIdentifier thay thế việc nhập bản sao.”** Sai. Identifier không bảo đảm quyền hoặc byte còn tồn tại.

**“Ảnh có thumbnail trong cache thì file gốc chắc chắn đọc được.”** Sai. Preview cache có thể tồn tại sau khi source mất.

**“DISPLAY_NAME và MIME do provider trả về là nguồn tin tuyệt đối.”** Sai. Phải validate encoded bytes và decoder.

**“Tên photo.jpg luôn chứa JPEG.”** Sai. Extension có thể bị giả, đổi tên hoặc sai.

**“Kiểm magic bytes là đủ.”** Không đủ. Header đúng nhưng phần thân có thể corrupt/truncated.

**“Ảnh nén 100 KiB không thể gây OOM.”** Sai. Decoded dimensions có thể khổng lồ.

**“width * height kiểu Int luôn an toàn.”** Sai. Phải tránh overflow và có giới hạn pixels.

**“Bắt OutOfMemoryError rồi thử lại là chiến lược bảo vệ ảnh lớn.”** Sai. Phải tránh cấp bộ nhớ quá lớn ngay từ đầu.

**“Load Data(contentsOf:) xong mới so size giúp tránh memory peak.”** Không đủ. Data đã được cấp phát trước khi check.

**“5 ảnh nhỏ có thể luôn decode đồng thời không tốn tài nguyên.”** Sai. Mỗi bitmap/transform có thể chiếm nhiều MiB.

**“Đổi extension HEIC thành JPG đã chuyển định dạng.”** Sai. Phải thật sự decode/encode output.

**“Ảnh động luôn là một ảnh tĩnh một frame.”** Sai. Cần policy xử lý multiframe/animation.

**“Xóa toàn bộ EXIF mà không quan tâm orientation.”** Có thể làm preview bị xoay sai; cần áp transform rồi verify.

**“JPEG reencode chắc chắn xóa mọi trường riêng tư.”** Không được tự kết luận; cần kiểm output metadata thực.

**“Camera callback success có nghĩa output có file JPEG hợp lệ.”** Sai. Cần kiểm size/decode/output và local commit.

**“Camera app bên ngoài có thể nhận file:// trỏ vùng riêng bất kỳ.”** Sai. Dùng FileProvider/content URI grant theo contract thích hợp.

**“FileProvider nên phơi toàn bộ app-private directory cho tiện.”** Không cần thiết và tăng rủi ro; chỉ expose staging paths cần thiết.

**“Nếu user xóa ảnh ở Photos thì app phải xóa ảnh đã lưu trong phiếu.”** Không tự động; bản sao trong phiếu có lifecycle theo business contract và quyền xóa của user.

**“Nếu user xóa ảnh khỏi phiếu thì chỉ cần ẩn thumbnail.”** Sai. Cần cleanup local/DB/server theo retention policy.

**“Để ảnh duy nhất trong cache là đã bảo đảm lưu bền vững.”** Sai. Cache có thể bị OS dọn.

**“Chỉ cần gọi Room transaction là file+DB atomic.”** Sai. Filesystem không nằm trong Room transaction.

**“Sau crash giữa file publish và DB commit chắc chắn không có file mồ côi.”** Sai. Cần reconciliation.

**“SwiftData insert model tức là file đã có và dữ liệu đã save.”** Sai. Phải phân biệt filesystem, ModelContext và save receipt.

**“Lưu full path của sandbox iOS là ổn vĩnh viễn.”** Không được mặc định. Nên lưu relative path và dựng từ container directory hiện tại.

**“UI nhận callback import A muộn thì luôn áp kết quả lên item đang hiển thị.”** Sai. Phải có generation/slot/operation identity.

**“Hủy Task là đã rollback file và server side effect.”** Sai. Cancellation không đảo mọi tác dụng đã commit.

**“Đã lưu local nghĩa là đã đồng bộ cloud.”** Sai. Cần ACK server và trạng thái sync riêng.

**“Sao chép URI picker vào WorkManager là đủ cho upload sau reboot.”** Rủi ro cao. Ưu tiên file app-owned đã commit.

**“Không thấy ảnh trong server nghĩa là phải xóa ảnh local.”** Sai. Có thể chỉ mạng/ACK bị mất; giữ local để retry theo policy.

**“Để phục vụ QA có thể gửi ảnh khách hàng cùng EXIF GPS vào crash log.”** Không phù hợp minimization; dùng synthetic fixtures và đường kiểm soát dữ liệu.

**“Chỉ cần UI không crash là đã test file hỏng.”** Sai. Phải kiểm không có Ready giả, không upload, không lộ dữ liệu và cleanup đúng.

## 30. Quy trình triển khai và checklist trước khi phát hành

### 30.1. Quy trình 18 bước

1. **Chốt business contract:** loại ảnh, tối đa số item, byte/pixel/output format, retention.
2. **Chọn API ít quyền nhất:** Android Photo Picker, iOS PhotosPicker khi phù hợp.
3. **Tách picker/source/importer/file store/repository/UI**, không dùng một Activity/SwiftUI View làm nơi chứa toàn bộ logic.
4. **Thiết kế error taxonomy** và UX phục hồi cho deleted/revoked/invalid/cloud offline.
5. **Dùng attachment ID ổn định**, không dùng filename/URI gốc làm khóa business.
6. **Đọc nguồn bằng bounded stream/file representation**, không load toàn bộ vô hạn vào RAM.
7. **Kiểm loại nội dung thật**, dimensions bằng Long/Int64, frame policy và decoding failure.
8. **Normalize output** đúng orientation, alpha/color/format và giới hạn tài nguyên.
9. **Redact/strip metadata không cần**, xác minh EXIF GPS không lọt upload.
10. **Ghi tệp tạm do app quản lý**, kiểm output bytes/hash, chỉ publish khi hợp lệ.
11. **Commit metadata và outbox atomically trong database** nếu có sync.
12. **Reconcile file/DB sau process death**, cleanup orphan/expired temp.
13. **Tách LocalReady và Synced**, không xóa file trước policy/ACK.
14. **Guard race/cancellation** bằng attachmentId/selectionGeneration.
15. **Kiểm quyền thay đổi sau resume** và nguồn bị xóa dù đã giữ grant.
16. **Chạy unit/integration/device tests**, nhất là codec, cloud, camera, storage full.
17. **Đánh giá bảo mật/riêng tư** theo scope account/tenant và quyền xóa.
18. **Lưu test evidence, owner và release decision** cho những case chưa chạy.

### 30.2. Checklist Android

- [ ] Photo Picker không yêu cầu full-library permission vô ích.
- [ ] Nếu gallery tự viết, Android 14+ Selected Photos Access được xử lý.
- [ ] URI source được mở qua ContentResolver với lỗi SecurityException/FileNotFound/IO rõ.
- [ ] Persistable grant chỉ dùng khi hợp đồng cho phép và cần thiết.
- [ ] Bounded stream ngăn nguồn lớn trước khi tạo bitmap.
- [ ] ImageDecoder/decoder fallback kiểm dimensions và sampled output.
- [ ] Không trust DISPLAY_NAME/MIME để đặt output path.
- [ ] Camera output dùng FileProvider với paths/URI grants hẹp.
- [ ] Room Ready metadata chỉ commit sau file được publish.
- [ ] Có reconciliation sau crash và worker dùng app-owned local file.

### 30.3. Checklist iOS

- [ ] PhotosPicker selection không bị nhầm thành PhotoKit full authorization.
- [ ] `.limited`/`.denied`/`.restricted` được xử lý khi dùng PhotoKit.
- [ ] iCloud download failure có đường retry phù hợp.
- [ ] Không giữ ReceivedTransferredFile.file qua closure nếu chưa copy.
- [ ] FileImporter security scope có start/stop cân bằng.
- [ ] Dùng FileRepresentation và bounded copy cho ảnh lớn.
- [ ] ImageIO kiểm dimensions, frame count và bounded thumbnail.
- [ ] HEIC/HEIF/PNG/JPEG được xử lý theo backend contract.
- [ ] SwiftData metadata + app-owned file có reconciliation, không coi save là file transaction.
- [ ] Camera permission/availability/interruption và storage failure có UX rõ.

### 30.4. Checklist dữ liệu và UX

- [ ] Các ảnh trong một lô có status riêng, lỗi một ảnh không tự làm mất ảnh khác.
- [ ] User hủy picker không tạo attachment giả.
- [ ] Có các trạng thái Ready, NeedsReselection, Rejected, ImportFailed, LocalMissing.
- [ ] Có nút chọn lại/thử lại/xóa cho từng lỗi.
- [ ] Không hiện Saved trước file+DB commit.
- [ ] Không hiện Synced trước ACK server cho đúng revision.
- [ ] File nguồn bị xóa sau import không xóa bản local vô cớ.
- [ ] Có chính sách ảnh bị xóa khỏi phiếu và bản sao trên server.
- [ ] Không log raw URI, EXIF GPS, full image hoặc tokens.
- [ ] Test font lớn, TalkBack/VoiceOver và mạng offline/cloud.
- [ ] Bằng chứng sau restart dựa vào DB+file thật, không dựa image cache.
- [ ] Không đổi NOT_RUN hardware/provider test thành PASS.

### 30.5. Tiêu chí hoàn thành thực tế

~~~text
Lựa chọn:
  Đúng ảnh user cho phép, không xin quyền rộng không cần.

Nhập:
  Byte budget, decoded dimensions, format và metadata được kiểm.

Lưu:
  Tệp app-owned cùng metadata Ready; có crash reconciliation.

Phục hồi:
  Nội dung mất quyền/bị xóa/cloud offline/file corrupt có UX đúng.

Đồng bộ:
  LocalSaved khác Synced, retry theo operation identity.

Kiểm thử:
  Fake + OS integration + device + storage fault evidence.
~~~

Nếu thiếu một bước bắt buộc, hãy ghi **chưa xác minh** thay vì coi việc picker hiển thị ảnh là đã hoàn thành chức năng.

## 31. Bài tập thực hành

Các bài tập dưới đây dùng dữ liệu giả định của **Field Inspection**. Mỗi bài có điều kiện riêng; không cộng dồn ngẫu nhiên những ảnh, giới hạn hoặc kịch bản giữa các bài.

### Bài tập 1 — Chọn API ít quyền nhất

Sản phẩm chỉ cần user chọn tối đa 5 ảnh từ thư viện để đính kèm vào phiếu, không tìm kiếm toàn bộ thư viện.

Hãy chọn API Android và iOS, nêu phạm vi quyền cần thiết, và giải thích vì sao không yêu cầu `READ_MEDIA_IMAGES` trên Android hoặc `PHPhotoLibrary.authorized` trên iOS chỉ để chọn vài ảnh.

### Bài tập 2 — Phân biệt Android Photo Picker và Selected Photos Access

Hai màn hình:

~~~text
A. "Thêm ảnh": mở system Photo Picker.
B. "Thư viện của tôi": app tự query MediaStore để tạo grid.
~~~

Trên Android 14+, user chỉ cấp một tập ảnh. Hãy cho biết:

1. Màn nào dùng cơ chế selection per-item của picker?
2. Màn nào phải xét `READ_MEDIA_VISUAL_USER_SELECTED` nếu dùng quyền thư viện?
3. Khi app resume sau khi user thu hẹp quyền, màn B phải làm gì?

### Bài tập 3 — Ảnh bị xóa sau picker

~~~text
T0: user chọn ảnh N.
T1: app chỉ lưu URI của N trong database.
T2: user xóa N khỏi thư viện.
T3: app mở lại và cần upload N.
~~~

Hãy giải thích vì sao upload có thể thất bại dù URI string còn, trạng thái UI nên là gì, và điều gì phải được làm khác ở T1 nếu sản phẩm hứa ảnh có thể gửi sau khi app đóng.

### Bài tập 4 — Persistable grant không phục hồi nội dung

Sau khi chọn một tài liệu qua SAF, app gọi `takePersistableUriPermission` thành công. Ba ngày sau tài liệu bị xóa từ provider.

Hãy nêu:

- Grant còn có thể có nghĩa gì?
- Có thể đọc tài liệu đã xóa không?
- Những lỗi API có thể gặp?
- UX nên dùng “Ảnh chắc chắn bị xóa” hay “Không thể truy cập, hãy chọn lại” nếu chưa đủ bằng chứng?

### Bài tập 5 — Metadata sai

Một URI có:

~~~text
DISPLAY_NAME = "eq204.jpg"
MIME         = "image/jpeg"
SIZE         = 2,000,000 bytes
Actual bytes = 50 MiB
Product raw input budget = 40 MiB
~~~

Hãy xác định nơi phải ngừng đọc, error category, tệp temp được xử lý thế nào, và vì sao chỉ dựa `SIZE` của provider là không đủ.

### Bài tập 6 — Decompression bomb

Một input chỉ chiếm 100 KiB encoded nhưng decoder header cho kích thước:

~~~text
width  = 12,000 px
height = 8,000 px
color  = 4 bytes/pixel (giả định)
policy max decoded input = 40,000,000 pixels
~~~

Tính pixel count và memory tối thiểu cho một bitmap; chuyển sang MiB gần đúng; ảnh có được phép full decode theo policy không?

### Bài tập 7 — Tính giới hạn output

Cho ảnh hợp lệ `6.000 × 4.000 px`, cần giảm cạnh dài nhất xuống tối đa `3.000 px`, giữ aspect ratio.

1. Output width/height dự kiến là bao nhiêu?
2. Output pixel count bao nhiêu?
3. Có vượt 9 triệu pixel không?
4. Tại sao vẫn phải kiểm byte length của file JPEG sau encode?

### Bài tập 8 — Định dạng bị giả

File có tên `photo.jpg`, MIME `image/jpeg`, nhưng 4 byte đầu là `%PDF` và decoder báo unsupported.

Hãy xác định trạng thái, thông báo cho user và lý do không nên đổi extension/file header giả thành JPEG để cố upload.

### Bài tập 9 — HEIC, PNG có alpha và JPEG

Ứng dụng nhận một ảnh HEIC và một ảnh PNG có nền trong suốt; backend chỉ hỗ trợ JPEG.

Hãy mô tả:

- Khi nào decode/normalize được?
- Cần làm gì với orientation, color và alpha?
- Có thể giữ nguyên EXIF GPS hay không theo chính sách không cần vị trí?
- Vì sao phải kiểm output format thật?

### Bài tập 10 — Tệp nhiều frame

User chọn một animated GIF 20 frames nhưng sản phẩm chỉ cho phép ảnh tĩnh.

Thiết kế hai chính sách hợp lệ: **từ chối** hoặc **lấy một frame tĩnh**. Với mỗi chính sách, nêu UX và kiểm thử để tránh app tự giải mã toàn bộ 20 frames vào RAM.

### Bài tập 11 — iOS PhotosPicker ảnh cloud offline

~~~text
User chọn một ảnh trong iCloud Photos.
Phone đang offline, full image chưa được tải cục bộ.
loadTransferable(type:) thất bại.
~~~

Vì sao không nhất thiết là InvalidContent? App nên gợi ý gì? Có nên tự xin quyền full photo library để “sửa” lỗi này không?

### Bài tập 12 — iOS file representation hết hạn

Một developer giữ `ReceivedTransferredFile.file` trong DB, đóng importer closure rồi khởi chạy background Task sau 2 giờ.

Hãy giải thích sai lầm và đề xuất luồng copy trong closure với byte budget, rồi normalize và lưu app-private file. Phải dọn những file nào nếu người dùng Cancel giữa chừng?

### Bài tập 13 — PhotoKit limited access

User cấp quyền Full thư viện cho app có gallery riêng; sau đó chuyển sang Limited và loại ảnh N khỏi phạm vi.

Hãy xử lý:

1. Authorization status sau thay đổi.
2. Một `PHAsset` query theo ID N không còn kết quả.
3. Một bản sao N đã được app nhập và lưu vào phiếu trước đó.
4. Quy trình cho user chọn thêm ảnh hợp lệ.

### Bài tập 14 — Android camera capture

App tạo một output URI bằng FileProvider và dùng TakePicture. Callback trả true, nhưng file 0 byte.

Hãy quyết định có tạo AttachmentReady không, làm gì với staging file, trạng thái UI và những case cần test trên máy thật khi permission bị thu hồi/camera bị chiếm.

### Bài tập 15 — File + Room transaction

~~~text
T0: normalized output JPEG đã kiểm chứng.
T1: publish thành images/A.jpg.
T2: process bị kill.
T3: chưa kịp INSERT AttachmentReady vào Room.
~~~

Hãy mô tả file/DB sau restart và một reconciliation job an toàn. Vì sao đưa Files.move vào `RoomDatabase.withTransaction` không giải quyết được crash gap?

### Bài tập 16 — Race khi user chọn lại

~~~text
generation=11: import ảnh A bắt đầu.
generation=12: user bỏ A, chọn ảnh B.
callback A: Ready trả về muộn.
callback B: đang xử lý.
~~~

Hãy viết điều kiện áp callback vào UI, nêu cách xử lý local orphan nếu A đã tạo file, và vì sao một Boolean `loading` toàn màn hình là không đủ.

### Bài tập 17 — Xóa ảnh nguồn và xóa ảnh đính kèm

Kỹ thuật viên đã lưu ảnh trong phiếu và server đã ACK. Sau đó:

~~~text
Event 1: user xóa ảnh gốc khỏi Photos.
Event 2: user xóa ảnh đính kèm khỏi phiếu.
~~~

Hãy phân biệt lifecycle local copy/server copy ở hai sự kiện, quyền xóa dữ liệu và việc app không nên giữ ảnh mãi vì chỉ có bản backup.

### Bài tập 18 — Offline upload

Ứng dụng đã lưu file A và metadata Ready/PendingSync. Worker upload, server commit rồi ACK bị mất; client retry.

Hãy thiết kế operation ID, idempotency, điều kiện đánh dấu Synced và thời điểm có thể xóa file local. Vì sao source URI không phải lựa chọn tốt cho worker?

### Bài tập 19 — Test phân loại lỗi

Cho năm trường hợp:

~~~text
A. SecurityException lúc mở content URI.
B. ImageIO trả nil vì file corrupt.
C. iCloud asset offline, loadTransferable lỗi tạm.
D. JPEG output vượt 12 MiB.
E. Local file mất sau process death dù DB Ready.
~~~

Hãy chọn `PermissionLost`, `InvalidContent`, `TemporaryFailure`, `TooLarge` và `LocalMissing` theo trường hợp phù hợp, đồng thời nêu action cho user/QA evidence.

### Bài tập 20 — Lập kế hoạch nghiệm thu trên hai nền tảng

Lập ít nhất **12 ca Given–When–Expect**, gồm:

- System picker ít quyền.
- Android Selected Photos Access khi app tự làm gallery.
- iOS PhotoKit limited scope.
- Cloud offline và asset deleted.
- Fake JPEG, truncated file, oversized raw và oversized dimensions.
- EXIF GPS/rotation và HEIC.
- Crash trước/sau file publish và DB commit.
- User chọn ảnh mới trong lúc import cũ.
- LocalReady/PendingSync/ACK.

Với mỗi ca, chỉ ra:

1. Tier: unit, adapter integration, emulator/simulator, device, backend contract.
2. Fixture/OS/build cần ghi.
3. File/DB/UI/network assertions cụ thể.
4. Những điều kết quả **không đủ chứng minh**.

<details>
<summary>Gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1:** Android dùng `ActivityResultContracts.PickMultipleVisualMedia`; iOS dùng `PhotosPicker`. Cả hai được thiết kế để user chọn item cụ thể, thường không cần full-library access. Chỉ xin quyền gallery rộng nếu sản phẩm thực sự cần duyệt thư viện theo API khác.

**Bài 2:** A dùng selection qua system Photo Picker; B cần permission handling đúng Android 14+ và `READ_MEDIA_VISUAL_USER_SELECTED` khi áp dụng cho gallery tự viết. Khi resume phải kiểm lại permission và query MediaStore, không giữ danh sách full cũ.

**Bài 3:** URI string không bảo đảm content vẫn còn hoặc grant còn hợp lệ; trạng thái phù hợp `SourceUnavailable/NeedsReselection`. Nếu hứa upload ngoại tuyến lâu dài, ở T1 phải import bản sao app-private, validate và commit metadata/outbox trước khi thông báo Saved.

**Bài 4:** Persistable grant chỉ kéo dài quyền truy cập theo hợp đồng khi nguồn tồn tại; không phục hồi tài liệu đã xóa. Có thể gặp FileNotFoundException/IOException hoặc lỗi provider khác. Nếu chưa chắc nguyên nhân, dùng “Không thể truy cập, hãy chọn lại”.

**Bài 5:** Phải dừng ngay khi tổng byte đọc vượt **40 MiB**, trả TooLarge, xóa temp partial và không gọi decode. Metadata provider có thể sai/null; phải đếm byte thực bằng bounded stream.

**Bài 6:** Pixel count `12.000 × 8.000 = 96.000.000`, vượt 40 triệu; memory cho một bitmap 4 B/pixel là `384.000.000 byte ≈ 366,2 MiB`. Từ chối **trước khi full decode** dù encoded bytes rất nhỏ.

**Bài 7:** Ratio 0,5 → output **3.000 × 2.000 = 6.000.000 pixels**; không vượt 9 triệu. JPEG byte length còn phụ thuộc độ phức tạp ảnh, chất lượng encoder và metadata, nên vẫn phải kiểm ≤12 MiB sau encode.

**Bài 8:** Reject Invalid/Unsupported, cho chọn tệp khác. Đổi tên/extension không biến PDF thành JPEG và có thể tạo sai MIME/backend parsing.

**Bài 9:** Với decoder hỗ trợ HEIC, decode rồi encode JPEG thật; PNG alpha phải flatten đúng nền hoặc dùng format khác theo policy. Áp orientation vào pixels và kiểm metadata output để xóa EXIF GPS không cần. Output file được verify format/bytes.

**Bài 10:** Policy A: reject animation, user chọn ảnh tĩnh khác. Policy B: lấy frame được chỉ định và nói rõ mất animation, kiểm frame count/cost, không decode toàn bộ vào RAM. Cả hai có test GIF malformed/multi-frame.

**Bài 11:** iCloud chưa tải về hoặc mất mạng là lỗi source availability, không nhất thiết corrupt. Hiển thị retry khi có mạng hoặc chọn ảnh khác; full-library permission không tự giải quyết download/network.

**Bài 12:** Received file URL chỉ được bảo đảm trong importing closure; phải copy **trong closure** vào staging app-private qua bounded transfer. Sau đó validate/normalize/commit, xóa temp raw/normalized khi cancel/fail và reconcile orphan sau crash.

**Bài 13:** Status PhotoKit thành `limited`; fetch N có thể không trả vì ngoài phạm vi. Nếu N đã được import thành app-owned attachment, bản local vẫn theo retention policy, không cần lấy lại từ PhotoKit. User có thể quản lý selection qua cơ chế hệ thống thích hợp.

**Bài 14:** Không tạo Ready với file 0 byte; xóa/dọn staging, UI CaptureFailed/Retry, test camera permission revoked/locked/busy, callback false/true nhưng invalid file, orientation và memory.

**Bài 15:** Sau T2: file images/A.jpg có thể tồn tại nhưng DB chưa có row Ready, nên là **orphan**. Startup reconciliation tìm file không được reference sau TTL/transaction boundary, dọn an toàn. Room transaction không bao trùm filesystem.

**Bài 16:** Chỉ áp callback nếu `result.generation == currentSlot.selectionGeneration` và slot vẫn thuộc lựa chọn hiện tại. A bị bỏ có thể tạo orphan cần cleanup; per-slot state cần tách thay vì Boolean loading toàn màn hình.

**Bài 17:** Xóa ở Photos không tự xóa bản đã được user thêm vào phiếu; bản local/server có lifecycle riêng. Xóa attachment khỏi phiếu phải thay metadata/tệp local và phát operation xóa server nếu áp dụng; retention/backup policy cần rõ.

**Bài 18:** Operation X có stable idempotency key, account/tenant, attachmentId và localRevision; chỉ chuyển Synced sau ACK hợp lệ cho đúng revision. Không xóa file local quá sớm nếu user cần xem offline hoặc còn retry. Source URI có thể hết quyền/xóa khi worker chạy.

**Bài 19:** A → PermissionLost; B → InvalidContent; C → TemporaryFailure (khi có bằng chứng cloud offline); D → TooLarge; E → LocalMissing. Mỗi case phải verify **không có Ready/Synced giả**, UX action và diagnostics không lộ dữ liệu.

**Bài 20:** Test tối thiểu gồm picker grant, Android partial scope, iOS limited access, invalid/truncated/large image, HEIC/EXIF, cloud offline, crash checkpoints, generation race và upload ACK. Unit chứng minh logic; framework integration chứng minh URI/Photos picker; device chứng minh camera/codec/provider thực; backend contract chứng minh idempotency. Không gộp PASS giữa các tầng.

</details>

## 32. Tài liệu chính thức và cách áp dụng đúng phiên bản

Những API/quy định quyền và cách provider cung cấp nội dung có thể thay đổi theo **Android API level, targetSdk, AndroidX Activity version, iOS deployment target và Xcode version**. Khi triển khai dự án thật, luôn xem tài liệu chính thức mới nhất và kiểm thử bản build cụ thể.

### 32.1. Android

1. **Android Photo Picker:** https://developer.android.com/training/data-storage/shared/photo-picker
2. **Android Selected Photos Access / partial access:** https://developer.android.com/about/versions/14/changes/partial-photo-video-access
3. **Storage Access Framework và persistable grants:** https://developer.android.com/training/data-storage/shared/documents-files
4. **ContentResolver:** https://developer.android.com/reference/android/content/ContentResolver
5. **ImageDecoder:** https://developer.android.com/reference/android/graphics/ImageDecoder
6. **Sharing files with FileProvider:** https://developer.android.com/training/secure-file-sharing/setup-sharing
7. **Android permissions overview:** https://developer.android.com/guide/topics/permissions/overview
8. **Android app-specific storage:** https://developer.android.com/training/data-storage/app-specific

### 32.2. Apple

1. **PhotosPicker:** https://developer.apple.com/documentation/photosui/photospicker
2. **PhotosPickerItem:** https://developer.apple.com/documentation/photosui/photospickeritem
3. **FileRepresentation / Transferable:** https://developer.apple.com/documentation/coretransferable/filerepresentation
4. **PHAuthorizationStatus và quyền thư viện:** https://developer.apple.com/documentation/photos/phauthorizationstatus
5. **ImageIO CGImageSource:** https://developer.apple.com/documentation/imageio/cgimagesource
6. **Image thumbnail max pixel size:** https://developer.apple.com/documentation/imageio/kcgimagesourcethumbnailmaxpixelsize
7. **AVFoundation:** https://developer.apple.com/documentation/avfoundation
8. **SwiftData:** https://developer.apple.com/documentation/swiftdata
9. **FileManager:** https://developer.apple.com/documentation/foundation/filemanager

### 32.3. Những điểm phải kiểm tra lại khi nâng phiên bản

- **Android:** Photo Picker fallback behavior, URI grant lifetime, Android 14+ partial permissions, minSdk APIs, ImageDecoder codec support và FileProvider configuration.
- **iOS:** PhotosPicker/Transferable representations, PhotoKit limited access, cloud download behavior, ImageIO codecs, security-scoped URLs và SwiftData migration.
- **Product:** giới hạn bytes/pixels/frames, tên output MIME, chính sách EXIF, khả năng xem offline, retention và server upload contract.
- **QA:** môi trường test có/không có mạng, ảnh cloud-only, thiết bị RAM thấp, HEIC/PNG/animated formats, process death checkpoints và quyền bị thu hồi.

### 32.4. Câu hỏi review kiến trúc

1. User có thực sự cần cấp quyền toàn thư viện không, hay chọn từng ảnh là đủ?
2. Source có thể bị xóa/thu hồi hoặc tạm không tải được vào lúc nào?
3. Công đoạn nào chặn ảnh nén có decoded dimensions quá lớn **trước khi cấp bitmap**?
4. Ai sở hữu local staging, final file và cleanup sau crash?
5. Khi DB có Ready nhưng file thiếu, app thông báo gì?
6. Bản sao local được giữ bao lâu, ai có quyền xem/xóa?
7. Mỗi retry upload có giữ đúng attachment revision và idempotency key không?
8. Có test chứng minh HEIC, EXIF GPS, alpha, orientation và ảnh hỏng đúng trên máy thật không?

## Tổng kết

**Xử lý ảnh giới hạn quyền, nội dung bị xóa và tệp không hợp lệ** không chỉ là mở picker rồi hiển thị thumbnail. Trên Android, **Photo Picker** giúp user chọn đúng ảnh mà app không phải xin quyền media toàn thư viện; nếu ứng dụng tự duyệt gallery, **Selected Photos Access trên Android 14+** phải được xử lý theo phạm vi thật. Trên iOS, **PhotosPicker** cung cấp selected representations, còn **PhotoKit limited authorization** là một cơ chế truy cập thư viện khác. Cả URI Android và PhotosPickerItem/iOS security-scoped URL chỉ là **handle tới nội dung có thể thay đổi, bị xóa, mất grant hoặc cần tải từ cloud**.

Một pipeline đáng tin cậy phải **đọc nguồn có giới hạn byte, xác thực format bằng nội dung thật, kiểm dimensions/frame count trước khi full decode, chuẩn hóa orientation/alpha/color và loại metadata nhạy cảm không cần thiết**, rồi lưu file vào app-private storage dưới ID do app tạo. Vì filesystem và Room/SwiftData không cùng một transaction, **reconciliation sau crash, dọn file tạm/orphan và xác minh file khi đọc lại** là phần không thể bỏ. UI phải phân biệt **chưa chọn, đang nhập, đã lưu local, cần chọn lại, tệp bị từ chối, tệp local thiếu và chưa đồng bộ**, không ép user cấp quyền rộng để chữa mọi loại lỗi.

Trong dự án Field Inspection, một ảnh đã chọn chỉ trở thành **LocalReady** sau khi bản copy được kiểm tra và metadata được commit; **Synced** chỉ đến sau receipt của server cho đúng nội dung. Kiểm thử bằng **fake sources, ContentResolver/PhotosPicker integration, image fixtures hỏng, fault injection và thiết bị thật** giúp chứng minh dữ liệu không mất ngoài ý muốn, không chiếm bộ nhớ quá mức và không làm lộ EXIF/vị trí. **Nguyên tắc quan trọng nhất là: chỉ truy cập những ảnh user chủ động cung cấp, không tin nguồn cho tới khi kiểm chứng nội dung, và không hứa “đã lưu” khi mới chỉ nhận một URI hoặc thumbnail.**









