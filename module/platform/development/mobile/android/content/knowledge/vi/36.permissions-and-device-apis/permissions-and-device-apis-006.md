# Giữ bộ nhớ ổn định khi giải mã ảnh đính kèm lớn

Một ứng dụng ghi chú Android cho phép người dùng chọn ảnh đính kèm từ thư viện. Ảnh chụp từ điện thoại hiện đại có thể đạt **12.000 × 9.000 pixel**, nhưng màn hình danh sách ghi chú chỉ cần thumbnail khoảng **160 × 160 pixel**. Nếu ứng dụng mở ảnh gốc và tạo một `Bitmap` đủ 108 triệu pixel chỉ để hiển thị hình vuông nhỏ, một thao tác tưởng như bình thường có thể dùng hàng trăm MiB RAM, làm giật màn hình, kích hoạt garbage collector liên tục hoặc kết thúc bằng `OutOfMemoryError`.

Đây là bài học thuộc chương **Quyền và tích hợp thiết bị** trong chương trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức giao diện với **ViewModel/StateFlow**, lưu metadata bằng **Room**, đồng bộ ngoại tuyến và tác vụ nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng rồi phát hành qua **Google Play**. Tình huống xuyên suốt là **mở, xem thumbnail, xem ảnh lớn và tải ảnh gốc lên server** từ một URI do người dùng chọn.

**Nguyên tắc cốt lõi:** hãy giải mã **theo kích thước thực sự cần hiển thị**, không phải theo kích thước file gốc; kiểm soát **số decode đồng thời**, vòng đời bitmap và quyền đọc URI. Nếu chỉ cần upload ảnh gốc, **stream bytes từ nguồn** thay vì giải mã toàn bộ thành bitmap.

> **Phạm vi:** Ví dụ Kotlin tập trung các API Android phổ biến như `ContentResolver`, `BitmapFactory`, `ImageDecoder`, `ExifInterface` và Compose. Các đoạn mô tả thuật toán và tích hợp có giới hạn được nêu rõ; với ứng dụng sản xuất cần chọn thư viện xử lý ảnh phù hợp phiên bản Android/Compose, kiểm thử ảnh thực tế và xác minh API theo `compileSdk`/`minSdk`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dung lượng file nén** với **dung lượng bitmap sau giải mã** và bộ nhớ tạm có thể phát sinh khi xử lý.
2. Ước tính bộ nhớ từ kích thước pixel, config màu, số ảnh đang giữ và số decode đồng thời.
3. Lấy ảnh bằng **Android Photo Picker** hoặc **Storage Access Framework (SAF)** với quyền truy cập URI thích hợp.
4. Giải thích vì sao `content://` URI không phải đường dẫn file thông thường và không nên tự chuyển thành `File(uri.path)`.
5. Đọc thông tin kích thước qua `BitmapFactory.Options.inJustDecodeBounds` mà không tạo bitmap đầy đủ.
6. Tính `inSampleSize` theo **đích hiển thị** và **giới hạn pixel**, dùng số nguyên an toàn để tránh overflow.
7. Dùng `ImageDecoder.setTargetSize` trên phiên Android hỗ trợ để hạn chế kích thước kết quả.
8. Phân biệt **thumbnail**, **preview vừa màn hình**, **ảnh gốc** và **zoom sâu/region decode**.
9. Tránh giữ `Bitmap`, `ImageBitmap` hoặc `ByteArray` kích thước lớn trong ViewModel, `SavedStateHandle` và Room.
10. Tích hợp decode có giới hạn với **Jetpack Compose**, huỷ lượt tải cũ khi item rời màn hình và cache có ngân sách.
11. Thiết kế xử lý **EXIF orientation**, ảnh có alpha, metadata không tin cậy, ảnh bị hỏng, định dạng không hỗ trợ và nguồn URI bị mất quyền.
12. Đọc/upload ảnh gốc bằng **stream** trong WorkManager, không dùng `BitmapFactory.decode...` cho một thao tác chỉ truyền file.
13. Đo **Java/Kotlin heap**, native/graphics memory, allocation peaks, dropped frames và tỷ lệ OOM trên thiết bị yếu.
14. Viết bộ kiểm thử với ảnh cực lớn, ảnh panorama, ảnh hỏng, nhiều thumbnail song song và quá trình bị hệ thống hủy.

## 2. Bài toán: một ảnh 12.000 × 9.000 pixel

Giả sử file ảnh JPEG trên thiết bị chỉ khoảng **11 MiB** sau nén. Khi giải mã thành bitmap `ARGB_8888`, mỗi pixel cần khoảng **4 byte**:

```text
width  = 12 000 pixels
height =  9 000 pixels
pixels = 108 000 000

ARGB_8888:
108 000 000 × 4 = 432 000 000 bytes
                   ≈ 412 MiB
```

Mới một bitmap đã có thể quá lớn so với ngân sách heap/thực tế của một ứng dụng trên thiết bị tầm trung. Nếu danh sách đồng thời giữ **ba ảnh** ở kích thước này:

```text
3 × 432 000 000 = 1 296 000 000 bytes
                ≈ 1.21 GiB
```

Chưa tính dữ liệu View/Compose, cache, các bitmap cũ chưa được giải phóng, decoder buffers, GPU/native allocation, networking và các thread khác.

### Thumbnail thật sự cần bao nhiêu?

Giả sử preview 1.200 × 900 pixel:

```text
1 200 × 900 × 4 = 4 320 000 bytes
                ≈ 4.12 MiB
```

Thumbnail 160 × 120 pixel:

```text
160 × 120 × 4 = 76 800 bytes
              ≈ 75 KiB
```

Chênh lệch giữa ảnh gốc và thumbnail 160 × 120 là **hơn 5.600 lần về số pixel**.

### Kết luận từ phép tính

- **Dung lượng JPEG/HEIC/PNG trên đĩa không nói lên bộ nhớ bitmap sau decode.**
- Mức tiết kiệm chính đến từ **giảm số pixel cần cấp phát** trước hoặc trong decode.
- Hạ `Bitmap.Config` có thể giảm byte/pixel trong một số trường hợp, nhưng không bù được việc decode hàng trăm triệu pixel.
- Memory cache cần tính tổng các bitmap còn giữ, không chỉ một ảnh hiện tại.

## 3. Ba kích thước cần phân biệt

| Khái niệm | Ví dụ | Dùng để quyết định |
| --- | --- | --- |
| **Kích thước file nén** | 11 MiB JPEG | Storage/upload traffic, không đủ để đo RAM decode |
| **Kích thước ảnh gốc** | 12.000 × 9.000 px | Giới hạn metadata, tỷ lệ khung hình, nguy cơ allocation |
| **Kích thước hiển thị cần thiết** | 160 × 120 px trong list, 1.200 × 900 px ở preview | `inSampleSize`, `setTargetSize`, memory budget |
| **Kích thước bitmap thật sau decode** | 750 × 562 px nếu sample power-of-two cao | Bộ nhớ kết quả, texture/memory cache |

### Điểm dễ nhầm

Nếu người dùng chọn một ảnh **dài 40.000 × 1.000 pixel** (panorama), việc chỉ kiểm cạnh nhỏ hơn 2.000 vẫn có thể khiến ảnh chứa 40 triệu pixel. Cần giới hạn **cả chiều rộng, chiều cao lẫn tổng số pixel** theo vai trò hiển thị.

### Các con số tính bằng kiểu lớn

Dùng `Long` khi nhân:

```kotlin
fun estimatedBytes(
    width: Int,
    height: Int,
    bytesPerPixel: Int = 4
): Long {
    require(width > 0 && height > 0)
    require(bytesPerPixel > 0)

    return width.toLong() *
        height.toLong() *
        bytesPerPixel.toLong()
}
```

Đừng viết `width * height * 4` bằng `Int` khi ảnh lớn: phép nhân có thể overflow và trả con số âm/nhỏ giả tạo.

## 4. Giới hạn bộ nhớ là một ngân sách, không phải một cấu hình duy nhất

Hãy đặt ngân sách theo **vai trò của bitmap**:

| Vai trò | Giới hạn mục tiêu minh họa | Cách tiếp cận |
| --- | --- | --- |
| Thumbnail trong danh sách | 160–240 px cho cạnh cần thiết tùy density | Decode theo kích thước view, cache giới hạn |
| Preview chi tiết vừa màn | Theo kích thước màn hình và zoom ban đầu | Decode bounded preview, không giữ full source |
| Avatar nhỏ | ~64–128 dp quy đổi px | Decode nhỏ, cache theo account/id |
| Trích xuất OCR/ML | Theo input size model thật | Pipeline riêng, có giới hạn concurrency |
| Zoom gần 1:1 của ảnh cực lớn | Có thể cần tiles/region decode | Chỉ giải mã vùng đang nhìn thấy |
| Upload file gốc | Không cần bitmap | Stream bytes từ `ContentResolver` |
| Tạo thumbnail lưu cache | Theo target rõ ràng | Decode bounded, ghi file thumbnail trên đĩa |

Các số trong bảng là **ví dụ để suy nghĩ**, không phải chuẩn bắt buộc. Thiết bị density cao, mức zoom, chất lượng hiển thị, target Compose, heap và tính năng thực tế quyết định số phù hợp.

### Peak memory lớn hơn kích thước kết quả

Khi đổi kích thước/rotate/filter:

```text
Bitmap source resized: 8 MiB
Bitmap rotated:        8 MiB
Old bitmap in cache:  12 MiB
Temporary allocations: ?
--------------------------------
Peak > 16 MiB
```

Nếu tạo bản mới trước khi giải phóng bản cũ, **peak** có thể gấp đôi phần bitmap đang xử lý. Vì vậy phải đo cả đỉnh memory, không chỉ trạng thái sau khi màn hình ổn định.

## 5. Quy trình an toàn từ URI đến bitmap

```mermaid
flowchart TD
    A["User chọn ảnh bằng Photo Picker / SAF"] --> B["Nhận content URI + metadata nhỏ"]
    B --> C{"Có quyền đọc URI?"}
    C -- "Không" --> E["Yêu cầu chọn lại / báo lỗi"]
    C -- "Có" --> D["Đọc bounds / header, không decode full"]
    D --> F{"Header hợp lệ và kích thước trong giới hạn?"}
    F -- "Không" --> G["Từ chối / thumbnail thay thế"]
    F -- "Có" --> H["Tính kích thước đích + ngân sách pixel"]
    H --> I["Decode bounded trên dispatcher phù hợp"]
    I --> J{"Thành công?"}
    J -- "Không" --> K["Error state và fallback"]
    J -- "Có" --> L["Compose: render bitmap nhỏ"]
    L --> M["Cache theo key/size với ngân sách"]
    B --> N["Room: URI / metadata / trạng thái attach"]
    N --> O["WorkManager: stream ảnh gốc khi cần upload"]
```

**Không có mũi tên từ `content://` tới `BitmapFactory.decodeStream` không giới hạn.** Mỗi lần decode phải biết trước sẽ dùng ảnh để làm gì và giới hạn allocation tương ứng.

## 6. Chọn ảnh: Photo Picker ưu tiên quyền tối thiểu

Với ứng dụng sổ tay chỉ muốn người dùng đính kèm một vài ảnh, **Android Photo Picker** thường là điểm bắt đầu phù hợp vì user chọn riêng những item cần chia sẻ, thay vì ứng dụng xin quyền đọc toàn bộ kho media.

### Activity Result API

```kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddPhotoButton(
    onSelected: (android.net.Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onSelected(uri)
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

### Điều contract trả lại

`Uri` là **tham chiếu tới nội dung** mà hệ thống/provider cho phép app truy cập theo scope tương ứng, không nhất thiết là file nằm trong thư mục app. Nó cũng không phải bitmap đã decode.

Không viết:

```kotlin
// SAI với nhiều content:// provider.
val imageFile = java.io.File(uri.path!!)
```

`uri.path` ở `content://` thường là đường định danh trong provider, **không phải filesystem path** mà app có thể đọc trực tiếp.

### Không mặc định cần READ_MEDIA_IMAGES

Với việc người dùng **chọn ảnh cụ thể** bằng Photo Picker, thường không cần xin quyền đọc toàn bộ media library chỉ để nhận ảnh đã chọn. Truy cập media theo kiểu tự xây gallery có mô hình permission khác, và Android mới có các lựa chọn chỉ cấp ảnh đã chọn.

### Quyền đọc có thời hạn

URI grant có thể bị thu hồi hoặc không tồn tại sau thời gian/thiết bị/trạng thái provider nhất định. Với upload nền nhiều giờ hoặc khôi phục sau process death, cần quyết định **giữ quyền dài hạn khi contract/provider hỗ trợ** hoặc **sao chép dữ liệu đã chọn vào app-private storage** theo policy, không chỉ lưu chuỗi URI rồi giả định đọc được mãi.

## 7. Storage Access Framework khi cần tệp tài liệu/ảnh

Nếu ứng dụng cần mở tệp ảnh từ DocumentsProvider (bao gồm cloud provider) và cần quyền truy cập bền vững theo cơ chế hỗ trợ, có thể dùng `ActivityResultContracts.OpenDocument`:

```kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun OpenImageDocumentButton(
    onSelected: (android.net.Uri) -> Unit
) {
    val documentPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) onSelected(uri)
    }

    Button(
        onClick = {
            documentPicker.launch(
                arrayOf("image/*")
            )
        }
    ) {
        Text("Chọn tệp ảnh")
    }
}
```

### Dùng grant lâu dài đúng cơ chế

Nếu result/provider hỗ trợ persistable grant, có thể gọi:

```kotlin
import android.content.ContentResolver
import android.net.Uri

fun tryPersistReadGrant(
    resolver: ContentResolver,
    uri: Uri
): Boolean {
    return try {
        resolver.takePersistableUriPermission(
            uri,
            android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
        true
    } catch (error: SecurityException) {
        false
    }
}
```

Không phải mọi URI hoặc nguồn chọn đều hỗ trợ persistable grant. Khi không thể persist hoặc nguồn là tệp cloud có thể mất quyền/khả dụng, ứng dụng cần có đường **copy file vào storage nội bộ**, thông báo “chọn lại tệp” hoặc quy trình recovery khác.

### Không giữ quyền không cần thiết

Quyền URI gắn với dữ liệu riêng tư của user. Khi không còn attachment, có thể release grant đã lấy theo chính sách; không giữ hàng ngàn URI một cách vô thời hạn nếu không cần.

### File lớn và cloud provider

`ContentResolver.openInputStream(uri)` có thể truy cập file qua mạng/cầu nối provider và **block** trong lúc đọc. Vì vậy IO phải ngoài main thread; sự hiện diện của URI không chứng minh bytes đều có sẵn offline.

## 8. ContentResolver mới là cửa đọc URI

Một hàm đọc stream đúng cơ chế:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.InputStream

fun ContentResolver.openRequiredInputStream(
    uri: Uri
): InputStream {
    return openInputStream(uri)
        ?: throw java.io.FileNotFoundException(
            "Provider không trả dữ liệu cho URI"
        )
}
```

Trong code thực, đừng đưa full URI có thông tin nhạy cảm ra log. Nếu cần chẩn đoán, log loại lỗi/provider ở mức được phép mà không lưu token/path dữ liệu.

### Tại sao phải mở lại stream khi decode hai pha?

`BitmapFactory` có hai pha thường dùng:

1. Đọc header để biết `outWidth` và `outHeight`.
2. Tính sampling rồi đọc dữ liệu ảnh để tạo bitmap.

Stream đã đọc header **không bảo đảm có thể seek về đầu**, đặc biệt với `content://` provider. Cách dễ hiểu và an toàn là **mở một input stream mới cho mỗi pha**, đồng thời đóng stream bằng `use { ... }`.

### Mở lại có thể thất bại

Giữa hai pha, user có thể xóa file, provider mất kết nối, grant bị thu hồi. Hãy phân loại `SecurityException`, `FileNotFoundException`, `IOException` và lỗi decode thành trạng thái UI rõ; không coi metadata đọc thành công là quyền đọc chắc chắn trong lần thứ hai.

## 9. Bước 1: đọc kích thước ảnh mà chưa tạo bitmap

`BitmapFactory.Options.inJustDecodeBounds = true` yêu cầu decoder chỉ xác định metadata phù hợp, không trả bitmap pixels.

```kotlin
import android.content.ContentResolver
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException

data class ImageBounds(
    val width: Int,
    val height: Int,
    val mimeType: String?
)

fun readImageBounds(
    resolver: ContentResolver,
    uri: Uri
): ImageBounds {
    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }

    resolver.openRequiredInputStream(uri).use {
        input ->
        BitmapFactory.decodeStream(
            input,
            null,
            options
        )
    }

    val width = options.outWidth
    val height = options.outHeight

    if (width <= 0 || height <= 0) {
        throw IOException(
            "Ảnh không đọc được kích thước hoặc không hỗ trợ"
        )
    }

    return ImageBounds(
        width = width,
        height = height,
        mimeType = options.outMimeType
    )
}
```

### Những điều `inJustDecodeBounds` không giải quyết

- Nó không tạo bitmap pixel đầy đủ, nhưng **không phải bộ lọc an ninh hoàn chỉnh** cho mọi định dạng.
- Metadata có thể sai/hỏng/không hỗ trợ.
- Tỷ lệ pixel cực lớn phải được kiểm trước khi decode.
- EXIF orientation có thể khiến kích thước cần hiển thị **đổi chiều ngang/dọc**.
- Các nguồn remote/provider vẫn có thể cần IO/network để đọc header.
- App cần xử lý stream null, URI permission, codec exception và cancellation.

### Metadata từ MediaStore không phải kích thước decode đáng tin tuyệt đối

Có thể đọc `OpenableColumns.DISPLAY_NAME`, size, MIME hoặc metadata từ provider để hiển thị sơ bộ. Nhưng **không** dùng tên file `.jpg` hoặc size 5 MB làm bằng chứng bitmap an toàn; nên kiểm header/decoder theo đúng source.

## 10. Tính toán an toàn bằng Long

Các giá trị `outWidth`/`outHeight` là `Int`; phép nhân trước ép kiểu có thể tràn.

Sai:

```kotlin
val pixelCount = bounds.width * bounds.height
val bytes = pixelCount * 4
```

Đúng:

```kotlin
val pixels = bounds.width.toLong() *
    bounds.height.toLong()

val argbBytes = pixels * 4L
```

### Giới hạn metadata cần nêu rõ

Ví dụ policy minh họa:

```kotlin
data class ImageDecodeLimits(
    val maxSourceDimension: Int = 65_535,
    val maxSourcePixels: Long = 200_000_000L,
    val maxDecodedPixels: Long = 4_000_000L
)
```

Những số này **không phải ngưỡng an toàn phổ quát** và không tự chống mọi tệp độc hại. Chúng giúp pipeline từ chối/giảm khối lượng công việc bất thường theo thiết kế sản phẩm. Một thumbnail có thể vẫn hiển thị được từ ảnh gốc cực lớn nếu decoder downsample đủ sớm, nhưng decoder/header parse vẫn có chi phí và rủi ro riêng.

### Kiểm tra bounds

```kotlin
fun checkSourceBounds(
    bounds: ImageBounds,
    limits: ImageDecodeLimits
) {
    require(bounds.width > 0)
    require(bounds.height > 0)
    require(bounds.width <= limits.maxSourceDimension)
    require(bounds.height <= limits.maxSourceDimension)

    val sourcePixels =
        bounds.width.toLong() * bounds.height.toLong()

    require(sourcePixels <= limits.maxSourcePixels) {
        "Ảnh gốc vượt giới hạn pixel cho phép"
    }
}
```

Trong sản phẩm, thay lỗi `IllegalArgumentException` bằng kết quả domain để đưa thông điệp “Ảnh quá lớn hoặc không được hỗ trợ” thay vì crash UI.

## 11. Xác định kích thước mục tiêu theo màn hình

Ví dụ:

- Danh sách hiển thị hình có chiều rộng 160 dp.
- Thiết bị có density 3.0 px/dp.
- Kích thước mục tiêu ở màn hình khoảng **480 pixel** cho cạnh đó.

```text
targetPx = targetDp × density
         = 160 × 3
         = 480 px
```

Đối với ảnh vừa màn, sử dụng pixel màn hình/view container đã biết; không lấy `LocalConfiguration.current.screenWidthDp` rồi mặc định đó là chiều rộng của mọi item.

### Thêm khoảng dự phòng có kiểm soát

Nếu thumbnail sẽ zoom nhẹ hoặc có animation, có thể decode theo target lớn hơn một chút. Nhưng không nhân **4–8 lần** vô điều kiện; số pixel tăng theo **bình phương** tỉ lệ cạnh.

```text
scale edge × 2 → pixels × 4
scale edge × 3 → pixels × 9
```

### Image scale trong Compose

Với `ContentScale.Crop`, ảnh cần đủ pixel để phủ một vùng cố định, có thể cần tính theo chiều dư của tỷ lệ khung hình. Với `ContentScale.Fit`, dùng kích thước giới hạn bên trong vùng. Thư viện image loader thường xử lý kích thước này tốt hơn code tự tính đơn giản; khi tự triển khai, phải mô tả rõ policy.

## 12. Bước 2: chọn inSampleSize

`inSampleSize` yêu cầu `BitmapFactory` giải mã với độ phân giải giảm, tránh tạo bitmap gốc rồi mới `Bitmap.createScaledBitmap`.

Một cách bảo thủ, dễ kiểm thử, là chọn sample theo lũy thừa hai sao cho **cả hai cạnh sau sample không vượt target**. Nó có thể cho ảnh kết quả nhỏ hơn mức mong muốn, đổi lại dễ kiểm soát bộ nhớ.

### Hàm thuần Kotlin

```kotlin
import kotlin.math.max

fun calculateSampleSize(
    sourceWidth: Int,
    sourceHeight: Int,
    requestedWidth: Int,
    requestedHeight: Int
): Int {
    require(sourceWidth > 0 && sourceHeight > 0)
    require(requestedWidth > 0 && requestedHeight > 0)

    var sampleSize = 1

    while (
        sourceWidth.toLong() / sampleSize >
            requestedWidth.toLong() ||
        sourceHeight.toLong() / sampleSize >
            requestedHeight.toLong()
    ) {
        if (sampleSize > Int.MAX_VALUE / 2) {
            break
        }
        sampleSize *= 2
    }

    return max(1, sampleSize)
}
```

### Thử với ảnh 12.000 × 9.000 px

```text
Target: 1.200 × 900

sample=1  → 12.000 × 9.000
sample=2  →  6.000 × 4.500
sample=4  →  3.000 × 2.250
sample=8  →  1.500 × 1.125
sample=16 →    750 ×   562

Kết quả: inSampleSize=16
```

Kích thước thực mà decoder trả về có thể khác đôi chút tùy định dạng/decoder, vì vậy phải **đo `bitmap.width`/`bitmap.height` sau decode**. Không tính output size một cách mù quáng rồi dùng làm kích thước bộ nhớ thực.

### Lựa chọn độ sắc nét

Nếu sample=16 tạo preview hơi mờ so với target 1.200×900, có thể dùng sample=8 rồi scale tiếp xuống 1.200×900 nếu **ngân sách peak** cho phép. Cách đó có bitmap trung gian lớn hơn và có thể tăng memory peak; lựa chọn phụ thuộc UX và thiết bị. `ImageDecoder.setTargetSize` có thể thể hiện target trực tiếp trên Android hỗ trợ.

## 13. Giới hạn cả tổng pixel sau sampling

Dù target width/height đủ nhỏ, app nên có ngân sách output theo bytes/pixel. Ví dụ tối đa 4 triệu pixel cho preview:

```kotlin
fun fitSampleToPixelBudget(
    sourceWidth: Int,
    sourceHeight: Int,
    requestedWidth: Int,
    requestedHeight: Int,
    maxDecodedPixels: Long
): Int {
    require(maxDecodedPixels > 0L)

    var sample = calculateSampleSize(
        sourceWidth,
        sourceHeight,
        requestedWidth,
        requestedHeight
    )

    while (true) {
        val estimatedWidth =
            (sourceWidth.toLong() + sample - 1L) / sample
        val estimatedHeight =
            (sourceHeight.toLong() + sample - 1L) / sample

        if (estimatedWidth * estimatedHeight <=
            maxDecodedPixels
        ) break

        if (sample > Int.MAX_VALUE / 2) {
            throw IllegalArgumentException(
                "Không thể đáp ứng giới hạn ảnh"
            )
        }

        sample *= 2
    }

    return sample
}
```

Ở mức giới hạn metadata đã đặt, `estimatedWidth * estimatedHeight` vẫn nằm trong phạm vi an toàn của `Long`. Trong app thật, có thể viết helper checked multiplication nếu không áp giới hạn input.

### Chính sách áp dụng

- Thumbnail: budget nhỏ và target theo pixel hiển thị.
- Preview: budget lớn hơn tùy thiết bị.
- Ảnh xử lý nặng: budget riêng và queue giới hạn.
- Không dùng một `maxDecodedPixels` chung 20 triệu cho mọi avatar 64dp.

**Giới hạn decoded pixels không phải toàn bộ ngân sách process.** Nếu 6 job decode cùng lúc, đỉnh memory có thể gấp nhiều lần.

## 14. Giải mã bằng BitmapFactory với sampling

Một hàm có giao diện rõ ràng:

```kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException

data class DecodeRequest(
    val targetWidthPx: Int,
    val targetHeightPx: Int,
    val limits: ImageDecodeLimits
)

fun decodeBoundedBitmap(
    resolver: ContentResolver,
    uri: Uri,
    request: DecodeRequest
): Bitmap {
    require(request.targetWidthPx > 0)
    require(request.targetHeightPx > 0)

    // Pha 1: chỉ bounds.
    val bounds = readImageBounds(resolver, uri)
    checkSourceBounds(bounds, request.limits)

    val sample = fitSampleToPixelBudget(
        sourceWidth = bounds.width,
        sourceHeight = bounds.height,
        requestedWidth = request.targetWidthPx,
        requestedHeight = request.targetHeightPx,
        maxDecodedPixels = request.limits.maxDecodedPixels
    )

    val options = BitmapFactory.Options().apply {
        inSampleSize = sample
        inPreferredConfig = Bitmap.Config.ARGB_8888
        inJustDecodeBounds = false
    }

    // Pha 2: mở stream khác; không giữ source full bitmap.
    val bitmap = resolver.openRequiredInputStream(uri).use {
        input ->
        BitmapFactory.decodeStream(
            input,
            null,
            options
        )
    } ?: throw IOException(
        "Không giải mã được ảnh từ nguồn đã chọn"
    )

    val decodedPixels =
        bitmap.width.toLong() * bitmap.height.toLong()

    if (decodedPixels > request.limits.maxDecodedPixels) {
        // Không đưa bitmap vượt budget vào cache/UI.
        // Với bitmap mới tạo mà chưa đưa ra ngoài, có thể
        // giải phóng tài nguyên theo policy của decoder.
        bitmap.recycle()
        throw IOException(
            "Decoder trả bitmap vượt ngân sách"
        )
    }

    return bitmap
}
```

### Các điểm được bảo đảm và chưa bảo đảm

- Đọc header trước, sau đó decode với sampling.
- Không mở toàn bộ file thành `ByteArray` rồi gọi `decodeByteArray`.
- Tài nguyên stream được đóng bằng `use`.
- Kiểm output pixel count sau decode.
- **Chưa tự xử lý EXIF rotation**, màu/HDR và animated images.
- Một số decoder có thể cần memory tạm lớn hơn bitmap kết quả; vì thế đây là **giảm rủi ro**, không phải bảo đảm không bao giờ OOM.
- Ứng dụng cần dùng kết quả ở đúng lifecycle và không gọi `recycle()` nếu bitmap vẫn đang được UI/cache sử dụng.

### Nên hạn chế `recycle()` ở đâu?

Trong ví dụ, bitmap vừa tạo bị từ chối trước khi công bố cho UI/cache; `recycle()` không ảnh hưởng consumer nào. Một khi bitmap đã được đưa cho Compose/image-loader hoặc cache, **không tự gọi recycle khi đang hiển thị**, vì có thể gây lỗi khi render. Với bitmap quản lý bởi thư viện image loading, để thư viện giữ vòng đời.

## 15. Đừng decode full rồi resize: peak không cứu được

Sai:

```kotlin
val original = BitmapFactory.decodeStream(
    resolver.openRequiredInputStream(uri)
)

// original đã có thể dùng 412 MiB!
val thumbnail = Bitmap.createScaledBitmap(
    original,
    160,
    120,
    true
)
```

Ngay cả khi cuối cùng thumbnail chỉ khoảng 75 KiB, ứng dụng **đã phải cấp phát bitmap gốc**. Việc resize sau đó không ngăn OOM lúc decode.

Đúng: biết target và sampling **trước khi tạo bitmap**, hoặc dùng image-loading library có request size phù hợp.

### Các tối ưu nhỏ không thay được sampling

- `inPreferredConfig=RGB_565` có thể giảm byte/pixel cho ảnh không cần alpha, nhưng giảm chất lượng màu và không thích hợp mọi ảnh.
- `largeHeap=true` làm tăng giới hạn trong một số hoàn cảnh, nhưng không sửa pipeline decode sai hoặc đa nhiệm memory.
- `System.gc()` không phải cơ chế phân bổ ngân sách đáng tin.
- Gọi `bitmap.recycle()` ngay khi chưa xong render có thể tạo crash/lỗi hiển thị.

## 16. ImageDecoder trên Android 9+

Với API 28+, `ImageDecoder` là một lựa chọn khác để giải mã ảnh. Nó có cơ chế đọc header và đặt kích thước target qua `OnHeaderDecodedListener`.

### Hàm target-size bounded

```kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.annotation.RequiresApi
import kotlin.math.min
import kotlin.math.sqrt
import kotlin.math.floor

@RequiresApi(Build.VERSION_CODES.P)
fun decodeWithImageDecoder(
    resolver: ContentResolver,
    uri: Uri,
    targetWidth: Int,
    targetHeight: Int,
    maxPixels: Long
): Bitmap {
    require(targetWidth > 0 && targetHeight > 0)
    require(maxPixels > 0L)

    val source = ImageDecoder.createSource(
        resolver,
        uri
    )

    return ImageDecoder.decodeBitmap(source) {
        decoder, info, _ ->

        val rawWidth = info.size.width
        val rawHeight = info.size.height
        require(rawWidth > 0 && rawHeight > 0)

        val scaleByView = min(
            1.0,
            min(
                targetWidth.toDouble() / rawWidth,
                targetHeight.toDouble() / rawHeight
            )
        )
        val sourcePixels =
            rawWidth.toDouble() * rawHeight.toDouble()

        val scaleByBudget = min(
            1.0,
            sqrt(maxPixels.toDouble() / sourcePixels)
        )

        val scale = min(scaleByView, scaleByBudget)

        // floor tránh vượt target; giữ ít nhất 1 pixel.
        val outWidth = maxOf(
            1,
            floor(rawWidth * scale).toInt()
        )
        val outHeight = maxOf(
            1,
            floor(rawHeight * scale).toInt()
        )

        decoder.setTargetSize(
            outWidth,
            outHeight
        )

        // Phần mềm để ví dụ có thể kiểm bitmap allocation.
        // Với pipeline hiển thị thông thường, thư viện
        // có thể chọn hardware allocator khi phù hợp.
        decoder.setAllocator(
            ImageDecoder.ALLOCATOR_SOFTWARE
        )
    }
}
```

### Vì sao đặt scale từ **cả kích thước hiển thị và ngân sách**?

Ví dụ header 12.000×9.000, target 1.200×900:

```text
scaleByView = min(1200/12000, 900/9000) = 0.1
target = 1200 × 900
≈ 4.12 MiB ARGB_8888
```

Nếu target quá rộng nhưng `maxPixels` nhỏ, `scaleByBudget` tiếp tục giảm đích.

### Giới hạn của ví dụ

- Dùng `setTargetSize` để giới hạn **kích thước bitmap đầu ra**, không chứng minh mọi decoder đều có memory peak đúng bằng output.
- Nên bổ sung kiểm metadata/input dimension, MIME, chống ảnh không tin cậy, errors và định dạng đặc biệt như animated images.
- `ImageDecoder` có xử lý metadata/orientation tùy nguồn và phiên bản; nếu ứng dụng cần orientation chính xác, phải kiểm trên ảnh EXIF mẫu.
- `ALLOCATOR_SOFTWARE` làm kết quả dễ thao tác CPU; nếu chỉ render, phần cứng có thể tối ưu ở một số thiết bị nhưng bộ nhớ graphics vẫn có ngân sách.
- Giữ `outWidth/outHeight` dương và không vượt budget; kiểm bitmap kết quả khi cần.
- Để đơn giản ví dụ không thêm cancellation check vào callback decoder; tầng gọi phải điều phối concurrency/cancel phù hợp.

## 17. ImageDecoder với ảnh định dạng lạ và nguồn không tin cậy

File URI có thể:

- Là ảnh HEIC/AVIF/WebP/PNG/JPEG tùy codec/OS.
- Có metadata EXIF orientation.
- Chứa ảnh quá rộng hoặc tỷ lệ dị thường.
- Bị hỏng/truncated hoặc provider ngắt stream giữa chừng.
- Không phải ảnh dù MIME provider ghi `image/jpeg`.
- Chứa animated content cần pipeline hiển thị riêng.

### Kiểm tra MIME chỉ là bước sơ bộ

`resolver.getType(uri)` và `BitmapFactory.Options.outMimeType` có thể giúp phân loại; chúng **không thay thế decoder validation**. Không tin extension tên file để đưa dữ liệu vào mã xử lý tùy ý.

### Tránh “decompression bomb” dưới dạng ảnh

Một file nén nhỏ nhưng header khai báo hàng trăm triệu pixel có thể gây áp lực lên memory/CPU. Đặt giới hạn **source dimension, pixel count, output budget và số job đồng thời**, đồng thời cân nhắc từ chối ảnh bất thường theo chính sách sản phẩm.

### Không catch `OutOfMemoryError` rồi coi là thành công

Bảo vệ chính phải diễn ra **trước cấp phát**. `OutOfMemoryError` là tín hiệu nghiêm trọng, có thể xảy ra trước khi code kịp xử lý; không thiết kế vòng “decode full → OOM → thử lại” như thuật toán thông thường.

## 18. RGB_565, ARGB_8888 và hardware bitmap

| Config/allocator | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| `ARGB_8888` | 4 byte/pixel, alpha và chất lượng màu phổ biến | Bộ nhớ lớn hơn RGB_565 |
| `RGB_565` | Khoảng 2 byte/pixel, phù hợp một số ảnh opaque | Mất alpha và độ chính xác màu; banding |
| `RGBA_F16` / high precision | Dùng cho một số pipeline wide color/HDR | Bộ nhớ/pixel cao hơn, cần kiểm thiết bị |
| Hardware bitmap/allocator | Có thể tối ưu hiển thị GPU | Bộ nhớ graphics và hạn chế đọc/chỉnh pixel CPU |
| Texture/thumbnail cache | Tái sử dụng nhanh | Có chi phí RAM/GPU, cần giới hạn |

### Vì sao không luôn dùng RGB_565?

Một hình sticker PNG có alpha sẽ mất tính trong suốt nếu ép RGB_565. Một ảnh có gradient có thể xuất hiện banding. Hãy **giảm pixel trước**, sau đó chọn config theo yêu cầu chất lượng.

### Hardware bitmap không miễn phí bộ nhớ

Dù allocation có thể nằm ngoài Java heap, nó vẫn dùng tài nguyên native/GPU; đo tổng memory của process và GPU, không chỉ `Runtime.freeMemory()`. Đồng thời một bitmap phần cứng có thể không thích hợp cho phép toán cần đọc/chỉnh pixel.

## 19. EXIF orientation: tránh tạo bitmap xoay khổng lồ

Ảnh chụp dọc đôi khi lưu pixel theo chiều ngang nhưng kèm thẻ EXIF orientation yêu cầu xoay 90 độ lúc hiển thị.

### Vấn đề

Một pipeline ngây thơ:

1. Decode bitmap gốc 12.000×9.000.
2. Gọi `Bitmap.createBitmap(source, ..., Matrix rotation)`.
3. Giữ cả bitmap cũ và bitmap xoay trong RAM.
4. Resize về thumbnail.

Đây là đường dễ tạo **hai allocation khổng lồ**.

### Cách tiếp cận

- Đọc orientation trước nếu cần.
- Chọn target dựa trên **kích thước hiển thị sau orientation**.
- Decode ảnh **đã giảm kích thước** trước khi xoay nếu dùng `BitmapFactory`.
- Xoay bitmap nhỏ bằng Matrix khi cần, chấp nhận memory peak của **hai bản nhỏ**, không phải hai bản gốc.
- Hoặc dùng image loader/decoder hỗ trợ orientation để tránh tự viết mọi biến thể.

### Đọc EXIF từ stream

```kotlin
import androidx.exifinterface.media.ExifInterface

fun readExifOrientation(
    resolver: ContentResolver,
    uri: Uri
): Int {
    return resolver.openRequiredInputStream(uri).use {
        input ->
        val exif = ExifInterface(input)
        exif.getAttributeInt(
            ExifInterface.TAG_ORIENTATION,
            ExifInterface.ORIENTATION_NORMAL
        )
    }
}
```

### Không chỉ có xoay 90/180/270

EXIF orientation còn bao gồm các kiểu **mirror/flip**. Nếu tự xử lý, phải hỗ trợ đầy đủ hoặc dùng thư viện đã kiểm chứng. Ngoài ra, không phải mọi ảnh có EXIF và không nên bắt buộc EXIF read phải thành công để hiển thị một thumbnail hợp lệ.

## 20. Không tự biến URI thành ByteArray khổng lồ

Sai:

```kotlin
val allBytes = resolver
    .openRequiredInputStream(uri)
    .use { it.readBytes() }

val bitmap = BitmapFactory.decodeByteArray(
    allBytes,
    0,
    allBytes.size
)
```

Cách này có thể đồng thời giữ:

- Toàn bộ file nén dưới dạng `ByteArray`.
- Bitmap sau giải mã.
- Decoder temporary buffers.
- Bitmap/tile cũ còn trong cache.

Ngay cả khi file nén chỉ 11 MiB, `ByteArray` cộng với bitmap nguyên cỡ và nhiều lần copy làm tăng peak. Với file nén vài trăm MiB, rủi ro càng rõ.

### Đọc stream hai pha là khác

`openInputStream` + `BitmapFactory.decodeStream` giúp không phải buffer toàn bộ file nén trong một byte array của app. Nhưng decoder vẫn cần giải mã output; vì thế **sampling/targetSize** vẫn là điều kiện chính.

### Khi phải copy file

Dùng copy streaming với buffer cố định (ví dụ 64 KiB) ra app-private file, không dùng `readBytes()` rồi `writeBytes()`. Mục này được minh họa ở phần lưu attachment bền vững.

## 21. Compose: không nhét bitmap gốc vào ViewModel

Anti-pattern:

```kotlin
class NoteEditorViewModel : ViewModel() {
    val selectedBitmap =
        MutableStateFlow<Bitmap?>(null)

    suspend fun onPhotoChosen(
        resolver: ContentResolver,
        uri: Uri
    ) {
        selectedBitmap.value =
            BitmapFactory.decodeStream(
                resolver.openRequiredInputStream(uri)
            )
    }
}
```

Đây là đoạn **cố tình sai**: ViewModel có thể giữ một bitmap lớn qua navigation/config changes, decode không target, và state flow có thể kéo dài lifetime của pixel buffer dù hình không còn được nhìn thấy.

### ViewModel nên giữ gì?

```kotlin
data class AttachmentUiModel(
    val attachmentId: String,
    val sourceUri: String,
    val title: String,
    val syncStatus: String
)
```

ViewModel giữ **ID, URI được cấp quyền và trạng thái**; Compose/image loader chịu trách nhiệm decode bounded theo target. Với URI và dữ liệu riêng tư, tránh log hoặc đưa chuỗi URI sang analytics.

### Không đưa Bitmap vào SavedStateHandle

`SavedStateHandle`/Bundle không dành cho pixel buffer lớn. Truyền bitmap qua Navigation arguments có thể gây `TransactionTooLargeException` hoặc giữ dữ liệu nhạy cảm không đúng nơi. Truyền `attachmentId` và tra metadata từ repository khi mở màn hình.

## 22. Compose: dùng image-loading library khi phù hợp

Với danh sách có nhiều ảnh đính kèm, một image-loading library được bảo trì (ví dụ **Coil** với các artifact tương ứng phiên bản Compose đang dùng) thường có những tính năng mà code tự viết dễ bỏ sót:

- Xác định kích thước decode dựa trên kích thước UI.
- Cache memory/disk có giới hạn.
- Hủy request khi composable rời composition hoặc model đổi.
- Xử lý EXIF, định dạng, lỗi và placeholder theo khả năng.
- Decode và phân phối kết quả ngoài main thread.
- Tái sử dụng bitmap/nguồn tải đúng vòng đời.

### Ví dụ minh họa với API Coil 3

```kotlin
// Giả sử dự án đã thêm dependency coil3-compose,
// cùng các artifact cần thiết cho nguồn ảnh theo
// version Coil 3 đang dùng.

import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.layout.ContentScale
import coil3.compose.AsyncImage

@Composable
fun AttachmentThumbnail(
    imageUri: android.net.Uri,
    description: String
) {
    AsyncImage(
        model = imageUri,
        contentDescription = description,
        modifier = Modifier.size(160.dp),
        contentScale = ContentScale.Crop
    )
}
```

### Điều phải kiểm khi tích hợp thư viện

1. Dùng đúng **version/package/import** của Coil trong dự án (Coil 2 và Coil 3 khác nhau).
2. Đảm bảo fetcher tương ứng cho `content://` URI được hỗ trợ.
3. Kích thước composable được giới hạn để size resolver không đoán request “original”.
4. Kiểm memory cache tổng thể và key theo account/attachment/revision.
5. Kiểm xử lý EXIF/animated image và security đặc biệt.
6. Với ảnh cực lớn, image loader vẫn cần policy target size, pixel budget, concurrency và xử lý lỗi.

**Dùng `AsyncImage` mà bỏ qua kích thước layout hoặc cấu hình request phù hợp không tự biến mọi file cực lớn thành an toàn.** Khi tải zoom/preview có kích thước khác thumbnail, tạo request đúng size/tier thay vì tái sử dụng bitmap full-res.

## 23. Compose: tự decode bounded khi không dùng thư viện

Đây là ví dụ tối giản cho một thumbnail với `produceState`. Nó giúp hiểu cách gắn **URI + target size** với lifecycle của UI, không phải khuyến nghị tự viết image loader phức tạp cho sản phẩm lớn.

```kotlin
import android.graphics.Bitmap
import android.net.Uri
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
fun BoundedUriThumbnail(
    uri: Uri,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val resolver = context.contentResolver

    val desiredPx = with(LocalDensity.current) {
        160.dp.roundToPx().coerceAtLeast(1)
    }

    val bitmap: Bitmap? by produceState(
        initialValue = null,
        uri,
        desiredPx
    ) {
        value = withContext(Dispatchers.IO) {
            decodeBoundedBitmap(
                resolver = resolver,
                uri = uri,
                request = DecodeRequest(
                    targetWidthPx = desiredPx,
                    targetHeightPx = desiredPx,
                    limits = ImageDecodeLimits(
                        maxDecodedPixels = 500_000L
                    )
                )
            )
        }
    }

    Box(modifier = modifier.size(160.dp)) {
        if (bitmap != null) {
            Image(
                bitmap = bitmap!!.asImageBitmap(),
                contentDescription = "Ảnh đính kèm",
                contentScale = ContentScale.Crop
            )
        } else {
            Text("Đang tải ảnh")
        }
    }
}
```

### Giới hạn rất quan trọng của ví dụ

- `produceState` hủy coroutine khi key đổi/rời composition, **nhưng một decode đồng bộ đang chạy trong native decoder không nhất thiết dừng ngay lập tức**. Cần hạn chế số decode song song ở tầng repository.
- Chưa có placeholder/error state riêng; exception có thể kết thúc producer và cần được xử lý có chủ đích.
- Chưa cache; khi item vào/ra màn hình liên tục, ảnh sẽ bị decode lại.
- Chưa áp EXIF rotation từ `BitmapFactory`, nên ảnh dọc có thể sai hướng.
- `Bitmap` chỉ có kích thước thumbnail đã giới hạn; không nên nâng request lên source size.
- Nếu user đổi account nhưng URI giống nhau, key cần thêm **accountId/attachmentId/revision** và policy cache chống render sai dữ liệu; với app thực dùng image loader có key được kiểm soát.

**Bài tập trong phần sau** sẽ sửa ví dụ thành dạng có state `Loading/Ready/Error`, kiểm cancellation và giới hạn concurrency.

## 24. Một danh sách LazyColumn có thể tạo nhiều decode cùng lúc

Giả sử người dùng cuộn nhanh qua 40 ghi chú, mỗi item có ảnh. Nếu mỗi item tự `launch(Dispatchers.IO)` không giới hạn, nhiều decode có thể cùng cấp phát bitmap:

```text
Item 1: decode image-1
Item 2: decode image-2
Item 3: decode image-3
...
Item 20: decode image-20

20 × 4 MiB ≈ 80 MiB bitmap output
+ decoder buffers + cache + texture copies
```

Chỉ cần một ảnh lớn, hoặc một lần decode “original” bất ngờ, đỉnh memory dễ bùng lên.

### Thiết kế tốt

- **Virtualized list** bằng `LazyColumn`, có stable key.
- Mỗi request gắn target size/thứ tự ưu tiên.
- **Giới hạn decode đồng thời** trên toàn pipeline.
- Hủy request không còn cần thiết và không publish kết quả quá hạn.
- Cache thumbnail có ngân sách, không giữ tất cả ảnh đã từng thấy.
- Nếu cuộn quá nhanh, ưu tiên item đang hiện/đang sắp hiện thay vì decode toàn bộ.

### Stable key trong LazyColumn

```kotlin
LazyColumn {
    items(
        items = attachments,
        key = { item ->
            "${item.accountId}:${item.attachmentId}"
        }
    ) { item ->
        BoundedUriThumbnail(
            uri = item.uri
        )
    }
}
```

Ở đây `attachments` và model item là ví dụ. Key phải đủ ổn định/duy nhất; bản thân key không thực thi phân quyền. Khi account đổi, snapshot và cache phải được scope/cleared theo policy.

## 25. Semaphore giới hạn số decode đồng thời

Nếu tự xây image loader nhỏ, có thể dùng `Semaphore` để không cho 12 decode nặng cùng chạy. Ví dụ:

```kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext

class BoundedImageDecoder(
    private val resolver: ContentResolver,
    concurrentDecodeLimit: Int = 2
) {
    private val permits = Semaphore(
        concurrentDecodeLimit
    )

    suspend fun decode(
        uri: Uri,
        request: DecodeRequest
    ): Bitmap = permits.withPermit {
        withContext(Dispatchers.IO) {
            decodeBoundedBitmap(
                resolver,
                uri,
                request
            )
        }
    }
}
```

### Điều đáng chú ý

- `Semaphore` chỉ giới hạn **số decode đang chạy**, không đảm bảo peak memory nếu mỗi decode không có budget.
- `permits.withPermit` tôn trọng cancellation khi đang đợi permit.
- Decode native đồng bộ có thể không thể bị ngắt giữa chừng, nên phải chấp nhận một job cũ có thể hoàn tất rồi kết quả bị bỏ.
- Lựa chọn `2` là tham số minh họa, cần đo trên thiết bị đích; với ảnh lớn/low RAM có thể chọn `1`.
- Một decoder instance nên được chia sẻ đúng scope Application/repository, không tạo một `Semaphore(2)` riêng cho từng item (vì như vậy không hề giới hạn toàn danh sách).

## 26. Phân biệt memory budget mỗi ảnh và memory cache tổng

Ví dụ:

```text
Budget mỗi preview:    4 MiB
Số decode đồng thời:   2
Cache thumbnail:       16 MiB
UI đang hiển thị:      3 MiB
Khác trong process:    ...
```

Đặt `maxDecodedPixels` cho một ảnh không đủ: cùng lúc có nhiều bitmap và thành phần khác.

### Cache key

Nên bao gồm:

```text
accountId
attachmentId
sourceRevision / lastModified / content hash
decode tier: thumbnail / preview
target size
orientation/crop policy khi có ảnh hưởng
```

Chỉ dùng `uri.toString()` làm key có thể bị stale nếu provider trả nội dung mới ở cùng URI hoặc dẫn đến tái sử dụng ảnh giữa account khác theo cách app không mong muốn.

### Cache eviction

Khi memory pressure cao, bỏ các bitmap **không còn được hiển thị** khỏi cache; đừng gọi `recycle()` lên bitmap đang được Compose/ImageLoader dùng. Nếu dùng thư viện, ưu tiên cơ chế cache quản lý sẵn.

## 27. LruCache: cache có giới hạn không đồng nghĩa giữ mãi

Đọc lại một thumbnail nhiều lần tốn CPU và I/O. `LruCache` có thể giảm decode lặp nhưng chỉ an toàn khi **giới hạn dung lượng** và tách key đủ rõ.

### Cache bitmap minh họa

```kotlin
import android.graphics.Bitmap
import android.util.LruCache

class ThumbnailMemoryCache(
    budgetBytes: Int = 16 * 1024 * 1024
) {
    init {
        require(budgetBytes >= 1024)
    }

    private val cache = object :
        LruCache<String, Bitmap>(
            (budgetBytes / 1024).coerceAtLeast(1)
        ) {
        override fun sizeOf(
            key: String,
            value: Bitmap
        ): Int {
            return (
                (value.allocationByteCount.toLong() + 1023L)
                    / 1024L
                ).coerceAtLeast(1L)
                    .coerceAtMost(Int.MAX_VALUE.toLong())
                    .toInt()
        }
    }

    fun get(key: String): Bitmap? =
        cache.get(key)

    fun put(
        key: String,
        bitmap: Bitmap
    ) {
        cache.put(key, bitmap)
    }

    fun trimAllUnusedEntries() {
        cache.evictAll()
    }
}
```

### Cần hiểu rõ vòng đời

- `LruCache` quản lý map bitmap theo size ước tính; nó không kiểm soát mọi reference trong Compose/decoder.
- Bitmap bị eviction **không chắc được thu hồi ngay** nếu UI vẫn giữ reference.
- `bitmap.allocationByteCount` phản ánh allocation của bitmap trong nhiều trường hợp software, nhưng **không bao quát mọi memory graphics/native** của process.
- Không gọi `recycle()` trong `entryRemoved` nếu UI có thể vẫn đang dùng bitmap đó.
- Cache chỉ hoạt động trong một process sống; khi process bị kill, Room/file thumbnail vẫn là nguồn dữ liệu cần thiết.
- Cache nội dung nhạy cảm cần partition/invalidate theo account/logout; không giữ ảnh A hiển thị trong UI B vì một key thiếu account.

### Đừng cache ảnh gốc tùy tiện

Cache 16 MiB có thể giữ hàng trăm thumbnail 75 KiB, nhưng sẽ không thể chứa một bitmap preview 400 MiB. Kết quả quá lớn nên bị từ chối **trước** khi đưa vào cache, không phải chỉ hy vọng LruCache tự evict.

## 28. Crop và Fit làm thay đổi yêu cầu kích thước nguồn

Một thumbnail vuông 160×160 chứa ảnh 16:9 cần được xử lý tùy `ContentScale`:

- `ContentScale.Fit`: hiển thị toàn bộ ảnh trong vùng 160×160, có khoảng trống; target decode theo giới hạn cả hai cạnh.
- `ContentScale.Crop`: lấp đầy hình vuông, có thể cắt hai bên hoặc trên/dưới; độ phân giải cần thiết để tránh mờ có thể cao hơn tính toán “fit”.
- `ContentScale.FillBounds`: kéo giãn hai chiều, có thể méo ảnh; hiếm khi phù hợp ảnh chụp.
- `ContentScale.Inside`: không nhất thiết upscale ảnh nhỏ.

### Ví dụ

Ảnh gốc 4.000 × 2.000, ô vuông 400 × 400 px:

```text
Fit:
  content ≈ 400 × 200
  không crop, còn khoảng trống dọc.

Crop:
  content ≈ 800 × 400 rồi cắt ngang còn 400.
  Để sắc nét, chiều rộng nguồn cần tối thiểu 800 px.
```

Nếu code tính `targetWidth=400,targetHeight=400` rồi chọn sample bảo thủ làm bitmap 250×125, nó có thể bị upscale khi crop và hơi mờ.

### Chọn giữa chất lượng và bộ nhớ

- Ưu tiên thư viện image-loading có size resolver tính theo crop/scale.
- Nếu tự triển khai, đặt tiêu chí **đúng pixel để hiển thị** và ngân sách.
- Không vì một trường hợp crop mà luôn tải nguyên ảnh 4K.
- Đo chất lượng dưới density/màn hình thật; một thumbnail nhìn rõ trên emulator không bảo đảm phù hợp màn hình density cao.

## 29. Zoom ảnh cực lớn: preview khác full resolution

Một màn hình chi tiết có thể cần **phóng to bản đồ, sơ đồ, biên lai nhiều chữ hoặc ảnh panorama**. Nếu người dùng zoom đến mức đọc từng pixel, thumbnail 1.200 px không đủ. Nhưng decode toàn bộ 30–100 MP vào một bitmap duy nhất cũng có thể không phù hợp.

### Hai cấp độ dữ liệu

1. **Preview vừa màn:** decode bounded toàn ảnh, ví dụ tối đa 2–4 MP tùy thiết bị.
2. **Vùng đang zoom:** decode một **region/tile** có kích thước giới hạn cho vùng nhìn thấy.

Các tile có thể có:

```text
tile 0,0: 512 × 512
tile 0,1: 512 × 512
tile 1,0: 512 × 512
...
```

Khi zoom/pan, chỉ giữ một số tile cần nhìn hoặc sắp nhìn trong một cache có ngân sách.

### BitmapRegionDecoder và thư viện subsampling

Android có API/khả năng region decoding trên một số đường xử lý ảnh; có thể dùng thư viện subsampling được bảo trì hoặc API nền tảng phù hợp. Nhưng không phải **mọi** định dạng/provider/codec đều hỗ trợ random access/region như nhau. Với nguồn cloud chỉ cung cấp stream một chiều, có thể cần copy local/tiền xử lý trước.

**Không tuyên bố “bật zoom” là lý do decode full ảnh ngay khi mở màn hình.** Hiển thị preview nhanh trước, chỉ tăng độ chi tiết theo nhu cầu.

## 30. Thumbnail trên đĩa và preview ở RAM là hai lớp cache

Một app có thể dùng:

- **File gốc** lưu ở provider/app-private storage.
- **Thumbnail file** lưu ở cache của app với kích thước/định dạng rõ.
- **Bitmap RAM cache** chỉ giữ những thumbnail/preview được dùng gần đây.
- **Room metadata** để biết asset nào thuộc note, trạng thái và generation.

### Vì sao lưu thumbnail file?

Nếu một danh sách có 300 attachment, việc decode lại từ file gốc 12 MP mỗi lần mở app có thể tốn CPU/I/O. Một thumbnail file 256 px giúp giảm nhu cầu decode từ nguồn lớn trong lần sau.

### Nhưng cache file không phải nguồn dữ liệu duy nhất

Directory cache có thể bị hệ thống/app xóa. Nếu thumbnail mất, app phải có đường tái tạo từ nguồn gốc còn truy cập được; nếu nguồn gốc đã bị thu hồi quyền và không có bản app-private, phải báo rõ lỗi.

### Cache invalidation

Khi ảnh được thay mới hoặc edit/crop/rotate, key thumbnail cần thay (generation/revision). Dùng tên file cố định `thumb.jpg` cho mọi account dễ tạo rò/stale; đặt key gồm account/attachment và revision được kiểm chứng.

## 31. Room chỉ lưu metadata/đường dẫn, không lưu bitmap 400 MiB

Ví dụ entity:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "note_attachments",
    primaryKeys = ["accountId", "attachmentId"],
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "syncStatus"])
    ]
)
data class AttachmentEntity(
    val accountId: String,
    val attachmentId: String,
    val noteId: String,
    val sourceUri: String,
    val appPrivateFileName: String?,
    val mimeType: String?,
    val displayName: String?,
    val sourceWidth: Int?,
    val sourceHeight: Int?,
    val originalSizeBytes: Long?,
    val thumbnailRevision: Long,
    val syncStatus: String
)
```

### Chú ý thiết kế

- `accountId` và `noteId` xác định ownership của file/note.
- `sourceUri` là locator, **không phải** quyền vĩnh viễn hay bí mật xác thực.
- `appPrivateFileName` nên là tên ngẫu nhiên đã kiểm, không tự ghép đường dẫn từ dữ liệu user không tin cậy.
- `sourceWidth/sourceHeight` là metadata phục vụ UI, nhưng cần được revalidate nếu source thay đổi.
- `originalSizeBytes` là optional: provider có thể không trả hoặc thay đổi sau này.
- `thumbnailRevision` dùng invalidation.
- `syncStatus` phân biệt chưa upload, đang chờ, đã server ACK hoặc lỗi.
- Không đặt `ByteArray` ảnh lớn, `Bitmap` hoặc `ImageBitmap` làm cột BLOB chỉ vì “Room tiện”.

### Khi nào BLOB có thể hợp lý?

Một icon/ảnh đã nén rất nhỏ có thể lưu BLOB theo thiết kế. Nhưng **ảnh đính kèm lớn** thường nên ở file storage/URI và Room lưu metadata. BLOB lớn làm DB, backup, WAL, query và I/O nặng, đồng thời khiến mỗi lần tải row dễ kéo theo dữ liệu không cần thiết.

## 32. Metadata từ provider có thể không đáng tin hoặc không đầy đủ

Với `ContentResolver.query`, có thể lấy `OpenableColumns.DISPLAY_NAME` và `SIZE` để hiển thị:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns

data class ProviderFileInfo(
    val displayName: String?,
    val reportedSizeBytes: Long?
)

fun queryProviderFileInfo(
    resolver: ContentResolver,
    uri: Uri
): ProviderFileInfo {
    val projection = arrayOf(
        OpenableColumns.DISPLAY_NAME,
        OpenableColumns.SIZE
    )

    return resolver.query(
        uri, projection, null, null, null
    )?.use { cursor ->
        if (!cursor.moveToFirst()) {
            ProviderFileInfo(null, null)
        } else {
            val nameIndex = cursor.getColumnIndex(
                OpenableColumns.DISPLAY_NAME
            )
            val sizeIndex = cursor.getColumnIndex(
                OpenableColumns.SIZE
            )

            val name =
                if (nameIndex >= 0 &&
                    !cursor.isNull(nameIndex)
                ) cursor.getString(nameIndex)
                else null

            val size =
                if (sizeIndex >= 0 &&
                    !cursor.isNull(sizeIndex)
                ) cursor.getLong(sizeIndex)
                else null

            ProviderFileInfo(name, size)
        }
    } ?: ProviderFileInfo(null, null)
}
```

### Không tin `displayName` làm đường dẫn an toàn

Tên file có thể dài, chứa ký tự đặc biệt hoặc mô tả nội dung riêng tư. Không dùng nó làm tên file vật lý ngoài vùng app, làm key SQL hoặc path để gọi `File(filesDir, displayName)` mà không kiểm. Dùng ID ngẫu nhiên/cố định hợp lệ và lưu displayName chỉ để hiện UI sau khi escape/redaction phù hợp.

### Không tin size là giới hạn RAM

Ngay cả provider báo `SIZE=8 MiB`, ảnh vẫn có thể chứa 100 triệu pixel. Quyết định bộ nhớ decode phải dựa trên **kích thước pixel/target và budget**.

## 33. Sao chép ảnh vào app-private storage theo stream

Nếu muốn upload file sau nhiều ngày hoặc không thể persist URI permission, app có thể tạo **bản sao bền vững** từ nguồn user chọn. Cần cân nhắc thêm dung lượng lưu trữ, quyền riêng tư và backup policy.

### Copy với buffer cố định

```kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID

fun copyImageIntoAppStorage(
    resolver: ContentResolver,
    uri: Uri,
    attachmentDir: File
): File {
    if (!attachmentDir.exists() &&
        !attachmentDir.mkdirs()
    ) {
        throw IOException("Không tạo được thư mục ảnh")
    }

    val destination = File(
        attachmentDir,
        UUID.randomUUID().toString() + ".original"
    )
    val temp = File.createTempFile(
        "import-", ".partial", attachmentDir
    )

    try {
        resolver.openRequiredInputStream(uri).use { input ->
            FileOutputStream(temp).use { output ->
                input.copyTo(
                    output,
                    bufferSize = 64 * 1024
                )
                output.fd.sync()
            }
        }

        if (!temp.renameTo(destination)) {
            throw IOException(
                "Không hoàn tất được bản sao ảnh"
            )
        }

        return destination
    } catch (error: Exception) {
        temp.delete()
        throw error
    }
}
```

### Những gì copy này bảo vệ

- Không tạo `ByteArray` bằng dung lượng toàn file.
- Chỉ có buffer khoảng 64 KiB ở tầng copy của app.
- Ghi file tạm rồi rename sau khi copy thành công.
- Có đường xử lý khi URI mất quyền hoặc file provider hỏng.
- Tránh dùng tên file user cung cấp làm path.

### Những gì code chưa giải quyết

- File copy có thể rất lớn và làm đầy disk. Cần kiểm dung lượng/kích thước cho phép, hạn mức storage và báo tiến độ.
- `File.renameTo` trong cùng thư mục thường phù hợp nhưng cần kiểm result/khả năng atomic theo filesystem; code đã coi thất bại là lỗi.
- **File + Room không thuộc cùng một transaction**. Sau khi copy xong nhưng trước insert Room, process chết có thể để lại orphan file. Cần reconciliation/cleanup theo ID/temp filename.
- Nếu Room commit mà file bị xóa hoặc path thay đổi sau đó, record phải được đưa vào trạng thái cần nguồn khác.
- Không sao lưu file gốc/URI tùy tiện; quyết định theo chính sách backup/retention của note.
- Bản sao ứng dụng thường không cần giữ vô hạn sau khi đã được server ACK và policy đồng bộ cho phép tải lại; dọn theo thỏa thuận user.

## 34. Không làm copy/upload/decode dài trên main thread

Cả ba hành động có thể kéo dài:

1. `ContentResolver.openInputStream` truy cập provider cloud.
2. Decode ảnh nặng dùng CPU/native memory.
3. Copy ảnh lớn dùng disk I/O và có thể chờ source.
4. Upload qua network có thể bị nghẽn/timeout.

### Tầng coroutine

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun importAttachment(
    resolver: ContentResolver,
    uri: Uri,
    dir: File
): File = withContext(Dispatchers.IO) {
    copyImageIntoAppStorage(
        resolver = resolver,
        uri = uri,
        attachmentDir = dir
    )
}
```

### Dispatchers.IO không tự chữa memory

Đưa decode ra khỏi main thread giúp UI không bị block, nhưng nếu có 20 coroutine decode đồng thời thì memory vẫn bùng nổ. Phải kết hợp **size cap + semaphore + cancellation + cache budget**.

### Upload lớn

Không để ViewModel đợi một request hàng phút trong `viewModelScope` nếu user muốn tác vụ tồn tại sau khi rời màn hình. Lưu metadata/command vào Room và dùng WorkManager hoặc cơ chế chuyển dữ liệu phù hợp Android, với điều kiện/quyền được kiểm.

## 35. Upload ảnh gốc không cần Bitmap

Một sai lầm tiêu tốn bộ nhớ:

```kotlin
// SAI: decode rồi encode lại chỉ để upload bản gốc.
val bitmap = BitmapFactory.decodeStream(
    resolver.openRequiredInputStream(uri)
)
val stream = java.io.ByteArrayOutputStream()
bitmap.compress(
    Bitmap.CompressFormat.JPEG,
    90,
    stream
)
api.upload(stream.toByteArray())
```

Nó có thể giữ ảnh gốc thành `Bitmap` hàng trăm MiB **và** một `ByteArrayOutputStream` lớn, lại còn thay đổi chất lượng/metadata.

### Nếu server chấp nhận file gốc

Hãy **stream bytes** từ URI hoặc app-private file:

```text
ContentResolver.openInputStream(uri)
  → fixed-size IO buffer
  → HTTP request body / resumable upload
  → server
```

Không cần decode JPEG/HEIC/PNG thành pixel.

### Khi thật sự cần chuyển đổi ảnh trước upload

Nếu sản phẩm yêu cầu nén kích thước nhỏ, bỏ metadata nhạy cảm hoặc chuẩn hóa định dạng, hãy giải mã vào một **target đã giới hạn** rồi encode lại. Có chính sách chất lượng/định dạng/EXIF, dùng streaming file output, đo peak. Đây là nghiệp vụ khác với “upload nguyên file”.

## 36. OkHttp RequestBody gửi stream với buffer nhỏ

Ví dụ adapter dùng OkHttp/Okio, không giữ toàn bộ file trong RAM:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import okhttp3.MediaType
import okhttp3.RequestBody
import okio.BufferedSink

class ContentUriRequestBody(
    private val resolver: ContentResolver,
    private val uri: Uri,
    private val mime: MediaType?
) : RequestBody() {

    override fun contentType(): MediaType? = mime

    // Provider có thể không có size chính xác.
    override fun contentLength(): Long = -1L

    override fun writeTo(sink: BufferedSink) {
        resolver.openRequiredInputStream(uri).use {
            input ->
            val buffer = ByteArray(64 * 1024)

            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                if (read > 0) {
                    sink.write(buffer, 0, read)
                }
            }
        }
    }
}
```

### Vì sao không dùng readBytes?

Vì mỗi lần `writeTo` chỉ giữ **buffer 64 KiB** tại tầng này, không phải toàn file. Tuy nhiên OkHttp, hệ thống mạng, TLS, server/client multipart hoặc proxy có thể có buffer riêng; phải đo tổng memory.

### Hợp đồng API ảnh hưởng thiết kế

- Server có chấp nhận **chunked transfer** khi không biết content length không?
- Có yêu cầu `Content-Length` cụ thể không?
- Có endpoint resumable/chunk upload không?
- Nếu stream bị lỗi nửa chừng, retry có được mở lại URI hay không?
- Source file có thể thay đổi trong lúc retry không?
- Có idempotency key/ETag/session ID cho upload không?
- Có giới hạn dung lượng và loại MIME không?
- Có yêu cầu scan nội dung bên server và quyền upload theo account không?

**Không phải mọi API chấp nhận request body với contentLength=-1.** Cần điều chỉnh theo hợp đồng; có thể copy vào app-private file để biết size hoặc tạo resumable upload protocol.

## 37. WorkManager chỉ giữ ID, không giữ pixel buffer

Ví dụ WorkRequest:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueAttachmentUpload(
    workManager: WorkManager,
    accountId: String,
    attachmentId: String
) {
    val request =
        OneTimeWorkRequestBuilder<AttachmentUploadWorker>()
            .setInputData(
                workDataOf(
                    "accountId" to accountId,
                    "attachmentId" to attachmentId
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

    workManager.enqueueUniqueWork(
        "attachment-upload:$accountId:$attachmentId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

### Bất biến WorkManager

- `AttachmentUploadWorker` là Worker của ứng dụng, phải triển khai/DI phù hợp.
- `inputData` chỉ mang ID nhỏ; không có bitmap, image bytes, access token hay path bí mật.
- Worker đọc AttachmentEntity trong Room theo account và kiểm URI/file còn tồn tại, credential đúng account.
- Nếu cần upload gốc, dùng stream/copy file, không tự decode full.
- Với retry/cancel/process death, không xóa original pending trước ACK server.
- Nếu nguồn URI mất quyền, chuyển status `NEEDS_SOURCE` và yêu cầu user chọn lại, thay vì lặp vô hạn.
- Nếu token A không có nhưng B active, **không dùng token B để upload attachment của A**.
- Nếu server đã nhận dữ liệu nhưng worker bị kill trước ACK Room, retry/reconcile cùng operation ID.
- `ExistingWorkPolicy.KEEP` có race khi work sắp hoàn tất; Room outbox + reconciliation là nguồn sự thật.

### Không hứa WorkManager chạy tức thì

WorkManager là lịch công việc có ràng buộc/hạn mức. Với upload dữ liệu lớn do user chủ động yêu cầu ngay lập tức, cân nhắc cơ chế thích hợp như UIDT/FGS trên API hỗ trợ và tuân quy tắc foreground/background, thay vì nhồi việc vào màn Compose.

## 38. Account isolation khi lưu và đọc ảnh

Nếu account A và B cùng có `attachmentId=att-42`, chỉ dùng ID trần là không đủ.

### Repository lookup

```kotlin
@androidx.room.Dao
interface AttachmentReadDao {

    @androidx.room.Query(
        """
        SELECT * FROM note_attachments
        WHERE accountId = :accountId
          AND attachmentId = :attachmentId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        attachmentId: String
    ): AttachmentEntity?
}
```

### Cần kiểm hai nơi

1. **UI/Repository:** Không cho màn hình của B hiện preview thumbnail A khi đổi account.
2. **Worker/API:** Không dùng token B gửi file A, server cũng phải kiểm quyền A/note và attachment.

Một image loader dùng memory cache mà key **không gồm accountId/attachment revision** có thể vô tình cho B nhìn thấy thumbnail đã load dưới A. Nếu file path/URI dùng chung giữa account, app còn cần policy quyền local rõ ràng.

### Khi user logout A

- Dừng/huỷ các yêu cầu decode A đang chờ theo policy.
- Không giữ plaintext thumbnail A trong StateFlow được replay sang B.
- Clear/partition cache A khi cần.
- Ẩn nội dung A trong notification/widget/UI B.
- Không đổi owner row A sang B.
- Với dữ liệu doanh nghiệp có retention policy nghiêm ngặt, xóa local copy theo chính sách thay vì giữ vô thời hạn.

## 39. Cancellation: decode có thể không dừng ngay giữa một lời gọi native

Giả sử người dùng cuộn nhanh:

```text
t0: Item A bắt đầu decode.
t1: Item A rời màn hình.
t2: Coroutine A bị cancel.
t3: Decoder native vẫn đang kết thúc.
t4: Decoder trả bitmap đã bounded.
```

Trong một coroutine, cancellation là **hợp tác**. Một hàm blocking như `BitmapFactory.decodeStream` không tự trở thành suspend cancellable chỉ vì được gọi trong `withContext(Dispatchers.IO)`.

### Giảm hậu quả

- Request có **size target** và **pixel budget**.
- Decode concurrency giới hạn.
- Khi đã cancel, không publish kết quả stale lên state mới.
- Đóng InputStream/descriptor đúng lifecycle; ở một số source, đóng stream có thể chặn IO tiếp, nhưng không hứa mọi provider/decoder dừng tức thì.
- Sau decode, kiểm coroutine còn active trước khi đưa bitmap vào cache/UI.
- Với image loader, dựa vào lifecycle/cancel semantics đã được thư viện triển khai và kiểm thử.

### Pseudocode coordinator

```kotlin
suspend fun boundedDecodeForUi(
    decoder: BoundedImageDecoder,
    uri: Uri,
    request: DecodeRequest
): Bitmap {
    kotlinx.coroutines.currentCoroutineContext()
        .ensureActive()

    val bitmap = decoder.decode(uri, request)

    // Nếu cancel trong lúc native decode, không publish kết quả.
    kotlinx.coroutines.currentCoroutineContext()
        .ensureActive()

    return bitmap
}
```

Để đoạn code biên dịch, cần import extension `kotlinx.coroutines.ensureActive`; minh họa này không giải quyết hoàn toàn cleanup bitmap khi cancel sau khi native decode đã trả. Triển khai thật nên dùng cơ chế ownership rõ và tránh recycle bitmap đã được chia sẻ.

## 40. Trạng thái lỗi cần phản ánh đúng nguyên nhân

Một UI có thể dùng:

```kotlin
sealed interface AttachmentImageUiState {
    data object Loading : AttachmentImageUiState

    data class Ready(
        val bitmap: Bitmap
    ) : AttachmentImageUiState

    data object NeedsPermission : AttachmentImageUiState
    data object SourceMissing : AttachmentImageUiState
    data object ImageTooLarge : AttachmentImageUiState
    data object UnsupportedFormat : AttachmentImageUiState

    data class Error(
        val message: String
    ) : AttachmentImageUiState
}
```

### Phân loại tương đối

| Tín hiệu | Khả năng | UX |
| --- | --- | --- |
| `SecurityException` khi mở URI | Grant bị thu hồi/không có quyền | “Chọn lại ảnh để cấp quyền” |
| `FileNotFoundException` | Tệp đã xóa/di chuyển hoặc provider không truy cập | “Không tìm thấy ảnh gốc” |
| `IOException` từ provider | I/O/cloud lỗi tạm thời hoặc source hỏng | “Không đọc được ảnh, thử lại” tùy case |
| `outWidth/outHeight <= 0` | Ảnh không hợp lệ/codec không hỗ trợ | “Định dạng ảnh không hỗ trợ” |
| Bounds vượt policy | Ảnh cực lớn/có thể gây quá tải | “Ảnh vượt giới hạn hỗ trợ” |
| `ImageDecoder.DecodeException` | Decode lỗi theo API/codec | Fallback và chẩn đoán an toàn |
| Bitmap sau decode vượt budget | Decoder output bất thường | Không cache; tăng bảo vệ/giảm target |
| Nguồn chưa có khi offline | Cloud provider cần mạng | “Ảnh hiện chưa khả dụng ngoại tuyến” |

Không log full `uri.toString()`/note body hoặc provider credentials vào crash telemetry.

### Hạn chế bắt Throwable

Không catch `Throwable` chung và coi mọi lỗi là “ảnh hỏng”: `OutOfMemoryError` là tình trạng nghiêm trọng, thread/process có thể không đủ tài nguyên để render fallback. Phòng ngừa bằng **bounded decode** tốt hơn.

## 41. Cân nhắc ảnh đã sửa, crop, rotate hoặc filter

Nếu người dùng muốn crop/rotate/edit ảnh, có hai mô hình:

1. **Không phá hủy ảnh gốc:** lưu tham số crop/rotation/filter và render preview bounded; khi export/upload, tạo file derivative kích thước/chất lượng được chọn.
2. **Lưu bản biến đổi:** tạo tệp mới bằng pipeline có target size, quyền/metadata riêng và lưu cùng attachment revision.

### Không giữ cả chuỗi intermediate bitmap khổng lồ

Ví dụ xấu:

```text
full original decode → full rotated bitmap →
full cropped bitmap → full filtered bitmap →
full JPEG encode buffer → upload
```

Có thể yêu cầu nhiều lần memory peak cực lớn. Một pipeline an toàn:

```text
Header/bounds → bounded decode →
small/region-based transform →
encode streaming → derivative file →
Room attachment revision/outbox
```

### Chất lượng có thể quan trọng

Nếu attachment là tài liệu quét có chữ nhỏ, downsample quá mạnh sẽ làm OCR hoặc zoom không đọc được. Tách **preview để xem nhanh** khỏi **bản gốc giữ đầy đủ**; đừng ghi đè original chỉ vì thumbnail cần 160 px.

## 42. Ảnh nhiều frame, animated GIF/WebP và video poster

Một URI MIME image có thể chứa **nhiều frame**. Nếu image loader tự động giữ animation decode, CPU/RAM có thể tăng khi list cuộn.

### Chính sách

- Trong danh sách ghi chú, thường chọn **ảnh đại diện tĩnh** hoặc animation chỉ chạy khi hiện và được phép.
- Không decode toàn bộ frame của GIF lớn vào RAM bằng một danh sách bitmap không giới hạn.
- Khi dùng `ImageDecoder.decodeDrawable` cho animated drawable, cần lifecycle và stop animation khi UI rời màn hình.
- Với video, dùng media thumbnail API/thư viện phù hợp thay vì đọc video thành bitmap bằng `BitmapFactory`.
- Nếu UX yêu cầu animated sticker, đặt ngân sách frame/cache riêng và test khi nhiều widget/list item hoạt động đồng thời.

## 43. Quan sát bộ nhớ: đừng chỉ nhìn Java heap

Android có nhiều vùng cấp phát:

- Managed heap của Java/Kotlin object.
- Native allocations, decoder buffers.
- Graphics/bitmap texture allocations, có thể nằm ngoài một số heap counters.
- Render/Compose UI, image cache.
- Disk cache và file memory map.
- Memory của media/provider process riêng nếu có.

### Công cụ đo

- Android Studio **Memory Profiler**: allocation, Java/Kotlin/native theo hỗ trợ, snapshot.
- **System Trace / Perfetto**: jank, CPU decode, frame timing.
- Device/emulator nhiều mức RAM, density, API.
- Quan sát dropped frames, GC pause, cold-start-to-first-thumbnail.
- Log metric tổng hợp có redaction, không log nội dung ảnh/URI.

### Thông số nên theo dõi

| Metric | Dùng để |
| --- | --- |
| `decoded_width_px/height_px` | Phát hiện request decode vượt target |
| `bitmap_allocation_bytes` | Tính memory kết quả |
| `concurrent_decodes` | Phát hiện pipeline quá rộng |
| `thumbnail_cache_size_bytes` | Bảo đảm cache giới hạn |
| `decode_latency_ms` | Độ trễ hiện ảnh |
| `time_to_first_thumbnail_ms` | UX cold start |
| `image_decode_failure_by_reason` | Phân biệt format, permission, I/O |
| `uri_permission_error_count` | Phát hiện grant hết hạn |
| `oom_crash_rate` | Theo dõi vấn đề hệ thống |
| `render_jank_frames` | Ảnh hưởng UI |
| `upload_peak_buffer_bytes` | Tránh upload tích trữ file trong RAM |

Không dùng `Runtime.getRuntime().freeMemory()` làm bằng chứng duy nhất: tổng footprint/native/GPU còn cần đo.

## 44. Ví dụ thiết lập ngân sách cho thiết bị yếu

Giả định **một chiến lược minh họa**, không phải preset Android:

```text
Thiết bị: RAM thấp, app cần giữ UI và Room.
Thumbnail target: <= 480 × 480 px
Thumbnail pixel budget: 300 000 pixels
Preview target: <= 1 600 × 1 200 px
Preview pixel budget: 2 000 000 pixels
Số decode cùng lúc: 1–2
RAM thumbnail cache: tối đa 8–16 MiB
Ảnh gốc: file/URI, không giữ bitmap trong ViewModel
```

### Ước lượng preview

```text
1 600 × 1 200 × 4 = 7 680 000 bytes
                    ≈ 7.32 MiB
```

Hai preview cùng lúc đã ~14.6 MiB output, chưa kể native/graphics/decoder và cache. Một thiết bị yếu có thể cần giảm tiếp giới hạn hoặc chỉ decode một ảnh tại một thời điểm.

### Không chỉ tăng app heap

Một `largeHeap` lớn hơn có thể làm GC pause dài và vẫn không bảo vệ khỏi native/GPU allocation. Cải thiện kiến trúc **giảm số pixel**, **giới hạn concurrency** và **giải phóng reference** thường có giá trị hơn.

## 45. Tránh memory leak ở Activity, ViewModel và callback

Nguồn leak phổ biến:

- Singleton cache giữ `Activity` context.
- ViewModel giữ một bitmap preview 30 MP sau khi user rời note.
- Callback image loader giữ reference đến một Composable/Activity đã bị hủy.
- Observer/collector không gỡ theo lifecycle.
- Danh sách lịch sử ảnh đã xem giữ tất cả bitmap bằng list.
- `StateFlow` replay ảnh cũ dù account đã chuyển.
- Ghi `Bitmap` vào singleton chỉ để “khỏi decode lần nữa”.

### Phòng tránh

1. Cache/repository dùng `applicationContext` khi cần context dài hạn.
2. ViewModel giữ ID/URI/metadata, không giữ full bitmap.
3. UI request key theo account/attachment/revision/size.
4. Để thư viện image loader quản lý cancellation/ref-count.
5. Xóa/partition cache phù hợp khi account/logout.
6. Không lưu large bitmap vào `rememberSaveable`.
7. Không tái dùng một `Bitmap` đã bị recycle.
8. Dùng tool memory profiling để kiểm references còn sống sau back navigation.

### Các cache liên tầng

Image loader thường đã có memory cache. Không nhất thiết tự thêm một `LruCache` thứ hai quanh ảnh mà thư viện đang quản lý; double caching có thể tăng memory mà không cải thiện UX.

## 46. Unit test cho phép tính inSampleSize

Logic chọn sample nên là **hàm thuần** để test nhanh, không cần Android emulator.

### Test JUnit

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ImageSamplingTest {

    @Test
    fun largeImageToPreviewNeedsPowerOfTwoSample() {
        val sample = calculateSampleSize(
            sourceWidth = 12_000,
            sourceHeight = 9_000,
            requestedWidth = 1_200,
            requestedHeight = 900
        )
        assertEquals(16, sample)
    }

    @Test
    fun exactQuarterResolutionUsesFour() {
        val sample = calculateSampleSize(
            sourceWidth = 4_000,
            sourceHeight = 3_000,
            requestedWidth = 1_000,
            requestedHeight = 750
        )
        assertEquals(4, sample)
    }

    @Test
    fun smallImageIsNotUpscaledDuringSampling() {
        val sample = calculateSampleSize(
            sourceWidth = 320,
            sourceHeight = 240,
            requestedWidth = 1_000,
            requestedHeight = 800
        )
        assertEquals(1, sample)
    }

    @Test
    fun extremeThumbnailHasLargeSample() {
        val sample = calculateSampleSize(
            sourceWidth = 12_000,
            sourceHeight = 9_000,
            requestedWidth = 160,
            requestedHeight = 160
        )
        assertEquals(128, sample)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsZeroTargetDimension() {
        calculateSampleSize(
            4_000,
            3_000,
            0,
            600
        )
    }
}
```

### Vì sao expected=16?

Vì code dùng **chiến lược sample lũy thừa hai bảo thủ**, không chọn tỉ lệ tùy ý 10. Nó giảm đến mẫu 16 để không vượt 1.200 × 900. Nếu sản phẩm muốn output gần target hơn, thiết kế thuật toán/decoder khác và cập nhật test theo hợp đồng mới.

### Test pixel budget

```kotlin
@Test
fun limitsDecodedPixelsWhenViewTargetIsHuge() {
    val sample = fitSampleToPixelBudget(
        sourceWidth = 12_000,
        sourceHeight = 9_000,
        requestedWidth = 10_000,
        requestedHeight = 10_000,
        maxDecodedPixels = 1_000_000L
    )

    assertEquals(16, sample)

    val pixels =
        ((12_000L + sample - 1) / sample) *
        ((9_000L + sample - 1) / sample)

    org.junit.Assert.assertTrue(
        pixels <= 1_000_000L
    )
}
```

Đây là hàm **kiểm thuật toán ước lượng**, không phải test chính decoder Android trả đúng số pixel. Cần instrumentation với ảnh thật cho phần đó.

## 47. Property-based test: không tràn và không vượt budget

Ngoài các ví dụ cụ thể, thử nhiều hình dạng khác nhau:

- 1×1, 100×100.
- 4.000×3.000.
- 12.000×9.000.
- 40.000×1.000 panorama.
- 1.000×40.000 ảnh dài.
- Nhiều target 64, 256, 1.200 và 4.000 px.
- Budget pixel 100.000, 500.000, 2.000.000, 4.000.000.

### Invariant

```text
For every valid request:
  sample >= 1
  sample is power of two
  estimatedOutputWidth >= 1
  estimatedOutputHeight >= 1
  estimatedPixels <= maxDecodedPixels
  no Int multiplication overflow
  no infinite loop
```

### Tại sao phải thử ảnh panorama?

Một hàm chỉ xét tổng số pixel mà bỏ giới hạn chiều rộng có thể tạo bitmap rất dài, vượt giới hạn texture hoặc gây render lỗi. Ngược lại, hàm chỉ xét cạnh lớn có thể lãng phí bộ nhớ đối với ảnh có tỷ lệ thông thường. **Cả chiều/cạnh và pixel budget đều có ích.**

## 48. Instrumentation test: BitmapFactory không trả bitmap nguyên kích thước

Dùng một fixture ảnh lớn có kích thước pixel được xác nhận (không nhất thiết file dung lượng quá lớn), và kiểm:

1. `readImageBounds` đọc được kích thước gốc.
2. `inJustDecodeBounds` không trả bitmap pixel.
3. `decodeBoundedBitmap` cho target nhỏ thành công.
4. `bitmap.width/height` ở cỡ mong đợi theo sampling.
5. `bitmap.width * bitmap.height <= maxDecodedPixels`.
6. Bộ nhớ của result không tăng theo kích thước gốc như full decode.
7. Đóng stream sau cả pha metadata và pha decode.
8. Decode lại một lần nữa không để nguồn descriptor bị leak.

### Pseudocode test

```kotlin
@Test
fun decoderDoesNotReturnOriginalHugeBitmap() {
    val uri = fixtureUri(
        "photo_12000x9000.jpg"
    )

    val bitmap = decodeBoundedBitmap(
        resolver = context.contentResolver,
        uri = uri,
        request = DecodeRequest(
            targetWidthPx = 1_200,
            targetHeightPx = 900,
            limits = ImageDecodeLimits(
                maxDecodedPixels = 2_000_000L
            )
        )
    )

    val pixels = bitmap.width.toLong() *
        bitmap.height.toLong()

    assertTrue(pixels <= 2_000_000L)
}
```

`fixtureUri` và `context` là thành phần **hạ tầng test do dự án cung cấp**. Test cần chuẩn bị URI thật mà ContentResolver trong instrumentation có thể đọc; không chỉ dựng `Uri.parse("content://missing")` rồi kỳ vọng có file.

### Không dùng fixture bí mật của người dùng

Tạo dữ liệu ảnh test không nhạy cảm, có license phù hợp, kiểm kích thước và checksum. Không commit ảnh riêng tư hay địa chỉ GPS thật vào repository để test.

## 49. Kiểm thử nguồn URI không ổn định

Một ứng dụng đọc ảnh do người dùng chọn có thể gặp:

| Nguồn/lỗi | Điều cần kiểm |
| --- | --- |
| URI trỏ file đã xóa | `FileNotFoundException`, placeholder rõ |
| Grant bị thu hồi | `SecurityException`, hướng chọn lại |
| Provider trả `null` stream | Không crash, báo không mở được |
| Provider đọc header được nhưng lần mở lại lỗi | Không giả định stream thứ hai luôn thành công |
| Cloud image chưa tải về | Loading/retry/timeout, không block main |
| Tệp MIME image nhưng bytes không phải ảnh | Bounds invalid/decoder failure, không chấp nhận bừa |
| JPEG bị cắt đoạn | Không hiển thị bitmap lỗi như ảnh hợp lệ |
| PNG alpha | Không ép RGB_565 làm mất alpha |
| EXIF rotate 90/270/mirror | Preview hiển thị đúng hướng theo pipeline |
| AVIF/HEIC không được codec phiên Android hỗ trợ | Unsupported/fallback rõ |
| Provider báo SIZE rất nhỏ nhưng dimensions cực lớn | Chặn theo pixel budget |
| Tệp nguồn thay đổi sau khi lưu URI | Invalid cache key/revision hoặc yêu cầu chọn lại |
| Photo Picker URI cần dùng trong background | Persist/copy theo contract, không đoán quyền |
| Source file lớn hơn storage còn trống | Copy thất bại sạch, không tạo record COMPLETED |

### Các assert cần quan tâm

Không tạo bitmap full, không làm UI ANR, không leak stream, không giữ partial output trong Room như thành công, không retry vô hạn khi người dùng phải cấp lại quyền.

## 50. Compose stress test: LazyColumn cuộn qua hàng chục ảnh

Kịch bản:

```text
List có 60 ghi chú.
Mỗi ghi chú một ảnh gốc 12 MP.
Trong 15 giây người dùng cuộn nhanh qua toàn bộ list.
Sau đó mở chi tiết, Back, cuộn ngược lại.
```

### Assert về behavior

- Số decode đồng thời không vượt policy (ví dụ 2).
- Thumbnail mỗi item có target size phù hợp, không decode bitmap gốc.
- Khi item rời composition, không phát kết quả sai vào item mới được reuse.
- Stable key gắn account + attachment ID.
- Không có ảnh A hiển thị thoáng qua khi đổi sang account B.
- Memory tăng rồi ổn định theo cache budget; không tăng không giới hạn theo số item đã xem.
- Không có ANR/jank đáng kể theo tiêu chí hiệu năng đã chọn.
- Placeholder/error state không bị mắc ở Loading khi source lỗi.
- Khi quay lại item vừa xem, cache giúp tránh decode lặp không cần thiết.

### Chọn thiết bị thử

Ít nhất có thiết bị/emulator RAM thấp, density cao và một thiết bị thực theo `minSdk/targetSdk`. Nếu chỉ thử trên flagship với heap dư dả, rất dễ bỏ sót vấn đề.

### Profiler có thể thay đổi hiệu năng

Instrumentation/profiler làm tăng overhead; dùng cả **debug profiling** và thử nghiệm release-like build để hiểu tác động thực. Không so thời gian decode giữa các thiết bị khác nhau mà không ghi thông số.

## 51. Test upload gốc từ WorkManager không giải mã bitmap

Tạo fake server nhận request body qua streaming protocol và kiểm:

1. Worker đọc attachment record đúng `accountId`.
2. Mở URI/app-private file thành stream.
3. Request không tạo `Bitmap`/`ImageBitmap` cho nhiệm vụ chỉ upload.
4. Size/progress được ghi theo bytes đã truyền hoặc server ACK theo hợp đồng.
5. Khi mạng mất, outbox giữ pending và retry/backoff đúng.
6. Khi server đã commit nhưng client timeout, retry cùng operation/session ID.
7. Khi file source mất quyền, trạng thái `NEEDS_SOURCE` và người dùng chọn lại.
8. Khi A logout, worker không lấy token B gửi file A.
9. Khi server trả 403, không tự diễn giải thành “ảnh không decode được”.
10. Khi server ACK revision cũ, không đánh dấu attachment/note revision mới SYNCED.

### Test memory đặc biệt

Một file nén ~100 MiB nhưng decode ra hơn 200 MiB không nên tạo mức tăng RAM tương ứng **chỉ vì upload**. So sánh metric cấp phát giữa:

```text
Test A: stream file gốc, 64 KiB buffer
Test B: readBytes + full decode (anti-pattern)
```

Test B chỉ nên làm trong môi trường kiểm soát và file/thiết bị phù hợp, không cố gây OOM thật trên thiết bị người dùng.

## 52. Process death, Activity recreation và đổi tài khoản

Ba trường hợp khác nhau:

| Tình huống | Điều có thể mất | Điều phải còn |
| --- | --- | --- |
| Activity recreation | Compose state/transient references | Room attachment metadata và note |
| Process death | Memory bitmap cache, ViewModel, in-flight decode | File/URI quyền hợp lệ, Room outbox, WorkManager metadata |
| Logout A/Login B | State UI A và quyền đang active A | Metadata owner của file A không đổi theo policy |
| Clear app data/uninstall | App-private files, Room, grants có thể mất | Không hứa khôi phục nếu chưa sync/backup |
| Restore sang máy khác | Grant/key/path không tự di chuyển đầy đủ | Cần reauth/reselect/restore có chủ đích |

### Không lưu Bitmap vào SavedStateHandle để vượt process death

Sau process death, app sẽ **decode lại từ nguồn bền vững với target size**. Đó là hành vi đúng. Cố serialize full bitmap vào `Bundle` chỉ chuyển rủi ro memory sang Binder/saved state.

### Khi quay lại màn chi tiết

1. ViewModel nhận `attachmentId`.
2. Repository đọc Room metadata theo account.
3. Image loader tạo request preview size.
4. Nếu source URI không còn được cấp quyền, hiển thị lựa chọn chọn lại.
5. Không reuse một `Bitmap` từ process cũ vì nó không còn tồn tại.

## 53. Các lỗi phổ biến và cách chẩn đoán

| Sai lầm | Hệ quả | Thay bằng |
| --- | --- | --- |
| Tính RAM theo size JPEG trên đĩa | Đánh giá thấp allocation | `width × height × bpp` và peak |
| `BitmapFactory.decodeStream` full cho thumbnail | Dễ OOM | Bounds + sample hoặc ImageDecoder target |
| Decode full rồi resize | Peak đã xảy ra | Giảm pixel **trước** khi cấp phát |
| `readBytes()` toàn bộ file ảnh | Giữ file nén lớn trong RAM | Stream/buffer cố định |
| Không dùng `Long` khi nhân pixels | Overflow, chặn sai | Long và input validation |
| Chỉ giới hạn cạnh ngắn | Panorama gây memory lớn | Max dimension + total pixels |
| Dùng `inSampleSize=1` mọi nơi | Decode dư thừa | Theo target thực |
| Đặt requested size bằng ảnh gốc | Library decode quá lớn | Cấp target layout cụ thể |
| Hiển thị ảnh 160dp nhưng request original | Lãng phí/GPU pressure | Size resolver đúng |
| Ép RGB_565 với PNG alpha | Mất trong suốt | Config phù hợp nguồn |
| Không xử lý EXIF | Ảnh dọc xoay sai | Orientation-aware pipeline |
| Xoay full bitmap rồi mới scale | Peak gấp đôi | Decode bounded trước rotate |
| Giữ bitmap trong ViewModel | Vòng đời dài, leak | State giữ URI/ID/metadata |
| Giữ full bitmap trong SavedStateHandle | Transaction too large | Chỉ ID, load lại |
| Mỗi LazyColumn item tạo decoder queue riêng | Không có giới hạn tổng | Application-scoped concurrency limiter |
| Cache không có ngân sách | Memory tăng theo lịch sử | LruCache/image-loader budget |
| Tự recycle bitmap còn render | Lỗi canvas/UI | Quản lý ownership/ref-count |
| Chỉ đo Java heap | Bỏ native/GPU memory | Profiler và process footprint |
| Không đóng InputStream | Leak descriptor/IO | `use` cho mọi pha |
| Dùng `File(uri.path)` với content URI | Không truy cập được | ContentResolver |
| Cho rằng Photo Picker grant mãi mãi | Worker không đọc được về sau | Persist khi hỗ trợ/copy file |
| Copy file bằng readBytes | RAM cao và disk pressure | Buffered streaming copy |
| Room chứa BLOB ảnh gốc lớn | DB/WAL/backup nặng | Metadata + file |
| Worker dùng Bitmap để upload original | RAM cao, recompress vô ích | Stream bytes gốc |
| Lưu token trong WorkRequest Data | Rò credential | Credential provider theo account |
| Dùng token B gửi ảnh A | Rò dữ liệu | Account-scoped lookup/credential |
| Widget/notification hiện tên file nhạy cảm | Lộ riêng tư | Redaction, privacy policy |
| Bật largeHeap rồi coi đã sửa | Che triệu chứng, rủi ro vẫn còn | Pixel/concurrency/cache budget |
| Catch OOM rồi retry full | Crash lặp/không ổn định | Bảo vệ trước decode |
| Cache dùng URI làm key duy nhất | Stale/cross-account | Account + revision + size |
| Chỉ test ảnh vài trăm pixel | Bỏ lỗi sản xuất | Fixtures 12MP–108MP, panorama, corrupt |
| Chỉ test emulator cao cấp | Không thấy low-RAM/jank | Device test đa cấu hình |
| Biến decode callback thành network sync | UI block/lifecycle khó | Room outbox + WorkManager |

## 54. Quy trình triển khai từng bước

1. **Định nghĩa use case:** thumbnail, preview, zoom, chỉnh ảnh hay upload.
2. **Chọn URI API:** Photo Picker/SAF với phạm vi quyền tối thiểu.
3. **Quyết định độ bền nguồn:** grant lâu dài khi hỗ trợ hoặc copy vào app-private storage.
4. **Thiết kế Room metadata:** account, attachment, source, MIME, bounds, revision, status.
5. **Đặt giới hạn source:** max dimension, pixel count và policy unsupported format.
6. **Lấy target pixel thật:** Compose layout/density và crop policy.
7. **Đặt pixel budget:** mỗi thumbnail/preview và tổng memory footprint.
8. **Decode bounded:** `inJustDecodeBounds` + `inSampleSize` hoặc `ImageDecoder.setTargetSize`.
9. **Xử lý EXIF và format:** orientation, alpha, metadata bất thường.
10. **Đưa decode ra khỏi main thread**, đồng thời dùng semaphore/bounded executor.
11. **Cache theo budget và key đúng account/revision/size**; không double cache không cần thiết.
12. **Hiển thị Loading/Ready/Error** trong UI, tránh lỗi silent và ảnh stale.
13. **Giữ file gốc riêng**, không ghi đè bởi thumbnail.
14. **Upload gốc qua streaming** bằng WorkManager/giải pháp transfer phù hợp.
15. **Xử lý cancellation và process death:** Room/outbox và nguồn file bền, không dựa bitmap RAM.
16. **Kiểm thử** ảnh lớn, provider lỗi, EXIF, low RAM, rapid scroll, account switch và server ACK.
17. **Đo hiệu năng release-like**: memory peak/native/GPU, decode latency, jank, retry.
18. **Cấu hình privacy/backup** và kiểm chính sách Google Play phù hợp nội dung ảnh.

## 55. Bài thực hành

### Bài 1 — Tính RAM thực

Ảnh A có kích thước 12.000×9.000, file JPEG nén 11 MiB. Ảnh B có kích thước 4.000×3.000, file JPEG nén 6 MiB.

**Yêu cầu:** tính số byte bitmap `ARGB_8888` mỗi ảnh. Nếu cả hai cùng được decode full và giữ trong RAM, khoảng bao nhiêu MiB chỉ cho bitmap output? Vì sao 17 MiB tổng dung lượng file không phải câu trả lời?

### Bài 2 — Thumbnail 160×120

Người dùng chỉ cần xem ảnh A trong một thumbnail 160×120. Hãy tính số pixel và bộ nhớ ARGB_8888 của thumbnail chính xác 160×120. So với giải mã full ảnh A, tiết kiệm xấp xỉ bao nhiêu lần?

### Bài 3 — inSampleSize

Với ảnh 12.000×9.000, target 1.200×900, chạy thuật toán `calculateSampleSize` đã cho. Kết quả là bao nhiêu? Vì sao thuật toán không chọn 10?

### Bài 4 — inJustDecodeBounds

Một developer dùng:

```kotlin
val options = BitmapFactory.Options()
val bitmap = BitmapFactory.decodeStream(
    resolver.openRequiredInputStream(uri),
    null,
    options
)
val width = bitmap?.width
```

Điều gì thiếu để biết kích thước mà không decode pixel? Khi đã có bounds, vì sao phải mở lại stream mới?

### Bài 5 — Overflow

Code:

```kotlin
val bytes = width * height * 4
```

Với ảnh cực lớn, giải thích vì sao kết quả có thể sai. Viết phiên bản an toàn bằng `Long`.

### Bài 6 — Panorama

Một ảnh 40.000×1.000 được yêu cầu hiện trên ô 500×500. Vì sao chỉ kiểm `height <= 2.000` là không đủ? Đề xuất hai giới hạn bổ sung.

### Bài 7 — Content URI

Picker trả `content://provider/documents/1234`. Developer viết `File(uri.path!!)` rồi upload. Vì sao thất bại? Nên dùng API nào và cần gì nếu upload sẽ xảy ra vài ngày sau?

### Bài 8 — EXIF

Ảnh chụp dọc lưu pixel 4.000×3.000 và EXIF orientation rotate 90. Nếu pipeline resize sai thứ tự, điều gì xảy ra? Đề xuất đường xử lý memory-safe.

### Bài 9 — Ảnh PNG có alpha

Tại sao ép mọi bitmap sang `RGB_565` có thể khiến ảnh sticker không còn đúng? Nếu muốn tiết kiệm RAM, ưu tiên bước nào trước?

### Bài 10 — LazyColumn 30 ảnh

Mỗi item tạo `CoroutineScope(Dispatchers.IO).launch` để decode ảnh mà không có giới hạn chung. Khi cuộn nhanh, tác động bộ nhớ là gì? Thiết kế một decoder coordinator giới hạn đồng thời.

### Bài 11 — Coil/AsyncImage

Một composable có `AsyncImage(model=uri)` nhưng layout không có kích thước bounded; ứng dụng thường decode ảnh rất lớn. Nêu cách xác định size target, cache key và các phép đo cần kiểm.

### Bài 12 — Compose state

ViewModel lưu `MutableStateFlow<Bitmap?>` của ảnh 50MP. Sau khi chuyển màn hình, memory không giảm. Giải thích vấn đề vòng đời và thay state bằng model nào.

### Bài 13 — Room BLOB hay file?

Người dùng đính kèm ảnh 80 MiB. Vì sao không nên mặc định lưu toàn bộ bytes vào cột BLOB của Room? Thiết kế entity metadata và file storage phù hợp.

### Bài 14 — Upload không decode

WorkManager cần tải file gốc lên server. Developer decode ảnh thành Bitmap rồi compress lại, tạo một `ByteArrayOutputStream` để gửi. Nêu ba rủi ro và cách stream đúng.

### Bài 15 — URI mất quyền

App lưu URI vào Room, vài ngày sau Worker chạy nhưng `openInputStream` ném `SecurityException`. Có nên retry vô hạn hoặc yêu cầu quyền đọc toàn thư viện không? Đề xuất cách xử lý trạng thái và UX.

### Bài 16 — Hai tài khoản

Attachment thuộc account A còn pending. B đang active, cache thumbnail có key chỉ là `attachmentId`, Worker lấy `currentToken()`. Nêu hai lỗi bảo mật độc lập và cách sửa.

### Bài 17 — Process death

Ứng dụng đã lưu Room metadata và app-private original file, nhưng bitmap preview trong RAM bị mất khi process chết. Điều gì cần được khôi phục? Có nên serialize Bitmap vào `SavedStateHandle` không?

### Bài 18 — Đo memory

Bạn có thiết bị 2 GiB RAM. Thử cuộn qua 50 ảnh lớn, thấy Java heap khá thấp nhưng app vẫn bị kill sau vài lượt zoom. Nêu những vùng cấp phát/metric ngoài Java heap phải xem, cùng giải pháp kiến trúc.

### Bài 19 — Source URI cloud

Một cloud provider mất mạng sau khi pha đọc bounds thành công nhưng trước pha decode. Cần xử lý exception, loading/error state và thời gian request thế nào? Vì sao không đọc file cloud trên main thread?

### Bài 20 — Thiết kế kiểm thử tổng hợp

Lập 12–15 test bao gồm:

- Ảnh 108 MP và target thumbnail nhỏ.
- Panorama.
- JPEG EXIF rotate/mirror.
- PNG alpha.
- URI không còn quyền.
- Provider trả stream null.
- File hỏng, MIME giả.
- Cuộn LazyColumn nhanh.
- Decode cancellation.
- Account switch.
- Low-memory device.
- WorkManager upload original bằng streaming.
- Server ACK timeout/retry.
- Process death/URI persistence.
- Cache invalidation khi attachment revision đổi.

Với mỗi test, chỉ rõ **budget pixel, bộ nhớ peak dự kiến, trạng thái UI/Room và số HTTP request** khi có liên quan.

## 56. Tự đối chiếu

**Bài 1:** A = 12.000×9.000×4 = **432.000.000 bytes ≈ 412 MiB**. B = 4.000×3.000×4 = **48.000.000 bytes ≈ 45,8 MiB**. Cả hai là **480.000.000 bytes ≈ 457,8 MiB** chưa tính buffer/cache. Dung lượng file JPEG nén không phải số pixel giải mã.

**Bài 2:** 160×120 = 19.200 pixel; ARGB_8888 cần **76.800 bytes ≈ 75 KiB**. Tỷ lệ 108.000.000 / 19.200 = **5.625 lần** về pixel/output bytes.

**Bài 3:** Thuật toán power-of-two bảo thủ trả **16**, vì sample 8 cho 1.500×1.125, vẫn vượt target; sample 16 xuống khoảng 750×562. Muốn sát target dùng decoder/chiến lược scaling có budget.

**Bài 4:** Đặt `inJustDecodeBounds=true`, `decodeStream` sẽ không trả bitmap đầy đủ, đọc `outWidth/outHeight`. Mở stream mới do content-provider stream không bảo đảm rewind.

**Bài 5:** `Int` có thể overflow khi nhân width×height×4; ép từng cạnh sang `Long` trước phép nhân: `width.toLong() * height.toLong() * 4L`.

**Bài 6:** 40.000×1.000 có 40 triệu pixel và chiều dài có thể vượt giới hạn render. Kiểm **maxSourceDimension**, **totalSourcePixels** và target/decoded pixel budget.

**Bài 7:** `content://` là provider URI, không phải filesystem path. Dùng `ContentResolver.openInputStream`, và khi cần nền lâu dài, persist grant nếu contract/provider hỗ trợ hoặc copy qua stream vào app-private storage.

**Bài 8:** Decode full rồi xoay làm peak có thể gấp đôi bitmap lớn. Đọc orientation, tính target thích hợp, decode bounded rồi rotate bitmap nhỏ hoặc dùng image loader orientation-aware.

**Bài 9:** `RGB_565` không hỗ trợ alpha như ARGB_8888; sticker mất trong suốt và màu có thể banding. Ưu tiên giảm số pixel/target và concurrency.

**Bài 10:** Có thể hàng chục decode cùng lúc, làm peak memory tăng mạnh. Dùng application/repository-scoped `Semaphore` (ví dụ 1–2), target pixel budget, cancel stale request và cache giới hạn.

**Bài 11:** Cấp kích thước composable/size resolver hoặc request size rõ, chọn cache key theo account+attachment+revision+size; đo bitmap output, decode concurrency, cache bytes và peak memory/native/GPU.

**Bài 12:** ViewModel giữ pixel buffer lâu hơn màn hình; state flow replay/cached ảnh cũ. Chỉ giữ `attachmentId`, URI/metadata và trạng thái; UI/image loader xử lý bitmap bounded theo lifecycle.

**Bài 13:** BLOB lớn làm DB/WAL/query/backup nặng. Lưu metadata/account/URI/file path/revision/status trong Room và file trong app-private storage có lifecycle/backup policy.

**Bài 14:** Full decode tốn RAM, recompress thay nội dung/chất lượng/EXIF, ByteArrayOutputStream tạo buffer lớn. Stream file gốc bằng buffer cố định/RequestBody phù hợp server, không tạo bitmap.

**Bài 15:** Thiếu quyền là lỗi cần user action, không phải retry mạng vô hạn. Đưa attachment `NEEDS_SOURCE`, thông báo chọn lại/cấp lại grant; không tự xin quyền toàn thư viện nếu chỉ cần một URI.

**Bài 16:** Cache key thiếu account có thể phát thumbnail A trong UI B; Worker currentToken B gửi file A là lỗi authorization. Partition key/account, xác minh session, dùng credentialFor(A), server kiểm quyền.

**Bài 17:** Recreate repository từ Room/file URI, giải mã preview bounded khi cần. Không lưu full bitmap vào `SavedStateHandle` vì Bundle không dành cho dữ liệu pixel lớn.

**Bài 18:** Kiểm native/graphics memory, texture/cache, decoder intermediate allocation, concurrent decodes, GPU limits và frame jank; giảm target, tile zoom, cache budget và concurrency.

**Bài 19:** Hai pha có thể đọc từ nguồn không ổn định; báo lỗi provider/network rõ, cho thử lại theo policy, không block main. Không được coi bounds đọc được là toàn file sẵn sàng.

**Bài 20:** Test tách pure Kotlin sample, Android instrumentation decode thật, fake ContentProvider/SAF permission, Compose list scroll, fake server streaming và process recreation. Mỗi test cần assert ảnh không vượt budget, không request lẫn account, không mất pending record và không report synced trước ACK.

## 57. Checklist trước khi phát hành

| Hạng mục | Điều cần xác minh |
| --- | --- |
| Quyền chọn ảnh | Photo Picker/SAF đúng phạm vi, không xin toàn bộ media vô cớ |
| Content URI | Không dùng `File(uri.path)`; mở bằng ContentResolver |
| Grant lâu dài | Persist khi được hỗ trợ hoặc app-private copy khi cần |
| Bounds | Đọc trước bằng inJustDecodeBounds/header |
| Pixel budget | Max dimension + source pixel + decoded pixel |
| Target size | Phù hợp Compose layout/density/ContentScale |
| BitmapFactory | `inSampleSize`, mở stream mới, check output |
| ImageDecoder | `setTargetSize`, allocator và API phù hợp |
| Format | JPEG/PNG/HEIC/AVIF/WebP theo thiết bị; fallback |
| EXIF | Orientation/mirror đúng mà không xoay full bitmap |
| Alpha | Không ép RGB_565 sai nhu cầu |
| Zoom | Preview bounded + tile/region khi cần |
| Cache RAM | Có budget, partition theo account/revision/size |
| Decode concurrency | Có giới hạn dùng chung trong repository |
| Cancellation | Không publish stale result |
| Compose | Không giữ full bitmap trong ViewModel/Bundle |
| UI errors | Có trạng thái thiếu quyền, file mất, ảnh hỏng/quá lớn |
| Room | Metadata/file locator, không nhét raw large BLOB |
| File copy | Buffer cố định, temp file, cleanup orphan |
| WorkManager | Stream original, Data chỉ ID, account scope |
| Server | Idempotency/ACK, quyền trên từng attachment |
| Offline | Original/source còn truy cập được sau process death |
| Privacy | EXIF, file names, cache, logs, notifications được xử lý |
| Backup | App-private file/grant/key retention có chính sách |
| Low RAM | Test thiết bị yếu, nhiều ảnh, zoom, scroll |
| Profiling | Java + native/GPU memory, decode latency, jank |
| QA | Kiểm code/version thực ở bước chuyên môn riêng |

## 58. Ghi nhớ

**Một file ảnh nén nhỏ vẫn có thể biến thành bitmap hàng trăm MiB khi giải mã.** Ảnh 12.000×9.000 pixel ở `ARGB_8888` cần khoảng **412 MiB** chỉ cho một bitmap output, nhưng thumbnail 160×120 chỉ cần khoảng **75 KiB**. Vì vậy, không decode full rồi mới resize: hãy **đọc bounds trước, chọn target đúng kích thước màn hình, đặt pixel budget và downsample ngay trong decoder**.

Với Android, URI từ Photo Picker/SAF phải được xử lý qua **ContentResolver** và có chính sách quyền truy cập bền vững nếu công việc còn chờ sau nhiều ngày. Dùng `BitmapFactory.Options.inJustDecodeBounds`/`inSampleSize` hoặc `ImageDecoder.setTargetSize`, xử lý EXIF/định dạng đặc biệt, giới hạn decode đồng thời và quản lý cache theo ngân sách. Trong **Jetpack Compose**, ViewModel nên giữ metadata/URI/ID, còn image loader tạo thumbnail đúng size và hủy request cũ theo lifecycle.

**Room giữ metadata và outbox; WorkManager chỉ cần đọc/stream tệp gốc để upload, không phải giải mã thành bitmap.** Nếu ảnh thuộc tài khoản A nhưng B đang active, không dùng credential B; lỗi URI/permission và lỗi server authorization cũng phải được xử lý tách biệt. Khi process chết, khôi phục từ file/Room và decode lại **phiên bản nhỏ cần hiển thị**, không cố sao lưu bitmap lớn vào Bundle.

**Bất biến phải kiểm thử:** với bất kỳ ảnh đính kèm hợp lệ nào được hỗ trợ, một thumbnail hoặc preview phải có **số pixel và số decode đồng thời nằm trong ngân sách đã công bố**, không phụ thuộc ảnh gốc lớn tới đâu; đồng thời UI vẫn hoạt động khi mất quyền URI, đổi tài khoản, mất mạng hoặc process được tạo lại.
