# Thêm ảnh vào ghi chú bằng Photo Picker

Một ứng dụng Android viết bằng **Kotlin và Jetpack Compose** cho phép người dùng tạo ghi chú văn bản, lưu bằng **Room** và đồng bộ thay đổi ngoại tuyến bằng **WorkManager**. Khi người dùng muốn đính kèm một ảnh chụp vào ghi chú, cách làm phù hợp thường là mở **Android Photo Picker** để họ chủ động chọn một ảnh, thay vì yêu cầu quyền đọc cả thư viện ảnh. Sau khi chọn, ứng dụng nhận một `content://` URI, đọc đúng ảnh được cấp quyền, tạo bản sao trong bộ nhớ riêng của app, rồi lưu metadata liên kết với ghi chú.

Chủ đề **“Thêm ảnh vào ghi chú bằng Photo Picker”** thuộc chương **Quyền và tích hợp thiết bị**. Bài đi từ lựa chọn API, quyền truy cập tối thiểu, luồng Jetpack Compose, ViewModel, lưu tệp/Room, xử lý tài khoản và đồng bộ offline cho đến kiểm thử trên emulator hoặc thiết bị. Điểm cần phân biệt: **chọn được URI không có nghĩa ảnh đã được lưu bền**, **nhận quyền đọc một ảnh không có nghĩa được đọc cả thư viện**, và **lưu thành công trên thiết bị không có nghĩa ảnh đã được tải lên server**.

## 1. Mục tiêu học tập và bối cảnh minh họa

Sau bài học, bạn có thể:

1. Giải thích Photo Picker giúp người dùng chọn ảnh với **quyền truy cập tối thiểu**, không cần xin quyền `READ_MEDIA_IMAGES` chỉ để chọn một ảnh qua picker.
2. Dùng AndroidX `ActivityResultContracts.PickVisualMedia` và `PickVisualMediaRequest` từ Compose qua `rememberLauncherForActivityResult()`.
3. Xử lý kết quả `Uri?`: `null` khi không có ảnh được chọn, URI hợp lệ chỉ là **quyền truy cập tới nguồn**, chưa phải tệp của ứng dụng.
4. Sử dụng `ContentResolver.openInputStream()` thay vì chuyển `uri.path` thành đường dẫn filesystem.
5. Kiểm tra loại ảnh, kích thước byte, khả năng giải mã, kích thước pixel và lỗi đọc cloud/provider trước khi lưu bản sao vào `filesDir`.
6. Lưu metadata của ảnh trong **Room**, gắn với đúng `accountId` và `noteId`, và quản lý trạng thái import qua ViewModel.
7. Ngăn callback picker cũ hoặc tác vụ nhập ảnh bất đồng bộ gắn ảnh nhầm vào ghi chú/tài khoản khác khi người dùng chuyển màn.
8. Phân biệt bản ảnh đang lưu offline với attachment đã được server ACK; thiết kế WorkManager upload từ **bản nội bộ bền**, không phụ thuộc URI picker hết hạn.
9. Kiểm thử hủy chọn, ảnh không được hỗ trợ, provider bị thu hồi quyền, file lớn, process death, trùng thao tác và đổi tài khoản.

**Dữ kiện ví dụ:** tài khoản `acct-A` đang đăng nhập, có ghi chú `note-42` trên máy với tiêu đề “Kế hoạch cuối tuần”. Người dùng chọn một ảnh từ thư viện để đính kèm. Ứng dụng quyết định **chỉ nhận một ảnh JPEG, PNG hoặc WebP**, dung lượng tối đa **10 MiB** và kích thước tối đa **4096 × 4096 pixel**. Đây là **chính sách minh họa của bài**, không phải giới hạn mặc định của Android Photo Picker. Những tệp khác phải được từ chối với thông báo dễ hiểu. Mọi mã tài khoản/ghi chú là dữ liệu học tập, không phải tài nguyên có thật.

## 2. Vì sao dùng Photo Picker thay vì xin quyền đọc cả thư viện?

Android cung cấp nhiều cách tương tác với ảnh. Chọn API theo **hành động người dùng thực sự yêu cầu**, không xin quyền rộng chỉ vì muốn triển khai cho nhanh.

| Tình huống | Cơ chế phù hợp | Phạm vi truy cập |
| --- | --- | --- |
| Người dùng bấm “Thêm một ảnh” vào ghi chú. | **Photo Picker** với `PickVisualMedia.ImageOnly`. | Chỉ ảnh người dùng chọn và quyền đọc URI được cấp. |
| Người dùng bấm “Thêm tối đa 5 ảnh”. | `PickMultipleVisualMedia` với giới hạn ở UI **và kiểm tra lại trong app**. | Những ảnh được chọn; không truy cập toàn bộ thư viện. |
| Người dùng muốn chụp ảnh mới bằng camera. | `TakePicture`/CameraX và URI đầu ra do app chuẩn bị. | Luồng tạo ảnh mới, **khác** chọn ảnh có sẵn. |
| Người dùng muốn chọn một PDF/ZIP. | Storage Access Framework (SAF) / `OpenDocument`. | Tài liệu được chọn, không phải bộ lọc ảnh của Photo Picker. |
| Ứng dụng cần quản lý/quét hàng loạt media trên thiết bị. | MediaStore và permission tương ứng **nếu thực sự cần**. | Mở rộng hơn, phải tuân thủ chính sách và phiên bản Android. |

**Kết luận:** chỉ để người dùng gắn một ảnh có sẵn, **không cần yêu cầu quyền rộng** như `READ_MEDIA_IMAGES` hay quyền truy cập toàn bộ storage. Photo Picker do nền tảng hoặc thành phần hệ thống phù hợp hiển thị; user chọn media và Android trao quyền truy cập URI cụ thể cho ứng dụng. UX rõ ràng hơn và bề mặt quyền ít hơn.

### 2.1. Photo Picker không phải MediaStore query tự do

Với Photo Picker, ứng dụng không nhận danh sách đường dẫn ảnh của cả máy. Nó chỉ nhận những URI user chọn. Vì vậy:

- Không cần `query(MediaStore.Images.Media.EXTERNAL_CONTENT_URI)` để “đi tìm ảnh vừa được chọn” chỉ dựa trên tên.
- Không đọc các ảnh bên cạnh ảnh được chọn, dù cùng album.
- Không tìm `/storage/emulated/0/DCIM/...` từ URI được trả về.
- Không truyền URI của ảnh đã chọn cho tài khoản/ghi chú khác nếu người dùng chưa chủ động thực hiện thao tác đó.
- Không tự khẳng định URI picker luôn có tệp vật lý trên thiết bị; ảnh có thể đến từ nhà cung cấp cloud/remote media tích hợp.

### 2.2. Không cần xin runtime media permission cho riêng picker

Nếu chỉ có luồng Photo Picker, manifest **không cần** thêm:

```xml
<!-- KHÔNG cần khai báo các quyền dưới đây chỉ để dùng Photo Picker. -->
<!-- <uses-permission android:name="android.permission.READ_MEDIA_IMAGES" /> -->
<!-- <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" /> -->
<!-- <uses-permission android:name="android.permission.MANAGE_EXTERNAL_STORAGE" /> -->
```

Đây là ví dụ **nói điều không cần làm**, không phải manifest hoàn chỉnh. Nếu ứng dụng còn chức năng khác thật sự cần MediaStore truy cập rộng, chức năng đó phải được thiết kế, giải thích và xin quyền riêng theo target SDK/Android version. Android 14+ có cơ chế **quyền truy cập ảnh được chọn** cho các ứng dụng sử dụng permission thư viện; đó là mô hình khác với việc dùng Photo Picker qua contract cho thao tác lựa chọn có chủ đích.

### 2.3. Tính khả dụng trên các phiên bản Android

Photo Picker có sẵn trên các thiết bị Android được hỗ trợ và có thể được phân phối/cập nhật qua thành phần hệ thống trên một số phiên bản trước Android 13. Khi giao diện picker nền tảng không khả dụng, các bản **AndroidX Activity Result** có thể dùng **luồng dự phòng** (ví dụ `ACTION_OPEN_DOCUMENT`), tùy phiên bản thư viện và thiết bị.

Hãy dùng contract AndroidX thay vì tự giả định mọi API level có cùng giao diện picker. **Không cam kết** biểu tượng, album, số bước thao tác hoặc quyền persist giống hệt trên mọi thiết bị. Code nên xử lý URI được trả về theo cùng nguyên tắc `ContentResolver` và có phương án đọc lỗi/chọn lại.

## 3. Luồng tổng thể: từ thao tác người dùng tới ảnh đính kèm bền

```text
Compose: nút "Thêm ảnh" tại note-42 (acct-A)
        │
        ▼
ViewModel ghi nhận yêu cầu chọn ảnh cho đúng account/note
        │
        ▼
AndroidX Photo Picker (ImageOnly)
        │
        ├── User hủy → Uri? = null → vẫn ở màn ghi chú
        │
        └── User chọn → content://... Uri
                              │
                              ▼
                  Kiểm tra session + note target
                              │
                              ▼
                  ContentResolver.openInputStream()
                              │
                              ▼
                  Kiểm tra MIME, giới hạn bytes,
                  kiểm tra kích thước/giải mã ảnh
                              │
                              ▼
                  App-private filesDir/note_images/
                  <random-id>.<ext>
                              │
                              ▼
                  Room transaction:
                  NoteImage(accountId, noteId, imageId,
                  relativeFileName, mime, bytes, status=LOCAL)
                              │
                              ▼
                  Compose hiển thị thumbnail
                  "Đã lưu ảnh trên thiết bị"
                              │
                              ▼
                  WorkManager khi mạng hợp lệ:
                  upload file nội bộ + idempotency key
                              │
                              ▼
                  Backend xác nhận → Room status=SYNCED
```

Sơ đồ cố ý **tách ba mốc**:

1. **Đã chọn ảnh:** app có URI và quyền đọc có thể có giới hạn; chưa có tệp nội bộ.
2. **Đã lưu trên thiết bị:** bytes và metadata đã được lưu bền; app không cần giữ quyền nguồn picker để hiển thị ảnh nội bộ.
3. **Đã đồng bộ:** server đã xác nhận attachment theo contract; WorkManager chỉ là scheduler, không phải bằng chứng server ACK.

### 3.1. Những gì tuyệt đối không nên lưu làm “ảnh đính kèm đã bền”

- Chỉ lưu chuỗi `content://...` của Photo Picker trong Room rồi gọi là đã nhập ảnh thành công.
- Gọi `File(uri.path)` và giả định bên ngoài dùng chung một filesystem.
- Giữ `Bitmap` lớn trong ViewModel/`rememberSaveable` rồi hy vọng nó sống qua process death.
- Sao chép ảnh sang một thư mục public không cần thiết, khiến ứng dụng khác truy cập được.
- Đánh dấu `SYNCED` chỉ vì URI chọn ảnh không null.
- Giữ bản ảnh **chưa được người dùng xác nhận** trong queue đồng bộ của tài khoản khác.

## 4. Cấu hình AndroidX Activity Result và môi trường dự án

Một ứng dụng Compose dùng Activity Result contracts cần các nhóm dependency AndroidX phù hợp:

```kotlin
// app/build.gradle.kts — trích đoạn minh họa, chọn version thật theo project.
dependencies {
    implementation("androidx.activity:activity-compose:<activity-version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<lifecycle-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>")
    implementation("androidx.room:room-runtime:<room-version>")
    implementation("androidx.room:room-ktx:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")
    implementation("androidx.work:work-runtime-ktx:<work-version>")
}
```

Các token `<...-version>` **phải được thay** bằng phiên bản thư viện tương thích với Gradle/Kotlin/Compose, không phải version có thể build nguyên văn. Mô hình này giả định app đã cấu hình Android Gradle Plugin, Kotlin, Compose, KSP và Room schema. Để xem trước ảnh bằng thư viện Coil ở mục sau, có thể thêm thư viện tải ảnh riêng, nhưng **Coil không cần thiết cho bước mở Photo Picker**.

### 4.1. Hợp đồng một ảnh

Các kiểu cốt lõi:

```kotlin
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.result.PickVisualMediaRequest

val request = PickVisualMediaRequest(
    ActivityResultContracts.PickVisualMedia.ImageOnly
)

// Contract trả Uri?:
// null: người dùng hủy/chưa chọn media được trả về
// non-null: URI tới media đã chọn; cần đọc bằng ContentResolver
```

`PickVisualMedia.ImageOnly` yêu cầu **chỉ ảnh**, không video. Điều đó **không thay** xác minh MIME/nội dung sau khi nhận URI: một provider bất thường hoặc tệp bị hỏng vẫn có thể gây lỗi khi app đọc/giải mã.

### 4.2. Hợp đồng nhiều ảnh là lựa chọn riêng

```kotlin
// Chỉ dùng nếu yêu cầu sản phẩm cho chọn nhiều ảnh.
val pickMultiple = ActivityResultContracts.PickMultipleVisualMedia(
    maxItems = 5
)
// Kết quả có kiểu List<Uri>.
```

Số lượng tối đa và hành vi giao diện có thể khác ở đường fallback; **ứng dụng vẫn phải** kiểm tra số URI thực nhận, chống trùng và giới hạn tổng dung lượng. Bài học chính triển khai **một ảnh mỗi lượt**, để phân tích đầy đủ cách nhập bền và xử lý hủy.

## 5. Jetpack Compose: mở Photo Picker từ một thao tác rõ ràng

`rememberLauncherForActivityResult()` tích hợp với Activity Result API trong Compose. Launcher được đăng ký khi Composable tham gia composition, còn lời gọi `launch()` phải bắt nguồn từ hành động như **bấm nút**. Không gọi `launch()` trực tiếp trong thân Composable vì recomposition có thể xảy ra nhiều lần.

### 5.1. Ví dụ tối thiểu chọn một ảnh

```kotlin
// com.example.notes.ui.SimpleAddPhotoButton.kt
package com.example.notes.ui

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SimpleAddPhotoButton(
    onChosen: (Uri) -> Unit,
    onCancelled: () -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri == null) {
            onCancelled()
        } else {
            onChosen(uri)
        }
    }

    Button(
        onClick = {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Thêm ảnh")
    }
}
```

**Cách đọc ví dụ:**

- `contract = PickVisualMedia()` nhận **một** URI hoặc `null`; không cần thêm runtime permission để dùng contract cho picker.
- `PickVisualMediaRequest(ImageOnly)` giới hạn giao diện lựa chọn vào ảnh.
- `onChosen(uri)` chỉ chuyển URI tới **tầng nhập ảnh**; chưa được hiển thị thông báo “Ảnh đã lưu” nếu chưa sao chép thành công.
- `onCancelled()` là nhánh hủy bình thường: giữ màn ghi chú, không sửa Room, không tạo operation mới.
- Composable không đọc tệp, giải mã ảnh hoặc giữ kết nối mạng trên main thread.

### 5.2. Không đưa logic nhập ảnh nặng vào callback UI

Một cách làm sai:

```kotlin
// KHÔNG làm trong callback của launcher:
// val bytes = context.contentResolver
//     .openInputStream(uri)?.readBytes()
// val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
// saveBlobInRememberSaveable(bitmap)
```

Nó có thể block main, đọc ảnh quá lớn vào RAM, crash do bộ nhớ hoặc giữ dữ liệu chưa bền trong UI. Thay vào đó, callback nên báo cho ViewModel một **kết quả lựa chọn**, sau đó import repository chạy trên dispatcher I/O và cập nhật Room. Preview được dựng từ **bản nội bộ đã lưu**, không phụ thuộc URI transient lâu hơn cần thiết.

### 5.3. Chuỗi hành động tối thiểu có thể test

```text
Người dùng nhấn Thêm ảnh
    │
    ▼
Launcher mở giao diện picker
    │
    ├── Hủy → giao diện ghi chú không đổi
    │
    └── Chọn → UI hiện "Đang nhập ảnh"
                    │
                    ├── Lỗi đọc/format/kích thước
                    │      → "Không thể thêm ảnh này"
                    │      → cho chọn ảnh khác
                    │
                    └── Sao chép file + Room thành công
                           → thumbnail + "Đã lưu trên thiết bị"
```

Nếu process bị Android dừng khi picker đang mở, Activity Result API có những cơ chế khôi phục kết quả theo vòng đời tương ứng, nhưng ứng dụng vẫn phải **fail closed** khi không còn biết chắc người dùng đang chọn ảnh cho ghi chú/tài khoản nào. Không tự gắn URI vừa nhận vào “ghi chú đầu tiên đang mở” chỉ vì ViewModel cũ không còn.

## 6. ViewModel quản lý đúng yêu cầu chọn, ghi chú và phiên tài khoản

Một callback của picker có thể đến sau khi Activity tạm dừng, sau rotation, hoặc sau khi người dùng đã đổi ghi chú trong lúc giao diện chọn ảnh mở. App nhiều tài khoản càng phải tránh gắn một ảnh từ tài khoản A vào ghi chú của B.

### 6.1. State machine đơn giản, không giữ ảnh lớn trong RAM

```text
Idle
  │ bấm "Thêm ảnh" đúng account + note
  ▼
AwaitingPicker(requestId, session, note)
  │
  ├── Uri null / hủy ───────────────────────→ Idle
  ├── Target/session thay đổi ──────────────→ Idle
  └── Uri được chọn đúng yêu cầu
             ▼
         Importing(requestId, note)
             │
             ├── lỗi/cancel ────────────────→ Failed/Idle
             └── file + Room commit
                     ▼
                    Saved(imageId, note)
                     │
                     ▼
                    Idle khi UI tiêu thụ xong
```

**Không** coi một URI được callback trả về là tín hiệu chắc chắn mở được ảnh; quyền có thể không khả dụng khi đọc. Trạng thái `Importing` cần tồn tại đến khi import được xác nhận.

### 6.2. Định nghĩa phiên và giao diện nhập ảnh

```kotlin
// com.example.notes.photos.PhotoContracts.kt
package com.example.notes.photos

import android.net.Uri

data class SessionStamp(
    val accountId: String,
    val generation: Long
)

interface ActiveSession {
    // generation phải thay đổi khi logout/login/chuyển account,
    // kể cả đăng nhập lại cùng account.
    fun current(): SessionStamp?
}

data class ImportedPhoto(
    val imageId: String,
    val accountId: String,
    val noteId: String
)

interface AddPhotoToNote {
    suspend fun add(
        expectedSession: SessionStamp,
        noteId: String,
        sourceUri: Uri
    ): ImportedPhoto
}

sealed interface AddPhotoUiState {
    data object Idle : AddPhotoUiState
    data object AwaitingPicker : AddPhotoUiState
    data object Importing : AddPhotoUiState
    data class Saved(val imageId: String) : AddPhotoUiState
    data class Failed(val message: String) : AddPhotoUiState
}
```

`SessionStamp.generation` là một **số phiên do lớp session quản lý**, không phải timestamp suy đoán. Nếu A đăng xuất rồi đăng nhập lại A, `accountId` giống nhau nhưng generation phải khác để callback cũ không được cấp quyền. Với ứng dụng hỗ trợ nhiều cửa sổ hoặc tài khoản, tầng session thực tế cần serial hóa cập nhật danh tính và các use case đang chạy theo chính sách.

### 6.3. ViewModel bảo vệ callback tới muộn

```kotlin
// com.example.notes.photos.AddPhotoViewModel.kt
package com.example.notes.photos

import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.util.UUID

class AddPhotoViewModel(
    private val sessions: ActiveSession,
    private val importer: AddPhotoToNote
) : ViewModel() {
    private data class Target(
        val accountId: String,
        val noteId: String
    )

    private data class PendingPick(
        val requestId: String,
        val stamp: SessionStamp,
        val target: Target
    )

    private var target: Target? = null
    private var pending: PendingPick? = null
    private var importJob: Job? = null
    private var generation = 0L

    private val _state =
        MutableStateFlow<AddPhotoUiState>(AddPhotoUiState.Idle)
    val state: StateFlow<AddPhotoUiState> = _state.asStateFlow()

    fun onTargetChanged(accountId: String, noteId: String) {
        val next = Target(accountId, noteId)
        if (target != next) {
            target = next
            pending = null
            generation += 1
            importJob?.cancel()
            _state.value = AddPhotoUiState.Idle
        }
    }

    fun beginPick(accountId: String, noteId: String): Boolean {
        if (pending != null || importJob?.isActive == true) return false
        val expected = Target(accountId, noteId)
        val stamp = sessions.current() ?: return false
        if (target != expected || stamp.accountId != accountId) {
            return false
        }

        pending = PendingPick(
            requestId = UUID.randomUUID().toString(),
            stamp = stamp,
            target = expected
        )
        _state.value = AddPhotoUiState.AwaitingPicker
        return true
    }

    fun onPickerResult(uri: Uri?) {
        val pick = pending ?: return
        pending = null

        if (uri == null) {
            _state.value = AddPhotoUiState.Idle
            return
        }
        if (sessions.current() != pick.stamp ||
            target != pick.target
        ) {
            _state.value = AddPhotoUiState.Idle
            return
        }

        val ticket = ++generation
        _state.value = AddPhotoUiState.Importing
        importJob = viewModelScope.launch {
            try {
                val photo = importer.add(
                    expectedSession = pick.stamp,
                    noteId = pick.target.noteId,
                    sourceUri = uri
                )
                if (generation == ticket &&
                    target == pick.target &&
                    sessions.current() == pick.stamp &&
                    photo.accountId == pick.target.accountId &&
                    photo.noteId == pick.target.noteId
                ) {
                    _state.value = AddPhotoUiState.Saved(
                        photo.imageId
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (generation == ticket) {
                    _state.value = AddPhotoUiState.Failed(
                        "Không thể thêm ảnh này. Hãy chọn ảnh khác."
                    )
                }
            }
        }
    }

    fun dismissMessage() {
        if (_state.value is AddPhotoUiState.Saved ||
            _state.value is AddPhotoUiState.Failed
        ) {
            _state.value = AddPhotoUiState.Idle
        }
    }

    fun onSessionChanged() {
        pending = null
        generation += 1
        importJob?.cancel()
        _state.value = AddPhotoUiState.Idle
    }
}
```

**Đọc code theo bất biến:**

- `beginPick()` chỉ cho phép chọn ảnh khi **đúng target** và **đúng tài khoản trong session**; không lấy accountId từ URI picker.
- Mỗi lần chỉ có **một** yêu cầu picker còn chờ. Activity Result callback không cung cấp một request ID tùy biến; ViewModel giữ ngữ cảnh của yêu cầu duy nhất, tránh nhầm kết quả hai lần `launch()`.
- `onTargetChanged()` và `onSessionChanged()` làm vô hiệu hóa yêu cầu cũ và hủy import đang chạy. Một callback cũ phải được **bỏ qua**, không gắn vào target mới.
- `generation` bảo vệ state/UI khỏi kết quả job cũ. Nó **không** thay kiểm tra ownership/authorization trong repository.
- `AddPhotoUiState.Saved` chỉ được hiển thị sau importer trả về, nhưng importer phải chỉ trả về **sau khi file và metadata Room đã được commit**.
- Nếu process chết, ViewModel mới bắt đầu `Idle`; không lưu `pending=true` hoặc một URI picker transient vào DataStore rồi âm thầm nhập vào ghi chú khác.

**Giới hạn:** `importJob?.cancel()` có thể không đảo ngược một transaction Room đã hoàn thành trước khi cancellation được nhận. Vì vậy repository luôn phải lưu ảnh theo **account/note ban đầu**, còn UI hiện tại không hiển thị ảnh A trong note B. Nếu sản phẩm yêu cầu hủy import khi chuyển route ngay cả sau khi file/DB commit, cần một chính sách rollback/xóa attachment có kiểm tra phiên; không xóa dữ liệu đã commit một cách mù quáng từ callback tới muộn.

## 7. Ghép Compose với ViewModel theo đúng note đang mở

Tạo một route nhận `accountId` và `noteId` từ navigation/session đã được xác minh. Trong ví dụ, người dùng chỉ cần bấm nút rồi chờ kết quả; không phải tự quản lý URI trong Composable.

```kotlin
// com.example.notes.photos.AddPhotoRoute.kt
package com.example.notes.photos

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AddPhotoRoute(
    accountId: String,
    noteId: String,
    viewModel: AddPhotoViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(accountId, noteId) {
        viewModel.onTargetChanged(accountId, noteId)
    }

    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        viewModel.onPickerResult(uri)
    }

    Column(modifier = Modifier.padding(16.dp)) {
        Button(
            enabled = state !is AddPhotoUiState.Importing &&
                state !is AddPhotoUiState.AwaitingPicker,
            onClick = {
                if (viewModel.beginPick(accountId, noteId)) {
                    picker.launch(
                        PickVisualMediaRequest(
                            ActivityResultContracts
                                .PickVisualMedia.ImageOnly
                        )
                    )
                }
            }
        ) {
            Text("Thêm ảnh vào ghi chú")
        }

        when (val current = state) {
            AddPhotoUiState.Idle -> Unit
            AddPhotoUiState.AwaitingPicker ->
                Text("Đang chọn ảnh")
            AddPhotoUiState.Importing ->
                Text("Đang nhập ảnh vào ghi chú…")
            is AddPhotoUiState.Saved ->
                Text("Đã lưu ảnh trên thiết bị")
            is AddPhotoUiState.Failed ->
                Text(current.message)
        }
    }
}
```

Nếu hệ thống trả `null`, `onPickerResult(null)` đưa state về Idle mà không thêm ảnh. Nếu nhập thất bại, UI cho người dùng **chọn lại**; không tự động mở picker liên tiếp trong một vòng lặp. Đối với production, nên đặt nút Retry hoặc snackbar có thông điệp cụ thể và thuộc tính accessibility phù hợp.

**Chi tiết điều hướng:** `LaunchedEffect(accountId,noteId)` chỉ cập nhật target khi effect chạy. Một lượt bấm rất sớm hoặc route chưa sẵn sàng có thể bị `beginPick()` từ chối — đây là fail-closed, không phải cớ bỏ điều kiện check. Với Compose Navigation, có thể scope ViewModel theo `NavBackStackEntry` của note và hủy/khóa đúng khi entry bị loại, tránh dùng một VM toàn ứng dụng lưu target của nhiều màn.

## 8. Đọc URI an toàn: MIME, kích thước và ảnh có thể giải mã

Photo Picker trả `Uri` với scheme thường là `content://`. App không sở hữu đường dẫn nguồn và có thể không giữ quyền đọc mãi. `ContentResolver` mới là API đúng để yêu cầu dữ liệu từ provider.

### 8.1. Không tin vào đường dẫn URI hoặc tên file

Một URI ví dụ:

```text
content://media/picker/0/com.android.providers.media.photopicker/media/123
```

Nó **không** có nghĩa file đang nằm ở `/storage/emulated/0/.../123`. Một URI cũng có thể trỏ tới nội dung cloud được provider tải xuống khi được mở. Không nên:

```kotlin
// SAI: content URI path không phải đường dẫn filesystem dùng chung.
// val selectedFile = File(uri.path!!)
// val rawBytes = selectedFile.readBytes()

// ĐÚNG nguyên tắc:
// val input = context.contentResolver.openInputStream(uri)
```

Việc đọc có thể báo `SecurityException` khi grant không còn hợp lệ, `FileNotFoundException` khi ảnh đã bị xóa/di chuyển, `IOException` khi provider/cloud thất bại hoặc trả `null`. Không để một trường hợp này làm crash toàn ứng dụng; giữ ghi chú đang có và cho user chọn lại.

### 8.2. Kiểm tra theo các lớp, không chỉ extension

Một chính sách nhập ảnh minh họa:

| Bước | Điều kiện | Nếu không đáp ứng |
| --- | --- | --- |
| Scheme | Nhận URI có thể đọc qua ContentResolver, trong ví dụ yêu cầu `content://`. | Dừng import, không nối URI thành filesystem path. |
| MIME | Chỉ `image/jpeg`, `image/png`, `image/webp`. | Báo định dạng chưa hỗ trợ; không gắn note. |
| Kích thước bytes | Tối đa 10 MiB, **kiểm tra ngay trong lúc streaming**. | Hủy, xóa tệp tạm, không tạo Room row. |
| Kiểu nội dung thực tế | Bộ giải mã ảnh nhận biết header/pixel hợp lệ. | Báo ảnh hỏng hoặc không hỗ trợ; không chỉ tin MIME. |
| Kích thước pixel | Rộng/cao dương và không quá 4096 mỗi chiều. | Báo ảnh quá lớn theo chính sách ví dụ. |
| Đích lưu | Tệp trong `filesDir/note_images/` được tạo với tên ngẫu nhiên. | Không đánh dấu ảnh đã lưu. |
| Liên kết ghi chú | Session còn hợp lệ, ghi chú thuộc account ban đầu, transaction Room thành công. | Không gắn vào note khác; dọn bản tạm khi an toàn. |

Một số thiết bị chụp ảnh **HEIC/HEIF**. Bài minh họa chọn chính sách **không chấp nhận trực tiếp** các định dạng đó để code rõ ràng; sản phẩm thật có thể bổ sung bước giải mã/chuyển đổi sang JPEG/WebP với API hỗ trợ, giới hạn tài nguyên và kiểm thử EXIF. **Không có nghĩa Photo Picker chỉ có JPEG/PNG/WebP.** Nếu người dùng chọn ảnh HEIC mà sản phẩm chưa hỗ trợ, cần nói rõ và cho chọn lại/chuyển đổi theo chính sách, không crash.

### 8.3. Tệp tạm và ảnh nội bộ: hai đối tượng khác nhau

```text
Photo Picker content URI (quyền nguồn có hạn)
             │
             ▼
  ContentResolver.openInputStream()
             │ giới hạn bytes
             ▼
  filesDir/note_images/.8f...c1.part
             │ xác minh decode/bounds
             ▼
  filesDir/note_images/8f...c1.jpg
             │
             ▼
  Room PhotoEntity.fileName = "8f...c1.jpg"
```

Tệp `.part` chỉ là **staging**, không được hiển thị hoặc upload như bản đã nhập. Một file cuối có thể tồn tại trước khi transaction Room được commit; nếu process bị kill ở khoảng đó, sẽ có **file orphan**. Bài sẽ trình bày cách dọn và đối soát thay vì giả vờ hai storage khác loại có một transaction nguyên tử chung.

### 8.4. Store sao chép ảnh có giới hạn vào app-private storage

```kotlin
// com.example.notes.photos.LocalPhotoStore.kt
package com.example.notes.photos

import android.content.Context
import android.graphics.BitmapFactory
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException
import java.util.Locale
import java.util.UUID

data class LocalPhotoFile(
    val imageId: String,
    val fileName: String,
    val mimeType: String,
    val sizeBytes: Long,
    val width: Int,
    val height: Int
)

class LocalPhotoStore(
    private val context: Context
) {
    companion object {
        const val MAX_BYTES = 10L * 1024 * 1024
        const val MAX_DIMENSION = 4096
    }

    private val formats = mapOf(
        "image/jpeg" to "jpg",
        "image/png" to "png",
        "image/webp" to "webp"
    )

    suspend fun copyFromPicker(uri: Uri): LocalPhotoFile =
        withContext(Dispatchers.IO) {
            require(uri.scheme == "content") {
                "Expected content URI from picker"
            }
            val mime = context.contentResolver
                .getType(uri)
                ?.lowercase(Locale.ROOT)
                ?: throw IOException("Image MIME type is unavailable")
            val extension = formats[mime]
                ?: throw IOException("Unsupported image format")

            val folder = File(
                context.filesDir, "note_images"
            )
            if (!folder.isDirectory && !folder.mkdirs()) {
                throw IOException("Cannot create private image directory")
            }

            val imageId = UUID.randomUUID().toString()
                .replace("-", "")
            val temporary = File(folder, ".$imageId.part")
            val destination = File(
                folder, "$imageId.$extension"
            )

            try {
                val input = context.contentResolver
                    .openInputStream(uri)
                    ?: throw FileNotFoundException(
                        "Media provider returned no stream"
                    )
                var copied = 0L
                input.use { source ->
                    temporary.outputStream().use { target ->
                        val buffer = ByteArray(16 * 1024)
                        while (true) {
                            currentCoroutineContext().ensureActive()
                            val count = source.read(buffer)
                            if (count == -1) break
                            if (count == 0) continue
                            if (copied + count > MAX_BYTES) {
                                throw IOException("Image exceeds size limit")
                            }
                            target.write(buffer, 0, count)
                            copied += count
                        }
                        target.flush()
                    }
                }
                if (copied == 0L) {
                    throw IOException("Image is empty")
                }

                // Chỉ đọc header/bounds, không giải mã cả bitmap vào RAM.
                val options = BitmapFactory.Options().apply {
                    inJustDecodeBounds = true
                }
                BitmapFactory.decodeFile(
                    temporary.absolutePath, options
                )
                val width = options.outWidth
                val height = options.outHeight
                if (width <= 0 || height <= 0 ||
                    width > MAX_DIMENSION ||
                    height > MAX_DIMENSION
                ) {
                    throw IOException("Invalid image dimensions")
                }

                if (!temporary.renameTo(destination)) {
                    throw IOException("Cannot finalize image")
                }
                LocalPhotoFile(
                    imageId = imageId,
                    fileName = destination.name,
                    mimeType = mime,
                    sizeBytes = copied,
                    width = width,
                    height = height
                )
            } catch (error: Throwable) {
                temporary.delete()
                destination.delete()
                throw error
            }
        }

    fun localFile(fileName: String): File {
        // fileName chỉ được sinh nội bộ, nhưng vẫn kiểm tra khi đọc Room.
        require(
            Regex("""[0-9a-f]{32}\.(jpg|png|webp)""").matches(fileName)
        ) { "Invalid local photo file name" }
        val folder = File(
            context.filesDir, "note_images"
        ).canonicalFile
        val candidate = File(folder, fileName).canonicalFile
        require(candidate.parentFile == folder) {
            "Path outside private image directory"
        }
        return candidate
    }

    suspend fun deleteByFileName(fileName: String) {
        withContext(Dispatchers.IO) {
            val file = localFile(fileName)
            if (file.exists() && !file.delete()) {
                throw IOException("Cannot remove local image")
            }
        }
    }
}
```

**Quan trọng về regex:** biểu thức dùng Kotlin raw string `"""[0-9a-f]{32}\.(jpg|png|webp)"""`; dấu `\.` là dấu chấm literal trong regex. Mục đích bất biến là **chỉ tên file do app sinh**, không cho dấu `/`, `..` hoặc thư mục tùy ý.

Những giới hạn của mẫu:

- `BitmapFactory.Options.inJustDecodeBounds` giúp kiểm tra **header và kích thước** mà **không nạp toàn bộ bitmap**. Nó **không chứng minh toàn bộ payload có thể giải mã thành công** và không thay kiểm tra nội dung độc hại, metadata, frame động hoặc đường đi EXIF. Nếu sản phẩm cần bảo đảm có thumbnail hợp lệ ngay khi nhập, nên có bước giải mã **ảnh thu nhỏ có giới hạn** trong tác vụ nền trước khi đánh dấu Saved; khi giải mã thất bại, dọn staging và không tạo row. Đối với nguồn thiếu header hỗ trợ, từ chối chứ không cố mở rộng quyền storage.
- `mime` từ provider là một chỉ dẫn, **không phải chứng minh mật mã** rằng bytes đúng JPEG/PNG/WebP. Để bảo vệ việc xuất/hiển thị ở mức cao, cần kiểm tra magic signature, xử lý metadata và decode có giới hạn theo định dạng của sản phẩm.
- `copyFromPicker()` chỉ tạo **file nội bộ**; chưa gắn vào ghi chú. Nếu process chết sau `renameTo()` mà trước Room insert, cần dọn orphan theo mục 11.
- Nếu ảnh nằm trên cloud hoặc trong vùng bảo vệ riêng của provider, `openInputStream()` có thể cần thời gian hoặc thất bại; chạy trên I/O, tôn trọng cancellation và cho user thử lại.
- Ví dụ dùng file có tên ngẫu nhiên, không có title/đường dẫn gốc hay account ID trong tên. Điều này hạn chế rò thông tin qua filename; nội dung ảnh vẫn có thể mang EXIF GPS và các metadata nhạy cảm.

### 8.5. Thực tế của URI grant và quyền dài hạn

Quyền đọc URI từ Photo Picker được cấp cho thao tác lựa chọn, **không nên được giả định tồn tại vĩnh viễn** qua reboot, app restart, provider thay đổi hoặc quá trình nền dài. Các cơ chế SAF/Photo Picker có thể hỗ trợ **persistable URI access** trong điều kiện/phiên bản nhất định, nhưng phải gọi `takePersistableUriPermission()` chỉ khi hệ thống **đã cấp quyền phù hợp** và thiết kế có lý do giữ lâu.

Trong bài này, cách đơn giản và đáng tin cậy là **sao chép bytes ngay khi callback trả URI** vào `filesDir`, rồi dùng file nội bộ cho preview/Room/WorkManager. Không dùng chuỗi URI Picker như một đường dẫn upload sẽ được worker mở sau nhiều giờ. Nếu copy không thành công, **không** tạo metadata như thể attachment đã bền.

## 9. Liên kết ảnh với ghi chú qua Room

Sau khi file được copy thành công, ứng dụng cần lưu metadata giúp giao diện và worker biết **file nào thuộc ghi chú nào**. Không lưu toàn bộ bitmap/ảnh dung lượng lớn trực tiếp trong `SavedStateHandle` hoặc một `MutableStateFlow`; có thể lưu các trường nhỏ trong Room và đặt bytes ảnh vào app-private files.

### 9.1. Entity ghi chú và ảnh đính kèm

```kotlin
// com.example.notes.data.local.NoteAndImageEntities.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String
)

@Entity(
    tableName = "note_images",
    primaryKeys = ["accountId", "imageId"],
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class NoteImageEntity(
    val accountId: String,
    val noteId: String,
    val imageId: String,
    val fileName: String,
    val mimeType: String,
    val byteCount: Long,
    val width: Int,
    val height: Int,
    // LOCAL: file đã nhập trên thiết bị, chưa ACK từ server
    // SYNCED: backend đã xác nhận attachment này
    val syncState: String = "LOCAL"
)
```

**Lý do khóa ghép:** cùng một `noteId` có thể xuất hiện trong các tài khoản khác nhau. Ràng buộc theo `(accountId,noteId)` ở cả DAO, repository và ViewModel giúp tránh rò dữ liệu xuyên tài khoản. `ForeignKey.CASCADE` xóa **row ảnh** khi xóa ghi chú; nó **không tự xóa bytes của file** trên filesystem, nên cần cleanup riêng.

**Lưu ý:** ví dụ dùng `String syncState` để dễ đọc. Sản phẩm thật nên dùng enum/constant đã kiểm tra, có migration Room, policy khi thiếu file, khi xóa/sửa ảnh đang upload, và trạng thái chờ auth/failed upload.

### 9.2. DAO lưu metadata và quan sát theo ghi chú

```kotlin
// com.example.notes.data.local.NotesDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query("""
        SELECT EXISTS(
            SELECT 1 FROM notes
            WHERE accountId = :accountId AND noteId = :noteId
        )
    """)
    suspend fun exists(accountId: String, noteId: String): Boolean

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)
}

@Dao
interface NoteImageDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(photo: NoteImageEntity)

    @Query("""
        SELECT * FROM note_images
        WHERE accountId = :accountId AND noteId = :noteId
        ORDER BY imageId
    """)
    fun observeByNote(
        accountId: String,
        noteId: String
    ): Flow<List<NoteImageEntity>>

    @Query("""
        SELECT * FROM note_images
        WHERE accountId = :accountId AND imageId = :imageId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        imageId: String
    ): NoteImageEntity?

    @Query("""
        DELETE FROM note_images
        WHERE accountId = :accountId AND imageId = :imageId
    """)
    suspend fun delete(accountId: String, imageId: String): Int

    @Query("""
        UPDATE note_images
        SET syncState = 'SYNCED'
        WHERE accountId = :accountId
          AND imageId = :imageId
          AND syncState = 'LOCAL'
    """)
    suspend fun markSynced(
        accountId: String,
        imageId: String
    ): Int
}
```

```kotlin
// com.example.notes.data.local.NotesDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, NoteImageEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
    abstract fun noteImageDao(): NoteImageDao
}
```

`ORDER BY imageId` cho thứ tự ổn định theo ID, **không** có nghĩa thứ tự ảnh được chọn hay thời gian tạo. Nếu sản phẩm muốn kéo thả ảnh hoặc “ảnh mới nhất ở đầu”, cần trường `position`/`createdAt` và quy tắc cập nhật riêng. Tránh suy thứ tự thời gian chỉ từ UUID ngẫu nhiên.

### 9.3. Repository bảo đảm đúng session trước khi gắn file

Khi ảnh đã được copy, một bản ghi Room liên kết nó với note. Tầng này không nhận `accountId` tùy ý từ URI; nó nhận **SessionStamp đã được chụp tại lúc người dùng bấm chọn**, rồi xác minh lại ngay trước khi tạo row.

```kotlin
// com.example.notes.photos.AddPhotoRepository.kt
package com.example.notes.photos

import android.net.Uri
import androidx.room.withTransaction
import com.example.notes.data.local.NoteImageEntity
import com.example.notes.data.local.NotesDatabase

class AddPhotoRepository(
    private val sessions: ActiveSession,
    private val store: LocalPhotoStore,
    private val db: NotesDatabase
) : AddPhotoToNote {

    override suspend fun add(
        expectedSession: SessionStamp,
        noteId: String,
        sourceUri: Uri
    ): ImportedPhoto {
        check(sessions.current() == expectedSession) {
            "Session changed before import"
        }

        // Sao chép nguồn URI trước; nếu không đọc được thì không tạo row.
        val local = store.copyFromPicker(sourceUri)
        var databaseCommitted = false
        try {
            check(sessions.current() == expectedSession) {
                "Session changed while importing photo"
            }
            db.withTransaction {
                check(sessions.current() == expectedSession) {
                    "Session no longer matches"
                }
                check(
                    db.notesDao().exists(
                        expectedSession.accountId,
                        noteId
                    )
                ) {
                    "Target note no longer exists"
                }
                db.noteImageDao().insert(
                    NoteImageEntity(
                        accountId = expectedSession.accountId,
                        noteId = noteId,
                        imageId = local.imageId,
                        fileName = local.fileName,
                        mimeType = local.mimeType,
                        byteCount = local.sizeBytes,
                        width = local.width,
                        height = local.height,
                        syncState = "LOCAL"
                    )
                )
            }
            databaseCommitted = true
            return ImportedPhoto(
                imageId = local.imageId,
                accountId = expectedSession.accountId,
                noteId = noteId
            )
        } catch (error: Throwable) {
            if (!databaseCommitted) {
                // Best-effort cleanup khi transaction chưa hoàn tất.
                runCatching {
                    store.deleteByFileName(local.fileName)
                }
            }
            throw error
        }
    }
}
```

**Bất biến của ví dụ:**

- `check(sessions.current() == expectedSession)` giúp ngăn thao tác nhập ảnh khi phiên đã đổi. Nếu session/logout có thể thay đổi **đồng thời** ngay trong transaction, ứng dụng production cần thiết kế phối hợp (mutex/session generation có cùng phạm vi, hoặc cơ chế transaction điều phối) để bảo đảm chính sách chính xác. Dù có race, row vẫn mang **accountId ban đầu**, không được chuyển sang account B.
- `notesDao().exists()` được kiểm tra bên trong transaction, khóa ngoại bảo vệ trường hợp note không còn tồn tại; không tự tạo ghi chú mới chỉ vì ảnh được chọn.
- Transaction Room **không bao gồm filesystem**: dù các bước được viết liền nhau, file có thể tồn tại nhưng row chưa có nếu process chết ở giữa; hoặc row còn nhưng file bị mất do lỗi disk/cleanup không đúng.
- Biến `databaseCommitted` mô tả ý định cleanup trong luồng thường. Nếu cancellation xảy ra vào thời điểm sát lúc transaction commit, vẫn cần cơ chế kiểm kê và dọn orphan để tránh sai lệch. Không coi đây là **transaction phân tán tuyệt đối** giữa SQLite và filesystem.
- Repository chỉ trả `ImportedPhoto` sau khi row đã được lưu. UI mới có thể hiển thị “Đã lưu ảnh trên thiết bị”, **chưa** được hiển thị “Đã đồng bộ”.

### 9.4. Chính sách xóa ảnh phải xử lý cả row và bytes

Khi user xóa ảnh đã gắn, code cần quyết định:

1. Ảnh có đang được upload hoặc đã được server ACK không?
2. Có nên thêm operation **xóa attachment trên server** thay vì chỉ xóa row local?
3. Khi nào có thể xóa file vật lý mà không khiến WorkManager đang đọc file bị lỗi?
4. Nếu Room row đã xóa nhưng xóa file thất bại, làm sao dọn orphan sau này?

Một cách thực tế là lưu trạng thái `DELETE_PENDING` hoặc tombstone, tạo outbox operation phù hợp, rồi xóa file khi chắc chắn không còn consumer hợp lệ. **Không** gọi `file.delete()` ngay trong một Composable rồi giả định transaction Room sẽ đi theo. `ForeignKey.CASCADE` chỉ cascade dữ liệu **trong database**, không gọi hệ điều hành xóa file.

## 10. Hiển thị thumbnail an toàn và phản hồi giao diện

Sau khi Room phát ra `NoteImageEntity` cho note hiện hành, UI nên đọc **file nội bộ** theo `fileName` đã được tạo và kiểm tra, không sử dụng URI picker làm nguồn dài hạn. Với ảnh có kích thước lớn, tránh decode toàn bộ bitmap độ phân giải gốc trên main thread để vẽ thumbnail.

### 10.1. Tùy chọn dùng thư viện tải ảnh cho Compose

Một lựa chọn thực tế là thư viện Coil phiên bản tương thích để giải mã/thu nhỏ/caching:

```kotlin
// app/build.gradle.kts — thêm nếu sản phẩm chọn Coil 3.
dependencies {
    implementation("io.coil-kt.coil3:coil-compose:<coil-version>")
}
```

Ví dụ UI dùng `AsyncImage` của Coil 3:

```kotlin
// com.example.notes.photos.NotePhotoThumbnail.kt
package com.example.notes.photos

import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import com.example.notes.data.local.NoteImageEntity

@Composable
fun NotePhotoThumbnail(
    photo: NoteImageEntity,
    store: LocalPhotoStore
) {
    // store.localFile() xác minh tên file và canonical path.
    val imageFile = store.localFile(photo.fileName)
    AsyncImage(
        model = imageFile,
        contentDescription = "Ảnh đính kèm ghi chú",
        modifier = Modifier.size(120.dp)
    )
}
```

Thư viện tải ảnh là **lựa chọn bổ sung**, không phải yêu cầu để Photo Picker hoạt động. App có thể dùng cách giải mã ảnh khác đã được kiểm thử, nhưng cần xử lý EXIF orientation, kích thước ảnh, trạng thái placeholder/lỗi và giới hạn bộ nhớ. Nếu policy ghi chú riêng không cho hiển thị thumbnail khi chưa xác thực lại, **đừng compose thumbnail** trước khi gate unlock.

### 10.2. Hiển thị danh sách ảnh theo đúng tài khoản và ghi chú

```kotlin
// com.example.notes.photos.NotePhotosSection.kt
package com.example.notes.photos

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.notes.data.local.NoteImageDao

@Composable
fun NotePhotosSection(
    accountId: String,
    noteId: String,
    dao: NoteImageDao,
    store: LocalPhotoStore
) {
    // Ở production nên đưa Flow/UiState qua ViewModel theo route.
    // Đây là ví dụ về phạm vi truy vấn sau khi xác thực/session check.
    val photos by dao.observeByNote(
        accountId, noteId
    ).collectAsStateWithLifecycle(initialValue = emptyList())

    Column {
        photos.forEach { photo ->
            NotePhotoThumbnail(photo, store)
            Text(
                if (photo.syncState == "SYNCED") {
                    "Ảnh đã được máy chủ xác nhận"
                } else {
                    "Ảnh đã lưu trên thiết bị, chờ đồng bộ"
                }
            )
        }
    }
}
```

Trong đoạn này, `observeByNote()` tạo một Flow mỗi lần Compose recomposition, có thể tạo subscription không cần thiết. **Bản production** nên `remember(accountId,noteId,dao)` Flow hoặc đưa nó vào ViewModel dạng `flatMapLatest/stateIn` để có chính sách session và lifecycle rõ ràng; ví dụ chỉ nhấn mạnh **truy vấn phải lọc cả accountId và noteId**. Không được truyền accountId do người dùng tự gõ để đọc Room của người khác.

### 10.3. Định hướng ảnh và dữ liệu EXIF

Ảnh chụp từ camera thường có metadata **orientation**. Pixel width/height trong header có thể khác chiều hiển thị sau xoay. Nếu preview bị ngược/đổ ngang, cần thư viện decoder có xử lý EXIF hoặc xử lý orientation có kiểm tra. Khi chia sẻ/export ảnh, EXIF cũng có thể chứa **vị trí GPS, thời gian, kiểu thiết bị**: việc copy byte-for-byte vào app-private storage giữ nguyên metadata này.

Nếu sản phẩm yêu cầu bảo vệ riêng tư:

- Khi **chỉ lưu nội bộ**, xác định có cần giữ toàn bộ metadata không.
- Khi **chia sẻ ảnh**, cân nhắc tái mã hóa và loại bỏ EXIF/metadata không cần, bảo vệ dung lượng và chất lượng.
- Không log nội dung EXIF, URI nguồn, tọa độ, tên tệp gốc hoặc ảnh thumbnail vào analytics.
- Không dùng bản ảnh đã gắn với ghi chú private để tạo notification/widget công khai nếu user chưa cho phép.

### 10.4. Accessibility và trạng thái nhập ảnh

Một màn hình thân thiện phải:

- Có nút **“Thêm ảnh vào ghi chú”** đọc được bằng TalkBack.
- Khi import đang diễn ra, hiện “Đang nhập ảnh…” thay vì spinner không có nhãn.
- Khi hủy picker, quay về đúng ghi chú, giữ các ảnh đang có, không hiển thị lỗi đỏ không cần thiết.
- Khi ảnh không được hỗ trợ hoặc quá lớn, báo nguyên nhân theo **loại vấn đề**, không công bố đường dẫn URI hoặc thông tin nhạy cảm.
- Khi lưu cục bộ xong, báo “Đã lưu trên thiết bị”; khi server ACK mới báo “Đã đồng bộ”.
- Khi xóa ảnh, nêu rõ ảnh sẽ bị xóa khỏi ghi chú hay chỉ gỡ liên kết; hành động xóa dữ liệu thật cần chính sách Undo/xác nhận phù hợp.

## 11. Vòng đời nguồn ảnh, process death và dọn tệp orphan

Một tác vụ nhập ảnh có nhiều bước nhưng chỉ Room có transaction của Room. File nguồn nằm ở provider khác; file đích nằm trong filesystem; WorkManager và server là những hệ thống tách biệt. **Không có một lệnh duy nhất khiến tất cả trở thành một giao dịch nguyên tử.**

### 11.1. Các thời điểm có thể bị ngắt

| Thời điểm bị ngắt | Trên máy còn gì? | Hành động phục hồi |
| --- | --- | --- |
| User mở Photo Picker nhưng chưa chọn. | Chưa có file/row mới; chỉ có UI context. | Quay về note; nếu process mới không biết target, không tự nhập. |
| Picker trả URI nhưng app chết trước khi mở stream. | Thường chưa có bản sao nội bộ. | Cho chọn lại; không xem URI là durable attachment. |
| Đang copy vào `.part`. | Tệp tạm có thể chưa hoàn chỉnh, không có Room row. | Dọn `.part` cũ theo chính sách, không hiển thị. |
| File đã rename thành ảnh cuối nhưng Room chưa insert. | File **orphan**; không có metadata liên kết. | Kiểm kê file nội bộ không có row và dọn an toàn. |
| Room đã insert row nhưng process chết trước UI Saved. | File + row đã có. | Process mới quan sát Room và hiển thị ảnh; không nhập lần hai chỉ vì không thấy toast. |
| Room row tồn tại nhưng file bị xóa ngoài dự kiến. | Metadata mồ côi. | Hiện placeholder/lỗi, kiểm tra backup/sync, không crash. |
| Upload đã gửi nhưng response bị mất. | File + LOCAL row còn; server có thể đã ACK. | Retry/đối soát theo idempotency key, không xóa vội. |
| User gỡ app hoặc Clear storage. | Files/Room riêng của app có thể bị xóa. | Đây không phải process death; thiết kế backup/sync theo sản phẩm. |

### 11.2. Tạo cơ chế dọn tệp cũ và an toàn

Một tác vụ cleanup có thể chạy lúc app mở hoặc bằng WorkManager trong điều kiện phù hợp:

1. Lấy danh sách `fileName` đang được tham chiếu trong bảng `note_images`.
2. Lấy danh sách file trong `filesDir/note_images/`, chỉ cho phép những tên file thuộc quy tắc do app sinh.
3. Với file `.part` cũ hơn một ngưỡng an toàn và **không có import còn hoạt động**, dọn theo chính sách.
4. Với file cuối không có row, chỉ dọn nếu đủ thời gian tránh race với import vừa rename nhưng Room chưa commit.
5. Không xóa file khi một upload/preview hợp lệ đang dùng. Nếu không thể xác minh, ghi nhận và retry cleanup thay vì dọn vội.
6. Không xóa mọi file vì user vừa chuyển tài khoản; nếu policy giữ dữ liệu offline cho A, phải bảo toàn A và chỉ ẩn khỏi giao diện B.

Ví dụ hàm kiểm tra tên file trong Kotlin:

```kotlin
fun isManagedPhotoName(name: String): Boolean =
    Regex("""[0-9a-f]{32}\.(jpg|png|webp)""").matches(name)
```

**Không** lấy dấu chấm cuối của một đường dẫn bất kỳ làm bằng chứng an toàn; mọi thao tác xóa phải giới hạn trong **canonical app-private folder** và theo row/operation ownership. Một file orphan có thể chứa nội dung cá nhân; nên cân nhắc cleanup theo quota và thời gian, không ghi file name chứa title vào log.

### 11.3. Khi nào cần takePersistableUriPermission?

Đối với Photo Picker, Android có các quy tắc cấp quyền URI theo nền tảng và AndroidX fallback. Nếu nghiệp vụ đòi xử lý ảnh **rất lâu sau khi chọn** mà không copy ngay, đôi khi có thể yêu cầu giữ quyền URI:

```kotlin
// Chỉ là API minh họa cho trường hợp provider/grant có hỗ trợ.
// Không gọi vô điều kiện trên mọi URI từ mọi picker.
context.contentResolver.takePersistableUriPermission(
    uri,
    android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION
)
```

**Điều kiện:** phải có một URI grant thực sự cho phép persist trong cơ chế kết quả liên quan; nếu không, lệnh có thể ném `SecurityException`. Không gọi `takePersistableUriPermission()` như cách “nâng quyền” một URI bất kỳ. Khi không còn dùng URI đã giữ quyền, cần xử lý `releasePersistableUriPermission()` theo chính sách.

Với ứng dụng sổ tay cần offline-first, **ưu tiên copy sớm sang app-private files**. Lý do: có thể kiểm soát format/kích thước, xử lý ảnh cloud thất bại ngay khi user còn ở màn, không phụ thuộc quyền của media provider trong một job WorkManager nhiều giờ sau. Tránh lưu source URI lâu trong Room trừ khi thực sự có yêu cầu và thiết kế quyền rõ ràng.

### 11.4. Hủy lựa chọn không đồng nghĩa hủy ghi chú

Khi user bấm Back/Hủy trong Photo Picker:

- Kết quả callback `uri == null` → trạng thái chọn ảnh trở lại Idle.
- Không thêm hàng mới trong Room, không tạo file nội bộ và không enqueue upload.
- Những ảnh đã gắn trước đó vẫn hiển thị và giữ nguyên metadata.
- Nội dung văn bản ghi chú đang chỉnh không bị reset, trừ một hành động khác của user.
- Không tăng retry count WorkManager hoặc đánh dấu lỗi permission; user chỉ không chọn ảnh.

Nếu user bấm “Hủy” **trong khi đã bắt đầu import sau khi chọn**, đó là một hành động khác: cần hủy coroutine, cleanup file tạm và kiểm tra xem transaction Room đã commit chưa. Không nhầm hai loại hủy chỉ vì UI cùng dùng chữ “Hủy”.

## 12. Đồng bộ ảnh đính kèm khi offline bằng WorkManager

Photo Picker là một tương tác **foreground**. Còn upload ảnh có thể cần mạng, chờ lâu hoặc phải retry khi server tạm lỗi. Kiến trúc có thể dùng **Room outbox + WorkManager**, nhưng Worker phải đọc **file nội bộ bền**, không cố mở lại URI picker đã hết quyền.

### 12.1. Cần một operation ID riêng cho upload

Mỗi attachment local nên có:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `accountId` | `acct-A` | Không gửi bằng session/token tài khoản khác. |
| `noteId` | `note-42` | Backend xác minh note owner/quyền gắn ảnh. |
| `imageId` | UUID ngẫu nhiên | Nhận diện bản ảnh cục bộ. |
| `fileName` | `8f...c1.jpg` | Tệp do app sở hữu trong app-private folder. |
| `uploadOperationId` | `op-image-101` | Khóa idempotency bền qua retry/process death. |
| `status` | `LOCAL`, `UPLOADING`, `SYNCED`, `WAITING_AUTH` | Phân biệt tiến độ và lý do bị chặn. |
| `serverAttachmentId` | Chỉ có sau server ACK | Không tự phát sinh ID server khi chưa xác nhận. |

**Bài học:** `imageId` có thể dùng làm phần của idempotency key nếu contract backend quy định, nhưng cần thống nhất scope `(accountId,noteId,operationId,payloadHash)` và chính sách lưu kết quả. Retry **cùng thao tác** phải giữ ID; khi người dùng thay bằng ảnh khác, phải tạo operation mới theo quy tắc.

### 12.2. Worker chỉ nhận định danh nhỏ

```kotlin
// com.example.notes.photos.PhotoUploadScheduler.kt
package com.example.notes.photos

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class PhotoUploadScheduler(context: Context) {
    private val work = WorkManager.getInstance(
        context.applicationContext
    )

    fun enqueueForAccount(accountId: String) {
        val request =
            OneTimeWorkRequestBuilder<UploadNotesPhotosWorker>()
                .setInputData(workDataOf("accountId" to accountId))
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30,
                    TimeUnit.SECONDS
                )
                .build()

        work.enqueueUniqueWork(
            "photo-upload-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

Mã `workDataOf` chỉ chứa `accountId`, không nhét file bytes vào WorkManager `Data` vì kích thước InputData bị giới hạn và không phải cơ chế lưu ảnh bền. `KEEP` giảm trùng work đang active; vẫn cần xử lý race “operation mới đến ngay khi work cũ kết thúc” bằng outbox drain/reconciliation có kiểm chứng.

### 12.3. CoroutineWorker giả định use case có DI

```kotlin
// com.example.notes.photos.UploadNotesPhotosWorker.kt
package com.example.notes.photos

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

sealed interface PhotoDrainResult {
    data object FinishedThisPass : PhotoDrainResult
    data object RetryTransient : PhotoDrainResult
    data object InvalidRequest : PhotoDrainResult
}

interface PhotoUploadUseCase {
    suspend fun uploadPending(accountId: String): PhotoDrainResult
}

class UploadNotesPhotosWorker(
    context: Context,
    params: WorkerParameters,
    private val uploads: PhotoUploadUseCase
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()
        return try {
            when (uploads.uploadPending(accountId)) {
                PhotoDrainResult.FinishedThisPass -> Result.success()
                PhotoDrainResult.RetryTransient -> Result.retry()
                PhotoDrainResult.InvalidRequest -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

**Chú thích triển khai:** vì Worker có constructor tùy biến `PhotoUploadUseCase`, app phải cấu hình `WorkerFactory` hoặc tích hợp Hilt tương ứng. Đây là **khung kiến trúc**, chưa có HTTP client hay backend cụ thể. `uploadPending()` đọc outbox theo account và mở `LocalPhotoStore.localFile(fileName)` chứ không truy cập `sourceUri` của picker.

### 12.4. Nếu mạng lỗi hoặc server đã commit trước timeout

```text
Room có photo LOCAL + upload op-image-101
         │
         ▼
Worker đọc file nội bộ, gửi HTTP với Idempotency-Key
         │
         ├── HTTP 503 / timeout chưa rõ kết quả
         │      → giữ file và outbox
         │      → retry có backoff
         │
         ├── 401 không refresh được
         │      → WAITING_AUTH, chờ đúng tài khoản
         │
         ├── 403 / note bị thu hồi quyền
         │      → dừng theo policy, không retry mù
         │
         ├── validation/format rejected
         │      → trạng thái chờ user xử lý, giữ local file
         │
         └── Server ACK operation và attachment ID
                → Room transaction ghi SYNCED
                → UI hiện "Đã đồng bộ"
```

Nếu backend đã lưu ảnh nhưng response bị mất trước khi Worker ghi ACK, lần thử lại phải dùng **cùng operation ID** và hợp đồng idempotency, nếu không ảnh có thể được upload/gắn trùng. Không xóa file hoặc row ngay khi request bắt đầu; chỉ cập nhật trạng thái sau ACK đúng. Nếu user xóa ảnh trong lúc Worker đang gửi, cần cơ chế tombstone/cancellation/đối soát; `cancelWorkById()` không đảo ngược request đã tới server.

### 12.5. Khi nào không nên upload tự động?

- Ghi chú thuộc tài khoản A nhưng hiện đang đăng nhập B, và không có credential A hợp lệ: không dùng token B để gửi.
- Ghi chú riêng bị khóa mã hóa bằng khóa Keystore cần xác thực trực tiếp mỗi lần giải mã: Worker không nên tự hiện BiometricPrompt từ background hoặc bypass bảo vệ.
- Người dùng hủy Photo Picker, nên không có file/row mới để upload.
- API trả lỗi validation không thể tự phục hồi: không retry liên tục chỉ vì WorkManager có backoff.
- Thiết bị có mạng nhưng người dùng chọn chính sách chỉ upload bằng Wi-Fi/mạng không tính phí: chọn `NetworkType.UNMETERED` theo sản phẩm, không nói “CONNECTED luôn đủ” cho mọi kích thước ảnh.

### 12.6. Khoảng trống giữa Room commit và enqueue WorkManager

Sau khi `AddPhotoRepository.add()` hoàn tất, use case điều phối có thể gọi `PhotoUploadScheduler.enqueueForAccount()`. Tuy nhiên process có thể chết **ngay sau khi Room insert thành công nhưng trước khi enqueue**. Bản ảnh không được mất chỉ vì chưa kịp lên lịch: row LOCAL và file nội bộ đã bền. Khi app được mở lại hoặc một tác vụ đối soát hợp lệ được chạy, repository phải tìm những ảnh còn chờ upload **đúng tài khoản và phiên hợp lệ**, rồi enqueue thêm work nếu cần. Tránh tự tạo work duplicate không kiểm soát; `KEEP` và cơ chế claim/idempotency ở tầng dữ liệu là những lớp bảo vệ bổ sung.

Ngược lại, nếu enqueue đã thành công nhưng Android trì hoãn WorkManager do hết mạng/Doze/quota, UI vẫn phải nói **“Chờ đồng bộ”**, không tuyên bố ảnh đã thất bại hoặc mất. Cần kiểm tra `WorkInfo` để quan sát lịch chạy và **Room/server ACK** để xác nhận kết quả nghiệp vụ.

## 13. Kiểm thử: từ unit state machine tới Photo Picker thật

Một kiểm thử tốt phải chứng minh **quyết định code** và **hành vi nền tảng** ở các mức khác nhau. Gọi trực tiếp `viewModel.onPickerResult(fakeUri)` chỉ mô phỏng callback, **không** chứng minh giao diện Photo Picker thật cấp quyền đọc URI trên thiết bị.

### 13.1. Ma trận kiểm thử luồng chọn và nhập ảnh

| Ca | Thiết lập/hành động | Kết quả mong đợi |
| --- | --- | --- |
| A | Người dùng mở picker rồi bấm Back/Hủy. | Callback null; không có file/row, ảnh cũ vẫn còn. |
| B | Chọn JPEG hợp lệ 2 MiB cho A/note-42. | File nội bộ + Room row LOCAL; thumbnail hiển thị đúng note. |
| C | Chọn PNG hợp lệ. | MIME được chấp nhận, bytes/file nội bộ đúng, không đọc từ path thô. |
| D | Chọn WebP hợp lệ. | Hiển thị được nếu decoder/thư viện hỗ trợ; metadata đúng. |
| E | Chọn HEIC khi app ví dụ chưa hỗ trợ. | Từ chối có thông báo, không thêm row hoặc để file .part tồn tại lâu. |
| F | Tệp trống/hỏng header. | Lỗi import, không tạo attachment “Saved”. |
| G | Tệp vượt 10 MiB. | Dừng khi vượt giới hạn streaming; cleanup file tạm. |
| H | Ảnh có chiều > 4096 pixel. | Từ chối theo policy bài, không decode full ảnh lên RAM. |
| I | Provider trả MIME không thuộc image allowlist. | Từ chối trước khi tạo Room row. |
| J | Provider trả null stream hoặc `SecurityException`. | Giữ ghi chú, báo chọn lại; không crash. |
| K | Cloud media đang tải rồi mất mạng. | Lỗi I/O được xử lý, không gắn file incomplete; cho retry. |
| L | Người dùng đổi note-42 → note-99 trước callback. | URI cũ không tự gắn note-99; callback bị bỏ qua. |
| M | Người dùng logout A → login B trong lúc đang copy. | Không hiển thị ảnh A cho B; import bị hủy/kiểm tra session. |
| N | Import xong file nhưng process chết trước insert. | Orphan được phát hiện và dọn đúng cách, không hiện attachment giả. |
| O | Insert Room xong nhưng process chết trước toast. | Mở lại note thấy row/file bền; không nhập trùng chỉ vì toast chưa hiện. |
| P | App mở lại sau reboot. | Thumbnail đọc từ file nội bộ, không phụ thuộc source URI picker. |
| Q | WorkManager upload khi có mạng. | Chỉ gửi file thuộc đúng account/note, ACK mới chuyển SYNCED. |
| R | Server commit nhưng response timeout. | Retry cùng operationId, backend đối soát và không tạo attachment trùng. |
| S | Xóa note bằng Room cascade. | Row ảnh được xóa; file vật lý xử lý cleanup riêng. |
| T | TalkBack + font lớn. | Nút và trạng thái nhập ảnh được đọc đúng; không lộ thumbnail ghi chú riêng khi khóa. |

**Các ca độc lập**: không lấy ảnh JPEG của ca B làm đầu vào ngầm của ca F hoặc G. Với ca G, dùng một nguồn thử hơn 10 MiB; với ca H, dùng ảnh có pixel vượt giới hạn nhưng dung lượng có thể nhỏ. Điều này giúp phân biệt **giới hạn bytes** và **giới hạn kích thước pixel**.

### 13.2. Instrumented test ViewModel: hủy và callback tới muộn

Để chứng minh logic bảo vệ target/session, có thể dùng một fake importer. Trong các test này **không cần mở Photo Picker thật**: ta kiểm tra phản ứng của ViewModel với callback giả. Chúng không được dùng để tuyên bố đã kiểm thử permission hệ thống.

```kotlin
// src/androidTest/.../AddPhotoViewModelTest.kt
package com.example.notes.photos

import android.net.Uri
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AddPhotoViewModelTest {
    private class FakeSession(
        var stamp: SessionStamp? = SessionStamp("acct-A", 1)
    ) : ActiveSession {
        override fun current(): SessionStamp? = stamp
    }

    private class FakeImporter : AddPhotoToNote {
        var calls = 0
        override suspend fun add(
            expectedSession: SessionStamp,
            noteId: String,
            sourceUri: Uri
        ): ImportedPhoto {
            calls += 1
            return ImportedPhoto(
                "image-101", expectedSession.accountId, noteId
            )
        }
    }

    @Test
    fun cancelDoesNotCreateAttachment() {
        val fake = FakeImporter()
        val model = AddPhotoViewModel(FakeSession(), fake)
        model.onTargetChanged("acct-A", "note-42")

        assertTrue(model.beginPick("acct-A", "note-42"))
        model.onPickerResult(null)

        assertEquals(AddPhotoUiState.Idle, model.state.value)
        assertEquals(0, fake.calls)
    }

    @Test
    fun resultAfterChangingNoteIsIgnored() {
        val fake = FakeImporter()
        val model = AddPhotoViewModel(FakeSession(), fake)
        model.onTargetChanged("acct-A", "note-42")
        assertTrue(model.beginPick("acct-A", "note-42"))

        model.onTargetChanged("acct-A", "note-99")
        model.onPickerResult(Uri.parse("content://test/old"))

        assertEquals(AddPhotoUiState.Idle, model.state.value)
        assertEquals(0, fake.calls)
    }

    @Test
    fun changingAccountRejectsOldResult() {
        val session = FakeSession()
        val fake = FakeImporter()
        val model = AddPhotoViewModel(session, fake)
        model.onTargetChanged("acct-A", "note-42")
        assertTrue(model.beginPick("acct-A", "note-42"))

        session.stamp = SessionStamp("acct-B", 2)
        model.onSessionChanged()
        model.onPickerResult(Uri.parse("content://test/a"))

        assertEquals(AddPhotoUiState.Idle, model.state.value)
        assertEquals(0, fake.calls)
    }

    @Test
    fun duplicatePickIsBlockedUntilCurrentPickEnds() {
        val fake = FakeImporter()
        val model = AddPhotoViewModel(FakeSession(), fake)
        model.onTargetChanged("acct-A", "note-42")

        assertTrue(model.beginPick("acct-A", "note-42"))
        assertFalse(model.beginPick("acct-A", "note-42"))
        model.onPickerResult(null)
        assertTrue(model.beginPick("acct-A", "note-42"))
    }
}
```

**Phạm vi test:** những phép thử này không gọi `importer.add()` nên không cần chờ coroutine import. Vì chúng dùng `android.net.Uri.parse()` thật, đặt trong `androidTest` hoặc môi trường Robolectric phù hợp; không chép vào một JVM test không có implementation Android rồi kết luận URI API bị lỗi. Với nhánh **nhập thành công**, cần thêm test có fake importer có thể chặn bằng `CompletableDeferred`, kiểm soát `Dispatchers.Main`/test scheduler và assert kết quả chỉ được lưu khi session còn khớp.

**Một vấn đề test cần nhận biết:** khi `onTargetChanged()` không được gọi trong quá trình lifecycle, `target` cũ có thể còn cho tới khi UI effect chạy. Bởi vậy nên test thêm luồng điều hướng thực trên Compose Navigation, và đảm bảo session coordinator báo `onSessionChanged()` ngay khi logout. Các phép thử ở trên minh họa contract ViewModel, không thay toàn bộ thử nghiệm end-to-end.

### 13.3. Test app-private file name và path traversal

Một test nhỏ có thể bảo vệ thao tác đọc file do Room lưu:

```kotlin
// src/androidTest/.../LocalPhotoStorePathTest.kt
package com.example.notes.photos

import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LocalPhotoStorePathTest {
    @Test
    fun internalPhotoNameIsWithinPrivateFolder() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val store = LocalPhotoStore(context)
        val file = store.localFile(
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.jpg"
        )
        assertEquals(
            context.filesDir.resolve("note_images").canonicalFile,
            file.canonicalFile.parentFile
        )
    }

    @Test
    fun parentTraversalIsNotAccepted() {
        val store = LocalPhotoStore(
            ApplicationProvider.getApplicationContext()
        )
        assertThrows(IllegalArgumentException::class.java) {
            store.localFile("../auth/credentials.json")
        }
    }
}
```

Với JUnit đời cũ không có `assertThrows()`, dùng assertion về exception tương đương. Test này **chỉ chứng minh rule đặt tên và canonical path**, không chứng minh đầu vào ảnh thật được decode hay Photo Picker đã cấp grant.

### 13.4. Kiểm thử thực trên emulator/điện thoại

Trình tự kiểm thử thủ công hoặc instrumented end-to-end:

1. Cài bản app test có một ghi chú thuộc `acct-A`, ghi nhận Android API level và AndroidX Activity version.
2. **Không xin quyền đọc media rộng** ở màn “Thêm ảnh”; nhấn nút để mở Photo Picker.
3. Chọn ảnh JPEG hợp lệ (hoặc ảnh mẫu phù hợp trên thiết bị), kiểm tra UI import rồi thumbnail xuất hiện.
4. Tắt/mở ứng dụng hoặc khởi động lại thiết bị; ảnh vẫn hiển thị từ **app-private file**, không phải vì picker URI còn mở được.
5. Thử lại với PNG/WebP nếu thiết bị hỗ trợ, ảnh HEIC nếu có, file lớn và ảnh lỗi bằng nguồn kiểm thử có kiểm soát.
6. Mở picker rồi hủy; ghi nhận **không có Room row/operation mới**, nội dung note cũ không đổi.
7. Trong lúc import từ cloud, thử ngắt mạng hoặc nhà cung cấp không trả stream; UI báo lỗi an toàn và không gắn file nửa chừng.
8. Đăng nhập `acct-B` hoặc chuyển sang note khác sau khi mở picker; chắc chắn callback cũ không làm lộ ảnh A trong B.
9. Sau khi upload qua WorkManager, đối chiếu bản ghi ACK của server theo image/operation ID; WorkInfo SUCCEEDED đơn lẻ là chưa đủ.
10. Bật TalkBack/chữ lớn và kiểm tra nút, thông báo tiến độ, thao tác hủy, thumbnail của ghi chú riêng.

Có thể dùng ADB để ghi thông tin môi trường:

```bash
# Chỉ dùng trên emulator/thiết bị thử nghiệm do bạn kiểm soát.
adb devices
adb shell getprop ro.build.version.sdk
adb shell pidof com.example.notes
```

Không có một lệnh ADB chung bảo đảm **mọi triển khai Photo Picker** sẽ mở đúng cùng UI/album, vì khả năng cung cấp picker/fallback có thể khác theo thiết bị. Test nên dựa trên **kết quả URI, stream, file đã lưu, Room row và UI**, không nhận dạng cứng pixel của giao diện hệ thống ở mọi Android version.

### 13.5. Đánh giá PASS, FAIL, INCONCLUSIVE

**PASS** nếu user chọn ảnh hợp lệ → app đọc được đúng URI theo grant, kiểm tra giới hạn, lưu file nội bộ và row Room đúng note/account; mở lại app vẫn xem được ảnh; cancel không tạo attachment; upload chỉ chuyển SYNCED sau ACK.

**FAIL** nếu app đọc ảnh khác chưa chọn, yêu cầu permission rộng không cần thiết chỉ để chọn một ảnh, gắn ảnh vào account sai, mất ảnh sau process death dù đã báo lưu thành công, vượt giới hạn 10 MiB mà vẫn đánh dấu Saved hoặc tạo file/row mồ côi không có chiến lược phục hồi.

**INCONCLUSIVE** nếu chỉ nhìn thấy giao diện Photo Picker nhưng chưa xác minh app đọc được bytes, hoặc test không thực sự tạo source quá lớn/nguồn lỗi như mô tả. Một unit test gọi `onPickerResult()` trực tiếp không tự chứng minh permission/platform integration.

## 14. Những sai lầm thường gặp khi dùng Photo Picker

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xin `READ_MEDIA_IMAGES` chỉ để user chọn một ảnh. | Quyền quá rộng, UX xin quyền không cần thiết. | Dùng Photo Picker với `PickVisualMedia.ImageOnly`. |
| Thêm `MANAGE_EXTERNAL_STORAGE` để “chữa” lỗi đọc picker URI. | Mở rộng quyền không phù hợp chính sách. | Dùng `ContentResolver` và xử lý grant/provider đúng. |
| Lấy `uri.path` thành `File(...)`. | Sai đường dẫn/không đọc được cloud media. | `openInputStream(uri)` trên dispatcher I/O. |
| Cho rằng URI được chọn luôn đọc được vĩnh viễn. | Mở lại app/worker thì SecurityException hoặc FileNotFound. | Copy sang app-private storage hoặc quản lý persistable grant có điều kiện. |
| Lưu duy nhất URI Picker vào Room và đánh dấu đã lưu. | Mất attachment khi grant không còn. | Chỉ đánh dấu Saved sau file nội bộ + row Room. |
| Đọc `readBytes()` không giới hạn lên main thread. | ANR hoặc OOM do ảnh lớn. | Streaming + giới hạn bytes + I/O dispatcher. |
| Chỉ kiểm tra MIME từ tên đuôi `.jpg`. | File giả/hỏng vẫn được nhập. | MIME allowlist + decode bounds/nội dung theo policy. |
| Bỏ qua EXIF orientation. | Thumbnail hiển thị sai chiều. | Dùng decoder/image loader xử lý orientation, kiểm thử ảnh xoay. |
| Copy ảnh giữ GPS EXIF rồi chia sẻ không báo. | Rò metadata vị trí riêng tư. | Quy định chính sách và strip metadata khi export nếu cần. |
| Tạo Room row trước khi copy và kiểm tra file. | UI báo Saved nhưng file không tồn tại. | Copy/validate trước, insert Room sau; có cleanup. |
| Tưởng Room transaction bao gồm filesystem. | File orphan hoặc row còn khi file mất. | Staging file + transaction Room + reconciliation/cleanup. |
| Tạo file bằng tên ảnh gốc có dữ liệu cá nhân. | Rò title/tên người dùng qua filename/log. | ID ngẫu nhiên, metadata tối thiểu, app-private folder. |
| Cho phép fileName từ deep link không kiểm tra. | Path traversal qua thư mục. | Validate ID/extension, canonical parent kiểm tra. |
| Giữ Bitmap lớn trong ViewModel/SavedStateHandle. | OOM, process death làm mất state. | File nội bộ + Room metadata; thumbnail downsample. |
| Gọi picker từ thân Composable mỗi lần recomposition. | Giao diện picker mở liên tục. | Launcher chỉ `launch()` trong onClick user. |
| Coi user hủy picker là `SecurityException`. | Hiện lỗi vô cớ và reset note. | Callback null → Idle, không sửa Room. |
| Mỗi lần user hủy tự mở lại picker. | Vòng lặp không tôn trọng người dùng. | Chỉ mở lại khi user bấm nút mới. |
| Callback cũ gắn ảnh vào ghi chú hiện tại bất kể target. | Dữ liệu note A lẫn sang note B. | Ghi nhận request/target/session generation từ trước picker. |
| A logout, B login rồi job A hiển thị ảnh trong B. | Rò dữ liệu xuyên tài khoản. | DAO scope accountId+noteId, session check trước commit/UI. |
| Không kiểm tra file cloud có thể đọc hay không. | Lưu row cho URI hỏng/không còn quyền. | Read bằng ContentResolver, handle IO và retry user-directed. |
| Bỏ qua giới hạn kích thước khi dùng multiple picker. | Import tổng dung lượng lớn, đầy storage. | Giới hạn số ảnh, bytes từng ảnh và quota toàn note. |
| Dùng FileProvider để copy từ picker. | Nhầm API: FileProvider là **cấp URI cho app khác**, không phải đọc provider nguồn. | Đọc source qua ContentResolver, lưu app-private; share là luồng riêng. |
| Upload worker mở lại source URI sau nhiều giờ. | Grant hết hạn, upload fail dù user đã chọn ảnh. | Worker đọc file nội bộ bền, không phụ thuộc source URI. |
| Worker dùng credential B cho ảnh thuộc A. | Vi phạm account/authorization, có thể rò dữ liệu. | Scope outbox/credential theo account, backend kiểm tra quyền. |
| Đánh dấu SYNCED khi WorkManager enqueue hoặc HTTP request bắt đầu. | UI nói sai về server ACK. | Chỉ cập nhật SYNCED sau xác nhận bền đúng operation. |
| Xóa ảnh vật lý ngay khi người dùng ấn Xóa trong UI. | Worker/preview đang đọc bị lỗi, server có thể chưa nhận delete. | Tombstone/outbox/delete policy, cleanup có kiểm chứng. |
| Chỉ test một ảnh JPEG rất nhỏ. | Không phát hiện lỗi HEIC, ảnh lớn, cloud, hủy và đổi session. | Ma trận đầy đủ theo loại ảnh, nguồn, kích thước và vòng đời. |

## 15. Bài thực hành: đính kèm một ảnh an toàn cho ghi chú offline

**Đề bài.** Ứng dụng Android Kotlin/Jetpack Compose đang có hai tài khoản `acct-A` và `acct-B`. Người dùng đang đăng nhập `acct-A`, mở ghi chú `note-42` có tiêu đề **“Kế hoạch cuối tuần”**. Room có dòng ghi chú tương ứng. Mục tiêu là bổ sung một ảnh từ Photo Picker rồi hiển thị thumbnail, đồng bộ ảnh khi có mạng.

**Chính sách chung của đề:**

- Chỉ cho chọn **một ảnh mỗi lượt** qua `PickVisualMedia.ImageOnly`.
- Chấp nhận JPEG/PNG/WebP, tối đa **10 MiB** và tối đa **4096 × 4096 pixel**.
- Nguồn ảnh được đọc bằng `ContentResolver.openInputStream()`, bản sao lưu vào `filesDir/note_images/` bằng ID/tên file ngẫu nhiên.
- Room chỉ có row `NoteImageEntity` sau khi tệp đã nhập thành công, trạng thái ban đầu `LOCAL`.
- WorkManager chỉ được upload từ file nội bộ; trạng thái `SYNCED` chỉ được đặt sau server ACK.
- Session được nhận diện bằng `(accountId,generation)`; callback picker/nhập ảnh không được gắn dữ liệu sang tài khoản hoặc note khác.

**Các ca A–F độc lập.** Reset dữ liệu và trạng thái đầu vào cho mỗi ca, trừ khi các bước **trong chính ca** yêu cầu nối tiếp. Không cộng dồn ảnh của ca A sang ca B hoặc C.

### 15.1. Ca A — Chọn ảnh JPEG hợp lệ và lưu vào Room

Người dùng mở Photo Picker, chọn một ảnh JPEG dung lượng **2 MiB**, kích thước **2400 × 1600 pixel**, và giữ nguyên phiên `acct-A`/ghi chú `note-42` trong suốt quá trình import.

**Câu hỏi:**

1. Compose dùng contract và request loại nào để mở đúng Photo Picker chọn một ảnh?
2. Khi callback trả một URI `content://...`, có được tự coi nó là file nội bộ hay cần bước nào tiếp theo?
3. Nêu thứ tự kiểm tra loại ảnh, byte limit, pixel bounds, tạo file .part, rename và insert Room.
4. Một row `NoteImageEntity` cần chứa các trường nào để không trộn ảnh sang tài khoản khác?
5. Sau khi Room commit, UI nên hiển thị “Đã lưu trên thiết bị” hay “Đã đồng bộ với máy chủ”? Vì sao?
6. Sau khi app bị kill rồi mở lại, thumbnail nên đọc từ đâu?

### 15.2. Ca B — Người dùng bấm Hủy trong picker

Độc lập với A: chưa có ảnh nào mới. Người dùng bấm nút “Thêm ảnh” nhưng sau đó bấm Back/Hủy trong Photo Picker.

**Câu hỏi:**

1. Kết quả `Uri?` thường nhận là gì?
2. ViewModel phải chuyển về state nào? Có được tạo `NoteImageEntity` hay upload operation không?
3. Text ghi chú đang chỉnh có nên bị reset khi hủy chọn ảnh không?
4. Có nên tự mở picker lần nữa hoặc hiện cảnh báo “Không có quyền đọc thư viện” không?

### 15.3. Ca C — Hai kiểu ảnh vượt giới hạn

Đây là **hai nhánh độc lập**:

- **C1:** ảnh JPEG 12 MiB, kích thước **2000 × 1500 pixel**.
- **C2:** ảnh PNG 4 MiB, kích thước **6000 × 4000 pixel**.

**Câu hỏi:**

1. Với C1, kiểm tra nào phải từ chối ảnh? Tại sao chỉ nhìn pixel dimensions là chưa đủ?
2. Với C2, kiểm tra nào phải từ chối ảnh? Tại sao chỉ nhìn byte size là chưa đủ?
3. Sau khi từ chối, có được giữ một file `.part` hoặc Room row `LOCAL` như thể ảnh đã nhập thành công không?
4. Nếu một ảnh do provider báo `image/jpeg` nhưng không thể giải mã, có nên vẫn tạo metadata vì MIME đã hợp lệ không?
5. Nêu một thông điệp giao diện phù hợp với trường hợp ảnh quá lớn.

### 15.4. Ca D — Người dùng đổi ghi chú hoặc tài khoản giữa chừng

Đây là **hai nhánh độc lập**:

- **D1:** picker được mở từ `(acct-A,note-42)`. Trước khi callback về, người dùng chuyển tới `(acct-A,note-99)`; sau đó picker trả URI ảnh cũ.
- **D2:** import ảnh đã bắt đầu từ `(acct-A,note-42,generation=7)`. Trong khi đọc ảnh cloud, user logout A và login B làm generation đổi thành 8. Tác vụ đọc cũ mới hoàn thành sau đó.

**Câu hỏi:**

1. Nếu ViewModel chỉ có `lastPickedUri` và dùng note hiện tại lúc callback tới, điều gì có thể sai ở D1?
2. Với D1, ảnh có được tự gắn vào `note-99` không?
3. Với D2, cần so khớp những dữ kiện nào trước Room insert và trước UI Saved?
4. Hủy coroutine có luôn đảo ngược một transaction Room đã commit không?
5. Nếu A đã có ảnh local và WorkManager còn upload của A, có được dùng access token của B không?

### 15.5. Ca E — Process chết giữa file và Room

Độc lập với A–D: file đã được copy và rename thành `filesDir/note_images/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.jpg`, nhưng Android kill process **trước khi insert Room**. Sau khi mở ứng dụng lại, file tồn tại nhưng không có row `note_images` nào tham chiếu nó.

**Câu hỏi:**

1. Đây là loại trạng thái gì? Có nên tự hiện thumbnail cho note-42 chỉ vì tìm thấy file .jpg không?
2. Một tiến trình cleanup cần đối chiếu những tập dữ liệu nào?
3. Vì sao không xóa file orphan ngay lập tức khi một import đang còn hoạt động?
4. Có thể dùng Room transaction để commit cùng lúc bytes ảnh trên filesystem không?
5. Nếu user muốn thêm ảnh lần nữa, nên dùng URI picker nguồn cũ không được lưu bền hay cho chọn lại?

### 15.6. Ca F — Upload timeout sau khi server đã lưu ảnh

Độc lập với A–E: ảnh đã có file nội bộ và Room row `LOCAL`. Worker gửi `op-image-101` lên server; backend **đã commit** attachment và trả ID server nhưng response bị mất. Worker chỉ thấy timeout.

**Câu hỏi:**

1. Có được đặt `syncState=SYNCED` ngay khi Worker bắt đầu HTTP không?
2. Có được xóa file nội bộ vì “server có thể đã nhận” không?
3. Retry cần giữ những gì để không gắn ảnh hai lần?
4. Vì sao backend cần idempotency/endpoint đối soát theo operation ID?
5. Nếu worker đã `Result.success()` nhưng một attachment khác đang `WAITING_AUTH`, UI có được nói toàn bộ ảnh đã đồng bộ không?

### 15.7. Gợi ý tự đối chiếu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| A — Picker | `PickVisualMedia()` + `PickVisualMediaRequest(ImageOnly)` qua Compose launcher, chỉ gọi `launch()` từ hành động user. |
| A — Sau chọn | URI chỉ là đầu vào có grant; dùng ContentResolver đọc trên dispatcher I/O, giới hạn và kiểm tra bytes/pixels. |
| A — Đã lưu | File nội bộ + Room row đúng acct-A/note-42, trạng thái LOCAL. |
| A — Mở app lại | Thumbnail từ file trong app-private storage, không lệ thuộc URI nguồn picker. |
| B — Hủy | `uri == null` → Idle, không thêm ảnh, không reset ghi chú hay ép xin permission. |
| C1 — 12 MiB | Vượt giới hạn byte 10 MiB dù dimensions hợp lệ, phải từ chối. |
| C2 — 6000 × 4000 | Vượt giới hạn pixel 4096 mỗi chiều dù bytes nhỏ hơn 10 MiB. |
| C — Ảnh không giải mã được | MIME không đủ, không tạo Room row; cleanup file staging. |
| D1 — Đổi note | Không gắn ảnh cũ vào note-99, callback cũ không được dùng cho target mới. |
| D2 — Đổi session | Kiểm tra account/generation/target, hủy hoặc fail closed; không hiện ảnh A trên màn B. |
| D — Transaction đã commit | Hủy coroutine không tự rollback thay đổi đã được Room commit; phải có chính sách cleanup riêng. |
| E — File orphan | Không tự gắn vào note, cần đối chiếu file trên đĩa với row/active imports rồi dọn có điều kiện. |
| E — Tính nguyên tử | Room transaction không bao gồm filesystem; phải staging, đối soát và cleanup. |
| F — Timeout sau commit | Giữ file và LOCAL/outbox khi chưa có ACK bền; retry/đối soát cùng operation ID. |
| F — Server ACK | Chỉ khi xác nhận đúng attachment mới chuyển SYNCED và cập nhật row/operation trong Room. |
| F — WorkInfo SUCCEEDED | Không chứng minh mọi ảnh đã ACK; UI đọc domain state theo từng attachment. |

### 15.8. Checklist áp dụng trước khi phát hành tính năng

1. **API chọn ảnh:** dùng `ActivityResultContracts.PickVisualMedia` cho một ảnh; có lý do rõ ràng trước khi xin bất kỳ broad media permission nào.
2. **Hủy bình thường:** callback null không tạo file, Room row hay lỗi permission.
3. **URI nguồn:** không chuyển `uri.path` sang File; đọc qua ContentResolver, xử lý provider null/IO/security.
4. **Giới hạn nhập:** MIME allowlist, giới hạn bytes trong lúc streaming, pixel bounds và định dạng thực tế được decoder hỗ trợ.
5. **Storage:** app-private folder, tên ngẫu nhiên, staging .part, rename chỉ khi hoàn tất.
6. **Room metadata:** đúng account/note/image ID, syncState/byte count/MIME/dimensions; không lưu bitmap lớn hoặc source URI transient làm nguồn bền.
7. **Phiên và điều hướng:** callback và import phải gắn target ban đầu/session generation; không mở nhầm ảnh khi user đổi note hoặc account.
8. **Lifecycle:** process death sau copy hoặc sau commit có hướng đối soát orphan/file missing; không dựa vào RAM là nguồn dữ liệu duy nhất.
9. **Hiển thị:** thumbnail downsample/EXIF orientation, TalkBack và placeholder/lỗi, không lộ ảnh của note riêng khi khóa.
10. **Quyền riêng tư:** kiểm tra EXIF GPS/metadata trước khi xuất hoặc chia sẻ; không log URI nguồn/tên tệp có thông tin cá nhân.
11. **Đồng bộ:** WorkManager chỉ dùng file nội bộ và ID nhỏ, có network constraints/backoff, đúng account và backend idempotency.
12. **Xác nhận:** trạng thái SYNCED chỉ sau ACK bền; upload thất bại không làm mất ảnh đã lưu local.
13. **Xóa:** xóa row, bytes và remote attachment theo policy có tombstone/retry; không xóa file đang được worker dùng.
14. **Kiểm thử:** hủy, JPEG/PNG/WebP, HEIC không hỗ trợ, ảnh cloud, provider failure, file lớn, process death, đổi session và server ACK.
15. **Báo cáo trung thực:** unit test callback không thay test Photo Picker thật; nếu thiếu bằng chứng file/Room/ACK, không đánh dấu PASS.

### 15.9. Tài liệu Android để tra cứu khi cập nhật dự án

- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): lựa chọn một/nhiều ảnh hoặc video, URI grants và hành vi tích hợp.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result): đăng ký contract/callback theo vòng đời Activity/Compose.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): cách đọc tài liệu từ URI và lưu quyền phù hợp.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity/DAO/transaction và quan sát Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền, constraints và backoff.

**Kết luận:** để thêm ảnh vào ghi chú bằng **Photo Picker**, ứng dụng Android không cần xin quyền duyệt toàn bộ thư viện. Người dùng chọn ảnh qua hệ thống; ứng dụng nhận URI được cấp quyền hạn chế, đọc bằng `ContentResolver`, kiểm tra loại và kích thước, rồi tạo **bản sao nội bộ bền** trước khi ghi metadata vào Room theo đúng tài khoản/ghi chú. Compose và ViewModel phải xử lý hủy, callback tới muộn và đổi phiên một cách an toàn. WorkManager chỉ đồng bộ bản ảnh nội bộ khi điều kiện phù hợp; **chỉ ACK thực tế của máy chủ mới xác nhận đồng bộ hoàn tất**. Phân tách rõ các bước chọn, nhập, lưu và đồng bộ giúp người dùng có trải nghiệm nhất quán mà không mở rộng quyền thiết bị không cần thiết hoặc làm mất ảnh đã gắn khi ứng dụng bị gián đoạn.
