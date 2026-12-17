# Chụp ảnh bằng CameraX và lưu liên kết tệp có thể phục hồi

> **Chương:** Quyền và tích hợp thiết bị  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình qua ViewModel/Flow, lưu dữ liệu Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

Một ứng dụng ghi chú cho phép người dùng chụp ảnh bảng trắng rồi đính kèm vào ghi chú “Ôn Kotlin”. CameraX chụp ảnh thành công, màn hình hiện thumbnail. Nhưng khi Android kết thúc tiến trình và người dùng mở ghi chú lần nữa, thumbnail biến mất: ứng dụng chỉ giữ `Bitmap` trong `remember`, hoặc lưu một đường dẫn tạm trong `cacheDir` đã bị xóa, hoặc giữ `Uri` mà quyền truy cập đã hết.

**Bài toán thật** gồm hai phần khác nhau:

1. **Thu nhận ảnh** đúng quyền, vòng đời và API thiết bị bằng **CameraX**.
2. **Lưu và khôi phục được tham chiếu tới ảnh** bằng một định danh bền vững, tệp được đặt ở vùng lưu trữ phù hợp, metadata ghi vào Room và có quy trình đối soát khi app/process bị gián đoạn.

Bài xây dựng luồng điển hình **CameraX → file staging → file hoàn tất trong `filesDir` → Room `NotePhotoEntity` → Flow/ViewModel → Compose**, cộng thêm phương án **MediaStore `content://` URI** cho ảnh cần xuất hiện trong thư viện. Cơ chế staging/commit là cách bảo vệ khi *camera callback*, hệ thống tệp và Room không có chung một transaction.

> **Phạm vi ví dụ:** Ứng dụng **NotePocket** giả định có ghi chú của tài khoản `account-a`, ID `note-17`. Ảnh mới có ID UUID do ứng dụng tạo. Bài sử dụng kho tệp **app-private internal storage** vì ưu tiên ảnh đính kèm riêng tư và **không cần quyền storage**. “Có thể phục hồi” ở đây nghĩa là tìm lại tệp **sau Activity recreation và process death khi dữ liệu ứng dụng còn tồn tại**; không có nghĩa tự sống qua gỡ cài đặt, xóa dữ liệu, mất thiết bị hoặc hỏng tệp. Muốn tồn tại qua các trường hợp đó cần backup/đồng bộ/export đúng chính sách. Những class ở các mục sau là **mô hình của một app demo mới**, không tự sửa schema Room của ứng dụng đã có dữ liệu mà thiếu migration.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `CameraX Preview`, `ImageCapture`, `PreviewView`, `LifecycleCameraController` và `LifecycleOwner`.
2. Khai báo và xin `android.permission.CAMERA` đúng ngữ cảnh; xử lý từ chối, không có camera và lựa chọn nhập ảnh thay thế.
3. So sánh **app-private files**, `cacheDir`, **MediaStore** và **Storage Access Framework (SAF)** về tính bền vững, quyền truy cập và khả năng chia sẻ.
4. Chụp ảnh bằng `ImageCapture.OutputFileOptions` và phân biệt callback **ảnh đã được ghi ra file** với kết quả **metadata đã được Room commit**.
5. Tạo metadata `NotePhotoEntity` mang **ownerAccountId**, `noteId`, `photoId`, `relativePath` và trạng thái `PENDING/READY/FAILED/MISSING`.
6. Không cất `Bitmap`, `File` hay `content://` dưới dạng một biến RAM rồi gọi đó là “đã lưu”.
7. Thiết kế **staging file**, chuyển sang final file, cập nhật Room và **reconcile** sau process death.
8. Không truy cập ảnh có owner của tài khoản A khi giao diện đang thuộc tài khoản B.
9. Chọn đúng `FileProvider`/content URI khi chia sẻ ảnh cho ứng dụng khác; không chia sẻ `file://` từ kho private.
10. Tạo UI Compose/Flow phản ánh **chưa lưu ảnh**, **đang chụp**, **đã lưu và còn tệp**, **tệp thất lạc**; cho phép thử lại.
11. Không để WorkManager upload một file chưa hoàn tất hoặc đăng nhập A gửi ảnh bằng token B.
12. Kiểm thử permission, CameraX callback, kích thước ảnh, process death, URI revoked, xóa tệp, lưu offline và khôi phục liên kết.
13. Tự giải bài thực hành chụp và phục hồi hai ảnh đính kèm có timeline cụ thể.

## 1. Phân biệt ảnh trong RAM, ảnh trên đĩa và liên kết tới ảnh

Giả sử người dùng vừa chụp ảnh `photo-p1` của ghi chú `note-17`.

| Cách lưu | Khi mở màn hình lại | Khi process bị hệ thống kill | Khi gỡ app/xóa data | Đánh giá |
| --- | --- | --- | --- | --- |
| `remember { mutableStateOf(bitmap) }` | Có thể còn trong một composition hiện tại. | **Mất**. | Mất. | Chỉ là UI state tạm. |
| `rememberSaveable` chứa vài giá trị mô tả | Có thể khôi phục metadata nhỏ khi tái tạo UI. | Phụ thuộc SavedState, kích thước và đường đi khôi phục. | Không đảm bảo. | **Không chứa ảnh đầy đủ** và không thay kho lưu trữ. |
| File trong `cacheDir` + path chỉ ở RAM | Có thể đọc nếu file chưa bị dọn. | Path trong RAM mất; cache có thể bị hệ thống xóa. | Mất. | Không dùng làm file đính kèm quan trọng. |
| File trong `filesDir` + path tương đối trong Room | Tìm lại khi mở app và process restart nếu file còn. | **Có thể tìm lại** sau khi khôi phục Room/đường dẫn. | Thường bị xóa cùng dữ liệu app. | **Lựa chọn chính của bài**. |
| MediaStore ảnh do app tạo + `content://` URI trong Room | Đọc lại khi item còn và quyền còn. | Có thể khôi phục bằng URI đã lưu. | Item public có thể còn, nhưng app DB/quyền/ownership thay đổi. | Hợp khi muốn ảnh xuất hiện trong thư viện. |
| SAF `ACTION_OPEN_DOCUMENT` URI được cấp quyền bền vững | Có thể đọc lại khi provider/tệp/quyền còn. | Có thể khôi phục nếu lưu URI và `takePersistableUriPermission` hợp lệ. | Quyền không được bảo đảm sau uninstall. | Hợp để **liên kết tài liệu đã tồn tại**. |
| Upload ảnh lên backend và lưu remote ID | Cần mạng hoặc bản cache để xem. | Có thể tải lại nếu server còn ảnh và user được phép. | Có thể đồng bộ trở lại sau cài mới. | Cần authorization, retention, xóa và idempotency. |

**Không có giải pháp lưu trữ nào là vĩnh viễn.** “Khôi phục” luôn phải nói rõ **khôi phục trong điều kiện nào**. Ví dụ, `filesDir` dùng cho tệp riêng của ứng dụng, tồn tại qua vòng đời Activity/process nhưng bị xóa khi người dùng xóa dữ liệu ứng dụng hoặc uninstall. Nếu bật Android Auto Backup, bản sao có thể đi qua cơ chế backup theo điều kiện/dung lượng/chính sách; không được dựa vào điều đó như một SLA lưu ảnh. Ảnh đính kèm nhiều MB nên được đánh giá riêng trong backup rules.

### 1.1. Tại sao chỉ lưu absolute path vẫn chưa tốt?

Ví dụ phản mẫu:

```kotlin
// SAI: chỉ lưu UI state hoặc đường dẫn tạm.
var lastPhoto by mutableStateOf<Bitmap?>(null)
var lastPath = "/data/user/0/example/cache/photo.jpg"
```

`Bitmap` có thể tốn nhiều RAM và không tồn tại sau process death. Đường dẫn tuyệt đối gắn với vùng cài đặt/sandbox, không tự mang quyền truy cập, không chứng minh file còn; path cố định dễ bị ghi đè khi chụp lần sau.

Trong bài này, Room chỉ lưu **tên tương đối do app tạo**:

```text
ownerAccountId = "account-a"
noteId         = "note-17"
photoId        = "550e8400-e29b-41d4-a716-446655440000"
relativePath   = "note_photos/550e8400-e29b-41d4-a716-446655440000.jpg"
status         = "READY"
```

Lần sau, app kiểm tra record của `note-17`, tạo lại `File(context.filesDir, relativePath)` một cách có kiểm soát và xác nhận file có thể đọc. **Không đoán một path mới từ thời gian chụp**. Không lấy trực tiếp path tùy ý từ input bên ngoài rồi cho phép truy cập bất kỳ file nào trong sandbox.

## 2. CameraX hoạt động theo use case và lifecycle

CameraX là thư viện Jetpack giúp triển khai camera trên nhiều thiết bị Android mà không phải tự xử lý toàn bộ camera session thấp cấp. Kiến trúc cơ bản có các use case:

| Use case / thành phần | Chức năng | Có cần trong bài? |
| --- | --- | --- |
| `Preview` | Luồng khung hình để người dùng ngắm trước khi chụp. | Có, thông qua `PreviewView` và CameraController. |
| `ImageCapture` | Chụp ảnh tĩnh và lưu ảnh qua `OutputFileOptions`. | Có. |
| `ImageAnalysis` | Cho app phân tích frame (quét QR/ML). | Không; không bật nếu chỉ cần chụp ảnh. |
| `VideoCapture` | Ghi video. | Không; không xin quyền microphone chỉ vì chụp ảnh tĩnh. |
| `PreviewView` | Android View hiển thị preview, tích hợp vào Compose qua `AndroidView`. | Có. |
| `LifecycleCameraController` | Quản lý phần lớn thiết lập camera và use case theo lifecycle. | Có; đơn giản hơn `ProcessCameraProvider` cho ví dụ này. |

`LifecycleCameraController` giảm lượng code mở camera; `bindToLifecycle(lifecycleOwner)` làm camera đi theo trạng thái của Activity/Fragment/Compose owner. Điều này khác việc mở camera trong một coroutine không gắn lifecycle rồi quên đóng khi màn hình bị hủy.

```mermaid
flowchart TD
    User["Người dùng nhấn Chụp"] --> Perm{"Đã cấp CAMERA?"}
    Perm -->|Chưa| Req["Hỏi quyền trong ngữ cảnh"]
    Req -->|Từ chối| Fall["Giải thích + chọn ảnh có sẵn"]
    Req -->|Cho phép| Preview
    Perm -->|Có| Preview["CameraX PreviewView + LifecycleCameraController"]
    Preview --> NewId["Repository tạo photoId + Room PENDING"]
    NewId --> Stage["ImageCapture lưu file .partial"]
    Stage --> Result{"onImageSaved?"}
    Result -->|Lỗi| Failed["Room FAILED, dọn staging"]
    Result -->|Thành công| Rename["Đổi .partial thành .jpg"]
    Rename --> Ready["Room READY, relativePath cố định"]
    Ready --> Flow["Room Flow → ViewModel → Compose"]
    Flow --> Open["Mở lại sau process death: resolve + verify"]
```

**Lưu ý về lifecycle:** callback chụp có thể tới sau khi người dùng rời màn; callback cần gắn với **`photoId` và `noteId` đã được xác nhận trước lúc chụp**, không lấy biến mutable “ghi chú đang chọn” khi callback trả về. Nếu Activity/VM bị hủy giữa chừng, khôi phục từ trạng thái Room/tệp ở lần mở sau.

### 2.1. CameraController hay CameraProvider?

- **`LifecycleCameraController`:** cấu hình preview/chụp nhanh, tự xử lý nhiều chi tiết về focus/rotation; phù hợp chức năng đính kèm ảnh thông thường.
- **`ProcessCameraProvider`:** phù hợp khi cần kết hợp use case chi tiết, xử lý frame, kiểm soát pipeline/thiết bị đặc biệt. Khi đó phải bind `Preview`, `ImageCapture` vào lifecycle đúng cách và set surface provider.

Trong cả hai trường hợp, điểm lưu bền vững **không thay đổi**: CameraX nhận một đầu ra (file/MediaStore) và app lưu metadata/photo ID ở repository/Room.

## 3. Khai báo dependency, quyền CAMERA và thiết bị không có camera

### 3.1. Dependency dùng cùng phiên bản CameraX

Ví dụ trong `app/build.gradle.kts`:

```kotlin
// Mẫu: thay <camerax-version> bằng phiên bản CameraX
// được chọn từ version catalog của chính dự án.
dependencies {
    implementation("androidx.camera:camera-core:<camerax-version>")
    implementation("androidx.camera:camera-camera2:<camerax-version>")
    implementation("androidx.camera:camera-lifecycle:<camerax-version>")
    implementation("androidx.camera:camera-view:<camerax-version>")

    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:<compatible-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<compatible-version>")
    implementation("androidx.activity:activity-compose:<compatible-version>")
    implementation("androidx.room:room-runtime:<room-version>")
    // KSP/KAPT Room compiler cần cấu hình tương ứng.
}
```

Các chuỗi trong dấu `<...>` là **placeholder**, không phải dependency hoàn chỉnh để copy chạy nguyên văn. Dự án thật nên dùng Gradle Version Catalog và phiên bản tương thích của CameraX/AndroidX Lifecycle/Compose/Room, cùng annotation processing/DI thích hợp. Không nhất thiết phải thêm CameraX video, ML analysis hoặc quyền microphone cho chức năng chụp ảnh tĩnh.

### 3.2. Manifest chỉ xin đúng quyền cần thiết

```xml
<!-- Phần manifest minh họa, ghép vào file hiện hữu. -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />

    <!-- Cho phép cài trên thiết bị không có camera,
         nhưng phải có UI thay thế. -->
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <application>
        <!-- MainActivity và các component app hiện hữu. -->
    </application>
</manifest>
```

- **`CAMERA`:** cần khi ứng dụng trực tiếp mở camera bằng CameraX; đây là dangerous/runtime permission, không thể coi khai báo manifest là đã được cấp.
- **Không cần `WRITE_EXTERNAL_STORAGE` hay `READ_MEDIA_IMAGES` chỉ để CameraX lưu file trong `filesDir` của chính app.**
- Với ảnh **do app tạo vào MediaStore**, Android 10+ nhìn chung không yêu cầu storage permission để truy cập/chỉnh sửa media do app sở hữu; Android 9 trở xuống có quy tắc khác khi muốn ghi vào thư viện public.
- Nếu app chỉ muốn cho người dùng **chọn ảnh có sẵn** bằng system Photo Picker, không cần xin quyền đọc toàn thư viện. Không xin `READ_MEDIA_IMAGES` như một “tiện tay” nếu dùng Photo Picker.
- `android:required="false"` giúp tránh mặc định chặn thiết bị không có camera khỏi Play Store; app phải hiện lựa chọn nhập ảnh/ghi chú văn bản khi phần cứng không hỗ trợ.

### 3.3. Yêu cầu permission theo hành động, có phương án từ chối

Quy trình hợp lý:

1. Người dùng mở “Đính kèm ảnh” và chọn **“Chụp ảnh”**.
2. App kiểm tra `ContextCompat.checkSelfPermission(CAMERA)`.
3. Nếu chưa có quyền, giải thích lý do theo ngữ cảnh rồi dùng **Activity Result API** `RequestPermission`.
4. Nếu được cấp, chỉ khi đó mới bind CameraX và hiện preview.
5. Nếu người dùng từ chối, vẫn cho **chọn ảnh có sẵn** hoặc dùng ghi chú không ảnh; không lặp dialog liên tục.
6. Nếu quyền bị thu hồi từ Settings trong khi app sống, cập nhật state/đóng camera đúng lúc và kiểm tra lại trong `onResume` hoặc khi người dùng thử chụp.
7. Nếu tùy chọn “Don’t ask again” hoặc hệ thống không hiện dialog, hướng dẫn mở Settings theo thao tác của người dùng; không mở Settings vô điều kiện.

Đối với Android mới, việc người dùng cấp quyền một lần có thể bị thu hồi khi không dùng lâu, hoặc theo chính sách bảo mật; **luôn kiểm tra quyền tại thời điểm sử dụng**, không tin một Boolean đã lưu vĩnh viễn trong DataStore.

## 4. Chọn nơi lưu ảnh: tại sao `filesDir` phù hợp với ảnh đính kèm riêng tư?

Trong ví dụ chính, ảnh được đính kèm với một ghi chú **chỉ thuộc tài khoản đã xác thực**, nên dùng:

```text
context.filesDir/
└── note_photos/
    ├── <photoId-1>.jpg           # Ảnh đã chụp và hoàn tất
    ├── <photoId-2>.jpg           # Ảnh hoàn tất khác
    └── <photoId-3>.partial       # Ảnh đang được CameraX ghi
```

Đây là **app-specific internal storage**: không cần storage permission và các app khác không tự đọc được đường dẫn nội bộ của ứng dụng. `.partial` thể hiện một lần chụp chưa hoàn tất, còn `.jpg` là file đích sau khi callback thành công và file được chuyển tên.

### 4.1. Quy ước tên và liên kết bền vững

Lưu trong Room **định danh và relative path**:

```text
photoId        = "550e8400-e29b-41d4-a716-446655440000"
noteId         = "note-17"
ownerAccountId = "account-a"
relativePath   = "note_photos/550e8400-e29b-41d4-a716-446655440000.jpg"
status         = "READY"
mimeType       = "image/jpeg"
```

Tại thời điểm hiển thị, repository dùng `photoId` đã kiểm tra để xây lại đường dẫn trong `context.filesDir`. Hàng Room là **liên kết logic** giữa note và ảnh; file thực là **payload hình ảnh**. Không lưu chỉ mỗi `Bitmap` hoặc đường dẫn hiện có trong biến ViewModel vì những thứ đó không được đảm bảo qua process death.

### 4.2. Các vị trí khác nhau có ý nghĩa khác nhau

| Khu vực | Tệp nằm ở đâu? | Khi nào chọn? | Điều cần thận trọng |
| --- | --- | --- | --- |
| `context.filesDir` | Sandbox nội bộ của app. | Ảnh đính kèm riêng tư, muốn giữ khi restart. | Mất khi app bị xóa dữ liệu/uninstall; cần backup/sync nếu muốn trên thiết bị khác. |
| `context.cacheDir` | Cache nội bộ. | Thumbnail có thể tạo lại, ảnh preview tạm. | Hệ thống có thể dọn; **không** đặt ảnh gốc duy nhất ở đây. |
| `context.getExternalFilesDir(...)` | Vùng riêng của app trên external storage. | Tệp app-owned dung lượng lớn, chấp nhận điều kiện external storage. | Có thể không sẵn sàng, bị xóa khi uninstall, không phải album public. |
| **MediaStore** | Bộ sưu tập ảnh chung do Android quản lý. | Người dùng muốn ảnh thấy trong Gallery hoặc chia sẻ công khai. | Lưu `content://` URI, kiểm tra item còn và quyền; user có thể xóa ảnh. |
| **SAF / OpenDocument** | Provider do người dùng chọn (Drive/Documents...). | Muốn tham chiếu **tài liệu người dùng chọn**. | Lưu URI và cấp quyền bền vững khi được phép; provider có thể xóa/di chuyển file. |

Đừng lấy `/sdcard/DCIM/...` hoặc `Environment.getExternalStorageDirectory()` làm absolute path để CameraX ghi như cách cũ trên thiết bị Android mới. **Scoped storage** hạn chế truy cập đường dẫn filesystem của media chung; dùng MediaStore/SAF theo mục đích.

### 4.3. “Đã có file” chưa đồng nghĩa “có thể đọc lâu dài”

File có thể:

- Bị người dùng xóa/clear app data, hoặc ảnh MediaStore bị xóa từ Gallery.
- Chỉ được lưu trong cache và bị dọn.
- Có size bằng 0 hoặc là JPEG chưa ghi hoàn tất do process bị kill.
- Được lưu vào vùng chưa được khôi phục sau backup hoặc thiếu quyền đọc URI.
- Thuộc tài khoản A nhưng UI đang ở tài khoản B; **không được** hiển thị dù file vật lý vẫn tồn tại.
- Có đường dẫn bị đổi khi app migration/schema upgrade; cần cơ chế mapping/migration.

Vì vậy record Room có **trạng thái và đường dẫn**; khi khôi phục phải **kiểm tra file, MIME/format và owner**, không chỉ parse một chuỗi thành `Uri`.

## 5. Thiết kế Room: metadata ảnh tồn tại độc lập với Activity

### 5.1. Entity và trạng thái rõ ràng

```kotlin
// data/local/NotePhotoEntity.kt
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "note_photos",
    indices = [
        Index(value = ["ownerAccountId", "noteId"])
    ]
)
data class NotePhotoEntity(
    @PrimaryKey val photoId: String,
    val ownerAccountId: String,
    val noteId: String,
    val relativePath: String,
    val mimeType: String = "image/jpeg",
    val state: String = "PENDING",
    val createdAtMillis: Long
)
```

Trong mô hình này:

| `state` | Ý nghĩa | Cách UI xử lý |
| --- | --- | --- |
| `PENDING` | Đã tạo record nhưng CameraX chưa hoàn tất chuyển file thành ảnh cuối. | Hiển thị “Đang chụp/lưu ảnh”, không coi là ảnh có thể upload. |
| `READY` | File hoàn tất, metadata đã được đánh dấu sẵn sàng. | Đọc lại file và hiển thị thumbnail nếu vẫn tồn tại. |
| `FAILED` | Chụp lỗi hoặc bị gián đoạn, không có ảnh hoàn tất đáng tin cậy. | Cho thử lại, có thể dọn staging sau khi chắc không có capture còn chạy. |
| `MISSING` | Room từng liên kết đến ảnh nhưng file hiện không còn đọc được. | Hiển thị placeholder và hành động khôi phục/đính kèm lại. |

`PENDING` và `READY` không phải trạng thái sync lên server. Nếu app đồng bộ ảnh, cần thêm metadata riêng như `uploadState`, `remoteId`, checksum/server ACK, tránh coi ảnh đã lưu trên thiết bị là đã upload.

### 5.2. DAO phân vùng theo tài khoản và ghi chú

```kotlin
// data/local/NotePhotoDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotePhotoDao {
    @Insert
    suspend fun insert(photo: NotePhotoEntity)

    @Query(
        "SELECT * FROM note_photos " +
            "WHERE photoId = :id LIMIT 1"
    )
    suspend fun findById(id: String): NotePhotoEntity?

    @Query(
        "SELECT * FROM note_photos " +
            "WHERE ownerAccountId = :owner AND noteId = :noteId " +
            "ORDER BY createdAtMillis, photoId"
    )
    fun observeForNote(
        owner: String,
        noteId: String
    ): Flow<List<NotePhotoEntity>>

    @Query(
        "UPDATE note_photos SET state = :newState " +
            "WHERE photoId = :id"
    )
    suspend fun setState(
        id: String,
        newState: String
    ): Int

    @Query("SELECT * FROM note_photos WHERE state = 'PENDING'")
    suspend fun findPending(): List<NotePhotoEntity>

    @Query("SELECT * FROM note_photos WHERE state = 'READY'")
    suspend fun findReady(): List<NotePhotoEntity>
}
```

Hàm `observeForNote(owner, noteId)` **không** truy vấn ảnh của mọi tài khoản rồi để Compose tự lọc. Trong ứng dụng đa tài khoản, phải xác minh `owner` là danh tính đã xác thực, và note thực thuộc owner đó; trường owner trên client không thay thế authorization của backend.

### 5.3. Database minh họa

```kotlin
// data/local/PhotoDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NotePhotoEntity::class],
    version = 1,
    exportSchema = true
)
abstract class PhotoDatabase : RoomDatabase() {
    abstract fun notePhotoDao(): NotePhotoDao
}
```

Đây là **database demo độc lập** để bài tự chứa. Một ứng dụng đã có `NotesDatabase` thường tích hợp `NotePhotoEntity` vào database chính, có thể dùng foreign key phù hợp để liên kết `noteId/ownerAccountId` và xử lý cascade theo chính sách sản phẩm. Khi thay schema, bắt buộc có **Room migration và test nâng cấp**, không dùng destructive fallback rồi xóa ảnh của người dùng.

### 5.4. Vì sao ghi PENDING trước khi gọi CameraX?

Các thao tác sau **không có transaction chung**:

- Tạo JPEG trên filesystem.
- Ghi một record vào Room.
- Callback của CameraX.
- Thay state của ViewModel/Compose.

Nếu **chụp file trước rồi mới tạo record**, app chết giữa hai bước sẽ để lại một file “mồ côi” không biết thuộc note nào. Nếu **ghi record trước**, sau crash vẫn biết đã có một `photoId` với dự định liên kết tới `note-17`, có thể đối soát.

Quy trình bài dùng:

```text
(1) Tạo UUID photoId, ghi Room PENDING
(2) CameraX lưu note_photos/<id>.partial
(3) onImageSaved: file .partial đã lưu
(4) Đổi tên file sang <id>.jpg (cùng thư mục)
(5) Ghi Room READY
(6) Quan sát Room Flow → hiển thị ảnh có file thật

Nếu process chết:
  - Trước (1): chưa tạo attachment.
  - Sau (1), trước (4): PENDING; chỉ có file .partial/không file.
  - Sau (4), trước (5): PENDING nhưng file .jpg tồn tại.
  - Sau (5): READY + file .jpg.
```

Khi khởi động lại, `reconcile()` có thể đánh dấu **READY nếu đã có final file hợp lệ** hoặc **FAILED nếu không có final file**. Một file `.partial` chưa được CameraX xác nhận **không tự được coi là ảnh đã lưu**. Hệ thống có thể đánh rơi một lần chụp dang dở; người dùng chụp lại, nhưng **không nhầm dữ liệu chưa hoàn tất thành ảnh tốt**.

## 6. Kho tệp an toàn: tạo tên từ UUID, không tin path tự do

Tạo một helper giữ trách nhiệm duy nhất là chọn file trong thư mục do ứng dụng kiểm soát.

```kotlin
// data/files/PhotoFileStore.kt
import android.content.Context
import java.io.File
import java.util.UUID

class PhotoFileStore(context: Context) {
    private val root = File(
        context.applicationContext.filesDir,
        "note_photos"
    )

    private fun checkedId(id: String): String {
        val normalized = UUID.fromString(id).toString()
        require(normalized == id) {
            "photoId không hợp lệ"
        }
        return normalized
    }

    fun relativePath(id: String): String =
        "note_photos/${checkedId(id)}.jpg"

    fun stagedFile(id: String): File =
        File(root, "${checkedId(id)}.partial")

    fun completedFile(id: String): File =
        File(root, "${checkedId(id)}.jpg")

    fun ensureDirectory() {
        if (!root.isDirectory && !root.mkdirs()) {
            error("Không tạo được thư mục lưu ảnh")
        }
    }
}
```

- `UUID` không chứa dấu slash hoặc đường dẫn lên cấp cha; helper chủ động tạo tên file thay vì ghép chuỗi path do người dùng cung cấp.
- Không ghi `filesDir`/đường dẫn tuyệt đối vào Room như một URI public. Room lưu `relativePath` để tham chiếu; helper tạo lại vị trí trong sandbox.
- `ensureDirectory()` phải chạy trong luồng I/O, **không** trong `@Composable` recomposition hay main-thread camera callback.
- `File.renameTo()` cần kiểm tra Boolean và nên đặt staging/final trong **cùng filesystem**. Một rename thành công không có nghĩa Room đã commit; đó là lý do cần reconciliation.
- Khi cần kiểm tra file thực sự là JPEG, ứng dụng nên giải mã/kiểm tra header một cách có giới hạn tài nguyên. Chỉ kiểm tra `File.length() > 0` là điều kiện tối thiểu, **không chứng minh tệp không hỏng**.

## 7. Repository: từ capture ticket đến ảnh READY

Một thao tác chụp ảnh gồm phần **chuẩn bị ghi Room** (có thể suspend), phần **CameraX ghi file** (callback), rồi phần **hoàn tất file + Room** (có thể suspend). Không gọi Room trong thân `@Composable` một cách trực tiếp hoặc block main thread để đợi transaction.

### 7.1. Ticket gắn chặt với ảnh và note gốc

```kotlin
// data/photo/CaptureTicket.kt
import java.io.File

data class CaptureTicket(
    val photoId: String,
    val stagingFile: File
)
```

`CaptureTicket` chỉ tồn tại trong luồng gọi CameraX; **không lưu `File` vào Bundle hoặc SavedStateHandle**. Giá trị bền vững đã nằm trong Room. Ticket có ID giúp callback không nhìn lại biến “note đang được chọn” sau khi tài khoản/điều hướng đổi.

### 7.2. Triển khai repository có thể khôi phục

```kotlin
// data/photo/PhotoRepository.kt
import java.io.File
import java.io.IOException
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext

class PhotoRepository(
    private val dao: NotePhotoDao,
    private val files: PhotoFileStore
) {
    fun observeForNote(
        owner: String,
        noteId: String
    ): Flow<List<NotePhotoEntity>> =
        dao.observeForNote(owner, noteId)

    suspend fun prepareCapture(
        owner: String,
        noteId: String
    ): CaptureTicket = withContext(Dispatchers.IO) {
        require(owner.isNotBlank() && noteId.isNotBlank())

        // Ứng dụng thật phải xác minh note thuộc owner.
        files.ensureDirectory()
        val id = UUID.randomUUID().toString()

        val row = NotePhotoEntity(
            photoId = id,
            ownerAccountId = owner,
            noteId = noteId,
            relativePath = files.relativePath(id),
            state = "PENDING",
            createdAtMillis = System.currentTimeMillis()
        )

        // PENDING commit TRƯỚC khi CameraX ghi file.
        dao.insert(row)
        CaptureTicket(id, files.stagedFile(id))
    }

    suspend fun finishCapture(id: String): Boolean =
        withContext(Dispatchers.IO) {
            val row = dao.findById(id)
                ?: return@withContext false

            if (row.state == "READY") {
                val done = files.completedFile(id)
                return@withContext done.isFile &&
                    done.length() > 0L
            }
            if (row.state != "PENDING") {
                return@withContext false
            }

            val staged = files.stagedFile(id)
            val target = files.completedFile(id)

            // Không ghi đè ảnh hoàn tất trước đó.
            if (target.exists()) {
                // Có thể là lần finalize trước đã rename thành
                // công nhưng Room update bị gián đoạn.
                return@withContext if (
                    target.isFile && target.length() > 0L
                ) {
                    dao.setState(id, "READY")
                    true
                } else {
                    throw IOException("File ảnh hoàn tất không hợp lệ")
                }
            }

            if (!staged.isFile || staged.length() == 0L) {
                dao.setState(id, "FAILED")
                return@withContext false
            }

            // Đổi tên trong cùng thư mục/file system.
            if (!staged.renameTo(target)) {
                throw IOException("Không hoàn tất file ảnh")
            }

            // Nếu process chết ở đây, target đã tồn tại
            // nhưng Room vẫn PENDING; startup recovery sẽ sửa.
            dao.setState(id, "READY")
            true
        }

    suspend fun failCapture(id: String) {
        withContext(Dispatchers.IO) {
            val row = dao.findById(id)
                ?: return@withContext
            if (row.state == "PENDING") {
                files.stagedFile(id).delete()
                dao.setState(id, "FAILED")
            }
        }
    }

    suspend fun readableFile(
        owner: String,
        noteId: String,
        id: String
    ): File? = withContext(Dispatchers.IO) {
        val row = dao.findById(id)
            ?: return@withContext null

        if (
            row.ownerAccountId != owner ||
            row.noteId != noteId ||
            row.state != "READY" ||
            row.relativePath != files.relativePath(id)
        ) {
            return@withContext null
        }

        val file = files.completedFile(id)
        if (
            file.isFile &&
            file.canRead() &&
            file.length() > 0L
        ) file else null
    }
}
```

**Điểm quyết định:** `readableFile(owner, noteId, id)` phải có **đủ owner và noteId**. Không dùng `getPhoto(photoId)` rồi hiển thị mọi ảnh có ID trong database toàn app, đặc biệt khi người dùng chuyển từ tài khoản A sang B. Trong sản phẩm thực, tầng ViewModel/repository phải lấy `owner` từ phiên đã xác thực, không nhận một chuỗi do khách bên ngoài tự sửa để vượt quyền.

**Ranh giới transaction:** rename file và `dao.setState()` **không nguyên tử như một Room transaction**. Thiết kế này chấp nhận “PENDING + final file đã tồn tại” là trạng thái có thể phục hồi. Nếu cập nhật Room lỗi sau rename, **không nên xóa vội final file**: nó có thể là ảnh người dùng đã chụp thành công và lần khởi động tới có thể hoàn tất metadata.

**Giới hạn cố ý:** mã chỉ xác minh file có kích thước lớn hơn 0, chưa giải mã và xác nhận toàn bộ JPEG. Bản production cần kiểm tra định dạng/an toàn khi đọc, giới hạn kích thước, xử lý `IOException`/`OutOfMemoryError` trong pipeline ảnh, EXIF rotation và quy tắc xóa. Ngoài ra, `finishCapture()` không thay thế việc bảo vệ hai lần chụp đồng thời cùng ID: repository tạo UUID một lần và UI ngăn double-click, còn lỗi đồng thời cao hơn cần được tuần tự hóa thích hợp.

### 7.3. Phân biệt lỗi của CameraX và lỗi finalize

| Thời điểm lỗi | File có thể ở đâu? | Room nên làm gì? |
| --- | --- | --- |
| Permission bị từ chối trước prepare | Không có capture ticket. | Không tạo record giả. |
| `prepareCapture` không ghi được DB | Không nên gọi CameraX. | Báo lỗi tạo đính kèm, giữ ghi chú văn bản. |
| `ImageCapture.onError` | Có thể có file `.partial`. | Dọn staging nếu không còn camera ghi, đánh dấu FAILED. |
| `onImageSaved` thành công, rename thất bại | File `.partial` có thể còn. | Giữ PENDING/retry finalize hoặc báo lỗi; không nói READY. |
| Rename thành công, Room update thất bại | File `.jpg` tồn tại, Room còn PENDING. | Không xóa final; startup reconcile sửa READY. |
| App chết trước khi CameraX trả callback | Có thể có file `.partial` chưa hoàn chỉnh. | Lần khởi động sau đánh dấu FAILED/cho chụp lại. |
| Room READY nhưng file bị xóa ngoài ý muốn | Không còn final file. | Đánh dấu MISSING, giữ metadata để có cách khôi phục. |

**Không tự động retry CameraX vô hạn:** người dùng phải chủ động chụp lại khi một lần chụp chưa hoàn tất. WorkManager không thể mở camera ngầm sau process death để “chụp bù” từ một trạng thái PENDING.

## 8. ViewModel phối hợp CameraX callback mà không giữ camera trong UI state

ViewModel giữ state nghiệp vụ và gọi repository; **CameraController/PreviewView** là tài nguyên gắn màn hình và lifecycle, nên được tạo ở UI route. ViewModel không giữ tham chiếu Activity, camera session hoặc `PreviewView`.

### 8.1. ViewModel bọc các thao tác suspend

```kotlin
// ui/PhotoCaptureViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class PhotoCaptureViewModel(
    private val repository: PhotoRepository,
    private val startup: PhotoInitializationCoordinator
) : ViewModel() {
    private val _message =
        MutableStateFlow<String?>(null)
    val message: StateFlow<String?> =
        _message.asStateFlow()

    fun photosFor(
        owner: String,
        noteId: String
    ) = repository.observeForNote(owner, noteId)

    suspend fun prepare(
        owner: String,
        noteId: String
    ): CaptureTicket {
        // Reconciliation phải xong trước khi tạo PENDING mới.
        startup.ensureReady()
        return repository.prepareCapture(owner, noteId)
    }

    fun onImageSaved(id: String) {
        viewModelScope.launch {
            try {
                val ready = repository.finishCapture(id)
                _message.value = if (ready) {
                    "Ảnh đã lưu trên thiết bị"
                } else {
                    "Ảnh chưa hoàn tất; hãy thử lại"
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                // Không đánh dấu FAILED ở đây nếu rename
                // có thể đã thành công trước lỗi Room.
                _message.value =
                    "Chưa xác nhận được ảnh, sẽ đối soát khi mở lại"
            }
        }
    }

    fun onImageError(id: String) {
        viewModelScope.launch {
            repository.failCapture(id)
            _message.value =
                "Không chụp được ảnh; hãy thử lại"
        }
    }

    fun onPrepareError() {
        _message.value =
            "Không chuẩn bị được nơi lưu ảnh"
    }
}
```

Trong ứng dụng thật, `PhotoCaptureViewModel` cần được tạo bằng **ViewModel factory hoặc Hilt** để nhận repository. Đây không phải constructor mặc định mà `viewModel()` tự cung cấp mọi dependency. App cần state lỗi/trạng thái gửi tốt hơn chuỗi message đơn giản, dùng string resources khi đa ngôn ngữ.

Một lưu ý: `viewModelScope` có thể bị hủy khi người dùng rời navigation destination. Nếu callback từ CameraX tới sau đó, thao tác finalize không còn được thực hiện qua ViewModel đã bị hủy. **Room PENDING và staging file** phải đủ cho recovery hoặc ứng dụng có thể chuyển finalize ngắn sang application-scoped coordinator được quản lý đúng cách. Không giữ ViewModel cũ trong singleton để cố kéo dài vòng đời.

### 8.2. Vì sao không đặt Bitmap vào ViewModel?

`ImageCapture` có API trả ảnh trong bộ nhớ để xử lý khác, nhưng yêu cầu bài này là **ảnh file đính kèm có thể phục hồi**. Với ảnh lớn, giữ `Bitmap` hoặc `ImageProxy` lâu trong ViewModel:

- Tốn bộ nhớ và dễ gặp out-of-memory.
- Không tồn tại sau process death.
- Dễ quên đóng `ImageProxy` với API in-memory, khiến pipeline camera bị kẹt.
- Không giải quyết liên kết note ↔ ảnh trong Room.

Hãy dùng `ImageCapture.OutputFileOptions` ghi thẳng ra file và chỉ lưu metadata/tên tương đối trong Room.

## 9. Màn CameraX trên Jetpack Compose: xin quyền, preview rồi chụp vào staging

Đoạn sau ghép `LifecycleCameraController`, `PreviewView` và `ImageCapture` vào một route Compose. Nó là **mẫu tích hợp**: class ViewModel/repository từ các mục trước cần được khởi tạo qua DI, và ứng dụng cần có màn điều hướng chọn note đang được xác thực.

### 9.1. Quy tắc vòng đời

- Tạo camera controller bằng `remember` trong Composable, **không** tạo controller mới sau mọi recomposition.
- Chỉ bind sau khi `CAMERA` thực sự được cấp; bind vào `LocalLifecycleOwner.current`.
- Gọi `unbind()` khi route rời composition hoặc quyền bị thu hồi.
- Xin quyền bằng `rememberLauncherForActivityResult(RequestPermission())` **khi người dùng nhấn nút**.
- `PreviewView` là Android View; dùng `AndroidView` để tích hợp vào Compose.
- Callback của `takePicture` được chuyển sang repository thông qua `photoId` đã tạo trước; không trực tiếp gọi Room blocking trong callback.

### 9.2. Route minh họa có thể ghép vào app

```kotlin
// ui/CameraCaptureRoute.kt
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.view.CameraController
import androidx.camera.view.LifecycleCameraController
import androidx.camera.view.PreviewView
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

private fun hasCameraPermission(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED

@Composable
fun CameraCaptureRoute(
    ownerAccountId: String,
    noteId: String,
    viewModel: PhotoCaptureViewModel
) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val scope = rememberCoroutineScope()

    val hasHardware = remember(context) {
        context.packageManager.hasSystemFeature(
            PackageManager.FEATURE_CAMERA_ANY
        )
    }
    var granted by remember {
        mutableStateOf(hasCameraPermission(context))
    }
    var busy by remember { mutableStateOf(false) }
    var cameraError by remember {
        mutableStateOf<String?>(null)
    }
    val message by viewModel.message.collectAsStateWithLifecycle()

    val askCamera = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { accepted ->
        granted = accepted
    }

    // Xem lại quyền khi người dùng trở về từ Settings.
    DisposableEffect(owner, context) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                granted = hasCameraPermission(context)
            }
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
        }
    }

    val controller = remember(context) {
        LifecycleCameraController(
            context.applicationContext
        ).apply {
            cameraSelector =
                CameraSelector.DEFAULT_BACK_CAMERA
            setEnabledUseCases(
                CameraController.IMAGE_CAPTURE
            )
        }
    }

    DisposableEffect(owner, controller, granted, hasHardware) {
        if (hasHardware && granted) {
            try {
                controller.bindToLifecycle(owner)
                cameraError = null
            } catch (notReady: IllegalStateException) {
                cameraError = "Camera chưa sẵn sàng"
            } catch (denied: SecurityException) {
                cameraError = "Không có quyền dùng camera"
            }
        }
        onDispose {
            controller.unbind()
        }
    }

    Column(modifier = Modifier.padding(16.dp)) {
        when {
            !hasHardware ->
                Text("Thiết bị không có camera phù hợp.")

            !granted -> {
                Text("Cần quyền Camera để chụp ảnh mới.")
                Button(
                    onClick = {
                        askCamera.launch(
                            Manifest.permission.CAMERA
                        )
                    }
                ) {
                    Text("Cho phép dùng camera")
                }
            }

            cameraError != null ->
                Text(cameraError ?: "Không mở được camera")

            else -> {
                AndroidView(
                    factory = { previewContext ->
                        PreviewView(previewContext).apply {
                            this.controller =
                                controller
                        }
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(320.dp)
                )

                Button(
                    enabled = !busy,
                    onClick = {
                        busy = true
                        scope.launch {
                            var pendingId: String? = null
                            try {
                                // Room PENDING được commit trước.
                                val ticket = viewModel.prepare(
                                    ownerAccountId,
                                    noteId
                                )
                                pendingId = ticket.photoId

                                val outputOptions =
                                    ImageCapture.OutputFileOptions
                                        .Builder(ticket.stagingFile)
                                        .build()

                                controller.takePicture(
                                    outputOptions,
                                    ContextCompat.getMainExecutor(
                                        context
                                    ),
                                    object :
                                        ImageCapture.OnImageSavedCallback {
                                        override fun onImageSaved(
                                            output:
                                                ImageCapture.OutputFileResults
                                        ) {
                                            busy = false
                                            viewModel.onImageSaved(
                                                ticket.photoId
                                            )
                                        }

                                        override fun onError(
                                            failure:
                                                ImageCaptureException
                                        ) {
                                            busy = false
                                            viewModel.onImageError(
                                                ticket.photoId
                                            )
                                        }
                                    }
                                )
                            } catch (cancelled:
                                CancellationException
                            ) {
                                // Nếu đã PENDING nhưng chưa gọi CameraX,
                                // startup reconciliation xử lý nếu
                                // route/process bị kết thúc.
                                throw cancelled
                            } catch (failure: Exception) {
                                busy = false
                                if (pendingId != null) {
                                    viewModel.onImageError(
                                        pendingId
                                    )
                                } else {
                                    viewModel.onPrepareError()
                                }
                            }
                        }
                    }
                ) {
                    Text(
                        if (busy) "Đang chụp..."
                        else "Chụp ảnh"
                    )
                }
            }
        }

        if (message != null) {
            Text(message ?: "")
        }

        // Có thể đặt nút "Chọn ảnh có sẵn" ở đây:
        // dùng Photo Picker hoặc SAF; không yêu cầu CAMERA.
    }
}
```

**Đọc luồng code:**

1. Khi chưa cấp quyền, route **không bind CameraX**, chỉ hiển thị nút yêu cầu.
2. Khi có quyền, controller được bind theo lifecycle và gắn vào `PreviewView`.
3. Nhấn “Chụp ảnh” → `viewModel.prepare()` tạo UUID + Room PENDING, trả file `.partial`.
4. `controller.takePicture(OutputFileOptions.Builder(stagingFile))` thực hiện capture bất đồng bộ.
5. `onImageSaved` chỉ báo CameraX đã ghi ảnh vào output; ViewModel mới gọi `finishCapture()` để rename và cập nhật Room READY.
6. `onError` đánh dấu lần chụp FAILED và dọn staging theo repository.
7. Khi `onDispose`, camera unbind, không giữ camera chạy khi màn đã rời.

**Hạn chế của ví dụ UI:** Button `busy` ngăn double-click ở màn hiện tại, nhưng khi màn bị hủy trước callback, state Compose và `viewModelScope` cũng có thể bị hủy. `PENDING` và file staging vẫn được xử lý khi khởi động lại, nhưng một lần chụp giữa chừng có thể phải **chụp lại**. Nếu app muốn bảo toàn kết quả sau khi user chuyển màn ngay lúc CameraX callback, cần tổ chức một **application-scoped finalize coordinator** phù hợp, không dùng singleton giữ Activity.

Trong production, nên bổ sung UI rationale, trạng thái bị từ chối vĩnh viễn (đi Settings nếu người dùng chọn), thông báo lỗi camera hardware, lựa chọn ống kính trước/sau khi thiết bị hỗ trợ, kiểm soát rotation, và lựa chọn nhập ảnh có sẵn. Không lặp dialog permission tự động trong `LaunchedEffect` khi người dùng vừa từ chối.

### 9.3. Vì sao dùng camera output file thay cho Bitmap?

`CameraController.takePicture(outputFileOptions, executor, callback)` lưu ảnh trực tiếp vào file và callback trên executor được chỉ định. Điều này giảm nguy cơ giữ một `Bitmap` gốc nhiều megapixel trong RAM. CameraX có API chụp thành `ImageProxy` trong bộ nhớ cho phân tích nhưng nếu dùng API đó phải đóng proxy đúng cách; bài này không cần.

**Không cần đưa ảnh JPEG vào Room BLOB.** Với ảnh có kích thước lớn, Room phù hợp cho metadata; nội dung file được lưu trong kho tệp và có liên kết để lấy lại. Chỉ dùng BLOB nếu đã đánh giá cụ thể kích thước, transaction, backup, hiệu năng và nhu cầu.

## 10. Khôi phục sau process death bằng Room + kiểm tra file

Sau khi process bị kill, `remember`, `viewModelScope` và camera controller cũ đều không còn. Điều duy nhất bài có thể dựa vào là **cặp dữ liệu Room + filesystem**.

### 10.1. Đối soát trạng thái khi khởi động mới

Bổ sung vào `PhotoRepository`:

```kotlin
// Đặt bên trong PhotoRepository.
// Chỉ gọi khi một process mới đã khởi tạo xong
// và CHẮC CHẮN không còn CameraX capture đang ghi.
suspend fun reconcileAfterProcessRestart() {
    withContext(Dispatchers.IO) {
        files.ensureDirectory()

        dao.findPending().forEach { row ->
            val finalFile = files.completedFile(
                row.photoId
            )
            if (
                finalFile.isFile &&
                finalFile.length() > 0L
            ) {
                // Rename xong trước crash,
                // Room chưa kịp ghi READY.
                dao.setState(row.photoId, "READY")
            } else {
                // File .partial không được CameraX xác
                // nhận hoàn tất, không dùng như ảnh tốt.
                files.stagedFile(row.photoId).delete()
                dao.setState(row.photoId, "FAILED")
            }
        }

        dao.findReady().forEach { row ->
            val expected = files.relativePath(row.photoId)
            val target = files.completedFile(
                row.photoId
            )
            if (
                row.relativePath != expected ||
                !target.isFile ||
                !target.canRead() ||
                target.length() <= 0L
            ) {
                dao.setState(row.photoId, "MISSING")
            }
        }
    }
}
```

**Điều kiện tiền đề quan trọng:** Chỉ chạy reconciliation ở **đầu một process mới** hoặc khi có cơ chế biết chắc **không có capture đang chạy**. Nếu chạy `reconcileAfterProcessRestart()` mỗi lần màn recomposition, hàm có thể thấy một record PENDING đang được CameraX ghi và xóa file `.partial` **ngay giữa lúc chụp**. Với app nhiều process, phải có khóa/lease bền vững hoặc cơ chế điều phối chặt hơn để biết process khác có đang ghi.

Đối soát này không xác thực nội dung JPEG toàn diện; production có thể dùng một bước **decode/validate có kiểm soát**, kiểm tra EXIF và kích thước để phát hiện file bị cắt cụt trước khi đánh dấu READY.

### 10.2. Bốn crash point phải hiểu đúng

| Process kết thúc ở đâu? | Room | Filesystem | Sau khi mở lại |
| --- | --- | --- | --- |
| Trước `prepareCapture` commit | Không có row | Không file | Không có attachment. |
| Sau `prepareCapture`, khi CameraX đang ghi | `PENDING` | `.partial` hoặc không file | Đánh dấu `FAILED`, dọn staging, mời chụp lại. |
| Sau rename `.partial → .jpg`, trước Room READY | `PENDING` | `.jpg` hoàn tất | **Reconcile → READY**; không mất link. |
| Sau Room READY | `READY` | `.jpg` hoàn tất | Đọc lại qua `photoId/relativePath` và hiển thị. |
| File bị xóa sau READY | `READY` | Không có `.jpg` | **Reconcile → MISSING**; hiện placeholder và lựa chọn khôi phục. |

Đây là điểm cốt lõi của “liên kết tệp có thể phục hồi”: có thể khôi phục **bằng thông tin bền vững** thay vì phục hồi một Bitmap đã biến mất. Nhưng đừng khẳng định một ảnh đang chụp khi bị kill có thể tự hoàn tất, và đừng để người dùng tưởng `MISSING` là đã được đồng bộ lên đám mây.

### 10.3. Khởi tạo repository theo đúng vòng đời ứng dụng

Một coordinator đặt trong **application scope** dùng `Mutex` để các caller không bắt đầu tạo ảnh mới trước khi đối soát sau process restart hoàn tất:

```kotlin
// data/photo/PhotoInitializationCoordinator.kt
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class PhotoInitializationCoordinator(
    private val repository: PhotoRepository
) {
    private val lock = Mutex()
    private var initialized = false

    suspend fun ensureReady() {
        lock.withLock {
            if (!initialized) {
                repository.reconcileAfterProcessRestart()
                initialized = true
            }
        }
    }
}
```

Phải dùng **một instance coordinator được DI quản lý trong process**, và **mọi đường tạo ảnh mới** phải gọi `ensureReady()` trước khi tạo record `PENDING`. Ví dụ `PhotoCaptureViewModel.prepare()` ở mục 8 đã gọi bước này. Khi mở lại màn hình xem ảnh (không chụp), ViewModel/route cũng cần gọi `ensureReady()` trước khi tin dữ liệu ảnh cũ là `READY`.

Không tạo một coroutine khởi động rồi đồng thời cho UI chụp ảnh ngay trước khi coroutine dọn `PENDING`: làm vậy có thể xóa staging file **đang được CameraX ghi**. Nếu app chạy nhiều process, `Mutex` trong RAM của một process **không đủ**, phải có cơ chế điều phối liên tiến trình hoặc tránh camera capture từ nhiều process. Không block `Application.onCreate()` bằng `runBlocking` để chờ quét hàng nghìn tệp; coordinator được gọi từ một suspend boundary phù hợp, có trạng thái loading/lỗi cho UI.

**Không phải mọi thay đổi cấu hình đều là process death.** Khi xoay màn mà ViewModel còn sống hoặc CameraX đang được bind lại, không được chạy routine “xóa mọi PENDING” chỉ vì Activity mới xuất hiện.

### 10.4. Tình huống ghi chú mở lại trên thiết bị khác

Nếu NotePocket dùng Room **offline** trên điện thoại A và người dùng đăng nhập trên điện thoại B, một `relativePath` trỏ tới `filesDir` của điện thoại A **không thể** dùng trên B. Phải upload ảnh qua một pipeline riêng, lưu `remoteMediaId` và endpoint được phép truy cập, rồi download/cache ảnh cho B. Đường dẫn local chỉ hợp lệ **trong một cài đặt ứng dụng**.

Không đồng bộ chuỗi `/data/user/0/.../note_photos/...` qua backend rồi giả định server hoặc thiết bị khác sẽ mở được. Metadata sync nên có **owner/noteId/photoId, remoteMediaId, revision và trạng thái upload** phù hợp.

## 11. Hai phương án khác: MediaStore cho ảnh công khai, SAF cho ảnh người dùng chọn

`filesDir` là lựa chọn chính cho attachment riêng tư. Nhưng không phải sản phẩm nào cũng muốn ảnh ẩn khỏi thư viện. Nếu yêu cầu **“ảnh chụp phải xuất hiện trong Photos/Gallery”**, hãy dùng **MediaStore** thay vì tự ghi một đường dẫn `/sdcard/DCIM/...`.

### 11.1. Chụp trực tiếp vào MediaStore với content URI

Trên Android 10 (API 29)+, đối với **ảnh do chính app tạo trong MediaStore**, ứng dụng thông thường không cần quyền storage để lưu và truy cập media của mình. Vẫn cần `CAMERA` nếu CameraX trực tiếp mở camera.

```kotlin
// Ví dụ thay outputFileOptions của route CameraX khi
// sản phẩm CHỌN lưu ảnh vào thư viện công khai.
import android.content.ContentValues
import android.content.Context
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.camera.core.ImageCapture

fun mediaStoreOutputOptions(
    context: Context,
    photoId: String
): ImageCapture.OutputFileOptions {
    val values = ContentValues().apply {
        put(
            MediaStore.MediaColumns.DISPLAY_NAME,
            "notepocket_$photoId.jpg"
        )
        put(
            MediaStore.MediaColumns.MIME_TYPE,
            "image/jpeg"
        )

        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.Q
        ) {
            put(
                MediaStore.Images.Media.RELATIVE_PATH,
                Environment.DIRECTORY_PICTURES +
                    "/NotePocket"
            )
        }
    }

    return ImageCapture.OutputFileOptions.Builder(
        context.contentResolver,
        MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
        values
    ).build()
}
```

Khi gọi CameraX:

```kotlin
// Đoạn chụp rút gọn: controller/callback
// đã được bind với camera lifecycle.
val options = mediaStoreOutputOptions(context, photoId)

controller.takePicture(
    options,
    ContextCompat.getMainExecutor(context),
    object : ImageCapture.OnImageSavedCallback {
        override fun onImageSaved(
            output: ImageCapture.OutputFileResults
        ) {
            val uri = output.savedUri
            if (uri != null) {
                // Chuyển URI sang repository để lưu vào Room
                // cùng ownerAccountId, noteId và photoId.
                viewModel.onMediaStorePhotoSaved(
                    photoId,
                    uri.toString()
                )
            } else {
                viewModel.onMediaStorePhotoLinkMissing(photoId)
            }
        }

        override fun onError(
            exception: ImageCaptureException
        ) {
            viewModel.onMediaStorePhotoCaptureError(photoId)
        }
    }
)
```

**Ba phương thức `onMediaStorePhoto...` ở đây là những điểm tích hợp phải bổ sung vào ViewModel/repository nếu app chọn chiến lược MediaStore, không phải API có sẵn của `PhotoCaptureViewModel` ở mục 8.** Đoạn này là **phương án thay thế**, không được ghép chung với `finishCapture()` của staging-file demo mà không đổi schema.

Với MediaStore, Room cần lưu **`storageKind = "MEDIA_STORE"` và `uriString = "content://..."`** thay cho đường dẫn tương đối app-private; repository mở bằng `ContentResolver.openInputStream(uri)` để kiểm tra tồn tại. `OutputFileResults.savedUri` là kết quả có thể null theo đích output, nên phải xử lý null; **đừng đoán URI từ `DISPLAY_NAME`** vì tên không phải khóa duy nhất.

Trên Android 9 (API 28) trở xuống, nếu app muốn ghi vào **thư viện ảnh public** có thể cần `WRITE_EXTERNAL_STORAGE` với `android:maxSdkVersion="28"` và luồng xin permission phù hợp; hoặc giữ thiết kế `filesDir` cho phiên bản cũ để không mở rộng quyền không cần thiết. Trên Android 10+, quyền storage không cần cho ảnh **app sở hữu** trong MediaStore như ví dụ. Nếu muốn chỉnh/xóa ảnh **không thuộc app**, còn có yêu cầu quyền hoặc yêu cầu người dùng xác nhận phù hợp theo Android version.

### 11.2. Tại sao content URI có thể phục hồi nhưng không phải “quyền vĩnh viễn”?

`content://` là một tham chiếu tới tài nguyên do một `ContentProvider` quản lý. Nó tồn tại trong Room dưới dạng chuỗi, nhưng:

- User có thể xóa ảnh khỏi Gallery; URI trở thành không đọc được.
- Item có thể bị dời/thay đổi ở provider và quyền bị thu hồi.
- Sau khi uninstall/reinstall, media public có thể còn nhưng DB app và quan hệ ownership có thể mất.
- URI do **app tự tạo trong MediaStore** khác URI **app nhận từ ứng dụng khác**; quyền truy cập khác nhau.
- Không lấy URI từ một account khác và hiển thị cho B khi người dùng đăng nhập B.

Ứng dụng nên bắt `FileNotFoundException`/`SecurityException` khi mở stream, đổi trạng thái sang MISSING hoặc yêu cầu người dùng chọn lại. Không gọi `Uri.parse(...)` thành công là bằng chứng tệp thực tồn tại.

### 11.3. SAF: nhập ảnh có sẵn và giữ quyền đọc qua restart

Nếu người dùng chọn **tài liệu có sẵn** từ `ACTION_OPEN_DOCUMENT`, app có thể nhận `content://` và giữ quyền đọc bền vững nếu provider cấp persistable grant:

```kotlin
// Phần bên trong @Composable route, với callback
// lưu URI + owner/noteId vào repository được tiêm.
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text

val context = LocalContext.current

val openDocument = rememberLauncherForActivityResult(
    ActivityResultContracts.OpenDocument()
) { uri ->
    if (uri != null) {
        try {
            context.contentResolver
                .takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            // Room cần lưu URI string và storageKind=SAF,
            // có kiểm tra owner/noteId trước khi liên kết.
            onDocumentSelected(uri.toString())
        } catch (denied: SecurityException) {
            onDocumentPermissionError()
        }
    }
}

Button(
    onClick = {
        openDocument.launch(arrayOf("image/*"))
    }
) {
    Text("Chọn tệp ảnh")
}
```

Các callback `onDocumentSelected/onDocumentPermissionError` là tham số của route cần được cung cấp, không phải phương thức có sẵn. Khi persist URI, chỉ gọi `takePersistableUriPermission` với grant thực nhận được và xử lý `SecurityException`. Thao tác lưu URI trong Room phải thuộc **tài khoản/ghi chú đang được xác thực**. Sau restart, thử `ContentResolver.openInputStream(uri)`; nếu provider xóa tài liệu hoặc thu hồi grant, hiển thị tình trạng MISSING và tùy chọn liên kết lại.

Với **Android Photo Picker**, app có thể cho người dùng chọn ảnh **không xin quyền đọc toàn bộ thư viện**. Quyền truy cập được picker cấp theo phạm vi đã chọn; nếu sản phẩm muốn bảo đảm tệp đính kèm nằm trong quyền kiểm soát của app, lựa chọn đơn giản là **sao chép stream được chọn sang file app-private** khi quyền còn hiệu lực, rồi lưu đường dẫn tương đối vào Room. Đối với URI được cung cấp và hỗ trợ cấp quyền lâu dài, kiểm tra cơ chế persist grant tương ứng thay vì giả định quyền tạm sẽ tồn tại sau mọi reboot.

### 11.4. Không trộn các kiểu link trong một cột không có ý nghĩa

| `storageKind` | Định danh lưu ở Room | Cách mở | Điều cần khôi phục |
| --- | --- | --- | --- |
| `APP_PRIVATE` | `relativePath` do app tạo | `FileInputStream`/image loader qua File | File còn trong `filesDir`. |
| `MEDIA_STORE` | `uriString` dạng `content://...` | `ContentResolver` | MediaStore item còn, app còn quyền thích hợp. |
| `SAF_DOCUMENT` | `uriString` dạng `content://...` | `ContentResolver` | Provider còn file và persistable grant vẫn hợp lệ. |
| `REMOTE` | `remoteMediaId` theo backend | Authenticated HTTP + cache | User có quyền, server còn file, mạng/cache phù hợp. |

Nếu ứng dụng hỗ trợ nhiều kiểu, mở rộng entity bằng **storage kind rõ ràng** và các cột/embedded data phù hợp, có migration. Không lấy `uriString` của MediaStore đặt vào `relativePath` rồi gọi `File(context.filesDir, uriString)`.

## 12. Xem lại và chia sẻ ảnh an toàn

### 12.1. Danh sách ảnh tự khôi phục từ Room Flow

Một ViewModel cung cấp `Flow<List<NotePhotoEntity>>` theo **owner + noteId**; màn danh sách không nên giữ snapshot riêng của ảnh trong `remember` khi đã có Room làm nguồn sự thật.

```kotlin
// ui/PhotoAttachmentList.kt — ví dụ danh sách metadata.
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun PhotoAttachmentList(
    owner: String,
    noteId: String,
    viewModel: PhotoCaptureViewModel
) {
    val photoFlow = remember(owner, noteId, viewModel) {
        viewModel.photosFor(owner, noteId)
    }
    val photos by photoFlow.collectAsStateWithLifecycle(
        initialValue = emptyList()
    )

    Column {
        photos.forEach { photo ->
            val label = when (photo.state) {
                "PENDING" -> "Đang lưu ảnh"
                "READY" -> "Ảnh đã lưu trên thiết bị"
                "FAILED" -> "Chụp ảnh chưa thành công"
                "MISSING" -> "Ảnh không còn trên thiết bị"
                else -> "Trạng thái ảnh chưa xác định"
            }
            Text("Ảnh ${photo.photoId}: $label")
        }
    }
}
```

Đây là UI **metadata** để chứng minh link bền vững; khi muốn hiển thị thumbnail thật, hãy lấy File qua `repository.readableFile(owner, noteId, photoId)` rồi đưa file/URI hợp lệ vào thư viện image loading hỗ trợ decode/downsample trong background, ví dụ Coil/Glide. Không decode một JPEG 12 MP **trên main thread** mỗi lần Compose recomposition. Với `content://`, image loader cần hỗ trợ `ContentResolver` và lỗi mất quyền.

Ví dụ một thumbnail **khi dự án đã thêm thư viện Coil Compose tương thích**:

```kotlin
// Cần dependency Coil 3 tương thích (coil-compose).
import androidx.compose.runtime.Composable
import coil3.compose.AsyncImage
import java.io.File

@Composable
fun SavedPhotoThumbnail(file: File) {
    AsyncImage(
        model = file,
        contentDescription = "Ảnh đính kèm ghi chú"
    )
}
```

Không đặt `filesDir` trong `contentDescription` hay text hiển thị người dùng. Đảm bảo ảnh có ngữ cảnh hỗ trợ TalkBack (ví dụ “Ảnh bảng trắng, 16:30”) thay vì chỉ một thumbnail vô danh; caption đó do người dùng nhập nếu cần, không nên dùng nội dung nhạy cảm cho analytics/crash log.

### 12.2. Chia sẻ ảnh app-private bằng FileProvider, không dùng `file://`

`File(context.filesDir, relativePath)` không thể được ứng dụng khác đọc trực tiếp. Khi user **chủ động nhấn Chia sẻ**, dùng `androidx.core.content.FileProvider` phát **`content://` URI** và quyền đọc tạm.

Khai báo provider trong `AndroidManifest.xml` của app:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.photos"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/photo_paths" />
</provider>
```

Tệp resource `res/xml/photo_paths.xml` được app tạo trong dự án:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="note_photos"
        path="note_photos/" />
</paths>
```

Các đoạn XML là **mẫu file khác nhau**; ở đây chỉ mô tả cho người học, không tự tạo tệp ngoài Markdown. Không khai `<root-path path="." />` mở cả filesystem cho bất kỳ nội dung chia sẻ nào. `applicationId` trong manifest authority và `context.packageName` khi tạo URI phải khớp, kể cả build flavor.

Ví dụ gửi `ACTION_SEND` từ Activity sau khi repository **đã xác minh owner, noteId, state READY và file tồn tại**:

```kotlin
// ui/share/SharePhoto.kt
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareVerifiedPhoto(
    activity: Activity,
    verifiedFile: File
) {
    // verifiedFile phải đến từ repository.readableFile(...)
    // với account/noteId đã xác thực, không từ path tùy ý.
    val uri = FileProvider.getUriForFile(
        activity,
        "${activity.packageName}.photos",
        verifiedFile
    )
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "image/jpeg"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            activity.contentResolver,
            "Ảnh ghi chú",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(
        Intent.createChooser(send, "Chia sẻ ảnh")
    )
}
```

Không gắn `FLAG_GRANT_WRITE_URI_PERMISSION` nếu app nhận **chỉ cần đọc**. Không chia sẻ token hoặc đường dẫn sandbox nội bộ trong Intent extras. Người dùng chủ động chia sẻ là một **hành động chuyển dữ liệu ra khỏi app**; UI và privacy policy phải mô tả đúng khi cần, đặc biệt nếu ảnh có dữ liệu riêng tư.

### 12.3. Tránh rò rỉ qua EXIF, cache và log

Ảnh có thể chứa:

- Bảng trắng có tên khách hàng, màn hình máy tính, giấy tờ cá nhân trong **pixel**.
- Metadata EXIF: thời điểm, model thiết bị, orientation, và dữ liệu vị trí nếu phần mềm **chủ động ghi**/lấy từ ảnh nhập.
- Thumbnail/cache do image loader tạo.
- Crash logs có `Uri`/tên file/đường dẫn, hoặc HTTP multipart payload.

Không xin `ACCESS_FINE_LOCATION` chỉ để chụp ảnh thường. Nếu tính năng đặc biệt cần gắn GPS vào ảnh, đó là một luồng dữ liệu/permission riêng cần giải thích và kiểm chứng. Với ảnh chia sẻ công khai hoặc upload, cân nhắc loại bỏ các trường EXIF không cần thiết, đặt tên file không chứa tên người/email và tránh upload vào SDK analytics.

## 13. WorkManager chỉ đồng bộ ảnh READY, không chụp ảnh thay người dùng

Trong ứng dụng NotePocket, ghi chú có thể được đồng bộ offline-first. Nếu cần gửi ảnh đính kèm lên server, việc đó là **công việc nền có thể trì hoãn** nên có thể dùng WorkManager, với nguồn sự thật là Room và file app-private.

### 13.1. Luồng upload đúng

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant CX as CameraX
    participant DB as Room
    participant FS as filesDir
    participant W as WorkManager
    participant API as Backend
    U->>CX: Chụp ảnh
    DB->>DB: Tạo photoId, PENDING
    CX->>FS: Ghi <id>.partial
    CX-->>DB: onImageSaved
    FS->>FS: Rename <id>.jpg
    DB->>DB: Đánh dấu READY
    DB->>W: Có ảnh READY cần upload
    Note over W,API: Chờ NetworkType.CONNECTED
    W->>FS: Đọc file theo photoId/owner
    W->>API: Upload bytes + idempotency key
    API-->>W: ACK + remoteMediaId
    W->>DB: Ghi upload ACK, giữ link local
```

**Không để Worker**:

- Mở camera từ background để tự chụp lại một ảnh PENDING.
- Đọc `.partial` đang được CameraX ghi rồi upload.
- Đưa toàn bộ ảnh vào `WorkRequest.Data` (giới hạn nhỏ, khoảng 10 KiB).
- Gửi ảnh thuộc `account-a` bằng credential hiện tại của `account-b`.
- Xóa file local ngay sau enqueue khi server chưa ACK.
- Tạo operation ID mới khi retry sau timeout, vì server có thể đã nhận ảnh trước đó.
- Coi `WorkInfo.State.SUCCEEDED` đồng nghĩa ảnh đã xuất hiện trên mọi thiết bị nếu còn conflict/missing file.

### 13.2. Ví dụ gateway chỉ lấy file khi metadata hợp lệ

```kotlin
// data/sync/PhotoUploadSource.kt
import java.io.File

class PhotoUploadSource(
    private val repository: PhotoRepository
) {
    suspend fun fileForUpload(
        ownerAccountId: String,
        noteId: String,
        photoId: String
    ): File? = repository.readableFile(
        ownerAccountId,
        noteId,
        photoId
    )
}
```

Đây là một **cổng dữ liệu**, chưa phải Worker HTTP đầy đủ. `CoroutineWorker` thật cần chọn operation upload bền vững từ Room, kiểm tra account/credential, đọc stream trong dispatcher I/O, giới hạn tệp, xử lý HTTP 401/409/429/503 và chỉ ghi ACK khi server xác nhận đúng operation. Với tệp nhiều MB, phải xét quota, giới hạn WorkManager, foreground/transfer API và nhu cầu người dùng theo Android version.

### 13.3. Trước khi xóa một ghi chú, xử lý ảnh và upload đồng bộ

Nếu người dùng xóa `note-17` khi có ảnh READY và một upload Worker đang chờ:

1. Phân quyền user/account và quyết định xóa cả attachments theo chính sách sản phẩm.
2. Ghi **tombstone hoặc trạng thái DELETE_PENDING** vào Room trước khi xóa file nếu cần đồng bộ lệnh xóa server.
3. Hủy/điều chỉnh các operation upload chưa hoàn tất để không gửi lại một ảnh đã bị xóa; nếu request đã đến server thì cần xử lý idempotency và thứ tự.
4. Xóa file trong kho app (có xử lý lỗi). Việc xóa file và xóa record Room **không có transaction chung**, nên cần reconciliation/cleanup cho trường hợp chỉ hoàn thành một nửa.
5. Không xóa ảnh của note khác hoặc tài khoản khác chỉ vì trùng tên tệp; ID phải thuộc đúng owner.
6. Nếu ảnh đã được chia sẻ hoặc xuất sang nơi khác, xóa file app-private **không xóa các bản sao** ở ứng dụng/thiết bị khác.

Xóa tài khoản A cũng cần xử lý file local A, Room outbox và ảnh server/vendored theo policy. Nếu A có ảnh chưa đồng bộ, việc xóa local không có xác nhận có thể làm mất ảnh vĩnh viễn; UI phải minh bạch.

## 14. Kiểm thử file và liên kết sau khi đóng/mở ứng dụng

Chỉ thấy `PreviewView` hoạt động **không chứng minh liên kết tệp được lưu bền vững**. Cần kiểm tra riêng camera, filesystem, Room, quyền và restore.

| Lớp kiểm thử | Điều cần chứng minh |
| --- | --- |
| Unit logic | ID/path luôn do app sinh, không path traversal; trạng thái chỉ dùng PENDING/READY/FAILED/MISSING có ý nghĩa. |
| Room integration | Row còn sau đóng/mở lại database, phân vùng `ownerAccountId/noteId` đúng. |
| Crash-point/file | File final tồn tại trong khi row PENDING được reconcile thành READY; file missing thành MISSING. |
| CameraX instrumentation | Quyền CAMERA, preview, chụp JPEG thật, callback `onImageSaved/onError`, rotation và phần cứng khác nhau. |
| Compose UI | Từ chối quyền, màn không camera, camera bận, nút Chụp đang chạy, ảnh READY/MISSING và retry. |
| MediaStore/SAF | `content://` còn đọc được sau restart, xử lý URI bị xóa/thu hồi grant. |
| WorkManager | Không upload PENDING/FAILED, retry cùng operation ID, ảnh thuộc đúng owner; UI vẫn offline được. |
| Privacy/security | Không log ảnh/token, FileProvider chỉ share file đã được kiểm tra, EXIF/backup theo chính sách. |

### 14.1. Test minh họa: crash giữa rename và Room READY

Test này **không cần phần cứng camera**. Nó ghi vài byte giả vào staging file để kiểm tra **khả năng phục hồi liên kết**, không chứng minh JPEG hợp lệ. Test được đặt trong `androidTest` và chạy bằng AndroidJUnit4, AndroidX Test, Room và coroutines-test.

```kotlin
// androidTest/PhotoRecoveryTest.kt
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class PhotoRecoveryTest {
    @Test
    fun renameBeforeRoomReady_recoversAfterReopen() = runTest {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val dbName = "test-photos-${UUID.randomUUID()}.db"
        val store = PhotoFileStore(context)

        val db1 = Room.databaseBuilder(
            context, PhotoDatabase::class.java, dbName
        ).build()

        val repo1 = PhotoRepository(
            db1.notePhotoDao(), store
        )
        val ticket = repo1.prepareCapture(
            "account-a", "note-17"
        )
        val finalFile = store.completedFile(ticket.photoId)
        var db2: PhotoDatabase? = null

        try {
            // Fake output: chỉ test state/file link.
            ticket.stagingFile.writeBytes(
                byteArrayOf(1, 2, 3, 4)
            )
            assertTrue(
                ticket.stagingFile.renameTo(finalFile)
            )
            assertEquals(
                "PENDING",
                db1.notePhotoDao().findById(
                    ticket.photoId
                )?.state
            )

            db1.close()
            db2 = Room.databaseBuilder(
                context, PhotoDatabase::class.java, dbName
            ).build()
            val repo2 = PhotoRepository(
                db2.notePhotoDao(), store
            )

            PhotoInitializationCoordinator(repo2)
                .ensureReady()

            assertEquals(
                "READY",
                db2.notePhotoDao().findById(
                    ticket.photoId
                )?.state
            )
            assertNotNull(
                repo2.readableFile(
                    "account-a", "note-17", ticket.photoId
                )
            )
            assertNull(
                repo2.readableFile(
                    "account-b", "note-17", ticket.photoId
                )
            )
        } finally {
            db1.close()
            db2?.close()
            ticket.stagingFile.delete()
            finalFile.delete()
            context.deleteDatabase(dbName)
        }
    }
}
```

**Kết quả mong đợi:** record `PENDING` tồn tại sau khi database đã đóng/mở; `ensureReady()` nhìn thấy file `.jpg` rồi đánh dấu READY; ảnh có thể đọc theo `account-a/note-17` nhưng không được trả về cho `account-b`. Muốn chứng minh **camera JPEG thực**, phải chụp ảnh bằng CameraX trên emulator/thiết bị và xác nhận decode/EXIF/rotation.

### 14.2. Ma trận tình huống cần chạy trên thiết bị

| Kịch bản | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Permission lần đầu | Chưa cấp CAMERA, vào màn chụp. | Không bind camera; yêu cầu quyền theo thao tác. |
| Từ chối quyền | Nhấn từ chối. | Không tạo PENDING, cho chọn ảnh có sẵn/ghi chú text. |
| Thu hồi quyền | Vào Settings thu hồi rồi quay lại app. | Route cập nhật permission và unbind, không crash. |
| Không có camera | Thiết bị Chromebook/giả lập thiếu camera. | Hiển thị fallback, không cố chụp. |
| CameraX thành công | Chụp ảnh thật. | `.partial` → `.jpg`, Room READY, ảnh decode được. |
| CameraX báo lỗi | Cố tình lỗi đầu ra/thiết bị bận. | Room FAILED, có thể chụp lại, không có READY giả. |
| Process chết trong capture | Còn `.partial`. | Lần khởi động sau FAILED; không coi file chưa xong là ảnh. |
| Process chết sau rename | Final JPEG đã có, Room PENDING. | Reconcile → READY, đúng link. |
| READY nhưng file bị xóa | Mất file trong `filesDir`. | Reconcile → MISSING, không crash. |
| Xoay màn khi chụp | Activity recreation. | Không tự chạy reconcile xóa staging đang được ghi. |
| Hai ảnh một ghi chú | Chụp hai lần liên tiếp. | Hai UUID/file riêng, không ghi đè ảnh trước. |
| A → B | A có ảnh, B vào note cùng ID. | B không nhìn thấy ảnh A, Worker không upload A bằng token B. |
| MediaStore item xóa | User xóa ảnh Gallery. | `content://` không đọc được → placeholder/reattach. |
| SAF grant mất | File provider thu hồi hoặc xóa tài liệu. | Bắt SecurityException/FileNotFound, không treo màn. |
| Offline rồi online | Chụp local, Worker chờ mạng. | Ảnh local còn, chỉ READY được upload; ACK đúng ID. |
| Thiếu dung lượng | Ghi staging/rename không thành công. | Giữ ghi chú văn bản, báo lỗi, không tạo READY sai. |
| App update/schema | Upgrade Room database đã có ảnh. | Migration giữ link, không destructive fallback. |
| Uninstall/reinstall | Xóa app rồi cài lại không có backup/sync. | **Không** hứa link và file app-private còn. |

**Lưu ý khi thử process death:** tùy chọn “Don't keep activities” chủ yếu hủy Activity, không đồng nghĩa đã kill process vào đúng crash point. Cần test hook hoặc công cụ Android Studio/adb phù hợp để mô phỏng mất tiến trình tại từng bước; không đưa ảnh riêng tư thật vào test logs.

## 15. Bảng lỗi thường gặp và cách sửa

| Phản mẫu hoặc dấu hiệu | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu `Bitmap` trong Compose/VM | Mất sau process death, tốn RAM. | File bền vững + Room metadata. |
| Dùng `cacheDir` làm nơi lưu duy nhất | Hệ thống có thể dọn ảnh gốc. | `filesDir` cho attachment cần giữ. |
| Lưu absolute `/sdcard/DCIM/...` path | Scoped storage làm đường dẫn/quyền không đáng tin. | MediaStore `content://` hoặc app-private. |
| Chụp vào `latest.jpg` mọi lần | Ảnh mới ghi đè ảnh cũ. | UUID tên file, một row mỗi ảnh. |
| Ghi READY ngay sau bấm Chụp | UI/Worker có thể đọc file chưa hoàn tất. | Chờ `onImageSaved`, rename, update Room. |
| Ghi file trước, chưa có metadata | Crash tạo orphan không gắn note. | Ghi PENDING trước capture. |
| Rename xong, Room lỗi thì xóa file | Mất ảnh đã chụp có thể phục hồi. | Giữ final, startup reconcile. |
| Chấp nhận mọi `.partial` làm READY | File có thể chỉ chứa nửa JPEG. | Chỉ xác nhận final, validate ảnh. |
| Reconcile mỗi recomposition | Xóa staging của camera đang chạy. | Chạy một lần khi chắc không có capture đang ghi. |
| `Uri.parse` trả URI là coi ảnh còn | URI string không chứng minh file/quyền. | Kiểm tra ContentResolver/File, xử lý lỗi. |
| Dùng Photo Picker nhưng vẫn xin toàn bộ quyền media | Xin quyền không cần thiết. | Picker cho phép chọn ảnh theo phạm vi. |
| Giữ temporary URI từ picker vô hạn | Grant có thể mất. | Copy file vào app-private hoặc persist grant hợp lệ. |
| Gửi private `file://` cho app khác | App nhận không có quyền, rò path. | `FileProvider` và grant read URI tạm. |
| Để `FileProvider` xuất cả root storage | Quá rộng, có thể lộ file khác. | Chỉ ánh xạ thư mục cần chia sẻ. |
| Đọc note ảnh A khi ở tài khoản B | Rò rỉ dữ liệu cross-account. | Query + repo kiểm tra owner/noteId. |
| Worker upload `.partial` | Server nhận JPEG hỏng. | Chỉ READY + file kiểm tra được. |
| Retry upload với ID mới | Server có thể tạo file trùng. | Idempotency key/payload ổn định. |
| Truyền file path local sang thiết bị khác | Đường dẫn không tồn tại trên máy khác. | remoteMediaId + download/cache sau auth. |
| Decode JPEG full-res trên main thread | Giật/OOM. | Loader có downsampling/caching nền. |
| Không kiểm tra EXIF khi chia sẻ | Lộ metadata không cần thiết. | Strip/sanitize theo chính sách. |
| Xóa row Room nhưng quên file | Orphan tốn dung lượng và tồn dư dữ liệu. | Tombstone/cleanup/reconcile deletion. |
| Dựa vào Auto Backup làm giải pháp duy nhất | Restore không được bảo đảm. | Đồng bộ/export/backup có kiểm thử riêng. |

## 16. Bài thực hành: ba ảnh, hai lần process death và một lần đổi tài khoản

**Bối cảnh:** Bạn đang xây dựng tính năng “Đính kèm ảnh từ camera” cho NotePocket. Ứng dụng Android dùng **CameraX + Compose**, Room lưu `NotePhotoEntity`, ảnh nằm trong `context.filesDir/note_photos`, metadata có `ownerAccountId`, `noteId` và `photoId`. Người dùng có thể tiếp tục dùng ghi chú offline, sau đó ứng dụng có thể tải ảnh lên server bằng WorkManager (chỉ khi ảnh READY).

**Quy ước ID:** P1/P2/P3 là tên ngắn trong đề; khi gọi `PhotoFileStore`, app phải dùng UUID đầy đủ tương ứng:

| Bí danh | `photoId` đầy đủ | Owner | Note |
| --- | --- | --- | --- |
| P1 | `550e8400-e29b-41d4-a716-446655440001` | `account-a` | `note-17` |
| P2 | `550e8400-e29b-41d4-a716-446655440002` | `account-a` | `note-17` |
| P3 | `550e8400-e29b-41d4-a716-446655440003` | `account-a` | `note-17` |

Mỗi file hoàn tất có dạng `note_photos/<photoId>.jpg`, file đang chụp có dạng `note_photos/<photoId>.partial`. Ở đề chính, khi file `.jpg` tồn tại, giả định nó **đã được CameraX ghi thành JPEG hoàn chỉnh và có thể đọc**. Đây là giả định của tình huống để tập trung vào khôi phục transaction; production còn phải validate file thực tế.

**Timeline chính** (các câu có nhãn “ca độc lập” không được cộng dồn với timeline này):

```text
t0  A đăng nhập, note-17 tồn tại trong Room.
    Ảnh P1 đã chụp thành công: Room READY + P1.jpg.

t1  A nhấn Chụp lần 2.
    Room tạo P2=PENDING, CameraX đang ghi P2.partial.

t2  Process bị kill trước khi CameraX xác nhận onImageSaved.
    Không có P2.jpg. P2.partial có thể chưa hoàn chỉnh.

t3  Người dùng mở lại app, startup reconcile chạy
    TRƯỚC khi mở camera/chụp ảnh mới.

t4  A chụp ảnh P3.
    CameraX báo onImageSaved, app rename
    P3.partial → P3.jpg thành công.

t5  Process bị kill trước khi Room.setState(P3, READY).
    Room vẫn P3=PENDING; P3.jpg còn tồn tại.

t6  Người dùng mở lại app, startup reconcile chạy.

t7  Người dùng chuyển sang tài khoản B.
    B cũng có ghi chú với ID "note-17",
    nhưng chưa chụp ảnh nào.

t8  Ca thuộc timeline chính: người dùng quay lại A,
    file P1.jpg bị xóa khỏi filesDir bởi một tình huống lỗi.
    Chạy reconcile khi không có capture active.

t9  A ở online: ứng dụng cần đồng bộ P3 lên backend.
    Backend ACK thành công với remoteMediaId.
```

### Câu hỏi thực hành

**1.** Ở `t0`, Room nên lưu những trường nào cho P1 để sau process death tìm lại đúng file của A/note-17? Vì sao không chỉ lưu `Bitmap` trong `remember`?

**2.** Ở `t1`, tại sao phải ghi Room PENDING **trước** khi CameraX bắt đầu chụp? Nêu nguy cơ nếu chụp file trước rồi mới tạo row.

**3.** Ở `t2–t3`, reconcile phải đưa P2 về trạng thái nào? Có được dùng file `.partial` có kích thước lớn hơn 0 như ảnh READY không?

**4.** Ở `t4–t5`, P3 có file nào và Room state nào? Khi process mở lại ở `t6`, trạng thái P3 phải là gì?

**5.** Hãy viết đường dẫn **tương đối** của P3 và câu lệnh Kotlin dùng `PhotoFileStore.completedFile(photoId)` để tìm file khi mở lại.

**6.** Sau `t6`, có bao nhiêu ảnh trong trạng thái READY ở account A? Ảnh nào FAILED? Lưu ý P1 đã READY từ t0.

**7.** Ở `t7`, truy vấn Room cho account B/note-17 có trả P1/P3 không? Cần điều kiện `WHERE` nào? Có đủ nếu chỉ lọc theo `noteId` không?

**8.** Ở `t8`, khi file P1 mất nhưng Room còn READY, app nên báo trạng thái nào? Có nên crash hoặc âm thầm xóa toàn bộ metadata không?

**9.** Ở `t9`, điều kiện nào để Worker được upload P3? Có được upload P2 ở trạng thái FAILED không? `WorkInfo.SUCCEEDED` có tự nghĩa là ảnh server đã ACK không?

**10.** **Ca độc lập:** người dùng từ chối quyền `CAMERA` khi mở màn chụp. Có nên vẫn bind `LifecycleCameraController` và tạo một row PENDING không? Cần UX thay thế nào?

**11.** **Ca độc lập:** thiết bị không có camera sau (`FEATURE_CAMERA_ANY=false`) nhưng người dùng muốn thêm ảnh có sẵn. Có thể dùng Photo Picker mà không xin `CAMERA` hoặc `READ_MEDIA_IMAGES` không?

**12.** **Ca độc lập:** sản phẩm muốn ảnh hiện trong Gallery của Android 13. Hãy chọn MediaStore hay `filesDir`? Trong Room nên lưu `File` path tuyệt đối hay URI? Có cần `WRITE_EXTERNAL_STORAGE` chỉ để lưu ảnh do app tạo không?

**13.** **Ca độc lập:** user chọn tệp trong Drive qua `ACTION_OPEN_DOCUMENT` rồi muốn mở lại sau reboot. App cần lưu gì, gọi API gì để duy trì quyền đọc, và xử lý gì khi provider xóa tệp?

**14.** **Ca độc lập:** user nhấn Chia sẻ P1 sang một ứng dụng nhắn tin. Vì sao không gửi `file:///data/user/0/...`? Cần provider, intent flag nào?

**15.** **Ca độc lập:** ảnh READY nhưng CameraX lưu JPEG 18 MB. Compose decode ảnh toàn kích thước trên main thread làm giao diện giật. Hướng tối ưu là gì?

**16.** **Ca độc lập:** người dùng xóa account A trong khi WorkManager đã enqueue upload ảnh A. Vì sao không chỉ gọi `File.delete()` và quên Room/outbox?

**17.** **Ca độc lập:** app bị gỡ rồi cài lại và người dùng nghĩ đường dẫn trong Room/`filesDir` vẫn tồn tại. Cần giải thích phạm vi “có thể phục hồi” như thế nào?

**18.** Nêu ít nhất **tám ca kiểm thử**, gồm permission denied, crash giữa rename/Room READY, file missing, account A→B, MediaStore URI, SAF grant, WorkManager offline và xoay màn.

### Tự đối chiếu

**1.** Row P1 phải có ít nhất `photoId` UUID, `ownerAccountId=account-a`, `noteId=note-17`, `relativePath`, `state=READY` và MIME/createdAt nếu cần. `Bitmap` chỉ là RAM/UI state và biến mất khi process death; Room + file tồn tại cho phép tái dựng.

**2.** Room PENDING trước CameraX bảo đảm có ID/owner/note khi app bị kill. Nếu chụp file trước rồi mới insert, file có thể “mồ côi” không liên kết được với ghi chú.

**3.** P2 trở thành **FAILED** (không có P2.jpg). File P2.partial có thể chưa hoàn chỉnh, không được coi là READY chỉ vì có byte; dọn staging khi chắc capture cũ đã dừng và cho chụp lại.

**4.** Sau t5, P3.jpg đã tồn tại trong filesystem nhưng Room vẫn PENDING. `reconcileAfterProcessRestart()` xác minh final file hợp lệ rồi cập nhật **READY**; có thể phục hồi link mà không cần chụp lại.

**5.** Relative path là `note_photos/550e8400-e29b-41d4-a716-446655440003.jpg`. Với store đã tạo ở app scope: `files.completedFile("550e8400-e29b-41d4-a716-446655440003")`. Không lấy absolute path cũ trong Bundle.

**6.** Sau t6, **P1 và P3 là READY**, P2 là **FAILED**. Hai READY có hai UUID/path riêng; không lấy “lastPhoto” một biến cho cả hai.

**7.** B không được nhận ảnh của A. Query đúng là `WHERE ownerAccountId=:owner AND noteId=:noteId`; lọc chỉ theo noteId không đủ vì hai account có thể có cùng note ID.

**8.** P1 chuyển sang **MISSING**, hiển thị placeholder cùng hành động chọn/chụp lại hoặc tải lại từ server nếu có. Không crash hoặc coi ảnh vẫn tồn tại chỉ vì Room có string path.

**9.** Chỉ chọn file **READY, owner xác thực đúng, có file đọc được** và một operation upload hợp lệ; P2 FAILED không được upload. `WorkInfo.SUCCEEDED` chỉ nói Worker hoàn tất theo code, còn “đã sync ảnh” cần ACK/server remote ID và cập nhật Room tương ứng.

**10.** Không bind camera hoặc tạo PENDING khi không có quyền. Xin quyền theo thao tác và hướng dẫn hợp lý; cho chọn ảnh có sẵn bằng picker hoặc dùng note không ảnh. Không lặp permission dialog vô hạn.

**11.** Có. Photo Picker cho phép user chọn ảnh trong phạm vi họ muốn mà không xin toàn bộ `READ_MEDIA_IMAGES`; không cần CAMERA vì app không tự chụp. Nếu muốn attachment bền vững trong app, copy file được chọn khi còn grant hoặc quản lý quyền URI thích hợp.

**12.** Chọn **MediaStore** nếu muốn ảnh vào gallery; lưu **URI `content://`** do provider trả (kèm owner/noteId, storageKind), không đoán absolute path. Trên Android 13, ảnh **app tự tạo** vào MediaStore không cần `WRITE_EXTERNAL_STORAGE` theo scoped storage.

**13.** Lưu URI string gắn owner/noteId trong Room và, nếu có grant persistable hợp lệ, gọi `ContentResolver.takePersistableUriPermission(uri, FLAG_GRANT_READ_URI_PERMISSION)`. Sau reboot thử mở bằng resolver; khi provider xóa file/thu hồi quyền, báo MISSING và cho chọn lại.

**14.** Sandbox file path không được bên nhận truy cập và có thể gây `FileUriExposedException`. Dùng `FileProvider.getUriForFile(...)` trong phạm vi folder đã khai báo, `ACTION_SEND` với `EXTRA_STREAM` và `FLAG_GRANT_READ_URI_PERMISSION`. Không cấp quyền ghi không cần thiết.

**15.** Dùng thư viện image-loading/decode ở background, tính toán/downsample ảnh về kích thước hiển thị, cache thumbnail và dùng EXIF orientation. Tránh `BitmapFactory.decodeFile` full-size trong thân Composable.

**16.** File và Room/outbox/server không có transaction chung. Nếu xóa file nhưng Worker vẫn giữ operation, upload có thể lỗi/retry vô hạn; nếu server đã có ảnh phải xóa theo policy và auth. Cần tombstone, xử lý operation, cleanup và xác nhận với người dùng về dữ liệu chưa đồng bộ.

**17.** `filesDir` và Room **không được bảo đảm qua uninstall/clear app data**. Khôi phục sau process death là phạm vi nhỏ hơn; muốn qua cài mới hoặc thiết bị mới cần backup/export hoặc đồng bộ server, kèm account ownership, retention và quyền truy cập.

**18.** Tối thiểu: CAMERA granted/denied; phần cứng không camera; JPEG thật + EXIF/rotation; process death khi staging; process death sau rename trước READY; READY nhưng file bị xóa; A→B không lộ ảnh A; MediaStore URI lưu/đọc và user xóa; SAF persist grant rồi revoke; offline→online Worker chỉ upload READY; thay đổi cấu hình không dọn staging đang ghi; app upgrade migration; ít dung lượng; Photo Picker không cần rộng quyền media.

## 17. Checklist triển khai trước khi phát hành

- **Quyền:** `CAMERA` chỉ khi ứng dụng trực tiếp chụp bằng CameraX; yêu cầu theo thao tác và có fallback nếu từ chối.
- **Thiết bị:** camera trước/sau/no camera, hệ thống có thể thu hồi quyền và controller có thể bind lỗi; không crash.
- **Lifecycle:** `LifecycleCameraController` bind/unbind đúng, không tạo mới mỗi recomposition; callback không giữ Activity lâu.
- **Tệp:** ảnh riêng lưu `filesDir`, không dùng `cacheDir` cho bản duy nhất; tên file UUID, không từ input tùy ý.
- **Room:** metadata có `photoId`, owner/noteId, path tương đối và trạng thái; query phân vùng tài khoản.
- **Thứ tự:** PENDING trước capture; CameraX ghi staging; sau `onImageSaved` rename final; Room READY sau khi file hoàn tất.
- **Recovery:** process death sau rename trước READY được reconcile; staging dang dở không bị coi là JPEG hoàn chỉnh.
- **Không đua:** init/reconcile hoàn thành trước tạo capture mới; không quét và xóa PENDING trong khi camera đang ghi.
- **Hiển thị:** tái tạo File/URI từ Room và xác minh tồn tại/quyền; image loader decode ảnh lớn off-main; trạng thái MISSING có UX.
- **MediaStore/SAF:** nếu có, dùng `content://` URI, không đoán filesystem path; lưu đúng storageKind và persist grant khi cần/hợp lệ.
- **Chia sẻ:** FileProvider giới hạn thư mục, grant quyền đọc tạm; không dùng `file://` public.
- **Đồng bộ:** chỉ ảnh READY được upload, giữ idempotency key/owner đúng, WorkManager không thay thế camera capture.
- **Xóa/backup:** ảnh/file/Room/outbox/server có chính sách xóa rõ, xử lý orphan và chưa ACK; không hứa file private sống qua uninstall.
- **Bảo mật:** không log path nhạy cảm, metadata EXIF, nội dung ảnh, token; xem privacy policy/Data safety nếu upload/SDK thực thu dữ liệu.
- **Kiểm thử:** unit/Room/instrumentation/Compose, fake crash points và process death thực, nhiều API/thiết bị, ít dung lượng, offline.
- **Phát hành:** version CameraX/Room/Compose/SDK phù hợp, migration bảo toàn tệp hiện có, staged rollout và theo dõi crash/ANR/OOM.

## Ghi nhớ

**CameraX giải quyết việc chụp, không tự giải quyết lưu trữ bền vững của ứng dụng.** Chụp thành công cần được nối với **file có vị trí và quyền truy cập phù hợp**, một record Room có `photoId`/owner/noteId và một quy trình kiểm tra khi mở lại. Với ảnh đính kèm riêng tư, mô hình **`filesDir` + Room PENDING/READY + staging/rename/reconciliation** giúp xử lý crash giữa các bước mà không lệ thuộc một Bitmap trong RAM.

Nếu ảnh cần xuất hiện trong thư viện, dùng **MediaStore** và lưu URI do hệ thống trả. Nếu liên kết ảnh người dùng chọn từ ứng dụng khác, dùng **SAF/Photo Picker** cùng cách giữ/copy dữ liệu phù hợp. Khi chia sẻ ảnh private, dùng **FileProvider**. Không nhầm **khôi phục sau process death** với **khôi phục sau uninstall hoặc trên thiết bị khác**: trường hợp sau cần backup, đồng bộ hoặc export có chủ đích.

### Tài liệu tham khảo chính thức

- [Android Developers — CameraX overview và architecture](https://developer.android.com/media/camera/camerax/architecture): use cases, camera controller/provider và lifecycle.
- [Android Developers — CameraX Getting Started](https://developer.android.com/codelabs/camerax-getting-started): thiết lập dependency, camera permission và chụp ảnh.
- [Android Developers — LifecycleCameraController API](https://developer.android.com/reference/androidx/camera/view/LifecycleCameraController): bind/unbind camera theo LifecycleOwner.
- [Android Developers — CameraController API](https://developer.android.com/reference/androidx/camera/view/CameraController): `takePicture(OutputFileOptions)`, preview và các use case.
- [Android Developers — ImageCapture API](https://developer.android.com/reference/androidx/camera/core/ImageCapture): file output và callback chụp ảnh.
- [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting): quyền runtime, rationale và xử lý từ chối.
- [Android Developers — Minimize your permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests): không xin quyền storage/camera khi chỉ dùng picker, principle of least privilege.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): filesDir/cacheDir và phạm vi tồn tại của file.
- [Android Developers — Shared media storage](https://developer.android.com/training/data-storage/shared/media): MediaStore, scoped storage, ảnh do app sở hữu và URI.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): `ACTION_OPEN_DOCUMENT` và content URI.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh được người dùng cấp quyền mà không đọc cả thư viện.
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): chia sẻ file private qua content URI và grant tạm.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity, DAO, transactions, Flow và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): lên lịch upload bền vững, constraints, retry.
- [Android Developers — Compose and lifecycle](https://developer.android.com/develop/ui/compose/state): `collectAsStateWithLifecycle` và state UI.
- [Android Developers — App backup overview](https://developer.android.com/identity/data/backup): backup/restore không thay chiến lược đồng bộ hoặc lưu trữ.
- [Android Developers — Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469): đánh giá dữ liệu ảnh rời thiết bị qua backend/SDK khi phát hành.
