# Bổ sung nhánh tương thích API mà vẫn giữ một hành vi người dùng

## Mục tiêu học tập và bối cảnh

Một ứng dụng Android có thể chạy trên nhiều phiên bản hệ điều hành nhưng các API và quy tắc hệ thống không hoàn toàn giống nhau. Từ chọn ảnh, thông báo, truy cập tệp, điều hướng Back đến bố cục edge-to-edge, nhà phát triển thường cần **nhánh tương thích**. Nếu các nhánh này bị lắp ghép tùy tiện, người dùng cũ và mới có thể gặp hai sản phẩm khác nhau: Android mới lưu được ảnh, Android cũ đòi quyền truy cập toàn bộ thư viện; Android 13 từ chối thông báo thì app lại không lưu được ghi chú; hoặc nhấn Back ở một bản lại làm mất bản nháp.

Bài thuộc chương **Tối ưu và tương thích**, chủ đề **“Bổ sung nhánh tương thích API mà vẫn giữ một hành vi người dùng”** của dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**. Ngữ cảnh xuyên suốt là ứng dụng ghi chú Android bằng **Kotlin + Jetpack Compose**, có **ViewModel + StateFlow**, **Room** lưu dữ liệu offline-first và **WorkManager** xử lý đồng bộ nền, trước khi kiểm thử trên thiết bị và phát hành Google Play.

Sau bài, người học có thể:

1. Viết **hợp đồng hành vi người dùng** trước khi chọn API cụ thể.
2. Phân biệt **minSdk, targetSdk, compileSdk, phiên bản Android đang chạy, extension SDK, AndroidX và Google Play services**.
3. Chọn **AndroidX compatibility contract** thay cho các nhánh SDK_INT thủ công khi thư viện đã có fallback.
4. Xây tính năng **đính kèm ảnh vào ghi chú**: chọn bằng Photo Picker khi có, fallback khi không, rồi sao chép vào app-private storage.
5. Xử lý **URI grants, kích thước tệp, huỷ chọn, process death, Room/outbox consistency** mà không xin quyền quá rộng.
6. Viết nhánh thật sự cần thiết cho **notification channels API 26+** và **POST_NOTIFICATIONS runtime permission API 33+**, nhưng vẫn giữ thao tác lưu/đồng bộ hoạt động.
7. Thiết kế **capability facade** để Compose/ViewModel không phụ thuộc nhiều vào Build.VERSION.
8. Chọn nhánh theo **khả năng thực tế** thay vì chỉ nhìn con số SDK khi nền tảng có backport.
9. Xây **ma trận kiểm thử** local, instrumented và thủ công cho các phiên bản Android được hỗ trợ.
10. Thực hành bằng các ca độc lập, đối chiếu đáp án và áp dụng checklist trước phát hành.

> **Giả định học tập:** Dự án tên Notes, applicationId minh họa **com.example.notes**, **minSdk 23**, Kotlin/Compose/Activity Result API với phiên bản tương thích với project. Tài khoản A đã đăng nhập, có thể tạo/sửa ghi chú và đính kèm ảnh dù không cho phép thông báo hệ thống. Code minh họa cần hoàn thiện imports/dependencies/resource/DI theo dự án; không có app hoặc API cụ thể nào được chạy và xác nhận trong bài này. Ngữ cảnh SPECIAL_NOTE do Prime truyền là rỗng; không có yêu cầu học thuật bổ sung.

## 1. Compatibility không chỉ là thêm if/else theo SDK

Hãy bắt đầu bằng **hành vi người dùng**.

Ví dụ chức năng của Notes:

> Người dùng mở một ghi chú, bấm “Thêm ảnh”, chọn đúng một ảnh, thấy ảnh được đính kèm vào bản nháp và ảnh vẫn còn khi app đóng/mở lại. Nếu họ huỷ lựa chọn, bản nháp cũ không đổi. Nếu nguồn ảnh không truy cập được, app báo lỗi và cho thử lại.

Đây là **hợp đồng hành vi**. Việc Android 13+ có Photo Picker, máy cũ dùng trình chọn tài liệu, hay một thiết bị có backport là **chi tiết thực thi**, không phải ba tính năng riêng.

Mọi nhánh hợp lệ phải giữ:

- **Kết quả:** Một attachment hợp lệ thuộc đúng ghi chú và account được lưu bền vững.
- **Huỷ:** Không có ghi file hoặc outbox operation khi người dùng nhấn Huỷ.
- **Tính đúng:** MIME/kích thước/URI được kiểm; nhấn chọn lại không tạo attachment rỗng.
- **Quyền:** Không cấp quyền đọc cả thư viện nếu chỉ cần một ảnh do người dùng chọn.
- **Vòng đời:** Không phụ thuộc một URI tạm còn quyền đọc mãi sau khi app restart.
- **Offline:** File đã sao chép có thể xem không cần mạng; WorkManager upload sau là tác vụ riêng.
- **Tài khoản:** Callback về muộn không ghi ảnh của ghi chú A sang session B.
- **Trợ năng:** TalkBack nhận biết nút, trạng thái lưu và lỗi theo cùng ý nghĩa.

### Một intent người dùng, nhiều cách thực thi

~~~mermaid
flowchart TD
    U["User bấm Thêm ảnh"] --> C["Contract: chọn một ảnh"]
    C --> P{"Trình chọn ảnh khả dụng?"}
    P -->|"Có picker"| N["Android Photo Picker"]
    P -->|"Không có"| F["AndroidX fallback: tài liệu"]
    N --> R["Uri hoặc Huỷ"]
    F --> R
    R --> V{"Có Uri hợp lệ?"}
    V -->|Huỷ| X["Giữ bản nháp"]
    V -->|Có| I["Kiểm/copy stream app-private"]
    I --> D["Room attachment + outbox"]
    D --> UI["Compose hiển thị ảnh"]
~~~

**Bất biến**: mọi nhánh thành công tạo cùng dạng attachment ở repository. Không để Android mới lưu content Uri lâu dài còn máy cũ lưu raw file path, dẫn tới hai chính sách quyền và dữ liệu khác nhau.

## 2. Các trục phiên bản thường bị nhầm

| Trục | Vai trò | Điều dễ hiểu sai |
|---|---|---|
| **minSdk** | API thấp nhất APK cho phép cài | Không nói thiết bị hiện chạy API nào |
| **targetSdk** | Chính sách/hành vi Android mà app nhắm tới | Có thể đổi cách permission/edge-to-edge hoạt động |
| **compileSdk** | API signatures dùng lúc compile | Không bảo đảm API tồn tại trên máy cũ |
| **Build.VERSION.SDK_INT** | OS đang chạy trên thiết bị | Cần guard cho API framework mới |
| **SDK extensions** | Tính năng có thể được cập nhật ngoài lần nâng OS chính | Không phải mọi thiết bị cùng API đều có tính năng |
| **AndroidX** | Compat wrappers, Activity Result contracts, backports | Có thể che chênh lệch runtime từ UI |
| **Google Play services** | Module bổ sung trên thiết bị có dịch vụ | Không giả định máy AOSP không Play cũng có |

Ví dụ build.gradle.kts minh họa:

~~~kotlin
android {
    namespace = "com.example.notes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notes"
        minSdk = 23
        targetSdk = 35
    }
}
~~~

Các số trên là **giả định ví dụ**, không phải yêu cầu Google Play hiện tại cho mọi dự án. Chọn target/compile SDK theo tiêu chuẩn phát hành và toolchain tại thời điểm xây app. Một APK compile với SDK mới vẫn có thể crash ở runtime nếu gọi method chỉ có trên Android mới **mà không có guard hoặc compat**.

### Vì sao SDK_INT không nói hết?

Thiết bị Android 32 có thể có Photo Picker qua module/extension/backport. Check **API >= 33** không nhận ra trường hợp ấy. Ngược lại, có tính năng phải kiểm **capability thật** thay vì suy theo version.

Thứ tự lựa chọn:

1. Ưu tiên **AndroidX API** nếu đã có contract và fallback cho các phiên bản hỗ trợ.
2. Kiểm **feature/capability** khi có backport, phần cứng hoặc provider bên ngoài.
3. Dùng **SDK_INT** cho những API framework thực sự chỉ tồn tại từ một version rõ.
4. Chuẩn hoá kết quả ở use case/repository, không đẩy nhiều kiểu dữ liệu ra UI.
5. Test **cả nhánh success, fallback, cancel, error và denied**.

## 3. Ba tác vụ minh hoạ và hợp đồng tương thích

| Tác vụ | Hành vi phải giữ | Khác biệt nền tảng |
|---|---|---|
| **Chọn ảnh đính kèm** | Chọn, nhập và lưu file, hủy không đổi dữ liệu | Picker/SAF fallback tùy khả dụng |
| **Theo dõi trạng thái sync** | Xem được trạng thái trong app; notification là lựa chọn | Channel API 26+, notification permission API 33+ |
| **Back từ editor** | Không mất nháp ngoài ý muốn; về đúng màn | Back/predictive-back APIs khác nhau |

Hai tác vụ đầu có code nhiều hơn. Back minh họa cách giữ hành vi điều hướng bằng API compat.

**Cùng hành vi** không có nghĩa mọi system dialog nhìn giống nhau. Photo Picker trên Android mới và trình chọn tài liệu trên Android cũ có UI khác; hợp đồng là **người dùng đạt mục tiêu bằng cách an toàn và nhất quán**.

## 4. Activity Result contract thay vì nhiều Intent tự chế

AndroidX **ActivityResultContracts.PickVisualMedia** nhận yêu cầu **chọn một ảnh hoặc video** với quyền truy cập giới hạn. Khi thiết bị có Photo Picker thích hợp, contract dùng picker; nếu không, AndroidX fallback theo khả năng của hệ thống/version thư viện, thường là **ACTION_OPEN_DOCUMENT**.

App nhận **Uri?** trên mọi nhánh, nên không cần viết nhiều callback.

| Điều kiện | Cách dùng | Kết quả app phải giữ |
|---|---|---|
| Có Photo Picker framework | PickVisualMedia | Uri được chọn hoặc null khi huỷ |
| Có picker được backport | Vẫn PickVisualMedia | Cùng callback |
| Không có picker/backport | AndroidX fallback tới trình chọn tài liệu khi hỗ trợ | Cùng callback |
| Người dùng nhấn Huỷ | Uri null | Không sửa draft |
| Provider trả Uri không đọc được | Bắt lỗi | Hiện lỗi, không lưu attachment rỗng |
| File quá lớn | Từ chối có giải thích | Không phá ghi chú hiện tại |

**Không tự viết if SDK_INT >= 33** chỉ để chọn Photo Picker nếu Activity Result contract đã che chi tiết runtime. Cơ chế fallback chính xác có thể phụ thuộc phiên bản AndroidX Activity, extension và nhà sản xuất.

### Không xin quyền đọc thư viện rộng khi chỉ chọn một ảnh

System picker và SAF cho phép người dùng cấp quyền **với URI họ chọn**. Thông thường không cần **READ_EXTERNAL_STORAGE** hoặc **READ_MEDIA_IMAGES** chỉ để làm chức năng chọn một ảnh bằng picker. App tự duyệt toàn bộ MediaStore là tính năng khác, cần đánh giá quyền và mục đích riêng.

**content:// URI không phải đường dẫn file.** Dùng ContentResolver đọc stream trong thời gian quyền cho phép; không lấy uri.path để tạo File.

## 5. Tổ chức kiến trúc: nhánh platform ở rìa, UI giữ contract

Dependencies Kotlin DSL ví dụ với aliases do dự án tạo:

~~~kotlin
dependencies {
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.work.runtime.ktx)
}
~~~

Alias không tự tồn tại; khai báo trong version catalog và chọn phiên bản AndroidX Activity hỗ trợ **PickVisualMedia** cùng fallback cần thiết.

~~~text
NotesEditorScreen (Compose)
  ├─ AndroidX picker contract: Uri?
  ├─ onSelected / onCancelled
  └─ collectAsStateWithLifecycle()

EditorViewModel
  ├─ active account/workspace/note
  ├─ ImportAttachmentUseCase
  └─ StateFlow<EditorUiState>

ImportAttachmentUseCase
  ├─ AndroidAttachmentReader(ContentResolver)
  ├─ PrivateFileStore
  └─ NoteRepository(Room + outbox)

SyncWorker
  └─ Upload app-private attachment khi có mạng
~~~

**ViewModel không cần tự biết thiết bị đang API 28, 32 hay 35**. UI sử dụng một contract; adapter dùng API compat và repository có **một dạng dữ liệu chuẩn**.

## 6. Compose có một nút chọn ảnh và một kết quả thống nhất

~~~kotlin
@Composable
fun AddNotePhotoButton(
    enabled: Boolean,
    onPhotoChosen: (Uri) -> Unit,
    onCancelled: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri == null) {
            onCancelled()
        } else {
            onPhotoChosen(uri)
        }
    }

    Button(
        enabled = enabled,
        onClick = {
            launcher.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts
                        .PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text(stringResource(R.string.add_note_photo))
    }
}
~~~

Các imports gồm ActivityResultContracts, PickVisualMediaRequest, rememberLauncherForActivityResult, Uri, Composable, Button/Text và stringResource. Tài nguyên:

~~~xml
<resources>
    <string name="add_note_photo">Thêm ảnh</string>
    <string name="photo_import_failed">Không thể thêm ảnh. Hãy thử lại.</string>
    <string name="photo_too_large">Ảnh quá lớn để đính kèm.</string>
</resources>
~~~

Callback **Uri null là huỷ chọn**, không nhất thiết là lỗi; giữ note cũ và tránh snackbar gây phiền. Không tự launch picker trong recomposition/effect mà không có user action. AndroidX launcher được nhớ đúng lifecycle; vẫn phải kiểm **session/account đang mở** lúc callback quay về.

### Kết nối với ViewModel

~~~kotlin
@Composable
fun NotesEditorRoute(
    state: EditorUiState,
    viewModel: NotesEditorViewModel
) {
    AddNotePhotoButton(
        enabled = state.canAddPhoto,
        onPhotoChosen = viewModel::onPhotoChosen,
        onCancelled = viewModel::onPickerCancelled
    )
}
~~~

**EditorUiState/NotesEditorViewModel ở đây là contract ứng dụng**, cần định nghĩa theo kiến trúc thật. Không lưu Uri vào một singleton toàn cục và dùng nó sau login/logout mà không kiểm owner.

## 7. Quyền Uri chỉ là đầu vào, không phải attachment bền vững

Uri do Photo Picker hoặc SAF trả về đi kèm quyền đọc theo **grant**, nhưng vòng đời và khả năng persist quyền khác nhau giữa nguồn/contract/flags. Một số đường SAF hỗ trợ **takePersistableUriPermission**, nhưng **không được giả định mọi picker Uri đều persistable**.

Để đảm bảo “đính kèm vẫn tồn tại khi app mở lại”, Notes có thể:

1. Dùng ContentResolver đọc stream ngay khi quyền hợp lệ.
2. Kiểm file không quá lớn, là ảnh có định dạng hỗ trợ và nội dung an toàn.
3. Sao chép vào **Context.filesDir** của app, tên ngẫu nhiên không nhận từ provider.
4. Chỉ khi file đã đủ và metadata hợp lệ mới lưu attachment record trong Room.
5. WorkManager dùng file của app để upload, không dựa vào URI nguồn.
6. Dọn file mồ côi do crash/rollback hoặc xóa ghi chú theo chính sách.

**Đánh đổi:** sao chép tốn IO/dung lượng; cần quota, kiểm định dạng, xử lý ảnh lớn và dọn dẹp. Với bài toán chỉ xem ảnh tạm không cần offline lâu dài, lưu Uri có thể là lựa chọn khác nhưng phải thiết kế **permission lifecycle** rõ, không dùng như mặc định chung.

## 8. Import file bằng ContentResolver với giới hạn và cleanup

Mọi nhánh picker trả về Uri, nên chỉ cần **một** bộ xử lý file. Ví dụ dưới có các chính sách rõ: giới hạn **10 MiB**, chỉ nhận MIME image khi provider công bố đúng, kiểm **kích thước decode** cho một số định dạng bitmap mà Android hỗ trợ, dùng tên file ngẫu nhiên và xóa file khi lỗi.

~~~kotlin
sealed interface PhotoImportResult {
    data class Imported(
        val relativeName: String,
        val bytes: Long
    ) : PhotoImportResult

    data object TooLarge : PhotoImportResult
    data object Unsupported : PhotoImportResult
    data object Unreadable : PhotoImportResult
}

private class AttachmentTooLarge : IOException()

class PrivatePhotoImporter(
    private val context: Context,
    private val maxBytes: Long = 10L * 1024L * 1024L
) {
    suspend fun import(uri: Uri): PhotoImportResult =
        withContext(Dispatchers.IO) {
            val directory = File(
                context.filesDir,
                "note-attachments"
            )

            if (!directory.isDirectory &&
                !directory.mkdirs()
            ) {
                return@withContext PhotoImportResult.Unreadable
            }

            val destination = File(
                directory,
                UUID.randomUUID().toString() + ".bin"
            )

            var succeeded = false

            try {
                val mime = context.contentResolver.getType(uri)
                if (mime != null &&
                    !mime.startsWith("image/")
                ) {
                    return@withContext PhotoImportResult.Unsupported
                }

                val source = context.contentResolver
                    .openInputStream(uri)
                    ?: return@withContext PhotoImportResult.Unreadable

                val count = source.use { input ->
                    FileOutputStream(destination).use { output ->
                        val buffer = ByteArray(8192)
                        var total = 0L

                        while (true) {
                            currentCoroutineContext().ensureActive()
                            val read = input.read(buffer)

                            if (read < 0) break
                            if (read == 0) continue

                            total += read
                            if (total > maxBytes) {
                                throw AttachmentTooLarge()
                            }

                            output.write(buffer, 0, read)
                        }

                        output.fd.sync()
                        total
                    }
                }

                val options = BitmapFactory.Options().apply {
                    inJustDecodeBounds = true
                }
                BitmapFactory.decodeFile(
                    destination.absolutePath,
                    options
                )

                val pixels = options.outWidth.toLong() *
                    options.outHeight.toLong()

                if (options.outWidth <= 0 ||
                    options.outHeight <= 0 ||
                    pixels > 30_000_000L
                ) {
                    return@withContext PhotoImportResult.Unsupported
                }

                succeeded = true
                PhotoImportResult.Imported(
                    relativeName = destination.name,
                    bytes = count
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (limit: AttachmentTooLarge) {
                PhotoImportResult.TooLarge
            } catch (failure: IOException) {
                PhotoImportResult.Unreadable
            } catch (failure: SecurityException) {
                PhotoImportResult.Unreadable
            } finally {
                if (!succeeded) {
                    destination.delete()
                }
            }
        }
}
~~~

**Imports chính:** ContentResolver/Context/Uri, BitmapFactory, File/FileOutputStream/IOException, UUID, Dispatchers, withContext, currentCoroutineContext, ensureActive, CancellationException.

Mục tiêu của ví dụ là **một adapter chung**: cả Photo Picker mới lẫn fallback tài liệu đều được đọc bằng **ContentResolver**, không cần ép URI trở thành filesystem path.

### Những giới hạn cần biết trước khi dùng production

- Kiểm **MIME provider khai báo** chỉ là một lớp; provider có thể khai sai hoặc không trả MIME. Đoạn mã cũng kiểm bitmap bounds để từ chối dữ liệu không decode được bằng decoder hiện tại, nhưng **không chứng minh tệp hoàn toàn an toàn**, và định dạng hỗ trợ thay đổi theo API level.
- Ví dụ chỉ nhận ảnh mà **BitmapFactory** có thể đọc bounds. Nếu sản phẩm yêu cầu HEIF/AVIF/định dạng mới, phải định nghĩa compat decoder/fallback riêng và test trên máy cũ.
- Giới hạn **10 MiB và 30 triệu pixel là policy giả định của bài**, không phải tiêu chuẩn Android. Với file nguồn nén rất nhỏ nhưng độ phân giải cực lớn, pixel bound giúp tránh một số nguy cơ quá tải.
- Chạy trong **Dispatchers.IO**, không copy trên main thread. Với nhiều ảnh hoặc long-running import, cần cơ chế progress, cancellation và quota tổng; không giả định một Coroutine có thể giữ Activity sống vô hạn.
- **CancellationException phải được ném lại** để structured concurrency hoạt động; finally vẫn dọn file.
- **FileOutputStream.fd.sync()** giúp flush file xuống filesystem nhưng không tạo transaction chung giữa file system và Room; crash consistency cần thiết kế ở mục 10.
- File mang đuôi **.bin** nhằm không tin tên/MIME provider; khi hiển thị/export cần gắn MIME đã được kiểm và decode qua thư viện phù hợp. Có thể chọn đuôi theo định dạng thực sau validation, không theo chuỗi tên file ngoài.
- Mẫu chưa thực hiện **threat modeling toàn diện cho ảnh độc hại**; bản production có thể thêm decode/resize an toàn, bảo vệ metadata EXIF, scanning/quota và chính sách lưu trữ.

### Bảo mật: không dùng tên file từ bên ngoài

Một URI có thể trả displayName chứa dấu gạch chéo, ký tự kỳ lạ hoặc trùng tên. **Không** dùng tên ấy làm đường dẫn lưu trong app:

~~~kotlin
// Anti-pattern: provider kiểm soát displayName.
// Không lấy trực tiếp tên bên ngoài cho File trong sandbox.
val path = File(context.filesDir, untrustedDisplayName)
~~~

Nếu cần hiển thị tên gốc, chỉ lưu như **metadata được kiểm độ dài và escape đúng UI**; storage filename vẫn là một ID nội bộ, không cho phép path traversal.

## 9. Phân biệt hủy, lỗi quyền và lỗi định dạng

Giao diện không nên biến mọi lỗi thành một trạng thái “Không chọn ảnh” khiến người dùng không biết chuyện gì xảy ra.

| Điều kiện | Kết quả domain/UI | Side effect phải không xảy ra |
|---|---|---|
| Người dùng nhấn Huỷ | **Cancelled**, có thể không cần snackbar | Không thêm attachment, không tạo outbox |
| URI null không do lựa chọn | Vẫn xử lý như huỷ theo contract | Không ghi null path vào DB |
| Provider mất quyền đọc | **Unreadable** và hướng dẫn chọn lại | Không thêm attachment |
| IOException khi copy | **Unreadable** và có thể Retry | Không giữ file partial |
| File vượt maxBytes | **TooLarge** với giới hạn rõ | Không tự upload file cắt cụt |
| MIME/decoder không hỗ trợ | **Unsupported** | Không lưu dữ liệu rác |
| Session đổi từ A sang B | **StaleRequestIgnored** | Không ghi vào note/account B |
| Thành công | **Imported** | Đúng một attachment record và operation hợp lệ |

Không tự động xin toàn bộ **READ_MEDIA_IMAGES** để “sửa” một URI bị revoke. User có thể chọn lại ảnh; nếu app muốn URI dài hạn thì dùng contract có persistable grant và kiểm flags đúng, hoặc theo hướng bài này copy vào app-private storage.

**Không tự upload URI picker bằng WorkManager nhiều giờ sau** khi quyền chỉ có thời hạn ngắn. Worker nên đọc bản copy đã thành công, đồng thời kiểm trạng thái note/account/outbox.

## 10. File system và Room không tạo được một transaction chung

Sau khi đọc file, ứng dụng lưu metadata vào Room và tạo outbox operation để WorkManager upload. Một trang ghi chú có thể hiển thị attachment local ngay cả khi offline.

Ví dụ model:

~~~kotlin
@Entity(
    tableName = "attachments",
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class AttachmentEntity(
    @PrimaryKey val attachmentId: String,
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val relativeName: String,
    val byteCount: Long,
    val uploadState: String
)

@Entity(tableName = "outbox")
data class OutboxOperation(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val attachmentId: String,
    val operationType: String
)

@Dao
interface AttachmentDao {
    @Insert
    suspend fun insertAttachment(item: AttachmentEntity)
}

@Dao
interface OutboxDao {
    @Insert
    suspend fun insertOperation(op: OutboxOperation)
}
~~~

Dùng **RoomDatabase.withTransaction** cho hai bảng:

~~~kotlin
suspend fun registerImportedPhoto(
    database: NotesDatabase,
    attachmentDao: AttachmentDao,
    outboxDao: OutboxDao,
    item: AttachmentEntity,
    operation: OutboxOperation
) {
    database.withTransaction {
        attachmentDao.insertAttachment(item)
        outboxDao.insertOperation(operation)
    }
}
~~~

**Ví dụ nói về cấu trúc transaction**, không cho phép tự truyền item.accountId B và operation.accountId A khác nhau. Trước khi giao dịch, cần kiểm tất cả owner keys bằng session/note hiện hành hoặc DB constraints; cũng nên kiểm các trường item và operation cùng account/workspace/note/attachmentId. Production có thể dùng một repository method bảo đảm invariants, thay vì để UI tự tạo các entity tuỳ ý.

### Vẫn có khoảng crash giữa file và database

~~~mermaid
flowchart TD
    S["Copy URI thành file app-private"] --> V["Verify file"]
    V --> DB["Room transaction: attachment + outbox"]
    DB --> UI["UI Ready, offline usable"]
    S -. "Crash trước Room" .-> O["File mồ côi"]
    DB -. "Room rollback" .-> O
    O --> C["Dọn file không được tham chiếu"]
~~~

**Room transaction không bao gồm việc ghi file**. Nếu app crash **sau copy và trước transaction**, file mồ côi vẫn có thể còn. Nếu Room rollback, code phải dọn file hoặc đánh dấu để cleanup. Khi process bị kill, cleanup ngay không chạy, nên cần **reconciliation** sau khi mở app hoặc một job bảo trì có điều kiện:

- File chưa có DB record và đã quá thời gian grace period → ứng viên xóa.
- DB record trỏ file không tồn tại → đánh dấu lỗi và cho user chọn lại/khôi phục nếu có nguồn.
- Chỉ xóa trong thư mục riêng và **không xóa file đang import** theo state staging.
- Kiểm concurrency giữa import và orphan cleanup để tránh xóa ảnh hợp lệ.
- Không xóa file chỉ vì user logout nếu chính sách sản phẩm còn dữ liệu local của A; sử dụng scope/clear-account policy riêng.

### Duplicate callback và idempotency

Dù launcher thường trả một lần, người dùng có thể bấm lại hoặc quá trình import bị retry. Nên gắn một **request ID/attachment ID** ổn định, dùng unique constraints và chỉ tạo **một outbox operation** cho một attachment. Nếu trùng, không tự thêm bản thứ hai và không xóa một file đang được tham chiếu.

## 11. Callback picker về muộn sau khi đổi tài khoản

Một lỗi nghiêm trọng về dữ liệu xuất hiện khi user-A mở Photo Picker cho note-42, rồi trong lúc picker đang mở đổi sang user-B. Callback trả Uri, ViewModel đọc **currentNoteId/currentAccount B** và gán ảnh của A sang B.

Hợp đồng phải lưu **context của yêu cầu** trước khi mở picker, và kiểm lại trước khi ghi.

~~~kotlin
data class PendingPhotoRequest(
    val requestId: String,
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val sessionGeneration: Long
)

sealed interface ImportDecision {
    data class Continue(
        val request: PendingPhotoRequest
    ) : ImportDecision

    data object DiscardStaleRequest : ImportDecision
}

fun verifyPickerResultOwnership(
    pending: PendingPhotoRequest?,
    activeAccountId: String,
    activeWorkspaceId: String,
    activeNoteId: String,
    activeGeneration: Long
): ImportDecision {
    if (pending == null ||
        pending.accountId != activeAccountId ||
        pending.workspaceId != activeWorkspaceId ||
        pending.noteId != activeNoteId ||
        pending.sessionGeneration != activeGeneration
    ) {
        return ImportDecision.DiscardStaleRequest
    }

    return ImportDecision.Continue(pending)
}
~~~

**sessionGeneration** là token phiên tăng khi đăng nhập/đăng xuất/chuyển user theo thiết kế ứng dụng, không phải API Android có sẵn. Production phải bảo vệ token khỏi race và **kiểm lại tại điểm commit trong Room**, vì session có thể thay ngay **sau khi import**. Nếu app cho phép user chuyển sang note khác trong cùng account, có thể chấp nhận hoàn tất import vào note gốc trong background, nhưng phải nêu hợp đồng rõ; ví dụ ở đây **loại request khi khác note** để tránh bất ngờ.

### Process death khi picker đang mở

Activity Result API hỗ trợ lưu/khôi phục một phần pending Activity result theo lifecycle nếu launcher được đăng ký đúng. **Nó không tự khôi phục owner/session token riêng của app**. Với một flow cần sống qua process death:

1. Lưu pending request IDs/owner trong **SavedStateHandle** hoặc bền hơn theo mức yêu cầu.
2. Khi callback tới, khôi phục/kiểm owner, URI, note và session generation.
3. Nếu mất dữ liệu owner hoặc URI không còn quyền, **không đoán B là chủ sở hữu**; báo lựa chọn đã mất hoặc cho chọn lại.
4. Chỉ import/commit khi tất cả invariant còn đúng.

Một UI test chỉ dùng fake callback để kiểm hàm verifyPickerResultOwnership là hữu ích nhưng **không chứng minh Android grant/Activity result thực trên các API**. Phần đó cần device integration tests.

## 12. Khi nào nên giữ Uri thay vì copy?

Một ứng dụng rất lớn có thể cần tránh copy mọi asset; nếu sử dụng **ACTION_OPEN_DOCUMENT** và nhận grant persistable phù hợp, có thể lưu Uri + persist permission. Nhưng phải xử lý:

- Provider có thể xóa/di chuyển nội dung.
- Người dùng có thể thu hồi quyền hoặc reset ứng dụng.
- Grant có thể khác theo intent flags/system picker.
- Không phải mọi Uri trả bởi **PickVisualMedia** đều hỗ trợ takePersistableUriPermission.
- WorkManager vẫn cần xử lý IOException/SecurityException về sau.
- Offline UX phụ thuộc provider/cached data: không được tự khẳng định ảnh luôn truy cập được.

Đối với bài này, hợp đồng “đính kèm **bền vững và offline**” chọn **bản sao riêng app** là thiết kế minh họa dễ kiểm hơn. **Không gọi takePersistableUriPermission vô điều kiện** rồi nuốt SecurityException như thể đã lưu quyền thành công.

## 13. Nhánh tương thích thật: API 26 NotificationChannel

Tính năng thứ hai: sau khi WorkManager sync ghi chú, user có thể chọn nhận **thông báo hệ thống**. Dù thông báo bị chặn, app vẫn phải hiển thị **trạng thái sync đúng trong UI Compose/Room**; hệ thống notification là một kênh tùy chọn, không phải điều kiện để lưu note.

Từ **Android 8.0 / API 26**, ứng dụng cần **NotificationChannel** để notification hiển thị phù hợp. Trên API 23–25, channel không tồn tại trong framework. Đây là trường hợp **Build.VERSION.SDK_INT guard** có lý do rõ.

~~~kotlin
private const val SYNC_CHANNEL_ID = "notes_sync"

fun ensureSyncNotificationChannel(
    context: Context
) {
    if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.O
    ) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )

        val channel = NotificationChannel(
            SYNC_CHANNEL_ID,
            context.getString(
                R.string.sync_channel_name
            ),
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description = context.getString(
                R.string.sync_channel_description
            )
        }

        manager.createNotificationChannel(channel)
    }
}
~~~

**Lưu ý:** Tạo channel cùng ID nhiều lần nhìn chung là idempotent với những thuộc tính hệ thống cho phép, nhưng **ứng dụng không thể tùy ý ghi đè importance do user đã chọn**. Đừng xóa và tạo lại channel để ép user bật thông báo. Đừng coi “đã tạo channel” là bằng chứng notification sẽ hiển thị; app/channel có thể bị chặn riêng.

Resource strings nên theo locale của người dùng. Channel name và description cần được quản lý phù hợp khi app đổi ngôn ngữ; kiểm behavior theo API và phiên bản, không dùng lý do “ở máy dev chạy” để bỏ test.

## 14. Nhánh quyền runtime thật: API 33 POST_NOTIFICATIONS

Từ **Android 13 / API 33**, các notification không nằm trong ngoại lệ áp dụng cần **POST_NOTIFICATIONS** runtime permission. Khả năng hiển thị thông báo còn phụ thuộc targetSdk, quyết định của user, notification settings và channel. Trên máy API 23–32, **không có prompt runtime POST_NOTIFICATIONS** giống Android 13+, nhưng người dùng vẫn có thể tắt notification tại Settings.

Manifest có thể khai báo:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />
</manifest>
~~~

App **targetSdk 33+** nên chủ động hỏi quyền **khi người dùng chọn bật thông báo**, không spam prompt ở mỗi lần mở app. Khi targetSdk thấp hơn, thời điểm prompt có thể do hệ thống kiểm soát theo rule khác; vì vậy test phải bao gồm **targetSdk** chứ không chỉ API thiết bị.

Một Compose API nhỏ cho việc opt-in:

~~~kotlin
@Composable
fun RequestSyncNotificationsButton(
    onPermissionGranted: () -> Unit,
    onPermissionDenied: () -> Unit
) {
    val context = LocalContext.current

    val request = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            onPermissionGranted()
        } else {
            onPermissionDenied()
        }
    }

    Button(
        onClick = {
            val needsPrompt =
                Build.VERSION.SDK_INT >=
                    Build.VERSION_CODES.TIRAMISU

            if (!needsPrompt) {
                onPermissionGranted()
            } else {
                val granted =
                    ContextCompat.checkSelfPermission(
                        context,
                        Manifest.permission.POST_NOTIFICATIONS
                    ) == PackageManager.PERMISSION_GRANTED

                if (granted) {
                    onPermissionGranted()
                } else {
                    request.launch(
                        Manifest.permission.POST_NOTIFICATIONS
                    )
                }
            }
        }
    ) {
        Text(stringResource(R.string.enable_sync_alerts))
    }
}
~~~

**Không hiểu nhầm callback onPermissionGranted trên API cũ là chắc chắn có thể đăng notification.** Nó chỉ nghĩa là **không cần prompt runtime mới**; trước khi gửi notification vẫn phải kiểm **notifications enabled** và channel state. Nhánh API 33 cũng có thể vẫn bị tắt app/channel dù permission được cấp.

**Tôn trọng từ chối:**

- Khi user deny, không lặp prompt trong vòng recomposition hoặc mỗi lần WorkManager chạy.
- Lưu lựa chọn opt-in (DataStore/Room theo thiết kế), phân biệt **user preference** và **OS granted state**.
- Nếu user muốn bật lại sau nhiều lần từ chối, cung cấp hướng dẫn tới App notification settings phù hợp thay vì ép prompt.
- **Không chặn Save, offline Room transaction hoặc đồng bộ chỉ vì quyền notification bị từ chối.**
- Hiển thị trạng thái sync trong app với text/semantics; không tự gọi quyền notification là “bắt buộc” nếu sản phẩm chỉ dùng nó để báo hoàn tất.

### Hai điểm khác nhau phải kiểm riêng

| Câu hỏi | Tín hiệu |
|---|---|
| User muốn nhận notification? | Preference của Notes, không phải Android permission |
| OS có cho gửi notification? | Runtime grant (API 33+), app settings, channel settings |

Cả hai cần đúng mới gửi thông báo tùy chọn. **Phiên bản API là một input, không phải quyết định cuối cùng về nhu cầu user.**

## 15. NotificationAdapter: tập trung nhánh platform vào một nơi

Trước khi đăng notification, kiểm **cùng một tập điều kiện** dù máy API 23, 26 hay 33. Một wrapper không được tự hứa “thông báo chắc chắn hiển thị” chỉ vì đã gọi notify.

~~~kotlin
sealed interface NotifyAttempt {
    data object Submitted : NotifyAttempt
    data object NotAllowed : NotifyAttempt
}

class SyncStatusNotifier(
    private val context: Context
) {
    fun tryShowSynced(
        userOptedIn: Boolean
    ): NotifyAttempt {
        if (!userOptedIn) {
            return NotifyAttempt.NotAllowed
        }

        ensureSyncNotificationChannel(context)

        if (!canPostSyncNotification(context)) {
            return NotifyAttempt.NotAllowed
        }

        val notification = NotificationCompat.Builder(
            context,
            SYNC_CHANNEL_ID
        )
            .setSmallIcon(R.drawable.ic_stat_note)
            .setContentTitle(
                context.getString(
                    R.string.sync_complete_title
                )
            )
            .setContentText(
                context.getString(
                    R.string.sync_complete_message
                )
            )
            .setAutoCancel(true)
            .build()

        return try {
            NotificationManagerCompat
                .from(context)
                .notify(1001, notification)

            NotifyAttempt.Submitted
        } catch (denied: SecurityException) {
            NotifyAttempt.NotAllowed
        }
    }
}

fun canPostSyncNotification(
    context: Context
): Boolean {
    val compat =
        NotificationManagerCompat.from(context)

    if (!compat.areNotificationsEnabled()) {
        return false
    }

    if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.TIRAMISU
    ) {
        val granted =
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED

        if (!granted) return false
    }

    if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.O
    ) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )

        val channel =
            manager.getNotificationChannel(
                SYNC_CHANNEL_ID
            )

        if (channel == null ||
            channel.importance ==
                NotificationManager.IMPORTANCE_NONE
        ) {
            return false
        }
    }

    return true
}
~~~

Các resources **sync_complete_title, sync_complete_message, ic_stat_note** cần tồn tại thật. Icon nên là drawable hợp lệ cho status notification. NotificationCompat.Builder dùng cùng **channel ID**; trên API trước 26, khái niệm channel không có hiệu lực framework.

**Submitted chỉ nghĩa là đã gửi yêu cầu tới NotificationManager mà không bị SecurityException**, không bảo đảm user thấy/nhận âm thanh. User có thể bật Do Not Disturb, chặn channel hoặc OEM hạn chế. **NotAllowed không có nghĩa upload thất bại.**

### Đồng bộ vẫn hoàn tất khi không cho phép notification

~~~kotlin
suspend fun onSyncAcknowledged(
    accountId: String,
    operationId: String,
    repository: SyncRepository,
    notifier: SyncStatusNotifier,
    userOptedIn: Boolean
) {
    repository.markOperationAcknowledged(
        accountId,
        operationId
    )

    // Tác dụng phụ: có quyền thì gửi.
    // Không retry upload vì notification bị chặn.
    notifier.tryShowSynced(
        userOptedIn = userOptedIn
    )
}
~~~

**Ví dụ ngắn này giả định server đã ACK** và tham số userOptedIn là lựa chọn hiện hành được đọc đúng scope tài khoản (ví dụ từ DataStore/repository), không phải giá trị cũ giữ mãi từ lúc Worker bắt đầu. Production phải kiểm idempotency, account owner, số operation còn pending và Room transaction. Không thông báo “đã đồng bộ mọi ghi chú” nếu mới ACK một operation. WorkManager retry có thể khiến callback được phát lại; chỉ gọi notification khi chuyển sang trạng thái hoàn tất theo contract, dùng ID thông báo ổn định để tránh spam.

Khi denied, app vẫn hiển thị “Chờ đồng bộ / Đã đồng bộ” qua Room + StateFlow, có hướng dẫn Settings khi người dùng muốn bật lại. Đây là **hành vi dùng app nhất quán**, không phải cách vượt quyền user để ép hệ thống hiện notification.

## 16. Tách policy API level để test trên JVM

**Build.VERSION.SDK_INT** là giá trị runtime; unit test thuần không cần giả hệ điều hành nếu chỉ cần kiểm **nhánh nào yêu cầu channel/permission**.

~~~kotlin
data class NotificationApiRules(
    val requiresChannel: Boolean,
    val requiresRuntimePermission: Boolean
)

fun rulesForApi(apiLevel: Int): NotificationApiRules =
    NotificationApiRules(
        requiresChannel = apiLevel >= 26,
        requiresRuntimePermission = apiLevel >= 33
    )
~~~

Local JUnit:

~~~kotlin
class NotificationApiRulesTest {

    @Test
    fun api23UsesNeitherNewRequirement() {
        assertEquals(
            NotificationApiRules(false, false),
            rulesForApi(23)
        )
    }

    @Test
    fun api26RequiresOnlyChannel() {
        assertEquals(
            NotificationApiRules(true, false),
            rulesForApi(26)
        )
    }

    @Test
    fun api32DoesNotNeedRuntimePostPermission() {
        assertEquals(
            NotificationApiRules(true, false),
            rulesForApi(32)
        )
    }

    @Test
    fun api33RequiresBoth() {
        assertEquals(
            NotificationApiRules(true, true),
            rulesForApi(33)
        )
    }
}
~~~

**Test policy không chứng minh platform thực hoạt động**. Cần instrumented/device tests để kiểm tạo channel, runtime prompt, areNotificationsEnabled, targetSdk behavior và tình huống app/channel bị user block.

### Khi nào tạo interface/facade?

Nên có một adapter khi nhiều feature gọi cùng platform policy, ViewModel lặp SDK_INT checks hoặc có nhiều nhánh cùng một domain result cần test. Không nhất thiết tạo 10 lớp cho một guard đã rõ. **Tối ưu độ ổn định và rõ nghĩa, không tối đa hoá abstraction.**

## 17. Back navigation: giữ hành vi qua AndroidX

Khi sửa note, Back cần nhất quán:

- Có thay đổi chưa lưu → hỏi “Bỏ thay đổi?”.
- Chọn Hủy → ở lại editor, giữ bản nháp.
- Xác nhận Bỏ → về danh sách theo đúng back stack.
- Không có thay đổi → Back mặc định về danh sách.

Với Compose, dùng **BackHandler** từ AndroidX thay vì đăng ký thủ công nhiều dispatcher theo từng API:

~~~kotlin
@Composable
fun EditorUnsavedBackHandler(
    hasUnsavedChanges: Boolean,
    onDiscardConfirmed: () -> Unit
) {
    var showDialog by rememberSaveable {
        mutableStateOf(false)
    }

    BackHandler(enabled = hasUnsavedChanges) {
        showDialog = true
    }

    if (showDialog) {
        AlertDialog(
            onDismissRequest = {
                showDialog = false
            },
            title = {
                Text(stringResource(
                    R.string.discard_changes_title
                ))
            },
            text = {
                Text(stringResource(
                    R.string.discard_changes_message
                ))
            },
            confirmButton = {
                TextButton(onClick = {
                    showDialog = false
                    onDiscardConfirmed()
                }) {
                    Text(stringResource(
                        R.string.action_discard
                    ))
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    showDialog = false
                }) {
                    Text(stringResource(
                        R.string.action_cancel
                    ))
                }
            }
        )
    }
}
~~~

**BackHandler chỉ bật khi có thay đổi**. Khi không bật, NavHost/Activity xử lý Back thông thường. Nút Back trên toolbar nên dùng cùng policy, không gọi navigateUp trực tiếp để lách xác nhận bỏ nháp. Với predictive back trên các Android mới, ưu tiên thư viện Activity/Navigation đã cập nhật để giữ lifecycle, animation và precedence; kiểm gesture Back trên các OS mục tiêu.

**Một sự khác biệt có thể chấp nhận:** animation predictive back ở Android mới khác máy cũ. **Một sự khác biệt không chấp nhận:** trên một API, Back làm mất nháp không hỏi, API khác lại hỏi.

## 18. Edge-to-edge và window insets: không che mất thao tác

Cách hệ thống xử lý status/navigation bars, gesture insets và edge-to-edge khác nhau theo OS/targetSdk. Khi target Android 15/API 35, nhiều ứng dụng bị áp dụng cơ chế edge-to-edge mặc định; cần kiểm layout, không chỉ đảm bảo build thành công.

Dùng AndroidX Activity:

~~~kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent { NotesApp() }
    }
}
~~~

Một Compose Scaffold có xử lý safe drawing insets:

~~~kotlin
@Composable
fun NotesApp() {
    Scaffold(
        contentWindowInsets =
            WindowInsets.safeDrawing
    ) { paddingValues ->
        NotesHome(
            modifier = Modifier
                .padding(paddingValues)
                .consumeWindowInsets(paddingValues)
        )
    }
}
~~~

**NotesHome** là component minh họa có tham số Modifier; tích hợp thực cần xem toàn bộ cây Scaffold/edge-to-edge để không áp cùng inset hai lần. Với bàn phím, kiểm **imePadding/resize**, split screen và gesture navigation. AndroidX giảm việc gọi API chuyên biệt theo OS, nhưng không tự sửa lỗi nút Save bị thanh điều hướng che.

Các bất biến:

- Save luôn nhìn thấy hoặc có thể cuộn tới.
- Heading không bị status bar che.
- Dialog không nằm dưới vùng gesture.
- TalkBack/keyboard focus tới được control.
- Không nhân đôi padding khi Scaffold cha và Composable con cùng xử lý.
- Thay targetSdk không biến một thao tác thành không khả dụng.

## 19. Core library desugaring: một quy tắc ngày giờ trên Android cũ

Notes dùng **java.time** để hiển thị thời gian chỉnh sửa hoặc tính lịch nhắc nhở. Một số API Java mới chưa có đầy đủ trên Android cũ; **core library desugaring** giúp cung cấp nhiều API thư viện cần thiết mà không viết hai bộ business logic.

Gradle Kotlin DSL mẫu:

~~~kotlin
android {
    compileOptions {
        sourceCompatibility =
            JavaVersion.VERSION_1_8
        targetCompatibility =
            JavaVersion.VERSION_1_8
        isCoreLibraryDesugaringEnabled = true
    }
}

dependencies {
    coreLibraryDesugaring(
        libs.android.desugar.jdk.libs
    )
}
~~~

Alias **libs.android.desugar.jdk.libs** phải khai báo đúng version công cụ. Desugaring không đồng nghĩa mọi JDK API đều có trên mọi thiết bị; kiểm API được hỗ trợ thực và khác biệt timezone/locale.

Người dùng chọn nhắc nhở ngày **2026-12-31**. Dù máy API 23 hay 35, phải dùng một mô hình thời gian, timezone và locale đã định nghĩa, không parse ngược chuỗi ngày hiển thị. Dùng một formatter có thể test; **không lưu thời điểm UTC như một string UI locale**.

## 20. Khi nào capability check tốt hơn version check?

API level không bảo đảm camera/NFC/BLE/biometric tồn tại, một Intent có app xử lý, permission được cấp, Play services có sẵn hoặc extension/backport được cài.

~~~kotlin
fun deviceHasCamera(
    context: Context
): Boolean =
    context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )
~~~

**Có camera không có nghĩa app có quyền Camera** hay sẽ chụp thành công. Tương tự có Photo Picker không có nghĩa URI provider chắc chắn đọc được. Khi kiểm Intent handler, xem xét **package visibility** trên các Android mới, không coi resolveActivity=null là bằng chứng duy nhất mọi app đều không hỗ trợ.

Quy trình:

~~~mermaid
flowchart TD
    R["Yêu cầu của người dùng"] --> C{"AndroidX compat đủ contract?"}
    C -->|Có| A["Dùng compat, xử lý Uri/result chung"]
    C -->|Không| F{"Capability thực có?"}
    F -->|Có| N["Gọi API mới có guard"]
    F -->|Không| O["Fallback hợp lệ hoặc giải thích hạn chế"]
    A --> K["Domain result thống nhất"]
    N --> K
    O --> K
    K --> UI["StateFlow UI có nghĩa"]
~~~

**Fallback không được giả mạo khả năng thiếu**: nếu máy không có sinh trắc học, không tự coi người dùng xác thực thành công chỉ để giữ giao diện; dùng cách xác thực khác theo hợp đồng bảo mật. Nếu không có đường tương đương hợp lệ, giải thích giới hạn trung thực.

## 21. Chuyển sự khác biệt của platform thành một UI state machine

Một cách giữ hành vi nhất quán là **định nghĩa kết quả chung của domain trước**, rồi adapter Android map mọi nhánh về các sự kiện đó. ViewModel/Compose chỉ render trạng thái, không cố suy đoán người dùng đang dùng loại picker nào.

~~~kotlin
sealed interface PhotoUiState {
    data object Idle : PhotoUiState
    data object Choosing : PhotoUiState
    data object Importing : PhotoUiState

    data class Attached(
        val attachmentId: String
    ) : PhotoUiState

    data class Error(
        val kind: PhotoErrorKind
    ) : PhotoUiState
}

enum class PhotoErrorKind {
    TOO_LARGE,
    UNSUPPORTED,
    UNREADABLE
}
~~~

Quy tắc điều hướng trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Choosing: Bấm Thêm ảnh
    Choosing --> Idle: Huỷ
    Choosing --> Importing: Chọn Uri
    Importing --> Attached: Copy + Room commit
    Importing --> Error: MIME/IO/limit
    Importing --> Idle: Session đã đổi
    Error --> Choosing: Thử lại
    Attached --> Idle: Hoàn tất flow
~~~

**Không buộc UI state lưu kiểu PickerKind.Native/PickerKind.Fallback để tính nghiệp vụ** nếu app không cần. Có thể log loại picker trong môi trường test để phân tích, nhưng user state vẫn là **Chọn/Đang nhập/Đã đính kèm/Lỗi**.

### StateFlow cần phản ánh nguồn chân lý

- Trạng thái **Importing** có thể là transient UI state trong ViewModel.
- Attachment đã ghi thành công vào **Room** cần được render từ repository/Room Flow, không chỉ từ một Boolean lưu trong Composable.
- Outbox operation gửi server có trạng thái Pending/ACK độc lập với việc **file đã có trong máy**.
- Nếu app restart trong khi import, cần quét file staging, kiểm Room record rồi cho user retry nếu có lỗi.
- Khi account đổi, UI phải ngưng hiển thị data của account cũ **ngay cả khi callback/worker về muộn**.

**Không gọi một thao tác là thành công chỉ vì picker trả Uri**. Thành công trong hợp đồng bài này là **file đã được copy và Room ghi bền vững**, có thể mở lại.

## 22. Unit tests cho compatibility policy và ownership

Thử trên JVM bằng JUnit trước khi chạy emulator. Hàm verifyPickerResultOwnership ở mục 11 là Kotlin thuần và có thể kiểm theo các nhánh:

~~~kotlin
class PhotoRequestOwnershipTest {

    private val pending = PendingPhotoRequest(
        requestId = "pick-1",
        accountId = "A",
        workspaceId = "workspace-A",
        noteId = "note-42",
        sessionGeneration = 7
    )

    @Test
    fun sameSessionCanContinue() {
        val result = verifyPickerResultOwnership(
            pending,
            activeAccountId = "A",
            activeWorkspaceId = "workspace-A",
            activeNoteId = "note-42",
            activeGeneration = 7
        )

        assertEquals(
            ImportDecision.Continue(pending),
            result
        )
    }

    @Test
    fun returnedUriFromOldAccountIsDiscarded() {
        assertEquals(
            ImportDecision.DiscardStaleRequest,
            verifyPickerResultOwnership(
                pending,
                activeAccountId = "B",
                activeWorkspaceId = "workspace-B",
                activeNoteId = "note-42",
                activeGeneration = 8
            )
        )
    }

    @Test
    fun sameAccountNewSessionAlsoDiscards() {
        assertEquals(
            ImportDecision.DiscardStaleRequest,
            verifyPickerResultOwnership(
                pending,
                activeAccountId = "A",
                activeWorkspaceId = "workspace-A",
                activeNoteId = "note-42",
                activeGeneration = 9
            )
        )
    }

    @Test
    fun missingPendingContextIsRejected() {
        assertEquals(
            ImportDecision.DiscardStaleRequest,
            verifyPickerResultOwnership(
                pending = null,
                activeAccountId = "A",
                activeWorkspaceId = "workspace-A",
                activeNoteId = "note-42",
                activeGeneration = 7
            )
        )
    }
}
~~~

**Test này không đòi Android runtime** vì chỉ dùng data classes, primitive types và policy. Nó chưa chứng minh **ContentResolver.openInputStream**, Android picker availability hoặc Room transaction thật.

### Fake importer để test ViewModel

Một use case có thể phụ thuộc interface:

~~~kotlin
interface PhotoImportPort {
    suspend fun import(uri: Uri): PhotoImportResult
}
~~~

Khi chạy **local JVM**, chỉ truyền Uri dưới dạng data token qua fake (không gọi phương thức Android của Uri nếu không có Robolectric), hoặc tách input thành một wrapper domain và mock platform adapter. Fake import kết quả **Imported/TooLarge/Unreadable**, sau đó assert ViewModel phát đúng trạng thái, giữ draft và không tạo outbox khi thất bại.

**Không fake đúng phần đang muốn kiểm thật**: nếu bug từng là provider trả stream lỗi/không có read permission, cần Android instrumented test hoặc ContentResolver integration test riêng. Nếu bug từng là repository ghi attachment và outbox không atomic, kiểm **Room withTransaction thật**, không chỉ Map fake.

### Biên giới phiên bản không được đo bằng tên test

Một bài local test có tham số apiLevel=33 chỉ chứng minh **nhánh pure function** chạy, không biến JVM thành Android 13 thật. Không đặt tên “Photo Picker Android13 device passed” cho một test fake API level.

## 23. Instrumented UI và platform tests: xác minh đường đi thật

Dùng **androidTest** trên emulator/thiết bị cho các hợp đồng Android:

1. Nút “Thêm ảnh” mở trình chọn hệ thống phù hợp.
2. Chọn một URI ảnh **đọc được**, provider cấp quyền phù hợp.
3. Huỷ không tạo file/Room row/outbox.
4. Copy stream vào app-private, đóng/mở app vẫn đọc file.
5. Mất grant/provider ném SecurityException/IOException thì app báo lỗi và không crash.
6. File vượt hạn mức tạo lỗi có nghĩa, dọn file partial.
7. Room ghi attachment + outbox trong transaction; lỗi DB không để lại record nửa vời.
8. Logout A/login B khi callback chưa đến: không commit sang B.
9. WorkManager upload từ bản sao local, không trông chờ URI hệ thống còn hợp lệ.
10. Thiết bị không có Play services vẫn có **đường fallback** hợp lệ theo thư viện đã chọn.

### Một Compose UI test chỉ kiểm nút/callback

Khi cần kiểm **UI semantics** mà không khởi động Photo Picker thực, tách control đơn giản:

~~~kotlin
@Composable
fun AddPhotoAction(
    onChoosePhoto: () -> Unit
) {
    Button(
        onClick = onChoosePhoto,
        modifier = Modifier.testTag(
            "choose_photo"
        )
    ) {
        Text(
            stringResource(R.string.add_note_photo)
        )
    }
}
~~~

Test:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class AddPhotoActionTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun clickRequestsPhotoOnce() {
        var count = 0

        rule.setContent {
            AddPhotoAction {
                count++
            }
        }

        rule.onNodeWithTag("choose_photo")
            .assertHasClickAction()
            .performClick()

        rule.runOnIdle {
            assertEquals(1, count)
        }
    }
}
~~~

**Test chỉ xác minh Compose callback**, không chứng minh native/system picker đã xuất hiện. Để kiểm picker thật, dùng **manual device test hoặc UI Automator** với fixture ảnh được cài trên emulator và xác nhận trạng thái cuối trong Room/UI. System UI có thể khác API/OEM, nên locator theo text của picker không nên là điều kiện duy nhất của mọi build.

### Kịch bản permission notification thực

Để test API 33, chuẩn bị ứng dụng với **targetSdk phù hợp**, hệ thống notification permission ở trạng thái chưa quyết định/đã từ chối/đã cấp, và channel đã được tạo hoặc user tắt. Sau mỗi ca, **reset app/permission state theo fixture**, không lấy trạng thái ca trước.

- Denied → user vẫn lưu và sync note; UI thấy status, notification không bị ép.
- Granted + app enabled + channel enabled + preference=true → app **được phép thử gửi**, không khẳng định OS chắc chắn hiện banner.
- App notifications disabled → callback permission trong app không đủ; adapter xử lý NotAllowed.
- Channel importance NONE → không hiện notification channel ấy, dù app-level enabled.
- API 23–32 → không hiện prompt POST_NOTIFICATIONS của Android 13, nhưng OS có thể chặn notification settings.

**Không kiểm app on-device trên một API 35 rồi gọi mọi nhánh API 23/26/32 là đã đạt**. Các điều kiện platform khác nhau, cần thiết bị/emulator tương ứng.

## 24. Ma trận phiên bản API tối thiểu cho ví dụ

Định nghĩa project giả định: minSdk 23; app dùng PickVisualMedia contract, notifications là tùy chọn; targetSdk mới tương thích với phân phối đã chọn. Ma trận dưới nói **điều cần kiểm**, không khẳng định mọi thiết bị cùng API có một Photo Picker cụ thể.

| API của máy | Channel bắt buộc? | POST_NOTIFICATIONS runtime? | Trình chọn ảnh | Bằng chứng đặc biệt |
|---|---|---|---|---|
| **23 (Android 6)** | Không | Không | AndroidX fallback nếu thiếu picker | SAF URI grant, copy file |
| **25 (Android 7.1)** | Không | Không | Theo AndroidX/capability | Hủy, lỗi provider |
| **26 (Android 8)** | Có | Không | Theo AndroidX/capability | Channel tạo đúng, app-level block |
| **29 (Android 10)** | Có | Không | Có thể fallback hoặc module | Scoped storage, URI không phải path |
| **32 (Android 12L)** | Có | Không | Có thể có backport | Không suy picker từ SDK_INT |
| **33 (Android 13)** | Có | Có | Platform Picker hoặc khả năng khác | Runtime prompt, denied |
| **34 (Android 14)** | Có | Có | Platform/backport theo device | Ảnh/permission lifecycle, app state |
| **35 (Android 15)** | Có | Có | Platform picker | Edge-to-edge/target behavior |
| **Mới hơn** | Theo docs/API đã kiểm | Theo chính sách hiện hành | Contract có thể thay đổi | Bổ sung device/target tests |

**Không cần kiểm hết mọi API minor** nếu giới hạn CI không cho phép. Nhưng phải có các mốc **23, 26, 32/33, 35** theo chức năng bài và một thiết bị có **picker fallback**. Một máy AOSP không Play services có thể giúp kiểm không giả định backport luôn sẵn.

### Cần test hai trục API và targetSdk

Một máy Android 13 (API 33) chạy app targetSdk 32 có **hành vi prompt khác** app targetSdk 33. Khi nâng targetSdk để tuân thủ yêu cầu Google Play, phải kiểm lại quyền và UI dù code Kotlin gần như không đổi.

Cũng như vậy, nâng từ targetSdk 34 lên 35 có thể thay layout edge-to-edge. Đừng nói “không đổi code thì không đổi hành vi người dùng”; **OS policy + targetSdk** có thể đổi kết quả.

## 25. Kiểm cả các điều kiện giao nhau, không chỉ API level

Có nhiều khác biệt không nằm riêng ở SDK:

| Tổ hợp | Lỗi cần phát hiện |
|---|---|
| API 23 + picker fallback + hủy | Callback null làm mất draft |
| API 26 + notification disabled | App vẫn gắn “alerts enabled” |
| API 33 + deny POST_NOTIFICATIONS | Worker bị trả Result.retry vô hạn |
| API 33 + preference=false + permission granted | App vẫn gửi thông báo ngoài ý user |
| API 34 + chọn ảnh rồi kill app | Uri mất grant, attachment không bền |
| API 35 + edge-to-edge + IME | Nút Save bị thanh hệ thống/keyboard che |
| API 32 + có Photo Picker backport | Manual guard SDK_INT chọn sai fallback |
| API 29 + URI provider đưa tên độc hại | Path traversal vào app files |
| API 33 + file >10 MiB | File partial còn trong storage |
| Bất kỳ API + logout A/login B | Callback stale ghi ảnh sang B |
| Bất kỳ API + mất mạng sau import | WorkManager upload file private sau |
| Bất kỳ API + font 200%/locale dài | Nút Thêm ảnh vẫn tới được |

Bắt đầu bằng **local pure-policy tests** cho các nhánh xác định, **instrumented** cho ContentResolver/Room/permission và **manual device tests** cho system picker/notifications. Không đòi mọi tổ hợp chạy mỗi PR, nhưng những trường hợp **có nguy cơ mất dữ liệu hoặc cấp quyền sai** phải nằm trong regression suite.

### Quan sát lỗi cho user ở mọi phiên bản

Cùng một lỗi TooLarge nên có message cùng ý nghĩa bằng strings resource, có thể hiển thị bằng snackbar hoặc inline error và được TalkBack đọc. Không thể để Android 35 hiện “Ảnh quá lớn” còn Android 23 chỉ im lặng; đó là sai khác hành vi không có lý do platform.

## 26. Sai lầm phổ biến khi thêm nhánh tương thích

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Dùng Build.VERSION.SDK_INT ở từng Composable | Logic phân tán, khó test | Gom adapter, dùng AndroidX |
| Xem compileSdk là phiên bản OS đang chạy | Crash method không có | Guard/runtime compat |
| Chỉ nhìn SDK_INT cho Photo Picker | Bỏ backport/extension | Activity Result contract/capability |
| Giả định mọi máy có Google Play services | Không có fallback trên AOSP | Kiểm khả dụng và SAF |
| Tự mở Intent ACTION_PICK không kiểm quyền | Uri không đọc được | PickVisualMedia/SAF contract |
| Đòi READ_MEDIA_IMAGES chỉ để chọn một ảnh | Quyền quá rộng | Picker quyền theo lựa chọn |
| Chuyển content Uri sang File(uri.path) | Sai đường dẫn/provider | ContentResolver stream |
| Lưu Uri tạm vào Room dùng mãi | Grant có thể hết hiệu lực | Copy app-private hoặc persist đúng contract |
| Gọi takePersistableUriPermission vô điều kiện | SecurityException hoặc tin nhầm đã lưu quyền | Kiểm grant flags/contract |
| Copy ảnh trên Main dispatcher | Jank/ANR | Dispatchers.IO + cancellation |
| Không giới hạn bytes/pixels | Storage/memory có thể bị quá tải | Quota và kiểm decoder |
| Dùng displayName làm filesystem path | Path traversal/trùng tên | UUID nội bộ |
| File có lỗi nhưng vẫn ghi Room row | Attachment hỏng | Chỉ commit sau import hợp lệ |
| Coi Room transaction bao gồm filesystem | File mồ côi sau crash | Cleanup/reconciliation |
| Không kiểm lại session owner khi callback tới | Rò dữ liệu A sang B | Request token/generation |
| Retry import tạo nhiều outbox records | Upload trùng | Idempotency/unique keys |
| API 26+ không tạo notification channel | Notification không hiển thị | Channel guard |
| Dùng POST_NOTIFICATIONS request trên mọi API | Prompt không tồn tại/logic sai | Guard API 33+ |
| API 32 callback “granted” = OS chắc cho thông báo | User có thể block app | areNotificationsEnabled |
| Permission granted = channel enabled | Channel có thể importance NONE | Kiểm channel |
| Coi notify() trả về nghĩa là user đã thấy banner | OS có thể chặn/delay | Submitted không phải Delivered |
| User deny thông báo → không cho Save note | Sai hợp đồng chính | In-app state và optional notification |
| Xin quyền ngay khi app mở dù không cần | UX xấu, dễ bị deny | Just-in-time opt-in |
| Retry WorkManager vì gửi notification thất bại | Lặp network/data side effects | ACK và optional alert tách biệt |
| Dùng raw Back callback cho mọi API | Xung đột NavHost/predictive back | BackHandler/Navigation compat |
| Nuốt Back không kể trạng thái nháp | Mất dữ liệu hoặc kẹt màn | Policy chung, UI test |
| Bỏ window insets khi targetSdk đổi | Save bị che | Edge-to-edge + safeDrawing tests |
| Nhân đôi Scaffold/IME padding | Nội dung lệch | Áp insets có chủ đích |
| Coi desugaring hỗ trợ toàn bộ Java APIs | Crash API cũ | Kiểm API list/test target |
| Test JVM giả SDK=33 rồi nói đã test permission | Không có Android runtime | Instrumented trên OS thật |
| Một emulator mới = tất cả versions PASS | Không có bằng chứng nhánh cũ | API matrix và fallback device |
| Bỏ trạng thái NOT_RUN trong checklist | Báo pass giả | Nêu rõ chưa chạy |
| Không kiểm UI accessibility qua fallback | Người dùng không biết thao tác | TalkBack/locale/font tests |
| Tự bật quyền bị user từ chối để có outcome giống nhau | Vi phạm lựa chọn người dùng | Degradation trung thực |

**Sửa đúng tầng:** Thiếu quyền URI là lỗi adapter/protocol; attachment vào nhầm note là lỗi ownership/repository; font quá lớn che nút là UI layout; WorkManager retry vì notification là lỗi phân tách side effects. Đừng chữa tất cả bằng một if SDK_INT mới trong Screen.

## 27. Ma trận 48 ca tương thích độc lập

Ma trận dưới đây là **48 ca độc lập**: mỗi ca có fixture, API/targetSdk, trạng thái picker, tài khoản, note, file, Room và notification setting được tạo riêng. **Không cộng dồn** một permission đã cấp ở ca trước, file copy ở ca khác hoặc WorkManager job còn chạy từ bài trước.

| Mã | Điều kiện của ca | Hợp đồng cần chứng minh |
|---|---|---|
| K01 | API 23, Photo Picker không có | Fallback chọn được ảnh hoặc báo thiếu khả năng rõ |
| K02 | API 32 có Photo Picker backport | AndroidX nhận khả năng, không chặn vì SDK<33 |
| K03 | API 33 có native picker | Nhận Uri? và import cùng repository |
| K04 | API 35 có picker | Không thêm quyền thư viện rộng vô cớ |
| K05 | API 23, user huỷ chọn | Draft/File/Room/outbox không đổi |
| K06 | API 33, user huỷ chọn | Cùng Cancelled outcome như API 23 |
| K07 | AOSP không Google Play services, picker không có | Fallback hợp lệ, không crash do giả định Play |
| K08 | URI provider ném SecurityException | Báo Unreadable, không lưu record |
| K09 | Ảnh 11 MiB, max 10 MiB | TooLarge, dọn file partial |
| K10 | MIME báo image nhưng decoder không hỗ trợ | Unsupported, không ghi attachment |
| K11 | Provider trả null stream | Unreadable, UI cho thử lại |
| K12 | Coroutine bị cancel giữa copy | Rethrow cancellation, file partial được dọn |
| K13 | Crash sau copy, trước Room commit | Có quy trình dọn file mồ côi |
| K14 | Room transaction lỗi ở insert outbox | Không còn attachment DB nửa vời |
| K15 | Import request callback bị xử lý lặp | Không nhân đôi attachment/outbox |
| K16 | A chọn note-42, callback sau login B | Không ghi ảnh sang B |
| K17 | Activity bị recreate khi picker mở | Pending owner không bị suy đoán từ current user |
| K18 | Ảnh đã copy, app offline | Ảnh mở được từ app-private |
| K19 | Worker upload sau 2 giờ | Đọc file private, không lệ thuộc nguồn Uri |
| K20 | API 23 đăng notification | Không tạo NotificationChannel framework |
| K21 | API 25 chọn bật notification | Không gọi runtime POST_NOTIFICATIONS prompt |
| K22 | API 26 đăng notification | Channel đã được tạo trước notify |
| K23 | API 32 user tắt app notification | areNotificationsEnabled=false, UI vẫn có sync status |
| K24 | API 33 deny POST_NOTIFICATIONS | Không post; Save và sync vẫn thành công |
| K25 | API 33 grant + channel enabled + opt-in | Adapter được phép submit |
| K26 | API 33 grant nhưng app notifications disabled | NotAllowed |
| K27 | API 34 channel importance NONE | NotAllowed dù runtime grant có |
| K28 | API 33 user preference=false, OS grant=true | Không tự gửi notification |
| K29 | Worker retry 3 lần rồi ACK một lần | Không spam 3 notifications |
| K30 | ACK thuộc A trong lúc B đăng nhập | UI B không hiển thị thông báo về note A |
| K31 | API 23 editor có unsaved changes, nhấn Back | Hỏi xác nhận bỏ thay đổi |
| K32 | API 33 editor có unsaved changes, predictive back | Cùng policy xác nhận nháp |
| K33 | Editor không có unsaved changes | Back về danh sách tự nhiên |
| K34 | Dialog Bỏ thay đổi, user bấm Hủy | Draft giữ nguyên, ở lại editor |
| K35 | API 35 targetSdk 35, gesture navigation | Save không bị navigation bar che |
| K36 | API 29 với 3-button navigation | Heading và actions vẫn tới được |
| K37 | API 23, date formatter với desugaring | Ngày hiển thị theo contract |
| K38 | API 35, đổi locale/timezone | Không đổi instant lưu trữ sai |
| K39 | API 23 device không có camera | Không tự giả có camera từ OS version |
| K40 | SDK_INT=32 nhưng picker được backport | Version-only branch bị phát hiện sai |
| K41 | Local test giả api=33 cho notification rules | Chỉ kết luận chính sách, không nhận là device test |
| K42 | Compose test fake onChoosePhoto | Click gọi đúng callback, chưa test picker hệ thống |
| K43 | Instrumented Room test sau import | Attachment + outbox cùng transaction |
| K44 | Test trên API 23/26/32/33/35 đại diện | Có evidence theo mỗi API, không suy theo test khác |
| K45 | Thiết bị không có Play services | Đường dùng AndroidX fallback vẫn được kiểm |
| K46 | Force stop trong lúc copy, chưa đủ bytes | Không hiển thị attachment hỏng; cleanup sau |
| K47 | Import xong nhưng app crash trước Room write | Orphan sweep không xóa file đang hợp lệ |
| K48 | App restart, source URI grant đã hết | Hiển thị attachment từ file riêng, không crash |

### Tại sao các ca độc lập?

K05 và K06 cùng kiểm **Cancelled** ở hai API nhưng mỗi ca có note/draft riêng. K20–K28 không sử dụng channel hoặc preference của nhau. K13, K14, K46, K47 là những cách hỏng **khác vị trí** trong workflow file ↔ database, không được lấy một cleanup đã chạy ở ca khác làm tiền đề. K16 có tài khoản A và B trong **chính kịch bản** để kiểm race, không ghép dữ liệu từ K30.

Nếu một ca yêu cầu system picker thực nhưng thiết bị CI chưa có, ghi **NOT_RUN / thiếu môi trường**, không tự nâng lên PASS vì local policy test đã xanh.

### Ưu tiên khi nguồn lực kiểm thử hạn chế

Một bộ regression gọn có thể bắt đầu:

1. **Chọn, hủy và copy ảnh ở một máy có picker và một máy fallback** (K01–K08).
2. **File/Room consistency, stale session** (K13–K19).
3. **API 26 channel và API 33 permission denied** (K22–K27).
4. **Back/predictive-back và edge-to-edge khi nâng targetSdk** (K31–K36).
5. **Smoke trên API thấp nhất, mốc đổi behavior và API mới nhất nhóm hỗ trợ**.

Các ca có nguy cơ **mất dữ liệu, rò giữa tài khoản, hoặc xin quyền rộng** nên được ưu tiên hơn những khác biệt animation thuần thẩm mỹ.

## 28. Bài thực hành: thêm nhánh tương thích mà không đổi mục tiêu người dùng

### Dữ kiện chung của bài

Một ứng dụng Notes có **minSdk 23**, targetSdk được nâng từ **32 lên 35** cho bản phát hành mới. Nhóm đã dùng phiên bản AndroidX Activity hỗ trợ PickVisualMedia và fallback phù hợp. Hai account giả:

| Tài khoản | Workspace | Note ID | Nội dung |
|---|---|---|---|
| **A** | workspace-A | note-42 | “Ôn Kotlin” |
| **B** | workspace-B | note-42 | “Nhật ký Room” |

Quy tắc:

- User bấm **Thêm ảnh**, chọn một ảnh, app kiểm/copy vào app-private filesDir, tạo **một attachment + một outbox operation trong Room transaction**.
- Giới hạn **10 MiB** cho file, và decoder kiểm hỗ trợ ảnh; quá giới hạn phải dọn file partial.
- Tài khoản A có một **PendingPhotoRequest** cho note-42, sessionGeneration=7. User B đăng nhập với generation=8 thì callback cũ không được commit sang B.
- WorkManager có thể upload attachment từ file private sau, nhưng **lưu offline không cần permission notification**.
- User có thể bật “Báo khi đã đồng bộ”, nhưng OS có thể chặn; **in-app sync state** luôn hiện đúng.
- **NotificationChannel từ API 26**, **runtime POST_NOTIFICATIONS từ API 33**.
- Editor có nháp chưa lưu: Back phải hỏi xác nhận; nút Save phải usable ở API 35 với edge-to-edge.
- Các API đại diện cần xét là **23, 26, 32, 33, 35**, và một thiết bị API 32 **có backport picker**.

**Các phần A–E là tình huống độc lập.** Dữ liệu chung làm baseline cho mỗi câu; không mang grant, file hoặc Room state từ câu khác sang. Nếu một câu mô tả T0/T1/T2, đó là chuỗi riêng của câu ấy, không phải một phiên kéo dài xuyên suốt đề.

### Phần A — Contract và chọn API (6 câu)

**A1.** Người dùng trên API 23 và API 33 đều bấm Thêm ảnh. Hãy nêu ba hậu điều kiện phải **giống nhau**, dù system UI khác nhau.

**A2.** Phân biệt minSdk=23, targetSdk=35 và Build.VERSION.SDK_INT=26 trên một thiết bị thật.

**A3.** Một người viết if (SDK_INT >= 33) dùng Photo Picker, còn lại dùng một custom picker. Điều gì có thể sai trên API 32 có backport? Nên dùng giải pháp nào?

**A4.** PickVisualMedia trả URI null. Đây là hủy hay lỗi? UI/Room cần làm gì?

**A5.** Thiết bị AOSP không có Play services nhưng vẫn cần chọn ảnh. Kịch bản fallback cần kiểm những gì?

**A6.** Một người dùng nói “màn chọn ảnh trên Android 23 không giống Android 35, vậy chưa tương thích”. Phân biệt **hành vi cốt lõi** và **giao diện hệ thống**.

### Phần B — URI, file và account (6 câu)

**B1.** URI content:// có thể chuyển thành File(uri.path) không? Nếu không, dùng lớp Android nào để đọc?

**B2.** Ảnh 11 MiB với maxBytes 10 MiB được chọn khi máy API 33. Nêu kết quả UI, file và Room cần có.

**B3.** Copy file thành công nhưng Room transaction lỗi ở insert outbox. Có thể để attachment row tồn tại mà không có outbox không? Làm thế nào?

**B4.** T0 user A mở picker note-42; T1 B đăng nhập generation=8; T2 URI của A về. Nêu quyết định đúng và keys cần kiểm.

**B5.** App crash sau khi copy file nhưng trước khi ghi Room. Tại sao vớiTransaction của Room không thể tự thu hồi file đó?

**B6.** User đã đính kèm ảnh offline, WorkManager chạy hai giờ sau. Vì sao Worker không nên chỉ giữ URI nguồn từ picker làm đường đọc ảnh?

### Phần C — Notification (6 câu)

**C1.** API 23 có cần tạo NotificationChannel và xin POST_NOTIFICATIONS runtime không?

**C2.** API 26 đã cần thay đổi gì để gửi notification so với API 25?

**C3.** API 33 user từ chối POST_NOTIFICATIONS nhưng lưu note thành công. WorkManager nên báo Result.failure/retry hay vẫn ACK theo server response?

**C4.** API 34 runtime permission đã cấp, nhưng user tắt channel. Adapter có được nói notification sẽ hiển thị chắc chắn không?

**C5.** User preference báo sync=false còn OS cho phép notify. Có được gửi thông báo không?

**C6.** Một Worker gửi thông báo “Đã đồng bộ” mỗi lần retry thất bại. Nêu hai bug về logic/UX.

### Phần D — Back, UI, desugaring (6 câu)

**D1.** Trên API 23 và 35, người dùng có nháp chưa lưu rồi nhấn Back. Hợp đồng nào phải giữ?

**D2.** Tại sao Compose BackHandler/Navigation thường tốt hơn tự viết hai callback riêng cho OnBackPressed và OnBackInvoked?

**D3.** Sau khi nâng targetSdk 35, nút Lưu bị navigation bar che. Đây có phải là thay đổi hành vi chấp nhận được không? Cần sửa theo hướng nào?

**D4.** minSdk 23 nhưng app dùng java.time. Cần cân nhắc cấu hình Gradle nào và kiểm trường hợp ngày giờ ra sao?

**D5.** Thiết bị có SDK_INT=33 nhưng không có camera. Vì sao dựa vào version để hiện nút “Chụp ảnh” là thiếu?

**D6.** Vì sao chỉ chọn một ảnh bằng Photo Picker thường không cần READ_MEDIA_IMAGES và không được xin rộng để sửa lỗi URI đơn lẻ?

### Phần E — Kiểm thử và phát hành (6 câu)

**E1.** Local JUnit test rulesForApi(33) PASS. Điều đó chứng minh được gì và chưa chứng minh gì?

**E2.** Compose UI test fake onChoosePhoto PASS. Nó đã chứng minh URI grant/copy file Android thật đúng chưa?

**E3.** Nếu chỉ có một emulator API 35, có thể báo mọi nhánh API 23/26/32/33 đã PASS không?

**E4.** Đề xuất ba tình huống **ưu tiên cao nhất** trước khi phát hành nếu ứng dụng chứa ghi chú có dữ liệu nhạy cảm.

**E5.** Cùng nút “Thêm ảnh”, trên API 23 TalkBack chỉ đọc “Button”, trên API 35 đọc “Thêm ảnh”. Đây có phải khác biệt hợp lệ do OS không?

**E6.** TargetSdk tăng 32 → 35 mà Kotlin business logic không đổi; vẫn phải kiểm lại ít nhất những nhóm hành vi nào? Giải thích.

### Yêu cầu bài làm

Với mỗi câu, ghi **(1) điều kiện platform, (2) hành vi người dùng cần giữ, (3) kết quả/side effects cần assert**, không chỉ trả lời “nếu API mới thì ...”. Trong các câu B3/B4/B5, phải nói rõ **đường dữ liệu và owner**; với C3/C4/C5 phải phân biệt **user preference, OS permission và upload ACK**.

## 29. Đáp án tự đối chiếu và giải thích

### Phần A — Contract và API

| Câu | Đáp án |
|---|---|
| **A1** | Ở cả API 23/33: chọn thành công tạo một attachment đúng note/account và lưu private; huỷ không tạo row/outbox; lỗi URI/format trả thông điệp an toàn, không crash. |
| **A2** | minSdk=23 là ngưỡng cài thấp nhất; targetSdk=35 chi phối các policy tương ứng của app; SDK_INT=26 là **OS thật của thiết bị**. App compile/target cao nhưng vẫn phải guard runtime khi gọi API mới. |
| **A3** | API 32 có backport có thể bị ép sang custom picker thiếu lý do. Ưu tiên **ActivityResultContracts.PickVisualMedia** nhận Uri? và fallback theo capability. |
| **A4** | Theo contract này null là user huỷ/chưa chọn, không phải IOException. Giữ draft, không copy, không ghi DB/outbox và không bắt người dùng “thử lại” nếu họ không muốn. |
| **A5** | Kiểm fallback từ AndroidX hoạt động trên máy không Play; nhận URI đọc được, hủy/denied có xử lý, không xin quyền thư viện rộng, import ra cùng dữ liệu. |
| **A6** | System picker UI có thể khác vì OS; hợp đồng là chọn/cancel, dữ liệu/permission, offline file và lỗi nhất quán. Không yêu cầu pixel UI giống nhau. |

### Phần B — File, Room, owner

| Câu | Đáp án |
|---|---|
| **B1** | Không. content URI không tương đương filesystem path; dùng **ContentResolver.openInputStream** theo URI grant hợp lệ. |
| **B2** | TooLarge, message rõ và có thể chọn lại; file partial bị xóa; không tạo AttachmentEntity/outbox và không cắt file rồi giả là thành công. |
| **B3** | Không. **RoomDatabase.withTransaction** phải rollback cả attachment/outbox khi insert sau fail; dọn file đã copy bên ngoài transaction và có orphan reconciliation cho crash. |
| **B4** | **DiscardStaleRequest**, vì account/workspace/session generation khác. Kiểm pending requestId, A/workspace-A/note-42/generation 7 với active B/generation 8 trước import và trước DB commit. |
| **B5** | Filesystem không tham gia SQLite transaction; file mồ côi cần cleanup sau crash, không thể dựa vào rollback của Room. |
| **B6** | Grant URI từ picker/provider có thể hết hạn/revoke; Worker phải đọc file **đã sao chép app-private** hoặc một URI với persistable permission đã xử lý đúng, nếu đó là thiết kế khác. |

### Phần C — Notification

| Câu | Đáp án |
|---|---|
| **C1** | Không cần Channel (chỉ API 26+) hoặc POST_NOTIFICATIONS runtime prompt (chỉ API 33+). Vẫn kiểm app notification settings khi gửi. |
| **C2** | API 26+ phải tạo **NotificationChannel** trước khi notify và tôn trọng importance/channel settings của người dùng. |
| **C3** | **ACK/Result theo server response và Room**; không failure/retry chỉ vì không được đăng notification. Hiển thị trạng thái sync trong app. |
| **C4** | Không. Channel importance NONE làm channel bị chặn. Submitted cũng chỉ là API call, không chứng minh hiển thị. |
| **C5** | Không. User preference=false nghĩa là không opt-in; OS grant không thay thế lựa chọn người dùng. |
| **C6** | Sai sự thật (retry thất bại chưa sync xong) và spam user/TalkBack; phải chỉ thông báo khi điều kiện “đã hoàn tất” thực đạt và de-duplicate. |

### Phần D — Back, insets, feature

| Câu | Đáp án |
|---|---|
| **D1** | Có unsaved draft → xác nhận bỏ thay đổi; Cancel giữ nháp; xác nhận Bỏ thì NavigateUp đúng back stack. Không thể API 23 mất nháp còn API 35 thì hỏi. |
| **D2** | AndroidX Activity/Navigation phối hợp lifecycle/dispatcher/predictive back phù hợp, ít duplicate/callback precedence lỗi hơn nhiều nhánh thủ công. |
| **D3** | Không chấp nhận. Dùng edge-to-edge API và safeDrawing/IME insets, cho form cuộn, tránh padding kép; test API 35/target 35 với gesture navigation. |
| **D4** | Core library desugaring với version hỗ trợ, kiểm formatter/timezone/locale và app data qua API 23/35, không tự giữ hai công thức ngày giờ mâu thuẫn. |
| **D5** | API level không chứng minh feature phần cứng. Kiểm PackageManager.hasSystemFeature, quyền và khả năng CameraX/Intent khi thật sự cần; không vẽ nút vô dụng. |
| **D6** | User đã chọn URI cụ thể qua picker, OS cấp quyền theo lựa chọn; permission đọc cả media library quá rộng và thường không cần. Khi URI hỏng, xử lý lỗi/chọn lại, không nâng đặc quyền. |

### Phần E — Test và phát hành

| Câu | Đáp án |
|---|---|
| **E1** | Chỉ chứng minh hàm policy trả requiresChannel=true/requiresRuntimePermission=true ở input 33; không có notification channel, runtime permission dialog hoặc Android OS thật trong local JVM. |
| **E2** | Chưa. UI test fake callback chỉ xác minh button semantics/click; URI grants, ContentResolver, file copy và Room cần instrumented/device tests riêng. |
| **E3** | Không. API 35 PASS chỉ là evidence của cấu hình đã chạy; cần API cũ đại diện và thiết bị fallback/không Play phù hợp, hoặc ghi NOT_RUN. |
| **E4** | Chọn (1) import/copy đúng quyền và giới hạn, (2) Room/file consistency khi lỗi/crash và (3) stale picker callback không lẫn tài khoản A/B; có thể thêm denied notification không chặn lưu. |
| **E5** | Không. Nhãn và hành động “Thêm ảnh” phải có nghĩa ở mọi API; dùng Text/semantics/stringResource phù hợp, rồi test TalkBack ở API cũ. |
| **E6** | Kiểm permission POST_NOTIFICATIONS với targetSdk mới, notification channel/settings; edge-to-edge/insets API 35; Back/predictive back; Photo Picker/grant behavior; Room/file offline; locale/accessibility và build/release policies. |

### Cách dùng đáp án để sửa bài

Một câu trả lời “API 33 thì gọi cái mới, API 23 gọi cái cũ” **chưa đủ**: phải giải thích vì sao cả hai nhánh cho **cùng domain result** và cách xử lý error/cancel/permissions.

Nếu C3 trả “Result.retry vì người dùng từ chối notification”, cần xem lại **điều kiện ACK** của WorkManager: thông báo chỉ là side effect tùy chọn. Nếu B3 chỉ nói “dùng withTransaction nên mọi thứ atomic”, vẫn thiếu **filesystem không ở trong transaction**. Nếu A3 chỉ kiểm SDK_INT, vẫn thiếu **backport/capability**.

**Không suy từ đáp án policy rằng các test thiết bị đã PASS.** Đáp án là kiến thức thiết kế; độ tin cậy runtime chỉ có khi chạy đúng môi trường.

## 30. Checklist nghiệm thu, tổng kết và tài liệu chính thức

### Contract và kiến trúc

- [ ] Mô tả hành vi người dùng **trước** khi viết nhánh Android API.
- [ ] Cả nhánh có tính năng và fallback tạo **một domain result chung**.
- [ ] Phân biệt minSdk, targetSdk, compileSdk, SDK_INT, extensions/backport.
- [ ] Ưu tiên AndroidX compat nếu đã có contract phù hợp.
- [ ] SDK_INT guard dùng khi gọi framework API thật sự mới, không thay capability check một cách máy móc.
- [ ] ViewModel/Compose không rải rác nhiều điều kiện platform và không nắm file path của URI ngoài.
- [ ] Fallback không giả mạo quyền/tính năng OS không có.
- [ ] Có tài liệu hóa khác biệt UX hệ thống **không thể giống hệt** nhưng kết quả người dùng vẫn đúng.

### Photo Picker và dữ liệu

- [ ] Trên máy có picker/backport/fallback, kết quả vẫn là **Uri?**.
- [ ] Người dùng huỷ không tạo file, Room row hay outbox op.
- [ ] Không dùng READ_MEDIA_IMAGES/READ_EXTERNAL_STORAGE để chọn một ảnh bằng picker nếu không cần.
- [ ] content Uri được mở bằng ContentResolver, không bằng File(uri.path).
- [ ] Xử lý SecurityException, IOException, null stream, unsupported MIME.
- [ ] File copy trong Dispatchers.IO, giới hạn bytes/pixels, hỗ trợ cancellation.
- [ ] File lưu trong app-private storage với tên nội bộ ngẫu nhiên.
- [ ] Attachment và outbox được ghi trong **một Room transaction**.
- [ ] Có cleanup/reconciliation cho file mồ côi do crash trước DB commit.
- [ ] Không giữ grant tạm của picker rồi hứa Worker đọc được vô hạn.
- [ ] Import idempotent theo request/attachment operation ID, không tạo duplicate.
- [ ] Kiểm owner A/B, workspace, noteId và sessionGeneration trước import/commit.
- [ ] App restart vẫn đọc được ảnh từ private file; sync offline không mất dữ liệu.

### Notification, Back và hiển thị

- [ ] API 26+ tạo channel đúng ID và tôn trọng user importance.
- [ ] API 33+ request POST_NOTIFICATIONS đúng thời điểm và không lặp prompt.
- [ ] App-level notification disabled/channel disabled được xử lý rõ.
- [ ] User preference=false luôn ngăn thông báo tùy chọn dù OS grant.
- [ ] Notification denied **không cản Save, Room commit, WorkManager ACK**.
- [ ] Không gửi thông báo “Đã đồng bộ” cho mỗi operation còn Pending.
- [ ] Back khi có unsaved changes hỏi xác nhận trên mọi API hỗ trợ.
- [ ] Predictive back/gesture được test với AndroidX Activity/Navigation phù hợp.
- [ ] Edge-to-edge/insets không che các nút trên API/targetSdk mới.
- [ ] Trợ năng và locale đồng nhất: “Thêm ảnh”, lỗi import, sync state dễ hiểu.
- [ ] java.time/desugaring được kiểm trên minSdk với timezone/locale thật.

### Test matrix, CI và phát hành

- [ ] Unit tests API policy và session owner chạy trên JVM.
- [ ] Compose UI test kiểm button semantics/click nhưng không tự tuyên bố picker OS hoạt động.
- [ ] Instrumented tests dùng ContentResolver/Room/URI grants thực.
- [ ] Device tests có ít nhất API thấp nhất, API 26, API 32/33 và API 35 theo phạm vi.
- [ ] Có thiết bị đường picker fallback và xem xét máy không Google Play services.
- [ ] Có ca permission denied, app blocked, channel blocked, user opt-out.
- [ ] Có ca crash giữa file↔Room, stale callback sau logout và WorkManager offline upload.
- [ ] Khi nâng targetSdk, chạy lại permission, insets/Back và behavior changes.
- [ ] Ma trận K01–K48 có fixture riêng và trạng thái PASS/FAIL/NOT_RUN thực tế.
- [ ] Không dùng token/ảnh/note cá nhân trong fixture hoặc log.
- [ ] Không nâng một ca NOT_RUN thành PASS dựa trên test fake khác.
- [ ] Test báo bug kèm device/API/targetSdk, Play services/capability, actions và actual result.

### Tổng kết

Bổ sung nhánh tương thích API **không nên bắt đầu từ một loạt SDK_INT if/else trong Composable**. Bắt đầu từ **hành vi người dùng**, xem AndroidX có contract tương đương hay chưa, chỉ dùng guard cho API framework thật sự mới, rồi kiểm mọi nhánh trả kết quả domain nhất quán.

Với **Photo Picker**, nhiều nền tảng có thể trả cùng một **Uri?**, nhưng sự bền vững chỉ xuất hiện khi **copy đúng quyền vào app-private storage, Room/outbox transaction và cleanup hợp lệ**. Với **notification**, **API 26+** có channel và **API 33+** có runtime permission, nhưng **ghi chú và đồng bộ phải đúng ngay cả khi user không cho phép thông báo**. Với **Back, edge-to-edge và ngày giờ**, AndroidX và desugaring giúp giữ business behavior trong khi framework đổi theo phiên bản.

**Không thể bảo đảm mọi UI system là giống nhau; cũng không được vượt quyền hoặc nói dối trạng thái để tạo vẻ giống nhau.** Mục tiêu là **cùng kết quả mong đợi, xử lý lỗi minh bạch, quyền tối thiểu và bằng chứng kiểm thử đúng API/thiết bị**.

### Tài liệu chính thức để tra cứu

- [Android Developers — Support different platform versions](https://developer.android.com/training/basics/supporting-devices/platforms)
- [Android Developers — Behavior changes by target SDK](https://developer.android.com/about/versions)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider)
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — Grant access to files](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels)
- [Android Developers — Create notifications](https://developer.android.com/develop/ui/views/notifications/build-notification)
- [Android Developers — Back navigation](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture)
- [Android Developers — Edge-to-edge](https://developer.android.com/develop/ui/views/layout/edge-to-edge)
- [Android Developers — Insets in Compose](https://developer.android.com/develop/ui/compose/system/insets)
- [Android Developers — Java 8+ API desugaring](https://developer.android.com/studio/write/java8-support)
- [Android Developers — Testing Android apps](https://developer.android.com/training/testing/fundamentals)
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — App compatibility testing](https://developer.android.com/guide/practices/compatibility)









