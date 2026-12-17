# Giảm cấp phát và tải ảnh theo kích thước hiển thị

## Mục tiêu học tập

Bài học thuộc chương **Tối ưu và tương thích** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android với Kotlin, Jetpack Compose, ViewModel và luồng dữ liệu; lưu ghi chú trong Room, đồng bộ offline-first với WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Chủ đề chính là **giảm các lần cấp phát đối tượng và giải mã hình ảnh ở kích thước phù hợp với vùng hiển thị**. Trong ứng dụng **Sổ tay học tập**, mỗi ghi chú có thể có một ảnh đính kèm chụp từ camera hoặc chọn qua Photo Picker. Một ảnh gốc hàng nghìn pixel thường chỉ xuất hiện dưới dạng thumbnail nhỏ trong danh sách. Nếu giải mã toàn bộ ảnh ở mỗi hàng rồi thu nhỏ bằng layout, CPU, bộ nhớ Java/native/graphics và hoạt động GC có thể tăng dù màn hình trông vẫn bình thường.

Sau bài này, bạn có thể:

1. Tính dung lượng ảnh **sau giải mã** từ `width × height × bytesPerPixel`, phân biệt với dung lượng JPEG/PNG/WebP/HEIF trên đĩa.
2. Đổi kích thước hiển thị từ `dp` sang `px` theo `density`, không nhầm với `sp` hoặc dùng một kích thước hardcode cho mọi màn hình.
3. Phân biệt **decode/downsample**, **resize**, **crop**, **scale khi vẽ** và **thumbnail lưu riêng**; biết bước nào thực sự giúp tránh cấp phát pixel gốc.
4. Đọc Memory Profiler, allocation tracking, heap/Native Memory và system trace để nhận diện ảnh giải mã quá lớn, GC dồn dập và dropped frames.
5. Dùng **Coil 3 `AsyncImage`** trong Jetpack Compose để loader tính size theo constraints và `ContentScale`, thay vì tự tạo `Bitmap` toàn kích thước.
6. Khi buộc phải tự giải mã, dùng `BitmapFactory.Options.inJustDecodeBounds` và `inSampleSize` cho thiết bị hỗ trợ, hoặc `ImageDecoder.setTargetSize` từ API 28.
7. Xây hàm tính sample size an toàn với kích thước bất thường, aspect ratio, yêu cầu crop/fit, lỗi URI, format và dữ liệu ảnh không đáng tin cậy.
8. Giảm allocation trên đường nóng của Compose: tránh tạo bitmap/adapter/formatter/collection mỗi recomposition hay mỗi draw frame; dùng `remember`, `drawWithCache`, stable lazy keys khi có ích và chỉ sau khi đo.
9. Giữ bitmap khỏi ViewModel/Room/WorkManager; lưu URI/ID/metadata và tải ảnh theo lifecycle của consumer.
10. Đặt chính sách cache/concurrency cho thumbnail và màn chi tiết mà không giữ ảnh độ phân giải lớn vô hạn.
11. Kiểm thử khi xoay màn hình, đổi kích thước cửa sổ/tablet, mật độ khác, mất quyền đọc URI, offline và thay ảnh với cùng ID.
12. So sánh trước/sau bằng benchmark có đối chứng: dung lượng decoded, allocation rate, GC, jank, thời gian cuộn và chất lượng ảnh.
13. Giải bài thực hành với số liệu chính xác, mã Kotlin và ma trận nghiệm thu.

**Kết luận cốt lõi:** *Một ảnh trông nhỏ trên màn hình không có nghĩa bitmap bên trong cũng nhỏ. Tối ưu đúng là **biết ô hiển thị cần bao nhiêu pixel trước khi decode**, đồng thời tránh tái tạo vật thể đắt tiền trên các đường cập nhật UI liên tục.*

---

## 1. Tình huống Sổ tay: 30 ảnh trong danh sách ghi chú

### 1.1. Triệu chứng thực tế

Người dùng có 30 ghi chú đính kèm ảnh chụp. Trong màn hình danh sách:

~~~text
Ảnh gốc của note-17: 4000 × 3000 px
Định dạng trên đĩa: JPEG
Ảnh preview trên màn hình: 120 × 90 dp
Mật độ thiết bị: density = 3.0
Vùng hiển thị tương đương: 360 × 270 px

Người dùng vuốt nhanh danh sách:
  - UI khựng mỗi khi nhiều hàng vào viewport.
  - Memory/native allocations tăng.
  - GC xuất hiện dày hoặc graphics memory tăng.
  - Khi xoay/tablet resize có thể tải lại ảnh.
~~~

Cần phân biệt:

- **Thumbnail trên UI** là viewport; không nói kích thước pixel buffer đã decode.
- **Ảnh gốc** còn cần cho màn xem chi tiết, xuất/chia sẻ hoặc lưu trữ; giảm decoded thumbnail **không đồng nghĩa xóa ảnh gốc**.
- **Danh sách 30 ghi chú** không nhất thiết tải 30 bitmap đồng thời. Lazy layouts và image loader có thể chỉ tải vùng đang thấy; đo số request/bitmap thật.
- **Thời gian scroll chậm** có thể do nhiều nguyên nhân như Room query, recomposition, decode trên main thread, hiệu ứng ảnh, disk/network; cần đo trước khi sửa.

### 1.2. Ước lượng pixel memory

Giả sử bitmap dùng cấu hình `ARGB_8888`, 4 bytes/pixel:

\[
\mathrm{Bytes}=\mathrm{widthPx}\times\mathrm{heightPx}\times4
\]

| Bitmap | Số pixel | Pixel bytes (ARGB_8888) | MiB xấp xỉ |
|---|---:|---:|---:|
| Ảnh gốc `4000×3000` | 12.000.000 | 48.000.000 | 45,78 MiB |
| Bản sample `500×375` | 187.500 | 750.000 | 0,715 MiB |
| Bitmap đúng viewport `360×270` | 97.200 | 388.800 | 0,371 MiB |
| Bản cực nhỏ `120×90` | 10.800 | 43.200 | 0,041 MiB |

Các con số là **pixel storage tính toán**, không phải tổng toàn bộ heap/PSS/graphics: decode buffer trung gian, row stride/alignment, hardware buffers, cache và cấu trúc Java/Kotlin còn tốn thêm. 1 MiB = 1.048.576 byte; không nhầm MiB với MB (1.000.000 byte).

**Điều quan trọng:** JPEG gốc có thể chỉ vài trăm KiB hoặc vài MB trên đĩa, nhưng khi decode thành `ARGB_8888`, số pixel quy định kích thước xấp xỉ — không lấy file size để dự báo decoded memory. Với `RGBA_F16`, tính theo 8 bytes/pixel; với `RGB_565` thường 2 bytes/pixel nhưng đánh đổi độ chính xác màu/alpha. Không chuyển bitmap sang RGB_565 một cách mù quáng nếu ảnh có alpha/chất lượng màu cần giữ.

### 1.3. Tính cho nhiều thumbnail

Giả định **12 ảnh thực sự đồng thời tồn tại** và chưa tính cache/overhead:

~~~text
12 × ảnh gốc 4000×3000 ARGB_8888
  = 12 × 48,000,000 bytes
  = 576,000,000 bytes
  ≈ 549.32 MiB

12 × bitmap đúng viewport 360×270
  = 12 × 388,800 bytes
  = 4,665,600 bytes
  ≈ 4.45 MiB

Hệ số pixel-memory lý thuyết
  = 576,000,000 / 4,665,600
  ≈ 123,46 lần
~~~

Đây là **so sánh giả định đồng thời**, không phải khẳng định Co​​il/Android sẽ nhất thiết giữ 12 bản gốc ở một thời điểm. Một loader phù hợp thường chỉ giải mã khi cần và reuse/cache kết quả; kết luận hiệu năng cần đo.

### 1.4. Mô hình “trông nhỏ ≠ decode nhỏ”

~~~mermaid
flowchart LR
    Source[Ảnh nén 4000×3000] --> Bad[Giải mã 4000×3000]
    Bad --> Draw[Canvas/Compose vẽ vào ô 360×270]
    Draw --> BadMemory[Giữ ~45.78 MiB pixel mỗi ảnh]

    Source --> Bounds[Biết target 360×270 trước khi decode]
    Bounds --> Sample[Downsample/resize khi giải mã]
    Sample --> Good[Bitmap ~360×270 hoặc sample gần đúng]
    Good --> GoodMemory[Giảm pixel memory và decode work]
~~~

**`Modifier.size(120.dp, 90.dp)` tự nó chỉ đổi kích thước layout**; nếu bạn đã dùng `BitmapFactory.decodeStream` full-size rồi gọi `Image(bitmap.asImageBitmap())`, layout không quay ngược thời gian để giảm allocation đã xảy ra.

---

## 2. Đơn vị kích thước, mật độ màn hình và tỉ lệ ảnh

### 2.1. dp và px

Ở Android:

\[
\mathrm{targetPx}\approx\mathrm{sizeDp}\times\mathrm{density}
\]

Ví dụ cùng card `120.dp × 90.dp`:

| Density | Target width px | Target height px |
|---|---:|---:|
| 1,0 | 120 | 90 |
| 2,0 | 240 | 180 |
| 3,0 | 360 | 270 |
| 3,5 | 420 | 315 |

Không hardcode `targetWidthPx=120` vì đó là **dp**, không phải pixel. `sp` dành cho kích thước chữ; đừng dùng `sp` cho ảnh. Kích thước target của loader phải phản ánh **constraints thật** của Composable/View sau layout, bao gồm adaptive grid và split-screen.

### 2.2. Kotlin tính px từ Dp

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp

@Composable
fun thumbnailSizePx(): Pair<Int, Int> {
    val density = LocalDensity.current
    return with(density) {
        // Ví dụ khi ô thumbnail có kích thước cố định
        // 120×90 dp; với layout responsive nên đọc
        // actual constraints từ image loader.
        120.dp.roundToPx() to 90.dp.roundToPx()
    }
}
~~~

**Giải thích:** với ô cố định có thể tính được px; trong production, nếu width phụ thuộc số cột, font scaling, window resizing hoặc `fillMaxWidth()`, tốt hơn giao cho image loader xác định từ layout constraints — như `AsyncImage` của Coil. Việc gọi một hàm `@Composable` để chỉ đổi dp→px không nên dẫn tới tự giải mã ảnh trong composition.

### 2.3. FIT so với CROP

Giả sử ảnh gốc `4000×3000` (4:3), viewport `360×360` (1:1):

- `ContentScale.Fit`: ảnh nằm trọn ô, kích thước hiển thị `360×270`, dư khoảng trống theo chiều dọc.
- `ContentScale.Crop`: ảnh lấp đầy `360×360`, quy mô vẽ cần khoảng `480×360` trước crop, phần ngoài khung bị cắt.
- `ContentScale.FillBounds`: kéo giãn để lấp ô có thể làm méo tỉ lệ; không dùng nếu muốn giữ hình dạng.
- `ContentScale.Inside`: có thể tránh phóng đại ảnh nhỏ; semantics khác `Fit`.

**Quan trọng:** mục tiêu decode phải phù hợp `ContentScale` và tỉ lệ nguồn. Nếu bạn chọn target `360×360` nhưng muốn crop một ảnh 4:3, một decoder/loader có thể chọn bản `480×360` để không thiếu pixels. Đừng ép xuống `360×270` rồi phóng lớn để crop mà không cân nhắc độ sắc nét.

### 2.4. Những khái niệm không đồng nhất

| Khái niệm | Tác động | Có giảm full-size decode đã làm không? |
|---|---|---|
| `Modifier.size` hoặc `ImageView.layoutParams` | Đổi kích thước hiển thị | **Không**, nếu decode gốc đã diễn ra |
| `ContentScale.Crop` | Cách scale/cắt khi vẽ | Chỉ giảm decode nếu loader dùng nó chọn request size |
| `BitmapFactory.inSampleSize` | Downsample trong decode | **Có**, khi decoder hỗ trợ |
| `ImageDecoder.setTargetSize` | Yêu cầu kích thước output trước decode | **Có**, theo hỗ trợ decoder/codec |
| Coil `AsyncImage` | Request size theo constraints và content scale | **Có**, theo pipeline/decoder |
| `Bitmap.createScaledBitmap(full,...)` | Tạo bitmap mới từ ảnh đã decode | **Không** tránh full allocation/peak ban đầu |
| Lưu thumbnail file riêng | Tái sử dụng ảnh nhỏ nhiều lần | Có nếu đọc thumbnail thay cho full |
| Chỉ nén lại JPEG quality thấp | Giảm bytes trên đĩa/network | **Không chắc** giảm decoded pixel memory |

---

## 3. Xác định điểm gây cấp phát trước khi tối ưu

### 3.1. Có ba con đường tạo áp lực bộ nhớ

1. **Pixel buffers:** mỗi ảnh decoded quá lớn; trên các phiên bản Android mới, pixel buffers thường nằm ở native memory hoặc graphics memory, trong khi Java wrapper nhỏ.
2. **Object churn:** mỗi lần scroll/recomposition tạo `List`, `Path`, `Brush`, `Bitmap`, `ImageRequest` hoặc lambda mới không cần thiết; GC phải thu hồi nhiều đối tượng nhỏ.
3. **Reference retention:** cache/collector/listener/Composable/Activity/Worker giữ bitmap không còn cần thiết; đó là vấn đề vòng đời hoặc caching strategy, khác với allocation rate cao.

Một ứng dụng có thể gặp cả ba cùng lúc. Đừng gộp “giảm cấp phát” với “đã sửa memory leak” nếu chưa phân tích reference paths.

### 3.2. Công cụ và phép đo thích hợp

| Công cụ | Dùng để xem | Điều cần cảnh giác |
|---|---|---|
| Android Studio **Memory Profiler** | Java/native/graphics memory, allocation, heap dump | Profiler có overhead; debug khác release |
| Allocation tracking | Class allocations, stack dẫn đến object churn | Allocation nhỏ đôi khi không quan trọng; cần tần suất |
| Heap dump | Đối tượng còn reachable, retained/reference graph | Không đo trực tiếp toàn bộ native/GPU allocations |
| System Trace / Perfetto | Lịch CPU, GC pause, rendering, I/O, frames | Cần correlation tới thao tác UI |
| Compose Layout Inspector | Recomposition/layout diagnostics | Số recomposition cao chưa chắc gây jank |
| Macrobenchmark/JankStats | Frame timing/jank của hành trình người dùng | Test nhiều lần, thiết bị và build ổn định |
| Network profiler/cache metrics | Bytes/request/cache hits, 404/timeout | File size khác pixel memory |
| Test thumbnail dimensions | `Bitmap.width/height`, config, `allocationByteCount` | Hardware bitmap và wrapper không luôn phản ánh total PSS |

### 3.3. Cách đo có đối chứng

~~~text
Build:      release/profileable, không đổi build config giữa các lượt.
Device:     emulator/máy thật giống nhau, API level/density cố định.
Dataset:    100 note, 60 note có ảnh, cùng URI và kích thước.
Scenario:
   1. Cold start rồi mở danh sách.
   2. Scroll đầu → cuối → đầu 3 lần.
   3. Mở detail note-17.
   4. Trở lại list, rotate/resize và lặp.
Baseline:
   đo memory peak / allocation count / GC / frame times.
Change:
   chuyển full decode sang target-size loading.
After:
   chạy lại chính xác thao tác, so biến động và độ nét.
~~~

Không so một lần debug run trước sửa với một lần release run sau sửa rồi kết luận chênh lệch thuộc riêng kỹ thuật giảm ảnh. Thiết lập người dùng, cache warm/cold, device load, network và độ phân giải đầu vào phải giống nhau.

### 3.4. Đặt giả thuyết có thể kiểm chứng

Không viết “Coil sẽ làm app nhanh gấp 10 lần”. Hãy viết:

> “Ở danh sách preview 120×90 dp, nhiều ảnh 4000×3000 được giải mã full-size mỗi lần hàng vào viewport. Chuyển request sang size theo constraints sẽ giảm decoded pixels đáng kể; đo trước/sau bằng allocation trace, kích thước bitmap và frame jank trong cùng scroll path.”

Nếu trace chỉ ra bottleneck chính nằm ở Room query blocking UI hoặc ảnh không hề được decode full-size, cần đổi giả thuyết chứ không tiếp tục tối ưu ảnh theo quán tính.

---

## 4. Coil 3 AsyncImage: tải ảnh theo kích thước UI

### 4.1. Vì sao không nên tự decode trong Composable?

Một pipeline tốt sẽ lấy nguồn URI/URL, đọc metadata, tính kích thước mong muốn từ layout, decode/downsample, áp dụng orientation, cache và render. Khi UI rời viewport, loader có thể quản lý request theo lifecycle phù hợp.

~~~mermaid
flowchart TD
    Source[URI hoặc URL ảnh] --> Size[Đọc target từ Compose constraints]
    Size --> Header[Kiểm header và hướng ảnh]
    Header --> Decode[Downsample trước khi tạo bitmap]
    Decode --> Cache[Memory/disk cache đúng size]
    Cache --> View[Render thumbnail]
    View --> Scroll[Lazy item rời viewport]
    Scroll --> Lifecycle[Quản lý request và cache]
~~~

Sai:

~~~kotlin
@Composable
fun BadThumbnail(
    uri: Uri,
    context: Context = LocalContext.current
) {
    val bitmap = context.contentResolver
        .openInputStream(uri)
        ?.use { BitmapFactory.decodeStream(it) }

    bitmap?.let {
        Image(
            bitmap = it.asImageBitmap(),
            contentDescription = null,
            modifier = Modifier.size(120.dp, 90.dp)
        )
    }
}
~~~

Code trên thực hiện I/O/giải mã trong composition và không yêu cầu downsample; bitmap gốc có thể lên tới hàng chục MiB. Recomposition còn có thể lặp việc decode. Dù UI chỉ vẽ ở 120dp, thao tác decode và memory peak đã xảy ra.

### 4.2. Cài đặt Coil 3

~~~kotlin
// build.gradle.kts, dự án đã cấu hình alias/version catalog.
dependencies {
    implementation(libs.coil.compose)
    // Chỉ khi cần tải HTTP(S) bằng Coil 3:
    implementation(libs.coil.network.okhttp)
}
~~~

Coil 3 dùng group `io.coil-kt.coil3`, ví dụ artifact `coil-compose`, `coil-network-okhttp`. Alias phải được định nghĩa theo cùng một phiên bản Coil và version Android/Compose được dự án hỗ trợ. URI ảnh local không cần mạng nhưng cần quyền đọc hợp lệ; HTTP ảnh thì cần fetcher/network module. Với dependency/version cụ thể, đối chiếu docs Coil đang dùng.

### 4.3. Thumbnail cố định 120×90 dp

~~~kotlin
import android.net.Uri
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage

@Composable
fun NoteThumbnail(
    uri: Uri,
    description: String?
) {
    AsyncImage(
        model = uri,
        contentDescription = description,
        contentScale = ContentScale.Crop,
        modifier = Modifier.size(120.dp, 90.dp)
    )
}
~~~

`AsyncImage` tính request size dựa trên **constraints của Composable và `ContentScale`**, khác cách tự giải mã ảnh gốc. Output size có thể gần kích thước target, không nhất thiết bằng từng pixel do decoder và codec. Nếu thumbnail mang thông tin, có `contentDescription` mô tả phù hợp; với ảnh trang trí có thể để `null`.

### 4.4. Fallback khi ảnh bị xóa hoặc mất quyền URI

~~~kotlin
import androidx.compose.ui.res.painterResource

@Composable
fun NoteThumbnailSafe(
    imageUri: Uri?,
    modifier: Modifier = Modifier
) {
    AsyncImage(
        model = imageUri,
        contentDescription = null,
        contentScale = ContentScale.Crop,
        modifier = modifier.size(120.dp, 90.dp),
        placeholder = painterResource(
            R.drawable.note_image_placeholder
        ),
        error = painterResource(
            R.drawable.note_image_unavailable
        ),
        fallback = painterResource(
            R.drawable.note_image_placeholder
        )
    )
}
~~~

`R.drawable.*` ở đây là resources của ứng dụng cần tạo sẵn trong project. Placeholder nên là vector/shape/ảnh nhỏ, không dùng một ảnh 4000×3000 khác làm placeholder. Lỗi URI không được chặn người dùng xem và lưu ghi chú văn bản.

### 4.5. Layout thay đổi trên tablet hoặc split-screen

~~~kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.aspectRatio
import coil3.compose.AsyncImage

@Composable
fun ResponsiveNotePreview(
    uri: Uri,
    modifier: Modifier = Modifier
) {
    AsyncImage(
        model = uri,
        contentDescription = null,
        contentScale = ContentScale.Crop,
        modifier = modifier
            .fillMaxWidth()
            .aspectRatio(4f / 3f)
    )
}
~~~

Trong giao diện responsive, ô có thể rộng hơn trên tablet nhưng hẹp hơn trong split-screen. Hãy để loader lấy **constraints thực** hoặc truyền size resolver phù hợp, không hardcode `360×270` cho mọi thiết bị. Với custom layout constraints **không giới hạn**, phải đặt max bounds/size cụ thể; nếu resolver không có target hữu hạn, có thể tải original size tùy loader.

### 4.6. Nếu phải dùng Painter: rememberConstraintsSizeResolver

Theo hướng dẫn Coil 3, `rememberAsyncImagePainter(model = uri)` mặc định không tự suy kích thước từ constraints như `AsyncImage`. Khi cần Painter riêng, khai và gắn resolver:

~~~kotlin
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import coil3.compose.rememberAsyncImagePainter
import coil3.compose.rememberConstraintsSizeResolver
import coil3.request.ImageRequest

@Composable
fun ThumbnailPainter(uri: Uri) {
    val sizeResolver = rememberConstraintsSizeResolver()

    val painter = rememberAsyncImagePainter(
        model = ImageRequest.Builder(
            LocalContext.current
        )
            .data(uri)
            .size(sizeResolver)
            .build()
    )

    Image(
        painter = painter,
        contentDescription = null,
        contentScale = ContentScale.Crop,
        modifier = Modifier
            .size(120.dp, 90.dp)
            .then(sizeResolver)
    )
}
~~~

Với Compose Multiplatform, Coil có `LocalPlatformContext`; mẫu trên dùng Android Compose `LocalContext.current`. Tránh dùng `SubcomposeAsyncImage` trong mọi hàng `LazyColumn` nếu không cần slot API vì subcomposition có chi phí riêng; `AsyncImage` thường là lựa chọn mặc định.

### 4.7. Cache key và dữ liệu đổi mà URI giữ nguyên

~~~kotlin
data class NoteImageRef(
    val uri: Uri,
    val revision: Long
)
~~~

Khi ảnh thay nội dung nhưng URI không đổi, cần chính sách versioned URI/cache key hoặc invalidation theo loader. Nếu không, cache có thể trả thumbnail cũ. Ngược lại, thêm timestamp ngẫu nhiên vào URL ở **mỗi lần recomposition** gây cache miss và decode lại không cần thiết. Metadata `revision` chỉ được tăng khi nguồn ảnh thực sự đổi.

### 4.8. Một row tách dữ liệu và bitmap

~~~kotlin
data class NoteRowUi(
    val id: String,
    val title: String,
    val imageUri: Uri?
)

@Composable
fun NoteRow(note: NoteRowUi) {
    Row {
        note.imageUri?.let { uri ->
            NoteThumbnail(
                uri = uri,
                description = "Ảnh của ${note.title}"
            )
        }
        Text(text = note.title)
    }
}
~~~

Ví dụ cần thêm imports `Row`/`Text` ở module UI. Tối ưu quan trọng là state chỉ giữ URI/ID và image loader quản lý pixel memory; đừng thay bằng `List<Bitmap>` trong ViewModel.

---

## 5. LazyColumn, cache và cấp phát theo viewport

### 5.1. Stable key và content type

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable

@Composable
fun NotesList(notes: List<NoteRowUi>) {
    LazyColumn {
        items(
            items = notes,
            key = { it.id },
            contentType = { "note-row" }
        ) { note ->
            NoteRow(note)
        }
    }
}
~~~

- `LazyColumn` chỉ compose/layout các phần cần cho viewport và một phần cache tùy implementation; không tự tạo tất cả hàng cho 10.000 notes.
- `key` ổn định giúp giữ state đúng hàng khi insert/delete/reorder.
- `contentType` giúp reuse tương thích; nếu có note row/header/photo row, dùng loại khác nhau.
- Lazy list không loại bỏ tự động mọi bitmap khỏi **memory cache** khi item rời màn hình; cache hợp lý giúp cuộn ngược nhanh.
- Stable key **không đảm bảo** ảnh được decode đúng size nếu Composable tự gọi BitmapFactory full-size.

### 5.2. Đừng sort/map dữ liệu lớn mỗi recomposition

Sai:

~~~kotlin
@Composable
fun SlowNotesList(notes: List<NoteRowUi>) {
    // Có thể tạo List mới và sort mỗi recomposition.
    NotesList(notes.sortedBy { it.title })
}
~~~

Tốt hơn nếu `notes` là immutable/replacement model:

~~~kotlin
import androidx.compose.runtime.remember

@Composable
fun CachedSortedNotes(notes: List<NoteRowUi>) {
    val sorted = remember(notes) {
        notes.sortedBy { it.title }
    }
    NotesList(sorted)
}
~~~

Nếu input là mutable list bị thay nội dung in-place, `remember(notes)` có thể dùng dữ liệu cũ. Với danh sách lớn, tốt hơn sort/filter ở repository/ViewModel theo luồng `Flow` với chính sách cập nhật rõ ràng; không lạm dụng `remember` để che vấn đề data modeling.

### 5.3. Không giữ bitmap trong Room/ViewModel/SavedStateHandle

~~~kotlin
// SAI: vừa giữ pixel buffer lâu, vừa khó restore.
data class BadNotesUiState(
    val thumbnails: List<android.graphics.Bitmap>
)

// ĐÚNG hơn cho data/state:
data class NoteImageMetadata(
    val noteId: String,
    val imageUri: String,
    val imageRevision: Long,
    val sourceWidthPx: Int?,
    val sourceHeightPx: Int?
)
~~~

Room lưu URI/ID/metadata; ViewModel phát `StateFlow` của model gọn; Coil nạp ảnh khi UI hiển thị. Không đưa `Bitmap` hoặc ByteArray ảnh lớn vào SavedStateHandle/Bundle/WorkManager Data; chỉ lưu ID cần khôi phục.

### 5.4. Nên tạo thumbnail file riêng khi nào?

Nếu ảnh được dùng thường xuyên ở một kích thước cố định, server/CDN có thể cung cấp thumbnail đúng size. Với ảnh local, có thể tạo derivative thumbnail **một lần** khi import, lưu vào app-private storage rồi tái sử dụng, không decode full image trong mọi lần list hiển thị. Tuy nhiên:

- Không làm mất ảnh gốc: detail/export vẫn cần original.
- Thumbnail phải có `revision` liên kết với source để tránh stale.
- Cần cleanup derivative khi note/attachment bị xóa, theo policy user/account.
- Tạo thumbnail ở background, quản lý lỗi và memory budget; đừng làm mọi việc trên main.
- Không cần tạo file derivative nếu Coil cache/downsample đã đủ nhanh và memory không có vấn đề đo được.

---

## 6. Giảm object churn trong Compose

### 6.1. Path/Brush trong drawing phase

Sai nếu tạo `Path` lớn mỗi frame:

~~~kotlin
Modifier.drawBehind {
    val path = Path().apply {
        addRoundRect(
            RoundRect(
                rect = Rect(Offset.Zero, size),
                cornerRadius = CornerRadius(16.dp.toPx())
            )
        )
    }
    drawPath(path, Color.Gray)
}
~~~

Tốt hơn khi thật sự cần caching theo size:

~~~kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.unit.dp

fun Modifier.cachedThumbnailOutline(): Modifier =
    drawWithCache {
        val outline = Path().apply {
            addRoundRect(
                RoundRect(
                    rect = Rect(Offset.Zero, size),
                    cornerRadius = CornerRadius(16.dp.toPx())
                )
            )
        }

        onDrawBehind {
            drawPath(outline, Color.Gray)
        }
    }
~~~

`drawWithCache` cache object khi size/state dependencies không đổi; dùng có mục tiêu cho Path/Brush/Shader tốn chi phí tạo, không áp dụng cho mọi lệnh vẽ đơn giản. Với border trơn, `Modifier.border` và shape dựng sẵn có thể tốt hơn custom draw.

### 6.2. `remember` cho tính toán nặng nhưng phải đúng key

~~~kotlin
@Composable
fun NoteTitle(
    source: String,
    query: String
) {
    val highlighted = remember(source, query) {
        highlightMatches(source, query)
    }
    Text(highlighted)
}
~~~

`highlightMatches` là hàm nghiệp vụ của app; nếu query thay rất nhanh và rendering chậm, hãy dùng profiling và cân nhắc debounce/derived state khi thích hợp. `remember` giữ kết quả trong **composition lifetime**, không phải cache process-wide. Tránh cấp phát list/formatter/regex trên mỗi frame nhưng **không** tối ưu mọi String nhỏ trước khi sửa decode 48 MB.

### 6.3. Đọc state đúng phase

Compose phân biệt composition/layout/draw; nếu một state thay đổi mỗi frame, cân nhắc hạn chế đọc nó ở composition khi mục tiêu là animation/layout/draw. Dùng API modifier dạng lambda hoặc draw phase phù hợp và đo. Đừng xem mọi recomposition là lỗi: một recomposition ngắn có thể rẻ, trong khi decode bitmap hoặc sort list mới là bottleneck.

### 6.4. Không lạm dụng `derivedStateOf`

`derivedStateOf` hữu ích khi nhiều thay đổi input chỉ tạo ít thay đổi output (ví dụ show back-to-top dựa trên `LazyListState.firstVisibleItemIndex`). Nó có overhead riêng và **không giảm pixel memory**. Đừng bao mọi expression vào `derivedStateOf` rồi coi là đã tối ưu.

### 6.5. Nên tối ưu theo thứ tự tác động

1. Tránh giải mã ảnh gốc nếu chỉ cần thumbnail.
2. Bỏ decode/I/O trên main thread, dùng image loader với cancellation/cache.
3. Giới hạn số ảnh/request hoạt động và kiểm memory cache.
4. Giảm cấu trúc dữ liệu/lambda/Path allocations nóng nếu profiling chỉ ra.
5. Tối ưu string/formatter nhỏ chỉ khi có bằng chứng nó đáng kể.

---

## 7. Khi phải tự giải mã: BitmapFactory.inSampleSize

### 7.1. Dùng khi nào?

`BitmapFactory` phù hợp khi:

- App cần decode một bitmap từ file/`ContentResolver` với logic cụ thể mà loader chưa hỗ trợ.
- Cần test tác động của `inSampleSize` trong một ví dụ rõ ràng.
- Tích hợp SDK cũ yêu cầu `android.graphics.Bitmap`.
- Muốn kiểm soát input dimensions và áp budget thủ công.

**Đối với ảnh hiển thị trong Compose thông thường, ưu tiên Coil**. Tự decode đồng nghĩa bạn phải tự lo background threading, URI lifecycle, orientation, format, errors, caching, cancellation và reference ownership.

### 7.2. Bước 1: đọc kích thước mà chưa cấp phát bitmap pixel

~~~kotlin
import android.content.ContentResolver
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException

data class SourceDimensions(
    val widthPx: Int,
    val heightPx: Int,
    val mimeType: String?
)

fun readImageDimensions(
    resolver: ContentResolver,
    uri: Uri
): SourceDimensions {
    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }

    resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(
            input,
            null,
            options
        )
    } ?: throw IOException("Cannot open image URI")

    if (options.outWidth <= 0 || options.outHeight <= 0) {
        throw IOException("Unsupported/corrupt image header")
    }

    return SourceDimensions(
        widthPx = options.outWidth,
        heightPx = options.outHeight,
        mimeType = options.outMimeType
    )
}
~~~

Với `inJustDecodeBounds=true`, decoder trả `Bitmap?` là `null` theo hợp đồng và ghi `outWidth/outHeight/outMimeType` vào options, nhằm **không tạo full decoded pixel buffer** ở bước metadata. Dù vậy đọc header vẫn có I/O/allocations nhỏ; không chạy trên main hoặc đọc mọi URI không cần thiết.

### 7.3. Bước 2: tính inSampleSize là lũy thừa của 2

Với kích thước gốc `4000×3000` và mục tiêu `360×270`, chọn sample size đủ lớn để giảm pixels nhưng vẫn giữ ít nhất target trên cả hai chiều. Công thức thông dụng của Android:

~~~kotlin
fun calculatePowerOfTwoSampleSize(
    srcWidth: Int,
    srcHeight: Int,
    targetWidth: Int,
    targetHeight: Int
): Int {
    require(srcWidth > 0 && srcHeight > 0)
    require(targetWidth > 0 && targetHeight > 0)

    var sampleSize = 1

    // Tăng gấp đôi khi output dự kiến vẫn đủ
    // cả chiều rộng và chiều cao của target.
    // Phép chia tránh overflow khi src rất lớn.
    while (sampleSize <= Int.MAX_VALUE / 2) {
        val next = sampleSize * 2
        val nextWidth = srcWidth / next
        val nextHeight = srcHeight / next

        if (
            nextWidth < targetWidth ||
            nextHeight < targetHeight
        ) {
            break
        }
        sampleSize = next
    }

    return sampleSize
}
~~~

Ví dụ:

~~~text
Source: 4000×3000 px
Target: 360×270 px

sample=1  → 4000×3000 (quá lớn)
sample=2  → 2000×1500 (đủ)
sample=4  → 1000×750  (đủ)
sample=8  →  500×375  (đủ)
sample=16 →  250×187  (thiếu cả hai)

Chọn inSampleSize = 8.
Output xấp xỉ 500×375 ≈ 750,000 pixel bytes
ở ARGB_8888; còn khoảng 0.715 MiB.
~~~

`inSampleSize` là **yêu cầu downsampling**, không phải cam kết codec luôn tạo chính xác `srcWidth/sample`; một số decoder có cách làm tròn, density scaling hoặc orientation riêng. Nếu cần kích thước đúng `360×270`, `ImageDecoder`/image loader có thể xử lý target resize. Nếu bổ sung `createScaledBitmap` sau sample, vẫn có peak cùng lúc hai bitmap (sample + output) và phải quản lý lifetime.

### 7.4. Bước 3: decode lần hai bằng một stream mới

~~~kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

private const val MAX_ALLOWED_SOURCE_PIXELS =
    100_000_000L // policy minh họa, không phải OS limit

suspend fun decodeSampledImage(
    resolver: ContentResolver,
    uri: Uri,
    targetWidthPx: Int,
    targetHeightPx: Int
): Bitmap = withContext(Dispatchers.IO) {
    require(targetWidthPx > 0 && targetHeightPx > 0)

    val header = readImageDimensions(resolver, uri)
    val sourcePixelCount =
        header.widthPx.toLong() * header.heightPx.toLong()

    if (sourcePixelCount > MAX_ALLOWED_SOURCE_PIXELS) {
        throw IOException("Image exceeds source pixel policy")
    }

    val sample = calculatePowerOfTwoSampleSize(
        srcWidth = header.widthPx,
        srcHeight = header.heightPx,
        targetWidth = targetWidthPx,
        targetHeight = targetHeightPx
    )

    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = false
        inSampleSize = sample
        inPreferredConfig = Bitmap.Config.ARGB_8888
        inScaled = false
    }

    resolver.openInputStream(uri)?.use { input ->
        BitmapFactory.decodeStream(
            input,
            null,
            options
        ) ?: throw IOException(
            "Bitmap decode failed"
        )
    } ?: throw IOException("Cannot reopen image URI")
}
~~~

**Vì sao mở stream hai lần?** Lần đầu đọc header, lần hai decode pixels từ đầu. InputStream do ContentProvider cung cấp không bảo đảm `mark/reset` hay seek; mở lại qua `ContentResolver.openInputStream` an toàn hơn *khi provider hỗ trợ đọc lại*. Một số URI tạm thời hoặc stream không thể đọc hai lần; cần xử lý lỗi, tải sang file app-private có kiểm soát, hoặc để image library quản lý pipeline.

**Cân nhắc production:**

- Trường hợp nguồn độc hại/không tin cậy có thể báo dimensions giả; guard pixels là một tuyến phòng vệ, không bảo đảm chống mọi ảnh nén bom/decoder bug.
- `SecurityException` vì mất permission, `FileNotFoundException`, `IOException`, `OutOfMemoryError` có semantics khác nhau. Không bắt tất cả rồi chuyển thành ảnh trắng trong app mà che lỗi. Tránh catch `OutOfMemoryError` như chiến lược bình thường; ngăn bằng bounds/size/concurrency.
- `Dispatchers.IO` giúp không chặn main bởi stream I/O; decode CPU vẫn cần đo, có thể dùng dispatcher hạn chế song song nếu nhiều tác vụ decode dài. Hãy dùng Coil khi có thể.
- Không giữ `Bitmap` trả về trong Application singleton/Room/SavedStateHandle; owner phải có lifecycle rõ.
- Khi `targetWidthPx`/`targetHeightPx` đến từ client hoặc file metadata, luôn kiểm `>0` và có giới hạn hợp lý để tránh request kích thước cực lớn.
- Nếu provider trả snapshot mới giữa hai lần mở stream, metadata và bytes có thể không cùng phiên bản. Dùng stable URI/version hoặc file copy nếu cần tính nhất quán.
- `inScaled=false` tránh density-based scaling không mong muốn trong example ContentResolver decode; cần hiểu khi dùng resources có density.

### 7.5. Unit tests cho sample size

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ImageSampleSizeTest {
    @Test
    fun largePhoto_toThumbnail_usesSample8() {
        assertEquals(
            8,
            calculatePowerOfTwoSampleSize(
                srcWidth = 4000,
                srcHeight = 3000,
                targetWidth = 360,
                targetHeight = 270
            )
        )
    }

    @Test
    fun smallerSource_neverUpsamples() {
        assertEquals(
            1,
            calculatePowerOfTwoSampleSize(
                srcWidth = 200,
                srcHeight = 150,
                targetWidth = 360,
                targetHeight = 270
            )
        )
    }

    @Test
    fun squareCropTarget_needsMoreHeight() {
        // Target 360×360: sample8 dự kiến 500×375,
        // vẫn đủ; sample16 chỉ 250×187.
        assertEquals(
            8,
            calculatePowerOfTwoSampleSize(
                4000, 3000, 360, 360
            )
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun invalidTarget_rejected() {
        calculatePowerOfTwoSampleSize(
            4000, 3000, 0, 200
        )
    }
}
~~~

Test tính toán trên JVM **không thay** test decode với URI/codec thật. Kích thước output thực có thể khác tính toán nguyên lý, nhất là density scaling/rotation/codec; cần instrumented test ảnh đại diện.

### 7.6. Crop khác Fit trong giải mã thủ công

Giả sử source 4:3 và viewport 1:1. Nếu chỉ cần **Fit** không crop, có thể dùng target `360×360` và bitmap `500×375`; nó vẽ thành `360×270` trong ô.

Nếu cần **Crop**, cần đầu vào đủ cho cả chiều rộng/chiều cao sau scale để lấp ô. Sample 8 cho `500×375` đủ để crop thành hình vuông khi scale từ `375` lên `360`, đầu vào `500×375` sẽ được vẽ cắt hai bên. Mục tiêu pixel trước crop thực tế là khoảng `480×360`. Một loader thông minh dùng `ContentScale.Crop` để chọn đầu ra phù hợp.

Với ảnh tỉ lệ khác xa (ví dụ panorama 12:1), một target naive theo cả hai chiều có thể gây **độ phân giải còn quá lớn ở trục dài**. Cân nhắc crop riêng hoặc region decoding cho ảnh rất lớn/zoom; không giữ nguyên hàng chục nghìn pixels ở trục không được nhìn thấy.

### 7.7. Đừng dùng manual recycle một cách tùy tiện

~~~kotlin
// KHÔNG làm kiểu này khi bitmap có thể được image
// loader/cache/Composable đang dùng:
// bitmap.recycle()
~~~

`Bitmap.recycle()` làm buffer không còn dùng được và có thể gây crash/render lỗi nếu bên khác vẫn giữ bitmap. Với bitmap do image loader quản lý, tuân theo lifecycle/cache của loader, không tự recycle theo mỗi lần recomposition. Tương tự `System.gc()` không thay việc chọn đúng decode size.

---

## 8. ImageDecoder từ Android 9 (API 28)

### 8.1. Khi nào dùng?

`android.graphics.ImageDecoder` được giới thiệu từ **API 28**. Nó có các lựa chọn như `setTargetSize` hoặc `setTargetSampleSize` trong `OnHeaderDecodedListener` và có thể giảm pixel output **trước** khi trả `Bitmap`/`Drawable`. Đối với device thấp hơn API 28, dùng `BitmapFactory`/image loader hỗ trợ version đó.

### 8.2. Tính target theo Fit hoặc Crop mà giữ tỉ lệ

~~~kotlin
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

enum class ResizePolicy {
    FIT, CROP
}

data class PixelSize(
    val width: Int,
    val height: Int
)

fun fitSourceToTarget(
    source: PixelSize,
    box: PixelSize,
    policy: ResizePolicy
): PixelSize {
    require(source.width > 0 && source.height > 0)
    require(box.width > 0 && box.height > 0)

    val ratioW = box.width.toDouble() / source.width
    val ratioH = box.height.toDouble() / source.height

    val scale = when (policy) {
        ResizePolicy.FIT -> min(ratioW, ratioH)
        ResizePolicy.CROP -> max(ratioW, ratioH)
    }.coerceAtMost(1.0) // không upscale ảnh nhỏ

    return PixelSize(
        width = (source.width * scale)
            .roundToInt()
            .coerceAtLeast(1),
        height = (source.height * scale)
            .roundToInt()
            .coerceAtLeast(1)
    )
}
~~~

Điểm chú ý:

- `FIT` dùng `min`, sao cho ảnh nằm trọn khung.
- `CROP` dùng `max`, sao cho ảnh đủ phủ khung trước khi cắt.
- `coerceAtMost(1.0)` tránh upscale ảnh gốc nhỏ thành buffer lớn không tăng chi tiết.
- Hàm này không tự crop pixels; nó chỉ tính kích thước decode, sau đó `ContentScale.Crop`/draw layer có thể cắt.
- Với panorama cực dài, CROP có thể đòi output rộng lớn; cần giới hạn source pixels, điều chỉnh downsample region/crop strategy nếu cần.

### 8.3. Decode theo target

~~~kotlin
import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.annotation.RequiresApi
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@RequiresApi(Build.VERSION_CODES.P)
suspend fun decodeImageDecoderTarget(
    resolver: ContentResolver,
    uri: Uri,
    requestedWidthPx: Int,
    requestedHeightPx: Int,
    policy: ResizePolicy
): Bitmap = withContext(Dispatchers.IO) {
    require(requestedWidthPx > 0 && requestedHeightPx > 0)

    val source = ImageDecoder.createSource(
        resolver,
        uri
    )

    ImageDecoder.decodeBitmap(source) {
        decoder, info, _ ->

        val sourceSize = PixelSize(
            width = info.size.width,
            height = info.size.height
        )

        val targetSize = fitSourceToTarget(
            source = sourceSize,
            box = PixelSize(
                requestedWidthPx,
                requestedHeightPx
            ),
            policy = policy
        )

        decoder.setTargetSize(
            targetSize.width,
            targetSize.height
        )
    }
}
~~~

Chỉ gọi hàm này trên API 28+ và có permission đọc URI. `ImageDecoder.decodeBitmap` có thể trả Hardware Bitmap theo cấu hình/runtime; không dựa hoàn toàn vào Java heap để đo pixel memory. Nếu cần ghi/sửa pixels, phải xét mutable/hardware config và cost; cho UI hiển thị bình thường thì image loader vẫn thường là lựa chọn tốt hơn.

### 8.4. Dữ kiện 4000×3000 theo hai chính sách

~~~text
Source: 4000×3000
Box: 360×360

FIT:
  min(360/4000, 360/3000) = min(0.09, 0.12) = 0.09
  output ≈ 360×270
  không crop, có khoảng trống trong ô vuông.

CROP:
  max(0.09, 0.12) = 0.12
  output ≈ 480×360
  vẽ crop 60 px mỗi bên nếu center crop.

Cùng source, cùng box nhưng kích thước decode
nên khác nếu mục tiêu chất lượng khác.
~~~

### 8.5. Color space, orientation và định dạng

- Đầu vào có thể chứa EXIF orientation, ảnh chụp dọc, ICC color profile, HEIF/WebP/JPEG/PNG/animated; **phải test nguồn thực**.
- Với `BitmapFactory` tự decode, không giả định orientation EXIF luôn được áp dụng; dùng `ExifInterface` hoặc image loader có hỗ trợ để xoay/hiển thị đúng, đồng thời tính kích thước hiển thị sau xoay.
- Với `ImageDecoder`, cần kiểm xử lý orientation thực tế qua test ảnh đại diện; không suy rằng `width/height` đọc từ header là luôn sau orientation ở mọi pipeline/custom decoder.
- `RGBA_F16` có 8 bytes/pixel, cache hardware buffers có thể nằm ở graphics memory; nếu đo Java heap thấp mà hệ thống vẫn báo memory cao, xem native/graphics profiler.
- Không ép ảnh HDR/wide-gamut sang `RGB_565` chỉ để tiết kiệm RAM mà bỏ qua chất lượng. Quyết định color config cần yêu cầu sản phẩm và thử trên thiết bị.
- `ImageDecoder.setTargetSize` yêu cầu số pixel dương; không truyền `Dp` hay px chưa validate.

---

## 9. Dữ liệu ảnh từ camera, Photo Picker và SAF

### 9.1. URI là tham chiếu, không phải quyền đọc vĩnh viễn

Ứng dụng Sổ tay có thể nhận ảnh qua:

- **Camera output**: app kiểm soát đích app-private/FileProvider phù hợp.
- **Android Photo Picker**: trả một `Uri` được cấp quyền truy cập theo contract của picker.
- **Storage Access Framework (SAF)**: `ACTION_OPEN_DOCUMENT` trả URI tài liệu; có thể nhận persistable URI permission nếu cờ được cấp.
- **MediaStore`/ContentProvider`**: có quyền đọc theo chính sách API/permission của thiết bị.
- **Remote URL**: cần mạng/auth và cache policy, có thể phản hồi thay đổi.

Đừng coi `Uri.toString()` trong Room là bảo đảm có thể mở lại file sau reboot/logout. Khi cần sử dụng dài hạn hoặc WorkManager xử lý sau nhiều giờ, phải dùng **cơ chế quyền hợp lệ** hoặc **sao chép sang storage app-private** theo yêu cầu sản phẩm; không cố tự xin quyền rộng rãi chỉ để làm thumbnail nếu Photo Picker đã đáp ứng.

### 9.2. Persistable permission chỉ khi API/intent cho phép

Trong luồng `ACTION_OPEN_DOCUMENT`/SAF có grant flags hợp lệ, có thể giữ quyền:

~~~kotlin
import android.content.ContentResolver
import android.content.Intent
import android.net.Uri

fun persistReadPermissionIfGranted(
    resolver: ContentResolver,
    uri: Uri,
    grantedFlags: Int
) {
    val readGranted =
        (grantedFlags and Intent.FLAG_GRANT_READ_URI_PERMISSION) != 0

    val persistableGranted =
        (grantedFlags and Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION) != 0

    if (readGranted && persistableGranted) {
        resolver.takePersistableUriPermission(
            uri,
            Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
    }
}
~~~

**Không** gọi `takePersistableUriPermission` cho mọi URI bất kể source; API có thể ném `SecurityException` nếu grant không persistable. Photo Picker có quy tắc cấp quyền/giữ quyền riêng theo phiên bản và trường hợp sử dụng; kiểm tra chính sách chính thức. Cách đáng tin cậy cho outbox cần upload ở nền là nhập/copy bytes sang nơi app được quyền quản lý lâu dài, nếu user consent và storage budget cho phép.

### 9.3. Room lưu metadata, không lưu Bitmap

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "note_images")
data class NoteImageEntity(
    @PrimaryKey val imageId: String,
    val noteId: String,
    val localUri: String,
    val sourceWidthPx: Int?,
    val sourceHeightPx: Int?,
    val revision: Long,
    val uploadState: String
)
~~~

`sourceWidthPx`/`sourceHeightPx` là metadata hỗ trợ quyết định layout và placeholder (tránh layout shift), không phải lời hứa decode sẵn toàn bộ bitmap. Nếu nguồn đã thay đổi, metadata cũng phải được cập nhật theo revision.

**Không lưu nội dung ảnh dạng Base64 trong text field** của Room để “dễ hiển thị”; điều này phình DB, tạo String/ByteArray allocations và không giúp decode đúng size. Với blob cần quản lý, dùng file app-private/storage và lưu đường dẫn/URI hợp lệ theo chính sách dữ liệu.

### 9.4. Upload ảnh gốc và tải ảnh hiển thị là hai việc khác nhau

~~~mermaid
flowchart LR
    Picker[Photo Picker/Camera Uri] --> Import[App-private original]
    Import --> Meta[Room image metadata + revision]
    Import --> Upload[WorkManager upload original]
    Meta --> UI[LazyColumn AsyncImage thumbnail]
    Upload --> Server[Backend lưu original / tạo derivative]
    Server --> WebThumb[Thumbnail endpoint/CDN phù hợp device]
    WebThumb --> UI
~~~

- **Gốc** dùng cho chia sẻ/xuất/sửa; không tự ghi đè nó bằng thumbnail nhỏ chỉ để giảm RAM list.
- **UI** cần xem preview ở size tương ứng vùng hiển thị.
- **WorkManager** có thể upload original bằng streaming, không phải decode thành full Bitmap rồi `compress()` nếu chỉ vận chuyển bytes.
- **Backend** có thể tạo nhiều derivative sizes để client không tải 5 MB chỉ để vẽ một ô nhỏ. Đây là tối ưu network/disk song hành với decode memory.
- App offline vẫn cho phép lưu note text và hiển thị ảnh local nếu còn quyền; nếu URI bị mất, hiển thị placeholder và đường chọn lại, không phá hủy note.

### 9.5. Truyền URI qua WorkManager Data, nhưng không truyền bytes

~~~kotlin
// Có thể truyền imageId/operationId (opaque) cho worker,
// rồi truy vấn Room và storage ở trong doWork().
val input = workDataOf(
    "image_id" to imageId,
    "operation_id" to operationId
)
~~~

WorkManager `Data` có giới hạn kích thước và chỉ hỗ trợ các kiểu serializable cụ thể. Không đưa `Bitmap`/`ByteArray` ảnh lớn, access token hoặc nội dung nhạy cảm vào Data; lưu ở tầng dữ liệu bảo vệ theo account và để Worker chỉ cầm opaque IDs.

### 9.6. Đừng tạo thumbnail ở main thread khi import

Nếu ứng dụng tạo thumbnail local một lần:

1. Validate quyền đọc, file size và header.
2. Xác định mức thumbnail phù hợp với mục tiêu product; ví dụ màn list và màn detail có size khác nhau.
3. Giải mã bằng downsample/target-size trên background, không decode full rồi scale nếu tránh được.
4. Ghi derivative vào file tạm, rename/commit một cách nhất quán theo revision.
5. Chỉ cập nhật Room metadata khi file derivative đã hợp lệ.
6. Nếu fail/cancel, không để Room trỏ tới file hỏng hoặc xóa original.
7. Cleanup thumbnail stale khi revision đổi/note bị xóa, theo policy storage.
8. Đừng enqueue một Worker mới từ mỗi recomposition; tạo work một lần theo sự kiện/import operation.

### 9.7. Quyền riêng tư của cache ảnh

Ảnh Sổ tay có thể chứa tài liệu cá nhân. Một cache disk không bảo vệ theo account có thể làm B nhìn thumbnail của A sau logout. Cần:

- Tách model/URI/cache key theo owner khi thích hợp.
- Xóa/ẩn cache quan sát được bởi account mới trên logout theo policy bảo mật.
- Không lưu token đăng nhập trực tiếp trong URL cache/log.
- Không upload ảnh vào analytics/crash reporting.
- Nếu dùng disk cache bên thứ ba, hiểu nơi lưu, TTL, encryption/backup và quyền truy cập ứng dụng; không tự tuyên bố cache encrypted khi chưa có bằng chứng.

---

## 10. Caching, giới hạn song song và ưu tiên decode

### 10.1. Cache có ích, nhưng phải đúng kích thước

Một cache thumbnail 360×270 có thể phục vụ lại hàng đó khi scroll ngược. Nhưng cache cùng lúc 12 bitmap 4000×3000 không hợp lý trên máy RAM thấp chỉ vì người dùng đã lướt qua.

Chọn theo mục tiêu:

- Thumbnail list: request theo **viewport**.
- Detail full-screen: request theo **kích thước ảnh hiển thị thực trong chi tiết**, có thể lớn hơn.
- Export/print/share original: giữ original file/data, không phải bitmap decoded thường trực.
- Zoom lớn: dùng tiled/region decoding hoặc nguồn image pyramid, không decode toàn bộ ảnh panorama cực lớn chỉ để xem một góc.

### 10.2. Không tạo ImageLoader mới mỗi row

Sai về chi phí tạo/caching:

~~~kotlin
// Pseudocode sai: mỗi hàng tự tạo loader/cache mới.
@Composable
fun BadRow(imageUri: Uri) {
    val loader = ImageLoader.Builder(LocalContext.current)
        .build() // Có thể tạo nhiều caches/executors!
    /* ... */
}
~~~

Với Coil, dùng **ImageLoader app-scoped/singleton** theo cấu hình thư viện phù hợp hoặc inject image loader do DI quản lý. Không giữ image loader gắn Activity context lâu quá lifecycle. Không cần lập tức disable memory cache để tránh OOM; trước tiên đảm bảo target dimensions và cache budget hợp lý.

### 10.3. Warm cache khác cold cache

| Đo lường | Cold cache | Warm cache |
|---|---|---|
| Network bytes | Có thể phải tải ảnh | Có thể 0 nếu cache hợp lệ |
| Decode CPU | Có thể cao | Có thể reuse bitmap |
| Scroll time | Có thể chậm hơn | Thường nhanh hơn |
| Native/graphics memory | Có thể tăng khi load | Có thể giữ cache đúng budget |
| Kiểm target-size | Cần xem bitmap thực | Cần đảm bảo không reuse cache gốc quá lớn |

Để đo đúng, báo rõ trạng thái cache. So sánh trước/sau đều cold hoặc đều warm, không lấy trước cold và sau warm rồi gán toàn bộ cải thiện cho thay đổi code.

### 10.4. Concurrency ảnh ồ ạt gây peak memory

Một danh sách có thể render 12 hàng nhưng loader prefetch 24 ảnh khác. Nếu đồng thời giải mã hàng chục ảnh lớn, peak sẽ tăng mạnh.

Cách làm:

1. Chỉ prefetch khi có bằng chứng cần, với giới hạn số requests.
2. Ưu tiên ảnh đang trong viewport; cancel request stale khi người dùng scroll nhanh.
3. Decode theo size yêu cầu trước; cache đúng variation.
4. Với image processing custom, dùng dispatcher/`Semaphore` giới hạn số decode song song, không chặn main thread.
5. Với network, dùng HTTP caching/conditional requests theo server metadata và tránh tải full-resolution không cần thiết.
6. Đo peak **khi scroll nhanh** chứ không chỉ lúc đứng yên.

### 10.5. Không recycle Bitmap do loader còn sử dụng

Không gọi `bitmap.recycle()` trên object đang được Coil/Compose hoặc decoder cache giữ. Nó có thể làm ảnh trở nên invalid, gây lỗi render. Giải quyết bằng **ownership, request lifecycle và cache policy**. Tương tự gọi `System.gc()` sau mỗi hàng rời viewport là anti-pattern.

### 10.6. Hệ thống có thể dọn cache bất kỳ lúc nào

App không nên giả định một bitmap đang ở memory cache nghĩa là nó tồn tại vĩnh viễn, hoặc rằng warm cache luôn hit. UI phải chịu được reload/recompose. `ImageRequest`/model phải có nguồn dữ liệu có thể đọc lại và quyền URI cần thiết; ứng dụng offline cần fallback.

---

## 11. Tương thích màn hình, codec và thiết bị

### 11.1. Density, orientation, split-screen, tablet

| Trường hợp | Rủi ro khi hardcode | Chiến lược |
|---|---|---|
| Phone density 1× | Request 360px có thể thừa | Lấy target từ actual constraints |
| Phone density 3× | Request 120px có thể mờ | Đổi dp→px đúng density |
| Tablet 2 cột → 4 cột | Ô thay size | Coil AsyncImage theo constraints |
| Split-screen resize | Width thay ngay | Request image size theo layout mới |
| Rotation | Hướng ảnh và viewport đổi | Layout/loader recompute, kiểm orientation |
| Foldable unfold | Kích thước/thế bố trí đổi | Adaptive UI, tránh static screen width |
| Accessibility/font scale | Text/row height thay, có thể ảnh co giãn | Đo constraints thực, giữ contentDescription |

Một thumbnail cỡ 120dp không mặc nhiên cần 360px trên mọi thiết bị; nó chỉ cần 360px nếu density đúng 3.0 và vùng hiển thị thật tương đương.

### 11.2. Android API level

| API | Khả năng thường gặp | Lưu ý |
|---|---|---|
| Trước API 28 | `BitmapFactory` và image loader hỗ trợ | Dùng `inJustDecodeBounds/inSampleSize` |
| API 28+ | `ImageDecoder` | `setTargetSize` trong header callback |
| API 26+ | Nhiều bitmap pixel buffers được quản lý ở native memory | Java heap có thể không thể hiện đầy đủ |
| Android mới + GPU | Hardware bitmaps có thể được dùng cho draw | Graphics/native memory và tính bất biến |
| Mọi API hỗ trợ app | Coil/ImageLoader theo version chọn | Kiểm Coil release requirements và supported decoders |

Đừng viết `ImageDecoder` trong đường chạy không guard API 28 rồi chỉ test trên emulator mới. Tương thích là kiểm theo **minSdk** và những codecs người dùng thực sự mang vào.

### 11.3. HEIF, AVIF, animated, wide gamut

Không mọi định dạng hoạt động giống nhau trên mọi Android API/codec/vendor. Hãy kiểm:

- JPEG/PNG/WebP thường gặp.
- HEIF/HEIC camera mới; khả năng hỗ trợ phụ thuộc API/hardware/runtime.
- AVIF tùy Android version và decoder.
- GIF/animated WebP/animated image: có thể giải mã nhiều frames, tạo allocations khác ảnh tĩnh.
- HDR, wide-gamut ảnh từ camera: cấu hình màu có thể dùng nhiều bytes/pixel hơn.

Nếu format không hỗ trợ hoặc decode thất bại, hiển thị fallback, không làm toàn màn hình ghi chú crash. Image loader có extension/decoder riêng cho GIF/SVG/video frames; cấu hình chỉ khi tính năng cần.

### 11.4. Ảnh panorama, ảnh rất lớn và thumbnail an toàn

Giả sử ảnh `16000×2000` (8:1) được vẽ vào khung `400×400` với Crop. Nếu decode theo chính sách crop toàn bức ảnh, output có thể vẫn là `3200×400` vì cần giữ chiều cao 400. Nhưng phần lớn chiều ngang bị cắt. Với ảnh rất lớn:

- Nếu chỉ hiển thị thumbnail vuông, có thể cần **crop/region decode** để tránh decode vùng vô hình.
- Nếu là trình xem zoom, dùng **tile-based decoding**/image pyramid để chỉ tải vùng nhìn thấy.
- Nếu là thumbnail server, backend có thể trả bản center-crop sẵn theo kích thước yêu cầu.
- Đừng tự tạo crop bằng cách decode full source rồi `Bitmap.createBitmap(...)` nếu source cực lớn.

### 11.5. Thử trên máy có RAM thấp

Một kỹ thuật có thể ổn trên flagship nhưng OOM trên thiết bị RAM thấp. Test:

~~~text
Device A: phone RAM thấp, density 2×, API min supported.
Device B: phone density 3×, màn 60 Hz.
Device C: tablet/split-screen rộng, density 2×.
Device D: Android API 28+, ảnh có EXIF orientation.
Device E: nhiều ảnh cực lớn/format không hỗ trợ.
~~~

Quan sát tổng bộ nhớ và GC, không chỉ số ảnh hiển thị. Memory pressure cũng thay đổi bởi các app chạy cùng, cache warm/cold, camera/gallery và WorkManager đang upload.

---

## 12. Chẩn đoán các kiểu jank liên quan tới ảnh

### 12.1. Phân loại theo dấu hiệu

| Dấu hiệu đo được | Giả thuyết hợp lý | Việc nên làm |
|---|---|---|
| Allocation spike khi item vừa xuất hiện | Decode/transform kích thước lớn | Ghi dimensions/trace, dùng size-aware loader |
| GC nhiều lúc scroll | Nhiều object nhỏ/bitmap wrapper/churn | Allocation tracking theo stack |
| Native/graphics memory tăng vọt | Pixel buffers/hardware bitmaps | Đo decode sizes và cache |
| Main thread blocked khi ảnh xuất hiện | Decode/I/O nằm trong composable/callback UI | Dời sang loader/background |
| Scroll nhanh hiển thị ảnh sai hàng | Unstable item keys/race request | Stable key, model bind đúng note |
| Tablet ảnh mờ | Target cố định quá nhỏ | Resolve size theo actual constraints |
| List nhẹ nhưng detail OOM | Detail decode original full-size | Size target theo full-screen, tiling nếu zoom |
| Scroll ngược tải lại quá nhiều | Cache key thay ngẫu nhiên/cache disabled | Stable versioned keys, cache policy |
| Mất quyền URI sau reboot | Permission grant không bền | Persist/copy theo contract, fallback |
| Cache giữ ảnh người dùng A dưới B | Account isolation sai | Cache/URI ownership và logout policy |

### 12.2. Dùng trace section có mục tiêu

~~~kotlin
import android.os.Trace

fun runTracedDecode(block: () -> Unit) {
    Trace.beginSection("Notes:thumbnailDecode")
    try {
        block()
    } finally {
        Trace.endSection()
    }
}
~~~

Đoạn này giúp đặt marker trong system trace **khi code được thực thi trên thread đang trace**. Nó không tự giảm allocation; không gọi giải mã blocking từ main chỉ để có một section đẹp. Không log URI bí mật, tên note hay token vào tên trace section.

### 12.3. Kiểm màn hình sau khi render đủ

Một phép đo chỉ từ lúc app mở có thể bị nhiễu bởi network/first compilation/cache. Nên có:

- **Cold-start path:** lần đầu mở danh sách, cache trống.
- **Warm-scroll path:** cuộn lặp với cache đã nạp.
- **Fast fling:** item thay nhanh, many in-flight requests.
- **Detail open:** chuyển từ thumbnail sang ảnh lớn hơn.
- **Resize/rotation:** size thay và loader có đáp ứng không.
- **Offline/URI unavailable:** UI không crash và note text vẫn đọc được.

### 12.4. Thời gian frame và GC

60 Hz có khoảng **16,7 ms/frame**, 120 Hz khoảng **8,3 ms/frame** cho toàn pipeline hiển thị về mặt tần số, nhưng ngân sách khả dụng cho code UI thực tế còn thấp hơn và phụ thuộc hệ thống. **Không lấy hai con số này làm deadline cứng cho một hàm decode riêng**; decode phải chạy ngoài main/được quản lý, còn số dropped frames cần đo bằng system trace/JankStats/Macrobenchmark.

### 12.5. Một “cải thiện” có thể làm chất lượng giảm

Nếu trước sửa ảnh gốc nét nhưng chậm, sau sửa ép tất cả thumbnails thành `64×48` bất kể density rồi phóng lên 360×270, memory giảm nhưng ảnh mờ. Vậy tối ưu chưa đạt. Cần đánh giá cả:

- Bộ nhớ và thời gian frame.
- Độ nét/aliasing, crop đúng đối tượng.
- Orientation/rotation và màu sắc.
- Placeholder/error rendering, a11y.
- Device compatibility và offline behavior.

---

## 13. Kế hoạch kiểm thử: kích thước, chất lượng và hiệu năng

### 13.1. Tách các lớp kiểm thử

| Tầng | Cần chứng minh | Công cụ |
|---|---|---|
| Hàm thuần Kotlin | Tính `dp→px`, `inSampleSize`, Fit/Crop | JVM/JUnit |
| Decoder với ảnh thật | Kích thước bitmap, orientation, URI và lỗi | Android instrumented tests |
| Compose | `AsyncImage` nhận constraints, fallback/a11y | Compose UI/screenshot test |
| Lazy list | Stable keys, đúng ảnh ở từng hàng | UI test |
| Room | URI/revision/owner, không lưu Bitmap | Room DAO tests |
| WorkManager | Import/upload giữ original và account scope | Worker integration tests |
| Profiling | Pixel memory, allocation rate, GC, jank | Memory Profiler/Perfetto |
| Benchmark | Cold/warm scroll/resize | Macrobenchmark và device matrix |

Chỉ test “ảnh còn hiện” không chứng minh decoded pixels đã nhỏ. Chỉ assert bitmap nhỏ không chứng minh crop/EXIF/color/a11y còn đúng.

### 13.2. Test Fit/Crop bằng JUnit

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ResizePolicyTest {
    @Test
    fun fitFourByThreeIntoSquare() {
        assertEquals(
            PixelSize(360, 270),
            fitSourceToTarget(
                source = PixelSize(4000, 3000),
                box = PixelSize(360, 360),
                policy = ResizePolicy.FIT
            )
        )
    }

    @Test
    fun cropFourByThreeIntoSquare() {
        assertEquals(
            PixelSize(480, 360),
            fitSourceToTarget(
                PixelSize(4000, 3000),
                PixelSize(360, 360),
                ResizePolicy.CROP
            )
        )
    }

    @Test
    fun sourceSmallerThanTarget_notUpscaled() {
        assertEquals(
            PixelSize(200, 150),
            fitSourceToTarget(
                PixelSize(200, 150),
                PixelSize(800, 600),
                ResizePolicy.FIT
            )
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun invalidBoxRejected() {
        fitSourceToTarget(
            PixelSize(4000, 3000),
            PixelSize(0, 90),
            ResizePolicy.FIT
        )
    }
}
~~~

Nếu ảnh được xoay 90° bởi EXIF, xác định dimensions của **hướng hiển thị** trước khi tính. Helper chỉ làm toán, không tự đọc metadata.

### 13.3. Instrumented test phải dùng ảnh nguồn có kiểm soát

Chuẩn bị những fixtures đại diện:

~~~text
photo_4by3_4000x3000.jpg
photo_portrait_exif_3024x4032.jpg
photo_alpha_1024x1024.png
photo_panorama_16000x2000.jpg
photo_corrupt.bin
photo_small_200x150.jpg
~~~

Tên trên chỉ là **ví dụ fixtures**, không yêu cầu tạo các file đó trong nhiệm vụ soạn bài. Kiểm bytes và orientation thật trước khi dùng.

Quy trình:

1. Copy fixture vào app-private test storage hoặc mở qua ContentProvider test.
2. Gọi `readImageDimensions` và xác minh header.
3. Gọi `decodeSampledImage` với target 360×270 trên background.
4. Kiểm output dimensions không phải full `4000×3000`. Với `inSampleSize` dùng ngưỡng theo codec thay vì bắt buộc đúng `500×375` trên mọi thiết bị.
5. Xác minh crop, EXIF và độ nét bằng screenshot/hình nguồn tham chiếu.
6. Kiểm URI bị xóa, permissions bị thu hồi, file corrupt được xử lý bằng fallback.
7. Dùng profiler đo allocations/GC; unit tests **không tự đo PSS**.
8. Dọn fixture và dữ liệu debug theo chính sách bảo mật.

### 13.4. Test đổi ảnh nhưng giữ URI cũ

~~~text
T0 Room: note-17, uri=content://.../image-17, revision=5.
T1 Coil tải và cache thumbnail revision 5.
T2 Người dùng thay bytes của ảnh nhưng URI không đổi.
T3 Room revision tăng thành 6.
T4 Loader/cache invalidation phải hiển thị ảnh mới.
~~~

Không thêm timestamp random ở mọi recomposition để “sửa cache”; version/invalidation phải gắn với **thay đổi nội dung thực**.

### 13.5. Test trên nhiều density và layout

| Thiết bị/layout | Target hợp lý | Điều cần kiểm |
|---|---|---|
| 120×90dp, density1× | 120×90px | Không decode gốc |
| 120×90dp, density2× | 240×180px | Không hardcode 120px gây mờ |
| 120×90dp, density3× | 360×270px | Giữ ảnh nét |
| Tablet 200×150dp, density2× | 400×300px | Adaptive loading |
| Split-screen resize | Target thay khi layout thay | Không giữ size sai |
| Ảnh 4:3 trong Crop 360×360 | Khoảng 480×360 trước crop | Không dùng FIT nếu muốn lấp ô |
| Portrait EXIF | Hướng hiển thị chính xác | Không xoay sai |
| Panorama | Region/tile khi cần | Không decode nguyên nguồn |
| Source hỏng/quyền hết hạn | Fallback | Note text vẫn truy cập được |

### 13.6. Test account và offline-first

~~~text
A có ảnh local và note text.
Mất mạng:
  Room note vẫn đọc/sửa được.
  WorkManager chờ upload, không xóa original.
  Coil vẫn load ảnh local nếu URI permission hợp lệ.

A logout, B login:
  B không nhìn thấy thumb/cache của A.
  Repository/backend kiểm soát account owner.

URI bị provider thu hồi:
  UI hiện placeholder/error.
  Không xóa note text hoặc crash toàn screen.
~~~

Một thumbnail cached từ tài khoản khác vẫn là **vấn đề bảo mật** dù giảm được bộ nhớ.

### 13.7. Bảng đo trước/sau

| Metric | Trước sửa | Sau sửa | Công cụ |
|---|---|---|---|
| Decoded dimensions | Điền số đo thực | Điền số đo thực | Bitmap info/loader trace |
| Pixel-memory estimate | Tính từ dimensions | Tính lại | width×height×bpp |
| Peak native/graphics memory | MiB đo thật | MiB đo thật | Memory Profiler |
| Allocations trên scroll | Count/bytes | Count/bytes | Allocation tracking |
| Số GC trong 30 giây fling | Số thực đo | Số thực đo | Trace |
| Jank/missed frames | Frame stats | Frame stats | Macrobenchmark/JankStats |
| Network bytes và cache hits | Số đo | Số đo | Network/loader metrics |
| Chất lượng/crop/rotation | Pass/Fail | Pass/Fail | Screenshots/device |
| Offline/URI fallback | Pass/Fail | Pass/Fail | Integration/UI tests |

Bảng cố ý **không bịa benchmark**. Nếu chỉ có phép tính, ghi rõ **estimated decoded pixel storage**, không ghi “đã đo RAM giảm x lần”.

---

## 14. Ma trận nghiệm thu 60 tình huống

| Mã | Trường hợp | Kết quả bắt buộc |
|---|---|---|
| OC-01 | JPEG 4000×3000 render trong ô 120×90dp | Không cần decode original cho preview |
| OC-02 | Density 1,0 | 120×90px cho 120×90dp |
| OC-03 | Density 2,0 | 240×180px |
| OC-04 | Density 3,0 | 360×270px |
| OC-05 | Density 3,5 | 420×315px |
| OC-06 | `ARGB_8888` | Tính 4 bytes/pixel |
| OC-07 | `RGBA_F16` | Tính 8 bytes/pixel |
| OC-08 | JPEG file nhỏ nhưng pixels lớn | Không suy RAM từ file bytes |
| OC-09 | `Modifier.size` trên full Bitmap | Không coi là giảm allocation decode |
| OC-10 | `Bitmap.createScaledBitmap` sau full decode | Nhận biết peak trung gian |
| OC-11 | `ContentScale.Fit` ảnh 4:3 trong square | Vẽ 360×270 trong 360×360 |
| OC-12 | `ContentScale.Crop` ảnh 4:3 trong square | Cần ~480×360 trước crop |
| OC-13 | `AsyncImage` có constraints hữu hạn | Loader resolve target phù hợp |
| OC-14 | `AsyncImage` trong layout unbounded | Đặt size/max bounds rõ |
| OC-15 | `rememberAsyncImagePainter` mặc định | Không tự suy size như AsyncImage |
| OC-16 | `rememberConstraintsSizeResolver` | Gắn request và modifier |
| OC-17 | URL random timestamp mỗi recomposition | Tránh cache miss vô cớ |
| OC-18 | URI cũ nhưng image revision đổi | Cache invalidate/version đúng |
| OC-19 | Coil app image loader | Không tạo loader mới mỗi row |
| OC-20 | Coil 3 tải HTTP(S) | Network module/fetcher phù hợp |
| OC-21 | Coil 3 tải local URI | Không cần HTTP module |
| OC-22 | URI hỏng hoặc bị thu hồi | Fallback, note text vẫn dùng |
| OC-23 | Placeholder là ảnh rất lớn | Thay placeholder nhẹ |
| OC-24 | LazyColumn có stable `key` | Giữ image/state đúng row |
| OC-25 | LazyColumn có `contentType` | Tái sử dụng row cùng loại |
| OC-26 | 10.000 notes trong list | Không eager decode toàn bộ |
| OC-27 | Sort list mỗi recomposition | Cache/move computation đúng nơi |
| OC-28 | Compose draw tạo Path mỗi frame | `drawWithCache` khi phù hợp |
| OC-29 | Border đơn giản | Không lạm dụng custom draw |
| OC-30 | ViewModel chứa List<Bitmap> | Thay bằng URI/ID/metadata |
| OC-31 | SavedStateHandle chứa ảnh lớn | Lưu ID, không Bitmap |
| OC-32 | `inJustDecodeBounds=true` | Header dims, không full pixels |
| OC-33 | `4000×3000 → 360×270` | Helper sample size = 8 |
| OC-34 | Source nhỏ hơn target | Sample=1, không upscale |
| OC-35 | Target width/height 0px | Reject |
| OC-36 | Provider stream không seek | Mở hai streams/handle error |
| OC-37 | Thiết bị dưới API 28 | BitmapFactory hoặc loader phù hợp |
| OC-38 | Thiết bị API 28+ | ImageDecoder.setTargetSize |
| OC-39 | FIT 360×360 từ source 4:3 | 360×270 |
| OC-40 | CROP 360×360 từ source 4:3 | 480×360 trước crop |
| OC-41 | EXIF orientation portrait | Không render xoay sai |
| OC-42 | HEIF/AVIF unsupported | Fallback, không crash |
| OC-43 | Bitmap hardware/wide gamut | Đo graphics/native đúng |
| OC-44 | Gọi `bitmap.recycle` trên ảnh Coil | Không làm sai ownership |
| OC-45 | Decode 24 ảnh lớn song song | Giới hạn concurrency/budget |
| OC-46 | Fast fling | Không decode full-size hàng loạt |
| OC-47 | Mở detail từ thumbnail | Target theo detail viewport |
| OC-48 | Panorama zoom | Region/tile decoding khi cần |
| OC-49 | WorkManager upload original | Streaming, không decode Bitmap vô cớ |
| OC-50 | WorkManager.Data chứa ByteArray ảnh | Dùng opaque IDs |
| OC-51 | URI không còn quyền sau reboot | Persist/copy đúng contract |
| OC-52 | Room lưu URI, dimensions, revision | Không nhét Base64/full Bitmap |
| OC-53 | A logout, B login | Không lộ cache ảnh A |
| OC-54 | Offline chưa upload | Note và original vẫn còn |
| OC-55 | Java heap chỉ có Bitmap wrapper nhỏ | Xem native/graphics memory |
| OC-56 | Baseline cold vs after warm cache | Không suy kết luận sai |
| OC-57 | Chỉ đo một frame mượt | Cần nhiều lượt/p95/jank |
| OC-58 | Downsample quá mạnh | Không chấp nhận thumbnail mờ |
| OC-59 | Tablet/split-screen resize | Request size đáp ứng constraints |
| OC-60 | Sau tối ưu | Bộ nhớ/GC/jank được đo, ảnh đúng, tính năng không hỏng |

**Tiêu chí PASS:** ảnh được giải mã gần kích thước phục vụ viewport, allocation/GC/jank được đo trong cùng scenario, UI không mờ, không lỗi các thiết bị, và Room/WorkManager cùng quyền truy cập dữ liệu không bị ảnh hưởng. Phép tính tiết kiệm **123 lần trên lý thuyết pixel bytes** không thay benchmark thực tế.

---

## 15. Bài thực hành: một ảnh gốc, ba vùng hiển thị

### 15.1. Dữ kiện chung

Đây là **bài tập giả định** để luyện tính pixel memory và lựa chọn size request. Không có benchmark thực tế được cung cấp. **Mỗi tình huống A, B, C độc lập**: đừng cộng số bitmap của các cấu hình thành số bitmap cùng tồn tại trên một thiết bị.

~~~text
Ứng dụng: Sổ tay học tập
Ảnh gốc: note-17, 4000×3000 px (tỉ lệ 4:3)
Định dạng giả định sau decode: ARGB_8888
Bytes mỗi pixel: 4
1 MiB = 1,048,576 bytes

Một viewport "nhỏ" vẫn cần pixels sau khi đổi dp→px.
Ảnh gốc trên đĩa (JPEG): không cho size cụ thể,
nên KHÔNG được dùng để tính decoded pixel memory.
~~~

Các tính toán dưới đây **chưa tính** temporary decode buffers, metadata, row padding, cache duplicates hoặc GPU/graphics overhead.

### 15.2. Tình huống A — Danh sách phone density 3×

~~~text
Thiết bị: phone, density = 3.0
Ô preview mỗi row: width=120dp, height=90dp
Ảnh gốc: 4000×3000 px
Số ảnh preview cùng tồn tại (giả định để so): 12
Bitmap config: ARGB_8888 = 4 bytes/pixel

Kỹ thuật trước: decode full 4000×3000 rồi scale UI.
Kỹ thuật 1: BitmapFactory power-of-two sample.
Kỹ thuật 2: loader resize theo target chính xác.
~~~

**Câu hỏi A:**

1. Viewport tương ứng bao nhiêu px?
2. Một full decoded bitmap tốn bao nhiêu bytes và MiB?
3. `calculatePowerOfTwoSampleSize(4000,3000,targetW,targetH)` trả bao nhiêu?
4. Kích thước gần đúng sau sample và pixel bytes/MiB?
5. Nếu loader trả đúng 360×270, pixel bytes/MiB là bao nhiêu?
6. So với full bitmap, sample giảm pixel bytes bao nhiêu lần; loader target chính xác giảm bao nhiêu lần?
7. Với 12 ảnh cùng tồn tại, tổng pixel bytes trước/sau là bao nhiêu?
8. Chỉ thêm `Modifier.size(120.dp,90.dp)` trên bitmap gốc có đạt kết quả như kỹ thuật 1 hoặc 2 không?
9. Nên dùng API Compose nào để tự chọn size trong phần lớn tình huống?
10. Vì sao kết quả “123×” không được báo thành “đã đo giảm 123× RAM”?

### 15.3. Tình huống B — Tablet density 2×, card lớn hơn

~~~text
Thiết bị: tablet, density = 2.0
Ô ảnh hiển thị: 200dp × 150dp
Viewport tính theo px: chưa cho
Ảnh gốc: 4000×3000 px
ContentScale: Fit (ảnh 4:3, card 4:3)
Định dạng: ARGB_8888
~~~

**Câu hỏi B:**

1. Target theo px là gì?
2. Với sample size power-of-two, chọn sample bao nhiêu?
3. Kích thước gần đúng sau sample? Pixel bytes?
4. Loader resize chính xác target cần bao nhiêu pixel bytes?
5. Có nên giữ nguyên target 360×270 từ phone A khi tablet card lớn hơn không?
6. Khi split-screen làm ô co lại còn 120×90dp trên cùng tablet, size request mới nên là gì?

### 15.4. Tình huống C — Ảnh 4:3 cần Crop trong ô vuông

~~~text
Thiết bị: phone density = 3.0
Ô preview: 120dp × 120dp
Viewport: square, ContentScale.Crop
Ảnh nguồn: 4000×3000 px (4:3)
Định dạng: ARGB_8888
Không cho phép upscale nguồn nhỏ (nguồn hiện rất lớn).
~~~

**Câu hỏi C:**

1. Viewport px là bao nhiêu?
2. Muốn lấp square bằng ảnh 4:3 và center-crop, output trước khi vẽ/crop cần khoảng bao nhiêu px?
3. `fitSourceToTarget(..., ResizePolicy.FIT)` cho output nào?
4. `fitSourceToTarget(..., ResizePolicy.CROP)` cho output nào?
5. Vì sao nên tránh dùng bitmap Fit rồi phóng lên để Crop trong trường hợp cần độ nét?
6. Với `BitmapFactory` dùng target `360×360`, sample size là bao nhiêu, output gần đúng là gì?
7. Pixel bytes của bản sample so với bản CROP output chính xác khác bao nhiêu?
8. Ảnh đã crop trên UI có cần xóa original 4000×3000 không?

### 15.5. Tình huống D — Dữ liệu thay nhưng URI không đổi

~~~text
A chọn ảnh nguồn image-17, revision=5.
Danh sách tải thumbnail qua Coil và cache.
A chỉnh ảnh gốc, ghi bytes mới cùng URI.
Room cập nhật revision=6.
Người dùng scroll lại danh sách.
~~~

**Câu hỏi D:**

1. Vì sao có thể hiển thị thumbnail cũ?
2. Cách nào invalidate cache đúng khi revision thay đổi?
3. Tại sao gắn timestamp ngẫu nhiên lên mọi request không phải giải pháp tốt?
4. Nếu user logout A rồi login B, hệ thống phải đảm bảo gì?

### 15.6. Tình huống E — URI không còn quyền sau reboot

~~~text
Ảnh được chọn từ provider.
Ứng dụng chỉ lưu uri.toString() trong Room,
không persist permission/copy ảnh khi use case cần dài hạn.
Sau reboot, Worker upload cố mở URI và bị SecurityException.
~~~

**Câu hỏi E:**

1. Lỗi là kích thước ảnh quá lớn hay permission/lifetime?
2. Có nên thử decode full-size để “kiểm lại” không?
3. Cách lưu nguồn ảnh an toàn hơn cho tác vụ nền dài hạn?
4. WorkManager Data nên chứa gì?
5. UI note text phải hoạt động ra sao khi ảnh không mở được?

---

## 16. Đáp án chi tiết và kiểm tra số học

### 16.1. Đáp án tình huống A

**Câu 1 — dp sang px**

~~~text
120dp × density 3.0 = 360px
 90dp × density 3.0 = 270px
Target = 360×270 px
~~~

**Câu 2 — ảnh full**

\[
4000\times3000\times4=48\,000\,000\text{ bytes}
\]

\[
48\,000\,000/1\,048\,576\approx45.78\text{ MiB}
\]

**Câu 3, 4 — sample size**

~~~text
sample=1 → 4000×3000
sample=2 → 2000×1500
sample=4 → 1000×750
sample=8 → 500×375   [vẫn >=360×270]
sample=16→ 250×187   [không đủ]

Chọn inSampleSize=8.
Output dự kiến 500×375.
500×375×4 = 750,000 bytes ≈ 0.7153 MiB.
~~~

**Câu 5 — loader target size chính xác**

\[
360\times270\times4=388\,800\text{ bytes}
\]

\[
388\,800/1\,048\,576\approx0.3708\text{ MiB}
\]

**Câu 6 — hệ số giảm pixel bytes**

~~~text
Full / sampled:
48,000,000 / 750,000 = 64 lần.

Full / target exact:
48,000,000 / 388,800 ≈ 123,45679 lần.
~~~

**Câu 7 — 12 ảnh đồng thời (giả định)**

| Cách decode | Tổng pixel bytes cho 12 ảnh | Tổng MiB xấp xỉ |
|---|---:|---:|
| Full original | 576.000.000 | 549,32 MiB |
| Power-of-two sampled | 9.000.000 | 8,58 MiB |
| Exact target | 4.665.600 | 4,45 MiB |

**Câu 8, 9, 10:**

8. **Không.** `Modifier.size` chỉ giới hạn vùng vẽ sau khi bitmap đã decode; không giảm full allocation có trước.
9. **Coil 3 `AsyncImage`** là lựa chọn thường dùng trong Compose. Với `rememberAsyncImagePainter`, gắn `rememberConstraintsSizeResolver`.
10. “123×” là **tỉ lệ pixel-memory ước tính** của hai bitmap cùng format, không tính caching, transient buffers, codec, renderer, Java/native/graphics memory hay scheduling. Muốn nói “RAM thực tế giảm” phải có profiler/benchmark trong cùng scenario.

### 16.2. Đáp án tình huống B

**Câu 1:**

~~~text
200dp × 2.0 = 400px
150dp × 2.0 = 300px
Target = 400×300 px
~~~

**Câu 2, 3:**

~~~text
sample=8:
4000/8 = 500 >= 400
3000/8 = 375 >= 300

sample=16:
4000/16 = 250 < 400
3000/16 = 187 < 300

Chọn 8.
Output dự kiến 500×375.
Pixel bytes = 500×375×4 = 750,000.
~~~

**Câu 4:** `400×300×4 = 480.000 bytes ≈ 0,4578 MiB`.

**Câu 5:** **Không.** Tablet card `400×300px` lớn hơn phone `360×270px`; giữ bản quá nhỏ có thể khiến ảnh được phóng to, mờ. Lấy constraints thực.

**Câu 6:** Khi tablet cùng density2× nhưng card thu về `120×90dp`, target mới là `240×180px`, không phải `360×270px`.

### 16.3. Đáp án tình huống C

**Câu 1:** `120dp×3 = 360px` mỗi chiều; viewport `360×360px`.

**Câu 2, 3, 4:**

~~~text
Source 4000×3000 (4:3).
Square 360×360.

FIT:
  scale=min(360/4000,360/3000)=0.09
  output 360×270, còn khoảng trống dọc.

CROP:
  scale=max(0.09,0.12)=0.12
  output 480×360.
  Khi vẽ vào square, crop 60px mỗi bên
  nếu center crop.
~~~

**Câu 5:** Nếu dùng bitmap `360×270` từ Fit rồi phóng để lấp `360×360`, phần ảnh có thể bị upscale, giảm sharpness; decode CROP theo nhu cầu độ phân giải giúp tránh điều đó.

**Câu 6:** Với BitmapFactory mục tiêu `360×360`:

~~~text
sample=8 → 500×375, vẫn đủ target.
sample=16→ 250×187, thiếu.
Chọn inSampleSize=8.
~~~

**Câu 7:**

~~~text
BitmapFactory sample:
  500×375×4 = 750,000 bytes ≈0.7153 MiB.

CROP exact target:
  480×360×4 = 691,200 bytes ≈0.6592 MiB.

Difference:
  750,000−691,200 = 58,800 bytes
  ≈0.0561 MiB.
~~~

Giá trị trên là **pixel-storage minh họa**, không phải total memory profiler. `BitmapFactory` có thể làm tròn output theo codec. Với một số nguồn/box tỉ lệ khác, sample theo cả hai trục gây dư rất nhiều pixels.

**Câu 8:** **Không.** Original vẫn cần nếu Sổ tay cho phép xem full detail, sửa, xuất/chia sẻ; thumbnail là bản phát sinh chỉ để hiển thị nhẹ.

### 16.4. Đáp án tình huống D

1. Cache có thể chỉ key theo URI/source identity, không biết nội dung đã đổi.
2. Dùng **versioned URI/cache key** hoặc invalidation theo `imageRevision`/content hash chính xác, đảm bảo loader có request mới sau update.
3. Random timestamp phá cache ngay cả khi ảnh không đổi, tăng network/decode/allocations và gây giật.
4. Scope dữ liệu/cache theo owner, backend auth và UI state. B không được thấy thumbnail của A.

### 16.5. Đáp án tình huống E

1. Đây là **quyền truy cập/lifecycle của URI**, không phải size bitmap.
2. **Không.** Decode full không giúp có lại permission.
3. Dùng persistable URI permission **chỉ khi được grant hợp lệ** theo SAF/Photo Picker contract hoặc **nhập ảnh vào app-private storage** khi cần xử lý nền lâu dài, với user consent/retention policy phù hợp.
4. `WorkManager.Data` chỉ giữ opaque `imageId`/`operationId`, không truyền Bitmap, access token, nội dung ảnh; Worker lấy dữ liệu hợp lệ từ repository/storage theo account scope.
5. Room note text vẫn mở/sửa/lưu được; UI hiển thị fallback và đề xuất chọn lại ảnh hoặc retry sau khi user cấp quyền.

### 16.6. Phân biệt bài toán pixel memory với đo RAM

Những con số đã tính là **đúng theo công thức giả định** `width×height×4`. Nhưng Pixel buffers có thể nằm ở native heap (Android mới), graphics memory (hardware bitmap), và còn temporary buffers/caches. Khi báo cáo, nên ghi:

~~~text
Theoretical:
  Full original pixel bytes = 48,000,000 B.
  Sample size 8 pixel bytes ≈ 750,000 B.
  Ratio full/sample = 64×.

Observed:
  Chỉ điền sau khi chạy profiler/benchmark.
  Không được lấy tỷ lệ 64× làm cam kết PSS giảm 64×.
~~~

### 16.7. Câu hỏi kiểm tra nhanh

1. Tại sao một JPEG chỉ 300 KiB vẫn có thể chiếm 45,78 MiB sau decode ở `ARGB_8888`?
2. Nếu một thumbnail 120×90dp chạy trên thiết bị density 3,5, liệu buffer 120×90px có đủ nét?
3. Khi ảnh panorama 16000×2000 hiển thị square Crop, vì sao target-size thông thường vẫn có thể tạo output rất rộng?
4. Tại sao `rememberAsyncImagePainter` không có size resolver có thể tốn nhiều bộ nhớ hơn `AsyncImage`?
5. Khi đã giảm pixel memory nhưng jank không cải thiện, bước chẩn đoán tiếp theo là gì?

**Đáp án:** (1) Dung lượng file nén khác số pixel được lưu uncompressed. (2) Không; target khoảng `420×315px`. (3) Giữ tỉ lệ để phủ square làm trục dài dư, cần crop region/tile/derivative. (4) Theo docs Coil 3, painter không tự lấy constraints và có thể chọn original; `AsyncImage` tính size theo constraints. (5) Xem main-thread I/O, Room queries, recomposition/draw allocations, GPU/GC, cache behavior và system trace bằng phép đo thật.

---

## 17. Các sai lầm thường gặp và hướng khắc phục

| Sai lầm | Tác động | Cách sửa |
|---|---|---|
| Tải bitmap gốc vào mọi hàng list | Pixel allocations lớn, OOM/jank | Loader decode theo viewport |
| Chỉ thêm `Modifier.size` cho full bitmap | Vẫn giữ full pixels | `AsyncImage`/downsample trước decode |
| Tin file JPEG nhỏ nghĩa RAM nhỏ | Sai ước lượng bộ nhớ | width×height×bytes-per-pixel |
| Dùng dp làm px | Ảnh mờ hoặc thừa memory | `LocalDensity`/constraints |
| Hardcode 360×270 cho tablet và phone | Mờ/nhỏ sai trên thiết bị khác | Adaptive layout size resolver |
| Dùng `Image(bitmap.asImageBitmap())` từ full decode trong composition | I/O/decode main + allocations | Load ngoài main qua image loader |
| `rememberAsyncImagePainter` không size resolver | Có thể tải ảnh nguyên bản | `AsyncImage` hoặc resolver |
| Coi `ContentScale.Crop` luôn làm decode nhỏ | Layout crop ≠ decode | Loader phải nhận contentScale/size |
| `createScaledBitmap` sau full decode để “tiết kiệm” | Peak có cả full và resized | Sample/target-size trước decode |
| Lưu `Bitmap` trong ViewModel | Giữ lâu qua rotation/navigation | Lưu URI/ID/state |
| Lưu Bitmap/ByteArray trong WorkManager Data | Vượt giới hạn, lộ dữ liệu | Opaque IDs + repository |
| Lưu ảnh Base64 trong Room text field | DB và GC phình to | App-private file/URI + metadata |
| Mở một stream rồi đọc header và decode lại | Stream có thể không seek được | Mở stream hai lần/copy an toàn |
| Không validate dimensions | Decode source bất thường quá lớn | Kiểm header/pixel budget |
| `ImageDecoder` được gọi không guard API | Crash trên OS cũ | API 28+ hoặc fallback |
| BitmapFactory tự decode bỏ qua EXIF | Ảnh xoay sai | ExifInterface hoặc loader |
| Force `RGB_565` cho ảnh cần alpha/HDR | Mất màu, artefacts | Config theo chất lượng yêu cầu |
| Decode panorama toàn ảnh để xem một phần | Dư pixel vô hình | Region/tile/derivative |
| Tạo `ImageLoader` trong mỗi row | Cache/executor bị phân mảnh | ImageLoader app scope |
| Tắt toàn bộ memory cache để “sửa OOM” | Decode lặp, tốn CPU và pin | Size/budget/cache config |
| Cache URL với random timestamp | Cache miss liên tục | Version key chỉ khi content đổi |
| Không invalidate khi URI content đổi | Hiển thị thumbnail cũ | Source revision và invalidation |
| Tải placeholder 4K | Chuyển bottleneck sang placeholder | Vector/shape nhỏ |
| Sort/filter list mỗi recomposition | Object churn | Memoize đúng key/move to data layer |
| `remember` với mutable list mutate in-place | Stale UI data | Immutable state/replacement updates |
| Tạo `Path` mỗi draw frame | Draw-phase allocations | `drawWithCache` khi đáng đo |
| Dùng `drawWithCache` cho lệnh không alloc | Overhead không cần | Giữ draw đơn giản |
| Xóa bitmap cache mỗi lần scroll | Flicker/cold load nhiều | Cache có giới hạn/lifecycle |
| Gọi `bitmap.recycle` khi loader còn giữ | Crash/invalidation | Tuân ownership loader |
| Gọi `System.gc()` để chữa jank | Không sửa root cause | Giảm allocation/decode và đo |
| Decode 30 ảnh đồng thời | Memory peak tăng | Giới hạn concurrency/prefetch |
| Đánh giá chỉ từ Java heap | Bỏ sót native/graphics pixels | Memory profiler đa miền |
| Dùng debug benchmark so release | Kết quả lệch | Chạy cùng build/điều kiện |
| Chỉ nhìn average FPS | Bỏ qua frame jank | P95/p99 frame stats, GC traces |
| Đổi URI permission mà không xử lý | Crash/mất ảnh sau restart | Persist/copy/fallback hợp lệ |
| Dùng cache của A khi B login | Lộ dữ liệu riêng tư | Account-aware ownership |
| Giảm ảnh đến mức mờ | UX xấu dù RAM thấp | Đo density/crop/sharpness |
| Thấy 64× pixel savings rồi báo 64× RAM | Kết luận không có đo thực | Ghi estimate, chạy profiler |

---

## 18. Checklist hoàn thành bài

### Kích thước và tính toán

- [ ] Phân biệt file nén với decoded bitmap pixel storage.
- [ ] Tính đúng `width×height×bytesPerPixel`, đổi bytes sang MiB khi cần.
- [ ] Đổi `dp→px` theo density, không hardcode px từ dp.
- [ ] Phân biệt `ContentScale.Fit/Crop` và yêu cầu pixel trước crop.
- [ ] Không xem `Modifier.size` là cách giảm decode full-size.
- [ ] Đã đo/quan sát số pixel thực sự được decode theo viewport.
- [ ] Kiểm độ nét, orientation, color và accessibility.

### Image loading trong Compose

- [ ] Dùng Coil 3 `AsyncImage` trong trường hợp thông thường.
- [ ] Có constraints/size resolver hữu hạn, tránh original load ngoài ý muốn.
- [ ] Khi dùng `rememberAsyncImagePainter`, gắn resolver nếu cần.
- [ ] Placeholder/error/fallback không tạo bitmap quá lớn.
- [ ] Không tạo ImageLoader riêng trong từng row.
- [ ] LazyColumn có stable keys và content types hợp lý.
- [ ] Cache key ổn định; ảnh thay version thì invalidate đúng.
- [ ] Không lưu `Bitmap` trong ViewModel/Room/SavedStateHandle.
- [ ] Không dùng `SubcomposeAsyncImage` đại trà trong hot list khi không cần.

### BitmapFactory/ImageDecoder

- [ ] Dùng `inJustDecodeBounds` trước khi giải mã pixels.
- [ ] `inSampleSize` được tính từ kích thước nguồn và target dương.
- [ ] Bảo vệ lỗi/URI/stream hỏng, không chạy decode blocking trên main.
- [ ] Mở lại stream để decode khi provider có thể đọc lại.
- [ ] Hiểu `inSampleSize` theo powers of two không cho output chính xác tuyệt đối.
- [ ] Dùng `ImageDecoder.setTargetSize` trên API 28+ khi phù hợp.
- [ ] Không dùng `ImageDecoder` chưa guard trên thiết bị API thấp.
- [ ] Với ảnh portrait EXIF, xác minh orientation sau decode.
- [ ] Có bảo vệ source pixels rất lớn và lựa chọn region/tile cho zoom.
- [ ] Không gọi `recycle` trên bitmap do cache/loader quản lý.

### Lifecycle, offline và dữ liệu

- [ ] URI ảnh local có quyền đọc hợp lệ hoặc đã copy app-private theo nhu cầu.
- [ ] Room lưu URI/ID/revision/metadata, không lưu full decoded bitmap.
- [ ] WorkManager upload original bằng streaming khi thích hợp.
- [ ] WorkManager Data chỉ chứa opaque IDs, không chứa ảnh lớn/token.
- [ ] Note text vẫn đọc/sửa offline khi ảnh tải thất bại.
- [ ] Account B không xem được image cache/dữ liệu riêng của A.
- [ ] Khi người dùng thay ảnh, cache được invalidated theo nội dung/version.
- [ ] Derivative thumbnail được tạo và cleanup đúng scope nếu cần.

### Đo, kiểm thử và tương thích

- [ ] Có unit test sample size và Fit/Crop.
- [ ] Có instrumented test ảnh thật với EXIF/alpha/format unsupported.
- [ ] Test density 1×, 2×, 3× hoặc các giá trị thực của thiết bị.
- [ ] Test phone/tablet/split-screen/rotation.
- [ ] Test lazy fast fling và detail transition.
- [ ] Ghi rõ cold/warm cache, device/API/build/dataset khi benchmark.
- [ ] Đo Java/native/graphics memory thay vì chỉ đếm Java wrappers.
- [ ] Đo allocation rate, GC/jank và so cùng hành trình.
- [ ] Không đưa ra cam kết cải thiện RAM từ lý thuyết pixel bytes.
- [ ] Kiểm độ nét/UX/a11y sau tối ưu; không giảm chất lượng quá mức.

**Kết luận:** việc tối ưu hiệu quả không bắt đầu bằng `System.gc()` hoặc xóa mọi cache. Hãy nhìn **kích thước thực của ô ảnh**, chuyển sang **pixel target** theo density/constraints, yêu cầu image loader **decode ở kích thước gần mục tiêu**, đồng thời tránh tạo lại bitmap, Path và danh sách lớn trong đường recomposition/draw nóng. Với Sổ tay dùng Compose, Room và WorkManager, tách biệt **ảnh gốc để lưu/upload** và **thumbnail để hiển thị** giúp tiết kiệm memory mà không mất dữ liệu, chức năng offline hoặc quyền riêng tư. Sau khi sửa, luôn đo lại trên cùng thiết bị/kịch bản và xác minh chất lượng thị giác.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Loading Large Bitmaps Efficiently](https://developer.android.com/topic/performance/graphics/load-bitmap)
- [Android Developers — Optimize bitmap memory](https://developer.android.com/topic/performance/memory/bitmaps)
- [Android Developers — BitmapFactory reference](https://developer.android.com/reference/android/graphics/BitmapFactory)
- [Android Developers — BitmapFactory.Options reference](https://developer.android.com/reference/android/graphics/BitmapFactory.Options)
- [Android Developers — Bitmap.Config reference](https://developer.android.com/reference/android/graphics/Bitmap.Config)
- [Android Developers — ImageDecoder (API 28+)](https://developer.android.com/reference/android/graphics/ImageDecoder)
- [Android Developers — ExifInterface](https://developer.android.com/reference/androidx/exifinterface/media/ExifInterface)
- [Android Developers — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler)
- [Android Developers — Capture a heap dump](https://developer.android.com/studio/profile/capture-heap-dump)
- [Android Developers — System Trace](https://developer.android.com/studio/profile/cpu-profiler)
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats)
- [Android Developers — Benchmark your app](https://developer.android.com/topic/performance/benchmarking/overview)
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)
- [Android Developers — Compose performance](https://developer.android.com/develop/ui/compose/performance)
- [Android Developers — Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices)
- [Android Developers — Graphics modifiers and drawWithCache](https://developer.android.com/develop/ui/compose/graphics/draw/modifiers)
- [Android Developers — Lazy lists and grids](https://developer.android.com/develop/ui/compose/lists)
- [Android Developers — State and remember](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Adaptive layouts](https://developer.android.com/develop/ui/compose/layouts/adaptive)
- [Coil 3 — Compose AsyncImage and size resolvers](https://coil-kt.github.io/coil/compose/)
- [Coil 3 — Image requests](https://coil-kt.github.io/coil/image_requests/)
- [Coil 3 — Image loaders](https://coil-kt.github.io/coil/image_loaders/)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Kotlin — Coroutines cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
